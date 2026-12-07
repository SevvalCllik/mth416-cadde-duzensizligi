# Cadde yapı dokusu düzensizliği: web sitesi

MTH 416 dönem projesinin web sitesi. İki sayfası var:

1. **Proje: üç cadde.** Fevzipaşa, Tütüncü Mehmet Efendi ve Yıldızhan caddelerinin sonucu ve bu sonuca adım adım
   nasıl ulaşıldığı (ön işleme, bina tespiti, cephe seçimi, ölçüm, skor, sağlamlık testi).
2. **Yeni cadde analizi.** Önce ilçe, sonra o ilçenin caddelerinden biri listeden seçilir; site projedeki adımların aynısını uygular ve
   yeni caddenin bileşik düzensizlik skorunu, üç caddeyle aynı (dondurulmuş) ölçekte hesaplar.

## Yeni cadde nasıl analiz ediliyor?

| Adım | Ne yapılıyor | Kural |
|---|---|---|
| Cadde ekseni | OpenStreetMap'te ilçe sınırı içinde bu addaki bütün yol parçaları; en uzun zincir, bölünmüş yolda iki şeridin ortası | Projedeki `tools/osm_cizgi.py` |
| Uzunluk | Caddenin ilk 700 m'si (kuzey-güney yolda kuzey ucundan, doğu-batı yolda batı ucundan) | Kapsam kararı |
| Kareler | Eksenin iki yanındaki 50 m'lik şerit, 512×512 piksel, 0,45 m/piksel, Esri World Imagery | Projedeki `tools/fetch_esri.py` |
| Dikiş | Dört köşesi aynı uydu çekiminden gelmeyen kare dışarıda bırakılır, kalanlarla devam edilir | Proje kuralı |
| Keskinlik | Hedefin (677) %85'inin altındaysa cadde reddedilir; %85–100 arasında uyarıyla hesaplanır | Proje kuralı (`KESKINLIK_TOLERANS`) |
| Analiz | Ön işleme, bina tespiti, cephe seçimi, beş parametre | Projedeki `src/` (değiştirilmeden) |
| Skor | `veri/referans.json` içindeki dondurulmuş ortalama, sapma ve ağırlıklarla z-skoru | Üç caddenin sonucu değişmez |
| Uyarı | 20'den az cephe binası varsa "güvenilirliği düşük" | Kapsam kararı |

Doğrulama: bu hat, projenin üç caddesinde projeyle birebir aynı skorları veriyor
(+0,1349 / −0,0629 / −0,2914; 39 / 29 / 17 bina).

## Klasörler

| Yol | İçerik |
|---|---|
| `app.py` | Giriş noktası (iki sayfa) |
| `sayfalar/` | Proje sayfası ve yeni cadde sayfası |
| `hat.py` | Yeni cadde analiz hattı |
| `ortak.py` | Ortak veri ve grafikler |
| `cekirdek/` | Projenin `1_kod/` klasöründen kopyalanan kod (`config.py`, `src/`, iki araç) |
| `veri/` | Dondurulmuş referans, sonuç tabloları, görseller, ilçeler |
| `veri/osm/` | İlçelerdeki adlı yollar (`osm_indir.py` ile bir kez indirildi; arama sunucuya bağlı kalmasın diye) |

## Kendi bilgisayarında çalıştırma

Site bilgisayarında çalışır ve tarayıcıda açılır. Kurulum bir kez yapılır, yaklaşık 5 dakika sürer.
"Yeni cadde analizi" sayfası uydu görüntüsü indirdiği için internet bağlantısı gerekir.

### 1. Python 3.11'i kur (bilgisayarında yoksa)

- **Windows:** https://www.python.org/downloads/release/python-3119/ adresinden "Windows installer (64-bit)"
  dosyasını indir. Kurulumun ilk ekranında **"Add python.exe to PATH"** kutusunu işaretlemeyi unutma.
- **Mac:** Aynı adresten "macOS 64-bit universal2 installer" dosyasını indirip kur.

Python 3.10, 3.11 ve 3.12 çalışır; 3.11 önerilir.

### 2. Siteyi indir

İki yoldan biri:

- **Git ile:** `git clone https://github.com/SevvalCllik/mth416-cadde-duzensizligi.git`
- **Git olmadan:** Bu sayfada yeşil **Code** düğmesi → **Download ZIP**. ZIP'i bir klasöre çıkar.

### 3. Kur ve çalıştır

Terminali (Mac: Terminal, Windows: PowerShell) aç ve indirdiğin klasöre geç:

```
cd mth416-cadde-duzensizligi
```

(ZIP ile indirdiysen klasörün adı `mth416-cadde-duzensizligi-main` olur.)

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

Site tarayıcıda kendiliğinden açılır (açılmazsa: http://localhost:8501). Kapatmak için terminalde `Ctrl + C`.

**Sonraki açılışlarda** yalnızca şu iki satır yeterli (Windows'ta ilk satır `.venv\Scripts\activate`):

```
source .venv/bin/activate
streamlit run app.py
```

### Sorun çıkarsa

- `python3.11` ya da `py` bulunamadı: Python kurulmamış ya da Windows'ta "Add to PATH" işaretlenmemiş. Kurulumu tekrarla.
- Windows'ta `activate` çalışmazsa PowerShell'de bir kez şunu çalıştır:
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
- Not: Proje klasörü iCloud ya da OneDrive ile eşitlenen bir yerdeyse (ör. Masaüstü) ilk açılış çok yavaş olabilir.
  Klasörü eşitlenmeyen bir yere koymak sorunu çözer.

Görüntü: Esri World Imagery (Esri, Vantor, Earthstar Geographics ve GIS Kullanıcı Topluluğu).
Yol geometrisi: © OpenStreetMap katkıcıları (ODbL).
