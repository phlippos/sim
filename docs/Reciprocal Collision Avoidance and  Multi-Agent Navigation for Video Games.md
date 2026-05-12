

## What problem HRVO fixes

- **VO (Velocity Obstacle):** “If I (A) move with velocity `v`, will I collide with B soon?” All such bad `v` form a cone-shaped region `VOA|B`.
    
- **RVO (Reciprocal VO):** Splits responsibility 50–50: both agents adjust, reducing oscillations—but they can still choose **opposite passing sides**, causing a “reciprocal dance.”
    

**HRVO’s idea:** bias the forbidden region so **both agents naturally choose the same side to pass**. It does this by _hybridizing_ VO and RVO boundaries asymmetrically based on your current velocity direction.

## Geometry (intuition)

1. Compute the usual **VO** for A wrt B (velocities that would collide if B keeps `vB`).
    
2. Compute the **RVO** (the VO shifted so avoidance is shared).
    
3. Draw the **centerline** of the RVO wedge (the symmetry axis between “pass left” vs “pass right”).
    
4. Look at A’s **current velocity `vA`** relative to that centerline:
    
    - If `vA` sits **to the right** of the centerline, HRVO says, “prefer passing on the **right**.”
        
    - It **enlarges the forbidden region on the _left_ side** by taking that _left_ boundary from **VO** (stricter) while keeping the _right_ boundary from **RVO** (looser).
        
    - Mirror the construction if `vA` is left of the centerline.
        

Result: the **hybrid forbidden region `HRVOA|B`** is asymmetric—one side (the “don’t-pass” side) is **fatter**, nudging both agents to pick the same passing side and avoiding reciprocal dances.

## Minimal math backdrop (for context)

- **VO:** (VO_{A|B}={,v\mid \exists t>0:; t(v - v_B)\in D(p_B-p_A, r_A+r_B),})
    
- **RVO:** (RVO_{A|B}={,v\mid 2v - v_A \in VO_{A|B},})
    
- **HRVO:** constructed **geometrically** by taking one boundary from VO and the opposite boundary from RVO depending on which side of the centerline `vA` lies—there isn’t a single closed-form like RVO; it’s a side-by-side splice.
    

## How you use it in a loop

For each neighbor B of agent A, per tick:

1. Build `VOA|B`, `RVOA|B`, centerline.
    
2. Choose the **HRVO boundary pair** (RVO on the preferred side, VO on the discouraged side).
    
3. The union over neighbors gives A’s **forbidden-velocity region**.
    
4. Pick the **new velocity**: the feasible `v` **closest to your preferred velocity** (toward goal).
    
    - In practice (as in the HRVO library), a small geometric/LP solver picks `v` efficiently.
        

## Why it works in practice

- The asymmetric “don’t-pass” side breaks symmetry, **eliminating head-on oscillations** without communication.
    
- It stays **local, fast, and distributed**, so it scales to big crowds/robot fleets and plugs into game/robot engines.
![[Pasted image 20251026152657.png]]

Got it—here’s **HRVO (Hybrid Reciprocal Velocity Obstacles)** explained intuitively, then a small **worked numeric example** so you can see the math.

---

## Intuition (velocity space picture)

1. **VO (Velocity Obstacle):** the set of A’s velocities that would make A collide with B if B keeps its current velocity. In math:  
    [  
    VO_{A|B}={,v\mid \exists,t>0:;t,(v-v_B)\in D(p_B-p_A,,r_A+r_B),},  
    ]  
    i.e., (v) is “bad” if, relative to (v_B), A’s motion would drive the relative position into the collision disc. Geometrically this is a **cone/wedge** in velocity space with apex at (v_B).
    
2. **RVO (Reciprocal VO):** share avoidance 50–50: A adjusts half, B adjusts half. This is just VO shifted halfway toward (v_A):  
    [  
    RVO_{A|B}={,v\mid 2v - v_A \in VO_{A|B},}.  
    ]  
    RVO removes a lot of oscillations, but agents can still pick **opposite passing sides** and “dance.”
    
3. **HRVO (the fix):** take **one edge** from VO and the **other edge** from RVO to build a **hybrid wedge** that’s **wider on the side you don’t want**—so both agents naturally choose the _same_ passing side. Rule of thumb:
    

- If A’s current velocity lies **to the right of the RVO centerline**, A should pass **on the right**; so **enlarge the left side** by replacing that RVO edge with the stricter **VO** edge.
    
- If it lies **to the left**, mirror the rule.  
    This simple asymmetry kills the “reciprocal dance.”
    

---

## A tiny worked example (numbers)

**Setup (2D):**

- Radii: (r_A=r_B=0.5\Rightarrow r_\text{sum}=1.0).
    
- Positions: (p_A=(0,0),; p_B=(4,0)\Rightarrow p_{BA}=p_B-p_A=(4,0)).
    
- Velocities: (v_B=(-1,0)) (moving left), (v_A=(1,0.1)) (moving right, slightly up).
    
- Preferred velocity (toward goal): (v_\text{pref}=(1.5,0)).
    

**1) Build VO for A wrt B.**  
Axis points from A to B (the +x direction). The VO is a cone in A’s velocity space with **apex at (v_B)** and half-angle  
[  
\alpha=\arcsin!\left(\frac{r_\text{sum}}{|p_{BA}|}\right)=\arcsin!\left(\frac{1}{4}\right)\approx 14.48^\circ.  
]  
So VO’s two boundary lines (in (v=(v_x,v_y))) through ((-1,0)) have slopes (\pm\tan\alpha\approx \pm 0.258). (VO definition: )

**2) Build RVO.**  
RVO is VO shifted halfway toward (v_A), i.e., its **apex** is (\tfrac{v_A+v_B}{2}=\bigl(\tfrac{1-1}{2},\tfrac{0.1+0}{2}\bigr)=(0,0.05)). Same half-angle (\alpha). Its **centerline** is the line through ((0,0.05)) along +x. (RVO definition: )

**3) Decide side and build HRVO.**  
Our current (v_A=(1,0.1)) lies **above** the RVO centerline (y=0.05) → that’s the **left** side. HRVO therefore says: “**pass on the left**,” so keep the **RVO edge on the left (upper)** and **enlarge the right (lower) side** by using the **VO** edge there. Concretely:

- **Left/upper boundary (from RVO):** line through ((0,0.05)) with slope (+\tan\alpha):  
    (y = 0.05 + 0.258,x).
    
- **Right/lower boundary (from VO):** line through ((-1,0)) with slope (-\tan\alpha):  
    (y = -,0.258,(x+1)).
    

The **HRVO forbidden wedge** for A is the set of velocities between those two lines “ahead” along +x. (HRVO construction: )

**4) Pick a safe velocity close to your preference.**  
Check if (v_\text{pref}=(1.5,0)) is inside the HRVO wedge:

- Upper (RVO) line at (x=1.5): (y_\text{upper}=0.05+0.258(1.5)=0.437).
    
- Lower (VO) line at (x=1.5): (y_\text{lower}=-0.258(1.5+1)=-0.645).
    

Since (0\in[-0.645,,0.437]), (v_\text{pref}) is **inside** the forbidden region → not allowed.  
Nearest escape is to the **left/upper** boundary (distance (0.437) up), which is consistent with “pass left.” A valid choice is e.g.  
[  
v_\text{new}=(1.5,;0.437+\varepsilon),  
]  
just _above_ the upper line (tiny (\varepsilon>0) for safety). Next tick, B does the symmetric thing, so both agents naturally take the **same passing side** and the face-off vanishes. (Why HRVO prevents dances: )

---

## Micro-pseudocode (per neighbor B of A)

```text
# inputs: pA, vA, rA ; pB, vB, rB
# 1) build VO boundaries (apex vB, angle α from pB-pA, slopes ±tanα)
# 2) build RVO boundaries (apex (vA+vB)/2, same angle)
# 3) find which side of RVO centerline vA lies (left/right)
# 4) HRVO = take RVO edge on the preferred side, VO edge on the discouraged side
# 5) union all neighbor HRVO wedges → forbidden set
# 6) pick v_new = arg min ||v - v_pref|| s.t. v outside forbidden set (small 2D LP)
```

**That’s it:** HRVO = “RVO on the side you want, VO on the side you don’t,” decided by where your current velocity sits relative to the RVO centerline—an elegant asymmetry that breaks the stalemate.

If you want, I can turn this into a few lines of C# that assemble the two lines per neighbor and project (v_\text{pref}) to the nearest feasible point.




Tabii! **ORCA (Optimal Reciprocal Collision Avoidance)**’yı **tamamen sezgisel** şekilde anlatayım.

---

# ORCA’yı kemikte hisset: kısa hikâye

- **Yakına değil, biraz ileriye bak (≈2 sn).**  
    Her robot, önümüzdeki kısa ufukta (τ) herkesin nerede olacağını hayal eder. Eğer mevcut hızlarla “gelecek baloncuklar” çakışacaksa, potansiyel çarpışma var demektir.
    
- **Her komşu için “bu çizginin güvenli tarafında kal” kuralı.**  
    Hız uzayında (seçebileceğin tüm hızlar), her komşu sana düz bir **kaçınma çizgisi** dayatır. Tüm komşuların çizgilerinin **güvenli tarafında** kalırsan, o ufuk içinde çarpışmazsın.
    
- **Adil pay: en küçük gerekli düzeltmenin yarısı.**  
    ORCA, sizin ikinizi de çarpışmadan kurtaracak **en küçük** hız değişikliğini hesaplar ve bunu **yarı yarıya** paylaşır: sen yarısını yap, o da yarısını. Böylece kimse aşırı tepki vermez.
    
- **Yeni hızın:**  
    İstediğin hıza (**hedefe doğru**) **en yakın** olan ve **tüm çizgi kurallarına uyan** hızı seçersin. Çok kalabalıksa, **en az ihlal eden** (genelde azıcık yavaşlayan) hızı seçersin.
    

---

## Kaldırım analojisi (tek komşu)

Doğuya yürüyorsun; karşından biri geliyor.

1. 2 saniye sonrasına bakınca çarpışma var.
    
2. “İkiniz de _çok az_ yana kayın” – biri hafif sağa, diğeri hafif sola.
    
3. ORCA bu **en küçük** kaymayı hesaplar ve sana **yarısını** verir.
    
4. Hız uzayında bir çizgi: “Bu çizginin sağında kal.”
    
5. Sen de hedef hızına en yakın, çizginin güvenli tarafındaki hızı seçersin.  
    Sonuç: İkiniz de usulca kendi sağınıza kayar, **ne zikzak** ne de **panik fren** olur.
    

---

## Dar kapı mini-senaryosu (çok komşu)

Üç robot dar bir kapıya yaklaşıyor:

- Her komşu bir çizgi ekler.
    
- Tüm güvenli tarafların kesişimi **küçük bir izinli hız bölgesi** yapar.
    
- Sen bu bölgedeki **hedefine en yakın** noktayı seçersin → genelde **biraz yavaşlayıp** birinin arkasına konumlanırsın.
    
- Herkes bunu yerel ve bağımsız yapar; **akış** kendiliğinden oluşur.  
    _(Not: Kapı tek hücre genişliğindeyse fiziksel olarak yan yana geçiş yok; burada ORCA’ya ek olarak kısa süreli **rezervasyon** kuralı kullanmak gerekir.)_
    

---

## Neden sallanma/“dans” olmaz?

- **Karşılıklılık:** Herkes **yarım** düzeltme yapınca aşırı tepkiler ve ping–pong kaymalar olmaz.
    
- **En küçük değişim:** Hep **en az** gerekli sapma seçilir; yolun pürüzsüz kalır.
    
- **Düz çizgiler = düzgün bölge:** Bir sürü “şu çizginin bu tarafı” kuralı birleşince hâlâ düzgün (konveks) bir bölge kalır; hedef hıza en yakın nokta stabildir.
    

---

## Ayarlayacağın tek düğmeler

- **Ufuk (τ):** Büyükse erken ve yumuşak kaçınma; küçükse geç ve sert manevra.
    
- **Güvenlik yarıçapı:** Büyükse daha geniş mesafe bırakılır.
    
- **Komşu sınırı (k):** En yakın 8–12 komşu yeterlidir; CPU ve titreme azalır.
    
- **Hız/ivme sınırları:** Fiziksel gerçekçiliği korur.
    
- **Minik önyargı/jitter:** Tam simetrik durumlarda (baş-başa) birinin doğal olarak yol vermesini sağlar.
    

---

## Tek cümlelik özet

> **ORCA = Biraz ileriye bak, her komşu için çarpışmasızlığı sağlayacak en küçük “itme”yi bul, bunun _yarısını_ üstlen, sonra da tüm bu minik itmelere uyan ve hedef hızına en yakın olan hızı seç.**

İstersen bunu 10–15 satırlık yalın bir C# psödokoduyla da gösterebilirim.


Aşağıda **ORCA (Optimal Reciprocal Collision Avoidance)**’nın **tam matematiksel** çalışma mantığını (2-B’de) adım adım veriyorum: tanımlar → hız engeli (VO) → ufukla kısıtlı VO → ORCA düzlemi → küçük sayısal örnek.

---

# 1) Tanımlar (A ve B ajanları)

- Konumlar: (p_A, p_B \in \mathbb{R}^2)
    
- Hızlar: (v_A, v_B \in \mathbb{R}^2)
    
- Yarıçaplar: (r_A, r_B) (çarpışma için temas yarıçaplarının toplamı (R=r_A+r_B))
    
- Zaman ufku: (\tau>0) (ör. 2 s)
    

Göreli büyüklükler:  
[  
p_{BA}=p_B-p_A,\qquad v_{\text{rel}}=v_A-v_B.  
]

---

# 2) Hız Engeli (Velocity Obstacle, VO)

A’nın B’ye göre **çarpışmaya götüren** tüm hızları:  
[  
VO_{A|B} ;=;\bigl{,v\in\mathbb{R}^2;\big|;\exists, t>0:; p_{BA}+t,(v-v_B)\in D(0,R),\bigr},  
]  
burada (D(0,R)) merkezde (0), yarıçapı (R) olan disk.

Göreli hız uzayında (yani (u=v-v_B) yazarak) bu küme  
[  
\bigl{,u;\big|;\exists, t>0:;p_{BA}+t,u\in D(0,R),\bigr}  
]  
şeklinde, **tepesi orijinde** olan bir koni (iki doğrusal “bacak”) olur. Hız uzayında (v) ile çizdiğinizde tepe noktası (v_B)’dir.

**Koni bacaklarının** (2-B) yönleri, (p_{BA}) vektörüne (R) yarıçaplı diske teğet doğruların yönleriyle verilir. Yarı açı:  
[  
\alpha=\arcsin!\left(\frac{R}{|p_{BA}|}\right),\quad(|p_{BA}|>R).  
]

---

# 3) Ufukla sınırlı hız engeli (VO^{\tau})

Kısa ufukta (ör. (\tau=2,\text{s})) çarpışmaya sebep olacak hızlar:  
[  
VO^{\tau}_{A|B} ;=;\bigl{,v;\big|;\exists, t\in(0,\tau]:; p_{BA}+t,(v-v_B)\in D(0,R),\bigr}.  
]

Göreli hız uzayında (v_{\text{rel}}=v-v_B) ile:

- **Koni** (sonsuz zamanlı çarpışmaları kapsar),
    
- ve **kapama çemberi**: (t=\tau) için  
    [  
    v_{\text{rel}} \in ; -\frac{p_{BA}}{\tau} ;+; \frac{1}{\tau}, \partial D(0,R),  
    ]  
    yani merkezî (-p_{BA}/\tau), yarıçapı (R/\tau) olan çember.
    

Sınır (\partial VO^{\tau}) bu iki parçadan (koni bacakları + kapama çemberi yayı) oluşur.

---

# 4) ORCA’nın çekirdeği: “yarım düzeltme” ve **yarı-düzlem kısıtı**

Amaç, (v_A)’yı **en az değiştirerek** (VO^{\tau}_{A|B})’nin **dışına** taşımaktır ve bu **sorumluluğu 50-50** paylaşmaktır.

**Adımlar (A, komşu B için):**

1. Göreli hız: (v_{\text{rel}}=v_A-v_B).
    
2. Eğer (v_{\text{rel}}\notin VO^{\tau}_{A|B}) ise **düzeltme yok**: (u=0).  
    Aksi halde, (v_{\text{rel}})’i (\partial VO^{\tau}_{A|B})’ye en kısa yoldan çıkaracak vektörü bulun:  
    [  
    u ;=; \arg\min_{w\in \partial VO^{\tau}_{A|B}};|w-v_{\text{rel}}|;-;v_{\text{rel}}.  
    ]  
    (Geometri olarak üç durum: **bacak**lara ortogonal izdüşüm, **çember**e radyal izdüşüm, nadiren **tepe**.)
    
3. Sınırdaki en yakın noktada dışarı bakan birim normal (n)’yi alın (koninin bacağında **sabit**, çemberde **radyal**) ve **yarı-düzlem** kısıtını yazın:  
    [  
    \boxed{\ (v - (v_A + \tfrac{1}{2}u))\cdot n ;\ge; 0\ }  
    ]  
    Burada (\tfrac{1}{2}u), **yarım** düzeltmeyi (karşılıklılık) temsil eder.
    
4. Bütün komşular için bu kısıtları toplayın → **izinli hız bölgesi** (konveks çokgen).
    
5. Seçim:  
    [  
    v_A^{\star} ;=; \arg\min_{v;\text{tüm kısıtları sağlar}};|,v - v_{\text{pref}},|.  
    ]  
    (RVO2, 2-B doğrusal programlamayı beklenen (O(k)) zamanda çözer; kesişim boşsa “en az ihlal eden” çözüme projeksiyon yapar.)
    

---

# 5) Küçük sayısal örnek (2-B, bacak durumu)

**Veriler**  
(;r_A=r_B=0.5\Rightarrow R=1.0;\quad p_A=(0,0),;p_B=(4,0)\Rightarrow p_{BA}=(4,0))  
(;v_A=(1,0.10),; v_B=(-1,0),; \tau) yeterince büyük (bacak etkin).

**Koni yarı açısı**  
[  
\alpha=\arcsin!\left(\frac{1}{4}\right)\approx 14.48^\circ,\qquad m=\tan\alpha\approx 0.258.  
]  
Bacak doğruları (göreli hız uzayında) (y=\pm m x).

**Göreli hız**  
[  
v_{\text{rel}}=v_A-v_B=(2,,0.10).  
]  
(x=2) için sınırlar (\pm m x=\pm 0.516). (0.10\in[-0.516,,0.516]) → **içeride**.

**En yakın sınır ve (u)** (üst bacak (y=mx) seçelim):  
Doğruya mesafe  
[  
d=\frac{|mx-y|}{\sqrt{1+m^2}}=\frac{0.516-0.10}{\sqrt{1+0.258^2}}  
\approx \frac{0.416}{1.033}\approx 0.403.  
]  
Dışa bakan birim normal  
[  
n=\frac{(-m,,1)}{\sqrt{1+m^2}}\approx(-0.25,,0.968).  
]  
Düzeltme vektörü  
[  
u=d,n\approx 0.403\cdot(-0.25,,0.968)\approx(-0.101,,0.391).  
]

**ORCA yarı-düzlemi (A için):**  
Merkez nokta (c=v_A+\tfrac{1}{2}u\approx(1,0.10)+(-0.050,0.195)=(0.950,,0.295)).  
Kısıt: ((v-c)\cdot n\ge 0), (n\approx(-0.25,,0.968)).

**Tercih hızını kontrol** (v_{\text{pref}}=(1.5,0)):  
[  
s=(1.5-0.950)(-0.25)+(0-0.295),0.968\approx -0.423<0\Rightarrow \text{ihlal}.  
]  
Projeksiyon (sınır üzerine, (n) yönünde):  
[  
t=-s\approx 0.423,\qquad v^{\star}=v_{\text{pref}}+t,n\approx (1.394,,0.409).  
]  
Tek komşuda çözüm bu; çok komşuda (v_{\text{pref}})’i tüm yarı-düzlemlerin kesişimine en yakın noktaya “iteriz”.

---

# 6) Özet eşitlik ve algoritma

- **Kısıt formu (komşu (B) için):**  
    [  
    (v-(v_A+\tfrac{1}{2}u))\cdot n\ge 0,\quad  
    u=\operatorname*{argmin}_{w\in\partial VO^{\tau}_{A|B}}|w-v_{\text{rel}}| - v_{\text{rel}}.  
    ]
    
- **Seçim:**  
    [  
    v_A^{\star}=\operatorname*{argmin}_{v\in\bigcap\text{(yarı-düzlemler)}}|v-v_{\text{pref}}|.  
    ]
    
- **Zaman/kompleksite:** Komşu sayısı (k). Komşu arama (grid/hash) (O(k)), 2-B LP çözümü beklenen (O(k)). Toplam ≈ **lineer**.
    

---

## Pratik notlar (parametreler)

- (\tau) büyürse kaçınma **erken ve yumuşak**, küçülürse **geç ve keskin** olur.
    
- Güvenlik yarıçapını (R) biraz şişirmek (ör. +0.1 m tampon) sayısal güvenlik sağlar.
    
- Komşu sınırı (k\in[8,12]) iyi bir trade-off’tur (jitter/CPU).
    
- Çember (kapama) durumu için (u) vektörü **radyal**: (u = \bigl(\frac{R}{\tau}-\bigl|v_{\text{rel}}+\frac{p_{BA}}{\tau}\bigr|\bigr),\hat{r}) (burada (\hat{r}), (v_{\text{rel}}+\frac{p_{BA}}{\tau}) yönünde birim vektördür); bacak durumunda **doğruya** ortogonal projeksiyon kullanılır.
    

Bu çerçeveyle ORCA, her komşu için **tek bir yarı-düzlem** üretir; **kesişim** konvekstir; **hedef hıza en yakın** nokta pürüzsüz ve kararlıdır.