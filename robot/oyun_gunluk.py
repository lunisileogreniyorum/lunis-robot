"""Günlük hayat oyunları: yeme, bulma, taşıma, yolculuk, doğa, ev, duygular."""
import math
import random

import skia

from .canlandir import (aktor, buyutec, cs, dusunce, esnek, fon, isiltilar, kalpler, kamera, kopuk, kayan, konfeti, kosan, koy, oyun, pati, pi, sn, toz, yerel, yumruk, yumusak, zemin_golge)
from .cizim import (_bulut, acik, cizgi, cokgen, dolgu, gecis, isik, karakter_eli_noktasi, karistir, kollari_ciz, koyu, kutu, nesne, oval, yazi, yildiz_yolu, yumru, yuvarlat)
from .oyun_temizlik import mikrop_koy
from .sahneler import G, sahne

ALKIS = lambda a: dict(kol=[22, -58 - 46 * max(0, cs(2 * pi * a.vn))] * 2)
HAVA = ("ucak", "🚀", "🚁", "🎈", "🛸")
DENIZ = ("gemi", "⛵", "🚢", "🛶", "🚤")
SAPKA = ("🎩", "👒", "🧢", "⛑", "👑", "🎓")
GIY_NESNELERI = SAPKA + ("🧥", "🧣", "🧤", "🧦", "👟", "👢", "corap", "ayakkabi")
GIY_ALIAS = {
    "sapka": "👒", "şapka": "🧢", "bere": "🧢", "mont": "🧥", "ceket": "🧥",
    "atkı": "🧣", "atki": "🧣", "eldiven": "🧤", "corap": "🧦",
}


def _giy_nesnesi(a):
    """Giyilecek nesneyi, mevsim/arka plan nesnesinden bağımsız seçer.

    Plan ``ns`` listesinde önce güneş/kar gibi bağlam nesnesi, ardından şapka
    veya mont gelebilir. ``a.n`` her zaman listenin ilk elemanı olduğu için
    doğrudan kullanmak yanlış eşyayı giydirirdi.
    """
    ns = list(a.ns or [])
    for n in ns:
        if n in GIY_NESNELERI:
            return n
    for n in ns:
        if n in GIY_ALIAS:
            return GIY_ALIAS[n]
    return a.n or "yildiz"

# ---------------------------------------------------------------- geri dönüşüm tek kaynak eşleşmesi
# Atık türü -> görsel + hedef kutu + popup etiketi BURADAN gelir; başka yerde bağımsız
# seçim yapılmaz (altyazı/popup/uçan nesne/hedef kutu her zaman birebir aynı kayıttan okunur).
RECYCLING_MAP = {
    "plastik_sise": dict(ad="Plastik şişe", renk="Sarı", renk_hex="#ffb52e", kutu="Sarı Kutu", kutu_x=1270, hedef_y=670, bas_x=500,
                         nesne_renk="#ffc93d", kapak_renk="#3d95f5"),
    "kagit": dict(ad="Kâğıt", renk="Mavi", renk_hex="#3d95f5", kutu="Mavi Kutu", kutu_x=1040, hedef_y=670, bas_x=400,
                  nesne_renk="#ffffff"),
    "cam_sise": dict(ad="Cam şişe", renk="Yeşil", renk_hex="#2fbf71", kutu="Yeşil Kutu", kutu_x=1500, hedef_y=670, bas_x=600,
                     nesne_renk="#58c472", kapak_renk="#2f7d4f"),
}
# Katlanmış (ASCII) sözcük -> kanonik anahtar. Renk sözleri de cevap satırları için anahtara bağlanır.
RECYCLING_ALIAS = {"plastik": "plastik_sise", "sise": "plastik_sise", "pet": "plastik_sise",
                   "kagit": "kagit", "gazete": "kagit",
                   "cam": "cam_sise", "kavanoz": "cam_sise",
                   "sari": "plastik_sise", "mavi": "kagit", "yesil": "cam_sise"}
_KATLA_TABLO = str.maketrans("çşğüöıâîûÇŞĞÜÖI", "csguoiaiuCSGUOI")
_RENK_KATLA = {"sari": "plastik_sise", "mavi": "kagit", "yesil": "cam_sise"}


def _katla(s):
    return str(s or "").lower().replace("i̇", "i").translate(_KATLA_TABLO).strip(".,!?;:\"'()“”")


def recycling_anahtar(deger):
    """Adım adı / takma ad / renk sözü -> kanonik RECYCLING_MAP anahtarı (yoksa None)."""
    s = _katla(deger)
    if s in RECYCLING_MAP:
        return s
    return RECYCLING_ALIAS.get(s)


def recycling_metin_anahtarlari(kelimeler):
    """Metindeki atık kayıtlarını sırayla ve tekrarsız döndürür.

    ``cam şişe`` ve ``plastik şişe`` iki ayrı atık değildir. Önce malzeme+nitelik
    çiftini okumak, daha sonra tek başına ``şişe``yi plastik varsaymak gerekir;
    aksi halde aynı cümle hem cam hem plastik kaydı üretir. Birden fazla farklı
    atık bulunursa liste iki kayıt verir; çağıran kod bunu belirsizlik olarak
    reddeder, rastgele ilk kaydı seçmez.
    """
    folded = [_katla(w) for w in kelimeler]
    bulunan = []
    i = 0
    while i < len(folded):
        w = folded[i]
        nxt = folded[i + 1] if i + 1 < len(folded) else ""
        anahtar = None
        tuket = 1
        cam_sozu = w == "cam" or w.startswith(("cami", "camin", "camina"))
        if nxt.startswith("sise") and cam_sozu:
            anahtar, tuket = "cam_sise", 2
        elif nxt.startswith("sise") and w.startswith("plastik"):
            anahtar, tuket = "plastik_sise", 2
        elif w.startswith(("kagit", "gazete")):
            anahtar = "kagit"
        elif cam_sozu or w.startswith("kavanoz"):
            anahtar = "cam_sise"
        elif w.startswith(("plastik", "sise", "pet")):
            anahtar = "plastik_sise"
        if anahtar and anahtar not in bulunan:
            bulunan.append(anahtar)
        i += tuket
    return bulunan


def recycling_renk_anahtarlari(kelimeler):
    """Metindeki geri dönüşüm hedef renklerini kanonik atık anahtarlarına çevirir.

    Renk kökünün ön eki her kelimeye uygulanmaz: ``yeşillikler`` bir yeşil
    popup'ı değildir. Yalın renk ve yaygın isim ekleri tanınır.
    """
    folded = [_katla(w) for w in kelimeler]
    ekler = ("", "i", "si", "e", "ye", "ya", "de", "da", "den", "dan", "dir")
    bulunan = []
    for w in folded:
        for kok, anahtar in _RENK_KATLA.items():
            if any(w == kok + ek for ek in ekler) and anahtar not in bulunan:
                bulunan.append(anahtar)
    return bulunan


def recycling_satirda(kelimeler):
    """Tek ve çözülebilir atık/kutu kaydını döndürür; belirsizlikte ``None``.

    Önce atık sözleri, yoksa renk sözleri kullanılır. ``Evet! Sarı kutuya!``
    cevap satırı plastik_sise verir; birden çok farklı atık veya renk varsa
    rastgele bir kayıt seçmez.
    """
    atiklar = recycling_metin_anahtarlari(kelimeler)
    if len(atiklar) == 1:
        return atiklar[0]
    if len(atiklar) > 1:
        return None
    renkler = recycling_renk_anahtarlari(kelimeler)
    return renkler[0] if len(renkler) == 1 else None


def _zemin(c, x, y, r):
    if r > 1:
        oval(c, x, y, r, r, isik("#d3eeff", "#eaf7ff", x, y, r))


# ---------------------------------------------------------------- yeme, bulma, taşıma
def _isirik(c, ad, n):
    """n kez ısırılmış nesne."""
    c.saveLayer(None, None)
    nesne(c, ad, 0)
    s = skia.Paint(AntiAlias=True, BlendMode=skia.BlendMode.kDstOut)
    for x, y, r in ((64, -74, 50), (92, -8, 44), (14, -96, 44), (70, 52, 44), (28, -26, 52))[:n]:
        for q in (-1, 0, 1):
            oval(c, x + q * r * 0.55, y + abs(q) * 9, r * 0.62, r * 0.7, s)
    c.restore()


@oyun("ye", "karakter nesneyi iki eliyle tutup ısıra ısıra yer", True)
def ye(a):
    c = a.c
    kamera(a, 960, 520, 1, 1.05)
    fon(a, o=0)
    x, y, s = 960, 1050, 1.44
    d = max(0.7, a.sure / 4.2)
    tur, q = int(a.y / d), (a.y / d) % 1
    agza = sn(pi * min(1, q / 0.62)) if q < 0.62 else 0.0
    n = min(4, tur + (q > 0.32))
    ey = -196 - 74 * agza
    cigne = q > 0.45 and n
    if a.es:
        aktor(a, a.dost(a.tek), 330, 1000, 1.05, soyle=False, yon=0.8, goz="mutlu" if cigne else "acik")
    aktor(a, a.bas, x, y, s, soyle=False, agiz="a" if q < 0.36 else "kapali" if sn(a.t * 16) > 0 else "e", acik=0.9 * agza if q < 0.36 else 0.32,
          ezil=0.12 * sn(a.t * 16) if cigne else 0, yat=0, goz="mutlu" if cigne else "acik", tut=((-70, ey + 26), (70, ey + 26)),
          esya=lambda cc: (cc.save(), cc.translate(0, ey), cc.scale(0.86, 0.86), _isirik(cc, a.n or "elma", n), cc.restore()))
    if cigne:
        z = random.Random(n)
        for i in range(9):
            r = q - 0.36
            oval(c, x + z.uniform(-220, 220) * r * 2.2, 640 + z.uniform(-60, 20) + 520 * r * r, 9, 8, dolgu(z.choice(["#fff3c4", "#ffd84a", "#ff9ec4"])))
        kalpler(c, a.t, x, 600, 6, gen=430, bos=290)
    c.restore()


@oyun("ic", "karakter bardaktan su ya da süt içer", True)
def ic(a):
    c = a.c
    kamera(a, 960, 520, 1, 1.05)
    fon(a, o=0)
    q = yumusak((a.u - 0.15) / 0.2) * (1 - yumusak((a.u - 0.8) / 0.12))
    renk = "#fffaf0" if a.n in ("sut", "🥛") else "#ffb347" if a.n in ("portakal", "🧃") else "#8fd6fb"

    def bardak(cc):
        cc.save()
        cc.translate(0, -190 - 88 * q)
        cc.rotate(-8 * q)
        kutu(cc, -52, -70, 104, 140, 18, dolgu("#ffffff", 120))
        h = 116 * (1 - 0.8 * yumusak((a.u - 0.25) / 0.5))
        kutu(cc, -44, 62 - h, 88, h, 14, dolgu(renk))
        kutu(cc, -52, -70, 104, 140, 18, cizgi("#bfe0f5", 7))
        cc.drawLine(-30, -46, -30, 34, cizgi("#ffffff", 11, 200))
        cc.restore()
    aktor(a, a.bas, 960, 1050, 1.44, soyle=q < 0.2, yat=0, goz="mutlu" if q > 0.4 or a.u > 0.8 else "acik", tut=((-62, -176 - 88 * q), (62, -176 - 88 * q)), esya=bardak)
    if a.u > 0.8:
        kalpler(c, a.t, 960, 600, 6, gen=430, bos=290)
    c.restore()


@oyun("gor", "karakter yürürken nesneyi fark eder, ona hayranlıkla bakar", True)
def gor(a):
    c = a.c
    kamera(a, 1040, 560, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    g = yumusak(a.y / 1.0)
    x = -160 + 780 * g
    ns = a.ns[:2] or ["yildiz"]
    for i, n in enumerate(ns):
        q = max(0.0, esnek((a.y - 0.3 - i * 0.3) / 0.6))
        ox, oy = 1330 + i * 330 - 150 * (len(ns) - 1), 620 - 40 * abs(sn(pi * a.vn + i))
        zemin_golge(c, ox, 846, 150 * q)
        c.save()
        c.translate(ox, oy)
        for j in range(10):
            c.rotate(36)
            c.drawPath(cokgen((-26, -190), (0, -310 - 20 * sn(a.t * 5 + j)), (26, -190)), dolgu("#fff3a8", int(150 * min(1, q))))
        c.restore()
        koy(c, n, ox, oy, 1.7 * q, a.t, 5 * sn(a.t * 2))
    if g < 1:
        kosan(a, a.bas, x, 890, 1.05)
    else:
        hayret = a.u < 0.6
        aktor(a, a.bas, x, 890, 1.05, yon=0.9, goz="saskin" if hayret else "mutlu", tut=((-150, -330), (150, -330)) if hayret else ((-60, -250), (60, -250)), zipla=30 * abs(sn(pi * a.vn)))
        if a.u < 0.7:
            yazi(c, "!", x + 215, 330, 210 * max(0.01, esnek((a.y - 1.0) / 0.35)), "#ffd84a", "#2b2140", 34)
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("goster", "nesneler sırayla ortada büyüyerek belirir, karakterler onları tanıtır", True)
def goster(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    ns = a.ns[:3] or ["yildiz"]
    c.save()
    c.translate(960, 480)
    c.rotate(a.t * 14)
    for i in range(14):
        c.rotate(360 / 14)
        c.drawPath(cokgen((0, 0), (-46, -620), (46, -620)), dolgu("#ffffff", 60))
    c.restore()
    ara_ = 420 if len(ns) < 3 else 320
    for i, n in enumerate(ns):
        q = esnek((a.y - i * min(0.8, a.sure * 0.25)) / 0.55)
        koy(c, n, 960 + (i - (len(ns) - 1) / 2) * ara_, 450 - 34 * abs(sn(pi * a.vn + i)), {1: 2.3, 2: 1.7}.get(len(ns), 1.35) * q, a.t, 6 * sn(a.t * 2 + i))
    aktor(a, a.bas, 330, 905, 0.98, yon=0.8, tut=((-110, -170), (160, -335 + 16 * sn(a.t * 6))), goz="mutlu" if a.v > 0.5 else "acik")
    aktor(a, a.dost(), 1590, 905, 0.94, soyle=False, yon=-0.8, tut=((-160, -335 + 16 * sn(a.t * 6 + 1)), (110, -170)), goz="mutlu")
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("incele", "karakter büyüteçle nesneye yakından bakar; ikinci nesne varsa merceğin içinde çevresinde dolaşır", True)
def incele(a):
    c = a.c
    kamera(a, 960, 520, 1, 1.05)
    fon(a, o=0)
    n, gizli = a.n or "cicek", a.ns[1] if len(a.ns) > 1 else None
    ox, oy = 1270, 620
    zemin_golge(c, ox, 850, 170)
    koy(c, n, ox, oy, 1.35, a.t)
    x, y, s = 560, 1010, 1.3
    mx, my = 1260 + 80 * sn(a.t * 1.3), 580 + 40 * cs(a.t * 1.7)

    def ic_():
        c.drawPaint(isik("#ffffff", "#c9ecff", mx, my, 270))
        kx, ky = ox + (ox - mx) * 0.8, oy + (oy - my) * 0.8
        koy(c, n, kx, ky, 2.4, a.t, 4 * sn(a.t * 3), False)
        for i in range(5 if gizli else 0):
            b = i * 2 * pi / 5 + a.t * 0.7
            q, px, py = 0.6 * esnek((a.y - 0.4 - 0.15 * i) / 0.5), kx + 150 * cs(b), ky + 140 * sn(b)
            mikrop_koy(c, px, py, q, a.t, i, aci=14 * sn(a.t * 4 + i)) if gizli == "mikrop" else koy(c, gizli, px, py, q, a.t, 0, False)
    el = (mx - 215, my + 262)
    aktor(a, a.bas, x, y, s, yon=1.0, bas=7, yat=0, goz="saskin", tut=yerel(x, y, s, (x - 60, y - 230), el))
    buyutec(c, mx, my, 245, ic_, -39)
    yumruk(c, *el, 34, a.bas)
    if a.es:
        aktor(a, a.dost(), 1770, 1010, 1.0, soyle=False, yon=-0.9, goz="saskin")
    c.restore()


@oyun("dusun", "karakter düşünür; düşünce balonunda nesne ve soru işareti çıkar", True)
def dusun(a):
    c = a.c
    kamera(a, 960, 520, 1, 1.05)
    fon(a, o=0)
    aktor(a, a.bas, 640, 1030, 1.34, yon=0.6, yat=0, bas=8 + 3 * sn(a.t * 2), bak=(0.8, -1.2), tut=((-50, -150), (72, -262)))
    q = dusunce(c, 1330, 390, 290, 830, 470, a.y / 0.9)
    if a.n:
        _zemin(c, 1250, 400, 165 * q)
        koy(c, a.n, 1250, 400, 1.2 * q, a.t, 6 * sn(a.t * 2), False)
    if q > 0.3:
        yazi(c, "?", 1500 if a.n else 1330, 480, 230 * min(1, q), "#8b6bff", "#ffffff", 22)
    c.restore()


@oyun("ara", "karakterler kayıp nesneyi ya da saklanan arkadaşı arar; o, çalının arkasından bir görünüp bir kaybolur", True)
def ara(a):
    c = a.c
    kamera(a, 1000, 560, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    bx, cik = 1330, abs(sn(a.t * 1.5)) ** 0.6
    if a.n:
        koy(c, a.n, bx + 40 * sn(a.t), 700 - 190 * cik, 1.15, a.t, 8 * sn(a.t * 3), False)
    else:
        aktor(a, a.dost(), bx, 1080 - 200 * cik, 0.9, False, soyle=False, yon=-0.7, goz="mutlu")
    for dx, dy, r in ((-210, 0, 120), (-90, -70, 140), (70, -80, 150), (210, -10, 125), (0, 20, 150)):
        oval(c, bx + dx, 830 + dy, r, r * 0.86, isik("#7bdc7f", "#3fa854", bx + dx - 30, 790 + dy, r * 1.4))
    for i in range(7):
        koy(c, "cicek", bx - 230 + i * 78, 830 - (i % 3) * 52, 0.2, a.t + i, 0, False)
    q = sn(a.t * 2.2)
    aktor(a, a.bas, 560 + 120 * sn(a.t * 1.1), 900, 1.05, yon=q, bas=6 * q, bak=(q, 0), tut=((-130, -200), (150, -400)), ayak=sn(a.t * 6) * 0.6)
    if len(a.es) > 1:
        aktor(a, a.dost(1), 190, 880, 0.82, soyle=False, yon=-q, tut=((-150, -400), (110, -190)))
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("topla", "karakter düşen nesneleri sepetiyle koşup yakalar", True)
def topla(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.04)
    a.sh.ciz(c, a.t, a.v)
    n, adet = a.n or "elma", 5
    ara_ = max(0.45, (a.sure - 0.8) / adet)
    yer = [560, 1180, 820, 1420, 960]
    i = min(adet - 1, int(a.y / ara_))
    q = yumusak(min(1, (a.y / ara_ - i) * 1.5))
    once = yer[i - 1] if i else 960
    x = once + (yer[i] - once) * q
    for j in range(adet):
        d = (a.y - j * ara_ + 0.35) / ara_
        if 0 < d < 1.0:
            koy(c, n, yer[j], -100 + 690 * d * d, 0.95, a.t, salinim(a.t, j), False)
    dolu = max(0, min(adet, int((a.y + 0.35) / ara_)))
    z = math.exp(-6 * (((a.y + 0.35) / ara_) % 1)) if dolu else 0

    def sepet(cc):
        for j in range(dolu):
            koy(cc, n, -70 + 35 * (j % 5), -238 - (j % 2) * 14, 0.42, 0, j * 40, False)
        cc.save()
        cc.translate(0, -160)
        cc.scale(1.25 + 0.1 * z, 1.05 - 0.12 * z)
        nesne(cc, "sepet", 0)
        cc.restore()
    aktor(a, a.bas, x, 905, 1.08, yat=0, ayak=sn(a.t * 15) if q < 0.98 else 0, zipla=10 * abs(sn(a.t * 15)), goz="mutlu" if z > 0.3 else "acik", bak=(0, -1), tut=((-122, -150), (122, -150)), esya=sepet)
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("ver", "karakter nesneyi arkadaşına verir, paylaşırlar, sevinirler", True)
def ver(a):
    c = a.c
    kamera(a, 960, 560, 1.02, 1.05)
    a.sh.ciz(c, a.t, a.v)
    q = yumusak((a.u - 0.25) / 0.35)
    ox, oy = 790 + 340 * q, 660 - 130 * sn(pi * q)
    k1, k2 = (640, 900, 1.12), (1290, 900, 1.08)
    aktor(a, a.bas, *k1, yon=0.95, yat=0, goz="mutlu" if q > 0.5 else "acik", tut=yerel(*k1, (ox - 90, oy + 40) if q < 0.6 else (760, 640), (ox - 20, oy + 70) if q < 0.6 else (830, 670)))
    tx = max(ox, 1090)
    aktor(a, a.dost(a.tek), *k2, soyle=False, yon=-0.95, yat=0, goz="mutlu", tut=yerel(*k2, (tx + 10, oy + 70), (tx + 100, oy + 40)))
    koy(c, a.n or "hediye", ox, oy, 1.05, a.t, 5 * sn(a.t * 3))
    if q > 0.6:
        kalpler(c, a.t, 960, 470, 7)
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("uzan", "karakter yüksekteki nesneye zıplayarak uzanır ve yakalar", True)
def uzan(a):
    c = a.c
    kamera(a, 960, 480, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    al, q = a.u > 0.72, abs(sn(pi * a.vn))
    zip_, x, ex = (60 if al else 120) * q, 960, 1190
    oy = 210 if not al else 905 - zip_ * 1.05 - 590
    if not al:
        c.drawLine(1800, -120, ex + 30, 90, cizgi("#a5703f", 34))
        for i in range(6):
            oval(c, ex + 40 + i * 92, 70 - i * 30, 84, 52, dolgu("#5fc46a" if i % 2 else "#4fb45a"))
    koy(c, a.n or "elma", ex, oy + (0 if al else 12 * sn(a.t * 3)), 1.15, a.t, 6 * sn(a.t * 2.4))
    eller = ((-190, -440) if al else (-120, -170), (212, -480 - 20 * q * (not al)))
    aktor(a, a.bas, x, 905, 1.05, zipla=zip_, yat=0, bak=(0, -1.3), goz="mutlu" if al else "acik", ezil=0.5 * (1 - 2 * q), tut=eller)
    for i, k in enumerate(a.es[:2]):
        aktor(a, k, (380, 1540)[i], 900, 0.86, soyle=False, yon=(0.8, -0.8)[i], bak=(0, -1), kol=[120, 14, 120, 14], goz="mutlu" if al else "acik")
    if al:
        isiltilar(c, a.t, ex, oy, 230, 130, 7, 21, 56)
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("oyna", "karakterler nesneyi (top, balon...) birbirine atıp tutar", True)
def oyna(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    kim = [a.bas, a.dost()] + ([a.dost(1)] if len(a.es) > 1 else [])
    yer = [(430, 905, 1.05), (1490, 905, 1.0), (960, 850, 0.8)][:len(kim)]
    i, q = int(a.y / 0.95), (a.y / 0.95) % 1
    b, h = yer[i % len(yer)], yer[(i + 1) % len(yer)]
    top = (b[0] + (h[0] - b[0]) * q, 400 - 230 * sn(pi * q))
    for j in sorted(range(len(kim)), key=lambda j: yer[j][1]):
        x, y, s = yer[j]
        atan, tutan = j == i % len(yer) and q < 0.3, j == (i + 1) % len(yer) and q > 0.55
        yon = max(-1.0, min(1.0, (top[0] - x) / 500))
        k = dict(tut=yerel(x, y, s, (x - (190 - 20 * yon) * s, y - 440 * s), (x + (190 + 20 * yon) * s, y - 440 * s))) if atan or tutan else {}
        aktor(a, kim[j], x, y, s, soyle=j == 0, yon=yon, bak=(yon, -0.8), zipla=46 * sn(pi * q / 0.3) if atan else 16 * abs(sn(pi * a.vn)), goz="mutlu" if atan else "acik", **k)
    koy(c, a.n or "top", *top, 0.95, a.t, salinim(a.t, 0) if a.n in (None, "top") else salinim(a.t, 1, 11), False)
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("yap", "karakterler blokları üst üste dizip kule yapar, tepeye nesneyi koyar", True)
def yap(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    renk = ["#ff5d6c", "#ffb52e", "#3ecf8e", "#4aa8ff", "#a97bff"]
    kar_mi = a.n in ("kartopu", "kardanadam", "kar_tanesi") or "kar" in str(a.n or "")
    d = max(0.35, a.sure * 0.14)
    zemin_golge(c, 960, 900, 190)
    for i in range(5):
        q = min(1, max(0, (a.y - i * d) / d))
        if q:
            by = 790 - i * 104 - 460 * (1 - yumusak(q))
            aci = (6 * (1 - q)) + 1.2 * sn(a.t * 3 + i) * i / 2
            c.save()
            c.translate(960 + (i % 2) * 10, by + 52)
            c.rotate(aci)
            g = 230 - i * 22
            if kar_mi:
                # Kar topu yığını: renkli blok değil, üst üste dizilen beyaz kartopları
                oval(c, 0, 0, g / 2, 52, gecis("#ffffff", "#dce9f7", -52, 52))
                oval(c, 0, 0, g / 2, 52, cizgi("#b9d4ee", 4))
                oval(c, -g * 0.16, -14, g * 0.12, 10, dolgu("#ffffff", 230))
            else:
                kutu(c, -g / 2, -52, g, 104, 18, gecis(acik(renk[i], 0.25), renk[i], -52, 52))
                kutu(c, -g / 2 + 16, -40, g - 32, 14, 7, dolgu("#ffffff", 120))
            c.restore()
    bitti = a.y > 5 * d
    if bitti:
        koy(c, a.n or "yildiz", 960, 318, 0.95 * max(0.01, esnek((a.y - 5 * d) / 0.5)), a.t, 6 * sn(a.t * 3))
        isiltilar(c, a.t, 960, 420, 300, 200, 7, 31, 50)
    u = 26 * sn(a.t * 7)
    aktor(a, a.bas, 520, 905, 1.05, yon=0.9, goz="mutlu" if bitti else "acik", **(dict(kol=[124, 14, 124, 14]) if bitti else dict(tut=((70, -205 + u), (180, -245 + u)))))
    aktor(a, a.dost(), 1400, 905, 1.0, soyle=False, yon=-0.9, goz="mutlu" if bitti else "acik", **(dict(kol=[124, 14, 124, 14]) if bitti else dict(tut=((-180, -245 - u), (-70, -205 - u)))))
    a.sh.on(c, a.t, a.v)
    c.restore()



def _yastik_koy(c, x, y, aci, ez=1.0):
    """Kocaman yastık; ez: yere konarken basılma oranı."""
    c.save()
    c.translate(x, y)
    c.rotate(aci)
    c.scale(1 + 0.06 * (1 - ez), ez)
    c.drawPath(yumru(0, 0, 155, 76, 0.85), gecis("#ffffff", "#d6e3ff", -70, 70))
    c.drawPath(yumru(0, 0, 118, 46, 0.85), cizgi("#c3d4f5", 5, 170))
    c.drawPath(yumru(0, 0, 155, 76, 0.85), cizgi("#a9c2ff", 7))
    for sx, sy, r, renk in ((-58, -8, 23, "#ffd84a"), (52, 14, 18, "#ffb3c4")):
        c.save()
        c.translate(sx, sy)
        c.drawPath(yildiz_yolu(r), dolgu(renk))
        c.restore()
    c.restore()


def _yatak_sahnesi(c, a, adim, renkler):
    """Büyük yatak (yan görünüm), bulanık oda fonunun önünde. Adıma göre yatak durumu değişir."""
    zemin_golge(c, 960, 898, 580)
    kutu(c, 330, 470, 80, 330, 30, dolgu("#a86f43"))
    oval(c, 370, 452, 54, 46, dolgu("#c98d5a"))
    for i in range(3):
        c.drawLine(352 + i * 22, 522, 352 + i * 22, 758, cizgi("#8a5a34", 8, 150))
    kutu(c, 1520, 590, 76, 230, 28, dolgu("#a86f43"))
    oval(c, 1558, 576, 50, 42, dolgu("#c98d5a"))
    kutu(c, 380, 730, 1180, 70, 22, dolgu("#c98d5a"))
    for lx in (470, 1420):
        kutu(c, lx, 790, 54, 98, 16, dolgu("#a86f43"))
    kutu(c, 400, 645, 1140, 95, 34, gecis("#ffffff", "#dfe9f7", 645, 740))
    # çarşaf: dalgalı kenar; carsaf adımında karakter süpürdükçe kırışıklar düzleşir
    q = a.u if adim == "carsaf" else 1.0
    p = skia.Path()
    p.moveTo(405, 662)
    for i in range(15):
        p.lineTo(405 + i * 80, 654 + 12 * (1 - q) * sn(i * 1.55 - a.t * 4.5) + 3 * sn(i * 2.6 + a.t * 2))
    p.lineTo(1540, 662)
    p.lineTo(1540, 706)
    p.lineTo(405, 706)
    p.close()
    c.drawPath(p, dolgu("#c9f2dd", 240))
    if q < 0.92:
        for i in range(5):
            x = 560 + i * 210
            c.drawLine(x, 664 + 8 * sn(a.t * 3 + i), x + 72, 680 + 8 * cs(a.t * 3 + i), cizgi("#8fb8a2", 6, int(190 * (1 - q))))
    # yorgan: carsaf adımında ayak ucunda toplanmış, yorgan adımında yayılır, sonra örtülü
    if adim == "carsaf":
        x0 = 1400
    elif adim == "yorgan":
        x0 = 1560 - (200 + 600 * yumusak(a.u))
    else:
        x0 = 800
    boya_ = gecis(renkler[0], renkler[1], 610, 760)
    kutu(c, x0, 610, 1560 - x0, 150, 44, boya_)
    for sx in range(int(x0 + 30), 1545, 58):
        oval(c, sx, 760, 25, 22, dolgu(renkler[1]))
    for yy in (662, 708):
        c.drawLine(x0 + 26, yy, 1536, yy, cizgi("#ffffff", 10, 135))
    for sx, sy in ((900, 662), (1085, 702), (1265, 656), (1425, 696)):
        if sx > x0 + 46:
            c.save()
            c.translate(sx, sy)
            c.drawPath(yildiz_yolu(17), dolgu("#ffd84a"))
            c.restore()
    oval(c, x0 + 16, 688, 25, 64, dolgu(koyu(renkler[1], 0.16)))
    if adim in ("carsaf", "yorgan") and a.u < 0.45:      # ayak ucunda toplanmış yorgan yumrusu
        ku = a.u if adim == "yorgan" else 0.0
        buyu = 1 - 0.55 * (ku / 0.45)
        c.save()
        c.translate(1478, 608)
        c.rotate(-7)
        c.scale(buyu, buyu)
        for dx, dy, r in ((-52, 16, 58), (22, -8, 66), (84, 22, 50)):
            c.drawPath(yumru(dx, dy, r, r * 0.72, 0.8), dolgu(renkler[0]))
            c.drawPath(yumru(dx, dy, r, r * 0.72, 0.8), cizgi(koyu(renkler[1], 0.2), 5, 170))
        c.restore()
    # yastık: yastik adımında yerden kaldırılıp başlığa konur, ötekilerde yerinde
    if adim == "yastik":
        u = yumusak(a.u)
        px, py = 1280 - 680 * u, 840 - 238 * u - 30 * sn(pi * min(1.0, a.u))
        # yastık burada çizilmez: karakter onu önünden taşır, yatakyap karakterden sonra çizer
    else:
        px, py = 640, 602
        _yastik_koy(c, px, py, -5, 1.0)
    if adim == "yatak" and a.u > 0.3:                   # son adım: ayıcık yastığın üstünde
        s = esnek((a.u - 0.3) / 0.45)
        if s > 0.03:
            c.save()
            c.translate(782, 592 - 14 * abs(sn(pi * a.vn)))
            c.rotate(4 * sn(a.t * 3))
            c.scale(s, s)
            oval(c, -31, -54, 17, 17, dolgu("#a86f43"))
            oval(c, 31, -54, 17, 17, dolgu("#a86f43"))
            oval(c, 0, 28, 37, 43, dolgu("#b0793f"))
            oval(c, 0, -22, 39, 36, dolgu("#b0793f"))
            oval(c, 0, 34, 21, 27, dolgu("#ecca9e"))
            oval(c, 0, -12, 19, 14, dolgu("#ecca9e"))
            oval(c, -40, 16, 13, 25, dolgu("#a86f43"))
            oval(c, 40, 16, 13, 25, dolgu("#a86f43"))
            oval(c, -13, -28, 4.5, 5.5, dolgu("#2b2140"))
            oval(c, 13, -28, 4.5, 5.5, dolgu("#2b2140"))
            oval(c, 0, -17, 7, 5, dolgu("#7a4a2b"))
            c.restore()
    return px, py


@oyun("yatakyap", "karakter yatağı toplar: adıma göre çarşafı düzeltir, yorganı üstüne çeker, yastığı başına koyar; nesne adım olur: carsaf/yorgan/yastik/yatak")
def yatakyap(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.05)
    fon(a, o=115)
    adim = a.n if a.n in ("carsaf", "yorgan", "yastik", "yatak") else ("carsaf", "yorgan", "yastik", "yatak")[a.tek % 4]
    renkler = (("#8fd8ff", "#4aa8ff"), ("#ffc2dd", "#ff6fa5"), ("#b5f2cf", "#2fbf71"), ("#ffe29a", "#ff9f1c"))[a.varyant % 4]
    px, py = _yatak_sahnesi(c, a, adim, renkler)
    w = a.t * 6
    if a.es and adim == "yatak":
        aktor(a, a.dost(a.tek), 268, 1022, 0.98, soyle=False, yon=0.7, goz="mutlu", zipla=18 * abs(sn(pi * a.vn + 0.5)), kol=[118, 14, 118, 14])
    elif a.es:
        aktor(a, a.dost(a.tek), 262, 1022, 0.95, soyle=False, yon=0.7, goz="mutlu")
    if adim == "carsaf":
        sag = a.tek % 2 == 0
        hx = 1490 - 600 * a.u if sag else 470 + 600 * a.u
        cx = hx + (205 if sag else -205)
        eller = [(hx, 646 + 9 * sn(w)), (hx + (-150 if sag else 150), 668 - 9 * sn(w))]
        kosan(a, a.bas, cx, 1015, 1.16, 1.3, yon=-0.65 if sag else 0.65, goz="acik", tut=yerel(cx, 1015, 1.16, *eller))
    elif adim == "yorgan":
        x0 = 1560 - (200 + 600 * yumusak(a.u))
        cx = min(1560, x0 + 215)
        eller = [(x0 + 18, 638 + 10 * sn(w)), (x0 + 175, 656 - 10 * sn(w))]
        kosan(a, a.bas, cx, 1015, 1.14, 1.3, yon=-0.6, goz="acik", tut=yerel(cx, 1015, 1.14, *eller))
    elif adim == "yastik":
        cx = 1120 - 340 * a.u
        eller = [(px - 168, py + 58 + 6 * sn(w)), (px + 168, py + 58 - 6 * sn(w))]
        kosan(a, a.bas, cx, 1018, 1.15, 1.1, yon=-0.35, goz="acik", tut=yerel(cx, 1018, 1.15, *eller))
        u2 = yumusak(a.u)
        ez = 1 - 0.16 * esnek((a.u - 0.78) / 0.22) if a.u > 0.78 else 1.0
        _yastik_koy(c, px, py, -14 * (1 - u2) - 4, ez)   # kocaman yastık önde taşınır: karakterin arkasında kaybolmasın
    else:
        aktor(a, a.bas, 1495, 1015, 1.12, yon=-0.4, goz="mutlu", zipla=30 * abs(sn(pi * a.vn)), **ALKIS(a))
        if a.u > 0.45:
            isiltilar(c, a.t, 960, 600, 560, 130, 7, 47, 52)
    c.restore()


@oyun("duygular", "kocaman Luniş yüzü duyguyu gösterir; nesne adım olur: mutlu, uzgun, kizgin, saskin, korkmus")
def duygular(a):
    c = a.c
    kamera(a, 960, 580, 1, 1.04)
    adim = a.n if a.n in ("mutlu", "uzgun", "kizgin", "saskin", "korkmus") else ("mutlu", "uzgun", "kizgin", "saskin", "korkmus")[a.tek % 5]
    _gok = {"mutlu": ("#fff3c9", "#ffe3f0"), "uzgun": ("#b9cfe8", "#dbe9f7"), "kizgin": ("#ffd9b0", "#ffe9d9"), "saskin": ("#e3d9ff", "#f2ecff"), "korkmus": ("#aebfd9", "#d3e2f2")}[adim]
    c.drawRect(skia.Rect.MakeXYWH(0, 0, 1920, 1080), gecis(_gok[0], _gok[1], 0, 1080))
    gx, gy = 960 + (5 * sn(a.t * 16) if adim == "korkmus" else 0), 545
    for yon_ in (-1, 1):
        c.save()
        c.translate(gx + yon_ * 108, gy - 210)
        c.rotate(yon_ * 7 + (4 * sn(a.t * 2) if adim == "kizgin" else 0))
        oval(c, 0, -118, 42, 135, dolgu("#ffffff"))
        oval(c, 0, -110, 22, 95, dolgu("#ffc7dd"))
        c.restore()
    oval(c, gx, gy, 215, 195, dolgu("#ffffff"))
    oval(c, gx, gy, 215, 195, cizgi("#e8d5e5", 6, 110))
    for yon_ in (-1, 1):
        oval(c, gx + yon_ * 138, gy + 60, 34, 24, dolgu("#ffb3c4", 190))
    oval(c, gx, gy + 18, 13, 9, dolgu("#ff8fb2"))
    ex = 82
    if adim == "mutlu":
        for yon_ in (-1, 1):
            p = skia.Path()
            p.moveTo(gx + yon_ * ex - 27, gy - 26)
            p.cubicTo(gx + yon_ * ex - 10, gy - 54, gx + yon_ * ex + 10, gy - 54, gx + yon_ * ex + 27, gy - 26)
            c.drawPath(p, cizgi("#4b3a52", 10))
            c.drawLine(gx + yon_ * ex - 34, gy - 80, gx + yon_ * ex + 30, gy - 88, cizgi("#c9a0b8", 8))
        p = skia.Path()
        p.moveTo(gx - 54, gy + 52)
        p.cubicTo(gx - 20, gy + 94, gx + 20, gy + 94, gx + 54, gy + 52)
        c.drawPath(p, cizgi("#8a4a5a", 11))
        oval(c, gx, gy + 76, 22, 12, dolgu("#ff8fb2"))
        isiltilar(c, a.t, gx, gy - 60, 560, 320, 8, 61, 52)
        kalpler(c, a.t, gx, gy - 250, 5, gen=520, bos=130)
    elif adim == "uzgun":
        for yon_ in (-1, 1):
            oval(c, gx + yon_ * ex, gy - 24, 17, 21, dolgu("#4b3a52"))
            c.drawLine(gx + yon_ * ex - 30, gy - 78, gx + yon_ * ex - 6, gy - 58, cizgi("#c9a0b8", 9))
            q = (a.t * 0.9 + (0 if yon_ > 0 else 0.45)) % 1
            p = skia.Path()
            ty = gy + 14 + 62 * q
            p.moveTo(gx + yon_ * ex, ty)
            p.cubicTo(gx + yon_ * ex - 11, ty + 22, gx + yon_ * ex - 7, ty + 36, gx + yon_ * ex, ty + 42)
            p.cubicTo(gx + yon_ * ex + 7, ty + 36, gx + yon_ * ex + 11, ty + 22, gx + yon_ * ex, ty)
            c.drawPath(p, dolgu("#7cc7ff", int(230 * (1 - q))))
        p = skia.Path()
        p.moveTo(gx - 36, gy + 86)
        p.cubicTo(gx - 12, gy + 56, gx + 12, gy + 56, gx + 36, gy + 86)
        c.drawPath(p, cizgi("#8a4a5a", 10))
        for i in range(14):
            q2 = (a.t * 1.5 + i * 0.17) % 1
            rx = gx - 260 + (i * 97) % 520
            ry = gy - 330 + 300 * q2
            c.drawLine(rx, ry, rx - 10, ry + 26, cizgi("#7cc7ff", 6, int(220 * (1 - q2))))
        oval(c, gx, gy + 252, 300, 34, dolgu("#a8dcf5", 200))
        oval(c, gx - 95, gy + 246, 60, 12, dolgu("#ffffff", 160))
    elif adim == "kizgin":
        for yon_ in (-1, 1):
            oval(c, gx + yon_ * ex, gy - 16, 18, 13, dolgu("#4b3a52"))
            c.drawLine(gx + yon_ * ex - 36, gy - 64, gx + yon_ * ex + 30, gy - 88, cizgi("#4b3a52", 13))
            c.drawLine(gx + yon_ * ex - 25, gy - 42, gx + yon_ * ex + 25, gy - 42, cizgi("#4b3a52", 8))
        p = skia.Path()
        p.moveTo(gx - 44, gy + 80)
        p.lineTo(gx - 18, gy + 62)
        p.lineTo(gx + 4, gy + 80)
        p.lineTo(gx + 26, gy + 62)
        p.lineTo(gx + 44, gy + 78)
        c.drawPath(p, cizgi("#8a4a5a", 9))
        for yon_ in (-1, 1):
            oval(c, gx + yon_ * 208, gy - 150 + 8 * sn(a.t * 7 + yon_), 26, 17, dolgu("#ffffff", 200))
            oval(c, gx + yon_ * 230, gy - 170 + 8 * cs(a.t * 7 + yon_), 17, 12, dolgu("#ffffff", 170))
        for yon_ in (-1, 1):
            fx2, fy2 = gx + yon_ * 252, gy + 96 + 7 * sn(a.t * 9 + yon_ * 2)
            p = skia.Path()
            p.moveTo(fx2 - 26, fy2 + 34)
            p.cubicTo(fx2 - 30, fy2 - 6, fx2 - 6, fy2 - 30, fx2 + 2, fy2 - 52)
            p.cubicTo(fx2 + 16, fy2 - 26, fx2 + 30, fy2 - 2, fx2 + 26, fy2 + 34)
            p.cubicTo(fx2 + 8, fy2 + 46, fx2 - 10, fy2 + 46, fx2 - 26, fy2 + 34)
            p.close()
            c.drawPath(p, dolgu("#ff8a3c", 230))
            oval(c, fx2, fy2 + 12, 11, 16, dolgu("#ffd22e", 230))
    elif adim == "saskin":
        for yon_ in (-1, 1):
            oval(c, gx + yon_ * ex, gy - 26, 27, 31, dolgu("#ffffff"))
            oval(c, gx + yon_ * ex, gy - 26, 27, 31, cizgi("#4b3a52", 6))
            oval(c, gx + yon_ * ex, gy - 20, 10, 12, dolgu("#4b3a52"))
            p = skia.Path()
            p.moveTo(gx + yon_ * ex - 28, gy - 84)
            p.cubicTo(gx + yon_ * ex - 10, gy - 104, gx + yon_ * ex + 12, gy - 104, gx + yon_ * ex + 28, gy - 84)
            c.drawPath(p, cizgi("#c9a0b8", 9))
        oval(c, gx, gy + 68, 17, 22, dolgu("#8a4a5a"))
        c.save()
        c.translate(gx + 222, gy - 195)
        c.drawPath(yildiz_yolu(21), dolgu("#ffd22e"))
        c.restore()
        for sx2, sy2, sr2 in ((gx - 235, gy - 170, 15), (gx + 250, gy + 30, 12), (gx - 260, gy + 70, 11)):
            c.save()
            c.translate(sx2, sy2 + 6 * sn(a.t * 2.4 + sx2))
            c.drawPath(yildiz_yolu(sr2), dolgu("#ffd94a", 230))
            c.restore()
        isiltilar(c, a.t, gx, gy - 40, 620, 380, 6, 67, 48)
    else:
        for yon_ in (-1, 1):
            oval(c, gx + yon_ * ex, gy - 26, 28, 34, dolgu("#ffffff"))
            oval(c, gx + yon_ * ex, gy - 26, 28, 34, cizgi("#4b3a52", 6))
            oval(c, gx + yon_ * ex, gy - 22, 8, 10, dolgu("#4b3a52"))
            for k in range(2):
                oval(c, gx + yon_ * 200, gy - 62 + k * 46 + 6 * sn(a.t * 5 + k), 10, 16, dolgu("#7cc7ff", 210))
        p = skia.Path()
        p.moveTo(gx - 44, gy + 72)
        for k in range(5):
            p.lineTo(gx - 44 + 22 * k, gy + 72 + (10 if k % 2 else -6))
        c.drawPath(p, cizgi("#8a4a5a", 9))
        for yon_ in (-1, 1):
            for k in range(3):
                ly = gy - 90 + k * 90 + 5 * sn(a.t * 10 + k * 2 + yon_)
                c.drawLine(gx + yon_ * 252, ly, gx + yon_ * 278, ly - 22, cizgi("#5b7a99", 7, 200))
        oval(c, gx - 300, gy - 300, 150, 54, dolgu("#8fa5bd", 170))
        oval(c, gx - 210, gy - 322, 96, 44, dolgu("#8fa5bd", 170))
    if a.es:
        aktor(a, a.dost(), 1640, 1015, 0.9, soyle=False, yon=-0.8, goz="mutlu", tut=yerel(1640, 1015, 0.9, (1500, 700), (1700, 760)))
    c.restore()


@oyun("sekiller", "karakter odadaki şekli bulur; nesne adım olur: daire (yuvarlak saat), kare (köşeli pencere), ucgen (sivri çatı), dikdortgen (uzun kitap)")
def sekiller(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=35)
    adim = a.n if a.n in ("daire", "kare", "ucgen", "dikdortgen") else ("daire", "kare", "ucgen", "dikdortgen")[a.tek % 4]
    u = a.u
    oval(c, 960, 985, 560, 70, dolgu("#ffd9ec", 120))
    for i in range(7):
        gx2 = 520 + i * 150
        gy2 = 150 + 18 * sn(i * 1.3)
        if i % 3 == 0:
            oval(c, gx2, gy2, 22, 22, cizgi("#f48fb1", 7, 200))
        elif i % 3 == 1:
            kutu(c, gx2 - 20, gy2 - 20, 40, 40, 8, cizgi("#64b5f6", 7, 200))
        else:
            p = skia.Path()
            p.moveTo(gx2 - 24, gy2 + 18)
            p.lineTo(gx2 + 24, gy2 + 18)
            p.lineTo(gx2, gy2 - 22)
            p.close()
            c.drawPath(p, cizgi("#ffb74d", 7, 200))
    oval(c, 330, 300, 74, 74, dolgu("#cfe3f5", 150))
    kutu(c, 1510, 210, 150, 150, 16, dolgu("#ffe3c2", 140))
    p = skia.Path()
    p.moveTo(1560, 540)
    p.lineTo(1680, 540)
    p.lineTo(1620, 440)
    p.close()
    c.drawPath(p, dolgu("#ffd9ec", 140))
    kutu(c, 295, 610, 90, 135, 10, dolgu("#d8f2d5", 140))
    buyu = esnek(min(1.0, u * 1.8))
    if buyu > 0.05:
        koy(c, adim, 960 + 26 * sn(a.t * 1.5), 515, 2.5 * buyu, a.t, 5 * sn(a.t * 1.2), False)
    for k in range(4):
        ang = a.t * 1.4 + k * pi / 2
        gx, gy = 960 + 218 * cs(ang), 515 + 168 * sn(ang)
        c.drawLine(gx, gy, gx + 34 * cs(ang + 1.57), gy + 26 * sn(ang + 1.57), cizgi("#ffd22e", 9, 200))
    if u > 0.55:
        isiltilar(c, a.t, 960, 515, 460, 340, 7, 71, 50)
    aktor(a, a.bas, 520, 1015, 1.15, yon=0.6, goz="acik", bak=(0.7, -0.4), tut=yerel(520, 1015, 1.15, (790, 640), (620, 770)))
    c.save()
    c.translate(700, 545)
    c.rotate(-24)
    oval(c, 0, 0, 62, 62, dolgu("#ffffff", 110))
    oval(c, 0, 0, 62, 62, cizgi("#7a8aa0", 14))
    c.drawLine(44, 44, 96, 96, cizgi("#a5703f", 18))
    c.restore()
    if a.es:
        aktor(a, a.dost(), 1500, 1015, 0.98, soyle=False, yon=-0.7, goz="mutlu", tut=yerel(1500, 1015, 0.98, (1360, 620), (1560, 780)))
    c.restore()


@oyun("yayagecidi", "karakter yaya geçidinde güvenli geçer; nesne adım olur: bak (önce sola-sağa bakar), tut (arkadaşının elini tutar), gec (beyaz çizgilerden geçer)")
def yayagecidi(a):
    c = a.c
    kamera(a, 960, 580, 1, 1.05)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, 1920, 1080), gecis("#aee2ff", "#e8f7ff", 0, 700))
    for bx, bw, bh, renk in ((60, 220, 420, "#ffd9c2"), (330, 180, 540, "#c2e4ff"), (1420, 200, 480, "#ffe9b3"), (1690, 170, 380, "#d9f2d5")):
        kutu(c, bx, 700 - bh, bw, bh, 14, dolgu(renk))
        for r_ in range(3):
            for s_ in range(2):
                kutu(c, bx + 24 + s_ * (bw // 2 - 8), 730 - bh + r_ * 90, 44, 54, 8, dolgu("#ffffff", 170))
    c.drawRect(skia.Rect.MakeXYWH(0, 720, 1920, 360), dolgu("#8d99b5"))
    c.drawRect(skia.Rect.MakeXYWH(0, 720, 1920, 26), dolgu("#f5f7fc"))
    for i in range(6):
        kutu(c, 300 + i * 230, 795, 120, 205, 10, dolgu("#ffffff", 230))
    oval(c, 1740, 150, 58, 58, dolgu("#ffd94a"))
    for k in range(8):
        ang = k * pi / 4 + a.t * 0.1
        c.drawLine(1740 + 76 * cs(ang), 150 + 76 * sn(ang), 1740 + 106 * cs(ang), 150 + 106 * sn(ang), cizgi("#ffb347", 9))
    for bx2, by2, br in ((420, 170, 70), (1250, 120, 56)):
        oval(c, bx2, by2, br, br * 0.62, dolgu("#ffffff", 230))
        oval(c, bx2 + br * 0.7, by2 + 8, br * 0.62, br * 0.5, dolgu("#ffffff", 230))
    for fx3 in (250, 420, 1560, 1730):
        c.drawLine(fx3, 730, fx3, 700, cizgi("#3da35d", 6))
        oval(c, fx3, 692, 13, 13, dolgu("#ff8fb2"))
        oval(c, fx3 + 16, 706, 10, 10, dolgu("#ffd22e"))
    kutu(c, 1776, 420, 12, 310, 5, dolgu("#5b6a85"))
    kutu(c, 1736, 330, 92, 92, 14, dolgu("#3d95f5"))
    p = skia.Path()
    p.moveTo(1782, 352)
    p.lineTo(1806, 396)
    p.lineTo(1758, 396)
    p.close()
    c.drawPath(p, dolgu("#ffffff"))
    adim = a.n if a.n in ("bak", "tut", "gec") else ("bak", "tut", "gec")[a.tek % 3]
    u = a.u
    if adim == "bak":
        koy(c, "araba", 1950 - ((a.t * 300) % 2200), 880, 1.0, a.t, 0, False)
    else:
        koy(c, "araba", 215, 905, 1.05, a.t, 0, False)
    kutu(c, 150, 300, 16, 460, 7, dolgu("#5b6a85"))
    kutu(c, 118, 230, 80, 190, 22, dolgu("#33405c"))
    oval(c, 158, 272, 21, 21, dolgu("#f5404e"))
    oval(c, 158, 328, 21, 21, dolgu("#ffd22e", 120))
    oval(c, 158, 384, 21, 21, dolgu("#3dbb5b", 120))
    if adim == "gec":
        bx, by, bs = 640 + 640 * yumusak(u), 800 + 205 * u, 1.0 + 0.12 * u
    elif adim == "tut":
        bx, by, bs = 640, 800, 1.0
    else:
        bx, by, bs = 640, 800, 1.0
    bakx = (-0.85 if (a.t % 2.0) < 1.0 else 0.85) if adim == "bak" else 0.55
    bob = 14 * abs(sn(pi * a.vn * 0.9)) if adim == "gec" else 0
    if a.es:
        fx = bx + 245
        fy = by + (2 if adim == "gec" else 0)
        if adim == "tut" or adim == "gec":
            aktor(a, a.dost(), fx, fy, bs * 0.97, yon=-0.55, goz="mutlu", zipla=bob, tut=yerel(fx, fy, bs * 0.97, (fx - 150, by - 150), (fx + 130, fy - 60)))
            aktor(a, a.bas, bx, by, bs, yon=0.55, goz="mutlu", zipla=bob, tut=yerel(bx, by, bs, (bx - 130, by - 60), (bx + 150, by - 150)))
        else:
            aktor(a, a.dost(), fx, fy, bs * 0.97, yon=0.55, goz="acik", bak=(bakx, 0))
            aktor(a, a.bas, bx, by, bs, yon=0.55, goz="acik", bak=(bakx, 0), tut=yerel(bx, by, bs, (bx - 140, by - 90), (bx + 120, by - 80)))
    else:
        aktor(a, a.bas, bx, by, bs, yon=0.55, goz="acik", bak=(bakx, 0))
    if adim == "gec" and u > 0.8:
        isiltilar(c, a.t, bx + 120, by - 320, 320, 180, 6, 83, 48)
    c.restore()


@oyun("oyuncaktopla", "karakter odadaki oyuncakları adım adım toplar; nesne adım olur: bul (kayıp oyuncağı bulur), koy (kutuya koyar), diz (rafa dizer, oda tertemiz)")
def oyuncaktopla(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=35)
    adim = a.n if a.n in ("bul", "koy", "diz") else ("bul", "koy", "diz")[a.tek % 3]
    u = a.u
    oval(c, 760, 970, 520, 64, dolgu("#ffe3b3", 150))
    oval(c, 760, 970, 400, 44, dolgu("#ffd9ec", 120))
    daginik = adim != "diz"
    if daginik:
        koy(c, "top", 380, 945, 0.85, a.t, 0, False)
        koy(c, "kare", 590, 975, 0.8, a.t, 12, False)
        koy(c, "bas_ayi", 790, 950, 0.8, a.t, 0, False)
        koy(c, "sepet", 330, 850, 0.9, a.t, 0, False)
        koy(c, "ucgen", 470, 968, 0.8, a.t, -14, False)
        koy(c, "top", 920, 962, 0.55, a.t, 0, False)
        koy(c, "dikdortgen", 650, 955, 0.7, a.t, 24, False)
    # oyuncak kutusu (sağda)
    bx, by = 1320, 880
    p = skia.Path()
    p.moveTo(bx - 150, by - 60)
    p.lineTo(bx + 150, by - 60)
    p.lineTo(bx + 128, by + 110)
    p.lineTo(bx - 128, by + 110)
    p.close()
    c.drawPath(p, gecis("#ffb37a", "#f0904a", by - 60, by + 110))
    oval(c, bx, by - 62, 150, 26, dolgu("#a86f43"))
    if adim == "koy":
        for i in range(3):
            if u * 3 > i:
                kutu(c, bx - 90 + i * 62, by - 92, 54, 44, 10, dolgu(("#ff5d6c", "#3d95f5", "#ffd22e")[i]))
    # raf (diz adımında)
    kutu(c, 1420, 330, 420, 22, 9, dolgu("#a86f43"))
    kutu(c, 1420, 520, 420, 22, 9, dolgu("#c98d5a"))
    if adim != "diz":
        for i, bk in enumerate(("#ff5d6c", "#3d95f5", "#3dbb5b")):
            kutu(c, 1460 + i * 40, 452, 30, 68, 6, dolgu(bk, 210))
    if adim == "diz":
        koy(c, "bas_ayi", 1520, 300, 0.62, a.t, 0, False)
        koy(c, "top", 1660, 310, 0.62, a.t, 0, False)
        kutu(c, 1480, 438, 34, 80, 7, dolgu("#f5404e"))
        kutu(c, 1522, 438, 34, 80, 7, dolgu("#3d95f5"))
        kutu(c, 1564, 438, 34, 80, 7, dolgu("#ffd22e"))
    if adim == "bul":
        hedef = (1060, 880)
        for k in range(4):
            ang = a.t * 2 + k * pi / 2
            gx, gy = hedef[0] + 95 * cs(ang), hedef[1] + 70 * sn(ang)
            c.drawLine(gx, gy, gx + 26 * cs(ang + 1.57), gy + 20 * sn(ang + 1.57), cizgi("#ffd22e", 9, 210))
        koy(c, "top", hedef[0], hedef[1], 0.9, a.t, 0, False)
        cx = 640
        aktor(a, a.bas, cx, 1020, 1.15, yon=0.65, goz="acik", bak=(0.8, -0.3), tut=yerel(cx, 1020, 1.15, (cx - 170, 800), (820, 795)))
        if a.es:
            aktor(a, a.dost(), 1560, 1015, 0.95, soyle=False, yon=-0.7, goz="mutlu")
    elif adim == "koy":
        cx = 1030
        blok_bas = (760, 660)
        q = yumusak(u)
        blok_x = blok_bas[0] + (bx - 60 - blok_bas[0]) * q
        blok_y = blok_bas[1] + (by - 80 - blok_bas[1]) * q - 130 * sn(pi * q)
        aktor(a, a.bas, cx, 1020, 1.15, yon=-0.3, goz="acik", tut=yerel(cx, 1020, 1.15, (blok_x + 40, blok_y + 30), (cx - 160, 760)))
        koy(c, "kare", blok_x, blok_y, 0.85, a.t, 20 * sn(pi * q), False)
        if a.es:
            aktor(a, a.dost(), 1560, 1015, 0.95, soyle=False, yon=-0.8, goz="mutlu", tut=yerel(1560, 1015, 0.95, (bx + 130, by - 110), (1620, 820)))
        if u > 0.8:
            isiltilar(c, a.t, bx, by - 80, 300, 150, 6, 91, 48)
    else:
        cx = 1290
        ayi_bas = (cx - 120, 700)
        q = yumusak(u)
        ayi_x = ayi_bas[0] + (1520 - ayi_bas[0]) * q
        ayi_y = ayi_bas[1] + (300 - ayi_bas[1]) * q - 120 * sn(pi * q)
        aktor(a, a.bas, cx, 1020, 1.15, yon=0.5, goz="mutlu" if u > 0.7 else "acik", tut=yerel(cx, 1020, 1.15, (ayi_x, ayi_y + 40), (cx - 150, 770)))
        koy(c, "bas_ayi", ayi_x, ayi_y, 0.62, a.t, 0, False)
        if a.es:
            aktor(a, a.dost(), 1690, 1015, 0.95, soyle=False, yon=-0.7, goz="mutlu", **ALKIS(a))
        if u > 0.75:
            isiltilar(c, a.t, 1630, 400, 380, 260, 7, 97, 48)
    c.restore()


@oyun("tohum", "karakter tohumdan çiçeğe büyümeyi gösterir; nesne adım olur: tohum (tohumu toprağa eker), filiz (filiz çıkar, sulanır), cicek (çiçek açar, arı gelir)")
def tohum(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, 1920, 1080), gecis("#bde8ff", "#eaf9ff", 0, 640))
    gx, gy = 1640, 165
    for k in range(8):
        ang = k * pi / 4 + a.t * 0.15
        c.drawLine(gx + 92 * cs(ang), gy + 92 * sn(ang), gx + 130 * cs(ang), gy + 130 * sn(ang), cizgi("#ffb347", 10))
    oval(c, gx, gy, 76, 76, dolgu("#ffd94a"))
    c.drawRect(skia.Rect.MakeXYWH(0, 640, 1920, 440), gecis("#a5714a", "#7d5233", 640, 1080))
    for i in range(26):
        oval(c, 20 + (i * 173) % 1860, 690 + (i * 97) % 340, 16 + (i % 3) * 7, 9, dolgu("#8a5f3c", 150))
    kutu(c, -10, 622, 1940, 28, 12, dolgu("#7ed491"))
    for fx4 in range(60, 1920, 150):
        kutu(c, fx4, 548, 26, 104, 10, dolgu("#c98d5a"))
    kutu(c, -10, 572, 1940, 16, 7, dolgu("#a86f43"))
    kutu(c, -10, 612, 1940, 16, 7, dolgu("#a86f43"))
    adim = a.n if a.n in ("tohum", "filiz", "cicek") else ("tohum", "filiz", "cicek")[a.tek % 3]
    u = a.u
    tx = 880
    for sx2 in (560, 1240):
        p = skia.Path()
        p.moveTo(sx2, 806)
        p.cubicTo(sx2 - 4, 782, sx2 + 4, 766, sx2, 754)
        c.drawPath(p, cizgi("#3da35d", 8))
        oval(c, sx2 - 18, 762, 24, 12, dolgu("#5cc97e"))
        oval(c, sx2 + 18, 758, 24, 12, dolgu("#8fe3a8"))
    oval(c, tx, 812, 27, 21, dolgu("#8a5a34"))
    c.drawPath(yumru(tx, 812, 18, 12, 0.8), cizgi("#5f3d20", 4))
    boy = {"tohum": 8, "filiz": 60 + 170 * yumusak(u), "cicek": 300}[adim]
    if adim != "tohum":
        yukari = 640 - boy
        p = skia.Path()
        p.moveTo(tx, 800)
        p.cubicTo(tx - 18, 800 - boy * 0.35, tx + 16, 640 - boy * 0.6, tx, yukari)
        c.drawPath(p, cizgi("#3da35d", 13))
        for yy, yon_ in ((800 - boy * 0.55, -1), (800 - boy * 0.38, 1)):
            c.save()
            c.translate(tx + yon_ * 6, yy)
            c.rotate(yon_ * -32)
            oval(c, yon_ * 52, 0, 56, 24, dolgu("#5cc97e"))
            c.restore()
        if adim == "filiz":
            for yon_ in (-1, 1):
                c.save()
                c.translate(tx, yukari)
                c.rotate(yon_ * -38)
                oval(c, yon_ * 34, -6, 40, 19, dolgu("#8fe3a8"))
                c.restore()
    if adim == "cicek":
        ac = esnek(min(1.0, u * 1.5))
        cx_, cy_ = tx, 640 - boy
        for k in range(6):
            ang = k * pi / 3 - pi / 2
            c.save()
            c.translate(cx_, cy_)
            c.rotate(ang * 57.3)
            oval(c, 0, -52 * ac, 27, 44 * ac + 4, dolgu("#ff9fb2"))
            c.restore()
        oval(c, cx_, cy_, 27, 27, dolgu("#ffd22e"))
        oval(c, cx_ - 8, cy_ - 6, 4, 5, dolgu("#8a5a34"))
        oval(c, cx_ + 9, cy_ + 2, 4, 5, dolgu("#8a5a34"))
        bx, by = cx_ + 170 * cs(a.t * 1.7), cy_ - 46 + 42 * sn(a.t * 2.3)
        oval(c, bx - 16, by - 18, 15, 9, dolgu("#ffffff", 190))
        oval(c, bx + 10, by - 20, 13, 8, dolgu("#ffffff", 170))
        oval(c, bx, by, 21, 15, dolgu("#ffd22e"))
        c.drawLine(bx - 4, by - 13, bx - 4, by + 13, cizgi("#4b3a52", 6))
        c.drawLine(bx + 8, by - 12, bx + 8, by + 12, cizgi("#4b3a52", 6))
        oval(c, bx + 17, by - 2, 4, 5, dolgu("#4b3a52"))
        for bx3, by3, br3 in ((cx_ - 230, cy_ - 120 + 24 * sn(a.t * 1.9), 16), (cx_ + 260, cy_ - 60 + 20 * cs(a.t * 1.6), 13)):
            oval(c, bx3 - br3, by3, br3, br3 * 0.62, dolgu("#ff9fb2", 230))
            oval(c, bx3 + br3, by3, br3, br3 * 0.62, dolgu("#ffb3c4", 230))
            oval(c, bx3, by3, 5, 9, dolgu("#4b3a52"))
    cx = 1400
    aktor(a, a.bas, cx, 1015, 1.15, yon=-0.5, goz="acik", tut=yerel(cx, 1015, 1.15, (cx - 190, 700), (cx - 110, 830)))
    if adim in ("filiz", "cicek"):
        koy(c, "suluk", cx - 225, 688 + 8 * sn(a.t * 2), 1.25, a.t, -14, False)
        for i in range(7):
            q = (a.t * 1.6 + i * 0.23) % 1
            dx = 930 + (i * 41) % 150
            c.drawLine(dx, 560 + 110 * q, dx, 584 + 110 * q, cizgi("#63b8ff", 7, 210))
    elif adim == "tohum":
        koy(c, "suluk", cx - 170, 800, 1.1, a.t, 0, False)
    if a.es:
        aktor(a, a.dost(), 300, 1015, 0.98, soyle=False, yon=0.7, goz="mutlu")
    c.restore()


@oyun("mevsimler", "ağaç dört mevsimde değişir, karakter mevsim eşyasını taşır; nesne adım olur: ilkbahar, yaz, sonbahar, kis")
def mevsimler(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    adim = a.n if a.n in ("ilkbahar", "yaz", "sonbahar", "kis") else ("ilkbahar", "yaz", "sonbahar", "kis")[a.tek % 4]
    # İlk ns mevsim adımını, sonraki ns'ler taşınan eşyayı taşır. Sabit
    # cicek/dondurma/semsiye yerine planın nesnesini kullan; adım anahtarını
    # eşya olarak çizmeye çalışmayız.
    mevsim_ns = [n for n in (a.ns or []) if n not in ("ilkbahar", "yaz", "sonbahar", "kis")]
    def mevsim_esya(varsayilan):
        return mevsim_ns[0] if mevsim_ns else varsayilan
    gok = {"ilkbahar": ("#a8dcff", "#e3f6ff"), "yaz": ("#8fd4ff", "#d8f4ff"), "sonbahar": ("#ffc98f", "#ffe9c9"), "kis": ("#b9c9dd", "#e8f2fa")}[adim]
    zemin = {"ilkbahar": "#8fe3a8", "yaz": "#6fd36b", "sonbahar": "#d99a5a", "kis": "#f2f8ff"}[adim]
    c.drawRect(skia.Rect.MakeXYWH(0, 0, 1920, 1080), gecis(gok[0], gok[1], 0, 820))
    c.drawRect(skia.Rect.MakeXYWH(0, 820, 1920, 260), dolgu(zemin))
    if adim == "ilkbahar":
        for fx5 in range(90, 1880, 130):
            _yy = 880 + (fx5 % 5) * 22
            oval(c, fx5, _yy, 12, 12, dolgu(("#ff8fb2", "#ffd22e", "#ffffff")[fx5 % 3]))
            c.drawLine(fx5, _yy + 12, fx5, _yy + 28, cizgi("#3da35d", 5))
        for bx4, by4 in ((330, 150), (1500, 110)):
            oval(c, bx4, by4, 84, 42, dolgu("#ffffff", 225))
            oval(c, bx4 + 70, by4 + 14, 62, 34, dolgu("#ffffff", 225))
    elif adim == "yaz":
        for fx5 in range(70, 1900, 110):
            yy5 = 872 + (fx5 % 4) * 34
            c.drawLine(fx5, yy5, fx5 - 12, yy5 - 26, cizgi("#2f8f46", 7))
            c.drawLine(fx5 + 14, yy5, fx5 + 24, yy5 - 30, cizgi("#2f8f46", 7))
    elif adim == "sonbahar":
        for lx5, ly5, lr5 in ((300, 990, 90), (700, 1010, 70), (1250, 995, 84), (1680, 1015, 66)):
            oval(c, lx5, ly5, lr5, lr5 * 0.34, dolgu("#e8843c", 220))
            oval(c, lx5 + 30, ly5 - 10, lr5 * 0.6, lr5 * 0.26, dolgu("#f5a65a", 220))
    else:
        for mx5, my5, mr5 in ((240, 1010, 130), (820, 1025, 100), (1420, 1012, 140), (1820, 1005, 90)):
            oval(c, mx5, my5, mr5, mr5 * 0.36, dolgu("#ffffff", 240))
    if adim in ("yaz", "ilkbahar"):
        gx, gy = 1660, 165
        for k in range(8):
            ang = k * pi / 4 + a.t * 0.12
            c.drawLine(gx + 88 * cs(ang), gy + 88 * sn(ang), gx + 122 * cs(ang), gy + 122 * sn(ang), cizgi("#ffb347", 10))
        oval(c, gx, gy, 72, 72, dolgu("#ffd94a"))
    elif adim == "sonbahar":
        oval(c, 1660, 300, 66, 66, dolgu("#ffb37a"))
    else:
        oval(c, 1660, 165, 58, 58, dolgu("#e8eef4", 200))
    # ağaç
    p = skia.Path()
    p.moveTo(912, 845)
    p.lineTo(938, 560)
    p.lineTo(982, 560)
    p.lineTo(1008, 845)
    p.close()
    c.drawPath(p, dolgu("#8a5a34"))
    c.drawLine(950, 650, 855, 540, cizgi("#8a5a34", 22))
    c.drawLine(965, 620, 1065, 520, cizgi("#8a5a34", 22))
    yaprak = {"ilkbahar": "#8fe3a8", "yaz": "#3da35d", "sonbahar": "#f0904a", "kis": "#2f7d4f"}[adim]
    for dx, dy, r in ((-140, 40, 96), (0, -50, 122), (140, 40, 96), (0, 60, 112)):
        oval(c, 960 + dx, 350 + dy, r, r * 0.9, dolgu(yaprak))
    if adim == "ilkbahar":
        for i in range(13):
            oval(c, 800 + (i * 127) % 330, 250 + (i * 83) % 230, 15, 12, dolgu("#ffb3c4"))
    elif adim == "yaz":
        for i, (dx, dy) in enumerate(((-90, 10), (60, -40), (120, 50), (-30, 80), (30, 30))):
            oval(c, 960 + dx, 350 + dy, 13, 13, dolgu("#f5404e"))
    elif adim == "sonbahar":
        for i in range(11):
            q = (a.t * 0.55 + i * 0.19) % 1
            lx = 800 + (i * 149) % 340 + 40 * sn(a.t * 2 + i)
            ly = 300 + 520 * q
            c.save()
            c.translate(lx, ly)
            c.rotate(a.t * 160 + i * 60)
            oval(c, 0, 0, 17, 11, dolgu(("#f0904a", "#e5485a", "#ffd22e")[i % 3]))
            c.restore()
    else:
        for dx, dy, r in ((-140, 8, 96), (0, -72, 122), (140, 8, 96), (0, 38, 112)):
            oval(c, 960 + dx, 350 + dy - 24, r, r * 0.55, dolgu("#ffffff", 225))
        for i in range(22):
            q = (a.t * 0.7 + i * 0.13) % 1
            oval(c, 60 + (i * 191) % 1800, 40 + 760 * q, 7, 7, dolgu("#ffffff", 220))
    # karakterler ve mevsim eşyası
    cx, cy, s = 420, 1015, 1.12
    jit = 3 * sn(a.t * 14) if adim == "kis" else 0
    aktor(a, a.bas, cx + jit, cy, s, yon=0.6, goz="mutlu", tut=yerel(cx + jit, cy, s, (cx + 180, 700), (cx - 140, 780)))
    if adim == "ilkbahar":
        koy(c, mevsim_esya("cicek"), cx + 195, 690, 0.9, a.t, 0, False)
    elif adim == "yaz":
        koy(c, mevsim_esya("dondurma"), cx + 195, 680, 1.1, a.t, -10, False)
    elif adim == "sonbahar":
        koy(c, mevsim_esya("semsiye"), cx + 210, 560, 1.5, a.t, -8 + 4 * sn(a.t * 2), False)
    else:
        secili_esya = mevsim_esya("")
        if secili_esya:
            koy(c, secili_esya, cx + 195, 680, 1.1, a.t, -10, False)
        else:
            kutu(c, cx - 108, 636, 216, 52, 24, dolgu("#f5404e"))
            kutu(c, cx + 58, 678, 46, 112, 18, dolgu("#f5404e"))
            kutu(c, cx + 58, 716, 46, 14, 6, dolgu("#ffffff"))
            kutu(c, cx + 58, 752, 46, 14, 6, dolgu("#ffffff"))
    if a.es:
        fx = 1560
        aktor(a, a.dost(), fx, cy, s * 0.95, soyle=False, yon=-0.65, goz="mutlu")
        if adim == "yaz":
            koy(c, "top", fx - 170, 720, 0.8, a.t, a.t * 120 % 360, False)
        elif adim == "sonbahar":
            koy(c, "cicek", fx - 160, 715, 0.85, a.t, 20, False)
    c.restore()


@oyun("suici", "çiçek susuzluktan boynunu büker, Luniş su içer ve çiçeğe su verir; nesne adım olur: solgun (çiçeğin boynu bükük), ic (su içer), cicek (çiçeğe su verir, çiçek canlanır)")
def suici(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=35)
    adim = a.n if a.n in ("solgun", "ic", "cicek") else ("solgun", "ic", "cicek")[a.tek % 3]
    u = a.u
    for fx6 in range(50, 1920, 170):
        kutu(c, fx6, 618, 24, 110, 9, dolgu("#d9b48a"))
    kutu(c, -10, 648, 1940, 15, 6, dolgu("#c9a06a"))
    kutu(c, -10, 692, 1940, 15, 6, dolgu("#c9a06a"))
    oval(c, 1680, 150, 52, 52, dolgu("#ffd94a"))
    for fx6 in range(110, 1900, 150):
        yy6 = 930 + (fx6 % 4) * 26
        c.drawLine(fx6, yy6, fx6 - 10, yy6 - 22, cizgi("#2f8f46", 6))
        oval(c, fx6 + 26, yy6 - 16, 9, 9, dolgu("#ffb3c4", 220))
    zemin_golge(c, 430, 975, 150)
    # saksı + bükük/gövde
    p = skia.Path()
    p.moveTo(382, 830)
    p.lineTo(478, 830)
    p.lineTo(462, 948)
    p.lineTo(398, 948)
    p.close()
    c.drawPath(p, gecis("#e89a6a", "#c9734a", 830, 948))
    egim = -120 if adim == "solgun" else (-120 + 120 * yumusak(u) if adim == "cicek" else -120)
    sapx, sapy = 430 + egim * 0.55, 800 - 165 + (26 if adim == "solgun" else 0)
    p = skia.Path()
    p.moveTo(430, 832)
    p.cubicTo(430 + egim * 0.3, 760, sapx, sapy + 60, sapx, sapy)
    c.drawPath(p, cizgi("#3da35d", 12))
    c.save()
    c.translate(sapx, sapy)
    c.rotate(egim * 0.32)
    for k in range(6):
        ang = k * pi / 3
        oval(c, 34 * cs(ang), 34 * sn(ang), 24, 24, dolgu("#ffb3c4" if adim != "solgun" else "#e8a0a0"))
    oval(c, 0, 0, 21, 21, dolgu("#ffd22e" if adim != "solgun" else "#d9b45a"))
    c.restore()
    if adim == "cicek" and u > 0.45:
        isiltilar(c, a.t, sapx, sapy, 240, 180, 6, 103, 48)
        bx6, by6 = sapx + 130 + 50 * cs(a.t * 1.8), sapy - 40 + 30 * sn(a.t * 2.4)
        oval(c, bx6 - 20, by6, 20, 13, dolgu("#8fd0ff", 230))
        oval(c, bx6 + 20, by6, 20, 13, dolgu("#a8dcf5", 230))
        oval(c, bx6, by6, 6, 11, dolgu("#4b3a52"))
    cx, cy, s = 1080, 1015, 1.15
    if adim == "solgun":
        aktor(a, a.bas, cx, cy, s, yon=-0.7, goz="acik", bak=(-0.8, 0.2), tut=yerel(cx, cy, s, (cx - 200, 780), (cx + 140, 830)))
        koy(c, "bardak", cx - 215, 770, 0.95, a.t, 8, False)
    elif adim == "ic":
        aktor(a, a.bas, cx, cy, s, yon=-0.35, goz="kapali", yat=-7 * yumusak(u), tut=yerel(cx, cy, s, (cx + 90, 600), (cx - 150, 800)))
        koy(c, "bardak", cx + 55, 572, 1.05, a.t, -12 - 22 * yumusak(u), False)
    else:
        aktor(a, a.bas, cx, cy, s, yon=-0.6, goz="mutlu", tut=yerel(cx, cy, s, (cx - 300, 560), (cx + 150, 810)))
        koy(c, "bardak", cx - 315, 548, 1.05, a.t, 155, False)
        for i in range(6):
            q = (a.t * 1.7 + i * 0.19) % 1
            dx = 700 + (i * 37) % 110
            c.drawLine(dx, 590 + 120 * q, dx, 612 + 120 * q, cizgi("#63b8ff", 7, 210))
    if a.es:
        fx = 1540
        aktor(a, a.dost(), fx, cy, s * 0.96, soyle=False, yon=-0.7, goz="mutlu")
        if adim == "cicek":
            koy(c, "suluk", fx - 180, 715, 1.1, a.t, -10, False)
    c.restore()


@oyun("sihirlikelime", "sihirli kapı doğru sözle açılır; nesne adım olur: lutfen, tesekkur, ozur, gunaydin (doğru söz söylendikçe kapı biraz daha açılır)")
def sihirlikelime(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=30)
    adim = a.n if a.n in ("lutfen", "tesekkur", "ozur", "gunaydin") else ("lutfen", "tesekkur", "ozur", "gunaydin")[a.tek % 4]
    sira_ = ("lutfen", "tesekkur", "ozur", "gunaydin").index(adim)
    aci = min(1.0, 0.42 + sira_ * 0.16 + 0.16 * yumusak(a.u))
    oval(c, 960, 945, 340, 42, dolgu("#e58aa5", 200))
    oval(c, 960, 945, 250, 30, dolgu("#f3b8cc", 200))
    for px6 in (610, 1310):
        kutu(c, px6 - 42, 800, 84, 110, 14, dolgu("#e07a4a"))
        oval(c, px6, 782, 44, 18, dolgu("#8a5a34"))
        for dx6, dy6, dc6 in ((-24, -26, "#ff8fb2"), (0, -40, "#ffd22e"), (24, -24, "#a8dcf5")):
            oval(c, px6 + dx6, 800 + dy6, 15, 15, dolgu(dc6))
    kutu(c, 700, 180, 520, 720, 30, dolgu("#c98d5a"))
    kutu(c, 700, 180, 520, 720, 30, cizgi("#a86f43", 10))
    gen = 430 * aci
    if gen > 6:
        p = skia.Path()
        p.moveTo(762, 218)
        p.lineTo(762 + gen, 218)
        p.lineTo(762 + gen + 66, 884)
        p.lineTo(762, 884)
        p.close()
        c.drawPath(p, dolgu("#ffe9a8", 225))
    kanat_w = 430 * (1 - aci * 0.82)
    p = skia.Path()
    p.moveTo(762, 218)
    p.lineTo(762 + kanat_w, 248)
    p.lineTo(762 + kanat_w, 856)
    p.lineTo(762, 884)
    p.close()
    c.drawPath(p, gecis("#c98d5a", "#a86f43", 218, 884))
    oval(c, 762 + kanat_w - 42, 560, 17, 17, dolgu("#ffd22e"))
    oval(c, 762 + kanat_w - 42, 560, 17, 17, cizgi("#c98d4a", 5))
    kilit_x = 762 + gen + 30
    if gen > 30:
        oval(c, kilit_x, 560, 30, 40, dolgu("#ffd22e"))
        oval(c, kilit_x, 552, 9, 13, dolgu("#5a4020"))
    oval(c, 960, 252, 62, 62, cizgi("#5a9e46", 16, 220))
    for k in range(6):
        ang = k * pi / 3 + 0.4
        oval(c, 960 + 62 * cs(ang), 252 + 62 * sn(ang), 13, 13, dolgu("#ff8fb2"))
    if gen > 170:
        for rx6, ry6 in ((830, 300), (960, 260), (1090, 300)):
            p = skia.Path()
            p.moveTo(rx6, ry6)
            p.lineTo(rx6 + 90, ry6 + 300)
            p.lineTo(rx6 - 30, ry6 + 300)
            p.close()
            c.drawPath(p, dolgu("#ffecb3", 64))
    cx = 430
    aktor(a, a.bas, cx, 1015, 1.18, yon=0.6, goz="mutlu", tut=yerel(cx, 1015, 1.18, (cx - 150, 760), (cx + 170, 600)))
    bx, by = 430, 295
    kutu(c, bx - 118, by - 102, 236, 148, 46, dolgu("#ffffff"))
    p = skia.Path()
    p.moveTo(bx + 6, by + 40)
    p.lineTo(bx + 84, by + 40)
    p.lineTo(cx + 118, 478)
    p.close()
    c.drawPath(p, dolgu("#ffffff"))
    if adim in ("lutfen", "tesekkur"):
        koy(c, "kalp", bx, by - 28, 1.0 if adim == "lutfen" else 1.25, a.t, 6 * sn(a.t * 3), False)
        if adim == "tesekkur":
            isiltilar(c, a.t, bx, by - 30, 240, 130, 6, 107, 46)
    elif adim == "ozur":
        koy(c, "cicek", bx, by - 24, 0.95, a.t, 0, False)
    else:
        koy(c, "gunes", bx, by - 26, 0.95, a.t, a.t * 30 % 360, False)
    if a.es:
        fx = 1560
        aktor(a, a.dost(), fx, 1015, 0.98, soyle=False, yon=-0.75, goz="mutlu", tut=yerel(fx, 1015, 0.98, (fx - 140, 720), (fx + 120, 800)))
        c.save()
        c.translate(fx - 155, 712 + 6 * sn(a.t * 2))
        c.rotate(-18)
        oval(c, 0, 0, 21, 21, cizgi("#e8b06a", 11))
        c.drawLine(14, 8, 62, 30, cizgi("#e8b06a", 11))
        c.drawLine(48, 24, 48, 42, cizgi("#e8b06a", 9))
        c.drawLine(62, 30, 62, 46, cizgi("#e8b06a", 9))
        c.restore()
    if aci > 0.9:
        kalpler(c, a.t, 980, 430, 6, gen=400, bos=150)
    c.restore()


@oyun("evguvenligi", "evdeki tehlikelerden uzak durma; nesne adım olur: priz (prize dokunma), tencere (sıcak tencereye dokunma), ilac (ilaçlardan uzak dur), kaygan (kaygan zemine dikkat et)")
def evguvenligi(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=40)
    adim = a.n if a.n in ("priz", "tencere", "ilac", "kaygan") else ("priz", "tencere", "ilac", "kaygan")[a.tek % 4]
    _u, _w = a.u, a.t * 6
    cx = 620
    if adim == "priz":
        kutu(c, 1120, 420, 320, 340, 36, dolgu("#ffffff", 235))
        kutu(c, 1120, 420, 320, 340, 36, cizgi("#d3e4f2", 8))
        oval(c, 1150, 450, 9, 9, dolgu("#9fb3ca"))
        oval(c, 1410, 450, 9, 9, dolgu("#9fb3ca"))
        oval(c, 1280, 590, 230, 190, dolgu("#ffe9a8", 60))
        koy(c, "priz", 1280, 590, 2.7, a.t, 0, False)
        if sn(a.t * 5) > 0:
            p = skia.Path()
            p.moveTo(1470, 380)
            p.lineTo(1420, 470)
            p.lineTo(1462, 470)
            p.lineTo(1408, 560)
            p.lineTo(1490, 458)
            p.lineTo(1446, 458)
            p.lineTo(1500, 380)
            p.close()
            c.drawPath(p, dolgu("#ffd22e"))
        aktor(a, a.bas, cx, 1015, 1.18, yon=0.65, goz="acik", bak=(0.8, -0.1), tut=yerel(cx, 1015, 1.18, (cx + 250, 560), (cx + 240, 710)))
    elif adim == "tencere":
        kutu(c, 1040, 812, 520, 150, 18, dolgu("#8a97a8"))
        kutu(c, 1040, 812, 520, 26, 12, dolgu("#aebfd2"))
        for fx7 in (1180, 1280, 1380):
            oval(c, fx7, 820, 30, 13, dolgu("#f2703c", 200 + int(40 * sn(a.t * 7 + fx7))))
        p = skia.Path()
        p.moveTo(1110, 640)
        p.lineTo(1450, 640)
        p.lineTo(1418, 820)
        p.lineTo(1142, 820)
        p.close()
        c.drawPath(p, gecis("#b9c9dd", "#8fa5bd", 640, 820))
        oval(c, 1280, 642, 172, 30, dolgu("#d7e6f5"))
        oval(c, 1280, 626, 84, 20, dolgu("#5b6a85"))
        for sx in (1180, 1280, 1380):
            p = skia.Path()
            p.moveTo(sx, 612)
            p.cubicTo(sx - 22, 566, sx + 22, 536, sx, 492)
            c.drawPath(p, cizgi("#aebfd2", 13, 210))
            oval(c, sx, 472 + 8 * sn(a.t * 3 + sx), 20, 15, dolgu("#ffffff", 150))
        aktor(a, a.bas, cx, 1015, 1.18, yon=0.65, goz="acik", bak=(0.7, -0.2), yat=-6, tut=yerel(cx, 1015, 1.18, (cx + 210, 590), (cx + 190, 740)))
    elif adim == "ilac":
        kutu(c, 1010, 380, 540, 330, 24, dolgu("#ffffff", 150))
        kutu(c, 1010, 380, 540, 330, 24, cizgi("#d3e4f2", 8))
        kutu(c, 1690, 430, 120, 120, 16, dolgu("#ffffff"))
        kutu(c, 1732, 460, 36, 62, 8, dolgu("#f5404e"))
        kutu(c, 1718, 474, 64, 36, 8, dolgu("#f5404e"))
        kutu(c, 1040, 560, 480, 24, 10, dolgu("#a86f43"))
        for i, (sx, renk, boy) in enumerate(((1120, "#ffffff", 110), (1260, "#ffb37a", 88), (1390, "#ff8fb2", 124))):
            kutu(c, sx - 32, 560 - boy, 64, boy, 14, dolgu(renk))
            kutu(c, sx - 20, 560 - boy - 26, 40, 28, 10, dolgu("#f5404e" if i == 0 else "#5b7a99"))
            kutu(c, sx - 32, 512 - boy // 2, 64, 24, 8, dolgu("#ffffff", 190))
        c.save()
        c.translate(1280, 760)
        p = skia.Path()
        p.arcTo(skia.Rect.MakeXYWH(-52, -86, 104, 104), 180, 180, False)
        c.drawPath(p, cizgi("#c98d4a", 20))
        kutu(c, -62, -14, 124, 104, 20, dolgu("#e8b06a"))
        oval(c, 0, 26, 15, 19, dolgu("#8a5a34"))
        c.restore()
        aktor(a, a.bas, cx, 1015, 1.18, yon=0.65, goz="acik", bak=(0.85 * sn(a.t * 3.4), -0.1), tut=yerel(cx, 1015, 1.18, (cx + 240, 580), (cx - 150, 790)))
    else:
        oval(c, 1280, 935, 270, 48, dolgu("#a8dcf5", 230))
        oval(c, 1230, 922, 90, 16, dolgu("#ffffff", 200))
        kutu(c, 1170, 788, 190, 150, 18, dolgu("#ffd22e"))
        kutu(c, 1170, 788, 190, 150, 18, cizgi("#d99a00", 9))
        p = skia.Path()
        p.moveTo(1265, 812)
        p.cubicTo(1244, 846, 1240, 858, 1240, 872)
        p.cubicTo(1240, 892, 1254, 904, 1265, 904)
        p.cubicTo(1276, 904, 1290, 892, 1290, 872)
        p.cubicTo(1290, 858, 1286, 846, 1265, 812)
        p.close()
        c.drawPath(p, dolgu("#3d8bff"))
        for dx7, dy7 in ((1180, 880), (1240, 860), (1330, 884), (1390, 866)):
            oval(c, dx7, dy7, 8, 12, dolgu("#8fd6fb", 220))
        for dx7 in range(1140, 1430, 58):
            c.drawLine(dx7, 952, dx7 + 30, 952, cizgi("#ffd22e", 8, 230))
        oval(c, 1312, 918, 16, 7, dolgu("#3d8bff", 200))
        oval(c, 1218, 924, 12, 6, dolgu("#3d8bff", 200))
        aktor(a, a.bas, cx + 10 * sn(a.t * 2.2), 1015, 1.18, yon=0.6, goz="acik", tut=yerel(cx, 1015, 1.18, (cx - 250, 560), (cx + 260, 545)))
    if a.es:
        aktor(a, a.dost(), 1720, 1015, 0.95, soyle=False, yon=-0.8, goz="acik" if adim in ("priz", "kaygan") else "mutlu")
    c.restore()


@oyun("kuleyik", "karakter blok kule kurar, kule yıkılır, tekrar dener; nesne adım olur: kur (kuleyi kurar), yikil (kule devrilir), tekrar (sil baştan daha büyük kurar)")
def kuleyik(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=25)
    adim = a.n if a.n in ("kur", "yikil", "tekrar") else ("kur", "yikil", "tekrar")[a.tek % 3]
    u = a.u
    zemin_golge(c, 960, 985, 440)
    oval(c, 960, 985, 470, 58, dolgu("#bfe3ff", 200))
    oval(c, 960, 985, 360, 42, dolgu("#8fd0ff", 180))
    for sx8, sy8, sr8 in ((560, 970, 20), (1380, 975, -14), (1480, 962, 30)):
        c.save()
        c.translate(sx8, sy8)
        c.rotate(sr8)
        kutu(c, -34, -30, 68, 60, 12, dolgu("#9457eb", 230))
        c.restore()
    renkler = ("#ff5d6c", "#ffd22e", "#3d95f5", "#3dbb5b", "#ff9f1c", "#9457eb", "#ff8fb2", "#63c7d8")
    n_blok = 8 if adim == "tekrar" else 6
    bx0, by0 = 960, 945
    def blok_hedef(i):
        col, row = i % 2, i // 2
        return bx0 + (col - 0.5) * 118 + (12 if row % 2 else -10), by0 - 58 - row * 104
    for i in range(n_blok):
        tx, ty = blok_hedef(i)
        x, y, rot = tx, ty, 0
        if adim == "kur":
            q = min(1.0, max(0.0, u * 1.7 - i * 0.16))
            if q <= 0:
                continue
            y = ty - (1 - q) * (1 - q) * 430
            rot = 20 * (1 - q) * (1 if i % 2 else -1)
        elif adim == "yikil":
            yon_ = 1 if i % 2 else -1
            k = u * u
            sal = sn(pi * min(1.0, u * 1.5)) * i * 2.2
            x, y, rot = tx + sal + yon_ * k * (80 + i * 30), ty + k * (170 - i * 16), yon_ * k * (50 + i * 22)
        c.save()
        c.translate(x, y)
        c.rotate(rot)
        kutu(c, -57, -52, 114, 104, 16, dolgu(renkler[i % len(renkler)]))
        c.drawPath(yildiz_yolu(17), dolgu("#ffffff", 200))
        c.restore()
    if adim == "tekrar" and u > 0.3:
        konfeti(c, a.t, 42, 17)
        c.save()
        c.translate(1031, 520)
        c.rotate(4 * sn(a.t * 3))
        c.drawLine(0, 0, 0, -74, cizgi("#8a5a34", 7))
        p = skia.Path()
        p.moveTo(0, -74)
        p.lineTo(52, -58)
        p.lineTo(0, -42)
        p.close()
        c.drawPath(p, dolgu("#f5404e"))
        c.restore()
    cx = 540
    if adim == "kur":
        i_ = min(n_blok - 1, int(u * n_blok * 0.9))
        tx, ty = blok_hedef(i_)
        aktor(a, a.bas, cx, 1015, 1.15, yon=0.65, goz="acik", bak=(0.7, -0.5), tut=yerel(cx, 1015, 1.15, (tx - 60, ty - 30), (cx + 120, 800)))
    elif adim == "yikil":
        aktor(a, a.bas, cx, 1015, 1.15, yon=0.65, goz="saskin", bak=(0.7, -0.4), tut=yerel(cx, 1015, 1.15, (cx + 120, 470), (cx + 190, 480)))
    else:
        aktor(a, a.bas, cx, 1015, 1.15, yon=0.6, goz="mutlu", zipla=26 * abs(sn(pi * a.vn)), **ALKIS(a))
    if a.es:
        fx = 1440
        if adim == "yikil":
            aktor(a, a.dost(), fx, 1015, 0.98, soyle=False, yon=-0.75, goz="saskin", tut=yerel(fx, 1015, 0.98, (fx - 140, 490), (fx - 210, 500)))
        elif adim == "tekrar":
            aktor(a, a.dost(), fx, 1015, 0.98, soyle=False, yon=-0.75, goz="mutlu", **ALKIS(a))
        else:
            aktor(a, a.dost(), fx, 1015, 0.98, soyle=False, yon=-0.75, goz="mutlu")
    c.restore()


@oyun("hapsir", "karakter hapşırırken doğru davranır; nesne adım olur: hapsu (mendili tutar), dirsek (dirseğine saklar), mendil (mendili çöpe atar), yika (ellerini yıkar)")
def hapsir(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, "banyo" if a.n == "yika" else None, o=30)
    adim = a.n if a.n in ("hapsu", "dirsek", "mendil", "yika") else ("hapsu", "dirsek", "mendil", "yika")[a.tek % 4]
    u, w = a.u, a.t * 6
    cx, cy, s = 800, 1025, 1.3
    if adim == "hapsu":
        aktor(a, a.bas, cx, cy, s, yon=0.35, goz="kapali", tut=yerel(cx, cy, s, (cx + 150, 560), (cx - 170, 760)))
        koy(c, "mendil", cx + 168, 548, 1.5, a.t, -12, False)
        for i in range(7):
            q = min(1.0, u * 1.3)
            x = cx + 230 + q * 320 + (i % 3) * 24
            y = 500 + (i * 53) % 170
            al = int(215 * (1 - q * 0.55))
            oval(c, x, y, 13, 13, dolgu("#6fd36b", al))
            oval(c, x - 6, y - 6, 5, 5, dolgu("#4da34d", al))
            oval(c, x + 8, y + 4, 5, 5, dolgu("#4da34d", al))
        for k in range(5):
            ang = -0.5 + k * 0.28
            c.drawLine(cx + 210, 520 + k * 22, cx + 210 + 44 * cs(ang), 520 + k * 22 + 44 * sn(ang), cizgi("#ffd22e", 7, 210))
    elif adim == "dirsek":
        aktor(a, a.bas, cx, cy, s, yon=0.3, goz="kapali", yat=8 * sn(a.t * 2.5), tut=yerel(cx, cy, s, (cx - 10, 615), (cx + 200, 665)))
        koy(c, "mendil", cx + 130, 612, 1.15, a.t, 26, False)
        for i in range(4):
            q = min(1.0, u * 1.2)
            x = cx + 250 + q * 60
            y = 520 + (i * 61) % 130
            oval(c, x, y, 11, 11, dolgu("#6fd36b", int(160 * (1 - q))))
        for k in range(3):
            p = skia.Path()
            p.arcTo(skia.Rect.MakeXYWH(cx + 60 + k * 26, 560 - k * 8, 90, 90), -40, 120, False)
            c.drawPath(p, cizgi("#8fd0ff", 6, 170))
    elif adim == "mendil":
        aktor(a, a.bas, cx, cy, s, yon=0.55, goz="acik", tut=yerel(cx, cy, s, (cx + 330, 690), (cx - 160, 780)))
        bx, by = 1420, 905
        p = skia.Path()
        p.moveTo(bx - 95, by - 60)
        p.lineTo(bx + 95, by - 60)
        p.lineTo(bx + 74, by + 95)
        p.lineTo(bx - 74, by + 95)
        p.close()
        c.drawPath(p, gecis("#aebfd2", "#8fa5bd", by - 60, by + 95))
        oval(c, bx, by - 62, 96, 24, dolgu("#5b6a85"))
        oval(c, bx, by - 64, 70, 15, dolgu("#33405c"))
        q = yumusak(u)
        mx = (cx + 330) + (bx - (cx + 330)) * q
        my = 690 + (by - 90 - 690) * q - 150 * sn(pi * q)
        for dx, dy, r in ((-18, 4, 20), (6, -10, 24), (20, 8, 17)):
            oval(c, mx + dx, my + dy, r, r * 0.85, dolgu("#ffffff"))
        c.drawPath(yumru(mx, my, 30, 24, 0.7), cizgi("#c9d9ee", 4))
        if u > 0.75:
            oval(c, bx - 30, by - 78, 26, 20, dolgu("#ffffff"))
            oval(c, bx + 24, by - 82, 20, 16, dolgu("#ffffff"))
        if u > 0.8:
            isiltilar(c, a.t, bx, by - 90, 240, 130, 6, 113, 46)
    else:
        sx = cx + 620 * yumusak(u)
        aktor(a, a.bas, sx, cy, s, yon=0.5, goz="mutlu" if u > 0.6 else "acik", tut=yerel(sx, cy, s, (sx + 150, 735 + 10 * sn(w)), (sx + 330, 735 - 10 * sn(w))))
        bx2 = 1520
        kutu(c, bx2 - 54, 800, 108, 200, 20, gecis("#ffffff", "#d3e4f2", 800, 1000))
        oval(c, bx2, 778, 168, 44, dolgu("#ffffff"))
        oval(c, bx2, 774, 128, 30, dolgu("#cfe7fa"))
        oval(c, bx2, 560, 150, 110, dolgu("#d9eefb", 220))
        oval(c, bx2, 560, 150, 110, cizgi("#9fb3ca", 8))
        c.drawLine(bx2 - 120, 560, bx2 + 40, 470, cizgi("#ffffff", 10, 160))
        kutu(c, bx2 + 120, 720, 34, 62, 10, dolgu("#8fd0ff"))
        kutu(c, bx2 + 128, 694, 18, 28, 7, dolgu("#f5404e"))
        kutu(c, bx2 - 214, 640, 48, 120, 12, dolgu("#ffb3c4"))
        p = skia.Path()
        p.moveTo(bx2 - 66, 770)
        p.cubicTo(bx2 - 66, 668, bx2 + 30, 664, bx2 + 54, 700)
        c.drawPath(p, cizgi("#9fb3ca", 20))
        kutu(c, bx2 - 76, 754, 20, 44, 8, dolgu("#9fb3ca"))
        if u > 0.3:
            for i in range(7):
                q = (a.t * 1.8 + i * 0.25) % 1
                c.drawLine(bx2 + 30, 712 + 66 * q, bx2 + 30, 736 + 66 * q, cizgi("#8fd6fb", 7, 210))
            kopuk(c, bx2 - 30, 788, 54 * min(1.0, u * 1.6), a.t, 1, 131, 8)
            kopuk(c, bx2 + 58, 792, 42 * min(1.0, u * 1.6), a.t, 1, 132, 7)
        koy(c, "mendil", bx2 + 150, 758, 0.85, a.t, 0, False)
    if a.es:
        fx = 330
        aktor(a, a.dost(), fx, 1022, 1.0, soyle=False, yon=0.7, goz="mutlu")
        if adim == "hapsu":
            koy(c, "mendil", fx + 165, 750, 1.1, a.t, -6, False)
    c.restore()


@oyun("sirabekle", "çocuklar kaydırak sırasında bekler; nesne adım olur: bekle (sırada sabırla bekler), kay (öndeki kayar), on (sıra Lunise gelir)")
def sirabekle(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=25)
    for tx9, ty9, ts9 in ((210, 620, 1.0), (560, 660, 0.8)):
        kutu(c, tx9 - 16 * ts9, ty9, 32 * ts9, 150 * ts9, 12, dolgu("#8a5a34"))
        oval(c, tx9, ty9 - 110 * ts9, 110 * ts9, 95 * ts9, dolgu("#7ed491"))
        oval(c, tx9 - 62 * ts9, ty9 - 60 * ts9, 66 * ts9, 56 * ts9, dolgu("#8fe3a8"))
    oval(c, 250, 160, 54, 54, dolgu("#ffd94a"))
    for k in range(8):
        ang = k * pi / 4 + a.t * 0.1
        c.drawLine(250 + 72 * cs(ang), 160 + 72 * sn(ang), 250 + 100 * cs(ang), 160 + 100 * sn(ang), cizgi("#ffb347", 9))
    for i in range(9):
        bx9 = 1150 + i * 62
        by9 = 330 + 26 * sn(i * 0.9)
        p = skia.Path()
        p.moveTo(bx9, by9)
        p.lineTo(bx9 + 34, by9 + 10)
        p.lineTo(bx9 + 6, by9 + 38)
        p.close()
        c.drawPath(p, dolgu(("#f5404e", "#ffd22e", "#3d95f5", "#3dbb5b")[i % 4]))
    for fx9 in range(90, 1900, 120):
        yy9 = 1010 + (fx9 % 3) * 16
        c.drawLine(fx9, yy9, fx9 - 9, yy9 - 20, cizgi("#2f8f46", 6))
        oval(c, fx9 + 20, yy9 - 12, 9, 9, dolgu("#ffffff", 220))
    adim = a.n if a.n in ("bekle", "kay", "on") else ("bekle", "kay", "on")[a.tek % 3]
    u = a.u
    # kaydırak: platform + merdiven + oluk (oluk sola, meydana doğru iner)
    for lx in (1545, 1655):
        kutu(c, lx, 500, 26, 340, 10, dolgu("#8a5a34"))
    for i in range(4):
        kutu(c, 1545, 560 + i * 80, 136, 18, 8, dolgu("#c98d5a"))
    kutu(c, 1420, 470, 270, 30, 12, dolgu("#a86f43"))
    p = skia.Path()
    p.moveTo(1500, 505)
    p.cubicTo(1360, 580, 1200, 780, 1140, 945)
    c.drawPath(p, cizgi("#f5404e", 54))
    p2 = skia.Path()
    p2.moveTo(1500, 492)
    p2.cubicTo(1360, 567, 1200, 767, 1140, 932)
    c.drawPath(p2, cizgi("#ff8a94", 24))
    # saat (yukarıda)
    sx_, sy_ = 1050, 275
    oval(c, sx_, sy_, 66, 66, dolgu("#ffffff"))
    oval(c, sx_, sy_, 66, 66, cizgi("#5da9e3", 10))
    for k in range(4):
        ang = k * pi / 2
        oval(c, sx_ + 48 * cs(ang), sy_ + 48 * sn(ang), 5, 5, dolgu("#5da9e3"))
    c.drawLine(sx_, sy_, sx_ + 38 * cs(a.t * 1.2), sy_ + 38 * sn(a.t * 1.2), cizgi("#f5404e", 8))
    c.drawLine(sx_, sy_, sx_ - 28, sy_ - 30, cizgi("#33405c", 10))
    kadro = [(a.bas, True)] + [(e, False) for e in a.es]
    slotlar = (1440, 1170, 900)
    if adim == "bekle":
        sira_ = [(ad, b) for ad, b in kadro if not b] + [(ad, b) for ad, b in kadro if b]
    elif adim == "kay":
        sira_ = kadro
    else:
        sira_ = [(ad, b) for ad, b in kadro if b] + [(ad, b) for ad, b in kadro if not b]
    for j in range(len(sira_) - 1, -1, -1):
        ad, is_bas = sira_[j]
        x = slotlar[j] if j < len(slotlar) else 670
        y, s, goz, tut = 1015, 1.05, "mutlu", None
        if adim == "bekle":
            x += 12 * sn(a.t * 1.4 + j * 1.3)
            if is_bas:
                tut = yerel(x, y, s, (x - 150, 775), (x + 150, 775))
        elif adim == "kay":
            if j == 0:
                x, y = 1520 - 380 * yumusak(u), 650 + 340 * u * u
                tut = yerel(x, y, s, (x - 130, y - 300), (x + 130, y - 300))
            else:
                x = 1020 - 40 * yumusak(u)
                if is_bas:
                    tut = yerel(x, y, s, (x - 150, 775), (x + 150, 775))
        else:
            if is_bas:
                x, y = slotlar[0] + 130 * yumusak(u), 1015 - 250 * yumusak(u)
                tut = yerel(x, y, s, (x + 150, y - 330), (x - 140, y - 260))
                goz = "mutlu"
            elif j == 1:
                x += 120 * yumusak(u)
        if tut:
            aktor(a, ad, x, y, s, soyle=False, yon=0.6, goz=goz, tut=tut)
        else:
            aktor(a, ad, x, y, s, soyle=False, yon=0.6, goz=goz, zipla=16 * abs(sn(pi * a.vn)) if adim == "on" and not is_bas else 0)
    c.restore()


@oyun("polisbul", "kalabalıkta kaybolan çocuk durur, polisi bulur, yardım ister; nesne adım olur: dur (olduğu yerde durur bakar), polis (polis amcayı bulur), sor (yardım ister)")
def polisbul(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=35)
    adim = a.n if a.n in ("dur", "polis", "sor") else ("dur", "polis", "sor")[a.tek % 3]
    u = a.u
    gap = (90 * yumusak(u) if adim == "polis" else 175 * yumusak(u) if adim == "sor" else 0)
    kutu(c, 330, 800, 300, 26, 10, dolgu("#a86f43"))
    kutu(c, 330, 852, 300, 22, 9, dolgu("#c98d5a"))
    for lx9 in (355, 585):
        kutu(c, lx9, 826, 24, 150, 9, dolgu("#5b6a85"))
    kutu(c, 1586, 430, 14, 430, 6, dolgu("#5b6a85"))
    oval(c, 1593, 408, 34, 34, dolgu("#ffe9a8"))
    oval(c, 1593, 408, 52, 52, dolgu("#ffe9a8", 70))
    oval(c, 1470, 640 + 8 * sn(a.t * 1.7), 26, 32, dolgu("#f5404e", 220))
    oval(c, 1530, 620 + 8 * cs(a.t * 1.5), 23, 29, dolgu("#3d95f5", 220))
    c.drawLine(1500, 668, 1548, 742, cizgi("#8a97a8", 4))
    for i, (px, py) in enumerate(((240, 885), (450, 865), (1330, 875), (1560, 855), (1760, 895), (1010, 935))):
        yon_ = -1 if px < 960 else 1
        x = px + yon_ * gap + 12 * sn(a.t * 0.8 + i * 1.7)
        renk = ("#ffb3c4", "#8fd0ff", "#ffd9a8", "#b5f2cf", "#e3c8ff", "#ffe29a")[i]
        oval(c, x, py - 158, 30, 30, dolgu("#ffd9b3"))
        kutu(c, x - 40, py - 128, 80, 168, 30, dolgu(renk))
    cx = 800
    if a.es:
        aktor(a, a.dost(), cx - 335, 1022, 0.98, soyle=False, yon=0.7, goz="acik")
    if adim == "dur":
        bakx = -0.85 if (a.t % 2.0) < 1.0 else 0.85
        aktor(a, a.bas, cx, 1015, 1.12, yon=0.4, goz="acik", bak=(bakx, 0), tut=yerel(cx, 1015, 1.12, (cx - 140, 790), (cx + 140, 790)))
    elif adim == "polis":
        aktor(a, a.bas, cx, 1015, 1.12, yon=0.65, goz="acik", bak=(0.8, -0.2), tut=yerel(cx, 1015, 1.12, (cx + 190, 520), (cx - 150, 790)))
        koy(c, "polis", 1780 - 640 * yumusak(u), 880, 1.7, a.t, 0, False)
    else:
        aktor(a, a.bas, cx, 1015, 1.12, yon=0.65, goz="mutlu", tut=yerel(cx, 1015, 1.12, (cx - 140, 790), (cx + 250, 680)))
        koy(c, "polis", 1175, 880, 1.7, a.t, -4, False)
        bx, by = cx + 120, 330
        kutu(c, bx - 105, by - 78, 210, 130, 42, dolgu("#ffffff"))
        p = skia.Path()
        p.moveTo(bx - 30, by + 48)
        p.lineTo(bx + 40, by + 48)
        p.lineTo(cx + 150, 520)
        p.close()
        c.drawPath(p, dolgu("#ffffff"))
        koy(c, "kalp", bx, by - 14, 0.9, a.t, 6 * sn(a.t * 3), False)
        kalpler(c, a.t, 1000, 480, 5, gen=330, bos=130)
    c.restore()


@oyun("doktoroyna", "çocuk oyun oynayarak doktorculuk yapar; nesne adım olur: dinle (stetoskopla ayıcığı dinler), bant (yara bandı yapıştırır), iyilesti (ayıcık iyileşir)")
def doktoroyna(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=35)
    oval(c, 300, 300, 92, 92, dolgu("#ffffff"))
    kutu(c, 272, 262, 56, 76, 8, dolgu("#f5404e"))
    kutu(c, 260, 286, 80, 28, 8, dolgu("#f5404e"))
    kutu(c, 1500, 250, 260, 24, 10, dolgu("#c98d5a"))
    for i, bc in enumerate(("#8fd0ff", "#ffb3c4", "#b5f2cf")):
        kutu(c, 1540 + i * 74, 178, 44, 72, 10, dolgu(bc))
        kutu(c, 1550 + i * 74, 158, 24, 22, 6, dolgu("#ffffff"))
    kutu(c, 1630, 430, 130, 130, 16, dolgu("#ffffff", 120))
    kutu(c, 1670, 462, 50, 66, 10, dolgu("#f5404e"))
    kutu(c, 1656, 476, 78, 38, 10, dolgu("#f5404e"))
    oval(c, 1355, 920, 120, 26, dolgu("#ffd9ec", 180))
    adim = a.n if a.n in ("dinle", "bant", "iyilesti") else ("dinle", "bant", "iyilesti")[a.tek % 3]
    u = a.u
    zemin_golge(c, 960, 960, 520)
    mx, my = 960, 845
    aktor(a, "tonton", mx, my, 0.92, soyle=False, yon=-0.2, goz="mutlu" if adim == "iyilesti" else "acik",
          zipla=22 * abs(sn(pi * a.vn)) if adim == "iyilesti" else 0,
          **({"kol": [150, -165, 150, -165]} if adim == "iyilesti" else {}))
    kutu(c, 620, my - 28, 680, 210, 34, gecis("#ffffff", "#dbe9f5", my - 28, my + 182))
    kutu(c, 620, my - 28, 680, 30, 14, dolgu("#ffffff"))
    for lx in (680, 1200):
        kutu(c, lx, my + 180, 40, 90, 12, dolgu("#b9c9dd"))
    cx = 560
    if adim == "dinle":
        aktor(a, a.bas, cx, 1015, 1.15, yon=0.65, goz="acik", tut=yerel(cx, 1015, 1.15, (mx + 90, 660), (cx - 140, 790)))
        koy(c, "stetoskop", mx + 78, 655, 1.35, a.t, -18, False)
        nabiz = 0.72 + 0.3 * abs(sn(pi * a.t * 2.2))
        koy(c, "kalp", mx + 170, 545, nabiz, a.t, 0, False)
        for k in range(3):
            oval(c, mx + 150 + k * 46, 600 - k * 16, 17 + k * 8, 12 + k * 6, cizgi("#f5404e", 6, int(190 - k * 55)))
    elif adim == "bant":
        q = yumusak(u)
        bant_bas = (700, 640)
        bant_x = bant_bas[0] + (mx + 105 - bant_bas[0]) * q
        bant_y = bant_bas[1] + (700 - bant_bas[1]) * q - 90 * sn(pi * q)
        aktor(a, a.bas, cx, 1015, 1.15, yon=0.65, goz="acik", tut=yerel(cx, 1015, 1.15, (bant_x - 30, bant_y), (cx - 140, 790)))
        c.save()
        c.translate(bant_x, bant_y)
        c.rotate(24 * (1 - q))
        kutu(c, -58, -17, 116, 34, 16, dolgu("#f2c9a4"))
        kutu(c, -20, -11, 40, 22, 9, dolgu("#fff3e6"))
        c.restore()
        if u > 0.8:
            isiltilar(c, a.t, mx + 105, 700, 220, 140, 6, 127, 46)
    else:
        aktor(a, a.bas, cx, 1015, 1.15, yon=0.6, goz="mutlu", zipla=24 * abs(sn(pi * a.vn)), **ALKIS(a))
        kalpler(c, a.t, mx, 560, 6, gen=380, bos=140)
        isiltilar(c, a.t, mx, 620, 420, 240, 7, 131, 50)
    if a.es:
        fx = 1500
        aktor(a, a.dost(), fx, 1015, 0.98, soyle=False, yon=-0.75, goz="mutlu", **(ALKIS(a) if adim == "iyilesti" else {}),
              tut=(None, None) if adim == "iyilesti" else yerel(fx, 1015, 0.98, (fx - 150, 720), (fx + 120, 800)))
    c.restore()


@oyun("geridonusumyap", "karakter atıkları doğru kutuya ayırır; nesne adım olur: plastik_sise (sarı/mavi kapaklı plastik şişe sarı kutuya), kagit (beyaz kâğıt mavi kutuya), cam_sise (yeşil cam şişe yeşil kutuya); atık, hedef kutu ve etiket RECYCLING_MAP kaydından gelir")
def geridonusumyap(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=30)
    # Tek kaynak: uçan nesne + başlangıç + hedef kutu aynı RECYCLING_MAP kaydından.
    # Genel soru henüz atık seçmemişse rastgele bir atık/kutu seçmeyiz;
    # üç atık ve üç kutu nötr olarak kalır, uçuş yalnız kanonik kayıtla yapılır.
    adim = recycling_anahtar(a.n)
    bilgi = RECYCLING_MAP.get(adim) if adim else None
    u = a.u
    zemin_golge(c, 960, 980, 560)
    for fx10 in range(80, 1900, 140):
        yy10 = 1006 + (fx10 % 3) * 14
        c.drawLine(fx10, yy10, fx10 - 10, yy10 - 24, cizgi("#2f8f46", 6))
        if fx10 % 420 == 80:
            oval(c, fx10 + 24, yy10 - 18, 11, 11, dolgu("#ffb3c4"))
    oval(c, 210, 300, 190, 150, dolgu("#7ed491"))
    oval(c, 330, 360, 130, 105, dolgu("#8fe3a8"))
    kutu(c, 180, 380, 40, 180, 16, dolgu("#a86f43"))
    def esya(ne, x, y, rot):
        c.save()
        c.translate(x, y)
        c.rotate(rot)
        if ne == "kagit":            # beyaz kâğıt -> mavi kutu
            kutu(c, -27, -35, 54, 70, 6, dolgu(RECYCLING_MAP[ne]["nesne_renk"]))
            for yy in (-16, 0, 16):
                c.drawLine(-16, yy, 16, yy, cizgi("#b9c9dd", 5))
        elif ne == "plastik_sise":   # sarı/mavi kapaklı plastik şişe -> sarı kutu
            kutu(c, -18, -4, 36, 58, 14, dolgu(RECYCLING_MAP[ne]["nesne_renk"]))
            kutu(c, -10, -22, 20, 20, 5, dolgu(RECYCLING_MAP[ne]["nesne_renk"]))
            kutu(c, -12, -34, 24, 14, 5, dolgu(RECYCLING_MAP[ne]["kapak_renk"]))
            kutu(c, -18, 16, 36, 20, 8, dolgu("#ffffff", 200))
        else:                        # yeşil cam şişe -> yeşil kutu
            kutu(c, -19, -2, 38, 56, 13, dolgu(RECYCLING_MAP[ne]["nesne_renk"]))
            kutu(c, -9, -24, 18, 24, 5, dolgu(RECYCLING_MAP[ne]["nesne_renk"]))
            kutu(c, -11, -36, 22, 14, 5, dolgu(RECYCLING_MAP[ne]["kapak_renk"]))
            kutu(c, -12, 4, 9, 38, 4, dolgu("#ffffff", 170))
        c.restore()
    for anahtar, b in RECYCLING_MAP.items():
        esya(anahtar, b["bas_x"], 940 + (b["bas_x"] % 3) * 6, 12 if anahtar == "kagit" else -8 if anahtar == "plastik_sise" else 6)
    # Q2: üç hedef kutu da bağımsız renk/konum sabitleri yerine
    # RECYCLING_MAP'in kutu_x ve renk_hex alanlarından çizilir.
    c.save()
    c.translate(1270, 795)
    c.scale(2.35, 2.35)
    oval(c, 0, 0, 175, 175, isik("#ffffff", "#ffffff", 0, 0, 175, 200, 0))
    for anahtar, hedef in RECYCLING_MAP.items():
        hx = (hedef["kutu_x"] - 1270) / 2.35
        rc = hedef["renk_hex"]
        kutu(c, hx - 40, -34, 80, 122, 14, dolgu(rc))
        kutu(c, hx - 47, -56, 94, 24, 11, dolgu(koyu(rc, 0.18)))
        if anahtar == "kagit":
            kutu(c, hx - 17, 6, 34, 44, 4, dolgu("#ffffff"))
        elif anahtar == "plastik_sise":
            kutu(c, hx - 8, -14, 16, 16, 4, dolgu("#ffffff"))
            kutu(c, hx - 14, 2, 28, 52, 9, dolgu("#ffffff"))
        else:
            kutu(c, hx - 15, 0, 30, 54, 8, dolgu("#ffffff"))
            kutu(c, hx - 10, -12, 20, 13, 4, dolgu("#ffffff"))
    c.restore()
    cx, cy, cs = 450, 1015, 1.15
    p = aktor(a, a.bas, cx, cy, cs, yon=0.65, goz="acik", tut=(None, None))
    if bilgi is not None:
        kutu_x = bilgi["kutu_x"]
        hedef_y = bilgi.get("hedef_y", 670)
        # Q7: başlangıç bağımsız ``bas_x`` sabiti değildir. Nesne, çizilen
        # karakterin gerçek el noktasından ayrılır; hedef de aynı RECYCLING_MAP
        # kaydındaki kutu koordinatından okunur.
        sag = kutu_x >= cx
        el_x, el_y = karakter_eli_noktasi(a.bas, cx, cy, cs, p, sag=sag)
        q = yumusak(max(0.0, min(1.0, (u - 0.08) / 0.84)))
        from .kalite_kurallari import parabolic_arc
        ex, ey = parabolic_arc(el_x, kutu_x, q, bas_y=el_y, hedef_y=hedef_y, yukseklik=260.0)
        # Kol doğal duruşta kalır; yalnızca nesne sabit segmentli elden
        # parabolik yayla hedef kutunun ağzına gider.
        esya(adim, ex, ey, 170 * q)
        if u > 0.92:
            isiltilar(c, a.t, kutu_x, hedef_y, 260, 160, 7, 137, 50)
    if a.es:
        fx = 1450
        aktor(a, a.dost(), fx, 1015, 0.98, soyle=False, yon=-0.75, goz="mutlu",
              tut=(None, None))
    c.restore()


@oyun("empati", "arkadaşı üzülünce yanında oturur, dondurma paylaşır; nesne adım olur: uzgun (Boncuk üzgün, dondurması erimiş), yaninda (yanına oturur elini tutar), paylas (dondurma paylaşırlar)")
def empati(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=25)
    adim = a.n if a.n in ("uzgun", "yaninda", "paylas") else ("uzgun", "yaninda", "paylas")[a.tek % 3]
    u = a.u
    bx = 1300
    if adim != "paylas":
        oval(c, 1180, 982, 125, 25, dolgu("#ffb3c4", 220))
        koy(c, "dondurma", 1110, 958, 0.9, a.t, 76, False)
        kutu(c, 1080, 860, 440, 30, 12, dolgu("#c98d5a"))
        kutu(c, 1080, 936, 440, 26, 11, dolgu("#a86f43"))
        kutu(c, 1120, 890, 28, 110, 10, dolgu("#8a5a34"))
        kutu(c, 1460, 890, 28, 110, 10, dolgu("#8a5a34"))
        oval(c, 420, 170, 70, 40, dolgu("#ffffff", 230))
        oval(c, 490, 186, 52, 32, dolgu("#ffffff", 230))
    boncuk = a.dost() if a.es else "boncuk"
    # Boncuk: üzgünken oturur gibi alçak, paylaşınca mutlu
    aktor(a, boncuk, bx, 1035, 0.98, soyle=False, yon=-0.5, goz="mutlu" if adim == "paylas" else "uzgun",
          yat=6 if adim == "uzgun" else 0)
    if adim == "uzgun":
        q = (a.t * 0.8) % 1
        p = skia.Path()
        tx_, ty_ = bx - 38, 640 + 58 * q
        p.moveTo(tx_, ty_)
        p.cubicTo(tx_ - 10, ty_ + 20, tx_ - 6, ty_ + 32, tx_, ty_ + 38)
        p.cubicTo(tx_ + 6, ty_ + 32, tx_ + 10, ty_ + 20, tx_, ty_)
        c.drawPath(p, dolgu("#7cc7ff", int(230 * (1 - q))))
    if adim == "uzgun":
        cx = 830 + 170 * yumusak(u)
        aktor(a, a.bas, cx, 1015, 1.15, yon=0.65, goz="acik", bak=(0.8, 0.15), tut=yerel(cx, 1015, 1.15, (cx + 150, 700), (cx - 140, 800)))
    elif adim == "yaninda":
        cx = 1045
        aktor(a, a.bas, cx, 1042, 1.15, yon=0.6, goz="acik", bak=(0.7, 0.1), tut=yerel(cx, 1042, 1.15, (bx - 120, 720), (cx - 140, 810)))
        kalpler(c, a.t, 1160, 600, 4, gen=200, bos=110)
    else:
        cx = 1010
        aktor(a, a.bas, cx, 1015, 1.15, yon=0.55, goz="mutlu", zipla=16 * abs(sn(pi * a.vn)), tut=yerel(cx, 1015, 1.15, (cx + 200, 690), (cx - 140, 800)))
        koy(c, "dondurma", cx + 225, 678, 1.2, a.t, -8, False)
        koy(c, "dondurma", bx - 130, 700, 1.05, a.t, 10, False)
        kalpler(c, a.t, 1140, 560, 6, gen=320, bos=130)
        isiltilar(c, a.t, 1140, 620, 360, 200, 6, 139, 48)
    c.restore()


@oyun("zitlar", "zıt kavramlar gösterilir; nesne adım olur: buyuk, kucuk, hizli, yavas, sicak, soguk, agir (kocaman kayayı kaldırmaya çalışır, zorlanır), hafif (balon ve tüy kolayca uçar)")
def zitlar(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, 1920, 1080), gecis("#cfeeff", "#eefaff", 0, 860))
    c.drawRect(skia.Rect.MakeXYWH(0, 860, 1920, 220), dolgu("#a5ddb0"))
    for bx11, by11, br11 in ((350, 150, 66), (1150, 110, 54), (1700, 190, 60)):
        cx11 = bx11 + 26 * sn(a.t * 0.22 + bx11)
        oval(c, cx11, by11, br11, br11 * 0.6, dolgu("#ffffff", 235))
        oval(c, cx11 + br11 * 0.66, by11 + 10, br11 * 0.6, br11 * 0.48, dolgu("#ffffff", 235))
    adim = a.n if a.n in ("buyuk", "kucuk", "hizli", "yavas", "sicak", "soguk", "agir", "hafif") else ("buyuk", "kucuk", "hizli", "yavas", "sicak", "soguk", "agir", "hafif")[a.tek % 8]
    u = a.u
    def karinca(x, y, s):
        for dx, dy, r in ((-26, 2, 15), (0, 0, 12), (24, -3, 10)):
            oval(c, x + dx * s, y + dy * s, r * s, r * 0.85 * s, dolgu("#39415e"))
        for lx_, ly_ in ((-18, 10), (-6, 12), (8, 12), (22, 8)):
            c.drawLine(x + lx_ * s, y + ly_ * s, x + (lx_ - 7) * s, y + (ly_ + 16) * s, cizgi("#39415e", max(2, int(4 * s))))
        c.drawLine(x + 28 * s, y - 10 * s, x + 40 * s, y - 20 * s, cizgi("#39415e", max(2, int(3 * s))))
        c.drawLine(x + 22 * s, y - 12 * s, x + 30 * s, y - 24 * s, cizgi("#39415e", max(2, int(3 * s))))
    def kaplumba(x, y, s):
        oval(c, x, y - 24 * s, 58 * s, 42 * s, dolgu("#3da35d"))
        oval(c, x, y - 30 * s, 44 * s, 30 * s, dolgu("#57b878"))
        oval(c, x + 64 * s, y - 14 * s, 17 * s, 15 * s, dolgu("#8fe3a8"))
        oval(c, x + 70 * s, y - 18 * s, 4 * s, 5 * s, dolgu("#2b2140"))
        for lx_ in (-38, 38):
            kutu(c, x + (lx_ - 10) * s, y + 12 * s, 24 * s, 22 * s, 9 * s, dolgu("#8fe3a8"))
    if adim == "buyuk":
        aktor(a, "tonton", 570, 1020, 1.85, soyle=False, yon=0.3, goz="mutlu")
        karinca(1450, 985, 1.0)
        for fx11 in (1330, 1400, 1560, 1630):
            oval(c, fx11, 1000, 11, 11, dolgu("#ff8fb2"))
            c.drawLine(fx11, 1010, fx11, 1040, cizgi("#3da35d", 5))
        for k in range(4):
            ang = a.t * 1.3 + k * pi / 2
            gx, gy = 1450 + 105 * cs(ang), 958 + 58 * sn(ang)
            c.drawLine(gx, gy, gx + 26 * cs(ang + 1.57), gy + 18 * sn(ang + 1.57), cizgi("#ffd22e", 8, 210))
        aktor(a, a.bas, 1080, 1025, 1.12, yon=-0.5, goz="acik", tut=yerel(1080, 1025, 1.12, (930, 690), (1200, 820)))
    elif adim == "kucuk":
        karinca(900, 830, 3.1)
        oval(c, 900, 800, 235, 200, cizgi("#ffd22e", 12, 220))
        c.drawLine(1020, 880, 690, 790, cizgi("#a5703f", 20))
        oval(c, 690, 790, 12, 12, dolgu("#8a5a34"))
        oval(c, 1570, 982, 46, 40, dolgu("#a86f43", 235))
        kutu(c, 1558, 932, 24, 26, 8, dolgu("#7a4a26", 235))
        aktor(a, a.bas, 430, 1020, 1.05, yon=0.65, goz="acik", bak=(0.7, -0.3), tut=yerel(430, 1020, 1.05, (620, 700), (470, 830)))
        if a.es:
            aktor(a, a.dost(), 1560, 1025, 0.95, soyle=False, yon=-0.7, goz="mutlu")
    elif adim == "hizli":
        kaplumba(450, 992, 1.55)
        for i in range(5):
            yy = 860 + i * 34
            c.drawLine(600, yy, 760 + 40 * sn(a.t * 9 + i), yy, cizgi("#ffffff", 9, 190))
        kosan(a, a.bas, 1180, 1005, 1.2, 2.1, yon=0.55, goz="acik")
        for i in range(4):
            q11 = (a.t * 2.2 + i * 0.27) % 1
            oval(c, 1020 - 160 * q11, 990 - 30 * q11, 20 + 26 * q11, 13 + 16 * q11, dolgu("#ffffff", int(200 * (1 - q11))))
        if a.es:
            aktor(a, a.dost(), 780, 1010, 0.85, soyle=False, yon=0.5, goz="mutlu")
    elif adim == "yavas":
        tx = 760 + 260 * u
        kaplumba(tx, 985, 1.3)
        for i in range(6):
            oval(c, 690 + i * 46, 1012, 14, 6, dolgu("#ffffff", 150))
        for fx11 in (620, 980, 1240, 1520):
            oval(c, fx11, 1018, 10, 10, dolgu("#ffb3c4"))
            c.drawLine(fx11, 1027, fx11, 1052, cizgi("#3da35d", 5))
        cx = tx - 230
        aktor(a, a.bas, cx, 1015, 1.1, yon=0.6, goz="mutlu", bak=(0.7, 0.3), tut=yerel(cx, 1015, 1.1, (tx + 70, 930), (cx - 140, 810)))
        if a.es:
            aktor(a, a.dost(), tx + 260, 1015, 0.95, soyle=False, yon=-0.6, goz="mutlu")
    elif adim == "sicak":
        gx, gy = 300, 220
        for k in range(8):
            ang = k * pi / 4 + a.t * 0.2
            c.drawLine(gx + 100 * cs(ang), gy + 100 * sn(ang), gx + 142 * cs(ang), gy + 142 * sn(ang), cizgi("#ff9f1c", 11))
        oval(c, gx, gy, 86, 86, dolgu("#ffb347"))
        for sx in (1180, 1320, 1460):
            p = skia.Path()
            p.moveTo(sx, 560)
            p.cubicTo(sx - 24, 520, sx + 24, 486, sx, 446)
            c.drawPath(p, cizgi("#f0904a", 9, 200))
        c.save()
        c.translate(1400, 1015)
        c.scale(1.18, 1 - 0.3 * u)
        koy(c, "kardanadam", 0, 0, 1.45, a.t, 10, False)
        c.restore()
        oval(c, 1400, 1018, 210, 26, dolgu("#a8dcf5", 220))
        aktor(a, a.bas, 620, 1015, 1.15, yon=0.65, goz="kapali", tut=yerel(620, 1015, 1.15, (820, 690), (760, 820)))
        koy(c, "dondurma", 845, 680, 1.25, a.t, 28, False)
        for sx11 in (700, 724):
            q11 = (a.t * 1.3 + sx11 * 0.01) % 1
            oval(c, sx11 + 30 * q11, 600 + 44 * q11, 10, 15, dolgu("#7cc7ff", int(220 * (1 - q11))))
    elif adim == "soguk":
        for i in range(20):
            q = (a.t * 0.8 + i * 0.11) % 1
            oval(c, 60 + (i * 173) % 1800, 30 + 800 * q, 7, 7, dolgu("#ffffff", 220))
        for px11, py11, ps11 in ((120, 1015, 1.0), (1820, 1015, 1.25)):
            for k11 in range(3):
                p = skia.Path()
                p.moveTo(px11 - (90 - k11 * 24) * ps11, py11 - (60 + k11 * 62) * ps11)
                p.lineTo(px11 + (90 - k11 * 24) * ps11, py11 - (60 + k11 * 62) * ps11)
                p.lineTo(px11, py11 - (150 + k11 * 62) * ps11)
                p.close()
                c.drawPath(p, dolgu("#2f7d4f"))
            kutu(c, px11 - 14 * ps11, py11 - 54 * ps11, 28 * ps11, 56 * ps11, 10, dolgu("#8a5a34"))
        for mx11, my11, mr11 in ((330, 1030, 120), (980, 1040, 95), (1620, 1032, 110)):
            oval(c, mx11, my11, mr11, mr11 * 0.34, dolgu("#ffffff", 235))
        koy(c, "kardanadam", 1400, 1015, 1.45, a.t, 0, False)
        kutu(c, 1268, 880, 264, 52, 24, dolgu("#f5404e"))
        kutu(c, 1440, 922, 48, 118, 18, dolgu("#f5404e"))
        kutu(c, 184, 0, 0, 0, 0, dolgu("#ffffff", 0))
        cx = 620
        aktor(a, a.bas, cx + 3 * sn(a.t * 13), 1015, 1.15, yon=0.65, goz="acik", tut=yerel(cx, 1015, 1.15, (cx + 200, 700), (cx - 140, 810)))
        nef = (a.t * 1.4) % 1
        oval(c, cx + 205 + 40 * nef, 600 - 26 * nef, 16 + 26 * nef, 12 + 16 * nef, dolgu("#ffffff", int(200 * (1 - nef))))
        if a.es:
            fx = 1020
            aktor(a, a.dost(), fx, 1015, 0.98, soyle=False, yon=-0.6, goz="mutlu")
            for yon_ in (-1, 1):
                oval(c, fx + yon_ * 118, 612, 27, 27, dolgu("#ff8fb2"))
                oval(c, fx + yon_ * 118, 612, 27, 27, cizgi("#e56b95", 6))
            p = skia.Path()
            p.moveTo(fx - 118, 612)
            p.cubicTo(fx - 40, 552, fx + 40, 552, fx + 118, 612)
            c.drawPath(p, cizgi("#e56b95", 9))
    elif adim == "agir":
        kx = 1380
        kaldir = 26 * yumusak(u) - 12 * yumusak(max(0.0, (u - 0.75) / 0.25))
        zemin_golge(c, kx, 1018, 300)
        oval(c, kx, 905 - kaldir, 230, 150, dolgu("#9aa7b8"))
        oval(c, kx - 60, 835 - kaldir, 120, 70, dolgu("#aebacd"))
        c.drawLine(kx - 120, 880 - kaldir, kx - 30, 940 - kaldir, cizgi("#6e7c8e", 7))
        c.drawLine(kx + 90, 850 - kaldir, kx + 20, 920 - kaldir, cizgi("#6e7c8e", 7))
        cx = 880
        aktor(a, a.bas, cx, 1022, 1.18, yon=0.65, goz="kapali", yat=-9, ezil=0.35,
              tut=yerel(cx, 1022, 1.18, (1090, 905 - kaldir), (1200, 950 - kaldir)))
        for k in range(3):
            q = (a.t * 1.5 + k / 3) % 1
            oval(c, cx + 120, 560 + 90 * q, 13, 19, dolgu("#7cc7ff", int(220 * (1 - q))))
        if a.es:
            aktor(a, a.dost(), 420, 1022, 0.98, soyle=False, yon=0.7, goz="acik", bak=(0.7, -0.2))
    elif adim == "hafif":
        yuksel = 120 * yumusak(u)
        for k in range(5):
            q = (a.t * 0.45 + k * 0.21) % 1
            oval(c, 1350 + 120 * sn(a.t * 2 + k), 820 - 520 * q, 34, 20, dolgu("#ffffff", int(230 * (1 - q * 0.4))))
        koy(c, "balon", 1185, 548 - yuksel, 1.55, a.t, 5 * sn(a.t * 2), False)
        cx = 880
        aktor(a, a.bas, cx, 1015 - 0.25 * yuksel, 1.12, yon=0.5, goz="mutlu",
              zipla=0.25 * yuksel, tut=yerel(cx, 1015 - 0.25 * yuksel, 1.12, (1095, 672 - yuksel), (cx - 170, 830)))
        if a.es:
            aktor(a, a.dost(), 420, 1022, 0.98, soyle=False, yon=0.7, goz="mutlu", **ALKIS(a))
    c.restore()


@oyun("sayilar", "sepetteki çilekler tek tek sayılır; nesne adım olur: 1..10 (o kadar çilek sepetin üstünde sırayla belirir, her çilekte sıra numarası rozeti çıkar, parmak elleri üst ortada ve büyük sayı balonu gösterilir), eksik (boş yuvalar soru işaretli kalır), fazla (sepetin yanında taşan çilekler)")
def sayilar(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=18)   # bölümün sahnesi: sahne değişince fon da değişir (eskiden hep bahçeydi, ekran hep aynı görünürdü)
    if a.n in ("eksik", "fazla"):
        adim = a.n
        adet = 7 if a.n == "eksik" else 10
    elif a.n and str(a.n).isdigit() and 1 <= int(a.n) <= 10:
        adim, adet = "say", int(a.n)
    else:
        adim, adet = "say", a.tek % 10 + 1
    u = a.u
    zemin_golge(c, 1020, 1020, 380)
    zemin_golge(c, 1620, 860, 240)
    koy(c, "sepet", 1020, 892, 2.05, a.t, 0, False)
    yuva = []
    for i in range(10):
        r_, s_ = divmod(i, 5)
        yuva.append((680 + s_ * 170, 640 + r_ * 160))
    for i, (yx, yy) in enumerate(yuva):
        if i < adet:
            q = min(1.0, max(0.0, u * 1.7 - i * (0.7 / max(1, adet))))
            if q > 0.02:
                koy(c, "cilek", yx, yy, 0.8 * esnek(q), a.t, 0, False)
                if q >= 0.9:   # sıra rozeti: çocuk her çileği tek tek işaretleyerek sayar, çilekler üst üste binmez
                    oval(c, yx + 48, yy + 4, 27, 27, dolgu("#ffffff", 245))
                    oval(c, yx + 48, yy + 4, 27, 27, cizgi("#ff5d8f", 5))
                    yazi(c, str(i + 1), yx + 48, yy + 18, 40, "#e11d63", golge=False)
        elif adim == "eksik":
            oval(c, yx, yy, 50, 50, cizgi("#b0b8c8", 5, 210))
            yazi(c, "?", yx, yy + 32, 84, "#8b6bff", golge=False)
    if adim == "fazla":
        koy(c, "sepet", 1614, 800, 1.15, a.t, 0, False)
        for i, (yx, yy) in enumerate(((1560, 700), (1668, 700), (1560, 802), (1668, 802))):
            q = min(1.0, max(0.0, u * 1.5 - i * 0.12))
            if q > 0.02:
                koy(c, "cilek", yx, yy, 0.8 * esnek(q), a.t, 0, False)
        yazi(c, "+", 1614, 648, 110, "#f5404e", golge=False)
    # Parmak elleri üst ortada, çileklerden ve karakterden uzakta: eli görmek saymayı engellemez
    koy(c, "parmak_%d" % min(adet, 5), 585, 255, 1.15, a.t, 0, False)
    if adet > 5:
        koy(c, "parmak_%d" % (adet - 5), 752, 255, 1.15, a.t, 0, False)
    bx, by = 1555, 330
    oval(c, bx, by, 106, 106, dolgu("#ffffff", 242))
    oval(c, bx, by, 106, 106, cizgi("#ff5d8f", 8))
    yazi(c, str(adet), bx, by + 58, 154, "#ff5d8f", "#ffffff", 10)
    cx = 330
    aktor(a, a.bas, cx, 1020, 1.12, yon=0.6, goz="acik", bak=(0.6, -0.3),
          tut=yerel(cx, 1020, 1.12, (680, 720), (420, 880)))
    if a.es:
        aktor(a, a.dost(), 1740, 1020, 0.95, soyle=False, yon=-0.7, goz="mutlu", **ALKIS(a))
    c.restore()


@oyun("renklitabak", "renkli tabak hazırlanır, yenir, güç olunur; nesne adım olur: ekle (tabağa renkli yiyecekler ekler), ye (yemeğini yer), guc (sağlıklı yiyince güçlenir; havuç için göz, çilek için kalp, elma için yıldız simgesi belirir)")
def renklitabak(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=25)
    adim = a.n if a.n in ("ekle", "ye", "guc") else ("ekle", "ye", "guc")[a.tek % 3]
    u, w = a.u, a.t * 6
    zemin_golge(c, 960, 990, 520)
    kutu(c, 420, 852, 1080, 52, 20, dolgu("#c98d5a"))
    kutu(c, 560, 852, 800, 16, 7, dolgu("#ffffff", 235))
    for i in range(9):
        kutu(c, 590 + i * 92, 866, 34, 8, 4, dolgu("#ffb3c4", 220))
    for lx in (500, 1380):
        kutu(c, lx, 900, 44, 88, 14, dolgu("#a86f43"))
    c.drawLine(960, -10, 960, 120, cizgi("#5b6a85", 8))
    p = skia.Path()
    p.moveTo(880, 196)
    p.lineTo(1040, 196)
    p.lineTo(1012, 120)
    p.lineTo(908, 120)
    p.close()
    c.drawPath(p, dolgu("#ffb37a"))
    oval(c, 960, 210, 150, 110, dolgu("#ffe9a8", 90))
    px, py = 960, 795
    yemekler = (("havuc", -150, -8), ("cilek", -40, -34), ("elma", 80, -26), ("havuc", -80, 24), ("cilek", 60, 20))
    if adim == "ekle":
        for i, (ad, dx, dy) in enumerate(yemekler):
            q = min(1.0, max(0.0, u * 1.9 - i * 0.24))
            if q <= 0:
                continue
            yy = py + dy - (1 - q) * (1 - q) * 400
            koy(c, ad, px + dx, yy, 1.15, a.t, 14 * (1 - q) * (1 if i % 2 else -1), False)
    elif adim == "ye":
        for i, (ad, dx, dy) in enumerate(yemekler):
            k = min(1.0, max(0.0, u * 1.8 - i * 0.2))
            if k >= 1:
                continue
            koy(c, ad, px + dx, py + dy, 1.15 * (1 - k) + 0.01, a.t, 0, False)
    else:
        for i, (ad, dx, dy) in enumerate(yemekler):
            if i < 2:
                koy(c, ad, px + dx, py + dy + 30, 0.6, a.t, 0, False)
        for bx_, by_ in ((790, 432), (960, 402), (1130, 432)):
            c.drawLine(bx_, by_ + 58, bx_, 636, cizgi("#9fb3ca", 5, 170))
            oval(c, bx_, by_, 63, 63, dolgu("#ffffff", 238))
            oval(c, bx_, by_, 63, 63, cizgi("#ffb3c4", 6))
        oval(c, 790, 432, 41, 27, dolgu("#ffffff"))
        oval(c, 790, 432, 41, 27, cizgi("#2b2140", 5))
        oval(c, 790, 432, 18, 18, dolgu("#3d95f5"))
        oval(c, 790, 432, 8, 8, dolgu("#2b2140"))
        oval(c, 784, 424, 5, 5, dolgu("#ffffff"))
        koy(c, "kalp", 960, 402, 1.25, a.t, 0, False)
        koy(c, "yildiz", 1130, 432, 1.35, a.t, 12 * sn(a.t * 2), False)
    koy(c, "tabak", px, py, 2.6, a.t, 0, False)
    # yukarıda çizilen yemekler tabağın altında kalmasın diye ye/ekle'de tekrar (tabak çizgisi ince, kabul)
    cx = 470
    if adim == "ekle":
        i_ = min(len(yemekler) - 1, int(u * 3))
        ad, dx, dy = yemekler[i_]
        aktor(a, a.bas, cx, 1015, 1.15, yon=0.65, goz="acik", tut=yerel(cx, 1015, 1.15, (px + dx - 60, py + dy - 120), (cx + 120, 810)))
    elif adim == "ye":
        aktor(a, a.bas, cx + 120, 1015, 1.15, yon=0.65, goz="mutlu", tut=yerel(cx + 120, 1015, 1.15, (px - 170, py - 30 + 12 * sn(w)), (cx + 60, 830)))
        c.drawLine(px - 150, py - 46, px - 205, py - 105, cizgi("#9fb3ca", 9))
        for k in range(3):
            c.drawLine(px - 205 - 8 + k * 8, py - 105, px - 205 - 8 + k * 8, py - 126, cizgi("#9fb3ca", 6))
        for sx12 in (px - 60, px + 40, px + 130):
            p = skia.Path()
            p.moveTo(sx12, py - 70)
            p.cubicTo(sx12 - 18, py - 110, sx12 + 18, py - 140, sx12, py - 176)
            c.drawPath(p, cizgi("#cfd8e3", 9, 180))
    else:
        aktor(a, a.bas, 960, 1015, 1.2, yon=0, goz="mutlu", zipla=26 * abs(sn(pi * a.vn)), tut=yerel(960, 1015, 1.2, (700, 540), (1220, 540)))
        isiltilar(c, a.t, 960, 560, 520, 300, 8, 149, 50)
        kalpler(c, a.t, 960, 520, 5, gen=420, bos=150)
    if a.es:
        fx = 1540
        aktor(a, a.dost(), fx, 1015, 0.95, soyle=False, yon=-0.75, goz="mutlu", **(ALKIS(a) if adim == "guc" else {}),
              tut=(None, None) if adim == "guc" else yerel(fx, 1015, 0.95, (fx - 170, 730), (fx + 110, 820)))
        if adim != "guc":
            koy(c, "tabak", fx - 185, 800, 1.1, a.t, 0, False)
            koy(c, "havuc", fx - 185, 772, 0.8, a.t, 10, False)
    c.restore()


@oyun("aksamrutini", "akşam rutini adımları; nesne adım olur: pijama (pijamayı giyer ayıcığını alır), isik (ışıkları kısar ay ışığı kalır), yat (yatağa yatar iyi geceler)")
def aksamrutini(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    adim = a.n if a.n in ("pijama", "isik", "yat") else ("pijama", "isik", "yat")[a.tek % 3]
    u = a.u
    karanlik = {"pijama": 0.12, "isik": yumusak(u), "yat": 1.0}[adim]
    k = karanlik * 0.88
    c.drawRect(skia.Rect.MakeXYWH(0, 0, 1920, 1080), gecis(karistir("#ffedd8", "#232c4e", k), karistir("#ffd9bd", "#161d36", k), 0, 1080))
    # pencere + ay + yıldızlar
    kutu(c, 1400, 140, 380, 320, 18, dolgu(karistir("#8fb8dd", "#1d2748", karanlik)))
    kutu(c, 1400, 140, 380, 320, 18, cizgi("#a86f43", 10))
    c.drawLine(1590, 140, 1590, 460, cizgi("#a86f43", 10))
    koy(c, "ay", 1680, 250, 1.15, a.t, 0, False)
    if karanlik > 0.25:
        for i in range(9):
            oval(c, 1430 + (i * 131) % 320, 175 + (i * 89) % 250, 4, 4, dolgu("#ffffff", int(230 * karanlik)))
    # yatak (sol)
    kutu(c, 175, 470, 90, 360, 36, dolgu("#a86f43"))
    oval(c, 220, 452, 52, 48, dolgu("#c98d5a"))
    kutu(c, 240, 700, 470, 130, 26, gecis("#ffffff", "#dfe9f7", 700, 830))
    oval(c, 700, 990, 330, 44, dolgu("#ffe3b3", 150))
    for sx13, sy13 in ((150, 320), (330, 288), (510, 300), (690, 330)):
        c.save()
        c.translate(sx13, sy13)
        c.drawPath(yildiz_yolu(13), dolgu("#ffd94a", 230))
        c.restore()
    for sx13 in (760, 850):
        oval(c, sx13, 985, 34, 18, dolgu("#ff8fb2"))
        oval(c, sx13 + 18, 972, 16, 12, dolgu("#ffb3c4"))
    # komodin + lamba (sağda)
    kutu(c, 1090, 760, 220, 200, 22, dolgu("#c98d5a"))
    oval(c, 1200, 700, 46, 30, dolgu("#ffd22e", int(240 * (1 - karanlik)) + 30))
    p = skia.Path()
    p.moveTo(1146, 712)
    p.lineTo(1254, 712)
    p.lineTo(1230, 782)
    p.lineTo(1170, 782)
    p.close()
    c.drawPath(p, dolgu("#ffb37a"))
    kutu(c, 1192, 782, 16, 56, 7, dolgu("#8a5a34"))
    oval(c, 1140, 738, 26, 26, dolgu("#ffffff"))
    oval(c, 1140, 738, 26, 26, cizgi("#f5404e", 5))
    c.drawLine(1140, 738, 1140, 720, cizgi("#33405c", 5))
    c.drawLine(1140, 738, 1152, 746, cizgi("#33405c", 5))
    if karanlik < 0.85:
        oval(c, 1200, 712, 190, 150, dolgu("#ffe9a8", int(120 * (1 - karanlik))))
    cx = 960
    if adim == "pijama":
        aktor(a, a.bas, cx, 1015, 1.18, yon=-0.2, goz="mutlu", tut=yerel(cx, 1015, 1.18, (cx + 180, 730), (cx - 190, 740)))
        kutu(c, cx + 130, 688, 120, 46, 16, dolgu("#ff9fb2"))
        kutu(c, cx + 142, 648, 96, 42, 14, dolgu("#8fd0ff"))
        koy(c, "bas_ayi", cx - 205, 725, 0.85, a.t, 0, False)
    elif adim == "isik":
        cx = 1000
        aktor(a, a.bas, cx, 1015, 1.15, yon=0.35, goz="acik", bak=(0.7, -0.3), tut=yerel(cx, 1015, 1.15, (cx - 150, 800), (1206, 726)))
        koy(c, "bas_ayi", cx - 165, 780, 0.8, a.t, 0, False)
        if u > 0.8:
            isiltilar(c, a.t, 1200, 712, 200, 130, 5, 151, 44)
    else:
        oval(c, 330, 665, 150, 62, dolgu("#ffffff"))
        oval(c, 330, 665, 150, 62, cizgi("#d3e4f2", 6))
        aktor(a, a.bas, 400, 955, 1.08, yon=0.3, goz="kapali")
        kutu(c, 190, 772, 520, 150, 44, gecis("#5b8fe8", "#3d6fd1", 772, 922))
        for sx, sy in ((300, 820), (450, 860), (600, 825), (380, 885)):
            c.save()
            c.translate(sx, sy)
            c.drawPath(yildiz_yolu(13), dolgu("#ffd94a"))
            c.restore()
        koy(c, "bas_ayi", 575, 760, 0.72, a.t, 0, False)
        for i in range(3):
            q = (a.t * 0.55 + i * 0.33) % 1
            zx, zy, zs = 520 + 60 * q + i * 36, 520 - 130 * q, 26 + 30 * q
            al = int(230 * (1 - q))
            c.drawLine(zx - zs / 2, zy - zs / 2, zx + zs / 2, zy - zs / 2, cizgi("#cfe3ff", max(4, int(zs / 5)), al))
            c.drawLine(zx + zs / 2, zy - zs / 2, zx - zs / 2, zy + zs / 2, cizgi("#cfe3ff", max(4, int(zs / 5)), al))
            c.drawLine(zx - zs / 2, zy + zs / 2, zx + zs / 2, zy + zs / 2, cizgi("#cfe3ff", max(4, int(zs / 5)), al))
    if a.es and adim != "yat":
        fx = 630
        aktor(a, a.dost(), fx, 1015, 1.0, soyle=False, yon=-0.55, goz="mutlu")
        if adim == "pijama":
            kutu(c, fx - 190, 730, 104, 40, 14, dolgu("#8fd0ff"))
            kutu(c, fx - 178, 694, 82, 38, 12, dolgu("#ffb3c4"))
    c.restore()


@oyun("trafikisik", "kavşakta trafik ışığı yanar; nesne adım olur: kirmizi (kırmızı yanar arabalar geçer Luniş bekler), sari (sarı yanar arabalar durur), yesil (yeşil yanar arabalar durur Luniş el ele geçer)")
def trafikisik(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=35)
    oval(c, 280, 150, 54, 54, dolgu("#ffd94a"))
    for k in range(8):
        ang = k * pi / 4 + a.t * 0.1
        c.drawLine(280 + 72 * cs(ang), 150 + 72 * sn(ang), 280 + 100 * cs(ang), 150 + 100 * sn(ang), cizgi("#ffb347", 9))
    for bx14, by14, br14 in ((700, 130, 62), (1350, 100, 50)):
        cx14 = bx14 + 30 * sn(a.t * 0.2 + bx14)
        oval(c, cx14, by14, br14, br14 * 0.6, dolgu("#ffffff", 235))
        oval(c, cx14 + br14 * 0.66, by14 + 9, br14 * 0.6, br14 * 0.48, dolgu("#ffffff", 235))
    adim = a.n if a.n in ("kirmizi", "sari", "yesil") else ("kirmizi", "sari", "yesil")[a.tek % 3]
    u = a.u
    # yol (yatay şerit) + kaldırım
    kutu(c, -60, 742, 2040, 340, 0, dolgu("#6b7686"))
    kutu(c, -60, 742, 2040, 26, 0, dolgu("#e8eef4"))
    for i in range(9):
        kutu(c, 40 + i * 230, 902, 120, 16, 7, dolgu("#ffffff", 220))
    p = skia.Path()
    p.moveTo(420, 852)
    p.lineTo(474, 852)
    p.lineTo(474, 826)
    p.lineTo(530, 862)
    p.lineTo(474, 898)
    p.lineTo(474, 872)
    p.lineTo(420, 872)
    p.close()
    c.drawPath(p, dolgu("#ffffff", 200))
    c.save()
    c.translate(1560, 966)
    c.scale(-1, 1)
    p = skia.Path()
    p.moveTo(0, 852)
    p.lineTo(54, 852)
    p.lineTo(54, 826)
    p.lineTo(110, 862)
    p.lineTo(54, 898)
    p.lineTo(54, 872)
    p.lineTo(0, 872)
    p.close()
    c.drawPath(p, dolgu("#ffffff", 200))
    c.restore()
    # yaya geçidi çizgileri (dikey şeritler)
    for i in range(6):
        kutu(c, 990 + i * 78, 762, 44, 300, 8, dolgu("#ffffff", 235))
    # dur çizgileri
    kutu(c, 932, 762, 20, 140, 6, dolgu("#ffd22e"))
    kutu(c, 1478, 962, 20, 120, 6, dolgu("#ffd22e"))
    kutu(c, 250, 470, 12, 280, 5, dolgu("#5b6a85"))
    kutu(c, 212, 386, 88, 88, 14, dolgu("#3d95f5"))
    kutu(c, 232, 406, 48, 30, 8, dolgu("#ffffff"))
    oval(c, 244, 448, 9, 9, dolgu("#ffffff"))
    oval(c, 268, 448, 9, 9, dolgu("#ffffff"))

    def araba(x, y, yon, renk, kabin):
        c.save()
        c.translate(x, y)
        c.scale(yon, 1)
        kutu(c, -112, -34, 224, 62, 24, dolgu(renk))
        kutu(c, -66, -76, 124, 52, 22, dolgu(kabin))
        kutu(c, -54, -68, 46, 34, 12, dolgu("#bfe6f7"))
        kutu(c, 4, -68, 46, 34, 12, dolgu("#bfe6f7"))
        for wx in (-70, 70):
            oval(c, wx, 28, 26, 26, dolgu("#2b2f3a"))
            oval(c, wx, 28, 12, 12, dolgu("#c8d2de"))
        c.restore()

    dur_sol, dur_sag = 800, 1610
    if adim == "kirmizi":
        x1 = -300 + 2600 * u
        x2 = 2220 - 2600 * u
    elif adim == "sari":
        q = yumusak(u)
        x1 = -100 + (dur_sol + 100) * q
        x2 = 2020 - (2020 - dur_sag) * q
    else:
        x1, x2 = dur_sol, dur_sag
    if adim != "yesil":
        araba(x1, 830, 1, "#f25c66", "#d64552")
    araba(x2, 978, -1, "#4f9be0", "#3d84c4")
    if adim == "yesil":
        araba(x1, 830, 1, "#f25c66", "#d64552")
    # trafik lambası direği (sağ üst)
    lx = 1690
    kutu(c, lx - 14, 300, 28, 470, 12, dolgu("#49536b"))
    kutu(c, lx - 58, 170, 116, 250, 30, dolgu("#232a3d"))
    lamba = {"kirmizi": 0, "sari": 1, "yesil": 2}[adim]
    renkler = (("#ff4757", "#5a232b"), ("#ffb020", "#5c4718"), ("#2ee66b", "#1d4d2e"))
    for i, (acik_r, kapali_r) in enumerate(renkler):
        yy = 228 + i * 82
        yanik = (i == lamba) and not (adim == "sari" and (a.t * 1.6) % 2 < 0.8)
        oval(c, lx, yy, 34, 34, dolgu(acik_r if yanik else kapali_r))
        if yanik:
            oval(c, lx, yy, 52, 52, dolgu(acik_r, 60))
            oval(c, lx - 11, yy - 11, 11, 11, dolgu("#ffffff", 220))
    # Luniş + arkadaşı
    cx = 1150
    if adim == "yesil":
        q = yumusak(u)
        yy = 718 + (1005 - 718) * q
        sal = 10 * abs(sn(pi * a.vn * 2))
        aktor(a, a.bas, cx, yy, 1.02, yon=0.4, goz="mutlu", zipla=sal,
              tut=yerel(cx, yy, 1.02, (cx - 130, yy - 60), (cx + 165, yy - 180)))
        if a.es:
            fx = cx + 240
            aktor(a, a.dost(), fx, yy + 6, 0.92, soyle=False, yon=-0.4, goz="mutlu", zipla=sal,
                  tut=yerel(fx, yy + 6, 0.92, (fx - 165, yy - 180), (fx + 130, yy - 50)))
    else:
        aktor(a, a.bas, cx, 718, 1.02, yon=0.3, goz="acik", bak=(0.2, -0.5),
              tut=yerel(cx, 718, 1.02, (cx + 140, 520), (cx - 140, 600)))
        if a.es:
            fx = cx + 240
            aktor(a, a.dost(), fx, 724, 0.92, soyle=False, yon=-0.3, goz="mutlu",
                  tut=yerel(fx, 724, 0.92, (fx - 150, 540), (fx + 120, 610)))
    c.restore()


@oyun("banyoyap", "karakter küvette adım adım yıkanır; nesne adım olur: su (duştan suyu açar, küvet dolar), kopuk (şampuan köpüğü yapar), goz (başını geriye eğer, bir eliyle gözlerini korurken şampuanlanır; şampuan göz yakmasın), durula (köpüğü suyla durulanır), kurula (havluyla kurulanır)")
def banyoyap(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.05)
    fon(a, o=30)
    adim = a.n if a.n in ("su", "kopuk", "goz", "durula", "kurula") else ("su", "kopuk", "goz", "durula", "kurula")[a.tek % 5]
    u, w = a.u, a.t * 7
    x, y, s = (1290, 1075, 1.22) if adim == "kurula" else (800, 1075, 1.22)
    if adim in ("su", "durula"):
        for i in range(16):
            q = (a.t * 1.7 + i * 0.31) % 1
            dx = 610 + (i * 67) % 340
            c.drawLine(dx, 110 + 560 * q, dx, 146 + 560 * q, cizgi("#8fd6fb", 7, 210))
    kutu(c, 560, 60, 420, 40, 20, gecis("#dfe8f2", "#9fb3ca", 60, 100))
    eller = [(x - 170, 705 + 10 * sn(w)), (x + 80, 548 + 8 * sn(w))] if adim == "goz" else [(x - 190, 700 + 12 * sn(w)), (x + 190, 700 - 12 * sn(w))]
    aktor(a, a.bas, x, y, s, yon=-0.3 if adim != "kurula" else 0.3, bas=-14 if adim == "goz" else 0, goz="kapali" if adim == "goz" else ("mutlu" if adim in ("kurula", "kopuk") else "acik"),
          zipla=18 * abs(sn(pi * a.vn)) if adim == "kurula" else 0, tut=yerel(x, y, s, *eller))
    su_y = 798
    ry = {"su": 22 + 44 * yumusak(u), "durula": 66 - 26 * yumusak(u)}.get(adim, 62)
    oval(c, 880, su_y, 470, ry, dolgu("#a8dcf5", 220))
    if adim in ("kopuk", "goz"):
        buyu = 0.35 + 0.75 * yumusak(u)
        for i, (dx, dy, r) in enumerate(((-300, -8, 66), (-150, -26, 88), (20, -34, 100), (190, -22, 84), (330, -6, 62))):
            kopuk(c, 880 + dx, su_y + dy, r * buyu, a.t, 1, 300 + i * 7, 9)
        kopuk(c, x, y - 535 * s, 104 * buyu, a.t, 1, 140, 20)
    elif adim == "durula":
        q = max(0.0, 1 - u * 1.4)
        for i in range(6):
            kopuk(c, 640 + i * 95, su_y - 14, 46 * q, a.t, 1, 150 + i, 8)
    koy(c, "ordek", 1220, su_y - 6 + 10 * sn(a.t * 2.4), 0.85, a.t, 7 * sn(a.t * 2), False)
    kutu(c, 330, 812, 1260, 400, 130, gecis("#ffffff", "#cfe3f1", 812, 1080))
    kutu(c, 290, 790, 1340, 66, 33, dolgu("#ffffff"))
    if adim in ("kopuk", "goz"):
        kutu(c, 1560, 700, 54, 110, 16, dolgu("#ffb3c4"))
        kutu(c, 1572, 668, 30, 36, 9, dolgu("#ff6fa5"))
    if adim == "kurula":
        kutu(c, x - 160, 588, 320, 272, 84, gecis("#fff5f9", "#ffd3e6", 588, 860))
        kutu(c, x - 160, 768, 320, 34, 16, dolgu("#ff8fb2"))
        isiltilar(c, a.t, x, 480, 380, 220, 7, 31, 48)
    if a.es:
        aktor(a, a.dost(), 235, 1022, 0.95, soyle=False, yon=0.7, goz="mutlu")
    c.restore()


@oyun("tuvaletyap", "karakter adım adım tuvalet rutinini yapar; nesne adım olur: sinyal (vücudunun sinyalini fark eder: tuvaletim geldi, karnını tutar hızlıca tuvalete yönelir), otur (klozete oturur), sifon (sifonu çeker), yika (lavaboda ellerini yıkar)")
def tuvaletyap(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.05)
    fon(a, o=30)
    adim = a.n if a.n in ("sinyal", "otur", "sifon", "yika") else ("sinyal", "otur", "sifon", "yika")[a.tek % 4]
    u, w = a.u, a.t * 6
    lx = 720
    cx = lx + 610 * yumusak(u) if adim == "yika" else lx
    kutu(c, lx - 170, 300, 340, 210, 36, gecis("#ffffff", "#dbe9f5", 300, 510))
    oval(c, lx, 292, 125, 26, dolgu("#ffffff"))
    dugme_y = 318 + (8 if adim == "sifon" and u > 0.15 else 0)
    if adim == "yika":
        aktor(a, a.bas, cx, 1030, 1.18, yon=0.45, goz="mutlu" if u > 0.6 else "acik",
              tut=yerel(cx, 1030, 1.18, (cx + 30, 730 + 10 * sn(w)), (cx + 210, 730 - 10 * sn(w))))
    elif adim == "sinyal":
        sx_ = lx + 460
        aktor(a, a.bas, sx_, 1030, 1.18, yon=0.45, goz="acik", bak=(0.6, 0.2), yat=7, bas=10,
              zipla=12 * abs(sn(pi * a.vn * 2)), tut=yerel(sx_, 1030, 1.18, (sx_ + 40, 832), (sx_ + 195, 852)))
        for k in range(3):
            q = (a.t * 1.6 + k / 3) % 1
            oval(c, sx_ + 125, 838, 30 + 58 * q, 24 + 44 * q, cizgi("#ff9f5a", 6, int(185 * (1 - q))))
        dusunce(c, 1445, 300, 132, sx_ + 130, 600, yumusak(u))
        if u > 0.45:
            koy(c, "lazimlik", 1445, 306, 1.05, a.t, 0, False)
    elif adim == "sifon":
        aktor(a, a.bas, cx, 1030, 1.18, yon=0.3, goz="acik", tut=yerel(cx, 1030, 1.18, (lx + 150, dugme_y + 36), (cx - 180, 720)))
    else:
        aktor(a, a.bas, cx, 1042, 1.18, yon=0.25, goz="mutlu", zipla=10 * abs(sn(pi * a.vn)),
              tut=yerel(cx, 1042, 1.18, (cx - 175, 715), (cx + 175, 715)))
    oval(c, lx + 150, dugme_y, 54, 21, dolgu("#ff9fb2"))   # sifon düğmesi aktörden önde görünür
    p = skia.Path()
    p.moveTo(lx - 185, 700)
    p.lineTo(lx + 185, 700)
    p.lineTo(lx + 122, 1035)
    p.lineTo(lx - 122, 1035)
    p.close()
    c.drawPath(p, gecis("#ffffff", "#d3e4f2", 700, 1035))
    oval(c, lx, 692, 190, 44, dolgu("#ffffff"))
    oval(c, lx, 692, 190, 44, cizgi("#b9d2e8", 8))
    oval(c, lx, 692, 128, 26, dolgu("#cfe7fa"))
    if adim == "sifon":
        for k in range(3):
            ang = a.t * 5 + k * 2.1
            gx, gy = lx + 64 * cs(ang), 692 + 13 * sn(ang)
            c.drawLine(gx, gy, gx + 30 * cs(ang + 1.57), gy + 8 * sn(ang + 1.57), cizgi("#5da9e3", 8, 200))
        if u > 0.55:
            isiltilar(c, a.t, lx + 150, dugme_y, 260, 150, 6, 41, 48)
    kutu(c, lx + 182, 428, 70, 100, 18, dolgu("#ffffff"))
    oval(c, lx + 217, 478, 15, 22, dolgu("#d7e6f5"))
    c.drawPath(yumru(lx + 214, 562, 30, 44, 0.7), dolgu("#ffffff"))
    sx = 1420
    kutu(c, sx - 54, 800, 108, 200, 20, gecis("#ffffff", "#d3e4f2", 800, 1000))
    oval(c, sx, 778, 168, 44, dolgu("#ffffff"))
    oval(c, sx, 774, 128, 30, dolgu("#cfe7fa"))
    p = skia.Path()
    p.moveTo(sx - 66, 770)
    p.cubicTo(sx - 66, 668, sx + 30, 664, sx + 54, 700)
    c.drawPath(p, cizgi("#9fb3ca", 20))
    kutu(c, sx - 76, 754, 20, 44, 8, dolgu("#9fb3ca"))
    if adim == "yika" and u > 0.25:
        for i in range(8):
            q = (a.t * 1.8 + i * 0.27) % 1
            c.drawLine(sx + 24, 712 + 70 * q, sx + 24, 736 + 70 * q, cizgi("#8fd6fb", 7, 210))
        kopuk(c, sx - 40, 786, 52 * min(1.0, u * 1.6), a.t, 1, 77, 8)
        kopuk(c, sx + 52, 790, 40 * min(1.0, u * 1.6), a.t, 1, 78, 7)
    if a.es:
        aktor(a, a.dost(), 300, 1022, 0.95, soyle=False, yon=0.7, goz="mutlu")
    c.restore()


@oyun("kemertak", "karakter araba koltuğuna oturup emniyet kemerini takar; nesne adım olur: otur (koltuğa oturur), tak (kemeri göğsünden geçirir), klik (kemer klik der, yıldızlar parlar)")
def kemertak(a):
    c = a.c
    kamera(a, 960, 580, 1, 1.05)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, 1920, 1080), gecis("#ffe3ee", "#ffd0e2", 0, 1080))
    adim = a.n if a.n in ("otur", "tak", "klik") else ("otur", "tak", "klik")[a.tek % 3]
    u = a.u
    c.save()
    c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(1120, 150, 620, 400), 56, 56), True)
    c.drawRect(skia.Rect.MakeXYWH(1120, 150, 620, 400), gecis("#aee2ff", "#e3f6ff", 150, 550))
    for i in range(3):
        tx = 1900 - ((a.t * 150 + i * 260) % 760)
        oval(c, tx, 470, 52, 62, dolgu("#8fd694"))
        kutu(c, tx - 9, 510, 18, 46, 7, dolgu("#a86f43"))
    c.restore()
    kutu(c, 1120, 150, 620, 400, 56, cizgi("#e897b8", 12))
    kutu(c, 600, 330, 330, 460, 70, dolgu("#8fd0ff"))
    kutu(c, 685, 215, 160, 125, 42, dolgu("#8fd0ff"))
    kutu(c, 600, 330, 330, 460, 70, cizgi("#5da9e3", 9))
    cx = 1180 - 390 * yumusak(u) if adim == "otur" else 790
    omuz, toka = (cx + 110, 650), (735, 752)
    uc = (omuz[0] + 230, omuz[1] + 205)
    if adim == "tak":
        k = yumusak(u)
        uc = (uc[0] + (toka[0] - uc[0]) * k, uc[1] + (toka[1] - uc[1]) * k)
        eller = [uc, (cx - 140, 760)]
    elif adim == "klik":
        eller = [(toka[0] - 40, toka[1]), (toka[0] + 55, toka[1] + 6)]
    else:
        eller = [(cx - 150, 770), (cx + 150, 770)]
    aktor(a, a.bas, cx, 1012, 1.12, yon=-0.35, goz="mutlu" if adim == "klik" else "acik",
          zipla=20 * abs(sn(pi * a.vn)) if adim == "klik" else 0, tut=yerel(cx, 1012, 1.12, *eller))
    if adim == "otur":
        c.drawLine(omuz[0], omuz[1], cx + 190, 830, cizgi("#5b7a99", 42))
        kutu(c, cx + 168, 812, 44, 36, 10, dolgu("#39415e"))
    else:
        son = uc if adim == "tak" else toka
        c.drawLine(omuz[0], omuz[1], son[0], son[1], cizgi("#5b7a99", 42))
        c.drawLine(omuz[0], omuz[1], son[0], son[1], cizgi("#8fb6d9", 16))
        kutu(c, son[0] - 24, son[1] - 19, 48, 38, 10, dolgu("#39415e"))
        kutu(c, son[0] - 12, son[1] - 9, 24, 18, 6, dolgu("#d7e6f5"))
        if adim == "klik":
            isiltilar(c, a.t, toka[0], toka[1], 300, 230, 8, 53, 54)
    kutu(c, 575, 775, 440, 105, 42, dolgu("#6db9ef"))
    if a.es:
        aktor(a, a.dost(), 1620, 1015, 0.95, soyle=False, yon=-0.7, goz="mutlu", **ALKIS(a))
    c.restore()


@oyun("renkkaristir", "karakter iki ana rengi kâseye döküp karıştırır, ara renk çıkar; nesne hedef renk olur: yesil (sarı+mavi), turuncu (kırmızı+sarı), mor (kırmızı+mavi)")
def renkkaristir(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=25)
    hedef = a.n if a.n in ("yesil", "turuncu", "mor") else ("yesil", "turuncu", "mor")[a.tek % 3]
    kaynak = {"yesil": ("#ffd22e", "#3d95f5"), "turuncu": ("#f5404e", "#ffd22e"), "mor": ("#f5404e", "#3d95f5")}[hedef]
    sira = {"yesil": (0, 1), "turuncu": (2, 0), "mor": (2, 1)}[hedef]
    jrenk = ("#ffd22e", "#3d95f5", "#f5404e")
    jx = (560, 790, 1020)
    u = a.u
    dokme = yumusak(min(1.0, u / 0.55))
    karis = yumusak(max(0.0, (u - 0.45) / 0.55))
    zemin_golge(c, 960, 930, 620)
    kutu(c, 380, 850, 1160, 54, 22, dolgu("#c98d5a"))
    for lx in (470, 1420):
        kutu(c, lx, 900, 46, 90, 14, dolgu("#a86f43"))
    kase_x, kase_y = 1300, 735
    for idx in range(3):
        x, renk = jx[idx], jrenk[idx]
        c.save()
        c.translate(x, 660)
        c.rotate(24 * dokme if idx in sira else 0)
        c.translate(-x, -660)
        kutu(c, x - 56, 706, 112, 124, 20, dolgu(renk, 240))
        kutu(c, x - 62, 660, 124, 170, 24, dolgu("#ffffff", 80))
        oval(c, x, 688, 52, 19, dolgu(renk))
        c.restore()
        if idx in sira and dokme > 0.03:
            p = skia.Path()
            p.moveTo(x + 86, 666)
            p.quadTo((x + 86 + kase_x - 150) / 2, 648, kase_x - 150, kase_y - 8)
            c.drawPath(p, cizgi(renk, int(18 * dokme) + 4))
    p = skia.Path()
    p.moveTo(kase_x - 210, kase_y)
    p.lineTo(kase_x + 210, kase_y)
    p.cubicTo(kase_x + 190, kase_y + 130, kase_x - 190, kase_y + 130, kase_x - 210, kase_y)
    p.close()
    c.drawPath(p, gecis("#ffffff", "#cfe3f1", kase_y, kase_y + 130))
    karis_rengi = karistir(kaynak[0], kaynak[1], karis)
    oval(c, kase_x, kase_y + 4, 196, 40, dolgu(karis_rengi))
    if karis > 0.05:
        for k in range(3):
            ang = a.t * 4.2 + k * 2.1
            gx, gy = kase_x + 130 * cs(ang), kase_y + 4 + 24 * sn(ang)
            c.drawLine(gx, gy, gx + 34 * cs(ang + 1.57), gy + 9 * sn(ang + 1.57), cizgi("#ffffff", 8, 170))
    kasik_u = (kase_x + 150, kase_y - 130 + 22 * sn(a.t * 3.2))
    c.drawLine(kase_x + 30, kase_y + 8, *kasik_u, cizgi("#a5703f", 17))
    aktor(a, a.bas, 1585, 1015, 1.12, yon=-0.6, goz="acik", tut=yerel(1585, 1015, 1.12, kasik_u, (1435, 770)))
    if a.es:
        aktor(a, a.dost(), 250, 1022, 0.95, soyle=False, yon=0.7, goz="mutlu")
    c.restore()


@oyun("sakinles", "karakter nefes egzersizi yapar; nesne adım olur: cicek (çiçeği koklar), nefes (gözleri kapalı derin nefes alır, nefes halkası büyür, 1-2-3 sayılır), mum (mumu üfler)")
def sakinles(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=25)
    adim = a.n if a.n in ("cicek", "nefes", "mum") else ("cicek", "nefes", "mum")[a.tek % 3]
    u = a.u
    zemin_golge(c, 960, 930, 560)
    kutu(c, 480, 860, 960, 52, 20, dolgu("#c98d5a"))
    for lx in (560, 1340):
        kutu(c, lx, 908, 44, 84, 14, dolgu("#a86f43"))
    koy(c, "cicek", 660, 795, 2.0, a.t, 4 * sn(a.t * 1.3), False)
    sondu = adim == "mum" and u > 0.72
    koy(c, "mum_sonuk" if sondu else "mum", 1355, 812, 1.7, a.t, 0, False)
    cx = 960 + (150 if adim == "mum" else -120) * yumusak(u)
    nefes = 1 + 0.018 * sn(a.t * 1.6)
    aktor(a, a.bas, cx, 1012, 1.16 * nefes, yon=0.5 if adim == "mum" else -0.5, goz="kapali" if adim == "nefes" else "mutlu",
          bak=((0.6 if adim == "mum" else -0.6), 0))
    if adim == "nefes":
        oval(c, cx, 675, 235 + 155 * yumusak(u), 255 + 150 * yumusak(u), cizgi("#ffffff", 8, int(175 - 60 * u)))
        for i in range(3):
            dx = cx - 95 + i * 95
            if u * 3 > i:
                oval(c, dx, 300, 34, 34, dolgu("#ffd22e"))
                oval(c, dx, 300, 34, 34, cizgi("#c98a12", 5))
            else:
                oval(c, dx, 300, 34, 34, cizgi("#ffffff", 6, 190))
    if adim == "cicek" and u > 0.3:
        kalpler(c, a.t, 660, 630, 4, gen=210, bos=150)
    if sondu:
        isiltilar(c, a.t, 1355, 640, 240, 160, 6, 23, 46)
    if a.es:
        aktor(a, a.dost(), 300, 1022, 0.95, soyle=False, yon=0.7, goz="mutlu")
    c.restore()


@oyun("balonkoruma", "karakterin etrafında koruma balonu belirir; nesne adım olur: balon (balon büyüyüp sarar), dur (hayır eli kalkar), kalp (balonun içinde sevgiyle durur, kalpler çıkar)")
def balonkoruma(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=25)
    adim = a.n if a.n in ("balon", "dur", "kalp") else ("balon", "dur", "kalp")[a.tek % 3]
    u = a.u
    zemin_golge(c, 960, 1015, 330)
    cx, cy, s = 960, 1010, 1.18
    r_frac = yumusak(u) if adim == "balon" else 1.0
    r = 150 + 300 * r_frac
    merkez_y = 780 - 130 * r_frac
    if a.es:
        aktor(a, a.dost(), 330, 1022, 0.95, soyle=False, yon=0.75, goz="acik")
    if adim == "dur":
        aktor(a, a.bas, cx, cy, s, yon=0.15, goz="acik", bak=(0.7 * sn(a.t * 3.2), 0),
              tut=yerel(cx, cy, s, (cx - 310, 545), (cx + 150, 760)))
    elif adim == "kalp":
        aktor(a, a.bas, cx, cy, s, yon=-0.55, goz="mutlu", bak=(-0.7, 0), zipla=16 * abs(sn(pi * a.vn)), **ALKIS(a))
    else:
        aktor(a, a.bas, cx, cy, s, yon=0.2, goz="acik", tut=yerel(cx, cy, s, (cx - 160, 640), (cx + 160, 640)))
    oval(c, cx, merkez_y, r, r * 1.05, dolgu("#bfe6ff", 55))
    oval(c, cx, merkez_y, r, r * 1.05, cizgi("#8fc7f2", 7, 210))
    oval(c, cx - r * 0.42, merkez_y - r * 0.5, r * 0.2, r * 0.13, dolgu("#ffffff", 170))
    if adim == "dur":
        koy(c, "el", cx - r + 55, 545 + 8 * sn(a.t * 2), 1.15, a.t, -6, False)
    if adim == "kalp":
        kalpler(c, a.t, cx, merkez_y - 40, 6, gen=r * 1.5, bos=120)
    c.restore()


@oyun("golge", "karanlık odada dev gölge, ışık açılınca normalleşir; nesne adım olur: golge (dev gölge büyür korkutur), nasil (fener ışığı oyuncak kulenin arkasında kesilir, duvarda kulenin kocaman gölgesi belirir: ışık engelin arkasından geçemez), isik (fener ışığı odayı aydınlatır, gölge küçülür)")
def golge(a):
    c = a.c
    kamera(a, 960, 580, 1, 1.05)
    adim = a.n if a.n in ("golge", "nasil", "isik") else ("golge", "nasil", "isik")[a.tek % 3]
    u = a.u
    aydin = yumusak(u) if adim == "isik" else (0.55 if adim == "nasil" else 0.1)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, 1920, 1080), gecis(karistir("#232c4e", "#b9d6f2", aydin), karistir("#161d36", "#e8f2fc", aydin), 0, 1080))
    c.drawRect(skia.Rect.MakeXYWH(0, 880, 1920, 200), dolgu(karistir("#2c3757", "#d7e7f7", aydin)))
    gx, gy = 1280, 400
    cx = 600
    fx, fy = cx + 235, 715
    p = skia.Path()
    p.moveTo(fx + 90, fy)
    if adim == "nasil":
        p.lineTo(982, 628)
        p.lineTo(982, 872)
    else:
        p.lineTo(gx - 160, gy - 150)
        p.lineTo(gx + 190, gy + 120)
    p.close()
    c.drawPath(p, dolgu("#ffe9a8", int(50 + 70 * aydin)))
    if adim == "nasil":
        kutu(c, 982, 752, 118, 118, 14, dolgu("#e8843c"))
        kutu(c, 998, 662, 86, 92, 12, dolgu("#f5404e"))
        tp = skia.Path()
        tp.moveTo(986, 664)
        tp.lineTo(1096, 664)
        tp.lineTo(1041, 586)
        tp.close()
        c.drawPath(tp, dolgu("#3d95f5"))
        kutu(c, gx - 165, gy + 96, 330, 250, 18, dolgu("#10162b", 205))
        tp2 = skia.Path()
        tp2.moveTo(gx - 175, gy + 98)
        tp2.lineTo(gx + 175, gy + 98)
        tp2.lineTo(gx, gy - 95)
        tp2.close()
        c.drawPath(tp2, dolgu("#10162b", 205))
    buyu = 1.75 if adim == "nasil" else 1.3 - 0.45 * aydin
    sal = (6 * sn(a.t * 1.8) if adim == "golge" else 4 * sn(a.t * 1.8))
    c.save()
    c.translate(gx, gy)
    c.rotate(sal)
    c.scale(buyu, buyu)
    oval(c, 0, 0, 105, 95, dolgu("#10162b", 212))
    for yon_ in (-1, 1):
        c.save()
        c.translate(yon_ * 58, -70)
        c.rotate(yon_ * 14)
        oval(c, 0, -108, 30, 118, dolgu("#10162b", 212))
        c.restore()
    c.restore()
    aktor(a, a.bas, cx, 1015, 1.12, yon=0.55, goz="mutlu" if adim == "isik" and u > 0.5 else "acik",
          bak=(0.7, -0.5), tut=yerel(cx, 1015, 1.12, (cx + 210, 720), (cx + 150, 800)))
    koy(c, "fener", fx, fy, 1.15, a.t, -18, False)
    if a.es:
        aktor(a, a.dost(), 330, 1022, 0.92, soyle=False, yon=0.7, goz="mutlu" if adim == "isik" and u > 0.5 else "acik")
    c.restore()


@oyun("giyin", "karakter adım adım giyinir; nesne adım olur: corap (çorap çiftinin sağını ve solunu ayağına giyer), ayakkabi (ayakkabısını giyer, bağcıklarını bağlar), fermuar (ceketin fermuarını çeker), dugme (gömleğin düğmelerini tek tek ilikler)")
def giyin(a):
    c = a.c
    kamera(a, 960, 600, 1, 1.05)
    fon(a, o=20)
    adim = a.n if a.n in ("corap", "ayakkabi", "fermuar", "dugme") else ("corap", "ayakkabi", "fermuar", "dugme")[a.tek % 4]
    u, w = a.u, a.t * 6
    zemin_golge(c, 960, 990, 420)
    x, y, s = 960, 1030, 1.28
    if adim == "fermuar":
        aktor(a, a.bas, x, y, s, goz="mutlu" if u > 0.8 else "acik",
              tut=yerel(x, y, s, (x - 240, 720 - 260 * yumusak(u)), (x + 120, 850)))
        jp = skia.Path()
        jp.moveTo(x - 175, 505)
        jp.cubicTo(x - 120, 462, x + 120, 462, x + 175, 505)
        jp.cubicTo(x + 205, 640, x + 195, 780, x + 170, 895)
        jp.lineTo(x - 170, 895)
        jp.cubicTo(x - 195, 780, x - 205, 640, x - 175, 505)
        jp.close()
        c.drawPath(jp, gecis("#5ec8d8", "#3aa7bd", 462, 895))
        yp = skia.Path()
        yp.moveTo(x - 54, 472)
        yp.lineTo(x + 54, 472)
        yp.lineTo(x, 545)
        yp.close()
        c.drawPath(yp, dolgu("#ffffff"))
        zy = 880 - 360 * yumusak(u)
        c.drawLine(x, 880, x, zy, cizgi("#2b5a66", 10))
        for i in range(9):
            yy = 860 - i * 56
            if yy > zy:
                c.drawLine(x - 14, yy, x + 14, yy, cizgi("#d7f2f7", 6))
        kutu(c, x - 17, zy - 8, 34, 42, 10, dolgu("#ffd22e"))
        oval(c, x, zy - 24, 11, 17, cizgi("#ffd22e", 8))
    elif adim == "dugme":
        dugmeler = (575, 655, 735, 815)
        el_y = 575 + 240 * yumusak(u)
        aktor(a, a.bas, x, y, s, goz="acik", tut=yerel(x, y, s, (x - 210, 760), (x + 30, el_y)))
        jp = skia.Path()
        jp.moveTo(x - 175, 505)
        jp.cubicTo(x - 120, 462, x + 120, 462, x + 175, 505)
        jp.cubicTo(x + 205, 640, x + 195, 780, x + 170, 895)
        jp.lineTo(x - 170, 895)
        jp.cubicTo(x - 195, 780, x - 205, 640, x - 175, 505)
        jp.close()
        c.drawPath(jp, gecis("#ffb37a", "#f0904a", 462, 895))
        yp = skia.Path()
        yp.moveTo(x - 54, 472)
        yp.lineTo(x + 54, 472)
        yp.lineTo(x, 545)
        yp.close()
        c.drawPath(yp, dolgu("#ffffff"))
        c.drawLine(x, 545, x, 895, cizgi("#c46a28", 7))
        dugmeler = (575, 655, 735, 815)
        el_y = 575 + 240 * yumusak(u)
        for i, byy in enumerate(dugmeler):
            if i == 0 and u < 0.85:
                oval(c, x, el_y, 21, 21, dolgu("#ffd22e"))
                oval(c, x, el_y, 21, 21, cizgi("#c98a12", 5))
                oval(c, x, byy, 8, 8, dolgu("#7a4a26"))
            else:
                oval(c, x, byy, 21, 21, dolgu("#ffd22e"))
                oval(c, x, byy, 21, 21, cizgi("#c98a12", 5))
                for dx, dy in ((-7, -7), (7, -7), (-7, 7), (7, 7)):
                    oval(c, x + dx, byy + dy, 3.5, 3.5, dolgu("#7a4a26"))
        if u > 0.85:
            isiltilar(c, a.t, x, 560, 240, 200, 6, 43, 46)
    else:
        if adim == "corap":
            eller = [(x - 230, 640 + 14 * sn(w)), (x + 230, 640 - 14 * sn(w))]
        else:
            eller = [(x - 305, 800 + 12 * sn(w)), (x + 305, 800 - 12 * sn(w))]
        aktor(a, a.bas, x, y, s, goz="acik", tut=yerel(x, y, s, *eller))
        if adim == "corap":
            koy(c, "corap", x, 640 + 16 * sn(w), 2.3, a.t, 6 * sn(w), False)
            koy(c, "corap", x + 345, 905, 1.7, a.t, -8, False)
            if u > 0.6:
                isiltilar(c, a.t, x + 300, 820, 170, 110, 5, 47, 44)
        else:
            koy(c, "ayakkabi", x, 835, 2.5, a.t, 0, False)
            for i in range(3):
                yy = 792 - i * 44
                acik = 60 * (1 - yumusak(u)) + 16
                c.drawLine(x - acik, yy, x + acik, yy - 16, cizgi("#ffffff", 10))
                c.drawLine(x + acik, yy, x - acik, yy - 16, cizgi("#ffffff", 10))
    if a.es:
        aktor(a, a.dost(), 1560, 990, 0.98, soyle=False, yon=-0.8, goz="mutlu", **ALKIS(a))
    c.restore()


@oyun("cal", "karakterler çalgı çalar: davul, gitar, zil; notalar uçuşur")
def cal(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    vur = abs(sn(2 * pi * a.vn))
    for i, k in enumerate(a.es[:2]):
        x, s = (400, 1520)[i], 0.98
        if i == 0:
            aktor(a, k, x, 905, s, soyle=False, goz="mutlu", tut=((-96, -170), (70 + 20 * sn(a.t * 14), -150)), esya=lambda cc: koy(cc, "🎸", -10, -190, 1.05, 0, 0, False))
        else:
            aktor(a, k, x, 905, s, soyle=False, goz="mutlu", tut=((-120, -300 - 40 * vur), (120, -300 - 40 * (1 - vur))),
                  esya=lambda cc: (koy(cc, "🔔", -128, -350 - 40 * vur, 0.5, 0, 24 * sn(a.t * 14), False), koy(cc, "🔔", 128, -350 - 40 * (1 - vur), 0.5, 0, 24 * sn(a.t * 14 + 1), False)))
    x, y, s = 960, 905, 1.12
    p = aktor(a, a.bas, x, y, s, goz="mutlu" if int(a.vn) % 2 else "acik", yat=0, tut=((-130, -230 - 90 * vur), (130, -230 - 90 * (1 - vur))))
    c.save()
    c.translate(x, 810)
    c.scale(1.9 + 0.05 * a.v, 1.5 - 0.05 * a.v)
    nesne(c, "davul", a.t)
    c.restore()
    for d, v in ((-1, vur), (1, 1 - vur)):
        hx, hy = x + d * 130 * s, y + (-230 - 90 * v) * s
        c.drawLine(hx, hy, x + d * 50, 690 - 60 * v, cizgi("#c98a55", 15))
        oval(c, x + d * 50, 690 - 60 * v, 14, 14, dolgu("#ffffff"))
    kollari_ciz(c, a.bas, x, y, s, p)
    for i in range(7):
        q = (a.t * 0.4 + i / 7) % 1
        koy(c, "nota", 260 + i * 235 + 40 * sn(a.t * 2 + i), 620 - 560 * q, 0.6 * sn(pi * q), a.t, 14 * sn(a.t * 3 + i), False)
    c.restore()


# ---------------------------------------------------------------- yolculuk ve doğa
@oyun("kos", "karakterler koşar, manzara arkadan akar; nesne varsa ona doğru koşarlar", True)
def kos(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.05)
    kayan(a, 720)
    for i, k in enumerate(a.es[:2]):
        toz(c, 360 - i * 270, 870, a.t + i)
        kosan(a, k, 440 - i * 270, 866, 0.84, soyle=False, goz="mutlu")
    toz(c, 760, 905, a.t)
    kosan(a, a.bas, 850, 905, 1.1)
    if a.n:
        x = 1520 - 130 * a.u
        zemin_golge(c, x, 880, 120)
        koy(c, a.n, x, 690 - 70 * abs(sn(pi * a.vn)), 1.35, a.t, 8 * sn(a.t * 5))
    for i in range(7):
        q = (a.t * 2.2 + i * 0.31) % 1
        c.drawLine(G + 200 - 2500 * q, 180 + i * 105, G + 420 - 2500 * q, 180 + i * 105, cizgi("#ffffff", 7, 110))
    c.restore()


@oyun("yuruyus", "bütün karakterler sıra olup yürür, manzara akar")
def yuruyus(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.05)
    kayan(a, 260)
    hep = [a.bas, *a.es][:4]
    for i, k in reversed(list(enumerate(hep))):
        q = pi * a.vn - i * 0.6
        aktor(a, k, 960 + (len(hep) - 1) * 190 - i * 380, 905 - (i % 2) * 16, 0.88 if i else 0.98, soyle=not i, ayak=sn(q), zipla=22 * abs(sn(q)), yat=5 * sn(q), yon=0.75,
              kol=[40 + 30 * sn(q), 70, 40 - 30 * sn(q), 70], goz="mutlu" if (int(a.vn) + i) % 4 == 0 else "acik")
    c.restore()


@oyun("bin", "karakterler araca binip yola çıkar (araba, otobüs, tren, uçak, gemi...); nesne araç olmalı", True)
def bin_(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.05)
    n = a.n or "araba"
    hava, deniz = n in HAVA, n in DENIZ
    sola = n not in ("araba", "otobus", "ucak", "gemi")               # tren ve emoji araçlar sola bakar
    if deniz:
        _acik_deniz(a)
    else:
        kayan(a, -620 if sola else 620)
    d = 26 * sn(a.t * 2.2) if hava or deniz else 7 * sn(a.t * 13)
    x, y = 960, (520 if hava else 660) + d

    def arac():
        c.save()
        c.translate(x, y + 90)
        c.rotate(4 * sn(a.t * 1.7) if hava or deniz else 1.2 * sn(a.t * 11))
        c.scale(3.6, 2.9)
        if n == "gemi" and yarim:
            c.clipRect(skia.Rect.MakeLTRB(-120, 36, 120, 120))       # yelkenin önünde, gövdenin içinde otururlar
        nesne(c, n, a.t)
        c.restore()
    yarim = False
    if n == "gemi":
        arac()
        yarim = True
    boy = 150 if hava else 170 if n == "gemi" else 120 if n == "tren" else 50
    for i, k in enumerate([a.bas, *a.es][:2]):
        aktor(a, k, x + (190 - i * 370 if n == "gemi" else 70 - i * 210) * (-1 if sola else 1), y + boy, 0.78, False, soyle=i == 0, yon=-0.7 if sola else 0.7, yat=0, goz="mutlu",
              kol=[22, 18, 122, 14 + 24 * sn(a.t * 10)] if i == 0 else [122, 14 + 20 * sn(a.t * 9), 24, 20])
    arac()
    if deniz:
        for j in range(3):
            _dalga(c, 850 + j * 56, 20, a.t * (3 - j * 0.5) + j, j, 235)
    elif not hava:
        toz(c, x + (330 if sola else -330), 890, a.t, 1 if sola else -1)
    c.restore()


def _acik_deniz(a):
    """Gökyüzü, ada ve dalgalar."""
    c = a.c
    c.drawPaint(gecis("#5cc3fb", "#dff5ff", 0, 700))
    koy(c, "gunes", 1620, 180, 1.35, a.t)
    for i in range(3):
        koy(c, "bulut", G + 300 - (a.t * (22 + 9 * i) + i * 760) % (G + 600), 150 + (i % 2) * 130, 1.4 - 0.3 * i, a.t, 0, False)
    c.drawPath(yumru(330, 660, 330, 74), dolgu("#ffe2a0"))
    koy(c, "🌴", 330, 510, 1.5, a.t, 2 * sn(a.t * 1.6), False)
    _dalga(c, 650, 10, a.t * 1.6, 0, 255)
    _dalga(c, 760, 14, a.t * 2 + 2, 1, 150)


def _dalga(c, y, boy, faz, j, o):
    p = skia.Path()
    p.moveTo(-300, 1300)
    for i in range(30):
        p.lineTo(-300 + i * 90, y + boy * sn(i * 0.8 + faz))
    p.lineTo(2400, 1300)
    p.close()
    c.drawPath(p, dolgu(["#6cc6f7", "#4fb0ec", "#3d9ae0"][j], o))


@oyun("uc", "karakter balonlarla bulutların arasında uçar", True)
def uc(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    c.drawPaint(gecis("#3f4a9c", "#8f86d0", 0, 1080) if a.sn in ("gece", "uzay") else gecis("#4fb7f7", "#d6f3ff", 0, 1080))
    z = random.Random(8)
    for i in range(9):
        s, h = z.uniform(0.9, 2.4), z.uniform(180, 420)
        koy(c, "yildiz" if a.sn == "uzay" else "bulut", G + 400 - (z.uniform(0, G + 900) + a.t * h) % (G + 900), z.uniform(120, 980), s * (0.4 if a.sn == "uzay" else 1), a.t, 0, False)
    q = sn(a.t * 2)
    for i, k in enumerate(a.es[:2]):
        aktor(a, k, 430 + i * 1060, 760 + i * 90 + 40 * sn(a.t * 1.8 + i * 2), 0.72, False, soyle=False, yat=10, kol=[92 + 26 * q, 8, 92 + 26 * q, 8], goz="mutlu")
    x, y = 960, 900 + 46 * q
    if a.n and a.n != "bulut":
        koy(c, a.n, 1420, 330 + 40 * sn(a.t * 1.5), 1.25, a.t)
    el = (x + 165, y - 460)
    for i, r in enumerate(("#ff5d8f", "#ffd84a", "#7bdc7f")):
        bx, by = x + 90 + i * 105 + 14 * sn(a.t * 2 + i), y - 730 + abs(i - 1) * 40
        c.drawLine(bx, by + 90, *el, cizgi("#ffffff", 5))
        c.drawPath(yumru(bx, by, 74, 90), isik(acik(r, 0.4), r, bx - 24, by - 34, 120))
    aktor(a, a.bas, x, y, 0.98, False, yat=0, goz="mutlu", tut=((-150, -300 + 20 * q), ((el[0] - x) / 0.98, (el[1] - y) / 0.98)), ayak=q)
    c.restore()


@oyun("yuz", "karakter simitle denizde yüzer, balıklar geçer", True)
def yuz(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.05)
    _acik_deniz(a)
    q = sn(a.t * 2.4)
    for i, k in enumerate(a.es[:2]):
        aktor(a, k, 420 + i * 1100, 1120 + 20 * sn(a.t * 2 + i), 0.86, False, soyle=False, goz="mutlu", kol=[110 + 20 * q, 10, 110 - 20 * q, 10])
    x, y = 960, 1130 + 24 * q
    aktor(a, a.bas, x, y, 1.12, False, yat=6 * q, goz="mutlu", kol=[104 + 24 * sn(a.t * 5), 14, 104 - 24 * sn(a.t * 5), 14])
    for i in range(12):
        c.drawArc(skia.Rect.MakeLTRB(x - 190, y - 290, x + 190, y - 170), i * 30, 30, False, cizgi("#ff5d6c" if i % 2 else "#ffffff", 54))
    for j in range(3):
        _dalga(c, 880 + j * 62, 18, a.t * (2.6 - j * 0.4) + j * 2, j, 200)
    for i in range(3):
        bx = G + 200 - (a.t * 210 + i * 760) % (G + 500)
        koy(c, a.n if a.n and i == 1 else "balik", bx, 940 + (i % 2) * 40 - 120 * max(0, sn(a.t * 1.6 + i * 2)), 0.62, a.t + i, 10 * sn(a.t * 3 + i), False)
    c.restore()


@oyun("yagis", "yağmur yağar, karakter şemsiye altında; nesne \"kar\" ise kar yağar", True)
def yagis(a):
    c = a.c
    kar = a.n in ("kar", "kardanadam") or a.sn == "kis"
    kamera(a, 960, 540, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    c.drawPaint(dolgu("#5a6f9a", 26 if kar else 80))
    for i in range(6):
        c.save()
        c.translate(G + 350 - (a.t * 26 + i * 440) % (G + 700), 60 + (i % 2) * 70)
        c.scale(2.7, 2.2)
        _bulut(c, a.t, "#eef3fb" if kar else "#aab6d0")
        c.restore()
    x, y, s = 960, 905, 1.12
    for i, k in enumerate(a.es[:2]):
        aktor(a, k, (330, 1600)[i], 905, 0.88, soyle=False, zipla=60 * abs(sn(pi * a.vn + i)), goz="mutlu", kol=[118, 12, 118, 12])
    if kar:
        aktor(a, a.bas, x, y, s, bak=(0, -1.2), goz="mutlu", tut=((-150, -330 + 12 * sn(a.t * 3)), (150, -330 - 12 * sn(a.t * 3))), zipla=30 * abs(sn(pi * a.vn)))
    else:
        c.drawLine(x + 190, y - 230, x + 45, 200, cizgi("#8a5a2a", 16))
        aktor(a, a.bas, x, y, s, goz="mutlu", yat=0, tut=((-120, -160), (165, -240)))
        p = skia.Path()
        p.addArc(skia.Rect.MakeLTRB(x - 330, 20, x + 420, 480), 180, 180)
        p.close()
        c.drawPath(p, gecis("#ff7fb8", "#ff5d8f", 20, 260))
        for i in range(4):
            oval(c, x + 45 - 281 + i * 187, 252, 94, 26, dolgu("#ffd84a" if i % 2 else "#ffffff"))
    z = random.Random(12)
    for i in range(110):
        px, h = z.uniform(-60, G + 60), z.uniform(170, 300) if kar else z.uniform(900, 1300)
        py = (z.uniform(0, 1180) + a.t * h) % 1180 - 50
        if kar:
            oval(c, px + 24 * sn(a.t * 1.5 + i), py, 6 + i % 7, 6 + i % 7, dolgu("#ffffff", 240))
        elif not (x - 330 < px < x + 420 and py > 210):
            c.drawLine(px, py, px - 7, py + 36, cizgi("#bfe6ff", 6, 220))
    for i in range(0 if kar else 8):
        q = (a.t * 1.7 + i * 0.29) % 1
        oval(c, (i * 277) % G, 930 + (i % 3) * 40, 70 * q, 13 * q, cizgi("#ffffff", 5, int(230 * (1 - q))))
    c.restore()


@oyun("buyu", "karakter tohumu sular; bitki ya da nesne topraktan büyür", True)
def buyu(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    ox = 1220
    c.drawPath(yumru(ox, 880, 250, 62), dolgu("#8a5a36"))
    c.drawPath(yumru(ox - 20, 862, 200, 36), dolgu("#a8734a"))
    q = yumusak((a.u - 0.25) / 0.6)
    boy, ucx = 420 * q, ox + 10 * sn(a.t * 2)
    if q:
        c.drawLine(ox, 860, ucx, 860 - boy, cizgi("#3fa854", 24))
        for i in range(3):
            if q > 0.25 + i * 0.2:
                z = max(0.0, esnek((q - 0.25 - i * 0.2) / 0.15))
                c.save()
                c.translate(ox, 860 - 90 - i * 100)
                c.rotate((-1) ** i * 34)
                oval(c, (-1) ** i * 66 * z, 0, 70 * z, 26 * z, dolgu("#5fc46a"))
                c.restore()
        koy(c, a.n or "cicek", ucx, 860 - boy - 40, 1.6 * esnek((q - 0.55) / 0.45), a.t, 6 * sn(a.t * 2))
    dok = a.u < 0.62

    def kova(cc):
        cc.save()
        cc.translate(178, -262)
        cc.rotate(24 + 4 * sn(a.t * 4))
        cc.drawLine(50, 0, 160, -60, cizgi("#3d95f5", 24))
        oval(cc, 166, -64, 24, 32, dolgu("#7fc4ff"))
        kutu(cc, -72, -70, 144, 132, 22, gecis("#7fc4ff", "#3d95f5", -70, 62))
        cc.restore()
    aktor(a, a.bas, 600, 905, 1.1, yon=0.9, yat=0, bak=(0.5, 0.4 if dok else -1), goz="acik" if dok else "mutlu", zipla=0 if dok else 44 * abs(sn(pi * a.vn)),
          **(dict(tut=((95, -200), (150, -290)), esya=kova) if dok else dict(tut=((-150, -420), (150, -420)))))
    if dok:
        for i in range(16):
            r = (a.t * 1.7 + i / 16) % 1
            oval(c, 995 + 210 * r + (i % 4) * 12, 620 + 250 * r * r, 8, 12, dolgu("#6cc6f7", 240))
    else:
        isiltilar(c, a.t, ox, 420, 280, 160, 7, 23, 52)
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("dev", "nesne kocaman olur, karakter başını kaldırıp şaşkınlıkla bakar", True)
def dev(a):
    c = a.c
    q = max(0.0, esnek((a.y - 0.2) / 0.9))
    vur = math.exp(-4 * (a.vn % 1))
    kamera(a, 960, 540, 1, 1.05)
    c.translate(0, 9 * sn(a.t * 40) * vur * (q > 0.9))
    a.sh.ciz(c, a.t, a.v)
    zemin_golge(c, 1240, 900, 420 * q)
    koy(c, a.n or "agac", 1240, 880 - 390 * q - 20 * abs(sn(pi * a.vn)), 3.9 * q, a.t, 2.5 * sn(a.t * 2), False)
    aktor(a, a.bas, 470, 905, 0.72, yon=0.95, bak=(0.6, -1.4), bas=-12, goz="saskin", tut=((-150, -330), (150, -370)), zipla=26 * vur)
    if a.es:
        aktor(a, a.dost(), 220, 880, 0.6, soyle=False, yon=0.95, bas=-12, goz="saskin")
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("minik", "nesne minicik görünür, karakter eğilip sevgiyle bakar", True)
def minik(a):
    c = a.c
    kamera(a, 1000, 640, 1, 1.05)
    fon(a, o=0)
    zemin_golge(c, 1260, 850, 60)
    koy(c, a.n or "ari", 1260, 800 - 34 * abs(sn(2 * pi * a.vn)), 0.52, a.t, 10 * sn(a.t * 5))
    aktor(a, a.bas, 760, 1010, 1.2, yon=1.0, yat=8, bas=9, bak=(0.8, 1), goz="mutlu" if a.u > 0.5 else "acik", tut=((40, -170), (190, -190)))
    if a.u > 0.4:
        kalpler(c, a.t, 1260, 700, 4)
    c.restore()


# ---------------------------------------------------------------- ev ve günlük hayat
def _yildizi(x, y, r):
    p = skia.Path(yildiz_yolu(r))
    p.offset(x, y)
    return p


@oyun("uyu", "karakter yatağında yorganın altında uyur; nesne varsa rüyasında onu görür", True)
def uyu(a):
    c = a.c
    kamera(a, 960, 520, 1, 1.05)
    c.drawPaint(gecis("#3b3f86", "#5b5fae", 0, 1080))
    for i in range(26):
        oval(c, (i * 397) % G, (i * 211) % 420, 5, 5, dolgu("#fff3a8", int(120 + 120 * abs(sn(a.t * 1.5 + i)))))
    koy(c, "ay", 1700, 190, 1.1, a.t)
    kutu(c, 420, 170, 1080, 1100, 70, dolgu("#c98a55"))
    kutu(c, 460, 230, 1000, 1100, 50, dolgu("#fff6e6"))
    kim = [a.bas, *a.es][: 1 + a.tek % 2]                    # ikinci gelişte iki arkadaş yan yana uyur
    for i, k in enumerate(kim):
        x = 960 + (i - (len(kim) - 1) / 2) * 460
        c.drawPath(yumru(x, 420, 230, 140, 0.75), gecis("#ffffff", "#dfe8fb", 290, 560))
        aktor(a, k, x, 985, 1.05, False, soyle=False, goz="kapali", agiz="u" if sn(a.t * 1.9) > 0 else "kapali", acik=0.35, yat=0, ezil=0, bas=6 * sn(a.t * 0.9 + i), kulak=0, tut=((-96, -232), (96, -232)))
    n = 12 * sn(a.t * 1.9)
    p = skia.Path()
    p.moveTo(440, 760 - n)
    p.cubicTo(700, 716 - n, 820, 742 - n, 960, 726 - n)
    p.cubicTo(1130, 706 - n, 1300, 744 - n, 1480, 756 - n)
    p.lineTo(1480, 1300)
    p.lineTo(440, 1300)
    p.close()
    c.drawPath(p, gecis("#8b6bff", "#6a4fd8", 700, 1080))
    c.save()
    c.clipPath(p, True)
    for i in range(18):
        c.drawPath(_yildizi(500 + (i % 6) * 176 + (i // 6 % 2) * 88, 840 + (i // 6) * 96, 24), dolgu("#ffd84a", 210))
    c.drawPath(p, cizgi("#c9b8ff", 44))
    c.restore()
    for i in range(3):
        q = (a.t * 0.42 + i / 3) % 1
        yazi(c, "Z", 1230 + 150 * q + 24 * sn(a.t * 2 + i), 380 - 260 * q, 60 + 70 * q, "#ffffff", "#8b6bff", 12)
    if a.n and a.n not in ("ay", "yildiz", "yastik"):
        q = dusunce(c, 300, 250, 170, 700, 380, a.y / 1.2)
        _zemin(c, 300, 250, 110 * q)
        koy(c, a.n, 300, 250, 0.8 * q, a.t, 0, False)
    c.restore()


@oyun("uyan", "karakter yatağında gerinip uyanır, güneş doğar")
def uyan(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    q = yumusak(a.u * 1.6)
    c.drawPaint(gecis(karistir("#5b5fae", "#7fd0ff", q), karistir("#8f86d0", "#ffe9b8", q), 0, 900))
    koy(c, "gunes", 1560, 760 - 500 * q, 1.7, a.t)
    kutu(c, 300, 560, 1000, 700, 60, dolgu("#c98a55"))
    kutu(c, 330, 610, 940, 700, 40, dolgu("#fff6e6"))
    c.drawPath(yumru(800, 640, 260, 120, 0.75), gecis("#ffffff", "#dfe8fb", 520, 760))
    g = yumusak((a.u - 0.3) / 0.25)
    esne = 0.2 < g < 1
    aktor(a, a.bas, 800, 1130, 1.25, False, goz="mutlu" if a.u > 0.75 else "acik" if g > 0.2 else "kapali", ezil=-0.7 * g, yat=0, tut=((-90 - 90 * g, -240 - 250 * g), (90 + 90 * g, -240 - 250 * g)),
          agiz="a" if esne else a.agiz, acik=0.9 if esne else a.acik)
    kutu(c, 300, 890, 1000, 500, 50, gecis("#8b6bff", "#6a4fd8", 890, 1080))
    kutu(c, 300, 890, 1000, 46, 23, dolgu("#c9b8ff"))
    c.restore()


@oyun("oku", "karakter kitap açar, nesneler sayfalardan fırlar", True)
def oku_(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    fon(a, o=0)
    q = max(0.05, yumusak(a.y / 0.6))
    c.drawPath(cokgen((700, 760), (1220, 760), (1740, -100), (180, -100)), gecis("#ffffff", "#ffe98a", 0, 760, int(120 * q)))
    aktor(a, a.bas, 960, 960, 1.28, bak=(0, 1 if a.u < 0.3 else -0.6), goz="acik" if a.u < 0.4 else "saskin", yat=0, bas=3 * sn(a.t * 2), kol=[20, 20, 20, 20])
    for d in (-1, 1):
        kutu(c, 960 + (0 if d > 0 else -390 * q), 726, 390 * q, 260, 20, dolgu("#ff7a5a"))
        kutu(c, 960 + (6 if d > 0 else -368 * q), 710, 362 * q, 250, 16, gecis("#ffffff", "#f3e9d6", 710, 960))
        for i in range(5):
            c.drawLine(960 + d * 50 * q, 760 + i * 36, 960 + d * (300 - i % 2 * 60) * q, 760 + i * 36, cizgi("#d9c9ac", 8))
    for d in (-1, 1):
        yumruk(c, 960 + d * 390 * q, 870, 38, a.bas)
    ns = a.ns or ["yildiz", "kalp"]
    for i in range(3):
        z = (a.y - 0.5 - i * 0.45) / 0.9
        if z > 0:
            koy(c, ns[i % len(ns)], 960 + (i - 1) * 580 * yumusak(z), 700 - (420 if i != 1 else 0) * yumusak(z) - 20 * sn(a.t * 2.4 + i), (1.2 if i != 1 else 0.6) * esnek(z), a.t + i, 10 * sn(a.t * 2 + i))
    isiltilar(c, a.t, 960, 480, 520, 260, 8, 25, 40)
    c.restore()


@oyun("giy", "karakter nesneyi (şapka, atkı, mont, eldiven...) giyer, arkadaşı alkışlar", True)
def giy(a):
    c = a.c
    kamera(a, 960, 520, 1, 1.05)
    fon(a, o=10)
    q, n = yumusak((a.u - 0.15) / 0.3), _giy_nesnesi(a)
    hy = -520 if n in SAPKA or n in ("🧢", "👒") else -205
    x, bitti = 900, q >= 1
    aktor(a, a.bas, x, 1010, 1.24, goz="mutlu" if bitti else "acik", yat=0, bak=(0, 0 if bitti else -1), zipla=40 * abs(sn(pi * a.vn)) * bitti, tut=((-150, -340), (150, -340)) if bitti else ((-130, hy + 60), (130, hy + 60)),
          esya=lambda cc: koy(cc, n, 0, hy - 420 * (1 - q), 1.25, 0, 0, False))
    if bitti:
        isiltilar(c, a.t, x, 560, 420, 280, 9, 26, 54)
    if a.es:
        aktor(a, a.dost(), 1560, 960, 0.98, soyle=False, yon=-0.8, goz="mutlu", **ALKIS(a))
    c.restore()


@oyun("pisir", "karakter şef şapkasıyla tencereyi karıştırır, nesneler içine düşer", True)
def pisir(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    fon(a, o=20)
    x, y, s, w = 960, 940, 1.16, a.t * 5
    k = (x + 120 * cs(w), 660 + 16 * sn(w))
    p = aktor(a, a.bas, x, y, s, goz="mutlu", bak=(0, 0.8), yat=0, bas=0, ezil=0, tut=yerel(x, y, s, (x - 230, 740), k))
    for dx, dy, r in ((-74, 0, 62), (0, -34, 78), (74, 0, 62)):
        oval(c, x + dx, 292 + dy + 4 * sn(a.t * 3), r, r * 0.9, dolgu("#ffffff"))
    kutu(c, x - 96, 300, 192, 66, 16, dolgu("#e4eaf6"))
    ns = a.ns or ["havuc", "elma"]
    for i in range(4):
        q = a.y * 0.8 - i * 0.5
        if 0 < q < 1:
            koy(c, ns[i % len(ns)], x + (-250, 250, -200, 210)[i], -60 + 800 * q * q, 0.75, a.t, 260 * q, False)
    kutu(c, 610, 760, 700, 400, 70, gecis("#ff7a6a", "#d9453f", 760, 1080))
    for d in (-1, 1):
        kutu(c, 960 + d * 390 - 60, 810, 120, 44, 22, dolgu("#5b4a57"))
    oval(c, 960, 764, 350, 62, dolgu("#5b4a57"))
    oval(c, 960, 770, 322, 48, gecis("#ffb347", "#ff8a3d", 720, 820))
    for i in range(6):
        q = (a.t * 1.1 + i / 6) % 1
        oval(c, 760 + i * 80, 772, 26 * q, 12 * q, dolgu("#ffd89a", int(255 * (1 - q))))
    c.drawLine(*k, k[0] - 30 * cs(w), 780, cizgi("#a5703f", 24))
    kollari_ciz(c, a.bas, x, y, s, p)
    for i in range(5):
        q = (a.t * 0.5 + i / 5) % 1
        oval(c, 640 + i * 160 + 30 * sn(a.t * 2 + i), 690 - 420 * q, 40 + 50 * q, 36 + 40 * q, dolgu("#ffffff", int(100 * (1 - q))))
    c.restore()


@oyun("boya", "karakter fırçayla tuvale nesnenin resmini boyar", True)
def boya_(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    fon(a, o=10)
    for x0, x1 in ((1010, 930), (1530, 1610)):
        c.drawLine(x0, 740, x1, 1080, cizgi("#a5703f", 30))
    kutu(c, 900, 110, 740, 640, 24, dolgu("#c98a55"))
    kutu(c, 930, 140, 680, 580, 12, dolgu("#ffffff"))
    n, q, w = a.n or "gokkusagi", min(1, a.u / 0.75), a.t * 7
    kx, ky = 1270 + 260 * sn(w), 170 + 520 * q + 26 * cs(w)
    c.save()
    c.clipRect(skia.Rect.MakeLTRB(930, 140, 1610, ky + 30), skia.ClipOp.kIntersect, True)
    koy(c, n, 1270, 430, 2.1, 0, 0, False)
    c.restore()
    renk = {"renk_kirmizi": "#f5404e", "renk_mavi": "#3d95f5", "renk_sari": "#ffd22e", "renk_yesil": "#3dbb5b", "renk_turuncu": "#ff8a1f", "renk_mor": "#9457eb", "renk_pembe": "#ff7fb8"}.get(n, "#ff5d8f")
    x, y, s = 560, 1000, 1.2
    el = (min(930, kx - 250), 420 + (ky - 170) * 0.55) if q < 1 else (745, 540)
    aktor(a, a.bas, x, y, s, yon=0.95, yat=0, goz="acik" if q < 1 else "mutlu", tut=yerel(x, y, s, (400, 770), el))
    c.drawPath(yumru(350, 780, 120, 74), dolgu("#e9c79a"))
    for i, r in enumerate(("#f5404e", "#ffd22e", "#3dbb5b", "#3d95f5")):
        oval(c, 284 + i * 46, 762 + (i % 2) * 34, 21, 18, dolgu(r))
    if q < 1:
        c.drawLine(el[0] - 40, el[1] + 26, kx - 34, ky + 14, cizgi("#8a5a2a", 20))
        oval(c, kx - 14, ky + 4, 34, 24, dolgu(renk))
        yumruk(c, *el, 34, a.bas)
    else:
        isiltilar(c, a.t, 1270, 430, 340, 260, 9, 27, 56)
    c.restore()


# ---------------------------------------------------------------- duygu ve ilişki
@oyun("dur", "arkadaşı elini kaldırıp durdurur: tehlike ya da yanlış davranış uyarısı; nesne karakterin elindedir", True)
def dur(a):
    c = a.c
    kamera(a, 960, 540, 1.02, 1.05)
    a.sh.ciz(c, a.t, a.v)
    q = yumusak(a.y / 0.55)
    k = (1290, 905, 1.12)
    x = 60 + 440 * q
    esya = (lambda cc: koy(cc, a.n, 128, -240, 0.75, a.t, 0, False)) if a.n else None
    el = ((70, -215), (128, -190)) if a.n else ((-140, -330), (140, -330))
    if q < 1:
        toz(c, x - 60, 905, a.t)
        kosan(a, a.bas, x, 905, 1.05, soyle=False, tut=el if a.n else None, esya=esya)
    else:
        aktor(a, a.bas, x + 12 * math.exp(-3 * a.y) * sn(a.t * 30), 905, 1.05, soyle=False, yon=0.95, yat=-7 * math.exp(-2 * a.y), goz="saskin", agiz="o", acik=0.45, tut=el, esya=esya)
    z = max(0.0, esnek((a.y - 0.35) / 0.5))
    if z > 0.02:
        c.save()
        c.translate(930, 400)
        c.scale(z, z)
        c.rotate(4 * sn(a.t * 6))
        c.drawPath(yildiz_yolu(238, 0.924, 8), dolgu("#ffffff"))
        c.drawPath(yildiz_yolu(212, 0.924, 8), dolgu("#f5404e"))
        c.restore()
        pati(c, 930, 430, 4 * sn(a.t * 6), a.dost(), 0.74 * z, kol=0)
    aktor(a, a.dost(), *k, yon=-0.95, yat=0, goz="kizgin" if a.u < 0.6 else "acik", tut=yerel(*k, (1080 + 5 * sn(a.t * 6), 560), (1430, 720)))
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("uzgun", "karakter üzülür, üstünde bulut dolaşır; sonra arkadaşı gelip teselli eder", True)
def uzgun(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    fon(a, ton="#7f8fc0", o=70)
    x, y, s = 900, 1010, 1.36
    aktor(a, a.bas, x, y, s, goz="uzgun", bas=8 + 3 * sn(a.t * 1.6), yat=0, bak=(0, 1), kulak=-22, kol=[14, 8, 14, 8], ezil=0.2, **({} if a.acik > 0.4 else {"agiz": "uzgun"}))
    for i in range(2):
        q = (a.t * 0.7 + i / 2) % 1
        oval(c, x - 88 + i * 176, 540 + 190 * q, 13, 19, dolgu("#6cc6f7", int(250 * (1 - q * 0.6))))
    c.save()
    c.translate(x + 20 * sn(a.t), 110)
    c.scale(2.0, 1.8)
    _bulut(c, a.t, "#8b97ba")
    c.restore()
    for i in range(12):
        q = (a.t * 1.5 + i * 0.37) % 1
        rx = x - 190 + (i * 83) % 400
        if abs(rx - x) > 60 or q < 0.3:
            c.drawLine(rx, 170 + 420 * q, rx, 200 + 420 * q, cizgi("#bfe6ff", 6, int(220 * (1 - q))))
    if a.n:
        q = dusunce(c, 380, 360, 200, 760, 470, a.y / 0.9)
        _zemin(c, 380, 360, 125 * q)
        koy(c, a.n, 380, 360, 0.9 * q, a.t, 0, False)
    if a.es and a.u > 0.45:
        q = yumusak((a.u - 0.45) / 0.2)
        aktor(a, a.dost(), 1760 - 390 * q, 1010, 1.15, soyle=False, yon=-0.9, yat=0, tut=((-190, -250), (90, -160)))
    c.restore()


@oyun("saril", "iki karakter birbirine sarılır, kalpler uçar")
def saril(a):
    c = a.c
    kamera(a, 960, 560, 1.02, 1.05)
    a.sh.ciz(c, a.t, a.v)
    q = yumusak(a.u / 0.35)
    d, b = 300 - 165 * q, 5 * sn(pi * a.vn)
    aktor(a, a.dost(a.tek), 960 + d, 905, 1.08, soyle=False, yon=-0.9, yat=-6 * q + b, goz="mutlu", tut=((-60 - 120 * q, -240), (60 - 90 * q, -190)))
    aktor(a, a.bas, 960 - d, 905, 1.12, yon=0.9, yat=6 * q + b, goz="mutlu", tut=((-60 + 90 * q, -190), (60 + 130 * q, -240)))
    if q > 0.7:
        kalpler(c, a.t, 960, 330, 10, gen=420)
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("selam", "karakterler sırayla öne çıkıp ekrana el sallar")
def selam(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    fon(a, o=0)
    yer = [(960, 1040, 1.34), (430, 1010, 1.12), (1490, 1010, 1.12)]
    for i, k in sorted(enumerate([a.bas, *a.es][:3]), key=lambda q: yer[q[0]][1]):
        x, y, s = yer[i]
        aktor(a, k, x, y + 700 * (1 - esnek((a.y - i * 0.25) / 0.6)), s, soyle=not i, goz="mutlu" if (int(a.vn) + i) % 2 else "acik",
              kol=[124, 14 + 26 * sn(a.t * 11), 26, 22] if i == 1 else [26, 22, 124, 14 + 26 * sn(a.t * 11 + i)])
    c.restore()


@oyun("zipla", "sözdeki zıplama eylemi: karakter yerinde zıplar, nesneler sabit kalır")
def zipla_eylemi(a):
    """Zıplama sözünü nesneye değil karaktere uygulayan güvenli oyun."""
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    from .cizim import cizilir

    for i, ad in enumerate(a.ns[:2]):
        if cizilir(ad):
            koy(c, ad, 350 + i * 1220, 940, 0.82, a.t, 0, False)
    q = abs(sn(pi * a.vn))
    aktor(a, a.bas, 960, 905, 1.08, zipla=125 * q, yat=0, ezil=0.5 * (1 - q),
          goz="mutlu", kol=[126, 16, 126, 16])
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("otur", "sözdeki oturma eylemi: karakter koltuğa oturur, çevredeki nesneler sabit kalır")
def otur_eylemi(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    from .cizim import cizilir

    # Koltuk hedefi metindeki kanonik nesneyle aynıdır; rastgele sandalye seçilmez.
    kutu(c, 710, 790, 500, 42, 14, dolgu("#b97b52"))
    kutu(c, 735, 825, 34, 180, 10, dolgu("#8b593d"))
    kutu(c, 1150, 825, 34, 180, 10, dolgu("#8b593d"))
    for i, ad in enumerate(a.ns[:2]):
        if ad not in {"cocuk_koltugu", "koltuk"} and cizilir(ad):
            koy(c, ad, 300 + i * 1320, 940, 0.78, a.t, 0, False)
    aktor(a, a.bas, 960, 1000, 1.08, yat=7, zipla=0, ezil=0.25,
          goz="acik", kol=[70, 35, 70, 35])
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("alkis", "sözdeki alkış eylemi: karakter ellerini çırpar, nesneler sabit kalır")
def alkis_eylemi(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    from .cizim import cizilir

    for i, ad in enumerate(a.ns[:2]):
        if cizilir(ad):
            koy(c, ad, 350 + i * 1220, 940, 0.82, a.t, 0, False)
    aktor(a, a.bas, 960, 905, 1.08, goz="mutlu", zipla=0, **ALKIS(a))
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("sevin", "karakter konfetiler içinde sevinçle zıplar; nesne varsa başının üstünde kaldırır", True)
def sevin(a):
    c = a.c
    kamera(a, 960, 520, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    c.save()
    c.translate(960, 560)
    c.rotate(a.t * 20)
    for i in range(12):
        c.rotate(30)
        c.drawPath(cokgen((0, 0), (-60, -1200), (60, -1200)), dolgu("#fff3a8", 70))
    c.restore()
    q = abs(sn(pi * a.vn))
    for i, k in enumerate(a.es[:2]):
        aktor(a, k, (390, 1530)[i], 905, 0.92, soyle=False, zipla=90 * abs(sn(pi * a.vn + 0.8)), goz="mutlu", kol=[124, 14, 124, 14])
    zip_ = (70 if a.n else 130) * q
    if a.n:
        koy(c, a.n, 960 + 1.08 * 212, 905 - 1.08 * (560 + zip_), 1.1, a.t, 10 * sn(a.t * 4))
    aktor(a, a.bas, 960, 905, 1.08, zipla=zip_, yat=0, ezil=0.6 * (1 - 2 * q), goz="mutlu", **(dict(tut=((-205, -400), (212, -480))) if a.n else dict(kol=[126, 16, 126, 16])))
    konfeti(c, a.t)
    c.restore()


def salinim(t, i=0, en=9.0):
    """Nesne/karakter için yumuşak salınım açısı (derece).

    Eski oyunlarda düşen/atılan nesne 200-420 derece dönüyordu; Noel Baba gibi
    tanınır nesneler baş aşağı görünüyordu. Artık yalnızca küçük, yumuşak
    yatay/dikey salınım kullanılır (en fazla ±12 derece).
    """
    return min(12.0, max(0.0, float(en))) * sn(t * 1.6 + i * 0.9)


@oyun("halka", "bütün karakterler el ele tutuşup halka olur, birlikte sallanır")
def halka(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.04)
    a.sh.ciz(c, a.t, a.v)
    hep = [a.bas, *a.es][:5]
    yer = [(sn(2 * pi * i / len(hep) + a.y * 0.95), cs(2 * pi * i / len(hep) + a.y * 0.95), k, i) for i, k in enumerate(hep)]
    oval(c, 960, 880, 560, 84, dolgu("#ffffff", 55))
    sallan = sn(pi * a.vn)                                # el ele halka: yumuşak yatay salınım
    for x, z, k, i in sorted(yer, key=lambda q: q[1]):
        aktor(a, k, 960 + 400 * x + 26 * sallan, 852 + 62 * z, 0.95 + 0.16 * z, soyle=k == a.bas,
              yon=max(-1, min(1, -x * 0.7)), zipla=22 * abs(sn(pi * a.vn + i)),
              yat=5 * sallan, goz="mutlu",
              # iki kol yana uzanır: komşunun elini tutuyormuş gibi bitişik halka
              kol=[104 + 6 * sallan, 2, 104 - 6 * sallan, 2])
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("yakin", "yakın plan: karakterin yüzü, şarkıyı doğrudan izleyiciye söyler; notalar uçar", True)
def yakin(a):
    c = a.c
    kamera(a, 960, 520, 1, 1.05)
    fon(a, o=0)
    q = sn(pi * a.vn)
    for i in range(4):
        b = (a.t * 0.32 + i / 4) % 1
        koy(c, a.n if a.n and i % 2 else "nota", (240, 1680, 420, 1500)[i] + 30 * sn(a.t * 2 + i), 960 - 860 * b, 0.62, a.t, 14 * sn(a.t * 2 + i), False)
    aktor(a, a.bas, 960, 1240, 1.85, False, yat=3 * q, bas=6 * sn(pi * a.vn + 0.6), yon=0.5 * sn(pi * a.vn / 2), goz="mutlu" if int(a.vn) % 4 == 3 else "acik",
          tut=((-185, -300 - 26 * max(0, q)), (185, -300 - 26 * max(0, -q))))
    c.restore()


# ---------------------------------------------------------------- hayvanlar ve trafik
@oyun("besle", "karakter hayvanı besler; ilk nesne hayvan, ikincisi yiyecek (\"besle:tavşan+havuç\")", True)
def besle(a):
    c = a.c
    kamera(a, 960, 560, 1, 1.05)
    a.sh.ciz(c, a.t, a.v)
    hayvan, yem = a.n or "bas_tavsan", a.ns[1] if len(a.ns) > 1 else "elma"
    d = max(0.8, a.sure / 4)
    n, q = min(4, int(a.y / d + 0.55)), (a.y / d) % 1
    uzat = yumusak(a.y / 0.6)
    isir = sn(pi * min(1, max(0, (q - 0.3) / 0.35)))
    zemin_golge(c, 1280, 890, 260)
    c.save()
    c.translate(1280 - 46 * isir, 880)
    c.rotate(-5 * isir + 2 * sn(pi * a.vn))
    c.scale(1 + 0.05 * isir, 1 - 0.05 * isir + 0.02 * sn(a.t * 14))
    koy(c, hayvan, 0, -250, 2.5, a.t, 0, False)
    c.restore()
    x, y, s = 560, 905, 1.1
    ex, ey = x + 150 + 170 * uzat, 640 + 6 * sn(a.t * 4)
    aktor(a, a.bas, x, y, s, yon=0.95, yat=0, goz="mutlu" if isir > 0.4 else "acik", tut=yerel(x, y, s, (ex - 40, ey + 40), (ex + 6, ey + 56)))
    c.save()
    c.translate(ex + 30, ey - 20)
    c.scale(0.95, 0.95)
    _isirik(c, yem, n)
    c.restore()
    yumruk(c, ex, ey + 52, 34, a.bas)
    if n:
        kalpler(c, a.t, 1300, 420, 5)
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("binek", "karakter büyük hayvanın (dinozor, at, fil...) sırtına binip gezer", True)
def binek(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    kayan(a, -300)
    q = sn(2 * pi * a.vn / 2)
    x, y = 960, 560 - 16 * abs(q)
    zemin_golge(c, x, 890, 360)
    for i, k in reversed(list(enumerate([a.bas, *a.es][:2]))):
        aktor(a, k, x + 20 + i * 180, y + 60, 0.72, False, soyle=not i, yon=-0.7, yat=3 * q, goz="mutlu", kol=[22, 18, 122, 14 + 24 * sn(a.t * 10)] if not i else [122, 14 + 20 * sn(a.t * 9), 24, 20])
    koy(c, a.n or "🐴", x, y - 10, 3.5, a.t, 3 * q, False)
    toz(c, x + 250, 895, a.t, 1)
    c.restore()


@oyun("trafik", "trafik ışığı: kırmızıda beklerler, araba geçer; yeşilde yaya geçidinden geçerler. Nesne renk_kirmizi, renk_sari ya da renk_yesil olabilir", True)
def trafik(a):
    c = a.c
    kamera(a, 960, 540, 1, 1.05)
    sahne("sehir").ciz(c, a.t, a.v)
    tek_renk = a.n if len([n for n in a.ns if n.startswith("renk_")]) == 1 else None
    renk = {"renk_kirmizi": 0, "renk_sari": 1, "renk_yesil": 2}.get(tek_renk, 0 if a.u < 0.45 else 1 if a.u < 0.58 else 2)
    for i in range(7):
        c.drawPath(cokgen((640 + i * 110, 800), (700 + i * 110, 800), (690 + i * 124, 1080), (610 + i * 124, 1080)), dolgu("#ffffff", 230))
    hep = [a.bas, *a.es][:3]
    if renk == 2:
        y0 = a.y if tek_renk else max(0.0, a.y - 0.58 * a.sure)
        for i, k in reversed(list(enumerate(hep))):
            f = 2 * pi * a.vn - i
            aktor(a, k, 420 - i * 220 + 330 * y0, 930, 0.98 - 0.08 * i, soyle=not i, yon=0.85, ayak=sn(f), zipla=18 * abs(sn(f)), yat=4 * sn(f), goz="mutlu", kol=[24, 20, 124, 14] if not i else [34 + 30 * sn(f), 60, 34 - 30 * sn(f), 60])
    else:
        ax = 1900 - (a.y * 900) % 2700 if renk == 0 else 1500 + 200 * (1 - yumusak(a.y / 0.5))
        c.save()
        c.translate(ax, 890)
        c.scale(-2.1, 2.1)
        nesne(c, "araba", a.t)
        c.restore()
        for i, k in reversed(list(enumerate(hep))):
            aktor(a, k, 420 - i * 220, 930, 0.98 - 0.08 * i, soyle=not i, yon=0.8, bak=(0.6, -0.8), tut=((-90, -170), (150, -330)) if not i else (None, None))
    lx, ly = 1740, 330           # sahnedeki küçük ışığın önünde durur
    c.drawLine(lx, ly + 250, lx, 900, cizgi("#4a4f66", 34))
    kutu(c, lx - 122, ly - 292, 244, 560, 70, dolgu("#2f3348"))
    kutu(c, lx - 108, ly - 278, 216, 532, 60, dolgu("#454b66"))
    for i, (yan, son) in enumerate((("#ff4d57", "#6b3340"), ("#ffd22e", "#6b5c33"), ("#3ee07a", "#2f5c42"))):
        yy = ly - 182 + i * 170
        if i == renk:
            oval(c, lx, yy, 150, 150, isik(yan, yan, lx, yy, 150, 190, 0))
        oval(c, lx, yy, 72, 72, dolgu(yan if i == renk else son))
        if i == renk:                                       # ışıkların yüzü var
            for d in (-1, 1):
                oval(c, lx + d * 24, yy - 8, 9, 12, dolgu("#2b2140"))
            c.drawArc(skia.Rect.MakeLTRB(lx - 20, yy - 2, lx + 20, yy + 30), 20, 140, False, cizgi("#2b2140", 6))
    c.restore()


@oyun("susle", "yılbaşı ağacı birlikte süslenir; nesne adım olur: top (renkli toplar tek tek asılır), yildiz (tepeye yıldız konur), hediye (altına hediyeler dizilir)")
def susle(a):
    """Yılbaşı ağacını süsleme: adıma göre toplar asılır, yıldız konur, hediyeler dizilir."""
    c = a.c
    kamera(a, 960, 560, 1, 1.04)
    a.sh.ciz(c, a.t, a.v)
    adim = a.n if a.n in ("top", "yildiz", "hediye") else ("top", "yildiz", "hediye")[a.tek % 3]
    u = a.u
    tx, ty = 960, 906
    kutu(c, tx - 24, ty - 74, 48, 76, 12, dolgu("#8a5a34"))
    for y, w, h in ((ty - 50, 252, 212), (ty - 254, 198, 192), (ty - 436, 140, 170)):
        c.drawPath(cokgen((tx - w, y), (tx, y - h), (tx + w, y)), yuvarlat("#2f8f5b", 26))
    susler = ((tx - 128, ty - 128, "#ff5d6c"), (tx + 142, ty - 170, "#ffd84a"),
              (tx - 78, ty - 320, "#7fc8ff"), (tx + 88, ty - 356, "#b99bff"),
              (tx - 34, ty - 486, "#ff9ec4"), (tx + 52, ty - 500, "#7ee0a6"))
    for i, (x, y, k) in enumerate(susler):
        q = 1.0 if adim != "top" else esnek(min(1.0, max(0.0, u * 1.6 - i * 0.12)))
        if q <= 0:
            continue
        oval(c, x, y, 21 * q, 21 * q, dolgu(k))
        oval(c, x - 7 * q, y - 8 * q, 7 * q, 5 * q, dolgu("#ffffff", 205))
        oval(c, x, y, 34 * q, 34 * q, isik("#ffffff", "#ffffff", x, y, 34 * q, int(90 * q), 0))
    qy = 1.0 if adim != "yildiz" else esnek(min(1.0, u * 1.3))
    yy = ty - 640 - 210 * (1 - qy)
    if qy > 0:
        oval(c, tx, yy, 120 * qy, 120 * qy, isik("#fff6c4", "#fff6c4", tx, yy, 140 * qy, 170, 0))
        c.save()
        c.translate(tx, yy)
        c.scale(qy, qy)
        c.drawPath(yildiz_yolu(52), dolgu("#ffd84a"))
        c.drawPath(yildiz_yolu(52), cizgi("#ffb52e", 7))
        c.restore()
    hediye_yerleri = ((tx - 268, 0.52), (tx + 262, 0.46), (tx - 140, 0.34))
    if adim == "hediye":
        for i, (hx, hs) in enumerate(hediye_yerleri):
            q = esnek(min(1.0, max(0.0, u * 1.7 - i * 0.16)))
            if q > 0.02:
                koy(c, "hediye", hx, ty + 10, hs * q, a.t, 0, False)
    else:
        for hx, hs in ((tx - 268, 0.52), (tx + 262, 0.46)):
            koy(c, "hediye", hx, ty + 10, hs, a.t, 0, False)
    if adim == "top":
        aktor(a, a.bas, 640, 1016, 1.12, yon=1.0, goz="mutlu",
              tut=yerel(640, 1016, 1.12, (tx - 150, ty - 150), (tx - 96, ty - 240)))
        aktor(a, a.dost(), 1320, 1016, 1.0, soyle=False, yon=-1.0, goz="mutlu", kol=[120, 18, 120, 18])
    elif adim == "yildiz":
        aktor(a, a.bas, 760, 1016, 1.12, yon=0.9, goz="mutlu",
              tut=yerel(760, 1016, 1.12, (tx - 120, yy + 60), (tx - 40, ty - 470)))
        aktor(a, a.dost(), 1200, 1016, 1.0, soyle=False, yon=-0.9, goz="saskin", zipla=18 * abs(sn(pi * a.vn)))
    else:
        aktor(a, a.bas, 620, 1016, 1.12, yon=1.0, goz="mutlu",
              tut=yerel(620, 1016, 1.12, (tx - 330, ty + 40), (tx - 250, ty - 60)))
        aktor(a, a.dost(), 1330, 1016, 1.0, soyle=False, yon=-1.0, goz="mutlu",
              tut=yerel(1330, 1016, 1.0, (tx + 200, ty + 40), (tx + 250, ty - 70)))
    konfeti(c, a.t, 22, 9)
    c.restore()
