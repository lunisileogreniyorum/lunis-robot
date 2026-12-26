"""Denetimde kalan üretimi kendi kendine düzeltir ("onar").

robot.yml'deki "Üret, denetle, gerekirse düzelt" adımı her denemede bunu çağırır:
bulgulara göre düzeltmeler uygulanır, sonra üretim+denetim yeniden denenir
(en çok 3 deneme). Düzeltmeler:
- süre bant dışındaysa video hızlandırılıp/yavaşlatılıp bandın içine çekilir,
- bölüm denetlemesi (söz/plan) kaldıysa bölüm dosyası silinir; sonraki denemede
  yazdir yeni sözler yazar,
- şarkı puanı, sessizlik, donuk/tekdüze kare, kapak gibi kalanlarda şarkı ses
  önbelleği temizlenir; şarkılar sonraki denemede yeni çekimlerle üretilir,
- üretim hiç tamamlanmadıysa yarım önbellek temizlenir, deneme temiz başlar.
Üç denemede de geçilemezse video qa_ok=false ile onayda bekler (önceki davranış).
"""
import json
import shutil
import subprocess
from pathlib import Path

from . import denetle_video as dv
from .ortam import CALISMA, FFMPEG, yaz
from .sozler import denetle as sozler_denetle, oku

# Bunlardan biri kalırsa şarkı sesleri yeni çekimlerle yeniden üretilir.
TAZE = {"şarkı anlaşılırlığı", "sessizlik", "donuk kare", "tekdüze kare", "siyah kare",
        "kare örnekleri", "kapak dosyası", "ses akışı", "çözünürlük", "video dosyası"}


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

    # Bölüm dosyası yoksa sonraki denemede yazdırılır; denetlemeden geçmiyorsa silinir.
    if bolum_yol is not None and bolum_yol.exists():
        try:
            sorunlar = sozler_denetle(oku(bolum_yol))
        except Exception:
            sorunlar = ["dosya okunamadı"]
        if sorunlar:
            _bolum_sil(bolum_yol, "; ".join(sorunlar[:3]))
            degisti = True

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
