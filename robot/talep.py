"""Konu talep sıralaması: bekleyen konuları YouTube arama talebine göre dizer.

YouTube'un ücretsiz arama öneri (autocomplete) servisi sorgulanır; her konu için
öneri sayısı talep göstergesidir. Ağ yoksa puanlar 0 olur ve sıralama DEĞİŞMEZ.

Ayrıca "zaten videosu var mı" kontrolü yapılır: durum.json'daki yüklenenler,
tamamlanan konular ve bolumler/ başlıklarıyla eşleşen bekleyen konular sıradan
çıkarılır (durum="tamamlandi"). Böylece aynı konu ikinci kez üretilmez.

Üretim akışında (robot.yml, "İşi seç" adımından önce) otomatik çalışır; elle de:
  python -m robot talep          (sadece listeler)
  python -m robot talep uygula   (konular.json'daki bekleyen sırasını günceller)
"""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
ADRES = "https://suggestqueries.google.com/complete/search"


def _getir(sorgu):
    url = ADRES + "?" + urllib.parse.urlencode({"client": "firefox", "ds": "yt", "q": sorgu})
    istek = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(istek, timeout=10) as r:
        veri = json.loads(r.read().decode("utf-8", "replace"))
    return [str(x) for x in (veri[1] if len(veri) > 1 else [])]


def _norm(metin):
    s = str(metin or "").replace("İ", "i").replace("I", "ı").lower()   # Türkçe I/İ önce düzeltilir
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()


def sorgu_puani(sorgu, getir=_getir):
    """Bir arama sorgusunun öneri sayısı; sorgunun kendisini yineleyen öneriler sayılmaz."""
    try:
        oneriler = getir(sorgu)
    except Exception:
        return 0
    hedef = _norm(sorgu)
    return sum(1 for o in oneriler if _norm(o) != hedef)


DURDUR = {"ve", "ile", "mi", "mu", "mü", "mı", "ne", "neden", "kim", "hangi", "şarkı", "şarkısı"}


def _tokenlar(metin):
    """Başlığın kısa kısmından (':' öncesi, '|' sonrası atılır) anlamlı kelime kümesi."""
    kisa = str(metin or "").split("|")[0].split(":")[0]
    return {t for t in _norm(kisa).split() if t not in DURDUR}


def yayinlananlari_yukle(konular=None, kok=None):
    """Yayında olanları toplar: durum.json yüklenenleri + tamamlanan konular + bolumler başlıkları."""
    kok = Path(kok) if kok else KOK
    sonuc = []
    try:
        d = json.loads((kok / "durum.json").read_text(encoding="utf-8"))
        for v in d.get("yuklenen") or []:
            sonuc.append(dict(baslik=v.get("baslik"), konu_no=v.get("konu_no"), kimlik=v.get("kimlik")))
    except Exception:
        pass
    ks = konular
    if ks is None:
        try:
            ks = json.loads((kok / "konular.json").read_text(encoding="utf-8"))
        except Exception:
            ks = []
    for k in ks or []:
        if k.get("durum") == "tamamlandi":
            sonuc.append(dict(baslik=k.get("baslik"), konu_no=k.get("konu_id")))
    try:
        for f in sorted((kok / "bolumler").glob("*.json")):
            if f.name.startswith("99-"):
                continue
            try:
                b = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            sonuc.append(dict(baslik=b.get("baslik"), konu=b.get("konu"), kimlik=b.get("kimlik") or f.stem))
    except Exception:
        pass
    return sonuc


def _zaten_var_mi(konu, yayinlananlar):
    """(var_mi, neden): konu bir yayınlanmış video ile aynı konu mu?"""
    if not yayinlananlar:
        return False, ""
    a = _tokenlar(konu.get("baslik"))
    for y in yayinlananlar:
        # konu_no tek başına güvenilmez (eski kayıtlarda konu_id ile örtüşmeyebilir); başlık eşleşmesi de şart.
        no_eslesme = (y.get("konu_no") is not None and konu.get("konu_id") is not None
                      and str(y["konu_no"]) == str(konu["konu_id"]))
        neden = ""
        if _norm(konu.get("baslik")) and _norm(konu.get("baslik")) == _norm(y.get("baslik")):
            neden = "başlık birebir aynı"
        elif y.get("konu") and _norm(konu.get("baslik")) == _norm(y["konu"]):
            neden = "bölüm konusu birebir aynı"
        else:
            b = _tokenlar(y.get("baslik")) or _tokenlar(y.get("konu"))
            if a and b and (a == b or (len(a) >= 2 and len(b) >= 2 and (a <= b or b <= a))):
                neden = f"aynı konu yayında: {str(y.get('baslik') or '').split('|')[0].strip()}"
        if neden:
            return True, (f"konu_no {y['konu_no']} + {neden}" if no_eslesme else neden)
    return False, ""


def ayir(konular, yayinlananlar):
    """Bekleyenleri (sıralanacaklar, zaten videosu olanlar) diye ayırır."""
    bekleyen, varolan = [], []
    for k in konular:
        if k.get("durum") != "bekliyor":
            continue
        (varolan if _zaten_var_mi(k, yayinlananlar)[0] else bekleyen).append(k)
    return bekleyen, varolan


def konu_sorgulari(konu):
    baslik = str(konu.get("baslik") or "").split(":")[0].strip()
    if not baslik:
        return []
    adaylar = [baslik]
    if "şarkı" not in baslik.lower():
        adaylar.append(baslik + " şarkısı")
    adaylar.append(baslik + " song")
    gorulen, sonuc = set(), []
    for a in adaylar:
        if _norm(a) not in gorulen:
            gorulen.add(_norm(a))
            sonuc.append(a)
    return sonuc


def konu_puani(konu, getir=_getir):
    puan, detay = 0, {}
    for s in konu_sorgulari(konu):
        p = sorgu_puani(s, getir)
        detay[s] = p
        puan += p
        time.sleep(0.12)          # servisi yormadan, nazik hız
    return puan, detay


def sirala(konular, getir=_getir, yayinlananlar=None):
    """Bekleyen konuları talep puanına göre büyükten küçüğe dizer (eşitlikte eski sıra korunur).

    yayinlananlar verilirse zaten videosu olan bekleyen konular sıralamaya hiç girmez."""
    bekleyen = [k for k in konular if k.get("durum") == "bekliyor"]
    if yayinlananlar is not None:
        bekleyen = [k for k in bekleyen if not _zaten_var_mi(k, yayinlananlar)[0]]
    puanli = []
    for k in bekleyen:
        puan, detay = konu_puani(k, getir)
        puanli.append(dict(konu_id=k.get("konu_id"), baslik=k.get("baslik"), puan=puan, detay=detay, konu=k))
    puanli.sort(key=lambda x: -x["puan"])       # Python sıralaması kararlı: eşit puanlıda eski sıra sürer
    return puanli


def uygula(konular, puanli, ayrilanlar=None):
    """Puanlı sırayı, tamamlanmış kayıtların yerini bozmadan bekleyen yuvalarına yazar.

    ayrilanlar (zaten videosu olan bekleyen konular) "tamamlandi" işaretlenir ve sıradan çıkar."""
    sira = {id(p["konu"]): i for i, p in enumerate(puanli)}
    ayrilan_ids = {id(k) for k in (ayrilanlar or [])}
    bekleyen_idx = [i for i, k in enumerate(konular)
                    if k.get("durum") == "bekliyor" and id(k) not in ayrilan_ids]
    bekleyenler = sorted((konular[i] for i in bekleyen_idx), key=lambda k: sira.get(id(k), 9999))
    yeni = list(konular)
    for idx, k in zip(bekleyen_idx, bekleyenler):
        yeni[idx] = k
    for k in ayrilanlar or []:
        for i, x in enumerate(yeni):
            if x is k:
                yeni[i] = dict(k, durum="tamamlandi")
                break
    return yeni


def main(argv=()):
    kok = Path(__file__).resolve().parent.parent
    yol = kok / "konular.json"
    konular = json.loads(yol.read_text(encoding="utf-8"))
    yayin = yayinlananlari_yukle(konular)
    _, varolan = ayir(konular, yayin)
    if varolan:
        print("Zaten videosu olan konular (sıradan çıkarılacak):")
        for k in varolan:
            print(f" - {k.get('baslik')} ({_zaten_var_mi(k, yayin)[1]})")
    puanli = sirala(konular, yayinlananlar=yayin)
    if not puanli:
        print("Sıralanacak bekleyen konu yok.")
        return
    print("Konu talep sıralaması (YouTube arama öneri sayısı):")
    for i, p in enumerate(puanli, 1):
        print(f"{i:>2}. [{p['puan']:>3}] {p['baslik']}")
    if all(p["puan"] == 0 for p in puanli):
        print("Uyarı: Google arama önerilerine ulaşılamadı; talep sıralaması değiştirilmedi.")
        if argv and argv[0] == "uygula" and varolan:
            yol.write_text(json.dumps(uygula(konular, puanli, varolan), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print("Yalnızca zaten videosu olan konular sıradan çıkarıldı.")
        return
    if argv and argv[0] == "uygula":
        yeni = uygula(konular, puanli, varolan)
        yol.write_text(json.dumps(yeni, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"konular.json güncellendi: ilk bekleyen konu '{puanli[0]['baslik']}'.")
    else:
        print("Sıralamayı uygulamak için: python -m robot talep uygula")


if __name__ == "__main__":
    main()
