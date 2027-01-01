"""3 sn etkileşimli görev ve geriye uyumlu Q3 regresyon testleri."""
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np
import skia

from robot import denetle_video as dv
from robot import sarki
from robot import sfx
from robot import sozler
from robot.kalite_kurallari import tts_girdi_kontrolu
from robot.klip import Klip
from robot.storyboard import storyboard_uret, zamanli
from robot.etkilesim import INTERACTIVE_PAUSE, pencere, soru_suresi
from robot.kalite_kurallari import beat_hatalari, soru_zamanlama_kontrolu


def _ses_satir(metin, bas, son, **ek):
    s = dict(metin=metin, spoken_text=metin, bas=bas, son=son, k=[])
    s.update(ek)
    return s


class EtkilesimZamanlama(unittest.TestCase):
    def test_marked_question_is_3_seconds_and_legacy_is_2_5(self):
        yeni = _ses_satir("Kırmızı mı?", 1.0, 2.0, interactive_wait=True)
        eski = _ses_satir("Kırmızı mı?", 1.0, 2.0)
        self.assertEqual(soru_suresi(yeni), INTERACTIVE_PAUSE)
        self.assertEqual(soru_suresi(eski), 2.5)
        self.assertEqual(pencere(yeni), {"bas": 2.0, "son": 5.0})
        self.assertEqual(pencere(eski), {"bas": 2.0, "son": 4.5})

    def test_q3_accepts_real_3_second_window(self):
        soru = _ses_satir(
            "Kırmızı mı?", 1.0, 2.0, interactive_wait=True,
            question_wait_seconds=3.0, question_marker_zone="top_center",
            question_wait={"bas": 2.0, "son": 5.0},
        )
        cevap = _ses_satir("Evet, kırmızı.", 5.0, 6.0)
        self.assertEqual(soru_zamanlama_kontrolu([soru, cevap], 7.0), [])
        yanlis = dict(soru, question_wait={"bas": 2.0, "son": 4.5})
        self.assertTrue(soru_zamanlama_kontrolu([yanlis, cevap], 7.0))

    def test_wav_pause_is_exactly_3_seconds_and_shifts_real_times(self):
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp) / "sarki.wav"
            hz = 48000
            sarki._wav_yaz(yol, np.zeros((hz * 6, 2), dtype=np.float32), hz, 2)
            satirlar = [
                _ses_satir("Kırmızı mı?", 1.0, 2.0, interactive_wait=True),
                _ses_satir("Evet, kırmızı.", 3.0, 4.0),
            ]
            sonuc, sure, eklenen = sarki.soru_pause_uygula(yol, satirlar, 6.0)
            self.assertEqual(sure, 8.0)
            self.assertEqual(eklenen, 2.0)
            self.assertEqual(sonuc[0]["question_wait"], {"bas": 2.0, "son": 5.0})
            self.assertEqual((sonuc[1]["bas"], sonuc[1]["son"]), (5.0, 6.0))

    def test_interactive_beat_q3(self):
        bt = dict(
            spoken_text="Kırmızı mı?", background="park", camera_angle="wide shot",
            safe_zone="center_80", bas=1.0, son=2.0,
            interactive_wait=True, question_wait_seconds=3.0,
            question_marker_zone="top_center", question_marker_pos=[960, 175],
            question_wait={"bas": 2.0, "son": 5.0},
        )
        self.assertFalse([h for h in beat_hatalari(bt, {}) if h.startswith("Q3")])


class EtkilesimSesleri(unittest.TestCase):
    def test_tick_tock_and_ding_are_scheduled(self):
        q = {"bolumler": [{
            "satirlar": ["Kırmızı mı?", "Evet, kırmızı."],
            "etkilesim": ["soru", "cevap"], "beatler": [{}, {}],
        }]}
        satirlar = [
            _ses_satir("Kırmızı mı?", 1.0, 2.0, bolum=0, satir=0,
                       interactive_wait=True, question_wait={"bas": 2.0, "son": 5.0}),
            _ses_satir("Evet, kırmızı.", 5.0, 6.0, bolum=0, satir=1),
        ]
        olaylar = sfx.beat_olaylari(q, satirlar)
        tiklar = [o for o in olaylar if o[1] == "tik_tak"]
        self.assertEqual([o[0] for o in tiklar], [2.1, 3.0, 4.0])
        self.assertIn((5.0, "ding", 0), olaylar)

    def test_synth_assets_are_pcm_wav(self):
        eski_klasor, eski_onbellek = sfx.CALISMA, dict(sfx._onbellek)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                sfx.CALISMA = Path(tmp)
                sfx._onbellek.clear()
                yollar = sfx.kayit_efektleri()
                self.assertEqual(set(yollar), {"tik_tak", "ding"})
                for ad in ("tik_tak", "ding"):
                    yol = Path(yollar[ad])
                    self.assertTrue(yol.exists(), yol)
                    with wave.open(str(yol), "rb") as w:
                        self.assertEqual(w.getnchannels(), 1)
                        self.assertEqual(w.getsampwidth(), 2)
                        self.assertEqual(w.getframerate(), sfx.HZ)
                        self.assertGreater(w.getnframes(), 100)
        finally:
            sfx.CALISMA = eski_klasor
            sfx._onbellek.clear()
            sfx._onbellek.update(eski_onbellek)


class RitmikTts(unittest.TestCase):
    def test_rhythmic_pauses_survive_sanitizing(self):
        self.assertIn("kır, mı, zı", sozler.tts_metni_duzenle("Kır-mı-zı!"))
        self.assertIn("bir, ... iki, ... üç, ...", sozler.tts_metni_duzenle("Bir... İki... Üç!"))
        q = {"bolumler": [{"tur": "kita", "satirlar": ["Kır-mı-zı!", "Bir... İki... Üç!"]}]}
        lyrics = sozler.ace_sozu(q)
        self.assertEqual(tts_girdi_kontrolu(q, lyrics), [])


class StoryboardZamanlama(unittest.TestCase):
    def test_real_question_window_is_shifted_not_recomputed(self):
        metinler = ["Kırmızı mı?", "Evet, kırmızı."]
        satirlar = [
            _ses_satir(
                metinler[0], 1.0, 2.0, bolum=0, satir=0,
                interactive_wait=True, question_wait_seconds=3.0,
                question_wait={"bas": 2.0, "son": 5.0},
            ),
            _ses_satir(metinler[1], 5.0, 6.0, bolum=0, satir=1),
        ]
        beatler = [dict(
            spoken_text=m, background="park", camera_angle="wide shot",
            safe_zone="center_80", popup_label="", popup_tur="",
            sfx="pop", sfx_varyant="", oyun="dans",
        ) for m in metinler]
        q = {
            "ad": "Test", "bpm": 120, "ton": "C", "sure": 8.0, "tarz": "test",
            "bas": "lunis", "ekip": [],
            "bolumler": [{
                "tur": "kita", "sahne": "park", "satirlar": metinler,
                "etkilesim": ["soru", "cevap"], "oyunlar": ["dans", "dans"],
                "beatler": beatler,
            }],
        }
        b = {"kimlik": "test", "baslik": "Test", "konu": "", "nesneler": {},
             "sarkilar": [q], "hedef": [7, 9]}
        cikis = zamanli(b, [{"satirlar": satirlar}], [10.0])
        self.assertEqual(cikis[0]["question_wait"], {"bas": 12.0, "son": 15.0})
        self.assertEqual(cikis[0]["question_wait_seconds"], 3.0)

    def test_legacy_without_real_window_keeps_2_5_and_drops_planned_window(self):
        metinler = ["Kırmızı mı?", "Evet, kırmızı."]
        satirlar = [
            _ses_satir(metinler[0], 1.0, 2.0, bolum=0, satir=0),
            _ses_satir(metinler[1], 4.5, 5.5, bolum=0, satir=1),
        ]
        beatler = [dict(
            spoken_text=m, background="park", camera_angle="wide shot",
            safe_zone="center_80", popup_label="", popup_tur="",
            sfx="pop", sfx_varyant="", oyun="dans",
            question_wait_seconds=3.0, question_wait={"bas": 2.0, "son": 5.0},
        ) for m in metinler]
        q = {
            "ad": "Test", "bpm": 120, "ton": "C", "sure": 8.0, "tarz": "test",
            "bas": "lunis", "ekip": [],
            "bolumler": [{
                "tur": "kita", "sahne": "park", "satirlar": metinler,
                "beatler": beatler,
            }],
        }
        b = {"kimlik": "test", "baslik": "Test", "konu": "", "nesneler": {},
             "sarkilar": [q], "hedef": [7, 9]}
        cikis = zamanli(b, [{"satirlar": satirlar}], [10.0])
        self.assertEqual(cikis[0]["question_wait_seconds"], 2.5)
        self.assertEqual(cikis[0]["question_marker_pos"], [960, 175])
        self.assertNotIn("question_wait", cikis[0])
        self.assertNotIn("interactive_wait", cikis[0])


class EtkilesimCanvas(unittest.TestCase):
    def test_storyboard_resolves_real_apple_target(self):
        b = {
            "kimlik": "test", "baslik": "Test", "konu": "renk", "nesneler": {}, "hedef": [7, 9],
            "sarkilar": [{
                "ad": "Test", "bpm": 120, "ton": "C", "sure": 8.0, "tarz": "test",
                "bas": "lunis", "ekip": [],
                "bolumler": [{
                    "tur": "kita", "sahne": "park",
                    "satirlar": ["Bu elma hangi renk?", "Evet, kırmızı elma."],
                    "etkilesim": ["soru", "cevap"], "oyunlar": ["", ""],
                }],
            }],
        }
        storyboard_uret(b)
        soru_beat = b["sarkilar"][0]["bolumler"][0]["beatler"][0]
        self.assertEqual(soru_beat["interactive_target"], "elma")
        self.assertNotEqual(soru_beat["interactive_target"], "yildiz")

    def test_question_and_target_overlays_preserve_canvas(self):
        k = Klip.__new__(Klip)
        k.sorular = [(2.0, 5.0)]
        k.s = [_ses_satir(
            "Kırmızı mı?", 1.0, 2.0, bolum=0, satir=0,
            interactive_wait=True, question_wait={"bas": 2.0, "son": 5.0},
        )]
        k.q = {"bolumler": [{"etkilesim": ["soru"], "beatler": [{}]}]}
        k.beatler = {}
        k.olay = []
        k.ek = {}
        for ad in ("_soru_ciz", "_etkilesim_vurgu_ciz"):
            with self.subTest(overlay=ad):
                surface = skia.Surface(1920, 1080)
                canvas = surface.getCanvas()
                canvas.clear(skia.ColorWHITE)
                before = canvas.getTotalMatrix()
                sayac = canvas.getSaveCount()
                getattr(k, ad)(canvas, 3.2)
                after = canvas.getTotalMatrix()
                self.assertEqual(canvas.getSaveCount(), sayac)
                self.assertEqual(
                    (after.getScaleX(), after.getScaleY(), after.getTranslateX(), after.getTranslateY()),
                    (before.getScaleX(), before.getScaleY(), before.getTranslateX(), before.getTranslateY()),
                )

    def test_real_apple_target_is_drawn_instead_of_star_fallback(self):
        k = Klip.__new__(Klip)
        k.s = [_ses_satir(
            "Bu elma hangi renk?", 1.0, 2.0, bolum=0, satir=0,
            interactive_wait=True, question_wait={"bas": 2.0, "son": 5.0},
        )]
        k.q = {"bolumler": [{"etkilesim": ["soru"], "beatler": [{}]}]}
        k.beatler = {(0, 0): {"interactive_target": "elma"}}
        k.olay = []
        k.ek = {}
        surface = skia.Surface(1920, 1080)
        with patch("robot.klip.nesne") as ciz:
            k._etkilesim_vurgu_ciz(surface.getCanvas(), 3.2)
        self.assertEqual([c.args[1] for c in ciz.call_args_list], ["elma"])


class EtkilesimQaKaniti(unittest.TestCase):
    def test_only_marked_3_second_windows_are_exemptible(self):
        yeni = {"interactive_wait": True, "question_wait": {"bas": 10.0, "son": 13.0}}
        eski = {"question_wait_seconds": 2.5, "question_wait": {"bas": 20.0, "son": 22.5}}
        self.assertEqual(dv._etkilesim_beklemeleri([yeni, eski]), [{"bas": 10.0, "son": 13.0}])

    def test_motion_requires_real_frame_difference(self):
        p = {"bas": 10.0, "son": 13.0}
        with patch.object(dv, "_rgb_kare", side_effect=[np.zeros((54, 96, 3)), np.zeros((54, 96, 3)), np.zeros((54, 96, 3))]):
            self.assertFalse(dv._hareket_kaniti("video", p))
        with patch.object(dv, "_rgb_kare", side_effect=[np.zeros((54, 96, 3)), np.full((54, 96, 3), 20), np.full((54, 96, 3), 40)]):
            self.assertTrue(dv._hareket_kaniti("video", p))


if __name__ == "__main__":
    unittest.main()
