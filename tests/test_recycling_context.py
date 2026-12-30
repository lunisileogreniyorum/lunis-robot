"""Geri dönüşüm bağlamı ve popup kurallarının regresyon testleri (ağsız).

Bu testler iki davranışı kilitler:

1. Nötr geri dönüşüm beat'i hata değildir. Geri dönüşüm konulu bir bölümde her
   satır geri dönüşüm oyununu oynar; satır atık adı vermiyorsa render tarafı
   (``oyun_gunluk.geridonusumyap``) rastgele atık seçmez, üç atığı/üç kutuyu
   nötr çizer. Kalite kapısı bu yüzden "belirsiz" diye üretimi durdurmaz.
2. Gerçek çelişki hâlâ durdurur: metin bir atık söylerken açık oyun kaydı başka
   bir atık istiyorsa (ör. ``Plastik şişe`` + ``geridonusumyap:kagit``) Q2 hatası
   verilir ve render kapısı kapanır.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from robot.kalite_kurallari import kavram_bagla  # noqa: E402
from robot.storyboard import _ayni_kavram, _popup_sec  # noqa: E402


class RecyclingContextTests(unittest.TestCase):
    def test_neutral_recycling_beat_is_not_an_error(self):
        """Atık adı vermeyen satır nötr kalır (rastgele atık seçilmez)."""
        for satir in ("Çimenlerin arasında", "Boynu bükük üzülüyor", "Kutular dolsun boy boy"):
            with self.subTest(satir=satir):
                bag = kavram_bagla(satir, "geridonusumyap", "")
                self.assertFalse(bag, bag)              # boş kayıt: bağ yok, hata yok
                self.assertNotIn("error", bag or {})

    def test_multi_waste_summary_line_is_neutral(self):
        """İki atığı birlikte anan özet satırda tek atık uydurulmaz."""
        bag = kavram_bagla("Cam ve kâğıt yerinde", "geridonusumyap", "")
        self.assertFalse(bag, bag)
        self.assertNotIn("error", bag or {})

    def test_text_and_game_conflict_still_blocks_render(self):
        """Metin bir atık, açık oyun kaydı başka atık diyorsa Q2 hatası sürer."""
        bag = kavram_bagla("Plastik şişe", "geridonusumyap:kagit", "")
        self.assertIsInstance(bag, dict)
        self.assertIn("error", bag)
        self.assertEqual(bag.get("kind"), "recycling")

    def test_single_waste_is_bound_canonically(self):
        """Atık tek ve açıksa kanonik RECYCLING_MAP kaydı bağlanır."""
        bag = kavram_bagla("Sarı kutu plastik bekler", "geridonusumyap", "")
        self.assertIsInstance(bag, dict)
        self.assertNotIn("error", bag)
        self.assertEqual(bag["object_key"], "plastik_sise")
        self.assertEqual(bag["target_key"], "Sarı Kutu")

    def test_toy_box_is_not_recycling_context(self):
        """"Kutuyu getir" oyuncak kutusudur; geri dönüşüm bağı üretmez."""
        bag = kavram_bagla("Kutuyu getir Boncuk hemen", "oyuncaktopla:koy", "")
        self.assertFalse((bag or {}).get("kind") == "recycling", bag)
        self.assertNotIn("error", bag or {})


class PopupRuleTests(unittest.TestCase):
    def test_question_line_never_gets_a_badge(self):
        """Yazar etiketi olsa bile soru satırında popup konmaz (Q3/Q4)."""
        self.assertEqual(_popup_sec("Ağaçlar neşeyle mi parlar?", "Ağaçlar"), ("", ""))
        self.assertEqual(_popup_sec("Hangi kutu senin evin?", "Kutu"), ("", ""))

    def test_same_concept_inflection_is_accepted(self):
        """Ek/çoğul farkı aynı kavramdır; rozet kanonik yazımı kullanır."""
        self.assertTrue(_ayni_kavram("Sepet", "Sepetlerle"))
        self.assertTrue(_ayni_kavram("Sevgi", "Sevgiyle"))
        self.assertTrue(_ayni_kavram("Kutu", "Kutular"))

    def test_different_objects_are_not_merged(self):
        """Farklı nesneler sessizce eşitlenmez."""
        # Kısa gövde paylaşımı kavram birliği sayılmaz.
        self.assertFalse(_ayni_kavram("Top", "Topaç"))
        self.assertFalse(_ayni_kavram("Bal", "Balon"))


if __name__ == "__main__":
    unittest.main()
