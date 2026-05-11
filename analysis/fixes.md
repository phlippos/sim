# Tez İyileştirme Fix Listesi

Her fix bağımsız çalıştırılabilir, kendi kabul kriteri var. Sıra **öncelik**e göre — bağımlılıklar Dependencies satırında.

Konvansiyon:
- **Effort:** S = <2 saat, M = yarım gün, L = 1 gün, XL = 2+ gün
- **Risk:** düşük / orta / yüksek (compute süresi veya kod karmaşıklığı)

---

## TIER 1 — Bilimsel kaliteyi katlayacak, az iş

### FIX-01 — İstatistiksel anlamlılık testleri
**Sorun:** Tüm "+%X kazanç" iddiaları p-değeri/CI olmadan; n=5'te σ büyük olduğu için S2 vs S1 CI'leri örtüşüyor olabilir.
**Effort:** S | **Risk:** düşük | **Dependencies:** yok

**Kapsam:**
- `analysis/stats.py` (yeni): her (map, load) hücresi için politikalar arası Mann-Whitney U + bootstrap %95 CI.
- Tablo 1-7 için pairwise S2-vs-X testleri (5 politika × kendisi-dışındaki 4 = 4 test/hücre).
- Multiple comparison için Holm correction.

**Çıktı:**
- `analysis/stats_summary.csv` — her hücre × pair için U, p, CI_lower, CI_upper, effect_size (Cliff's delta).
- `rapor.md` Tablo 1-5 altına "anlamlı farklar (p<0.05): S2-vs-S0, S2-vs-S1_RVO" gibi tek satır not.

**Kabul kriteri:**
- Throughput high'ta S2-vs-S1_ORCA p-değeri raporlanmış.
- En az bir grafik (Şekil 1) error bar yerine bootstrap CI ile yeniden çizilmiş.

---

### FIX-02 — Hard-collision metriği (fiziksel temas)
**Sorun:** "Collision" tanımı clearance < 2r yani yakın geçiş; gerçek örtüşme ile karışıyor, Tablo 4'teki rakamlar abartılı.
**Effort:** S | **Risk:** düşük | **Dependencies:** yok

**Kapsam:**
- `analysis/build_figures.py` içindeki collision sayım fonksiyonuna `hard_collision_count` ekle (clearance < r).
- Mevcut `collision_count` adını `near_miss_count` olarak ayrıştır.
- Tüm 225 koşunun `events.csv` / `agent_positions.csv` üzerinden yeniden hesapla (rerun değil, post-process).

**Çıktı:**
- Tablo 4'te iki sütun: near-miss / hard-collision.
- `rapor.md` Bölüm 6.5 güncellensin: "S2 high'ta near-miss 1739, hard-collision X (Y%)".

**Kabul kriteri:**
- Hard-collision sayısı near-miss'in <%10'u (fiziksel temas nadir olmalı).
- Eğer >%10 ise — ORCA garantisi sorunu, FIX-09'a bağlan.

---

### FIX-03 — Time-series throughput plot (Şekil 12)
**Sorun:** Tüm metrikler 180 s sonu özet; sistem steady-state'e ulaştı mı, S0 ne zaman çöktü görünmüyor.
**Effort:** S | **Risk:** düşük | **Dependencies:** yok

**Kapsam:**
- `analysis/build_figures.py`'a `fig12_throughput_timeseries.py` ekle.
- Her politika için A_high seed42'de cumulative completed orders vs t (5 eğri).
- İkinci panel: instant throughput (sliding window 30 s).

**Çıktı:**
- `figs/fig12_throughput_timeseries.png`
- `rapor.md` Bölüm 6.1 sonrası yeni alt-bölüm: "Zaman içinde davranış".

**Kabul kriteri:**
- S0 eğrisinin t≈30-60 s'de plateau'ya oturduğu görülmeli (çöküş anı).
- S2 eğrisinin lineer olmadığı, t<60 s'de warm-up rampası olduğu görünmeli.

---

### FIX-04 — Ablation izolasyonu: S2 = Hungarian + Reservation ayrıştırması
**Sorun:** S2'de iki şey aynı anda değişiyor; Bölüm 8.3'te "Hungarian baskın" iddiası ham karşılaştırma, formal değil.
**Effort:** M | **Risk:** orta (compute süresi) | **Dependencies:** yok

**Kapsam:**
- Yeni iki politika tanımı `ScenarioConfig.py`'da:
  - `S2_NO_RES` — ORCA + Hungarian + reservation **kapalı**
  - `S2_NO_HUN` — ORCA + FIFO + reservation **açık**
- Scenario YAML üretici (`generate_scenarios.py`) bu iki politikayı dahil etsin.
- 3 harita × 3 yük × 5 seed × 2 yeni politika = **90 koşu**.

**Çıktı:**
- `results/` altında 90 yeni klasör.
- Tablo 1'e iki yeni satır; ya da ek bir Tablo 1b "ablation".
- `rapor.md` Bölüm 8.3 yeniden yazılsın — iddialar artık kanıtlanmış.

**Kabul kriteri:**
- S2_NO_RES tput high ≥ S1_ORCA tput high (Hungarian katkısını izole gösterir).
- S2_NO_HUN tput high < S2 tput high (reservation katkısının var olduğunu — küçük de olsa — gösterir).
- 4 worker ile <2 saat sürmeli.

---

## TIER 2 — Reservation'ı gerçekten anlamlı yap

### FIX-05 — Cross-intersection segment birleşmesi
**Sorun:** Bölüm 9.2 madde 4'teki açık bug — kavşaklarda zıt yönden gelen ajanlar birbirini görmüyor.
**Effort:** M-L | **Risk:** orta | **Dependencies:** yok

**Kapsam:**
- `GridMap.py` içinde `isCorridor` segmentlerini detect ederken kavşak hücrelerini ortak token havuzuna at.
- `FlowFieldPlanner._runCorridorGating` (L977-1080) içinde token kontrolünü segment seviyesinden "junction-aware" segment seviyesine taşı.
- `ReservationServer/corridor_detector.py` ile aynı mantığı paylaş — duplicate olmasın.

**Çıktı:**
- Birim test: iki ajanın L-junction'a zıt yönden geldiği unit test (`test_corridor_junction.py`).
- A_high seed42'de gridlock sayısı 1 → 0 hedefi.

**Kabul kriteri:**
- Yeni unit test geçiyor.
- A_high'ta 5 seed median gridlock azaldı (mevcut: 1, hedef: ≤1 ortalama).
- Regression yok: Tablo 1 throughput rakamları ±%5 dahilinde.

---

### FIX-06 — isCorridor tanımını gevşet (2-cell genişlik)
**Sorun:** Map B %5, Map C %2 kapsama — reservation neredeyse pasif.
**Effort:** M | **Risk:** orta (regression riski) | **Dependencies:** FIX-05 (önce yapılması güvenli)

**Kapsam:**
- `GridMap.py` `isCorridor` mantığı şu an "iki yanı duvar 1-cell free". Gevşet:
  - 2-cell genişliği de "corridor" say, capacity=2 (yan yana iki ajan).
  - Veya "geçişi engellemeyen ama alternatif yol yok" tanımına geç (BFS ile alternate-path check).
- Approach zone'u BFS ile door'dan 2-3 hücre derinleştir.

**Çıktı:**
- Map B/C koridor kapsamı raporlansın (önce/sonra %).
- 225 koşu rerun (sadece S2) — diğer politikalar etkilenmez.

**Kabul kriteri:**
- Map B kapsama %5 → ≥%20.
- Map C kapsama %2 → ≥%10.
- S2 tput high'ta regression yok (en az aynı kalmalı).
- TTC_p5 high iyileşmeli (gerçek kazanç sinyali).

---

### FIX-07 — Productive utilization metriği
**Sorun:** Bölüm 6.4'te tanım hatası kabul edilmiş ama düzeltilmemiş; Tablo 7'deki S0 %81.5 hâlâ yanıltıcı.
**Effort:** S | **Risk:** düşük | **Dependencies:** yok

**Kapsam:**
- `analysis/build_figures.py` utilization hesabını değiştir:
  ```python
  productive_util = (state == EXECUTE) & (speed > 0.1 m/s)
  ```
- Tablo 7'ye iki sütun: `util_raw`, `util_productive`.
- Şekil 5 fairness panelinde productive util kullan.

**Çıktı:**
- Güncellenmiş Tablo 7.
- `rapor.md` Bölüm 6.4 güncellensin — "Toyota production system" anlatısı sayılarla teyit edilmiş olur.

**Kabul kriteri:**
- S0 productive_util high <%10 (bloklanmış olduğunu sayısal göstermeli).
- S2 productive_util > S0 productive_util (ham util tersi).

---

### FIX-08 — Completion-weighted cycle time
**Sorun:** Survivor bias (Bölüm 8.1) tespit edilmiş ama metrik düzeltilmemiş; Tablo 3 S0 p50 = 24s "iyi" gibi okunabilir.
**Effort:** S | **Risk:** düşük | **Dependencies:** yok

**Kapsam:**
- `analysis/build_figures.py`'a `effective_cycle_time` ekle:
  - Tamamlanmamış order'lar için cycle = 180 s (max) atanır.
  - Veya `weighted_cycle = cycle_p50 / completion_rate`.
- Tablo 3'e ek sütun veya alt-tablo.

**Çıktı:**
- Tablo 3b "tamamlama-ağırlıklı".
- Bölüm 6.3 sonunda "düzeltilmiş cycle time" alt-paragrafı.

**Kabul kriteri:**
- S0 effective_p50 > 100 s high'ta (gerçek darlık).
- S2 effective_p50 hâlâ en düşük (sonuç ters dönmemeli, sadece S0 yanılgısı kapanmalı).

---

## TIER 3 — Bilimsel kapsama genişlet

### FIX-09 — Integration error karakterizasyonu (dt-sensitivity)
**Sorun:** ORCA'nın `min_distance_p5 = -0.19 m` (gerçek örtüşme). Garanti iddiası kırılıyor.
**Effort:** M | **Risk:** düşük | **Dependencies:** yok

**Kapsam:**
- A_high seed42'de dt ∈ {0.1, 0.05, 0.025} için S1_ORCA ve S2 koş — 6 ek koşu.
- `min_distance_p5`, `hard_collision_count` (FIX-02), tput'u dt'nin fonksiyonu olarak rapor et.

**Çıktı:**
- Şekil 13 — `fig13_dt_sensitivity.png` (3 panel: min_dist, collision, tput vs dt).
- Bölüm 6.5 genişlet: "Integration error N tick'in %X'inde oluşur; dt = 0.05'te düzelir".

**Kabul kriteri:**
- dt küçüldükçe min_dist iyileşmeli (monoton).
- Hard collision count dt=0.025'te ≈0.

---

### FIX-10 — τ-sweep'i çoklu seed'e genişlet
**Sorun:** Bölüm 8.4'teki τ analizi n=1 (tek seed, tek harita).
**Effort:** M | **Risk:** düşük (compute) | **Dependencies:** yok

**Kapsam:**
- Mevcut 12 koşuyu 4 seed daha ekleyerek 60'a çıkar (3 politika × 4 τ × 5 seed).
- `parse_tau_results.py` median ± std raporlasın.

**Çıktı:**
- Şekil 7 ablation güncellensin — error bar'lı.
- "Tatlı nokta" iddiaları artık median'a dayanıyor.

**Kabul kriteri:**
- ORCA τ=0.8 piki 5 seed median'da da görünüyor (yoksa iddia düşer, dürüstçe yaz).

---

### FIX-11 — Bottleneck haritası ekle (stress-test reservation)
**Sorun:** A/B/C haritalarında reservation pasif; "çalıştığı" rejim hiç gösterilmemiş.
**Effort:** M | **Risk:** düşük | **Dependencies:** FIX-05, FIX-06 (önce yapılması daha anlamlı)

**Kapsam:**
- `maps/map_D_bottleneck.yaml` — tek dar geçit (1-cell), iki yanda istasyon kümeleri.
- 1 harita × 1 yük (high) × 5 politika × 5 seed = **25 koşu**.

**Çıktı:**
- `rapor.md`'ye Bölüm 8.7 "Bottleneck rejimi" ekle.
- Reservation'ın kapsamı %50+ olmalı bu haritada → S2'nin gerçek değeri ortaya çıkar.

**Kabul kriteri:**
- Reservation kapsama ≥%50.
- S2 tput, S1_ORCA tput'tan ≥%30 yüksek (mevcut farkın 2+ katı).

---

### FIX-12 — Bursty order arrival
**Sorun:** Sadece Poisson; gerçek depo bursty (truck arrives → 20 order).
**Effort:** M | **Risk:** düşük | **Dependencies:** yok

**Kapsam:**
- `OrderGenerator.py`'a `BurstyArrival` modu: Poisson(λ_low) + her T saniyede N order patlama.
- Aynı ortalama λ, farklı varyans.
- 1 senaryo (B_mid) × 5 politika × 5 seed = **25 koşu**.

**Çıktı:**
- `rapor.md` Bölüm 8.8 "Bursty rejim" — politikaların burst'e tepkisi.
- Hipotez: Hungarian burst'te belirgin avantaj sağlar (FIFO patlamayı sırayla yer).

**Kabul kriteri:**
- Bursty senaryoda S2-vs-S1_ORCA farkı, Poisson'dakinden büyük (mantıklı sonuç).

---

### FIX-13 — Literatür baseline: PIBT
**Sorun:** Sadece kendi varyantlarınla kıyas; "kime karşı?" sorusu açık.
**Effort:** L | **Risk:** orta (algoritma implement) | **Dependencies:** yok

**Kapsam:**
- `local_controller_orca` paketine `PIBTPolicy` ekle (~200 satır).
- Okumura et al. 2019, *Priority Inheritance with Backtracking for Iterative Multi-agent Path Finding* referansı.
- 3 harita × 3 yük × 5 seed × 1 politika = **45 koşu**.

**Çıktı:**
- Tablo 1'e PIBT satırı.
- `rapor.md` Bölüm 2'ye PIBT açıklaması, Bölüm 5'e karşılaştırma yorumu.

**Kabul kriteri:**
- PIBT en az S1_ORCA seviyesinde performans verir (sağlık testi — değilse implement bug'ı var).
- S2 PIBT'i throughput'ta veya güvenlikte geçer (geçmezse tez teziyle yüzleşmek lazım).

---

## TIER 4 — Mevcut iddiaları sağlamlaştır

### FIX-14 — Seed sayısını 10'a çıkar
**Sorun:** n=5 → standart hata büyük → CI'lar örtüşüyor (FIX-01 doğrulayacak).
**Effort:** M | **Risk:** düşük (sadece compute) | **Dependencies:** FIX-01 sonrası karar verilebilir

**Kapsam:**
- Yeni 5 seed: {2025, 7, 31415, 9999, 31}.
- 3 × 3 × 5 × 5 = **225 ek koşu**, 4 worker ile ~3 saat.
- Sadece S0, S1_ORCA, S2 için (10 seed) — VO/RVO orijinal 5 seed kalsın (compute tasarrufu).

**Çıktı:**
- Ana tablolar 10 seed median ± std ile güncellensin.

**Kabul kriteri:**
- FIX-01'deki anlamlı çıkmayan farklar 10 seed'le anlamlı oluyor mu? Cevap "evet" ise rapor güçlenir; "hayır" ise iddiayı yumuşat.

---

### FIX-15 — Reproducibility appendix
**Sorun:** "Replay bit-eşitliği ✓" tek satır; jüri için yetersiz.
**Effort:** S | **Risk:** düşük | **Dependencies:** yok

**Kapsam:**
- Bir koşuyu iki kez çalıştır, `events.csv` ve `agent_positions.csv` diff'i göster (boş olmalı).
- `Makefile`'a `make verify-repro` hedefi ekle.

**Çıktı:**
- `rapor.md` Appendix B.2 — komut, diff çıktısı, hash karşılaştırması.

**Kabul kriteri:**
- `make verify-repro` 0 exit code ile biter.

---

### FIX-16 — Battery model en az 1 senaryoda aktif
**Sorun:** BatteryModel kodlanmış ama deneylerde `charge=infinite`. Gerçek depo için kritik.
**Effort:** M | **Risk:** orta (yeni davranış) | **Dependencies:** yok

**Kapsam:**
- B_mid senaryosunda battery_capacity = 60s, charge_at_dock=true.
- 1 senaryo × 5 politika × 5 seed = **25 koşu**.

**Çıktı:**
- `rapor.md` Bölüm 8.9 "Battery-aware operasyon" — throughput'a etkisi.

**Kabul kriteri:**
- Tüm politikalarda throughput düşmüş (mantıklı — şarj zamanı kayıp).
- S2'nin sıralamadaki yeri korunmuş (sağlamlık).

---

## Bağımlılık grafiği

```
FIX-01 ─┐
FIX-02 ─┼─→ (rapor güncellemesi)
FIX-03 ─┘
FIX-04 (bağımsız, compute ağır)
FIX-05 ─→ FIX-06 ─→ FIX-11
FIX-07, FIX-08 (bağımsız, S)
FIX-09, FIX-10, FIX-12 (bağımsız)
FIX-13 (bağımsız, L)
FIX-01 ─→ FIX-14 (karar bağlı)
FIX-15, FIX-16 (bağımsız)
```

## Önerilen sıra

**Bu hafta (T1):** FIX-01 → FIX-02 → FIX-03 → FIX-07 → FIX-08 (toplam ~1 gün kod + post-process)

**Önümüzdeki hafta (T2):** FIX-04 (compute paralelde) + FIX-05 → FIX-06 → FIX-11 (reservation hikayesi)

**İki hafta sonra (T3-4):** FIX-09, FIX-10, FIX-12, FIX-13 (kapsam genişletme)

**Son:** FIX-14, FIX-15, FIX-16 (sağlamlaştırma)
