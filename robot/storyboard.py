"""Beat-by-beat storyboard: her söz satırı (3-5 sn'lik öbek) kendi sahnesidir.

Eski düzende bir bölüm tek arka planla ~20 saniye sürüyordu; artık her satır bir
"beat"tir: kendi background, camera_angle, action ve visual_prompt alanlarıyla.
Ardışık iki beat asla aynı arka planı/kamerayı paylaşmaz; arka plan sözdeki
anahtar kelimeyle eşleşir (söz-görsel birebir eşleşmesi). Plan aşamasında
süreler tahmini (hedef/satır sayısı); render'da montaj gerçek satır
zamanlarıyla zamanlı storyboard'u son.json'a yazar (denetim onu ölçer).
"""
import hashlib
import re

import json

from . import sfx as _sfx
from . import video_kurallari as _vk
from .canlandir import OYUNLAR
from .etkilesim import (CEVAP, HAREKET, INTERACTIVE_PAUSE, KAPANIS, SORU, TEKRAR,
                        etkileşimli_mi as _etkilesimli, satirlari_isaretle as _satirlari_isaretle,
                        tur as _etkilesim_tur)
from .oyun_gunluk import RECYCLING_MAP, recycling_satirda
from .sahneler import SAHNELER
from .sozler import kelime_nesnesi, kelimeler, sayi_oku, yalin

# Övgü satırı tespiti (sfx/duygu seçimi için): övgü beat'inde alkış + mutlu duygu.
_OVGU_KELIMELERI = ("evet", "harikasin", "aferin", "bravo", "super", "cok guzel", "mukemmel", "yasasin")

# Pop-up etiketi: satırdaki ilk renk/sayı/nesne kavramı ekranda büyük rozet olur.
# Anahtarlar yalin (ASCII) biçimde; değer ekranda görünecek metin.
_RENK_POPUP = {"kirmizi": "kırmızı", "mavi": "mavi", "sari": "sarı", "yesil": "yeşil",
               "turuncu": "turuncu", "mor": "mor", "pembe": "pembe", "beyaz": "beyaz",
               "siyah": "siyah", "kahverengi": "kahverengi"}
_SAYI_POPUP = {"bir": "1", "iki": "2", "uc": "3", "dort": "4", "bes": "5",
               "alti": "6", "yedi": "7", "sekiz": "8", "dokuz": "9", "on": "10"}


def _ayni_kavram(a, b):
    """İki etiket aynı kavramın çekimli hâli mi (``Sepet`` / ``Sepetlerle``)?

    Yalnız anlamlı gövde paylaşımını kabul eder: kısa olan en az dört harf
    olmalı ve uzun olanın başında birebir görünmelidir. Böylece ``Top``/
    ``Topaç`` gibi farklı nesneler eşitlenmez; ek/çoğul farkı eşitlenir ve
    rozet kanonik kaydın yazımını kullanır.
    """
    x, y = yalin(a), yalin(b)
    kisa, uzun = (x, y) if len(x) <= len(y) else (y, x)
    return len(kisa) >= 4 and uzun.startswith(kisa)


def _popup_nesne_kaynagi(kelime, ek=None):
    """Popup için yalnız gerçek bir nesne kaydı döndürür.

    Renk köküne benzeyen ``yeşillikler`` gibi sözcükler renk nesnesi değildir;
    büyük harfli karakter adları da sıradan nesneyle karıştırılmaz.
    """
    from .cizim import KARAKTERLER
    from .sozler import karakter_adi

    nesne = kelime_nesnesi(kelime, ek or {})
    karakter = karakter_adi(kelime)
    if karakter:
        tur = KARAKTERLER.get(karakter, {}).get("tur")
        if nesne != (f"bas_{tur}" if tur else None):
            return None
    return nesne if nesne and not nesne.startswith("renk_") else None


def _popup_sec(satir, yazar_etiketi="", ek=None):
    """(popup_label, popup_tur): yazarın etiketi varsa o, yoksa satırdaki ilk kavram.

    Tur: "renk" | "sayi" | "nesne" | "" (etiket yok). Soru satırında etiket konmaz
    (soru işareti sahneyi doldurur).
    """
    # Soru satırında rozet konmaz; yazarın verdiği etiket de bu kuralın
    # dışında değildir (soru işareti sahneyi doldurur).
    if "?" in str(satir or ""):
        return ("", "")
    et = str(yazar_etiketi or "").strip()
    if et and " " not in et:      # çok kelimeli etiket (ekip isimleri vb.) rozeti bozar; otomatik seçime düş
        y = yalin(et)
        if et.isdigit() or y in _SAYI_POPUP:
            return (str(_SAYI_POPUP.get(y, et)), "sayi")
        if y in _RENK_POPUP:
            return (_RENK_POPUP[y], "renk")
        if _popup_nesne_kaynagi(et, ek or {}):
            return (et.strip(".,!?;:\"'"), "nesne")
        # doğrulanmamış nesne etiketi de reddedilir (boş rozet/çakışma olmasın)
    _sozler = kelimeler(str(satir or ""))
    if any(yalin(w).startswith("kutu") for w in _sozler):
        # Geri dönüşüm satırı: popup, satırdaki renk sözünden (yoksa RECYCLING_MAP kaydının renginden).
        _anahtar = recycling_satirda(_sozler)
        if _anahtar:
            for w in _sozler:
                for _k, _gosterim in _RENK_POPUP.items():
                    if yalin(w).startswith(_k):
                        return (_gosterim, "renk")
            return (RECYCLING_MAP[_anahtar]["renk"], "renk")
    for j, w in enumerate(_sozler):
        y = yalin(w)
        if y.isdigit() and 1 <= int(y) <= 10:
            return (y, "sayi")
        sayi = sayi_oku(_sozler, j, ek or {})
        if sayi:
            return (str(sayi[0]), "sayi")
        if y in _RENK_POPUP:
            return (_RENK_POPUP[y], "renk")
        if _popup_nesne_kaynagi(w, ek or {}):
            return (w.strip(".,!?;:\"'"), "nesne")
    return ("", "")
_DUYGU_ESLEME = {yalin(d): d for d in _sfx.DUYGULAR}

# Tüm visual_prompt'ların başına sabit karakter tanımı eklenir (tutarlı karakterler).
KARAKTER_TANIMI = ("Luniş the cute white bunny with long pink ears, blue overalls and a yellow star, "
                   "and Boncuk the small orange cat with a green scarf; colorful flat 2D children's cartoon style")
KAMERALAR = ("wide shot", "close-up", "pan left", "zoom in", "zoom out", "pan right", "low angle")
# Tüm visual_prompt'ların SONUNA zorunlu stil kilidi eklenir (tutarlı canlı renkli görünüm).
STIL_KILIDI = ("Pixar/Cocomelon/NuNu TV inspired 3D cartoon style, ultra vibrant pastel colors, "
               "soft volumetric lighting, clean uncluttered composition, child-friendly rounded shapes, "
               "high contrast main subject.")

# Sözdeki anahtar kelime -> sahne. Hedef sahne SAHNELER'de yoksa eşleşme atlanır.
_ANAHTAR = (
    (("deniz", "plaj", "kum", "gemi", "tekne", "yelken"), "deniz"),
    (("tren", "istasyon", "vagon"), "tren"),
    (("pazar", "manav", "tezgah", "alışveriş"), "pazar"),
    (("okul", "sınıf", "öğretmen", "ders"), "sinif"),
    (("gece", "yıldız", "karanlık", "rüya", "uyku"), "gece"),
    (("yağmur", "şemsiye", "gökkuşağı"), "gokkusagi"),
    (("kış", "kar", "kardan"), "kis"),
    (("sonbahar", "yaprak"), "sonbahar"),
    (("çiftlik", "inek", "koyun", "horoz", "traktör", "samanı"), "ciftlik"),
    (("orman", "çam", "meşe", "ağaçların"), "orman"),
    (("bahçe", "çiçek", "ağaç", "ağacı", "kelebek"), "bahce"),
    (("park", "salıncak", "kaydırak"), "park"),
    (("çayır", "otlak", "mera"), "cayir"),
    (("şehir", "sokak", "cadde", "bina"), "sehir"),
    (("banyo", "duş", "yıkan", "sabun", "köpük"), "banyo"),
    (("mutfak", "ocak", "yemek", "aşçı"), "mutfak"),
    (("piknik", "örtü"), "piknik"),
    (("kamp", "çadır", "ateş"), "kamp"),
    (("uzay", "roket", "gezegen", "mars"), "uzay"),
    (("disko", "konser", "dans"), "disko"),
    (("oda", "yatak", "koltuk"), "oda"),
    (("geri", "dönüşüm", "şişe", "kutu", "kâğıt", "plastik", "cam"), "geri"),
    (("kavşak", "trafik"), "kavsak"),
    (("polis",), "polis"),
    (("doktor", "klinik", "hasta", "hemşire"), "klinik"),
    (("kütüphane",), "kutuphane"),
    (("çilek",), "cilek"),
    (("araba", "kamyon", "otobüs"), "araba"),
    (("mikrop",), "mikrop"),
)
ANAHTAR = tuple((anahtarlar, sahne) for anahtarlar, sahne in _ANAHTAR if sahne in SAHNELER)


def _kelimeler(metin):
    return {w.strip(".,!?;:»«\"()[]") for w in re.findall(r"[\wçğıöşü']+", (metin or "").lower())}


def _anahtar_sahne(metin):
    kel = _kelimeler(metin)
    for anahtarlar, sahne in ANAHTAR:
        if any(w.startswith(a) for w in kel for a in anahtarlar):
            return sahne
    return None


# Sözdeki mevsim/nesne anahtarları tek kaynak: renderer'da bu adlar vardır.
# İstenen İngilizce tema adları, renderer'ın kanonik sahne adlarıdır.
SEMANTIC_THEMES = (
    dict(id="winter_snow", background="winter_snow",
         keywords=("kis", "kar", "kardan", "kartopu", "mont", "atki", "eldiven", "soguk", "usur"),
         prop_keywords=("mont", "atki", "eldiven", "kar", "kardanadam"), default_prop="kar"),
    dict(id="autumn_leaves", background="autumn_leaves",
         keywords=("sonbahar", "ruzgar", "yaprak", "sarar", "sarari", "dokul"),
         prop_keywords=("yaprak",), default_prop="🍂"),
    dict(id="rainy_day", background="rainy_day",
         keywords=("yagmur", "bulut", "semsiye", "yagis", "gokguru", "gurl"),
         prop_keywords=("semsiye", "bulut", "damla"), default_prop="semsiye"),
    dict(id="spring_flower", background="spring_flower",
         keywords=("ilkbahar", "bahar", "cicek"),
         prop_keywords=("cicek",), default_prop="cicek"),
    dict(id="summer_sun", background="summer_sun",
         keywords=("yaz", "gunes", "sicak", "dondurma", "sapka"),
         prop_keywords=("gunes", "sapka", "dondurma"), default_prop="gunes"),
)
SEMANTIC_BACKGROUNDS = {theme["background"] for theme in SEMANTIC_THEMES}

# Bir satır açık mevsim anahtarı taşımıyorsa bile önceki sahnenin bağlamını
# korur. Böylece kısa cevap/övgü satırında alakasız bir havuz sahnesi seçilmez.
TEMA_SAHNE_ILISKISI = {
    "winter_snow": ("winter_snow", "kis", "ciftlik", "park", "orman", "cayir"),
    "autumn_leaves": ("autumn_leaves", "sonbahar", "orman", "bahce", "cayir", "park"),
    "rainy_day": ("rainy_day", "sehir", "park", "pazar", "gokkusagi", "cayir"),
    "spring_flower": ("spring_flower", "bahce", "sera", "cayir", "park"),
    "summer_sun": ("summer_sun", "cayir", "deniz", "piknik", "pazar", "park"),
}


def _semantic_keyword(word, keyword):
    """Türkçe isim/fiil eklerini kabul eden, kısa köklerde yanlış eşleşmeyi önleyen eşleşme."""
    if word == keyword:
        return True
    if keyword == "kar":
        return word in {"karlar", "kari", "karin", "kardir", "karding"} or word.startswith(("karda", "kardan", "kartopu"))
    if keyword == "kis":
        return word.startswith("kis") and not word.startswith(("kisir", "kistan"))
    if keyword == "yaz":
        return word in {"yazin", "yaza", "yaze", "yazdan", "yazlari"}
    if keyword == "bahar":
        return word.startswith("bahar") and not word.startswith("baharat")
    return len(keyword) >= 4 and word.startswith(keyword)


def _semantic_tokens(metin):
    from .sozler import karakter_adi

    out = []
    for word in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", str(metin or ""), flags=re.UNICODE):
        out.append((word, yalin(word), karakter_adi(word) is not None))
    return out


def semantic_lock(metin, nesneler=None):
    """Bir beat'in sözünden zorunlu görsel kilidini üretir.

    Mevsim anahtarlarında istenen tema adı kullanılır; diğer konularda mevcut
    ``_ANAHTAR`` tablosu da aynı kilide bağlanır. Nesne popup'ı yalnızca
    metinde gerçekten geçen bir kelimeden seçilir; soru satırında popup yoktur.
    """
    from .cizim import cizilir

    tokens = _semantic_tokens(metin)
    matches = []
    for i, (_word, norm, character) in enumerate(tokens):
        if character:
            continue                 # Bulut/Sincap gibi özel adlar hava durumu değildir
        for ti, theme in enumerate(SEMANTIC_THEMES):
            for keyword in theme["keywords"]:
                if _semantic_keyword(norm, keyword):
                    # Nesne adı mevsim adından daha güçlü kanıttır.
                    weight = 4 if keyword in theme["prop_keywords"] else 2
                    matches.append((weight, -i, -ti, ti))
    theme = SEMANTIC_THEMES[max(matches)[3]] if matches else None

    objects = []
    for i, (word, norm, _character) in enumerate(tokens):
        key = _popup_nesne_kaynagi(word, nesneler or {})
        if not key or key.startswith(("renk_", "bas_")) or not cizilir(key):
            continue
        objects.append(dict(index=i, word=word.strip(".,!?;:\"'“”"), norm=norm, key=key))

    preferred = []
    if theme:
        preferred = [o for o in objects if any(_semantic_keyword(o["norm"], k) for k in theme["prop_keywords"])]
        if theme["id"] == "winter_snow":
            clothing = [o for o in preferred if any(_semantic_keyword(o["norm"], k) for k in ("mont", "atki", "eldiven"))]
            if clothing:
                preferred = clothing
    prop = preferred[0]["key"] if preferred else (theme["default_prop"] if theme else (objects[0]["key"] if objects else ""))
    if theme and theme["id"] == "autumn_leaves":
        prop = "🍂"                 # düşen sarı yaprak; metindeki yaprak popup'ı korunur
    props = list(dict.fromkeys([prop] + [o["key"] for o in objects] + ([theme["default_prop"]] if theme else []))) if prop else []
    popup_label = ""
    if theme and "?" not in str(metin or "") and objects:
        chosen = (preferred or objects)[0]
        popup_label = chosen["word"]
    # Araç güvenliği: "ön koltukta oturulmaz" satırı ön koltuğu değil ARKA sırayı
    # gösterir; arka koltuk çizimi + araba içi kadraj zorunlu olur.
    duz_metin = " ".join(t[1] for t in tokens)
    arka_koltuk = "on koltuk" in duz_metin or "arka koltuk" in duz_metin
    if arka_koltuk:
        prop = "arka_koltuk"
        props = list(dict.fromkeys(["arka_koltuk"] + props))
    return {
        "theme": theme["id"] if theme else "",
        "background": "araba" if arka_koltuk else (theme["background"] if theme else _anahtar_sahne(metin)),
        "prop": prop or "", "props": props,
        "popup_label": popup_label, "popup_tur": "nesne" if popup_label else "",
    }


def semantic_prompt(prompt, sem, metin):
    """Mevcut prompt'u eski sahne adından temizleyip semantic lock ekler."""
    if not prompt or not sem.get("background"):
        return prompt
    bg = sem["background"]
    prompt = re.sub(r"\|[^|]*? background", f"| {bg} background", str(prompt), count=1)
    base = str(prompt).split(" | Semantic lock:", 1)[0]
    return base + f" | Semantic lock: spoken_text={metin!r}; background={bg}; held_prop={sem.get('prop') or 'none'}."


def apply_semantic_lock(bt, nesneler=None):
    """Zamanlı/önceden kaydedilmiş beat'i de aynı söz kilidine getirir."""
    metin = str(bt.get("spoken_text") or bt.get("metin") or "")
    sem = semantic_lock(metin, nesneler or {})
    if sem.get("background"):
        bt["background"] = sem["background"]
    if sem.get("prop"):
        bt["prop"] = sem["prop"]
        bt["props"] = list(sem.get("props") or [])
    else:
        bt.pop("prop", None)
        bt.pop("props", None)
    if sem.get("theme"):
        bt["semantic_theme"] = sem["theme"]
        if "?" in metin:
            bt["popup_label"], bt["popup_tur"] = "", ""
        elif (sem.get("popup_label") and bt.get("popup_tur") in {"", "nesne"}
              and bt.get("section_type") not in {"giris", "veda"}):
            bt["popup_label"] = sem["popup_label"]
            bt["popup_tur"] = "nesne"
    elif bt.get("semantic_theme"):
        bt.pop("semantic_theme", None)
    if bt.get("visual_prompt"):
        bt["visual_prompt"] = semantic_prompt(bt["visual_prompt"], sem, metin)
    return sem


def _aksiyon(ad):
    if ad in OYUNLAR:
        return OYUNLAR[ad][1]
    return "dans eder ve şarkıya ritimle eşlik eder"


def _yeni_kurallar(bolum, sarki=None, bolum_plan=None):
    """Any saved future flag upgrades the whole plan consistently."""
    return _vk.gelecek_kurallari_istendi(bolum)


def _etkilesim_hedef(satir, oyun, bagla, sem, ek):
    """Soru beat'inde sallanacak/parlayacak çizilebilir hedef nesnesi."""
    from .cizim import cizilir

    adaylar = [bagla.get("object_key"), bagla.get("concept_key"), sem.get("prop")]
    for kelime in kelimeler(satir):
        adaylar.append(kelime_nesnesi(kelime, ek))
    # Oyun adındaki nesne ipucunu da deneyelim; soru metninde nesne adı
    # çekimli olsa bile kanonik bağ aynı hedefi verir.
    for parça in re.split(r"[:+]", str(oyun or "")):
        if parça:
            adaylar.append(kelime_nesnesi(parça, ek))
    for ad in adaylar:
        if ad and cizilir(ad):
            return ad
    return "yildiz"       # çizilebilir güvenli yedek; hedef metadata'sı her zaman var


def storyboard_uret(b, havuz=None):
    """Planın her bölümüne satırlarla paralel 'beatler' listesi ekler (idempotent).

    havuz: konu tipinin sahne havuzu (yazar._ayarla verir); yoksa tüm sahneler.
    Her beat: duration (tahmini sn), spoken_text, background, camera_angle,
    action, visual_prompt (+ oyun, sarki, bolum, satir indeksleri).
    """
    from .kalite_kurallari import (baglam_adaylari, gunduz_tema, sahne_temaya_uygun,
                                   temaya_gore_havuz)

    # Havuz verilmezse bütün sahnelere açmak yerine konunun havuzunu kullan.
    # Böylece doğrudan montaj/denetim yolunda da alakasız arka plan seçilemez.
    if not havuz:
        from . import oyunlar as _oyunlar_mod
        from .yazar import SAHNE_HAVUZ, SAHNE_HAVUZ_VARSAYILAN
        etiket = f"{b.get('kimlik', '')} {b.get('baslik', '')} {b.get('konu', '')}"
        tip = _oyunlar_mod.konu_tipi(etiket)
        havuz = SAHNE_HAVUZ.get(tip, SAHNE_HAVUZ_VARSAYILAN)

    # Ham yazar ipuçlarını ``oyunlar`` alanında koru. Kanonik yapılandırılmış
    # plan ve metin ayrı alanlarda saklansın; render de aynı kaydı okusun.
    # Plan hatasını sessizce yakalayıp ham listeye dönmek, storyboard ile
    # render arasında sessiz uyumsuzluk yaratır; hatayı açıkça yükseltiyoruz.
    from .sozler import (kanonik_plan, nesne_listesi_birlestir, _nesne_bulucu,
                         oyun_metni)
    for q in b.get("sarkilar") or []:
        plan = kanonik_plan(b, q)
        for x, parca in zip(q.get("bolumler") or [], plan):
            ham_liste = x.get("oyunlar") if isinstance(x.get("oyunlar"), list) else []
            for li, (satir, o) in enumerate(zip(x.get("satirlar") or [], parca)):
                sem = semantic_lock(satir, b.get("nesneler") or {})
                if o and sem.get("prop") and OYUNLAR.get(o.get("ad"), (None, None, False))[2]:
                    ns = nesne_listesi_birlestir(o.get("ns"), sem["prop"], _nesne_bulucu(b))
                    parca[li] = dict(o, ns=ns)
            x["oyun_plan"] = parca
            x["oyunlar_kanonik"] = [
                oyun_metni(o, b, ham_liste[li] if li < len(ham_liste) else "")
                for li, o in enumerate(parca)
            ]

    kaynak = list(dict.fromkeys(s for s in havuz if s in SAHNELER))
    if not kaynak:
        kaynak = list(SAHNELER)
    # Q5 tek kaynak: bölüm havuzu ve beat arka planı aynı tema filtresinden geçer.
    _gunduz = gunduz_tema(b)
    kaynak = temaya_gore_havuz(b, kaynak)
    toplam_satir = sum(len(x.get("satirlar") or []) for q in b.get("sarkilar") or [] for x in q.get("bolumler") or [])
    # Küçük sahne havuzu (ör. 9 sahne / 38 beat) aynı arka planı zorunlu tekrara düşürür.
    # Tema/mevsim filtresinden geçen ek sahnelerle rotasyon genişletilir: bölüm başına
    # farklı arka plan sayısı artar, tekrar azalır, sahne kimliği (tema) korunur.
    if toplam_satir > len(kaynak):
        # Mevsim ve semantik arka planlar yalnızca kendi kilidiyle girer: yaz
        # bölümüne kış sahnesi, gündüz bölümüne gece göğü eklenmez.
        haric = set(SEMANTIC_BACKGROUNDS) | {"kis", "karli_orman", "sonbahar", "yilbasi",
                                            "yilbasi_gokyuzu", "noel_atolyesi", "kutlama"}
        ekstra = [s_ for s_ in temaya_gore_havuz(b, [x for x in list(SAHNELER) if x not in kaynak])
                  if s_ not in haric and sahne_temaya_uygun(b, s_)]
        kaynak = kaynak + ekstra[:max(0, toplam_satir - len(kaynak))]
    az, cok = b.get("hedef") or (120, 180)
    sure_tahmin = (az + cok) / 2
    beat_sure = round(max(2.0, min(6.0, sure_tahmin / toplam_satir)), 2) if toplam_satir else 4.0
    sayac, onceki_bg, onceki_kamera, sira = {}, None, -1, 0
    uretilen_beatler = []
    tekrar_sayaci = 0           # aynı sahnenin üst üste kaçıncı tekrarı
    son_efektler = []
    gorev_sayaci, son_gorev = 0, None
    for si, q in enumerate(b.get("sarkilar") or []):
        for bi, x in enumerate(q.get("bolumler") or []):
            gorseller = x.get("gorseller") if isinstance(x.get("gorseller"), list) else []
            sesler_x = x.get("sesler") if isinstance(x.get("sesler"), list) else []
            popup_x = x.get("popup_etiketleri") if isinstance(x.get("popup_etiketleri"), list) else []
            duygular_x = x.get("duygular") if isinstance(x.get("duygular"), list) else []
            beatler = []
            for li, satir in enumerate(x.get("satirlar") or []):
                oyunlar_liste = x.get("oyunlar_kanonik") if isinstance(x.get("oyunlar_kanonik"), list) else []
                oyun = oyunlar_liste[li] if li < len(oyunlar_liste) else ""
                ad = (oyun or "").split(":")[0]
                sem = semantic_lock(satir, b.get("nesneler") or {})
                plan_liste = x.get("oyun_plan") if isinstance(x.get("oyun_plan"), list) else []
                plan_oyun = plan_liste[li] if li < len(plan_liste) else None
                if _yeni_kurallar(b, q, x) and isinstance(plan_oyun, dict):
                    _vk.oyun_hati(plan_oyun, dict(metin=satir, bolum=bi, satir=li),
                                  nesneler=b.get("nesneler") or {}, sem=sem)
                    ad = plan_oyun.get("ad") or ad
                semantic_bg = sem.get("background")
                if semantic_bg and not sahne_temaya_uygun(b, semantic_bg):
                    semantic_bg = None       # Q5 gece/gündüz kısıtı semantic lock'tan üstün
                bg = semantic_bg or _anahtar_sahne(satir)
                if not semantic_bg and _gunduz and not sahne_temaya_uygun(b, bg):  # tema dışı sahne seçilemez
                    bg = None
                if bg is None:
                    aday_sahne = x.get("sahne") if li == 0 else None
                    bg = aday_sahne if (aday_sahne in SAHNELER and aday_sahne not in SEMANTIC_BACKGROUNDS
                                         and sahne_temaya_uygun(b, aday_sahne)) else None
                if not semantic_bg and (bg is None or bg == onceki_bg or not sahne_temaya_uygun(b, bg)):
                    adaylar = sorted((s for s in kaynak if s != onceki_bg and sahne_temaya_uygun(b, s)),
                                     key=lambda s: (sayac.get(s, 0), kaynak.index(s)))
                    yedek = next((s for s in kaynak if sahne_temaya_uygun(b, s)), None)
                    bg = adaylar[0] if adaylar else (yedek or "park")
                # Q5b bağlam kilidi: "yıldız/havai fişek" gece gökyüzünü, "kızak/
                # kayalım tepeden" karlı tepeyi getirir; tema dışıysa uygulanmaz.
                adaylar_baglam = baglam_adaylari(satir)
                # İpucu bölümün kendi sahne havuzundaki bir sahneyi seçer; ek
                # olarak yalnız "gece" (genel gece göğü) havuza girmeyebilir.
                # Böylece bir konunun sahne kimliği bozulmaz, ama yıldız/havai
                # fişek satırı gündüz sahnesine düşmez (gündüz temasında "gece"
                # zaten sahne_temaya_uygun ile elenir).
                if adaylar_baglam:
                    uygun = [a for a in adaylar_baglam
                             if (a in kaynak or a == "gece") and sahne_temaya_uygun(b, a)]
                    if uygun:
                        # Sıradaki uygun sahne; ilki zaten ekrandaysa daha düşük
                        # öncelikli (anlamca zayıf) sahneye atlanmaz: en fazla ikili
                        # tekrar kabul edilir, üçüncü tekrarda mutlaka değişir.
                        aday = next((a for a in uygun if a != onceki_bg), uygun[0])
                        if aday == onceki_bg and tekrar_sayaci > 1:
                            aday = ""
                        if aday:
                            bg = aday
                # Kamera: tohumlu rastgele seçim (aynı videoda aynı sıra tekrar etmez), ardışık tekrar yok.
                ki = int(hashlib.md5(f"{b.get('kimlik') or ''}-{sira}".encode()).hexdigest()[:4], 16) % len(KAMERALAR)
                if ki == onceki_kamera:
                    ki = (ki + 1) % len(KAMERALAR)
                if "?" in satir:      # soru beat'i yakın planda: çocuk düşünürken soru işareti parlar
                    h = KAMERALAR.index("close-up")
                    ki = h if onceki_kamera != h else KAMERALAR.index("wide shot")
                kamera = KAMERALAR[ki]
                onceki_kamera = ki
                if _yeni_kurallar(b, q, x) and isinstance(plan_oyun, dict) and plan_oyun.get("action_key"):
                    action = _vk.eylem_metni(satir)
                else:
                    action = _aksiyon(ad)
                if "?" in satir:
                    action += "; çocuğa soruyu sorar, cevabı bekler"
                literal = str(gorseller[li]).strip() if li < len(gorseller) and str(gorseller[li]).strip() else ""
                visual = f"{KARAKTER_TANIMI} | {bg} background, {kamera}: {action}"
                visual += f". {literal}" if literal else f". Sahnede söylenen söz canlanır: \"{satir}\""
                visual = semantic_prompt(visual, dict(sem, background=bg), satir)
                visual += f" | {STIL_KILIDI}"
                # SFX + duygu: yazarın "sesler"/"duygular" alanı varsa o, yoksa otomatik seçim.
                soru_mu = "?" in satir
                etkilesim_soru = _etkilesim_tur(x, li) == SORU
                etkilesim_cevap = _etkilesim_tur(x, li) == CEVAP
                etkilesim_tekrar = _etkilesim_tur(x, li) == TEKRAR
                hareket_molasi = _etkilesim_tur(x, li) == HAREKET
                kapanis_cagrisi = _etkilesim_tur(x, li) == KAPANIS or bool(x.get("rewatch_call"))
                if etkilesim_soru:
                    gorev_sayaci += 1
                    son_gorev = gorev_sayaci
                ovgu_mu = any(k in yalin(satir) for k in _OVGU_KELIMELERI)
                efekt_yazar = str(sesler_x[li]).strip().lower() if li < len(sesler_x) else ""
                if efekt_yazar in _sfx.EFEKTLER:
                    efekt = efekt_yazar
                    hv = _sfx.hayvan_varyanti(satir) if efekt == "animal_sound" else ""
                else:
                    efekt, hv = _sfx.sec(satir, oyun, bolum_basi=(li == 0), soru=soru_mu,
                                         ovgu=ovgu_mu, varyant=sira)
                # Aynı efekt arka arkaya 3'ten fazla gelmez (ardışık tekrarı kır).
                if son_efektler[-3:] == [efekt, efekt, efekt]:
                    efekt = "boing" if efekt != "boing" else "pop"
                    hv = ""
                son_efektler.append(efekt)
                duygu_yazar = str(duygular_x[li]).strip().lower() if li < len(duygular_x) else ""
                emotion = (_DUYGU_ESLEME.get(yalin(duygu_yazar)) if duygu_yazar
                           else _sfx.duygu(satir, efekt, soru=soru_mu, ovgu=ovgu_mu))
                popup_label, popup_tur = _popup_sec(
                    satir, popup_x[li] if li < len(popup_x) else "", b.get("nesneler") or {})
                if x.get("tur") == "giris":       # giriş kartı zaten var; rozet çakışmasın
                    popup_label, popup_tur = "", ""
                if (sem.get("theme") and not soru_mu and x.get("tur") not in {"giris", "veda"}
                        and sem.get("popup_label") and popup_tur in {"", "nesne"}):
                    popup_label, popup_tur = sem["popup_label"], "nesne"
                # Q2: etiket ve görsel aynı kanonik kavram kaydından okunsun.
                from .kalite_kurallari import QUESTION_MARK_POS, QUESTION_PAUSE, POPUP_POSITIONS, kavram_bagla
                try:
                    bagla = kavram_bagla(satir, oyun or "", popup_label, b.get("nesneler") or {})
                except Exception as e:
                    bagla = {"error": f"kavram bağ çözülemedi: {type(e).__name__}"}
                # Q2 tek kaynak: rozet etiketi kanonik bağdan okunur. Yazarın etiketi
                # satırda/oyunda doğrulanmıyorsa (ör. "yatağa" -> 'yatak') rozet
                # düşürülür ve satırdaki doğrulanabilir kavramdan yeniden seçilir;
                # farklı yazımla doğrulanıyorsa kanonik yazım kullanılır ('el' -> 'elini').
                if popup_label and bagla.get("error"):
                    popup_label, popup_tur = _popup_sec(satir, "", b.get("nesneler") or {})
                    try:
                        bagla = kavram_bagla(satir, oyun or "", popup_label, b.get("nesneler") or {})
                    except Exception as e:
                        bagla = {"error": f"kavram bağ çözülemedi: {type(e).__name__}"}
                elif popup_label and bagla.get("popup_label") and str(bagla["popup_label"]) != popup_label:
                    popup_label = str(bagla["popup_label"])
                if bagla and not soru_mu and not bagla.get("error") and (popup_label or bagla.get("kind") in {"recycling", "color", "number"}):
                    # Metinde açık etiket olmasa bile kanonik renk/sayı/
                    # geri dönüşüm bağından etiket üretilebilir. Nesne bağında
                    # ise sessiz beat'e zorunlu rozet eklenmez.
                    kanonik_etiket = bagla.get("popup_label")
                    # Renk/sayı/hedef kanonik kayıttan gelir. Nesne etiketinde
                    # yalnız aynı kavramın Unicode/büyük-küçük harf varyantı
                    # düzeltilir; farklı bir nesne sessizce uydurulmaz.
                    if kanonik_etiket and (bagla.get("kind") in {"recycling", "color", "number"}
                                           or yalin(popup_label) == yalin(kanonik_etiket)
                                           or _ayni_kavram(popup_label, kanonik_etiket)):
                        popup_label = str(kanonik_etiket)
                        popup_tur = ("renk" if bagla.get("kind") in {"recycling", "color"}
                                     else "sayi" if bagla.get("kind") == "number" else "nesne")
                if _yeni_kurallar(b, q, x):
                    semantic_kilitli = bool(
                        semantic_bg or any(sahne_temaya_uygun(b, a) for a in adaylar_baglam))

                    def _aday_beat(bg_aday):
                        aday = dict(background=bg_aday, spoken_text=satir,
                                    prop=sem.get("prop") or "",
                                    object_key=(bagla or {}).get("object_key") or "",
                                    semantic_locked=semantic_kilitli)
                        return _vk.sahne_hati(aday, nesneler=b.get("nesneler") or {},
                                              bagla=bagla, plan=plan_oyun)

                    secilen = _aday_beat(bg)
                    if not semantic_kilitli and _vk.sahne_tekrar_ihlali(
                        uretilen_beatler, secilen,
                        max_repeat=x.get("max_scene_repeat", _vk.MAX_SCENE_REPEAT),
                        max_total=x.get("max_scene_total", _vk.MAX_SCENE_TOTAL)):
                        # Semantik arka plan kilidi bozulmaz. Kilitsiz bir satırda
                        # uygun alternatif varsa deterministik rotasyonla değişir;
                        # yoksa QA'nın açık reddi korunur.
                        alternatifler = sorted(
                            (s for s in kaynak if s != bg and sahne_temaya_uygun(b, s)),
                            key=lambda s: (sayac.get(s, 0), kaynak.index(s)))
                        for alternatif in alternatifler:
                            aday = _aday_beat(alternatif)
                            if not _vk.sahne_tekrar_ihlali(
                                uretilen_beatler, aday,
                                max_repeat=x.get("max_scene_repeat", _vk.MAX_SCENE_REPEAT),
                                max_total=x.get("max_scene_total", _vk.MAX_SCENE_TOTAL)):
                                bg = alternatif
                                visual = f"{KARAKTER_TANIMI} | {bg} background, {kamera}: {action}"
                                visual += f". {literal}" if literal else f". Sahnede söylenen söz canlanır: \"{satir}\""
                                visual = semantic_prompt(visual, dict(sem, background=bg), satir)
                                visual += f" | {STIL_KILIDI}"
                                break
                etkilesim_hedef = (_etkilesim_hedef(satir, oyun, bagla, sem, b.get("nesneler") or {})
                                   if etkilesim_soru else "")
                beat = dict(
                    spoken_text=satir, duration=beat_sure, background=bg, camera_angle=kamera,
                    action=action, visual_prompt=visual, oyun=oyun or "", sarki=si, bolum=bi, satir=li,
                    sfx=efekt, sfx_varyant=hv or "", emotion=emotion,
                    prop=sem.get("prop") or "", props=list(sem.get("props") or []),
                    semantic_theme=sem.get("theme") or "", section_type=x.get("tur") or "",
                    popup_label=popup_label, popup_tur=popup_tur, safe_zone="center_80")
                if _yeni_kurallar(b, q, x):
                    _vk.sahne_hati(beat, nesneler=b.get("nesneler") or {}, bagla=bagla, plan=plan_oyun)
                    beat["semantic_locked"] = semantic_kilitli
                # Beat'in görsel oyun kaydı da render planının aynısı olsun;
                # yalnız insan okunur ``oyun`` metnine bakmak yeterli olmasın.
                beat["oyun_adi"] = plan_oyun.get("ad") if plan_oyun else ""
                beat["oyun_nesneleri"] = list(plan_oyun.get("ns") or []) if plan_oyun else []
                if bagla:
                    beat["quality_binding"] = bagla
                    if bagla.get("object_key"):
                        beat["object_key"] = bagla["object_key"]
                    if bagla.get("object_keys"):
                        beat["object_keys"] = list(bagla["object_keys"])
                if bagla.get("kind") == "recycling":
                    beat["object_key"] = bagla.get("object_key")
                    beat["target_key"] = bagla.get("target_key")
                    beat["object_label"] = bagla.get("object_key")
                    beat["target_label"] = bagla.get("target_key")
                    beat["target_x"] = bagla.get("target_x")
                    beat["target_y"] = bagla.get("target_y")
                    beat["object_motion"] = "parabolic_arc"
                    beat["motion_source"] = "RECYCLING_MAP"
                if popup_label:
                    beat["popup_zone"] = "top"
                    beat["popup_pos"] = list(POPUP_POSITIONS[sira % 2])
                if soru_mu:
                    beat["question_wait_seconds"] = INTERACTIVE_PAUSE if etkilesim_soru else QUESTION_PAUSE
                    beat["question_marker_zone"] = "top_center"
                    beat["question_marker_pos"] = list(QUESTION_MARK_POS)
                if etkilesim_soru:
                    beat.update(interactive_wait=True, question_mode="interactive",
                                interaction_id=son_gorev, interactive_visual="shake_glow",
                                interactive_target=etkilesim_hedef)
                if etkilesim_cevap or etkilesim_tekrar:
                    beat["interactive_answer"] = etkilesim_cevap
                    beat["interactive_repeat"] = etkilesim_tekrar
                    if son_gorev is not None:
                        beat["interaction_id"] = son_gorev
                if hareket_molasi:
                    beat["movement_break"] = True
                if kapanis_cagrisi:
                    beat["rewatch_call"] = True
                beatler.append(beat)
                uretilen_beatler.append(beat)
                sayac[bg] = sayac.get(bg, 0) + 1
                tekrar_sayaci = tekrar_sayaci + 1 if bg == onceki_bg else 1
                onceki_bg = bg
                sira += 1
            x["beatler"] = beatler
    return b


def zamanli(b, sarki_sonuclari, baslangiclar):
    """Render zamanlı storyboard: her beat'e gerçek bas/son (montaj satır zamanlarından).

    sarki_sonuclari: sarki.yap sonuçları (satirlar: bas/son/bolum alanlı).
    baslangiclar: her şarkının uzun videodaki başlangıç saniyesi.
    """
    cikis, sira = [], 0
    uretilen_zamanli = []
    for si, q in enumerate(b.get("sarkilar") or []):
        if si >= len(sarki_sonuclari or []) or si >= len(baslangiclar or []):
            continue
        _satirlari_isaretle(q, sarki_sonuclari[si].get("satirlar") or [])
        gbas = float(baslangiclar[si])
        sayaclar = {}
        for s in sarki_sonuclari[si].get("satirlar") or []:
            try:
                bi = int(s.get("bolum", 0) or 0)
            except (TypeError, ValueError):
                bi = 0
            li = s.get("satir")
            if li is None:
                li = sayaclar.get(bi, 0)
            try:
                li = int(li)
            except (TypeError, ValueError):
                li = sayaclar.get(bi, 0)
            sayaclar[bi] = li + 1
            x = q["bolumler"][bi] if 0 <= bi < len(q.get("bolumler") or []) else {}
            beatler = x.get("beatler") or []
            temel = dict(beatler[li]) if 0 <= li < len(beatler) else dict(
                spoken_text=str(s.get("metin") or ""), background=x.get("sahne") or "park",
                camera_angle=KAMERALAR[sira % len(KAMERALAR)], action="",
                visual_prompt=f"{KARAKTER_TANIMI} | {STIL_KILIDI}",
                oyun="", sarki=si, bolum=bi, satir=li)
            temel["bas"] = round(gbas + float(s["bas"]), 4)
            temel["son"] = round(gbas + float(s["son"]), 4)
            temel["duration"] = round(float(s["son"]) - float(s["bas"]), 4)
            if not temel.get("sfx"):
                _ef, _hv = _sfx.sec(str(s.get("metin") or ""), temel.get("oyun", ""),
                                    bolum_basi=(li == 0), varyant=sira)
                temel["sfx"], temel["sfx_varyant"] = _ef, _hv or ""
            if not temel.get("emotion"):
                temel["emotion"] = _sfx.duygu(str(s.get("metin") or ""), temel.get("sfx", ""))
            # Q3/Q6: gerçek satır metni ve gerçek ses timestamp'i zamanlı JSON'a kilitlenir.
            temel["spoken_text"] = str(s.get("metin") or temel.get("spoken_text") or "")
            onceki_bg = temel.get("background")
            sem = apply_semantic_lock(temel, b.get("nesneler") or {})
            from .kalite_kurallari import sahne_temaya_uygun
            if sem.get("background") and not sahne_temaya_uygun(b, sem["background"]):
                temel["background"] = onceki_bg if sahne_temaya_uygun(b, onceki_bg) else (x.get("sahne") or "park")
                if not sahne_temaya_uygun(b, temel["background"]):
                    temel["background"] = "park"
                if temel.get("visual_prompt"):
                    temel["visual_prompt"] = semantic_prompt(temel["visual_prompt"], dict(sem, background=temel["background"]), temel["spoken_text"])
            plan_liste = x.get("oyun_plan") if isinstance(x.get("oyun_plan"), list) else []
            plan_oyun = plan_liste[li] if li < len(plan_liste) else None
            if _yeni_kurallar(b, q, x):
                from .kalite_kurallari import baglam_adaylari

                semantic_kilitli = bool(
                    sem.get("background") and sahne_temaya_uygun(b, sem["background"]))
                if not semantic_kilitli:
                    semantic_kilitli = any(
                        sahne_temaya_uygun(b, a) for a in baglam_adaylari(temel["spoken_text"]))
                temel["semantic_locked"] = semantic_kilitli
                if isinstance(plan_oyun, dict):
                    _vk.oyun_hati(plan_oyun, dict(metin=temel["spoken_text"], bolum=bi, satir=li),
                                  nesneler=b.get("nesneler") or {}, sem=temel,
                                  bagla=temel.get("quality_binding") or {})
                    temel["oyun_adi"] = plan_oyun.get("ad") or temel.get("oyun_adi") or ""
                    temel["oyun_nesneleri"] = list(plan_oyun.get("ns") or [])
                _vk.sahne_hati(temel, nesneler=b.get("nesneler") or {},
                               bagla=temel.get("quality_binding") or {}, plan=plan_oyun)
            if "popup_label" not in temel:
                temel["popup_label"], temel["popup_tur"] = _popup_sec(
                    temel["spoken_text"], "", b.get("nesneler") or {})
            # Ses satırındaki işaret, plan beat'inden önce gelir; böylece
            # eski 2.5 sn Q3 ile yeni 3 sn etkileşimli pencere karışmaz.
            etkilesim_soru = (_etkilesimli(temel) or _etkilesimli(s)
                              or _etkilesim_tur(x, li) == SORU)
            for alan in ("interaction_id", "interactive_target", "interactive_target_label",
                         "interactive_answer", "interactive_repeat", "movement_break", "rewatch_call"):
                if s.get(alan) is not None:
                    temel[alan] = s[alan]
            if "?" in temel["spoken_text"]:
                from .kalite_kurallari import QUESTION_MARK_POS, QUESTION_PAUSE
                pause = INTERACTIVE_PAUSE if etkilesim_soru else QUESTION_PAUSE
                temel["question_wait_seconds"] = s.get("question_wait_seconds", pause)
                temel["question_marker_zone"] = "top_center"
                temel["question_marker_pos"] = list(QUESTION_MARK_POS)
                if etkilesim_soru:
                    temel.update(interactive_wait=True, question_mode="interactive", interactive_visual="shake_glow")
                # Gerçek WAV penceresini kaydır; planın tahmini penceresini
                # veya yeni bir uydurma 2.5/3 sn aralığını asla yazma.
                gercek_q = s.get("question_wait")
                if isinstance(gercek_q, dict) and gercek_q.get("bas") is not None and gercek_q.get("son") is not None:
                    temel["question_wait"] = {
                        "bas": round(gbas + float(gercek_q["bas"]), 4),
                        "son": round(gbas + float(gercek_q["son"]), 4),
                    }
                else:
                    temel.pop("question_wait", None)
            else:
                temel.pop("question_wait", None)
            if temel.get("popup_label"):
                from .kalite_kurallari import POPUP_POSITIONS
                temel["popup_zone"] = "top"
                temel.setdefault("popup_pos", list(POPUP_POSITIONS[sira % 2]))
            if _yeni_kurallar(b, q, x) and not temel.get("semantic_locked"):
                if _vk.sahne_tekrar_ihlali(
                    uretilen_zamanli, temel,
                    max_repeat=x.get("max_scene_repeat", _vk.MAX_SCENE_REPEAT),
                    max_total=x.get("max_scene_total", _vk.MAX_SCENE_TOTAL)):
                    alternatifler = sorted(
                        s for s in SAHNELER
                        if s != temel.get("background") and sahne_temaya_uygun(b, s))
                    for alternatif in alternatifler:
                        aday = dict(temel, background=alternatif)
                        if not _vk.sahne_tekrar_ihlali(
                            uretilen_zamanli, aday,
                            max_repeat=x.get("max_scene_repeat", _vk.MAX_SCENE_REPEAT),
                            max_total=x.get("max_scene_total", _vk.MAX_SCENE_TOTAL)):
                            temel["background"] = alternatif
                            if temel.get("visual_prompt"):
                                temel["visual_prompt"] = semantic_prompt(
                                    temel["visual_prompt"], dict(sem, background=alternatif), temel["spoken_text"])
                            break
            if _yeni_kurallar(b, q, x):
                # Şarkı mikserinde şarkı-içi, denetlevideo'da uzun video
                # eksenini kullanırız. Tahminli kelime zamanı asla tam zaman
                # kanıtı olarak işaretlenmez.
                kayit = _vk.sfx_zaman_kaydi(temel["spoken_text"], s, temel.get("sfx") or "pop", varyant=sira)
                relatif_bas = kayit.get("bas")
                relatif_kelime_bas = kayit.get("kelime_bas")
                relatif_kelime_son = kayit.get("kelime_son")
                kayit["sarki_ici_bas"] = relatif_bas
                kayit["sarki_ici_kelime_bas"] = relatif_kelime_bas
                kayit["sarki_ici_kelime_son"] = relatif_kelime_son
                kayit["bas"] = round(gbas + float(relatif_bas or 0.0), 4)
                kayit["kelime_bas"] = (round(gbas + float(relatif_kelime_bas), 4)
                                       if relatif_kelime_bas is not None else None)
                kayit["kelime_son"] = (round(gbas + float(relatif_kelime_son), 4)
                                       if relatif_kelime_son is not None else None)
                kayit["video_bas"] = kayit["bas"]
                kayit["video_kelime_bas"] = kayit["kelime_bas"]
                temel["sfx"] = kayit["efekt"]
                temel["sfx_kelime"] = kayit["kelime"]
                temel["sfx_kelime_bas"] = kayit["kelime_bas"]
                temel["sfx_kelime_son"] = kayit["kelime_son"]
                temel["sfx_olay_bas"] = kayit["bas"]
                temel["sfx_olay"] = kayit
                temel["sfx_tam_zamanli"] = bool(kayit["tam_zamanli"])
                temel["sfx_kaynak"] = kayit["kaynak"]
                if 0 <= li < len(beatler):
                    beatler[li] = dict(temel)
                else:
                    beatler.append(dict(temel))
                    x["beatler"] = beatler
            if _yeni_kurallar(b, q, x):
                uretilen_zamanli.append(temel)
            cikis.append(temel)
            sira += 1
    return cikis
