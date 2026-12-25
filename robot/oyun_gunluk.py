"""Günlük hayat oyunları: yeme, bulma, taşıma, yolculuk, doğa, ev, duygular."""
import math
import random

import skia

from .canlandir import (aktor, buyutec, cs, dusunce, el_rengi, esnek, fon, isiltilar, kalpler, kamera, kayan, konfeti, kosan, koy, oyun, pati, pi, poz,
                        sn, toz, yerel, yumruk, yumusak, zemin_golge)
from .cizim import (_bulut, acik, cizgi, cokgen, dolgu, gecis, isik, karakter_ciz, karistir, kollari_ciz, koyu, kutu, nesne, oval, yazi, yildiz_yolu, yumru)
from .oyun_temizlik import mikrop_koy
from .sahneler import G, PX, Y, sahne

ALKIS = lambda a: dict(kol=[22, -58 - 46 * max(0, cs(2 * pi * a.vn))] * 2)
HAVA = ("ucak", "🚀", "🚁", "🎈", "🛸")
DENIZ = ("gemi", "⛵", "🚢", "🛶", "🚤")
SAPKA = ("🎩", "👒", "🧢", "⛑", "👑", "🎓")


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
    kamera(a, 960, 520, 1.0, 1.12)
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
    kamera(a, 960, 520, 1.0, 1.10)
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
    kamera(a, 1040, 560, 1.0, 1.14)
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
    kamera(a, 960, 540, 1.0, 1.06)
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
    kamera(a, 960, 520, 1.0, 1.10)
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
    kamera(a, 960, 520, 1.0, 1.08)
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
    kamera(a, 1000, 560, 1.0, 1.08)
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
    kamera(a, 960, 560, 1.0, 1.04)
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
            koy(c, n, yer[j], -100 + 690 * d * d, 0.95, a.t, 200 * d, False)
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
    kamera(a, 960, 560, 1.02, 1.14)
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
    kamera(a, 960, 480, 1.0, 1.10)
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
    kamera(a, 960, 540, 1.0, 1.05)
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
    koy(c, a.n or "top", *top, 0.95, a.t, 420 * a.y if a.n in (None, "top") else 14 * sn(a.t * 3), False)
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("yap", "karakterler blokları üst üste dizip kule yapar, tepeye nesneyi koyar", True)
def yap(a):
    c = a.c
    kamera(a, 960, 540, 1.0, 1.08)
    a.sh.ciz(c, a.t, a.v)
    renk = ["#ff5d6c", "#ffb52e", "#3ecf8e", "#4aa8ff", "#a97bff"]
    d = max(0.35, a.sure * 0.14)
    zemin_golge(c, 960, 900, 190)
    for i in range(5):
        q = min(1, max(0, (a.y - i * d) / d))
        if q:
            by = 790 - i * 104 - 460 * (1 - yumusak(q))
            aci = (12 * (1 - q)) + 1.2 * sn(a.t * 3 + i) * i / 2
            c.save()
            c.translate(960 + (i % 2) * 10, by + 52)
            c.rotate(aci)
            g = 230 - i * 22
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
    kamera(a, 960, 560, 1.0, 1.07)
    fon(a, "oda", o=115)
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


@oyun("cal", "karakterler çalgı çalar: davul, gitar, zil; notalar uçuşur")
def cal(a):
    c = a.c
    kamera(a, 960, 540, 1.0, 1.06)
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
    kamera(a, 960, 560, 1.0, 1.06)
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
    kamera(a, 960, 560, 1.0, 1.05)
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
    kamera(a, 960, 560, 1.0, 1.06)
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
    kamera(a, 960, 540, 1.0, 1.06)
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
    kamera(a, 960, 560, 1.0, 1.05)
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
    kamera(a, 960, 540, 1.0, 1.07)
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
    kamera(a, 960, 560, 1.0, 1.08)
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
    kamera(a, 960, 540, 1.0, 1.05)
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
    kamera(a, 1000, 640, 1.0, 1.35)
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
    kamera(a, 960, 520, 1.0, 1.08)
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
    kamera(a, 960, 540, 1.0, 1.08)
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
    kamera(a, 960, 540, 1.0, 1.09)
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
    kamera(a, 960, 520, 1.0, 1.10)
    fon(a, "oda", o=10)
    q, n = yumusak((a.u - 0.15) / 0.3), a.n or "yildiz"
    hy = -520 if n in SAPKA else -205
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
    kamera(a, 960, 540, 1.0, 1.08)
    fon(a, "oda", o=20)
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
    kamera(a, 960, 540, 1.0, 1.07)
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
    kamera(a, 960, 540, 1.02, 1.12)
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
    kamera(a, 960, 540, 1.0, 1.10)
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
    kamera(a, 960, 560, 1.02, 1.18)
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
    kamera(a, 960, 540, 1.0, 1.06)
    fon(a, o=0)
    yer = [(960, 1040, 1.34), (430, 1010, 1.12), (1490, 1010, 1.12)]
    for i, k in sorted(enumerate([a.bas, *a.es][:3]), key=lambda q: yer[q[0]][1]):
        x, y, s = yer[i]
        aktor(a, k, x, y + 700 * (1 - esnek((a.y - i * 0.25) / 0.6)), s, soyle=not i, goz="mutlu" if (int(a.vn) + i) % 2 else "acik",
              kol=[124, 14 + 26 * sn(a.t * 11), 26, 22] if i == 1 else [26, 22, 124, 14 + 26 * sn(a.t * 11 + i)])
    c.restore()


@oyun("sevin", "karakter konfetiler içinde sevinçle zıplar; nesne varsa başının üstünde kaldırır", True)
def sevin(a):
    c = a.c
    kamera(a, 960, 520, 1.0, 1.06)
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


@oyun("halka", "bütün karakterler halka olup dönerek dans eder")
def halka(a):
    c = a.c
    kamera(a, 960, 560, 1.0, 1.04)
    a.sh.ciz(c, a.t, a.v)
    hep = [a.bas, *a.es][:5]
    yer = [(sn(2 * pi * i / len(hep) + a.y * 0.95), cs(2 * pi * i / len(hep) + a.y * 0.95), k, i) for i, k in enumerate(hep)]
    oval(c, 960, 880, 640, 100, dolgu("#ffffff", 60))
    for x, z, k, i in sorted(yer, key=lambda q: q[1]):
        aktor(a, k, 960 + 540 * x, 850 + 66 * z, 0.88 + 0.16 * z, soyle=k == a.bas, yon=max(-1, min(1, -x * 0.7)), zipla=44 * abs(sn(pi * a.vn + i)), yat=7 * sn(pi * a.vn), goz="mutlu",
              kol=[98 + 14 * sn(pi * a.vn), 8, 98 - 14 * sn(pi * a.vn), 8])
    a.sh.on(c, a.t, a.v)
    c.restore()


@oyun("yakin", "yakın plan: karakterin yüzü, şarkıyı doğrudan izleyiciye söyler; notalar uçar", True)
def yakin(a):
    c = a.c
    kamera(a, 960, 520, 1.0, 1.08)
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
    kamera(a, 960, 560, 1.0, 1.10)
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
    kamera(a, 960, 540, 1.0, 1.06)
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
    kamera(a, 960, 540, 1.0, 1.05)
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
