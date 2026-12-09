"""Açıklama görselleri: bilateral filtrenin nedeni ve cephe ışınları.

    python tools/aciklama_gorselleri.py

Önce `python -m src.main` çalışmış olmalı (binalar.csv gerekir).
Üretilenler (output/isleme_ornekleri/):
  5_bilateral_neden.png   filtresiz / Gauss / bilateral görüntü ve her birinden çıkan çatı maskesi
  6_cephe_isinlari.png    Fevzipaşa Cd.'de eksenden gönderilen dik ışınlar ve seçilen cephe binaları
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
from src import detect, preprocess, sokak, veri  # noqa: E402
from isleme_ornekleri import _baslik, _izgara, cephe_kesiti  # noqa: E402

SARI, YESIL, TURUNCU, KIRMIZI, GRI = (0, 255, 255), (80, 255, 80), (0, 140, 255), (60, 60, 255), (150, 150, 150)


def bilateral_neden(ref, kareler, giren, hedef):
    kid, (x, y, s) = cephe_kesiti(giren, "kar-01", 220)
    b12 = preprocess.adim_1_2(veri.goruntu_oku(kareler[kid].dosya), ref)
    d, sc, ss = config.BILATERAL
    gau = cv2.GaussianBlur(b12, (0, 0), 2.0)
    bil = cv2.bilateralFilter(b12, d, sc, ss)

    def maske(img):
        p = detect.cati_maskesi(img)
        return cv2.cvtColor((p["kiremit"] | p["gri_cati"]).astype(np.uint8) * 255, cv2.COLOR_GRAY2BGR)

    def bk(img):
        return cv2.resize(img[y:y + s, x:x + s], None, fx=1.4, fy=1.4, interpolation=cv2.INTER_NEAREST)

    p = [_baslik(bk(b12), "On islenmis (filtre yok)"), _baslik(bk(gau), "Gauss bulaniklastirma"),
         _baslik(bk(bil), "Bilateral filtre"), _baslik(bk(maske(b12)), "Maske: delikli, kumlu"),
         _baslik(bk(maske(gau)), "Maske: sinirlar tasar"), _baslik(bk(maske(bil)), "Maske: dolu, sinir net")]
    cv2.imwrite(str(hedef / "5_bilateral_neden.png"), _izgara(p, 3))


def cephe_isinlari(ref, kareler, giren, hedef, sid="kar-01"):
    grup = sorted([q for q in kareler.values() if q.sokak_id == sid], key=lambda q: q.kare_id)
    ids = [q.kare_id for q in grup]
    cizgi = {s["id"]: s["cizgi"] for s in json.loads(config.SOKAKLAR.read_text(encoding="utf-8"))["sokaklar"]}[sid]
    eks = sokak.eksen_cografi(grup, cizgi)
    h = w = 512
    x0, y0, x1, y1 = sokak._mozaik_cercevesi(eks, ids, (h, w))
    tuval = np.zeros((y1 - y0, x1 - x0), np.int32)
    kaps = np.zeros(tuval.shape, bool)
    img = np.zeros((y1 - y0, x1 - x0, 3), np.uint8)
    g, kimlik = 0, {}
    gset = set(zip(giren.kare_id, giren.leke_id))
    for q in grup:
        b2 = preprocess.adim_1_2(veri.goruntu_oku(q.dosya), ref)
        t = detect.tespit(b2, q)
        e = eks[q.kare_id]
        xs = int(round(e.merkez[0] - w / 2)) - x0
        ys = int(round(e.merkez[1] - h / 2)) - y0
        img[ys:ys + h, xs:xs + w] = b2
        kaps[ys:ys + h, xs:xs + w] = True
        for l in t["lekeler"]:
            if sokak.en_yakin_kare(eks, sokak.sokak_koordinati(e, l.cx, l.cy)) != q.kare_id:
                continue
            g += 1
            kimlik[g] = (q.kare_id, l.id)
            cv2.drawContours(tuval, [l.kontur + np.array([xs, ys])], -1, g, cv2.FILLED)
    vis = (img * 0.55).astype(np.uint8)
    for gg, kl in kimlik.items():
        cs, _ = cv2.findContours((tuval == gg).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(vis, cs, -1, YESIL if kl in gset else GRI, 2 if kl in gset else 1)
    cz = sokak.eksen_cizgisi(eks) - [x0, y0]
    menzil = int(config.CEPHE_MAX_M / config.PIKSEL_M)
    for A, nrm in sokak._isin_kokleri(cz, 14):
        for yan in (1, -1):
            son, renk = None, TURUNCU
            for r in range(menzil + 1):
                px, py = (A + yan * r * nrm).round().astype(int)
                if not (0 <= px < tuval.shape[1] and 0 <= py < tuval.shape[0]) or not kaps[py, px]:
                    renk, son = KIRMIZI, (px, py)
                    break
                if tuval[py, px] > 0:
                    renk, son = YESIL, (px, py)
                    break
                son = (px, py)
            cv2.line(vis, tuple(A.round().astype(int)), son, renk, 1, cv2.LINE_AA)
            cv2.circle(vis, son, 2, renk, -1)
    c = [cz.round().astype(np.int32)]
    cv2.polylines(vis, c, False, (25, 25, 25), 7, cv2.LINE_AA)
    cv2.polylines(vis, c, False, SARI, 4, cv2.LINE_AA)
    mid = cz[len(cz) // 2].astype(int)
    r0 = 260
    kes = vis[max(mid[1] - r0, 0):mid[1] + r0, max(mid[0] - r0, 0):mid[0] + r0]
    kes = cv2.resize(kes, None, fx=1.3, fy=1.3)
    lej = np.full((5 * 26 + 12, kes.shape[1], 3), 30, np.uint8)
    for i, (txt, rk) in enumerate([("Sari: cadde ekseni", SARI),
                                   ("Yesil isin: binaya carpti (yesil sinir: cephe binasi)", YESIL),
                                   ("Turuncu isin: 30 m icinde bina yok", TURUNCU),
                                   ("Kirmizi isin: goruntu olmayan alana cikti, iptal (siyah: goruntu yok)", KIRMIZI),
                                   ("Gri sinir: arkada kaldi, olculmez", GRI)]):
        cv2.putText(lej, txt, (10, 24 + i * 26),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, rk, 1, cv2.LINE_AA)
    cv2.imwrite(str(hedef / "6_cephe_isinlari.png"), np.vstack([kes, lej]))


def main():
    hedef = config.CIKTI / "isleme_ornekleri"
    hedef.mkdir(parents=True, exist_ok=True)
    ref = preprocess.referans_oku()
    kareler = {k.kare_id: k for k in veri.manifest_oku()}
    b = pd.read_csv(config.SONUC / "binalar.csv")
    giren = b[b.olcume_giren.astype(bool)]
    bilateral_neden(ref, kareler, giren, hedef)
    cephe_isinlari(ref, kareler, giren, hedef)
    print(f"-> {hedef}")


if __name__ == "__main__":
    main()
