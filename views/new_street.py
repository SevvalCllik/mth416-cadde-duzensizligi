"""Sayfa 2: kullanıcının yazdığı yeni bir caddeyi analiz eder."""
import math
import re
import tempfile
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st

import pipeline as hat
import shared as o

o.stil()


@st.cache_resource
def _onbellek() -> dict:
    """Aynı cadde ikinci kez sorulursa yeniden indirip hesaplamasın."""
    return {}


def _tarih(t: str) -> str:
    """5/21/2025 -> 21.05.2025 (başka biçimleri olduğu gibi bırakır)."""
    p = t.split("/")
    return f"{int(p[1]):02d}.{int(p[0]):02d}.{p[2]}" if len(p) == 3 and all(x.isdigit() for x in p) else t


def _anahtar(ad: str, ilce: str) -> tuple:
    # uzunluk sınırı da anahtarda: sınır değişirse eski sonuç kullanılmaz
    return (hat.ad_duzelt(ad).casefold(), ilce, hat.UZUNLUK_M)


st.caption("MTH 416 · Dönem projesi")
st.title("Yeni cadde analizi")
st.markdown(
    "İstanbul'dan bir ilçe ve o ilçeden bir cadde seçin. Site, projedeki üç caddeye uygulanan adımların aynısını uygular:\n"
    "1. Caddenin konumunu OpenStreetMap'ten bulur ve uydu görüntüsünü (Esri, 0,45 m/piksel) kendisi indirir.\n"
    "2. Görüntüyü işler, caddeye bakan binaları bulur ve beş özelliği ölçer.\n"
    "3. Skoru, projedeki üç caddeyle **aynı ölçekte** hesaplar. Yeni cadde üç caddenin sonuçlarını değiştirmez.")

ANA_YOL = re.compile(r"\b(cadde|caddesi|cd\.?|bulvar|bulvarı|blv\.?)(?=\s|$)", re.I)


@st.cache_data
def _yollar(ilce: str, hepsi: bool) -> list:
    adlar = hat.ilce_yol_adlari(ilce)
    return adlar if hepsi else [x for x in adlar if ANA_YOL.search(x)]


a, b = st.columns([2, 3])
ilce = a.selectbox("1. İlçe", hat.ILCELER, index=None, placeholder="İlçe seçin")
tur = b.radio("Listede gösterilecek yollar", ["Caddeler ve bulvarlar", "Bütün yollar (sokaklar dahil)"],
              horizontal=True, disabled=ilce is None,
              help="Kısa sokaklarda az bina bulunur ve sonuç güvenilmez olur. Proje caddeler üzerine kurulu.")
secenek = _yollar(ilce, tur.startswith("Bütün")) if ilce else []
if ilce and not secenek and not hat.ilce_yol_adlari(ilce):
    ad = st.text_input("2. Cadde adı", placeholder="ör. Moda Caddesi",
                       help="Bu ilçenin yol listesi bilgisayarda yok; adı yazın.")
else:
    ad = st.selectbox(
        "2. Cadde", secenek, index=None, disabled=ilce is None,
        placeholder=(f"{ilce} ilçesinde {len(secenek)} seçenek: listeden seçin ya da yazarak arayın"
                     if ilce else "Önce ilçe seçin"))
gonder = st.button("Analiz et", type="primary", width="stretch", disabled=not (ilce and ad))
st.caption(f"Uzun caddelerde caddenin ilk {hat.UZUNLUK_M} m'si analiz edilir (kuzey-güney uzanan yolda kuzey ucundan, "
           "doğu-batı uzanan yolda batı ucundan). Bir analiz yaklaşık 1,5–2,5 dakika sürer.")

if gonder:
    if not ad or not ad.strip() or not ilce:
        st.warning("İlçeyi ve caddeyi seçin.")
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
    o.kart('<span class="etiket" style="background:#eda100"></span>Düzensizlik skoru',
           o.sayi(oz["skor"]), o.SKOR_BIRIM,
           f"Standart hata ± {o.sayi(oz.get('skor_sh'), isaret=False)}<br>{oz['n_bina']} cephe binası ölçüldü")
with k2:
    o.kart("Dört cadde arasındaki sırası", f"{sira}.", "/ 4",
           "1 = en düzensiz, 4 = en düzenli<br>Projedeki üç caddeyle birlikte")

for u in oz["uyarilar"]:
    if "gölge" in u:
        continue
    st.warning(u)

st.write("")
st.subheader("Projedeki üç caddeyle karşılaştırma")
st.altair_chart(o.skor_grafigi(hepsi), width="content")
o.okuma(
    "<b>Nasıl okunur:</b> Ortadaki siyah çizgi (0) projedeki üç caddenin ortalamasıdır. Çubuk sağa uzanıyorsa cadde "
    "ortalamadan daha düzensiz, sola uzanıyorsa daha düzenli.<br>"
    "<b>Sağdaki yazı:</b> Skor, ortalamadan standart hatasından daha uzaksa yönü yazılır; değilse \"ortalamaya yakın\" denir.<br>"
    "<b>Birim:</b> standart sapma. Örneğin +0,30, bu caddedeki binaların üç caddenin ortalamasından 0,30 standart "
    "sapma daha düzensiz olduğu anlamına gelir.")

# Üç caddeyle karşılaştırma: fark güven sınırından küçükse "fark yok"
satirlar = []
for r in ref.itertuples():
    fark = oz["skor"] - r.skor
    esik = o.fark_esigi(oz.get("skor_sh"), r.sh)
    hukum = o.fark_hukmu(oz["skor"], oz.get("skor_sh"), r.skor, r.sh)
    if hukum == "fark yok":
        metin = f"güvenilir bir fark yok (fark {o.sayi(abs(fark), isaret=False)} < güven sınırı {o.sayi(esik, isaret=False)})"
    else:
        metin = f"yeni cadde **{hukum}** (fark {o.sayi(abs(fark), isaret=False)} > güven sınırı {o.sayi(esik, isaret=False)})"
    satirlar.append(f"- {r.cadde}: {metin}")
st.markdown("**Ne gösteriyor?**")
st.markdown("\n".join(satirlar))
st.caption("Kural: iki caddenin skor farkı güven sınırından (farkın standart hatasının iki katı) küçükse fark güvenilir sayılmaz.")

with st.expander("Veri bilgisi"):
    bilgi = {
        "OpenStreetMap'teki adı": oz["ad"],
        "Analiz edilen uzunluk": f"{oz['eksen']['uzunluk_m']} m (caddenin tamamı {oz['eksen']['toplam_m']} m)",
        "Kare sayısı": f"{oz['n_kare']} kare (her biri 512 × 512 piksel, bir piksel 0,45 m)",
        "Dikiş nedeniyle atılan kare": f"{oz['n_dikis']} kare",
        "Uydu / çekim tarihi": f"{', '.join(oz.get('uydu', [])) or '–'} / {', '.join(_tarih(t) for t in oz.get('tarih', [])) or '–'}",
        "Görüntü çözünürlüğü": ", ".join(f"{x} m".replace(".", ",") for x in oz.get("kaynak_coz", [])) or "–",
        "Keskinlik": f"{oz['keskinlik']:.0f} (hedef {oz['keskinlik_hedef']:.0f}; hedefin %{100 * oz['keskinlik_oran']:.0f}'i)",
        "Keskinlik eşitleme (Gauss σ, piksel)": o.sayi(oz['sigma'], isaret=False),
        "Cephe binası / bitişik grup": f"{oz['n_bina']} / {oz['n_bitisik']}",
    }
    st.dataframe(pd.DataFrame(bilgi.items(), columns=["Bilgi", "Değer"]).astype(str), hide_index=True,
                 width="stretch")
    for u in oz["uyarilar"]:
        if "gölge" in u:
            st.caption(u)

pt = oz["parametreler"]
yeni_p = pd.DataFrame([{"cadde": yeni["cadde"], "sid": "yeni", "parametre": r.parametre,
                        "z": r.z_ortalama, "sh": r.standart_hata, "n": r.n} for r in pt.itertuples()])
tum_p = pd.concat([o.referans_parametre_tablosu(), yeni_p], ignore_index=True)

with st.expander("Parametre tablosu"):
    st.markdown("**Ortanca değerler** (her parametre kendi biriminde)")
    ort = o.ortancalar()
    degerler = {"Yeni cadde": pt.set_index("parametre")["ortanca"].to_dict()}
    degerler.update({o.CADDELER[s]["semt"]: ort.loc[s].to_dict() for s in o.CADDELER})
    st.dataframe(o.deger_tablosu(degerler), hide_index=True, width="stretch")
    st.markdown("**z-skorları** (± standart hata, birim: standart sapma; artı = daha düzensiz)")
    st.dataframe(o.z_tablosu(tum_p), hide_index=True, width="stretch")
    st.markdown("**Parametreler ne ölçüyor?**")
    st.dataframe(o.parametre_tanim_tablosu(), hide_index=True, width="stretch")

with st.expander("Farkı hangi özellik yarattı?"):
    st.altair_chart(o.katki_grafigi(tum_p), width="stretch")
    o.okuma(
        "<b>Nasıl okunur:</b> Her satır bir özellik, her renk bir cadde. Çubuk sağa uzanıyorsa cadde o "
        "özellikte ortalamadan daha düzensiz, sola uzanıyorsa daha düzenli. İnce siyah çizgi ± 1 standart hata.")

with st.expander("İşlenmiş görüntüler"):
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
    st.caption(f"Sarı: analiz edilen {oz['eksen']['uzunluk_m']} m. Gri: caddenin geri kalanı.")
    a, b = st.columns(2)
    if "ham" in g:
        a.image(g["ham"], caption="Uydu görüntüsü. Sarı: cadde ekseni, camgöbeği: binaların arandığı ±30 m'lik şerit.")
    if "tespit" in g:
        b.image(g["tespit"], caption="Bulunan binalar. Yeşil: ölçülen cephe binası, turuncu: bitişik bina grubu "
                                     "(500 m² üstü), gri çizgi: ölçüme girmeyen diğer binalar. Soluk kare: dışarıda bırakılan kare.")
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
