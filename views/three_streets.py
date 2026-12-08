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
st.title("Hangi cadde daha çarpık?")
st.markdown("Bu projede İstanbul'daki üç caddenin uydu görüntülerinde caddeye bakan binalar tespit edildi, "
            "biçimleri ölçüldü ve her caddeye bir **çarpıklık skoru** verildi.")

st.altair_chart(o.skor_grafigi(o.referans_skor_tablosu()), width="content")
o.okuma(
    "<b>Nasıl okunur:</b> Ortadaki siyah çizgi (0) üç caddenin ortalamasını gösterir. Sağa uzanan çubuk caddenin "
    "ortalamadan daha çarpık, sola uzanan çubuk daha az çarpık olduğunu gösterir; çubuk uzadıkça fark büyür.")

_sira = list(ref["skor"].sort_values(ascending=False).index)
_ad = lambda s: f"{o.CADDELER[s]['ad']} ({SEMT[s]})"
st.markdown(f"Skorlara göre en çarpık cadde **{_ad(_sira[0])}**, en az çarpık cadde **{_ad(_sira[-1])}**; "
            f"**{_ad(_sira[1])}** ikisinin arasında yer alıyor.")

# ==========================================================================
# Yöntem
# ==========================================================================
st.header("Yöntem", divider="gray")
st.markdown(
    "Bu projede, elle seçim ya da makine öğrenmesi kullanılmadan, her caddeye aynı kurallarla şu adımlar uygulandı:\n\n"
    "1. Veri toplama\n"
    "2. Görüntü ön işleme\n"
    "3. Bina tespiti\n"
    "4. Cephe binası seçimi\n"
    "5. Parametre ölçümü\n"
    "6. Skor hesaplama\n"
    "7. Skor karşılaştırması")

# --- Adım 1 ----------------------------------------------------------------
adim(1, "Veri toplama")
st.markdown(
    "Karşılaştırmanın anlamlı olması için üç caddenin aynı ölçekte ve aynı genişlikte bir şerit üzerinde "
    "incelenmesi gerekiyordu. Bu nedenle her caddenin orta çizgisi (ekseni) OpenStreetMap'ten alındı ve eksenin iki "
    "yanındaki 50 m'lik şerit, Esri uydu haritasından 512 × 512 piksellik kareler halinde indirildi. Bütün karelerde "
    "bir piksel 0,45 m'ye karşılık geliyor.\n\n"
    "Her caddenin 1000 m'lik bölümü incelendi; 562 m uzunluğundaki Yıldızhan Cd.'nin tamamı kullanıldı. İki ayrı uydu "
    "çekiminin birleştiği yerlerde binalar kayık göründüğü için dört köşesi aynı çekimden gelmeyen kareler analize "
    "alınmadı.")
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
    st.caption("Üç caddenin görüntüsü üç farklı uydu çekiminden geliyor. Bu farkın etkisi Adım 2'de giderildi.")

# --- Adım 2 ----------------------------------------------------------------
kesk = rj["sokak_keskinligi"]
sig = rj["sokak_sigma"]
bulanik = min(SIRA, key=lambda s: kesk[s])
keskin = max(SIRA, key=lambda s: kesk[s])
adim(2, "Görüntü ön işleme")
st.markdown(
    "Üç görüntü farklı uydularla, farklı tarihlerde ve farklı ışık koşullarında çekildi. Bu nedenle görüntüler "
    "arasında üç sistematik fark bulunuyor: renk dengesi, parlaklık ve kontrast, keskinlik. Keskinlik Laplace "
    f"varyansıyla ölçüldüğünde {SEMT[keskin]} görüntüsü {tam(kesk[keskin])} değerini veriyor; "
    + ", ".join(f"{SEMT[s]} {tam(kesk[s])}" for s in SIRA if s != keskin)
    + ". Kenar ve doku ölçümleri bu farklara doğrudan duyarlı olduğu için, farklar giderilmezse ölçülen fark "
    "binalardan değil kameradan kaynaklanır. Ön işleme dört adımdan oluşuyor:\n\n"
    "1. **Renk dengesi:** Asfalt ve beton gibi gri yüzeyler nötr griye çekildi. Böylece kiremit ve bitki için "
    "kullanılan renk eşikleri her caddede aynı çalışıyor.\n"
    "2. **Parlaklık eşitleme:** Üç görüntünün parlaklığı ve kontrastı ortak bir hedefe getirildi.\n"
    f"3. **Keskinlik eşitleme:** Daha keskin görüntüler, Gauss filtresiyle en bulanık caddenin ({SEMT[bulanik]}) "
    "düzeyine indirildi ("
    + ", ".join(f"{SEMT[s]} σ = {o.sayi(sig[s], 2, False)}" for s in SIRA if sig[s] > 0)
    + " piksel). Bulanık bir görüntü keskinleştirilemediği için eşitleme bu yönde yapıldı.\n"
    "4. **Gürültü giderme:** Ölçümler için 3 × 3 medyan filtre uygulandı ve görüntü gri tona çevrildi. Bina "
    "sınırlarının bulunmasında kenarları koruyan bilateral filtre kullanıldı.")
st.markdown("**Önce ve sonra.** Aşağıdaki görseller, ön işleme kodunun her caddeden bir ham kareye uygulanmasıyla "
            "üretildi. Fark haritası pikselin ne kadar değiştiğini, yakın plan ise değişimi daha ayrıntılı gösteriyor.")
o.okuma("<b>Not:</b> Önce ve sonra görselleri arasındaki farkın gözle küçük görünmesi, görüntünün değişmediği "
        "anlamına gelmez. Amaç görüntüyü güzelleştirmek değil, üç caddeyi ölçüm için aynı ayara getirmek. "
        "Değişimin büyüklüğü fark haritasında ve tablodaki ölçümlerde görülüyor.")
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
    st.markdown(f"**Bu karede ölçülen değişim** ({m['kare']})")
    st.dataframe(pd.DataFrame([
        ("Gri yüzeylerdeki renk kayması", o.sayi(m["renk_kaymasi_ham"], 1, False), o.sayi(m["renk_kaymasi_isl"], 1, False)),
        ("Gri yüzeylerin parlaklığı (0–100)", o.sayi(m["parlaklik_ham"], 1, False), o.sayi(m["parlaklik_isl"], 1, False)),
        (f"Keskinlik (hedef {tam(rj['keskinlik_hedefi'])})", tam(m["keskinlik_ham"]), tam(m["keskinlik_isl"])),
    ], columns=["Ölçüm", "Önce", "Sonra"]), hide_index=True, width="stretch")
    st.caption(f"Bu caddeye uygulanan bulanıklaştırma: σ = {o.sayi(m['sigma'], 2, False)} piksel.")
_kat = [osj[s]["renk_kaymasi_ham"] / osj[s]["renk_kaymasi_isl"] for s in SIRA]
_sifir = [s for s in SIRA if sig[s] == 0]
o.okuma(
    "<b>Görsellerin yorumu</b><br>"
    "• <b>Renk:</b> Ham karelerde asfalt ve beton hafif sarımsı görünüyor. Renk dengesinden sonra bu yüzeyler nötr "
    f"griye yaklaşıyor ve renk kayması üç caddede {min(_kat):.0f}–{max(_kat):.0f} kat azalıyor. Renk ve parlaklık "
    "düzeltmesi görüntünün tamamına uygulandığı için fark haritasında değişim yalnızca binalarda değil bütün "
    "yüzeyde görülüyor; bunun en belirgin örneği Çağlayan.<br>"
    f"• <b>Keskinlik:</b> {SEMT[keskin]} görüntüsü diğer ikisinden belirgin biçimde keskindi. σ = "
    f"{o.sayi(sig[keskin], 2, False)} piksellik bulanıklaştırma bu karenin keskinliğini "
    f"{tam(osj[keskin]['keskinlik_ham'])} değerinden {tam(osj[keskin]['keskinlik_isl'])} değerine indirdi ve diğer "
    f"caddelerle aynı düzeye getirdi. Bulanıklaştırma en çok bina kenarlarını etkilediği için {SEMT[keskin]}'nin fark "
    "haritasında değişim kenarlarda yoğunlaşıyor; yakın planda bu yumuşama izlenebiliyor."
    + (f"<br>• <b>{SEMT[_sifir[0]]}:</b> Bu caddeye bulanıklaştırma uygulanmadı (σ = 0). Tablodaki küçük keskinlik "
       "düşüşü, parlaklık eşitlemenin kontrastı hafifçe azaltmasından kaynaklanıyor." if _sifir else ""))
with st.expander("Tek bir karede ön işlemenin bütün adımları"):
    st.image(str(o.GORSEL / "preprocessing_steps.jpg"),
             caption="Ham → renk dengesi → parlaklık eşitleme → keskinlik eşitleme → alt ortada ölçümde kullanılan gri "
                     "görüntü, sağ altta bina sınırlarını bulmada kullanılan bilateral filtreli görüntü.")
st.markdown("**Ön işlemenin ölçümlere etkisi.** Caddenin bütün karelerinde aynı ölçümler ön işlemeden önce ve "
            "sonra tekrarlandı:")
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
dk0, dk1 = kar["doku_karisikligi_on_islemesiz"], kar["doku_karisikligi_tam"]
gl0, gl1 = kar["gri_L_ham"], kar["gri_L_islenmis"]
_once, _sonra = dk0.idxmax(), dk1.idxmax()
_dok = (f"Ön işleme uygulanmadığında doku karışıklığında en yüksek değeri {SEMT[_once]} veriyor "
        f"({o.sayi(dk0[_once], 2, False)}; {SEMT[_sonra]} {o.sayi(dk0[_sonra], 2, False)}). Bu fark binalardan değil, "
        f"{SEMT[_once]} görüntüsünün daha keskin olmasından kaynaklanıyor. Görüntüler eşitlendiğinde sıralama değişiyor "
        f"ve {SEMT[_sonra]} öne geçiyor. " if _once != _sonra else "")
o.okuma(
    f"<b>Sonuç:</b> {_dok}Caddeler arasındaki parlaklık farkı da {o.sayi(gl0.max() - gl0.min(), 1, False)} birimden "
    f"{o.sayi(gl1.max() - gl1.min(), 1, False)} birime iniyor. Bu sayede caddeler arasında ölçülen farkın kameradan "
    "değil binalardan kaynaklanması sağlanıyor.")
with st.expander("Bilateral filtrenin seçilme nedeni"):
    st.image(str(o.GORSEL / "bilateral_comparison.jpg"))
    st.markdown("Filtre uygulanmadan elde edilen çatı maskesi delikli ve kumlu görünüyor (solda). Gauss filtresi "
                "gürültüyü gideriyor, ancak bina sınırlarını da yayarak yan yana binaları birleştiriyor (ortada). "
                "Bilateral filtre düz yüzeyleri yumuşatırken keskin sınırları koruyor; bu sayede maske dolu ve "
                "sınırlar net kalıyor (sağda).")

# --- Adım 3 ----------------------------------------------------------------
adim(3, "Bina tespiti")
st.markdown(
    "Ölçümlerin bina başına yapılabilmesi için görüntüdeki her binanın ayrı bir parça olarak belirlenmesi gerekiyordu. "
    "Bu nedenle ön işlenmiş görüntüye dört işlem uygulandı:\n\n"
    "1. **Renk eşikleme:** Pikseller rengine göre sınıflandırıldı. Turuncu tonlar kiremit çatı, belirgin yeşiller "
    "bitki (ExG indeksi), çok koyu pikseller gölge, kalan açık gri alanlar ise gri beton çatı (Otsu eşiği) olarak "
    "ayrıldı.\n"
    "2. **Çatı maskesi:** Kiremit ve gri çatı pikselleri tek bir siyah-beyaz maskede birleştirildi.\n"
    "3. **Morfolojik işlemler:** Açma işlemiyle tekil gürültü noktaları silindi, kapama işlemiyle çatıların içindeki "
    "boşluklar dolduruldu. 200 pikselden (yaklaşık 40 m²) küçük parçalar analizden çıkarıldı.\n"
    "4. **Kontur çıkarımı:** Kalan her parçanın dış sınırı belirlendi ve her parça bir **yapı lekesi** olarak "
    "tanımlandı.")
st.image(str(o.GORSEL / "detection_steps.jpg"),
         caption="Renk eşikleri (turuncu: kiremit, açık gri: gri çatı, yeşil: bitki, mavi: gölge) → ham çatı maskesi → "
                 "morfolojiden sonra → kontur (sarı) → cephe seçimi.")
st.markdown("**Her aşamada kalan parça sayısı** (caddenin bütün kareleri):")
st.dataframe(ucluk({
    "Ham görüntüye doğrudan eşik": kar["parca_islemesiz"].to_dict(),
    "Ön işleme sonrası, morfolojiden önce": kar["parca_morfolojisiz"].to_dict(),
    "Tam yöntem (morfoloji dahil): yapı lekesi": kar["leke_tam"].to_dict(),
}, tam).rename(columns={"": "Aşama"}), hide_index=True, width="stretch")
a, b = st.columns([3, 2])
a.image(str(o.GORSEL / "raw_detection.jpg"),
        caption="Aynı kare. Solda ham görüntüye doğrudan eşik: 266 parça. Sağda tam yöntem: 43 yapı lekesi.")
b.markdown(
    "Ham görüntüye doğrudan uygulanan eşik binlerce küçük ve anlamsız parça üretiyor; bu parçalarla bina başına ölçüm "
    "yapılamıyor. Ön işleme ve morfolojik işlemlerden sonra parçaların boyutu bina ölçeğine yaklaşıyor.\n\n"
    "**Sınırlılık:** Bitişik binalar görüntüde tek parça olarak göründüğü için birbirinden ayrılamıyor. Bu nedenle "
    "ölçüm birimi tek bina değil yapı lekesi. 500 m²'den büyük lekeler bitişik grup olarak işaretlendi.")

# --- Adım 4 ----------------------------------------------------------------
adim(4, "Cephe binası seçimi")
st.markdown(
    "Arka sokaklardaki binalar caddeyi değil mahallenin içini temsil ediyor. Caddelerin karşılaştırılabilmesi için "
    "yalnızca caddeye bakan ilk sıradaki binaların (cephe binalarının) ölçülmesi gerekiyordu. Bu nedenle:\n\n"
    "1. Kareler birbiriyle örtüştüğü için her leke yalnızca bir kareye atandı; böylece aynı bina iki kez sayılmadı.\n"
    "2. Cadde ekseni boyunca, yaklaşık her metrede bir, iki yana eksene dik ışınlar gönderildi.\n"
    "3. Bir ışının 30 m içinde ilk çarptığı leke **cephe binası** olarak seçildi. 30 m içinde hiçbir lekeye çarpmayan "
    "ışınlarda o noktada cephe binası olmadığı kabul edildi.")
a, b = st.columns(2)
a.image(str(o.GORSEL / "facade_rays.jpg"),
        caption="Yeşil ışın binaya çarptı, o bina cephe binası. Turuncu ışın 30 m içinde bina bulamadı. Gri sınırlı "
                "binalar arkada kaldı, ölçülmedi.")
b.image(str(o.GORSEL / f"{sec}_detection.jpg"),
        caption=f"{o.kisa(sec)}: yeşil ölçülen cephe binası, turuncu bitişik grup, gri ölçülmeyen lekeler. "
                "Gösterilen cadde Adım 1'deki seçimle değişir.")
st.markdown("**Her aşamada kalan leke sayısı:**")
st.dataframe(ucluk({
    "Bulunan yapı lekesi": kar["leke_tam"].to_dict(),
    "Tekrarlar çıkarıldıktan sonra": kar["leke_sayilan"].to_dict(),
    "Cephe binası (ölçüme giren)": kar["leke_cephe"].to_dict(),
}, tam).rename(columns={"": "Aşama"}), hide_index=True, width="stretch")
st.caption("Çağlayan'da cephe binası sayısının düşük olmasının nedeni, Yıldızhan Cd.'nin batı yakasının park alanı olması.")

# --- Adım 5 ----------------------------------------------------------------
adim(5, "Parametre ölçümü")
st.markdown(
    "Çarpıklık tek bir ölçüyle ifade edilemeyecek kadar çok yönlü bir özellik. Bu nedenle her cephe binasında, "
    "çarpıklığın farklı bir yönünü yakalayan beş parametre ölçüldü. İlk üçü binanın yerleşimini, yönünü ve şeklini; "
    "son ikisi çatı yüzeyini tanımlıyor.")
YONTEM = {
    "sikisiklik": "Mesafe dönüşümü: leke sınırından en yakın başka lekenin sınırına uzaklık.",
    "kenar_yogunlugu": "Canny kenar bulucu; leke içindeki kenar piksellerinin leke alanına oranı.",
    "yonelim_sapmasi": "Lekeyi saran en küçük dikdörtgenin açısı; karedeki baskın açıdan farkı (0–45°).",
    "doku_karisikligi": "GLCM kontrastı: yaklaşık 7 m'lik pencerelerde komşu piksellerin parlaklık farkı.",
    "sekil_duzeni": "Leke alanı ÷ lekeyi saran en küçük dikdörtgenin alanı.",
}
ort = o.ortancalar()
st.dataframe(pd.DataFrame([{
    "Parametre": o.ETIKET[p], "Ne ölçer": o.NE_OLCER[p], "Nasıl hesaplandı": YONTEM[p], "Birim": o.BIRIM[p],
    "Çarpıklık yönü": f"{o.YON[p]} daha çarpık",
    **{SEMT[s]: o.deger(p, ort.loc[s, p]) for s in SIRA}} for p in o.PARAM]),
    hide_index=True, width="stretch")
o.okuma(
    "<b>Tablonun okunuşu:</b> Son üç sütun, o caddedeki cephe binalarının ortanca değerini gösteriyor (binaların "
    "yarısı bu değerin altında, yarısı üstünde). Örneğin Karagümrük'te bir binanın en yakın komşusuna uzaklığının "
    f"ortancası {o.deger('sikisiklik', ort.loc['kar-01', 'sikisiklik'])}.<br>"
    "<b>Sorun:</b> Beş parametrenin birimi farklı (metre, yüzde, derece). Bu nedenle değerler doğrudan toplanarak tek "
    "bir skora dönüştürülemiyor. Bir sonraki adımda bu sorun z-skoruyla çözüldü.")

# --- Adım 6 ----------------------------------------------------------------
adim(6, "Skor hesaplama")
n_ref = rj["skor"]["n_leke"]
st.markdown(
    "Beş parametrenin tek bir skorda birleştirilebilmesi için önce ortak bir ölçeğe çevrilmesi gerekiyordu. Bu işlem "
    "üç aşamada yapıldı.\n\n"
    "**1. z-skoru (ortak birim).** Üç caddedeki bütün cephe binaları "
    f"({n_ref} bina) için her parametrenin ortalaması ve standart sapması hesaplandı. Her binanın değeri şu formülle "
    "dönüştürüldü:\n\n"
    "> z = (binanın değeri − ortalama) ÷ standart sapma\n\n"
    "Böylece her ölçü, ortalamadan kaç standart sapma uzakta olduğunu gösteren birimsiz bir sayıya dönüştü. Değeri "
    "küçüldükçe çarpıklığı artan parametrelerde (sıkışıklık, şekil düzeni) işaret ters çevrildi; böylece bütün "
    "parametrelerde **artı değer daha çarpık** anlamına geliyor.\n\n"
    "**2. Ağırlıklandırma.** Bazı parametreler birbirine benzer bilgi taşıyor (örneğin kenar yoğunluğu ve doku "
    "karışıklığı). Aynı bilginin iki kez sayılmaması için her parametreye, diğerleriyle örtüşme düzeyine göre bir "
    "ağırlık verildi; örtüşmesi yüksek olan parametrenin ağırlığı düşük tutuldu.\n\n"
    "**3. Bina ve cadde skoru.** Bir binanın beş z değerinin ağırlıklı ortalaması **bina skoru**, caddedeki bütün "
    "bina skorlarının ortalaması ise **cadde skoru** olarak tanımlandı. Skorun birimi standart sapma. Standart hata, "
    "bina skorlarının standart sapmasının √(bina sayısı) değerine bölünmesiyle hesaplandı.\n\n"
    "Bu sabitler (ortalamalar, standart sapmalar, ağırlıklar) bir kez hesaplanıp donduruldu. Yeni bir cadde analiz "
    "edildiğinde aynı sabitler kullanıldığı için üç caddenin sonucu değişmiyor.")

# Gerçek bir binayla örnek: Karagümrük'te beş parametresi de ölçülmüş, skoru cadde ortalamasına en yakın bina
b_all = o.skor_leke()
kb = b_all[(b_all.sokak_id == "kar-01")].dropna(subset=o.PARAM)
ornek = kb.iloc[(kb["skor"] - ref.loc["kar-01", "skor"]).abs().argsort().iloc[0]]
pr = rj["skor"]["parametreler"]
satir = []
for p in o.PARAM:
    z = pr[p]["yon"] * (ornek[p] - pr[p]["ort"]) / pr[p]["sapma"]
    satir.append({"Parametre": o.ETIKET[p], "Bu binada": o.deger(p, ornek[p]),
                  f"{n_ref} binanın ortalaması": o.deger(p, pr[p]["ort"]),
                  "Standart sapma": o.deger(p, pr[p]["sapma"]),
                  "z": o.sayi(z), "Ağırlık": f"%{100 * pr[p]['agirlik']:.0f}",
                  "Katkı (z × ağırlık)": o.sayi(z * pr[p]["agirlik"])})
with st.expander("Örnek: Karagümrük'teki bir binanın skor hesabı", expanded=True):
    st.dataframe(pd.DataFrame(satir), hide_index=True, width="stretch")
    zs = pr["sikisiklik"]["yon"] * (ornek["sikisiklik"] - pr["sikisiklik"]["ort"]) / pr["sikisiklik"]["sapma"]
    kisa_mi = ornek["sikisiklik"] < pr["sikisiklik"]["ort"]
    st.markdown(
        f"Katkıların toplamı bu binanın skorunu veriyor: **{o.sayi(ornek['skor'])} standart sapma**.\n\n"
        f"Örneğin bu binanın en yakın komşusuna uzaklığı {o.deger('sikisiklik', ornek['sikisiklik'])}; bu değer "
        f"ortalamanın ({o.deger('sikisiklik', pr['sikisiklik']['ort'])}) {'altında' if kisa_mi else 'üstünde'}. "
        + ("Kısa mesafe daha sıkışık, yani daha çarpık bir yerleşim anlamına geldiği için z değeri artı "
           if kisa_mi else "Uzun mesafe daha seyrek, yani daha az çarpık bir yerleşim anlamına geldiği için z değeri eksi ")
        + f"({o.sayi(zs)}).\n\n"
        f"Karagümrük'teki {int(ref.loc['kar-01', 'n'])} binanın skorlarının ortalaması caddenin skorunu veriyor: "
        f"**{o.sayi(ref.loc['kar-01', 'skor'])}**.")

# --- Adım 7 ----------------------------------------------------------------
adim(7, "Skor karşılaştırması")
st.markdown(
    "Son adımda üç caddenin skorları ve bu skorları oluşturan parametreler karşılaştırıldı. Amaç, caddeler arasındaki "
    "farkın hangi parametrelerden kaynaklandığını belirlemekti.")
_rs = ref["skor"].rank(ascending=False, method="min").astype(int)
st.dataframe(pd.DataFrame([{
    "Cadde": o.kisa(s), "Çarpıklık skoru": o.sayi(ref.loc[s, "skor"]),
    "Standart hata": o.sayi(ref.loc[s, "sh"], isaret=False), "Ölçülen cephe binası": int(ref.loc[s, "n"]),
    "Sıra (1 = en çarpık)": int(_rs[s])} for s in _sira]), hide_index=True, width="stretch")
pt = o.referans_parametre_tablosu()
st.markdown("**Parametrelere göre karşılaştırma:**")
st.altair_chart(o.katki_grafigi(pt), width="stretch")
o.okuma(
    "<b>Nasıl okunur:</b> Her satır bir parametreyi, her renk bir caddeyi gösterir. Sağa uzanan çubuk caddenin o "
    "parametrede ortalamadan daha çarpık, sola uzanan çubuk daha az çarpık olduğunu gösterir. İnce siyah çizgi "
    "± 1 standart hatadır.<br>"
    "<b>Yorum:</b> Karagümrük'ü öne çıkaran fark büyük ölçüde çatı yüzeyinden geliyor: kenar yoğunluğu ve doku "
    "karışıklığı en yüksek bu caddede. Karagümrük'te çatılar küçük ve kırma kiremitli; mahya, baca ve teras parçaları "
    "çok sayıda kenar üretiyor. Çağlayan bu iki parametrede en düşük değeri alıyor. Şekil düzeninde sıra tersine "
    "dönüyor: en dikdörtgen lekeler Karagümrük'te. Yönelim sapması ve sıkışıklıkta caddelerin değerleri birbirine "
    "yakın ve standart hataları geniş.")
with st.expander("Grafikteki sayılar"):
    st.dataframe(o.z_tablosu(pt), hide_index=True, width="stretch")
    st.caption("z ortalaması ± standart hata, birim: standart sapma. Artı = daha çarpık.")

st.page_link("views/new_street.py", label="Başka bir caddeyi aynı yöntemle analiz et →")
st.markdown(f'<div class="atif">{o.ATIF}</div>', unsafe_allow_html=True)
