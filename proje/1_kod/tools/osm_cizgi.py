"""Sokak ekseni çizgisini OpenStreetMap'ten otomatik çıkarır (elle işaretleme yok).

streets.json'daki her sokak için:
  osm_ad      OSM'deki yol adı (ör. "Fevzipaşa Caddesi")
  osm_kutu    arama kutusu [güney, batı, kuzey, doğu]
  merkez      kesimin ortası için başvuru noktası [boylam, enlem]
  uzunluk_m   kesim uzunluğu (varsayılan 700 m)

Kural (her sokağa aynı):
  1. Bu addaki bütün yol parçaları alınır, uç uca eklenerek en uzun zincir kurulur.
  2. Bölünmüş yolda (iki ayrı şerit) eksen, karşı şeritle ortalanır.
  3. Zincirin başvuru noktasına en yakın yeri ortada kalacak şekilde
     uzunluk_m'lik kesim alınır ve 'cizgi' olarak yazılır.

    python tools/osm_cizgi.py                    # Overpass'tan çeker, streets.json'ı günceller
    python tools/osm_cizgi.py --osm kayit.json   # önceden kaydedilmiş Overpass yanıtıyla
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

OVERPASS = "https://overpass-api.de/api/interpreter"
BASLIK = {"User-Agent": "mat416-ders-projesi/1.0"}


def overpass(sokaklar):
    import requests
    parca = "".join(f'way["highway"]["name"="{s["osm_ad"]}"]({",".join(map(str, s["osm_kutu"]))});'
                    for s in sokaklar)
    r = requests.post(OVERPASS, data={"data": f"[out:json][timeout:60];({parca});out geom;"},
                      headers=BASLIK, timeout=90)
    r.raise_for_status()
    return r.json()


def _yerel(lat0):
    kx = 111320.0 * math.cos(math.radians(lat0))
    ky = 110540.0
    return (lambda lon, lat: np.array([lon * kx, lat * ky]),
            lambda x, y: (x / kx, y / ky))


def _uzunluk(p):
    return float(np.hypot(*np.diff(p, axis=0).T).sum())


def _yeniden_ornekle(p, adim):
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    t = np.arange(0, s[-1] + 1e-9, adim)
    if s[-1] - t[-1] > 1e-6:
        t = np.append(t, s[-1])          # son nokta da girsin
    return np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]


def en_uzun_zincir(yollar):
    """yollar: [N_i x 2] dizileri. Uçları ortak olan parçaları birleştirip en uzun yolu bulur."""
    def anahtar(q):
        return (round(q[0], 1), round(q[1], 1))   # 0,1 m
    komsu = {}
    for i, p in enumerate(yollar):
        a, b = anahtar(p[0]), anahtar(p[-1])
        komsu.setdefault(a, []).append((i, False, b))
        komsu.setdefault(b, []).append((i, True, a))
    en_iyi = (0.0, [])

    def dfs(dugum, kullanilan, yol, uz):
        nonlocal en_iyi
        if uz > en_iyi[0]:
            en_iyi = (uz, list(yol))
        for i, ters, sonraki in komsu.get(dugum, []):
            if i in kullanilan:
                continue
            kullanilan.add(i)
            yol.append((i, ters))
            dfs(sonraki, kullanilan, yol, uz + _uzunluk(yollar[i]))
            yol.pop()
            kullanilan.discard(i)

    for d in komsu:
        dfs(d, set(), [], 0.0)
    parcalar = [yollar[i][::-1] if ters else yollar[i] for i, ters in en_iyi[1]]
    zincir = np.vstack([parcalar[0]] + [p[1:] for p in parcalar[1:]])
    return zincir, {i for i, _ in en_iyi[1]}


def ortala(zincir, diger, maks_m=35.0):
    """Bölünmüş yol: zincirin her noktasını karşı şeridin ortasına kaydırır."""
    if not diger:
        return zincir
    Q = np.vstack([_yeniden_ornekle(p, 2.0) for p in diger if len(p) > 1])
    out = zincir.copy()
    for k in range(len(zincir)):
        a, b = zincir[max(k - 1, 0)], zincir[min(k + 1, len(zincir) - 1)]
        d = (b - a) / (np.linalg.norm(b - a) or 1)
        n = np.array([-d[1], d[0]])
        r = Q - zincir[k]
        boy, en = r[:, 0] * d[0] + r[:, 1] * d[1], r[:, 0] * n[0] + r[:, 1] * n[1]
        aday = (np.abs(boy) < 5) & (np.abs(en) > 4) & (np.abs(en) < maks_m)
        if aday.any():
            e = en[aday][np.argmin(np.abs(en[aday]))]
            out[k] = zincir[k] + 0.5 * e * n
    # kısa hareketli ortalama: şerit ayrım noktasındaki sıçramayı yumuşat
    w = 5
    pad = np.vstack([out[:1].repeat(w, 0), out, out[-1:].repeat(w, 0)])
    ker = np.ones(2 * w + 1) / (2 * w + 1)
    return np.c_[np.convolve(pad[:, 0], ker, "valid"), np.convolve(pad[:, 1], ker, "valid")]


def kesim(zincir, merkez, uzunluk):
    p = _yeniden_ornekle(zincir, 2.0)
    s = np.arange(len(p)) * 2.0
    i = int(np.argmin(np.hypot(*(p - merkez).T)))
    bas = min(max(s[i] - uzunluk / 2, 0), max(s[-1] - uzunluk, 0))
    sec = p[(s >= bas) & (s <= bas + uzunluk)]
    return _yeniden_ornekle(sec, 20.0) if len(sec) > 1 else sec


def sokak_cizgisi(sokak, osm):
    lon0, lat0 = sokak["merkez"]
    ileri, geri = _yerel(lat0)
    yollar = [np.array([ileri(g["lon"], g["lat"]) for g in e["geometry"]])
              for e in osm["elements"]
              if e.get("type") == "way" and e.get("tags", {}).get("name") == sokak["osm_ad"]
              and len(e.get("geometry", [])) > 1]
    if not yollar:
        return None, "OSM'de bulunamadı"
    zincir, kullanilan = en_uzun_zincir(yollar)
    zincir = ortala(_yeniden_ornekle(zincir, 4.0), [p for i, p in enumerate(yollar) if i not in kullanilan])
    sec = kesim(zincir, ileri(lon0, lat0), float(sokak.get("uzunluk_m", 700)))
    cizgi = [[round(a, 7), round(b, 7)] for a, b in (geri(x, y) for x, y in sec)]
    return cizgi, f"{_uzunluk(sec):.0f} m, {len(cizgi)} nokta"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--osm", help="kaydedilmiş Overpass yanıtı (json)")
    a = ap.parse_args()
    veri = json.loads(config.SOKAKLAR.read_text(encoding="utf-8"))
    hedef = [s for s in veri["sokaklar"] if s.get("osm_ad") and s.get("merkez")]
    osm = json.loads(Path(a.osm).read_text()) if a.osm else overpass(hedef)
    for s in hedef:
        cizgi, not_ = sokak_cizgisi(s, osm)
        print(f"[{s['id']}] {not_}")
        if cizgi:
            s["cizgi"] = cizgi
            s["cizgi_kaynagi"] = f"OpenStreetMap, tools/osm_cizgi.py ({not_})"
    config.SOKAKLAR.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
