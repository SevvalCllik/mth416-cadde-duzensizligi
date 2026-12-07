"""Projenin bütün sabitleri tek yerde.

Eşiklerin çoğu ilk denemelerden gelen kaba değerlerdir; gerçek karelerde
ayarlanması gerekenler "AYAR" notuyla işaretlendi. Bir eşik değiştiğinde
referans dosyası yeniden kalibre edilmelidir (python -m src.preprocess --kalibre).

Veri ve çıktı klasörleri ortam değişkeniyle değiştirilebilir:
    MAT416_VERI=/yol/veri  MAT416_CIKTI=/yol/cikti  python -m src.analysis
(testler ve sentetik deneme bunu kullanır).
"""
import os
from pathlib import Path

KOK = Path(__file__).resolve().parent

# --- Klasörler -------------------------------------------------------------
VERI = Path(os.environ.get("MAT416_VERI", KOK / "data"))
HAM = VERI / "raw"                      # data/raw/<sokak_id>/<kare>.png
MANIFEST = VERI / "manifest.csv"
SOKAKLAR = VERI / "streets.json"
ETIKETLER = VERI / "etiketler.csv"      # elle etiketleme (validate.py üretir)

CIKTI = Path(os.environ.get("MAT416_CIKTI", KOK / "output"))
ARA = CIKTI / "ara"                     # ara görüntüler (PNG, asla JPEG)
SONUC = CIKTI / "sonuc"                 # CSV tabloları
MODEL = CIKTI / "model"
REFERANS = MODEL / "referans.json"      # dondurulmuş sabitler (Referans v1)
SEKILLER = CIKTI / "figures"
KONTROL = CIKTI / "kontrol"             # numaralı kontrol görüntüleri

# --- Görüntü ölçeği (Hafta 2) ---------------------------------------------
PIKSEL_M = 0.45          # yer örnekleme aralığı, m/piksel
KARE_PX = 512            # indirilen kare boyutu
CEKIRDEK_PAYI_PX = 32    # indirmede her kenara eklenen pay; çekirdek = 448 px
KENAR_PAYI_PX = 10       # çekirdek bilgisi yoksa: kenara 10 px'den yakın leke sayılmaz

# --- Kalite kapısı ---------------------------------------------------------
KAYNAK_COZ_MAX = 0.5     # m; manifest'te kaynak çözünürlük varsa kontrol edilir
GOLGE_MAX = 0.25         # aşan kare UYARI ile işaretlenir, dışarıda kalmaz (Çalışma Raporu 1)
GRI_MIN = 0.02           # normalizasyon için gereken en az gri yüzey oranı
KESKINLIK_TOLERANS = 0.85  # sokak keskinliği < hedef*0,85 ise eşitlenemez (bulanık)
MIN_KENAR_PX = 64        # bundan küçük görüntü analiz edilmez

# --- Ön işleme (Hafta 2, 4, 5) --------------------------------------------
GRI_S_MAX = 40           # gri (değişmez) yüzey: düşük doygunluk
GRI_V_MIN = 60           # ... çok karanlık değil (gölge değil)
GRI_V_MAX = 200          # ... çok parlak değil (patlamış değil)
SIGMA_ADIM = 0.05        # keskinlik eşitlemede Gauss sigma adımı
SIGMA_MAX = 2.0
MEDYAN_K = 3

# --- Bina maskesi (Hafta 2, 4, 5, 6) --------------------------------------
BILATERAL = (7, 50, 50)  # yalnızca maske görüntüsünde
BITKI_EXG = 30           # 2G-R-B eşiği, renk dengesinden SONRA. AYAR
GOLGE_V = 70             # HSV V eşiği
KIREMIT_H_ALT = 18       # kiremit tonu: H <= 18 ya da H >= 170 (OpenCV 0-179)
KIREMIT_H_UST = 170
KIREMIT_S = 70
MORF_K = 5               # açma-kapama çekirdeği (elips)
MIN_ALAN_PX = 200        # ~40 m²; daha küçük lekeler elenir
BITISIK_M2 = 500         # bundan büyük leke "bitişik grup" olarak işaretlenir
# Ölçüme giren çatı türleri: kiremit (ton eşiği) + gri (Otsu). Yalnızca kiremit
# alındığında sokağa bakan gri bina görünmüyor, ışın içinden geçip arkadaki
# binayı cephe sayıyordu. Bedeli: sokağa bakan boş arsa/meydan da leke olabilir
# (etiketlemede "bina_degil" ile ölçülür).
CATI_TURLERI = ("kiremit", "gri")

# --- Sokak ekseni ve cephe binaları --------------------------------------
ESLESME_MIN = 0.95       # kare eşleştirmede kabul edilen en düşük benzerlik
IZGARA_ADIM_MIN = 450    # komşu kare merkezleri arası beklenen uzaklık (piksel)
IZGARA_ADIM_MAX = 560
EKSEN_KAYMA_PX = 40      # eksen ince ayarı: en çok ±18 m kaydırma
EKSEN_ACI_DER = 4        # ... ve ±4° döndürme; sınıra dayanırsa ince ayar reddedilir
CEPHE_MAX_M = 30         # eksenden bu mesafeye kadar ilk çarpılan leke cephe binası
CEPHE_ISIN_ADIM_PX = 2   # eksen boyunca ışın aralığı
KORIDOR_PAYI_M = 20      # indirme: eksenden CEPHE_MAX_M + bu kadar içindeki bütün hücreler indirilir

# --- Parametreler (Hafta 6, 7) --------------------------------------------
CANNY = (40, 120)        # sabit eşik; kareye göre değişen eşik kullanılmaz
KENAR_ASINDIRMA_PX = 2   # leke dış çizgisi kenar sayılmasın diye
GLCM_PENCERE = 16        # ~7 m (Çalışma Raporu 1)
GLCM_ADIM = 8
GLCM_SEVIYE = 32         # gri düzey sayısı (256 -> 32 nicemleme)
GLCM_MASKE_MIN = 0.5     # pencerenin en az yarısı lekede olmalı
MIN_BINA_KARE = 5        # karede bundan az sayılan leke varsa kare "yetersiz_bina":
                         # o karenin lekeleri sokak değerine ve skora girmez (sayısal kural)

# Parametre adı -> düzensizlik yönü (+1: değer büyüdükçe düzensiz)
PARAMETRELER = {
    "sikisiklik": -1,          # en yakın komşuya mesafe (m); kısaldıkça düzensiz
    "kenar_yogunlugu": +1,     # leke içi kenar pikseli oranı
    "yonelim_sapmasi": +1,     # baskın açıdan sapma (derece)
    "doku_karisikligi": +1,    # GLCM kontrastı
    "sekil_duzeni": -1,        # dikdörtgensellik; düştükçe düzensiz
}
MIN_PARAMETRE_SKOR = 3     # bileşik skor için gereken en az geçerli parametre

# --- Atıf ------------------------------------------------------------------
ATIF = ("Görüntü: Esri World Imagery — Esri, Vantor, Earthstar Geographics "
        "ve GIS Kullanıcı Topluluğu")
