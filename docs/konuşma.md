### Folie 1 – Titel

Guten Tag, Herr Professor. Ich bin Cihangir Kılgı.  
Mein Thema ist die Echtzeit-Optimierung innerbetrieblicher Flüsse im Lager.  
Ich kombiniere **globale Führung über eine Kostenkarte** mit **lokaler Kollisionsvermeidung** und einer **Zeit-Reservation** für Engstellen.  
Die Leitidee ist: _global sinnvoll lenken, lokal sicher ausweichen, und in Engstellen zeitlich koordinieren._


---

### Folie 2 – Gliederung

Ich mache das in drei Schritten:  
Erstens Problem und Forschungsfragen.  
Zweitens die Bausteine: Task Assignment, globale Guidance, lokale Avoidance, MAPF.  
Drittens Datenframes und Evaluation.

---

### Folie 3 – Kontext / System

Ich baue eine deterministische Multiagenten-Warehouse-Simulation: ROS2 als Steuerung, Unity als Visualisierung.  
Global bekommt jeder Agent eine Richtung aus der **Cost-to-go Karte**.  
Lokal sorgt **ORCA** pro Tick für eine kollisionsfreie Geschwindigkeit.  
Und wenn es eng wird, verhindert ein **Reservation-/Token-Mechanismus** Blockaden.


---

### Folie 4 – Problem & Motivation

Modernen Lagern arbeiten viele autonome Roboter gleichzeitig auf engem Raum.  
Das zentrale Problem ist **Koordination bei hoher Dichte**: Alle teilen sich dieselben Gänge und Kreuzungen.  
Wenn die Auslastung steigt, entstehen schnell **Stau, Wartezeiten und Blockaden**, besonders an Engstellen.  
Das senkt den **Durchsatz** und kann im Extremfall zu **Stillstand** führen.



---

### Folie 5 – Forschungsfragen & Hypothesen

Ich fokussiere mich auf ein Gesamtziel: Viele Roboter sollen in einem engen Lager **gleichzeitig sicher und flüssig** arbeiten.  
Dafür bewerte ich die Lösung entlang mehrerer Punkte: **Echtzeitfähigkeit** (Planung bleibt schnell), **Sicherheit** (keine Kollisionen, wenige kritische Annäherungen), **Liveness** (keine Deadlocks oder Gridlocks), und **Effizienz** im Betrieb (mehr Durchsatz, kürzere Zykluszeiten, weniger Stau).  
Zusätzlich schaue ich auf **faire Lastverteilung**, damit nicht immer dieselben Roboter warten oder Umwege fahren, und auf **Robustheit**, also stabiles Verhalten bei hoher Last oder Störungen.


## 6,7,8
Hier erkläre ich kurz die Grundlagen des Task Assignments.  
Wir haben viele Roboter und viele Aufträge, und wir müssen entscheiden, **welcher Roboter welchen Auftrag** übernimmt – möglichst mit minimalen Gesamtkosten. Diese Kosten können Distanz, erwartete Wartezeit an Stationen, Verspätung und auch Batteriestand enthalten.

Es gibt zwei typische Ansätze: **Greedy** und **Hungarian**.  
Greedy ist sehr schnell: Ich nehme immer die gerade beste, billigste Zuordnung und entscheide sofort. Das ist gut für Echtzeit, kann aber global schlechte Effekte erzeugen – zum Beispiel unfair sein oder später zu Umwegen und Stau führen.  
Die **Hungarian Methode** löst dagegen eine 1:1-Zuordnung in einer Batch **optimal** für die gesamte Kostenmatrix. Sie ist rechnerisch teurer, liefert aber eine saubere globale Lösung.

Darum nutze ich die Idee eines **Hybrids**:  
Im laufenden Betrieb entscheide ich zunächst schnell mit Greedy, damit das System reaktiv bleibt. In festen Intervallen mache ich dann eine globale Korrektur mit Hungarian oder einem Min-Cost-Flow, damit lokale Fehlentscheidungen nicht langfristig eskalieren.  
So bekomme ich einen guten Kompromiss aus **Reaktionsgeschwindigkeit und globaler Effizienz**.



## 9,10

Für die **Global Guidance** brauche ich etwas, das allen Robotern gleichzeitig eine sinnvolle Richtung gibt – schnell und stabil, auch bei vielen Agenten. Wenn ich für jeden Roboter einzeln A* rechne, wird es unter hoher Last teuer und die Wege konzentrieren sich oft auf dieselben Engstellen.

Deshalb wähle ich eine **globale Cost-to-go Karte** mit **Reverse Dijkstra**: Ich starte von den Zielzellen, setze dort die Kosten auf null und „breite“ die minimalen Kosten über das ganze Grid aus. So bekommt jede Zelle einen Wert und daraus direkt einen **Gradienten**: Der Roboter folgt immer dem Nachbarn mit kleineren Kosten – das ist im Prinzip ein Flow-Field.

Wenn sich etwas ändert, will ich nicht alles neu berechnen. Dafür nutze ich **LPA***: Es aktualisiert nur die betroffenen Bereiche inkrementell statt die komplette Karte neu zu bauen. Zusätzlich verwende ich eine **decaying congestion penalty**: stark genutzte Zellen werden kurzfristig teurer und die Strafe klingt wieder ab. So verteile ich den Verkehr und reduziere Hotspots.


## 11
Im Lager reicht ein normaler Wegplaner nicht, weil viele Roboter **gleichzeitig** fahren und es neben dem **Wo** vor allem um das **Wann** geht (keine Doppelbelegung, keine **Head-on-Swaps**).  
**MAPF** plant deshalb im **Raum und in der Zeit**.  
Typische Familien sind **WHCA*** (online, schnell mit Zeitfenstern), **SIPP** (sichere Zeitintervalle) und **CBS/ICBS** (sehr gut/optimal, aber bei vielen Agenten schnell teuer).
## 12


Ich wähle **WHCA***, weil ich im Warehouse **Echtzeit und Skalierbarkeit** brauche: Statt globale Optimalität zu erzwingen, plane ich nur ein kurzes **Zeitfenster K** und replante laufend.  
Ablauf: Agenten **priorisieren**, dann **A*** auf einem zeitexpandierten Grid mit Zuständen **(x,y,t)**.  
Eine **Reservation Table** blockiert belegte Zellen/Kanten pro Zeit, und per **Window-Slide** wird das Fenster regelmäßig weitergeschoben, um sofort auf Blockaden zu reagieren.

# 13
VO markiert im Relativgeschwindigkeitsraum die Geschwindigkeiten, die innerhalb eines Zeithorizonts zur Kollision führen würden.  
RVO/ORCA machen daraus ein gegenseitiges Ausweichen: ORCA formuliert wenige lineare Constraints und wählt die zulässige Geschwindigkeit, die **v_pref** am nächsten ist.

## 14
ORCA löst lokale Kollisionsvermeidung in Echtzeit und ergänzt den globalen Plan: global sagt „wohin“, ORCA sagt „wie ohne Crash“.  
Pro Tick liefert der globale Planner **v_pref**, ORCA berechnet daraus eine sichere **v*** aus Nachbarschafts-Constraints, und der Roboter fährt mit **v*** (ggf. begrenzt durch Speed/Accel).


## 15
ROS2 ist der „Brain“: Es berechnet Global Planner (Flow-Field/Reverse Dijkstra), WHCA*-Zeitfensterplanung, ORCA und Task-Assignment und publiziert Zustände, Pfade und Kommandos über Topics.  
Unity ist der Digital Twin zur Visualisierung und Interaktion; eine ROS2-Unity-Bridge koppelt beide per Publish/Subscribe, sodass man Trajektorien, Reservierungen, Safety-Radius und Szenario-Events live sehen und testen kann.

## 16
Der **world_server** liefert die gemeinsame Zeitbasis und Frames (/clock, /tf, /odom, /map); der **warehouse_allocator** weist Aufgaben kostenbasiert zu, der **reservation_server** verwaltet zeitliche Reservierungen plus Token/Fairness gegen Konflikte und Gridlock, und der **warehouse_router** plant kurzfristig kollisionsfreie Pfade mit WHCA*.  
Die **warehouse_tools** sammeln KPIs und Debug/Heatmaps, und die **warehouse_bridge** normalisiert Topics/Frames/QoS und Message-Formate zwischen ROS2 und Unity, damit das System sauber entkoppelt bleibt.


## 17
Die Karte kommt als **OccupancyGrid** (YAML+PGM oder Generator); pro Run speichere ich **Map-Hash+Version**, und das Raster ist **Breite×Höhe in Zellen** mit **Auflösung (m/Zelle)** sowie optionaler **Inflation** (Einheiten: **m, rad, s**).  
Die TF-Kette ist **map → odom → base_link_** (in der Simulation **map = odom**), Zeitstempel kommen aus **/clock** mit festem **Δt**; QoS: **/map transient_local**, Pfade/Kommandos **reliable**, Telemetrie **best effort**, plus Stempel-Policy und Sanity-Checks.

## 18
Ich vergleiche drei Policies: **S0** (A*+FIFO), **S1** (Flow-Field+ORCA) und **S2** (Flow-Field+ORCA+kurzsichtige Reservierung mit WHCA* + Token/Fairness) über **3 Karten × 3 Laststufen × 5 Seeds**.  
Dazu mache ich Ablationen, indem ich **Reservation**, **ORCA** oder **Flow-Field** gezielt abschalte, bei gleichen Kontrollvariablen wie Δt, Limits/Footprint und Parametern.  
Geloggt wird pro Run mit **rosbag2 + CSV** inklusive Seed, Map-Hash, Policy und Parametern, damit alles reproduzierbar ist.

## 19 

Ich wähle diese KPIs, weil sie die vier Kernziele abdecken: **Echtzeitfähigkeit** (Frametime p50/p95/p99, Replan-Latenz), **Sicherheit** (TTC/Minimalabstand, Kollisionsrate), **Betriebseffizienz** (Durchsatz, Zykluszeit, Queue/Auslastung) und **Qualität/Robustheit** (Optimalitätslücke, Dichte/Hotspots, Gini, Erholungszeit, Replay-Abweichung).  
Gemessen werden sie pro Run und über Seeds aggregiert, damit ich nicht nur Mittelwerte, sondern auch **Tail-Risiken** sehe.  
Zur Auswertung nutze ich **Effektgrößen + 95%-Konfidenzintervalle** und Visuals wie Throughput-Kurven, p95-Balken, TTC-ECDFs und Dichte-Heatmaps, um die Policies direkt zu vergleichen.
## 20 
Vielendank für ihre Aufmerksa$eit$





Hier ist, was **jeder KPI** bedeutet – kurz, aber vollständig, so dass du es auch beim Vortragen sauber erklären kannst.

## System (Leistung)

**Frametime p50 / p95 / p99 (ms)**  
Zeit pro Simulationstakt/Frame. p50 ist „typisch“, p95/p99 sind **Worst-Case-Tails** (Ruckler-/Realtime-Risiko). Gut ist **niedrig**, besonders p95/p99.

**Replan-Latenz (ms)**  
Wie lange das System braucht, um nach einer Änderung (Blockade, neues Ziel, Konflikt) einen neuen Plan auszugeben. Gut ist **niedrig**, weil das die Reaktionsfähigkeit misst.

## Sicherheit

**TTC p5 (s) – Time To Collision**  
„Wenn beide so weiterfahren wie jetzt: in wie vielen Sekunden gäbe es eine Kollision?“ p5 nimmt die **kritischsten 5%** der Situationen. Gut ist **hoch** (mehr Sicherheitsmarge).

**Min-Abstand p5 (m)**  
Kleinster Abstand zwischen Robotern/Robot–Obstacle; p5 zeigt die gefährlichsten Annäherungen. Gut ist **hoch**.

**Kollisionsrate**  
Anzahl Kollisionen pro Zeit oder pro Kilometer/Run. Ziel ist **≈ 0**.

## Betrieb

**Durchsatz (Orders/h)**  
Wie viele Aufträge pro Stunde abgeschlossen werden. Gut ist **hoch**.

**Zykluszeit p50 / p95 (s)**  
Zeit von Auftragstart bis Abschluss. p50 ist normal, p95 zeigt **Service-Level / Tail-Delay**. Gut ist **niedrig**, besonders p95.

**Stations-Queue p95**  
Warteschlangenlänge oder Wartezeit an Stationen; p95 zeigt Engpass-Tails. Gut ist **niedrig**.

**Auslastung (%)**  
Wie stark Ressourcen ausgelastet sind (z. B. Roboter aktiv, Station busy, Korridor belegt). „Gut“ hängt vom Ziel ab: zu niedrig = verschenkte Kapazität, zu hoch = Staugefahr; wichtig ist **stabil ohne Kollaps**.

## Qualität / Fairness

**Optimalitätslücke (%)**  
Wie viel schlechter die Lösung gegenüber einer Referenz ist (z. B. ohne Konfliktvermeidung, oder gegenüber kürzestem Pfad / theoretischem Optimum):  
[  
\text{Gap} = \frac{\text{Kosten}_{\text{Policy}} - \text{Kosten}_{\text{Ref}}}{\text{Kosten}_{\text{Ref}}}\cdot 100%  
]  
Gut ist **niedrig**.

**Dichte p95**  
Wie „voll“/gedrängt Bereiche sind (Hotspots, Verstopfung), p95 betont die schlimmsten Ballungen. Gut ist **niedrig**.

**Gini (Ungleichverteilung)**  
Misst, ob Arbeit/Wartezeit fair verteilt ist: 0 = perfekt gleich, 1 = extrem ungleich. Gut ist **niedrig**.

**On-time-Rate (%)**  
Anteil der Aufträge, die fristgerecht/innerhalb eines Ziel-SLA fertig werden. Gut ist **hoch**.

## Robustheit / Determinismus

**Erholungszeit nach Störung**  
Wie schnell das System nach Blockade/Reset/Lastsprung wieder in einen normalen Bereich zurückkehrt (z. B. Durchsatz/Queue innerhalb einer Toleranz). Gut ist **niedrig**.

**Replay-Abweichung**  
Bei gleichen Seeds und Parametern: wie stark weicht ein Wiederholungslauf ab (Trajektorien, KPIs, Events). Gut ist **nahe 0** → zeigt Determinismus/Reproduzierbarkeit.

## Auswertung (wie du es „liest“)

**Effektgrößen + 95% Konfidenzintervalle**  
Statt fixer Schwellwerte: „Wie groß ist der Unterschied zwischen Policies und wie sicher ist er?“ (CI zeigt Unsicherheit).

**Visuals (Throughput-Kurven, p95-Balken, TTC-ECDF, Dichte-Heatmaps)**  
Kurven/Balken zeigen Trends und Tails, ECDF zeigt Sicherheitsverteilung, Heatmaps zeigen **wo** Hotspots entstehen.

Wenn du willst, formuliere ich dir daraus eine **20–30 Sekunden**-Sprechversion (alles in einem Atemzug, ohne Zahlenformeln), die du direkt auswendig lernen kannst.


- **p50 (median)**: “normal/typik” davranış. Ortalama (mean) gibi uç değerlerden çok etkilenmez.
    
- **p95 / p99**: sistemin nadiren ama kritik anlarda ne kadar kötüleştiğini gösterir (gerçek zamanlılıkta takılma, güvenlikte tehlikeli yakınlaşma).
    
- **p5**: özellikle güvenlik metriklerinde “en kötü %5”i temsil eder (TTC p5 gibi). Yani **en riskli anlar**.