"""Ses efektleri (SFX): sahne olayına uygun kısa efektler, kod ile sentezlenir.

Efektler numpy ile üretilir (indirme yok, lisans derdi yok); her biri beat
başlangıcına ana sesi bastırmayacak düzeyde (kazanç 0.25) karıştırılır.
Gerçek hayvan kayıtları zaten hayvanses modülünde; burada hayvan taklidi
satırlarında (kayıt varsa) efekt atlanır, yoksa sentez hayvan sesi kullanılır.

Efekt adları: pop, boing, sparkle, applause, giggle, animal_sound, whoosh, chime.
"""
import hashlib
import re

import numpy as np

HZ = 48000                      # montaj/hayvanses ile aynı örnekleme hızı
KAZANC = 0.25                   # arka planı bastırmadan duyulur düzey (%20-30 bandı)
EFEKTLER = ("pop", "boing", "sparkle", "applause", "giggle", "animal_sound", "whoosh", "chime")
DUYGULAR = ("neşeli", "mutlu", "meraklı", "heyecanlı", "sakin", "şaşkın")

_onbellek = {}


def _t(sure):
    return np.arange(int(sure * HZ), dtype=np.float64) / HZ


def _zarf(t, atak=0.01, son=0.08):
    """Yumuşak atak + üstel sönüş zarfı."""
    z = (1.0 - np.exp(-t / max(atak, 1e-4))) * np.exp(-t / max(son, 1e-4) * 1.6)
    return z


def _faz(freq, t):
    return 2.0 * np.pi * np.cumsum(freq) / HZ


def _normalize(x, tepe=0.9):
    m = float(np.max(np.abs(x))) if len(x) else 0.0
    return (x * (tepe / m) if m > 1e-9 else x).astype(np.float32)


def _gurultu(sure, varyant, tohum_ek=""):
    tohum = int(hashlib.md5(f"sfx|{varyant}|{tohum_ek}".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(tohum)
    return rng.standard_normal(int(sure * HZ)).astype(np.float64)


def _lp(x, pencere):
    """Basit hareketli ortalama alçak geçiren (whoosh/applause rengi için)."""
    if pencere <= 1:
        return x
    return np.convolve(x, np.ones(pencere) / pencere, mode="same")


def _pop(varyant=0):
    t = _t(0.14)
    f = 140.0 + 520.0 * np.exp(-t * 28.0)
    return _normalize(np.sin(_faz(f, t)) * _zarf(t, 0.004, 0.035))


def _boing(varyant=0):
    t = _t(0.55)
    f = 110.0 + 260.0 * np.abs(np.sin(2.0 * np.pi * 5.5 * t)) * np.exp(-t * 3.2)
    return _normalize(np.sin(_faz(f, t)) * (1.0 - np.exp(-t / 0.01)) * np.exp(-t * 1.4))


def _nota(t, bas, frek, sure, genlik=1.0, sönus=0.28):
    y = np.zeros_like(t)
    m = (t >= bas) & (t < bas + sure)
    tt = t[m] - bas
    y[m] = genlik * np.sin(2.0 * np.pi * frek * tt) * np.exp(-tt / sönus) * (1.0 - np.exp(-tt / 0.005))
    return y


def _sparkle(varyant=0):
    t = _t(0.75)
    y = np.zeros_like(t)
    for i, f in enumerate((2093.0, 2637.0, 3136.0, 4186.0)):
        y += _nota(t, i * 0.09, f, 0.45, 0.8, 0.16)
        y += _nota(t, i * 0.09, f * 2.0, 0.3, 0.25, 0.10)
    return _normalize(y)


def _chime(varyant=0):
    t = _t(1.05)
    y = np.zeros_like(t)
    for i, f in enumerate((523.25, 659.25, 783.99)):
        y += _nota(t, i * 0.13, f, 0.75, 0.9, 0.30)
        y += _nota(t, i * 0.13, f * 2.76, 0.4, 0.28, 0.14)   # çan inharmoniği
    return _normalize(y)


def _whoosh(varyant=0):
    sure = 0.55
    t = _t(sure)
    g = _gurultu(sure, varyant, "whoosh")
    lp = _lp(g, 48)
    hp = g - lp
    a = np.sin(np.pi * t / sure) ** 2          # ortadan parlama: LP -> HP süpürmesi
    y = ((1.0 - a) * lp * 3.2 + a * hp * 1.4) * (0.35 + 0.65 * a)
    return _normalize(y)


def _applause(varyant=0):
    sure = 1.15
    t = _t(sure)
    g = _gurultu(sure, varyant, "applause")
    lp = _lp(g, 12)
    dalga = 0.55 + 0.45 * np.sin(2.0 * np.pi * 3.1 * t + 1.3) * np.sin(2.0 * np.pi * 0.9 * t)
    pencere = np.sin(np.pi * np.minimum(t / sure, 1.0)) ** 1.0
    return _normalize(lp * dalga * pencere)


def _giggle(varyant=0):
    t = _t(0.7)
    y = np.zeros_like(t)
    frekler = (820.0, 880.0, 940.0, 1010.0, 1080.0, 1150.0, 1220.0)
    for i, f in enumerate(frekler):
        bas = i * 0.095
        m = (t >= bas) & (t < bas + 0.065)
        tt = t[m] - bas
        y[m] += np.sin(2.0 * np.pi * (f + 140.0 * tt) * tt) * np.sin(np.pi * tt / 0.065)
    return _normalize(y)


def _hayvan(varyant_ad):
    """Sentez hayvan sesi (yedek): her hayvanın imzasına yakın basit dalga."""
    ad = str(varyant_ad or "")
    if ad == "kopek":
        t = _t(0.4); y = np.zeros_like(t)
        for bas in (0.0, 0.16):
            m = (t >= bas) & (t < bas + 0.11); tt = t[m] - bas
            y[m] = np.sin(2.0 * np.pi * (300.0 - 1400.0 * tt) * tt) * np.exp(-tt * 22.0)
        return _normalize(y * 1.4)
    if ad == "kedi":
        t = _t(0.75); f = 620.0 + 520.0 * np.sin(np.pi * np.minimum(t / 0.75, 1.0))
        return _normalize(np.sin(_faz(f, t)) * _zarf(t, 0.06, 0.35))
    if ad == "ordek":
        t = _t(0.45); y = np.zeros_like(t)
        for bas in (0.0, 0.18):
            m = (t >= bas) & (t < bas + 0.13); tt = t[m] - bas
            y[m] = (np.sin(2.0 * np.pi * 420.0 * tt) + 0.5 * np.sin(2.0 * np.pi * 840.0 * tt)) * np.exp(-tt * 14.0)
        return _normalize(y)
    if ad == "inek":
        t = _t(0.85); f = 150.0 + 60.0 * np.sin(np.pi * np.minimum(t / 0.85, 1.0))
        return _normalize(np.sin(_faz(f, t)) * _zarf(t, 0.09, 0.4))
    if ad == "koyun":
        t = _t(0.8); f = 430.0
        am = 0.55 + 0.45 * np.sin(2.0 * np.pi * 13.0 * t)
        return _normalize(np.sin(2.0 * np.pi * f * t) * am * _zarf(t, 0.05, 0.38))
    if ad == "kurbaga":
        t = _t(0.55); am = 0.5 + 0.5 * np.sin(2.0 * np.pi * 22.0 * t)
        return _normalize(np.sin(2.0 * np.pi * 95.0 * t) * am * _zarf(t, 0.03, 0.25))
    if ad == "tavuk":
        t = _t(0.5); am = (np.sin(2.0 * np.pi * 9.0 * t) > 0).astype(np.float64)
        return _normalize(np.sin(2.0 * np.pi * 640.0 * t) * am * _zarf(t, 0.02, 0.22))
    if ad == "sincap":
        t = _t(0.5); f = 2100.0 + 500.0 * np.sin(2.0 * np.pi * 7.0 * t)
        return _normalize(np.sin(_faz(f, t)) * _zarf(t, 0.015, 0.22))
    if ad == "esek":
        t = _t(0.9); f = 240.0 + 120.0 * (np.sin(2.0 * np.pi * 2.2 * t) > 0)
        return _normalize(np.sin(_faz(f, t)) * _zarf(t, 0.05, 0.42))
    return _pop()


# Satırdaki hayvan taklidi -> (varyant adı). hayvanses gerçek kaydı bulamazsa devreye girer.
_HAYVAN_KALIP = (
    ("kopek", r"\bhav(\s+hav)+\b"),
    ("kedi", r"\bmiyav\b"),
    ("tavuk", r"\bg[ıi]dak\b"),
    ("inek", r"\bmöö+\b|\bmoo+\b"),
    ("koyun", r"\bmee(\s+mee)*\b|\bmele\w*"),
    ("ordek", r"\bvak(\s+vak)+\b"),
    ("kurbaga", r"\bv[ıi]rak\b"),
    ("sincap", r"\bc[ıi]r\s+c[ıi]r\b"),
    ("esek", r"\biha\b"),
)


def hayvan_varyanti(metin):
    m = str(metin or "").replace("İ", "i").replace("I", "ı").lower()
    m = re.sub(r"[^a-zçğıöşü ]", " ", m)
    m = re.sub(r"\s+", " ", m)
    for ad, desen in _HAYVAN_KALIP:
        if re.search(desen, m):
            return ad
    return None


def _uret(efekt, varyant=0):
    """Efektin mono sinyalini üretir (önbellekli). varyant her kullanımda hafif fark verir."""
    if efekt not in EFEKTLER:
        efekt = "pop"
    anahtar = (efekt, varyant if efekt in ("applause", "giggle", "whoosh", "sparkle") else 0,
               varyant if efekt == "animal_sound" else "")
    if anahtar not in _onbellek:
        if efekt == "pop":
            _onbellek[anahtar] = _pop(varyant)
        elif efekt == "boing":
            _onbellek[anahtar] = _boing(varyant)
        elif efekt == "sparkle":
            _onbellek[anahtar] = _sparkle(varyant)
        elif efekt == "applause":
            _onbellek[anahtar] = _applause(varyant)
        elif efekt == "giggle":
            _onbellek[anahtar] = _giggle(varyant)
        elif efekt == "whoosh":
            _onbellek[anahtar] = _whoosh(varyant)
        elif efekt == "chime":
            _onbellek[anahtar] = _chime(varyant)
        else:
            _onbellek[anahtar] = _hayvan(varyant if isinstance(varyant, str) else "pop")
    return _onbellek[anahtar]


def sec(metin, oyun="", bolum_basi=False, soru=False, ovgu=False, varyant=0):
    """Satırın olayına göre efekt seçimi: (efekt, hayvan_varyanti).

    Öncelik: soru (chime) > övgü (applause) > hayvan (animal_sound) >
    bölüm başı (whoosh) > sayı/nesne (pop) > oyun (boing/pop dönüşümlü).
    """
    if soru or "?" in str(metin or ""):
        return ("chime", "")
    if ovgu:
        return ("applause", "")
    hv = hayvan_varyanti(metin)
    if hv:
        return ("animal_sound", hv)
    if bolum_basi:
        return ("whoosh", "")
    kucuk_m = str(metin or "").lower()
    if re.search(r"\b(bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|1|2|3|4|5|6|7|8|9|10)\b", kucuk_m):
        return ("pop", "")
    if any(w in kucuk_m for w in ("kırmızı", "mavi", "sarı", "yeşil", "turuncu", "mor", "pembe", "renk")):
        return ("sparkle", "")
    if any(w in str(oyun or "") for w in ("dans", "zipla", "hopla", "salla")):
        return ("boing", "") if varyant % 2 == 0 else ("pop", "")
    return ("pop", "") if varyant % 3 else ("giggle", "")


def duygu(metin, efekti="", soru=False, ovgu=False):
    """Beat'in duygusu: soru -> meraklı, övgü -> mutlu, sayı -> heyecanlı,
    sakin kelimeleri -> sakin, ünlem şaşkınlığı -> şaşkın, yoksa neşeli."""
    m = str(metin or "").lower()
    if soru or "?" in m:
        return "meraklı"
    if ovgu:
        return "mutlu"
    if any(w in m for w in ("uyku", "sakin", "yavaş", "derin nefes", "hışır", "sessiz")):
        return "sakin"
    if any(w in m for w in ("vay", "oo!", "aman", "şaşkın", "inanılmaz")):
        return "şaşkın"
    if re.search(r"\b(bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on)\b", m):
        return "heyecanlı"
    return "neşeli"


def pist(sure_sn, olaylar):
    """(saniye, efekt, varyant) olaylarından stereo sfx pisti üretir."""
    n = max(0, int(round(float(sure_sn) * HZ)))
    dizi = np.zeros((n, 2), dtype=np.float32)
    for bas_sn, efekt, varyant in olaylar or []:
        assert efekt in EFEKTLER, efekt
        sinyal = _uret(efekt, varyant)
        bas = max(0, int(float(bas_sn) * HZ))
        if bas >= n:
            continue
        son = min(n, bas + len(sinyal))
        mono = sinyal[:son - bas] * KAZANC
        dizi[bas:son, 0] += mono
        dizi[bas:son, 1] += mono
    return dizi


def beat_olaylari(sarki, satirlar):
    """Şarkının beat'lerinden [(bas_sn, efekt, varyant, sarki_ici_sira)] üretir.

    Beat bilgisi storyboard_uret ile planın x["beatler"] alanına yazılır;
    satırlardaki bas zamanlarıyla eşleştirilir. Hayvan taklidi satırında
    gerçek kayıt (hayvanses) öncelikli olduğundan animal_sound atlanır.
    """
    olaylar = []
    sayaclar = {}
    for s in satirlar or []:
        bi = s.get("bolum", 0)
        li = sayaclar.get(bi, 0)
        sayaclar[bi] = li + 1
        bolumler = sarki.get("bolumler") or []
        x = bolumler[bi] if isinstance(bi, int) and 0 <= bi < len(bolumler) else {}
        beatler = x.get("beatler") or []
        beat = beatler[li] if li < len(beatler) else {}
        efekt = beat.get("sfx") or ""
        hv = beat.get("sfx_varyant") or ""
        metin = s.get("metin", "") or beat.get("spoken_text", "")
        if not efekt:
            efekt, hv = sec(metin, beat.get("oyun", ""), bolum_basi=(li == 0),
                            soru="?" in metin, varyant=bi * 10 + li)
        if efekt == "animal_sound" and not hv:
            hv = hayvan_varyanti(metin) or ""
        if efekt == "animal_sound" and hv:
            try:
                from . import hayvanses
                if hayvanses._bul(metin):
                    continue          # gerçek kayıt çalacak; sentez üst üste binmesin
            except Exception:
                pass
        try:
            bas = float(s.get("bas") or 0.0)
        except (TypeError, ValueError):
            continue
        olaylar.append((round(bas, 2), efekt if efekt in EFEKTLER else "pop", hv or varyant0(li, bi)))
    return olaylar


def varyant0(li, bi):
    return bi * 100 + li


def karistir(ses, sarki, satirlar):
    """Şarkı sesine (stereo float32 @48k) beat başlangıçlarında sfx'leri karıştırır.

    (ses, kullanılan efekt adları) döner; hata olursa ses aynen kalır.
    """
    try:
        olaylar = beat_olaylari(sarki, satirlar)
        if not olaylar:
            return ses, []
        dizi = np.array(ses, copy=True)
        kullanilan = []
        for bas_sn, efekt, hv in olaylar:
            varyant = hv if efekt == "animal_sound" and hv else (int(bas_sn * 10) % 997)
            sinyal = _uret(efekt, varyant)
            bas = max(0, int(bas_sn * HZ))
            if bas >= len(dizi):
                continue
            son = min(len(dizi), bas + len(sinyal))
            mono = sinyal[:son - bas] * KAZANC
            dizi[bas:son, 0] += mono
            dizi[bas:son, 1] += mono
            kullanilan.append(efekt)
        np.clip(dizi, -1.0, 1.0, out=dizi)
        return dizi, sorted(set(kullanilan))
    except Exception:
        return ses, []
