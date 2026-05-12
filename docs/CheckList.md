S0Awesome—here’s your **updated 4-week / 6-days-per-week** checklist with **#todo** items, now including the **ORCA local controller** (shadow → active) while keeping **ROS-2 brain + Unity viewer-only**. Each day ≈ **5 hours** max.

---

## Week 1 — Foundations (ROS 2 world + Unity wiring)

### Day 1

#todo Create 
 (unity/, ros2_ws/, docs/) and init git [~0.5h]  
#todo ROS 2 ws: create packages `warehouse_msgs`, `warehouse_srvs`, `world_server`, `warehouse_bringup` [~1h]  
#todo Define msgs/srvs: `Order`, `AgentState`, `StartGoal`, `AllocateTasks`, `PlanPaths`, **AgentsStateArray** (compact multi-agent state) [~1.5h]  
#todo QoS policy file (Reliable for cmd/path; BestEffort telemetry; TransientLocal map) [~0.5h]  
#todo Minimal bringup.launch.py (world_server stub + RViz) [~0.5h]

### Day 2

#todo Implement `GridMap` loader (OccupancyGrid import, grid↔world transforms) [~1.5h]  
#todo `WorldModel` skeleton (agents repo, obstacles ref) [~1h]  
#todo Publish `/map` latched; RViz check [~0.5h]  ****
#todo `ClockPublisher` (`/clock` at fixed Δt) with params [~1h]  
#todo Docs: frames/units (map→odom→base_link) [~0.5h]

### Day 3

#todo `Agent` domain (pose/twist limits; Idle/Executing/Blocked) [~1h]  
#todo `KinematicsModel` + `HolonomicKinematics` (Strategy) [~1.5h]  
#todo `DynamicsIntegrator` (deterministic order; clamp) [~1h]  
#todo Unit tests: straight/turn/clamp [~0.5h]  
#todo Wire tick loop in `WorldNode` (no cmds yet) [~1h]

### Day 4

#todo `TfPublisher` + `OdomPublisher`; RViz tf tree sanity [~1h]  
#todo `CommandSubscriber` for `/agents/<id>/cmd_vel` (buffer, age-out 0.5s) [~1h]  
#todo **Publish `/world/agents_state` (AgentsStateArray)** each tick [~1h]  
#todo Teleop sanity: `teleop_twist_keyboard` → odom in RViz [~1h]  
#todo Diagnostics: tick time/publish rates [~0.5h]

### Day 5

#todo Unity project; add ROS-TCP-Connector; set endpoint [~1h]  
#todo `RosSubscriberManager` subscribe `/clock`, `/map`, `/agents/*/odom` [~1h]  
#todo `MapRenderer` (one-shot build from OccupancyGrid) [~1h]  
#todo `DeterministicAnimator` (apply by `/clock`, buffer poses) [~1h]  
#todo Scene smoke: map + one moving agent (from ROS bag/teleop) [~1h]

### Day 6

#todo `SceneCoordinator` (agent registry; EnsureAgent) [~1h]  
#todo `AgentView` prefab + status UI; object pool [~1h]  
#todo `ApplyFrame()` wiring: Coordinator → AgentView transform set [~1h]  
#todo Profiling: stable frame pacing with 10 agents [~1h]  
#todo Doc: Unity time sync policy (no interp beyond tick) [~1h]

---

## Week 2 — Allocator, Reservations, Router (global planning)

### Day 7

#todo `warehouse_allocator` node (`/allocate_tasks`) [~1h]  
#todo `CostFunction` v1 (distance + queue estimate) [~1h]  
#todo `GreedyAssignment` (arrivals) [~1h]  
#todo Unit tests (toy matrices) + param YAML [~1h]  
#todo Log assignment decisions (for analysis) [~1h]

### Day 8

#todo `HungarianAssignment` (batch repair) [~1.5h]  
#todo Switchable strategy via params; small repair interval [~1h]  
#todo Edge cases: infeasible orders; battery penalty stub [~1h]  
#todo Tests: greedy vs hungarian correctness [~1h]  
#todo Bringup.launch: include allocator; service sanity call [~0.5h]

### Day 9

#todo `reservation_server/ReservationTable` (ring buffer K slots) [~1.5h]  
#todo `InvariantChecker` (no double-book; no swap; horizon bounds) [~1h]  
#todo Property tests: random paths vs invariants [~1.5h]  
#todo Commit/release API + microbenchmarks [~1h]

### Day 10

#todo `CorridorDetector` (label width-1 corridors + doors) [~1h]  
#todo `TokenManager` v1 (grant; fairness cap; rotate on drain) [~1.5h]  
#todo Tie tokens into ReservationTable checks (disallow against-token) [~1h]  
#todo RViz markers for tokens (arrow per corridor) [~1h]

### Day 11

#todo `warehouse_router` Planner interface + `WHCAStarPlanner` skeleton [~1h]  
#todo `ManhattanHeuristic` (+ small time bias) [~1h]  
#todo `ConflictDetector` (node & edge conflicts) [~1h]  
#todo `PathTimeStamper` (grid→world; stamp = t0 + i·Δt) [~1h]  
#todo Dry-run: one agent plan with waits across corridor [~1h]

### Day 12

#todo `RouterNode` `/plan_paths` (batch; priority by slack/dist) [~1h]  
#todo Integrate ReservationTable: can_reserve → commit/backoff [~1h]  
#todo Simple retry with different priority on failure [~1h]  
#todo End-to-end: orders→allocate→plan_paths→odom playback on `/clock` [~1h]  
#todo Log router latency p50/p95 (diagnostics) [~1h]

---

## Week 3 — **ORCA local controller** + Bridge + Telemetry

### Day 13

#todo Create package `local_controller_orca` (params: radius, tau, k, max_speed, bias_lambda) [~1h]  
#todo `NeighborIndex` (uniform grid/hash) subscribing to **`/world/agents_state`** [~1h]  
#todo `OrcaSolver` (wrap RVO2 or own impl) + unit tests on simple 2-agent cases [~1.5h]  
#todo Node I/O: subscribe `/agents/<id>/path` & `/clock`; **compute v_pref internally** from path + odom [~1h]  
#todo **Shadow mode**: publish `/orca/<id>/debug` only (no `/cmd_vel` yet) [~0.5h]

### Day 14

#todo Path follower inside ORCA node (closest segment at time t; speed profile) [~1h]  
#todo Blend rule: `v_safe = (1−λ) v_orca + λ v_pref` (config λ) [~1h]  
#todo Safety triggers: act only if TTC<τ or d<r_safe; else pass-through [~1h]  
#todo Add per-agent debug: active neighbors, min TTC, chosen vel [~1h]  
#todo Validate on 5 agents (shadow): logs show improved TTC vs v_pref [~1h]

### Day 15

#todo **Active mode** for 1 agent: wire `/agents/<id>/cmd_vel` → world_server; others shadow [~1h]  
#todo Config flag `control_mode = path_only | path_plus_orca` (per agent) [~1h]  
#todo Multi-agent activation (5→10→20), monitor stability [~1.5h]  
#todo Guardrails: world clamps (speed/accel) match ORCA limits [~0.5h]  
#todo Failure handling: if path missing, revert to zero cmd [~1h]

### Day 16

#todo Telemetry integration: **TTC p5**, min-dist p5 from ORCA debug to KPIAccumulator [~1h]  
#todo Schedule adherence metric: mean |t_arrived − t_planned| [~1h]  
#todo Parameter sweep script (τ, k, λ) small grid; log effects [~1.5h]  
#todo Acceptance check: TTC p5 ↑ with ORCA ON; arrival deviation small [~1.5h]

### Day 17

#todo Unity `PathRenderer` polish (vertex budget; fade) [~1h]  
#todo Unity `MarkerOverlay` for ORCA debug (neighbors rays; safe velocity arrow) [~1.5h]  
#todo Bridge rate-limit for debug topics (protect viewer) [~0.5h]  
#todo Performance pass: ORCA node <1 ms/agent (cap k; grid cell size tuning) [~1h]  
#todo Docs: ORCA tuning cookbook (τ, k, λ; symptoms → fixes) [~1h]

### Day 18

#todo Stress: 20 agents, high load; compare **ORCA OFF vs ON** runs [~1.5h]  
#todo Corridor heavy map: verify no deadlocks (tokens + ORCA) [~1h]  
#todo Tune fairness cap & window K with ORCA active [~1h]  
#todo Update tests: deterministic `/cmd_vel` given fixed bags [~1.5h]

---

## Week 4 — Experiments, Analysis, Repro (with ORCA ablations)

### Day 19

#todo Experiment matrix yaml (3 maps × 3 loads × 5 seeds) [~1h]  
#todo Orchestrator script: run sets & record rosbag + CSV per run [~1.5h]  
#todo Smoke subset (1×1×2) for each policy config [~1h]  
#todo Organize `runs/` with metadata (policy, τ, k, λ, K, seed) [~1.5h]

### Day 20

#todo **Set A:** Baseline (no reservations, no tokens, **ORCA OFF**) [~2h]  
#todo **Set B:** WHCA* w/o tokens (**ORCA OFF**) [~1.5h]  
#todo Quick sanity plots (throughput, cycle p95) to catch anomalies [~1.5h]

### Day 21

#todo **Set C:** WHCA* + tokens (**ORCA OFF**) [~2h]  
#todo **Set D:** WHCA* + tokens + **ORCA ON (final)** [~1.5h]  
#todo Aggregation script: merge CSVs → per-policy tables [~1.5h]

### Day 22

#todo Notebook: bootstrap CIs & effect sizes (throughput, cycle p95, TTC p5, min-dist p5) [~1.5h]  
#todo Generate final figures (CI bars/ribbons) [~1h]  
#todo Unity screenshots: overlays (reservations, tokens, ORCA debug) [~1h]  
#todo Repro check: rerun 2 seeds → KPI deltas < tolerance [~1.5h]

### Day 23

#todo README: quickstart, Mermaid diagrams, topic/QoS table [~1.5h]  
#todo Reproduce checklist script (single command, expected outputs, hashes) [~1h]  
#todo Known limitations & future work (Nav2/RL hooks) [~0.5h]  
#todo Param hygiene (router.yaml, allocator.yaml, orca.yaml, scenarios/) [~1h]  
#todo Final bringup demo (RViz + Unity viewer) [~1h]

### Day 24

#todo Harden property tests (reservations; no swap) [~1h]  
#todo Trim logs/bags; archive best runs; update .gitignore [~1h]  
#todo Final tuning (τ, k, λ, K, fairness) if any metric regresses [~1h]  
#todo Record short demo video; snapshot versions (Unity, ROS, libs) [~2h]

---

### Quick acceptance gates for ORCA

- **Safety:** TTC p5 increases vs ORCA-OFF under same conditions.
    
- **Schedule:** Mean arrival deviation remains small (no big lateness).
    
- **Perf:** ORCA compute < 1 ms/agent (k-cap + grid index).
    
- **Determinism:** Same rosbag → identical `/cmd_vel` streams.
    

This plan keeps each day within ~5 hours, adds ORCA in a safe **shadow → active** ramp, and preserves your original global planning pipeline and experiments.