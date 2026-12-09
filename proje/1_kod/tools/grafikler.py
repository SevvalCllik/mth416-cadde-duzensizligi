"""Rapor grafikleri: parametre z-skorları ve dağılımlar (output/sonuc/skor_leke.csv'den).

    python tools/grafikler.py --hedef output/figures

Z-skorları yöne göre işaretlidir: hepsinde büyük değer = daha düzensiz.
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

PARAM = list(config.PARAMETRELER)
ETIKET = {"sikisiklik": "Sıkışıklık", "kenar_yogunlugu": "Kenar yoğunluğu",
          "yonelim_sapmasi": "Yönelim sapması", "doku_karisikligi": "Doku karışıklığı",
          "sekil_duzeni": "Şekil düzeni"}
CADDE = {"kar-01": "Fevzipaşa Cd. (Karagümrük)", "goz-01": "Tütüncü Mehmet Efendi Cd. (Göztepe)",
         "cag-01": "Yıldızhan Cd. (Çağlayan)"}
KISA = {"kar-01": "Karagümrük", "goz-01": "Göztepe", "cag-01": "Çağlayan"}
RENK = {"kar-01": "#2a78d6", "goz-01": "#eb6834", "cag-01": "#1baf7a"}   # doğrulanmış kategorik sıra
YUZEY, MUREKKEP, IKINCIL, IZGARA = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"


def _eksen_stili(ax):
    ax.set_facecolor(YUZEY)
    for k in ("top", "right", "left"):
        ax.spines[k].set_visible(False)
    ax.spines["bottom"].set_color(IKINCIL)
    ax.tick_params(colors=IKINCIL, labelsize=9, length=0)
    ax.yaxis.grid(True, color=IZGARA, linewidth=0.8)
    ax.set_axisbelow(True)


def z_ozet(skor):
    rows = []
    for g, d in skor.groupby("sokak_id"):
        for p in PARAM + ["skor"]:
            x = d[p if p == "skor" else f"z_{p}"].dropna()
            rows.append({"sokak_id": g, "parametre": p, "n": len(x), "z_ortalama": x.mean(),
                         "standart_hata": x.std() / np.sqrt(len(x)) if len(x) > 1 else np.nan})
    return pd.DataFrame(rows)


def cubuk(oz, yol):
    gruplar = PARAM + ["skor"]
    sokaklar = [s for s in CADDE if s in set(oz["sokak_id"])]
    fig, ax = plt.subplots(figsize=(10.5, 4.8), dpi=200, facecolor=YUZEY)
    _eksen_stili(ax)
    w = 0.26
    x0 = np.arange(len(gruplar), dtype=float)
    x0[-1] += 0.5                                   # bileşik skor ayrı dursun
    for i, s in enumerate(sokaklar):
        d = oz[oz["sokak_id"] == s].set_index("parametre").loc[gruplar]
        x = x0 + (i - (len(sokaklar) - 1) / 2) * (w + 0.02)
        ax.bar(x, d["z_ortalama"], width=w, color=RENK[s], label=CADDE[s], zorder=2)
        ax.errorbar(x, d["z_ortalama"], yerr=d["standart_hata"], fmt="none",
                    ecolor=IKINCIL, elinewidth=1, capsize=2, zorder=3)
        for xi, v, se in zip(x, d["z_ortalama"], d["standart_hata"].fillna(0)):
            ust = v + se if v >= 0 else v - se
            ax.text(xi, ust + (0.04 if v >= 0 else -0.04), f"{v:+.2f}", ha="center",
                    va="bottom" if v >= 0 else "top", fontsize=7, color=MUREKKEP)
    ax.axhline(0, color=IKINCIL, linewidth=1, zorder=1)
    ax.axvline((x0[-2] + x0[-1]) / 2, color=IZGARA, linewidth=1, linestyle="--")
    ax.set_xticks(x0, [ETIKET.get(p, "Bileşik skor") for p in gruplar], color=MUREKKEP, fontsize=9)
    ax.set_ylabel("ortalama z (büyük = daha düzensiz)", color=IKINCIL, fontsize=9)
    ax.set_title("Parametrelere göre z-skoru (cephe binaları, ortalama ± standart hata)",
                 loc="left", color=MUREKKEP, fontsize=11)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", bbox_to_anchor=(0, -0.1), ncol=3)
    fig.tight_layout()
    fig.savefig(yol, facecolor=YUZEY)
    plt.close(fig)


def dagilim(skor, yol):
    sokaklar = [s for s in CADDE if s in set(skor["sokak_id"])]
    fig, axs = plt.subplots(1, len(PARAM), figsize=(12, 4.2), dpi=200, sharey=True, facecolor=YUZEY)
    rng = np.random.default_rng(0)
    for ax, p in zip(axs, PARAM):
        _eksen_stili(ax)
        for i, s in enumerate(sokaklar):
            z = skor.loc[skor["sokak_id"] == s, f"z_{p}"].dropna().clip(-3, 3)
            ax.scatter(i + rng.uniform(-0.18, 0.18, len(z)), z, s=10, color=RENK[s], alpha=0.75,
                       edgecolors=YUZEY, linewidths=0.5, zorder=2)
            if len(z):
                ax.hlines(z.median(), i - 0.3, i + 0.3, color=MUREKKEP, linewidth=2, zorder=3)
            ax.text(i, -3.35, f"n={len(z)}", ha="center", fontsize=7, color=IKINCIL)
        ax.axhline(0, color=IKINCIL, linewidth=0.8, zorder=1)
        ax.set_xticks(range(len(sokaklar)), [KISA[s] for s in sokaklar], fontsize=7.5)
        ax.set_title(ETIKET[p], fontsize=9.5, color=MUREKKEP)
        ax.set_ylim(-3.6, 3.2)
    axs[0].set_ylabel("bina z-skoru (büyük = daha düzensiz)", color=IKINCIL, fontsize=9)
    eller = [plt.Line2D([], [], marker="o", linestyle="", color=RENK[s], label=CADDE[s]) for s in sokaklar]
    eller.append(plt.Line2D([], [], color=MUREKKEP, linewidth=2, label="ortanca"))
    fig.legend(handles=eller, frameon=False, fontsize=8.5, loc="lower center", ncol=4)
    fig.suptitle("Bina düzeyinde z-skoru dağılımı (her nokta bir cephe binası; ±3'te kırpıldı)",
                 x=0.01, ha="left", fontsize=11, color=MUREKKEP)
    fig.tight_layout(rect=(0, 0.07, 1, 0.97))
    fig.savefig(yol, facecolor=YUZEY)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hedef", default=str(config.SEKILLER))
    a = ap.parse_args()
    hedef = Path(a.hedef)
    hedef.mkdir(parents=True, exist_ok=True)
    skor = pd.read_csv(config.SONUC / "skor_leke.csv")
    skor = skor[skor["olcume_giren"].astype(bool)]
    oz = z_ozet(skor)
    oz.round(3).to_csv(hedef / "z_skor_ozet.csv", index=False)
    cubuk(oz, hedef / "z_skor_parametreler.png")
    dagilim(skor, hedef / "z_skor_dagilim.png")
    print(hedef)


if __name__ == "__main__":
    main()
