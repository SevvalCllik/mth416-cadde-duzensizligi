"""Sentetik uydu kareleri: kodu gerçek veri olmadan uçtan uca sınamak için.

Üç yapay "sokak" üretir; düzen derecesi bilindiği için parametrelerin doğru
yönde ayrışıp ayrışmadığı kontrol edilebilir (sağlamlık testi, rapora girmez):
  plan-01  ızgara, aynı yön, düzenli dikdörtgenler, aralıklı
  orta-01  yön ±10°, boyut değişken, kısmen bitişik
  pls-01   rastgele yön, L biçimli ve bitişik yapılar, sık
Gerçek görüntülerdeki uydu farklarını taklit etmek için sokaklara farklı
keskinlik, parlaklık ve yeşil kayma eklenir.

    python tools/sentetik.py --hedef /tmp/sentetik/data
"""
import argparse
import math
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

PX = config.KARE_PX
KIREMIT = [(55, 75, 165), (60, 90, 180), (50, 70, 150)]   # BGR
GRI_CATI = [(185, 185, 185), (200, 198, 196), (170, 172, 170)]
# Üç sokakta aynı kiremit payı: yalnızca kiremit ölçüldüğünde sokak farkı
# kiremit oranından değil düzenden gelsin.
KIREMIT_PAYI = 0.7


def _kutu(cx, cy, w, h, aci):
    return cv2.boxPoints(((cx, cy), (w, h), aci)).astype(np.int32)


def _bina(img, poly, renk, rng, gunes=(6, 4)):
    # gölge: güneşin tersine kaydırılmış koyu çokgen (önce çizilir)
    cv2.fillPoly(img, [poly + np.array(gunes)], (40, 42, 45))
    cv2.fillPoly(img, [poly], renk)
    # kırma çatı: bir yarısı biraz koyu (mahya)
    c = poly.mean(axis=0)
    yari = np.array([poly[0], poly[1], c.astype(np.int32)])
    koyu = tuple(int(v * 0.82) for v in renk)
    cv2.fillPoly(img, [yari], koyu)


def _zemin(rng):
    img = np.full((PX, PX, 3), (118, 122, 125), np.uint8)
    img = img + rng.normal(0, 8, (PX, PX, 1)).astype(np.int16).clip(-20, 20).astype(np.uint8)
    # yollar (gri, değişmez yüzey)
    for _ in range(2):
        y = int(rng.integers(60, PX - 60))
        cv2.rectangle(img, (0, y), (PX, y + 18), (128, 130, 132), -1)
    return img


def _agac(img, rng, n):
    for _ in range(n):
        x, y = rng.integers(0, PX, 2)
        cv2.circle(img, (int(x), int(y)), int(rng.integers(6, 14)), (40, 110, 55), -1)


def kare_uret(tur, rng):
    img = _zemin(rng)
    if tur == "plan":
        aci = 20.0
        adim_x, adim_y = 48, 40
        for i in range(-2, 14):
            for j in range(-2, 16):
                cx = 30 + i * adim_x * math.cos(math.radians(aci)) - j * adim_y * math.sin(math.radians(aci))
                cy = 10 + i * adim_x * math.sin(math.radians(aci)) + j * adim_y * math.cos(math.radians(aci))
                if not (-30 < cx < PX + 30 and -30 < cy < PX + 30):
                    continue
                renk = KIREMIT[rng.integers(3)] if rng.random() < KIREMIT_PAYI else GRI_CATI[rng.integers(3)]
                _bina(img, _kutu(cx, cy, 34, 26, aci), renk, rng)
        _agac(img, rng, 12)
    elif tur == "orta":
        aci0 = 20.0
        for _ in range(110):
            cx, cy = rng.uniform(-20, PX + 20, 2)
            w, h = rng.uniform(26, 46), rng.uniform(20, 32)
            renk = KIREMIT[rng.integers(3)] if rng.random() < KIREMIT_PAYI else GRI_CATI[rng.integers(3)]
            _bina(img, _kutu(cx, cy, w, h, aci0 + rng.uniform(-10, 10)), renk, rng)
        _agac(img, rng, 25)
    else:  # plansız
        for _ in range(170):
            cx, cy = rng.uniform(-20, PX + 20, 2)
            w, h = rng.uniform(16, 50), rng.uniform(14, 36)
            aci = rng.uniform(0, 90)
            renk = KIREMIT[rng.integers(3)] if rng.random() < KIREMIT_PAYI else GRI_CATI[rng.integers(3)]
            poly = _kutu(cx, cy, w, h, aci)
            if rng.random() < 0.4:   # L biçimi: ikinci kutu ekle
                poly2 = _kutu(cx + w / 2, cy + h / 2, w / 2, h, aci)
                _bina(img, poly2, renk, rng)
            _bina(img, poly, renk, rng)
        _agac(img, rng, 35)
    return img


def uydu_etkisi(img, keskinlik_sigma, parlaklik, yesil):
    x = img.astype(np.float64)
    x[..., 1] += yesil          # yeşil kayma
    x *= parlaklik
    x = np.clip(x, 0, 255).astype(np.uint8)
    if keskinlik_sigma > 0:
        x = cv2.GaussianBlur(x, (0, 0), keskinlik_sigma)
    return x


SOKAKLAR = {
    "plan-01": ("plan", 0.9, 1.05, 10),
    "orta-01": ("orta", 0.5, 0.92, 11),   # daha keskin uydu
    "pls-01": ("plansiz", 0.9, 1.0, 10),
}


def uret(hedef: Path, kare_sayisi=6, tohum=416):
    import pandas as pd
    rng = np.random.default_rng(tohum)
    satirlar = []
    for sid, (tur, sigma, parlak, yesil) in SOKAKLAR.items():
        d = hedef / "raw" / sid
        d.mkdir(parents=True, exist_ok=True)
        for t in range(1, kare_sayisi + 1):
            img = uydu_etkisi(kare_uret(tur, rng), sigma, parlak, yesil)
            yol = d / f"{sid}_t{t:02d}.png"
            cv2.imwrite(str(yol), img)
            p = config.CEKIRDEK_PAYI_PX
            satirlar.append({"kare_id": yol.stem, "sokak_id": sid, "sokak_adi": f"sentetik {tur}",
                             "dosya": str(yol.relative_to(hedef)), "piksel_m": config.PIKSEL_M,
                             "cekirdek_x0": p, "cekirdek_y0": p,
                             "cekirdek_x1": PX - p, "cekirdek_y1": PX - p,
                             "tarih": "sentetik", "uydu": f"S{sigma}", "kaynak_cozunurluk": 0.31,
                             "kose_tutarli": True})
    pd.DataFrame(satirlar).to_csv(hedef / "manifest.csv", index=False)
    return hedef / "manifest.csv"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--hedef", required=True)
    a = ap.parse_args()
    print(uret(Path(a.hedef)))
