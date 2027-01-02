"""Şarkıyı animasyonlu klibe çevirir: dans, dudak eşlemesi, sözler, sahne ve kamera."""
import bisect
import math
import random
import subprocess

import skia

from . import oyunlar
from . import video_kalite as vk
from .cizim import RENK_HEX, Poz, cizilir, dolgu, isik, karakter_ciz, nesne, oval, yazi, yazi_gen, kutu, koyu, NESNELER, SAYI_RENK
from .etkilesim import (SORU, etkileşimli_mi as _etkilesimli,
                        pencere as _question_pencere, satirlari_isaretle as _satirlari_isaretle,
                        tur as _etkilesim_tur)
from .sahneler import G, SAHNELER, Y, ZEMIN, sahne
from .sozler import _duz, dis_baglam, firca_nesnesi, hece_agzi, hecele, kelime_hareketi, kelime_nesnesi, renkli_firca, satir_firca_rengi, sayi_oku
from .kalite_kurallari import (MAX_ZOOM, MIN_ZOOM, POPUP_POSITIONS, POPUP_WIDTH, POPUP_HEIGHT, QUESTION_MARK_POS,
                               KaliteKuraliHatasi, kamera_merkezi_kilitle, klip_render_kontrolu)

# Kare hızı video_kalite.py'den gelir (varsayılan 50). Zamanlama saniye cinsindendir;
# yumuşatma katsayıları `exp(-hız / FPS)` olduğu için FPS ile birlikte doğru ölçeklenir.
FPS = vk.cikis_fps()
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
        # Süper örnekleme: sahne SSAA katı büyük yüzeye çizilir, ffmpeg LANCZOS ile
        # 1080p'ye indirir. Tuval bir kez ölçeklenir; çizim kodu 1920x1080
        # koordinatında kalır (save/restore dengeli olduğu için dönüşüm kalıcıdır).
        gw, gh = vk.yuzey_boyu()
        self.yuzey = skia.Surface(gw, gh)
        self.yuzey.getCanvas().scale(vk.SSAA, vk.SSAA)
        piksel = "bgra" if self.yuzey.imageInfo().colorType() == skia.kBGRA_8888_ColorType else "rgba"
        self.s = subprocess.Popen(vk.komut(yol, piksel), stdin=subprocess.PIPE)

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

    def ciz(self, c, p, olcek=None):
        c.save()
        s = self.donus
        c.translate(self.x, 0)
        c.scale(s if abs(s) > 0.06 else 0.06, 1)
        karakter_ciz(c, self.ad, 0, self.y, self.olcek if olcek is None else olcek, p)
        c.restore()


# Karakter güvenli bölgesi: kenar sütunları ve altyazı bandı boş kalır.
SAFE_X = (320, 1600)          # 1920 genişlikte karakter merkezlerinin girebileceği alan
X_SPACING = 300               # iki karakterin merkezi en az bu kadar ayrı olur (ölçek 1.0'da)
ALTYAZI_BANDI = 980           # bu çizginin altına karakter ayağı inmez


def _aralik_duzelt(oyuncular):
    """Karakterler birbirinin arkasına tamamen saklanmasın.

    - Merkezler arası en az ``X_SPACING * ölçek`` olacak şekilde yatay aralık açılır.
    - Hepsi güvenli bölgede kalır; sığmıyorsa ölçekler orantılı küçültülür.
    - Hiçbir karakter altyazı bandının altına inmez.
    """
    if not oyuncular:
        return oyuncular
    for o in oyuncular:
        o.y = min(o.y, ALTYAZI_BANDI)
    sira = sorted(oyuncular, key=lambda o: o.x)
    # soldan sağa: gereken en küçük aralığı koru
    for i in range(1, len(sira)):
        onceki, simdiki = sira[i - 1], sira[i]
        gerek = X_SPACING * max(0.55, min(onceki.olcek, simdiki.olcek))
        if simdiki.x - onceki.x < gerek:
            simdiki.x = onceki.x + gerek
    tasma = sira[-1].x - SAFE_X[1]
    if tasma > 0:                       # sağa taştıysa topluca sola çek
        for o in sira:
            o.x -= tasma
    tasma = SAFE_X[0] - sira[0].x
    if tasma > 0:                       # sola taştıysa topluca sağa çek
        for o in sira:
            o.x += tasma
    tasma = sira[-1].x - SAFE_X[1]
    if tasma > 0:                       # hâlâ sığmıyorsa ölçekleri küçült
        k = max(0.55, (SAFE_X[1] - SAFE_X[0]) / max(1.0, sum(X_SPACING * max(0.55, o.olcek) for o in sira) or 1.0))
        if k < 1.0:
            for o in sira:
                o.olcek *= k
            return _aralik_duzelt(oyuncular)
    return oyuncular


def yerlesim(ekip):
    """Şarkıcı ortada, arkadaşlar yanlarda; aralık ve güvenli bölge korunur."""
    n = len(ekip)
    yer = {1: [], 2: [(1430, 0.86)], 3: [(490, 0.86), (1430, 0.86)], 4: [(560, 0.84), (1360, 0.84), (360, 0.68)],
           5: [(590, 0.82), (1330, 0.82), (360, 0.68), (1560, 0.68)]}[min(5, max(1, n))]
    o = [Oyuncu(ekip[0], 960 if n != 2 else 640, ZEMIN + 6, 0.97, 0)]
    for i, (x, s2) in enumerate(yer, 1):
        o.append(Oyuncu(ekip[i], x, ZEMIN - 24 - (22 if s2 < 0.8 else 0), s2, i))
    return _aralik_duzelt(o)


# Araç içi sahnelerde karakterler bir tık küçük çizilir: başları tavanın altında,
# ayakları torpidonun arkasında kalır (arabanın üstünde duruyor görüntüsü olmaz).
SAHNE_KARAKTER_OLCEK = {"araba": 0.9, "otopark": 0.96}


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
        _satirlari_isaretle(sarki, self.s)
        # Doğrudan Klip kullanımında da beat/popup metadata'sı vardır;
        # montaj.video dışındaki render yolu storyboard'suz çalışamaz.
        if not any(x.get("beatler") for x in sarki.get("bolumler") or []):
            from .storyboard import storyboard_uret
            wrapper = dict(sarki, sarkilar=[sarki], konu=konu or sarki.get("konu") or "",
                           nesneler=nesneler or sarki.get("nesneler") or {},
                           kapak_nesneler=list(konuklar or []))
            storyboard_uret(wrapper)
        self.oyuncular = yerlesim([sarki["bas"], *sarki["ekip"]][:5])
        # Doğrudan Klip çağrısında varyant storyboard'dan farklı verilebilir;
        # saklı planı da aynı tohumla güncelle so render metadata'sı ayrışmasın.
        for x in sarki.get("bolumler") or []:
            for o in x.get("oyun_plan") or []:
                if o:
                    o["varyant"] = self.varyant
        self.gece = all(b["sahne"] in ("gece",) for b in sarki["bolumler"])
        # Bölüm sınırları. Klon anonsunda giriş/veda satırları şarkıya dahil
        # değildir; bu boş bölümler görsel zaman çizelgesine de uydurulmaz.
        # ``satirlar`` orijinal bölüm indekslerini taşıdığı için boş bölümleri
        # atlayıp orijinal indeksleri ayrıca saklıyoruz. Normal planda bütün
        # bölümler satırlı olduğu için önceki sınır algoritması aynı kalır.
        self._bolum_indeksleri = []
        for b, x in enumerate(sarki["bolumler"]):
            if any(s.get("bolum") == b for s in satirlar):
                self._bolum_indeksleri.append(b)
        if not self._bolum_indeksleri:
            self._bolum_indeksleri = list(range(len(sarki["bolumler"])))
        self.bolum = []
        for b in self._bolum_indeksleri:
            ilk = next(s for s in satirlar if s.get("bolum") == b)
            self.bolum.append(0.0 if not self.bolum else max(self.bolum[-1] + 0.5, ilk["bas"] - 0.45))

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
        # Q3: eski sorularda 2.5 sn, işaretli etkileşimli görevlerde gerçek
        # 3.0 sn pencere. Zamanlama yetersizse kalite kapısı render'ı durdurur;
        # pencereyi kısaltarak kuralı sessizce gevşetmiyoruz.
        self.sorular = []
        for _s in self.s:
            if "?" not in str(_s.get("metin") or _s.get("spoken_text") or ""):
                continue
            _pencere = _question_pencere(_s)
            self.sorular.append((_pencere["bas"], _pencere["son"]))

    def _bolum_indeks(self, zaman_indeksi):
        """Zaman çizelgesi indeksini orijinal plan bölüm indeksine çevirir."""
        if not self._bolum_indeksleri:
            return 0
        return self._bolum_indeksleri[max(0, min(int(zaman_indeksi), len(self._bolum_indeksleri) - 1))]

    def _nesne_bul(self, k, soz=False):
        """Sözdeki kelime (soz) ya da bölüm dosyasındaki ad -> çizilebilen nesne."""
        from .kalite_kurallari import mevsim_tema
        from .sozler import _kis_nesnesi
        mevsim = mevsim_tema(self.q)
        if not soz and k in NESNELER:      # robotun çizdiği nesne, bölümdeki emojiden önce gelir
            return _kis_nesnesi(k) if mevsim == "kis" else k
        ad = self.ek.get(k, k)
        if not soz and ad in NESNELER:
            return _kis_nesnesi(ad) if mevsim == "kis" else ad
        return ad if not soz and cizilir(ad) else kelime_nesnesi(k, self.ek, mevsim)

    def _oyunlar(self, araliklar):
        """Zaman çizelgesi: hangi saniyede hangi oyun. Boş kalan yerlerde karakterler sahnede dans eder."""
        sayilan = {i for i, s in enumerate(self.s) if any(q["satir"] is s for q in self.sayim)}
        bas, es = self.oyuncular[0].ad, [o.ad for o in self.oyuncular[1:]]
        # Storyboard'un sakladığı yapılandırılmış plan render'ın tek kaynağıdır.
        # Eski JSON'larda plan alanı yoksa aynı ortak üreticiyle yedek plan
        # oluşturulur; render ayrı bir ``oyunlar.plan`` çağrısıyla farklılaşmaz.
        from .sozler import kanonik_plan, nesne_listesi_birlestir
        yedek = None
        if any(not isinstance(x.get("oyun_plan"), list) for x in self.q["bolumler"]):
            wrapper = dict(self.q, sarkilar=[self.q], konu=self.konu or self.q.get("konu") or "",
                           nesneler=self.ek, kapak_nesneler=self.konuklar,
                           kimlik=self.q.get("kimlik") or self.q.get("ad") or "",
                           baslik=self.q.get("baslik") or self.q.get("ad") or "")
            yedek = kanonik_plan(wrapper, self.q, bas=bas, es=es, varyant=self.varyant)
        kanonik = {}
        for bi, x in enumerate(self.q["bolumler"]):
            parca = x.get("oyun_plan")
            if not isinstance(parca, list):
                parca = yedek[bi] if yedek is not None and bi < len(yedek) else []
            for li, o in enumerate(parca):
                kanonik[(bi, li)] = o

        cizelge = []
        sayaclar = {}
        for i, s in enumerate(self.s):
            bi = s.get("bolum", 0)
            li = sayaclar.get(bi, 0)
            sayaclar[bi] = li + 1
            o = kanonik.get((bi, li))
            # Sayma overlay'i ve açık/örtük dans, özel oyun aralığı açmaz.
            if i in sayilan or not o or o.get("ad") in (None, "dans"):
                o = None
            else:
                o = dict(o)
            bt = self.beatler.get((bi, li))
            if o and bt and bt.get("prop") and oyunlar.OYUNLAR.get(o.get("ad"), (None, None, False))[2]:
                # semantic prop, storyboard'da da aynı yardımcıyla birleştirildi;
                # burada tekrar eklenmez (emoji/anahtar yüzey farkı dahil).
                ns = nesne_listesi_birlestir(o.get("ns"), bt["prop"], self._nesne_bul)
                o = dict(o, ns=ns)
            if o:
                soru = "?" in (s.get("metin") or "")
                sonraki_bas = self.s[i + 1]["bas"] if i + 1 < len(self.s) else self.sure
                if soru:
                    # Soru sahnesi, işaretin gösterileceği tam 2.5 sn boyunca
                    # aynı oyun/arka planda kalır; ara sahne pencereyi bölmez.
                    b = max(s["bas"] - 0.2, cizelge[-1][1] if cizelge else 0.0)
                    sonra = min(self.sure, _question_pencere(s)["son"])
                else:
                    # Önceki satır soruyorsa cevap sahnesi beklemeden önce açılmaz.
                    onceki_soru = i > 0 and "?" in (self.s[i - 1].get("metin") or "")
                    b = max(s["bas"] if onceki_soru else s["bas"] - 0.2,
                            cizelge[-1][1] if cizelge else 0.0)
                    sonra = sonraki_bas - 0.2 if i + 1 < len(self.s) else self.sure
                cizelge.append((b, sonra if soru or sonra - s["son"] < 1.8 else s["son"] + 0.7,
                                dict(o, bolum=s["bolum"], satir=li)))
        # Sözsüz yerler: bölümün "ara" oyunları, yoksa hep birlikte halka, yürüyüş...
        ara = [oyunlar.coz(x, self._nesne_bul) for x in self.q.get("ara") or []]
        ara = [x for x in ara if x[0]] or [(x, self.konuklar[:1] if x == "sevin" else []) for x in oyunlar.ARA]
        tip = oyunlar.konu_tipi(self.konu)          # sözsüz aralar da konuya özel olsun: diş videosunda el-yıkama yakın planı yok
        ara = [(oyunlar.DIS_YEDEK[i % len(oyunlar.DIS_YEDEK)] if tip == "dis" and ad in oyunlar.EL_SAHNELERI else
                oyunlar.EL_YEDEK[i % len(oyunlar.EL_YEDEK)] if tip == "el" and ad in oyunlar.DIS_SAHNELERI else ad, ns)
               for i, (ad, ns) in enumerate(ara)]
        n, hep, vurus = 0, [bas, *es], 60 / self.q["bpm"]
        bekleme_araliklari = [(_question_pencere(s)["bas"], _question_pencere(s)["son"])
                              for s in self.s if "?" in (s.get("metin") or s.get("spoken_text") or "")]
        for a, b in araliklar:
            # Q3: soru sonrası düşünme aralığına ara oyun/halka sahnesi konmaz.
            if any(a < wb and b > wa for wa, wb in bekleme_araliklari):
                continue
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
                                    dict(bolum=self._bolum_indeks(max(0, bisect.bisect_right(self.bolum, x) - 1)), ad=ad, ns=ns, bas=hep[k], es=hep[:k] + hep[k + 1:], tek=n // len(ara), renk="", varyant=self.varyant)))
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

    def _beat_for_st(self, st):
        """Güncel ses satırının beat metadata'sını döndürür."""
        if not st:
            return None
        i, s = st[0], st[1]
        bi = s.get("bolum", 0)
        li = sum(1 for onceki in self.s[:i] if onceki.get("bolum", 0) == bi)
        return self.beatler.get((bi, li))

    def _prop_ciz(self, c, t, bt):
        """Semantic lock'taki elde tutulan nesneyi safe zone içinde çizer."""
        if not bt or not bt.get("prop") or self.soru_an(t) or not cizilir(bt["prop"]):
            return
        c.save()
        c.translate(1260, 610 + 10 * math.sin(t * 2.4))
        c.rotate(7 * math.sin(t * 1.8))
        c.scale(0.72, 0.72)
        nesne(c, bt["prop"], t)
        c.restore()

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
        s = min(MAX_ZOOM, max(MIN_ZOOM, s))
        dx = max(-28.0, min(28.0, dx))
        dy = max(-18.0, min(18.0, dy))
        kx, ky, s = kamera_merkezi_kilitle(960 - dx, 540 - dy, s)
        if s != 1.0 or kx != 960 or ky != 540:
            c.translate(960, 540)
            c.scale(s, s)
            c.translate(-kx, -ky)

    def _dondur(self, gi):
        """Bir önceki beat'in son karesini önbellekler (yumuşak geçiş için donmuş görüntü)."""
        if gi in self._gecis_img:
            return self._gecis_img[gi]
        a, b, o = self.oyun[gi]
        if self._gecis_sfc is None:
            self._gecis_sfc = skia.Surface.MakeRasterN32Premul(G, Y)
        pc = self._gecis_sfc.getCanvas()
        pc.clear(skia.ColorSetARGB(0, 0, 0, 0))
        # Oyunun kendi `kamera(...)` dönüşümü uygulanır; burada ikinci kez
        # kamera dönüşümü yapmayız (çifte zoom safe zone'u bozuyordu).
        oyunlar.ciz(o, pc, max(a, b - 0.02), b - a, b - a, self.vurus_no(b - 0.02),
                    math.exp(-4.5 * (self.vurus_no(b - 0.02) % 1)), *self.agiz(b - 0.02), self._beat_sahne(o))
        img = self._gecis_sfc.makeImageSnapshot()
        self._gecis_img = {gi: img}
        return img

    def _popuplar(self):
        """Kanonik beat popup'larını gerçek kelime zamanlarıyla üretir.

        Beat'te popup_label varsa kelime taraması ikinci bir etiket üretmez;
        böylece nesne/renk/hedef tek kaynağa kilitli kalır. Soru konuşması ve
        tam 2.5 sn bekleme penceresinde popup bulunmaz.
        """
        from .sozler import yalin

        out = []
        son_an, son_kavram, n = -9.0, "", 0
        sayaclar = {}
        soru_alanlari = []
        for s in self.s:
            if "?" not in str(s.get("metin") or s.get("spoken_text") or ""):
                continue
            q0 = float(s.get("bas") or 0.0) - 0.05
            q1 = _question_pencere(s)["son"]
            soru_alanlari.append((q0, q1))

        def kavram_zamani(s, etiket, tur, varsayilan):
            """Popup etiketinin sözdeki kelime zamanını bulur."""
            hedef = yalin(str(etiket).strip(".,!?;:\""))
            for kayit in s.get("k") or []:
                kelime, a, b = kayit[0], kayit[1], kayit[2]
                w = yalin(str(kelime).strip(".,!?;:\""))
                esles = w == hedef
                if tur == "sayi" and w in SAYI_SOZ:
                    esles = str(SAYI_SOZ[w]) == str(etiket)
                if esles:
                    try:
                        return float(a), float(b)
                    except (TypeError, ValueError):
                        return None
            return varsayilan

        def ekle(s, bt, etiket, tur, ad=None, renk=None, zaman=None):
            nonlocal son_an, son_kavram, n
            if not etiket or tur not in {"renk", "sayi", "nesne"}:
                return
            if "?" in str(s.get("metin") or s.get("spoken_text") or ""):
                return
            a0, b0 = float(s.get("bas") or 0.0), float(s.get("son") or 0.0)
            secili_zaman = zaman or kavram_zamani(s, etiket, tur, (a0, b0))
            if secili_zaman is None:
                return                 # Q6 render kapısı eksik zamanı ayrıca reddeder
            try:
                a, b = float(secili_zaman[0]), float(secili_zaman[1])
            except (TypeError, ValueError, IndexError):
                return
            if tur == "sayi":
                ad = f"sayi_{etiket}"
            elif tur == "renk":
                bag = bt.get("quality_binding") or {}
                renk = (bag.get("target_color") if bag.get("kind") == "recycling" else bag.get("color")) or RENK_SOZ.get(str(etiket).lower())
                if renk is None:
                    return
            elif tur == "nesne":
                ad = kelime_nesnesi(etiket, self.ek) or etiket
            if a - son_an < 1.4 or (str(etiket).lower() == son_kavram and a - son_an < 4.0):
                return
            if tur == "sayi" and any(x["bas"] - 0.1 <= a < x["son"] for x in self.sayim):
                return
            pos = bt.get("popup_pos")
            yer = n % 2
            if isinstance(pos, (list, tuple)) and len(pos) == 2:
                for idx, kanonik in enumerate(POPUP_POSITIONS):
                    if abs(float(pos[0]) - kanonik[0]) < 0.01 and abs(float(pos[1]) - kanonik[1]) < 0.01:
                        yer = idx
                        break
            out.append(dict(tur=tur, etiket=str(etiket), ad=ad, renk=renk,
                            bas=a, son=max(b + 0.8, a + 1.6), yer=yer))
            son_an, son_kavram, n = a, str(etiket).lower(), n + 1

        for s in self.s:
            bi = s.get("bolum", 0)
            li = sayaclar.get(bi, 0)
            sayaclar[bi] = li + 1
            if self.q["bolumler"][bi].get("tur") in ("giris", "veda"):
                continue                 # giriş/veda başlık kartı; popup yok
            bt = self.beatler.get((bi, li)) or {}
            etiket = str(bt.get("popup_label") or "").strip()
            tur = str(bt.get("popup_tur") or "").strip()
            if etiket:
                # Kanonik etiket varsa yedek eşleştirme yapılmaz.
                ekle(s, bt, etiket, tur)
                continue
            if "?" in str(s.get("metin") or s.get("spoken_text") or ""):
                continue
            for kayit in s.get("k") or []:
                kelime, a, b = kayit[0], kayit[1], kayit[2]
                w = str(kelime).lower().strip(".,!?;:\"")
                if w.isdigit() and 1 <= int(w) <= 10:
                    ekle(s, bt, w, "sayi", zaman=(a, b))
                elif w in SAYI_SOZ:
                    ekle(s, bt, str(SAYI_SOZ[w]), "sayi", zaman=(a, b))
                elif w in RENK_SOZ:
                    ekle(s, bt, w, "renk", renk=RENK_SOZ[w], zaman=(a, b))
                else:
                    nes = kelime_nesnesi(kelime, self.ek)
                    # Renk köküne benzeyen fakat tam renk sözü olmayan
                    # ``yeşillikler`` gibi kelimeler nesne rozeti üretmez.
                    if nes and not nes.startswith("renk_"):
                        ekle(s, bt, w, "nesne", zaman=(a, b))

        temiz = []
        for p in out:
            kes = False
            for q0, q1 in soru_alanlari:
                if p["son"] <= q0 or p["bas"] >= q1 - 1e-6:
                    continue
                if p["bas"] < q0:
                    p["son"] = min(p["son"], q0)
                else:
                    kes = True
                break
            if not kes and p["son"] > p["bas"] + 0.05:
                temiz.append(p)
        return temiz

    def soru_an(self, t):
        """Q3: tam soru-bekleme penceresi; bu anda başka overlay kalmaz."""
        return any(a <= t < b for a, b in self.sorular)

    def _etkilesim_soru(self, s):
        if _etkilesimli(s):
            return True
        try:
            bi = int(s.get("bolum", 0) or 0)
            li = int(s.get("satir", 0) or 0)
            x = self.q["bolumler"][bi]
        except (KeyError, IndexError, TypeError, ValueError):
            return False
        return _etkilesim_tur(x, li) == SORU

    def _etkilesim_satir(self, t):
        for s in self.s:
            if not self._etkilesim_soru(s):
                continue
            q = _question_pencere(s)
            if q["bas"] <= t < q["son"]:
                return s
        return None

    def etkilesim_soru_an(self, t):
        return self._etkilesim_satir(t) is not None

    def _etkilesim_hedef(self, s):
        """Soru metnindeki çizilebilir hedefi beat metadata'sından okur."""
        try:
            bi = int(s.get("bolum", 0) or 0)
            li = int(s.get("satir", 0) or 0)
        except (TypeError, ValueError):
            li = 0
            bi = 0
        bt = self.beatler.get((bi, li), {}) or {}
        for kaynak in (s, bt):
            for alan in ("interactive_target", "object_key", "prop"):
                ad = kaynak.get(alan)
                if ad and cizilir(ad):
                    return ad
        for kayit in s.get("k") or []:
            if not kayit:
                continue
            ad = kelime_nesnesi(str(kayit[0]), self.ek)
            if ad and cizilir(ad):
                return ad
        return "yildiz"

    def _etkilesim_vurgu_ciz(self, c, t):
        """3 sn beklemede hedef objede hafif sallanma + parlayan halka.

        Bu overlay yalnız etkileşimli görev penceresinde çizilir; eski 2.5 sn
        Q3 penceresindeki nötr/donuk davranış ve QA sözleşmesi değişmez.
        """
        s = self._etkilesim_satir(t)
        if s is None:
            return
        ad = self._etkilesim_hedef(s)
        # Nesne daha önce köşe olaylarında belirmişse aynı yerde sallanır;
        # yeni bir nesne uydurulmaz. Belirmiş bir olay yoksa merkezdeki
        # hedef vurgusu kullanılır.
        pencere = _question_pencere(s)
        olay = next((o for o in getattr(self, "olay", [])
                     if o.get("ad") == ad and float(o.get("bas") or 0) <= pencere["son"]
                     and float(o.get("son") or 0) >= pencere["bas"]), None)
        yerler = [(300, 285), (1620, 285)]
        x0, y0 = yerler[int(olay.get("yer") or 0) % 2] if olay else (960, 505)
        x = x0 + 10 * math.sin(t * 7.5)
        y = y0 + 7 * math.sin(t * 5.5)
        dis_sayac = c.save()
        c.translate(x, y)
        for r, alfa in ((190, 42), (155, 62), (125, 82)):
            katman = c.saveLayerAlpha(None, alfa)
            oval(c, 0, 0, r, r, isik("#fff8c8", "#ffd84a", 0, 0, r, 180, 0))
            c.restoreToCount(katman)
        c.rotate(5 * math.sin(t * 8.0))
        z = 1.05 + 0.08 * math.sin(t * 6.0)
        c.scale(z, z)
        nesne(c, ad, t)
        c.restoreToCount(dis_sayac)
        # Küçük yörünge noktaları kare örneklemesinde de hareket kanıtıdır.
        for j in range(3):
            a = t * 4.0 + j * 2 * math.pi / 3
            oval(c, x0 + 220 * math.cos(a), y0 + 150 * math.sin(a),
                 10, 10, dolgu(("#ffd84a", "#7df0c8", "#ff9ec4")[j], 190))

    def _popup_ciz(self, c, t):
        """Pop-up etiketi: renkli çerçeveli beyaz rozet; solda ikon/renk topu, sağda büyük kelime. Pop-in ile belirir.

        Rozet daima ÜST köşelerde (gökyüzü alanı): asla karakterin yüzünün üstüne gelmez.
        """
        if self.soru_an(t):
            return
        yerler = list(POPUP_POSITIONS)
        for p in self.popuplar:
            if not (p["bas"] <= t < p["son"]):
                continue
            giris = esnek((t - p["bas"]) / 0.45)
            alfa = max(0.0, min(1.0, giris * yumusak((p["son"] - t) / 0.3)))
            if alfa <= 0.01:
                continue
            x, y = yerler[p["yer"] % 2]
            dis_sayac = c.save()
            c.translate(x, y + 8 * math.sin(t * 2.4 + p["yer"] * 1.7))
            c.scale(max(0.05, giris), max(0.05, giris))
            katman = c.saveLayerAlpha(None, int(255 * alfa))
            kutu(c, -POPUP_WIDTH / 2, -POPUP_HEIGHT / 2, POPUP_WIDTH, POPUP_HEIGHT, 44, dolgu(p["renk"] or "#ffb52e"))
            kutu(c, -POPUP_WIDTH / 2 + 12, -POPUP_HEIGHT / 2 + 10, POPUP_WIDTH - 24, POPUP_HEIGHT - 20, 36, dolgu("#ffffff"))
            icon_sayac = c.save()
            c.translate(-94, 0)
            if p["tur"] == "renk":
                oval(c, 0, 0, 46, 46, dolgu(p["renk"]))
            elif p["ad"] and "kutu" in str(p["ad"]).lower():
                rc = p["renk"] or "#3d95f5"      # sade, doğru renkte kutu ikonu
                kutu(c, -36, -22, 72, 58, 9, dolgu(rc))
                kutu(c, -41, -37, 82, 18, 8, dolgu(koyu(rc, 0.72)))
                kutu(c, -7, -37, 14, 73, 6, dolgu("#ffffff", 150))
            else:
                c.scale(0.48, 0.48)
                nesne(c, p["ad"], t)
            c.restoreToCount(icon_sayac)
            etiket = p["etiket"]
            etiket = ("İ" if etiket[:1] == "i" else "I" if etiket[:1] == "ı" else etiket[:1].upper()) + etiket[1:]
            boy = 52
            gen = yazi_gen(etiket, boy)
            if gen > 180:      # uzun etiket kutudan taşmasın
                boy = max(26, int(boy * 180 / gen))
            yazi(c, etiket, 65, 18, boy, "#2b2140", "#ffffff", 5, golge=False)
            c.restoreToCount(katman)
            c.restoreToCount(dis_sayac)

    @staticmethod
    def _zamanlar(k):
        """İlk üç alan kelime/başlangıç/bitiştir; dördüncü kaynak bayrağıdır."""
        return k[0], k[1], k[2]

    def _heceler(self):
        h = []
        for s in self.s:
            for k0 in s["k"]:
                k, a, b = self._zamanlar(k0)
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
            for j, k0 in enumerate(s["k"]):
                k, a, b = self._zamanlar(k0)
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
                for k0 in s["k"]:
                    k, a, b = self._zamanlar(k0)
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
        b = max(0, bisect.bisect_right(self.bolum, t) - 1)
        ob = self._bolum_indeks(b)
        nakarat = self.q["bolumler"][ob]["tur"] == "nakarat"
        vn = self.vurus_no(t)
        v = math.exp(-4.5 * (vn % 1))
        st = self.satir(t)
        har, ht = self.hareket(t)
        tur, acik = self.agiz(t)
        # sayım varsa geniş plan; yoksa satırlara göre yakın/geniş plan
        say = next((s for s in self.sayim if s["bas"] - 0.05 <= t < s["son"]), None)
        soru_bekleme = self.soru_an(t)
        etkilesim_bekleme = self.etkilesim_soru_an(t)
        # Beklemede oyun animasyonu/efektleri değil, temiz arka plan ve
        # nötr karakterler çizilir; yalnız soru işareti/geri sayım overlay'i kalır.
        oyun = None if soru_bekleme else self.oyun_bul(t)
        if soru_bekleme:
            say, har, ht, tur, acik = None, None, 0, "kapali", 0.0
        if oyun:                                         # söz canlandırılıyor: dans yok, sahne oyunundur
            o = oyun[2]
            bt = self._beat(o)
            # `oyunlar.ciz` oyun içi kamera dönüşümünü zaten uygular.
            # Dışarıdan ikinci dönüşüm eklenmez; böylece zoom üst sınırı
            # ve merkez safe zone tek dönüşümle korunur.
            oyunlar.ciz(o, c, t, t - oyun[0], oyun[1] - oyun[0], vn, v, tur, acik, self._beat_sahne(o))
            if bt and bt.get("prop") and not o.get("ns"):
                self._prop_ciz(c, t, bt)
            # Q3: cevap/beat başında önceki karenin yarı saydam kopyası
            # çizilmez. Katman tamamen temizlenir; double-exposure yok.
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
            hedef = [960, 540, 1.0]                      # Q1: zoom out 1.00'ın altına inmez
        h = 1 - math.exp(-2.6 / FPS)
        self.kam = [a + (q - a) * h for a, q in zip(self.kam, hedef)]
        self.kam[2] = min(MAX_ZOOM, max(MIN_ZOOM, self.kam[2]))

        def cizdir(bn):
            bn = max(0, min(int(bn), len(self.bolum) - 1))
            obn = self._bolum_indeks(bn)
            bt = self._beat_for_st(st) if bn == b else None
            bg = bt.get("background") if bt and bt.get("background") in SAHNELER else self.q["bolumler"][obn]["sahne"]
            sh = sahne(bg)
            c.save()
            kx, ky, z = self.kam
            kx, ky, z = kamera_merkezi_kilitle(kx, ky, z)
            c.translate(G / 2, Y / 2)
            c.scale(z, z)
            c.translate(-kx, -ky)
            sh.ciz(c, t, v)
            if not soru_bekleme or etkilesim_bekleme:
                self.gecit_ciz(c, t, vn)
            sahne_olcek = SAHNE_KARAKTER_OLCEK.get(bg, 1.0)   # araç içi kadrajda tavan/torpido payı
            sira = sorted(self.oyuncular, key=lambda o: o.y)
            for o in sira:
                # Soru penceresinde üst boş bandı koruyan nötr geniş plan:
                # işaret/geri sayım kulak, yüz veya nesne overlay'iyle
                # çakışmasın. Cevap başladığında normal kompozisyon geri gelir.
                olcek = o.olcek * (0.82 if soru_bekleme else 1.0) * sahne_olcek
                o.ciz(c, self.pozlar[o.i], olcek=olcek)
            if not soru_bekleme or etkilesim_bekleme:
                sh.on(c, t, v)
            c.restore()

        gece = self.q["bolumler"][ob]["sahne"] == "gece"
        self.pozlar = {}
        for o in self.oyuncular:
            if o.i == 0 or nakarat:
                a, k = tur, acik
            else:
                a, k = "kapali", 0.0
            # arkadaşlar hareketi yarım vuruş arkadan taklit eder
            self.pozlar[o.i] = o.guncelle(t, vn - 0.06 * o.i, har if (o.i == 0 or nakarat or ht > 0.25) else None, ht, a, k, gece)
            if soru_bekleme:
                # Dans/alkış/nesne pozu değil; soru boyunca nötr duruş.
                pz = self.pozlar[o.i]
                pz.kol, pz.yat, pz.bas, pz.ezil, pz.zipla = [22, 18, 22, 18], 0, 0, 0, 0
                pz.agiz, pz.acik, pz.goz = "kapali", 0.0, "acik"
        if st:                                            # dans anında elde fırça: rengi sözden ("pembe fırça" -> pembe)
            rn = satir_firca_rengi([w[0] for w in st[1]["k"]])
            if rn:
                for pz in self.pozlar.values():
                    if pz.el == "firca":
                        pz.el_renk = RENK_HEX.get(rn, "")
        gec = t - self.bolum[b]
        if (b and gec < 0.6 and not soru_bekleme
                and not self.oyun_bul(self.bolum[b] - 0.05)
                and self.q["bolumler"][ob]["sahne"] != self.q["bolumler"][self._bolum_indeks(b - 1)]["sahne"]):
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
            self._prop_ciz(c, t, self._beat_for_st(st))
            if etkilesim_bekleme:
                self._etkilesim_vurgu_ciz(c, t)
            self._popup_ciz(c, t)
            self._soru_ciz(c, t)
            self._ovgu_ciz(c, t, st)
        self.yazilar(c, t, st)

    def yazilar(self, c, t, st):
        """Sözler başlamadan şarkının adı, sonra sözler. Girişte (selamlama) başlık kartı çıkmaz: selamlama altyazısı hemen görünür."""
        b = max(0, bisect.bisect_right(self.bolum, t) - 1)
        ob = self._bolum_indeks(b)
        giriste = self.q["bolumler"][ob]["tur"] == "giris"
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
        dis_sayac = c.save()
        c.translate(*QUESTION_MARK_POS)
        c.rotate(5 * math.sin(t * 2.2))
        for katman, boy in ((0, 205), (1, 180), (2, 155)):
            layer = c.saveLayerAlpha(None, 70 if katman < 2 else 255)
            s = (1 + 0.08 * math.sin(t * 7)) if katman == 2 else 1.0
            c.scale(s, s)
            # Üst boş bant: işaret karakterlerin kulak/baş bölgesine
            # uzanmasın; geri sayım da aynı bantta kalır.
            yazi(c, "?", 0, 80, boy, renkler[(int(t * 2) + katman) % 3] if katman == 2 else "#ffffff", "#2b2140", boy * 0.09)
            c.restoreToCount(layer)
        c.restoreToCount(dis_sayac)
        dolu = int(u * 3.99)
        for k in range(3):
            x = 960 + (k - 1) * 74
            oval(c, x, 285 + 5 * math.sin(t * 5 + k * 1.3), 14, 14, dolgu("#ffd84a" if k <= dolu else "#ffffff"))

    def _ovgu_ciz(self, c, t, st):
        """Yalnız gerçek övgü kelimesinde yıldız patlaması; cevap başında değil."""
        if not st or self.soru_an(t):
            return
        # "Evet" cevaptır, övgü değildir; cevap satırı başlarken katman
        # temiz kalır. Yıldız ancak harikasın/aferin/... sözünün gerçek
        # word-level başlangıcında patlar.
        ovgu_kelimeleri = ("harika", "aferin", "bravo", "süper", "yasasin")
        baslangic = None
        for kayit in st[1].get("k") or []:
            if len(kayit) < 3 or kayit[1] is None:
                continue
            kelime = str(kayit[0]).lower()
            duz = (kelime.replace("ı", "i").replace("ş", "s").replace("ü", "u")
                   .replace("ö", "o").replace("ç", "c").replace("ğ", "g"))
            if any(w in duz for w in ovgu_kelimeleri):
                baslangic = float(kayit[1])
                break
        if baslangic is None:
            return
        gecen = t - baslangic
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
        if self.soru_an(t):
            return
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
                    katman = c.saveLayerAlpha(None, 70)
                nesne(c, nes, t + i * 0.4)
                if i >= n:
                    c.restoreToCount(katman)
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
        # Q3: soru sesi bittiği anda karaoke de kapanır; tam 2.5 sn
        # bekleme penceresinde yalnız soru işareti/geri sayım kalır.
        if self.soru_an(t):
            return
        boy = 64
        # Q1/Q6: aktif kelime zoom'u dahil final genişlik en fazla 1400 px;
        # baseline 930 px ile alt %80 safe zone korunur.
        kel = s["k"]                       # (kelime, bas, son) — hizala zamanları
        aktif = 0
        for j, k0 in enumerate(kel):
            _, a, _ = self._zamanlar(k0)
            if t >= a - 0.03:
                aktif = j
        bas_i = max(0, min(aktif - 1, len(kel) - 3)) if len(kel) > 3 else 0
        pencere = kel[bas_i:bas_i + 3]
        bosluk = yazi_gen(" ", boy) + boy * 0.28
        top = sum(yazi_gen(k[0], boy) for k in pencere) + bosluk * max(0, len(pencere) - 1)
        aktif_zoom = 1.08
        if top * aktif_zoom > 1400:
            boy *= 1400 / (top * aktif_zoom)
            bosluk = yazi_gen(" ", boy) + boy * 0.28
            top = sum(yazi_gen(k[0], boy) for k in pencere) + bosluk * max(0, len(pencere) - 1)
        o = min(1, (t - bas) / 0.18, (son - t) / 0.12)
        x = G / 2 - top / 2
        renk = SOZ_RENK[s["bolum"] % 4]
        c.save()
        c.translate(0, 18 * (1 - o))
        if o < 1:
            katman = c.saveLayerAlpha(None, int(255 * max(0, o)))
        for jj, (k0, g) in enumerate(zip(pencere, [yazi_gen(k[0], boy) for k in pencere])):
            k, a, b = self._zamanlar(k0)
            j = bas_i + jj
            c.save()
            sirada = j == aktif
            z = 1.0
            if sirada:
                z = 1 + (aktif_zoom - 1) * yumusak((t - a + 0.03) / 0.09)
            c.translate(x + g / 2, 930 - (6 if sirada else 0))
            c.scale(z, z)
            yazi(c, k, 0, 0, boy, renk if j <= aktif else "#ffffff", "#2b2140", max(4, boy * 0.10), golge=False)
            c.restore()
            x += g + bosluk
        if o < 1:
            c.restoreToCount(katman)
        c.restore()

    def yaz(self, yol, bildir=None):
        # Q1–Q7 render kapısı: dosya/ffmpeg açılmadan önce hem beat
        # metadata'sını hem gerçek ses soru/altyazı zamanlamasını denetler.
        klip_render_kontrolu(self.q, self.s, self.sure, self.ek, self.konu)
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


# Açılış/kapanış kartı da konunun mekân kilidine (Q5b) ve gündüz/mevsim
# filtresine (Q5) uymak zorundadır. Kartın arka planı eskiden "disko" sabitiydi;
# "Emniyet Kemeri" gibi mekânı kilitli konularda bu arka plan kapıdan geçmediği
# için video daha ilk kare çizilmeden duruyordu (koşu #68).
KART_SAHNELERI = ("gece", "disko", "yilbasi_gokyuzu", "uzay", "cayir", "park", "bahce",
                  "sinif", "oda", "mutfak", "oyuncak", "piknik", "yol", "sehir")


def kart_sahnesi(bolum, sahne=None):
    """Açılış/kapanış kartı için temaya ve mekân kilidine uyan ilk sahneyi seçer.

    Sıra: verilen sahne (ör. kapanışta son şarkı sahnesi) → bölümün kendi
    sahneleri → konunun mekân havuzu → genel kart havuzu. Hiçbiri uymuyorsa
    gündüz güvenli yedeği döner; o da yoksa "sinif" kalır ve Q5 kapısı
    hatayı görünür biçimde bildirir (sessizce uygunsuz sahne çizilmez).
    """
    from .kalite_kurallari import GUNDUZ_GUVENLI_YEDEK, mekan_havuzu, sahne_temaya_uygun, temaya_gore_havuz

    bolum = bolum or {}
    adaylar = [sahne] if sahne else []
    for q in bolum.get("sarkilar") or []:
        for x in q.get("bolumler") or []:
            adaylar.append(x.get("sahne"))
    adaylar += list(mekan_havuzu(bolum)) + list(KART_SAHNELERI)
    for aday in dict.fromkeys(str(a) for a in adaylar if a):
        if sahne_temaya_uygun(bolum, aday):
            return aday
    yedek = temaya_gore_havuz(bolum, GUNDUZ_GUVENLI_YEDEK)
    return yedek[0] if yedek else "sinif"


def acilis(yol, metin, ekip, sure, sn=None, ust=None, nesneler=(), konu="", bolum=None):
    """Video başı ve sonu kartları. Başta: kanal adı, konunun nesneleri ve merak cümlesi.

    ``sn`` verilmezse sahne ``kart_sahnesi`` ile konunun temasına ve mekân
    kilidine göre seçilir. Açıkça verilen uygunsuz sahne sessizce onarılmaz;
    Q5/Q5b kapısı hatayı görünür biçimde bildirir.
    """
    # Doğrudan bu yardımcı çağrılsa bile ffmpeg yüzeyi açılmadan Q1/Q2/Q4/Q5
    # metadata'sı denetlenir. Giriş/kapanış kartı konuşma içermediği için Q3/Q6
    # ses satırı istemez; şarkı kliplerinde aynı kapı Klip.yaz içinde çalışır.
    from .kalite_kurallari import beat_hatalari

    bolum = bolum or {"konu": konu or metin}
    if sn is None:
        # Sahne verilmediyse konuya uyan sahne seçilir. Açıkça verilen uygunsuz
        # sahne sessizce onarılmaz: Q5 kapısı hatayı görünür biçimde bildirir.
        sn = kart_sahnesi(bolum)
    kart = dict(spoken_text="", background=sn, camera_angle="wide shot",
                safe_zone="center_80", zoom=1.0,
                object_keys=[k for k in nesneler if k])
    hatalar = beat_hatalari(kart, {"konu": konu or metin})
    if hatalar:
        raise KaliteKuraliHatasi("Açılış/kapanış render öncesi: " + " | ".join(hatalar[:8]))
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
            # Başlık bütünlüğü: satırdaki bütün kelimeler aynı anda, aynı font
            # ölçeğiyle belirir. Kelime kelime büyüme farklı punto izlenimi
            # veriyordu; artık ölçek satır düzeyinde tek.
            s = esnek((t - 0.35 - j * 0.12) / 0.6)
            for k in kel:
                g = yazi_gen(k, boy)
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
