![[Pasted image 20251026185231.png]]![[Pasted image 20251026185244.png]]
![[Pasted image 20251026185252.png]]Here’s §4.2 in plain sight: how ORCA turns “don’t collide within τ” into one clean half-plane constraint per neighbor—and why the infamous “split the responsibility 50/50” rule pops out naturally.

Start in relative-velocity space. Suppose A and B would collide if they kept their “optimization” velocities (v^{opt}_A, v^{opt}_B) (usually the current velocities). Look at the relative velocity (v^{opt}_A - v^{opt}_B) and the velocity obstacle (VO^\tau_{A|B}). Find the **smallest shove** that pushes this relative velocity to the VO boundary:  
[  
u=\Big(\arg\min_{v\in \partial VO^\tau_{A|B}}|v-(v^{opt}_A-v^{opt}_B)|\Big)-(v^{opt}_A-v^{opt}_B).  
]  
That vector (u) is “the least change to the relative velocity that averts collision within τ.”

Now grab the **outward normal** (n) of the VO boundary at the contact point ((v^{opt}_A-v^{opt}_B)+u). This normal points “away from danger.”

Fairness trick: if both agents take half the responsibility, then A commits to shifting its own velocity by **at least** (\tfrac12 u), assuming B will do the same. Geometrically, that yields a single half-plane of permitted velocities for A:  
[  
\text{ORCA}^\tau_{A|B}={,v \mid (v-(v^{opt}_A+\tfrac12 u))\cdot n \ge 0 ,}.  
]  
The boundary line passes through (v^{opt}_A+\tfrac12 u) and is perpendicular to (u); the allowed side is the one pointed to by the outward normal (n). B gets the symmetric half-plane. If **both** pick inside their respective half-planes, the net relative shift is at least (u), so the new relative velocity lands **on or outside** the VO—i.e., safe for τ.

Two important nuances:

• Not currently on a collision course? The same construction still applies. You still form the half-plane through (v^{opt}_A+\tfrac12 u); it simply “reserves headroom” so that if either agent drifts toward trouble, the other’s half of the responsibility keeps the pair safe.

• Optimality/fairness claim. Among all reciprocal, collision-avoiding choices, the ORCA half-planes maximize the “good stuff near your optimization velocity.” In other words, ORCA gives **each** side as many velocities close to its (v^{opt}) as possible under reciprocity—so neither gets shortchanged.

How this becomes an algorithm (peek ahead one section): for each neighbor (B), build one half-plane (\text{ORCA}^\tau_{A|B}); intersect them all with A’s speed disc to get (\text{ORCA}^\tau_A); then pick the velocity in that region closest to A’s **preferred** direction of travel. This tiny linear program runs in expected (O(n)) time with (n) neighbors. If the intersection ever goes empty in very dense crowds, there’s a “safest possible” fallback that picks the velocity with **minimum maximum** violation distance (a 3-D LP trick).

Finally, about the “optimization velocity” (v^{opt}): it must be **observable** so others can infer your constraint without talking. Using the current velocity is usually the sweet spot; using zero makes feasibility guaranteed but zombie-like; using the hidden preferred velocity can make constraints infeasible in moderate density.

If you want to keep digging, we can do a worked 2-robot numeric example: plug in positions, radii, τ, compute the VO apex and tangents, get (u), draw the half-plane, and watch the LP pick the final velocity.
Tam sezgisel anlatım, Türkçe sürüm:

ORCA’nın §4.2’de yaptığı numara şu: “Çarpışmayalım” hedefini hız uzayında tek bir **yarı-düzlem** kuralına indiriyor; her komşu için bir yarı-düzlem, hepsinin kesişimi de A robotunun güvenli hızları. Bunun tüm büyüsü “göreli hız” ve “sorumluluğu 50/50 paylaşma” fikrinden geliyor.

1. Tehlikeyi hız uzayında ölç: u vektörü  
    A ve B, “optimizasyon hızları” (v^{opt}_A, v^{opt}_B) ile giderse çarpışacak olsun. Göreli hız (v^{opt}_A-v^{opt}_B) hız-engelinin (VO) **içindeyse**, bu göreli hızı VO’nun **sınırına** itecek en küçük düzeltmeyi bul: işte bu **u vektörü**. “Çarpışmayı önlemek için gereken en küçük göreli-hız değişimi” tam olarak budur.
    
2. Adil paylaşım: yarım u + dış normal  
    “Adil” olmak için iki robot da bu düzeltmenin **yarısını** üstlenir. A, hızını en az (\tfrac12 u) kadar u’nun gösterdiği yönde ayarlar; sınırdaki dış normale (n) (tehlikeden dışarı bakan yön) göre “güvenli taraf” seçilir. Böylece A için izinli hızlar tek bir yarı-düzlemle verilir: sınırı, (v^{opt}_A+\tfrac12 u) noktasından geçen ve u’ya **dik** olan doğru; izinli taraf ise (n) yönünü gösteren taraftır. Formül de tam olarak bunu söyler:  
    [  
    \mathrm{ORCA}^\tau_{A|B}={v \mid (v-(v^{opt}_A+\tfrac12 u))\cdot n \ge 0}.  
    ]  
    B için aynı şey simetrik. Bu kural, çarpışma halinde olmasanız bile geçerlidir; ikiniz de yarı sorumluluğu alarak **çarpışmasız kalışınızı** sürdürürsünüz.
    
3. Neden “en iyi” (optimal) ve “adil”?  
    ORCA, karşılıklı çarpışmasızlık şartını bozmayıp, her iki robota da **optimizasyon hızına yakın** mümkün olduğunca çok seçenek bırakıyor. Yani, “güvenliyken en özgür” oluyorsunuz; ayrıca bu özgürlüğün dağılımı A ve B için eşit.
    
4. Çoklu komşular: hepsini kesiştir  
    Gerçekte A’nın bir sürü komşusu var. Her B için bir yarı-düzlem üret, sonra hepsinin **kesişimini** al; buna A’nın ORCA bölgesi deniyor. Hız sınırı (maksimum hız çemberi) ile birlikte küçük bir **doğrusal program** problemi haline geliyor: “Bu bölgedeki, tercihe (hedef yönüne) en yakın hızı seç.” Beklenen süre (O(n)). Bölge boşsa (aşırı sıkışıklık), “en güvenlisi” denen, kısıtları en az ihlal eden hızı seçen min–max bir yöntem kullanılıyor.
    
5. (v^{opt}) nasıl seçilmeli?  
    Başka robotlar **seni gözleyerek** bu kuralı çıkarabilsin diye (v^{opt}) **gözlemlenebilir** olmalı. Üç pratik seçenek tartışılıyor:
    

- (v^{opt}=0): Her zaman mümkün (ORCA bölgesi boş kalmaz) ama “donuk” davranış ve tıkanma üretebilir.
    
- (v^{opt}=v^{pref}) (hedefe en sevdiğin hız): Orta/yoğun sahnelerde LP **sık sık infeasible** olabilir.
    
- **Tatlı nokta:** (v^{opt}=v) (şu anki hız). Hem görülebilir, hem de yoğunlukla birlikte doğal olarak küçülüp büyür; pratikte en dengeli seçimdir (yine de çok yoğunlukta LP bazen infeasible olabilir).
    

Kısacası:

- **u** = “çarpışmayı önlemek için gereken minimum göreli-hız düzeltmesi”.
    
- **(\tfrac12 u)** = “adil paylaşım”.
    
- **n yönü** = “tehlikeden dışarı bakan taraf”.
    
- **Yarı-düzlem** = “tek komşuya karşı güvenli hızlar”.
    
- **Kesişim** = “tüm komşulara karşı güvenli hızlar”.
    
- **Küçük LP** = “hedefe en yakın güvenli hızı seç”.
    

Devamı için istersen beraber küçük sayısal bir örneği adım adım hesaplayalım: iki robotun konum, yarıçap ve (\tau) değerlerini ver; VO sınırını, (u)’yu, yarı-düzlemi ve seçilen yeni hızı birlikte çıkaralım.



![[Pasted image 20251026195450.png]]
![[Pasted image 20251026195523.png]]![[Pasted image 20251026195458.png]]
![[Pasted image 20251026195531.png]]

![[Pasted image 20251026201838.png]]
![[Pasted image 20251026204341.png]]
![[Pasted image 20251026204353.png]]
![[Pasted image 20251026204410.png]]
![[Pasted image 20251026204218.png]]

![[Pasted image 20251026204226.png]]
![[Pasted image 20251026204238.png]]
![[Pasted image 20251026204249.png]]![[Pasted image 20251026204256.png]]
![[Pasted image 20251026205344.png]]
![[Pasted image 20251026205358.png]]
![[Pasted image 20251026205423.png]]