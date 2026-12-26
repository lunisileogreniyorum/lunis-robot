"""Kullanım:
  python -m robot konu "Dinozorlar" ["not"]   sıradaki iş bu konu olsun
  python -m robot uret [bolum.json]   seçilen konuyu, yoksa sıradaki hazır bölümü (ya da verilen dosyayı) video yapar
  python -m robot yukle               üretilen videoyu YouTube'a yükler
  python -m robot tam                 üret + yükle
  python -m robot denetle             bütün bölüm dosyalarını kontrol eder
  python -m robot denetlevideo        üretilen videoyu otomatik denetle (qa_ok çıktısı yazar)
  python -m robot kontrol             gizli anahtarları dener, hiçbir şey yüklemez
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


def _yeni_yaz(tum, konu=None, yapilan=()):
    from .yazar import yeni_bolum

    cikan = [b for _, b in tum if b["kimlik"] in yapilan or not b.get("konu")]      # yayınlanmamış denemeler tekrar sayılmaz
    eski = [f"{b['baslik']}: {b['aciklama']}" for b in cikan]
    satir = {yalin(s) for b in cikan for q in b["sarkilar"] for x in q["bolumler"] if x.get("tur") not in ("giris", "veda") for s in x["satirlar"]}   # giriş/veda her bölümde aynı, tekrar sayılmaz
    from .yazar import _oyun_dizisi, _ornek_bolum

    ornek_kimlik = (_ornek_bolum() or {}).get("kimlik")   # prompt'ta örnek gösterilen bölüm: oyun sırası ondan öğrenilir, "kopya" sayılmaz
    diziler = [_oyun_dizisi(b) for b in cikan if b["kimlik"] != ornek_kimlik]      # yeni bölümün animasyonu eskilerle aynı olmasın (tekrarlı içerik cezası)
    b = yeni_bolum(eski, satir, *((konu["konu"], konu.get("not", "")) if konu else ()), eski_oyunlar=diziler)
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
    """Üretim öncesi son kontrol: giriş/veda eklenmiş hâli denetleden geçiyor mu? (süre + konu süzgeci dahil)"""
    c = json.loads(json.dumps(b, ensure_ascii=False))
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
            y = next((y for y, b in tum if b["kimlik"] not in yapilan and b.get("konu") and b.get("hedef") == hedef and "oyunlar" in b["sarkilar"][0]["bolumler"][0] and
                      ((i.get("no") and b.get("konu_no") == i["no"]) or (i.get("konu_id") and b.get("konu_no") == i["konu_id"]) or _ayni(b["konu"], i["konu"])) and _uretilebilir(b)), None)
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
        konu.is_yaz(dict(i, bolum=str(y)))
        konu._bildir(True)
        return y


def uret(yol=None):
    y = yol or konu.is_oku().get("bolum") or bolum_hazirla()
    if not y:
        return None
    b = oku(y)
    if giris_veda_ekle(b):     # eski bölüm dosyalarına da sesli giriş/vedayı ekle (dosya güncellenir)
        Path(y).write_text(json.dumps(b, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    s = denetle(b)
    if s:
        sys.exit("Bölüm dosyasında sorun var:\n- " + "\n- ".join(s))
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
    konu.yayinda(bilgi, adres, ayar["gizlilik"], [not_] if not_ else [])
    konu.IS.unlink(missing_ok=True)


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
    elif ne == "uret":
        _hatayla(uret, *a[1:2])
    elif a == ["yukle"]:
        _hatayla(yukle)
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
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    ana(sys.argv[1:])
