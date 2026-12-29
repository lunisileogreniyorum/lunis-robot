"""Şarkıyı animasyonlu klibe çevirir: dans, dudak eşlemesi, sözler, sahne ve kamera."""
import bisect
import math
import random
import subprocess

import skia

from . import oyunlar
from .cizim import RENK_HEX, Poz, cizilir, dolgu, isik, karakter_ciz, nesne, oval, yazi, yazi_gen, kutu, koyu, NESNELER, SAYI_RENK
from .ortam import FFMPEG
from .sahneler import G, SAHNELER, Y, ZEMIN, sahne
from .sozler import _duz, dis_baglam, firca_nesnesi, hece_agzi, hecele, kelime_hareketi, kelime_nesnesi, renkli_firca, satir_firca_rengi, sayi_oku

FPS = 25
SAYI_AD = ["", "BİR", "İKİ", "ÜÇ", "DÖRT", "BEŞ", "ALTI", "YEDİ", "SEKİZ", "DOKUZ", "ON"]
GECIT = 10.0                # bir geçidin süresi
SOZ_RENK = ["#ffd84a", "#7df0c8", "#ff9ec4", "#8fdcff"]
# Pop-up etiketleri: anahtar kavram (sayı/renk) sözden yakalanırsa büyük renkli etiket belirir.
SAYI_SOZ = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10}
RENK_SOZ = {"kırmızı": "#ff4757", "mavi": "#35b6ff", "sarı": "#ffb52e", "yeşil": "#2fbf71",
            "turuncu": "#ff8a1f", "mor": "#9457eb", "pembe": "#ff6fa5", "beyaz": "#dfe9f5",
            "siyah": "#3a3a4a", "kahverengi": "#a47148", "gri": "#9aa3ab"}


def yumusak(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def esnek(x):
    """Zıplayarak büyüme."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    return 1 - math.exp(-6 * x) * math.cos(11 * x)


class Yazici:
    """Kareleri ffmpeg'e akıtır."""

    def __init__(self, yol):
        self.yuzey = skia.Surface(G, Y)
        self.s = subprocess.Popen(
            [FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra" if self.yuzey.imageInfo().colorType() == skia.kBGRA_8888_ColorType else "rgba",
             "-s", f"{G}x{Y}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-tune", "animation",
             "-crf", "19", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-g", str(FPS * 2), str(yol)], stdin=subprocess.PIPE)

    def kare(self):
        self.s.stdin.write(self.yuzey.makeImageSnapshot().tobytes())

    def bitir(self):
        self.s.stdin.close()
        if self.s.wait():
            raise RuntimeError("ffmpeg video yazamadı")


def iris(c, o, renk="#2b2140"):
    """o=1 tamamen açık, 0 kapalı daire geçişi."""
    if o >= 1:
        return
    p = skia.Path()
    p.addRect(skia.Rect.MakeWH(G, Y))
    p.addCircle(G / 2, 520, max(0.1, 1160 * yumusak(o)))
    p.setFillType(skia.PathFillType.kEvenOdd)
    c.drawPath(p, dolgu(renk))


def afis(c, m, y, boy, renk, o, alt=None):
    """Renkli hap içinde başlık. o: 0-1 giriş."""
    s = esnek(o)
    if s <= 0.01:
        return
    boy = min(boy, boy * 1400 / max(1, yazi_gen(m, boy)))
    g = yazi_gen(m, boy) + 150
    c.save()
    c.translate(G / 2, y)
    c.scale(s, s)
    kutu(c, -g / 2 + 5, -boy * 0.80 + 12, g, boy * 1.5, boy * 0.75, dolgu("#2b2140", 70))
    kutu(c, -g / 2 - 9, -boy * 0.80 - 9, g + 18, boy * 1.5 + 18, boy * 0.82, dolgu("#ffffff"))
    kutu(c, -g / 2, -boy * 0.80, g, boy * 1.5, boy * 0.75, dolgu(renk))
    yazi(c, m, 0, boy * 0.30, boy, "#ffffff", koyu(renk, 0.45), boy * 0.12)
    c.restore()


class Oyuncu:
    """Bir karakterin hareket durumu; pozlar yumuşatılarak akar."""

    def __init__(self, ad, x, y, olcek, i):
        self.ad, self.x, self.y, self.olcek, self.i = ad, x, y, olcek, i
        self.z = random.Random(ad)
        self.kol = [22.0, 18.0, 22.0, 18.0]
        self.kirp, self.sonraki = 0.0, 1.0 + self.z.random() * 2
        self.d = dict(yat=0.0, bas=0.0, ezil=0.0, zipla=0.0, acik=0.0)
        self.donus = 1.0

    def guncelle(self, t, vurus, hareket, h_t, agiz, acik, gece):
        i, sn = self.i, math.sin
        f = vurus % 1
        p = Poz()
        dp = math.pi * vurus
        yavas = 0.45 if gece else 1.0
        # temel dans
        ezil = 0.42 * math.cos(2 * math.pi * f) * yavas
        yat = 3.6 * sn(dp + i * 0.9) * yavas
        bas = 6 * sn(dp + 0.5 + i * 1.3) * yavas
        ziplama = 0.0
        q = sn(dp + i * 1.6) * yavas
        stil = (i + int(vurus // 16)) % 3
        kol = {0: [30 + 20 * q, 26, 30 - 20 * q, 26], 1: [42 + 8 * q, 88 + 20 * q, 42 - 8 * q, 88 - 20 * q],
               2: [58 + 36 * q, 30, 58 - 36 * q, 30]}[stil]
        goz, el, donus = "acik", "", 1.0
        if gece:
            goz = "kapali" if (t * 0.32 + i * 0.37) % 1 < 0.45 else "acik"
            kol = [24 + 8 * q, 20, 24 - 8 * q, 20]
        if hareket == "zipla":
            ziplama = 118 * abs(sn(math.pi * f))
            ezil = 0.7 * (1 - 2.2 * abs(sn(math.pi * f)))
            kol = [100 + 26 * sn(math.pi * f), 14] * 2
            goz = "mutlu"
        elif hareket == "kaldir":
            kol, ezil = [132 + 7 * q, 8, 132 - 7 * q, 8], -0.45 + 0.15 * math.cos(2 * math.pi * f)
        elif hareket == "sallan":
            yat, bas, kol = 13 * sn(dp), 9 * sn(dp), [82 + 22 * q, 10, 82 - 22 * q, 10]
        elif hareket == "alkis":
            a = -58 - 46 * max(0.0, math.cos(2 * math.pi * f))
            kol, goz = [22, a, 22, a], "mutlu"
        elif hareket == "fircala":
            u = sn(t * 17)
            kol, el, bas = [26, 20, 57 + 5 * u, 113 - 5 * u], "firca", 3 * sn(dp)
            agiz, acik = "i", 0.95
        elif hareket == "ufle":
            kol, goz, bas, yat = [20, 34, 20, 34], "kapali", 5, 4 + 2 * sn(t * 5)
            agiz, acik = "u", 0.75
        elif hareket == "burun":
            kol = [26, 20, 57, 113 + 3 * sn(t * 9)]
        elif hareket == "uyu":
            goz, yat, bas = "kapali", 2.5 * sn(dp / 2), 12 + 3 * sn(dp / 2)
            kol = [14, -52, 14, -52]
        elif hareket == "yika":
            u = sn(t * 13)
            kol, goz = [48 + 6 * u, 118, 48 - 6 * u, 118], "kapali"
        elif hareket == "don":
            donus = math.cos(2 * math.pi * min(1.0, h_t / 1.1) * 1.0)
            kol = [84, 8, 84, 8]
        elif hareket == "kos":
            p.ayak = sn(2 * dp)
            ziplama = 14 * abs(sn(2 * dp))
            kol = [34 + 34 * sn(2 * dp), 62, 34 - 34 * sn(2 * dp), 62]
        elif hareket == "uc":
            k = sn(2 * dp)
            kol, ziplama = [88 + 34 * k, 10 * k, 88 + 34 * k, 10 * k], 46 + 24 * sn(dp)
        elif hareket == "saril":
            kol, goz, bas = [26, -92, 26, -92], "mutlu", 8 * sn(dp)
        elif hareket == "elsalla":
            kol, goz = [26 + 8 * q, 22, 122, 14 + 24 * sn(t * 11)], "mutlu"
        elif hareket == "mutlu":
            goz, bas = "mutlu", 10 * sn(dp)
        h = 1 - math.exp(-15 / FPS)
        self.kol = [a + (b - a) * h for a, b in zip(self.kol, kol)]
        for ad, hedef, hiz in (("yat", yat, 13), ("bas", bas, 11), ("ezil", ezil, 24), ("zipla", ziplama, 30), ("acik", acik, 26)):
            self.d[ad] += (hedef - self.d[ad]) * (1 - math.exp(-hiz / FPS))
        self.donus += (donus - self.donus) * (0.6 if hareket == "don" else 0.4)
        if t > self.sonraki:
            self.sonraki = t + 2.2 + 2.6 * self.z.random()
            self.kb = t
        kb = t - getattr(self, "kb", -9)
        p.kirp = max(0.0, 1 - abs(kb - 0.08) / 0.08) if kb < 0.16 else 0.0
        p.kol, p.goz, p.el, p.agiz, p.acik = self.kol, goz, el, agiz, self.d["acik"]
        p.yat, p.bas, p.ezil, p.zipla = self.d["yat"], self.d["bas"], self.d["ezil"], self.d["zipla"]
        p.kulak = -self.d["yat"] * 1.6 + 7 * sn(dp + i) * yavas - (self.d["zipla"] * 0.05)
        p.bak = (0.5 * sn(t * 0.7 + i), 0.0)
        return p

    def ciz(self, c, p):
        c.save()
        s = self.donus
        c.translate(self.x, 0)
        c.scale(s if abs(s) > 0.06 else 0.06, 1)
        karakter_ciz(c, self.ad, 0, self.y, self.olcek, p)
        c.restore()


def yerlesim(ekip):
    """Şarkıcı ortada, arkadaşlar yanlarda."""
    n = len(ekip)
    yer = {1: [], 2: [(1430, 0.86)], 3: [(490, 0.86), (1430, 0.86)], 4: [(560, 0.84), (1360, 0.84), (190, 0.76)],
           5: [(590, 0.82), (1330, 0.82), (215, 0.74), (1705, 0.74)]}[min(5, max(1, n))]
    o = [Oyuncu(ekip[0], 960 if n != 2 else 640, ZEMIN + 6, 0.97, 0)]
    for i, (x, s) in enumerate(yer, 1):
        o.append(Oyuncu(ekip[i], x, ZEMIN - 24 - (22 if s < 0.8 else 0), s, i))
    return o


# Sahnenin kendisinde zaten çizili olanlar; üstüne ikincisi konmaz.
SAHNEDE_VAR = {"gece": ("ay", "yildiz"), "cayir": ("gunes", "bulut"), "bahce": ("gunes", "agac"), "ciftlik": ("gunes",),
               "kis": ("kar",), "sehir": ("gunes",), "oda": ("yastik",), "disko": ("balon",)}


class Klip:
    def __init__(self, sarki, satirlar, vuruslar, sure, renk, nesneler=None, konuklar=(), varyant=0, konu=""):
        self.varyant, self.konu = varyant, konu      # varyant: bölümden bölüme değişen çekim tohum; Luniş/ses aynı, animasyon başka
        # Şarkının bütünü diş şarkısı mı? (karışık bölümlerde fırça bu şarkıda diş fırçası olur, boya şarkısında boya fırçası)
        self.dis_sarki = oyunlar.konu_tipi(konu) == "dis" or any(_duz(w[0]).startswith(("diş", "macun", "ağız")) for s in satirlar for w in s.get("k") or [])
        self.ek = nesneler or {}
        self.konuklar = list(konuklar)
        self.q, self.s, self.v, self.sure, self.renk = sarki, satirlar, vuruslar, sure, renk
        self.oyuncular = yerlesim([sarki["bas"], *sarki["ekip"]][:5])
        self.gece = all(b["sahne"] in ("gece",) for b in sarki["bolumler"])
        # bölüm sınırları
        self.bolum = []
        for b in range(len(sarki["bolumler"])):
            ilk = next(s for s in satirlar if s["bolum"] == b)
            self.bolum.append(0.0 if b == 0 else max(self.bolum[-1] + 0.5, ilk["bas"] - 0.45))
        # Beat-by-beat storyboard: (bolum, satır) -> beat (background + kamera + aksiyon)
        self.beatler = {}
        for _bi, _x in enumerate(sarki["bolumler"]):
            for _li, _bt in enumerate(_x.get("beatler") or []):
                self.beatler[(_bi, _li)] = _bt
        self._gecis_img, self._gecis_sfc = {}, None
        self.heceler = self._heceler()
        self.olay, self.sayim = self._olaylar()
        self.popuplar = self._popuplar()
        self.kam = [960.0, 540.0, 1.0]
        self.ilk_soz = satirlar[0]["bas"]
        # sözsüz yerlerde konunun nesneleri arkadan geçit yapar
        self.gecit, uc = [], [(0.0, satirlar[0]["bas"])] + [(a["son"], b["bas"]) for a, b in zip(satirlar, satirlar[1:])] + [(satirlar[-1]["son"], sure)]
        for a, b in uc if self.konuklar and not sarki.get("ara") else []:
            if b - a > 3.5 and (not self.gecit or a - self.gecit[-1] > GECIT):
                self.gecit.append(a + 0.4)
        self.oyun = self._oyunlar(uc)
        # Soru bekleme penceresi: soru biter, "?" üst boş alanda görünür; pencere üç sınırdan
        # en erkeninde kapanır: (1) soru +2,5 sn, (2) cevap satırı -0,2 sn, (3) SORU SAHNESİ
        # (soru satırının oyunu) bittiği an. Böylece "?" sonraki ara/cevap sahnesinde hiç kalmaz.
        self.sorular = []
        _sayac = {}
        for _i, s in enumerate(self.s):
            _bi = s.get("bolum", 0)
            _li = _sayac.get(_bi, 0)
            _sayac[_bi] = _li + 1
            if "?" not in (s.get("metin") or ""):
                continue
            _son = float(s.get("son") or 0.0)
            _sonraki = float(self.s[_i + 1].get("bas") or (_son + 2.5)) if _i + 1 < len(self.s) else _son + 2.5
            _bas_pencere = max(float(s.get("bas") or 0.0), _son - 0.3)
            _son_pencere = min(_son + 2.5, _sonraki - 0.2)
            _soru_oyunu = next((x for x in self.oyun if x[2].get("bolum") == _bi and x[2].get("satir") == _li), None)
            if _soru_oyunu:
                _son_pencere = min(_son_pencere, _soru_oyunu[1])
            _son_pencere = max(_bas_pencere + 0.2, _son_pencere)
            self.sorular.append((_bas_pencere, _son_pencere))

    def _nesne_bul(self, k, soz=False):
        """Sözdeki kelime (soz) ya da bölüm dosyasındaki ad -> çizilebilen nesne."""
        if not soz and k in NESNELER:      # robotun çizdiği nesne, bölümdeki emojiden önce gelir
            return k
        ad = self.ek.get(k, k)
        if not soz and ad in NESNELER:
            return ad
        return ad if not soz and cizilir(ad) else kelime_nesnesi(k, self.ek)

    def _oyunlar(self, araliklar):
        """Zaman çizelgesi: hangi saniyede hangi oyun. Boş kalan yerlerde karakterler sahnede dans eder."""
        sayilan = {i for i, s in enumerate(self.s) if any(q["satir"] is s for q in self.sayim)}
        bas, es = self.oyuncular[0].ad, [o.ad for o in self.oyuncular[1:]]
        p = oyunlar.plan(self.s, self.q["bolumler"], self._nesne_bul, self.konuklar, sayilan, bas, es, self.konu, self.varyant)
        cizelge = []
        sayaclar = {}
        for i, (s, o) in enumerate(zip(self.s, p)):
            li = sayaclar.get(s["bolum"], 0)
            sayaclar[s["bolum"]] = li + 1
            if o:
                sonra = self.s[i + 1]["bas"] - 0.2 if i + 1 < len(self.s) else self.sure
                b = max(s["bas"] - 0.2, cizelge[-1][1] if cizelge else 0.0)
                cizelge.append((b, sonra if sonra - s["son"] < 1.8 else s["son"] + 0.7, dict(o, bolum=s["bolum"], satir=li)))
        # Sözsüz yerler: bölümün "ara" oyunları, yoksa hep birlikte halka, yürüyüş...
        ara = [oyunlar.coz(x, self._nesne_bul) for x in self.q.get("ara") or []]
        ara = [x for x in ara if x[0]] or [(x, self.konuklar[:1] if x == "sevin" else []) for x in oyunlar.ARA]
        tip = oyunlar.konu_tipi(self.konu)          # sözsüz aralar da konuya özel olsun: diş videosunda el-yıkama yakın planı yok
        ara = [(oyunlar.DIS_YEDEK[i % len(oyunlar.DIS_YEDEK)] if tip == "dis" and ad in oyunlar.EL_SAHNELERI else
                oyunlar.EL_YEDEK[i % len(oyunlar.EL_YEDEK)] if tip == "el" and ad in oyunlar.DIS_SAHNELERI else ad, ns)
               for i, (ad, ns) in enumerate(ara)]
        n, hep, vurus = 0, [bas, *es], 60 / self.q["bpm"]
        for a, b in araliklar:
            a, b = a + 0.7 if a else min(2.6, max(0.0, self.s[0]["bas"] - 0.4)), b - 0.2 if b < self.sure else b
            for g in self.gecit:
                if a <= g + 0.5 < b:
                    a = g + GECIT
            if b - a < 1.4 or self.gece:   # kısa sözsüz boşluklar da ara sahnesiz kalmasın (geçiş tutması)
                continue
            adet = max(1, round((b - a) / (8 * vurus)))
            for j in range(adet):
                ad, ns = ara[n % len(ara)]
                if ad != "dans":
                    k = n // len(ara) % len(hep)
                    x = a + (b - a) * j / adet
                    cizelge.append((x, a + (b - a) * (j + 1) / adet,
                                    dict(bolum=max(0, bisect.bisect_right(self.bolum, x) - 1), ad=ad, ns=ns, bas=hep[k], es=hep[:k] + hep[k + 1:], tek=n // len(ara), renk="", varyant=self.varyant)))
                n += 1
        return sorted(cizelge, key=lambda x: x[0])

    def oyun_bul(self, t):
        return next((x for x in self.oyun if x[0] <= t < x[1]), None)

    def _beat(self, o):
        li = o.get("satir", -1)
        return self.beatler.get((o.get("bolum", 0), li)) if li is not None and li >= 0 else None

    def _beat_sahne(self, o):
        bt = self._beat(o)
        return bt["background"] if bt and bt.get("background") in SAHNELER else self.q["bolumler"][o["bolum"]]["sahne"]

    def _kamera_uygula(self, c, kamera, u):
        """Beat kamerası: yumuşak Ken Burns (u: beat ilerlemesi 0-1).

        Zoom bandı 1.00-1.05 ile sınırlı: karakterler her karede %100 görünür,
        kenarlardan kesilme olmaz. Sabit crop/scale yok; her şey yavaş interpolasyon.
        """
        s, dx, dy = 1.0, 0.0, 0.0
        if kamera == "close-up":         # hafif yaklaşma (1.01 -> 1.05), sabit crop değil
            s = 1.01 + 0.04 * yumusak(u)
        elif kamera == "zoom in":        # Ken Burns: yavaşça yaklaş (1.00 -> 1.05)
            s = 1.00 + 0.05 * yumusak(u)
        elif kamera == "zoom out":       # Ken Burns: yavaşça uzaklaş (1.05 -> 1.00)
            s = 1.05 - 0.05 * yumusak(u)
        elif kamera == "pan left":
            s, dx = 1.02, 14 - 28 * u
        elif kamera == "pan right":
            s, dx = 1.02, -14 + 28 * u
        elif kamera == "low angle":
            s, dy = 1.04, 8
        if s != 1.0 or dx or dy:
            c.translate(960, 540)
            c.scale(s, s)
            c.translate(-960 + dx, -540 + dy)

    def _dondur(self, gi):
        """Bir önceki beat'in son karesini önbellekler (yumuşak geçiş için donmuş görüntü)."""
        if gi in self._gecis_img:
            return self._gecis_img[gi]
        a, b, o = self.oyun[gi]
        if self._gecis_sfc is None:
            self._gecis_sfc = skia.Surface.MakeRasterN32Premul(G, Y)
        pc = self._gecis_sfc.getCanvas()
        pc.clear(skia.ColorSetARGB(0, 0, 0, 0))
        bt = self._beat(o)
        kamera = bt["camera_angle"] if bt else "wide shot"
        self._kamera_uygula(pc, kamera, 1.0)
        oyunlar.ciz(o, pc, max(a, b - 0.02), b - a, b - a, self.vurus_no(b - 0.02),
                    math.exp(-4.5 * (self.vurus_no(b - 0.02) % 1)), *self.agiz(b - 0.02), self._beat_sahne(o))
        img = self._gecis_sfc.makeImageSnapshot()
        self._gecis_img = {gi: img}
        return img

    def _popuplar(self):
        """Anahtar kavram pop-up olayları: sayı/renk/nesne sözcüğü söylenince köşede büyük etiket belirir.

        Öncelik beat'in popup_label alanına (storyboard seçimi); kelime taraması yedek/ek olarak sürer.
        """
        out, son_an, son_kavram, n = [], -9.0, "", 0
        sayaclar = {}
        for s in self.s:
            bi = s.get("bolum", 0)
            li = sayaclar.get(bi, 0)
            sayaclar[bi] = li + 1
            bt = self.beatler.get((bi, li)) or {}
            etiket, tur = bt.get("popup_label") or "", bt.get("popup_tur") or ""
            if not etiket or not tur:
                continue
            a, b = float(s.get("bas") or 0.0), float(s.get("son") or 0.0)
            ad = renk = None
            if tur == "sayi":
                ad = f"sayi_{etiket}"
            elif tur == "renk":
                renk = RENK_SOZ.get(etiket.lower())
                if renk is None:
                    continue
            elif tur == "nesne":
                ad = kelime_nesnesi(etiket, self.ek) or etiket
            else:
                continue
            if a - son_an < 1.4 or (etiket == son_kavram and a - son_an < 4.0):
                continue
            out.append(dict(tur=tur, etiket=etiket, ad=ad, renk=renk,
                            bas=a - 0.05, son=max(b + 1.0, a + 2.2), yer=n % 4))
            son_an, son_kavram, n = a, etiket, n + 1
        for s in self.s:
            for k, a, b in s["k"]:
                w = k.lower().strip(".,!?;:\"")
                tur = etiket = ad = renk = None
                if w.isdigit() and 1 <= int(w) <= 10:
                    tur, etiket, ad = "sayi", w, f"sayi_{w}"
                elif w in SAYI_SOZ:
                    tur, etiket, ad = "sayi", str(SAYI_SOZ[w]), f"sayi_{SAYI_SOZ[w]}"
                elif w in RENK_SOZ:
                    tur, etiket, renk = "renk", w, RENK_SOZ[w]
                else:
                    nes = kelime_nesnesi(k, self.ek)
                    if nes:
                        tur, etiket, ad = "nesne", w, nes
                if not tur:
                    continue
                if a - son_an < 1.4 or (etiket == son_kavram and a - son_an < 4.0):
                    continue
                if tur == "sayi" and any(x["bas"] - 0.1 <= a < x["son"] for x in self.sayim):
                    continue          # sayma sahnesi sayıyı zaten büyük gösteriyor
                out.append(dict(tur=tur, etiket=etiket, ad=ad, renk=renk,
                                bas=a - 0.05, son=max(b + 1.0, a + 2.2), yer=n % 4))
                son_an, son_kavram, n = a, etiket, n + 1
        return out

    def _popup_ciz(self, c, t):
        """Pop-up etiketi: renkli çerçeveli beyaz rozet; solda ikon/renk topu, sağda büyük kelime. Pop-in ile belirir.

        Rozet daima ÜST köşelerde (gökyüzü alanı): asla karakterin yüzünün üstüne gelmez.
        """
        yerler = [(300, 255), (1620, 255)]
        for p in self.popuplar:
            if not (p["bas"] <= t < p["son"]):
                continue
            giris = esnek((t - p["bas"]) / 0.45)
            alfa = max(0.0, min(1.0, giris * yumusak((p["son"] - t) / 0.3)))
            if alfa <= 0.01:
                continue
            x, y = yerler[p["yer"] % 2]
            c.save()
            c.translate(x, y + 8 * math.sin(t * 2.4 + p["yer"] * 1.7))
            c.scale(max(0.05, giris), max(0.05, giris))
            c.saveLayerAlpha(None, int(255 * alfa))
            kutu(c, -170, -90, 340, 180, 50, dolgu(p["renk"] or "#ffb52e"))
            kutu(c, -158, -78, 316, 156, 42, dolgu("#ffffff"))
            c.save()
            c.translate(-94, 0)
            if p["tur"] == "renk":
                oval(c, 0, 0, 54, 54, dolgu(p["renk"]))
            elif p["ad"] and "kutu" in str(p["ad"]).lower():
                rc = p["renk"] or "#3d95f5"      # sade, doğru renkte kutu ikonu
                kutu(c, -36, -22, 72, 58, 9, dolgu(rc))
                kutu(c, -41, -37, 82, 18, 8, dolgu(koyu(rc, 0.72)))
                kutu(c, -7, -37, 14, 73, 6, dolgu("#ffffff", 150))
            else:
                c.scale(0.72, 0.72)
                nesne(c, p["ad"], t)
            c.restore()
            etiket = p["etiket"]
            etiket = ("İ" if etiket[:1] == "i" else "I" if etiket[:1] == "ı" else etiket[:1].upper()) + etiket[1:]
            boy = 58
            gen = yazi_gen(etiket, boy)
            if gen > 205:      # uzun etiket kutudan taşmasın
                boy = max(28, int(boy * 205 / gen))
            yazi(c, etiket, 62, 20, boy, "#2b2140", "#ffffff", 7)
            c.restore()
            c.restore()

    def _heceler(self):
        h = []
        for s in self.s:
            for k, a, b in s["k"]:
                p = hecele(k)
                for i, x in enumerate(p):
                    h.append((a + (b - a) * i / len(p), a + (b - a) * (i + 1) / len(p), hece_agzi(x)))
        return h

    def _olaylar(self):
        """Söylenen kelimeye göre beliren nesneler ve sayma sahneleri."""
        olay, sayim, yer = [], [], 0
        say = self.ek.get(self.q.get("say"), self.q.get("say"))
        for s in self.s:
            kel, sayilan = [k[0] for k in s["k"]], set()
            for j, (k, a, b) in enumerate(s["k"]):
                sayi = sayi_oku(kel, j, self.ek) if say else None
                if sayi:
                    n, nes, yeri = sayi
                    nes = nes or say
                    sayilan.add(yeri)
                    o = sayim[-1] if sayim and sayim[-1]["satir"] is s and sayim[-1]["nes"] == nes else None
                    geri = bool(o and o["n"] == n + 1)              # beş, dört, üç...
                    sayim.append(dict(n=n, nes=nes, bas=a, son=s["son"] + 1.6, satir=s, geri=geri,
                                      ust=o["ust"] if geri else n, devam=bool(o and o["n"] == n - 1)))
                    continue
                if j in sayilan:
                    continue
                if sayim and sayim[-1]["geri"] and sayim[-1]["n"] == 1 and kelime_hareketi(k) == "ufle":
                    sayim.append(dict(sayim[-1], n=0, bas=a, son=s["son"] + 0.8, satir=s))      # hepsi söndü
                ad = kelime_nesnesi(k, self.ek)
                if ad == "disfircasi":                       # fırça: diş bağlamında (satır ya da şarkı bütünü) diş fırçası, yoksa boya fırçası
                    if dis_baglam(kel) or self.dis_sarki:
                        rn = satir_firca_rengi(kel[: j + 1])
                        if rn:
                            ad = renkli_firca(rn)
                    else:
                        ad = firca_nesnesi(kel[: j + 1])
                sn = self.q["bolumler"][s["bolum"]]["sahne"]
                if not ad or (say and ad == say) or ad in SAHNEDE_VAR.get(sn, ()):
                    continue
                var = next((o for o in olay if o["ad"] == ad and a - o["vur"][-1] < 5.0 and o["son"] > a - 0.4), None)
                if var:
                    var["vur"].append(a)
                    var["son"] = max(var["son"], s["son"] + 0.7, a + 2.4)
                else:
                    yer += sn == "gece" and yer % 4 == 0        # sol üstte ay var
                    olay.append(dict(ad=ad, bas=a - 0.05, son=max(s["son"] + 0.7, a + 2.6), vur=[a], yer=yer % 4))
                    yer += 1
        for i, a in enumerate(sayim[:-1]):
            a["son"] = min(a["son"], sayim[i + 1]["bas"])
        return olay, sayim

    def vurus_no(self, t):
        i = max(0, min(len(self.v) - 2, bisect.bisect_right(self.v, t) - 1))
        return i + (t - self.v[i]) / (self.v[i + 1] - self.v[i])

    def satir(self, t):
        """Ekranda durması gereken satır."""
        for i, s in enumerate(self.s):
            bas = s["bas"] - 0.7
            if i:
                bas = max(bas, min(self.s[i - 1]["son"] + 0.12, s["bas"] - 0.12))
            son = s["son"] + 0.9
            if i + 1 < len(self.s):
                n = self.s[i + 1]
                son = min(son, max(n["bas"] - 0.7, min(s["son"] + 0.12, n["bas"] - 0.12)))
            if bas <= t < son:
                return i, s, bas, son
        return None

    def agiz(self, t):
        for a, b, tur in self.heceler:
            if a - 0.02 <= t < b:
                q = max(0.0, (t - a) / max(0.05, b - a))
                return tur, 0.35 + 0.65 * math.sin(math.pi * min(1, q * 0.9 + 0.1)) ** 0.6
        return "kapali", 0.0

    def hareket(self, t):
        """(hareket, başladığından beri geçen süre)"""
        for i, s in enumerate(self.s):
            bitis = self.s[i + 1]["bas"] - 0.25 if i + 1 < len(self.s) else s["son"] + 1.0
            bitis = min(bitis, s["son"] + 1.6)
            if s["bas"] - 0.15 <= t < bitis:
                dis_satir = dis_baglam([w[0] for w in s["k"]]) or self.dis_sarki
                son = None
                for k, a, b in s["k"]:
                    h = kelime_hareketi(k)
                    if h == "fircala" and not dis_satir:   # boya bağlamında dans pozu diş fırçası tutmaz
                        continue
                    if h and (son is None or t >= a - 0.12):
                        son = (h, t - a)
                return son or (None, 0)
        # sözsüz yer: dört vuruşta bir değişen dans
        if self.gece or t > self.sure - 1.5:
            return None, 0
        vn = self.vurus_no(t)
        return ("sallan", "zipla", "alkis", "don")[int(vn // 4) % 4], (vn % 4) * 60 / self.q["bpm"]

    def kare(self, c, t):
        b = bisect.bisect_right(self.bolum, t) - 1
        nakarat = self.q["bolumler"][b]["tur"] == "nakarat"
        vn = self.vurus_no(t)
        v = math.exp(-4.5 * (vn % 1))
        st = self.satir(t)
        har, ht = self.hareket(t)
        tur, acik = self.agiz(t)
        # sayım varsa geniş plan; yoksa satırlara göre yakın/geniş plan
        say = next((s for s in self.sayim if s["bas"] - 0.05 <= t < s["son"]), None)
        oyun = self.oyun_bul(t)
        if oyun:                                         # söz canlandırılıyor: dans yok, sahne oyunundur
            o = oyun[2]
            bt = self._beat(o)
            kamera = bt["camera_angle"] if bt else "wide shot"
            u = (t - oyun[0]) / max(0.1, oyun[1] - oyun[0])
            c.save()
            self._kamera_uygula(c, kamera, u)
            oyunlar.ciz(o, c, t, t - oyun[0], oyun[1] - oyun[0], vn, v, tur, acik, self._beat_sahne(o))
            c.restore()
            # Yumuşak geçiş: beat başında önceki beat'in donmuş karesi 0,35 sn'de eriyerek kaybolur.
            if oyun[0] > 0.05 and t - oyun[0] < 0.35:
                gi = next((k for k, x in enumerate(self.oyun) if x is oyun), -1)
                if gi > 0 and self.oyun[gi - 1][1] > oyun[0] - 0.6:
                    img = self._dondur(gi - 1)
                    boyama = skia.Paint()
                    boyama.setAlpha(int(255 * (1 - (t - oyun[0]) / 0.35)))
                    c.save()
                    c.drawImage(img, 0, 0, paint=boyama)
                    c.restore()
            self._popup_ciz(c, t)
            self._soru_ciz(c, t)
            self._ovgu_ciz(c, t, st)
            self.yazilar(c, t, st)
            return
        i = st[0] if st else 0
        hedef = [960, 540, 1.0]
        if not say and st and not nakarat and len(self.oyuncular) > 1:
            # Safe zone: zoom ≤1.05, merkez banda çekilir (kenar kesilmesi yok).
            hedef = [[960, 540, 1.0], [min(max(self.oyuncular[0].x, 900), 1020), 520, 1.05],
                     [920, 535, 1.03], [1000, 535, 1.05]][i % 4]
        elif nakarat and not say:
            hedef = [960 + 26 * math.sin(vn * math.pi / 8), 535, 1.045]
        elif say:
            hedef = [960, 505, 0.90]                     # üstte sayma ekranına yer aç (hafif geniş)
        h = 1 - math.exp(-2.6 / FPS)
        self.kam = [a + (q - a) * h for a, q in zip(self.kam, hedef)]

        def cizdir(bn):
            sh = sahne(self.q["bolumler"][bn]["sahne"])
            c.save()
            kx, ky, z = self.kam
            c.translate(G / 2, Y / 2)
            c.scale(z, z)
            c.translate(-kx, -ky)
            sh.ciz(c, t, v)
            self.gecit_ciz(c, t, vn)
            sira = sorted(self.oyuncular, key=lambda o: o.y)
            for o in sira:
                o.ciz(c, self.pozlar[o.i])
            sh.on(c, t, v)
            c.restore()

        gece = self.q["bolumler"][b]["sahne"] == "gece"
        self.pozlar = {}
        for o in self.oyuncular:
            if o.i == 0 or nakarat:
                a, k = tur, acik
            else:
                a, k = "kapali", 0.0
            # arkadaşlar hareketi yarım vuruş arkadan taklit eder
            self.pozlar[o.i] = o.guncelle(t, vn - 0.06 * o.i, har if (o.i == 0 or nakarat or ht > 0.25) else None, ht, a, k, gece)
        if st:                                            # dans anında elde fırça: rengi sözden ("pembe fırça" -> pembe)
            rn = satir_firca_rengi([w[0] for w in st[1]["k"]])
            if rn:
                for pz in self.pozlar.values():
                    if pz.el == "firca":
                        pz.el_renk = RENK_HEX.get(rn, "")
        gec = t - self.bolum[b]
        if b and gec < 0.6 and not self.oyun_bul(self.bolum[b] - 0.05) and self.q["bolumler"][b]["sahne"] != self.q["bolumler"][b - 1]["sahne"]:
            cizdir(b - 1)
            p = skia.Path()
            p.addCircle(G / 2, 560, 1220 * yumusak(gec / 0.6))
            c.save()
            c.clipPath(p, True)
            cizdir(b)
            c.restore()
        else:
            cizdir(b)
        if say:
            self.say_ciz(c, t, say)
        else:
            self.nesneler(c, t, vn)
            self._popup_ciz(c, t)
            self._soru_ciz(c, t)
            self._ovgu_ciz(c, t, st)
        self.yazilar(c, t, st)

    def yazilar(self, c, t, st):
        """Sözler başlamadan şarkının adı, sonra sözler. Girişte (selamlama) başlık kartı çıkmaz: selamlama altyazısı hemen görünür."""
        b = bisect.bisect_right(self.bolum, t) - 1
        giriste = 0 <= b < len(self.q["bolumler"]) and self.q["bolumler"][b]["tur"] == "giris"
        bitis = min(3.2, self.ilk_soz - 0.8)   # şarkı adı kartı uzun durmasın; ilk söz erken ekranda olsun
        if not giriste and bitis > 1.2 and t < bitis + 0.4:
            afis(c, self.q["ad"], 985, 92, self.renk, (t - 0.5) / 0.7 if t < bitis else (1 - (t - bitis) / 0.25) * 0.3)
        elif st:
            self.soz(c, t, st)

    def gecit_ciz(self, c, t, vn):
        bas = next((a for a in self.gecit if a <= t < a + GECIT), None)
        if bas is None:
            return
        for i in range(3):
            x = G + 260 + i * 460 - (t - bas) / GECIT * (G + 520 + 920)       # emoji hayvanlar sola bakar
            if -260 < x < G + 260:
                h = abs(math.sin(math.pi * vn + i * 1.1))
                oval(c, x, ZEMIN - 78, 120 - 26 * h, 17, dolgu("#1d3b2a", 60))
                c.save()
                c.translate(x, ZEMIN - 225 - 46 * h)
                c.rotate(5 * math.sin(math.pi * vn + i))
                c.scale(1.28, 1.28)
                nesne(c, self.konuklar[i % len(self.konuklar)], t + i)
                c.restore()

    def _soru_ciz(self, c, t):
        """Soru bekleme anı: üst boş alanda parlayan soru işareti (nabız gibi atar) + 3 geri sayım noktası.

        "?" ve noktalar karakter kafalarının üstünde, ekranın üst boş alanında durur;
        pencere cevap sahnesi başlamadan kapanır (aile yüzü/sahne temiz kalır).
        """
        aralik = next((a for a in self.sorular if a[0] <= t < a[1]), None)
        if aralik is None:
            return
        bas_z, son_z = aralik
        u = (t - bas_z) / max(0.1, son_z - bas_z)
        renkler = ("#ffb52e", "#ff8fb3", "#7df0c8")
        c.save()
        c.translate(960, 175)
        c.rotate(5 * math.sin(t * 2.2))
        for katman, boy in ((0, 265), (1, 235), (2, 205)):
            c.saveLayerAlpha(None, 70 if katman < 2 else 255)
            s = (1 + 0.10 * math.sin(t * 7)) if katman == 2 else 1.0
            c.scale(s, s)
            yazi(c, "?", 0, 110, boy, renkler[(int(t * 2) + katman) % 3] if katman == 2 else "#ffffff", "#2b2140", boy * 0.09)
            c.restore()
        c.restore()
        dolu = int(u * 3.99)
        for k in range(3):
            x = 960 + (k - 1) * 74
            oval(c, x, 345 + 10 * math.sin(t * 5 + k * 1.3), 17, 17, dolgu("#ffd84a" if k <= dolu else "#ffffff"))

    def _ovgu_ciz(self, c, t, st):
        """Övgü satırı başında karakterlerin çevresinde yıldız patlaması (coşkulu tebrik anı)."""
        if not st:
            return
        metin = (st[1].get("metin") or "").lower()
        if not any(w in metin for w in ("evet", "harika", "aferin", "bravo", "süper", "yaşasın")):
            return
        gecen = t - st[2]
        if gecen < 0 or gecen > 1.3:
            return
        for i in range(10):
            s = esnek((gecen - i * 0.06) / 0.35)
            if s <= 0.01:
                continue
            aci = i * (2 * math.pi / 10) + t * 1.1
            r = 300 + 45 * math.sin(t * 5 + i * 1.7)
            x, y = 960 + r * math.cos(aci), 470 + r * 0.52 * math.sin(aci)
            c.save()
            c.translate(x, y)
            c.rotate(math.degrees(t * 1.5 + i))
            c.scale(0.85 * s, 0.85 * s)
            nesne(c, "yildiz", t + i * 0.13)
            c.restore()

    def nesneler(self, c, t, vn):
        yerler = [(300, 285), (1620, 285)]      # daima üst köşeler (yüzlerin üstüne gelmez)
        for o in self.olay:
            if not o["bas"] <= t < o["son"]:
                continue
            s = esnek((t - o["bas"]) / 0.55)
            if t > o["son"] - 0.25:
                s = yumusak((o["son"] - t) / 0.25)
            son = max((q for q in o["vur"] if q <= t), default=o["bas"])
            s *= 1.3 if o["ad"] in self.ek.values() else 1.0
            s *= 1.12 + 0.22 * math.exp(-7 * (t - son)) * (len(o["vur"]) > 1)
            x, y = yerler[o["yer"] % 2]
            c.save()
            c.translate(x, y + 12 * math.sin(t * 2.6 + o["yer"]))
            c.rotate(5 * math.sin(math.pi * vn))
            c.scale(s, s)
            oval(c, 0, 0, 190, 190, isik("#ffffff", "#ffffff", 0, 0, 190, 190, 0))
            nesne(c, o["ad"], t)
            c.restore()

    def say_ciz(self, c, t, s):
        """Sayma ekranı: solda büyük rakam ve adı, sağda tek tek beliren o kadar nesne."""
        n, ust, nes = s["n"], s["ust"], s["nes"]
        if n:
            o = esnek((t - s["bas"]) / 0.45)
            c.save()
            c.translate(215, 165)
            c.scale(1.45 * o, 1.45 * o)
            c.rotate(5 * math.sin(t * 5))
            nesne(c, f"sayi_{n}", t)
            c.restore()
            yazi(c, SAYI_AD[n], 215, 398, 88 * min(1, max(0.01, o)), SAYI_RENK[(n - 1) % 10], "#ffffff", 20)
        if nes == "parmak" and n <= 5:
            z = 1.35 * (1 + 0.16 * math.exp(-6 * (t - s["bas"])))
            c.save()
            c.translate(1010, 190)
            c.scale(z, z)
            oval(c, 0, 0, 190, 170, isik("#ffffff", "#ffffff", 0, 0, 185, 215, 0))
            nesne(c, f"parmak_{n}", t)
            c.restore()
            return
        mumlu = nes == "mum"
        ara = min(150 if mumlu else 232, 1240 / ust)
        z = (0.98 if mumlu else 1.08) * min(1, ara / (125 if mumlu else 200))
        y = 128 if mumlu else 142
        if mumlu:
            self.pasta(c, 1060, 200, ara * max(ust, 2) + 90)
        for i in range(ust):
            q = 1.0
            if not s["geri"] and (i == n - 1 or not s["devam"]):
                q = esnek((t - s["bas"] - (0 if s["devam"] else (0.05 if mumlu else 0.13) * i)) / (0.3 if mumlu else 0.45))
            if q <= 0.01:
                continue
            x = 1060 + (i - (ust - 1) / 2) * ara
            c.save()
            c.translate(x, y + (0 if mumlu else 7 * math.sin(t * 4 + i)))
            c.scale(z * q, z * q)
            if mumlu:
                nesne(c, "mum" if i < n else "mum_sonuk", t + i)
            else:
                oval(c, 0, 0, 150, 150, isik("#ffffff", "#ffffff", 0, 0, 150, 215, 0))
                if i >= n:
                    c.saveLayerAlpha(None, 70)
                nesne(c, nes, t + i * 0.4)
                if i >= n:
                    c.restore()
            c.restore()
            if ust > 1 and not s["geri"] and not mumlu:
                yazi(c, str(i + 1), x, y + 164, 78 * min(1, q), SAYI_RENK[i % 10], "#ffffff", 18)

    def pasta(self, c, x, y, g):
        """Mumların altındaki uzun doğum günü pastası."""
        kutu(c, x - g / 2, y, g, 106, 26, dolgu("#f3b06b"))
        kutu(c, x - g / 2 + 4, y + 62, g - 8, 13, 6, dolgu("#fff1d6"))
        kutu(c, x - g / 2 - 8, y - 14, g + 16, 44, 22, dolgu("#ff9ec4"))
        k = max(3, int(g / 52))
        for i in range(k):
            oval(c, x - g / 2 + g * (i + 0.5) / k, y + 24, g / k * 0.36, 17 + 9 * (i % 2), dolgu("#ff9ec4"))
        kutu(c, x - g / 2 - 46, y + 100, g + 92, 20, 10, dolgu("#ffffff"))

    def soz(self, c, t, st):
        """Karaoke altyazı: ekranda o an söylenen 2-3 kelimelik öbek; aktif kelime vurgulu,
        geçmiş kelimeler renkli, gelecek beyaz. Pencere kelime zamanlarıyla kayar."""
        i, s, bas, son = st
        boy = 82
        kel = s["k"]                       # (kelime, bas, son) — hizala zamanları
        aktif = 0
        for j, (k, a, b) in enumerate(kel):
            if t >= a - 0.03:
                aktif = j
        bas_i = max(0, min(aktif - 1, len(kel) - 3)) if len(kel) > 3 else 0
        pencere = kel[bas_i:bas_i + 3]
        bosluk = yazi_gen(" ", boy) + boy * 0.28
        top = sum(yazi_gen(k[0], boy) for k in pencere) + bosluk * max(0, len(pencere) - 1)
        if top > 1660:
            boy *= 1660 / top
            bosluk = yazi_gen(" ", boy) + boy * 0.28
            top = sum(yazi_gen(k[0], boy) for k in pencere) + bosluk * max(0, len(pencere) - 1)
        o = min(1, (t - bas) / 0.18, (son - t) / 0.12)
        x = G / 2 - top / 2
        renk = SOZ_RENK[s["bolum"] % 4]
        c.save()
        c.translate(0, 18 * (1 - o))
        if o < 1:
            c.saveLayerAlpha(None, int(255 * max(0, o)))
        for jj, ((k, a, b), g) in enumerate(zip(pencere, [yazi_gen(k[0], boy) for k in pencere])):
            j = bas_i + jj
            c.save()
            sirada = j == aktif
            z = 1.0
            if sirada:
                z = 1 + 0.13 * yumusak((t - a + 0.03) / 0.09)
            c.translate(x + g / 2, 1012 - (10 if sirada else 0))
            c.scale(z, z)
            yazi(c, k, 0, 0, boy, renk if j <= aktif else "#ffffff", "#2b2140", boy * 0.24)
            c.restore()
            x += g + bosluk
        if o < 1:
            c.restore()
        c.restore()

    def yaz(self, yol, bildir=None):
        y = Yazici(yol)
        n = int(round(self.sure * FPS))
        for f in range(n):
            t = f / FPS
            c = y.yuzey.getCanvas()
            self.kare(c, t)
            iris(c, min(t / 0.7, (self.sure - t) / 0.7))
            y.kare()
            if bildir and f % (FPS * 20) == 0:
                bildir(f / n)
        y.bitir()
        return n


def _iki_satir(m, boy):
    """Uzun yazıyı en dengeli yerden ikiye böler; kısa yazı tek satır kalır."""
    k = m.split()
    if yazi_gen(m, boy) <= 1640 or len(k) < 2:
        return [k]
    i = min(range(1, len(k)), key=lambda i: max(yazi_gen(" ".join(k[:i]), boy), yazi_gen(" ".join(k[i:]), boy)))
    return [k[:i], k[i:]]


def acilis(yol, metin, ekip, sure, sn="disko", ust=None, nesneler=()):
    """Video başı ve sonu kartları. Başta: kanal adı, konunun nesneleri ve merak cümlesi."""
    y = Yazici(yol)
    oy = yerlesim(ekip)
    har = {0: "elsalla", 1: "zipla", 2: "elsalla", 3: "alkis", 4: "elsalla"}
    boy = 118
    satir = _iki_satir(metin, boy)
    boy = min(boy, *(boy * 1700 / max(1, yazi_gen(" ".join(s), boy)) for s in satir))
    bos = yazi_gen(" ", boy)
    for f in range(int(round(sure * FPS))):
        t = f / FPS
        c = y.yuzey.getCanvas()
        vn = t * 2
        sh = sahne(sn)
        sh.ciz(c, t, math.exp(-4 * (vn % 1)))
        for i, ad in enumerate(list(nesneler)[:2]):
            s = esnek((t - 0.15 - i * 0.2) / 0.6)
            if s > 0.02:
                c.save()
                c.translate([250, G - 250][i], 262 + 14 * math.sin(t * 3 + i * 2))
                c.rotate(6 * math.sin(t * 2.4 + i))
                c.scale(1.45 * s, 1.45 * s)
                oval(c, 0, 0, 175, 175, isik("#ffffff", "#ffffff", 0, 0, 175, 200, 0))
                nesne(c, ad, t)
                c.restore()
        for o in sorted(oy, key=lambda o: o.y):
            p = o.guncelle(t, vn, har[o.i], t, "a" if o.i == 0 else "e", 0.6 + 0.3 * math.sin(t * 9 + o.i), sn == "gece")
            o.ciz(c, p)
        sh.on(c, t, 0)
        if ust:
            afis(c, ust, 108, 70, "#7b5cff", t / 0.5)
        n = 0
        for j, kel in enumerate(satir):
            x = G / 2 - (sum(yazi_gen(k, boy) for k in kel) + bos * (len(kel) - 1)) / 2
            yer = 1006 - (len(satir) - 1 - j) * boy * 1.12
            for k in kel:
                g = yazi_gen(k, boy)
                s = esnek((t - 0.35 - n * 0.1) / 0.6)
                if s > 0.02:
                    c.save()
                    c.translate(x + g / 2, yer + 5 * math.sin(t * 4 + n))
                    c.scale(s, s)
                    yazi(c, k, 0, 0, boy, SOZ_RENK[n % 4], "#2b2140", boy * 0.23)
                    c.restore()
                x += g + bos
                n += 1
        iris(c, min(t / 0.5, (sure - t) / 0.5))
        y.kare()
    y.bitir()
