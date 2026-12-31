"""Yılbaşı özel bölümünün varlıkları (sahne, nesne, oyun) ve plan kapısı testleri (ağsız).

Bu testler 32-yilbasi-sarkisi bölümünün kullandığı özel parçaları kilitler:
yeni sahneler çizilebilir, yeni nesneler çizilebilir, "süsle" oyunu üç adımıyla
oynar, konu tipi kendi sahne havuzuna düşer ve plan render kapısından geçer.
"""
import json
import sys
import unittest
from pathlib import Path

import skia

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from robot import oyunlar  # noqa: E402,F401  (oyunları kaydeder)
from robot.canlandir import An  # noqa: E402
from robot.cizim import NESNELER, cizilir, dolgu, nesne  # noqa: E402
from robot.sahneler import SAHNELER, G, Y, sahne  # noqa: E402

YENI_NESNELER = ("noelbaba", "yilbasi_agaci", "kar_tanesi", "kizak", "kartopu", "yilbasi_topu")
YENI_SAHNELER = ("yilbasi", "yilbasi_gokyuzu", "noel_atolyesi", "kutlama", "karli_orman")
BOLUM = ROOT / "bolumler" / "32-yilbasi-sarkisi.json"


def _yuzey(w=G, h=Y):
    s = skia.Surface(w, h)
    return s, s.getCanvas()


class YilbasiVarliklari(unittest.TestCase):
    def test_yeni_nesneler_tanitildi_ve_ciziliyor(self):
        for ad in YENI_NESNELER:
            with self.subTest(nesne=ad):
                self.assertIn(ad, NESNELER)
                self.assertTrue(cizilir(ad))
                s, c = _yuzey(420, 420)
                c.drawPaint(dolgu("#dfefff"))
                c.save()
                c.translate(210, 210)
                c.scale(1.6, 1.6)
                nesne(c, ad, 0.0)
                c.restore()
                self.assertGreater(s.makeImageSnapshot().width(), 0)

    def test_yeni_sahneler_ciziliyor(self):
        for ad in YENI_SAHNELER:
            with self.subTest(sahne=ad):
                self.assertIn(ad, SAHNELER)
                s, c = _yuzey()
                sahne(ad).ciz(c, 2.0, 0.6)
                self.assertGreater(s.makeImageSnapshot().width(), 0)

    def test_susle_oyunu_uc_adimiyla_oynar(self):
        self.assertIn("susle", oyunlar.OYUNLAR)
        for adim in ("top", "yildiz", "hediye"):
            with self.subTest(adim=adim):
                self.assertTrue(oyunlar.adim_nesnesi("susle", adim))
                s, c = _yuzey()
                a = An(c, 4.0, 2.2, 3.4, 9, 0.8, "a", 0.7, "lunis", ["boncuk"], "yilbasi", [adim], 0)
                oyunlar.OYUNLAR["susle"][0](a)
                self.assertGreater(s.makeImageSnapshot().width(), 0)

    def test_konu_tipi_kendi_havuzuna_duser(self):
        from robot.kalite_kurallari import GUNDUZ_YASAK
        from robot.storyboard import _ayni_kavram  # noqa: F401  (import sağlığı)
        from robot.yazar import SAHNE_HAVUZ

        self.assertEqual(oyunlar.konu_tipi("Yılbaşı Şarkısı: Noel Baba ve Kardan Adam"), "yilbasi")
        havuz = SAHNE_HAVUZ["yilbasi"]
        self.assertEqual(set(havuz), set(YENI_SAHNELER))
        for ad in havuz:
            self.assertIn(ad, SAHNELER, "havuzdaki her sahne gerçekten çizilebilmeli")
            # Q5: sahne adı gündüz yasağındaki bir sözcüğü içeriyorsa gündüz temasında seçilemez.
            self.assertNotIn(ad, GUNDUZ_YASAK)

    def test_bolum_bulunur_ve_render_kapisindan_gecer(self):
        from robot.__main__ import _uretilebilir
        from robot.kalite_kurallari import on_render_kontrol
        from robot.sozler import sure_hedefi
        from robot.storyboard import storyboard_uret

        self.assertTrue(BOLUM.exists())
        bolum = json.loads(BOLUM.read_text(encoding="utf-8"))
        hedef = sure_hedefi(bolum["konu"])[0] or [124, 174]
        self.assertEqual(bolum["hedef"], hedef, "bölüm, konu metninden çıkan süre hedefini kullanmalı")
        self.assertTrue(_uretilebilir(bolum))
        storyboard_uret(bolum)
        on_render_kontrol(bolum, bolum)
        for q in bolum["sarkilar"]:
            for x in q["bolumler"]:
                self.assertIn(x["sahne"], SAHNELER)


if __name__ == "__main__":
    unittest.main()
