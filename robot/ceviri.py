"""Başlık/açıklama yerelleştirmesi: uzun videonun Türkçe başlık ve açıklamasını
YouTube'un `localizations` alanına girecek şekilde dillere çevirir.

Her dil ayrı çağrıyla, tam metin ve doğal anlatımla çevrilir; sonuç katı
kontrollerden geçer (kanal adı başlıkta, tüm bağlantılar birebir, kesinti yok,
doğru alfabe). Kontrolü geçemeyen dil bir kez daha denenir, yine geçemezse o dil
atılır — hatalı çeviri yayınlanmaz, Türkçe yayın asla durmaz.

Çeviri üretimde (Gemini anahtarın olduğu yerde) yapılır ve bilgi.json'a
gömülür; yükleme işi çeviriyi hazır alır. Animasyona/görüntüye etkisi yoktur:
yalnızca başlık ve açıklama metni çevrilir.
"""
import os
import re

from .ortam import ayarlar, yaz

VARSAYILAN_DILLER = ("en", "de", "es", "ar", "ru", "hi", "zh-CN", "id", "pt-BR", "bn", "ur", "ja", "fil", "vi")
DIL_ADLARI = {"en": "English", "de": "German (Deutsch)", "es": "Spanish (Español)",
              "ar": "Arabic", "ru": "Russian (Русский)", "hi": "Hindi (हिन्दी)",
              "zh-CN": "Simplified Chinese (简体中文)", "id": "Indonesian (Bahasa Indonesia)",
              "pt-BR": "Brazilian Portuguese (Português brasileiro)", "bn": "Bengali (বাংলা)",
              "ur": "Urdu (اردو)", "ja": "Japanese (日本語)", "fil": "Filipino (Tagalog)",
              "vi": "Vietnamese (Tiếng Việt)"}
DIL_NOTLARI = {
    "de": "German: friendly 'du' form.",
    "es": "Spanish: neutral and simple.",
    "ar": "Arabic: Modern Standard Arabic, simple.",
    "ru": "Russian: simple, natural Russian.",
    "hi": "Hindi: simple Devanagari script, easy words for parents.",
    "zh-CN": "Chinese: Simplified Chinese characters only (never Traditional), simple wording.",
    "id": "Indonesian: simple, warm Bahasa Indonesia.",
    "pt-BR": "Portuguese: Brazilian Portuguese, friendly 'você' form.",
    "bn": "Bengali: simple Bengali script, easy words.",
    "ur": "Urdu: Urdu script, simple words.",
    "ja": "Japanese: simple Japanese with plenty of hiragana, easy for young children and parents.",
    "fil": "Filipino: simple Tagalog/Filipino, warm tone.",
    "vi": "Vietnamese: simple Vietnamese with correct tone marks.",
}
_ALFABE = {   # o dilde başlık+açıklamada mutlaka bulunması gereken yazı aralığı
    "ru": r"[\u0400-\u04FF]", "ar": r"[\u0600-\u06FF]", "ur": r"[\u0600-\u06FF]",
    "hi": r"[\u0900-\u097F]", "bn": r"[\u0980-\u09FF]",
    "zh-CN": r"[\u4E00-\u9FFF]", "ja": r"[\u3040-\u30FF\u4E00-\u9FFF]",
}
MARKA = "Luniş ile Öğreniyorum"
_bellek = {}


def _diller():
    try:
        diller = (ayarlar().get("youtube") or {}).get("yerel_diller") or []
    except Exception:
        diller = []
    secilen = [d for d in diller if d in DIL_ADLARI]
    return secilen or list(VARSAYILAN_DILLER)


def _tek_satir(metin, azami):
    return " ".join(str(metin or "").replace("<", "").replace(">", "").split())[:azami].strip()


def _metin(metin, azami):
    m = str(metin or "").replace("<", "").replace(">", "").strip()
    if len(m) <= azami:
        return m
    kes = m[:azami].rsplit("\n", 1)[0].strip() or m[:azami].rsplit(" ", 1)[0].strip()
    return (kes or m[:azami]).strip()


def _url_listesi(metin):
    return {u.rstrip(".,;") for u in re.findall(r"https?://\S+", str(metin or ""))}


def _dogru_mu(dil, kaynak_baslik, kaynak_aciklama, title, desc):
    """Katı kalite kapısı: marka başlıkta, bağlantılar birebir, metin tam, alfabe doğru."""
    if len(title) < 3 or len(desc) < 40:
        return False
    if MARKA not in title:
        return False
    if title.casefold() == _tek_satir(kaynak_baslik, 100).casefold():
        return False    # çevrilmemiş (olduğu gibi kalmış) başlık
    if len(desc) < len(str(kaynak_aciklama or "")) * 0.35:
        return False    # özetlenmiş/kesilmiş açıklama
    if not _url_listesi(kaynak_aciklama) <= _url_listesi(desc):
        return False    # kayıp bağlantı
    alfabe = _ALFABE.get(dil)
    if alfabe and not re.search(alfabe, title + desc):
        return False
    return True


def _cevir_dil(anahtar, dil, baslik, aciklama, uyari=""):
    notlar = DIL_NOTLARI.get(dil, "")
    istem = (
        f"Target language: {dil} ({DIL_ADLARI[dil]})\n"
        "You are a professional YouTube localization expert for children's educational songs. "
        f"Translate the Turkish title and the FULL description below into {DIL_ADLARI[dil]} only.\n"
        "Rules:\n"
        "- Native, natural, idiomatic wording that a parent in that country would actually search for; "
        "translate the meaning, not word for word. Simple, warm language for parents of children aged 0-6.\n"
        f"- Keep the channel brand name '{MARKA}' EXACTLY unchanged in the title.\n"
        "- Keep every URL exactly byte-for-byte, keep emojis and line breaks, do not add or remove links.\n"
        "- Translate the FULL description completely; do not shorten, summarize or omit any line.\n"
        + (f"- Language style: {notlar}\n" if notlar else "")
        + "- Title at most 90 characters including the brand name; description at most 4800 characters.\n"
        'Return ONLY a JSON object: {"title": "...", "description": "..."}\n'
        + (uyari + "\n" if uyari else "")
        + f"\nTITLE:\n{baslik}\n\nDESCRIPTION:\n{aciklama}"
    )
    try:
        from . import yazar

        cevap = yazar._sor(anahtar, istem, 1)   # tek tur: yoğunlukta beklemeden sıradakine geç
    except Exception:
        return None
    if not isinstance(cevap, dict):
        return None
    title = _tek_satir(cevap.get("title", ""), 100)
    desc = _metin(cevap.get("description", ""), 4500)
    return {"title": title, "description": desc} if _dogru_mu(dil, baslik, aciklama, title, desc) else None


def yerellestir(baslik, aciklama):
    """Türkçe başlık/açıklamayı ayarlanan dillere çevirir; dönüş {dil: {title, description}} (geçenler)."""
    anahtar = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not anahtar or not str(baslik or "").strip():
        return {}
    sonuc = {}
    for dil in _diller():
        bellek_anahtar = (dil, baslik, aciklama)
        if bellek_anahtar in _bellek:
            if _bellek[bellek_anahtar]:
                sonuc[dil] = dict(_bellek[bellek_anahtar])
            continue
        v = _cevir_dil(anahtar, dil, baslik, aciklama)
        if v is None:   # kalite kapısından geçemedi: daha katı uyarıyla bir kez daha dene
            v = _cevir_dil(anahtar, dil, baslik, aciklama,
                           "IMPORTANT: The previous attempt FAILED quality checks (missing brand name, "
                           "missing link, truncated or untranslated text). Translate completely and carefully now.")
        _bellek[bellek_anahtar] = dict(v) if v else None
        if v:
            sonuc[dil] = v
        else:
            yaz(f"Yerelleştirme {dil} dili atlandı (kalite kontrolü); diğer diller ve Türkçe sürüyor.")
    return sonuc
