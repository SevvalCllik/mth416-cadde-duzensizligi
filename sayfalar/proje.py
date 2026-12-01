"""Sayfa 1: projenin kendi üç caddesi."""
import pandas as pd
import streamlit as st

import ortak as o

o.stil()

st.caption("MTH 416 · Görsel Veri Analizine Giriş · Dönem projesi")
st.title("Uydu görüntüsünden cadde yapı dokusu düzensizliği")
st.markdown(
    "İstanbul'daki üç caddenin uydu görüntüsünü indirdik ve görüntüleri aynı ışık, renk ve keskinliğe "
    "getirdik. Binaları yalnızca klasik görüntü işlemeyle (eşik, morfoloji, kontur) bulduk. Caddeye bakan "
    "ilk sıra binalarda beş biçim parametresi ölçtük. Bu ölçüleri **z-skoruyla** ortak bir ölçeğe çevirip "
    "tek bir **düzensizlik skorunda** birleştirdik.")

st.page_link("sayfalar/yeni_cadde.py", label="Başka bir caddeyi analiz et →", icon="🛰️")

# --- Sonuç -----------------------------------------------------------------
st.header("Sonuç", divider="gray")
sk = o.skor_sokak().set_index("sokak_id")
zs = o.z_ozet().query("parametre == 'skor'").set_index("sokak_id")
kol = st.columns(3)
for k, sid in zip(kol, ["kar-01", "goz-01", "cag-01"]):
    c = o.CADDELER[sid]
    with k:
        o.kart(f'<span class="etiket" style="background:{o.RENK[sid]}"></span>'
               f'{int(sk.loc[sid, "sira"])}. {c["ad"]}',
               f'{o.sayi(sk.loc[sid, "skor_ortalama"])}',
               f'± {o.sayi(zs.loc[sid, "standart_hata"], isaret=False)} SH · {c["semt"]} · '
               f'{int(sk.loc[sid, "n_leke"])} bina')
st.write("")
st.altair_chart(o.skor_grafigi(o.referans_skor_tablosu()), width="stretch")
st.markdown(
    "- **Sıfır**, üç caddenin ortalamasıdır. Skor mutlak değil, göreli bir ölçüdür. Büyük skor daha düzensiz demektir.\n"
    "- Fevzipaşa Cd. en düzensiz, Yıldızhan Cd. en düzenli cephe dokusuna sahip. İkisi arasındaki fark "
    "(≈ 0,42) iki standart hatanın üzerinde. Göztepe ise iki caddeden de ayrışmıyor.\n"
    "- Herhangi bir cadde hesaptan çıkarıldığında sıralama değişmiyor.\n"
    "- Fark büyük ölçüde **çatı yüzeyi** parametrelerinden (kenar yoğunluğu, doku) geliyor. **Plan "
    "geometrisi** parametreleri (sıkışıklık, yönelim, şekil) caddeleri anlamlı biçimde ayırmıyor.")

with st.expander("📊 Parametre tablosu"):
    zt = o.z_ozet()
    ort = o.ortancalar()
    satir = []
    for p in o.PARAM:
        r = {"Parametre": o.ETIKET[p], "Birim": o.BIRIM[p]}
        for sid in o.CADDELER:
            z = zt[(zt.sokak_id == sid) & (zt.parametre == p)].iloc[0]
            r[f"{o.CADDELER[sid]['semt']} ortanca"] = round(float(ort.loc[sid, p]), 3)
            r[f"{o.CADDELER[sid]['semt']} z (± SH)"] = f"{o.sayi(z.z_ortalama)} ± {o.sayi(z.standart_hata, isaret=False)}"
        satir.append(r)
    st.dataframe(pd.DataFrame(satir), hide_index=True, width="stretch")
    st.caption("Ortanca parametrenin kendi birimindedir. z değerleri yöne göre işaretlidir: büyük z = daha "
               "düzensiz. İki caddenin z farkı standart hatalarının toplamından küçükse fark güvenilir değildir.")
    for p in o.PARAM:
        st.markdown(f"**{o.ETIKET[p]}:** {o.ACIKLAMA[p]}")

with st.expander("📈 Grafikler"):
    st.subheader("Parametrelere göre z-skoru")
    st.altair_chart(o.parametre_grafigi(o.referans_parametre_tablosu()), width="content")
    st.subheader("Bina düzeyinde skor dağılımı")
    st.caption("Her nokta bir cephe binası (yapı lekesi).")
    st.altair_chart(o.dagilim_grafigi(o.referans_dagilim()), width="stretch")

with st.expander("🖼️ İşlenmiş görüntüler"):
    sec = st.radio("Cadde", list(o.CADDELER), format_func=o.kisa, horizontal=True)
    a, b = st.columns(2)
    a.image(str(o.GORSEL / f"{sec}_eksenli.jpg"),
            caption="Uydu mozaiği. Sarı: cadde ekseni (OSM), camgöbeği: ±30 m cephe arama sınırı.")
    b.image(str(o.GORSEL / f"{sec}_tespit.jpg"),
            caption="Bina tespiti. Yeşil: ölçüme giren cephe binası, turuncu: bitişik grup (>500 m²), gri: diğer lekeler.")
    st.divider()
    st.markdown("**Görüntü işleme adımları**")
    for ad, yazi in [
        ("1_on_isleme_caddeler", "Üç caddenin ham görüntüsü (üstte) ve ön işlemeden sonraki hali (altta)."),
        ("2_on_isleme_adimlari", "Tek karede ön işleme: ham → renk dengesi → normalizasyon → ölçüm ve maske görüntüsü."),
        ("5_bilateral_neden", "Neden bilateral? Filtresiz maske delikli, Gauss'ta taşıyor, bilateral'de dolu ve sınırı net."),
        ("3_bina_tespiti_adimlari", "Bina tespiti: renk eşikleri → çatı maskesi → morfoloji → kontur → cephe seçimi."),
        ("4_islemesiz_tespit", "Ham görüntüye doğrudan eşik (solda) ve tam yöntem (sağda)."),
        ("6_cephe_isinlari", "Cephe seçimi: eksenden dik ışınlar; 30 m içinde ilk çarpılan leke cephe binasıdır.")]:
        st.image(str(o.GORSEL / f"{ad}.jpg"), caption=yazi)

# --- Veri ve yöntem -------------------------------------------------------
st.header("Veri", divider="gray")
st.dataframe(pd.DataFrame([{
    "Cadde": c["ad"], "Semt": c["semt"], "Uydu": c["uydu"], "Çekim": c["tarih"], "Kaynak çözünürlük": c["coz"],
    "Uzunluk (m)": c["uzunluk"], "Kare": c["kare"], "Cephe binası": c["bina"]} for c in o.CADDELER.values()]),
    hide_index=True, width="stretch")
st.caption("Kareler 512 × 512 piksel, 0,45 m/piksel ölçeğinde. Her karenin dört köşesi aynı uydu çekiminden geliyor.")

st.header("Yöntem", divider="gray")
st.dataframe(pd.DataFrame([
    ("1. Kare indirme", "Cadde ekseni OpenStreetMap'ten otomatik alınır. Eksenin iki yanındaki 50 m'lik şerit Esri'den kare kare indirilir.", "–"),
    ("2. Ön işleme", "Renk dengesi, gri yüzey normalizasyonu, caddeler arası keskinlik eşitleme (Gauss σ), medyan 3×3", "2, 4, 5"),
    ("3. Bina tespiti", "ExG ile bitki, V eşiğiyle gölge, ton eşiğiyle kiremit, Otsu ile gri çatı; açma-kapama ve kontur", "2, 4, 5, 6"),
    ("4. Cephe seçimi", "Eksenden iki yana dik ışınlar; 30 m içinde ilk çarpılan leke cephe binasıdır", "6"),
    ("5. Parametreler", "Sıkışıklık, kenar yoğunluğu (Canny), yönelim sapması, doku karışıklığı (GLCM), şekil düzeni", "6, 7"),
    ("6. Skor", "Bina düzeyinde z-skoru, korelasyona dayalı ağırlıklarla bileşik skor, cadde ortalaması", "8, 9"),
    ("7. Sağlamlık", "Bir cadde dışarıda bırakılarak sıralama kontrolü; bozuk ve farklı girdilerle 8 test", "–"),
], columns=["Adım", "Ne yapılıyor", "Hafta"]), hide_index=True, width="stretch")
st.caption("Yalnızca klasik görüntü işleme kullanıldı; makine öğrenmesi ya da CNN yok.")

with st.expander("Sınırlılıklar"):
    st.markdown(
        "- Eşik ve morfoloji bitişik binaları ayıramaz, bu yüzden ölçüm birimi bina değil **yapı lekesi**dir. "
        "Bitişik leke oranları: Göztepe %69, Çağlayan %65, Karagümrük %41.\n"
        "- Gri beton çatıların rengi asfalta ve kaldırıma yakındır; bunların bir kısmı bina sayılmış olabilir.\n"
        "- Üç cadde üç ayrı uydu çekiminden geliyor. Keskinlik eşitleme bu farkı yalnızca yaklaşık olarak giderir.\n"
        "- Yıldızhan Cd.'nin batı yakası park olduğu için Çağlayan değeri 17 binaya dayanıyor.\n"
        "- Göztepe'deki yüksek apartmanlar eğik çekildiği için çatıları zemindeki yerinden kaymış görünür.")

st.markdown(f'<div class="atif">{o.ATIF}</div>', unsafe_allow_html=True)
