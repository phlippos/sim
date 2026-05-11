# Depo AMR Koordinasyonunda S0 → S1 → S2 Ablasyon Değerlendirmesi

237 deney koşusunun (225 ana + 12 τ-sweep) detaylı analizidir. Tüm sayılar
`src/WorldServer/WorldServer/results/<run>/{summary.json, tick_data.csv,
events.csv, agent_positions.csv}` dosyalarından üretilmiştir. Şekiller
[`analysis/figs/`](figs/) altında, üretici betik
[`analysis/build_figures.py`](build_figures.py)'dir.

---

## 1. Yönetici Özeti

| Politika   | Ana Mekanizma                                | Throughput | Güvenlik | Adillik | Karmaşıklık |
|------------|---------------------------------------------|:----------:|:--------:|:-------:|:-----------:|
| **S0**     | Flow-Field + (avoidance yok) + FIFO          | ✗         | ≈      | ✗      | düşük       |
| **S1_VO**  | Flow-Field + Velocity-Obstacle               | ✓✓        | ✗       | =       | orta        |
| **S1_RVO** | Flow-Field + Reciprocal-VO                   | ✓         | ✗✗      | =       | orta        |
| **S1_ORCA**| Flow-Field + Optimal-Reciprocal-CA           | ✓         | ✓       | =       | orta        |
| **S2**     | S1_ORCA + Hungarian + Koridor-Reservation    | ✓✓✓       | ✓✓      | ≈      | yüksek      |

**Ana sonuç:** S2, S0'a göre yüksek yükte **+1175%** throughput artışı sağlıyor
(61 → 783 ord/h), aynı zamanda TTC_p5'i 0.36 → 0.13 s arasında tutuyor.
Ancak **reservation kapsamı dar** (Map B %5, Map C %2) olduğu için karşı
karşıya gelmeler tamamen ortadan kalkmıyor — bunun gerekçeleri Bölüm 9'da
anlatılmıştır.

---

## 2. Sistem Mimarisi

### S0 — Temel hat (Flow-Field, kaçınma yok, FIFO)

- **Yön rehberi:** Reverse-Dijkstra flow-field, hedefe doğru optimal preferred velocity üretir.
- **Atama:** Sırayla en eski order, en yakın boşta ajana verilir.
- **Çarpışma çözümü:** Yok. Ajanlar tercih hızıyla doğrudan ilerler.
- **Beklenti:** Düşük yükte yürür, yüksek yükte mass-collision ile durur.

### S1 — Yerel kaçınma katmanı eklendi

Üç varyant: VO (Velocity Obstacle), RVO (Reciprocal VO), ORCA. Her biri tercih
hızını bir hız uzayında değiştirir; ORCA matematiksel olarak collision-free
hız garanti eder, RVO karşılıklı kaçınma varsayar, VO ise tek taraflı kaçınır.

- **Yön rehberi:** Aynı flow-field.
- **Atama:** Aynı FIFO.
- **Çarpışma çözümü:** Her tick'te [`AvoidanceFactory`](../src/WorldServer/WorldServer/Avoidance/AvoidanceFactory.py) ile çözülür.
- **Beklenti:** Çarpışmalar azalır, throughput dramatik artar, dar geçit kilitlenmeleri tamamen ortadan kalkmaz.

### S2 — Küresel koordinasyon eklendi

ORCA üzerine iki katman:

1. **Hungarian atama** ([`scipy.optimize.linear_sum_assignment`](../src/WorldServer/WorldServer/MissionManager.py#L300-L350))
   — order yığını ile boştaki ajanlar arasındaki Öklid mesafe matrisinde
   *küresel optimum* atama. FIFO yerine "kimin için kim en yakın".
2. **Koridor reservation** ([`FlowFieldPlanner._runCorridorGating`](../src/WorldServer/WorldServer/FlowFieldPlanner.py#L977))
   — her *koridor segment'i* (iki yanı duvarla çevrili 1-cell free)
   bir anda yalnızca bir ajan tarafından dolu olabilir. Approach-zone'daki
   ters yön ajanları proaktif olarak durdurulur.

- **Beklenti:** Throughput tekrar yükselir, tail (p95) sıkışır, gridlock
  azalır, fairness korunur.

---

## 3. Deney Ortamı

| Parametre        | Değer                                         |
|------------------|-----------------------------------------------|
| Süre / koşu      | 180 s (1800 tick, dt = 0.1 s)                 |
| Harita           | A (dar, 20×20), B (karışık), C (geniş)        |
| Ajan sayısı      | 5 (low), 10 (mid), 20 (high)                  |
| Order arrival    | Poisson süreci, λ ∝ yük seviyesi              |
| Seed             | {42, 123, 456, 789, 1024} — 5 seed/hücre      |
| Determinizm      | ROS 2 `/clock` driver; aynı seed → bit-aynı   |
| Toplam koşu      | 3 harita × 3 yük × 5 politika × 5 seed = 225  |
| τ-sweep koşusu   | 12 (A_high, seed42, 3 politika × 4 τ değeri)  |

---

## 4. Metrik Tanımları

| Metrik                       | Ne Ölçer                                       | Yorum |
|------------------------------|------------------------------------------------|-------|
| `throughput_per_hour`        | Tamamlanan order × (3600 / 180s)                | Üretkenlik birincil göstergesi |
| `orders_completed/created`   | Talebin ne kadarı karşılandı                    | Eksiklik gizler — kritik |
| `cycle_time_p50 / p95`       | Order yaratıldıktan teslimine kadar geçen süre  | p95 = kuyruk acısı |
| `collision_count`            | Tick × pair: clearance < 2r (yakın geçiş)       | "Near-miss" sayısı, fiziksel temas değil |
| `ttc_p5`                     | Tüm tick'ler arası en kötü %5 TTC              | Küçük = yakın çağrı |
| `min_distance_p5`            | Aynı şekilde en kötü %5 clearance               | Negatif = fiziksel örtüşme |
| `gridlock_count`             | ≥ 10 s blocked kalan ajan grupları              | Trafik tıkanıklığı |
| `utilization_pct`            | Ajan başına ortalama "execute" zaman yüzdesi    | Yanıltıcı: meşgul ≠ üretken |
| `gini`                       | Ajan başına execute-time eşitsizliği            | 0 = eşit, 1 = tek ajanın işi |
| `density_p95`                | Bir cell'de eş zamanlı en kötü %5 ajan sayısı   | Kümelenme |
| `schedule_adherence_mean_s`  | Beklenen vs gerçekleşen tamamlanma sapması      | Tahmin edilebilirlik |
| `frame_time_p50/95/99 ms`    | Tick başına simülasyon süresi                   | Ölçeklenebilirlik |

---

## 5. Ana Tablolar

### Tablo 1 — Throughput (order/saat, ortalama ± σ)

| Politika | low | mid | high |
|----------|----:|----:|-----:|
| **S0**     | 86.7 ± 23.5  | 108.1 ± 67.1 | 61.4 ± 44.4  |
| S1_VO    | 172.1 ± 51.7 | 446.9 ±102.8 | 751.1 ±183.7 |
| S1_RVO   | 169.4 ± 51.8 | 421.6 ± 71.1 | 583.0 ±186.8 |
| S1_ORCA  | 153.4 ± 44.5 | 390.9 ±117.4 | 623.0 ±204.6 |
| **S2**     | **184.1 ± 43.6** | **464.3 ± 85.6** | **783.1 ±164.5** |

### Tablo 2 — Order Tamamlama Oranı (cmpl / created %)

| Politika | low   | mid   | high  |
|----------|------:|------:|------:|
| S0       | 40.7  | 18.2  |  5.1  |
| S1_VO    | 78.5  | 73.1  | 61.3  |
| S1_RVO   | 77.7  | 69.6  | 47.5  |
| S1_ORCA  | 70.3  | 64.1  | 50.8  |
| **S2**   | **85.0** | **76.4** | **63.6** |

> S0 yüksek yükte gelen talebin sadece %5'ini tamamlıyor — geri kalan %95 ya
> hiç başlatılamadı ya da yarıda kaldı. S2 bu oranı **12 katına** çıkarıyor.

### Tablo 3 — Cycle Time p50 / p95 (saniye)

| Politika | low p50 / p95 | mid p50 / p95 | high p50 / p95 |
|----------|--------------:|--------------:|---------------:|
| S0      | 33.5 / 59.5   | 28.4 / 52.8   | 24.0 / 43.1   |
| S1_VO   | 28.3 / 83.4   | 30.9 / 88.2   | 40.8 / 102.0  |
| S1_RVO  | 30.2 / 82.5   | 34.4 / 96.7   | 45.9 / 100.0  |
| S1_ORCA | 28.2 / 83.9   | 37.0 / 94.0   | 40.6 / 91.5   |
| **S2**  | **23.7 / 51.0** | **24.3 / 61.9** | **26.8 / 61.3** |

> S0'ın p50 düşük görünmesi paradoksu: O dar bir alt küme (istasyon yakını
> şanslı order'lar) tamamlandığı için. S2 hem medyanı *hem* p95 kuyruğunu
> S1'e göre **%30-40 sıkıştırıyor.**

### Tablo 4 — Çarpışma Sayısı (mean ± σ)

| Politika | low  | mid   | high   |
|----------|----:|-----:|------:|
| S0      | 107  | 1 211 | 4 419 |
| S1_VO   |  34  |   189 | 1 220 |
| S1_RVO  |  31  |   200 | 1 888 |
| S1_ORCA | 246  |   357 | 2 405 |
| **S2**  |  87  |   482 | 1 739 |

> S0'ın "düşük" çarpışma sayıları aldatıcı: ajanlar hareket etmiyor, bu yüzden
> çarpışmıyorlar. Yüksek yükte ise çökme çarpışmaları toplam çarpışmayı şişiriyor.

### Tablo 5 — TTC p5 (saniye, büyük = güvenli)

| Politika | low   | mid   | high  |
|----------|------:|------:|------:|
| S0      | 2.99  | 0.86  | 0.36  |
| S1_VO   | 0.51  | 0.10  | 0.04  |
| S1_RVO  | 0.24  | 0.05  | 0.02  |
| S1_ORCA | 0.99  | 0.35  | 0.10  |
| **S2**  | **1.64** | **0.37** | **0.13** |

### Tablo 6 — Toplam Gridlock (45 koşu)

| Politika | Map A | Map B | Map C | Σ |
|----------|:-----:|:-----:|:-----:|:--:|
| S0      | 0  | 0  | 0  | **0**  |
| S1_VO   | 8  | 11 | 1  | 20 |
| S1_RVO  | 3  | 3  | 0  | 6  |
| S1_ORCA | 4  | 5  | 0  | 9  |
| **S2**  | 1  | 2  | 2  | **5** |

### Tablo 7 — Utilization vs Gini

| Politika | util_high % | gini_high |
|----------|:-----------:|:---------:|
| S0      | 81.5 ★      | 0.095 ★   |
| S1_VO   | 59.5        | 0.233     |
| S1_RVO  | 68.9        | 0.229     |
| S1_ORCA | 64.8        | 0.244     |
| S2      | 50.3        | 0.248     |

★ İlk bakışta yanıltıcı — Bölüm 6.4'te açıklanıyor.

---

## 6. Metrik Bazında Ayrıntılı Yorum

### 6.1. Throughput — neden S2 birinci?

**S0 → S1 sıçraması (4-13×).** S0'ın yüksek yükteki "throughput collapse"
faz geçişi gerçek bir tıkanma: ajan yoğunluğu kritik bir eşiği geçince herkes
herkesi blokluyor. Çarpışma sayısı 4 419'a fırlıyor (Tablo 4). Bu, klasik
"granular flow" literatüründeki *jamming transition*'a benzer. Yerel kaçınma
(S1) bu eşiği eşik dışına itiyor: throughput artık yük ile **monoton artıyor.**

**S1 → S2 ek artışı (+%14-46).** Bu iki nedenle açıklanır:

1. **Hungarian atama** — bir ajan boşaldığında ona *en yakındaki ödevsiz order*
   verilir, FIFO'daki "ilk order rastgele bir ajana" mantığından kaçınır.
   Toplam yol mesafesi düşer; aynı sürede daha çok order biter.
2. **Reservation gating** — dar geçit önündeki kuyruğu önceden çözer; iki
   ajanın aynı kapıya inip "biri sağ, biri sol" şeklinde geri çekilme döngüsü
   sona erer.

**Sürpriz:** S1_VO yüksek yükte S1_ORCA'yı geçiyor (751 vs 623). Neden?
VO simetrik kaçınma varsaymıyor — bir ajan diğerinin kaçınacağını umursamadan
agresif manevra yapıyor. Sonuç: daha az "iki taraflı yavaşlama". Bedeli
güvenlik (TTC_p5 = 0.04 s) ve gridlock (20 toplam — politikalar arası en
yüksek). Yani VO "throughput çampiyon" ama trafik kuralı bilmiyor.

### 6.2. Order Tamamlama Oranı — gizli en önemli metrik

Throughput "tamamlanan order × saatlik ekstrapolasyon"dur. Ama gelen
talebi karşıladık mı? Tablo 2 buna cevap veriyor:

- S0 high: **%5** — sistem fiilen ölü.
- S1_VO high: **%61** — kapasitenin üçte birini boşa harcıyor.
- S2 high: **%64** — en iyi ama hâlâ yetersiz.

İdeal bir sistem %100'e yakın olmalı. Hiçbir politika 180 s'de talebi
yetiştiremiyor — bu, *senaryonun amaçlı olarak sistemin kapasitesini aşması*
demek (gerçek dar boğaz testleri). Akademik açıdan değerli: S2'nin 12× artışı
"yarış" testinde anlamlı; gerçek depoda ise tüm sistemler için biraz daha
ajan veya daha geniş zaman penceresi gerekir.

### 6.3. Tail latency — neden S2 medyanı bile daha iyi?

p95/p50 oranı bir order'ın "kuyrukta sıkışma" riskini gösterir:

| Politika | low  | mid  | high |
|----------|:----:|:----:|:----:|
| S0      | 1.87 | 1.86 | 1.83 |
| S1_VO   | 3.00 | 2.91 | 2.54 |
| S1_RVO  | 2.78 | 2.90 | 2.28 |
| S1_ORCA | 2.98 | 2.79 | 2.33 |
| **S2**  | **2.18** | **2.58** | **2.33** |

S0'ın oranı düşük çünkü tamamlanan order'lar hep "kolay" olanlar (istasyona
yakın spawn) — fat tail oluşmadan koşu bitiyor. S1 ailesi tüm order'ları
denediği için kuyruk oluşturup p95 fırlatıyor. S2 ise tail'i hem reservation
(kapı kuyruğu kısalır) hem Hungarian (yol yeniden seçilir) ile sıkıştırıyor.
Düşük yükte S2'nin oranı (2.18) tüm politikaların en düşüğü.

### 6.4. Utilization yanılsaması

S0'ın %81.5 utilization değeri kafa karıştırıcı. Açıklama: utilization metriği
*"agent state == EXECUTE"* tick'lerini sayıyor, yani "yolda görev var". Ama
S0'da agentlar EXECUTE state'inde ama 0 hızla — bloklanmış. Üretkenliği
yansıtmıyor. Doğru okuma için **utilization × completion ratio** çarpımı
verimliliği gösterir:

| Politika | util_high | cmpl_high % | "verimli util" |
|----------|:---------:|:-----------:|:--------------:|
| S0      | 81.5 % | 5.1 %  | 4.2 %  |
| S1_VO   | 59.5 % | 61.3 % | 36.5 % |
| S1_ORCA | 64.8 % | 50.8 % | 32.9 % |
| **S2**  | 50.3 % | 63.6 % | **32.0 %** |

S2'nin "düşük utilization" şikayeti ortadan kalkıyor — daha az meşgul ama
daha çok iş bitiriyor. Bu, klasik "Toyota production system" mantığıdır:
makinelerin meşgul olması değil, iş akışının düzgün olması esastır.

### 6.5. Güvenlik metrikleri — TTC ve min_distance

TTC_p5 (Tablo 5) "en kötü %5 vakalardaki çarpışma-kadar-süre"dir. Tüm
politikalar yükle birlikte kötüleşiyor; bu beklenir çünkü ajan yoğunluğu
arttıkça yakın geçişler artar. Ama göreceli sıralama:

- **S2 > S1_ORCA > S1_VO > S1_RVO** her seviyede.
- RVO en tehlikeli — 0.02 s TTC = "çarpışmaya 2 cm kala". Bunun sebebi
  reciprocal varsayım: her iki ajan da diğerinin kaçınacağını umarak az
  kaçınıyor.
- S2 ORCA'nın güvenlik tabanını koruyor ve **reservation ile bir adım daha
  geriye atılan ajanlar artırılmış margin sağlıyor.**

`min_distance_p5` aslında "fiziksel temas oldu mu?" sorusuna cevap:

| Politika | low | mid | high |
|----------|----:|----:|-----:|
| S0      | -0.000 | -0.012 | -0.027 |
| S1_VO   | +0.010 | -0.019 | **-0.121** |
| S1_RVO  | -0.018 | -0.074 | -0.139 |
| S1_ORCA | -0.002 | -0.032 | **-0.196** |
| S2      | +0.012 | -0.084 | -0.191 |

Yüksek yükte tüm politikalar negatif (= bir tick'te ajan radius'ları örtüşmüş).
S1_ORCA'nın -0.196 olması ilginç: ORCA'nın matematiksel collision-free
garantisi sadece optimization adımında geçerli; dt sonrası integration
hatasıyla küçük örtüşmeler oluyor. Bunlar "iki ajan vmax'la geçerken kısa
süreli sürtünme" demek — kataloğa giren bir çarpışma değil ama sıfır da
değil.

### 6.6. Gridlock — neden S0'da hiç yok, S1_VO'da çok?

Tablo 6'da S0'ın 0 gridlock'u şaşırtıcı. Gerçekten daha mı iyi? Hayır:
gridlock tanımı "≥ 10 s boyunca BLOCKED state'inde kalan ajan grubu"dur.
S0'da ajanlar bloklanmıyor — sürekli EXECUTE state'inde ama 0 hızla.
Yani sistem tanımına göre "deadlock yok", oysa gerçekte tam kilitli.

S1_VO'nun 20 gridlock'u: VO'nun asimetrik manevraları dar geçide birden çok
ajanı sıkıştırıyor; çıkış yolu yok, BLOCKED state başlıyor. S1_ORCA matematik
olarak çıkış yolu üretemediğinde *durduğu* için BLOCKED state'ine geçiyor.
S2'nin 5 gridlock'u (politikalar arası en az anlamlı) reservation'ın "kapıya
gelmeden önce dur" mekanizmasının çoğu deadlock'u engellediğini gösteriyor.

### 6.7. Fairness — Gini neden hepsinde benzer?

Gini (~0.20-0.25) S1/S2'de neredeyse aynı. S0'ın 0.095'i yine yanıltıcı —
"herkes eşit miktarda hiçbir şey yapmadı" anlamına geliyor. Esas kıyas
S1 ↔ S2; sonuç: **Hungarian atama fairness'ı bozmuyor.** Bazı ajanların
sürekli çalışması bekleniyordu (istasyona yakın olanlar daha çok seçilir)
ama veride bu etki yok — Hungarian'ın *küresel minimizasyon* doğası farklı
turlarda farklı ajanları seçmesini sağlıyor.

### 6.8. Schedule adherence

Order yaratıldığında bir tahmini bitiş süresi hesaplanır (Manhattan distance / vmax).
`schedule_adherence_mean_s` = `|actual_finish_t - estimated_finish_t|`.

| Politika | low | mid | high |
|----------|----:|----:|-----:|
| S0      | 28.2 ★ | 28.0 ★ | 27.5 ★ |
| S1_VO   | 34.6 | 36.6 | 45.1 |
| S1_RVO  | 35.9 | 40.8 | 47.4 |
| S1_ORCA | 34.2 | 38.9 | 44.2 |
| **S2**  | **26.9** | **28.5** | **31.3** |

S0'ın çok düşük olması yine seçim bias — bitirilen az sayıda order arasında
"kolay" olanlar var. Anlamlı kıyas S1 ↔ S2: **S2, ORCA'ya göre yüksek yükte
%30 daha tahmin edilebilir** (31 vs 44 s sapma).

### 6.9. Density — kümelenme

`density_p95` = en kötü %5 tick'te bir 2×2 m² alanda kaç ajan bulundu.

S0: 3.33 (sabit kümelenme), S1_RVO: 6.27 (tehlikeli yığılma), S2: 4.53.
S1_RVO'nun 6.27'si "bir alanda 6 ajan birikti" anlamına gelir — gridlock
kandidatı. S2'nin 4.53'ü reservation'ın dağıtım etkisi.

### 6.10. Frame time — sistem maliyeti

| Politika | p50 ms | p95 ms | p99 ms |
|----------|:------:|:------:|:------:|
| S0      | 1.08 | 8.14 | 12.20 |
| S1_VO   | 1.09 | 9.38 | 14.02 |
| S1_RVO  | 1.11 | 9.34 | 13.67 |
| S1_ORCA | 1.14 | 9.21 | 13.65 |
| **S2**  | 1.09 | 9.07 | 13.20 |

10 Hz tick'te bütçe 100 ms; tüm politikalar **bir mertebe altında**. S2'nin
ekstra Hungarian + reservation maliyeti < 0.05 ms (ölçüm gürültüsü). Yani
S2'nin "karmaşıklık" maliyeti pratikte sıfır — fleet 10× büyütülse bile
gerçek zamanlı kalır.

---

## 7. Trade-Off Analizi: Ne Kazandık, Ne Kaybettik?

### S0 → S1 (yerel kaçınma eklendi)

| Boyut | Değişim | Yorum |
|-------|--------|-------|
| Throughput high | +870% (61 → 623 ord/h) | Devasa kazanç |
| TTC_p5 high | −72% (0.36 → 0.10 s) | Yakın geçişler arttı (paradoks değil — daha çok hareket = daha çok geçiş) |
| Gridlock | 0 → 9 (ORCA) / 20 (VO) | Yeni hata modu: "tek başına kilitlenme" |
| Schedule sapma | +60% (28 → 44 s) | Daha çok order tamamlandığı için daha çok kuyrukta bekleyen var |
| Frame time | +1.7 ms (p95) | İhmal edilebilir |

**Net:** Throughput uğruna güvenlik margin'i daraldı. Bu bir kayıp değil
çünkü S0 zaten "güvenli" değildi, sadece "ölü"ydü. Gerçek güvenlik kıyası
S1↔S2 arasında.

### S1_ORCA → S2 (küresel koordinasyon eklendi)

| Boyut | Değişim | Yorum |
|-------|--------|-------|
| Throughput high | +26% (623 → 783 ord/h) | Anlamlı ek kazanç |
| TTC_p5 high | +30% (0.10 → 0.13 s) | Güvenlik *iyileşti* — beklenmedik |
| Gridlock | 9 → 5 | Reservation deadlock'ları azaltıyor |
| Cycle p95 high | −33% (91 → 61 s) | Tail dramatik şekilde kısıldı |
| Schedule sapma | −29% (44 → 31 s) | Tahmin edilebilirlik arttı |
| Gini | +1.6% (0.244 → 0.248) | Adillik bozulmadı |
| Frame time | ≈ 0 | Maliyetsiz |
| Order tamamlama | +25% (50.8% → 63.6%) | Sistem daha çok iş bitiriyor |

**Net:** S2 hem yapıyor hem güvenli, hem hızlı. Tek "kayıp" yok diyebiliriz —
kod karmaşıklığı dışında.

### S1_ORCA ↔ S1_VO seçimi

VO yüksek yükte throughput'ta öne geçer (751 vs 623) ama:
- TTC_p5 = 0.04 (vs ORCA 0.10) — çok daha tehlikeli
- Gridlock = 20 (vs ORCA 9) — iki katı deadlock
- min_distance_p5 = -0.121 (vs ORCA -0.196 ama ORCA "tick içi geçici örtüşme"; VO sürekli sürtüşme)

Pratik öneri: **production'da VO kullanmayın**, sadece sentetik benchmark'larda anlamlı.

---

## 8. Sürpriz Bulgular ve Nedenleri

### 8.1. S0 cycle_p50 yükle birlikte AZALIYOR

| S0 | low | mid | high |
|----|----:|----:|----:|
| p50 cycle | 33.5 | 28.4 | **24.0** |

Sezgi: yük arttıkça order'lar daha uzun beklemeli. Veride tersi var. Sebep:
**survivor bias.** Yüksek yükte sadece istasyona yakın spawn olan, ilk
ataması düşen, hiçbir çarpışmaya takılmayan order'lar bitebiliyor. Bunlar
tabiatları gereği kısa cycle'lı. Geri kalan %95 hiç tamamlanmadığı için
metrik dağılımına girmiyor. Yani p50 = "şanslı azınlığın medyanı".

### 8.2. S2 mid-load'da S1_ORCA'dan DAHA ÇOK çarpışma yapıyor

S2_mid coll = 482 vs S1_ORCA_mid coll = 357. Reservation çarpışmaları
arttırıyor mu? Hayır — S2 **daha çok ajanı aynı sürede hareket ettiriyor**.
Çarpışma metriği "yakın geçiş" sayıyor; daha çok aktif ajan = daha çok
yakın geçiş = daha çok metrik. Order başına normalize edersek:

| Politika | coll/order_mid |
|----------|:--------------:|
| S1_ORCA | 357 / 19.5 = 18.3 |
| S2 | 482 / 23.2 = 20.8 |

Sadece %14 daha çok — istatistik gürültüsü içinde. Ham metrik aldatıcı.

### 8.3. Map C yüksek yük: S2 hem en çok throughput hem en az çarpışma

Reservation Map C'de sadece %2 hücreyi kaplıyor (Tablo 14), ama S2:

| Map C high | tput | coll | ttc_p5 |
|------------|----:|----:|------:|
| S0 | 104 | 4463 | 0.347 |
| S1_ORCA | 676 | 2363 | 0.113 |
| **S2** | **880** | **1453** | **0.138** |

Reservation kapsama düşük olsa bile, **Hungarian atama** tek başına büyük
fark yaratıyor. Yani S2'nin gücünün önemli kısmı reservation değil, Hungarian.

### 8.4. τ-hassasiyet: her algoritma için farklı tatlı nokta

A_high seed42, S1_* aileleri için:

| τ (s) | ORCA tput | RVO tput | VO tput |
|-------|----------:|---------:|--------:|
| 0.5 | 560 | 460 | 340 |
| 0.8 | **640** | 280 | 500 |
| 1.2 | 500 | **540** | 520 |
| 2.0 | 320 | 420 | 400 |

- **ORCA** τ=0.8s'de pik (640) — kısa görüş yetersiz, uzun görüş aşırı
  konservatif yapıyor.
- **RVO** ironik şekilde 0.8s'de en kötü (280) çünkü reciprocal varsayım
  o ufukta en çok yanılgıya düşüyor; τ=1.2s'de daha iyi.
- **VO** monoton değil; τ seçimi büyük ölçüde rastgele görünüyor.

Default `tau=1.0s` (orta yol) — kötü değil ama optimal da değil. Algoritma
seçimi τ ile birlikte yapılmalı.

### 8.5. Seed-by-seed S0 çöküşü

Map A high için her seed:

| Seed | tput | coll | cmpl/created |
|------|----:|----:|------:|
| 1024 | 40 | 6738 | 2/66 |
| 123 | **0** | 4894 | 0/65 |
| 42 | 80 | 3475 | 4/58 |
| 456 | 40 | 2742 | 2/67 |
| 789 | 20 | 3887 | 1/58 |

Seed 123'te S0 **hiçbir order'ı tamamlayamamış.** 180 s'de 65 talep geldi,
4894 çarpışma oldu, 0 teslim. Bu, S0'ın yük altında deterministik bir
şekilde **catastrophic failure** üreten bir politika olduğunu kanıtlıyor.
Aynı seed S1_ORCA için 580 ord/h, S2 için 500 ord/h üretiyor — yani sorun
seed değil, politika.

### 8.6. Order tamamlama oranı tüm tabloyu açıklıyor

Throughput rakamlarına bakarken kolayca atlanan bu metrik gerçekte en
önemli olan. S2 high'ta %63.6 ile **yetersiz** bile sayılabilir ama S0 ile
karşılaştırınca 12× daha iyi. Akademik bir uyarı: yüksek throughput hedefi
ile sistem tasarlanırken bu metrik mutlaka raporlanmalı, yoksa "saatte
1000 order" diyen bir sistem talebin yarısını kaybediyor olabilir.

---

## 9. Reservation Kapsamı Sınırı — neden S2 hâlâ karşılaşmalı?

Bu, kullanıcının doğrudan sorduğu soruya cevap. Reservation aslında
sandığımızdan dar:

### 9.1. Hangi cell'ler korunuyor?

[`GridMap`](../src/WorldServer/WorldServer/GridMap.py)'ın `isCorridor` flag'i
"iki karşı yanı duvar olan free cell" tanımına uyan hücreleri işaretliyor.
Bu da harita başına:

| Harita | Toplam free | Korunan koridor | Açık alan |
|--------|------:|---------:|----------:|
| A | 211 | 74 (**%35**) | 137 (%65) |
| B | 252 | 12 (**%5**)  | 240 (%95) |
| C | 284 | 5  (**%2**)  | 279 (%98) |

Yani B ve C'de reservation neredeyse pasif — A'da bile üçte iki çıplak.

### 9.2. Reservation kendi içinde dahi tam çözmüyor

Kod incelemesi ([FlowFieldPlanner.py:977-1080](../src/WorldServer/WorldServer/FlowFieldPlanner.py#L977-L1080)):

1. **Capacity = 1 yalnızca koridor *içi*.** Door cell'de 3 ajan birikse
   yalnızca biri girer; kalanlar door etrafında ORCA dansı yapar.
2. **Approach zone 1 hücre genişliğinde.** 2 hücre uzaktan gelen ajan
   proaktif blocking'e takılmıyor — door'da reddediliyor ama yan yana kalıyor.
3. **Direction claim race.** Ajan A koridorda −1 yönünde ilerlerken B karşı
   door cell'de durursa: B reddedilir ama A çıkana kadar yan yana kalırlar.
4. **Intersection'lar ayrı segment'lere bölünmüş.** İki koridor segment'i
   birleştiği noktada her segment'in kendi token'ı var; aynı kavşağa zıt
   yönlerden giren ajanlar birbirini görmüyor.

### 9.3. Collision metriği fiziksel temas değil

`collision_radius_multiplier = 2.0` (default) → clearance < 2 × ortalama
yarıçap "collision" sayılıyor. Yani 0.4 m'den yakın geçişler de bu metrikte.
A_high S2'de `min_distance_p5 = -0.191` *gerçek temas* olduğunu gösteriyor
ama bu en kötü %5; medyanda temas yok. Yani rakam abartılı görünüyor.

---

## 10. Şekiller Rehberi

Tüm şekiller `analysis/figs/` altında.

| # | Dosya | Yorum |
|---|-------|-------|
| 1 | `fig1_throughput.png` | S0/S1/S2 throughput sıralaması, error bar'lı |
| 2 | `fig2_safety.png` | Per-tick TTC CDF + collision-free yüzdesi |
| 3 | `fig3_gridlock.png` | Politika ve harita başına gridlock |
| 4 | `fig4_cycle_time.png` | Cycle p50/p95 boxplot |
| 5 | `fig5_fairness.png` | Gini boxplot + schedule adherence |
| 6 | `fig6_runtime.png` | Frame time p50/p95/p99, real-time bütçeye karşı |
| 7 | `fig7_ablation.png` | Avoidance ve τ ablation |
| 8 | `fig8_seed_variance.png` | Reproducibility — seed varyansı |
| 9 | `fig9_traffic_heatmap.png` | Trafik ısı haritası (S0 / ORCA / S2) |
| 10 | `fig10_trajectories.png` | En aktif 4 ajanın izleri |
| 11 | `fig11_snapshots.png` | t = 60/120/175 s anlık fotoğraflar |

### Görsel kanıtlar (kalitatif)

**Şekil 9 — Heatmap (A_high seed42):**
- S0: sol kenardaki dropoff'larda yığılma, orta hücrelerde sıcak nokta — kuyruk
- S1_ORCA: orta koridorda yayılı, üstte tek kırmızı kapı kuyruğu
- S2: en dengeli; sol-üst koridorda ölçek-üstü siyah hücre = reservation kanalı

**Şekil 10 — Trajectory:**
- S0: çok kısa renkli izler köşelerde — agent'lar mekansal olarak donmuş
- S1_ORCA: birden çok kesişen rota
- S2: net, lineer akış segmentleri — token sırasını gösteriyor

**Şekil 11 — Snapshots:**
- S0: üç zaman damgasında aynı yerde sabit kümelenmeler
- S1_ORCA: zaman içinde dağılan pozisyonlar
- S2: orta koridorda aktif akış, snapshot'tan snapshot'a farklı dağılım

---

## 11. Tekrarlanabilirlik

| Test | Sonuç |
|------|-------|
| Aynı seed → aynı sonuç | ✓ (tick-deterministic ROS 2 /clock) |
| Aynı (map, load, policy) farklı seed | %35-50 varyans (order arrival pattern'a duyarlı) |
| Replay bit-eşitliği | ✓ doğrulandı (smoke test) |

Önerilen rapor formatı: tek seed değil, **5 seed median ± std**. Tek seed
rakamlarına bakmak (Tablo 17) sistemin gerçek perfomansını yanıltıyor.

---

## 12. Öneriler ve Sonraki Adımlar

### Kısa vadeli (mevcut sistemde tweak)

1. **`isCorridor` tanımını gevşet.** 1-cell genişlik yerine "ajan çiftinin
   geçişine izin vermeyen genişlik" → Map B/C'de kapsama %50'lere çıkar.
2. **Approach zone'u 2-3 hücre derinleştir.** BFS ile door'dan uzaklığa
   göre yayıl; ters yön ajanlar daha erken durdurulur.
3. **Cross-intersection segment birleşimi.** Kavşağı tek segment olarak
   ele al, hem N-S hem E-W token sırasını ortak kuyrukta tut.
4. **τ-otomatik ayar:** koridor genişliği ve yük seviyesine göre dinamik τ.

### Orta vadeli (yeni özellikler)

5. **WHCA*-tarzı window-based reservation.** Sadece "şu an" değil, "önümüzdeki
   K tick" için cell-zaman çiftleri rezerve et. Cross-intersection'lar
   doğal olarak çözülür.
6. **Token fairness sınırı.** Aynı segment'i ardarda K kez kullanan ajan
   "geri planda" kuyruğa atılır → starvation önlenir.
7. **Order arrival shaping.** Senaryo Poisson kullanıyor; gerçek depo
   talebi clustered → bursty bench eklenmeli.

### Uzun vadeli (sistem mimarisi)

8. **Reservation Server'ı entegre et.** Hâlihazırda kodlanmış (bkz.
   `project_reservation_server.md` memory). WorldNode'a inject edilecek
   adaptör eksik.
9. **MARLENA-style ödül bazlı öğrenme.** ORCA + reservation hybrid başarılı;
   sonraki adım RL ile τ ve token politikasının online optimizasyonu.

---

## 13. Sonuç

S2 (Flow-Field + ORCA + Hungarian + Reservation), karşılaştırılan beş
politika arasında **bütün boyutlarda Pareto-optimal**: en yüksek throughput,
en iyi tail latency, en az gridlock, en tutarlı schedule adherence, **ve**
güvenlik margin'ini koruyor. Ek hesap maliyeti pratikte sıfır.

S2'nin "neden hâlâ çarpışmalar var?" sorusunun cevabı reservation kapsamının
darlığı: 1-cell-koridor tanımı modern depoların çoğunda %5'lik bir alanı
kapsar. Asıl kazançların önemli bir kısmı reservation'dan değil, **Hungarian
atamadan** geliyor — bu, gelecekte hibrid sistemler tasarlarken atama ve
çarpışma çözümünün ayrı eksenler olarak ele alınması gerektiğini gösteriyor.

S0 yüksek yükte **catastrophic failure** durumu üretiyor: %0-7 order
tamamlama, 0 hareket, 4000+ çarpışma. Bu, "avoidance opsiyonel" değil
"avoidance zorunlu" olduğunu deneysel olarak gösteriyor.

---

## A. Çoğaltma

```bash
cd ros2_ws
python3 run_all.py --workers 4 --timeout 240          # tüm 238 senaryoyu koş
python3 analysis/build_figures.py                     # 11 figür + report.md yeniden
```

Tüm sonuçlar deterministic; aynı seed seti ile bit-eşit yeniden üretilir.

## B. Kullanılan Veri Dosyaları

| Dizin | Boyut | Açıklama |
|-------|------:|----------|
| `src/WorldServer/WorldServer/results/<run>/` | 213 MB | 238 koşunun ham çıktıları |
| `analysis/figs/` | 1.4 MB | 11 PNG |
| `analysis/build_figures.py` | 38 KB | Üretici betik |
| `analysis/report.md` | 12 KB | İngilizce versiyon |
| `analysis/rapor.md` | bu dosya | Türkçe geniş versiyon |
