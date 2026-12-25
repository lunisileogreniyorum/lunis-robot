"""Giriş/veda anonslarını kullanıcının kendi sesiyle üretir (Chatterbox ses klonu).

Referans kayıt: ses/lunis/ornek.wav (2 dakikalık konuşmanın temiz 30 saniyelik parçası).
Ayar: ayarlar.json -> "anons_sesi": "klon". Klon kurulu değilse ya da üretim başarısız
olursa None döner; montaj eski yolu (giriş/vedayı şarkı sesinin söylemesi) kullanır,
böylece video asla anonsuz kalmaz.
"""
import hashlib
import json
import subprocess
from pathlib import Path

from .ortam import FFMPEG, KOK, ayarlar, yaz

SES = KOK / "ses" / "lunis"
ORNEK = SES / "ornek.wav"
_MODEL = None


def _aktif():
    try:
        if ayarlar().get("anons_sesi") != "klon":
            return False
    except Exception:
        return False
    return ORNEK.exists() and ORNEK.stat().st_size > 100_000


def _model():
    global _MODEL
    if _MODEL is None:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        yaz("Ses klonu modeli yükleniyor (ilk seferde indirilir)...")
        _MODEL = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    return _MODEL


def _soyle(metin, yol):
    """Metni klon sesle okur; yol ^= 48kHz stereo wav, şarkıyla aynı ses düzeyine eşitlenir."""
    import torchaudio

    wav = _model().generate(metin, language_id="tr", audio_prompt_path=str(ORNEK), exaggeration=0.4)
    ham = yol.with_suffix(".ham.wav")
    torchaudio.save(str(ham), wav.cpu(), 24000)
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(ham),
                    "-af", "loudnorm=I=-15:TP=-1.5:LRA=11,afade=t=in:d=0.08",
                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(yol)], check=True)
    ham.unlink(missing_ok=True)
    return yol


def _kesim_bolumu(bolum, tur, ilk_son):
    """İlk şarkıdaki giriş bölümünü ya da son şarkıdaki veda bölümünü bulur."""
    sarkilar = bolum.get("sarkilar") or []
    if not sarkilar:
        return None
    q = sarkilar[0] if ilk_son else sarkilar[-1]
    return next((b for b in q.get("bolumler") or [] if b.get("tur") == tur), None)


def hazirla(bolum, klasor):
    """Giriş ve veda anonslarını klon sesle üretir.

    Başarılıysa (giris_yol, veda_yol, giris_bolumu, veda_bolumu) döner; olmazsa None.
    Anons metinleri bölümdeki giris/veda satırlarından gelir; kayıt klasöründe önbelleklenir.
    """
    if not _aktif():
        return None
    giris_b = _kesim_bolumu(bolum, "giris", True)
    veda_b = _kesim_bolumu(bolum, "veda", False)
    if not giris_b or not veda_b:
        return None
    klasor = Path(klasor)
    try:
        not_yol = klasor / "anons.json"
        onceki = json.loads(not_yol.read_text(encoding="utf-8")) if not_yol.exists() else {}
        sonuc = {}
        for ad, bol in (("giris", giris_b), ("veda", veda_b)):
            metin = " ".join(" ".join(bol["satirlar"]).split())
            iz = hashlib.md5(metin.encode()).hexdigest()
            yol = klasor / f"anons_{ad}.wav"
            if onceki.get(ad) != iz or not yol.exists():
                yaz(f"Ses klonuyla {ad} anonsu üretiliyor...")
                _soyle(metin, yol)
                onceki[ad] = iz
            sonuc[ad] = yol
        not_yol.write_text(json.dumps(onceki), encoding="utf-8")
        return sonuc["giris"], sonuc["veda"], giris_b, veda_b
    except Exception as e:  # klon kurulu değilse/indirmediyse eski yol çalışsın, video yine çıksın
        yaz(f"Ses klonu anonsu üretilemedi ({type(e).__name__}: {e}); giriş/vedayı şarkı sesi söyleyecek.")
        return None
