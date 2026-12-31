"""Ses dizileri yazılabilir olmalı: "output array is read-only" geri gelmesin.

CI'da üretim üç kez şu hatayla durdu: ``ValueError: output array is read-only``.
Neden: ``np.frombuffer`` salt-okunur dizi döndürür, hayvanses karıştırması ve
kenar yumuşatma ise sesi **yerinde** yazar. Bu testler kök nedeni kilitler.
"""
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from robot import hayvanses, hizala, montaj  # noqa: E402


def _wav_yap(yol, sure=0.3):
    subprocess.run([str(montaj.FFMPEG), "-v", "error", "-y", "-f", "lavfi",
                    "-i", f"sine=frequency=440:duration={sure}:sample_rate={montaj.HZ}",
                    "-ac", "2", "-c:a", "pcm_f32le", str(yol)], check=True)
    return yol


class SesDizileriYazilabilir(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.klasor = Path("/tmp/lunis-ses-test")
        cls.klasor.mkdir(parents=True, exist_ok=True)
        cls.wav = _wav_yap(cls.klasor / "t.wav")

    def test_montaj_wav_yazilabilir(self):
        ses = montaj._wav(self.wav)
        self.assertTrue(ses.flags.writeable, "montaj._wav salt-okunur dizi döndü")
        ses[0, 0] = 0.0                      # yerinde yazma çalışmalı

    def test_hizalama_ses_oku_yazilabilir(self):
        tek = hizala.ses_oku(self.wav, montaj.HZ)
        self.assertTrue(tek.flags.writeable, "hizala.ses_oku salt-okunur dizi döndürdü")
        cift = hizala.ses_oku(self.wav, montaj.HZ, kanal=2)
        self.assertTrue(cift.flags.writeable)

    def test_hayvanses_salt_okunur_girdiyle_calisir(self):
        # Tam olarak CI'da düşen çağrı: karıştırma sesi yerinde yazar.
        ro = np.frombuffer(np.zeros(montaj.HZ, np.float32).tobytes(), np.float32).reshape(-1, 2)
        self.assertFalse(ro.flags.writeable)
        gercek_klip = hayvanses._klip
        hayvanses._klip = lambda ad: hizala.ses_oku(self.wav, montaj.HZ).reshape(-1, 2)
        try:
            out, kullanilan = hayvanses.karistir(ro, [{"metin": "Ördek vak vak dedi", "bas": 0.05}])
        finally:
            hayvanses._klip = gercek_klip
        self.assertIn("vakvak", kullanilan)
        self.assertEqual(out.shape, ro.shape)
        self.assertTrue(np.isfinite(out).all())


if __name__ == "__main__":
    unittest.main()
