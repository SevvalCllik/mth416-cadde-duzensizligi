"""Cadde mozaikleri: ham, eksenli ve bina tespitli (kare numarası yazmadan, kalın eksenle).

    python tools/mozaikler.py --hedef output/mozaik

Önce `python -m src.main` çalışmış olmalı (bina tespiti ara görüntüleri gerekir).
Üretilenler (her cadde için):
  <id>_mozaik.png               kareler birleştirilmiş
  <id>_mozaik_eksenli.png       + kalın sarı cadde ekseni, camgöbeği ±30 m arama sınırı
  <id>_bina_tespiti_mozaik.png  bina tespiti görüntüleri birleştirilmiş + eksen
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from src import sokak, veri  # noqa: E402

SARI, CAMGOBEGI = (0, 255, 255), (255, 255, 0)


def yerlestir(ids, goruntuler, eks):
    h, w = next(g for g in goruntuler if g is not None).shape[:2]
    x0, y0, x1, y1 = sokak._mozaik_cercevesi(eks, ids, (h, w))
    tuval = np.zeros((y1 - y0, x1 - x0, 3), np.uint8)
    for k, img in zip(ids, goruntuler):
        if img is None:
            continue
        xs = int(round(eks[k].merkez[0] - w / 2)) - x0
        ys = int(round(eks[k].merkez[1] - h / 2)) - y0
        tuval[ys:ys + h, xs:xs + w] = img
    cizgi = sokak.eksen_cizgisi(eks, (h, w)) - [x0, y0]
    return tuval, cizgi


def eksen_ciz(tuval, cizgi, sinir=True):
    """Sarı eksen: kalınlığı görüntünün kısa kenarına göre (küçültülünce de belirgin kalsın), koyu konturlu."""
    out = tuval.copy()
    k = max(6, round(min(out.shape[:2]) / 110))
    if sinir:
        menzil = config.CEPHE_MAX_M / config.PIKSEL_M
        for yan in (1, -1):
            kenar = [A + yan * menzil * n for A, n in sokak._isin_kokleri(cizgi, 8)]
            if len(kenar) > 1:
                cv2.polylines(out, [np.array(kenar).round().astype(np.int32)], False, CAMGOBEGI,
                              max(2, k // 3), cv2.LINE_AA)
    c = [cizgi.round().astype(np.int32)]
    cv2.polylines(out, c, False, (25, 25, 25), k + max(4, k // 2), cv2.LINE_AA)
    cv2.polylines(out, c, False, SARI, k, cv2.LINE_AA)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hedef", default=str(config.CIKTI / "mozaik"))
    a = ap.parse_args()
    hedef = Path(a.hedef)
    hedef.mkdir(parents=True, exist_ok=True)
    cizgiler = {s["id"]: s.get("cizgi") or [] for s in
                json.loads(config.SOKAKLAR.read_text(encoding="utf-8"))["sokaklar"]}
    kareler = veri.manifest_oku()
    for g in sorted({k.sokak_id for k in kareler}):
        grup = sorted((k for k in kareler if k.sokak_id == g), key=lambda k: k.kare_id)
        ids = [k.kare_id for k in grup]
        eks = sokak.eksen_cografi(grup, cizgiler[g])
        ham, cizgi = yerlestir(ids, [veri.goruntu_oku(k.dosya) for k in grup], eks)
        tespit = [cv2.imread(str(config.ARA / g / f"{i}_lekeler.png")) for i in ids]
        tes, _ = yerlestir(ids, tespit, eks)
        cv2.imwrite(str(hedef / f"{g}_mozaik.png"), ham)
        cv2.imwrite(str(hedef / f"{g}_mozaik_eksenli.png"), eksen_ciz(ham, cizgi))
        cv2.imwrite(str(hedef / f"{g}_bina_tespiti_mozaik.png"), eksen_ciz(tes, cizgi, sinir=False))
        print(f"[{g}] {len(ids)} kare -> {ham.shape[1]}x{ham.shape[0]}")


if __name__ == "__main__":
    main()
