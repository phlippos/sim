mes, units, and time (map → odom → base_link)

This document is the contract for **coordinates, units, and timestamps** across the project. If something disagrees with this file, **this file wins** (or gets updated intentionally).

---

## 1) Frames & transform tree

### Frames that exist

- **`map`** — global, static world frame. The `nav_msgs/OccupancyGrid` lives here.
- **`odom`** — continuous local frame for odometry integration.
  - **In this project phase:** **`map → odom` is identity** (no drift).
- **`base_link_<id>`** — robot body frame for each agent (unique per agent).
- Optional (mention only): **`base_footprint_<id>`** — 2D footprint frame, if needed.

### Transform tree (one-line)


**Policy:** For this project, **`map ≡ odom`** (identity) unless/until we intentionally model localization drift later.

---

## 2) Units & conventions

One place, no surprises:

- **Linear distance:** meters (m)  
- **Angles:** radians (rad)  
- **Time:** seconds (s), **simulation time**
- **Linear velocity:** m/s  
- **Angular velocity:** rad/s  
- **Coordinate system:** right-handed
- **Yaw sign:** positive yaw is **counter-clockwise** (CCW) in the XY plane

### Grid convention
- **OccupancyGrid resolution:** meters per cell (`resolution` = m/cell)
- **Cell centers:** world coordinate of cell `(i, j)` is at **(index + 0.5)** in cell-space.
  - This project treats **cell centers** as the canonical waypoint / path sampling locations.

---

## 3) Grid ↔ world mapping (GridMap guarantees)

This section defines how `OccupancyGrid` + origin/rotation are interpreted.

### Cell → world
- `coord(cell)` returns the **center** of the cell in the `map` frame.

### World → cell
- World positions map to the **containing cell** via **floor**.
- Traversability / blocking:
  - **Unknown** occupancy (`-1`) is treated as **blocked**
  - **Occupied** (≥ 50) is treated as **blocked**
  - Everything else is treated as **free**

### Origin & rotation
- Conversions **must respect** the `OccupancyGrid` origin pose **(x, y, θ)**.
- If **θ ≠ 0**, grid/world conversions rotate accordingly. (No “assume axis-aligned” shortcuts.)

### Inflation policy (note)
- If obstacle inflation is enabled, downstream computations (e.g., corridor/door tagging) are computed on the **inflated** grid, not the raw grid.

---

## 4) Topic ↔ frame matrix

This table is the “tight coupling” between published topics and frames. Keep it accurate: **it is the integration source of truth**.

| Topic                         | Message                          | `header.frame_id` | `child_frame_id` | Notes                                                                          |
| ----------------------------- | -------------------------------- | ----------------- | ---------------- | ------------------------------------------------------------------------------ |
| `/map`                        | `nav_msgs/OccupancyGrid`         | `map`             | —                | Latched; single source of truth                                                |
| `/tf`                         | TF                               | varies            | varies           | Broadcast `map→odom` (static identity) and `odom→base_link_<id>` per agent     |
| `/agents/<id>/odom`           | `nav_msgs/Odometry`              | `odom` (≡ `map`)  | `base_link_<id>` | Stamps match `/clock` time                                                     |
| `/agents/<id>/path`           | `nav_msgs/Path`                  | `map`             | —                | Waypoints are at **cell centers** (no corner sampling)                         |
| `/world/agents_state`         | custom snapshot                  | `map`             | —                | Telemetry / KPIs                                                               |
| `/markers/*` (debug overlays) | `visualization_msgs/MarkerArray` | `map`             | —                | Reservations, tokens, densities, etc.                                          |

If any topic names differ in the codebase, update this table to match. Once updated, treat this file as canonical.

---

## 5) Time & stamping rules

### Authoritative time
- **Authoritative clock is `/clock`** (simulation time).
- All nodes run with `use_sim_time=true`.

### Tick order (simulation state machine)
At each tick:

1. Publish `/clock` to `t = t + Δt`
2. Integrate world, apply ORCA, update reservations
3. Publish `/tf`, `/odom`, snapshots, markers — **all stamped exactly at that same `t`**

### Router consistency
- Planner/router timestep equals world **`Δt`**.
- Path timing policy: path start time `t0` satisfies **`t0 ≥ current /clock`**.

---

## 6) RViz quick sanity checklist (1–2 minutes)

Use this to validate the contract is being followed.

- Set **Fixed Frame = `map`**
- Add **Map** → `/map` aligns with expected origin and rotation
- Add **TF** → see `map→odom` (identity) and `odom→base_link_<id>`
- Add **Path** → `/agents/<id>/path` overlays aisle/route centers (no **0.5-cell** offset error)
- Add **Odometry** → motion traces stay on free space; no drift between path and odom
- Confirm there are **no red TF errors** like “extrapolation into the future/past”

---

## 7) Common pitfalls (don’t re-invent these bugs)

- Publishing path in `map` but odom in `odom` **without** an identity `map→odom` → visible shift
- Using **cell corners** instead of **cell centers** → classic half-cell misalignment
- Stamping `/tf` or `/odom` at times **different** from `/clock` → TF lookup errors / flicker
- Forgetting `use_sim_time=true` → inconsistent timelines across nodes

---

## 8) Sign-off checklist (definition of “done”)

- [ ] `docs/frames.md` exists and includes the sections above
- [ ] Topic–frame table matches actual publishers
- [ ] RViz check confirms alignment (Fixed Frame `map`)
- [ ] Router `dt` equals world `Δt`; path `t0` policy is stated
- [ ] Decision logged: **`map ≡ odom`** (identity) for this project phase

