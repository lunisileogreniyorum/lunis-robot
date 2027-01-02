"""Kullanım:
  python -m robot konu "Dinozorlar" ["not"]   sıradaki iş bu konu olsun
  python -m robot uret [bolum.json]   seçilen konuyu, yoksa sıradaki hazır bölümü (ya da verilen dosyayı) video yapar
  python -m robot yukle               üretilen videoyu YouTube'a yükler (ardından Shorts kesimini de yükler)
  python -m robot short               son uzun videonun eksik Shorts kesimlerini tamamlar
  python -m robot eskishort [sınır]   eski videolardan eksik Shorts kesimlerini tamamlar (varsayılan sınır 2 bölüm)
  python -m robot tam                 üret + yükle
  python -m robot denetle             bütün bölüm dosyalarını kontrol eder
  python -m robot denetlevideo        üretilen videoyu otomatik denetle (qa_ok çıktısı yazar)
  python -m robot kontrol             gizli anahtarları dener, hiçbir şey yüklemez
  python -m robot analitik [csv] [ulke.csv]  Studio CSV'lerinden CTR/izlenme/ülke raporu üretir (veri/analitik.csv)
  python -m robot talep [uygula]        bekleyen konuları YouTube arama talebine göre sıralar; uygula sırayı yazar
GitHub'daki çalışmanın adımları:
  python -m robot sec [elle]          sırası gelen konuyu seçer
  python -m robot yazdir              konuyu şarkı sözlerine ve sahnelere çevirir
  python -m robot bozuldu             çalışma yarıda kaldıysa nedenini konunun altına yazar
"""
import datetime
import json
import os
import re
import sys
from pathlib import Path

from . import konu
from .ortam import CALISMA, KOK, ayarlar, durum, durum_yaz, yaz
from .sozler import VARSAYILAN_SURE, denetle, giris_veda_ekle, oku, sure_hedefi, yalin

BOLUM = KOK / "bolumler"


def _hazir_bolum_sec(tum, yapilan, i, hedef):
    """İstenen konuya uyan yazılmış planı seçer; yoksa None.

    Önce süre hedefi birebir tutan plan aranır (eski davranış). Bulunamazsa konu
    adı birebir uyan plan kabul edilir: yazılmış bir planın kendi ``hedef`` alanı
    geçerlidir. Böylece varsayılan süre hedefi (``VARSAYILAN_SURE``) yüzünden hazır
    plan bir kenarda kalıp aynı konu Gemini'ye yeniden yazdırılmaz.
    """

    def temel(b):
        return (b.get("kimlik") not in yapilan and b.get("konu")
                and "oyunlar" in b["sarkilar"][0]["bolumler"][0])

    def konu_uyuyor(b):
        return ((i.get("no") and b.get("konu_no") == i["no"])
                or (i.get("konu_id") and b.get("konu_no") == i["konu_id"])
                or _ayni(b["konu"], i["konu"]))

    # Aynı başlığı taşıyan eski bir kopya (ör. 37-emniyet-kemeri) depoda kalmış
    # olabilir; düzeltilmiş plan her zaman daha yüksek numaralıdır, o yüzden
    # adaylar yeniden eskiye taranır.
    for hedef_kapisi in (True, False):
        for y, b in reversed(tum):
            if not temel(b) or not konu_uyuyor(b):
                continue
            if hedef_kapisi and b.get("hedef") != hedef:
                continue
            if _uretilebilir(b):
                return y, b
    return None


def _etkilesim_ses_varlikleri_hazirla():
    """Yazdir/uret önünde tik_tak ve ding WAV önbelleklerini hazırlar.

    Efektler kodda sentezlenir; ilk üretimde ``calisma/sesler`` altına PCM16
    yazılır. Disk salt-okunursa bellek karıştırması devam eder, üretim durmaz.
    """
    try:
        from .sfx import kayit_efektleri

        yollar = kayit_efektleri()
        yaz("Etkileşim sesleri hazır: " + ", ".join(f"{k}={Path(v).name}" for k, v in yollar.items()))
    except Exception as e:
        yaz(f"Etkileşim ses önbelleği yazılamadı ({type(e).__name__}); sentezli karıştırma kullanılacak")


def _yeni_yaz(tum, konu=None, yapilan=()):
    from .yazar import yeni_bolum

    cikan = [b for _, b in tum if b["kimlik"] in yapilan or not b.get("konu")]      # yayınlanmamış denemeler tekrar sayılmaz
    eski = [f"{b['baslik']}: {b['aciklama']}" for b in cikan]
    satir = {yalin(s) for b in cikan for q in b["sarkilar"] for x in q["bolumler"] if x.get("tur") not in ("giris", "veda") for s in x["satirlar"]}   # giriş/veda her bölümde aynı, tekrar sayılmaz
    from .yazar import _oyun_dizisi, _ornek_bolum

    ornek_kimlik = (_ornek_bolum() or {}).get("kimlik")   # prompt'ta örnek gösterilen bölüm: oyun sırası ondan öğrenilir, "kopya" sayılmaz
    diziler = [_oyun_dizisi(b) for b in cikan if b["kimlik"] != ornek_kimlik]      # yeni bölümün animasyonu eskilerle aynı olmasın (tekrarlı içerik cezası)
    b = yeni_bolum(eski, satir, *((konu["konu"], konu.get("not", "")) if konu else ()), eski_oyunlar=diziler)
    from .video_kurallari import gelecek_bayragi

    gelecek_bayragi(b)
    no = 1 + max((int(y.name.split("-")[0]) for y, _ in tum if y.name.split("-")[0].isdigit()), default=0)
    b["kimlik"] = f"{no:02d}-{re.sub(r'^[0-9][0-9]-', '', b['kimlik'])}"      # model örnekteki sıra numarasını da taklit edebiliyor
    if konu:
        b["konu"] = konu["konu"]
        if konu.get("no"):
            b["konu_no"] = konu["no"]
    y = BOLUM / f"{b['kimlik']}.json"
    y.write_text(json.dumps(b, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    yaz(f"Yeni bölüm: {b['baslik']}")
    return y


def _ayni(a, b):
    """"El yıkama, 2-3 dakikalık" ile "el yıkama 2/3 dk" aynı konudur; süre ayrıca karşılaştırılır."""
    return yalin(sure_hedefi(a)[1]) == yalin(sure_hedefi(b)[1])


def _uretilebilir(b):
    """Üretim öncesi son kontrol: giriş/veda eklenmiş hâli denetleden geçiyor mu? (süre + konu süzgeci dahil)

    Soru-cevap bloğu kaldırıldığı için eski planlardaki "?" ve baştaki kalıp övgü
    önce sadeleştirilir; hazır bölüm bu yüzden gereksiz yere "uygun değil" sayılmaz.
    """
    from .sozler import sorucevap_sadelestir

    c = json.loads(json.dumps(b, ensure_ascii=False))
    sorucevap_sadelestir(c)
    giris_veda_ekle(c)
    return not denetle(c)


def bolum_hazirla():
    """Seçilen işin bölüm dosyasını bulur ya da yazdırır. Uygunsuz konuyu kapatıp sıradakine geçer."""
    from .yazar import KonuUygunDegil

    while True:
        i = konu.is_oku()
        yapilan = {v["kimlik"] for v in durum()["yuklenen"]}
        tum = [(y, oku(y)) for y in sorted(BOLUM.glob("*.json"))]
        if i["tur"] == "konu":
            hedef = sure_hedefi(i["konu"])[0] or sure_hedefi(i.get("not") or "")[0] or list(VARSAYILAN_SURE)
            try:
                from .oyunlar import konu_tipi

                yaz(f"Konu süzgeci: tip={konu_tipi(i['konu'] + ' ' + (i.get('not') or '')) or 'genel'}, şarkı süresi hedefi {hedef[0]}-{hedef[1]} sn")
            except Exception:
                pass
            # "oyunlar"ı olmayan yazılmış bölümler eski sürümden kalmadır, yeniden yazılır
            secim = _hazir_bolum_sec(tum, yapilan, i, hedef)
            y = secim[0] if secim else None
            if y is not None:
                yaz(f"Yazılmış plan kullanılıyor: {y.name}")
        else:
            y = next((y for y, b in tum if b["kimlik"] not in yapilan and not b.get("konu")
                      and sum(q.get("sure", 0) for q in b.get("sarkilar") or []) <= VARSAYILAN_SURE[1] and _uretilebilir(b)), None)
            if y is None and konu.siradaki_konu():
                i = konu._konu_isinden(konu.siradaki_konu())   # hazır bölüm bitti: sıradaki planlı konu
        try:
            y = y or _yeni_yaz(tum, i if i["tur"] == "konu" else None, yapilan)
        except KonuUygunDegil as e:
            yaz(f"Konu uygun değil: {e}")
            konu.yorum(i.get("no"), f"Bu konuyu çocuk videosuna çeviremedim: {e}\n\nBaşka bir konu ya da daha sade bir anlatımla yeniden açabilirsin.")
            if konu.kapat(i.get("no"), False) and konu.sec():
                continue
            konu.is_yaz(dict(i, bolum=None))
            konu._bildir(None)
            return None
        # Yazdırılan/hazır seçilen her plan yeni üretim kurallarına geçer;
        # bu işlem yalnız plan metadata'sını günceller, workflow'a dokunmaz.
        from .video_kurallari import gelecek_bayragi

        secilen = oku(y)
        onceki = json.dumps(secilen, ensure_ascii=False, sort_keys=True)
        gelecek_bayragi(secilen)
        giris_veda_ekle(secilen)  # yazdir çıktısında da kanca ilk konuşulan satır olsun
        if json.dumps(secilen, ensure_ascii=False, sort_keys=True) != onceki:
            Path(y).write_text(json.dumps(secilen, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        konu.is_yaz(dict(i, bolum=str(y)))
        konu._bildir(True)
        return y


def uret(yol=None):
    y = yol or konu.is_oku().get("bolum") or bolum_hazirla()
    if not y:
        return None
    b = oku(y)
    from .video_kurallari import gelecek_bayragi

    onceki_plan = json.dumps(b, ensure_ascii=False, sort_keys=True)
    gelecek_bayragi(b)          # uret yolu yeni kurallara geçmeden önce intro'yu üretir
    _etkilesim_ses_varlikleri_hazirla()
    if giris_veda_ekle(b):     # eski bölüm dosyalarına da sesli giriş/vedayı ekle (dosya güncellenir)
        Path(y).write_text(json.dumps(b, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # Yeniden kullanılan eski planda da sahne kuralları güncel hâliyle uygulanır:
    # giriş/veda komşu sahneyi miras alıp bitişik tekrar yapamaz, havuz dışı sahne havuza döner.
    from .yazar import _ayarla
    onceki_sahne = [x.get("sahne") for q in b["sarkilar"] for x in q["bolumler"]]
    _ayarla(b, b.get("hedef") or list(VARSAYILAN_SURE))
    if [x.get("sahne") for q in b["sarkilar"] for x in q["bolumler"]] != onceki_sahne:
        Path(y).write_text(json.dumps(b, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        yaz("Sahne planı güncel kurallarla yenilendi.")
    if json.dumps(b, ensure_ascii=False, sort_keys=True) != onceki_plan:
        Path(y).write_text(json.dumps(b, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        yaz("Bölüm yeni kalıcı video kurallarıyla güncellendi.")
    s = denetle(b)
    if s:
        sys.exit("Bölüm dosyasında sorun var:\n- " + "\n- ".join(s))

    # Q1–Q7 render öncesi kapısı. TTS/ffmpeg başlamadan önce plan ve beat
    # JSON'unu denetler; hatada önce deterministic onarım denenir.
    from .kalite_kurallari import KaliteKuraliHatasi, kalite_raporu, onar_metadata, rapor_yaz
    from .storyboard import storyboard_uret

    kalite_klasor = CALISMA / b["kimlik"]
    kalite_klasor.mkdir(parents=True, exist_ok=True)
    if not any(x.get("beatler") for q in b.get("sarkilar") or [] for x in q.get("bolumler") or []):
        storyboard_uret(b)
    rapor = kalite_raporu(b, b)
    rapor_yaz(kalite_klasor / "kalite-on-render.json", b, b)
    if not rapor["ok"]:
        # Kullanıcı onayı beklenmez: sahne/popup metadata'sı yeniden üretilir.
        _ayarla(b, b.get("hedef") or list(VARSAYILAN_SURE))
        onar_metadata(b)
        rapor = kalite_raporu(b, b)
        rapor_yaz(kalite_klasor / "kalite-on-render.json", b, b)
    if not rapor["ok"]:
        raise KaliteKuraliHatasi("Render öncesi kalite kapısı: " + " | ".join(rapor["errors"][:12]))
    yaz(f"Kalite ön-kontrolü: {rapor['passed']}/7 kural geçti")
    yaz(f"Bölüm: {b['baslik']}")
    from .montaj import video
    from .sarki import SarkiHatasi

    try:
        bilgi = video(b, CALISMA / b["kimlik"])
    except SarkiHatasi:
        if b.get("konu"):
            os.unlink(y)                    # sonraki denemede sözler yeniden yazılsın
        raise
    bilgi["konu_no"] = konu.is_oku().get("no") or konu.is_oku().get("konu_id")
    (CALISMA / "son.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=2), encoding="utf-8")
    return bilgi


def yukle():
    from . import youtube

    ayar = ayarlar()["youtube"]
    bilgi = json.loads((CALISMA / "son.json").read_text(encoding="utf-8"))
    d = durum()
    if any(v["kimlik"] == bilgi["kimlik"] for v in d["yuklenen"]):
        yaz("Bu bölüm zaten yüklenmiş, atlandı.")
        return
    tok = youtube.anahtar()
    vid = youtube.yukle(bilgi, ayar, tok)
    adres = f"https://youtu.be/{vid}"
    # Kayıt hemen yazılır ki sonraki adım bozulsa bile aynı video iki kez çıkmasın.
    kayit = dict(kimlik=bilgi["kimlik"], baslik=bilgi["title"], video=adres, gun=konu.is_oku().get("gun") or konu.bugun(),
                 tarih=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"), gizlilik=ayar["gizlilik"])
    if bilgi.get("konu_no"):
        kayit["konu_no"] = bilgi["konu_no"]
        d.get("deneme", {}).pop(str(bilgi["konu_no"]), None)
    d["yuklenen"].append(kayit)
    durum_yaz(d)
    konu.konuyu_tamamla(konu.is_oku().get("konu_id"))
    yaz(f"Yüklendi: {adres} ({ayar['gizlilik']})")
    h = youtube.kapak_koy(vid, bilgi["kapak"], tok)
    not_ = f"Kapak konamadı: {h}. Kanalı youtube.com/verify adresinde telefonla doğrulayın." if h else ""
    yaz(not_ or "Kapak kondu.")
    notlar = [not_] if not_ else []
    if bilgi.get("altyazi"):
        try:
            ah = youtube.altyazi_koy(vid, bilgi["altyazi"], tok)
            yaz("Altyazı yüklendi (Türkçe; YouTube izleyicinin diline otomatik çevirir)." if not ah else f"Altyazı konamadı: {ah}")
            if ah:
                notlar.append(f"Altyazı konamadı: {ah} (token kapsamı 'youtube.force-ssl' gerektirebilir)")
        except Exception as e:
            yaz(f"Altyazı konamadı (video yayında): {e}")
            notlar.append(f"Altyazı konamadı: {e}")
    # Shorts: uzun video yayında ve kaydı yazıldı; kesim/yükleme bozulursa uzun video etkilenmez.
    short_cfg = ayarlar().get("shorts") or {}
    if short_cfg.get("acik", True):
        try:
            from . import shorts as shorts_mod

            try:
                adet = int(short_cfg.get("adet", 3) or 3)
            except (TypeError, ValueError):
                adet = 3
            try:
                sonuclar = shorts_mod.yukle_sonra(bilgi, vid, ayar, tok, adet=adet)
            except Exception as e:
                sonuclar = getattr(e, "sonuclar", []) or []
                if sonuclar:
                    _short_kaydet(kayit, sonuclar)
                    durum_yaz(d)
                raise
            baglar = _short_kaydet(kayit, sonuclar)
            for adres_s, sb in sonuclar:
                yaz(f"Short yüklendi: https://youtu.be/{adres_s} ({sb['title']})")
            if baglar:
                durum_yaz(d)
                notlar.append("Kısa kesimler (Shorts): " + ", ".join(baglar) +
                              "\nİstersen YouTube Studio'da bu Short'ların «İlgili video» kısmına uzun videosunu bağlayabilirsin (bu bağlantı YouTube API'siyle konulamıyor, açıklama kısmında linki hazır).")
        except Exception as e:
            yaz(f"Short yüklenemedi (uzun video yayında): {e}")
            kayit["short_hata"] = str(e)[:200]
            try:
                durum_yaz(d)
            except Exception:
                pass
    konu.yayinda(bilgi, adres, ayar["gizlilik"], notlar)
    konu.IS.unlink(missing_ok=True)


def _short_kaydet(kayit, sonuclar):
    """Yüklenen Short'ları durum kaydına işler (mevcutların üstüne ekler). Yeni adresleri döner."""
    mevcut = list(kayit.get("shortlar") or ([kayit["short"]] if kayit.get("short") else []))
    detaylar = list(kayit.get("short_detay") or [])
    baglar = []
    for sid, sb in sonuclar or []:
        adres = f"https://youtu.be/{sid}"
        baglar.append(adres)
        aday = (sb or {}).get("aday") or {}
        detaylar.append(dict(id=sid, bas=aday.get("bas"), son=aday.get("son"),
                             sarki=aday.get("sarki"), satir=aday.get("satir")))
    if baglar:
        kayit["shortlar"] = mevcut + baglar
        kayit["short"] = kayit["shortlar"][0]
        kayit["short_detay"] = detaylar
        kayit.pop("short_hata", None)
        kayit.pop("eski_short_hata", None)
    return baglar


def _short_adet(cfg):
    try:
        return max(1, int((cfg or {}).get("adet", 3) or 3))
    except (TypeError, ValueError):
        return 3


def _uzun_id(kayit):
    eslesme = re.search(r"(?:v=|youtu\.be/)([\w-]{6,})", (kayit or {}).get("video") or "")
    return eslesme.group(1) if eslesme else None


def short_yukle():
    """Son yüklenen uzun videonun eksik Shorts kesimlerini tamamlar."""
    from . import shorts as shorts_mod
    from . import youtube

    bilgi = json.loads((CALISMA / "son.json").read_text(encoding="utf-8"))
    d = durum()
    kayit = next((v for v in reversed(d.get("yuklenen") or []) if v.get("kimlik") == bilgi["kimlik"]), None)
    if not kayit:
        yaz("Bu bölümün uzun videosu yüklenmemiş görünüyor; önce 'yukle' çalıştırın.")
        return
    cfg = ayarlar().get("shorts") or {}
    adet = _short_adet(cfg)
    mevcut = list(kayit.get("shortlar") or ([kayit["short"]] if kayit.get("short") else []))
    if len(mevcut) >= adet:
        yaz(f"Short'lar zaten tamam ({kayit.get('short')}).")
        return
    kullanilan = [(x.get("bas"), x.get("son")) for x in kayit.get("short_detay") or []]
    ayar = ayarlar()["youtube"]
    tok = youtube.anahtar()
    try:
        sonuclar = shorts_mod.yukle_sonra(bilgi, _uzun_id(kayit), ayar, tok,
                                          adet=adet - len(mevcut), kullanilanlar=kullanilan)
    except Exception as e:
        sonuclar = getattr(e, "sonuclar", []) or []
        _short_kaydet(kayit, sonuclar)
        kayit["short_hata"] = str(e)[:200]
        durum_yaz(d)
        raise
    baglar = _short_kaydet(kayit, sonuclar)
    if baglar:
        durum_yaz(d)
        for adres in baglar:
            yaz(f"Short yüklendi: {adres}")
    else:
        yaz("Uygun farklı kesim kalmadı.")


def eskishort(sinir=2):
    """Daha önce yayınlanmış videolardan eksik Shorts kesimlerini tamamlar.

    Kay/takvim: durum.json'daki her bölüm için önce yerel dosya, yoksa YouTube
    adresinden indirilen kopya kullanılır. Kesim aralıkları bölüm yapısından
    tahmin edilir (eski üretimlerde satır zamanları saklanmıyordu). Koşu başına
    en çok `sinir` bölüm işlenir; kota dolarsa güvenli durur, kalanlar sonraki
    koşuda yapılır.
    """
    from . import shorts as shorts_mod
    from . import youtube

    try:
        sinir = max(1, int(sinir or 2))
    except (TypeError, ValueError):
        sinir = 2
    cfg = ayarlar().get("shorts") or {}
    if not cfg.get("acik", True):
        yaz("Shorts kapalı (ayarlar.json > shorts.acik).")
        return
    adet = _short_adet(cfg)
    ayar = ayarlar()["youtube"]
    d = durum()
    tok = youtube.anahtar()
    islenen = 0
    for kayit in list(d.get("yuklenen") or []):
        if islenen >= sinir:
            break
        kimlik = kayit.get("kimlik") or ""
        mevcut = list(kayit.get("shortlar") or ([kayit["short"]] if kayit.get("short") else []))
        if not kimlik or len(mevcut) >= adet:
            continue
        bolum = None
        byol = KOK / "bolumler" / f"{kimlik}.json"
        if byol.exists():
            try:
                bolum = json.loads(byol.read_text(encoding="utf-8"))
            except Exception:
                bolum = None
        yol = next((p for p in (CALISMA / kimlik / f"{kimlik}.mp4", CALISMA / f"{kimlik}.mp4") if p.exists()), None)
        onceki_hata = str(kayit.get("eski_short_hata") or "")
        if yol is None and ("removed by the uploader" in onceki_hata or "Private video" in onceki_hata):
            yaz(f"{kimlik}: video yayinda degil (kaldirilmis/gizli), atlandi.")
            continue
        if yol is None:
            try:
                yol = shorts_mod.video_indir(kayit.get("video"), kimlik)
            except Exception as e:
                kayit["eski_short_hata"] = str(e)[:200]
                durum_yaz(d)
                yaz(f"{kimlik}: video indirilemedi, geçildi. {e}"[:240])
                islenen += 1
                continue
        sure = shorts_mod.video_suresi(yol)
        adaylar = shorts_mod.tahmini_adaylar(bolum, sure)
        bilgi = dict(video=str(yol), kimlik=kimlik, sure=round(sure, 1),
                     title=kayit.get("baslik") or kimlik, description="", tags=[],
                     short_adaylari=adaylar, short_adayi=adaylar[0] if adaylar else None)
        kullanilan = [(x.get("bas"), x.get("son")) for x in kayit.get("short_detay") or []]
        try:
            sonuclar = shorts_mod.yukle_sonra(bilgi, _uzun_id(kayit), ayar, tok,
                                              adet=adet - len(mevcut), kullanilanlar=kullanilan)
        except Exception as e:
            _short_kaydet(kayit, getattr(e, "sonuclar", []) or [])
            baglar = list(kayit.get("shortlar") or [])
            kayit["short_hata"] = str(e)[:200]
            durum_yaz(d)
            yaz(f"{kimlik}: Short yüklenemedi: {e}"[:240])
            if "quota" in str(e).lower() or "kota" in str(e).lower():
                yaz("YouTube günlük kotası doldu; kalan bölümler sonraki koşuda yapılır.")
                break
            continue
        baglar = _short_kaydet(kayit, sonuclar)
        if not baglar:
            yaz(f"{kimlik}: uygun farklı kesim kalmadı.")
            islenen += 1
            continue
        durum_yaz(d)
        islenen += 1
        yaz(f"{kimlik}: {len(baglar)} Short yüklendi ({', '.join(baglar)}).")
    yaz(f"Eski videolardan Shorts tamam: {islenen} bölüm denendi.")


def kontrol():
    from . import youtube

    kotu = []
    try:
        youtube.anahtar()
        yaz("YouTube anahtarları: çalışıyor")
    except youtube.YukleHatasi as e:
        kotu.append(f"YouTube anahtarları: {e}")
    if os.environ.get("GEMINI_API_KEY", "").strip():
        from .yazar import _modeller, _sor

        try:
            anahtar = os.environ["GEMINI_API_KEY"].strip()
            ad = _modeller(anahtar)[0]
            if os.environ.get("NE", "kontrol") == "kontrol":        # elle kontrolde gerçekten bir cevap istenir
                _sor(anahtar, 'Yalnızca {"tamam": true} yaz.', 2)
            yaz(f"Gemini anahtarı: çalışıyor ({ad})")
        except Exception as e:
            kotu.append(f"Gemini anahtarı: {e}")
    else:
        kotu.append("Gemini anahtarı: GEMINI_API_KEY eklenmemiş, konudan bölüm yazmak için gerekli")
    if kotu:
        konu.hata_yaz("; ".join(kotu), False)
        _ilan("\n".join(kotu))
        sys.exit("\n".join(kotu))


def denetle_hepsi():
    kotu = 0
    for y in sorted(BOLUM.glob("*.json")):
        s = denetle(oku(y))
        kotu += bool(s)
        yaz(f"{y.name}: {'tamam' if not s else ''}" + "".join(f"\n  - {x}" for x in s))
    sys.exit(1 if kotu else 0)


def _ilan(mesaj):
    """GitHub'da hatanın nedeni çalışmanın özet sayfasında da görünsün."""
    if os.environ.get("GITHUB_ACTIONS"):
        print("::error title=Neden durdu::" + mesaj[:900].replace("%", "%25").replace("\r", "").replace("\n", "%0A"), flush=True)


def _hatayla(is_, *a):
    """Hata olursa nedeni saklanır; "bozuldu" adımı onu konunun altına yazar."""
    from .yazar import AnahtarHatasi
    from .youtube import YukleHatasi

    try:
        return is_(*a)
    except (AnahtarHatasi, YukleHatasi) as e:
        konu.hata_yaz(str(e), False)
        _ilan(str(e))
        sys.exit(f"HATA: {e}")
    except OSError as e:                        # bağlantı ve disk sorunları konunun suçu değil
        konu.hata_yaz(f"Bağlantı ya da dosya sorunu ({type(e).__name__}).", False)
        _ilan(f"Bağlantı ya da dosya sorunu: {type(e).__name__}: {e}")
        raise
    except Exception as e:
        mesaj = str(e) if isinstance(e, RuntimeError) else f"Beklenmeyen hata: {type(e).__name__}: {e}"
        konu.hata_yaz(mesaj, True)
        _ilan(mesaj)
        raise


def ana(a):
    ne = a[0] if a else ""
    if ne == "konu" and 2 <= len(a) <= 3:
        konu.elle_konu(*a[1:])
    elif ne == "sec":
        konu.sec(a[1:] == ["elle"])
    elif ne == "yazdir":
        _hatayla(bolum_hazirla)
        _etkilesim_ses_varlikleri_hazirla()
    elif ne == "uret":
        _hatayla(uret, *a[1:2])
    elif a == ["yukle"]:
        _hatayla(yukle)
    elif a == ["short"]:
        short_yukle()
    elif a and a[0] == "eskishort":
        eskishort(*(a[1:2]))
    elif a == ["tam"]:
        if _hatayla(uret):
            _hatayla(yukle)
    elif a == ["kontrol"]:
        _hatayla(kontrol)
    elif a == ["bozuldu"]:
        konu.bozuldu()
    elif a == ["denetle"]:
        denetle_hepsi()
    elif a == ["denetlevideo"]:
        from .denetle_video import calistir
        calistir()
    elif a == ["onar"]:
        from .onar import onar
        onar()
    elif ne == "analitik":
        from .analitik import main as _analitik
        _analitik(a[1:])
    elif ne == "talep":
        from .talep import main as _talep
        _talep(a[1:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    ana(sys.argv[1:])
