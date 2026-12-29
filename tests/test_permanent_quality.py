"""Q1–Q7 kalıcı kalite sözleşmesi regresyon testleri (ağsız)."""
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from robot.kalite_kurallari import (  # noqa: E402
    KaliteKuraliHatasi, beat_hatalari, kavram_bagla, klip_render_kontrolu,
    parabolic_arc, sahne_temaya_uygun, soru_zamanlama_kontrolu,
    tts_metni_kontrolu, temaya_gore_havuz, validate_storyboard,
    altyazi_kontrolu,
)
from robot.klip import Klip  # noqa: E402
from robot.storyboard import _popup_sec  # noqa: E402


def beat(**degisiklikler):
    temel = dict(
        spoken_text="Elma", background="park", camera_angle="wide shot",
        safe_zone="center_80", popup_label="elma", popup_tur="nesne",
        popup_zone="top", popup_pos=[300, 110], object_key="elma",
        quality_binding={"kind": "object", "object_key": "elma",
                         "object_keys": ["elma"], "popup_label": "elma"},
    )
    temel.update(degisiklikler)
    return temel


def ses_satiri(metin="Peki ne renk?", bas=1.0, son=2.0):
    kelimeler = metin.split()
    return dict(
        metin=metin, spoken_text=metin, bas=bas, son=son,
        k=[[w, round(bas + i * 0.2, 2), round(bas + (i + 1) * 0.2, 2), True]
           for i, w in enumerate(kelimeler)],
        timestamp_kaynagi="whisper_word",
    )


def soru_satiri():
    s = ses_satiri()
    s.update(question_wait_seconds=2.5, question_marker_zone="top_center",
             question_wait={"bas": 2.0, "son": 4.5})
    return s


class PermanentQualityRules(unittest.TestCase):
    def test_q1_safe_zone_and_zoom(self):
        self.assertEqual(beat_hatalari(beat(), {}), [])
        hatalar = beat_hatalari(beat(zoom=1.06, crop=True, safe_zone="full"), {})
        self.assertTrue(any(x.startswith("Q1") for x in hatalar), hatalar)

    def test_q2_single_source_and_number_context(self):
        bag = kavram_bagla("Plastik şişe sarı kutuya", "geridonusumyap:plastik", "sarı")
        self.assertEqual(bag["object_key"], "plastik_sise")
        self.assertEqual(bag["target_key"], "Sarı Kutu")
        self.assertEqual(bag["motion_source"], "RECYCLING_MAP")
        self.assertEqual(_popup_sec("Yepyeni bir renk doğar"), ("", ""))
        self.assertEqual(_popup_sec("Bir sonraki videoda"), ("", ""))
        self.assertEqual(_popup_sec("Yedi elma var"), ("7", "sayi"))
        self.assertEqual(_popup_sec("Bir iki üç sayalım"), ("1", "sayi"))
        # Açık renk suffix'i soyut "renk" metninde kanonik renge bağlanır.
        self.assertEqual(kavram_bagla("Yepyeni bir renk doğar", "sevin:renk_yesil")["concept_key"], "yeşil")

    def test_q3_exact_pause_and_required_window(self):
        cevap = ses_satiri("Mavi", 4.5, 5.0)
        self.assertEqual(soru_zamanlama_kontrolu([soru_satiri(), cevap], 6.0), [])
        eksik = soru_satiri()
        eksik.pop("question_wait")
        self.assertTrue(soru_zamanlama_kontrolu([eksik, cevap], 6.0))
        yanlis = soru_satiri()
        yanlis["question_wait"]["son"] = 4.0
        self.assertTrue(soru_zamanlama_kontrolu([yanlis, cevap], 6.0))

    def test_q4_popup_position_and_face(self):
        self.assertEqual(beat_hatalari(beat(), {}), [])
        hata = beat_hatalari(beat(popup_pos=[960, 540],
                                  character_face_zones=[[0, 0, 1920, 1080]]), {})
        self.assertTrue(any(x.startswith("Q4") for x in hata), hata)
        self.assertTrue(any(x.startswith("Q4") for x in beat_hatalari(beat(popup_label="çok kelimeli"), {})))
        self.assertTrue(any("çizilemeyen" in x for x in beat_hatalari(beat(object_key="bozuk"), {})))

    def test_q5_theme_pool(self):
        bolum = {"konu": "Park ve doğa"}
        self.assertFalse(sahne_temaya_uygun(bolum, "gece"))
        self.assertTrue(sahne_temaya_uygun(bolum, "park"))
        self.assertNotIn("gece", temaya_gore_havuz(bolum, ["gece", "park"]))

    def test_q6_pronunciation_and_real_timestamps(self):
        self.assertEqual(tts_metni_kontrolu("Luniş", "Lunish"), [])
        self.assertTrue(tts_metni_kontrolu("Luniş", "Luniş"))
        self.assertEqual(altyazi_kontrolu([ses_satiri("Mavi", 1.0, 2.0)]), [])
        eski = ses_satiri("Mavi", 1.0, 2.0)
        eski["k"] = [k[:3] for k in eski["k"]]
        self.assertTrue(altyazi_kontrolu([eski]))

    def test_q7_parabolic_target_motion(self):
        x0, y0 = parabolic_arc(100, 500, 0.0, bas_y=800, hedef_y=600)
        x1, y1 = parabolic_arc(100, 500, 1.0, bas_y=800, hedef_y=600)
        _, yay = parabolic_arc(100, 500, 0.5, bas_y=800, hedef_y=600)
        self.assertEqual((x0, y0), (100, 800))
        self.assertEqual((x1, y1), (500, 600))
        self.assertLess(yay, 700)
        self.assertTrue(any(x.startswith("Q7") for x in beat_hatalari(beat(target_key="Hedef"), {})))
        self.assertFalse(any(x.startswith("Q7") for x in beat_hatalari(beat(target_key="Hedef", object_motion="parabolic_arc"), {})))

    def test_q7_recycling_game_uses_real_arc(self):
        import skia
        from robot.canlandir import An
        from robot.sahneler import G, Y
        from robot import kalite_kurallari as kalite
        from robot import oyun_gunluk as oyunlar

        surface = skia.Surface(G, Y)
        a = An(surface.getCanvas(), 1.0, 1.0, 2.0, 1, 1.0, "a", 1.0,
               "lunis", [], "park", ["plastik_sise"], 0)
        seen = []
        original = kalite.parabolic_arc

        def spy(*args, **kwargs):
            result = original(*args, **kwargs)
            seen.append((args, kwargs, result))
            return result

        with patch.object(kalite, "parabolic_arc", spy):
            oyunlar.geridonusumyap(a)

        self.assertEqual(len(seen), 1)
        args, kwargs, result = seen[0]
        kayit = oyunlar.RECYCLING_MAP["plastik_sise"]
        self.assertEqual(args[1], kayit["kutu_x"])
        self.assertEqual(kwargs["hedef_y"], kayit["hedef_y"])
        lineer_y = kwargs["bas_y"] + (kwargs["hedef_y"] - kwargs["bas_y"]) * args[2]
        self.assertLess(result[1], lineer_y)

    def test_direct_card_gates(self):
        from robot.klip import acilis
        from robot.montaj import kapak

        with patch("robot.klip.Yazici", side_effect=AssertionError("ffmpeg açılmamalı")):
            with self.assertRaises(KaliteKuraliHatasi):
                acilis("/tmp/q1-karti-test.mp4", "Test", ["lunis"], 0.1,
                       sn="gece", konu="Park")

        bolum = {
            "konu": "Park", "baslik": "Test", "kimlik": "test",
            "kapak_yazi": "TEST", "kapak_sahne": "park",
            "kapak_nesneler": ["bozuk_nesne"],
            "sarkilar": [dict(bas="lunis", ekip=[], bolumler=[
                dict(sahne="park", satirlar=["Elma"], oyunlar=["goster:elma"])
            ])],
        }
        with patch("robot.montaj.skia.Surface", side_effect=AssertionError("yüzey açılmamalı")):
            with self.assertRaises(KaliteKuraliHatasi):
                kapak(bolum, "/tmp/q2-kapak-test.jpg")

    def test_all_chapter_plans_pass_render_gate(self):
        from robot.kalite_kurallari import on_render_kontrol
        from robot.storyboard import storyboard_uret

        dosyalar = sorted((ROOT / "bolumler").glob("*.json"))
        self.assertGreaterEqual(len(dosyalar), 17)
        beat_sayisi = 0
        for yol in dosyalar:
            with self.subTest(bolum=yol.name):
                bolum = json.loads(yol.read_text(encoding="utf-8"))
                storyboard_uret(bolum)
                on_render_kontrol(bolum, bolum)
                beat_sayisi += sum(
                    len(x.get("beatler") or [])
                    for q in bolum.get("sarkilar") or []
                    for x in q.get("bolumler") or []
                )
        self.assertGreater(beat_sayisi, 0)

    def test_public_report_and_direct_clip_gate(self):
        rapor = validate_storyboard([beat()], {})
        self.assertIn("ok", rapor)
        q = dict(ad="Test", bas="lunis", ekip=[], bpm=120, sure=1.0,
                 bolumler=[dict(tur="bolum", sahne="park", satirlar=["Elma"], oyunlar=["goster:elma"])])
        satir = ses_satiri("Elma", 0.1, 0.9)
        satir["bolum"] = 0
        klip_render_kontrolu(q, [satir], 1.0, {}, "Meyve")
        q["bolumler"][0]["beatler"] = [beat(zoom=1.2)]
        klip = Klip(q, [satir], [0.0, 0.5], 1.0, "#ff5d8f", {}, [], konu="Meyve")
        with patch("robot.klip.Yazici", side_effect=AssertionError("ffmpeg açılmamalı")):
            with self.assertRaises(KaliteKuraliHatasi):
                klip.yaz("/tmp/kalıcı-q1-test.mp4")


if __name__ == "__main__":
    unittest.main()
