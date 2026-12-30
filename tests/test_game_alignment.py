"""Söz, storyboard beat ve render oyun planı arasındaki regresyon testleri."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from robot import oyunlar  # noqa: E402
from robot.canlandir import An  # noqa: E402
from robot.klip import Klip  # noqa: E402
from robot.oyun_gunluk import _giy_nesnesi, mevsimler  # noqa: E402
from robot.sahneler import G, Y  # noqa: E402
from robot.sozler import (_nesne_bulucu, kanonik_oyunlar, nesne_adi,  # noqa: E402
                          oyun_metni)
from robot.storyboard import storyboard_uret  # noqa: E402


def mevsim_bolum():
    return {
        "kimlik": "test-mevsim",
        "baslik": "Dört Mevsim",
        "konu": "Dört Mevsim",
        "hedef": [120, 180],
        "nesneler": {"yaprak": "🍂", "sapka": "👒"},
        "kapak_nesneler": ["semsiye", "agac"],
        "sarkilar": [{
            "ad": "Mevsim testi", "bas": "lunis", "ekip": ["boncuk"],
            "bpm": 120, "sure": 40,
            "bolumler": [{
                "tur": "bolum", "sahne": "bahce",
                "satirlar": [
                    "Güneşte şapka takalım",
                    "Karda montu giyelim",
                    "Yazın güneş parıl parıldar",
                    "Hazırlandı neşeyle Luniş",
                ],
                "oyunlar": ["giy:sapka", "", "", "dans"],
            }],
        }],
    }


def zamanli_satirlar(q):
    out, t = [], 1.0
    for bi, x in enumerate(q["bolumler"]):
        for metin in x["satirlar"]:
            kel = metin.split()
            k = [[w, round(t + j * .15, 2), round(t + (j + 1) * .15, 2), True]
                 for j, w in enumerate(kel)]
            out.append(dict(metin=metin, spoken_text=metin, bolum=bi,
                            bas=round(t, 2), son=round(t + len(kel) * .15 + .2, 2), k=k))
            t += 2.5
    return out


class GameAlignmentTests(unittest.TestCase):
    def test_storyboard_beat_and_clip_use_same_structured_plan(self):
        b = mevsim_bolum()
        q = b["sarkilar"][0]
        storyboard_uret(b)
        satirlar = zamanli_satirlar(q)
        klip = Klip(q, satirlar, [i * .5 for i in range(200)], 40.0, "#fff",
                    b["nesneler"], [nesne_adi(b, n) for n in b["kapak_nesneler"]],
                    varyant=123, konu="test-mevsim Dört Mevsim")

        for i, s in enumerate(satirlar):
            bi, li = s["bolum"], i
            bt = q["bolumler"][bi]["beatler"][li]
            olaylar = [o for o in klip.oyun
                       if o[2].get("bolum") == bi and o[2].get("satir") == li]
            with self.subTest(satir=s["metin"]):
                if bt["oyun_adi"]:
                    self.assertEqual(len(olaylar), 1)
                    self.assertEqual(olaylar[0][2]["ad"], bt["oyun_adi"])
                    self.assertEqual(olaylar[0][2]["ns"], bt["oyun_nesneleri"])
                else:
                    self.assertEqual(olaylar, [])

        # Emoji-only kıyafet, ilk nesne güneş olsa bile doğru seçilir.
        self.assertEqual(q["bolumler"][0]["beatler"][0]["oyun_nesneleri"], ["gunes", "👒"])
        self.assertEqual(q["bolumler"][0]["beatler"][1]["oyun_nesneleri"], ["🧥"])
        self.assertEqual(q["bolumler"][0]["beatler"][2]["oyun_nesneleri"], ["yaz", "gunes"])
        self.assertEqual(q["bolumler"][0]["beatler"][3]["oyun"], "dans")

    def test_game_text_roundtrip_and_empty_dans_are_stable(self):
        b = mevsim_bolum()
        q = b["sarkilar"][0]
        storyboard_uret(b)
        bul = _nesne_bulucu(b)
        for x in q["bolumler"]:
            for metin, metin_oyun, plan in zip(x["satirlar"], x["oyunlar_kanonik"], x["oyun_plan"]):
                if not plan:
                    continue
                with self.subTest(satir=metin):
                    ad, ns = oyunlar.coz(metin_oyun, bul)
                    self.assertEqual(ad, plan["ad"])
                    self.assertEqual(ns, plan["ns"])

        self.assertEqual(oyun_metni(None, b, ""), "")
        self.assertEqual(oyun_metni(None, b, "dans"), "dans")
        self.assertEqual(oyunlar.coz("", bul), (None, []))
        self.assertEqual(oyunlar.coz("dans", bul), ("dans", []))
        # Alt çizgili oyun adı ve sayısal/adım suffix'leri de kaybolmamalı.
        self.assertEqual(oyunlar.coz("el_yikama:kopurt", bul), ("el_yikama", ["kopurt"]))
        self.assertEqual(oyunlar.coz("sayilar:5", bul), ("sayilar", ["5"]))
        self.assertEqual(oyunlar.coz("renkkaristir:yesil", bul), ("renkkaristir", ["yesil"]))

    def test_non_clothing_giy_hint_is_normalized(self):
        b = mevsim_bolum()
        x = b["sarkilar"][0]["bolumler"][0]
        x["satirlar"] = ["Renkli şemsiyeyi açalım"]
        x["oyunlar"] = ["giy:semsiye"]
        storyboard_uret(b)
        bt = x["beatler"][0]
        self.assertEqual(bt["oyun_adi"], "yagis")
        self.assertEqual(bt["oyun_nesneleri"][0], "semsiye")

    def test_storyboard_is_idempotent_and_preserves_author_hints(self):
        b = mevsim_bolum()
        q = b["sarkilar"][0]
        ham = copy.deepcopy([x.get("oyunlar") for x in q["bolumler"]])
        storyboard_uret(b)
        ilk = copy.deepcopy([(x.get("oyunlar_kanonik"), x.get("oyun_plan"), x.get("beatler"))
                             for x in q["bolumler"]])
        storyboard_uret(b)
        ikinci = [(x.get("oyunlar_kanonik"), x.get("oyun_plan"), x.get("beatler"))
                  for x in q["bolumler"]]
        self.assertEqual(ham, [x.get("oyunlar") for x in q["bolumler"]])
        self.assertEqual(ilk, ikinci)

    def test_giy_and_mevsimler_use_the_planned_object(self):
        class A:
            pass

        a = A()
        a.n, a.ns = "gunes", ["gunes", "👒"]
        self.assertEqual(_giy_nesnesi(a), "👒")
        a.n, a.ns = "gunes", ["gunes", "sapka"]
        self.assertEqual(_giy_nesnesi(a), "👒")

        import skia
        surface = skia.Surface(G, Y)
        a = An(surface.getCanvas(), 1.0, 1.0, 2.0, 1, 1.0, "kapali", 0.0,
               "lunis", [], "bahce", ["yaz", "gunes"], 0)
        with patch("robot.oyun_gunluk.koy") as koy:
            mevsimler(a)
        self.assertTrue(any(call.args[1] == "gunes" for call in koy.call_args_list),
                        koy.call_args_list)


if __name__ == "__main__":
    unittest.main()
