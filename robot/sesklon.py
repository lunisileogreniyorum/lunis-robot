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


def _soyle(metin, yol, anahtar_kelimeler=None):
    """Metni klon sesle okur; Q6: her TTS girdisi sanitizer+telaffuz sözlüğünden geçer."""
    import torchaudio
    from .sozler import _telaffuz, text_sanitizer, tts_metni_duzenle

    # Ses fonetiği değişir; ekran/altyazı kaynağı olan orijinal metin değişmez.
    orijinal = str(metin or "")
    metin = text_sanitizer(tts_metni_duzenle(
        _telaffuz(metin), anahtar_kelimeler=anahtar_kelimeler,
    ))
    from .kalite_kurallari import tts_metni_kontrolu
    tts_hatalar = tts_metni_kontrolu(orijinal, metin, anahtar_kelimeler=anahtar_kelimeler)
    if tts_hatalar:
        raise ValueError("Ses klonu TTS ön-kontrolü: " + " | ".join(tts_hatalar))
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
        # Cache v5: yeni planın anahtar kelime telaffuz sözlüğü de anahtardadır.
        if onceki.get("cache_version") != 5:
            onceki = {}
        sonuc = {}
        from .sozler import _telaffuz, text_sanitizer, tts_metni_duzenle
        for ad, bol in (("giris", giris_b), ("veda", veda_b)):
            orijinal_metin = " ".join(" ".join(bol["satirlar"]).split())
            # Önbellek anahtarı da sanitize edilmiş ses metnini kullanır; eski
            # ham metinle üretilmiş bir anons sessizce yeniden kullanılmaz.
            metin = text_sanitizer(tts_metni_duzenle(
                _telaffuz(orijinal_metin),
                anahtar_kelimeler=bolum.get("anahtar_kelime_telaffuz"),
            ))
            iz = hashlib.md5(metin.encode()).hexdigest()
            yol = klasor / f"anons_{ad}.wav"
            if onceki.get(ad) != iz or not yol.exists():
                yaz(f"Ses klonuyla {ad} anonsu üretiliyor...")
                # Metni bir kez orijinalden dönüştür; çift telaffuz/sanitizer
                # uygulanmasın ve ekran kaynağı orijinal metin kalsın.
                _soyle(orijinal_metin, yol, anahtar_kelimeler=bolum.get("anahtar_kelime_telaffuz"))
                onceki[ad] = iz
            from .altyazi import kelime_timestamp_gecerli
            satirlar = (onceki.get(f"{ad}_satirlar") or []
                        if onceki.get(f"{ad}_timestamp_kaynagi") in ("whisper_word", "whisper_word+aralik") else [])
            if satirlar and not all(kelime_timestamp_gecerli(s) for s in satirlar):
                satirlar = []                 # eski/tahminli sidecar kabul edilmez
            if not satirlar:
                # Klon anonsunda da oransal/tahmini altyazı yok. Whisper
                # word-level hizalama başarısız olursa hazirla() None döner ve
                # montaj normal şarkı yoluna (gerçek hizalamalı) döner.
                from .hizala import KAPSAM_ESIK, dinle_hizala, kapsam, sagir, ses_oku
                from .ortam import ayarlar
                sure = len(ses_oku(yol, 8000)) / 8000
                model = ayarlar().get("sarki", {}).get("dinleme_modeli", "small")
                _, bulunan, satirlar = dinle_hizala(dict(bolumler=[bol]), yol, sure, model, 0.0)
                sagir()
                kap = kapsam(satirlar)
                if kap < KAPSAM_ESIK or not all(kelime_timestamp_gecerli(s) for s in satirlar):
                    raise ValueError(f"Q6: {ad} klon anonsunda word-level timestamp kapsamı yetersiz "
                                     f"(%{kap * 100:.0f} < %{KAPSAM_ESIK * 100:.0f})")
                onceki[f"{ad}_satirlar"] = satirlar
                onceki[f"{ad}_timestamp_kaynagi"] = "whisper_word" if kap >= 1 else "whisper_word+aralik"
            if not all(kelime_timestamp_gecerli(s) for s in satirlar):
                raise ValueError(f"Q6: {ad} klon anonsu gerçek timestamp kanıtı taşımıyor")
            sonuc[ad] = yol
        onceki["cache_version"] = 5
        not_yol.write_text(json.dumps(onceki, ensure_ascii=False), encoding="utf-8")
        return sonuc["giris"], sonuc["veda"], giris_b, veda_b
    except Exception as e:  # klon kurulu değilse/indirmediyse eski yol çalışsın, video yine çıksın
        yaz(f"Ses klonu anonsu üretilemedi ({type(e).__name__}: {e}); giriş/vedayı şarkı sesi söyleyecek.")
        return None


def anons_satirlari(klasor, tur):
    """Klon anonsunun gerçek word-level hizalamasını sidecar JSON'dan verir."""
    try:
        veri = json.loads((Path(klasor) / "anons.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if veri.get(f"{tur}_timestamp_kaynagi") not in ("whisper_word", "whisper_word+aralik"):
        return []
    from .altyazi import kelime_timestamp_gecerli
    satirlar = veri.get(f"{tur}_satirlar") or []
    if not satirlar or not all(kelime_timestamp_gecerli(s) for s in satirlar):
        return []
    return satirlar
