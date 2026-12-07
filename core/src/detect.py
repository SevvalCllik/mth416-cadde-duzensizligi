"""Bina (yapı lekesi) tespiti: eşik + morfoloji + kontur.

  HSV ile bitki ve gölge maskesi          (Hafta 2)
  Kiremit tonu eşiği (+ istenirse gri çatı için Otsu) (Hafta 5)
  Açma-kapama, delik doldurma, küçük leke eleme (Hafta 4)
  Kontur bulma                            (Hafta 6)

Varsayılan olarak yalnızca kiremit çatılar alınır (config.CATI_TURLERI).

Bu yöntem bitişik binaları ayıramaz: birden çok binanın birleştiği büyük
lekeler oluşur. Bu yüzden ölçüm birimine "yapı lekesi" (tek bina ya da
bitişik bina grubu) denir; 500 m²'den büyük lekeler `bitisik` diye
işaretlenir. Bu durum raporun sınırlılıklar bölümünde yazılıdır.

Sayım kuralı:
  * Manifest'te çekirdek bölge varsa: leke yalnızca ağırlık merkezi çekirdekteyse
    o kareye sayılır (her leke tam bir kez sayılır).
  * Yoksa: kare kenarına KENAR_PAYI_PX'den yakın leke sayılmaz.
"""
from dataclasses import dataclass
from typing import Dict, List

import cv2
import numpy as np

import config
from src import data_io as veri


@dataclass
class Leke:
    id: int
    kontur: np.ndarray
    alan_px: int
    alan_m2: float
    cx: float
    cy: float
    bbox: tuple          # x, y, w, h
    sayildi: bool        # bu kareye sayılıyor mu (çekirdek / kenar payı kuralı)
    kesik: bool          # görüntü kenarında kesilmiş mi (şekli eksik)
    bitisik: bool        # >= BITISIK_M2: büyük olasılıkla birden çok bina
    cephe: bool = True   # sokağa cephesi var mı (sokak ekseni bulunamazsa hepsi True)


def maske_goruntusu(bgr12: np.ndarray) -> np.ndarray:
    """Maske için agresif yumuşatma serbest; ölçüm görüntüsünde kullanılmaz."""
    d, sc, ss = config.BILATERAL
    return cv2.bilateralFilter(bgr12, d, sc, ss)


def cati_maskesi(img: np.ndarray) -> Dict[str, np.ndarray]:
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    H, S, V = [hsv[..., i].astype(int) for i in range(3)]
    b, g, r = [img[..., i].astype(int) for i in range(3)]
    bitki = (2 * g - r - b) > config.BITKI_EXG                  # ExG
    golge = (V < config.GOLGE_V) & ~bitki
    kalan = ~bitki & ~golge
    kiremit = kalan & ((H <= config.KIREMIT_H_ALT) | (H >= config.KIREMIT_H_UST)) & (S > config.KIREMIT_S)
    gri = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    aday = kalan & ~kiremit
    gri_cati = np.zeros_like(aday)
    if "gri" in config.CATI_TURLERI and aday.sum() >= 100:
        t, _ = cv2.threshold(gri[aday].reshape(-1, 1), 0, 255,
                             cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        gri_cati = aday & (gri > t)
    m = (kiremit | gri_cati).astype(np.uint8)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (config.MORF_K, config.MORF_K))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)
    return {"maske": m.astype(bool), "bitki": bitki, "golge": golge,
            "kiremit": kiremit, "gri_cati": gri_cati}


def cekirdek_maskesi(shape, kare: veri.Kare) -> np.ndarray:
    h, w = shape[:2]
    c = np.zeros((h, w), bool)
    if kare.cekirdek:
        x0, y0, x1, y1 = kare.cekirdek
        c[max(0, y0):min(h, y1), max(0, x0):min(w, x1)] = True
    else:
        p = config.KENAR_PAYI_PX
        c[p:h - p, p:w - p] = True
    return c


def lekeler(maske: np.ndarray, kare: veri.Kare):
    """Konturlardan yapı lekeleri; delikler doldurulur, küçükler elenir."""
    h, w = maske.shape
    konturlar, _ = cv2.findContours(maske.astype(np.uint8), cv2.RETR_EXTERNAL,
                                    cv2.CHAIN_APPROX_NONE)
    adaylar = []
    for c in konturlar:
        alan = cv2.contourArea(c)
        if alan < config.MIN_ALAN_PX:
            continue
        M = cv2.moments(c)
        if M["m00"] == 0:
            continue
        adaylar.append((M["m01"] / M["m00"], M["m10"] / M["m00"], c))
    adaylar.sort(key=lambda t: (round(t[0] / 40), t[1]))   # yukarıdan aşağı, soldan sağa numara
    etiket = np.zeros((h, w), np.int32)
    sonuc: List[Leke] = []
    p = config.KENAR_PAYI_PX
    for i, (cy, cx, c) in enumerate(adaylar, 1):
        cv2.drawContours(etiket, [c], -1, i, thickness=cv2.FILLED)
        x, y, bw, bh = cv2.boundingRect(c)
        kesik = x <= 0 or y <= 0 or x + bw >= w or y + bh >= h
        if kare.cekirdek:
            x0, y0, x1, y1 = kare.cekirdek
            sayildi = x0 <= cx < x1 and y0 <= cy < y1
        else:
            sayildi = x >= p and y >= p and x + bw <= w - p and y + bh <= h - p
        alan_px = int((etiket == i).sum())
        sonuc.append(Leke(
            id=i, kontur=c, alan_px=alan_px, alan_m2=alan_px * kare.piksel_m ** 2,
            cx=float(cx), cy=float(cy), bbox=(x, y, bw, bh), sayildi=bool(sayildi),
            kesik=bool(kesik), bitisik=alan_px * kare.piksel_m ** 2 >= config.BITISIK_M2))
    return etiket, sonuc


def tespit(bgr12: np.ndarray, kare: veri.Kare) -> Dict:
    parcalar = cati_maskesi(maske_goruntusu(bgr12))
    etiket, lk = lekeler(parcalar["maske"], kare)
    parcalar.update({"etiket": etiket, "lekeler": lk,
                     "cekirdek": cekirdek_maskesi(bgr12.shape, kare)})
    return parcalar


def bindirme(bgr: np.ndarray, sonuc: Dict, eksen=None) -> np.ndarray:
    """Kontrol görüntüsü: ölçüme giren cephe lekeleri yeşil (bitişik grup turuncu),
    diğer lekeler gri, sokak ekseni sarı; numaralı."""
    out = bgr.copy()
    if eksen is not None:
        P, d = np.array(eksen.nokta), np.array(eksen.yon) * 1000
        cv2.line(out, tuple((P - d).astype(int)), tuple((P + d).astype(int)), (0, 255, 255), 1)
    if sonuc.get("cekirdek") is not None:
        ys, xs = np.where(sonuc["cekirdek"])
        if len(xs):
            cv2.rectangle(out, (int(xs.min()), int(ys.min())), (int(xs.max()), int(ys.max())),
                          (255, 255, 0), 1)
    for l in sonuc["lekeler"]:
        giren = l.sayildi and l.cephe
        renk = (0, 255, 0) if giren else (160, 160, 160)
        if giren and l.bitisik:
            renk = (0, 165, 255)
        cv2.drawContours(out, [l.kontur], -1, renk, 1)
        if not giren:
            continue
        cv2.putText(out, str(l.id), (int(l.cx) - 6, int(l.cy) + 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(out, str(l.id), (int(l.cx) - 6, int(l.cy) + 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 0, 0), 1, cv2.LINE_AA)
    return out
