"""YouTube Data API ile yükleme. Yalnızca üç gizli anahtar ister: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN."""
import json
import os
import time
from pathlib import Path

import requests

API = "https://youtube.googleapis.com"
PARCA = 8 * 1024 * 1024


class YukleHatasi(RuntimeError):
    pass


def _neden(r):
    try:
        h = r.json()["error"]
        if isinstance(h, str):
            return h
        return (h.get("errors") or [{}])[0].get("reason") or h.get("status") or h.get("message", "")
    except Exception:
        return f"HTTP {r.status_code}"


ACIKLAMA = {
    "invalid_grant": "YouTube izni geçersiz. KURULUM.md'deki 'Yenileme anahtarı' adımını tekrarlayın (Google uygulaması 'In production' olmalı).",
    "invalid_client": "YT_CLIENT_ID veya YT_CLIENT_SECRET yanlış.",
    "quotaExceeded": "Günlük YouTube kotası doldu, yarın tekrar denenir.",
    "uploadLimitExceeded": "Kanalın günlük yükleme sınırı doldu, yarın tekrar denenir.",
    "youtubeSignupRequired": "Bu Google hesabında YouTube kanalı yok.",
    "accessNotConfigured": "Google Cloud projesinde 'YouTube Data API v3' açılmamış.",
}


def _hata(r, ne):
    n = _neden(r)
    raise YukleHatasi(f"{ne}: {ACIKLAMA.get(n, n)} (HTTP {r.status_code})")


def anahtar():
    eksik = [a for a in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN") if not os.environ.get(a, "").strip()]
    if eksik:
        raise YukleHatasi("Eksik gizli anahtar: " + ", ".join(eksik))
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data=dict(
        client_id=os.environ["YT_CLIENT_ID"].strip(), client_secret=os.environ["YT_CLIENT_SECRET"].strip(),
        refresh_token=os.environ["YT_REFRESH_TOKEN"].strip(), grant_type="refresh_token"))
    if not r.ok:
        _hata(r, "YouTube girişi")
    return r.json()["access_token"]


def govde(bilgi, ayar):
    g = {
        "snippet": {"title": bilgi["title"], "description": bilgi["description"], "tags": bilgi["tags"],
                    "categoryId": ayar["kategori"], "defaultLanguage": "tr", "defaultAudioLanguage": "tr"},
        "status": {"privacyStatus": ayar["gizlilik"], "selfDeclaredMadeForKids": ayar["cocuklara_ozel"],
                   "containsSyntheticMedia": ayar["yapay_zeka_bildirimi"], "embeddable": True},
        "paidProductPlacementDetails": {"hasPaidProductPlacement": False},
    }
    yer = {}
    for dil, v in (bilgi.get("yerellesen") or {}).items():
        if dil in ("en", "de", "es", "ar", "ru", "hi", "zh-CN", "id", "pt-BR", "bn", "ur", "ja", "fil", "vi") and isinstance(v, dict) and str(v.get("title") or "").strip():
            yer[dil] = {"title": str(v["title"])[:100], "description": str(v.get("description") or "")[:5000]}
    if yer:
        g["localizations"] = yer
    return g


def yukle(bilgi, ayar, anahtar_=None, api=API):
    """Videoyu parça parça yükler, kopmada kaldığı yerden sürer. Video kimliğini döner."""
    tok = anahtar_ or anahtar()
    b = {"Authorization": f"Bearer {tok}"}
    yol = Path(bilgi["video"])
    boy = yol.stat().st_size
    gov = govde(bilgi, ayar)
    parcalar = "snippet,status,paidProductPlacementDetails" + (",localizations" if "localizations" in gov else "")
    r = requests.post(f"{api}/upload/youtube/v3/videos", params={"uploadType": "resumable", "part": parcalar}, json=gov,
                      headers={**b, "X-Upload-Content-Length": str(boy), "X-Upload-Content-Type": "video/mp4"}, timeout=60)
    if not r.ok:
        _hata(r, "Yükleme başlatılamadı")
    adres, bas, ariza = r.headers["Location"], 0, 0
    with open(yol, "rb") as f:
        while True:
            try:
                f.seek(bas)
                d = f.read(PARCA)
                r = requests.put(adres, data=d, timeout=600, headers={**b, "Content-Range": f"bytes {bas}-{bas + len(d) - 1}/{boy}"})
                if r.status_code in (200, 201):
                    return r.json()["id"]
                if r.status_code == 308:
                    bas = int(r.headers["Range"].rsplit("-", 1)[1]) + 1 if "Range" in r.headers else 0
                    ariza = 0
                    continue
                if r.status_code < 500:
                    _hata(r, "Yükleme durdu")
            except requests.RequestException:
                pass
            ariza += 1
            if ariza > 6:
                raise YukleHatasi("Yükleme 6 kez koptu, vazgeçildi.")
            time.sleep(min(60, 2**ariza))
            try:                                    # sunucuda nereye kadar gelmiş?
                r = requests.put(adres, headers={**b, "Content-Range": f"bytes */{boy}"}, timeout=60)
            except requests.RequestException:
                continue
            if r.status_code in (200, 201):
                return r.json()["id"]
            if r.status_code == 308:
                bas = int(r.headers["Range"].rsplit("-", 1)[1]) + 1 if "Range" in r.headers else 0


def kapak_koy(video_id, yol, anahtar_=None, api=API):
    """Özel kapak. Kanal telefonla doğrulanmamışsa YouTube reddeder; bu, videoyu etkilemez."""
    tok = anahtar_ or anahtar()
    r = requests.post(f"{api}/upload/youtube/v3/thumbnails/set", params={"videoId": video_id, "uploadType": "media"},
                      data=Path(yol).read_bytes(), headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"}, timeout=120)
    return None if r.ok else f"{_neden(r)} (HTTP {r.status_code})"


def altyazi_koy(video_id, yol, anahtar_=None, api=API):
    """Türkçe altyazı izini yükler (YouTube izleyicinin diline otomatik çevirir).

    Yetki kapsamı (youtube.force-ssl) yoksa YouTube reddeder; bu, videoyu etkilemez."""
    tok = anahtar_ or anahtar()
    sinir = "----LunisAltyaziSiniri7MA4"
    snippet = {"videoId": video_id, "language": "tr", "name": "Türkçe", "isDraft": False}
    govde = (
        f"--{sinir}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
        + json.dumps(snippet, ensure_ascii=False) + "\r\n"
        + f"--{sinir}\r\nContent-Type: application/octet-stream\r\n\r\n"
    ).encode("utf-8") + Path(yol).read_bytes() + f"\r\n--{sinir}--\r\n".encode("utf-8")
    r = requests.post(f"{api}/upload/youtube/v3/captions", params={"part": "snippet", "uploadType": "media"},
                      data=govde, headers={"Authorization": f"Bearer {tok}",
                                           "Content-Type": f"multipart/related; boundary={sinir}"}, timeout=120)
    return None if r.ok else f"{_neden(r)} (HTTP {r.status_code})"
