"""Esri World Imagery'den sokak boyunca kare indirir ve manifest yazar.

Hangi kareler: eksenden CEPHE_MAX_M + KORIDOR_PAYI_M içindeki bütün ızgara
hücreleri (sokağın iki yakası boşluksuz). Kare sayısı sokağa göre değişir.

Kare çakışması sorunu burada kökten çözülür:
  * Izgara Web Mercator eksenlerine hizalıdır; çekirdek hücreler birbirine
    değer ama üst üste binmez.
  * Her görüntü, çekirdek hücreye her kenardan CEKIRDEK_PAYI_PX eklenerek
    indirilir. Pay, kenardaki binaların tamamının görünmesini ve komşu
    mesafesinin kesilmemesini sağlar.
  * Analizde bir leke yalnızca ağırlık merkezi çekirdekteyse o kareye sayılır
    (çekirdek bölge kuralı), böylece her leke tam bir kez sayılır.

Kullanım:
    python tools/fetch_esri.py              # streets.json'daki tüm sokaklar
    python tools/fetch_esri.py --yeniden     # eski kareleri silip yeniden indir
    python tools/fetch_esri.py --plan        # ağa bağlanmadan kaç kare olacağını göster
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

R = 6378137.0
EXPORT = ("https://server.arcgisonline.com/ArcGIS/rest/services/"
          "World_Imagery/MapServer/export")
IDENTIFY = ("https://services.arcgisonline.com/arcgis/rest/services/"
            "World_Imagery/MapServer/identify")
BASLIK = {"User-Agent": "mat416-ders-projesi/1.0"}


def merc(lon, lat):
    return (R * math.radians(lon),
            R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def wgs(x, y):
    return (math.degrees(x / R),
            math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2))


def _ornekle(cizgi, adim):
    """Çizgi üzerinde eşit aralıklı noktalar ve her noktanın yay uzunluğu."""
    pts, yay, top = [], [], 0.0
    for (x0, y0), (x1, y1) in zip(cizgi[:-1], cizgi[1:]):
        uz = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(uz / adim))
        for k in range(n):
            t = k / n
            pts.append((x0 + t * (x1 - x0), y0 + t * (y1 - y0)))
            yay.append(top + t * uz)
        top += uz
    pts.append(tuple(cizgi[-1]))
    yay.append(top)
    return pts, yay


def hucreler(cizgi_merc, hucre_m, koridor_m):
    """Sokak şeridini (eksenden koridor_m) kesen bütün ızgara hücreleri.

    Hücreler eksen boyunca sıralanır (hücre merkezinin eksendeki izdüşümüne
    göre). Böylece sokağın iki yakası boşluksuz ve çakışmasız kaplanır.
    """
    pts, yay = _ornekle(cizgi_merc, min(hucre_m, koridor_m) / 4)
    secilen = {}
    for (x, y), s in zip(pts, yay):
        for i in range(math.floor((x - koridor_m) / hucre_m), math.floor((x + koridor_m) / hucre_m) + 1):
            for j in range(math.floor((y - koridor_m) / hucre_m), math.floor((y + koridor_m) / hucre_m) + 1):
                # noktanın hücre dikdörtgenine uzaklığı
                dx = max(i * hucre_m - x, 0, x - (i + 1) * hucre_m)
                dy = max(j * hucre_m - y, 0, y - (j + 1) * hucre_m)
                if math.hypot(dx, dy) <= koridor_m:
                    secilen.setdefault((i, j), None)
    def sira(h):
        cx, cy = (h[0] + 0.5) * hucre_m, (h[1] + 0.5) * hucre_m
        k = min(range(len(pts)), key=lambda n: (pts[n][0] - cx) ** 2 + (pts[n][1] - cy) ** 2)
        return yay[k]
    return sorted(secilen, key=sira)


def istek(url, params, ikili=False, deneme=3):
    for i in range(deneme):
        try:
            r = requests.get(url, params=params, headers=BASLIK, timeout=30)
            r.raise_for_status()
            if ikili:
                if not r.headers.get("content-type", "").startswith("image"):
                    raise ValueError(f"görüntü yerine {r.headers.get('content-type')} döndü")
                return r.content
            return r.json()
        except Exception as e:  # ağ hatası: bekle ve tekrar dene
            if i == deneme - 1:
                raise
            print(f"  tekrar ({e})")
            time.sleep(2 * (i + 1))


def kaynak_bilgisi(x, y, bbox):
    """Noktadaki görüntünün tarih, uydu ve kaynak çözünürlüğü (Esri identify)."""
    try:
        js = istek(IDENTIFY, {
            "geometry": f"{x},{y}", "geometryType": "esriGeometryPoint", "sr": 3857,
            "layers": "all", "tolerance": 2, "mapExtent": ",".join(f"{v:.2f}" for v in bbox),
            "imageDisplay": f"{config.KARE_PX},{config.KARE_PX},96",
            "returnGeometry": "false", "f": "json"})
    except Exception as e:
        return {"hata": str(e)}
    en_iyi = None
    for sonuc in js.get("results", []):
        a = {k.upper(): v for k, v in sonuc.get("attributes", {}).items()}
        try:
            res = float(a.get("SRC_RES"))
        except (TypeError, ValueError):
            continue
        if en_iyi is None or res < en_iyi["kaynak_cozunurluk"]:
            en_iyi = {"kaynak_cozunurluk": res,
                      "tarih": str(a.get("SRC_DATE2") or a.get("SRC_DATE") or ""),
                      "uydu": str(a.get("SRC_DESC") or a.get("NICE_DESC") or "")}
    return en_iyi or {}


def plan(sokak):
    """İndirilecek hücreler ve her birinin Mercator kutusu (ağa bağlanmadan)."""
    cizgi = sokak.get("cizgi") or []
    if len(cizgi) < 2:
        return None
    lat0 = sum(p[1] for p in cizgi) / len(cizgi)
    olcek = 1 / math.cos(math.radians(lat0))      # Mercator metresi / yer metresi
    m_merc = config.PIKSEL_M * olcek              # Mercator m/piksel
    pay = config.CEKIRDEK_PAYI_PX
    hucre_m = (config.KARE_PX - 2 * pay) * m_merc
    koridor = (config.CEPHE_MAX_M + config.KORIDOR_PAYI_M) * olcek
    out = []
    for k, (i, j) in enumerate(hucreler([merc(*p) for p in cizgi], hucre_m, koridor), 1):
        x0, y0 = i * hucre_m - pay * m_merc, j * hucre_m - pay * m_merc
        out.append((f"{sokak['id']}_t{k:02d}",
                    (x0, y0, x0 + config.KARE_PX * m_merc, y0 + config.KARE_PX * m_merc)))
    return out


def sokak_indir(sokak, yeniden=False):
    hucre = plan(sokak)
    if hucre is None:
        # koordinat yok: klasörde eski kareler varsa konumsuz olarak manifest'e girer
        eski = sorted((config.HAM / sokak["id"]).glob("*.png"))
        print(f"[{sokak['id']}] koordinat yok, indirilmedi; klasördeki {len(eski)} kare konumsuz kullanılacak")
        return [{"kare_id": f.stem, "sokak_id": sokak["id"], "sokak_adi": sokak.get("ad", ""),
                 "dosya": str(f.relative_to(config.VERI)), "piksel_m": config.PIKSEL_M} for f in eski]
    pay = config.CEKIRDEK_PAYI_PX
    klasor = config.HAM / sokak["id"]
    if yeniden and klasor.exists():               # eski kareler (başka ızgara) karışmasın
        for f in klasor.glob("*.png"):
            f.unlink()
    klasor.mkdir(parents=True, exist_ok=True)
    satirlar = []
    for kare_id, bbox in hucre:
        dosya = klasor / f"{kare_id}.png"
        if yeniden or not dosya.exists():
            png = istek(EXPORT, {
                "bbox": ",".join(f"{v:.3f}" for v in bbox), "bboxSR": 3857, "imageSR": 3857,
                "size": f"{config.KARE_PX},{config.KARE_PX}", "format": "png32",
                "transparent": "false", "f": "image"}, ikili=True)
            dosya.write_bytes(png)
            time.sleep(0.5)
        cx, cy = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
        merkez = kaynak_bilgisi(cx, cy, bbox)
        # mozaik dikişi kontrolü: dört köşe aynı uydu ve tarihte mi
        koseler = [kaynak_bilgisi(x, y, bbox) for x, y in
                   ((bbox[0] + 5, bbox[1] + 5), (bbox[2] - 5, bbox[1] + 5),
                    (bbox[0] + 5, bbox[3] - 5), (bbox[2] - 5, bbox[3] - 5))]
        imzalar = {(c.get("uydu"), c.get("tarih")) for c in koseler if c and "hata" not in c}
        lon, lat = wgs(cx, cy)
        satirlar.append({
            "kare_id": kare_id, "sokak_id": sokak["id"], "sokak_adi": sokak.get("ad", ""),
            "dosya": str(dosya.relative_to(config.VERI)), "piksel_m": config.PIKSEL_M,
            "cekirdek_x0": pay, "cekirdek_y0": pay,
            "cekirdek_x1": config.KARE_PX - pay, "cekirdek_y1": config.KARE_PX - pay,
            "merkez_lon": round(lon, 7), "merkez_lat": round(lat, 7),
            "bbox_3857": ";".join(f"{v:.2f}" for v in bbox),
            "tarih": merkez.get("tarih", ""), "uydu": merkez.get("uydu", ""),
            "kaynak_cozunurluk": merkez.get("kaynak_cozunurluk", ""),
            "kose_tutarli": (len(imzalar) == 1) if imzalar else "",
        })
        print(f"[{kare_id}] {merkez.get('uydu', '?')} {merkez.get('tarih', '?')} "
              f"{merkez.get('kaynak_cozunurluk', '?')} m")
    return satirlar


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sokak", help="yalnızca bu sokak")
    ap.add_argument("--yeniden", action="store_true",
                    help="sokağın klasöründeki eski kareleri silip yeniden indir")
    ap.add_argument("--plan", action="store_true", help="indirmeden hücreleri listele")
    a = ap.parse_args()
    import pandas as pd
    sokaklar = json.loads(config.SOKAKLAR.read_text(encoding="utf-8"))["sokaklar"]
    if a.sokak:
        sokaklar = [s for s in sokaklar if s["id"] == a.sokak]
    if a.plan:
        for s in sokaklar:
            p = plan(s)
            print(f"[{s['id']}] " + (f"{len(p)} kare" if p else "koordinat yok"))
        return
    yeni = []
    for s in sokaklar:
        yeni += sokak_indir(s, a.yeniden)
    if not yeni:
        print("hiç kare indirilmedi")
        return
    df = pd.DataFrame(yeni)
    if config.MANIFEST.exists():
        eski = pd.read_csv(config.MANIFEST)
        eski = eski[~eski["sokak_id"].isin(df["sokak_id"].unique())]
        tum = {s["id"] for s in json.loads(config.SOKAKLAR.read_text(encoding="utf-8"))["sokaklar"]}
        eski = eski[eski["sokak_id"].isin(tum)]        # streets.json'dan çıkan sokak manifest'ten de çıkar
        df = pd.concat([eski, df], ignore_index=True)
    df.to_csv(config.MANIFEST, index=False)
    print(f"manifest: {config.MANIFEST} ({len(df)} kare)\n{config.ATIF}")


if __name__ == "__main__":
    main()
