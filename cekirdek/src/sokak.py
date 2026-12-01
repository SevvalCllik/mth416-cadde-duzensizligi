"""Sokak ekseni ve cephe binaları.

Eksen iki yoldan biriyle bulunur:
  A) Konumlu kareler (tools/fetch_esri.py'nin manifest'i, bbox_3857 sütunu):
     her karenin Web Mercator kutusu ve streets.json'daki OSM çizgisi
     bilindiği için eksen doğrudan piksele çevrilir (eksen_cografi).
  B) Konumsuz kareler (eldeki eski indirme): aşağıdaki şablon eşleştirme.

B) Kareler sokak boyunca döndürülmüş bir ızgaraya dizilmiş: 2 sütun x 3 sıra,
sokak iki sütunun ortasından geçiyor (t01 t02 / t03 t04 / t05 t06). Komşu
kareler biraz üst üste bindiği için birbirine göre konumları şablon
eşleştirmeyle (Hafta 3, OpenCV matchTemplate) bulunur:

  1. Sokak yönündeki komşu çiftler (t01->t03, t02->t04, ...) eşleştirilir;
     kaymaların ortancası sokak yönü vektörü u olur.
  2. Sütunlar arası vektör v, u'ya diktir (aynı uzunluk).
  3. Sokak ekseni her karede: kare merkezi + (0,5 - sütun) * v noktasından,
     u yönünde geçen doğru.

Cephe binası (Çalışma Raporu 1): sokağa sağdan ve soldan teğet olan, yani
sokakla arasında başka bina olmayan ilk sıra. Eksenden iki yana dik ışınlar
gönderilir; her ışının CEPHE_MAX_M içinde ilk çarptığı leke cephe binasıdır.

Aynı bina komşu iki karede görünebilir; bir leke, ağırlık merkezi hangi
karenin merkezine en yakınsa yalnızca o kareye sayılır (çakışma çözümü).
"""
import json
import math
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional

import cv2
import numpy as np

import config


@dataclass
class Eksen:
    kare_id: str
    sira: int            # 0, 1, 2 (sokak boyunca)
    sutun: int           # 0, 1
    merkez: tuple        # karenin merkezinin sokak koordinatı (t01 merkezi = 0,0), piksel
    nokta: tuple         # eksenin karedeki bir noktası (piksel)
    yon: tuple           # birim vektör (sokak yönü)
    u: tuple
    v: tuple


R_MERC = 6378137.0


def merc(lon, lat):
    return (R_MERC * math.radians(lon),
            R_MERC * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def _bbox(k):
    b = k.meta.get("bbox_3857") if hasattr(k, "meta") else None
    if not isinstance(b, str):
        return None
    v = [float(x) for x in b.split(";")]
    return v if len(v) == 4 else None


def cografi_mi(kareler) -> bool:
    return len(kareler) > 0 and all(_bbox(k) is not None for k in kareler)


def eksen_cografi(kareler, cizgi_lonlat, boyut=(512, 512)) -> Optional[Dict]:
    """Konumlu kareler için eksen: Mercator kutusu + OSM çizgisi -> piksel.

    Sokak koordinatı = ortak Mercator piksel ızgarası (ilk karenin merkezi 0,0;
    y aşağı). Eksen bir kırık çizgidir; her karede en yakın noktası ve yerel
    yönü Eksen kaydına yazılır.
    """
    if len(cizgi_lonlat) < 2 or not cografi_mi(kareler):
        return None
    h, w = boyut
    b0 = _bbox(kareler[0])
    m = (b0[2] - b0[0]) / w                       # Mercator m / piksel
    ox, oy = (b0[0] + b0[2]) / 2, (b0[1] + b0[3]) / 2

    def px(x, y):
        return np.array([(x - ox) / m, -(y - oy) / m])
    cizgi = np.array([px(*merc(lon, lat)) for lon, lat in cizgi_lonlat])
    out = {}
    for n, k in enumerate(kareler):
        b = _bbox(k)
        c = px((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        ayak, yon = _en_yakin(cizgi, c)
        out[k.kare_id] = Eksen(k.kare_id, n, 0, tuple(map(float, c)),
                               tuple(map(float, ayak - c + [w / 2, h / 2])),
                               tuple(map(float, yon)), tuple(map(float, yon)),
                               (float(-yon[1]), float(yon[0])))
    out["_izgara"] = {"kaynak": "manifest bbox_3857 + streets.json (OSM)",
                      "cizgi": cizgi, "m_merc_px": m}
    return out


def _en_yakin(cizgi, c):
    """Kırık çizginin c'ye en yakın noktası ve o parçanın birim yönü."""
    en = (np.inf, None, None)
    for a, b in zip(cizgi[:-1], cizgi[1:]):
        d = b - a
        L = float(np.dot(d, d)) or 1.0
        t = min(max(float(np.dot(c - a, d)) / L, 0.0), 1.0)
        q = a + t * d
        r = float(np.hypot(*(c - q)))
        if r < en[0]:
            en = (r, q, d / math.sqrt(L))
    return en[1], en[2]


def eksen_cizgisi(eks: Dict, boyut=(512, 512)) -> np.ndarray:
    """Eksen, sokak koordinatında kırık çizgi olarak (A: OSM çizgisi, B: uzun doğru)."""
    iz = eks.get("_izgara", {})
    if "cizgi" in iz:
        return np.asarray(iz["cizgi"], float)
    h, w = boyut
    kids = [k for k in eks if not k.startswith("_")]
    e = eks[kids[0]]
    P = np.array(e.merkez) + np.array(e.nokta) - [w / 2, h / 2]
    d = np.array(e.yon)
    uzun = 4 * int(np.hypot(h, w)) * max(1, len(kids))
    return np.array([P - uzun * d, P + uzun * d])


def _isin_kokleri(cizgi: np.ndarray, adim: float):
    """Çizgi boyunca eşit aralıklı noktalar ve her birinde birim normal."""
    for a, b in zip(cizgi[:-1], cizgi[1:]):
        d = b - a
        L = float(np.hypot(*d))
        if L == 0:
            continue
        d = d / L
        n = np.array([-d[1], d[0]])
        for s in np.arange(0, L, adim):
            yield a + s * d, n


def _eslestir(A: np.ndarray, B: np.ndarray, p: int = 32):
    """A'nın kenar yamalarını B'de arar; (skor, B'nin sol üstünün A'daki konumu)."""
    H, W = A.shape
    best = (-1.0, (0, 0))
    konumlar = [(y, x) for y in range(0, H - p + 1, p) for x in (0, W - p)]
    konumlar += [(x, y) for (y, x) in konumlar]
    for y, x in konumlar:
        t = A[y:y + p, x:x + p]
        if t.std() < 8:
            continue
        r = cv2.matchTemplate(B, t, cv2.TM_CCOEFF_NORMED)
        _, mv, _, ml = cv2.minMaxLoc(r)
        if mv > best[0]:
            best = (float(mv), (x - ml[0], y - ml[1]))
    return best


def _gecerli(skor, ofset):
    n = float(np.hypot(*ofset))
    return skor >= config.ESLESME_MIN and config.IZGARA_ADIM_MIN <= n <= config.IZGARA_ADIM_MAX


def izgara_bul(griler: List[np.ndarray]) -> Optional[Dict]:
    """6 karenin (t01..t06 sırasıyla) ızgara vektörleri u, v. Bulunamazsa None."""
    n = len(griler)
    adaylar, kayit = [], []
    for i in range(n - 2):                       # sokak yönündeki komşular: i -> i+2
        if griler[i] is None or griler[i + 2] is None:
            continue
        for a, b, isaret in ((i, i + 2, 1), (i + 2, i, -1)):
            skor, (dx, dy) = _eslestir(griler[a], griler[b])
            kayit.append({"cift": f"t{a + 1:02d}->t{b + 1:02d}", "skor": round(skor, 3),
                          "ofset": [int(dx), int(dy)]})
            if _gecerli(skor, (dx, dy)):
                adaylar.append((isaret * dx, isaret * dy))
    if len(adaylar) < 2:
        return None
    u = np.median(np.array(adaylar, float), axis=0)
    # sütunlar arası vektör: u'ya dik; yönü karşı sütun eşleşmelerinden, yoksa (u_y, -u_x)
    v = np.array([u[1], -u[0]])
    oy = 0
    for i in range(0, n - 1, 2):
        if griler[i] is None or griler[i + 1] is None:
            continue
        skor, ofs = _eslestir(griler[i], griler[i + 1])
        kayit.append({"cift": f"t{i + 1:02d}->t{i + 2:02d}", "skor": round(skor, 3),
                      "ofset": [int(ofs[0]), int(ofs[1])]})
        if _gecerli(skor, ofs):
            oy += 1 if np.dot(ofs, v) > 0 else -1
    if oy < 0:
        v = -v
    return {"u": u, "v": v, "n_gecerli": len(adaylar), "eslesmeler": kayit}


def eksenler(kare_idleri: List[str], griler: List[np.ndarray], boyut=(512, 512)) -> Optional[Dict[str, Eksen]]:
    iz = izgara_bul(griler)
    if iz is None:
        return None
    u, v = iz["u"], iz["v"]
    yon = u / np.linalg.norm(u)
    h, w = boyut
    out = {}
    for n, kid in enumerate(kare_idleri):
        sira, sutun = n // 2, n % 2
        merkez = sira * u + sutun * v
        nokta = np.array([w / 2, h / 2]) + (0.5 - sutun) * v
        out[kid] = Eksen(kid, sira, sutun, tuple(map(float, merkez)), tuple(map(float, nokta)),
                         tuple(map(float, yon)), tuple(map(float, u)), tuple(map(float, v)))
    out["_izgara"] = iz
    return out


def ekseni_iyilestir(eks: Dict[str, Eksen], kare_idleri, yol_maskeleri, boyut=(512, 512)) -> Dict:
    """Izgaradan gelen düz ekseni görüntüdeki yol yüzeyine oturtur.

    Eksen ±EKSEN_KAYMA_PX kaydırılır ve ±EKSEN_ACI_DER döndürülür; eksen
    boyunca ~4 m genişliğindeki şeritte yol (gri yüzey) oranı en yüksek olan
    seçilir. Sonuç bütün karelere aynı doğru olarak uygulanır.
    """
    h, w = boyut
    ilk = eks[kare_idleri[0]]
    P0 = np.array(ilk.merkez) + np.array(ilk.nokta) - [w / 2, h / 2]
    d0 = np.array(ilk.yon)
    merk = {k: np.array(eks[k].merkez) for k in kare_idleri}
    uzun = 3 * int(np.hypot(h, w))
    s = np.arange(-uzun, uzun, 2.0)
    b = np.arange(-4, 5, 2.0)

    def skor(P, d):
        n = np.array([-d[1], d[0]])
        pts = (P[None, None, :] + s[:, None, None] * d + b[None, :, None] * n).reshape(-1, 2)
        top, say = 0.0, 0
        for k in kare_idleri:
            if k not in yol_maskeleri:
                continue
            q = pts - merk[k] + [w / 2, h / 2]
            ic = (q[:, 0] >= 0) & (q[:, 0] < w) & (q[:, 1] >= 0) & (q[:, 1] < h)
            if ic.any():
                qi = q[ic].astype(int)
                top += float(yol_maskeleri[k][qi[:, 1], qi[:, 0]].sum())
                say += int(ic.sum())
        return top / say if say > 200 else -1.0

    taban = skor(P0, d0)
    en_iyi = (taban, 0.0, 0.0)
    for aci in np.arange(-config.EKSEN_ACI_DER, config.EKSEN_ACI_DER + 1e-9, 0.5):
        r = np.radians(aci)
        d = np.array([d0[0] * np.cos(r) - d0[1] * np.sin(r), d0[0] * np.sin(r) + d0[1] * np.cos(r)])
        n = np.array([-d[1], d[0]])
        for kay in range(-config.EKSEN_KAYMA_PX, config.EKSEN_KAYMA_PX + 1, 2):
            sc = skor(P0 + kay * n, d)
            if sc > en_iyi[0] + 1e-9:
                en_iyi = (sc, float(aci), float(kay))
    sc, aci, kay = en_iyi
    sinirda = abs(aci) >= config.EKSEN_ACI_DER - 1e-9 or abs(kay) >= config.EKSEN_KAYMA_PX
    if sinirda:   # en iyi çözüm arama sınırında: güvenilmez, ızgara ekseni kalır
        eks["_izgara"]["iyilestirme"] = {"yol_orani_once": round(taban, 3), "reddedildi":
                                         f"sınırda (açı {aci}°, kayma {kay} px)"}
        return eks
    r = np.radians(aci)
    d = np.array([d0[0] * np.cos(r) - d0[1] * np.sin(r), d0[0] * np.sin(r) + d0[1] * np.cos(r)])
    P = P0 + kay * np.array([-d[1], d[0]])
    for k in kare_idleri:
        e = eks[k]
        # eksenin bu karedeki noktası: P'nin karenin merkezine en yakın izdüşümü
        c = np.array(e.merkez)
        ayak = P + np.dot(c - P, d) * d
        e.nokta = tuple(map(float, ayak - c + [w / 2, h / 2]))
        e.yon = tuple(map(float, d))
    eks["_izgara"]["iyilestirme"] = {"yol_orani_once": round(taban, 3), "yol_orani_sonra": round(sc, 3),
                                     "aci_der": aci, "kayma_px": kay}
    return eks


def _mozaik_cercevesi(eks, kare_idleri, boyut):
    h, w = boyut
    merk = np.array([eks[k].merkez for k in kare_idleri])
    x0, y0 = np.floor(merk.min(axis=0) - [w / 2, h / 2]).astype(int)
    x1, y1 = np.ceil(merk.max(axis=0) + [w / 2, h / 2]).astype(int)
    return x0, y0, x1, y1


def cephe_mozaik(eks: Dict[str, Eksen], tespitler: Dict[str, tuple], piksel_m: float,
                 boyut=(512, 512)) -> set:
    """Sokağın bütün karelerini tek tuvalde birleştirip cephe binalarını seçer.

    tespitler: kare_id -> (etiket, lekeler). Her leke yalnızca sayıldığı
    karede çizilir (çift sayım yok). Eksenden iki yana dik ışınlar gönderilir;
    ışının CEPHE_MAX_M içinde çarptığı ilk leke cephe binasıdır. Işın, hiçbir
    karenin görmediği boşluktan geçerse iptal edilir (ön bina görünmüyor olabilir).
    Dönüş: {(kare_id, leke_id)}.
    """
    h, w = boyut
    kids = [k for k in eks if not k.startswith("_")]
    x0, y0, x1, y1 = _mozaik_cercevesi(eks, kids, boyut)
    tuval = np.zeros((y1 - y0, x1 - x0), np.int32)
    kapsama = np.zeros(tuval.shape, bool)
    kimlik = {}
    for kid, (etiket, lekeler) in tespitler.items():
        xs = int(round(eks[kid].merkez[0] - w / 2)) - x0
        ys = int(round(eks[kid].merkez[1] - h / 2)) - y0
        kapsama[ys:ys + h, xs:xs + w] = True
        for l in lekeler:
            if not l.sayildi:
                continue
            g = len(kimlik) + 1
            kimlik[g] = (kid, l.id)
            cv2.drawContours(tuval, [l.kontur + np.array([xs, ys])], -1, g, cv2.FILLED)
    cizgi = eksen_cizgisi(eks, boyut) - [x0, y0]
    menzil = int(config.CEPHE_MAX_M / piksel_m)
    H, W = tuval.shape
    secilen = set()
    for A, nrm in _isin_kokleri(cizgi, config.CEPHE_ISIN_ADIM_PX):
        for yan in (1, -1):
            for r in range(0, menzil + 1):
                x, y = (A + yan * r * nrm).round().astype(int)
                if not (0 <= x < W and 0 <= y < H) or not kapsama[y, x]:
                    break           # görünmeyen alan: ışın iptal
                g = tuval[y, x]
                if g > 0:
                    secilen.add(kimlik[int(g)])
                    break
    return secilen


def cephe_lekeleri(etiket: np.ndarray, eksen: Eksen, piksel_m: float) -> set:
    """Eksenden iki yana dik ışınlar; her ışının ilk çarptığı leke cephe binasıdır."""
    h, w = etiket.shape
    d = np.array(eksen.yon)
    nrm = np.array([-d[1], d[0]])
    P = np.array(eksen.nokta)
    menzil = int(config.CEPHE_MAX_M / piksel_m)
    uzun = int(np.hypot(h, w))
    secilen = set()
    for s in range(-uzun, uzun + 1, config.CEPHE_ISIN_ADIM_PX):
        A = P + s * d
        for yan in (1, -1):
            for r in range(0, menzil + 1):
                x, y = (A + yan * r * nrm).round().astype(int)
                if not (0 <= x < w and 0 <= y < h):
                    if r == 0:
                        break       # eksen noktası karenin dışında
                    continue
                lid = etiket[y, x]
                if lid > 0:
                    secilen.add(int(lid))
                    break
    return secilen


def sokak_koordinati(eksen: Eksen, cx: float, cy: float, boyut=(512, 512)) -> tuple:
    """Karedeki pikseli sokak koordinatına (t01 merkezi = 0,0) çevirir."""
    h, w = boyut
    return (eksen.merkez[0] + cx - w / 2, eksen.merkez[1] + cy - h / 2)


def en_yakin_kare(eksenler_: Dict[str, Eksen], nokta) -> str:
    kids = [k for k in eksenler_ if not k.startswith("_")]
    d = [np.hypot(nokta[0] - eksenler_[k].merkez[0], nokta[1] - eksenler_[k].merkez[1]) for k in kids]
    return kids[int(np.argmin(d))]


def mozaik(kare_idleri, goruntuler, eks: Dict[str, Eksen]) -> np.ndarray:
    """Kontrol görüntüsü: kareler sokak koordinatında birleştirilir, eksen çizilir."""
    h, w = next(g for g in goruntuler if g is not None).shape[:2]
    x0, y0, x1, y1 = _mozaik_cercevesi(eks, kare_idleri, (h, w))
    tuval = np.zeros((y1 - y0, x1 - x0, 3), np.uint8)
    for k, img in zip(kare_idleri, goruntuler):
        if img is None:
            continue
        xs = int(round(eks[k].merkez[0] - w / 2)) - x0
        ys = int(round(eks[k].merkez[1] - h / 2)) - y0
        tuval[ys:ys + h, xs:xs + w] = img
        cv2.putText(tuval, k[-3:], (xs + 6, ys + 18), 0, 0.6, (0, 255, 255), 2)
    cizgi = eksen_cizgisi(eks, (h, w)) - [x0, y0]
    menzil = config.CEPHE_MAX_M / config.PIKSEL_M
    cv2.polylines(tuval, [cizgi.round().astype(np.int32)], False, (0, 255, 255), 2)
    for yan in (1, -1):   # cephe arama sınırı
        kenar = [A + yan * menzil * n for A, n in _isin_kokleri(cizgi, 8)]
        if len(kenar) > 1:
            cv2.polylines(tuval, [np.array(kenar).round().astype(np.int32)], False, (255, 255, 0), 1)
    return tuval


def kaydet(eks: Dict, yol):
    veri = {k: asdict(v) for k, v in eks.items() if not k.startswith("_")}
    iz = eks["_izgara"]
    veri["_izgara"] = {k: (np.asarray(v).tolist() if isinstance(v, np.ndarray) else v)
                       for k, v in iz.items()}
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
