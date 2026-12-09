"""Görüntü işleme adımlarının öncesi/sonrası örnekleri ve "işleme olmasaydı" karşılaştırması.

    python tools/isleme_ornekleri.py --hedef output/isleme_ornekleri

Önce `python -m src.main` çalışmış olmalı (binalar.csv ve referans.json gerekir).
Üretilenler:
  1_on_isleme_caddeler.png   üç caddenin ham ve ön işlenmiş hali yan yana
  2_on_isleme_adimlari.png   tek karede ön işleme adımları
  3_bina_tespiti_adimlari.png maskeler, morfoloji, kontur, cephe
  4_islemesiz_tespit.png     aynı kare: işlemesiz eşik vs tam yöntem
  karsilastirma.csv          işleme olmasaydı sayılar nasıl değişirdi
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from src import detect, metrics, preprocess, veri  # noqa: E402

CADDE = {"kar-01": "Karagumruk", "goz-01": "Goztepe", "cag-01": "Caglayan"}
YAZI = (255, 255, 255)


def _baslik(img, metin, alt=None):
    img = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    out = cv2.copyMakeBorder(img, 34 if alt is None else 52, 0, 0, 0, cv2.BORDER_CONSTANT, value=(30, 30, 30))
    cv2.putText(out, metin, (8, 23), cv2.FONT_HERSHEY_SIMPLEX, 0.6, YAZI, 1, cv2.LINE_AA)
    if alt:
        cv2.putText(out, alt, (8, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1, cv2.LINE_AA)
    return out


def _izgara(paneller, sutun, bosluk=6):
    h = max(p.shape[0] for p in paneller)
    w = max(p.shape[1] for p in paneller)
    satirlar = []
    for i in range(0, len(paneller), sutun):
        s = [cv2.copyMakeBorder(p, 0, h - p.shape[0] + bosluk, 0, w - p.shape[1] + bosluk,
                                cv2.BORDER_CONSTANT, value=(255, 255, 255)) for p in paneller[i:i + sutun]]
        s += [np.full_like(s[0], 255)] * (sutun - len(s))
        satirlar.append(np.hstack(s))
    return np.vstack(satirlar)


def _renkli_maske(parca, taban):
    out = (taban * 0.35).astype(np.uint8)
    out[parca["bitki"]] = (60, 170, 60)
    out[parca["golge"]] = (140, 60, 40)
    out[parca["kiremit"]] = (40, 90, 230)
    out[parca["gri_cati"]] = (210, 210, 210)
    return out


def _kirp(img, x, y, b):
    return img[y:y + b, x:x + b]


def cephe_kesiti(giren, sid, b=300):
    """Caddenin en çok cephe binası olan karesi ve cephe binalarını ortalayan kesit."""
    d = giren[giren["sokak_id"] == sid]
    kid = d["kare_id"].value_counts().idxmax()
    e = d[d["kare_id"] == kid]
    x = int(np.clip(e["cx"].mean() - b / 2, 0, config.KARE_PX - b))
    y = int(np.clip(e["cy"].mean() - b / 2, 0, config.KARE_PX - b))
    return kid, (x, y, b)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hedef", default=str(config.CIKTI / "isleme_ornekleri"))
    ap.add_argument("--sokak", default="kar-01", help="adım görselleri için cadde")
    a = ap.parse_args()
    hedef = Path(a.hedef)
    hedef.mkdir(parents=True, exist_ok=True)
    ref = preprocess.referans_oku()
    sigma = ref["sokak_sigma"]
    kareler = {k.kare_id: k for k in veri.manifest_oku()}
    binalar = pd.read_csv(config.SONUC / "binalar.csv")
    giren = binalar[binalar["olcume_giren"].astype(bool)]

    # --- 1. Üç caddenin ham ve ön işlenmiş hali --------------------------------
    paneller = []
    for sid in CADDE:
        kid, (x, y, b) = cephe_kesiti(giren, sid)
        bgr = veri.goruntu_oku(kareler[kid].dosya)
        b12 = preprocess.adim_1_2(bgr, ref)
        paneller.append(_baslik(_kirp(bgr, x, y, b), f"{CADDE[sid]}: ham"))
        paneller.append(_baslik(_kirp(b12, x, y, b), f"{CADDE[sid]}: islenmis"))
    sira = [paneller[i] for i in (0, 2, 4)] + [paneller[i] for i in (1, 3, 5)]
    cv2.imwrite(str(hedef / "1_on_isleme_caddeler.png"), _izgara(sira, 3))

    # --- 2. Tek karede ön işleme adımları --------------------------------------
    kid, (x, y, b) = cephe_kesiti(giren, a.sokak)
    k = kareler[kid]
    sid = k.sokak_id
    bgr = veri.goruntu_oku(k.dosya)
    rd = preprocess.renk_dengesi(bgr)
    b12 = preprocess.adim_1_2(bgr, ref)
    bul = preprocess.bulaniklastir(b12, sigma[sid])
    olc = preprocess.olcum_goruntusu(b12, sigma[sid])
    msk = detect.maske_goruntusu(b12)
    adimlar = [
        _baslik(_kirp(bgr, x, y, b), "0. Ham goruntu"),
        _baslik(_kirp(rd, x, y, b), "1. Renk dengesi", "gri yuzeyler notr griye"),
        _baslik(_kirp(b12, x, y, b), "2. Gri yuzey normalizasyonu", "parlaklik/kontrast ortak hedefe"),
        _baslik(_kirp(bul, x, y, b), f"3. Keskinlik esitleme (s={sigma[sid]})",
                "en bulanik cadde: s=0, degismez" if sigma[sid] == 0 else "caddeler ayni keskinlige"),
        _baslik(_kirp(olc, x, y, b), "4. Medyan 3x3 + gri", "OLCUM goruntusu (kenar, doku)"),
        _baslik(_kirp(msk, x, y, b), "Bilateral filtre", "MASKE goruntusu (sinir bulma)"),
    ]
    cv2.imwrite(str(hedef / "2_on_isleme_adimlari.png"), _izgara(adimlar, 3))

    # --- 3. Bina tespiti adımları ----------------------------------------------
    parca = detect.cati_maskesi(msk)
    ham_maske = (parca["kiremit"] | parca["gri_cati"]).astype(np.uint8)
    t = detect.tespit(b12, k)
    kont = b12.copy()
    for l in t["lekeler"]:
        cv2.drawContours(kont, [l.kontur], -1, (0, 255, 255), 1)
    ara = config.ARA / sid / f"{kid}_lekeler.png"
    cephe = cv2.imread(str(ara)) if ara.exists() else kont
    tespit_adim = [
        _baslik(_kirp(_renkli_maske(parca, msk), x, y, b), "5. Renk esikleri",
                "kiremit / gri cati / bitki / golge"),
        _baslik(_kirp(ham_maske * 255, x, y, b), "6. Cati maskesi (ham)", "tuz-biber gurultu, delikler"),
        _baslik(_kirp(t["maske"].astype(np.uint8) * 255, x, y, b), "7. Morfoloji",
                "acma + kapama, <200 px atilir"),
        _baslik(_kirp(kont, x, y, b), "8. Kontur = yapi lekesi"),
        _baslik(_kirp(cephe, x, y, b), "9. Cephe secimi", "yesil/turuncu: olcume giren"),
    ]
    cv2.imwrite(str(hedef / "3_bina_tespiti_adimlari.png"), _izgara(tespit_adim, 3))

    # --- 4. İşlemesiz tespit vs tam yöntem (aynı kare) -------------------------
    p_ham = detect.cati_maskesi(bgr)                 # ön işleme ve bilateral yok
    m_ham = (p_ham["kiremit"] | p_ham["gri_cati"]).astype(np.uint8)
    n_ham, _ = cv2.connectedComponents(m_ham)
    isl = bgr.copy()
    isl[m_ham.astype(bool)] = (isl[m_ham.astype(bool)] * 0.4 + np.array([255, 0, 255]) * 0.6).astype(np.uint8)
    tam = b12.copy()
    tam[t["maske"]] = (tam[t["maske"]] * 0.4 + np.array([0, 200, 255]) * 0.6).astype(np.uint8)
    cv2.imwrite(str(hedef / "4_islemesiz_tespit.png"), _izgara([
        _baslik(_kirp(isl, x, y, b), "Islemesiz: ham goruntuye esik", f"{n_ham - 1} parca (tum kare)"),
        _baslik(_kirp(tam, x, y, b), "Tam yontem", f"{len(t['lekeler'])} yapi lekesi (tum kare)"),
    ], 2))

    # --- Sayısal karşılaştırma: bütün kareler ----------------------------------
    satir = []
    for kid, k in sorted(kareler.items()):
        sid = k.sokak_id
        bgr = veri.goruntu_oku(k.dosya)
        b12 = preprocess.adim_1_2(bgr, ref)
        g0 = preprocess.gri_yuzey(bgr)          # aynı pikseller: ham karedeki gri yüzeyler
        L0 = [f(cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)[..., 0][g0]) for f in (np.mean, np.std)]
        L1 = [f(cv2.cvtColor(b12, cv2.COLOR_BGR2LAB)[..., 0][g0]) for f in (np.mean, np.std)]
        p12 = detect.cati_maskesi(detect.maske_goruntusu(b12))
        n_morfsuz = cv2.connectedComponents((p12["kiremit"] | p12["gri_cati"]).astype(np.uint8))[0] - 1
        t = detect.tespit(b12, k)
        p_ham = detect.cati_maskesi(bgr)
        m_ham = (p_ham["kiremit"] | p_ham["gri_cati"]).astype(np.uint8)
        n_ham = cv2.connectedComponents(m_ham)[0] - 1
        ids = set(giren.loc[giren["kare_id"] == kid, "leke_id"].astype(int))
        sec = [l for l in t["lekeler"] if l.id in ids]
        olc = {"tam": preprocess.olcum_goruntusu(b12, sigma[sid]),
               "keskinlik_esitlemesiz": preprocess.olcum_goruntusu(b12, 0.0),
               "on_islemesiz": cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)}
        deg = {}
        for ad, o in olc.items():
            v = metrics.OlcumVerisi(olcum=o, etiket=t["etiket"], lekeler=sec, maske=t["maske"],
                                    cekirdek=t["cekirdek"], piksel_m=k.piksel_m)
            for p in ("kenar_yogunlugu", "doku_karisikligi"):
                for lid, val in metrics.PARAMETRELER[p](v).items():
                    deg.setdefault((ad, p), []).append(val)
        satir.append({"kare_id": kid, "sokak_id": sid, "gri_L_ham": L0[0], "gri_L_islenmis": L1[0],
                      "gri_sapma_ham": L0[1], "gri_sapma_islenmis": L1[1],
                      "parca_islemesiz": n_ham, "parca_morfolojisiz": n_morfsuz, "leke_tam": len(t["lekeler"]),
                      "leke_sayilan": sum(l.sayildi for l in t["lekeler"]), "leke_cephe": len(sec),
                      **{f"{p}_{ad}": float(np.nanmedian(v)) if len(v) else np.nan
                         for (ad, p), v in deg.items()}})
    df = pd.DataFrame(satir)
    df.round(4).to_csv(hedef / "karsilastirma_kare.csv", index=False)
    oz = df.groupby("sokak_id").agg(
        gri_L_ham=("gri_L_ham", "mean"), gri_L_islenmis=("gri_L_islenmis", "mean"),
        gri_sapma_ham=("gri_sapma_ham", "mean"), gri_sapma_islenmis=("gri_sapma_islenmis", "mean"),
        parca_islemesiz=("parca_islemesiz", "sum"), parca_morfolojisiz=("parca_morfolojisiz", "sum"),
        leke_tam=("leke_tam", "sum"),
        leke_sayilan=("leke_sayilan", "sum"), leke_cephe=("leke_cephe", "sum"),
        **{c: (c, "median") for c in df.columns if c.startswith(("kenar_", "doku_"))})
    oz.round(3).to_csv(hedef / "karsilastirma.csv")
    print(oz.round(3).T.to_string())


if __name__ == "__main__":
    main()
