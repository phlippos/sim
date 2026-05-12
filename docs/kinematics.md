You’re building the “physics stepper” that makes the whole sim **repeatable and sane**. The integrator’s job is not to be clever—it’s to apply a **deterministic, documented pipeline** to each agent every tick, then commit the world state _all at once_.

Below is what to do in `worldserver/integrator.py`, in enough detail that you can implement it without guessing.

---

## What the DynamicsIntegrator _is_

A single object/function that performs **one simulation tick**:

**Inputs**

- `WorldModel` (holds all agents + map + tick time)
    
- `KinematicsModel` (strategy: holonomic now, later diff-drive)
    
- `dt` (seconds)
    
- optional `CollisionChecker` (or a grid query API)
    

**Outputs**

- Updated world state (agents updated deterministically)
    
- Rejection / blocked counters + logs for observability
    
- A “commit boundary” so nothing publishes half-updated state
    

---

## Core responsibilities (tight scope)

1. **Deterministic iteration order**
    
2. **Read desired control**
    
3. **Integrate with kinematics (with clamps)**
    
4. **Static safety gate against the map**
    
5. **Optional micro-policy for overlapping agents (very minimal)**
    
6. **Stage updates**, then **commit all at once**
    

That’s it.

It should **not**:

- run ORCA
    
- resolve complex collisions
    
- “fix” bad plans
    
- do map inflation
    
- publish ROS topics  
    Those belong elsewhere.
    

---

## The deterministic tick pipeline

### Step 0 — Snapshot what you’ll iterate

Get agents from `WorldModel` and iterate them in a stable order:

- Sort by `agent_id` (string sort or numeric—pick one and stick to it)
    
- This guarantees: **same input → same output** across runs
    

Also: do not mutate the world agents in-place as you iterate.  
Use a “staging buffer” of updates.

---

### Step 1 — Per-agent tick

For each agent (in sorted order), do:

#### 1.1 Read desired control

- Read `agent.control` (desired) = `(vx_des, vy_des, omega_des)`
    
- If missing, treat as zero.
    

Also apply a policy:

- If agent is **Idle**, desired control should be treated as zero **even if something left stale values**. This prevents “ghost motion.”
    

So:

- `u_des = agent.control if state != Idle else (0,0,0)`
    

This is a _domain-policy_ that stabilizes the sim.

#### 1.2 Integrate using KinematicsModel

Call the strategy:

- `(new_pose, new_twist) = kinematics.integrate(agent, u_des, dt)`
    

You already documented precedence inside kinematics:

- accel clamp first
    
- speed clamp second
    
- Euler integrate
    
- yaw normalize
    

Integrator should not re-clamp unless you’re doing defensive assertions.

#### 1.3 Static safety check against the map

This is the “don’t walk through walls” gate.

- Convert `new_pose (x,y)` to map cell index:
    
    - `cell = grid.world_to_cell(new_pose.x, new_pose.y)`
        
- Reject if:
    
    - Out-of-bounds (OOB)
        
    - Unknown (`-1`) or occupied (≥50)
        
    - (optionally) inflated obstacles already included in grid
        

**If rejected:**

- Keep previous pose (no movement)
    
- Set twist to zero `(0,0,0)`
    
- Set state to **Blocked**
    
- Record rejection:
    
    - agent_id
        
    - reason (OOB / occupied / unknown)
        
    - offending pose/cell
        
    - tick time
        

This gives you great debugging and KPI hooks (“blocked time”, “rejections per tick”).

**Important semantic detail:**  
This is not “collision resolution,” it’s “don’t enter forbidden space.”

#### 1.4 Optional: agent-agent micro-policy (minimal)

Only do something tiny and deterministic if you detect near-overlap **after** integration:

- If distance between two agents < ε:
    
    - either set twist to zero for the “later” agent in sorted order
        
    - or apply a tiny deterministic nudge (e.g., push along +x scaled by agent_id hash)
        

But keep it **Phase F** and minimal because:

- ORCA is responsible for multi-agent avoidance
    
- The integrator should not become a second planner
    

If you implement this, document it clearly as an emergency stabilizer.

#### 1.5 Stage the update (don’t commit yet)

Create a “next agent state” object:

- `updated_agent = copy(agent)`
    
- updated pose/twist/state/timestamps updated
    
- desired control may remain unchanged (but actual twist is updated)
    

Then call something like:

- `WorldModel.upsertAgent(updated_agent)` **into a staging buffer**  
    (or integrator maintains `pending_updates[agent_id] = updated_agent`)
    

Do **not** publish or mutate the live world state yet.

---

### Step 2 — Commit boundary (end of tick)

After all agents are processed:

- `WorldModel.commitTick()`
    

This should:

- swap the staged agents into the “current” state atomically
    
- update tick time
    
- clear staging buffer
    

**Rule:** no publish occurs until after commit.  
This prevents “half old agents, half new agents” snapshots.

---

## What to write in `integrator.py` (structure)

### A) A class or function with a single entry point

Something like:

- `class DynamicsIntegrator:`
    
    - `__init__(world_model, kinematics, collision_checker=None)`
        
    - `tick(dt, now)` or `step(dt)`
        

### B) A deterministic iteration section

- extract agents
    
- sort by agent_id
    
- log the order once (at startup or first tick)
    
    - This satisfies your “order logged once to verify.”
        

### C) A per-agent update routine

Split into helpers so it stays readable:

- `_get_desired_control(agent)`
    
- `_apply_kinematics(agent, u_des, dt)`
    
- `_static_safety_gate(new_pose)`
    
- `_handle_rejection(agent, reason)`
    
- `_stage_update(agent_next)`
    

### D) A rejection counter + reason log

Maintain:

- `rejections_total`
    
- `rejections_by_reason`
    
- optionally per-agent counters
    

At minimum, record:

- tick time
    
- agent_id
    
- reason
    

This is your “done when: rejections counted and recorded.”

---

## Clamping rules (where they live)

Document this in `integrator.py` too, even if it’s implemented inside `KinematicsModel`:

**Clamping precedence**

1. Accel clamp (toward desired)
    
2. Speed clamp
    

Integrator doesn’t need to do the math; it just states the contract and depends on kinematics to implement it.

---

## Determinism checklist (how you confirm “same inputs → same outputs”)

To verify determinism, make sure:

- iteration order is sorted and stable
    
- no use of random numbers (unless seeded and documented)
    
- no dependence on dict iteration order (sort keys explicitly)
    
- no time.now / wall-clock usage (only `/clock` sim time)
    
- commit happens once after all updates
    

A cheap verification:

- log the ordered agent_id list once
    
- run the same scenario twice and compare final agent poses/twists
    

---

## Common pitfalls (avoid them now, save hours later)

- **Mutating agents in-place while iterating**  
    → causes order-dependent cascades and nondeterminism.
    
- **Publishing during the loop**  
    → consumers see mixed-tick state.
    
- **Trying to resolve agent-agent collisions here**  
    → becomes a second ORCA and breaks your architecture.
    
- **Treating “Idle” as still accepting stale control**  
    → agents drift when they shouldn’t.
    
- **Not recording rejection reasons**  
    → you’ll have “it got stuck” reports with no forensic trail.
    

---

## “Done when” mapped to actual behaviors

- ✅ Deterministic order: sorted `agent_id`; order logged once
    
- ✅ No publish until after commit: staging buffer + `commitTick()`
    
- ✅ Rejections counted + reason recorded
    
- ✅ Static safety gate prevents entering blocked/OOB cells
    
- ✅ Integrator semantics are consistent with kinematics clamping contract
    

---

If you implement it this way, your integrator becomes a crisp “tick function” that’s easy to test: given a frozen WorldModel + controls + dt, it produces the next WorldModel **exactly** the same every time. That’s the kind of boring you can build a whole sim on.