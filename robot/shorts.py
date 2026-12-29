"""YouTube Shorts: uzun videonun en ilgi çekici kısmından dikey kısa kesim yapar ve yükler.

Akış: montaj, şarkıların satır zamanlarını bildiği için en iyi kesim adayını
hesaplayıp bilgi["short_adayi"] olarak yazar (nakarat, hayvan sesli ya da
ünlemli satır öne çıkar). Yükleme adımında bu modül o aralığı alır;
görüntüyü dikey çerçeveye çevirir (arka plan bulanık dolgu + ana görüntü tam
genişlikte), üste kanca yazısı ve alta "tamamı kanalda" çağrısı ekler, kısa
videoyu uzun videonun bağlantısıyla birlikte yükler.

Kesim ya da yazı çizimi bozulursa uzun video etkilenmez: yazısız yeniden
denenir, o da olmazsa hata çağırana bırakılır (çağıran, uzun videonun kaydını
çoktan yazmış olur).
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

from .ortam import CALISMA, FFMPEG, ayarlar, yaz

GEN, YUK = 1080, 1920
VARSAYILAN_HEDEF = 42          # hedef kesim süresi (sn)
EN_UZUN = 58                   # Shorts için güvenlik sınırı (sn)


def _ayar():
    try:
        return ayarlar().get("shorts") or {}
    except Exception:
        return {}


def _temiz(metin, azami=58):
    m = str(metin or "").replace("♪", " ").replace("<", "").replace(">", "")
    m = re.sub(r"https?://\S+", "", m)
    m = re.sub(r"\s+", " ", m).strip(" \t-•")
    if len(m) > azami:
        kes = m[:azami].rsplit(" ", 1)[0]
        m = (kes or m[:azami]).rstrip(",;:") + "..."
    return m


def _buyuk(metin):
    return str(metin or "").replace("i", "İ").replace("ı", "I").upper()


def _duz(metin):
    return str(metin or "").replace("İ", "i").replace("I", "ı").lower()


def _kanca_puani(satir):
    """Satırın kısa videoda tutma gücü: hayvan sesi taklidi, ünlem, tekrarlı söz."""
    puan = 0
    m = _duz(satir)
    try:
        from .hayvanses import KALIP

        if any(re.search(d, m) for d in KALIP.values()):
            puan += 25
    except Exception:
        pass
    if "!" in str(satir or ""):
        puan += 12
    kel = re.findall(r"[a-zçğıöşüâîû0-9]+", m)
    if any(a == b for a, b in zip(kel, kel[1:])):
        puan += 10                      # "vak vak", "hav hav" gibi tekrarlar
    if "?" in str(satir or ""):
        puan += 5
    return puan


def en_iyi_adaylar(bolum, sarkilar, baslangiclar):
    """Her şarkının satır zamanlarından puanlı kesim adayları üretir (güçlüden zayıfa).

    sarkilar: sarki.yap sonuçları (her biri satirlar + sure taşır).
    baslangiclar: her şarkının uzun videodaki başlangıç saniyesi.
    Giriş/veda bölümleri aday olmaz; nakarat ve kancası güçlü satırlar öne çıkar.
    """
    hedef = float(_ayar().get("hedef_sure") or VARSAYILAN_HEDEF)
    hedef = max(25.0, min(EN_UZUN - 4.0, hedef))
    adaylar = []
    for si, (q, b) in enumerate(zip(bolum.get("sarkilar") or [], sarkilar or [])):
        satirlar = [s for s in (b.get("satirlar") or []) if s.get("metin") is not None and s.get("bas") is not None]
        if not satirlar or si >= len(baslangiclar):
            continue
        gbas = float(baslangiclar[si])
        ssure = float(b.get("sure") or 0)
        for bi, kesim in enumerate(q.get("bolumler") or []):
            tur = kesim.get("tur") or ""
            if tur in ("giris", "veda"):
                continue
            grup = sorted((s for s in satirlar if s.get("bolum") == bi), key=lambda s: s["bas"])
            if not grup:
                continue
            bas_y = max(0.0, float(grup[0]["bas"]) - 0.4)
            son_y = None
            for s in sorted(satirlar, key=lambda x: x["bas"]):
                if float(s["son"]) >= bas_y + hedef:
                    son_y = float(s["son"]) + 0.6
                    break
            if son_y is None:
                son_y = (ssure - 0.3) if ssure else float(grup[-1]["son"]) + 0.6
            if ssure:
                son_y = min(son_y, ssure - 0.2)
            dur = son_y - bas_y
            if dur < 18 or dur > EN_UZUN + 12:
                continue
            ilk_satirlar = " ".join(str(s.get("metin") or "") for s in grup[:2])
            puan = (45 if tur == "nakarat" else 15) + _kanca_puani(ilk_satirlar) - abs(dur - hedef) * 0.4
            if si == 0:
                puan += 6
            adaylar.append(dict(
                bas=round(gbas + bas_y, 2), son=round(gbas + son_y, 2), sure=round(dur, 1),
                sarki=q.get("ad", ""), tur=tur, satir=_temiz(grup[0].get("metin"), 58),
                puan=round(float(puan), 1)))
    adaylar.sort(key=lambda a: -a["puan"])
    return adaylar


def yedek_adaylar(sure):
    """Zamanlama bilinmiyorsa sürenin farklı yerlerinden üç yedek kesim önerir."""
    sure = float(sure or 0)
    hedef = float(_ayar().get("hedef_sure") or VARSAYILAN_HEDEF)
    hedef = max(25.0, min(EN_UZUN, hedef))
    adaylar, gorulen = [], set()
    for i, oran in enumerate((0.16, 0.42, 0.68)):
        if sure > hedef + 5:
            bas = max(0.0, min(sure * oran, sure - hedef - 2))
        elif sure > 20:
            bas = max(0.0, sure / 2 - hedef / 2)
        else:
            bas = 0.0
        son = min(sure - 1, bas + hedef) if sure else bas + hedef
        if son - bas < 12:
            son = min(sure, bas + 12) if sure else bas + 12
        bas, son = round(bas, 2), round(son, 2)
        if (bas, son) in gorulen or son <= bas:
            continue
        gorulen.add((bas, son))
        adaylar.append(dict(bas=bas, son=son, sure=round(son - bas, 1), sarki="", tur="",
                            satir="", puan=30 - i * 10))
    return adaylar


def _aday_yedek(bilgi):
    """montaj aday hesaplamadıysa (eski kayıtlar): sürenin yaklaşık üçte birinden kes."""
    aday = yedek_adaylar(bilgi.get("sure"))[0]
    baslik = str(bilgi.get("title") or "").split("|")[0]
    return dict(aday, satir=_temiz(baslik))


def tahmini_adaylar(bolum, toplam_sure):
    """Eski videolar için kesim aralıklarını bölüm yapısından tahmin eder.

    Eski üretimlerde satır zamanları saklanmadığı için şarkı süreleri ve bölüm
    satır sayılarından zaman çizelgesi kurulur; planlanan toplam süre, gerçek
    video süresine oranlanarak ölçeklenir. Puanlama en_iyi_adaylar ile aynıdır.
    """
    toplam_sure = float(toplam_sure or 0)
    if not bolum or toplam_sure <= 0 or not bolum.get("sarkilar"):
        return yedek_adaylar(toplam_sure)
    hedef = float(_ayar().get("hedef_sure") or VARSAYILAN_HEDEF)
    hedef = max(25.0, min(EN_UZUN - 4.0, hedef))
    planli, offset = [], 2.0
    for si, q in enumerate(bolum["sarkilar"]):
        ssure = float(q.get("sure") or 60)
        bolumler = q.get("bolumler") or []
        satir_sayi = sum(len(k.get("satirlar") or []) for k in bolumler) or 1
        satir_sure = ssure / satir_sayi
        yer = offset
        for kesim in bolumler:
            satirlar = kesim.get("satirlar") or []
            tur = kesim.get("tur") or ""
            if tur not in ("giris", "veda") and satirlar:
                bas_p = yer
                son_p = min(offset + ssure - 0.3, yer + hedef)
                planli.append((si, q.get("ad", ""), tur, bas_p, son_p,
                               satirlar[0], " ".join(str(x) for x in satirlar[:2])))
            yer += len(satirlar) * satir_sure
        offset += ssure
    planli_toplam = offset + 4.0
    olcek = toplam_sure / planli_toplam if planli_toplam else 1.0
    adaylar = []
    for si, ad, tur, bas_p, son_p, ilk, ilk2 in planli:
        bas, son = bas_p * olcek, son_p * olcek
        dur = son - bas
        if dur < 8 or dur > EN_UZUN + 12:
            continue
        puan = (45 if tur == "nakarat" else 15) + _kanca_puani(ilk2) - abs(dur - hedef) * 0.4
        if si == 0:
            puan += 6
        adaylar.append(dict(bas=round(bas, 2), son=round(son, 2), sure=round(dur, 1),
                            sarki=ad, tur=tur, satir=_temiz(ilk, 58), puan=round(float(puan), 1)))
    adaylar.sort(key=lambda a: -a["puan"])
    return adaylar or yedek_adaylar(toplam_sure)


def _yazi_png(yol, ust_satir):
    """Dikey çerçevenin üstüne kanca, altına çağrı yazısı çizen şeffaf PNG. Olmazsa False."""
    try:
        import skia

        from .cizim import dolgu, kutu, yazi, yazi_gen
    except Exception:
        return False
    try:
        ust = _buyuk(_temiz(ust_satir, 42))
        buyuk = bool(_ayar().get("kanca_buyuk", True))
        boy = 98 if buyuk else 86

        def sar(boy_):
            satirlar, cur = [], ""
            for kel in ust.split():
                dene = (cur + " " + kel).strip()
                if cur and yazi_gen(dene, boy_) > GEN - 130:
                    satirlar.append(cur)
                    cur = kel
                else:
                    cur = dene
            if cur:
                satirlar.append(cur)
            return satirlar

        satirlar = sar(boy) if ust else []
        while len(satirlar) > 2 and boy > 48:
            boy -= 7
            satirlar = sar(boy)
        if len(satirlar) > 2:
            satirlar = satirlar[:2]
            satirlar[1] = satirlar[1].rstrip(".") + "..."

        s = skia.Surface(GEN, YUK)
        c = s.getCanvas()
        c.clear(skia.ColorTRANSPARENT)
        if satirlar:
            gen = min(GEN - 80, max(yazi_gen(x, boy) for x in satirlar) + 110)
            satir_h = boy * 1.22
            hap_h = satir_h * len(satirlar) + 52
            x, y = (GEN - gen) / 2, 66
            kutu(c, x, y, gen, hap_h, hap_h * 0.30, dolgu("#2b2140", 185))
            baslangic = y + (hap_h - satir_h * len(satirlar)) / 2 + boy * 0.82
            for i, satir in enumerate(satirlar):
                yazi(c, satir, GEN / 2, baslangic + i * satir_h, boy, "#ffffff", "#2b2140", max(4, boy * 0.15))
        alt = "TAMAMI KANALDA"
        boy2 = 66 if buyuk else 62
        gen2 = min(GEN - 80, yazi_gen(alt, boy2) + 90)
        hap2_h = int(boy2 * 1.7)
        x2, y2 = (GEN - gen2) / 2, YUK - 380
        kutu(c, x2, y2, gen2, hap2_h, hap2_h * 0.32, dolgu("#ff5d8f", 225))
        yazi(c, alt, GEN / 2, y2 + hap2_h / 2 + boy2 * 0.34, boy2, "#ffffff", "#2b2140", max(3, boy2 * 0.12))
        s.makeImageSnapshot().save(str(yol), skia.kPNG, 100)
        return Path(yol).exists()
    except Exception as e:
        yaz(f"Short yazısı çizilemedi (video yazısız sürüyor): {e}")
        return False


def _baslik(aday, bilgi):
    hook = _temiz((aday or {}).get("satir") or str(bilgi.get("title") or "").split("|")[0], 62)
    if not hook:
        hook = "Luniş ile Öğreniyorum"
    return f"{hook} #shorts"[:100]


def _aciklama(baslik, bilgi, uzun_id):
    try:
        kanal = ayarlar().get("kanal_adi", "")
    except Exception:
        kanal = ""
    sat = [baslik.replace(" #shorts", "").strip(), ""]
    uzun_baslik = str(bilgi.get("title") or "").split("|")[0].strip()
    if uzun_baslik:
        sat.append(f"Bu kısa kesim şu şarkıdan: {uzun_baslik}")
    if uzun_id:
        sat += ["", f"Tamamını izle: https://youtu.be/{uzun_id}"]
    if kanal:
        sat += ["", kanal]
    kare = []
    for e in [*(bilgi.get("tags") or [])[:4], "shorts", "çocuk şarkıları"]:
        k = "#" + re.sub(r"[^a-z0-9çğıöşüâîû]", "", _duz(e))
        if len(k) > 2 and k not in kare:
            kare.append(k)
    sat += ["", " ".join(kare)]
    return "\n".join(sat)[:5000]


def _etiketler(bilgi):
    from .etiketler import genisle

    metin = f"{bilgi.get('title') or ''} {bilgi.get('kimlik') or ''}"
    return genisle(metin, [*(bilgi.get("tags") or []), "shorts"])


def _aralik(x):
    if isinstance(x, dict):
        return float(x.get("bas") or 0), float(x.get("son") or 0)
    return float(x[0]), float(x[1])


def _ortusme(a, b):
    return max(0.0, min(a[1], b[1]) - max(a[0], b[0]))


def farkli_sec(adaylar, adet, kullanilanlar=None):
    """Puanı yüksek ama birbirinin üstüne binmeyen adayları seçer.

    Aynı aralığın iki kez Shorts olarak çıkmaması için seçilen (ve daha önce
    kullanılmış) aralıklarla kesişimi kısa aralığın %30'unu aşan aday ilk turda
    atlanır. Adet dolmazsa eşik kademeli gevşetilir (%60, sonra %85): aday
    pencereleri şarkı bölümlerine kümelendiği için katı %30 filtresi gerçek
    koşularda 3 yerine 2 kesimde bırakıyordu. Birebir aynı pencere (%85 üstü
    kesişim) her turda elenir.
    """
    hedef = max(1, int(adet or 1))
    engeller = [_aralik(x) for x in (kullanilanlar or [])]
    secilen, alinanlar = [], set()
    sirali = sorted((a for a in (adaylar or []) if a), key=lambda a: -float(a.get("puan") or 0))
    for esik in (0.30, 0.60, 0.85):
        for aday in sirali:
            if id(aday) in alinanlar:
                continue
            aralik = _aralik(aday)
            dur = max(1.0, aralik[1] - aralik[0])
            if any(_ortusme(aralik, e) > esik * min(dur, max(1.0, e[1] - e[0])) for e in engeller):
                continue
            secilen.append(aday)
            alinanlar.add(id(aday))
            engeller.append(aralik)
            if len(secilen) >= hedef:
                return secilen
    return secilen


def video_suresi(yol):
    """Video dosyasının süresini saniye olarak döner (okunamazsa 0)."""
    r = subprocess.run([str(FFMPEG), "-i", str(yol)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def video_indir(adres, kimlik):
    """Yayınlanmış uzun videoyu YouTube'dan indirir (eskilerden Shorts için). Dönüş: dosya yolu."""
    if not adres:
        raise RuntimeError("Video adresi yok")
    exe = shutil.which("yt-dlp")
    if not exe:
        raise RuntimeError("yt-dlp kurulu değil (GitHub işinde kurulur)")
    klasor = CALISMA / "eski-videolar"
    klasor.mkdir(parents=True, exist_ok=True)
    sablon = str(klasor / f"{kimlik}.%(ext)s")
    komut = [exe, "-4", "-f", "bv*[height<=1080]+ba/b[height<=1080]/b", "--merge-output-format", "mp4",
             "-o", sablon, "--no-playlist"]
    if shutil.which("deno"):
        komut += ["--js-runtimes", "deno"]    # YouTube artik JS motoru istiyor; kosuda kuruluyor
    komut += ["--remote-components", "ejs:github"]  # JS bulmaca cozucusunu cek (yoksa formatlar gelmiyor)
    try:
        ff_yol = shutil.which(FFMPEG) if FFMPEG == "ffmpeg" else FFMPEG
        if ff_yol and Path(ff_yol).exists():
            komut += ["--ffmpeg-location", str(ff_yol)]  # goruntu+ses birlestirme icin (sistemde ffmpeg yoksa)
    except Exception:
        pass
    cookies = os.environ.get("YT_COOKIES_FILE") or ""
    if cookies and Path(cookies).exists():
        komut += ["--cookies", cookies]       # datacenter IP bot kontrolunu gecmek icin oturum
    elif (CALISMA / "cookies.txt").exists():
        komut += ["--cookies", str(CALISMA / "cookies.txt")]
    komut.append(str(adres))
    r = subprocess.run(komut, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    dosyalar = sorted(klasor.glob(f"{kimlik}.mp4"), key=lambda p: p.stat().st_mtime)
    if r.returncode or not dosyalar:
        hata = "\n".join((r.stderr or r.stdout or "").strip().splitlines()[-4:])
        raise RuntimeError(f"Video indirilemedi: {hata}")
    return dosyalar[-1]


def _yerel_short(bilgi, baslik, aciklama, uzun_id):
    """Short başlık/açıklamasının çevirileri: uzun videonun çevirileri hazırsa onları
    (uzun video bağlantısı ekleyerek) devralır; yoksa Gemini ile üretir. Üretemezse {}."""
    try:
        yer = bilgi.get("yerellesen") or {}
        sonuc = {}
        for dil, v in yer.items():
            if not isinstance(v, dict) or not str(v.get("title") or "").strip():
                continue
            acik = str(v.get("description") or "").strip()
            if uzun_id and f"https://youtu.be/{uzun_id}" not in acik:
                acik = (acik + f"\n\nhttps://youtu.be/{uzun_id}").strip()
            sonuc[dil] = {"title": str(v["title"])[:100], "description": acik[:5000]}
        if sonuc:
            return sonuc
    except Exception:
        pass
    try:
        from .ceviri import yerellestir

        return yerellestir(baslik, aciklama)
    except Exception:
        return {}


def yap(bilgi, uzun_id=None, aday=None, cikis=None):
    """Uzun videodan dikey Shorts dosyasını keser; yüklemeye hazır bilgi sözlüğü döner."""
    kaynak = Path(str(bilgi.get("video") or ""))
    if not kaynak.exists():
        raise FileNotFoundError(f"Short için uzun video bulunamadı: {kaynak}")
    aday = aday or bilgi.get("short_adayi") or ((bilgi.get("short_adaylari") or [None])[0]) or _aday_yedek(bilgi)
    sure_top = float(bilgi.get("sure") or 0)
    bas, son = float(aday.get("bas") or 0), float(aday.get("son") or 0)
    if sure_top:
        bas = max(0.0, min(bas, max(0.0, sure_top - 10)))
        son = max(bas + 10, min(son, sure_top))
    if son - bas > EN_UZUN:
        son = bas + EN_UZUN
    if son <= bas:
        aday = _aday_yedek(bilgi)
        bas, son = float(aday["bas"]), float(aday["son"])
    dur = son - bas
    kimlik = bilgi.get("kimlik") or kaynak.stem
    cikis = Path(cikis) if cikis else kaynak.parent / f"{kimlik}-short.mp4"
    cikis.parent.mkdir(parents=True, exist_ok=True)
    png = cikis.with_suffix(".png")
    yazili = _yazi_png(png, aday.get("satir") or "")

    def kes(yazili_mi, dongu_mu=False):
        zincir = ("[0:v]split=2[bg][fg];"
                  "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=18:4,eq=brightness=-0.10[sb];"
                  "[fg]scale=1080:-2[fb];"
                  "[sb][fb]overlay=(W-w)/2:(H-h)/2[v0]")
        onceki = "v0"
        komut = [str(FFMPEG), "-v", "error", "-y", "-ss", f"{bas:.2f}", "-i", str(kaynak)]
        if yazili_mi:
            komut += ["-loop", "1", "-i", str(png)]
            zincir += ";[v0][1:v]overlay=0:0[v1]"
            onceki = "v1"
        if dongu_mu and dur >= 8:
            # Döngü: son 0,6 sn, baştaki görüntü/sesle kaynaşır; video başa dönünce sıçrama olmaz, tekrar izlenir.
            k = min(0.6, dur * 0.15)
            zincir += (f";[{onceki}]split=2[don_a][don_b]"
                       f";[don_a]trim=end={dur:.3f},setpts=PTS-STARTPTS[don_main]"
                       f";[don_b]trim=end={k:.3f},setpts=PTS-STARTPTS[don_head]"
                       f";[don_main][don_head]xfade=transition=fade:duration={k:.3f}:offset={dur - k:.3f},fade=t=in:st=0:d=0.18[v]")
            zincir += (f";[0:a]asplit=2[ds_a][ds_b]"
                       f";[ds_a]atrim=end={dur:.3f},asetpts=PTS-STARTPTS[da]"
                       f";[ds_b]atrim=end={k:.3f},asetpts=PTS-STARTPTS[db]"
                       f";[da][db]acrossfade=d={k:.3f}[a]")
        else:
            dis = max(0.0, dur - 0.35)
            zincir += f";[{onceki}]fade=t=in:st=0:d=0.35,fade=t=out:st={dis:.2f}:d=0.35[v]"
            zincir += f";[0:a]afade=t=in:st=0:d=0.4,afade=t=out:st={max(0.0, dur - 0.4):.2f}:d=0.4[a]"
        komut += ["-filter_complex", zincir, "-map", "[v]", "-map", "[a]",
                  "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                  "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{dur:.2f}", str(cikis)]
        r = subprocess.run(komut, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
        return r

    dongu_ayar = bool(_ayar().get("dongu", True))
    denemeler = []
    for dnm in ((yazili, dongu_ayar), (yazili, False), (False, dongu_ayar), (False, False)):
        if dnm not in denemeler:
            denemeler.append(dnm)
    r, dongu_kullanildi = None, False
    for yazili_mi, dongu_mu in denemeler:
        r = kes(yazili_mi, dongu_mu)
        if not (r.returncode or not cikis.exists()):
            dongu_kullanildi = dongu_mu
            break
        if dongu_mu:
            yaz("Short döngü kesimi tutmadı; düz kesim deneniyor...")
        elif yazili_mi:
            yaz("Short yazılı kesilemedi; yazısız yeniden deneniyor...")
    if r is None or r.returncode or not cikis.exists():
        hata = "\n".join(((r.stderr if r else "") or "").strip().splitlines()[-6:])
        raise RuntimeError(f"Short kesilemedi: {hata}")
    if png.exists():
        png.unlink()
    baslik = _baslik(aday, bilgi)
    yaz(f"Short hazır: {cikis.name}, {bas:.1f}-{son:.1f}. sn arası ({dur:.0f} sn), 1080x1920" + ("; döngüye hazır kesildi" if dongu_kullanildi else ""))
    aciklama = _aciklama(baslik, bilgi, uzun_id)
    sonuc = dict(video=str(cikis), title=baslik, description=aciklama,
                 tags=_etiketler(bilgi), kimlik=kimlik, sure=round(dur, 1),
                 aday={k: aday.get(k) for k in ("bas", "son", "sarki", "tur", "satir")})
    yer = _yerel_short(bilgi, baslik, aciklama, uzun_id)
    if yer:
        sonuc["yerellesen"] = yer
    return sonuc


def yukle_sonra(bilgi, uzun_id, ayar, tok=None, adet=1, kullanilanlar=None):
    """Farklı aday kesimleri kesip sırayla yükler; [(video_id, short_bilgi), ...] döner.

    kullanilanlar: daha önce yüklenmiş kesimlerin (bas, son) aralıkları; bunlarla
    üst üste binen adaylar seçilmez (aynı kesim iki kez Shorts olmaz).
    """
    from . import youtube

    adaylar = list(bilgi.get("short_adaylari") or [])
    tek = bilgi.get("short_adayi")
    if tek and tek not in adaylar:
        adaylar.insert(0, tek)
    if not adaylar:
        adaylar = yedek_adaylar(bilgi.get("sure"))
    secilen = farkli_sec(adaylar, adet, kullanilanlar)
    if len(secilen) < int(adet or 1):
        # Aday pencereleri yetersiz/çok örtüşen ise yedek pencerelerle adedi tamamla.
        engeller = list(kullanilanlar or []) + [(a.get("bas"), a.get("son")) for a in secilen]
        secilen = secilen + farkli_sec(yedek_adaylar(bilgi.get("sure")), int(adet or 1) - len(secilen), engeller)
    kimlik = bilgi.get("kimlik") or "video"
    kok = Path(str(bilgi.get("video") or "")).parent
    sonuc = []
    for i, aday in enumerate(secilen):
        ad = f"{kimlik}-short.mp4" if i == 0 else f"{kimlik}-short{i + 1}.mp4"
        try:
            sb = yap(bilgi, uzun_id, aday=aday, cikis=kok / ad)
            sid = youtube.yukle(sb, ayar, tok)
        except Exception as e:
            e.sonuclar = sonuc    # yarıda kalsa bile yüklenenler kaybolmasın
            raise
        sonuc.append((sid, sb))
    return sonuc
