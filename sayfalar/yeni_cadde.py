"""Sayfa 2: kullanıcının yazdığı yeni bir caddeyi analiz eder."""
import math
import tempfile
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st

import hat
import ortak as o

o.stil()


@st.cache_resource
def _onbellek() -> dict:
    """Aynı cadde ikinci kez sorulursa yeniden indirip hesaplamasın."""
    return {}


def _anahtar(ad: str, ilce: str) -> tuple:
    return (hat.ad_duzelt(ad).casefold(), ilce)


st.caption("MTH 416 · Dönem projesi")
st.title("Yeni cadde analizi")
st.markdown(
    "İstanbul'dan bir cadde yazın. Site projede üç caddeye uygulanan adımların aynısını uygular: "
    "ekseni OpenStreetMap'ten alır, uydu karelerini Esri'den indirir, cephe binalarını bulur ve beş "
    "parametreyi ölçer. Skor, üç caddeden kurulup **dondurulmuş** ölçekle hesaplanır. Bu yüzden yeni "
    "cadde, üç caddenin sonuçlarını değiştirmez.")

with st.form("arama"):
    a, b = st.columns([3, 2])
    ad = a.text_input("Cadde adı", placeholder="ör. Moda Caddesi")
    ilce = b.selectbox("İlçe", hat.ILCELER, index=None, placeholder="İlçe seçin")
    gonder = st.form_submit_button("Analiz et", type="primary", width="stretch")
st.caption("Uzun caddelerde caddenin ilk 700 m'si analiz edilir (kuzey-güney uzanan yolda kuzey ucundan, "
           "doğu-batı uzanan yolda batı ucundan). Bir analiz yaklaşık 1–2 dakika sürer.")

if gonder:
    if not ad.strip() or not ilce:
        st.warning("Cadde adını yazın ve ilçeyi seçin.")
    else:
        key = _anahtar(ad, ilce)
        ob = _onbellek()
        if key not in ob:
            cubuk = st.progress(0.0, text="Başlıyor…")
            try:
                with tempfile.TemporaryDirectory() as d:
                    ob[key] = hat.yeni_cadde(ad, ilce, Path(d),
                                             lambda m, p: cubuk.progress(min(p, 1.0), text=m))
            except hat.AnalizHatasi as e:
                cubuk.empty()
                st.error(str(e))
                with st.spinner("Benzer adlar aranıyor…"):
                    oner = hat.oneriler(hat.ad_duzelt(ad), ilce)
                if oner:
                    st.info("Bu ilçede benzer adlı yollar: " + ", ".join(f"**{x}**" for x in oner))
                st.stop()
            except Exception as e:  # beklenmeyen hata: kullanıcıya sade mesaj
                cubuk.empty()
                st.error(f"Analiz sırasında beklenmeyen bir hata oluştu: {type(e).__name__}: {e}")
                st.stop()
            cubuk.empty()
        st.session_state["son"] = key

oz = _onbellek().get(st.session_state.get("son"))
if not oz:
    st.stop()

# ---------------------------------------------------------------------------
# Sonuç
# ---------------------------------------------------------------------------
st.header(f"{oz['ad']}, {oz['ilce']}", divider="gray")

if oz["bulanik_red"]:
    st.error(f"Bu caddenin uydu görüntüsü çok bulanık (keskinlik {oz['keskinlik']:.0f}, hedefin "
             f"%{100 * oz['keskinlik_oran']:.0f}'i). Hedefin %85'inin altındaki görüntüler projedeki kurala "
             "göre analiz edilmez, çünkü bulanık görüntü keskinleştirilemez.")
    st.stop()
if oz["skor"] is None:
    neden = "; ".join(sorted(set(oz.get("diger_nedenler", [])))) or "cephe binası bulunamadı"
    st.error(f"Bu cadde için skor hesaplanamadı ({neden}).")
    st.stop()

ref = o.referans_skor_tablosu()
yeni = {"cadde": f"{oz['ad']} (yeni)", "sid": "yeni", "skor": oz["skor"], "sh": oz.get("skor_sh"),
        "n": oz["n_bina"]}
hepsi = pd.concat([ref, pd.DataFrame([yeni])], ignore_index=True)
hepsi["sira"] = hepsi["skor"].rank(ascending=False, method="min").astype(int)
sira = int(hepsi.loc[hepsi.sid == "yeni", "sira"].iloc[0])

k1, k2 = st.columns([1, 1])
with k1:
    o.kart('<span class="etiket" style="background:#eda100"></span>Bileşik düzensizlik skoru',
           o.sayi(oz["skor"]),
           f"± {o.sayi(oz.get('skor_sh'), isaret=False)} standart hata · {oz['n_bina']} cephe binası")
with k2:
    o.kart("Dört cadde arasında sıra", f"{sira}. / 4",
           "1 = en düzensiz, 4 = en düzenli")

for u in oz["uyarilar"]:
    if "gölge" in u:
        continue
    st.warning(u, icon="⚠️")

st.write("")
st.altair_chart(o.skor_grafigi(hepsi), width="stretch")

# Üç caddeyle karşılaştırma: projedeki kural (fark < SH toplamı ise "fark yok")
satirlar = []
for r in ref.itertuples():
    fark = oz["skor"] - r.skor
    esik = (oz.get("skor_sh") or 0) + r.sh
    if math.isfinite(esik) and abs(fark) < esik:
        hukum = "güvenilir bir fark yok"
    else:
        hukum = "yeni cadde **daha düzensiz**" if fark > 0 else "yeni cadde **daha düzenli**"
    satirlar.append(f"- {r.cadde} ile karşılaştırma: {hukum} (fark {o.sayi(fark)}, SH toplamı "
                    f"{o.sayi(esik, isaret=False)})")
st.markdown("\n".join(satirlar))
st.caption("Kural: iki caddenin skor farkı, standart hatalarının toplamından küçükse fark güvenilir sayılmaz.")

with st.expander("ℹ️ Veri bilgisi"):
    bilgi = {
        "OSM'deki ad": oz["ad"],
        "Analiz edilen uzunluk": f"{oz['eksen']['uzunluk_m']} m (caddenin tamamı {oz['eksen']['toplam_m']} m)",
        "Kare": f"{oz['n_kare']} kare (512 × 512 piksel, 0,45 m/piksel)",
        "Dikiş nedeniyle atılan kare": oz["n_dikis"],
        "Uydu / çekim tarihi": f"{', '.join(oz.get('uydu', [])) or '–'} / {', '.join(oz.get('tarih', [])) or '–'}",
        "Kaynak çözünürlük": ", ".join(f"{x} m" for x in oz.get("kaynak_coz", [])) or "–",
        "Keskinlik (hedef 677)": f"{oz['keskinlik']:.0f} (hedefin %{100 * oz['keskinlik_oran']:.0f}'i)",
        "Keskinlik eşitleme (Gauss σ)": o.sayi(oz['sigma'], isaret=False),
        "Cephe binası / bitişik grup": f"{oz['n_bina']} / {oz['n_bitisik']}",
    }
    st.dataframe(pd.DataFrame(bilgi.items(), columns=["", "Değer"]).astype(str), hide_index=True,
                 width="stretch")
    for u in oz["uyarilar"]:
        if "gölge" in u:
            st.caption(u)

with st.expander("📊 Parametre tablosu"):
    zt = o.z_ozet()
    ort = o.ortancalar()
    pt = oz["parametreler"].set_index("parametre")
    satir = []
    for p in o.PARAM:
        r = {"Parametre": o.ETIKET[p], "Birim": o.BIRIM[p], "n": int(pt.loc[p, "n"]),
             "Ortanca": round(float(pt.loc[p, "ortanca"]), 3) if pd.notna(pt.loc[p, "ortanca"]) else None,
             "z (± SH)": f"{o.sayi(pt.loc[p, 'z_ortalama'])} ± {o.sayi(pt.loc[p, 'standart_hata'], isaret=False)}"}
        for sid in o.CADDELER:
            z = zt[(zt.sokak_id == sid) & (zt.parametre == p)].iloc[0]
            r[f"{o.CADDELER[sid]['semt']} z"] = o.sayi(z.z_ortalama)
        satir.append(r)
    st.dataframe(pd.DataFrame(satir), hide_index=True, width="stretch")
    st.caption("Ortanca, yeni caddenin kendi birimindeki değeridir. z değerleri yöne göre işaretlidir: "
               "büyük z = daha düzensiz. Sağdaki üç sütun projedeki caddelerin z ortalamalarıdır.")
    for p in o.PARAM:
        st.markdown(f"**{o.ETIKET[p]}:** {o.ACIKLAMA[p]}")

with st.expander("📈 Grafikler"):
    pt = oz["parametreler"]
    yeni_p = pd.DataFrame([{"cadde": yeni["cadde"], "sid": "yeni", "parametre": r.parametre,
                            "z": r.z_ortalama, "sh": r.standart_hata, "n": r.n} for r in pt.itertuples()]
                          + [{"cadde": yeni["cadde"], "sid": "yeni", "parametre": "skor", "z": oz["skor"],
                              "sh": oz.get("skor_sh"), "n": oz["n_bina"]}])
    st.subheader("Parametrelere göre z-skoru")
    st.altair_chart(o.parametre_grafigi(pd.concat([o.referans_parametre_tablosu(), yeni_p])),
                    width="content")
    st.subheader("Bina düzeyinde skor dağılımı")
    st.caption("Her nokta bir cephe binası (yapı lekesi).")
    yb = oz["binalar"]
    yeni_d = pd.DataFrame({"cadde": yeni["cadde"], "sid": "yeni", "skor": yb["skor"].values})
    st.altair_chart(o.dagilim_grafigi(pd.concat([o.referans_dagilim(), yeni_d])), width="stretch")

with st.expander("🖼️ İşlenmiş görüntüler"):
    g = oz["goruntuler"]
    st.markdown("**Haritada analiz edilen bölüm**")
    tum = oz["eksen"]["tum_cizgi"]
    sec = oz["eksen"]["cizgi"]
    orta = sec[len(sec) // 2]
    st.pydeck_chart(pdk.Deck(
        layers=[pdk.Layer("PathLayer", [{"yol": tum}], get_path="yol", get_color=[150, 150, 150],
                          width_min_pixels=3),
                pdk.Layer("PathLayer", [{"yol": sec}], get_path="yol", get_color=[237, 161, 0],
                          width_min_pixels=6)],
        initial_view_state=pdk.ViewState(longitude=orta[0], latitude=orta[1], zoom=14.5),
        map_style="light"), height=320)
    st.caption("Sarı: analiz edilen 700 m. Gri: caddenin geri kalanı.")
    a, b = st.columns(2)
    if "ham" in g:
        a.image(g["ham"], caption="Uydu mozaiği. Sarı: cadde ekseni (OSM), camgöbeği: ±30 m cephe arama sınırı.")
    if "tespit" in g:
        b.image(g["tespit"], caption="Bina tespiti. Yeşil: ölçüme giren cephe binası, turuncu: bitişik grup "
                                     "(>500 m²), gri çizgi: diğer lekeler. Soluk kare: dışarıda bırakılan kare.")
    ad_ = oz["adimlar"]
    if ad_:
        st.divider()
        st.markdown(f"**Adım adım: {ad_['kare_id']} karesi** (keskinlik eşitleme σ = {o.sayi(ad_['sigma'], isaret=False)})")
        adlar = [k for k in ad_ if k not in ("kare_id", "sigma")]
        for i in range(0, len(adlar), 4):
            kol = st.columns(4)
            for k, ad_k in zip(kol, adlar[i:i + 4]):
                k.image(ad_[ad_k], caption=ad_k, width="stretch")
        st.caption("Renk eşiklerinde turuncu: kiremit, açık gri: gri çatı, yeşil: bitki, mavi: gölge.")

st.markdown(f'<div class="atif">{o.ATIF}</div>', unsafe_allow_html=True)
