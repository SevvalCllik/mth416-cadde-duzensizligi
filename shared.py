"""Sayfaların ortak verisi, metinleri ve grafikleri."""
import json
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

KOK = Path(__file__).resolve().parent
VERI = KOK / "data"
GORSEL = VERI / "images"

PARAM = ["sikisiklik", "kenar_yogunlugu", "yonelim_sapmasi", "doku_karisikligi", "sekil_duzeni"]
ETIKET = {"sikisiklik": "Sıkışıklık", "kenar_yogunlugu": "Kenar yoğunluğu",
          "yonelim_sapmasi": "Yönelim sapması", "doku_karisikligi": "Doku karışıklığı",
          "sekil_duzeni": "Şekil düzeni", "skor": "Bileşik skor"}
# Parametrenin ne ölçtüğü (kısa, tek cümle)
NE_OLCER = {
    "sikisiklik": "Binanın en yakın komşu binaya uzaklığı.",
    "kenar_yogunlugu": "Çatı yüzeyindeki kenar (çizgi, köşe) piksellerinin çatıya oranı.",
    "yonelim_sapmasi": "Binanın, o bölgedeki binaların çoğunun baktığı yönden ne kadar döndüğü.",
    "doku_karisikligi": "Çatı yüzeyinin ne kadar alacalı olduğu (yan yana piksellerin parlaklık farkı).",
    "sekil_duzeni": "Binanın, onu saran en küçük dikdörtgeni ne kadar doldurduğu."}
BIRIM = {"sikisiklik": "metre", "kenar_yogunlugu": "yüzde (%)", "yonelim_sapmasi": "derece (°)",
         "doku_karisikligi": "birimsiz (GLCM kontrastı)", "sekil_duzeni": "yüzde (%)"}
# Grafik ekseninde gösterilecek birim ve çarpan (oranlar yüzdeye çevrilir)
EKSEN = {"sikisiklik": ("En yakın komşuya uzaklık (m)", 1),
         "kenar_yogunlugu": ("Kenar pikseli oranı (%)", 100),
         "yonelim_sapmasi": ("Baskın yönden sapma (°)", 1),
         "doku_karisikligi": ("GLCM kontrastı (birimsiz)", 1),
         "sekil_duzeni": ("Dikdörtgeni doldurma oranı (%)", 100)}
YON = {"sikisiklik": "Küçüldükçe", "kenar_yogunlugu": "Büyüdükçe", "yonelim_sapmasi": "Büyüdükçe",
       "doku_karisikligi": "Büyüdükçe", "sekil_duzeni": "Küçüldükçe"}

CADDELER = {
    "kar-01": {"ad": "Fevzipaşa Cd.", "semt": "Karagümrük", "ilce": "Fatih", "uydu": "LG04",
               "tarih": "20.05.2025", "coz": "0,34 m", "uzunluk": 1000, "kare": 10, "bina": 48},
    "goz-01": {"ad": "Tütüncü Mehmet Efendi Cd.", "semt": "Göztepe", "ilce": "Kadıköy", "uydu": "WV03",
               "tarih": "21.05.2025", "coz": "0,31 m", "uzunluk": 1000, "kare": 10, "bina": 36},
    "cag-01": {"ad": "Yıldızhan Cd.", "semt": "Çağlayan", "ilce": "Kağıthane", "uydu": "LG03",
               "tarih": "21.05.2025", "coz": "0,34 m", "uzunluk": 562, "kare": 8, "bina": 18},
}
# Doğrulanmış kategorik sıra (dataviz paleti): 1 mavi, 2 turuncu, 3 su yeşili, 4 sarı
RENK = {"kar-01": "#2a78d6", "goz-01": "#eb6834", "cag-01": "#1baf7a", "yeni": "#eda100"}
ATIF = ("Görüntü: Esri World Imagery (Esri, Vantor, Earthstar Geographics ve GIS Kullanıcı Topluluğu). "
        "Yol geometrisi: © OpenStreetMap katkıcıları.")

SKOR_BIRIM = "standart sapma"

TERIMLER = """
| Terim | Anlamı |
|---|---|
| **Cephe binası** | Caddeye bakan ilk sıradaki bina. Yalnızca bunlar ölçülür. |
| **Yapı lekesi** | Görüntüde tek parça görünen bina ya da bitişik bina grubu. Ölçüm birimi budur. |
| **z-skoru** | Bir ölçümün, üç caddedeki bütün cephe binalarının ortalamasından kaç standart sapma uzakta olduğu. Böylece metre, derece ve yüzde gibi farklı birimler aynı ölçeğe gelir. |
| **Standart sapma** | Binalar arasındaki tipik farklılık. Skorların birimi budur. |
| **Bileşik skor** | Beş parametrenin z-skorlarının ağırlıklı ortalaması. 0 = ortalama, artı = daha düzensiz, eksi = daha düzenli. |
| **Standart hata (SH)** | Cadde ortalamasının ne kadar güvenilir olduğu. Küçükse sonuç sağlamdır. |
| **Fark kuralı** | İki caddenin skor farkı, farkın standart hatasının iki katından küçükse "güvenilir fark yok" denir. |
"""


def kisa(sid: str) -> str:
    c = CADDELER[sid]
    return f"{c['ad']} ({c['semt']})"


def _imza(ad: str) -> tuple:
    """Dosyanın değişme zamanı ve boyutu: dosya değişince önbellek de yenilenir."""
    s = (VERI / ad).stat()
    return s.st_mtime_ns, s.st_size


@st.cache_data
def _csv(ad: str, imza: tuple) -> pd.DataFrame:
    return pd.read_csv(VERI / ad)


@st.cache_data
def _json(ad: str, imza: tuple) -> dict:
    return json.loads((VERI / ad).read_text(encoding="utf-8"))


def _oku(ad: str):
    return (_json if ad.endswith(".json") else _csv)(ad, _imza(ad))


def skor_sokak() -> pd.DataFrame:
    return _oku("street_scores.csv")


def z_ozet() -> pd.DataFrame:
    return _oku("zscore_summary.csv")


def skor_leke() -> pd.DataFrame:
    b = _oku("building_scores.csv")
    return b[b["olcume_giren"].astype(bool)].dropna(subset=["skor"])


def ortancalar() -> pd.DataFrame:
    return skor_leke().groupby("sokak_id")[PARAM].median()


def referans() -> dict:
    return _oku("reference.json")


def karsilastirma() -> pd.DataFrame:
    return _oku("preprocessing_effect.csv").set_index("sokak_id")


def disarida_birakma() -> pd.DataFrame:
    return _oku("leave_one_out.csv").set_index("disarida_sokak")


def agirliklar() -> dict:
    return {p: referans()["skor"]["parametreler"][p]["agirlik"] for p in PARAM}


def stil():
    st.markdown("""
    <style>
      .block-container {max-width: 1100px; padding-top: 3.6rem;}
      .skor-kart {border: 1px solid #e4e3df; border-radius: 14px; padding: 1.1rem 1.3rem;
                  background: #fcfcfb; height: 100%;}
      .skor-kart .baslik {font-size: .85rem; color: #52514e; margin-bottom: .2rem;}
      .skor-kart .deger {font-size: 2.4rem; font-weight: 650; line-height: 1.1; color: #0b0b0b;}
      .skor-kart .birim {font-size: .95rem; font-weight: 400; color: #52514e; margin-left: .3rem;}
      .skor-kart .alt {font-size: .9rem; color: #52514e; margin-top: .35rem; line-height: 1.45;}
      .etiket {display:inline-block; width:.7rem; height:.7rem; border-radius:3px; margin-right:.35rem;
               vertical-align: middle;}
      .adim {font-size: .8rem; font-weight: 600; letter-spacing: .06em; color: #2a78d6;
             text-transform: uppercase; margin: 2.2rem 0 -.6rem 0;}
      .kutu-baslik {font-weight: 600; color: #0b0b0b;}
      .okuma {font-size: .92rem; color: #3d3c39; background: #f6f5f2; border-radius: 10px;
              padding: .7rem 1rem; margin: .2rem 0 1rem 0; line-height: 1.55;}
      .atif {font-size: .78rem; color: #6b6a66; margin-top: 2rem;}
    </style>""", unsafe_allow_html=True)


def kart(baslik: str, deger: str, birim: str = "", alt: str = ""):
    b = f'<span class="birim">{birim}</span>' if birim else ""
    st.markdown(f'<div class="skor-kart"><div class="baslik">{baslik}</div>'
                f'<div class="deger">{deger}{b}</div><div class="alt">{alt}</div></div>',
                unsafe_allow_html=True)


def okuma(metin: str):
    """Grafiğin altındaki 'nasıl okunur' kutusu."""
    st.markdown(f'<div class="okuma">{metin}</div>', unsafe_allow_html=True)


def sayi(x, basamak: int = 2, isaret: bool = True) -> str:
    if x is None or not np.isfinite(x):
        return "–"
    s = f"{x:+.{basamak}f}" if isaret else f"{x:.{basamak}f}"
    return s.replace(".", ",").replace("-", "−")


def deger(p: str, x) -> str:
    """Parametre değerini kendi birimiyle yazar: 4,9 m · %14,7 · 18,0° · 3,32 · %54."""
    if x is None or not np.isfinite(x):
        return "–"
    if p == "sikisiklik":
        return f"{sayi(x, 1, False)} m"
    if p == "kenar_yogunlugu":
        return f"%{sayi(100 * x, 1, False)}"
    if p == "yonelim_sapmasi":
        return f"{sayi(x, 1, False)}°"
    if p == "sekil_duzeni":
        return f"%{sayi(100 * x, 0, False)}"
    return sayi(x, 2, False)


def ayrilma(ad: str) -> str:
    """Ayrılma eki: Çağlayan'dan, Göztepe'den, Karagümrük'ten."""
    sesli = [c for c in ad.lower() if c in "aıoueiöü"]
    ince = bool(sesli) and sesli[-1] in "eiöü"
    sert = ad[-1].lower() in "çfhkpsşt"
    return f"{ad}'{'t' if sert else 'd'}{'e' if ince else 'a'}n"


def fark_esigi(sh_a: float, sh_b: float) -> float:
    """Güven sınırı: farkın standart hatasının iki katı, 2 × √(SH₁² + SH₂²)."""
    return 2 * float(np.hypot(sh_a or 0, sh_b or 0))


def fark_hukmu(a: float, sh_a: float, b: float, sh_b: float) -> str:
    """Fark, güven sınırından küçükse "fark yok"."""
    esik = fark_esigi(sh_a, sh_b)
    if np.isfinite(esik) and abs(a - b) < esik:
        return "fark yok"
    return "daha düzensiz" if a > b else "daha düzenli"


# --------------------------------------------------------------------------
# Grafikler (Altair)
# --------------------------------------------------------------------------
TR_SAYI = "replace(replace(format(datum.value, '.2~f'), '.', ','), '-', '−')"
GRI = "#52514e"


def _temel(ch):
    return (ch.configure_view(strokeWidth=0)
              .configure_axis(labelColor=GRI, titleColor=GRI, gridColor="#ecebe7",
                              domainColor="#c3c2b7", tickColor="#c3c2b7", labelFontSize=12,
                              titleFontSize=12, titleFontWeight="normal", titlePadding=10)
              .configure_axisX(labelExpr=TR_SAYI)
              .configure_legend(labelColor=GRI, titleColor=GRI, labelFontSize=12,
                                orient="top", title=None, labelLimit=320, columns=2))


def _renk(df: pd.DataFrame) -> alt.Scale:
    caddeler = list(dict.fromkeys(df["cadde"]))
    sidler = list(dict.fromkeys(df["sid"]))
    return alt.Scale(domain=caddeler, range=[RENK[s] for s in sidler])


def _sifir():
    return alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#8a8984", strokeDash=[4, 3]).encode(x="x:Q")


def skor_yorumu(skor: float, sh) -> str:
    """Skoru düz cümleye çevirir: ortalamadan (0) bir standart hatadan fazla uzaksa yönünü söyler."""
    sh = sh if sh is not None and np.isfinite(sh) else 0.0
    if abs(skor) <= sh:
        return "Ortalamaya yakın"
    return "Ortalamadan daha düzensiz" if skor > 0 else "Ortalamadan daha düzenli"


def skor_grafigi(df: pd.DataFrame):
    """df: cadde, sid, skor, sh, n. Solda 0'dan uzanan çubuklar, sağda her caddenin düz cümleyle yorumu."""
    d = df.copy()
    d["skor_yazi"] = d["skor"].map(lambda v: sayi(v))
    d["yorum"] = [skor_yorumu(v, e) for v, e in zip(d["skor"], d["sh"])]
    d["detay"] = [(f"± {sayi(e, isaret=False)} standart hata · " if e is not None and np.isfinite(e) else "")
                  + f"{int(n)} bina" for e, n in zip(d["sh"], d["n"])]
    sira = d.sort_values("skor", ascending=False)["cadde"].tolist()
    renk = _renk(d)
    sinir = max(0.4, float(np.nanmax(np.abs(d["skor"]))) * 1.6)
    yuk = 74 * len(d)
    y = alt.Y("cadde:N", sort=sira, title=None,
              axis=alt.Axis(labelLimit=260, labelFontSize=13, labelColor="#0b0b0b", ticks=False, domain=False,
                            labelPadding=10))
    x = alt.X("skor:Q", scale=alt.Scale(domain=[-sinir, sinir]),
              axis=alt.Axis(grid=False, tickCount=5),
              title=f"Düzensizlik skoru ({SKOR_BIRIM})")
    ipucu = [alt.Tooltip("cadde:N", title="Cadde"), alt.Tooltip("skor_yazi:N", title=f"Skor ({SKOR_BIRIM})"),
             alt.Tooltip("detay:N", title="Ayrıntı")]
    def _yon(xv, t, hiza):
        return alt.Chart(pd.DataFrame({"x": [xv], "t": [t]})).mark_text(
            align=hiza, dy=-yuk / 2 - 12, fontSize=12, fontWeight="bold", color=GRI).encode(x="x:Q", text="t:N")
    yon = _yon(-sinir, "← daha düzenli", "left") + _yon(sinir, "daha düzensiz →", "right")
    cubuk = alt.Chart(d).mark_bar(size=38, cornerRadius=4).encode(
        y=y, x=x, color=alt.Color("cadde:N", scale=renk, legend=None), tooltip=ipucu)
    sifir = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#0b0b0b", strokeWidth=1.5).encode(x="x:Q")
    sifir_yazi = alt.Chart(pd.DataFrame({"x": [0], "t": ["0 = üç caddenin ortalaması"]})).mark_text(
        dy=-yuk / 2 - 12, fontSize=11, color=GRI).encode(x="x:Q", text="t:N")
    arti = alt.Chart(d).transform_filter("datum.skor >= 0").mark_text(
        align="left", dx=8, fontSize=16, fontWeight="bold", color="#0b0b0b").encode(y=y, x="skor:Q", text="skor_yazi:N")
    eksi = alt.Chart(d).transform_filter("datum.skor < 0").mark_text(
        align="right", dx=-8, fontSize=16, fontWeight="bold", color="#0b0b0b").encode(y=y, x="skor:Q", text="skor_yazi:N")
    sol = alt.layer(sifir, cubuk, arti, eksi, sifir_yazi, yon).properties(width=560, height=yuk)
    yazi_y = alt.Y("cadde:N", sort=sira, axis=None)
    yorum = alt.Chart(d).mark_text(align="left", dy=-8, fontSize=14, fontWeight="bold").encode(
        y=yazi_y, x=alt.value(0), text="yorum:N", color=alt.Color("cadde:N", scale=renk, legend=None))
    detay = alt.Chart(d).mark_text(align="left", dy=11, fontSize=12, color=GRI).encode(
        y=yazi_y, x=alt.value(0), text="detay:N")
    sag = alt.layer(yorum, detay).properties(width=240, height=yuk)
    return _temel(alt.hconcat(sol, sag, spacing=24).resolve_scale(color="shared"))


def katki_grafigi(df: pd.DataFrame):
    """df: cadde, sid, parametre, z, sh, n. Her parametre bir satır, her cadde bir çubuk."""
    d = df[df["parametre"].isin(PARAM)].copy()
    d["Parametre"] = d["parametre"].map(ETIKET)
    d["alt"] = d["z"] - d["sh"].fillna(0)
    d["ust"] = d["z"] + d["sh"].fillna(0)
    d["z_yazi"] = d["z"].map(lambda v: sayi(v))
    d["sh_yazi"] = d["sh"].map(lambda v: "± " + sayi(v, isaret=False))
    caddeler = list(dict.fromkeys(d["cadde"]))
    renk = _renk(d)
    sinir = max(0.6, float(np.nanmax(np.abs(d[["alt", "ust"]].to_numpy()))) * 1.1)
    y = alt.Y("Parametre:N", sort=[ETIKET[p] for p in PARAM], title=None,
              axis=alt.Axis(labelFontSize=13, labelColor="#0b0b0b", labelPadding=8, ticks=False, domain=False))
    yo = alt.YOffset("cadde:N", sort=caddeler)
    ipucu = [alt.Tooltip("Parametre:N"), alt.Tooltip("cadde:N", title="Cadde"),
             alt.Tooltip("z_yazi:N", title=f"z ({SKOR_BIRIM})"), alt.Tooltip("sh_yazi:N", title="Standart hata"),
             alt.Tooltip("n:Q", title="Ölçülen bina")]
    cubuk = alt.Chart(d).mark_bar(height={"band": 0.8}, opacity=.9).encode(
        y=y, yOffset=yo,
        x=alt.X("z:Q", scale=alt.Scale(domain=[-sinir, sinir]),
                title=f"z-skoru ({SKOR_BIRIM})    ← daha düzenli   ·   daha düzensiz →"),
        color=alt.Color("cadde:N", scale=renk, sort=caddeler), tooltip=ipucu)
    hata = alt.Chart(d).mark_rule(color="#0b0b0b", opacity=.45, strokeWidth=1.2).encode(
        y=y, yOffset=yo, x="alt:Q", x2="ust:Q", tooltip=ipucu)
    sifir = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#8a8984").encode(x="x:Q")
    return _temel(alt.layer(cubuk, hata, sifir).properties(
        height={"step": 16}, width="container"))


# --------------------------------------------------------------------------
# Tablolar
# --------------------------------------------------------------------------
def parametre_tanim_tablosu() -> pd.DataFrame:
    w = agirliklar()
    return pd.DataFrame([{"Parametre": ETIKET[p], "Ne ölçer": NE_OLCER[p], "Birim": BIRIM[p],
                          "Düzensiz sayılan": f"{YON[p]} düzensiz", "Skordaki ağırlık": f"%{100 * w[p]:.0f}"}
                         for p in PARAM])


def deger_tablosu(degerler: dict) -> pd.DataFrame:
    """degerler: {sütun adı: {parametre: ortanca}} -> parametre başına birimli ortanca."""
    return pd.DataFrame([{"Parametre": ETIKET[p], **{ad: deger(p, v.get(p)) for ad, v in degerler.items()}}
                         for p in PARAM])


def z_tablosu(df: pd.DataFrame) -> pd.DataFrame:
    """df: cadde, parametre, z, sh -> satır parametre, sütun cadde, hücre 'z ± SH'."""
    d = df[df["parametre"].isin(PARAM)].copy()
    d["hucre"] = [f"{sayi(z)} ± {sayi(s, isaret=False)}" for z, s in zip(d["z"], d["sh"])]
    t = d.pivot_table(index="parametre", columns="cadde", values="hucre", aggfunc="first", sort=False)
    t = t.reindex(PARAM)[list(dict.fromkeys(d["cadde"]))]
    t.index = [ETIKET[p] for p in t.index]
    t.columns.name = None
    return t.rename_axis("Parametre").reset_index()


# --------------------------------------------------------------------------
# Projenin üç caddesinin verisi
# --------------------------------------------------------------------------
def referans_skor_tablosu() -> pd.DataFrame:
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
                        ).sort_values("sid", key=lambda s: s.map(list(CADDELER).index), kind="stable")


def referans_binalar() -> pd.DataFrame:
    """Bina düzeyi: cadde, sid, beş parametre (kendi biriminde) ve skor."""
    b = skor_leke()
    d = b[["sokak_id"] + PARAM + ["skor"]].rename(columns={"sokak_id": "sid"})
    d.insert(0, "cadde", d["sid"].map(kisa))
    return d.sort_values("sid", key=lambda s: s.map(list(CADDELER).index), kind="stable")
