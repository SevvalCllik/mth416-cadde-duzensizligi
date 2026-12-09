# MAT 416 — Uydu görüntüsünden yapı dokusu çarpıklığı

Üç sokağın Esri uydu görüntüsünden beş parametre ölçülür, bileşik bir
çarpıklık skoruna çevrilir ve sokaklar karşılaştırılır. Klasik görüntü
işleme çizgisinde kalınır (Hafta 2–9); makine öğrenmesi ve CNN kullanılmaz.

## Kurulum

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Çalıştırma

```bash
python tools/osm_cizgi.py           # sokak eksenleri OSM'den (streets.json 'cizgi'), elle işaret yok
python tools/sokak_sec.py --osm data/osm/caglayan_yollar.json --poligon data/osm/caglayan_sinir.json --kutu 41.066 28.968 41.088 28.993  # Çağlayan cadde seçimi (--tur cadde)
python tools/fetch_esri.py --plan   # ağa bağlanmadan: her sokak için kaç kare
python tools/fetch_esri.py --yeniden  # eski kareleri silip yeniden indir + manifest
python -m src.main --yeniden        # kalibrasyon → analiz → skor → şablon
python -m pytest -q tests           # sağlamlık testleri (sentetik veriyle)
python tools/grafikler.py           # z-skoru grafikleri
python tools/isleme_ornekleri.py    # ön işleme / bina tespiti örnekleri ve karşılaştırma tabloları
python tools/aciklama_gorselleri.py # bilateral filtre ve cephe ışınları görselleri
python tools/mozaikler.py           # cadde mozaikleri (kalın eksen, kare numarası yok)
```

**Yeniden indirme (2026-12-08 yapıldı, 1000 m):** kar-01 10 kare (LG04, 20.05.2025,
kaynak 0,34 m), goz-01 10 kare (WV03, 21.05.2025, 0,31 m), cag-01 8 kare (LG03,
21.05.2025, 0,34 m); bütün kareler tek çekim. Uzunluk `data/streets.json`
içindeki `uzunluk_m` ile verilir (1000 / 1000 / 562 m).

**Üç yol da cadde.** Zengin Sk. OpenStreetMap'te bulunamadığı için Çağlayan'dan
yerine bir cadde, `tools/sokak_sec.py --tur cadde` ile, sonuca bakmadan
sabitlenen kuralla seçildi: adı "Caddesi" olan, en az 300 m ve %80'i Çağlayan
Mahallesi sınırında, bütün kareleri tek uydu çekiminden (dikiş yok), bunlar
arasında en çok cephe binası olan. 5 cadde değerlendirildi; Vatan Cd. (20
bina) karelerinin yarısı dikişte kaldığı için elendi. Seçilen: **Yıldızhan Cd.**
(562 m, 8/8 kare temiz, seçim sırasında 17 cephe binası; 1000 m'lik son çalıştırmada 18). Seçim kaydı
`output/model/sokak_secimi.json`, girdiler `data/osm/`. (Aynı kural `--tur sokak`
ile de çalıştırıldı: Fırın Sk., 29 bina; kayıt `data/osm/sokak_secimi_sokak_turu.json`.)

Tek tek görsel analizi (her görsel ayrı işlenir, biri bozuksa diğerleri etkilenmez):

```bash
python -m src.analiz --gorsel kare1.png kare2.png --piksel-m 0.45
```

Adım adım:

| Komut | Ne yapar |
|---|---|
| `python -m src.preprocess --kalibre` | Referans v1: gri yüzey hedefi, keskinlik hedefi, sokak sigmaları → `output/model/referans.json` |
| `python -m src.analiz` | Her kare × her parametre; ara görüntüler + CSV'ler |
| `python -m src.score --kalibre` | Skor sabitlerini (z ortalama/sapma, ağırlık) dondurur |
| `python -m src.score` | Skor, kutu grafiği, sokak dışarıda bırakma testi |
| `python -m src.validate --sablon` | Kör etiketleme şablonu `data/etiketler.csv` |
| `python -m src.validate` | Tespit doğruluğu ve AUC |

## Klasör yapısı

```
config.py              bütün eşikler ve yollar (tek yer)
data/streets.json      sokak eksenleri (tools/osm_cizgi.py yazar)
data/manifest.csv      kare listesi + çekirdek bölge + uydu/tarih (fetch_esri yazar)
data/raw/<sokak>/      kareler (PNG)
src/veri.py            görüntü okuma, manifest
src/preprocess.py      kalite kapısı + 4 adımlı ön işleme + kalibrasyon
src/detect.py          eşik + morfoloji + kontur ile yapı lekeleri
src/sokak.py           sokak ekseni + cephe (ilk sıra) binalarının seçimi
src/metrics.py         beş parametre (aynı arayüz)
src/analiz.py          çalıştırıcı: hata yakalama, CSV
src/score.py           dondurulmuş z-skoru, korelasyon ağırlıkları, dışarıda bırakma
src/validate.py        etiketleme şablonu, doğruluk ve AUC
src/main.py            hepsini sırayla çalıştırır
tools/osm_cizgi.py     OSM'den sokak ekseni kesimi (otomatik kural)
tools/sokak_sec.py     mahallede ölçüme uygun sokağı kuralla seçer
tools/fetch_esri.py    Esri indirme (sokak şeridini kaplayan ızgara + çekirdek pay)
tools/grafikler.py     z-skoru grafikleri
tools/isleme_ornekleri.py  ön işleme ve bina tespiti örnek görselleri, karşılaştırma tabloları
tools/aciklama_gorselleri.py  bilateral filtre ve cephe ışınları görselleri
tools/mozaikler.py     cadde mozaikleri (ham, eksenli, bina tespitli)
tools/sentetik.py      test için yapay kareler
tests/                 sağlamlık testleri
output/                ara/, sonuc/, model/, figures/
```

## Yöntem ve ders eşleştirmesi

| Adım | Ne yapılıyor | Hafta |
|---|---|---|
| Renk dengesi | Gri yüzeyler (S < 40) nötr griye; üç kanal ortak ortalamaya | 2 |
| Gri yüzey normalizasyonu | Gri yüzeylerin L ortalaması/sapması sabit hedefe; tek doğrusal dönüşüm | 5 |
| Keskinlik eşitleme | Sokak başına Gauss σ (0,05 adım), ortanca Laplacian varyansı hedefe inene kadar | 4 |
| Medyan 3×3 | Sıkıştırma artıkları | 4 |
| Bitki / gölge maskesi | ExG (2G−R−B), HSV V eşiği | 2 |
| Çatı maskesi | Kiremit tonu eşiği (H ≤ 18 ya da ≥ 170, S > 70) + gri çatı (Otsu) | 2, 5 |
| Morfoloji | Açma-kapama, delik doldurma, < 200 px eleme | 4 |
| Yapı lekesi | Kontur bulma | 6 |
| Sokak ekseni | Konumlu karede OSM çizgisi; eski karelerde şablon eşleştirme | 3 |
| Cephe binası | Eksenden dik ışın, 30 m içinde ilk çarpılan leke | 6 |
| Sıkışıklık | En yakın komşu lekenin sınırına mesafe (m) | 6 |
| Kenar yoğunluğu | Leke içi Canny pikseli / leke pikseli | 6 |
| Yönelim düzeni | Ana eksenin karedeki baskın açıdan sapması (90° periyot) | 6 |
| Doku karışıklığı | ~7 m pencerelerde GLCM kontrastı, leke içinde ortalama | 7 |
| Şekil düzeni | Dikdörtgensellik: alan / en küçük dikdörtgen | 6 |
| Doğrulama | Kör etiketleme, AUC | 8–9 |

İki görüntü ilkesi: maske görüntüsü (1–2. adım + bilateral) yalnızca sınır
bulmak için; ölçüm görüntüsü (1–4. adım, gri) kenar ve doku ölçümü için.
Yapılmayanlar: keskinleştirme, CLAHE, yüzdelik germe, kareye göre değişen ayar,
ara çıktıları JPEG kaydetmek.

**Düzey:** leke → kare → sokak. Kare ve sokak değeri, o birime sayılan
lekelerin ortancasıdır.

**Yalnızca sokak binaları (cephe):** Ölçüm karedeki bütün binalara değil,
sokağa bakan ilk sıraya yapılır. Eksenden iki yana dik ışınlar gönderilir;
her ışının 30 m içinde ilk çarptığı leke cephe binasıdır. Işın hiçbir karenin
görmediği boşluktan geçerse iptal edilir. Eksen elle çizilmez:
- Yeniden indirilen karelerde: `tools/osm_cizgi.py` OSM'den otomatik kesim
  çıkarır (aynı addaki yol parçalarının en uzun zinciri, bölünmüş yolda iki
  şeridin ortası, başvuru noktası ortada `uzunluk_m` kadar; varsayılan 700 m,
  projede 1000 m). Manifest her karenin Mercator
  kutusunu tuttuğu için eksen doğrudan piksele çevrilir.
- Konumsuz karelerde (yalnızca `--gorsel` ya da manifest'siz kullanım): komşu
  kareler şablon eşleştirmeyle hizalanır, eksen gri yol yüzeyine oturtulur.

**Çatı türleri:** Kiremit ve gri çatılar birlikte alınır. Yalnızca kiremit
alındığında sokağa bakan gri bina görünmüyor, ışın içinden geçip arkadaki
binayı cephe sayıyordu. Bedeli: sokağa bakan boş arsa, otopark ya da meydan da
leke olabilir; etiketlemede `bina_degil` ile ölçülür ve raporda yazılır.

**Kare ayıklama (sayısal kural):** Karede `MIN_BINA_KARE` (5) lekeden azı
sayılırsa kare `yetersiz_bina` olur ve lekeleri sokak değerine ve skora girmez.
Kural skora değil leke sayısına bakar ve bütün karelere aynı uygulanır;
hiçbir kare elle çıkarılmaz.

**Gölge:** Gölge oranı %25'i aşan kare dışarıda bırakılmaz, `kalite.csv`'de
uyarı olarak işaretlenir (Çalışma Raporu 1). 0,45 m'de apartman gölgesi ve
koyu ağaç tacı bu oranı doğal olarak aşıyor (1000 m'lik çalıştırmada 28 karenin 14'ü).

**Çekirdek bölge kuralı:** Izgara Web Mercator eksenlerine hizalıdır; her görüntü çekirdek
hücreye 32 px pay eklenerek indirilir. Leke, ağırlık merkezi çekirdekteyse o
kareye sayılır; böylece her leke bir kez sayılır. Manifest'te çekirdek yoksa
kenara 10 px'den yakın lekeler sayılmaz.

**Dondurulmuş referans:** Ön işleme hedefleri ve skor sabitleri bir kez
hesaplanıp `referans.json`'a yazılır. Yeni sokak eklenince eski sonuçlar
değişmez (testte doğrulanıyor).

## Hata yönetimi

`output/sonuc/kareler.csv` her kare × parametre için bir satır içerir:

| durum | anlamı |
|---|---|
| `tamam` | değer hesaplandı |
| `yetersiz_bina` | karede 5'ten az leke: sokak değerine ve skora girmez |
| `dışarıda` | kalite kapısı: gri yüzey az, kaynak > 0,5 m, mozaik dikişi, eşitlenemeyecek kadar bulanık |
| `hata` | okuma / ön işleme / parametre hatası; ayrıntı `hatalar.csv` ve `hatalar.log` |

## Sınırlılıklar (rapora)

- Gri çatı rengi asfalt, kaldırım ve boş arsaya yakın; Otsu eşiği bunların
  bir kısmını bina sanar, gri çatı kiremit komşusuyla birleşip büyük leke
  oluşturabilir.
- Eksen OSM'den gelir; OSM ile Esri görüntüsü arasında birkaç metre kayma
  olabilir (30 m menzil bunu tolere eder).
- Üç sokak üç ayrı uydu çekiminden (LG04, WV03, LG03); keskinlik eşitleme
  bu farkı yaklaşık giderir.
- Eşik + morfoloji bitişik binaları ayıramaz; ölçüm birimi "yapı lekesi"dir
  (500 m² üstü `bitisik` olarak işaretli). Şekil düzeni bitişik gruplarda
  bloğun şeklini ölçer; plansız sokaklar olduğundan az çarpık görünebilir.
- Üç sokak üç farklı uydudan; keskinlik eşitleme yaklaşık (kare geneli
  Laplacian, gerçek ayrıntı da ölçüye giriyor).
- Göztepe'de eğik çekim: çatı tabandan kayar.
- Referansta planlı uç yok (sokak sınıfları `streets.json`'da doldurulmalı).
- İleri çalışma: 10–15 cm İBB hava fotoğrafı.

## Durum ve yapılacaklar

- 1000 m ile yeniden çalıştırma (2026-12-08): 28 karede 140/140 hücre `tamam`,
  hata yok, bütün kareler kalite kapısından geçti. Ölçüme giren cephe binası:
  kar-01 48, goz-01 36, cag-01 18. Skor sırası (en çarpık önce): kar-01 +0,079
  > goz-01 −0,040 > cag-01 −0,201; farklar güven sınırının (2 × √(SH₁² + SH₂²))
  altında. Bir cadde dışarıda bırakılınca sıra değişmiyor. Temiz bir kopyada
  baştan çalıştırma aynı sonucu veriyor (2026-12-09), 8 testin 8'i geçiyor.
- Yıldızhan Cd.'nin batı yakası park/yeşil yamaç; cephe binaları yalnızca doğu
  yakasından geliyor, değer 18 binaya dayanıyor. Uzunluklar 1000 / 1000 / 562 m.
- Eşikler kaba; `AYAR` notlu eşikler (özellikle `BITKI_EXG`) kontrol
  görüntülerine bakılarak ayarlanmalı.
- Etiketleme yapılmadı: `data/etiketler.csv` boş şablon.
- `data/streets.json`: sokak sınıfları boş.
- Atıf: Görüntü: Esri World Imagery — Esri, Vantor, Earthstar Geographics ve
  GIS Kullanıcı Topluluğu.
