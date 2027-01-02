"""Sürümlü gelecek-video kuralları için ağsız regresyon testleri."""
import unittest

from robot import sfx
from robot.kalite_kurallari import soru_zamanlama_kontrolu
from robot.sozler import kanonik_plan, text_sanitizer
from robot.video_kurallari import (
    karakter_ad_hatalari,
    gelecek_kurallari_istendi,
    ilk_kanca_hatalari,
    sahne_tekrar_hatalari,
    sahne_tekrar_ihlali,
    sfx_anahtar_kelimesi,
    sfx_zaman_hatalari,
)


def _beat(background="park", obj="lunis", locked=False, **extra):
    bt = {
        "background": background,
        "overlay_obj": obj,
        "semantic_locked": locked,
        "spoken_text": "Elma",
    }
    bt.update(extra)
    return bt


def _ses_satiri(metin="Luniş zıpla!", bas=1.5, *, song=0, section=0, line=0):
    words = metin.split()
    return {
        "metin": metin,
        "spoken_text": metin,
        "bas": bas,
        "son": bas + 0.8,
        "sarki": song,
        "bolum": section,
        "satir": line,
        "k": [[word, round(bas + i * 0.2, 3), round(bas + (i + 1) * 0.2, 3), True]
              for i, word in enumerate(words)],
    }


class HookRules(unittest.TestCase):
    def test_real_anons_hook_is_checked_in_video_time(self):
        metin = "Luniş uyandı! Bugün neler yapacak?"
        bolum = {"kanca": metin}
        anons = _ses_satiri(metin, bas=2.1, song=-1)
        anons.update(anons=True, video_bas=2.1)
        later = _ses_satiri("Sonraki şarkı", bas=20.0)
        self.assertEqual(ilk_kanca_hatalari(bolum, [later, anons]), [])
        anons["bas"] = anons["video_bas"] = 3.2
        self.assertTrue(ilk_kanca_hatalari(bolum, [later, anons]))

    def test_anons_question_is_not_a_sung_interactive_question(self):
        row = _ses_satiri("Luniş uyandı! Bugün neler yapacak?", bas=2.1, song=-1)
        row["anons"] = True
        self.assertEqual(soru_zamanlama_kontrolu([row], sure=10.0), [])


class VersionedPlanRules(unittest.TestCase):
    def test_nested_flag_upgrades_whole_saved_plan(self):
        self.assertFalse(gelecek_kurallari_istendi({"sarkilar": []}))
        self.assertTrue(gelecek_kurallari_istendi({
            "sarkilar": [{"bolumler": [{"gelecek_kurallari": True}]}],
        }))


    def test_partial_flag_upgrades_canonical_plan_for_every_section(self):
        q = {
            "bas": "lunis", "ekip": [],
            "bolumler": [
                {"tur": "kita", "sahne": "park", "satirlar": ["Luniş zıpla!"], "oyunlar": [""]},
                {"tur": "kita", "sahne": "park", "satirlar": ["Luniş alkış!"], "oyunlar": [""]},
            ],
        }
        b = {"kimlik": "x", "baslik": "x", "konu": "x", "sarkilar": [q], "nesneler": {}}
        q["bolumler"][0]["gelecek_kurallari"] = True
        self.assertTrue(gelecek_kurallari_istendi(b))
        plan = kanonik_plan(b, q)
        self.assertEqual([x["action_key"] for x in plan[0] + plan[1]], ["jump", "clap"])

        q["bolumler"][0].pop("gelecek_kurallari")
        legacy = kanonik_plan(b, q)
        self.assertFalse(any(x and x.get("action_key") for x in legacy[0] + legacy[1]))


class SceneRepeatRules(unittest.TestCase):
    def test_locked_beat_is_exempt_and_breaks_repeat_run(self):
        beats = [
            _beat(), _beat(), _beat(locked=True), _beat(), _beat(),
        ]
        self.assertEqual(sahne_tekrar_hatalari(beats, max_repeat=2, max_total=None), [])
        self.assertFalse(sahne_tekrar_ihlali(beats[:2], _beat(locked=True)))

    def test_unlocked_beats_still_hit_repeat_and_total_limits(self):
        repeat = [_beat(), _beat(), _beat()]
        self.assertTrue(any("max_scene_repeat" in e for e in
                            sahne_tekrar_hatalari(repeat, max_repeat=2, max_total=None)))
        total = [_beat(), _beat("bahce"), _beat(), _beat("bahce"), _beat(), _beat()]
        self.assertTrue(any("max_scene_total" in e for e in
                            sahne_tekrar_hatalari(total, max_repeat=None, max_total=3)))

    def test_locked_beats_do_not_consume_total_budget(self):
        beats = [_beat(), _beat(locked=True), _beat(), _beat()]
        self.assertEqual(sahne_tekrar_hatalari(beats, max_repeat=None, max_total=3), [])


class CharacterAndSanitizerRules(unittest.TestCase):
    def test_syllabic_character_names_keep_their_boundaries(self):
        self.assertEqual(karakter_ad_hatalari("Tonton", "Ton ton"), [])
        self.assertTrue(karakter_ad_hatalari("Tonton", "Tonton"))
        self.assertEqual(karakter_ad_hatalari("Zıpzıp", "Zıp zıp"), [])
        self.assertTrue(karakter_ad_hatalari("Zıpzıp", "Zip zip"))
        self.assertEqual(karakter_ad_hatalari("Luniş", "Lunish"), [])

    def test_sanitizer_does_not_flatten_known_syllables(self):
        self.assertEqual(text_sanitizer("Ton ton ve ve Vak vak"), "Ton ton ve Vak vak")
        self.assertEqual(text_sanitizer("Zıp zıp"), "Zıp zıp")
        self.assertEqual(text_sanitizer("nereyeye"), "nereye")


class TimedSfxRules(unittest.TestCase):
    def _beat(self, **extra):
        bt = {
            "gelecek_kurallari": True,
            "spoken_text": "Luniş zıpla!",
            "sfx": "boing",
            "sfx_kelime": "zıpla",
            "sfx_kelime_bas": 1.7,
            "bas": 1.5,
            "son": 2.3,
            "sarki": 0,
            "bolum": 0,
            "satir": 0,
        }
        bt.update(extra)
        return bt

    def test_exact_word_timestamp_is_required(self):
        satir = _ses_satiri()
        self.assertEqual(sfx_zaman_hatalari([self._beat()], [satir]), [])
        self.assertTrue(sfx_zaman_hatalari([self._beat(sfx_kelime_bas=1.9)], [satir]))
        satir["k"][1][3] = "ara"
        self.assertTrue(sfx_zaman_hatalari([self._beat()], [satir]))

    def test_shifted_sfx_event_cannot_hide_behind_beat_metadata(self):
        bt = self._beat()
        bt["sfx_olay"] = {
            "bas": 1.9, "kelime_bas": 1.9, "kelime_son": 2.1,
            "kelime": "zıpla", "tam_zamanli": True,
        }
        self.assertTrue(any("SFX olay" in e for e in
                            sfx_zaman_hatalari([bt], [_ses_satiri()])))

    def test_song_and_line_indices_select_the_audio_row(self):
        wrong = _ses_satiri("Başka bir söz", song=0, line=0)
        right = _ses_satiri(song=1, line=0)
        bt = self._beat(sarki=1, sfx_kelime_bas=1.7)
        self.assertEqual(sfx_zaman_hatalari([bt], [wrong, right]), [])

    def test_partial_beat_flag_checks_the_whole_plan(self):
        first = self._beat()
        second = self._beat(gelecek_kurallari=False, satir=1, bas=3.0, son=3.8,
                            sfx_olay_bas=3.4)
        for key in ("sfx_kelime", "sfx_kelime_bas", "sfx_kelime_son"):
            second.pop(key, None)
        rows = [_ses_satiri(), _ses_satiri(bas=3.0, line=1)]
        errors = sfx_zaman_hatalari([first, second], rows)
        self.assertTrue(any("beat 1" in e for e in errors), errors)

    def test_mixer_uses_recorded_line_index(self):
        q = {"bolumler": [{"beatler": [
            {"sfx": "pop", "spoken_text": "Elma"},
            {"sfx": "boing", "spoken_text": "Luniş zıpla!"},
        ]}]}
        rows = [{"bolum": 0, "satir": 1, "metin": "Luniş zıpla!", "bas": 1.5}]
        events = sfx.beat_olaylari(q, rows)
        self.assertEqual(events[0][1], "boing")

    def test_mixer_partial_flag_upgrades_all_beats(self):
        q = {"bolumler": [{"beatler": [
            {"gelecek_kurallari": True, "sfx": "boing", "sfx_olay": {
                "efekt": "boing", "tam_zamanli": True, "sarki_ici_bas": 1.7}},
            {"sfx": "pop", "sfx_olay": {
                "efekt": "pop", "tam_zamanli": True, "sarki_ici_bas": 3.2}},
        ]}]}
        rows = [
            {"bolum": 0, "satir": 0, "metin": "Luniş zıpla!", "bas": 1.5},
            {"bolum": 0, "satir": 1, "metin": "Elma", "bas": 3.0},
        ]
        events = sfx.beat_olaylari(q, rows)
        self.assertEqual(events[1][0], 3.2)

    def test_action_keyword_is_stable(self):
        self.assertEqual(sfx_anahtar_kelimesi("Luniş zıpla!", "boing"), "zıpla")
        self.assertEqual(sfx_anahtar_kelimesi("Luniş alkış!", "applause"), "alkış")


if __name__ == "__main__":
    unittest.main()
