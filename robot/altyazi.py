"""Şarkı satır zamanlarından SRT altyazı üretimi.

Montajdaki satırlar (bas/son) ile şarkı başlangıçları birleştirilerek videonun
tamamını kapsayan Türkçe altyazı dosyası çıkarılır. YouTube bu Türkçe izi
izleyicinin diline otomatik çevirir; böylece içerik her dilde anlaşılır olur.
"""
from pathlib import Path


def _zaman(s):
    ms = int(round(max(0.0, float(s)) * 1000))
    sa, kalan = divmod(ms, 3600000)
    dk, kalan = divmod(kalan, 60000)
    sn, ms = divmod(kalan, 1000)
    return f"{sa:02d}:{dk:02d}:{sn:02d},{ms:03d}"


def srt_metni(sarkilar, baslangiclar):
    """sarkilar: sarki.yap çıktıları (satirlar içinde metin/bas/son); baslangiclar: her şarkının videodaki başlangıcı."""
    parca, n = [], 0
    for b, bas0 in zip(sarkilar, baslangiclar):
        for satir in b.get("satirlar") or []:
            if not isinstance(satir, dict):
                continue
            metin = str(satir.get("metin") or "").strip()
            if not metin:
                continue
            bas = bas0 + float(satir.get("bas", 0) or 0)
            son = bas0 + float(satir.get("son", 0) or 0)
            if son <= bas:
                son = bas + 0.5
            n += 1
            parca.append(f"{n}\n{_zaman(bas)} --> {_zaman(son)}\n{metin}\n")
    return "\n".join(parca)


def yaz(yol, sarkilar, baslangiclar):
    """SRT dosyasını yazar; üretilemezse boş metin döner (çağıran yoluna bilgi yazmaz)."""
    metin = srt_metni(sarkilar, baslangiclar)
    if metin:
        Path(yol).write_text(metin, encoding="utf-8")
    return metin
