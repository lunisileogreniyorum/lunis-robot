"""YouTube Studio analytics geri bildirim raporu.

Studio'dan indirilen CSV'leri (içerik performansı ve isteğe bağlı ülke kırılımı)
okur; CTR, izlenme, ortalama tutma ve ülke dağılımını özetleyip bir sonraki
bölümler için uygulanabilir öneriler üretir. Ağ/API kullanmaz, üretimi etkilemez.

Kullanım: python -m robot analitik [icerik.csv] [ulke.csv]
Varsayılan CSV: veri/analitik.csv (yoksa bulunamazsa nasıl alınacağı anlatılır).
Çıktı: veri/analitik-rapor.md ve veri/analitik.json
"""
import csv
import json
import re
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent

ALANLAR = {
    "video": "title", "videotitle": "title", "videobasligi": "title", "baslik": "title", "title": "title",
    "videourl": "url", "url": "url", "baglanti": "url", "link": "url",
    "goruntulenme": "views", "goruntuleme": "views", "goruntulenmeler": "views", "goruntulemeler": "views",
    "goruntulenmesayisi": "views", "views": "views", "viewcount": "views",
    "gosterim": "impressions", "gosterimler": "impressions", "impressions": "impressions", "impression": "impressions",
    "tiklamaorani": "ctr", "tiklanmaorani": "ctr", "ctr": "ctr", "impressionsclickthroughrate": "ctr",
    "clickthroughrate": "ctr", "tiklanmaoraniyuzde": "ctr",
    "ortalamaizlenmesuresi": "avgdur", "averageviewduration": "avgdur", "ortalamaizlenmesuresi2": "avgdur",
    "izlenmesuresisaat": "saat", "toplamizlenmesuresisaat": "saat", "watchtimehours": "saat",
    "watchtime": "saat", "aboneler": "abone", "abone": "abone", "abonekazanimi": "abone",
    "subscribersgained": "abone", "subscribergained": "abone",
    "ulke": "ulke", "country": "ulke", "bolge": "ulke",
    "yuzde": "yuzde", "percent": "yuzde", "percentage": "yuzde", "pay": "yuzde",
}


def _anahtar(h):
    h = str(h or "").strip().lower()
    for a, b in (("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c"), ("â", "a"), ("î", "i")):
        h = h.replace(a, b)
    return re.sub(r"[^a-z0-9]", "", h)


def _sayi(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "").replace("%", "").replace("—", "").replace("-", "")
    if not s:
        return None
    if re.fullmatch(r"\d{1,3}(,\d{3})+", s):        # 1,234 biçimli binlik ayracı
        s = s.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):      # 1.234 biçimli binlik ayracı
        s = s.replace(".", "")
    elif "," in s and "." in s:                       # 1.234,56
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:                                    # 4,2 ondalığı
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _sure_sn(v):
    if v is None or isinstance(v, (int, float)):
        return float(v) if v is not None else None
    s = str(v).strip()
    if ":" in s:
        parca = [p for p in s.split(":")]
        try:
            degerler = [float(p) for p in parca]
        except ValueError:
            return None
        sn = 0.0
        for d in degerler:
            sn = sn * 60 + d
        return sn
    return _sayi(s)


def _oku(yol):
    metin = Path(yol).read_text(encoding="utf-8-sig", errors="replace")
    ilk = metin.splitlines()[0] if metin.splitlines() else ""
    ayrac = ";" if ilk.count(";") > ilk.count(",") else ","
    satirlar = []
    for ham in csv.DictReader(metin.splitlines(), delimiter=ayrac):
        if not ham:
            continue
        satir = {}
        for h, deger in ham.items():
            kanon = ALANLAR.get(_anahtar(h))
            if kanon and kanon not in satir:
                satir[kanon] = deger
        satirlar.append(satir)
    return satirlar


def icerik_oku(yol):
    """İçerik CSV'sini standart alanlarla okur: title/url/views/impressions/ctr/avgdur/saat/abone."""
    sonuc = []
    for s in _oku(yol):
        baslik = str(s.get("title") or "").strip()
        if not baslik:
            continue
        sonuc.append(dict(title=baslik, url=str(s.get("url") or "").strip(),
                          views=_sayi(s.get("views")) or 0.0, impressions=_sayi(s.get("impressions")) or 0.0,
                          ctr=_sayi(s.get("ctr")), avgdur=_sure_sn(s.get("avgdur")),
                          saat=_sayi(s.get("saat")), abone=_sayi(s.get("abone"))))
    return sonuc


def ulke_oku(yol):
    sonuc = []
    for s in _oku(yol):
        ulke = str(s.get("ulke") or "").strip()
        if not ulke:
            continue
        sonuc.append(dict(ulke=ulke, views=_sayi(s.get("views")) or 0.0, yuzde=_sayi(s.get("yuzde"))))
    return sonuc


def rapor(satirlar, ulkeler=None):
    ulkeler = [dict(u) for u in (ulkeler or []) if u.get("ulke")]
    toplam_v = sum(s["views"] for s in satirlar)
    toplam_g = sum(s["impressions"] for s in satirlar)
    toplam_saat = sum(s["saat"] or 0 for s in satirlar if s.get("saat") is not None)
    agirlikli_ctr = (100.0 * toplam_v / toplam_g) if toplam_g else None
    ctrli = [s for s in satirlar if s.get("ctr") is not None]
    aday_ctr = [s for s in ctrli if s["impressions"] >= 100] or ctrli
    en_iyi_ctr = sorted(aday_ctr, key=lambda s: -s["ctr"])[:3]
    en_cok = sorted(satirlar, key=lambda s: -s["views"])[:5]
    tutanlar = [s for s in satirlar if s.get("avgdur") is not None and s["views"] >= 10]
    en_uzun = sorted(tutanlar, key=lambda s: -(s["avgdur"] or 0))[:3]
    if ulkeler:
        tot_u = sum(u["views"] for u in ulkeler) or 1.0
        for u in ulkeler:
            if u.get("yuzde") is None:
                u["yuzde"] = round(100.0 * u["views"] / tot_u, 1)
        ulkeler.sort(key=lambda u: -u["views"])
    oneriler = []
    if en_iyi_ctr:
        oneriler.append(f"En iyi tıklanma oranlı videonun kapak yaklaşımını tekrarla: «{en_iyi_ctr[0]['title']}» (CTR %{en_iyi_ctr[0]['ctr']:.1f}).")
    if agirlikli_ctr is not None and toplam_g >= 500 and agirlikli_ctr < 4:
        oneriler.append(f"Genel tıklanma oranı düşük (%{agirlikli_ctr:.1f}): kapak varyantlarını Studio'nun Test & Compare özelliğiyle yarıştır, başlığı ilk kelimelerde konuyu söyletir tut.")
    if en_cok:
        oneriler.append(f"En çok izlenen videonun konusuna komşu konuları önceliklendir: «{en_cok[0]['title']}».")
    if en_uzun:
        oneriler.append(f"İzleyiciyi en uzun tutan video: «{en_uzun[0]['title']}» — açılış temposunu ve kanca düzenini diğer bölümlere taşı.")
    if ulkeler:
        ilk = ulkeler[0]
        oneriler.append(f"İlk ülke «{ilk['ulke']}» (%{ilk.get('yuzde') or 0:.1f}). Bu ülkenin dilinde Shorts başlık/etiketlerini öne al.")
        if ilk["ulke"].lower() not in ("türkiye", "turkiye", "turkey", "tr") and (ilk.get("yuzde") or 0) >= 40:
            oneriler.append("İzleyici kitlesi Türkiye dışındaysa yerelleştirilmiş kapak yazısı (büyük harf + az kelime) tıklanmayı ayrıca artırır.")
    else:
        oneriler.append("Ülke dağılımı için YouTube Studio > Analytics > Kitle > İlk ülkeler tablosunu CSV olarak indirip veri/ulke.csv olarak ekle.")
    return dict(video_sayisi=len(satirlar), toplam_goruntuleme=toplam_v, toplam_gosterim=toplam_g,
                toplam_saat=round(toplam_saat, 1) if toplam_saat else None,
                agirlikli_ctr=round(agirlikli_ctr, 2) if agirlikli_ctr is not None else None,
                en_iyi_ctr=[dict(title=s["title"], ctr=s["ctr"], views=s["views"], gosterim=s["impressions"]) for s in en_iyi_ctr],
                en_cok_izlenen=[dict(title=s["title"], views=s["views"]) for s in en_cok],
                en_uzun_tutan=[dict(title=s["title"], ortalama_sn=round(s["avgdur"], 1)) for s in en_uzun],
                ulkeler=ulkeler, oneriler=oneriler)


def rapor_metni(r):
    satirlar = ["# Luniş Analytics Raporu", "",
                f"- Video sayısı: {r['video_sayisi']}",
                f"- Toplam görüntülenme: {r['toplam_goruntuleme']:.0f}",
                f"- Toplam gösterim: {r['toplam_gosterim']:.0f}",
                f"- Ağırlıklı tıklanma oranı (CTR): {'%' + format(r['agirlikli_ctr'], '.1f') if r['agirlikli_ctr'] is not None else 'hesaplanamadı'}",
                ""]
    if r["en_cok_izlenen"]:
        satirlar += ["## En çok izlenenler"] + [f"- {v['views']:.0f} — {v['title']}" for v in r["en_cok_izlenen"]] + [""]
    if r["en_iyi_ctr"]:
        satirlar += ["## En iyi CTR"] + [f"- %{v['ctr']:.1f} ({v['gosterim']:.0f} gösterim) — {v['title']}" for v in r["en_iyi_ctr"]] + [""]
    if r["en_uzun_tutan"]:
        satirlar += ["## İzleyiciyi en uzun tutanlar"] + [f"- {v['ortalama_sn']:.0f} sn ortalama — {v['title']}" for v in r["en_uzun_tutan"]] + [""]
    if r["ulkeler"]:
        satirlar += ["## Ülkeler"] + [f"- {u['ulke']}: {u['views']:.0f} (%{u.get('yuzde') or 0:.1f})" for u in r["ulkeler"]] + [""]
    satirlar += ["## Öneriler"] + [f"- {o}" for o in r["oneriler"]]
    return "\n".join(satirlar) + "\n"


def main(argv=()):
    args = [a for a in argv if a]
    veri = KOK / "veri"
    icerik_yol = Path(args[0]).expanduser() if args else veri / "analitik.csv"
    if not icerik_yol.is_absolute():
        icerik_yol = KOK / icerik_yol if not icerik_yol.exists() else icerik_yol.resolve()
    if not icerik_yol.exists():
        print("Analytics CSV bulunamadı. YouTube Studio > Analytics > İleri mod > "
              "içeriği seçip sağ üstten CSV indir; dosyayı depoya 'veri/analitik.csv' olarak ekle, sonra yeniden çalıştır.")
        return
    ulke_yol = Path(args[1]).expanduser() if len(args) > 1 else veri / "ulke.csv"
    if not ulke_yol.is_absolute() and ulke_yol.exists():
        ulke_yol = ulke_yol.resolve()
    elif not ulke_yol.is_absolute():
        ulke_yol = KOK / ulke_yol
    satirlar = icerik_oku(icerik_yol)
    ulkeler = ulke_oku(ulke_yol) if ulke_yol.exists() else []
    r = rapor(satirlar, ulkeler)
    veri.mkdir(parents=True, exist_ok=True)
    (veri / "analitik.json").write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (veri / "analitik-rapor.md").write_text(rapor_metni(r), encoding="utf-8")
    print(rapor_metni(r))
    print("Rapor yazıldı: veri/analitik-rapor.md, veri/analitik.json")


if __name__ == "__main__":
    main()
