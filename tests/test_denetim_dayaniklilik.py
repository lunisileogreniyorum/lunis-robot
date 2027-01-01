"""Otomatik denetim (QA) dayanıklılığı: çökme yerine görünür hata satırı.

Koşu #69'da üretim videosu çıktığı hâlde üç denemede de QA
``AttributeError: 'str' object has no attribute 'get'`` ile düştü ve raporda
**tek satır** göründü: ``denetim hatası``. O ana kadar tamamlanan denetimler
kaybolduğu için hangi denetimde durduğu anlaşılamıyordu. Bu testler şunları
kilitler:

* denetim satırları paylaşılan listede birikir → hata olsa da kısmi rapor kalır,
* storyboard/ses satırı listesinde sözlük olmayan kayıt QA'yı düşürmez,
* hata durumunda tip adı özette görünür ve tam iz dosyaya yazılır,
* hata durumunda ``qa_ok=false`` yazılır (şüphede yükleme onaya kalır).
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import robot.denetle_video as dv  # noqa: E402


class VeriSekli(unittest.TestCase):
    def test_dict_liste_karisik_girdi(self):
        self.assertEqual(dv._dict_liste([{"a": 1}, "metin", 5, None]), [{"a": 1}])
        self.assertEqual(dv._dict_liste({"a": 1}), [{"a": 1}])
        self.assertEqual(dv._dict_liste(None), [])
        self.assertEqual(dv._dict_liste("metin"), [])

    def test_atilanlar_sayisi(self):
        self.assertEqual(dv._atilanlar([{"a": 1}, "x", 3]), 2)
        self.assertEqual(dv._atilanlar({"a": 1}), 0)
        self.assertEqual(dv._atilanlar(None), 0)
        self.assertEqual(dv._atilanlar("metin"), 1)


class DenetimCokmedenRaporVerir(unittest.TestCase):
    def setUp(self):
        self.kl = Path(tempfile.mkdtemp())
        self._eski = dv.CALISMA
        dv.CALISMA = self.kl

    def tearDown(self):
        dv.CALISMA = self._eski

    def test_son_json_yoksa_tek_satir(self):
        satirlar = dv.denetle()
        self.assertEqual(len(satirlar), 1)
        self.assertEqual(satirlar[0][1], "son.json")
        self.assertFalse(satirlar[0][0])

    def test_son_json_sozluk_degilse_cokmez(self):
        (self.kl / "son.json").write_text(json.dumps(["a", "b"]), encoding="utf-8")
        satirlar = dv.denetle()
        self.assertEqual(satirlar[0][1], "son.json")
        self.assertIn("list", satirlar[0][2])

    def test_storyboard_icinde_metin_olursa_cokmez(self):
        """Eski/bozuk son.json'da liste içi metin kayıtları QA'yı düşürmemeli."""
        (self.kl / "son.json").write_text(json.dumps({
            "kimlik": "yok-boyle-plan", "video": str(self.kl / "yok.mp4"),
            "storyboard": ["metin", {"spoken_text": "", "bas": 0, "son": 3}],
            "ses_satirlar": ["metin"],
            "puanlar": [0.9],
        }), encoding="utf-8")
        satirlar = dv.denetle()
        adlar = [ad for _, ad, _ in satirlar]
        self.assertIn("veri şekli", adlar)
        sekil = [bilgi for _, ad, bilgi in satirlar if ad == "veri şekli"][0]
        self.assertIn("sözlük değil", sekil)
        self.assertIn("video dosyası", adlar)

    def test_denetim_hatasi_kismi_raporu_korur(self):
        """Bir denetim patlarsa önceki satırlar raporda kalır, tip adı görünür."""
        eski = dv.denetle

        def patlayan(satirlar=None):
            satirlar = [] if satirlar is None else satirlar
            satirlar.append((True, "önceki denetim", "tamam"))
            raise AttributeError("'str' object has no attribute 'get'")

        dv.denetle = patlayan
        ozet_dosya = self.kl / "ozet.md"
        cikti_dosya = self.kl / "cikti.txt"
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                import os
                eski_env = {k: os.environ.get(k) for k in ("GITHUB_STEP_SUMMARY", "GITHUB_OUTPUT")}
                os.environ["GITHUB_STEP_SUMMARY"] = str(ozet_dosya)
                os.environ["GITHUB_OUTPUT"] = str(cikti_dosya)
                try:
                    ok = dv.calistir()
                finally:
                    for k, v in eski_env.items():
                        if v is None:
                            os.environ.pop(k, None)
                        else:
                            os.environ[k] = v
        finally:
            dv.denetle = eski

        self.assertFalse(ok)
        ozet = ozet_dosya.read_text(encoding="utf-8")
        self.assertIn("önceki denetim", ozet)                    # kısmi rapor korundu
        self.assertIn("denetim hatası (AttributeError)", ozet)   # tip adı görünür
        self.assertIn("'str' object has no attribute 'get'", ozet)
        self.assertIn("qa_ok=false", cikti_dosya.read_text(encoding="utf-8"))
        self.assertIn("AttributeError", (self.kl / "denetim-hatasi.txt").read_text(encoding="utf-8"))


class SahneBloguSonrasiRapor(unittest.TestCase):
    """Regresyon: beat bazlı sahne çeşitliliği bloğu ``bilgi`` adını gölgeliyordu.

    Koşu #69'da üç denemede de QA ``AttributeError: 'str' object has no attribute
    'get'`` ile düştü: sahne çeşitliliği bloğu son.json sözlüğünün ``bilgi``
    adını bilgi METNİ ile değiştiriyor, hemen ardından gelen kapak denetimi
    sözlük sanıp ``.get`` çağırıyordu. Video/ses gerekmeden, ffmpeg ölçümleri
    taklit edilerek sınanır.
    """

    def setUp(self):
        self.kl = Path(tempfile.mkdtemp())
        self._eski_calisma = dv.CALISMA
        self._eski_kok = dv.KOK
        self._eski = (dv._sure_cozunurluk, dv._kare, dv._renk_kare, dv._sessizlikler)
        dv.CALISMA = self.kl
        dv.KOK = self.kl
        video = self.kl / "video.mp4"
        video.write_bytes(b"x")
        kapak = self.kl / "kapak.jpg"
        kapak.write_bytes(b"x")
        (self.kl / "son.json").write_text(json.dumps({
            "kimlik": "test-bolum", "video": str(video), "kapak": str(kapak), "sure": 168,
            "puanlar": [0.9, 0.92],
            "storyboard": [{"spoken_text": f"satır {i}", "bas": i * 4.0, "son": i * 4.0 + 3.0,
                            "background": "park", "oyun": "", "popup_label": ""} for i in range(8)],
            "ses_satirlar": [],
        }), encoding="utf-8")
        dv._sure_cozunurluk = lambda *_: (168.0, (1920, 1080), True)
        dv._kare = lambda *a, **k: (100.0, 40.0)
        # Her beat farklı renk: sahne çeşitliliği kapısı geçsin.
        dv._renk_kare = lambda video, t, *a, **k: [float(t % 60), 10.0, 20.0]
        dv._sessizlikler = lambda *_: []

    def tearDown(self):
        dv.CALISMA, dv.KOK = self._eski_calisma, self._eski_kok
        dv._sure_cozunurluk, dv._kare, dv._renk_kare, dv._sessizlikler = self._eski

    def test_beat_sahne_blogu_kapak_denetimini_dusurmez(self):
        satirlar = dv.denetle()
        adlar = [ad for _, ad, _ in satirlar]
        self.assertIn("sahne çeşitliliği", adlar)          # ilk (beat) dal çalıştı
        self.assertIn("kapak dosyası", adlar)              # sonrası da çalıştı
        self.assertNotIn("veri şekli", adlar)              # veri şekli temiz

    def test_ozet_ve_cikti_dosyalari_yazilir(self):
        """Çökme olmadığında özet tablosu ve qa_ok çıktısı normal yazılır."""
        ozet = self.kl / "ozet.md"
        cikti = self.kl / "cikti.txt"
        import os
        eski_env = {k: os.environ.get(k) for k in ("GITHUB_STEP_SUMMARY", "GITHUB_OUTPUT")}
        os.environ["GITHUB_STEP_SUMMARY"] = str(ozet)
        os.environ["GITHUB_OUTPUT"] = str(cikti)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                dv.calistir()
        finally:
            for k, v in eski_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        metin = ozet.read_text(encoding="utf-8")
        self.assertIn("kapak dosyası", metin)
        self.assertNotIn("denetim hatası", metin)
        cikti_metni = cikti.read_text(encoding="utf-8")
        self.assertRegex(cikti_metni, r"qa_ok=(true|false)\n")


if __name__ == "__main__":
    unittest.main()
