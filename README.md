# Cadde yapı dokusu çarpıklığı

**Site: https://mth416-cadde.streamlit.app** (kurulum gerekmez, tarayıcıda açılır)

Bu depo, İTÜ MAT/MTH 416 Görsel Veri Analizine Giriş dersi için hazırladığımız dönem projesinin tamamını içerir
(Güz 2026). Proje ekibi: Şevval Çelik, Nehir Görgülü.

- **Ana klasör:** projenin web sitesi.
- **`proje/` klasörü:** projenin kendisi: analiz kodu, ham uydu kareleri, işlenmiş görüntüler, grafikler, sonuç
  tabloları, parametre yorumları ve anlatım/sunum rehberi. Projeyi baştan çalıştırma adımları `proje/README.md`
  dosyasında.

## Proje

Bu projede İstanbul'daki üç caddenin uydu görüntülerini inceledik. Her caddede caddeye bakan ilk sıra binaları
tespit ettik, her binanın beş biçim özelliğini ölçtük ve bu ölçümlerden her cadde için bir çarpıklık skoru hesapladık.
Çalışmada yalnızca derste gördüğümüz klasik görüntü işleme yöntemlerini kullandık (eşikleme, morfoloji, kontur,
Canny, GLCM). Makine öğrenmesi ya da elle seçim kullanmadık.

## Sonuç

| Cadde | Semt (ilçe) | Ölçülen uzunluk | Bina sayısı | Çarpıklık skoru |
|---|---|---|---|---|
| Fevzipaşa Cd. | Karagümrük (Fatih) | 1000 m | 48 | +0,08 ± 0,07 |
| Tütüncü Mehmet Efendi Cd. | Göztepe (Kadıköy) | 1000 m | 36 | −0,04 ± 0,08 |
| Yıldızhan Cd. | Çağlayan (Kağıthane) | 562 m (caddenin tamamı) | 18 | −0,20 ± 0,14 |

Skorun birimi standart sapmadır ve 0 değeri üç caddenin ortalamasını gösterir. Artı skor caddenin ortalamadan daha
çarpık, eksi skor ise daha az çarpık olduğu anlamına gelir. ± ile verilen değer standart hatadır.

Skorlara göre en çarpık cadde Fevzipaşa Caddesi, en az çarpık cadde Yıldızhan Caddesi oldu; Tütüncü Mehmet Efendi
Caddesi ikisinin arasında yer aldı.

## Sitenin sayfaları

1. **Proje: üç cadde.** Bu sayfada üç caddenin sonucunu ve bu sonuca hangi adımlarla ulaştığımızı gösteriyoruz:
   veri toplama, görüntü ön işleme, bina tespiti, cephe binası seçimi, parametre ölçümü, skor hesaplama ve skor
   karşılaştırması.
2. **Yeni cadde analizi.** Bu sayfada önce bir ilçe, ardından o ilçedeki caddelerden biri listeden seçiliyor. Site
   caddenin uydu görüntüsünü kendisi indiriyor, projede uyguladığımız adımların aynısını uyguluyor ve yeni caddenin
   skorunu üç caddeyle aynı ölçekte hesaplıyor. Bir analiz yaklaşık 1,5–2,5 dakika sürüyor.

Not: Site bir süre kullanılmadığında uyku moduna geçiyor. Bu durumda açılış ekranındaki "Yes, get this app back up"
düğmesine basmak yeterli; site yaklaşık 1 dakika içinde açılıyor.

## Kendi bilgisayarında çalıştırma

Siteyi yukarıdaki bağlantıdan açmak için herhangi bir kurulum gerekmiyor. Siteyi kendi bilgisayarında çalıştırmak
istersen aşağıdaki adımları izleyebilirsin. Kurulum yalnızca bir kez yapılıyor ve yaklaşık 5 dakika sürüyor.
"Yeni cadde analizi" sayfası uydu görüntüsü indirdiği için internet bağlantısı gerekiyor.

### 1. Python 3.11'i kur (bilgisayarında yoksa)

- **Windows:** https://www.python.org/downloads/release/python-3119/ adresinden "Windows installer (64-bit)"
  dosyasını indir. Kurulumun ilk ekranında **"Add python.exe to PATH"** kutusunu işaretlemeyi unutma.
- **Mac:** Aynı adresten "macOS 64-bit universal2 installer" dosyasını indir ve kur.

Site Python 3.10, 3.11 ve 3.12 ile çalışıyor; biz 3.11'i öneriyoruz.

### 2. Siteyi indir

Aşağıdaki iki yoldan birini kullanabilirsin:

- **Git ile:** `git clone https://github.com/SevvalCllik/mth416-cadde-duzensizligi.git`
- **Git olmadan:** Bu sayfadaki yeşil **Code** düğmesine bas ve **Download ZIP**'i seç. İnen ZIP dosyasını bir
  klasöre çıkar.

### 3. Kur ve çalıştır

Terminali aç (Mac'te Terminal, Windows'ta PowerShell) ve indirdiğin klasöre geç:

```
cd mth416-cadde-duzensizligi
```

ZIP ile indirdiysen klasörün adı `mth416-cadde-duzensizligi-main` olur.

**Mac:**

```
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

**Windows:**

```
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Site tarayıcıda kendiliğinden açılır. Açılmazsa tarayıcıda http://localhost:8501 adresine gidebilirsin. Siteyi
kapatmak için terminalde `Ctrl + C` tuşlarına bas.

**Sonraki açılışlarda** şu iki satırı çalıştırman yeterli (Windows'ta ilk satır `.venv\Scripts\activate` olmalı):

```
source .venv/bin/activate
streamlit run app.py
```

### Sorun çıkarsa

- `python3.11` ya da `py` komutu bulunamazsa Python kurulmamış ya da Windows'ta "Add to PATH" kutusu
  işaretlenmemiş demektir. Bu durumda kurulumu tekrarla.
- Windows'ta `activate` komutu çalışmazsa PowerShell'de şu komutu bir kez çalıştır:
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
- Proje klasörü iCloud ya da OneDrive ile eşitlenen bir yerdeyse (örneğin Masaüstü), ilk açılış çok yavaş olabilir.
  Klasörü eşitlenmeyen bir yere taşımak bu sorunu çözer.

## Yeni cadde nasıl analiz ediliyor?

Yeni bir cadde, projenin üç caddesine uyguladığımız kurallarla analiz ediliyor:

| Adım | Ne yapılıyor? | Dayanak |
|---|---|---|
| Cadde ekseni | OpenStreetMap'te ilçe sınırı içinde bu adı taşıyan bütün yol parçaları bulunur. En uzun zincir caddenin ekseni olarak alınır; bölünmüş yollarda iki şeridin ortası kullanılır. | `core/tools/osm_line.py` |
| Uzunluk | Caddenin ilk 1000 m'si ölçülür. Kuzey-güney yönündeki yollarda kuzey ucundan, doğu-batı yönündeki yollarda batı ucundan başlanır. | Kapsam kararı |
| Kareler | Eksenin iki yanındaki 50 m'lik şerit, Esri World Imagery'den 512 × 512 piksellik kareler halinde indirilir (0,45 m/piksel). | `core/tools/fetch_esri.py` |
| Dikiş | Dört köşesi aynı uydu çekiminden gelmeyen kareler analize alınmaz ve analiz kalan karelerle sürdürülür. | Proje kuralı |
| Keskinlik | Görüntünün keskinliği hedef değerin (697) %85'inden düşükse cadde analiz edilmez. Keskinlik %85 ile %100 arasındaysa skor bir uyarıyla birlikte verilir. | Proje kuralı (`KESKINLIK_TOLERANS`) |
| Analiz | Görüntüye ön işleme uygulanır, binalar tespit edilir, cephe binaları seçilir ve beş parametre ölçülür. | `core/src/` |
| Skor | Z-skorları, `data/reference.json` dosyasında sabitlenen ortalama, standart sapma ve ağırlıklarla hesaplanır. Bu sayede yeni cadde, üç caddenin sonuçlarını değiştirmez. | Proje kuralı |
| Uyarı | 20'den az cephe binası ölçülebildiyse sonucun güvenilirliğinin düşük olduğu belirtilir. | Kapsam kararı |

Bu analiz hattını projenin üç caddesinde de çalıştırdık. Hat, projedeki skorların birebir aynısını verdi
(+0,0790 / −0,0405 / −0,2007; sırasıyla 48 / 36 / 18 bina).

## Klasörler

| Yol | İçerik |
|---|---|
| `proje/` | Projenin tamamı: kod (`1_kod/`), cadde görüntüleri, işlenmiş görüntüler, grafikler, sonuçlar, görüntü işleme örnekleri ve belgeler |
| `app.py` | Sitenin giriş noktası (iki sayfa) |
| `views/` | Sayfalar: `three_streets.py` (üç cadde) ve `new_street.py` (yeni cadde analizi) |
| `pipeline.py` | Yeni cadde analiz hattı (eksen, kareler, analiz, skor) |
| `shared.py` | Sayfaların ortak verisi, metinleri ve grafikleri |
| `core/` | Projenin analiz kodu: ön işleme, bina tespiti, cephe seçimi, beş parametre, skor |
| `data/` | Sabitlenmiş referans değerleri (`reference.json`), sonuç tabloları ve ilçe listesi |
| `data/images/` | Sitede gösterilen görseller; `before_after/` klasöründe ön işlemenin önce/sonra görselleri bulunur |
| `data/osm/` | İlçelerdeki adlı yollar (cadde araması sunucuya bağlı kalmasın diye bir kez indirildi) |
| `scripts/` | Yalnızca bir kez çalıştırılan yardımcı betikler: `download_osm.py`, `make_before_after.py` |

Görüntü: Esri World Imagery (Esri, Vantor, Earthstar Geographics ve GIS Kullanıcı Topluluğu).
Yol geometrisi: © OpenStreetMap katkıcıları (ODbL).
