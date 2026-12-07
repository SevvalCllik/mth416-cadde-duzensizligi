"""Proje sayfasındaki ön işleme önce/sonra görsellerini üretir (data/images/before_after/).

Ham kareler ana projenin 2_cadde_goruntuleri/ klasöründe olmalı (bu klasörün bir üstünde).
    python scripts/make_before_after.py
"""
import sys, json, glob
from pathlib import Path
import numpy as np, cv2
SITE = Path(__file__).resolve().parent.parent
PROJE = SITE.parent
sys.path.insert(0, str(SITE / "core"))
from src import preprocess as pp
ref = json.loads((SITE / "data/reference.json").read_text())
CIK = SITE / "data/images/before_after"; CIK.mkdir(exist_ok=True)
KLAS = {"kar-01": "1_*", "goz-01": "2_*", "cag-01": "3_*"}
KARE = {"kar-01": "t03", "goz-01": "t03", "cag-01": "t03"}
olc = {}
for sid, k in KLAS.items():
    yol = glob.glob(str(PROJE / "2_cadde_goruntuleri" / k / "kareler" / f"{sid}_{KARE[sid]}.png"))[0]
    ham = cv2.imread(yol)
    s = ref["sokak_sigma"][sid]
    isl = pp.bulaniklastir(pp.adim_1_2(ham, ref), s)
    # fark haritası: |işlenmiş - ham| gri ton, 5 kat büyütülmüş, ısı renkleri
    d = np.abs(isl.astype(int) - ham.astype(int)).mean(axis=2)
    fark = cv2.applyColorMap(np.clip(d * 10, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    # yakın plan: kare ortasından 96x96 piksel, 4 kat büyütme (piksel piksel)
    h, w = ham.shape[:2]; y0, x0 = h // 2 - 48, w // 2 - 48
    yak = lambda im: cv2.resize(im[y0:y0 + 96, x0:x0 + 96], (384, 384), interpolation=cv2.INTER_NEAREST)
    for ad, im in [("raw", ham), ("processed", isl), ("difference", fark), ("zoom_raw", yak(ham)), ("zoom_processed", yak(isl))]:
        cv2.imwrite(str(CIK / f"{sid}_{ad}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 92])
    g_h, g_i = pp.gri_yuzey(ham), pp.gri_yuzey(isl)
    lab = lambda im: cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(float)
    Lh, Li = lab(ham), lab(isl)
    olc[sid] = {
        "kare": f"{sid}_{KARE[sid]}", "sigma": s,
        "parlaklik_ham": float(Lh[..., 0][g_h].mean() * 100 / 255), "parlaklik_isl": float(Li[..., 0][g_i].mean() * 100 / 255),
        "renk_kaymasi_ham": float(np.hypot(Lh[..., 1][g_h].mean() - 128, Lh[..., 2][g_h].mean() - 128)),
        "renk_kaymasi_isl": float(np.hypot(Li[..., 1][g_i].mean() - 128, Li[..., 2][g_i].mean() - 128)),
        "keskinlik_ham": pp.keskinlik(ham), "keskinlik_isl": pp.keskinlik(isl),
        "ortalama_fark": float(d.mean()), "degisen_oran": float((d > 5).mean()),
    }
(CIK / "measurements.json").write_text(json.dumps(olc, indent=1, ensure_ascii=False))
for k, v in olc.items(): print(k, {a: round(b, 2) if isinstance(b, float) else b for a, b in v.items()})
