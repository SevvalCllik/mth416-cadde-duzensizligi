"""Doğrulama: numaralı kontrol görüntüleri + elle etiketleme (Hafta 8-9).

Bu bir "bağımsız test" değil, "tutarlılık kontrolü"dür: skorun insan
yargısıyla ne ölçüde örtüştüğü sayıya dökülür (Çalışma Raporu 1, 2.7).

1) Şablon:   python -m src.validate --sablon
   data/etiketler.csv oluşur. Skor İÇERMEZ (kör etiketleme). Lekeler rastgele
   sırayla "oncelik" alır; zaman yetmezse ilk 50 satır etiketlenir.
   Numaralı görüntüler: output/ara/<sokak>/<kare>_lekeler.png
   etiket sütununa:  duzenli | duzensiz | bina_degil

2) Ölçüm:    python -m src.validate
   - tespit doğruluğu: etiketlenen lekelerin kaçı gerçekten bina
   - AUC: skorun "düzensiz" etiketini ne kadar ayırdığı (0,5 = rastgele, 1 = tam)
   - her parametrenin tek başına AUC'si
"""
import argparse

import numpy as np
import pandas as pd

import config

PARAM = list(config.PARAMETRELER)
GECERLI = {"duzenli", "duzensiz", "bina_degil"}


def sablon(tohum: int = 416) -> pd.DataFrame:
    b = pd.read_csv(config.SONUC / "binalar.csv")
    b = b[b["olcume_giren"].astype(bool)][["kare_id", "sokak_id", "leke_id"]].copy()
    rng = np.random.default_rng(tohum)
    b["oncelik"] = rng.permutation(len(b)) + 1
    b["etiket"] = ""
    b["not"] = ""
    if config.ETIKETLER.exists():   # dolu etiketleri koru
        eski = pd.read_csv(config.ETIKETLER, dtype=str).fillna("")
        eski = eski[["kare_id", "leke_id", "etiket", "not"]]
        eski["leke_id"] = eski["leke_id"].astype(int)
        b = b.drop(columns=["etiket", "not"]).merge(eski, on=["kare_id", "leke_id"], how="left")
        b[["etiket", "not"]] = b[["etiket", "not"]].fillna("")
    b = b.sort_values("oncelik")
    config.ETIKETLER.parent.mkdir(parents=True, exist_ok=True)
    b.to_csv(config.ETIKETLER, index=False)
    return b


def auc(skor, etiket) -> float:
    """Mann-Whitney ile AUC: rastgele bir düzensiz lekenin skorunun rastgele
    bir düzenli lekeninkinden büyük olma olasılığı."""
    s = pd.Series(skor, dtype=float)
    y = pd.Series(etiket, dtype=bool)
    ok = s.notna()
    s, y = s[ok], y[ok]
    n1, n0 = int(y.sum()), int((~y).sum())
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = s.rank()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def degerlendir() -> pd.DataFrame:
    e = pd.read_csv(config.ETIKETLER, dtype={"etiket": str}).fillna({"etiket": ""})
    e["etiket"] = e["etiket"].str.strip().str.lower()
    bilinmeyen = sorted(set(e["etiket"]) - GECERLI - {""})
    if bilinmeyen:
        print(f"UYARI: tanınmayan etiketler yok sayıldı: {bilinmeyen}")
    e = e[e["etiket"].isin(GECERLI)]
    if e.empty:
        raise SystemExit("etiketlenmiş leke yok: data/etiketler.csv'de 'etiket' sütununu doldurun")
    skor = pd.read_csv(config.SONUC / "skor_leke.csv")
    m = e.merge(skor, on=["kare_id", "leke_id"], how="left", suffixes=("", "_s"))
    sonuc = [{"olcu": "etiketlenen_leke", "deger": len(m)},
             {"olcu": "tespit_dogrulugu", "deger": float((m["etiket"] != "bina_degil").mean())}]
    b = m[m["etiket"] != "bina_degil"]
    y = b["etiket"] == "duzensiz"
    sonuc += [{"olcu": "duzensiz_orani", "deger": float(y.mean()) if len(b) else np.nan},
              {"olcu": "AUC_bilesik_skor", "deger": auc(b["skor"], y)}]
    for p in PARAM:
        sonuc.append({"olcu": f"AUC_{p}", "deger": auc(config.PARAMETRELER[p] * b[p], y)})
    out = pd.DataFrame(sonuc)
    out.to_csv(config.SONUC / "dogrulama.csv", index=False)
    if len(m) < 50:
        print(f"UYARI: {len(m)} leke etiketli; raporun alt sınırı 50")
    return out


def main():
    ap = argparse.ArgumentParser(description="Doğrulama")
    ap.add_argument("--sablon", action="store_true", help="etiketleme şablonunu oluştur")
    a = ap.parse_args()
    if a.sablon:
        b = sablon()
        print(f"{config.ETIKETLER}: {len(b)} leke; önce 'oncelik' 1-50 arasını etiketleyin")
        print(f"numaralı görüntüler: {config.ARA}/<sokak>/<kare>_lekeler.png")
    else:
        print(degerlendir().round(3).to_string(index=False))


if __name__ == "__main__":
    main()
