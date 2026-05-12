Here’s a crisp, no-code plan to ship **`/world/agents_state` (AgentsStateArray)** reliably every tick—what it is, why you need it, where it lives, how to wire it, and exactly what to check before you call it done.

---

## What you’re building (in one sentence)

A single, authoritative **snapshot message per tick** that lists the state of **all agents** in sorted order—pose, twist, FSM state, path info—stamped with **sim time** so downstream nodes (telemetry, ORCA, router debug, Unity HUD) can read the world in one subscription.

---

## Why this topic exists (and not just `/odom`)

- **One message vs. N topics:** cheaper and simpler for loggers/analytics; deterministic ordering within the array.
    
- **Ground truth for KPIs:** TTC/min-dist, utilization, gridlock detection—without reconstructing state from TF.
    
- **Versioned planning context:** carries per-agent `path_version` / `has_active_path` so you can explain behavior in postmortems.
    

---

## Where things go

- **Message definition:** in your shared **`warehouse_msgs`** (or `world_msgs`) package.  
    File: `msg/AgentsStateArray.msg` and `msg/AgentStateLite.msg`.
    
- **Publisher class:** `worldserver/AgentsStatePublisher` (thin adapter).
    
- **Publisher call site:** **inside `WorldNode` tick**, **after** `world.commitTick()` (so you publish the committed snapshot) and in the same tick as `/clock`, `/tf`, and `/odom`.
    

---

## What fields to include (schema guidance)

**AgentsStateArray (top level)**

- `std_msgs/Header header` → `frame_id="map"`, `stamp = current /clock`
    
- `uint32 tick_index` (optional but handy)
    
- `float32 dt` (simulation step)
    
- `string map_hash`, `uint32 map_version`
    
- `AgentStateLite[] agents` (sorted by `agent_id`)
    

**AgentStateLite (per agent)**

- `string agent_id`
    
- `geometry_msgs/Pose2D pose` (x, y, theta in **map**)
    
- `geometry_msgs/Vector3 v_xy` (vx, vy in **map**)
    
- `float32 omega` (rad/s)
    
- `uint8 state` (enum: 0 Idle, 1 Executing, 2 Blocked)
    
- `bool has_active_path`
    
- `uint32 path_version` (0 if none)
    
- (optional) `string goal_id`, `float32 battery` if you track them
    

> Units: meters/radians/seconds, world (map) frame; match your **frames doc**.

---

## How to publish (tick order contract)

1. **Publish `/clock`** to `t = t + Δt`.
    
2. `world.beginTick(t)` → integrator → `world.commitTick()` (builds `TickSnapshot`).
    
3. **Publish `/world/agents_state`** using the snapshot (sorted by `agent_id`).
    
4. Publish `/tf` (odom→base_link) and `/agents/<id>/odom`.
    

> All four use **the same `t`**. No wall-time stamps—ever.

---

## QoS, rate, and size

- **Rate:** once per tick (e.g., 10 Hz if Δt=0.1 s).
    
- **QoS:** Reliable, `KEEP_LAST=10`. (Not latched—this is time-varying.)
    
- **Payload:** 20 agents × ~100 bytes ≈ a few KB per tick → trivial.
    

---

## Consumers (what will read it)

- **Telemetry logger** (KPIs/CSV)—primary consumer.
    
- **Unity HUD** (optional): throughput, cycle time p95, blocked flags.
    
- **Router/ORCA debug**: quick visualization overlays.
    
- **Tests**: deterministic replays compare arrays byte-for-byte.
    

---

## Validation checklist (“done means done”)

-  Topic appears: `ros2 topic echo /world/agents_state` shows **sorted** agent IDs.
    
-  `header.stamp` equals the current `/clock` time; identical to TF/Odom stamps that tick.
    
-  Values match ground truth: positions in **map** frame, yaw normalized, velocities consistent with integrator.
    
-  `has_active_path`/`path_version` reflect WorldModel, and change on (re)assignment.
    
-  No frame/units ambiguity: table matches `docs/frames.md`.
    
-  1000 ticks logged → re-playing rosbag reproduces the same arrays (deterministic order/content).
    

---

## Pitfalls to avoid

- **Publishing before `commitTick()`:** you’ll leak pre-commit state; always publish from the snapshot.
    
- **Unsorted agent arrays:** breaks determinism—**sort by `agent_id`** every time.
    
- **Wall-time stamps:** causes TF extrapolation errors and non-reproducible logs.
    
- **Re-encoding TF from this message:** don’t; TF remains authoritative for transforms.
    

---

## Your #todo list (bite-sized)

1. **Define messages [~15 min]**
    
    - Draft `AgentsStateArray` + `AgentStateLite` with the fields above and enums documented.
        
2. **Update build files [~5 min]**
    
    - Add msgs to `warehouse_msgs` manifests; regenerate headers. (No code here—just the reminder.)
        
3. **Implement publisher class [~15 min]**
    
    - `AgentsStatePublisher`: takes a `TickSnapshot`, maps to message, publishes; enforces **sorted order** and **stamp**.
        
4. **Wire into `WorldNode` [~10 min]**
    
    - After `commitTick()`, call `agents_state_pub.publish(snapshot, t)`; keep it next to TF/Odom publishes.
        
5. **Telemetry smoke test [~10 min]**
    
    - Echo the topic; verify stamps and ordering; spot-check pose vs. RViz.
        
6. **Docs update [~5 min]**
    
    - Add the topic to **`docs/frames.md`** table (frame, stamp, units, consumers).
        

---

Get this out and your analytics/visualization layer will instantly become cleaner: one subscription, deterministic snapshots, and the exact context you need to explain any behavior in the run.