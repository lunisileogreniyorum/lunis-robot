"""Şarkı sözleri: okuma, doğrulama, heceleme ve söz -> görsel/hareket eşlemesi."""
import hashlib
import json
import math
import re
import unicodedata
from pathlib import Path

UNLU = "aeıioöuüâîû"
AGIZ = {"a": "a", "â": "a", "e": "e", "ı": "i", "i": "i", "î": "i", "o": "o", "ö": "o", "u": "u", "ü": "u", "û": "u"}
SAYILAR = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10}
VARSAYILAN_SURE = [124, 174]   # konu süre yazmasa da video ~2-3 dakika: şarkıların "sure" toplamı aralığı (sn)
# Video üst sınırı: denetle_video.SURE_MAX (185 sn) ile aynı olmalı. Açılış/kapanış ve
# başlık kartı videoya ~15 sn ekler; 174 sn şarkı + 15 sn = 189 sn kapıdan düşüyordu.
VIDEO_SURE_UST = 185
KART_PAYI = 17                                  # ölçülen ~15 sn + emniyet payı
SURE_TAVANI = VIDEO_SURE_UST - KART_PAYI        # şarkı "sure" toplamının üst sınırı (168 sn)
TUR_KELIME = {"köpek": "kopek", "kedi": "kedi", "eşek": "esek", "tavuk": "tavuk", "koyun": "koyun",
              "inek": "inek", "ördek": "ordek", "kurbağa": "kurbaga", "ayı": "ayi", "tavşan": "tavsan", "sincap": "sincap"}  # anahtarlar _duz biçiminde, değerler KARAKTERLER tür adları

# (nesne, kökler) -- "=" ile başlayan kök yalnızca tam kelimeyle eşleşir ("sarı" var, "sarıldı" yok).
NESNE_KOK = [
    ("bas_ayi", "=ayı =ayıcık =ayılar"),
    ("bas_sincap", "=sincap =sincabı =sincaplar"), ("ekmek", "ekmek ekmeğ"), ("findik", "fındık"), ("ot", "=otu =otları =otunu =otlar"), ("ay", "=ay =aydede =ay'a"), ("gunes", "güneş"), ("yildiz", "yıldız"), ("bulut", "bulut"),
    ("cicek", "çiçe"), ("kalp", "kalp kalb sevgi"), ("elma", "elma"), ("portakal", "portakal"), ("muz", "=muz =muzlar =muzu"),
    ("cilek", "çile"), ("havuc", "havu"), ("karpuz", "karpuz"), ("balon", "=balon =balonlar =balonum =balonu"),
    ("top", "=top =topu =topum =toplar"), ("araba", "araba"), ("otobus", "otobüs"), ("tren", "tren"), ("ucak", "uçak uçağ"),
    ("gemi", "gemi"), ("balik", "balı"), ("kus", "=kuş =kuşlar =kuşu =kuşum"), ("kelebek", "kelebe"), ("ari", "=arı =arılar =arıcık"),
    ("sepet", "sepet"), ("disfircasi", "fırça"), ("macun", "macun"), ("kopuk", "köpü baloncu"), ("sabun", "sabun"), ("havlu", "havlu"), ("mikrop", "mikro"), ("camur", "çamur"),
    ("damla", "=su =suyla =suyu =sular damla"), ("kitap", "kitap kitab"), ("pasta", "pasta"), ("yastik", "yastı"), ("yatak", "yatak"), ("yorgan", "yorgan"), ("carsaf", "çarşa"),
    ("corap", "çorap çorab"), ("ayakkabi", "ayakkab"), ("priz", "priz"), ("stetoskop", "stetoskop"), ("fener", "fener"), ("daire", "daire"),
    ("kare", "=kare =kareyi =karede =kareden kareler"), ("ucgen", "üçgen"), ("dikdortgen", "dikdörtgen"), ("geridonusum", "dönüşüm"),
    ("lazimlik", "lazımlık lazımlığ"), ("mendil", "mendil"), ("tabak", "tabak tabağ"), ("bardak", "bardak bardağ"), ("dondurma", "dondurma"), ("suluk", "sulama suluk suluğ"),
    ("gokkusagi", "gökkuşa"), ("kardanadam", "kardan"), ("kar", "=kar =karlar"), ("semsiye", "şemsiye yağmur"),
    # Yılbaşı özel nesneleri: sözden de bulunur (32-yilbasi-sarkisi).
    ("noelbaba", "noel =noelbaba"), ("yilbasi_agaci", "yılbaşı yilbasi yılbaşını"), ("kartopu", "kartopu"),
    ("kizak", "kızak kızağ kizak"),
    ("agac", "ağa"), ("ev", "=ev =evim =evimiz =evde =eve"), ("sut", "=süt =sütü =sütüm =sütler"), ("davul", "davul"),
    # Emniyet kemeri seti: "kemer" sarı kurdela değil, çapraz kayış + metal tokadır.
    ("kemer", "=kemer kemeri kemerini kemerler kemerde kemerle kemerimizi emniyet"),
    ("kemer_tokasi", "toka tokası tokayı tokada tokanın toka klik kliği"),
    ("cocuk_koltugu", "koltuk koltuğ koltukta koltuğa koltuklar koltuğu"),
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
    ("fircala", "fırçala dişle dişini"), ("zipla", "zıp hop"), ("kaldir", "kaldır yukarı uzan havaya"), ("sallan", "sağa sola salla"),
    ("alkis", "çırp alkış şap"), ("uyu", "uyu uyku yastı ninni rüya =gözünü"), ("yika", "yıka çalkala ovala durula sabunla sil"), ("don", "=dön döne döner dönü döndü"),
    ("kos", "koş yürü"), ("uc", "uçu uçar uçal"), ("saril", "sarıl kucak paylaş"), ("elsalla", "günaydın merhaba hoşça selam görüş"),
    ("mutlu", "gül mutlu neşe"),
]
KARAKTER_ADI = {"lunis": "Luniş", "boncuk": "Boncuk", "tonton": "Tonton", "vakvak": "Vakvak", "karamel": "Karamel", "bulut": "Bulut", "minnos": "Minnoş", "zipzip": "Zıpzıp", "sincap": "Sincap"}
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


def karakter_adi(kelime):
    """Kelimenin bir karakterin görünen adı olup olmadığını döndürür.

    ``Bulut`` gibi bir özel ad, sıradan ``bulut`` nesnesiyle karıştırılmaz;
    ``Sincap`` gibi tür ve karakter adı aynıysa hayvan kaydı korunur.
    """
    ham = str(kelime or "").strip(".,!?;:\"'“”")
    if not ham[:1].isupper():
        return None
    for ad, gosterim in KARAKTER_ADI.items():
        if yalin(ham) == yalin(gosterim):
            return ad
    return None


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


# ``_bul`` yerleşik kökleri önek olarak da kabul eder; bu, isim eklerini
# yakalamak için gereklidir. Ancak bazı fiil/sıfat kökleri aynı öneki paylaşır:
# ``fırçala`` -> fırça, ``dairesel`` -> daire, ``köpürsün`` -> köpük gibi.
# Bu sözcükler nesne değil eylem/niteliktir; popup ve oyun nesnesine dönmez.
_NESNE_OLMAYAN_ONEKLERI = ("fircal", "dairesel", "kopursun", "kopur", "kopuklu", "yesillik")


def _nesne_olmayan(kelime):
    return any(yalin(kelime).startswith(kok) for kok in _NESNE_OLMAYAN_ONEKLERI)


def ozel_nesne(kelime, ek):
    """Bölümün kendi "nesneler" tablosu: kelime kökü -> emoji.

    Bölümlere özgü ASCII kökler (``ayicik``, ``firca``) Türkçe ekli
    biçimlerle de eşleşir; böylece metin ve açık oyun kaydı aynı nesneye
    farklı emoji anahtarları üretmez. Açık bölüm kaydı fiil olsa bile
    yerleşik nesne öneki onu nesne yapmaz.
    """
    if _nesne_olmayan(kelime):
        return None
    k = _duz(kelime)
    k_yalin = yalin(kelime)
    for kok, em in sorted((ek or {}).items(), key=lambda x: -len(x[0])):
        kok = kucuk(kok).strip("= ")
        kok_yalin = yalin(kok).lstrip("=")
        if len(kok_yalin) > 3 and k_yalin.startswith(kok_yalin):
            return em
        if k.startswith(kok) and (len(kok) > 3 or _ISIM_EKI.fullmatch(k[len(kok):])):
            return em
    return None


# Sayı sözcüğünden sonra sayılan şeyin kendisi (elma) veya sayılabilir bir
# birim (tane, dakika, kez...) gerekir. ``Bir sonraki videoda`` ifadesindeki
# "bir" article/sıfat; sayma rozeti değildir.
_SAYI_BIRIMLERI = (
    "tane", "adet", "dakika", "saniye", "kez", "dost", "yavru", "kavanoz",
    "çizgi", "renk", "kol", "gün", "hafta", "ay", "yıl", "parça", "tanesi",
)
_SAYI_REDDET = {"sonraki", "sonra", "video", "videoda", "videonun", "aciklama", "açıklanan"}
_SAYI_SIFATLARI = {
    "buyuk", "kucuk", "taze", "guzel", "tatli", "yeni", "yepyeni", "eski",
    "kirmizi", "mavi", "sari", "yesil", "turuncu", "mor", "pembe", "beyaz",
    "siyah", "kahverengi", "gri",
}


def _sayi_birim_mi(kelime):
    k = yalin(kelime)
    return any(k.startswith(yalin(birim)) for birim in _SAYI_BIRIMLERI)


def sayi_oku(kel, j, ek=None):
    """j. kelime bir sayıysa ``(sayı, nesne, nesne_indeksi)`` döndürür.

    Sayı tek başına yeterli değildir. ``Üç elma`` nesnesiyle, ``iki kez``
    sayılabilir bir birimle, ``Bir iki üç`` ise açık sayma dizisiyle geçer.
    ``Bir sonraki videoda``, ``Vakvak yedi`` ve soyut ``bir renk doğar``
    ifadeleri sayı popup'ı üretmez. Birim yalnızca sayıyı bağlamlandırır;
    kendisi rastgele bir nesne anahtarı olarak geri verilmez.
    """
    oku = lambda k: SAYILAR.get(kucuk(str(k)).strip(".,!?;:'’\""))
    n = oku(kel[j])
    if not n:
        return None

    # Ardışık sayılar açık bir sayma dizisidir. Dizinin ardından gelen fiil
    # ("Bir iki üç sayalım") bu kanıtı bozmaz.
    i = j + 1
    while i < len(kel) and oku(kel[i]):
        i += 1
    ardisik_sayi = i > j + 1
    if ardisik_sayi:
        return n, None, None
    if i >= len(kel):
        return None

    # Tek sayı için sayılan nesneye/birime kadar sınırlı bir pencere
    # bakılır; renk ve nicelik sıfatları atlanabilir.
    ad, ad_indeks = None, None
    birim_gorus = False
    for k in range(i, min(len(kel), i + 3)):
        ham = kel[k]
        düz = _duz(ham)
        sade = yalin(ham)
        if sade in {yalin(x) for x in _SAYI_REDDET} or düz in _SAYI_REDDET:
            return None
        nesne = kelime_nesnesi(ham, ek)
        if nesne and not nesne.startswith("renk_"):
            ad, ad_indeks = nesne, k
            break
        # Soyut ``renk`` bir sayılabilir birim değildir; ``bir renk
        # doğar`` ifadesindeki belirsiz artikel gibi kullanılır.
        if sade == "renk":
            return None
        if _sayi_birim_mi(ham):
            birim_gorus = True
            # ``tane/adet`` sayılan nesneyi sonra alabilir; ``kez``,
            # ``kavanoz``, ``çizgi`` gibi birimler ise tek başına yeterlidir.
            if sade in {"tane", "adet", "tanesi"} and k + 1 < len(kel):
                sonraki = kelime_nesnesi(kel[k + 1], ek)
                if sonraki and not sonraki.startswith("renk_"):
                    ad, ad_indeks = sonraki, k + 1
            break
        if sade in _SAYI_SIFATLARI or (nesne and nesne.startswith("renk_")):
            continue
        return None

    # Birim görüldü ama nesne bulunamadıysa sayı yine geçerlidir. Nesne
    # görüldüyse de birim şartı aranmaz; ``üç elma`` doğrudan geçerlidir.
    if ad is None and not birim_gorus:
        return None
    return n, ad, ad_indeks


# Kış temasında yaz nesneleri sahneye girmez; "top" kar topuna döner.
KIS_NESNE_DEGIS = {"top": "kartopu"}
KIS_YASAK_NESNE = {"gunes", "semsiye", "dondurma", "elma", "cicek", "gokkusagi", "yagmur", "deniz"}


def _kis_nesnesi(ad):
    """Kış kilidinde nesneyi yaz nesnesinden kış nesnesine çevirir (yoksa None)."""
    if not ad:
        return ad
    if ad in KIS_NESNE_DEGIS:
        return KIS_NESNE_DEGIS[ad]
    return None if ad in KIS_YASAK_NESNE else ad


def kelime_nesnesi(kelime, ek=None, mevsim=""):
    from .cizim import NESNELER
    ek = ek or {}
    yerlesik = None if _nesne_olmayan(kelime) else _bul(kelime, NESNE_KOK)
    ozel = ozel_nesne(kelime, ek)
    if mevsim == "kis":
        yerlesik, ozel = _kis_nesnesi(yerlesik), _kis_nesnesi(ozel)
    if yerlesik in NESNELER:      # robotun kendi çizimi var: bölümün emoji tablosu onu ezmesin (yorgan, uyuyan insan değildir)
        # Karakter başı yerine bölümün açıkça tanımladığı oyuncak/boya
        # fırçası kullanılıyorsa özel kayıt korunur. Diğer yerleşik nesneler
        # (ör. yorgan) bölüm emoji tablosunun altına ezilmez.
        boya_baglami = any(k in ek for k in ("boya", "renk", "tuval", "kase"))
        if ozel and (yerlesik.startswith("bas_") or (yerlesik == "disfircasi" and boya_baglami)):
            return ozel
        return yerlesik
    return ozel or yerlesik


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


def dis_baglam(kelimeler_):
    """Satırda diş fırçalama bağlamı var mı (diş/macun/ağız/köpük sözü)? Boya fırçasını diş fırçasından ayırır."""
    return any(_duz(w).startswith(("diş", "macun", "ağız", "köpük", "köpür")) for w in kelimeler_)


def satir_firca_rengi(kelimeler_):
    """Satırdaki fırçanın rengi: "pembe fırçayı" -> "renk_pembe", yoksa None.

    Renk sözü, fırça sözünden en çok 2 kelime önce geçerse fırçaya aittir sayılır.
    Diş bağlamı yoksa fırça boya fırçası sayılır; rengi diş fırçasına işlenmez.
    """
    if not dis_baglam(kelimeler_):
        return None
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


def firca_nesnesi(kelimeler_, dis_konu=False):
    """Satırdaki fırçanın çizim nesnesi: diş bağlamında (ya da diş konusunda) diş fırçası, yoksa boya fırçası.

    İki fırça da satırdaki renkle boyanır (disfircasi_pembe / boya_fircasi_kirmizi gibi).
    """
    if dis_konu or dis_baglam(kelimeler_):
        return renkli_firca(satir_firca_rengi(kelimeler_))
    for k in kelimeler_:
        n = kelime_nesnesi(k)
        if n and n.startswith("renk_"):
            return "boya_fircasi_" + n[5:]
    return "boya_fircasi"


def firca_koku(key):
    """Fırça anahtarını ``(temel, renk)`` biçiminde ayırır."""
    if not key:
        return None, None
    for kök in ("disfircasi", "boya_fircasi"):
        if key == kök:
            return kök, ""
        if key.startswith(kök + "_"):
            return kök, key[len(kök) + 1:]
    return None, None


def kanonik_nesne_listesi(keys):
    """Nesne listesini tekil ve fırça temel/varyant çiftleri kanonik yapar.

    ``disfircasi`` ile ``disfircasi_pembe`` aynı nesnenin temel ve renkli
    kaydıdır; ikisi birlikte listeye giremez. Boya fırçasıyla diş fırçası
    ise farklı kökler olduğu için ayrıştırılır. Sıra ve diğer nesneler korunur.
    """
    keys = list(dict.fromkeys(k for k in keys if k))
    gruplar = {}
    for key in keys:
        kök, _ = firca_koku(key)
        if kök:
            gruplar.setdefault(kök, []).append(key)
    out, görülen = [], set()
    for key in keys:
        kök, _ = firca_koku(key)
        if not kök:
            if key not in out:
                out.append(key)
            continue
        if kök in görülen:
            continue
        görülen.add(kök)
        varyantlar = [k for k in gruplar[kök] if k != kök]
        out.extend(varyantlar or [kök])
    return out


# Telaffuz sözlüğü: ses motoruna (ACE) giden metinde özel isimlerin fonetik hâli.
# Ekrandaki altyazı orijinal metinden (hizalama) geldiği için "Luniş" aynen kalır;
# sese giden metinde "ş" sesi İngilizce fonetikte "sh" ile doğru okunur.
PRONUNCIATION_DICT = {
    "Luniş ile": "Lunish, ile",      # virgül: "ile" edatını net, ayrı okutur (uzun anahtar önce)
    "Luniş": "Lunish",              # "ş" sesi "sh" ile net okunur
    "Tonton": "Ton ton",            # iki hece ayrı ayrı duyulsun, yutulmasın
    "Zıpzıp": "Zıp zıp",
    "Boncuk": "Bon cuk",
    "Karamel": "Ka ra mel",
    "Vakvak": "Vak vak",
    "Minnoş": "Min noş",
}

# ACE/TTS için hece ve nefes düzeltmeleri. Bu metin yalnız ses girdisidir;
# altyazı ve hizalama her zaman orijinal satırları kullanır. Harf sıralaması
# değiştirilmez, böylece Whisper hizalaması da korunur.
PRONUNCIATION_FIXES = {
    "bir sonraki macerada": "bir, sonraki, macera da",
    "sonraki macerada": "sonraki, macera da",
    "alalım": "a la lım",
    "alıyoruz": "a lı yo ruz",
    "sararır": "sa ra rır",
    "sararıyor": "sa ra rı yor",
    "görüşürüz": "gö rü şü rüz",
    "hoşça kal": "hoş ça kal",
    # İkileme ve tekrarlar: araya kısa duraklama (virgül) girsin, hece yutulmasın.
    "tık tık tık": "tık, tık, tık",
    "tık tık": "tık, tık",
    "tek tek": "tek, tek",
    "üst üste": "üst, üste",
    "yavaş yavaş": "yavaş, yavaş",
    "pırıl pırıl": "pırıl, pırıl",
    "renk renk": "renk, renk",
    # Etkileşimli görevlerde ritmik kelimeler: TTS heceleri yutmasın diye
    # virgül/duraklama ses girdisinde açıkça kalır; ekran metni değişmez.
    "kır-mı-zı": "kır, mı, zı",
    "kır mı zı": "kır, mı, zı",
    "kırmızı": "kır, mı, zı",
    "bir... iki... üç": "bir, ... iki, ... üç, ...",
    "bir iki üç": "bir, iki, üç",
    # Son hecesi yutulan kısa fiiller: şarkıda "yürür" -> "yür" duyuluyordu.
    # Heceleri ayırmak (boşluk) son heceyi net söyletir; ekrandaki söz değişmez.
    "yürür": "yü rür",
    "yürüdü": "yü rü dü",
    "yürüdük": "yü rü dük",
    "yürüyor": "yü rü yor",
    "yürüyelim": "yü rü ye lim",
    "yürüyüş": "yü rü yüş",
    "yürürken": "yü rür ken",
}


def anahtar_kelime_telaffuzlari(bolum):
    """Yeni planın TTS girdisi için açık, geri döndürülebilir ses sözlüğü.

    Karakter adları kanonik ekran yazımından ayrı ses biçimleriyle kilitlenir.
    Konu/başlık/kanca kelimeleri de hecelenir; harf sırası değiştirilmez.
    Eski planlarda bu sözlük yoktur ve ``tts_metni_duzenle`` varsayılan davranışını
    aynen korur.
    """
    from .video_kurallari import KARAKTER_AD_KILIDI, _DUR_KELIMELERI, _metin_parcalari

    bolum = bolum or {}
    metin = _metin_parcalari(bolum)
    out = {}
    for ad, sesli in KARAKTER_AD_KILIDI.items():
        if ad == "Luniş" or re.search(rf"(?<![\w]){re.escape(ad)}(?![\w])", metin):
            out[ad] = sesli
    dur = {yalin(k) for k in _DUR_KELIMELERI}
    karakter_normal = {yalin(ad) for ad in KARAKTER_AD_KILIDI}
    fixler = {yalin(k) for k in PRONUNCIATION_FIXES}
    for kelime in kelimeler(metin):
        temiz = kelime.strip(".,!?;:\"'“”()[]")
        normal = yalin(temiz)
        if (len(normal) < 3 or normal in dur or normal in karakter_normal or normal in fixler
                or not re.fullmatch(r"[^\W\d_]+", temiz, flags=re.UNICODE)):
            continue
        parcalar = hecele(temiz)
        if len(parcalar) < 2:
            continue
        kilit = "-".join(parcalar)
        # Heceleme yalnız ses girdisini biçimlendirir; harf sırası/karakter
        # içeriği değişmemeli. Aksi bir override sessizce uygulanmaz.
        if kilit and yalin(kilit) == normal:
            out[temiz] = kilit
    return out


# Kısa alias: çağrı yapan modüller için okunabilir ad.
anahtar_kelime_telaffuz = anahtar_kelime_telaffuzlari


def nefes_payi(metin):
    """Satır sonuna kısa nefes payı ekler; son heceler yutulmasın.

    Yalnız ses (ACE/TTS) girdisine uygulanır: ekrandaki altyazı ve hizalama
    her zaman orijinal satırı kullanır. Satır zaten noktalama ile bitiyorsa
    dokunulmaz; soru satırı kendi bekleme penceresini kullanır.
    """
    s = str(metin or "").rstrip()
    if not s or s[-1] in ",;:!?.":
        return s
    return s + ","


def tts_metni_duzenle(metin, anahtar_kelimeler=None):
    """Hece/vurgu, ritmik duraklama ve isteğe bağlı kalıcı telaffuz kilidi.

    ``anahtar_kelimeler`` yalnız yeni üretim planlarında verilir. Varsayılan
    çağrıda eski planların TTS çıktısı değişmez; altyazı her zaman orijinal
    satırı kullanır.
    """
    s = str(metin or "")
    if anahtar_kelimeler:
        for dogru, sesli in sorted(anahtar_kelimeler.items(), key=lambda kv: -len(kv[0])):
            if not dogru or not sesli:
                continue
            # Karakter adlarında "Luniş" -> "Lunish" gibi bilinçli bir
            # telaffuz farkı vardır; diğer kelimelerde harf değişikliği kabul
            # edilmez. Boşluk/hece ayrımı ise yalin karşılaştırmasıyla korunur.
            if yalin(dogru) != yalin(sesli) and str(dogru) not in KARAKTER_ADI.values():
                continue
            s = re.sub(rf"(?<![\w']){re.escape(str(dogru))}(?![\w'])", str(sesli), s, flags=re.IGNORECASE)
    for dogru, sesli in sorted(PRONUNCIATION_FIXES.items(), key=lambda kv: -len(kv[0])):
        s = re.sub(rf"(?<![\w']){re.escape(dogru)}(?![\w'])", sesli, s, flags=re.IGNORECASE)
    # Esnek boşluk/tire varyantlarını da aynı kanonik ses biçimine getir.
    s = re.sub(r"\bkır[\s-]+mı[\s-]+zı\b", "kır, mı, zı", s, flags=re.IGNORECASE)
    s = re.sub(r"\bbir\s*\.\.\.\s*iki\s*\.\.\.\s*üç\b", "bir, ... iki, ... üç, ...", s, flags=re.IGNORECASE)
    s = re.sub(r"\bbir\s+iki\s+üç\b", "bir, iki, üç", s, flags=re.IGNORECASE)
    s = re.sub(r"(?<!,)\s+(?=sonra\s)", ", ", s, flags=re.IGNORECASE)
    s = re.sub(r"(?<!,)\s+(?=sonraki\s)", ", ", s, flags=re.IGNORECASE)
    return s


_HECE_ISTISNA = {"dede", "baba", "nine", "bebe", "mama", "papa", "kaka", "tete", "lala", "nene"}


def _telaffuz(metin):
    """Seslendirme metnini telaffuz sözlüğünden geçirir (ekrana basılan metin değişmez)."""
    import re as _re
    s = str(metin or "")
    for dogru, sesli in sorted(PRONUNCIATION_DICT.items(), key=lambda kv: -len(kv[0])):
        s = _re.sub(_re.escape(dogru), sesli, s, flags=_re.IGNORECASE)
    return s


def text_sanitizer(metin):
    """ACE girdisindeki kelime tekrarları ve bozuk heceleri temizler (sese giden metin).

    - Ardışık aynı kelime tekrarı teklenir ("ve ve" -> "ve").
    - Kelime içi ardışık hece tekrarı teklenir ("nereyeye" -> "nereye");
      meşru tekrarlı kelimeler (dede, baba...) istisnadır, dokunulmaz.
    Ekrandaki yazı değişmez; bu filtre yalnızca ACE girdisine uygulanır.
    """
    import re as _re
    s = str(metin or "")
    # Karakter adlarının bilinçli hece ayrımı ("Ton ton", "Vak vak")
    # ardışık kelime tekrarı değildir; sanitizer bunları tek kelimeye indirgememeli.
    korunan_tekrarlar = {
        _re.sub(r"\s+", " ", kucuk(deger).strip())
        for deger in PRONUNCIATION_DICT.values()
    }

    def _tekrar(m):
        if _re.sub(r"\s+", " ", kucuk(m.group(0)).strip()) in korunan_tekrarlar:
            return m.group(0)
        return m.group(1)

    s = _re.sub(r"\b(\w+)( \1\b)+", _tekrar, s, flags=_re.IGNORECASE)

    def _duzelt(m):
        w = m.group(0)
        if yalin(w) in _HECE_ISTISNA:
            return w
        for boy in (3, 2):
            i = 0
            while i + 2 * boy <= len(w):
                if w[i:i + boy].lower() == w[i + boy:i + 2 * boy].lower():
                    w = w[:i + boy] + w[i + 2 * boy:]
                else:
                    i += 1
        return w

    return _re.sub(r"[A-Za-zÇĞİÖŞÜçğıöşü]+", _duzelt, s)


def ace_sozu(sarki, anons_ayri=False):
    """ACE-Step'in beklediği köşeli parantezli söz biçimi. "giris" bölümü [Intro], "veda" bölümü [Outro] olur.

    anons_ayri: giriş/veda anonslarını klon ses (kendi sesin) söyleyecekse o bölümler şarkıya hiç girmez.
    """
    ad = {"kita": "Verse", "nakarat": "Chorus", "kopru": "Bridge"}
    n, parca, girisli, vedali = 0, [], False, False
    for b in sarki["bolumler"]:
        if anons_ayri and b["tur"] in ("giris", "veda"):
            continue
        n += b["tur"] == "kita"
        girisli |= b["tur"] == "giris"
        vedali |= b["tur"] == "veda"
        etiket = "[Intro]" if b["tur"] == "giris" else "[Outro]" if b["tur"] == "veda" else f"[Verse {n}]" if b["tur"] == "kita" else f"[{ad[b['tur']]}]"
        satirlar_ses = []
        from .etkilesim import SORU, tur as _etkilesim_tur
        for _li, _satir in enumerate(b["satirlar"]):
            satirlar_ses.append(text_sanitizer(tts_metni_duzenle(
            _telaffuz(nefes_payi(_satir)),
            anahtar_kelimeler=sarki.get("anahtar_kelime_telaffuz"),
        )))
            if "?" in _satir:
                # Eski Q3 penceresi 2.5 sn; işaretli etkileşimli görevde motor
                # üç boş satırla 3 sn'lik düşünme aralığına yaklaşır. Gerçek
                # süre daha sonra WAV üzerinde soru_pause_uygula ile kesinlenir.
                bosluk = 3 if _etkilesim_tur(b, _li) == SORU else 2
                satirlar_ses.extend([""] * bosluk)
        parca.append(etiket + "\n" + "\n".join(satirlar_ses))
    if not girisli and not anons_ayri:
        parca.insert(0, "[Intro]")
    if not vedali and not anons_ayri:
        parca.append("[Outro]")
    return "\n\n".join(parca)


# Soru-cevap bloğu kaldırıldı: şarkıda cevap bekleyen soru (2.5 sn sessizlik) ve
# kalıp övgü cevabı ("Evet! Harikasın!") artık istenmiyor. Eski planlar da
# otomatik sadeleşsin diye soru işareti kaldırılır, baştaki övgü atılır.
SORU_CEVAP_KALIPLARI = ("evet", "aferin", "harikasin", "harika", "bravo", "super", "dogru", "yasasin")


def _ovgu_basini_sil(satir):
    """Satır başındaki kalıp övgüyü ("Evet!", "Aferin,") atar; kısa saf övgü satırına dokunmaz."""
    s = str(satir or "")
    m = re.match(r"^\s*(" + "|".join(SORU_CEVAP_KALIPLARI) + r")\s*[!,.]\s*", s, re.IGNORECASE)
    if m and len(s) - m.end() >= 12:
        kalan = s[m.end():].strip()
        return kalan[:1].upper() + kalan[1:]
    return s


def sorucevap_sadelestir(bolum):
    """Eski soru-cevap bloklarını sadeleştirir; yeni görevleri korur.

    Eski (işaretsiz) bölümlerde davranış değişmez: ``?`` ve kalıp övgü başı
    temizlenir. ``etkilesim_formati`` bölümünde ise ``etkilesim`` dizisindeki
    ``soru/cevap/tekrar/hareket/kapanis`` satırları korunur; böylece 3 sn'lik
    etkileşimli görev, eski 2.5 sn Q3 penceresinden ayrı metadata ile yaşar.
    """
    from .etkilesim import formatli_mi, normalize_bolum, tur

    if formatli_mi(bolum):
        normalize_bolum(bolum)
    degisen = 0
    for q in bolum.get("sarkilar") or []:
        for x in q.get("bolumler") or []:
            if x.get("tur") in ("giris", "veda"):
                continue
            yeni = []
            for li, satir in enumerate(x.get("satirlar") or []):
                isaret = tur(x, li)
                if isaret in {"soru", "cevap", "tekrar", "hareket", "kapanis"}:
                    t = re.sub(r"\s{2,}", " ", str(satir)).strip()
                    if isaret == "soru" and "?" not in t:
                        t = t.rstrip(" .!,") + "?"
                else:
                    t = _ovgu_basini_sil(satir).replace("?", "").replace(" !", "!").strip()
                    t = re.sub(r"\s{2,}", " ", t)
                if t != satir:
                    degisen += 1
                yeni.append(t)
            x["satirlar"] = yeni
    return degisen


GIRIS_SATIR = "Luniş ile Öğreniyorum."     # marka satırı: giriş bölümünün ikinci satırı (selamlama ile konu arasinda)
VEDA_SATIRLARI = [                         # videonun sonundaki veda: kısa ve net söylenen satırlar; son satır hep aynı tek kapanış
    ["Görüşmek üzere canım arkadaşım.", "Bir sonraki videoda görüşelim.", "Hoşça kal!"],
    ["Kendine iyi bak tatlı arkadaşım.", "Yeni videoda buluşalım.", "Hoşça kal!"],
    ["Seni özleyeceğim arkadaşım.", "Bir sonraki macerada görüşürüz.", "Hoşça kal!"],
]
ETKILESIM_VEDA_SATIRLARI = [               # yeni format: kapanışta tekrar izleme çağrısı
    ["Tekrar izlemek için buradayız!", "Bir... İki... Üç, birlikte söyleyelim!", "Hoşça kal!"],
]


def _hece_say(satir):
    return sum(len(hecele(k)) for k in kelimeler(satir))


def _konu_satiri(bolum):
    """Girişin ikinci satırı: konuyu söyleyen kısa cümle ("Bugün diş fırçalama!")."""
    adaylar = [sure_hedefi(bolum.get("konu") or "")[1]]
    baslik = kucuk((bolum.get("baslik") or "").split(":")[0].strip())
    baslik = re.sub(r"^\S+['’](nın|nin|nun|nün|ın|in|un|ün)\s*", "", baslik)
    baslik = re.sub(r"^luniş\s+(ile|ve)\s+", "", baslik)
    baslik = re.sub(r"\s+şarkısı$", "", baslik).strip()
    adaylar.append(baslik)
    if bolum.get("sarkilar"):
        adaylar.append(bolum["sarkilar"][0].get("ad") or "")
    for x in adaylar:
        x = re.sub(r"\s+", " ", kucuk(x or "")).strip(" .!?,")
        x = re.sub(r"^luniş\s+(ile|ve)\s+", "", x)
        if not x or "luniş" in x or x.startswith("günaydın") or any(c.isdigit() for c in x) or x.startswith("bir ") or len(x) > 34 or len(x.split()) > 5:
            continue
        sarki = [f"{x} zamanı.", f"Bugün {x}."] if len(x.split()) < 3 else [f"Bugün {x}.", f"{x} zamanı."]
        for satir in sarki:
            if 3 <= _hece_say(satir) <= 12:
                return {"i": "İ", "ı": "I"}.get(satir[0], satir[0].upper()) + satir[1:]
    return "Bugün çok eğleneceğiz."


def giris_veda_ekle(bolum):
    """Videoya sesli açılış ve kapanış anonsunu ekler: ilk şarkının başına kanal adı + konuyu söyleyen
    "giris" bölümü, son şarkının sonuna bir sonraki videoya çağıran "veda" bölümü. Varsa eskisi yenilenir.
    Eklenen satırlar süreye ve hedefe işlenir (sure_hedefi hesabındaki açılış/kapanış payı aynı kalır).
    Bölüm değiştiyse True döner."""
    once = json.dumps(bolum, ensure_ascii=False, sort_keys=True)
    from .etkilesim import formatli_mi
    etkilesim = formatli_mi(bolum)
    sarki = bolum.get("sarkilar") or []
    if not sarki:
        return False
    for q in sarki:
        q["bolumler"] = [x for x in q.get("bolumler") or [] if x.get("tur") not in ("giris", "veda")]
    if not sarki[0]["bolumler"] or not sarki[-1]["bolumler"]:
        return False
    sec = int(hashlib.md5(str(bolum.get("kimlik", "")).encode()).hexdigest()[:8], 16)
    from .video_kurallari import gelecek_kurallari_istendi
    if gelecek_kurallari_istendi(bolum):
        from .video_kurallari import giris_satirlari

        giris_satirlar = giris_satirlari(bolum)
    else:
        # Eski kayıtlı planların açılışı bu görevde değiştirilmez.
        giris_satirlar = ["Merhaba canım arkadaşım.", GIRIS_SATIR, _konu_satiri(bolum)]
    veda_satirlar = (list(ETKILESIM_VEDA_SATIRLARI[0]) if etkilesim
                     else list(VEDA_SATIRLARI[sec % len(VEDA_SATIRLARI)]))
    giris = dict(tur="giris", sahne=sarki[0]["bolumler"][0].get("sahne") or "cayir",
                 satirlar=giris_satirlar, oyunlar=["selam"] * len(giris_satirlar))
    veda = dict(tur="veda", sahne=sarki[-1]["bolumler"][-1].get("sahne") or "cayir",
                satirlar=veda_satirlar, oyunlar=["selam"] * len(veda_satirlar))
    if etkilesim:
        veda["rewatch_call"] = True
        veda["etkilesim"] = ["", "", "kapanis"]
    sarki[0]["bolumler"].insert(0, giris)
    sarki[-1]["bolumler"].append(veda)
    for q in (sarki[0], sarki[-1]):
        try:
            gerek = math.ceil(12 + sum(len(x["satirlar"]) for x in q["bolumler"]) * 480 / q["bpm"])
        except (KeyError, TypeError, ZeroDivisionError):
            continue
        if q.get("sure", 0) < gerek:
            q["sure"] = min(150, gerek)
    # Hedef genişletilmez: anons satırları süreye sığmazsa denetle bunu yakalar (video 2-3 dk sınırının dışına taşmaz).
    return json.dumps(bolum, ensure_ascii=False, sort_keys=True) != once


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
        # Açılış (2 sn) ve kapanış (4 sn) kartları 6 sn tutar; şarkının boş kuyruğu kesilince süre %8'e kadar kısalır.
        en_az = max(50, round((az * 60 - 6.0) / 0.92))
        return [en_az, max(en_az + 15, int(cok * 60 - 6.0))], re.sub(r"\(\s*\)|\s+", " ", metin[:m.start()] + metin[m.end():]).strip(" ,;-")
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
        if oyunlar.adim_nesnesi(ad, n):
            continue
        if not (cizilir(nesne_adi(bolum, n)) or kelime_nesnesi(n, bolum.get("nesneler"))):
            s.append(f"{sarki}: '{o}' içindeki '{n}' çizilemiyor")


def _nesne_bulucu(bolum):
    """Bölümün nesne tablosuyla aynı çözümü storyboard ve render için verir."""
    from .cizim import NESNELER, cizilir

    ek = bolum.get("nesneler") or {}
    from .kalite_kurallari import mevsim_tema
    mevsim = mevsim_tema(bolum)

    def bul(k, soz=False):
        if not soz and k in NESNELER:
            return _kis_nesnesi(k) if mevsim == "kis" else k
        a = ek.get(k, k)
        if not soz and a in NESNELER:
            return _kis_nesnesi(a) if mevsim == "kis" else a
        return a if not soz and cizilir(a) and not (mevsim == "kis" and _kis_nesnesi(a) is None) \
            else kelime_nesnesi(k, ek, mevsim)

    return bul


def _sayilan_satirlari(q, satirlar, bolum):
    """Sayma overlay'i olan satırları, Klip._olaylar ile aynı kuralla bulur."""
    ek = bolum.get("nesneler") or {}
    say = ek.get(q.get("say"), q.get("say"))
    if not say:
        return set()
    sayilan = set()
    for i, s in enumerate(satirlar):
        kel = [k[0] for k in s.get("k") or []] or kelimeler(s.get("metin") or "")
        if any(sayi_oku(kel, j, ek) for j in range(len(kel))):
            sayilan.add(i)
    return sayilan


def kanonik_plan(bolum, q, bas=None, es=None, varyant=None):
    """Storyboards ve render için paylaşılan, yapılandırılmış oyun planı.

    ``q['bolumler'][...]['oyunlar']`` burada hâlâ yazarın ipucu olarak okunur;
    storyboard'ın ürettiği ``oyunlar_kanonik`` alanı bu fonksiyona girdi olarak
    verilmez. Böylece ikinci storyboard geçişi planı yeniden türetmez ve
    idempotent kalır. Dönen yapı ``q['bolumler']`` ile aynı dış katmana sahiptir;
    her satır ``oyunlar.plan`` çıktısı olan dict veya ``None`` taşır.
    """
    from . import oyunlar

    sahte = []
    for bi, x in enumerate(q.get("bolumler") or []):
        for satir in x.get("satirlar") or []:
            sahte.append(dict(metin=satir, bolum=bi, bas=0.0, son=0.0,
                              k=[[w, 0.0, 0.0] for w in kelimeler(satir)]))
    if not sahte:
        return [[] for _ in q.get("bolumler") or []]

    etiket = f"{bolum.get('kimlik', '')} {bolum.get('baslik', '')} {bolum.get('konu', '')}"
    if varyant is None:
        varyant = int(hashlib.md5(
            f"{bolum.get('kimlik', '')}|{bolum.get('konu', '')}|{bolum.get('baslik', '')}".encode()
        ).hexdigest()[:8], 16)
    konuklar = [nesne_adi(bolum, n) for n in bolum.get("kapak_nesneler") or []]
    if es is None:
        es = [k for k in q.get("ekip") or [] if k != q.get("bas")]
    sayilan = _sayilan_satirlari(q, sahte, bolum)
    from .video_kurallari import gelecek_kurallari_istendi

    plan = oyunlar.plan(sahte, q.get("bolumler") or [], _nesne_bulucu(bolum), konuklar, sayilan,
                        bas or q.get("bas") or "lunis", es, etiket, varyant,
                        yeni_kurallar=gelecek_kurallari_istendi(bolum))

    sonuc, indeks = [], 0
    for x in q.get("bolumler") or []:
        n = len(x.get("satirlar") or [])
        sonuc.append(plan[indeks:indeks + n])
        indeks += n
    return sonuc


def _oyun_nesne_anahtari(deger, bul, ek):
    """Çizilebilir nesneyi, aynı nesneye geri çözülen metin anahtarına çevirir.

    Emoji-only nesnelerde bölümün ``nesneler`` tablosundaki anahtar tercih edilir;
    yoksa yerleşik köklerden çözülebilen bir aday, en son olarak da emoji kendisi
    kullanılır. Böylece ``sapka`` → ``👒`` ve ``👒`` → ``sapka`` dönüşümleri
    rastgele bir Türkçe kök uydurmadan, gerçek çizim çözümüne göre yapılır.
    """
    from .cizim import NESNELER

    deger = str(deger)
    if deger in NESNELER:
        return deger
    adaylar = [k for k, v in ek.items() if isinstance(k, str) and v == deger]
    for key, roots in NESNE_KOK:
        if key != deger:
            continue
        if isinstance(roots, str):
            roots = roots.split()
        for root in roots or []:
            root = str(root).strip().lstrip("= ")
            if root:
                adaylar.append(root)
    adaylar.append(deger)
    for aday in dict.fromkeys(adaylar):
        try:
            if bul(aday) == deger:
                return aday
        except (KeyError, TypeError, ValueError):
            continue
    return deger


def nesne_listesi_birlestir(ns, prop, bul):
    """Semantic prop'u oyun listesine, çözülmüş nesneye göre bir kez ekler."""
    out = list(ns or [])
    if not prop:
        return out
    try:
        hedef = bul(prop)
    except (KeyError, TypeError, ValueError):
        hedef = prop
    for mevcut in out:
        try:
            if bul(mevcut) == hedef:
                return out
        except (KeyError, TypeError, ValueError):
            continue
    return [prop, *out]


def oyun_metni(o, bolum, ham=""):
    """Yapılandırılmış plan satırını storyboard/JSON oyun metnine çevirir.

    Boş/``None`` plan, özel oyun olmayan temel dansı temsil eder; yazarın açıkça
    ``dans`` yazdığı satır ise ``dans`` olarak korunur. Bu ayrım, boş satırın
    sonradan rastgele bir ara oyuna dönmesini engeller.
    """
    if not o or not o.get("ad") or o.get("ad") == "dans":
        return "dans" if str(ham or "").split(":", 1)[0].strip() == "dans" else ""
    bul = _nesne_bulucu(bolum)
    ek = bolum.get("nesneler") or {}
    ns = [_oyun_nesne_anahtari(v, bul, ek) for v in o.get("ns") or []]
    return str(o.get("ad") or "") + (":" + "+".join(ns) if ns else "")


def kanonik_oyunlar(bolum, q):
    """Her satır için storyboard/JSON'da kullanılacak kanonik oyun metinleri.

    Yapılandırılmış plan ``kanonik_plan`` ile üretilir; metin dönüşümü ise
    ``oyun_metni`` ile aynı nesne çözümünü kullanır. Ham ``oyunlar`` alanı
    değiştirilmez; storyboard render planını ayrıca ``oyun_plan`` alanında saklar.
    """
    plan = kanonik_plan(bolum, q)
    sonuc = []
    for x, parca in zip(q.get("bolumler") or [], plan):
        ham_liste = x.get("oyunlar") if isinstance(x.get("oyunlar"), list) else []
        sonuc.append([
            oyun_metni(o, bolum, ham_liste[li] if li < len(ham_liste) else "")
            for li, o in enumerate(parca)
        ])
    return sonuc


def plan_hatalari(bolum, q, ad):
    """Üretimden önce sahne planını kuru çalıştırır: hangi satırda gerçekten hangi oyun/nesne/hareket çizilecek görür.

    Yazılı "oyunlar" alanını değil, robotun sözden türettiği nihai planı denetler. Böylece boya konusunda
    diş fırçalama sahnesi, diş fırçası nesnesi ya da dans pozu sızarsa video yapılmadan taslak geri çevrilir.
    """
    from . import oyunlar
    from .cizim import KARAKTERLER, NESNELER, cizilir

    ek = bolum.get("nesneler") or {}

    def bul(k, soz=False):
        if not soz and k in NESNELER:
            return k
        a = ek.get(k, k)
        if not soz and a in NESNELER:
            return a
        return a if not soz and cizilir(a) else kelime_nesnesi(k, ek)

    etiket = f"{bolum.get('kimlik', '')} {bolum.get('baslik', '')} {bolum.get('konu', '')}"
    tip = oyunlar.konu_tipi(etiket)
    sahte = []
    for bi, x in enumerate(q.get("bolumler") or []):
        for satir in x.get("satirlar") or []:
            sahte.append(dict(metin=satir, bolum=bi, bas=0.0, son=0.0,
                              k=[[w, 0.0, 0.0] for w in kelimeler(satir)]))
    if not sahte:
        return []
    varyant = int(hashlib.md5(f"{bolum.get('kimlik', '')}|{bolum.get('konu', '')}|{bolum.get('baslik', '')}".encode()).hexdigest()[:8], 16)
    konuklar = [nesne_adi(bolum, n) for n in bolum.get("kapak_nesneler") or []]
    es = [k for k in q.get("ekip") or [] if k != q.get("bas")]
    from .video_kurallari import gelecek_kurallari_istendi

    plan = oyunlar.plan(sahte, q["bolumler"], bul, konuklar, set(), q.get("bas") or "lunis", es, etiket, varyant,
                        yeni_kurallar=gelecek_kurallari_istendi(bolum))
    # Şarkının bütünü diş şarkısıysa (diş/macun/ağız geçen satır var ya da şarkı adı diş diyor) fırçalı satır da diş bağlamındadır.
    guclu_dis = any(_duz(w).startswith(("diş", "macun", "ağız")) for s in sahte for w in kelimeler(s["metin"])) or \
        any(_duz(w).startswith(("diş", "macun", "ağız")) for w in kelimeler(q.get("ad") or ""))
    hatalar = []
    for s, o in zip(sahte, plan):
        satir, kel = s["metin"], kelimeler(s["metin"])
        dis_satir = dis_baglam(kel) or (guclu_dis and any(_duz(w).startswith("fırça") for w in kel))
        if o:
            oyun, ns = o.get("ad"), o.get("ns") or []
            bas_k = o.get("bas") or ""
            if oyun in ("ye", "ic", "besle") and bas_k and bas_k != "lunis":
                btur = KARAKTERLER.get(bas_k, {}).get("tur")
                for w in kel:
                    wd = _duz(w)
                    tk = next((t for t in TUR_KELIME if wd.startswith(t)), None)
                    if tk and TUR_KELIME[tk] != btur:
                        hatalar.append(f"{ad}: '{satir}' satırında {bas_k} ({btur}) başrolde ama söz '{w}' diyor; hayvan yerine başka tür gösteriliyor")
                        break
            if oyun in oyunlar.DIS_SAHNELERI and tip != "dis" and not dis_satir:
                hatalar.append(f"{ad}: '{satir}' satırında '{oyun}' sahnesi oynuyor ama konu diş fırçalama değil")
            if tip != "dis" and not dis_satir and any(str(n).startswith("disfircasi") for n in ns):
                hatalar.append(f"{ad}: '{satir}' satırında diş fırçası çiziliyor; boya bağlamında boya fırçası olmalı")
            if (tip == "dis" or dis_satir) and any(str(n).startswith("boya_fircasi") for n in ns):
                hatalar.append(f"{ad}: '{satir}' satırında boya fırçası çiziliyor; diş bağlamında diş fırçası olmalı")
            if oyun in oyunlar.EL_SAHNELERI and tip == "dis" and not any(_duz(w).startswith(("elin", "eller", "sabun", "avuç", "parmak", "tırnak")) for w in kel):
                hatalar.append(f"{ad}: '{satir}' satırında el-yıkama yakın planı oynuyor ama satırda el/sabun yok")
        elif tip != "dis" and not dis_satir and any(kelime_hareketi(w) == "fircala" for w in kel):
            hatalar.append(f"{ad}: '{satir}' satırında dans pozu diş fırçalama oluyor ama konu diş değil")
    lunis_sonu = sum(1 for x in q.get("bolumler") or [] if x.get("tur") not in ("giris", "veda")
                     for satir in x.get("satirlar") or []
                     if kelimeler(satir) and _duz(kelimeler(satir)[-1].strip(".,!?;:'’")) in ("lunis", "luniş"))
    if lunis_sonu > 2:
        hatalar.append(f"{ad}: {lunis_sonu} satır 'Luniş' ile bitiyor; en fazla 2 satır doğal özne olarak öyle bitsin, cümleyi bozma")
    for a in q.get("ara") or []:
        ad_, _, ek_ = str(a).partition(":")
        ns = [bul(x.strip()) for x in ek_.replace(",", "+").split("+") if x.strip()]
        if yalin(ad_) in oyunlar.DIS_SAHNELERI and tip != "dis" and not guclu_dis:
            hatalar.append(f"{ad}: sözsüz ara sahnede '{ad_}' oynuyor ama konu diş fırçalama değil")
        if tip != "dis" and not guclu_dis and any(str(n).startswith("disfircasi") for n in ns):
            hatalar.append(f"{ad}: sözsüz ara sahnede diş fırçası çiziliyor ama konu diş değil")
    return list(dict.fromkeys(hatalar))[:8]


def _etkilesim_yapi_hatalari(bolum):
    """Yeni formatın tam üç soru → 3 sn → cevap zincirini denetler."""
    from .etkilesim import CEVAP, HAREKET, SORU, formatli_mi, gorev_ozeti, tur

    if not formatli_mi(bolum):
        return []
    hatalar = []
    gorevler = gorev_ozeti(bolum)
    if len(gorevler) != 3:
        hatalar.append(f"etkileşimli format: tam 3 görev sorusu olmalı, şimdi {len(gorevler)}")
    kayitlar = [(x, li, satir)
                for q in bolum.get("sarkilar") or []
                for x in q.get("bolumler") or []
                if x.get("tur") not in ("giris", "veda")
                for li, satir in enumerate(x.get("satirlar") or [])]
    for i, (x, li, satir) in enumerate(kayitlar):
        if tur(x, li) != SORU:
            continue
        if i + 1 >= len(kayitlar) or tur(kayitlar[i + 1][0], kayitlar[i + 1][1]) != CEVAP:
            hatalar.append(f"etkileşimli görev: '{str(satir)[:36]}' sorusundan hemen sonra doğru cevap satırı olmalı")
    cevaplar = sum(1 for x, li, _ in kayitlar if tur(x, li) == CEVAP)
    if cevaplar != 3:
        hatalar.append(f"etkileşimli format: tam 3 doğru cevap satırı olmalı, şimdi {cevaplar}")
    if not any(tur(x, li) == HAREKET for x, li, _ in kayitlar):
        hatalar.append("etkileşimli format: görevler arasında kısa bir hareket molası satırı işaretlenmeli")
    return hatalar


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
    try:
        from .oyunlar import konu_tipi as _ktip_f

        _kapak_tipi = _ktip_f(f"{bolum.get('kimlik', '')} {bolum.get('baslik', '')} {bolum.get('konu', '')}")
    except Exception:
        _kapak_tipi = None
    for ad in bolum.get("kapak_nesneler") or []:
        _r = nesne_adi(bolum, ad)
        if _kapak_tipi != "dis" and (str(_r).startswith("disfircasi") or _r == "🪥"):
            s.append(f"kapak_nesneler: '{ad}' diş fırçası ama konu diş fırçalama değil")
        elif _kapak_tipi == "dis" and str(_r).startswith("boya_fircasi"):
            s.append(f"kapak_nesneler: '{ad}' boya fırçası ama konu diş fırçalama")
    from .etkilesim import tur as _etkilesim_tur
    _sorulu = []
    for q in bolum["sarkilar"]:
        for y in q.get("bolumler") or []:
            if y.get("tur") in ("giris", "veda"):
                continue
            for li, x in enumerate(y.get("satirlar") or []):
                if "?" in x and _etkilesim_tur(y, li) != "soru":
                    _sorulu.append(x)
    if _sorulu:
        s.append(f"{len(_sorulu)} satırda işaretlenmemiş soru işareti var (\"{str(_sorulu[0])[:36]}\"): eski anlatım cümlesi yazılmalı veya etkileşimli görev olarak işaretlenmeli")
    s.extend(_etkilesim_yapi_hatalari(bolum))
    hedef, toplam = bolum.get("hedef"), sum(q.get("sure", 0) for q in bolum["sarkilar"])
    etkili = hedef or (VARSAYILAN_SURE if bolum.get("konu") else None)   # konusuz/hedefsiz eski hazır bölümler tarihsel uzun kuralda kalır
    if etkili:
        if not 1 <= len(bolum["sarkilar"]) <= 6:
            s.append("en fazla 6 şarkı olmalı")
        if not etkili[0] <= toplam <= etkili[1]:
            s.append(f"şarkıların \"sure\" toplamı {etkili[0]}-{etkili[1]} saniye olmalı (video yaklaşık 2-3 dakika), şimdi {toplam}: şarkı ya da kıta {'ekle' if toplam < etkili[0] else 'çıkar'}")
        # Video üst kapısı: şarkı toplamı + açılış/kapanış/kart payı SURE_MAX'ı aşamaz.
        elif toplam > SURE_TAVANI and etkili[1] > SURE_TAVANI:
            s.append(f"şarkıların \"sure\" toplamı en çok {SURE_TAVANI} saniye olmalı (video üst sınırı {VIDEO_SURE_UST} sn, açılış/kapanış/kart payı {KART_PAYI} sn), şimdi {toplam}: kıta çıkar")
    else:
        if not 3 <= len(bolum["sarkilar"]) <= 6:
            s.append("3-6 şarkı olmalı")
        elif toplam < 325:
            s.append("şarkıların toplam süresi en az 325 saniye olmalı (video 5 dakikayı geçsin): şarkı ya da kıta ekle")
    if bolum.get("sarkilar"):
        ilk, sonq = bolum["sarkilar"][0], bolum["sarkilar"][-1]
        if not ilk.get("bolumler") or ilk["bolumler"][0].get("tur") != "giris":
            s.append("ilk şarkının başında sesli giriş anonsu (giris) eksik")
        elif yalin(GIRIS_SATIR) not in [yalin(x) for x in ilk["bolumler"][0].get("satirlar") or []]:
            s.append(f"girişte kanal adını söyleyen satır olmalı: '{GIRIS_SATIR}'")
        if not sonq.get("bolumler") or sonq["bolumler"][-1].get("tur") != "veda":
            s.append("son şarkının sonunda veda sözleri (veda) eksik")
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
        for bi, b in enumerate(q["bolumler"]):
            if b.get("tur") not in ("kita", "nakarat", "kopru", "giris", "veda"):
                s.append(f"{ad}: bilinmeyen bölüm türü {b.get('tur')}")
            if b.get("tur") == "giris" and (i > 1 or bi > 0):
                s.append(f"{ad}: giriş yalnızca ilk şarkının en başında olur")
            if b.get("tur") == "veda" and not (i == len(bolum["sarkilar"]) and bi == len(q["bolumler"]) - 1):
                s.append(f"{ad}: veda yalnızca son şarkının en sonunda olur")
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
        # Diş sahneleri yalnızca diş konusunda olur: boya fırçalı bölümde diş fırçalama sahnesi çizilemez.
        try:
            from .oyunlar import DIS_SAHNELERI, konu_tipi

            _tip = konu_tipi(f"{bolum.get('kimlik', '')} {bolum.get('baslik', '')} {bolum.get('konu', '')}")
        except Exception:
            _tip = None
        if _tip != "dis":
            _dis = sorted({o.split(":")[0] for x in q["bolumler"] for o in x.get("oyunlar") or []} & DIS_SAHNELERI)
            if _dis:
                s.append(f"{ad}: diş sahnesi var ({', '.join(_dis)}) ama konu diş fırçalama değil; boya fırçası için 'boya' oyununu kullan")
        # Nihai sahne planı kuru çalıştırılır: sözden türeyen oyun/nesne/hareket konu dışıysa video hiç yapılmaz.
        try:
            s.extend(plan_hatalari(bolum, q, ad))
        except Exception as _e:
            s.append(f"{ad}: sahne ön denetimi yapılamadı ({type(_e).__name__})")
        for o in q.get("ara") or []:
            _oyun_denetle(s, ad, bolum, o)
        if satirlar < 8:
            s.append(f"{ad}: en az 8 satır söz olmalı")
        # Şarkıya sığacak kadar süre var mı? Giriş 12 sn, satır başına kabaca 8 vuruş.
        # Yeni görevlerin gerçek 3 sn'lik WAV pencereleri de süre bütçesine girer;
        # eski işaretsiz sorularda bu ek pay uygulanmaz (geriye uyumluluk).
        from .etkilesim import INTERACTIVE_PAUSE
        etkileşimli_sorular = sum(1 for b in q.get("bolumler") or []
                                  for li in range(len(b.get("satirlar") or []))
                                  if _etkilesim_tur(b, li) == "soru")
        gerek = 12 + satirlar * 8 * 60 / q["bpm"] + etkileşimli_sorular * INTERACTIVE_PAUSE
        if q["sure"] < gerek - 0.5:
            s.append(f"{ad}: {satirlar} satır için {q['sure']} sn kısa, en az {round(gerek)} sn olmalı")
    return s


def oku(yol):
    return json.loads(Path(yol).read_text(encoding="utf-8"))
