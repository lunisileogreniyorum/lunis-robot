"""Açılış/kapanış kartı sahnesi ve satır bazında Q6 zaman kapısı.

İki kalıcı hata burada kilitlenir:

1. Kart arka planı ``"disko"`` sabitiydi. Mekânı kilitli konularda (ör.
   "Emniyet Kemeri") Q5b kapısı kartı reddediyor, video ilk kare çizilmeden
   duruyordu. ``kart_sahnesi`` artık konunun kilidine uyan sahneyi seçer.
2. Şarkı üretimi satır bazında gerçek kelime kanıtı aramıyordu; tek bir satır
   bile kanıtsız kalsa altyazı yazılamaz. ``_zaman_kapisi`` bunu şarkı
   üretilir üretilmez yakalar, böylece bölümün tamamı yeniden çizilmez.

Model/ffmpeg gerektirmezler; saf fonksiyonlarla sınanır.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from robot.kalite_kurallari import beat_hatalari, sahne_temaya_uygun  # noqa: E402
from robot.klip import KART_SAHNELERI, kart_sahnesi  # noqa: E402
from robot.sarki import _zaman_kapisi  # noqa: E402

KEMER = {"konu": "Emniyet Kemeri: Klik Sesi Neden Önemli?", "baslik": "Emniyet Kemeri: Klik Sesi Neden Önemli?"}
KEMER_KILIT = {"araba", "otopark", "yol", "trafik", "kavsak", "yaya", "sehir"}


def _kart(sahne, konu):
    return dict(spoken_text="", background=sahne, camera_angle="wide shot",
                safe_zone="center_80", zoom=1.0, object_keys=[])


class KartSahnesi(unittest.TestCase):
    def test_kemer_kart_sahnesi_mekan_kilidine_uyar(self):
        """Mekânı kilitli konuda kart sahnesi kilidin dışına çıkamaz."""
        secilen = kart_sahnesi(KEMER)
        self.assertIn(secilen, KEMER_KILIT)
        self.assertTrue(sahne_temaya_uygun(KEMER, secilen))
        self.assertEqual(beat_hatalari(_kart(secilen, KEMER["konu"]), KEMER), [])

    def test_eski_disko_sabiti_kapidan_gecmiyordu(self):
        """Regresyon kanıtı: sabit 'disko' mekân kilidinde reddediliyor."""
        self.assertFalse(sahne_temaya_uygun(KEMER, "disko"))
        self.assertTrue(beat_hatalari(_kart("disko", KEMER["konu"]), KEMER))

    def test_kapanis_son_sahnesi_korunur(self):
        """Kapanışta verilen son sahne uygunsa değiştirilmez."""
        self.assertEqual(kart_sahnesi(KEMER, "trafik"), "trafik")
        self.assertEqual(kart_sahnesi(KEMER, "otopark"), "otopark")

    def test_uygunsuz_son_sahne_onarilir(self):
        """Uymayan sahne (ör. gündüz temasında 'gece') yerine uygun sahne seçilir."""
        bolum = {"konu": "Renklerin Sihri"}
        secilen = kart_sahnesi(bolum, "gece")
        self.assertNotEqual(secilen, "gece")
        self.assertTrue(sahne_temaya_uygun(bolum, secilen))
        self.assertEqual(beat_hatalari(_kart(secilen, bolum["konu"]), bolum), [])

    def test_noel_temasinda_gece_sahnesi_korunur(self):
        """Gece teması olan konularda 'gece'/'disko' gibi sahneler korunur."""
        bolum = {"konu": "Yılbaşı Şarkısı"}
        self.assertEqual(kart_sahnesi(bolum, "disko"), "disko")
        self.assertTrue(sahne_temaya_uygun(bolum, "disko"))

    def test_bolum_sahneleri_kart_havuzundan_once_gelir(self):
        """Bölümün kendi sahnesi, genel kart havuzundan önce denenir."""
        bolum = dict(KEMER, sarkilar=[{"bolumler": [{"sahne": "kavsak"}]}])
        self.assertEqual(kart_sahnesi(bolum), "kavsak")

    def test_her_zaman_gecerli_sahne_doner(self):
        for konu in ("Emniyet Kemeri", "Renklerin Sihri", "Yılbaşı Şarkısı", "", "Uzay Yolculuğu"):
            secilen = kart_sahnesi({"konu": konu})
            self.assertIn(secilen, set(KART_SAHNELERI) | KEMER_KILIT | {"sinif"})
            self.assertTrue(sahne_temaya_uygun({"konu": konu}, secilen), (konu, secilen))


class ZamanKapisi(unittest.TestCase):
    def _satir(self, metin, k):
        return {"metin": metin, "bas": 0.0, "son": 2.0, "k": k}

    def test_dort_alanli_kayit_gecer(self):
        satirlar = [self._satir("Kemeri tuttun eline",
                                [["Kemeri", 0.0, 0.4, True], ["tuttun", 0.4, 0.9, True], ["eline", 0.9, 1.4, "ara"]])]
        self.assertEqual(_zaman_kapisi(satirlar), [])

    def test_uc_alanli_kayit_yakalanir(self):
        satirlar = [self._satir("Kemeri tuttun eline",
                                [["Kemeri", 0.0, 0.4], ["tuttun", 0.4, 0.9], ["eline", 0.9, 1.4]])]
        eksik = _zaman_kapisi(satirlar)
        self.assertEqual([i for i, _ in eksik], [0])
        self.assertEqual(eksik[0][1], "Kemeri tuttun eline")

    def test_tahmin_isaretli_kayit_yakalanir(self):
        satirlar = [self._satir("Çek tak klik",
                                [["Çek", 0.0, 0.4, False], ["tak", 0.4, 0.8, False], ["klik", 0.8, 1.2, False]])]
        self.assertEqual([i for i, _ in _zaman_kapisi(satirlar)], [0])

    def test_eksik_kelime_yakalanir(self):
        satirlar = [self._satir("Kemeri tuttun eline", [["Kemeri", 0.0, 0.4, True]])]
        self.assertEqual([i for i, _ in _zaman_kapisi(satirlar)], [0])

    def test_karisik_satirlarda_yalniz_bozuk_satir_doner(self):
        satirlar = [
            self._satir("birinci satır tamam", [["birinci", 0.0, 0.4, True], ["satır", 0.4, 0.8, True], ["tamam", 0.8, 1.0, True]]),
            self._satir("ikinci satır bozuk", [["ikinci", 1.0, 1.2, False], ["satır", 1.2, 1.4, False], ["bozuk", 1.4, 1.6, False]]),
        ]
        self.assertEqual([i for i, _ in _zaman_kapisi(satirlar)], [1])

    def test_bos_satirlar_sorun_cikarmaz(self):
        self.assertEqual(_zaman_kapisi([]), [])
        self.assertEqual(_zaman_kapisi(None), [])


if __name__ == "__main__":
    unittest.main()
