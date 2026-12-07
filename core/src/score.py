"""Bileşik düzensizlik skoru: bir kez kalibre et, dondur, uygula.

  * z-skoru: her parametrenin ortalama ve sapması kalibrasyon sokaklarının
    sayılan lekelerinden bir kez hesaplanır (Referans v1) ve referans.json'a
    yazılır. Yeni sokak bu sabitlerle skorlanır; eski skorlar değişmez.
  * Yön: config.PARAMETRELER'deki işaretle hepsi "büyük = düzensiz" yapılır.
  * Ağırlık: korelasyondan. Diğerleriyle ortalama |r|'si yüksek olan (aynı
    sinyali tekrar eden) parametrenin ağırlığı düşer. Ağırlıklar da dondurulur.
  * Leke skoru = ağırlıklı z ortalaması (en az MIN_PARAMETRE_SKOR geçerli
    parametre); sokak = leke skorlarının ortalaması ve ortancası.
  * Sokak dışarıda bırakma testi: referans iki sokaktan hesaplanır, üçüncü
    yeni gelmiş gibi skorlanır, üç sokaklı referansla karşılaştırılır.

    python -m src.score --kalibre    # Referans v1'e skor sabitlerini ekle
    python -m src.score              # uygula + kutu grafiği + dışarıda bırakma testi
"""
import argparse
import datetime as dt
from typing import Dict, List

import numpy as np
import pandas as pd

import config
from src import preprocess

PARAM = list(config.PARAMETRELER)


def _sayilan(binalar: pd.DataFrame) -> pd.DataFrame:
    return binalar[binalar["olcume_giren"].astype(bool)].copy()


def skor_kalibre(binalar: pd.DataFrame, sokaklar: List[str] = None) -> Dict:
    b = _sayilan(binalar)
    if sokaklar is not None:
        b = b[b["sokak_id"].isin(sokaklar)]
    if b.empty:
        raise ValueError("skor kalibrasyonu için sayılan leke yok")
    istat = {}
    z = pd.DataFrame(index=b.index)
    for p in PARAM:
        x = b[p].astype(float)
        ort, sd = float(x.mean()), float(x.std())
        istat[p] = {"ort": ort, "sapma": sd, "yon": config.PARAMETRELER[p]}
        if np.isfinite(sd) and sd > 0:
            z[p] = config.PARAMETRELER[p] * (x - ort) / sd
    kor = z.corr().abs()
    for p in PARAM:
        if p not in z or kor.empty:
            istat[p]["agirlik"] = 0.0
            continue
        diger = kor.loc[p].drop(p).dropna()
        ort_r = float(diger.mean()) if len(diger) else 0.0
        istat[p]["ort_abs_korelasyon"] = round(ort_r, 4)
        istat[p]["agirlik"] = 1.0 / max(ort_r, 0.05)
    toplam = sum(v["agirlik"] for v in istat.values()) or 1.0
    for v in istat.values():
        v["agirlik"] = v["agirlik"] / toplam
    return {"surum": "v1", "olusturma": dt.datetime.now().isoformat(timespec="seconds"),
            "sokaklar": sorted(b["sokak_id"].unique().tolist()), "n_leke": int(len(b)),
            "parametreler": istat}


def uygula(binalar: pd.DataFrame, skor_ref: Dict) -> pd.DataFrame:
    b = binalar.copy()
    zs, ws = [], []
    for p in PARAM:
        s = skor_ref["parametreler"][p]
        if s["agirlik"] <= 0 or not s["sapma"] > 0:
            continue
        b[f"z_{p}"] = s["yon"] * (b[p].astype(float) - s["ort"]) / s["sapma"]
        zs.append(f"z_{p}")
        ws.append(s["agirlik"])
    Z = b[zs].to_numpy(float)
    W = np.where(np.isfinite(Z), np.array(ws), 0.0)
    gecerli = np.isfinite(Z).sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        skor = np.nansum(np.nan_to_num(Z) * W, axis=1) / W.sum(axis=1)
    b["n_parametre"] = gecerli
    b["skor"] = np.where(gecerli >= config.MIN_PARAMETRE_SKOR, skor, np.nan)
    return b


def sokak_ozeti(b: pd.DataFrame) -> pd.DataFrame:
    s = _sayilan(b).dropna(subset=["skor"]).groupby("sokak_id")["skor"]
    out = pd.DataFrame({"skor_ortalama": s.mean(), "skor_ortanca": s.median(),
                        "skor_sapma": s.std(), "n_leke": s.size()})
    out["sira"] = out["skor_ortalama"].rank(ascending=False).astype(int)   # 1 = en düzensiz
    return out.sort_values("sira").reset_index()


def disarida_birakma(binalar: pd.DataFrame) -> pd.DataFrame:
    tum = sorted(_sayilan(binalar)["sokak_id"].unique())
    if len(tum) < 3:
        return pd.DataFrame()
    tam = sokak_ozeti(uygula(binalar, skor_kalibre(binalar))).set_index("sokak_id")
    satirlar = []
    for s in tum:
        ref = skor_kalibre(binalar, [x for x in tum if x != s])
        loo = sokak_ozeti(uygula(binalar, ref)).set_index("sokak_id")
        satirlar.append({
            "disarida_sokak": s,
            "skor_tam": tam.loc[s, "skor_ortalama"], "skor_disarida": loo.loc[s, "skor_ortalama"],
            "fark": loo.loc[s, "skor_ortalama"] - tam.loc[s, "skor_ortalama"],
            "sira_tam": int(tam.loc[s, "sira"]), "sira_disarida": int(loo.loc[s, "sira"]),
            "siralama_ayni": list(tam.sort_values("sira").index) == list(loo.sort_values("sira").index),
        })
    return pd.DataFrame(satirlar)


def kutu_grafigi(b: pd.DataFrame, yol):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    s = _sayilan(b).dropna(subset=["skor"])
    sokaklar = sorted(s["sokak_id"].unique())
    fig, ax = plt.subplots(1, len(PARAM) + 1, figsize=(3 * (len(PARAM) + 1), 3.4))
    for a, p in zip(ax, PARAM + ["skor"]):
        a.boxplot([s[s["sokak_id"] == k][p].dropna() for k in sokaklar], showfliers=False)
        a.set_xticks(range(1, len(sokaklar) + 1), sokaklar, rotation=45, fontsize=8)
        a.set_title(p, fontsize=9)
    fig.suptitle("Leke düzeyi dağılımlar (sayılan lekeler)", fontsize=10)
    fig.tight_layout()
    yol.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(yol, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description="Bileşik skor")
    ap.add_argument("--kalibre", action="store_true", help="skor sabitlerini hesapla ve dondur")
    a = ap.parse_args()
    binalar = pd.read_csv(config.SONUC / "binalar.csv")
    ref = preprocess.referans_oku()
    if a.kalibre or "skor" not in ref:
        ref["skor"] = skor_kalibre(binalar)
        preprocess.referans_yaz(ref)
        print(f"skor sabitleri donduruldu: {ref['skor']['sokaklar']} ({ref['skor']['n_leke']} leke)")
        for p, v in ref["skor"]["parametreler"].items():
            print(f"  {p:18s} ağırlık {v['agirlik']:.3f}")
        if a.kalibre:
            return
    b = uygula(binalar, ref["skor"])
    b.to_csv(config.SONUC / "skor_leke.csv", index=False)
    oz = sokak_ozeti(b)
    oz.to_csv(config.SONUC / "skor_sokak.csv", index=False)
    kutu_grafigi(b, config.SEKILLER / "kutu_grafigi.png")
    print(oz.round(3).to_string(index=False))
    loo = disarida_birakma(binalar)
    if not loo.empty:
        loo.to_csv(config.SONUC / "disarida_birakma.csv", index=False)
        print("\nSokak dışarıda bırakma testi:\n" + loo.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
