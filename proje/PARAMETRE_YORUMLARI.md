# Parametrelerin yorumu

## Tabloları okumadan önce

- Ölçümler yalnızca cephe binaları üzerinde yapıldı. Tablolardaki "n" ölçüme giren bina (yapı lekesi) sayısıdır.
- Her caddeden 1000 m'lik bir bölüm ölçüldü; Yıldızhan Cd. 562 m olduğu için tamamı ölçüldü.
- **Ortanca**, parametrenin kendi biriminde cadde değeridir.
- **z** şöyle hesaplanır: üç caddenin bütün cephe binalarının (102 bina) ortalaması ve standart sapması bir kez
  hesaplanıp dondurulur, her bina değeri bunlara göre standartlaştırılır.
  - Bütün z'ler yöne göre işaretlidir: **büyük z = daha çarpık**.
  - Sıfır, üç caddenin ortalamasıdır.
  - Tablolardaki z değerleri ortalama ± standart hata (SH) olarak verildi.
- **Farkı nasıl okumalı?** İki caddenin z farkı, güven sınırından (farkın standart hatasının iki katı,
  2 × √(SH₁² + SH₂²)) küçükse fark güvenilir değildir; bu durumda "fark yok" denir.
- Grafikler: `4_grafikler/z_skor_parametreler.png` (cadde ortalamaları) ve `4_grafikler/z_skor_dagilim.png` (her nokta bir bina).
- **Ağırlık**, parametrenin bileşik skordaki payıdır. Diğer parametrelerle ortalama korelasyonu yüksek olan, yani aynı
  bilgiyi tekrar eden parametrenin ağırlığı düşer.

---

## 1. Sıkışıklık

**Ne ölçer:** Binanın sınırından en yakın komşu binanın sınırına olan mesafe (metre). Yönü −1: mesafe ne kadar kısaysa
yapılaşma o kadar sıkışık, dolayısıyla o kadar çarpık sayılır. Ağırlık: 0,18.

| Cadde | n | Ortanca (m) | z (ort. ± SH) |
|---|---|---|---|
| Karagümrük | 48 | 3,9 | −0,02 ± 0,16 |
| Göztepe | 36 | 2,7 | +0,13 ± 0,14 |
| Çağlayan | 18 | 4,0 | −0,20 ± 0,26 |

**Yorum:**
- Üç caddede de bina arası mesafenin ortancası 3–4 m; yani üçü de sıkışık.
- Göztepe en sıkışık görünen cadde, Çağlayan en seyrek. Çağlayan'da batı yakası park olduğu için bazı binaların
  komşusu uzakta kalıyor.
- Hiçbir fark güven sınırını aşmıyor (en büyük fark Göztepe–Çağlayan: 0,33, sınır 0,59); bu parametrede caddeler
  arasında güvenilir bir fark yok.

**Dikkat:** Bitişik binalar tek leke olarak bulunduğu için aralarındaki sıfır mesafe ölçülemiyor; ölçülen, lekeler
arasındaki mesafe. Bitişik leke oranı en yüksek olan Göztepe (%67) ve Çağlayan (%61) gerçekte olduğundan daha az
sıkışık görünür.

---

## 2. Kenar yoğunluğu

**Ne ölçer:** Bina lekesinin içindeki Canny kenar piksellerinin leke alanına oranı. Yönü +1: daha çok kenar, daha
parçalı ve karmaşık bir çatı, yani daha çarpık demektir. Ağırlık: 0,11.

| Cadde | n | Ortanca | z (ort. ± SH) |
|---|---|---|---|
| Karagümrük | 48 | 0,167 | +0,39 ± 0,13 |
| Göztepe | 36 | 0,135 | −0,20 ± 0,16 |
| Çağlayan | 18 | 0,119 | −0,63 ± 0,24 |

**Yorum:**
- Caddeleri en net ayıran parametre bu. Karagümrük hem Göztepe'den (fark 0,59, sınır 0,40) hem Çağlayan'dan (fark 1,02,
  sınır 0,55) güvenilir biçimde ayrışıyor.
- Karagümrük'te çatılar küçük ve kırma kiremitli. Mahya çizgileri, baca, çatı arası ve teras parçaları çok kenar
  üretiyor. Ayrıca Karagümrük'ün cephe lekelerinin ortanca alanı (448 m²), Göztepe (604 m²) ve Çağlayan (650 m²)
  lekelerinden daha küçük.
- Göztepe'de düz beton apartman çatıları daha az kenar veriyor.
- Göztepe ile Çağlayan arasında güvenilir bir fark yok (0,43, sınır 0,58).

**Dikkat:** Kenar sayısı görüntü keskinliğine bağlıdır. Caddeler arası keskinlik eşitlendi (Karagümrük σ = 0, Çağlayan
σ = 0,35, Göztepe σ = 0,5), ama bu eşitleme yaklaşıktır. Parametre plan düzeninden çok çatı malzemesini ve çatının
parçalılığını ölçüyor.

---

## 3. Yönelim sapması

**Ne ölçer:** Binanın ana ekseninin, bulunduğu karedeki baskın bina yönünden sapması (0–45°, 90° periyotlu). Yönü +1:
binalar ortak yönden ne kadar saparsa doku o kadar çarpıktır. Ağırlık: 0,29.

| Cadde | n | Ortanca (°) | z (ort. ± SH) |
|---|---|---|---|
| Karagümrük | 39 | 12,5 | +0,09 ± 0,16 |
| Göztepe | 24 | 10,2 | −0,23 ± 0,18 |
| Çağlayan | 9 | 12,6 | +0,21 ± 0,40 |

**Yorum:**
- Göztepe en hizalı cadde: apartmanlar cadde ve parsel düzenine paralel diziliyor. Ama fark küçük.
- Çağlayan'ın değeri yalnızca 9 binaya dayanıyor ve standart hatası çok büyük.
- Bu parametrede caddeler arasında güvenilir bir fark yok.

**Dikkat:** Kesik lekeler (kare kenarına değip kısmen görünenler) yön ve şekil ölçümüne girmiyor. Bu yüzden n diğer
parametrelerden düşük. Kıvrımlı caddede (Göztepe'nin kuzeyi, Yıldızhan'ın güneyi) karenin baskın yönü cadde boyunca
değişebiliyor.

---

## 4. Doku karışıklığı

**Ne ölçer:** Bina lekesinin içinde, yaklaşık 7 m'lik pencerelerde hesaplanan GLCM kontrastının ortalaması. Yönü +1:
yüksek kontrast, karışık ve heterojen bir çatı yüzeyi, yani daha çarpık demektir. Ağırlık: 0,11.

| Cadde | n | Ortanca | z (ort. ± SH) |
|---|---|---|---|
| Karagümrük | 48 | 3,34 | +0,25 ± 0,13 |
| Göztepe | 36 | 2,81 | −0,07 ± 0,19 |
| Çağlayan | 18 | 2,33 | −0,53 ± 0,17 |

**Yorum:**
- Sıralama kenar yoğunluğuyla aynı: Karagümrük > Göztepe > Çağlayan.
- Karagümrük ile Çağlayan arasındaki fark güvenilir (0,77, sınır 0,43). Göztepe iki caddeden de ayrışmıyor.
- Kiremit çatıların kiremit dizisi, gölgeli mahyalar ve küçük çatı ekleri yüzeyi karıştırıyor. Çağlayan'da ölçülen
  cephe binalarının birçoğu büyük, düz ve birleşik lekeler; bunların yüzeyi daha homojen.

**Dikkat:** Doku, görüntünün keskinliğine ve uydunun renk işlemesine en duyarlı parametre. Üç cadde üç ayrı uydudan
geldiği için farkın bir kısmı görüntü kaynağından kaynaklanıyor olabilir.

---

## 5. Şekil düzeni

**Ne ölçer:** Dikdörtgensellik, yani leke alanının onu çevreleyen en küçük dikdörtgenin alanına oranı (1 = tam
dikdörtgen). Yönü −1: dikdörtgensellik düştükçe şekil o kadar çarpık sayılır. Ağırlık: 0,32 (en yüksek; diğer
parametrelerle en az ilişkili olan bu).

| Cadde | n | Ortanca | z (ort. ± SH) |
|---|---|---|---|
| Karagümrük | 39 | 0,53 | −0,14 ± 0,15 |
| Göztepe | 24 | 0,48 | +0,12 ± 0,22 |
| Çağlayan | 9 | 0,50 | +0,28 ± 0,34 |

**Yorum:**
- Diğer parametrelerin tersine, Karagümrük'ü en az çarpık gösteren parametre bu: Karagümrük'teki lekeler en dikdörtgen
  olanlar.
- Göztepe ve Çağlayan'daki düşük değerin ana sebebi bitişik bloklar. Birleşik lekeler L, T ve girintili biçimler
  oluşturuyor.
- Farkların hiçbiri güven sınırını aşmıyor; Çağlayan'ın değeri 9 binaya dayanıyor.

**Dikkat:** Bu parametre tek tek binanın değil, çoğu zaman bitişik bina grubunun şeklini ölçüyor. Bitişik leke oranı
yüksek olan caddeler bu yüzden olduğundan daha çarpık görünebilir.

---

## Bileşik skor

| Cadde | n | Skor (ort. ± SH) | Sıra |
|---|---|---|---|
| Karagümrük | 48 | +0,08 ± 0,07 | 1 (en çarpık) |
| Göztepe | 36 | −0,04 ± 0,08 | 2 |
| Çağlayan | 18 | −0,20 ± 0,14 | 3 (en az çarpık) |

**Yorum:**
- Sıralama bir eğilim gösteriyor, ama farkların hiçbiri güven sınırını aşmıyor:
  - Karagümrük–Çağlayan: fark 0,28, sınır 0,31.
  - Karagümrük–Göztepe: fark 0,12, sınır 0,22.
  - Göztepe–Çağlayan: fark 0,16, sınır 0,33.
- Sıralama yöntemin ayrıntılarına bağlı değil:
  - Herhangi bir cadde dışarıda bırakıldığında sıralama değişmiyor (`5_sonuclar/disarida_birakma.csv`).
  - Beş parametreye eşit ağırlık verildiğinde de aynı sıra çıkıyor (+0,14, −0,06, −0,31).
  - Ortalama yerine ortanca alındığında da aynı sıra çıkıyor (+0,15, +0,09, −0,20).
- Sıralamayı belirleyen, çatı yüzeyini ölçen iki parametre: kenar yoğunluğu ve doku. Bu ikisinin ortalama z değeri
  Karagümrük +0,32, Göztepe −0,13, Çağlayan −0,58.
- Plan geometrisini ölçen üç parametre aynı yönü göstermiyor; ortalama z değerleri sıfıra yakın (Karagümrük −0,02,
  Göztepe 0,00, Çağlayan +0,10):
  - Sıkışıklıkta ve yönelim sapmasında fark yok.
  - Şekil düzeni Karagümrük'ü en az çarpık gösteriyor.
- Kısacası bu üç caddede çarpıklık farkı, plan biçiminden çok çatı dokusunun parçalılığından geliyor. Karagümrük'ün
  küçük, kiremit çatılı ve parçalı yapı dokusu, Göztepe'nin düz çatılı apartman dokusundan ve Yıldızhan Cd.'nin büyük,
  birleşik bloklarından daha karmaşık ölçülüyor.

**Rapora önerilen tek cümle:** Bileşik skora göre Fevzipaşa Cd. en çarpık, Yıldızhan Cd. en az çarpık cephe dokusuna
sahip; ancak farklar güven sınırının altında kaldığı için bu sıralama bir eğilim olarak okunmalı. Eğilim ağırlıkla çatı
yüzeyi parametrelerinden (kenar, doku) geliyor; plan geometrisi parametreleri (sıkışıklık, yönelim, şekil) caddeleri
anlamlı biçimde ayırmıyor.
