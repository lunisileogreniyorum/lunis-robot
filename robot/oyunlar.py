"""Hangi satırda hangi oyun oynanır?

Bölüm dosyasında "oyunlar" varsa ("ye:elma" gibi, satır başına bir tane) o kullanılır; yoksa oyun sözlerden bulunur.
Aynı oyun geri gelince başka bir karakter oynar ya da yakın bir oyuna geçilir; böylece nakaratlar da birbirine benzemez.
"""
import skia

from . import oyun_gunluk, oyun_temizlik  # noqa: F401  (oyunları kaydeder)
from .oyun_gunluk import (RECYCLING_ALIAS, RECYCLING_MAP, recycling_anahtar, recycling_satirda,  # noqa: F401
                          recycling_metin_anahtarlari, recycling_renk_anahtarlari)  # noqa: F401  (tek kaynak eşleşme)
from .canlandir import OYUNLAR, An, etiket, yumusak
from .cizim import KARAKTERLER, RENK_HEX, SAYI_RENK, cizgi
from .sahneler import G, Y
from .sozler import (KARAKTER_ADI, SAYILAR, TUR_KELIME, _duz, dis_baglam,
                     firca_nesnesi, kanonik_nesne_listesi, kelime_hareketi,
                     kelimeler, karakter_adi, renkli_firca, satir_firca_rengi, yalin)

ARAC = ("araba", "otobus", "tren", "ucak", "gemi", "🚀", "🚁", "🚂", "🚒", "🚓", "🚑", "🚲", "🛵", "🚜", "🚚", "⛵", "🚢", "🚤", "🎈", "🛸", "🛶")

HAYVAN = set("🐰🐇🐱🐈🐶🐕🐮🐄🐂🐑🐏🐐🐴🐎🐘🦒🐻🐼🦕🦖🐔🐓🐣🐥🦆🐢🦔🐫🐪🦓🦌🐒🐵🐷🐖🐹🐭🦏🦛🦘🐨🦙")

# Üstteki önce denenir. "=" tam kelime demektir; ötekiler kelimenin başıyla eşleşir. "_" art arda gelen kelimeleri bağlar.
KOK = [(ad, kok.split()) for ad, kok in (
    ("yuzsil", "sil"), ("macunsik", "macun"), ("aynabak", "ayna"), ("calkala", "çalkala"),
    ("fircala", "çalkala_ağz ağzını_çalkala"), ("musluk", "musluğ musluk"), ("durula", "durula çalkala"), ("islat", "şırıl ıslat"), ("kurula", "kurula havlu"), ("tirnak", "tırna"), ("parmak", "=aralarını =aralarına parmakların_ara"),
    ("elustu", "=üstünü"), ("avuc", "avuçla ovala ovuştur"), ("kopukler", "baloncu köpükler"), ("saat", "saniye"), ("fircala", "fırçala dişle dişi dişini =diş"), ("yikan", "banyo duş küvet şampuan"),
    ("trafik", "trafik ışıklarda =yaya kırmızıda yeşilde kırmızı_yan sarı_yan yeşil_yan kırmızı_dur yeşil_geç"), ("besle", "besle yemle"), ("binek", "sırtın"), ("kovala", "kovala"), ("hasta", "ağrı hasta öksür hapşı hapşu aksır"), ("mikrop", "mikro"), ("sabunla", "sabun yıka"), ("kirli", "kirli kirlen çamur"),
    ("ye", "ısır =ye =yer =yedi =yemiş =yiyor =yiyelim yiyip kemir afiyet"), ("ic", "=iç =içer =içti =içelim içiyor"),
    ("selam", "=amca =teyze =abla öğretmenim"), ("uyan", "uyan günaydın gerin esne gözünü_aç gözlerini_aç"), ("uyu", "uyu uyku uykus ninni rüya mışıl yastı"), ("oku", "kitab kitap masal"),
    ("halka", "halka halkaya =el_ele"), ("cal", "davul gitar çalgı çalıyor =çalar piyano"),
    ("saril", "sarıl kucak"), ("ver", "paylaş hediye =ver =verdi verelim dağıl"), ("topla", "topla sepet =düştü dönüşüm"),
    ("ara", "nerede neredesin kayb kayıp arıyor ararız saklan"), ("uzan", "uzan yakala yetiş"), ("yap", "blok kule yapboz lego"), ("oyna", "oyna oyun"),
    ("bin", "bindi biniyor binelim yola gider direksiyon"), ("uc", "uçar uçu uçal uçak"), ("yuz", "yüzer yüzüyor yüzel yüzme denizd denize"), ("yagis", "yağıyor yağmur yağar şemsiye"),
    ("buyu", "büyüdü büyür büyüyo büyüsün büyüt büyüyünce tohum açıyor açılmış filiz sula"), ("dev", "kocaman büyük dev"), ("minik", "minik küçü ufacık yavru"),
    ("giy", "giy atkı bere mont eldiven şapka"), ("pisir", "pişir karıştır çorba tencere"), ("boya", "boya çiz"), ("dur", "=dur duralım dikkat sakın yavaş"),
    ("uzgun", "üzgün üzül ağla kızgın sinir öfke"), ("dusun", "düşün acaba nasıl neden merak =kim şaşkın şaşırdı"), ("incele", "incele görünmez yakından daire kare üçgen dikdörtgen şekil"), ("gor", "gördü görmüş görünce buldu bulduk baktı bakalım"),
    ("kos", "koş kaç hızlı"), ("yuruyus", "yürü gezdi gezmeye gidiyor adım"), ("selam", "merhaba selam hoşça görüş"), ("sevin", "sevin mutlu neşe yaşa bitti doğdun"),
    ("susle", "süsle süsle süsleyelim süsledik süsler"))]
NESNESIZ_OLMAZ = {"besle", "binek", "ye", "ver", "topla", "uzan", "dev", "minik", "buyu", "boya", "giy", "incele", "gor", "goster"}
# Aynı oyun şarkıda yeniden gelirse sırayla bunlara geçilir.
DEGIS = {"sabunla": ("sabunla", "avuc", "kopukler", "elustu"), "avuc": ("avuc", "sabunla", "elustu", "parmak"), "goster": ("goster", "gor", "oku", "sevin", "dusun"),
         "gor": ("gor", "goster", "incele"), "kos": ("kos", "yuruyus"), "uyu": ("uyu",), "sevin": ("sevin", "halka"), "ye": ("ye",), "dusun": ("dusun", "yakin"),
         "oyna": ("oyna", "kos", "sevin"), "mikrop": ("mikrop", "kovala"), "uc": ("uc",), "ara": ("ara", "incele", "goster"), "selam": ("selam", "yakin"),
         "geridonusumyap": ("geridonusumyap", "goster", "ver", "topla"), "sayilar": ("sayilar", "goster", "gor"),
         "saril": ("saril", "sevin", "goster"), "incele": ("incele", "goster", "gor"),
         "ver": ("ver", "topla", "goster"), "topla": ("topla", "ver", "goster"),
         "susle": ("susle", "sevin", "goster", "halka")}
GECE_BOS = ("yakin", "saril", None)
BOS = ("yakin", None, "halka", "yuruyus", "sevin", "selam")          # sözden iş çıkmazsa sırayla; None: sahnede dans
ARA = ("halka", "yuruyus", "sevin", "yakin")                          # sözsüz yerler


# Adım oyunlarının suffix'i yalnızca çizilebilir nesne değildir; çoğu
# ``oyun:adım`` biçiminde bir sahne adımını da taşır. Bu tablo hem açık
# oyun çözücüsünde hem söz/metadata denetiminde aynı anahtarları korur.
ADIM_NESNELERI = {
    "el_yikama": {"kirli", "islat", "sabun", "kopurt", "durula", "kurula"},
    "banyoyap": {"su", "kopuk", "goz", "durula", "kurula"},
    "tuvaletyap": {"sinyal", "otur", "sifon", "yika"},
    "kemertak": {"otur", "tak", "klik"},
    "renkkaristir": {"yesil", "turuncu", "mor"},
    "sakinles": {"cicek", "nefes", "mum"},
    "balonkoruma": {"balon", "dur", "kalp"},
    "golge": {"golge", "nasil", "isik"},
    "giyin": {"corap", "ayakkabi", "fermuar", "dugme"},
    "susle": {"top", "yildiz", "hediye"},
    "yatakyap": {"carsaf", "yorgan", "yastik", "yatak"},
    "duygular": {"mutlu", "uzgun", "kizgin", "saskin", "korkmus"},
    "sekiller": {"daire", "kare", "ucgen", "dikdortgen"},
    "yayagecidi": {"tut", "bak", "gec"},
    "trafikisik": {"kirmizi", "sari", "yesil"},
    "oyuncaktopla": {"bul", "koy", "diz"},
    "tohum": {"tohum", "filiz", "cicek"},
    "mevsimler": {"ilkbahar", "yaz", "sonbahar", "kis"},
    "suici": {"solgun", "ic", "cicek"},
    "sihirlikelime": {"lutfen", "tesekkur", "ozur", "gunaydin"},
    "evguvenligi": {"priz", "tencere", "ilac", "kaygan"},
    "kuleyik": {"kur", "yikil", "tekrar"},
    "hapsir": {"hapsu", "dirsek", "mendil", "yika"},
    "sirabekle": {"bekle", "kay", "on"},
    "polisbul": {"dur", "polis", "sor"},
    "doktoroyna": {"dinle", "bant", "iyilesti"},
    "empati": {"uzgun", "yaninda", "paylas"},
    "zitlar": {"agir", "hafif", "buyuk", "kucuk", "hizli", "yavas", "sicak", "soguk"},
    "renklitabak": {"ekle", "ye", "guc"},
    "aksamrutini": {"pijama", "isik", "yat"},
    "sayilar": {"eksik", "fazla", *map(str, range(1, 11))},
}


def adim_nesnesi(ad, deger):
    return str(deger) in ADIM_NESNELERI.get(ad, set())


def coz(yazili, nesne_bul):
    """"ye:elma+muz" -> ("ye", ["elma", "muz"]); tanınmayan oyun -> (None, [...])."""
    ham_ad, _, ek = str(yazili or "").partition(":")
    ham_ad = ham_ad.strip()
    # yalin, alt çizgiyi de siler; ``el_yikama`` gibi kayıtlı oyun adlarını
    # kaybetmemek için önce OYUNLAR'daki gerçek anahtarla eşleştiriyoruz.
    ad = next((k for k in OYUNLAR if k == ham_ad or yalin(k) == yalin(ham_ad)), yalin(ham_ad))
    if ad == "geridonusumyap":      # adım adı nesne değildir: RECYCLING_MAP anahtarına çöz (plastik->plastik_sise)
        ns = [k for k in (recycling_anahtar(x.strip()) for x in ek.replace(",", "+").split("+") if x.strip()) if k]
        return ad, ns
    adim_ns = ADIM_NESNELERI.get(ad, set())
    ns = []
    for x in (p.strip() for p in ek.replace(",", "+").split("+") if p.strip()):
        n = x if x in adim_ns else nesne_bul(x)
        if n:
            ns.append(n)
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
    if any(w in k for w in ("diş", "dis", "macun")):   # "fırça" tek başına diş demek değildir: boya fırçası da fırçadır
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
    if "balonum" in k or "bedenim" in k or "görünmez balon" in k:
        return "balon"
    if "giyin" in k or "kıyafet" in k or "kiyafet" in k:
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
    if any(w in k for w in ("yılbaşı", "yilbasi", "yeni yıl", "yeni yil", "noel")):
        return "yilbasi"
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
    if "geri dönüşüm" in k or "dönüşüm" in k or "geri donusum" in k or "donusum" in k:
        return "geridonusum"
    if "empati" in k:
        return "empati"
    if "zıt" in k:
        return "zit"
    if "uyku" in k:
        return "aksam"
    if "doktor" in k or "stetoskop" in k:
        return "doktoroyun"
    if "sayı" in k or "sayi" in k:
        return "sayi"
    if any(w in k for w in ("harf", "alfabe")) or "abc" in k:
        return "harf"
    if any(w in k for w in ("hava durumu", "yağmur", "kar yağ", "meteoroloji", "fırtına")):
        return "hava"
    if any(w in k for w in ("uzay", "gezegen", "roket")):
        return "uzay"
    if any(w in k for w in ("meyve", "sebze")):
        return "meyve"
    if any(w in k for w in ("deniz altı", "denizaltı", "okyanus", "deniz hayvan")):
        return "deniz"
    if "meslek" in k:
        return "meslek"
    return None


def plan(satirlar, bolumler, nesne_bul, konu_nesneleri, sayilan, bas, es, konu="", varyant=0, yeni_kurallar=None):
    """Her satır için dict(ad, ns, bas, es, tek, renk, varyant) ya da None (sahnede dans). nesne_bul(yazı, soz): nesne adı ya da None.

    Söz-çizim uyumu burada zorlanır: satırdaki renk (pembe fırça) fırçaya, eylem (havluyla sil, macun sık)
    ilgili sahneye taşınır; konu dişse el-yıkama sahneleri dişe özel sahnelere çevrilir. Varyant tohumu
    (bölüme özgü) aynı oyunun başka videoda başka türlü çizilmesini sağlar.
    ``yeni_kurallar`` bütün planın sürümüdür; kısmi bayraklı kayıtlarda tek bölümün değil,
    bütün şarkının eylem kilidi aynı şekilde uygulanır."""
    if yeni_kurallar is None:
        # Doğrudan legacy çağrılarda mevcut bölüm bayrağı davranışı korunur.
        yeni_kurallar = any(isinstance(x, dict) and x.get("gelecek_kurallari") for x in bolumler)
    tip = konu_tipi(konu)
    # Şarkının bütünü diş şarkısıysa (diş/macun/ağız geçen satır var) fırça o şarkıda diş fırçasıdır; boya şarkısında boya fırçası.
    sarkida_dis = tip == "dis" or any(_duz(w[0]).startswith(("diş", "macun", "ağız")) for s in satirlar for w in s.get("k") or [])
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
        # Karakterin özel adı nesne listesiyle karışmasın; tür/karakter adı
        # aynıysa (Sincap) hayvan kaydı korunur. Bu, kalite bağının da kullandığı
        # aynı metin->nesne kuralıdır.
        soz_ns = []
        for kelime in kelimeler(metin):
            nesne = nesne_bul(kelime, True)
            karakter = karakter_adi(kelime)
            if karakter:
                tur = KARAKTERLER.get(karakter, {}).get("tur")
                if nesne != (f"bas_{tur}" if tur else None):
                    continue
            if nesne and nesne not in soz_ns:
                soz_ns.append(nesne)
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
        dis_hatti = dis_baglam(kelimeler(metin)) or (sarkida_dis and any(w.startswith("fırça") for w in kel_duz))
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
            elif any(w.startswith(("göz", "geriye", "yakma", "yakmasın")) for w in kel_duz) or "eğ" in kel_duz:
                ad, ns = "banyoyap", ["goz"]            # başını geriye eğ, şampuan gözünü yakmasın
            elif any(w.startswith(("kurula", "kurulan", "havlu")) for w in kel_duz):
                ad, ns = "banyoyap", ["kurula"]         # havluyla kurulan
            elif any(w.startswith(("şampuan", "saçın", "saçına", "köpük")) for w in kel_duz):
                ad, ns = "banyoyap", ["kopuk"]          # şampuanla köpürt
            elif any(w.startswith(("su", "islat", "doldur", "ılık")) for w in kel_duz) or ad == "yikan":
                ad, ns = "banyoyap", ["su"]             # suyu aç, küveti doldur
        if tip == "tuvalet":
            if any(w.startswith(("sıkış", "hisset", "karnım", "karnın")) for w in kel_duz) or "tuvaletim" in kel_duz:
                ad, ns = "tuvaletyap", ["sinyal"]       # vücudunun sinyalini fark et: tuvaletim geldi
            elif any(w.startswith("sifon") for w in kel_duz):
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
            elif any(w.startswith(("kokla", "çiçek")) for w in kel_duz):
                ad, ns = "sakinles", ["cicek"]          # çiçeği kokla
            elif any(w.startswith(("nefes", "derin", "soluk")) for w in kel_duz):
                ad, ns = "sakinles", ["nefes"]          # derin nefes al, 1-2-3 say
        if tip == "golge":
            if any(w.startswith(("engel", "arkasın")) for w in kel_duz) or "oluşur" in kel_duz:
                ad, ns = "golge", ["nasil"]             # ışık engelin arkasından geçemez, gölge oluşur
            elif any(w.startswith(("ışık", "isik", "fener", "yak")) for w in kel_duz):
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
            if any(w.startswith(("düğme", "dugme", "ilikle")) for w in kel_duz):
                ad, ns = "giyin", ["dugme"]             # düğmeleri tek tek ilikle
            elif any(w.startswith(("çorap", "çorab")) for w in kel_duz):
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
            # Yalnız açık mevsim/yaşamsal ipucu veren satırı mevsim oyununa
            # kilitle. Genel satırlarda sözden türetilen oyun ve nesne korunur;
            # aksi halde bütün video tek bir tam ekran `mevsimler` sahnesine döner.
            # Mevsim adı ilk (adım) kayıttır; sözdeki çiçek/güneş/yaprak gibi
            # nesneler ikinci ve sonraki kayıtlarda korunur. Böylece
            # ``mevsimler`` animasyonu hem mevsimi hem eşyayı aynı plandan okur.
            mevsim_adim = None
            if any(w.startswith("sonbahar") for w in kel_duz):
                mevsim_adim = "sonbahar"
            elif any(w.startswith(("ilkbahar", "bahar")) for w in kel_duz):
                mevsim_adim = "ilkbahar"
            elif any(w.startswith(("kış", "kıs", "karl")) or w == "kar" for w in kel_duz):
                mevsim_adim = "kis"
            elif any(w.startswith("yaz") for w in kel_duz):
                mevsim_adim = "yaz"
            elif any(w.startswith(("sarar", "sarari", "dokul", "ruzgar", "yaprak")) for w in kel_duz):
                mevsim_adim = "sonbahar"
            if mevsim_adim:
                ad = "mevsimler"
                ns = [mevsim_adim, *[n for n in soz_ns if n not in {"ilkbahar", "yaz", "sonbahar", "kis"}]]
            # Diğer satırlarda önceki sözden oyun seçimi aynen korunur.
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
        if tip == "geridonusum" or ad == "geridonusumyap":
            # Tek kaynak RECYCLING_MAP: metindeki atık, yoksa cevap rengi;
            # hiçbiri belirsizse açık oyun kaydı da kullanılmaz/rastgele seçilmez.
            metin_kel = kelimeler(metin)
            metin_atiklar = recycling_metin_anahtarlari(metin_kel)
            metin_renkler = recycling_renk_anahtarlari(metin_kel)
            anahtar = recycling_satirda(metin_kel)
            if not anahtar and not metin_atiklar and not metin_renkler and ns:
                anahtar = recycling_anahtar(ns[0])
            if anahtar:
                ad, ns = "geridonusumyap", [anahtar]
            else:
                # Belirsiz/çelişkili metin veya genel soru nötr oyunla kalır;
                # geridonusumyap render'ı artık a.tek üzerinden atık seçmez.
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
            if any(w.startswith(("ağır", "kaldıram", "kaldırmak", "yük")) for w in kel_duz):
                ad, ns = "zitlar", ["agir"]              # ağır kayayı kaldırmak zor
            elif any(w.startswith(("hafif", "tüy", "uçtu", "uçuver")) for w in kel_duz):
                ad, ns = "zitlar", ["hafif"]             # hafif balon/tüy kolayca uçar
            elif any(w.startswith(("büyük", "dev", "koca", "kocaman")) for w in kel_duz):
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
        if tip == "el":
            if any(w.startswith(("durula", "durulan", "akıt")) for w in kel_duz):
                ad, ns = "el_yikama", ["durula"]        # köpüğü durula
            elif any(w.startswith(("kurula", "kurulan", "havlu")) for w in kel_duz):
                ad, ns = "el_yikama", ["kurula"]        # havluyla kurula
            elif any(w.startswith(("köpür", "köpükle", "ovuştur", "ovun", "avuç", "parmak", "tırnak")) for w in kel_duz) or "20" in kel_duz or any(w.startswith("saniye") for w in kel_duz):
                ad, ns = "el_yikama", ["kopurt"]        # 20 saniye köpürt: avuç, parmak araları, tırnaklar
            elif any(w.startswith("sabun") for w in kel_duz):
                ad, ns = "el_yikama", ["sabun"]         # sabunu al
            elif any(w.startswith(("ıslat", "islat", "şırıl", "musluk")) for w in kel_duz):
                ad, ns = "el_yikama", ["islat"]         # önce ellerini ıslat
            elif any(w.startswith(("kirli", "mikrop")) for w in kel_duz):
                ad, ns = "el_yikama", ["kirli"]         # kirli ellerde mikroplar
        if tip == "sayi":
            sayi = None
            for w in kelimeler(metin):
                sade = w.strip(".,!?;:'’").lower()
                if sade in SAYILAR:
                    sayi = SAYILAR[sade]
                    break
                if sade.isdigit() and 1 <= int(sade) <= 10:
                    sayi = int(sade)
                    break
            if any(w.startswith(("eksik", "azal", "bitti", "kaybol")) for w in kel_duz):
                ad, ns = "sayilar", ["eksik"]           # sepette çilek eksik, boş yerleri say
            elif any(w.startswith(("fazla", "çok", "taştı")) for w in kel_duz):
                ad, ns = "sayilar", ["fazla"]           # çilek fazla, sepet taşıyor
            elif sayi:
                ad, ns = "sayilar", [str(sayi)]         # sepette 3 çilek: üç çilek belirir
            else:
                ad, ns = "sayilar", []                  # sayı sözü yoksa sıra sahneden gelir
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
        if not renk_nesne and (any(w.startswith("havlu") for w in kel_duz)
                               or (dis_hatti and any(w.startswith("fırça") for w in kel_duz))):
            renk_nesne = next((n for n in soz_ns if n.startswith("renk_")), None)
        renk = RENK_HEX.get(renk_nesne, "") if renk_nesne else ""
        if not renk and tip != "dis" and not dis_hatti and any(w.startswith("fırça") for w in kel_duz):
            renk = RENK_HEX.get(next((n for n in soz_ns if n.startswith("renk_")), ""), "")   # boya fırçasının rengi elde tutulan nesneye işlenir
        # ``giy`` yalnızca giyilebilir bir nesneyle anlamlıdır. Yazarın eski
        # ipucundaki ``giy:semsiye`` gibi kayıtları körlemesine render etmez;
        # sözdeki nesneye göre şemsiye sahnesine veya nötr gösterime döner.
        if ad == "giy":
            tum_ns = list(dict.fromkeys([*ns, *soz_ns]))
            giysi_var = any(n in oyun_gunluk.GIY_NESNELERI or n in oyun_gunluk.GIY_ALIAS for n in tum_ns)
            if tum_ns and not giysi_var:
                if "semsiye" in tum_ns:
                    ad = "yagis"
                    ns = ["semsiye", *[n for n in tum_ns if n != "semsiye"]]
                else:
                    ad, ns = "goster", tum_ns
        if yeni_kurallar:
            from .video_kurallari import eylem_kilidi

            # Sözdeki somut eylem, bilinmeyen oyun adı veya varsayılan dans
            # seçiminden önce geçer; böylece zıplama/alkış satırı None olmaz.
            kilit = eylem_kilidi(metin)
            if kilit:
                ad = kilit[0]
                ns = list(dict.fromkeys([*ns, *soz_ns]))
        if bolumler[b].get("tur") in ("giris", "veda"):      # sesli anonslarda hep birlikte el sallanır; rastgele oyun kesimi yok
            ad, ns, renk = "selam", [], ""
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
        if tip != "dis" and not dis_hatti and any(n.startswith("disfircasi") for n in ns):
            bf = firca_nesnesi(kelimeler(metin))                # boya bağlamı: diş fırçası değil boya fırçası çizilir
            ns = [bf if n.startswith("disfircasi") else n for n in ns]
        n = gelis[ad] = gelis.get(ad, 0) + 1
        kel = [k.strip(".,!?;:'’") for k in metin.split()]
        adli = [k for k in hep if any(w == KARAKTER_ADI[k] or w.startswith((KARAKTER_ADI[k] + "'", KARAKTER_ADI[k] + "’")) for w in kel)]
        turler = [TUR_KELIME[tk] for w in kel_duz for tk in TUR_KELIME if w.startswith(tk)]
        turcu = next((k for k in hep if KARAKTERLER.get(k, {}).get("tur") in turler), None)
        if ad in ("ye", "ic") and turler and not turcu and not adli:
            ad = "gor"                                     # tavuk/eşek gibi karakteri olmayan hayvan onun yerine yiyip içmesin: hayvanı göster
            hayvan = next((x for tk in TUR_KELIME if TUR_KELIME[tk] in turler for x in [nesne_bul(TUR_KELIME[tk]), nesne_bul(tk)] if x), None)
            ns = ([hayvan] if hayvan else []) + [x for x in ns if x != hayvan]
        if ad == "dur":                                     # adı geçen, durduran arkadaştır
            uyaran = next((k for k in adli if k != bas), None)
            oy, dost = bas, sorted((k for k in hep if k != bas), key=lambda k: k != uyaran)
        else:
            if ad in ("besle", "ver") and (not adli or adli[0] == bas or f"bas_{KARAKTERLER.get(adli[0], {}).get('tur')}" in ns or adli[0] in ns):
                oy = bas                                   # besleyen/veren sabit başrol: hayvan kendini beslemez
            elif adli:
                oy = adli[0]
            elif turcu and ad in ("ye", "ic", "gor", "goster"):
                oy = turcu                                 # sözdeki tür sahnedeyse o türün karakteri oynar
            elif ad == "goster" or bolumler[b].get("tur") in ("giris", "veda"):
                oy = bas                                   # gösteren ve giriş/veda sözleri hep başrolündür
            else:
                oy = hep[(n - 1) % len(hep)]
            dost = [k for k in hep if k != oy]
        # Nesne gerektiren oyunlarda açık oyun adı/eylem korunur; fakat
        # nesne listesi metindeki kanonik kayıtlarla birleştirilir. Böylece
        # ``oku:dino+yildiz`` gibi eski/yanlış suffix, sözdeki kitabı
        # sessizce görmezden gelemez. Adım oyunları (el_yikama, yatakyap...)
        # ``OYUNLAR[ad][2] == False`` olduğu için buraya girmez.
        if ad in OYUNLAR and OYUNLAR[ad][2] and soz_ns:
            metin_ns = [n for n in soz_ns if ad == "trafik" or not n.startswith("renk_")]
            if ad == "bin":
                metin_ns = [n for n in metin_ns if n in ARAC]
            if metin_ns:
                if ad == "besle":
                    hayvan = list(dict.fromkeys(n for n in [*ns, *metin_ns]
                                                if n.startswith("bas_") or n in HAYVAN))
                    if not hayvan:
                        hayvan = ["bas_tavsan"]
                    diger = list(dict.fromkeys(n for n in [*metin_ns, *ns]
                                               if n not in hayvan and not n.startswith("renk_")))
                    renk_ns = [n for n in [*metin_ns, *ns] if n.startswith("renk_")]
                    ns = list(dict.fromkeys([*hayvan, *diger, *renk_ns]))
                else:
                    ns = list(dict.fromkeys([*metin_ns, *ns]))
        ns = kanonik_nesne_listesi(ns)
        # --- Q5b mevsim kilidi ve anlam denetimi ---------------------------
        # Kış temasında yaz nesneleri sahneye giremez; "top" kar topudur.
        # "El ele halka olalım" enstrüman çalma değil, el ele tutuşan grup
        # sahnesidir; "üst üste dizelim" blok kulesi değil kar topu yığmadır.
        from .kalite_kurallari import mevsim_tema
        mevsim = mevsim_tema(konu)
        if mevsim == "kis":
            # Adım oyunlarının (süsle: top/yildiz/hediye) adım adları nesne
            # değildir: "top" adımı kar topuna çevrilmez.
            if not ADIM_NESNELERI.get(ad):
                ns = ["kartopu" if n == "top" else n for n in ns]
            ns = [n for n in ns if n not in {"gunes", "semsiye", "dondurma", "elma", "cicek", "gokkusagi"}]
            if ad == "yagis" and any(w.startswith(("yagmur", "semsiye")) for w in kel_duz):
                ad, ns = "yagis", ["kar"]                    # kışta yağmur değil kar yağar
        if any(w.startswith("halka") for w in kel_duz) or "el ele" in " ".join(kel_duz):
            if ad in ("cal", "dans", "sevin", "susle"):
                ad = "halka"                                  # el ele tutuş, birlikte sallan
        if ad == "yap" and any(w.startswith(("üst", "uste", "diz", "yığ", "yig")) for w in kel_duz):
            ns = ["kartopu" if mevsim == "kis" else (ns[0] if ns else "kartopu")]
        yeni_oyun = dict(ad=ad, ns=ns, bas=oy, es=dost, tek=n - 1, renk=renk, varyant=varyant)
        if yeni_kurallar:
            from .video_kurallari import oyun_hati

            oyun_hati(yeni_oyun, dict(metin=metin, bolum=b, bas=0.0, son=0.0))
        out.append(yeni_oyun)
        onceki = ad
    return out


UCLU = {"avuc", "parmak", "elustu", "tirnak", "islat", "durula"}      # ikinci gelişte üç arkadaş yan yana yapar


# Adım etiketi: hangi sahnenin hangi adımında ekranın üstünde ne yazsın? (no, metin, renk)
# Çocuk sesi kapatsa bile adımı ve sonucu görür: "Sarı + Mavi = Yeşil!", "Kırmızı yandı: DUR!" gibi.
ETIKET = {
    "el_yikama": {"kirli": (1, "Kirli ellerde yaramaz mikroplar var!", "#8b6bff"), "islat": (2, "Önce ellerini ıslat!", "#3d95f5"),
                  "sabun": (3, "Şimdi sabunu al!", "#ff5da2"), "kopurt": (4, "20 saniye köpürt: avuç, parmak araları, tırnaklar!", "#ff8a1f"),
                  "durula": (5, "Köpüğü suyla durula!", "#3d95f5"), "kurula": (6, "Havluyla kurula, pırıl pırıl!", "#2fb36d")},
    "banyoyap": {"su": (1, "Suyu aç, küveti doldur!", "#3d95f5"), "kopuk": (2, "Şampuanla saçını köpürt!", "#ff5da2"),
                 "goz": (3, "Başını geriye eğ: şampuan gözünü yakmasın!", "#ff8a1f"), "durula": (4, "Köpüğü suyla durula!", "#3d95f5"),
                 "kurula": (5, "Havluyla kurulan!", "#2fb36d")},
    "tuvaletyap": {"sinyal": (1, "Tuvaletim geldi! Hemen tuvalete git!", "#ffb347"), "otur": (2, "Klozete otur!", "#ff8fb2"),
                   "sifon": (3, "Sifonu çek!", "#3d95f5"), "yika": (4, "Ellerini sabunla yıka!", "#2fb36d")},
    "kemertak": {"otur": (1, "Koltuğa otur!", "#3d95f5"), "tak": (2, "Kemeri göğsünden geçir, tak!", "#ff8a1f"),
                 "klik": (3, "Klik! Kemer kilitlendi, güvendesin!", "#2fb36d")},
    "renkkaristir": {"yesil": (None, "Sarı + Mavi = Yeşil!", "#2fb36d"), "turuncu": (None, "Kırmızı + Sarı = Turuncu!", "#ff8a1f"),
                     "mor": (None, "Kırmızı + Mavi = Mor!", "#8b6bff")},
    "sakinles": {"cicek": (1, "Çiçeği kokla: yavaşça nefes al!", "#ff8fb2"), "nefes": (2, "Derin nefes al... 1-2-3 say!", "#3d95f5"),
                 "mum": (3, "Şimdi yavaşça mumu üfle!", "#ffb347")},
    "balonkoruma": {"balon": (1, "Bedenim bana ait: koruma balonum var!", "#8fc7f2"), "dur": (2, "Hayır! Dokunma!", "#f5404e"),
                    "kalp": (3, "Güvendiğin bir büyüğe anlat!", "#ff5da2")},
    "golge": {"golge": (1, "Dev gölge... korkma, bu bir gölge!", "#5b7cff"), "nasil": (2, "Işık engelin arkasından geçemez: gölge oluşur!", "#ffb347"),
              "isik": (3, "Feneri yak: oda aydınlanır, gölge küçülür!", "#ffd22e")},
    "giyin": {"corap": (1, "Çorapları giy: sağa sağ, sola sol!", "#ff5da2"), "ayakkabi": (2, "Ayakkabıları giy, bağcıklarını bağla!", "#3d95f5"),
              "fermuar": (3, "Fermuarı yukarı çek!", "#2fb36d"), "dugme": (4, "Düğmeleri tek tek ilikle!", "#ff8a1f")},
    "yatakyap": {"carsaf": (1, "Çarşafı düzelt!", "#3d95f5"), "yorgan": (2, "Yorganı üstüne çek!", "#ff8fb2"),
                 "yastik": (3, "Yastığı başına koy!", "#ffb347"), "yatak": (4, "Yatak hazır!", "#2fb36d")},
    "duygular": {"mutlu": (None, "Mutlu!", "#ffb347"), "uzgun": (None, "Üzgün...", "#5b7cff"),
                 "kizgin": (None, "Kızgın! Önce derin nefes al!", "#f5404e"), "saskin": (None, "Şaşkın!", "#8b6bff"),
                 "korkmus": (None, "Korkmuş...", "#19b5c9")},
    "sekiller": {"daire": (None, "Daire! Yuvarlak saate bak!", "#f5404e"), "kare": (None, "Kare! Köşeli pencereye bak!", "#3d95f5"),
                 "ucgen": (None, "Üçgen! Sivri çatıya bak!", "#2fb36d"), "dikdortgen": (None, "Dikdörtgen! Uzun kitaba bak!", "#ff8a1f")},
    "yayagecidi": {"bak": (1, "Önce sola, sağa, sola bak!", "#ffb347"), "tut": (2, "El ele tutuş!", "#ff5da2"),
                   "gec": (3, "Beyaz çizgilerden karşıya geç!", "#2fb36d")},
    "trafikisik": {"kirmizi": (None, "Kırmızı yandı: DUR!", "#f5404e"), "sari": (None, "Sarı yandı: BEKLE!", "#ffb347"),
                   "yesil": (None, "Yeşil yandı: GEÇ!", "#2fb36d")},
    "oyuncaktopla": {"bul": (1, "Dağınık oyuncakları bul!", "#ffb347"), "koy": (2, "Oyuncakları kutuya koy!", "#3d95f5"),
                     "diz": (3, "Rafa diz: oda tertemiz!", "#2fb36d")},
    "tohum": {"tohum": (1, "Küçük tohumu toprağa ek!", "#8a5a34"), "filiz": (2, "Filiz çıktı: su ve güneş!", "#2fb36d"),
              "cicek": (3, "Çiçek açtı!", "#ff5da2")},
    "mevsimler": {"ilkbahar": (None, "İlkbahar: çiçekler açar!", "#ff8fb2"), "yaz": (None, "Yaz: güneşli ve sıcak!", "#ffb347"),
                  "sonbahar": (None, "Sonbahar: yapraklar dökülür, şemsiyeni al!", "#f0904a"), "kis": (None, "Kış: kar yağar, sıcak giyin!", "#5b7cff")},
    "suici": {"solgun": (None, "Çiçek susuzluktan boynunu büktü!", "#ffb347"), "ic": (None, "Su iç: susuzluğun geçsin!", "#3d95f5"),
              "cicek": (None, "Çiçeğe su ver: canlandı!", "#2fb36d")},
    "sihirlikelime": {"lutfen": (None, "Lütfen demek kapıyı açar!", "#ff8fb2"), "tesekkur": (None, "Teşekkür ederim!", "#2fb36d"),
                      "ozur": (None, "Özür dilerim!", "#8b6bff"), "gunaydin": (None, "Günaydın!", "#ffb347")},
    "evguvenligi": {"priz": (None, "Prize dokunma! Tehlikeli!", "#f5404e"), "tencere": (None, "Sıcak tencereye dokunma!", "#ff8a1f"),
                    "ilac": (None, "İlaçları yutma, uzak dur!", "#8b6bff"), "kaygan": (None, "Kaygan zeminde yavaş yürü!", "#ffb347")},
    "kuleyik": {"kur": (1, "Kuleyi kur!", "#3d95f5"), "yikil": (2, "Kule yıkıldı...", "#f5404e"),
                "tekrar": (3, "Hata yapmak normal: tekrar dene!", "#2fb36d")},
    "hapsir": {"hapsu": (None, "Hapşuu!", "#ff8a1f"), "dirsek": (None, "Dirseğinin içine hapşır!", "#3d95f5"),
               "mendil": (None, "Mendile hapşır, sonra çöpe at!", "#2fb36d"), "yika": (None, "Sonra ellerini yıka!", "#ff5da2")},
    "sirabekle": {"bekle": (1, "Sırada sabırla bekle!", "#ffb347"), "kay": (2, "Sıra gelince kay!", "#3d95f5"),
                  "on": (3, "Sıra sende!", "#2fb36d")},
    "polisbul": {"dur": (1, "Kaybolursan yerinde dur, bekle!", "#ffb347"), "polis": (2, "Polis amcayı bul!", "#3d95f5"),
                 "sor": (3, "Polis amcadan yardım iste!", "#2fb36d")},
    "doktoroyna": {"dinle": (1, "Oyuncak ayıyı stetoskopla dinle!", "#ff5da2"), "bant": (2, "Yara bandını yapıştır!", "#ffb347"),
                   "iyilesti": (3, "Ayıcık iyileşti!", "#2fb36d")},
    "geridonusumyap": {**{k: (None, v["renk"].lower(), v["renk_hex"]) for k, v in RECYCLING_MAP.items()},
                       "plastik": (None, "sarı", RECYCLING_MAP["plastik_sise"]["renk_hex"]),
                       "cam": (None, "yeşil", RECYCLING_MAP["cam_sise"]["renk_hex"])},
    "empati": {"uzgun": (1, "Boncuk üzgün... nedenini dinle!", "#5b7cff"), "yaninda": (2, "Yanına otur, elini tut!", "#ff8fb2"),
               "paylas": (3, "Dondurmayı paylaş, gülümsesin!", "#ff5da2")},
    "zitlar": {"buyuk": (None, "Büyük!", "#8a5a34"), "kucuk": (None, "Küçük!", "#39415e"), "hizli": (None, "Hızlı!", "#f5404e"),
               "yavas": (None, "Yavaş...", "#2fb36d"), "sicak": (None, "Sıcak!", "#ff8a1f"), "soguk": (None, "Soğuk! Brrr...", "#5b7cff"),
               "agir": (None, "Ağır! Kaldırmak çok zor!", "#6e7c8e"), "hafif": (None, "Hafif! Kolayca kalkar, uçar gider!", "#19b5c9")},
    "renklitabak": {"ekle": (1, "Tabağa renk renk yiyecekler ekle!", "#2fb36d"), "ye": (2, "Yemeğini ye!", "#ffb347"),
                    "guc": (3, "Havuç gözlere, renkli yemek güce!", "#f5404e")},
    "aksamrutini": {"pijama": (1, "Pijamayı giy, ayıcığını al!", "#8b6bff"), "isik": (2, "Işıkları kıs!", "#ffb347"),
                    "yat": (3, "Yatağa yat: iyi geceler!", "#5b7cff")},
    "avuc": {"": (None, "Avuçların içini ovuştur!", "#ff5da2")},
    "parmak": {"": (None, "Parmak aralarını ovuştur!", "#ff8a1f")},
    "elustu": {"": (None, "Elinin üstünü ovuştur!", "#3d95f5")},
    "tirnak": {"": (None, "Tırnaklarının altını ovuştur!", "#8b6bff")},
    "islat": {"": (None, "Ellerini suyla ıslat!", "#3d95f5")},
    "durula": {"": (None, "Köpüğü suyla durula!", "#19b5c9")},
    "saat": {"": (None, "20 saniye köpürtmeye devam!", "#f5404e")},
    "macunsik": {"": (None, "Nohut kadar macun sık!", "#3d95f5")},
    "aynabak": {"": (None, "Aynada dişlerine bak!", "#19b5c9")},
    "fircala": {"": (None, "Dişlerini fırçala!", "#2fb36d")},
    "calkala": {"": (None, "Ağzını suyla çalkala!", "#3d95f5")},
    "kurula": {"": (None, "Havluyla kurula!", "#ff5da2")},
    "yuzsil": {"": (None, "Yüzünü havluyla sil!", "#ff8fb2")},
}


def _etiket(c, o):
    ad = o["ad"]
    # Geri dönüşümde tek kaynak popup Klip._popup_ciz içindeki canonical
    # kayıttır. Burada ikinci bir renk etiketi çizmek Q2/Q4'i ihlal eder.
    if ad == "geridonusumyap":
        return
    n = str(o["ns"][0]) if o["ns"] else ""
    if ad == "sayilar":
        if n == "eksik":
            etiket(c, "Eksik! Boş yuvaları say: sepette 7 çilek var", renk="#8b6bff")
        elif n == "fazla":
            etiket(c, "Fazla! Sepette 10 çilekten çok var", renk="#f5404e")
        elif n.isdigit() and 1 <= int(n) <= 10:
            etiket(c, "çilek say!", no=int(n), renk=SAYI_RENK[int(n) - 1])
        else:
            k = o["tek"] % 10 + 1
            etiket(c, "çilek say!", no=k, renk=SAYI_RENK[k - 1])
        return
    bilgi = ETIKET.get(ad, {}).get(n) or ETIKET.get(ad, {}).get("")
    if bilgi:
        etiket(c, bilgi[1], no=bilgi[0], renk=bilgi[2])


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
        _etiket(c, o)
        return
    # Q1: oyunun kendi kamera fonksiyonu dışında ek zoom/krop uygulanmaz.
    # Eski 1.05 giriş ölçeği, zaten 1.05 olan kamera ile birleşip 1.1025'e
    # çıkıyordu; artık tek ve denetlenebilir kamera dönüşümü kullanılır.
    OYUNLAR[o["ad"]][0](An(c, t, y, sure, vn, v, agiz, acik, o["bas"], o["es"], sahne_adi, o["ns"], o["tek"], o.get("renk", ""), o.get("varyant", 0)))
    if not o.get("panel"):
        _etiket(c, o)
