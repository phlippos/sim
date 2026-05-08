# Warehouse Multi-Agent Navigation Simulator

## 1. Overview

This project implements a ROS 2 warehouse simulation for studying multi-agent path planning
and collision avoidance. Five autonomous agents navigate a grid map to fulfill pick-and-drop
orders while sharing space. The central research question is: **how much does each layer of
coordination — WHCA\* path routing, corridor token management, and ORCA reactive avoidance —
contribute to throughput, safety, and schedule adherence?**

The answer is quantified through a 4-policy ablation study (180 runs, 3 maps × 3 load levels ×
5 random seeds). The full system (WHCA\* + Tokens + ORCA) is compared against progressively
stripped-back baselines. Key metrics are throughput (orders/h), cycle-time p95, time-to-collision
p5, minimum neighbour distance p5, gridlock count, schedule adherence, and agent utilisation.

---

## 2. Architecture diagram

```mermaid
flowchart LR
    WS[world_server] -->|/world/agents_state| ORCA[local_controller_orca × N]
    WS -->|/map TRANSIENT| RS[reservation_server]
    WS -->|/map TRANSIENT| RN[router_node]
    WS -->|/map TRANSIENT| SR[scenario_runner]
    WS -->|/map TRANSIENT| KPI[kpi_accumulator]

    ORCA -->|/agents/agentN/cmd_vel| WS
    ORCA -->|/orca/agent_N/debug| KPI

    RS -->|/markers/reservations 1Hz| RVIZ
    RS -->|/markers/corridor_tokens 1Hz| RVIZ

    RN -->|/plan_paths srv| SR
    AN[allocator_node] -->|/allocate_tasks srv| SR

    SR -->|/world/map_changes| WS
    SR -->|/telemetry/run_metadata TRANSIENT| KPI
    SR -->|/telemetry/run_end| KPI
    SR -->|/telemetry/order_event| KPI
    SR -->|/telemetry/kpis 2Hz| MON((monitor))

    DD[deadlock_detector] -->|/telemetry/deadlock_event| KPI

    KPI -->|/telemetry/kpis 2Hz| MON
    KPI -->|writes kpis.csv| FS[(file system)]
```

---

## 3. Topic & QoS table

| Topic | Type | QoS Reliability | QoS Durability | Publisher | Subscriber(s) |
|---|---|---|---|---|---|
| `/map` | `OccupancyGrid` | RELIABLE | TRANSIENT\_LOCAL | `world_server` | `reservation_server`, `router_node`, `scenario_runner`, `kpi_accumulator` |
| `/world/agents_state` | `AgentsStateArray` | BEST\_EFFORT | VOLATILE | `world_server` | `local_controller_orca` × N, `scenario_runner`, `kpi_accumulator` |
| `/agents/agentN/cmd_vel` | `Twist` | RELIABLE | VOLATILE | `local_controller_orca` | `world_server` |
| `/orca/agent_N/debug` | `OrcaDebug` | BEST\_EFFORT | VOLATILE | `local_controller_orca` | `kpi_accumulator` |
| `/telemetry/run_metadata` | `RunMetadata` | RELIABLE | TRANSIENT\_LOCAL | `scenario_runner` | `kpi_accumulator` |
| `/telemetry/run_end` | `String` | RELIABLE | VOLATILE | `scenario_runner` | `kpi_accumulator`, orchestrator |
| `/telemetry/order_event` | `String` | RELIABLE | VOLATILE | `scenario_runner` | `kpi_accumulator` |
| `/telemetry/kpis` | `KPISummary` | RELIABLE | VOLATILE | `scenario_runner`, `kpi_accumulator` | monitor |
| `/telemetry/deadlock_event` | `String` | RELIABLE | VOLATILE | `deadlock_detector` | `kpi_accumulator` |
| `/world/map_changes` | `MapChange` | RELIABLE | VOLATILE | `scenario_runner` | `world_server` |
| `/markers/reservations` | `MarkerArray` | BEST\_EFFORT | VOLATILE | `reservation_server` | RViz |
| `/markers/corridor_tokens` | `MarkerArray` | BEST\_EFFORT | VOLATILE | `reservation_server` | RViz |
| `/plan_paths` | `PlanPaths.srv` | RELIABLE | — | — (service) | `scenario_runner` calls `router_node` |
| `/allocate_tasks` | `AllocateTasks.srv` | RELIABLE | — | — (service) | `scenario_runner` calls `allocator_node` |
| `/reservation/can_reserve` | `ReservationCanReserve.srv` | RELIABLE | — | — | `router_node` calls `reservation_server` |
| `/reservation/commit` | `ReservationCommit.srv` | RELIABLE | — | — | `router_node` calls `reservation_server` |
| `/reservation/release` | `ReservationRelease.srv` | RELIABLE | — | — | `scenario_runner` calls `reservation_server` |
| `/reservation/query_slot` | `QueryReservationSlot.srv` | RELIABLE | — | — | debug clients |

---

## 4. Quickstart

**Step 1 — Clone and install dependencies**
```bash
cd ~/WareHouseSim/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
```

**Step 2 — Build**
```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

**Step 3 — Single run (full system, warehouse\_a, medium load)**
```bash
ros2 launch warehouse_bringup bringup.launch.py \
  map_name:=warehouse_a seed:=42 \
  control_mode:=active policy_tag:=full \
  run_duration_s:=120.0 use_rviz:=false
```

**Step 4 — Smoke test (2 runs, ~5 min)**
```bash
python3 scripts/run_experiments.py \
  --matrix scenarios/experiment_matrix.yaml --smoke
```

**Step 5 — Aggregate results**
```bash
python3 scripts/aggregate_results.py \
  --input /tmp/warehouse_runs \
  --output /tmp/warehouse_runs/aggregated.csv
```

**Step 6 — Generate figures**
```bash
jupyter nbconvert --to notebook --execute analysis/figures.ipynb \
  --output analysis/figures_executed.ipynb
```

---

## 5. Key results

### Throughput by policy

![Throughput](analysis/figures/fig1_throughput.png)

The full system (D: WHCA\* + Tokens + ORCA) consistently achieves the highest throughput across
all maps and load levels. Gains are most pronounced under high load on Map B (cross corridors)
where the token manager prevents corridor deadlocks.

### Safety metrics

![Safety](analysis/figures/fig3_safety.png)

ORCA reactive avoidance significantly increases TTC p5 and minimum-distance p5 compared to the
baseline (Cohen's d > 0.8 on Map C dense shelving). The token manager alone (Set C) provides
partial safety improvement by ordering corridor access.

---

## 6. ORCA tuning cookbook

| Symptom | Likely cause | Parameter | Direction |
|---|---|---|---|
| Agents collide despite ORCA ON | τ too small | `tau` | increase |
| ORCA causes excessive detours | τ too large | `tau` | decrease |
| Agents oscillate side to side | k too large | `k_neighbors` | decrease |
| ORCA barely activates | TTC gate too strict | `tau` | decrease |
| Schedule deviation grows | λ too small | `bias_lambda` | increase |
| Throughput drops with ORCA ON | ORCA overriding good paths | `bias_lambda` | increase |

Parameters are set in the scenario YAML under `avoidance_config` or in
`src/local_controller_orca/config/orca.yaml`.

---

## 7. Known limitations & future work

- **Nav2 integration hook** — the flow-field planner can be replaced by a Nav2 DWB or TEB
  controller via the `/plan_paths` service interface; the rest of the pipeline is unchanged.
- **RL-based allocator** — the FIFO allocator in `warehouse_allocator` can be swapped for an
  RL policy trained offline; only the `/allocate_tasks` service signature must match.
- **3D kinematics** — agents currently move in 2D; adding a height dimension requires only
  changes to `world_server` integrator and the ORCA velocity-obstacle geometry.
- **Battery model** — the `BatteryModel` infrastructure is designed (see `ScenarioConfig`) but
  disabled; enabling it adds charging-station detours and affects utilisation metrics.

---

## 8. Reproduce checklist

Run the full smoke + repro check with a single command:

```bash
make repro
```

This executes:
```bash
python3 scripts/repro_check.py \
  --run_id full_medium_warehouse_a_s42 \
  --output_dir /tmp/warehouse_runs
python3 scripts/repro_check.py \
  --run_id whca_tokens_high_warehouse_b_s99 \
  --output_dir /tmp/warehouse_runs
```

Expected output (example values, tolerances in brackets):
```
[repro] throughput:              orig=42.3  new=42.1  delta=0.2  tol=0.5  [OK]
[repro] cycle_p50:               orig=8.41  new=8.39  delta=0.02 tol=0.1  [OK]
[repro] schedule_adherence_mean: orig=1.23  new=1.25  delta=0.02 tol=0.1  [OK]
[repro] gridlock_count:          orig=0     new=0     delta=0    tol=0    [OK]
[repro] PASS
```
