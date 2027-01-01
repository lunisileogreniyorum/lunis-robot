"""Sahneler. Her sahnenin sabit bir arka planı (bir kez çizilir) ve hareketli katmanı vardır."""
import math
import random

import skia

from .cizim import (acik, cizgi, cokgen, dolgu, gecis, isik, koyu, kutu, nesne, oval, yazi, yildiz_yolu, yumru,
                    yuvarlat, _ay, _bulut, _gunes)

G, Y = 1920, 1080
PX, PY = 220, 130          # kamera hareketi için kenar payı
ZEMIN = 880                # karakterlerin bastığı çizgi


def tepe(noktalar):
    """Yumuşak tepe silueti."""
    p = skia.Path()
    p.moveTo(-PX, Y + PY)
    p.lineTo(-PX, noktalar[0][1])
    x0, y0 = -PX, noktalar[0][1]
    for x, y in noktalar:
        o = (x0 + x) / 2
        p.cubicTo(o, y0, o, y, x, y)
        x0, y0 = x, y
    p.lineTo(G + PX, y0)
    p.lineTo(G + PX, Y + PY)
    p.close()
    return p


def boyali(c, renk1, renk2):
    c.drawPaint(gecis(renk1, renk2, 0, 760))


def cim(c, r, tohum, y0=800, y1=1080, n=70, cicek=True):
    z = random.Random(tohum)
    for _ in range(n):
        x, y = z.uniform(-PX, G + PX), z.uniform(y0, y1)
        for d in (-9, 0, 9):
            c.drawLine(x + d * 0.5, y, x + d, y - z.uniform(13, 22), cizgi(r, 5))
    if cicek:
        for _ in range(26):
            x, y = z.uniform(-PX, G + PX), z.uniform(y0 + 10, y1)
            k = z.choice(["#ffffff", "#ffd84a", "#ff9ec4", "#c9a7ff"])
            for a in range(5):
                q = math.radians(a * 72)
                oval(c, x + 8 * math.cos(q), y + 8 * math.sin(q), 6.5, 6.5, dolgu(k))
            oval(c, x, y, 5, 5, dolgu("#ffb52e"))


def agac(c, x, y, s=1.0, renk="#4fbf62", elma=False):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    oval(c, 0, 0, 120, 18, dolgu("#1d1838", 34))
    c.drawPath(cokgen((-30, 0), (-20, -190), (20, -190), (32, 0)), yuvarlat("#a5703f", 14))
    c.drawLine(8, -150, 60, -215, cizgi("#a5703f", 20))
    for dx, dy, r in ((-98, -238, 88), (96, -244, 92), (0, -330, 122), (-46, -262, 96), (52, -270, 98)):
        oval(c, dx, dy, r, r * 0.94, dolgu(renk))
    for dx, dy, r in ((-60, -330, 52), (40, -370, 58), (92, -278, 40), (-108, -262, 38)):
        oval(c, dx, dy, r, r * 0.86, dolgu(acik(renk, 0.22), 170))
    if elma:
        for dx, dy in ((-120, -224), (-66, -300), (-8, -240), (30, -330), (108, -222), (76, -300), (-20, -390), (-52, -208)):
            oval(c, dx, dy, 19, 19, isik("#ff8a86", "#ef3b4a", dx - 6, dy - 7, 26))
            c.drawLine(dx, dy - 16, dx + 4, dy - 27, cizgi("#7a4a2a", 5))
    c.restore()


def cit(c, y, renk="#fff6e6"):
    for dy in (-74, -34):
        kutu(c, -PX, y + dy, G + 2 * PX, 17, 6, dolgu(koyu(renk, 0.10)))
    for x in range(-PX, G + PX, 76):
        c.drawPath(cokgen((x, y), (x, y - 104), (x + 21, y - 130), (x + 42, y - 104), (x + 42, y)), yuvarlat(renk, 9))


def bulutlar(c, t, tohum=1, n=5, y0=70, y1=300, renk="#ffffff"):
    z = random.Random(tohum)
    for i in range(n):
        s, y, h = z.uniform(0.9, 1.7), z.uniform(y0, y1), z.uniform(9, 20)
        x = (z.uniform(0, G + 600) + t * h) % (G + 700) - 350
        c.save()
        c.translate(x, y)
        c.scale(s, s)
        _bulut(c, t, renk)
        c.restore()


class Sahne:
    def __init__(self):
        s = skia.Surface(G + 2 * PX, Y + 2 * PY)
        c = s.getCanvas()
        c.translate(PX, PY)
        self.arka(c)
        self.resim = s.makeImageSnapshot()

    def ciz(self, c, t, v):
        c.drawImage(self.resim, -PX, -PY, skia.SamplingOptions(skia.FilterMode.kLinear))
        self.canli(c, t, v)

    def arka(self, c):
        pass

    def canli(self, c, t, v):
        pass

    def on(self, c, t, v):
        """Karakterlerin önünde kalan katman."""


class Cayir(Sahne):
    def arka(self, c):
        boyali(c, "#6ccbff", "#e2f7ff")
        c.drawPath(tepe([(0, 600), (380, 520), (820, 610), (1300, 500), (1920, 590)]), gecis("#b5ecb0", "#9ce09b", 500, 760))
        c.drawPath(tepe([(0, 700), (460, 640), (1000, 700), (1560, 620), (1920, 680)]), gecis("#8edb84", "#76cd73", 620, 860))
        for x, y, s in ((90, 716, 0.62), (330, 690, 0.46), (1640, 690, 0.56), (1850, 712, 0.72)):
            agac(c, x, y, s, "#58c468")
        c.drawPath(tepe([(0, 790), (600, 750), (1240, 795), (1920, 755)]), gecis("#72d070", "#4fb75c", 750, 1080))
        cim(c, "#43a552", 3)

    def canli(self, c, t, v):
        c.save()
        c.translate(1640, 190)
        c.scale(1.35 + 0.04 * v, 1.35 + 0.04 * v)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 2)
        kuslar(c, t)
        for i, r in enumerate(("#c77dff", "#ff9f1c")):
            c.save()
            c.translate(420 + i * 980 + 150 * math.sin(t * 0.5 + i * 2), 470 + 60 * math.sin(t * 1.3 + i))
            c.scale(0.34, 0.34)
            nesne(c, "kelebek", t + i)
            c.restore()


class Oda(Sahne):
    def arka(self, c):
        c.drawPaint(gecis("#ffe9d6", "#ffd9c9", 0, 760))
        for i in range(-3, 28):
            for j in range(9):
                x, y = i * 90 + (45 if j % 2 else 0), 10 + j * 88
                c.save()
                c.translate(x, y)
                c.drawPath(yildiz_yolu(11), dolgu("#ffffff", 120))
                c.restore()
        kutu(c, -PX, 738, G + 2 * PX, 30, 0, dolgu("#fff7ee"))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 766, G + PX, Y + PY), gecis("#e3ad78", "#cf9561", 766, 1100))
        for y in (830, 910, 1010):
            c.drawLine(-PX, y, G + PX, y, cizgi("#bf8450", 4, 140))
        # halı
        oval(c, 960, 935, 760, 118, dolgu("#8fd3ff"))
        oval(c, 960, 935, 660, 96, dolgu("#c4e9ff"))
        oval(c, 960, 935, 560, 76, dolgu("#8fd3ff"))
        # yatak
        kutu(c, -140, 430, 60, 440, 24, dolgu("#a86f43"))
        kutu(c, -100, 640, 520, 170, 34, dolgu("#c98d5a"))
        c.drawPath(yumru(40, 610, 130, 62, 0.8), dolgu("#ffffff"))
        kutu(c, 60, 590, 370, 170, 46, gecis("#7f9bff", "#6a84f0", 590, 760))
        for x, y in ((130, 640), (230, 690), (330, 635), (170, 720), (370, 710)):
            c.save()
            c.translate(x, y)
            c.drawPath(yildiz_yolu(17), dolgu("#ffd84a"))
            c.restore()
        kutu(c, 400, 560, 46, 300, 22, dolgu("#a86f43"))
        # raf
        kutu(c, 1390, 372, 430, 22, 8, dolgu("#b87a4b"))
        x = 1412
        for g, h, r in ((34, 120, "#ff6b7a"), (28, 100, "#ffb52e"), (38, 132, "#4aa8ff"), (26, 108, "#3ecf8e"), (34, 122, "#9b7bff")):
            kutu(c, x, 372 - h, g, h, 6, dolgu(r))
            kutu(c, x, 372 - h + 18, g, 9, 0, dolgu("#ffffff", 150))
            x += g + 5
        c.save()
        c.translate(1712, 318)
        c.scale(0.55, 0.55)
        nesne(c, "bas_ayi", 0)
        c.restore()
        # komodin ve lamba
        kutu(c, 1560, 600, 300, 210, 18, dolgu("#d79c68"))
        for y in (626, 716):
            kutu(c, 1584, y, 252, 74, 12, dolgu("#e6b27f"))
            oval(c, 1710, y + 37, 11, 11, dolgu("#a86f43"))
        kutu(c, 1700, 520, 16, 82, 6, dolgu("#8a5a34"))
        c.drawPath(cokgen((1650, 530), (1766, 530), (1740, 440), (1676, 440)), yuvarlat("#ffd84a", 16))

    def canli(self, c, t, v):
        # pencere
        kutu(c, 700, 90, 520, 430, 34, dolgu("#ffffff"))
        r = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(726, 116, 468, 378), 20, 20)
        c.save()
        c.clipRRect(r, True)
        c.drawRect(skia.Rect.MakeXYWH(700, 90, 520, 430), gecis("#7fd3ff", "#e6f8ff", 110, 500))
        c.save()
        c.translate(1040, 240 + 6 * math.sin(t))
        c.scale(0.95 + 0.04 * v, 0.95 + 0.04 * v)
        _gunes(c, t)
        c.restore()
        c.save()
        c.translate(780 + (t * 10) % 520 - 60, 200)
        _bulut(c, t)
        c.restore()
        c.drawPath(tepe([(700, 440), (900, 400), (1220, 450)]), dolgu("#86d97e"))
        c.restore()
        kutu(c, 952, 110, 15, 390, 0, dolgu("#ffffff"))
        kutu(c, 720, 300, 480, 15, 0, dolgu("#ffffff"))
        kutu(c, 640, 66, 640, 18, 9, dolgu("#b87a4b"))
        for s, x in ((-1, 690), (1, 1230)):
            k = 9 * math.sin(t * 1.2 + s)
            p = skia.Path()
            p.moveTo(x - 62, 74)
            p.lineTo(x + 62, 74)
            p.cubicTo(x + 52, 260, x + 40 + k, 420, x + 58 + k, 560)
            p.lineTo(x - 58 + k, 560)
            p.cubicTo(x - 40 + k, 420, x - 52, 260, x - 62, 74)
            p.close()
            c.drawPath(p, dolgu("#ff9eb5"))
            for d in (-26, 0, 26):
                c.drawLine(x + d, 84, x + d + k * 0.8, 552, cizgi("#f584a0", 6))


class Banyo(Sahne):
    def arka(self, c):
        c.drawPaint(gecis("#c8f3f4", "#a8e6ea", 0, 780))
        for i in range(-2, 19):
            for j in range(-2, 7):
                kutu(c, i * 122 + 5, j * 122 + 5, 112, 112, 13, dolgu("#d9f8f8" if (i + j) % 2 else "#c9f1f3"))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 780, G + PX, Y + PY), gecis("#8fc7e8", "#7ab3d8", 780, 1100))
        for i in range(-3, 30):
            c.drawLine(i * 120 - 200, 780, i * 170 - 660, 1210, cizgi("#a9d8f2", 5, 160))
        for y in (850, 950):
            c.drawLine(-PX, y, G + PX, y, cizgi("#a9d8f2", 5, 160))
        # ayna
        oval(c, 960, 320, 300, 232, dolgu("#ffcf7a"))
        oval(c, 960, 320, 272, 206, gecis("#f4fdff", "#c3e8fb", 110, 520))
        for d, w in ((0, 34), (72, 15)):
            c.drawLine(800 + d, 380, 920 + d, 210, cizgi("#ffffff", w, 190))
        # lavabo
        kutu(c, 1380, 560, 470, 36, 16, dolgu("#ffffff"))
        kutu(c, 1410, 590, 410, 210, 20, dolgu("#ffb3c4"))
        for x in (1436, 1626):
            kutu(c, x, 616, 172, 160, 14, dolgu("#ffc9d6"))
            oval(c, x + (146 if x < 1500 else 26), 696, 10, 10, dolgu("#ffffff"))
        c.drawPath(yumru(1615, 556, 142, 34), dolgu("#eef8ff"))
        p = skia.Path()
        p.moveTo(1700, 540)
        p.cubicTo(1700, 452, 1622, 448, 1622, 500)
        c.drawPath(p, cizgi("#9fb4cc", 21))
        # bardak ve macun
        kutu(c, 1440, 484, 62, 76, 12, dolgu("#ffd84a"))
        c.drawLine(1456, 490, 1440, 420, cizgi("#4aa8ff", 11))
        c.drawLine(1484, 490, 1500, 414, cizgi("#3ecf8e", 11))
        # küvet
        kutu(c, -60, 560, 520, 230, 90, gecis("#ffffff", "#e3eef9", 560, 790))
        kutu(c, -90, 540, 580, 42, 20, dolgu("#ffffff"))
        for x, y, r in ((10, 530, 44), (80, 508, 56), (160, 522, 50), (240, 502, 60), (330, 524, 48), (400, 536, 36)):
            oval(c, x, y, r, r * 0.9, isik("#ffffff", "#dff4ff", x - 10, y - 14, r * 1.3))
        c.save()
        c.translate(250, 420)
        c.scale(0.7, 0.7)
        nesne(c, "bas_ordek", 0)
        c.restore()
        kutu(c, 560, 800, 800, 150, 74, dolgu("#ffe08a"))
        kutu(c, 584, 818, 752, 114, 56, dolgu("#ffedb8"))

    def canli(self, c, t, v):
        z = random.Random(5)
        for i in range(16):
            x, h, r = z.uniform(-60, G), z.uniform(36, 90), z.uniform(13, 40)
            y = 900 - (z.uniform(0, 1100) + t * h) % 1100
            x += 26 * math.sin(t * 0.9 + i)
            oval(c, x, y, r, r, isik("#ffffff", "#a9e4ff", x - r * 0.3, y - r * 0.3, r * 1.2, 50, 130))
            oval(c, x, y, r, r, cizgi("#ffffff", 3.5, 220))
            oval(c, x - r * 0.35, y - r * 0.4, r * 0.2, r * 0.14, dolgu("#ffffff"))


class Bahce(Sahne):
    def arka(self, c):
        boyali(c, "#7fd6ff", "#f1fbff")
        c.drawPath(tepe([(0, 620), (500, 560), (1100, 640), (1920, 560)]), gecis("#bfeab0", "#a3dd98", 560, 780))
        for x, s in ((60, 0.5), (420, 0.44), (960, 0.42), (1400, 0.46), (1800, 0.5)):
            agac(c, x, 690, s, "#79cf72", True)
        cit(c, 780)
        c.drawPath(tepe([(0, 772), (700, 752), (1300, 780), (1920, 750)]), gecis("#80d672", "#55b95c", 750, 1080))
        agac(c, 120, 850, 1.55, "#4dbb5e", True)
        agac(c, 1800, 850, 1.55, "#4dbb5e", True)
        cim(c, "#46a854", 8)

    def canli(self, c, t, v):
        c.save()
        c.translate(960, 160)
        c.scale(1.1 + 0.04 * v, 1.1 + 0.04 * v)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 7, 4, 90, 250)
        kuslar(c, t)


class Gece(Sahne):
    def arka(self, c):
        c.drawPaint(gecis("#1f2060", "#6a57b8", 0, 860))
        z = random.Random(12)
        for _ in range(150):
            x, y, r = z.uniform(-PX, G + PX), z.uniform(-PY, 620), z.uniform(1.4, 3.6)
            oval(c, x, y, r, r, dolgu("#fff6d8", z.randint(110, 230)))
        c.drawPath(tepe([(0, 640), (430, 560), (900, 650), (1450, 550), (1920, 630)]), gecis("#4a469c", "#413d90", 560, 780))
        c.drawPath(tepe([(0, 730), (520, 670), (1080, 740), (1640, 660), (1920, 700)]), gecis("#3b3b86", "#34347a", 660, 880))
        for x, s in ((250, 0.75), (1690, 0.9)):
            agac(c, x, 770, s, "#35539a")
        # uyuyan ev
        kutu(c, 1180, 560, 210, 180, 10, dolgu("#5b4c9e"))
        c.drawPath(cokgen((1150, 572), (1285, 460), (1420, 572)), yuvarlat("#7a5bc0", 20))
        for x in (1212, 1308):
            kutu(c, x, 606, 50, 52, 9, dolgu("#ffdf7e"))
        c.drawPath(tepe([(0, 800), (640, 760), (1300, 806), (1920, 764)]), gecis("#3a5a96", "#294479", 760, 1080))
        cim(c, "#466fae", 4, cicek=False)

    def canli(self, c, t, v):
        oval(c, 430, 235, 300, 300, isik("#fff3b0", "#fff3b0", 430, 235, 300, 80, 0))
        c.save()
        c.translate(430, 235 + 8 * math.sin(t * 0.7))
        c.scale(1.55, 1.55)
        _ay(c, t)
        c.restore()
        z = random.Random(4)
        for i in range(17):
            x, y = z.uniform(640, G + 60) if i % 3 else z.uniform(-60, 200), z.uniform(40, 460)
            s = z.uniform(9, 21) * (0.75 + 0.35 * math.sin(t * z.uniform(1.4, 3.2) + i))
            c.save()
            c.translate(x, y)
            c.rotate(10 * math.sin(t + i))
            c.drawPath(yildiz_yolu(s, 0.45), dolgu("#ffe88f"))
            c.restore()
        q = (t % 11) / 1.1
        if q < 1:
            x, y = 1760 - 640 * q, 90 + 230 * q
            c.drawLine(x, y, x + 130, y - 47, cizgi("#ffffff", 5, int(170 * (1 - q))))
            oval(c, x, y, 8, 8, dolgu("#ffffff", int(255 * (1 - q))))
        for i in range(12):
            x, y = z.uniform(0, G) + 50 * math.sin(t * 0.6 + i), z.uniform(620, 900) + 26 * math.sin(t * 0.9 + 2 * i)
            a = int(120 + 110 * math.sin(t * 2.2 + i * 1.7))
            oval(c, x, y, 20, 20, isik("#f9ff9b", "#f9ff9b", x, y, 20, max(0, a), 0))
            oval(c, x, y, 4, 4, dolgu("#fdffd0", max(0, a)))


class Ciftlik(Sahne):
    def arka(self, c):
        boyali(c, "#74cfff", "#fff4dc")
        c.drawPath(tepe([(0, 610), (560, 540), (1200, 620), (1920, 540)]), gecis("#d8e88f", "#c4db78", 540, 780))
        for i in range(9):
            c.drawLine(720 + i * 60, 590 + 4 * i, 560 + i * 130, 790, cizgi("#b0cb65", 9, 170))
        # ahır
        kutu(c, 160, 420, 470, 350, 6, gecis("#e8503f", "#cf4030", 420, 770))
        c.drawPath(cokgen((110, 440), (206, 290), (395, 214), (584, 290), (680, 440)), yuvarlat("#8a3a34", 16))
        c.drawPath(cokgen((176, 436), (236, 320), (395, 258), (554, 320), (614, 436)), yuvarlat("#e8503f", 8))
        kutu(c, 340, 330, 110, 92, 46, dolgu("#fff3df"))
        kutu(c, 358, 346, 74, 60, 30, dolgu("#5e2c2c"))
        kutu(c, 296, 540, 198, 230, 6, dolgu("#fff3df"))
        kutu(c, 312, 556, 166, 214, 4, dolgu("#b7372b"))
        for a, b in (((312, 556), (478, 770)), ((478, 556), (312, 770))):
            c.drawLine(*a, *b, cizgi("#fff3df", 13))
        # silo
        kutu(c, 676, 380, 118, 390, 14, gecis("#e6ecf4", "#c5cfde", 380, 770))
        oval(c, 735, 384, 59, 50, dolgu("#e8503f"))
        # yel değirmeni gövdesi
        c.drawPath(cokgen((1560, 770), (1610, 380), (1690, 380), (1740, 770)), yuvarlat("#fff1d8", 10))
        c.drawPath(cokgen((1590, 392), (1650, 306), (1710, 392)), yuvarlat("#c9643e", 12))
        kutu(c, 1622, 660, 56, 110, 26, dolgu("#a8683a"))
        cit(c, 802, "#ffffff")
        c.drawPath(tepe([(0, 794), (680, 776), (1300, 800), (1920, 772)]), gecis("#8bd66d", "#62bb58", 770, 1080))
        for x, y in ((1330, 790), (1450, 806), (1390, 730)):
            oval(c, x, y, 70, 62, isik("#ffe08a", "#e8b548", x - 20, y - 20, 90))
            oval(c, x, y, 38, 34, cizgi("#cf9a34", 6))
            oval(c, x, y, 15, 13, cizgi("#cf9a34", 6))
        cim(c, "#4fa84c", 6)

    def canli(self, c, t, v):
        c.save()
        c.translate(1090, 150)
        c.scale(1.15 + 0.04 * v, 1.15 + 0.04 * v)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 9, 4, 70, 230)
        kuslar(c, t)
        c.save()
        c.translate(1650, 400)
        c.rotate(t * 34)
        for _ in range(4):
            c.rotate(90)
            c.drawLine(0, 0, 0, -205, cizgi("#a8683a", 11))
            kutu(c, 6, -200, 52, 150, 8, dolgu("#ffffff"))
            for y in (-165, -128, -90):
                c.drawLine(8, y, 54, y, cizgi("#d9c3a4", 5))
        oval(c, 0, 0, 19, 19, dolgu("#8a5a34"))
        c.restore()


class Deniz(Sahne):
    def arka(self, c):
        c.drawPaint(gecis("#3fc6f0", "#1b6fc4", -60, 900))
        c.drawPath(tepe([(0, 700), (420, 620), (900, 720), (1420, 610), (1920, 700)]), dolgu("#2b86cf", 170))
        c.drawPath(tepe([(0, 800), (560, 768), (1240, 806), (1920, 762)]), gecis("#ffe3a3", "#f2c878", 760, 1080))
        z = random.Random(3)
        for _ in range(60):
            x, y = z.uniform(-PX, G + PX), z.uniform(830, 1080)
            oval(c, x, y, z.uniform(3, 9), z.uniform(2, 5), dolgu("#e0b062", 170))
        for x, y, r in ((180, 812, "#ff7f8f"), (1700, 806, "#ff9f5a"), (1480, 836, "#c77dff")):
            for a, u in ((-46, 120), (-18, 165), (12, 150), (40, 112)):
                q = math.radians(a)
                c.drawLine(x, y, x + u * math.sin(q), y - u * math.cos(q), cizgi(r, 32))
                oval(c, x + u * math.sin(q), y - u * math.cos(q), 22, 22, dolgu(acik(r, 0.25)))
        for x, y in ((420, 930), (1330, 960)):
            c.save()
            c.translate(x, y)
            c.drawPath(yildiz_yolu(40, 0.5), yuvarlat("#ff8a5c", 14))
            c.restore()

    def canli(self, c, t, v):
        for i in range(6):
            x = 80 + i * 360 + 50 * math.sin(t * 0.35 + i)
            c.drawPath(cokgen((x, -PY), (x + 120, -PY), (x + 330, 900), (x + 40, 900)), gecis("#ffffff", "#ffffff", 0, 800, 0) if i % 2 else dolgu("#ffffff", 20))
        for x, n, r in ((60, 7, "#3fc98a"), (330, 5, "#2fae78"), (1590, 6, "#3fc98a"), (1850, 8, "#2fae78")):
            p = skia.Path()
            p.moveTo(x, 830)
            for k in range(1, n + 1):
                p.quadTo(x + (24 if k % 2 else -24) + 12 * math.sin(t * 1.6 + k * 0.7), 830 - k * 44 + 22,
                         x + 16 * math.sin(t * 1.6 + k * 0.7), 830 - k * 44)
            c.drawPath(p, cizgi(r, 25))
        z = random.Random(6)
        for i, r in enumerate(("#ff8a2b", "#ffd84a", "#ff7fb8", "#7df0c8", "#c77dff", "#ff8a2b")):
            h, y, s = z.uniform(50, 110), z.uniform(120, 600), z.uniform(0.45, 0.8)
            x = G + 200 - (z.uniform(0, G) + t * h) % (G + 400)
            c.save()
            c.translate(x, y + 22 * math.sin(t * 1.5 + i))
            c.scale(s, s)
            from .cizim import _balik
            _balik(c, t + i, r)
            c.restore()
        for i in range(24):
            x, h, r = z.uniform(-40, G + 40), z.uniform(60, 140), z.uniform(5, 17)
            y = 950 - (z.uniform(0, 1100) + t * h) % 1100
            oval(c, x + 14 * math.sin(t * 2 + i), y, r, r, dolgu("#ffffff", 60))
            oval(c, x + 14 * math.sin(t * 2 + i), y, r, r, cizgi("#ffffff", 3, 190))


class Sehir(Sahne):
    def arka(self, c):
        boyali(c, "#7dd3ff", "#fdf3e4")
        z = random.Random(21)
        x = -PX
        while x < G + PX:
            g = z.randint(110, 180)
            h = z.randint(200, 390)
            kutu(c, x, 740 - h, g - 8, h, 12, dolgu("#bfe0f2"))
            x += g
        x, i = -PX + 20, 0
        renkler = ["#ff8f7d", "#ffd06b", "#8fd9a8", "#9db8ff", "#ffb0cf", "#c5a7ff"]
        while x < G + PX:
            g, h, r = z.randint(190, 260), z.randint(230, 370), renkler[i % 6]
            kutu(c, x, 780 - h, g, h, 8, dolgu(r))
            if i % 2:
                c.drawPath(cokgen((x - 14, 786 - h), (x + g / 2, 690 - h), (x + g + 14, 786 - h)), yuvarlat(koyu(r, 0.25), 14))
            else:
                kutu(c, x - 10, 766 - h, g + 20, 26, 9, dolgu(koyu(r, 0.2)))
            for yy in range(int(806 - h), 640, 86):
                for k in range(2):
                    kutu(c, x + 30 + k * (g - 112), yy, 52, 56, 8, dolgu("#fffbe6"))
                    kutu(c, x + 36 + k * (g - 112), yy + 6, 40, 44, 5, dolgu("#9fe0ff"))
            kutu(c, x + g / 2 - 26, 690, 52, 92, 12, dolgu(koyu(r, 0.4)))
            x += g + 26
            i += 1
        c.drawRect(skia.Rect.MakeLTRB(-PX, 776, G + PX, 830), dolgu("#dfe3ee"))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 826, G + PX, Y + PY), gecis("#7c84a0", "#69708b", 826, 1100))
        kutu(c, -PX, 820, G + 2 * PX, 12, 0, dolgu("#f6f7fb"))
        for x in range(-PX, G + PX, 190):
            kutu(c, x, 962, 108, 16, 8, dolgu("#ffffff", 210))

    def canli(self, c, t, v):
        c.save()
        c.translate(300, 150)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 5, 5, 60, 220)
        for i, (ad, h, s) in enumerate((("araba", 170, 0.95), ("otobus", 120, 1.2), ("araba", 210, 0.9))):
            x = (i * 900 + t * h) % (G + 900) - 450
            c.save()
            c.translate(x, 800 - 40 * s + 4 * math.sin(t * 12 + i))
            c.scale(s, s)
            nesne(c, ad, t)
            c.restore()
        kutu(c, 1756, 420, 17, 400, 6, dolgu("#4c5270"))
        kutu(c, 1724, 300, 82, 200, 24, dolgu("#3a3f5a"))
        f = int(t / 2.5) % 3
        for i, r in enumerate(("#ff4d57", "#ffd22e", "#3ddc74")):
            oval(c, 1765, 338 + i * 62, 23, 23, dolgu(r if i == f else koyu(r, 0.68)))


class Kis(Sahne):
    def arka(self, c):
        boyali(c, "#8fc9f5", "#f3f9ff")
        c.drawPath(tepe([(0, 590), (420, 480), (900, 610), (1420, 470), (1920, 580)]), gecis("#dcebfb", "#c9def5", 480, 760))
        c.drawPath(tepe([(0, 700), (560, 640), (1160, 710), (1920, 640)]), gecis("#eff6ff", "#dbe9fa", 640, 860))
        for x, y, s in ((70, 770, 1.15), (310, 740, 0.8), (1590, 742, 0.85), (1840, 780, 1.25)):
            kutu(c, x - 15 * s, y - 50 * s, 30 * s, 56 * s, 6, dolgu("#96683f"))
            for i in range(3):
                q, yy = (125 - i * 27) * s, y - (40 + i * 82) * s
                c.drawPath(cokgen((x - q, yy), (x, yy - 145 * s), (x + q, yy)), yuvarlat("#3f9b77", 18 * s))
                c.drawPath(cokgen((x - q * 0.45, yy - 80 * s), (x, yy - 145 * s), (x + q * 0.45, yy - 80 * s)), yuvarlat("#ffffff", 14 * s))
        c.drawPath(tepe([(0, 792), (640, 756), (1300, 800), (1920, 760)]), gecis("#ffffff", "#dfeaf9", 756, 1080))
        c.save()
        c.translate(480, 690)
        c.scale(1.25, 1.25)
        nesne(c, "kardanadam", 0)
        c.restore()

    def on(self, c, t, v):
        z = random.Random(9)
        for i in range(90):
            h, r = z.uniform(60, 150), z.uniform(3.5, 9)
            x = (z.uniform(0, G) + 34 * math.sin(t * 0.8 + i)) % G
            y = (z.uniform(0, 1100) + t * h) % 1120 - 20
            oval(c, x, y, r, r, dolgu("#ffffff", 225))


class Disko(Sahne):
    """Nakaratlarda kullanılan renkli gösteri sahnesi."""

    RENK = ["#ff7f8f", "#ffb45a", "#ffe07a", "#8fe3a2", "#7fc8ff", "#b99bff"]

    def arka(self, c):
        c.drawPaint(dolgu("#ffd9ec"))

    def canli(self, c, t, v):
        c.save()
        c.clipRect(skia.Rect.MakeLTRB(-PX, -PY, G + PX, 800))
        for i in range(24):
            a0, a1 = math.radians(i * 15 + t * 5), math.radians((i + 1) * 15 + t * 5 + 0.3)
            c.drawPath(cokgen((960, 560), (960 + 1700 * math.cos(a0), 560 + 1700 * math.sin(a0)),
                              (960 + 1700 * math.cos(a1), 560 + 1700 * math.sin(a1))), dolgu(acik(self.RENK[i % 6], 0.35)))
        c.restore()
        oval(c, 960, 560, 520 + 26 * v, 520 + 26 * v, isik("#ffffff", "#ffffff", 960, 560, 560, 190, 0))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 790, G + PX, Y + PY), gecis("#a986ff", "#7e5fe0", 790, 1080))
        kutu(c, -PX, 782, G + 2 * PX, 22, 0, dolgu("#ffd84a"))
        for i in range(-3, 26):
            yan = (i + int(t * 3)) % 3 == 0
            oval(c, i * 88, 793, 10, 10, dolgu("#ffffff" if yan else "#ffb52e"))
        oval(c, 960, 925, 820, 90, dolgu("#c3a9ff", 150))
        for i, r in enumerate(self.RENK + self.RENK[:4]):
            x = -60 + i * 226
            y = 190 + 46 * math.sin(t * 1.1 + i * 1.9) + (330 if 2 < i < 7 else 120) * 0
            c.save()
            c.translate(x, y - (70 if 3 <= i <= 6 else 0))
            c.scale(0.82, 0.82)
            from .cizim import _balon
            _balon(c, t, koyu(r, 0.06))
            c.restore()

    def on(self, c, t, v):
        z = random.Random(31)
        for i in range(46):
            h, r = z.uniform(70, 150), self.RENK[i % 6]
            x = (z.uniform(0, G) + 40 * math.sin(t + i)) % G
            y = (z.uniform(0, 1100) + t * h) % 1120 - 20
            c.save()
            c.translate(x, y)
            c.rotate(t * 160 + i * 40)
            c.scale(1, 0.35 + 0.65 * abs(math.sin(t * 3 + i)))
            kutu(c, -9, -6, 18, 12, 3, dolgu(koyu(r, 0.05)))
            c.restore()


class Uzay(Sahne):
    def arka(self, c):
        c.drawPaint(gecis("#191347", "#5b2f8f", 0, 900))
        z = random.Random(77)
        for _ in range(230):
            x, y, r = z.uniform(-PX, G + PX), z.uniform(-PY, 800), z.uniform(1.2, 4)
            oval(c, x, y, r, r, dolgu(z.choice(["#ffffff", "#ffe9a8", "#a8e3ff"]), z.randint(120, 240)))
        for x, y, r, r1, r2 in ((330, 260, 130, "#ffc07a", "#f07a4f"), (1650, 200, 92, "#9ff0df", "#36b5b0"), (1240, 330, 48, "#ffb3dd", "#e45fa8")):
            oval(c, x, y, r, r, isik(r1, r2, x - r * 0.35, y - r * 0.4, r * 1.5))
        c.save()
        c.translate(330, 260)
        c.rotate(-16)
        oval(c, 0, 14, 218, 40, cizgi("#ffe3b0", 17))
        c.clipRect(skia.Rect.MakeLTRB(-140, -140, 140, 10))
        oval(c, 0, 0, 130, 130, isik("#ffc07a", "#f07a4f", -45, -52, 195))
        c.restore()
        c.drawPath(tepe([(0, 800), (560, 752), (1240, 806), (1920, 756)]), gecis("#d9c8ff", "#a78fe0", 752, 1080))
        for x, y, r in ((260, 900, 70), (980, 1000, 96), (1590, 880, 80), (640, 850, 40), (1290, 850, 34)):
            oval(c, x, y, r, r * 0.32, dolgu("#927ad0"))
            oval(c, x, y + r * 0.06, r * 0.86, r * 0.24, dolgu("#7f68bd"))

    def canli(self, c, t, v):
        q = (t * 0.06) % 1
        c.save()
        c.translate(-200 + 2400 * q, 520 - 420 * q)
        c.rotate(74)
        a = 14 * math.sin(t * 25)
        c.drawPath(cokgen((-24, 80), (0, 160 + a), (24, 80)), yuvarlat("#ff9f1c", 12))
        for s in (-1, 1):
            c.drawPath(cokgen((s * 30, 20), (s * 74, 88), (s * 30, 80)), yuvarlat("#ff5d6c", 12))
        c.drawPath(yumru(0, 0, 46, 100, 0.5), dolgu("#ffffff"))
        oval(c, 0, -20, 22, 22, dolgu("#4aa8ff"))
        oval(c, 0, -20, 22, 22, cizgi("#ff5d6c", 8))
        c.restore()
        z = random.Random(4)
        for i in range(14):
            x, y = z.uniform(0, G), z.uniform(40, 520)
            s = z.uniform(9, 18) * (0.7 + 0.4 * math.sin(t * 2.4 + i * 1.3))
            c.save()
            c.translate(x, y)
            c.drawPath(yildiz_yolu(s, 0.42, 4), dolgu("#fff3c4"))
            c.restore()



class Oyuncak(Sahne):
    """Oyuncak odası: alçak raflar, oyuncak kutusu, küpler, bayrak süsü."""
    def arka(self, c):
        c.drawPaint(gecis("#ffeedd", "#ffd9c4", 0, 760))
        renkler = ("#ff6b7a", "#ffb52e", "#4aa8ff", "#3ecf8e", "#9b7bff", "#ff8a5c")
        for x0 in (-120, 620, 1360):
            pth = skia.Path()
            pth.moveTo(x0, 44)
            pth.quadTo(x0 + 320, 150, x0 + 640, 44)
            c.drawPath(pth, cizgi("#ffffff", 5, 200))
            for i in range(1, 6):
                tt = i / 6
                x, y = x0 + 640 * tt, 44 + 106 * 4 * tt * (1 - tt) / 1.0
                y = 44 + 96 * (4 * tt * (1 - tt))
                c.drawPath(cokgen((x - 27, y), (x + 27, y), (x, y + 54)), dolgu(renkler[(i + int(x0 // 100)) % 6]))
        # yuvarlak pencere
        oval(c, 960, 252, 168, 168, dolgu("#a86f43"))
        oval(c, 960, 252, 146, 146, gecis("#bfe9ff", "#e8f9ff", 120, 380))
        c.drawLine(960, 106, 960, 398, cizgi("#a86f43", 14))
        c.drawLine(814, 252, 1106, 252, cizgi("#a86f43", 14))
        c.drawPath(cokgen((812, 130), (880, 110), (856, 300), (820, 320)), dolgu("#ff9e8a"))
        c.drawPath(cokgen((1108, 130), (1040, 110), (1064, 300), (1100, 320)), dolgu("#ff9e8a"))
        # zemin ve halı
        kutu(c, -PX, 738, G + 2 * PX, 30, 0, dolgu("#fff7ee"))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 766, G + PX, Y + PY), gecis("#e8b98a", "#d69f68", 766, 1100))
        for y in (840, 930, 1030):
            c.drawLine(-PX, y, G + PX, y, cizgi("#bd8752", 4, 140))
        oval(c, 680, 950, 660, 112, dolgu("#ff9e8a"))
        oval(c, 680, 950, 540, 88, dolgu("#ffd3c2"))
        oval(c, 680, 950, 420, 64, dolgu("#ff9e8a"))
        # sol raf: kitaplar, top, ayıcık, küpler
        kutu(c, -120, 420, 580, 360, 24, dolgu("#c98d5a"))
        kutu(c, -92, 448, 524, 304, 16, dolgu("#a87446"))
        for x, g, h, r in ((20, 40, 150, "#ff6b7a"), (68, 34, 130, "#ffb52e"), (110, 44, 160, "#4aa8ff"), (162, 32, 140, "#3ecf8e")):
            kutu(c, x, 590 - h, g, h, 6, dolgu(r))
        oval(c, 300, 512, 62, 62, dolgu("#ff6b7a"))
        c.drawArc(skia.Rect.MakeLTRB(244, 456, 356, 568), 200, 130, False, cizgi("#ffffff", 13))
        c.save()
        c.translate(150, 600)
        c.scale(0.52, 0.52)
        nesne(c, "bas_ayi", 0)
        c.restore()
        kutu(c, -92, 592, 524, 20, 8, dolgu("#8a5a34"))
        for (x, y, a, r) in ((60, 700, -10, "#4aa8ff"), (150, 712, 8, "#ffb52e"), (105, 636, 4, "#3ecf8e")):
            c.save()
            c.translate(x, y)
            c.rotate(a)
            kutu(c, -42, -42, 84, 84, 12, dolgu(r))
            c.restore()
        oval(c, 320, 700, 58, 58, dolgu("#9b7bff"))
        c.drawArc(skia.Rect.MakeLTRB(268, 648, 372, 752), 200, 130, False, cizgi("#ffffff", 12))
        # sağ: oyuncak kutusu
        c.save()
        c.translate(1680, 640)
        c.rotate(24)
        kutu(c, -230, -150, 460, 44, 16, dolgu("#e8735f"))
        c.restore()
        oval(c, 1500, 618, 54, 54, dolgu("#ffb52e"))
        oval(c, 1620, 600, 62, 62, dolgu("#4aa8ff"))
        c.drawArc(skia.Rect.MakeLTRB(1564, 544, 1676, 656), 200, 130, False, cizgi("#ffffff", 12))
        c.save()
        c.translate(1740, 622)
        c.rotate(-14)
        kutu(c, -40, -40, 80, 80, 12, dolgu("#3ecf8e"))
        c.restore()
        kutu(c, 1400, 640, 520, 250, 26, gecis("#ff8a7a", "#f2735f", 640, 890))
        kutu(c, 1400, 640, 520, 42, 18, dolgu("#e85d4b"))
        c.save()
        c.translate(1660, 770)
        c.drawPath(yildiz_yolu(34), dolgu("#ffffff"))
        c.restore()
        # yerde küpler
        for (x, y, a, r) in ((1120, 880, 16, "#ffb52e"), (1210, 896, -8, "#4aa8ff"), (1168, 812, 5, "#ff6b7a")):
            c.save()
            c.translate(x, y)
            c.rotate(a)
            kutu(c, -40, -40, 80, 80, 12, dolgu(r))
            oval(c, 0, 0, 15, 15, dolgu("#ffffff", 200))
            c.restore()

    def canli(self, c, t, v):
        for i, (x, y) in enumerate(((420, 300), (760, 180), (1180, 330), (1500, 240), (240, 520), (1780, 420))):
            a = int(120 + 110 * math.sin(t * 2.2 + i * 1.7))
            c.save()
            c.translate(x, y)
            c.drawPath(yildiz_yolu(15), dolgu("#ffd84a", max(0, min(255, a))))
            c.restore()
        x = 1150 + 60 * math.sin(t * 0.9)
        y = 852 - abs(math.sin(t * 2.4)) * 74
        c.save()
        c.translate(x, y)
        c.rotate(math.degrees(t * 1.4) % 360)
        oval(c, 0, 0, 44, 44, dolgu("#ff6b7a"))
        kutu(c, -44, -11, 88, 22, 10, dolgu("#ffffff", 230))
        c.restore()


class Mutfak(Sahne):
    """Mutfak: dolaplar, buzdolabı, tezgâh, meyve kasesi ve tencere."""
    def arka(self, c):
        c.drawPaint(gecis("#dcf5e8", "#f4fdf7", 0, 760))
        for x in range(0, G + 240, 120):
            c.drawLine(x, 0, x, 760, cizgi("#ffffff", 3, 110))
        for y in range(60, 760, 120):
            c.drawLine(-PX, y, G + PX, y, cizgi("#ffffff", 3, 110))
        # üst dolaplar
        for x in (-60, 300, 660):
            kutu(c, x, 96, 330, 210, 18, dolgu("#8fc7a5"))
            kutu(c, x + 24, 120, 282, 162, 12, dolgu("#a5d8ba"))
            oval(c, x + 292, 200, 11, 11, dolgu("#5d8f71"))
        # asılı tavalar
        c.drawLine(-20, 330, 1030, 330, cizgi("#9fb4a8", 8))
        for x, r in ((120, "#8fa3b8"), (230, "#e8735f"), (340, "#8fa3b8")):
            c.drawLine(x + 40, 330, x + 40, 366, cizgi("#9fb4a8", 6))
            oval(c, x + 40, 404, 38, 38, dolgu(r))
            oval(c, x + 40, 404, 26, 26, dolgu(koyu(r, 0.12)))
        # pencere ve perde
        kutu(c, 1080, 120, 420, 330, 20, dolgu("#ffffff"))
        kutu(c, 1102, 142, 376, 286, 12, gecis("#bfe9ff", "#e8f9ff", 142, 428))
        c.save()
        c.translate(1180, 210)
        c.scale(0.5, 0.5)
        _gunes(c, 0)
        c.restore()
        p = skia.Path()
        p.moveTo(1102, 428)
        p.cubicTo(1200, 330, 1380, 330, 1478, 428)
        p.close()
        c.drawPath(p, dolgu("#a8df8e"))
        for x in (1290,):
            c.drawLine(x, 142, x, 428, cizgi("#ffffff", 14))
        kutu(c, 1064, 104, 452, 40, 18, dolgu("#ff9e8a"))
        for x in range(1072, 1520, 56):
            oval(c, x, 150, 26, 20, dolgu("#ff9e8a"))
        # saat
        oval(c, 300, 520, 64, 64, dolgu("#ffffff"))
        oval(c, 300, 520, 72, 72, cizgi("#e8735f", 10))
        c.drawLine(300, 520, 300, 472, cizgi("#3a3f5a", 8))
        c.drawLine(300, 520, 342, 536, cizgi("#3a3f5a", 8))
        # buzdolabı
        kutu(c, 1580, 150, 340, 650, 34, gecis("#fff8ec", "#ffe9cf", 150, 800))
        c.drawLine(1580, 320, 1920, 320, cizgi("#e8c9a0", 6))
        kutu(c, 1610, 180, 18, 110, 8, dolgu("#c9ccd6"))
        kutu(c, 1610, 350, 18, 150, 8, dolgu("#c9ccd6"))
        for (x, y, r) in ((1740, 230, "#ff6b7a"), (1820, 260, "#4aa8ff"), (1780, 420, "#ffd84a"), (1860, 470, "#3ecf8e")):
            oval(c, x, y, 16, 16, dolgu(r))
        c.save()
        c.translate(1700, 540)
        c.rotate(-6)
        kutu(c, -52, -42, 104, 84, 8, dolgu("#fff3a6"))
        c.restore()
        # tezgâh
        kutu(c, -220, 710, 1720, 170, 16, dolgu("#a5d8ba"))
        kutu(c, -240, 680, 1760, 36, 14, dolgu("#ffffff"))
        for x in (120, 460, 800, 1140):
            kutu(c, x, 738, 280, 116, 12, dolgu("#8fc7a5"))
            oval(c, x + 140, 796, 11, 11, dolgu("#5d8f71"))
        # tencere ve meyve kasesi
        kutu(c, 500, 600, 170, 84, 20, dolgu("#8fa3b8"))
        oval(c, 585, 602, 88, 26, dolgu("#b9c9d9"))
        oval(c, 585, 578, 20, 16, dolgu("#5d6b7a"))
        c.save()
        c.translate(1180, 634)
        p = skia.Path()
        p.moveTo(-130, 0)
        p.cubicTo(-110, 52, -50, 74, 0, 74)
        p.cubicTo(50, 74, 110, 52, 130, 0)
        p.close()
        c.drawPath(p, gecis("#ff8a5c", "#f2735f", -60, 60))
        c.restore()
        for (x, y, r) in ((1100, 612, "#ffb52e"), (1180, 598, "#ff6b7a"), (1260, 612, "#8edb84"), (1140, 590, "#ffd84a")):
            oval(c, x, y, 30, 30, dolgu(r))
        # zemin (damalı)
        kutu(c, -PX, 880, G + 2 * PX, 330, 0, dolgu("#fdf3e3"))
        for j in range(3):
            for i in range(-2, 18):
                if (i + j) % 2:
                    kutu(c, i * 130, 880 + j * 70, 130, 70, 0, dolgu("#eec9a8"))

    def canli(self, c, t, v):
        for i in range(3):
            faz = ((t * 0.55 + i / 3) % 1.0)
            y = 566 - faz * 130
            x = 585 + 26 * math.sin(t * 2 + i * 2.1) * (0.4 + faz)
            a = int(170 * (1 - faz))
            oval(c, x, y, 15 + 13 * faz, 20 + 16 * faz, dolgu("#ffffff", max(0, a)))
        c.save()
        c.translate(300, 520)
        c.rotate(math.degrees(t * 0.8) % 360)
        c.drawLine(0, 14, 0, -52, cizgi("#ff4d57", 4))
        c.restore()


class Orman(Sahne):
    """Orman: katmanlı çamlar, patika, mantarlar, düşen yapraklar."""
    def arka(self, c):
        c.drawPaint(gecis("#aee2f5", "#e6f7df", 0, 560))
        c.drawPath(tepe([(0, 560), (480, 470), (960, 550), (1440, 460), (1920, 545)]), gecis("#7fc98a", "#6db877", 460, 700))
        for x in range(-80, G + 160, 150):
            y = 640 + ((x * 37) % 60)
            s = 0.85 + ((x * 13) % 40) / 100
            kutu(c, x - 10 * s, y - 90 * s, 20 * s, 96 * s, 4, dolgu("#7a4a2a"))
            for k in range(3):
                w = (120 - k * 30) * s
                yy = y - (70 + k * 66) * s
                c.drawPath(cokgen((x - w, yy), (x, yy - 105 * s), (x + w, yy)), dolgu("#2f7d5a" if k % 2 else "#37a06b"))
        for x, y, s in ((90, 800, 1.15), (330, 780, 0.8), (1620, 785, 0.85), (1850, 810, 1.25)):
            agac(c, x, y, s, "#3d9950")
        c.drawPath(tepe([(0, 790), (600, 750), (1240, 795), (1920, 755)]), gecis("#69c46b", "#4fb75c", 750, 1080))
        c.drawPath(cokgen((820, 1080), (1100, 1080), (990, 765), (930, 765)), dolgu("#ecd9ae"))
        for (x, y, r) in ((905, 990, 18), (1015, 1010, 15), (930, 880, 12), (1000, 905, 11), (950, 810, 9)):
            oval(c, x, y, r, r * 0.75, dolgu("#d9c08a"))
        for (x, y, s) in ((620, 920, 1.0), (1310, 905, 0.8)):
            kutu(c, x - 14 * s, y - 44 * s, 28 * s, 48 * s, 10, dolgu("#f6ead2"))
            p = skia.Path()
            p.moveTo(x - 52 * s, y - 36 * s)
            p.cubicTo(x - 40 * s, y - 92 * s, x + 40 * s, y - 92 * s, x + 52 * s, y - 36 * s)
            p.close()
            c.drawPath(p, dolgu("#ff6b5e"))
            for dx, dy in ((-24, -64), (10, -78), (30, -54)):
                oval(c, x + dx * s, y + dy * s, 7 * s, 6 * s, dolgu("#ffffff", 220))
        for x, y in ((180, 960), (420, 1010), (1500, 990), (1740, 940)):
            oval(c, x, y, 90, 56, dolgu("#57b563"))
            oval(c, x - 40, y - 34, 56, 40, dolgu("#6cc473"))
        cim(c, "#3f9b4f", 7)

    def canli(self, c, t, v):
        renkler = ("#7ed957", "#ffb52e", "#ff9e5c", "#57c46e")
        for i in range(10):
            x = (i * 223 + t * 42) % (G + 280) - 140
            y = (i * 149 + t * 63) % 1040
            c.save()
            c.translate(x, y)
            c.rotate((t * 130 + i * 47) % 360)
            oval(c, 0, 0, 16, 10, dolgu(renkler[i % 4], 230))
            c.restore()
        c.save()
        c.translate(520 + 320 * math.sin(t * 0.7), 430 + 70 * math.sin(t * 1.8))
        c.scale(0.34, 0.34)
        nesne(c, "kelebek", t)
        c.restore()


class Sinif(Sahne):
    """Sınıf: tebeşir tahtası, abaküs, küre, sıralar ve uçan kağıt uçak."""
    def arka(self, c):
        c.drawPaint(gecis("#cfe8ff", "#eef7ff", 0, 760))
        renkler = ("#ff6b7a", "#ffb52e", "#4aa8ff", "#3ecf8e", "#9b7bff")
        for i, x in enumerate(range(60, G, 150)):
            c.drawPath(cokgen((x, 30), (x + 110, 30), (x + 55, 96)), dolgu(renkler[i % 5]))
        c.drawLine(20, 26, G - 20, 26, cizgi("#ffffff", 5, 220))
        # tahta
        kutu(c, 150, 150, 1020, 540, 18, dolgu("#a86f43"))
        kutu(c, 176, 176, 968, 488, 12, dolgu("#2e6b57"))
        kutu(c, 176, 664, 968, 26, 8, dolgu("#8a5a34"))
        kutu(c, 300, 646, 52, 12, 5, dolgu("#ffffff"))
        kutu(c, 420, 648, 44, 10, 5, dolgu("#ffd3e0"))
        beyaz = "#f4fff8"
        c.drawOval(skia.Rect.MakeLTRB(250, 220, 350, 320), cizgi(beyaz, 7))
        for a in range(8):
            q = math.radians(a * 45)
            c.drawLine(300 + 58 * math.cos(q), 270 + 58 * math.sin(q), 300 + 84 * math.cos(q), 270 + 84 * math.sin(q), cizgi(beyaz, 6))
        c.drawRect(skia.Rect.MakeLTRB(430, 250, 570, 380), cizgi(beyaz, 7))
        c.drawPath(cokgen((410, 252), (500, 168), (590, 252)), cizgi(beyaz, 9))
        c.drawOval(skia.Rect.MakeLTRB(680, 210, 830, 360), cizgi(beyaz, 7))
        p = skia.Path()
        p.moveTo(900, 350)
        p.lineTo(990, 215)
        p.lineTo(1080, 350)
        p.close()
        c.drawPath(p, cizgi(beyaz, 8))
        for (x, y) in ((300, 470), (380, 470), (460, 470)):
            for a in range(5):
                q = math.radians(a * 72 + 18)
                oval(c, x + 20 * math.cos(q), y + 20 * math.sin(q), 13, 13, dolgu(beyaz, 230))
            oval(c, x, y, 9, 9, dolgu("#ffd84a"))
        c.drawLine(680, 470, 1080, 470, cizgi(beyaz, 6, 200))
        c.drawLine(680, 520, 1000, 520, cizgi(beyaz, 6, 170))
        c.drawLine(680, 570, 1040, 570, cizgi(beyaz, 6, 140))
        # raf: kitaplar, küre, abaküs
        kutu(c, 1260, 220, 600, 480, 20, dolgu("#c98d5a"))
        kutu(c, 1286, 246, 548, 428, 12, dolgu("#a87446"))
        for x, g, h, r in ((1320, 38, 140, "#ff6b7a"), (1366, 32, 120, "#ffb52e"), (1406, 42, 150, "#4aa8ff")):
            kutu(c, x, 430 - h, g, h, 6, dolgu(r))
        oval(c, 1650, 382, 95, 95, dolgu("#6cc3ff"))
        oval(c, 1608, 336, 38, 26, dolgu("#7ed37e"))
        oval(c, 1692, 420, 30, 22, dolgu("#7ed37e"))
        oval(c, 1650, 382, 95, 95, cizgi("#3a7ca8", 6))
        c.drawArc(skia.Rect.MakeLTRB(1580, 330, 1720, 470), 20, 300, False, cizgi("#8a5a34", 7))
        c.drawPath(cokgen((1610, 478), (1690, 478), (1678, 438), (1622, 438)), dolgu("#8a5a34"))
        kutu(c, 1286, 432, 548, 18, 8, dolgu("#8a5a34"))
        kutu(c, 1300, 560, 520, 90, 12, dolgu("#8a5a34"))
        for j, r in enumerate(("#ff6b7a", "#ffb52e", "#ffb52e", "#3ecf8e", "#9b7bff")):
            oval(c, 1370 + j * 96, 605, 24, 24, dolgu(r))
        for y in (578, 632):
            c.drawLine(1310, y, 1810, y, cizgi("#e8d8bc", 6))
        # sıralar
        for x, w in ((-90, 560), (1460, 560)):
            kutu(c, x, 796, w, 34, 12, dolgu("#d79c68"))
            kutu(c, x + 30, 830, 26, 70, 8, dolgu("#a87446"))
            kutu(c, x + w - 56, 830, 26, 70, 8, dolgu("#a87446"))
        kutu(c, 60, 756, 120, 40, 6, dolgu("#ff6b7a"))
        kutu(c, 1700, 752, 130, 44, 6, dolgu("#4aa8ff"))
        # zemin ve halı
        c.drawRect(skia.Rect.MakeLTRB(-PX, 880, G + PX, Y + PY), gecis("#e8b98a", "#d69f68", 880, 1100))
        for y in (940, 1020):
            c.drawLine(-PX, y, G + PX, y, cizgi("#bd8752", 4, 140))
        oval(c, 960, 970, 620, 96, dolgu("#bfe3ff"))
        oval(c, 960, 970, 500, 74, dolgu("#dcf1ff"))

    def canli(self, c, t, v):
        for i, (x, y) in enumerate(((280, 240), (560, 300), (820, 260), (1020, 330))):
            a = int(110 + 100 * math.sin(t * 2.6 + i * 1.9))
            c.save()
            c.translate(x, y)
            c.drawPath(yildiz_yolu(13), dolgu("#ffffff", max(0, min(230, a))))
            c.restore()
        x = (t * 170) % (G + 420) - 210
        y = 330 + 80 * math.sin(t * 1.4)
        c.save()
        c.translate(x, y)
        c.rotate(10 * math.sin(t * 1.4))
        c.drawPath(cokgen((70, 0), (-60, -26), (-28, 0), (-60, 26)), dolgu("#ffffff", 240))
        c.restore()



class Park(Sahne):
    """Oyun parkı: salıncak, kaydırak, tahterevalli, kum havuzu."""
    def arka(self, c):
        boyali(c, "#8fd4f7", "#e6f8ff")
        c.drawPath(tepe([(0, 640), (500, 560), (1100, 630), (1920, 570)]), gecis("#b5ecb0", "#9ce09b", 560, 760))
        cit(c, 690)
        for x, y, s_ in ((120, 760, 0.9), (1780, 770, 1.0), (1830, 740, 0.7)):
            agac(c, x, y, s_, "#58c468")
        c.drawPath(tepe([(0, 790), (600, 750), (1240, 795), (1920, 755)]), gecis("#72d070", "#4fb75c", 750, 1080))
        # salıncak çerçevesi (oturma yerleri canlı katmanda sallanır)
        for x in (250, 560):
            kutu(c, x - 14, 400, 28, 400, 10, dolgu("#5b8dd9"))
        kutu(c, 200, 366, 410, 30, 12, dolgu("#4a7fc9"))
        # kaydırak: platform, basamaklar, oluk
        for x in (1030, 1180):
            kutu(c, x, 560, 26, 240, 8, dolgu("#e8735f"))
        kutu(c, 1000, 520, 230, 28, 10, dolgu("#ff8a5c"))
        for i in range(4):
            kutu(c, 920 - i * 52, 640 + i * 44, 56, 20, 8, dolgu("#e8735f"))
        c.drawLine(900, 560, 730, 780, cizgi("#e8735f", 14))
        c.drawPath(cokgen((1200, 545), (1650, 775), (1700, 815), (1240, 590)), dolgu("#ffb52e"))
        c.drawLine(1230, 560, 1670, 782, cizgi("#e89a1e", 10))
        # tahterevalli
        c.drawPath(cokgen((1540, 830), (1620, 830), (1580, 740)), dolgu("#4aa8ff"))
        c.save()
        c.translate(1580, 742)
        c.rotate(-7)
        kutu(c, -270, -15, 540, 30, 12, dolgu("#3ecf8e"))
        kutu(c, -262, -52, 16, 40, 6, dolgu("#2fae6e"))
        kutu(c, 246, -52, 16, 40, 6, dolgu("#2fae6e"))
        c.restore()
        # kum havuzu
        kutu(c, 60, 860, 380, 130, 30, dolgu("#a86f43"))
        kutu(c, 84, 880, 332, 92, 22, dolgu("#f6e3ae"))
        oval(c, 170, 920, 46, 30, dolgu("#eed094"))
        c.drawPath(cokgen((300, 930), (360, 930), (348, 880), (312, 880)), dolgu("#ff6b7a"))
        c.drawLine(330, 880, 386, 836, cizgi("#4aa8ff", 12))
        cim(c, "#43a552", 11)

    def canli(self, c, t, v):
        c.save()
        c.translate(1690, 150)
        c.scale(0.85, 0.85)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 6, 4, 60, 240)
        kuslar(c, t)
        for px, faz in ((300, 0), (470, 1.8)):
            c.save()
            c.translate(px, 396)
            c.rotate(13 * math.sin(t * 1.6 + faz))
            c.drawLine(-30, 0, -30, 210, cizgi("#7a8aa0", 6))
            c.drawLine(30, 0, 30, 210, cizgi("#7a8aa0", 6))
            kutu(c, -48, 210, 96, 20, 8, dolgu("#ff6b7a"))
            c.restore()
        x, y = 1420 + 34 * math.sin(t * 0.8), 330 + 26 * math.sin(t * 1.15)
        c.save()
        c.translate(x, y)
        oval(c, 0, 0, 52, 64, dolgu("#ff6b7a"))
        oval(c, -18, -22, 15, 22, dolgu("#ffffff", 150))
        c.drawPath(cokgen((-10, 60), (10, 60), (0, 78)), dolgu("#e85d6b"))
        c.drawLine(0, 78, -14 + 10 * math.sin(t * 2), 150, cizgi("#8a5a34", 4))
        c.restore()


class Klinik(Sahne):
    """Doktor odası: muayene yatağı, ilaç dolabı, kırmızı haç posteri, pencere."""
    def arka(self, c):
        c.drawPaint(gecis("#e8f6f3", "#f7fdfb", 0, 760))
        kutu(c, -PX, 620, G + 2 * PX, 260, 0, dolgu("#bfe8dd"))
        c.drawLine(-PX, 622, G + PX, 622, cizgi("#8fc7b8", 6))
        # poster (kırmızı haç)
        kutu(c, 150, 150, 300, 300, 16, dolgu("#ffffff"))
        kutu(c, 168, 168, 264, 264, 10, dolgu("#ffeef0"))
        kutu(c, 272, 226, 56, 148, 8, dolgu("#ff4d57"))
        kutu(c, 226, 272, 148, 56, 8, dolgu("#ff4d57"))
        # ilaç rafı
        kutu(c, 560, 190, 520, 180, 16, dolgu("#ffffff"))
        kutu(c, 560, 272, 520, 20, 8, dolgu("#cfe4de"))
        for (x, h, r) in ((610, 74, "#ffb52e"), (690, 92, "#4aa8ff"), (770, 66, "#3ecf8e"), (845, 84, "#ff6b7a"), (930, 70, "#9b7bff")):
            kutu(c, x, 272 - h, 52, h, 8, dolgu(r))
            kutu(c, x + 10, 252 - h, 32, 22, 6, dolgu("#ffffff"))
        # pencere (panurlu)
        kutu(c, 1240, 130, 480, 330, 16, dolgu("#ffffff"))
        kutu(c, 1262, 152, 436, 286, 8, gecis("#bfe9ff", "#e8f9ff", 152, 438))
        for y in range(176, 430, 34):
            c.drawLine(1262, y, 1698, y, cizgi("#ffffff", 12, 200))
        # muayene yatağı
        kutu(c, 120, 620, 760, 90, 30, gecis("#7fc8ff", "#5aa8e8", 620, 710))
        kutu(c, 120, 600, 760, 34, 16, dolgu("#ffffff"))
        c.drawPath(yumru(200, 596, 120, 54, 0.8), dolgu("#eaf6ff"))
        for x in (170, 800):
            kutu(c, x, 710, 26, 120, 8, dolgu("#8fa3b8"))
        kutu(c, 120, 748, 760, 42, 14, dolgu("#bcd2e4"))
        # masa ve sandalye
        kutu(c, 1180, 650, 480, 36, 12, dolgu("#d79c68"))
        for x in (1210, 1600):
            kutu(c, x, 686, 26, 150, 8, dolgu("#a87446"))
        kutu(c, 1300, 618, 150, 34, 6, dolgu("#ffffff"))
        kutu(c, 1500, 600, 56, 52, 8, dolgu("#ff6b7a"))
        for dx in (-14, 0, 14):
            c.drawLine(1528 + dx, 606, 1528 + dx * 1.6, 548, cizgi("#ffb52e", 6))
        # zemin
        c.drawRect(skia.Rect.MakeLTRB(-PX, 880, G + PX, Y + PY), gecis("#d9eee6", "#c3e2d4", 880, 1100))
        for x in range(-2, 16):
            c.drawLine(x * 140, 880, x * 140 - 60, 1100, cizgi("#ffffff", 4, 140))
        # saksı
        c.drawPath(cokgen((960, 800), (1040, 800), (1024, 876), (976, 876)), dolgu("#e8735f"))
        for a in (-40, -14, 12, 38):
            c.save()
            c.translate(1000, 802)
            c.rotate(a)
            oval(c, 0, -52, 20, 56, dolgu("#57b563"))
            c.restore()

    def canli(self, c, t, v):
        # duvara asılı stetoskop hafif sallanır
        c.save()
        c.translate(540, 392)
        c.rotate(5 * math.sin(t * 1.3))
        c.drawLine(0, 0, 0, 90, cizgi("#3a3f5a", 9))
        c.drawArc(skia.Rect.MakeLTRB(-56, 70, 56, 182), 0, 180, False, cizgi("#3a3f5a", 9))
        oval(c, -56, 126, 17, 17, dolgu("#8fa3b8"))
        oval(c, 56, 126, 17, 17, dolgu("#8fa3b8"))
        c.restore()
        for i, (x, y) in enumerate(((240, 210), (360, 380), (1480, 240))):
            a = int(100 + 90 * math.sin(t * 2 + i * 2))
            c.save()
            c.translate(x, y)
            c.drawPath(yildiz_yolu(13), dolgu("#ffd84a", max(0, min(220, a))))
            c.restore()


class Araba(Sahne):
    """Arabanın içi: ön camdan yol, koltuklar, emniyet kemeri, direksiyon."""
    def _cam(self):
        p = skia.Path()
        p.moveTo(430, 480)
        p.cubicTo(470, 220, 620, 120, 960, 116)
        p.cubicTo(1300, 120, 1450, 220, 1490, 480)
        p.close()
        return p

    def arka(self, c):
        c.drawPaint(gecis("#7d9bb8", "#647e99", 0, 300))
        cam = self._cam()
        c.drawPath(cam, gecis("#aee2f5", "#e6f7df", 110, 480))
        p = skia.Path()
        p.moveTo(430, 480)
        p.cubicTo(650, 380, 820, 360, 960, 372)
        p.cubicTo(1100, 360, 1280, 380, 1490, 480)
        p.lineTo(430, 480)
        p.close()
        c.drawPath(p, dolgu("#8edb84"))
        p2 = skia.Path()
        p2.moveTo(430, 480)
        p2.lineTo(1490, 480)
        p2.lineTo(1420, 400)
        p2.lineTo(500, 400)
        p2.close()
        c.drawPath(p2, dolgu("#cfd8e2"))
        oval(c, 640, 190, 44, 44, dolgu("#ffd84a"))
        c.drawPath(cam, cizgi("#2e4258", 26))
        # dikiz aynası
        c.drawLine(960, 116, 960, 170, cizgi("#2e4258", 12))
        kutu(c, 872, 170, 176, 20, 10, dolgu("#2e4258"))
        kutu(c, 884, 176, 152, 8, 4, dolgu("#bfe9ff"))
        # koltuklar
        for x in (120, 1400):
            kutu(c, x + 60, 470, 150, 90, 30, dolgu("#7498bd"))
            kutu(c, x, 540, 270, 300, 40, gecis("#a8cbe8", "#8fb4d8", 540, 840))
            kutu(c, x - 16, 800, 310, 90, 30, dolgu("#8fb4d8"))
        # emniyet kemeri (sağ koltuk)
        c.drawLine(1560, 560, 1720, 872, cizgi("#e8eef4", 30))
        c.drawLine(1720, 872, 1620, 872, cizgi("#e8eef4", 30))
        kutu(c, 1592, 788, 64, 52, 10, dolgu("#ff4d57"))
        # direksiyon ve torpido
        kutu(c, -PX, 820, G + 2 * PX, 260, 0, dolgu("#55677c"))
        c.drawOval(skia.Rect.MakeLTRB(240, 760, 480, 1000), cizgi("#22303f", 26))
        c.drawLine(360, 880, 258, 812, cizgi("#22303f", 20))
        c.drawLine(360, 880, 462, 812, cizgi("#22303f", 20))
        c.drawLine(360, 880, 360, 972, cizgi("#22303f", 20))
        oval(c, 360, 880, 34, 34, dolgu("#22303f"))
        for x in (700, 960, 1220):
            oval(c, x, 856, 26, 26, dolgu("#ffd84a", 200))

    def on(self, c, t, v):
        """Ön/yan katman: tavan kaplaması, A sütunları ve torpido KARAKTERLERİN ÖNÜNDE.

        Böylece karakterler arabanın çatısının üstünde duruyor gibi görünmez;
        iç mekânda, koltukta oturuyormuş gibi kadraja girer (foreground_car_frame).
        """
        # tavan kaplaması ve güneşlikler
        c.drawRect(skia.Rect.MakeLTRB(-PX, -PY, G + PX, 190), dolgu("#46596f"))
        kutu(c, 700, 150, 520, 46, 18, dolgu("#5b7089"))
        # yan direkler (A sütunu): karakterlerin omuz hizasından dışarısı görünmez
        for x0 in (-PX, G - 150):
            c.drawRect(skia.Rect.MakeLTRB(x0, -PY, x0 + 150 + PX, Y + PY), dolgu("#3f5169"))
        c.drawRect(skia.Rect.MakeLTRB(-PX, -PY, G + PX, 190), dolgu("#46596f"))
        # torpido ve direksiyon karakterlerin önünde
        kutu(c, -PX, 828, G + 2 * PX, 260, 0, dolgu("#55677c"))
        kutu(c, -PX, 812, G + 2 * PX, 26, 0, dolgu("#6a7e94"))
        c.save()
        c.translate(360, 892)
        c.rotate(4 * math.sin(t * 1.8))
        c.drawOval(skia.Rect.MakeLTRB(-124, -124, 124, 124), cizgi("#22303f", 30))
        c.drawOval(skia.Rect.MakeLTRB(-84, -84, 84, 84), cizgi("#2e4258", 16))
        c.restore()
        for x in (700, 960, 1220):
            oval(c, x, 866, 26, 26, dolgu("#ffd84a", 210))

    def canli(self, c, t, v):
        c.save()
        c.clipPath(self._cam(), True)
        for i in range(7):
            x = (i * 180 - t * 230) % 1120 + 420
            kutu(c, x, 452, 74, 14, 6, dolgu("#ffffff", 220))
        for i in range(4):
            x = (i * 340 - t * 120) % 1260 + 400
            c.drawPath(cokgen((x, 410), (x + 34, 330), (x + 68, 410)), dolgu("#57b563"))
            kutu(c, x + 28, 404, 12, 26, 4, dolgu("#7a4a2a"))
        c.restore()
        c.save()
        c.translate(360, 880)
        c.rotate(4 * math.sin(t * 1.8))
        c.drawOval(skia.Rect.MakeLTRB(-120, -120, 120, 120), cizgi("#22303f", 26))
        c.restore()


class Yol(Sahne):
    """Yol: araç yolculuğu için şeritli asfalt, yol kenarı ağaçları ve tabela."""

    def arka(self, c):
        boyali(c, "#aee3ff", "#eef9ff")
        c.drawPath(tepe([(0, 620), (430, 540), (980, 610), (1500, 530), (1920, 600)]),
                   gecis("#bfe7a8", "#8ed07f", 530, 760))
        c.drawPath(tepe([(0, 700), (520, 660), (1120, 710), (1700, 650), (1920, 690)]),
                   gecis("#8edb84", "#6cc46e", 650, 880))
        for x, y, sc in ((120, 726, 0.62), (330, 700, 0.46), (1600, 704, 0.5), (1830, 730, 0.7)):
            agac(c, x, y, sc, "#4fb75c")
        c.drawRect(skia.Rect.MakeLTRB(-PX, 720, G + PX, Y + PY), gecis("#8b93a6", "#5d6579", 720, 1200))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 720, G + PX, 748), dolgu("#cfd8e2"))
        # şerit çizgileri: kesikli orta şerit + kenar şeritleri
        for x in range(-PX, G + PX, 260):
            kutu(c, x, 930, 140, 22, 10, dolgu("#ffffff", 235))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 780, -PX + 2400, 796), dolgu("#ffffff", 150))
        # yol tabelası sağ üst köşede: karakterlerin yüzü ve altyazı boş kalır
        kutu(c, 1720, 250, 24, 470, 10, dolgu("#9aa3b5"))
        kutu(c, 1620, 190, 226, 116, 20, dolgu("#3dbb5b"))
        kutu(c, 1646, 216, 174, 64, 13, dolgu("#ffffff"))
        for i in range(3):
            kutu(c, 1666, 232 + i * 18, 134, 9, 5, dolgu("#3dbb5b"))

    def canli(self, c, t, v):
        bulutlar(c, t, 7, 4, 60, 250)
        kuslar(c, t, 2, 160)
        for i in range(5):
            x = (i * 420 - t * 190) % 2100 - 90
            kutu(c, x, 866, 120, 14, 7, dolgu("#ffffff", 225))


class Otopark(Sahne):
    """Otopark: park çizgileri, park etmiş araçlar ve beton zemin."""

    def arka(self, c):
        boyali(c, "#d7ecf7", "#f2f8fc")
        c.drawRect(skia.Rect.MakeLTRB(-PX, 300, G + PX, 700), dolgu("#cfd8e2"))
        for x in range(-PX, G + PX, 160):
            c.drawLine(x, 300, x, 700, cizgi("#bcc6d4", 6))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 690, G + PX, Y + PY), gecis("#a9b2c2", "#8b93a6", 690, 1200))
        # park çizgileri (beyaz, eğik) ve park etmiş araçlar
        for i, x in enumerate(range(-40, 1960, 300)):
            c.drawLine(x, 730, x - 70, 990, cizgi("#ffffff", 14))
            if i % 2 == 0:
                c.save()
                c.translate(x + 110, 800)
                c.scale(1.15, 1.15)
                nesne(c, "araba", 0.0)
                c.restore()
        # otopark tabelası sağ üstte (karakter yüzleri ve altyazı açık kalır)
        kutu(c, 1700, 340, 26, 380, 10, dolgu("#9aa3b5"))
        kutu(c, 1600, 190, 226, 150, 22, dolgu("#3d95f5"))
        oval(c, 1713, 250, 42, 42, dolgu("#ffffff"))
        yazi(c, "P", 1713, 278, 62, "#3d95f5")

    def canli(self, c, t, v):
        bulutlar(c, t, 13, 3, 60, 200, "#ffffff")
        for i in range(3):
            x = (i * 620 - t * 70) % 2100 - 120
            kutu(c, x, 1010, 200, 12, 6, dolgu("#ffffff", 170))


class Kutuphane(Sahne):
    """Kütüphane: kitap rafları, merdiven, koltuk, okuma lambası."""
    def arka(self, c):
        c.drawPaint(gecis("#f3e2c7", "#ffeeda", 0, 760))
        z = random.Random(23)
        renkler = ("#ff6b7a", "#ffb52e", "#4aa8ff", "#3ecf8e", "#9b7bff", "#ff8a5c", "#57c4d8")
        for bx in (-60, 640, 1340):
            kutu(c, bx, 140, 600, 620, 18, dolgu("#8a5a34"))
            kutu(c, bx + 24, 164, 552, 572, 12, dolgu("#6f4526"))
            for ry in (330, 510, 690):
                kutu(c, bx + 24, ry - 16, 552, 18, 8, dolgu("#8a5a34"))
                x = bx + 40
                while x < bx + 520:
                    w, h = z.uniform(26, 44), z.uniform(105, 145)
                    kutu(c, x, ry - 16 - h, w, h, 5, dolgu(z.choice(renkler)))
                    if z.random() < 0.5:
                        kutu(c, x, ry - 16 - h + 16, w, 9, 3, dolgu("#ffffff", 200))
                    x += w + 7
        # merdiven
        c.save()
        c.translate(1290, 760)
        c.rotate(-13)
        c.drawLine(-46, 0, -46, -560, cizgi("#a87446", 18))
        c.drawLine(46, 0, 46, -560, cizgi("#a87446", 18))
        for y in range(-70, -540, -78):
            c.drawLine(-46, y, 46, y, cizgi("#a87446", 14))
        c.restore()
        # okuma lambası (sağ altta, ışık halesiyle)
        oval(c, 1740, 540, 150, 150, dolgu("#ffe9a8", 80))
        c.drawLine(1740, 560, 1740, 830, cizgi("#8a5a34", 14))
        c.drawPath(cokgen((1664, 560), (1816, 560), (1788, 448), (1692, 448)), dolgu("#ffd84a"))
        oval(c, 1740, 864, 84, 24, dolgu("#8a5a34"))
        # okuma koltuğu (sol altta)
        kutu(c, 90, 700, 300, 180, 50, dolgu("#c96f5e"))
        kutu(c, 130, 640, 220, 170, 44, dolgu("#d98573"))
        oval(c, 150, 720, 60, 90, dolgu("#c96f5e"))
        oval(c, 330, 720, 60, 90, dolgu("#c96f5e"))
        kutu(c, 170, 790, 140, 60, 16, dolgu("#ffe3ae"))
        # zemin ve halı
        c.drawRect(skia.Rect.MakeLTRB(-PX, 880, G + PX, Y + PY), gecis("#a87446", "#8a5a34", 880, 1100))
        for y in (950, 1030):
            c.drawLine(-PX, y, G + PX, y, cizgi("#6f4526", 5, 160))
        oval(c, 960, 960, 620, 100, dolgu("#b0503f"))
        oval(c, 960, 960, 500, 78, dolgu("#cf6f5a"))
        for (x, y, a, r) in ((760, 930, 10, "#4aa8ff"), (880, 920, -6, "#ffb52e"), (820, 862, 4, "#3ecf8e")):
            c.save()
            c.translate(x, y)
            c.rotate(a)
            kutu(c, -58, -24, 116, 48, 8, dolgu(r))
            c.restore()

    def canli(self, c, t, v):
        a = int(70 + 35 * math.sin(t * 2))
        oval(c, 1740, 540, 150, 150, dolgu("#ffedb0", max(0, a)))
        for i in range(12):
            x = 300 + (i * 173 + t * 14) % 1400
            y = 300 + 90 * math.sin(t * 0.9 + i * 1.3) + (i * 37) % 380
            oval(c, x, y, 5, 5, dolgu("#ffffff", 130))


class Piknik(Sahne):
    """Piknik: örtü, sepet, karpuz, ekmek; karıncalar ve uçan balon canlı katmanda."""
    def arka(self, c):
        boyali(c, "#8fd4f7", "#e6f8ff")
        bulutlar(c, 0.0, 8, 4, 70, 260)
        c.drawPath(tepe([(0, 620), (500, 540), (1100, 610), (1920, 550)]), gecis("#b5ecb0", "#9ce09b", 540, 760))
        agac(c, 170, 840, 1.45, "#4fbf62")
        agac(c, 1800, 820, 1.2, "#58c468")
        c.drawPath(tepe([(0, 800), (600, 760), (1240, 805), (1920, 765)]), gecis("#72d070", "#4fb75c", 760, 1080))
        cim(c, "#43a552", 17)
        # örtü (damalı)
        c.save()
        c.translate(980, 930)
        c.rotate(-4)
        kutu(c, -460, -100, 920, 200, 18, dolgu("#ff8a7a"))
        for j in range(4):
            for i in range(10):
                if (i + j) % 2:
                    kutu(c, -460 + i * 92, -100 + j * 50, 92, 50, 0, dolgu("#fff1e6"))
        c.restore()
        # sepet
        kutu(c, 570, 830, 230, 130, 26, dolgu("#d79c68"))
        kutu(c, 570, 830, 230, 30, 12, dolgu("#b87a4b"))
        c.drawArc(skia.Rect.MakeLTRB(610, 756, 760, 900), 180, 180, False, cizgi("#b87a4b", 16))
        c.drawPath(cokgen((612, 832), (660, 808), (684, 832)), dolgu("#ffffff"))
        c.drawPath(cokgen((698, 832), (746, 808), (770, 832)), dolgu("#ffffff"))
        for x in (640, 720):
            c.drawLine(x, 862, x, 958, cizgi("#b87a4b", 8, 170))
        # tabaklar ve bardaklar
        for x in (900, 1140):
            oval(c, x, 918, 72, 22, dolgu("#ffffff"))
            oval(c, x, 912, 52, 15, dolgu("#ffd3e0"))
        kutu(c, 1010, 880, 42, 52, 8, dolgu("#4aa8ff"))
        kutu(c, 1260, 884, 42, 48, 8, dolgu("#ff6b7a"))
        # karpuz yarısı
        p = skia.Path()
        p.moveTo(1310, 900)
        p.cubicTo(1330, 962, 1430, 962, 1450, 900)
        p.close()
        c.drawPath(p, dolgu("#2f9e57"))
        p = skia.Path()
        p.moveTo(1326, 900)
        p.cubicTo(1342, 946, 1418, 946, 1434, 900)
        p.close()
        c.drawPath(p, dolgu("#ff5d73"))
        for (x, y) in ((1360, 918), (1396, 926), (1380, 936)):
            oval(c, x, y, 5, 7, dolgu("#3a2b33"))
        # ekmek
        c.save()
        c.translate(1090, 900)
        c.scale(0.55, 0.55)
        nesne(c, "ekmek", 0)
        c.restore()

    def canli(self, c, t, v):
        c.save()
        c.translate(1690, 150)
        c.scale(0.85, 0.85)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 8, 4, 60, 240)
        kuslar(c, t)
        c.save()
        c.translate(560 + 380 * math.sin(t * 0.6), 400 + 60 * math.sin(t * 1.7))
        c.scale(0.34, 0.34)
        nesne(c, "kelebek", t + 2)
        c.restore()
        # sepete bağlı balon
        x, y = 685 + 26 * math.sin(t * 1.2), 640 + 22 * math.sin(t * 1.6)
        c.save()
        c.translate(x, y)
        oval(c, 0, 0, 50, 62, dolgu("#4aa8ff"))
        oval(c, -17, -21, 14, 21, dolgu("#ffffff", 150))
        c.drawPath(cokgen((-9, 58), (9, 58), (0, 74)), dolgu("#3a8fd9"))
        c.restore()
        c.drawLine(x, y + 74, 685, 800, cizgi("#8a5a34", 4))
        # karınca yürüyüşü
        for i in range(6):
            x = 480 + (i * 64 + t * 46) % 620
            oval(c, x, 1026 + 6 * math.sin(t * 6 + i), 11, 8, dolgu("#5b3a24"))
            oval(c, x + 13, 1022 + 6 * math.sin(t * 6 + i), 7, 6, dolgu("#5b3a24"))



def kuslar(c, t, n=3, y0=150):
    """Gökyüzünde süzülen küçük kuş sürüsü (dış mekan sahnelerine canlı katman)."""
    for i in range(n):
        x = (i * 530 + t * 55) % (G + 320) - 160
        y = y0 + 60 * math.sin(t * 1.3 + i * 1.9) + i * 38
        cap = max(4.0, 12 + 8 * math.sin(t * 9 + i * 2))
        p = skia.Path()
        p.moveTo(x - 27, y - cap)
        p.quadTo(x - 10, y + 9, x, y)
        p.quadTo(x + 10, y + 9, x + 27, y - cap)
        c.drawPath(p, cizgi("#5b7fa6", 5, 210))



class Sonbahar(Sahne):
    """Sonbahar: turuncu ağaçlar, düşen yapraklar, balkabağı, saman balyası."""
    def arka(self, c):
        boyali(c, "#ffd9a8", "#fff2df")
        c.drawPath(tepe([(0, 620), (500, 540), (1100, 620), (1920, 550)]), gecis("#f2b879", "#e39a54", 540, 760))
        for x, y, s_, r in ((140, 780, 1.2, "#e8833a"), (420, 750, 0.85, "#d95f43"), (1620, 760, 0.9, "#f2a541"), (1840, 790, 1.15, "#e2703a")):
            agac(c, x, y, s_, r)
        cit(c, 730, "#b07a4a")
        c.drawPath(tepe([(0, 800), (600, 760), (1240, 805), (1920, 765)]), gecis("#e8a25e", "#cf7f3e", 760, 1080))
        c.drawPath(cokgen((830, 1080), (1090, 1080), (995, 780), (925, 780)), dolgu("#ecd9ae"))
        kutu(c, 1420, 820, 240, 150, 36, dolgu("#f2c14e"))
        for dx in (60, 120, 180):
            c.drawLine(1420 + dx, 832, 1420 + dx, 958, cizgi("#d9a832", 10))
        for (x, y, s_) in ((520, 950, 1.0), (640, 975, 0.75), (1560, 985, 0.85)):
            oval(c, x, y, 72 * s_, 58 * s_, dolgu("#f2822e"))
            for dx in (-36, 0, 36):
                c.drawLine(x + dx * s_, y - 46 * s_, x + dx * 0.8 * s_, y + 46 * s_, cizgi("#d96a1e", 6))
            c.drawLine(x, y - 52 * s_, x + 12 * s_, y - 76 * s_, cizgi("#5d8f43", 10))
        for x, y in ((250, 990), (760, 1030), (1240, 1000)):
            oval(c, x, y, 90, 52, dolgu("#d95f43"))
        cim(c, "#c47b3a", 13, cicek=False)
        for x, y in ((330, 1010), (1080, 1040), (1720, 1020)):
            oval(c, x, y, 14, 10, dolgu("#e8833a", 220))

    def canli(self, c, t, v):
        c.save()
        c.translate(300, 170)
        c.scale(0.9, 0.9)
        _gunes(c, t)
        c.restore()
        kuslar(c, t, 4, 120)
        renkler = ("#f2822e", "#d95f43", "#ffb52e", "#e2703a")
        for i in range(18):
            x = (i * 179 + t * 48) % (G + 260) - 130
            y = (i * 127 + t * 72) % 1040
            c.save()
            c.translate(x, y)
            c.rotate((t * 150 + i * 61) % 360)
            oval(c, 0, 0, 19, 12, dolgu(renkler[i % 4], 235))
            c.restore()


class Sera(Sahne):
    """Sera: cam paneller, saksılar, sulama kabı, asma bitki."""
    def arka(self, c):
        c.drawPaint(gecis("#e8f7ee", "#f7fdf9", 0, 760))
        for x in (300, 900, 1500):
            c.drawLine(x, 60, x, 760, cizgi("#8fc7a5", 20, 180))
        for y in (60, 400):
            c.drawLine(-PX, y, G + PX, y, cizgi("#8fc7a5", 20, 160))
        for (x, y) in ((80, 120), (1000, 90), (1580, 180)):
            c.drawPath(cokgen((x, y + 260), (x + 130, y), (x + 230, y), (x + 100, y + 260)), dolgu("#ffffff", 90))
        oval(c, 420, 220, 260, 130, dolgu("#a8dcb0", 120))
        oval(c, 1350, 260, 300, 150, dolgu("#a8dcb0", 110))
        # tezgâhlar ve saksılar
        z = random.Random(5)
        for ty in (660, 820):
            kutu(c, 240, ty, 1440, 26, 10, dolgu("#b87a4b"))
            for x in (280, 1640):
                kutu(c, x, ty + 26, 24, 90, 8, dolgu("#8a5a34"))
            x = 290
            while x < 1600:
                w = z.uniform(64, 92)
                c.drawPath(cokgen((x, ty - 52), (x + w, ty - 52), (x + w - 12, ty), (x + 12, ty)), dolgu("#d97b54"))
                kutu(c, x - 5, ty - 66, w + 10, 18, 7, dolgu("#c4683f"))
                sx = x + w / 2
                c.drawLine(sx, ty - 62, sx, ty - 96, cizgi("#57b563", 7))
                for d in (-1, 1):
                    c.save()
                    c.translate(sx, ty - 96)
                    c.rotate(d * 38)
                    oval(c, d * 20, 0, 22, 11, dolgu("#6cc473"))
                    c.restore()
                x += w + z.uniform(40, 90)
        # asma bitki
        for dx in (-110, -40, 30, 100):
            c.drawLine(210 + dx, 120, 210 + dx * 1.2, 330 + abs(dx), cizgi("#57b563", 6))
            for yy in (210, 270, 330):
                if yy < 330 + abs(dx):
                    oval(c, 210 + dx * 1.2 + (12 if dx % 2 else -12), yy, 17, 12, dolgu("#6cc473"))
        kutu(c, 120, 84, 180, 44, 12, dolgu("#d97b54"))
        # sulama kabı
        kutu(c, 150, 900, 170, 120, 24, dolgu("#5aa8e8"))
        c.drawPath(cokgen((150, 960), (70, 1000), (84, 1024), (150, 1000)), dolgu("#4a97d9"))
        oval(c, 66, 1006, 20, 26, dolgu("#4a97d9"))
        c.drawArc(skia.Rect.MakeLTRB(210, 900, 340, 1010), 270, 180, False, cizgi("#4a97d9", 14))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 880, G + PX, Y + PY), gecis("#8a5a34", "#754a2a", 880, 1100))

    def canli(self, c, t, v):
        for i in range(6):
            y = 1010 + ((t * 130 + i * 41) % 90)
            oval(c, 66 + 6 * math.sin(t * 3 + i), y, 6, 9, dolgu("#7fc8ff", 200))
        for i, (x, y) in enumerate(((500, 300), (1000, 200), (1500, 340))):
            a = int(90 + 80 * math.sin(t * 2.4 + i * 2))
            c.save()
            c.translate(x, y)
            c.drawPath(yildiz_yolu(14), dolgu("#ffffff", max(0, min(200, a))))
            c.restore()
        c.save()
        c.translate(900 + 420 * math.sin(t * 0.55), 430 + 60 * math.sin(t * 1.6))
        c.scale(0.3, 0.3)
        nesne(c, "kelebek", t + 1)
        c.restore()


class Lamba(Sahne):
    """Loş oda: yer lambası, gölge oyunları, ay penceresi (karanlık korkusu / akşam)."""
    def _golge(self, c, cx, cy, s):
        c.save()
        c.translate(cx, cy)
        c.scale(s, s)
        oval(c, 0, 40, 74, 66, dolgu("#1e1e38", 155))
        for d in (-1, 1):
            c.save()
            c.translate(d * 44, -58)
            c.rotate(d * 14)
            oval(c, 0, -52, 21, 58, dolgu("#1e1e38", 155))
            c.restore()
        oval(c, -64, 92, 26, 18, dolgu("#1e1e38", 155))
        oval(c, 66, 88, 34, 20, dolgu("#1e1e38", 140))
        c.restore()

    def arka(self, c):
        c.drawPaint(gecis("#4a4a72", "#38385c", 0, 760))
        c.drawLine(-PX, 640, G + PX, 640, cizgi("#2e2e4a", 8))
        # pencere + ay + yıldızlar
        kutu(c, 1350, 150, 430, 390, 18, dolgu("#2e2e4a"))
        kutu(c, 1372, 172, 386, 346, 12, gecis("#1d2b52", "#33477a", 172, 518))
        z = random.Random(3)
        for _ in range(26):
            oval(c, z.uniform(1390, 1740), z.uniform(190, 500), 4, 4, dolgu("#ffffff", 200))
        c.save()
        c.translate(1630, 270)
        c.scale(0.85, 0.85)
        _ay(c, 0)
        c.restore()
        c.drawLine(1554, 172, 1554, 518, cizgi("#2e2e4a", 14))
        c.drawLine(1372, 345, 1758, 345, cizgi("#2e2e4a", 14))
        # ışık konisi
        c.drawPath(cokgen((470, 560), (610, 560), (880, 900), (200, 900)), dolgu("#ffe9a8", 46))
        # yer lambası
        oval(c, 540, 480, 210, 210, dolgu("#ffd98a", 60))
        c.drawLine(540, 560, 540, 862, cizgi("#ffd84a", 16))
        oval(c, 540, 868, 74, 22, dolgu("#8a5a34"))
        c.drawPath(cokgen((462, 560), (618, 560), (592, 428), (488, 428)), dolgu("#ffb52e"))
        oval(c, 540, 556, 34, 18, dolgu("#fff3c4", 220))
        # gölge oyunu (tavşan)
        self._golge(c, 1120, 360, 1.0)
        # kuş gölgesi
        c.save()
        c.translate(880, 250)
        oval(c, 0, 0, 62, 40, dolgu("#1e1e38", 130))
        c.drawPath(cokgen((-50, -10), (30, -70), (20, 6)), dolgu("#1e1e38", 130))
        c.restore()
        # kanepe ve yastık
        kutu(c, 60, 700, 560, 190, 44, dolgu("#3f6d7a"))
        kutu(c, 96, 660, 488, 150, 40, dolgu("#4a7d8c"))
        oval(c, 150, 740, 66, 100, dolgu("#3f6d7a"))
        oval(c, 530, 740, 66, 100, dolgu("#3f6d7a"))
        for x in (150, 540):
            kutu(c, x, 856, 26, 44, 8, dolgu("#8a5a34"))
        c.save()
        c.translate(300, 770)
        c.rotate(-10)
        c.drawPath(yildiz_yolu(44), dolgu("#ffd84a"))
        c.restore()
        # tablo
        kutu(c, 240, 200, 200, 160, 12, dolgu("#8a5a34"))
        kutu(c, 258, 218, 164, 124, 8, dolgu("#33477a"))
        c.save()
        c.translate(340, 280)
        c.drawPath(yildiz_yolu(30), dolgu("#ffd84a"))
        c.restore()
        # zemin
        c.drawRect(skia.Rect.MakeLTRB(-PX, 880, G + PX, Y + PY), gecis("#5a4632", "#463624", 880, 1100))
        for y in (950, 1030):
            c.drawLine(-PX, y, G + PX, y, cizgi("#382818", 5, 180))

    def canli(self, c, t, v):
        a = int(52 + 26 * math.sin(t * 2))
        oval(c, 540, 480, 210, 210, dolgu("#ffd98a", max(0, a)))
        self._golge(c, 1120, 360, 1.0 + 0.035 * math.sin(t * 3))
        for i, (x, y) in enumerate(((1420, 220), (1500, 300), (1680, 420), (1460, 460), (1720, 250))):
            aa = int(120 + 110 * math.sin(t * 2.6 + i * 1.8))
            oval(c, x, y, 5, 5, dolgu("#ffffff", max(0, min(255, aa))))
        for i in range(7):
            x = 400 + (i * 83 + t * 22) % 420
            y = 620 + (i * 71 + t * 16) % 240
            oval(c, x, y, 4, 4, dolgu("#ffe9a8", 170))


class Mikrop(Sahne):
    """Mikrop dünyası: kocaman sevimli mikroplar ve kabarcıklar (hapşırma / el yıkama)."""
    def arka(self, c):
        c.drawPaint(gecis("#2b5876", "#1d3a4d", 0, 800))
        for x, a in ((300, -18), (900, -6), (1500, 8)):
            c.save()
            c.translate(x, 200)
            c.rotate(a)
            kutu(c, -70, -300, 140, 520, 60, dolgu("#ffffff", 42))
            c.restore()
        z = random.Random(6)
        for _ in range(20):
            x, y, r = z.uniform(0, G), z.uniform(40, 820), z.uniform(14, 64)
            c.drawOval(skia.Rect.MakeLTRB(x - r, y - r, x + r, y + r), cizgi("#bfe9ff", 5, 130))
        for (x, y, s_, a) in ((340, 360, 1.5, 12), (1580, 330, 1.3, -10), (1700, 700, 0.9, 20), (250, 740, 0.8, -16)):
            c.save()
            c.translate(x, y)
            c.rotate(a)
            c.scale(s_, s_)
            nesne(c, "mikrop", 0)
            c.restore()
        for (x, y, r, renk) in ((900, 250, 52, "#c99bff"), (700, 620, 40, "#ffb52e"), (1300, 560, 46, "#ff8fb3")):
            oval(c, x, y, r, r, dolgu(renk))
            for k in range(8):
                q = math.radians(k * 45 + 20)
                c.drawLine(x + r * 0.8 * math.cos(q), y + r * 0.8 * math.sin(q), x + r * 1.45 * math.cos(q), y + r * 1.45 * math.sin(q), cizgi(renk, 12))
                oval(c, x + r * 1.5 * math.cos(q), y + r * 1.5 * math.sin(q), 11, 11, dolgu(renk))
            oval(c, x - r * 0.3, y - r * 0.3, r * 0.22, r * 0.22, dolgu("#ffffff", 200))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 880, G + PX, Y + PY), gecis("#35617f", "#274b63", 880, 1100))

    def canli(self, c, t, v):
        for i in range(12):
            x = (i * 171) % (G + 80) - 40
            y = 860 - ((t * 42 + i * 97) % 800)
            r = 9 + (i % 4) * 7
            c.drawOval(skia.Rect.MakeLTRB(x - r, y - r, x + r, y + r), cizgi("#bfe9ff", 4, 170))
            oval(c, x - r * 0.35, y - r * 0.35, r * 0.22, r * 0.22, dolgu("#ffffff", 190))
        c.save()
        c.translate(1760, 820)
        c.scale(0.85 + 0.06 * math.sin(t * 2.4), 0.85 + 0.06 * math.sin(t * 2.4))
        nesne(c, "mikrop", t)
        c.restore()


class Geri(Sahne):
    """Geri dönüşüm alanı: renkli atık kutuları, asfalt yol, park yeşili."""
    def _kutu(self, c, x, y, w, h, renk, sembol):
        kutu(c, x, y, w, h, 22, dolgu(renk))
        kutu(c, x - 12, y - 30, w + 24, 34, 14, dolgu(koyu(renk, 0.16)))
        cx, cy = x + w / 2, y + h / 2
        if sembol == "kagit":
            kutu(c, cx - 44, cy - 58, 88, 116, 10, dolgu("#ffffff", 240))
            for dy in (-28, 0, 28):
                c.drawLine(cx - 28, cy + dy, cx + 28, cy + dy, cizgi("#8fb4d8", 8))
        elif sembol == "sise":
            c.drawPath(cokgen((cx - 34, cy + 70), (cx - 34, cy - 16), (cx - 13, cy - 52), (cx - 13, cy - 78), (cx + 13, cy - 78), (cx + 13, cy - 52), (cx + 34, cy - 16), (cx + 34, cy + 70)), dolgu("#ffffff", 240))
        elif sembol == "cam":
            kutu(c, cx - 40, cy - 48, 80, 118, 14, dolgu("#ffffff", 240))
            kutu(c, cx - 40, cy - 66, 80, 24, 10, dolgu("#ffffff", 240))
        else:
            kutu(c, cx - 36, cy - 62, 72, 124, 18, dolgu("#ffffff", 240))
            oval(c, cx, cy - 62, 36, 12, dolgu(koyu(renk, 0.2)))

    def arka(self, c):
        boyali(c, "#8fd4f7", "#e6f8ff")
        c.drawPath(tepe([(0, 620), (500, 540), (1100, 620), (1920, 550)]), gecis("#b5ecb0", "#9ce09b", 540, 760))
        for x, y, s_ in ((90, 780, 1.0), (1830, 790, 1.1)):
            agac(c, x, y, s_, "#58c468")
        c.drawPath(tepe([(0, 800), (700, 770), (1300, 805), (1920, 775)]), gecis("#72d070", "#4fb75c", 770, 1080))
        cim(c, "#43a552", 19)
        c.drawRect(skia.Rect.MakeLTRB(-PX, 850, G + PX, Y + PY), dolgu("#9aa3ad"))
        for x in range(-1, 10):
            kutu(c, x * 240 + 30, 955, 120, 16, 8, dolgu("#ffffff", 200))
        self._kutu(c, 400, 560, 270, 300, "#4aa8ff", "kagit")
        self._kutu(c, 730, 560, 270, 300, "#ffb52e", "sise")
        self._kutu(c, 1060, 560, 270, 300, "#3ecf8e", "cam")
        self._kutu(c, 1390, 560, 270, 300, "#ff6b7a", "metal")
        # sarı kutunun kapağı canlı katmanda zıplar; arkada çizilmez
        c.drawLine(865, 530, 865, 560, cizgi("#8a5a34", 8))
        # yön tabelası
        kutu(c, 170, 560, 18, 300, 8, dolgu("#8a5a34"))
        oval(c, 179, 520, 74, 74, dolgu("#3ecf8e"))
        oval(c, 179, 520, 74, 74, cizgi("#ffffff", 7))
        c.drawPath(cokgen((150, 520), (196, 520), (208, 506), (196, 492), (150, 492)), dolgu("#ffffff"))

    def canli(self, c, t, v):
        kuslar(c, t, 3, 140)
        c.save()
        c.translate(730, 560)
        c.rotate(-368 * 0 - 9 * abs(math.sin(t * 2.2)))
        kutu(c, -14, -32, 294, 34, 14, dolgu(koyu("#ffb52e", 0.16)))
        c.restore()
        c.save()
        c.translate(300 + 240 * math.sin(t * 0.7), 400 + 60 * math.sin(t * 1.8))
        c.scale(0.32, 0.32)
        nesne(c, "kelebek", t + 3)
        c.restore()


class Polis(Sahne):
    """Polis merkezi ve arabası: tabela, devriye arabası, trafik konisi, yaya geçidi."""
    def arka(self, c):
        boyali(c, "#8fc9f5", "#f3f9ff")
        for (x, w, h, r) in ((700, 260, 340, "#b9c9dc"), (1000, 300, 420, "#a8bdd2"), (1340, 260, 320, "#b9c9dc"), (1640, 300, 400, "#a8bdd2")):
            kutu(c, x, 640 - h, w, h, 10, dolgu(r))
            for wy in range(640 - h + 30, 620, 52):
                for wx in range(x + 24, x + w - 24, 52):
                    kutu(c, wx, wy, 28, 34, 5, dolgu("#e8f4ff", 220))
        c.drawPath(tepe([(0, 660), (700, 620), (1300, 660), (1920, 630)]), gecis("#cfe4f7", "#b9d4ee", 620, 800))
        # polis merkezi
        kutu(c, 60, 300, 590, 500, 16, gecis("#f6ead2", "#ecd9b8", 300, 800))
        kutu(c, 40, 260, 630, 56, 14, dolgu("#274b8f"))
        kutu(c, 110, 336, 490, 92, 14, dolgu("#274b8f"))
        yazi(c, "POLİS", 320, 398, 62, "#ffffff")
        c.save()
        c.translate(552, 382)
        c.drawPath(yildiz_yolu(30), dolgu("#ffd84a"))
        c.restore()
        kutu(c, 300, 620, 110, 180, 10, dolgu("#8a5a34"))
        oval(c, 170, 520, 62, 80, dolgu("#bfe9ff"))
        oval(c, 540, 520, 62, 80, dolgu("#bfe9ff"))
        kutu(c, 40, 788, 630, 22, 8, dolgu("#b87a4b"))
        # yol ve yaya geçidi
        c.drawRect(skia.Rect.MakeLTRB(-PX, 800, G + PX, Y + PY), dolgu("#6b7684"))
        for x in range(1480, 1860, 76):
            kutu(c, x, 830, 46, 210, 8, dolgu("#ffffff", 220))
        for x in range(-1, 10):
            kutu(c, x * 230 + 20, 935, 110, 14, 7, dolgu("#ffd84a", 220))
        # polis arabası
        kutu(c, 880, 700, 690, 150, 44, gecis("#ffffff", "#e8eef4", 700, 850))
        kutu(c, 1010, 596, 410, 130, 36, dolgu("#f4f8fb"))
        kutu(c, 1034, 616, 170, 84, 18, dolgu("#bfe9ff"))
        kutu(c, 1230, 616, 166, 84, 18, dolgu("#bfe9ff"))
        kutu(c, 880, 762, 690, 28, 12, dolgu("#274b8f"))
        yazi(c, "POLİS", 1245, 816, 44, "#274b8f")
        for wx in (1015, 1435):
            oval(c, wx, 852, 54, 54, dolgu("#2b3340"))
            oval(c, wx, 852, 24, 24, dolgu("#c9d4e0"))
        kutu(c, 1140, 566, 180, 36, 12, dolgu("#2b3340"))
        kutu(c, 1148, 572, 82, 26, 10, dolgu("#ff4d57"))
        kutu(c, 1230, 572, 82, 26, 10, dolgu("#4aa8ff"))
        # trafik konisi
        c.drawPath(cokgen((1660, 930), (1730, 930), (1712, 812), (1678, 812)), dolgu("#ff7a3d"))
        c.drawPath(cokgen((1684, 884), (1706, 884), (1701, 852), (1689, 852)), dolgu("#ffffff"))
        kutu(c, 1646, 926, 98, 18, 8, dolgu("#e8632a"))

    def canli(self, c, t, v):
        kuslar(c, t, 3, 120)
        bulutlar(c, t, 4, 4, 60, 210)
        if math.sin(t * 7) > 0:
            oval(c, 1189, 585, 62, 40, dolgu("#ff4d57", 150))
        else:
            oval(c, 1271, 585, 62, 40, dolgu("#4aa8ff", 150))


class Kamp(Sahne):
    """Kamp: çadır, kamp ateşi, kütükler, yıldızlı akşam gökyüzü."""
    def arka(self, c):
        c.drawPaint(gecis("#2b3a67", "#8a5a7a", 0, 620))
        z = random.Random(9)
        for _ in range(70):
            oval(c, z.uniform(0, G), z.uniform(20, 420), z.uniform(2.5, 5), z.uniform(2.5, 5), dolgu("#ffffff", 200))
        c.save()
        c.translate(1660, 170)
        c.scale(0.9, 0.9)
        _ay(c, 0)
        c.restore()
        for x in range(-60, G + 120, 170):
            y = 640 + ((x * 29) % 50)
            s_ = 1.1 + ((x * 7) % 30) / 100
            c.drawPath(cokgen((x - 110 * s_, y), (x, y - 300 * s_), (x + 110 * s_, y)), dolgu("#23405a"))
        c.drawPath(tepe([(0, 760), (600, 710), (1240, 765), (1920, 720)]), gecis("#274435", "#1e3329", 710, 1080))
        # çadır
        c.drawPath(cokgen((550, 470), (250, 810), (850, 810)), dolgu("#e8735f"))
        c.drawPath(cokgen((550, 470), (700, 810), (850, 810)), dolgu("#d95f4b"))
        c.drawPath(cokgen((550, 600), (450, 810), (650, 810)), dolgu("#8a3b2e"))
        c.drawLine(550, 430, 550, 810, cizgi("#8a5a34", 10))
        c.drawLine(550, 470, 300, 810, cizgi("#ffffff", 5, 180))
        c.drawLine(550, 470, 800, 810, cizgi("#ffffff", 5, 180))
        kutu(c, 230, 800, 640, 22, 8, dolgu("#5d6b7a"))
        # kamp ateşi yeri
        for x, y in ((1040, 884), (1100, 906), (1170, 910), (1240, 900), (1286, 868), (1062, 856), (1236, 858)):
            oval(c, x, y, 30, 22, dolgu("#8fa3b8"))
        oval(c, 1163, 892, 92, 30, dolgu("#3a2b24"))
        c.save()
        c.translate(1163, 886)
        c.rotate(24)
        kutu(c, -120, -16, 240, 32, 14, dolgu("#8a5a34"))
        c.restore()
        c.save()
        c.translate(1163, 886)
        c.rotate(-20)
        kutu(c, -110, -14, 220, 28, 12, dolgu("#a87446"))
        c.restore()
        # kütük oturakları
        for (x, y, w) in ((880, 950, 240), (1400, 960, 260)):
            kutu(c, x, y, w, 52, 24, dolgu("#a87446"))
            oval(c, x + 8, y + 26, 14, 22, dolgu("#e8d8bc"))
            oval(c, x + w - 8, y + 26, 14, 22, dolgu("#e8d8bc"))
        # marshmallow çubuğu
        c.drawLine(1290, 930, 1410, 820, cizgi("#8a5a34", 7))
        oval(c, 1422, 806, 24, 18, dolgu("#ffffff"))

    def canli(self, c, t, v):
        for i in range(8):
            x = 200 + (i * 241 + t * 30) % 1520
            y = 180 + 120 * math.sin(t * 0.9 + i * 1.7) + (i * 53) % 300
            a = int(140 + 110 * math.sin(t * 3 + i * 2.2))
            oval(c, x, y, 6, 6, dolgu("#ffe98a", max(0, min(255, a))))
        for i, (dx, sc, renk) in enumerate(((-30, 0.95, "#ff8a3d"), (0, 1.3, "#ff7a2e"), (30, 0.8, "#ff8a3d"))):
            c.save()
            c.translate(1163 + dx, 884)
            k = sc * (1 + 0.13 * math.sin(t * 11 + i * 2))
            c.scale(k, k)
            p = skia.Path()
            p.moveTo(0, -118)
            p.cubicTo(38, -60, 42, -20, 0, 0)
            p.cubicTo(-42, -20, -38, -60, 0, -118)
            p.close()
            c.drawPath(p, dolgu(renk, 235))
            c.restore()
        c.save()
        c.translate(1163, 860)
        c.scale(0.55, 0.55)
        p = skia.Path()
        p.moveTo(0, -110)
        p.cubicTo(34, -52, 36, -16, 0, 0)
        p.cubicTo(-36, -16, -34, -52, 0, -110)
        p.close()
        c.drawPath(p, dolgu("#ffd84a", 240))
        c.restore()
        for i in range(3):
            faz = (t * 0.3 + i / 3) % 1.0
            oval(c, 1163 + 30 * math.sin(t * 1.5 + i * 2) * faz, 760 - faz * 190, 16 + 22 * faz, 13 + 16 * faz, dolgu("#cfe4f7", int(120 * (1 - faz))))


class Pazar(Sahne):
    """Pazar: şeritli tenteler, meyve kasaları, fiyat etiketleri, bayraklar."""
    def arka(self, c):
        boyali(c, "#aee2f5", "#eafbff")
        c.drawRect(skia.Rect.MakeLTRB(-PX, 830, G + PX, Y + PY), dolgu("#ecd9ae"))
        z = random.Random(15)
        for _ in range(46):
            oval(c, z.uniform(-60, G + 60), z.uniform(855, 1060), z.uniform(16, 42), z.uniform(8, 16), dolgu("#dcc08a", 150))
        # tezgâhlar
        for (x0, renk) in ((40, "#ff6b7a"), (1180, "#2fb3a6")):
            kutu(c, x0 + 30, 430, 24, 420, 10, dolgu("#8a5a34"))
            kutu(c, x0 + 626, 430, 24, 420, 10, dolgu("#8a5a34"))
            kutu(c, x0, 700, 680, 180, 16, dolgu("#b87a4b"))
            kutu(c, x0 - 14, 682, 708, 26, 10, dolgu("#8a5a34"))
            c.save()
            c.translate(x0 + 340, 430)
            c.rotate(-4 if x0 < 600 else 4)
            for i in range(8):
                kutu(c, -340 + i * 85, -30, 85, 120, 8, dolgu(renk if i % 2 else "#ffffff"))
            for i in range(8):
                oval(c, -298 + i * 85, 92, 40, 20, dolgu(renk if i % 2 else "#ffffff"))
            c.restore()
            # kasalar ve meyveler
            for ci, cx in enumerate((x0 + 40, x0 + 260, x0 + 480)):
                kutu(c, cx, 612, 180, 78, 10, dolgu("#d79c68"))
                for dx in (20, 80, 140):
                    c.drawLine(cx + dx, 616, cx + dx, 686, cizgi("#b87a4b", 7))
                fr = ("#ff9a3d", "#ff5d5d", "#8edb84")[ci % 3]
                for r_i in range(2):
                    for f_i in range(4):
                        oval(c, cx + 34 + f_i * 38, 600 - r_i * 26, 17, 17, dolgu(fr))
                c.save()
                c.translate(cx + 90, 566)
                c.rotate(-8)
                c.drawLine(0, 26, 0, 52, cizgi("#8a5a34", 5))
                kutu(c, -26, -22, 52, 48, 6, dolgu("#ffffff"))
                c.restore()
        # ortada bayraklar
        p = skia.Path()
        p.moveTo(700, 120)
        p.quadTo(960, 210, 1220, 120)
        c.drawPath(p, cizgi("#ffffff", 5, 220))
        renkler = ("#ff6b7a", "#ffb52e", "#4aa8ff", "#3ecf8e", "#9b7bff")
        for i in range(1, 7):
            tt = i / 7
            x = 700 + 520 * tt
            y = 120 + 78 * (4 * tt * (1 - tt))
            c.drawPath(cokgen((x - 24, y), (x + 24, y), (x, y + 48)), dolgu(renkler[i % 5]))

    def canli(self, c, t, v):
        c.save()
        c.translate(270, 150)
        c.scale(0.8, 0.8)
        _gunes(c, t)
        c.restore()
        kuslar(c, t, 3, 110)
        bulutlar(c, t, 5, 4, 60, 220)
        for i, (x, y) in enumerate(((300, 640), (560, 660), (1340, 640), (1600, 660))):
            a = int(80 + 70 * math.sin(t * 2.6 + i * 1.6))
            c.save()
            c.translate(x, y)
            c.drawPath(yildiz_yolu(12), dolgu("#ffffff", max(0, min(190, a))))
            c.restore()
        c.save()
        c.translate(960 + 300 * math.sin(t * 0.6), 430 + 60 * math.sin(t * 1.7))
        c.scale(0.32, 0.32)
        nesne(c, "kelebek", t + 4)
        c.restore()


def _isik_faz(t):
    """Trafik ışığı ritmi: kırmızı 3 sn, sarı 1 sn, yeşil 3 sn."""
    f = t % 7
    return 0 if f < 3 else (1 if f < 4 else 2)


_ISIK_RENKLERI = ("#ff4d57", "#ffd22e", "#3ddc74")


def _isik_kutu(c, x, y, g, h, t):
    """Dikey trafik ışığı kutusu: üstte kırmızı, ortada sarı, altta yeşil; yanan renk t'ye göre değişir."""
    kutu(c, x, y, g, h, 22, dolgu("#333a52"))
    kutu(c, x + 10, y + 10, g - 20, h - 20, 16, dolgu("#454e6e"))
    adim = h / 3
    for i, r in enumerate(_ISIK_RENKLERI):
        cx, cy, rad = x + g / 2, y + adim * (i + 0.5), min(g, adim) * 0.34
        kutu(c, cx - rad - 7, cy - rad - 15, rad * 2 + 14, 13, 6, dolgu("#232838"))   # siperlik
        oval(c, cx, cy, rad, rad, dolgu(koyu(r, 0.72)))
    i = _isik_faz(t)
    cx, cy, rad = x + g / 2, y + adim * (i + 0.5), min(g, adim) * 0.34
    oval(c, cx, cy, rad * 1.85, rad * 1.85, dolgu(_ISIK_RENKLERI[i], 65))
    oval(c, cx, cy, rad, rad, isik(_ISIK_RENKLERI[i], koyu(_ISIK_RENKLERI[i], 0.18), cx, cy, rad * 1.5))
    oval(c, cx - rad * 0.3, cy - rad * 0.35, rad * 0.28, rad * 0.2, dolgu("#ffffff", 200))


def _yaya_figur(c, x, y, s, renk, yuruyor):
    """Yaya sinyal piktogramı: kafa, gövde, kollar ve bacaklar (s ölçek)."""
    oval(c, x, y - 34 * s, 10 * s, 10 * s, dolgu(renk))
    c.drawLine(x, y - 24 * s, x, y + 6 * s, cizgi(renk, 9 * s))
    if yuruyor:
        c.drawLine(x, y + 6 * s, x - 15 * s, y + 26 * s, cizgi(renk, 8 * s))
        c.drawLine(x, y + 6 * s, x + 16 * s, y + 22 * s, cizgi(renk, 8 * s))
        c.drawLine(x, y - 16 * s, x + 14 * s, y - 2 * s, cizgi(renk, 7 * s))
        c.drawLine(x, y - 16 * s, x - 12 * s, y - 4 * s, cizgi(renk, 7 * s))
    else:
        c.drawLine(x, y + 6 * s, x - 8 * s, y + 26 * s, cizgi(renk, 8 * s))
        c.drawLine(x, y + 6 * s, x + 8 * s, y + 26 * s, cizgi(renk, 8 * s))
        c.drawLine(x, y - 16 * s, x - 13 * s, y + 2 * s, cizgi(renk, 7 * s))
        c.drawLine(x, y - 16 * s, x + 13 * s, y + 2 * s, cizgi(renk, 7 * s))


class Kavsak(Sahne):
    """Kavşak: dükkânlar, DUR tabelası, büyük trafik ışığı, iki yönlü akan arabalar."""

    def arka(self, c):
        boyali(c, "#7ec8f7", "#fdf0d8")
        z = random.Random(31)
        x = -PX
        while x < G + PX:
            g = z.randint(150, 240)
            h = z.randint(240, 420)
            kutu(c, x, 790 - h, g - 10, h, 10, dolgu("#c7e2f2"))
            x += g
        # sol dükkân (çatısı üçgen, çizgili tentesiyle)
        kutu(c, 24, 340, 500, 450, 14, gecis("#ffe3b3", "#ffd08a", 340, 790))
        c.drawPath(cokgen((0, 348), (274, 250), (548, 348)), dolgu("#e8734a"))
        for i in range(10):
            kutu(c, 56 + i * 44, 548, 44, 30, 6, dolgu("#ef5d68" if i % 2 else "#fff3e0"))
        kutu(c, 56, 578, 440, 10, 5, dolgu("#c94f5e"))
        kutu(c, 80, 612, 190, 150, 10, dolgu("#8a5a34"))
        kutu(c, 92, 624, 166, 126, 8, dolgu("#bfe9ff"))
        kutu(c, 330, 612, 120, 178, 10, dolgu("#a5703f"))
        oval(c, 428, 704, 8, 8, dolgu("#ffd84a"))
        oval(c, 452, 468, 40, 40, dolgu("#ffffff"))
        oval(c, 452, 468, 29, 29, dolgu("#ff8f7d"))
        # sağ binalar
        for (bx, w, h, r) in ((1080, 300, 380, "#ffb0cf"), (1400, 300, 450, "#9db8ff"), (1720, 280, 360, "#8fd9a8")):
            kutu(c, bx, 790 - h, w, h, 10, dolgu(r))
            for wy in range(790 - h + 34, 700, 64):
                for wx in range(bx + 26, bx + w - 40, 58):
                    kutu(c, wx, wy, 32, 40, 6, dolgu("#fffbe6", 225))
        agac(c, 650, 795, 0.8)
        agac(c, 1010, 795, 0.65)
        # kaldırım (karakterler burada durur) ve yol
        c.drawRect(skia.Rect.MakeLTRB(-PX, 790, G + PX, 880), dolgu("#ece4d2"))
        kutu(c, -PX, 874, G + 2 * PX, 9, 0, dolgu("#cbb894"))
        for x in range(-PX + 90, G + PX, 190):
            c.drawLine(x, 798, x, 872, cizgi("#ddd0b8", 4))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 880, G + PX, Y + PY), gecis("#7d869c", "#5d6579", 880, 1200))
        for bx in range(1180, 1740, 105):
            kutu(c, bx, 898, 62, 172, 9, dolgu("#ffffff", 235))
        for x in range(-PX, 1150, 170):
            kutu(c, x, 978, 95, 15, 7, dolgu("#ffffff", 205))
        # bank ve trafik konisi
        kutu(c, 716, 742, 176, 18, 8, dolgu("#b87a4b"))
        kutu(c, 708, 788, 192, 16, 8, dolgu("#a5703f"))
        kutu(c, 728, 804, 14, 52, 5, dolgu("#6b4c2e"))
        kutu(c, 866, 804, 14, 52, 5, dolgu("#6b4c2e"))
        c.drawPath(cokgen((1196, 880), (1256, 880), (1236, 772), (1216, 772)), dolgu("#ff7a3d"))
        c.drawPath(cokgen((1214, 838), (1238, 838), (1232, 808), (1220, 808)), dolgu("#ffffff"))
        kutu(c, 1184, 874, 84, 14, 6, dolgu("#e8632a"))
        # DUR tabelası
        kutu(c, 238, 600, 14, 280, 6, dolgu("#59637f"))
        cx, cy, r = 245, 525, 82
        nok = [(cx + r * math.cos(math.radians(22.5 + i * 45)), cy + r * math.sin(math.radians(22.5 + i * 45))) for i in range(8)]
        c.drawPath(cokgen(*nok), dolgu("#ffffff"))
        nok2 = [(cx + r * 0.86 * math.cos(math.radians(22.5 + i * 45)), cy + r * 0.86 * math.sin(math.radians(22.5 + i * 45))) for i in range(8)]
        c.drawPath(cokgen(*nok2), dolgu("#e9404e"))
        yazi(c, "DUR", cx, cy + 21, 58, "#ffffff")
        # trafik ışığı direği (kutuyu canli çizer)
        kutu(c, 1546, 856, 42, 26, 9, dolgu("#454e6e"))
        kutu(c, 1558, 540, 18, 320, 8, dolgu("#59637f"))

    def canli(self, c, t, v):
        c.save()
        c.translate(260, 140)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 7, 4, 50, 200)
        kuslar(c, t, 3, 120)
        for i, (ad, hiz, y, s, yon) in enumerate((("araba", 170, 918, 0.85, 1), ("araba", 150, 985, 0.95, -1), ("otobus", 120, 1030, 1.05, 1))):
            x = (i * 850 + t * hiz * yon) % (G + 900) - 450
            c.save()
            c.translate(x, y)
            c.scale(s * yon, s)
            nesne(c, ad, t)
            c.restore()
        _isik_kutu(c, 1505, 190, 124, 350, t)


class Yaya(Sahne):
    """Yaya geçidi: kaldırım, zebra, yaya sinyali (kırmızı duran / yeşil yürüyen), bekleyen arabalar."""

    def arka(self, c):
        boyali(c, "#8fd0f5", "#fff1cf")
        z = random.Random(43)
        x = 760
        while x < 1380:
            g = z.randint(130, 200)
            h = z.randint(200, 320)
            kutu(c, x, 770 - h, g - 8, h, 10, dolgu("#cfe4f2"))
            x += g
        for (bx, w, h, r) in ((1380, 280, 400, "#ffd06b"), (1680, 300, 460, "#ff9db0")):
            kutu(c, bx, 770 - h, w, h, 10, dolgu(r))
            for wy in range(770 - h + 32, 680, 62):
                for wx in range(bx + 26, bx + w - 40, 58):
                    kutu(c, wx, wy, 32, 40, 6, dolgu("#fffbe6", 225))
        agac(c, 170, 800, 1.0)
        agac(c, 430, 800, 0.78)
        agac(c, 660, 795, 0.62)
        # kaldırım, yol ve büyük zebra geçit
        c.drawRect(skia.Rect.MakeLTRB(-PX, 770, G + PX, 880), dolgu("#f0e7d3"))
        kutu(c, -PX, 874, G + 2 * PX, 9, 0, dolgu("#cbb894"))
        for x in range(-PX + 110, G + PX, 210):
            c.drawLine(x, 778, x, 868, cizgi("#ddd0b8", 4))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 880, G + PX, Y + PY), gecis("#7d869c", "#5d6579", 880, 1200))
        for bx in range(560, 1370, 150):
            c.drawPath(cokgen((bx, 888), (bx + 92, 888), (bx + 132, 1095), (bx + 40, 1095)), dolgu("#ffffff", 242))
        for x in range(-PX, 500, 170):
            kutu(c, x, 982, 95, 15, 7, dolgu("#ffffff", 200))
        # bank ve sokak lambası
        kutu(c, 96, 742, 176, 18, 8, dolgu("#b87a4b"))
        kutu(c, 88, 788, 192, 16, 8, dolgu("#a5703f"))
        kutu(c, 108, 804, 14, 52, 5, dolgu("#6b4c2e"))
        kutu(c, 248, 804, 14, 52, 5, dolgu("#6b4c2e"))
        kutu(c, 1076, 560, 12, 320, 6, dolgu("#59637f"))
        oval(c, 1082, 545, 27, 19, dolgu("#ffd98a"))
        # yaya sinyal kutusu (figürleri canli yakar)
        kutu(c, 297, 520, 14, 360, 6, dolgu("#59637f"))
        kutu(c, 240, 296, 122, 224, 18, dolgu("#333a52"))
        kutu(c, 252, 308, 98, 96, 12, dolgu("#454e6e"))
        kutu(c, 252, 416, 98, 96, 12, dolgu("#454e6e"))
        _yaya_figur(c, 301, 368, 1.1, "#6e2430", False)
        _yaya_figur(c, 301, 472, 1.1, "#175c33", True)
        # araç trafik ışığı direği (kutuyu canli çizer)
        kutu(c, 1680, 850, 40, 26, 9, dolgu("#454e6e"))
        kutu(c, 1691, 550, 18, 310, 8, dolgu("#59637f"))
        # yaya tabelası
        kutu(c, 1473, 538, 14, 342, 6, dolgu("#59637f"))
        kutu(c, 1404, 386, 152, 152, 18, dolgu("#2f7de1"))
        kutu(c, 1416, 398, 128, 128, 12, dolgu("#3f8df0"))
        for bx in (1432, 1462, 1492):
            kutu(c, bx, 492, 18, 30, 4, dolgu("#ffffff", 230))
        _yaya_figur(c, 1480, 452, 0.95, "#ffffff", True)

    def canli(self, c, t, v):
        c.save()
        c.translate(1780, 130)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 9, 4, 50, 200)
        kuslar(c, t, 3, 110)
        oval(c, 1082, 545, 46, 34, dolgu("#ffd98a", int(78 + 32 * math.sin(t * 3))))
        # kenarlarda bekleyen araçlar
        c.save()
        c.translate(60, 1006 + 2 * math.sin(t * 9))
        nesne(c, "otobus", t)
        c.restore()
        c.save()
        c.translate(1640, 996 + 2 * math.sin(t * 9 + 2))
        nesne(c, "araba", t)
        c.restore()
        # yaya sinyali araç ışığıyla senkron: araç kırmızıyken yeşil yürüyen adam
        if _isik_faz(t) == 0:
            oval(c, 301, 472, 58, 58, dolgu("#3ddc74", 60))
            _yaya_figur(c, 301, 472, 1.1, "#3ddc74", True)
        else:
            oval(c, 301, 368, 58, 58, dolgu("#ff4d57", 60))
            _yaya_figur(c, 301, 368, 1.1, "#ff4d57", False)
        _isik_kutu(c, 1648, 250, 104, 300, t)


class Trafik(Sahne):
    """Büyük trafik ışığı yakın planı: renkleri tek tek öğreten dev lamba, tepeler ve kelebekler."""

    def arka(self, c):
        boyali(c, "#aee3ff", "#eef9ff")
        c.drawPath(tepe([(0, 650), (560, 570), (1180, 640), (1920, 585)]), gecis("#b8e6a3", "#7fc96f", 560, 1080))
        agac(c, 150, 838, 0.95)
        agac(c, 430, 812, 0.62)
        agac(c, 1790, 838, 1.05)
        agac(c, 1560, 812, 0.62)
        # kaldırım yolu ve alt yol
        c.drawRect(skia.Rect.MakeLTRB(-PX, 880, G + PX, 975), dolgu("#f5ecd7"))
        kutu(c, -PX, 968, G + 2 * PX, 9, 0, dolgu("#cbb894"))
        for x in range(-PX + 120, G + PX, 220):
            c.drawLine(x, 888, x, 962, cizgi("#ddd0b8", 4))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 975, G + PX, Y + PY), gecis("#7d869c", "#5d6579", 975, 1200))
        for x in range(-PX, G + PX, 185):
            kutu(c, x, 1042, 100, 15, 7, dolgu("#ffffff", 205))
        # çiçekli saksılar
        z = random.Random(77)
        for bx in (170, 1540):
            kutu(c, bx, 842, 220, 40, 10, dolgu("#b87a4b"))
            for _ in range(9):
                fx, fy = bx + z.uniform(16, 204), z.uniform(812, 838)
                k = z.choice(["#ff8fb2", "#ffd84a", "#ffffff", "#c9a7ff"])
                oval(c, fx, fy, 9, 9, dolgu(k))
                oval(c, fx, fy, 4, 4, dolgu("#ffb52e"))
        # dev direk solda: merkez karakterlere ve altyazıya açık kalır (güvenli bölge)
        oval(c, 300, 888, 105, 16, dolgu("#1d1838", 45))
        kutu(c, 242, 852, 116, 30, 10, dolgu("#454e6e"))
        kutu(c, 286, 690, 28, 170, 10, dolgu("#59637f"))

    def canli(self, c, t, v):
        c.save()
        c.translate(180, 140)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 11, 4, 50, 210)
        kuslar(c, t, 2, 130)
        _isik_kutu(c, 135, 140, 330, 560, t)
        for i, renk in enumerate(("#ff9ec4", "#8fd9ff")):
            x = 520 + 300 * math.sin(t * 0.7 + i * 2.1)
            y = 750 + 62 * math.sin(t * 1.3 + i * 1.7)
            kanat = 12 + 24 * abs(math.sin(t * 11 + i * 2))
            oval(c, x - kanat - 6, y, kanat, kanat * 0.72, dolgu(renk))
            oval(c, x + kanat + 6, y, kanat, kanat * 0.72, dolgu(renk))
            oval(c, x, y, 7, 15, dolgu(koyu(renk, 0.35)))


GOKKUSAGI = ["#ff5d6c", "#ff9f1c", "#ffd84a", "#3ecf6e", "#38b6ff", "#7d6cff", "#ff5da8", "#2fd4c4"]


def _gokkusagi(c, cx, cy, r):
    """Üst yarım gökkuşağı kemeri (kalın yaylar)."""
    for i, renk in enumerate(GOKKUSAGI[:6]):
        rr = r - i * 30
        if rr <= 20:
            break
        c.drawArc(skia.Rect.MakeLTRB(cx - rr, cy - rr, cx + rr, cy + rr), 180, 180, False, cizgi(renk, 26))


def _parilti(c, x, y, r, renk="#ffffff", a=220):
    c.save()
    c.translate(x, y)
    c.drawPath(yildiz_yolu(r, 0.3, 4), dolgu(renk, a))
    c.restore()


def _cilek(c, x, y, s=1.0):
    """Tek çilek: sivri uçlu kırmızı gövde + yeşil taç + çekirdekler + parlama noktası."""
    w, h = 16 * s, 21 * s
    p = skia.Path()
    p.moveTo(x - w, y - h * 0.5)
    p.cubicTo(x - w, y + h * 0.4, x - w * 0.45, y + h * 0.85, x, y + h)
    p.cubicTo(x + w * 0.45, y + h * 0.85, x + w, y + h * 0.4, x + w, y - h * 0.5)
    p.cubicTo(x + w * 0.45, y - h * 0.95, x - w * 0.45, y - h * 0.95, x - w, y - h * 0.5)
    p.close()
    c.drawPath(p, dolgu("#f23b4e"))
    tac = [(-13, -11), (-6, -23), (-2, -13), (3, -25), (7, -13), (13, -21), (11, -9), (-11, -9)]
    c.drawPath(cokgen(*[(x + dx * s, y + dy * s) for dx, dy in tac]), dolgu("#2f9e4f"))
    for dx, dy in ((-6, 1), (6, 3), (0, 10)):
        oval(c, x + dx * s, y + dy * s, 1.9 * s, 2.6 * s, dolgu("#ffe9ec", 180))
    oval(c, x - 6 * s, y - 3 * s, 3.2 * s, 5.5 * s, dolgu("#ffffff", 160))


class Cilek(Sahne):
    """Çilek bahçesi: sıra sıra çilek çalıları, kocaman sepet, kelebekler ve arı."""

    def arka(self, c):
        boyali(c, "#6ccbff", "#eaf9ff")
        c.drawPath(tepe([(0, 570), (430, 480), (900, 560), (1400, 475), (1920, 550)]), gecis("#c9f2bd", "#a8e69f", 430, 700))
        c.drawPath(tepe([(0, 700), (650, 660), (1300, 705), (1920, 670)]), gecis("#8edb84", "#74cc6e", 640, 820))
        for x, y, s in ((95, 710, 0.6), (1835, 715, 0.66)):
            agac(c, x, y, s, "#58c468")
        # toprak sıraları
        for y0, h, renk in ((792, 58, "#a97c50"), (898, 78, "#96693f"), (1012, 96, "#7f562e")):
            kutu(c, -50, y0, 2020, h, 20, dolgu(renk))
            kutu(c, -50, y0, 2020, 12, 6, dolgu(acik(renk, 0.25)))
        # çilek çalıları (sıra sıra)
        for si, (y, olcek, tohum) in enumerate(((822, 0.8, 7), (935, 1.05, 11), (1052, 1.35, 13))):
            z = random.Random(tohum)
            x = -30
            while x < G + 60:
                s = olcek * z.uniform(0.9, 1.12)
                for dx, dy, r in ((-46, -14, 44), (44, -16, 48), (0, -38, 52)):
                    oval(c, x + dx * s, y + dy * s, r * s, r * 0.82 * s, dolgu("#3fae5a" if (dx + dy) % 2 else "#359b4d"))
                for _ in range(6):
                    _cilek(c, x + z.uniform(-58, 58) * s, y + z.uniform(-48, 16) * s, s * z.uniform(0.8, 1.1))
                x += z.uniform(165, 205) * olcek
        cim(c, "#3f9e4d", 17, y0=700, y1=790, n=36, cicek=False)
        # kocaman sepet (sağ ön)
        c.drawArc(skia.Rect.MakeLTRB(1412, 692, 1632, 892), 180, 180, False, cizgi("#8a5a30", 17))
        c.drawPath(cokgen((1396, 858), (1648, 858), (1612, 1042), (1432, 1042)), dolgu("#c98d54"))
        for f in (0.22, 0.48, 0.74):
            yl = 858 + int(184 * f)
            xl, xr = 1396 + int(36 * f), 1648 - int(36 * f)
            c.drawLine(xl + 8, yl, xr - 8, yl, cizgi("#a8743f", 11))
        for fx in (1452, 1496, 1548, 1592):
            c.drawLine(fx, 866, fx - 14, 1032, cizgi("#b07f47", 8))
        oval(c, 1522, 860, 132, 20, dolgu("#7c5228"))
        kutu(c, 1380, 836, 284, 46, 20, dolgu("#a8743f"))
        for dx in (-84, -28, 28, 84):
            _cilek(c, 1522 + dx, 826, 1.5)

    def canli(self, c, t, v):
        c.save()
        c.translate(182, 178)
        c.scale(1.2 + 0.04 * v, 1.2 + 0.04 * v)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 23, 4)
        kuslar(c, t, 2, 150)
        for i, r in enumerate(("#c77dff", "#ff9f1c")):
            c.save()
            c.translate(360 + i * 1150 + 170 * math.sin(t * 0.45 + i * 2.1), 430 + 70 * math.sin(t * 1.25 + i * 1.3))
            c.scale(0.34, 0.34)
            nesne(c, "kelebek", t + i)
            c.restore()
        # arı: zikzak uçuş
        bx, by = 520 + 330 * math.sin(t * 0.5), 380 + 55 * math.sin(t * 1.9)
        oval(c, bx, by, 23, 16, dolgu("#ffc93c"))
        for dx in (-6, 6):
            c.drawLine(bx + dx, by - 13, bx + dx, by + 13, cizgi("#3a2d20", 7))
        oval(c, bx + 20, by - 2, 9, 9, dolgu("#3a2d20"))
        oval(c, bx - 2, by - 18, 15, 9, dolgu("#ffffff", 170))
        # sepetin üstündeki çilekler hafif hoplar
        for i, dx in enumerate((-56, 0, 56)):
            _cilek(c, 1522 + dx, 818 + 4 * math.sin(t * 2.2 + i * 1.4), 1.5)
        # parıltılar
        for i, (x, y) in enumerate(((250, 300), (880, 260), (1420, 330), (1700, 520), (620, 560), (1120, 620))):
            r = 12 + 7 * abs(math.sin(t * 2 + i * 1.7))
            _parilti(c, x, y, r, "#fff3b0", 200)


class Balon(Sahne):
    """Sayı balonları: gökyüzünde 1'den 10'a renkli balonlar salınır."""

    def arka(self, c):
        boyali(c, "#5db9ff", "#e3f7ff")
        _gokkusagi(c, 960, 640, 600)
        c.drawPath(tepe([(0, 620), (450, 540), (950, 625), (1450, 535), (1920, 610)]), gecis("#c9f2bd", "#a8e69f", 520, 720))
        c.drawPath(tepe([(0, 800), (620, 745), (1250, 805), (1920, 760)]), gecis("#8edb84", "#5cbb57", 720, 1080))
        for x, y, s in ((120, 790, 0.62), (1810, 800, 0.7)):
            agac(c, x, y, s, "#58c468")
        cim(c, "#43a552", 19, y0=830, n=46)

    def canli(self, c, t, v):
        c.save()
        c.translate(1745, 168)
        c.scale(1.25 + 0.04 * v, 1.25 + 0.04 * v)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 31, 5)
        kuslar(c, t, 3, 180)
        for i in range(10):
            renk = GOKKUSAGI[i % len(GOKKUSAGI)]
            x = 150 + i * 182 + 12 * math.sin(t * 0.9 + i * 0.8)
            y = 435 + (i % 3) * 58 + 16 * math.sin(t * 1.5 + i * 1.35)
            # ip (dalgalı)
            p = skia.Path()
            p.moveTo(x, y + 70)
            for k in range(1, 5):
                p.lineTo(x + 9 * math.sin(t * 2 + i + k * 1.4), y + 70 + k * 22)
            c.drawPath(p, cizgi("#5a4a3a", 4, 190))
            c.drawPath(cokgen((x - 11, y + 62), (x + 11, y + 62), (x, y + 78)), dolgu(koyu(renk, 0.3)))
            oval(c, x, y, 58, 72, dolgu(renk))
            oval(c, x - 20, y - 26, 16, 24, dolgu("#ffffff", 115))
            yazi(c, str(i + 1), x, y + 22, 60, "#ffffff", "#2b2140", 5)
        for i, (x, y) in enumerate(((300, 250), (960, 200), (1620, 300))):
            _parilti(c, x, y, 13 + 6 * abs(math.sin(t * 2.2 + i)), "#ffffff", 190)


class Tren(Sahne):
    """Sayı treni: istasyonda meyve taşıyan renkli vagonlar, dönen tekerlekler, buhar."""

    def arka(self, c):
        boyali(c, "#6ccbff", "#eaf9ff")
        c.drawPath(tepe([(0, 600), (500, 520), (1000, 600), (1500, 520), (1920, 590)]), gecis("#b5ecb0", "#9ce09b", 500, 760))
        c.drawPath(tepe([(0, 760), (700, 720), (1400, 765), (1920, 730)]), gecis("#7ed37a", "#5cbb57", 700, 900))
        for x, y, s in ((140, 780, 0.55), (1780, 770, 0.5)):
            agac(c, x, y, s, "#58c468")
        # tabela: 1 2 3
        kutu(c, 108, 468, 20, 330, 9, dolgu("#6b7280"))
        kutu(c, 52, 372, 310, 112, 24, dolgu("#2b3a67"))
        yazi(c, "1 2 3", 207, 452, 58, "#ffffff", "#1c2745", 4)
        # peron + raylar
        kutu(c, -50, 880, 2020, 228, 0, dolgu("#ccd4dc"))
        kutu(c, -50, 880, 2020, 18, 8, dolgu("#eef2f5"))
        for x in range(-30, 1980, 92):
            kutu(c, x, 992, 54, 24, 6, dolgu("#7a5230"))
        c.drawLine(-50, 988, 1970, 988, cizgi("#8a93a0", 10))
        c.drawLine(-50, 1020, 1970, 1020, cizgi("#8a93a0", 10))
        # sinyal
        kutu(c, 1752, 560, 18, 330, 8, dolgu("#6b7280"))
        kutu(c, 1716, 468, 88, 216, 20, dolgu("#374151"))
        for y, renk in ((516, "#ff5d6c"), (568, "#ffb52e"), (620, "#3fe07a")):
            oval(c, 1760, y, 21, 21, dolgu(koyu(renk, 0.45)))

    def canli(self, c, t, v):
        c.save()
        c.translate(1810, 158)
        c.scale(1.1 + 0.04 * v, 1.1 + 0.04 * v)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 41, 4)

        def tekerlek(x, y, r):
            oval(c, x, y, r, r, dolgu("#333a45"))
            c.save()
            c.translate(x, y)
            c.rotate(math.degrees(t * 1.8) % 360)
            for a in (0, 120, 240):
                q = math.radians(a)
                c.drawLine(0, 0, (r - 5) * math.cos(q), (r - 5) * math.sin(q), cizgi("#e5e9ee", 8))
            c.restore()
            oval(c, x, y, r * 0.34, r * 0.34, dolgu("#9aa5b1"))

        c.save()
        c.translate(0, 2.5 * math.sin(t * 7))
        # vagonlar (meyve yüküyle)
        for wi, (vx, renk) in enumerate(((724, "#3ecf6e"), (1084, "#ff9f1c"), (1444, "#38b6ff"))):
            kutu(c, vx, 788, 308, 142, 16, dolgu(renk))
            kutu(c, vx, 788, 308, 26, 12, dolgu(koyu(renk, 0.22)))
            for fi in range(4):
                fx = vx + 48 + fi * 72
                meyve = ("#f23b4e", "#ff9f1c", "#ffd84a", "#c77dff")[fi % 4]
                oval(c, fx, 772, 27, 27, dolgu(meyve))
                oval(c, fx - 8, 762, 8, 6, dolgu("#ffffff", 130))
            tekerlek(vx + 62, 960, 29)
            tekerlek(vx + 246, 960, 29)
        # lokomotif
        kutu(c, 250, 690, 152, 240, 16, dolgu("#2f7fd0"))
        kutu(c, 232, 664, 188, 36, 15, dolgu("#245f9e"))
        kutu(c, 274, 716, 86, 82, 12, dolgu("#bfe8ff"))
        kutu(c, 298, 798, 340, 122, 42, dolgu("#e8483f"))
        oval(c, 638, 859, 36, 61, dolgu("#c9362e"))
        kutu(c, 298, 876, 340, 18, 9, dolgu("#ffd84a"))
        c.drawPath(cokgen((556, 802), (602, 802), (614, 718), (544, 718)), dolgu("#374151"))
        kutu(c, 536, 696, 86, 28, 11, dolgu("#374151"))
        oval(c, 432, 792, 44, 34, dolgu("#ffd84a"))
        c.drawPath(cokgen((634, 918), (706, 986), (634, 986)), dolgu("#ffb02e"))
        for wx in (332, 474, 616):
            tekerlek(wx, 958, 35)
        c.restore()
        # buhar pufları
        for i in range(4):
            p = (t * 0.55 + i * 0.27) % 1
            oval(c, 585 + 36 * p, 678 - 175 * p, 15 + 42 * p, 13 + 34 * p, dolgu("#ffffff", int(185 * (1 - p))))
        # sinyal yeşili yanıp söner
        a = 255 if math.sin(t * 2.2) > 0 else 80
        oval(c, 1760, 620, 21, 21, dolgu("#3fe07a", a))


class Gokkusagi(Sahne):
    """Gökkuşağı basamakları: 1'den 10'a renkli merdiven, konfetiler ve parıltılar."""

    def arka(self, c):
        boyali(c, "#8fdcff", "#ffe9f8")
        _gokkusagi(c, 960, 780, 720)
        c.drawPath(tepe([(0, 890), (520, 838), (1120, 892), (1920, 852)]), gecis("#b5ecb0", "#8edb84", 810, 1080))
        for x, y, s in ((120, 920, 1.9), (1820, 940, 2.1), (980, 1005, 1.5)):
            c.save()
            c.translate(x, y)
            c.scale(s, s)
            _bulut(c, 0.0, "#ffffff")
            c.restore()
        # 1'den 10'a basamaklar
        for i in range(10):
            x, top, renk = 150 + i * 168, 952 - i * 54, GOKKUSAGI[i % len(GOKKUSAGI)]
            kutu(c, x, top, 164, 1080 - top + 40, 14, dolgu(renk))
            kutu(c, x, top, 164, 22, 10, dolgu(acik(renk, 0.38)))
            yazi(c, str(i + 1), x + 82, top + 62, 46, "#ffffff", "#2b2140", 4)
        cim(c, "#43a552", 23, y0=950, n=30)

    def canli(self, c, t, v):
        c.save()
        c.translate(1745, 155)
        c.scale(1.15 + 0.04 * v, 1.15 + 0.04 * v)
        _gunes(c, t)
        c.restore()
        bulutlar(c, t, 53, 4, y0=60, y1=230)
        kuslar(c, t, 2, 200)
        # düşen konfetiler
        for i in range(26):
            x = (i * 211 + 40) % 1920
            y = (i * 137 + t * 75) % 640 + 30
            oval(c, x + 8 * math.sin(t * 2 + i), y, 7, 10, dolgu(GOKKUSAGI[i % len(GOKKUSAGI)], 215))
        # basamak üstlerinde parıltılar
        for i in range(10):
            x, top = 150 + i * 168 + 82, 952 - i * 54
            r = 12 + 6 * abs(math.sin(t * 3 + i * 1.7))
            _parilti(c, x, top - 36, r, "#ffffff", 200)

class Yagmurlu(Sahne):
    """Yağmurlu gün: gri bulutlar, ıslak zemin ve düşen yağmur çizgileri."""
    def arka(self, c):
        boyali(c, "#718a9e", "#d7e3ea")
        c.drawPath(tepe([(0, 610), (420, 540), (900, 620), (1420, 530), (1920, 600)]), gecis("#7893a0", "#5f7d89", 520, 780))
        for x, y, s in ((130, 790, 1.1), (420, 750, 0.8), (1570, 770, 0.9), (1810, 800, 1.2)):
            agac(c, x, y, s, "#426f62")
        c.drawPath(tepe([(0, 800), (600, 760), (1240, 810), (1920, 770)]), gecis("#667f83", "#4f686e", 760, 1080))
        cim(c, "#527b68", 41, cicek=False)
        for x, y, r in ((310, 940, 110), (960, 1000, 150), (1590, 930, 120)):
            oval(c, x, y, r, 22, dolgu("#a9c7d2", 150))
            oval(c, x, y - 3, r * 0.65, 10, dolgu("#d7edf2", 120))

    def canli(self, c, t, v):
        bulutlar(c, t, 73, 7, y0=60, y1=270, renk="#667785")
        z = random.Random(74)
        for i in range(95):
            x = (z.uniform(0, G) + t * 95) % (G + 180) - 90
            y = (z.uniform(0, Y) + t * z.uniform(420, 650)) % (Y + 100) - 50
            c.drawLine(x, y, x - 16, y + 48, cizgi("#d9efff", 4, 175))


# ---------------------------------------------------------------- yılbaşı / kış özel
KAR_RENK = ("#ffffff", "#eaf4ff", "#dbe9fb")


def kar_yag(c, t, tohum=5, n=110, hiz=1.0):
    """Sahnenin önünde yavaşça yağan kar taneleri."""
    z = random.Random(tohum)
    for i in range(n):
        h, r = z.uniform(70, 180), z.uniform(3, 8)
        x = (z.uniform(0, G) + 34 * math.sin(t * 0.7 + i)) % G
        y = (z.uniform(0, Y) + t * h * hiz) % (Y + 40) - 20
        oval(c, x, y, r, r, dolgu(KAR_RENK[i % 3], 225))


def karli_cam(c, x, y, s=1.0):
    """Karla kaplı çam ağacı."""
    kutu(c, x - 9 * s, y - 26 * s, 18 * s, 30 * s, 5 * s, dolgu("#8a5a34"))
    for i in range(3):
        q, yy = (86 - i * 24) * s, y - (16 + i * 54) * s
        c.drawPath(cokgen((x - q, yy), (x, yy - 96 * s), (x + q, yy)), yuvarlat("#2f8f5b", 13 * s))
        c.drawPath(cokgen((x - q * 0.46, yy - 36 * s), (x, yy - 94 * s), (x + q * 0.46, yy - 36 * s)),
                   yuvarlat("#ffffff", 12 * s))


def karli_ev(c, x, y, s=1.0, lamba=True):
    """Çatısı karlı, pencereleri sıcak ışıklı küçük ev."""
    kutu(c, x - 74 * s, y - 96 * s, 148 * s, 96 * s, 10 * s, dolgu("#f3d9b5"))
    c.drawPath(cokgen((x - 94 * s, y - 90 * s), (x, y - 176 * s), (x + 94 * s, y - 90 * s)),
               yuvarlat("#c25b4a", 13 * s))
    c.drawPath(cokgen((x - 72 * s, y - 100 * s), (x, y - 168 * s), (x + 72 * s, y - 100 * s)),
               yuvarlat("#ffffff", 11 * s))
    kutu(c, x - 20 * s, y - 62 * s, 40 * s, 62 * s, 6 * s, dolgu("#a5703f"))
    for dx in (-56, 34):
        kutu(c, x + dx * s, y - 80 * s, 32 * s, 32 * s, 7 * s, dolgu("#ffe9a8" if lamba else "#cfe0f2"))
    kutu(c, x - 4 * s, y - 196 * s, 8 * s, 26 * s, 3 * s, dolgu("#a5703f"))
    oval(c, x, y - 200 * s, 9 * s, 9 * s, dolgu("#ffffff", 120))


def isik_zinciri(c, x0, y0, x1, y1, t, n=14, faz=0.0):
    """İki nokta arasında sarkan renkli ışık zinciri."""
    renk = ("#ff5d6c", "#ffd84a", "#7fc8ff", "#7ee0a6", "#ff9ec4")
    for i in range(n + 1):
        q = i / n
        x = x0 + (x1 - x0) * q
        y = y0 + (y1 - y0) * q + 46 * math.sin(math.pi * q)
        oval(c, x, y, 10, 10, dolgu(renk[i % 5]))
        p = 0.5 + 0.5 * math.sin(t * 3.4 + i * 1.3 + faz)
        oval(c, x, y, 26 * p + 12, 26 * p + 12, isik(renk[i % 5], renk[i % 5], x, y, 30 * p + 14, int(90 * p), 0))


class Yilbasi(Sahne):
    """Karlı meydan: ortada süslü çam, hediyeler, kardan adam, sıcak evler."""

    def arka(self, c):
        boyali(c, "#9ed2f7", "#f2f9ff")
        c.drawPath(tepe([(0, 560), (420, 470), (900, 590), (1420, 460), (1920, 570)]),
                   gecis("#dcebfb", "#c9def5", 460, 780))
        for x, y, s in ((130, 700, 0.52), (300, 690, 0.42), (1640, 700, 0.48), (1830, 710, 0.6)):
            karli_cam(c, x, y, s)
        karli_ev(c, 250, 806, 0.7)
        karli_ev(c, 1700, 810, 0.78)
        c.drawPath(tepe([(0, 800), (620, 772), (1280, 806), (1920, 776)]), gecis("#ffffff", "#e2eefb", 772, 1080))
        oval(c, 960, 908, 640, 86, dolgu("#eaf4ff", 170))
        c.save()
        c.translate(960, 832)
        c.scale(1.8, 1.8)
        nesne(c, "yilbasi_agaci", 0)
        c.restore()
        for x, y, s in ((646, 906, 0.5), (1258, 912, 0.46), (760, 924, 0.34)):
            c.save()
            c.translate(x, y)
            c.scale(s, s)
            nesne(c, "hediye", 0)
            c.restore()
        c.save()
        c.translate(1460, 902)
        c.scale(0.82, 0.82)
        nesne(c, "kardanadam", 0)
        c.restore()

    def canli(self, c, t, v):
        kar_yag(c, t, 11, 100, 1.0)
        isik_zinciri(c, -60, 300, 1980, 300, t, 20)
        z = random.Random(12)
        for i in range(12):
            x, y = 960 + z.uniform(-190, 190), 832 + z.uniform(-300, -40)
            p = 0.5 + 0.5 * math.sin(t * 3 + i * 1.7)
            oval(c, x, y, 10 * p + 6, 10 * p + 6, isik("#fff6c4", "#fff6c4", x, y, 34 * p + 16, int(120 * p), 0))


class YilbasiGokyuzu(Sahne):
    """Yılbaşı gecesi: yıldızlı gökyüzü, ay, havai fişek, karlı köy."""

    def arka(self, c):
        c.drawPaint(gecis("#12224a", "#3f5f9e", 0, 900))
        z = random.Random(21)
        for _ in range(160):
            x, y, r = z.uniform(0, G), z.uniform(0, 640), z.uniform(1.4, 4.0)
            oval(c, x, y, r, r, dolgu("#ffffff", int(110 + 130 * z.random())))
        oval(c, 1610, 190, 96, 96, isik("#fffdf0", "#ffe9a8", 1610, 190, 130))
        for x, y, r in ((1580, 166, 15, ), (1640, 208, 11), (1620, 158, 8)):
            oval(c, x, y, r, r, dolgu("#f3dd95", 120))
        c.drawPath(tepe([(0, 640), (420, 556), (900, 660), (1400, 540), (1920, 640)]),
                   gecis("#1d2b52", "#28406e", 540, 830))
        karli_ev(c, 250, 812, 0.66)
        karli_ev(c, 1690, 816, 0.7)
        for x, y, s in ((500, 800, 0.42), (1400, 800, 0.4), (760, 792, 0.3), (1180, 794, 0.32)):
            karli_cam(c, x, y, s)
        c.drawPath(tepe([(0, 812), (640, 782), (1300, 814), (1920, 784)]), gecis("#eaf3ff", "#cddcf2", 782, 1080))
        c.save()
        c.translate(960, 850)
        c.scale(1.6, 1.6)
        nesne(c, "yilbasi_agaci", 0)
        c.restore()

    def canli(self, c, t, v):
        renk = ("#ffd84a", "#7fc8ff", "#ff9ec4", "#7ee0a6")
        for k in range(3):
            faz = (t * 0.4 + k * 0.34) % 1
            cx, cy = 420 + k * 540, 300 - 30 * k
            if faz < 0.74:
                q = faz / 0.74
                r = 34 + 200 * q
                for i in range(16):
                    a = i * math.pi / 8 + k
                    x, y = cx + r * math.cos(a), cy + r * math.sin(a) + 70 * q * q
                    rr = 7 * (1 - q) + 1
                    oval(c, x, y, rr, rr, dolgu(renk[(i + k) % 4], int(230 * (1 - q))))
                oval(c, cx, cy, 22 * (1 - q) + 4, 22 * (1 - q) + 4, isik("#fffbe0", "#fffbe0", cx, cy, 90, int(180 * (1 - q)), 0))
        kar_yag(c, t, 22, 90, 0.9)
        isik_zinciri(c, 700, 610, 1220, 610, t, 8, 1.6)


class NoelAtolyesi(Sahne):
    """Noel Baba'nın atölyesi: raflarda hediyeler, tezgahta kızak, sıcak ışık."""

    def arka(self, c):
        c.drawPaint(gecis("#8a4a2f", "#5a2e20", 0, 880))
        for x in range(-40, 1960, 118):
            c.drawLine(x, 0, x, 862, cizgi("#7a4029", 6))
        c.drawRect(skia.Rect.MakeLTRB(-PX, 862, G + PX, Y + PY), dolgu("#a5703f"))
        for x in range(-40, 1980, 150):
            c.drawLine(x, 862, x + 40, Y + PY, cizgi("#8a5a34", 4))
        kutu(c, 1210, 140, 500, 350, 18, dolgu("#8a5a34"))
        c.drawRect(skia.Rect.MakeLTRB(1232, 162, 1688, 468), gecis("#8fc9f5", "#eaf5ff", 162, 468))
        z = random.Random(31)
        for _ in range(46):
            oval(c, 1232 + z.uniform(0, 450), 162 + z.uniform(0, 300), z.uniform(2, 5.4), z.uniform(2, 5.4),
                 dolgu("#ffffff", 210))
        karli_cam(c, 1330, 400, 0.2)
        kutu(c, 1440, 162, 20, 306, 7, dolgu("#8a5a34"))
        kutu(c, 1232, 300, 456, 18, 7, dolgu("#8a5a34"))
        for ry in (300, 470):
            kutu(c, 70, ry, 560, 22, 8, dolgu("#8a5a34"))
            for dx, sc in ((70, 0.4), (250, 0.34), (400, 0.46), (520, 0.3)):
                c.save()
                c.translate(120 + dx, ry - 4)
                c.scale(sc, sc)
                nesne(c, "hediye", 0)
                c.restore()
        kutu(c, 620, 650, 740, 40, 10, dolgu("#c98d5a"))
        for x in (690, 1290):
            kutu(c, x, 690, 34, 180, 8, dolgu("#a5703f"))
        c.save()
        c.translate(900, 648)
        c.scale(0.5, 0.5)
        nesne(c, "kizak", 0)
        c.restore()
        c.save()
        c.translate(290, 872)
        c.scale(1.15, 1.15)
        nesne(c, "yilbasi_agaci", 0)
        c.restore()
        c.drawLine(1740, 0, 1740, 120, cizgi("#3a3350", 7))
        c.drawPath(cokgen((1690, 120), (1790, 120), (1762, 190), (1718, 190)), yuvarlat("#ffd84a", 8))

    def canli(self, c, t, v):
        oval(c, 1740, 210, 120, 96, isik("#fff3b0", "#fff3b0", 1740, 170, 130, 90, 0))
        z = random.Random(33)
        for i in range(34):
            h = z.uniform(60, 120)
            x = 1232 + z.uniform(0, 450) + 12 * math.sin(t * 0.8 + i)
            y = 162 + (z.uniform(0, 306) + t * h) % 306
            oval(c, x, y, 3.6, 3.6, dolgu("#ffffff", 220))


class Kutlama(Sahne):
    """Kutlama odası: bayrak zinciri, balonlar, konfeti, masada pasta ve hediyeler."""

    RENK = ("#ff5d6c", "#ffd84a", "#7fc8ff", "#7ee0a6", "#b99bff", "#ff9ec4")

    def arka(self, c):
        boyali(c, "#ffe6cd", "#fff7ec")
        c.drawRect(skia.Rect.MakeLTRB(-PX, 790, G + PX, Y + PY), gecis("#f3c692", "#dda469", 790, 1080))
        for sira, y0 in ((0, 90), (1, 232)):
            for i in range(-2, 24):
                x = i * 92
                c.drawPath(cokgen((x, y0), (x + 74, y0), (x + 37, y0 + 64)), dolgu(self.RENK[(i + sira * 2) % 6]))
                c.drawLine(x, y0, x + 74, y0, cizgi("#fff7ec", 4))
        for x, y, r, k in ((160, 470, 56, "#ff5d6c"), (1780, 500, 48, "#7fc8ff"),
                           (420, 396, 40, "#ffd84a"), (1520, 424, 42, "#7ee0a6"), (960, 360, 34, "#b99bff")):
            p_ip = skia.Path()
            p_ip.moveTo(x, y + r * 1.05)
            p_ip.cubicTo(x + 26, y + r + 60, x - 22, y + r + 110, x + 8, y + r + 168)
            c.drawPath(p_ip, cizgi("#c9a7ff", 4))
            oval(c, x, y, r, r * 1.1, gecis(acik(k, 0.35), k, y - r, y + r))
            oval(c, x - r * 0.3, y - r * 0.35, r * 0.22, r * 0.26, dolgu("#ffffff", 200))
        kutu(c, 470, 700, 980, 44, 14, dolgu("#fff1e0"))
        kutu(c, 520, 744, 40, 150, 10, dolgu("#c98d5a"))
        kutu(c, 1380, 744, 40, 150, 10, dolgu("#c98d5a"))
        c.save()
        c.translate(880, 700)
        c.scale(0.9, 0.9)
        nesne(c, "pasta", 0)
        c.restore()
        for x, sc in ((560, 0.34), (1420, 0.38)):
            c.save()
            c.translate(x, 700)
            c.scale(sc, sc)
            nesne(c, "hediye", 0)
            c.restore()
        c.save()
        c.translate(1660, 900)
        c.scale(1.25, 1.25)
        nesne(c, "yilbasi_agaci", 0)
        c.restore()

    def canli(self, c, t, v):
        z = random.Random(44)
        for i in range(90):
            x = (z.uniform(0, G) + 46 * math.sin(t * 1.1 + i)) % G
            y = (z.uniform(0, 820) + t * z.uniform(90, 210)) % 860
            c.save()
            c.translate(x, y)
            c.rotate(t * 90 + i * 30)
            kutu(c, -7, -4, 14, 8, 2, dolgu(self.RENK[i % 6], 235))
            c.restore()
        isik_zinciri(c, -60, 60, 1980, 60, t, 20, 0.7)


class KarliOrman(Sahne):
    """Karlı çam ormanı: güneşli kış günü, kızak izleri, kardan adam."""

    def arka(self, c):
        boyali(c, "#a9d9fb", "#f6fbff")
        # Kış kilidi: sıcak yaz güneşi değil, yüksekte soluk bir kış güneşi
        oval(c, 1620, 176, 74, 74, isik("#ffffff", "#e6f1ff", 1620, 176, 160))
        c.drawPath(tepe([(0, 580), (380, 500), (860, 600), (1360, 500), (1920, 588)]),
                   gecis("#e6f2ff", "#cfe2f7", 500, 800))
        for x, y, s in ((70, 880, 2.1), (300, 860, 1.5), (1720, 872, 2.2), (1900, 850, 1.6),
                        (520, 838, 1.0), (1450, 840, 1.05), (960, 826, 0.75), (1250, 822, 0.7)):
            karli_cam(c, x, y, s)
        c.drawPath(tepe([(0, 806), (600, 778), (1260, 812), (1920, 782)]), gecis("#ffffff", "#e6f1fd", 778, 1080))
        p = skia.Path()
        p.moveTo(120, 1080)
        p.cubicTo(520, 980, 1180, 940, 1860, 1010)
        c.drawPath(p, cizgi("#dbeaf9", 26))
        for i in range(7):
            oval(c, 640 + i * 88, 968 - i * 6, 13, 7, dolgu("#dbeaf9", 220))
        c.save()
        c.translate(1290, 916)
        c.scale(1.25, 1.25)
        nesne(c, "kardanadam", 0)
        c.restore()
        c.save()
        c.translate(470, 930)
        c.scale(0.62, 0.62)
        nesne(c, "kizak", 0)
        c.restore()
        for x, y, r in ((700, 992, 26), (760, 1012, 18), (1060, 1000, 22), (1520, 1018, 20)):
            c.save()
            c.translate(x, y)
            c.scale(r / 78, r / 78)
            nesne(c, "kartopu", 0)
            c.restore()

    def canli(self, c, t, v):
        kar_yag(c, t, 55, 70, 0.8)
        bulutlar(c, t, 57, 4, y0=80, y1=250)


SAHNELER = {"cayir": Cayir, "oda": Oda, "banyo": Banyo, "bahce": Bahce, "gece": Gece, "ciftlik": Ciftlik, "deniz": Deniz,
            "sehir": Sehir, "kis": Kis, "disko": Disko, "uzay": Uzay,
            "oyuncak": Oyuncak, "mutfak": Mutfak, "orman": Orman, "sinif": Sinif,
            "park": Park, "klinik": Klinik, "araba": Araba, "kutuphane": Kutuphane, "piknik": Piknik,
            "sonbahar": Sonbahar, "sera": Sera, "lamba": Lamba, "mikrop": Mikrop, "geri": Geri,
            "polis": Polis, "kamp": Kamp, "pazar": Pazar,
            "kavsak": Kavsak, "yaya": Yaya, "trafik": Trafik, "yol": Yol, "otopark": Otopark,
            "cilek": Cilek, "balon": Balon, "tren": Tren, "gokkusagi": Gokkusagi,
            # Yılbaşı / kış özel sahneleri (32-yilbasi-sarkisi).
            # Adlar Q5 gündüz yasağındaki sözcükleri içermez: tema ne olursa olsun seçilebilirler.
            "yilbasi": Yilbasi, "yilbasi_gokyuzu": YilbasiGokyuzu, "noel_atolyesi": NoelAtolyesi,
            "kutlama": Kutlama, "karli_orman": KarliOrman,
            # Semantic-lock adları: mevcut sahnelerin kalıcı renderer karşılıkları.
            "winter_snow": Kis, "autumn_leaves": Sonbahar, "rainy_day": Yagmurlu,
            "spring_flower": Bahce, "summer_sun": Cayir}
_bellek = {}


_bulanik = {}


def bulanik(ad):
    """Sahnenin yakın planlarda arkada duran, küçük ve bulanık hâli."""
    if ad not in _bulanik:
        s = skia.Surface((G + 2 * PX) // 4, (Y + 2 * PY) // 4)
        c = s.getCanvas()
        c.scale(0.25, 0.25)
        c.translate(PX, PY)
        sahne(ad).ciz(c, 0.0, 0.0)
        net, s = s.makeImageSnapshot(), skia.Surface(s.width(), s.height())
        s.getCanvas().drawImage(net, 0, 0, skia.SamplingOptions(), skia.Paint(ImageFilter=skia.ImageFilters.Blur(6, 6, skia.TileMode.kClamp)))
        _bulanik[ad] = s.makeImageSnapshot()
    return _bulanik[ad]


def sahne(ad):
    if ad not in _bellek:
        if len(_bellek) >= 3:
            _bellek.pop(next(iter(_bellek)))
        _bellek[ad] = SAHNELER[ad]()
    return _bellek[ad]
