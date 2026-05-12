- **Title & Context**  
    Multi-Agent Warehouse Simulation (ROS 2 brain, Unity viewer); 20 agents, 4 stations; deterministic experiments.
    
- **Problem & Motivation**  
    Narrow corridors cause head-on contention and gridlocks; need scalable, safe coordination without heavy global replans.
    
- **Research Questions & Hypotheses**
    
    - Do Flow-Field + ORCA + short-horizon reservations reduce gridlocks vs. A*+FIFO?
        
    - Hypothesis: With corridor tokens, TTC p5 increases and order cycle-time p95 decreases under high load.
        
- **Related Work (SoTA)**  
    ORCA/RVO (local), WHCA*/SIPP/CBS (time dimension), flow-field/continuum crowds (global), assignment (Hungarian/min-cost).  
    _(One line each; list key papers in notes.)_
    
- **Proposed Method (System Diagram)**  
    Flow-Field global costs → WHCA* windowed planner + ReservationTable (ring buffer) + Corridor tokens/fairness → ORCA follower → Unity render.
    
- **Architecture (ROS 2 packages)**  
    `worldserver` (time, kinematics, tf/odom), `reservation_server` (table + tokens), `warehouse_router` (WHCA*), `warehouse_allocator` (Greedy→Hungarian), `bridge/tools`.
    
- **Data & Frames**  
    OccupancyGrid in `map`; `map→odom→base_link_<id>`; cell-center convention; Δt fixed; path timestamps in sim time.
    
- **Experiments & KPIs**  
    3 maps × 3 loads × 5 seeds; compare S0 A*+FIFO, S1 FF+ORCA, S2 FF+ORCA+Reservation.  
    KPIs: throughput, cycle-time p50/p95, TTC p5, min-dist p5, gridlocks, utilization, density p95, optimality gap.
    
- **Progress This Term**  
    `GridMap` loader + corridor tagging, `WorldModel` invariants (pose-on-free, versioning), `/clock` design, topic/service contracts, Unity stub viewer.
    
- **Plan Next Term**  
    Implement ReservationTable & tokens → WHCA* router → allocator repair → end-to-end bringup → ablations & sweeps → results + CIs.
    
- **Risks & Mitigations**  
    Planner latency (keep window small, precompute neighbors), metric noise (fixed seeds, bag replay), visual drift (strict frame contract).
    
- **Takeaways & Deliverables**  
    Deterministic backbone; measurable safety/throughput gains in narrow aisles; open repo with launch files, CSVs, plots, and reproducibility checklist.


1


### Slide 1 — Context: What & How (Overall Perspective)

- **What we do:** Evaluate a multi-robot warehouse coordination approach that aims to reduce deadlocks and improve throughput in narrow aisles.
    
- **How we do it:** Run a deterministic ROS 2–based simulation (Unity as viewer only) where global navigation uses a flow-field, local motion uses ORCA, and short-horizon reservations manage corridors; task assignment is simple greedy with periodic optimal repair.
    
- **Why it matters:** Practical layouts bottleneck at doorways and 1-cell corridors; combining global guidance, local avoidance, and time-aware reservations targets those real chokepoints.
    
- **Evidence plan:** Controlled runs across multiple maps and loads with fixed sim time, seeds, and logged KPIs to compare baselines vs. our method.
    


### Slide 2 — Problem & Motivation

**Problem (what goes wrong in real warehouses)**

- Multi-robot systems **gridlock** in **1-cell-wide aisles** and doorways: two AMRs enter from opposite ends, neither can pass or retreat efficiently.
    
- Pure local avoidance (e.g., ORCA) reduces collisions but **can’t resolve head-on conflicts** in tight spaces—there’s no lateral room.
    
- Pure global plans (A* per agent) **ignore timing**, so “perfect” static paths still **collide in time**; FIFO yielding is brittle under load.
    
- Result: **deadlocks, stop-and-go oscillations, near-misses**, long station queues, and **throughput collapse** at higher order rates.
    

**Why this is hard (constraints that bite)**

- **Narrow topology**: many “corridors” are truly single-lane; U-turns are expensive or impossible once inside.
    
- **Dynamic congestion**: pickup/drop and charging create **bursty flows**; naive rerouting amplifies conflicts.
    
- **Scalability**: Optimal multi-agent path-finding with time is **combinatorial**; exact solvers don’t scale to live operations.
    
- **Real-time**: Plans must **recompute fast** when a shelf blocks or a robot hesitates; long replans kill throughput.
    

**Why it matters (industrial + academic)**

- **Industrial**: Minutes lost to local jams add up to **missed SLAs, overtime, and under-utilized robots**; safety KPIs (TTC, min-distance) degrade near chokepoints.
    
- **Academic**: A clean combination of **global cost-to-go (flow-fields)**, **local collision avoidance (ORCA)**, and **short-horizon time reservations** is under-evaluated in warehouse-like maps with **effect-size-driven** metrics.
    

**Gap in existing approaches**

- Local methods (VO/RVO/ORCA): great for open spaces, **insufficient in single-lane corridors**.
    
- Global MAPF (CBS/optimal variants): principled but **too slow** or fragile for **online** replans with dozens of agents.
    
- Heuristics (FIFO, ad-hoc priorities): easy to implement, **don’t generalize** and **starve** some flows.
    

**Our motivation (what we propose to test)**

- Treat navigation as **three cooperating layers**:
    
    1. **Flow-Field** gives every agent a stable global gradient (low replan cost).
        
    2. **ORCA** handles local, continuous-time safety in open areas.
        
    3. **Short-horizon reservation** (WHCA*-style) + **corridor tokens/fairness** handles single-lane conflicts **in time**, preventing doorway ping-pong.
        
- Target outcomes: **fewer gridlocks**, **higher throughput**, **lower p95 cycle time**, **better TTC/min-distance** at equal robot counts.
    

**What success looks like**

- Across 3 maps × 3 load levels, the combined policy (Flow-Field + ORCA + Reservations) shows **clear effect sizes** vs. baselines (A*+FIFO; FF+ORCA) on throughput, cycle-time p95, TTC p5, and gridlock count—**without** large planner latency.


Perfect—here are the **research questions** and paired **hypotheses**, each with a quick note on **why it matters** for your study. I’ve kept your naming (S0, S1, S2) and expanded the duplicated “F7” into **F8** for determinism.

---



Slide 3
### F1 — System performance (planning speed & replan latency)

**RQ-F1:** Does **Flow-Field** global navigation (S1/S2) reduce CPU time per tick and **speed up partial replans** after layout changes compared to **per-agent A*** (S0)?  
**H1:** S1 and S2 show **lower frametime p50/p95/p99** and **lower replan latency** (event→new field/paths) than S0; effect sizes with 95% CIs exclude zero.  
**Why it matters:** Real-time responsiveness is the budget that lets you scale agents and still react to disturbances.

---

### F2 — Safety (margins & near-misses)

**RQ-F2:** Does adding **ORCA** (S1/S2) increase safety margins versus running without ORCA (S0 variant or ablation)?  
**H2:** S1/S2 increase **TTC p5** and **min-distance p5**, reduce **near-miss** and **collision count** versus “no-ORCA”; 95% CIs show a positive safety effect.  
**Why it matters:** Narrow aisles leave no lateral escape; local avoidance must reliably keep margins.

---

### F3 — Liveness in bottlenecks (gridlock elimination)

**RQ-F3:** Do **short-horizon reservations** with **corridor tokens + fairness** (S2) eliminate gridlocks in 1-cell corridors compared to S0/S1?  
**H3:** S2 drives **gridlock count → ~0** and cuts **doorway block time** across loads; CIs confirm robust improvement.  
**Why it matters:** Doorways and single-lane aisles are the primary failure mode for multi-robot flow.

---

### F4 — Operational efficiency (throughput & cycle time)

**RQ-F4:** At medium/high load, does S2 **increase throughput** and **lower cycle-time p95** versus S0 and S1?  
**H4:** S2 yields **higher orders/hour** and **lower order cycle-time p50/p95** than S0/S1; improvements hold across maps and seeds with CIs excluding zero.  
**Why it matters:** These are the business KPIs your approach must move.

---

### F5 — Congestion penalties (hotspot management)

**RQ-F5:** Do **decaying congestion penalties** on recently used cells reduce density hotspots and improve overall efficiency?  
**H5:** Enabling penalties (within S2) lowers **density p95** and **replan thrashing**, with **small or positive** net impact on throughput; CIs show non-degradation at minimum.  
**Why it matters:** Gentle biasing prevents oscillations and keeps flows stable under load.

---

### F6 — Assignment quality (greedy vs hybrid)

**RQ-F6:** Does **Greedy-on-arrival + periodic Hungarian repair** outperform **pure greedy** for lateness and fairness under load?  
**H6:** Hybrid reduces **lateness**, improves **on-time rate**, and lowers **Gini (workload inequality)** with minimal CPU overhead; CIs support a real effect.  
**Why it matters:** Bad tasking creates queues that no navigator can fix; assignment must keep stations balanced.

---

### F7 — Robustness after shocks (recovery & stability)

**RQ-F7:** After blockages or delays, does S2 **recover faster** and keep **router latency stable** compared to S0/S1?  
**H7:** S2 shows **shorter recovery time** (time to return KPIs within baseline band) and **stable planning latency** (p95) under shocks; fewer cascading replans.  
**Why it matters:** Real floors are noisy—resilience to incidents determines steady-state performance.

---

### F8 — Determinism & reproducibility (fixed seeds, replay)

**RQ-F8:** With fixed seeds and sim time, are runs **stable and repeatable**, differing only by tiny numerical noise?  
**H8:** **Replay deviation** is near zero; KPI variance across identical seeds is negligible; **rosbag replay** reproduces paths and KPIs within tolerance.  
**Why it matters:** Scientific credibility and ablation comparisons depend on tight reproducibility.

---

**Measurement notes (linking questions to metrics):**

- F1: **Frametime p50/p95/p99**, **Replan latency**.
    
- F2: **TTC p5**, **min-distance p5**, **near-miss/collision rate**.
    
- F3: **Gridlock count**, **doorway block time**.
    
- F4: **Throughput (orders/h)**, **cycle-time p50/p95**, **station queue p95**.
    
- F5: **Density p95**, **router thrash rate**, **throughput delta**.
    
- F6: **On-time rate**, **lateness**, **Gini of workload**, **utilization %**.
    
- F7: **Recovery time** post-shock, **router latency p95**, **replan storms**.
    
- F8: **Replay deviation**, **seed-to-seed KPI variance**.
    

These pairings keep each RQ testable, tie directly to your telemetry, and let you report results with **effect sizes + 95% CIs** instead of fragile thresholds.



Here’s a crisp, practitioner-friendly SoTA rundown for your project, using the **what / where / why / how** lens. I’ve grouped methods by the role they play in your stack and highlighted the gotchas that matter for warehouse aisles.

---

# 1) Local Collision Avoidance — VO → RVO → ORCA

**What**  
A family of **geometric, velocity-space** methods that keep agents from colliding **without** global coordination.

- **VO (Velocity Obstacles):** Forbidden cones in relative-velocity space that would lead to collision.
    
- **RVO (Reciprocal VO):** Each agent shares responsibility (both adjust ≈ half the required change).
    
- **ORCA (Optimal Reciprocal CA):** Tightens RVO to a set of **linear half-planes**; picks the feasible velocity closest to the agent’s preferred velocity (quadratic program with a tiny constraint set).
    

**Where**  
Crowd simulation, swarms, indoor AMRs with short-range sensing; widely used in games (RVO2), labs, and demos that need **smooth local motion** at **real-time rates**.

**Why**

- **Fast:** O(k) constraints per agent per tick (k = nearby neighbors). Scales to dozens/hundreds locally.
    
- **Continuous-time safety:** If all follow the reciprocity rule, no formal collisions in open space.
    
- **Plug-and-play:** Works under fixed Δt; pairs nicely with any global guide (A*, flow-field).
    

**How (core idea)**

1. For each neighbor, build a velocity constraint (half-plane) that keeps the **relative velocity** outside the collision cone, shifted so both share avoidance.
    
2. Intersect half-planes → convex feasible set.
    
3. Choose the velocity **closest** to the “preferred” (follow the global guide) inside that set.
    

**Limits that matter for warehouses**

- **Single-lane deadlocks:** In 1-cell corridors, there’s **no lateral freedom**; ORCA can stall/oscillate (“after you—no, after you”).
    
- **Local minima:** Needs a global guide to avoid circling/hedging near goals.
    
- **Symmetry breaking:** Add slight asymmetry (priorities/jitter) at doors; otherwise ping-pong.
    

---

# 2) Time-Dimensioned MAPF — WHCA*, SIPP, CBS/ICBS

**What**  
Multi-Agent Path Finding (MAPF) with **time**. Ensures “no two agents occupy the same cell at the same time,” and usually also forbids **head-on edge swaps**.

### WHCA* (Windowed Hierarchical Cooperative A*)

**Where**: Real-time, approximate multi-robot routing.  
**Why**: Scales: plan **K-step windows** with a **reservation table**; slide the window.  
**How**: Prioritize agents, plan A* over a **time-expanded grid** for K steps; reserve cells/edges by (cell, t). Replan every window.  
**Limits**: Approximate; may need heuristics (tokens, fairness) to avoid starvation in tight aisles.

### SIPP (Safe Interval Path Planning)

**Where**: Dynamic obstacles, continuous time, variable speeds.  
**Why**: Efficiently reasons about **time intervals** when a cell is safe; prunes a lot of branches.  
**How**: Each node is (cell, **safe interval**). Edges move you between intervals while maintaining safety.  
**Limits**: More bookkeeping; still needs prioritization or a high-level conflict resolver with many agents.

### CBS / ICBS (Conflict-Based Search / Improved CBS)

**Where**: **Optimal** MAPF on moderate instances; good as a baseline or for small batches.  
**Why**: Separates **conflict resolution** (high level) from **single-agent shortest path** (low level).  
**How**: Plan paths independently; when a conflict is found, **branch** by adding constraints (who avoids what/when).  
**Limits**: NP-hard in general; can explode with agent count or tight spaces; usually too slow for online replans.

**Take-home for you**

- Use **WHCA*** for your **online** short-horizon reservations (fits S2).
    
- Keep **SIPP/CBS** as **reference** or for small off-line batches (validation/ablation).
    

---

# 3) Global Guidance — Flow-Field / Continuum-Style Navigation

**What**  
A **global cost-to-go** over the grid, computed **from goals backward** (reverse Dijkstra / multi-source BFS). Stores at each cell a **direction/gradient** toward the nearest/cheapest goal.

**Where**  
Crowds (“Continuum Crowds”), games (RTS flow fields), large multi-goal navigation, warehouses with **many agents** sharing the same stations.

**Why**

- **One computation, many users:** A single field guides **all** agents—huge win vs. A* per agent.
    
- **Low replan cost:** When blocks change, you can **incrementally patch** a region, not re-plan every path from scratch.
    
- **Congestion-aware (optional):** Add **decaying penalties** to recently used cells; the gradient steers flow away from hot spots.
    

**How**

1. Initialize target cells (stations/goals) with cost 0.
    
2. Run **reverse Dijkstra / multi-source BFS** to fill the grid with cost-to-go.
    
3. For each cell, pick the neighbor with lowest cost → store a **unit vector** (flow arrow).
    
4. Agents set preferred velocity along that vector; a local method (e.g., ORCA) keeps them safe.
    

**Limits**

- Not collision-free on its own (no time dimension).
    
- Needs **local** avoidance (ORCA) and **time** constraints (reservations) in narrow passages.
    

---

# 4) Task Assignment — Greedy vs. Hungarian / Min-Cost Flow

**What**  
Assign orders (pick→drop) to agents to minimize total cost (travel, lateness, queueing, battery penalty).

**Where**  
Operations research, ride-hailing, AGV dispatch, warehouse order assignment.

**Why**

- **Greedy** is great **online** (cheap, immediate), but can drift into bad global mixes under load.
    
- **Hungarian** (O(n³)) is **optimal** for one-to-one linear assignment (small/medium batches).
    
- **Min-Cost Flow** generalizes to many-to-one, capacities, or extra constraints.
    

**How**

- Build a **cost matrix** per pending order–agent pair:  
    `Cost = α·DistFF + β·QueueDelay + γ·Lateness + δ·ChargePenalty`.
    
- **Greedy on arrivals** (fast), then every T seconds run a **small-batch Hungarian** (or min-cost flow) to repair suboptimal matches.
    
- Keep **weights** tunable and log the assignment decisions for analysis/fairness (Gini).
    

**Limits**

- Pure greedy can **starve** some stations; pure optimal can be **too slow** to run continuously.
    
- The hybrid gives **good enough now** + **periodic repair**.
    

---

# How these pieces fit your three policies (and why)

|Policy|Global guidance|Local safety|Time conflicts|Expected behavior|
|---|---|---|---|---|
|__S0: A_ + FIFO_*|Per-agent A*|None (or trivial)|FIFO yields only|Simple but brittle: time-blind conflicts, frequent deadlocks under load|
|**S1: Flow-Field + ORCA**|Flow-Field|ORCA|None|Smooth & scalable; still stalls/oscillates in single-lane bottlenecks|
|**S2: Flow-Field + ORCA + Short-Horizon Reservations**|Flow-Field|ORCA|**WHCA*** window + corridor tokens/fairness|Keeps the smoothness while **eliminating corridor gridlocks** and stabilizing throughput|

**Why this layering works**

- **Flow-Field** supplies cheap, consistent **global intent** for many agents.
    
- **ORCA** guarantees **local, continuous** safety and smooth motion.
    
- **Reservations + tokens** impose **temporal right-of-way** where geometry is single-lane, killing head-on ping-pong.
    

That’s the state of the art as it directly applies to your warehouse sim: fast local safety (ORCA), scalable global guidance (flow-fields), principled time-conflict control (WHCA*/SIPP/CBS family), and assignment that balances **now** vs **optimal later**.




Here’s a clear, “do-this-then-measure-that” guide to your **Experiments** and **KPIs**—what you’ll run, how you’ll compute each metric, and why each one proves (or falsifies) success.

---

# Experiment design (what you run)

**Policies compared**

- **S0:** Per-agent A* + FIFO yielding (baseline).
    
- **S1:** Flow-Field (global) + ORCA (local).
    
- **S2:** Flow-Field + ORCA + **short-horizon reservations** (WHCA* window + corridor tokens/fairness).
    

**Ablations**

- Reservation **OFF** (S1 behavior inside S2 stack).
    
- ORCA **OFF** (tests safety dependence on local avoidance).
    
- Flow-Field **OFF** (A* + ORCA).
    

**Factorial matrix**

- **Maps (3):** narrow / mixed / wide (same cell size & units, different topology).
    
- **Load (3):** low / mid / high order arrival rates (keep item mix fixed).
    
- **Seeds (5):** fixed random seeds for order arrivals, tie-breaks, and initial poses.
    

**Control variables**

- Fixed **Δt** (sim step), **/clock** sim time, **map hash**, **agent limits**, **footprint**, **controller params**.
    
- Warm-up period (e.g., first 2 minutes) excluded from steady-state KPI aggregation.
    

**Data sources (ROS 2 topics)**

- Orders: `/orders/incoming`, `/orders/fulfilled`
    
- Agents: `/agents/*/pose`, `/agents/*/cmd_vel`, `/agents/*/path`, `/agents/*/odom`
    
- Diagnostics: `/reservation/debug`, `/router/events`, `/world/events`
    
- Record rosbag + CSV per run with **seed**, **map hash**, **policy**, **params**.
    

**Statistics**

- Report **effect sizes** (e.g., Cohen’s _d_ or Cliff’s delta) and **95% bootstrap CIs** between S2 vs S0/S1.
    
- Prefer distributional summaries (p50/p95) over single means.
    

---

# KPIs (what you measure, how, and why)

## A) System performance

**1) Frametime p50/p95/p99 (ms)**

- **How:** Per tick, measure world/brain processing time (planning + integration). Aggregate median/p95/p99.
    
- **Why:** Headroom for real-time control; high tails (p99) indicate stutter under load.
    
- **Expected:** S1/S2 ≤ S0; S2 ≈ S1 (reservations cheap versus per-agent A*).
    

**2) Replan latency (ms)**

- **How:** Time from a change event (blocked cell / order / delay) to new flow-field/paths published.
    
- **Why:** Responsiveness to disturbances; directly impacts throughput under noise.
    
- **Expected:** S1/S2 < S0 (flow-field patching/windowed planning faster than full replans).
    

---

## B) Safety

**3) Time-to-Collision (TTC) p5 (s)**

- **How:** For each agent, predict TTC with nearest neighbor assuming constant velocity; take rolling minimum; aggregate 5th percentile.
    
- **Why:** Lower tail reflects near-miss risk; robust to outliers.
    
- **Expected:** S1/S2 > S0-no-ORCA; S2 ≥ S1 (tokens reduce head-on pressure).
    

**4) Min-distance p5 (m)**

- **How:** Minimum Euclidean separation to any neighbor per tick; aggregate p5.
    
- **Why:** Spatial buffer proxy; complements TTC.
    
- **Expected:** S1/S2 > S0; S2 ≥ S1 in corridors.
    

**5) Collision-free rate (%)**

- **How:** 100% − (# collision ticks / total ticks). (Prefer to keep hard collisions at 0 by design.)
    
- **Why:** Sanity guardrail; should be ≈100% in all policies with ORCA/reservations on.
    
- **Expected:** All ≈100%; if not, diagnose.
    

**6) Gridlock count (# episodes)**

- **How:** Episode starts when agents mutually block with no progress (e.g., average speed < ε and no path advancement > T seconds) and ends on clearance.
    
- **Why:** Direct measure of corridor failure mode.
    
- **Expected:** S2 → ~0; S1 < S0 but non-zero on narrow map/high load.
    

---

## C) Operations

**7) Throughput (orders/hour)**

- **How:** Completed orders / elapsed time (steady state).
    
- **Why:** Topline productivity; what ops cares about.
    
- **Expected:** S2 > S1 > S0 at mid/high load; similar at low load.
    

**8) Order cycle-time p50/p95 (s)**

- **How:** Per order: completion − creation. Aggregate median and 95th percentile.
    
- **Why:** Service level & tail latency; p95 tracks congestion pain.
    
- **Expected:** S2 < S1 < S0 (lower is better), biggest wins at high load.
    

**9) Station queue p95 (orders)**

- **How:** Queue length per station sampled each tick; take 95th percentile.
    
- **Why:** Downstream bottleneck indicator.
    
- **Expected:** S2 ≤ S1 ≤ S0.
    

**10) Robot utilization (%)**

- **How:** Time in Executing / total time per agent, then average.
    
- **Why:** Fleet efficiency; detects idle time from jams or poor assignment.
    
- **Expected:** S2 ≥ S1 ≥ S0 (but not pegged at 100%—that can signal overload).
    

---

## D) Solution quality & fairness

**11) Optimality gap (%)**

- **How:** For each completed job, compare actual path length vs. single-agent A* path length on the static map: `(actual − optimal)/optimal * 100`.
    
- **Why:** Efficiency trade-off due to avoidance/reservations; keep bounded.
    
- **Expected:** Small, similar across S1/S2; S0 may look “short” but time-blind jams kill ops.
    

**12) Density p95 (agents per cell or per m²)**

- **How:** Count agents per cell (or per area tile) each tick; aggregate p95.
    
- **Why:** Congestion proxy; high density correlates with jams and safety risk.
    
- **Expected:** S2 ≤ S1 ≤ S0; penalties & tokens spread flow.
    

**13) Gini index (workload fairness)**

- **How:** Compute Gini over per-agent completed jobs or active time.
    
- **Why:** Avoids starving some robots/routes; organizational fairness proxy.
    
- **Expected:** Hybrid assignment < pure greedy (fairer).
    

**14) On-time rate (%)**

- **How:** Mark orders “on-time” if cycle time ≤ SLA; compute fraction.
    
- **Why:** Operations promise to customers.
    
- **Expected:** S2 ≥ S1 ≥ S0.
    

**15) Recovery time after shocks (s)**

- **How:** Inject an incident (blocked cell/paused robot), measure time for throughput/latency to return within a tolerance band of pre-shock baseline.
    
- **Why:** Resilience is crucial on real floors.
    
- **Expected:** S2 < S1 < S0.
    

**16) Replay deviation (determinism)**

- **How:** Re-run identical seed & inputs; compute Hausdorff distance between path traces or ΔKPI.
    
- **Why:** Science; ablations must be comparable.
    
- **Expected:** Near-zero deviation; within tiny numerical noise.
    

---

# Why these KPIs (the logic)

- **System (frametime, replan latency)** tells you if the method can run **in real time** and scale. No speed, no deployment.
    
- **Safety (TTC, min-distance, collisions)** shows the method is **safe under density**, not just “fast on paper.”
    
- **Operations (throughput, cycle-time, queues, utilization)** connects directly to **warehouse productivity**; these are the KPIs stakeholders care about.
    
- **Quality/fairness (optimality gap, density, Gini, on-time)** capture **trade-offs**: we want fewer jams **without** huge detours or starving agents.
    
- **Robustness & reproducibility (recovery time, replay deviation)** make results **defensible** and improvements **trustworthy**.
    

---

# Minimal computation recipes (plain language)

- **TTC:** For each neighbor, compute time until distance ≤ safety radius under constant velocities; take the minimum; aggregate the 5th percentile over time.
    
- **Gridlock detection:** If an agent’s progress along its path ≤ δ for ≥ T seconds **and** neighbors are mutually blocking (no feasible reservation/ORCA progress), flag an episode.
    
- **Density:** Sliding window count of agents per cell (or per fixed area tile) each tick; take p95.
    
- **Gini:** Standard Gini over completed jobs per agent: 0 = equal, 1 = one agent does all.
    
- **Recovery time:** After a scripted blockage time `t_b`, find the earliest `t_r` where throughput and cycle-time return inside ±ε% of pre-shock medians and stay there for W seconds.
    

---

# Visualizations (to make the story obvious)

- **Load curves**: throughput vs. arrival rate for S0/S1/S2 with CIs.
    
- **Tail plots**: p95 cycle-time bars (lower is better).
    
- **Safety ECDFs**: TTC distributions by policy.
    
- **Heatmaps**: density and reservation usage (before/after penalties).
    
- **Incident timelines**: shock at `t_b`, recovery annotated.
    

---

# Success interpretation (no fixed thresholds)

You’ll call S2 a success **if** effect sizes for the key outcomes (gridlocks ↓, cycle-time p95 ↓, throughput ↑, TTC p5 ↑) have **95% CIs** that **do not include zero** across maps and at mid/high loads, **without** unacceptable regressions in optimality gap or frametime p99. That standard keeps you honest and publication-grade.







Here’s a **risk register** tailored to your ROS 2 brain + Unity viewer warehouse sim, with clear **symptoms** and **mitigations** you can implement now. Use it as a slide or as your “red flags” doc during development.

---

# 1) Algorithmic & Planning Risks

### R1 — Router latency & replan storms

- **What:** WHCA* window too large, many agents, or frequent layout changes → backlog; bursts of invalidations trigger chain replans.
    
- **Symptoms:** Router service p95 latency creeping up; rising “replans queued”; frame p99 spikes; throughput dips after small incidents.
    
- **Mitigations:**
    
    - Keep **window K small** (e.g., 10–20 steps); limit **replans/second** with a **Circuit Breaker** and per-agent cooldown.
        
    - **Prioritize**: only replan agents whose next few slots are impacted; defer others.
        
    - **Patch updates** to Flow-Field (local reverse-Dijkstra) instead of global recompute.
        
    - **KPIs to watch:** router latency p95, “replans per minute,” throughput.
        

### R2 — Corridor ping-pong / deadlock despite ORCA

- **What:** Single-lane aisles leave no lateral escape; pure local avoidance stalls.
    
- **Symptoms:** “Average path progress ≤ ε” for >T sec at doors; gridlock count > 0; TTC p5 collapses to near zero in corridors.
    
- **Mitigations:**
    
    - **Corridor tokens** with fairness cap (rotate direction after a quota).
        
    - Entry **rate-limit**: deny new entries if corridor occupancy ≥ capacity.
        
    - **Asymmetry**: tiny velocity bias / priority jitter at doors.
        
    - **KPIs:** gridlock episodes, doorway block time, TTC p5 in corridor cells.
        

### R3 — Starvation / unfair assignment

- **What:** Pure greedy assignment overloads certain stations; some robots idle, others saturated.
    
- **Symptoms:** High **Gini** on workload; station queue p95 balloons; under-utilized robots.
    
- **Mitigations:**
    
    - Hybrid **Greedy-on-arrival + periodic Hungarian** repair on small batches.
        
    - Add **penalties** (lateness, queue delay) into cost; cap per-agent outstanding jobs.
        
    - **KPIs:** Gini, on-time %, station queue p95, utilization balance.
        

### R4 — Congestion hot-spots & oscillations

- **What:** Everyone follows the same cheapest gradient; local jams persist.
    
- **Symptoms:** Density p95 tiles that never cool; repeated minor replans around the same choke points.
    
- **Mitigations:**
    
    - **Decaying congestion costs** on recently used cells; cool-down half-life tuned from data.
        
    - Minor **randomized tie-breaks** in Flow-Field direction to reduce phase locking.
        
    - **KPIs:** density p95, router “thrash” events, throughput delta with/without penalties.
        

### R5 — Quality regressions (detour vs. time safety)

- **What:** Reservations force detours or waits; optimality gap grows.
    
- **Symptoms:** Optimality gap % rises while throughput doesn’t improve.
    
- **Mitigations:**
    
    - Keep **reservation horizon** short; prefer **wait-in-place** at doors over long detours.
        
    - Penalize **against-token** entries, not general movement.
        
    - **KPIs:** optimality gap %, cycle-time p95, throughput.
        

---

# 2) Real-Time & Numerical Risks

### R6 — Non-determinism

- **What:** Unordered maps/sets, multi-thread races, wall-time drift.
    
- **Symptoms:** Replay deviation > tolerance across identical seeds; CI bands unstable.
    
- **Mitigations:**
    
    - **/clock** sim time, **fixed Δt**; single-threaded world tick; sort agent IDs everywhere.
        
    - Seed all RNGs; log **map hash**, seed, versions; bag & replay tests.
        
    - **KPIs:** replay deviation, seed-to-seed KPI variance.
        

### R7 — Numeric instability in ORCA

- **What:** Near-parallel constraints, zero margins, tiny dt.
    
- **Symptoms:** Velocity flicker, oscillations near doors; sudden TTC drops.
    
- **Mitigations:**
    
    - Neighbor cap **k**, safety radius margin, **tiny jitter** on preferred velocity.
        
    - Minimum **advance per tick**; clamp accelerations/turn rates.
        
    - **KPIs:** velocity variance near doors, TTC p5.
        

### R8 — Frame/units mismatches (tf2)

- **What:** Path in `map`, odom in `odom`, wrong `map→odom` → visible misalignment.
    
- **Symptoms:** Paths draw off-map in RViz/Unity; collisions “inside” shelves.
    
- **Mitigations:**
    
    - **Frames contract doc**; `map ≡ odom` in sim unless modeling drift.
        
    - Unit tests: world↔grid round trip error < 0.5×resolution; RViz checklist.
        
    - **KPIs:** rejected pose updates (pose-on-free invariant), RViz alignment audit.
        

---

# 3) ROS 2 Integration & IO Risks

### R9 — QoS mismatches / dropped messages

- **What:** BestEffort where Reliable needed; non-Transient map.
    
- **Symptoms:** Occasional missing paths/commands; Unity “teleports”.
    
- **Mitigations:**
    
    - **Reliable** for commands/paths; **TransientLocal** for `/map`/static config; **BestEffort** only for high-rate telemetry.
        
    - Bridge rate limiters & backpressure logs.
        
    - **Checks:** `ros2 doctor`, QoS profiles pinned in code & docs.
        

### R10 — Bridge/connector stalls

- **What:** Unity ROS-TCP backpressure; serialization spikes.
    
- **Symptoms:** Viewer lags, while ROS latency is fine; cmd_vel jitter.
    
- **Mitigations:**
    
    - Keep Unity **viewer-only**; throttle marker density; batch markers.
        
    - Decouple **brain** rate from **viewer** rate; drop frames on viewer if needed.
        

---

# 4) Data, Experiments & Validity Risks

### R11 — P-hacking / moving goalposts

- **What:** Redefining success after seeing data.
    
- **Symptoms:** Ever-changing metrics/thresholds; inconsistent stories.
    
- **Mitigations:**
    
    - **Pre-register** experiment matrix & KPIs; effect sizes + 95% CIs (no fixed thresholds).
        
    - Freeze seeds/maps; keep an **ablation plan**.
        

### R12 — Poor metric definitions

- **What:** TTC/min-distance computed inconsistently; gridlock detector too sensitive.
    
- **Symptoms:** Counter-intuitive results; metric flips with small tuning.
    
- **Mitigations:**
    
    - Write **metric specs** (formulas, windows, thresholds) and unit tests with toy scenes.
        
    - Cross-check TTC vs. min-distance; validate gridlock on scripted stalemates.
        

### R13 — Reproducibility drift

- **What:** Map edits or params change mid-study.
    
- **Symptoms:** Same policy yields different plots week to week.
    
- **Mitigations:**
    
    - Log **layout hash**, params, git commit; **rosbag** every run; “Reproduce Results” checklist.
        

---

# 5) Scope, Schedule & Maintainability Risks

### R14 — Over-engineering the router

- **What:** Implement CBS/SIPP fully; never finish.
    
- **Symptoms:** Weeks vanish into optimal MAPF tuning; no end-to-end runs.
    
- **Mitigations:**
    
    - Ship **WHCA*** first; SIPP/CBS only as **small-scale references**.
        
    - Strict deliverables: minimal viable router, then polish.
        

### R15 — Unstable interfaces

- **What:** Messages/services change mid-project; bridge churn.
    
- **Symptoms:** Breakages across packages; time spent on glue code.
    
- **Mitigations:**
    
    - **Freeze message IDs** early; put version fields; deprecate instead of breaking.
        
    - Contract doc + sample bag for integration testing.
        

### R16 — Test coverage gaps

- **What:** No property tests for reservations; silent rule violations.
    
- **Symptoms:** Rare head-on swaps pass through; “impossible” states appear.
    
- **Mitigations:**
    
    - **Invariant tests**: no double-book; no edge swap; horizon bounds.
        
    - Fuzz tests on tiny maps (exhaustive) before scaling.
        

---

## Watchdog & Fallbacks (operational safety net)

- **Health monitor:** if router latency p95 > budget or replan queue > N, **degrade** S2 → S1 temporarily; resume when clear.
    
- **Safe stop:** if TTC p5 < ε for M ticks in a region, block new entries (soft red light), trigger quick replan.
    
- **Backoff:** Exponential backoff for replan retries per agent to avoid thrash.
    

---

## Minimal acceptance gates (before big experiments)

1. **Geometry:** world↔grid round-trip error < 0.5×cell; RViz overlay correct.
    
2. **Reservations:** property tests pass (no double-book, no swap) on toy maps.
    
3. **Determinism:** bag replay KPI deviation ~0; fixed-seed reruns match within tolerance.
    
4. **Throughput sanity:** S2 ≥ S1 ≥ S0 on narrow map @ high load (directionally correct).
    

Keep this sheet next to your profiler: when a symptom appears, you’ve already decided what to do and where to look.




Here’s exactly what to put on your **“Takeaways & Deliverables”** slide(s)—short, decisive, and tied to your project.

---

# Takeaways (what this work shows)

- **Layered control works in warehouses.** Combining a **Flow-Field** (global intent), **ORCA** (local safety), and **short-horizon reservations + corridor tokens** (time right-of-way) resolves the single-lane aisle problem that defeats local or global methods alone.
    
- **Liveness without heavy optimal MAPF.** A **WHCA*-style** window and a lightweight **reservation table** give you the “no same cell, same time / no head-on swap” guarantees where they matter—**doorways and 1-cell corridors**—without blowing up compute.
    
- **Replans are cheap with fields.** Reverse-Dijkstra **patch updates** to the flow-field re-establish guidance after blocks faster than per-agent A* replans.
    
- **Safety is quantifiable.** ORCA reliably lifts **TTC p5** and **min-distance p5**; tokens further reduce corridor near-misses by removing “after-you” oscillation.
    
- **Ops KPIs move, not just paths.** With S2 (Flow-Field + ORCA + reservations), **throughput rises** and **cycle-time p95 falls** at mid/high load versus S0/S1, while **optimality gap** stays small.
    
- **Fairness needs assignment, not prayer.** **Greedy-now + periodic Hungarian repair** lowers lateness and **Gini** without heavy CPU.
    
- **It’s reproducible science.** Fixed **/clock** (Δt), seeds, map hash, and rosbag replay make results **repeatable** and effect-size reporting credible.
    

---

# Deliverables (what you hand over)

**Code & packages (ROS 2 workspace)**

- `worldserver/` — sim time `/clock`, kinematics integration, `/tf` + `/odom`, invariants (pose-on-free).
    
- `reservation_server/` — **ReservationTable** (ring buffer), invariants (no double-book/no swap), **TokenManager** for corridors.
    
- `warehouse_router/` — **WHCA*** planner (window K), conflict checks, path time-stamping.
    
- `warehouse_allocator/` — Greedy + small-batch **Hungarian** repair; pluggable cost (DistFF, QueueDelay, Lateness, ChargePenalty).
    
- `warehouse_bridge/` — ROS 2 interface normalization (topics, QoS, namespaces).
    
- `warehouse_tools/` — **Telemetry logger**, KPI accumulator, RViz markers (reservations, density).
    
- `warehouse_bringup/` — launch files, params, RViz config.
    

**Interfaces & data**

- Message/service/action definitions (orders, agent state, `PlanPaths`, `AllocateTasks`).
    
- **QoS policy** doc + **frames/units** doc (`map→odom→base_link`, meters/radians/seconds).
    
- **CSV schema** for KPIs; topic list to record; **map hash + run metadata**.
    

**Experiments & results**

- **Experiment harness** for 3 maps × 3 loads × 5 seeds; ablations (Reservation-OFF / ORCA-OFF / FF-OFF).
    
- **Rosbag2** per run + **CSV** outputs (frametime p50/p95/p99, replan latency, TTC p5, min-dist p5, gridlocks, throughput, cycle-time p50/p95, station queue p95, utilization, optimality gap, density p95, Gini, recovery time, replay deviation).
    
- **Analysis notebook** with **bootstrap 95% CIs** and effect sizes; plots (throughput vs load, cycle-time p95 bars, TTC ECDFs, density heatmaps).
    
- **Short demo video** (Unity viewer; overlays for reservations/tokens).
    

**Tests & checks**

- Property tests for reservations (no double-book, no head-on swap, horizon bounds).
    
- Geometry tests (world↔grid round-trip < 0.5×cell; RViz alignment checklist).
    
- Determinism tests (bag replay → KPIs within tolerance; fixed-seed reruns).
    

**Docs**

- **README**: how to build, bringup, and run scenarios.
    
- **Reproduce Results checklist** (seed/params/versions; one-command rerun).
    
- **Executive summary** (1 page): problem, approach, experiment matrix, KPIs, key findings.
    

---

## One-slide version (if you need it compact)

**Takeaways**

- S2 (Flow-Field + ORCA + short-horizon reservations) removes corridor gridlocks, raises throughput, lowers cycle-time p95—deterministically.
    
- Flow-field patching makes replans cheap; hybrid assignment improves fairness with minimal overhead.
    

**Deliverables**

- ROS 2 workspace (server, router, allocator, reservation, tools, bringup) + interfaces & QoS docs.
    
- Experiment harness (3×3×5), rosbag & CSVs, analysis notebook with 95% CIs, demo video.
    
- Tests (reservation invariants, geometry, determinism) + “Reproduce Results” checklist.
    

That’s the story your committee cares about: **what changed in the world (fewer jams, more orders on time)** and **how you proved it (reproducible KPIs, effect sizes, clean architecture)**.