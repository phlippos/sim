
You can think of **ClearPath** as “pick the fastest velocity that’s _just outside_ everyone else’s danger cones for the next ΔT seconds.” The paper takes the classic **velocity obstacle** idea, trims it to a **finite horizon** (so it isn’t overly paranoid), adds a small **pass-on-the-same-side** rule to avoid mirror dances, and then solves a tiny optimization: stay as close as possible to your desired velocity while satisfying all those constraints.

---

## Intuition first (picture it in velocity space)

- Each neighbor carves out a **cone of “don’t go this way” velocities** for you in velocity space. In VO/RVO, this cone is centered on the **relative velocity** and has apex at ((v_A+v_B)/2) so both agents share avoidance (that’s the “reciprocal” part). If your desired velocity (v_{\text{des}}) lies inside any neighbor’s cone, you’d collide if you kept it. Step outside the cones and you’re safe.
    
- ClearPath **truncates** each cone to only care about the next **ΔT seconds** (finite-horizon FVO). That makes the “forbidden region” smaller and more realistic for dense crowds: you only avoid collisions that could happen soon. The truncation boundary is a curve (\gamma_{AB}(v)); in practice they use a conservative line (\Gamma_{AB}(v)) to keep it fast.
    
- One more safety belt: force agents to **pass on the same side** of the cone bisector (a simple sign test), which kills oscillations from perfect symmetry.
    
- Then each agent solves: **“Find the velocity closest to (v_{\text{des}}) that satisfies all these constraints.”** If (v_{\text{des}}) happens to be inside the forbidden region, the math says the answer must sit on one of the **boundary edges** of those regions, so you only need to look along the edges. If no solution exists, **halve ΔT** and try again.
    

---

## The math (Section 3.2 boiled down)

1. **Distance operator and classic VO/RVO.**  
    Let (\phi(v,p,\mu) = (v-p)\cdot \mu) be the signed distance of a velocity (v) from point (p) along direction (\mu). The **VO** for agent (A) against (B) is the cone where both side inequalities hold; **RVO** shifts the apex from (v_B) to ((v_A+v_B)/2).
    
2. **FVO (finite-horizon) constraints — four constraints total per neighbor.**  
    Left/right cone sides (RVO-style):  
    [  
    \textbf{FVOL}_{A}^{B}(v)=\phi!\left(v,\tfrac{v_A+v_B}{2},,p_{AB,\text{left}}^{\perp}\right)\ge 0,\quad  
    \textbf{FVOR}_{A}^{B}(v)=\phi!\left(v,\tfrac{v_A+v_B}{2},,p_{AB,\text{right}}^{\perp}\right)\ge 0.  
    ]  
    Finite-horizon truncation (Type-I): approximate the time-cap curve (\gamma_{AB}(v)) by a line (\Gamma_{AB}(v)) to exclude velocities that would collide **within** ΔT:  
    [  
    \textbf{FVOT}_{A}^{B}(v):\quad \Gamma_{AB}(v)=\lambda!\Big(M-\hat p_{AB}^{\perp},\eta,; p_{AB}^{\perp}\Big),\ \text{with}\  
    \eta=\tan!\Big(\sin^{-1}\tfrac{r_A+r_B}{\lVert p_{AB}\rVert}\Big)\big(\lVert p_{AB}\rVert-(r_A+r_B)\big),\  
    M=\big(\lVert p_{AB}\rVert-(r_A+r_B)\big)\hat p_{AB}+\tfrac{v_A+v_B}{2}.  
    ]  
    Consistent orientation (Type-II): a side-of-bisector sign test keeps both agents on the same side:  
    [  
    \textbf{FVOC}_{A}^{B}(v)=\big(\phi(v,\tfrac{v_A+v_B}{2},,\phi(v_A,v_B,p_{AB}^{\perp}),p_{AB}^{\perp})\big)\ge 0.  
    ]  
    These four together define the **FVO** per neighbor. Any velocity satisfying _all_ neighbors’ FVO constraints is safe for the next ΔT.
    
3. **The optimization.**  
    Let (B_1,\dots,B_N) be the (N) nearest neighbors of (A). Solve  
    [  
    \min_{v_{\text{new}}};|v_{\text{new}}-v^{\text{des}}_A|^2\quad\text{s.t.}\quad  
    \textbf{FVOL}_A^{B_j}(v_{\text{new}})\ge 0,\  
    \textbf{FVOR}_A^{B_j}(v_{\text{new}})\ge 0,\  
    \textbf{FVOT}_A^{B_j}(v_{\text{new}})\ge 0,\  
    \textbf{FVOC}_A^{B_j}(v_{\text{new}})\ge 0\ \ \forall j.  
    ]  
    If (v^{\text{des}}_A) lies inside the **PCR** (union of neighbors’ FVOs), the optimal (v_{\text{new}}) lies on the **boundary edges (BE)** of the FVOs, so you only need to search those edges.
    
4. **Guarantee and fallback.**  
    If every agent finds a feasible solution, all motions are collision-free for the next ΔT (Theorem 1). If infeasible, **halve ΔT** and rebuild constraints until feasible (ClearPath-1). A looser variant drops the orientation constraint (ClearPath-2) and adds a “collision-resolution cone” for agents already colliding.
    

---

## Worked **Section 3.2** example (two agents, numbers)

Consider two same-size AMRs in a corridor.

- Positions and sizes: (p_A=(0,0)), (p_B=(2,0)), radii (r_A=r_B=0.5) m → (r_A+r_B=1) m, (\lVert p_{AB}\rVert=\lVert p_B-p_A\rVert=2) m.
    
- Velocities now: (v_A=(1,0)) m/s, (v_B=(-1,0)) m/s.
    
- Desired velocity for (A): (v^{\text{des}}_A=(1,0)) m/s (say, from your **Flow-Field**); horizon (\Delta T=1) s.
    

**Step 1 — RVO cone:** apex at (\tfrac{v_A+v_B}{2}=\tfrac{(1,0)+(-1,0)}{2}=(0,0)). The left/right sides are defined by the perpendiculars to the line from (A) to (B); call them (p_{AB,\text{left}}^{\perp}) and (p_{AB,\text{right}}^{\perp}). Inside those two half-planes is the classic RVO cone.

**Step 2 — Finite-horizon truncation (Type-I):**  
Compute the truncation parameters:  
[  
\eta=\tan!\Big(\sin^{-1}\tfrac{1}{2}\Big)\big(2-1\big)=\tan(30^\circ)\cdot 1\approx 0.577,\quad  
M=\big(2-1\big)\hat p_{AB}+\tfrac{v_A+v_B}{2}=(1,0).  
]  
The linear cap (\Gamma_{AB}(v)) built from (M) and (\eta) slices off the far end of the cone, forbidding only velocities that would cause collision **within 1 s**. Geometrically, your feasible region is “everything outside the cone and before that cap.”

**Step 3 — Orientation (Type-II):**  
Since both are heading toward each other, the orientation constraint forces both to pick velocities on the **same side** of the cone bisector—e.g., both pass slightly **left**. That prevents the left-right-left jitter.

**Step 4 — Optimization:**  
Check if (v^{\text{des}}_A=(1,0)) is inside the truncated/side-consistent region (PCR). With these numbers and ΔT=1 s, it typically is inside (head-on). By **Lemma 1**, the best admissible velocity is on a boundary edge (BE) of the FVO. So project (v^{\text{des}}_A) onto the nearest admissible BE on the chosen side—this gives (v_{\text{new}}) as the smallest-change escape. If nothing is feasible, try **ΔT → ΔT/2 = 0.5** s and rebuild.

**Step 5 — Why this works:**  
Because every agent does the same thing and the FVOs already include reciprocity and a time cap, any feasible solution across all agents is **guaranteed collision-free for the next ΔT**. Then you recompute next frame and keep gliding.

---

## How the code actually finds the answer (the boundary trick)

Rather than solving a general quadratic program every frame, ClearPath enumerates the **Boundary Edges (BE)** from all neighbors’ FVOs, computes their **intersections**, and labels segments/points **Inside/Outside**. Thanks to the lemma, if (v_{\text{des}}) is inside PCR, the minimizer lies on **BE**; so it picks the **closest Outside** boundary point to (v_{\text{des}}). That yields (v_{\text{new}}) without heavy optimization.

---

### TL;DR for your Unity stack

1. From your **Flow-Field**, get (v_{\text{des}}).
    
2. For each neighbor, build the four FVO constraints (two sides + finite-horizon cap + orientation).
    
3. If (v_{\text{des}}) violates any, slide to the **nearest boundary** point outside PCR; if nothing fits, **halve ΔT** and retry.
    
4. Step the sim; repeat next frame.
    

If you want, we can plug in your actual AMR radii, speeds, and a ΔT you’re considering (e.g., 0.5–1.0 s) and work through a fully numeric step, including a projected (v_{\text{new}}) on a specific boundary edge.



Here’s the **constraint set** in ClearPath, stripped to its bones—what each piece _means_ in velocity space, how it’s built, and why the combo keeps agents apart.

**1) Side constraints (left/right edges of the cone):**  
Each neighbor gives you a classic **RVO** cone in velocity space. ClearPath keeps those two **half-plane** tests—the “left” and “right” sides—so your chosen velocity sits **outside** the cone. Intuition: if your relative velocity points into the wedge, you’re on a collision course; if it lives outside, you’re peeling away. Mathematically they use a simple signed-distance operator (\phi(v, p, \mu)) and require the two inequalities to be non-negative; apex is at ((v_A+v_B)/2) (the reciprocal split).

**2) Finite-horizon truncation (ΔT cap):**  
RVO cones are “forever-horizons.” ClearPath slices each cone with a **finite time window (\Delta T)** so you only forbid velocities that would collide **within** the next (\Delta T) seconds. The true cap is a curve (\gamma_{AB}(v)); for speed they use a conservative **line (\Gamma_{AB}(v))** built from parameters (M) and (\eta). Intuition: you aren’t planning your grandkids’ collisions—just the next beat—so the forbidden region shrinks to what matters _now_. This keeps feasible space from collapsing in dense scenes.

**3) Orientation constraint (pass on the same side):**  
To kill “reciprocal dances,” both agents are forced to pass on the **same side of the cone bisector**, chosen consistently with their current motion. It’s a one-bit rule: left or right, but together. Intuition: symmetry is the enemy of decisiveness; this breaks mirror flips without randomness and is **conservative** (it won’t introduce collisions).

**4) Why this works—put together:**  
Per neighbor you have **four constraints**: left, right, finite-time cap, and orientation. The allowed velocities are those that satisfy **all neighbors’** constraints. If such a velocity exists, the paper states **any feasible solution guarantees collision avoidance (for that (\Delta T) interval)**—because you’ve stayed outside every neighbor’s truncated collision set and done so in a way that avoids oscillatory “who goes which side” indecision. Next frame, you rebuild constraints and repeat.

If you’re wiring this into your Unity stack, the mental model is tidy: **cones say “not that way,” the ΔT cap says “not that way _yet_,” and the orientation rule says “we’ll both pass _this_ way.”**

![[Pasted image 20251029140014.png]]
Here’s what **Sections 3.3 and 3.4** are doing, in plain terms with just enough math to be useful.

# 3.3 — ClearPath-1: “Guarantee first, shrink the window if needed”

**Goal.** Pick a velocity for each agent that’s guaranteed to be collision-free over the next **ΔT** seconds. The paper proves: **if every agent finds a feasible solution, then nobody collides during that ΔT interval** (their Theorem 1).

**How it works.**

1. Build per-neighbor **FVO** constraints (the two cone sides + the finite-horizon cap + the same-side orientation rule). Solve  
    (\min|v_{\text{new}}-v_{\text{des}}|^2) subject to all FVO constraints from the (N) nearest neighbors. If feasible → you have a ΔT-safe velocity.
    
2. **If infeasible**, don’t give up—**halve the horizon** and try again: (\Delta T \leftarrow \Delta T/2). Repeat until a feasible set appears. Intuition: shorter time windows are less conservative, so the forbidden region shrinks, making a safe velocity more likely to exist.
    

**Why this gives a guarantee.**  
Feasibility means your velocity lies **outside** every neighbor’s ΔT-truncated collision set and respects the consistent-side rule. With everyone doing the same, there’s no pair that will intersect within the next ΔT—hence the collision-free guarantee for that interval. Then you recompute next tick.

**A practical bonus.**  
They also show a geometric shortcut: if (v_{\text{des}}) lies inside the **PCR** (union of neighbors’ FVOs), the best admissible (v_{\text{new}}) must sit on the **Boundary Edges (BE)** of those FVOs—so the solver only needs to search those edges and their intersections. That keeps the per-step computation tractable.

---

# 3.4 — ClearPath-2: “Relax the rule, add a fix-up if collisions happen”

**Why change anything?**  
ClearPath-1 can force ΔT to become **very small** before feasibility appears, and the **orientation constraint** (the “we all pass on the same side” rule) can be too restrictive in cramped scenes.

**Two tweaks.**

1. **Drop the orientation constraint** (keep only the Type-I finite-horizon constraints + the two cone sides). Now each neighbor contributes **3** constraints instead of 4, so the aggregate is **3N** constraints. This enlarges the admissible set, making feasibility easier. Trade-off: you lose that built-in anti-oscillation bias.
    
2. **If agents are already colliding, add a “collision-resolution cone.”**  
    Set the preferred velocity of colliding agents to **zero** and impose an extra constraint that pushes them out of overlap **in one step**. Construct it by intersecting:  
    • the agent’s **reachable-in-one-step** speed ball (radius (a_{\max},\Delta T)) and  
    • the **Minkowski difference** region (B\oplus(-A)) (the overlap you must escape).  
    Velocities inside both are “can move but won’t separate”; the escape region (inside the speed ball but **outside** the Minkowski difference) is conservatively approximated by a **cone** and used as an extra constraint. This makes colliding agents pick the smallest-magnitude separating velocity and damps oscillations.
    

**Why this works.**

- Removing the orientation constraint **reduces conservatism**, so feasibility appears sooner without driving ΔT to tiny values.
    
- The resolution cone ensures that, when overlap exists, the chosen velocity points **out of penetration** and is dynamically reachable in one step, avoiding “stuck while colliding” cases. Combined with (v_{\text{des}}=0) for those agents, you get decisive separation with minimal jitter.
    

---

## Mental model

- **3.3 (ClearPath-1):** keep all four constraints; **shrink ΔT** until a feasible, ΔT-guaranteed solution exists. Simple, conservative, and provably safe over ΔT.
    
- **3.4 (ClearPath-2):** drop the same-side rule to enlarge the feasible set (3N constraints) and **add a resolution cone** for agents that are already in contact; set their (v_{\text{des}}=0) so they pick the smallest separating move. Faster feasibility, with a targeted fix for actual overlaps.
    

If you want, I can sketch pseudo-steps for both variants side-by-side so you can drop them into your Unity local-avoidance module.


Here’s **Section 3.5 (ClearPath Implementation)** in plain speak, plus why each step exists.

**Big picture.** We want the velocity closest to (v_{\text{des}}) that’s _outside_ the potentially colliding region (**PCR**), which is the union of all neighbors’ finite-horizon velocity obstacles. ClearPath exploits a geometric fact: if (v_{\text{des}}) lies inside PCR, the best safe choice sits on a **Boundary Edge (BE)** of that region, so we only need to search along those edges, not the whole plane.

**How the algorithm runs (per agent):**

- **Step 0 — Get neighbors & build edges.** Query a KD-tree for the (N) nearest neighbors and build their **FVO** constraints; from these constraints, collect all **BE** segments. Intuition: only nearby agents matter; edges of the forbidden shapes are where optimal “just-safe” moves live.
    
- **Step 1 — Normals for segments.** Compute a normal for each BE segment. Intuition: later distance tests and “inside/outside” checks need consistent local orientation.
    
- **Step 2 — Intersections.** For every BE segment, compute its intersection points with all the other BE segments. These become candidate “turning points” on the boundary. Intuition: optimal boundary points occur at either segment interiors or segment intersections; enumerate them now to avoid missing a better edge.
    
- **Step 3 — Classify points.** Tag each intersection point as **Inside** or **Outside** the **PCR** (the union of neighbors’ FVOs). Intuition: we only want boundary pieces that lie **outside** PCR—they’re feasible.
    
- **Step 4 — Order along each segment.** Along every BE segment, sort its intersection points by distance from a chosen endpoint (X_0). Intuition: with a consistent order you can label the _subsegments_ between consecutive points efficiently.
    
- **Step 5 — Label subsegments (use Lemma 2).** Use a simple rule to mark each _subsegment_ as **Outside** or **Inside** the PCR: the first subsegment is Outside **iff** both ends are Outside; subsequent subsegments are Outside **iff** both ends are Outside **and** the previous subsegment was Inside. Then, among all **Outside** subsegments, keep the point **closest to (v_{\text{des}})**—that’s your new velocity. Intuition: this turns a gnarly nonconvex boundary into a linear walk with a local toggling rule; picking the closest Outside point ensures minimal deviation from your goal.
    
- **Step 6 — If kineodynamics reject it, relax the farthest neighbor.** If the chosen velocity fails speed/accel bounds, drop the **furthest** neighbor’s FVO and recompute. Intuition: distant agents contributed the least to immediate risk; removing them widens feasibility without sacrificing near-term safety.
    
- **Cost bound.** With (M) total BE intersections, single-agent time is (O!\big(N(N+M)\big)). Intuition: you pay for building pairwise intersections and classifying them, but it scales with local density, not global agent count.
    

**Why this works (intuition + lemma).**  
Because the optimum (if (v_{\text{des}}) is inside PCR) must lie **on** the boundary, you never need to search the interior of the forbidden union; you only explore its _edges_ and their intersections, then pick the nearest feasible point. The inside/outside toggling rule (Lemma 2) lets you mark which stretches of those edges are actually usable without expensive global set ops. Net effect: a fast, local, “hug-the-boundary” escape that minimally perturbs your **Flow-Field** direction while staying collision-free over the chosen horizon.

If you want to wire this into Unity, this step order maps almost 1-to-1 to a per-agent update: neighbor query → build FVO edges → intersect → classify → choose nearest Outside → clamp to speed/accel → optional relax–recompute loop.


Here’s **Section 4 (P-ClearPath: Parallel Collision Avoidance)** unpacked—the what, the how, and the “why it works” in practice.

## What Section 4 is about

ClearPath’s per-agent solver is turned into a **data-parallel** engine that runs many agents at once using SIMD (Single Instruction, Multiple Data). This parallelization applies to both algorithmic variants (ClearPath-1 and -2).

ClearPath already works **per agent**: for each agent you fetch neighbors, build truncated-cone constraints (FVO), and pick the nearest safe velocity. Section 4 asks: how do we do a lot of those agent computations **in parallel** on modern CPUs/many-core chips? Two flavors of **data-level parallelism (DLP)** are considered.

## Two DLP options (and why only one really scales)

1. **Intra-agent SIMD (don’t do this if you can avoid it).**  
    Vectorize _within_ one agent (e.g., update X and Y together). It works but doesn’t scale to wide SIMD—there just isn’t enough parallel work inside a single 2D update. Think: two lanes busy, the others bored.
    
2. **Inter-agent SIMD (the real win).**  
    Run **K agents at once**, each agent occupying one SIMD lane. This scales with SIMD width, but you must solve two gnarly problems:
    

- **Non-contiguous data access.** Agents live all over memory; you need to **gather** their neighbor/obstacle data into contiguous vectors and later **scatter** results back. Without hardware gather/scatter, this becomes a bandwidth bottleneck.
    
- **Incoherent branching.** Different agents take different code paths (e.g., some lanes finish inside/outside tests early). Divergence wastes lanes and tanks utilization.
    

On commodity SSE (of that era), those two are hard, so intra-agent vectorization only gave **moderate speedups**; the paper focuses on **wider SIMD** inter-agent schemes where gather/scatter and packing are available.

## The inter-agent pipeline (what you actually do)

Section 4 maps the **ClearPath 3.5 per-agent steps** onto SIMD lanes (see their Fig. 4). The high-level flow:

- **Gather**: Pull the obstacle/neighbor structures for **K agents** into contiguous vectors; then run the same ClearPath steps (build boundary edges → intersections → classify inside/outside → pick nearest feasible point).
    
- **Two fixes to keep lanes busy:**
    
    1. **Reorder by neighbor count.** If one agent has (N) neighbors and another has (N/2), the latter sits idle half the loop. Sort agents so each SIMD group has similar (N); this keeps utilization high and costs almost nothing.
        
    2. **Pack on divergence.** Inside/outside classification is the hot loop. As soon as a point is found **inside** any cone, it can stop being tested—but siblings in the same SIMD word may still be grinding through other cones. They use **pack** instructions: squeeze the still-active lanes together between cones, test the next cone on a compacted set, and repeat. This raises lane utilization from worst-case (1/K) to roughly **K/3 to K/2**, then **scatter** results back at the end.
        

**Expected payoff:** with proper **gather/scatter** and **pack/unpack**, inter-agent P-ClearPath should land around **~K/2 SIMD speedup** over scalar code (plus any thread-level parallelism you add on top).

## Why this works (and when it shines)

- The **per-agent solver is independent**, so it’s naturally batchable across lanes; the only enemies are memory layout and branch divergence. The gather/pack strategy directly attacks both.
    
- The heaviest kernel—**classifying boundary intersections as inside/outside cones**—is uniform math on many points. Packing ensures that the lanes you keep are actually doing useful work on each cone test.
    
- On hardware with real **gather/scatter** (e.g., the paper’s Larrabee simulator), the approach scales cleanly with SIMD width; on plain SSE without those ops, speedups are smaller (hence their emphasis on wide-SIMD designs).
    

## Mental model (for porting)

Batch **K agents**, **SoA** your data for contiguous loads, **sort by neighbor count** each frame (cheap), then **pack active lanes** after each cone test; at the end, **scatter** the chosen velocities. That’s Section 4 in a nutshell: tame memory and divergence, and you get a near-linear slice of SIMD for free.

If you want to wire this into Unity’s jobified world, the recipe is identical: batch agents per job, structure-of-arrays for positions/radii/neighbor indices, sort by neighbor count, and pack your active “candidate velocity” set between tests—same algorithmic skeleton, different clothes.


Here’s a concrete, bite-size walk-through of **Section 4 (P-ClearPath)** with numbers. We’ll batch agents into SIMD lanes, do gather/pack/classify, and scatter results—exactly what the paper describes, but operational.

---

## Setup (toy world)

- **SIMD width K = 4** lanes.
    
- **8 holonomic agents** A0…A7 in a dense aisle; each has a variable **neighbor count Nᵢ** (within a fixed radius).
    
- We’ll process them in two SIMD batches.
    

**Neighbor counts before sorting**

```
A0:6  A1:1  A2:4  A3:7  A4:2  A5:3  A6:3  A7:5
```

**Sort by neighbor count** (so each SIMD group has similar work):

```
Batch 0 (heaviest):  A3:7, A0:6, A7:5, A2:4
Batch 1 (lighter):   A5:3, A6:3, A4:2, A1:1
```

Sorting keeps lane utilization high because agents in the same group have comparable numbers of constraints.

---

## Batch 0 (lanes ℓ0…ℓ3 = A3, A0, A7, A2)

Each lane builds the **FVO** boundary edges (two cone sides + ΔT cap; assume we’re using ClearPath-2 here to keep it simple) and finds all **boundary intersections** for classification. Suppose the initial counts of candidate boundary points per lane are:

```
Candidates (Pᵢ): A3:14, A0:11, A7:12, A2:9
```

We now run the **inside/outside classification** of these points _in parallel_ against each neighbor’s FVO. Key rule: a point is **Outside** only if it’s outside **all** neighbors’ FVOs; the moment any cone says “Inside,” that point is done (it’s Inside), and we can stop testing it.

### Cone-by-cone classification with **pack**

We iterate the neighbors synchronously across lanes: j = 1…max(Nᵢ)=7.

- **j = 1 (first neighbor in each lane)**
    
    - Early results: many points get marked **Inside** immediately.
        
    - Active (undecided) points remaining:
        
        ```
        A3:10, A0:9, A7:8, A2:7   -> total active = 34
        ```
        
    - **Pack**: compact these 34 active points into a tight vector so the next cone test runs with no dead lanes.
        
- **j = 2**
    
    - More points become Inside and drop out early.
        
    - Active counts:
        
        ```
        A3:7, A0:7, A7:6, A2:5    -> total active = 25
        ```
        
    - **Pack** again (25 tightly packed entries).
        
- **j = 3**
    
    - Active:
        
        ```
        A3:5, A0:5, A7:4, A2:4    -> total active = 18
        ```
        
    - **Pack**.
        
- **j = 4**
    
    - Note A2 has only **N=4** neighbors; after this cone, **lane ℓ3 (A2)** is _done_ with classification. Without packing, ℓ3 would sit idle for the remaining cones; packing keeps the live work contiguous so remaining lanes stay busy.
        
    - Active:
        
        ```
        A3:3, A0:4, A7:3, A2:0    -> total active = 10
        ```
        
    - **Pack** (now only A3/A0/A7 entries remain).
        
- **j = 5**
    
    - Active:
        
        ```
        A3:2, A0:2, A7:1          -> total active = 5
        ```
        
    - **Pack**.
        
- **j = 6**
    
    - Remember A7 has **N=5**; at this point ℓ2 (A7) is done.
        
    - Active:
        
        ```
        A3:1, A0:1                -> total active = 2
        ```
        
    - **Pack**.
        
- **j = 7**
    
    - Final few undecided points get their last test.
        
    - You end with a set of **Outside** points (feasible) per lane.
        

From those Outside points, each lane selects the one **closest to v_des** (the “nearest boundary” answer). Result: (v_{\text{new}}^{A3}, v_{\text{new}}^{A0}, v_{\text{new}}^{A7}, v_{\text{new}}^{A2}) computed together with high lane utilization.

Finally, **scatter** the four velocities back to A3/A0/A7/A2 in your SoA buffers.

---

## Batch 1 (lanes ℓ0…ℓ3 = A5, A6, A4, A1)

This group is lighter: **N = 3,3,2,1**. The same loop runs, but it ends quickly:

- Max cones to test = 3.
    
- After j=1, j=2, many points already classified; by j=3, _all_ lanes are done.
    
- Pack keeps the SIMD word full even while the A1 (N=1) lane finishes early.
    

Scatter (v_{\text{new}}^{A5}, v_{\text{new}}^{A6}, v_{\text{new}}^{A4}, v_{\text{new}}^{A1}).

---

## Why the packing matters (numbers you can feel)

Without packing, SIMD width K=4 but after a couple of cones your effective active lanes might degrade like:

```
Utilization per cone: 4/4, 4/4, 3/4, 3/4, 2/4, 2/4, 1/4  -> average ≈ 2.7/4 = 67.5%
```

With packing after each cone, you compress out completed lanes (or completed points) and typically hover around **~K/2 to ~K** effective utilization across the loop rather than sliding toward 1/K when neighbor counts diverge.

---

## Minimal “Unity-ish” pseudo (batch, gather, pack, scatter)

```csharp
// SoA buffers (Burst-friendly)
float2[] pos, vel, vdes; float[] radius;
int[][]  neighIdx;     // variable-length neighbor lists per agent

// Build batches: sort agent indices by neighIdx[i].Length desc, then chunk by K
foreach (var batch in Batches(sortedAgents, K))
{
    // GATHER: load K agents into lane-structured working arrays
    LaneData lanes = Gather(batch, pos, vel, radius, neighIdx);

    // Build boundary edges + intersections per lane
    lanes.BuildFVOEdgesAndIntersections(DeltaT);

    // CLASSIFY with PACK after each neighbor cone
    int maxN = lanes.MaxNeighborCount();
    var active = lanes.ActivePointsMask(); // bitmask over (lane,point)

    for (int j = 0; j < maxN; ++j)
    {
        // Test current cone in all still-active entries
        lanes.TestConeAndEarlyMarkInside(j, ref active);

        // PACK: compact active entries in-place (permute arrays to remove inactive)
        lanes.PackActive(ref active);
    }

    // Choose nearest Outside point to v_des per lane; enforce speed/accel
    lanes.SelectNearestOutsideAndClamp();

    // SCATTER results back to global arrays
    Scatter(batch, lanes, ref vel);
}
```

This is the CPU-SIMD view. On top of that, you can still add **thread-level parallelism** (e.g., Jobs) by assigning separate batches to worker threads. The two levels stack: **threads × SIMD lanes**.

---

## Takeaways you can implement immediately

- **Sort by neighbor count** every frame (cheap, big win).
    
- Use **SoA** layout and preallocate scratch buffers for boundary points.
    
- After each cone test, **pack** the still-active entries so later tests keep SIMD lanes hot.
    
- End with a **scatter** of (v_{\text{new}}) to each agent.
    

This example is deliberately tiny, but the mechanics scale cleanly to thousands of agents—the heavier the scene, the more the packing saves you.



Let’s make Section 4’s parallelism feel tangible. Picture a supermarket checkout with multiple conveyor belts. Each belt moves several items side-by-side at the same time. That’s SIMD.

## The cast of characters (what each word means)

- **Lanes**  
    Think of a SIMD register as a row of little boxes that move in lockstep. Each box is a **lane**. With width (K=4), you have 4 lanes; with (K=8), 8 lanes. In P-ClearPath we usually put **one agent per lane** so 4 agents are processed simultaneously.
    
    ```
    Lanes (K=4): [ lane0 | lane1 | lane2 | lane3 ]
                 [  A3   |  A0   |  A7   |  A2   ]   ← one agent per lane
    ```
    
- **Gather**  
    Your agent data (positions, radii, neighbor indices, candidate boundary points) lives at scattered memory addresses. **Gather** means: load those scattered values into a **contiguous SIMD vector** so the lanes can chew on them together.
    
    Visually: lots of dots across memory → pulled into one straight row of lane boxes.
    
    ```
    memory ... p[A3] ... p[A0] .... p[A7] . p[A2] ...
               ↓       ↓         ↓       ↓
    SIMD vec: [  p[A3] |  p[A0] |  p[A7] |  p[A2] ]
    ```
    
- **Active point / Inactive point**  
    Inside each lane/agent, you test many **candidate boundary points** (intersections or samples along boundary edges) to see if they’re **Outside** all neighbors’ FVOs.  
    • A **point is active** until proven “Inside” some neighbor’s forbidden region.  
    • Once any cone says “you’re Inside,” we’re done with that point → it becomes **inactive** (no more testing needed).
    
    ```
    Candidate points for lane A3 (example):
    [ P0  P1  P2  P3  P4  P5  P6  P7 ]
      ↑   ↑   ✖   ↑   ✖   ↑   ✖   ↑
     act act inact act inact act inact act
    ```
    
- **Pack** (a.k.a. compaction)  
    After testing against a cone, some points turn inactive. **Pack** squeezes the remaining **active** ones together so later tests don’t waste lanes on “empty seats.” It’s like sliding the groceries together on the belt to remove gaps.
    
    Before pack (holes everywhere):
    
    ```
    [ P0  ✖  P3  ✖  P5  ✖  P7  ✖ ]   ← many inactive slots
    ```
    
    After pack (dense, no holes):
    
    ```
    [ P0  P3  P5  P7 ]
    ```
    
    We do this **after each cone** (neighbor) to keep SIMD lanes busy. Without packing, some lanes would sit idle as soon as their work finishes.
    
- **Scatter**  
    The mirror of gather. Once each lane has computed its chosen velocity (v_{\text{new}}), **scatter** writes those lane results back to the original, scattered agent slots in memory.
    
    ```
    SIMD vec: [ vnew[A3] | vnew[A0] | vnew[A7] | vnew[A2] ]
                 ↓           ↓           ↓          ↓
    memory ... v[A3] ... v[A0] .... v[A7] . v[A2] ...
    ```
    

## How it looks across one loop (tiny example)

1. **Batch & lanes.** Sort agents by neighbor count (so lanes have similar work), take 4 at a time:
    
    ```
    Batch0 lanes: [A3(7N) | A0(6N) | A7(5N) | A2(4N)]
    ```
    
2. **Gather.** Load their positions, radii, desired velocities, and boundary-point lists into lane arrays.
    
3. **Classify with pack.** For cone j = 1..maxN:
    
    - Test every **active** boundary point against neighbor-j’s FVO in parallel across lanes.
        
    - Mark any point that fails as **inactive** immediately.
        
    - **Pack** remaining active points so the next cone test has no gaps.
        
    
    Utilization stays high even when some lanes/agents have fewer neighbors, because packing keeps the working set dense.
    
4. **Pick nearest Outside.** For each lane, among the surviving **Outside** points, choose the one closest to (v_{\text{des}}). Enforce speed/accel limits; if that fails, relax the farthest neighbor and retry (still in parallel).
    
5. **Scatter.** Write each lane’s (v_{\text{new}}) back to its agent.
    

## Why these operations exist (the intuition)

- **Lanes**: the hardware can do the _same_ math on multiple values at once—so we give it multiple agents at once.
    
- **Gather/Scatter**: your simulation data isn’t already side-by-side; these moves create and then dissolve the “SIMD row” of agents.
    
- **Active/Inactive**: early exits are cheap wins—don’t keep re-testing a point once any cone disqualifies it.
    
- **Pack**: the secret sauce. Without compaction, divergence (different agents/points finishing at different times) leaves dead air in lanes. Packing shuffles live work together so all lanes stay busy.
    
- **Overall effect**: you keep SIMD throughput near (K/2) to (K) instead of sliding down toward (1) as neighbor counts diverge.
    

## Mapping to your Unity jobified code

- **Lanes** → the width of the vector ops (e.g., Burst intrinsics or a GPU wave).
    
- **Gather/Scatter** → copy from/to your SoA arrays (`posX[]`, `posY[]`, `rad[]`, `vdesX[]`, …) into small fixed-size lane buffers.
    
- **Active/Inactive** → boolean masks per lane/point; once false, skip it thereafter.
    
- **Pack** → in-place stream compaction of those lane buffers (permute by a write index).
    
- **Neighbors** → iterate cones in lockstep across lanes; after each cone, pack again.
    

Keep that mental picture—multiple conveyor belts (lanes), pulling items together (gather), tossing out finished items (inactive), sliding the rest together (pack), then putting them back on the shelves (scatter)—and Section 4’s mechanics become very straightforward to implement.

![[Pasted image 20251029170744.png]]Here’s **Section 5.2 (Parallel Implementation)** unpacked—what they did, the hardware assumptions, where the speedups come from, and what it implies for your own sim.

## What they parallelize

They parallelize **across agents** (each agent’s ClearPath solve is local and independent), and evaluate on two kinds of processors:

- **Quad-core Xeon X5460 @ 3.14 GHz** (one thread per core, **no** gather/scatter in SSE). L1=32 KB, L2=12 MB.
    
- **Larrabee (simulator)**: many-core x86 with small in-order cores, each with a **16-wide SIMD** VPU, **4-way SMT**, L1=32 KB, L2=256 KB, and **masking + gather/scatter + pack** in hardware.
    

### Data-parallelism (SIMD)

- On Xeon/SSE, P-ClearPath gains only **~25–50%**: the killer is missing **gather/scatter**, so you can’t efficiently pull scattered neighbor/edge data into contiguous vectors.
    
- On Larrabee, they report results in “**Larrabee units**” (one core @ 1 GHz) using a **cycle-accurate** simulator Intel uses for CPU design. This matters: the numbers are intended to be hardware-realistic, not napkin math.
    

### Thread-level parallelism (TLP)

- **Static partitioning** (fixed chunk of agents per thread) scales poorly because dense regions give some threads many more neighbors/constraints, so they run longer while others sit idle.
    
- They switch to **dynamic task queues** (work stealing) with **small batches of agents**. Result: **>2× better scaling vs static** at **16 threads** in smaller “game-like” scenes (tens–hundreds of agents), and about **3.8×** speedup on a quad-core.
    

### Putting SIMD + TLP together (Larrabee)

- Run **4 threads per core** so each core hides latency; the working set stays in **L1**, so memory stalls are minor. Pure **16-wide SIMD** gives about **4×** over scalar. Add **hardware gather/scatter** for another **+50%** (≈4.5×). Add **pack** (lane compaction) to reach **~6.4×** overall.
    

> TL;DR: without **gather/scatter** you’re bandwidth-bound; with it (and **pack**), you approach the theoretical “**~K/2**” SIMD speedup for K-wide vectors that the paper predicts.

---

## Why these choices work (intuition)

- **SIMD across agents** fits the algorithm: every agent repeats the same ClearPath steps on different data. Hardware **gather/scatter** is crucial to slurp scattered per-agent/per-edge fields into lane-contiguous vectors and **scatter** the chosen velocities back. Without it, SSE does lots of scalar loads/stores and loses most of the vector win.
    
- **Pack** keeps lanes busy: after each neighbor-cone test, discard “finished” points/lanes and **compact** the survivors so the next test runs on a dense vector. That’s how they bridge from ~4× (pure width) to ~6.4× (width + fewer idle lanes).
    
- **Dynamic task queues** solve the biggest TLP pitfall: spatially varying neighbor counts. Fine-grained tasks let faster threads steal remaining agents, smoothing the tail and delivering the >2× scaling gain vs static partitioning at 16 threads.
    

---

## What this means for your Unity build

- Treat **agents as tasks**; use **work-stealing queues** (e.g., Unity Jobs/Burst + a custom ring buffer) to handle load imbalance as crowd density changes. That mirrors their TLP recipe.
    
- Store state in **structure-of-arrays (SoA)** so your “gather” is just strided loads; if you later move to hardware with real **gather/scatter**, you’ll pick up the same win they report.
    
- Implement **lane-level pack** in your inner loop: after each cone test, compact the still-active boundary points. This is where the paper’s extra SIMD scaling comes from.
    
- Expect SSE/AVX to give **modest** gains without gather/scatter; the big jumps arrive when your target supports **masking + gather/scatter + pack** natively (AVX-512 on PC, or GPU warps/wavefronts).
    

If you want, I can sketch a Burst-friendly job layout (queues + SoA + compaction loop) that mirrors their 5.2 pipeline line-for-line.