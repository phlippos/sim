### MUST-KNOW SECTIONS (with reasons)

|Section (exact title)|Why must-know for my stack|What I will copy/use|
|---|---|---|
|**3 Windowed-MAPF with Guarantees**|Core framework (WinC-MAPF): how to keep windowed planning complete. Maps directly to your short-horizon reservation idea and flow-field heuristics.|Joint-cost/heuristic formulation; Bellman-style heuristic update; definition of heuristic penalties and how they’re stored.|
|**3.1 Planning in Joint-State Space**|Shows how to treat windowed MAPF as real-time search over joint configurations with **c(C,C′)** and **hBD(C)** from per-agent backward Dijkstra (your Flow-Field).|Equations: (c(C,C')=\sum_i c(s_i,s'_i)), (h_{BD}(C)=\sum_i h_i^*(s_i)), update (h(C)\leftarrow c(C,C_H)+h(C_H)), penalty (h_p(C)=c(C,C')+h(C')-h_{BD}(C)).|
|**3.2 Reasoning about Coupled Agents**|Critical engineering detail: update penalties on **agent groups**, not entire joint state. Aligns with your “narrow corridor” reservations and fairness caps.|Grouped update (h(C_{Gr})\leftarrow c(C_{Gr},C'_{Gr})+h(C'_{Gr})); how to detect/merge coupled sets.|
|**3.3 Overall WinC-MAPF Framework** (incl. **Algorithm 1**)|End-to-end recipe + completeness conditions. This is the control loop you’d implement in Unity’s headless kernel.|Algorithm 1 (inputs/outputs of AG, penalty table H), Theorem 1 assumptions for completeness.|
|**4 Single-Step CBS**|Concrete action generator (**SS-CBS**) that realizes WinC-MAPF with **W=1** while remaining optimal. Good template even if you later swap CBS for something else.|Use of CBS to avoid enumerating (5^N) neighbors; how penalties interact with high/low levels.|
|**4.1 Handling Heuristic Penalties with Constraints**|Must-know fix: naïve penalty injection breaks optimality. Introduces **heuristic conflicts** + **positive/negative vertex constraints**—the trick you’ll need.|Rule: for a K-agent penalty, branch into K children with single negative constraints and 1 child with K positive constraints; incur penalty only on the positive-constraint child. Copy this exactly.|
|**4.2 Detecting Heuristic Agent Groups**|How to return the **groups** from the AG (ties to 3.2). Implementation bookkeeping you’ll need for the penalty sums.|Build groups from conflicts along the chosen CT branch; merge transitive couplings.|
|**5 Experiments**|Evidence and practical behaviors (runtime spikes, success vs window size). Helps set expectations for your telemetry and ablations.|Maps used, timeout/seed policy, success and runtime claims; cost gap (~2\text{–}8%).|
|**C.1 Subtleties** (Appendix)|Two “gotchas” you will hit in code: (i) selecting which penalties to apply (disjointness is NP-complete → greedy), (ii) tie-breaking priorities to avoid oscillations.|Greedy HP selection recomputed each time; tie-breakers (random/PIBT-style).|
|**B Proving Completeness…** (Appendix)|Optional: understand guarantees & when you’d lose them (e.g., if AG is suboptimal). Useful for doc & thesis claims.|Theorem assumptions; admissibility argument for grouped penalties.|
|**2.2 MAPF Methods**|Skip—literature background.|N/A.|

---

### QUICK CARD

- **Citation:** Veerapaneni, Saleem, Li, Likhachev (2024). _Windowed MAPF with Completeness Guarantees_ (arXiv:2410.01798).
    
- **Area tags:** MAPF & reservation / Global nav (heuristics) / Single-agent speedups
    
- **Core idea (1–2 lines):** Treat windowed MAPF as **real-time search** in the **joint** state, but apply heuristic **penalties** only to **coupled agent groups**. Use **Single-Step CBS** with **heuristic conflicts** to pick the next joint move while staying optimal.
    
- **Why it matters (stack-tied):** Gives a completeness-preserving alternative to “short-horizon reservations,” using your **Flow-Field** (per-agent backward Dijkstra) as (h_{BD}), and slots cleanly before your ORCA/HRVO local layer.
    

---

### IMPLEMENTATION EXTRACT

- **Equations/defs (verbatim where needed, page/figure #: N/A)**
    
    - Joint step cost: (c(C,C')=\sum_i c(s_i,s'_i)). Heuristic from backward Dijkstra: (h_{BD}(C)=\sum_i h_i^*(s_i)). **(3.1)**
        
    - Real-time/Bellman update on joint config: (h(C)\leftarrow c(C,C_H)+h(C_H)). Penalty form: (h_p(C)=c(C,C')+h(C')-h_{BD}(C)); store only (h_p>0). **(3.1)**
        
    - Grouped update: for coupled group (Gr): (h(C_{Gr})\leftarrow c(C_{Gr},C'_{Gr})+h(C'_{Gr})); compute (h(C)=h_{BD}(C)+\sum_{Gr} h_p(C_{Gr})) over **disjoint** groups. **(3.2)**
        
    - **Algorithm 1** (WinC-MAPF loop): maintain set **H** of penalties; AG returns next (C') **and** list of groups; update penalties for each group; execute. **(3.3)**
        
    - **Heuristic conflicts in SS-CBS:** when a CT node’s joint config matches an HP, **do not** immediately add cost; instead spawn children: K with **negative vertex** constraints (avoid the penalty config for one agent each) and 1 with **positive vertex** constraints (force the exact config, then add the HP). **(4.1), Fig. 2**
        
    - Group detection to return from AG: union of pairs that conflicted on the chosen CT path (merge transitive couplings). **(4.2)**
        
- **Parameters to lift (values/ranges):**
    
    - Window (W=1) for SS-CBS (single-step). **(4, 5)**
        
    - Suboptimality (w_{so}=1) (to retain completeness); explored (1.05,1.1,1.5) in ablations (no guarantee). **(4.3, C.3)**
        
    - Penalty selection: choose penalties greedily among overlapping candidates; recompute each time; exact max-disjoint selection is NP-Complete. **(C.1)**
        
    - Tie-breaking: lexicographic by agent heuristics with **random** or **PIBT-style** priorities; random helped slightly more. **(C.1, C.3)**
        
    - Timeouts used in eval: 1 min; seeds: 20 on tough maps, 25 scenarios on benchmarks. **(5, 5.2)**
        
    - (No τ/k/safety-radius/dt/α…δ given; N/A.)
        
- **Assumptions & guarantees:**
    
    - **Completeness (Theorem 1):** finite undirected space; initial (h) admissible (your per-agent reverse Dijkstra fits); AG returns (C'=\arg\min[c(C,C')+h(C')]) **and** groups; grouped update rule. Under these, WinC-MAPF is complete. **(3.3, B)**
        
    - Centralized AG; “perfect” per-agent backward Dijkstra heuristic. **(3.3)**
        
- **Complexity & scalability:**
    
    - Naïve joint neighbor expansion (5^N); SS-CBS uses CBS to avoid enumeration. **(4)**
        
    - Heuristic conflict branching: **K+1** children for K-agent penalty set. **(4.1)**
        
    - Selecting a maximum disjoint set of penalties is NP-Complete → use greedy each time. **(C.1)**
        
    - Runtime spikes: median per-iteration small, but congested iterations can be **>10s** even for one optimal step. **(5.1, Fig. 3, text)**
        
- **Ablations/variants I can run:**
    
    - (w_{so}\in{1,1.05,1.1,1.5}) (note: >1 loses guarantee; affected iterations/makespan). **(C.3)**
        
    - Tie-breaking: none vs PIBT-distance vs random priorities. **(C.3)**
        
    - Baselines for comparison: Windowed ECBS (w\in{1,2,4,8,16}); EECBS full-horizon with/without suboptimality. **(5, 5.2)**
        

---

### METRICS MAPPING

- **Paper → My metrics**
    
    - **System:** per-iteration runtime (median & worst) → _replan latency p50/p95/p99_; success rate/timeouts → _gridlock count_. **(5.1)**
        
    - **Safety:** paper enforces vertex/edge collision-free by construction; report _collision-free rate_ as 100% on solved instances; add _TTC p5/min-dist p5_ from ORCA layer during execution (paper doesn’t report).
        
    - **Operations:** “solution cost” & makespan/iterations → _cycle-time p50/p95_, _throughput_ (inverse of average completion time), _station queue p95_ (not reported; approximate via your sim logs). **(5.1)**
        
    - **Quality:** “solution cost of SS-CBS was ~2–8% higher” → _optimality gap %_; deadlock/livelock avoidance → _recovery time_; _replay deviation_ from nominal flow-field path can be computed offline. **(5.1)**
        
- **Gaps & how to fill:**
    
    - No TTC/min-dist, density p95, Gini, queueing metrics → compute from your Unity telemetry.
        
    - No CI reporting → run ≥30 seeds per map/capacity and compute effect sizes + 95% CIs across success, latency, cost.
        

---

### EVIDENCE STRENGTH

- **Setup (maps/agents/baselines):** 4 SoCS benchmark maps (random-32-32-20, ht_chantry, den520d, warehouse-10-20-10-2-1), 25 scenarios, 1-min timeout; tough small congested maps (Tunnel, Loopchain, Connector) with 20 seeds; baselines = Windowed ECBS (w=1…16, (w_{so}=1)), EECBS full horizon with improvements (also (w=1,1.5)). **(5.1, 5.2, Table 1, Table A1)**
    
- **Key numbers (copy exact):**
    
    - “Solution cost of SS-CBS was roughly **2–8% higher** than windowed ECBS.” **(5.1)**
        
    - SS-CBS single-step outperforms windowed ECBS across maps; ECBS (w=1,2) frequently deadlock/livelock; (w=8,16) hit timeouts. **(5.1, Fig. 3)**
        
    - On tough maps, windowed ECBS fails; EECBS with all optimizations still struggles; SS-CBS solves nearly all, often **≥ order-of-magnitude faster** on solved instances. **(5.2, Table A1)**
        
- **Effect size + 95% CI:** **N/A** (paper reports success/time/cost without CIs; raw results not provided).
    

---

### REUSE ASSETS

- **Code/data (URL, license):** **N/A** in paper text (no repo/URL).
    
- **Figures/pages to reuse:** Fig. 2 (heuristic conflicts example), Fig. 3 (benchmark comparison), Table 1 (tough congestion), Algorithm 1 (framework loop). Page numbers: **N/A**.
    
- **BibTeX:**
    
    ```bibtex
    @article{Veerapaneni2024WinCMAPF,
      title   = {Windowed MAPF with Completeness Guarantees},
      author  = {Rishi Veerapaneni and Muhammad Suhail Saleem and Jiaoyang Li and Maxim Likhachev},
      journal = {arXiv preprint arXiv:2410.01798},
      year    = {2024}
    }
    ```
    

---

### RED FLAGS / PITFALLS

- **Completeness needs optimality:** If your AG becomes bounded-suboptimal (e.g., (w_{so}>1)) the proof doesn’t apply; treat as a variant, not guaranteed. **(3.3, C.3)**
    
- **Perfect per-agent heuristics assumed:** Requires accurate reverse Dijkstra for each agent (your Flow-Field fits); if you inject congestion costs into (h), you may violate admissibility → lose guarantee. **(3.3)**
    
- **Penalty selection is tricky:** Disjoint selection is NP-Complete; you must recompute greedily each time or you can deadlock by “locking in” smaller groups. **(C.1)**
    
- **Runtime spikes under heavy congestion:** Expect occasional multi-second single-step planning; budget this in your **replan p99** alerts. **(5.1)**
    
- **Model mismatch with Unity/ORCA:** Paper is discrete grid + synchronous steps; your ORCA/HRVO is continuous and asynchronous. You’ll need a discretization layer (grid/time slots) and to ensure ORCA execution adheres to the chosen joint step (no mid-step drift).
    
- **Narrow corridors & doorway jitter:** SS-CBS handles deadlocks via penalties, but you still need your doorway priority/jitter at the local layer to prevent ORCA oscillations during execution.
    
- **Scalability vs. 100s of agents:** Group penalty bookkeeping and CT branching could bottleneck; monitor memory and CT node counts; consider batching per sub-region.
    

---

**How this plugs into your stack (tl;dr):**  
Use your **Flow-Field** distances as (h_i^*). Slot an **SS-CBS-style AG (W=1, optimal)** ahead of ORCA/HRVO. It returns (a) next joint step, (b) coupled groups. Maintain the **penalty table** keyed by group-config. Enforce the step via ORCA with a short execution window and your ring-buffer reservation for tight corridors. Log _replan latency p50/p95/p99_, _gridlock count_, _optimality gap_, and _recovery time_ to mirror the paper’s strengths while covering its metric gaps.