"""Beş parametre (Çalışma Raporu 1, bölüm 2.5).

Her parametre aynı arayüze sahiptir: `fonksiyon(veri) -> {leke_id: değer}`.
Değer hesaplanamıyorsa NaN döner; hata fırlatırsa analiz.py yalnızca o
parametreyi "hata" olarak yazar, diğerleri çalışmaya devam eder.

Düzey: leke -> kare -> sokak. Kare ve sokak değeri, o birime SAYILAN
lekelerin ortancasıdır (tek uç leke sonucu uçurmasın diye).

  sikisiklik        en yakın komşu lekenin sınırına mesafe, m   (Hafta 6)
  kenar_yogunlugu   leke içi Canny pikseli / leke pikseli        (Hafta 6)
  yonelim_sapmasi   ana eksenin karedeki baskın açıdan sapması   (Hafta 6)
  doku_karisikligi  ~7 m pencerelerde GLCM kontrastı             (Hafta 7)
  sekil_duzeni      dikdörtgensellik: alan / en küçük dikdörtgen (Hafta 6)

Yönelim notu: açılar 90° periyotla ele alınır. Izgara düzeninde sokağa
paralel ve dik binalar aynı düzene aittir; 0-180° ile ölçülseydi dik bina
en düzensiz sayılırdı.
"""
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

import cv2
import numpy as np
from skimage.feature import graycomatrix, graycoprops

import config
from src.detect import Leke

NAN = float("nan")


@dataclass
class OlcumVerisi:
    olcum: np.ndarray            # 1-4. adımdan geçmiş gri görüntü
    etiket: np.ndarray           # int32 leke etiketleri (0 = arka plan)
    lekeler: List[Leke]
    maske: np.ndarray
    cekirdek: np.ndarray
    piksel_m: float = config.PIKSEL_M
    _kenar: Optional[np.ndarray] = field(default=None, repr=False)

    @property
    def kenarlar(self) -> np.ndarray:
        if self._kenar is None:
            self._kenar = cv2.Canny(self.olcum, *config.CANNY) > 0
        return self._kenar


def _kirp(v: OlcumVerisi, l: Leke, pay: int = 0):
    x, y, w, h = l.bbox
    H, W = v.etiket.shape
    x0, y0 = max(0, x - pay), max(0, y - pay)
    x1, y1 = min(W, x + w + pay), min(H, y + h + pay)
    return slice(y0, y1), slice(x0, x1)


# --- 1. Sıkışıklık -----------------------------------------------------------
def sikisiklik(v: OlcumVerisi) -> Dict[int, float]:
    """Her lekenin en yakın komşu lekenin sınırına mesafesi (m).

    Komşuluk karedeki bütün lekelere karşı hesaplanır (sayılmayanlar dahil),
    yoksa kenardaki komşu gözden kaçar ve mesafe uzun çıkar.
    """
    sonuc = {l.id: NAN for l in v.lekeler}
    if len(v.lekeler) < 2:
        return sonuc
    dolu = v.etiket > 0
    for l in v.lekeler:
        kendi = v.etiket == l.id
        diger = dolu & ~kendi
        dt = cv2.distanceTransform((~diger).astype(np.uint8), cv2.DIST_L2, 5)
        d = float(dt[kendi].min())               # 1 = komşu piksel (boşluk 0)
        sonuc[l.id] = max(d - 1.0, 0.0) * v.piksel_m
    return sonuc


# --- 2. Kenar yoğunluğu ------------------------------------------------------
def kenar_yogunlugu(v: OlcumVerisi) -> Dict[int, float]:
    """Leke içi kenar pikseli oranı. Leke dış çizgisi sayılmasın diye leke
    KENAR_ASINDIRMA_PX kadar aşındırılır."""
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (2 * config.KENAR_ASINDIRMA_PX + 1,) * 2)
    sonuc = {}
    for l in v.lekeler:
        sy, sx = _kirp(v, l, 1)
        ic = cv2.erode((v.etiket[sy, sx] == l.id).astype(np.uint8), k).astype(bool)
        n = int(ic.sum())
        sonuc[l.id] = float(v.kenarlar[sy, sx][ic].sum()) / n if n >= 20 else NAN
    return sonuc


# --- 3. Yönelim düzeni -------------------------------------------------------
def ana_eksen_acisi(kontur: np.ndarray) -> float:
    """Uzun kenarın açısı, derece, [0, 180)."""
    (_, _), (w, h), a = cv2.minAreaRect(kontur)
    if w < h:
        a += 90.0
    return a % 180.0


def baskin_aci(acilar, agirlik) -> tuple:
    """90° periyotlu açıların ağırlıklı dairesel ortalaması ve uyum (R, 0-1)."""
    phi = np.radians(np.asarray(acilar) % 90.0) * 4
    w = np.asarray(agirlik, float)
    C, S = (w * np.cos(phi)).sum(), (w * np.sin(phi)).sum()
    R = float(np.hypot(C, S) / max(w.sum(), 1e-9))
    return float(np.degrees(np.arctan2(S, C)) / 4 % 90.0), R


def yonelim_sapmasi(v: OlcumVerisi) -> Dict[int, float]:
    """Ana eksenin karedeki baskın açıdan sapması (0-45°). Kesik lekeler hariç."""
    sonuc = {l.id: NAN for l in v.lekeler}
    tam = [l for l in v.lekeler if not l.kesik]
    if len(tam) < 2:
        return sonuc
    acilar = {l.id: ana_eksen_acisi(l.kontur) for l in tam}
    dom, _ = baskin_aci(list(acilar.values()), [l.alan_px for l in tam])
    for i, a in acilar.items():
        sonuc[i] = abs(((a - dom + 45.0) % 90.0) - 45.0)
    return sonuc


# --- 4. Doku karışıklığı -----------------------------------------------------
def doku_karisikligi(v: OlcumVerisi) -> Dict[int, float]:
    """~7 m'lik pencerelerde GLCM kontrastı, leke içinde ortalanır.

    Pencerenin en az GLCM_MASKE_MIN kadarı aynı lekedeyse pencere o lekeye
    yazılır. 45 cm çözünürlükte bu, kiremit değil komşu çatıların karışımını ölçer.
    """
    p, adim = config.GLCM_PENCERE, config.GLCM_ADIM
    q = (v.olcum.astype(np.uint16) * config.GLCM_SEVIYE // 256).astype(np.uint8)
    H, W = q.shape
    toplam, sayi = {}, {}
    acilar = [0, np.pi / 4, np.pi / 2, 3 * np.pi / 4]
    esik = config.GLCM_MASKE_MIN * p * p
    for y in range(0, H - p + 1, adim):
        for x in range(0, W - p + 1, adim):
            e = v.etiket[y:y + p, x:x + p].ravel()
            e = e[e > 0]
            if e.size < esik:
                continue
            ids, n = np.unique(e, return_counts=True)
            if n.max() < esik:
                continue
            lid = int(ids[n.argmax()])
            G = graycomatrix(q[y:y + p, x:x + p], [1], acilar, levels=config.GLCM_SEVIYE,
                             symmetric=True, normed=True)
            c = float(graycoprops(G, "contrast").mean())
            toplam[lid] = toplam.get(lid, 0.0) + c
            sayi[lid] = sayi.get(lid, 0) + 1
    return {l.id: (toplam[l.id] / sayi[l.id] if l.id in sayi else NAN) for l in v.lekeler}


# --- 5. Şekil düzeni ---------------------------------------------------------
def sekil_duzeni(v: OlcumVerisi) -> Dict[int, float]:
    """Dikdörtgensellik = alan / en küçük çevreleyen dikdörtgenin alanı.
    Kenarda kesilmiş lekelerde şekil eksik olduğu için NaN."""
    sonuc = {}
    for l in v.lekeler:
        if l.kesik:
            sonuc[l.id] = NAN
            continue
        (_, _), (w, h), _ = cv2.minAreaRect(l.kontur)
        sonuc[l.id] = float(cv2.contourArea(l.kontur) / (w * h)) if w * h > 0 else NAN
    return sonuc


# Kayıt: yeni parametre eklemek için buraya bir satır ve config.PARAMETRELER'e yön.
PARAMETRELER: Dict[str, Callable[[OlcumVerisi], Dict[int, float]]] = {
    "sikisiklik": sikisiklik,
    "kenar_yogunlugu": kenar_yogunlugu,
    "yonelim_sapmasi": yonelim_sapmasi,
    "doku_karisikligi": doku_karisikligi,
    "sekil_duzeni": sekil_duzeni,
}
assert set(PARAMETRELER) == set(config.PARAMETRELER)


# --- Kontrol ölçüleri (skora girmez, raporda tutarlılık için) ---------------
def kontrol_olculeri(v: OlcumVerisi) -> Dict[str, float]:
    sayilan = [l for l in v.lekeler if l.sayildi]
    cek = v.cekirdek
    out = {
        "kaplama_orani": float((v.maske & cek).sum() / max(cek.sum(), 1)),
        "bitisik_orani": (float(sum(l.alan_px for l in sayilan if l.bitisik)
                                / max(sum(l.alan_px for l in sayilan), 1)) if sayilan else NAN),
        "leke_sayisi": len(sayilan),
    }
    tam = [l for l in v.lekeler if not l.kesik]
    if len(tam) >= 2:
        dom, R = baskin_aci([ana_eksen_acisi(l.kontur) for l in tam], [l.alan_px for l in tam])
        out.update({"baskin_aci": dom, "yonelim_uyumu": R})
    gx = cv2.Sobel(v.olcum, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(v.olcum, cv2.CV_64F, 0, 1, ksize=3)
    sec = v.kenarlar & v.maske
    if sec.sum() >= 50:
        th = np.arctan2(gy[sec], gx[sec]) * 4
        out["kenar_yon_uyumu"] = float(np.hypot(np.cos(th).mean(), np.sin(th).mean()))
    return out


def sekil_dolgunlugu(l: Leke) -> float:
    hull = cv2.convexHull(l.kontur)
    ha = cv2.contourArea(hull)
    return float(cv2.contourArea(l.kontur) / ha) if ha > 0 else NAN
