# Görüntü işleme: öncesi, sonrası ve işleme olmasaydı

Bu klasördeki 1–4 numaralı görseller ve tablolar `1_kod/tools/isleme_ornekleri.py`, 5–6 numaralı görseller
`1_kod/tools/aciklama_gorselleri.py` ile üretildi. Sayılar her caddenin ölçülen 1000 m'sinden (Yıldızhan Cd. 562 m) geliyor.

## Görseller

| Dosya | Ne gösteriyor |
|---|---|
| `1_on_isleme_caddeler.png` | Üç caddenin ham görüntüsü (üstte) ve renk dengesiyle normalizasyondan sonraki hali (altta). |
| `2_on_isleme_adimlari.png` | Tek bir karede ön işlemenin adımları: ham görüntü, renk dengesi, normalizasyon, keskinlik eşitleme, medyan ile elde edilen ölçüm görüntüsü ve bilateral filtreyle elde edilen maske görüntüsü. |
| `3_bina_tespiti_adimlari.png` | Bina tespiti: renk eşikleri, ham çatı maskesi, morfoloji, kontur ve cephe seçimi. |
| `4_islemesiz_tespit.png` | Aynı kare: ham görüntüye doğrudan eşik uygulandığında (solda) ve tam yöntemle (sağda) bulunan alanlar. |
| `5_bilateral_neden.png` | Filtresiz, Gauss ve bilateral görüntü (üstte) ve her birinden çıkan çatı maskesi (altta). |
| `6_cephe_isinlari.png` | Fevzipaşa Cd.'de cadde ekseninden gönderilen dik ışınlar ve seçilen cephe binaları. |

## Her adım ne işe yarıyor

| Adım | Ne yapıyor | Olmasaydı ne olurdu |
|---|---|---|
| Renk dengesi | Asfalt, beton gibi gri yüzeyleri nötr griye çeker; uydunun renk kaymasını giderir. | Bir uydunun yeşile ya da maviye kayan rengi kiremit ve bitki eşiklerini kaydırır. Aynı çatı bir caddede "kiremit" sayılırken diğerinde sayılmaz. |
| Gri yüzey normalizasyonu | Gri yüzeylerin parlaklığını ve kontrastını üç caddede aynı hedefe çeker. | Caddeler arasındaki parlaklık farkı, yapı farkı gibi ölçülür. |
| Keskinlik eşitleme | Daha keskin uyduyu en bulanık caddenin keskinliğine indirir (Gauss σ). | Keskin uydu daha çok kenar ve doku üretir; bu fark binaların çarpıklığı sanılır. |
| Medyan 3×3 | Sıkıştırmadan kalan tek piksellik gürültüyü siler. | Gürültü sahte kenar ve sahte doku üretir. |
| Bilateral filtre (yalnız maske için) | Kenarları korurken çatı yüzeyini düzleştirir. | Çatının içi gölgeden ve kiremit dizisinden parçalanır, bina birden fazla parçaya bölünür. |
| Morfoloji (açma, kapama, 200 px altını atma) | Tuz-biber gürültüyü siler, çatıdaki delikleri kapatır. | Binlerce küçük sahte parça "bina" sayılır. |
| Cephe seçimi | Yalnızca caddeye bakan ilk sıra binayı alır. | Karedeki bütün binalar ölçülür, yani cadde değil bütün bölge ölçülmüş olur. |

## Sayılarla: işleme olmasaydı

Tablolar: `karsilastirma.csv` (cadde düzeyi) ve `karsilastirma_kare.csv` (kare düzeyi).
Kenar ve doku değerleri aynı cephe binalarında, yalnızca ölçüm görüntüsü değiştirilerek hesaplandı; kare
ortancalarının ortancası olarak verildi.

**1. Gri yüzey parlaklığı** (L kanalı, ham karedeki aynı gri pikseller üzerinde)

| | Karagümrük | Göztepe | Çağlayan | En büyük fark |
|---|---|---|---|---|
| Ham | 136,3 | 148,0 | 147,3 | 11,7 |
| İşlenmiş | 137,4 | 139,0 | 138,6 | 1,6 |

Parlaklık farkı yaklaşık 7 kat azaldı. Kontrast farkı (sapma) ise 6,0'dan 3,5'e indi; yani kısmen eşitlendi.

**2. Bina tespiti** (caddenin bütün karelerinde bulunan parça sayısı)

| | Karagümrük | Göztepe | Çağlayan |
|---|---|---|---|
| Ön işleme ve morfoloji yok | 2651 | 6663 | 3412 |
| Ön işleme var, morfoloji yok | 1893 | 5184 | 2578 |
| Tam yöntem (yapı lekesi) | 385 | 350 | 235 |
| Bunlardan cephe binası | 48 | 36 | 18 |

İşlemesiz eşikte parçaların büyük çoğunluğu birkaç piksellik gürültü ve çatı parçasıdır. En çok sahte parça Göztepe'de
çıkıyor, çünkü yüksek apartmanların gölgeleri ve keskin uydu görüntüsü burada en fazla.

**3. Parametreler** (cephe binalarının ortancası)

| Kenar yoğunluğu | Karagümrük | Göztepe | Çağlayan |
|---|---|---|---|
| Tam yöntem | 0,165 | 0,130 | 0,097 |
| Keskinlik eşitlemesi yok | 0,165 | 0,139 | 0,097 |
| Ön işleme yok | 0,221 | 0,182 | 0,164 |

| Doku karışıklığı | Karagümrük | Göztepe | Çağlayan |
|---|---|---|---|
| Tam yöntem | 3,32 | 2,75 | 1,96 |
| Keskinlik eşitlemesi yok | 3,32 | **3,30** | 1,99 |
| Ön işleme yok | 5,64 | **6,88** | 3,64 |

**Yorum:**
- Ön işleme olmasaydı bütün kenar değerleri %30–70 şişerdi.
- Daha önemlisi doku sıralaması değişirdi: ön işleme hiç yapılmasaydı Göztepe en karışık dokulu cadde görünürdü
  (6,88 > 5,64). Bunun sebebi binalar değil, Göztepe'nin uydusunun (WV03, 0,31 m) daha keskin olması.
- Bu farkın büyük kısmını keskinlik eşitleme gideriyor: yalnızca bu adım atlandığında Göztepe ile Karagümrük
  arasındaki doku farkı 0,57'den 0,02'ye iniyor, yani iki cadde neredeyse eşit görünüyor. Karagümrük zaten en bulanık
  cadde olduğu için onun değerleri değişmiyor (σ = 0).
- Kenar yoğunluğu, Canny'nin çift eşiği sayesinde keskinliğe daha az duyarlı.

## Tek cümleyle

Ön işleme olmasaydı üç cadde arasındaki farkın bir kısmı binalardan değil, uydu, tarih ve keskinlik farkından
gelirdi. Morfoloji olmasaydı binlerce gürültü parçası bina sayılırdı. Cephe seçimi olmasaydı cadde yerine bütün bölge
ölçülürdü.
