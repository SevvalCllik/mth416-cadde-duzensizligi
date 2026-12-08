"""Yeni cadde analiz hattı: projedeki adımların aynısı, tek cadde için.

  1. Cadde adı + ilçe -> OpenStreetMap'te arama (Overpass)
  2. Eksen: aynı addaki yol parçalarının en uzun zinciri, bölünmüş yolda iki
     şeridin ortası (tools/osm_line.py), caddenin ilk 1000 m'si
  3. Kareler: eksenin iki yanındaki 50 m'lik şeridi kaplayan 512x512 kareler,
     0,45 m/piksel, Esri World Imagery (tools/fetch_esri.py); dikiş kontrolü
  4. Analiz: src.analysis.calistir (ön işleme, bina tespiti, cephe, 5 parametre)
  5. Skor: dondurulmuş referansla (data/reference.json) z-skoru ve bileşik skor

Referans değişmez: üç caddenin sonuçları ve sabitleri olduğu gibi kalır.
"""
import difflib
import gzip
import json
import math
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Callable, Dict, List, Optional

import cv2
import numpy as np
import pandas as pd
import requests

KOK = Path(__file__).resolve().parent
sys.path.insert(0, str(KOK / "core"))
sys.path.insert(0, str(KOK / "core" / "tools"))

import config  # noqa: E402
from src import analysis as analiz, detect, preprocess, score, street as sokak, data_io as veri  # noqa: E402
import fetch_esri  # noqa: E402
import osm_line as osm_cizgi  # noqa: E402

REFERANS = KOK / "data" / "reference.json"
PARAM = list(config.PARAMETRELER)
UZUNLUK_M = 1000          # 8 Aralık 2026'da 700 m'den 1000 m'ye çıkarıldı
AZ_BINA = 20                      # bunun altında "güvenilirliği düşük" uyarısı
YENI_ID = "yeni"
OVERPASS = ["https://overpass-api.de/api/interpreter",
            "https://overpass.private.coffee/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter"]
BASLIK = {"User-Agent": "mth416-ders-projesi-web/1.0"}
ILCE_BILGI = json.loads((KOK / "data" / "districts.json").read_text(encoding="utf-8"))
OSM_YEREL = KOK / "data" / "osm"
# İstanbul il sınırını kabaca kapsayan kutu (güney, batı, kuzey, doğu)
ISTANBUL_KUTU = (40.80, 27.95, 41.60, 29.95)

ILCELER = sorted([
    "Adalar", "Arnavutköy", "Ataşehir", "Avcılar", "Bağcılar", "Bahçelievler",
    "Bakırköy", "Başakşehir", "Bayrampaşa", "Beşiktaş", "Beykoz", "Beylikdüzü",
    "Beyoğlu", "Büyükçekmece", "Çatalca", "Çekmeköy", "Esenler", "Esenyurt",
    "Eyüpsultan", "Fatih", "Gaziosmanpaşa", "Güngören", "Kadıköy", "Kağıthane",
    "Kartal", "Küçükçekmece", "Maltepe", "Pendik", "Sancaktepe", "Sarıyer",
    "Silivri", "Sultanbeyli", "Sultangazi", "Şile", "Şişli", "Tuzla",
    "Ümraniye", "Üsküdar", "Zeytinburnu"], key=lambda s: s.translate(
        str.maketrans("ÇĞİÖŞÜçğıöşü", "CGIOSUcgiosu")))

_kilit = threading.Lock()        # config yolları global; aynı anda tek analiz


class AnalizHatasi(Exception):
    """Kullanıcıya gösterilecek, anlaşılır hata."""


# --------------------------------------------------------------------------
# 1. Ad düzeltme ve OSM araması
# --------------------------------------------------------------------------
KISALTMA = {"cd": "Caddesi", "cad": "Caddesi", "cadde": "Caddesi", "caddesi": "Caddesi",
            "sk": "Sokağı", "sok": "Sokağı", "sokak": "Sokağı", "sokağı": "Sokağı",
            "blv": "Bulvarı", "bulvar": "Bulvarı", "bulvarı": "Bulvarı"}


def ad_duzelt(ad: str) -> str:
    """'Bağdat Cd.' -> 'Bağdat Caddesi' (OSM'deki tam ad biçimi)."""
    kel = ad.strip().replace(".", " ").split()
    if kel and kel[-1].lower().replace("i̇", "i") in KISALTMA:
        kel[-1] = KISALTMA[kel[-1].lower().replace("i̇", "i")]
    return " ".join(kel)


def _overpass(sorgu: str, sure: int = 45) -> Dict:
    """Sunucular sırayla denenir; hepsi meşgulse kısa bekleyip bir tur daha."""
    son = None
    for tur in range(2):
        for url in OVERPASS:
            try:
                r = requests.post(url, data={"data": sorgu}, headers=BASLIK, timeout=sure)
                if r.status_code != 200 or not r.text.lstrip().startswith("{"):
                    raise requests.HTTPError(f"HTTP {r.status_code}")
                return r.json()
            except Exception as e:  # sunucu meşgul: sıradaki sunucu
                son = e
        time.sleep(5)
    raise AnalizHatasi("OpenStreetMap sunucuları şu an çok yoğun, cadde aranamadı. "
                       "Birkaç dakika sonra tekrar deneyin.")


def _istanbulda(lat, lon) -> bool:
    g, b, k, d = ISTANBUL_KUTU
    return g <= lat <= k and b <= lon <= d


def _katla(s: str) -> str:
    """Türkçe harfleri ve büyük/küçük farkını yok sayan karşılaştırma anahtarı."""
    s = s.replace("I", "ı").replace("İ", "i").lower()
    return " ".join(s.translate(str.maketrans("çğıöşüâîû", "cgiosuaiu")).split())


@lru_cache(maxsize=8)
def yerel_yollar(ilce: str) -> Optional[Dict[str, list]]:
    """data/osm/ içindeki ilçe yolları (scripts/download_osm.py ile bir kez indirildi)."""
    f = OSM_YEREL / f"{ILCE_BILGI[ilce]['rel']}.json.gz"
    if not f.exists():
        return None
    with gzip.open(f, "rt", encoding="utf-8") as g:
        return json.load(g)["yollar"]


def _turkce_baslik(s: str) -> str:
    def kel(w):
        if not w:
            return w
        ilk = {"i": "İ", "ı": "I"}.get(w[0], w[0].upper())
        return ilk + w[1:].replace("I", "ı").replace("İ", "i").lower()
    return " ".join(kel(w) for w in s.split())


def osm_ara(ad: str, ilce: str) -> Dict:
    """İlçedeki bu addaki bütün yol parçaları. Dönüş: {"ad": OSM'deki ad, "yollar": [[[lon, lat], ...]]}."""
    if ilce not in ILCE_BILGI:
        raise AnalizHatasi("İlçe İstanbul ilçeleri listesinden seçilmeli.")
    yerel = yerel_yollar(ilce)
    if yerel is not None:
        anahtar = _katla(ad)
        for gercek, parcalar in yerel.items():
            if _katla(gercek) == anahtar:
                return {"ad": gercek, "yollar": parcalar, "kaynak": "yerel"}
        return {"ad": ad, "yollar": [], "kaynak": "yerel"}
    alan = 3600000000 + ILCE_BILGI[ilce]["rel"]
    sorgu = (f'[out:json][timeout:40];way(area:{alan})["highway"]'
             f'["name"="{_turkce_baslik(ad)}"];out geom;')
    js = _overpass(sorgu)
    els = [e for e in js.get("elements", []) if len(e.get("geometry", [])) > 1
           and all(_istanbulda(g["lat"], g["lon"]) for g in e["geometry"])]
    if not els:
        return {"ad": ad, "yollar": [], "kaynak": "canlı"}
    return {"ad": els[0]["tags"]["name"], "kaynak": "canlı",
            "yollar": [[[g["lon"], g["lat"]] for g in e["geometry"]] for e in els]}


def oneriler(ad: str, ilce: str, en_cok: int = 8) -> List[str]:
    """Bulunamazsa: ilçedeki en benzer adlar (yalnızca yerel veri varsa)."""
    yerel = yerel_yollar(ilce)
    if not yerel:
        return []
    anahtar = _katla(ad)
    adlar = {_katla(x): x for x in yerel}
    yakin = difflib.get_close_matches(anahtar, list(adlar), n=en_cok, cutoff=0.6)
    kok = anahtar.split()[0] if anahtar.split() else ""
    if len(kok) >= 3:
        yakin += [k for k in adlar if k.startswith(kok) and k not in yakin]
    return [adlar[k] for k in yakin[:en_cok]]


def ilce_yol_adlari(ilce: str) -> List[str]:
    yerel = yerel_yollar(ilce)
    return sorted(yerel, key=_katla) if yerel else []


def _en_uzun_zincir(yollar, sinir: int = 200000):
    """osm_cizgi.en_uzun_zincir ile aynı kural; çok parçalı yolda arama adım sınırlı."""
    def anahtar(q):
        return (round(q[0], 1), round(q[1], 1))
    komsu = {}
    for i, p in enumerate(yollar):
        a, b = anahtar(p[0]), anahtar(p[-1])
        komsu.setdefault(a, []).append((i, False, b))
        komsu.setdefault(b, []).append((i, True, a))
    uz = [osm_cizgi._uzunluk(p) for p in yollar]
    en_iyi = [0.0, []]
    sayac = [0]

    def dfs(dugum, kullanilan, yol, toplam):
        sayac[0] += 1
        if toplam > en_iyi[0]:
            en_iyi[0], en_iyi[1] = toplam, list(yol)
        if sayac[0] > sinir:
            return
        for i, ters, sonraki in komsu.get(dugum, []):
            if i in kullanilan:
                continue
            kullanilan.add(i)
            yol.append((i, ters))
            dfs(sonraki, kullanilan, yol, toplam + uz[i])
            yol.pop()
            kullanilan.discard(i)

    # önce uç düğümlerden (tek komşulu) başla, sonra diğerleri (projedeki gibi hepsi)
    uclar = [d for d, k in komsu.items() if len(k) == 1]
    for d in uclar + [d for d in komsu if d not in set(uclar)]:
        dfs(d, set(), [], 0.0)
    parcalar = [yollar[i][::-1] if ters else yollar[i] for i, ters in en_iyi[1]]
    zincir = np.vstack([parcalar[0]] + [p[1:] for p in parcalar[1:]])
    return zincir, {i for i, _ in en_iyi[1]}


# --------------------------------------------------------------------------
# 2. Eksen: en uzun zincir, bölünmüş yolda orta, ilk UZUNLUK_M (1000 m)
# --------------------------------------------------------------------------
def eksen_cikar(osm: Dict) -> Dict:
    yollar_ll = osm["yollar"]
    if not yollar_ll:
        raise AnalizHatasi("Bu ilçede bu adla bir yol bulunamadı.")
    lat0 = float(np.mean([p[1] for y in yollar_ll for p in y]))
    ileri, geri = osm_cizgi._yerel(lat0)
    yollar = [np.array([ileri(lon, lat) for lon, lat in y]) for y in yollar_ll]
    zincir, kullanilan = _en_uzun_zincir(yollar)
    diger = [p for i, p in enumerate(yollar) if i not in kullanilan]
    zincir = osm_cizgi.ortala(osm_cizgi._yeniden_ornekle(zincir, 4.0), diger)
    toplam = osm_cizgi._uzunluk(zincir)
    # "İlk UZUNLUK_M": kuzey-güney uzanan yolda kuzey ucu, doğu-batı uzananda batı ucu
    a, b = zincir[0], zincir[-1]
    dx, dy = b - a
    if abs(dy) > abs(dx):
        bas = a if a[1] > b[1] else b
    else:
        bas = a if a[0] < b[0] else b
    if bas is b:
        zincir = zincir[::-1]
    sec = osm_cizgi.kesim(zincir, zincir[0], min(UZUNLUK_M, toplam))
    if len(sec) < 2 or osm_cizgi._uzunluk(sec) < 100:
        raise AnalizHatasi("Yol çok kısa (100 m'den az); analiz için yeterli değil.")
    cizgi = [[round(x, 7), round(y, 7)] for x, y in (geri(*p) for p in sec)]
    tum = [[round(x, 7), round(y, 7)] for x, y in (geri(*p) for p in zincir[::5])]
    return {"cizgi": cizgi, "uzunluk_m": round(osm_cizgi._uzunluk(sec)),
            "toplam_m": round(toplam), "tum_cizgi": tum}


# --------------------------------------------------------------------------
# 3. Kare indirme (Esri) + dikiş kontrolü
# --------------------------------------------------------------------------
def _kare_indir(kare_id, bbox, klasor: Path) -> Dict:
    dosya = klasor / f"{kare_id}.png"
    png = fetch_esri.istek(fetch_esri.EXPORT, {
        "bbox": ",".join(f"{v:.3f}" for v in bbox), "bboxSR": 3857, "imageSR": 3857,
        "size": f"{config.KARE_PX},{config.KARE_PX}", "format": "png32",
        "transparent": "false", "f": "image"}, ikili=True)
    dosya.write_bytes(png)
    cx, cy = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
    # dikiş kontrolü (projedeki kural): dört köşe aynı uydu ve tarihte mi
    with ThreadPoolExecutor(max_workers=4) as ex:
        koseler = list(ex.map(lambda q: fetch_esri.kaynak_bilgisi(q[0], q[1], bbox),
                              ((bbox[0] + 5, bbox[1] + 5), (bbox[2] - 5, bbox[1] + 5),
                               (bbox[0] + 5, bbox[3] - 5), (bbox[2] - 5, bbox[3] - 5))))
    imzalar = {(c.get("uydu"), c.get("tarih")) for c in koseler if c and "hata" not in c}
    # köşeler aynı çekimse merkez de o çekimdir; değilse merkez ayrıca sorulur
    merkez = koseler[0] if len(imzalar) == 1 and koseler[0] and "hata" not in koseler[0] \
        else fetch_esri.kaynak_bilgisi(cx, cy, bbox)
    lon, lat = fetch_esri.wgs(cx, cy)
    pay = config.CEKIRDEK_PAYI_PX
    return {"kare_id": kare_id, "sokak_id": YENI_ID, "sokak_adi": "",
            "dosya": str(dosya.relative_to(klasor.parent.parent)), "piksel_m": config.PIKSEL_M,
            "cekirdek_x0": pay, "cekirdek_y0": pay,
            "cekirdek_x1": config.KARE_PX - pay, "cekirdek_y1": config.KARE_PX - pay,
            "merkez_lon": round(lon, 7), "merkez_lat": round(lat, 7),
            "bbox_3857": ";".join(f"{v:.2f}" for v in bbox),
            "tarih": merkez.get("tarih", ""), "uydu": merkez.get("uydu", ""),
            "kaynak_cozunurluk": merkez.get("kaynak_cozunurluk", ""),
            "kose_tutarli": (len(imzalar) == 1) if imzalar else ""}


def kareleri_indir(sokak_kaydi: Dict, veri_klasoru: Path, ilerleme=None) -> pd.DataFrame:
    hucre = fetch_esri.plan(sokak_kaydi)
    if not hucre:
        raise AnalizHatasi("Kare planı çıkarılamadı.")
    klasor = veri_klasoru / "raw" / YENI_ID
    klasor.mkdir(parents=True, exist_ok=True)
    satirlar = [None] * len(hucre)
    with ThreadPoolExecutor(max_workers=4) as ex:
        isler = {ex.submit(_kare_indir, kid, bbox, klasor): n for n, (kid, bbox) in enumerate(hucre)}
        biten = 0
        for f in isler:
            satirlar[isler[f]] = f.result()
            biten += 1
            if ilerleme:
                ilerleme(biten, len(hucre))
    return pd.DataFrame(satirlar)


# --------------------------------------------------------------------------
# 4-5. Analiz ve skor
# --------------------------------------------------------------------------
def _yollari_ayarla(veri_klasoru: Path, cikti: Path):
    config.VERI = veri_klasoru
    config.HAM = veri_klasoru / "raw"
    config.MANIFEST = veri_klasoru / "manifest.csv"
    config.SOKAKLAR = veri_klasoru / "streets.json"
    config.CIKTI = cikti
    config.ARA = cikti / "ara"
    config.SONUC = cikti / "sonuc"
    config.MODEL = cikti / "model"
    config.SEKILLER = cikti / "figures"
    config.KONTROL = cikti / "kontrol"
    config.REFERANS = REFERANS


def referans() -> Dict:
    return json.loads(REFERANS.read_text(encoding="utf-8"))


def analiz_ve_skor(veri_klasoru: Path, cikti: Path, sokak_id: str) -> Dict:
    """Manifest'teki bir caddeyi analiz eder ve dondurulmuş referansla skorlar."""
    with _kilit:
        _yollari_ayarla(veri_klasoru, cikti)
        kareler = [k for k in veri.manifest_oku() if k.sokak_id == sokak_id]
        if not kareler:
            raise AnalizHatasi("Analiz edilecek kare yok.")
        t = analiz.calistir(kareler, ara=True)
        cizgi = analiz._sokak_cizgileri().get(sokak_id, [])
        ref = referans()
    b = score.uygula(t["binalar"], ref["skor"]) if not t["binalar"].empty else t["binalar"]
    return {"t": t, "b": b, "kareler": kareler, "cizgi": cizgi, "ref": ref}


def ozetle(sonuc: Dict, sokak_id: str) -> Dict:
    """Ekrana gidecek sayılar, uyarılar ve görüntüler."""
    t, b, ref = sonuc["t"], sonuc["b"], sonuc["ref"]
    kalite = t["kalite"]
    n_kare = len(sonuc["kareler"])
    dikis = kalite["nedenler"].fillna("").str.contains("dikiş").sum() if "nedenler" in kalite else 0
    bulanik_red = kalite["nedenler"].fillna("").str.contains("bulanık").any() if "nedenler" in kalite else False
    diger_red = kalite[(kalite["gecti"] == False) & ~kalite["nedenler"].fillna("").str.contains("dikiş|bulanık")]  # noqa: E712
    hedef = ref["keskinlik_hedefi"]
    kesk = pd.to_numeric(kalite.get("keskinlik_ham"), errors="coerce").dropna()
    kesk_med = float(kesk.median()) if len(kesk) else float("nan")
    gecen = kalite[kalite["gecti"] != False]  # noqa: E712
    sigma = float(pd.to_numeric(gecen.get("sigma"), errors="coerce").dropna().median()) if "sigma" in gecen and len(gecen) else float("nan")

    oz = {"n_kare": n_kare, "n_dikis": int(dikis), "bulanik_red": bool(bulanik_red),
          "n_diger_red": int(len(diger_red)), "diger_nedenler": diger_red["nedenler"].tolist() if len(diger_red) else [],
          "keskinlik": kesk_med, "keskinlik_hedef": hedef, "keskinlik_oran": kesk_med / hedef if hedef else float("nan"),
          "sigma": sigma, "uyarilar": [], "skor": None}
    if "uydu" in sonuc["kareler"][0].meta:
        m = [k.meta for k in sonuc["kareler"]]
        oz["uydu"] = sorted({str(x.get("uydu", "")) for x in m if x.get("uydu")})
        oz["tarih"] = sorted({str(x.get("tarih", "")) for x in m if x.get("tarih")})
        oz["kaynak_coz"] = sorted({str(x.get("kaynak_cozunurluk", "")) for x in m if x.get("kaynak_cozunurluk") != ""})

    if b.empty or "skor" not in b:
        return oz
    s = b[b["olcume_giren"].astype(bool) & (b["sokak_id"] == sokak_id)].dropna(subset=["skor"])
    n = len(s)
    oz["n_bina"] = n
    oz["n_bitisik"] = int(s["bitisik"].astype(bool).sum()) if n else 0
    if n >= 2:
        oz["skor"] = float(s["skor"].mean())
        oz["skor_sh"] = float(s["skor"].std() / math.sqrt(n))
    elif n == 1:
        oz["skor"], oz["skor_sh"] = float(s["skor"].iloc[0]), float("nan")
    # parametre tablosu: ortanca (kendi biriminde) + z ortalaması ± SH
    satir = []
    for p in PARAM:
        x = s[p].dropna()
        z = s[f"z_{p}"].dropna() if f"z_{p}" in s else pd.Series(dtype=float)
        satir.append({"parametre": p, "n": len(x), "ortanca": x.median() if len(x) else np.nan,
                      "z_ortalama": z.mean() if len(z) else np.nan,
                      "standart_hata": z.std() / math.sqrt(len(z)) if len(z) > 1 else np.nan})
    oz["parametreler"] = pd.DataFrame(satir)
    oz["binalar"] = s
    # uyarılar
    if n < AZ_BINA:
        oz["uyarilar"].append(f"Yalnızca {n} cephe binası ölçülebildi (20'den az). Sonucun güvenilirliği düşük.")
    if kesk_med < hedef and not bulanik_red:
        oz["uyarilar"].append(
            f"Görüntü hedef keskinlikten biraz bulanık ({kesk_med:.0f} < {hedef:.0f}, hedefin "
            f"%{100 * kesk_med / hedef:.0f}'i). Kenar yoğunluğu ve doku olduğundan düşük çıkabilir.")
    if dikis:
        oz["uyarilar"].append(f"{n_kare} karenin {dikis}'i iki uydu çekiminin birleştiği yerde (dikiş) "
                              "kaldığı için dışarıda bırakıldı.")
    golgeli = kalite["uyarilar"].fillna("").str.contains("gölge").sum() if "uyarilar" in kalite else 0
    if golgeli:
        oz["uyarilar"].append(f"{golgeli} karede gölge oranı %25'i aşıyor (kare işaretlendi, dışarıda bırakılmadı).")
    return oz


# --------------------------------------------------------------------------
# Görüntüler
# --------------------------------------------------------------------------
def kaplama(bgr: np.ndarray, lekeler, giren: set, bitisik: set) -> np.ndarray:
    """Ölçüme giren cephe binaları yarı saydam yeşil (bitişik grup turuncu), diğer lekeler gri çizgi."""
    dolgu = bgr.copy()
    for l in lekeler:
        if l.id in giren:
            cv2.drawContours(dolgu, [l.kontur], -1, (0, 150, 255) if l.id in bitisik else (60, 210, 60),
                             cv2.FILLED)
    out = cv2.addWeighted(dolgu, 0.45, bgr, 0.55, 0)
    for l in lekeler:
        if l.id in giren:
            cv2.drawContours(out, [l.kontur], -1, (0, 150, 255) if l.id in bitisik else (40, 230, 40), 2)
        else:
            cv2.drawContours(out, [l.kontur], -1, (190, 190, 190), 1)
    return out


def _giren(sonuc: Dict, kare_id: str):
    b = sonuc["t"]["binalar"]
    b = b[(b["kare_id"] == kare_id) & b["olcume_giren"].astype(bool)]
    return set(b["leke_id"].astype(int)), set(b.loc[b["bitisik"].astype(bool), "leke_id"].astype(int))


def _yerlestir(ids, liste, eks):
    """Kareleri cadde koordinatında birleştirir (kare numarası yazmadan); eksen çizgisini de döndürür."""
    h, w = next(g for g in liste if g is not None).shape[:2]
    x0, y0, x1, y1 = sokak._mozaik_cercevesi(eks, ids, (h, w))
    tuval = np.zeros((y1 - y0, x1 - x0, 3), np.uint8)
    for k, img in zip(ids, liste):
        if img is not None:
            xs = int(round(eks[k].merkez[0] - w / 2)) - x0
            ys = int(round(eks[k].merkez[1] - h / 2)) - y0
            tuval[ys:ys + h, xs:xs + w] = img
    return tuval, sokak.eksen_cizgisi(eks, (h, w)) - [x0, y0]


def _eksen_ciz(tuval, cizgi, sinir=True):
    """Projedeki mozaiklerle aynı: kalın, koyu konturlu sarı eksen; camgöbeği ±30 m sınırı."""
    out = tuval.copy()
    k = max(6, round(min(out.shape[:2]) / 110))
    if sinir:
        menzil = config.CEPHE_MAX_M / config.PIKSEL_M
        for yan in (1, -1):
            kenar = [A + yan * menzil * n for A, n in sokak._isin_kokleri(cizgi, 8)]
            if len(kenar) > 1:
                cv2.polylines(out, [np.array(kenar).round().astype(np.int32)], False, (255, 255, 0),
                              max(2, k // 3), cv2.LINE_AA)
    c = [cizgi.round().astype(np.int32)]
    cv2.polylines(out, c, False, (25, 25, 25), k + max(4, k // 2), cv2.LINE_AA)
    cv2.polylines(out, c, False, (0, 255, 255), k, cv2.LINE_AA)
    return out


def goruntuler(sonuc: Dict, sokak_id: str) -> Dict[str, np.ndarray]:
    """Mozaikler (RGB): ham + eksen ve bina tespiti (+ eksen)."""
    kareler = sorted(sonuc["kareler"], key=lambda k: k.kare_id)
    cizgi = sonuc["cizgi"]
    eks = sokak.eksen_cografi(kareler, cizgi) if len(cizgi) >= 2 else None
    if eks is None:
        return {}
    ids = [k.kare_id for k in kareler]
    kalite = sonuc["t"]["kalite"]
    gecen = set(kalite[kalite["gecti"] != False]["kare_id"])  # noqa: E712
    ref = sonuc["ref"]
    ham, tes = [], []
    for k in kareler:
        try:
            bgr = veri.goruntu_oku(k.dosya)
        except Exception:
            ham.append(None)
            tes.append(None)
            continue
        ham.append(bgr)
        if k.kare_id not in gecen:          # dışarıda kalan kare: soluk göster
            tes.append((bgr * 0.35).astype(np.uint8))
            continue
        t = detect.tespit(preprocess.adim_1_2(bgr, ref), k)
        tes.append(kaplama(bgr, t["lekeler"], *_giren(sonuc, k.kare_id)))
    out = {}
    for ad, liste in (("ham", ham), ("tespit", tes)):
        if any(g is not None for g in liste):
            tuval, cizgi = _yerlestir(ids, liste, eks)
            out[ad] = cv2.cvtColor(_eksen_ciz(tuval, cizgi, sinir=ad == "ham"), cv2.COLOR_BGR2RGB)
    return out


def isleme_adimlari(sonuc: Dict) -> Dict[str, np.ndarray]:
    """Ortadaki bir kare üzerinde ön işleme ve tespit adımları (RGB)."""
    ref = sonuc["ref"]
    kalite = sonuc["t"]["kalite"]
    gecen = set(kalite[kalite["gecti"] != False]["kare_id"])  # noqa: E712
    kareler = [k for k in sorted(sonuc["kareler"], key=lambda k: k.kare_id) if k.kare_id in gecen]
    if not kareler:
        return {}
    k = kareler[len(kareler) // 2]
    sigma = pd.to_numeric(kalite.set_index("kare_id").loc[k.kare_id].get("sigma"), errors="coerce")
    sigma = 0.0 if pd.isna(sigma) else float(sigma)
    bgr = veri.goruntu_oku(k.dosya)
    rd = preprocess.renk_dengesi(bgr)
    b12 = preprocess.normalize(rd, ref["gri_hedef"]["ort"], ref["gri_hedef"]["sapma"])
    olcum = preprocess.olcum_goruntusu(b12, sigma)
    mg = detect.maske_goruntusu(b12)
    cm = detect.cati_maskesi(mg)
    renkli = np.full(bgr.shape, 40, np.uint8)
    renkli[cm["bitki"]] = (60, 160, 60)
    renkli[cm["golge"]] = (140, 60, 20)
    renkli[cm["gri_cati"]] = (200, 200, 200)
    renkli[cm["kiremit"]] = (40, 110, 230)
    t = detect.tespit(b12, k)
    lekeli = kaplama(bgr, t["lekeler"], *_giren(sonuc, k.kare_id))
    rgb = lambda x: cv2.cvtColor(x, cv2.COLOR_BGR2RGB) if x.ndim == 3 else x  # noqa: E731
    return {"kare_id": k.kare_id, "sigma": sigma,
            "1 · Ham görüntü": rgb(bgr), "2 · Renk dengesi": rgb(rd),
            "3 · Gri yüzey normalizasyonu": rgb(b12),
            "4 · Ölçüm görüntüsü (keskinlik eşitleme + medyan, gri)": olcum,
            "5 · Maske görüntüsü (bilateral)": rgb(mg),
            "6 · Renk eşikleri (kiremit, gri çatı, bitki, gölge)": rgb(renkli),
            "7 · Morfoloji sonrası çatı maskesi": (cm["maske"].astype(np.uint8) * 255),
            "8 · Yapı lekeleri ve cephe binaları": rgb(lekeli)}


# --------------------------------------------------------------------------
# Hepsi bir arada
# --------------------------------------------------------------------------
def yeni_cadde(ad: str, ilce: str, calisma: Path, durum: Callable[[str, float], None] = None) -> Dict:
    durum = durum or (lambda m, p: None)
    osm_ad = ad_duzelt(ad)
    durum(f"OpenStreetMap'te aranıyor: {osm_ad}, {ilce}", 0.05)
    osm = osm_ara(osm_ad, ilce)
    if not osm["yollar"]:
        raise AnalizHatasi(f"'{osm_ad}' {ilce} ilçesinde bulunamadı.")
    gercek_ad = osm["ad"]
    durum("Cadde ekseni çıkarılıyor", 0.12)
    eks = eksen_cikar(osm)
    sokak_kaydi = {"id": YENI_ID, "ad": f"{gercek_ad}, {ilce}", "osm_ad": gercek_ad,
                   "cizgi": eks["cizgi"], "uzunluk_m": eks["uzunluk_m"]}
    veri_k = calisma / "data"
    cikti = calisma / "output"
    veri_k.mkdir(parents=True, exist_ok=True)
    (veri_k / "streets.json").write_text(json.dumps({"sokaklar": [sokak_kaydi]}, ensure_ascii=False),
                                         encoding="utf-8")
    plan = fetch_esri.plan(sokak_kaydi)
    durum(f"Uydu kareleri indiriliyor (0/{len(plan)})", 0.15)
    man = kareleri_indir(sokak_kaydi, veri_k,
                         lambda i, n: durum(f"Uydu kareleri indiriliyor ({i}/{n})", 0.15 + 0.45 * i / n))
    man["sokak_adi"] = sokak_kaydi["ad"]
    man.to_csv(veri_k / "manifest.csv", index=False)
    durum("Ön işleme, bina tespiti, cephe seçimi ve parametreler hesaplanıyor", 0.65)
    sonuc = analiz_ve_skor(veri_k, cikti, YENI_ID)
    sonuc["cikti"] = cikti
    durum("Skor hesaplanıyor", 0.9)
    oz = ozetle(sonuc, YENI_ID)
    oz.update({"ad": gercek_ad, "ilce": ilce, "eksen": eks, "girilen_ad": ad})
    oz["goruntuler"] = goruntuler(sonuc, YENI_ID)
    oz["adimlar"] = isleme_adimlari(sonuc)
    durum("Bitti", 1.0)
    return oz
