"""Sözlerden şarkı üretir (ACE-Step 1.5), dinleyip en anlaşılır denemeyi seçer."""
import copy
import json
import os
import random
import subprocess
import time
import wave
from pathlib import Path

import numpy as np

from .hizala import KAPSAM_ESIK, ad_sirasi, dinle_hizala, kapsam as _kapsam, sagir, ses_oku, vuruslar
from .ortam import FFMPEG, KOK, yaz
from .sozler import ace_sozu, tts_metni_duzenle
from .kalite_kurallari import QUESTION_PAUSE
from .etkilesim import (SORU, etkileşimli_mi as _etkilesimli,
                        satirlari_isaretle as _satirlari_isaretle,
                        soru_suresi as _soru_suresi, tur as _etkilesim_tur)

ACE = Path(os.environ.get("ACE_KLASOR", KOK / "motor" / "acestep.cpp" / "build"))
MODEL = Path(os.environ.get("ACE_MODEL", KOK / "motor" / "models"))

# Altyazı ve hizalama her zaman q["bolumler"][...]["satirlar"] orijinal metnini kullanır.
TTS_RATE = 0.90
TTS_MIN_RATE, TTS_MAX_RATE = 0.88, 0.92


def _tts_rate(ayar=None):
    try:
        rate = float((ayar or {}).get("speed", TTS_RATE))
    except (TypeError, ValueError):
        rate = TTS_RATE
    return min(TTS_MAX_RATE, max(TTS_MIN_RATE, rate))


# Q6: zaman damgası kapsamı yetersizse şarkı en fazla bu kadar yeniden üretilir.
# Söz doğruluğu (puan) için ayrı deneme hakkı ``ayar["deneme"]`` ile yönetilir.
Q6_DENEME = 2


class SarkiHatasi(RuntimeError):
    """Sözler anlaşılır çıkmadı; bölümün sözleri yeniden yazılmalı."""


def istek(q, tohum, ayar, anons_ayri=False):
    etkilesimli = any(_etkilesim_tur(x, li) == SORU
                      for x in q.get("bolumler") or []
                      for li in range(len(x.get("satirlar") or [])))
    pause_notu = ("interactive task: exactly 3 seconds of gentle tick-tock pause after each marked question, "
                  "a bright ding on the correct answer, continuous music") if etkilesimli else \
                 "exactly 2.5 seconds of instrumental pause after every question, continuous music"
    caption = q["tarz"] + ", sweet gentle young female singing voice, soft innocent tone, " + pause_notu
    if not anons_ayri and any(x.get("tur") in ("giris", "veda") for x in q["bolumler"]):
        caption += (", with a smooth fluent sung greeting intro and farewell outro in the same sweet gentle young female singing voice, "
                    "gentle legato melody with small natural pitch movement, calm flowing pace, warm smiling friendly tone, "
                    "soft pauses between sentences and clear gentle emphasis on the final words of each sentence with a soft falling melody at sentence ends")
    lyrics = tts_metni_duzenle(ace_sozu(q, anons_ayri),
                               anahtar_kelimeler=q.get("anahtar_kelime_telaffuz"))
    from .kalite_kurallari import tts_girdi_kontrolu
    tts_hatalar = tts_girdi_kontrolu(q, lyrics, anons_ayri)
    if tts_hatalar:
        raise ValueError("ACE/TTS ön-kontrolü: " + " | ".join(tts_hatalar[:4]))
    return {
        "lm_model": ayar["lm"], "synth_model": ayar["dit"], "caption": caption, "lyrics": lyrics,
        "duration": q["sure"], "bpm": q["bpm"], "keyscale": q["ton"], "timesignature": "4", "vocal_language": "tr",
        "speed": _tts_rate(ayar),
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
    ham = next(klasor.glob(f"{ad}0*.wav"))
    rate = _tts_rate(ayar)
    if abs(rate - 1.0) < 0.001:
        return ham
    # atempo<1 konuşmayı yavaşlatır. Dinleme/hizalama bu dosya üzerinde yapıldığı
    # için kelime timestamp'leri yavaşlatılmış sesle aynı eksende kalır.
    yavas = klasor / f"{ad}0_yavas.wav"
    _calistir([FFMPEG, "-v", "error", "-y", "-i", ham, "-af", f"atempo={rate:.3f}",
               "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", yavas], klasor)
    return yavas


def _wav_oku(yol):
    """PCM WAV'ı float stereo/mono diziye ve formatına çevirir."""
    with wave.open(str(yol), "rb") as w:
        kanal, genislik, hz = w.getnchannels(), w.getsampwidth(), w.getframerate()
        ham = w.readframes(w.getnframes())
    if genislik != 2:
        raise ValueError(f"yalnız PCM16 WAV destekleniyor: {yol} ({genislik * 8}-bit)")
    x = np.frombuffer(ham, dtype="<i2").astype(np.float32) / 32768.0
    if kanal > 1:
        x = x.reshape(-1, kanal)
    return x, hz, kanal


def _wav_yaz(yol, x, hz, kanal):
    """PCM16 WAV yazar; ses taşmasını önler."""
    x = np.clip(x, -1.0, 1.0)
    if kanal > 1 and x.ndim == 1:
        x = np.repeat(x[:, None], kanal, axis=1)
    ham = (x * 32767.0).round().astype("<i2").tobytes()
    with wave.open(str(yol), "wb") as w:
        w.setnchannels(kanal)
        w.setsampwidth(2)
        w.setframerate(hz)
        w.writeframes(ham)


def _pause_bed(x, hz, kanal, ilk_soz=0.0, sure=QUESTION_PAUSE):
    """Soru beklemesi için ses içermeyen müzik dolgusu üretir.

    İlk sözden önceki enstrümantal giriş kullanılır. Giriş yoksa düşük seviyeli
    yumuşak akor bandı üretilir; böylece beklemede BGM kesintisi/voice sızması
    oluşmaz.
    """
    n = max(1, int(round(sure * hz)))
    kaynak = None
    if ilk_soz > 0.25:
        kaynak = x[:min(len(x), max(1, int((ilk_soz - 0.08) * hz)))]
    if kaynak is not None and len(kaynak) >= int(0.25 * hz):
        if kanal > 1 and kaynak.ndim == 1:
            kaynak = np.repeat(kaynak[:, None], kanal, axis=1)
        tek = kaynak[:, 0] if kaynak.ndim > 1 else kaynak
        # Kısa girişi çapraz geçişle döngü yap; ses değil enstrümantal band.
        tekrar = int(np.ceil(n / max(1, len(tek))))
        bed = np.tile(tek, tekrar)[:n]
        if kanal > 1:
            bed = np.repeat(bed[:, None], kanal, axis=1)
    else:
        t = np.arange(n, dtype=np.float32) / max(1, hz)
        bed1 = (np.sin(2 * np.pi * 220 * t) + 0.65 * np.sin(2 * np.pi * 277.18 * t)
                + 0.45 * np.sin(2 * np.pi * 329.63 * t)) * 0.018
        if kanal > 1:
            bed = np.repeat(bed1[:, None], kanal, axis=1)
        else:
            bed = bed1
    # Dolgunun kenarları click yapmasın.
    kenar = min(n // 2, max(1, int(0.08 * hz)))
    if kenar > 1:
        bed[:kenar] *= np.linspace(0, 1, kenar)[:, None] if bed.ndim > 1 else np.linspace(0, 1, kenar)
        bed[-kenar:] *= np.linspace(1, 0, kenar)[:, None] if bed.ndim > 1 else np.linspace(1, 0, kenar)
    return bed.astype(np.float32)


def _zaman_kaydir(satir, fark):
    for alan in ("bas", "son"):
        if satir.get(alan) is not None:
            satir[alan] = round(float(satir[alan]) + fark, 4)
    for k in satir.get("k") or []:
        if len(k) >= 3 and k[1] is not None and k[2] is not None:
            k[1] = round(float(k[1]) + fark, 4)
            k[2] = round(float(k[2]) + fark, 4)
    pencere = satir.get("question_wait")
    if isinstance(pencere, dict):
        for alan in ("bas", "son"):
            if pencere.get(alan) is not None:
                pencere[alan] = round(float(pencere[alan]) + fark, 4)


def soru_pause_uygula(yol, satirlar, sure=None):
    """Soru sonrası gerçek WAV'da müzikli bekleme kurar.

    Eski işaretsiz sorularda pencere tam 2.5 sn; ``interactive_wait``/``soru``
    metadata'sı taşıyan yeni görevlerde tam 3.0 sn olur. Sonraki satırın ve
    kelime timestamp'leri sesle aynı miktarda kaydırılır; uydurma zaman üretilmez.
    Döner: ``(yeni_satirlar, yeni_sure, net_eklenen_sure)``.
    """
    satirlar = copy.deepcopy(list(satirlar or []))
    if not any("?" in str(s.get("metin") or s.get("spoken_text") or "") for s in satirlar):
        return satirlar, float(sure or 0.0), 0.0
    x, hz, kanal = _wav_oku(yol)
    ilk_soz = min((float(s.get("bas") or 0) for s in satirlar if s.get("bas") is not None), default=0.0)
    net_degisim = 0.0
    degisti = False

    def bed(sure):
        return _pause_bed(x, hz, kanal, ilk_soz=ilk_soz, sure=sure)

    for i, s in enumerate(satirlar):
        metin = str(s.get("metin") or s.get("spoken_text") or "")
        if "?" not in metin:
            s.pop("question_wait", None)
            if not _etkilesimli(s):
                s.pop("question_wait_seconds", None)
            continue
        pause = _soru_suresi(s)
        etkileşimli = _etkilesimli(s)
        son = float(s.get("son") or 0.0)
        kelime_sonu = max((float(k[2]) for k in s.get("k") or [] if len(k) >= 3 and k[2] is not None), default=son)
        son = max(son, kelime_sonu)
        s["son"] = round(son, 4)
        sonraki = satirlar[i + 1] if i + 1 < len(satirlar) else None
        sinir = (float(sonraki["bas"]) if sonraki and sonraki.get("bas") is not None
                 else len(x) / hz)
        bosluk = sinir - son

        def pencere_yaz():
            s["question_wait_seconds"] = pause
            s["question_marker_zone"] = "top_center"
            s["question_wait"] = {"bas": round(son, 4), "son": round(son + pause, 4)}
            if etkileşimli:
                s.update(interactive_wait=True, question_mode="interactive", interactive_visual="shake_glow")

        if sonraki is not None and bosluk < -0.03:
            # Üst üste binen konuşmayı uydurmayız; Q3 kapısı bunu reddeder.
            pencere_yaz()
            continue

        # Son soruda outro müziği korunabilir; ilk pencere müzik bandıyla
        # doldurulur. Sonraki satır varsa aralık kesinlikle tam pause olur.
        if sonraki is None and bosluk >= pause - 0.001:
            basla = max(0, min(len(x), int(round(son * hz))))
            bitis = max(basla, min(len(x), int(round((son + pause) * hz))))
            if bitis > basla:
                yeni_bed = bed(pause)
                x = np.concatenate([x[:basla], yeni_bed, x[bitis:]], axis=0)
                degisti = True
        else:
            basla = max(0, min(len(x), int(round(son * hz))))
            bitis = max(basla, min(len(x), int(round(sinir * hz))))
            eski_aralik = (bitis - basla) / hz
            yeni_bed = bed(pause)
            x = np.concatenate([x[:basla], yeni_bed, x[bitis:]], axis=0)
            fark = pause - eski_aralik
            if abs(fark) > 0.0005:
                for sonraki_satir in satirlar[i + 1:]:
                    _zaman_kaydir(sonraki_satir, fark)
                net_degisim += fark
            degisti = True
        pencere_yaz()
    if degisti:
        _wav_yaz(yol, x, hz, kanal)
    return satirlar, round(len(x) / hz, 4), round(net_degisim, 4)


def _pause_kayit(b):
    """Q3 pause uygulamasını eski ve yeni önbellekler için idempotent yapar."""
    satirlar = b.get("satirlar") or []
    etkileşimli = any(_etkilesimli(s) for s in satirlar)
    versiyon = 3 if etkileşimli else 2       # v2: legacy 2.5 sn, v3: 3 sn görev
    if b.get("question_pause_applied") and b.get("question_pause_version") == versiyon:
        from .altyazi import kelime_timestamp_gecerli
        if not all(kelime_timestamp_gecerli(s) for s in satirlar):
            raise SarkiHatasi("Q6: önbellekteki soru kaydı gerçek word-level timestamp taşımıyor")
        return b
    if not any("?" in str(s.get("metin") or "") for s in satirlar):
        b["question_pause_applied"] = True
        b["question_pause_version"] = versiyon
        return b
    if not b.get("wav"):
        raise SarkiHatasi("Q3: soru içeren şarkının WAV dosyası yok; render durduruldu")
    satirlar, sure, eklenen = soru_pause_uygula(b["wav"], satirlar, b.get("sure"))
    # WAV yalnızca eksik süre varsa soru_pause_uygula içinde değiştirilir;
    # metadata her zaman gerçek zamanlamayla güncellenir.
    b["satirlar"] = satirlar
    b["sure"] = round(float(sure), 4)
    b["question_pause_applied"] = True
    b["question_pause_version"] = versiyon
    b["question_pause_added"] = float(eklenen)
    return b


def _zaman_kapisi(satirlar):
    """Q6: gerçek/ara kelime kanıtı taşımayan satırları ``(sıra, metin)`` olarak döner.

    ``altyazi_kontrolu`` bu satırları render kapısında reddeder; kapı burada,
    şarkı üretilir üretilmez çalıştırılır ki bölümün tamamı yeniden çizilmeden
    TTS denenebilsin. Tek bir satır bile gerçek word-level zaman taşımıyorsa
    satırın altyazısı yazılamaz (uydurma zaman yasak).
    """
    from .altyazi import kelime_timestamp_gecerli

    return [(i, str(s.get("metin") or s.get("spoken_text") or "")) for i, s in enumerate(satirlar or [])
            if not kelime_timestamp_gecerli(s)]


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


def _anons_bolum_plan(q, anons_ayri):
    """Klon anonsunda hizalama için gövde bölümlerini ve orijinal indeksleri ayır."""
    if not anons_ayri:
        return q, None
    orijinal = list(q.get("bolumler") or [])
    indeksler = [i for i, b in enumerate(orijinal) if b.get("tur") not in ("giris", "veda")]
    return dict(q, bolumler=[orijinal[i] for i in indeksler]), indeksler


def _anons_satirlari_original(b, indeksler):
    """Filtreli hizalama satırlarını orijinal bölüm indekslerine taşı."""
    if not indeksler:
        return b
    out = copy.deepcopy(b)
    for s in out.get("satirlar") or []:
        try:
            bi = int(s.get("bolum", 0) or 0)
        except (TypeError, ValueError):
            continue
        if 0 <= bi < len(indeksler):
            s["bolum"] = indeksler[bi]
    return out


def yap(q, klasor, no, ayar, anons_ayri=False):
    """Şarkıyı üretir; {wav, satirlar, vurus, puan, sure} döner. Yarım kalırsa kaldığı yerden sürer.

    anons_ayri: giriş/veda anonslarını klon ses ayrıca söyleyecek; şarkı yalnızca gövdeyi içerir.
    Hizalama filtreli bölümler üzerinde yapılır; dönen satırlar orijinal plana geri eşlenir.
    """
    q, anons_bolum_map = _anons_bolum_plan(q, anons_ayri)
    klasor = Path(klasor)
    bilgi = klasor / f"sarki{no}.json"
    rate = _tts_rate(ayar)
    tts_sozler = tts_metni_duzenle(
        ace_sozu(q, anons_ayri), anahtar_kelimeler=q.get("anahtar_kelime_telaffuz"))
    if bilgi.exists():
        b = json.loads(bilgi.read_text(encoding="utf-8"))
        from .altyazi import kelime_timestamp_gecerli
        satirlar = b.get("satirlar") or []
        # Üst düzey ``whisper_word`` etiketi eski önbellekte tek başına yeterli
        # değildir; her kelimenin dördüncü alanını da kontrol ederiz.
        if (b.get("sozler") == tts_sozler and b.get("tts_rate") == rate
                and b.get("timestamp_kaynagi") in ("whisper_word", "whisper_word+aralik")
                and satirlar and all(kelime_timestamp_gecerli(s) for s in satirlar)):
            b["satirlar"] = _satirlari_isaretle(q, b.get("satirlar") or [])
            b = _pause_kayit(b)
            bilgi.write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
            return _anons_satirlari_original(b, anons_bolum_map)
    en, ad_icin, kapsam_kotu = None, 0, 0
    for d in range(ayar["deneme"]):
        t = time.time()
        wav = uret_ses(q, klasor / "ham", f"s{no}d{d}", random.randrange(1, 2**31), ayar, anons_ayri)
        sure = len(ses_oku(wav, 8000)) / 8000
        puan, bulunan, satirlar = dinle_hizala(q, wav, sure, ayar["dinleme_modeli"], ayar["iyi_puan"])
        satirlar = _satirlari_isaretle(q, satirlar)
        kap = _kapsam(satirlar)                       # gerçek + ara zamanlı kelimelerin oranı
        aralikli = sum(1 for s in satirlar for k in (s.get("k") or [])
                       if len(k) >= 4 and k[3] == "ara")
        kayip = sum(1 for s in satirlar for k in (s.get("k") or [])
                    if not (len(k) >= 4 and (k[3] is True or k[3] == "ara")))
        eksik = _zaman_kapisi(satirlar)               # satır bazında gerçek kelime kanıtı
        iyi = puan >= ayar["iyi_puan"] and kap >= KAPSAM_ESIK and not eksik
        ad = ad_sirasi(wav, satirlar, ayar["dinleme_modeli"]) if iyi else 0
        sagir()
        yaz(f"  {q['ad']} | deneme {d + 1}: söz doğruluğu %{puan * 100:.0f}, kelime %{bulunan * 100:.0f}"
            f", zaman kapsamı %{kap * 100:.0f}"
            f"{f' ({aralikli} ara, {kayip} eşleşmedi)' if aralikli or kayip else ''}"
            f"{f', Luniş adının netliği {ad}. sıra' if ad else ''}, {time.time() - t:.0f} sn")
        if eksik:
            i0, m0 = eksik[0]
            yaz(f"  Q6: {q['ad']} deneme {d + 1} | {len(eksik)} satırda gerçek kelime kanıtı yok "
                f"(satır {i0 + 1}: '{m0[:48]}'); bu deneme kabul edilmedi, TTS yeniden denenecek")
        if aralikli:
            yaz(f"  Q6 uyarı: {q['ad']} deneme {d + 1} | {aralikli} kelime gerçek gözlem yerine "
                f"komşu zamanları arasında ara değerle dolduruldu (kapsam %{kap * 100:.0f}); TTS yeniden üretilmedi")
        kaynak = ("whisper_word" if not aralikli and not kayip
                  else "whisper_word+aralik" if kap >= KAPSAM_ESIK else "tahmin")
        deger = (iyi, -max(ad, ayar["iyi_ad"]) if iyi else 0, puan)        # önce sözler, sonra adın netliği
        if en is None or deger > en["deger"]:
            en = dict(deger=deger, ham=str(wav), puan=round(puan, 3), bulunan=round(bulunan, 3), satirlar=satirlar, sure=sure,
                      kapsam=round(kap, 3), aralikli=aralikli, kayip=kayip, eksik=len(eksik),
                      eksik_ornek=(eksik[0] if eksik else None),
                      timestamp_kaynagi=kaynak, sozler=tts_sozler, tts_rate=rate)
        if kap < KAPSAM_ESIK:
            # Kelimelerin %70'inden azı zamanlanabildi: gerçekten bozuk üretim.
            kapsam_kotu += 1
            if kapsam_kotu >= Q6_DENEME:
                yaz(f"  Q6: {q['ad']} için {kapsam_kotu} denemede de zaman kapsamı yetersiz kaldı; "
                    f"yeniden üretim durduruluyor")
                break
        if en["deger"][0]:
            if -en["deger"][1] <= ayar["iyi_ad"] or ad_icin >= ayar["ad_deneme"]:
                break
            ad_icin += 1                                                  # sözler iyi, yalnızca ad için bir daha
    if en is None or en.get("kapsam", 0) < KAPSAM_ESIK:
        oran = 100 * float(en.get("kapsam", 0) or 0) if en else 0.0
        raise SarkiHatasi(f"Q6: kelimelerin yalnızca %{oran:.0f}'i için gerçek/ara word-level timestamp alınabildi "
                          f"(en az %{KAPSAM_ESIK * 100:.0f} gerekli); TTS yeniden üretilecek")
    if en.get("eksik"):
        ornek = en.get("eksik_ornek") or (0, "")
        raise SarkiHatasi(f"Q6: '{q['ad']}' şarkısında {en['eksik']} satır gerçek word-level zaman taşımıyor "
                          f"(satır {ornek[0] + 1}: '{ornek[1][:48]}'); TTS yeniden üretilecek")
    if en["puan"] < ayar["en_az_puan"]:
        raise SarkiHatasi(f"'{q['ad']}' şarkısı anlaşılır çıkmadı (en iyi %{en['puan'] * 100:.0f}). Bölüm yayınlanmadı.")
    _bitir(q, en, klasor / f"sarki{no}.wav", anons_ayri)
    en["satirlar"] = _satirlari_isaretle(q, en.get("satirlar") or [])
    en = _pause_kayit(en)
    bilgi.write_text(json.dumps(en, ensure_ascii=False), encoding="utf-8")
    return _anons_satirlari_original(en, anons_bolum_map)
