"""Denetimde kalan üretimi kendi kendine düzeltir ("onar").

robot.yml'deki "Üret, denetle, gerekirse düzelt" adımı her denemede bunu çağırır:
bulgulara göre düzeltmeler uygulanır, sonra üretim+denetim yeniden denenir
(en çok 3 deneme). Düzeltmeler hatanın olduğu yerde, en ucuzundan başlar:
- sahne çeşitliliği kaldıysa bölüm planı yerinde düzeltilir (bölümün sahnesi
  havuzdan kullanılmayan bir sahneye çevrilir; oyun aynısıysa DEGIS alternatifi
  gelir) — şarkılar silinmez, kareler yeniden çizilir,
- bölüm denetlemesi (söz/plan) kaldıysa önce plan güncel kurallarla yeniden
  ayarlanır (_ayarla); temizleniyorsa dosya yazılır, söz kaynaklıysa dosya
  silinir ve sonraki denemede yazdir yeni sözler yazar,
- süre bant dışındaysa video hızlandırılıp/yavaşlatılıp bandın içine çekilir,
- şarkı puanı, sessizlik, donuk/tekdüze kare, kapak gibi kalanlarda şarkı ses
  önbelleği temizlenir; şarkılar sonraki denemede yeni çekimlerle üretilir,
- üretim hiç tamamlanmadıysa yarım önbellek temizlenir, deneme temiz başlar.
Üç denemede de geçilemezse video qa_ok=false ile onayda bekler (son çare).
"""
import json
import shutil
import subprocess
from pathlib import Path

from . import denetle_video as dv
from .ortam import CALISMA, FFMPEG, yaz
from .sozler import VARSAYILAN_SURE, denetle as sozler_denetle, giris_veda_ekle, oku

# Bunlardan biri kalırsa şarkı sesleri yeni çekimlerle yeniden üretilir.
TAZE = {"şarkı anlaşılırlığı", "sessizlik", "donuk kare", "tekdüze kare", "siyah kare",
        "kare örnekleri", "kapak dosyası", "ses akışı", "çözünürlük", "video dosyası",
        # Yeni sürüm kapıları: ses/timestamp veya plan yeniden üretilmeden
        # aynı kanıtla geçmek doğru olmaz.
        "gelecek · ilk 3 saniye kancası", "gelecek · söz–görsel eşleşmesi",
        "gelecek · max_scene_repeat", "gelecek · 5–7 sn varyantı",
        "gelecek · anahtar kelimeye tam zamanlı SFX",
        "gelecek · karakter adı metadata", "gelecek · Türkçe telaffuz/karakter adı kilidi"}


def _is_bolum():
    is_yol = CALISMA / "is.json"
    if is_yol.exists():
        try:
            is_ = json.loads(is_yol.read_text(encoding="utf-8"))
            if is_.get("bolum"):
                return Path(str(is_["bolum"]))
        except Exception:
            pass
    return None


def _cache_temizle(kimlik):
    klasor = CALISMA / kimlik
    silinen = []
    for desen in ("sarki*.json", "sarki*.wav"):
        for p in klasor.glob(desen):
            p.unlink(missing_ok=True)
            silinen.append(p.name)
    ham = klasor / "ham"
    if ham.exists():
        shutil.rmtree(ham, ignore_errors=True)
        silinen.append("ham/")
    if silinen:
        yaz(f"onar: şarkı ses önbelleği temizlendi ({', '.join(silinen[:8])}) — şarkılar yeni çekimle üretilecek")
    return bool(silinen)


def _bolum_sil(bolum_yol, neden):
    bolum_yol.unlink(missing_ok=True)
    yaz(f"onar: bölüm dosyası silindi ({neden}) — sonraki denemede yeniden yazılacak")


def _isaret_temizle():
    """is.json'daki bölüm işaretini kaldırır; yoksa sonraki üretim silinmiş dosyayı arar."""
    is_yol = CALISMA / "is.json"
    if is_yol.exists():
        try:
            is_ = json.loads(is_yol.read_text(encoding="utf-8"))
            if is_.get("bolum"):
                is_["bolum"] = None
                is_yol.write_text(json.dumps(is_, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass


def _plan_yaz(yol, b):
    yol.write_text(json.dumps(b, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _havuz(b):
    """Konu tipinin sahne havuzu (yoksa varsayılan havuz)."""
    try:
        from .oyunlar import konu_tipi
        from .yazar import SAHNE_HAVUZ, SAHNE_HAVUZ_VARSAYILAN

        tip = konu_tipi((b.get("konu") or "") + " " + (b.get("baslik") or ""))
        return list(SAHNE_HAVUZ.get(tip) or SAHNE_HAVUZ_VARSAYILAN)
    except Exception:
        return []


def _ilk_oyun(x):
    return next((o.split(":")[0] for o in (x.get("oyunlar") or []) if o), "")


def _sahne_duzelt(b, cift):
    """Ekranda aynı görünen bölüm/beat çiftinden ikincisinin sahnesini (ve gerekirse oyununu)
    değiştirir. Plan yerinde düzeltilir; şarkı önbelleğine dokunulmaz. Değiştiyse True."""
    # Beat çifti [(sarki, bolum, satir), ...]: ikinci beat'in arka planı (ve gerekirse oyunu) değiştirilir.
    if cift and len(cift) == 2 and len(cift[0]) == 3:
        try:
            si, bi, li = cift[1]
            x = b["sarkilar"][si]["bolumler"][bi]
            beat = (x.get("beatler") or [])[li]
        except Exception:
            return False
        duz = [(s2, b2, l2, bt) for s2, q2 in enumerate(b.get("sarkilar") or [])
               for b2, x2 in enumerate(q2.get("bolumler") or []) for l2, bt in enumerate(x2.get("beatler") or [])]
        sira = next((k for k, (s2, b2, l2, _) in enumerate(duz) if (s2, b2, l2) == (si, bi, li)), None)
        komsu = {duz[k][3].get("background") for k in (sira - 1, sira + 1) if sira is not None and 0 <= k < len(duz)}
        kullanilan = {bt.get("background") for *_, bt in duz}
        havuz = _havuz(b)
        aday = next((s for s in havuz if s not in kullanilan and s not in komsu), None)
        aday = aday or next((s for s in havuz if s != beat.get("background") and s not in komsu), None)
        degisti = False
        if aday and aday != beat.get("background"):
            yaz(f"onar: beat sahne çeşitliliği — arka plan {beat.get('background')} -> {aday} yapıldı")
            if beat.get("visual_prompt"):
                beat["visual_prompt"] = beat["visual_prompt"].replace(f"{beat.get('background')} background", f"{aday} background", 1)
            beat["background"] = aday
            degisti = True
        onceki = duz[sira - 1][3] if sira else None
        if onceki is not None:
            ad = _ilk_oyun({"oyunlar": [beat.get("oyun") or ""]})
            if ad and _ilk_oyun({"oyunlar": [onceki.get("oyun") or ""]}) == ad:
                from . import oyunlar as oyunlar_mod

                alt = next((a2 for a2 in oyunlar_mod.DEGIS.get(ad, ()) if a2 != ad), "")
                yaz(f"onar: beat sahne çeşitliliği — tekrarlanan oyun {ad} -> {alt or '(sözden bulunacak)'} yapıldı")
                eski = (beat.get("oyun") or "").split(":")[0]
                yeni_oyun = (alt + (beat.get("oyun") or "")[len(eski):]) if alt else ""
                beat["oyun"] = yeni_oyun
                if isinstance(x.get("oyunlar"), list) and li < len(x["oyunlar"]):
                    x["oyunlar"][li] = yeni_oyun
                degisti = True
        return degisti
    bolumler = [(si, bi, x) for si, q in enumerate(b.get("sarkilar") or []) for bi, x in enumerate(q.get("bolumler") or [])]
    if len(bolumler) < 2:
        return False
    kaynak = hedef = None
    if cift and len(cift) == 2:
        try:
            kaynak = b["sarkilar"][cift[0][0]]["bolumler"][cift[0][1]]
            hedef = b["sarkilar"][cift[1][0]]["bolumler"][cift[1][1]]
        except Exception:
            kaynak = hedef = None
    if hedef is None:      # çift bilinmiyor: planda aynı sahneyi paylaşan ilk çifti bul
        for i in range(len(bolumler)):
            for j in range(i + 1, len(bolumler)):
                if bolumler[i][2].get("sahne") == bolumler[j][2].get("sahne"):
                    kaynak, hedef = bolumler[i][2], bolumler[j][2]
                    break
            if hedef is not None:
                break
    if hedef is None:
        return False
    degisti = False
    kullanilan = {x.get("sahne") for _, _, x in bolumler}
    sira = next((k for k, (_, _, x) in enumerate(bolumler) if x is hedef), None)
    komsu = {bolumler[k][2].get("sahne") for k in (sira - 1, sira + 1) if sira is not None and 0 <= k < len(bolumler)}
    havuz = _havuz(b)
    aday = next((s for s in havuz if s not in kullanilan and s not in komsu), None)
    aday = aday or next((s for s in havuz if s != hedef.get("sahne") and s not in komsu), None)
    if aday and aday != hedef.get("sahne"):
        yaz(f"onar: sahne çeşitliliği — bölüm sahnesi {hedef.get('sahne')} -> {aday} yapıldı")
        hedef["sahne"] = aday
        degisti = True
    # İki bölümde aynı oyun varsa ikincisini DEGIS alternatifine çevir (ekran yinelemesi oyun kaynaklıysa).
    ad = _ilk_oyun(hedef)
    if ad and kaynak is not None and _ilk_oyun(kaynak) == ad:
        from . import oyunlar as oyunlar_mod

        alt = next((a for a in oyunlar_mod.DEGIS.get(ad, ()) if a != ad), "")
        yaz(f"onar: sahne çeşitliliği — tekrarlanan oyun {ad} -> {alt or '(sözden bulunacak)'} yapıldı")
        hedef["oyunlar"] = [((alt + o[len(ad):]) if o.split(":")[0] == ad else o) for o in (hedef.get("oyunlar") or [])]
        degisti = True
    return degisti


def _bolum_duzelt_veya_sil(bolum_yol):
    """Bölüm denetlemesi kaldıysa önce planı güncel kurallarla düzeltmeyi dener;
    söz kaynaklıysa dosyayı silip işaretini temizler (sonraki deneme yeniden yazar)."""
    try:
        b = oku(bolum_yol)
        sorunlar = sozler_denetle(b)
    except Exception:
        sorunlar = ["dosya okunamadı"]
        b = None
    if not sorunlar:
        return False
    if b is not None:
        try:
            from .yazar import _ayarla

            c = json.loads(json.dumps(b, ensure_ascii=False))
            giris_veda_ekle(c)
            _ayarla(c, c.get("hedef") or list(VARSAYILAN_SURE))
            if not sozler_denetle(c):
                _plan_yaz(bolum_yol, c)
                yaz(f"onar: bölüm planı güncel kurallarla düzeltildi ({'; '.join(sorunlar[:2])}) — şarkılar korunarak yeniden üretilecek")
                return True
        except Exception as e:
            yaz(f"onar: plan düzeltmesi denenemedi ({type(e).__name__}: {e})")
    _bolum_sil(bolum_yol, "; ".join(sorunlar[:3]))
    _isaret_temizle()
    _cache_temizle(bolum_yol.stem)
    return True


def _sure_duzelt(video, sure):
    """Süreyi bandın içine çeker (perde korunarak hız ayarı). Yeni süreyi döner."""
    if sure > dv.SURE_MAX:
        hedef = dv.SURE_MAX - 12
    elif sure < dv.SURE_MIN:
        hedef = dv.SURE_MIN + 8
    else:
        return None
    faktor = max(0.8, min(1.25, sure / hedef))
    cikis = video.with_name(video.stem + "_onar.mp4")
    filtre = f"[0:v]setpts=PTS/{faktor:.4f}[v];[0:a]atempo={faktor:.4f}[a]"
    subprocess.run([str(FFMPEG), "-v", "error", "-y", "-i", str(video),
                    "-filter_complex", filtre, "-map", "[v]", "-map", "[a]",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", str(cikis)], check=True)
    cikis.replace(video)
    yeni, _, _ = dv._sure_cozunurluk(video)
    yaz(f"onar: süre {sure:.0f} sn -> {yeni:.0f} sn yapıldı")
    return yeni


def onar():
    degisti = False
    bolum_yol = _is_bolum()
    son_yol = CALISMA / "son.json"
    bilgi = {}
    if son_yol.exists():
        try:
            bilgi = json.loads(son_yol.read_text(encoding="utf-8"))
        except Exception:
            bilgi = {}
    kimlik = bilgi.get("kimlik") or (bolum_yol.stem if bolum_yol else "")

    # Bölüm dosyası denetlemeden geçmiyorsa önce planı yerinde düzelt; söz kaynaklıysa sil.
    if bolum_yol is not None and bolum_yol.exists():
        degisti = _bolum_duzelt_veya_sil(bolum_yol) or degisti

    if not kimlik:
        yaz("onar: kimlik bulunamadı, düzeltilecek bir şey yok")
        return degisti

    if not bilgi:
        # Üretim hiç tamamlanmadı: yarım önbelleği temizle, deneme temiz başlasın.
        degisti = _cache_temizle(kimlik) or degisti
        yaz("onar: üretim tamamlanmamış — sonraki deneme temiz başlayacak")
        return degisti

    satirlar = dv.denetle()
    kalanlar = {ad for ok, ad, _ in satirlar if not ok}
    if not kalanlar:
        yaz("onar: denetim zaten geçiyor, düzeltme gerekmedi")
        return degisti

    video = Path(str(bilgi.get("video") or ""))
    if not video.exists():
        aday = CALISMA / kimlik / f"{kimlik}.mp4"
        video = aday if aday.exists() else video

    # Süre: önce kesin düzeltme (hız ayarı), kayıt süresi de eşitlenir.
    if video.exists() and ("süre" in kalanlar or "süre tutarlılığı" in kalanlar):
        sure, _, _ = dv._sure_cozunurluk(video)
        if sure and not (dv.SURE_MIN <= sure <= dv.SURE_MAX):
            try:
                yeni = _sure_duzelt(video, sure)
                if yeni:
                    bilgi["sure"] = round(float(yeni), 1)
                    son_yol.write_text(json.dumps(bilgi, ensure_ascii=False, indent=2), encoding="utf-8")
                    degisti = True
            except Exception as e:
                yaz(f"onar: süre düzeltilemedi ({type(e).__name__}: {e})")
        elif sure:
            bilgi["sure"] = round(float(sure), 1)
            son_yol.write_text(json.dumps(bilgi, ensure_ascii=False, indent=2), encoding="utf-8")
            yaz(f"onar: kayıt süresi gerçek süreyle eşitlendi ({sure:.0f} sn)")
            degisti = True

    # Ses/kare/kapak kaynaklı kalanlar: şarkılar yeni çekimlerle yeniden üretilsin.
    if kalanlar & TAZE:
        degisti = _cache_temizle(kimlik) or degisti

    # Bölüm denetlemesi kaldıysa dosya silinir (yazdir yeniden yazar).
    if "bölüm denetlemesi" in kalanlar and bolum_yol is not None and bolum_yol.exists():
        _bolum_sil(bolum_yol, "otomatik denetim bölüm kapısı")
        degisti = _cache_temizle(kimlik) or degisti

    yaz(f"onar: kalan denetimler: {', '.join(sorted(kalanlar))}")
    return degisti
