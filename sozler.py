"""Şarkı sözleri: okuma, doğrulama, heceleme ve söz -> görsel/hareket eşlemesi."""
import json
import re
import unicodedata
from pathlib import Path

UNLU = "aeıioöuüâîû"
AGIZ = {"a": "a", "â": "a", "e": "e", "ı": "i", "i": "i", "î": "i", "o": "o", "ö": "o", "u": "u", "ü": "u", "û": "u"}
SAYILAR = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10}

# (nesne, kökler) -- "=" ile başlayan kök yalnızca tam kelimeyle eşleşir ("sarı" var, "sarıldı" yok).
NESNE_KOK = [
    ("bas_ayi", "=ayı =ayıcık =ayılar"), ("ay", "=ay =aydede =ay'a"), ("gunes", "güneş"), ("yildiz", "yıldız"), ("bulut", "bulut"),
    ("cicek", "çiçe"), ("kalp", "kalp kalb sevgi"), ("elma", "elma"), ("portakal", "portakal"), ("muz", "=muz =muzlar =muzu"),
    ("cilek", "çile"), ("havuc", "havu"), ("karpuz", "karpuz"), ("balon", "=balon =balonlar =balonum =balonu"),
    ("top", "=top =topu =topum =toplar"), ("araba", "araba"), ("otobus", "otobüs"), ("tren", "tren"), ("ucak", "uçak uçağ"),
    ("gemi", "gemi"), ("balik", "balı"), ("kus", "=kuş =kuşlar =kuşu =kuşum"), ("kelebek", "kelebe"), ("ari", "=arı =arılar =arıcık"),
    ("sepet", "sepet"), ("disfircasi", "fırça"), ("macun", "macun"), ("kopuk", "köpü baloncu"), ("sabun", "sabun"), ("havlu", "havlu"), ("mikrop", "mikro"), ("camur", "çamur"),
    ("damla", "=su =suyla =suyu =sular damla"), ("kitap", "kitap kitab"), ("pasta", "pasta"), ("yastik", "yastı"), ("yatak", "yatak"), ("yorgan", "yorgan"), ("carsaf", "çarşa"),
    ("gokkusagi", "gökkuşa"), ("kardanadam", "kardan"), ("kar", "=kar =karlar kartopu"), ("semsiye", "şemsiye yağmur"),
    ("agac", "ağa"), ("ev", "=ev =evim =evimiz =evde =eve"), ("sut", "=süt =sütü =sütüm =sütler"), ("davul", "davul"),
    ("nota", "şarkı müzi melodi"), ("el", "=el =elini =elleri =ellerini =ellerimi =elim =elinde alkış avuc avuç"),
    ("parmak", "parma tırna"), ("mum", "=mum =mumlar =mumu"), ("hediye", "hediye"), ("dilim", "dilim"),
    ("bas_tavsan", "tavşan"), ("bas_kedi", "kedi"), ("bas_kopek", "köpe"), ("bas_ordek", "örde"), ("bas_koyun", "koyun kuzu"),
    ("bas_inek", "=inek ineğ inekle"), ("bas_kurbaga", "kurbağa"),
    ("renk_kirmizi", "kırmızı"), ("renk_mavi", "mavi"), ("renk_sari", "=sarı =sarıdır"), ("renk_yesil", "yeşil"),
    ("renk_turuncu", "turuncu"), ("renk_mor", "=mor =mordur"), ("renk_pembe", "pembe"), ("renk_beyaz", "beyaz"),
    ("🧣", "atkı"), ("🧤", "eldiven"), ("🧢", "şapka =bereni =beremi =bere"), ("🧥", "=mont =montu =montunu =montum ceket"), ("🧦", "çorap çorab"),
    ("👟", "ayakkab"), ("👢", "çizmele çizmem"), ("🍞", "ekmek ekmeğ"), ("🧀", "peynir"), ("🍯", "=bal =balı =balım"), ("🍇", "üzüm"),
    ("🍐", "armut armud"), ("🍑", "şeftali"), ("🍅", "domates"), ("🥒", "salatalı"), ("🥦", "brokoli"), ("🍋", "limon"), ("🥚", "yumurta"),
    ("🍲", "çorba"), ("🥄", "kaşı"), ("🧸", "oyuncak oyuncağ"), ("🚲", "bisiklet"), ("🚀", "roket"), ("🚒", "itfaiye"), ("🚑", "ambulans"),
    ("🐘", "=fil =filler"), ("🦁", "aslan"), ("🐒", "maymun"), ("🦒", "zürafa"), ("🐔", "tavuk tavuğ"), ("🐥", "civciv"), ("🦉", "baykuş"),
    ("🐢", "kaplumba"), ("🐌", "salyangoz"), ("🐞", "=uğurböceği"), ("🦕", "dinozor"), ("🌿", "yapra"), ("🍄", "mantar"), ("🔔", "=zil =zili"),
    ("⏰", "=saat =saati"), ("🔑", "anahtar"),
]
HAREKET_KOK = [
    ("ufle", "üfle nefes"), ("burun", "burnu"),
    ("fircala", "fırça"), ("zipla", "zıp hop"), ("kaldir", "kaldır yukarı uzan havaya"), ("sallan", "sağa sola salla"),
    ("alkis", "çırp alkış şap"), ("uyu", "uyu uyku yastı ninni rüya =gözünü"), ("yika", "yıka çalkala ovala durula sabunla sil"), ("don", "=dön döne döner dönü döndü"),
    ("kos", "koş yürü"), ("uc", "uçu uçar uçal"), ("saril", "sarıl kucak paylaş"), ("elsalla", "günaydın merhaba hoşça selam görüş"),
    ("mutlu", "gül mutlu neşe"),
]
KARAKTER_ADI = {"lunis": "Luniş", "boncuk": "Boncuk", "tonton": "Tonton", "vakvak": "Vakvak", "karamel": "Karamel", "bulut": "Bulut", "minnos": "Minnoş", "zipzip": "Zıpzıp"}
YASAK = ("öldür ölüm ölü kan silah bıçak tabanca savaş döv vur kavga aptal salak gerizekalı çirkin şişko nefret intihar sigara "
         "alkol bira şarap kumar seks çıplak lanet cehennem şeytan korkunç canavar yakışıklı reklam satın abone").split()


def kucuk(m):
    return m.replace("I", "ı").replace("İ", "i").lower()


def yalin(m):
    """Karşılaştırma için sadeleştir: harf dışını at, Türkçe harfleri düzleştir."""
    m = kucuk(m).translate(str.maketrans("ığüşöçâîû", "igusocaiu"))
    m = unicodedata.normalize("NFKD", m)
    return re.sub(r"[^a-z0-9]", "", m)


def kelimeler(satir):
    return [k for k in satir.split() if yalin(k)]


def hecele(kelime):
    k = re.sub(r"[^a-zçğıöşüâîû]", "", kucuk(kelime))
    yer = [i for i, h in enumerate(k) if h in UNLU]
    if len(yer) <= 1:
        return [k]
    sinir = [0]
    for a, b in zip(yer, yer[1:]):
        sinir.append(b if b - a == 1 else b - 1)
    sinir.append(len(k))
    return [k[a:b] for a, b in zip(sinir, sinir[1:])]


def hece_agzi(hece):
    for h in hece:
        if h in AGIZ:
            return AGIZ[h]
    return "e"


def _duz(kelime):
    return kucuk(kelime).strip(".,!?;:\"“”")


def _bul(kelime, tablo):
    k = _duz(kelime)
    for ad, kokler in tablo:
        for kok in kokler.split():
            if (kok[0] == "=" and k == kok[1:]) or (kok[0] != "=" and k.startswith(kok)):
                return ad
    return None


# Kısa kökler yalnızca isim ekleriyle eşleşir: "at" -> atlar, atı, atın; "attı", "atla" değil.
_ISIM_EKI = re.compile(r"(l[ae]r.*|[ıiuü](m|n|mız|miz|muz|müz|nın|nin|nun|nün|mı|mi|nı|ni)?|n[ıiuü]n|y[ıiuü]|d[ae]|s[ıiuü]|'.*)?")


def ozel_nesne(kelime, ek):
    """Bölümün kendi "nesneler" tablosu: kelime kökü -> emoji."""
    k = _duz(kelime)
    for kok, em in sorted((ek or {}).items(), key=lambda x: -len(x[0])):
        kok = kucuk(kok).strip("= ")
        if k.startswith(kok) and (len(kok) > 3 or _ISIM_EKI.fullmatch(k[len(kok):])):
            return em
    return None


def sayi_oku(kel, j, ek=None):
    """j. kelime bir sayıysa (n, saydığı nesne ya da None, nesne kelimesinin yeri); değilse None.

    "Üç elma" -> (3, "elma", j+1). "Dört, beş dilim" -> ikisi de dilim sayar.
    """
    oku = lambda k: SAYILAR.get(kucuk(k).strip(".,!?;:"))
    n = oku(kel[j])
    if not n or (n == 7 and not (j and oku(kel[j - 1])) and j == len(kel) - 1):     # "elmayı yedi" sayı değil
        return None
    i = j + 1
    while i < len(kel) and oku(kel[i]):
        i += 1
    ad = kelime_nesnesi(kel[i], ek) if i < len(kel) else None
    return n, ad, i if ad else None


def kelime_nesnesi(kelime, ek=None):
    from .cizim import NESNELER
    yerlesik = _bul(kelime, NESNE_KOK)
    if yerlesik in NESNELER:      # robotun kendi çizimi var: bölümün emoji tablosu onu ezmesin (yorgan, uyuyan insan değildir)
        return yerlesik
    return ozel_nesne(kelime, ek) or yerlesik


def nesne_adi(bolum, ad):
    """"say" ve "kapak_nesneler" içindeki ad: robotun kendi çizimi, bölüm tablosundaki kök ya da doğrudan emoji."""
    from .cizim import NESNELER
    if ad in NESNELER:            # kapakta/saymada da çizim önce: "yorgan" emojiye dönmesin
        return ad
    yerlesik = _bul(ad, NESNE_KOK)
    if yerlesik in NESNELER:
        return yerlesik
    return (bolum.get("nesneler") or {}).get(ad, ad)


def kelime_hareketi(kelime):
    return _bul(kelime, HAREKET_KOK)


def satir_firca_rengi(kelimeler_):
    """Satırdaki fırçanın rengi: "pembe fırçayı" -> "renk_pembe", yoksa None.

    Renk sözü, fırça sözünden en çok 2 kelime önce geçerse fırçaya aittir sayılır.
    """
    son = None
    for i, k in enumerate(kelimeler_):
        n = kelime_nesnesi(k)
        if n and n.startswith("renk_"):
            son = (i, n)
        elif n == "disfircasi" and son and i - son[0] <= 2:
            return son[1]
    return None


def renkli_firca(renk_nesne):
    """"renk_pembe" -> "disfircasi_pembe"; renk yoksa/eslenmiyorsa düz "disfircasi"."""
    if renk_nesne and renk_nesne.startswith("renk_"):
        return "disfircasi_" + renk_nesne[5:]
    return "disfircasi"


def ace_sozu(sarki):
    """ACE-Step'in beklediği köşeli parantezli söz biçimi."""
    ad = {"kita": "Verse", "nakarat": "Chorus", "kopru": "Bridge"}
    n, parca = 0, ["[Intro]"]
    for b in sarki["bolumler"]:
        n += b["tur"] == "kita"
        etiket = f"[Verse {n}]" if b["tur"] == "kita" else f"[{ad[b['tur']]}]"
        parca.append(etiket + "\n" + "\n".join(b["satirlar"]))
    parca.append("[Outro]")
    return "\n\n".join(parca)


_SAYI = "|".join(["bir buçuk", "iki buçuk", "üç buçuk", *list(SAYILAR)[:10]])
_SURE = re.compile(
    rf"(?:süre\w*\s*:?\s*)?(?<![\w.,])(?P<a>\d+(?:[.,]\d+)?|{_SAYI})(?:(?P<ara>\s*(?:-|–|/|ile|ila|veya|ya da|,)\s*|\s+)(?P<b>\d+(?:[.,]\d+)?|{_SAYI}))?"
    rf"\s*(?:dakika|dak|dk)\.?(?P<ek>\s*['’]?\s*l[ıi][kğ]\w*|\s+(?:olsun|sürsün|süreli|süren|uzunluğunda|video\w*)|(?=\s*(?:$|[.,;)\n])))?")


def sure_hedefi(metin):
    """Konuda ya da notta istenen video süresi: ([şarkıların en az, en çok toplam saniyesi], süresi çıkarılmış metin).

    "2-3 dk'lık", "2/3 dk lık", "3 dakika olsun" süre sayılır; "günde 2 dakika diş fırçala" konunun parçasıdır, sayılmaz.
    """
    for m in _SURE.finditer(kucuk(metin)):
        if m["ek"] is None and not m["b"] and not m[0].startswith("süre"):
            continue
        dk = [float(x.replace(",", ".")) if x[0].isdigit() else SAYILAR[x.split()[0]] + (0.5 if "buçuk" in x else 0) for x in (m["a"], m["b"]) if x]
        dk = sorted(min(10.0, max(1.0, d)) for d in dk)
        az, cok = (dk[0], dk[-1]) if dk[-1] - dk[0] >= 0.5 else (dk[0] - 0.4, dk[0] + 0.4)
        # Açılış ve kapanış 10,6 sn tutar; şarkının boş kuyruğu kesilince süre %8'e kadar kısalır.
        en_az = max(50, round((az * 60 - 10.6) / 0.92))
        return [en_az, max(en_az + 15, int(cok * 60 - 10.6))], re.sub(r"\(\s*\)|\s+", " ", metin[:m.start()] + metin[m.end():]).strip(" ,;-")
    return None, metin


def _oyun_denetle(s, sarki, bolum, o):
    """"ye:elma+muz": oyun adı tanınmalı, nesneler çizilebilmeli. Boş bırakılan satırın oyununu robot sözden bulur."""
    from .canlandir import OYUNLAR
    from .cizim import cizilir
    from . import oyunlar  # noqa: F401  (oyunları kaydeder)
    ad, _, ek = str(o or "").partition(":")
    if ad and ad != "dans" and ad not in OYUNLAR:
        s.append(f"{sarki}: bilinmeyen oyun '{ad}'")
    for n in filter(None, (x.strip() for x in ek.replace(",", "+").split("+"))):
        if not (cizilir(nesne_adi(bolum, n)) or kelime_nesnesi(n, bolum.get("nesneler"))):
            s.append(f"{sarki}: '{o}' içindeki '{n}' çizilemiyor")


def denetle(bolum):
    """Bölüm dosyasındaki sorunların listesi. Boşsa bölüm kullanılabilir."""
    from .cizim import KAHRAMAN, KARAKTERLER, cizilir
    from .sahneler import SAHNELER

    s = []
    for alan in ("kimlik", "baslik", "kapak_yazi", "aciklama", "sarkilar"):
        if not bolum.get(alan):
            s.append(f"'{alan}' eksik")
    if s:
        return s
    if len(bolum["baslik"]) > 55:
        s.append("baslik 55 karakterden uzun")
    if len(bolum.get("kanca") or "") > 55:
        s.append("kanca 55 karakterden uzun")
    if len([k for k in bolum["kapak_yazi"].split() if not k.isdigit()]) > 3:
        s.append("kapak_yazi en fazla 3 kelime olmalı")
    for kok, em in (bolum.get("nesneler") or {}).items():
        if len(kok.strip("= ")) < 2:
            s.append(f"nesneler: '{kok}' kökü çok kısa")
        if not cizilir(em):
            s.append(f"nesneler: '{kok}' için '{em}' çizilemiyor, tek parça ve yaygın bir emoji kullan")
    for ad in bolum.get("kapak_nesneler") or []:
        if not cizilir(nesne_adi(bolum, ad)):
            s.append(f"kapak_nesneler: bilinmeyen nesne {ad}")
    hedef, toplam = bolum.get("hedef"), sum(q.get("sure", 0) for q in bolum["sarkilar"])
    if not (1 if hedef else 3) <= len(bolum["sarkilar"]) <= 6:
        s.append("en fazla 6 şarkı olmalı" if hedef else "3-6 şarkı olmalı")
    if hedef and not hedef[0] <= toplam <= hedef[1]:
        s.append(f"şarkıların \"sure\" toplamı {hedef[0]}-{hedef[1]} saniye olmalı, şimdi {toplam}: şarkı ya da kıta {'ekle' if toplam < hedef[0] else 'çıkar'}")
    elif not hedef and toplam < 325:
        s.append("şarkıların toplam süresi en az 325 saniye olmalı (video 5 dakikayı geçsin): şarkı ya da kıta ekle")
    for i, q in enumerate(bolum["sarkilar"], 1):
        ad = f"{i}. şarkı"
        for alan in ("ad", "bpm", "ton", "sure", "tarz", "bas", "ekip", "bolumler"):
            if alan not in q:
                s.append(f"{ad}: '{alan}' eksik")
        if any(x.startswith(ad) for x in s):
            continue
        if not 60 <= q["bpm"] <= 140:
            s.append(f"{ad}: bpm 60-140 olmalı")
        if not 50 <= q["sure"] <= 150:
            s.append(f"{ad}: sure 50-150 saniye olmalı")
        for k in [q["bas"], *q["ekip"]]:
            if k not in KARAKTERLER:
                s.append(f"{ad}: bilinmeyen karakter {k}")
        if KAHRAMAN not in (q["bas"], *q["ekip"]):
            s.append(f"{ad}: {KAHRAMAN} sahnede değil, 'bas' ya da 'ekip' içine ekle")
        if q.get("say") and not cizilir(nesne_adi(bolum, q["say"])):
            s.append(f"{ad}: bilinmeyen sayma nesnesi {q['say']}")
        satirlar = 0
        for b in q["bolumler"]:
            if b.get("tur") not in ("kita", "nakarat", "kopru"):
                s.append(f"{ad}: bilinmeyen bölüm türü {b.get('tur')}")
            if b.get("sahne") not in SAHNELER:
                s.append(f"{ad}: bilinmeyen sahne {b.get('sahne')}")
            oy = b.get("oyunlar") or []
            if oy and len(oy) != len(b.get("satirlar", [])):
                s.append(f"{ad}: 'oyunlar' satır sayısıyla aynı olmalı ({len(b.get('satirlar', []))}), şimdi {len(oy)}")
            for o in oy:
                _oyun_denetle(s, ad, bolum, o)
            for satir in b.get("satirlar", []):
                satirlar += 1
                h = sum(len(hecele(k)) for k in kelimeler(satir))
                if not 3 <= h <= 12:
                    s.append(f"{ad}: '{satir}' {h} hece (3-12 olmalı)")
                for k in kelimeler(satir):
                    d = re.sub(r"[^a-zçğıöşü]", "", kucuk(k))
                    if any(d == y or (len(y) > 4 and d.startswith(y)) for y in YASAK):
                        s.append(f"{ad}: uygunsuz kelime '{k}'")
        for o in q.get("ara") or []:
            _oyun_denetle(s, ad, bolum, o)
        if satirlar < 8:
            s.append(f"{ad}: en az 8 satır söz olmalı")
        # Şarkıya sığacak kadar süre var mı? Giriş 12 sn, satır başına kabaca 8 vuruş.
        gerek = 12 + satirlar * 8 * 60 / q["bpm"]
        if q["sure"] < gerek - 0.5:
            s.append(f"{ad}: {satirlar} satır için {q['sure']} sn kısa, en az {round(gerek)} sn olmalı")
    return s


def oku(yol):
    return json.loads(Path(yol).read_text(encoding="utf-8"))
