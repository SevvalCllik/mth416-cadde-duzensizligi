"""Bir mahalledeki yollar (cadde ya da sokak) arasından ölçüme en uygun olanı kuralla seçer.

Kural (sonuçlara bakılmadan önce sabitlendi):
  1. Yol türü: --tur cadde ise adı "Caddesi / Cd." ile, --tur sokak ise
     "Sokak / Sokağı / Sk." ile biten yol. Projede üç yol da caddedir.
  2. Kesintisiz OSM zinciri >= MIN_UZUNLUK_M ve en az %80'i mahalle sınırı içinde.
  3. Kesim: zincirin ortası merkez, en çok 700 m (diğer sokaklarla aynı üst sınır).
  4. Bütün kareler kalite kapısından geçmeli (mozaik dikişi yok, tek çekim).
  5. Kalanlar arasından ölçüme giren cephe binası en çok olan seçilir;
     eşitlikte uzun olan.
Parametre değerleri ve skor seçimde KULLANILMAZ (sonuca göre seçim olmasın).

    python tools/sokak_sec.py --mahalle "Çağlayan Mahallesi, Kağıthane" \
        --kutu 41.066 28.968 41.088 28.993 --osm kayit.json --poligon poligon.json
"""
import argparse
import importlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "tools"))

AD_KALIBI = {"sokak": re.compile(r"(Sokak|Sokağı|Sk\.?)$"),
             "cadde": re.compile(r"(Caddesi|Cd\.?)$")}
MIN_UZUNLUK_M = 300
MAKS_UZUNLUK_M = 700


def adaylar(osm, poligon_lonlat, lat0, tur="cadde"):
    import osm_cizgi as oc
    ileri, geri = oc._yerel(lat0)
    P = np.array([ileri(*p) for p in poligon_lonlat], np.float32)
    adlar = sorted({e["tags"]["name"] for e in osm["elements"]
                    if AD_KALIBI[tur].search(e.get("tags", {}).get("name", ""))})
    out = []
    for ad in adlar:
        yollar = [np.array([ileri(g["lon"], g["lat"]) for g in e["geometry"]])
                  for e in osm["elements"] if e["tags"].get("name") == ad and len(e["geometry"]) > 1]
        z, _ = oc.en_uzun_zincir(yollar)
        L = oc._uzunluk(z)
        s = oc._yeniden_ornekle(z, 5.0)
        ic = float(np.mean([cv2.pointPolygonTest(P, (float(x), float(y)), False) >= 0 for x, y in s]))
        if L >= MIN_UZUNLUK_M and ic >= 0.8:
            orta = s[len(s) // 2]
            out.append({"osm_ad": ad, "zincir_m": round(L), "mahalle_ici": round(ic, 2),
                        "merkez": [round(v, 7) for v in geri(*orta)],
                        "uzunluk_m": int(min(L, MAKS_UZUNLUK_M))})
    return out


def degerlendir(adaylar_, osm, kutu, calisma: Path):
    """Her adayı geçici klasöre indirip analiz eder; cephe binası ve kalite sayıları."""
    os.environ["MAT416_VERI"] = str(calisma / "data")
    os.environ["MAT416_CIKTI"] = str(calisma / "output")
    import config
    importlib.reload(config)
    import osm_cizgi
    import fetch_esri
    for m in (osm_cizgi, fetch_esri):
        importlib.reload(m)
    from src import veri, preprocess, detect, metrics, sokak, analiz
    for m in (veri, preprocess, detect, metrics, sokak, analiz):
        importlib.reload(m)
    sokaklar = []
    for i, a in enumerate(adaylar_, 1):
        s = {"id": f"aday-{i:02d}", "ad": a["osm_ad"], "osm_ad": a["osm_ad"], "osm_kutu": kutu,
             "merkez": a["merkez"], "uzunluk_m": a["uzunluk_m"], "cizgi": []}
        s["cizgi"], _ = osm_cizgi.sokak_cizgisi(s, osm)
        sokaklar.append(s)
    config.VERI.mkdir(parents=True, exist_ok=True)
    config.SOKAKLAR.write_text(json.dumps({"sokaklar": sokaklar}, ensure_ascii=False), encoding="utf-8")
    import pandas as pd
    satirlar = []
    for s in sokaklar:
        satirlar += fetch_esri.sokak_indir(s)
    pd.DataFrame(satirlar).to_csv(config.MANIFEST, index=False)
    preprocess.kalibre()
    t = analiz.calistir(veri.manifest_oku(), ara=False)
    kal, b = t["kalite"], t["binalar"]
    for s, a in zip(sokaklar, adaylar_):
        k = kal[kal["kare_id"].str.startswith(s["id"])]
        a["kare"] = int(len(k))
        a["kalite_gecen"] = int(k["gecti"].sum())
        a["cephe_binasi"] = int(b[(b["sokak_id"] == s["id"]) & b["olcume_giren"]].shape[0]) if len(b) else 0
        a["cizgi"] = s["cizgi"]
    return adaylar_


def sec(adaylar_):
    uygun = [a for a in adaylar_ if a["kare"] > 0 and a["kalite_gecen"] == a["kare"]]
    if not uygun:
        return None
    return max(uygun, key=lambda a: (a["cephe_binasi"], a["zincir_m"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--osm", required=True, help="Overpass yanıtı (kutudaki adlı yollar, out geom)")
    ap.add_argument("--poligon", required=True, help="mahalle sınırı [[boylam, enlem], ...]")
    ap.add_argument("--kutu", nargs=4, type=float, required=True)
    ap.add_argument("--tur", choices=["cadde", "sokak"], default="cadde")
    ap.add_argument("--cikti", default=str(KOK / "output" / "model" / "sokak_secimi.json"))
    a = ap.parse_args()
    osm = json.loads(Path(a.osm).read_text())
    poligon = json.loads(Path(a.poligon).read_text())
    lat0 = float(np.mean([p[1] for p in poligon]))
    ad = adaylar(osm, poligon, lat0, a.tur)
    print(f"{len(ad)} aday ({a.tur})")
    with tempfile.TemporaryDirectory() as d:
        ad = degerlendir(ad, osm, a.kutu, Path(d))
    secilen = sec(ad)
    for x in sorted(ad, key=lambda x: -x["cephe_binasi"]):
        isaret = "<- SEÇİLDİ" if x is secilen else ""
        print(f"{x['osm_ad']:30s} {x['zincir_m']:4d} m  kare {x['kalite_gecen']}/{x['kare']}  "
              f"cephe binası {x['cephe_binasi']:3d} {isaret}")
    Path(a.cikti).parent.mkdir(parents=True, exist_ok=True)
    Path(a.cikti).write_text(json.dumps({"kural": __doc__.split("Kural")[1].split("    python")[0].strip(),
                                         "tur": a.tur, "adaylar": ad, "secilen": secilen and secilen["osm_ad"]},
                                        ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
