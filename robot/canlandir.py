"""Canlandırma temeli: oyun kaydı, oyuncu, kamera ve sahnelerin ortak parçaları (su, köpük, el, büyüteç...).

Oyun: bir söz satırında anlatılan işi gerçekten yapan kısa sahne. Oyunlar oyun_temizlik.py ve oyun_gunluk.py içindedir.
"""
import math
import random

import skia

from .cizim import (KARAKTERLER, Poz, cizgi, dolgu, gecis, isik, kalp_yolu, karakter_ciz, koyu, kutu, nesne, oval, yazi, yazi_gen, yildiz_yolu, yumru)
from .sahneler import G, PX, PY, Y, bulanik, sahne
from .kalite_kurallari import MAX_ZOOM, MIN_ZOOM, kamera_merkezi_kilitle

sn, cs, pi = math.sin, math.cos, math.pi
OYUNLAR = {}                    # ad -> (çizen işlev, yazar için açıklama, nesne alır mı)
DUZ = skia.SamplingOptions(skia.FilterMode.kLinear)


def oyun(ad, aciklama, nesneli=False):
    def kaydet(f):
        OYUNLAR[ad] = (f, aciklama, nesneli)
        return f
    return kaydet


def yumusak(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def esnek(x):
    return 0.0 if x <= 0 else 1.0 if x >= 1 else 1 - math.exp(-6 * x) * cs(11 * x)


class An:
    """Oyunun o anki bilgileri. t: şarkı saati, y: oyun başlayalı geçen saniye, u: 0-1 ilerleme, vn: vuruş sayısı,
    v: vuruş şiddeti, bas: oynayan, es: arkadaşlar, n/ns: anlatılan nesneler, tek: bu oyun şarkıda kaçıncı kez geliyor."""

    def __init__(self, c, t, y, sure, vn, v, agiz, acik, bas, es, sahne_adi, nesneler, tek, renk="", varyant=0):
        self.c, self.t, self.y, self.sure, self.vn, self.v = c, t, y, sure, vn, v
        self.u = min(1.0, y / max(0.1, sure))
        self.agiz, self.acik, self.bas, self.es, self.sn = agiz, acik, bas, es, sahne_adi
        self.sh, self.ns, self.n, self.tek = sahne(sahne_adi), nesneler, nesneler[0] if nesneler else None, tek
        self.renk = renk            # sözdeki renk (örn. "pembe fırça" -> #ff6fa5); fırça/havlu/macun ona göre çizilir
        self.varyant = varyant      # bölümden gelen tohum: aynı oyun başka videoda başka türlü çizilir (ayna yön, renk, yer)

    def dost(self, i=0):
        return self.es[i % len(self.es)] if self.es else ("boncuk" if self.bas != "boncuk" else "tonton")


# ---------------------------------------------------------------- oyuncu ve kamera
def poz(a, ad, soyle=True, **k):
    """Hafifçe salınan, göz kırpan duruş; k ile istenen yerleri değişir."""
    i = list(KARAKTERLER).index(ad)
    dp = pi * a.vn
    kirp = (a.t + i * 1.37) % 3.3
    p = Poz(yat=1.8 * sn(dp + i), bas=3.4 * sn(dp + 0.5 + i), ezil=0.22 * cs(2 * dp), kulak=6 * sn(dp + i),
            kirp=max(0.0, 1 - abs(kirp - 0.08) / 0.08) if kirp < 0.16 else 0.0)
    if soyle:
        p.agiz, p.acik = a.agiz, a.acik
    for alan, deger in k.items():
        setattr(p, alan, deger)
    return p


def aktor(a, ad, x, y, s, golge=True, **k):
    p = poz(a, ad, **k)
    karakter_ciz(a.c, ad, x, y, s, p, golge)
    return p


def kosan(a, ad, x, y, s, hiz=2, **k):
    q = hiz * pi * a.vn
    ek = dict(ayak=sn(q), zipla=20 * abs(sn(q)), yat=7 + 2 * sn(q), bas=-3, yon=0.8, ezil=0, kol=[34 + 40 * sn(q), 62, 34 - 40 * sn(q), 62])
    ek.update({alan: deger for alan, deger in k.items() if deger is not None})
    return aktor(a, ad, x, y, s, **ek)


def yerel(x, y, s, *n):
    """Ekrandaki noktalar -> karakterin kendi ölçüsü."""
    return tuple(((wx - x) / s, (wy - y) / s) for wx, wy in n)


def el_rengi(ad):
    k = KARAKTERLER[ad]
    return k["ana"] if k["tur"] not in ("koyun", "inek") else "#f6f4fb"


def yumruk(c, x, y, r, ad):
    """Öndeki eşyanın üstünden görünen el."""
    oval(c, x, y, r + 4, r + 3, dolgu(koyu(el_rengi(ad), 0.26)))
    oval(c, x, y, r, r - 1, dolgu(el_rengi(ad)))


def kamera(a, x=960, y=540, z0=1.0, z1=MAX_ZOOM):
    """Q1: bütün oyun kameraları ortak 1.00–1.05 safe-zone bandına kilitlidir.

    Eski oyun çağrılarında 1.06/1.07/1.12 yazsa bile render sırasında daha
    yüksek ölçek uygulanmaz; sabit crop da yapılmaz.
    """
    z0 = min(MAX_ZOOM, max(MIN_ZOOM, float(z0)))
    z1 = min(MAX_ZOOM, max(MIN_ZOOM, float(z1)))
    z = min(MAX_ZOOM, max(MIN_ZOOM, z0 + (z1 - z0) * a.u))
    x, y, z = kamera_merkezi_kilitle(x, y, z)
    a.c.save()
    a.c.translate(G / 2, Y / 2)
    a.c.scale(z, z)
    a.c.translate(-x, -y)


def vsec(a, secenekler):
    """Bölümün varyant tohumuna göre seçenek: aynı oyun her videoda aynen çizilmez, çekim/renk/yer değişir."""
    return secenekler[a.varyant % len(secenekler)]


def fon(a, ad=None, ton="#ffffff", o=60):
    """Yakın planların arkası: sahnenin bulanık hâli."""
    a.c.drawImageRect(bulanik(ad or a.sn), skia.Rect.MakeXYWH(-PX, -PY, G + 2 * PX, Y + 2 * PY), DUZ)
    if o:
        a.c.drawPaint(dolgu(ton, o))


def kayan(a, hiz):
    """Koşarken arkadan akan sahne; resim bir düz, bir aynalı yan yana konduğu için ek yeri görünmez."""
    r = sahne("cayir" if a.sn == "disko" else a.sn).resim          # diskonun zemini canlı çizilir, resmi boştur
    g, x = r.width(), -PX - a.y * hiz
    for i in range(math.floor((-PX - x) / g), math.floor((G + PX - x) / g) + 1):
        a.c.save()
        a.c.translate(round(x + i * g) + (g if i % 2 else 0), -PY)
        a.c.scale(-1 if i % 2 else 1, 1)
        a.c.drawImage(r, 0, 0, DUZ)
        a.c.restore()


# ---------------------------------------------------------------- nesne, parıltı, konfeti
def koy(c, ad, x, y, s, t, aci=0.0, hale=True):
    if s <= 0.01 or not ad:
        return
    c.save()
    c.translate(x, y)
    c.rotate(aci)
    c.scale(s, s)
    if hale:
        oval(c, 0, 0, 175, 175, isik("#ffffff", "#ffffff", 0, 0, 175, 200, 0))
    nesne(c, ad, t)
    c.restore()


def isilti(c, x, y, r, t, renk="#fff3a8"):
    q = r * (0.55 + 0.45 * abs(sn(t * 3.2 + x)))
    c.save()
    c.translate(x, y)
    c.rotate(12 * sn(t + y))
    c.drawPath(yildiz_yolu(q, 0.26, 4), dolgu("#ffffff"))
    c.drawPath(yildiz_yolu(q * 0.62, 0.3, 4), dolgu(renk))
    c.restore()


def isiltilar(c, t, x, y, gen, yuk, n=7, tohum=3, r=44):
    z = random.Random(tohum)
    for i in range(n):
        isilti(c, x + z.uniform(-gen, gen), y + z.uniform(-yuk, yuk), r * z.uniform(0.6, 1.2), t + i * 0.7)


def kalpler(c, t, x, y, n=5, tohum=4, gen=190, bos=0):
    """bos: ortada, yüzün önünde boş bırakılacak yarım genişlik."""
    z = random.Random(tohum)
    for i in range(n):
        q = (t * 0.55 + z.random()) % 1
        c.save()
        dx = z.uniform(bos, gen) * (-1) ** i if bos else z.uniform(-gen, gen)
        c.translate(x + dx + 22 * sn(t * 3 + i), y - 260 * q)
        c.scale(*[0.5 + 0.5 * sn(pi * q)] * 2)
        c.drawPath(kalp_yolu(34), dolgu(["#ff5d8f", "#ff9ec4", "#ff7a5a"][i % 3], int(255 * min(1, 2 * (1 - q)))))
        c.restore()


def konfeti(c, t, n=46, tohum=5):
    z = random.Random(tohum)
    for i in range(n):
        x, h, r = z.uniform(0, G), z.uniform(150, 330), z.choice(["#ff5d8f", "#ffd84a", "#7df0c8", "#8fdcff", "#c9a7ff"])
        y = (z.uniform(0, Y) + t * h) % (Y + 60) - 30
        c.save()
        c.translate(x + 30 * sn(t * 2 + i), y)
        c.rotate(t * 160 + i * 40)
        kutu(c, -11, -7, 22, 14, 4, dolgu(r))
        c.restore()


def toz(c, x, y, t, yon=-1):
    for i in range(5):
        q = (t * 2.6 + i / 5) % 1
        oval(c, x + yon * 190 * q, y - 34 * q - (i % 2) * 12, 17 + 26 * q, 14 + 20 * q, dolgu("#ffffff", int(170 * (1 - q))))


def zemin_golge(c, x, y, g):
    if g > 0:
        oval(c, x, y, g, g * 0.16, dolgu("#1d1838", 55))


def dusunce(c, x, y, r, kx, ky, o):
    """Düşünce balonu; küçük baloncuklar (kx,ky) yönünden gelir. Balonun büyüklüğünü döndürür."""
    for i, q in enumerate((0.16, 0.34, 0.52)):
        if o > i * 0.15:
            oval(c, kx + (x - kx) * q, ky + (y + r * 0.6 - ky) * q, 15 + 9 * i, 13 + 8 * i, dolgu("#ffffff"))
    s = esnek((o - 0.25) / 0.6)
    if s > 0.02:
        for b in range(0, 360, 40):
            q = math.radians(b)
            oval(c, x + r * 1.02 * s * cs(q), y + r * 0.7 * s * sn(q), r * 0.42 * s, r * 0.40 * s, dolgu("#ffffff"))
        oval(c, x, y, r * 1.1 * s, r * 0.85 * s, dolgu("#ffffff"))
    return s


def buyutec(c, x, y, r, icini_ciz, aci=40):
    """Büyüteç; merceğin içini icini_ciz çizer."""
    c.save()
    c.translate(x, y)
    c.rotate(-aci)
    kutu(c, -26, r, 52, r * 1.15, 24, gecis("#ff9f5a", "#e0701c", r, r * 2.1))
    c.restore()
    p = skia.Path()
    p.addCircle(x, y, r)
    c.save()
    c.clipPath(p, True)
    c.drawPaint(dolgu("#eaf8ff"))
    icini_ciz()
    c.restore()
    oval(c, x, y, r, r, cizgi("#8a5a2a", 34))
    oval(c, x, y, r, r, cizgi("#ffcf7a", 22))
    c.drawArc(skia.Rect.MakeLTRB(x - r * 0.78, y - r * 0.78, x + r * 0.78, y + r * 0.78), 200, 50, False, cizgi("#ffffff", 16, 190))


def etiket(c, metin, no=None, renk="#ff5d8f", x=960, y=72):
    """Adım etiketi: ekranın üstünde numaralı hap; çocuk sesi kapatsa bile hangi adımda olduğunu görür."""
    boy = 42
    gen = yazi_gen(metin, boy) + (98 if no is not None else 52)
    # Uzun adım etiketleri üst köşelerdeki popup'larla çakışmasın;
    # metin küçülür, kutu merkezde en fazla 900 px kalır.
    if gen > 900:
        boy = max(20, boy * 900 / gen)
        gen = yazi_gen(metin, boy) + (98 if no is not None else 52)
    yuk = 76
    x0, y0 = x - gen / 2, y - yuk / 2
    kutu(c, x0 + 4, y0 + 8, gen, yuk, 38, dolgu("#2b2140", 65))
    kutu(c, x0, y0, gen, yuk, 38, dolgu("#ffffff", 244))
    kutu(c, x0, y0, gen, yuk, 38, cizgi(renk, 6))
    if no is not None:
        oval(c, x0 + 46, y, 31, 31, dolgu(renk))
        yazi(c, str(no), x0 + 46, y + 14, 40, "#ffffff", golge=False)
        yazi(c, metin, x0 + 94, y + 15, boy, "#2b2140", orta=False, golge=False)
    else:
        yazi(c, metin, x, y + 15, boy, "#2b2140", golge=False)


# ---------------------------------------------------------------- su, köpük, el
def kabarcik(c, x, y, r, o=230):
    oval(c, x, y, r, r, isik("#ffffff", "#a9e4ff", x - r * 0.3, y - r * 0.3, r * 1.2, int(o * 0.4), int(o * 0.75)))
    oval(c, x, y, r, r, cizgi("#ffffff", max(2.0, r * 0.09), o))
    oval(c, x - r * 0.35, y - r * 0.4, r * 0.2, r * 0.14, dolgu("#ffffff", o))


def ucusan(c, t, x, y, gen, yuk, n, tohum=1, r0=10, r1=34):
    """Yükselen kabarcıklar."""
    z = random.Random(tohum)
    for i in range(n):
        h, r, dx = z.uniform(70, 170), z.uniform(r0, r1), z.uniform(-gen, gen)
        q = (z.random() * yuk + t * h) % yuk
        kabarcik(c, x + dx + 18 * sn(t * 1.7 + i), y - q, r * min(1, q / 60), int(230 * min(1, (yuk - q) / 120)))


def kopuk(c, x, y, r, t, miktar=1.0, tohum=2, n=16):
    """Beyaz köpük kümesi."""
    z = random.Random(tohum)
    for i in range(int(n * miktar)):
        b, d, q = z.uniform(0, 2 * pi), r * math.sqrt(z.random()), z.uniform(0.2, 0.42) * r
        q *= 1 + 0.08 * sn(t * 4 + i)
        xx, yy = x + d * cs(b), y + d * 0.72 * sn(b)
        oval(c, xx, yy, q, q, isik("#ffffff", "#dceffd", xx - q * 0.3, yy - q * 0.35, q * 1.35))
        oval(c, xx, yy, q, q, cizgi("#b9dcf5", 2.5, 170))


def su(c, x, y0, y1, g, t):
    """Musluktan akan su ve sıçrayan damlalar."""
    if y1 - y0 < 8:
        return
    p, n = skia.Path(), 14
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        (p.lineTo if i else p.moveTo)(x - g * (0.5 + 0.10 * sn(i * 1.1 - t * 22)), y)
    for i in range(n, -1, -1):
        y = y0 + (y1 - y0) * i / n
        p.lineTo(x + g * (0.5 + 0.10 * sn(i * 1.3 - t * 24 + 1)), y)
    p.close()
    c.drawPath(p, gecis("#c9eeff", "#6cc6f7", y0, y1, 235))
    for k, w in ((-0.22, 0.13), (0.17, 0.08)):
        for i in range(5):
            y = y0 + ((i / 5 + t * 1.9) % 1) * max(1, y1 - y0 - 40)
            c.drawLine(x + k * g, y, x + k * g, min(y1, y + 34), cizgi("#ffffff", w * g, 210))
    for i in range(12):
        q = (t * 2.3 + i / 12) % 1
        yon = (-1) ** i * (0.5 + (i * 7 % 5) / 5)
        oval(c, x + yon * 150 * q, y1 - 120 * sn(pi * q) * (0.6 + (i % 3) * 0.3), 10 - 5 * q, 12 - 6 * q, dolgu("#8fd6fb", 230))


def pati(c, x, y, aci, ad, s=1.0, arka=False, ara=1.0, kol=1100):
    """Yakın plan el: avuç (0,0), parmaklar yukarı, kol aşağı. arka: elin üstü ve tırnaklar görünür. ara: parmak açıklığı."""
    renk, ic = el_rengi(ad), KARAKTERLER[ad]["ic"]
    kon = koyu(renk, 0.26)
    c.save()
    c.translate(x, y)
    c.rotate(aci)
    c.scale(s, s)
    parmak = [(-81, -40, -21 * ara, 118), (-28, -66, -7 * ara, 146), (28, -66, 7 * ara, 146), (81, -40, 21 * ara, 118)]
    uc = [(px + u * sn(math.radians(b)), py - u * cs(math.radians(b)) * 0.86) for px, py, b, u in parmak]
    yan = -1 if arka else 1
    for en, r in ((14, kon), (0, renk)):
        if kol:
            c.drawLine(0, 90, 0, kol, cizgi(r, 168 + en))
        for (px, py, _, _), (ux, uy) in zip(parmak, uc):
            c.drawLine(px * 0.8, py * 0.5, ux, uy, cizgi(r, 60 + en))
        c.drawLine(yan * 70, 50, yan * 172, -28, cizgi(r, 62 + en))
        c.drawPath(yumru(0, 24, 122 + en / 2, 118 + en / 2, 0.72), dolgu(r))
    for (px, py, _, _), (ux, uy) in zip(parmak[:-1], uc):  # parmak araları
        c.drawLine(px + 27, py - 26, px + 27, py + 8, cizgi(kon, 5, 150))
    c.drawPath(yumru(-10, 6, 92, 84), dolgu("#ffffff", 46))
    for ux, uy in uc:
        if arka:
            oval(c, ux, uy - 8, 18, 21, dolgu("#ffd9e4"))
            oval(c, ux, uy - 8, 18, 21, cizgi(kon, 4))
        else:
            oval(c, ux, uy, 20, 24, dolgu(ic, 235))
    if not arka:
        c.drawPath(yumru(0, 40, 62, 50), dolgu(ic, 235))
        c.drawPath(yumru(-14, 26, 26, 14), dolgu("#ffffff", 90))
    c.restore()


def lekeler(c, x, y, r, o, tohum, renk="#8a5a36"):
    z = random.Random(tohum)
    for _ in range(6):
        q = r * z.uniform(0.16, 0.34)
        xx, yy = x + z.uniform(-r, r) * 0.7, y + z.uniform(-r, r) * 0.7
        c.drawPath(yumru(xx, yy, q * 1.25, q, 0.5), dolgu(renk, int(235 * o)))
