
# WorldNode

**You should know**

- Runs a **fixed-step** main loop (Δt): at each tick it reads the current plan for each agent, computes the **preferred velocity** (via a path follower), optionally shields it with **ORCA**, integrates motion, then publishes `/clock`, `/tf`, and `/odom`. Determinism matters: same seed → same outputs.
    
- Tick order must be stable: **read → decide → integrate → publish**. Never let publishing re-enter the model.
    
- Frames: keep a strict `map → odom → base_link` tree; the node is the _authoritative_ source for `/tf` and simulated `/clock`. ([ROS Documentation](https://docs.ros.org/en/foxy/Concepts/About-Tf2.html?utm_source=chatgpt.com "About tf2 — ROS 2 Documentation: Foxy documentation"))
    

**Method intent**

- `init(params)`: validate Δt, frames, QoS, limits; load map; seed RNG; pre-create publishers.
    
- `tick()`: for each agent: fetch path state at time _t_, compute `v_pref`, apply ORCA (if enabled) to get `v_safe`, integrate, update model, gather KPIs, publish.
    
- `shutdown()`: flush logs, stop timers, publish final diagnostics.
    

**Where to read**

- tf2 overview & tutorial (frames, buffering), ROS 2 time/clock, Odometry message. ([ROS Documentation](https://docs.ros.org/en/foxy/Concepts/About-Tf2.html?utm_source=chatgpt.com "About tf2 — ROS 2 Documentation: Foxy documentation"))
    

---

# WorldModel

**You should know**

- It’s your **in-memory truth**: `agents`, `assignedPaths`, `ordersInFlight`, and a handle to the `GridMap`.
    
- Enforce invariants: each agent has exactly one state; poses always lie on valid (free) cells; updates are atomic per tick.
    

**API intent**

- `getAgent(id)`: returns a **read-only view** or a copy (avoid accidental mutation from other subsystems).
    
- `updateAgent(Agent)`: the **only writer** for agent state—centralize validation.
    
- Internals: keep structures cache-friendly (flat arrays or SoA) for per-tick scans.
    

**Where to read**

- Data layout and state-machine hygiene are general software-engineering topics; for robot state content and units see Odometry, frames, and QoS docs. ([docs.ros2.org](https://docs.ros2.org/foxy/api/nav_msgs/msg/Odometry.html?utm_source=chatgpt.com "nav_msgs/msg/Odometry Message"))
    

---

# GridMap

**You should know**

- Represents an **OccupancyGrid** (row-major, −1 unknown, 0 free, 1 occupied). Your `isFree(cell)` must respect this convention and any inflation radius you apply for safety.
    
- `neighbors(cell)`: choose 4- or 8-connectivity; be consistent with your planner.
    
- `coord(cell) → world`: precise grid ↔ world transform (origin, resolution). Store once; reuse everywhere.
    
- `tags: CorridorLabels`: precomputed **1-cell corridors and doorways** (used by reservation and tokens). ([docs.ros2.org](https://docs.ros2.org/foxy/api/nav_msgs/msg/OccupancyGrid.html?utm_source=chatgpt.com "nav_msgs/msg/OccupancyGrid Message"))
    

**Where to read**

- `nav_msgs/OccupancyGrid` spec and the `nav_msgs` package overview. ([docs.ros2.org](https://docs.ros2.org/foxy/api/nav_msgs/msg/OccupancyGrid.html?utm_source=chatgpt.com "nav_msgs/msg/OccupancyGrid Message"))
    

---

# Agent

**You should know**

- Pose as **Pose2D** (x, y, θ) lives in `base_link` w.r.t. `odom`; twist in the same or child frame as per Odometry spec. Keep units **meters, radians, seconds**.
    
- `state`: `Idle | Executing | Blocked`. State transitions only at tick boundaries.
    
- `limits`: max speed/accel/turn; these gate the integrator and the controller. ([docs.ros2.org](https://docs.ros2.org/foxy/api/nav_msgs/msg/Odometry.html?utm_source=chatgpt.com "nav_msgs/msg/Odometry Message"))
    

---

# KinematicsModel (interface), HolonomicKinematics, DiffDriveKinematics

**You should know**

- **Holonomic**: can command vx, vy, ω independently (easier to start).
    
- **Diff-drive** (nonholonomic): vx, ω subject to instantaneous constraints; pay attention to **discrete integration** and wheelbase geometry.
    
- Respect **accel/turn clamps**; saturated commands must still integrate smoothly (no discontinuities).
    

**Where to read (theory done right)**

- _Modern Robotics_ (kinematics, integration, nonholonomic constraints). ([hades.mech.northwestern.edu](https://hades.mech.northwestern.edu/images/2/2e/MR-largefont-v2.pdf?utm_source=chatgpt.com "MODERN ROBOTICS - Mech"))
    
- _Introduction to Autonomous Mobile Robots_ (diff-drive odometry, motion models). ([users.dimi.uniud.it](https://users.dimi.uniud.it/~antonio.dangelo/Robotica/2018/helper/9780262015356.pdf?utm_source=chatgpt.com "Introduction to Autonomous Mobile Robots"))
    
- _Probabilistic Robotics_ (odometry models, noise, frames). ([docs.ufpr.br](https://docs.ufpr.br/~danielsantos/ProbabilisticRobotics.pdf?utm_source=chatgpt.com "PROBABILISTIC ROBOTICS"))
    

---

# DynamicsIntegrator

**You should know**

- `step(WorldModel, dt)`: deterministic, **single pass over agents**. Apply the chosen `KinematicsModel` to `v_safe`; then commit poses; then (optionally) run safety policies.
    
- If you ever substep (dt → n×subdt), keep it **consistent** with path timestamps and ORCA’s horizon.
    
- Numerical stability: for tight turns or high ω, prefer **small Δt** or bounded curvature.
    

**Pitfalls**

- Don’t mix frames (e.g., commanding in `map`, integrating in `odom`). Keep a _single_ frame for integration and publish transforms. ([ROS Documentation](https://docs.ros.org/en/foxy/Concepts/About-Tf2.html?utm_source=chatgpt.com "About tf2 — ROS 2 Documentation: Foxy documentation"))
    

---

# CollisionChecker

**You should know**

- Provides **advisory metrics** (min distance, **TTC** distributions) and optionally a hard **violates(state)** veto (e.g., overlapping footprints).
    
- Use a **uniform grid / spatial hash** to limit neighbor checks (k-nearest per agent).
    
- **TTC** in velocity-obstacle style (relative velocity + Minkowski sum of discs) is standard; it’s consistent with ORCA math. ([gamma.cs.unc.edu](https://gamma.cs.unc.edu/RVO/icra2008.pdf?utm_source=chatgpt.com "Reciprocal Velocity Obstacles for Real-Time Multi-Agent ..."))
    

**Where to read**

- RVO (2008) and ORCA (2011) papers for geometric TTC/half-plane reasoning. ([gamma.cs.unc.edu](https://gamma.cs.unc.edu/RVO/icra2008.pdf?utm_source=chatgpt.com "Reciprocal Velocity Obstacles for Real-Time Multi-Agent ..."))
    

---

# TfPublisher, OdomPublisher, ClockPublisher

**You should know**

- **TfPublisher**: publishes `map→odom` and `odom→base_link` transforms. The **tf2** buffer keeps time history so late subscribers can query consistent transforms.
    
- **OdomPublisher**: populates `nav_msgs/Odometry` (pose in `header.frame_id`, twist in `child_frame_id`). Include covariances if you model noise.
    
- **ClockPublisher**: publishes `/clock` (simulation time). All nodes should run with `use_sim_time=true` to sync. Set QoS appropriately (Reliable, small depth). ([ROS Documentation](https://docs.ros.org/en/foxy/Concepts/About-Tf2.html?utm_source=chatgpt.com "About tf2 — ROS 2 Documentation: Foxy documentation"))
    

**Where to read**

- tf2 concept/tutorials, Odometry spec, Clock message & ROS 2 time design, QoS overview. ([ROS Documentation](https://docs.ros.org/en/foxy/Concepts/About-Tf2.html?utm_source=chatgpt.com "About tf2 — ROS 2 Documentation: Foxy documentation"))
    

---

# CommandSubscriber _(only if you keep it)_

**You should know**

- In a **viewer-only Unity** setup, you might **not** take external `/cmd_vel`. If you keep this class, treat it as an **anti-corruption layer** that accepts either:
    
    - `/agents/<id>/cmd_vel` (external controllers), or
        
    - `/agents/<id>/path` (time-stamped) that your PathFollower consumes.
        
- Buffer commands per agent; bound their age (e.g., drop if older than 0.5 s); never block the tick if messages are late.
    

**QoS**

- Commands/paths: **Reliable**, small depth; telemetry streams: **BestEffort**. ([ROS Documentation](https://docs.ros.org/en/rolling/Concepts/Intermediate/About-Quality-of-Service-Settings.html?utm_source=chatgpt.com "Quality of Service settings"))
    

---

## Cross-cutting “must-know” checklists

**Frames & time**

- Single source of truth for `/clock`. All time stamps come from there.
    
- Maintain a **tree**, not a graph, in tf2; no loops; keep transforms consistent over time. ([ROS Documentation](https://docs.ros.org/en/foxy/Concepts/About-Tf2.html?utm_source=chatgpt.com "About tf2 — ROS 2 Documentation: Foxy documentation"))
    

**QoS**

- Commands/paths: **Reliable**; Telemetry (`agents_state`): **BestEffort**; Map/static config: **TransientLocal + Reliable**; Services use the default **ServicesQoS**. ([ROS Documentation](https://docs.ros.org/en/rolling/Concepts/Intermediate/About-Quality-of-Service-Settings.html?utm_source=chatgpt.com "Quality of Service settings"))
    

**Odometry**

- Pose in `header.frame_id` (usually `odom`), twist in `child_frame_id` (usually `base_link`). Don’t swap them. ([docs.ros2.org](https://docs.ros2.org/foxy/api/nav_msgs/msg/Odometry.html?utm_source=chatgpt.com "nav_msgs/msg/Odometry Message"))
    

**Kinematics & integration**

- For diff-drive, internalize nonholonomic constraints (cannot command lateral velocity); for holonomic, ensure accel/jerk limits to avoid discretization artifacts. ([users.dimi.uniud.it](https://users.dimi.uniud.it/~antonio.dangelo/Robotica/2018/helper/9780262015356.pdf?utm_source=chatgpt.com "Introduction to Autonomous Mobile Robots"))
    

**Collision metrics**

- Compute **TTC** and **min distance** with the same footprint you use for reservations; otherwise metrics won’t match perceived safety. ([gamma.cs.unc.edu](https://gamma.cs.unc.edu/RVO/icra2008.pdf?utm_source=chatgpt.com "Reciprocal Velocity Obstacles for Real-Time Multi-Agent ..."))
    

---

## Focused reading list (web/books)

- **ROS 2 tf2 (frames, transforms):** overview & tutorial. ([ROS Documentation](https://docs.ros.org/en/foxy/Concepts/About-Tf2.html?utm_source=chatgpt.com "About tf2 — ROS 2 Documentation: Foxy documentation"))
    
- **ROS 2 time & `/clock`:** message + design doc. ([ROS Documentation](https://docs.ros.org/en/rolling/p/rosgraph_msgs/msg/Clock.html?utm_source=chatgpt.com "Clock — rosgraph_msgs: Rolling 2.4.2 documentation"))
    
- **Odometry & OccupancyGrid messages:** exact fields and conventions. ([docs.ros2.org](https://docs.ros2.org/foxy/api/nav_msgs/msg/Odometry.html?utm_source=chatgpt.com "nav_msgs/msg/Odometry Message"))
    
- **QoS in ROS 2:** policy overview + rclcpp QoS class. ([ROS Documentation](https://docs.ros.org/en/rolling/Concepts/Intermediate/About-Quality-of-Service-Settings.html?utm_source=chatgpt.com "Quality of Service settings"))
    
- **Kinematics & motion models:** _Modern Robotics_ (Lynch & Park), _Introduction to Autonomous Mobile Robots_ (Siegwart et al.), _Probabilistic Robotics_ (Thrun et al.). ([hades.mech.northwestern.edu](https://hades.mech.northwestern.edu/images/2/2e/MR-largefont-v2.pdf?utm_source=chatgpt.com "MODERN ROBOTICS - Mech"))
    
- **Collision avoidance/TTC:** RVO (ICRA 2008) and ORCA (ICRA 2011) primary papers; UNC ORCA page. ([gamma.cs.unc.edu](https://gamma.cs.unc.edu/RVO/icra2008.pdf?utm_source=chatgpt.com "Reciprocal Velocity Obstacles for Real-Time Multi-Agent ..."))
    

---

If you want, I can turn this into a short **appendix** for your thesis (tables for frames, QoS, Δt, limits, and per-class acceptance tests) so your professor can skim and immediately see engineering rigor.














## 1. What tf2 _is_ in normal words

Robots live in many coordinate systems (“frames”) at once:

- `map` (global map of the world)
    
- `odom` (odometry frame)
    
- `base_link` (robot body)
    
- `camera_link`
    
- `gripper`
    
- etc.
    

Each frame is just a 3D coordinate system with an origin and axes.

**tf2’s job:**  
Keep a _time-stamped tree_ of how all these frames are positioned relative to each other so you can ask:

- “Where is the robot’s base in the map _right now_?”
    
- “Where was the camera relative to the world 5 seconds ago?”
    
- “Where is this point measured by the camera in the robot’s base frame?”
    

It stores transforms like:

- `map → base_link`
    
- `base_link → camera_link`
    
- `camera_link → gripper`
    

Then, you can ask it:  
“Transform this point from `camera_link` into `map`” and it will chain all the transforms and do the math.

---

## 2. Frames vs. data: which way is the transform?

This part trips everyone.

There are _two_ ways to think about transforms:

1. **Frame transform** – “Where is frame B _as seen from_ frame A?”
    
2. **Data transform** – “I have a point expressed _in frame A_, what are its coordinates _in frame B_?”
    

These two are _inverses_ of each other.

tf2 stores transforms in messages like `geometry_msgs/msg/Transform`.  
Those transforms describe the **frame relationship**: usually “pose of child frame in parent frame”.

But when you **transform data** (points, vectors, poses), you may need the **inverse**, depending on direction.

### Tiny 1D example: frames A and B stacked vertically

Imagine a 1D world on the z-axis:

- Frame **A** is at z = 0
    
- Frame **B** is 1 meter _above_ A → z = +1 in A’s coordinates
    

So:

> “Frame B is 1 meter above frame A.”

As a transform, that is:  
**Transform from A to B** (frame B relative to A) has translation +1.

Now let’s look at a point.

Say you have a point **P** that is at height `z = 0.2` **in frame B** coordinates.

**Question:** What is P’s height in frame A?

- Frame B’s origin is at z = +1 in A.
    
- In B, P = 0.2.
    
- So in A:  
    `P_in_A = B_origin_in_A + P_in_B = 1.0 + 0.2 = 1.2`
    

Now imagine we _only_ know P in frame A (1.2) and we want P in frame B. That’s the **inverse** direction:

- `P_in_B = P_in_A − 1.0 = 0.2`
    

So:

- **Transform A→B (frame transform)**: +1
    
- **Data transform B→A** uses the **inverse** of that (+1 → −1).
    

tf2 handles all that inversion for you when you call `lookupTransform(target, source, ...)`.

---

## 3. `lookupTransform` and `transform<T>`

You saw this bit:

> This is exactly what `lookupTransform` provides where A is the source frame_id and B is the target frame_id.

Conceptually:

```text
T_target_source = lookupTransform(target, source, time)
```

This `T_target_source` lets you convert coordinates of a point **from `source` to `target`**.

So:

```cpp
geometry_msgs::msg::TransformStamped T_map_base =
    tf_buffer.lookupTransform("map", "base_link", time);
```

This gives you the transform to map a point expressed in `base_link` into `map`.

Now, instead of doing the math manually, you usually call:

```cpp
auto point_in_map = tf2::doTransform(point_in_base, T_map_base);
```

or the higher-level helpers:

```cpp
tf2::TransformListener tf_listener(tf_buffer);
geometry_msgs::msg::PointStamped point_in_base; 
// point_in_base.header.frame_id = "base_link";

geometry_msgs::msg::PointStamped point_in_map;
tf2::doTransform(point_in_base, point_in_map, T_map_base);
// now point_in_map.header.frame_id == "map"
```

The `transform<T>(target_frame, ...)` convenience methods basically:

- Read `source` from `data.header.frame_id`
    
- Use `lookupTransform` to get the right transform
    
- Apply it
    
- Set the `header.frame_id` of the result to the `target_frame`
    

You don’t have to remember which way the inverse goes; tf2 does that.

---

## 4. The “Stamped” types and `frame_id`

When you see a **Stamped** datatype like `geometry_msgs/msg/PointStamped` or `PoseStamped`:

- `header.frame_id` = “which frame is this data expressed in”
    
- `header.stamp` = “when this measurement was valid”
    

tf2 uses these to know:

- what frame you’re starting from (source)
    
- what time in the transform tree to query
    

So if you have:

```text
point.header.frame_id = "camera_link"
```

and you call

```cpp
transformPoint("base_link", point, point_in_base);
```

tf2 interprets this as:

> “Transform this point from `camera_link` (its frame) to `base_link` (target).”

It internally calls `lookupTransform("base_link", "camera_link", point.header.stamp)` and applies it.

---

## 5. Position example with Car A and Car B

Now use your car story.

Imagine frames:

- `earth`
    
- `car_A`
    
- `car_B`
    

We publish transforms like:

- `earth → car_A`
    
- `earth → car_B`
    

Now the driver in **car A** sees an object directly 3 m ahead, in car A’s frame:

```text
object_in_A = (x=3, y=0, z=0), frame_id = "car_A"
```

TF2 knows how `car_A` sits in `earth`:

```text
T_earth_car_A = lookupTransform("earth", "car_A", t)
```

Then you can ask tf2:

```cpp
object_in_earth = transformPoint("earth", object_in_A);
```

Now someone on the ground (who uses `earth` coordinates) can know exactly where the object is.

If later Car B also wants to know where this object is in _its own_ coordinates (`car_B`), we just chain the transforms:

```text
object_in_earth = T_earth_car_A * object_in_A
object_in_B     = T_car_B_earth * object_in_earth
```

tf2 hides this chain, so you can directly:

```cpp
object_in_B = transformPoint("car_B", object_in_A);
```

Under the hood it composes:

```text
T_car_B_car_A = T_car_B_earth * T_earth_car_A
```

and then applies it.

---

## 6. Velocity: three frames involved

Now the velocity part, which is slightly mind-bendy.

The doc says:

> For representing Velocity we have three pieces of information.  
> This velocity represents the velocity between the moving frame and the reference frame. And it is represented in the observing frame.

So a velocity answer in TF usually means:

> “The velocity of **moving frame** relative to **reference frame**, expressed in coordinates of **observing frame**.”

Think of it like this notation:

```text
v^(Obs)_(Moving / Reference)
```

- `Moving` = the thing that’s moving (e.g., `car_A`)
    
- `Reference` = what it is moving relative to (e.g., `earth`)
    
- `Obs` = which frame’s axes you use to express the vector (e.g., `car_A` or `earth`)
    

### Example: Car A driving east on Earth

Assume:

- The Earth frame `earth` is NED (x = North, y = East, z = Down)
    
- Car A is driving **east** at 1 m/s relative to Earth.
    

From **Earth’s point of view** (Obs = Earth):

```text
v^(earth)_(car_A / earth) = (0, 1, 0) m/s
```

Now from **Car A’s point of view** (Obs = car_A), the driver says:

> “I’m driving forward at 1 m/s.”

By convention, let car A’s **x-axis** be forward, y left, z up.

If car A is aligned with the Earth so that its x-axis points east, then in car A’s frame:

```text
v^(car_A)_(car_A / earth) = (1, 0, 0) m/s
```

These are the same physical velocity, just expressed in different axes.

tf2 can convert between them using the rotation between `car_A` and `earth`. That’s just another transform.

### Transforming velocities

You can transform a velocity vector between frames almost like you transform a point, but you only apply the **rotation**, not the translation (velocity is directional, not positional).

So:

```text
v^(earth)_(car_A / earth) = R_earth_car_A * v^(car_A)_(car_A / earth)
```

If car A rotates (say it turns north), then the same “1 m/s forward in car” becomes a different vector in Earth frame.

### Adding and subtracting velocities

The doc says:

> Velocities can be added or subtracted if they’re represented in the same frame, in this case Obs.  
> If you want to compare two velocities you must first transform them into the same observational frame first.

That’s just linear algebra sanity:

- If you have `v1` in frame `earth` and `v2` in frame `car_A`, you _cannot_ add them directly.
    
- You must first express them in the same frame, e.g. both in `earth`:
    

```text
v2_in_earth = R_earth_car_A * v2_in_car_A
v_sum       = v1_in_earth + v2_in_earth
```

Same for comparison: to ask “Is A moving faster than B?” you want both velocities in the same coordinate frame.

### Velocity “reversal” by inverting

> Velocities can be “reversed” by inverting.

Example:

- Velocity of car A relative to earth in earth frame: `v^(earth)_(car_A / earth)`
    
- Velocity of earth relative to car A in earth frame is just the negative:
    

```text
v^(earth)_(earth / car_A) = - v^(earth)_(car_A / earth)
```

Conceptually: if you move east at 1 m/s relative to Earth, then Earth moves west at 1 m/s relative to you.

tf2 won’t automatically “negate” velocities for you like that unless you explicitly transform or define the correct twist, but mathematically it’s just opposite sign.

---

## 7. Putting it all together with a concrete tf2-style example

Imagine this small ROS 2 system:

Frames:

- `earth`
    
- `car_A` (child of earth)
    
- `sensor` (child of car_A)
    

Transforms published:

- Node 1 publishes `earth → car_A` (position and orientation of the car)
    
- Node 2 publishes `car_A → sensor` (sensor mounted on car)
    

Your sensor measures a point **P** in its own frame:

```text
P_in_sensor = (0.5, 0.0, 0.0), frame_id = "sensor"
```

You want:

1. P in `car_A`
    
2. P in `earth`
    

Code-ish in C++:

```cpp
geometry_msgs::msg::PointStamped p_sensor;
p_sensor.header.frame_id = "sensor";
p_sensor.point.x = 0.5;
p_sensor.point.y = 0.0;
p_sensor.point.z = 0.0;

geometry_msgs::msg::PointStamped p_car;
geometry_msgs::msg::PointStamped p_earth;

// 1. sensor -> car_A
tf_buffer.transform(p_sensor, p_car, "car_A");

// 2. sensor -> earth (tf2 will chain sensor->car_A->earth automatically)
tf_buffer.transform(p_sensor, p_earth, "earth");
```

Internally, tf2 composes the transforms you published and handles inversion where needed.

For velocities, you’d use a `TwistStamped` instead of `PointStamped` and transform between frames similarly (rotations only, no translations). To compare two cars' velocities, you’d first transform both twists into the same observing frame (e.g. `earth`) and then subtract or compare.

---

Short version:

- tf2 keeps a time history of how frames relate.
    
- Transforms you publish are about **frames**, and the math for transforming **data** sometimes uses the inverse.
    
- Stamped messages tell tf2: “this data lives in frame X at time t”.
    
- For velocities, you must always ask: “velocity of _what_, relative to _what_, expressed in _which_ axes?” and get them into the same observational frame before doing arithmetic.
    

Once you think of tf2 as a big 3D coordinate system accountant, everything starts to line up.




You’re in the classic “ROS time meets game engine time” situation. Nice. Let’s decode that wall of text and then connect it directly to your ROS2 Humble + Unity + fixed delta time setup.

I’ll first explain what each part of the text really means, then translate it into: _what should you actually do with fixedDeltaTime and /clock in your simulation_.


---

## What tf2 does (in your project)

- **tf2 = transform tree** of named coordinate frames over time.
    
- You **broadcast** transforms (e.g., `map → odom`, `odom → base_link_<id>`) and you **look up** transforms when you need to express a pose/velocity/path **in another frame** at a specific timestamp.
    

If every module uses the **same frame** consistently, you rarely “transform” anything—because the data already match. tf2 still matters because it **documents and synchronizes** the frames for all consumers (Unity viewer, RViz, loggers, future Nav2/RL).

---

## Your canonical frame spec (keep this stable)

For **each agent**:

- Global world: **`map`** (static world frame; where your occupancy grid lives).
    
- Local continuous frame: **`odom`** (drift-free in sim; can be identical to `map`).
    
- Robot body: **`base_link_<id>`** (per-agent body frame; unique names to avoid collisions).
    
- Optional sensor frames later: `base_scan_<id>`, `camera_<id>`…
    

**Transform chain per agent:**  
`map ──> odom ──> base_link_<id>`

Tip: In simulation, you can make `map → odom` the identity unless you explicitly model localization drift. That keeps life simple: all consumers can treat **`map` and `odom` as the same place**.

---

## Where tf2 is used (package by package)

### 1) `worldserver` (authoritative time & kinematics)

**You must broadcast:**

- `map → odom` (often identity in sim).
    
- `odom → base_link_<id>` **for every agent**, every tick.
    

**You should _use/look up_ tf2 when:**

- **Publishing odometry**: `nav_msgs/Odometry` must set `header.frame_id` (usually `odom` or `map`) and `child_frame_id` (`base_link_<id>`). The tf you broadcast must match this.
    
- **Computing path-following errors**: Your `PathFollower` gets the next waypoint in **`map`**. If you compute heading error in the **robot frame**, you transform that waypoint into `base_link_<id>` at time `t`.  
    Why: cross-track error, heading error, and pure-pursuit math are simpler/robust in the robot’s own frame.
    
- **ORCA (optional)**: If you choose to do neighbor checks in an agent’s frame, you transform neighbors’ poses/velocities into `base_link_<id>` at time `t`. (You can also keep everything in `map`; tf2 is not required here unless you go per-robot frame.)
    
- **Unity viewer sanity**: Unity doesn’t run tf2; it just **renders**. Keeping **all visuals in `map`** (or ensuring `map≡odom`) means Unity can draw paths (in `map`) and odometry (in `odom`) **without** doing transforms.
    

**Why this matters:** tf2 guarantees that **Path (map)**, **Odom (odom)**, and **Body (base_link)** are **consistent and time-aligned**. That’s what keeps RViz/Unity/analysis plots trustworthy.

---

### 2) `reservationServer` (ReservationTable, Tokens)

- **No runtime transforms needed.** This server works in **grid cells** and time slots.
    
- **One touchpoint:** `CorridorDetector` should know that the `OccupancyGrid.header.frame_id = "map"`; any visualization markers should be placed in the **`map`** frame so RViz/Unity overlays align.
    

---

### 3) `WareHouseRouter` (WHCA*)

- **Input/Output frame:** Use **`map`** for everything (`nav_msgs/Path.header.frame_id = "map"`).
    
- **Transform needs:** Normally **none**, because you generate world-space paths from the grid’s own frame.
    
- **Edge case:** If someone ever hands you a start/goal in another frame, you’d use tf2 to bring them into **`map`** before planning.
    

---

### 4) `warehouseallocator`

- **No tf2.** It reasons over IDs, queues, and distances from the grid (already in **map** units).
    

---

## When exactly to call a tf2 transform (rule of thumb)

1. **Consumer expects a different frame than the message provides.**  
    Example: Path is in **`map`**, controller wants target in **`base_link_<id>`** → use tf2 to transform target pose `map→base_link_<id>` at time `t`.
    
2. **You combine signals from different frames in one computation.**  
    Example: Odom is expressed in **`odom`**, but you compare it to a goal in **`map`** → transform one to the other.
    
3. **You publish a message that promises a frame.**  
    Example: When publishing `Odometry`, the frames in the header **must match** your tf tree (no silent mismatches). tf2 keeps you honest.
    

---

## Minimal tf2 responsibilities by component

- **WorldNode (worldserver)**
    
    - Broadcasts `map→odom`, `odom→base_link_<id>` per agent **every tick**.
        
    - Uses tf2 to:
        
        - Convert next waypoint (map→base_link) for error computation (PathFollower).
            
        - (Optional) Convert neighbor states to base_link for ORCA.
            
- **PathTimeStamper (WareHouseRouter)**
    
    - Stamps `nav_msgs/Path` in **`map`**. No transforms needed if your `GridMap` already outputs world coords in `map`.
        
- **Unity + RViz**
    
    - Draw using **`header.frame_id`** from messages. Because you keep Path and Map in `map` (and `map≡odom` in sim), the visuals align without any transform work inside Unity.
        

---

## Common pitfalls (and how to avoid them)

- **Mismatched frames in Odometry:**
    
    - Fix: `Odometry.header.frame_id` = `odom` (or `map` if you set `map≡odom`), `Odometry.child_frame_id` = `base_link_<id>`. Ensure you also broadcast the **same** `odom→base_link_<id>` transform at that timestamp.
        
- **Multiple agents with the same `base_link`:**
    
    - Fix: **unique names**: `base_link_01`, `base_link_02`, … (or a namespaced `agent_01/base_link`). tf2 can track many children under one `odom`.
        
- **Path in `map`, Odom in `odom`, Unity doesn’t know tf:**
    
    - Fix: In simulation, keep `map→odom = identity` (or publish Odom also in `map`). Then Unity can render both without transforms.
        
- **Time travel errors:**
    
    - Fix: Use ROS simulated time; when transforming, request the transform **at the message timestamp** (your `/clock`), not “now”.
        

---

## Why you want tf2 even if transforms are trivial today

- It **documents your contract** (what frame every topic uses) and keeps tools interoperable.
    
- It lets you **add Nav2 or real robots later** without rewriting your coordinate handling.
    
- It makes your experiments **replayable**: during rosbag replay, tf2 provides the same transforms, so controllers and viewers behave identically.
    

---

## Where to deepen your understanding (short curated reading)

- **tf2 concepts (frames, tree, time):** ROS 2 tf2 overview & tutorials.
    
- **Odometry & frame semantics:** `nav_msgs/Odometry`, frame conventions.
    
- **OccupancyGrid & Path messages:** headers & frames, so router/world/viewer agree.
    
- **Mobile robotics frames & kinematics:** how `base_link` and `odom` are typically defined (any standard mobile robotics text does the trick).
    

If you keep this mental model—_publish transforms in worldserver, standardize on `map` for maps/paths, use transforms only when a consumer needs a different frame_—tf2 will stop feeling mysterious and start feeling like a clean contract that keeps every subsystem honest.
---

## 1. “Real time” vs **real-time computing**

The text starts by saying:

> In this article the term ‘real time’ is used to express the true rate of progression of time. This is not connected to ‘real-time’ computing with deterministic deadlines.

Two different things:

- **“real time” (space between breakfast and lunch)**  
    Just wall-clock time. One second per second. If you look at a stopwatch, that’s real time.
    
- **“real-time computing” (hard deadlines)**  
    A real-time OS guarantees that some task finishes before a deadline (e.g. a control loop _must_ run every 1 ms).
    

Here, they’re talking about **how fast simulated time progresses relative to wall-clock**, not about scheduling guarantees.

So if your simulation runs at:

- real_time_factor = 1 → sim time == wall clock
    
- real_time_factor = 2 → sim time goes twice as fast as real time
    
- real_time_factor = 0.5 → sim time is in slow motion
    

Unity + ROS2: your sim might run faster, slower, or paused compared to wall-clock. That’s what they mean.

---

## 2. Why we need _abstracted_ time (simulated time)

### Logged data playback

> When playing back logged data it is often very valuable to support accelerated, slowed, or stepped control over the progress of time…

Imagine you have a rosbag from a real robot and you want to replay it:

- Sometimes at 0.1× speed to debug a bug.
    
- Sometimes at 5× speed to quickly jump to a problem event.
    
- Sometimes you want to pause at a specific timestamp and inspect everything.
    

If every node used the **system clock** directly (`std::chrono::system_clock`), you couldn’t neatly:

- pause time
    
- rewind time
    
- run faster than real time
    

because the OS clock keeps marching forward no matter what.

ROS’s solution: **ROSTime** – a clock you can control.

### Simulation (like your Unity setup)

> Another important use case for using an abstracted time source is when you are running logged data against a simulated robot instead of a real robot.

If your robot is simulated in Unity:

- Unity might run _faster than real time_ for batch testing.
    
- Or slower than real time for detailed physics.
    
- Or you may pause the simulation.
    

To keep all timestamps consistent, you let the **simulation be the “time authority”** and ROS nodes use _that_ instead of wall-clock. That’s what `/clock` + `use_sim_time` is about.

---

## 3. Main challenges with abstracted time

The text lists three big headaches.

### 3.1. Time may not be continuous or monotonic

> The ability to support pausing time requires that we not assume that the time values are always increasing.

If ROSTime is driven by simulation:

- time can **pause** (no new `/clock` messages)
    
- time can even **jump backward** (e.g. replaying a bag from the beginning, or rewinding Unity)
    

That breaks any code that assumes: “time always increases”.

So ROS has to design APIs that let:

- you detect _time jumps_
    
- you block or fail gracefully if time goes backwards
    

### 3.2. Network latency

> Any change in the time abstraction must be communicated to the other nodes in the graph, but will be subject to normal network communication latency.

Sim time is usually published on `/clock`. All other nodes:

- receive those messages with some delay (network latency)
    
- update their local notion of ROSTime
    

If your simulation clock is ticking very fast (e.g. 10× real time) and network latency is nontrivial, then:

- by the time a `/clock` message arrives, the simulation has already moved on
    
- timestamp accuracy suffers
    

That’s why they say:

> If very accurate timestamping is required… slow down the real time factor or increase the clock publish frequency.

In Unity terms: if you’re cranking your sim at some insane speed, ROS timestamps will be blurrier unless you publish `/clock` often and have low latency.

### 3.3. Time can jump backwards

> The final challenge is that the time abstraction must be able to jump backwards in time…

Example: log playback or rewinding a simulation:

- At sim t = 50 s, you decide to “restart” to t = 20 s.
    
- That’s a **negative jump**; some nodes may store timers, integrators, etc. that now become invalid.
    

So ROS provides:

- callbacks on **time jumps** (forward or backward)
    
- so that your node can reset internal state when time rewinds.
    

---

## 4. The three time abstractions: SystemTime, SteadyTime, ROSTime

The text:

> There will be at least three versions of these abstractions with the following types, SystemTime, SteadyTime and ROSTime.

These mirror C++ `std::chrono` clocks:

1. **SystemTime** → like `system_clock`
    
    - Tied to OS wall clock.
        
    - Can jump if NTP adjusts, timezone changes, etc.
        
2. **SteadyTime** → like `steady_clock`
    
    - Always increases, never jumps back.
        
    - Very good for measuring durations and timeouts.
        
    - Not affected by NTP or simulated time.
        
3. **ROSTime**
    
    - Default for most ROS logic.
        
    - If `use_sim_time` is **false** and nobody publishes `/clock`, it just mirrors SystemTime.
        
    - If `use_sim_time` is **true`and`/clock`is published, it follows`/clock` instead of system clock.
        
    - Can pause, jump, run faster than real time, etc.
        

### Why SteadyTime is separate

> SteadyTime will be typed differently than the interchangeable SystemTime and ROSTime.

You should never accidentally compare SteadyTime to ROSTime. That’d be mixing “monotonic timer” with “possibly-jumpy sim time”. Making the types different gives you compile-time protection in C++.

---

## 5. SystemTime

> SystemTime will be directly tied to the system clock.

No abstraction here. This is just “what time is it on the computer?” Good for:

- logging
    
- things that must match the real world (e.g. GPS timestamps that are already in system time)
    

---

## 6. ROSTime and `use_sim_time`

> The ROSTime will report the same as SystemTime when a ROS Time Source is not active. When the ROS time source is active ROSTime will return the latest value reported by the Time Source. ROSTime is considered active when the parameter use_sim_time is set on the node.

Key behavior:

- If `use_sim_time = FALSE`:
    
    - ROSTime behaves like SystemTime.
        
    - `/clock` topic is ignored even if present.
        
- If `use_sim_time = TRUE`:
    
    - ROSTime is driven by `/clock`.
        
    - If nothing has been published yet on `/clock`, ROSTime returns **0** → “uninitialized; you should treat this as error”.
        

When you run Unity as your simulator, you typically:

1. Set `use_sim_time=true` on all ROS nodes.
    
2. Have Unity (or some bridge) publish `/clock` every physics step (or render step).
    

Then ROSTime across ROS nodes is exactly your simulation time.

---

## 7. SteadyTime (again, but more concrete)

> Example use cases for this include hardware drivers which are interacting with peripherals with hardware timeouts.

SteadyTime is for low-level stuff like:

- “wait 5 ms for this sensor to respond”
    
- “timeout if we didn’t get a message in 50 ms”
    

You don’t want those timeouts to get confused if simulation time pauses or rewinds, so you don’t use ROSTime there.

In a pure Unity simulation you might not touch SteadyTime at all unless you’re talking to real hardware or doing precise internal timing.

---

## 8. The ROS Time Source and `/clock`

> The time abstraction can be published by one source on the /clock topic.  
> If a publisher exists for the topic, it will override the system time when using the ROS time abstraction.

Mechanics:

- There is **exactly one authoritative publisher** of `/clock` in the system (conceptually).
    
- All nodes that have `use_sim_time=true`:
    
    - Subscribe to `/clock`.
        
    - Use its value as “current ROSTime”.
        

If `/clock` is published:

- ROSTime = latest `/clock` message.
    
- If no `/clock` has been seen yet → ROSTime = 0 (uninitialized).
    

If `/clock` is _not_ published:

- ROSTime = SystemTime.
    

### Time jumps and callbacks

> If the time on the clock jumps backwards, a callback handler will be invoked and be required to complete before any calls to the ROS time abstraction report the new time.

ROS has a **time jump callback** mechanism:

- Before ROSTime reports a backward jump, it can call registered callbacks.
    
- Those callbacks can reset state, flush caches, etc.
    
- Calls that come in before the handler finishes **block**.
    

You can also get callbacks for big forward jumps, or clock source changes.

---

## 9. No fancy prediction / interpolation by default

> There are more advanced techniques which could be included to attempt to estimate the propagation properties and extrapolate between time ticks. However all of these techniques will require making assumptions about the future behavior of the time abstraction.

They deliberately keep `/clock` dumb:

- You get discrete timestamps.
    
- ROS does **not** try to “guess” what the time is between ticks.
    

If you want more accuracy, you:

- slow the simulation (so latency is small compared to timestep)
    
- or publish `/clock` more frequently.
    

This avoids weird bugs when time is suddenly paused or jumps.

---

## 10. Custom Time Source

> It is possible that the user may have access to an out of band time source which can provide better performance than the default source the /clock topic.

You can:

- implement your own TimeSource in code, instead of using `/clock`.
    
- or feed GPS time, custom distributed clock, etc.
    

But for most setups (including Unity sim), `/clock` is sufficient.

They also suggest:

- if you have GPS, better to sync system clock via NTP and use SystemTime → less chaos than mixing random custom time sources everywhere.
    

---

## 11. Public API: Time, Duration, Rate, Clock, Timer

> The implementation from client library will provide Time, Duration, and Rate datatypes, for all three time source abstractions.

Each client library (rclcpp, rclpy, etc.) exposes:

- `Time` (a point in time)
    
- `Duration` (difference between times)
    
- `Rate` (helper for “loop at X Hz”)
    
- `Clock` (the actual time source)
    
- `Timer` (periodic callback)
    

They:

- support `sleep_for(duration)` and `sleep_until(time)`
    
- can react to time jumps
    
- give you flags for what to do when time jumps (error out, continue, etc.)
    

This is how you build code that behaves the same with real time and sim time without rewriting everything.

---

## 12. How this connects to **Unity + ROS2 Humble + fixed delta time**

Now to the bit you actually care about: **fixed delta time**.

Unity gives you:

- `Time.fixedDeltaTime` → physics step size (e.g. 0.02 s = 50 Hz)
    
- `Time.deltaTime` → variable frame time
    

In a typical ROS + Unity simulation, you’ll choose **who is the time boss**. Usually:

### Option A: Unity is the time source (most common)

1. **Unity runs the simulation**:
    
    - Physics updates at `fixedDeltaTime`.
        
    - At each physics tick, Unity advances a “simulation time” variable:
        
        ```csharp
        simTime += Time.fixedDeltaTime * realTimeFactor;  // realTimeFactor can be 1, 2, 0.5, etc.
        ```
        
2. **Unity publishes `/clock`** with that `simTime`:
    
    - Use a ROS bridge (e.g. ROS–TCP Connector) to publish `rosgraph_msgs/Clock`.
        
    - The `clock` field is `simTime` (sec, nsec).
        
3. **ROS nodes set `use_sim_time=true`**:
    
    - ROSTime now follows Unity’s sim time.
        
    - If you pause Unity → stop publishing or stop advancing simTime → ROS time freezes.
        
    - If you step Unity frame-by-frame → time advances in discrete steps.
        
4. **Fixed delta time’s role**:
    
    - `fixedDeltaTime` is effectively your _base resolution_ of simulated time.
        
    - Each physics step is one tick in your simulated time.
        
    - If `fixedDeltaTime = 0.02`, then sim time resolution is 20 ms.
        
    
    This lines up nicely with the doc:
    
    - time can be slowed, sped up, paused, or stepped
        
    - all nodes see that via `/clock`
        
5. If you change `realTimeFactor`, you directly control “sim time vs real time”:
    
    - `realTimeFactor = 1` → sim time ≈ real time
        
    - `realTimeFactor = 2` → sim time runs twice as fast
        
    - `realTimeFactor = 0.1` → bullet time
        

**Important for you:**  
Choosing a **fixed delta time** of e.g. 0.01–0.02 seconds (100–50 Hz) usually works well. It’s:

- small enough for smooth physics and reasonable timing resolution
    
- big enough to not murder performance
    

Then your `/clock` publishes at that same rate.

The ROS doc’s warnings about network latency and fast sim time apply like this:

- If you crank `realTimeFactor` to something huge (say 50×) but your ROS <-> Unity bridge adds, say, 20 ms latency, then timestamps in ROS may lag noticeably relative to your simulation state.
    
- To reduce that error, either:
    
    - reduce `realTimeFactor`, or
        
    - publish `/clock` more frequently (maybe each physics step is already okay).
        

### Option B: ROS is the time source (rarer for Unity)

Less common, but possible:

- Some external simulator or bag playback publishes `/clock`.
    
- Unity subscribes and tries to advance its own time according to that.
    

This is trickier and not what you’re usually doing when you say “I should set a fixed delta time in Unity.”

---

## 13. Practical summary for your setup

Given:

- ROS2 Humble
    
- Unity simulation
    
- You “should set a fixed delta time”
    

Here’s how everything in the text _maps_ to your life:

1. **Use ROSTime in ROS code**, not SystemTime, for anything that needs to match the simulation.
    
2. Set `use_sim_time=true` on all ROS nodes.
    
3. In Unity:
    
    - Decide on `Time.fixedDeltaTime` (e.g. 0.02 s).
        
    - Maintain your own `simTime` variable.
        
    - At each FixedUpdate:
        
        ```csharp
        simTime += Time.fixedDeltaTime * realTimeFactor;
        publishClock(simTime);
        ```
        
4. When you:
    
    - Pause Unity → don’t advance `simTime` (and/or stop publishing).
        
    - Step frame-by-frame → advance by exactly `fixedDeltaTime`.
        
    - Restart playback or rewind → reset `simTime` to earlier value → ROSTime sees a backward time jump.
        
5. Remember that:
    
    - Some ROS algorithms assume time is monotonic. If you rely on rewinding, use the time jump callbacks described in the text for any sensitive code.
        
    - For hardware drivers or real peripherals (if any), use SteadyTime or SystemTime internally, and translate to ROSTime only when interacting over ROS.
        

So that huge explanation is basically telling you: _“It’s okay to let Unity be the master of time and to run faster/slower/paused, as long as you drive `/clock` and your ROS nodes use ROSTime, not the raw system clock.”_ Your fixed delta time is the size of each tick in that abstract timeline.



https://en.wikipedia.org/wiki/Change_of_basis

You’ve basically written down a 2D rigid transform between a **grid frame** (“cell space”) and a **map/world frame**. Let’s unpack what each piece means and why those formulas look the way they do.

---

## 1. What are the two coordinate systems?

You have:

- **Cell indices**:  
    ((c_x, c_y)) with  
    (c_x \in [0, \text{width}-1]),  
    (c_y \in [0, \text{height}-1]).
    
    These are _discrete_ indices: “column 5, row 7”.
    
- **Map/world coordinates**:  
    A continuous 2D coordinate frame where points are ((x_\text{map}, y_\text{map})), in meters (or whatever units you’re using).
    
- **Origin of the grid in map frame**:  
    (O = (o_x, o_y, \theta)):
    
    - ((o_x, o_y)): where the **grid’s local origin** (cell-space (0,0)) sits in the map.
        
    - (\theta): the orientation of the grid’s x-axis relative to the map’s x-axis.
        
- **Resolution** (r):  
    The physical size of one cell’s side in map units, e.g. meters per cell.
    

So the big idea is:

> In grid coordinates, a cell center is at some continuous position ((u_x, u_y)). Then you rotate and translate that into the map frame.

---

## 2. Cell index → map coordinates

### Step 1: Go from index to local continuous coordinates

You have:

- (d_x = (c_x + 0.5) \cdot r)
    
- (d_y = (c_y + 0.5) \cdot r)
    

Why the (+0.5)?

- Index (c_x) refers to the **cell**, not a point.
    
- The cell spans ([c_x \cdot r, (c_x + 1)\cdot r)) in the grid’s _local_ x-direction.
    
- The **center** is halfway in: ((c_x + 0.5) \cdot r).
    
- Same logic for (c_y).
    

So ((d_x, d_y)) is the **center of the cell** in the grid’s own coordinate system, assuming:

- Grid’s x-axis is along increasing columns.
    
- Grid’s y-axis is along increasing rows.
    

At this point, you’re still in **grid-local meters**, not in map coordinates.

### Step 2: Rotate into the map’s orientation

You use:

- (x_\text{map} = o_x + \cos\theta , d_x - \sin\theta , d_y)
    
- (y_\text{map} = o_y + \sin\theta , d_x + \cos\theta , d_y)
    

The rotation part is the standard 2D rotation matrix:

[  
R(\theta) =  
\begin{bmatrix}  
\cos\theta & -\sin\theta \  
\sin\theta & \cos\theta  
\end{bmatrix}  
]

Applied to vector ((d_x, d_y)):

# [  
\begin{bmatrix}  
x' \  
y'  
\end{bmatrix}

# R(\theta)  
\begin{bmatrix}  
d_x \  
d_y  
\end{bmatrix}

\begin{bmatrix}  
\cos\theta , d_x - \sin\theta , d_y \  
\sin\theta , d_x + \cos\theta , d_y  
\end{bmatrix}  
]

This tells you where the cell center is **relative to the grid origin**, but oriented in the map frame.

### Step 3: Translate to the global position

Then you add the origin coordinates:

- (x_\text{map} = o_x + x')
    
- (y_\text{map} = o_y + y')
    

Geometrically:

1. Start at grid origin in the map ((o_x, o_y)).
    
2. Move by your rotated offset (R(\theta)(d_x, d_y)).
    
3. Land at the world position of the cell center.
    

That’s all the forward transform is: **scale → rotate → translate**.

---

## 3. Map point → cell index (inverse)

Now do the reverse: given a world point ((x_\text{map}, y_\text{map})), find which cell indices ((c_x, c_y)) it falls into.

### Step 1: Translate into the grid’s origin

You first remove the translation:

- (p_x' = x_\text{map} - o_x)
    
- (p_y' = y_\text{map} - o_y)
    

Now ((p_x', p_y')) is the vector from the grid origin to your point, but still in the map’s orientation.

### Step 2: “Unrotate” (rotate by (-\theta))

To get from map orientation back to grid orientation, you apply the **inverse rotation**.

For a rotation matrix, the inverse is its transpose (because it’s orthonormal). That’s why you see a different sign pattern:

- (u_x = \cos\theta , p_x' + \sin\theta , p_y')
    
- (u_y = -\sin\theta , p_x' + \cos\theta , p_y')
    

This is multiplication by (R(\theta)^\top = R(-\theta)):

[  
R(\theta)^\top =  
\begin{bmatrix}  
\cos\theta & \sin\theta \  
-\sin\theta & \cos\theta  
\end{bmatrix}  
]

So:

# [  
\begin{bmatrix}  
u_x \  
u_y  
\end{bmatrix}

R(\theta)^\top  
\begin{bmatrix}  
p_x' \  
p_y'  
\end{bmatrix}  
]

Conceptually: you’re “undoing” the grid’s orientation to get coordinates in the grid’s local frame.

Now ((u_x, u_y)) is in “meters in grid coordinates”, just like ((d_x, d_y)) earlier.

### Step 3: Go from meters back to indices

Each cell is size (r), indexed from 0. The internal continuous cell coordinate is:

- (u_x \in [c_x \cdot r, (c_x+1)\cdot r))
    
- (u_y \in [c_y \cdot r, (c_y+1)\cdot r))
    

To get the index, you divide and floor:

- (c_x = \left\lfloor \frac{u_x}{r} \right\rfloor)
    
- (c_y = \left\lfloor \frac{u_y}{r} \right\rfloor)
    

Why floor?

- If (u_x = 0.3r) → cell 0.
    
- If (u_x = 1.7r) → cell 1.
    
- In general, (\text{floor}(u_x / r)) picks the cell whose interval you’re in.
    

This matches the forward case: you centered the cell at ((c_x + 0.5) r), which lies strictly inside that interval.

---

## 4. Border and off-by-one issues

You mentioned:

> Pitfall: Off-by-one at borders. Clamp to [0..width-1], [0..height-1].

Why is this a thing?

Because at the boundaries, you get edge cases like:

- A point exactly on the outer boundary:  
    e.g. (u_x = \text{width} \cdot r). Then  
    (\frac{u_x}{r} = \text{width}), and  
    (\text{floor}(\text{width}) = \text{width}), which is **out of range** (valid indices go up to (\text{width}-1)).
    
- Floating-point noise:  
    A point that should be inside might numerically look like just outside, giving (-1) or (\text{width}) as index.
    

So two common policies:

1. Treat “exactly on outer boundary” as **outside** the map and reject.
    
2. Or clamp:
    
    - (c_x = \min(\max(c_x, 0), \text{width}-1))
        
    - (c_y = \min(\max(c_y, 0), \text{height}-1))
        

Clamping is often used to avoid crashes or invalid memory access, but conceptually it means you’re snapping out-of-bounds points to the nearest valid cell.

---

## 5. One subtle convention issue

Your formulas assume:

- Increasing (c_x) is positive x in both grid and map.
    
- Increasing (c_y) is positive y in both grid and map.
    

If your grid uses the usual **image convention** (row index increases downward), then the grid’s y-axis points _down_, but the map’s y-axis usually points _up_. In that case you would flip the sign somewhere (e.g. use (-(c_y + 0.5) r) or adjust (\theta)).

Not wrong, just something to keep consistent so you don’t get a mirrored map and wonder why robots are walking through walls.

---

## 6. Big-picture view

Mathematically, your mapping is a standard 2D **rigid-body transform**:

- Forward:  
    (p_\text{map} = O + R(\theta) , p_\text{grid})
    
- Inverse:  
    (p_\text{grid} = R(\theta)^\top , (p_\text{map} - O))
    

Then you convert between continuous grid coordinates and discrete cell indices using:

- Multiply/divide by resolution (r)
    
- Add (0.5) for centers
    
- Use floor to go from continuous position to discrete cell index
    

So what you’ve got is the classic, clean way to go between “which cell?” and “where in the world is that?” in any grid-based map system.

## 4. Intuitive picture

Imagine a sheet of graph paper (the grid) lying on a table (the map):

- If the paper is not rotated, its lines match the table’s x/y directions. That’s θ=0\theta = 0θ=0. Rotation matrix becomes identity; everything is trivial.
    
- If you rotate the paper 45° counterclockwise, then “one square to the right on the paper” is “one square’s worth of distance in a direction diagonal in the room”.  
    The rotation matrix is the math that turns “(1 cell right, 0 up)” into “(some Δx, some Δy in the room)”.




![[Pasted image 20251204190418.png]]Great question. Short version:

- **Planning & reservations think in squares (grid cells).**
    
- **Robots, physics, ROS messages, and viewers live in meters (world).**  
    So you need a clean, lossless way to hop between those two views.
    

Here’s the why + where, in plain terms.

---

# Why convert grid points → world points?

## 1) To turn a planned cell path into an executable robot path

Your router/WHCA* outputs a **sequence of cells** (e.g., [(7,12), (8,12), …]).  
But a robot controller—and ROS messages—expect **poses in meters** (x,y,θ) in the `map` frame.

- **nav_msgs/Path** is a list of **PoseStamped** in world units.
    
- Your **PathFollower** needs real positions to compute errors and a preferred velocity.
    

If you don’t convert:

- You can’t publish a standard Path.
    
- The follower can’t compute distances/angles correctly.
    
- The Unity/RViz line will not be drawn (it needs world coordinates).
    

## 2) To make visuals line up (Unity/RViz)

Viewers render in a world coordinate system:

- **/map** (OccupancyGrid) already has an **origin** and possibly a **rotation (θ)**.
    
- Lines, markers, and agent poses must be in the **same frame** (usually `map`).
    

If you don’t convert:

- Paths will appear shifted or rotated relative to the floorplan.
    
- Agents will “drive off” the aisles visually, even if the grid indices are correct.
    

## 3) To compute safe motions and metrics in real units

Most control and safety math is **metric**:

- ORCA uses **positions (m)** and **velocities (m/s)** to enforce collision-free motion.
    
- TTC (time-to-collision), min distance, tracking error → all in meters/seconds.
    

If you keep everything in grid indices:

- You’d be mixing “cells per tick” with “meters per second,” which breaks ORCA/TTC semantics.
    
- KPIs become meaningless or incomparable across layouts with different resolutions.
    

## 4) To keep frames consistent across ROS

ROS tools expect consistent **frames**:

- `nav_msgs/Path.header.frame_id = "map"`
    
- `nav_msgs/Odometry`: pose in `odom`/`map`, child = `base_link_<id>`
    
- `/tf`: transforms between `map → odom → base_link`
    

If you don’t convert:

- You end up publishing paths/poses in a nonstandard, “cell-based” frame no tool understands.
    
- tf2 can’t relate your path to your map, and replay/visualization break.
    

---

# Where exactly you use grid→world (and world→grid)

Think: **planning & constraints** live in grid, **execution & rendering** live in world. Conversions sit at the seams.

|Component|Representation it prefers|Where you convert & why|
|---|---|---|
|**Router (WHCA*)**|Grid cells (space×time)|**After planning**: convert each cell to world (meters) to produce `nav_msgs/Path` for execution/visualization.|
|**ReservationTable**|Grid cells + time slots|No world math here. It checks cell conflicts.|
|**WorldNode / PathFollower**|World (meters, `map`)|Needs waypoints in meters to compute heading/cross-track error → uses the world path the router produced.|
|**Local ORCA**|World (meters & m/s)|Uses agent positions/velocities in meters; neighbors come from world poses.|
|**CollisionChecker**|Both|Computes distances/TTC in **meters**; may map a world pose **back to grid** to check “still on a free cell?”.|
|**Unity / RViz**|World (map frame)|Draws map, paths, agents; requires world coordinates.|
|**Allocator**|Either|Cost can use grid distances (fast) or world distances; doesn’t demand conversion, but it’s useful for exactness.|

---

# Two conversions you must have

1. **`coord(cell) → (x,y)`** (grid→world)
    
    - Input: cell index `(cx, cy)`
        
    - Output: world point `(x, y)` in meters (`map` frame), **cell center**
        
    - Uses: **Path stamping** (cells → PoseStamped), drawing markers, any world-space debug
        
2. **`world → cell`** (world→grid)
    
    - Input: world point `(x, y)`
        
    - Output: cell index `(cx, cy)`
        
    - Uses: **Safety checks** (is the robot in a free cell?), metrics (density per cell), reacting to dynamic blocks (mouse-clicked world points → cells)
        

> Important: the map carries an **origin pose** `(ox, oy, θ)` and **resolution** (m/cell). Your conversion must honor both translation **and rotation**. Many maps are rotated.

---

# Concrete moments in your loop where conversion happens

- **After planning:**  
    Router finishes [(7,12)…] → call `coord()` per cell → build `nav_msgs/Path` (world coordinates) → send to World.
    
- **During execution (each tick):**  
    World’s **PathFollower** reads the next waypoint (already in world meters) → computes preferred velocity.  
    ORCA takes current world poses → outputs safe world velocity.
    
- **During safety checks / KPIs:**  
    Convert each agent’s world pose back to a **cell** to verify it’s not in a blocked cell and to compute **density** or **gridlock counts**.  
    Compute **TTC/min distance** in meters (no conversion needed there).
    
- **During visualization:**  
    Unity/RViz draw the **map** once (already world-aligned) and overlay world-space paths/poses. No surprises.
    

---

# What goes wrong if you skip conversions (classic bugs)

- Path lines appear **half a cell offset** or at a **weird angle** compared to aisles (you forgot origin rotation or 0.5-cell center).
    
- Robots look like they **clip shelves** in Unity even though the grid path is valid (wrong cell→world math).
    
- TTC/min-distance spike randomly (mixing cells/ticks with meters/seconds).
    
- Reservation says “conflict-free,” but the world thinks the robot entered a wall (world→cell inverse is wrong).
    
- RViz “Fixed Frame: map” shows nothing on your path topic (you published cell coordinates in a world message).
    

---

# Mental model (the 10-second memory trick)

- **Grid** = the **skeleton** for planning (legal moves between squares).
    
- **World** = the **skin** for motion and rendering (meters and seconds).
    
- **Conversions** = ligaments connecting skeleton and skin so the body moves correctly.
    

Define them once in `GridMap` and everything else—router, reservations, ORCA, world, Unity—snaps together.




Here’s a clear, implementation-ready brief for the **`WorldModel` skeleton (agents repo, obstacles ref)** task—no code, just exactly what to design, why it matters, and how you’ll know it’s done.

---

## 1) Purpose (what `WorldModel` is)

`WorldModel` is the **authoritative, in-memory state** of your simulated world. It is _not_ a ROS node; it’s a data model used **inside** `world_node`. It must be **deterministic**, **fast**, and **boringly predictable**, because every tick reads/writes here.

**Owns**

- All **agents** (pose, twist, kinematic limits, state).
    
- Reference to **static geometry** via a `GridMap` (your obstacles/aisles).
    
- Pointers to **assigned time-stamped paths** (per agent).
    
- Optional: orders in flight, map/version metadata.
    

**Used by**

- `DynamicsIntegrator` (read/update agents every tick).
    
- Path follower / ORCA (read states, write commands via world node).
    
- Publishers (compose `AgentsStateArray`, `Odometry`, markers).
    
- KPI logger (utilization, TTC p5, min-dist p5, density).
    

---

## 2) Interfaces (what public methods it should expose)

Think “Repository pattern” with invariants:

- `getAgent(id) → Agent (read-only copy or const view)`
    
- `upsertAgent(Agent) → void` (validate, then commit)
    
- `forEachAgent(fn) → void` (deterministic iteration order)
    
- `countAgents() → int`
    
- `assignPath(agent_id, TimedPath, path_version) → void`
    
- `getAssignedPath(agent_id) → TimedPath?`
    
- `grid() → GridMap&` (read-only reference)
    
- **Tick support** (optional but helpful):
    
    - `beginTick(t)` → internal snapshot/version++
        
    - `commitTick()` → make updates visible; return summary stats (num updates, bounds touched)
        

> Keep mutation centralized: only `world_node` (on its single executor thread) mutates `WorldModel`. Everyone else reads **snapshots** or copies.

---

## 3) Data model (what it stores)

### Agents

Per agent record must contain:

- `id` (string) — unique key
    
- **Kinematic state**: `pose (x,y,θ)`, `twist (vx,vy,ω)`
    
- **Limits**: max speed/accel/turn
    
- **Footprint**: radius (meters)
    
- **FSM state**: `Idle | Executing | Blocked`
    
- **Timestamps**: `state_entered_at`, `last_updated_at` (sim time)
    
- **Housekeeping**: `path_version` last accepted; `goal_id` (optional)
    

### Geometry

- `grid : GridMap` (immutable reference during a run)
    
- `map_hash` (string) and `map_version` (int) for reproducibility
    

### Routing links

- `assignedPaths : Map<agent_id, TimedPath>` (each has `t0, dt, horizon_k, stamped poses`, and `path_version`)
    

### (Optional) Orders

- `ordersInFlight : List<OrderInfo>` (for utilization and cycle-time metrics)
    

---

## 4) Invariants (rules `WorldModel` must enforce)

1. **Pose on free space**  
    The agent’s `(x,y)` converted to a grid cell must be **in bounds** and **free** (by `GridMap.isFree`).  
    _Why_: prevents “inside shelf” states that wreck collision checks and visuals.
    
2. **Finite, sane numbers**  
    No NaNs/infs; speeds must respect limits (or be clamped upstream).
    
3. **Deterministic iteration**  
    Iterating agents must be repeatable (e.g., lexicographic by id), so tick order is stable.
    
4. **State machine validity**  
    Allowed transitions only (e.g., `Idle→Executing→Idle`, `Executing→Blocked→Executing/Idle`). Track `state_entered_at` for metrics.
    
5. **Path ownership**  
    At most one **current** `TimedPath` per agent; `path_version` increases monotonically on new assignment.
    
6. **Map consistency**  
    `grid.info` and `map_hash` match the `/map` you published; if `map_version` changes (dynamic blocks), you bump your version and **invalidate** affected paths (upstream replan).
    

---

## 5) Read/Write flows (how it’s used each tick)

**Read phase (start of tick)**

- `world_node.tick()` asks for a stable view:
    
    - iterate agents → feed PathFollower & ORCA
        
    - read `assignedPaths[agent_id]` for schedule
        

**Write phase (end of tick)**

- `DynamicsIntegrator` computes next pose/twist → calls `upsertAgent(agent’)`
    
- Optional: attach per-tick annotations (e.g., min-dist for KPI) into a side buffer
    
- After all updates: `commitTick()` and publishers fire `/odom`, `/tf`, `/world/agents_state`
    

**Why this separation:** Ensures everyone works on a consistent snapshot within a tick (no mid-tick partial updates).

---

## 6) Validation logic (what checks to run on every update)

- **Bounds & occupancy:** Convert `(x,y)` → cell, reject if OOB or blocked.
    
- **Speed/accel:** Either already clamped by `DynamicsIntegrator` or re-checked here (log if out of spec).
    
- **State transitions:** If going `Blocked→Executing` without a new path, warn (helpful sanity).
    
- **Monotonic time:** `last_updated_at` must not go backwards.
    

> Decisions: **reject** or **clamp**?
> 
> - Reject: corrupt inputs (OOB, NaN, wrong state).
>     
> - Clamp: small numeric overshoots from integration.
>     

---

## 7) Performance choices (so it scales smoothly)

- **Primary store:** `unordered_map<string, Agent>` (or dictionary) for O(1) lookup; keep a **sorted index** of ids for deterministic iteration.
    
- **Snapshot buffers:** Keep a light **read-only copy** for publishers each tick (avoid readers touching live state).
    
- **No cross-thread locks**: Run everything on the world node’s single executor thread; publish from there after commit.
    

---

## 8) Logging & telemetry (what to record)

- **Run metadata**: `run_id`, `seed`, `map_hash`, `dt`
    
- **Per-tick summary:** number of agents updated, any rejections/clamps
    
- **Versioning:** `path_version` per agent when it changes
    
- **Events:** state transitions (with time), replan events (if world is the source of truth)
    

These feed your CSVs and make reproductions credible.

---

## 9) Integration points (who calls what)

- **`DynamicsIntegrator` → `WorldModel`**: `getAgent` (read), `upsertAgent` (write)
    
- **`PathFollower` (and ORCA) → `WorldModel`**: read agent states and assigned paths
    
- **Publishers**: after `commitTick()`, use a **snapshot** to compose `/world/agents_state`
    
- **Router**: writes paths via a service handled by `world_node`, which calls `assignPath` on `WorldModel`
    
- **Reservation server**: never mutates `WorldModel`; may read to visualize markers (optional)
    

---

## 10) Acceptance checklist (“done means done”)

- **Integrity**
    
    - Updating an agent whose pose falls on a blocked or out-of-bounds cell is **rejected with a clear reason**.
        
    - Deterministic iteration order verified across runs with the same seed.
        
- **Tick semantics**
    
    - Within a tick, all readers see a **consistent** snapshot; after `commitTick()`, publishers use that snapshot.
        
- **Path assignment**
    
    - Assigning a new `TimedPath` replaces the old one and **increments** `path_version`.
        
    - The world refuses to assign a path whose `t0` is in the past relative to `/clock`.
        
- **Map consistency**
    
    - `map_hash` is present in logs; changing the grid bumps `map_version` and marks affected paths for replan.
        
- **Throughput**
    
    - 20 agents update `< 1 ms` on your machine (ballpark), leaving headroom for planner and ORCA.
        

---

## 11) Pitfalls to avoid (and what to do instead)

- **Letting anyone mutate agents directly**  
    → Always go through `WorldModel.upsertAgent` to keep invariants true.
    
- **Mixing static and time constraints**  
    → `isFree` checks **static** map only. Time conflicts live in **ReservationTable**.
    
- **Implicit iteration order**  
    → Maintain a sorted id list; never rely on hash iteration order.
    
- **Publishing from partially updated state**  
    → Publish **after** `commitTick()` using a snapshot.
    

---

## 12) Tiny life-cycle sketch (mental model)

1. `world_node.beginTick(t)` → `WorldModel.beginTick(t)`
    
2. Read agents/paths → compute `v_pref` → ORCA → integrate
    
3. For each agent: `upsertAgent(new_state)`
    
4. `WorldModel.commitTick()`
    
5. Publishers read snapshot → `/odom`, `/tf`, `/world/agents_state`
    
6. KPI logger digests snapshot & annotations
    

---

If you implement the **skeleton** exactly like this—tight repository API, clear invariants, deterministic iteration, and clean snapshots—everything else (integrator, router, ORCA, telemetry) will plug in smoothly and your runs will be reproducible on day one.




In ROS 2, an **executor** is basically the “scheduler” that decides **which callback runs when, and on which thread** (subscription callbacks, timers, services, action results, etc.). ([ROS Documentation](https://docs.ros.org/en/iron/p/rclpy/rclpy.executors.html "rclpy.executors module — rclpy 3.2.1 documentation"))

### SingleThreadedExecutor (rclpy)

- **One OS thread** (the same thread that calls `spin()`).
    
- Runs callbacks **one at a time**: callback A must finish before callback B can start. ([ROS Documentation](https://docs.ros.org/en/iron/p/rclpy/rclpy.executors.html "rclpy.executors module — rclpy 3.2.1 documentation"))
    
- Pros: simplest, easiest to reason about, most deterministic ordering (still not perfectly deterministic if timing differs, but far less chaos).
    
- Cons: one slow callback (path planning, sleep, blocking IO) stalls **everything**.
    

In rclpy, the docs say it “runs callbacks in the thread that calls `Executor.spin()`.” ([ROS Documentation](https://docs.ros.org/en/iron/p/rclpy/rclpy.executors.html "rclpy.executors module — rclpy 3.2.1 documentation"))

### MultiThreadedExecutor (rclpy)

- Uses a **pool of worker threads**, so multiple callbacks can run “at the same time.” ([ROS Documentation](https://docs.ros.org/en/iron/p/rclpy/rclpy.executors.html "rclpy.executors module — rclpy 3.2.1 documentation"))
    
- You can set `num_threads`; if `None`, rclpy may auto-pick based on CPU affinity (or default to 2). ([ROS Documentation](https://docs.ros.org/en/iron/p/rclpy/rclpy.executors.html "rclpy.executors module — rclpy 3.2.1 documentation"))
    
- Pros: better throughput, avoids “one callback blocks the whole node”, helps with service/action deadlocks, good for IO-heavy callbacks.
    
- Cons:
    
    - **Ordering becomes nondeterministic** (race-y). Two callbacks that were “A then B” might become “B then A” across runs.
        
    - You must protect shared state (locks) and/or use callback groups.
        

#### Callback groups (the traffic cops)

ROS 2 uses **callback groups** to control what’s allowed to run in parallel. ([ROS Documentation](https://docs.ros.org/en/galactic/How-To-Guides/Using-callback-groups.html?utm_source=chatgpt.com "Using Callback Groups — ROS 2 Documentation"))

- _MutuallyExclusive_ group: only one callback from that group at a time.
    
- _Reentrant_ group: callbacks in that group may run concurrently. ([ROS Documentation](https://docs.ros.org/en/rolling/Concepts/Intermediate/About-Executors.html?utm_source=chatgpt.com "Executors — ROS 2 Documentation: Rolling documentation"))
    

### StaticSingleThreadedExecutor

Here’s the important twist: **this is a C++ (rclcpp) executor concept**, not something you generally have available in Python `rclpy`.

- In ROS 2 docs (C++ side), the “Static Single-Threaded Executor” is described as optimizing overhead by scanning node entities once instead of repeatedly. ([ROS Documentation](https://docs.ros.org/en/foxy/Concepts/About-Executors.html?utm_source=chatgpt.com "Executors — ROS 2 Documentation: Foxy documentation"))
    
- In `rclpy`, there’s an open/closed discussion asking why it isn’t implemented, which strongly suggests **it’s not part of rclpy’s executor set**. ([GitHub](https://github.com/ros2/rclpy/issues/1177?utm_source=chatgpt.com "StaticSingleThreadedExecutor · Issue #1177 · ros2/rclpy"))
    
- Also, in C++ circles, it’s been discussed as deprecated-ish because the performance improvements got merged into other executors. ([Open Robotics Discourse](https://discourse.openrobotics.org/t/the-ros-2-c-executors/38296?utm_source=chatgpt.com "The ROS 2 C++ Executors"))
    

So in Python you typically choose between:

- `SingleThreadedExecutor`
    
- `MultiThreadedExecutor` ([ROS Documentation](https://docs.ros.org/en/iron/p/rclpy/rclpy.executors.html "rclpy.executors module — rclpy 3.2.1 documentation"))
    

### Practical “when should I use what?”

- Use **SingleThreadedExecutor** when you want simplicity + determinism and your callbacks are fast.
    
- Use **MultiThreadedExecutor** when you have blocking/slow callbacks or you need concurrency — but then you should design for nondeterminism (locks, snapshots, sorted iteration, callback groups).
    
- If you were hoping “StaticSingleThreadedExecutor” would make Python faster: in rclpy, the closest practical win is **reduce callback load**, avoid creating/destroying entities in hot loops, and keep heavy compute out of callbacks (or move it to C++ / separate process).
    

Tiny example (rclpy, two nodes in one process):

```python
from rclpy.executors import MultiThreadedExecutor

exec = MultiThreadedExecutor(num_threads=4)
exec.add_node(gridmap_node)
exec.add_node(worldnode)
exec.spin()
```

One last nerd-warning: because of Python’s GIL, CPU-bound Python code won’t truly run in parallel, but MultiThreadedExecutor still helps a lot for **IO waits** and for callbacks that drop into C extensions (which may release the GIL).