"""Luniş videosu için değişmez 7 kalıcı kalite kuralı (Q1–Q7).

Bu modül senaryo/beat JSON'unu üretimden önce denetler. Render koduna bağımlı
değildir; böylece doğrudan Python'dan da kullanılabilir::

    from robot.kalite_kurallari import kalite_raporu, on_render_kontrol
    rapor = kalite_raporu(storyboard_json, bolum_plan)
    on_render_kontrol(bolum_plan, storyboard_json, satirlar)

Her kuralın insan tarafından okunur sözleşmesi kök ``QUALITY_RULES.md`` dosyasıdır.
"""
from __future__ import annotations

import copy
import json
import math
import re
import unicodedata
from pathlib import Path
from typing import Iterable

from .etkilesim import soru_suresi as _soru_suresi

# Q1 — 1920x1080 karenin merkez %80'i. Kamera ölçeği en fazla 1.05 olabilir.
FRAME_WIDTH, FRAME_HEIGHT = 1920, 1080
SAFE_ZONE_PX = (192, 108, 1728, 972)  # sol, üst, sağ, alt
MAX_ZOOM = 1.05
MIN_ZOOM = 1.00
MAX_ARM_REACH = 126.0  # 66+60 px sabit kol segmentlerinin doğal erişimi
QUESTION_PAUSE = 2.5
QUESTION_MARK_POS = (960, 175)
POPUP_POSITIONS = ((300, 110), (1620, 110))
POPUP_WIDTH, POPUP_HEIGHT = 340, 120
ALLOWED_CAMERAS = {
    "wide shot", "close-up", "pan left", "pan right", "zoom in", "zoom out", "low angle",
}

# Q5 — Gündüz/eğitici temalarda bu arka planlar seçilemez.
GUNDUZ_YASAK = {
    "gece", "gece kampi", "kamp", "camdir", "cadir", "karanlik", "karanlik ortam",
    "uzay", "lamba", "night", "dark", "tent", "camp",
}
GUNDUZ_GUVENLI_YEDEK = ("sinif", "oda", "bahce", "park", "cayir", "piknik", "oyuncak", "mutfak")

# Açıkça gece/karanlık/uzay teması olan konular bu filtreden muaf tutulur.
# Diğer bütün çocuk/eğitici konular varsayılan olarak gündüz havuzuna alınır;
# böylece yeni bir konunun gece sahnesini gizlice seçmesi engellenir.
GECE_KONULARI = (
    "uyku", "uyumak", "gece", "karanlik", "golge", "uzay", "kamp", "aksam",
    "yildiz", "yildizlar", "ay isigi", "ay", "noel", "disko",
)
GUNDUZ_KELIMELER = (
    "geri donusum", "donusum", "temiz", "doga", "park", "bahce", "sokak", "cevre",
    "agac", "cicek", "gunduz", "gunes", "okul", "sinif", "ev", "renk", "boya",
    "karis", "sayi", "sekil", "hayvan", "ciftlik", "meyve", "sebze", "tohum",
    "dinozor", "araba", "trafik", "banyo", "dis", "el yikama", "oyuncak", "kitap",
)


class KaliteKuraliHatasi(RuntimeError):
    """Render başlamadan önce ihlal yakalanırsa üretimi durduran istisna."""


def _sade_metin(deger) -> str:
    """Türkçe harfleri düzleştirir ama kelime aralarındaki boşlukları korur."""
    s = str(deger or "").replace("I", "ı").replace("İ", "i").lower()
    s = s.translate(str.maketrans("ığüşöçâîû", "igusocaiu"))
    s = unicodedata.normalize("NFKD", s)
    # Türkçede ``İ`` bazı metinlerde ``i`` + combining dot olarak da
    # bulunabilir. Birleştirici işareti kelime ayıracı değil, harf işaretidir;
    # aksi halde ``i̇nek`` ile ``İnek`` farklı iki kelime gibi karşılaştırılır.
    s = re.sub(r"[\u0300-\u036f]", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _ifade_var(metin, ifade) -> bool:
    """Normalize edilmiş tam kelime/ifade eşleşmesi; alt dize yanılgısını önler."""
    ham = _sade_metin(metin)
    anahtar = _sade_metin(ifade)
    return bool(anahtar and re.search(rf"(?<![a-z0-9]){re.escape(anahtar)}(?![a-z0-9])", ham))


def _metin(bolum) -> str:
    if not isinstance(bolum, dict):
        return ""
    return " ".join(str(bolum.get(k) or "") for k in ("konu", "baslik", "baslik_youtube", "kategori", "kimlik"))


def gunduz_tema(bolum) -> bool:
    """Q5 tema kararını verir; açık gece/karanlık/uzay konuları muaftır."""
    ham = _sade_metin(_metin(bolum))
    if not ham:
        return True       # bilinmeyen tema için güvenli varsayılan: gündüz havuzu
    acik_gece = any(_ifade_var(ham, k) for k in ("gece", "karanlik", "uyku", "uzay"))
    if not acik_gece and any(_ifade_var(ham, k) for k in GUNDUZ_KELIMELER):
        # "Doğa Kampı" gibi gündüz/eğitici konularda kamp sözcüğü tek başına
        # gece teması değildir; arka plan yine aynı Q5 filtresinden geçer.
        return True
    if any(_ifade_var(ham, k) for k in GECE_KONULARI):
        return False
    # Yeni eğitici konular için güvenli varsayılan gündüzdür.
    return True


# --- Q5b: mevsim / bağlam kilidi -------------------------------------------
# Kış (kar, yılbaşı, Noel) temasında video baştan sona kış olmalıdır: yaz
# bahçesi, plaj, güneşli çayır, sağanak yağmur/şemsiye arka planları ve yaz
# nesneleri (plaj topu, şemsiye, dondurma) seçilemez. Kilit bölüm düzeyinde
# çalışır; tek bir satırın sözünde "güneş" geçse bile sahne kışta kalır.
MEVSIM_ANAHTAR = {
    "kis": ("kis", "kar", "kartopu", "kardan adam", "kardanadam", "yilbasi",
            "yeni yil", "noel", "kizak", "snow", "winter", "christmas", "mutlu yillar"),
}
# Çok mevsimli konular (dört mevsim, mevsimler) kilitlenmez: içinde kış geçse de
# yaz/ilkbahar sahneleri o bölümün konusudur.
MEVSIM_DISLA = ("mevsim", "dort mevsim", "ilkbahar", "sonbahar", "yaz mevsim")
MEVSIM_YASAK_SAHNE = {
    "kis": ("yaz", "gunes", "summer", "spring", "bahce", "cicek", "cayir", "piknik", "park",
            "deniz", "plaj", "sahil", "gokkusagi", "cilek", "rainy", "yagmur",
            "yagis", "semsiye", "autumn", "sonbahar", "pazar", "sera"),
}
MEVSIM_YASAK_NESNE = {
    "kis": ("gunes", "semsiye", "dondurma", "elma", "cicek", "gokkusagi", "balon",
            "top", "deniz", "yagmur", "cayir"),
}
# Kış temasında "top" plaj topu değil kar topudur; yerine geçen nesne.
MEVSIM_NESNE_DEGIS = {"kis": {"top": "kartopu"}}
# Satır sözünden bağlam sahnesi: gece gökyüzü ve kızak tepesi.
BAGLAM_SAHNE = (
    # gece gökyüzü: genel gece sahnesi varsa o, yoksa yılbaşı gökyüzü
    (("havai", "fisek", "yildiz", "ay", "gece"),
     ("gece", "yilbasi_gokyuzu", "uzay", "winter_snow", "kis", "karli_orman", "disko")),
    (("kizak", "kizagi", "kizag", "kayalim", "kayar", "tepeden", "tepe", "yokus", "kaydirak"),
     ("karli_orman", "kis", "winter_snow", "yilbasi", "cayir")),
    (("kardan", "kardanadam", "kartopu", "karli", "yuvarla", "yuvarlayalim", "dizelim",
      "kaydiralim"),
     ("karli_orman", "winter_snow", "kis")),
    (("susleyelim", "susle", "susledik", "atolye", "hediye", "kurdele", "paket"),
     ("noel_atolyesi", "yilbasi")),
)


def _mevsim_metni(bolum) -> str:
    if isinstance(bolum, dict):
        ham = " ".join(str(bolum.get(k) or "") for k in
                       ("konu", "baslik", "baslik_youtube", "kategori", "kimlik", "aciklama", "kazanim"))
    else:
        ham = str(bolum or "")
    return _sade_metin(ham)


def mevsim_tema(bolum) -> str:
    """Bölümün mevsim kilidi: ``"kis"`` ya da ``""`` (kilit yok)."""
    ham = _mevsim_metni(bolum)
    if not ham or any(_ifade_var(ham, k) for k in MEVSIM_DISLA):
        return ""
    for ad, anahtarlar in MEVSIM_ANAHTAR.items():
        if any(_ifade_var(ham, k) for k in anahtarlar):
            return ad
    return ""


def sahne_mevsime_uygun(bolum, sahne) -> bool:
    """Q5b: kış kilidinde yaz/yağmur/plaj sahneleri seçilemez."""
    mevsim = mevsim_tema(bolum)
    if not mevsim:
        return True
    return not any(_ifade_var(sahne, yasak) for yasak in MEVSIM_YASAK_SAHNE.get(mevsim, ()))


def nesne_mevsime_uygun(bolum, nesne) -> bool:
    """Q5b: kış kilidinde yaz nesnesi (şemsiye, dondurma, plaj topu) çizilmez."""
    mevsim = mevsim_tema(bolum)
    if not mevsim:
        return True
    ad = str(nesne or "").strip()
    if not ad:
        return True
    return not any(_ifade_var(ad, yasak) for yasak in MEVSIM_YASAK_NESNE.get(mevsim, ()))


def mevsim_nesnesi(bolum, nesne):
    """Kışta ``top`` -> ``kartopu`` gibi mevsimsel nesne karşılığını verir."""
    mevsim = mevsim_tema(bolum)
    if not mevsim:
        return nesne
    ad = str(nesne or "").strip()
    return MEVSIM_NESNE_DEGIS.get(mevsim, {}).get(ad, nesne)


def _kok_var(metin, kokler) -> bool:
    """Kelime kökü eşleşmesi — yalnız uzun köklerde önek, kısa kelimelerde tam eşleşme.

    Önek eşleşmesi "kızağımız/kızağı", "kayalım", "yıldızlar" gibi çekimleri
    yakalar. Kısa kelimelerde ise yanlış eşleşme üretir ("kar" → "karamel",
    "karıştır"; "gece" → "geçelim"; "ay" → "ayı"), bu yüzden 5 harften kısa
    anahtarlar yalnız tam kelime olarak eşleşir.
    """
    kelimeler = _sade_metin(metin).split()
    for kok in kokler:
        k = _sade_metin(kok)
        if not k:
            continue
        if k in kelimeler or (len(k) >= 5 and any(w.startswith(k) for w in kelimeler)):
            return True
    return False


def baglam_adaylari(metin) -> tuple:
    """Sözün bağlamına uyan sahne adayları, tercih sırasıyla (yoksa boş)."""
    for anahtarlar, adaylar in BAGLAM_SAHNE:
        if _kok_var(metin, anahtarlar):
            return tuple(adaylar)
    return ()


def baglam_sahnesi(metin, havuz: Iterable[str] = (), haric: Iterable[str] = ()) -> str:
    """Satır sözünden bağlam sahnesi: yıldız/havai fişek -> gece gökyüzü, kızak -> karlı tepe.

    Havuzda uygun aday varsa onu döndürür; hiçbiri yoksa boş dize (sahne korunur).
    """
    havuz = [str(s) for s in (havuz or []) if s]
    haric = {str(s) for s in (haric or ()) if s}
    adaylar = [a for a in baglam_adaylari(metin) if a not in haric]
    if not adaylar:
        return ""
    for aday in adaylar:
        if aday in havuz:
            return aday
    for aday in adaylar:
        for s in havuz:
            if _ifade_var(s, aday):
                return s
    if not havuz:
        return adaylar[0]              # havuz verilmedi: beklenen sahne adı
    return ""


# Konu/mekan kilidi: konu araç/trafik ise yalnız yol ve araç sahneleri kullanılır.
# (Banyo, mutfak, pazar, kütüphane, çayır gibi mekânlar bu konuda tamamen yasak.)
MEKAN_KILITLERI = (
    (("emniyet kemeri", "kemer", "trafik", "araba", "arac", "otopark", "kavsak",
      "yaya gecidi", "ehliyet", "trafik isigi"),
     ("araba", "otopark", "yol", "trafik", "kavsak", "yaya", "sehir")),
)


def _kelimeler(metin):
    return re.findall(r"[a-z0-9]+", _sade_metin(metin))


def mekan_havuzu(bolum):
    """Konu tipine göre izinli sahne kümesi; kilit yoksa boş demet.

    Kilit, sahne seçiminin tek kaynağıdır: ``sahne_temaya_uygun`` üzerinden
    havuz filtresi, storyboard ve kalite kapıları aynı kuralı görür.
    """
    kel = _kelimeler(" ".join(str((bolum or {}).get(k) or "") for k in ("konu", "baslik", "kimlik", "kategori")))
    for anahtarlar, sahneler in MEKAN_KILITLERI:
        if any(any(w.startswith(a) for a in anahtarlar) for w in kel):
            return tuple(sahneler)
    return ()


def sahne_temaya_uygun(bolum, sahne) -> bool:
    """Q5 (gündüz/gece) + Q5b (mevsim) + mekân kilidi birlikte uygulanır."""
    if gunduz_tema(bolum) and any(_ifade_var(sahne, yasak) for yasak in GUNDUZ_YASAK):
        return False
    kilit = mekan_havuzu(bolum)
    if kilit and sahne not in kilit:
        return False
    return sahne_mevsime_uygun(bolum, sahne)


def temaya_gore_havuz(bolum, havuz: Iterable[str]) -> list[str]:
    """Q5/Q5b'ye göre tema havuzunu filtreler; boş kalırsa güvenli yedek kullanır."""
    kaynak = list(dict.fromkeys(str(s) for s in (havuz or []) if s))
    temiz = [s for s in kaynak if sahne_temaya_uygun(bolum, s)]
    if temiz:
        return temiz
    if not gunduz_tema(bolum):
        return kaynak
    return [s for s in GUNDUZ_GUVENLI_YEDEK if sahne_temaya_uygun(bolum, s)]


def _normal(metin) -> str:
    return _sade_metin(metin)


def _bag_deger_esit(a, b) -> bool:
    if a is None or b is None:
        return True
    if isinstance(a, (list, tuple)) or isinstance(b, (list, tuple)):
        if not isinstance(a, (list, tuple)) or not isinstance(b, (list, tuple)) or len(a) != len(b):
            return False
        return all(_bag_deger_esit(x, y) for x, y in zip(a, b))
    return _normal(a) == _normal(b)


def popup_rect(pos):
    """Popup'ın çerçevedeki tam bounding box'ını verir: (x0,y0,x1,y1)."""
    x, y = (float(v) for v in pos)
    return (x - POPUP_WIDTH / 2, y - POPUP_HEIGHT / 2,
            x + POPUP_WIDTH / 2, y + POPUP_HEIGHT / 2)


def popup_yuz_cakisimi(pos, yuz_bolgeleri) -> bool:
    """Popup kutusu ile karakter yüz/göz bölgeleri kesişiyor mu?"""
    px0, py0, px1, py1 = popup_rect(pos)
    for bolge in yuz_bolgeleri or []:
        try:
            x0, y0, x1, y1 = (float(v) for v in bolge)
        except (TypeError, ValueError):
            continue
        if max(px0, x0) < min(px1, x1) and max(py0, y0) < min(py1, y1):
            return True
    return False


def _kelimeler(metin) -> list[str]:
    return _normal(metin).split() if _normal(metin) else []


def _renk_sozleri(metin) -> list[str]:
    # RENK_SOZ tek renk kaynağıdır; import yerel tutulur (klip → kalite döngüsü yok).
    from .klip import RENK_SOZ

    kel = set(_kelimeler(metin))
    return [r for r in RENK_SOZ if _normal(r) in kel]


def _sayi_sozleri(metin, nesneler=None) -> list[str]:
    from .sozler import kelimeler as soz_kelimeler, sayi_oku

    words = soz_kelimeler(str(metin or ""))
    out = []
    for j, word in enumerate(words):
        ham = word.strip(".,!?;:'’\"")
        if ham.isdigit() and 1 <= int(ham) <= 10:
            out.append(ham)
            continue
        parsed = sayi_oku(words, j, nesneler or {})
        if parsed:
            out.append(str(parsed[0]))
    return list(dict.fromkeys(out))


def _recycling_bagla(metin, oyun="", popup_label=""):
    """Geri dönüşüm bağını metin, oyun ve ``RECYCLING_MAP`` ile kilitler.

    Yalnızca konudan söz etmek (ör. "geri dönüşümü öğreniyoruz") bir atık
    seçimi değildir. Gerçek bir atık/kutu etkileşiminde ise metindeki atık,
    metindeki renk ve açık oyun kaydı çelişirse uydurma bir eşleşme yapılmaz;
    açık hata döner. Genel soru ("hangi kutuya gider?") rastgele atık seçmez.
    """
    from .oyun_gunluk import (RECYCLING_MAP, recycling_anahtar,
                              recycling_metin_anahtarlari, recycling_renk_anahtarlari)
    from .klip import RENK_SOZ
    from .sozler import kelimeler as soz_kelimeler

    metin = str(metin or "")
    normal = _normal(metin)
    kel = _kelimeler(metin)
    kaynak_kelimeler = soz_kelimeler(metin)
    oyun_ad = _normal(str(oyun or "").split(":", 1)[0])
    oyun_keys = []
    if ":" in str(oyun or ""):
        oyun_keys = [recycling_anahtar(x.strip()) for x in str(oyun).split(":", 1)[1].replace(",", "+").split("+")]
        oyun_keys = [x for x in oyun_keys if x in RECYCLING_MAP]

    # Atık ve hedef renk ayrı okunur. Malzeme+nitelik çiftleri tek kayıt
    # üretir; tek tek kelimelere bölmek ``cam şişe``yi cam+plastik yapmaz.
    metin_keys = recycling_metin_anahtarlari(kaynak_kelimeler)
    metin_renk_keys = recycling_renk_anahtarlari(kaynak_kelimeler)
    renkler = [r for r in RENK_SOZ if any(_normal(r) == k for k in kel)]
    for r in RENK_SOZ:
        if recycling_anahtar(r) in metin_renk_keys and r not in renkler:
            renkler.append(r)

    # "Kutuyu getir" tek başına geri dönüşüm bağlamı değildir: oyuncak kutusu,
    # raf ya da sepet de aynı kelimeyi kullanır. Geri dönüşüm bağlamı ya geri
    # dönüşüm oyunundan ya da açık bir geri dönüşüm/atık sözünden gelir.
    hedef_sozu = any(_ifade_var(normal, x) for x in ("geri donusum", "donusum", "atik", "cop"))
    # Atık kelimesi tek başına geri dönüşüm değildir: ``şişe süt`` veya
    # ``camdan`` gibi cümleler ilgisiz nesne/eylem sahnesidir. Açık oyun ya
    # da kutuya/atığa/geri dönüşüme ilişkin bir bağlam gerekir.
    baglam = oyun_ad == "geridonusumyap" or hedef_sozu
    if not baglam:
        return None

    # Genel soru, henüz atık bilinmiyorsa bağsız kalabilir; render sırasında
    # geri dönüşüm oyunu da rastgele bir atık seçmeyecektir.
    if not metin_keys and not oyun_keys and not renkler and "?" in metin:
        return None

    keys = list(dict.fromkeys([*metin_keys, *oyun_keys]))
    if not keys and renkler:
        # Sarı/mavi/yeşil cevap satırları da kanonik atığı verir; diğer
        # renkler geri dönüşüm hedefi olamaz.
        renk_keys = []
        for r in renkler:
            key = recycling_anahtar(r)
            if key in RECYCLING_MAP:
                renk_keys.append(key)
        keys = list(dict.fromkeys(renk_keys))
    if not keys and not renkler:
        # Bağlanacak atık/renk yok: beat nötrdür. Render tarafı da
        # (``oyun_gunluk.geridonusumyap``) atık seçmeden üç atığı/üç kutuyu
        # nötr çizer; rastgele atık seçilmez. Bu yüzden "kutuya at" gibi bir
        # eylem sözü tek başına çelişki değildir.
        return None
    if len(keys) != 1:
        if not keys and "?" in metin:
            return None
        if not oyun_keys:
            # Satır birden çok atığı birlikte anıyorsa (ör. "Cam ve kâğıt
            # yerinde") ve açık oyun kaydı tek bir atık istemiyorsa beat
            # nötrdür: tek bir atık uydurulmaz, üçü de yerinde çizilir.
            return None
        return {"kind": "recycling", "error": "tek atık/kutu kaydı belirsiz veya metin/oyun çelişiyor"}

    anahtar = keys[0]
    kayit = RECYCLING_MAP[anahtar]
    beklenen_renk = _normal(kayit["renk"])
    # Metinde açıkça başka bir hedef rengi varsa bunu görmezden gelmeyin.
    for r in renkler:
        if _normal(r) != beklenen_renk:
            return {"kind": "recycling", "error": f"metindeki '{r}' rengi RECYCLING_MAP hedefi '{kayit['renk']}' ile çelişiyor"}
    return {
        "kind": "recycling", "object_key": anahtar, "target_key": kayit["kutu"],
        "color": kayit["renk"].lower(), "popup_label": kayit["renk"].lower(),
        "target_color": kayit["renk_hex"], "target_x": kayit["kutu_x"],
        "target_y": kayit.get("hedef_y", 670), "motion_source": "RECYCLING_MAP",
    }


def kavram_bagla(metin, oyun="", popup_label="", nesneler=None) -> dict:
    """Nesne/renk/sayı/hayvan için kanonik, tek kaynaklı bağ kaydı üretir.

    Bir cümlede birden çok nesne olabilir. Bu bir belirsizlik değil, tek bir
    ``object_key`` seçilmediği anlamına gelir: bütün kayıtlar ``object_keys``
    içinde tutulur, popup veya açık oyun kaydındaki nesne ``object_key`` olur.
    Böylece çok nesneli sahne rastgele bir nesneye indirilmeden, her nesne
    metin/oyun kaynağıyla birlikte denetlenebilir. Geri dönüşümde
    ``RECYCLING_MAP`` otoritedir.
    """
    metin = str(metin or "")
    geri = _recycling_bagla(metin, oyun, popup_label)
    if geri is not None:
        return geri

    from .cizim import KARAKTERLER, NESNELER
    from .klip import RENK_SOZ
    from .sozler import (karakter_adi, firca_koku, kanonik_nesne_listesi,
                         kelime_nesnesi, kelimeler as soz_kelimeler)
    nesneler = nesneler or {}
    renkler = _renk_sozleri(metin)
    # Açık oyun suffix'indeki ``renk_yesil`` gibi kayıt, metinde yalnızca
    # soyut "renk" sözü varsa renk öğesinin tek kaynağıdır. Metindeki açık
    # renk sözü her zaman önceliklidir; suffix'ten rastgele renk uydurulmaz.
    oyun_renkler = []
    if ":" in str(oyun or ""):
        for parça in str(oyun).split(":", 1)[1].replace(",", "+").split("+"):
            parça = parça.strip()
            if not parça.startswith("renk_"):
                continue
            renk_ada = parça[5:]
            renk = next((r for r in RENK_SOZ if _normal(r) == _normal(renk_ada)), None)
            if renk and renk not in oyun_renkler:
                oyun_renkler.append(renk)
    if not renkler and oyun_renkler and any(_ifade_var(_normal(metin), x) for x in ("renk", "renkler")):
        renkler = list(oyun_renkler)
    sayilar = _sayi_sozleri(metin, nesneler)
    normal = _normal(metin)
    popup_label = str(popup_label or "").strip()

    # Metindeki nesneler; renk rozetleri ve karakterin özel adı nesne listesine
    # karışmaz. ``Sincap`` tür/karakter adı aynıysa hayvan kaydı korunur.
    nesne_kayitlari = []
    for kelime in soz_kelimeler(metin):
        nesne = kelime_nesnesi(kelime, nesneler)
        karakter = karakter_adi(kelime)
        if karakter:
            tur = KARAKTERLER.get(karakter, {}).get("tur")
            beklenen = f"bas_{tur}" if tur else None
            if nesne != beklenen:
                continue
        if not nesne or nesne.startswith("renk_"):
            continue
        # Aynı nesnenin farklı yüzey biçimleri (yağmurda/şemsiye) korunur;
        # popup açık kelimeyi seçerse kanonik kayıt onu referans alır.
        nesne_kayitlari.append((kelime, nesne))

    # Açık oyun kaydındaki nesneler de kanonik listenin parçasıdır. Böylece
    # "gor:sepet" gibi bir oyun, metinde renk köküne benzeyen bir sözcükle
    # birbirinden bağımsız bir nesne üretmez.
    oyun_kayitlari = []
    if ":" in str(oyun or ""):
        for parça in str(oyun).split(":", 1)[1].replace(",", "+").split("+"):
            parça = parça.strip()
            if not parça:
                continue
            nesne = parça if parça in NESNELER else kelime_nesnesi(parça, nesneler)
            if nesne and not nesne.startswith("renk_") and nesne not in oyun_kayitlari:
                oyun_kayitlari.append(nesne)

    def fircasi_koku(key):
        """Ortak sözlükteki fırça kök/renk ayrıştırıcısını kullanır."""
        return firca_koku(key)

    def fircasi_varanti(key):
        """Metindeki temel fırçayı açık oyundaki renkli varyantla birleştirir.

        ``disfircasi`` ve ``disfircasi_pembe`` iki farklı nesne değildir;
        ``object_keys`` içinde ikisini birden tutmak popup/oyun bağını
        belirsizleştirir. Varyant varsa temel kayıt düşürülür.
        """
        if not key:
            return None
        kök, renk = fircasi_koku(key)
        if not kök:
            return key if key in oyun_kayitlari else None
        if key in oyun_kayitlari or renk:
            return key
        adaylar = [k for k in oyun_kayitlari if fircasi_koku(k)[0] == kök and k != kök]
        return adaylar[0] if adaylar else None

    def kanonik_nesne_keys(keys):
        """Plan ve quality_binding için aynı kanonik listeyi kullanır."""
        return kanonik_nesne_listesi(keys)

    popup_nesne = kelime_nesnesi(popup_label, nesneler) if popup_label else None
    popup_nesne_gecerli = bool(popup_nesne and not popup_nesne.startswith("renk_"))
    secili = None
    if popup_nesne_gecerli:
        # Önce açık popup kelimesinin kendi kaydı, sonra aynı nesnenin diğer
        # yüzey biçimleri; böylece "yağmurda şemsiye" -> "şemsiye" seçilir.
        secili = next((r for r in nesne_kayitlari if _normal(r[0]) == _normal(popup_label)), None)
        if secili is None:
            secili = next((r for r in nesne_kayitlari if r[1] == popup_nesne), None)
        if secili is None and not any(r[1] == popup_nesne for r in oyun_kayitlari):
            return {"error": "popup etiketi metindeki/oyundaki doğrulanabilir bir nesne ile eşleşmiyor"}
        if secili is None:
            secili = (popup_label, popup_nesne)

    # Popup bir nesne değilse (renk/sayı), nesne seçimi metin sırasına veya
    # açık oyun kaydına göre deterministik yapılır; rastgele seçim yoktur.
    if secili is None:
        secili = next((r for r in nesne_kayitlari if oyun_kayitlari and r[1] == oyun_kayitlari[0]), None)
        if secili is None and nesne_kayitlari:
            secili = nesne_kayitlari[0]
        elif secili is None and oyun_kayitlari:
            secili = ("", oyun_kayitlari[0])

    if secili is not None:
        varyant = fircasi_varanti(secili[1])
        if varyant and varyant != secili[1]:
            secili = (secili[0], varyant)
        # Metindeki temel fırça ile oyundaki renkli varyant birlikte geldiyse
        # seçili kaydı da aynı kanonik varyanta taşı.
        kök, renk = fircasi_koku(secili[1])
        if kök:
            varyantlar = [k for k in [*oyun_kayitlari, *[r[1] for r in nesne_kayitlari]]
                          if fircasi_koku(k)[0] == kök and k != kök]
            if varyantlar and not renk:
                secili = (secili[0], varyantlar[0])

    tum_kayitlar = [(r[1], r[0]) for r in nesne_kayitlari] + [(k, "") for k in oyun_kayitlari]
    kanonik_keys = kanonik_nesne_keys([key for key, _ in tum_kayitlar])
    object_keys = []
    if secili is not None:
        object_keys.append(secili[1])
    for key in kanonik_keys:
        if key not in object_keys:
            object_keys.append(key)
    nesne_key = secili[1] if secili is not None else None

    if renkler and ("oldu" in normal or "karis" in normal):
        renk = renkler[-1]
    elif renkler:
        renk = renkler[0]
    else:
        renk = None
    if renk:
        from .klip import RENK_SOZ
        out = {"kind": "color", "concept_key": renk, "popup_label": renk, "color": RENK_SOZ[renk]}
        if object_keys:
            out["object_key"] = nesne_key
            out["object_keys"] = object_keys
        return out
    if sayilar:
        out = {"kind": "number", "concept_key": sayilar[0], "popup_label": sayilar[0]}
        if object_keys:
            out["object_key"] = nesne_key
            out["object_keys"] = object_keys
        return out
    if secili is not None:
        kelime, nesne = secili
        hayvan = nesne.startswith("bas_")
        out = {"kind": "animal" if hayvan else "object", "concept_key": nesne,
               "object_key": nesne, "popup_label": kelime.strip(".,!?;:\\\"'")}
        if object_keys:
            out["object_keys"] = object_keys
        return out
    if popup_label:
        return {"error": "popup etiketi metindeki doğrulanabilir bir nesne/renk/sayı ile eşleşmiyor"}
    return {}


def _beat_listesi(veri):
    """Bölüm planı, zamanlı storyboard listesi veya son.json benzeri dict kabul eder."""
    if isinstance(veri, list):
        return [x for x in veri if isinstance(x, dict)], {}
    if not isinstance(veri, dict):
        return [], {}
    if isinstance(veri.get("storyboard"), list):
        return [x for x in veri["storyboard"] if isinstance(x, dict)], veri
    if isinstance(veri.get("sarkilar"), list):
        return [bt for q in veri["sarkilar"] for x in q.get("bolumler") or [] for bt in x.get("beatler") or []], veri
    return [], veri


def _numara(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def beat_hatalari(bt: dict, bolum: dict | None = None, sira: int = 0) -> list[str]:
    """Tek beat'in Q1–Q7 statik denetimi; açık metin hata listesi döner."""
    bolum = bolum or {}
    hatalar = []
    ad = f"beat {sira} ({bt.get('spoken_text') or bt.get('metin') or 'metinsiz'})"
    metin = str(bt.get("spoken_text") or bt.get("metin") or "")
    bg = str(bt.get("background") or "")
    kamera = str(bt.get("camera_angle") or "")

    # Q1 — kamera ve güvenli alan.
    if kamera and kamera not in ALLOWED_CAMERAS:
        hatalar.append(f"Q1 {ad}: bilinmeyen kamera '{kamera}'")
    for alan in ("zoom", "camera_zoom", "scale", "z0", "z1"):
        deger = _numara(bt.get(alan))
        if deger is not None and not (MIN_ZOOM - 1e-6 <= deger <= MAX_ZOOM + 1e-6):
            hatalar.append(f"Q1 {ad}: {alan}={deger}, kamera bandı {MIN_ZOOM}–{MAX_ZOOM} dışında")
    if bt.get("crop") or bt.get("fixed_crop"):
        hatalar.append(f"Q1 {ad}: sabit crop yasak")
    if bt.get("safe_zone") != "center_80":
        hatalar.append(f"Q1 {ad}: safe_zone=center_80 metadata'sı zorunlu")
    # Üreticiler karakter bounding box'ını da kayıt altına alabilir; bu alan
    # varsa merkez %80 güvenli bölgeden taşması doğrudan reddedilir.
    for alan in ("character_bounds", "character_box"):
        sinir = bt.get(alan)
        if sinir is None:
            continue
        try:
            if len(sinir) != 4:
                raise ValueError
            x0, y0, x1, y1 = (float(v) for v in sinir)
            sx0, sy0, sx1, sy1 = SAFE_ZONE_PX
            if x0 < sx0 or y0 < sy0 or x1 > sx1 or y1 > sy1 or x1 <= x0 or y1 <= y0:
                hatalar.append(f"Q1 {ad}: {alan} merkez %80 safe zone dışına taşıyor")
        except (TypeError, ValueError):
            hatalar.append(f"Q1 {ad}: {alan} dört sayısal koordinat olmalı")

    # Q2/Q3/Q4 — popup ve soru satırı.
    etiket = str(bt.get("popup_label") or "").strip()
    tur = str(bt.get("popup_tur") or "").strip()
    soru = "?" in metin
    if soru and etiket:
        hatalar.append(f"Q3/Q4 {ad}: soru satırında popup_label olmamalı")
    if etiket:
        if len(etiket.split()) > 1:
            hatalar.append(f"Q4 {ad}: rozet etiketi çok kelimeli '{etiket}'")
        if tur not in {"renk", "sayi", "nesne"}:
            hatalar.append(f"Q4 {ad}: geçersiz popup_tur '{tur}'")
        if bt.get("popup_zone") not in (None, "top", "top_left", "top_right"):
            hatalar.append(f"Q4 {ad}: popup yüz/göz alanına yerleşmiş")
        if bt.get("question_wait") and etiket:
            hatalar.append(f"Q4 {ad}: soru bekleme penceresinde popup bulunamaz")
        if bt.get("popup_pos") is not None:
            pos = bt.get("popup_pos")
            if not isinstance(pos, (list, tuple)) or len(pos) != 2:
                hatalar.append(f"Q4 {ad}: popup_pos geçersiz")
            else:
                try:
                    px, py = (float(v) for v in pos)
                    if not any(abs(px - x) < 0.01 and abs(py - y) < 0.01 for x, y in POPUP_POSITIONS):
                        hatalar.append(f"Q4 {ad}: popup_pos kanonik üst köşe pozisyonu değil")
                    x0, y0, x1, y1 = popup_rect(pos)
                    if x0 < 0 or y0 < 0 or x1 > FRAME_WIDTH or y1 > FRAME_HEIGHT:
                        hatalar.append(f"Q4 {ad}: popup çerçeve dışına taşıyor")
                    if popup_yuz_cakisimi(pos, bt.get("character_face_zones") or []):
                        hatalar.append(f"Q4 {ad}: popup karakter yüz/göz bölgesini kapatıyor")
                except (TypeError, ValueError):
                    hatalar.append(f"Q4 {ad}: popup_pos iki sayısal koordinat olmalı")

    try:
        # Kaynak her zaman metin/oyun kayıtından yeniden üretilir. Beat'teki
        # quality_binding bir kanıt olarak karşılaştırılır, otorite olarak
        # kabul edilmez.
        bagla = kavram_bagla(metin, bt.get("oyun") or "", etiket, bolum.get("nesneler") or {})
        verilen = bt.get("quality_binding") or {}
    except Exception as e:
        bagla = {"error": f"kavram bağ çözülemedi: {type(e).__name__}"}
        verilen = {}
    # Q2/Q4: Nesne anahtarı çizilemeyen bir değerse render boş/bozuk ikon
    # üretmesin; üretim öncesinde açık hata ver. Hedef *etiketleri* (ör.
    # "Sarı Kutu") çizim anahtarı olmadığı için bu listeye alınmaz.
    from .cizim import cizilir
    from .oyun_gunluk import RECYCLING_MAP
    gorsel_keys = []
    for kaynak in (bt, verilen, bagla):
        if not isinstance(kaynak, dict):
            continue
        if kaynak.get("object_key"):
            gorsel_keys.append(kaynak["object_key"])
        for key in kaynak.get("object_keys") or []:
            gorsel_keys.append(key)
    gorulen_keys = set()
    for key in gorsel_keys:
        marker = repr(key)
        if marker in gorulen_keys:
            continue
        gorulen_keys.add(marker)
        if not isinstance(key, str) or (not cizilir(key) and key not in RECYCLING_MAP):
            hatalar.append(f"Q2/Q4 {ad}: çizilemeyen nesne anahtarı '{key}'")
    if bagla.get("error"):
        hatalar.append(f"Q2 {ad}: {bagla['error']}")
    else:
        if verilen and not bagla:
            hatalar.append(f"Q2 {ad}: doğrulanmamış quality_binding kaydı")
        for alan in ("kind", "object_key", "object_keys", "target_key", "concept_key", "color", "popup_label", "target_color", "target_x", "target_y", "motion_source"):
            if alan in verilen and alan in bagla and not _bag_deger_esit(verilen[alan], bagla[alan]):
                hatalar.append(f"Q2 {ad}: quality_binding.{alan} kanonik kayıttan farklı")
        if bagla.get("kind") != "recycling":
            for alan in ("object_key", "object_keys"):
                if alan in bt and alan in bagla and not _bag_deger_esit(bt.get(alan), bagla.get(alan)):
                    hatalar.append(f"Q2 {ad}: {alan} kanonik kayıtla uyuşmuyor")
        if bagla.get("kind") == "recycling":
            for alan in ("object_key", "target_key"):
                if not bt.get(alan):
                    hatalar.append(f"Q2 {ad}: {alan} kanonik kayıtla bağlanmalı")
                elif not _bag_deger_esit(bt.get(alan), bagla.get(alan)):
                    hatalar.append(f"Q2 {ad}: {alan} tek kaynaktan farklı")
            if etiket and not _bag_deger_esit(etiket, bagla.get("popup_label")):
                hatalar.append(f"Q2 {ad}: popup '{etiket}' -> beklenen '{bagla.get('popup_label')}'")
            if bt.get("target_label") and not _bag_deger_esit(bt.get("target_label"), bagla.get("target_key")):
                hatalar.append(f"Q2 {ad}: hedef etiketi RECYCLING_MAP ile uyuşmuyor")
            if bt.get("target_color") and not _bag_deger_esit(bt.get("target_color"), bagla.get("target_color")):
                hatalar.append(f"Q2 {ad}: hedef rengi RECYCLING_MAP ile uyuşmuyor")
            for alan in ("target_x", "target_y"):
                if bt.get(alan) is not None and not _bag_deger_esit(bt.get(alan), bagla.get(alan)):
                    hatalar.append(f"Q2 {ad}: {alan} RECYCLING_MAP hedef koordinatıyla uyuşmuyor")
        elif bagla and etiket and bagla.get("kind") in {"color", "number", "object", "animal"}:
            if not _bag_deger_esit(etiket, bagla.get("popup_label")):
                hatalar.append(f"Q2 {ad}: popup '{etiket}' -> kanonik '{bagla.get('popup_label')}'")

    # Q5 — tema filtresi ve söz-görsel semantic lock.
    if bg and not sahne_temaya_uygun(bolum, bg):
        hatalar.append(f"Q5 {ad}: gündüz temasında yasak arka plan '{bg}'")
    from .storyboard import semantic_lock
    sem = semantic_lock(metin, bolum.get("nesneler") or {})
    # Q5b bağlam kilidi semantic lock'u daraltabilir: "yıldız" gece gökyüzü,
    # "kızak" karlı tepe ister. İkisi de kabul edilir; yalnız tema dışı sahne
    # reddedilir.
    adaylar = baglam_adaylari(metin) if isinstance(bolum, dict) else ()
    izinli = {b for b in (sem.get("background"), *adaylar) if b and sahne_temaya_uygun(bolum, b)}
    if sem.get("background") and sahne_temaya_uygun(bolum, sem["background"]) and bg not in izinli:
        hatalar.append(f"Q5 semantic lock {ad}: söz '{metin}' arka plan '{sem['background']}' zorunlu, found '{bg}'")
    if sem.get("theme"):
        if sem.get("prop") and bt.get("prop") != sem["prop"]:
            hatalar.append(f"Q2 semantic lock {ad}: söz için zorunlu prop '{sem['prop']}', found '{bt.get('prop') or ''}'")
        if (sem.get("popup_label") and not soru and bt.get("section_type") not in {"giris", "veda"}
                and bagla.get("kind") in {"object", "animal"} and etiket != sem["popup_label"]):
            hatalar.append(f"Q4 semantic lock {ad}: popup '{etiket}' yerine sözdeki '{sem['popup_label']}' olmalı")
    elif sem.get("prop") and bt.get("prop") not in (None, "") and bt.get("prop") != sem["prop"]:
        hatalar.append(f"Q2 semantic lock {ad}: prop '{bt.get('prop')}' sözdeki nesne '{sem['prop']}' ile eşleşmiyor")
    if bt.get("prop") and not cizilir(bt["prop"]):
        hatalar.append(f"Q2/Q4 {ad}: çizilemeyen prop anahtarı '{bt.get('prop')}'")
    prompt = str(bt.get("visual_prompt") or "")
    if prompt and sem.get("background") and bg and f"{bg} background" not in prompt:
        hatalar.append(f"Q5 semantic lock {ad}: visual_prompt arka planı '{bg}' ile eşleşmiyor")
    if prompt and sem.get("theme") and sem.get("prop") and f"held_prop={sem['prop']}" not in prompt:
        hatalar.append(f"Q2 semantic lock {ad}: visual_prompt zorunlu prop '{sem['prop']}' içermiyor")

    # Q6 — ekran metni ve ses kaynağı aynı olmalıdır; fonetik metin ayrı alan olmalı.
    if bt.get("metin") and bt.get("spoken_text") and _normal(bt["metin"]) != _normal(bt["spoken_text"]):
        hatalar.append(f"Q6 {ad}: ekran metni ve spoken_text farklı")
    if bt.get("subtitle_text") and _normal(bt["subtitle_text"]) != _normal(metin):
        hatalar.append(f"Q6 {ad}: altyazı metni ses kaynağından farklı")

    # Q7 — lastik kol/doğrusal nesne hareketi reddedilir.
    if bt.get("arm_stretch"):
        hatalar.append(f"Q7 {ad}: lastik kol yasak")
    arm = _numara(bt.get("arm_reach"))
    if arm is not None and not (0 <= arm <= MAX_ARM_REACH):
        hatalar.append(f"Q7 {ad}: kol erişimi 0–{MAX_ARM_REACH} px bandı dışında")
    if str(bt.get("object_motion") or "").lower() in {"stretch", "rubber", "linear"}:
        hatalar.append(f"Q7 {ad}: lastik kol veya doğrusal nesne hareketi")
    if bagla.get("kind") in {"object", "animal"} and bt.get("object_motion") not in (None, "parabolic_arc"):
        hatalar.append(f"Q7 {ad}: nesne hareketi parabolic_arc olmalı")
    if bagla.get("kind") == "recycling":
        if bt.get("object_motion") != "parabolic_arc":
            hatalar.append(f"Q7 {ad}: geri dönüşüm nesnesi parabolic_arc hareket kaydıyla bağlanmalı")
        if bt.get("motion_source") != "RECYCLING_MAP":
            hatalar.append(f"Q7 {ad}: hareket kaynağı RECYCLING_MAP olmalı")
    # Hedefli veya açıkça uçan nesne metadata'sı varsa parabolik yay
    # zorunludur; statik nesne popup'ları bu kurala girmez.
    if (bt.get("target_key") or bt.get("flying_object") or bt.get("object_flight")) \
            and bt.get("object_motion") != "parabolic_arc":
        hatalar.append(f"Q7 {ad}: hedefli/uçan nesne parabolic_arc hareketiyle bağlanmalı")

    # Q3 — eski sorularda 2.5 sn; işaretli etkileşimli görevde 3.0 sn.
    if soru:
        pause = _soru_suresi(bt)
        if bt.get("question_wait_seconds") not in (None, pause):
            hatalar.append(f"Q3 {ad}: soru beklemesi {pause:.1f} sn değil")
        if bt.get("question_marker_zone") not in (None, "top", "top_center"):
            hatalar.append(f"Q3 {ad}: soru işareti üst boş alana alınmalı")
        if bt.get("question_marker_pos") is not None and tuple(bt["question_marker_pos"]) != QUESTION_MARK_POS:
            hatalar.append(f"Q3 {ad}: soru işareti üst boş alan pozisyonunda değil")
        q = bt.get("question_wait")
        zamanli = _numara(bt.get("bas")) is not None and _numara(bt.get("son")) is not None
        if zamanli and bt.get("question_marker_zone") != "top_center":
            hatalar.append(f"Q3 {ad}: zamanlı soru beat'inde işaret üst boş alana (top_center) alınmalı")
        if zamanli and bt.get("question_wait_seconds") != pause:
            hatalar.append(f"Q3 {ad}: zamanlı soru beat'inde question_wait_seconds={pause:.1f} zorunlu")
        if isinstance(q, dict):
            qb, qs = _numara(q.get("bas")), _numara(q.get("son"))
            if qb is None or qs is None or abs((qs - qb) - pause) > 0.03:
                hatalar.append(f"Q3 {ad}: question_wait penceresi tam {pause:.1f} sn olmalı")
            elif _numara(bt.get("son")) is not None and abs(qb - float(bt["son"])) > 0.03:
                hatalar.append(f"Q3 {ad}: soru işareti ses bitiminden önce başlıyor")
        elif zamanli:
            hatalar.append(f"Q3 {ad}: zamanlı soru beat'inde question_wait penceresi zorunlu")
    return hatalar


def soru_zamanlama_kontrolu(satirlar: Iterable[dict], sure=None) -> list[str]:
    """Gerçek ses hizalamasında eski 2.5 sn / yeni 3 sn penceresini denetler.

    Eski işaretsiz soruların sözleşmesi değişmez. Yeni görevler açık metadata
    ile 3.0 sn pencere ister; sonraki satırın boşluğu da aynı süre olmalıdır.
    """
    satirlar = list(satirlar or [])
    hatalar = []
    for i, s in enumerate(satirlar):
        if s.get("anons"):
            continue                 # klon anonsundaki soru işareti etkileşimli görev değildir
        metin = str(s.get("metin") or s.get("spoken_text") or "")
        if "?" not in metin:
            continue
        pause = _soru_suresi(s)
        son = _numara(s.get("son"))
        if son is None:
            hatalar.append(f"Q3 '{metin}': soru satırının son zamanı yok")
            continue
        kelime_sonu = max((_numara(k[2]) or 0 for k in s.get("k") or [] if len(k) >= 3), default=0)
        if kelime_sonu > son + 0.03:
            hatalar.append(f"Q3 '{metin}': satır sonundan sonra kelime timestamp'i var")
            son = kelime_sonu
        sonraki = satirlar[i + 1] if i + 1 < len(satirlar) else None
        sinir = _numara(sonraki.get("bas")) if sonraki else _numara(sure)
        if sinir is not None:
            bosluk = sinir - son
            if sonraki is not None and abs(bosluk - pause) > 0.03:
                hatalar.append(f"Q3 '{metin}': soru sonrası boşluk {bosluk:.2f} sn, tam {pause:.1f} sn olmalı")
            elif sonraki is None and bosluk < pause - 0.03:
                hatalar.append(f"Q3 '{metin}': ses bitiminden sonraki boşluk {bosluk:.2f} sn, en az {pause:.1f} sn olmalı")
        q = s.get("question_wait")
        if s.get("question_wait_seconds") != pause:
            hatalar.append(f"Q3 '{metin}': gerçek sesli soru satırında question_wait_seconds={pause:.1f} zorunlu")
        if not isinstance(q, dict):
            hatalar.append(f"Q3 '{metin}': gerçek sesli soru satırında {pause:.1f} sn question_wait penceresi zorunlu")
        else:
            qb, qs = _numara(q.get("bas")), _numara(q.get("son"))
            if qb is None or qs is None or abs(qb - son) > 0.03 or abs((qs - qb) - pause) > 0.03:
                hatalar.append(f"Q3 '{metin}': question_wait gerçek ses bitişi ve tam {pause:.1f} sn ile eşleşmeli")
            if s.get("question_marker_zone") not in (None, "top", "top_center"):
                hatalar.append(f"Q3 '{metin}': soru işareti üst boş alanda olmalı")
    return hatalar


def altyazi_kontrolu(satirlar: Iterable[dict]) -> list[str]:
    """Q6: yalnız dört alanlı gerçek/ara word-level kayıtlardan altyazı üretir.

    ``True`` gerçek Whisper gözlemidir, ``"ara"`` iki gerçek komşu arasına hece
    oranıyla yerleştirilmiş ara zamandır; ikisi de yazılabilir. Eski üç alanlı
    kayıt, ``False`` işaretli komşusuz tahmin, ``tahmin/estimated`` kaynak
    etiketi veya satır seviyesinde uydurulmuş zaman asla kabul edilmez. Rapor
    da SRT/ASS yazıcılarıyla aynı sıkı kapıdan geçer.
    """
    from .altyazi import altyazi_blokleri, kelime_timestamp_gecerli

    hatalar = []
    for i, s in enumerate(satirlar or []):
        metin = str(s.get("metin") or s.get("spoken_text") or "").strip()
        if not metin:
            continue
        if not kelime_timestamp_gecerli(s):
            hatalar.append(f"Q6 satır {i}: gerçek dört alanlı Whisper word-level timestamp gerekli; üç alanlı/tahminli/legacy kayıt reddedildi")
            continue
        bloklar = altyazi_blokleri(s, 0.0, allow_fallback=False)
        if not bloklar:
            hatalar.append(f"Q6 satır {i}: altyazı öbeği üretilemedi")
            continue
        if any(len(b[2].split()) > 4 for b in bloklar):
            hatalar.append(f"Q6 satır {i}: altyazı öbeği 4 kelimeden uzun")
        if _normal(" ".join(b[2] for b in bloklar)) != _normal(metin):
            hatalar.append(f"Q6 satır {i}: altyazı metni ses kaynağından farklı")
        bas, son = _numara(s.get("bas")), _numara(s.get("son"))
        if bas is None or son is None:
            hatalar.append(f"Q6 satır {i}: gerçek satır bas/son zamanı eksik")
        else:
            for b in bloklar:
                if b[0] < bas - 0.04 or b[1] > son + 0.08:
                    hatalar.append(f"Q6 satır {i}: altyazı gerçek ses sınırının dışında")
                    break
    return hatalar


def _tts_normal(metin):
    """Hece boşlukları/virgüller TTS girdisinde fark yaratmasın; harfler korunur."""
    return re.sub(r"[^a-z0-9]+", "", _sade_metin(metin))


def tts_metni_kontrolu(orijinal_metin, tts_metni, anahtar_kelimeler=None) -> list[str]:
    """Tek TTS girdisinin sözlük+sanitizer ve ekran metniyle uyumunu denetler."""
    from .sozler import PRONUNCIATION_DICT, PRONUNCIATION_FIXES, _telaffuz, text_sanitizer, tts_metni_duzenle

    orijinal = str(orijinal_metin or "")
    ses = str(tts_metni or "")
    beklenen = text_sanitizer(tts_metni_duzenle(
        _telaffuz(orijinal), anahtar_kelimeler=anahtar_kelimeler,
    ))
    hatalar = []
    if _tts_normal(ses) != _tts_normal(beklenen):
        hatalar.append("Q6 TTS: girdi PRONUNCIATION_DICT + text_sanitizer çıktısı ile eşleşmiyor")
    for dogru, sesli in PRONUNCIATION_DICT.items():
        if dogru != sesli and re.search(re.escape(dogru), ses, re.IGNORECASE):
            hatalar.append(f"Q6 TTS: telaffuz sözlüğündeki '{dogru}' ham metin olarak TTS girdisinde kalmış")
    for dogru in PRONUNCIATION_FIXES:
        if re.search(rf"(?<![\w']){re.escape(dogru)}(?![\w'])", ses, re.IGNORECASE):
            hatalar.append(f"Q6 TTS: PRONUNCIATION_FIXES sözcüğü '{dogru}' ham metin olarak TTS girdisinde kalmış")
    return hatalar


def tts_girdi_kontrolu(sarki, tts_metni=None, anons_ayri=False) -> list[str]:
    """Bir şarkının bütün ACE/TTS satırlarını doğrudan Python ile denetler."""
    from .sozler import PRONUNCIATION_DICT, PRONUNCIATION_FIXES, ace_sozu, _telaffuz, text_sanitizer, tts_metni_duzenle

    ses = str(tts_metni if tts_metni is not None else ace_sozu(sarki, anons_ayri))
    hatalar = []
    for bolum in sarki.get("bolumler") or []:
        if anons_ayri and bolum.get("tur") in ("giris", "veda"):
            continue
        for satir in bolum.get("satirlar") or []:
            orijinal = str(satir or "")
            beklenen = text_sanitizer(tts_metni_duzenle(
                _telaffuz(orijinal),
                anahtar_kelimeler=sarki.get("anahtar_kelime_telaffuz"),
            ))
            if _tts_normal(beklenen) not in _tts_normal(ses):
                hatalar.append(f"Q6 TTS: '{orijinal}' için sanitize/telaffuz girdisi ACE metninde yok")
            for dogru, sesli in PRONUNCIATION_DICT.items():
                if dogru != sesli and re.search(re.escape(dogru), ses, re.IGNORECASE):
                    hatalar.append(f"Q6 TTS: '{dogru}' ham biçimi ACE metninde kalmış")
            for dogru in PRONUNCIATION_FIXES:
                if re.search(rf"(?<![\w']){re.escape(dogru)}(?![\w'])", ses, re.IGNORECASE):
                    hatalar.append(f"Q6 TTS: '{dogru}' ham biçimi ACE metninde kalmış")
    return list(dict.fromkeys(hatalar))


def storyboard_hatalari(veri, bolum: dict | None = None) -> list[str]:
    """Plan veya zamanlı storyboard için 7 kuralın tam statik denetimi."""
    beatler, ust = _beat_listesi(veri)
    bolum = bolum or ust or {}
    hatalar = []
    for i, bt in enumerate(beatler):
        hatalar.extend(beat_hatalari(bt, bolum, i))
    # Önceki modüllerin ardışık sahne/kamera yasağı korunur. Söz kilidi
    # aynı temayı zorunlu kılıyorsa rastgele döngü yerine bu tekrar kabul edilir.
    from .storyboard import semantic_lock
    for i in range(1, len(beatler)):
        if beatler[i].get("background") and beatler[i].get("background") == beatler[i - 1].get("background"):
            metin_i = str(beatler[i].get("spoken_text") or beatler[i].get("metin") or "")
            metin_onceki = str(beatler[i - 1].get("spoken_text") or beatler[i - 1].get("metin") or "")
            kilit_i = semantic_lock(metin_i, bolum.get("nesneler") or {})
            kilit_onceki = semantic_lock(metin_onceki, bolum.get("nesneler") or {})
            bg_i = beatler[i].get("background")
            baglam_i = baglam_adaylari(metin_i)
            baglam_onceki = baglam_adaylari(metin_onceki)
            # Bağlam kilidi ("gece gökyüzü", "karlı tepe") aynı sahneyi sürdürür;
            # bu yalnız ikili tekrar olarak kabul edilir, üçlü tekrar hata sayılır.
            baglam_tekrar = (bg_i in baglam_i or bg_i in baglam_onceki) and \
                (i < 2 or beatler[i - 2].get("background") != bg_i)
            if not (kilit_i.get("background") or kilit_onceki.get("background") or baglam_tekrar):
                hatalar.append(f"sahne tekrarı beat {i-1}/{i}: {beatler[i].get('background')}")
        if beatler[i].get("camera_angle") and beatler[i].get("camera_angle") == beatler[i - 1].get("camera_angle"):
            hatalar.append(f"kamera tekrarı beat {i-1}/{i}: {beatler[i].get('camera_angle')}")

    if beatler and all(_numara(bt.get("bas")) is not None and _numara(bt.get("son")) is not None for bt in beatler):
        toplam = _numara(ust.get("toplam_sure_sn") or ust.get("sure") or bolum.get("toplam_sure_sn") or bolum.get("sure"))
        for i, bt in enumerate(beatler):
            if "?" not in str(bt.get("spoken_text") or bt.get("metin") or ""):
                continue
            pause = _soru_suresi(bt)
            son = float(bt["son"])
            sonraki = beatler[i + 1] if i + 1 < len(beatler) else None
            sinir = _numara(sonraki.get("bas")) if sonraki else toplam
            if sinir is not None:
                bosluk = sinir - son
                if sonraki is not None and abs(bosluk - pause) > 0.03:
                    hatalar.append(f"Q3 beat {i}: soru bitişi {son:.2f}, sonraki sahne {sinir:.2f}; tam {pause:.1f} sn boşluk olmalı")
                elif sonraki is None and bosluk < pause - 0.03:
                    hatalar.append(f"Q3 beat {i}: soru bitişi {son:.2f}, video sonu {sinir:.2f}; en az {pause:.1f} sn boşluk yok")
            q = bt.get("question_wait")
            if isinstance(q, dict):
                qb, qs = _numara(q.get("bas")), _numara(q.get("son"))
                if qb is None or qs is None or abs(qb - son) > 0.03 or abs((qs - qb) - pause) > 0.03:
                    hatalar.append(f"Q3 beat {i}: question_wait gerçek ses bitişi ve tam {pause:.1f} sn ile eşleşmeli")
                elif sinir is not None and _numara(q.get("son")) is not None and abs(float(q["son"]) - sinir) > 0.03 and sonraki is not None:
                    hatalar.append(f"Q3 beat {i}: soru işareti cevap sahnesinden farklı zamanda bitiyor")
    return list(dict.fromkeys(hatalar))


def kaynak_kamera_ihlalleri(klasor=None) -> list[str]:
    """Tüm Python kaynaklarındaki kamera zoom adaylarını statik olarak tarar.

    Sayısal literal, tuple/list, basit değişken ataması ve ``vsec`` adayları
    denetlenir. Kanıtlanamayan dinamik bir zoom da sessizce geçilmez; Q1
    bulgusu olarak raporlanır. Render tarafındaki clamp ikinci güvenlik
    katmanıdır, kaynak kanıtının yerine geçmez.
    """
    import ast

    kök = Path(klasor or Path(__file__).resolve().parent)
    yollar = [kök] if kök.is_file() else sorted(kök.rglob("*.py"))
    bulgular = []
    for yol in yollar:
        try:
            tree = ast.parse(yol.read_text(encoding="utf-8"), filename=str(yol))
        except (OSError, SyntaxError, UnicodeError) as e:
            bulgular.append(f"Q1 {yol.name}: kaynak okunamadı ({type(e).__name__})")
            continue
        # Basit literal atamalarını (ZOOMLAR = (1.0, 1.05) gibi) çöz.
        atamalar = {}
        for dugum in ast.walk(tree):
            if isinstance(dugum, (ast.Assign, ast.AnnAssign)):
                hedefler = dugum.targets if isinstance(dugum, ast.Assign) else [dugum.target]
                for hedef in hedefler:
                    if isinstance(hedef, ast.Name) and dugum.value is not None:
                        atamalar[hedef.id] = dugum.value

        def zoom_sayilari(dugum, seen=None):
            seen = set() if seen is None else seen
            if isinstance(dugum, ast.Constant) and isinstance(dugum.value, (int, float)) and not isinstance(dugum.value, bool):
                yield float(dugum.value)
                return
            if isinstance(dugum, ast.Name):
                if dugum.id == "MAX_ZOOM":
                    yield MAX_ZOOM
                elif dugum.id == "MIN_ZOOM":
                    yield MIN_ZOOM
                elif dugum.id in atamalar and dugum.id not in seen:
                    yield from zoom_sayilari(atamalar[dugum.id], seen | {dugum.id})
                return
            if isinstance(dugum, (ast.Tuple, ast.List, ast.Set)):
                for alt in dugum.elts:
                    yield from zoom_sayilari(alt, seen)
                return
            if isinstance(dugum, (ast.IfExp,)):
                yield from zoom_sayilari(dugum.body, seen)
                yield from zoom_sayilari(dugum.orelse, seen)
                return
            if isinstance(dugum, ast.Call):
                ad = dugum.func.id if isinstance(dugum.func, ast.Name) else dugum.func.attr if isinstance(dugum.func, ast.Attribute) else ""
                if ad == "vsec" and len(dugum.args) > 1:
                    yield from zoom_sayilari(dugum.args[1], seen)
                return
            # Bilinmeyen dinamik ifade: aday üretemediği için çağrı sahibi
            # tarafından "kanıtlanamadı" olarak işaretlenir.

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            ad = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else ""
            if ad != "kamera":
                continue
            arglar = list(node.args[3:5])
            arglar += [kw.value for kw in node.keywords if kw.arg in {"z0", "z1"}]
            for arg in arglar:
                degerler = list(zoom_sayilari(arg))
                if not degerler:
                    bulgular.append(f"Q1 {yol.name}:{node.lineno}: dinamik kamera zoom'u statik olarak kanıtlanamadı")
                    continue
                for deger in degerler:
                    if not (MIN_ZOOM - 1e-6 <= deger <= MAX_ZOOM + 1e-6):
                        bulgular.append(f"Q1 {yol.name}:{node.lineno}: kamera zoom {deger}, band {MIN_ZOOM}–{MAX_ZOOM} dışında")
    return bulgular


def kalite_raporu(veri, bolum: dict | None = None, satirlar: Iterable[dict] | None = None,
                  kaynak_klasor=None, toplam_sure=None) -> dict:
    """7 kuralın ayrı ayrı sonucunu döndürür; JSON raporu için doğrudan kullanılabilir."""
    beatler, _ = _beat_listesi(veri)
    bolum = bolum or (veri if isinstance(veri, dict) else {}) or {}
    hatalar = storyboard_hatalari(veri, bolum)
    if satirlar is not None:
        hatalar.extend(soru_zamanlama_kontrolu(satirlar, toplam_sure))
        hatalar.extend(altyazi_kontrolu(satirlar))
    if not (1.0 <= MIN_ZOOM <= MAX_ZOOM <= 1.05):
        hatalar.append(f"Q1 render sabiti: kamera bandı {MIN_ZOOM}–{MAX_ZOOM} yerine 1.00–1.05 olmalı")
    if MAX_ARM_REACH > 126.0:
        hatalar.append("Q7 render sabiti: MAX_ARM_REACH 126 px'i aşamaz")
    # Kaynak taraması Q1 kanıtıdır; yalnızca repo içinde çalıştırılır.
    try:
        hatalar.extend(kaynak_kamera_ihlalleri(kaynak_klasor))
    except Exception as e:
        hatalar.append(f"Q1 kaynak taraması başarısız: {type(e).__name__}")
    adlar = {
        "Q1": "Safe Zone/kamera", "Q2": "Tek kaynak nesne–hedef", "Q3": "Soru–cevap",
        "Q4": "Popup", "Q5": "Tema filtresi", "Q6": "TTS/altyazı", "Q7": "Doğru hareket",
    }
    rules = {}
    for kod, ad in adlar.items():
        ilgili = []
        for h in hatalar:
            ilk = h.split(":", 1)[0].split()[0] if h.split(":", 1)[0].split() else ""
            if kod in ilk.split("/"):
                ilgili.append(h)
        # Sahne/kamera tekrarı ve diğer genel hatalar ilgili kurala da yazılır.
        if kod == "Q1":
            ilgili += [h for h in hatalar if h.startswith(("sahne tekrarı", "kamera tekrarı"))]
        rules[kod] = {"ad": ad, "ok": not ilgili, "errors": ilgili, "beats_checked": len(beatler)}
    gelecek_rules = {}
    from . import video_kurallari as vk
    plan_yeni = vk.gelecek_kurallari_istendi(bolum) or any(
        bt.get("gelecek_kurallari") for bt in beatler)
    if plan_yeni:
        from .sozler import _telaffuz, text_sanitizer, tts_metni_duzenle

        # Kısmi bayraklı kaydedilmiş planda eksik üst-level metadata'yı da
        # aynı üretim yükseltmesiyle tamamla; caller'ın JSON'ını değiştirme.
        bolum = vk.gelecek_bayragi(copy.deepcopy(bolum))
        yeni = beatler
        zamanli_mod = bool(satirlar is not None and any(
            vk._sayi(bt.get("bas")) is not None and vk._sayi(bt.get("son")) is not None for bt in yeni))
        gelecek_hatalar = {
            "word_visual": vk.soz_gorsel_hatalari(yeni, bolum, yeni_kurallar=plan_yeni),
            "scene_repeat": vk.sahne_tekrar_hatalari(
                beatler, max_repeat=bolum.get("max_scene_repeat", vk.MAX_SCENE_REPEAT),
                max_total=bolum.get("max_scene_total", vk.MAX_SCENE_TOTAL)),
            "variant": vk.varyant_hatalari(beatler),
            "character_metadata": vk.karakter_ad_metadata_hatalari(bolum),
        }
        # Plan aşamasında gerçek ses kanıtı henüz yoktur; kanca/SFX kapısını
        # zamanlı rapor açar. Böylece tahmini zaman uydurulmaz.
        if zamanli_mod:
            gelecek_hatalar["hook"] = vk.ilk_kanca_hatalari(bolum, satirlar)
            gelecek_hatalar["sfx"] = vk.sfx_zaman_hatalari(
                yeni, satirlar, [bt.get("sfx_olay") for bt in yeni if isinstance(bt.get("sfx_olay"), dict)],
                yeni_kurallar=plan_yeni)
        telaffuz_hatalari = []
        for bt in yeni:
            metin = str(bt.get("spoken_text") or bt.get("metin") or "")
            ses = text_sanitizer(tts_metni_duzenle(
                _telaffuz(metin), anahtar_kelimeler=bolum.get("anahtar_kelime_telaffuz") or {}))
            telaffuz_hatalari.extend(vk.karakter_ad_hatalari(
                metin, ses, bolum.get("anahtar_kelime_telaffuz") or {}))
        gelecek_hatalar["pronunciation"] = list(dict.fromkeys(telaffuz_hatalari))
        adlar_yeni = {
            "hook": "ilk 3 saniye kancası", "word_visual": "söz–görsel eşleşmesi",
            "scene_repeat": "max_scene_repeat", "variant": "5–7 sn varyantı",
            "sfx": "anahtar kelimeye tam zamanlı SFX", "character_metadata": "karakter adı metadata",
            "pronunciation": "Türkçe telaffuz/karakter adı kilidi",
        }
        for kod, hatalar_yeni in gelecek_hatalar.items():
            gelecek_rules[kod] = {"ad": adlar_yeni[kod], "ok": not hatalar_yeni,
                                  "errors": hatalar_yeni, "beats_checked": len(yeni)}
            hatalar.extend(f"Q8/{kod}: {h}" for h in hatalar_yeni)
    return {
        "ok": not hatalar,
        "rules": rules,
        "gelecek_rules": gelecek_rules,
        "passed": sum(1 for r in rules.values() if r["ok"]),
        "total": 7,
        "errors": hatalar,
        "beats_checked": len(beatler),
        "source": "robot/kalite_kurallari.py",
    }


def rapor_yaz(yol, veri, bolum=None, satirlar=None, kaynak_klasor=None, toplam_sure=None) -> dict:
    """Kalite raporunu JSON olarak yazar ve döner."""
    rapor = kalite_raporu(veri, bolum, satirlar, kaynak_klasor, toplam_sure)
    Path(yol).write_text(json.dumps(rapor, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rapor


def onar_metadata(bolum: dict) -> dict:
    """Render öncesi hatada metadata'yı güvenli kanonik kayıttan onarır.

    Bu fonksiyon ses zamanlamasını uydurmaz; Q3 için gerçek WAV onarımı
    ``sarki.soru_pause_uygula`` tarafındandır. Belirsiz bir nesne/hedef çiftini
    rastgele seçmez; böyle bir hata render kapısında kalır.
    """
    from .storyboard import storyboard_uret

    if not any(x.get("beatler") for q in bolum.get("sarkilar") or [] for x in q.get("bolumler") or []):
        storyboard_uret(bolum)
    from .video_kurallari import gelecek_kurallari_istendi
    if gelecek_kurallari_istendi(bolum):
        # Yeni kurallarda yalnız popup'ı yamamak yeterli değil; söz/eylem,
        # overlay ve sahne tekrarı birlikte yeniden storyboard'dan üretilsin.
        storyboard_uret(bolum)
    havuz = temaya_gore_havuz(bolum, GUNDUZ_GUVENLI_YEDEK + ("geri", "deniz", "tren", "sehir"))
    onceki_bg, onceki_kamera = None, None
    for q in bolum.get("sarkilar") or []:
        for x in q.get("bolumler") or []:
            if not sahne_temaya_uygun(bolum, x.get("sahne")):
                x["sahne"] = havuz[0]
            for li, bt in enumerate(x.get("beatler") or []):
                metin = str(bt.get("spoken_text") or bt.get("metin") or "")
                soru = "?" in metin
                from .storyboard import apply_semantic_lock, semantic_prompt
                sem = apply_semantic_lock(bt, bolum.get("nesneler") or {})
                # Q1: metadata'da sayısal zoom/crop izini temizle.
                for alan in ("zoom", "camera_zoom", "scale", "z0", "z1"):
                    if _numara(bt.get(alan)) is not None:
                        bt[alan] = min(MAX_ZOOM, max(MIN_ZOOM, float(bt[alan])))
                bt.pop("crop", None)
                bt.pop("fixed_crop", None)
                bt["safe_zone"] = "center_80"
                if bt.get("camera_angle") not in ALLOWED_CAMERAS or bt.get("camera_angle") == onceki_kamera:
                    bt["camera_angle"] = next((c for c in sorted(ALLOWED_CAMERAS) if c != onceki_kamera), "wide shot")
                onceki_kamera = bt.get("camera_angle")
                # Q5: söz kilidi varsa onu koru; gündüz kısıtında tema havuzundan seç.
                semantic_bg = sem.get("background") if sahne_temaya_uygun(bolum, sem.get("background")) else None
                if not semantic_bg and (not sahne_temaya_uygun(bolum, bt.get("background")) or bt.get("background") == onceki_bg):
                    bt["background"] = next((s for s in havuz if s != onceki_bg), havuz[0])
                onceki_bg = bt.get("background")
                # Q2/Q4/Q7: kanonik bağ ve popup etiketi.
                try:
                    bagla = kavram_bagla(metin, bt.get("oyun") or "", bt.get("popup_label") or "", bolum.get("nesneler") or {})
                except Exception:
                    bagla = {}
                if soru:
                    bt["popup_label"], bt["popup_tur"] = "", ""
                    bt.pop("popup_zone", None)
                    bt.pop("popup_pos", None)
                    bt.pop("quality_binding", None)
                    # Onarım eski 2.5 sn sorusunu yeni etkileşimli göreve
                    # dönüştürmez; işaret metadata'sını ve gerçek pencereyi korur.
                    from .etkilesim import (INTERACTIVE_PAUSE, SORU,
                                            etkileşimli_mi as _etkilesimli,
                                            tur as _etkilesim_tur)
                    etkileşimli_soru = _etkilesim_tur(x, li) == SORU or _etkilesimli(bt)
                    bt["question_wait_seconds"] = INTERACTIVE_PAUSE if etkileşimli_soru else QUESTION_PAUSE
                    bt["question_marker_zone"] = "top_center"
                    bt["question_marker_pos"] = list(QUESTION_MARK_POS)
                    if etkileşimli_soru:
                        bt.update(interactive_wait=True, question_mode="interactive",
                                  interactive_visual="shake_glow")
                elif bagla and not bagla.get("error") and bagla.get("popup_label"):
                    # Popup yalnızca yeniden üretilen kanonik bağdan gelir;
                    # eski/yanlış etiket ve yüz bölgesine yerleşim taşınmaz.
                    bt["popup_label"] = str(bagla["popup_label"])
                    bt["popup_tur"] = ("sayi" if bagla.get("kind") == "number"
                                       else "renk" if bagla.get("kind") in {"recycling", "color"}
                                       else "nesne")
                    bt["popup_zone"] = "top"
                    mevcut_pos = bt.get("popup_pos")
                    try:
                        pos_gecerli = (isinstance(mevcut_pos, (list, tuple)) and len(mevcut_pos) == 2
                                       and any(abs(float(mevcut_pos[0]) - x) < .01 and abs(float(mevcut_pos[1]) - y) < .01
                                               for x, y in POPUP_POSITIONS))
                    except (TypeError, ValueError):
                        pos_gecerli = False
                    if not pos_gecerli:
                        bt["popup_pos"] = list(POPUP_POSITIONS[0])
                    bt["quality_binding"] = bagla
                    if bagla.get("object_key"):
                        bt["object_key"] = bagla["object_key"]
                    if bagla.get("object_keys"):
                        bt["object_keys"] = list(bagla["object_keys"])
                    if bagla.get("kind") == "recycling":
                        bt["object_key"] = bagla.get("object_key")
                        bt["target_key"] = bagla.get("target_key")
                        bt["object_label"] = bagla.get("object_key")
                        bt["target_label"] = bagla.get("target_key")
                        bt["target_x"] = bagla.get("target_x")
                        bt["target_y"] = bagla.get("target_y")
                        bt["object_motion"] = "parabolic_arc"
                        bt["motion_source"] = "RECYCLING_MAP"
                elif bagla and not bagla.get("error") and bagla.get("object_key"):
                    # Popup metinde yoksa rozet üretmeyiz; nesne/oyun kanıtı
                    # quality_binding ve object_keys olarak korunur.
                    bt["popup_label"], bt["popup_tur"] = "", ""
                    bt.pop("popup_zone", None)
                    bt.pop("popup_pos", None)
                    bt["quality_binding"] = bagla
                    bt["object_key"] = bagla["object_key"]
                    if bagla.get("object_keys"):
                        bt["object_keys"] = list(bagla["object_keys"])
                else:
                    # Kanıtlanamayan/yanlış popup render öncesi temizlenir;
                    # belirsiz Q2 bağları ise rastgele seçilmeden kapıda kalır.
                    bt["popup_label"], bt["popup_tur"] = "", ""
                    bt.pop("popup_zone", None)
                    bt.pop("popup_pos", None)
                    bt.pop("quality_binding", None)
                # Q6: altyazı alanı varsa aynı orijinal metne kilitlenir.
                if bt.get("subtitle_text"):
                    bt["subtitle_text"] = metin
                # Q7: açık lastik kol metadata'sı kabul edilmez.
                bt.pop("arm_stretch", None)
                if str(bt.get("object_motion") or "").lower() in {"stretch", "rubber", "linear"}:
                    if bagla.get("kind") == "recycling":
                        bt["object_motion"] = "parabolic_arc"
                    else:
                        bt.pop("object_motion", None)
                if bt.get("visual_prompt"):
                    bt["visual_prompt"] = semantic_prompt(bt["visual_prompt"], dict(sem, background=bt.get("background")), metin)
    return bolum


def validate_storyboard(veri: dict, bolum: dict | None = None,
                        satirlar: Iterable[dict] | None = None,
                        kaynak_klasor=None, toplam_sure=None) -> dict:
    """Kamu doğrulama ara yüzü: 7 kuralın ayrı sonuçlarını içeren rapor.

    ``ok=False`` ve ``errors`` listesi render öncesi kapının aynısıdır.
    Bu fonksiyon metadata'yı değiştirmez; ses/time-stamp onarımı için
    ``sarki.soru_pause_uygula`` ayrıca çağrılmalıdır.
    """
    return kalite_raporu(veri, bolum, satirlar, kaynak_klasor, toplam_sure)


def on_render_kontrol(bolum: dict, storyboard=None, satirlar: Iterable[dict] | None = None) -> bool:
    """Render öncesi son kapı. İhlal varsa istisna ile üretimi durdurur."""
    from .storyboard import storyboard_uret

    veri = storyboard if storyboard is not None else bolum
    if storyboard is None and not any(x.get("beatler") for q in bolum.get("sarkilar") or [] for x in q.get("bolumler") or []):
        veri = copy.deepcopy(bolum)
        storyboard_uret(veri)
    rapor = validate_storyboard(veri, bolum, satirlar)
    if rapor["errors"]:
        raise KaliteKuraliHatasi("Üretim öncesi 7 kural ihlali: " + " | ".join(rapor["errors"][:12]))
    return True


def klip_render_kontrolu(sarki: dict, satirlar: Iterable[dict], sure: float,
                         nesneler: dict | None = None, konu: str = "") -> bool:
    """Doğrudan ``Klip.yaz`` renderında da aynı 7 kuralı uygular.

    Şarkı tek başına verildiğinde bölüm wrapper'ı oluşturulur; böylece
    ``montaj.video`` dışındaki çağrılar Q1/Q2/Q4/Q5/Q7 kapısını atlayamaz.
    Gerçek ses satırları Q3/Q6 için ayrıca zorunludur.
    """
    bolum = dict(sarki)
    bolum["konu"] = konu or sarki.get("konu") or ""
    bolum["nesneler"] = nesneler or sarki.get("nesneler") or {}
    veri = dict(bolum)
    veri["sarkilar"] = [sarki]
    veri["toplam_sure_sn"] = float(sure or 0.0)
    return on_render_kontrol(veri, veri, satirlar)


def kamera_merkezi_kilitle(x, y, z):
    """Q1: zoom'lu görünür pencerenin orijinal karenin dışına taşmasını önler."""
    z = min(MAX_ZOOM, max(MIN_ZOOM, float(z)))
    if z <= 1.0:
        return FRAME_WIDTH / 2, FRAME_HEIGHT / 2, z
    mx, my = (FRAME_WIDTH / 2) / z, (FRAME_HEIGHT / 2) / z
    x = min(FRAME_WIDTH - mx, max(mx, float(x)))
    y = min(FRAME_HEIGHT - my, max(my, float(y)))
    return x, y, z


def parabolic_arc(bas_x, kutu_x, q, bas_y=895.0, hedef_y=640.0, yukseklik=260.0):
    """Q7 için ortak nesne uçuşu: doğrusal geçiş + sinüs parabolik yükseklik."""
    q = max(0.0, min(1.0, float(q)))
    return (bas_x + (kutu_x - bas_x) * q,
            bas_y + (hedef_y - bas_y) * q - yukseklik * math.sin(math.pi * q))
