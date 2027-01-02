"""Bölümü tek videoda birleştirir: açılış + şarkılar + kapanış, kapak ve YouTube metinleri."""
import copy
import hashlib
import json
import re
import subprocess
from pathlib import Path

import numpy as np
import skia

from .cizim import KAHRAMAN, NESNELER, SAYI_RENK, Poz, isik, karakter_ciz, nesne, oval, yazi, yazi_gen
from .etkilesim import pencere as _question_pencere
from .klip import FPS, Klip, acilis, kart_sahnesi
from .ortam import FFMPEG, ayarlar, yaz
from .sahneler import G, Y, sahne
from .sarki import yap
from .sozler import hecele, kelimeler, kucuk, nesne_adi, renkli_firca, satir_firca_rengi

RENK = ["#ff5d8f", "#2f9bff", "#ff8a1f", "#7b5cff", "#18b38a", "#e0489b"]
HZ = 48000
ACILIS, KAPANIS = 2.0, 4.0   # açılış ve kapanış kısa: veda söylendikten sonra kartta müzik uzamasın, video net bitsin


def cingil(sure, kapanis=False):
    """Açılış/kapanış için küçük çan melodisi (tamamen burada sentezlenir)."""
    n = int(sure * HZ)
    y = np.zeros(n + HZ * 2)
    melodi = [72, 76, 79, 84, 81, 79, 76, 79, 84] if not kapanis else [84, 79, 76, 79, 77, 74, 72, 67, 72]
    bas = [48, 53, 55, 48]
    for i, m in enumerate(melodi):
        t = np.arange(int(HZ * 1.3)) / HZ
        f = 440 * 2 ** ((m - 69) / 12)
        s = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * d) for k, a, d in ((1, 1, 4.5), (2.76, 0.35, 9), (5.4, 0.12, 16)))
        b = int((0.25 + i * 0.36) * HZ)
        y[b : b + len(s)] += 0.32 * s[: len(y) - b]
    for i, m in enumerate(bas):
        t = np.arange(int(HZ * 0.9)) / HZ
        f = 440 * 2 ** ((m - 69) / 12)
        s = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 3.2)
        b = int((0.25 + i * 0.72) * HZ)
        y[b : b + len(s)] += 0.3 * s[: len(y) - b]
    y = y[:n]
    son = int(0.6 * HZ)
    y[-son:] *= np.linspace(1, 0, son)
    return np.repeat((np.tanh(y * 0.75) * 0.6)[:, None], 2, 1).astype(np.float32)


def _wav(yol):
    """ffmpeg çıktısını stereo float32 olarak okur — YAZILABİLİR kopya döner.

    ``np.frombuffer`` salt-okunur dizi verir; hayvanses/sfx karıştırma ve ducking
    sesi yerinde yazdığı için "ValueError: output array is read-only" alınıyordu.
    """
    ham = subprocess.run([FFMPEG, "-v", "error", "-i", str(yol), "-ac", "2", "-ar", str(HZ), "-f", "f32le", "-", ], capture_output=True, check=True).stdout
    return np.frombuffer(ham, np.float32).reshape(-1, 2).copy()

KONUSMA_SEVIYESI = 0.85      # konuşma/vokal anında müzik seviyesi
SORU_SEVIYESI = 0.7          # soru beklemesinde müzik seviyesi (tam sessizlik yok)


def _ducking(ses, satirlar):
    """Soru-cevap beklemesinde müziği kesmeden kısar (sidechain benzeri yumuşak zarf).

    Konuşma anında seviye %85; eski soru beklemesinde 2.5 sn, yeni etkileşimli
    görevde 3 sn boyunca %70; diğer yerlerde tam. Müzik kesintisiz akar, hız/ton
    değişmez. Hata olursa ses aynen kalır.
    """
    try:
        n = len(ses)
        if n == 0 or not satirlar:
            return ses
        zarf = np.ones(n, dtype=np.float32)
        for i, s in enumerate(satirlar):
            bas = max(0, int(float(s.get("bas") or 0) * HZ))
            son = min(n, int(float(s.get("son") or 0) * HZ))
            if son > bas:
                zarf[bas:son] = np.minimum(zarf[bas:son], KONUSMA_SEVIYESI)
            if "?" in str(s.get("metin") or s.get("spoken_text") or ""):
                q = _question_pencere(s)
                qb, qs = q["bas"], q["son"]
                b1 = max(0, min(n, int(max(0, qb - 0.15) * HZ)))
                b2 = max(0, min(n, int(qs * HZ)))
                if i + 1 < len(satirlar) and satirlar[i + 1].get("bas") is not None:
                    b2 = min(b2, max(0, min(n, int(float(satirlar[i + 1]["bas"]) * HZ))))
                if b2 > b1:
                    # Soru beklemesinde müzik %70'te kalır: tam sessizlik küçük
                    # çocukları tedirgin ediyordu. Melodi hiç kesilmez.
                    zarf[b1:b2] = np.minimum(zarf[b1:b2], SORU_SEVIYESI)
        p = max(1, int(0.15 * HZ))           # yumuşak kenarlar (0.15 sn)
        if p > 1:
            dolgu = p // 2
            zarf = np.convolve(np.pad(zarf, dolgu, mode="edge"),
                               np.ones(p, dtype=np.float32) / p, mode="valid")[:n]
        return (ses * zarf[:, None]).astype(np.float32)
    except Exception:
        return ses


def _ekip(bolum):
    ad = [KAHRAMAN] if any(KAHRAMAN in (q["bas"], *q["ekip"]) for q in bolum["sarkilar"]) else []      # kapakta ve açılışta en önde
    for q in bolum["sarkilar"]:
        for k in [q["bas"], *q["ekip"]]:
            if k not in ad:
                ad.append(k)
    return ad[:5]


def _kapak_nesneleri(bolum):
    """Kapaktaki/açılıştaki nesneler; söz fırçayı renkli dediyse (pembe fırça) kapaktaki fırça da o renkte olur."""
    adlar = list(bolum.get("kapak_nesneler") or [])
    rn = None
    for q in bolum["sarkilar"]:
        for b in q["bolumler"]:
            for satir in b["satirlar"]:
                rn = satir_firca_rengi(kelimeler(satir))
                if rn:
                    break
            if rn:
                break
        if rn:
            break
    return [renkli_firca(rn) if a == "disfircasi" else a for a in adlar] if rn else adlar


def kapak(bolum, yol, varyant="a"):
    """Kapak çizer. varyant: a=klasik, b=büyük yazı/uzun karakterler, c=yakın plan (Test & Compare için)."""
    parametre = {
        # Kapak da yeni üretimin bir parçasıdır: Q1 kamera bandı buraya
        # da uygulanır; karakterler ayrıca merkez %80 safe zone içinde kalır.
        "a": dict(zoom=1.00, yazi=1.0, karakter=1.0, unlem=""),
        "b": dict(zoom=1.00, yazi=1.25, karakter=1.08, unlem="!"),
        "c": dict(zoom=1.05, yazi=0.92, karakter=0.92, unlem="!"),
    }
    p = parametre.get(str(varyant or "a").lower(), parametre["a"])
    sn = bolum.get("kapak_sahne") or bolum["sarkilar"][0]["bolumler"][-1]["sahne"]
    # Kapak da video renderının parçasıdır: yüzey/ffmpeg açılmadan önce tema,
    # kamera bandı ve nesne/ikon anahtarları aynı kalite kapısından geçer.
    from .kalite_kurallari import (MAX_ZOOM, MIN_ZOOM, SAFE_ZONE_PX,
                                   KaliteKuraliHatasi, beat_hatalari)
    if any(not (MIN_ZOOM <= float(p["zoom"]) <= MAX_ZOOM) for p in parametre.values()):
        raise KaliteKuraliHatasi("Q1 kapak: kamera zoom bandı 1.00–1.05 dışına çıkamaz")
    kapak_hatalari = beat_hatalari(
        dict(spoken_text="", background=sn, camera_angle="wide shot",
             safe_zone="center_80", zoom=p["zoom"],
             object_keys=[nesne_adi(bolum, ad) for ad in _kapak_nesneleri(bolum)]),
        bolum)
    if kapak_hatalari:
        raise KaliteKuraliHatasi("Kapak render öncesi: " + " | ".join(kapak_hatalari[:8]))
    s = skia.Surface(G, Y)
    c = s.getCanvas()
    sh = sahne(sn)
    c.save()
    c.translate(G / 2, Y / 2)
    c.scale(p["zoom"], p["zoom"])
    c.translate(-G / 2, -Y / 2)
    sh.ciz(c, 2.0, 0.3)
    c.restore()
    e = _ekip(bolum)
    pz = [Poz(kol=[128, 12, 40, 100], goz="acik", agiz="a", acik=1.0, bas=-4), Poz(kol=[36, 40, 126, 14], goz="mutlu", agiz="a", acik=0.9, bas=6),
          Poz(kol=[40, 100, 40, 100], goz="mutlu", agiz="e", acik=0.9)]
    # Ayak ortası y=900; karakterin alt gölgesi de safe zone altına
    # taşmaz. Büyük kapak varyantında bile kulak/uçlar çerçeve dışına
    # çıkmayacak kadar konservatif ölçek kullanılır.
    yer = [(500, 900, 0.95), (1420, 900, 0.90), (960, 880, 0.80)][: max(1, len(e))]
    # Kapak varyantları sonradan değiştirilse bile Q1 sessizce gevşetilemez.
    sx0, sy0, sx1, sy1 = SAFE_ZONE_PX
    if any(not (sx0 <= x <= sx1 and sy0 <= y <= sy1 - 40) for x, y, _ in yer):
        raise KaliteKuraliHatasi("Q1 kapak: karakter yerleşimi merkez %80 safe zone dışına taşamaz")
    for i in sorted(range(len(yer[: len(e)])), key=lambda i: yer[i][2]):
        kx, ky, ks = yer[i]
        karakter_ciz(c, e[i], kx, ky, ks * p["karakter"], pz[i])
    for i, ad in enumerate(_kapak_nesneleri(bolum)[:2]):
        ad = nesne_adi(bolum, ad)
        cizim = ad in NESNELER
        x = ([150, 1770] if cizim else [185, 1738])[i]           # karakterlerin yüzünü kapatmasın
        c.save()
        c.translate(x, 620 if cizim else 640)
        c.rotate([-10, 10][i])
        c.scale(*[1.4 if cizim else 1.35] * 2)
        if cizim:
            oval(c, 0, 0, 170, 170, isik("#ffffff", "#ffffff", 0, 0, 170, 220, 0))
        nesne(c, ad, 0.4)
        c.restore()
    m = bolum["kapak_yazi"].replace("i", "İ").upper()
    rakam = m.replace(" ", "").isdigit()
    if p["unlem"] and not rakam and not m.endswith(("!", "?")):
        m += p["unlem"]
    enb = (330 if rakam else 250) * p["yazi"]
    boy = min(enb, enb * 1760 / yazi_gen(m, enb))
    kel = m.split()
    bos = yazi_gen(" ", boy) + boy * (0.3 if rakam else 0.1)
    x = G / 2 - (sum(yazi_gen(k, boy) for k in kel) + bos * (len(kel) - 1)) / 2
    for i, k in enumerate(kel):
        g = yazi_gen(k, boy)
        yazi(c, k, x + g / 2, 62 + boy * 0.72, boy, SAYI_RENK[(int(k) - 1) % 10] if rakam else ["#ffd84a", "#ffffff", "#7df0c8"][i % 3],
             "#ffffff" if rakam else "#2b2140", boy * 0.24)
        x += g + bos
    k2 = skia.Surface(1280, 720)
    k2.getCanvas().drawImageRect(s.makeImageSnapshot(), skia.Rect.MakeWH(1280, 720), skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))
    k2.makeImageSnapshot().save(str(yol), skia.kJPEG, 92)


def kapak_varyantlari(bolum, klasor, adet=3):
    """A/B/C kapak varyantları üretir; üretemediği varyantı atlar, olanları {harf: yol} döner."""
    klasor = Path(klasor)
    try:
        adet = max(1, min(3, int(adet or 3)))
    except (TypeError, ValueError):
        adet = 3
    sonuc = {}
    for v in ["a", "b", "c"][:adet]:
        yol = klasor / ("kapak.jpg" if v == "a" else f"kapak-{v}.jpg")
        try:
            kapak(bolum, yol, v)
        except Exception as e:
            yaz(f"Kapak varyantı ({v}) çizilemedi, atlandı: {e}")
            continue
        if Path(yol).exists():
            sonuc[v] = str(yol)
    return sonuc


def metinler(bolum, zaman, ayar):
    """YouTube başlık, açıklama ve etiketleri. YouTube sınırlarına uyar (100 / 5000 / 500)."""
    from .yazar import _kategori_turet
    kategori = str(bolum.get("kategori") or "").strip() or _kategori_turet(bolum.get("konu", ""), bolum.get("baslik", ""))
    kanal_tam = f"{ayar['kanal_adi']} - {ayar['baslik_eki']}"
    # Başlık biçimi: Konu | Kategori | Kanal (100 karaktere sığdığı kadarıyla kademeli kısalır).
    adaylar = ([f"{bolum['baslik']} | {kategori} | {kanal_tam}",
                f"{bolum['baslik']} | {kategori} | Luniş İle {ayar['baslik_eki']}",
                f"{bolum['baslik']} | {kategori} | {ayar['kanal_adi']}"] if kategori else []) \
        + [f"{bolum['baslik']} | {kanal_tam}", f"{bolum['baslik']} | {ayar['kanal_adi']}", bolum["baslik"]]
    baslik = next(a for a in adaylar if len(a) <= 100)
    # Açıklamanın ilk satırları: eğitici kazanım + oynatma listesi (YouTube önizlemesinde görünür).
    ac0 = str(bolum.get("aciklama") or "").strip()
    kzt = str(bolum.get("kazanim") or "").strip()
    if kzt and kzt[:30] not in ac0[:80]:
        ac0 = kzt + ("\n" + ac0 if ac0 else "")
    if kategori and "oynatma listesi" not in kucuk(ac0):
        parc = ac0.split("\n")
        if len(parc) > 1:      # kazanım ilk satırda; playlist ikinci satıra girer
            parc.insert(1, f"Oynatma listesi: {kategori}")
        else:                  # tek satır: kazanım satırı kalır, playlist altına eklenir
            parc.append(f"Oynatma listesi: {kategori}")
        ac0 = "\n".join(parc)
    sat = [ac0, "", *([bolum["kanca"], ""] if bolum.get("kanca") else []), "Bu videodaki şarkılar:"]
    for t, ad in zaman:
        sat.append(f"{int(t // 60):02d}:{int(t % 60):02d} {ad}")
    sat += ["", "Şarkı sözleri", ""]
    for q in bolum["sarkilar"]:
        sat.append("♪ " + q["ad"])
        gorulen = set()
        for b in q["bolumler"]:
            blok = "\n".join(b["satirlar"])
            if blok not in gorulen:
                gorulen.add(blok)
                sat += [blok, ""]
    kare = []
    for e in [ayar["kanal_adi"], *bolum.get("etiketler", [])[:2], *ayar["etiketler"][:1]]:
        k = "#" + re.sub(r"[^a-z0-9çğıöşüâîû]", "", kucuk(e))
        if len(k) > 2 and k not in kare:
            kare.append(k)
    kapanis = ayar.get("aciklama_sonu", "").strip()
    son = "\n\n".join(x for x in (kapanis, " ".join(kare)) if x)
    govde = "\n".join(sat).replace("<", "").replace(">", "").encode()[:4900 - len(son.encode())].decode(errors="ignore")   # sınır bayt cinsinden
    ac = govde.rstrip() + "\n\n" + son
    et, top = [], 0
    for e in [*bolum.get("etiketler", []), *ayar["etiketler"]]:
        if e not in et and top + len(e) + 3 < 480:
            et.append(e)
            top += len(e) + 3
    from .etiketler import genisle

    et = genisle(f"{bolum.get('konu', '')} {bolum.get('baslik', '')} {bolum.get('kimlik', '')}", et)
    return dict(title=baslik, description=ac, tags=et)


def _sahte_hizala(satirlar, sure):
    """Klon anons için uydurma hizalama: satır süreleri hece sayısıyla orantılı bölünür."""
    agir = [max(1, sum(len(hecele(k)) for k in kelimeler(s))) for s in satirlar]
    bos, toplam, t = 0.35, sum(agir), 0.35
    kullan = max(0.5, sure - 2 * bos)
    cikan = []
    for satir, w in zip(satirlar, agir):
        d = kullan * w / toplam
        kel = kelimeler(satir)
        kw = [max(1, len(hecele(k))) for k in kel]
        kt, ktop, klist = t, sum(kw), []
        for k, w2 in zip(kel, kw):
            kd = d * w2 / ktop
            klist.append([k, round(kt, 3), round(kt + kd, 3), False])  # Q6: tahmin, gerçek timestamp değil
            kt += kd
        cikan.append(dict(metin=satir, bolum=0, bas=round(t, 3), son=round(t + d, 3), k=klist,
                          timestamp_kaynagi="tahmin"))
        t += d
    return cikan


def _anons_klip(yol, bolum, sarki, kesim, sure, renk, konuklar, varyant, konu, satirlar=None):
    """Klon anonsun üstüne gerçek word-level hizalamayla sahne çizer."""
    if not satirlar:
        raise ValueError("Q6: klon anons için gerçek word-level timestamp kaydı yok")
    q2 = dict(sarki, bolumler=[kesim])
    vurus = [i * 0.55 for i in range(int(sure / 0.55) + 2)]
    Klip(q2, satirlar, vurus, sure, renk, bolum.get("nesneler"),
         konuklar, varyant=varyant, konu=konu).yaz(yol)


def video(bolum, klasor):
    """Bölümün tamamını üretir, bilgilerini döner."""
    from .kalite_kurallari import (KaliteKuraliHatasi, altyazi_kontrolu, on_render_kontrol,
                                   onar_metadata, rapor_yaz, soru_zamanlama_kontrolu)
    from .video_kurallari import gelecek_bayragi, gelecek_kurallari_istendi

    # Doğrudan montaj.video çağrısında da kısmi bayraklı plan aynı whole-plan
    # metadata'sıyla yükselir; diske burada ayrıca yazılmaz.
    if gelecek_kurallari_istendi(bolum):
        gelecek_bayragi(bolum)

    # Doğrudan montaj.video çağrısı da aynı render öncesi kapıdan geçmelidir.
    if not any(x.get("beatler") for q in bolum.get("sarkilar") or [] for x in q.get("bolumler") or []):
        from .storyboard import storyboard_uret
        storyboard_uret(bolum)
    try:
        on_render_kontrol(bolum, bolum)
    except KaliteKuraliHatasi:
        onar_metadata(bolum)
        on_render_kontrol(bolum, bolum)
    ayar = ayarlar()
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    parca, sesler, zaman, t = [], [], [], 0.0
    hayvan_sesleri, sarki_baslari, sfx_efektleri = [], [], []
    anons_giris_satirlari = []

    def ekle(yol, ses, sure):
        nonlocal t
        n = int(round(sure * FPS)) * HZ // FPS
        ses = ses[:n] if len(ses) >= n else np.vstack([ses, np.zeros((n - len(ses), 2), np.float32)])
        parca.append(yol)
        sesler.append(ses)
        t += n / HZ

    from . import hayvanses, sesklon, sfx

    anons = sesklon.hazirla(bolum, klasor)   # giriş/veda kendi sesinle; olmazsa şarkılar anonsları da söyler
    if anons is not None:
        # Sidecar bozuk/tahminli ise şarkıları klonsuz modda üretmeden önce
        # normal yola dön; aksi halde giriş/veda sesleri eksik kalabilir.
        if not sesklon.anons_satirlari(klasor, "giris") or not sesklon.anons_satirlari(klasor, "veda"):
            anons = None
    ayri = anons is not None
    if ayri:
        yaz("Giriş/veda anonsları kendi sesinle geliyor; şarkılar kadın sesiyle kalıyor.")
    sarkilar = []
    for i, q in enumerate(bolum["sarkilar"]):
        yaz(f"Şarkı {i + 1}/{len(bolum['sarkilar'])}: {q['ad']}")
        sarkilar.append(yap(q, klasor, i + 1, ayar["sarki"], anons_ayri=ayri))
        if gelecek_kurallari_istendi(bolum):
            # Yeni kuraldaki SFX karışımı zamanlı storyboard'dan önce yapılır;
            # bu erken geçiş aynı beat'i şarkı-içi kelime zamanlarıyla günceller.
            from .storyboard import zamanli

            zamanli(dict(bolum, sarkilar=[q]), [sarkilar[-1]], [t])
        # Q3/Q6: gerçek ses ve kelime timestamp'leri geldi; animasyon karesi/ffmpeg
        # açılmadan önce soru boşluğu ve altyazı zamanlaması denetlenir.
        ses_satirlar = sarkilar[-1].get("satirlar") or []
        ses_hatalar = soru_zamanlama_kontrolu(ses_satirlar, sarkilar[-1].get("sure")) + altyazi_kontrolu(ses_satirlar)
        if ses_hatalar:
            raise KaliteKuraliHatasi(f"Şarkı {i + 1} gerçek ses denetimi: " + " | ".join(ses_hatalar[:8]))
    yaz("Açılış çiziliyor")
    konuklar = [nesne_adi(bolum, n) for n in _kapak_nesneleri(bolum)]
    # Bölüme özgü varyant tohumu: aynı oyun başka videoda başka türlü çizilir (ayna yön, renk, yer, çekim).
    # Luniş, arkadaşlar ve ses aynı kalır; animasyon her videoda değişir (YouTube tekrarlı içerik cezası olmasın).
    varyant = int(hashlib.md5(f"{bolum['kimlik']}|{bolum.get('konu', '')}|{bolum['baslik']}".encode()).hexdigest()[:8], 16)
    konu_etiketi = f"{bolum['kimlik']} {bolum['baslik']} {bolum.get('konu', '')}"
    # Kartın arka planı sabit değil: konunun mekân kilidine/temasına uyan sahne
    # `kart_sahnesi` ile seçilir (mekânı kilitli konularda Q5b kapısı için şart).
    acilis(klasor / "k0.mp4", bolum.get("kanca") or bolum["baslik"], _ekip(bolum), ACILIS,
           ust=ayar["kanal_adi"], nesneler=konuklar, konu=bolum.get("konu") or bolum.get("baslik") or "",
           bolum=bolum)
    ekle(klasor / "k0.mp4", cingil(ACILIS), ACILIS)
    acilis_bitis = t
    if ayri:
        giris_yol, veda_yol, giris_b, veda_b = anons
        anons_giris_satirlari = sesklon.anons_satirlari(klasor, "giris")
        sure_g = round(len(_wav(giris_yol)) / HZ * FPS) / FPS
        yaz(f"Klon giriş anonsu çiziliyor ({sure_g:.0f} sn)")
        _anons_klip(klasor / "kg0.mp4", bolum, bolum["sarkilar"][0], giris_b, sure_g, RENK[0], konuklar, varyant, konu_etiketi,
                    satirlar=sesklon.anons_satirlari(klasor, "giris"))
        ekle(klasor / "kg0.mp4", _wav(giris_yol), sure_g)
    for i, (q, b) in enumerate(zip(bolum["sarkilar"], sarkilar)):
        sarki_baslari.append(t)    # Shorts kesiminin uzun videodaki yeri buradan hesaplanır
        yol = klasor / f"k{i + 1}.mp4"
        sure = round(b["sure"] * FPS) / FPS
        yaz(f"Animasyon {i + 1}/{len(sarkilar)}: {q['ad']} ({sure:.0f} sn)")
        Klip(q, b["satirlar"], b["vurus"], sure, RENK[i % len(RENK)], bolum.get("nesneler"),
             konuklar, varyant=varyant, konu=konu_etiketi).yaz(yol, lambda p: yaz(f"  %{p * 100:.0f}"))
        zaman.append((t if i else 0.0, q["ad"]))        # YouTube bölümleri 00:00 ile başlamalı ve 10 sn'den uzun olmalı
        ses = _wav(b["wav"])
        # Önce yalnız müzik/konuşma ducking'i uygulansın; tik_tak/ding ve gerçek
        # hayvan sesleri sonra eklensin ki beklemedeki efektler kısılmasın.
        ses = _ducking(ses, b["satirlar"])
        ses, kullanilan = hayvanses.karistir(ses, b["satirlar"], sarki=q)  # ilgili sahnelerde gerçek hayvan sesleri
        hayvan_sesleri.extend(kullanilan)
        ses, sfx_kull = sfx.karistir(ses, q, b["satirlar"], yeni_kurallar=gelecek_kurallari_istendi(bolum))  # beat + etkileşim efektleri (%25)
        sfx_efektleri.extend(sfx_kull)
        ekle(yol, ses, sure)
    if ayri:
        sure_v = round(len(_wav(veda_yol)) / HZ * FPS) / FPS
        yaz(f"Klon veda anonsu çiziliyor ({sure_v:.0f} sn)")
        _anons_klip(klasor / "kg9.mp4", bolum, bolum["sarkilar"][-1], veda_b, sure_v, RENK[len(sarkilar) % len(RENK)], konuklar, varyant, konu_etiketi,
                    satirlar=sesklon.anons_satirlari(klasor, "veda"))
        ekle(klasor / "kg9.mp4", _wav(veda_yol), sure_v)
    # Kapanış kartı videonun bittiği sahnede kapanır; o sahne konunun
    # temasına/mekân kilidine uymuyorsa yerine uygun sahne seçilir. (Eskiden
    # sabit "disko" idi ve mekânı kilitli konularda Q5b kapısına takılıyordu.)
    son_sahne = kart_sahnesi(bolum, (bolum["sarkilar"][-1]["bolumler"][-1] or {}).get("sahne"))
    acilis(klasor / "k9.mp4", ayar["kapanis_yazi"], _ekip(bolum), KAPANIS, son_sahne,
           ust=ayar["kanal_adi"], konu=bolum.get("konu") or bolum.get("baslik") or "", bolum=bolum)
    ekle(klasor / "k9.mp4", cingil(KAPANIS, True), KAPANIS)

    tum = np.concatenate(sesler)
    (klasor / "liste.txt").write_text("".join(f"file '{p.name}'\n" for p in parca))
    cikti = klasor / f"{bolum['kimlik']}.mp4"
    # ffmpeg'in varsayılan AAC yöntemi ara sıra tek bir "çıt" üretiyor; "fast" üretmiyor. Yine de sonuç ölçülür.
    for kazanc in (1.0, 0.85, 0.7):
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(klasor / "liste.txt"),
                        "-f", "f32le", "-ar", str(HZ), "-ac", "2", "-i", "-", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", f"volume={kazanc},alimiter=limit=0.89:level=false", "-c:a", "aac", "-aac_coder", "fast", "-b:a", "256k",
                        "-movflags", "+faststart", str(cikti)], input=tum.tobytes(), check=True)
        tepe = float(np.abs(_wav(cikti)).max())
        if tepe <= 1.0:
            break
        yaz(f"  ses tepesi {tepe:.2f}, daha düşük düzeyle yeniden yazılıyor")
    kapak_ayar = (ayar.get("kapak") or {}) if isinstance(ayar, dict) else {}
    varyantlar = {}
    if kapak_ayar.get("varyantlar", True):
        try:
            varyantlar = kapak_varyantlari(bolum, klasor, kapak_ayar.get("adet", 3))
        except Exception as e:
            yaz(f"Kapak varyantları üretilemedi (tek kapak sürüyor): {e}")
            varyantlar = {}
    if not varyantlar:
        kapak(bolum, klasor / "kapak.jpg")
        varyantlar = {"a": str(klasor / "kapak.jpg")}
    yaz(f"Kapak varyantları hazır: {', '.join(varyantlar)} (b/c, Test & Compare için saklanır)")
    bilgi = dict(video=str(cikti), kapak=str(varyantlar.get("a") or next(iter(varyantlar.values()))), sure=round(t, 1), kimlik=bolum["kimlik"],
                 puanlar=[b["puan"] for b in sarkilar], **metinler(bolum, zaman, ayar))
    # Beat-by-beat storyboard (gerçek satır zamanlarıyla): denetim sahne çeşitliliğini beat beat ölçer.
    from . import storyboard as _sb

    # Kapak tarifi: yazarın thumbnail_prompt'u; yoksa şablondan (sol Luniş, sağ dev odak, pastel).
    tp = str(bolum.get("thumbnail_prompt") or "").strip()
    if len(tp) < 40:
        from .yazar import _thumbnail_sablonu
        tp = _thumbnail_sablonu(bolum)
    bilgi["thumbnail_prompt"] = tp
    bilgi["storyboard"] = _sb.zamanli(bolum, sarkilar, sarki_baslari)
    (klasor / "storyboard.json").write_text(json.dumps(bilgi["storyboard"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Q1–Q7 render sonrası kanıtı: zamanlı beat JSON'u + gerçek ses satırları.
    # Klon girişinin sidecar zamanları da uzun video eksenine taşınır; hook
    # denetimi yalnız şarkı gövdesindeki geç bir satıra bakmasın.
    global_satirlar = []
    for li, s in enumerate(anons_giris_satirlari):
        g = copy.deepcopy(s)
        g["anons"] = True
        g["sarki"] = -1                 # şarkı beat'i/SFX eşleşmesine girmez
        g["satir"] = li
        for alan in ("bas", "son"):
            if g.get(alan) is not None:
                g[alan] = round(float(g[alan]) + float(acilis_bitis), 4)
        if g.get("bas") is not None:
            g["video_bas"] = g["bas"]
        for k in g.get("k") or []:
            if len(k) >= 3 and k[1] is not None and k[2] is not None:
                k[1] = round(float(k[1]) + float(acilis_bitis), 4)
                k[2] = round(float(k[2]) + float(acilis_bitis), 4)
        pencere = g.get("question_wait")
        if isinstance(pencere, dict):
            for alan in ("bas", "son"):
                if pencere.get(alan) is not None:
                    pencere[alan] = round(float(pencere[alan]) + float(acilis_bitis), 4)
        global_satirlar.append(g)
    for si, (q, b_s, bas0) in enumerate(zip(bolum["sarkilar"], sarkilar, sarki_baslari)):
        for s in b_s.get("satirlar") or []:
            g = copy.deepcopy(s)
            g["sarki"] = si
            for alan in ("bas", "son"):
                if g.get(alan) is not None:
                    g[alan] = round(float(g[alan]) + float(bas0), 4)
            for k in g.get("k") or []:
                if len(k) >= 3 and k[1] is not None and k[2] is not None:
                    k[1] = round(float(k[1]) + float(bas0), 4)
                    k[2] = round(float(k[2]) + float(bas0), 4)
            pencere = g.get("question_wait")
            if isinstance(pencere, dict):
                for alan in ("bas", "son"):
                    if pencere.get(alan) is not None:
                        pencere[alan] = round(float(pencere[alan]) + float(bas0), 4)
            global_satirlar.append(g)
    rapor_bolum = dict(bolum, toplam_sure_sn=round(t, 4))
    kalite = rapor_yaz(klasor / "kalite-raporu.json", bilgi["storyboard"], rapor_bolum,
                       global_satirlar, toplam_sure=round(t, 4))
    bilgi["kalite_raporu"] = kalite
    bilgi["ses_satirlar"] = global_satirlar
    if not kalite["ok"]:
        raise KaliteKuraliHatasi("Render sonrası kalite raporu başarısız: " + " | ".join(kalite["errors"][:12]))
    if sfx_efektleri:
        bilgi["sfx_kullanilan"] = sorted(set(sfx_efektleri))
    if hayvan_sesleri:
        bilgi["hayvan_sesleri"] = sorted(set(hayvan_sesleri))
        kaynak = hayvanses.kaynak_metni(bilgi["hayvan_sesleri"])
        if kaynak:
            bilgi["description"] = (bilgi["description"] + "\n\n" + kaynak)[:5000]
    if varyantlar.get("b"):
        bilgi["kapak_b"] = varyantlar["b"]
    if varyantlar.get("c"):
        bilgi["kapak_c"] = varyantlar["c"]
    if len(varyantlar) > 1:
        bilgi["kapak_varyantlari"] = list(varyantlar.values())
    try:
        from . import shorts as _shorts

        adaylar = _shorts.en_iyi_adaylar(bolum, sarkilar, sarki_baslari)
        if adaylar:
            bilgi["short_adaylari"] = adaylar[:8]    # havuz geniş: yüklemede üst üste binmeyenler seçilir
            bilgi["short_adayi"] = adaylar[0]
            yaz(f"Short adayı: {adaylar[0]['sarki']} / {adaylar[0]['tur']} ({adaylar[0]['bas']:.0f}-{adaylar[0]['son']:.0f}. sn)")
    except Exception as e:
        yaz(f"Short adayı hesaplanamadı (üretim sürüyor): {e}")
    try:
        from . import altyazi as _altyazi

        srt_yol = klasor / "altyazi.srt"
        if _altyazi.yaz(srt_yol, sarkilar, sarki_baslari):
            bilgi["altyazi"] = str(srt_yol)
        ass_yol = klasor / "altyazi.ass"
        if _altyazi.yaz_ass(ass_yol, sarkilar, sarki_baslari):
            bilgi["altyazi_ass"] = str(ass_yol)       # alt güvenli bölge margin'li kanıt kopyası
    except Exception as e:
        raise KaliteKuraliHatasi(f"Q6 altyazı üretimi başarısız: {e}") from e
    try:
        from .ceviri import yerellestir

        yer = yerellestir(bilgi["title"], bilgi["description"])
        if yer:
            bilgi["yerellesen"] = yer
            yaz(f"Yerelleştirme hazır: {', '.join(yer)}")
    except Exception as e:
        yaz(f"Yerelleştirme atlandı (Türkçe yayın sürüyor): {e}")
    (klasor / "bilgi.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=2), encoding="utf-8")
    yaz(f"Video hazır: {cikti.name}, {t / 60:.1f} dakika, {cikti.stat().st_size / 1e6:.0f} MB")
    return bilgi
