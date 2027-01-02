"""Gelecek videolar için sürümlü, render motorundan bağımsız kurallar.

Bu modül plan yazarken ve ``denetlevideo`` çalıştırılırken aynı saf kuralları
kullanır. ``gelecek_kurallari`` bayrağı olmayan eski bölümlerde yeni kapılar
çalışmaz; ``uret``/``yazdir`` yeni planı bu bayrakla yükseltir.

Zaman damgası olmayan plan beat'leri tahminîdir. Kelimeye bağlı SFX ve ilk
üç saniye kancası ancak gerçek ses satırlarındaki timestamp'lerle kanıtlanır;
yoksa QA sessizce geçmez, açık hata üretir.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

VIDEO_KURALLARI_SURUM = 1
KANCA_SON_SN = 3.0
MAX_SCENE_REPEAT = 2                 # aynı sahne+obje en çok iki ardışık beat
MAX_SCENE_TOTAL = 3                  # aynı sahne+obje bölümde en çok üç kez
VARYANT_MIN_SN = 5.0
VARYANT_MAX_SN = 7.0
SFX_ZAMAN_TOLERANSI = 0.06
POSE_ADIMLARI = ("happy", "curious", "clapping", "pointing")

# Metadata etiketleri ile sfx.py'nin sentez adları arasındaki köprü.
SFX_ETIKETLERI = (
    "click", "boing", "pop", "ding", "clapping", "tick_tock", "animal_sound",
    "sparkle", "applause", "giggle", "whoosh", "chime", "tik_tak",
)
SFX_ALIAS = {
    "click": "tik_tak", "tick_tock": "tik_tak", "clapping": "applause",
}

# Konu adı olsa bile hece kilidi için gereksiz olan kelimeler.
_DUR_KELIMELERI = {
    "ve", "ile", "icin", "için", "veya", "ya", "da", "de", "bir", "biri", "bunun",
    "sarki", "şarkı", "sarkısı", "şarkısı", "zamanı", "zaman", "gunu", "günü",
    "oyun", "oyunu", "ogren", "öğren", "ogreniyorum", "öğreniyorum", "lunis",
}

# Ekran metnindeki kanonik adlar ile yalnız TTS girdisindeki ses biçimleri.
# Bulut/Sincap gibi adlar da listede; böylece metin ile ses arasında farklı
# karakter adı kullanılmadığı açıkça denetlenebilir.
KARAKTER_AD_KILIDI = {
    "Luniş": "Lunish",
    "Boncuk": "Bon cuk",
    "Tonton": "Ton ton",
    "Vakvak": "Vak vak",
    "Karamel": "Ka ra mel",
    "Minnoş": "Min noş",
    "Zıpzıp": "Zıp zıp",
    "Bulut": "Bulut",
    "Sincap": "Sin cap",
}

# Ekran metninde ses motorunun biçimleri veya yanlış ASCII/hece yazımları
# kalmasın. Bunlar TTS için değil, açıkça ekran metni için yasak varyantlardır.
KARAKTER_AD_VARYANTLARI = {
    # Boşluklu heceler ("Zıp zıp", "Vak vak") gerçek sözlerde de
    # kullanılabildiği için ekran metni reddinde yalnız açıkça yanlış
    # ASCII/tire varyantları yer alır.
    "Luniş": ("Lunish", "Lunis"),
    "Boncuk": ("Bon-cuk",),
    "Tonton": ("Ton-ton",),
    "Vakvak": ("Vak-vak",),
    "Karamel": ("Ka-ra-mel",),
    "Minnoş": ("Min-nos", "Minnos"),
    "Zıpzıp": ("Zipzip",),
    "Bulut": ("Bu-lut",),
    "Sincap": ("Sin-cap",),
}

_SUREKLI_DUR_KELIMELERI = {
    "ve", "ile", "icin", "için", "veya", "ya", "da", "de", "bir", "biri", "bunun",
    "o", "olu", "olan", "gibi", "için", "kadar", "gore", "göre", "uzere", "üzere",
}


def _sade(deger):
    """Türkçe harfleri ve noktalama işaretlerini karşılaştırmaya uygun sadeleştirir."""
    s = str(deger or "").replace("I", "ı").replace("İ", "i").lower()
    s = s.translate(str.maketrans("ığüşöçâîû", "igusocaiu"))
    s = unicodedata.normalize("NFKD", s)
    s = re.sub(r"[\u0300-\u036f]", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _tr_kucuk(deger):
    """Türkçe büyük/küçük harf eşleştirmesinde ASCII ``i/I`` tuzağına düşmez."""
    return str(deger or "").replace("I", "ı").replace("İ", "i").lower()


def _fonetik_bicim(deger):
    """TTS karşılaştırmasında hece boşluğunu koruyan normal form."""
    s = _tr_kucuk(deger)
    s = re.sub(r"[^\w']+", " ", s, flags=re.UNICODE)
    return " ".join(s.split())


def _kelimeler(metin):
    return re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", str(metin or ""), flags=re.UNICODE)


def _kelime_anahtari(kelime):
    return _sade(kelime).replace(" ", "")


def _metin_parcalari(bolum):
    if not isinstance(bolum, dict):
        return ""
    parcalar = [bolum.get(k) for k in ("konu", "baslik", "kanca")]
    for q in bolum.get("sarkilar") or []:
        for x in q.get("bolumler") or []:
            parcalar.extend(x.get("satirlar") or [])
    return " ".join(str(x or "") for x in parcalar)


def _sayi(deger):
    try:
        if deger is None or isinstance(deger, bool):
            return None
        return float(deger)
    except (TypeError, ValueError):
        return None


def _ayni_indeks(a, b):
    """JSON'dan gelen ``0``/``"0"`` gibi indeksleri aynı sayar."""
    try:
        if a is None or b is None or isinstance(a, bool) or isinstance(b, bool):
            return a == b
        return int(a) == int(b)
    except (TypeError, ValueError, OverflowError):
        return a == b


def kanca_metni(bolum):
    """İlk konuşulan satır için kısa ve yüksek enerjili kancayı döndürür."""
    bolum = bolum or {}
    ham = re.sub(r"\s+", " ", str(bolum.get("kanca") or "").strip())
    if not ham:
        ham = "Hazır mısın? Bugün birlikte eğleneceğiz!"
    if not re.search(r"[?!…!]$", ham):
        ham = ham.rstrip(" .") + "!"
    return ham


def giris_satirlari(bolum):
    """Yeni planda kanca ilk, mevcut marka kilidi ikinci satırdır."""
    return [kanca_metni(bolum), "Luniş ile Öğreniyorum."]


def eylem_kilidi(metin):
    """Sözdeki somut eylemi ``(oyun_adi, action_key)`` olarak döndürür.

    Zıplama ve alkış karaktere aittir; araba/ev gibi nesneye hareket vermez.
    Oturma eyleminde koltuk hedefi ayrı metadata olarak tutulur.
    """
    s = _sade(metin)
    if re.search(r"\b(?:zipla\w*|zipl\w*|hopla\w*|hoplar\w*|hopladi\w*)\b", s):
        return "zipla", "jump"
    if re.search(r"\b(?:otur\w*|koltukta\w*|koltuga\w*)\b", s):
        return "otur", "sit"
    if re.search(r"\b(?:alkis\w*|cirp\w*|el\s+cirp\w*)\b", s):
        return "alkis", "clap"
    if re.search(r"\b(?:goster\w*|isaret\w*|parmakla\s+goster\w*)\b", s):
        return "goster", "point"
    return None


def oyun_hati(plan, satir, nesneler=None, sem=None, bagla=None, kaynagi=None):
    """Bir oyun planını sözdeki somut eylem ve nesneye kilitler."""
    plan = plan if isinstance(plan, dict) else {}
    kaynagi = kaynagi if isinstance(kaynagi, dict) else plan
    metin = str(satir.get("metin") or satir.get("spoken_text") or "") if isinstance(satir, dict) else str(satir or "")
    kilit = eylem_kilidi(metin)
    if kilit:
        plan["ad"] = kilit[0]
        plan["eylem"] = kilit[0]
        plan["action_key"] = kilit[1]
        plan["character_action"] = kilit[1]
        if kilit[1] == "jump":
            plan["object_action"] = "still"
    ns = somut_nesneler(metin, nesneler)
    if ns:
        # Karakterin kendi eylemi nesneye hareket vermez; nesne listesi korunur.
        plan["ns"] = list(dict.fromkeys([*ns, *(kaynagi.get("ns") or [])]))
    plan["overlay_obj"] = overlay_obj(metin, sem=sem, bagla=bagla, plan=kaynagi, nesneler=nesneler)
    return plan


def sahne_hati(bt, nesneler=None, bagla=None, plan=None):
    """Beat üzerindeki söz–görsel ve sahne-tekrar metadata'sını günceller."""
    bt = bt if isinstance(bt, dict) else {}
    metin = str(bt.get("spoken_text") or bt.get("metin") or "")
    oyun_hati(bt, metin, nesneler=nesneler, sem=bt, bagla=bagla, kaynagi=plan)
    if bt.get("action_key"):
        bt["character_action"] = bt["action_key"]
        if bt["action_key"] == "jump":
            bt["object_action"] = "still"
        if bt.get("visual_prompt") and eylem_metni(metin) not in str(bt["visual_prompt"]):
            bt["visual_prompt"] = str(bt["visual_prompt"]) + f" | Action lock: {eylem_metni(metin)}"
    bt["max_scene_repeat"] = MAX_SCENE_REPEAT
    bt["max_scene_total"] = MAX_SCENE_TOTAL
    bt["gelecek_kurallari"] = True
    return bt


def eylem_metni(metin):
    """Beat metadata ve visual_prompt için somut eylem cümlesi."""
    kilit = eylem_kilidi(metin)
    if not kilit:
        return ""
    return {
        "jump": "the character jumps in place; any car, house or other object stays still on the ground",
        "sit": "the character sits inside a chair or couch; the chair and other objects stay still",
        "clap": "the character claps their hands",
        "point": "the character points to the concrete object named in the lyric",
    }[kilit[1]]


def somut_nesneler(metin, nesneler=None):
    """Sözdeki çizilebilir nesneleri kanonik anahtarlarıyla döndürür."""
    try:
        from .sozler import kelime_nesnesi
    except Exception:
        return []
    out = []
    for kelime in _kelimeler(metin):
        try:
            ad = kelime_nesnesi(kelime, nesneler or {})
        except Exception:
            ad = None
        if not ad or str(ad).startswith(("renk_", "bas_")):
            continue
        if ad not in out:
            out.append(str(ad))
    return out


def overlay_obj(metin, sem=None, bagla=None, plan=None, nesneler=None, karakter="lunis"):
    """Her beat için sözle aynı nesneyi gösteren kanonik overlay değerini üretir."""
    sem, bagla, plan = sem or {}, bagla or {}, plan or {}
    kilit = eylem_kilidi(metin)
    if kilit and kilit[1] == "sit":
        nes = somut_nesneler(metin, nesneler)
        return next((n for n in nes if "koltuk" in n or n in {"cocuk_koltugu", "lazimlik"}), "cocuk_koltugu")
    # Sözdeki nesne planın genel nesnesinden önce gelir; aksi halde söz–görsel
    # eşleşmesi sessizce bozulabilir.
    adaylar = [
        bagla.get("object_key"), sem.get("prop"),
        *somut_nesneler(metin, nesneler), *(plan.get("ns") or []),
    ]
    for ad in adaylar:
        if ad and str(ad) not in {"none", "karakter"}:
            return str(ad)
    return str(karakter or "lunis")


def sahne_bileseni(bt):
    """Tekrar sınırı için ``(background, overlay_obj)`` çiftini döndürür."""
    bt = bt or {}
    bg = str(bt.get("background") or "")
    obj = str(bt.get("overlay_obj") or bt.get("prop") or bt.get("object_key") or "karakter")
    return bg, _sade(obj) or obj


def sahne_tekrar_hatalari(beatler, max_repeat=MAX_SCENE_REPEAT, max_total=MAX_SCENE_TOTAL):
    """Ardışık ve toplam sahne+obje tekrarlarını denetler.

    ``semantic_locked=True`` beat'ler sözün zorunlu görsel kilidini taşıdığı
    için bu cap'in dışında tutulur; serbest beat'lerde sınır aynen uygulanır.
    """
    hatalar, sayac = [], Counter()
    onceki, seri = None, 0
    for i, bt in enumerate(beatler or []):
        if not isinstance(bt, dict):
            continue
        if bt.get("semantic_locked"):
            # Sözün zorunlu semantic lock'u, görsel tekrar kuralının önündedir.
            # Kilitli sahneyi saymaktan çıkarır ve serbest seri bağını koparır.
            onceki, seri = None, 0
            continue
        kombinasyon = sahne_bileseni(bt)
        seri = seri + 1 if kombinasyon == onceki else 1
        onceki = kombinasyon
        sayac[kombinasyon] += 1
        if max_repeat is not None and seri > int(max_repeat):
            hatalar.append(
                f"max_scene_repeat beat {i}: aynı sahne+obje {seri} ardışık; en fazla {max_repeat}"
            )
        if max_total is not None and sayac[kombinasyon] > int(max_total):
            hatalar.append(
                f"max_scene_total beat {i}: {kombinasyon[0]}+{kombinasyon[1]} toplamda "
                f"{sayac[kombinasyon]} kez; en fazla {max_total}"
            )
    return list(dict.fromkeys(hatalar))


def sahne_tekrar_ihlali(onceki_beatler, aday, max_repeat=MAX_SCENE_REPEAT, max_total=MAX_SCENE_TOTAL):
    """Aday beat eklenirse yeni bir ardışık/toplam tekrar ihlali oluşur mu?"""
    if not isinstance(aday, dict) or aday.get("semantic_locked"):
        return False
    kombinasyon = sahne_bileseni(aday)
    ardışık = 0
    for bt in reversed(list(onceki_beatler or [])):
        if not isinstance(bt, dict) or bt.get("semantic_locked") or sahne_bileseni(bt) != kombinasyon:
            break
        ardışık += 1
    toplam = sum(1 for bt in onceki_beatler or []
                 if isinstance(bt, dict) and not bt.get("semantic_locked")
                 and sahne_bileseni(bt) == kombinasyon)
    return ((max_repeat is not None and ardışık + 1 > int(max_repeat))
            or (max_total is not None and toplam + 1 > int(max_total)))


def varyant_hatalari(beatler):
    """Zamanlı uzun çekimlerde kamera/arka plan/poze varyantı ister.

    Tahmini beat'lerde ``bas``/``son`` yoksa bu kapı çalışmaz; gerçek ses
    timestamp'leri geldikten sonra 7 sn'den uzun aynı çekim reddedilir.
    """
    hatalar = []
    beatler = list(beatler or [])
    for i, bt in enumerate(beatler):
        bas, son = _sayi(bt.get("bas")), _sayi(bt.get("son"))
        if bas is None or son is None or son - bas <= VARYANT_MAX_SN:
            continue
        degisiklik = bt.get("varyant_iceriyor") or bt.get("camera_change") or bt.get("scene_change")
        if not degisiklik:
            hatalar.append(f"5–7 sn varyantı beat {i}: {son - bas:.1f} sn aynı çekim")
    return hatalar


def soz_gorsel_hatalari(beatler, bolum=None, yeni_kurallar=None):
    """Yeni beat'lerde söz–eylem–overlay uyumunu denetler.

    ``yeni_kurallar`` bütün planın sürümüdür; kısmi bayraklı kayıtlarda bütün
    beat'ler aynı söz–görsel kapısından geçer.
    """
    bolum = bolum or {}
    beatler = list(beatler or [])
    if yeni_kurallar is None:
        yeni_kurallar = any(
            isinstance(bt, dict) and bool(bt.get("max_scene_repeat") or bt.get("gelecek_kurallari") or bt.get("action_key"))
            for bt in beatler
        )
    hatalar = []
    for i, bt in enumerate(beatler):
        metin = str(bt.get("spoken_text") or bt.get("metin") or "")
        if not metin:
            continue
        yeni_kayit = bool(yeni_kurallar or bt.get("max_scene_repeat") or bt.get("gelecek_kurallari") or bt.get("action_key"))
        if yeni_kayit and not bt.get("overlay_obj"):
            hatalar.append(f"söz-görsel beat {i}: overlay_obj zorunlu")
        kilit = eylem_kilidi(metin)
        if not kilit:
            continue
        beklenen_oyun, beklenen_eylem = kilit
        action_key = str(bt.get("action_key") or "")
        oyun_adi = str(bt.get("oyun_adi") or (bt.get("oyun") or "").split(":")[0] or "")
        if yeni_kayit and action_key and action_key != beklenen_eylem:
            hatalar.append(f"söz-görsel beat {i}: '{metin}' için {beklenen_eylem}, found {action_key}")
        # Boş oyun adı plan aşamasında normaldir; zamanlı/render beat'inde
        # yanlış bir oyun adı varsa açıkça reddedilir.
        if yeni_kayit and oyun_adi and oyun_adi != beklenen_oyun:
            hatalar.append(f"söz-görsel beat {i}: '{metin}' için oyun {beklenen_oyun}, found {oyun_adi}")
        if beklenen_eylem == "jump":
            if yeni_kayit and bt.get("character_action") not in (None, "", "jump"):
                hatalar.append(f"söz-görsel beat {i}: zıplama karaktere ait olmalı")
            if bt.get("object_action") not in (None, "", "still"):
                hatalar.append(f"söz-görsel beat {i}: araba/ev/nesne zıplatılmaz; object_action=still olmalı")
        if beklenen_eylem == "sit" and yeni_kayit:
            hedef = str(bt.get("overlay_obj") or "")
            if hedef and not any(k in hedef for k in ("koltuk", "koltug", "koltuğ", "lazim", "chair", "couch")):
                hatalar.append(f"söz-görsel beat {i}: oturma sahnesinde koltuk hedefi olmalı, found {hedef}")
        prompt = str(bt.get("visual_prompt") or "").lower()
        if beklenen_eylem in {"jump", "sit", "clap"} and any(
            soyut in prompt for soyut in ("magnifying glass", "abstract concept", "zoom into the concept")
        ):
            hatalar.append(f"söz-görsel beat {i}: 3 yaş için soyut büyüteç/soyut yakın plan yasak")
    return list(dict.fromkeys(hatalar))


def ilk_kanca_hatalari(bolum, ses_satirlar):
    """Gerçek ilk sözün 00:03 içinde bölüm kancası olduğunu kanıtla denetler."""
    kayitlar = []
    for s in ses_satirlar or []:
        if not isinstance(s, dict):
            continue
        metin = str(s.get("metin") or s.get("spoken_text") or "").strip()
        bas = _sayi(s.get("video_bas", s.get("bas")))
        if metin and bas is not None:
            kayitlar.append((bas, metin, s))
    if not kayitlar:
        return ["ilk 3 saniye kancası: gerçek ilk söz timestamp'i yok"]
    bas, metin, _ = min(kayitlar, key=lambda x: x[0])
    if bas > KANCA_SON_SN + 0.001:
        return [f"ilk 3 saniye kancası: ilk söz {bas:.2f} sn'de başlıyor; en geç {KANCA_SON_SN:.0f} sn olmalı"]
    beklenen = kanca_metni(bolum)
    if _sade(metin) != _sade(beklenen):
        return [f"ilk 3 saniye kancası: ilk söz '{metin[:45]}', bölüm kancası '{beklenen[:45]}' ile eşleşmiyor"]
    if not re.search(r"[?!…!]", metin) and not re.match(r"\s*(merhaba|hazır|hazir)\b", metin, re.IGNORECASE):
        return ["ilk 3 saniye kancası: yüksek enerjili selamlama/soru/şarkı kancası değil"]
    return []


def karakter_ad_hatalari(orijinal_metin, tts_metni, anahtar_kelimeler=None):
    """Orijinal karakter adlarının TTS girdisinde kilitli ses biçimi kullandığını denetler.

    Karşılaştırmada hece boşluğu korunur. Böylece ``Zıp zıp`` ile ``Zip zip``
    veya ``Ton ton`` ile ``Tonton`` aynı biçim sayılmaz; yalnız bilinen kanonik
    adın kendisi de TTS girdisinde kalmışsa ayrıca işaretlenir.
    """
    orijinal, ses = str(orijinal_metin or ""), str(tts_metni or "")
    orijinal_bicim = _fonetik_bicim(orijinal)
    ses_bicim = _fonetik_bicim(ses)
    anahtar_kelimeler = anahtar_kelimeler or {}
    hatalar = []
    for ad, varsayilan in KARAKTER_AD_KILIDI.items():
        ad_bicim = _fonetik_bicim(ad)
        if not re.search(rf"(?<!\w){re.escape(ad_bicim)}(?!\w)", orijinal_bicim):
            continue
        beklenen = str(anahtar_kelimeler.get(ad) or varsayilan)
        beklenen_bicim = _fonetik_bicim(beklenen)
        if not re.search(rf"(?<!\w){re.escape(beklenen_bicim)}(?!\w)", ses_bicim):
            hatalar.append(f"karakter adı kilidi: '{ad}' için TTS girdisinde '{beklenen}' biçimi yok")
        if beklenen_bicim != ad_bicim and re.search(rf"(?<!\w){re.escape(ad_bicim)}(?!\w)", ses_bicim):
            hatalar.append(f"karakter adı kilidi: '{ad}' ham biçimi TTS girdisinde kalmış")
    return list(dict.fromkeys(hatalar))


def karakter_ad_metadata_hatalari(bolum):
    """Plan ve beat metnindeki ASCII/yanlış karakter adı yazımlarını reddeder."""
    bolum = bolum or {}
    parcalar = [_metin_parcalari(bolum)]
    # Zamanlı kayıtta ekran metni yalnız ses satırında kalmayabilir; beat'in
    # spoken_text/subtitle/popup alanlarını da aynı kilide dahil et.
    for q in bolum.get("sarkilar") or []:
        for x in q.get("bolumler") or []:
            for bt in x.get("beatler") or []:
                if not isinstance(bt, dict):
                    continue
                parcalar.extend(str(bt.get(k) or "") for k in
                                ("spoken_text", "metin", "subtitle_text", "popup_label"))
    metin = _tr_kucuk("\n".join(parcalar))
    hatalar = []
    for ad, varyantlar in KARAKTER_AD_VARYANTLARI.items():
        for varyant in varyantlar:
            # str.lower() Türkçe noktasız ı'yı ASCII i'ye dönüştürmez;
            # re.IGNORECASE ise Zıpzıp ile Zipzip'i karıştırırdı.
            if re.search(rf"(?<![\w]){re.escape(_tr_kucuk(varyant))}(?![\w])", metin):
                hatalar.append(
                    f"karakter adı kilidi: ekran metninde '{ad}' yerine '{varyant}' kullanılamaz")
    return list(dict.fromkeys(hatalar))


def sfx_etiketleri(bolum):
    """Konu ve sözlerden çalınabilir somut SFX etiketleri çıkarır."""
    metin = _metin_parcalari(bolum)
    s = _sade(metin)
    adaylar = []

    def ekle(ad):
        if ad in SFX_ETIKETLERI and ad not in adaylar:
            adaylar.append(ad)

    if re.search(r"\b(?:zipla\w*|zipl\w*|hopla\w*)\b", s):
        ekle("boing")
    if re.search(r"\b(?:klik|tik|tok|dokun)\w*\b", s):
        ekle("click")
    if re.search(r"\b(?:alkis\w*|cirp\w*)\b", s):
        ekle("clapping")
    if re.search(r"\b(?:hav|miyav|vak|möö|moo|mee|virak|cir|iha|gidak)\w*\b", s):
        ekle("animal_sound")
    if "?" in metin or re.search(r"\b(?:soru|bekle|tik)\w*\b", s):
        ekle("tick_tock")
    if re.search(r"\b(?:dogru\w*|cevap\w*|evet\w*|aferin\w*|harika\w*|bravo\w*)\b", s):
        ekle("ding")
    if re.search(r"\b(?:elma|araba|ev|top|balon|kitap|yildiz|say|bir|iki|uc)\w*\b", s):
        ekle("pop")
    for ad in ("pop", "boing", "ding", "tick_tock"):
        if len(adaylar) >= 2:
            break
        ekle(ad)
    return adaylar[:3]


def kelime_zamanlari(satir):
    """Ses satırındaki kelime timestamp'lerini standart sözlüğe çevirir.

    Yalnız dördüncü alan ``True`` olan kayıtlar gerçek gözlemdir; ``ara`` ve
    tahminler yeni SFX kuralı için tam zaman kanıtı sayılmaz.
    """
    if not isinstance(satir, dict):
        return []
    out = []
    for ham in satir.get("k") or []:
        if not isinstance(ham, (list, tuple)) or len(ham) < 3:
            continue
        bas, son = _sayi(ham[1]), _sayi(ham[2])
        if bas is None or son is None:
            continue
        out.append({
            "kelime": str(ham[0] or ""), "bas": bas, "son": son,
            "tam": len(ham) >= 4 and ham[3] is True,
            "isaret": ham[3] if len(ham) >= 4 else None,
        })
    return out


def _kelime_esles(kelime, zamanlar, tam_yalniz=False):
    hedef = _kelime_anahtari(kelime)
    if not hedef:
        return None
    adaylar = [z for z in zamanlar if not tam_yalniz or z.get("tam")]
    for z in adaylar:
        bulunan = _kelime_anahtari(z.get("kelime"))
        if bulunan == hedef:
            return z
    # Türkçe isim/fiil eklerini kabul et; çok kısa köklerde yanlış eşleşme yapma.
    for z in adaylar:
        bulunan = _kelime_anahtari(z.get("kelime"))
        if len(hedef) >= 4 and (bulunan.startswith(hedef) or hedef.startswith(bulunan)):
            return z
    return None


def sfx_anahtar_kelimesi(metin, efekt=""):
    """Efektin sözdeki hangi kelimeyle çakışacağını döndürür."""
    kel = _kelimeler(metin)
    if not kel:
        return ""
    duz = [_kelime_anahtari(k) for k in kel]
    e = _sade(efekt).replace(" ", "_")
    gruplar = {
        "animal_sound": ("hav", "miyav", "vak", "moo", "mee", "virak", "cir", "iha", "gidak", "kopek", "kedi", "ordek", "kurbaga", "tavsan", "sincap",
                         "boncuk", "karamel", "bulut", "minnos", "vakvak", "zipzip", "tonton"),
        "boing": ("zipla", "zipl", "hopla", "hoplar", "hopladi"),
        "applause": ("alkis", "cirp"),
        "clapping": ("alkis", "cirp"),
        "ding": ("dogru", "cevap", "evet", "aferin", "harika", "bravo"),
        "tik_tak": ("klik", "tik", "tok", "dokun"),
        "click": ("klik", "tik", "tok", "dokun"),
        "tick_tock": ("klik", "tik", "tok", "dokun"),
    }
    for grup in (e, SFX_ALIAS.get(e, e)):
        for i, k in enumerate(duz):
            if any(k.startswith(kok) for kok in gruplar.get(grup, ())):
                return kel[i]
    # Oyun efektlerinde eylemin kendi kelimesi, karakter/nesne adından önce
    # gelir. Böylece "Boncuk otur!" gibi bir satırda rastgele ilk isim seçilmez.
    if e in {"boing", "pop", "giggle"}:
        for i, k in enumerate(duz):
            if any(k.startswith(kok) for kok in ("zipla", "zipl", "hopla", "hoplar", "hopladi")):
                return kel[i]
    if e in {"applause", "clapping"}:
        for i, k in enumerate(duz):
            if any(k.startswith(kok) for kok in ("alkis", "cirp")):
                return kel[i]
    # Nesne/sayı/renk varsa onu seçin; yoksa anlamlı ilk kelimeye SFX bağlayın.
    try:
        from .sozler import kelime_nesnesi
        for i, k in enumerate(kel):
            if _kelime_anahtari(k) in _DUR_KELIMELERI:
                continue
            if kelime_nesnesi(k, {}):
                return kel[i]
    except Exception:
        pass
    for i, k in enumerate(duz):
        if k not in _DUR_KELIMELERI and k not in _SUREKLI_DUR_KELIMELERI:
            return kel[i]
    return kel[0]


def sfx_zaman_kaydi(metin, satir, efekt, varyant=0):
    """Bir beat için kelime zamanlı SFX olay kaydı üretir.

    Gerçek kelime timestamp'i yoksa ``tam_zamanli=false`` kalır; zaman satır
    başına düşse bile yeni QA bunu kabul etmez.
    """
    satir = satir if isinstance(satir, dict) else {}
    metin = str(metin or satir.get("metin") or satir.get("spoken_text") or "")
    kelime = sfx_anahtar_kelimesi(metin, efekt)
    zamanlar = kelime_zamanlari(satir)
    esles = _kelime_esles(kelime, zamanlar, tam_yalniz=True)
    satir_bas = _sayi(satir.get("bas"))
    return {
        "bas": esles["bas"] if esles else satir_bas,
        "efekt": SFX_ALIAS.get(str(efekt or ""), str(efekt or "pop")),
        "varyant": varyant,
        "kelime": kelime,
        "kelime_bas": esles["bas"] if esles else None,
        "kelime_son": esles["son"] if esles else None,
        "tam_zamanli": bool(esles),
        "kaynak": "whisper_word" if esles else "satir_basi",
    }


def sfx_zaman_hatalari(beatler, satirlar=None, olaylar=None, yeni_kurallar=None):
    """Zamanlı beat ve karıştırma olaylarında kelimeye tam zamanlı SFX denetler.

    ``yeni_kurallar`` bütün planın sürümüdür. Kısmi bayraklı kayıtlarda yalnız
    bayraklı beat'i değil, aynı planın bütün beat'lerini denetler.
    """
    hatalar = []
    beatler = list(beatler or [])
    if yeni_kurallar is None:
        yeni_kurallar = any(
            isinstance(bt, dict) and bool(bt.get("gelecek_kurallari") or bt.get("max_scene_repeat") or bt.get("sfx_kelime"))
            for bt in beatler
        )
    satirlar = [s for s in (satirlar or []) if isinstance(s, dict)]
    for i, bt in enumerate(beatler):
        if not isinstance(bt, dict):
            continue
        yeni = bool(yeni_kurallar or bt.get("gelecek_kurallari") or bt.get("max_scene_repeat") or bt.get("sfx_kelime"))
        efekt = str(bt.get("sfx") or "")
        if not efekt:
            if yeni:
                hatalar.append(f"kelime SFX beat {i}: efekt metadata'sı eksik")
            continue
        metin = str(bt.get("spoken_text") or bt.get("metin") or "")
        # Plan aşamasında gerçek ses satırı henüz yoktur; timestamp kapısı
        # zamanlı storyboardda çalıştırılır.
        if _sayi(bt.get("bas")) is None or _sayi(bt.get("son")) is None:
            continue
        adaylar = []
        for s in satirlar:
            if (not _ayni_indeks(s.get("bolum", bt.get("bolum")), bt.get("bolum"))
                    or not _ayni_indeks(s.get("satir", bt.get("satir")), bt.get("satir"))):
                continue
            # Eski global kayıtlarda sarki alanı olmayabilir; bu durumda
            # section/line tek başına yeterli değildir. Metin ve zamanla
            # eşleştiririz; yeni kayıtlarda sarki alanı kesin filtredir.
            if s.get("sarki") is not None and not _ayni_indeks(s.get("sarki"), bt.get("sarki")):
                continue
            if s.get("sarki") is None and _sade(s.get("metin") or s.get("spoken_text")) != _sade(metin):
                continue
            adaylar.append(s)
        if not adaylar:
            adaylar = [
                s for s in satirlar
                if _sade(s.get("metin") or s.get("spoken_text")) == _sade(metin)
                and (s.get("sarki") is None or _ayni_indeks(s.get("sarki"), bt.get("sarki")))
            ]
        satir = None
        if adaylar:
            beat_bas = _sayi(bt.get("bas")) or 0.0
            satir = min(adaylar, key=lambda s: abs((_sayi(s.get("bas")) or 0.0) - beat_bas))
        if satir is None:
            hatalar.append(f"kelime SFX beat {i}: gerçek ses satırı bulunamadı")
            continue
        beklenen_kelime = sfx_anahtar_kelimesi(metin, efekt)
        kelime = str(bt.get("sfx_kelime") or beklenen_kelime)
        if bt.get("sfx_kelime") and _kelime_anahtari(bt["sfx_kelime"]) != _kelime_anahtari(beklenen_kelime):
            hatalar.append(
                f"kelime SFX beat {i}: metadata kelimesi {bt['sfx_kelime']}, beklenen {beklenen_kelime}")
        esles = _kelime_esles(beklenen_kelime, kelime_zamanlari(satir), tam_yalniz=True)
        if not esles:
            hatalar.append(f"kelime SFX beat {i}: '{beklenen_kelime}' için gerçek kelime timestamp'i yok")
            continue
        kaydedilen = _sayi(bt.get("sfx_kelime_bas", bt.get("sfx_olay_bas", bt.get("sfx_bas"))))
        if kaydedilen is None and _sayi(bt.get("bas")) is not None:
            kaydedilen = _sayi(bt.get("bas"))
        if kaydedilen is not None and abs(kaydedilen - esles["bas"]) > SFX_ZAMAN_TOLERANSI:
            hatalar.append(
                f"kelime SFX beat {i}: efekt {kaydedilen:.3f} sn'de, '{kelime}' {esles['bas']:.3f} sn'de; tam zamanlı değil"
            )
        kelime_son = _sayi(bt.get("sfx_kelime_son"))
        if kelime_son is not None and abs(kelime_son - esles["son"]) > SFX_ZAMAN_TOLERANSI:
            hatalar.append(f"kelime SFX beat {i}: kelime bitişi gerçek timestamp ile eşleşmiyor")
        olay = bt.get("sfx_olay")
        if isinstance(olay, dict):
            if not olay.get("tam_zamanli"):
                hatalar.append(f"kelime SFX beat {i}: SFX olayında gerçek kelime kanıtı yok")
            if _kelime_anahtari(olay.get("kelime")) != _kelime_anahtari(beklenen_kelime):
                hatalar.append(f"kelime SFX beat {i}: SFX olayının kelimesi beklenen kelimeyle eşleşmiyor")
            for alan, hedef in (("bas", esles["bas"]), ("kelime_bas", esles["bas"]),
                                ("kelime_son", esles["son"])):
                deger = _sayi(olay.get(alan))
                if deger is not None and abs(deger - hedef) > SFX_ZAMAN_TOLERANSI:
                    hatalar.append(f"kelime SFX beat {i}: SFX olay {alan} gerçek kelime zamanından sapıyor")
    for i, olay in enumerate(olaylar or []):
        if not isinstance(olay, dict) or not olay.get("kelime"):
            continue  # etkileşim tik_tak/ding olayları ayrı zaman kuralına tabidir
        if not olay.get("tam_zamanli"):
            hatalar.append(f"kelime SFX olay {i}: gerçek kelime timestamp'i kanıtı yok")
            continue
        bas, kelime_bas = _sayi(olay.get("bas")), _sayi(olay.get("kelime_bas"))
        if bas is None or kelime_bas is None or abs(bas - kelime_bas) > SFX_ZAMAN_TOLERANSI:
            hatalar.append(f"kelime SFX olay {i}: efekt ve anahtar kelime zamanı aynı değil")
    return list(dict.fromkeys(hatalar))


def gelecek_kurallari_istendi(bolum):
    """Kaydedilmiş planda herhangi bir gelecek bayrağı var mı?

    Bayrak bölüm, şarkı veya alt bölüm düzeyinde kalmış olabilir. Böyle bir
    plan bütünü yeni sürüme yükseltilir; aksi halde aynı plan içinde farklı
    beat'ler farklı QA kurallarıyla denetlenebilir.
    """
    if not isinstance(bolum, dict):
        return False
    if bolum.get("gelecek_kurallari"):
        return True
    for q in bolum.get("sarkilar") or []:
        if not isinstance(q, dict):
            continue
        if q.get("gelecek_kurallari"):
            return True
        for x in q.get("bolumler") or []:
            if isinstance(x, dict) and x.get("gelecek_kurallari"):
                return True
    return False


def gelecek_bayragi(bolum):
    """Yeni üretim bayrağını ve kalıcı sınırları bölüm kaydına işler (idempotent)."""
    if not isinstance(bolum, dict):
        return bolum
    bolum["gelecek_kurallari"] = True
    bolum["video_kurallari_surumu"] = VIDEO_KURALLARI_SURUM
    bolum["kanca_son_sn"] = KANCA_SON_SN
    bolum["max_scene_repeat"] = MAX_SCENE_REPEAT
    bolum["max_scene_total"] = MAX_SCENE_TOTAL
    bolum["sfx_zaman_toleransi"] = SFX_ZAMAN_TOLERANSI
    if not str(bolum.get("kanca") or "").strip():
        bolum["kanca"] = kanca_metni(bolum)
    bolum["sfx_etiketleri"] = sfx_etiketleri(bolum)
    bolum["karakter_adlari"] = dict(KARAKTER_AD_KILIDI)
    from .sozler import anahtar_kelime_telaffuzlari

    telaffuz = anahtar_kelime_telaffuzlari(bolum)
    bolum["anahtar_kelime_telaffuz"] = telaffuz
    for q in bolum.get("sarkilar") or []:
        q["gelecek_kurallari"] = True
        q["video_kurallari_surumu"] = VIDEO_KURALLARI_SURUM
        q["max_scene_repeat"] = MAX_SCENE_REPEAT
        q["max_scene_total"] = MAX_SCENE_TOTAL
        q["anahtar_kelime_telaffuz"] = dict(telaffuz)
        for x in q.get("bolumler") or []:
            x["gelecek_kurallari"] = True
            x["video_kurallari_surumu"] = VIDEO_KURALLARI_SURUM
    return bolum


# Okunabilir İngilizce alias'lar; mevcut Turkish API korunur.
sahne_repeat_hatalari = sahne_tekrar_hatalari
sfx_zaman_kontrolu = sfx_zaman_hatalari
