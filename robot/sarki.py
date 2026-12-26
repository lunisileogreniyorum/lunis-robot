"""Sözlerden şarkı üretir (ACE-Step 1.5), dinleyip en anlaşılır denemeyi seçer."""
import json
import os
import random
import subprocess
import time
from pathlib import Path

from .hizala import ad_sirasi, dinle_hizala, sagir, ses_oku, vuruslar
from .ortam import FFMPEG, KOK, yaz
from .sozler import ace_sozu

ACE = Path(os.environ.get("ACE_KLASOR", KOK / "motor" / "acestep.cpp" / "build"))
MODEL = Path(os.environ.get("ACE_MODEL", KOK / "motor" / "models"))


class SarkiHatasi(RuntimeError):
    """Sözler anlaşılır çıkmadı; bölümün sözleri yeniden yazılmalı."""


def istek(q, tohum, ayar, anons_ayri=False):
    caption = q["tarz"] + ", sweet gentle young female singing voice, soft innocent tone"
    if not anons_ayri and any(x.get("tur") in ("giris", "veda") for x in q["bolumler"]):
        caption += (", with a smooth fluent sung greeting intro and farewell outro in the same sweet gentle young female singing voice, "
                    "gentle legato melody with small natural pitch movement, calm flowing pace, warm smiling friendly tone, "
                    "soft pauses between sentences and clear gentle emphasis on the final words of each sentence with a soft falling melody at sentence ends")
    return {
        "lm_model": ayar["lm"], "synth_model": ayar["dit"], "caption": caption, "lyrics": ace_sozu(q, anons_ayri),
        "duration": q["sure"], "bpm": q["bpm"], "keyscale": q["ton"], "timesignature": "4", "vocal_language": "tr",
        "seed": tohum, "inference_steps": 8, "guidance_scale": 1.0, "shift": 3.0, "output_format": "wav16",
    }


def _calistir(komut, klasor):
    ortam = {"ACE_THREADS": str(os.cpu_count() or 2), **os.environ}
    r = subprocess.run([str(x) for x in komut], cwd=klasor, env=ortam, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError(f"{Path(komut[0]).name} hata verdi ({r.returncode}):\n" + "\n".join(r.stdout.splitlines()[-12:]))


def uret_ses(q, klasor, ad, tohum, ayar, anons_ayri=False):
    """Bir deneme: LM -> DiT -> VAE. Çıktı wav yolu."""
    klasor.mkdir(parents=True, exist_ok=True)
    for f in klasor.glob(f"{ad}*"):
        f.unlink()
    (klasor / f"{ad}.json").write_text(json.dumps(istek(q, tohum, ayar, anons_ayri), ensure_ascii=False), encoding="utf-8")
    _calistir([ACE / "ace-lm", "--models", MODEL, "--request", f"{ad}.json", "--max-seq", "2048"], klasor)
    _calistir([ACE / "ace-synth", "--models", MODEL, "--request", f"{ad}0.json",
               "--vae-chunk", ayar["vae_parca"], "--vae-overlap", ayar["vae_ortusme"]], klasor)
    return next(klasor.glob(f"{ad}0*.wav"))


def _bitir(q, en, son, anons_ayri=False):
    """Boş kuyruğu keser, ses düzeyini eşitler, vuruşları bulur."""
    son_soz = en["satirlar"][-1]["son"]
    kuyruk = 1.0 if q["bolumler"][-1].get("tur") == "veda" else (2.0 if anons_ayri else 4.0)   # veda/klon anonsundan sonra müzik uzamasın
    kes = min(en["sure"], son_soz + kuyruk)
    sonme = min(1.6, max(0.25, kes - son_soz))      # son kelimeyi kısma
    subprocess.run([FFMPEG, "-v", "error", "-y", "-i", en["ham"], "-t", f"{kes:.3f}",
                    "-af", f"loudnorm=I=-15:TP=-1.5:LRA=11,afade=t=in:d=0.05,afade=t=out:st={kes - sonme:.3f}:d={sonme:.3f}",
                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(son)], check=True)
    en.update(wav=str(son), sure=kes, vurus=vuruslar(son, q["bpm"]))


def yap(q, klasor, no, ayar, anons_ayri=False):
    """Şarkıyı üretir; {wav, satirlar, vurus, puan, sure} döner. Yarım kalırsa kaldığı yerden sürer.

    anons_ayri: giriş/veda anonslarını klon ses ayrıca söyleyecek; şarkı yalnızca gövdeyi içerir.
    """
    if anons_ayri:
        q = dict(q, bolumler=[b for b in q["bolumler"] if b["tur"] not in ("giris", "veda")])
    klasor = Path(klasor)
    bilgi = klasor / f"sarki{no}.json"
    if bilgi.exists():
        b = json.loads(bilgi.read_text(encoding="utf-8"))
        if b["sozler"] == ace_sozu(q, anons_ayri):
            return b
    en, ad_icin = None, 0
    for d in range(ayar["deneme"]):
        t = time.time()
        wav = uret_ses(q, klasor / "ham", f"s{no}d{d}", random.randrange(1, 2**31), ayar, anons_ayri)
        sure = len(ses_oku(wav, 8000)) / 8000
        puan, bulunan, satirlar = dinle_hizala(q, wav, sure, ayar["dinleme_modeli"], ayar["iyi_puan"])
        iyi = puan >= ayar["iyi_puan"]
        ad = ad_sirasi(wav, satirlar, ayar["dinleme_modeli"]) if iyi else 0
        sagir()
        yaz(f"  {q['ad']} | deneme {d + 1}: söz doğruluğu %{puan * 100:.0f}, kelime %{bulunan * 100:.0f}"
            f"{f', Luniş adının netliği {ad}. sıra' if ad else ''}, {time.time() - t:.0f} sn")
        deger = (iyi, -max(ad, ayar["iyi_ad"]) if iyi else 0, puan)        # önce sözler, sonra adın netliği
        if en is None or deger > en["deger"]:
            en = dict(deger=deger, ham=str(wav), puan=round(puan, 3), bulunan=round(bulunan, 3), satirlar=satirlar, sure=sure, sozler=ace_sozu(q, anons_ayri))
        if en["deger"][0]:
            if -en["deger"][1] <= ayar["iyi_ad"] or ad_icin >= ayar["ad_deneme"]:
                break
            ad_icin += 1                                                  # sözler iyi, yalnızca ad için bir daha
    if en["puan"] < ayar["en_az_puan"]:
        raise SarkiHatasi(f"'{q['ad']}' şarkısı anlaşılır çıkmadı (en iyi %{en['puan'] * 100:.0f}). Bölüm yayınlanmadı.")
    _bitir(q, en, klasor / f"sarki{no}.wav", anons_ayri)
    bilgi.write_text(json.dumps(en, ensure_ascii=False), encoding="utf-8")
    return en
