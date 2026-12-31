"""Şarkı satır zamanlarından SRT altyazı üretimi.

Ekran metni her zaman orijinal ``metin`` alanından gelir; ses motoruna giden
fonetik metin altyazıya karışmaz. Kelime timestamp'leri varsa öbek sınırları
onlardan alınır. SRT/ASS yazıcıları eksik kelime timestamp'inde oransal
zaman uydurmaz ve Q6 hatası verir. Soru sonrası 2.5 sn beklemede altyazı yoktur.
"""
from pathlib import Path


def _zaman(s):
    ms = int(round(max(0.0, float(s)) * 1000))
    sa, kalan = divmod(ms, 3600000)
    dk, kalan = divmod(kalan, 60000)
    sn, ms = divmod(kalan, 1000)
    return f"{sa:02d}:{dk:02d}:{sn:02d},{ms:03d}"


def kelime_timestamp_gecerli(satir):
    """Kelime timestamp'inin altyazıya yazılabilir olup olmadığını döndürür.

    Kayıt sözleşmesi dört alanlıdır: ``[metin, bas, son, kanıt]``. Dördüncü
    alan üç değer alabilir:

    * ``True``  — gerçek Whisper word-level gözlemi,
    * ``"ara"`` — kelime duyulmadı ama iki gerçek komşu arasına hece oranıyla
      yerleştirildi (``hizala``), komşu sınırlarının dışına çıkmaz,
    * ``False`` / eksik — komşusuz tahmin; altyazıya asla yazılmaz.

    Eski üç alanlı kayıtlar, ``False`` işaretli tahminler ve
    ``tahmin/estimated/legacy`` kaynak etiketleri reddedilir. Satır etiketi
    varsa ``whisper_word`` ya da ``whisper_word+aralik`` olmalıdır; böylece
    üst düzey etiketi gerçek ama kelime kanıtı tahmin olan eski önbellekler de
    reddedilir.
    """
    metin = str(satir.get("metin") or satir.get("spoken_text") or "").strip()
    kelimeler = metin.split()
    if not kelimeler:
        return False
    kaynak = satir.get("timestamp_kaynagi")
    if kaynak in {"tahmin", "estimated", "legacy", "satir", "line"}:
        return False
    if kaynak is not None and kaynak not in {"whisper_word", "whisper_word+aralik"}:
        return False
    ham = satir.get("k") or []
    if len(ham) < len(kelimeler):
        return False
    for k in ham[:len(kelimeler)]:
        if not isinstance(k, (list, tuple)) or len(k) < 4:
            return False
        if k[3] is not True and k[3] != "ara":
            return False
        if k[1] is None or k[2] is None:
            return False
        try:
            if float(k[2]) <= float(k[1]):
                return False
        except (TypeError, ValueError):
            return False
    return True


def _kelime_zamanlari(satir, allow_fallback=False):
    """(özgün kelimeler, [bas, son] çiftleri) döner.

    Üretim yazıcıları gerçek/ara word-level timestamp ister. ``allow_fallback``
    yalnız eski kaydı inceleyen teşhis araçları içindir; SRT/ASS bu fallback'i
    kullanmaz ve eksik/tahminli kayıtta boş sonuç verir.
    """
    metin = str(satir.get("metin") or satir.get("spoken_text") or "").strip()
    kelimeler = metin.split()
    if not kelimeler:
        return [], []
    ham = satir.get("k") or []
    if kelime_timestamp_gecerli(satir):
        return kelimeler, [[float(k[1]), float(k[2])] for k in ham[:len(kelimeler)]]
    if not allow_fallback:
        return [], []
    # Teşhis amaçlı fallback; üretimde bu dal hiçbir SRT/ASS yazıcısına
    # erişemez. Eski kaydın gerçek satır sınırını aşmayan tahminini gösterir.
    bas, son = float(satir.get("bas") or 0), float(satir.get("son") or 0)
    if son <= bas:
        son = bas + max(0.5, 0.35 * len(kelimeler))
    agir = [max(1, len(k)) for k in kelimeler]
    toplam = sum(agir)
    cikan, t = [], bas
    for i, a in enumerate(agir):
        sonraki = bas + (son - bas) * sum(agir[: i + 1]) / toplam
        cikan.append([t, sonraki])
        t = sonraki
    return kelimeler, cikan


def altyazi_blokleri(satir, offset=0.0, grup=3, allow_fallback=False):
    """Bir satırı en fazla 4 kelimelik SRT öbeklerine ayırır.

    Dönüş: ``[(bas, son, metin), ...]``; zamanlar şarkı başı offset'ini de içerir.
    """
    kelimeler, zamanlar = _kelime_zamanlari(satir, allow_fallback=allow_fallback)
    if not kelimeler:
        return []
    grup = max(1, min(4, int(grup or 3)))
    # Dengeli öbekleme: 4 kelime -> 2+2, 5 -> 3+2, 7 -> 3+2+2. Sabit 3'lük
    # bölme 4 kelimelik satırı "3 + 1" yapıp ekranda tek kelimelik altyazı
    # bırakıyordu; artık kuyruk tek kelimeye düşmez ve öbek 4 kelimeyi geçmez.
    n = len(kelimeler)
    parca = max(1, -(-n // grup))
    boylar = [n // parca + (1 if i < n % parca else 0) for i in range(parca)]
    bloklar, i = [], 0
    for boy in boylar:
        parç = kelimeler[i : i + boy]
        bas = offset + zamanlar[i][0]
        son = offset + zamanlar[i + len(parç) - 1][1]
        i += boy
        if son <= bas:
            son = bas + 0.12
        bloklar.append((bas, son, " ".join(parç)))
        if not parç:
            continue
    # Yuvarlama/timestamp hatasında öbeklerin üst üste binmesini engelle.
    for i in range(len(bloklar) - 1):
        bas, son, metin = bloklar[i]
        sonraki = bloklar[i + 1][0]
        if son >= sonraki:
            bloklar[i] = (bas, max(bas + 0.04, sonraki - 0.001), metin)
    return bloklar


def _gercek_bloklar(satir, offset=0.0):
    """Yazıcı için gerçek zamanlı öbek; eksik timestamp'i sessizce uydurmaz."""
    metin = str(satir.get("metin") or satir.get("spoken_text") or "").strip()
    bloklar = altyazi_blokleri(satir, offset)
    if metin and not bloklar:
        raise ValueError("Q6: gerçek kelime timestamp'i olmadan altyazı yazılamaz")
    return bloklar


def srt_metni(sarkilar, baslangiclar):
    """sarkilar: sarki.yap çıktıları; baslangiclar: videodaki şarkı başlangıçları."""
    parca, n = [], 0
    for b, bas0 in zip(sarkilar, baslangiclar):
        for satir in b.get("satirlar") or []:
            if not isinstance(satir, dict):
                continue
            for bas, son, metin in _gercek_bloklar(satir, float(bas0 or 0)):
                if not metin.strip():
                    continue
                n += 1
                parca.append(f"{n}\n{_zaman(bas)} --> {_zaman(son)}\n{metin}\n")
    return "\n".join(parca)


def _ass_zaman(s):
    # ASS centisecond kullanır; SRT'deki gerçek timestamp'i korur.
    return f"{int(round(max(0.0, float(s)) * 100) // 360000):02d}:{int(round(max(0.0, float(s)) * 100) // 6000 % 60):02d}:{int(round(max(0.0, float(s)) * 100) // 100 % 60):02d}.{int(round(max(0.0, float(s)) * 100)) % 100:02d}"


def ass_metni(sarkilar, baslangiclar):
    """Aynı öbeklerden alt güvenli bölgeyi explicitleyen ASS sürümü."""
    satirlar = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        # Merkez %80: sol/sağ 192 px, alt 108 px; Alignment=2 alt-orta.
        "Style: Lunis,Arial,64,&H00FFFFFF,&H000000FF,&H00202020,&H80000000,0,0,0,0,100,100,0,0,1,3,0,2,192,192,108,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for b, bas0 in zip(sarkilar, baslangiclar):
        for satir in b.get("satirlar") or []:
            if not isinstance(satir, dict):
                continue
            for bas, son, metin in _gercek_bloklar(satir, float(bas0 or 0)):
                metin = metin.replace("{", "(").replace("}", ")")
                satirlar.append(f"Dialogue: 0,{_ass_zaman(bas)},{_ass_zaman(son)},Lunis,,0,0,0,,{metin}")
    return "\n".join(satirlar) + "\n"


def yaz_ass(yol, sarkilar, baslangiclar):
    metin = ass_metni(sarkilar, baslangiclar)
    if metin:
        Path(yol).write_text(metin, encoding="utf-8")
    return metin


def yaz(yol, sarkilar, baslangiclar):
    """SRT dosyasını yazar; üretilemezse boş metin döner."""
    metin = srt_metni(sarkilar, baslangiclar)
    if metin:
        Path(yol).write_text(metin, encoding="utf-8")
    return metin
