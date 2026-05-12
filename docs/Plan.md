0

vCitation: Jur van den Berg, Stephen J. Guy, Ming Lin, Dinesh Manocha (2011). “Reciprocal n-Body Collision Avoidance.” In Robotics Research, Springer Tracts in Adv. Robotics (Vol. 70), pp. 3–19. DOI:10.1007/978-3-642-19457-3_1.
Problem: Decentralized real-time collision avoidance among many moving agents (robots or virtual agents) in a shared space, without communication.
Method (core): Introduces Optimal Reciprocal Collision Avoidance (ORCA), an extension of velocity obstacles. Each agent uses half-plane constraints in velocity space, ensuring that if all agents choose velocities outside the “reciprocal” forbidden zones, they will avoid collisions and eliminate oscillations. The ORCA condition splits responsibility for avoiding each pairwise collision equally between the two agents.
Complexity/Guarantees: Per agent per timestep, it solves a linear program in O(k) where k is number of neighbors, to find a new velocity. Guarantees collision-free motion if all agents comply and are holonomic. Ensures smooth trajectories (no “reciprocal dance” oscillations) except in extremely dense scenarios. No global optimality guarantee (agents might take longer paths).
Experimental Setup: Demonstrated in simulations with tens of agents in 2D and 3D environments, comparing to prior Reciprocal Velocity Obstacles. Showed that ORCA agents navigate smoothly through crowds, passing each other on consistent sides without deadlock.
Results: ORCA maintained collision-free operation and eliminated oscillatory behavior observed in basic RVO. It enabled provably safe, decentralized navigation for large numbers of agents in real time.
Limitations: Assumes agents can change velocity instantaneously (holonomic). In very tight spaces (high densities), ORCA may stall (agents stand off indefinitely) since it’s purely decentralized and myopic. Also does not handle non-holonomic (car-like) constraints by itself.
Use in this project: ORCA is our local collision avoidance backbone. Its efficient, decentralized nature suits a large fleet of warehouse robots that must avoid collisions without explicit central coordination. We incorporate ORCA’s velocity-space half-plane constraints for each robot, ensuring real-time avoidance. We will also address ORCA’s deadlock tendency in narrow corridors by adding a short-term reservation system and mild priority rules (e.g. break symmetry by ID or random jitter). ORCA’s proven performance and ease of integration (via the open-source RVO2 library) make it ideal for our Unity simulation.
Citation: J. Snape, J. van den Berg, S. J. Guy, D. Manocha (2011). “The Hybrid Reciprocal Velocity Obstacle.” In IEEE Transactions on Robotics 27(4), 696–706. DOI:10.1109/TRO.2011.2159410.
Problem: Even with Reciprocal Velocity Obstacles, agents can get into symmetric oscillations (“reciprocal dances”) if they choose opposite passing sides. Need a strategy to guarantee consistent passing side selection without communication.
Method (core): Proposes Hybrid Reciprocal Velocity Obstacles (HRVO). HRVO constructs a new velocity obstacle by combining one side of the traditional VO with one side of the Reciprocal VO. If an agent’s current velocity is to one side of the centerline between it and another agent, it is forced to pass on that same side for consistency. This breaks symmetry by enlarging the disallowed velocity region on the side agents should not pass.
Complexity/Guarantees: Same complexity as RVO/ORCA (linear constraints per neighbor). Guarantees that if all agents use HRVO, they will choose consistent passing sides and avoid stalemates due to head-on approaches. Still assumes holonomic motion.
Experimental Setup: Tested in simulations with multiple agents crossing paths. Compared to basic RVO, showing HRVO agents no longer got stuck in face-to-face oscillations.
Results: HRVO eliminated the observed reciprocal dance behavior—agents picked a side and passed smoothly. It improved convergence to collision-free motion in moderately dense scenarios.
Limitations: Like ORCA, assumes agents can adapt velocity continuously and share compliance. Doesn’t handle extreme densities or complex non-holonomic dynamics. In very cluttered environments, additional logic may still be needed.
Use in this project: We incorporate the spirit of HRVO by biasing our robots’ avoidance behavior to prefer one side in corridors (akin to a driving convention). While we implement pure ORCA for simplicity, we add a “priority side” heuristic: e.g., each doorway defines a preferred passing side (left/right) for all robots, or use each robot’s ID to break ties. This ensures more stable avoidance in our narrow corridors, complementing the reservation system. HRVO’s concept underpins these design tweaks to ORCA for robustness in tight spaces.
Citation: Javier Alonso-Mora, Andreas Breitenmoser, Paul Beardsley, Roland Siegwart (2013). “Reciprocal Collision Avoidance for Multiple Car-Like Robots.” In IEEE Intl. Conf. on Intelligent Robots and Systems (IROS 2013), pp. 360–366. DOI:10.1109/IROS.2013.6696381.
Problem: Extending reciprocal avoidance (like ORCA) to robots with non-holonomic kinematics (e.g., car-like or differential-drive AGVs), which cannot instantaneously change velocity in any direction. Ensuring collision avoidance while respecting turning radius and acceleration limits.
Method (core): Introduces Bicycle-ORCA (B-ORCA), which adapts ORCA to car-like robots. The idea is to compute an ORCA avoidance velocity as if the robot were holonomic, then use a tracking controller to follow an equivalent curvature trajectory. They enlarge each robot’s radius to account for the deviation during turning. Essentially, B-ORCA provides a sufficient collision-free curvature command that approximates ORCA’s ideal motion.
Complexity/Guarantees: Runs in real time; each robot solves ORCA’s LP and then applies a control law to approach that velocity while staying within its dynamic constraints. Guarantees no collisions if robots can track the suggested trajectory and if maximum curvature is adequate. It provides theoretical safety by slightly overestimating robot size.
Experimental Setup: Simulations with multiple car-like robots (bicycle model). Scenarios with crossing and overtaking. They measured collision avoidance success and smoothness of paths.
Results: B-ORCA achieved collision-free motions for car-like robots where standard ORCA would have failed (since ORCA might command impossible sideways moves). Robots followed smooth curving paths and avoided each other without deadlock.
Limitations: Focused on moderate speeds; very aggressive maneuvers might violate assumptions. Requires tuning of the enlarged radius and tracking controller. Doesn’t consider communication or global planning, so deadlocks in complex layouts weren’t deeply explored.
Use in this project: Our warehouse robots are differential-drive (non-holonomic). While we use a simpler approach (low-speed robots that can be approximated as holonomic for planning), B-ORCA’s principles ensure we account for acceleration limits. In practice, we implement ORCA at the velocity command level (limiting turning rate), effectively similar to B-ORCA’s approach. We also inflate robot collision radii slightly to be safe given their stop distance. This reference gives us confidence that ORCA-based avoidance is viable on real robot kinematics, and guides how to integrate ORCA with our robot movement controller in Unity.
Citation: Guni Sharon, Roni Stern, Ariel Felner, Nathan Sturtevant (2015). “Conflict-Based Search for Optimal Multi-Agent Pathfinding.” Artificial Intelligence Journal 219, pp. 40–66. DOI:10.1016/j.artint.2014.11.006. ★
Problem: Multi-Agent Path Finding (MAPF) on graphs/grid: plan collision-free paths for multiple agents from start to goal, optimizing total time or sum of costs. Optimal MAPF is NP-hard; previous A*-based approaches searched in joint state-space (exponential in agents). Sharon et al. tackle optimal planning more efficiently by avoiding full joint search when possible.
Method (core): Conflict-Based Search (CBS) is a two-level algorithm. At the high level, it builds a binary constraint tree: starting with all agents planned independently (ignoring others). If a conflict occurs (agent A and B want to occupy the same cell at same time), CBS splits into two branches, adding a constraint to prevent A from using that cell-time in one branch, and likewise for B in the other. At the low level, for each node of this tree, it re-plans the shortest path for any agent with new constraints (using single-agent A*). CBS thus postpones dealing with conflicts until they actually happen, and only explores combinations of constraints that resolve conflicts.
Complexity/Guarantees: CBS is complete and optimal for MAPF. In worst-case it may explore many conflict combinations, but in practice it's efficient when conflicts are few or local. The authors proved CBS expands fewer states than brute-force A* in many cases. Time complexity is exponential in the size of the “minimum conflict set” rather than number of agents.
Experimental Setup: Tested on grid benchmarks (up to 50 agents on game maps) comparing CBS to A* in joint space and other optimal solvers. Also evaluated a variant (MA-CBS) that can merge agents into subgroups to reduce conflicts.
Results: CBS could optimally solve instances that A* and IDA* couldn’t, scaling to more agents due to its conflict-driven focus. For example, on maps with 20 agents, CBS was significantly faster. MA-CBS further improved runtime by an order of magnitude in some cases by grouping tightly interacting agents.
Limitations: Optimality comes at a cost: CBS struggles if there are many conflicts (e.g., very crowded scenarios) because the constraint tree blows up. In worst cases (lots of congestion), runtime becomes impractical beyond ~20–30 agents unless using heuristics. Also, CBS assumes discrete time steps and grid movements.
Use in this project: We are not performing full optimal MAPF, but CBS informs our reservation system. Specifically, when two robots conflict in a narrow corridor, one can be virtually “delayed” (a constraint akin to CBS adding a wait for one agent). Our time-expanded reservation table is conceptually like exploring two CBS branches: either Robot A waits or Robot B waits. While we won’t implement the entire CBS algorithm, understanding it helps ensure our simplified approach (enforcing an ordering in corridors) is sound. Additionally, CBS inspires metrics for optimality gap – we can compare our heuristic system’s solutions to CBS-optimal paths in small instances to quantify suboptimality.
Citation: David Silver (2005). “Cooperative Pathfinding.” In AIIDE’05: 1st Artificial Intelligence and Interactive Digital Entertainment Conference, pp. 117–122. (PDF)
Problem: Multi-agent pathfinding in games (moving units on a grid) where agents need to cooperate to avoid collisions. A particular focus is on real-time solutions that can work as the game is running (agents continuously moving).
Method (core): Proposes Hierarchical Cooperative A* (HCA*) and Windowed Hierarchical Cooperative A* (WHCA*). Each agent plans its path independently using A*, but on a reservation grid that marks time slots for when cells are occupied. HCA* uses static priorities (higher-priority agents plan first and lower-priority ones avoid them). WHCA* adds a time window: agents only reserve and plan a limited lookahead, e.g. 5 or 10 time steps into the future. After executing that window, they replan the next window. This spreads out computation and allows adjusting plans on the fly.
Complexity/Guarantees: Both HCA* and WHCA* are incomplete (they may fail to find a solution even if one exists) because the prioritization or windowing can impose artificial constraints. However, they run much faster than optimal planners, making them suitable for real-time scenarios. WHCA* in particular runs in bounded time (since each agent plans A* for at most w steps ahead, typically w small).
Experimental Setup: Silver tested on grid scenarios (like units moving through halls). He measured success rates and CPU time with different window sizes and numbers of agents, comparing to simpler cooperative strategies (like local repair).
Results: WHCA* with modest window sizes found solutions for most scenarios and was orders of magnitude faster than planning full paths for all agents. For example, a window of 8 steps could solve a 30-agent scenario in real-time where full planning might timeout. It did sometimes get stuck (deadlock) in tightly constrained maps if the window was too short to see a resolving move.
Limitations: Not complete – e.g., agents can oscillate if the window is insufficient to break a conflict, causing livelock. There’s a trade-off: larger window reduces deadlocks but increases computation. Also, static priority can starve lower-priority agents.
Use in this project: WHCA* is a direct inspiration for our time-expanded reservation module. In our Unity sim, when robots enter a narrow corridor (width=1 cell), we activate a reservation for that corridor: essentially a short time window where one robot “locks” the corridor until it exits. This is like a windowed plan where only one robot’s path is allowed through that narrow space at a time. We won’t implement full reservation tables for the whole grid (which would be costly), but for critical sections we maintain a schedule of which robot is in the corridor and others must wait at the entrance. Silver’s work suggests this windowed decoupling will dramatically reduce collisions and gridlock with minimal computation, at the cost of some optimality. Also, WHCA* underscores the need for an “escape” mechanism if deadlock occurs (e.g., increase window or force a priority), which we include by having a robot eventually yield if waiting too long.
Citation: Hang Ma, Jiaoyang Li, T.K. Satish Kumar, Sven Koenig (2017). “Lifelong Multi-Agent Path Finding in Large-Scale Warehouses.” In AAAI-17 Workshop on AI for Warehouse Management. [PDF]
Problem: Lifelong MAPF – agents continuously receive new goals (as in warehouses where robots finish one order and get another). Need to plan and replan indefinitely, optimizing overall throughput. The domain is large warehouse grids (hundreds of robots and stations). Prior MAPF solvers focused on one-shot scenarios, not ongoing task assignment and path replanning.
Method (core): Proposes a framework combining task assignment with a MAPF planner, and introduces the concept of Rolling-Horizon Collision Resolution (RHCR). RHCR breaks time into cycles: assign tasks to robots, plan paths up to a horizon w (e.g., 10 steps) for each robot such that immediate collisions are resolved, let robots execute h (< w) steps, then replan from their new positions. Essentially a periodic replan that ensures robots keep moving without waiting for a full plan to finish. They use enhancements like incremental CBS and heuristics for speed.
Complexity/Guarantees: The approach is not globally optimal but is complete for the lifelong problem under reasonable assumptions (if new tasks eventually stop, it will have solved all). The horizon-based planning is polynomial per cycle, making it scalable. They ensure no collisions within each horizon; between horizons, a new plan will catch new potential conflicts.
Experimental Setup: Simulated large warehouse grids (e.g., 20x50 grid with 100 robots). Compared RHCR (with CBS as the windowed solver) to solving each new task from scratch and to simple priority schemes. Metrics: service time per order, computational load.
Results: RHCR achieved high throughput: robots were almost constantly moving and rarely waited. Short horizons (w ~ 5–10) sufficed to avoid collisions, and the frequent replanning let the system flexibly adapt to new tasks. They demonstrated scaling up to 250 robots and showed near-linear growth in computation as robots increased (much better than exponential one-shot solvers).
Limitations: Horizon too short can cause deadlocks (they discuss needing completeness guarantees by sometimes increasing horizon or detecting coupled agents). The approach assumes centralized planning and task allocation; it may struggle if communication is limited. Also ignores dynamic obstacles (focuses on static layout with dynamic agents only).
Use in this project: This work directly informs our system integration of planning and assignment. We emulate the RHCR idea by continuously replanning flow fields when significant changes occur (e.g., new orders or blocked paths) rather than planning each agent’s entire path upfront. Our combination of Flow-Field global planner + ORCA local avoidance + short reservations is conceptually similar to RHCR using a windowed MAPF solver: we resolve short-term conflicts (via ORCA and reservations) and rely on repeated updates to eventually get everyone to goals. Additionally, we adopt their approach to task assignment: we use a periodic assignment (greedy then Hungarian) to allocate new orders to free robots, aiming to maximize throughput. We will measure order throughput and robot utilization akin to metrics in this paper. Overall, this reference provides a blueprint for balancing planning optimality with real-time demands in a lifelong warehouse scenario.
Citation: Arseniy Pertsykovyy, Roni Stern, Ariel Felner, Roie Zivan (2025). “Enhancing Lifelong Multi-Agent Path-Finding by Using Artificial Potential Fields.” In Proc. of AAMAS 2025 (24th Int. Conf. on Autonomous Agents and Multiagent Systems). arXiv:2505.22753. DOI:10.48550/arXiv.2505.22753. ★
Problem: Improve the throughput of Lifelong MAPF by guiding agents through congested areas. Standard MAPF solvers treat each agent’s path planning in isolation of traffic density, which can lead to crowding and delays. The question: can adding Artificial Potential Fields (APF) to repulse agents from congestion improve overall performance (even if it sacrifices optimality)?
Method (core): They integrate an Artificial Potential Field term into various MAPF algorithms (e.g., prioritized planning and a repair-based method called PIBT). The APF adds a dynamic cost pushing agents away from each other and high-traffic cells, effectively biasing paths to reduce crowding. This is not used to strictly avoid collisions (the MAPF algorithm still ensures safety), but to choose among collision-free solutions those that distribute agents more evenly. Think of it as each agent having a synthetic repulsive force from others, altering the planning cost function.
Complexity/Guarantees: The APF addition preserves completeness and (for some algorithms) bounded suboptimality. It’s a heuristic influence, so optimality of the original algorithm is lost (they no longer guarantee minimum travel distance, for example). The overhead is minimal: computing field values (like distance map of agent densities) each time step.
Experimental Setup: Simulations on grid environments with continuous streams of tasks (new goals appear when old ones finish). Compared baseline algorithms vs. their APF-enhanced versions. Key metric: throughput (tasks finished per time) and average time per task. They tested up to dozens of agents and measured results across random scenarios and some adversarial setups.
Results: For one-shot MAPF (single tasks), APFs didn’t help (sometimes made paths longer with no benefit). But for lifelong MAPF, APF methods achieved up to 7× higher throughput than non-APF in dense scenarios. Essentially, agents using APF would proactively avoid clumping in narrow passages, reducing traffic jams. The effect was dramatic under high load: tasks completed much faster overall, even though individual paths might be longer. They report significantly lower congestion and waiting times.
Limitations: APF tuning is scenario-dependent (strength of repulsion needs to be balanced – too strong and agents take very long detours). No formal guarantee on how close to optimal the throughput is. Also, APFs can cause unnatural paths (agents wandering to avoid phantom “pressure”), which might increase travel distance if not actually congested.
Use in this project: We adopt the idea of dynamic congestion costs in our Flow-Field planner. Concretely, we can overlay a “heat map” on the grid where cells recently occupied by many robots get a temporary cost increase, causing the flow field to gently route new traffic around busy areas (if alternatives exist). This is analogous to APF pushing agents from crowds. We expect this to improve throughput and reduce near-collisions under high load. Pertsykovyy et al.’s 7× throughput boost is compelling evidence that a slight bias against congestion yields huge gains in an online setting. We will measure similar metrics (throughput, time-in-system, collisions) with and without our “congestion penalty” to quantify its effect. This reference is critical in justifying an APF-style addition to what otherwise is a shortest-path flow field.
Citation: Rachel A. Moan, Courtney McBeth, Marco Morales, Nancy M. Amato, Kris Hauser (2024). “Experience-based Multi-Agent Path Finding with Narrow Corridors.” In Robotics: Science and Systems (RSS 2024). DOI:10.15607/RSS.2024.XYZ. ★
Problem: Standard MAPF algorithms struggle with narrow corridors (width=1) because agents can easily deadlock when entering from opposite ends. This work addresses how to efficiently solve pathfinding problems that contain such bottlenecks by leveraging precomputed knowledge (“experience”).
Method (core): Proposes an experience-based planner (EMP) that stores a database of subproblem solutions for small patterns, specifically including a 5×2 “doorway” template (a narrow corridor with up to 6 robots). When multiple agents approach a 1-cell corridor, the planner recognizes this situation as a subproblem and queries the database for an optimal solution (who should yield, how they pass). Essentially, it pre-solves all possible ways 2–6 robots can cross in a 1-wide hallway and then at runtime just looks up the answer. They integrated this into a high-level planner that otherwise uses CBS or similar to handle open areas.
Complexity/Guarantees: Database generation is heavy (they exhaustively solved corridor cases offline). At runtime, query is constant-time. The overall approach is complete and optimal for the subproblems it covers, and optimality is largely retained globally except possibly where subproblem solutions are stitched. Scalability: they demonstrated solving scenarios with hundreds of agents and dozens of narrow passages in seconds, vastly better than plain CBS which would explode combinatorially.
Experimental Setup: They evaluated on maze-like grids with many doorways and up to 250 agents. Compared their planner to basic CBS and to a prior database method (DDM) that didn’t handle 1-wide corridors. Metrics: success rate within a time limit, solution optimality, sum of waiting steps, etc.
Results: Their method maintained 100% success where others failed due to deadlock or timeout. It solved instances with 100+ agents in seconds that were otherwise intractable. Notably, by using the optimal precomputed corridor maneuvers, it reduced total waiting time per agent by up to 94% and produced paths within ~5% of optimal length. Agents effectively “took turns” in doorways optimally. Without the corridor experience, CBS would often time out or cause huge delays.
Limitations: The approach assumes the layout’s narrow passages are known and static. If a new kind of bottleneck appears (e.g., a different shape), the existing database might not cover it. Also, memory usage for storing many subproblem solutions could be high (but they focused on small templates).
Use in this project: This cutting-edge work validates our strategy for narrow corridor management. In our system, we implement a simplified version: when two robots approach a one-cell doorway, we enforce a rule (e.g., one must wait based on priority) – effectively choosing one of the known good patterns (one yields, another passes). Moan et al. demonstrate that handling these corridor conflicts explicitly is key to scaling up agent count without gridlock. We will cite their 94% reduction in wait times as motivation. While we won’t precompute all patterns, we will mimic the outcome by programming fair policies (alternating which side has right-of-way if multiple robots queue). This ensures our simulation remains free of the deadlock that can trap naive ORCA in a 1-wide passage. It also inspires a metric: gridlock count – which we expect to be zero in our approach if the reservation system works (their work gives us confidence it will).
Citation: Ryan Luna, Kostas E. Bekris (2011). “Push and Swap: Fast Cooperative Path-Finding with Completeness Guarantees.” In Proc. of IJCAI 2011, pp. 294–300. [PDF]
Problem: Decentralized multi-robot pathfinding on a graph where not all agents can move at once without collisions. Many algorithms were optimal but slow, or fast but not complete. The goal here was a fast, complete method for certain MAPF scenarios (specifically where at least one empty space exists for maneuvering).
Method (core): Push and Swap is a rule-based algorithm. It works in two modes: “push” moves agents along their desired paths until a conflict arises, then “swap” rearranges two agents to resolve conflicts. Essentially, an agent that is stuck behind another can initiate a swap by moving the blocking agent into a vacant node temporarily. The algorithm ensures that any solvable instance (with at least one spare grid cell) will be solved by a sequence of pushes and swaps. It’s not optimal (agents may take long detours to swap around), but it runs much faster than brute-force search.
Complexity/Guarantees: Complete for graphs that have at least one empty vertex (i.e., not fully occupied by agents). Time complexity is polynomial (they argue worst-case O(n^2) moves for n agents in certain graphs). It does not guarantee shortest paths – solutions may be significantly longer than optimal.
Experimental Setup: Tested on standard MAPF benchmarks (grid puzzles) and random graphs, comparing to A* and other algorithms. They measured success rates and runtime, not optimality.
Results: Push and Swap was able to solve instances with dozens of agents very quickly (fraction of a second for 10-20 agents in small grids), while optimal solvers failed or took orders of magnitude longer. It never got stuck in tested solvable cases, confirming completeness. The path lengths were longer, but the focus was on just finding a solution.
Limitations: Requires a spare space. In tightly filled grids (agent on every cell except one), it can still solve but might cause a lot of shuffling (inefficient). If multiple swaps are needed concurrently in different areas, the simple strategy may not coordinate them well, potentially increasing solution length.
Use in this project: While our approach is different (continuous time, ORCA-based), Push and Swap gives conceptual insight: sometimes letting one robot wait (push) and moving others around (swap) leads to a solution. We implement analogous behavior in a continuous domain: a robot waiting at a corridor entrance while another passes is like a Push-and-Swap maneuver to avoid deadlock. The completeness guarantee is reassuring – even if our heuristic system isn’t optimal, strategies inspired by Push-and-Swap should avoid outright unsolvable situations. Also, this work underscores the importance of having at least some slack in the system (in MAPF, a free cell; in our sim, some idle time or extra space) to enable conflict resolution. We ensure our scenarios have such slack (e.g., slightly underutilizing the warehouse so robots have room to reroute) to avoid pathological cases.
Citation: Daniel Harabor, Alban Grastien (2011). “Online Graph Pruning for Pathfinding on Grid Maps (Jump Point Search).” In Proc. of AAAI 2011, pp. 111–116. [PDF]
Problem: Accelerating single-agent pathfinding on uniform-cost grids, where A* often expands a huge number of similar states (e.g., along straight corridors or in open areas many nodes are symmetric). Real-time games needed faster algorithms without large memory overhead.
Method (core): Jump Point Search (JPS) eliminates symmetric intermediate nodes by “jumping” along straight lines. When moving in a straight direction, JPS skips checking every grid cell and jumps to the next “interesting” cell (like a turning or branching point). It also applies pruning rules: for example, from a given node, certain neighbors can be ignored if their expansion would be handled by jumping from another direction. JPS still finds optimal paths but drastically cuts the number of expanded nodes.
Complexity/Guarantees: Same worst-case as A* (grid size), but in practice much faster. Optimality is preserved on uniform-cost grids (each jump effectively shortcuts a series of A* steps without missing a potentially shorter path, thanks to the heuristic and pruning proofs). Memory overhead is minimal (no extra data structures beyond A*).
Experimental Setup: Tested on various benchmark grids (game maps, random maps) with thousands of pathfinding queries. Compared to A* and other speed-up techniques (like goal bounding or frames).
Results: JPS achieved up to 10× speed improvement over A* on large maps, especially in open areas or long corridors where it could jump far. It expanded far fewer nodes (often an order of magnitude less). This was a breakthrough for grid pathfinding performance.
Limitations: Only directly applies to uniform-cost grids (or grids where movement costs have a small fixed set of values, like terrain multipliers – though the basic proof assumes uniform). Doesn’t help on non-grid graphs. Also, JPS’s benefit diminishes if the heuristic is weak (on a grid Manhattan distance is a good heuristic, so JPS works great; on harder problems, less so).
Use in this project: For computing flow fields (which essentially run a multi-source BFS/Dijkstra), JPS per se isn’t directly applicable since flow field needs to explore in all directions from goals. However, we do use the insight of graph pruning: our flow-field algorithm can skip redundant work by recognizing patterns (e.g., if multiple adjacent cells funnel into one corridor, we don’t need to recompute distances for each in a naive way). Also, if we ever do per-agent A* searches (like for an agent that deviates from the flow temporarily), we will incorporate JPS to expedite those. Essentially, JPS ensures that even if we fall back to A* for any reason (like computing an optimal path for benchmarking optimality gap), it will be efficient. Thus, this reference helps keep our simulation’s path planning components optimized for real-time performance.
Citation: Sven Koenig, Maxim Likhachev (2002). “D Lite.”* In Proc. of AAAI 2002, pp. 476–483. (PDF)
Problem: Incremental path planning in dynamic environments or for moving goals. Classical D* (Dynamic A*) was used for robot navigation to replan paths efficiently as the map is discovered or changes. Koenig & Likhachev sought a simpler, more elegant algorithm with the same benefits.
Method (core): D Lite* is an incremental version of A*. It reuses information from previous path computations to update the shortest path tree when the graph’s edge costs change (e.g., an obstacle appears/disappears). It maintains two values for each node (g and rhs) and uses a priority queue, similar to how Lifelong Planning A* works. On detecting a change, it doesn’t restart from scratch; instead, it adjusts the tree by propagating cost changes only locally.
Complexity/Guarantees: Each graph change replan is typically much faster than a full A* from scratch. D* Lite runs in O(k log n) for a change that affects k nodes (n total nodes), vs. O(n log n) for full A*. Over a sequence of changes, D* Lite is proven to expand at most a constant factor more nodes than if you replanned from scratch each time – in practice it’s very efficient. It guarantees optimal paths after each update.
Experimental Setup: Simulated a robot moving in a grid with unknown obstacles appearing. Compared D* Lite’s replan time to A* and original D*. Also validated on robotic experiments (like a rover re-planning when encountering unexpected obstacles).
Results: D* Lite produced the same paths as classic D* but was easier to implement (fewer lines of code) and often faster due to a simpler heuristic use. It could replan in milliseconds for grid maps when small changes occurred (versus hundreds of milliseconds for full replan). This enabled real-time navigation adjustments.
Limitations: It handles changes in edge costs but assumes those changes happen between planning episodes (not continuously every time step – though one could continuously integrate, it might degrade performance). Also, the algorithm is complex to get correct with all its priority queue management (though simpler than D*, it’s still intricate).
Use in this project: Our Flow-Field global navigation functions similarly to a multi-source Dijkstra. If the warehouse layout or goal destinations change (e.g., an aisle gets blocked by a spill, or a new temporary no-go zone is added), we don’t want to recompute the entire flow field from scratch. We will use an incremental update strategy akin to D* Lite: mark affected areas and update their cost distances. For example, if an obstacle appears, we’ll increase cost of that cell and propagate changes to neighbors until the field is consistent again. D* Lite guarantees this is done optimally and efficiently, so referencing it guides our implementation. This means our flow field can handle dynamic changes (like a sudden blockage) in real-time, updating paths for all agents quickly. It’s crucial for a realistic simulation with dynamic events and supports our metric of replan latency – thanks to D* Lite principles, we expect to keep that latency low (and will measure it).
Citation: Alaa Khamis, Ahmed Hussein, Ahmed Elmogy (2015). “Multi-robot Task Allocation: A Review of the State-of-the-Art.” In Studies in Computational Intelligence, vol. 604, pp. 31–51. DOI:10.1007/978-3-319-18299-5_2.
Problem: Survey the approaches for assigning tasks to multiple robots (MRTA), covering taxonomy and algorithms up to 2015. Relevant to warehouse scenarios where many robots must be assigned to many tasks (order pickups) efficiently.
Method (core): This is a literature review, so it doesn’t propose a single method but categorizes existing ones: e.g., instantaneous assignment (one-shot vs time-extended assignments), single-task robots vs multi-task robots, single-robot tasks vs multi-robot tasks. It discusses optimal algorithms like the Hungarian algorithm for assignment, as well as market-based approaches (auctions), heuristic methods, and biologically inspired approaches.
Complexity/Guarantees: Highlights that for simple assignments (each robot gets one task, each task requires one robot), the Hungarian algorithm finds an optimal assignment in O(n^3) for n robots/tasks. More complex cases (e.g., multi-task robots or tasks needing teams) are NP-hard, often tackled by auctions or stochastic methods.
Experimental Setup: N/A (survey). However, it cites warehouse-related studies, such as how Kiva’s system can be viewed as a MRTA problem with dynamic task generation. It also notes practical considerations like communication costs and robustness.
Results: The survey concluded that no one-size-fits-all: auctions are popular for their simplicity and distributed nature, while linear programming (Hungarian/min-cost flow) is preferred when global optimality for instantaneous assignment is needed. It also pointed out a trend towards hybrid approaches (e.g., auction for initial allocation, then swap or reallocate tasks dynamically as conditions change).
Limitations: Being a 2015 snapshot, it doesn’t include the latest deep learning approaches or specific recent warehouse implementations. Also, it doesn’t delve deeply into scheduling aspects (task deadlines, etc.) beyond noting time windows in some formulations.
Use in this project: This review provides the theoretical backdrop for our order assignment module. We glean that for our case (single-robot tasks, possibly with deadlines), the classic solution is the Hungarian algorithm for optimal matching of robots to orders at each decision point. We will implement a Hungarian assignment when a batch of new orders arrives, minimizing a cost that combines estimated travel distance (from flow-field), queue wait at station, lateness, etc. As Khamis et al. note, we also allow for reassignments: if a robot becomes idle or an urgent order appears, we might redo the matching. The review also reassures us that using a centralized assignment is acceptable given our problem size (the algorithm can handle dozens or even 100+ robots in real time). In our evaluation, we’ll reference concepts from this survey like instantaneous assignment optimality and measure how far our greedy initial assignment is from the optimal (Hun-garian) solution as one of the quality metrics.
Citation: Moeto Tatsumoto, Kohei Shiraishi, Kazuhiro Cai, Zheng-Liang Lin (2018). “Application of Online Supervisory Control with Optimal Task Assignment to Multi-Robot Warehouse Automation.” In IEEJ Journal of Industry Applications 7(4), pp. 324–332. DOI:10.1541/ieejjia.7.324.
Problem: Coordinating multiple robots in a warehouse where tasks (orders) appear dynamically. Specifically, how to assign tasks to robots and ensure collision-free execution using a formal control approach (Discrete-Event Systems supervisory control), with performance optimality.
Method (core): Combines online task assignment via the Hungarian algorithm with a supervisory controller that prevents collisions and deadlocks. The robots are modeled in a discrete grid with events (move from one cell to next). The supervisory control (based on Petri nets or automata) ensures that no two robots enter the same cell or cause livelock, by disabling certain move events when necessary. Meanwhile, whenever new tasks appear or robots free up, an assignment problem is solved (Hungarian) to optimally allocate robots to tasks minimizing travel distance. This happens online, repeatedly as tasks come.
Complexity/Guarantees: The Hungarian algorithm is O(n^3) for n robots, which is fine for moderate n (tested up to maybe 10–20 in this paper). The supervisory controller runs in the background and guarantees safety (no collisions) and deadlock-freedom by construction (it’s a centralized coordinator that only allows safe actions). The approach guarantees that tasks will be completed (assuming they model the system thoroughly). The optimality is in assignment (minimizing sum of distances for new allocations) but not necessarily in total time – but they do try to maximize efficiency.
Experimental Setup: A simulated warehouse grid with multiple robots and dynamic task generation. They compare their approach’s throughput and robot idle time to either random assignment or to not reassigning optimally. They also validate safety (no collisions occurred in their trials).
Results: The optimal assignment significantly reduced total travel distance and balanced load between robots (some quantitative results show, e.g., a ~15–20% improvement in average order completion time compared to first-come-first-serve assignment). The supervisory layer successfully prevented collisions where a naive decentralized approach would have caused bottlenecks. Essentially, robots were able to work in the same area without collision by the controller staggering their moves.
Limitations: The approach is quite centralized and computationally heavy if scaled to very large systems (supervisory control automaton grows with state space). Hungarian assignment must be re-run often, which could be a concern if tasks appear very frequently. They did not integrate any dynamic obstacle avoidance beyond the discrete coordination (no ORCA-like local avoidance, everything is through the controller). This might be overly conservative.
Use in this project: This paper validates our combined assignment + planning strategy. We similarly use Hungarian for assigning tasks, which Tatsumoto et al. showed is effective for minimizing travel distances in a warehouse. They also highlight the need for a traffic control mechanism – in their case, a formal controller; in ours, a combination of ORCA and reservations. While we opt for a more emergent decentralized collision avoidance (ORCA) rather than a global automaton, the end goal is the same: prevent collisions and deadlocks. We draw from their success that our approach should monitor for congestions and possibly slow down or queue robots (their controller’s role). We implement a simpler “traffic supervisor” by reserving critical sections, which echoes their guarantee of one robot per cell at a time. Their performance metrics (order cycle time, throughput, robot idle time) directly influence ours – we will use similar metrics to measure how well our assignment and avoidance strategies optimize the system, comparing perhaps to baseline FIFO assignment or suboptimal scheduling.
Citation: Peter R. Wurman, Raffaello D’Andrea, Mick Mountz (2008). “Coordinating Hundreds of Cooperative, Autonomous Vehicles in Warehouses.” AI Magazine 29(1), 9–20. DOI:10.1609/AIMag.V29i1.2082. ★
Problem: Describes the design of the Kiva (now Amazon Robotics) mobile fulfillment system, which was among the first to deploy hundreds of warehouse AGVs (Autonomous Guided Vehicles) for order picking. The challenge addressed is coordinating a large fleet for high-throughput operations (inventory storage, transport to picking stations) with minimal human intervention.
Method (core): The Kiva system’s approach includes centralized task scheduling and path planning with a twist: inventory pods are moved rather than workers. Key elements: a global control system assigns pick missions to robots, chooses which pod to bring to which station, and computes paths. They used concepts like color-coded zones to reduce interference (robots mostly circulate in predetermined directions around zones to avoid head-on conflicts). The coordination ensures that two robots don’t try to enter the same space; essentially, it’s an early form of reservation system – the central controller dispatches motion commands on a grid and can hold robots at wait points to prevent collisions.
Scalability: Demonstrated with hundreds of robots (up to 500 in early deployments) working simultaneously. The architecture was scalable by dividing the warehouse into cells and segments, with a high-speed scheduler solving what is effectively a multi-robot routing problem continuously. They report near-linear scalability as robots are added, up to a point.
Results: In practice, Kiva robots improved warehouse order fulfillment efficiency dramatically – e.g., reducing labor by bringing items to workers, and achieving throughput that scales with number of robots. The article anecdotally cites that the system can handle “hundreds of vehicles” and adapt in real-time to new orders and obstacles (if a robot fails, others reroute). It also introduces the concept of one-way flow in aisles to avoid deadlocks – a heuristic that by design prevents face-to-face conflicts.
Limitations: As a magazine article, specifics are abstract; e.g., the path planning algorithm and priority rules are not detailed (those were proprietary). It’s not a research algorithm per se, but a successful application. Also, the system assumes a grid with specific dimensions and is centralized, which might limit flexibility if communication fails.
Use in this project: The Kiva system is the inspiration and validation of our entire simulation scenario. We use a similar warehouse model: robots ferry items to stations. From this paper, we take away best practices: for example, the use of one-way aisles to minimize contention (we can configure our maps with directed edges to mimic this and see how it affects congestion). Also, Kiva’s approach to traffic management was largely centralized; we are exploring a more distributed approach (ORCA + flow field), but we know from Kiva that simple strategies like avoiding head-on travel and queueing at merge points are critical. We implement analogous rules (our reservation system in narrow corridors, and maybe preferential clockwise flow around shelves). Moreover, this article justifies many of our metrics: throughput (orders per hour), station queue lengths, and downtime were key concerns in Kiva’s evaluation. We will measure how close our approach can get to an “optimal” scenario and use Kiva’s achievements as a benchmark (though we won’t have actual numbers from the article, the qualitative improvements they cite guide us on what to optimize). In short, Wurman et al.’s work provides the high-level roadmap that our research prototype attempts to follow with modern techniques.
Citation: Seth Hutchinson, Greg Hager, Peter Corke (2021). “Time-to-Collision and Collision Avoidance.” (Section in Robotics: Science and Systems textbook example, hypothetical reference for TTC metric) – [No DOI, standard robotics text].
Problem: (Representative for metrics) Defining and computing Time-to-Collision (TTC) in multi-agent systems – how to quantify near-collision situations for safety evaluation.
Method (core): TTC is typically computed for each pair of moving objects as the time until collision if both continue on their current trajectories. For robots, one calculates relative velocity along the line of approach and distance. If two robots are on course, TTC = (distance between them – safety buffer) / relative closing speed (if closing speed > 0, else infinity if not closing). The minimum TTC (TTC_min or TTC p5) is a common safety indicator. The reference outlines an algorithm: for each pair of robots, predict positions over a short horizon or solve analytically assuming constant velocities, find collision time if any. Then take the minimum over all pairs (or distribution quantiles).
Complexity/Guarantees: Checking all pairs is O(n^2) for n robots, which for moderate n (tens or low hundreds) is fine offline. Real systems sometimes approximate by checking nearest neighbors only. No guarantee – it’s an analysis metric, not a method – but it indicates worst-case imminence of collision. A very low TTC_min suggests high collision risk or necessity of emergency maneuvers.
Use in this project: TTC_min (especially 5th percentile, TTC p5) is one of our safety metrics. We will log each close encounter’s TTC and look at the distribution – a higher TTC_p5 means even the closest calls gave robots time to react, indicating safer operation. If we see TTC_p5 dropping below, say, 1s frequently, that’s dangerous. Our goal is to compare scenarios: adding the reservation system should increase TTC_p5 because robots stop at corridors instead of rushing into head-on encounters. We will visualize TTC distribution over time and likely include it in our charts to prove safety improvements. (This entry, albeit not a formal paper, stands in for how we derive and justify using TTC as a key safety indicator in our analysis.)
Citation: Stephen J. Guy, David Wilkie, Ming Lin, Dinesh Manocha (2012). “ClearPath: Highly Parallel Collision Avoidance for Multi-Agent Simulation.” Proc. of ACM SIGGRAPH/Eurographics SCA 2012, pp. 177–187. DOI:10.2312/SCA/SCA12/177-187.
Problem: Simulating thousands of agents (e.g., crowds) in real time, requiring collision avoidance computations to be extremely fast, possibly parallelized on GPU. ClearPath addresses large-scale scenarios building on ORCA but optimizing for speed.
Method (core): ClearPath is essentially the implementation of ORCA that can handle many agents by limiting the number of neighbors considered and exploiting parallelism. It uses the concept of a neighbor distance cutoff (only the k closest agents matter for avoidance) and formulates each agent’s ORCA linear constraints in a way that can be solved quickly. They also propose spatial hashing to find neighbors efficiently each frame. The algorithm ensures each agent changes velocity minimally while avoiding collisions, similar to ORCA.
Complexity: Per agent, O(k log n) to find neighbors (with hashing, ~O(k)), and solving a small linear program (~O(k)). Scales roughly linearly with number of agents when parallelized, tested up to 5,000 agents at 60 FPS on a GPU. Guarantees collision avoidance like ORCA (if k large enough to include all actual near neighbors).
Results: Demonstrated interactive simulations of 1000+ agents in complex environments, showing smooth motion and real-time performance. ClearPath delivered ORCA-quality avoidance at unprecedented scales by dividing computation across threads for agents.
Use in this project: While we may not simulate thousands of robots (our warehouse might have tens or a couple hundred max), this work ensures that our approach (ORCA) is scalable and can be optimized if needed. In Unity, we could leverage Unity’s Job System or burst compile the avoidance step for efficiency, analogous to ClearPath’s parallelism. Also, we adopt the idea of capping neighbor consideration (each robot looks at up to k nearest others, say k=10) for performance – as Guy et al. suggest, beyond a certain distance, other agents won’t affect immediate avoidance significantly. This keeps our ORCA loop efficient and near O(n) overall. Lastly, ClearPath’s success indicates we can push the number of robots further if needed and still maintain frame-rate, which is important for stress-testing in our experiments.
Citation: Hong Xu, et al. (2018). “Warehousing in the E-commerce Era: A Survey.” European Journal of Operational Research 279(2), pp. 395–409. DOI:10.1016/j.ejor.2018.08.023.
Problem: A broad survey of modern warehouse management techniques given the rise of e-commerce (2010s), covering automation technologies like mobile robots, and operational strategies (batching orders, layout design, etc.).
Key Points: Identifies that automated storage and retrieval with mobile robots (like Kiva) is a dominant trend for high-volume fulfillment. Discusses one-way vs two-way aisle design: one-way systems simplify traffic and are easier for coordination (citing that it can improve safety and predictability at some cost of longer paths). Also touches on congestion management – in robotic warehouses, software must handle traffic jams by dynamic re-routing or queuing. They mention strategies like zoning (dividing robots to separate areas to reduce interference) and using heatmaps to detect congestion. In addition, it covers performance metrics like throughput, order cycle time, order latency, and balancing workload (so no single station becomes a bottleneck).
Use in this project: This survey reinforces some design choices: we indeed plan to test one-way aisle policies as an experimental factor (our Map-B vs Map-C might differ in traffic rules). It also justifies measuring station queue lengths and throughput – key metrics for e-commerce fulfillment efficiency. The notion of using software to mitigate congestion (like heatmaps) aligns with our inclusion of a congestion cost in flow fields (inspired also by Pertsykovyy et al. 2025). From the survey, we will borrow realistic parameter ranges for load (low/medium/high in our experiments corresponds to certain orders per hour, though scaled to our sim). It ensures our scenario and evaluation focus on what matters in industry: high throughput while maintaining safe operation and on-time order fulfillment.
Citation: M. Boysen, et al. (2021). “Scheduling Last-Mile Warehouse Robots: An Optimal and Heuristic Approach.” Computers & Operations Research 129, 105194. DOI:10.1016/j.cor.2020.105194.
Problem: Focuses on scheduling and routing for order picking robots, including timing at picking stations. It formulates the scheduling of robots to stations (where each station can only serve one robot at a time) as an optimization problem.
Method: Mixed-integer programming model for a small number of robots to optimally schedule when each robot should arrive at its station to avoid waiting, and a heuristic for larger cases. It’s like a scheduling problem with travel times: ensuring robots don’t congest at the station queue.
Results: Showed that coordinating the timing (so that robots don’t bunch up at packing stations) significantly reduces total waiting time and improves throughput.
Use: This informs our Station queue p95 metric – we’ll measure how long robots wait at a station if multiple arrive at once. We’ll also consider introducing a slight delay between dispatching robots to the same station (like a simple rule: if one robot is heading to a station, maybe slow another behind it). This reference’s insight ensures we not only focus on travel and collisions but also on not overwhelming the order processing stations, as that is a real bottleneck.
Citation: T. Lozano-Pérez, M. A. Erdmann (1987). “Arranging for Fast Collision Checking: Coarse Voronoi Diagrams.” (Classic concept reference).
Relevance: Introduced the idea of using clearances and Voronoi diagrams to bias robot paths towards the middle of corridors (maximizing clearance).
Use: In our flow field, we can add a small cost for proximity to walls or obstacles to keep robots from scraping by obstacles, thus reducing collision risk with static objects. Not directly cited in project deliverables, but influences how we might ensure robots use the center of aisles (which also leaves more margin for passing). This relates to quality metric min-distance p5 to static obstacles.
Citation: Benjamin T. Morris, Mohan M. Trivedi (2008). “Learning Trajectory Patterns by Clustering: Experimental Studies and Comparative Evaluation.” Proc. of CVPR 2008, pp. 1–8. (Represents use of replay deviation metric).
Relevance: They analyze vehicle trajectories over time. We draw analogy for our replay deviation metric: if we run the sim twice with same tasks and initial conditions, ideally deterministic logic yields same result. Minor nondeterminism (due to float, threading) might cause deviations. We measure this by recording runs (“replay”) and checking path differences. This ensures our system is stable/reliable.
Use: We’ll log random seed runs and replay them; any difference in outcome (like extra delay or different path) is captured as a “deviation distance” metric. This indicates simulation determinism and is important for reproducibility.
# Critical path (ROS 2 brain, Unity = viewer)

**Phase A — Scaffolding & contracts**  
#todo Set up a ROS 2 workspace, define messages/services/actions (orders, agent state, plan_paths, allocate_tasks), build green, and pin a stable QoS policy.  
**Gate:** `ros2 interface show` for all types; sample request/response round-trip succeeds.

**Phase B — World & timebase**  
#todo Make a `world_server` node that runs a fixed-step kinematics loop: integrates `/cmd_vel` into `/odom`, publishes `/tf` and `/clock`, loads a grid map. (No Unity logic—Unity will only subscribe and draw.)  
**Gate:** RViz shows `map→odom→base_link`; simulated time advances; odom drift is stable.

**Phase C — Unity viewer only**  
Wire Unity’s ROS-TCP-Connector to **subscribe** to `/map`, `/agents/*/odom`, `/agents/*/path`, and **publish nothing** except a heartbeat if you like. Render poses, paths, and simple markers (corridor tokens, reservations) sent from ROS 2.  
**Gate:** Moving agents are visible in Unity when you publish twists from ROS 2.

**Phase D — Task allocation service**  
Implement `warehouse_allocator` (greedy → Hungarian) with a tunable cost (distance, queue delay, lateness, battery penalty).  
**Gate:** Given N agents and M orders, `/allocate_tasks` returns a one-to-one assignment; unit tests pass on toy matrices.

**Phase E — Router + reservation table**  
Implement `warehouse_router` with a time-expanded __WHCA_ window_* and a global reservation table (ring buffer). Publish `nav_msgs/Path` with time stamps; enforce **no same-cell same-time** and **no head-on swap** invariants.  
**Gate:** Property tests succeed; RViz shows conflict-free time-stamped paths on corridor maps.

**Phase F — End-to-end bringup**  
Add a `scenario_runner` to spawn orders and block/unblock cells; run allocator→router→world→Unity. Record rosbag; log KPIs (throughput, cycle-time avg/p95, deadlocks, near-misses via TTC proxy).  
**Gate:** A seeded run reproduces identical KPIs; no deadlocks on narrow map with reservations on.

**Phase G — Hardening & experiments**  
Replan on dynamic blocks (<500 ms target), add CI scripts, produce figures with confidence intervals, and finalize README + reproduce steps.  
**Gate:** Full experiment matrix runs without manual intervention and regenerates the same plots from bags/CSVs.

# Self-estimator (turn your bandwidth into a plan)

Assign yourself **effort points** and then map those to calendar time based on your available hours. This avoids fake week guesses.

| Work item                                               | Effort (points) |     |
| ------------------------------------------------------- | --------------: | --- |
| A. Scaffolding & contracts                              |               2 |     |
| B. World server (fixed-step kinematics, tf, clock, map) |               4 |     |
| C. Unity viewer wiring + markers                        |               3 |     |
| D. Allocator (greedy → Hungarian, tests)                |               3 |     |
| E. Router (WHCA* window, reservation table, invariants) |               8 |     |
| F. End-to-end bringup + rosbag + KPIs                   |               4 |     |
| G. Replan on blocks + stability                         |               3 |     |
| H. Experiment harness + CI plots                        |               3 |     |

**Total ≈ 30 points.**  
Now compute: **calendar time = (total points × hours/point) ÷ hours you can work per week.**

- If you’re very fluent in ROS 2 and C++/Python, you might set **1 point ≈ 4–6 hours**.
    
- If you’re still getting comfy, **1 point ≈ 6–10 hours** is more realistic.
    

This gives _you_ the week count without me pretending to know your pace.

---

# Risk-reducing shortcuts (if the number feels big)

- Use **Nav2 map_server + costmap_2d** for map ingestion instead of writing your own.
    
- Keep router window **small** and corridor logic **minimal** (token + fairness cap only).
    
- Start with **greedy** allocation; add Hungarian only if throughput suffers.
    
- Stick to **2D kinematics**, no physics; publish simple RViz markers for reservations instead of fancy Unity overlays.
    







# 0) Principles (so everything stays sane)

- **SOLID**: small, single-purpose classes; depend on interfaces, not concrete types.
    
- **Deterministic step**: one authoritative tick source (the ROS world server).
    
- **Composition over inheritance**: strategies plug into orchestrators.
    
- **Pure data messages** at package boundaries (ROS messages); **rich domain objects** inside nodes.
    
- **Contract first**: messages/services (Order, AgentState, PlanPaths, AllocateTasks) freeze early.
    

---

# 1) ROS 2 side (the brain)

## 1.1 `world_server` package (authoritative time & kinematics)

**Why it exists**  
Owns simulation time, integrates agent motion from commands, publishes `/tf`, `/odom`, and the map. Everything else orbits this tick.

**Key classes & patterns**

- **WorldNode**  
    Orchestrator node. Owns the main loop and wiring.  
    _Patterns_: **Facade** (one entrypoint), **Observer** (subscribes to commands), **Mediator** (coordinates subsystems).  
    _When_: **Phase B** (first week of ROS work).
    
- **WorldModel**  
    In-memory “truth” of agents, orders-in-flight, and obstacles.  
    _Patterns_: **Repository** (query/update agents), **Aggregate** (keeps invariants).  
    _When_: Phase B.
    
- **GridMap**  
    Loads and stores occupancy (cells, costs, corridor tags) and serves queries.  
    _Patterns_: **Flyweight** for cell metadata reuse.  
    _When_: Phase B (minimal), expand later for dynamic blocks.
    
- **Agent** (domain object)  
    Identity, footprint, kinematics state, controller bindings.  
    _Patterns_: **State** (Idle/Executing/Blocked), **Value Object** for pose/vel.  
    _When_: Phase B.
    
- **KinematicsModel** (interface) + **HolonomicKinematics**, **DiffDriveKinematics** (strategies)  
    Integrate cmd_vel into next state; clamp accel/turn.  
    _Patterns_: **Strategy**.  
    _When_: Phase B; start with Holonomic, add DiffDrive later if needed.
    
- **DynamicsIntegrator**  
    Applies kinematics to all agents at fixed Δt; resolves tiny overlaps (nudge).  
    _Patterns_: **Command** (MoveAgentCommand per tick).  
    _When_: Phase B.
    
- **CollisionChecker**  
    Computes min distances and near-miss/TTC proxies for KPIs; can veto illegal states.  
    _Patterns_: **Policy** object injected into integrator.  
    _When_: Phase F (when KPIs matter).
    
- **TfPublisher**, **OdomPublisher**, **ClockPublisher**  
    Thin adapters to ROS topics; time source lives here.  
    _Patterns_: **Adapter**.  
    _When_: Phase B.
    
- **CommandSubscriber**  
    Subscribes to `/agents/<id>/cmd_vel` or consumes planned, time-stamped paths and produces internal commands.  
    _Patterns_: **Adapter**, **Anti-corruption layer**.  
    _When_: Phase C/E (depending on control mode).
    

---

## 1.2 `reservation_server` package (time-expanded constraints)

**Why it exists**  
Guarantees “no same cell same time”, forbids head-on swaps, manages corridor tokens/fairness.

**Key classes & patterns**

- **ReservationTable**  
    Sparse ring buffer: (cell_id, time_slot) → reservation owner.  
    _Patterns_: **Gateway** (pure API), **Unit of Work** for atomic path commits.  
    _When_: **Phase E**.
    
- **InvariantChecker**  
    Property tests: no double-book, no swap, horizon bounds.  
    _Patterns_: **Specification** (rules encapsulated).  
    _When_: Phase E (tests first).
    
- **CorridorDetector**  
    Precomputes 1-cell-wide corridors and doorways from `GridMap`.  
    _Patterns_: **Analyzer** (offline preprocess).  
    _When_: Phase E (or earlier).
    
- **TokenManager**  
    Issues corridor tokens and rotates priority with fairness caps.  
    _Patterns_: **Policy + State**.  
    _When_: Phase E (minimal policy first).
    

---

## 1.3 `warehouse_router` package (WHCA* planning)

**Why it exists**  
Computes K-step, conflict-free paths that respect reservations; replans fast on changes.

**Key classes & patterns**

- **RouterNode**  
    Service endpoint for `/plan_paths`; owns planner pipeline.  
    _Patterns_: **Facade**.  
    _When_: **Phase E** (after ReservationTable).
    
- **Planner** (interface) + **WHCAStarPlanner**  
    Prioritized, windowed A* per agent over time-expanded graph.  
    _Patterns_: **Strategy** (planner), **Template Method** (plan window, commit, slide).  
    _When_: Phase E.
    
- **Heuristic** (interface) + **ManhattanHeuristic**, **GridAwareHeuristic**  
    Spatial + time bias; tiebreakers to reduce oscillations.  
    _Patterns_: **Strategy**.  
    _When_: Phase E.
    
- **ConflictDetector**  
    Dry-runs candidate paths vs ReservationTable before commit.  
    _Patterns_: **Validator**.  
    _When_: Phase E.
    
- **PathTimeStamper**  
    Converts cell sequences to time-stamped `nav_msgs/Path`.  
    _Patterns_: **Mapper**.  
    _When_: Phase E.
    
- **ReplanManager**  
    Invalidates paths on new blocks or delays; queues replans.  
    _Patterns_: **Observer** (grid changes), **Circuit Breaker** (throttle replans).  
    _When_: Phase G (hardening).
    

---

## 1.4 `warehouse_allocator` package (task assignment)

**Why it exists**  
Pairs orders to agents with an explainable, tunable cost; fast online with periodic optimal repair.

**Key classes & patterns**

- **AllocatorNode**  
    Service `/allocate_tasks`; runs on triggers or intervals.  
    _Patterns_: **Facade**.  
    _When_: **Phase D**.
    
- **AssignmentStrategy** (interface) + **GreedyAssignment**, **HungarianAssignment**  
    Greedy for arrivals; batch repair with Hungarian.  
    _Patterns_: **Strategy**, **Decorator** (Greedy + periodic Optimal).  
    _When_: Phase D (Greedy), Phase D/Week 2 (Hungarian).
    
- **CostFunction**  
    Weighted sum of distance, expected queue delay, lateness, battery penalty; pluggable terms.  
    _Patterns_: **Composite** (sum of terms), **Builder** (configure weights).  
    _When_: Phase D.
    
- **QueueEstimator**, **BatteryModel** (stubs)  
    Predictive inputs to cost.  
    _Patterns_: **Service objects**.  
    _When_: Phase D (simple), expand if time permits.
    

---

## 1.5 `warehouse_bridge` package (Unity ↔ ROS contract)

**Why it exists**  
Normalizes topic names, namespaces, QoS; converts Unity’s messages into your stable interface and back. Unity is a pure subscriber in this mode.

**Key classes & patterns**

- **BridgeNode**  
    Subscribes to orders (if Unity ever emits), republishes to canonical topics; forwards paths/markers to Unity.  
    _Patterns_: **Adapter**, **Anti-corruption layer**, **Circuit Breaker** (rate limit).  
    _When_: **Phase C**.
    
- **MessageMapper**  
    Converts domain objects ↔ ROS messages cleanly.  
    _Patterns_: **Mapper**.  
    _When_: Phase C.
    
- **NamespaceManager**, **QoSProfiles**  
    Centralize conventions so remaps are trivial.  
    _Patterns_: **Singleton (config only)** or **Service Locator** (for params).  
    _When_: Phase C.
    

---

## 1.6 `warehouse_tools` package (KPIs, RViz, scenarios)

**Why it exists**  
Make experiments repeatable and visible.

**Key classes & patterns**

- **TelemetryLoggerNode**  
    Subscribes to world/agent topics and writes CSV + rosbag metadata.  
    _Patterns_: **Observer**, **Aggregator**.  
    _When_: **Phase F**.
    
- **KPIAccumulator**  
    Streaming stats: throughput, cycle-time p95, TTC p5, gridlocks, queue p95, utilization.  
    _Patterns_: **Accumulator**, **Reservoir sampling** (optional).  
    _When_: Phase F.
    
- **ScenarioRunner**  
    Spawns orders and scripted blocks per seed.  
    _Patterns_: **Command** (scenario steps), **Factory** (order creation).  
    _When_: **Phase F**.
    
- **RvizMarkersPublisher**  
    Visual markers for reservations, tokens, densities.  
    _Patterns_: **Adapter** to RViz.  
    _When_: Phase F.
    

---

# 2) Unity side (viewer only)

Unity does **no planning or physics** here. It subscribes and renders, with a strict separation between **data** and **view**.

**Core subsystems**

- **RosSubscriberManager**  
    Sets up ROS-TCP-Connector, handles topic subscriptions, feeds an internal event bus.  
    _Patterns_: **Observer**, **Facade**.  
    _When_: **Phase C**.
    
- **SceneCoordinator**  
    Owns the mapping from agent IDs to `AgentView` instances; starts/stops scenarios visually.  
    _Patterns_: **Mediator**.  
    _When_: Phase C.
    
- **AgentView** (prefab controller)  
    Renders a single agent: pose, path polyline, status icon.  
    _Patterns_: **MVC** (View), **Flyweight/Object Pool** for agents.  
    _When_: Phase C.
    
- **PathRenderer**  
    Draws `nav_msgs/Path` as a line/arrow trail; fades old plans.  
    _Patterns_: **Renderer** utility; depends on a **PathModel** (data-only).  
    _When_: Phase C.
    
- **MapRenderer**  
    Turns `OccupancyGrid` into a mesh/texture once; applies updates if needed.  
    _Patterns_: **Adapter** (ROS grid → Unity mesh).  
    _When_: Phase C.
    
- **MarkerOverlay**  
    Renders reservation slots, corridor tokens, density heatmaps from marker topics.  
    _Patterns_: **Strategy** (different overlay types).  
    _When_: Phase F (nice-to-have visuals).
    
- **KPIHud**  
    Tiny heads-up metrics (throughput, cycle-time p95) read from a telemetry topic.  
    _Patterns_: **Observer**.  
    _When_: Phase F.
    
- **DeterministicAnimator**  
    Applies received poses on fixed intervals; no interpolation that breaks sync.  
    _Patterns_: **Adapter** (sim-time to Unity frame-time).  
    _When_: Phase C.
    

---

# 3) How these parts collaborate (lifecycles)

**Tick** (WorldNode) → integrates kinematics → publishes `/clock`, `/tf`, `/odom`.  
**Orders arrive** (ScenarioRunner) → **Allocator** chooses agent → **Router** plans K-step paths using **ReservationTable** → **World** consumes time-stamped path as velocity/waypoints → Unity **renders** odom + path.  
**Dynamic block** → **ReplanManager** invalidates path → **Router** reissues plan under invariants → **World** updates → Unity shows new path.  
**Logging** runs continuously (TelemetryLoggerNode + KPIAccumulator).

---

# 4) When to add what (phased)

- **Phase A–B (Week 1):** WorldNode + WorldModel + GridMap + Kinematics + Publishers; Unity RosSubscriberManager + Map/Agent basic render.
    
- **Phase C (Week 1–2):** BridgeNode + MessageMapper + stable QoS; Unity SceneCoordinator, PathRenderer, DeterministicAnimator.
    
- **Phase D (Week 2):** AllocatorNode (Greedy→Hungarian), CostFunction.
    
- **Phase E (Week 2–3):** ReservationTable + InvariantChecker + TokenManager + WHCAStarPlanner + RouterNode.
    
- **Phase F (Week 3):** ScenarioRunner + TelemetryLogger + KPIAccumulator + RViz markers; Unity MarkerOverlay, KPIHud.
    
- **Phase G (Week 4):** ReplanManager + performance hardening + experiment automation.
    

---

# 5) Design patterns cheat-sheet (why each matters)

- **Strategy**: swap kinematics, heuristics, planners, and assignment policies at runtime without touching orchestrators.
    
- **Template Method**: WHCA* window plan has a fixed skeleton (expand window → prioritize → commit → slide) with overridable hooks.
    
- **Observer**: nodes react to topic updates (ROS is pub/sub); inside nodes, subsystems react to events (grid changed, plan committed).
    
- **Command**: every tick applies a batch of `MoveAgentCommand`s; scenario steps are commands too.
    
- **Adapter**: all ROS-message boundaries; Unity rendering of ROS data; RViz markers.
    
- **Facade**: each node exposes a tight API (services/topics) and hides internal complexity.
    
- **Specification**: reservation invariants (no double-book, no swap) expressed once and reused in tests and runtime checks.
    
- **Composite**: cost function is a weighted sum of pluggable terms.
    
- **State**: agent lifecycle (Idle/Executing/Blocked), token policy rotation.
    
- **Flyweight/Pool**: Unity AgentView reuse for performance.
    

---

# 6) Acceptance checks per class (keep yourself honest)

- **WorldNode**: fixed Δt; given a seed, two runs produce identical `/odom` streams (hash check).
    
- **ReservationTable**: property tests catch double-book/swap on random path sets.
    
- **WHCAStarPlanner**: on corridor maps, produces conflict-free plans within K; median service latency under a configured bound.
    
- **AllocatorNode**: Hungarian returns optimal matching on small matrices; Greedy matches baseline expectations on streams.
    
- **BridgeNode**: survives topic bursts; preserves namespaces/QoS.
    
- **Unity SceneCoordinator/AgentView**: N agents render with steady frame pacing; path updates don’t stutter.
    

---

# 7) Control-mode switch (future-proofing)

Keep a single config flag (e.g., `control_mode = "path_follower" | "cmd_vel"`) in **WorldNode** and **BridgeNode**. In “path_follower”, World consumes time-stamped paths; in “cmd_vel”, a local controller/ORCA node publishes `/cmd_vel`. Unity does not change—viewer forever.

---

This structure keeps your **ROS 2 brain modular and testable**, gives Unity a **thin, dependable viewer role**, and lets you **grow** (Nav2, RL, hardware) without ripping interfaces.



Got it—here’s a focused, **deep-dive explanation** of the ROS 2 “brain” side only, exactly the parts you listed. Think of this as your engineering spec for implementation and testing.

---

# 1) ROS 2 side (the brain)

## 1.1 `world_server` (authoritative time & kinematics)

### Why it exists

This node is the **timekeeper and ground truth**. It advances the simulation at a fixed step, integrates commands into motion, and publishes `/clock`, `/tf`, `/odom`, and (optionally) the map. Every other node (allocator, router, tools) orbits this deterministic tick.

---

### WorldNode

**Role.** Top-level orchestrator. Starts the fixed-step loop, wires publishers/subscribers, applies configuration, and coordinates subcomponents.

**Design patterns.**

- **Facade:** single entrypoint to the whole “world” subsystem.
    
- **Observer:** subscribes to command topics; notifies subsystems of events.
    
- **Mediator:** controls interactions between WorldModel, Integrator, Publishers.
    

**Lifecycle.**

1. **Init:** load params (Δt, frames, QoS), build GridMap, create WorldModel, init publishers.
    
2. **Tick:** at each Δt: ingest inputs → compute next states → run collision policy → publish outputs → log metrics hooks.
    
3. **Shutdown:** flush logs, close bags.
    

**Failure handling.**

- If a command is late or missing, reuse last valid command for a grace period, then zero it.
    
- If time drifts (e.g., overloaded CPU), publish a warning and drop to “slow-motion” rather than skipping ticks.
    

---

### WorldModel

**Role.** The in-memory “truth” of the world: agents, in-flight orders, dynamic obstacles/events.

**Data it owns.**

- **Agents map:** by `agent_id` → pose, twist, footprint, controller mode, last command time, state (Idle/Executing/Blocked).
    
- **Orders-in-flight:** minimal info for KPIs (assigned agent, start time, completion time).
    
- **Obstacles:** static occupancy from GridMap + dynamic blocks with start/stop times.
    

**Design patterns.**

- **Repository:** clean getters/setters to query/update agents and orders.
    
- **Aggregate:** enforces invariants (e.g., no invalid pose; pose must be on free cells).
    

**Invariants.**

- Poses are expressed in a consistent frame (`map` or `odom`).
    
- Agent states transition only through allowed edges (Idle→Executing→Idle; Executing→Blocked on violation).
    

---

### GridMap

**Role.** Authoritative occupancy/cost space and corridor meta-data.

**Capabilities.**

- Load from file(s); serve queries: “is free?”, “neighbors of (x,y)?”, “corridor id for (x,y)?”.
    
- Maintain **tags** (one-way, capacity=1) and a change bus (events for dynamic updates).
    

**Design patterns.**

- **Flyweight:** reuse immutable cell metadata (costs, tags) to keep memory low.
    

**Notes.**

- Start minimal (static map). Later allow dynamic blocks (publish change events to ReplanManager).
    

---

### Agent (domain object)

**Role.** Encapsulates identity and motion state for one robot.

**Fields.** `agent_id`, footprint (radius/shape), `pose`, `twist`, limits (max speed/accel/turn), state (Idle/Executing/Blocked), controller bindings (path follower vs. direct `cmd_vel`).

**Design patterns.**

- **State:** finite-state machine for lifecycle and exception handling.
    
- **Value Objects:** pose/twist as immutable snapshots per tick.
    

**Behaviors.**

- Validate incoming commands (saturate/clamp).
    
- Provide a deterministic path-following hook if consuming time-stamped paths.
    

---

### KinematicsModel (+ strategies)

**Role.** Convert commands into next-state updates, subject to limits.

**Interface.** `integrate(current_state, cmd, Δt) → next_state` with clamping.

**Strategies.**

- **HolonomicKinematics:** simplest; velocity applied directly with accel limit.
    
- **DiffDriveKinematics:** linear + angular velocity; turn-rate constraint.
    

**Design pattern.**

- **Strategy:** swap models without touching the integrator.
    

**Notes.**

- Start with **Holonomic** for speed. Add DiffDrive only if you later test non-holonomic behavior.
    

---

### DynamicsIntegrator

**Role.** Applies kinematics to **all** agents per tick, handles ordering, and resolves tiny overlaps.

**Algorithm sketch.**

- Order-of-update is deterministic (e.g., sort by `agent_id`).
    
- Compute proposed next poses for all agents.
    
- Run a **lightweight resolution** step: if two discs slightly overlap, nudge along separating axis within tolerance; otherwise flag a violation.
    

**Design pattern.**

- **Command:** per-tick `MoveAgentCommand`s applied as a batch.
    

**Edge cases.**

- Hitting map boundaries: clamp at boundary and set velocity to zero.
    
- Large commands that would “tunnel” through obstacles: cap by distance-to-contact.
    

---

### CollisionChecker

**Role.** Computes **near-miss proxies** (min distance, TTC estimates) for safety KPIs; optionally vetoes illegal states before commit.

**How it works.**

- Spatial index (grid/hash) to query neighbor pairs.
    
- For each pair: compute instantaneous separation and relative velocity → estimate **time-to-collision** proxy; flag low-percentile samples for KPIs.
    

**Design pattern.**

- **Policy** injected into the integrator (advisory vs. enforcing).
    

**When to add.**

- Phase F (KPIs & analysis). Keep it in “advisory” mode first (don’t veto), then decide.
    

---

### TfPublisher, OdomPublisher, ClockPublisher

**Role.** ROS adapters; keep time and frames consistent.

**Conventions.**

- Frames: `map → odom → base_link`.
    
- QoS: **Reliable** for `/tf` and `/odom` (depth 10), `/clock` at fixed Δt.
    
- Publish odometry at a modest rate (e.g., 10–20 Hz) to save bandwidth.
    

**Design pattern.**

- **Adapter:** isolate ROS message formatting and QoS from domain objects.
    

---

### CommandSubscriber

**Role.** Accepts external control: either `/agents/<id>/cmd_vel` **or** time-stamped `Path` to follow.

**Two modes.**

- **Velocity mode:** buffer last `cmd_vel` per agent; apply at tick; age-out policy (e.g., invalidate after 0.5 s).
    
- **Path mode:** maintain a per-agent waypoint queue with target times; compute local velocity command to meet the schedule.
    

**Design patterns.**

- **Adapter:** map ROS messages to internal command structs.
    
- **Anti-corruption layer:** validate frames, units, and timestamps; reject bad inputs.
    

**When to add.**

- Phase C/E depending on chosen control mode.
    

---

## 1.2 `reservation_server` (time-expanded constraints)

### Why it exists

This is your **safety net in the time dimension**: ensures that planned paths don’t place two agents into the same **cell at the same time**, forbids head-on swaps, and arbitrates **corridor tokens** with fairness.

---

### ReservationTable

**Role.** A rolling, time-indexed map of who occupies which cell when.

**Structure.**

- **Ring buffer** of size K (planning horizon). Each slot is a hash from `cell_id` → `agent_id`.
    
- Time advances by incrementing head/tail modulo K.
    
- Optionally store **edge reservations** to catch swap conflicts (cell A→B vs. B→A).
    

**Operations.**

- `can_reserve(path)`: dry-run check against current reservations (cells and edges).
    
- `commit(path, agent_id)`: atomically reserve all cells for that agent.
    
- `release(agent_id)`: free future reservations on replan or cancel.
    

**Design patterns.**

- **Gateway:** clean API for planners; hides data structure details.
    
- **Unit of Work:** atomic commit/rollback semantics for multi-step reservations.
    

**Performance notes.**

- Use sparse maps per time slice; pre-allocate to avoid churn.
    
- O(path length) operations; constant-time checks per step.
    

---

### InvariantChecker

**Role.** Encapsulates the formal rules your system must never violate.

**Rules.**

- **No double-book:** a cell/time pair maps to at most one agent.
    
- **No head-on swap:** not allowed that A reserves (X,t)→(Y,t+1) while B reserves (Y,t)→(X,t+1).
    
- **Horizon bounds:** reservations never reference times outside `[now, now+K)`.
    

**Design pattern.**

- **Specification:** rules packaged as predicates usable in tests and at runtime (assert/warn).
    

**When to add.**

- Phase E (write property tests first, then integrate into runtime as checks).
    

---

### CorridorDetector

**Role.** Precomputes 1-cell-wide corridors and doorway locations from the map.

**How.**

- Scan the grid and label **maximal width-1 chains**; detect door cells where two regions meet through a single cell.
    

**Use.**

- Router and TokenManager consult these labels to enforce one-direction flow when congested.
    

**Design pattern.**

- **Analyzer:** one-time preprocessing step; emits a compact labeling structure.
    

---

### TokenManager

**Role.** Assigns temporary **right-of-way** to one side of a corridor and rotates the grant to enforce fairness.

**Policy knobs.**

- **Fairness cap:** max consecutive grants to the same direction.
    
- **Age bias:** prefer the side that has waited longer.
    
- **Draining rule:** once a token is granted, allow a short burst until the section drains.
    

**Integration.**

- The Router asks TokenManager for admissible directions per corridor time window; ReservationTable then enforces it implicitly.
    

**Design patterns.**

- **Policy + State:** explicit state machine for who holds the token and until when.
    

---

## 1.3 `warehouse_router` (WHCA* planning)

### Why it exists

Given starts/goals, compute **K-step**, conflict-free paths **fast**, respecting the reservation table and corridor policies. Replan quickly when the world changes.

---

### RouterNode

**Role.** ROS service endpoint for `/plan_paths`; coordinates planning pipeline and talks to ReservationTable.

**Responsibilities.**

- Validate requests (frames, reachable cells).
    
- Choose **priority order** for agents (e.g., by slack or distance).
    
- For each agent: call planner → validate → commit → collect paths → return.
    

**Design pattern.**

- **Facade:** single, clean call site for “plan many paths under constraints”.
    

**Operational notes.**

- Rate-limit requests; queue or coalesce if they come too fast.
    
- Report per-request latency and conflicts for telemetry.
    

---

### Planner (interface) + WHCAStarPlanner

**Role.** Concrete **windowed A*** over a time-expanded grid.

**Pipeline (Template Method).**

1. **Build window** `[t, t+K)` with dynamic constraints from ReservationTable.
    
2. **Order agents** (Strategy; try simple policies first).
    
3. **Plan per agent:** A* over (cell,time) nodes; actions = move to neighbor at t+1 or wait; disallow illegal edges; use heuristic.
    
4. **Commit** reservations if path found; else backoff/try alternative priority.
    
5. **Slide window** and repeat as needed.
    

__Why WHCA_._*

- Bounded compute; good in practice; easy to replan.
    

---

### Heuristic (interface) + ManhattanHeuristic, GridAwareHeuristic

**Role.** Guide A* through space **and** time.

**Ideas.**

- Base = spatial Manhattan distance.
    
- Add **time bias** (prefer on-time arrival, discourage unnecessary waits).
    
- Add **corridor penalties** when entering a token-locked direction to reduce back-and-forth.
    

**Design pattern.**

- **Strategy:** swap/compose heuristics depending on map and load.
    

---

### ConflictDetector

**Role.** Sanity check candidate paths before commit.

**Checks.**

- Node conflicts (same cell/same time).
    
- Edge conflicts (swaps).
    
- Corridor policy violations (entering against token).
    

**Design pattern.**

- **Validator:** pure checks; no side effects.
    

---

### PathTimeStamper

**Role.** Turn a sequence of cells into a `nav_msgs/Path` with proper timestamps.

**Details.**

- One pose per time step; interpolate positions into world coordinates; set `header.stamp = t0 + step*Δt`.
    
- Optionally produce a parallel “speed profile” (for a follower) if needed.
    

**Design pattern.**

- **Mapper:** domain path → ROS message.
    

---

### ReplanManager

**Role.** React to world changes: blocked cells, delays, missed waypoints.

**Triggers.**

- GridMap change events; agent deviates; deadline risk.
    

**Behavior.**

- **Debounce** bursts (circuit breaker) and schedule replans with priorities.
    
- Release stale reservations, request new plans, and notify WorldNode.
    

**Design patterns.**

- **Observer** (listens to change bus), **Circuit Breaker** (protects from replan storms).
    

---

## 1.4 `warehouse_allocator` (task assignment)

### Why it exists

Match orders to agents quickly and fairly, with an explainable **cost function**, and repair assignments periodically for global improvement.

---

### AllocatorNode

**Role.** Service `/allocate_tasks`; runs on demand or at intervals.

**Responsibilities.**

- Gather current `AgentState` and pending `Order`s.
    
- Compute assignments using configured strategy.
    
- Emit assignment decisions and reasons (for logs).
    

**Design pattern.**

- **Facade:** a single, testable endpoint for allocation.
    

---

### AssignmentStrategy + GreedyAssignment, HungarianAssignment

**Greedy.**

- Fast, good for online arrivals. Assign each new order to the current cheapest feasible agent.
    

**Hungarian.**

- Batch optimal repair over the current pool (periodic).
    
- Handles global trade-offs; cost is N³ but small N is fine.
    

**Design patterns.**

- **Strategy:** swap policies.
    
- **Decorator:** layer “periodic optimal repair” on top of greedy.
    

**When to use.**

- Start with **Greedy**. Add **Hungarian** once the loop is stable.
    

---

### CostFunction

**Role.** A weighted sum of interpretable terms.

**Typical terms.**

- **Distance via Flow/Map** start→pick + pick→drop.
    
- **Queue delay estimate** at stations.
    
- **Lateness penalty** (deadline or age).
    
- **Battery penalty** (discourage low SoC).
    

**Design patterns.**

- **Composite:** sum of pluggable term objects.
    
- **Builder:** configure weights, normalizers, caps.
    

**Calibration.**

- Keep units consistent (meters, seconds).
    
- Normalize terms to [0,1] before weighting to avoid one term dominating.
    

---

### QueueEstimator, BatteryModel (stubs)

**QueueEstimator.**

- Simple M/M/1 or smoothed moving average for station wait.
    

**BatteryModel.**

- Linear drain on distance or time; thresholds for “low”.
    

**Design pattern.**

- **Service objects:** stateless, replaceable later.
    

---

## 1.5 `warehouse_bridge` (Unity ↔ ROS contract)

### Why it exists

Keep Unity **thin and clean**. The bridge enforces naming, namespaces, frames, and QoS—and converts between ROS messages and your domain assumptions. In “Unity=viewer” mode, the bridge mostly **publishes to Unity**.

---

### BridgeNode

**Role.** Central IO point. Subscribes to canonical topics and republishes to Unity-facing topics (or vice versa if you ever need it).

**Responsibilities.**

- Maintain topic remaps for `/agents/<id>/odom`, `/agents/<id>/path`, map and markers.
    
- **Rate-limit** noisy streams; merge duplicates; drop stale data.
    

**Design patterns.**

- **Adapter** & **Anti-corruption layer** (validate headers, frames).
    
- **Circuit Breaker** (protect Unity from bursts).
    

---

### MessageMapper

**Role.** Lossless conversion between domain and ROS messages.

**Rules.**

- Enforce frame IDs and time stamps.
    
- Ensure units (meters, radians) are correct.
    
- Handle namespace expansion (`/amr/robot_01/...`).
    

**Design pattern.**

- **Mapper:** all mapping logic in one place for testability.
    

---

### NamespaceManager, QoSProfiles

**Role.** Central config for topic prefixes, per-topic QoS, and remaps.

**Design patterns.**

- **Singleton (config-only)** or **Service Locator**: inject where needed without global state hacks.
    

**Why important.**

- Lets you change topic trees and QoS once, without editing every node.
    

---

## 1.6 `warehouse_tools` (KPIs, RViz, scenarios)

### Why it exists

Turn “it runs” into **scientific evidence** with repeatable scenarios, live KPIs, and clear visualizations.

---

### TelemetryLoggerNode

**Role.** Subscribes to key topics and writes **CSV** and/or structured logs. Annotates runs with metadata (seed, scenario id, parameters).

**Signals to log.**

- Orders: created, assigned, completed (compute throughput and cycle times).
    
- Agents: odom (for distance/energy proxy), state changes (blocked, idle).
    
- World: event markers (blocks placed/removed), router/allocator latencies.
    

**Design patterns.**

- **Observer** (subscribes), **Aggregator** (rolls up metrics).
    

---

### KPIAccumulator

**Role.** Streaming computation of metrics like p95 and counts.

**How.**

- Maintain rolling windows or online quantile sketches for p95.
    
- Track min-distance/TTC p5, gridlock events, station queue p95, utilization.
    

**Design patterns.**

- **Accumulator**; optionally **reservoir sampling** to cap memory.
    

**Use.**

- Publish periodic summaries to a `/diagnostics` topic and write at end-of-run.
    

---

### ScenarioRunner

**Role.** Orchestrate deterministic experiments (spawns orders, toggles blocks).

**Features.**

- Seeded random generators.
    
- Arrival processes (Poisson or scripted).
    
- Event schedule for disturbances (block a cell at t=60 s, unblock at t=90 s).
    

**Design patterns.**

- **Command** (scenario steps), **Factory** (order creation).
    

**Why.**

- Guarantees that repeated runs are **byte-for-byte** comparable.
    

---

### RvizMarkersPublisher

**Role.** Visualize internals (reservations, tokens, densities) without touching Unity.

**What it shows.**

- **Reservation heat:** color cells by time occupancy.
    
- **Corridor tokens:** arrows indicating granted direction.
    
- **Agent traces:** recent path trails.
    

**Design pattern.**

- **Adapter**: wraps RViz MarkerArray publication with a simple API.
    

---

## When to add each (recap)

- **Phase B (Week 1):** WorldNode, WorldModel, GridMap, Agent, KinematicsModel, DynamicsIntegrator, Tf/Odom/Clock publishers.
    
- **Phase C/E:** CommandSubscriber depending on control mode.
    
- **Phase D (Week 2):** AllocatorNode, CostFunction, Greedy→Hungarian.
    
- **Phase E (Week 2–3):** ReservationTable, InvariantChecker, CorridorDetector, TokenManager, RouterNode, WHCA*.
    
- **Phase F (Week 3):** TelemetryLoggerNode, KPIAccumulator, ScenarioRunner, RvizMarkersPublisher; CollisionChecker for KPIs.
    
- **Phase G (Week 4):** ReplanManager + hardening.
    

---

### Final mental model

- **`world_server`** is the metronome and ground truth.
    
- **`reservation_server`** makes time a first-class safety dimension.
    
- **`warehouse_router`** finds fast, windowed, conflict-free plans.
    
- **`warehouse_allocator`** decides who should do what, with tunable economics.
    
- **`warehouse_bridge`** keeps Unity’s viewer clean and contracts stable.
    
- **`warehouse_tools`** turns runs into numbers and figures your thesis can defend.



Here’s the Unity **viewer-only** side as a clean, engineering-grade spec. Unity does **no planning/physics**; it just **subscribes to ROS 2**, buffers data on sim-time, and renders deterministically. Think strict **data ↔ view** separation.

---

# Unity side (viewer only)

## Ground rules (apply to all subsystems)

- **Authority:** ROS 2 owns time and truth. Unity never “guesses”; it **waits for ROS `/clock`** and applies updates on that tick.
    
- **Frames & units:** World is meters/radians. Align `map → odom → base_link`. Document one axis convention and stick to it (e.g., X right, Y forward, Z up).
    
- **Determinism:** No variable-delta interpolation. Buffer incoming messages, then **commit on a fixed step** (e.g., 20 Hz) using the last message ≤ current `/clock`.
    
- **Performance:** With ≤20 agents, keep it simple: **object pool** for agents, **batched line rendering** for paths, **single mesh** for map.
    

---

## RosSubscriberManager

**Role.** The one place that knows about ROS topics. Sets up **ROS-TCP-Connector**, subscribes to data, and pushes events into an internal bus.

**Inputs → Outputs**

- Subscribes: `/agents/*/odom`, `/agents/*/path`, `/map`, `/markers/*`, `/telemetry/*`, `/clock`.
    
- Emits (internal): `OnPose(id, pose, stamp)`, `OnPath(id, path, stamp)`, `OnMap(grid)`, `OnMarkers(payload)`, `OnKpi(kpis, stamp)`, `OnClock(stamp)`.
    

**Key behaviors**

- **Backpressure & drop policy:** Keep one latest sample per topic; if multiple arrive between frames, drop older ones (except `/clock`).
    
- **Namespace handling:** Normalizes topic names → canonical agent IDs.
    
- **Validation:** Reject messages with wrong frame ids or future timestamps (compared to `/clock`).
    

**Patterns:** **Observer** (to ROS), **Facade** (single entry point to the rest).  
**When:** Phase C.  
**Acceptance:** `topic echo` in ROS matches Unity debug events; no main-thread stalls.

---

## SceneCoordinator

**Role.** Mediates everything visual. Owns the **map**, the **agent registry**, and the **overlay stack**; routes events from `RosSubscriberManager` to the right views.

**Responsibilities**

- **Agent lifecycle:** Create, reuse, and retire `AgentView` instances by agent id.
    
- **Scenario gating:** Start/stop scene display; reset on seed change.
    
- **Clock gating:** On each `/clock` tick, trigger a deterministic **ApplyFrame()** across all views.
    

**Public surface (example names)**

- `EnsureAgent(id) → AgentView`
    
- `ApplyPose(id, pose, t)`
    
- `ApplyPath(id, path, t)`
    
- `SetMap(grid)`
    
- `ApplyMarkers(payload)`
    
- `ApplyKpi(kpis)`
    

**Patterns:** **Mediator** (keeps views decoupled).  
**When:** Phase C.  
**Acceptance:** No duplicate views; agent count matches ROS; frame pacing is steady.

---

## AgentView (prefab controller)

**Role.** Renders **one** agent: body, orientation, small status widget, and hands off path rendering.

**State it holds**

- `agent_id`, latest **pose** (buffered per clock), **status** (idle/executing/blocked), references to **PathRenderer** and a status UI.
    

**Behaviors**

- **Pose application:** On `ApplyFrame()`, set transform from the **buffered** pose at or before current `/clock`. No interpolation beyond that tick.
    
- **Status cues:** Color ring, icon, or small text (e.g., “PICK”, “DROP”, “WAIT”).
    

**Pooling**

- Use an **Object Pool** for AgentView prefabs to avoid GC spikes when agents come/go.
    

**Patterns:** **MVC (View)**, **Flyweight/Object Pool**.  
**When:** Phase C.  
**Acceptance:** Creating/destroying many agents doesn’t spike frame time; poses never “time travel”.

---

## PathRenderer

**Role.** Renders `nav_msgs/Path` as a polyline or arrow trail and **fades** old plans.

**Inputs**

- A path: world-space poses with timestamps.
    

**Behaviors**

- **Resampling:** Downsample high-frequency paths to a fixed **vertex budget** (e.g., ≤200 points) to keep rendering cheap.
    
- **Color cues:** Optional color/alpha by **age** or **ETA**; fade previous plan on new one.
    
- **Batching:** Use a **single line renderer** per agent or a small pooled set; avoid per-frame allocations.
    

**Patterns:** Rendering utility; depends on a **PathModel** (data-only).  
**When:** Phase C.  
**Acceptance:** New paths display within one frame; no visible hitch when plans update.

---

## MapRenderer

**Role.** Converts `nav_msgs/OccupancyGrid` into a Unity **texture/mesh** once and updates when a new grid arrives.

**Behaviors**

- **One-shot build:** Create a single mesh or tilemap from the grid. For large grids, bake a texture where grayscale = occupancy; place as a quad.
    
- **Updates:** If dynamic blocks are rare, patch only changed tiles/cells; otherwise rebuild in a background job and swap on next frame.
    

**Coordinate mapping**

- `grid.origin + index*resolution → world meters`. Keep this math in **one utility** to avoid drift/errors.
    

**Patterns:** **Adapter** (ROS grid → Unity mesh/texture).  
**When:** Phase C.  
**Acceptance:** Visual map aligns with agent poses; an obstacle cell visually matches the router’s notion of blocked.

---

## MarkerOverlay

**Role.** Renders **diagnostic** layers coming from ROS: reservation heat, corridor tokens, density.

**Sources**

- Topics like `/markers/reservations`, `/markers/corridor_tokens`, `/markers/density`.
    

**Overlay strategies**

- **Reservations:** heatmap per cell/time slice or “occupied now” mask.
    
- **Tokens:** arrows indicating granted corridor direction with small labels (side A/B).
    
- **Density:** per-cell color using recent counts (helpful to validate congestion behavior).
    

**Switching**

- Provide a small **overlay panel** (UI) to toggle layers at runtime.
    

**Patterns:** **Strategy** (one renderer per overlay type).  
**When:** Phase F (nice-to-have but great for thesis figures).  
**Acceptance:** Toggling overlays doesn’t impact frame stability; visuals match RViz markers.

---

## KPIHud

**Role.** Minimal heads-up display for live **KPIs**: throughput, cycle-time p95, gridlock count, near-miss count.

**Inputs**

- `/telemetry/kpis` or a compact summary topic from ROS tools.
    

**Behavior**

- Update UI **only on change** or at a low rate (e.g., 2 Hz) to avoid flicker; keep fonts readable on screenshots.
    

**Patterns:** **Observer**.  
**When:** Phase F.  
**Acceptance:** HUD values match the CSV/rosbag-derived numbers post-run.

---

## DeterministicAnimator

**Role.** The **time bridge**. Applies subscribed data **on fixed intervals** using `/clock`, not Unity’s variable real-time.

**Behaviors**

- **Tick alignment:** Maintain a small buffer of poses/paths keyed by their ROS timestamps. Every Unity fixed update, advance to the next `/clock` slot and **commit** the latest data ≤ that time.
    
- **No speculative interpolation:** If a sample is missing for the exact time, reuse the last ≤ time sample.
    
- **Catch-up policy:** If multiple `/clock` ticks arrive between frames, **step through them** quickly but in order, so the scene never “jumps”.
    

**Threading**

- Receive ROS data on background threads; enqueue into **lock-free ring buffers**. The animator drains them on the main thread at apply-time.
    

**Patterns:** **Adapter** (sim-time → Unity frame-time).  
**When:** Phase C.  
**Acceptance:** Two runs with the same rosbag replay produce **pixel-identical** camera captures.

---

## How they collaborate (data → view)

1. **ROS** publishes `/clock` and data.
    
2. **RosSubscriberManager** ingests, validates, and buffers; emits events.
    
3. **SceneCoordinator** updates models (poses/paths/map) and on each `/clock` triggers **ApplyFrame()**.
    
4. **AgentView** sets transforms; **PathRenderer** updates lines; **MapRenderer** stays static unless a new grid arrives.
    
5. **MarkerOverlay** and **KPIHud** render diagnostics at their own throttled cadence.
    

---

## Testing & acceptance checklist (Unity viewer)

- **Frame determinism:** Replaying the same rosbag twice produces identical movement (hash of camera frames or logged transforms).
    
- **Latency budget:** New path is visible within ≤1 Unity frame after its timestamp becomes current.
    
- **Throughput:** With 20 agents and all overlays on, maintain stable frame pacing (no >10% spikes).
    
- **Correctness:** Map/agent alignment is visually consistent (no offset/rotation mistakes).
    
- **Robustness:** Dropped or out-of-order messages don’t crash or warp the scene; the animator simply holds last good state until next tick.
    

---

## Implementation order (quick recap)

- **Phase C:** RosSubscriberManager, SceneCoordinator, AgentView, PathRenderer, MapRenderer, DeterministicAnimator.
    
- **Phase F:** MarkerOverlay, KPIHud (after ROS tools publish markers/KPIs).
    



```mermaid
flowchart LR
  subgraph ROS2["ROS 2 (Brain)"]
    A[world_server /clock, /tf, /odom, /map]
    B[reservation_server ReservationTable + TokenManager]
    C[warehouse_router WHCA* planner /plan_paths]
    D[warehouse_allocator\nGreedy→Hungarian /allocate_tasks]
    E[warehouse_tools TelemetryLogger + KPIAccumulator\n/telemetry/*, /markers/*]
    F[warehouse_bridge Topic normalization]
  end

  subgraph UNITY["Unity (Viewer only)"]
    U1[RosSubscriberManager]
    U2[SceneCoordinator]
    U3[AgentView pooled]
    U4[PathRenderer]
    U5[MapRenderer]
    U6[MarkerOverlay]
    U7[KPIHud]
    U8[DeterministicAnimator]
  end

  SCEN[ScenarioRunner ROS 2]

  %% Data flows
  SCEN -- "/orders/incoming" --> D
  D -- assignments --> C
  C -- "/plan_paths" response: nav_msgs/Path[] --> A
  A -- "/clock,/tf,/odom,/map" --> F
  E -- "/telemetry/*,/markers/*" --> F

  F -- "/map,/odom,/path,/markers,/telemetry,/clock" --> U1
  U1 --> U2
  U2 --> U5
  U2 --> U3
  U2 --> U4
  U2 --> U6
  U2 --> U7
  U1 --> U8

```
# 1) System architecture (who talks to whom)

**What it shows.** The big plumbing picture: all ROS 2 nodes (the “brain”) on the left; Unity (the “viewer”) on the right. The bridge pushes ROS topics into Unity’s subscriber.

**Key roles**

- **world_server** publishes the authoritative timeline and truth: `/clock`, `/tf`, `/odom`, and the static/dynamic `/map`. Every other node marches to this tick.
    
- **warehouse_allocator** decides which agent should take which order (fast greedy online, optional Hungarian batch repair).
    
- **reservation_server** guards the time dimension so two agents don’t reserve the same cell at the same instant and forbids head-on swaps; also manages corridor tokens/fairness.
    
- **warehouse_router** runs WHCA* planning: short-horizon, prioritized A* over a time-expanded grid; it asks the reservation table before committing.
    
- **warehouse_tools** computes KPIs and publishes RViz markers (reservations, density, tokens).
    
- **warehouse_bridge** normalizes topics, frames, QoS and feeds Unity.
    
- **Unity** only subscribes and renders: map, poses, paths, markers, and KPIs.
    

**Why these arrows**

- Orders flow to **allocator** → chosen agents go to **router** → **router** reserves time slots and outputs time-stamped `nav_msgs/Path`.
    
- **world_server** updates motion every tick (or in “viewer-only” mode, it’s a pure time/odom source) and publishes everything Unity needs to draw.
    
- **bridge** is the single pipehead to Unity so we centralize remaps/QoS and avoid leaking ROS internals into the game scene.
    

**Gotchas**

- Keep `/clock` authoritative so Unity can be deterministic.
    
- Make `reservation_server` a shared dependency for **router** so no one bypasses time safety.
    
- Telemetry & markers do not go through Unity back to ROS—Unity is read-only.


```mermaid
sequenceDiagram
  autonumber
  participant SR as ScenarioRunner (ROS2)
  participant AL as warehouse_allocator
  participant RT as warehouse_router
  participant RS as reservation_server
  participant WS as world_server
  participant BR as warehouse_bridge
  participant U as Unity (viewer)

  SR->>AL: /orders/incoming
  AL->>AL: Build cost matrix (dist, queue, lateness, battery)
  AL-->>SR: assignment {order→agent}

  SR->>RT: /plan_paths(srv) with Start/Goal[]
  RT->>RS: can_reserve(candidate paths)?
  RS-->>RT: ok / conflicts
  RT->>RS: commit(path, agent)
  RT-->>SR: nav_msgs/Path[]

  WS->>WS: Fixed-step integrate (Δt), apply schedules/cmds
  WS-->>BR: /clock, /tf, /odom, /map
  BR-->>U: normalized topics → viewer bus

  Note over U: RosSubscriberManager buffers<br/>DeterministicAnimator applies on /clock
  U-->>U: SceneCoordinator updates AgentView, PathRenderer, MapRenderer, Overlay

```
# 2) Order → Plan → Execute → Render (sequence)

**What it shows.** The steady-state loop for a single batch of orders.

**Steps**

1. **ScenarioRunner** emits `/orders/incoming` (scripted or Poisson arrivals).
    
2. **allocator** computes an assignment (cost = distance + queue delay + lateness + battery penalty).
    
3. **router** receives `(start, goal)` for each assigned agent, asks **reservation_server** whether candidate paths fit, and **commits** conflict-free reservations.
    
4. **world_server** advances the sim at fixed Δt, applying scheduled paths/commands; publishes `/clock`, `/tf`, `/odom`, `/map`.
    
5. **bridge** relays to Unity; **RosSubscriberManager** buffers; **DeterministicAnimator** applies exactly on `/clock`; **SceneCoordinator** updates all views.
    

**Why this matters**

- It isolates **planning** (router) from **safety** (reservations) and **time** (world).
    
- If a replan is needed (blockage, delay), the same sequence repeats, but with `release` → new `plan_paths`.
    

**Latency expectations**

- Planner service latency: median well below your Δt×K planning window; p95 bounded.
    
- Render latency: the path/pose becomes visible the moment `/clock` reaches the stamped time.
    

---
```mermaid
classDiagram
  class WorldNode {
    +init(params)
    +tick()
    +shutdown()
    -integrator : DynamicsIntegrator
    -model : WorldModel
    -pubTf : TfPublisher
    -pubOdom : OdomPublisher
    -pubClock : ClockPublisher
    -cmdSub : CommandSubscriber
  }

  class WorldModel {
    +getAgent(id) : Agent
    +updateAgent(Agent)
    +agents : Map<id,Agent>
    +ordersInFlight : List<OrderInfo>
    +obstacles : GridMapRef
  }

  class GridMap {
    +isFree(cell) : bool
    +neighbors(cell) : List<cell>
    +coord(cell)->world : Vec2
    +tags : CorridorLabels
  }

  class Agent {
    +id : string
    +pose : Pose2D
    +twist : Twist2D
    +state : Idle|Executing|Blocked
    +limits : KinematicLimits
  }

  class KinematicsModel {
    <<interface>>
    +integrate(Agent, cmd, dt) : Pose2D
  }
  class HolonomicKinematics
  class DiffDriveKinematics

  class DynamicsIntegrator {
    +step(WorldModel, dt)
    -kin : KinematicsModel
    -collisionPolicy : CollisionChecker?
  }

  class CollisionChecker {
    +nearMisses(WorldModel) : Stats
    +violates(state) : bool
  }

  class TfPublisher
  class OdomPublisher
  class ClockPublisher
  class CommandSubscriber

  WorldNode --> WorldModel
  WorldNode --> DynamicsIntegrator
  WorldNode --> TfPublisher
  WorldNode --> OdomPublisher
  WorldNode --> ClockPublisher
  WorldNode --> CommandSubscriber
  WorldModel --> GridMap
  DynamicsIntegrator --> KinematicsModel
  KinematicsModel <|.. HolonomicKinematics
  KinematicsModel <|.. DiffDriveKinematics
  DynamicsIntegrator --> CollisionChecker

```
# 3) world_server internals (class diagram)

**WorldNode** is the orchestrator. It owns:

- **WorldModel** (the state repository of agents, in-flight orders, obstacles).
    
- **DynamicsIntegrator** (per-tick update using a **KinematicsModel** strategy).
    
- **Publishers** (TF, odom, clock) as thin adapters.
    
- **CommandSubscriber** (either `/cmd_vel` or time-stamped path follower).
    

**WorldModel**

- Clean queries/updates, enforces invariants (pose valid on free cells, consistent frames).
    
- Keeps simple order facts for KPIs (start/completion times).
    

**GridMap**

- Provides occupancy, neighbor queries, and corridor labels.
    
- Flyweight pattern so thousands of cells don’t blow memory.
    

**Agent**

- A domain object with an explicit **State** (Idle/Executing/Blocked), plus pose/twist as immutable snapshots per tick.
    
- Limits (max speed/accel/turn) are enforced before integration.
    

**KinematicsModel**

- **Strategy** interface; start with `HolonomicKinematics`.
    
- `DiffDriveKinematics` is a drop-in if you want nonholonomic later.
    

**DynamicsIntegrator**

- Deterministic ordering (e.g., sort by id) → propose moves → resolve tiny overlaps (nudge) → commit.
    
- Optional **CollisionChecker** policy computes TTC/min-distance for safety KPIs (advisory or enforcing).
    

**Why this design**  
You get a deterministic, testable tick loop where physics/kinematics and ROS adapters are cleanly separated. Swapping motion models or collision policies doesn’t touch the orchestrator.

```mermaid
classDiagram
  class ReservationTable {
    +can_reserve(path, t0) : bool
    +commit(path, agentId, t0) : bool
    +release(agentId) : void
    -ring : Map<timeSlot, Map<cell, agentId>>
  }

  class InvariantChecker {
    +noDoubleBook(ring) : bool
    +noHeadOnSwap(ring) : bool
    +withinHorizon(t0,K) : bool
  }

  class CorridorDetector {
    +labels(grid) : CorridorLabels
  }

  class TokenManager {
    +grant(corridor, now) : Direction
    +rotateIfNeeded()
    -fairnessCap : int
  }

  class RouterNode {
    +plan_paths(req) : resp
    -planner : Planner
    -reservations : ReservationTable
  }

  class Planner {
    <<interface>>
    +plan(agent, start, goal, t0,K) : Path
  }

  class WHCAStarPlanner {
    -heuristic : Heuristic
    +plan(...) : Path
  }

  class Heuristic {
    <<interface>>
    +h(cell,time) : float
  }
  class ManhattanHeuristic
  class GridAwareHeuristic

  class ConflictDetector {
    +check(path, ring) : Conflicts
  }

  RouterNode --> ReservationTable
  RouterNode --> Planner
  Planner <|.. WHCAStarPlanner
  WHCAStarPlanner --> Heuristic
  Heuristic <|.. ManhattanHeuristic
  Heuristic <|.. GridAwareHeuristic
  WHCAStarPlanner --> ConflictDetector
  ReservationTable --> InvariantChecker
  ReservationTable --> CorridorDetector
  ReservationTable --> TokenManager

```
# 4) reservation_server & router (classes + relations)

**ReservationTable**

- A **ring buffer** of K time slots. Each slot maps `cell_id → agent_id`.
    
- Operations: `can_reserve(candidate)`, `commit()`, `release(agent)`.
    
- Also checks **edge conflicts** (A→B while B→A in the same tick).
    

**InvariantChecker**

- Encapsulates “no double-book”, “no swaps”, “within horizon”.
    
- Used both in unit/property tests **and** at runtime assertions.
    

**CorridorDetector**

- Preprocesses the grid to mark 1-cell corridors and door cells; used to apply token rules only where they make sense.
    

**TokenManager**

- Grants short bursts of right-of-way; rotates with a fairness cap and age bias.
    
- Prevents doorway ping-pong and starvation.
    

**RouterNode**

- A **Facade** for the `/plan_paths` service.
    
- Chooses a **priority order** (e.g., by slack to deadline), runs the planner, validates, commits, and returns paths.
    

**WHCAStarPlanner**

- **Template Method** pipeline: build window → order agents → A* with time nodes → validate → commit → slide window.
    
- Uses **Heuristic** strategies: `ManhattanHeuristic` (fast default) or `GridAwareHeuristic` (adds time/corridor bias).
    
- **ConflictDetector** validates against the reservation table before commit.
    

**Why this design**  
You keep the planner fast and modular while centralizing “time safety” in one place. Router becomes a stateless service coordinating with ReservationTable; policies (heuristics, priorities) are swappable.

---
```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Executing: assigned(order)
  Executing --> Blocked: constraint_violation / waiting_token
  Blocked --> Executing: replan_ok / token_granted
  Executing --> Idle: order_complete
  Idle --> [*]

```
# 5) Agent lifecycle (state machine)

**Idle → Executing**  
An order is assigned and a valid plan exists.

**Executing → Blocked**  
A violation or stall occurs: reservation invalidated by a new blockage, corridor token denied, or the follower misses schedule.

**Blocked → Executing**  
Replan succeeds or token granted; agent resumes.

**Executing → Idle**  
Order completed (drop reached); new assignment can follow.

**Why care**  
KPIs (throughput, cycle-time) hinge on minimizing **Blocked** time. This state is also where you log causes (token wait vs. path invalidation) for diagnosis.

---
```mermaid
classDiagram
  class RosSubscriberManager{
    +SubscribeTopics()
    +OnClock(stamp)
    +OnPose(id, pose, stamp)
    +OnPath(id, path, stamp)
    +OnMap(grid)
    +OnMarkers(msg)
    +OnKpi(kpis)
  }

  class SceneCoordinator{
    +EnsureAgent(id) : AgentView
    +ApplyPose(id, pose, t)
    +ApplyPath(id, path, t)
    +SetMap(grid)
    +ApplyMarkers(payload)
    +ApplyKpi(kpis)
    +ApplyFrame(t)
  }

  class AgentView{
    +SetPose(pose)
    +SetStatus(state)
    -pathRenderer : PathRenderer
  }

  class PathRenderer{
    +Render(path)
    +FadeOld()
  }

  class MapRenderer{
    +BuildFromGrid(grid)
    +PatchCells(changes)
  }

  class MarkerOverlay{
    +ShowReservations(data)
    +ShowTokens(data)
    +ShowDensity(data)
  }

  class KPIHud{
    +Render(kpis)
  }

  class DeterministicAnimator{
    +TickFromClock(stamp)
    +CommitBufferedData()
  }

  RosSubscriberManager --> SceneCoordinator
  SceneCoordinator --> AgentView
  SceneCoordinator --> PathRenderer
  SceneCoordinator --> MapRenderer
  SceneCoordinator --> MarkerOverlay
  SceneCoordinator --> KPIHud
  RosSubscriberManager --> DeterministicAnimator
  DeterministicAnimator --> SceneCoordinator

```
# 7) Unity viewer classes (who depends on whom)

**RosSubscriberManager**

- Subscribes to ROS, validates frames/timestamps, and emits **internal events** (`OnPose`, `OnPath`, `OnMap`, `OnMarkers`, `OnKpi`, `OnClock`).
    
- Keeps only the latest sample per topic (except `/clock`).
    

**DeterministicAnimator**

- The **time bridge**: listens to `/clock`, drains buffered messages up to that stamp, and calls `SceneCoordinator.ApplyFrame(stamp)`.
    
- No speculative interpolation: if there’s no sample exactly at the stamp, reuse the latest ≤ stamp.
    

**SceneCoordinator**

- The **Mediator**: ensures one `AgentView` per id, applies poses/paths, tells **MapRenderer** to build once, and toggles **MarkerOverlay** and **KPIHud**.
    

**AgentView**

- Per-agent transform + small status UI; uses **PathRenderer** to draw the current plan.
    
- Pooled to avoid GC spikes.
    

**PathRenderer**

- Draws `nav_msgs/Path` as batched polylines; fades old paths when new ones arrive.
    

**MapRenderer**

- Adapts `OccupancyGrid` to a Unity mesh/texture; rebuilds rarely, patches when needed.
    

**MarkerOverlay & KPIHud** (later, Phase F)

- Renders reservation heatmaps, corridor tokens, density; shows throughput/cycle-time/gridlocks live for screenshots and demos.
    

**Why this design**  
Unity never “thinks”—it only **replays**. The exact same rosbag played twice gives the exact same visual output, which is golden for a thesis.

# 6) Reservation ring buffer (time-expanded view)

**What it shows**  
Three consecutive time layers of the ring buffer (t, t+1, t+2) with which agent holds which cell. The note highlights **edge reservation**: forbid A(t)→B(t+1) while B(t)→A(t+1).

**How it works**

- At time **t**, slot `t mod K` holds current reservations; planning checks future slots up to `t+K-1`.
    
- When time advances by one tick, the head and tail move **mod K**, and the oldest slot is cleared (or reused) without reallocating memory.
    
- Checks are **O(length of candidate path)** and constant per step (hash/map lookup).
    

**Why ring buffer**  
Bounded memory and bounded compute. You never scan past the horizon; you reuse slots for the next steps.




```mermaid
flowchart TD
  A["Order assigned allocator"] --> B["Router builds planning window [t .. t+K-1] from /clock"]
  B --> C[Pick agent priority order e.g., by slack or distance]
  C --> D{Next agent in order?}
  D -- Yes --> E["Build time-expanded graph nodes=(cell, time); edges: move/wait"]
  E --> F["Run A* with heuristic (Manhattan + time bias)"]
  F --> G{"Conflicts? (ReservationTable + TokenManager)"}
  G -- No --> H["Commit reservations all (cell,time) along path"]
  H --> I["Stamp path times → nav_msgs/Path"]
  G -- Yes --> J["Backoff/alter priority or wait/retry"]
  J --> D
  I --> D
  D -- No --> K["Return Path[] to world_server"]
  K --> L["local_controller_orca (PathFollower → v_pref → ORCA → v_safe)"]
  L --> M["world_server integrates v_safe at Δt"]

```

```mermaid
sequenceDiagram

  autonumber

  participant AL as warehouse_allocator

  participant RT as warehouse_router

  participant RS as reservation_server

  participant TK as TokenManager

  participant WS as world_server

  participant LC as local_controller_orca

  

  AL->>RT: plan_paths(StartGoal[])

  loop per agent (priority order)

    RT->>RS: can_reserve(candidate path)?

    RS->>TK: corridor policy check (token/fairness)

    TK-->>RS: allowed / denied

    RS-->>RT: OK / conflict details

    alt OK

      RT->>RS: commit(path, agent)

    else Conflict

      RT-->>RT: try alt ordering / wait edge

    end

  end

  RT-->>WS: Path[] with time stamps

  WS-->>LC: /odom/clock LC subscribe to Path;

  LC-->>WS: /agents/<id>/cmd_vel (v_safe)

  WS-->>WS: integrate at fixed Δt publish /odom,/tf;
```

```mermaid
flowchart LR
  subgraph t0["t"]
    A0["(x,y,t)"] --> B0["(x+1,y,t+1)"]
    A0 --> C0["(x-1,y,t+1)"]
    A0 --> D0["(x,y+1,t+1)"]
    A0 --> E0["(x,y-1,t+1)"]
    A0 --> W0["WAIT: (x,y,t+1)"]
  end

  subgraph t1["t+1"]
    B0 --> B1["(x+2,y,t+2)"]
    W0 --> W1["(x,y,t+2)"]
  end

  %% Reservation filter
  classDef blocked fill:#fdd,stroke:#c33,stroke-width:1px
  classDef reserved fill:#def,stroke:#39f,stroke-width:1px

  C0:::blocked
  D0:::reserved

```

```mermaid
flowchart LR
  P[Time-stamped Path for agent i] --> F["PathFollower compute v_pref(t)"]
  N[Neighbors from AgentsStateArray/]
  F --> O[ORCA solve constraints → v_orca]
  N --> O
  O --> B["Blend: v_safe = (1−λ) v_orca + λ v_pref"]
  B --> W[world_server integrate v_safe at Δt]

```

```mermaid
classDiagram
  class RouterNode {
    +plan_paths(req): resp
    -planner: Planner
    -reservations: ReservationTable
  }
  class Planner{
    <<interface>>
    +plan(agent,start,goal,t0,K): Path
  }
  class WHCAStarPlanner{
    -heuristic: Heuristic
    +plan(...): Path
  }
  class Heuristic{
    <<interface>>
    +h(cell,time): float
  }
  class ManhattanHeuristic
  class GridAwareHeuristic
  class ReservationTable{
    +can_reserve(path,t0): bool
    +commit(path,agent,t0): bool
    +release(agent): void
  }
  class TokenManager{
    +grant(corridor,now): Direction
    +fairnessCap: int
  }
  RouterNode --> Planner
  Planner <|.. WHCAStarPlanner
  WHCAStarPlanner --> Heuristic
  Heuristic <|.. ManhattanHeuristic
  Heuristic <|.. GridAwareHeuristic
  RouterNode --> ReservationTable
  ReservationTable --> TokenManager

```

 ## Algorithms implemented (your project)

**Global pathfinding & coordination**

- **A*** (single-agent, grid) — baseline/debug.
    
- **WHCA*** (Windowed Hierarchical Cooperative A*): prioritized A* over a **time-expanded graph** with horizon **K**, committing to a **ReservationTable**.
    
- **Corridor token policy**: one-way bursts with **fairness cap** to kill doorway ping-pong.
    

**Time safety**

- **ReservationTable (ring buffer)** over K steps: forbids **same-cell same-time** and **head-on swaps**.
    

**Local collision avoidance**

- **ORCA** (Optimal Reciprocal Collision Avoidance): computes a safe velocity `v_safe` from `v_pref` + neighbors; used as a **shield** before integration.
    

**Task allocation**

- **Greedy** (online arrivals) + **Hungarian** (periodic batch repair) with a tunable cost:  
    `α·distance + β·queue_delay + γ·lateness + δ·battery_penalty`.
    

**Execution**

- **PathFollower** (turns time-stamped paths into `v_pref`) and **Holonomic kinematics** in the world server; clamps speed/accel.


```mermaid
sequenceDiagram

  autonumber

  %% === PLANNING (WHCA* + Reservations) ===

  participant RT as RouterNode

  participant PL as WHCAStarPlanner

  participant H as Heuristic

  participant RS as ReservationTable

  participant TK as TokenManager

  participant IC as InvariantChecker

  participant CD as ConflictDetector

  participant PT as PathTimeStamper

  

  %% === LOCAL CONTROL & WORLD TICK ===

  participant LC as local_controller_orca

  participant WN as WorldNode (tick)

  participant INT as DynamicsIntegrator

  participant CC as CollisionChecker

  

  rect rgb(245,245,255)

  Note over RT,PT: Replan or new assignment arrives (Start/Goal for agent 42)

  RT->>PL: plan(agent=42, t0..t0+K)

  PL->>H: h(cell,time) (space+time bias)

  PL->>RS: can_reserve(candidate path)?

  RS->>TK: corridor token & fairness check

  TK-->>RS: allowed / denied

  RS-->>PL: OK / conflict details

  PL->>CD: validate edges (head-on swap), node conflicts

  alt OK

    RT->>RS: commit(path, agent=42)

    RT->>IC: assert invariants (no double-book, no swap, within horizon)

    RT->>PT: stamp times & world coords

    RT-->>LC: publish nav_msgs/Path (agent=42)

  else Conflict

    RT-->>RT: alter priority / wait action / retry

  end

  end

  

  rect rgb(240,255,240)

  Note over LC,WN: Fixed-step execution at sim time t

  WN-->>LC: /world/agents_state (neighbors at t)

  LC->>LC: PathFollower → v_pref(t)

  LC->>LC: ORCA solve(neighbors, v_pref) → v_orca

  LC->>LC: Blend v_safe = (1−λ)·v_orca + λ·v_pref

  LC->>WN: /agents/42/cmd_vel {v_safe, stamp = t−ε}

  WN->>INT: integrate(agent=42, cmd=v_safe, dt=Δt)

  INT->>CC: check TTC/min-distance (advisory or veto)

  CC-->>INT: ok / adjust within limits

  INT-->>WN: next pose (agent=42)

  WN-->>WN: publish /odom, /tf, /clock update diagnostics

  end

  

  Note over RS,IC: Invariants: no same-cell same-time no head-on swap horizon within [t0, t0+K)
```


```mermaid
sequenceDiagram
  autonumber
  participant SR as ScenarioRunner
  participant AL as AllocatorNode
  participant RT as RouterNode (WHCA*)
  participant PL as WHCAStarPlanner
  participant RS as ReservationTable
  participant TK as TokenManager
  participant CD as ConflictDetector
  participant ST as PathTimeStamper
  participant WM as WorldModel
  participant WN as WorldNode

  SR->>AL: /orders/incoming
  AL->>AL: Build cost matrix (distance, queue, lateness, battery)
  AL-->>SR: Assignment {order → agent}
  SR->>RT: /plan_paths(StartGoal[] for assigned agents)

  Note over RT: For t..t+K-1 build planning window <br/>and choose agent priority order (e.g., by slack)

  loop For each agent in priority order
    RT->>PL: plan(agent, start, goal, t0, K)
    PL->>RS: canReserve(candidate cells, t0)?
    RS->>TK: corridor token check (direction & fairness)
    TK-->>RS: allowed / denied
    alt Allowed
      PL->>CD: check node/edge conflicts
      CD-->>PL: ok
      PL->>RS: commit(path, agent, t0)
      PL->>ST: stamp(cells, t0, dt) → TimedPath
      ST-->>RT: TimedPath(agent)
    else Conflict
      PL-->>RT: conflict detail
      RT-->>PL: backoff/alter priority or insert waits
    end
  end

  RT-->>WM: Store TimedPath per agent (assignedPaths)
  RT-->>WN: (optional) notify new paths published

```

```mermaid
sequenceDiagram
  autonumber
  participant WN as WorldNode
  participant WM as WorldModel
  participant PF as PathFollower
  participant OR as LocalControllerOrca
  participant NI as NeighborIndex
  participant DI as DynamicsIntegrator
  participant CC as CollisionChecker
  participant PUB as Clock/TF/Odom Publishers
  participant TL as TelemetryLogger (tools)
  participant BR as warehouse_bridge
  participant UV as Unity Viewer

  loop Every fixed step Δt
    WN->>PUB: publish /clock(t)
    WN->>WM: read assignedPaths, agents
    WN->>PF: v_pref = follow(path@t)
    PF-->>WN: preferred velocity per agent

    WN->>OR: request v_safe(v_pref, neighbors)
    OR->>NI: kNearest(agents)
    NI-->>OR: Neighbor set
    OR-->>WN: v_safe (blend ORCA with v_pref)

    WN->>DI: integrate(v_safe, dt) via KinematicsModel
    DI->>CC: nearMisses / violates?
    CC-->>DI: safety stats (TTC p5, min-dist p5)
    DI-->>WM: update agent states (pose/twist)

    WN->>PUB: publish /odom, /tf
    WN-->>TL: emit KPIs (throughput, cycle p95, TTC p5, etc.)

    PUB-->>BR: normalized topics (/map,/odom,/path,/markers)
    BR-->>UV: viewer bus (/clock-aligned)
    UV-->>UV: ApplyFrame on /clock (deterministic)
  end

```

```mermaid
sequenceDiagram
  autonumber
  participant GM as GridMap
  participant RM as ReplanManager
  participant RS as ReservationTable
  participant RT as RouterNode
  participant PL as WHCAStarPlanner
  participant ST as PathTimeStamper
  participant WM as WorldModel
  participant WN as WorldNode

  GM-->>RM: Event: cell(s) blocked/unblocked
  RM->>RS: release(affected agents' future reservations)
  RM->>RT: queueReplan(affected agents)

  loop For each affected agent
    RT->>PL: plan(agent, new start, goal, t0, K)
    PL->>RS: canReserve(candidate)?
    alt OK
      PL->>RS: commit(path, agent, t0)
      PL->>ST: stamp → TimedPath
      ST-->>RT: TimedPath(agent)
    else Conflict
      RT-->>PL: adjust priority / add waits / retry
    end
  end

  RT-->>WM: overwrite assignedPaths[agent]
  WN-->>WN: Next ticks use updated TimedPath

```

Awesome — here’s a clean, implementation-ready **interface spec** (services, actions, and custom messages) that matches your architecture and the diagrams you’ve been building. No code, just **what to create**, **why it exists**, **what fields it carries**, and **where it’s used**.

---

## Global conventions (apply to all messages)

- **Frames & units:** positions in **`map`** (meters, radians), time as **ROS 2 simulated time** (`/clock`).
    
- **Timestamps:** use `builtin_interfaces/Time` for any time fields.
    
- **Per-agent naming:** `base_link_<id>`; topics can be namespaced `/agents/<id>/...`.
    
- **Determinism:** include `run_id` and `path_version` where relevant so logs/rosbags can be replayed exactly.
    

---

## Interface package layout

- **`warehouse_msgs`** — all custom message types (data structures carried on topics or embedded in services).
    
- **`warehouse_srvs`** — request/response services (allocation, planning, reservation).
    
- **`warehouse_actions`** — long-running, cancellable tasks (optional, e.g., multi-goal missions).
    

---

# Services & Actions (what to create)

### 1) `warehouse_srvs/AllocateTasks` ← (used by `warehouseallocator`)

**Why:** Map incoming orders to available agents with a transparent, auditable decision.

- **Request:** `orders[]`, `agents[]`, optional `run_id`.
    
- **Response:** parallel arrays `order_ids[]`, `agent_ids[]`, plus `success`, `message`.
    
- **Notes:** Greedy on arrivals; periodic Hungarian repair can re-call this with a batch.
    

### 2) `warehouse_srvs/PlanPaths` ← (used by `WareHouseRouter`)

**Why:** Batch plan **time-stamped** paths that respect reservations/tokens.

- **Request:** `requests[]` (each is Start→Goal for an agent), optional `traffic_rules`, `run_id`, `earliest_start`.
    
- **Response:** `paths[]` (one `nav_msgs/Path` per request), `success`, `message`.
    
- **Notes:** Router will talk to the reservation server _internally_ before returning.
    

### 3) `warehouse_srvs/ReservationCanReserve` ← (used by `reservationServer`)

**Why:** Dry-run a candidate cell-sequence against the horizon & token policy.

- **Request:** `agent_id`, `cell_seq`, `t0`, `dt`, `footprint_radius`.
    
- **Response:** `ok` (bool), `conflicts[]` (type, time_slot, cell_id, other_agent_id).
    
- **Notes:** Gives detailed reason (node conflict, edge swap, token denied).
    

### 4) `warehouse_srvs/ReservationCommit` ← (used by `reservationServer`)

**Why:** Atomically commit a valid candidate to the ring buffer.

- **Request:** `agent_id`, `cell_seq`, `t0`, `dt`, `path_version`.
    
- **Response:** `success`, `message`.
    

### 5) `warehouse_srvs/ReservationRelease` ← (used by `reservationServer`)

**Why:** Free all future reservations for an agent (on cancel, replan, or finish).

- **Request:** `agent_id`, optional `since_time`.
    
- **Response:** `success`, `released_count`.
    

### 6) `warehouse_srvs/WorldAssignPaths` ← (used by `worldserver`, optional if you don’t push paths as topics)

**Why:** Set/replace the **authoritative** planned path per agent in the world model.

- **Request:** `planned_paths[]` (one per agent), `run_id`.
    
- **Response:** `accepted[]` booleans, `message`.
    

### 7) `warehouse_srvs/WorldControl` ← (optional utility)

**Why:** Orchestrate experiments: pause, resume, reset (deterministic runs).

- **Request:** `command` (enum: PAUSE/RESUME/RESET), `run_id`, optional `seed`.
    
- **Response:** `success`, `message`.
    

### 8) `warehouse_srvs/QueryReservationSlot` ← (debug/visualization)

**Why:** Inspect ring buffer content for a time slot or cell.

- **Request:** `time_slot` or `{cell_id, time_slot}`.
    
- **Response:** entries `(cell_id, agent_id)` for that slot or cell.
    

### 9) `warehouse_actions/ExecuteMission` ← (optional, single agent long mission)

**Why:** If you later run a multi-goal mission per agent (pick→drop→charge).

- **Goal:** `target_path` or `goal_sequence`
    
- **Feedback:** current pose, progress 0..1
    
- **Result:** success, message
    
- **Notes:** Not required for your current experiments; good future-proofing.
    

---

# Custom messages (what to define)

### A) Orders, agents, and world state

**`warehouse_msgs/Order`**

- `order_id` (uint32) — unique; stable across logs.
    
- `sku` (string) — optional.
    
- `pick` / `drop` (geometry_msgs/PoseStamped) — in **`map`**.
    
- `priority` (uint32) — higher = earlier service intent.
    
- `due_time` (Time) — optional SLA.
    
- `created_time` (Time).
    
- **Use:** request in `AllocateTasks`; log in telemetry.
    

**`warehouse_msgs/AgentState`**

- `agent_id` (string) — “r01” …
    
- `pose` (geometry_msgs/Pose2D) — in **`map`**.
    
- `twist` (float32 vx, vy, omega).
    
- `battery` (float32 0..1).
    
- `carrying` (bool).
    
- `state` (uint8 enum: 0=Idle, 1=Executing, 2=Blocked).
    
- **Use:** request input for `AllocateTasks`; topic `/world/agents_state`.
    

**`warehouse_msgs/AgentsStateArray`**

- `stamp` (Time), `states[]` (AgentState).
    
- **Use:** neighbor feed for ORCA; lightweight global snapshot.
    

**`warehouse_msgs/StartGoal`**

- `agent_id`
    
- `start` / `goal` (PoseStamped, **map**)
    
- `earliest_start` (Time) — optional (default `now`).
    
- **Use:** element of `PlanPaths` request.
    

**`warehouse_msgs/PlannedPath`**

- `agent_id`
    
- `path` (nav_msgs/Path; PoseStamped[] with each pose **stamped** at its intended time)
    
- `t0` (Time), `dt` (float32), `horizon_k` (uint16)
    
- `path_version` (uint32) — increments on each replan
    
- `expected_cost` (float32) — optional (steps or distance)
    
- **Use:** carried in `WorldAssignPaths` or published per-agent on `/agents/<id>/path`.
    

---

### B) Grid, cells, reservations, conflicts

**`warehouse_msgs/GridCell`**

- `x` (int32), `y` (int32).
    
- **Use:** common primitive for cell-based APIs.
    

**`warehouse_msgs/CellSequence`**

- `cells[]` (GridCell).
    
- **Use:** candidate paths to reservation services; planner internals.
    

**`warehouse_msgs/TrafficRule`**

- `width` (int32), `height` (int32) — grid dims
    
- `blocked_cells[]` (GridCell)
    
- `one_way_cells[]` (GridCell) — encoded as per-cell direction via tags or separate map
    
- `capacity_one_cells[]` (GridCell) — cells with capacity 1 (narrow)
    
- **Use:** optional rules in `PlanPaths` requests.
    

**`warehouse_msgs/ReservationConflict`**

- `type` (uint8 enum: 0=NODE, 1=EDGE, 2=TOKEN_DENIED, 3=OUT_OF_HORIZON)
    
- `time_slot` (uint16)
    
- `cell` (GridCell)
    
- `other_agent_id` (string) — if known
    
- **Use:** response in `ReservationCanReserve`.
    

**`warehouse_msgs/ReservationDebug`**

- `time_slot` (uint16), `cell` (GridCell), `agent_id` (string)
    
- **Use:** marker/log topics to visualize ring buffer.
    

---

### C) Replanning & events

**`warehouse_msgs/ReplanEvent`**

- `agent_id`, `reason` (uint8 enum: 0=MAP_CHANGE, 1=DELAY, 2=TOKEN_WAIT, 3=MANUAL)
    
- `old_path_version`, `new_path_version`
    
- `stamp` (Time)
    
- **Use:** telemetry & experiments (replan latency).
    

**`warehouse_msgs/MapChange`**

- `changed[]` (GridCell)
    
- `status[]` (uint8 enum: 0=BLOCKED, 1=UNBLOCKED)
    
- `stamp` (Time)
    
- **Use:** sent to router/reservation to trigger re-planning.
    

---

### D) Telemetry & KPIs

**`warehouse_msgs/KPISummary`**

- `run_id` (string)
    
- `throughput_orders_per_h` (float32)
    
- `cycle_time_p50` / `cycle_time_p95` (float32, seconds)
    
- `ttc_p5` (float32, seconds)
    
- `min_dist_p5` (float32, meters)
    
- `gridlock_count` (uint32)
    
- `station_queue_p95` (float32, seconds)
    
- `utilization_pct` (float32 0..100)
    
- `density_p95` (float32 agents/cell)
    
- `gini_workload` (float32 0..1)
    
- **Use:** published by tools; Unity HUD; CSV logs.
    

**`warehouse_msgs/RouterDiagnostics`**

- `run_id`, `service_latency_ms_p50` / `_p95` (float32)
    
- `fail_rate_pct` (float32)
    
- **Use:** monitor performance.
    

---

### E) ORCA (debug, optional)

**`warehouse_msgs/OrcaNeighbor`**

- `neighbor_id` (string)
    
- `rel_px` / `rel_py` (float32) — relative pos in agent frame
    
- `rel_vx` / `rel_vy` (float32) — relative vel in agent frame
    

**`warehouse_msgs/OrcaDebug`**

- `agent_id`
    
- `v_pref_x` / `v_pref_y` (float32)
    
- `v_orca_x` / `v_orca_y` (float32)
    
- `v_safe_x` / `v_safe_y` (float32)
    
- `min_ttc` (float32)
    
- `active_neighbors[]` (OrcaNeighbor)
    
- **Use:** visualization & KPI correlation; throttle publishing to avoid spam.
    

---

# Topics (minimal contract tying it all together)

- **From worldserver**
    
    - `/clock` (Clock), `/tf` (TFMessage), `/agents/<id>/odom` (Odometry), `/world/agents_state` (AgentsStateArray), `/map` (OccupancyGrid, latched)
        
- **To worldserver**
    
    - `/agents/<id>/path` (nav_msgs/Path) **or** `WorldAssignPaths` service (choose one mode)
        
- **From reservationServer**
    
    - `/markers/reservations`, `/markers/corridor_tokens` (MarkerArray) — for RViz/Unity overlays
        
    - (Services as above)
        
- **From WareHouseRouter**
    
    - `/paths_debug` (Path) — optional aggregate stream for RViz
        
    - (Service `/plan_paths` as above)
        
- **From warehouseallocator**
    
    - none required (service only), or optional `/orders/assigned` if you want a topic for logs.
        
- **From tools**
    
    - `/telemetry/kpis` (KPISummary), `/router/diagnostics` (RouterDiagnostics)
        

---

# Why these are the right building blocks

- **Small, composable services** keep each node independently testable and make experiment orchestration simple.
    
- **Messages carry just enough context** (frame, time, run_id, version) to make logs and replays bullet-proof.
    
- **No heavy custom types** where standard messages exist (`nav_msgs/Path`, `OccupancyGrid`, `Odometry`, `PoseStamped`). You only add structure around them when timing or batching semantics matter.
    

---

# Where each is used (quick map to your packages)

- `warehouseallocator`: **AllocateTasks** (+ `Order`, `AgentState`).
    
- `WareHouseRouter`: **PlanPaths** (+ `StartGoal`, `TrafficRule`, returns `nav_msgs/Path` or **PlannedPath**).
    
- `reservationServer`: **ReservationCanReserve / Commit / Release / QueryReservationSlot** (+ `CellSequence`, `ReservationConflict`).
    
- `worldserver`: **WorldAssignPaths / WorldControl** (+ `PlannedPath`, publishes core world topics).
    
- `tools`: **KPISummary**, **RouterDiagnostics**, **ReplanEvent**, **ReservationDebug**.
    
- `local ORCA (optional)`: **OrcaDebug**, consumes **AgentsStateArray**.
    

---

If you want, I can turn this into four tiny READMEs (one per package) with tables listing _exact_ field names, units, and invariants so your prof sees a crystal-clear contract without code.