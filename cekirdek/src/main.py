"""Bütün zinciri sırayla çalıştırır.

    python -m src.main             # var olan referans korunur
    python -m src.main --yeniden   # Referans v1 baştan (ön işleme + skor)

Sıra: kalibrasyon (yoksa) -> analiz -> skor kalibrasyonu (yoksa) -> skor +
dışarıda bırakma testi -> etiketleme şablonu.
"""
import argparse
import sys

import pandas as pd

import config
from src import analiz, preprocess, score, validate, veri


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yeniden", action="store_true", help="referansı baştan oluştur")
    a = ap.parse_args()
    kareler = veri.manifest_oku()
    if not kareler:
        sys.exit("kare yok: data/raw/<sokak>/*.png ekleyin ya da tools/fetch_esri.py çalıştırın")

    print("== 1. Ön işleme referansı")
    if a.yeniden or not config.REFERANS.exists():
        preprocess.kalibre(kareler)
    ref = preprocess.referans_oku()
    print(f"   Referans {ref['surum']}: {ref['sokaklar']}, keskinlik hedefi {ref['keskinlik_hedefi']}")

    print("== 2. Analiz (kare x parametre)")
    t = analiz.calistir(kareler)
    analiz.yaz(t)
    print(analiz.ozet(t))

    print("== 3. Skor")
    ref = preprocess.referans_oku()
    if a.yeniden or "skor" not in ref:
        ref["skor"] = score.skor_kalibre(t["binalar"])
        preprocess.referans_yaz(ref)
    b = score.uygula(t["binalar"], ref["skor"])
    b.to_csv(config.SONUC / "skor_leke.csv", index=False)
    oz = score.sokak_ozeti(b)
    oz.to_csv(config.SONUC / "skor_sokak.csv", index=False)
    score.kutu_grafigi(b, config.SEKILLER / "kutu_grafigi.png")
    print(oz.round(3).to_string(index=False))
    loo = score.disarida_birakma(t["binalar"])
    if not loo.empty:
        loo.to_csv(config.SONUC / "disarida_birakma.csv", index=False)
        print("\nDışarıda bırakma testi:\n" + loo.round(3).to_string(index=False))

    print("== 4. Etiketleme şablonu")
    validate.sablon()
    print(f"   {config.ETIKETLER}")
    print(f"\nTüm çıktılar: {config.CIKTI}")


if __name__ == "__main__":
    pd.set_option("display.width", 160)
    main()
