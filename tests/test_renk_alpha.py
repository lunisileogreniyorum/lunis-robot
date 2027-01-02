"""Skia renk/alpha sınırları için #70 render regresyon testleri."""
import unittest

import skia

from robot import cizim, oyun_gunluk
from robot.canlandir import An


class RenkAlphaRegresyonu(unittest.TestCase):
    def test_alpha_sinirlari_paint_ve_gradientlerde_gecer(self):
        """0–255 dışı alpha'lar Skia'ya taşmadan clamp edilmeli."""
        degerler = ((-20, 0), (0, 0), (12.9, 12), (255, 255), (270, 255), (999, 255))
        for deger, beklenen in degerler:
            with self.subTest(alpha=deger):
                renk = cizim.rgb("#ffd22e", deger)
                self.assertEqual(renk >> 24, beklenen)
                self.assertEqual(renk & 0xFFFFFF, 0xFFD22E)
                skia.Paint(AntiAlias=True, Color=renk)

        # Aynı yardımcı bütün renk oluşturma yollarında kullanılmalı.
        cizim.dolgu("#ffd22e", 270)
        cizim.cizgi("#ffd22e", 8, -10)
        cizim.gecis("#000000", "#ffffff", 0, 100, 300)
        cizim.isik("#000000", "#ffffff", 0, 0, 100, -10, 300)

    def test_aksamrutini_isik_adiminin_ilk_karesi_render_edilir(self):
        """#70: ns boş ve tek=1 olunca ilk karede karanlik=0, alpha=270 idi."""
        yuzey = skia.Surface(1920, 1080)
        an = An(
            yuzey.getCanvas(), 0.0, 0.0, 5.3, 0, 0,
            "a", 0.5, "lunis", [], "oyuncak", [], 1,
        )
        # Bu çağrı önceden aynı pybind11 RuntimeError'ı veriyordu.
        oyun_gunluk.aksamrutini(an)
        self.assertIsNotNone(yuzey.makeImageSnapshot())


if __name__ == "__main__":
    unittest.main()
