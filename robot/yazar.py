"""Bölüm yazarı: verilen konuyu Gemini'nin ücretsiz katmanıyla şarkılı bölüme çevirir."""
import json
import os
import re
import time

import requests

from .cizim import KAHRAMAN, KARAKTERLER, NESNELER
from .ortam import KOK, yaz
from .sahneler import SAHNELER
from .sozler import denetle, kelime_nesnesi, kelimeler, kucuk, oku, ozel_nesne, yalin

API = "https://generativelanguage.googleapis.com/v1beta"
KISILIK = {"lunis": "Luniş, tavşan, meraklı ve neşeli", "boncuk": "Boncuk, kedi, titiz", "tonton": "Tonton, ayı, yumuşak kalpli",
           "vakvak": "Vakvak, ördek, şakacı", "karamel": "Karamel, köpek, sadık ve hareketli", "bulut": "Bulut, koyun, uykucu",
           "minnos": "Minnoş, inek, cömert", "zipzip": "Zıpzıp, kurbağa, zıpır"}


class AnahtarHatasi(RuntimeError):
    """Anahtar ya da kota sorunu; konunun kendisiyle ilgisi yok."""


def _modeller(anahtar):
    r = requests.get(f"{API}/models", params={"pageSize": 200}, headers={"x-goog-api-key": anahtar}, timeout=30)
    if not r.ok:
        raise AnahtarHatasi(f"Gemini anahtarı çalışmadı (HTTP {r.status_code})")
    ad = [m["name"].split("/")[-1] for m in r.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
    uy = [a for a in ad if re.fullmatch(r"gemini-\d+(\.\d+)?-flash(-lite)?(-latest)?", a)]
    uy.sort(key=lambda a: (float(re.search(r"\d+(\.\d+)?", a)[0]), "lite" not in a), reverse=True)
    return uy or [a for a in ad if "flash" in a][:4]


def _sor(anahtar, metin):
    son = None
    for m in _modeller(anahtar)[:5]:
        for bekle in (0, 20):
            time.sleep(bekle)
            r = requests.post(f"{API}/models/{m}:generateContent", headers={"x-goog-api-key": anahtar}, timeout=240, json={
                "contents": [{"parts": [{"text": metin}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 1.0}})
            if r.ok:
                try:
                    return json.loads("".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"]))
                except (KeyError, IndexError, ValueError):
                    son = f"{m}: cevap okunamadı"
                    break
            son = f"{m}: HTTP {r.status_code}"
            if r.status_code not in (429, 500, 503):
                break
    raise AnahtarHatasi(f"Gemini cevap vermedi ({son}). Ücretsiz günlük hak dolmuş olabilir.")


class KonuUygunDegil(RuntimeError):
    """Konu 3-6 yaş çocuk videosuna çevrilemiyor."""


KONU = """KONU (kanal sahibinin isteği): {konu}
{not_}Bölümün tamamı bu konuyu anlatır. Konu genişse küçük çocuğa en uygun 3-5 somut bilgiyi seç; her şarkı bunlardan birini öğretsin.
Öğretilen her bilgi doğru olsun, emin olmadığını yazma. Başlıkta konunun adı geçsin.
Konu marka, gerçek kişi ya da tanınmış çizgi film karakteriyse onun adını kullanma, genel karşılığını anlat (ör. "süper kahraman").
Konu yetişkinlere özgü, şiddet içeren ya da küçük çocuğa hiç uygun değilse yalnızca {{"red": "kısa Türkçe neden"}} döndür.

"""


def istem(eskiler, konu=None, not_=""):
    hazir = [b for b in map(oku, sorted((KOK / "bolumler").glob("*.json"))) if not b.get("konu")]
    ornek = json.dumps(next((b for b in hazir if b.get("nesneler")), hazir[0]), ensure_ascii=False)     # bütün alanları gösteren bölüm
    kisi = "\n".join(f"- {k}: {KISILIK.get(k, '')}" for k in KARAKTERLER)
    istek = KONU.format(konu=konu, not_=f"Sahibinin notu: {not_}\nNotta istenen başlık, karakter ya da ayrıntıya uy.\n" if not_ else "") if konu else ""
    return f"""3-6 yaş çocuklar için Türkçe animasyonlu şarkı videosu bölümü yaz. Çıktı yalnızca JSON olacak, örnekle aynı alanlarda.

{istek}Bölüm tek bir küçük hikâye anlatır: başlangıç, ortadaki küçük sorun, çözüm. 4 şarkı bu hikâyenin sırayla sahneleridir; toplam süre 335-370 saniye.
Kahraman Luniş'tir: hikâye onun başından geçer, konuyu o merak eder ve öğrenir. İlk ve son şarkının "bas" karakteri lunis olur, aradaki şarkılarda ya "bas" ya "ekip" içindedir. "Luniş" adı en az 2 şarkının sözlerinde geçer ve hep satırın son kelimesidir, önünde başka kelime olur ("Gözünü açtı Luniş", "Zıplıyor tavşan Luniş"); satırın başında, ortasında ya da ek alınca ses motoru adı yutuyor.
Merak sonuna kadar sürsün: ilk şarkının ilk kıtası "kanca"daki soruyu ortaya atar, cevap 3. ya da 4. şarkıda bulunur; ilk üç şarkının son kıtası bir sonraki sahneye küçük bir merak bırakır.
Her bölüm çocuğa tek bir somut şey öğretir (sayı, renk, hayvan, alışkanlık, duygu, paylaşma, trafik, mevsim...).

Karakterler (yalnızca bunlar; "bas" ve "ekip" alanlarına soldaki kodu, sözlere ve metinlere sağdaki adı yaz):
{kisi}
Sahneler (yalnızca bunlar): {', '.join(SAHNELER)}

Görüntü:
- Sözde adı geçen nesne o anda ekranda belirir. Robotun kendi çizdiği nesneler: {', '.join(n for n in NESNELER if not re.search(r"_[0-9]|sonuk", n))}
- Bu listede olmayan ama sözlerde geçen her somut şey için "nesneler" alanını doldur: kelimenin ek alınca değişmeyen kökü -> tek emoji. Örnek: "nesneler": {{"dinozor": "🦕", "yumurta": "🥚", "yapra": "🌿"}}. Kök sözlerde geçtiği gibi olsun; bayrak, aile ve ten rengi emojileri kullanma. Emojisi olmayan şeyi sözlere koyma.
- Her şarkının sözlerinde en az 3 farklı çizilebilir nesne geçsin.
- "say" ve "kapak_nesneler" listedeki adlardan ya da "nesneler" köklerinden seçilir. kapak_nesneler konuyu gösteren 2 nesnedir.
- Sözlerde yapılabilen hareketler geçsin (zıpla, kollarını kaldır, el çırp, sağa sola sallan, koş, dön); karakterler bunları yapar.

Söz kuralları:
- Her satır 5-10 hece. Aynı kıtadaki satırların hece sayısı birbirine yakın, satır sonları kafiyeli.
- Günlük, doğru Türkçe; küçük çocuğun bildiği kelimeler. Devrik ama anlaşılır cümle olabilir, anlamsız dolgu olmaz.
- Şarkı düzeni: kita, nakarat, kita, nakarat; her biri 4 satır. İki nakarat aynı.
- Tempo ve tarz şarkıdan şarkıya değişsin; "tarz" İngilizce müzik tarifi olsun ve "Turkish children's song" içersin.
- "sure" en az 12 + satır sayısı x 8 x 60 / bpm saniye olsun, en fazla 150.
- "say" alanı yalnızca sayı sayılan şarkıda bulunur; o şarkıda "bir" sözcüğü yalnızca sayı olarak geçer.
- Korku, tehlikeli davranış, marka, ünlü çizgi film karakteri, bilinen şarkılardan alıntı, "abone ol" çağrısı yok.
- kimlik küçük harf, rakam ve tire.

YouTube metinleri (anne babalar arar ve tıklar, çocuk izler):
- baslik: en fazla 45 karakter. Ailelerin arayacağı kelimeyle başlar, merak uyandıran kısa bir soru ya da vaatle biter. Örnek: "Dinozor Şarkısı: Yumurtadan Kim Çıktı?". Kanal adını yazma, robot ekliyor.
- kanca: videonun ilk saniyelerinde ekranda duran ve açıklamanın ilk satırı olan merak cümlesi, en fazla 45 karakter, soru ya da küçük bir meydan okuma. Cevabı bölümün içinde bulunur, başlığı tekrarlamaz. Örnek: "Tık tık! Yumurtanın içinde kim var?"
- kapak_yazi: en fazla 2 kelime, büyük harf, konunun kendisi. Başlığın aynısı olmasın.
- aciklama: 2-3 cümle, 200-400 karakter. İlk cümlede konu ve Luniş geçer, sonra çocuğun ne öğreneceği söylenir. Abartı, boş övgü ve emoji yok.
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


def _metin_sorunlari(b):
    """Başlık, kanca, açıklama ve etiketler YouTube'a uygun mu?"""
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
    adli = [[x for y in q["bolumler"] for x in y["satirlar"] if "luniş" in kucuk(x)] for q in b["sarkilar"]]
    if sum(map(bool, adli)) < 2:
        s.append("Luniş'in adı en az 2 şarkının sözlerinde geçmeli")
    for x in sum(adli, []):
        k = [yalin(w) for w in kelimeler(x)]
        if len(k) < 2 or k[-1] != yalin("Luniş") or k.count(yalin("Luniş")) > 1:
            s.append(f"'{x}': Luniş adı satırda bir kez, son kelime olarak ve eksiz geçmeli")
    return s


def _sorunlar(b, eski_satirlar):
    try:
        _kahraman(b)
        s = denetle(b) or _metin_sorunlari(b)
        if s:
            return s
        for i, q in enumerate(b["sarkilar"], 1):
            ek = b.get("nesneler")
            gorunen = {kelime_nesnesi(k, ek) for y in q["bolumler"] for x in y["satirlar"] for k in kelimeler(x)} - {None}
            if len(gorunen) < 2:
                s.append(f"{i}. şarkı: sözlerde ekrana çizilebilen en az 3 farklı nesne geçmeli, şimdi {len(gorunen)}")
        tum = [k for q in b["sarkilar"] for y in q["bolumler"] for x in y["satirlar"] for k in kelimeler(x)]
        s += [f"nesneler: '{kok}' kökü sözlerdeki hiçbir kelimeyle eşleşmiyor" for kok in b.get("nesneler") or {}
              if not any(ozel_nesne(k, {kok: "x"}) for k in tum)]
        yeni = [yalin(x) for q in b["sarkilar"] for y in q["bolumler"] for x in y["satirlar"]]
        tekrar = sum(x in eski_satirlar for x in yeni) / len(yeni)
        if tekrar > 0.15:
            s.append(f"satırların %{tekrar * 100:.0f}'i eski bölümlerle aynı, yeni sözler yaz")
        return s
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        return [f"yapı bozuk: {e!r}"]


def _tek(b):
    return b[0] if isinstance(b, list) and b else b


def _gozden_gecir(anahtar, b, eski_satirlar, konu):
    """İkinci okuma: dil, kafiye ve bilgi hataları düzeltilir. Sonuç kurallara uymazsa ilk metin kalır."""
    try:
        y = _tek(_sor(anahtar, f"""Türkçe çocuk şarkısı editörüsün. Aşağıdaki bölüm JSON'unu gözden geçir ve düzeltilmiş hâlini aynı yapıda, yalnızca JSON olarak döndür.
{f'Konu: {konu}' if konu else ''}
- Bozuk, anlamsız ya da çevrilmiş gibi duran satırı doğal Türkçeyle yeniden yaz; hece sayısını koru (5-10).
- Kafiyesi tutmayan satır sonlarını düzelt. Yanlış bilgi varsa doğrusunu yaz.
- baslik ve kanca merak uyandırsın ama videoda olmayan bir şey vaat etmesin; "Luniş" adını koru.
- Sorunsuz satırlara, alan adlarına, "sure", "bpm", "bas", "ekip", "sahne" ve "kimlik" değerlerine dokunma. İki nakarat aynı kalsın.
- "nesneler" köklerinin geçtiği kelimeleri sözlerde bırak.

{json.dumps(b, ensure_ascii=False)}"""))
        s = _sorunlar(y, eski_satirlar)
    except RuntimeError as e:
        s = [str(e)]
    if s:
        yaz(f"İkinci okuma kullanılmadı: {s[0]}")
        return b
    return y


def yeni_bolum(eskiler, eski_satirlar, konu=None, not_=""):
    anahtar = os.environ.get("GEMINI_API_KEY", "").strip()
    if not anahtar:
        raise AnahtarHatasi("Bölümü yazabilmem için GEMINI_API_KEY gizli anahtarı gerekiyor (KURULUM.md, 4. adım).")
    temel = metin = istem(eskiler, konu, not_)
    for d in range(5):
        b = _tek(_sor(anahtar, metin))
        if konu and isinstance(b, dict) and b.get("red"):
            raise KonuUygunDegil(str(b["red"])[:300])
        s = _sorunlar(b, eski_satirlar)
        if not s:
            b = _gozden_gecir(anahtar, b, eski_satirlar, konu)
            b["kimlik"] = re.sub(r"[^a-z0-9-]+", "-", kucuk(str(b["kimlik"])).translate(str.maketrans("ığüşöç", "igusoc"))).strip("-")[:50] or "bolum"
            return b
        yaz(f"Taslak {d + 1} geri çevrildi: {'; '.join(s[:4])}")
        metin = temel + "\n\nSon taslağın:\n" + json.dumps(b, ensure_ascii=False) + "\n\nDüzelt:\n- " + "\n- ".join(s[:25])
    raise RuntimeError("Gemini 5 denemede kurallara uyan bölüm yazamadı.")
