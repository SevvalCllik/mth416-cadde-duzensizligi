# Cadde yapı dokusu düzensizliği

**Siteyi aç: https://mth416-cadde.streamlit.app** (kurulum gerekmez, tarayıcıda açılır)

İTÜ MAT/MTH 416 Görsel Veri Analizine Giriş dersi dönem projesi (Güz 2026). Proje ekibi: Şevval Çelik, Nehir Görgülü.

İstanbul'daki üç caddenin uydu görüntüsünden, caddeye bakan ilk sıra binaları bulup her birinde beş biçim özelliği
ölçtük ve her caddeye bir düzensizlik skoru verdik. Yalnızca derste görülen klasik görüntü işleme yöntemleri
kullanıldı (eşik, morfoloji, kontur, Canny, GLCM); makine öğrenmesi yok.

**Sonuç:** Fevzipaşa Cd. (Karagümrük) +0,08, Tütüncü Mehmet Efendi Cd. (Göztepe) −0,04, Yıldızhan Cd. (Çağlayan) −0,20
(birim: standart sapma; 0 = üç caddenin ortalaması). Her caddenin 1000 m'si ölçüldü (Yıldızhan Cd. 562 m, tamamı).
Sıralama bir eğilim gösteriyor ama caddeler arasındaki farklar güven sınırının altında.

## Sitenin sayfaları

1. **Proje: üç cadde.** Üç caddenin sonucu ve bu sonuca adım adım nasıl ulaşıldığı (görüntü alma, ön işleme,
   bina tespiti, cephe seçimi, ölçüm, skor, sağlamlık testi).
2. **Yeni cadde analizi.** Önce ilçe, sonra o ilçenin caddelerinden biri listeden seçilir. Site uydu görüntüsünü
   kendisi indirir, projedeki adımların aynısını uygular ve yeni caddenin skorunu üç caddeyle aynı ölçekte hesaplar.
   Bir analiz 1,5–2,5 dakika sürer.

Not: Site bir süre kimse girmezse uyku moduna geçer. Açılışta "Yes, get this app back up" düğmesine basmak yeterli;
yaklaşık 1 dakikada açılır.

## Kendi bilgisayarında çalıştırma

Siteyi yukarıdaki linkten açmak için kurulum gerekmez. Kendi bilgisayarında çalıştırmak istersen: site bilgisayarında çalışır ve tarayıcıda açılır. Kurulum bir kez yapılır, yaklaşık 5 dakika sürer.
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

## Yeni cadde nasıl analiz ediliyor?

| Adım | Ne yapılıyor | Kural |
|---|---|---|
| Cadde ekseni | OpenStreetMap'te ilçe sınırı içinde bu addaki bütün yol parçaları; en uzun zincir, bölünmüş yolda iki şeridin ortası | Projedeki `core/tools/osm_line.py` |
| Uzunluk | Caddenin ilk 1000 m'si (kuzey-güney yolda kuzey ucundan, doğu-batı yolda batı ucundan) | Kapsam kararı |
| Kareler | Eksenin iki yanındaki 50 m'lik şerit, 512×512 piksel, 0,45 m/piksel, Esri World Imagery | Projedeki `core/tools/fetch_esri.py` |
| Dikiş | Dört köşesi aynı uydu çekiminden gelmeyen kare dışarıda bırakılır, kalanlarla devam edilir | Proje kuralı |
| Keskinlik | Hedefin (697) %85'inin altındaysa cadde reddedilir; %85–100 arasında uyarıyla hesaplanır | Proje kuralı (`KESKINLIK_TOLERANS`) |
| Analiz | Ön işleme, bina tespiti, cephe seçimi, beş parametre | Projedeki `core/src/` |
| Skor | `data/reference.json` içindeki dondurulmuş ortalama, sapma ve ağırlıklarla z-skoru | Üç caddenin sonucu değişmez |
| Uyarı | 20'den az cephe binası varsa "güvenilirliği düşük" | Kapsam kararı |

Doğrulama: bu hat, projenin üç caddesinde projeyle birebir aynı skorları veriyor
(+0,0790 / −0,0405 / −0,2007; 48 / 36 / 18 bina).

## Klasörler

| Yol | İçerik |
|---|---|
| `app.py` | Giriş noktası (iki sayfa) |
| `views/` | Sayfalar: `three_streets.py` (üç cadde), `new_street.py` (yeni cadde analizi) |
| `pipeline.py` | Yeni cadde analiz hattı (eksen, kareler, analiz, skor) |
| `shared.py` | Sayfaların ortak verisi, metinleri ve grafikleri |
| `core/` | Projenin analiz kodu: ön işleme, bina tespiti, cephe seçimi, beş parametre, skor |
| `data/` | Dondurulmuş referans (`reference.json`), sonuç tabloları, ilçe listesi |
| `data/images/` | Sitede gösterilen görseller; `before_after/` ön işlemenin önce/sonra görselleri |
| `data/osm/` | İlçelerdeki adlı yollar (arama sunucuya bağlı kalmasın diye bir kez indirildi) |
| `scripts/` | Bir kez çalıştırılan yardımcı betikler: `download_osm.py`, `make_before_after.py` |

Görüntü: Esri World Imagery (Esri, Vantor, Earthstar Geographics ve GIS Kullanıcı Topluluğu).
Yol geometrisi: © OpenStreetMap katkıcıları (ODbL).
