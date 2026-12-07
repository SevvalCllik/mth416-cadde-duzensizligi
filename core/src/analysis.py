"""Çalıştırıcı: her kare x her parametre ayrı ayrı, hata yakalayarak.

Bir kare okunamaz ya da kalite kapisından geçemezse yalnızca o kare
"dışarıda" ya da "hata" olarak yazılır. Bir parametre hata verirse yalnızca o
hücre "hata" olur; diğer parametreler ve kareler çalışmaya devam eder.

Kullanım:
    python -m src.analysis                          # manifest'teki tüm kareler
    python -m src.analysis --sokak goz-01           # tek sokak
    python -m src.analysis --gorsel a.png b.png     # tek tek görseller (her biri ayrı)

Çıktılar (output/sonuc/):
    binalar.csv   leke düzeyi: her lekenin 5 parametresi + sayıldı/kesik/bitişik
    kareler.csv   kare düzeyi: kare x parametre, değer + durum + açıklama
    sokaklar.csv  sokak düzeyi: sayılan lekelerin ortancası
    kalite.csv    kalite kapisı ve kullanılan sigma
    hatalar.csv   yakalanan hatalar (ayrıntı: hatalar.log)
"""
import argparse
import traceback
from pathlib import Path
from statistics import median
from typing import Dict, List

import cv2
import numpy as np
import pandas as pd

import config
from src import detect, metrics, preprocess, street as sokak, data_io as veri

PARAM = list(config.PARAMETRELER)


class Kayit:
    def __init__(self):
        self.binalar, self.kareler, self.kalite, self.hatalar = [], [], [], []
        self.log: List[str] = []

    def hata(self, kare_id, asama, e):
        self.hatalar.append({"kare_id": kare_id, "asama": asama, "hata": f"{type(e).__name__}: {e}"})
        self.log.append(f"### {kare_id} / {asama}\n{traceback.format_exc()}")

    def kare_disari(self, kare: veri.Kare, durum: str, aciklama: str):
        for p in PARAM:
            self.kareler.append({"kare_id": kare.kare_id, "sokak_id": kare.sokak_id,
                                 "parametre": p, "deger": np.nan, "n_leke": 0,
                                 "durum": durum, "aciklama": aciklama})


def _referans(kareler: List[veri.Kare], tek: bool) -> Dict:
    try:
        return preprocess.referans_oku()
    except FileNotFoundError:
        if tek:
            print("UYARI: referans.json yok; geçici referans bu görsellerden hesaplandı "
                  "(dondurulmuş değil, sonuçlar diğer çalışmalarla karşılaştırılamaz).")
            return preprocess.kalibre(kareler, yaz=False)
        print("referans.json yok; mevcut karelerle Referans v1 oluşturuluyor...")
        return preprocess.kalibre(kareler)


def _kaydet(yol: Path, img: np.ndarray):
    yol.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".png", img)
    if ok:
        buf.tofile(str(yol))


def _sokak_cizgileri() -> Dict[str, list]:
    import json
    try:
        veri = json.loads(config.SOKAKLAR.read_text(encoding="utf-8"))
        return {s["id"]: s.get("cizgi") or [] for s in veri.get("sokaklar", [])}
    except Exception:
        return {}


def calistir(kareler: List[veri.Kare], tek: bool = False, ara: bool = True) -> Dict[str, pd.DataFrame]:
    kayit = Kayit()
    ref = _referans(kareler, tek)
    hedef = ref["keskinlik_hedefi"]

    # 1. tur: okuma, kalite kapisı, 1-2. adım
    hazir: Dict[str, tuple] = {}
    for k in kareler:
        satir = {"kare_id": k.kare_id, "sokak_id": k.sokak_id}
        try:
            bgr = veri.goruntu_oku(k.dosya)
        except Exception as e:
            kayit.hata(k.kare_id, "okuma", e)
            kayit.kare_disari(k, "hata", f"okuma: {e}")
            kayit.kalite.append({**satir, "gecti": False, "nedenler": f"okuma: {e}"})
            continue
        try:
            kapi = preprocess.kalite_kapisi(bgr, k)
            satir.update({kk: vv for kk, vv in kapi.items() if kk not in ("kare_id", "nedenler", "uyarilar")})
            satir["uyarilar"] = "; ".join(kapi.get("uyarilar", []))
            satir["nedenler"] = "; ".join(kapi["nedenler"])
            if not kapi["gecti"]:
                kayit.kare_disari(k, "dışarıda", satir["nedenler"])
                kayit.kalite.append(satir)
                continue
            bgr12 = preprocess.adim_1_2(bgr, ref)
            satir["keskinlik_ham"] = round(preprocess.keskinlik(bgr12), 1)
            hazir[k.kare_id] = (k, bgr, bgr12, satir)
        except Exception as e:
            kayit.hata(k.kare_id, "ön işleme 1-2", e)
            kayit.kare_disari(k, "hata", f"ön işleme: {e}")
            kayit.kalite.append({**satir, "gecti": False, "nedenler": f"ön işleme: {e}"})

    # Sokak (grup) başına sigma: kalibrasyon sokakları için dondurulmuş değer
    gruplar: Dict[str, List[str]] = {}
    for kid, (k, *_r) in hazir.items():
        gruplar.setdefault(k.sokak_id, []).append(kid)
    sigma: Dict[str, float] = {}
    for g, kids in gruplar.items():
        if g in ref.get("sokak_sigma", {}):
            sigma[g] = ref["sokak_sigma"][g]
            continue
        med = median(hazir[i][3]["keskinlik_ham"] for i in kids)
        if med < hedef * config.KESKINLIK_TOLERANS:
            for i in kids:
                k, _, _, satir = hazir.pop(i)
                neden = f"bulanık: keskinlik {med:.0f} < hedef {hedef:.0f}, eşitlenemez"
                kayit.kare_disari(k, "dışarıda", neden)
                kayit.kalite.append({**satir, "gecti": False, "nedenler": neden})
            continue
        sigma[g] = preprocess.sigma_bul([hazir[i][2] for i in kids], hedef)

    # Sokak ekseni (sokak.py): konumlu karelerde OSM çizgisinden, değilse
    # komşu kareleri şablon eşleştirmeyle hizalayarak
    cizgiler = _sokak_cizgileri()
    eksen: Dict[str, Dict] = {}
    for g in sigma:
        grup = sorted((k for k in kareler if k.sokak_id == g), key=lambda k: k.kare_id)
        ids = [k.kare_id for k in grup]
        try:
            if sokak.cografi_mi(grup) and len(cizgiler.get(g, [])) >= 2:
                e = sokak.eksen_cografi(grup, cizgiler[g])
            elif len(ids) >= 4:
                griler = [cv2.cvtColor(hazir[i][1], cv2.COLOR_BGR2GRAY) if i in hazir else None for i in ids]
                e = sokak.eksenler(ids, griler)
                if e is None:
                    kayit.hatalar.append({"kare_id": g, "asama": "sokak ekseni",
                                          "hata": "kareler eşleştirilemedi; bütün kare kullanıldı"})
                    continue
                e = sokak.ekseni_iyilestir(e, ids, {i: preprocess.gri_yuzey(hazir[i][1]) for i in ids if i in hazir})
            else:
                continue
            eksen[g] = e
            sokak.kaydet(e, config.MODEL / f"sokak_ekseni_{g}.json")
            if ara:
                _kaydet(config.SEKILLER / f"{g}_eksen.png",
                        sokak.mozaik(ids, [hazir[i][1] if i in hazir else None for i in ids], e))
        except Exception as ex:
            kayit.hata(g, "sokak ekseni", ex)

    # 2. tur: ölçüm görüntüsü, tespit, parametreler
    islenen: Dict[str, tuple] = {}
    for kid, (k, bgr, bgr12, satir) in hazir.items():
        satir["sigma"] = sigma[k.sokak_id]
        kayit.kalite.append(satir)
        try:
            olcum = preprocess.olcum_goruntusu(bgr12, sigma[k.sokak_id])
            t = detect.tespit(bgr12, k)
            e = eksen.get(k.sokak_id, {}).get(kid)
            if e is not None:   # her leke yalnızca merkezine en yakın karede sayılır
                for l in t["lekeler"]:
                    l.sayildi = sokak.en_yakin_kare(
                        eksen[k.sokak_id], sokak.sokak_koordinati(e, l.cx, l.cy, olcum.shape)) == kid
            islenen[kid] = (k, bgr12, satir, olcum, t, e)
        except Exception as ex:
            kayit.hata(kid, "ön işleme 3-4 / tespit", ex)
            kayit.kare_disari(k, "hata", f"tespit: {ex}")

    # Cephe binaları: sokağın bütün kareleri birlikte (mozaik üzerinde ışınlar)
    for g, eks_g in eksen.items():
        tes = {kid: (v[4]["etiket"], v[4]["lekeler"]) for kid, v in islenen.items() if v[0].sokak_id == g}
        if not tes:
            continue
        try:
            px = next(v[0].piksel_m for v in islenen.values() if v[0].sokak_id == g)
            cephe = sokak.cephe_mozaik(eks_g, tes, px)
        except Exception as ex:
            kayit.hata(g, "cephe seçimi", ex)
            continue
        for kid, (_, lekeler) in tes.items():
            for l in lekeler:
                l.cephe = (kid, l.id) in cephe
            islenen[kid][2]["sokak_ekseni"] = "var"

    for kid, (k, bgr12, satir, olcum, t, e) in islenen.items():
        satir.setdefault("sokak_ekseni", "yok: bütün kare kullanıldı")
        if ara:
            klasor = config.ARA / k.sokak_id
            _kaydet(klasor / f"{kid}_olcum.png", olcum)
            _kaydet(klasor / f"{kid}_lekeler.png", detect.bindirme(bgr12, t, e))
        v = metrics.OlcumVerisi(olcum=olcum, etiket=t["etiket"], lekeler=t["lekeler"],
                                maske=t["maske"], cekirdek=t["cekirdek"], piksel_m=k.piksel_m)
        degerler, hatali = {}, {}
        for p, fn in metrics.PARAMETRELER.items():
            try:
                degerler[p] = fn(v)
            except Exception as e:
                kayit.hata(kid, f"parametre:{p}", e)
                hatali[p] = f"{type(e).__name__}: {e}"
        sayilan = [l.id for l in t["lekeler"] if l.sayildi]
        yeterli = len(sayilan) >= config.MIN_BINA_KARE      # karede konut dokusu var mı
        giren = [l.id for l in t["lekeler"] if l.sayildi and l.cephe]
        satir["cephe_sayisi"] = len(giren)
        for l in t["lekeler"]:
            kayit.binalar.append({
                "kare_id": kid, "sokak_id": k.sokak_id, "leke_id": l.id,
                "sayildi": l.sayildi, "cephe": l.cephe,
                "olcume_giren": l.sayildi and l.cephe and yeterli, "kesik": l.kesik, "bitisik": l.bitisik,
                "alan_m2": round(l.alan_m2, 1), "cx": round(l.cx, 1), "cy": round(l.cy, 1),
                **{p: degerler.get(p, {}).get(l.id, np.nan) for p in PARAM},
                "dolgunluk": metrics.sekil_dolgunlugu(l)})
        try:
            kontrol = metrics.kontrol_olculeri(v)
        except Exception as e:
            kayit.hata(kid, "kontrol ölçüleri", e)
            kontrol = {}
        satir.update({kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in kontrol.items()})
        for p in PARAM:
            if p in hatali:
                kayit.kareler.append({"kare_id": kid, "sokak_id": k.sokak_id, "parametre": p,
                                      "deger": np.nan, "n_leke": 0, "durum": "hata",
                                      "aciklama": hatali[p]})
                continue
            vals = [degerler[p][i] for i in giren if np.isfinite(degerler[p][i])]
            durum, acik = "tamam", ""
            if not yeterli:
                durum = "yetersiz_bina"
                acik = f"karede {len(sayilan)} leke < {config.MIN_BINA_KARE}; sokak ve skora girmez"
            elif not vals:
                acik = "karede cephe binası yok"
            kayit.kareler.append({"kare_id": kid, "sokak_id": k.sokak_id, "parametre": p,
                                  "deger": float(np.median(vals)) if vals and yeterli else np.nan,
                                  "n_leke": len(vals), "durum": durum, "aciklama": acik})

    return _tablolar(kayit)


def _tablolar(kayit: Kayit) -> Dict[str, pd.DataFrame]:
    binalar = pd.DataFrame(kayit.binalar, columns=[
        "kare_id", "sokak_id", "leke_id", "sayildi", "cephe", "olcume_giren", "kesik", "bitisik", "alan_m2", "cx", "cy",
        *PARAM, "dolgunluk"])
    kareler = pd.DataFrame(kayit.kareler, columns=[
        "kare_id", "sokak_id", "parametre", "deger", "n_leke", "durum", "aciklama"])
    sokak_satir = []
    for s in kareler["sokak_id"].unique():
        b = binalar[(binalar["sokak_id"] == s) & binalar["olcume_giren"]]
        n_kare = int(kareler[(kareler["sokak_id"] == s) & (kareler["durum"] == "tamam")]
                     ["kare_id"].nunique())
        for p in PARAM:
            vals = b[p].dropna()
            durum = "tamam" if len(vals) >= config.MIN_BINA_KARE else "yetersiz_bina"
            sokak_satir.append({"sokak_id": s, "parametre": p,
                                "ortanca": vals.median() if len(vals) else np.nan,
                                "ortalama": vals.mean() if len(vals) else np.nan,
                                "n_leke": len(vals), "n_kare_tamam": n_kare, "durum": durum})
    return {"binalar": binalar, "kareler": kareler, "sokaklar": pd.DataFrame(sokak_satir),
            "kalite": pd.DataFrame(kayit.kalite),
            "hatalar": pd.DataFrame(kayit.hatalar, columns=["kare_id", "asama", "hata"]),
            "_log": kayit.log}


def yaz(t: Dict, klasor: Path = None):
    klasor = klasor or config.SONUC
    klasor.mkdir(parents=True, exist_ok=True)
    for ad, df in t.items():
        if ad.startswith("_"):
            continue
        df.to_csv(klasor / f"{ad}.csv", index=False)
    (klasor / "hatalar.log").write_text("\n".join(t["_log"]) or "hata yok\n", encoding="utf-8")


def ozet(t: Dict) -> str:
    k = t["kareler"]
    if k.empty:
        return "hiç kare işlenmedi"
    tablo = k.pivot_table(index="kare_id", columns="parametre", values="deger", aggfunc="first")
    tablo = tablo.reindex(columns=PARAM)
    durum = k.groupby("kare_id")["durum"].agg(lambda s: ",".join(sorted(set(s))))
    tablo["durum"] = durum
    satirlar = [tablo.round(3).to_string()]
    satirlar.append(f"\nkare: {k['kare_id'].nunique()}  |  tamam hücre: {(k['durum'] == 'tamam').sum()}"
                    f"/{len(k)}  |  hata: {len(t['hatalar'])}")
    return "\n".join(satirlar)


def main():
    ap = argparse.ArgumentParser(description="Beş parametreyi kare kare hesaplar")
    ap.add_argument("--gorsel", nargs="+", help="tek tek analiz edilecek görsel(ler)")
    ap.add_argument("--piksel-m", type=float, default=config.PIKSEL_M,
                    help="--gorsel için m/piksel (varsayılan 0,45)")
    ap.add_argument("--manifest", help="başka bir manifest dosyası")
    ap.add_argument("--sokak", help="yalnızca bu sokak")
    ap.add_argument("--ara-yok", action="store_true", help="ara görüntüleri kaydetme")
    a = ap.parse_args()
    if a.gorsel:
        kareler, tek = veri.tek_gorseller(a.gorsel, a.piksel_m), True
    else:
        kareler, tek = veri.manifest_oku(a.manifest), False
        if a.sokak:
            kareler = [k for k in kareler if k.sokak_id == a.sokak]
    if not kareler:
        print("analiz edilecek kare yok (data/raw/<sokak>/*.png ya da --gorsel)")
        return
    t = calistir(kareler, tek=tek, ara=not a.ara_yok)
    yaz(t)
    print(ozet(t))
    print(f"\nsonuçlar: {config.SONUC}")


if __name__ == "__main__":
    main()
