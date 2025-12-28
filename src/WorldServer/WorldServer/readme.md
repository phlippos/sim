Package: worldserver
Node: world_node

Role: Authoritative time & kinematics. Runs the fixed-step loop; integrates motion; publishes /clock, /tf, /odom; serves as the single source of truth for agent poses.

Internal classes (from your diagram):

WorldModel (agents, assigned paths, grid ref)

GridMap (occupancy, neighbor queries, corridor labels)

Agent (pose/twist/limits/state)

KinematicsModel (Strategy) → HolonomicKinematics (start) / DiffDriveKinematics (optional)

DynamicsIntegrator (deterministic step; optional CollisionChecker)

Execution helpers inside the node:

PathFollower (produces v_pref(t) from TimedPath)

(Optional) LocalControllerOrca + NeighborIndex if you don’t split it yet; otherwise keep it inside world_node as in your diagram

Publishes

/clock (rosgraph_msgs/Clock) — Reliable, KEEP_LAST=10

/tf (tf2_msgs/TFMessage) — Reliable, KEEP_LAST=10

/agents/<id>/odom (nav_msgs/Odometry) — Reliable, KEEP_LAST=10

/world/agents_state (compact array; use your AgentState[]) — BestEffort, KEEP_LAST=10

/map (nav_msgs/OccupancyGrid, latched) — TransientLocal + Reliable

Subscribes

(No external /cmd_vel since you removed CommandSubscriber.)

Optionally /agents/<id>/path (nav_msgs/Path) if you want paths as topics; otherwise the router returns paths via service and world_node stores them into assignedPaths.

Parameters (key)

dt: fixed step (e.g., 0.5)

frames: {map_frame: "map", odom_frame: "odom", base_frame_prefix: "base_"}

kinematics: "holonomic" or "diffdrive"

limits: max speed/accel/turn

orca: {enabled: true|false, tau, neighbor_cap, bias_lambda} (if ORCA lives here)

Determinism

Never skip ticks; if late, catch up deterministically (warn).

Given a seed and same inputs, /odom stream must be identical.

Acceptance

RViz shows consistent map→odom→base_link.

Two seeded runs produce identical CSV metrics and pose traces.

