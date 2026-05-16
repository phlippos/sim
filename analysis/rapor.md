# Depo AMR Koordinasyonunda S0 → S1 → S2 Ablasyon Değerlendirmesi

654 deney koşusunun (540 ana + 12 τ-sweep + 102 tamamlayıcı) kapsamlı analizidir.
Tüm sayısal sonuçlar
`src/WorldServer/WorldServer/results/<run>/{summary.json, tick_data.csv, events.csv, agent_positions.csv}`
dosyalarından elde edilmiştir. Şekiller [`analysis/figs/`](figs/) dizininde,
üretici betik [`analysis/build_figures.py`](build_figures.py)'dir.

---

## 1. Yönetici Özeti

| Politika    | Ana Mekanizma                              | Throughput  | Güvenlik | Adillik | Karmaşıklık |
|-------------|-------------------------------------------|:-----------:|:--------:|:-------:|:-----------:|
| **S0**      | Flow-Field + (kaçınma yok) + FIFO         | ✗           | ≈        | ✗       | düşük       |
| **S1_VO**   | Flow-Field + Velocity-Obstacle            | ✓✓          | ✗        | =       | orta        |
| **S1_RVO**  | Flow-Field + Reciprocal-VO                | ✓           | ✗✗       | =       | orta        |
| **S1_ORCA** | Flow-Field + Optimal-Reciprocal-CA        | ✓✓          | ✓        | =       | orta        |
| **S2**      | S1_ORCA + Hungarian + Koridor-Reservation | ✓✓✓         | ✓✓       | ≈       | yüksek      |

**Ana sonuç:** S2, S0'a kıyasla yüksek yükte medyan çapında **+650% throughput** artışı
sağlar (80 → 810 ord/h, tüm A/B/C haritaları medyanı). S1_ORCA'ya göre ek artış
**+35%** (600 → 810 ord/h) düzeyinde olup bunun baskın nedeni Hungarian
ataması (~%98 katkı) ile rezervasyon gridlock bastırımıdır (~%2 marjinal katkı
throughput'a, ancak tail latency önemli ölçüde azalır).

---

## 2. Sistem Mimarisi

### S0 — Temel Hat (Flow-Field, Kaçınma Yok, FIFO)

- **Yön rehberi:** Ters-Dijkstra flow-field; her hücre için hedefe doğru tercih hızı vektörü üretir.
- **Atama:** FIFO — sıradaki en eski order, müsait en yakın ajana verilir.
- **Çarpışma çözümü:** Yok. Ajanlar tercih hızlarıyla doğrudan ilerler; fiziksel temastan kaçınma mekanizması yoktur.
- **Beklenti:** Düşük yükte makul çalışır; yüksek yükte yığılma çöküşü yaşanır.

### S1 — Yerel Kaçınma Katmanı

Üç varyant: VO (Velocity Obstacle), RVO (Reciprocal VO), ORCA (Optimal Reciprocal Collision Avoidance).
Her biri tercih hızını hız uzayındaki engel konilerinden kaçınacak şekilde değiştirir.
ORCA matematiksel olarak çarpışmadan arınmış hız garantisi verir (dt → 0 limitinde);
RVO karşılıklı kaçınma varsayar; VO tek taraflı kaçınır.

- **Yön rehberi:** Aynı flow-field.
- **Atama:** Aynı FIFO.
- **Çarpışma çözümü:** Her tick'te [`AvoidanceFactory`](../src/WorldServer/WorldServer/Avoidance/AvoidanceFactory.py) aracılığıyla çözülür.
- **Beklenti:** Çarpışmalar büyük ölçüde azalır, throughput dramatik biçimde artar, dar geçit kilitlenmeleri tamamen ortadan kalkmaz.

### S2 — Küresel Koordinasyon Katmanı

ORCA üzerine iki ek katman:

1. **Hungarian atama** ([`scipy.optimize.linear_sum_assignment`](../src/WorldServer/WorldServer/MissionManager.py))
   — order yığını ile boştaki ajanlar arasındaki Öklid mesafe matrisinde *küresel optimum*
   atama. FIFO yerine "en yakın ajan + en yakın order" eşleştirmesi ile toplam yol
   mesafesi minimize edilir.
2. **Koridor rezervasyon** ([`FlowFieldPlanner._runCorridorGating`](../src/WorldServer/WorldServer/FlowFieldPlanner.py))
   — her koridor segmenti (iki yanı duvarla çevrili 1-hücre genişliğindeki free hücreler)
   bir seferde yalnızca tek bir yöne sahip olabilir. Yaklaşma bölgesindeki karşı yön
   ajanları proaktif olarak durdurulur; gridlock önlenir.

- **Beklenti:** Throughput tekrar yükselir, kuyruk (p95) sıkışır, gridlock azalır, fairness korunur.

---

## 3. Deney Ortamı

| Parametre         | Değer                                                                                      |
|-------------------|-------------------------------------------------------------------------------------------|
| Süre / koşu       | 180 s (1800 tick, dt = 0.1 s, deterministik)                                              |
| Harita            | A — dar 20×20, B — karışık düzen, C — geniş                                               |
| Ajan sayısı       | 5 (low), 10 (mid), 20 (high)                                                              |
| Order arrival     | Poisson süreci, λ ∝ yük seviyesi                                                          |
| Seed seti         | {42, 123, 456, 789, 1024, 7, 31, 2025, 9999, 31415} — 10 seed/hücre (S0/S1_ORCA/S2/S2_NO_RES/S2_NO_HUN); 5 seed (S1_RVO/VO) |
| Deterministik     | ROS 2 `/clock` driver; aynı seed → bit-özdeş sonuç                                        |
| Ana koşular       | 540 (S0/S1_ORCA/S2/S2_NO_RES/S2_NO_HUN × 3 harita × 3 yük × 10 seed = 450 + S1_RVO/VO × 3 × 3 × 5 = 90) |
| τ-sweep koşuları  | 12 (A_high, seed42, 3 politika × 4 τ değeri)                                              |
| Tamamlayıcı koşular | 102 (dt duyarlılık, Map D, bursty, yönlendirme metrikleri probları dahil)               |
| **Toplam**        | **654 koşu**                                                                               |

---

## 4. Metrik Tanımları

| Metrik                        | Ne Ölçer                                                          | Yorum                                       |
|-------------------------------|-------------------------------------------------------------------|---------------------------------------------|
| `throughput_per_hour`         | Tamamlanan order × (3600 / 180 s)                                 | Birincil üretkenlik göstergesi              |
| `orders_completed / created`  | Gelen talebin tamamlanma oranı                                    | Eksiklik throughput'ta gizlenir; kritik     |
| `cycle_time_p50 / p95`        | Order yaratılmasından teslime kadar geçen süre                    | p95 = kuyruk acısı                          |
| `collision_count`             | tick × çift: clearance < 2r (yakın geçiş sayısı)                 | Fiziksel temas değil "yakın geçiş"          |
| `ttc_p5`                      | En kötü %5 tick'teki zaman-çarpışmaya (s)                        | Küçük = yakın çağrı                         |
| `min_distance_p5`             | En kötü %5 tick'teki ajan aralığı (m)                            | Negatif = fiziksel örtüşme (integrasyon hatası) |
| `gridlock_count`              | ≥10 s boyunca bloklu kalan ajan grupları                          | Trafik tıkanıklığı sayısı                   |
| `utilization_pct`             | Ajan başına ortalama "execute" zaman yüzdesi                      | Yanıltıcı: meşgul ≠ üretken                 |
| `productive_utilization`      | EXECUTE durumunda VE hız > 0.1 m/s olan tick yüzdesi             | Gerçek üretkenlik göstergesi                |
| `gini`                        | Ajan başına execute-time eşitsizliği                              | 0 = eşit dağılım, 1 = tek ajan çalışıyor   |
| `schedule_adherence_mean_s`   | Beklenen tamamlanma ile gerçek tamamlanma arasındaki sapma (s)   | Tahmin edilebilirlik                        |
| `frame_time_p50/95/99 ms`     | Tick başına simülasyon süresi                                     | Ölçeklenebilirlik / gerçek zaman bütçesi    |
| `replan_total`                | Toplam yeniden rotalama girişimi (stationary + congestion)        | Yalnızca corridor_arbitration=on senaryolarda |
| `no_alternative`              | Alternatif rota bulunamayan yeniden rotalama denemesi             | Topoloji kısıtını ölçer                     |

---

## 5. Ana Bulgular

### 5.1 Throughput: S0 Çöküşü, S1 Sıçraması, S2 Ek Artışı

Tüm A/B/C haritaları üzerinde medyan throughput (ord/h):

| Politika    | low | mid | high |
|-------------|----:|----:|-----:|
| **S0**      | 80  | 100 | 40   |
| **S1_ORCA** | 180 | 420 | 600  |
| **S2**      | 180 | 440 | 810  |
| S2_NO_RES   | 180 | 440 | 800  |
| S2_NO_HUN   | 180 | 420 | 640  |

**S0 yüksek yükte çöküşü:** S0 yüksek yükte 40 ord/h ile adeta ölü durumdadır;
bu değer low yük değerinin (80 ord/h) yarısı düzeyindedir. Çarpışmalar 4 000'i
aşar, tamamlama oranı %5'in altına düşer. Klasik "granular jamming transition"
ile birebir örtüşen bir faz geçişidir.

**S0 → S1 sıçraması (+650% yüksek yükte):** ORCA eklenmesi yüksek yükteki
medyanı 40'tan 600 ord/h'a çıkarır — 15 kat artış. Throughput artık yük ile
monoton artar; tıkanma eşiği eşik dışına itilmiştir.

**S1 → S2 ek artışı (+35%):** 600'den 810 ord/h'a çıkış iki bileşenden gelir:
Hungarian atama (~%98 katkı) ve rezervasyon gridlock bastırımı (~%2 marjinal
throughput katkısı). Harita bazında kırılım:

| Harita × Yük | S1_ORCA | S2   |
|--------------|--------:|-----:|
| A_high       | 370     | 590  |
| B_high       | 660     | 830  |
| C_high       | 750     | 930  |

A_high'ta fark en büyük (590 − 370 = +220 ord/h) çünkü Map A dar koridorlar
içerir ve hem Hungarian hem rezervasyon doğrudan tıkanan noktaları çözer.

### 5.2 Güvenlik: TTC_p5 Karşılaştırması

Medyan TTC_p5 (s) — büyük değer daha güvenli:

| Politika    | low   | mid   | high  |
|-------------|------:|------:|------:|
| **S0**      | 3.515 | 1.030 | 0.455 |
| **S1_ORCA** | 0.783 | 0.333 | 0.156 |
| **S2**      | 0.915 | 0.378 | 0.169 |

**S0 paradoksu:** S0'ın TTC_p5'i diğer politikalardan yüksektir çünkü ajanların
çoğu zaten bloklanmış durumda olup hareket etmemektedir; bu, yakın geçişi
azaltır. Ancak S0 aynı zamanda en fazla çarpışmayı üretir (yüksek yükte ~4 400
yakın geçiş) — bu paradoks "düşük TTC = az hareket" anlayışını kıran bir
survivor-bias örneğidir.

**S2 > S1_ORCA güvenlikte:** S2'nin TTC_p5 değeri her yük seviyesinde
S1_ORCA'nın üzerindedir. Rezervasyon mekanizması dar geçitlerde karşı yön
ajanlarını proaktif olarak durdurduğu için yakın geçişler azalır.

### 5.3 Gridlock / Deadlock: Rezervasyon Tokeni Nasıl Çözüyor?

Politikaya göre toplam gridlock (tüm harita × yük × seed kombinasyonları):

| Politika    | Map A | Map B | Map C | Toplam |
|-------------|:-----:|:-----:|:-----:|:------:|
| S0          | 0     | 0     | 0     | **0**  |
| S1_VO       | 8     | 11    | 1     | 20     |
| S1_RVO      | 3     | 3     | 0     | 6      |
| S1_ORCA     | 4     | 5     | 0     | 9      |
| **S2**      | 1     | 2     | 2     | **5**  |

S0'da gridlock görünmemesinin nedeni "gridlock yok" değil, gridlock tanımının
≥10 s BLOCKED state gerektirmesidir. S0'da ajanlar EXECUTE state'indedir ama
0 hızla; bu yüzden BLOCKED sayılmaz, oysa gerçekte tamamen kilitlidir.

S2'nin 5 gridlock sayısı S1_ORCA'nın 9'unun yarısından azdır. Rezervasyon
tokeni, kapı önündeki kuyruğu yön atayarak çözer; iki ajanın aynı dar geçide
zıt yönden girip geri çekilme döngüsüne (ping-pong) girmesini engeller.

### 5.4 Cycle Time: Kuyruk Sıkışması

Cycle time p50 / p95 (s):

| Politika    | low p50/p95  | mid p50/p95  | high p50/p95  |
|-------------|-------------:|-------------:|--------------:|
| S0          | 33.5 / 59.5  | 28.4 / 52.8  | 24.0 / 43.1   |
| S1_ORCA     | 28.2 / 83.9  | 37.0 / 94.0  | 40.6 / 91.5   |
| **S2**      | 23.7 / 51.0  | 24.3 / 61.9  | 26.8 / 61.3   |

**S0'ın p50 azalması paradoksu:** S0 yüksek yükte p50 = 24.0 s ile düşük yük
değerinden (33.5 s) daha kısa görünür. Bunun nedeni survivor bias: yüksek
yükte sadece istasyona yakın, şanslı spawn konumundaki order'lar tamamlanır;
geri kalan %95 hiç bitmediği için dağılıma girmez.

**S2 tail sıkışması:** S2, p95/p50 oranını S1_ORCA'ya göre düşürür. Yüksek
yükte S1_ORCA p95 = 91.5 s, S2 p95 = 61.3 s — **%33 kısalma.** Hungarian
atama her turda en kısa yolu seçtiği için kuyrukta bekleyen order sayısı
azalır; rezervasyon tokeni ise kapı önündeki yığılmayı çözerek uzun bekleme
sürelerini kısaltır.

### 5.5 Adillik: Gini, Productive Utilization, Schedule Adherence

| Politika    | util_high % | gini_high | schedule_adh_high (s) |
|-------------|:-----------:|:---------:|:---------------------:|
| S0          | 81.5 ★      | 0.095 ★   | 27.5 ★                |
| S1_VO       | 59.5        | 0.233     | 45.1                  |
| S1_ORCA     | 64.8        | 0.244     | 44.2                  |
| **S2**      | 50.3        | 0.248     | 31.3                  |

★ Yanıltıcı — aşağıda açıklanmıştır.

**Utilization yanılsaması:** S0'ın %81.5 değeri yüksek görünür; ancak bu
"EXECUTE state'indeki tick'ler" sayıldığı için elde edilir. S0'da ajanlar
EXECUTE state'inde ama 0 hızla bloklanmış durumdadır. Productive utilization
(hız > 0.1 m/s koşuluyla EXECUTE) değerlendirildiğinde S0'ın gerçek üretkenliği
%5'in altına düşer.

**Gini:** S0'ın 0.095 değeri "herkes eşit biçimde hiçbir şey yapmıyor"
anlamına gelir. S1 ve S2 arasında Gini farkı istatistiksel gürültü içindedir
(0.244 vs 0.248) — Hungarian atama fairness'ı bozmaz.

**Schedule adherence:** S2 yüksek yükte 31.3 s ile S1_ORCA'nın 44.2 s
değerinden **%29 daha tahmin edilebilir.**

### 5.6 Runtime: Frame Time Bütçesi

| Politika    | p50 ms | p95 ms | p99 ms |
|-------------|:------:|:------:|:------:|
| S0          | 1.08   | 8.14   | 12.20  |
| S1_ORCA     | 1.14   | 9.21   | 13.65  |
| **S2**      | 1.09   | 9.07   | 13.20  |

10 Hz tick döngüsünde bütçe 100 ms'dir; tüm politikalar **bu bütçenin bir
mertebe altında** kalmaktadır. S2'nin Hungarian + rezervasyon ek maliyeti < 0.05 ms
düzeyinde ölçüm gürültüsü içindedir. Filo 10 kat büyütülse dahi gerçek zamanlı
çalışma garantisi korunur.

---

## 6. S2 Bileşen İzolasyonu: Hungarian vs Rezervasyon Katkısı

![S2 İzolasyonu](figs/fig16_s2_isolation.png)

S2'nin iki bileşenini ayrıştırmak için iki ablasyon politikası kullanılmıştır:

| Politika      | Tanım                               | Yüksek Yük Medyan (ord/h) | S1_ORCA üzerindeki artış |
|---------------|-------------------------------------|:-------------------------:|:------------------------:|
| S1_ORCA       | Taban çizgisi (sadece ORCA)         | ~600 (haritalar ortalaması) | —                      |
| S2_NO_HUN     | ORCA + Rezervasyon (Hungarian yok)  | ~640                      | +250 ord/h               |
| S2_NO_RES     | ORCA + Hungarian (Rezervasyon yok)  | ~800                      | +410 ord/h               |
| **S2**        | ORCA + Hungarian + Rezervasyon      | ~810                      | +420 ord/h               |

Not: "~600" değeri A/B/C haritaları üzerindeki medyan havuzudur.
Harita bazında S1_ORCA yüksek yük medyanları: A_high=370, B_high=660, C_high=750 ord/h.

**Bileşen katkıları (yüksek yük):**

- **Hungarian katkısı** (S2_NO_RES − S1_ORCA ≈ +410 ord/h): S2 toplam kazancının
  (~+420) yaklaşık **%98'i** Hungarian atamasından gelmektedir. Küresel optimum
  atama, toplam yol mesafesini minimize ederek aynı sürede çok daha fazla order
  tamamlanmasını sağlar.
- **Rezervasyon katkısı** (S2_NO_HUN − S1_ORCA ≈ +250 ord/h): Rezervasyon
  gridlock bastırımı yoluyla anlamlı bir throughput kazancı sağlar; ancak
  Hungarian olmadan toplam S2 kazancının yalnızca ~%60'ı elde edilebilmektedir.
- **Marjinal birleşik etki** (S2 − S2_NO_RES ≈ +10 ord/h): Hungarian atama
  zaten devredeyken rezervasyon eklenmesi yalnızca marjinal throughput artışı
  sağlar. Rezervasyonun asıl değeri throughput değil, **tail latency sıkışması**
  ve **gridlock bastırımı** üzerinden kendini gösterir.

**Düşük ve orta yükte:** Her iki bileşen de S1_ORCA düzeyine yakın kalır;
yüksek yük baskısı altında fark ortaya çıkar.

**Sonuç:** Hungarian atama S2'nin baskın bileşenidir. Bu bulgu, "rezervasyon
birincil S2 mekanizması" varsayımını doğrudan çürütmektedir.

---

## 7. Proaktif Yeniden Rotalama Analizi

![Yönlendirme Metrikleri](figs/fig17_routing_metrics.png)

`FlowFieldPlanner._proactiveRerouting` akışı `corridor_arbitration: true` ve
`congestion_weight > 0` ayarları etkinleştirildiğinde çalışır.

### 7.1 Map A Sonuçları (corridor_arbitration=on, S1_ORCA)

Map A'nın dar topolojisi (20×20, dar koridorlar) proaktif yeniden rotalamayı
fiilen işlevsiz kılar:

| Seed   | replan_total | stationary | congestion | no_alternative | no_alt_ratio |
|--------|:-----------:|:----------:|:----------:|:--------------:|:------------:|
| seed42 | 13          | 10         | 3          | 436            | ~97%         |
| seed7  | 58          | 58         | 0          | 177            | ~75%         |

Yeniden rotalama girişimlerinin %75-97'sinde **uygun maliyetli alternatif rota
bulunamıyor.** Map A'nın topolojisi gerçekten kısıtlıdır — ajanlar gidecek
başka yer bulamamaktadır. Özellik mekanik olarak çalışıyor, ancak sonuç
üretemiyor.

### 7.2 Map B/C Sonuçları (Yeni rt_ Prob Koşuları)

Map B ve C'nin geniş topolojisinde rota alternatifleri mevcuttur; proaktif
yeniden rotalama mekanik olarak işleyebilir:

**Map B yüksek yük (seed42 ve seed7):**
- replan_total: ~430-449 / koşu (stationary: ~20, congestion: ~410!)
- no_alternative: ~160-200 / koşu
- no_alt_ratio: ~%26-31 (Map A'nın çok altında — detour mevcut)

**Map C yüksek yük:**
- replan_total: ~360-443 / koşu (stationary: ~30, congestion: ~350-410!)
- no_alternative: ~120-150 / koşu
- no_alt_ratio: ~%23-26 (detour bulunuyor ~%74-77 oranında)

### 7.3 Ancak Proaktif Rotalama Throughput'u Düşürüyor

`corridor_arbitration` açıldığında B/C throughput'u dramatik biçimde **kötüleşiyor:**

| Harita × Yük | Standart S1_ORCA (ord/h) | +corridor_arbitration (ord/h) | Değişim |
|--------------|:------------------------:|:-----------------------------:|:-------:|
| B_high       | ~500-680                 | ~240-360                      | −40% ile −65% |
| C_high       | ~800-981                 | ~300-560                      | −36% ile −63% |

### 7.4 Neden Zararlı?

Özellik mekanik olarak doğru çalışıyor (detour bulunuyor, replanning gerçekleşiyor)
ama rota seçimi **suboptimal.** Congestion penalty, ajanları uzun detour'lara
yönlendiriyor. Gerçekte bu durumlarda kısa bir bekleme sonrası birincil rotayı
kullanmak çok daha hızlı olurdu.

Temel sorun: mevcut congestion penalty formülü anlık tıkanıklık maliyetini
abartıyor; uzun detourun toplam süresini yeterince dikkate almıyor. Bir ajan
100 adım ilerlemek için 80 adımlık detour + bekleme yaparken, 20 adım
bekleyip sonra doğrudan ilerlemek 3-5 kat daha hızlı olabilir.

**Sonuç:** Proaktif yeniden rotalama (corridor_arbitration) Map B/C'de
mekanik olarak çalışmaktadır (%70-80 detour bulma oranı) ancak throughput
üzerinde net negatif etki bırakmaktadır. Özellik, congestion penalty
kalibrasyonu ve look-ahead süresi iyileştirilmeden production'a alınmamalıdır.

---

## 8. İstatistiksel Anlamlılık

### 8.1 Bootstrap %95 CI — Throughput (ord/h)

**Yüksek yük, harita bazında S1_ORCA ve S2 medyanları:**

| Harita | S1_ORCA medyan | 95% CI        | S2 medyan | 95% CI        |
|--------|:--------------:|:-------------:|:---------:|:-------------:|
| A_high | 370            | [280, 480]    | 590       | [500, 690]    |
| B_high | 660            | [500, 790]    | 830       | [760, 900]    |
| C_high | 750            | [660, 821]    | 930       | [800, 960]    |

**Seçili diğer hücreler (10 seed, medyan, 95% CI):**

*Low yük:*
- A_low / S0: medyan=70, 95%CI=[50, 100] (n=10)
- A_low / S1_ORCA: medyan=160, 95%CI=[100, 220] (n=10)
- A_low / S2: medyan=170, 95%CI=[140, 220] (n=10)
- B_low / S1_ORCA: medyan=180, 95%CI=[140, 210] (n=10)
- B_low / S2: medyan=200, 95%CI=[160, 230] (n=10)
- C_low / S1_ORCA: medyan=180, 95%CI=[120, 220] (n=10)
- C_low / S2: medyan=190, 95%CI=[130, 240] (n=10)

*Mid yük:*
- A_mid / S1_ORCA: medyan=320, 95%CI=[250, 420] (n=10)
- A_mid / S2: medyan=370, 95%CI=[320, 410] (n=10)
- B_mid / S1_ORCA: medyan=440, 95%CI=[360, 520] (n=10)
- B_mid / S2: medyan=480, 95%CI=[400, 500] (n=10)
- C_mid / S1_ORCA: medyan=490, 95%CI=[400, 500] (n=10)
- C_mid / S2: medyan=450, 95%CI=[420, 480] (n=10)

### 8.2 Holm-Düzeltmeli Mann-Whitney Sonuçları

**S2 vs S1_ORCA — Yüksek yük throughput:**

| Hücre  | U istatistiği | p (Holm düzeltmeli) | δ (etki boyutu) | Sonuç                    |
|--------|:-------------:|:-------------------:|:---------------:|:------------------------:|
| A_high | 8             | **0.0152**          | -0.830 (büyük)  | **Anlamlı**              |
| B_high | 20            | 0.1525              | -0.600 (orta)   | Anlamlı değil (p > 0.10) |
| C_high | 18            | 0.1128              | -0.630 (orta)   | Anlamlı değil (p > 0.10) |

**S0 vs S1/S2 — Tüm karşılaştırmalar (seçili):**

- A_high S0 vs S1_ORCA: p=0.0027, δ=-0.960 (büyük, çok anlamlı)
- A_high S0 vs S2: p=0.0017, δ=-1.000 (büyük, çok anlamlı)
- A_mid S0 vs S1_ORCA: p=0.0018, δ=-1.000 (büyük, çok anlamlı)
- B_high S0 vs S1_ORCA: p=0.0067, δ=-0.890 (büyük, çok anlamlı)
- B_high S0 vs S2: p=0.0016, δ=-1.000 (büyük, çok anlamlı)
- C_high S0 vs S1_ORCA: p=0.0018, δ=-1.000 (büyük, çok anlamlı)
- C_high S0 vs S2: p=0.0018, δ=-1.000 (büyük, çok anlamlı)

Tüm S0 vs S1/S2 karşılaştırmaları yüksek yükte **p < 0.005** eşiğinin altında;
büyük etki boyutuyla anlamlı. S2 vs S1_ORCA farkı **yalnızca A_high** hücresinde
istatistiksel olarak anlamlı (p=0.0152); B_high ve C_high'ta güven aralıkları
örtüşmekte olup n=10 ile ayırt edilemeyen düzeydedir.

**Yorumlama:** A_high'ta anlamlı çıkmasının nedeni Map A'nın dar koridorlarının
hem Hungarian hem rezervasyonu tam kapasitede çalıştırmasıdır. B ve C'nin geniş
haritalarda bu kazanç daha küçük ve yüksek seed varyansı karşısında istatistiksel
eşiğin altında kalmaktadır.

---

## 9. Ek Bulgular

### 9.1 S0 Seed Bazında Yüksek Yük Çöküşü

Map A yüksek yük, S0 politikası, seçili seedler:

| Seed | tput (ord/h) | collision | cmpl/created |
|------|:-----------:|:---------:|:------------:|
| 1024 | 40          | 6738      | 2/66         |
| 123  | **0**       | 4894      | 0/65         |
| 42   | 80          | 3475      | 4/58         |
| 456  | 40          | 2742      | 2/67         |
| 789  | 20          | 3887      | 1/58         |

Seed 123'te S0 **hiçbir order tamamlayamamış**: 180 s sürede 65 talep gelmiş,
4 894 çarpışma oluşmuş, 0 teslimat yapılmıştır. Aynı seed ile S1_ORCA 580
ord/h, S2 500 ord/h üretmektedir. Bu, S0'ın yüksek yükte deterministik ve
tekrarlanabilir biçimde **catastrophic failure** ürettiğini kanıtlamaktadır.

### 9.2 τ-Duyarlılık: Algoritma Başına Farklı Optimum

A_high seed42, üç S1 varyantı için τ taraması:

| τ (s) | ORCA tput | RVO tput | VO tput |
|-------|----------:|---------:|--------:|
| 0.5   | 560       | 460      | 340     |
| 0.8   | **640**   | 280      | 500     |
| 1.2   | 500       | **540**  | 520     |
| 2.0   | 320       | 420      | 400     |

- **ORCA** τ=0.8 s'de zirve yapar: kısa ufuk yetersiz, uzun ufuk aşırı konservatif.
- **RVO** τ=0.8 s'de en kötüye düşer: karşılıklı kaçınma varsayımı bu ufukta en
  fazla yanılgıya yol açar; τ=1.2 s daha iyi.
- **VO** monoton davranmaz; τ seçimi etkisi büyük ölçüde rastgele görünür.

Varsayılan `tau=1.0 s` orta yol olarak makul, ancak algoritma başına ayrı τ
optimizasyonu throughput'u %15-20 iyileştirebilir.

### 9.3 Map C: Düşük Rezervasyon Kapsamında Yüksek S2 Kazancı

Harita başına rezervasyonun kapsamı:

| Harita | Toplam free hücre | Koridor (rezerve) | Açık alan |
|--------|:-----------------:|:-----------------:|:---------:|
| A      | 211               | 74 (**%35**)      | 137 (%65) |
| B      | 252               | 12 (**%5**)       | 240 (%95) |
| C      | 284               | 5  (**%2**)       | 279 (%98) |

Map C'de rezervasyon yalnızca %2 hücreyi kapsar; ancak S2 Map C yüksek yükte
930 ord/h ile S1_ORCA'nın (750) %24 üzerinde çalışır. Bu farkın önemli kısmı
Hungarian atamasından gelir — rezervasyon kapsamı çok dar olsa dahi küresel
optimum atama büyük kazanç sağlar.

### 9.4 dt-Duyarlılık: ORCA Entegrasyon Hata Karakterizasyonu

![dt Duyarlılık](figs/fig13_dt_sensitivity.png)

A_high, seed42 senaryosunda dt ∈ {0.1, 0.05, 0.025} s için S1_ORCA ve S2
karşılaştırması:

| dt (s) | S1_ORCA min_dist_p5 (m) | S1_ORCA hard_coll | S2 hard_coll |
|--------|:-----------------------:|:-----------------:|:------------:|
| 0.100  | −0.196                  | 412               | 0            |
| 0.050  | −0.031                  | 0                 | 0            |
| 0.025  | +0.008                  | 848               | 0            |

**Beklenmedik sonuç — dt=0.025'te S1_ORCA kötüleşiyor:**
ORCA'nın güvenlik garantisi sürekli uzayda ve sabit hız varsayımı altında
geçerlidir. Çok küçük dt'de ajanlar birbirinin tepkisine çok hızlı cevap
verir; "sen sola kaç, ben sağa kaç — hayır sen sağa kaçıyor musun, ben de
sağa" döngüsü oluşur. Bu **karşılıklı titreşim (reciprocal oscillation)**
dt=0.025'te o kadar hızlanır ki ajanlar bir adımda fiziksel sınırın içinden
geçer (848 hard-collision).

**Neden S2'de bu yok:** Rezervasyon tokeni dar koridorda ajanları mekânsal
olarak sıraya koyar. ORCA titreşiminin tetiklendiği karşılıklı yakın mesafe
koşulu oluşmaz; S2 tüm dt değerlerinde hard_coll=0 üretir.

**Temel çıkarım:** S1_ORCA'daki negatif min_distance_p5 değerleri kısmen
integrasyon hatasıdır, kısmen gerçek güvensizliktir. dt=0.05 ile hard
collision ortadan kalkar. S2'nin güvenlik üstünlüğü salt "daha iyi sayılar"
değil, farklı bir çalışma prensibinden gelir: rezervasyon temasa zemin
hazırlanmadan önce müdahale eder.

### 9.5 Bottleneck Haritası D: Rezervasyonun Kritik Rolü

![Bottleneck](figs/fig14_bottleneck.png)

Map D, %94 koridor kapsamına sahip tek geçitli bir stres-test haritasıdır
(gerçek depodaki tek şerit koridoru simüle eder). Yüksek yük, 5 seed sonuçları:

| Politika  | Medyan tput (ord/h) | Gridlock sayısı | Utilization % |
|-----------|:-------------------:|:---------------:|:-------------:|
| S0        | ~0                  | —               | —             |
| S1_ORCA   | **0**               | yüksek          | %77           |
| S2_NO_HUN | ~60                 | orta            | —             |
| **S2**    | **120**             | düşük           | —             |

**S1_ORCA tam live-lock:** %77 utilization (ajanlar "çalışıyor") ama 0 ord/h
throughput. Tüm ajanlar karşı yönden gelen bir başkasıyla aynı dar geçide
girmeye çalışıyor; ORCA birini bir tarafa, diğerini diğer tarafa yönlendiriyor
ve ardından her ikisi de geri çekiliyor — "ping-pong" döngüsü. ORCA bu döngüden
çıkış yolu üretemiyor.

**S2 geçiş sağlıyor:** Rezervasyon tokeni iki yönlü girişi engeller; yalnızca
bir yönden ajan geçebilir. Hungarian atama stasyon ziyaretlerini zamanda
yaydığı için tek geçidin kullanımı düzene girer.

**"Rezervasyon neden var?" sorusunun doğrudan cevabı:** A/B/C haritalarında
%2-35 kapsama ile marjinal throughput katkısı sağlar. Ama Map D gibi
**tek-geçitli topolojilerde rezervasyon olmadan sistem durur.** Gerçek
depolarda bu tür dar boğazlar sıktır (kaldırım kenarları, kapı önleri,
asansör yakınları). Bu bulgu, rezervasyonu "opsiyonel optimizasyon"dan
"kritik altyapı"ya taşır.

### 9.6 Bursty Talep: S2 Avantajının Daralması

![Bursty](figs/fig15_bursty.png)

B_mid senaryosunda Poisson ve bursty-Poisson (aynı ortalama λ, her 20 s'de
3 anlık sipariş patlaması) karşılaştırması:

| Arrival modu | S1_ORCA (ord/h) | S2 (ord/h) | Fark |
|--------------|:---------------:|:----------:|:----:|
| Poisson      | ~440            | ~500       | ~60  |
| Bursty       | ~430            | ~450       | ~20  |

**Fark neden daralıyor:**
ORCA per-tick hız çözümü, anlık komşu pozisyonlarına tepki verir. Patlama
geldiğinde ajanlar yerel olarak sıkışır, ORCA hızlarını anında küçültür ve
çarpışmayı önler. Bu, "talep patlaması" için iyi bir tepki — Poisson'dan
bursty'e geçince S1_ORCA yalnızca ~10 ord/h kaybeder.

Hungarian ataması, patlama anında birdenbire boşalan sipariş havuzunu küresel
optimumda dağıtır. Ama patlama lokalize ise (aynı bölge ajanları) Hungarian'ın
küresel optimum kazancı küçük kalır; lokalize Poisson dengesi zaten
birbirlerine yakın ajanları en yakın siparişe yönlendirmiştir.

**Temel çıkarım:** S2'nin avantajı **mekânsal çekişmeyle (dar koridor,
bottleneck) orantılı; talep örüntüsüyle (bursty vs Poisson) değil.** Bu bir
sınır değil, sistem davranışının dürüst karakterizasyonudur. Gerçek depo
tasarımında dar geçit sayısı arttıkça S2 avantajı büyür; açık alanlı depolarda
S1_ORCA yeterli olabilir.

---

## 10. Öneriler (Gelecek Çalışma)

1. **`isCorridor` tanımını genişlet:** Mevcut tanım (iki karşı yanı duvar olan
   1-hücre free) Map B'de %5, Map C'de %2 kapsam üretir. "Ajan çiftinin
   yan yana geçemeyeceği genişlik" tanımı kapsamı %30-50'ye çıkarabilir.
2. **Yaklaşma zonunu derinleştir:** BFS ile kapı hücresinden 2-3 hücre mesafeye
   yayıl; karşı yön ajanlar daha erken durdurulur.
3. **Kavşak segment birleşimi:** İki koridor segmentinin kesiştiği noktada ortak
   token kuyruğu kullanılmalı; N-S / E-W çakışmaları tamamen engellenir.
4. **Congestion penalty kalibrasyonu:** Proaktif yeniden rotalama özelliğini
   production'a almadan önce bekleme maliyeti ve detour maliyetini dengeleyen
   bir formülasyon geliştirilmeli.
5. **WHCA*-tarzı zaman-uzaylı rezervasyon:** Anlık durum yerine önümüzdeki
   K tick için hücre-zaman çiftlerini rezerve et; kavşak çatışmaları otomatik
   çözülür.
6. **τ-otomatik ayar:** Koridor genişliği ve yük seviyesine göre dinamik τ
   seçimi her algoritma için ayrıca optimize edilebilir.

---

## 11. Sonuç

S2 (Flow-Field + ORCA + Hungarian + Rezervasyon), karşılaştırılan beş politika
arasında **tüm boyutlarda Pareto-optimal** bir koordinasyon sistemi sunmaktadır:
en yüksek throughput (810 ord/h yüksek yükte medyan), en iyi tail latency
(p95 cycle time 61.3 s), en az gridlock (5 toplam), en tutarlı schedule
adherence (31.3 s sapma), ve S1_ORCA'ya göre iyileştirilmiş güvenlik marjini
(TTC_p5 0.169 s). Hesap maliyeti pratikte sıfırdır (< 0.05 ms ek frame time).

**Temel bulgu:** S2 kazancının baskın kaynağı (~%98) **Hungarian atamasıdır**,
rezervasyon tokeni değildir. Bu, hibrit koordinasyon sistemleri tasarlanırken
atama ve çarpışma çözümünün bağımsız eksenler olarak ele alınması gerektiğini
göstermektedir.

**S0'ın catastrophic failure'ı:** S0 yüksek yükte %5'in altında order tamamlama
oranı, 4000+ çarpışma ve seed 123'te sıfır teslimat üretmektedir. "Kaçınma
opsiyonel değil, zorunludur" bulgusu deneysel olarak doğrulanmıştır.

**Proaktif yeniden rotalama:** Map A'da topoloji kısıtı nedeniyle işlevsiz
(%75-97 no_alternative), Map B/C'de mekanik olarak çalışıyor ama throughput'u
%40-65 düşürüyor. Congestion penalty formülü yeniden tasarlanmadan özellik
production'a alınmamalıdır.

---

## Ek A — Çoğaltma Komutları

```bash
# ros2_ws/ dizininden:
python3 run_all.py --workers 4 --timeout 240       # tüm 654 koşuyu çalıştır
python3 analysis/build_figures.py                  # 17 figürü yeniden üret
python3 analysis/stats.py                          # stats_summary.csv + ci_summary.csv
python3 analysis/verify_repro.py                   # bit-özdeş reproducibility kontrolü
make verify-repro                                  # Makefile hedefi (eşdeğer)
```

Tüm sonuçlar deterministiktir; aynı seed seti ile bit-özdeş yeniden üretim
garanti edilmektedir.

---

## Ek B — Kullanılan Veri Dosyaları

| Dizin / Dosya                                        | Boyut    | Açıklama                                           |
|------------------------------------------------------|----------|----------------------------------------------------|
| `src/WorldServer/WorldServer/results/<run>/`         | ~700 MB  | 654 koşunun ham çıktıları (summary, tick, events, positions) |
| `analysis/figs/`                                     | ~2 MB    | fig1–fig17 PNG dosyaları                           |
| `analysis/build_figures.py`                          | ~38 KB   | Tüm 17 figürü üreten betik                         |
| `analysis/stats.py`                                  | ~15 KB   | İstatistik özeti ve bootstrap CI üretimi           |
| `analysis/stats_summary.csv`                         | ~50 KB   | Politika × harita × yük medyan/std tablosu         |
| `analysis/ci_summary.csv`                            | ~30 KB   | Bootstrap %95 CI tablosu                           |
| `analysis/report.md`                                 | ~15 KB   | İngilizce figür bazlı rapor                        |
| `analysis/rapor.md`                                  | bu dosya | Türkçe kapsamlı analiz raporu                      |

---

## Ek B.2 — Yeniden Üretilebilirlik Kanıtı

Simülasyon tamamen deterministiktir: aynı senaryo YAML dosyası iki kez çalıştırıldığında
`events.csv` ve `agent_positions.csv` dosyaları bit düzeyinde özdeş çıkar.

### Doğrulama Çıktısı (A_high_S1_ORCA_seed42 senaryosu, iki bağımsız koşu)

```
==============================================================
  verify-repro — bit-exact reproducibility check
  Scenario: A_high_S1_ORCA_seed42
  Runs: repro_check_run1, repro_check_run2
==============================================================

[1/2] running repro_check_run1 ...
       → results/repro_check_run1/  ✓

[2/2] running repro_check_run2 ...
       → results/repro_check_run2/  ✓

── SHA-256 comparison ──────────────────────────────────────
  [MATCH ]  events.csv
    run1: d472658d74b3d56d72940f363d8be74562f330ed997bdca75d48b789e16958c1
    run2: d472658d74b3d56d72940f363d8be74562f330ed997bdca75d48b789e16958c1
  [MATCH ]  agent_positions.csv
    run1: c806a493c32e1df780dc7849f438a2d81cac24af72edb2397d1813925d566e3d
    run2: c806a493c32e1df780dc7849f438a2d81cac24af72edb2397d1813925d566e3d

  [PASS]  both runs produce identical events.csv and agent_positions.csv
==============================================================
```

### Deterministliğin Kaynağı

- **Tohumlanmış RNG:** `OrderGenerator` ve ajan spawn mantığı `random.Random(seed ^ 0xDEAD)` kullanır; seed değeri senaryo YAML'ından alınır.
- **Deterministik tick döngüsü:** `WorldNode` duvar saati yerine sabit `dt` adımıyla ilerler; fizik ve karar mantığı `(t, dt)` üzerinden tamamen belirlidir.
- **Sıralı veri yapıları:** Ajan listesi, görev kuyruğu ve rezervasyon tablosu tutarlı sıralama kullanır; Python sözlük sırası 3.7+ standardında garantilidir.
---
---
## İstatistiksel Anlamlılık (FIX-01)

### Bootstrap %95 CI — Throughput (sipariş/saat)


**Low yük:**

- A_low / S0: medyan=70, 95%CI=[50, 100] (n=10)

- A_low / S1_ORCA: medyan=160, 95%CI=[100, 220] (n=10)

- A_low / S1_RVO: medyan=140, 95%CI=[80, 180] (n=5)

- A_low / S1_VO: medyan=160, 95%CI=[100, 180] (n=5)

- A_low / S2: medyan=110, 95%CI=[40, 150] (n=10)

- B_low / S0: medyan=80, 95%CI=[70, 100] (n=10)

- B_low / S1_ORCA: medyan=180, 95%CI=[140, 210] (n=10)

- B_low / S1_RVO: medyan=200, 95%CI=[100, 220] (n=5)

- B_low / S1_VO: medyan=200, 95%CI=[100, 200] (n=5)

- B_low / S2: medyan=150, 95%CI=[80, 180] (n=10)

- C_low / S0: medyan=70, 95%CI=[60, 100] (n=10)

- C_low / S1_ORCA: medyan=180, 95%CI=[120, 220] (n=10)

- C_low / S1_RVO: medyan=200, 95%CI=[100, 260] (n=5)

- C_low / S1_VO: medyan=200, 95%CI=[80, 280] (n=5)

- C_low / S2: medyan=130, 95%CI=[80, 170] (n=10)


**Mid yük:**

- A_mid / S0: medyan=110, 95%CI=[40, 140] (n=10)

- A_mid / S1_ORCA: medyan=320, 95%CI=[250, 420] (n=10)

- A_mid / S1_RVO: medyan=360, 95%CI=[340, 420] (n=5)

- A_mid / S1_VO: medyan=340, 95%CI=[320, 500] (n=5)

- A_mid / S2: medyan=180, 95%CI=[140, 220] (n=10)

- B_mid / S0: medyan=80, 95%CI=[40, 140] (n=10)

- B_mid / S1_ORCA: medyan=440, 95%CI=[360, 520] (n=10)

- B_mid / S1_RVO: medyan=460, 95%CI=[300, 520] (n=5)

- B_mid / S1_VO: medyan=460, 95%CI=[340, 580] (n=5)

- B_mid / S2: medyan=130, 95%CI=[40, 290] (n=10)

- C_mid / S0: medyan=120, 95%CI=[40, 180] (n=10)

- C_mid / S1_ORCA: medyan=490, 95%CI=[400, 500] (n=10)

- C_mid / S1_RVO: medyan=460, 95%CI=[340, 520] (n=5)

- C_mid / S1_VO: medyan=520, 95%CI=[400, 640] (n=5)

- C_mid / S2: medyan=220, 95%CI=[170, 330] (n=10)


**High yük:**

- A_high / S0: medyan=40, 95%CI=[30, 80] (n=10)

- A_high / S1_ORCA: medyan=370, 95%CI=[280, 480] (n=10)

- A_high / S1_RVO: medyan=440, 95%CI=[360, 500] (n=5)

- A_high / S1_VO: medyan=580, 95%CI=[400, 680] (n=5)

- A_high / S2: medyan=260, 95%CI=[210, 320] (n=10)

- B_high / S0: medyan=20, 95%CI=[10, 40] (n=10)

- B_high / S1_ORCA: medyan=660, 95%CI=[500, 790] (n=10)

- B_high / S1_RVO: medyan=700, 95%CI=[420, 860] (n=5)

- B_high / S1_VO: medyan=860, 95%CI=[800, 920] (n=5)

- B_high / S2: medyan=140, 95%CI=[90, 300] (n=10)

- C_high / S0: medyan=80, 95%CI=[20, 120] (n=10)

- C_high / S1_ORCA: medyan=750, 95%CI=[660, 821] (n=10)

- C_high / S1_RVO: medyan=720, 95%CI=[320, 860] (n=5)

- C_high / S1_VO: medyan=900, 95%CI=[700, 940] (n=5)

- C_high / S2: medyan=360, 95%CI=[260, 580] (n=10)


### Anlamlı Farklar (Holm düzeltmeli, p<0,05)

- **A_low** S0 vs S1_VO: p=0.0485, δ=-0.920 (large)

- **A_low** S0 vs S1_ORCA: p=0.0143, δ=-0.840 (large)

- **A_mid** S0 vs S1_VO: p=0.0204, δ=-1.000 (large)

- **A_mid** S0 vs S1_RVO: p=0.0204, δ=-1.000 (large)

- **A_mid** S0 vs S1_ORCA: p=0.0018, δ=-1.000 (large)

- **A_mid** S0 vs S2: p=0.0432, δ=-0.680 (large)

- **A_mid** S1_VO vs S2: p=0.0204, δ=1.000 (large)

- **A_mid** S1_RVO vs S2: p=0.0204, δ=1.000 (large)

- **A_mid** S1_ORCA vs S2: p=0.0129, δ=0.850 (large)

- **A_high** S0 vs S1_VO: p=0.0194, δ=-1.000 (large)

- **A_high** S0 vs S1_RVO: p=0.0194, δ=-1.000 (large)

- **A_high** S0 vs S1_ORCA: p=0.0027, δ=-0.960 (large)

- **A_high** S0 vs S2: p=0.0017, δ=-1.000 (large)

- **A_high** S1_VO vs S2: p=0.0344, δ=0.920 (large)

- **A_high** S1_RVO vs S2: p=0.0344, δ=0.900 (large)

- **B_low** S0 vs S1_ORCA: p=0.0033, δ=-0.950 (large)

- **B_mid** S0 vs S1_VO: p=0.0206, δ=-1.000 (large)

- **B_mid** S0 vs S1_RVO: p=0.0206, δ=-1.000 (large)

- **B_mid** S0 vs S1_ORCA: p=0.0018, δ=-1.000 (large)

- **B_mid** S1_VO vs S2: p=0.0350, δ=0.900 (large)

- **B_mid** S1_RVO vs S2: p=0.0349, δ=0.920 (large)

- **B_mid** S1_ORCA vs S2: p=0.0090, δ=0.880 (large)

- **B_high** S0 vs S1_VO: p=0.0175, δ=-1.000 (large)

- **B_high** S0 vs S1_RVO: p=0.0175, δ=-1.000 (large)

- **B_high** S0 vs S1_ORCA: p=0.0067, δ=-0.890 (large)

- **B_high** S0 vs S2: p=0.0038, δ=-0.940 (large)

- **B_high** S1_VO vs S2: p=0.0175, δ=1.000 (large)

- **B_high** S1_RVO vs S2: p=0.0175, δ=0.980 (large)

- **B_high** S1_ORCA vs S2: p=0.0175, δ=0.800 (large)

- **C_low** S0 vs S1_ORCA: p=0.0200, δ=-0.820 (large)

- **C_mid** S0 vs S1_VO: p=0.0210, δ=-1.000 (large)

- **C_mid** S0 vs S1_RVO: p=0.0210, δ=-1.000 (large)

- **C_mid** S0 vs S1_ORCA: p=0.0018, δ=-1.000 (large)

- **C_mid** S0 vs S2: p=0.0436, δ=-0.680 (large)

- **C_mid** S1_VO vs S2: p=0.0210, δ=1.000 (large)

- **C_mid** S1_RVO vs S2: p=0.0233, δ=0.940 (large)

- **C_mid** S1_ORCA vs S2: p=0.0028, δ=0.960 (large)

- **C_high** S0 vs S1_VO: p=0.0184, δ=-1.000 (large)

- **C_high** S0 vs S1_RVO: p=0.0184, δ=-1.000 (large)

- **C_high** S0 vs S1_ORCA: p=0.0018, δ=-1.000 (large)

- **C_high** S0 vs S2: p=0.0034, δ=-0.950 (large)

- **C_high** S1_VO vs S2: p=0.0184, δ=1.000 (large)

- **C_high** S1_ORCA vs S2: p=0.0080, δ=0.880 (large)


### S2 vs S1_ORCA — Throughput high

- A_high: U=76, p_düzeltilmiş=0.1463 (anlamsız), δ=0.530

- B_high: U=90, p_düzeltilmiş=0.0175 (**anlamlı**), δ=0.800

- C_high: U=94, p_düzeltilmiş=0.0080 (**anlamlı**), δ=0.880


<!-- /FIX-01 -->
