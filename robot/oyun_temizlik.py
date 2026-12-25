"""Temizlik oyunları: el yıkamanın her adımı, diş fırçalama, köpük, mikroplar."""
import math

import skia

from .canlandir import (aktor, buyutec, cs, dusunce, el_rengi, esnek, fon, isiltilar, kabarcik, kalpler, kamera, kopuk, koy, lekeler, oyun, pati, pi, sn, su,
                        ucusan, yerel, vsec, yumusak)
from .cizim import (RENK_HEX, KARAKTERLER, Poz, acik, cizgi, dolgu, gecis, isik, karakter_ciz, karistir, kollari_ciz, koyu, kutu, mikrop, nesne, oval, yazi)
from .sahneler import sahne

MIKROP_RENK = ["#6fd36b", "#b57bff", "#ff9f5a", "#5bc8e8", "#ff7fb8"]


def mikrop_koy(c, x, y, s, t, i=0, korku=False, aci=0.0):
    if s <= 0.01:
        return
    c.save()
    c.translate(x, y)
    c.rotate(aci)
    c.scale(s, s)
    mikrop(MIKROP_RENK[i % 5])(c, t + i, korku=korku)
    c.restore()


def musluk_ciz(c, x, y, acik=0.0, ayna=False):
    """Ağzı (x,y) noktasında olan büyük musluk; gövdesi sağdadır (ayna=True ise solda)."""
    if ayna:
        c.save()
        c.translate(2 * x, 0)
        c.scale(-1, 1)
        musluk_ciz(c, x, y, acik, False)
        c.restore()
        return
    p = skia.Path()
    p.moveTo(x + 300, y + 230)
    p.lineTo(x + 300, y - 40)
    p.cubicTo(x + 300, y - 200, x, y - 210, x, y - 22)
    c.drawPath(p, cizgi("#7f93ad", 66))
    c.drawPath(p, cizgi("#b9c9dc", 50))
    c.drawPath(p, cizgi("#eaf2fa", 13))
    kutu(c, x - 42, y - 34, 84, 36, 12, dolgu("#8fa3bd"))
    kutu(c, x + 236, y + 170, 128, 74, 22, gecis("#c6d4e4", "#8fa3bd", y + 170, y + 244))
    c.save()
    c.translate(x + 300, y + 60)
    c.rotate(90 * acik)
    for _ in range(2):
        kutu(c, -84, -17, 168, 34, 17, dolgu("#5fa9f0"))
        c.rotate(90)
    oval(c, 0, 0, 30, 30, dolgu("#ffffff"))
    c.restore()


def lavabo_on(c, dolu=0.0, t=0.0):
    """Öne konan lavabo; ağzı (960,800) çevresinde."""
    kutu(c, 330, 800, 1260, 520, 120, gecis("#dff0fb", "#b7d5ea", 800, 1080))
    oval(c, 960, 800, 650, 100, dolgu("#ffffff"))
    oval(c, 960, 806, 590, 78, gecis("#c3dff1", "#eaf6fd", 728, 884))
    if dolu > 0:
        oval(c, 960, 826, 520, 50, dolgu("#8fd6fb", int(190 * dolu)))
        for i in range(3):
            q = (t * 0.9 + i / 3) % 1
            oval(c, 960, 826, 90 + 400 * q, 10 + 38 * q, cizgi("#ffffff", 5, int(200 * (1 - q) * dolu)))


def _lavabo_plani(a, sol, sag, dolu=0.0, **k):
    # Varyant: arkadaşın yeri/ölçeği ve zemin tonu bölümden bölüme değişir; aynı lavabo sahnesi birebir tekrarlanmaz.
    x, y, s = 800, 1010, vsec(a, (1.25, 1.16, 1.32, 1.20))
    fon(a, "banyo", vsec(a, ("#ffffff", "#ffeef7", "#eaf6ff", "#fff6e0")), 30)
    if a.es:
        solda = a.varyant % 2 == 0
        aktor(a, a.dost(a.tek), 330 if solda else 1590, 905, 0.86, soyle=False, yon=0.8 if solda else -0.8, goz="mutlu" if a.u > 0.6 else "acik")
    p = aktor(a, a.bas, x, y, s, yon=0.55, bas=5, yat=0, ezil=0, tut=yerel(x, y, s, sol, sag), **k)
    lavabo_on(a.c, dolu, a.t)
    return p, (x, y, s)


@oyun("musluk", "karakter lavaboda musluğu açar, su akar, ellerini ıslatır")
def musluk(a):
    c = a.c
    kamera(a, 960, 560, 1.0, 1.10)
    o = yumusak((a.y - 0.35) / 0.5)
    ak = yumusak((a.y - 0.75) / 0.3)
    q = yumusak((a.y - 1.2) / 0.5)                          # eller suya girer
    d = 14 * sn(a.t * 9) * q
    sol, sag = (760 + 180 * q + d, 780 - 24 * q), (1290 - 230 * q - d, 690 + 62 * q)
    p, yer = _lavabo_plani(a, sol, sag, ak, goz="mutlu" if q > 0.9 else "acik")
    musluk_ciz(c, 1000, 600, o, a.varyant % 2 == 1)
    su(c, 1000, 604, 604 + (226 - 76 * (q > 0.6)) * ak, 50, a.t)
    kollari_ciz(c, a.bas, *yer, p)
    if q > 0.6:
        su(c, 1000, 604, 740, 44, a.t)
    c.restore()


@oyun("sabunla", "karakter lavaboda sabunu alıp ellerini köpürtür, kafasına köpük konar")
def sabunla(a):
    c = a.c
    kamera(a, 940, 580, 1.04, 1.16)
    w, x, y = a.t * 8.5, 985, 716
    al = yumusak(a.y / 0.45)
    p, yer = _lavabo_plani(a, (x - 48 + 22 * sn(w), y + 14 * cs(w)), (x + 48 - 22 * sn(w), y - 10 * cs(w)), goz="mutlu" if a.u > 0.35 else "acik")
    musluk_ciz(c, 1130, 590, 0.0, a.varyant % 2 == 1)
    kopuk(c, x, y + 30, 60 + 60 * a.u, a.t, 0.4 + 0.6 * a.u, 3)
    kollari_ciz(c, a.bas, *yer, p)
    koy(c, "sabun", x + 10 * sn(w), y - 6 + 160 * (1 - al), 0.62 * al, a.t, 14 * sn(w), False)
    kopuk(c, x, y + 26, 40 + 62 * a.u, a.t, 0.25 + 0.6 * a.u, 8, 12)
    ucusan(c, a.t, x, y - 20, 190, 560, int(4 + 16 * a.u), 6)
    if a.u > 0.55:
        kopuk(c, 806, 340, 62 * esnek((a.u - 0.55) / 0.2), a.t, 1, 11, 10)
    c.restore()


def _yakin(a, sahne_="banyo", renk=None):
    """Bulanık zemin. renk verilirse her adımın zemini ayrı renkte olur, büyük yumuşak daireler yükselir."""
    kamera(a, 960, 520, 1.0, 1.08)
    # Renk verilmezse bölümün varyant tonu basar: yakın planlar her videoda aynı renkte çıkmaz.
    fon(a, sahne_, renk or vsec(a, ("#e9fbff", "#ffeef7", "#fff3d9", "#eef7ff")), 205 if renk else 96)
    if renk:
        for i in range(9):
            r = 60 + 34 * (i * 5 % 4)
            y = 1180 - (a.t * (46 + 9 * (i % 3)) + i * 157) % 1380
            oval(a.c, 130 + i * 208 + 26 * sn(a.t * 0.7 + i), y, r, r, dolgu("#ffffff", 74))


@oyun("avuc", "yakın plan: iki avuç köpükle birbirine sürtülür")
def avuc(a):
    c = a.c
    _yakin(a)
    q = 62 * sn(a.t * 7.5)
    pati(c, 800 - q * 0.6, 620 + q * 0.5, 44, a.bas, 1.18)
    kopuk(c, 950, 540, 190, a.t, 0.5 + 0.5 * a.u, 5, 22)
    pati(c, 1120 + q * 0.6, 600 - q * 0.6, -44, a.bas, 1.18, arka=True)
    for i, (x, y) in enumerate(((760, 420), (1180, 400), (960, 700), (1230, 640), (700, 640))):
        kopuk(c, x + q * 0.3 * (-1) ** i, y, 44 + 46 * a.u, a.t, 0.8, 20 + i, 9)
    ucusan(c, a.t, 960, 640, 520, 700, 18, 7)
    c.restore()


@oyun("parmak", "yakın plan: parmak araları köpükle ovulur")
def parmak(a):
    c = a.c
    _yakin(a, renk="#ffc4e0")
    q = 58 * sn(a.t * 6.5)
    pati(c, 745 + q, 520, 90, a.bas, 1.22, ara=0.1)
    for i in range(4):
        kopuk(c, 950 + q * 0.4, 400 + i * 78, 74, a.t, 0.9, 30 + i, 10)
    pati(c, 1170 - q, 566, -90, a.bas, 1.22, arka=True, ara=0.1)
    for i in range(5):
        kopuk(c, 850 + i * 58 - q * 0.3, 340 + (i * 131) % 400, 54 + 44 * a.u, a.t, 0.9, 40 + i, 9)
    ucusan(c, a.t, 960, 600, 480, 640, 16, 9)
    c.restore()


@oyun("elustu", "yakın plan: elin üstü köpükle ovulur")
def elustu(a):
    c = a.c
    _yakin(a, renk="#d6c8ff")
    q = 80 * sn(a.t * 6)
    pati(c, 760, 650, 74, a.bas, 1.22, arka=True, ara=0.5)
    kopuk(c, 860, 560, 170, a.t, 0.4 + 0.6 * a.u, 51, 20)
    pati(c, 1040 + q, 470 + q * 0.3, -62, a.bas, 1.16, arka=True, ara=0.4)
    for i in range(5):
        kopuk(c, 720 + i * 110, 710 - (i % 2) * 260, 56 + 50 * a.u, a.t, 0.9, 60 + i, 9)
    ucusan(c, a.t, 960, 640, 500, 660, 15, 10)
    c.restore()


@oyun("tirnak", "yakın plan: tırnaklar avuç içinde ovulur")
def tirnak(a):
    c = a.c
    _yakin(a, renk="#ffe48a")
    w = a.t * 8
    pati(c, 860, 640, 12, a.bas, 1.42)
    kopuk(c, 868, 690, 120, a.t, 0.3 + 0.6 * a.u, 71, 14)
    pati(c, 1175 + 34 * cs(w), 430 + 26 * sn(w), -122, a.bas, 1.08, arka=True, ara=0.45)
    for i in range(4):
        kopuk(c, 780 + i * 90 + 14 * cs(w), 780 - (i % 2) * 70, 50 + 40 * a.u, a.t, 0.9, 80 + i, 9)
    ucusan(c, a.t, 900, 640, 480, 640, 13, 12)
    if a.u > 0.6:
        isiltilar(c, a.t, 1050, 560, 240, 130, 4, 13)
    c.restore()


@oyun("islat", "yakın plan: eller akan suyun altında ıslanır (sabundan önce)")
def islat(a):
    _su_altinda(a, 0.0, False)


@oyun("durula", "yakın plan: köpüklü eller akan suyun altında durulanır, köpük akar gider, eller parlar")
def durula(a):
    _su_altinda(a, max(0.0, 1 - a.u * 1.25))


def _su_altinda(a, k, temiz=True):
    c = a.c
    _yakin(a)
    q = 26 * sn(a.t * 5)
    oval(c, 960, 1010, 900, 150, gecis("#ffffff", "#cfe6f5", 880, 1080))
    oval(c, 960, 1010, 760, 104, dolgu("#8fd6fb", 210))
    pati(c, 770 + q, 610, 30, a.bas, 1.2)
    pati(c, 1150 - q, 610, -30, a.bas, 1.2, arka=True)
    su(c, 960, 120, 560, 120, a.t)
    for i, (x, y) in enumerate(((800, 520), (1110, 520), (900, 640), (1030, 650), (720, 640), (1200, 640))):
        if k:
            kopuk(c, x, y + 150 * a.u, 80 * k, a.t, k, 90 + i, 10)
    for i in range(14):
        z = (a.t * 1.4 + i * 0.37) % 1
        oval(c, 700 + (i * 97) % 520, 640 + 330 * z, 9, 16, dolgu("#6cc6f7", int(230 * (1 - z * 0.6))))
    musluk_ciz(c, 960, 116)
    if temiz and a.u > 0.6:
        isiltilar(c, a.t, 960, 560, 420, 200, 8, 14, 54)
    c.restore()


def _havlu(c, x, w, renkler=("#8fd8ff", "#4aa8ff")):
    p, d = skia.Path(), 34 * sn(w)
    p.moveTo(x - 190 + d, 716)
    p.cubicTo(x - 80 + d, 668 + 14 * sn(w * 1.3), x + 90 + d, 676 - 14 * sn(w * 1.3), x + 200 + d, 722)
    p.cubicTo(x + 180 + d * 0.4, 850, x + 150 - d * 0.4, 920, x + 130 - d * 0.6, 968)
    p.cubicTo(x + 40, 944 + 10 * sn(w), x - 60, 944 - 10 * sn(w), x - 150 - d * 0.6, 962)
    p.cubicTo(x - 160 - d * 0.4, 900, x - 176 + d * 0.4, 820, x - 190 + d, 716)
    p.close()
    c.drawPath(p, gecis(renkler[0], renkler[1], 680, 960))
    c.save()
    c.clipPath(p, True)
    for i in range(2):
        c.drawLine(x - 260, 868 + i * 32, x + 260, 862 + i * 32, cizgi("#ffffff", 14, 220))
    c.restore()


@oyun("kurula", "karakter havluyla ellerini kurular, eller pırıl pırıl olur")
def kurula(a):
    c = a.c
    kamera(a, 960, 540, 1.0, 1.08)
    fon(a, "banyo", o=20)
    if a.es:
        aktor(a, a.dost(a.tek), 1560, 900, 0.88, soyle=False, yon=-0.8, goz="mutlu")
    x, y, s = 860, 1030, 1.32
    w = a.t * 7
    havlu_renk = vsec(a, (("#8fd8ff", "#4aa8ff"), ("#ffc2dd", "#ff6fa5"), ("#ffe29a", "#ff9f1c"), ("#b5f2cf", "#2fbf71")))
    if a.u < 0.66:
        sol, sag = (x - 60 + 52 * sn(w), 760 + 20 * cs(w)), (x + 74 + 52 * sn(w), 770 - 20 * cs(w))

        def esya(cc):
            cc.save()
            cc.scale(1 / s, 1 / s)
            cc.translate(-x, -y)
            _havlu(cc, x, w, havlu_renk)
            cc.restore()
        aktor(a, a.bas, x, y, s, tut=yerel(x, y, s, sol, sag), esya=esya, bas=6, yat=0, goz="mutlu", ezil=0)
    else:
        z = esnek((a.u - 0.66) / 0.2)
        eller = [(x - 40 - 230 * z, 760 - 200 * z), (x + 40 + 230 * z, 760 - 200 * z)]
        aktor(a, a.bas, x, y, s, tut=yerel(x, y, s, *eller), yat=0, goz="mutlu")
        for i, (ex, ey) in enumerate(eller):
            pati(c, ex, ey - 30, (-12, 12)[i], a.bas, 0.62 * z, kol=0)
            isiltilar(c, a.t, ex, ey - 60, 130, 110, 5, int(ex), 58)
    c.restore()


def _sahne_rengi(a):
    """Sahnede kullanılacak renk: plan sözdeki rengi (a.renk) taşır; yoksa nesnelerdeki renk_* adına bakılır."""
    if a.renk:
        return a.renk
    for n in a.ns:
        if n in RENK_HEX:
            return RENK_HEX[n]
        if n.startswith("disfircasi_"):
            return RENK_HEX.get("renk_" + n[len("disfircasi_"):], "#35b6ff")
    return "#35b6ff"


@oyun("el_yikama", "el yıkamanın bütün zinciri adım adım, nesne adım olur: kirli (mikroplu kirli eller), islat (eller musluk suyunda ıslanır), sabun (sabun alınır), kopurt (20 saniye halkası sayarken köpürtülür), durula (köpük suyla akar), kurula (havluyla kurulanır)")
def el_yikama(a):
    c = a.c
    kamera(a, 960, 560, 1.0, 1.08)
    adim = a.n if a.n in ("kirli", "islat", "sabun", "kopurt", "durula", "kurula") else ("kirli", "islat", "sabun", "kopurt", "durula", "kurula")[a.tek % 6]
    u, w = a.u, a.t * 8.5
    if adim == "kirli":
        sol, sag = (905 + 8 * sn(w), 745), (1015 - 8 * sn(w), 745)
    elif adim == "sabun":
        sol, sag = (925, 735), (995, 735)
    elif adim == "kopurt":
        sol, sag = (912 + 22 * sn(w), 716 + 10 * cs(w)), (1008 - 22 * sn(w), 716 - 10 * cs(w))
    elif adim == "kurula":
        sol, sag = (905, 760), (1015, 760)
    else:
        sol, sag = (910, 762), (1010, 762)
    dolu = 0.75 if adim in ("islat", "durula") else 0.25
    p, yer = _lavabo_plani(a, sol, sag, dolu, goz="mutlu" if adim in ("kopurt", "kurula") else "acik")
    if adim in ("islat", "durula"):
        musluk_ciz(c, 1000, 600, 1.0, a.varyant % 2 == 1)
        su(c, 1000, 604, 770, 48, a.t)
    else:
        musluk_ciz(c, 1130, 590, 0.0, a.varyant % 2 == 1)
    kollari_ciz(c, a.bas, *yer, p)
    if adim == "kirli":
        lekeler(c, 912, 742, 44, 0.9, 5)
        lekeler(c, 1008, 742, 44, 0.9, 9)
        mikrop_koy(c, 878, 698, 0.8, a.t, 0)
        mikrop_koy(c, 1048, 702, 0.9, a.t, 2)
        mikrop_koy(c, 963, 664, 0.7, a.t, 4)
    elif adim == "sabun":
        al = yumusak(a.y / 0.45)
        koy(c, "sabun", 960, 740, 0.62 * al, a.t, 10 * sn(w), False)
        kopuk(c, 960, 748, 40 + 42 * u, a.t, 0.3 + 0.4 * u, 3)
    elif adim == "kopurt":
        kopuk(c, 960, 732, 92 + 68 * yumusak(u), a.t, 1.0, 4, 20)
        ucusan(c, a.t, 960, 720, 200, 520, int(6 + 14 * u), 6)
        c.drawArc(skia.Rect.MakeLTRB(788, 544, 1132, 888), -90, 360 * u, False, cizgi("#ff5d6c", 16))
        oval(c, 1585, 300, 108, 108, dolgu("#ffffff", 242))
        oval(c, 1585, 300, 108, 108, cizgi("#ff5d6c", 8))
        yazi(c, "20", 1585, 322, 118, "#ff5d6c", "#ffffff", 8)
        yazi(c, "sn", 1585, 378, 46, "#2b2140", golge=False)
    elif adim == "durula":
        kopuk(c, 960, 752, 88 * (1 - 0.75 * u), a.t, 1.0, 7, 14)
        if u > 0.7:
            isiltilar(c, a.t, 960, 700, 260, 160, 5, 17, 44)
    elif adim == "kurula":
        _havlu(c, 960, w)
        if u > 0.6:
            isiltilar(c, a.t, 960, 720, 300, 180, 6, 19, 48)
    c.restore()


@oyun("yuzsil", "karakter havluyla YÜZÜNÜ siler: havlu yüzünde sağa sola gezer, su damlaları kurur, sonunda yüzü pırıl pırıl parlar")
def yuzsil(a):
    c = a.c
    kamera(a, 960, 540, 1.0, 1.09)
    fon(a, "banyo", o=22)
    if a.es:
        solda = (a.varyant + a.tek) % 2 == 0
        aktor(a, a.dost(a.tek), 300 if solda else 1620, 920, 0.92, soyle=False, yon=0.8 if solda else -0.8, goz="mutlu")
    x, y, s = (880, 1040, 1.38) if a.tek % 2 == 0 else (1040, 1050, 1.30)   # ikinci geliş: kamera öteki yana kayar
    fy = y - 358 * s                                   # yüzün merkezi (burun/ağız çizgisi)
    w = a.t * 6.0
    kay = 88 * sn(w)                                   # havlu yüzde sağa-sola gezer
    inis = yumusak((a.u - 0.74) / 0.22)                # sonunda havlu aşağı iner, kuru yüz görünür
    ty = fy - 95 + 240 * inis + 10 * cs(w * 1.7)
    havlu_renk = vsec(a, (("#8fd8ff", "#4aa8ff"), ("#ffc2dd", "#ff6fa5"), ("#ffe29a", "#ff9f1c"), ("#b5f2cf", "#2fbf71")))
    uclar = [(x - 255 + kay, ty + 92), (x + 255 + kay, ty + 92)]
    aktor(a, a.bas, x, y, s, tut=yerel(x, y, s, *uclar), bas=4 * sn(a.t * 2), yat=2 * sn(a.t * 3), goz="kapali" if inis < 0.6 else "mutlu", ezil=0)
    # havlu: yüzün önünde, uçları ellerde; silme hareketiyle birlikte kayar
    kutu(c, x - 285 + kay, ty - 18, 570, 215, 60, gecis(havlu_renk[0], havlu_renk[1], ty - 18, ty + 197))
    for i in range(2):
        c.drawLine(x - 285 + kay + 16, ty + 128 + i * 34, x + 285 + kay - 16, ty + 122 + i * 34, cizgi("#ffffff", 13, 200))
    for i in range(9):                                 # havlu kenarındaki püsküller
        px = x - 250 + kay + i * 62
        c.drawLine(px, ty + 196, px + 8 * sn(w * 2 + i), ty + 224, cizgi(havlu_renk[1], 9))
    for ux, uy in uclar:
        oval(c, ux, uy, 42, 42, dolgu(koyu(el_rengi(a.bas), 0.25)))
        oval(c, ux, uy, 37, 37, dolgu(el_rengi(a.bas)))
    # yüzdeki su damlaları silindikçe azalır
    damla = max(0.0, 1 - a.u * 1.25)
    for i, (dx, dy) in enumerate(((-120, -70), (105, -95), (-75, 60), (130, 45), (0, -140))):
        if damla > 0.05:
            oval(c, x + dx * s + kay * 0.4, fy + dy * s, 13 * damla + 3, 19 * damla + 4, dolgu("#8fd6fb", int(235 * damla)))
    if inis > 0.4:
        isiltilar(c, a.t, x, fy - 60, 300, 160, 7, 23, 52)
    c.restore()


@oyun("kirli", "karakter çamurlu, kirli ellerine bakıp şaşırır")
def kirli(a):
    c = a.c
    kamera(a, 960, 500, 1.02, 1.16)
    fon(a, o=0)
    x, y, s = 960, 1060, 1.42
    o = yumusak(a.y / 0.5)
    d = 9 * sn(a.t * 7)
    eller = [(x - 300, 760 - 110 * o + d), (x + 300, 760 - 110 * o - d)]
    aktor(a, a.bas, x, y, s, tut=yerel(x, y, s, *eller), goz="saskin", yat=0, bas=4 * sn(a.t * 3), yon=0.6 * sn(a.t * 1.6), ezil=0)
    lekeler(c, x - 70, 780, 60, 0.8, 5)
    lekeler(c, x + 80, 850, 60, 0.9, 6)
    lekeler(c, x + 96, 590, 34, 0.7, 12)
    for i, (ex, ey) in enumerate(eller):
        pati(c, ex, ey - 40, (-24, 24)[i], a.bas, 0.72, kol=0)
        lekeler(c, ex, ey - 40, 88, 1, 7 + i)
        for j in range(3):
            q = (a.t * 0.8 + j / 3 + i * 0.2) % 1
            oval(c, ex - 40 + j * 38, ey + 40 + 250 * q, 11, 15, dolgu("#8a5a36", int(230 * (1 - q))))
    c.restore()


@oyun("mikrop", "yakın plan: elin üstünde yaramaz mikroplar dolaşır, büyüteç onları gösterir")
def mikroplar(a):
    c = a.c
    _yakin(a, a.sn)
    yer = [(-150, -190), (30, -250), (160, -150), (-60, 20), (90, 60), (-170, 90)]

    def el():
        pati(c, 880, 690, -4, a.bas, 1.7)
        lekeler(c, 900, 700, 150, 0.8, 9)
        for i, (dx, dy) in enumerate(yer):
            mikrop_koy(c, 880 + dx + 22 * sn(a.t * 2.1 + i * 2), 690 + dy + 18 * cs(a.t * 2.7 + i), esnek((a.y - 0.12 * i) / 0.5) * (0.62 + 0.08 * sn(a.t * 5 + i)), a.t, i,
                       aci=12 * sn(a.t * 4 + i))
    el()
    mx, my = 1010 + 190 * sn(a.t * 1.1 + 0.6), 560 + 90 * cs(a.t * 1.4)

    def ic():
        c.save()
        c.translate(mx, my)
        c.scale(1.75, 1.75)
        c.translate(-mx, -my)
        c.drawPaint(dolgu("#d9f4e4"))
        el()
        c.restore()
    buyutec(c, mx, my, 210, ic)
    c.restore()


@oyun("kovala", "köpük dalgası mikropları önüne katıp kaçırır")
def kovala(a):
    c = a.c
    kamera(a, 960, 540, 1.0, 1.04)
    sahne("banyo").ciz(c, a.t, a.v)
    ters = a.varyant % 2 == 1                                     # varyant: köpük dalgası bazen sağdan sola süpürür
    on = 2120 - 1250 * yumusak(a.u * 0.9) if ters else -200 + 1250 * yumusak(a.u * 0.9)
    for i in range(6):
        if ters:
            x = min(1360 - i * 190 + 30 * sn(a.t * 3 + i), on - 330 - i * 150)
        else:
            x = max(560 + i * 190 + 30 * sn(a.t * 3 + i), on + 330 + i * 150)
        y = 760 - (i % 3) * 110 - 70 * abs(sn(a.t * 7 + i)) - 40 * (a.varyant % 3)
        for d in (-1, 1):
            c.drawLine(x + d * 26, y + 50, x + d * 26 + 26 * sn(a.t * 16 + d + i), y + 108, cizgi(koyu(MIKROP_RENK[i % 5], 0.2), 12))
        mikrop_koy(c, x, y, 0.9 + 0.1 * (i % 2), a.t, i, True, 10 + 6 * sn(a.t * 9 + i))
        oval(c, x - 84, y - 60, 9, 13, dolgu("#8fd6fb"))
    aktor(a, a.bas, on + (20 if ters else -20), 880, 1.05, yon=-0.9 if ters else 0.9, yat=6, ezil=0, goz="mutlu", tut=((-120, -330 - 24 * sn(a.t * 9)), (150, -300 + 20 * sn(a.t * 9))),
          esya=lambda cc: koy(cc, "sabun", 158, -340 + 20 * sn(a.t * 9), 0.8, a.t, 10, False))
    for k in range(3):
        for i in range(8):
            kopuk(c, on + (-190 + k * 150 + i * i * 3 if ters else 190 - k * 150 - i * i * 3) + 26 * sn(a.t * 5 + i), 1010 - i * (44 - k * 12), 88, a.t, 0.7, 100 + k * 10 + i, 9)
    kutu(c, on - 440 if ters else -400, 930, 840 if ters else on + 440, 400, 60, dolgu("#ffffff", 170))
    ucusan(c, a.t, on, 900, 420, 800, 18, 15)
    c.restore()


@oyun("kopukler", "karakter baloncuk üfler, kocaman baloncuklar uçar, içlerinde arkadaşları görünür")
def kopukler(a):
    c = a.c
    kamera(a, 960, 540, 1.0, 1.05)
    a.sh.ciz(c, a.t, a.v)
    yon_ = -1 if a.varyant % 2 else 1                            # varyant: üfleyen bazen sağda, baloncuklar sola uçar
    x, y, s = 480 if yon_ > 0 else 1440, 930, 1.2
    aktor(a, a.bas, x, y, s, yon=0.9 * yon_, yat=0, ezil=0, bas=-3, tut=((-60, -170), (172 * yon_, -262)),
          esya=lambda cc, d=yon_: (cc.drawLine(172 * d, -250, 190 * d, -330, cizgi("#ff7fb8", 13)), oval(cc, 196 * d, -376, 40, 46, cizgi("#ff7fb8", 13))))
    for i in range(5):
        q = (a.y * 0.30 + 0.12 + i / 5) % 1
        r = 50 + 95 * esnek(q * 2.4) * (0.75 + (i % 3) * 0.2)
        bx, by = x + yon_ * (260 + 1100 * q), 480 - (i % 3) * 90 + 60 * sn(a.t * 1.6 + i * 2) - 60 * q
        if a.es and i <= len(a.es) and r > 100:
            c.save()
            c.translate(bx, by)
            c.rotate(8 * sn(a.t * 2 + i))
            c.scale(0.0029 * r, 0.0029 * r)
            karakter_ciz(c, a.dost(i), 0, 280, 1.0, Poz(goz="mutlu", kol=[120, 10, 120, 10]), False)
            c.restore()
        kabarcik(c, bx, by, r)
    ucusan(c, a.t, x + yon_ * 620, 1000, 900, 950, 20, 16)
    c.restore()


@oyun("saat", "eller ovulurken büyük bir saat 20 saniyeyi sayar")
def saat(a):
    c = a.c
    _yakin(a, renk=vsec(a, ("#ffd0a8", "#d6c8ff", "#ffc4e0", "#ffe9a8")))
    q = 50 * sn(a.t * 8)
    sola = a.varyant % 2 == 1                                     # saat bazen solda, eller sağda
    dx = 640 if sola else 0
    pati(c, 520 + dx - q * 0.5, 700 + q * 0.4, 40, a.bas, 0.95)
    kopuk(c, 640 + dx, 640, 150, a.t, 1, 5, 18)
    pati(c, 770 + dx + q * 0.5, 690 - q * 0.4, -40, a.bas, 0.95, arka=True)
    kopuk(c, 650 + dx, 760, 100, a.t, 1, 6, 12)
    r, ilerle = 270, 20 * min(1, a.u / 0.86)
    n = max(1, min(20, math.ceil(ilerle)))
    c.save()
    c.translate(1330 - dx, 480)
    c.scale(*[1 + 0.03 * math.exp(-5 * (ilerle % 1))] * 2)
    for d in (-1, 1):
        oval(c, d * 180, -230, 66, 58, dolgu("#ffb52e"))
    oval(c, 0, 0, r + 28, r + 28, dolgu(vsec(a, ("#ff8a5a", "#7b5cff", "#18b38a", "#ff5d8f"))))
    oval(c, 0, 0, r, r, dolgu("#ffffff"))
    c.drawArc(skia.Rect.MakeLTRB(-r + 36, -r + 36, r - 36, r - 36), -90, 18 * n, False, cizgi("#3ecf8e", 44))
    yazi(c, str(n), 0, 92, 250, "#ff5d8f", "#ffffff", 16)
    c.restore()
    ucusan(c, a.t, 700 + dx, 700, 420, 700, 16, 17)
    c.restore()


@oyun("calkala", "yakın plan: ağız suyla çalkalanır, mavi su ağızda çalkalanır, köpükler gider, dişler parlar")
def calkala(a):
    c = a.c
    _yakin(a, renk=vsec(a, ("#d9f6ff", "#ffe0f0", "#e2ffe9")))
    aktor(a, a.bas, 960, 1590, 2.9, False, soyle=False, bas=0, yat=0, ezil=0, goz="acik", kol=[10, 10, 10, 10])
    p = skia.Path()
    p.moveTo(690, 600)
    p.cubicTo(800, 645, 1120, 645, 1230, 600)
    p.cubicTo(1240, 800, 1090, 900, 960, 900)
    p.cubicTo(830, 900, 680, 800, 690, 600)
    p.close()
    c.save()
    c.clipPath(p, True)
    c.drawPaint(dolgu("#7c2440"))
    oval(c, 960, 905, 190, 80, dolgu("#ff7d92"))
    for i in range(8):                                    # üst dişler görünür
        kutu(c, 690 + i * 68, 560, 62, 120, 24, dolgu("#ffffff"))
    q = 46 * sn(a.t * 7)                                  # su dalgası ağızda sağa-sola çalkalanır
    s = skia.Path()
    s.moveTo(660, 880)
    for i in range(13):
        s.lineTo(660 + i * 52, 814 + 13 * sn(a.t * 9 + i * 1.2) + q * 0.38 * (1 if i % 2 else -1))
    s.lineTo(1284, 920)
    s.lineTo(660, 920)
    s.close()
    c.drawPath(s, dolgu("#6cc6f7", 225))
    ucusan(c, a.t, 960, 860, 380, 260, 12, 41, r0=8, r1=22)
    c.restore()
    c.drawPath(p, cizgi("#5a2a3c", 13))
    if a.u > 0.55:
        isiltilar(c, a.t, 960, 730, 280, 120, 7, 43, 56)
    c.restore()


@oyun("macunsik", "yakın plan: macun tüpü sıkılır, nohut kadar macun fırçanın üstüne konar")
def macunsik(a):
    c = a.c
    _yakin(a, renk=vsec(a, ("#d9f6ff", "#ffe0f0", "#e2ffe9", "#fff0d6")))
    renk = _sahne_rengi(a)
    bob = 10 * sn(a.t * 5)
    # fırça (sözdeki renkte), başı solda
    c.save()
    c.translate(1060, 790 + bob)
    c.rotate(-6 + 2 * sn(a.t * 3))
    _firca(c, 1.08, renk)
    c.restore()
    oval(c, 1620, 735 + bob, 60, 56, dolgu(el_rengi(a.bas)))                       # fırça sapını tutan el
    # macun: tüpten fırçanın üstüne uzayan kurtçuk + büyüyen damla
    q = yumusak(a.u / 0.8)
    if q > 0.03:
        c.drawLine(1128, 618 + bob * 0.5, 972, 698 + bob * 0.4, cizgi("#7df0c8", 26 * q + 4))
        oval(c, 962, 706 + bob * 0.4, 26 + 42 * q, 20 + 30 * q, dolgu("#a9f5d8"))
        oval(c, 962, 700 + bob * 0.4, 15 + 24 * q, 12 + 17 * q, dolgu("#ffffff"))
    # tüp: sağ üstte, ucu fırçaya dönük; sıkıldıkça incelir
    c.save()
    c.translate(1245, 455 + bob * 0.5)
    c.rotate(36)
    c.scale(1 - 0.16 * a.u, 1)
    p = skia.Path()
    p.moveTo(-78, -170)
    p.lineTo(78, -170)
    p.lineTo(52, 120)
    p.lineTo(-52, 120)
    p.close()
    c.drawPath(p, dolgu("#ffffff"))
    p2 = skia.Path()
    p2.moveTo(-66, -60)
    p2.lineTo(66, -60)
    p2.lineTo(56, 120)
    p2.lineTo(-56, 120)
    p2.close()
    c.drawPath(p2, dolgu("#35d0b0"))
    kutu(c, -92, -196, 184, 30, 10, dolgu("#d9e6fb"))
    for i in range(5):
        c.drawLine(-70 + i * 35, -192, -70 + i * 35, -172, cizgi("#9fb3ca", 6))
    p3 = skia.Path()
    p3.moveTo(-24, 120)
    p3.lineTo(24, 120)
    p3.lineTo(7, 196)
    p3.lineTo(-7, 196)
    p3.close()
    c.drawPath(p3, dolgu("#ff5d6c"))
    c.restore()
    oval(c, 1368, 380 + bob * 0.5, 58, 54, dolgu(el_rengi(a.bas)))                   # tüpü tutan el
    if a.u > 0.7:
        isiltilar(c, a.t, 962, 690, 150, 90, 5, 31, 46)
    c.restore()


@oyun("aynabak", "karakter aynaya bakıp dişlerindeki lekeleri görür; aynada kocaman gülüş ve parlayan dişler görünür")
def aynabak(a):
    c = a.c
    kamera(a, 960, 540, 1.0, 1.08)
    fon(a, "banyo", o=26)
    x, y, s = 540, 1030, 1.22
    aktor(a, a.bas, x, y, s, yon=0.95, bas=3, yat=0, goz="saskin" if a.u < 0.55 else "mutlu",
          tut=((120, -300), (230, -330 + 12 * sn(a.t * 7))))
    # büyük ayna: içinde diş lekeleri silinirken beliren gülüş
    mx, my, rx, ry = 1290, 520, 350, 410
    oval(c, mx, my, rx + 26, ry + 26, dolgu("#ffd84a"))
    oval(c, mx, my, rx, ry, gecis("#dff4ff", "#a9dcf5", my - ry, my + ry))
    p = skia.Path()
    p.addOval(skia.Rect.MakeLTRB(mx - rx, my - ry, mx + rx, my + ry))
    c.save()
    c.clipPath(p, True)
    oval(c, mx, my - 230, 300, 210, isik("#ffffff", "#ffffff", mx - 80, my - 260, 260, 120, 0))   # cam parıltısı
    kutu(c, mx - 210, my + 60, 420, 200, 70, dolgu("#7c2440"))                                     # ağız
    for i in range(6):
        kutu(c, mx - 200 + i * 68, my + 82, 58, 150, 22, dolgu("#ffffff"))
        c.drawLine(mx - 168 + i * 68, my + 82, mx - 168 + i * 68, my + 232, cizgi("#d7dee8", 6))
    for i in range(5):                                                                               # yeşil lekeler fırçalandıkça gider
        k = max(0.0, 1 - a.u * 1.2)
        if k > 0.03:
            oval(c, mx - 160 + i * 82, my + 130 + (i % 2) * 60, 30 * k + 4, 24 * k + 4, dolgu("#7ab04a", int(235 * k)))
    c.save()                                                                                       # aynadaki fırça dişleri süpürür
    c.translate(mx + 190 * sn(a.t * 5.5), my + 120 + 16 * sn(a.t * 2.2))
    c.rotate(-8)
    _firca(c, 0.62, _sahne_rengi(a))
    c.restore()
    c.restore()
    oval(c, mx, my, rx, ry, cizgi("#e8b933", 10))
    if a.u > 0.6:
        isiltilar(c, a.t, mx, my + 140, 330, 130, 7, 37, 50)
    c.restore()


def _firca(c, s=1.0, renk="#35b6ff"):
    """Büyük fırça; sap sözdeki renkte çizilir (pembe denmişse pembe, mavi denmişse mavi)."""
    kutu(c, -90 * s, -24 * s, 900 * s, 48 * s, 24 * s, dolgu(renk))
    for i in range(4):
        c.drawLine((150 + i * 130) * s, -20 * s, (150 + i * 130) * s, 20 * s, cizgi(koyu(renk, 0.22), 16 * s))
    kutu(c, -110 * s, -34 * s, 210 * s, 40 * s, 14 * s, dolgu("#ffffff"))
    for i in range(8):
        c.drawLine((-94 + i * 25) * s, -34 * s, (-94 + i * 25) * s, -84 * s, cizgi(acik(renk, 0.45) if i % 2 else "#7df0c8", 19 * s))


@oyun("fircala", "yakın plan: karakter kocaman gülerek dişlerini fırçalar, dişler parlar")
def fircala(a):
    c = a.c
    renk = _sahne_rengi(a)                                  # söz "pembe fırça" dediyse fırça pembe, "mavi" dediyse mavi
    if a.tek % 2:                                           # ikinci gelişte: ayna karşısında hep birlikte
        kamera(a, 960, 520, 1.0, vsec(a, (1.10, 1.16, 1.06)))
        fon(a, "banyo", vsec(a, ("#ffffff", "#ffeef7", "#eaf6ff")), 26)
        for i, ad in enumerate([a.bas, *a.es][:3]):
            x, y, s = [(960, 1050, 1.34), (400, 1020, 1.12), (1520, 1020, 1.12)][i]
            u = 34 * sn(a.t * 13 + i)
            aktor(a, ad, x, y, s, soyle=False, agiz="i", acik=0.95, yat=3 * sn(pi * a.vn + i), goz="mutlu" if (int(a.vn / 2) + i) % 2 else "acik", kol=[26, 20, 57 + u * 0.15, 113 - u * 0.15], el="firca", el_renk=renk)
            kopuk(c, x, y - 292 * s, 46 * s * (0.6 + 0.5 * a.u), a.t, 0.8, 130 + i, 8)
        ucusan(c, a.t, 960, 760, 800, 700, 20, 22)
        c.restore()
        return
    kamera(a, 960, 560, 1.0, 1.08)
    fon(a, "banyo", o=40)
    aktor(a, a.bas, 960, 1590, 2.9, False, soyle=False, bas=0, yat=0, ezil=0, goz="mutlu" if a.u > 0.5 else "acik", kol=[10, 10, 10, 10])
    p = skia.Path()
    p.moveTo(690, 600)
    p.cubicTo(800, 645, 1120, 645, 1230, 600)
    p.cubicTo(1240, 800, 1090, 900, 960, 900)
    p.cubicTo(830, 900, 680, 800, 690, 600)
    p.close()
    c.save()
    c.clipPath(p, True)
    c.drawPaint(dolgu("#7c2440"))
    oval(c, 960, 905, 190, 80, dolgu("#ff7d92"))
    k = max(0.0, 1 - a.u * 1.3)
    for i in range(8):
        for alt in (0, 1):
            kutu(c, 690 + i * 68, 560 if not alt else 798 - (i - 3.5) ** 2 * 7, 62, 160, 24, gecis("#ffffff", karistir("#f3f7ff", "#ffe48a", k), 560, 740))
    for i in range(5):
        kutu(c, 730 + i * 94, 660 + (i % 2) * 150, 34, 26, 12, dolgu("#7ab04a", int(230 * k)))
    c.restore()
    c.drawPath(p, cizgi("#5a2a3c", 13))
    q, h = 210 * sn(a.t * 5.5), 80 * sn(a.t * 1.4)
    for i in range(6):
        kopuk(c, 760 + i * 80, 690 + (i % 2) * 100, 40 + 20 * a.u, a.t, 0.7, 120 + i, 7)
    c.save()
    c.translate(980 + q, 740 + h)
    c.rotate(-7 if a.varyant % 2 == 0 else 5)
    _firca(c, 1.0, renk)
    c.restore()
    oval(c, 1500 + q, 678 + h, 92, 88, dolgu(koyu(el_rengi(a.bas), 0.25)))
    oval(c, 1500 + q, 678 + h, 84, 80, dolgu(el_rengi(a.bas)))
    ucusan(c, a.t, 960, 700, 520, 640, 14, 18)
    if a.u > 0.6:
        isiltilar(c, a.t, 960, 730, 260, 110, 7, 19, 60)
    c.restore()


@oyun("yikan", "karakter köpüklü küvette yıkanır, başında köpük, ördek yüzer")
def yikan(a):
    c = a.c
    kamera(a, 960, 560, 1.0, 1.10)
    fon(a, "banyo", o=26)
    x, y, s = 860, 1090, 1.22
    w = a.t * 8
    aktor(a, a.bas, x, y, s, False, yat=3 * sn(a.t * 2), goz="mutlu", tut=((-168 - 10 * sn(w), -430 + 26 * cs(w)), (168 + 10 * cs(w), -430 + 26 * sn(w))))
    kopuk(c, x, y - 535 * s, 112, a.t, 1, 140, 20)
    for d in (-1, 1):
        kopuk(c, x + d * 170 * s, y - 440 * s, 56, a.t, 1, 142 + d, 9)
    for i in range(18):                                     # duştan yağan su
        q = (a.t * 1.6 + i * 0.37) % 1
        c.drawLine(x - 190 + (i * 83) % 380, 90 + 500 * q, x - 190 + (i * 83) % 380, 126 + 500 * q, cizgi("#8fd6fb", 7, 210))
    kutu(c, x - 210, 40, 420, 46, 23, gecis("#dfe8f2", "#9fb3ca", 40, 86))
    for i in range(13):
        kopuk(c, 440 + i * 86, 800 + 12 * sn(a.t * 2 + i), 74, a.t, 0.9, 150 + i, 10)
    koy(c, "bas_ordek", 1330, 720 + 14 * sn(a.t * 2.6), 0.72, a.t, 8 * sn(a.t * 2), False)
    kutu(c, 330, 820, 1260, 420, 130, gecis("#ffffff", "#cfe3f1", 820, 1080))
    kutu(c, 290, 800, 1340, 66, 33, dolgu("#ffffff"))
    ucusan(c, a.t, 960, 800, 620, 760, 22, 23)
    c.restore()


@oyun("hasta", "karakterin karnı ağrır; yandaki dairede midesindeki mikroplar görünür", True)
def hasta(a):
    c = a.c
    kamera(a, 960, 540, 1.0, 1.10)
    fon(a, ton="#dff0d8", o=50)
    x, y, s = 640, 1010, 1.3
    aktor(a, a.bas, x + 5 * sn(a.t * 11), y, s, soyle=a.acik > 0.5, goz="uzgun", yat=4 * sn(a.t * 2.4), bas=9, tut=((-40, -150), (50, -150)), kulak=-16, **({} if a.acik > 0.5 else {"agiz": "uzgun"}))
    for i in range(3):
        q = (a.t * 0.9 + i / 3) % 1
        oval(c, x - 200 + i * 200, 360 + 90 * q, 11, 17, dolgu("#8fd6fb", int(240 * (1 - q))))
    q = max(0.0, esnek((a.y - 0.25) / 0.6))
    mx, my, r = 1340, 480, 300 * q
    for i, z in enumerate((0.2, 0.36, 0.55)):
        oval(c, x + 90 + (mx - x - 90) * z, 830 + (my + 120 - 830) * z, 14 + 9 * i, 14 + 9 * i, dolgu("#ffffff"))
    if r > 5:
        oval(c, mx, my, r + 20, r + 20, dolgu("#ffffff"))
        oval(c, mx, my, r, r, isik("#ffd9e0", "#ff9fb2", mx - 60, my - 80, r * 1.2))
        p = skia.Path()
        p.addCircle(mx, my, r)
        c.save()
        c.clipPath(p, True)
        if a.n and a.n != "mikrop":
            koy(c, a.n, mx, my + 40, 1.0 * q, a.t, 12 * sn(a.t * 3), False)
        for i in range(5):
            mikrop_koy(c, mx + 190 * sn(a.t * 1.7 + i * 1.3), my + 170 * cs(a.t * 2.1 + i * 2.2), 0.66 * q, a.t, i, aci=20 * sn(a.t * 5 + i))
        c.restore()
    c.restore()
