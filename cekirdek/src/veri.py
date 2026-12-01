"""Görüntü okuma ve kare listesi (manifest).

Her kare bir `Kare` kaydıdır. Manifest yoksa data/raw/<sokak>/*.png taranır;
o durumda çekirdek bölge bilgisi olmadığı için kenar payı kuralı kullanılır.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import cv2
import numpy as np
import pandas as pd

import config

UZANTILAR = {".png", ".tif", ".tiff", ".jpg", ".jpeg", ".bmp"}


class GoruntuHatasi(Exception):
    """Görüntü okunamadı ya da analiz edilemeyecek durumda."""


@dataclass
class Kare:
    kare_id: str
    sokak_id: str
    dosya: Path
    piksel_m: float = config.PIKSEL_M
    # çekirdek bölge (piksel, [x0, x1) x [y0, y1)); None ise kenar payı kuralı
    cekirdek: Optional[tuple] = None
    meta: Dict[str, object] = field(default_factory=dict)


def goruntu_oku(yol) -> np.ndarray:
    """Görüntüyü 8 bit, 3 kanallı BGR olarak döndürür.

    Gri, saydam (4 kanal) ve 16 bit görüntüler dönüştürülür. Saydam
    piksellerin oranı yüksekse (boş karo) hata verir.
    """
    yol = Path(yol)
    if not yol.exists():
        raise GoruntuHatasi(f"dosya yok: {yol}")
    ham = np.fromfile(str(yol), dtype=np.uint8)  # Türkçe karakterli yollar için
    if ham.size == 0:
        raise GoruntuHatasi("dosya boş")
    img = cv2.imdecode(ham, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise GoruntuHatasi("görüntü çözülemedi (bozuk ya da desteklenmeyen biçim)")
    if img.dtype != np.uint8:
        img = cv2.normalize(img, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    elif img.shape[2] == 4:
        alfa = img[..., 3]
        if (alfa < 128).mean() > 0.2:
            raise GoruntuHatasi("görüntünün %20'den fazlası saydam (boş karo)")
        img = img[..., :3].copy()
    elif img.shape[2] != 3:
        raise GoruntuHatasi(f"beklenmeyen kanal sayısı: {img.shape[2]}")
    h, w = img.shape[:2]
    if min(h, w) < config.MIN_KENAR_PX:
        raise GoruntuHatasi(f"görüntü çok küçük: {w}x{h}")
    return img


def _cekirdek(satir) -> Optional[tuple]:
    alanlar = ["cekirdek_x0", "cekirdek_y0", "cekirdek_x1", "cekirdek_y1"]
    if all(a in satir and pd.notna(satir[a]) for a in alanlar):
        return tuple(int(satir[a]) for a in alanlar)
    return None


def manifest_oku(yol: Path = None) -> List[Kare]:
    """Manifest'teki kareleri döndürür; manifest yoksa klasörü tarar."""
    yol = Path(yol) if yol else config.MANIFEST
    if yol.exists():
        df = pd.read_csv(yol)
        kareler = []
        for _, s in df.iterrows():
            dosya = Path(s["dosya"])
            if not dosya.is_absolute():
                dosya = yol.parent / dosya
            meta = {k: s[k] for k in df.columns
                    if k not in {"kare_id", "sokak_id", "dosya", "piksel_m"} and pd.notna(s[k])}
            kareler.append(Kare(
                kare_id=str(s["kare_id"]), sokak_id=str(s["sokak_id"]), dosya=dosya,
                piksel_m=float(s.get("piksel_m", config.PIKSEL_M) or config.PIKSEL_M),
                cekirdek=_cekirdek(s), meta=meta))
        return kareler
    return klasor_tara(config.HAM)


def klasor_tara(kok: Path) -> List[Kare]:
    kareler = []
    if not kok.exists():
        return kareler
    for d in sorted(p for p in kok.iterdir() if p.is_dir()):
        for f in sorted(d.iterdir()):
            if f.suffix.lower() in UZANTILAR:
                kareler.append(Kare(kare_id=f.stem, sokak_id=d.name, dosya=f))
    return kareler


def tek_gorseller(yollar, piksel_m: float = config.PIKSEL_M) -> List[Kare]:
    """Komut satırından verilen tek tek görseller. Her görsel kendi grubudur."""
    kareler = []
    for y in yollar:
        y = Path(y)
        kareler.append(Kare(kare_id=y.stem, sokak_id=f"tek:{y.stem}", dosya=y,
                            piksel_m=piksel_m))
    return kareler
