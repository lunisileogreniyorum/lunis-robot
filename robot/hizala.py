"""Üretilen şarkıyı dinler: sözler doğru mu, hangi kelime kaçıncı saniyede, vuruşlar nerede."""
import gc
import subprocess

import numpy as np

from .ortam import FFMPEG
from .sozler import hecele, kelimeler, yalin

_model = {}


def ses_oku(yol, hz, kanal=1):
    ham = subprocess.run([FFMPEG, "-v", "error", "-i", str(yol), "-ac", str(kanal), "-ar", str(hz), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    # np.frombuffer salt-okunur dizi verir; kenar fade ve karıştırma yerinde
    # yazdığı için yazılabilir kopya dönülür (ValueError: output array is read-only).
    d = np.frombuffer(ham, np.float32).copy()
    return d if kanal == 1 else d.reshape(-1, kanal)


RAKAM = {"1": "bir", "2": "iki", "3": "üç", "4": "dört", "5": "beş", "6": "altı", "7": "yedi", "8": "sekiz", "9": "dokuz", "10": "on"}

# Q6 kapsam eşiği: kelimelerin en az bu kadarı gerçek ("True") ya da komşu
# gerçek zamanlardan ara değerle ("ara") doldurulmuş olmalı. Altındaysa TTS
# gerçekten bozuktur ve şarkı yeniden üretilir.
KAPSAM_ESIK = 0.70


def _sik(metin):
    """Art arda gelen aynı harfleri teke indirir ("mutluuu" → "mutlu")."""
    cikan = []
    for h in metin:
        if not cikan or h != cikan[-1]:
            cikan.append(h)
    return "".join(cikan)


def _kanon(kelime):
    """Karşılaştırma anahtarı: noktalama/tire/kesme atılır, Türkçe büyük-küçük
    harf farkı düzleşir (İ/i, I/ı), uzatılan heceler sıkıştırılır.

    Hem şarkı sözü hem Whisper çıktısı bu anahtarla karşılaştırılır; böylece
    "Noel Baba'nın" / "noel babanın", "IŞIK" / "ışık", "Mutluu" / "mutlu"
    eşleşmesi harf hizalamasında kopmaz.
    """
    return _sik(yalin(kelime))


def kapsam(satirlar):
    """Altyazıya yazılabilir kelimelerin oranı (0-1).

    Gerçek word-level gözlem (``True``) ve iki gerçek komşu arasına hece
    oranıyla yerleştirilmiş ara zaman (``"ara"``) sayılır; komşusuz tahmin
    (``False`` / ``None``) sayılmaz.
    """
    tum = [k for s in satirlar or [] for k in (s.get("k") or [])]
    if not tum:
        return 0.0
    return sum(1 for k in tum if len(k) >= 4 and (k[3] is True or k[3] == "ara") and k[1] is not None) / len(tum)


def dinle(yol, model="small", kaydir=0.0):
    """[(kelime, başlangıç, bitiş)] -- sözlerden habersiz, ham dinleme.

    kaydir: baştan bu kadar saniye atlanır. Model bazen uzun girişte takılıp aynı heceyi yazar;
    farklı yerden başlatmak bunu çözer.
    """
    from faster_whisper import WhisperModel

    if model not in _model:
        _model.clear()
        _model[model] = WhisperModel(model, device="cpu", compute_type="int8")
    parca, _ = _model[model].transcribe(ses_oku(yol, 16000)[int(kaydir * 16000):], language="tr", word_timestamps=True, beam_size=5,
                                        condition_on_previous_text=False, temperature=[0.0, 0.2, 0.4, 0.6])
    c = []
    for p in parca:
        for w in p.words or []:
            k = w.word.strip()
            k = RAKAM.get(k.strip(".,!?-–"), k)
            if yalin(k) and len(k) < 30:            # 30+ harflik "kelime" takılma belirtisidir
                c.append((k, float(w.start) + kaydir, float(w.end) + kaydir))
    return c


def dinle_hizala(sarki, yol, sure, model, yeter):
    """Gerekirse üç ayrı noktadan dinler, sözlere en iyi oturanı döner: (puan, bulunan, satırlar)."""
    en = None
    for kaydir in (0.0, 5.0, 11.0):
        s = hizala(sarki, dinle(yol, model, kaydir), sure)
        # Kapsamı yeterli aday, yalnızca metin puanından önce gelir.
        kap = kapsam(s[2])
        aday_anahtari = (kap >= KAPSAM_ESIK, s[0], kap)
        en_anahtari = (kapsam(en[2]) >= KAPSAM_ESIK, en[0], kapsam(en[2])) if en is not None else None
        if en is None or aday_anahtari > en_anahtari:
            en = s
        if en[0] >= yeter and kapsam(en[2]) >= KAPSAM_ESIK:
            break
    return en


# "Luniş" yerine duyulabilecek benzerleri. Söylenen ad bunların arasında kaçıncı sırada?
BENZER = ("Luniş Lüniş Loniş Löniş Runiş Röniş Rüniş Roniş Nuniş Yuniş Duniş Muniş Buniş Luliş Lunuş Lanış Leniş Liniş "
          "Lumiş Lulış Unış Luluş Lunış Güniş").split()


def ad_sirasi(yol, satirlar, model):
    """Kahramanın adı en net söylendiği satırda kaçıncı sırada? 1 en iyisi. Ad hiç geçmiyorsa 0."""
    from faster_whisper.tokenizer import Tokenizer

    ad, m = BENZER[0], _model.get(model)
    satir = {s["metin"]: s for s in reversed(satirlar) if ad in s["metin"]}      # aynı satırı bir kez dinle
    if not satir or m is None:
        return 0
    tk = Tokenizer(m.hf_tokenizer, True, task="transcribe", language="tr")
    x, sira = ses_oku(yol, 16000), []
    for s in satir.values():
        p = dict.fromkeys(BENZER, 0.0)
        for on in (0.25, 0.7):
            f = m.feature_extractor(x[int(max(0, s["bas"] - on) * 16000):int((s["son"] + 0.4) * 16000)])[:, :3000]
            n = f.shape[-1]
            e = m.encode(np.pad(f, ((0, 0), (0, 3000 - n))).astype(np.float32))
            for a in BENZER:
                r = m.model.align(e, tk.sot_sequence, [tk.encode(" " + s["metin"].replace(ad, a))], [n], median_filter_width=7)[0]
                p[a] += sum(np.log(max(q, 1e-9)) for q in r.text_token_probs)
        sira.append(sorted(p, key=p.get, reverse=True).index(ad) + 1)
    return min(sira)


def sagir():
    """Dinleme modelini bellekten at (şarkı üretimi çok bellek ister)."""
    _model.clear()
    gc.collect()


def _harfler(duyulan):
    harf, bas, son = [], [], []
    for w, a, b in duyulan:
        y = _kanon(w)
        if not y:
            continue
        b = max(b, a + 0.05)
        for i, h in enumerate(y):
            harf.append(h)
            bas.append(a + (b - a) * i / len(y))
            son.append(a + (b - a) * (i + 1) / len(y))
    return harf, bas, son


def _esle(L, D):
    """Harf düzeyinde hizalama (Needleman-Wunsch). L[i] -> D indeksi ya da -1."""
    n, m = len(L), len(D)
    S = np.zeros((n + 1, m + 1), np.int32)
    S[:, 0] = -np.arange(n + 1)
    S[0, :] = 0                                     # baştaki fazladan sesler bedava
    d = np.array([ord(x) for x in D]) if m else np.zeros(0, int)
    for i in range(1, n + 1):
        cap = S[i - 1, :-1] + np.where(d == ord(L[i - 1]), 3, -2)
        ust = S[i - 1, 1:] - 1
        en = np.maximum(cap, ust)
        a = S[i, 0]
        for j in range(m):
            a = max(en[j], a - 1)
            S[i, j + 1] = a
    es = [-1] * n
    i, j = n, int(np.argmax(S[n]))
    while i > 0 and j > 0:
        uy = L[i - 1] == D[j - 1]
        if S[i, j] == S[i - 1, j - 1] + (3 if uy else -2):
            if uy:
                es[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif S[i, j] == S[i - 1, j] - 1:
            i -= 1
        else:
            j -= 1
    return es


def hizala(sarki, duyulan, sure):
    """Dönüş: (puan 0-1, bulunan 0-1, satırlar). Satır: {metin, bolum, k: [[kelime, baş, son], ...]}

    Şarkı motoru bazen nakaratı fazladan bir kez daha söyler. Her nakaratın iki kez okunduğu
    dizilişler de denenir; duyulanı belirgin biçimde daha iyi açıklayan seçilir.
    """
    D = _harfler(duyulan)[0]

    def oran(sira):
        L = [h for b in sira for s in sarki["bolumler"][b]["satirlar"] for k in kelimeler(s) for h in _kanon(k)]
        return 2 * sum(e >= 0 for e in _esle(L, D)) / max(1, len(L) + len(D))

    sira = list(range(len(sarki["bolumler"])))
    en = oran(sira)
    if en < 0.93:
        for b in [b for b in sira if sarki["bolumler"][b]["tur"] == "nakarat"]:
            aday = sorted(sira + [b])
            o = oran(aday)
            if o > en + 0.04:
                sira, en = aday, o
    return _yerlestir(sarki, sira, duyulan, sure)


def _yerlestir(sarki, sira, duyulan, sure):
    # Dördüncü alan timestamp kaynağını işaretler: True = Whisper word-level
    # gözlemi, False = sonradan üretilmiş tahmin. Q6 yalnız True kayıtları kabul eder.
    satirlar = [dict(metin=s, bolum=b, k=[[k, None, None, False] for k in kelimeler(s)])
                for b in sira for s in sarki["bolumler"][b]["satirlar"]]
    tum = [k for s in satirlar for k in s["k"]]
    L = [h for k in tum for h in _kanon(k[0])]
    D, bas, son = _harfler(duyulan)
    es = _esle(L, D)
    p = 0
    for k in tum:
        u = max(1, len(_kanon(k[0])))
        t = [es[p + i] for i in range(u) if es[p + i] >= 0]
        if len(t) >= max(1, u * 0.45):
            k[1], k[2] = bas[t[0]], son[t[-1]]
            if k[2] - k[1] > 0.55 * u:              # eşleşme iki uzak yere bölünmüşse güvenme
                k[1] = k[2] = None
            else:
                k[3] = True                         # gerçek Whisper word-level gözlemi
        p += u
    puan = sum(e >= 0 for e in es) / max(1, len(L))
    bulunan = sum(len(k) >= 4 and k[3] is True for k in tum) / max(1, len(tum))

    # Duyulmayan kelimeleri komşularının arasına hece sayısına göre yerleştir
    hece = [max(1, len(hecele(k[0]))) for k in tum]
    bilinen = [(k[2] - k[1]) / h for k, h in zip(tum, hece) if k[1] is not None]
    hs = float(np.median(bilinen)) if bilinen else 0.3
    i = 0
    while i < len(tum):
        if tum[i][1] is not None:
            i += 1
            continue
        j = i
        while j < len(tum) and tum[j][1] is None:
            j += 1
        a = tum[i - 1][2] if i else max(0.0, (tum[j][1] if j < len(tum) else 4.0) - hs * sum(hece[i:j]) * 1.1)
        b = tum[j][1] if j < len(tum) else min(sure - 0.3, a + hs * sum(hece[i:j]) * 1.3)
        b = max(b, a + 0.08 * (j - i))
        o = min((b - a) / sum(hece[i:j]), hs * 1.6)
        t = b - o * sum(hece[i:j]) if i and tum[i][0] == satirlar_ilk(satirlar, tum[i]) else a
        for q in range(i, j):
            tum[q][1], tum[q][2] = t, t + o * hece[q] * 0.95
            t += o * hece[q]
        i = j
    # Q6 yedek zamanlama: iki gerçek komşunun arasında kalan kelimeler
    # atılmaz. Önceki eşleşen kelimenin bitişiyle sonraki eşleşen kelimenin
    # başlangıcı arası, hece sayısı oranına göre yumuşakça paylaştırılır ve
    # kelime ``"ara"`` olarak işaretlenir (tahmin değil, komşuya bağlı ara
    # değer). Başta/sonda komşusu olmayan kelimeler tahmin olarak kalır ve
    # kapsam hesabında eşleşmemiş sayılır.
    gercek = [i for i, k in enumerate(tum) if k[3] is True]
    if gercek:
        i = gercek[0] + 1
        while i < gercek[-1]:
            if tum[i][3] is True:
                i += 1
                continue
            j = i
            while j <= gercek[-1] and tum[j][3] is not True:
                j += 1
            a, b = float(tum[i - 1][2]), float(tum[j][1])
            heceler = [max(1, len(hecele(tum[q][0]))) for q in range(i, j)]
            if b - a >= 0.05 and heceler:
                pay, t = sum(heceler), a
                for q, h in zip(range(i, j), heceler):
                    d = (b - a) * h / pay
                    tum[q][1], tum[q][2] = round(t, 4), round(min(b, t + d), 4)
                    tum[q][3] = "ara"
                    t += d
            i = j

    # Satır içi kuyruk/baş kelimeler: satırın en az bir gerçek gözlemi varsa
    # kalan kelimeler de önceki/sonraki gerçek sınıra yaslanan "ara" zamandır.
    # Hiç gerçek kelime duyulmamış satır "tahmin" kalır ve Q6 kapısından geçmez.
    for s in satirlar:
        if any(k[3] is True for k in s["k"]):
            for k in s["k"]:
                if k[3] is not True:
                    k[3] = "ara"

    onceki = 0.0
    for k in tum:
        k[1] = max(k[1], onceki)
        k[2] = min(max(k[2], k[1] + 0.12), sure)
        onceki = k[1] + 0.08
    for k, s in zip(tum, tum[1:]):
        k[2] = min(k[2], max(s[1], k[1] + 0.08))
    sonuc = toparla(satirlar)
    # Üst düzey etiket kelime kanıtının özeti olabilir; tek başına gerçek
    # timestamp kanıtı sayılmaz. Eksik gözlem olan satır açıkça ``tahmin``
    # olarak işaretlenir ve Q6 altyazı kapısından reddedilir.
    for s in sonuc:
        kel = str(s.get("metin") or "").split()
        ham = s.get("k") or []
        gecerli = (len(ham) >= len(kel) and bool(kel) and all(
            len(k) >= 4 and (k[3] is True or k[3] == "ara") and k[1] is not None and k[2] is not None
            for k in ham[:len(kel)]
        ))
        hepsi_gercek = gecerli and all(k[3] is True for k in ham[:len(kel)])
        s["timestamp_kaynagi"] = ("whisper_word" if hepsi_gercek
                                  else "whisper_word+aralik" if gecerli else "tahmin")
    return puan, bulunan, sonuc


def toparla(satirlar):
    """Dinleme modeli susuştan sonraki kelimeyi susuşun başından başlatır; aşırı uzun kelimeyi sona yasla."""
    tum = [(k, max(1, len(hecele(k[0])))) for s in satirlar for k in s["k"]]
    hs = float(np.median([(k[2] - k[1]) / h for k, h in tum]))
    for k, h in tum:
        k[1] = max(k[1], k[2] - max(0.45, 1.6 * hs * h))
    for s in satirlar:
        s["bas"], s["son"] = s["k"][0][1], s["k"][-1][2]
    return satirlar


def satirlar_ilk(satirlar, kelime):
    for s in satirlar:
        if s["k"][0] is kelime:
            return kelime[0]
    return None


def vuruslar(yol, bpm):
    """Bilinen tempo etrafında vuruş takibi."""
    hz, adim = 22050, 512
    x = ses_oku(yol, hz)
    n = (len(x) - 1024) // adim
    pencere = np.hanning(1024).astype(np.float32)
    onceki, akis = None, np.zeros(n, np.float32)
    for b in range(0, n, 2048):                     # parça parça: bellek dostu
        idx = np.arange(b, min(n, b + 2048))[:, None] * adim + np.arange(1024)[None]
        M = np.log1p(20 * np.abs(np.fft.rfft(x[idx] * pencere, axis=1))).astype(np.float32)
        onc = np.vstack([M[:1] if onceki is None else onceki, M[:-1]])
        akis[b : b + len(M)] = np.maximum(0, M - onc).mean(1)
        onceki = M[-1:]
    akis = (akis - np.convolve(akis, np.ones(43) / 43, "same")) / (akis.std() + 1e-6)
    akis = np.maximum(akis, 0)
    fps = hz / adim
    en, P = -1, 60 * fps / bpm
    for o in np.linspace(0.95, 1.05, 81):           # gerçek tempoyu ince ayarla
        p = 60 * fps / (bpm * o)
        k = np.arange(0, n, 1)
        g = abs(np.sum(akis * np.exp(-2j * np.pi * k / p)))
        if g > en:
            en, P = g, p
    sk, ger = np.zeros(n), np.full(n, -1)
    lo, hi = int(P * 0.6), int(P * 1.6)
    ara = np.arange(lo, hi)
    ceza = -90 * np.log(ara / P) ** 2
    for t in range(n):
        q = t - ara
        ok = q >= 0
        sk[t] = akis[t]
        if ok.any():
            s = sk[q[ok]] + ceza[ok]
            i = int(np.argmax(s))
            if s[i] > 0:
                sk[t] += s[i]
                ger[t] = q[ok][i]
    t = n - int(P) + int(np.argmax(sk[-int(P):]))
    v = []
    while t >= 0:
        v.append(t / fps)
        t = ger[t]
    v = v[::-1]
    T = P / fps
    while v[0] > T * 0.6:
        v.insert(0, v[0] - T)
    while v[-1] < len(x) / hz + 2:
        v.append(v[-1] + T)
    return [round(float(q), 3) for q in v]
