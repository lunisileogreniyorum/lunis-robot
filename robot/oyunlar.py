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
    ("trafik", "trafik ışıklarda =yaya kırmızıda yeşilde kırmızı_yan sarı_yan yeşil_yan kırmızı_dur yeşil_geç"), ("besle", "besle yemle"), ("binek", "sırtın"), ("kovala", "kovala"), ("hasta", "ağrı hasta öksür hapşı hapşu aksır"), ("mikrop", "mikro"), ("sabunla", "sabun yıka"), ("kirli", "kirli kirlen çamur"),
    ("ye", "ısır =ye =yer =yedi =yemiş =yiyor =yiyelim yiyip kemir afiyet"), ("ic", "=iç =içer =içti =içelim içiyor"),
    ("selam", "=amca =teyze =abla öğretmenim"), ("uyan", "uyan günaydın gerin esne gözünü_aç gözlerini_aç"), ("uyu", "uyu uyku uykus ninni rüya mışıl yastı"), ("oku", "kitab kitap masal"), ("cal", "davul gitar çalgı çalıyor =çalar piyano"),
    ("saril", "sarıl kucak"), ("ver", "paylaş hediye =ver =verdi verelim dağıl"), ("topla", "topla sepet =düştü dönüşüm"),
    ("ara", "nerede neredesin kayb kayıp arıyor ararız saklan"), ("uzan", "uzan yakala yetiş"), ("yap", "blok kule yapboz lego"), ("oyna", "oyna oyun"),
    ("bin", "bindi biniyor binelim yola gider direksiyon"), ("uc", "uçar uçu uçal uçak"), ("yuz", "yüzer yüzüyor yüzel yüzme denizd denize"), ("yagis", "yağıyor yağmur yağar şemsiye"),
    ("buyu", "büyüdü büyür büyüyo büyüsün büyüt büyüyünce tohum açıyor açılmış filiz sula"), ("dev", "kocaman büyük dev"), ("minik", "minik küçü ufacık yavru"),
    ("giy", "giy atkı bere mont eldiven şapka"), ("pisir", "pişir karıştır çorba tencere"), ("boya", "boya çiz"), ("dur", "=dur duralım dikkat sakın yavaş"),
    ("uzgun", "üzgün üzül ağla kızgın sinir öfke"), ("dusun", "düşün acaba nasıl neden merak =kim şaşkın şaşırdı"), ("incele", "incele görünmez yakından daire kare üçgen dikdörtgen şekil"), ("gor", "gördü görmüş görünce buldu bulduk baktı bakalım"),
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
    if any(w in k for w in ("banyo", "küvet", "duş")):
        return "banyo"
    if any(w in k for w in ("tuvalet", "lazımlık")):
        return "tuvalet"
    if "kemer" in k:
        return "kemer"
    if "renk" in k and any(w in k for w in ("sarı", "mavi", "kırmızı")):
        return "renk"
    if "sakinleş" in k or "sakinles" in k:
        return "sakin"
    if "karanlık" in k or "gölge" in k:
        return "golge"
    if "balonum" in k or "bedenim" in k:
        return "balon"
    if "giyin" in k:
        return "giyin"
    if "tabağındaki" in k or "gökkuşağı" in k or "renkli tabak" in k:
        return "tabak"
    if "trafik" in k and "ışık" in k:
        return "trafikisik"
    if "yaya" in k:
        return "yaya"
    if "duygu" in k:
        return "duygu"
    if "şekil" in k or "sekil" in k:
        return "sekil"
    if "oyuncak" in k:
        return "oyuncak"
    if "tohum" in k:
        return "tohum"
    if "mevsim" in k:
        return "mevsim"
    if "su iç" in k:
        return "suic"
    if "sihirli" in k:
        return "sihirli"
    if "evde güvenlik" in k or "ev güvenliği" in k:
        return "evguven"
    if "kule" in k:
        return "kule"
    if "hapşır" in k:
        return "hapsirma"
    if "sıra bekle" in k or "sira bekle" in k:
        return "sira"
    if "polis" in k:
        return "polis"
    if "geri dönüşüm" in k or "dönüşüm" in k:
        return "geridonusum"
    if "empati" in k:
        return "empati"
    if "zıt" in k:
        return "zit"
    if "uyku" in k:
        return "aksam"
    if "doktor oyun" in k:
        return "doktoroyun"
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
        if tip == "banyo":
            if any(w.startswith(("durula", "durulan", "akıt")) for w in kel_duz):
                ad, ns = "banyoyap", ["durula"]         # köpüğü durulan (fiil önce: "köpükleri durulan")
            elif any(w.startswith(("kurula", "kurulan", "havlu")) for w in kel_duz):
                ad, ns = "banyoyap", ["kurula"]         # havluyla kurulan
            elif any(w.startswith(("şampuan", "saçın", "saçına", "köpük")) for w in kel_duz):
                ad, ns = "banyoyap", ["kopuk"]          # şampuanla köpürt
            elif any(w.startswith(("su", "islat", "doldur", "ılık")) for w in kel_duz) or ad == "yikan":
                ad, ns = "banyoyap", ["su"]             # suyu aç, küveti doldur
        if tip == "tuvalet":
            if any(w.startswith("sifon") for w in kel_duz):
                ad, ns = "tuvaletyap", ["sifon"]        # sifonu çek
            elif any(w.startswith(("yıka", "ellerini")) for w in kel_duz):
                ad, ns = "tuvaletyap", ["yika"]         # ellerini yıka
            elif any(w.startswith(("otur", "zil", "tuvalet", "lazımlık")) for w in kel_duz):
                ad, ns = "tuvaletyap", ["otur"]         # otur, işini bitir
        if tip == "kemer":
            if any(w.startswith("klik") for w in kel_duz):
                ad, ns = "kemertak", ["klik"]           # klik sesi
            elif any(w.startswith(("kemer", "tak")) for w in kel_duz):
                ad, ns = "kemertak", ["tak"]            # kemeri tak
            elif any(w.startswith("otur") for w in kel_duz):
                ad, ns = "kemertak", ["otur"]           # koltuğa otur
        if tip == "renk":
            eslesme, cift = None, False
            for a_, b_, h_ in (("sarı", "mavi", "yesil"), ("kırmızı", "sarı", "turuncu"), ("kırmızı", "mavi", "mor")):
                if any(w.startswith(a_) for w in kel_duz) and any(w.startswith(b_) for w in kel_duz):
                    eslesme, cift = h_, True
                    break
            if eslesme is None:
                for h_, soz in (("yesil", "yeşil"), ("turuncu", "turuncu"), ("mor", "mor")):
                    if any(w.startswith(soz) for w in kel_duz):
                        eslesme = h_
                        break
            if eslesme and (cift or any(w.startswith(("karış", "oldu")) for w in kel_duz)):
                ad, ns = "renkkaristir", [eslesme]      # iki rengi karıştır, ara renk çıkar
        if tip == "sakin":
            if any(w.startswith(("üfle", "mum")) for w in kel_duz):
                ad, ns = "sakinles", ["mum"]            # mumu üfle
            elif any(w.startswith(("kokla", "çiçek", "nefes")) for w in kel_duz):
                ad, ns = "sakinles", ["cicek"]          # çiçeği kokla
        if tip == "golge":
            if any(w.startswith(("ışık", "isik", "fener", "yak")) for w in kel_duz):
                ad, ns = "golge", ["isik"]              # ışığı yak, oda aydınlansın
            elif any(w.startswith(("gölge", "karanlık", "korku", "dev")) for w in kel_duz):
                ad, ns = "golge", ["golge"]             # dev gölge
        if tip == "balon":
            if any(w.startswith(("hayır", "dokunma", "istemi")) for w in kel_duz):
                ad, ns = "balonkoruma", ["dur"]         # hayır de, elini kaldır
            elif any(w.startswith(("kalp", "sevgi", "güven", "anlat")) for w in kel_duz):
                ad, ns = "balonkoruma", ["kalp"]        # güven, anlat
            elif any(w.startswith(("balon", "sınır", "beden")) for w in kel_duz):
                ad, ns = "balonkoruma", ["balon"]       # koruma balonu
        if tip == "giyin":
            if any(w.startswith(("çorap", "çorab")) for w in kel_duz):
                ad, ns = "giyin", ["corap"]             # önce çorabı giy
            elif any(w.startswith("ayakkab") for w in kel_duz):
                ad, ns = "giyin", ["ayakkabi"]          # ayakkabıyı giy, bağla
            elif any(w.startswith(("fermuar", "ceket", "kazak", "mont")) for w in kel_duz):
                ad, ns = "giyin", ["fermuar"]           # fermuarı çek
        if tip == "duygu":
            if any(w.startswith(("kızgın", "kizgin", "öfke", "sinirlen", "ejderha")) for w in kel_duz):
                ad, ns = "duygular", ["kizgin"]          # kızgın surat, ejderha nefesi
            elif any(w.startswith(("üzgün", "üzül", "ağla", "gözyaş")) for w in kel_duz):
                ad, ns = "duygular", ["uzgun"]
            elif any(w.startswith(("şaşkın", "şaşır", "hayret")) for w in kel_duz):
                ad, ns = "duygular", ["saskin"]
            elif any(w.startswith(("korku", "korkmuş", "korktu", "korkut")) for w in kel_duz):
                ad, ns = "duygular", ["korkmus"]
            elif any(w.startswith(("mutlu", "sevinç", "neşe", "gülümse", "güldü", "gülüyor", "kahkaha")) for w in kel_duz):
                ad, ns = "duygular", ["mutlu"]
            else:
                ad, ns = "duygular", []
        if tip == "sekil":
            ad, ns = "sekiller", []                       # önce söylenen şekil kazanır
            for w in kel_duz:
                if w.startswith(("daire", "yuvarlak")):
                    ns = ["daire"]; break                 # odadaki daireyi bul
                if w.startswith("dikdörtgen"):
                    ns = ["dikdortgen"]; break
                if w.startswith("üçgen"):
                    ns = ["ucgen"]; break
                if w.startswith("kare"):
                    ns = ["kare"]; break
        if tip == "yaya":
            if any(w.startswith(("tut", "elini")) for w in kel_duz):
                ad, ns = "yayagecidi", ["tut"]           # el ele tut
            elif any(w.startswith(("bak", "sol", "sağ", "etraf", "zebra", "çizgi", "geçid")) for w in kel_duz):
                ad, ns = "yayagecidi", ["bak"]           # sağa sola bak
            elif any(w.startswith(("geç", "karşıya")) for w in kel_duz):
                ad, ns = "yayagecidi", ["gec"]           # karşıya geç
            else:
                ad, ns = "yayagecidi", []
        if tip == "trafikisik":
            if any(w.startswith("kırmızı") for w in kel_duz):
                ad, ns = "trafikisik", ["kirmizi"]       # kırmızı yanar, arabalar geçer
            elif any(w.startswith("sarı") for w in kel_duz):
                ad, ns = "trafikisik", ["sari"]           # sarı yanar, arabalar durur
            elif any(w.startswith("yeşil") for w in kel_duz):
                ad, ns = "trafikisik", ["yesil"]          # yeşil yanar, el ele geçer
            else:
                ad, ns = "trafikisik", []
        if tip == "oyuncak":
            if any(w.startswith(("diz", "sırala", "raf")) for w in kel_duz):
                ad, ns = "oyuncaktopla", ["diz"]          # rafa diz
            elif any(w.startswith(("koy", "kutu", "topla", "içine", "at")) for w in kel_duz):
                ad, ns = "oyuncaktopla", ["koy"]          # kutuya koy
            elif any(w.startswith(("bul", "dağınık", "dağıl", "saçıl")) for w in kel_duz):
                ad, ns = "oyuncaktopla", ["bul"]          # dağılmışı bul
            else:
                ad, ns = "oyuncaktopla", []
        if tip == "tohum":
            if any(w.startswith(("tohum", "tanecik", "ekti", "toprağ")) for w in kel_duz):
                ad, ns = "tohum", ["tohum"]               # taneciği toprağa ek
            elif any(w.startswith(("filiz", "çimlen", "yeşer", "sula")) for w in kel_duz):
                ad, ns = "tohum", ["filiz"]               # filiz çıkar
            elif any(w.startswith(("çiçek", "açtı", "tomurcuk")) for w in kel_duz):
                ad, ns = "tohum", ["cicek"]               # çiçek açar
            else:
                ad, ns = "tohum", []
        if tip == "mevsim":
            if any(w.startswith("sonbahar") for w in kel_duz):
                ad, ns = "mevsimler", ["sonbahar"]
            elif any(w.startswith(("ilkbahar", "bahar")) for w in kel_duz):
                ad, ns = "mevsimler", ["ilkbahar"]
            elif any(w.startswith("kış") or w.startswith("karl") or w == "kar" for w in kel_duz):
                ad, ns = "mevsimler", ["kis"]
            elif any(w.startswith("yaz") for w in kel_duz):
                ad, ns = "mevsimler", ["yaz"]
            else:
                ad, ns = "mevsimler", []
        if tip == "suic":
            if any(w.startswith(("solgun", "bük", "boyn", "susuz", "kurudu", "soldu")) for w in kel_duz):
                ad, ns = "suici", ["solgun"]              # çiçek boynunu büktü
            elif any(w.startswith(("açtı", "diril", "canlan", "güzelleş")) for w in kel_duz):
                ad, ns = "suici", ["cicek"]               # su içince çiçek açtı
            elif any(w.startswith(("iç", "bardak", "suluk", "yudum", "su")) for w in kel_duz):
                ad, ns = "suici", ["ic"]                  # suluktan su iç
            else:
                ad, ns = "suici", []
        if tip == "sihirli":
            if any(w.startswith("lütfen") for w in kel_duz):
                ad, ns = "sihirlikelime", ["lutfen"]      # lütfen kapıyı açar
            elif any(w.startswith(("teşekkür", "sağ ol")) or w == "sağ" for w in kel_duz):
                ad, ns = "sihirlikelime", ["tesekkur"]
            elif any(w.startswith(("özür", "afe", "affet")) for w in kel_duz):
                ad, ns = "sihirlikelime", ["ozur"]
            elif any(w.startswith(("günaydın", "merhaba")) for w in kel_duz):
                ad, ns = "sihirlikelime", ["gunaydin"]
            else:
                ad, ns = "sihirlikelime", []
        if tip == "evguven":
            if any(w.startswith("priz") for w in kel_duz):
                ad, ns = "evguvenligi", ["priz"]          # prize dokunma
            elif any(w.startswith(("ilaç", "haplar")) for w in kel_duz):
                ad, ns = "evguvenligi", ["ilac"]          # ilaç yutulmaz
            elif any(w.startswith(("tencere", "ocak", "sıcak", "kaynar")) for w in kel_duz):
                ad, ns = "evguvenligi", ["tencere"]       # sıcak tencere
            elif any(w.startswith(("kaygan", "merdiven", "düşer", "düşme")) for w in kel_duz):
                ad, ns = "evguvenligi", ["kaygan"]        # kaygan zemin
            else:
                ad, ns = "evguvenligi", []
        if tip == "kule":
            if any(w.startswith(("yıkıl", "devril", "düştü", "yıkıldı")) for w in kel_duz):
                ad, ns = "kuleyik", ["yikil"]             # kule yine yıkıldı
            elif any(w.startswith(("tekrar", "baştan", "hata", "normal", "yeniden")) for w in kel_duz):
                ad, ns = "kuleyik", ["tekrar"]            # hata yapmak normal, tekrar dene
            elif any(w.startswith(("kur", "diz", "yap")) for w in kel_duz):
                ad, ns = "kuleyik", ["kur"]               # kuleyi kur
            else:
                ad, ns = "kuleyik", []
        if tip == "hapsirma":
            if any(w.startswith(("mendil", "peçete")) for w in kel_duz):
                ad, ns = "hapsir", ["mendil"]             # mendile hapşır
            elif any(w.startswith(("dirsek", "kolun", "koluna", "kolunu")) for w in kel_duz):
                ad, ns = "hapsir", ["dirsek"]             # dirseğine hapşır
            elif any(w.startswith(("yıka", "eller")) for w in kel_duz):
                ad, ns = "hapsir", ["yika"]               # ellerini yıka
            elif any(w.startswith(("hapş", "aksır")) for w in kel_duz):
                ad, ns = "hapsir", ["hapsu"]              # hapşuu
            else:
                ad, ns = "hapsir", []
        if tip == "sira":
            ad, ns = "sirabekle", []                       # son söylenen eylem kazanır
            for w in kel_duz:
                if w.startswith("kay"):
                    ns = ["kay"]                           # sıra gelince kay
                elif w.startswith("ön") or w.startswith("gel"):
                    ns = ["on"]                            # sıranın önü
                elif w.startswith(("bekle", "sabır", "sırada", "dur")):
                    ns = ["bekle"]                         # sırada bekle
        if tip == "polis":
            if any(w.startswith(("sor", "yardım")) for w in kel_duz):
                ad, ns = "polisbul", ["sor"]              # polis amcaya sor
            elif any(w.startswith(("polis", "görevli", "amca")) for w in kel_duz):
                ad, ns = "polisbul", ["polis"]            # polisi bul
            elif any(w.startswith(("dur", "bekle", "ayrılma", "kıpırda")) for w in kel_duz):
                ad, ns = "polisbul", ["dur"]              # yerinde dur
            else:
                ad, ns = "polisbul", []
        if tip == "doktoroyun":
            if any(w.startswith(("bant", "sargı", "yara")) for w in kel_duz):
                ad, ns = "doktoroyna", ["bant"]
            elif any(w.startswith(("iyileş", "iyi oldu", "geçti")) for w in kel_duz):
                ad, ns = "doktoroyna", ["iyilesti"]
            elif any(w.startswith(("dinle", "stetoskop", "kalb")) for w in kel_duz):
                ad, ns = "doktoroyna", ["dinle"]          # peluşu dinle
            else:
                ad, ns = "doktoroyna", []
        elif any(w.startswith("peluş") for w in kel_duz) or (onceki == "doktoroyna" and any(w.startswith(("bant", "sargı", "dinle", "iyileş", "kalb")) for w in kel_duz)):
            if any(w.startswith(("bant", "sargı")) for w in kel_duz):
                ad, ns = "doktoroyna", ["bant"]           # peluş ayıya bant sar
            elif any(w.startswith(("iyileş", "iyi oldu")) for w in kel_duz):
                ad, ns = "doktoroyna", ["iyilesti"]
            else:
                ad, ns = "doktoroyna", ["dinle"]
        if tip == "geridonusum":
            if any(w.startswith(("kâğıt", "kağıt", "gazete")) for w in kel_duz):
                ad, ns = "geridonusumyap", ["kagit"]      # kâğıt mavi kutuya
            elif any(w.startswith(("cam", "kavanoz")) for w in kel_duz):
                ad, ns = "geridonusumyap", ["cam"]        # cam yeşil kutuya
            elif any(w.startswith(("plastik", "şişe", "pet")) for w in kel_duz):
                ad, ns = "geridonusumyap", ["plastik"]    # şişe sarı kutuya
            else:
                ad, ns = "geridonusumyap", []
        if tip == "empati":
            if any(w.startswith(("paylaş", "dondurma", "güldü", "gülümse")) for w in kel_duz):
                ad, ns = "empati", ["paylas"]             # dondurmayı paylaş
            elif any(w.startswith(("yanın", "otur", "elini", "sarı")) for w in kel_duz):
                ad, ns = "empati", ["yaninda"]            # yanına otur
            elif any(w.startswith(("üzgün", "üzül", "ağla")) for w in kel_duz):
                ad, ns = "empati", ["uzgun"]              # Boncuk üzgün
            else:
                ad, ns = "empati", []
        if tip == "zit":
            if any(w.startswith(("büyük", "dev", "koca", "kocaman")) for w in kel_duz):
                ad, ns = "zitlar", ["buyuk"]              # ayı büyük
            elif any(w.startswith(("küçük", "minik", "ufacık")) for w in kel_duz):
                ad, ns = "zitlar", ["kucuk"]              # karınca küçük
            elif any(w.startswith(("hızlı", "koştu", "koşar")) for w in kel_duz):
                ad, ns = "zitlar", ["hizli"]
            elif any(w.startswith(("yavaş", "kaplumbağ")) for w in kel_duz):
                ad, ns = "zitlar", ["yavas"]
            elif any(w.startswith(("sıcak", "güneş", "ısın")) for w in kel_duz):
                ad, ns = "zitlar", ["sicak"]
            elif any(w.startswith(("soğuk", "buz", "üşü", "karl")) or w == "kar" for w in kel_duz):
                ad, ns = "zitlar", ["soguk"]
            else:
                ad, ns = "zitlar", []
        if tip == "tabak":
            if any(w.startswith(("güç", "süper", "kuvvet", "enerji")) for w in kel_duz):
                ad, ns = "renklitabak", ["guc"]           # yiyince güçlen
            elif any(w.startswith(("yedi", "yiyor", "ye", "ısır", "yemek")) for w in kel_duz):
                ad, ns = "renklitabak", ["ye"]
            elif any(w.startswith(("ekle", "koy", "havuç", "çilek", "elma", "brokoli", "domates", "tabak", "tabağ")) for w in kel_duz):
                ad, ns = "renklitabak", ["ekle"]          # tabağa renk renk ekle
            else:
                ad, ns = "renklitabak", []
        if tip == "aksam":
            if any(w.startswith(("ışık", "isik")) for w in kel_duz):
                ad, ns = "aksamrutini", ["isik"]          # ışıkları kıs
            elif any(w.startswith(("pijama", "giyin", "üstünü")) for w in kel_duz):
                ad, ns = "aksamrutini", ["pijama"]        # pijamayı giy
            elif any(w.startswith(("yat", "uyu", "ninni", "geceler")) for w in kel_duz):
                ad, ns = "aksamrutini", ["yat"]           # iyi geceler
            else:
                ad, ns = "aksamrutini", []
        if tip != "hapsirma" and any(w.startswith("hapş") for w in kel_duz):
            ad = "hasta"                                 # hapşuu: dirseğine/mendile
        if tip != "doktoroyun" and ad != "doktoroyna" and any(w.startswith(("doktor", "stetoskop", "muayene")) for w in kel_duz):
            ad, ns = "goster", ["stetoskop"]             # doktor aletini göster
        if tip != "evguven" and any(w.startswith("priz") for w in kel_duz) and any(w.startswith(("dokunma", "uzak", "hayır", "dikkat")) for w in kel_duz):
            ad, ns = "dur", ["priz"]                     # prize dokunma, uyar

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
