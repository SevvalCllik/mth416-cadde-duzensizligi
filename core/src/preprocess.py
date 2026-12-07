"""Ön işleme: kalite kapısı ve ölçüm görüntüsü.

Zincir (devir raporundaki 4 adım):
  1. Renk dengesi            (Hafta 2)  gri yüzeyler nötr griye çekilir
  2. Gri yüzey normalizasyonu (Hafta 5)  gri yüzeylerin parlaklığı sabit hedefe
  3. Keskinlik eşitleme       (Hafta 4)  keskin sokaklara hafif Gauss
  4. Medyan 3x3               (Hafta 4)  sıkıştırma artıkları

1-2. adımdan çıkan renkli görüntü maske için (detect.py), 1-4. adımdan çıkan
gri görüntü ölçüm için kullanılır. İkisi bilerek ayrı tutulur: maske için
yapılan yumuşatma doku ölçümüne girmemeli.

Hedefler (gri yüzey ortalaması/sapması, keskinlik hedefi) bir kez kalibre
edilip referans.json'a yazılır ve sonra hiç değişmez. Böylece yeni bir sokak
eklenince eski sonuçlar değişmez.

    python -m src.preprocess --kalibre        # Referans v1'i oluştur
"""
import argparse
import datetime as dt
import json
from statistics import median
from typing import Dict, List

import cv2
import numpy as np

import config
from src import data_io as veri


class OnIslemeHatasi(Exception):
    pass


# --- Yardımcılar -----------------------------------------------------------
def gri_yuzey(bgr: np.ndarray) -> np.ndarray:
    """Değişmez yüzey maskesi: asfalt, beton (düşük doygunluk, orta parlaklık)."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    return ((hsv[..., 1] < config.GRI_S_MAX) & (hsv[..., 2] > config.GRI_V_MIN)
            & (hsv[..., 2] < config.GRI_V_MAX))


def keskinlik(bgr_veya_gri: np.ndarray) -> float:
    """Laplacian varyansı (yüksek = keskin)."""
    g = bgr_veya_gri
    if g.ndim == 3:
        g = cv2.cvtColor(g, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(g, cv2.CV_64F).var())


# --- 1. Renk dengesi -------------------------------------------------------
def renk_dengesi(bgr: np.ndarray) -> np.ndarray:
    g = gri_yuzey(bgr)
    if g.mean() < config.GRI_MIN:
        raise OnIslemeHatasi(f"renk dengesi için gri yüzey yetersiz (%{100 * g.mean():.1f})")
    x = bgr.astype(np.float64)
    m = x[g].mean(axis=0)                  # gri yüzeylerin B, G, R ortalaması
    x *= m.mean() / np.maximum(m, 1e-6)    # üç kanal ortak ortalamaya
    return np.clip(x, 0, 255).astype(np.uint8)


# --- 2. Gri yüzeye göre normalizasyon -------------------------------------
def gri_istatistik(bgr: np.ndarray):
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    L = lab[..., 0].astype(np.float64)
    g = gri_yuzey(bgr)
    if g.sum() < 50:
        raise OnIslemeHatasi("normalizasyon için gri yüzey yetersiz")
    return float(L[g].mean()), float(L[g].std())


def normalize(bgr: np.ndarray, hedef_ort: float, hedef_sapma: float) -> np.ndarray:
    """Gri yüzeylerin L ortalaması ve sapması hedefe çekilir; aynı doğrusal
    dönüşüm bütün kareye uygulanır (kareye göre germe yok)."""
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    L = lab[..., 0].astype(np.float64)
    mu, sd = gri_istatistik(bgr)
    lab[..., 0] = np.clip((L - mu) / max(sd, 1e-6) * hedef_sapma + hedef_ort, 0, 255).astype(np.uint8)
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


# --- 3. Keskinlik eşitleme -------------------------------------------------
def bulaniklastir(img: np.ndarray, sigma: float) -> np.ndarray:
    if sigma <= 0:
        return img
    return cv2.GaussianBlur(img, (0, 0), sigmaX=sigma, sigmaY=sigma)


def sigma_bul(goruntuler: List[np.ndarray], hedef: float) -> float:
    """Grubun ortanca keskinliği hedefe inene kadar sigma artırılır.

    Sigma kare başına değil grup (sokak = aynı uydu) başına bulunur; böylece
    aynı sokağın bütün karelerine aynı ayar uygulanır.
    """
    s = 0.0
    while s <= config.SIGMA_MAX + 1e-9:
        if median(keskinlik(bulaniklastir(g, s)) for g in goruntuler) <= hedef:
            return round(s, 2)
        s += config.SIGMA_ADIM
    return config.SIGMA_MAX


# --- Zincir ---------------------------------------------------------------
def adim_1_2(bgr: np.ndarray, ref: Dict) -> np.ndarray:
    return normalize(renk_dengesi(bgr), ref["gri_hedef"]["ort"], ref["gri_hedef"]["sapma"])


def olcum_goruntusu(bgr12: np.ndarray, sigma: float) -> np.ndarray:
    """3-4. adım; sonuç gri (luminans) ölçüm görüntüsü."""
    img = cv2.medianBlur(bulaniklastir(bgr12, sigma), config.MEDYAN_K)
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


# --- Kalite kapısı ---------------------------------------------------------
def kalite_kapisi(bgr: np.ndarray, kare: veri.Kare) -> Dict:
    """Ön işlemeden önceki kontroller. Geçemeyen kare analiz dışı kalır."""
    sonuc = {"kare_id": kare.kare_id, "gecti": True, "nedenler": [], "uyarilar": []}
    gri = float(gri_yuzey(bgr).mean())
    sonuc["gri_orani"] = round(gri, 4)
    if gri < config.GRI_MIN:
        sonuc["nedenler"].append(f"gri yüzey az (%{100 * gri:.1f})")
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    b, g, r = [bgr[..., i].astype(int) for i in range(3)]
    bitki = (2 * g - r - b) > config.BITKI_EXG
    golge = float(((hsv[..., 2] < config.GOLGE_V) & ~bitki).mean())
    sonuc["golge_orani"] = round(golge, 4)
    if golge > config.GOLGE_MAX:
        # Çalışma Raporu 1: %25'i geçen kare "ayrıca işaretlenir", dışarıda bırakılmaz.
        # 0,45 m'de apartman gölgesi ve koyu ağaç tacı bu oranı doğal olarak aşıyor.
        sonuc["uyarilar"].append(f"gölge oranı yüksek (%{100 * golge:.0f})")
    coz = kare.meta.get("kaynak_cozunurluk")
    try:
        if coz not in (None, "") and float(coz) > config.KAYNAK_COZ_MAX:
            sonuc["nedenler"].append(f"kaynak çözünürlük {coz} m > {config.KAYNAK_COZ_MAX}")
    except (TypeError, ValueError):
        pass
    if str(kare.meta.get("kose_tutarli", "")).lower() in {"false", "0"}:
        sonuc["nedenler"].append("mozaik dikişi: köşelerde farklı uydu/tarih")
    sonuc["gecti"] = not sonuc["nedenler"]
    return sonuc


# --- Kalibrasyon -----------------------------------------------------------
def referans_oku() -> Dict:
    if not config.REFERANS.exists():
        raise FileNotFoundError(
            f"{config.REFERANS} yok. Önce: python -m src.preprocess --kalibre")
    return json.loads(config.REFERANS.read_text(encoding="utf-8"))


def referans_yaz(ref: Dict):
    config.MODEL.mkdir(parents=True, exist_ok=True)
    config.REFERANS.write_text(json.dumps(ref, ensure_ascii=False, indent=2), encoding="utf-8")


def kalibre(kareler: List[veri.Kare] = None, yaz: bool = True) -> Dict:
    """Referans v1: gri yüzey hedefi ve keskinlik hedefi, mevcut karelerden bir kez."""
    kareler = kareler if kareler is not None else veri.manifest_oku()
    dengeli, istat = {}, []
    for k in kareler:
        try:
            bgr = veri.goruntu_oku(k.dosya)
            if not kalite_kapisi(bgr, k)["gecti"]:
                print(f"  kalibrasyon dışı (kalite kapısı): {k.kare_id}")
                continue
            d = renk_dengesi(bgr)
            istat.append(gri_istatistik(d))
            dengeli[k.kare_id] = (k.sokak_id, d)
        except Exception as e:
            print(f"  kalibrasyon dışı: {k.kare_id}: {e}")
    if not dengeli:
        raise OnIslemeHatasi("kalibrasyon için kullanılabilir kare yok")
    ort = float(np.mean([m for m, _ in istat]))
    sapma = float(np.mean([s for _, s in istat]))
    gruplar: Dict[str, List[np.ndarray]] = {}
    for sokak, d in dengeli.values():
        gruplar.setdefault(sokak, []).append(normalize(d, ort, sapma))
    sokak_keskinlik = {s: median(keskinlik(g) for g in gs) for s, gs in gruplar.items()}
    hedef = min(sokak_keskinlik.values())   # en bulanık sokak = hedef (bulanıklaştırma yalnız düşürür)
    ref = {
        "surum": "v1",
        "olusturma": dt.datetime.now().isoformat(timespec="seconds"),
        "sokaklar": sorted(gruplar),
        "kare_sayisi": len(dengeli),
        "gri_hedef": {"ort": round(ort, 3), "sapma": round(sapma, 3)},
        "keskinlik_hedefi": round(hedef, 2),
        "sokak_keskinligi": {s: round(v, 2) for s, v in sokak_keskinlik.items()},
        "sokak_sigma": {s: sigma_bul(gs, hedef) for s, gs in gruplar.items()},
        "esikler": {k: getattr(config, k) for k in (
            "PIKSEL_M", "GRI_S_MAX", "GRI_V_MIN", "GRI_V_MAX", "BITKI_EXG", "CANNY",
            "GLCM_PENCERE", "GLCM_SEVIYE", "MIN_ALAN_PX")},
    }
    if yaz:
        referans_yaz(ref)   # skor bölümü (varsa) silinir: eşikler değişti, skor yeniden kalibre edilmeli
    return ref


def main():
    ap = argparse.ArgumentParser(description="Ön işleme kalibrasyonu")
    ap.add_argument("--kalibre", action="store_true", help="Referans v1'i oluştur")
    a = ap.parse_args()
    if a.kalibre:
        ref = kalibre()
        print(json.dumps({k: ref[k] for k in ("sokaklar", "kare_sayisi", "gri_hedef",
                                              "keskinlik_hedefi", "sokak_sigma")},
                         ensure_ascii=False, indent=2))
        print(f"yazıldı: {config.REFERANS}")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
