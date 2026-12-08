"""Sayfa 1: projenin kendi üç caddesi.

Düzen: en üstte sonuç grafiği, altında sonuca hangi adımlarla ulaşıldığı (sırayla, önce/sonra).
"""
import json

import pandas as pd
import streamlit as st

import shared as o

o.stil()
ref = o.referans_skor_tablosu().set_index("sid")
rj = o.referans()
kar = o.karsilastirma()
SIRA = ["kar-01", "goz-01", "cag-01"]
SEMT = {s: o.CADDELER[s]["semt"] for s in SIRA}


def adim(no: int, baslik: str):
    st.markdown(f'<div class="adim">Adım {no} / 7</div>', unsafe_allow_html=True)
    st.subheader(baslik)


def ucluk(satirlar: dict, bicim=lambda v: v) -> pd.DataFrame:
    """{satır adı: {sid: değer}} -> satır başına üç caddenin sütunu."""
    return pd.DataFrame([{"": ad, **{SEMT[s]: bicim(d[s]) for s in SIRA}} for ad, d in satirlar.items()])


def tam(x) -> str:
    return f"{int(round(x)):,}".replace(",", ".")


def ondalik(b):
    return lambda v: o.sayi(v, b, False)


# ==========================================================================
# Sonuç (ilk ekran)
# ==========================================================================
st.caption("MTH 416 · Görsel Veri Analizine Giriş · Dönem projesi")
st.title("Hangi cadde daha düzensiz?")
st.markdown("İstanbul'daki üç caddenin uydu görüntüsünden, caddeye bakan binaları bulup ölçtük ve her caddeye "
            "bir **düzensizlik skoru** verdik.")

st.altair_chart(o.skor_grafigi(o.referans_skor_tablosu()), width="content")
o.okuma(
    "<b>Nasıl okunur:</b> Ortadaki siyah çizgi (0) üç caddenin ortalamasıdır. Çubuk sağa uzanıyorsa cadde ortalamadan "
    "daha düzensiz, sola uzanıyorsa daha düzenli; çubuk ne kadar uzunsa fark o kadar büyük.<br>"
    "<b>Sağdaki yazı:</b> Skor, ortalamadan standart hatasından (sonucun belirsizliğinden) daha uzaksa yönü yazılır; "
    "değilse \"ortalamaya yakın\" denir.<br>"
    f"<b>Birim:</b> standart sapma. {o.sayi(ref.loc['kar-01', 'skor'])}, o caddedeki binaların üç caddenin "
    f"ortalamasından {o.sayi(ref.loc['kar-01', 'skor'], isaret=False)} standart sapma daha düzensiz olduğu anlamına "
    "gelir. Birimin nereden geldiği Adım 6'da anlatılıyor.")


def _karsilastir(a: str, b: str) -> str:
    h = o.fark_hukmu(ref.loc[a, "skor"], ref.loc[a, "sh"], ref.loc[b, "skor"], ref.loc[b, "sh"])
    fark = abs(ref.loc[a, "skor"] - ref.loc[b, "skor"])
    esik = o.fark_esigi(ref.loc[a, "sh"], ref.loc[b, "sh"])
    f, e = o.sayi(fark, isaret=False), o.sayi(esik, isaret=False)
    if h == "fark yok":
        return f"**{SEMT[a]} ile {SEMT[b]}** arasında güvenilir bir fark yok (fark {f}, güven sınırı {e})."
    return f"**{SEMT[a]}**, {o.ayrilma(SEMT[b])} **{h}** (fark {f}, güven sınırı {e})."


_ciftler = [("kar-01", "cag-01"), ("kar-01", "goz-01"), ("goz-01", "cag-01")]
_hic_yok = all(o.fark_hukmu(ref.loc[a, "skor"], ref.loc[a, "sh"], ref.loc[b, "skor"], ref.loc[b, "sh"]) == "fark yok"
               for a, b in _ciftler)
_sira = ref["skor"].sort_values(ascending=False).index
st.markdown(
    f"- Skora göre en düzensiz cadde **{o.CADDELER[_sira[0]]['ad']} ({SEMT[_sira[0]]})**, en düzenli "
    f"**{o.CADDELER[_sira[-1]]['ad']} ({SEMT[_sira[-1]]})**.\n"
    + "".join(f"- {_karsilastir(a, b)}\n" for a, b in _ciftler)
    + ("- Üç fark da güven sınırının altında. Sıralama bu bina sayısıyla kesin değil; yalnızca bir eğilim "
       "gösteriyor.\n" if _hic_yok else ""))
st.caption("Fark kuralı: iki caddenin skor farkı güven sınırından büyükse fark güvenilir sayılır. "
           "Güven sınırı, farkın standart hatasının iki katıdır: 2 × √(SH₁² + SH₂²).")

# ==========================================================================
# Bu sonuca nasıl ulaştık?
# ==========================================================================
st.header("Bu sonuca nasıl ulaştık?", divider="gray")
st.markdown(
    "Her cadde için aynı yedi adımı, aynı kurallarla uyguladık. Hiçbir adımda elle seçim ya da makine öğrenmesi "
    "yok; yalnızca derste gördüğümüz klasik görüntü işleme yöntemleri kullanıldı.\n\n"
    "1. Caddenin uydu görüntüsünü almak\n"
    "2. Üç görüntüyü birbirine benzetmek (ön işleme)\n"
    "3. Görüntüde binaları bulmak\n"
    "4. Caddeye bakan binaları seçmek\n"
    "5. Her binada beş özellik ölçmek\n"
    "6. Beş ölçüyü tek bir skora çevirmek\n"
    "7. Sonucun sağlam olup olmadığını sınamak")

# --- Adım 1 ----------------------------------------------------------------
adim(1, "Caddenin uydu görüntüsünü almak")
st.markdown(
    "**Ne yaptık?** Caddenin orta çizgisini (ekseni) OpenStreetMap'ten otomatik aldık. Eksenin iki yanındaki "
    "50 m'lik şeridi Esri uydu haritasından 512 × 512 piksellik kareler halinde indirdik. Her caddenin 1000 m'sini kullandık; "
    "Yıldızhan Cd. 562 m uzunluğunda olduğu için onun tamamı alındı.\n\n"
    "**Ne işimize yaradı?** Bütün karelerde bir piksel 0,45 m'ye karşılık geliyor. Böylece görüntüdeki mesafeleri "
    "metreye çevirebildik ve üç caddeyi aynı ölçekte karşılaştırabildik. Dört köşesi aynı uydu çekiminden gelmeyen "
    "kareleri kullanmadık, çünkü iki çekimin birleştiği yerde binalar kayık görünür.")
sec = st.radio("Görüntüsü gösterilen cadde", SIRA, format_func=o.kisa, horizontal=True, key="cadde_sec")
a, b = st.columns([3, 2])
a.image(str(o.GORSEL / f"{sec}_axis.jpg"),
        caption="Uydu görüntüsü. Sarı çizgi: cadde ekseni. Camgöbeği çizgiler: binaların arandığı ±30 m'lik şerit.")
with b:
    c = o.CADDELER[sec]
    st.dataframe(pd.DataFrame({"Bilgi": ["Cadde", "Semt / ilçe", "Uydu", "Çekim tarihi", "Görüntü çözünürlüğü",
                                         "Analiz edilen uzunluk", "Kare sayısı"],
                               "Değer": [c["ad"], f'{c["semt"]} / {c["ilce"]}', c["uydu"], c["tarih"], c["coz"],
                                         f'{c["uzunluk"]} m', f'{c["kare"]} kare'],
                               }), hide_index=True, width="stretch")
    st.caption("Üç cadde üç farklı uydu çekiminden geliyor. Bu farkın etkisini Adım 2'de gideriyoruz.")

# --- Adım 2 ----------------------------------------------------------------
kesk = rj["sokak_keskinligi"]
sig = rj["sokak_sigma"]
adim(2, "Üç görüntüyü birbirine benzetmek (ön işleme)")
st.markdown(
    "**Sorun:** Üç görüntü farklı uydudan, farklı günde, farklı ışıkta çekildi. Göztepe'nin görüntüsü diğerlerinden "
    f"çok daha keskin (keskinlik değeri {tam(kesk['goz-01'])}; Karagümrük {tam(kesk['kar-01'])}, Çağlayan "
    f"{tam(kesk['cag-01'])}). Bu farklar giderilmezse, ölçtüğümüz şey binalar değil kameranın kendisi olur.\n\n"
    "**Ne yaptık?** Her görüntüye sırayla dört işlem uyguladık:\n"
    "1. **Renk dengesi:** Gri yüzeyleri (asfalt, beton) nötr griye çektik. Böylece bir görüntüdeki sarımsı ya da "
    "mavimsi renk kayması kalktı ve kiremit, bitki gibi renk eşikleri her caddede aynı çalıştı.\n"
    "2. **Parlaklık eşitleme:** Üç görüntünün parlaklığını ve kontrastını ortak bir hedefe getirdik.\n"
    "3. **Keskinlik eşitleme:** Daha keskin görüntüleri, en bulanık cadde (Karagümrük) düzeyine kadar hafifçe "
    f"bulanıklaştırdık (Gauss filtresi; Göztepe σ = {o.sayi(sig['goz-01'], 2, False)}, Çağlayan σ = "
    f"{o.sayi(sig['cag-01'], 2, False)} piksel). Bulanık bir görüntü keskinleştirilemediği için yön hep bu.\n"
    "4. **Gürültü temizleme:** Ölçüm için medyan filtre (3 × 3) uygulayıp gri tona çevirdik. Bina sınırlarını "
    "bulmak için ayrıca bilateral filtre kullandık.")
st.markdown(
    "**Önce ve sonra.** Aşağıdaki görseller, projenin ön işleme kodu her caddeden bir ham kareye yeniden uygulanarak "
    "üretildi. Değişim gözle küçük görünür, çünkü amaç görüntüyü güzelleştirmek değil, üç caddeyi **aynı ayara** "
    "getirmek. Neyin değiştiğini görünür kılmak için bir fark haritası ve bir yakın plan ekledik.")
os_sec = st.radio("Cadde", SIRA, format_func=o.kisa, horizontal=True, key="os_sec")
OS = o.GORSEL / "before_after"
osj = json.loads((OS / "measurements.json").read_text(encoding="utf-8"))
k1, k2, k3 = st.columns(3)
k1.image(str(OS / f"{os_sec}_raw.jpg"), caption="Önce: ham uydu karesi")
k2.image(str(OS / f"{os_sec}_processed.jpg"), caption="Sonra: renk dengesi + parlaklık + keskinlik eşitleme")
k3.image(str(OS / f"{os_sec}_difference.jpg"),
         caption="Fark haritası: pikselin ne kadar değiştiği (10 kat büyütülmüş). Siyah: değişmedi, sarı: çok değişti.")
k1, k2, k3 = st.columns(3)
k1.image(str(OS / f"{os_sec}_zoom_raw.jpg"), caption="Yakın plan, önce (karenin ortası, 4 kat büyütülmüş)")
k2.image(str(OS / f"{os_sec}_zoom_processed.jpg"), caption="Yakın plan, sonra")
with k3:
    m = osj[os_sec]
    st.markdown(f"**Bu karede ne değişti?** ({m['kare']})")
    st.dataframe(pd.DataFrame([
        ("Gri yüzeylerdeki renk kayması", o.sayi(m["renk_kaymasi_ham"], 1, False), o.sayi(m["renk_kaymasi_isl"], 1, False)),
        ("Gri yüzeylerin parlaklığı (0–100)", o.sayi(m["parlaklik_ham"], 1, False), o.sayi(m["parlaklik_isl"], 1, False)),
        (f"Keskinlik (hedef {tam(rj['keskinlik_hedefi'])})", tam(m["keskinlik_ham"]), tam(m["keskinlik_isl"])),
    ], columns=["Ölçüm", "Önce", "Sonra"]), hide_index=True, width="stretch")
    st.caption(f"Bu caddeye uygulanan bulanıklaştırma: σ = {o.sayi(m['sigma'], 2, False)} piksel.")
o.okuma(
    "<b>Görsellerde neye bakmalı?</b><br>"
    "• <b>Renk:</b> Ham karelerde asfalt ve beton hafif sarımsı. İşlemden sonra gri yüzeyler nötr griye "
    "yaklaşıyor; renk kayması üç caddede de 3–6 kat azalıyor. Karagümrük ve Çağlayan'da fark haritasının her yeri "
    "renkli olmasının sebebi bu: bütün görüntünün rengi biraz kaydırıldı.<br>"
    f"• <b>Keskinlik:</b> Göztepe görüntüsü çok keskindi. σ = {o.sayi(sig['goz-01'], 2, False)} bulanıklaştırmadan sonra "
    f"keskinlik {tam(osj['goz-01']['keskinlik_ham'])}'den {tam(osj['goz-01']['keskinlik_isl'])}'e indi ve diğer caddelere "
    "yaklaştı. Göztepe'nin fark haritasında yalnızca bina kenarlarının parlaması bundan: bulanıklaştırma en çok "
    "kenarları değiştirir. Yakın planda bu yumuşama görülebiliyor. Karagümrük'e bulanıklaştırma uygulanmadı "
    "(σ = 0); oradaki küçük keskinlik düşüşü, parlaklık eşitlemenin kontrastı biraz azaltmasından geliyor.")
with st.expander("Tek bir karede ön işlemenin bütün adımları"):
    st.image(str(o.GORSEL / "preprocessing_steps.jpg"),
             caption="Ham → renk dengesi → parlaklık eşitleme → keskinlik eşitleme → alt ortada ölçümde kullanılan gri "
                     "görüntü, sağ altta bina sınırlarını bulmada kullanılan bilateral filtreli görüntü.")
st.markdown("**Analizde ne değişti?** Caddenin bütün karelerinde aynı ölçümleri ön işlemeden önce ve sonra yaptık:")
st.dataframe(ucluk({
    "Ortalama parlaklık (0–255), önce": kar["gri_L_ham"].to_dict(),
    "Ortalama parlaklık (0–255), sonra": kar["gri_L_islenmis"].to_dict(),
    "Doku karışıklığı, ön işlemesiz": kar["doku_karisikligi_on_islemesiz"].to_dict(),
    "Doku karışıklığı, ön işlemeli": kar["doku_karisikligi_tam"].to_dict(),
    "Kenar yoğunluğu (%), ön işlemesiz": (100 * kar["kenar_yogunlugu_on_islemesiz"]).to_dict(),
    "Kenar yoğunluğu (%), ön işlemeli": (100 * kar["kenar_yogunlugu_tam"]).to_dict(),
}, ondalik(2)).rename(columns={"": "Ölçüm"}), hide_index=True, width="stretch")
st.caption("Bu karşılaştırma yalnızca ön işlemenin etkisini görmek için ayrıca yapıldı. Değerler Adım 5'teki cephe "
           "binası ortancalarından farklı hesaplandığı için onlarla birebir aynı değil.")
dk = kar["doku_karisikligi_on_islemesiz"]
gl0, gl1 = kar["gri_L_ham"], kar["gri_L_islenmis"]
o.okuma(
    "<b>Ne işimize yaradı?</b> Ön işleme olmasaydı Göztepe doku karışıklığında açık ara en düzensiz cadde "
    f"görünecekti ({o.sayi(dk['goz-01'], 2, False)}; Karagümrük {o.sayi(dk['kar-01'], 2, False)}). Bunun sebebi "
    "binalar değil, Göztepe görüntüsünün daha keskin olmasıydı. Görüntüler eşitlendikten sonra sıra değişti ve "
    f"Karagümrük öne geçti. Caddeler arasındaki parlaklık farkı da {o.sayi(gl0.max() - gl0.min(), 1, False)} birimden "
    f"{o.sayi(gl1.max() - gl1.min(), 1, False)} birime indi. Yani sonuçtaki farkı kamera değil, "
    "binaların kendisi yaratıyor.")
with st.expander("Neden bilateral filtre?"):
    st.image(str(o.GORSEL / "bilateral_comparison.jpg"))
    st.markdown("Filtresiz görüntüden çıkan çatı maskesi delikli ve kumlu (solda). Gauss filtresi gürültüyü siliyor "
                "ama bina sınırlarını da yayıyor, binalar birbirine taşıyor (ortada). Bilateral filtre düz yüzeyleri "
                "yumuşatırken keskin sınırları koruyor; maske dolu ve sınır net (sağda).")

# --- Adım 3 ----------------------------------------------------------------
adim(3, "Görüntüde binaları bulmak")
st.markdown(
    "**Ne yaptık?**\n"
    "1. **Renk eşikleri:** Her pikseli rengine göre ayırdık. Turuncu tonları kiremit çatı, yeşili belirgin olanlar "
    "bitki (ExG indeksi), çok koyu olanlar gölge, kalan açık gri alanlar gri beton çatı (Otsu eşiği) oldu.\n"
    "2. **Çatı maskesi:** Kiremit ve gri çatı piksellerini beyaz, geri kalanını siyah yaptık.\n"
    "3. **Morfoloji:** *Açma* işlemiyle tek tük beyaz noktaları sildik, *kapama* işlemiyle çatıların içindeki "
    "delikleri doldurduk. 200 pikselden (yaklaşık 40 m²) küçük parçaları attık.\n"
    "4. **Kontur:** Kalan her beyaz parçanın dış sınırını çizdik. Her parça bir **yapı lekesi** oldu.")
st.image(str(o.GORSEL / "detection_steps.jpg"),
         caption="Renk eşikleri (turuncu: kiremit, açık gri: gri çatı, yeşil: bitki, mavi: gölge) → ham çatı maskesi → "
                 "morfolojiden sonra → kontur (sarı) → cephe seçimi.")
st.markdown("**Ne değişti?** Her adımdan sonra görüntüde kaç ayrı parça kaldığını saydık:")
st.dataframe(ucluk({
    "Ham görüntüye doğrudan eşik": kar["parca_islemesiz"].to_dict(),
    "Ön işleme sonrası, morfolojiden önce": kar["parca_morfolojisiz"].to_dict(),
    "Tam yöntem (morfoloji dahil): yapı lekesi": kar["leke_tam"].to_dict(),
}, tam).rename(columns={"": "Aşama"}), hide_index=True, width="stretch")
a, b = st.columns([3, 2])
a.image(str(o.GORSEL / "raw_detection.jpg"),
        caption="Aynı kare. Solda ham görüntüye doğrudan eşik: 266 parça. Sağda tam yöntem: 43 yapı lekesi.")
b.markdown(
    "**Ne işimize yaradı?** Doğrudan eşik binlerce küçük, anlamsız parça veriyor; bunlarla bina başına ölçüm "
    "yapılamaz. Ön işleme ve morfolojiden sonra parçalar bina büyüklüğüne geldi.\n\n"
    "**Not:** Bitişik binalar görüntüde tek parça göründüğü için ayrılamıyor. Bu yüzden ölçüm birimi tek bina "
    "değil yapı lekesi. 500 m²'den büyük lekeleri bitişik grup olarak işaretledik.")

# --- Adım 4 ----------------------------------------------------------------
adim(4, "Caddeye bakan binaları seçmek")
st.markdown(
    "**Neden?** Arka sokaklardaki binalar caddeyi değil, mahallenin içini temsil eder. Caddeleri karşılaştırmak için "
    "yalnızca caddeye bakan ilk sıradaki binaları (cephe binalarını) ölçtük.\n\n"
    "**Ne yaptık?**\n"
    "1. Kareler birbirinin üstüne biniyor. Aynı binayı iki kez saymamak için her lekeyi yalnızca bir kareye saydık.\n"
    "2. Cadde ekseni boyunca, iki yana doğru, eksene dik ışınlar gönderdik (yaklaşık her metrede bir).\n"
    "3. Bir ışının 30 m içinde ilk çarptığı leke **cephe binası** oldu. Işın 30 m içinde hiçbir şeye çarpmazsa o "
    "noktada cephe binası yok sayıldı.")
a, b = st.columns(2)
a.image(str(o.GORSEL / "facade_rays.jpg"),
        caption="Yeşil ışın binaya çarptı, o bina cephe binası. Turuncu ışın 30 m içinde bina bulamadı. Gri sınırlı "
                "binalar arkada kaldı, ölçülmedi.")
b.image(str(o.GORSEL / f"{sec}_detection.jpg"),
        caption=f"{o.kisa(sec)}: yeşil ölçülen cephe binası, turuncu bitişik grup, gri ölçülmeyen lekeler. "
                "Cadde Adım 1'deki seçimle değişir.")
st.markdown("**Ne değişti?** Bulunan lekelerden ölçüme girenlere kadar:")
st.dataframe(ucluk({
    "Bulunan yapı lekesi": kar["leke_tam"].to_dict(),
    "Tekrarlar çıkarıldıktan sonra": kar["leke_sayilan"].to_dict(),
    "Cephe binası (ölçüme giren)": kar["leke_cephe"].to_dict(),
}, tam).rename(columns={"": "Aşama"}), hide_index=True, width="stretch")
st.caption("Çağlayan'da sayının düşük olmasının sebebi, Yıldızhan Cd.'nin batı yakasının park olması.")

# --- Adım 5 ----------------------------------------------------------------
adim(5, "Her binada beş özellik ölçmek")
st.markdown(
    "Her cephe binasında, düzensizliğin farklı bir yönünü yakalayan beş özellik ölçtük. İlk üçü binanın planına "
    "(yerleşimi, yönü, şekli), son ikisi çatı yüzeyine bakıyor.")
YONTEM = {
    "sikisiklik": "Mesafe dönüşümü: leke sınırından en yakın başka lekenin sınırına uzaklık.",
    "kenar_yogunlugu": "Canny kenar bulucu; leke içindeki kenar piksellerinin leke alanına oranı.",
    "yonelim_sapmasi": "Lekeyi saran en küçük dikdörtgenin açısı; karedeki baskın açıdan farkı (0–45°).",
    "doku_karisikligi": "GLCM kontrastı: yaklaşık 7 m'lik pencerelerde komşu piksellerin parlaklık farkı.",
    "sekil_duzeni": "Leke alanı ÷ lekeyi saran en küçük dikdörtgenin alanı.",
}
ort = o.ortancalar()
st.dataframe(pd.DataFrame([{
    "Özellik": o.ETIKET[p], "Ne ölçer": o.NE_OLCER[p], "Nasıl hesaplandı": YONTEM[p], "Birim": o.BIRIM[p],
    "Düzensiz sayılan": f"{o.YON[p]}",
    **{SEMT[s]: o.deger(p, ort.loc[s, p]) for s in SIRA}} for p in o.PARAM]),
    hide_index=True, width="stretch")
o.okuma(
    "<b>Tablo nasıl okunur:</b> Son üç sütun, o caddedeki cephe binalarının ortanca değeridir (binaların yarısı bunun "
    f"altında, yarısı üstünde). Örneğin Karagümrük'te bir binanın en yakın komşusuna uzaklığı ortalama olarak "
    f"{o.deger('sikisiklik', ort.loc['kar-01', 'sikisiklik'])}.<br>"
    "<b>Sorun:</b> Bu beş ölçünün birimi farklı (metre, yüzde, derece). Bunları doğrudan toplayıp tek bir skor "
    "elde edemeyiz. Bir sonraki adım bu sorunu çözüyor.")

# --- Adım 6 ----------------------------------------------------------------
adim(6, "Beş ölçüyü tek bir skora çevirmek")
n_ref = rj["skor"]["n_leke"]
st.markdown(
    "**1. Ortak birime çevirme (z-skoru).** Üç caddedeki bütün cephe binalarının "
    f"({n_ref} bina) her özellik için ortalamasını ve standart sapmasını hesapladık. Sonra her binanın değerini şu "
    "formülle çevirdik:\n\n"
    "> z = (binanın değeri − ortalama) ÷ standart sapma\n\n"
    "Böylece her ölçü \"ortalamadan kaç standart sapma uzakta\" sorusunun cevabına dönüştü ve birimsiz hale geldi. "
    "Küçüldükçe düzensiz sayılan özelliklerde (sıkışıklık, şekil düzeni) işareti ters çevirdik; böylece hepsinde "
    "**artı = daha düzensiz** oldu.\n\n"
    "**2. Ağırlık.** Bazı özellikler birbirine benzer bilgi taşıyor (örneğin kenar yoğunluğu ile doku). Aynı bilgiyi "
    "iki kez saymamak için, diğerleriyle ne kadar örtüştüğüne göre her özelliğe bir ağırlık verdik: çok örtüşenin "
    "ağırlığı az.\n\n"
    "**3. Bina skoru ve cadde skoru.** Binanın beş z değerinin ağırlıklı ortalaması **bina skoru**, caddedeki bütün "
    "binaların ortalaması **cadde skoru** oldu. Standart hata = binaların standart sapması ÷ √(bina sayısı).\n\n"
    "Bu sabitler (ortalamalar, sapmalar, ağırlıklar) bir kez hesaplanıp donduruldu. Yeni bir cadde analiz "
    "edildiğinde aynı sabitler kullanılıyor, üç caddenin sonucu değişmiyor.")

# Gerçek bir binayla örnek: Karagümrük'te beş parametresi de ölçülmüş, skoru cadde ortalamasına en yakın bina
b_all = o.skor_leke()
kb = b_all[(b_all.sokak_id == "kar-01")].dropna(subset=o.PARAM)
ornek = kb.iloc[(kb["skor"] - ref.loc["kar-01", "skor"]).abs().argsort().iloc[0]]
pr = rj["skor"]["parametreler"]
satir = []
for p in o.PARAM:
    z = pr[p]["yon"] * (ornek[p] - pr[p]["ort"]) / pr[p]["sapma"]
    satir.append({"Özellik": o.ETIKET[p], "Bu binada": o.deger(p, ornek[p]),
                  f"{n_ref} binanın ortalaması": o.deger(p, pr[p]["ort"]),
                  "Standart sapma": o.deger(p, pr[p]["sapma"]),
                  "z": o.sayi(z), "Ağırlık": f"%{100 * pr[p]['agirlik']:.0f}",
                  "Katkı (z × ağırlık)": o.sayi(z * pr[p]["agirlik"])})
with st.expander("Örnek: Karagümrük'teki bir binanın skoru adım adım", expanded=True):
    st.dataframe(pd.DataFrame(satir), hide_index=True, width="stretch")
    zs = pr["sikisiklik"]["yon"] * (ornek["sikisiklik"] - pr["sikisiklik"]["ort"]) / pr["sikisiklik"]["sapma"]
    kisa_mi = ornek["sikisiklik"] < pr["sikisiklik"]["ort"]
    st.markdown(
        f"Katkıların toplamı bu binanın skoru: **{o.sayi(ornek['skor'])} standart sapma**.\n\n"
        f"Örneğin bu binanın komşusuna uzaklığı {o.deger('sikisiklik', ornek['sikisiklik'])}, ortalamadan "
        f"({o.deger('sikisiklik', pr['sikisiklik']['ort'])}) {'kısa' if kisa_mi else 'uzun'}. "
        + ("Kısa mesafe daha sıkışık, yani daha düzensiz demek; bu yüzden z değeri artı "
           if kisa_mi else "Uzun mesafe daha seyrek, yani daha düzenli demek; bu yüzden z değeri eksi ")
        + f"({o.sayi(zs)}).\n\n"
        f"Karagümrük'teki {int(ref.loc['kar-01', 'n'])} binanın skorlarının ortalaması caddenin skoru: "
        f"**{o.sayi(ref.loc['kar-01', 'skor'])}**.")

st.markdown("**Farkı hangi özellik yarattı?** Her özelliğin cadde ortalamasını ayrı ayrı çizdik:")
pt = o.referans_parametre_tablosu()
st.altair_chart(o.katki_grafigi(pt), width="stretch")
o.okuma(
    "<b>Nasıl okunur:</b> Her satır bir özellik, her renk bir cadde. Çubuk sağa uzanıyorsa cadde o özellikte "
    "ortalamadan daha düzensiz, sola uzanıyorsa daha düzenli. İnce siyah çizgi ± 1 standart hata.<br>"
    "<b>Ne gösteriyor:</b> Karagümrük'ü öne çıkaran fark en çok çatı yüzeyinden geliyor: kenar yoğunluğu ve doku "
    "karışıklığı en yüksek. Karagümrük'te çatılar küçük ve kırma kiremitli; mahya, baca ve teras parçaları çok kenar "
    "üretiyor. Çağlayan bu ikisinde en düzenli. Şekil düzeninde sıra tersine dönüyor: en dikdörtgen lekeler "
    "Karagümrük'te. Yönelim sapmasında ve sıkışıklıkta caddeler arasında güvenilir bir fark yok.")
with st.expander("Grafikteki sayılar"):
    st.dataframe(o.z_tablosu(pt), hide_index=True, width="stretch")
    st.caption("z ortalaması ± standart hata, birim: standart sapma. Artı = daha düzensiz.")

# --- Adım 7 ----------------------------------------------------------------
adim(7, "Sonucun sağlam olup olmadığını sınamak")
st.markdown(
    "**Soru:** Skorun ölçeği üç caddeden birlikte hesaplandı. Caddelerden biri ölçeği tek başına çarpıtıyor olabilir mi?\n\n"
    "**Ne yaptık?** Her seferinde bir caddeyi dışarıda bıraktık, ölçeği kalan iki caddeden yeniden hesapladık ve "
    "dışarıda bırakılan caddeyi yeni gelmiş bir cadde gibi skorladık.")
db = o.disarida_birakma()
st.dataframe(pd.DataFrame([{
    "Dışarıda bırakılan cadde": o.kisa(s),
    "Skor (üç caddeyle)": o.sayi(db.loc[s, "skor_tam"]),
    "Skor (dışarıda bırakılınca)": o.sayi(db.loc[s, "skor_disarida"]),
    "Sıra": f'{int(db.loc[s, "sira_tam"])}. → {int(db.loc[s, "sira_disarida"])}.',
    "Sıralama aynı mı?": "Evet" if db.loc[s, "siralama_ayni"] else "Hayır"} for s in SIRA]),
    hide_index=True, width="stretch")
o.okuma(
    "<b>Ne işimize yaradı?</b> Skorlar biraz kaydı ama üç denemede de sıralama aynı kaldı: Karagümrük > Göztepe > "
    "Çağlayan. Sonuç tek bir caddenin etkisine bağlı değil. Ayrıca bozuk ve farklı girdilerle 8 test daha yapıldı.")

st.page_link("views/new_street.py", label="Başka bir caddeyi aynı yöntemle analiz et →")
st.markdown(f'<div class="atif">{o.ATIF}</div>', unsafe_allow_html=True)
