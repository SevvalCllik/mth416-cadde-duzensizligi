"""İstanbul ilçelerindeki adlı yolları OpenStreetMap'ten bir kez indirir (data/osm/).

Site, cadde aramasını önce bu yerel veride yapar; böylece sunumda Overpass
sunucularının yoğunluğuna bağlı kalmaz. Sorgu, sitenin canlı sorgusuyla
aynıdır: ilçe sınırı içindeki, adı olan bütün "highway" yolları.

    python scripts/download_osm.py            # eksik ilçeleri indir (sunucu meşgulse bekleyip tekrar dener)
    python scripts/download_osm.py --yeniden  # hepsini baştan indir
"""
import argparse
import gzip
import json
import sys
import time
from pathlib import Path

import requests

KOK = Path(__file__).resolve().parent.parent
ILCE = json.loads((KOK / "data" / "districts.json").read_text(encoding="utf-8"))
HEDEF = KOK / "data" / "osm"
SUNUCULAR = ["https://overpass-api.de/api/interpreter",
             "https://overpass.private.coffee/api/interpreter",
             "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
             "https://overpass.kumi.systems/api/interpreter"]
BASLIK = {"User-Agent": "mth416-ders-projesi-web/1.0"}


def dosya(ilce: str) -> Path:
    return HEDEF / f"{ILCE[ilce]['rel']}.json.gz"


def indir(ilce: str) -> dict:
    alan = 3600000000 + ILCE[ilce]["rel"]
    sorgu = f'[out:json][timeout:180];way(area:{alan})["highway"]["name"];out geom;'
    son = None
    for tur in range(6):
        for url in SUNUCULAR:
            try:
                r = requests.post(url, data={"data": sorgu}, headers=BASLIK, timeout=200)
                if r.status_code != 200 or not r.text.lstrip().startswith("{"):
                    raise RuntimeError(f"{r.status_code}")
                js = r.json()
                if "remark" in js and "error" in js["remark"].lower():
                    raise RuntimeError(js["remark"][:80])
                yollar = {}
                for e in js.get("elements", []):
                    g = e.get("geometry") or []
                    ad = e.get("tags", {}).get("name")
                    if ad and len(g) > 1:
                        yollar.setdefault(ad, []).append([[round(p["lon"], 7), round(p["lat"], 7)] for p in g])
                return {"ilce": ilce, "rel": ILCE[ilce]["rel"], "zaman": js.get("osm3s", {}).get(
                    "timestamp_osm_base", ""), "yollar": yollar}
            except Exception as e:  # sunucu meşgul: sıradaki sunucu, sonra bekle
                son = f"{url.split('/')[2]}: {e}"
        bekle = 30 * (tur + 1)
        print(f"  [{ilce}] sunucular meşgul ({son}); {bekle} s sonra tekrar", flush=True)
        time.sleep(bekle)
    raise RuntimeError(son)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yeniden", action="store_true")
    a = ap.parse_args()
    HEDEF.mkdir(parents=True, exist_ok=True)
    eksik = [i for i in sorted(ILCE) if a.yeniden or not dosya(i).exists()]
    print(f"{len(eksik)} ilçe indirilecek", flush=True)
    for i in eksik:
        try:
            v = indir(i)
        except Exception as e:
            print(f"[{i}] ALINAMADI: {e}", flush=True)
            continue
        with gzip.open(dosya(i), "wt", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
        print(f"[{i}] {len(v['yollar'])} adlı yol, {dosya(i).stat().st_size / 1e6:.1f} MB", flush=True)
    kalan = [i for i in ILCE if not dosya(i).exists()]
    print("bitti" if not kalan else f"eksik: {kalan}", flush=True)
    sys.exit(0 if not kalan else 1)


if __name__ == "__main__":
    main()
