Tamam, bunu gerçek dünyadan “depo robotu” hikâyesiyle kafaya çivileyelim.

## Üç karakter: map, odom, base_link

- **base_link**: Robotun gövdesi. “Robotun kendisi.”
    
- **odom**: Robotun _kendi hesapladığı_ konum dünyası. (Teker enkoderi + IMU ile dead-reckoning)
    
- **map**: Depo zemininin “gerçek/kalıcı” koordinatı. (Harita, bina duvarları, rafların sabit olduğu dünya)
    

Şimdi asıl fark:

## Gerçek dünya örneği: teker enkoderi yalan söyler (yavaş yavaş)

Robot dock’ta başlıyor. Gerçekte başlangıç noktası:

- **map**’te: (0.0, 0.0)
    

Robot 20 metre düz gidiyor.

### Robotun kendi iç hesabı (odom)

Teker enkoderi kayıyor, zemin tozlu, lastik azıcık patinaj…  
Robot “ben 20.0m gittim” sanıyor ama aslında **19.6m** gitmiş olabilir.

Yani:

- `odom → base_link` robotun **kendi hikâyesi** (kısa vadede pürüzsüz, ama zamanla drift birikir)
    

### Haritaya göre gerçek (map)

Harita (SLAM/AMCL/LiDAR matching) duvarları/rafları görünce der ki:  
“Hayır dostum, sen haritaya göre 19.6m ileridesin.”

İşte burada devreye **map→odom** girer.

## map→odom ne yapıyor?

**map→odom**, odom’un “kaymış dünyasını” haritanın “gerçek dünyasına” hizalayan düzeltme dönüşümüdür.

Şöyle düşün:

- `odom` frame’i robotla birlikte **sürükleniyor** (drift ediyor).
    
- `map` frame’i bina gibi: **sabit**.
    

Robotun pozunu haritaya koymak için TF zinciri şöyle olur:

`map → odom → base_link`

Matematiksel olarak:  
**T(map→base_link) = T(map→odom) × T(odom→base_link)**

- `T(odom→base_link)`: enkoderin söylediği (driftli) poz
    
- `T(map→odom)`: lokalizasyonun bulduğu düzeltme
    

Bu düzeltme sayesinde robot haritada doğru yere oturur.

## Çok somut sayı örneği

Robot “odom’a göre” 20.0m ileride diyor:

- `odom→base_link = +20.0m`
    

Ama harita sensörleri “gerçekte 19.6m” diyor.

Bunu TF ile çözmek için `map→odom` şöyle bir ofset içerebilir:

- `map→odom = −0.4m` (yani odom frame’ini haritada 0.4m geri kaydır)
    

Sonuç:

- `map→base_link = (−0.4) + 20.0 = 19.6m` ✅
    

Bu kadar.

## Peki neden iki ayrı frame var? Neden sadece map kullanmıyoruz?

Çünkü:

- **odom** çok pürüzsüz ve kesintisizdir (teker/IMU sürekli akar). Kontrol (PID, takip, hız kontrol) için güzel.
    
- **map** düzeltmelidir ama “zıplayabilir”: Lokalizasyon bir anda “ha 3 cm sağdaymışsın” diyebilir. Bu kontrol için bazen rahatsız edici olabilir.
    

Bu yüzden ROS dünyasında klasik düzen:

- Kontrolcü/teker odom: `odom→base_link`
    
- Lokalizasyon: `map→odom`
    
- Haritaya göre poz: `map→base_link` (ikisini zincirleyerek)
    

## Senin simde neden “map ≡ odom” dedik?

Sen şu an drift simüle etmiyorsun, sensör lokalizasyonu da yok.  
O yüzden:

- `map→odom = identity` (0 ofset, 0 rotasyon)
    
- Yani “robotun odom’u zaten harita kadar doğru” varsayımı
    

Bu fazda amaç: **TF ağacını temiz kurmak**.

İleride sensör ve lokalizasyon ekleyince:

- `map→odom` artık identity olmayacak,
    
- ama senin `odom→base_link` yayınlaman yine aynı kalacak.
    

Kısacası:  
**odom = robotun kendi kayabilen koordinatı**  
**map = dünyanın sabit koordinatı**  
**map→odom = drift düzeltmesi**

Bunu bir kere sindirince TF ağacı zihninde “depodaki GPS + teker sayacı” gibi yerine oturuyor.


Aynen doğru düşünüyorsun: **Unity’de “tanrısal gerçek poz” (ground truth) varken bile**, istersen üstüne **robotun “inanışını” (odometry + drift)** ve sonra da **sensörle düzeltme (lokalizasyon)** ekleyip daha gerçekçi hale getirebilirsin. Bunu temiz yapmanın püf noktası şu: **iki ayrı dünya** tutmak.

## 1) İki dünya modeli: “Gerçek” vs “Robotun bildiği”

### Dünya A — Ground truth (Unity’nin bildiği)

- Robotun gerçek pozu: `pose_true`
    
- Unity fizik/komutlardan çıkan “hakikat”.
    

### Dünya B — Odometry / belief (robotun sandığı)

- Robotun odom pozu: `pose_odom`
    
- Bunu **hızları entegre ederek** üretirsin (ve içine drift/noise/bias katarsın).
    

Bu ayrımı kurduğun an, gerçeğe çok benzer bir mimari elde ediyorsun.

## 2) Drift eklemek istersen neyi “bozmalısın”?

Drift’in kaynağı genelde odom’dur, yani:

- `odom→base_link` **driftli** olur.
    
- `map` sabit kalır.
    
- Drift’i telafi etmek için ileride `map→odom` düzeltmesi gerekir.
    

Unity’de pratik drift yöntemleri:

- **Wheel slip**: lineer hızın %1–3’ünü “fazla/eksik” entegre et (ölçek hatası).
    
- **Yaw bias**: `omega`’ya küçük sabit bias ekle (örn. +0.5°/s gibi minik).
    
- **Gürültü**: her tick küçük random ekle (white noise), ama tek başına yeterli değil; bias daha gerçekçi.
    

## 3) Sensör yokken bile “lokalizasyon varmış gibi” simüle edebilirsin

Şöyle bir ara aşama çok işe yarar:

- `odom→base_link` = driftli belief
    
- `map→base_link` = Unity ground truth (gerçek)
    
- Buradan **`map→odom`’u hesaplayıp** yayınlarsın:
    

**`map→odom = map→base_link_true × inverse(odom→base_link_drift)`**

Bu sana şunu sağlar:

- TF ağacı gerçek robot mimarisi gibi olur,
    
- drift eklersin,
    
- ama “lokalizasyon”u şimdilik kusursuz yapmış olursun (çünkü ground truth kullanıyorsun).
    

Sonra sensör eklediğinde, sadece `map→odom`’un kaynağını değiştirirsin (ground truth yerine gerçek lokalizasyon algoritması).

## 4) Sensör ekleyince ne değişecek?

O zaman artık `map→base_link_true`’yu “bedavadan” kullanmayacaksın. Yerine:

- Lidar benzeri: Unity raycast ile 2D scan üret (çok kolay ve etkili).
    
- IMU benzeri: yaw rate + gürültü
    
- Encoder benzeri: teker hızları + slip
    

Ve lokalizasyon şunlardan biriyle `map→odom` üretir:

- Basit: “scan matching” (raycast taramasını map’e uydurma)
    
- Daha klasik: AMCL mantığı (particle filter)
    
- SLAM istiyorsan: o daha ağır ama yol aynı
    

## 5) Senin bugün için en doğru “ilerlemeli plan”

### Faz 1 (şu an): Stabil altyapı

- `map→odom` = **static identity**
    
- `odom→base_link_<id>` = **Unity ground truth**
    
- Amaç: TF/Odom temiz, RViz hatasız.
    

### Faz 2: Drift’i ekle (hala sensör yok)

- `odom→base_link_<id>` = **driftli odom**
    
- `map→odom` = **dinamik** (ground truth ile düzeltme formülünden)
    
- Bu aşama sana “gerçekçi TF davranışı” kazandırır.
    

### Faz 3: Sensör + gerçek lokalizasyon

- `map→odom` artık ground truth’tan değil, sensör tabanlı algoritmadan gelir.
    
- Drift varsa bile robot haritada doğru kalır (ama belirsizlik vs. olur).
    

## 6) Raf düşmesi / ortam değişmesi sensörle neden önemli?

Eğer sensör eklediğinde ortam değişiyorsa:

- Lokalizasyonun “harita uyumu” düşer.
    
- Bu gerçek dünyada da böyledir (harita eskirse).
    

Bu yüzden iyi pratik:

- **Statik harita** (bina) ayrı,
    
- **dinamik engeller** (düşen raf, arızalı robot) ayrı katman/marker/obstacle olarak işlenir.
    

TF bunun için değil; TF sadece “bu objeyi hangi frame’de nereye koyuyorum?”u standardize eder.

---

Kısacası: Unity’de sensör kullanmasan bile TF/Odom’u doğru kurman şart. Drift eklemek istiyorsan “robotun bildiği” pozu boz; sonra sensör ekleyince `map→odom`’u sensörle düzelt. Bu mimari seni ileride hiçbir şeyi kırmadan gerçekçiliğe taşıyor.



![[Pasted image 20251227203109.png]]
![[Pasted image 20251227203119.png]]
![[Pasted image 20251227213006.png]]
![[Pasted image 20251227213029.png]]![[Pasted image 20251227213044.png]]
![[Pasted image 20251227213056.png]]
![[Pasted image 20251227213108.png]]
![[Pasted image 20251227213122.png]]
![[Pasted image 20251227213133.png]]