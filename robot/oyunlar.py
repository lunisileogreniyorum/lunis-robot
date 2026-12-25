"""Hangi satırda hangi oyun oynanır?

Bölüm dosyasında "oyunlar" varsa ("ye:elma" gibi, satır başına bir tane) o kullanılır; yoksa oyun sözlerden bulunur.
Aynı oyun geri gelince başka bir karakter oynar ya da yakın bir oyuna geçilir; böylece nakaratlar da birbirine benzemez.
"""
import skia

from . import oyun_gunluk, oyun_temizlik  # noqa: F401  (oyunları kaydeder)
from .canlandir import OYUNLAR, An, yumusak
from .cizim import RENK_HEX, cizgi
from .sahneler import G, Y
from .sozler import KARAKTER_ADI, _duz, kelime_hareketi, kelimeler, renkli_firca, satir_firca_rengi, yalin

ARAC = ("araba", "otobus", "tren", "ucak", "gemi", "🚀", "🚁", "🚂", "🚒", "🚓", "🚑", "🚲", "🛵", "🚜", "🚚", "⛵", "🚢", "🚤", "🎈", "🛸", "🛶")

HAYVAN = set("🐰🐇🐱🐈🐶🐕🐮🐄🐂🐑🐏🐐🐴🐎🐘🦒🐻🐼🦕🦖🐔🐓🐣🐥🦆🐢🦔🐫🐪🦓🦌🐒🐵🐷🐖🐹🐭🦏🦛🦘🐨🦙")

# Üstteki önce denenir. "=" tam kelime demektir; ötekiler kelimenin başıyla eşleşir. "_" art arda gelen kelimeleri bağlar.
KOK = [(ad, kok.split()) for ad, kok in (
    ("yuzsil", "sil"), ("macunsik", "macun"), ("aynabak", "ayna"), ("calkala", "çalkala"),
    ("fircala", "çalkala_ağz ağzını_çalkala"), ("musluk", "musluğ musluk"), ("durula", "durula çalkala"), ("islat", "şırıl ıslat"), ("kurula", "kurula havlu"), ("tirnak", "tırna"), ("parmak", "=aralarını =aralarına parmakların_ara"),
    ("elustu", "=üstünü"), ("avuc", "avuçla ovala ovuştur"), ("kopukler", "baloncu köpükler"), ("saat", "saniye"), ("fircala", "fırça dişle dişi =diş"), ("yikan", "banyo duş küvet şampuan"),
    ("trafik", "trafik ışıklarda =yaya kırmızıda yeşilde kırmızı_yan sarı_yan yeşil_yan kırmızı_dur yeşil_geç"), ("besle", "besle yemle"), ("binek", "sırtın"), ("kovala", "kovala"), ("hasta", "ağrı hasta öksür hapşı"), ("mikrop", "mikro"), ("sabunla", "sabun yıka"), ("kirli", "kirli kirlen çamur"),
    ("ye", "ısır =ye =yer =yedi =yemiş =yiyor =yiyelim yiyip kemir afiyet"), ("ic", "=iç =içer =içti =içelim içiyor"),
    ("selam", "=amca =teyze =abla öğretmenim"), ("uyan", "uyan günaydın gerin esne gözünü_aç gözlerini_aç"), ("uyu", "uyu uyku uykus ninni rüya mışıl yastı"), ("oku", "kitab kitap masal"), ("cal", "davul gitar çalgı çalıyor =çalar piyano"),
    ("saril", "sarıl kucak"), ("ver", "paylaş hediye =ver =verdi verelim dağıl"), ("topla", "topla sepet =düştü"),
    ("ara", "nerede neredesin kayb kayıp arıyor ararız saklan"), ("uzan", "uzan yakala yetiş"), ("yap", "blok kule yapboz lego"), ("oyna", "oyna oyun"),
    ("bin", "bindi biniyor binelim yola gider direksiyon"), ("uc", "uçar uçu uçal uçak"), ("yuz", "yüzer yüzüyor yüzel yüzme denizd denize"), ("yagis", "yağıyor yağmur yağar şemsiye"),
    ("buyu", "büyüdü büyür büyüyo büyüsün büyüt büyüyünce tohum açıyor açılmış filiz sula"), ("dev", "kocaman büyük dev"), ("minik", "minik küçü ufacık yavru"),
    ("giy", "giy atkı bere mont eldiven şapka"), ("pisir", "pişir karıştır çorba tencere"), ("boya", "boya çiz"), ("dur", "=dur duralım dikkat sakın yavaş"),
    ("uzgun", "üzgün üzül ağla"), ("dusun", "düşün acaba nasıl neden merak =kim"), ("incele", "incele görünmez yakından"), ("gor", "gördü görmüş görünce buldu bulduk baktı bakalım"),
    ("kos", "koş kaç hızlı"), ("yuruyus", "yürü gezdi gezmeye gidiyor adım"), ("selam", "merhaba selam hoşça görüş"), ("sevin", "sevin mutlu neşe yaşa bitti doğdun"))]
NESNESIZ_OLMAZ = {"besle", "binek", "ye", "ver", "topla", "uzan", "dev", "minik", "buyu", "boya", "giy", "incele", "gor", "goster"}
# Aynı oyun şarkıda yeniden gelirse sırayla bunlara geçilir.
DEGIS = {"sabunla": ("sabunla", "avuc", "kopukler", "elustu"), "avuc": ("avuc", "sabunla", "elustu", "parmak"), "goster": ("goster", "gor", "oku", "sevin", "dusun"),
         "gor": ("gor", "goster", "incele"), "kos": ("kos", "yuruyus"), "uyu": ("uyu",), "sevin": ("sevin", "halka"), "ye": ("ye",), "dusun": ("dusun", "yakin"),
         "oyna": ("oyna", "kos", "sevin"), "mikrop": ("mikrop", "kovala"), "uc": ("uc",), "ara": ("ara",), "selam": ("selam", "yakin")}
GECE_BOS = ("yakin", "saril", None)
BOS = ("yakin", None, "halka", "yuruyus", "sevin", "selam")          # sözden iş çıkmazsa sırayla; None: sahnede dans
ARA = ("halka", "yuruyus", "sevin", "yakin")                          # sözsüz yerler


def coz(yazili, nesne_bul):
    """"ye:elma+muz" -> ("ye", ["elma", "muz"]); tanınmayan oyun -> (None, [...])."""
    ad, _, ek = str(yazili or "").partition(":")
    ad = yalin(ad)
    ns = [n for n in (nesne_bul(x.strip()) for x in ek.replace(",", "+").split("+") if x.strip()) if n]
    return ad if ad in OYUNLAR or ad == "dans" else None, ns


def sozden(metin, nesneler, konu_nesneleri=()):
    """Sözden oyun adı; bulunamazsa None."""
    kel = [_duz(k) for k in kelimeler(metin)]
    dizi = " " + " ".join(kel)
    for ad, kokler in KOK:
        if any(q[1:] in kel if q[0] == "=" else " " + q.replace("_", " ") in dizi for q in kokler):
            if (ad in NESNESIZ_OLMAZ and not nesneler and not (ad == "ver" and konu_nesneleri)) or (ad == "bin" and not any(n in ARAC for n in nesneler)):
                continue
            return ad
    if any(kelime_hareketi(k) for k in kelimeler(metin)):
        return "dans"                                       # zıpla, dön, el çırp: sahnede hep birlikte yaparlar
    if any(n in ARAC for n in nesneler):
        return "bin"
    return "goster" if nesneler else None


EL_SAHNELERI = {"avuc", "parmak", "elustu", "tirnak", "sabunla", "islat"}       # el-yıkamaya özel yakın planlar
DIS_SAHNELERI = {"fircala", "macunsik", "aynabak"}                                # diş fırçalamaya özel sahneler
DIS_YEDEK = ("aynabak", "macunsik", "fircala")
EL_YEDEK = ("avuc", "sabunla", "durula")


def konu_tipi(konu):
    """"dis" (diş fırçalama), "el" (el yıkama) ya da None. Konu başlığı+kimlik üstünden kestirilir."""
    k = _duz(str(konu or ""))
    if "el yıkama" in k or "el yikama" in k:
        return "el"
    if any(w in k for w in ("diş", "dis", "fırça", "firca", "macun")):
        return "dis"
    if any(w in k for w in ("yatak", "yatağ", "yorgan", "çarşaf", "carsaf")):
        return "yatak"
    return None


def plan(satirlar, bolumler, nesne_bul, konu_nesneleri, sayilan, bas, es, konu="", varyant=0):
    """Her satır için dict(ad, ns, bas, es, tek, renk, varyant) ya da None (sahnede dans). nesne_bul(yazı, soz): nesne adı ya da None.

    Söz-çizim uyumu burada zorlanır: satırdaki renk (pembe fırça) fırçaya, eylem (havluyla sil, macun sık)
    ilgili sahneye taşınır; konu dişse el-yıkama sahneleri dişe özel sahnelere çevrilir. Varyant tohumu
    (bölüme özgü) aynı oyunun başka videoda başka türlü çizilmesini sağlar."""
    tip = konu_tipi(konu)
    out, sira, gelis, bos, onceki, yedek = [], {}, {}, 0, None, 0
    hep = [bas, *es]
    for i, s in enumerate(satirlar):
        b = s["bolum"]
        j = sira[b] = sira.get(b, -1) + 1
        if i in sayilan:                                    # sayma ekranı var
            out.append(None)
            onceki = None
            continue
        metin = " ".join(k[0] for k in s["k"])
        yazili = bolumler[b].get("oyunlar") or []
        ad, ns = coz(yazili[j], nesne_bul) if j < len(yazili) else (None, [])
        soz_ns = list(dict.fromkeys(n for n in (nesne_bul(k, True) for k in kelimeler(metin)) if n))
        if any(_duz(KARAKTER_ADI[k].lower()) in _duz(metin.lower()) for k in hep):
            soz_ns = [n for n in soz_ns if not n.startswith("bas_")]      # "tavşan Luniş": tavşan zaten kendisi
        soz_ns.sort(key=lambda n: n.startswith("renk_"))    # "mavi balon": önce balon, sonra renk
        if ad is None:                                      # elle yazılmamış: sözden bulunur
            ad = sozden(metin, soz_ns, konu_nesneleri)
            if ad == "goster" and soz_ns[0] in HAYVAN and gelis.get("goster", 0) % 2:
                ad = "besle" if gelis.get("besle", 0) <= gelis.get("binek", 0) else "binek"
            if ad in DEGIS and gelis.get(ad, 0):
                aday = [d for d in DEGIS[ad] if d != onceki]
                yeni = aday[gelis[ad] % len(aday)] if aday else ad
                gelis[ad] += yeni != ad
                ad = yeni
            if ad is None or (ad == onceki and ad != "dans" and not (ad == "trafik" and soz_ns)):
                b_ = GECE_BOS if bolumler[b]["sahne"] == "gece" else BOS
                ad = b_[bos % len(b_)] or "dans"
                bos += 1
        # --- Söz-çizim uyumu: yazılı oyun sözün dediğini tutmuyorsa söz kazanır.
        # "Havluyla sil sen yüzünü" -> yüz silme sahnesi; "nohut kadar macun sıkalım" -> macun sıkma;
        # "pembe fırça" -> fırça pembe çizilir. Konu dişse el-yıkama sahneleri dişe özel sahnelere döner;
        # böylece bir videonun animasyonu öbür videonun aynısı olmaz.
        kel_duz = [_duz(w) for w in kelimeler(metin)]
        if any(w.startswith("sil") for w in kel_duz) and (any(w.startswith(("havlu", "yüz")) for w in kel_duz) or ad == "kurula"):
            ad = "yuzsil"
        if any(w.startswith("macun") for w in kel_duz) and any(w.startswith(("sık", "koy", "sür")) for w in kel_duz):
            ad = "macunsik"
        if any(w.startswith("çalkala") for w in kel_duz) and any(w.startswith(("ağz", "su")) for w in kel_duz):
            ad = "calkala"                                  # ağız çalkalama, el durulama değildir
        if tip == "dis" and ad == "durula" and any(w.startswith(("su", "köpük", "ağız", "dök")) for w in kel_duz) \
                and not any(w.startswith(("eller", "elin", "eline", "elini", "sabun")) for w in kel_duz):
            ad = "calkala"                                  # "Dök köpüklü suları": ağızdaki köpüklü su, el durulama değildir
        if tip == "yatak" or any(w.startswith(("çarşaf", "yorgan", "yastık", "yastığ", "yatak", "yatağ")) for w in kel_duz):
            # Yatak toplama adımı ekranda gösterilir (çarşafı düzelt / yorganı ört / yastığı koy);
            # genel oyunlar (blok kulesi "yap", sepete atma "topla") adımı öğretmez.
            if any(w.startswith(("çarşaf", "kırışık")) for w in kel_duz):
                ad, ns = "yatakyap", ["carsaf"]
            elif any(w.startswith("yorgan") for w in kel_duz):
                ad, ns = "yatakyap", ["yorgan"]
            elif any(w.startswith(("yastık", "yastığ")) for w in kel_duz):
                ad = "yatakyap"
                ns = ["yatak"] if any(w.startswith(("ayıcık", "ayı")) for w in kel_duz) else ["yastik"]
            elif any(w.startswith(("yatak", "yatağ")) for w in kel_duz) or \
                    (tip == "yatak" and any(w.startswith(("düzelt", "katla", "ört", "çek", "koy", "topla", "yerine")) for w in kel_duz)):
                ad, ns = "yatakyap", ["yatak"]
        if tip == "dis" and ad in EL_SAHNELERI and not any(w.startswith(("elin", "eller", "sabun", "avuç", "parmak", "tırnak")) for w in kel_duz):
            ad = DIS_YEDEK[yedek % len(DIS_YEDEK)]
            yedek += 1
        if tip == "el" and ad in DIS_SAHNELERI:
            ad = EL_YEDEK[yedek % len(EL_YEDEK)]
            yedek += 1
        renk_nesne = satir_firca_rengi(kelimeler(metin))
        if not renk_nesne and any(w.startswith(("havlu", "fırça")) for w in kel_duz):
            renk_nesne = next((n for n in soz_ns if n.startswith("renk_")), None)
        renk = RENK_HEX.get(renk_nesne, "") if renk_nesne else ""
        if ad == "dans":
            out.append(None)
            onceki = "dans"
            continue
        if OYUNLAR[ad][2] and not ns:
            ns = soz_ns or (list(konu_nesneleri) if ad in NESNESIZ_OLMAZ | {"dusun", "oku"} else [])
        if ad == "bin":
            ns = [n for n in ns if n in ARAC] or ["araba"]
        if renk_nesne:                                          # sözdeki renk fırçaya işlenir, boya lekesi ayrıca çıkmaz
            ns = [renkli_firca(renk_nesne) if n == "disfircasi" else n for n in ns]
            ns = [n for n in ns if not n.startswith("renk_")]
        n = gelis[ad] = gelis.get(ad, 0) + 1
        kel = [k.strip(".,!?;:'’") for k in metin.split()]
        adli = [k for k in hep if any(w == KARAKTER_ADI[k] or w.startswith((KARAKTER_ADI[k] + "'", KARAKTER_ADI[k] + "’")) for w in kel)]
        if ad == "dur":                                     # adı geçen, durduran arkadaştır
            uyaran = next((k for k in adli if k != bas), None)
            oy, dost = bas, sorted((k for k in hep if k != bas), key=lambda k: k != uyaran)
        else:
            oy = adli[0] if adli else hep[(n - 1) % len(hep)]
            dost = [k for k in hep if k != oy]
        out.append(dict(ad=ad, ns=ns, bas=oy, es=dost, tek=n - 1, renk=renk, varyant=varyant))
        onceki = ad
    return out


UCLU = {"avuc", "parmak", "elustu", "tirnak", "islat", "durula"}      # ikinci gelişte üç arkadaş yan yana yapar


def ciz(o, c, t, y, sure, vn, v, agiz, acik, sahne_adi):
    """Oyunun o anki karesi; yeni plan hafifçe oturarak açılır."""
    if o["ad"] in UCLU and o["tek"] and len(o["es"]) > 1 and not o.get("panel"):
        ekip = [o["bas"], *o["es"]][:3]
        for i in range(3):
            kay = 1080 * (1 - yumusak((y - 0.08 * i) / 0.3)) * (-1) ** i
            c.save()
            c.clipRect(skia.Rect.MakeXYWH(640 * i, 0, 640, Y))
            c.translate(640 * i + 320, Y / 2 + kay)
            c.scale(0.86, 0.86)
            c.translate(-G / 2, -Y / 2)
            ciz(dict(o, bas=ekip[i], es=[], panel=True), c, t + 0.35 * i, y, sure, vn, v, agiz, acik, sahne_adi)
            c.restore()
        for i in (1, 2):
            c.drawLine(640 * i, -20, 640 * i, Y + 20, cizgi("#ffffff", 16))
        return
    q = 1 + 0.06 * (1 - yumusak(y / 0.22))
    c.save()
    c.translate(G / 2, Y / 2)
    c.scale(q, q)
    c.translate(-G / 2, -Y / 2)
    OYUNLAR[o["ad"]][0](An(c, t, y, sure, vn, v, agiz, acik, o["bas"], o["es"], sahne_adi, o["ns"], o["tek"], o.get("renk", ""), o.get("varyant", 0)))
    c.restore()
