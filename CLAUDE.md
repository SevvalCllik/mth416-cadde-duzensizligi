# Claude için bağlam: MTH 416 web sitesi

Bu dosya, projeye yeni katılan birinin (ya da onun Claude'unun) kaldığımız yerden devam edebilmesi için yazıldı.
Önce bunu, sonra `README.md`'yi oku.

## Proje

- **Ders:** MAT/MTH 416 Görsel Veri Analizine Giriş (İTÜ), dönem projesi. Son teslim 4 Aralık 2026, 23:30; 5–10 dakikalık sunum var.
- **Konu:** İstanbul'daki üç caddenin Esri uydu görüntüsünden, caddeye bakan ilk sıra binalarda (cephe binaları)
  beş biçim parametresi ölçmek (sıkışıklık, kenar yoğunluğu, yönelim sapması, doku karışıklığı, şekil düzeni),
  z-skoruyla bileşik bir düzensizlik skoru hesaplayıp caddeleri karşılaştırmak.
- **Sonuç:** Fevzipaşa Cd. (Karagümrük) +0,13 ± 0,07, Tütüncü Mehmet Efendi Cd. (Göztepe) −0,06 ± 0,10,
  Yıldızhan Cd. (Çağlayan) −0,29 ± 0,14. Fark çoğunlukla çatı yüzeyi parametrelerinden (kenar, doku) geliyor.
- Ana proje (kod, ham kareler, rapor belgeleri) bu depoda değil; proje sahibinin bilgisayarındaki
  "MTH dönem projesi" klasöründe. Bu depo yalnızca **web sitesi** (`7_web_sitesi/`). Sitenin ihtiyaç duyduğu
  kod `cekirdek/` klasörüne, sonuçlar `veri/` klasörüne kopyalandı.

## Web sitesi: kararlaştırılan kapsam (proje sahibinin kararları, değiştirmeden uy)

1. Amaç: hocaya göstermek. Hem sunumda canlı hem link olarak; ücretsiz bulutta (Streamlit Community Cloud).
2. İki sayfa: **Proje** (üç caddenin sonuçları, grafikler, görüntüler, yöntem) ve **Yeni cadde analizi**.
3. Girdi: kullanıcı **cadde adı yazar ve ilçe seçer**. **Dosya yükleme yok** (konum ve ölçek bilgisi taşımadığı için
   projedeki gibi eksen çizilemiyor; bu yüzden kaldırıldı).
4. **Yalnızca İstanbul.**
5. Yeni cadde, projedeki adımların **aynısıyla** işlenir: eksen OSM'den otomatik, kareler Esri'den, cephe binaları ışınla,
   skor `veri/referans.json` içindeki **dondurulmuş** sabitlerle. Üç caddenin sonuçları değişmez.
6. Uzun caddede **ilk 700 m** (kuzey-güney yolda kuzey ucu, doğu-batı yolda batı ucu).
7. **Dikişli kare** (dört köşesi aynı uydu çekiminden değil): kare atılır, kalanlarla devam edilir, kaç kare atıldığı yazılır.
8. **Bulanıklık:** keskinlik hedefin (677) %85'inin altındaysa reddedilir (projedeki `KESKINLIK_TOLERANS`);
   %85–100 arasında uyarıyla hesaplanır.
9. **Az bina:** 20'den az cephe binasında "güvenilirliği düşük" uyarısı; skor yine gösterilir.
10. Sonuç sayfası: **skor ve sıralama** hep görünür; **parametre tablosu, grafikler, işlenmiş görüntüler**
    tıklanınca açılan bölümlerde.
11. Kod herkese açık GitHub deposunda: `SevvalCllik/mth416-cadde-duzensizligi`.

## Projenin değişmez kuralları

- Yalnızca ders kapsamındaki klasik görüntü işleme (Hafta 2–9): makine öğrenmesi, CNN, hazır segmentasyon modeli yok.
- Elle işaretleme ya da elle seçim yok; her şey önceden yazılmış kurallarla.
- Yalnızca cephe binaları ölçülür (eksenden dik ışınla 30 m içinde ilk çarpılan leke).
- Bitişik bloklar "yapı lekesi" olarak tutulur (500 m² üstü `bitisik`), ayırmaya çalışılmaz.
- Sabitler dondurulmuştur (`veri/referans.json`). Eşik değişirse yeniden kalibrasyon gerekir ve bu açıkça söylenir.
- Sonuçlar abartılmaz: "kanıtladık" değil "ölçtük / gösteriyor"; standart hata hep birlikte verilir.
  Fark kuralı: iki caddenin farkı standart hatalarının toplamından küçükse "fark yok".

## Çalışma tercihleri

- Açıklamalar **Türkçe, sade, kısa, adım adım**. Proje sahibi yazılımcı değil; projeyi sunumda kendisi anlatacak.
- **Kapsam ve davranış** kararlarını (ne gösterilsin, ne olunca ne olsun) soru soru, birlikte tartış;
  kendi başına karar verip uzun öneri metni yazma.
- **Teknik araç seçimlerini** (kütüphane, barındırma vb.) sorma; kendin seç ve tek sade cümleyle söyle.

## Teknik özet

- Streamlit (Python 3.11). Giriş: `app.py`; sayfalar `sayfalar/`; analiz hattı `hat.py`; grafikler `ortak.py` (Altair).
- Cadde araması yerel veride: `veri/osm/<ilçe ilişki no>.json.gz` (39 ilçenin adlı yolları, `osm_indir.py` ile
  2 Aralık 2026'da indirildi). Yerel veri yoksa Overpass'a canlı sorulur. Overpass sunucuları sık sık aşırı yüklü olduğu için
  yerel veri eklendi.
- Uydu kareleri her analizde Esri'den canlı indirilir; analiz 1–1,5 dakika sürer. Sunumda internet gerekir.
- `config` yolları global olduğu için analizler bir kilitle sırayla çalışır (`hat._kilit`).
- **Doğrulama:** `hat.analiz_ve_skor` projenin üç caddesinde projeyle birebir aynı skoru veriyor
  (+0,1349 / −0,0629 / −0,2914; 39 / 29 / 17 bina). `hat.py`'de değişiklik yaparsan bu kontrolü tekrarla
  (ham kareler ana projenin `1_kod/data/` klasöründe).
- Grafik renkleri doğrulanmış kategorik sırada: Karagümrük `#2a78d6`, Göztepe `#eb6834`, Çağlayan `#1baf7a`, yeni cadde `#eda100`.

## Durum (2 Aralık 2026)

- Site yerelde çalışıyor ve test edildi (Moda Cd., Bahçelievler Cumhuriyet Cd., Arnavutköy Fatih Cd.).
- GitHub'a yüklendi. **Streamlit Community Cloud'da yayınlanması bekleniyor**: share.streamlit.io → GitHub ile giriş →
  Create app → depo `SevvalCllik/mth416-cadde-duzensizligi`, branch `main`, dosya `app.py`, Python 3.11 → Deploy.
  Bunu depo sahibi kendi hesabıyla yapmalı.
- Teslim ZIP'ine `7_web_sitesi/.venv` (576 MB) dahil edilmemeli.

## Çalıştırma

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
