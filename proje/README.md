# MTH 416 Dönem Projesi: Uydu görüntüsünden cadde yapı dokusu çarpıklığı

İstanbul'daki üç caddenin Esri uydu görüntüsünden, caddeye bakan ilk sıra binalar (cephe binaları) üzerinde beş
biçim parametresi ölçtük. Bu ölçüleri z-skoruna çevirip bileşik bir çarpıklık skorunda birleştirdik ve caddeleri
karşılaştırdık. Yöntem klasik görüntü işlemedir (Hafta 2–9): eşik, morfoloji, kontur, Canny ve GLCM kullanıldı;
makine öğrenmesi ya da CNN kullanılmadı.

Projenin web sitesi: https://mth416-cadde.streamlit.app (sitenin kodu bu deponun ana klasöründe).

## Caddeler

| No | Cadde | Uydu, tarih | Kaynak çözünürlük | Uzunluk | Kare | Cephe binası |
|---|---|---|---|---|---|---|
| 1 | Fevzipaşa Cd., Karagümrük | LG04, 20.05.2025 | 0,34 m | 1000 m | 10 | 48 |
| 2 | Tütüncü Mehmet Efendi Cd., Göztepe | WV03, 21.05.2025 | 0,31 m | 1000 m | 10 | 36 |
| 3 | Yıldızhan Cd., Çağlayan | LG03, 21.05.2025 | 0,34 m | 562 m (tamamı) | 8 | 18 |

- Her caddeden 1000 m'lik bir bölüm ölçüldü: OSM zincirinde önceden belirlenen merkez noktası ortada kalacak şekilde
  kesildi (`1_kod/data/streets.json`, `uzunluk_m`). Yıldızhan Cd. 562 m olduğu için tamamı ölçüldü.
- Kareler 512×512 pikseldir, 0,45 m/piksel ölçeğinde ve tam renklidir.
- Her karenin dört köşesi aynı uydu çekiminden gelir; birden fazla çekimin birleştiği kare yoktur (28 karenin 28'i temiz).
- Çağlayan'da başta seçilen Zengin Sk. OpenStreetMap'te bulunamadı. Yerine aynı mahalleden bir cadde, sonuçlara
  bakmadan sabitlenen bir kuralla seçildi:
  1. Adı "Caddesi" ile biten yol.
  2. En az %80'i Çağlayan Mahallesi sınırları içinde.
  3. Kareleri iki çekimin birleştiği hatta (dikişte) kalmayan.
  4. Bu koşulları sağlayanlar arasında en çok cephe binası olan.

  Bu kural 5 caddeye uygulandı. Seçim kaydı `5_sonuclar/cadde_secimi_caglayan.json` dosyasında.

## Klasör rehberi

| Klasör | İçerik |
|---|---|
| `1_kod/` | Çalıştırılabilir kod. Ham kareler ve ayarlar dahil. Teknik ayrıntılar `1_kod/README_teknik.md` dosyasında. |
| `2_cadde_goruntuleri/` | Her cadde için ham uydu kareleri (`kareler/`), birleştirilmiş cadde mozaiği (`*_mozaik.png`) ve cadde ekseni çizilmiş mozaik (`*_mozaik_eksenli.png`). Eksenli mozaikte sarı çizgi cadde eksenidir; camgöbeği çizgiler cephe binası aramasının ±30 m sınırını gösterir. |
| `3_islenmis_goruntuler/` | `olcum_goruntusu/`: ön işlenmiş gri görüntü (renk dengesi, normalizasyon, keskinlik eşitleme, medyan). `bina_tespiti/`: bulunan yapı lekeleri. Bunlara ek olarak her cadde için bina tespiti mozaiği. |
| `4_grafikler/` | Parametrelere göre z-skoru, bina düzeyinde z dağılımı ve bileşik skor kutu grafiği. |
| `5_sonuclar/` | CSV tabloları ve dondurulmuş referans sabitleri (`referans.json`). |
| `6_goruntu_isleme_ornekleri/` | Görüntü işleme adımlarının öncesi/sonrası görselleri ve "işleme olmasaydı" karşılaştırması (`GORUNTU_ISLEME.md`). |
| `PARAMETRE_YORUMLARI.md` | Beş parametrenin ve bileşik skorun ayrı ayrı yorumu. |
| `ANLATIM_VE_SUNUM_REHBERI.pdf` | Projenin baştan sona anlatımı (akış şeması, her adımın nedeni, sonuçlar), sunum planı, konuşma metni ve olası sorular. |

2–6 numaralı klasörlerdeki her şey `1_kod/` içindeki kodla üretildi; kod çalıştırıldığında `1_kod/output/` klasörüne
yeniden yazılır.

Bina tespiti görüntülerinde renklerin anlamı:
- **Yeşil:** ölçüme giren cephe binası.
- **Turuncu:** ölçüme giren ama bitişik bir grup (500 m² üstü leke).
- **Gri:** bulunan ama cephede olmayan ya da başka bir karede sayılan leke.
- **Numaralı:** yalnızca ölçüme giren lekeler numaralıdır.
- **Sarı çizgi:** cadde ekseni.
- **Camgöbeği çerçeve:** karenin çekirdek bölgesi. Ağırlık merkezi bu çerçevenin içinde olan leke o kareye sayılır;
  böylece hiçbir bina iki kez sayılmaz.

## Yöntem (özet)

| Adım | Ne yapılıyor | Hafta |
|---|---|---|
| 1. Kare indirme | Cadde ekseni OpenStreetMap'ten otomatik alınır. Eksenin iki yanında 50 m'lik şeridi kaplayan kareler boşluksuz ve çakışmasız indirilir. | – |
| 2. Ön işleme | Gri yüzeylerle renk dengesi, gri yüzey normalizasyonu, caddeler arası keskinlik eşitleme (Gauss σ), medyan 3×3 | 2, 4, 5 |
| 3. Bina tespiti | ExG ile bitki maskesi ve V eşiğiyle gölge maskesi; kiremit için ton eşiği, gri çatı için Otsu eşiği; açma-kapama ve kontur | 2, 4, 5, 6 |
| 4. Cephe seçimi | Eksenden iki yana dik ışınlar gönderilir; her ışının 30 m içinde ilk çarptığı leke cephe binasıdır | 6 |
| 5. Parametreler | Sıkışıklık, kenar yoğunluğu (Canny), yönelim sapması, doku karışıklığı (GLCM), şekil düzeni (dikdörtgensellik) | 6, 7 |
| 6. Skor | Bina düzeyinde z-skoru, korelasyona dayalı ağırlıklarla bileşik skor, cadde ortalaması | 8–9 |
| 7. Sağlamlık | Bir cadde dışarıda bırakılarak sıralama kontrolü; bozuk ve farklı girdilerle 8 test | – |

Her kare ve her parametre ayrı ayrı hata yakalanarak işlenir. Bu çalıştırmada 140 hücrenin (28 kare × 5 parametre)
140'ı hesaplandı, hata çıkmadı.

## Sonuç özeti

| Cadde | Bileşik çarpıklık skoru (ort. ± SH) | Sıra |
|---|---|---|
| Fevzipaşa Cd., Karagümrük | +0,08 ± 0,07 | 1 (en çarpık) |
| Tütüncü Mehmet Efendi Cd., Göztepe | −0,04 ± 0,08 | 2 |
| Yıldızhan Cd., Çağlayan | −0,20 ± 0,14 | 3 (en az çarpık) |

- Skorun birimi standart sapmadır. Sıfır, üç caddenin ortalaması demektir; skor mutlak bir ölçü değil, göreli bir ölçüdür.
- Sıralama bir eğilim gösteriyor, ama caddeler arasındaki farkların hiçbiri güven sınırını (farkın standart
  hatasının iki katı, 2 × √(SH₁² + SH₂²)) aşmıyor. En büyük fark Karagümrük ile Çağlayan arasında: 0,28, sınır 0,31.
- Herhangi bir cadde hesaptan çıkarıldığında sıralama değişmiyor.
- Karagümrük'ün önde çıkması büyük ölçüde çatı yüzeyine bağlı iki parametreden (kenar yoğunluğu ve doku) geliyor.
- Plan geometrisini ölçen üç parametre (sıkışıklık, yönelim, şekil) caddeleri ayırmıyor.

Ayrıntı için `PARAMETRE_YORUMLARI.md` dosyasına bakın.

## Kodu çalıştırma

```bash
cd 1_kod
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m src.main --yeniden          # kalibrasyon → analiz → skor (kareler data/raw'da hazır)
python tools/grafikler.py             # z-skoru grafikleri (4_grafikler)
python tools/isleme_ornekleri.py      # ön işleme ve bina tespiti örnekleri (6_goruntu_isleme_ornekleri, 1–4)
python tools/aciklama_gorselleri.py   # bilateral filtre ve cephe ışınları görselleri (6_goruntu_isleme_ornekleri, 5–6)
python tools/mozaikler.py             # cadde mozaikleri (2_cadde_goruntuleri, 3_islenmis_goruntuler)
python -m pytest -q tests             # sağlamlık testleri
```

Çıktılar `1_kod/output/` klasörüne yazılır. Bu komutlarla proje baştan çalıştırıldığında sonuçlar bu klasördekilerle
birebir aynı çıkıyor (9 Aralık 2026'da temiz bir kopyada denendi: +0,0790 / −0,0405 / −0,2007; 48 / 36 / 18 bina;
8 testin 8'i geçti). Kareleri yeniden indirmek için `python tools/fetch_esri.py --yeniden` komutunu çalıştırın; bunun
için internet bağlantısı gerekir ve Esri görüntüyü güncellediyse sonuçlar değişebilir.

## Sınırlılıklar

- Eşik ve morfoloji bitişik binaları ayıramaz, bu yüzden ölçüm birimi bina değil "yapı lekesi"dir. Ölçülen cephe
  lekelerinde bitişik (500 m² üstü) oranı: Göztepe %67, Çağlayan %61, Karagümrük %48.
- Gri beton çatıların rengi asfalta, kaldırıma ve boş arsaya yakındır. Bunların bir kısmı bina sayılmış olabilir.
- Üç cadde üç ayrı uydu çekiminden geliyor. Keskinlik eşitleme bu farkı yalnızca yaklaşık olarak giderir.
- Yıldızhan Cd.'nin batı yakası park ve yeşil alan olduğu için cephe binalarının hepsi doğu yakasından geliyor.
  Çağlayan değeri 18 binaya dayanıyor; yönelim ve şekil için yalnızca 9 bina var.
- Göztepe'deki yüksek apartmanlar eğik çekildiği için çatıları zemindeki yerinden kaymış görünür.
- Kör etiketleme ile doğrulama henüz yapılmadı. Etiketleme şablonu `1_kod/data/etiketler.csv` dosyası `src.main`
  çalışınca üretilir.

Görüntü: Esri World Imagery — Esri, Vantor, Earthstar Geographics ve GIS Kullanıcı Topluluğu. Yol geometrisi:
© OpenStreetMap katkıcıları.
