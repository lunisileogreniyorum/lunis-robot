"""Etkileşimli çocuk videosu görevleri ve geriye uyumlu Q3 zamanlaması.

Eski bölümlerde ``?`` satırı her zaman 2.5 sn'lik Q3 penceresini kullanır.
Yeni ``etkilesim_formati`` bölümlerinde ise işaretli görev sorularında bu süre
3.0 sn olur. Bu ayrım metadata ile taşınır; global ``QUESTION_PAUSE`` sabiti
ve eski önbellekler değiştirilmez.
"""
from __future__ import annotations

INTERACTIVE_PAUSE = 3.0
INTERACTIVE_QUESTION_PAUSE = INTERACTIVE_PAUSE       # açık okunurtakma alias
ETKILESIM_SURE = [150, 168]                         # şarkı toplamı; kartlarla ~3 dk
FORMAT_ALANI = "etkilesim_formati"
SORU, CEVAP, TEKRAR, HAREKET, KAPANIS = "soru", "cevap", "tekrar", "hareket", "kapanis"
_ISARETLER = {SORU, CEVAP, TEKRAR, HAREKET, KAPANIS}


def etkileşimli_mi(kayit) -> bool:
    """Bir satır/beat'in 3 sn'lik etkileşimli pencere mi kullandığını verir."""
    if not isinstance(kayit, dict):
        return False
    return bool(
        kayit.get("interactive_wait") is True
        or kayit.get("interactive") is True
        or kayit.get("question_mode") == "interactive"
        or kayit.get("wait_mode") == "interactive"
        or kayit.get("interaction_mode") == "interactive"
        or kayit.get("etkilesim") == SORU
        or (kayit.get("interactive_visual") == "shake_glow" and kayit.get("question_wait_seconds") == INTERACTIVE_PAUSE)
    )


def soru_suresi(kayit) -> float:
    """Eski Q3 sözleşmesini bozmadan satırın bekleme süresini döner."""
    if etkileşimli_mi(kayit):
        return INTERACTIVE_PAUSE
    from .kalite_kurallari import QUESTION_PAUSE

    return QUESTION_PAUSE


def pencere(kayit, son=None) -> dict:
    """Satırın gerçek ``question_wait`` penceresini verir; yoksa ses bitiminden hesaplar."""
    q = kayit.get("question_wait") if isinstance(kayit, dict) else None
    if isinstance(q, dict) and q.get("bas") is not None and q.get("son") is not None:
        return {"bas": float(q["bas"]), "son": float(q["son"])}
    if son is None and isinstance(kayit, dict):
        son = kayit.get("son")
    try:
        bas = float(son or 0.0)
    except (TypeError, ValueError):
        bas = 0.0
    sure = soru_suresi(kayit)
    return {"bas": round(bas, 4), "son": round(bas + sure, 4)}


def tur(bolum: dict, li: int) -> str:
    """``bolumler`` öğesindeki satıra ait etkileşim işaretini okur."""
    if not isinstance(bolum, dict):
        return ""
    for alan in ("etkilesim", "etkilesim_turleri", "interaction"):
        dizi = bolum.get(alan)
        if isinstance(dizi, (list, tuple)) and 0 <= li < len(dizi):
            deger = dizi[li]
            if isinstance(deger, dict):
                deger = deger.get("tur") or deger.get("type") or ""
            return str(deger or "").strip().lower()
    return ""


def formatli_mi(bolum: dict) -> bool:
    if not isinstance(bolum, dict):
        return False
    if bolum.get(FORMAT_ALANI):
        return True
    return any(tur(x, li) in _ISARETLER
               for q in bolum.get("sarkilar") or []
               for x in q.get("bolumler") or []
               for li in range(len(x.get("satirlar") or [])))


def normalize_bolum(bolum: dict) -> int:
    """Yeni formatın paralel ``etkilesim`` dizilerini idempotent normalize eder.

    Model bazen yalnız soru işaretini yazıp işaret dizisini unutabilir. Yeni
    format işaretliyse ``?`` satırını görev sorusu, hemen sonraki satırını da
    cevap olarak tamamlarız. Eski bölümlerde bu fonksiyon çağrılmaz; eski
    sadeleştirme davranışı aynen kalır.
    """
    if not formatli_mi(bolum):
        return 0
    bolum[FORMAT_ALANI] = True
    bolum["kanca_nakarat_20sn"] = True
    bolum["kapanis_cagrisi"] = True
    degisen = 0
    for q in bolum.get("sarkilar") or []:
        for x in q.get("bolumler") or []:
            satirlar = list(x.get("satirlar") or [])
            dizi = list(x.get("etkilesim") or [])
            dizi += [""] * max(0, len(satirlar) - len(dizi))
            dizi = dizi[:len(satirlar)]
            for li, satir in enumerate(satirlar):
                isaret = dizi[li]
                if isaret == SORU and "?" not in str(satir):
                    satirlar[li] = str(satir).rstrip(" .!,") + "?"
                    degisen += 1
                elif "?" in str(satir) and x.get("tur") not in ("giris", "veda") and not isaret:
                    dizi[li] = SORU
                    isaret = SORU
                    degisen += 1
                if isaret == SORU and li + 1 < len(satirlar) and not dizi[li + 1]:
                    # Cevap hemen sonra gelmeli; modelin boş/başka satır eklemesini
                    # sessizce kabul etmeyelim, denetle açıkça raporlasın.
                    if "?" not in str(satirlar[li + 1]):
                        dizi[li + 1] = CEVAP
                        degisen += 1
            if x.get("tur") == "veda" and bolum.get("kapanis_cagrisi") and satirlar:
                if not dizi[-1]:
                    dizi[-1] = KAPANIS
                    degisen += 1
            x["satirlar"] = satirlar
            x["etkilesim"] = dizi
    return degisen


def satirlari_isaretle(sarki: dict, satirlar) -> list:
    """Hizalanmış ses satırlarına bölümdeki görev metadata'sını kopyalar.

    ``dinle_hizala`` yalnız ``bolum`` alanını üretir. Burada satır numarasını ve
    soru/cevap/hareket işaretlerini de ekler; böylece render ve QA aynı kaynaktan
    okur. Eski satırlarda yalnız indeks eklenir, bekleme süresi değiştirilmez.
    """
    sayaclar, gorev = {}, 0
    son_gorev = None
    bolumler = sarki.get("bolumler") or []
    for s in satirlar or []:
        try:
            bi = int(s.get("bolum", 0) or 0)
        except (TypeError, ValueError):
            bi = 0
        li = s.get("satir")
        if li is None:
            li = sayaclar.get(bi, 0)
        try:
            li = int(li)
        except (TypeError, ValueError):
            li = sayaclar.get(bi, 0)
        sayaclar[bi] = li + 1
        s["satir"] = li
        x = bolumler[bi] if 0 <= bi < len(bolumler) else {}
        isaret = tur(x, li)
        beatler = x.get("beatler") or []
        bt = beatler[li] if 0 <= li < len(beatler) and isinstance(beatler[li], dict) else {}
        if isaret:
            s["etkilesim"] = isaret
        if isaret == SORU or etkileşimli_mi(s) or etkileşimli_mi(bt):
            if isaret == SORU:
                gorev += 1
                son_gorev = gorev
            s["interactive_wait"] = True
            s["question_mode"] = "interactive"
            s["question_wait_seconds"] = INTERACTIVE_PAUSE
            s["interactive_visual"] = "shake_glow"
            if son_gorev is not None:
                s["interaction_id"] = son_gorev
        elif isaret == CEVAP:
            if son_gorev is not None:
                gorev = max(gorev, son_gorev)
            s["interactive_answer"] = True
            if son_gorev is not None:
                s["interaction_id"] = son_gorev
        elif isaret == TEKRAR:
            s["interactive_repeat"] = True
            if son_gorev is not None:
                s["interaction_id"] = son_gorev
        elif isaret == HAREKET:
            s["movement_break"] = True
        elif isaret == KAPANIS:
            s["rewatch_call"] = True
        # Plan beat'inde çözülen hedef, ses satırına da kopyalansın.
        for alan in ("interactive_target", "interactive_target_label"):
            if bt.get(alan) and not s.get(alan):
                s[alan] = bt[alan]
    return satirlar


def gorev_ozeti(bolum: dict) -> list[dict]:
    """Denetim ve rapor için işaretli görevlerin indekslerini döner."""
    out = []
    for si, q in enumerate(bolum.get("sarkilar") or []):
        for bi, x in enumerate(q.get("bolumler") or []):
            if x.get("tur") in ("giris", "veda"):
                continue
            for li, satir in enumerate(x.get("satirlar") or []):
                if tur(x, li) == SORU:
                    out.append({"song": si, "section": bi, "line": li, "text": str(satir)})
    return out
