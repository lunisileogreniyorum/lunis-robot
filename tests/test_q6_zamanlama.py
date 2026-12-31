"""Q6 word-level zaman damgası: normalizasyon, ara zamanlama ve kapsam eşiği.

Bu testler Whisper modeli gerektirmez; hizalama ve altyazı kapıları saf
fonksiyonlarla sınanır.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from robot.altyazi import altyazi_blokleri, kelime_timestamp_gecerli, srt_metni  # noqa: E402
from robot.hizala import KAPSAM_ESIK, _kanon, hizala, kapsam  # noqa: E402
from robot.kalite_kurallari import altyazi_kontrolu  # noqa: E402


def _sarki(*satirlar):
    return dict(bolumler=[dict(tur="kita", satirlar=list(satirlar))])


class Q6Normalizasyon(unittest.TestCase):
    def test_noktalama_buyuk_harf_uzatma_eslesir(self):
        self.assertEqual(_kanon("Noel"), _kanon("Noel,"))
        self.assertEqual(_kanon("Baba'nın"), _kanon("babanın"))
        self.assertEqual(_kanon("IŞIK"), _kanon("ışık"))
        self.assertEqual(_kanon("İyi"), _kanon("iyi"))
        self.assertEqual(_kanon("Mutluuu"), _kanon("mutlu"))
        self.assertEqual(_kanon("yıl-başı"), _kanon("yılbaşı"))
        self.assertEqual(_kanon("..."), "")


class Q6AraZamanlama(unittest.TestCase):
    def test_duyulmayan_kelime_komsular_arasina_yerlesir(self):
        sarki = _sarki("Mutlu yıllar sana hepimize")
        duyulan = [("Mutlu", 0.0, 0.5), ("yıllar", 0.55, 1.0), ("hepimize", 1.6, 2.4)]
        puan, bulunan, satirlar = hizala(sarki, duyulan, 3.0)
        kel = {k[0]: k for k in satirlar[0]["k"]}
        self.assertIs(kel["Mutlu"][3], True)
        self.assertIs(kel["yıllar"][3], True)
        self.assertIs(kel["hepimize"][3], True)
        self.assertEqual(kel["sana"][3], "ara")
        # Ara değer iki gerçek komşunun arasında ve sıralı olmalı.
        self.assertGreaterEqual(kel["sana"][1], kel["yıllar"][2] - 1e-6)
        self.assertLessEqual(kel["sana"][2], kel["hepimize"][1] + 1e-6)
        self.assertLess(kel["sana"][1], kel["sana"][2])
        self.assertGreater(puan, 0.5)
        self.assertEqual(satirlar[0]["timestamp_kaynagi"], "whisper_word+aralik")
        self.assertAlmostEqual(kapsam(satirlar), 1.0, places=6)

    def test_satir_sonu_kelime_onceki_gercek_sinira_yaslanir(self):
        # Satırın bir gerçek kelimesi var; duyulmayan son kelime "ara" olur.
        sarki = _sarki("Mutlu yıllar hepimize")
        duyulan = [("Mutlu", 0.0, 0.5), ("yıllar", 0.55, 1.0)]
        _, _, satirlar = hizala(sarki, duyulan, 3.0)
        k = satirlar[0]["k"][-1]
        self.assertEqual(k[3], "ara")
        self.assertTrue(kelime_timestamp_gecerli(satirlar[0]))
        self.assertAlmostEqual(kapsam(satirlar), 1.0, places=6)

    def test_hic_duyulmayan_satir_tahmin_kalir(self):
        # İkinci satırın hiçbir kelimesi duyulmadı → altyazı uydurulmaz.
        sarki = _sarki("Mutlu yıllar", "Kardan adam yapalım")
        duyulan = [("Mutlu", 0.0, 0.5), ("yıllar", 0.55, 1.0)]
        _, _, satirlar = hizala(sarki, duyulan, 3.0)
        ikinci = satirlar[1]
        self.assertEqual(ikinci["timestamp_kaynagi"], "tahmin")
        self.assertFalse(kelime_timestamp_gecerli(ikinci))
        self.assertLess(kapsam(satirlar), KAPSAM_ESIK)

    def test_kapsam_esigi_yuzde_yetmis(self):
        self.assertAlmostEqual(KAPSAM_ESIK, 0.70, places=6)
        kelimeler = [["a", 0.0, 0.2, True], ["b", 0.2, 0.4, "ara"], ["c", 0.4, 0.6, False], ["d", 0.6, 0.8, True]]
        satir = dict(metin="a b c d", bas=0.0, son=0.8, k=kelimeler, timestamp_kaynagi="tahmin")
        self.assertAlmostEqual(kapsam([satir]), 0.75, places=6)
        self.assertFalse(kelime_timestamp_gecerli(satir))
        self.assertTrue(any(x.startswith("Q6") for x in altyazi_kontrolu([satir])))


class Q6AltyaziKapisi(unittest.TestCase):
    def _satir(self, isaretler, metin="Mutlu yıllar hepimize"):
        kelimeler = metin.split()
        t, k = 0.0, []
        for w, isaret in zip(kelimeler, isaretler):
            k.append([w, round(t, 2), round(t + 0.4, 2), isaret])
            t += 0.45
        return dict(metin=metin, bas=0.0, son=round(t, 2), k=k,
                    timestamp_kaynagi="whisper_word" if all(i is True for i in isaretler) else "whisper_word+aralik")

    def test_ara_isaretli_satir_altyaziya_yazilir(self):
        satir = self._satir([True, "ara", True])
        self.assertTrue(kelime_timestamp_gecerli(satir))
        bloklar = altyazi_blokleri(satir)
        self.assertEqual(" ".join(b[2] for b in bloklar), satir["metin"])
        self.assertEqual(altyazi_kontrolu([satir]), [])
        srt = srt_metni([dict(satirlar=[satir])], [0.0])
        self.assertIn("Mutlu yıllar hepimize", srt)

    def test_uc_alanli_ve_tahmin_kayit_reddedilir(self):
        uc = dict(metin="Mutlu yıllar hepimize", bas=0.0, son=1.0,
                  k=[["Mutlu", 0.0, 0.3], ["yıllar", 0.3, 0.6], ["hepimize", 0.6, 1.0]],
                  timestamp_kaynagi="whisper_word")
        self.assertFalse(kelime_timestamp_gecerli(uc))
        tahmin = self._satir([True, "ara", True])
        tahmin["timestamp_kaynagi"] = "tahmin"
        self.assertFalse(kelime_timestamp_gecerli(tahmin))
        self.assertTrue(altyazi_kontrolu([uc]))

    def test_komsusuz_tahmin_reddedilir(self):
        satir = self._satir([True, False, True])
        satir["timestamp_kaynagi"] = "whisper_word+aralik"
        self.assertFalse(kelime_timestamp_gecerli(satir))
        self.assertTrue(any("Q6" in x for x in altyazi_kontrolu([satir])))


if __name__ == "__main__":
    unittest.main()
