"""Üretilen videonun otomatik denetimi ("kalite kapısı").

Video üretildikten sonra teknik ve içerik kapıları burada sınanır:
süre, çözünürlük, bölüm denetlemesi (söz/plan kapıları dahil), şarkı puanları,
donuk/sessiz kare ve uzun sessizlik. Hepsi geçerse qa_ok=true yazılır ve
zamanlanmış koşu beklemeden yükleyebilir; biri bile kalırsa qa_ok=false:
yükleme onay işine gider, kullanıcı dinleyip karar verir. Denetim kendi
içinde hata verirse de false yazar; şüphe durumunda yükleme sana kalır.
"""
import json
import os
import re
import subprocess
import traceback
from pathlib import Path

from .ortam import CALISMA, FFMPEG, KOK, ayarlar, yaz
from .sozler import denetle as sozler_denetle, oku

SURE_MIN, SURE_MAX = 118, 185          # son video süresi aralığı (sn); hedef 120-180
SESSIZ_SURE = 4.0                      # bundan uzun sessizlik şüphelidir


def _ffmpeg_yazisi(args):
    r = subprocess.run([str(FFMPEG), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    return r.stdout + r.stderr


def _sure_cozunurluk(video):
    yazi = _ffmpeg_yazisi(["-i", str(video)])
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", yazi)
    sure = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else None
    m = re.search(r"(\d{3,5})x(\d{3,5})", yazi)
    coz = (int(m.group(1)), int(m.group(2))) if m else None
    return sure, coz, ("Audio:" in yazi)


def _kare(video, t, w, h):
    """t anındaki karenin gri ton istatistiği (ortalama, standart sapma) ya da None."""
    import numpy as np

    r = subprocess.run([str(FFMPEG), "-v", "error", "-ss", f"{t:.1f}", "-i", str(video),
                        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    a = np.frombuffer(r.stdout, dtype=np.uint8)
    if a.size < w * h * 0.9:
        return None
    return float(a.mean()), float(a.std())


def _sessizlikler(video):
    yazi = _ffmpeg_yazisi(["-i", str(video), "-af", f"silencedetect=noise=-45dB:d=3", "-f", "null", "-"])
    return [float(x) for x in re.findall(r"silence_duration:\s*([\d.]+)", yazi) if float(x) > SESSIZ_SURE]


def denetle():
    """(satırlar, hepsi_ok) döner; satırlar (ok, ad, bilgi) üçlüleridir."""
    satirlar = []

    def ek(ok, ad, bilgi=""):
        satirlar.append((bool(ok), ad, bilgi))

    son_yol = CALISMA / "son.json"
    if not son_yol.exists():
        ek(False, "son.json", "üretim çıktısı yok")
        return satirlar
    bilgi = json.loads(son_yol.read_text(encoding="utf-8"))
    kimlik = bilgi.get("kimlik") or ""
    video = Path(str(bilgi.get("video") or ""))
    if not video.exists():
        aday = CALISMA / kimlik / f"{kimlik}.mp4"
        video = aday if aday.exists() else video
    ek(video.exists(), "video dosyası", str(video))
    if not video.exists():
        return satirlar

    sure, coz, sesli = _sure_cozunurluk(video)
    ek(sure is not None and SURE_MIN <= sure <= SURE_MAX, "süre",
       f"{sure:.0f} sn (kapı {SURE_MIN}-{SURE_MAX})" if sure else "okunamadı")
    if sure and bilgi.get("sure"):
        ek(abs(sure - float(bilgi["sure"])) <= 4, "süre tutarlılığı", f"dosya {sure:.0f} sn / kayıt {float(bilgi['sure']):.0f} sn")
    ek(coz == (1920, 1080), "çözünürlük", f"{coz[0]}x{coz[1]}" if coz else "okunamadı")
    ek(sesli, "ses akışı", "var" if sesli else "yok")

    # Bölüm denetlemesi: sözler, süre ve plan kapıları (tür uyumu, Luniş bitişleri, fırça bağlamı...)
    bolum_yol = KOK / "bolumler" / f"{kimlik}.json"
    if bolum_yol.exists():
        sorunlar = sozler_denetle(oku(bolum_yol))
        ek(not sorunlar, "bölüm denetlemesi", "temiz" if not sorunlar else "; ".join(sorunlar[:3]))
    else:
        ek(False, "bölüm denetlemesi", f"{bolum_yol.name} yok")

    # Şarkı puanları (üretimde dinlenip seçilen denemelerin puanları)
    en_az = float(ayarlar()["sarki"]["en_az_puan"])
    puanlar = bilgi.get("puanlar") or []
    if puanlar:
        ek(all(float(p) >= en_az for p in puanlar), "şarkı anlaşılırlığı",
           ", ".join(f"%{float(p) * 100:.0f}" for p in puanlar) + f" (alt sınır %{en_az * 100:.0f})")
    else:
        ek(False, "şarkı anlaşılırlığı", "puan kaydı yok")

    # Kare örneklemesi: boş/siyah ya da donuk kare var mı?
    if sure and coz:
        w, h = coz
        anlar = [5 + 10 * i for i in range(int((sure - 8) // 10) + 1)][:24]
        ist = [_kare(video, t, w, h) for t in anlar]
        okunan = [x for x in ist if x]
        ek(len(okunan) >= max(3, len(anlar) * 3 // 4), "kare örnekleri", f"{len(okunan)}/{len(anlar)} kare okundu")
        if okunan:
            ek(min(m for m, _ in okunan) >= 6, "siyah kare", f"en koyu kare ort. {min(m for m, _ in okunan):.0f}")
            ek(min(s for _, s in okunan) >= 4, "tekdüze kare", f"en düşük değişkenlik {min(s for _, s in okunan):.0f}")
            farklar = [abs(a[0] - b[0]) for a, b in zip(okunan, okunan[1:])]
            donuk = sum(1 for f in farklar if f < 1.0)
            ek(not farklar or donuk < max(3, len(farklar) * 3 // 5), "donuk kare",
               f"{donuk}/{len(farklar)} ardışık örnek neredeyse aynı")

    # Uzun sessizlik
    sessiz = _sessizlikler(video)
    ek(not sessiz, "sessizlik", "temiz" if not sessiz else f"{len(sessiz)} uzun sessizlik ({max(sessiz):.0f} sn)")

    # Kapak
    kapak = Path(str(bilgi.get("kapak") or ""))
    ek(kapak.exists(), "kapak dosyası", kapak.name)

    return satirlar


def calistir():
    satirlar = []
    try:
        satirlar = denetle()
    except Exception:
        son = traceback.format_exc(limit=3).strip().splitlines()
        satirlar.append((False, "denetim hatası", " / ".join(son[-2:])))
    hepsi_ok = bool(satirlar) and all(ok for ok, _, _ in satirlar)

    md = ["", "### Otomatik denetim", ""]
    md.append(f"**Sonuç: {'GEÇTİ ✅' if hepsi_ok else 'KALDI ❌ (yükleme onay bekler)'}**")
    md.append("")
    md.append("| Denetim | Sonuç | Bilgi |")
    md.append("|---|---|---|")
    for ok, ad, bilgi in satirlar:
        md.append(f"| {ad} | {'✅' if ok else '❌'} | {bilgi} |")
        yaz(f"  denetim {'OK ' if ok else 'KALDI'} {ad}: {bilgi}")
    yaz(f"Otomatik denetim: {'GEÇTİ' if hepsi_ok else 'KALDI'}")

    ozet = os.environ.get("GITHUB_STEP_SUMMARY")
    if ozet:
        with open(ozet, "a", encoding="utf-8") as f:
            f.write("\n".join(md) + "\n")
    cikis = os.environ.get("GITHUB_OUTPUT")
    if cikis:
        with open(cikis, "a", encoding="utf-8") as f:
            f.write(f"qa_ok={'true' if hepsi_ok else 'false'}\n")
    return hepsi_ok
