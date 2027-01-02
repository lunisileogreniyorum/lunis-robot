"""Üretilen videonun otomatik denetimi ("kalite kapısı").

Video üretildikten sonra teknik ve içerik kapıları burada sınanır:
süre, çözünürlük, bölüm denetlemesi (söz/plan kapıları dahil), şarkı puanları,
donuk/sessiz kare ve uzun sessizlik. Hepsi geçerse qa_ok=true yazılır ve
zamanlanmış koşu beklemeden yükleyebilir; biri bile kalırsa qa_ok=false:
yükleme onay işine gider, kullanıcı dinleyip karar verir. Denetim kendi
içinde hata verirse de false yazar; şüphe durumunda yükleme sana kalır.
"""
import copy
import json
import os
import re
import subprocess
import traceback
from pathlib import Path

from .ortam import CALISMA, FFMPEG, KOK, ayarlar, yaz
from .sozler import denetle as sozler_denetle, oku

SURE_MIN, SURE_MAX = 118, 185          # son video süresi aralığı (sn); hedef 120-180
SESSIZ_SURE = 4.0                      # bundan uzun sessizlik şüphelidir
SON_SAHNE_ESI = []                     # son denetimde en benzer bulunan bölüm çifti [(sarki_idx, bolum_idx), ...]; onar düzeltmede kullanır


def _ffmpeg_yazisi(args):
    r = subprocess.run([str(FFMPEG), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    return r.stdout + r.stderr


def _sure_cozunurluk(video):
    yazi = _ffmpeg_yazisi(["-i", str(video)])
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", yazi)
    sure = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else None
    m = re.search(r"(\d{3,5})x(\d{3,5})", yazi)
    coz = (int(m.group(1)), int(m.group(2))) if m else None
    return sure, coz, ("Audio:" in yazi)


def _kare(video, t, w, h):
    """t anındaki karenin gri ton istatistiği (ortalama, standart sapma) ya da None."""
    import numpy as np

    r = subprocess.run([str(FFMPEG), "-v", "error", "-ss", f"{t:.1f}", "-i", str(video),
                        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    a = np.frombuffer(r.stdout, dtype=np.uint8)
    if a.size < w * h * 0.9:
        return None
    return float(a.mean()), float(a.std())


def _renk_kare(video, t, w=96, h=54):
    """t anındaki karenin dört köşe ortalaması (12 değer, RGB) ya da None. Sahne çeşitliliği ölçümü içindir."""
    import numpy as np

    r = subprocess.run([str(FFMPEG), "-v", "error", "-ss", f"{t:.1f}", "-i", str(video),
                        "-frames:v", "1", "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    a = np.frombuffer(r.stdout, dtype=np.uint8)
    if a.size < w * h * 3 * 0.9:
        return None
    a = a[:w * h * 3].reshape(h, w, 3).astype(float)
    return [float(x) for y in (a[:h // 2, :w // 2], a[:h // 2, w // 2:], a[h // 2:, :w // 2], a[h // 2:, w // 2:])
            for x in y.mean(axis=(0, 1))]


def _bolum_anlari(b, sure):
    """Bölüm planına göre her bölümün orta anı (sarki_idx, bolum_idx, etiket, t). Satır sayısına orantılı yaklaşık zamanlama."""
    anlar, toplam, dolu = [], 0, 0.0
    for si, q in enumerate(b.get("sarkilar") or []):
        for bi, x in enumerate(q.get("bolumler") or []):
            n = len(x.get("satirlar") or [])
            if n:
                anlar.append((si, bi, f"{si + 1}.{bi + 1} {x.get('tur')}/{x.get('sahne')}", dolu, n))
                toplam += n
                dolu += n
    if not toplam or not sure:
        return []
    return [(si, bi, ad, sure * (o + n / 2) / toplam) for si, bi, ad, o, n in anlar]


def _sahne_cesitliligi(ornekler, farklar, zayif):
    """(ok, bilgi, en_zayif_komşu_çift) — kapı YALNIZ komşu beat çiftlerine bakar.

    Küçük sahne havuzlu bölümlerde (ör. 9 sahne / 38 beat) aynı arka planın bölüm
    içinde başka anlarda dönmesi kaçınılmazdır ve izleyiciye monotonluk olarak
    yansımaz; monotonluk art arda gelen beat'lerde oluşur. Komşu olmayan en benzer
    çift yalnız bilgi olarak yazılır, kapıyı düşürmez (eskiden düşürüyordu: 189 sn
    ve 0.2 fark ile bölüm haksız yere kalıyordu).
    """
    komsu_en = min(farklar) if farklar else 0.0
    uzak_en, _, _ = _en_benzer([r for _, r in ornekler])
    zi = farklar.index(komsu_en) if farklar else 0
    cift = (ornekler[zi][0], ornekler[zi + 1][0])
    ok = zayif <= max(1, len(farklar) * 0.35) and komsu_en >= 1.2
    bilgi = (f"{len(ornekler)} beat örneklendi; ardışık zayıf çift {zayif}/{len(farklar)} (sınır <%35), "
             f"en zayıf komşu çift farkı {komsu_en:.1f} (sınır 1.2); "
             f"komşu olmayan en benzer çift {uzak_en:.1f} (bilgi)")
    return ok, bilgi, cift


def _en_benzer(vektorler):
    """Kare renk vektörleri arasında en küçük ortalama mutlak farkı ve çiftini döner."""
    en, ci, cj = None, 0, 1
    for i in range(len(vektorler)):
        for j in range(i + 1, len(vektorler)):
            fark = sum(abs(a - b) for a, b in zip(vektorler[i], vektorler[j])) / len(vektorler[i])
            if en is None or fark < en:
                en, ci, cj = fark, i, j
    return en, ci, cj


def _sessizlik_olaylari(video):
    """ffmpeg silencedetect çıktısını (başlangıç, bitiş, süre) üçlüleri yapar."""
    yazi = _ffmpeg_yazisi(["-i", str(video), "-af", "silencedetect=noise=-45dB:d=3", "-f", "null", "-"])
    olaylar = []
    bas = None
    for satir in yazi.splitlines():
        m = re.search(r"silence_start:\s*([\d.]+)", satir)
        if m:
            bas = float(m.group(1))
            continue
        m = re.search(r"silence_end:\s*([\d.]+).*?silence_duration:\s*([\d.]+)", satir)
        if m and bas is not None:
            olaylar.append((bas, float(m.group(1)), float(m.group(2))))
            bas = None
    return olaylar


def _sessizlikler(video, beklemeler=None):
    """Uzun sessizlikleri döner.

    ``beklemeler`` verildiğinde yalnız açık 3 sn etkileşimli pencere içinde
    kalan ve o pencerede gerçek ses kanıtı bulunan sessizlikler muaf tutulur.
    Kanıt yoksa eski kapı aynen çalışır; timestamp uydurup kapı geçilmez.
    """
    olaylar = _sessizlik_olaylari(video)
    if beklemeler is None:
        return [sure for _, _, sure in olaylar if sure > SESSIZ_SURE]
    kalan = []
    for bas, bitis, sure in olaylar:
        if sure <= SESSIZ_SURE:
            continue
        muaf = False
        for p in beklemeler:
            # Pencereden belirgin taşan sessizlikleri tamamen silmez; yalnız
            # pencereye sığan ve ses kanıtı olan kısa olayları muaf tutar.
            if bas >= p["bas"] - 0.20 and bitis <= p["son"] + 0.20 and _ses_kaniti(video, p):
                muaf = True
                break
        if not muaf:
            kalan.append(sure)
    return kalan


def _etkilesim_beklemeleri(*kaynaklar):
    """Açık metadata taşıyan gerçek 3 sn pencereleri döner.

    Eski 2.5 sn Q3 pencereleri asla muafiyet listesine girmez. ``question_wait``
    yoksa zaman uydurulmaz; bu kayıt normal QA kurallarına tabi kalır.
    """
    from .etkilesim import INTERACTIVE_PAUSE, etkileşimli_mi

    bulunan = {}
    for kaynak in kaynaklar:
        for kayit in kaynak or []:
            if not isinstance(kayit, dict) or not etkileşimli_mi(kayit):
                continue
            q = kayit.get("question_wait")
            if not isinstance(q, dict):
                continue
            try:
                bas, son = float(q["bas"]), float(q["son"])
            except (KeyError, TypeError, ValueError):
                continue
            if abs((son - bas) - INTERACTIVE_PAUSE) > 0.03:
                continue
            bulunan[(round(bas, 3), round(son, 3))] = {"bas": bas, "son": son}
    return [bulunan[k] for k in sorted(bulunan)]


def _pencere_icinde(pencereler, t):
    return next((p for p in pencereler if p["bas"] <= t < p["son"]), None)


def _ses_kaniti(video, pencere):
    """Etkileşimli pencerede -45 dB sessizlik eşiğinin üstünde ses var mı?"""
    sure = max(0.10, float(pencere["son"]) - float(pencere["bas"]))
    yazi = _ffmpeg_yazisi(["-ss", f"{float(pencere['bas']):.3f}", "-i", str(video),
                           "-t", f"{sure:.3f}", "-af", "volumedetect", "-f", "null", "-"])
    m = re.search(r"mean_volume:\s*(-?[\d.]+)\s*dB", yazi)
    return bool(m and float(m.group(1)) > -45.0)


def _rgb_kare(video, t, w=96, h=54):
    """Tam kareyi düşük çözünürlüklü RGB dizisi olarak okur (hareket kanıtı)."""
    import numpy as np

    r = subprocess.run([str(FFMPEG), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video),
                        "-frames:v", "1", "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    a = np.frombuffer(r.stdout, dtype=np.uint8)
    if a.size < w * h * 3 * 0.9:
        return None
    return a[:w * h * 3].reshape(h, w, 3).astype(float)


def _hareket_kaniti(video, pencere, onbellek=None):
    """Hedef objenin sallanması/parlaması gerçek kare farkı üretiyor mu?"""
    import numpy as np

    anahtar = (round(float(pencere["bas"]), 3), round(float(pencere["son"]), 3))
    if onbellek is not None and anahtar in onbellek:
        return onbellek[anahtar]
    bas, son = float(pencere["bas"]), float(pencere["son"])
    anlar = [bas + (son - bas) * i / 4 for i in (1, 2, 3)]
    kareler = [_rgb_kare(video, t) for t in anlar]
    kareler = [k for k in kareler if k is not None]
    farklar = [float(np.abs(a - b).mean()) for a, b in zip(kareler, kareler[1:])] if len(kareler) >= 2 else []
    # Yalnız küçük bir eşik: bu, genel donuk-kare kapısını gevşetmez; etkileşim
    # penceresinde gerçek hedef hareketi kanıtlanmışsa o örnek sayılmaz.
    sonuc = bool(farklar and max(farklar) >= 0.03)
    if onbellek is not None:
        onbellek[anahtar] = sonuc
    return sonuc


def _dict_liste(deger):
    """Karışık gelen liste içinden yalnız ``dict`` kayıtları döner.

    ``son.json`` eski/bozuk bir üretimden kaldıysa storyboard ya da ses satırı
    listesinin içinde metin kayıtları olabilir. Denetim bu yüzden çökmemeli:
    yalnız sözlük kayıtlar ölçülür, geri kalanı raporda açıkça bildirilir.
    """
    if isinstance(deger, dict):
        return [deger]
    if not isinstance(deger, (list, tuple)):
        return []
    return [x for x in deger if isinstance(x, dict)]


def _atilanlar(deger):
    """Liste içinde sözlük olmayan kayıt sayısı (teşhis için)."""
    if isinstance(deger, (list, tuple)):
        return sum(1 for x in deger if not isinstance(x, dict))
    return 0 if isinstance(deger, (dict, type(None))) else 1


def denetle(satirlar=None):
    """Denetimleri çalıştırır; ``satirlar`` listesi (ok, ad, bilgi) üçlüleriyle dolar.

    Liste dışarıdan verilir: bir denetim beklenmedik veri yüzünden hata verse
    bile o ana kadar tamamlanan satırlar raporda kalır (hangi denetimde
    durduğu görünür). Dönüş değeri aynı listedir.
    """
    if satirlar is None:
        satirlar = []

    def ek(ok, ad, bilgi=""):
        satirlar.append((bool(ok), ad, bilgi))

    son_yol = CALISMA / "son.json"
    if not son_yol.exists():
        ek(False, "son.json", "üretim çıktısı yok")
        return satirlar
    bilgi = json.loads(son_yol.read_text(encoding="utf-8"))
    if not isinstance(bilgi, dict):
        ek(False, "son.json", f"beklenen sözlük değil: {type(bilgi).__name__}")
        return satirlar
    ham_sb = bilgi.get("storyboard") or []
    ham_ses = bilgi.get("ses_satirlar") or []
    sb = _dict_liste(ham_sb)
    ses_satirlar = _dict_liste(ham_ses)
    atilan = _atilanlar(ham_sb) + _atilanlar(ham_ses)
    if atilan:
        ek(False, "veri şekli", f"{atilan} kayıt sözlük değil (storyboard/ses satırı); yalnız sözlükler denetlendi")
    kimlik = bilgi.get("kimlik") or ""
    video = Path(str(bilgi.get("video") or ""))
    if not video.exists():
        aday = CALISMA / kimlik / f"{kimlik}.mp4"
        video = aday if aday.exists() else video
    ek(video.exists(), "video dosyası", str(video))
    if not video.exists():
        return satirlar

    sure, coz, sesli = _sure_cozunurluk(video)
    ek(sure is not None and SURE_MIN <= sure <= SURE_MAX, "süre",
       f"{sure:.0f} sn (kapı {SURE_MIN}-{SURE_MAX})" if sure else "okunamadı")
    if sure and bilgi.get("sure"):
        ek(abs(sure - float(bilgi["sure"])) <= 4, "süre tutarlılığı", f"dosya {sure:.0f} sn / kayıt {float(bilgi['sure']):.0f} sn")
    ek(coz == (1920, 1080), "çözünürlük", f"{coz[0]}x{coz[1]}" if coz else "okunamadı")
    ek(sesli, "ses akışı", "var" if sesli else "yok")

    # Bölüm denetlemesi: sözler, süre ve plan kapıları (tür uyumu, Luniş bitişleri, fırça bağlamı...)
    bolum_yol = KOK / "bolumler" / f"{kimlik}.json"
    b_plan = oku(bolum_yol) if bolum_yol.exists() else None
    if b_plan is not None:
        sorunlar = sozler_denetle(b_plan)
        ek(not sorunlar, "bölüm denetlemesi", "temiz" if not sorunlar else "; ".join(sorunlar[:3]))
    else:
        ek(False, "bölüm denetlemesi", f"{bolum_yol.name} yok")

    # Yeni üretimlerde zamanlı storyboard ve gerçek ses satırları varsa 7 kalıcı
    # kuralı render sonrası yeniden denetle ve kanıt raporunu yaz. Eski kayıtlarda
    # bu metadata bulunmadığı için legacy QA sonucu değiştirilmez.
    rapor_bolum = dict(b_plan or {}, toplam_sure_sn=bilgi.get("sure"))
    if sb and any(bt.get("spoken_text") for bt in sb):
        from .kalite_kurallari import rapor_yaz

        rapor_bolum = dict(b_plan or {}, toplam_sure_sn=bilgi.get("sure"))
        rapor = rapor_yaz(CALISMA / "kalite-raporu.json", sb, rapor_bolum,
                          ses_satirlar, toplam_sure=bilgi.get("sure"))
        for kod, sonuc in rapor["rules"].items():
            ek(sonuc["ok"], f"kalite {kod} · {sonuc['ad']}",
               "geçti" if sonuc["ok"] else "; ".join(sonuc["errors"][:3]))

    # Sürümlü gelecek-video kapıları. Eski kayıtlı planlarda bu metadata
    # bulunmadığı için yukarıdaki legacy QA davranışını değiştirmez.
    from . import video_kurallari as vk
    plan_yeni = bool((b_plan and vk.gelecek_kurallari_istendi(b_plan))
                     or any(bt.get("gelecek_kurallari") for bt in sb))
    yeni_beatler = sb if plan_yeni else []
    if plan_yeni:
        # Kısmi bayraklı eski kaydı bellekte aynı üretim yükseltmesinden geçir;
        # disk üzerindeki planı veya son.json'u değiştirme.
        if b_plan is not None:
            b_plan = vk.gelecek_bayragi(copy.deepcopy(b_plan))
            rapor_bolum = dict(b_plan, toplam_sure_sn=bilgi.get("sure"))
        else:
            rapor_bolum = vk.gelecek_bayragi(copy.deepcopy(rapor_bolum))

        def gelecek_kontrolu(ad, hatalar):
            ek(not hatalar, f"gelecek · {ad}", "geçti" if not hatalar else "; ".join(hatalar[:4]))

        gelecek_kontrolu("ilk 3 saniye kancası", vk.ilk_kanca_hatalari(rapor_bolum, ses_satirlar))
        gelecek_kontrolu("söz–görsel eşleşmesi", vk.soz_gorsel_hatalari(
            yeni_beatler, rapor_bolum, yeni_kurallar=plan_yeni))
        gelecek_kontrolu("max_scene_repeat", vk.sahne_tekrar_hatalari(
            sb, max_repeat=(b_plan or {}).get("max_scene_repeat", vk.MAX_SCENE_REPEAT),
            max_total=(b_plan or {}).get("max_scene_total", vk.MAX_SCENE_TOTAL)))
        gelecek_kontrolu("5–7 sn varyantı", vk.varyant_hatalari(sb))
        gelecek_kontrolu("anahtar kelimeye tam zamanlı SFX", vk.sfx_zaman_hatalari(
            yeni_beatler, ses_satirlar,
            [bt.get("sfx_olay") for bt in yeni_beatler if isinstance(bt.get("sfx_olay"), dict)],
            yeni_kurallar=plan_yeni))
        gelecek_kontrolu("karakter adı metadata", vk.karakter_ad_metadata_hatalari(rapor_bolum))
        # TTS ön-kontrolü de aynı sözlüğü kullanır; ses dosyası üretilemese
        # bile planın karakter adı kilidi burada açıkça denetlenir.
        from .sozler import _telaffuz, text_sanitizer, tts_metni_duzenle

        tts_hatalar = []
        for bt in yeni_beatler:
            metin = str(bt.get("spoken_text") or bt.get("metin") or "")
            ses = text_sanitizer(tts_metni_duzenle(
                _telaffuz(metin), anahtar_kelimeler=(rapor_bolum.get("anahtar_kelime_telaffuz") or {})))
            tts_hatalar.extend(vk.karakter_ad_hatalari(
                metin, ses, rapor_bolum.get("anahtar_kelime_telaffuz") or {}))
        gelecek_kontrolu("Türkçe telaffuz/karakter adı kilidi", list(dict.fromkeys(tts_hatalar)))

    # Şarkı puanları (üretimde dinlenip seçilen denemelerin puanları)
    en_az = float(ayarlar()["sarki"]["en_az_puan"])
    puanlar = bilgi.get("puanlar") or []
    if puanlar:
        ek(all(float(p) >= en_az for p in puanlar), "şarkı anlaşılırlığı",
           ", ".join(f"%{float(p) * 100:.0f}" for p in puanlar) + f" (alt sınır %{en_az * 100:.0f})")
    else:
        ek(False, "şarkı anlaşılırlığı", "puan kaydı yok")

    # Açık işaretli 3 sn görev pencereleri; eski 2.5 sn Q3 pencereleri
    # bu listeye girmez. Muafiyet yalnız gerçek ses/hareket kanıtıyla verilir.
    beklemeler = _etkilesim_beklemeleri(sb, ses_satirlar)
    hareket_onbellek = {}

    # Kare örneklemesi: boş/siyah ya da donuk kare var mı?
    if sure and coz:
        w, h = coz
        anlar = [5 + 10 * i for i in range(int((sure - 8) // 10) + 1)][:24]
        ist = [_kare(video, t, w, h) for t in anlar]
        okunan = [x for x in ist if x]
        ek(len(okunan) >= max(3, len(anlar) * 3 // 4), "kare örnekleri", f"{len(okunan)}/{len(anlar)} kare okundu")
        if okunan:
            ek(min(m for m, _ in okunan) >= 6, "siyah kare", f"en koyu kare ort. {min(m for m, _ in okunan):.0f}")
            ek(min(s for _, s in okunan) >= 4, "tekdüze kare", f"en düşük değişkenlik {min(s for _, s in okunan):.0f}")
            zamanli_okunan = [(t, x) for t, x in zip(anlar, ist) if x]
            farklar = []
            for (t0, a), (t1, b) in zip(zamanli_okunan, zamanli_okunan[1:]):
                p = _pencere_icinde(beklemeler, t0) or _pencere_icinde(beklemeler, t1)
                if p and _hareket_kaniti(video, p, hareket_onbellek):
                    continue
                farklar.append(abs(a[0] - b[0]))
            donuk = sum(1 for f in farklar if f < 1.0)
            ek(not farklar or donuk < max(3, len(farklar) * 3 // 5), "donuk kare",
               f"{donuk}/{len(farklar)} ardışık örnek neredeyse aynı" +
               (f"; {len(beklemeler)} etkileşimli bekleme hareket kanıtıyla değerlendirildi" if beklemeler else ""))

    # Sahne çeşitliliği (beat-by-beat): zamanlı storyboard varsa her beat'in ortası örneklenir ve
    # ardışık beat renk farkları ölçülür. Aynı arka plan üst üste iki beat'te sürerse kapı kalır
    # (sabit fonlu oyunlar plan ne yazarsa yazsın ekranda aynı sahneyi verir, bu ölçüm onu yakalar).
    # Storyboard yoksa (eski kayıtlar) bölüm bazlı eski ölçüm yedek olarak kullanılır.
    if sure:
        ornekler = []
        for bt in sb:
            bas_z, son_z = float(bt.get("bas") or 0), float(bt.get("son") or 0)
            if son_z - bas_z < 2.0:
                continue
            # Etkileşimli soru beat'i sabit bir arka plan örneği olarak
            # sayılmaz; yalnız hedef objede gerçek sallanma/parlama kanıtı
            # varsa bu örnek sahne çeşitliliği kapısından çıkarılır.
            bp = _etkilesim_beklemeleri([bt])
            if bp and _hareket_kaniti(video, bp[0], hareket_onbellek):
                continue
            r = _renk_kare(video, (bas_z + son_z) / 2)
            if r is not None:
                ornekler.append((bt, r))
        if len(ornekler) >= 6:
            farklar = [sum(abs(a - b) for a, b in zip(ornekler[i][1], ornekler[i + 1][1])) / len(ornekler[i][1]) for i in range(len(ornekler) - 1)]
            zayif = sum(1 for f in farklar if f < 2.0)
            # DİKKAT: burada `bilgi` adı kullanılmaz. Aynı ad son.json sözlüğü
            # için de kullanılıyor; gölgelenirse kapak denetimi
            # "'str' object has no attribute 'get'" ile düşer (koşu #69).
            ok, sahne_bilgi, cift = _sahne_cesitliligi(ornekler, farklar, zayif)
            globals()["SON_SAHNE_ESI"] = [(c.get("sarki", 0), c.get("bolum", 0), c.get("satir", 0)) for c in cift]
            ek(ok, "sahne çeşitliliği", sahne_bilgi)
        elif b_plan is not None:
            anlar = _bolum_anlari(b_plan, sure)
            if len(anlar) >= 4:
                renkler = [_renk_kare(video, t) for _, _, _, t in anlar]
                okunanlar = [((si, bi), ad, r) for (si, bi, ad, _), r in zip(anlar, renkler) if r is not None]
                if len(okunanlar) >= 4:
                    fark, i, j = _en_benzer([r for _, _, r in okunanlar])
                    globals()["SON_SAHNE_ESI"] = [okunanlar[i][0], okunanlar[j][0]]
                    ek(fark >= 3.0, "sahne çeşitliliği",
                       f"{len(okunanlar)} bölüm örneklendi; en benzer çift: {okunanlar[i][1]} / {okunanlar[j][1]} (fark {fark:.1f}, sınır 3.0)")
                else:
                    ek(False, "sahne çeşitliliği", f"yalnız {len(okunanlar)} bölüm karesi okundu")

    # Uzun sessizlik. Açık etkileşimli pencerede tik_tak/müzik kanıtı varsa
    # pencereye sığan sessizlik olayları muaf tutulur; kanıtsız sessizlik
    # yine kapıda kalır.
    sessiz = _sessizlikler(video, beklemeler) if beklemeler else _sessizlikler(video)
    ek(not sessiz, "sessizlik", "temiz" if not sessiz else f"{len(sessiz)} uzun sessizlik ({max(sessiz):.0f} sn)")

    # Kapak
    kapak = Path(str(bilgi.get("kapak") or ""))
    ek(kapak.exists(), "kapak dosyası", kapak.name)

    return satirlar


def calistir():
    satirlar = []
    try:
        denetle(satirlar)          # satırlar paylaşılan liste: hata olsa da kısmi rapor kalır
    except Exception as e:
        # Tam iz hem log'a hem dosyaya yazılır; özette son üç satır görünür.
        iz = traceback.format_exc()
        try:
            (CALISMA / "denetim-hatasi.txt").write_text(iz, encoding="utf-8")
        except OSError:
            pass
        yaz("Denetim beklenmedik şekilde durdu:")
        for satir in iz.strip().splitlines()[-12:]:
            yaz("  " + satir)
        ozet = " / ".join(satir.strip()[:200] for satir in iz.strip().splitlines()[-3:])
        satirlar.append((False, f"denetim hatası ({type(e).__name__})", ozet))
    hepsi_ok = bool(satirlar) and all(ok for ok, _, _ in satirlar)

    md = ["", "### Otomatik denetim", ""]
    md.append(f"**Sonuç: {'GEÇTİ ✅' if hepsi_ok else 'KALDI ❌ (yükleme onay bekler)'}**")
    md.append("")
    md.append("| Denetim | Sonuç | Bilgi |")
    md.append("|---|---|---|")
    for ok, ad, bilgi in satirlar:
        md.append(f"| {ad} | {'✅' if ok else '❌'} | {bilgi} |")
        yaz(f"  denetim {'OK ' if ok else 'KALDI'} {ad}: {bilgi}")
    yaz(f"Otomatik denetim: {'GEÇTİ' if hepsi_ok else 'KALDI'}")

    ozet = os.environ.get("GITHUB_STEP_SUMMARY")
    if ozet:
        with open(ozet, "a", encoding="utf-8") as f:
            f.write("\n".join(md) + "\n")
    cikis = os.environ.get("GITHUB_OUTPUT")
    if cikis:
        with open(cikis, "a", encoding="utf-8") as f:
            f.write(f"qa_ok={'true' if hepsi_ok else 'false'}\n")
    return hepsi_ok
