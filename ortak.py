"""Sayfaların ortak verisi ve grafikleri."""
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

KOK = Path(__file__).resolve().parent
VERI = KOK / "veri"
GORSEL = VERI / "gorseller"

PARAM = ["sikisiklik", "kenar_yogunlugu", "yonelim_sapmasi", "doku_karisikligi", "sekil_duzeni"]
ETIKET = {"sikisiklik": "Sıkışıklık", "kenar_yogunlugu": "Kenar yoğunluğu",
          "yonelim_sapmasi": "Yönelim sapması", "doku_karisikligi": "Doku karışıklığı",
          "sekil_duzeni": "Şekil düzeni", "skor": "Bileşik skor"}
BIRIM = {"sikisiklik": "m", "kenar_yogunlugu": "oran", "yonelim_sapmasi": "°",
         "doku_karisikligi": "GLCM kontrastı", "sekil_duzeni": "0–1"}
ACIKLAMA = {
    "sikisiklik": "En yakın komşu binaya mesafe. Kısaldıkça düzensiz sayılır.",
    "kenar_yogunlugu": "Çatı içindeki Canny kenar piksellerinin oranı. Arttıkça düzensiz.",
    "yonelim_sapmasi": "Binanın, karedeki baskın bina yönünden sapması. Arttıkça düzensiz.",
    "doku_karisikligi": "~7 m'lik pencerelerde GLCM kontrastı. Arttıkça düzensiz.",
    "sekil_duzeni": "Dikdörtgensellik (1 = tam dikdörtgen). Düştükçe düzensiz."}

CADDELER = {
    "kar-01": {"ad": "Fevzipaşa Cd.", "semt": "Karagümrük", "ilce": "Fatih", "uydu": "LG04",
               "tarih": "20.05.2025", "coz": "0,34 m", "uzunluk": 700, "kare": 8, "bina": 39},
    "goz-01": {"ad": "Tütüncü Mehmet Efendi Cd.", "semt": "Göztepe", "ilce": "Kadıköy", "uydu": "WV03",
               "tarih": "21.05.2025", "coz": "0,31 m", "uzunluk": 700, "kare": 9, "bina": 29},
    "cag-01": {"ad": "Yıldızhan Cd.", "semt": "Çağlayan", "ilce": "Kağıthane", "uydu": "LG03",
               "tarih": "21.05.2025", "coz": "0,34 m", "uzunluk": 562, "kare": 8, "bina": 17},
}
# Doğrulanmış kategorik sıra (dataviz paleti): 1 mavi, 2 turuncu, 3 su yeşili, 4 sarı
RENK = {"kar-01": "#2a78d6", "goz-01": "#eb6834", "cag-01": "#1baf7a", "yeni": "#eda100"}
ATIF = ("Görüntü: Esri World Imagery (Esri, Vantor, Earthstar Geographics ve GIS Kullanıcı Topluluğu). "
        "Yol geometrisi: © OpenStreetMap katkıcıları.")


def kisa(sid: str) -> str:
    c = CADDELER[sid]
    return f"{c['ad']} ({c['semt']})"


@st.cache_data
def skor_sokak() -> pd.DataFrame:
    return pd.read_csv(VERI / "skor_sokak.csv")


@st.cache_data
def z_ozet() -> pd.DataFrame:
    return pd.read_csv(VERI / "z_skor_ozet.csv")


@st.cache_data
def skor_leke() -> pd.DataFrame:
    b = pd.read_csv(VERI / "skor_leke.csv")
    return b[b["olcume_giren"].astype(bool)].dropna(subset=["skor"])


@st.cache_data
def ortancalar() -> pd.DataFrame:
    b = skor_leke()
    return b.groupby("sokak_id")[PARAM].median()


def stil():
    st.markdown("""
    <style>
      .block-container {max-width: 1100px; padding-top: 3.6rem;}
      .skor-kart {border: 1px solid #e4e3df; border-radius: 14px; padding: 1.1rem 1.3rem;
                  background: #fcfcfb;}
      .skor-kart .baslik {font-size: .85rem; color: #52514e; margin-bottom: .2rem;}
      .skor-kart .deger {font-size: 2.4rem; font-weight: 650; line-height: 1.1; color: #0b0b0b;}
      .skor-kart .alt {font-size: .9rem; color: #52514e; margin-top: .25rem;}
      .etiket {display:inline-block; width:.7rem; height:.7rem; border-radius:3px; margin-right:.35rem;
               vertical-align: middle;}
      .atif {font-size: .78rem; color: #6b6a66; margin-top: 2rem;}
    </style>""", unsafe_allow_html=True)


def kart(baslik: str, deger: str, alt: str = ""):
    st.markdown(f'<div class="skor-kart"><div class="baslik">{baslik}</div>'
                f'<div class="deger">{deger}</div><div class="alt">{alt}</div></div>',
                unsafe_allow_html=True)


def sayi(x: float, basamak: int = 2, isaret: bool = True) -> str:
    if x is None or not np.isfinite(x):
        return "–"
    s = f"{x:+.{basamak}f}" if isaret else f"{x:.{basamak}f}"
    return s.replace(".", ",").replace("-", "−")


# --------------------------------------------------------------------------
# Grafikler (Altair): ince işaretler, sıfır çizgisi, hover ipucu, doğrudan etiket
# --------------------------------------------------------------------------
TR_SAYI = "replace(replace(format(datum.value, '.2~f'), '.', ','), '-', '−')"


def _temel(ch):
    return (ch.configure_view(strokeWidth=0)
              .configure_axis(labelColor="#52514e", titleColor="#52514e", gridColor="#e4e3df",
                              domainColor="#c3c2b7", tickColor="#c3c2b7", labelFontSize=12,
                              titleFontSize=12, titleFontWeight="normal")
              .configure_axisX(labelExpr=TR_SAYI)
              .configure_legend(labelColor="#52514e", titleColor="#52514e", labelFontSize=12,
                                orient="top", title=None, labelLimit=320, columns=2))


def skor_grafigi(df: pd.DataFrame):
    """df: cadde, sid, skor, sh, n. Ort ± SH, yatay; sıfır = üç caddenin ortalaması."""
    d = df.copy()
    d["alt"] = d["skor"] - d["sh"].fillna(0)
    d["ust"] = d["skor"] + d["sh"].fillna(0)
    d["skor_yazi"] = d["skor"].map(lambda v: sayi(v))
    d["sh_yazi"] = d["sh"].map(lambda v: sayi(v, isaret=False))
    sira = d.sort_values("skor", ascending=False)["cadde"].tolist()
    renk = alt.Scale(domain=d["cadde"].tolist(), range=[RENK[s] for s in d["sid"]])
    y = alt.Y("cadde:N", sort=sira, title=None, axis=alt.Axis(labelLimit=320))
    ipucu = [alt.Tooltip("cadde:N", title="Cadde"), alt.Tooltip("skor_yazi:N", title="Skor"),
             alt.Tooltip("sh_yazi:N", title="Standart hata"), alt.Tooltip("n:Q", title="Cephe binası")]
    sifir = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#8a8984", strokeDash=[4, 3]).encode(x="x:Q")
    hata = alt.Chart(d).mark_rule(strokeWidth=2).encode(
        y=y, x=alt.X("alt:Q", title="Bileşik düzensizlik skoru (ort. ± SH)  →  daha düzensiz"),
        x2="ust:Q", color=alt.Color("cadde:N", scale=renk, legend=None), tooltip=ipucu)
    nokta = alt.Chart(d).mark_circle(size=170, opacity=1, stroke="#fcfcfb", strokeWidth=2).encode(
        y=y, x="skor:Q", color=alt.Color("cadde:N", scale=renk, legend=None), tooltip=ipucu)
    yazi = alt.Chart(d).mark_text(dy=-14, fontSize=12, color="#0b0b0b").encode(
        y=y, x="skor:Q", text="skor_yazi:N")
    return _temel(alt.layer(sifir, hata, nokta, yazi).properties(height=56 * len(d) + 40))


def parametre_grafigi(df: pd.DataFrame):
    """df: cadde, sid, parametre, z, sh. Parametre başına küçük çoklu (aynı x ölçeği)."""
    d = df.copy()
    d["Parametre"] = d["parametre"].map(ETIKET)
    d["alt"] = d["z"] - d["sh"].fillna(0)
    d["ust"] = d["z"] + d["sh"].fillna(0)
    d["z_yazi"] = d["z"].map(lambda v: sayi(v))
    d["sh_yazi"] = d["sh"].map(lambda v: sayi(v, isaret=False))
    caddeler = list(dict.fromkeys(d["cadde"]))
    sidler = list(dict.fromkeys(d["sid"]))
    renk = alt.Scale(domain=caddeler, range=[RENK[s] for s in sidler])
    y = alt.Y("cadde:N", sort=caddeler, title=None, axis=None)
    ipucu = [alt.Tooltip("Parametre:N"), alt.Tooltip("cadde:N", title="Cadde"),
             alt.Tooltip("z_yazi:N", title="z ortalaması"), alt.Tooltip("sh_yazi:N", title="Standart hata"),
             alt.Tooltip("n:Q", title="n")]
    sifir = alt.Chart().mark_rule(color="#8a8984", strokeDash=[4, 3]).encode(x=alt.datum(0))
    hata = alt.Chart().mark_rule(strokeWidth=2).encode(
        y=y, x=alt.X("alt:Q", title="z (ort. ± SH)  →  daha düzensiz"), x2="ust:Q",
        color=alt.Color("cadde:N", scale=renk, title=None), tooltip=ipucu)
    nokta = alt.Chart().mark_circle(size=110, opacity=1, stroke="#fcfcfb", strokeWidth=2).encode(
        y=y, x="z:Q", color=alt.Color("cadde:N", scale=renk, title=None), tooltip=ipucu)
    ch = alt.layer(sifir, hata, nokta, data=d).properties(height=26 * len(caddeler) + 10, width=520).facet(
        row=alt.Row("Parametre:N", sort=[ETIKET[p] for p in PARAM + ["skor"]],
                    header=alt.Header(labelAngle=0, labelAlign="left", labelAnchor="start", labelFontSize=12,
                                      labelFontWeight="bold", labelColor="#0b0b0b", title=None,
                                      labelOrient="top", labelPadding=2)),
        spacing=6)
    return _temel(ch)


def dagilim_grafigi(df: pd.DataFrame):
    """df: cadde, sid, skor (bina düzeyi). Kutu + noktalar."""
    caddeler = list(dict.fromkeys(df["cadde"]))
    sidler = list(dict.fromkeys(df["sid"]))
    renk = alt.Scale(domain=caddeler, range=[RENK[s] for s in sidler])
    y = alt.Y("cadde:N", sort=caddeler, title=None, axis=alt.Axis(labelLimit=320))
    kutu = alt.Chart(df).mark_boxplot(extent=1.5, size=22, opacity=0.35, outliers=False,
                                      median={"color": "#0b0b0b"}).encode(
        y=y, x=alt.X("skor:Q", title="Bina düzeyinde bileşik skor  →  daha düzensiz"),
        color=alt.Color("cadde:N", scale=renk, legend=None))
    nokta = alt.Chart(df).mark_circle(size=40, opacity=0.8).encode(
        y=y, yOffset=alt.YOffset("jitter:Q"), x="skor:Q",
        color=alt.Color("cadde:N", scale=renk, legend=None),
        tooltip=[alt.Tooltip("cadde:N", title="Cadde"), alt.Tooltip("skor:Q", title="Skor", format="+.2f")]
    ).transform_calculate(jitter="(random() - 0.5) * 18")
    sifir = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#8a8984", strokeDash=[4, 3]).encode(x="x:Q")
    return _temel(alt.layer(sifir, kutu, nokta).properties(height=62 * len(caddeler)))


def referans_skor_tablosu() -> pd.DataFrame:
    """Üç caddenin skor tablosu (grafikler için)."""
    z = z_ozet()
    z = z[z["parametre"] == "skor"].set_index("sokak_id")
    s = skor_sokak().set_index("sokak_id")
    return pd.DataFrame([{"cadde": kisa(sid), "sid": sid, "skor": s.loc[sid, "skor_ortalama"],
                          "sh": z.loc[sid, "standart_hata"], "n": int(s.loc[sid, "n_leke"])}
                         for sid in CADDELER])


def referans_parametre_tablosu() -> pd.DataFrame:
    z = z_ozet()
    return pd.DataFrame([{"cadde": kisa(r.sokak_id), "sid": r.sokak_id, "parametre": r.parametre,
                          "z": r.z_ortalama, "sh": r.standart_hata, "n": r.n}
                         for r in z.itertuples() if r.parametre in PARAM + ["skor"]]
                        ).sort_values("sid", key=lambda s: s.map(list(CADDELER).index))


def referans_dagilim() -> pd.DataFrame:
    b = skor_leke()
    return pd.DataFrame({"cadde": b["sokak_id"].map(kisa), "sid": b["sokak_id"], "skor": b["skor"]}
                        ).sort_values("sid", key=lambda s: s.map(list(CADDELER).index))
