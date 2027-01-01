"""Kalıcı düzeltme testleri (bu paket):

1. Soru beklemesinde müzik kesilmez (tam sessizlik çocukları tedirgin ediyordu).
2. "yürür" ve ailesi tam seslendirilir ("yür" olarak yutulmaz).
3. Şarkı süresi toplamı video üst kapısının (SURE_MAX) altında kalır.
4. Sahne çeşitliliği kapısı yalnız KOMŞU beat çiftlerini değerlendirir.
"""
import copy
import json
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


class SoruBeklemesi(unittest.TestCase):
    def test_muzik_soru_beklemesinde_kisilir_ama_susmaz(self):
        from robot import montaj

        hz = montaj.HZ
        ses = np.ones((hz * 10, 2), dtype=np.float32)
        satirlar = [dict(bas=1.0, son=2.5, metin="Ayı mı büyük?",
                         question_wait=dict(bas=2.5, son=5.0)),
                    dict(bas=5.0, son=6.0, metin="Karınca küçük.")]
        cikti = montaj._ducking(ses, satirlar)
        self.assertEqual(cikti.shape, ses.shape)
        bekleme = cikti[int(2.6 * hz):int(4.9 * hz)]
        self.assertGreater(float(bekleme.min()), 0.6)          # melodi devam ediyor
        self.assertLessEqual(float(cikti[int(1.1 * hz):int(2.4 * hz)].max()), 0.86)
        self.assertEqual(montaj.SORU_SEVIYESI, 0.7)
        self.assertGreater(montaj.SORU_SEVIYESI, 0.35)          # eski tam-sessizlik değeri

    def test_soru_pause_sabitleri_korunur(self):
        from robot.kalite_kurallari import QUESTION_PAUSE

        self.assertEqual(QUESTION_PAUSE, 2.5)                   # bekleme süresi aynı, dolgu müzikli


class YururTelaffuzu(unittest.TestCase):
    def test_son_hece_yutulmaz(self):
        from robot.sozler import _telaffuz, tts_metni_duzenle

        for satir in ("Karınca yavaş yürür yolda", "Yavaş yürür mü minik karınca?",
                      "Hızlı koşup yavaş yürüdük", "Birlikte yürüyor"):
            with self.subTest(satir=satir):
                ses = tts_metni_duzenle(_telaffuz(satir))
                self.assertNotEqual(ses, satir)                 # telaffuz katmanı devrede
        self.assertIn("yü rür", tts_metni_duzenle("Karınca yavaş yürür yolda"))

    def test_heceleme_bozulmaz_zamanlama_harf_bazli(self):
        from robot.hizala import _kanon
        from robot.sozler import hecele

        self.assertEqual(hecele("yürür"), ["yü", "rür"])
        # Seslendirme metni hecelere ayrılsa da hizalama harf bazlı: söz değişmez.
        self.assertEqual("".join(_kanon(p) for p in "yü rür".split()), _kanon("yürür"))


class VideoSureSiniri(unittest.TestCase):
    def test_sabitler_denetim_kapisiyla_ayni(self):
        from robot.denetle_video import SURE_MAX
        from robot.sozler import KART_PAYI, SURE_TAVANI, VIDEO_SURE_UST

        self.assertEqual(VIDEO_SURE_UST, SURE_MAX)
        self.assertEqual(SURE_TAVANI, VIDEO_SURE_UST - KART_PAYI)
        self.assertEqual(SURE_TAVANI, 168)

    def test_hedef_video_ust_sinirina_sikisir(self):
        from robot.sozler import SURE_TAVANI, denetle
        from robot.yazar import _ayarla

        bolum = json.loads((ROOT / "bolumler" / "36-zit-kavramlar.json").read_text(encoding="utf-8"))
        # Hedef 174 yazsa da plan tavanı (168) uygulanır: 174 + 15 sn = 189 sn kapıyı aşıyordu.
        yeni = copy.deepcopy(bolum)
        _ayarla(yeni, [124, 174])
        self.assertLessEqual(sum(q["sure"] for q in yeni["sarkilar"]), SURE_TAVANI)
        self.assertEqual(yeni["hedef"][1], SURE_TAVANI)
        self.assertFalse([h for h in denetle(yeni) if "sure" in h])
        # Depodaki hazır planlar da kapının altında (yeniden üretimde sürpriz olmasın).
        self.assertLessEqual(sum(q["sure"] for q in bolum["sarkilar"]), SURE_TAVANI)

    def test_asiri_uzun_plan_denetimde_yakalanir(self):
        from robot.sozler import SURE_TAVANI, denetle

        bolum = json.loads((ROOT / "bolumler" / "36-zit-kavramlar.json").read_text(encoding="utf-8"))
        uzun = copy.deepcopy(bolum)
        for q in uzun["sarkilar"]:
            q["sure"] = q["sure"] + 10
        self.assertGreater(sum(q["sure"] for q in uzun["sarkilar"]), SURE_TAVANI)
        self.assertTrue([h for h in denetle(uzun) if "sure" in h])


class SahneCesitliligi(unittest.TestCase):
    def test_kapi_yalniz_komsu_ciftlere_bakar(self):
        from robot.denetle_video import _sahne_cesitliligi

        # 1. ve 3. beat aynı arka plan (komşu değil); komşular birbirinden farklı.
        vektorler = [[10.0, 10.0, 10.0, 10.0], [60.0, 60.0, 60.0, 60.0],
                     [10.0, 10.0, 10.0, 10.0], [120.0, 120.0, 120.0, 120.0]]
        farklar = [sum(abs(a - b) for a, b in zip(vektorler[i], vektorler[i + 1])) / 4
                   for i in range(len(vektorler) - 1)]
        zayif = sum(1 for f in farklar if f < 2.0)
        ornekler = [(dict(sarki=0, bolum=0, satir=i), r) for i, r in enumerate(vektorler)]
        ok, bilgi, cift = _sahne_cesitliligi(ornekler, farklar, zayif)
        self.assertTrue(ok, bilgi)                              # komşu olmayan tekrar kapıyı düşürmez
        self.assertIn("komşu olmayan en benzer çift 0.0", bilgi)
        self.assertEqual([c["satir"] for c in cift], [0, 1])

    def test_ardisik_ayni_sahne_kapiyi_dusurur(self):
        from robot.denetle_video import _sahne_cesitliligi

        vektorler = [[10.0, 10.0, 10.0, 10.0], [10.0, 10.0, 10.0, 10.0],
                     [10.0, 10.0, 10.0, 10.0], [10.0, 10.0, 10.0, 10.0]]
        farklar = [0.0, 0.0, 0.0]
        ornekler = [(dict(sarki=0, bolum=0, satir=i), r) for i, r in enumerate(vektorler)]
        ok, bilgi, _ = _sahne_cesitliligi(ornekler, farklar, 3)
        self.assertFalse(ok, bilgi)

    def test_36_sahne_havuzu_genisler(self):
        from robot.storyboard import storyboard_uret

        ham = (ROOT / "bolumler" / "36-zit-kavramlar.json").read_text(encoding="utf-8")
        bolum = json.loads(ham)
        # Eski dar havuz (9 sahne / 38 beat) zorlanır: genişletme olmasa her sahne ~4 kez dönerdi.
        dar = ["bahce", "cayir", "ciftlik", "deniz", "orman", "park", "pazar", "piknik", "tren"]
        storyboard_uret(bolum, dar)
        beatler = [bt["background"] for q in bolum["sarkilar"] for x in q["bolumler"] for bt in x["beatler"]]
        self.assertGreaterEqual(len(set(beatler)), 15)          # 9 sahnelik havuz tekrarı azaldı
        self.assertGreater(len(set(beatler)), len(dar))
        ardisik = sum(1 for a, b in zip(beatler, beatler[1:]) if a == b)
        self.assertLessEqual(ardisik, 8)
        self.assertEqual(ham, (ROOT / "bolumler" / "36-zit-kavramlar.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
