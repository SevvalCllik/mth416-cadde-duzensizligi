"""Sağlamlık testleri: farklı ve bozuk girdilerle kod çökmeden sonuç vermeli.

Proje yönergesi: "kod birden fazla kez farklı input ile test edilmelidir".
Testler kendi geçici klasörlerinde sentetik veriyle çalışır; gerçek veriye
dokunmaz.

    python -m pytest -q tests
"""
import importlib
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
sys.path.insert(0, str(KOK / "tools"))


@pytest.fixture(scope="module")
def ortam(tmp_path_factory):
    """Sentetik 3 sokak x 3 kare, ayrı veri/çıktı klasörü, referans kalibre."""
    kok = tmp_path_factory.mktemp("mat416")
    os.environ["MAT416_VERI"] = str(kok / "data")
    os.environ["MAT416_CIKTI"] = str(kok / "output")
    import config
    importlib.reload(config)
    import sentetik
    importlib.reload(sentetik)
    sentetik.uret(kok / "data", kare_sayisi=3)
    from src import analiz, detect, metrics, preprocess, score, validate, veri
    for m in (veri, preprocess, detect, metrics, analiz, score, validate):
        importlib.reload(m)
    preprocess.kalibre()
    return {"kok": kok, "analiz": analiz, "veri": veri, "score": score}


def _hucreler(t, kare_id):
    return t["kareler"][t["kareler"]["kare_id"] == kare_id]


def test_tum_kareler_her_parametre(ortam):
    t = ortam["analiz"].calistir(ortam["veri"].manifest_oku(), ara=False)
    k = t["kareler"]
    assert k["kare_id"].nunique() == 9
    assert len(k) == 9 * 5                       # her kare x her parametre bir satır
    assert (k["durum"] == "tamam").all(), k[k["durum"] != "tamam"]
    assert t["hatalar"].empty


def test_parametreler_dogru_yonde(ortam):
    t = ortam["analiz"].calistir(ortam["veri"].manifest_oku(), ara=False)
    s = t["sokaklar"].pivot(index="sokak_id", columns="parametre", values="ortanca")
    assert s.loc["plan-01", "yonelim_sapmasi"] < s.loc["pls-01", "yonelim_sapmasi"]
    assert s.loc["plan-01", "sekil_duzeni"] > s.loc["pls-01", "sekil_duzeni"]
    assert s.loc["plan-01", "sikisiklik"] > s.loc["pls-01", "sikisiklik"]


def _yaz(kok, ad, img=None, ham=None):
    yol = kok / ad
    if ham is not None:
        yol.write_bytes(ham)
    else:
        cv2.imwrite(str(yol), img)
    return yol


def test_bozuk_ve_tuhaf_girdiler_cokmez(ortam, tmp_path):
    rng = np.random.default_rng(0)
    gercek = next((ortam["kok"] / "data" / "raw" / "pls-01").glob("*.png"))
    girdiler = {
        "gurultu": _yaz(tmp_path, "gurultu.png", rng.integers(0, 255, (512, 512, 3), dtype=np.uint8)),
        "beyaz": _yaz(tmp_path, "beyaz.png", np.full((512, 512, 3), 255, np.uint8)),
        "siyah": _yaz(tmp_path, "siyah.png", np.zeros((512, 512, 3), np.uint8)),
        "yesil": _yaz(tmp_path, "yesil.png", np.full((512, 512, 3), (40, 140, 50), np.uint8)),
        "minik": _yaz(tmp_path, "minik.png", np.full((20, 20, 3), 128, np.uint8)),
        "gri_kanal": _yaz(tmp_path, "gri_kanal.png", cv2.imread(str(gercek), cv2.IMREAD_GRAYSCALE)),
        "bozuk": _yaz(tmp_path, "bozuk.png", ham=b"bu bir png degil"),
        "bos": _yaz(tmp_path, "bos.png", ham=b""),
        "gercek": gercek,
    }
    yollar = list(girdiler.values()) + [tmp_path / "olmayan.png"]
    t = ortam["analiz"].calistir(ortam["veri"].tek_gorseller(yollar), tek=True, ara=False)
    k = t["kareler"]
    assert k["kare_id"].nunique() == len(yollar)      # her girdi için sonuç satırı var
    assert len(k) == len(yollar) * 5
    assert set(_hucreler(t, gercek.stem)["durum"]) == {"tamam"}
    print(k.groupby("kare_id")[["durum", "aciklama"]].first().to_string())
    for ad in ("minik", "bozuk", "bos", "olmayan"):
        assert set(_hucreler(t, ad)["durum"]) == {"hata"}, ad
    for ad in ("gurultu", "beyaz", "siyah", "yesil"):
        assert set(_hucreler(t, ad)["durum"]) <= {"dışarıda", "hata", "yetersiz_bina", "tamam"}


def test_bir_parametre_coker_digerleri_calisir(ortam, monkeypatch):
    from src import metrics

    def patlak(v):
        raise RuntimeError("bilerek bozuldu")
    monkeypatch.setitem(metrics.PARAMETRELER, "doku_karisikligi", patlak)
    kareler = ortam["veri"].manifest_oku()[:1]
    t = ortam["analiz"].calistir(kareler, ara=False)
    k = t["kareler"].set_index("parametre")
    assert k.loc["doku_karisikligi", "durum"] == "hata"
    assert (k.drop("doku_karisikligi")["durum"] == "tamam").all()


def test_yeni_sokak_eski_sonuclari_degistirmez(ortam):
    """Dondurulmuş referans: bir sokak tek başına ya da hepsiyle birlikte
    işlense de aynı sonucu almalı."""
    an, v = ortam["analiz"], ortam["veri"]
    hepsi = an.calistir(v.manifest_oku(), ara=False)["kareler"]
    tek = an.calistir([k for k in v.manifest_oku() if k.sokak_id == "plan-01"], ara=False)["kareler"]
    a = hepsi[hepsi["sokak_id"] == "plan-01"].set_index(["kare_id", "parametre"])["deger"]
    b = tek.set_index(["kare_id", "parametre"])["deger"]
    pd.testing.assert_series_equal(a.sort_index(), b.sort_index())


def test_skor_ve_disarida_birakma(ortam):
    t = ortam["analiz"].calistir(ortam["veri"].manifest_oku(), ara=False)
    sc = ortam["score"]
    b = sc.uygula(t["binalar"], sc.skor_kalibre(t["binalar"]))
    oz = sc.sokak_ozeti(b).set_index("sokak_id")
    assert oz.loc["pls-01", "skor_ortalama"] > oz.loc["plan-01", "skor_ortalama"]
    loo = sc.disarida_birakma(t["binalar"])
    assert len(loo) == 3 and loo["fark"].notna().all()


def test_sokak_ekseni_karelerden_bulunur(ortam):
    """Büyük bir görüntüden döndürülmüş ızgarayla 6 kare kesilir (2 sütun x 3 sıra);
    ızgara vektörü yalnızca görüntü eşleştirmeyle geri bulunmalı."""
    import cv2
    import sentetik
    from src import sokak
    rng = np.random.default_rng(1)
    buyuk = np.vstack([np.hstack([sentetik.kare_uret("plansiz", rng) for _ in range(5)]) for _ in range(5)])
    u = np.array([300.0, 414.0])                    # |u| ~ 511, sokak yönü
    v = np.array([u[1], -u[0]])
    c0 = np.array([900.0, 600.0])
    griler = []
    for n in range(6):
        c = c0 + (n // 2) * u + (n % 2) * v
        x, y = (c - 256).astype(int)
        griler.append(cv2.cvtColor(buyuk[y:y + 512, x:x + 512], cv2.COLOR_BGR2GRAY))
    iz = sokak.izgara_bul(griler)
    assert iz is not None
    assert np.allclose(iz["u"], u, atol=2) and np.allclose(iz["v"], v, atol=2)


def test_konumlu_karelerde_cephe_secimi(ortam):
    """Yeniden indirme yolu: fetch_esri'nin planladığı kareler + OSM çizgisi.

    Sokağın iki yanına ön sıra (yola bakan) ve arka sıra binalar konur; arka
    sıradakiler ön binanın tam arkasında. Cephe seçimi ön sırayı almalı, arka
    sırayı almamalı; her bina bir kez sayılmalı.
    """
    import fetch_esri
    from src import detect, sokak, veri
    importlib.reload(sokak)
    lon0, lat0 = 28.940, 41.026
    cizgi = [[lon0, lat0], [lon0 + 0.0030, lat0 + 0.0035]]          # ~460 m, eğik
    plan = fetch_esri.plan({"id": "geo-01", "cizgi": cizgi})
    assert plan and len(plan) >= 4
    kutular = {kid: b for kid, b in plan}
    m = (plan[0][1][2] - plan[0][1][0]) / 512
    xmin = min(b[0] for b in kutular.values())
    ymax = max(b[3] for b in kutular.values())

    def dunya(X, Y):
        return np.array([(X - xmin) / m, (ymax - Y) / m])
    A, B = (dunya(*fetch_esri.merc(*p)) for p in cizgi)
    d = (B - A) / np.linalg.norm(B - A)
    n = np.array([-d[1], d[0]])
    binalar = []                                   # (tür, çokgen, dünya pikseli)
    for s in np.arange(40, np.linalg.norm(B - A) - 40, 48):
        for yan in (1, -1):
            for tur, en_merkez, boy in (("on", 27, 40), ("arka", 59, 24)):
                c = A + s * d + yan * en_merkez * n
                poly = np.array([c + a * d * boy / 2 + b * n * 13 for a, b in
                                 ((-1, -1), (1, -1), (1, 1), (-1, 1))])
                binalar.append((tur, poly))
    kareler, tespitler, sahip = [], {}, {}
    for kid, b in plan:
        ofs = np.array([(b[0] - xmin) / m, (ymax - b[3]) / m])
        kareler.append(veri.Kare(kid, "geo-01", Path(kid), meta={"bbox_3857": ";".join(map(str, b))}))
        lekeler = []
        for bid, (tur, poly) in enumerate(binalar, 1):
            p = poly - ofs
            cx, cy = p.mean(axis=0)
            ic = 32 <= cx < 480 and 32 <= cy < 480      # çekirdek bölge kuralı
            if not (-30 < cx < 542 and -30 < cy < 542):
                continue
            lekeler.append(detect.Leke(bid, p.round().astype(np.int32).reshape(-1, 1, 2), 500, 100.0,
                                       float(cx), float(cy), (0, 0, 1, 1), ic, False, False))
            if ic:
                sahip.setdefault(bid, []).append(kid)
        tespitler[kid] = (None, lekeler)
    assert all(len(v) == 1 for v in sahip.values())  # her bina tek karede
    eks = sokak.eksen_cografi(kareler, cizgi)
    secilen = {lid for _, lid in sokak.cephe_mozaik(eks, tespitler, 0.45)}
    on = {i for i, (t, _) in enumerate(binalar, 1) if t == "on"}
    arka = {i for i, (t, _) in enumerate(binalar, 1) if t == "arka"}
    assert on <= secilen, f"eksik ön bina: {sorted(on - secilen)}"
    assert not (arka & secilen), f"arka sıra seçildi: {sorted(arka & secilen)}"
