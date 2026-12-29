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

from . import sfx as _sfx
from .canlandir import OYUNLAR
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
    if "?" in str(satir or ""):
        return ("", "")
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


def _aksiyon(ad):
    if ad in OYUNLAR:
        return OYUNLAR[ad][1]
    return "dans eder ve şarkıya ritimle eşlik eder"


def storyboard_uret(b, havuz=None):
    """Planın her bölümüne satırlarla paralel 'beatler' listesi ekler (idempotent).

    havuz: konu tipinin sahne havuzu (yazar._ayarla verir); yoksa tüm sahneler.
    Her beat: duration (tahmini sn), spoken_text, background, camera_angle,
    action, visual_prompt (+ oyun, sarki, bolum, satir indeksleri).
    """
    from .kalite_kurallari import gunduz_tema, sahne_temaya_uygun, temaya_gore_havuz

    kaynak = [s for s in (havuz or []) if s in SAHNELER] or list(SAHNELER)
    # Q5 tek kaynak: bölüm havuzu ve beat arka planı aynı tema filtresinden geçer.
    _gunduz = gunduz_tema(b)
    kaynak = temaya_gore_havuz(b, kaynak)
    toplam_satir = sum(len(x.get("satirlar") or []) for q in b.get("sarkilar") or [] for x in q.get("bolumler") or [])
    az, cok = b.get("hedef") or (120, 180)
    sure_tahmin = (az + cok) / 2
    beat_sure = round(max(2.0, min(6.0, sure_tahmin / toplam_satir)), 2) if toplam_satir else 4.0
    sayac, onceki_bg, onceki_kamera, sira = {}, None, -1, 0
    son_efektler = []
    for si, q in enumerate(b.get("sarkilar") or []):
        for bi, x in enumerate(q.get("bolumler") or []):
            gorseller = x.get("gorseller") if isinstance(x.get("gorseller"), list) else []
            sesler_x = x.get("sesler") if isinstance(x.get("sesler"), list) else []
            popup_x = x.get("popup_etiketleri") if isinstance(x.get("popup_etiketleri"), list) else []
            duygular_x = x.get("duygular") if isinstance(x.get("duygular"), list) else []
            beatler = []
            for li, satir in enumerate(x.get("satirlar") or []):
                oyunlar_liste = x.get("oyunlar") if isinstance(x.get("oyunlar"), list) else []
                oyun = oyunlar_liste[li] if li < len(oyunlar_liste) else ""
                ad = (oyun or "").split(":")[0]
                bg = _anahtar_sahne(satir)
                if _gunduz and not sahne_temaya_uygun(b, bg):  # tema dışı sahne seçilemez
                    bg = None
                if bg is None:
                    aday_sahne = x.get("sahne") if li == 0 else None
                    bg = aday_sahne if aday_sahne in SAHNELER and sahne_temaya_uygun(b, aday_sahne) else None
                if bg is None or bg == onceki_bg or not sahne_temaya_uygun(b, bg):
                    adaylar = sorted((s for s in kaynak if s != onceki_bg and sahne_temaya_uygun(b, s)),
                                     key=lambda s: (sayac.get(s, 0), kaynak.index(s)))
                    yedek = next((s for s in kaynak if sahne_temaya_uygun(b, s)), None)
                    bg = adaylar[0] if adaylar else (yedek or "park")
                # Kamera: tohumlu rastgele seçim (aynı videoda aynı sıra tekrar etmez), ardışık tekrar yok.
                ki = int(hashlib.md5(f"{b.get('kimlik') or ''}-{sira}".encode()).hexdigest()[:4], 16) % len(KAMERALAR)
                if ki == onceki_kamera:
                    ki = (ki + 1) % len(KAMERALAR)
                if "?" in satir:      # soru beat'i yakın planda: çocuk düşünürken soru işareti parlar
                    h = KAMERALAR.index("close-up")
                    ki = h if onceki_kamera != h else KAMERALAR.index("wide shot")
                kamera = KAMERALAR[ki]
                onceki_kamera = ki
                action = _aksiyon(ad) + ("; çocuğa soruyu sorar, cevabı bekler" if "?" in satir else "")
                literal = str(gorseller[li]).strip() if li < len(gorseller) and str(gorseller[li]).strip() else ""
                visual = f"{KARAKTER_TANIMI} | {bg} background, {kamera}: {action}"
                visual += f". {literal}" if literal else f". Sahnede söylenen söz canlanır: \"{satir}\""
                visual += f" | {STIL_KILIDI}"
                # SFX + duygu: yazarın "sesler"/"duygular" alanı varsa o, yoksa otomatik seçim.
                soru_mu = "?" in satir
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
                # Q2: etiket ve görsel aynı kanonik kavram kaydından okunsun.
                from .kalite_kurallari import QUESTION_MARK_POS, QUESTION_PAUSE, POPUP_POSITIONS, kavram_bagla
                try:
                    bagla = kavram_bagla(satir, oyun or "", popup_label, b.get("nesneler") or {})
                except Exception as e:
                    bagla = {"error": f"kavram bağ çözülemedi: {type(e).__name__}"}
                if bagla and not soru_mu and not bagla.get("error") and (popup_label or bagla.get("kind") in {"recycling", "color", "number"}):
                    # Metinde açık etiket olmasa bile kanonik renk/sayı/
                    # geri dönüşüm bağından etiket üretilebilir. Nesne bağında
                    # ise sessiz beat'e zorunlu rozet eklenmez.
                    kanonik_etiket = bagla.get("popup_label")
                    # Renk/sayı/hedef kanonik kayıttan gelir. Nesne etiketinde
                    # yalnız aynı kavramın Unicode/büyük-küçük harf varyantı
                    # düzeltilir; farklı bir nesne sessizce uydurulmaz.
                    if kanonik_etiket and (bagla.get("kind") in {"recycling", "color", "number"}
                                           or yalin(popup_label) == yalin(kanonik_etiket)):
                        popup_label = str(kanonik_etiket)
                        popup_tur = ("renk" if bagla.get("kind") in {"recycling", "color"}
                                     else "sayi" if bagla.get("kind") == "number" else "nesne")
                beat = dict(
                    spoken_text=satir, duration=beat_sure, background=bg, camera_angle=kamera,
                    action=action, visual_prompt=visual, oyun=oyun or "", sarki=si, bolum=bi, satir=li,
                    sfx=efekt, sfx_varyant=hv or "", emotion=emotion,
                    popup_label=popup_label, popup_tur=popup_tur, safe_zone="center_80")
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
                    beat["question_wait_seconds"] = QUESTION_PAUSE
                    beat["question_marker_zone"] = "top_center"
                    beat["question_marker_pos"] = list(QUESTION_MARK_POS)
                beatler.append(beat)
                sayac[bg] = sayac.get(bg, 0) + 1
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
    for si, q in enumerate(b.get("sarkilar") or []):
        if si >= len(sarki_sonuclari or []) or si >= len(baslangiclar or []):
            continue
        gbas = float(baslangiclar[si])
        sayaclar = {}
        for s in sarki_sonuclari[si].get("satirlar") or []:
            bi = s.get("bolum", 0)
            li = sayaclar.get(bi, 0)
            sayaclar[bi] = li + 1
            x = q["bolumler"][bi] if bi < len(q.get("bolumler") or []) else {}
            beatler = x.get("beatler") or []
            temel = dict(beatler[li]) if li < len(beatler) else dict(
                spoken_text=str(s.get("metin") or ""), background=x.get("sahne") or "park",
                camera_angle=KAMERALAR[sira % len(KAMERALAR)], action="",
                visual_prompt=f"{KARAKTER_TANIMI} | {STIL_KILIDI}",
                oyun="", sarki=si, bolum=bi, satir=li)
            temel["bas"] = round(gbas + float(s["bas"]), 2)
            temel["son"] = round(gbas + float(s["son"]), 2)
            temel["duration"] = round(float(s["son"]) - float(s["bas"]), 2)
            if not temel.get("sfx"):
                _ef, _hv = _sfx.sec(str(s.get("metin") or ""), temel.get("oyun", ""),
                                    bolum_basi=(li == 0), varyant=sira)
                temel["sfx"], temel["sfx_varyant"] = _ef, _hv or ""
            if not temel.get("emotion"):
                temel["emotion"] = _sfx.duygu(str(s.get("metin") or ""), temel.get("sfx", ""))
            if "popup_label" not in temel:
                temel["popup_label"], temel["popup_tur"] = _popup_sec(
                    str(s.get("metin") or ""), "", b.get("nesneler") or {})
            # Q3/Q6: gerçek satır metni ve gerçek ses timestamp'i zamanlı JSON'a kilitlenir.
            temel["spoken_text"] = str(s.get("metin") or temel.get("spoken_text") or "")
            if "?" in temel["spoken_text"]:
                from .kalite_kurallari import QUESTION_MARK_POS, QUESTION_PAUSE
                temel["question_wait_seconds"] = QUESTION_PAUSE
                temel["question_marker_zone"] = "top_center"
                temel["question_marker_pos"] = list(QUESTION_MARK_POS)
                temel["question_wait"] = {"bas": temel["son"], "son": round(temel["son"] + QUESTION_PAUSE, 2)}
            else:
                temel.pop("question_wait", None)
            if temel.get("popup_label"):
                from .kalite_kurallari import POPUP_POSITIONS
                temel["popup_zone"] = "top"
                temel.setdefault("popup_pos", list(POPUP_POSITIONS[sira % 2]))
            cikis.append(temel)
            sira += 1
    return cikis
