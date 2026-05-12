
## PathFollower bu mimaride “tam olarak kim?”

Router sana **zaman damgalı bir Path** veriyor: `nav_msgs/Path` ama “şu sırayla bu noktalara git” değil; daha spesifik:

- Planın bir **başlangıç zamanı** var: `t0`
    
- Her waypoint arası planlanan zaman adımı var: `Δt`
    
- Bir de **version** var: `v` (replan gelirse artıyor)
    

Yani plan şunu diyor:

> “t0 anında 0. waypoint’te ol. t0+Δt anında 1. waypoint’te ol. t0+2Δt’de 2. waypoint….”

PathFollower’ın işi bu “zaman çizelgeli, ayrık” planı alıp, her sim tick’inde **akıcı ve sınırlı bir referans kontrol** üretmek:

- Holonomic için: `(v_x, v_y, ω)` **world frame**’de
    
- Diff-drive (sonra): `(v, ω)` body frame’de
    

Ve bunu ORCA’ya “benim istediğim hız bu” diye veriyor. ORCA çarpışma riskine göre bunu gerekirse değiştiriyor. En sonda integrator clamp’liyor ve uygulatıyor.

---

## Tick’te PathFollower’ın beyni nasıl çalışıyor?

Her tick şunlar olur:

### 1) Zaman senkronu: “Planın neresinde olmalıydım?”

Sim zamanı `/clock` ile plan zamanı eşleniyor:

[  
i_{nom} = clamp(round((t - t0)/Δt), 0..N-1)  
]

- Eğer `t < t0`: **bekle** (0 hız). Çünkü rezervasyon tablosu vs. “erken başlama”yı bozabilir.
    
- Eğer planın gerisine düştüysen / önüne geçtiysen: küçük bir **time slack** veriyorsun (mesela ±2 index).
    
    - Amaç: “takvimi yakalamak” için bir anda roket gibi hızlanmamak.
        
    - Slack içinde, _spatial error_’u en küçük yapan index’i seçerek yumuşak hizalanıyorsun.
        

Bu kısım mimarinin “reservation table halen doğru kalsın” garantisinin anahtarı.

---

### 2) Hedef seçimi: “Sıradaki nokta değil, biraz ilerisi”

Sırf `i` noktasına “git” dersen zigzag/oscillation görürsün. O yüzden **pure pursuit** mantığı:

- `lookahead_index = min(i + L, N-1)`
    
- L adaptif: hız yüksekse daha büyük, köşelerde/sona yaklaşınca daha küçük.
    

Bu “akıcı takip” için temel numara.

---

### 3) Referans hız üretimi: “Planı takip eden ama limitsiz delirmeyen komut”

Holonomic için tipik üretim:

- Pose → lookahead vektörünü world frame’de al: `d = p_L - p`
    
- Yön = `d / ||d||`
    
- Hız büyüklüğü:
    
    - planın schedule’ından gelen feedforward: “Δt’de şu kadar mesafe” → nominal hız
        
    - ama `v_nom`, `v_max` ile sınırla
        
    - köşede curvature yüksekse hız düşür (yoksa köşe dışına taşar)
        

`ω_ref` için de “yaw’ı hareket yönüne” ya da “bir sonraki segment heading’ine” nazikçe çekiyorsun; `ω_max` ile sınırlı.

Özet: PathFollower “sadece geometrik gitme” değil, **zaman çizelgesine sadık** gitme üretir.

---

### 4) Edge case’ler: gerçek hayatta planlar kusursuz değildir

PathFollower’ın “olgunluk” kısmı burada:

- **Goal reached:** `(pos_tol, yaw_tol)` içinde **K tick üst üste** kal → goal event, planı temizle, `Idle` state
    
    - Bu K tick şartı “goal chatter”ı keser.
        
- **Replan (version artışı):**
    
    - Yeni plan geldiğinde “i = 0”dan başlamazsın.
        
    - Mevcut pozunu yeni path’e **projeksiyon**la, en yakın index `i’` bulursun.
        
    - Schedule’ı `max(t, t0')` gibi yeniden kurarsın.
        
    - Heading flip olmasın diye `ω` değişimini sınırlarsın (blend).
        
- **Schedule drift aşırı olursa:** hata M tick sürerse “replan iste” (blocked state dahil).
    
- **Next slot blocked olursa:** dur (`v=0`), replan iste, `Blocked`.
    

---

## ORCA ile ilişki: “ben istedim, ORCA güvenli yaptı”

Burada kritik felsefe şu:

- PathFollower: “planı takip etmek için en iyi niyetli hız” = `u_ref`
    
- ORCA: “çarpışmasız en yakın hız” = `u_cmd` (genelde `u_ref`’e yakın, bazen çok farklı)
    

Eğer `||u_cmd - u_ref||` sürekli büyüyorsa:

- plan çok sıkışık,
    
- lookahead çok küçük,
    
- veya schedule çok agresif (Δt çok küçük / hız limit üstü istiyor) demektir.
    

Bu yüzden telemetry şart.

---

## Telemetry niye bu kadar detaylı?

Çünkü bu sistemde “neden agent saçmaladı” sorusu genelde 3 yerden çıkar:

1. PathFollower yanlış index seçti (time sync / slack)
    
2. PathFollower doğru seçti ama çok agresif referans verdi (curvature / limits)
    
3. ORCA sürekli budadı (crowding / bottleneck)
    

Log’lar (plan_index, lookahead_index, cross_track_error, schedule_delta, |u_ref|, |u_orca|) bunu doğrudan teşhis eder.

---

## #todo list neyin haritası?

Bu plan aslında seni “önce kablolama + doğru veri yapısı, sonra hız üretimi, sonra replans/robustness” şeklinde ilerletiyor.

- **Phase 1:** sözleşmeler, buffer, versioning, goal/idle → “iskelet”
    
- **Phase 2:** lookahead + holonomic velocity → “ilk gerçek davranış”
    
- **Phase 3:** replan blend + error monitor → “simde kırılmayan davranış”
    
- **Phase 4:** tick loop sıralaması + RViz/CSV → “debug edilebilirlik”
    
- **Phase 5:** acceptance testler → “bu iş gerçekten çalışıyor mu?”
    

Bu sırayla gitmenin avantajı: her faz sonunda “tamam, bu katman bitti” diyebileceğin net checkpoint’ler var.

---

## Bir cümlelik öz

PathFollower, zaman damgalı path’i **/clock ile senkronlayıp**, lookahead ile **akıcı bir u_ref** üreten, replanda **yumuşak geçiş** yapan ve hata büyürse **replan tetikleyen**; ORCA’ya “tercih edilen hız” sağlayan deterministik takipçidir.




### 1) “+2 time slack” yaklaşımı nasıl?

**Pratikte işe yarar** çünkü:

- Küçük gecikmelerde (ORCA itti, köşede yavaşladın, integrator clamp’ledi) bir anda hız zıplatmadan yeniden hizalanırsın.
    
- Rezerve edilmiş zaman-slot mantığı bozulmaz (çok geriye düşmediysen).
    

Ama riskleri var:

- Plan çok sıkıysa (Δt küçük, hız limitine yakın) sürekli “2 step telafi” denemeye çalışıp **kontrolü agresifleştirebilir**.
    
- Kalabalıkta ORCA sürekli buduyorsa, sen her tick “yetişmeye çalışma” moduna girersin. Bu da ORCA ile kavga demek.
    

O yüzden: **±2 step sabit slack** iyi bir _default_, ama bunu koşullu yapmanı öneririm: “küçük sapma” için kullan, “büyük sapma” için daha temkinli mod.

---

### 2) Time slack’ı neye göre seçmeliyim?

Bir iki sağlam kural:

**A) Slack = “takvim hatasını absorbe edecek kadar”, ama “hız limitlerini delirtmeyecek kadar küçük”**

- Δt’yi düşün: Δt = 0.1s ise 2 step = 0.2s tolerans.
    
- Δt = 0.5s ise 2 step = 1.0s tolerans (daha büyük oynama).
    

Yani slack’ı **saniye cinsinden sabitleyip step’e çevirmek** daha tutarlı:

- örnek: `time_slack_sec = 0.2–0.4s`
    
- `slack_steps = round(time_slack_sec / Δt)`
    
- clamp: min 1, max 5 gibi.
    

**B) ORCA farkı büyüdükçe slack’ı büyütme (yetişmeye çalışma, uyum sağla)**

- Eğer sürekli `||u_cmd - u_ref||` büyükse, “ben yetişeceğim” diye ittirmenin anlamı yok; sıkışıklık var.
    
- Bu durumda slack’ı biraz artırmak veya “takvimden ziyade geometrik takip”e yaklaşmak daha stabil.
    

**C) Büyük geride kaldıysan “slack yetmez”, başka mod**  
Mesela:

- `abs(schedule_delta_steps) <= slack_steps` → slack ile düzelt
    
- `abs(schedule_delta_steps) > slack_steps` → “catch-up” yerine:
    
    - hedefi biraz ileri al (lookahead artır),
        
    - hız yine limit içinde kalsın,
        
    - gerekiyorsa “replan iste” (özellikle rezervasyon/sıkışıklık senaryosunda)
        

---

### 3) “Spatial error” ne?

Spatial error = “hangi index’i seçersem ben fiziksel olarak path’e en yakın olurum?” ölçüsü.

Time-index `i_nom` sana takvimde nerede olman gerektiğini söyler. Ama sen gerçek hayatta belki **i_nom’un biraz gerisinde** ya da **ilerisinde** bir noktaya daha yakınsın.

Slack penceresinde (ör: i_nom-2 … i_nom+2) her aday index için şunu hesaplıyorsun:

- `p_i`: path’in i’nci waypoint pozisyonu
    
- `p`: robotun mevcut pozisyonu
    
- **spatial error** (en basit hali):  
    [  
    e_i = ||p - p_i||  
    ]  
    (Öklid mesafesi)
    

Sonra penceredeki index’lerden **e_i en küçük olanı** seçiyorsun. Yani:

> “Takvime göre 10’dayım ama fiziksel olarak 9’a daha yakınım → 9’u seç, aşırı hızlanma.”

Daha iyi (ama biraz daha hesaplı) versiyon:

- waypoint’e değil, **segment’e mesafe** (cross-track error):  
    Robotun, (i→i+1) segmentine olan dik mesafesi. Bu daha “yola yakın mıyım” ölçer, waypoint’e takılmaz.
    

Ama başlangıç için waypoint mesafesi yeterli.

---

### 4) Önerilen net politika (deterministik ve basit)

- `i_nom = round((t - t0)/Δt)`
    
- `window = [i_nom - slack_steps, i_nom + slack_steps]` (clamp 0..N-1)
    
- `i = argmin_{j in window} ||p - p_j||`
    
- Ek güvenlik:
    
    - Eğer `i < last_i - 1` gibi geriye büyük zıplama olursa (noise yüzünden) izin verme → `i = max(i, last_i)` (monotonic ilerleme)
        
    - Eğer `i` seçimi sürekli ileri zıplıyorsa (her tick +3 vs.), slack’ı küçült ya da “ahead” durumunda `i = min(i, last_i+1)` ile yumuşat.
        

Bu, “planı takip ederken indeks seçimi yüzünden çıldırma” problemlerinin çoğunu keser.

---

### 5) “Her planın gerisine düştüğünde +2 slack”ı iyileştiren küçük tweak

Sabit +2 yerine:

- Normalde: `slack_steps = 2`
    
- Eğer `speed` düşük veya ORCA sapması büyükse: `slack_steps = 3-4`
    
- Eğer düz hat ve hız yüksekse: `slack_steps = 1-2`
    

Bunu bile yapınca sistem çok daha “insan gibi” davranıyor: sıkışıkta takvime saldırmıyor, açık alanda disiplinli.




### 1) Neden lookahead var?

Eğer her tick’te sadece `plan_index i` waypoint’ine doğru gidersen:

- waypoint’e yaklaşınca yön vektörü hızlı değişir → **zigzag / salınım**
    
- köşelerde “son anda dönme” olur → **overshoot**
    
- ORCA devredeyse bu daha da kötüleşir (çünkü her an küçük bir düzeltme alırsın)
    

Lookahead ile hedefi biraz ileri alırsın; robot daha “yumuşak” bir hat izler.

---

## 2) Lookahead index nedir?

Elinde zamanla eşleşmiş bir index var: `i` (time-aligned index).  
Lookahead index şudur:

[  
i_{LA} = clamp(i + L, 0..N-1)  
]

- `L` = lookahead_steps (kaç adım ileri bakacağın)
    
- `N` = waypoint sayısı
    

Sonuç: hedef noktan `p[i_LA]` olur. Hız vektörünü `p[i_LA] - p_robot` doğrultusunda üretirsin.

---

## 3) `L` nasıl seçilir? (en önemli kısım)

`L` sabit olabilir ama adaptif olması çok daha stabil. Mantık:

- **Hız yükseldikçe** daha ileri bak (daha yumuşak)
    
- **Köşelerde/sonda** daha az ileri bak (daha kontrollü)
    

### Basit adaptif formül (iyi starter)

- `L = clamp(L_min + k * |v_ref|, L_min..L_max)`
    

Burada:

- `|v_ref|` senin nominal hızın (veya son komut büyüklüğü)
    
- `k` hız başına kaç step ekleyeceğin
    

Örnek sezgisi:

- dururken L küçük (2–3 step)
    
- hızlanınca L büyür (5–10 step)
    

### Δt’ye dikkat (step → saniye)

Lookahead’ı “step” yerine “saniye” gibi düşünmek daha tutarlı:

- `T_look = 0.5 s` gibi hedefle
    
- `L = round(T_look / Δt)`
    

Sonra bunu hızla azıcık modüle edebilirsin.

---

## 4) Köşe / eğrilik (curvature) ile lookahead

Köşede çok ileri bakarsan robot köşeyi “kestirir” ve path dışına taşar. Bu yüzden:

- segment heading değişimi büyükse (`Δheading` yüksek):
    
    - `L` küçült
        
- düz gidiyorsa:
    
    - `L` büyüt
        

Pratik sinyal:

- `heading(p[i]→p[i+1])` ile `heading(p[i+1]→p[i+2])` farkı büyük mü?
    

---

## 5) Sona yaklaşınca ne olur?

`i_LA` hiçbir zaman path’i aşmamalı:

- `i_LA = min(i+L, N-1)`
    

Sona gelince lookahead hedefi zaten `N-1` olur, bu da “goal’a doğru yaklaşma” moduna doğal geçiş sağlar. Ayrıca goal zone’da hızını ramp’le sıfıra çekersin (stop window).

---

## 6) Time-index ile lookahead arasındaki ilişki

Senin sistemin “schedule-aware”. O yüzden lookahead iki şeye birden hizmet ediyor:

1. **Geometrik yumuşatma:** robotu salınımsız götürmek
    
2. **Zaman/rezervasyon uyumu:** `i` takvime göre nerede olacağını temsil ediyor
    

Buradaki kritik nokta:  
Lookahead seçmek **takvim index’ini (i)** değiştirmez, sadece **hedef noktayı** ileriden seçer.

- Takvim uyumu: `i` (time sync)
    
- Kontrol hedefi: `i_LA` (lookahead)
    

Telemetride ikisini ayrı log’laman bu yüzden altın değerinde.

---

## 7) Mini örnek

- Δt = 0.2s
    
- Şu an t’ye göre `i = 20`
    
- `L_min=2, L_max=10`
    
- hız ~ 1 m/s → diyelim `L=6`
    

O zaman:

- `i_LA = 26`
    
- hedef = `p[26]`
    
- `u_ref` yönü = `(p[26] - p_robot)` world frame
    

Düz yolda daha az zigzag, köşede `Δheading` artınca `L` düşer.

---

Kısa kural: **Lookahead = “daha stabil takip için ileriyi hedefle”**.  



---

## 1) Üreteceğin şey: `u_ref = (v_x, v_y, ω_ref)` (world frame)

Elinde:

- robot pozu: `p = (x, y)`, yaw: `θ`
    
- lookahead noktası: `p_L = (x_L, y_L)`
    
- limitler: `v_max`, `ω_max`, (varsa) `a_max`, `α_max`
    
- zaman adımı: `dt` (sim tick) ve plan adımı `Δt`
    

### 1.1 Yön vektörü

Önce hedefe doğru yön:

- `r = p_L - p`
    
- `d = ||r||`
    
- `e_hat = r / max(d, eps)`
    

Bu `e_hat` dünya koordinatında “gitmek istediğin yön”.

---

![[Pasted image 20251228091636.png]]
![[Pasted image 20251228091659.png]]
![[Pasted image 20251228091717.png]]
![[Pasted image 20251228091727.png]]


```
1) r = p_L - p ; d = ||r|| ; e_hat = r / max(d, eps)
2) v_plan = ||p[i+1]-p[i]|| / Δt
3) v_raw = v_plan + k_p*d
4) v_raw *= turn_slowdown(Δφ)
5) v_raw *= goal_slowdown(d_goal)
6) v_ref_mag = clamp(v_raw, 0, v_max)
7) v_ref_mag = accel_limit(v_prev_mag, v_ref_mag, a_max, dt)
8) (v_x, v_y) = v_ref_mag * e_hat
9) θ_des = blend(θ_path, atan2(v_y,v_x), λ(v_ref_mag))
10) ω_ref = kθ*wrap(θ_des - θ)
11) ω_ref = clamp(ω_ref, -ω_max, ω_max)
12) ω_ref = ang_accel_limit(ω_prev, ω_ref, α_max, dt)

```





---

## 1) PathFollower için parametre seti

### A) Zaman / plan senkronu

- `time_slack_steps` **veya** daha iyi: `time_slack_sec` (sonra `round(sec/Δt)` ile step’e çevir)
    
- `index_monotonic` (bool): index’in geriye zıplamasını engelle (genelde `true`)
    
- `max_index_jump_per_tick` (opsiyonel): bir tick’te en fazla kaç index ileri gidebilirsin (ör. 1–2)
    

### B) Lookahead

- `lookahead_min_steps`
    
- `lookahead_max_steps`
    
- `lookahead_time_sec` (çok iyi bir parametre; `L ≈ lookahead_time_sec/Δt`)
    
- `lookahead_speed_gain` (hıza göre L büyütmek için)
    

### C) Hız profili ve limitler

- `v_nom` (takvimle uyumlu nominal hız üst sınırı gibi)
    
- `v_max` (hard cap)
    
- `a_max` (referans ivme limiti; integrator clamp’lese bile follower’da yumuşatmak iyi)
    
- `w_max` (ω_max)
    
- `alpha_max` (açısal ivme limiti)
    

### D) Kontrol kazançları / davranış şekli

- `k_p_pos` (hedefe uzaklık → hız katkısı)
    
- `k_theta` (yaw hatası → ω)
    
- `yaw_mode` (enum gibi düşün): `vel_heading`, `path_heading`, `blend`
    
- `yaw_blend_speed` (blend modunda hız eşik/gain)
    

### E) Köşe / eğrilik yavaşlatma

- `turn_slowdown_gain` (|Δheading| büyüdükçe hız düşürme)
    
- `min_turn_speed` (köşede sıfıra gömülmesin diye, opsiyonel)
    

### F) Goal / durma

- `pos_tol`
    
- `yaw_tol`
    
- `hold_ticks_at_goal`
    
- `stop_window_dist` (goal’a şu mesafede hız ramp-to-zero başlasın)
    
- `v_min_stop` (çok küçük hızları direkt 0’a yuvarlamak için)
    

### G) Replan / hata izleme

- `replan_cross_track_threshold`
    
- `replan_cross_track_ticks`
    
- `replan_lag_margin_steps`
    
- `replan_lag_ticks`
    
- `stall_progress_eps` (son S tick’te goal mesafesi ne kadar azalmazsa “stall”)
    
- `stall_ticks`
    
- `replan_cooldown_sec`
    
- `blocked_confirm_ticks`
    

### H) Replan blend (yeni version gelince)

- `blend_on_replan` (bool)
    
- `blend_max_yaw_rate` (replan sonrası yönü yumuşatmak)
    
- `project_to_path_window` (projeksiyonda kaç segment bakayım)
    
- `schedule_reset_policy` (genelde `t0' = max(now, new.t0)` gibi)
    

### I) Frame sözleşmesi (çok kritik)

- `output_frame = map/world` (holonomic u_ref world frame)
    
- `path_frame` (path’in frame’i; mismatch olursa transform gerekir)
    

---

## 2) Hangi fonksiyonlarım olmalı?

Bunu “Agent başına state tutan” bir sınıf gibi düşün.

### Veri yapıları

**`PlanBuffer` (agent başına):**

- `version`
    
- `t0`
    
- `dt_plan = Δt`
    
- `poses[]` (waypoint listesi)
    
- yardımcılar:
    
    - `indexAtTime(t) -> i_nom`
        
    - `clampIndex(i)`
        
    - `nearestIndex(position) -> i_near` (projeksiyon için)
        
    - `segmentHeading(i)`
        

**`FollowerState` (agent başına):**

- `mode` = `Idle | Waiting | Executing | Blocked | GoalHold`
    
- `i_track` (seçilen takip index’i)
    
- `i_lookahead`
    
- `u_ref_prev` (v_prev_mag, ω_prev)
    
- sayaçlar: `goal_hold_count`, `lag_count`, `stall_count`, `replan_cooldown_timer`
    
- `last_goal_dist`
    

### Tick fonksiyon zinciri (en temiz ayrım)

1. `onNewPlan(agent, plan_msg)`
    
    - version kontrolü (stale reject)
        
    - replan ise `handleReplanBlend(...)`
        
2. `computeIndexWithSlack(agent, t_now, pose_now) -> i_track`
    
    - `i_nom = indexAtTime(t_now)`
        
    - `[i_nom-slack .. i_nom+slack]` penceresinde **spatial error** min yapanı seç
        
    - opsiyonel monotonic kural
        
3. `selectLookaheadIndex(agent, i_track, v_hint) -> i_LA`
    
    - `L = f(speed, lookahead_time_sec, min/max)`
        
    - `i_LA = clamp(i_track + L)`
        
4. `computeRefVelocityHolonomic(agent, pose, i_track, i_LA, t_now) -> (v_x, v_y)`
    
    - yön: `e_hat = (p[i_LA]-p)/||...||`
        
    - `v_plan = ||p[i+1]-p[i]|| / Δt`
        
    - `v_raw = v_plan + k_p_pos * dist_to_LA`
        
    - `v_raw *= turnSlowdown(i_track)`
        
    - `v_raw *= goalSlowdown(dist_to_goal)`
        
    - `v_mag = clamp(v_raw, 0, v_max)`
        
    - `v_mag = accelLimit(v_prev, v_mag, a_max)`
        
    - `(v_x, v_y) = v_mag * e_hat`
        
5. `computeOmegaRef(agent, pose_yaw, v_x, v_y, i_track) -> ω_ref`
    
    - `θ_des` (vel/path/blend)
        
    - `ω_raw = k_theta * wrap(θ_des - θ)`
        
    - `ω = clamp(ω_raw, -w_max, +w_max)`
        
    - `ω = angAccelLimit(ω_prev, ω, alpha_max)`
        
6. `updateModeAndEvents(agent, pose, t_now)`
    
    - `t_now < t0` → `Waiting` + u_ref=0
        
    - goal toleransları + `hold_ticks_at_goal`
        
    - blocked sinyali varsa `Blocked`
        
    - `checkReplanTriggers(...)` → replan flag
        
7. `publishTelemetry(agent, …)` + `publishMarkers(agent, …)` (opsiyonel)
    

### Hata metrik fonksiyonları (replan için)

- `computeCrossTrackError(pose, path, i_track)` (segment’e dik mesafe)
    
- `computeLagSteps(t_now, i_track)` (i_nom - i_track)
    
- `computeProgress(d_goal_now, d_goal_prev)` (stall tespiti)
    

---

## 3) ORCA ayrı ROS paketiyse “control vel yayınlamalı mıyım?”

**Evet — ORCA ayrı process/package olacaksa bir “preferred velocity” mesajı yayınlaman gerekir.**  
Ama şuna dikkat: Bu mesaj **/cmd_vel** olmamalı. /cmd_vel genelde “son uygulanacak komut”tur. Seninki “tercih” (`u_ref`).

### Önerilen topic sözleşmesi (çok net)

- PathFollower → ORCA:  
    **`/agents/<id>/preferred_velocity`** (`geometry_msgs/TwistStamped`)
    
    - `header.stamp = sim_time`
        
    - `header.frame_id = "map"` (world frame olduğunu açıkça yaz)
        
    - `twist.linear.x = v_x`, `twist.linear.y = v_y`, `twist.angular.z = ω_ref`
        
- ORCA → Integrator (veya WorldNode):  
    **`/agents/<id>/orca_velocity`** (`geometry_msgs/TwistStamped`)
    
    - aynı frame/stamp mantığı
        
- Integrator → Sim/Robot:  
    **`/agents/<id>/cmd_vel`** (`geometry_msgs/Twist` veya `TwistStamped`)
    

### ORCA’nın başka neye ihtiyacı var?

ORCA sadece preferred velocity ile yetinmez; diğer ajanların:

- pozisyonları
    
- mevcut hızları
    
- yarıçapları/footprint
    
- (varsa) öncelik/weight  
    bilgisine ihtiyaç duyar.
    

Bunu iki yoldan birine bağlarsın:

**Yol 1 (tavsiye):** WorldModel tek topic yayınlar

- `/world/agents_state` (custom msg veya `nav_msgs/Odometry[]` benzeri)
    
- ORCA bu topic + preferred_velocity’leri dinler.
    

**Yol 2:** ORCA’ya servisle snapshot çekmek

- ORCA her tick “state snapshot” ister (genelde daha karmaşık ve gecikmeye açık).
    

Multi-agent simde genelde **Yol 1** daha akıcı.

### Plan version / index bilgisini ORCA’ya göndermeli misin?

ORCA’nın çarpışma çözmesi için şart değil. Ama debug için altın:

- Telemetry’de `plan_version`, `i_track`, `i_LA`, `|u_ref|`, `|u_cmd|` zaten log’lanacak.
    
- ORCA’ya ek metadata geçirmek istiyorsan `TwistStamped` yetmez; küçük bir custom msg ile:
    
    - `agent_id`, `plan_version`, `i_track`, `i_LA`  
        eklemek güzel olur.
        

---

## 4) Minimal entegrasyon sırası (tick loop)

WorldNode içinde (veya koordinatör node’da) ideal sıra:

1. `/clock` snapshot al
    
2. PathFollower: her agent için `u_ref` üret (ve yayınla)
    
3. ORCA node: `u_ref` + world state → `u_cmd` yayınlar
    
4. Integrator: `u_cmd` (yoksa fallback `u_ref`) → clamp → uygula
    

> “fallback” önemli: ORCA down olursa sistem yine yürüsün.

---

## 5) Son bir netlik: nav_msgs/Path’te t0/Δt/version nasıl taşınacak?

`nav_msgs/Path` standardında version alanı yok. Zaman damgası ise genelde `poses[i].header.stamp` ile taşınır. En temiz çözüm:

- Her `PoseStamped` içine planlanan zamanı koy (stamp)
    
- `t0 = poses[0].header.stamp`
    
- `Δt` = medyan(poses[i+1].stamp - poses[i].stamp)
    
- version için ya custom msg, ya da `Path` ile beraber ayrı bir `std_msgs/UInt32` topic (aynı timestamp) kullan
    

---

İstersen bir sonraki adım olarak bunu **tam bir ROS interface dokümanı** gibi (topic isimleri + message tipleri + frame kuralları + rate/clock) tek sayfaya indirgerim; ORCA paketini yazacak kişiyle “yanlış anlaşılma” ihtimalini sıfıra çeker.


# PathFollower (Schedule-Aware) → ORCA Preferred Velocity Üretimi

_Bu doküman: sistemde PathFollower’ın ne yaptığını, hangi verileri kullandığını, nasıl index/target seçtiğini, nasıl `u_ref` ürettiğini ve ORCA’ya nasıl yayın yaptığını anlatır. Obsidian uyumlu Markdown._

---

## 0) Bağlam: Bu mimaride PathFollower ne işe yarıyor?

Sistemde “router” her agent için **zaman damgalı** bir plan veriyor: `nav_msgs/Path`.

- PathFollower’ın görevi:  
    **(plan + sim-time + agent state)** → her tick’te **preferred velocity** üretmek:  
    `u_ref = (v_x, v_y, ω)` (holonomic, world frame)
    
- ORCA’nın görevi:  
    `u_ref`’i alır, çarpışma riskine göre **collision-free** bir hız `u_cmd` üretir.
    
- Integrator’ın görevi:  
    `u_cmd`’i (veya ORCA yoksa `u_ref`’i) **limitler ve uygular**.
    

> Önemli: Bu sürümde PathFollower **agent.setControl() yapmaz**. Sadece ORCA’ya publish eder.

---

## 1) Veri sözleşmeleri (inputs/outputs)

### 1.1 Input: `nav_msgs/Path` (timedPath)

Router’ın assigned path’i: `timedPath = nav_msgs/Path`

`nav_msgs/Path` içeriği:

- `path.header.stamp` → **t0** (plan başlangıç zamanı)
    
- `path.poses[i].header.stamp` → ideally `t0 + i*Δt` (opsiyonel ama çok iyi)
    
- `path.poses[i].pose.position` → waypoint koordinatı
    

> `nav_msgs/Path` mesajında `dt_plan` alanı yok, bu yüzden `Δt`yi stamp farklarından çıkarıyoruz.

### 1.2 Input: Agent state

Agent’ın runtime state’i:

- `pose_now = agent.getPose()` → `Pose(x, y, theta)` (world/map frame)
    
- `twist_now = agent.getTwist()` → `(wx, wy, omega)` (actual, integrator çıkışı)
    
- limitler:
    
    - `v_max = agent.getLimSpeed()`
        
    - `a_max = agent.getLimAccel()`
        
    - `w_max = agent.getLimTurn()`
        
    - `alpha_max = agent.getAlphaMax()`
        

### 1.3 Input: sim time (`/clock`)

- `current_t` = sim time (float saniye)
    
- `dt_sim` = sim tick delta time:
    
    - `dt_sim = current_t - prev_t`
        

### 1.4 Output: ORCA’ya yayın

- Topic: `/orca/<agent_id>/preferred_velocity`
    
- Msg: `geometry_msgs/TwistStamped`
    
- Frame: `header.frame_id = "map"` (world frame)
    
- İçerik:
    
    - `twist.linear.x = v_x`
        
    - `twist.linear.y = v_y`
        
    - `twist.angular.z = ω_ref`
        

---

## 2) Plan Buffer (agent başına state)

PathFollower her agent için planı ve takip state’ini `plan_buffer` içinde tutar:

```python
plan_buffer[agent_id] = {
  "version": int,
  "t0": float,
  "dt_plan": float,
  "poses": PoseStamped[],
  "N": int,
  "last_i": int,      # monotonic index takibi
  "frame_id": str,
}
```

### 2.1 dt_plan (Δt) nasıl bulunur?

`Δt`, waypoint stamp farklarının medyanı:

`Δt = median( poses[i+1].stamp - poses[i].stamp )`

Stamp yoksa fallback: `dt_plan_default` (örn 0.2s).

---

## 3) Zaman senkronu: “plan index’i” nasıl seçiyoruz?

### 3.1 Nominal index (schedule index)

Sim time’dan plan index’i:

`i_nom = round((current_t - t0) / dt_plan)`

Aralığa clamp:

- `i_nom = clamp(i_nom, 0, N-1)`
    

### 3.2 Time slack penceresi

Planlar kusursuz değil; küçük sapmaları tolere ediyoruz.

- `time_slack_steps = round(time_slack_sec / dt_plan)`
    
- pencere:
    
    - `window = [i_nom - slack, ..., i_nom + slack]` (clamp’li)
        

### 3.3 Spatial error ile en iyi index

Slack penceresindeki her index için, o waypoint’in pozisyonu ile robot pozisyonu arasındaki mesafeyi ölç:

`e(i) = || p_i - p_robot ||`

En küçük hatayı veren index:

`i_min = argmin_{i in window} e(i)`

### 3.4 Monotonic index

Index’in geri gitmesi “zaman çizelgesi” açısından kötü sürprizler yaratır.

- `i_best = max(i_min, last_i)` (monotonic açıkken)
    
- sonra `last_i = i_best`
    

---

## 4) Lookahead index (neden var, nasıl seçiliyor?)

### 4.1 Ne işe yarar?

`i_best` “şu an nerede olmalıydım?”ı temsil eder.  
Ama sadece `i_best` noktasına koşmak zigzag/titreşim üretebilir.

Lookahead:

- hedef yönü daha stabil yapar
    
- köşe/kalabalık senaryoda ORCA ile daha az kavga eder
    

### 4.2 Nasıl seçiyoruz?

Hız arttıkça ileriye daha çok bakıyoruz:

`L = clamp(L_min + gain * |v_hint|, L_min, L_max)`

- `v_hint` olarak **actual** hız büyüklüğü kullanıyoruz:  
    `v_hint = hypot(twist.wx, twist.wy)`
    
- lookahead index:
    
    - `i_LA = min(i_best + L, N-1)`
        

---

## 5) Referans hız üretimi (v_x, v_y)

### 5.1 Yön (unit vector)

Lookahead noktasına yön:

- `r = p_LA - p_robot`
    
- `d = ||r||`
    
- `e_hat = r / max(d, eps)` (yön birim vektörü)
    

### 5.2 Plan feedforward hız: v_plan

Schedule-aware hız büyüklüğü:

`v_plan = || p[i_best+1] - p[i_best] || / dt_plan`

> Bu “takvimin beklediği” hızdır. Lookahead’e göre hesaplamıyoruz.

### 5.3 Hata düzeltme (P terimi)

Lookahead’e uzaklık:

`d_LA = ||p_LA - p_robot||`

Hız büyüklüğüne küçük feedback ekliyoruz:

`v_raw = v_plan + k_p * d_LA`

- `k_p` birimi `1/s`
    
- default başlangıç: `k_p ≈ 0.6 – 1.0`
    

### 5.4 Köşe yavaşlatma (turn slowdown)

`i_best` civarında iki segmentin heading farkını al:

- `h1 = heading(p[i] -> p[i+1])`
    
- `h2 = heading(p[i+1] -> p[i+2])`
    
- `dphi = wrap(h2 - h1)`
    

Yavaşlatma çarpanı:

`s_turn = 1 / (1 + k_turn * |dphi|)`

Uygula:

`v_raw = v_raw * s_turn`

### 5.5 Goal yaklaşımı (stop window + braking)

Goal mesafesi:

`d_goal = || p_goal - p_robot ||`

Stop window faktörü:

`s_stop = clamp(d_goal / d_stop, 0..1)`

Braking limiti (a_max ile tutarlı):

`v_brake = sqrt(2 * a_max * d_goal)`

Goal limiti:

`v_raw = min(v_raw * s_stop, v_brake)`

### 5.6 Clamp + ivme limiti

Hard speed clamp:

`v_raw = clamp(v_raw, 0, v_max)`

Tick bazlı ivme limiti:

`v_mag = v_prev + clamp(v_raw - v_prev, -a_max*dt_sim, +a_max*dt_sim)`

Son lineer velocity (world frame):

- `v_x = v_mag * e_hat.x`
    
- `v_y = v_mag * e_hat.y`
    

---

## 6) Omega (ω_ref) üretimi

Amaç: robot yönünü “istediğimiz heading”e yumuşakça yaklaştırmak.

### 6.1 İstenen heading: path vs velocity blend

- path heading:
    
    - `θ_path = heading(p[i_best] -> p[i_best+1])`
        
- velocity heading:
    
    - `θ_vel = atan2(v_y, v_x)` (hız küçükse fallback `θ_path`)
        

Blend:

- `λ = clamp(v_mag / v_blend, 0..1)`
    
- `θ_des = angle_lerp(θ_path, θ_vel, λ)`
    

### 6.2 P kontrol + limitler

Yaw error:

`e_θ = wrap(θ_des - θ_now)`

Raw omega:

`ω_raw = k_θ * e_θ`

Clamp:

`ω_raw = clamp(ω_raw, -w_max, +w_max)`

### 6.3 Açısal ivme limiti

`ω_ref = ω_prev + clamp(ω_raw - ω_prev, -alpha_max*dt_sim, +alpha_max*dt_sim)`

### 6.4 Goal’da ω azalt

Stop window ile ω’yu da yumuşat:

`ω_ref = ω_ref * s_stop`

---

## 7) ORCA’ya publish akışı

Her tick:

1. `load_plan(world_model)`
    
    - assigned path’leri okur
        
    - `plan_buffer` günceller
        
2. Her agent için:
    
    - `(v_x, v_y, ω_ref) = compute_ref_control(agent, current_t, dt_sim)`
        
    - `TwistStamped` olarak publish:
        
        - topic: `/orca/<agent_id>/preferred_velocity`
            
        - frame: `"map"`
            

> ORCA down ise bu node sadece publish eder; sistemde fallback’i integrator/world tarafı yönetir.

---

## 8) Parametreler (başlangıç default’ları)

### Time / sync

- `time_slack_sec = 0.3s`
    

### Lookahead

- `L_min = 2`
    
- `L_nom = 7`
    
- `L_max = 12`
    
- `v_nom = 1.0 m/s`
    
- `lookahead_speed_gain = (L_nom - L_min)/v_nom`
    

### Hız/goal

- `k_p = 0.6 1/s`
    
- `stop_window_dist = 0.6 m`
    

### Köşe

- `k_turn = 1.0`
    

### Heading/omega

- `k_theta = 2.0 1/s`
    
- `v_blend = 0.5 * v_nom`
    

### Fallback defaults

- `dt_plan_default = 0.2s` (stamp yoksa)
    
- `dt_sim` sim clock’tan (current_t - prev_t)
    

---

## 9) Yaygın hatalar (ve bizdeki çözümler)

- **Frame confusion:** preferred velocity world frame’de yayınlanır (`frame_id="map"`).
    
- **dt_plan vs dt_sim karışması:**
    
    - `dt_plan` → plan index ve v_plan için
        
    - `dt_sim` → ivme limitleri için
        
- **goal’da titreme:** stop window + ω scaling + braking limit ile azalır.
    
- **index zıplaması:** monotonic `last_i` ile engellenir.
    
- **lookahead’ten hız türetmek:** yapılmaz; hız schedule segmentten gelir.
    

---

## 10) Minimal tick pseudo-code

```python
# tick start
current_t = clock.now()
dt_sim = current_t - prev_t
prev_t = current_t

pathFollower.load_plan(world_model)

for agent in world_model.agents:
    u_ref = pathFollower.compute_ref_control(agent, current_t, dt_sim)
    pathFollower.publish_orca(agent_id, u_ref, current_t)
```

---

## 11) “Ne yaptık?” özeti (tek paragraf)

Router’dan gelen zaman-damgalı `nav_msgs/Path` planını her agent için buffer’da tutuyoruz. Sim time’a göre nominal plan index’i çıkarıyor, küçük bir slack penceresinde robotun pozisyonuna en iyi uyan index’i seçiyoruz (monotonic ilerleme ile). Bu index’ten lookahead ile bir hedef nokta seçip hedefe yön vektörü çıkarıyoruz. Hız büyüklüğünü planın lokal segment hızından (`v_plan`) başlatıp küçük bir P düzeltme, köşe yavaşlatma ve goal frenleme ile şekillendiriyoruz; sonra `v_max/a_max` ile sınırlıyoruz. Yaw rate `ω_ref` için path heading ve velocity heading’i hız bazlı blend edip P kontrol + `w_max/alpha_max` limitleri uyguluyoruz; goal yakınında ω’yu da indiriyoruz. Sonuçta her tick `u_ref=(v_x,v_y,ω)` üretilip ORCA’nın kullanacağı `preferred_velocity` olarak yayınlanıyor.

---

İstersen bir sonraki doküman parçası olarak Obsidian’a koymalık **“Telemetry alanları ve debug checklist”** bölümü de ekleyebilirim (ORCA ile fark analizi, schedule lag grafiği, köşe testleri vb.).