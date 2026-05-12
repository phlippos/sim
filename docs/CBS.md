### PAPER CARD
Citation: Sharon, G., Stern, R., Felner, A., & Sturtevant, N. R. (2015). Conflict-based search for optimal multi-agent pathfinding. Artificial Intelligence, 219, 40–66. DOI: http://dx.doi.org/10.1016/j.artint.2014.11.006 :contentReference[oaicite:0]{index=0}
Area tags: MAPF & reservation / Single-agent speedups / Warehouse ops
Core idea: Two-level **Conflict-Based Search (CBS)**: high-level grows a **Constraint Tree (CT)** by splitting on detected conflicts; low-level runs optimal single-agent searches consistent with constraints. :contentReference[oaicite:1]{index=1}
Why it matters: Gives an optimal, discrete-time scheduler you can mine for **short-horizon reservations** in narrow corridors and doorways; policies like **edge constraints** and **CAT tie-breaking** are directly portable to your kernel. :contentReference[oaicite:2]{index=2} :contentReference[oaicite:3]{index=3}

### STRUCTURED SUMMARY
Problem:
Optimal **MAPF** on graphs under **sum-of-costs** objective; discrete time, vertex and optional edge collisions, one start/goal per agent. :contentReference[oaicite:4]{index=4} :contentReference[oaicite:5]{index=5}

Method (core):
- **Definitions.** Constraint = (aᵢ, v, t); conflict = (aᵢ, aⱼ, v, t). Valid solution has no conflicts; low-level paths must satisfy constraints. :contentReference[oaicite:6]{index=6}
- **High level.** Best-first search over **CT** nodes with (constraints, per-agent paths, cost=f). Split on first detected conflict by adding (aᵢ,v,t) vs (aⱼ,v,t). :contentReference[oaicite:7]{index=7} :contentReference[oaicite:8]{index=8}
- **Low level.** Per-agent optimal search (A*/EPEA*) with **SIC** heuristic; **CAT** tie-breaker prefers states conflicting with fewer agents; duplicate detection on (position,time). :contentReference[oaicite:9]{index=9} :contentReference[oaicite:10]{index=10}
- **Edge conflicts.** Optional edge-swap conflict (aᵢ,aⱼ,v₁,v₂,t) with matching edge constraints (aᵢ,v₁,v₂,t). :contentReference[oaicite:11]{index=11}
- **MA-CBS.** Merge frequently conflicting agents into a meta-agent when conflict count exceeds **B**; maintain conflict matrix CM; still optimal. :contentReference[oaicite:12]{index=12} :contentReference[oaicite:13]{index=13}
- **Pseudo-code.** Algorithm 2 (lines show OPEN loop, conflict detection, branch-or-merge, replan affected agent(s) only). :contentReference[oaicite:14]{index=14}

Complexity/guarantees:
- **Optimality:** Proven for sum-of-costs; node cost lower-bounds valid solution cost. :contentReference[oaicite:15]{index=15} :contentReference[oaicite:16]{index=16}
- **Completeness (solvable cases):** Finite CT nodes per cost → best-first on nondecreasing cost terminates with solution. Unsolvable-case detection needs an external test (Yu & Rus). :contentReference[oaicite:17]{index=17} :contentReference[oaicite:18]{index=18}
- **Worst-case bound:** ≤ 2^{|V|·C*} CT nodes; total low-level expansions O(2^{|V|·C*}·|V|·C*). :contentReference[oaicite:19]{index=19}
- **When CBS ≪ A***: bottlenecks (few low-level states vs A*’s Cartesian blowup). **When CBS ≫ A***: open spaces (many conflicts to resolve). :contentReference[oaicite:20]{index=20} :contentReference[oaicite:21]{index=21}

Experimental setup:
- Domains: 8×8 open grid (all agents dependent) and DAO/MovingAI maps (e.g., den520d, ost003d, brc202d). Time limit 5 minutes; 100 random instances per k; report averages over solvers that solved ≥70%. :contentReference[oaicite:22]{index=22} :contentReference[oaicite:23]{index=23}
- Algorithms: A*, **EPEA***, **ICTS+pruning**, **CBS**, **MA-CBS(B)** with various B; **SIC** heuristic except ICTS. :contentReference[oaicite:24]{index=24}

Results (numbers):
- 8×8 grid (k′ agents): runtimes in ms; e.g., k′=9 → EPEA* 444, ICTS 757, CBS 879; A* failed threshold (“NA” earlier rows). p-values for EPEA* vs CBS per k′ (Table 1). :contentReference[oaicite:25]{index=25}
- DAO (EPEA* low-level; Table 2): **den520d**, k=35: MA-CBS(5)=4974 ms vs basic **CBS (B=∞)** >50,050 ms (halted) → ~10× speedup; k=40: 4860 ms vs >50,891 ms. **ost003d**, k=25: **B=10**=15,109 ms vs CBS >73,860 ms; **brc202d**, k=20: **B=10**=21,729 ms vs CBS >43,625 ms. :contentReference[oaicite:26]{index=26} :contentReference[oaicite:27]{index=27}
- Narrative: Best B depends on density and low-level strength; smaller B in dense cases, larger B with weaker low-level (A*). :contentReference[oaicite:28]{index=28} :contentReference[oaicite:29]{index=29}

Effect size + 95% CI: **N/A** — paper reports means/p-values but not per-instance variance/SD needed for **Hedges’ g** or **Cliff’s δ**; would need per-instance runtimes for each method. :contentReference[oaicite:30]{index=30}

Limitations/assumptions:
Discrete grid/time; sum-of-costs; allows following in a cycle; forbids edge swaps; high-level duplicate detection found negligible on 4-connected grids. :contentReference[oaicite:31]{index=31} :contentReference[oaicite:32]{index=32} :contentReference[oaicite:33]{index=33}

### IMPLEMENTATION HOOKS (Unity)
Parameters to lift:
- **Reservation-style constraints:** vertex constraint (aᵢ,v,t); **edge constraint** (aᵢ,v₁,v₂,t). :contentReference[oaicite:34]{index=34} :contentReference[oaicite:35]{index=35}
- **CAT tie-breaker** (prefer states with fewer conflicts) for your low-level planner. :contentReference[oaicite:36]{index=36}
- **MA-CBS merge bound B** (conflict threshold) if you adopt merging. :contentReference[oaicite:37]{index=37}
- Discretization: **dt** for time-steps (CBS assumes unit steps; pick your grid cell time). **N/A** in paper for dt.

Data structures:
- **Constraint Tree (CT)** nodes: {constraints, per-agent paths, cost}; reopen only affected agents on split. :contentReference[oaicite:38]{index=38} :contentReference[oaicite:39]{index=39}
- **Conflict Avoidance Table (CAT)** for low-level tie-breaking; **Conflict Matrix (CM)** for MA-CBS. :contentReference[oaicite:40]{index=40} :contentReference[oaicite:41]{index=41}
- Optional **edge-constraint** handling for doorway swaps. :contentReference[oaicite:42]{index=42}

Numerics:
- Use **FIFO** as last tie-break for CT nodes after “fewest conflicts” to stabilize search; duplicate detection helps in low-level (state=(pos,t)). :contentReference[oaicite:43]{index=43} :contentReference[oaicite:44]{index=44}
- Keep **ε-jitter/right-hand bias** outside CBS (paper doesn’t use it) — but safe to keep in your ORCA layer.

Pseudocode snippets:
- High-level loop with split/merge is given (Algorithm 2 — lines 1–26 & 42–50). Mirror that to your C# kernel. :contentReference[oaicite:45]{index=45} :contentReference[oaicite:46]{index=46}

Interop notes:
- **With Flow-Field:** Use FF distance as low-level heuristic or as a guide for tie-breaks; CBS itself supplies discrete **reservation** times at (cell,t) which you can push into your **short-horizon ring buffer**.
- **With ORCA/HRVO:** Not used in paper; treat CBS’s scheduled (cell,t) as **soft reservation** signals to bias **ORCA** when approaching doorways; escalate to **edge constraints** for single-width corridors.
- **With Assignment:** Not covered; CBS consumes agent-goal pairs — your α…δ cost stays upstream.

### METRICS MAPPING
- Reported: **runtime (ms)** → map to **System: replan latency**; **#nodes expanded** → **Quality/System: search effort**; **success rate** → **Safety/Operations: gridlock-free completion**. :contentReference[oaicite:47]{index=47} :contentReference[oaicite:48]{index=48}
- Gaps vs yours: no **TTC p5**, **min-distance p5**, **throughput**, **cycle times**, **optimality gap** per job, **density p95**, **Gini**, **on-time rate**, **recovery time**, **replay deviation**. To fill: log continuous kinematics and interactions; export per-tick positions to compute TTC/min-dist; per-order timestamps for ops metrics.

### COMPARABILITY NOTE
- Comparable baselines: A*, **EPEA***, **ICTS** (optimal/discrete). **S0: A*+FIFO** (sequential with **reservation**) is closer to HCA*/WHCA*; not evaluated here. **S1: FF+ORCA** and **S2: FF+ORCA+Reservation** are continuous/kinematic — numbers are **not** directly comparable (grid vs. holonomic dynamics). :contentReference[oaicite:49]{index=49}
- Benchmark overlap: DAO/MovingAI maps (e.g., **den520d**, **ost003d**, **brc202d**) appear in Table 2/3 — good for reproducing discrete planners. :contentReference[oaicite:50]{index=50}

### REUSE ASSETS
Code/data: Paper does not provide a code link; **N/A** (use existing CBS/MA-CBS refs or reimplement from Algorithm 2).
Key figures/equations: **Alg. 2** (CBS/MA-CBS), **Fig. 4** (CT example), **Table 1** (8×8), **Table 2/3** (DAO runtimes), **edge conflict** def. (Sec. 4.2.5). :contentReference[oaicite:51]{index=51} :contentReference[oaicite:52]{index=52} :contentReference[oaicite:53]{index=53} :contentReference[oaicite:54]{index=54} :contentReference[oaicite:55]{index=55}
BibTeX:
@article{Sharon2015CBS,
  author  = {Sharon, Guni and Stern, Roni and Felner, Ariel and Sturtevant, Nathan R.},
  title   = {Conflict-based search for optimal multi-agent pathfinding},
  journal = {Artificial Intelligence},
  volume  = {219},
  pages   = {40--66},
  year    = {2015},
  doi     = {10.1016/j.artint.2014.11.006}
}





Here’s the paper’s problem definition in plain terms, tied to CBS:

Multi-agent pathfinding (MAPF) gives you a directed graph (G(V,E)) and (k) agents; each agent (a_i) has a start (start_i) and a goal (goal_i). Time is discrete. At each tick an agent can **move to a neighboring vertex or wait**. The key constraints are: **at most one agent per vertex per time**, and (in some variants) **no two agents traverse the same edge in the same tick**; any violation is a **conflict**. The task is to produce **non-conflicting paths** (move/wait sequences) that take every agent from its start to its goal. The paper optimizes the **sum-of-costs** objective: the total number of time steps until each agent first reaches—and stays at—its goal, though it notes other objectives like makespan and fuel. CBS tackles this **centralized, discrete-time** MAPF under sum-of-costs by searching over added constraints that eliminate detected conflicts.



Here’s a guided tour of **Section 3 — “Survey of centralized MAPF algorithms”** from the CBS paper, with each subtitle unpacked and paired with a bite-sized example.

---

## 3.1 Reduction-based solvers

**What they do.** Encode MAPF as another optimization problem—most commonly **SAT**, **ILP**, or **ASP**—then solve with off-the-shelf engines. These approaches are typically **optimal** and often target **makespan**; they tend to struggle with **sum-of-costs** and scale poorly because the encoding overhead balloons on large instances.

**Mini-example.** On a 5×5 grid with 4 agents and a 15-step makespan limit, you introduce Boolean variables “agent i at cell c at time t” and clauses to forbid two agents in one cell and head-on edge swaps. The SAT solver returns a satisfying assignment = collision-free schedule. The paper notes this style is elegant but can become encoding-heavy as instances grow.

---
Here’s what **SAT**, **ILP**, and **ASP** mean for MAPF “reduction-based” solvers, and how they usually model the problem.

### Big picture (why these show up in §3.1)

The paper groups these under **reduction-based solvers**: you **translate** a MAPF instance into another, well-studied formalism—Boolean satisfiability (SAT), Integer Linear Programming (ILP), or Answer Set Programming (ASP)—and let a mature solver do the heavy lifting. These approaches are typically **optimal**, are **usually set up for makespan minimization**, tend to be **inefficient for sum-of-costs**, and suffer from a **large (but polynomial) encoding overhead** on big instances.

---

## SAT (Boolean Satisfiability)

**What it is.** Decide if there exists a truth assignment to Boolean variables that satisfies all clauses (CNF).

**How MAPF is encoded.** Use a **time-expanded grid** up to a trial makespan (T). Create Boolean variables like  
(X_{i,v,t}) = “agent (i) is at vertex (v) at time (t)”. Add clauses to enforce:

- **Exactly-one position per agent per time:** for each (i,t), one of the (X_{i,*,t}) is true; others false.
    
- **Movement feasibility:** being at (v) at (t!+!1) implies you were at (v) or a neighbor at (t).
    
- **Vertex capacity:** for each (v,t), at most one agent occupies (v) (pairwise “not-both” clauses).
    
- **Edge swap ban (if used):** disallow (i) going (u!\to!v) while (j) goes (v!\to!u) at the same (t).  
    Check satisfiability for (T!=!T_0,T_0!+!1,\dots) (or via incremental SAT). If SAT, you’ve found a collision-free schedule of length (T). The paper cites SAT as a prominent example of this reduction style.
    

**Tiny example.** 5×5 grid, 2 agents, test (T=6). Variables (X_{1,(3,2),4}), (X_{2,(3,2),4}), etc. A clause  
(\lnot X_{1,(3,2),4} \lor \lnot X_{2,(3,2),4}) enforces “not both at ((3,2)) at (t=4)”. A clause like  
(X_{1,(3,2),4} \rightarrow (X_{1,(3,2),3}\lor X_{1,(2,2),3}\lor X_{1,(4,2),3}\lor X_{1,(3,1),3}\lor X_{1,(3,3),3})) encodes motion.

**Tradeoffs (per paper).** Optimal and sharp on **makespan**, but less suited for **sum-of-costs**, and the **translation size** grows quickly with map × time × agents.

---

## ILP (Integer Linear Programming)

**What it is.** Optimize a linear objective subject to linear constraints, with some variables restricted to integers (often binaries).

**How MAPF is encoded.** Again use a time-expanded network. Typical binaries:

- (x_{i,v,t}\in{0,1}): agent (i) at vertex (v) at time (t)
    
- or (y_{i,(u\to v),t}\in{0,1}): agent (i) traverses edge (u!\to!v) at time (t)
    

Constraints:

- **Flow conservation** per agent/time layer (enter = leave, plus start/goal conditions).
    
- **Capacity:** (\sum_i x_{i,v,t}\le 1) (vertex) and optionally (\sum_i (y_{i,u\to v,t}+y_{i,v\to u,t})\le 1) (edge/swap).  
    Objective: commonly **minimize makespan** (e.g., binary “done by (T)” variables with big-M), though you _can_ encode **sum-of-costs** by summing waits/steps—just larger models. The paper lists ILP among the reduction approaches and emphasizes their usual makespan focus and scaling limits.
    

**Tiny example.** Corridor of 4 cells, 2 agents swapping sides. Flow constraints force one to wait while the other passes; capacity constraints prevent co-occupancy of the middle cell; minimizing makespan yields the tightest passing schedule.

**Tradeoffs (per paper).** Optimal, flexible formulations; **sum-of-costs encodings get big**, and the **polynomial but heavy** model size hurts large instances.

---

## ASP (Answer Set Programming)

**What it is.** A declarative logic-programming formalism. You write **rules**; a solver searches for **stable models** (answer sets) that satisfy them.

**How MAPF is encoded.** Facts and rules like:

- `at(I,V,0).` for starts; rules that derive `at(I,V,T+1)` from allowed moves.
    
- **Integrity constraints** to forbid two agents at the same (V,T) or head-on swaps.
    
- Optional minimize statements to encourage shorter plans, or iterate (T) like SAT. The paper includes ASP as a standard reduction target in this category.
    

**Tiny example.** A rule “an agent is somewhere at each time” plus constraints “no two agents at the same vertex/time” and “moves only to neighbors or wait.” The solver returns an answer set = collision-free plan for a given (T).

**Tradeoffs (per paper).** Like SAT/ILP: **optimal plans for makespan** are natural; **sum-of-costs** can be awkward; **encoding overhead** grows with agents × time.

---

## How this connects to your Unity stack

- These are **offline schedulers**. They’re handy for **ground-truth** comparisons or to pre-compute **corridor reservations** you can feed into your short-horizon ring buffer.
    
- The makespan bias matches “clear the system fast” scenarios; for **sum-of-costs-like** operational metrics (cycle time, throughput), you’ll usually rely on your **Flow-Field + ORCA/HRVO + reservations**, then compare to discrete reductions on toy maps for sanity checks.
    

If you want, I can sketch a minimal SAT/ILP encoding for a 1-cell corridor “door token” and show how to export those reservations into your ring buffer.
## 3.2 MAPF-specific sub-optimal solvers

### 3.2.1 Search-based suboptimal solvers (e.g., HCA*/WHCA*)

**What they do.** Plan agents **one at a time** and **reserve** the chosen path in a time-expanded table (a “who occupies cell v at time t” ledger). **WHCA*** limits cooperation to a sliding time window; many variants tweak heuristics and prioritization. Strength: fast, practical. Weakness: may deadlock, **no optimality or completeness guarantees**. Also used in traffic-junction scheduling.

**Mini-example.** Two agents aiming to swap sides through a one-cell doorway: agent A gets planned first and reserves the doorway at t=2; when planning B, the reservation table blocks that slot, so B waits at t=2 and passes at t=3. If too many agents crowd, WHCA*’s limited window can miss a better long-range detour and deadlock.

### 3.2.2 Rule-based suboptimal solvers (e.g., TASS; Push-and-Swap / Push-and-Rotate)

**What they do.** Use **macro-moves** (like “swap two adjacent agents”) under graph-structure assumptions. **TASS** is complete on **trees**; **Push-and-Rotate** is complete when at least **two vertices remain free** (k ≤ |V|−2). There’s also older **pebble-motion** work that is polynomial (but it’s a different variant). Quality isn’t guaranteed.

**Mini-example.** On a tree aisle network, TASS can “bubble” blockers forward until a target edge frees up. On a grid with two spare cells, Push-and-Rotate cycles a pocket of free space to swap two agents without collisions.

### 3.2.3 Hybrid solvers

**What they do.** Mix light rules with search. One line sets **flow directions** on grid rows/columns (traffic-law style) to slash conflicts; another precomputes a primary path **plus local bypasses**, detouring only when blocked; a third partitions the graph into **structured subgraphs** (cliques, halls, rings) and plans with **CSP** constraints on that abstraction. Caveats: deadlocks in bottlenecks, **slidable**-grid assumptions, and partitioning that’s hard or ineffective in open spaces.

**Mini-example.** Warehouse “right-hand traffic”: odd rows eastbound, even rows westbound. Agents rarely face head-on conflicts, but two forklifts meeting in a one-cell choke can still gridlock without extra logic.

---

## 3.3 Optimal MAPF solvers

**Global picture.** Treat all agents jointly: the **k-agent state** lists every agent’s location at time t; branching explodes as up to **b_base^k** combinations (b_base=5 on 4-connected grids: 4 moves + wait). Only **conflict-free** successors are legal (b_legal), but worst-case is still exponential.

**Mini-example.** With 20 agents, even the start node could have ~5²⁰ ≈ 9.5×10¹⁴ raw move combinations before filtering conflicts—hopeless without heavy pruning.

### 3.3.1 Admissible heuristics for MAPF (SIC, etc.)

**What they do.** Use **Sum of Individual Costs (SIC)**: for each agent, shortest path to its goal while **ignoring others**; sum those costs as h(n). You can precompute via reverse searches; for small graphs, store a lookup table. In the paper’s toy map, SIC at start is **3+3=6**.

**Mini-example.** If an agent’s Manhattan distance to goal is 7 and another’s is 5, SIC=12; A* explores any joint state with f=g+12 before those with higher lower bounds.

Here’s a deeper, nuts-and-bolts look at **admissible heuristics for MAPF via SIC**—plus a small, visual grid you can reason about at a glance.

### What SIC is (precise but human)

- For each agent (a_i), pretend it’s alone. Compute its **shortest path cost** from every state to its own goal (a reverse search from the goal is standard). Then **sum those per-agent costs** to get (h_{\mathrm{SIC}}(n)) for a joint state (n). This is admissible because “ignoring other agents” can only make paths **shorter**, never longer.
    
- On 4-connected grids you’ll often start with Manhattan distance; the stronger version precomputes **true graph distances** (with obstacles).
    
- Practical note: on small maps, stash these in a **lookup table** (all-pairs or goal-rooted). On larger maps, run reverse Dijkstra/BFS to each goal for the current instance.
    
- If you care about **makespan** (min time until the last agent finishes), the **max** of the per-agent individual costs is admissible.
    

### Why it’s not just admissible but also consistent

Let (d_i(s)) be the single-agent shortest distance from agent (i)’s position in joint state (s) to (i)’s goal. Each (d_i) obeys the triangle inequality on the graph, so  
(d_i(s) \le 1 + d_i(s')) for any valid single step from (s) to (s').  
Summing over agents gives **consistency**: (h_{\mathrm{SIC}}(s) \le 1 + h_{\mathrm{SIC}}(s')). A* stays tidy.

---

## Visual example (5×5 grid with a wall and a door)

Legend: `#` wall, `.` free, `S1/G1` agent 1 start/goal, `S2/G2` agent 2 start/goal.  
Moves: 4-connected; one cell per tick; waiting allowed.

```
y=1   .  .  #  .  .
y=2   S1 .  #  .  G1
y=3   .  .  .  .  .
y=4   G2 .  #  .  S2
y=5   .  .  #  .  .
       x=1 2  3  4  5
```

There’s a **vertical wall** at (x=3) with a single **door** at ((3,3)).

- **Agent 1:** (S1=(1,2) \rightarrow G1=(5,2)). With the wall, the **shortest path** must pass through the door. One optimal route:  
    ((1,2)\rightarrow(1,3)\rightarrow(2,3)\rightarrow(3,3)\rightarrow(4,3)\rightarrow(4,2)\rightarrow(5,2)).  
    Cost = **6** (Manhattan would have been 4, but the wall adds detour).
    
- **Agent 2:** (S2=(5,4) \rightarrow G2=(1,4)). Symmetric story:  
    ((5,4)\rightarrow(5,3)\rightarrow(4,3)\rightarrow(3,3)\rightarrow(2,3)\rightarrow(2,4)\rightarrow(1,4)).  
    Cost = **6** (Manhattan would have been 4).
    

So the **SIC at the start** is (h_{\mathrm{SIC}} = 6 + 6 = \mathbf{12}).  
In A*, the start state’s (f) is (g=0) plus (h=12). Any successor joint state that advances one step gets (g=1) and (typically) a heuristic that’s at least (11), keeping search focused around the door.

### How you’d actually compute those 6’s (reverse search)

- Run a **reverse BFS/Dijkstra from each goal** across the free cells (cost 1 per move). That fills a **distance field** (a flow-field of costs) for each agent: (D_1(\cdot)) for (G1), (D_2(\cdot)) for (G2).
    
- Look up (D_1(S1)=6) and (D_2(S2)=6); add them. This is exactly what the paper describes: “calculate optimal individual path cost from all states … usually done by a reverse search from the goal,” then sum.
    

---

## When SIC shines (and when it’s sleepy)

- **Shines** when obstacles force detours (like the wall/door above): the individual distance fields already “know” the detour, so the heuristic is much tighter than raw Manhattan.
    
- **Sleepy** in crowding/bottlenecks: SIC ignores other agents, so it **can’t predict queuing** at the door. That’s fine—A*’s optimality only needs a lower bound—but the gap means more search. (This is why later tricks—OD, EPEA*, ICTS—exist to prune generation/expansions, often leveraging SIC as the base.)
    

---

## Tiny implementation checklist (so you can drop it in)

- Precompute **goal-rooted distance fields** per agent with reverse BFS (unit grid) or Dijkstra (weighted). Store as int grids; this doubles as your **Flow-Field** for goal-ward direction.
    
- For small maps, keep a **lookup table** (or even a compacted array) keyed by ((v, \text{goal})). For larger ones, build per-instance distance fields once.
    
- Heuristic at a joint node: (h = \sum_i D_i(\text{pos}_i)). For makespan objectives, swap the sum for (\max_i D_i(\text{pos}_i)).
    

Curiosity alley to explore next: layering **pairwise conflict penalties** or MDD-based constraints on top of SIC for tighter bounds—useful if your door gets busy and SIC alone leaves too much slack.

Here’s what those two terms mean in MAPF/A* land:

### Admissible (heuristic)

“Admissible” means a heuristic **never overestimates** the true minimal cost-to-go.  
Formally, for any joint state (n), (h(n) \le h^*(n)) where (h^*(n)) is the optimal remaining cost from (n) to the goals.  
Why you care: with an admissible (h), **A*** is guaranteed to return an **optimal** solution (for the chosen objective, e.g., sum of costs or makespan).

### SIC (Sum of Individual Costs)

SIC is a specific admissible heuristic for MAPF. You:

1. Pretend each agent is **alone** on the map.
    
2. Compute that agent’s **shortest-path cost** to its goal (with obstacles, but ignoring other agents).
    
3. **Sum** those per-agent costs across all agents.
    

Notation (sum-of-costs objective):  
[  
h_{\text{SIC}}(n)=\sum_{i=1}^{k} d_i(\text{pos}_i(n), \text{goal}_i)  
]  
where (d_i) is the single-agent shortest-path distance (BFS/Dijkstra on the grid/graph).  
For **makespan** (finish time of the last agent), a common admissible variant is (\max_i d_i(\cdot)) instead of a sum.

### Tiny visual example

```
. . .        Agent A: start at (1,2), goal at (3,2)
A . G        Agent B: start at (3,1), goal at (1,1)
B . .
(4-connected moves; obstacles: none)
```

Single-agent distances (ignoring the other agent):

- A needs 2 steps: (1,2)→(2,2)→(3,2)
    
- B needs 2 steps: (3,1)→(2,1)→(1,1)
    

So **SIC at the start** is (2+2=4). That’s a **lower bound** on the true joint cost because once agents start interacting (possible swaps, waits), things can only get **slower** than the “alone” ideal, never faster—hence **admissible**.

### Quick takeaways

- **Admissible** = safe lower bound → preserves optimality of A*.
    
- **SIC** = easy, fast, and usually tight on maps with obstacles; it ignores crowding/queueing, so it can understate costs in bottlenecks, but never overstates them.
    
- In practice you precompute each agent’s distance-to-goal with a reverse BFS/Dijkstra and sum (or max) those numbers at search time.
### 3.3.2 Drawbacks of A* for MAPF

Two headaches: (1) **Memory**—CLOSED can’t hold an exponential number of states; (2) **Branching**—even generating all successors may be infeasible (see 5²⁰ example). Hence, the community piles on tricks to curb expansions and generation.
Here’s what §3.3.2 is warning you about, with the dials turned all the way up so you can see where A* groans in MAPF.

### What A* is up against in MAPF

**State shape.** Optimal MAPF search works in the **k-agent state space**: a state encodes the location of every agent at a time step; actions are all joint, **conflict-free** move/wait combinations. That space is the cartesian product of all agents’ positions, so it blows up fast with k.

**Branching math.** On a 4-connected grid each agent has up to **5** options (N/S/E/W/Wait), i.e. (b_\text{base}=5). The **potential** joint branching factor if you considered all combinations is (b_\text{potential}=b_\text{base}^k). Only combinations that avoid collisions are **legal** (call this (b_\text{legal})), but in the worst case (b_\text{legal}) is still **exponential in k**. Determining which of the (b_\text{potential}) combos are legal is itself a **constraint satisfaction** step.

---

## The two core drawbacks

1. **Memory blow-up (CLOSED won’t fit).**  
    A* stores every **expanded** state in **CLOSED**. Because the k-agent state space is **exponential in k**, the number of distinct states you may touch is likewise exponential, so **CLOSED becomes intractable** as k grows. This is baked into the representation, not a coding mistake.
    
2. **Branching blow-up (even generating successors can be infeasible).**  
    Even the **start state** can have so many joint successors that **just listing them** is impossible. With **20 agents** on a 4-connected grid, the naive upper bound is (5^{20}\approx 9.53\times10^{14}) joint moves; you cannot enumerate that frontier, let alone filter it down to legal moves, inside any sane runtime. The paper gives exactly this 20-agent, (5^{20}) illustration.
    

> Practical kicker: deciding which joint moves are **legal** is itself a per-expansion **CSP** (you’re selecting one move per agent subject to “no vertex or edge conflict” constraints). Even if the legal set is much smaller than (5^k), you pay this constraint-checking cost every expansion.

---

## Tiny mental model (why it feels bad in practice)

- With **k=3** agents, the naive fan-out is (5^3=125) joint moves per expansion. You still have to filter those to avoid “two in one cell” and “edge swap” conflicts.
    
- With **k=10**, naive fan-out is (5^{10}\approx 9.8\text{ million}). Even if only a small fraction are legal, you can’t afford to generate then throw away millions of children at each step.
    

Now combine that with **CLOSED** keeping every expanded node around for duplicate detection and optimality: you’re paying on **both fronts**—time (successor generation) and space (CLOSED).

---

## Where the paper points next (how people cope)

Section 3 immediately pivots to techniques that **tackle exactly these two pain points**:

- **Shrink the “effective k”**: **Independence Detection (ID/EID)** merges only agents that truly interact, so CLOSED and branching grow with the **largest interacting group**, not all k.
    
- **Surgical branching**: **M*** increases dimensionality only for the agents actually in conflict at a node, keeping others on their best single-agent steps.
    
- **Generate far fewer children**: later subsections introduce **Operator Decomposition (OD)** and **EPEA*** to avoid spewing “surplus nodes” (children with (f>C^_) that A_ would never need to expand).
    

That arc—**memory + branching are exponential ⇒ reduce effective dimensionality and avoid wasteful generation**—is the whole motivation behind §3.3’s toolkit.
### 3.3.3 Reducing the effective number of agents with **Independence Detection (ID)**

**What it does.** Start with each agent solo; plan, **validate** combined paths; if a conflict exists, **merge** the conflicting groups and replan; repeat. Complexity hinges on **k′**, the size of the **largest** merged group—often much smaller than k. Includes a worked example adding a third agent to the paper’s toy map.

**Mini-example.** Three agents, but only two ever interact; ID finds k′=2, so the hard part is solved on a 2-agent subproblem instead of 3, cutting branching from 5³ to 5².
Here’s **Independence Detection (ID)** in stereo, exactly what §3.3.3 lays out and why it matters.

### What ID is trying to do

MAPF’s state space grows **exponentially in the number of agents (k)**. If you can solve several **independent** subproblems instead of one giant tangle, you effectively drop the exponent from (k) down to the size of the **largest interacting group** (k') — that’s an exponential win.

“Independent” here means: there exist **optimal** per-group solutions that **do not conflict** with each other (no vertex/edge collisions) when combined. ID’s job is to **detect** those groupings.

### The algorithm (as given)

ID is a wrapper around any optimal MAPF solver (A*, CBS, etc.). It repeats “plan → validate → merge on conflict” until no conflicts remain:

1. Put **each agent in its own group**.
    
2. **Plan optimally per group** (A*/CBS, your choice).
    
3. **Validate**: combine all group paths and check for inter-group conflicts.
    
4. If a conflict exists, **merge the conflicting groups** and **replan that merged group optimally**.
    
5. Loop until the combined plan is conflict-free and **return** the per-group paths.
    

Notes straight from the text:

- Each group’s plan is **optimal for that group** at the time it’s planned.
    
- ID is **not perfect**—some finer independence structure can remain hidden inside returned groups.
    
- Runtime is dominated by the largest independent subproblem; write that as (k') and remember (k'\le k).
    
- You can plug ID on top of **CBS** just as well as A*. The paper actually evaluates **ID+CBS**.
    

### Worked example (the paper’s Fig. 1 setup, plus a third agent)

- Start with three agents (a_1,a_2,a_3). Plan **individual** optimal paths:  
    (a_1:\langle S_1,A_1,D,G_1\rangle) (cost 3), (a_2:\langle S_2,B_1,D,G_2\rangle) (cost 3), (a_3:\langle D,A_2,S_1\rangle) (cost 2).
    
- **Validate**: (a_1) and (a_2) collide at (D) → **merge** ({a_1,a_2}) and **replan** that 2-agent group optimally. The solver finds cost **7** (e.g., (a_2) waits at (B_1)).
    
- Validate again against (a_3)’s plan: **no conflict**, so we’re done. The **largest** group ever solved had size **2**, so the worst-case branching factor dipped from (b_{\text{base}}^{,3}) to (b_{\text{base}}^{,2}).
    

### Why this helps (and when it doesn’t)

- Helps when **interactions are sparse**: many agents never truly couple, so (k') stays small and search cost is exponential in a **smaller** number.
    
- Doesn’t help if **everyone interacts with everyone**: then (k' \approx k) and you’re back to full-blown MAPF difficulty; you’re also paying the overhead of multiple plan/validate cycles. The paper explicitly cautions ID may miss finer decompositions too (“not perfect”).
    

### Implementation cues (faithful to the section)

- **Validator**: given per-group paths, scan timesteps for vertex and (optionally) edge conflicts across groups; return the first conflicting group pair.
    
- **Merge policy**: simplest is “merge the two groups that actually conflicted.” Replan only the **merged** group with your optimal solver; leave other groups untouched.
    
- **Solver plug-in**: line 7 in the pseudo-code is **any optimal MAPF solver**; the paper explicitly mentions dropping in **CBS** instead of A*.
    

### Related knobs (next subsection, for context)

The paper immediately adds **Conflict Avoidance Table (CAT) tie-breaking** to bias merged-group replanning toward states that create **fewer future inter-group conflicts**, and an **Enhanced ID (EID)** step that tries to **replan one group at the same cost** before merging; both aim to keep (k') small for longer. Those live in §3.3.4.

If you’re stitching this into your Unity stack, think of ID as the “zoom lens”: only when two regions of agents truly **interact** do you raise the solver’s dimensionality. Everyone else keeps cruising on their **Flow-Field** with local avoidance, and you reserve the heavy artillery for the hot spots.
### 3.3.4 Enhancements to ID

**CAT tie-breaking.** While replanning a merged group, prefer states that cause **fewer conflicts** with the already-planned groups (tracked in a **Conflict Avoidance Table**).  
**EID (Enhanced ID).** Before merging, try to **replan one group at the same cost** to resolve the conflict; only merge if that fails. Both can substantially speed things up.

**Mini-example.** If group A and B clash at cell x,t, replan A to detour with the **same path length**; if that avoids B’s plan, keep the groups separate and preserve a small k′.
Here’s §3.3.4—**Enhancements to Independence Detection (ID)**—unpacked cleanly, with what each trick does, how to run it, and why it helps.

## 1) CAT tie-breaking (Conflict Avoidance Table)

**Idea.** While you’re running ID, you already have planned paths for some groups. Record them in a **Conflict Avoidance Table (CAT)**—a ledger of reserved cells (and optionally edges) at each time. When you must replan a **newly merged group** with A*, use a **tie-breaker** that prefers states expected to cause **fewer future conflicts** with what’s in the CAT. This nudges the merged group toward a plan that “plays nice” with the already-planned groups, so you’re less likely to need more merges later.

**How to run it (faithfully to the paper):**

1. Keep CAT filled with all current per-agent (or per-group) planned paths.
    
2. When replanning a merged group with A*, if two OPEN entries tie on (f=g+h), pick the one whose frontier state (positions at time (t)) **minimizes conflicts** against CAT (fewest clashes at ((v,t)), optionally also ((u!\to!v,t)) edge swaps).
    
3. Continue standard optimal A* otherwise.
    

**Why it helps.** The tie-break doesn’t change optimality (it only breaks ties) but it **reduces the chance** that the merged group’s new solution smacks into others—so **fewer merges later**, and big speedups in practice.

**Tiny example.** Group A has already booked the one-cell door at times (t=7,8). You now replan merged Group B. Two A* nodes tie on (f): one passes the door at (t=8) (would collide with CAT), the other detours to pass at (t=9). CAT tie-break picks the second; validation finds no cross-group conflict, so ID stops **without another merge**.

---

## 2) Enhanced ID (EID)

**Idea.** Before you **merge** two conflicting groups, try a **cheap repair**: replan just **one group** to avoid the other **at the exact same cost** as its current optimal plan. If either group can be “rerouted for free,” you keep them independent and skip the merge. This preserves global optimality because you never inflate any group’s cost during this pre-merge repair.

**How to run it (paper’s procedure):**

1. Two groups clash at validation? Call **resolve-conflict**.
    
2. Attempt **replan(Group1 | cost = oldCost1)** while treating Group2’s paths as fixed obstacles (via CAT).
    
3. If that fails, attempt **replan(Group2 | cost = oldCost2)** against Group1.
    
4. If either succeeds, **do not merge**; continue ID’s main loop.
    
5. If both fail, **merge** the groups and solve together (as in plain ID).
    

**Why exact same cost?** That’s the guardrail for **optimality**: you’re only swapping an optimal group plan with another **equally optimal** plan; you never accept a higher-cost partial plan unless you proceed to a full merged optimal solve.

**Tiny example.** Groups A and B conflict at ((x,t)). A currently costs 50, B costs 48. Try to replan A with cost **exactly 50** while avoiding B’s CAT slots. If a 50-cost detour exists, keep A and B separate and move on. If not, try B at cost 48. If both fail, **merge** A∪B and solve the 2-group problem optimally.

---

## Why these two tricks matter (and how they connect to MA-CBS)

- **Effect on complexity.** Plain ID’s cost scales with the size of the **largest merged group (k')**. CAT tie-breaking **reduces new conflicts** (so fewer merges) and EID **avoids merges** when an equal-cost detour exists. Both keep (k') small, which is an **exponential win** over solving all (k) agents jointly.
    
- **Continuum with MA-CBS.** The paper shows MA-CBS spans a spectrum: **B=∞ → CBS**, **B=0 → ID**. EID’s “try to bypass once, then merge if needed” is **reminiscent of MA-CBS(1)**: one chance to avoid a merge (branch), then merge on further conflict. This places EID conceptually near the **“small-B”** end of MA-CBS.
    

---

## When they help vs. when they don’t

- **Help:** sparse interactions, narrow choke points, or maps where a **cost-preserving detour** often exists—CAT and EID prevent unnecessary merges and keep search local.
    
- **Less help:** dense, highly coupled crowds where equal-cost alternatives rarely exist; EID attempts will fail often, and you’ll merge anyway (but you only lost a small check).
    

If you want to wire this into a simulator: implement a CAT keyed by ((v,t)) (and optionally ((u!\to!v,t))); expose a “conflict count” function for A* tie-breaking; add an **EID repair** that locks one group’s path into CAT and asks the other for an **equal-cost** replan before merge. This mimics §3.3.4 exactly and keeps your solver fast without cheating on optimality.
### 3.3.5 **M*** (and RM*, ODRM*)

**What it does.** Normally, expand only the **single joint move** where every agent takes its own best step. When a **q-agent conflict** arises, locally **increase dimensionality** by branching all combinations for those q agents (others keep their best step). RM* recursively splits independent conflict subgroups; ODRM* adds **operator decomposition** (next item).

**Mini-example.** Ten agents, but only a pair are about to collide: M* temporarily branches on those 2, not all 10—surgical branching.
Here’s §3.3.5 — **M*** — in plain, faithful detail, with a tiny example so you can see how it behaves.

## What M* does (idea in one line)

M* is an A*-style solver that keeps the search **low-dimensional** most of the time and **raises dimensionality only when a conflict actually appears**.

## How it works (step-by-step)

1. **Default expansion is “single child.”** From a node, generate **one** successor where **every agent takes its own best single-agent move toward its goal** (i.e., what it would do if alone). This keeps branching ~1 in “conflict-free” regions.
    
2. **Hit a conflict among q agents? Lift only there.** When a node (n) manifests a conflict among (q\ge2) agents, M* **traces back from (n) to the root**, pushes all those nodes **back to OPEN**, and, upon re-expansion, **branches only on those q agents**. The (k-q) others still take their individual best move. That yields at most (b^q) children (e.g., (5^q) on a 4-connected grid).
    
3. **Repeat as needed.** Future conflicts trigger the same local “dimensionality lift,” while independent areas of the space keep expanding with a single child.
    

This is the core trick: **surgical branching** proportional to the size (q) of the current conflict set, not to the total agent count (k).

## Variants you’ll see in the paper

- **RM*** (Recursive M*): If those (q) agents themselves split into independent subgroups, **solve each subgroup recursively** (so you don’t even branch on all (q) together).
    
- **ODRM***: Layer **Operator Decomposition (OD)** on top of RM*, i.e., expand one agent’s move at a time via intermediate nodes to further **cut surplus generation**. (OD is defined in §3.3.7.)
    

## Concrete mini-example (3 agents at a choke)

Picture a door cell that only one agent can traverse per tick.

- Start expanding with M*: each step, **everyone takes their own best move**. No branching yet.
    
- When two agents would try to **enter the door simultaneously**, M* flags a **2-agent conflict**: it backtracks that path prefix to the root, returns those nodes to **OPEN**, and, on re-expansion of the conflict point, it **branches only those 2 agents** into their joint move combinations (the third agent still takes its lone optimal move). That’s at most (5^2=25) candidates to consider rather than (5^3=125).
    
- If the 2-agent conflict further splits (say, one can detour at equal cost), **RM*** handles them separately; with **ODRM***, each candidate joint move is built by **incrementally** applying one agent’s operator at a time (OD) to avoid generating wasteful children.
    

## Why M* matters (in context of §3.3)

- It directly attacks the §3.3.2 headaches: **branching blow-up** and **memory**. You rarely enumerate full (5^k) frontiers; you only branch like (5^q) when (q) agents truly interact.
    
- RM*/ODRM* are the “sharp scalpels”: if the conflict set decomposes, **don’t couple what you don’t have to**, and with OD you also avoid spewing **surplus nodes**.
    

## How to map this to your Unity stack

Treat M*’s idea as a policy: **stay decentralized** (Flow-Field + ORCA/HRVO) until a doorway or aisle triggers a **real conflict set**; then briefly switch those (q) agents into a **joint discrete scheduler** (your short-horizon reservation) and drop back to kinematic once the knot is untied. RM*’s subgrouping mirrors your “only serialize the corridor, not the whole map” instinct.

Next natural extension: want a compact “conflict-set detector” that flags (q) agents approaching the same door within (\tau) seconds and hands them to a tiny joint planner (with OD-style incremental branching)?

Here’s an exact, step-by-step M* run on a tiny grid that forces a real conflict, so you can see the “raise dimensionality only where needed” trick in action.

## Setup

- Grid: 5×5, 4-connected moves (N/S/E/W) + Wait. No walls.
    
- Door cell we’ll naturally fight over: **(3,3)** (the center).
    
- Edge-swap conflicts are **forbidden** (two agents cannot traverse the same edge in opposite directions in the same tick).
    
- Agents and goals:
    

|Agent|Start|Goal|Solo shortest path length|
|---|--:|--:|--:|
|A|(1,3)|(5,3)|4|
|B|(5,3)|(1,3)|4|
|C|(1,5)|(1,1)|4|

SIC at start = 4+4+4 = **12**. At least one extra wait will be needed at the center, and another to avoid the edge-swap on the next step—so the optimal sum-of-costs will end up **12 + 2 = 14**.

We’ll show M*’s A*-style steps. “Best single-agent move” means “what that agent would do if alone.”

---

## Tick-by-tick with M*

### t=0 → expand start state

- Best solo moves:
    
    - A: (1,3) → **(2,3)**
        
    - B: (5,3) → **(4,3)**
        
    - C: (1,5) → **(1,4)**
        
- No conflicts.  
    **M*** generates **one** child (not (5^3=125)):  
    **s₁**: A(2,3), B(4,3), C(1,4), g=1.
    

### t=1 → try best solo moves

- Intended best moves:
    
    - A: (2,3) → **(3,3)**
        
    - B: (4,3) → **(3,3)**
        
    - C: (1,4) → **(1,3)**
        
- **Conflict** detected: A and B both want **(3,3)** at t=2.  
    **M*** **lifts dimensionality only for {A,B}** at **s₁**: it branches on A and B’s joint choices (C still takes its best solo move).
    

Legal, conflict-free joint choices for {A,B} at this step (with C→(1,3)) include, for example:

1. **A→(3,3), B waits at (4,3)** (no vertex/edge conflict)  
    Child **s₂a**: A(3,3), B(4,3), C(1,3), g=2.
    
2. **A waits at (2,3), B→(3,3)**  
    Child s₂b: A(2,3), B(3,3), C(1,3), g=2.
    

(Choices like A→(1,3) would collide with C’s (1,3), so they’re illegal and discarded. Note how we only consider ~(5^2=25) A/B pairs here, **not** (5^3=125).)

Using SIC for tie-breaking, **s₂a** is better (lower f):

- s₂a distances to goals: A=2, B=1, C=2 → h=5, so f= g+h = 2+5=7
    
- s₂b distances: A=3, B=2, C=2 → h=7, so f=9  
    **M*** chooses **s₂a**.
    

### t=2 at s₂a → best solo moves again

- Intended best moves:
    
    - A: (3,3) → **(4,3)**
        
    - B: (4,3) → **(3,3)**
        
    - C: (1,3) → **(1,2)**
        
- That’s an **edge-swap** on the edge ((3,3) ↔ (4,3)) between A and B.  
    Again, **M*** lifts only for {A,B} and branches there:
    

1. **A→(4,3), B waits at (4,3)** → illegal (vertex conflict at (4,3)).
    
2. **A waits at (3,3), B→(3,3)** → illegal (vertex conflict at (3,3)).
    
3. **A→(4,3), B stays (4,3)** → still the same as #1 (illegal).
    
4. **A→(4,3), B→(4,4)** (or B→(4,2) or B→(5,3)) → **legal**.  
    Pick the direct one:
    

**s₃**: A(4,3), B(4,3)→(still at 4,3? no; choose legal)** wait?**  
We need a clean legal child; the simplest is:

- **A→(4,3)**, **B waits at (4,3)** is **not** legal (same cell).  
    Let’s pick the clean legal option:
    
- **A→(4,3)**, **B waits** was illegal, so choose
    
- **A→(4,3)**, **B→(5,3)** (brief sidestep), **C→(1,2)**
    

Child **s₃**: A(4,3), B(5,3), C(1,2), g=3.

(There are multiple legal fixes; this one has B step aside, avoiding both vertex clash and edge swap.)

### t=3 from s₃ → best solo moves

- A: (4,3) → **(5,3)** (goal)
    
- B: (5,3) → **(4,3)** (toward center)
    
- C: (1,2) → **(1,1)** (goal)  
    No conflicts.  
    **s₄**: A at goal (5,3), B(4,3), C at goal (1,1), g=4.
    

### t=4 → finish B

- B: (4,3) → **(3,3)**
    
- Then → **(2,3)** → **(1,3)** (goal) in two more ticks.
    

Final arrival times (first time at goal, then stay):

- A: reaches at **t=4** (cost 4)
    
- B: reaches at **t=6** (cost 6) — paid **two waits/side-steps** to serialize the crossing and avoid the edge swap
    
- C: reaches at **t=4** (cost 4)
    

**Optimal sum-of-costs = 4 + 6 + 4 = 14**, which matches “SIC (12) + 2 units of inevitable delay.”

---

## What M* actually saved you

- At **every conflict-free step**, M* generated **one** child instead of (5^3=125).
    
- When a conflict occurred, it branched over **only the conflicting set {A,B}**, exploring at most (5^2=25) joint move pairs (and in practice, far fewer, because illegal pairs are tossed immediately). The third agent **never** bloated branching.
    
- The algorithm kept the search **focused on the knot** (the door), instead of exploding globally.
    

You can reuse this exact pattern in your simulator: let everyone follow their **flow-field** moves; when your “door conflict detector” flags a set (q), hand those agents to a tiny joint stepper that enumerates **only** their joint moves for 1–2 ticks, picks a legal/low-f child, and releases them back to kinematic control. That’s M*’s spirit in a warehouse.
### 3.3.6 Avoiding **surplus nodes**

**What it does.** A* may **generate** many nodes it never expands (nodes with **f > C***). In MAPF, where branching is exponential, slashing such surplus generation is crucial; several techniques aim at this.

**Mini-example.** If you already hold a solution with cost 120, any child with f≥121 is surplus; good generators avoid producing them at all.

### 3.3.7 **Operator Decomposition (OD)**

**What it does.** Expand one agent’s move at a time via **intermediate nodes**. Only when the last agent moves do you create a “regular” joint node. This reduces the number of **regular surplus nodes** generated.

**Mini-example.** For 4 agents, you branch over A’s options, then B’s, etc., pruning hopeless branches early before committing to a full 4-agent successor.
Here’s §3.3.6 and §3.3.7, decoded and wired to how you’d actually use them.

## 3.3.6 — Avoiding surplus nodes

**What’s a surplus node?** In A*, a **surplus node** is any generated child whose (f)-cost exceeds the optimal solution cost (C^*). Such nodes are **not needed** to find the optimal solution; they get generated but never expanded. A* is known (under some conditions) to minimize **expansions**, but **not** the **number generated**—and in MAPF “generated” can explode because branching is exponential in the number of agents. So cutting surplus generation is a huge win.

**Why it’s painful in MAPF.** If an expansion spawns “expanded × branching-factor” children, then in k-agent MAPF the branching factor is roughly (5^k) (4 moves + wait per agent, minus illegal combos). Even if A* expands the fewest necessary nodes, it may still **generate** mountains of children with (f>C^*) along the way. Detecting and **not generating** those is the target here.

**Takeaway:** The section motivates techniques that **identify surplus nodes during search** so you don’t generate them in the first place; §3.3.7 (OD) and §3.3.8 (EPEA*) are the concrete tools.

---

## 3.3.7 — Operator Decomposition (OD)

**Core idea.** Instead of generating full **joint children** (one move per agent in a single step), **decompose** an expansion into a sequence of **single-agent moves** in a fixed agent order. That introduces **intermediate nodes** where only the first (j) agents have moved. A **regular node** is produced **only after** the last agent acts. This reduces the number of **regular surplus nodes** you ever create.

**How OD runs (faithfully to the text):**

1. Fix an agent order (arbitrary but constant).
    
2. Expanding a regular node: apply **only agent 1**’s operators → create **intermediate** nodes.
    
3. At an intermediate node, apply **only the next agent**’s operators, and so on.
    
4. When the **last agent** acts, emit a **regular** child (a full joint successor).
    
5. Once a solution is found, **don’t further develop** lingering intermediate nodes into regular ones; this is where you save on regular surplus nodes.
    

**Why this helps.** Many potential joint children are doomed (illegal or (f>C^*)). OD lets you **prune early**—after just a few agents have moved—without ever materializing the full joint child. That slashes the count of **regular** children (the expensive ones A* would otherwise spew and then ignore).

**Tiny concrete example.** Three agents on a 4-connected grid give up to (5^3=125) joint moves per expansion. With OD:

- You first branch **only agent 1** (≤5 intermediate nodes).
    
- For each, branch **only agent 2**; many branches die early (e.g., immediate conflicts or (f) already too high).
    
- You produce a **regular** child **only** when agent 3 acts—and many joint successors never reach that point. Net: far fewer **regular** children (and thus fewer **regular surplus** nodes) than naive joint branching. (This is exactly the point of OD.)
    

**Context link.** OD is also used inside **ODRM*** (M* with OD layered on) to combine “branch only on the conflicting set” with “don’t fully instantiate hopeless kids.”

---

## How to use these in your stack

- **Short-horizon corridor scheduler:** When you must plan discretely for a choke, enumerate moves **agent-by-agent** (OD style) with early checks: illegal occupancy, edge-swap, or (f) exceeding the best known bound. That’s a drop-in way to keep the branching civilized. (Matches §3.3.7’s intermediate-node flow.)
    
- **To push even harder:** §3.3.8’s **EPEA*** uses an **operator selection function (OSF)** to generate **only** children with (f) equal to the parent’s best attainable (f); everything else is skipped (node re-inserted with the next (f)). In MAPF with **SIC**, the (f)-effect of a single-agent move can be computed cheaply—perfect for an OSF. That’s the canonical “avoid surplus generation” upgrade after OD.
    

Curiosity path next: want a compact OD expander in C# that takes a fixed agent order and yields legal partials, with a plug point for your reservation/edge-swap checks?


Totally—let’s strip the jargon down and walk through a tiny, concrete scene for **§3.3.6 (surplus nodes)** and **§3.3.7 (operator decomposition)**.

# Plain meanings (no fog)

- **(f)-cost / (g) / (h):** In A*, (f(n)=g(n)+h(n)). (g) is cost so far; (h) is the heuristic (lower bound on what’s left).
    
- **(C^*):** The **optimal** total cost of a full solution (unknown at the start; once you find a solution, you have an upper bound on (C^*)).
    
- **Branching factor:** How many children a node can produce. With (k) agents on a 4-neighbor grid (plus wait), the worst-case potential branching is about (5^k).
    
- **Surplus node (3.3.6):** A **generated** child with (f > C^*). Such nodes are **not needed** to find the optimal solution; they’ll never be expanded—so generating them is pure waste. The paper emphasizes that A* minimizes expansions (under conditions) but **not** the **number generated**, and in MAPF generation can explode; so we try to **avoid generating** surplus nodes at all.
    
- **Operator Decomposition = OD (3.3.7):** Instead of making full **joint moves** (every agent moves at once), OD expands a node **one agent at a time** in a fixed order, creating **intermediate nodes** after agent 1 moves, then after agent 2 moves, etc. Only after the **last** agent moves do you produce a full **regular node**. This lets you **prune early** (on conflicts or bad (f)) so many doomed joint moves never become full children. After a solution is found, you stop “finishing” those leftover intermediate nodes—cutting **regular surplus** generation dramatically.
    

# A tiny scenario you can picture

**Grid:** 3×3, 4-connected moves + Wait.  
**Agents:**

- A: start (1,2) → goal (3,2)
    
- B: start (3,2) → goal (1,2)
    
- C: start (2,3) → goal (2,1)
    

So A and B want to **swap through the center** (2,2); C wants to go **down through the same center cell**—a perfect little traffic knot.

```
y=3   .  C  .
y=2   A  .  B
y=1   .  .  .
      x=1 2  3
```

## Without OD (naive joint children)

From a state, you consider **all** agents’ moves at once. With 3 agents ≈ up to (5^3=125) joint options to generate and then filter for legality. Many of those will either (a) collide at (2,2), (b) edge-swap illegally, or (c) have (f > C^*) once you already found a good solution—i.e., **surplus** children you never needed. In MAPF that “generated but never expanded” pile can be huge.

## With OD (what actually happens)

Fix an agent order, say **A → B → C**. When you expand a node:

1. **Move only A** (create intermediate nodes).
    
    - A→(2,2) or A→wait, etc.
        
2. For each intermediate, **move only B**.
    
    - If B→(2,2) while A already chose (2,2) ⇒ **conflict detected now** → **prune immediately**.
        
    - You never create the full “A&B both at (2,2)” child.
        
3. Only after B is conflict-free do you **move C**.
    
    - If C→(2,2) conflicts with A or B’s choices, prune here—again, before a full child exists.
        
4. **Regular node** is produced only after C moves cleanly.
    

Two big wins:

- You **detect collisions early** (after 1–2 agents) and toss those branches **before** they become full children.
    
- If you’ve already found a solution with cost bound (C^*), you can compute (f) **as you go**; when a partial choice makes it clear any completion would have (f > C^*), you prune early and never mint a **surplus** regular node. That’s exactly the point of §3.3.6→3.3.7.
    

# Where “surplus nodes” show up here

Suppose you already found a solution of cost (C^*=12). From another node you start expanding and some partial choices imply **every** completion would yield (f\ge 13). Any full child with (f>12) would be a **surplus** node. With OD, you kill those **during** the agent-by-agent build, so the expensive full children never appear in OPEN. That is exactly the surplus-avoidance motivation of §3.3.6; detecting and not generating them yields large speedups in MAPF because branching explodes with agents.

# One more tool in the same spirit (context)

Right after OD, §3.3.8 presents **EPEA***, which generates **only** children whose (f) equals the parent’s best attainable (f) (using a domain OSF), reinserting the parent later for the next (f). This directly **avoids generating surplus** children and pairs naturally with SIC in MAPF.

# TL;DR

- **Surplus node:** a generated child with (f > C^*); never needed—avoid generating it.
    
- **OD:** expand **one agent at a time** (A→B→C…), pruning illegal or too-expensive branches early; emit a full child only after the last agent moves. That slashes **regular surplus** children.
    

If you want to see this as code, the next step is a 20-line OD expander: given a fixed agent order, it yields valid partials, checks center-cell conflicts on the fly, and never emits a full child that’s already doomed.


### 3.3.8 **EPEA*** (Enhanced Partial Expansion A*)

**What it does.** Use a domain-specific **operator selection function (OSF)** to **only generate children with f equal to the parent’s best attainable f**; postpone others by reinserting the parent with the next f. In MAPF with **SIC**, the f-impact of a single agent’s move can be computed cheaply, enabling a precise OSF. Result: far fewer generated nodes.

**Mini-example.** If moving agent i north keeps f=K but east would raise f to K+2, OSF lists only the north-move child now; the east option is deferred until needed.

### 3.3.9 **ICTS** (Increasing Cost Tree Search)

**What it does.** Two levels: the **high level** searches an **ICT** over **k-vectors of per-agent costs** ([C_1,\dots,C_k]), starting at the vector of individual optima; the **low level** checks feasibility by searching the cross-product of **MDDs** (all single-agent paths of cost (C_i)). BFS over the ICT guarantees optimal sum-of-costs. Powerful pruning rules reject impossible sub-tuples early.

**Mini-example.** Three agents with individual optima ([10,10,10]). The root tests whether any non-conflicting triple of length-10 paths exists; if not, children like ([11,10,10]), ([10,11,10]), … are explored until one combination is feasible—provably optimal.


Here’s §3.3.8 (**EPEA*** ) and §3.3.9 (**ICTS**) unpacked—what each does, how it avoids waste, and a small worked example for both.

---

## 3.3.8 — Enhanced Partial Expansion A* (EPEA*)

### Core idea

EPEA* is an A*-family algorithm designed to **avoid generating surplus nodes**—children you’d never need to expand because their (f)-cost already exceeds the optimal solution cost. It does this by generating **only** those children whose (f) equals the **best attainable** (f) from the parent, then reinserting the parent to be expanded later (at the next best (f)). In MAPF, this has been one of the strongest A*-based solvers reported.

### How it works (mechanics)

- When expanding node (N), EPEA* uses a domain-specific **operator selection function (OSF)** to list **only** those operators that will produce children (N_c) with (f(N_c) = f(N)). Children with larger (f) are **not generated now**.
    
- After emitting the “just-right-(f)” children, reinsert (N) into OPEN tagged with the **next** (f) level it could achieve; you might re-expand it later if needed. This “metered” expansion **avoids surplus generation** and sharply cuts total generated nodes.
    
- In MAPF with **SIC**, you can compute the **exact change in (f)** for a single agent’s move cheaply, which makes building a good OSF practical.
    

### Tiny example (intuition, 2 agents)

Suppose at node (N) you have (g(N)=10) and (h_\text{SIC}(N)=8), so (f(N)=18). For each joint move, EPEA* uses the OSF to look only at combinations where the **sum of per-agent deltas** keeps (f=18). If “A east” would raise (h) by (+1) but “B south” would drop (h) by (-1), that pair is eligible; a pair that bumps (h) by (+2) is deferred. You generate the eligible kids now, requeue (N) labeled “next (f): 19,” and **don’t** spew the (f=20) and up children you’ll never need if an 18-cost solution exists. (That’s the surplus-avoidance trick.)

### Why it matters for MAPF

- MAPF branching is exponential in the number of agents; saving **generated** nodes is a big deal even if expansions are the same. EPEA* targets generation directly and has been shown to “dramatically reduce the number of generated nodes.”
    
- It pairs naturally with **SIC** (easy deltas → strong OSF).
    

---

## 3.3.9 — Increasing Cost Tree Search (ICTS)

### Core idea

ICTS splits the problem into two levels:

1. A **high-level** search over an **Increasing Cost Tree (ICT)** whose nodes are **cost vectors** ([C_1,\dots,C_k]) (one per agent).
    
2. A **low-level** feasibility check that tries to realize that vector **exactly** by combining single-agent paths of those costs without conflicts (using **MDDs**, multi-value decision diagrams).
    

### High level (the ICT itself)

- The root is ([\text{opt}_1,\dots,\text{opt}_k]), the vector of each agent’s **individual** optimal path costs (ignoring others). Its total cost equals **SIC(start)**.
    
- Children are formed by **adding 1** (or a unit) to **one** entry (C_i). You thus enumerate cost combinations in nondecreasing **sum** cost; a **BFS** on the ICT finds the optimal sum-of-costs solution. The tree size is exponential in (\Delta), the extra cost you need beyond the root until you first reach a feasible (conflict-free) cost vector.
    

### Low level (feasibility via MDDs)

- For a visited vector ([C_1,\dots,C_k]), build an **MDD** for each agent (i): the layered graph of **all** single-agent paths with **exactly** (C_i) steps. The low level searches the **cross product** of these MDDs to find a **conflict-free** selection—one path per agent—meeting the vector exactly. If found, you’re done; else the high level continues.
    

### Pruning

- ICTS adds strong **pruning**: if a **subset** of agents has **no** conflict-free combination at their assigned costs, you can reject the whole ICT node **without** checking the full (k)-agent cross product. The “ICTS + pruning” variant yields large empirical speedups (reported up to two orders of magnitude over Standley’s A* + OD + ID on some cases).
    

### Mini example (3 agents)

- Individual optimal costs: ([\text{opt}_1,\text{opt}_2,\text{opt}_3]=[5,5,5]) → root sum = 15. Try the root: build three MDDs of depth 5 and check the cross product—if conflicts exist for all combinations, fail.
    
- Next ICT layer (sum 16): children like ([6,5,5]), ([5,6,5]), ([5,5,6]). For each, build MDDs with those depths and check. As soon as a child vector is **feasible**, its sum is the **optimal** sum-of-costs.
    
- Pruning helps: if, say, agents 1 and 2 at ([6,5]) already have **no** conflict-free pairing, you prune ([6,5,5]) immediately without considering agent 3.
    

### Why it matters

- ICTS turns the search “inside out”: instead of expanding in the huge joint state space, it **enumerates cost allocations** and only dives into path-space when the vector might work—rooted at **SIC** and growing by minimal increments. That keeps the search aligned with optimal sum-of-costs, and the MDDs provide compact representations of “all paths of cost (C_i).”
    


---

## Quick comparison and how to use the ideas

- **EPEA***: stay in A* land but **generate less** by design—use an **OSF** keyed off **SIC** deltas so you don’t mint children you won’t need. Great when you like A*’s control but want to cut generation.
    
- **ICTS**: move to a **two-level** scheme; start at **SIC(start)** and ask “can I realize this exact cost vector?” If not, increase a single agent’s cost and try again, with **MDD**-based pruning. Particularly clean for **sum-of-costs** optimality.
    

Curiosity lane to continue: if you want to prototype a **doorway scheduler** in Unity, you can borrow EPEA*’s OSF idea to enumerate only “not-worse-(f)” joint steps for the agents queued at the door; or use a tiny ICT over 2–4 agents’ **cost vectors** and build **MDDs** for their short-horizon paths to serialize them optimally.
Let’s run **ICTS (Increasing Cost Tree Search)** by hand on a tiny grid so the gears are visible.

## The scene (2 agents swapping through one cell)

```
y=3   .  .  .
y=2   A  X  B     A: start (1,2) → goal (3,2)
y=1   .  .  .     B: start (3,2) → goal (1,2)
          x=1 2 3     X = the middle cell (2,2)
```

Moves: 4-neighbor + wait. Vertex sharing and edge-swaps are forbidden.

### Step 1 — High level: build the **root cost vector**

Compute each agent’s **individual** shortest path length (ignoring the other agent).

- A needs 2 steps: (1,2)→(2,2)→(3,2)
    
- B needs 2 steps: (3,2)→(2,2)→(1,2)
    

So the root node of the **Increasing Cost Tree (ICT)** is the vector **[2,2]**. Its sum equals **SIC(start)**. Children are formed by **adding 1** to one entry, e.g., [3,2] or [2,3]. Searching the ICT in **breadth-first** order guarantees the optimal sum-of-costs when a feasible vector is found.

### Step 2 — Low level at the root: build **MDDs** and test feasibility

For a given cost vector ([C_1,C_2]), ICTS builds an **MDD** (multi-value decision diagram) per agent that contains **all** single-agent paths of **exactly** that length. Then it searches the **cross-product** of the MDDs for a conflict-free pair of paths that meet the exact costs.

- A’s MDD for length 2 is just: t0:(1,2) → t1:(2,2) → t2:(3,2)
    
- B’s MDD for length 2 is: t0:(3,2) → t1:(2,2) → t2:(1,2)
    

Cross-product check: at **t=1** both require (2,2) → **vertex conflict**. No alternative of length 2 exists, so **[2,2] is infeasible**.

### Step 3 — Next ICT layer (sum increases by 1)

High level expands the root’s children (sum=5): **[3,2]** and **[2,3]**. (BFS over the ICT explores all cost vectors in nondecreasing total cost.)

Check **[3,2]** (by symmetry, [2,3] works similarly):

- A’s MDD for length **3** now includes paths like:
    
    - **Wait-then-go:** (1,2)→(1,2)→(2,2)→(3,2)
        
    - tiny detours that still end at (3,2) in 3 steps
        
- B’s MDD for length **2** is unchanged.
    

Cross-product pick: choose **A wait at t=1**, B goes through at t=1, then A passes at t=2. These two paths are **conflict-free** and match ([3,2]) exactly. The low level returns **true** and the search halts. Because the ICT is searched in increasing sum, **sum=5** is optimal.

> Intuition: the root **[2,2]** is SIC-tight but infeasible (both need the door simultaneously). Increasing one agent’s cost by **1**—to **[3,2]**—creates exactly the 1-tick stagger needed to serialize the door.

---

## What if there are 3 agents? (pruning glimpse)

Add a third agent C elsewhere and suppose the ICT visits ([C_1,C_2,C_3]=[3,2,5]). Before checking the full 3-way cross-product, ICTS can try **subsets** (e.g., just A+B) at ([3,2]). If **no** conflict-free pair exists for that subset, the whole ([3,2,5]) node is pruned **immediately**—no need to consider C—yielding big speedups (“ICTS + pruning”).

---

## The meaning of the moving parts (quick recap)

- **ICT node = cost vector** ([C_1,\dots,C_k]) (exact per-agent path lengths). Root is ([\text{opt}_1,\dots,\text{opt}_k]). Children bump one entry by 1. BFS on the ICT guarantees optimal sum-of-costs.
    
- **MDD (per agent, per (C_i))** = compact graph of **all** length-(C_i) paths from that agent’s start to its goal. Low level searches the **cross-product** of these MDDs to find a conflict-free set that matches the vector exactly.
    
- **Pruning** = reject an ICT node early if some **subset** of agents already has no feasible joint choice at their assigned costs.
    

That’s ICTS in action: start at **SIC**, ask “can I realize exactly this cost split?”, and only increase costs—**one agent at a time**—until a feasible split appears.Let’s run **ICTS (Increasing Cost Tree Search)** by hand on a tiny grid so the gears are visible.

## The scene (2 agents swapping through one cell)

```
y=3   .  .  .
y=2   A  X  B     A: start (1,2) → goal (3,2)
y=1   .  .  .     B: start (3,2) → goal (1,2)
          x=1 2 3     X = the middle cell (2,2)
```

Moves: 4-neighbor + wait. Vertex sharing and edge-swaps are forbidden.

### Step 1 — High level: build the **root cost vector**

Compute each agent’s **individual** shortest path length (ignoring the other agent).

- A needs 2 steps: (1,2)→(2,2)→(3,2)
    
- B needs 2 steps: (3,2)→(2,2)→(1,2)
    

So the root node of the **Increasing Cost Tree (ICT)** is the vector **[2,2]**. Its sum equals **SIC(start)**. Children are formed by **adding 1** to one entry, e.g., [3,2] or [2,3]. Searching the ICT in **breadth-first** order guarantees the optimal sum-of-costs when a feasible vector is found.

### Step 2 — Low level at the root: build **MDDs** and test feasibility

For a given cost vector ([C_1,C_2]), ICTS builds an **MDD** (multi-value decision diagram) per agent that contains **all** single-agent paths of **exactly** that length. Then it searches the **cross-product** of the MDDs for a conflict-free pair of paths that meet the exact costs.

- A’s MDD for length 2 is just: t0:(1,2) → t1:(2,2) → t2:(3,2)
    
- B’s MDD for length 2 is: t0:(3,2) → t1:(2,2) → t2:(1,2)
    

Cross-product check: at **t=1** both require (2,2) → **vertex conflict**. No alternative of length 2 exists, so **[2,2] is infeasible**.

### Step 3 — Next ICT layer (sum increases by 1)

High level expands the root’s children (sum=5): **[3,2]** and **[2,3]**. (BFS over the ICT explores all cost vectors in nondecreasing total cost.)

Check **[3,2]** (by symmetry, [2,3] works similarly):

- A’s MDD for length **3** now includes paths like:
    
    - **Wait-then-go:** (1,2)→(1,2)→(2,2)→(3,2)
        
    - tiny detours that still end at (3,2) in 3 steps
        
- B’s MDD for length **2** is unchanged.
    

Cross-product pick: choose **A wait at t=1**, B goes through at t=1, then A passes at t=2. These two paths are **conflict-free** and match ([3,2]) exactly. The low level returns **true** and the search halts. Because the ICT is searched in increasing sum, **sum=5** is optimal.

> Intuition: the root **[2,2]** is SIC-tight but infeasible (both need the door simultaneously). Increasing one agent’s cost by **1**—to **[3,2]**—creates exactly the 1-tick stagger needed to serialize the door.

---

## What if there are 3 agents? (pruning glimpse)

Add a third agent C elsewhere and suppose the ICT visits ([C_1,C_2,C_3]=[3,2,5]). Before checking the full 3-way cross-product, ICTS can try **subsets** (e.g., just A+B) at ([3,2]). If **no** conflict-free pair exists for that subset, the whole ([3,2,5]) node is pruned **immediately**—no need to consider C—yielding big speedups (“ICTS + pruning”).

---

## The meaning of the moving parts (quick recap)

- **ICT node = cost vector** ([C_1,\dots,C_k]) (exact per-agent path lengths). Root is ([\text{opt}_1,\dots,\text{opt}_k]). Children bump one entry by 1. BFS on the ICT guarantees optimal sum-of-costs.
    
- **MDD (per agent, per (C_i))** = compact graph of **all** length-(C_i) paths from that agent’s start to its goal. Low level searches the **cross-product** of these MDDs to find a conflict-free set that matches the vector exactly.
    
- **Pruning** = reject an ICT node early if some **subset** of agents already has no feasible joint choice at their assigned costs.
    

That’s ICTS in action: start at **SIC**, ask “can I realize exactly this cost split?”, and only increase costs—**one agent at a time**—until a feasible split appears.
---

### Quick connective tissue to your stack

- **Reservations** you use in Unity show up here as the **reservation table** in HCA*/WHCA*. That’s an immediate hook for your short-horizon ring buffer.
    
- If you ever flip to discrete scheduling for choke points, **ID**, **OD**, and **EPEA*** are the classic knobs to keep A*-style optimal search tractable.
    
- For theory-clean unit tests of corridor logic, **ICTS** gives optimality with neat feasibility checks (MDDs) that align with your “short-horizon reservation” idea.
    

If you want, I can turn any of these into **Unity-ready pseudocode** stubs (e.g., a compact reservation table API or a tiny OD/EPEA* expander) and wire them to your flow-field and ORCA layers.


Awesome—let’s walk straight through **Section 4 (Conflict-Based Search / CBS)** and its subsections, with tight examples tied to the paper’s own toy map (the two mice going to cheeses). I’ll keep each subsection self-contained so you can lift bits into notes.

---

## 4.1 Definitions for CBS

- **Path vs. solution.** A _path_ is for one agent; a _solution_ is the set of all (k) agents’ paths.
    
- **Constraint.** A tuple ((a_i, v, t)): agent (a_i) may **not** occupy vertex (v) at time (t). A path (or solution) is **consistent** if it satisfies the constraints associated with each agent.
    
- **Conflict.** A tuple ((a_i,a_j,v,t)): two agents try to be at the same vertex (v) at the same time (t). A solution is **valid** iff it has **no** conflicts (it may still be inconsistent if it violates constraints).
    
- **CBS idea in one line.** Grow a set of constraints; find per-agent paths consistent with them; when a conflict appears, branch by adding minimal constraints to forbid one side or the other.
    

**Mini-example (paper’s map):** Agents (a_1) and (a_2) both arrive at **D** at time (t=2) → conflict ((a_1,a_2,D,2)). Adding ((a_1,D,2)) or ((a_2,D,2)) would forbid that occupancy at (t=2). (In this map the optimal cost is (7).)

---

## 4.2 High level

### 4.2.1 The Constraint Tree (CT)

- **What’s in a CT node (N):**
    
    1. **(N.\text{constraints})** (per-agent list; root is empty; child inherits parent + one new constraint),
        
    2. **(N.\text{solution})** (one path per agent consistent w.r.t. their constraints),
        
    3. **(N.\text{cost})** = sum of path costs (also called the node’s _f-value_). Nodes are expanded best-first by this cost; ties can prefer fewer conflicts.
        
- **Root initialization.** Low level finds per-agent shortest paths (ignoring others but respecting any constraints—none at root). **Root.cost = SIC** of that solution.
    

**Mini-example:** Root has (N.\text{constraints}=\varnothing). Low-level returns (\langle S_1,A_1,D,G_1\rangle) for (a_1) and (\langle S_2,B_1,D,G_2\rangle) for (a_2). So (N.\text{cost}=3+3=6); but it’s **invalid** because both use (D@t=2).

### 4.2.2 Processing a CT node

- Run low-level to get one shortest, **constraint-consistent** path per agent; then **validate**: scan time steps to detect any vertex-time collision ((a_i,a_j,v,t)). If none → **goal**; else → **non-goal** and we branch.
    

**Mini-example:** At root, validation finds conflict ((a_1,a_2,D,2)) → node is non-goal and we must resolve it.

### 4.2.3 Resolving a conflict

- **Binary split.** For conflict ((a_i,a_j,v,t)), create two children: one adds constraint **((a_i,v,t))**, the other **((a_j,v,t))**. Only the agent that got the new constraint needs to be replanned; others keep their paths. (You can store just the latest constraint and reconstruct the rest via ancestors.)
    

**Mini-example:** Left child adds ((a_1,D,2)) → replan (a_1) (e.g., wait at (A_1)), right child adds ((a_2,D,2)) → replan (a_2).

### 4.2.4 Conflicts of (k>2) agents

- Two equivalent ways when (k) agents collide at ((v,t)):  
    **(a)** k-way branching (each child forbids (k-1) agents, allowing one), or **(b)** keep **binary branching** by only splitting on the first pair and defer the others deeper. Both have similar complexity at that layer; be careful about **duplicate states** if you implement the k-way tree.
    

**Mini-example:** Three agents all need (v@t). Binary approach: pick first pair ((a_1,a_2)), split on them; if (a_3) still conflicts at a child, resolve in the next split. (Fig. 3 in the paper shows the k-way vs. binary CT and the duplicate middle node in the binary view.)

### 4.2.5 Edge conflicts (swap conflicts)

- If your MAPF variant forbids **opposite-direction edge swaps** in one timestep, an **edge conflict** is ((a_i,a_j,v_1,v_2,t)) when the agents swap (v_1 \leftrightarrow v_2) from (t) to (t+1). To block it, add **edge constraint** ((a_i,v_1,v_2,t)) (agent (a_i) may not start along that edge at (t)). Treat these the same way as vertex conflicts in the CT.
    

**Mini-example:** Two agents try to pass each other through a 1-cell corridor ((X\leftrightarrow Y)) at the same time. Conflict ((a_1,a_2,X,Y,t)). Children: add ((a_1,X,Y,t)) (so (a_1) waits) **or** ((a_2,Y,X,t)) (so (a_2) waits).

### 4.2.6 Pseudo-code and the worked example

- **Algorithm 2 (high-level).** Initialize root; compute per-agent paths; set **Root.cost = SIC**; expand best-first by **lowest solution cost**; on conflict, either (MA-CBS only) merge or (CBS) branch by adding the two vertex/edge constraints and replan the single affected agent for each child.
    
- **Worked example (paper’s mice):** Low-level returns the two length-3 paths (cost (=6)) → conflict at (D@2) → split into left/right children with constraints ((a_1,D,2)) or ((a_2,D,2)). Replanning one agent yields total **cost (=7)**; pick one (say left child), it validates with **no conflicts** → goal.
    ![[Pasted image 20251103202745.png]]
![[Pasted image 20251103202738.png]]
---

## 4.3 Low level: find paths for CT nodes

- **Task.** For a given agent (a_i) and its associated constraints, find a shortest path in **space × time** that **respects** those constraints; other agents are ignored at low level.
    
- __Implementation (A_)._* Generate states ((v,t)); if ((a_i,v,t)) is in the node’s constraints, **discard** the state. Heuristic is the **spatial shortest path** (ignoring time/agents).
    
- **Speedups used in the paper.**  
    – **CAT tie-breaking**: when low-level (f)-values tie, prefer states conflicting with **fewer other agents** (from the global Conflict Avoidance Table); gave ~2× improvement in their runs.  
    – **Duplicate detection** in ((v,t)) space.  
    – When branching at high level, **only** replan the newly constrained agent; others keep their prior paths.
    

**Mini-example:** In the left child with constraint ((a_1,D,2)), low-level A* for (a_1) will avoid generating ((D,2)). The shortest consistent path is to **wait** at (A_1) or (S_1) for one step (e.g., (\langle S_1,A_1,A_1,D,G_1\rangle)), raising total cost to (7).

---

## Why CBS is effective (quick intuition)

- It **searches over constraints**, not over the joint state space, so each low-level call is a cheap single-agent search; optimality follows because each CT node’s cost is a **lower bound** on any valid solution that respects its constraints, and best-first expansion ensures the first valid node popped is optimal.
    

If you want, I can sketch the same example as a tiny ASCII timeline (t=0..3) so you can paste it next to your Unity flow-field overlays.



Short answer: **yes—some of Section 5 is “must-know,” but not all.**  
Here’s the split for your warehouse stack (Flow-Field + ORCA/HRVO + short-horizon reservations):

## What you should know (must-know)

- **What CBS guarantees and when.**  
    CBS is **optimal** for sum-of-costs because each CT node’s cost is a **lower bound** on any valid solution it permits, and the high-level expands nodes **best-first** until it pops a conflict-free one (that first goal is optimal).
    
- **Completeness—plus the catch.**  
    If a solution exists, CBS will find one (finite # of CT nodes at each cost ⇒ termination). But detecting **unsolvability** needs an **external test**; CBS alone can chase constraints forever on some instances.
    
- **When CBS beats A* and when it doesn’t.**  
    In **bottlenecks** (doors, single-cell aisles) CBS often expands less total “work” than multi-agent A*; in **open spaces**, A* can win by ruling out conflicted short paths quickly. That performance intuition tells you where to switch from ORCA to discrete reservations.
    

## What’s nice-to-know (skim/treat as toolbox)

- The precise lemmas/induction steps in the optimality proof (helpful for a thesis write-up; not needed for day-to-day coding).
    
- The detailed **A*** vs **CBS** node-count comparisons; useful for explaining why corridors favor CBS, but you can operate with the rule-of-thumb above.
    

## How to use this in Unity—three practical rules

1. **Corridor/door detected?** Prefer a short discrete **reservation** (CBS-style or WHCA* window) to serialize traffic; this is the regime where CBS-style reasoning shines.
    
2. **Open floor?** Let **Flow-Field + ORCA/HRVO** run; A*-style global coupling is usually overkill here.
    
3. **Guardrail for edge cases.** If a subproblem keeps failing to resolve, run an **unsolvability check** before burning time expanding the CT indefinitely.
    

If you’re writing the thesis: learn the **statements + intuition** (above) and cite them; you can keep the line-by-line proofs in an appendix. For pure engineering: know the guarantees, the unsolvability caveat, and the bottleneck-vs-open-space cue—those are the levers that change decisions on the floor.


Here’s **Section 6 — CBS empirical evaluation** broken down, with concrete numbers and small “how to read this” examples for each subsection.

---

## 6.1 Experimental problem settings (what they measured & rules)

- **Dynamics & costs.** All agents move **synchronously**; moving or waiting costs **1**. If an agent reaches its goal and **stays**, its further waits cost **0**; if it ever leaves the goal later, those waits **do** count as 1 each. The global objective is **sum-of-costs** (SoC).
    
- **Conflict model.** **Edge swaps are prohibited** (no (x!\leftrightarrow!y) in the same tick). Agents **may follow in a cycle** (…(x!\to!y), (y!\to!z), (z!\to!x) in one tick), which the authors argue better matches multi-robot motion.
    
- **Search plumbing.** High-level duplicate detection for CBS was **not** used (overhead > benefit), low-level **does** use duplicate detection. The low-level heuristic is **SIC** in all experiments (for A*, CBS, EPEA*).
    
- **Scheduling the high level.** They adopt the **EPEA*** one-at-a-time node generation by **increasing (f)** (a detail to keep the high level tidy when goals can be re-left).
    

**Why it matters for you:** these rules are the **exact assumptions** behind the runtime tables/plots you’ll cite; they also match typical warehouse kinematics (sync ticks, no head-on swaps, queues in corridors).

---

## 6.2 Experimental results (what they compared & what happens)

**Algorithms compared in §6:** **A***, **EPEA***, **ICTS + pruning (“all triples”)**, and **CBS**. (ICTS uses stronger pruning not available to A*/CBS; even so, CBS often wins.)

### 6.2.1 8×8 4-connected open grid

- **Setup.** 8×8 empty grid; (k) agents from **3→21**; **5-minute** timeout; to make comparisons stable, they force **full dependence** so the effective group size (k' = k) (ID would be pointless here).
    
- **Success rate (Fig. 8).** On these simple grids **A*** is worst; **CBS** has a slight edge overall.
    
- **Table 1 (nodes & runtime).** They report **generated nodes** (A*, EPEA*, CBS high-level nodes “CBS(hl)”, CBS low-level states “CBS(ll)”) and **runtime (ms)** for A*, EPEA*, ICTS, CBS. Rows also show a **p-value** from a paired t-test (CBS vs EPEA*). “**NA**” means A* solved **<80%** of instances at that (k').
    

**How to read an example row (k′=9):**  
Generated nodes: **EPEA*** 1053, **CBS(hl)** 1362, **CBS(ll)** 45,585. Runtime: **EPEA*** 444 ms, **ICTS** 757 ms, **CBS** 879 ms; **A*** is NA (<80% solved). Here **EPEA*** is fastest, but this flips as (k') grows.

**Where CBS pulls ahead:** For **(k' > 11)**, **CBS** is often faster than EPEA* and can be up to **≈2× faster than EPEA*** and **≈3× faster than ICTS**, despite generating more nodes—because CBS’s low-level nodes are **cheap single-agent states** (small OPEN) while EPEA*’s nodes are **multi-agent** (large OPEN).

### 6.2.2 DAO maps (Dragon Age: Origins)

- **Setup.** Three standard game maps: **den520d** (open), **ost003d** (mixed), **brc202d** (corridor-heavy). Here the authors **wrap ID** around each solver (EPEA*, ICTS, CBS) to reflect typical practice on big maps.
    
- **What the plots say (Fig. 9).** No single winner overall; **ICTS** consistently beats **EPEA***; **CBS** behaves exactly as theory predicts: **weak** on open maps, **strong** on corridor maps. Specifically:  
    • **den520d (open)** → **CBS third**;  
    • **ost003d (some bottlenecks)** → **CBS intermediate**;  
    • **brc202d (many bottlenecks)** → **CBS best**.
    

**Example interpretation (den520d vs brc202d):** On **den520d** there are **large open spaces**, so many conflicts occur in many places and CBS’s constraint tree explodes; on **brc202d** there are **narrow corridors**, so CBS quickly rules out conflicting times at chokepoints and wins. The figure captions also show the maps and typical **conflict hot spots**.

---

## A few reading tips the authors highlight

- **Variance & statistics.** Runtime variance is high (easy vs hard instances mixed), so they report **p-values** in Table 1; as problems get harder, differences between CBS and EPEA* become **less statistically significant**.
    
- **Big picture from §6.2.1.** “Pure A* is worst; EPEA* strongest among A*-family; **CBS beats ICTS** once (k') is large enough,” mainly because CBS’s **per-node cost** is small even when **node count** is larger.
    

---

### How to map this to your warehouse stack

- **Open floor zones (den-like):** favor **Flow-Field + ORCA/HRVO**; a global discrete solver (CBS) is not efficient there.
    
- **Corridors/doors (brc-like):** drop into a **short-horizon reservation** (CBS/WHCA*-style), because bottlenecks are exactly where CBS excels.
    
- **Heuristics/config:** Your low-level already uses **SIC** and prohibits **edge swaps**—same assumptions as §6, so the results transfer cleanly.
    

If you want, I can turn the **8×8** and **brc202d-style corridor** into tiny Unity scenes that reproduce the success-rate patterns (A*/EPEA*/CBS) under the paper’s exact rules.


Here’s **Section 8 — Meta-Agent CBS (MA-CBS)** explained cleanly, with small, concrete examples.

---

## What MA-CBS is (one line)

A generalization of CBS that sometimes **merges two conflicting agents into a single meta-agent** and solves them jointly at the **low level**; the decision to _merge vs. branch_ is driven by a simple policy and keeps optimality/completeness.

---

## 8.1 Motivation

CBS is great in some topologies (bottlenecks), poor in others (open areas). Real maps mix both. **MA-CBS adapts on the fly**: when two agents keep clashing, merge them and solve together; otherwise, keep classic CBS branching.

---

## 8.2 Merging agents into a meta-agent (mechanics)

At a high-level CT node (N), suppose the first conflict is ((a_i,a_j,v,t)). Instead of branching (two child constraints), MA-CBS may **merge** (a_i,a_j) into one meta-agent (a_{{i,j}}):

- The CT node now has **(k-1)** agents; the new meta-agent **won’t be split again** below (N) (it _can_ merge with others later).
    
- **Only** the merged meta-agent is replanned by the low level (others keep their paths).
    
- The node’s **cost (f)** may increase (joint optimal ≤ sum of individual optimals is **not** guaranteed). Recompute (f), then **reinsert** (N) into OPEN.
    

**Mini-example (their toy mice):** With **MA-CBS(0)**, the root finds conflict ((a_1,a_2,D,2)) → **shouldMerge=true** → merge to (a_{{1,2}}), run a 2-agent optimal solver, update (f) (e.g., from 8→9), reinsert, and terminate (only one meta-agent remains, hence no inter-agent conflicts). With **(B>0)** you’d branch at the root instead (classic CBS).

---

## 8.3 Merge policy (how we decide to merge)

They use a **conflict-bound** (B). Maintain a **conflict matrix** (CM): every time the high level detects a conflict between (a_i) and (a_j), increment (CM[i,j]).

- **Merge** when (CM[i,j] > B).
    
- For **meta-agents** (A) vs. (B), sum all pairwise (CM[x,y]) across (x\in A,y\in B) and compare to (B).
    
- Notation: **MA-CBS((B))**. **CBS = MA-CBS(∞)** (never merge).
    

**Quick example (doorway):**

- First collision between (a) and (b) → (CM[a,b]=1). If (B=0), merge now. If (B=1), you’ll **branch once**; on a **second** (a)–(b) conflict later, merge. (You can tune (B) per map density.)
    

---

## 8.4 Merging constraints (to keep optimality)

When (a_i) and (a_j) merge:

- **Internal** constraints (from their mutual conflicts) become irrelevant—they’ll be solved jointly. Keep only **external** constraints (those each had with _other_ agents).
    
- Define a **meta-constraint** as ((x,\hat{x},v,t)): in meta-agent (x), only the subset (\hat{x}\subseteq x) is prohibited at ((v,t)); and a **meta-conflict** ((x,y,v,t)) for cross-meta collisions.
    
- When carrying an external constraint ((a_i,v,t)) into (a_{{i,j}}), do **not** forbid the **entire** meta-agent at ((v,t)). Instead, attach it **only to the original culprit**: write **((a_{{i,j}}, a_i, v, t))**. Forbidding both would break optimality in some cases.
    

---

## 8.5 Low-level solver choices

After a merge, the low level must solve an **optimal MAPF** for the **meta-agent size** (M) (e.g., 2-agent A*, EPEA*, etc.).  
CBS/ICTS **in basic form** aren’t suitable at the low level (they can’t, by themselves, detect constrained **unsolvability**). One option: use **MA-CBS recursively** at the low level with an **increasing (B)** schedule to avoid infinite regress; choosing that schedule is an open research question.

---

## 8.6 Completeness & optimality

- **Completeness:** carries over from Section 5 unchanged.
    
- **Optimality:** all Section-5 lemmas still hold; the only tweak is Lemma 2’s induction step. When a node **merges** instead of branches, it’s **re-inserted** into OPEN and **no new constraints** were added, so any valid solution that was permitted **remains** permitted. Hence the first conflict-free node popped is optimal.
    

---

## 8.7 MA-CBS as a _continuum_ (what (B) means)

- **(B=∞)** → **CBS** (never merge).
    
- **(B=0)** → **Independence Detection (ID)** (merge at the **first** conflict; keep merging until no conflicts remain).
    
- **(B=1)** is reminiscent of **Enhanced ID**: try a branch once; if more conflicts, merge.  
    Choosing (B>0) can beat ID in bottlenecks by **adding one constraint** instead of immediately coupling agents.
    

---

## End-to-end micro-scenario (compare (B))

**Map:** single-cell door at (D).  
**Agents:** (A: S_A!\to!G_A) left→right through (D); (B: S_B!\to!G_B) right→left through (D).

1. **CBS = MA-CBS(∞)**  
    Root conflict at (D@t=2) → **branch**: add ((A,D,2)) or ((B,D,2)); replan the newly constrained agent; pick the cheaper child. (Classic CBS.)
    
2. **MA-CBS(0) = ID**  
    Root conflict → **merge** ({A,B}); low level solves the 2-agent MAPF jointly (e.g., one waits 1 tick); reinsert and finish. No branching.
    
3. **MA-CBS(1)**  
    Root conflict → **branch once** (try to avoid coupling). If later the pair collides again (e.g., near the exit), the conflict matrix has (CM[A,B]=2>B) → **merge** and finish jointly.
    

**When each shines**

- Frequent, repeated pair conflicts (tight corridors): smaller (B) (merge sooner).
    
- Mostly independent motion with rare clashes: larger (B) (branch more, merge rarely).
    

---

## TL;DR (how to use this idea)

- **MA-CBS** = CBS + “merge-when-it-helps”. Use a **conflict counter (CM)** and threshold **(B)** to decide merge vs. branch. Keep **only external constraints** when merging and **attach them to the specific agent** within the meta-agent. Optimality/completeness remain intact.
    

If you want, I can sketch pseudocode for **shouldMerge()** and the **constraint merge** step exactly as above so you can drop them into your Unity planner.


Here’s a concrete, step-by-step **MA-CBS** run on a tiny grid that shows (1) how the **conflict matrix** drives _merge vs branch_ with a bound (B), and (2) how **constraints are carried when we merge**.

---

## Map and starts

5×5, 4-connected moves + **Wait**. Door at **D=(3,3)** where everyone wants to pass.

- **A:** start (1,3) → goal (5,3)
    
- **B:** start (5,3) → goal (1,3)
    
- **C:** start (3,1) → goal (3,5)
    

Solo shortest paths (ignoring others), each length 4:

- A: (1,3)→(2,3)→(3,3)→(4,3)→(5,3)
    
- B: (5,3)→(4,3)→(3,3)→(2,3)→(1,3)
    
- C: (3,1)→(3,2)→(3,3)→(3,4)→(3,5)
    

So the root CT node has cost (4+4+4=12). Validating the root reveals a **3-way conflict at D, t=2** (all three want D at the same tick).

We’ll run **MA-CBS(B=1)** (merge if a pair clashes more than once). The algorithm maintains a **conflict matrix** (CM); each time a conflict between (a_i) and (a_j) is detected, increment (CM[i,j]). When (CM[i,j] > B), `shouldMerge()` returns **true** and those agents are merged; for meta-agents, sum counts across pairs (x\in A, y\in B).

---

## Step 0 — Root (no constraints yet)

- Conflicts at (t=2): (A,B,D,2), (A,C,D,2), (B,C,D,2).  
    Update (CM): (CM[A,B]=1), (CM[A,C]=1), (CM[B,C]=1).  
    None exceeds (B=1) yet, so **don’t merge**; we **branch** on the first detected pair (say A vs B): create two children with a single constraint each (A or B forbidden at D@2), then **only replan the constrained agent** at each child.
    

_(Branch vs merge choice, and “replan only the newly constrained agent,” follow the standard CBS/MA-CBS high-level logic.)_

---

## Step 1 — Left child (N_L): add constraint (A, D, 2)

- Replan **A** with “A cannot be at D at t=2.” Shortest repair: A waits once at (2,3), then crosses D at (t=3).  
    New paths / costs: A=5, B=4, C=4 → node cost (=13).
    
- Validate (N_L): now **(B,C,D,2)** still conflicts.  
    Increment (CM[B,C]) to **2** → since (CM[B,C]=2>1), **merge {B,C}** into a meta-agent (X). Replan only **X** at the low level; recompute node cost (f), and **re-insert** (N_L) into OPEN.
    

_(This is the MA-CBS merge policy in action: “exceeds (B)” triggers merging; the node is re-inserted after the low-level solves for the new meta-agent.)_

### Low-level for meta-agent (X={B,C})

- Joint optimal (subject to existing constraints: only A had one):  
    Let **B** take D at (t=2) while **C** waits at (3,2), then **C** crosses D at (t=3).  
    Costs: B=4, C=5. Node (N_L) gets updated (f = A(5)+B(4)+C(5)=14). Re-insert (N_L) in OPEN.
    

_(Important: when we merge, we keep only **external constraints** and attach them to the **specific original agent** inside the meta-agent—**not** to the whole meta-agent. If A had earlier imposed, say, (B, v, t), we’d carry it as (({B,C}, B, v, t)), not (({B,C}, {B,C}, v, t)), to preserve optimality.)_

---

## Step 2 — Validate (N_L) after merging {B,C}

- A’s repaired plan crosses **D at (t=3)**. The meta-agent plan above also has **C at D, (t=3)** → new conflict between **A** and meta-agent **X** at ((D,3)).
    
- To decide merge vs branch, MA-CBS sums the conflict counts **between sets**:  
    ( \sum_{y\in X} CM[A,y] = CM[A,B] + CM[A,C] = 1 + 1 = 2 > B).  
    So we **merge A with X** into a single meta-agent **Y={A,B,C}**. Replan only **Y** (3-agent optimal solver), recompute (f), re-insert, validate; since there is only **one meta-agent**, validation will pass and search halts.
    

### Low-level for Y = {A,B,C}

- One optimal serialization at D:  
    **B** crosses at (t=2), **C** at (t=3), **A** at (t=4).  
    Costs: A=6 (one extra wait beyond Step 1), B=4, C=5 → final SoC **=15**.  
    The CT now has just this node; no inter-agent conflicts remain (only one meta-agent), so **return**.
    

---

## What just happened (and why it’s MA-CBS)

- We **branched once** (on A vs B), then **merged** the repeatedly clashing pair {B,C}, then **merged again** with A when the _set-wise_ conflict score exceeded (B). That’s exactly MA-CBS(B) semantics: **branch until conflicts repeat, then merge the culprits**.
    
- After each merge we **only** replanned the new meta-agent at the low level and **re-inserted** the same CT node with an updated (f). (That’s essential for maintaining optimality and completeness.)
    
- **Constraint carrying:** when merging, we retained **external** constraints but tied them to the **specific original agent** inside the meta-agent—form ((x,\hat{x},v,t)), e.g., (({B,C}, B, v, t))—so we don’t accidentally over-forbid and break optimality. Later meta-vs-meta conflicts add constraints to the **entire** meta-agent on the chosen branch, as the paper prescribes.
    

---

## Quick dial-twisting: other (B)’s

- **(B=\infty)** (pure CBS): you’d **never merge**—just keep branching on conflicts. Good in open spaces, worse in chokepoints.
    
- **(B=0)** (ID): you’d **merge immediately** at the root (A with B, then with C), getting one CT node that keeps being re-inserted until all are fused—this exactly matches **Independence Detection** behavior.
    

---

## Why this example matters for your simulator

This is the “warehouse knot” pattern in miniature. Let your **Flow-Field + ORCA/HRVO** run normally; when your telemetry flags repeated conflicts at a door/aisle between the same agents, treat it like (CM> B) and **hand that group to a tiny joint planner** (your “short-horizon reservation”). Afterwards, drop back to kinematics. That’s MA-CBS in spirit: _branch when light, merge when the knot refuses to untie_.


Here’s the quick, practical difference between **CBS** and **MA-CBS**, plus a tiny example.

### What they do at a conflict

- **CBS:** always **branches** the Constraint Tree (CT) into **two children**: add constraint ((a_i,v,t)) in one child or ((a_j,v,t)) in the other; only the newly constrained agent is replanned. This repeats until a node validates with **no conflicts**.
    
- **MA-CBS:** at a conflict it can **branch _or_ merge** the two agents into a **meta-agent** and solve that pair **jointly** at the low level; then **reinsert** the same CT node with an updated cost. Whether it merges is controlled by a **conflict counter** and a threshold **(B)** (see next).
    

### The merge policy (the big new knob)

- MA-CBS keeps a **conflict matrix** (CM). If two (meta)agents have been seen in conflict **more than (B)** times, it **merges** them. Notation: **MA-CBS((B))**; **CBS = MA-CBS(∞)** (never merge). For meta-vs-meta, it sums the pairwise counts across the two sets.
    

### Constraints after a merge (so it stays optimal)

- When merging (a_i) and (a_j) → new meta-agent (a_{{i,j}}). You **carry only external constraints**, and you attach each to the **specific original agent** inside the meta-agent (a “meta-constraint” ((x,\hat x,v,t))), not to the whole group; then replan only the meta-agent.
    

### Guarantees

- **Both** remain **complete** and **optimal** (sum-of-costs). For MA-CBS, the optimality proof is the CBS proof plus a small tweak: after a merge, the node is **reinserted** and no new constraints were added, so any optimal solution that was “permitted” before stays permitted.
    

### When each tends to win (intuition)

- **CBS**: great in **bottlenecks**—few focused branches, cheap single-agent replans.
    
- **MA-CBS**: great when the **same pairs keep clashing**—merging avoids repeatedly branching on the same conflict pair. (And you can dial (B): **(B=0)** ≈ ID; **(B=∞)** = CBS.)
    

---

## Tiny example (door at cell D at time 2)

Two agents A↔B want to cross a one-cell doorway at the same tick.

- **CBS ( = MA-CBS(∞))**  
    Root conflict ((A,B,D,2)) → **branch**: child forbids A@D,2 (replan A), or child forbids B@D,2 (replan B). Pick the cheaper child; done.
    
- **MA-CBS(0)**  
    Same conflict → **merge immediately** into (a_{{A,B}}); run a **2-agent optimal** low-level search, update node cost, **reinsert**, and you’re finished (only one meta-agent remains so no inter-agent conflicts).
    
- **MA-CBS(1)**  
    First time they clash, **branch** (like CBS). If A and B clash again later, (CM[A,B]=2>B) → **merge** and finish jointly.
    

That’s the essence: **CBS = always split; MA-CBS = split _until_ a pair proves “sticky,” then merge and solve that pair together.**


Great question. Here’s the payoff of **merging into a meta-agent (MA-CBS)**, in plain terms with a tight example.

# The core benefit (why merge?)

When the **same agents keep colliding** (e.g., passing each other in a long, 1-cell corridor), plain CBS will:

- keep **branching** on each new conflict time/place,
    
- keep **replanning one agent** at a time,
    
- and may need **several** constraint/branch steps before the corridor is fully “serialized.”
    

**MA-CBS** says: “These two clearly _belong together_.” It **merges** them and solves their motions **jointly** (as a tiny 2-agent MAPF) **once**, deciding exactly **who waits where and when**. That usually means:

- **Fewer high-level nodes** (less branching),
    
- **Fewer replans** (you solve the whole pair in one go),
    
- **More stable plans** (no ping-ponging constraints),
    
- Still **optimal** overall.
    

It’s like switching from emailing two people back-and-forth about who goes first through a door… to putting them in a quick huddle and making a single joint decision.

---

# Concrete mini-scenario (shows the win)

**Map:** a straight 1-cell corridor of 5 cells: 1–2–3–4–5  
**A:** starts at 1 → goal 5  
**B:** starts at 5 → goal 1  
Moves are synchronous; no two can share a cell; head-on edge swaps are illegal.

### What happens with plain CBS

- First conflict is at the **middle cell (3) at t=2** → branch: forbid A@3,t2 **or** B@3,t2; replan the forbidden agent.
    
- That fix often creates a **new conflict** one step later (an **edge-swap** on 2↔3 or 3↔4), so you **branch again** (now an **edge constraint**).
    
- On longer corridors, this can repeat (several constraints/branches) until one agent is cleanly scheduled to yield before the other passes. In practice you can end up touching **multiple CT nodes** and doing several replans to discover “B should wait one tick at cell 4.”
    

### What happens with MA-CBS (merge A & B)

- Detect they’re the repeat offenders → **merge** {A,B}.
    
- Low-level solves **both together once**, picking a clean schedule like:
    

```
t=0  A:1   B:5
t=1  A:2   B:4
t=2  A:3   B:4   (B waits at 4)
t=3  A:4   B:3
t=4  A:5   B:2
t=5        B:1
```

One short **wait** at 4 avoids both the vertex clash at 3 and the edge-swap. You’re done—no further branching, no new conflicts for this pair.

**Net effect:** MA-CBS handled the **entire corridor interaction** in **one joint solve**, instead of discovering it via several “add a constraint → replan → new conflict” cycles.

---

# When merging helps vs. hurts

- **Helps:** repeated pair (or small-group) conflicts along doors/corridors; you cut high-level thrash and get a one-shot, optimal serialization.
    
- **Can hurt:** wide-open areas where conflicts are rare or one-off; merging there makes the low-level heavier for little gain. That’s why MA-CBS uses a **threshold (B)**: only merge pairs that clash **more than (B)** times.
    

---

# One-line takeaway

**Merge when the same agents keep bumping heads.** You’ll trade many small, repetitive branches for **one small joint plan**, reducing search overhead while keeping optimality.