"""Mevsim/bağlam kilidi, kelime-görsel eşleşmesi ve altyazı dengesi testleri.

Kış (yılbaşı/kar/Noel) temasında yaz sahnesi ve yaz nesnesi seçilememeli;
"yıldız" gece gökyüzünü, "kızak" karlı tepeyi getirmeli; "el ele halka"
enstrüman değil grup sahnesi olmalı; altyazı tek kelimelik öbeğe düşmemeli.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from robot import oyunlar  # noqa: E402,F401  (oyunları kaydeder)
from robot.altyazi import altyazi_blokleri, kelime_timestamp_gecerli  # noqa: E402
from robot.kalite_kurallari import (baglam_adaylari, baglam_sahnesi, mevsim_nesnesi,  # noqa: E402
                                    mevsim_tema, nesne_mevsime_uygun, sahne_mevsime_uygun,
                                    sahne_temaya_uygun, temaya_gore_havuz)
from robot.sozler import _nesne_bulucu, kelime_nesnesi, nefes_payi  # noqa: E402

KIS = dict(konu="Yılbaşı Şarkısı: Noel Baba ve Kardan Adam",
           baslik="Yeni Yıl Şarkısı: Noel Baba Geldi mi?",
           kategori="Yılbaşı ve Kış", kimlik="32-yilbasi-sarkisi")
KIS_HAVUZ = ["yilbasi", "yilbasi_gokyuzu", "noel_atolyesi", "kutlama", "karli_orman"]


def _satir(metin):
    kel = metin.split()
    return dict(metin=metin, bas=0.0, son=len(kel) * 0.4,
                k=[[w, i * 0.4, i * 0.4 + 0.38, True] for i, w in enumerate(kel)],
                timestamp_kaynagi="whisper_word")


class MevsimKilidi(unittest.TestCase):
    def test_kis_temasi_ve_cok_mevsimli_konu(self):
        self.assertEqual(mevsim_tema(KIS), "kis")
        self.assertEqual(mevsim_tema({"konu": "Dört Mevsim: Kar, Güneş, Yaprak ve Çiçek"}), "")
        self.assertEqual(mevsim_tema({"konu": "El Yıkama Şarkısı"}), "")

    def test_yaz_sahneleri_kis_temasinda_yasak(self):
        for sahne in ("cayir", "bahce", "summer_sun", "rainy_day", "spring_flower", "park", "piknik"):
            with self.subTest(sahne=sahne):
                self.assertFalse(sahne_mevsime_uygun(KIS, sahne))
                self.assertFalse(sahne_temaya_uygun(KIS, sahne))
        for sahne in KIS_HAVUZ + ["kis", "winter_snow"]:
            with self.subTest(sahne=sahne):
                self.assertTrue(sahne_mevsime_uygun(KIS, sahne))

    def test_havuz_yaz_sahnelerini_atar(self):
        temiz = temaya_gore_havuz(KIS, ["park", "cayir", *KIS_HAVUZ, "summer_sun"])
        self.assertEqual(sorted(temiz), sorted(KIS_HAVUZ))

    def test_kis_nesnesi_top_kar_topudur(self):
        self.assertFalse(nesne_mevsime_uygun(KIS, "semsiye"))
        self.assertTrue(nesne_mevsime_uygun(KIS, "kartopu"))
        self.assertEqual(mevsim_nesnesi(KIS, "top"), "kartopu")
        self.assertEqual(kelime_nesnesi("top", None, "kis"), "kartopu")
        self.assertIsNone(kelime_nesnesi("şemsiye", None, "kis"))
        self.assertEqual(kelime_nesnesi("top", None), "top")      # kilit yokken plaj topu

    def test_baglam_sahnesi_yildiz_ve_kizak(self):
        self.assertEqual(baglam_sahnesi("Yıldızlar parlıyor gece,", KIS_HAVUZ), "yilbasi_gokyuzu")
        self.assertEqual(baglam_sahnesi("Havai fişekler renk renk.", KIS_HAVUZ), "yilbasi_gokyuzu")
        self.assertEqual(baglam_sahnesi("Kızağımız hazır bak,", KIS_HAVUZ), "karli_orman")
        self.assertEqual(baglam_sahnesi("Kayalım tepeden aşağı.", KIS_HAVUZ), "karli_orman")
        self.assertEqual(baglam_sahnesi("Mutlu yıllar hepimize.", KIS_HAVUZ), "")


class KelimeGorselEslestirmesi(unittest.TestCase):
    def _plan(self, satirlar, oyunlar_, konu=None, nesneler=None):
        # Gerçek boru hattı gibi: nesne çözümü sozler.nesne_bulucu'dan gelir
        # (mevsim kilidi orada da uygulanır).
        bolum = dict(konu=konu or "Yılbaşı Şarkısı: Noel Baba", nesneler=nesneler or {},
                     bolumler=[dict(tur="kita", sahne="yilbasi", satirlar=satirlar, oyunlar=oyunlar_)])
        sahte = [dict(metin=s, bolum=0, bas=0.0, son=0.0, k=[[w, 0.0, 0.0] for w in s.split()]) for s in satirlar]
        return oyunlar.plan(sahte, bolum["bolumler"], _nesne_bulucu(bolum),
                            [], set(), "lunis", ["karamel"], bolum["konu"], 0)

    def test_el_ele_halka_enstruman_degil(self):
        p = self._plan(["El ele halka olalım,"], ["cal"])[0]
        self.assertEqual(p["ad"], "halka")
        p = self._plan(["Şarkımızı söyleyelim."], ["cal"])[0]
        self.assertEqual(p["ad"], "cal")          # sözde şarkı/çalgı var: enstrüman kalır

    def test_kis_plani_kar_topu_kullanir(self):
        p = self._plan(["Yuvarla kocaman top,"], ["dev:top"])[0]
        self.assertEqual(p["ad"], "dev")
        self.assertEqual(p["ns"], ["kartopu"])
        p = self._plan(["Üst üste dizelim."], ["yap:kartopu"])[0]
        self.assertEqual((p["ad"], p["ns"]), ("yap", ["kartopu"]))

    def test_susle_adimlari_korunur(self):
        p = self._plan(["Süsleyelim ağacı,"], ["susle:top"])[0]
        self.assertEqual((p["ad"], p["ns"]), ("susle", ["top"]))


class AltyaziDengesi(unittest.TestCase):
    def test_tek_kelimelik_obek_olmaz(self):
        for n, beklenen in ((4, [2, 2]), (5, [3, 2]), (7, [3, 2, 2]), (8, [3, 3, 2])):
            with self.subTest(n=n):
                kel = [f"k{i}" for i in range(n)]
                s = _satir(" ".join(kel))
                bloklar = altyazi_blokleri(s)
                self.assertEqual([len(b[2].split()) for b in bloklar], beklenen)
                self.assertTrue(all(len(b[2].split()) <= 4 for b in bloklar))
                self.assertTrue(kelime_timestamp_gecerli(s))
                self.assertEqual(" ".join(b[2] for b in bloklar), s["metin"])

    def test_satir_sonuna_nefes_payi(self):
        self.assertEqual(nefes_payi("Kardan adam yapalım"), "Kardan adam yapalım,")
        self.assertEqual(nefes_payi("Noel baba gelir mi?"), "Noel baba gelir mi?")
        self.assertEqual(nefes_payi("Mutlu yıllar,"), "Mutlu yıllar,")


if __name__ == "__main__":
    unittest.main()


class DigerKonularaSizintiYok(unittest.TestCase):
    """Kilitler tüm konulara uygulanır ama başka konunun sahnesini bozmaz."""

    KIS_SAHNELERI = {"karli_orman", "winter_snow", "kis", "yilbasi", "yilbasi_gokyuzu",
                     "noel_atolyesi", "kutlama"}

    def test_kisa_benzeyen_ama_kis_olmayan_kelimeler(self):
        # "kar" öneki "karamel/karıştır/karpuz", "gece" öneki "geçelim", "ay" öneki "ayı"
        for metin in ("Karamel kokladı yeri", "Beyaz çizgiden geçelim", "Ayı der ki hım hım hım",
                      "Fırçayla iyice karıştır", "Soğuk karpuz yendi kıyıda", "Ayak izin arkanda"):
            with self.subTest(metin=metin):
                self.assertEqual(baglam_adaylari(metin), ())

    def test_gunduz_bolumunde_gece_sahnesi_zorlanmaz(self):
        from robot.storyboard import storyboard_uret
        import copy
        import json
        bolum = json.loads((ROOT / "bolumler" / "01-lunisin-bir-gunu.json").read_text(encoding="utf-8"))
        us = copy.deepcopy(bolum)
        storyboard_uret(us)
        beatler = [bt for q in us["sarkilar"] for x in q["bolumler"] for bt in x["beatler"]]
        self.assertTrue(beatler)
        self.assertEqual([bt["background"] for bt in beatler
                          if not sahne_temaya_uygun(us, bt["background"])], [])
        self.assertEqual([bt["background"] for bt in beatler
                          if bt["background"] in self.KIS_SAHNELERI], [])

    def test_dort_mevsim_kilitlenmez_ve_yaz_sahnesi_korunur(self):
        from robot.storyboard import storyboard_uret
        import copy
        import json
        bolum = json.loads((ROOT / "bolumler" / "25-dort-mevsim.json").read_text(encoding="utf-8"))
        self.assertEqual(mevsim_tema(bolum), "")
        us = copy.deepcopy(bolum)
        storyboard_uret(us)
        for q in us["sarkilar"]:
            for x in q["bolumler"]:
                for satir, bt in zip(x["satirlar"], x["beatler"]):
                    if "güneş" in satir.lower():
                        self.assertNotIn(bt["background"], self.KIS_SAHNELERI, satir)
