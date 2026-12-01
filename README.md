# Cadde yapı dokusu düzensizliği: web sitesi

MTH 416 dönem projesinin web sitesi. İki sayfası var:

1. **Proje: üç cadde.** Fevzipaşa, Tütüncü Mehmet Efendi ve Yıldızhan caddelerinin sonuçları, grafikler, görüntüler, yöntem.
2. **Yeni cadde analizi.** İstanbul'dan bir cadde adı ve ilçe girilir; site projedeki adımların aynısını uygular ve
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

## Çalıştırma

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Görüntü: Esri World Imagery (Esri, Vantor, Earthstar Geographics ve GIS Kullanıcı Topluluğu).
Yol geometrisi: © OpenStreetMap katkıcıları (ODbL).
