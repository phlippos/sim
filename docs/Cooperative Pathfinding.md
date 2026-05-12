### PAPER CARD
Citation: Silver, D. (2005). Cooperative Pathfinding. Proceedings of the First Artificial Intelligence and Interactive Digital Entertainment Conference (AIIDE-2005). https://www.aaai.org/Library/AIIDE/2005/aiide05-019.php
Area tags: MAPF & reservation / Global nav / Single-agent speedups / Warehouse ops
Core idea: Decoupled multi-agent planning via space–time search with a shared **reservation** table; adds a hierarchical reverse search (RRA*) and a **windowed** horizon (WHCA*) to spread computation and reduce deadlock.
Why it matters: **WHCA*** gives you a practical short-horizon **reservation** mechanism that plays nicely with your **Flow-Field** global policy and can sit alongside **ORCA/HRVO** for local responses in narrow corridors.

### STRUCTURED SUMMARY
Problem:
- Multi-agent pathfinding on a 4-connected grid; agents must reach distinct goals without collisions. Centralized joint-state planning is PSPACE-hard, so propose decoupled cooperative methods that plan per agent in space–time with shared reservations (Fig. 1; discussion of PSPACE-hardness). :contentReference[oaicite:1]{index=1}

Method (core):
- **CA\***: A* over (x,y,t) with a shared 3D **reservation** table; includes **wait** action. Reservations are hashed on (x,y,t) and treated as impassable during planning for subsequent agents. Sensitive to agent ordering; not complete (counterexample in Fig. 1). :contentReference[oaicite:2]{index=2}
- **HCA\***: Adds an admissible abstract heuristic from a 2D map with all agents removed. Computes abstract distances on demand using **Reverse Resumable A*** (RRA*): reverse A* from goal, resuming until the queried node is expanded; Manhattan is the base heuristic. :contentReference[oaicite:3]{index=3}
- **WHCA\***: Limits cooperative search to a window of w steps; beyond w, add a terminal edge with cost = abstract distance, so the abstract heuristic “finishes” the path. Windows slide and recompute midway; agents keep cooperating after reaching goals (don’t block corridors). Reuses per-agent RRA* Open/Closed across windows. :contentReference[oaicite:4]{index=4}
- VO/RVO/ORCA/HRVO: **N/A** (not covered).
- **Flow-Field**: Abstract distances are effectively reverse-goal distances; directly analogous to a reverse Dijkstra **flow field**.
- MAPF/Reservations: Time-expanded 3D grid; **reservation** table with hashed (x,y,t); **window** size w defines short-horizon cooperation. :contentReference[oaicite:5]{index=5}
- Assignment/OR: **N/A** (not covered).

Complexity/guarantees:
- Decoupled approach; completeness not guaranteed (ordering-sensitive; some instances unsolvable with greedy decoupling). WHCA* trades optimality for speed; admissibility applies to the abstract heuristic, not to full space–time optimality under windowing. :contentReference[oaicite:6]{index=6}

Experimental setup:
- Ten 32×32 4-connected grids; ~20% obstacles; disconnected subregions removed to ensure connectivity. Starts/goals random and unique. Success = reach goal ≤100 turns; failure = timeout, no path, or collision. CPU: 1.2 GHz Pentium 4. Metrics: success rate, path length in space–time (turns), route cycles, init time, per-turn max time (Figs. 2–7). :contentReference[oaicite:7]{index=7}

Results (numbers):
- Success rate: LRA* degrades; ~20% agents fail at 100 agents; **WHCA\*(w=16)** fails <2% at 100 agents (Fig. 3). :contentReference[oaicite:8]{index=8}
- Path length: With many agents, LRA* >2× optimal (no-agent lower bound); **CA*/**HCA*** ~20% over lower bound (Fig. 4). :contentReference[oaicite:9]{index=9}
- Cycles: LRA* >10× more than cooperative methods; **WHCA*** ≤~1.5 cycles/agent at 100 agents (Fig. 5). :contentReference[oaicite:10]{index=10}
- Time: For 100 agents, **WHCA\*(w=16)** init <100 ms; max per-turn ≈50 ms total across agents (Figs. 6–7). Ongoing cost under ~0.6 ms/agent; CA*/HCA* too slow to initialize for real time (discussion + figs). :contentReference[oaicite:11]{index=11}

Effect size + 95% CI: **N/A** — paper reports aggregated curves/thresholds without per-trial means/SDs or sample sizes per condition; need per-map trial statistics to compute Hedges’ g or Cliff’s δ.

Limitations/assumptions:
- Grid, holonomic, synchronous turns; no sensing noise; no kinematics; decoupled ordering can miss solutions; performance depends on **window** size vs bottleneck duration. :contentReference[oaicite:12]{index=12}

### IMPLEMENTATION HOOKS (Unity)
Parameters to lift:
- **Reservation**: window **w** (e.g., 8/16/32), turn duration dt, max planning stagger (recompute at mid-window).
- **Flow-Field** heuristic: grid resolution; recompute cadence; optional congestion penalties (not in paper).
- RRA*: Manhattan vs your **Flow-Field** distance; tie-breaking to mirror forward search; per-agent Open/Closed reuse.
- Scheduling: staggered replans so only ~2n/w searches/turn.

Data structures:
- **Reservation** ring buffer: hash map keyed by (x,y,t mod w) → occupancy token; supports insert/remove/lookup.
- Per-agent RRA* state: Open (binary/F-heap), Clo
- 
- sed (bitset/visited map), g-values (optional compact array).
- Grid/FF: 2D int array for reverse-goal distance (**Flow-Field**), optionally multi-goal.

Numerics:
- Deterministic tie-breaking to avoid oscillations; ε-jitter on costs only if you need symmetry breaking; clamp window to corridor fair-pass rule; use right-hand bias in successor ordering to align reverse/forward searches.

Pseudocode snippets:
- RRA* (from paper; adapted):

  - InitializeRRA*(O,G): push G with g=0, h=Manhattan(G,O); then ResumeRRA*(O).
  - ResumeRRA*(N): pop min-f; expand reverse successors; set g and h; stop when N is expanded; store Open/Closed for resumption.
  - AbstractDist(N,G): if N in Closed, return g(N); else resume until N expanded or Open empty (∞). :contentReference[oaicite:13]{index=13}

Interop notes:
- **Flow-Field**: Use your reverse Dijkstra as the abstract distance; plug it in as AbstractDist for terminal edge costs in **WHCA***.
- **ORCA/HRVO**: Keep **WHCA*** as short-horizon **reservation** to schedule single-cell corridors; let **ORCA/HRVO** handle last-moment velocity tweaks within the current window.
- Assignment: Orthogonal; **WHCA*** plans conditioned on current task; your α…δ cost model unaffected.

### METRICS MAPPING
- Reported → Yours:
  - Success rate → **Operations:** on-time rate / collision-free rate.
  - Path length (turns) → **Operations:** cycle time p50/p95; **Quality:** optimality gap %.
  - Cycles count → **Quality:** replay deviation; **System:** replan frequency.
  - Init & per-turn time → **System:** frame p95/p99; replan latency per agent.
- Missing in paper:
  - **Safety:** **TTC p5**, min-distance p5, collision-free rate by density (needs continuous-time positions or fine-grained logs).
  - **Operations:** throughput (orders/h), station queue p95, utilization % (needs task model + station events).
  - **Quality:** Gini of agent delay, recovery time after blockage (needs event timelines).

### COMPARABILITY NOTE
- S0 (**A*+FIFO**): Closest baseline is Local Repair A* (LRA*) in the paper; comparable on discrete grids and synchronous time.
- S1 (**FF+ORCA**): Not directly comparable—paper uses discrete planning w/ **reservations**; no continuous velocities or reciprocal avoidance.
- S2 (**FF+ORCA+Reservation**): **WHCA*** aligns with your short-horizon **reservation** concept; compare by matching grid resolution, window w, and corridor widths.
- Benchmarks: Custom random 32×32 grids; no MovingAI/MAPF.info datasets; results not 1:1 with continuous Unity agents.

### REUSE ASSETS
Code/data:
- No public repo cited; implement from the paper (CA*/HCA*/WHCA*, **reservation** table, RRA*). :contentReference[oaicite:14]{index=14}

Key figures/equations:
- Fig. 1: Counterexample showing decoupled incompleteness.
- Algorithm 1: RRA* pseudocode (use directly).
- Figs. 3–7: Success %, path length, cycles, init time, max per-turn time (use to sanity-check your telemetry). :contentReference[oaicite:15]{index=15}

BibTeX:
@inproceedings{Silver2005CooperativePathfinding,
  author    = {David Silver},
  title     = {Cooperative Pathfinding},
  booktitle = {Proceedings of the First Artificial Intelligence and Interactive Digital Entertainment Conference (AIIDE-2005)},
  year      = {2005},
  address   = {Marina del Rey, CA, USA},
  publisher = {AAAI Press}
}



Here’s **Cooperative A*** (CA*) as David Silver defines and uses it, plus how to wire the idea into your Unity stack.

## What CA* is (in the paper’s terms)

- **Decoupled, prioritized planning in space–time.** Plan for one agent at a time with A* on a **3D grid (x, y, t)**. Include a **wait** action so an agent can sit still. After you compute a path for an agent, you **reserve** every spacetime cell ((x,y,t)) it occupies; later agents treat these reservations as hard obstacles. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Reservation table.** Implemented as a sparse structure (the paper used a hash table keyed by ((x,y,t))) that marks occupied spacetime cells for the precise duration of occupancy. This is the “shared knowledge” of everyone’s planned routes. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Heuristic.** CA* can use **any admissible heuristic**; the base case is **Manhattan** distance on the 2D map (ignore time/other agents in the heuristic). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Limits.** Being greedy and order-sensitive, CA* is **incomplete**: some easy-looking instances can’t be solved with a fixed agent order (the paper shows a counterexample). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Performance context.** Full-depth space–time planning (CA*, HCA*) is **too slow to initialize** for real-time use on many agents; that’s why the paper moves to HCA* and then WHCA*. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    

## How the search actually runs

1. **State / graph:** nodes are ((x,y,t)); edges are unit moves N/E/S/W to ((x',y',t+1)) plus **wait** to ((x,y,t+1)). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
2. **A* loop:** standard (f=g+h).
    
    - (g) is elapsed time steps from start time (t_0) (each move = 1).
        
    - (h) is a 2D admissible estimate (e.g., Manhattan) to the goal location; time appears only in (g). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
        
3. **Reservation checks:** when expanding to a successor at time (t+1), **reject** it if ((x',y',t+1)) is **reserved** in the table. After you finish a path, **insert** all visited ((x,y,t)) into the table. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
4. **Goal handling:** once an agent reaches its goal, its later time steps at that goal are reserved too (otherwise someone can path through a parked agent). The paper later fixes long-term blocking with WHCA*, but plain CA* will happily keep the goal reserved. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    

> Subtlety: the paper specifies **cell-time** reservations, not explicit “edge” reservations. If you need to forbid **head-on swaps** (A↔B across an edge in the same tick), add a check that disallows transitions where another agent occupies the opposite cell at (t) and this cell at (t+1). (This refinement is common in follow-on work and is consistent with the paper’s spacetime model.)

## Why it helps and where it breaks

- **Helps:** avoids the constant re-planning churn of Local Repair A* by **planning once with everyone else treated as dynamic obstacles**. In congested maps this dramatically reduces oscillations and silly loops compared to LRA*. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Breaks:** agent **ordering matters**; you can plan a beautiful route for agent 1 that **prevents** any solution for agent 2. As agent counts grow, **full-depth** CA* becomes computationally heavy, motivating HCA* (better heuristic via reverse search) and **WHCA*** (windowing). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    

## Wiring CA* into your Unity stack

- **Use CA* as the reservation layer.** Think of CA* as a **time-expanded grid planner** that writes into a **ring-buffer reservation table**. Your **Flow-Field** gives global direction; **ORCA/HRVO** handles local velocity tweaking between discrete reservations.
    
- **Discretization.** Pick a **planning tick** (dt) (e.g., 0.2–0.5 s). A grid move → (t \leftarrow t+1). Your kinematic controller integrates toward the next reserved cell over that (dt).
    
- **Reservation table structure.** Sparse hash keyed by ((x,y,t \bmod H)) with **H = horizon in ticks**. Store agent id and, if you implement swap-avoidance, store **(from,to)** transition tags for (t\to t+1). The paper’s example uses a hash map over ((x,y,t)). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Heuristic source.** For CA* you can already plug in your **Flow-Field distance** (reverse Dijkstra) instead of Manhattan; the paper explicitly allows any admissible heuristic. That gets you partway toward **HCA*** behavior without extra code. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Corridors & doors.** Treat 1-cell corridors/doorways as spacetime resources: reserve the **cell** for the entire traversal window; add a small **right-hand or tie-break bias** in your successor order to reduce symmetric stand-offs.
    
- **Fairness.** Since CA* is order-sensitive, rotate the planning order per tick or per batch (the paper later advocates dynamic prioritization via **windowing** in WHCA*). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    

### Minimal CA* pseudocode (faithful to the paper’s mechanics)

```text
for agent in PriorityOrder:
  open = { start(xs,ys,t0) }
  g[start]=0; h[start]=Heuristic2D(xs,ys,goal)  # admissible
  while open not empty:
    s = pop_min_f(open)
    if (s.x, s.y) == goal and s.t >= t0: return ReconstructPath(s)
    for s' in Neighbors4(s) ∪ {(s.x,s.y,s.t+1)}:    # include WAIT
      if Reserved(s'.x, s'.y, s'.t): continue       # reservation table
      tentative = g[s] + 1
      if tentative < g[s'] :
        g[s'] = tentative
        h[s'] = Heuristic2D(s'.x, s'.y, goal)
        parent[s'] = s
        push_or_update(open, s', g[s']+h[s'])
  fail  # no path given current reservations

# after finding a path:
for (x,y,t) in path: Reserve(x,y,t, agent_id)
```

This is exactly “A* on (x,y,t) with a hash-based reservation table and a wait action,” as in the CA* section. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))

## When to stop at CA*, and when to upgrade

- **Stop at CA*** if agent counts are modest and bottlenecks are rare.
    
- **Upgrade to HCA*** when Manhattan underestimates too much; HCA* adds a **reverse, resumable A*** (RRA*) to compute better 2D goal distances on demand. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Upgrade to WHCA*** for real-time throughput: limit cooperation to a **window (w)**, slide it, and keep abstract guidance for the long tail; this spreads compute and reduces blocking at goals. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    

If you want, I can turn this into a tiny Unity-ready kernel: a ring-buffer reservation table, CA* on ((x,y,t)) using your Flow-Field for (h), and an adapter that feeds waypoints to ORCA/HRVO while honoring reservations.


Here’s the clean picture of **RRA*** (Reverse Resumable A*) and **HCA*** (Hierarchical Cooperative A*) exactly as they’re introduced in Silver’s _Cooperative Pathfinding_—plus how to wire them into your stack without summoning any mythical heuristics.

## What RRA* actually is

- **Purpose.** Give each agent a strong, _on-demand_ distance-to-goal estimate on the **abstract** map (2D grid with no time and no reservations). That estimate becomes the heuristic (h(\cdot)) for the space–time A* used in CA*/HCA*. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Reverse.** Start A* at the **goal** (G) and search **backwards** toward the agent’s origin (O). With a **consistent** heuristic (they use Manhattan), when a node (N) is **expanded** the first time, its (g(N)) is the **optimal** distance from (N) to (G). That’s the number you want for (h(N)) later. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Resumable.** You **don’t** precompute a full pattern database. You keep RRA*’s **Open** and **Closed** across queries. When you need the abstract distance for a cell (N), check if it’s already in **Closed**; if not, **resume** the same backward A* until (N) is expanded, then cache (g(N)). Pseudocode is given in the paper (“Algorithm 1: Reverse Resumable A*”). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Tie-breaking trick.** To make the backward search line up with how forward A* would break ties, **reverse the successor ordering** (a “left fork” forward becomes a “right fork” backward). This helps RRA* pre-expand exactly the cells your forward search will soon ask about. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Intuition.** As agents get pushed off the shortest route by others, you’ll query new cells; RRA* then grows **concentric rings** around the original shortest path until those cells are included. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    

> TL;DR: RRA* = one reverse A* per agent, **paused and resumed** forever, that answers “what’s the perfect 2D distance from here to my goal?” with cached optimal values. It’s the abstract oracle HCA*/WHCA* use for (h).

## What HCA* actually is

- **Definition.** “HCA* is just like CA* with a more sophisticated heuristic,” i.e., you still plan in **(x,y,t)** with a shared **reservation table**, but the heuristic (h) is **RRA***’s abstract distance rather than plain Manhattan. The “hierarchy” here is a **single** abstraction layer: drop time and reservations → 2D grid. This is **admissible and consistent**. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **How it plugs in.** When CA* expands a spacetime node ((x,y,t)), it asks RRA*: “what’s the 2D distance from ((x,y)) to (G)?” If RRA* has it, return immediately; otherwise RRA* resumes until that ((x,y)) shows up in **Closed**, then returns (g). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Why it’s faster.** The forward search _never_ wastes time proving 2D geography; it uses exact abstract distances, and only does expensive reasoning about other agents **nearby in time** (via the reservations it sees while expanding). That’s why HCA* significantly trims expansions compared to CA*. The paper then **windows** this idea (WHCA*) for real-time operation, but HCA* itself is simply CA* + RRA*. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    

## Key mechanics (paper-faithful)

- **RRA*** setup & calls (abstract level): initialize once per agent at (G); cache **Open/Closed**; answer **ABSTRACTDIST(N,G)** by lookup or resume-until-expanded (Algorithm 1). Manhattan is the stated heuristic. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **HCA*** planning (base level): run A* in **(x,y,t)** with **wait** moves; reject successors that hit the **reservation** table; use **ABSTRACTDIST(x,y,G)** as (h). Same CA* mechanics, better (h). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Successor ordering alignment:** reverse successor order in RRA* to mirror forward tie-breaks. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    

## How this slots into your Unity stack

- **Swap RRA*** with your **Flow-Field** where convenient. Your reverse Dijkstra / multi-source BFS is literally a **precomputed abstract distance map**. If goals move or maps change, you can **resume** a reverse Dijkstra or recompute a patch—functionally the same role as RRA*’s resumability, just with uniform costs. The paper’s guarantee—that an expanded node in a consistent A* gives the true distance—matches the guarantee that your flow field stores exact grid distances. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Per-agent caches.** Paper recommends each agent store its own RRA* **Open/Closed** and even re-use them across WHCA* windows; if an agent deviates far, you pay extra expansions, but reuse usually wins. If you’re using a shared **Flow-Field**, you can centralize distance storage and skip per-agent caches entirely. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Reservation + ORCA/HRVO.** HCA* still plans in spacetime and writes the **reservation** table. ORCA/HRVO can then do local velocity tweezers **within** the current plan horizon while respecting reserved cells/times. If you adopt WHCA* later, the paper’s trick is to add a **terminal edge** at depth (w) with cost = **ABSTRACTDIST**—exactly your flow-field lookup—so the cooperative search only runs for (w) steps. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    
- **Practical knobs.** Keep **consistent tie-breaking**, maintain a **ring-buffer** reservation table keyed by ((x,y,t \bmod H)), and rotate agent planning order for fairness (HCA*/WHCA* motivation). ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    

## Tiny, paper-accurate mental model

1. **RRA*** answers “exact 2D distance to (G)” for any cell, by reverse A* you can pause/resume, caching results. 2) **HCA*** is **CA*** that uses those exact distances as (h), so your space–time search spends effort only where other agents actually matter. 3) If you later **window** it (WHCA*), you cap cooperation to (w) steps and splice in the abstract distance via a terminal edge—the neat optimization that makes real-time multi-agent play nice. ([cdn.aaai.org](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf "Cooperative Pathfinding"))
    

If you want to go from “paper to pixels,” the next natural move is to replace RRA* with your **Flow-Field** in code, keep the **reservation** table and forward A*, and log how (h) strength reduces expansions versus plain Manhattan.


Here’s the short, no-magic tour of **RRA***’s **Open**/**Closed** sets and how the pseudocode works, with a tiny worked example.

---

## What “Open” and “Closed” mean in RRA*

- **Open** = the frontier (a priority queue by (f=g+h)). It holds cells we’ve _discovered_ but not yet fully processed. In **RRA*** we start from the **goal** and grow backward.
    
- **Closed** = cells we’ve _finished_. When a cell enters **Closed**, its stored (g) is the **exact** shortest 2D grid distance (in steps) from that cell to the goal (because A* with a consistent heuristic finalizes optimal (g) on expansion).
    

**Resumable**: you **keep** Open and Closed between queries. When you later need the distance for a new cell, you just **resume** expanding until that cell is popped and moved to Closed (or you prove it unreachable). That’s the whole RRA* trick: one reverse search, paused and resumed, caching answers.

Heuristic (h): typically **Manhattan** distance (or (0) for pure Dijkstra). It must be **consistent** so that “first time closed = optimal.”

---

## Pseudocode (annotated)

```text
# Initialize once per agent & goal
InitializeRRA(goal G):
  Open  := priority queue ordered by f = g + h
  Closed:= empty set
  g[G]  := 0
  push G into Open with f = g[G] + h(G)  # h(G) can be 0

# Ask for the abstract distance-to-goal of any cell N
AbstractDist(N):
  if N in Closed:
    return g[N]             # already cached: exact distance

  # otherwise, resume the reverse A* until N is closed (or search exhausts)
  while Open not empty:
    u := pop_min_f(Open)    # best frontier state by f
    add u to Closed         # g[u] is now exact distance to goal

    if u == N:
      return g[u]           # done: we just finalized N

    for each neighbor v of u (N/E/S/W) that is not an obstacle:
      tentative = g[u] + 1
      if v not in Closed and (v not in Open or tentative < g[v]):
        g[v] = tentative
        f[v] = g[v] + h(v)  # e.g., Manhattan(v, some anchor), or just 0
        push_or_decrease_key(Open, v, f[v])

  return ∞  # unreachable (no path from N to goal)
```

Notes:

- **Keep** `Open`, `Closed`, and `g[·]` across calls to `AbstractDist`.
    
- If you want RRA* expansions to “line up” with your forward planner’s tie-breaks, reverse the neighbor order in the reverse search (tiny but helpful).
    

---

## Tiny worked example

**Grid:** 5×5, 4-connected moves, one obstacle at ((3,2)).  
**Goal (G)** at ((4,2)).  
We’ll first query ((2,2)), then later ((0,2)).  
Coordinates shown as ((x,y)) with (x) → right, (y) → down.

```
y=0   .  .  .  .  .
y=1   .  .  .  .  .
y=2   .  .  .# .G     (# is obstacle at (3,2); G is (4,2))
y=3   .  .  .  .  .
y=4   .  .  .  .  .
       0  1  2  3  4  (x)
```

### First query: `AbstractDist((2,2))`

1. **Init**: `Open={(4,2)}` with `g=0`, `Closed=∅`.
    
2. **Expand (4,2)** → neighbors: ((4,1)), ((4,3)). ((3,2)) is blocked.  
    Push them with `g=1`. `Closed={(4,2)}`.
    
3. **Expand (4,1)** (ties vs (4,3) broken arbitrarily): neighbors ((3,1)), ((4,0)), ((4,2)).  
    Push ((3,1)) and ((4,0)) with `g=2`.
    
4. **Expand (4,3)** → neighbors ((3,3)), ((4,4)) with `g=2`.
    
5. **Expand (3,1)** → neighbors include ((2,1)) with `g=3`.
    
6. **Expand (2,1)** → neighbors include **((2,2))** with `g=4`.
    
7. **Expand (2,2)** pops from Open; we add it to **Closed** and **return `g=4`**.
    

So `AbstractDist((2,2)) = 4` because the direct route via ((3,2)) is blocked and you must detour around.

At this point, **Closed** contains a “diamond” of cells around (G) (all with exact distances), and **Open** still holds a ring of frontier cells we haven’t expanded yet.

### Second query (later): `AbstractDist((0,2))`

We **resume** the same search—no reset.

The reverse wave continues around the obstacle:

- From earlier expansions we will reach ((1,1)) and ((0,1)) with `g=5`, then **((0,2))** with `g=6`.
    

When ((0,2)) is popped and closed, we return **`6`**.  
**No work was wasted**: everything done to answer the first query is reused.

---

## Why this matters for your stack

- In **HCA*** or **WHCA***, your space–time planner’s heuristic (h(x,y,t)) is simply **`AbstractDist((x,y))`** from RRA*. Because Closed stores **exact** 2D distances, the forward planner doesn’t waste effort rediscovering static map geometry.
    
- If your world has uniform costs, a **reverse Dijkstra flow-field** is just RRA* with (h\equiv 0) and **multi-source** at all goals—drop-in compatible with your **Flow-Field** global layer.
    
- Keep the **Open/Closed** per agent+goal and reuse them across short planning windows; you only pay for new cells your forward search actually touches.
    

If you’d like, I can translate this into compact C# that shares a single reverse distance map (flow-field) across agents and uses a ring-buffered reservation table for your short-horizon cooperation.


Let’s unwrap **WHCA***—_Windowed Hierarchical Cooperative A*_—and tie every moving part back to how Silver structures it in the cooperative pathfinding paper, then map it to your Unity kernel.

---

## What WHCA* is in one breath

It’s **HCA*** (A* in space–time with a shared **reservation** table and an **RRA*** abstract-distance heuristic) but run only inside a **short time window** of length (w) steps. You **replan periodically** (sliding the window), which (a) keeps compute bounded and (b) lets priorities rotate so you don’t doom late-planned agents.

Think: “cooperate **locally in time**; lean on the **abstract distance** (RRA* / Flow-Field) to stand in for the far future.”

---

## The three core ideas

### 1) Sliding time window (length (w))

- Each planning cycle starts at the current tick (t_0).
    
- You run A* on ((x,y,t)) **only** for (t \in [t_0, t_0+w]).
    
- Within this band you enforce **reservations** strictly (no two agents may occupy the same ((x,y,t)), and you typically forbid edge swaps).
    
- After planning, you **execute only the first (\Delta) steps** (often (\Delta = \lfloor w/2 \rfloor)), advance time, and **replan** with a fresh window.  
    This keeps the plan pliable under new congestion.
    

### 2) Terminal edge at the window boundary

- Truncating the search at depth (w) would be myopic without a lookahead.
    
- WHCA* adds a **virtual edge** from any frontier node ((x,y,t_0+w)) to “Done” with cost = **abstract distance** from ((x,y)) to the goal (via **RRA***, or in your stack, your **Flow-Field** distance).
    
- A* therefore prefers partial paths whose tails align with the globally good route—even though it isn’t explicitly planning those tail steps yet.
    

### 3) Persistent cooperation (even after arriving)

- Agents that reach their goals don’t just “park and forget”; they **keep reserving** their presence inside the window during replans so they don’t vanish from others’ view.
    
- This avoids post-arrival blocking and silly cycles near stations.
    

---

## WHCA* loop (paper-faithful, implementation-ready)

```text
Given: window length w, execute stride Δ (e.g., Δ = w/2)
State: reservation_table keyed by (x,y,t mod w_ring), where w_ring ≥ w + Δ
For each agent i: keep last planned path π_i and (optionally) its RRA* cache

While simulation runs at time t0:
  # 1) Cancel & rotate
  for agents i in a rotating priority order:
    remove reservations of i for times ≥ t0
    π_i ← PLAN_WINDOWED(i, t0, w, reservation_table)
    add π_i’s (x,y,t) into reservation_table

  # 2) Execute
  advance all agents along their π_i by Δ steps in continuous time
  t0 ← t0 + Δ
```

**PLAN_WINDOWED(i, t0, w, R):**

- Graph: nodes are ((x,y,t)), (t\in[t_0, t_0+w]); actions: 4-neighbors + **WAIT**.
    
- Reservation check: reject successor if ((x',y',t+1)) is in (R).
    
- Heuristic: (h(x,y,t) = \textbf{AbstractDist}(x,y)) from **RRA*** (or your **Flow-Field**).
    
- Terminal edge: when generating from any node at (t_0+w), allow a transition to a terminal node with cost (h(x,y,t_0+w)).
    
- Goal test: if you reach the physical goal before (t_0+w), you may still extend **WAITs** to keep it reserved.
    
- Failure fallback: if no plan, prefer a bounded **WAIT** plan (reserve current cell) so others can plan around you.
    

---

## Worked micro-example (two agents in a 1-cell corridor)

**Map:** … A — c — B … (single narrow cell **c** between rooms)  
**Window:** (w = 6). **Stride:** (\Delta = 3). Both start at (t_0=0).

1. **First planning cycle (t=0):**
    
    - **Agent A** plans first; it books c at (t=2) (moving: step, step, **c**).  
        The **terminal edge** makes A prefer passing through **c** early because RRA*/Flow-Field says the shortest tail sits beyond c.
        
    - **Agent B** plans second; it sees **c@t=2 reserved**, so its best inside-window plan is to **WAIT** until c frees (or detour if possible). It reserves waits at its side.
        
2. **Execute (\Delta=3) steps:** A crosses **c**; B has waited.
    
3. **Second planning cycle (t=3):**
    
    - Reservations from A beyond (t=3) are removed before replanning; any leftovers in the ring buffer roll.
        
    - Now **B** plans with priority first (rotated); it books **c@t=4 or 5**, passes through, while A plans the tail beyond the corridor.
        

**Outcome:** They **take turns** without deadlock, and you never planned farther than six steps. The **terminal edge** kept each within-window plan “aimed” toward the real goal.

---

## How to pick (w), (\Delta), and the ring buffer size

- Make (w) **just larger** than the time to clear your **longest single-lane bottleneck** at nominal speed.  
    Rule of thumb: (w \ge \text{bottleneck length in cells} + 1) for one agent; add slack for two-way flow.
    
- Use (\Delta \approx w/2). Too small → churn; too large → you react too slowly to new congestion.
    
- The reservation **ring** should cover at least (w + \Delta) so reservations survived from the last cycle don’t collide with index wraparound.
    

---

## Why WHCA* helps (vs CA*/HCA*)

- **Bounded compute:** you never plan arbitrarily deep into time; per-cycle expansions are capped by (w).
    
- **Fresh priorities:** by replanning and rotating order each cycle, you reduce the “I planned last, I suffer forever” problem of CA*.
    
- **Global guidance without global planning:** the **terminal edge** funnels windowed plans along the **Flow-Field/RRA*** backbone.
    

---

## Practical Unity hooks

- **Heuristic source:** drop **RRA*** in favor of your **Flow-Field** distances for the terminal cost and (h). If multiple goals, use **multi-source** reverse Dijkstra so any goal works out of the box.
    
- **Reservation table:** implement as a **ring buffer** `occ[(x,y,(t mod W))] → agentId`. Add **edge reservations** `(u→v,t)` to forbid head-on swaps.
    
- **Replanning cadence:** every (\Delta) ticks, `RemoveMyFutureReservations(); PlanWindowed(); AddMyNewReservations();`.
    
- **Numerics:** keep **deterministic tie-breaks**; add tiny **right-hand bias** in neighbor order to break symmetry in hallways; jitter only as a last resort.
    
- **Interop with ORCA/HRVO:** treat each planned cell-at-time as a soft waypoint; **ORCA** handles continuous velocities within the current (\Delta)-step slice, but must **respect “no-go at time t”** for reserved cells. Near doors, you can set ORCA priorities to reflect whose reservation for the chokepoint is earlier.
    

---

## Common footguns (and quick fixes)

- **Window too short:** agents “ping-pong” at corridor mouths. Increase (w) or add a **door token** (reserve the entire corridor segment once you enter).
    
- **Parking on goals:** keep **WAIT** reservations at goals inside the window; continue to replan so others see you.
    
- **Starvation:** if one side always plans first, rotate the agent ordering each cycle or randomize within tiers.
    

---

## Minimal WHCA* planning skeleton (C#-ish pseudocode)

```csharp
Path PlanWindowed(Agent a, int t0, int w, Reservations R) {
  var open = new MinPQ<State>(ByF);
  var g = new Dictionary<State, int>();
  var parent = new Dictionary<State, State>();

  State s0 = (a.x, a.y, t0);
  g[s0] = 0;
  open.Push(s0, f: 0 + H(a.x, a.y));  // H = Flow-Field distance

  while (open.Any()) {
    var s = open.PopMin();  // (x,y,t)
    if (IsGoal(a, s.x, s.y)) return ReconstructAndTruncate(s, w);

    foreach (var s2 in Neigh4Wait(s)) {
      if (s2.t > t0 + w) {
        // terminal edge to Done, cost = H at boundary
        TryRelaxDone(s, g[s] + H(s.x, s.y), parent);
        continue;
      }
      if (R.IsReserved(s2.x, s2.y, s2.t)) continue;
      if (EdgeSwapForbidden(R, s, s2)) continue;

      int tentative = g[s] + 1;
      if (!g.ContainsKey(s2) || tentative < g[s2]) {
        g[s2] = tentative;
        parent[s2] = s;
        open.PushOrDecrease(s2, f: g[s2] + H(s2.x, s2.y));
      }
    }
  }
  return MakeWaitPlan(a, t0, w);  // safe fallback
}
```

---

If you want to see it breathe, the next natural step is a micro-benchmark: vary (w) across a 1-cell corridor with two-way traffic and log **gridlock count**, **throughput**, and **TTC p5** while using your **Flow-Field + ORCA + WHCA*** combo. That plot will tell you exactly where (w) stops buying you safety and starts costing you latency.



Here’s the **brief, punchy** picture of the _Cooperative Pathfinding_ experiments (Silver, 2005):

- **Setup.** Ten random **32×32** 4-connected grids with ~**20%** obstacles; unique start/goal pairs; agents move in lockstep turns; success if goal reached within **100** steps. Methods compared: **LRA*** (local repair), **CA***, **HCA*** (CA* + RRA* heuristic), and **WHCA*** (windowed HCA* with (w\in{8,16})).
    
- **Success rate.** LRA* tanks as density rises (frequent deadlocks/oscillations). **WHCA*(w=16)** stays high even at **~100 agents** (failures only a few percent).
    
- **Path quality.** Relative to the “no-other-agents” lower bound: **CA*/HCA*** hover around **~10–25%** longer; **LRA*** can blow up to **>2×** at high density. **WHCA*** tracks HCA* closely.
    
- **Stability (cycles/oscillations).** **LRA*** shows order-of-magnitude more cycles. **WHCA*** keeps cycle counts low (≈1–2 per agent at high load).
    
- **Runtime.** Full-horizon **CA*/HCA*** are too slow to initialize for many agents. **WHCA*(w≈16)** keeps **init < ~100 ms** and **per-turn total ≲ ~50 ms** for ~100 agents (≈ **0.5–0.6 ms/agent**), enabling interactive rates.
    
- **Takeaway.** **Windowing + strong abstract heuristic (RRA*)** delivers near-CA* path quality with **real-time** throughput and far fewer deadlocks than LRA*. It also avoids goal-blocking by keeping arrived agents “visible” inside the planning window.
    

**What to borrow for your stack:** use **WHCA*** with **w≈8–16**, replan every **Δ≈w/2**, keep a **ring-buffer reservation** table, and feed the terminal cost/heuristic from your **Flow-Field**. ORCA/HRVO then just handles the micro-wiggles between reserved cells.