"""Render kalite ayarları: süper örnekleme, kare hızı, kodlayıcı ve filtre.

Bu testler ``robot/video_kalite.py`` sözleşmesini kilitler. Amaç: kalite
ayarları sessizce bozulmasın (yanlış yüzey boyu = 2× zoom, yanlış fps = bozuk
zamanlama, eksik deband = geri dönüş fark edilmesin).
"""
import unittest

from robot import klip, video_kalite as vk
from robot.sahneler import G, Y


class VideoKalite(unittest.TestCase):
    def test_yuzey_super_orneklemeli(self):
        self.assertEqual(vk.yuzey_boyu(), (G * vk.SSAA, Y * vk.SSAA))
        self.assertIsInstance(vk.yuzey_boyu()[0], int)
        self.assertEqual(vk.yuzey_boyu(), (3840, 2160))       # varsayılan 2× örnekleme

    def test_cikis_fps_ve_kare_sayisi(self):
        self.assertEqual(vk.cikis_fps(), vk.TABAN_FPS * vk.HIZ)
        self.assertEqual(vk.cikis_fps(), 50)
        self.assertEqual(vk.kare_sayisi(168), 168 * vk.cikis_fps())

    def test_zaman_ve_kare_sayisi_tutarli(self):
        """Kare ↔ saniye dönüşümü kendi kendinin tersi olmalı (zamanlama kaymasın)."""
        for sure in (0.0, 1.0, 12.5, 168.0):
            self.assertAlmostEqual(vk.zaman(vk.kare_sayisi(sure)), sure, places=6)

    def test_klip_fps_tek_kaynaktan(self):
        """klip.FPS ile çıkış fps'i ayrışırsa ses/görüntü zamanlaması kayar."""
        self.assertEqual(klip.FPS, vk.cikis_fps())

    def test_filtre_1080p_lanczos_bt709_deband(self):
        f = vk.filtre()
        self.assertIn(f"scale={G}:{Y}:flags=lanczos", f)
        self.assertIn("out_color_matrix=bt709", f)
        self.assertIn("out_range=tv", f)
        self.assertIn("deband=", f)
        self.assertNotIn("3840", f)                            # çıkış 1080p kalmalı

    def test_filtre_deband_kapatilabilir(self):
        eski = vk.DEBAND
        try:
            vk.DEBAND = False
            self.assertNotIn("deband", vk.filtre())
            self.assertIn("flags=lanczos", vk.filtre())
        finally:
            vk.DEBAND = eski

    def test_komut_ffmpeg_beklentileri(self):
        k = vk.komut("/tmp/cikti.mp4")
        metin = " ".join(k)
        self.assertIn(f"-s {G * vk.SSAA}x{Y * vk.SSAA}", metin)
        self.assertIn(f"-r {vk.cikis_fps()}", metin)
        self.assertIn("-c:v libx264", metin)
        self.assertIn(f"-crf {vk.CRF}", metin)
        self.assertIn(f"-preset {vk.PRESET}", metin)
        self.assertIn("-tune animation", metin)
        self.assertIn("-pix_fmt yuv420p", metin)
        self.assertIn(f"-g {vk.cikis_fps() * 2}", metin)
        self.assertEqual(k[-1], "/tmp/cikti.mp4")
        self.assertLessEqual(vk.CRF, 18)                        # eski 19'dan daha iyi olmalı

    def test_komut_piksel_bicimi_verilebilir(self):
        self.assertIn("bgra", vk.komut("/tmp/a.mp4", "bgra"))
        self.assertIn("rgba", vk.komut("/tmp/a.mp4", "rgba"))

    def test_super_ornekleme_kapatilinca_eski_davranis(self):
        """Geri alma yolu: SSAA=1, HIZ=1 → 1920x1080 / 25 fps (eski çıktı)."""
        eski = (vk.SSAA, vk.HIZ)
        try:
            vk.SSAA, vk.HIZ = 1, 1
            self.assertEqual(vk.yuzey_boyu(), (G, Y))
            self.assertEqual(vk.cikis_fps(), vk.TABAN_FPS)
            self.assertIn(f"-s {G}x{Y}", " ".join(vk.komut("/tmp/a.mp4")))
        finally:
            vk.SSAA, vk.HIZ = eski


if __name__ == "__main__":
    unittest.main()
