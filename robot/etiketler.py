"""Etiket genişletme: bölümün konusuyla ilgili + evrensel (TR/EN) etiketler.

YouTube etiket toplamı 500 karakterle sınırlı; burada 480 karaktere sığacak,
tekrarı olmayan, konuya bağlı etiket listesi üretilir. Sıra: yazarın verdiği
özel etiketler, konu etiketleri, evrensel etiketler.
"""

EVRENSEL = ["çocuk şarkıları", "bebek şarkıları", "okul öncesi", "çizgi film",
            "kids songs", "children songs", "nursery rhymes", "baby songs",
            "toddler songs", "kids learning videos", "preschool learning"]

# Anahtarlar sadeleştirilmiş (ASCII) metinde aranır; etiketler TR + EN karışık eklenir.
KONU_ETIKETLERI = [
    (("trafik", "isik", "yaya"), ["trafik ışıkları şarkısı", "kırmızı ışıkta dur", "yeşil ışıkta geç",
                               "yaya geçidi şarkısı", "trafik kuralları çocuk", "red light green light song",
                               "traffic light song for kids", "traffic safety for kids", "pedestrian crossing song"]),
    (("hayvan", "ciftlik", "sincap", "koyun", "inek", "orde", "kedi", "kopek", "kurbaga", "tavsan"),
     ["hayvan sesleri şarkısı", "çiftlik hayvanları şarkısı", "bebek hayvanlar", "animal sounds song",
      "farm animals song for kids", "learn animal sounds"]),
    (("renk", "boyama", "boya"), ["renkler şarkısı", "renkleri öğrenelim", "colors for kids",
                               "color song for toddlers", "learn colors"]),
    (("sekil", "geometri"), ["şekiller şarkısı", "shapes for kids", "shape song",
                           "circle square triangle for kids"]),
    (("sayi", "rakam", "sayma"), ["sayılar şarkısı", "1'den 10'a saymayı öğrenelim", "numbers for kids",
                               "counting song for toddlers", "learn numbers"]),
    (("harf", "alfabe"), ["harfler şarkısı", "alfabeyi öğrenelim", "alphabet song for kids", "abc song"]),
    (("tasit", "araba", "ucak", "gemi", "tren", "otobus"), ["taşıtlar şarkısı", "vehicles song for kids",
                                                          "things that go"]),
    (("meyve", "sebze"), ["meyveler şarkısı", "sebzeler şarkısı", "fruits song for kids",
                         "vegetables song for kids"]),
    (("beden", "vucut", "organ"), ["vücudumuz şarkısı", "organları öğrenelim", "body parts song for kids"]),
    (("duygu", "mutlu", "uzgun"), ["duygular şarkısı", "mutlu üzgün şarkısı", "feelings song for kids"]),
    (("mevsim", "doga", "hava", "yagmur", "gunes"), ["mevsimler şarkısı", "hava durumu şarkısı",
                                                    "seasons song for kids", "weather song for kids",
                                                    "nature song for kids"]),
    (("el yikama", "dis", "banyo", "temizlik", "sabun"), ["el yıkama şarkısı", "diş fırçalama şarkısı",
                                                         "hand washing song for kids", "brushing teeth song"]),
    (("uyku", "ninni", "gece"), ["uyku öncesi şarkısı", "ninni", "bedtime song for kids", "lullaby for babies"]),
    (("spor", "egzersiz"), ["spor şarkısı", "egzersiz şarkısı", "exercise song for kids", "move and groove"]),
    (("uzay", "gezegen"), ["uzay şarkısı", "gezegenler şarkısı", "space song for kids", "planets for kids"]),
    (("muzik", "enstruman", "davul", "gitar", "piyano"), ["müzik aletleri şarkısı", "instruments song for kids"]),
    (("aile", "arkadas", "polis"), ["aile şarkısı", "arkadaşlık şarkısı", "family song for kids",
                                  "friendship song for kids"]),
    (("okul", "sinif", "ogrenci"), ["okul şarkısı", "school song for kids", "ilk ders şarkıları"]),
]


def _sade(metin):
    m = str(metin or "").lower()
    for a, b in (("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c"), ("â", "a"), ("î", "i")):
        m = m.replace(a, b)
    return m


def genisle(metin, mevcut=None):
    """Konu metnine göre etiketleri çoğaltır; toplamı 480 karakter altında tutar, tekrarları eler."""
    sade = _sade(metin)
    adaylar = list(mevcut or [])
    for anahtarlar, etiketler in KONU_ETIKETLERI:
        if any(k in sade for k in anahtarlar):
            adaylar += etiketler
    adaylar += EVRENSEL
    et, top, gorulen = [], 0, set()
    for e in adaylar:
        e = str(e).strip()
        if not e:
            continue
        ana = _sade(e)
        if ana in gorulen or top + len(e) + 3 >= 480:
            continue
        gorulen.add(ana)
        et.append(e)
        top += len(e) + 3
    return et
