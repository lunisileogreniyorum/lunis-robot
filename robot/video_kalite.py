"""Render kalite ayarları: süper örnekleme (SSAA), kare hızı ve kodlayıcı.

Çizim kodu 1920x1080 koordinatında kalır; bu modül yalnız *ölçü* ve *ffmpeg*
bilgisini taşır. Sahne ``SSAA`` katı büyük yüzeye çizilip LANCZOS ile 1080p'ye
indirilir (çizgi film kenarları keskinleşir) ve klip ``HIZ`` katı kare hızında
yazılır (dans/zıplama hareketi akıcılaşır).

Neden böyle: kodu hızlandırmadan görüntü kalitesini artırmanın en ucuz yolu
fazla örnekleyip küçültmektir. Ölçüm (bu depodaki sahne, 2 karakter):

    ölçek 1.0 → 28 ms/kare      ölçek 1.5 → 56 ms/kare      ölçek 2.0 → 89 ms/kare

50 fps + 2× örnekleme ile 168 saniyelik bir bölümün kare üretimi ~12 dakika
sürüyor; üretim bütçesine (GitHub'da 340 dk) rahat sığıyor.

Geri almak için: ``SSAA = 1`` ve ``HIZ = 1`` yeter.
"""
from .ortam import FFMPEG
from .sahneler import G, Y

TABAN_FPS = 25       # zamanlama/ses matematiği bu değere bağlı (montaj.py)

SSAA = 2             # süper örnekleme çarpanı: 2 => 3840x2160 çizim, 1080p çıkış
HIZ = 2              # kare hızı çarpanı: 2 => 50 fps
CRF = 17             # 19 (eski) → 17: daha temiz kaynak
PRESET = "slow"      # veryfast (eski) → slow: aynı boyutta daha iyi sıkıştırma
TUNE = "animation"
DEBAND = True        # gradyanlarda kuşaklanmayı (banding) giderir
DEBAND_ESIK = "0.02"


def yuzey_boyu():
    """Çizim yüzeyinin piksel boyutu (süper örneklemeli)."""
    return int(G * SSAA), int(Y * SSAA)


def cikis_fps():
    return TABAN_FPS * HIZ


def kare_sayisi(sure):
    """Klip için üretilecek kare sayısı (çıkış fps'ine göre)."""
    return int(round(sure * cikis_fps()))


def zaman(f):
    """Kare numarası → saniye."""
    return f / cikis_fps()


def filtre():
    """ffmpeg -vf zinciri: 1080p'ye indir + renk uzayı + deband."""
    s = f"scale={G}:{Y}:flags=lanczos:out_color_matrix=bt709:out_range=tv"
    if DEBAND:
        s += (f",deband=1thr={DEBAND_ESIK}:2thr={DEBAND_ESIK}:3thr={DEBAND_ESIK}")
    return s


def komut(yol, piksel="rgba"):
    """Kareleri videoya yazan ffmpeg komutu (test edilebilir saf işlev)."""
    gw, gh = yuzey_boyu()
    return [
        FFMPEG, "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", piksel,
        "-s", f"{gw}x{gh}", "-r", str(cikis_fps()), "-i", "-", "-an",
        "-c:v", "libx264", "-preset", PRESET, "-tune", TUNE, "-crf", str(CRF),
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-vf", filtre(),
        "-g", str(cikis_fps() * 2),
        str(yol),
    ]
