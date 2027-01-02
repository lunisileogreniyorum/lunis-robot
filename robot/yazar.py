"""Bölüm yazarı: verilen konuyu Gemini'nin ücretsiz katmanıyla şarkılı bölüme çevirir."""
import json
import math
import os
import re
import time

import requests

from . import oyunlar
from .canlandir import OYUNLAR
from .cizim import KAHRAMAN, KARAKTERLER, NESNELER, cizilir
from .etkilesim import ETKILESIM_SURE, INTERACTIVE_PAUSE, formatli_mi, normalize_bolum, tur as _etkilesim_tur
from .ortam import KOK, yaz
from .sahneler import SAHNELER
from .sozler import (SURE_TAVANI, VARSAYILAN_SURE, denetle, giris_veda_ekle, kelime_nesnesi, kelimeler, kucuk,
                     oku, sorucevap_sadelestir, sure_hedefi, yalin)

API = "https://generativelanguage.googleapis.com/v1beta"
KISILIK = {"lunis": "Luniş, tavşan, meraklı ve neşeli", "boncuk": "Boncuk, kedi, titiz", "tonton": "Tonton, ayı, yumuşak kalpli",
           "vakvak": "Vakvak, ördek, şakacı", "karamel": "Karamel, köpek, sadık ve hareketli", "bulut": "Bulut, koyun, uykucu",
           "minnos": "Minnoş, inek, cömert", "zipzip": "Zıpzıp, kurbağa, zıpır", "sincap": "Sincap, sincap, çevik ve meraklı"}


class AnahtarHatasi(RuntimeError):
    """Anahtar ya da kota sorunu; konunun kendisiyle ilgisi yok."""


def _modeller(anahtar):
    r = requests.get(f"{API}/models", params={"pageSize": 200}, headers={"x-goog-api-key": anahtar}, timeout=30)
    if not r.ok:
        raise AnahtarHatasi(f"Gemini anahtarı çalışmadı (HTTP {r.status_code})")
    ad = [m["name"].split("/")[-1] for m in r.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
    uy = [a for a in ad if re.fullmatch(r"gemini-\d+(\.\d+)?-(flash|hydrogen)(-lite)?(-latest)?", a)]
    uy.sort(key=lambda a: (float(re.search(r"\d+(\.\d+)?", a)[0]), "lite" not in a), reverse=True)
    return uy or [a for a in ad if "flash" in a][:4]


def _hata_metni(r):
    try:
        return f"HTTP {r.status_code}, {r.json()['error']['message'][:300]}"
    except (ValueError, KeyError, TypeError):
        return f"HTTP {r.status_code}"


def _sor(anahtar, metin, tur=4):
    """Cevabı JSON olarak döner. Ücretsiz katmanda sunucular sık sık dolu: sıradaki modele geçer, hepsi doluysa bekleyip baştan dener."""
    modeller, son, gun, bas = _modeller(anahtar)[:6], "", set(), time.time()
    for n in range(tur):
        if n:
            yaz(f"  Gemini yoğun ({son[:120]}), {30 * 2 ** n} sn sonra yeniden denenecek")
            time.sleep(30 * 2 ** n)
        for m in [m for m in modeller if m not in gun]:
            try:
                r = requests.post(f"{API}/models/{m}:generateContent", headers={"x-goog-api-key": anahtar}, timeout=(20, 300), json={
                    "contents": [{"parts": [{"text": metin}]}], "generationConfig": {"responseMimeType": "application/json"}})
                if r.ok:
                    parca = r.json()["candidates"][0]["content"]["parts"]
                    ham = "".join(p.get("text", "") for p in parca if not p.get("thought"))
                    return json.loads(re.sub(r"^\s*```(?:json)?|```\s*$", "", ham))
                son = f"{m}: {_hata_metni(r)}"
                if r.status_code not in (408, 429, 500, 502, 503, 504) or "PerDay" in r.text:
                    gun.add(m)                  # günlük hakkı bitmiş ya da bu anahtara kapalı model yeniden denenmez
            except requests.RequestException as e:
                son = f"{m}: bağlantı sorunu ({type(e).__name__})"
            except (KeyError, IndexError, TypeError, ValueError):
                son = f"{m}: cevap okunamadı"
        if len(gun) == len(modeller) or time.time() - bas > 1500:
            break
    raise AnahtarHatasi(f"Gemini cevap vermedi ({son or 'uygun model yok'}).")


class KonuUygunDegil(RuntimeError):
    """Konu 3-6 yaş çocuk videosuna çevrilemiyor."""


KONU = """KONU (kanal sahibinin isteği): {konu}
{not_}Bölümün tamamı bu konuyu anlatır. Konu genişse küçük çocuğa en uygun {bilgi} somut bilgiyi seç; bunları şarkılara paylaştır.
Konu yalnızca süs olmasın: her şarkının her kıtasında konuya ait en az bir somut bilgi, adım ya da iş geçsin; konuyla ilgisiz satır (yalnızca "zıpla, dön, el çırp" diyen) nakarat başına en fazla 1.
Konu sayı, renk, şekil, harf, gün gibi bir diziyse dizinin tamamı şarkıların en az {cogu} tanesinde tek tek, sırayla söylensin. Sayı konusunda bu şarkıların hepsinde "say" alanı bulunsun ve her sayının ardından sayılan nesne gelsin ("Bir elma, iki elma").
Öğretilen her bilgi doğru olsun, emin olmadığını yazma. Başlıkta konunun adı geçsin.
Konu marka, gerçek kişi ya da tanınmış çizgi film karakteriyse onun adını kullanma, genel karşılığını anlat (ör. "süper kahraman").
Konu yetişkinlere özgü, şiddet içeren ya da küçük çocuğa hiç uygun değilse yalnızca {{"red": "kısa Türkçe neden"}} döndür.

"""


def _plan(hedef, etkilesim=False):
    """Şarkı sayısı, süre ve hikâye düzeni. Yeni yazdir akışında etkileşimli plan kullanılır."""
    hedef = hedef or (list(ETKILESIM_SURE) if etkilesim else list(VARSAYILAN_SURE))
    n, sure, blok, son = 4, "335-370", 4, ""
    if hedef:
        orta = sum(hedef) / 2
        n = min(6, max(1, round(orta / 90)))
        blok = 3 if orta / n < 70 else 4 if orta / n < 105 else 6
        gerek = n * (12 + blok * 4 * 8 * 60 / 125)          # 125 bpm'de sözlerin sığdığı süre
        az = max(orta - 10, min(gerek, hedef[1] - 8))
        cok = min(hedef[1] - 3, max(orta + 10, az + 12))
        sure = f"{az:.0f}-{cok:.0f}"
        son = (f" Bölümde tam {n} şarkı olsun, örnekteki sayıya uyma. Sözler süreye sığsın diye her şarkının \"bpm\" değeri "
               f"en az {min(135, 5 * math.ceil(blok * 4 * 8 * 60 / (cok / n - 12) / 5))} olsun.")
    if n == 1:
        merak = 'ilk kıta "kanca"daki soruyu ortaya atar, cevap son kıtada bulunur.'
    elif n == 2:
        merak = 'ilk şarkının ilk kıtası "kanca"daki soruyu ortaya atar ve son kıtası ikinci şarkıya küçük bir merak bırakır, cevap ikinci şarkıda bulunur.'
    else:
        merak = (f'ilk şarkının ilk kıtası "kanca"daki soruyu ortaya atar, cevap {n - 1}. ya da {n}. şarkıda bulunur; '
                 "sonuncu dışındaki şarkıların son kıtası bir sonraki sahneye küçük bir merak bırakır.")
    if etkilesim:
        # Yeni yazdir: yaklaşık 3 dk, üç şarkı ve üç açık görev. İlk iki içerik
        # bölümü kanca + nakarat olarak sıralanır; robot giriş kartını ayrıca ekler.
        # Her şarkıda iki içerik bölümü × dört satır; giriş/veda payıyla
        # birlikte 150–168 sn bütçesine sığar. Her şarkıda altı içerik
        # bölümü kullanmak 3 dakikalık bütçeyi aşardı.
        n, blok = 3, 2
        az = max(60, int(round(hedef[0])))
        cok = min(168, int(round(hedef[1])))
        if cok < az + 10:
            cok = min(168, az + 10)
        sure = f"{az}-{cok}"
        merak = ("İlk 20 saniyede hızlı kanca + nakarat; ardından tam 3 etkileşimli görev: "
                 "her görevde soru → 3 saniyelik düşünme → doğru cevap ve tekrar/sayma. "
                 "Görevler arasında kısa hareket molası, kapanışta tekrar izleme çağrısı.")
        son = (f" Bölümde tam 3 şarkı olsun; ilk 20 saniye hızlı kanca + nakarat içersin. "
               f"Tam 3 görev yaz ve her birini \"etkilesim\" dizisiyle işaretle: soru → {INTERACTIVE_PAUSE:.0f} sn bekleme → cevap. "
               "Görevler arasında bir \"hareket\" satırı; robot kapanışta tekrar izleme çağrısı ekler.")
    return dict(n=n, sure=sure, duzen=", ".join((["kita", "nakarat"] * 3)[:blok]), merak=merak, ad="şarkının" if n == 1 else "en az 2 şarkının", bilgi="3-5" if n > 2 else "2-4",
                sahne="Tek şarkı bu hikâyenin tamamını anlatır" if n == 1 else f"{n} şarkı bu hikâyenin sırayla sahneleridir", son=son)


def _ornek_bolum():
    """Prompt'ta örnek gösterilen bölüm: "nesneler" alanı olan ilk hazır bölüm (yoksa listedeki ilk)."""
    hazir = [b for b in map(oku, sorted((KOK / "bolumler").glob("*.json"))) if not b.get("konu")]
    return next((b for b in hazir if b.get("nesneler")), hazir[0]) if hazir else None


KONU_ADIM = {"dis": "fircala/macunsik/aynabak", "el": "el_yikama", "yatak": "yatakyap", "banyo": "banyoyap",
             "tuvalet": "tuvaletyap", "kemer": "kemertak", "renk": "renkkaristir", "sakin": "sakinles",
             "golge": "golge", "balon": "balonkoruma", "giyin": "giyin", "tabak": "renklitabak",
             "trafikisik": "trafikisik", "yaya": "yayagecidi", "duygu": "duygular", "sekil": "sekiller",
             "oyuncak": "oyuncaktopla", "tohum": "tohum", "mevsim": "mevsimler", "suic": "suici",
             "sihirli": "sihirlikelime", "evguven": "evguvenligi", "kule": "kuleyik", "hapsirma": "hapsir",
             "sira": "sirabekle", "polis": "polisbul", "geridonusum": "geridonusumyap", "empati": "empati",
             "zit": "zitlar", "aksam": "aksamrutini", "doktoroyun": "doktoroyna", "sayi": "sayilar"}   # konu_tipi -> adım oyunu ailesi


def istem(eskiler, konu=None, not_="", hedef=None):
    p = _plan(hedef, etkilesim=True)
    ornek = json.dumps(_ornek_bolum(), ensure_ascii=False)     # bütün alanları gösteren bölüm
    kisi = "\n".join(f"- {k}: {KISILIK.get(k, '')}" for k in KARAKTERLER)
    istek = KONU.format(konu=konu, bilgi=p["bilgi"], cogu=max(1, p["n"] - 1), not_=f"Sahibinin notu: {not_}\nNotta istenen başlık, karakter ya da ayrıntıya uy.\n" if not_ else "") if konu else ""
    oyun_listesi = "\n".join(f"  {ad}: {o[1]}" for ad, o in OYUNLAR.items()) + "\n  dans: karakterler sahnede hep birlikte dans eder, sözdeki hareketi (zıpla, el çırp, dön, sallan) yapar"
    tip = oyunlar.konu_tipi(f"{konu or ''} {not_ or ''}")
    suzgec = [f"- Süre kesindir: şarkıların \"sure\" toplamı {p['sure']} saniye olacak şekilde {p['n']} şarkı yaz, toplam süreyi aşma (varsayılan video yaklaşık 2-3 dakikadır).",
              "- Robot konuyu ve her satırı üretimden önce süzer: konu dışı sahne/nesne/hareket (ör. boya konusunda diş fırçası) taslağı geri çevirir. Sözü de oyunu da konunun işine bağla."]
    if tip == "dis":
        suzgec.append("- Bu konu diş fırçalama: \"fırça\" diş fırçasıdır (disfircasi, renkliyse disfircasi_<renk>). boya_fircasi kullanma. El-yıkama yakın planlarını (avuc/parmak/elustu/tirnak/sabunla/islat) yalnızca satırda el/sabun geçerse kullan.")
    elif tip == "el":
        suzgec.append("- Bu konu el yıkama: fırça, macun ve diş sahneleri yasaktır; sözlere \"fırça/macun/diş\" koyma (el köpüğü diş macunu değildir).")
    elif tip == "renk" or any(w in kucuk(f"{konu or ''} {not_ or ''}") for w in ("boya", "resim", "çiz")):
        suzgec.append("- Bu konu boya/resim: \"fırça\" boya fırçasıdır (boya_fircasi). disfircasi ve diş sahneleri (fircala/macunsik/aynabak) yasaktır; macun/diş sözü koyma.")
    else:
        suzgec.append("- Diş konusu değilse diş fırçası/macun sahnesi yazma. Boya/resim işi yoksa \"fırça\" kelimesini sözlere koyma; boya işi varsa fırçayı boya fırçası (boya_fircasi) olarak yaz.")
    if tip in KONU_ADIM:
        suzgec.append(f"- Konu tipi \"{tip}\": adım sahneleri için {KONU_ADIM[tip]} kullan; başka becerinin adım oyununu yazma.")
    suzgec_metin = "\n".join(suzgec) + "\n"
    return f"""3-6 yaş çocuklar için Türkçe animasyonlu şarkı videosu bölümü yaz. Çıktı yalnızca JSON olacak, örnekle aynı alanlarda.

{istek}Bölüm tek bir küçük hikâye anlatır: başlangıç, ortadaki küçük sorun, çözüm. {p["sahne"]}; "sure" değerlerinin toplamı {p["sure"]} saniye.{p["son"]}
Kahraman Luniş'tir: hikâye onun başından geçer, konuyu o merak eder ve öğrenir. İlk ve son şarkının "bas" karakteri lunis olur, aradaki şarkılarda ya "bas" ya "ekip" içindedir. "Luniş" adı sözlerinizde ara ara geçsin; satırın sonuna yalnızca Luniş gerçekten özne ise doğal gelsin ("Gözünü açtı Luniş"). Cümleyi bozacak zorlama yapmayın: her satırı "Luniş" ile bitirmeyin, bir şarkıda en fazla 2 satır onun adıyla bitsin. Adı satırın başına ya da ortasına koymayın, ek aldırarak söyletmeyin; ses motoru o zaman adı yutuyor.
Merak sonuna kadar sürsün: {p["merak"]}
{suzgec_metin}Her bölüm çocuğa tek bir somut şey öğretir (sayı, renk, hayvan, alışkanlık, duygu, paylaşma, trafik, mevsim...).
Videonun sesli giriş ve veda anonsunu robot ekler: ilk şarkının başına kanal adı ile konuyu söyleyen bir "giris" bölümü, son şarkının sonuna veda sözleri içeren bir "veda" bölümü girer. Bu bölümleri SEN YAZMA (örnekte varsa da koyma); ilk kıtan giriş anonsundan hemen sonra kancayı anlatsın.

Karakterler (yalnızca bunlar; "bas" ve "ekip" alanlarına soldaki kodu, sözlere ve metinlere sağdaki adı yaz):
{kisi}
Sahneler (yalnızca bunlar): {', '.join(SAHNELER)}

Görüntü:
- Sözde adı geçen nesne o anda ekranda belirir. Robotun kendi çizdiği nesneler: {', '.join(n for n in NESNELER if not re.search(r"_[0-9]|sonuk", n))}
- Karakterin türü sözdeki hayvanla aynı olmalı: kedi=Boncuk, köpek=Karamel, koyun=Bulut, inek=Minnoş, ayı=Tonton, ördek=Vakvak, kurbağa=Zıpzıp, tavşan=Luniş. "ekip"/"bas" alanına yalnızca sözlerde adı ya da türü geçen karakteri yaz. Eşek, tavuk, at, keçi gibi çizgi karakteri olmayan hayvanları ekip/bas yapma; onları sözde tür adıyla an, oyunda nesne olarak göster ("gor:esek", "besle:tavuk+bugday"). Başka hayvan karakterini başka hayvanmış gibi gösterme: Bulut koyundur, eşek değildir; Minnoş inektir, tavuk değildir.
- Bu listede olmayan ama sözlerde geçen her somut şey için "nesneler" alanını doldur: kelimenin ek alınca değişmeyen kökü -> tek emoji. Örnek: "nesneler": {{"dinozor": "🦕", "yumurta": "🥚", "yapra": "🌿"}}. Kök sözlerde geçtiği gibi olsun; bayrak, aile ve ten rengi emojileri kullanma. Emojisi olmayan şeyi sözlere koyma.
- Yukarıdaki listede olan nesnelere (yatak, yorgan, çarşaf, yastık, kitap, pasta, elma...) "nesneler" alanında emoji yazma; robot onları zaten çizer. Emoji yalnızca listede olmayan şeyler içindir.
- Her şarkının sözlerinde en az 3 farklı çizilebilir nesne geçsin.
- "say" ve "kapak_nesneler" listedeki adlardan ya da "nesneler" köklerinden seçilir. kapak_nesneler konuyu gösteren 2 nesnedir.
- Her satır gözle görülen bir iş ya da olay anlatsın: karakter bir şey yapar, bulur, yer, taşır, onarır, denemeye girişir. Duygu ve öğüt satırı şarkı başına en fazla 2.
- "oyunlar" alanı: her "bolumler" öğesinde, "satirlar" ile aynı sayıda. Satır söylenirken ekranda canlandırılacak küçük sahnedir: "oyun" ya da "oyun:nesne" ya da "oyun:nesne+nesne" (ör. "ye:elma", "dusun:yildiz+ay"). Nesne listedeki adlardan ya da "nesneler" köklerindendir.
- "sahne" alanı: her kıtanın arka planı; şunlardan biri: cayir (çayır), oda (çocuk odası), oyuncak (oyuncak odası), mutfak, sinif (sınıf tahtası), banyo, bahce (çiçekli bahçe), ciftlik, orman, deniz, sehir (cadde ve trafik ışığı), kavsak (kavşak, büyük trafik ışığı, arabalar), yaya (yaya geçidi ve kaldırım), trafik (büyük trafik ışığı yakın planı), park (oyun parkı: salıncak, kaydırak), araba (araba içi, emniyet kemeri), klinik (doktor odası), kutuphane (kütüphane), piknik, sonbahar, sera (bitki serası), lamba (loş oda, gölge oyunları), mikrop (mikrop dünyası), geri (geri dönüşüm kutuları), polis (polis merkezi ve arabası), kamp (kamp ateşi), pazar (pazar tezgâhı), kis, gece, disko (yalnız nakarat/dans kıtalarında), uzay. Sahneyi konunun geçtiği yere göre seç: oyuncak toplama→oyuncak; yemek ve mutfak işleri→mutfak; sayılar, renkler, şekiller ve duygular→sinif; trafik ışıkları→kavsak ya da trafik; yaya geçidi→yaya; sıra bekleme ve oyun parkı işleri→park; emniyet kemeri→araba; doktor→klinik; sakinleşme ve kitap→kutuphane ya da kamp; paylaşma ve empati→park ya da kamp; diş ve banyo işleri→banyo; uyku ve akşam rutini→lamba, oda ya da gece; hayvanlar→ciftlik, bahce ya da orman; karanlık korkusu ve gölge oyunları→lamba; hapşırma ve mikroplar→mikrop; tohum ve bitki→sera; geri dönüşüm→geri; kaybolma ve polis→polis; mevsimler→bahce, sonbahar ya da kis; tabak ve sayılar için pazar tezgâhı da olur; kış→kis; uzay→uzay. Bitişik kıtalarda sahneyi değiştir; bölümde en az 6 farklı sahne kullan, her şarkıda mümkünse en az 4 farklı arka plan ve beat düzeyinde en az 8 farklı arka plan hedefle. Sahne sözdeki mevsim, nesne ve eylemle uyumlu olsun; genel satırlarda konu havuzundan seç, aynı arka planı üst üste tekrarlama. Trafik konusunda karıştırma: trafik ışığı dikey kutuda üstte kırmızı, ortada sarı, altta yeşil olur; dur satırında kırmızı, bekle satırında sarı, geç satırında yeşil yansın; karakterler kırmızıdayken kaldırımda beklesin, yola adım atmasın, yeşilde yaya geçidinden geçsin; aynı sahneyi art arda iki kıta kullanma, kavşak/yaya/trafik/şehir/polis arasında döndür.
- Beat storyboard (robot satırları tek tek böler ve her birini 3-5 saniyelik kendi sahnesi yapar; her beat kendi arka planını sözdeki anahtar kelimeye göre, kendi kamerasını alır): İsteğe bağlı olarak her bölümde "gorseller" alanı yazabilirsin; "satirlar" ile aynı sayıda, her satırda ekranda tam olarak ne görünmesi gerektiğini anlatan kısa İngilizce bir görsel tanım (ör. "close-up of a shiny red bottle dropping into the blue recycling bin"). Görsel tanım genel konuyu değil, o satırın sözünü aynen görselleştirsin.
- "sesler" alanı (isteğe bağlı, "satirlar" ile aynı sayıda): her satırda çalacak ses efekti anahtarı: pop (nesne belirme/sayı), boing (zıplama/dans), sparkle (parlama/renk gösterimi), applause (övgü/alkış), giggle (komik an), animal_sound (hayvan satırı), whoosh (yeni konuya/bölüme geçiş), chime (soru sorulurken), tik_tak (3 sn düşünme beklemesi), ding (doğru cevap). Soru satırına chime, cevap satırına ding, hayvan sözünde animal_sound yaz. Yazmazsan robot satırın olayına göre otomatik seçer.
- "duygular" alanı (isteğe bağlı, "satirlar" ile aynı sayıda): her beat'in duygusu: neşeli, mutlu, meraklı, heyecanlı, sakin, şaşkın. Soru satırına meraklı, övgü satırına mutlu yaz. Yazmazsan robot otomatik seçer.
- Etkileşimli 3 dk formatı ZORUNLU: Üst seviyeye `"etkilesim_formati": true` yaz. Her şarkıda yalnız iki bölüm yaz: önce `kita`, hemen ardından `nakarat`; her bölüm 4 satır olsun. İlk şarkının hızlı kancası ve nakaratı ilk 20 saniyede tamamlanmalı. Sonra tam 3 etkileşimli görev yaz: her görevde önce soru (`?`), sonra 3 saniyelik düşünme beklemesi, hemen ardından doğru cevap ve tekrar/sayma satırı. Görevler arasında kısa bir hareket molası olsun; robot kapanışta tekrar izleme çağrısı ekler.
- Her `bolumler` öğesinde `satirlar` ile aynı uzunlukta `"etkilesim"` dizisi yaz: `"soru"`, `"cevap"`, `"tekrar"`, `"hareket"` veya boş string. Soru satırından hemen sonraki satır `"cevap"` olsun; cevap doğru ve net olsun, gerekirse aynı satırda tekrar/sayma yap. Tam 3 `"soru"` ve tam 3 `"cevap"` olmalı; başka soru işareti kullanma. `"hareket"` en az bir görevler arası kısa molada kullanılsın.
- Telaffuz: Ritmik kelimelerin virgül ve duraksamalarını koru (`Kır-mı-zı`, `Bir... İki... Üç`); kelime yutulmasın diye satırları doğal nefeslerle yaz. Soru satırının `?` işaretini ve cevap satırının metnini silme.
- Ana kavram tekrarı: Konunun ana kavramı (renk, sayı, hayvan, nesne ya da beceri adı) video boyunca en az 3 farklı satırda ve farklı örneklerle geçsin (ör. kırmızı elma, kırmızı araba, kırmızı çanta). Kavramı bir kez söyleyip geçme.
- Yaş filtresi (2-6 yaş): Her satır en fazla 7 kelime olsun; kısa, basit cümleler, gündelik kelimeler, bol tekrar, neşeli ve pozitif dil. Korkutucu, cezalandırıcı ya da olumsuz ifade yok; yasaklamak yerine doğrusunu söyle ("sakın koşma" yerine "yavaş yavaş yürü"). Soyut kavram ve uzun açıklamalı satır yazma.
- Oyun, satırda söylenen işin aynısını göstersin. Konunun asıl işi (ör. diş fırçalama, araca binme, hayvan besleme) adım adım ve en az 3 satırda canlandırılsın.
- Konu adım adım bir beceriyse (yatak toplama, diş fırçalama, el yıkama, oyuncak toplama gibi) her adımın sözünü o işi gerçekten gösteren oyuna bağla. Yatakta: "çarşafı düzelt" -> yatakyap:carsaf, "yorganı ört/çek" -> yatakyap:yorgan, "yastığı koy" -> yatakyap:yastik, son düzen -> yatakyap:yatak. Adım sözüne alakasız oyun yazma: çarşaflı satırda blok kulesi (yap), yastıklı satırda sepete toplama (topla) olmaz; çocuk adımı ekranda görerek öğrenir.
- Konu şu becerilerden biriyse adım sahneleri zorunludur, adım sözüne genel oyun (blok/sepet/dans) yazma: banyo -> banyoyap (su/kopuk/goz/durula/kurula), tuvalet -> tuvaletyap (sinyal/otur/sifon/yika), emniyet kemeri -> kemertak (otur/tak/klik), renk karıştırma -> renkkaristir (yesil=sarı+mavi, turuncu=kırmızı+sarı, mor=kırmızı+mavi), sakinleşme -> sakinles (cicek=çiçeği kokla, nefes=derin nefes al 1-2-3 say, mum=mumu üfle), karanlık korkusu -> golge (golge/nasil/isik), bedenim/balon -> balonkoruma (balon/dur/kalp), giyinme -> giyin (corap/ayakkabi/fermuar/dugme). Yeni konular: duygu -> duygular (mutlu/uzgun/kizgin/saskin/korkmus), şekil -> sekiller (daire/kare/ucgen/dikdortgen), yaya geçidi -> yayagecidi (bak/tut/gec), trafik ışıkları -> trafikisik (kirmizi/sari/yesil), oyuncak toplama -> oyuncaktopla (bul/koy/diz), tohum/bitki -> tohum (tohum/filiz/cicek), mevsimler -> mevsimler (ilkbahar/yaz/sonbahar/kis), su içme -> suici (solgun/ic/cicek), sihirli kelimeler -> sihirlikelime (lutfen/tesekkur/ozur/gunaydin), evde güvenlik -> evguvenligi (priz/tencere/ilac/kaygan), kule yıkılması/hata -> kuleyik (kur/yikil/tekrar), hapşırma -> hapsir (hapsu/dirsek/mendil/yika), sıra bekleme -> sirabekle (bekle/kay/on), kaybolma/polis -> polisbul (dur/polis/sor), geri dönüşüm -> geridonusumyap (plastik_sise=sarı/mavi kapaklı plastik şişe sarı kutuya, kagit=beyaz kâğıt mavi kutuya, cam_sise=yeşil cam şişe yeşil kutuya; atık-kutu eşleşmesi RECYCLING_MAP'ten, satırda atık ve kutu rengi birebir aynı olsun), empati -> empati (uzgun/yaninda/paylas), zıt kavramlar -> zitlar (buyuk/kucuk/hizli/yavas/sicak/soguk/agir/hafif), tabaktaki gökkuşağı/yemek -> renklitabak (ekle/ye/guc), uyku akşam rutini -> aksamrutini (pijama/isik/yat), el yıkama -> el_yikama (kirli/islat/sabun/kopurt/durula/kurula), sayılar -> sayilar (nesne adım yerine 1..10 çilek sayısı ya da eksik/fazla), doktor/stetoskop -> doktoroyna (dinle/bant/iyilesti).
- Adım sahnelerinde ekranın üstünde adım etiketi çıkar (ör. "1 · Ellerini ıslat", "Kırmızı yandı: DUR!", "Sarı + Mavi = Yeşil!"); söz de aynı adımı aynen söylesin ki çocuk sesi kapatıp izlese bile sırayı ve sonucu görsün. Adımı söylemeyen genel satıra adım sahnesi bağlama.
- Animasyon kendini tekrar etmesin: satır sayısı izin veriyorsa bir şarkıda en az 6 farklı oyun kullan, aynı oyun arka arkaya gelmesin, "dans" şarkı başına en fazla 2 satır. Mevsim/yağmur/güneş/kış veya nesne sözü varsa o eylemi gösteren oyun ve nesne seç; genel satırda alakasız oyun yazma. Sözleri aynı olan nakaratın oyunları ikincide farklı olsun ya da başka nesneyle oynansın.
- Her video görsel olarak öncekinden ayrı olsun: başka bölümün oyun dizisini aynen taşıma; aşağıdaki örnek bölümün oyun sırasını da aynen kopyalama, oyunları konunun adımlarına ve sözlerin işine göre kendin seç. Konunun asıl işine özel oyunları kullan; diş konusunda el-yıkama yakın planlarını (avuc, parmak, elustu, tirnak, sabunla), el yıkamada fırça/macun sahnelerini kullanma. Dişe özel: macunsik, aynabak, fircala, yuzsil.
- Sözdeki renk ve eylem çizimde aynen görünür: "pembe fırça" yazarsan fırça pembe çizilir ("gor:disfircasi_pembe", "fircala:disfircasi_pembe" yaz); boyama/resim konusunda "fırça" boya fırçasıdır: "boya:boya_fircasi" gibi yaz, disfircasi kullanma; diş sahneleri (macunsik, fircala, aynabak) yalnızca diş konusunda olur; "havluyla sil / yüzünü sil" yazarsan havlu yüzde gezsin ("yuzsil"); "macunu sık / üstüne macun koy" yazarsan tüp fırçaya macun sıksın ("macunsik"). Söylediğin işi ekranda oynatmayan oyun seçme.
- "ara" alanı: her şarkıda 3 oyun; sözsüz yerlerde oynanır, konuyla ilgili olsun.
- Sözlerde sayı sayılan satırda ekranda büyük rakam çıkar, o satırın oyununu "dans" yaz.
Oyunlar (yalnızca bunlar):
{oyun_listesi}

Söz kuralları:
- Her satır 5-10 hece. Aynı kıtadaki satırların hece sayısı birbirine yakın, satır sonları kafiyeli.
- Günlük, doğru Türkçe; küçük çocuğun bildiği kelimeler. Her satır tam cümle olsun; devrik diziliş serbest ama özne-yüklem anlaşılır kalsın, uydurma fiil kullanma ("kabını sereyim" olmaz, "kabına mama koyayım" olur). Hayvan şarkısında her hayvanın kendi sesi sözde geçsin: köpek "hav hav", kedi "miyav", tavuk "gıdak", eşek "iha iha", inek "möö", koyun "mee", ördek "vak vak", kurbağa "vırak", sincap "cır cır"; sesi geçmeyen hayvanı şarkıya koyma.
- Şarkı düzeni: {p["duzen"]}; her biri 4 satır. Bir şarkının nakaratları aynı.
- Tempo ve tarz şarkıdan şarkıya değişsin; "tarz" İngilizce müzik tarifi olsun, "Turkish children's song" içersin ve sesi mutlaka "sweet gentle young female singing voice, soft innocent tone" diye tarif etsin (tatlı, naif bir kadın sesi).
- "sure" en az 12 + satır sayısı x 8 x 60 / bpm saniye olsun, en fazla 150.
- "say" alanı yalnızca sayı sayılan şarkıda bulunur; o şarkıda "bir" sözcüğü yalnızca sayı olarak geçer.
- Korku, tehlikeli davranış, marka, ünlü çizgi film karakteri, bilinen şarkılardan alıntı, "abone ol" çağrısı yok.
- kimlik küçük harf, rakam ve tire.

YouTube metinleri (anne babalar arar ve tıklar, çocuk izler):
- baslik: en fazla 45 karakter. Ailelerin arayacağı kelimeyle başlar, merak uyandıran kısa bir soru ya da vaatle biter. Örnek: "Dinozor Şarkısı: Yumurtadan Kim Çıktı?". Kanal adını ve kategori adını yazma; robot başlığı "Konu | Kategori | Luniş İle Eğitici Çocuk Şarkıları" biçiminde kurar.
- kategori: konunun eğitici kategorisi, en fazla 35 karakter. Örn. "Renkleri Öğreniyorum", "Sayıları Öğreniyorum", "Hayvanları Tanıyorum", "Şekilleri Öğreniyorum", "Günlük Rutinler", "Geri Dönüşüm Zamanı", "Trafikte Güvenlik", "Mevsimleri Öğreniyorum".
- kazanim: tek satırlık eğitici kazanım cümlesi; çocuğun ne öğreneceği açıkça söylenir (örn. "Çocuğunuz sarı ve mavi karışınca yeşil olduğunu öğrenecek."). Bu cümle açıklamanın İLK satırında aynen geçer.
- thumbnail_prompt: İngilizce, 16:9 YouTube kapak görseli tarifi. Kural: karmaşık sahne yok; SOLDA Luniş (sevimli beyaz tavşan, şaşkın/mutlu yüz, yakın plan), SAĞDA konunun DEV tek odak objesi, arkasında sade ve parlak pastel arka plan, büyük boş yazı alanı. Örn. "16:9 YouTube thumbnail: on the left Lunis the cute white bunny close-up with a surprised happy face, on the right a giant shiny green apple, plain bright pastel background, ultra vibrant colors, clean composition, much empty space, no text".
- popup_etiketleri: her bölümde isteğe bağlı, "satirlar" ile aynı sayıda; ekranda büyük rozet belirecek kelime ya da sayı (örn. "Kırmızı", "3", "elma"). Kavram olmayan satırda boş bırak; yazmazsan robot satırdan otomatik seçer.
- kanca: videonun ilk saniyelerinde ekranda duran ve açıklamanın ilk satırı olan merak cümlesi, en fazla 45 karakter, soru ya da küçük bir meydan okuma. Cevabı bölümün içinde bulunur, başlığı tekrarlamaz. Örnek: "Tık tık! Yumurtanın içinde kim var?"
- kapak_yazi: en fazla 2 kelime, büyük harf, konunun kendisi. Başlığın aynısı olmasın.
- aciklama: 200-400 karakter. İLK SATIR eğitici kazanım olsun ("kazanim" alanındaki cümle; "öğrenecek/gelişecek/kazanacak" kelimesi ve Luniş adı geçsin). İKİNCİ SATIR: "Oynatma listesi: kategoriadın" yaz (ör. "Oynatma listesi: Renkleri Öğreniyorum"). Sonra 1-2 cümle genel açıklama. Abartı, boş övgü ve emoji yok.
- etiketler: 8-12 adet, küçük harf; ailelerin YouTube'da yazacağı aramalar (konu + "şarkısı", konu + "çizgi film", "... öğreniyorum" gibi). Konuyla ilgisiz etiket ve başka kanal adı yok.
- Yanıltıcı başlık ya da videoda olmayan bir şeyin vaadi yok.

Daha önce yapılan bölümler, {'hikâye ve sözler' if konu else 'konu ve hikâye'} bunlardan açıkça farklı olsun:
{chr(10).join('- ' + e for e in eskiler[-60:]) or '- yok'}

Örnek bölüm (yapıyı al, konuyu ve sözleri alma):
{ornek}"""


def _kahraman(b):
    """Luniş'i her şarkının ekibine koyar, ilk ve son şarkıyı ona söyletir."""
    for i, q in enumerate(b["sarkilar"]):
        hepsi = [q["bas"], *q["ekip"]]
        if i in (0, len(b["sarkilar"]) - 1) and q["bas"] != KAHRAMAN:
            q["bas"], q["ekip"] = KAHRAMAN, [k for k in hepsi if k != KAHRAMAN][:4]
        elif KAHRAMAN not in hepsi:
            q["ekip"] = [KAHRAMAN, *q["ekip"]][:4]


def _oyun_temizle(o, ek, onceki=""):
    """Tanınmayan ya da arka arkaya gelen oyunu boşaltır (robot sözden bulur), çizilemeyen nesneyi atar."""
    ad, ns = oyunlar.coz(o if isinstance(o, str) else "", lambda n: n if cizilir(ek.get(n, n)) or kelime_nesnesi(n, ek) else None)
    o = "" if ad is None else ad + (":" + "+".join(ns[:4]) if ns else "")
    return "" if o == onceki else o


# Konu tipine göre sahne havuzu: ilki ipucu (sahnesiz kıta buradan alır), ardışık kıtalar aynı sahnede kalırsa sıradakine döner.
SAHNE_HAVUZ_VARSAYILAN = ["cayir", "bahce", "park", "piknik", "gokkusagi", "balon", "ciftlik", "deniz", "orman", "kamp", "tren", "pazar"]
# Her havuz 10+ sahnelik: bölümdeki her kısım farklı arka plan alır (görsel şölen), tekrar ancak havuz biterse olur.
SAHNE_HAVUZ = {"oyuncak": ["oyuncak", "oda", "sinif", "park", "bahce", "cayir", "piknik", "balon", "gokkusagi", "tren"],
               "tabak": ["mutfak", "pazar", "piknik", "bahce", "cilek", "ciftlik", "cayir", "oda", "sinif", "tren"],
               "suic": ["mutfak", "piknik", "bahce", "sera", "cayir", "ciftlik", "park", "deniz", "pazar", "oda"],
               "evguven": ["mutfak", "oda", "sinif", "banyo", "park", "bahce", "cayir", "oyuncak", "kutuphane", "lamba"],
               "sayi": ["cilek", "balon", "tren", "gokkusagi", "sinif", "pazar", "park", "bahce", "cayir", "piknik", "oyuncak", "disko"],
               "sekil": ["sinif", "oda", "oyuncak", "park", "bahce", "kutuphane", "pazar", "cayir", "balon", "tren"],
               "renk": ["sinif", "oyuncak", "bahce", "park", "pazar", "cilek", "balon", "gokkusagi", "cayir", "piknik"],
               "duygu": ["sinif", "park", "kamp", "bahce", "cayir", "oda", "piknik", "gokkusagi", "ciftlik", "orman"],
               "trafikisik": ["araba", "yol", "trafik", "kavsak", "sehir", "otopark", "yaya"],
               "yaya": ["araba", "yol", "trafik", "kavsak", "sehir", "otopark", "yaya"],
               "polis": ["polis", "kavsak", "sehir", "park", "yaya", "trafik", "araba", "cayir", "pazar", "tren"],
               "sira": ["park", "sehir", "cayir", "bahce", "piknik", "oyuncak", "sinif", "pazar", "kamp", "tren"],
               "dis": ["banyo", "oda", "mutfak", "sinif", "bahce", "park", "oyuncak", "cayir", "kutuphane", "pazar"],
               "el": ["banyo", "mutfak", "oda", "bahce", "piknik", "pazar", "cayir", "sinif", "ciftlik", "park"],
               "banyo": ["banyo", "oda", "mutfak", "deniz", "bahce", "park", "cayir", "piknik", "oyuncak", "sinif"],
               "tuvalet": ["banyo", "oda", "mutfak", "oyuncak", "kutuphane", "bahce", "park", "cayir", "sinif", "lamba"],
               "yatak": ["oda", "gece", "oyuncak", "lamba", "kutuphane", "bahce", "park", "cayir", "kamp", "sinif"],
               "aksam": ["lamba", "gece", "oda", "oyuncak", "kutuphane", "bahce", "kamp", "park", "cayir", "piknik"],
               "sakin": ["kutuphane", "kamp", "bahce", "cayir", "orman", "park", "piknik", "gokkusagi", "deniz", "sinif"],
               "golge": ["lamba", "gece", "orman", "oda", "kamp", "bahce", "park", "cayir", "kutuphane", "piknik"],
               # Araç/trafik konusu: yalnız araç içi, yol, cadde, kavşak ve otopark.
               "kemer": ["araba", "yol", "trafik", "kavsak", "sehir", "otopark", "yaya"],
               "doktoroyun": ["klinik", "oda", "sinif", "bahce", "park", "cayir", "oyuncak", "kutuphane", "pazar", "piknik"],
               "balon": ["park", "cayir", "bahce", "gokkusagi", "balon", "piknik", "pazar", "tren", "deniz", "cilek"],
               "giyin": ["oda", "oyuncak", "banyo", "sinif", "park", "bahce", "cayir", "pazar", "piknik", "kutuphane"],
               "tohum": ["sera", "bahce", "orman", "cayir", "ciftlik", "park", "piknik", "pazar", "gokkusagi", "sinif"],
               "mevsim": ["bahce", "sonbahar", "kis", "cayir", "park", "orman", "ciftlik", "piknik", "deniz", "pazar", "sera", "sehir", "gokkusagi"],
               "sihirli": ["park", "bahce", "cayir", "orman", "kamp", "piknik", "gokkusagi", "balon", "deniz", "tren"],
               "kule": ["oyuncak", "sinif", "oda", "park", "bahce", "cayir", "kutuphane", "piknik", "balon", "tren"],
               "hapsirma": ["mikrop", "sinif", "oda", "klinik", "bahce", "park", "cayir", "oyuncak", "kutuphane", "mutfak"],
               "geridonusum": ["geri", "park", "sehir", "pazar", "cayir", "bahce", "piknik", "tren", "deniz", "kamp"],
               "empati": ["park", "kamp", "bahce", "cayir", "orman", "piknik", "sinif", "ciftlik", "gokkusagi", "deniz"],
               "zit": ["pazar", "cayir", "park", "bahce", "piknik", "ciftlik", "orman", "deniz", "kamp", "tren"],
               "harf": ["sinif", "kutuphane", "oda", "oyuncak", "park", "bahce", "cayir", "pazar", "tren", "balon"],
               "hava": ["cayir", "bahce", "park", "deniz", "orman", "piknik", "gokkusagi", "kamp", "ciftlik", "sehir"],
               "uzay": ["uzay", "gece", "kamp", "tren", "gokkusagi", "cayir", "park", "orman", "bahce", "sinif"],
               "meyve": ["pazar", "bahce", "cilek", "piknik", "ciftlik", "mutfak", "cayir", "park", "sera", "orman"],
               "deniz": ["deniz", "park", "bahce", "piknik", "cayir", "kamp", "gokkusagi", "balon", "tren", "pazar"],
               "meslek": ["sehir", "polis", "klinik", "sinif", "pazar", "kavsak", "araba", "park", "cayir", "tren"],
               # Yılbaşı: özel sahneler önce, sonra kış/parti sahneleri (bölüm başına en çok 2 kez kullanılır).
               "yilbasi": ["yilbasi", "yilbasi_gokyuzu", "noel_atolyesi", "kutlama", "karli_orman"]}

def _ayarla(b, hedef):
    """Aritmetiği ve küçük kusurları modele sordurmadan düzeltir: tempo, süre, çizilemeyen nesne, bilinmeyen karakter ve sahne."""
    from .video_kurallari import gelecek_kurallari_istendi, gelecek_bayragi

    if gelecek_kurallari_istendi(b):
        gelecek_bayragi(b)
    ek = b["nesneler"] = {k: v for k, v in (b.get("nesneler") or {}).items() if len(k.strip("= ")) > 1 and isinstance(v, str) and cizilir(v)}
    b["kapak_nesneler"] = [n for n in b.get("kapak_nesneler") or [] if cizilir(ek.get(n, n))]
    from .kalite_kurallari import sahne_temaya_uygun, temaya_gore_havuz

    if b.get("kapak_sahne") not in SAHNELER or not sahne_temaya_uygun(b, b.get("kapak_sahne")):
        b.pop("kapak_sahne", None)
    tip = oyunlar.konu_tipi(b.get("konu") or "")
    havuz = temaya_gore_havuz(b, SAHNE_HAVUZ.get(tip, SAHNE_HAVUZ_VARSAYILAN))
    if not havuz:
        havuz = list(SAHNE_HAVUZ_VARSAYILAN)
    ipucu = havuz[0]
    if b.get("sarkilar"):     # sahnesiz ilk/son içerik kıta ipucunu alır; giriş/veda da onu miras alır
        def _icerik(q):
            return [x for x in q.get("bolumler") or [] if x.get("tur") not in ("giris", "veda")]
        ilk_icerik, son_icerik = _icerik(b["sarkilar"][0]), _icerik(b["sarkilar"][-1])
        if ilk_icerik and ilk_icerik[0].get("sahne") not in SAHNELER:
            ilk_icerik[0]["sahne"] = ipucu
        if son_icerik and son_icerik[-1].get("sahne") not in SAHNELER:
            son_icerik[-1]["sahne"] = ipucu
    if formatli_mi(b):
        normalize_bolum(b)
    sorucevap_sadelestir(b)   # eski işaretsiz soru blokları temizlenir; yeni görevler korunur
    giris_veda_ekle(b)     # sesli açılış ("Luniş ile Öğreniyorum" + konu) ve veda anonsu robotun işi: modelin yazdığını yeniler
    if formatli_mi(b):
        normalize_bolum(b)
    # Sahne seçimi TÜM bölümlere (giriş/veda dahil) uygulanır: ardışık aynı sahne yok, son iki sahne
    # hemen tekrar etmez, konu havuzundaki sahne bölüm başına en çok azami kez kullanılır (havuz dışı havuza döner).
    havuzlu = tip in SAHNE_HAVUZ and bool(havuz)
    toplam_bolum = sum(len(q.get("bolumler") or []) for q in b["sarkilar"])
    azami = max(1, -(-toplam_bolum // len(havuz)))   # havuz bölümden büyükse her bölüm farklı sahne alır
    sahne_sayac = {}
    oyun_sayac = {}

    def _oyun_kap(o, onceki=""):
        """Aynı oyun bölüm boyunca tekrar tekrar oynatılmaz: sınır dolunca DEGIS alternatifi, yoksa boş (robot sözden bulur)."""
        temiz = _oyun_temizle(o, ek, onceki)
        if not temiz:
            return temiz
        ad = temiz.split(":")[0]
        sinir = 3 if ad in ("sayilar", "geridonusumyap") else 2
        if ad != "selam" and oyun_sayac.get(ad, 0) >= sinir:
            ekli = temiz[len(ad):]
            aday = ""
            for ad2 in oyunlar.DEGIS.get(ad, ()):
                if ad2 == ad or oyun_sayac.get(ad2, 0) >= (3 if ad2 in ("sayilar", "geridonusumyap") else 2):
                    continue
                aday = _oyun_temizle(ad2 + ekli, ek, onceki)
                if aday:
                    break
            temiz = aday
        if temiz:
            oyun_sayac[temiz.split(":")[0]] = oyun_sayac.get(temiz.split(":")[0], 0) + 1
        return temiz

    onceki = None
    son_sahneler = []
    for q in b["sarkilar"]:
        q["ekip"] = [k for k in dict.fromkeys(q.get("ekip") or []) if k in KARAKTERLER and k != q["bas"]][:4]
        if q.get("say") and not cizilir(ek.get(q["say"], q["say"])):
            q.pop("say")
        for x in q["bolumler"]:
            secilen = x.get("sahne") if x.get("sahne") in SAHNELER else None
            if secilen is not None and not sahne_temaya_uygun(b, secilen):
                secilen = None      # Q5: gündüz temasında yasak sahne havuza geri döner
            if havuzlu and secilen is not None and secilen not in havuz:
                secilen = None      # havuz dışı sahne havuza döner (yeni sahneler gerçekten kullanılır)
            if secilen is not None and (secilen == onceki or secilen in son_sahneler[-2:]
                                        or sahne_sayac.get(secilen, 0) >= azami):
                secilen = None      # üst üste tekrar: başka sahne seçilir
            if secilen is None:
                # Q5: tema filtresi her yol için zorunlu; ham varsayılan havuza dönmeyin.
                kaynak = havuz
                adaylar = sorted(kaynak, key=lambda s: (sahne_sayac.get(s, 0), kaynak.index(s)))
                for kosul in (lambda s: s != onceki and s not in son_sahneler[-2:] and sahne_sayac.get(s, 0) < azami,
                              lambda s: s != onceki and s not in son_sahneler[-2:],
                              lambda s: s != onceki,
                              lambda s: True):
                    secilen = next((s for s in adaylar if kosul(s)), None)
                    if secilen:
                        break
                secilen = secilen or ipucu
            x["sahne"] = secilen
            onceki = secilen
            son_sahneler.append(secilen)
            sahne_sayac[secilen] = sahne_sayac.get(secilen, 0) + 1
            oy, x["oyunlar"] = x.get("oyunlar") if isinstance(x.get("oyunlar"), list) else [], []
            for o in (oy + [""] * len(x["satirlar"]))[:len(x["satirlar"])]:
                x["oyunlar"].append(_oyun_kap(o, x["oyunlar"][-1] if x["oyunlar"] else ""))
        q["ara"] = [o for o in (_oyun_kap(o) for o in (q.get("ara") if isinstance(q.get("ara"), list) else [])) if o][:4]
        q["bpm"] = min(132, max(72, round(float(q["bpm"]))))
    az, cok = hedef or VARSAYILAN_SURE
    # Video üst kapısı: şarkı süreleri toplamı açılış/kapanış/kart payıyla birlikte
    # denetle_video.SURE_MAX'ı aşamaz. Hedef daha geniş yazılsa da tavan uygulanır.
    cok = min(cok, SURE_TAVANI)
    az = max(60, min(az, cok - 10))
    if b.get("konu"):
        b["hedef"] = [az, cok]
    # Sözler istenen süreye sığmıyorsa önce en yavaş şarkı hızlanır.
    def _sure_butcesi(q):
        # Gerçek WAV'a eklenecek etkileşimli beklemeleri de bütçeye dahil et.
        görev_sayısı = sum(1 for x in q.get("bolumler") or []
                           for li in range(len(x.get("satirlar") or []))
                           if _etkilesim_tur(x, li) == "soru")
        return math.ceil(12 + sum(len(x["satirlar"]) for x in q["bolumler"]) * 480 / q["bpm"]
                         + görev_sayısı * INTERACTIVE_PAUSE)

    sure = _sure_butcesi
    while sum(map(sure, b["sarkilar"])) > cok and any(q["bpm"] < 132 for q in b["sarkilar"]):
        min(b["sarkilar"], key=lambda q: q["bpm"])["bpm"] += 1
    gerek = [sure(q) for q in b["sarkilar"]]
    # Üst sınır genişletilmez: sözler süreye sığmıyorsa tempo artırıldı; hâlâ sığmıyorsa denetle taslağı geri çevirir (video ~2-3 dk dışına taşmaz).
    fark = max(0, min(cok, az + (cok - az) // 2 if hedef else az) - sum(gerek))
    for i, (q, g) in enumerate(zip(b["sarkilar"], gerek)):
        q["sure"] = min(150, max(50, g + min(fark // len(gerek) + (i < fark % len(gerek)), round(g * 0.25))))
    # Beat-by-beat storyboard: her satır kendi sahnesi (background + kamera + aksiyon + visual_prompt).
    from .storyboard import storyboard_uret

    storyboard_uret(b, havuz)


RENK_KELIMELERI = ("kırmızı", "mavi", "sarı", "yeşil", "turuncu", "mor", "pembe", "beyaz", "siyah", "kahverengi", "gri")
SAYI_KELIMELERI = ("bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz", "on")
HAYVAN_KELIMELERI = ("kedi", "köpek", "inek", "koyun", "keçi", "at", "ayı", "aslan", "kaplan", "tavuk", "horoz",
                     "kuş", "arı", "kelebek", "tavşan", "ördek", "balık", "fil", "zebra", "maymun", "tilki", "kurt",
                     "penguen", "sincap", "kirpi", "göbeği")
OVGU_KELIMELERI = ("evet", "harika", "aferin", "bravo", "süper", "doğru", "yaşasın", "çok güzel")
_OLUMSUZ_KELIMELER = ("korkunç", "canavar", "ceza", "sakın", "asla")
_DURDURMA = {"şarkı", "şarkısı", "için", "ile", "ve", "bir", "bu", "nasıl", "neden", "gibi", "çok", "en", "da", "de", "ki", "oyun", "zamanı", "günü"}


def _ana_kavram(b):
    """Konunun ana kavramı (renk/sayı/hayvan sözlüğünden, yoksa konu başlığındaki ilk içerik kelimesi)
    ve satırlarda kaç kez geçtiği: (kelime, satır sayısı). Bulunamazsa (None, 0)."""
    ham = f"{b.get('konu') or ''} {b.get('baslik') or ''}"
    kelimeler_konu = [yalin(w) for w in kelimeler(ham) if len(yalin(w)) >= 3]
    satirlar = [x for q in b.get("sarkilar") or [] for y in q.get("bolumler") or []
                if y.get("tur") not in ("giris", "veda") for x in y.get("satirlar") or []]

    def _say(govde):
        return sum(1 for x in satirlar if any(yalin(w).startswith(govde) for w in kelimeler(x)))

    for grup in (RENK_KELIMELERI, SAYI_KELIMELERI, HAYVAN_KELIMELERI):
        for w in grup:
            if any(k.startswith(yalin(w)) for k in kelimeler_konu):
                return w, _say(yalin(w)[:5])
    durdurma = {yalin(w) for w in _DURDURMA}
    adaylar = [w for w in kelimeler_konu if len(w) >= 4 and w not in durdurma][:4]
    if not adaylar:
        return None, 0
    en_iyi = max(adaylar, key=lambda w: _say(w[:5] if len(w) > 6 else w[:4]))
    return en_iyi, _say(en_iyi[:5] if len(en_iyi) > 6 else en_iyi[:4])


def _kategori_turet(konu, baslik=""):
    """Konu/başlıktan eğitici kategori türetir (yazar kategori yazmadıysa başlık için)."""
    y = " ".join(yalin(w) for w in kelimeler(f"{konu or ''} {baslik or ''}"))
    esleme = (
        (("renk", "karis", "gokkusagi", "kirmizi", "sari", "mavi", "yesil", "turuncu"), "Renkleri Öğreniyorum"),
        (("sayi", "sayma", "kac tane", "bir iki uc", "nesne say"), "Sayıları Öğreniyorum"),
        (("hayvan", "dinozor", "kopek", "kedi", "tavuk", "ordek", "kurbaga", "inek", "koyun", "sincap", "kus"), "Hayvanları Tanıyorum"),
        (("sekil", "daire", "kare", "ucgen", "dikdortgen", "yildiz sekli"), "Şekilleri Öğreniyorum"),
        (("mevsim", "ilkbahar", "sonbahar"), "Mevsimleri Öğreniyorum"),
        (("duygu", "mutlu", "uzgun ol", "empati"), "Duygularımı Öğreniyorum"),
        (("geri donusum", "donusum kutusu"), "Geri Dönüşüm Zamanı"),
        (("trafik", "yaya gecidi", "emniyet kemeri"), "Trafikte Güvenlik"),
        (("banyo", "tuvalet", "uyku", "giyinme", "dis fircala", "el yika", "su icme"), "Günlük Rutinler"),
        (("lutfen", "tesekkur", "ozur", "gunaydin", "sihirli kelime"), "Sihirli Kelimeler"),
        (("sakin", "nefes", "hata yap"), "Sakinleşmeyi Öğreniyorum"),
    )
    for anahtarlar, ad in esleme:
        if any(a in y for a in anahtarlar):
            return ad
    return "Luniş İle Öğreniyorum"


def _odak_kelimesi(b):
    """Satırlarda en baskın somut kavram (renk/sayı/hayvan sözlüğü); yoksa ana kavram."""
    satirlar = [x for q in b.get("sarkilar") or [] for y in q.get("bolumler") or []
                if y.get("tur") not in ("giris", "veda") for x in y.get("satirlar") or []]
    en_iyi, en_sayi = "", 0
    for grup in (RENK_KELIMELERI, SAYI_KELIMELERI, HAYVAN_KELIMELERI):
        for w in grup:
            y = yalin(w)
            n = sum(1 for x in satirlar if any(yalin(t).startswith(y) for t in kelimeler(x)))
            if n > en_sayi:
                en_iyi, en_sayi = w, n
    if en_iyi:
        return en_iyi
    kavram, _sayi = _ana_kavram(b)
    return kavram or ""


def _thumbnail_sablonu(b):
    """Yazar thumbnail_prompt yazmadıysa şablondan 16:9 kapak tarifi üretir.

    Kural: solda Luniş yakın plan (şaşkın/mutlu), sağda konunun dev tek odak objesi,
    sade parlak pastel arka plan.
    """
    odak = _odak_kelimesi(b) or (b.get("konu") or "konunun ana objesi").strip()
    return ("16:9 YouTube thumbnail: on the left Lunis the cute white bunny with long pink ears, "
            "close-up, surprised happy face looking at the camera; on the right a giant shiny "
            f"{odak.lower()} filling half of the frame; plain bright pastel background, "
            "ultra vibrant colors, clean uncluttered composition, much empty space, no text")


def _metin_sorunlari(b):
    """Yayına engel olmayan kusurlar: başlık, kanca, açıklama, etiketler ve Luniş'in adı."""
    s = []
    if "luniş" not in kucuk(b["aciklama"]):
        s.append("aciklama: Luniş'in adı geçmeli")
    if not 120 <= len(b["aciklama"]) <= 600:
        s.append(f"aciklama: 200-400 karakter olmalı, şimdi {len(b['aciklama'])}")
    if not b.get("kanca") or len(b["kanca"]) > 55:
        s.append("kanca: en fazla 45 karakterlik bir merak cümlesi yaz")
    elif yalin(b["kanca"]) == yalin(b["baslik"]):
        s.append("kanca başlığı tekrarlıyor, başka bir merak cümlesi yaz")
    if len(b.get("etiketler") or []) < 6:
        s.append("etiketler: 8-12 arama ifadesi yaz")
    adli = [[x for y in q["bolumler"] if y.get("tur") not in ("giris", "veda") for x in y["satirlar"] if "luniş" in kucuk(x)] for q in b["sarkilar"]]
    if sum(map(bool, adli)) < min(2, len(adli)):
        s.append(f"Luniş'in adı en az {min(2, len(adli))} şarkının sözlerinde geçmeli")
    for x in sum(adli, []):
        k = [yalin(w) for w in kelimeler(x)]
        if len(k) < 2 or k[-1] != yalin("Luniş") or k.count(yalin("Luniş")) > 1:
            s.append(f"'{x}': Luniş adı satırda bir kez, son kelime olarak ve eksiz geçmeli")
    # Yaş filtresi (2-6 yaş): uzun satırlar ve olumsuz/yasaklayıcı dil kusur sayılır.
    uzun_var, olumsuz_var = False, False
    for q in b.get("sarkilar") or []:
        for y in q.get("bolumler") or []:
            if y.get("tur") in ("giris", "veda"):
                continue
            for x in y.get("satirlar") or []:
                tok = [yalin(w) for w in kelimeler(x)]
                if len(tok) > 9:
                    uzun_var = True
                if any(t == yalin(o) for o in _OLUMSUZ_KELIMELER for t in tok):
                    olumsuz_var = True
    if uzun_var:
        s.append("yaş filtresi: 2-6 yaş için satırlar en fazla 7-9 kelime olmalı (uzun satır var)")
    if olumsuz_var:
        s.append("yaş filtresi: korkutucu/yasaklayıcı dil yerine pozitif yönlendirme kullan (sakın/asla/ceza yok)")
    # SEO + kapak: kategori, kazanım, oynatma listesi ve thumbnail_prompt zorunlu içerik.
    if not str(b.get("kategori") or "").strip():
        s.append("kategori: konunun eğitici kategorisini yaz (başlık Konu | Kategori | Kanal biçiminde kurulur)")
    if not str(b.get("kazanim") or "").strip():
        s.append("kazanim: tek satırlık eğitici kazanım cümlesi yaz (açıklamanın ilk satırı)")
    if "oynatma listesi" not in kucuk(b["aciklama"]):
        s.append("aciklama: ilk satırların birinde 'Oynatma listesi: ...' geçmeli")
    if len(str(b.get("thumbnail_prompt") or "").strip()) < 40:
        s.append("thumbnail_prompt: 16:9 kapak tarifi yaz (solda Luniş yakın plan, sağda dev odak objesi, sade pastel arka plan)")
    return s


def _oyun_dizisi(b):
    """Bölümün oyunları sırayla (ara oyunlarla birlikte); dans hariç."""
    dizi = []
    for q in b.get("sarkilar") or []:
        for x in q.get("bolumler") or []:
            dizi += [o.split(":")[0] for o in x.get("oyunlar") or [] if o]
        dizi += [o.split(":")[0] for o in q.get("ara") or [] if o]
    return [s for s in dizi if s and s != "dans"]


def _sorunlar(b, eski_satirlar, hedef=None, eski_oyunlar=()):
    """(mutlaka düzelmesi gerekenler, düzelse iyi olacaklar)"""
    try:
        b.pop("hedef", None)
        if hedef:
            b["hedef"] = hedef
        _ayarla(b, hedef)
        _kahraman(b)
        s = denetle(b)
        if s:
            return s, []
        s = _metin_sorunlari(b)
        for i, q in enumerate(b["sarkilar"], 1):
            ek = b.get("nesneler")
            gorunen = {kelime_nesnesi(k, ek) for y in q["bolumler"] for x in y["satirlar"] for k in kelimeler(x)} - {None}
            if len(gorunen) < 2:
                s.append(f"{i}. şarkı: sözlerde ekrana çizilebilen en az 3 farklı nesne geçmeli, şimdi {len(gorunen)}")
            oy = [o.split(":")[0] for y in q["bolumler"] for o in y["oyunlar"] if o]
            if not q.get("say") and (len(oy) < 0.6 * sum(len(y["satirlar"]) for y in q["bolumler"]) or len(set(oy)) < 6):
                s.append(f"{i}. şarkı: \"oyunlar\" her satır için listeden bir oyun taşısın, en az 9'u birbirinden farklı olsun; şimdi {len(oy)} geçerli, {len(set(oy))} farklı")
        # İnteraktif öğretmen formatı: ana kavram en az 3 bağlamda + soru-bekleme-övgü döngüsü.
        kavram, ksayi = _ana_kavram(b)
        if kavram and ksayi < 3:
            s.append(f"ana kavram '{kavram}' en az 3 farklı satırda/bağlamda geçmeli, şimdi {ksayi} kez")
        tum_kayitlar = [(y, li, x) for q in b["sarkilar"] for y in q["bolumler"]
                        if y["tur"] not in ("giris", "veda") for li, x in enumerate(y["satirlar"])]
        tum_satirlar = [x for _, _, x in tum_kayitlar]
        if formatli_mi(b):
            # Yeni format: tam işaretli soru → cevap zinciri; işaretsiz '?'
            # ve kalıp övgü cevabı kabul edilmez.
            soru_idx = [i for i, (y, li, x) in enumerate(tum_kayitlar)
                        if "?" in x and _etkilesim_tur(y, li) != "soru"]
            if soru_idx:
                s.append(f"işaretlenmemiş soru satırı yazma: {len(soru_idx)} satır (ör. \"{tum_kayitlar[soru_idx[0]][2][:40]}\")")
            kalip = [x for y, li, x in tum_kayitlar
                     if _etkilesim_tur(y, li) not in {"cevap", "tekrar"}
                     and any(kucuk(x).strip().startswith(w) for w in OVGU_KELIMELERI)]
            if kalip:
                s.append(f"kalıp övgü cevabı yazma (\"{kalip[0][:40]}\"): cevabı doğal anlatım cümlesiyle söyle")
        else:
            # Legacy yazar davranışı: doğrudan soru ve hemen ardından övgü
            # cevabı istenir; yeni 3 görev şablonu eski plana zorlanmaz.
            soru_idx = [i for i, x in enumerate(tum_satirlar) if "?" in x]
            if not soru_idx:
                s.append("çocuğa doğrudan soru soran interaktif satır yok (ör. \"Peki sence ...?\")")
            elif not any(i + 1 < len(tum_satirlar) and any(w in kucuk(tum_satirlar[i + 1]) for w in OVGU_KELIMELERI) for i in soru_idx):
                s.append("soru satırından hemen sonra cevap + övgü satırı gelmeli (ör. \"Evet! ... Harikasın!\")")
        # Giriş/veda satırları her bölümde bilerek aynıdır (kanal adı, selamlama, "Hoşça kal!"); tekrar sayılmazlar.
        yeni = [yalin(x) for q in b["sarkilar"] for y in q["bolumler"] if y["tur"] not in ("giris", "veda") for x in y["satirlar"]]
        tekrar = sum(x in eski_satirlar for x in yeni) / len(yeni) if yeni else 0
        if tekrar > 0.15:
            return [f"satırların %{tekrar * 100:.0f}'i eski bölümlerle aynı, yeni sözler yaz"], s
        # Animasyon tekrarı da denetlenir: sahne çiftlerinin çoğu eski bir bölümle aynıysa taslak baştan yazılır.
        # (Aynı animasyonu farklı sesle koymak YouTube'da tekrarlı içerik sayılır, kanal ceza alır.)
        # Payda büyük küme: kısa bölümün yaygın sahne çiftleri uzun bir bölümde geçiyor diye %100 sayılmaz.
        yeni_dizi = _oyun_dizisi(b)
        yeni_cift = set(zip(yeni_dizi, yeni_dizi[1:]))
        _ob = _ornek_bolum()
        ornek_dizi = _oyun_dizisi(_ob) if _ob else []   # prompt'taki örnek bölüm: oyun sırası ondan öğrenilir, kopya sayılmaz
        for eski in eski_oyunlar:
            if eski == ornek_dizi:
                continue
            eski_cift = set(zip(eski, eski[1:]))
            if yeni_cift and eski_cift:
                ortak = len(yeni_cift & eski_cift) / max(len(yeni_cift), len(eski_cift))
                if ortak > 0.70:   # %70 üstü ancak birebir/neredeyse birebir kopyada çıkar; doğal benzerlik %5-30 aralığındadır
                    return [f"oyun dizisi eski bir bölüme çok benziyor (%{ortak * 100:.0f} aynı sahne çifti); konuya özel farklı oyunlar seç, aynı sahneleri arka arkaya aynı sırayla kullanma"], s
        return [], s
    except (KeyError, TypeError, AttributeError, ValueError, IndexError, ZeroDivisionError) as e:
        return [f"yapı bozuk: {e!r}"], []


def _tek(b):
    return b[0] if isinstance(b, list) and b else b


def _gozden_gecir(anahtar, b, eski_satirlar, konu, hedef=None, eski_oyunlar=()):
    """İkinci okuma: dil, kafiye ve bilgi hataları düzeltilir. Sonuç kurallara uymazsa ilk metin kalır."""
    try:
        y = _tek(_sor(anahtar, f"""Türkçe çocuk şarkısı editörüsün. Aşağıdaki bölüm JSON'unu gözden geçir ve düzeltilmiş hâlini aynı yapıda, yalnızca JSON olarak döndür.
{f'Konu: {konu}' if konu else ''}
- Bozuk, anlamsız ya da çevrilmiş gibi duran satırı doğal Türkçeyle yeniden yaz; hece sayısını koru (5-10).
- Her satırı gözünde canlandır: olay mantıklı mı ("elma dala düştü" olmaz, "daldan düştü" olur), önceki satırla bağlı mı? Değilse yeniden yaz.
- Kafiyesi tutmayan satır sonlarını düzelt. Yanlış bilgi varsa doğrusunu yaz.
- baslik ve kanca merak uyandırsın ama videoda olmayan bir şey vaat etmesin; "Luniş" adını koru.
- Sorunsuz satırlara, alan adlarına, "sure", "bpm", "bas", "ekip", "sahne" ve "kimlik" değerlerine dokunma. Nakaratlar aynı kalsın.
- "nesneler" köklerinin geçtiği kelimeleri sözlerde bırak.
- "giris" ve "veda" bölümlerine (sesli açılış/veda anonsu) dokunma; onları robot yazar.
- "oyunlar" ve "ara" ekranda canlandırılan sahnelerdir, sayıları ve yerleri aynı kalsın. Yalnızca satırı değiştirdiysen ve oyun artık uymuyorsa yerine bölümde geçen başka bir oyunu yaz.
- "etkilesim_formati", her "bolumler" öğesindeki "etkilesim" dizisini, soru işaretlerini ve soru→cevap sıralamasını koru; yeni 3 görev formatını bozma.

{json.dumps(b, ensure_ascii=False)}"""))
        if konu and isinstance(y, dict):
            y["konu"] = konu          # ikinci okuma da aynı konu süzgecinden geçsin
        if isinstance(y, dict):
            y["etkilesim_formati"] = True
        kotu, kusur = _sorunlar(y, eski_satirlar, hedef, eski_oyunlar)
        if len(kusur) > len(_sorunlar(b, eski_satirlar, hedef, eski_oyunlar)[1]):
            kotu += kusur
    except RuntimeError as e:
        kotu = [str(e)]
    if kotu:
        yaz(f"İkinci okuma kullanılmadı: {kotu[0]}")
        return b
    return y


def yeni_bolum(eskiler, eski_satirlar, konu=None, not_="", eski_oyunlar=()):
    anahtar = os.environ.get("GEMINI_API_KEY", "").strip()
    if not anahtar:
        raise AnahtarHatasi("Bölümü yazabilmem için GEMINI_API_KEY gizli anahtarı gerekiyor (KURULUM.md, 4. adım).")
    hedef = None
    if konu:
        hedef, not_ = sure_hedefi(not_)
        h, k = sure_hedefi(konu)
        hedef, konu = h or hedef, k or konu
    if not hedef:                      # yeni yazdir: yaklaşık 3 dk etkileşimli format
        hedef = list(ETKILESIM_SURE)
    yaz(f"Süre hedefi: şarkılar toplam {hedef[0]}-{hedef[1]} sn, {_plan(hedef, etkilesim=True)['n']} şarkı (etkileşimli video yaklaşık 3 dakika)")
    temel = metin = istem(eskiler, konu, not_, hedef)
    aday, kalan, son = None, None, []
    for d in range(6):
        try:
            b = _tek(_sor(anahtar, metin))
        except AnahtarHatasi:
            if aday:
                break                           # elde yayınlanabilir taslak var, onunla sür
            raise
        if konu and isinstance(b, dict) and b.get("red"):
            raise KonuUygunDegil(str(b["red"])[:300])
        if konu and isinstance(b, dict):
            b["konu"] = konu          # denetle konu tipini doğru bulsun (diş/boya süzgeci)
        if isinstance(b, dict):
            b["etkilesim_formati"] = True
        kotu, kusur = _sorunlar(b, eski_satirlar, hedef, eski_oyunlar)
        son = kotu + kusur
        if not kotu and (aday is None or len(kusur) < len(kalan)):
            aday, kalan = b, kusur
        if aday and (not kalan or d >= 2):
            break
        yaz(f"Taslak {d + 1} geri çevrildi: {'; '.join(son[:4])}")
        metin = temel + "\n\nSon taslağın:\n" + json.dumps(b, ensure_ascii=False) + "\n\nDüzelt:\n- " + "\n- ".join(son[:25])
    if not aday:
        raise RuntimeError(f"Gemini 6 denemede kurallara uyan bölüm yazamadı. Son sorun: {'; '.join(son[:3])}")
    if kalan:
        yaz(f"Küçük kusurla kabul edildi: {'; '.join(kalan[:4])}")
    b = _gozden_gecir(anahtar, aday, eski_satirlar, konu, hedef, eski_oyunlar)
    b["etkilesim_formati"] = True
    from .video_kurallari import gelecek_bayragi

    gelecek_bayragi(b)
    normalize_bolum(b)
    b["kimlik"] = re.sub(r"[^a-z0-9-]+", "-", kucuk(str(b["kimlik"])).translate(str.maketrans("ığüşöç", "igusoc"))).strip("-")[:50] or "bolum"
    return b
