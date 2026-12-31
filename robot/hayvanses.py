"""Gerçek hayvan sesleri: şarkıdaki hayvan satırının üstüne gerçek kayıt karıştırılır.

Kayıtlar Wikimedia Commons'tan indirilir ve CALISMA/sesler altında önbelleklenir;
indirilemezse şarkı olduğu gibi kalır (üretim asla bu yüzden durmaz). Uzun kayıtlarda
sesin en güçlü 3 saniyelik bölümü seçilir. Lisanslar: kedi CC0, koyun kamu malı,
diğerleri CC BY-SA — kullanılan kayıtlar videonun açıklamasına kaynak olarak yazılır.
"""
import re
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

from .ortam import CALISMA, FFMPEG, yaz

HZ = 48000
MAX_SURE = 3.0                      # tek hayvan sesinin üst üste bineceği en uzun süre (sn)
BASLIK = {"vakvak": "ördek", "bulut": "koyun", "sincap": "sincap", "karamel": "köpek",
          "boncuk": "kedi", "minnos": "inek", "zipzip": "kurbağa"}

# karakter -> (Commons dosya adı, lisans, kazanç)
SESLER = {
    "vakvak": ("Pekin duck & mallard.ogg", "CC BY-SA 4.0", 0.6),
    "bulut": ("Sheep bleating.ogg", "Public domain", 0.55),
    "sincap": ("A three-striped palm squirrel (Funambulus palmarum) chirping 16January2015.oga", "CC BY-SA 4.0", 0.9),
    "karamel": ("Barking of a dog.ogg", "CC BY-SA 3.0", 0.5),
    "boncuk": ("Meow of a Siamese cat - freemaster2.wav", "CC0", 0.55),
    "minnos": ("Single Cow Moo.ogg", "CC BY-SA 4.0", 0.5),
    "zipzip": ("Single Frog Croak.oga", "CC BY-SA 4.0", 0.55),
}
# Satırdaki ses taklidi sözcüğü -> karakter
KALIP = {
    "vakvak": r"\bvak(\s+vak)+\b",
    "bulut": r"\bmee(\s+mee)*\b|\bmele\w*",
    "sincap": r"\bc[ıi]r\s+c[ıi]r\b|\bc[ıi]r\s+c[ıi]r\s+c[ıi]r\b",
    "karamel": r"\bhav(\s+hav)+\b",
    "boncuk": r"\bmiyav\b",
    "minnos": r"\bmöö+\b|\bmoo+\b",
    "zipzip": r"\bv[ıi]rak\b",
}

_onbellek = {}
_yok = set()


def _duz(metin):
    m = str(metin or "").replace("İ", "i").replace("I", "ı").lower()
    m = re.sub(r"[^a-zçğıöşü ]", " ", m)
    return re.sub(r"\s+", " ", m).strip()


def _bul(metin):
    m = _duz(metin)
    for ad, desen in KALIP.items():
        if re.search(desen, m):
            return ad
    return None


def _oku(yol):
    ham = subprocess.run([str(FFMPEG), "-v", "error", "-i", str(yol), "-ac", "2", "-ar", str(HZ),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(ham, np.float32).reshape(-1, 2)


def _indir(ad):
    dosya, _, _ = SESLER[ad]
    uzanti = Path(dosya).suffix or ".ogg"
    klasor = CALISMA / "sesler"
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / f"{ad}{uzanti}"
    if yol.exists() and yol.stat().st_size > 2000:
        return yol
    adres = "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(dosya, safe="")
    veri = None
    son_hata = None
    for bekle in (0, 3, 10, 25):     # Wikimedia bazen sık istekleri 429 ile durdurur; sabırla tekrar dene
        if bekle:
            time.sleep(bekle)
        try:
            istek = urllib.request.Request(adres, headers={"User-Agent": "LunisRobot/1.0 (cocuk-video-projesi)"})
            veri = urllib.request.urlopen(istek, timeout=30).read()
            break
        except Exception as e:
            son_hata = e
    if veri is None:
        raise son_hata
    if len(veri) < 2000:
        raise OSError("dosya cok kucuk")
    yol.write_bytes(veri)
    yaz(f"hayvan sesi indirildi: {ad} ({dosya}, {len(veri) // 1024} KB)")
    return yol


def _klip(ad):
    """Hayvan kaydının en güçlü MAX_SURE saniyelik, kenarları yumuşatılmış hâli."""
    if ad in _onbellek:
        return _onbellek[ad]
    if ad in _yok:
        return None
    try:
        ses = _oku(_indir(ad))
    except Exception as e:
        _yok.add(ad)
        yaz(f"hayvan sesi alinamadi ({ad}: {type(e).__name__}); sarki oldugu gibi kalacak")
        return None
    n = int(MAX_SURE * HZ)
    if len(ses) > n:
        mono = ses.mean(axis=1).astype(np.float64)
        pencere = int(0.25 * HZ)
        enerji = np.convolve(mono * mono, np.ones(pencere), mode="valid")
        adim = max(1, pencere // 2)
        toplam = np.array([enerji[i:i + n].sum() if i + n <= len(enerji) else -1 for i in range(0, max(1, len(enerji) - n + 1), adim)])
        baslangic = int(np.argmax(toplam)) * adim if len(toplam) else 0
        ses = ses[baslangic:baslangic + n]
    fade = int(0.08 * HZ)
    if len(ses) >= 2 * fade:
        rampa = np.linspace(0.0, 1.0, fade, dtype=np.float32).reshape(-1, 1)
        ses = ses.copy()
        ses[:fade] *= rampa
        ses[-fade:] *= rampa[::-1]
    _onbellek[ad] = ses
    return ses


def karistir(ses, satirlar):
    """Şarkı sesine (stereo float32 @48k) satır başlarında gerçek hayvan seslerini karıştırır.

    (ses, kullanılan karakter anahtarları) döner; kayıt bulunamazsa ses aynen kalır.
    """
    kullanilan = []
    if not ses.flags.writeable:          # salt-okunur girdi gelirse bir kez kopyala
        ses = np.array(ses, dtype=np.float32, copy=True)
    for satir in satirlar or []:
        ad = _bul(satir.get("metin", ""))
        if not ad:
            continue
        klip = _klip(ad)
        if klip is None or len(klip) == 0:
            continue
        try:
            bas = float(satir.get("bas") or 0.0) + 0.08
        except (TypeError, ValueError):
            continue
        bas = max(0, int(bas * HZ))
        if bas >= len(ses):
            continue
        kazanc = SESLER[ad][2]
        son = min(len(ses), bas + len(klip))
        ses[bas:son] += klip[:son - bas] * kazanc
        kullanilan.append(ad)
        yaz(f"  gerçek {BASLIK[ad]} sesi eklendi ({bas / HZ:.1f}. sn: {satir.get('metin', '')[:40]})")
    if kullanilan:
        np.clip(ses, -1.0, 1.0, out=ses)
    return ses, sorted(set(kullanilan))


def kaynak_metni(anahtarlar):
    """Açıklamaya yazılacak kaynak satırı (CC BY-SA kayıtları için zorunlu atıf)."""
    satirlar = []
    for ad in anahtarlar:
        dosya, lisans, _ = SESLER[ad]
        sayfa = "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(dosya.replace(" ", "_"))
        satirlar.append(f"{BASLIK[ad]} sesi: {dosya} ({lisans}) {sayfa}")
    if not satirlar:
        return ""
    return "Hayvan sesleri — Wikimedia Commons gönüllü kayıtları:\n" + "\n".join(satirlar)
