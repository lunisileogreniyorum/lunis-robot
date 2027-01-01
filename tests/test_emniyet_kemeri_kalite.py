"""Emniyet kemeri videosu düzeltmeleri (kalıcı).

1. Konu/mekan kilidi: araç-trafik konusunda banyo, mutfak, pazar, kütüphane,
   çayır, tren gibi alakasız arka planlar seçilemez.
2. Nesne/ikon eşleştirmesi: "kemer" sarı kurdela değil çapraz kayış + metal toka,
   "toka/klik" toka yakın planı, "koltuk" çocuk oto koltuğu.
3. Karakter yerleşimi: x_spacing (birbirini saklamaz) + güvenli bölge.
4. Araba içi kadraj: tavan/torpido ön katmanı karakterlerin önünde.
Ayrıca soru-cevap bloğu kaldırıldı ("?" ve kalıp övgü cevabı plana girmez).
"""
import copy
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _bolum(ad="39-emniyet-kemeri-klik-sesi"):
    ham = subprocess.run(["git", "show", f"origin/main:bolumler/{ad}.json"], cwd=ROOT,
                         capture_output=True, text=True).stdout
    if ham:
        return json.loads(ham)
    return json.loads((ROOT / "bolumler" / f"{ad}.json").read_text(encoding="utf-8"))


class MekanKilidi(unittest.TestCase):
    def test_arac_konusunda_alakasiz_mekan_yasak(self):
        from robot.kalite_kurallari import mekan_havuzu, sahne_temaya_uygun

        b = _bolum()
        self.assertEqual(set(mekan_havuzu(b)), {"araba", "otopark", "yol", "trafik", "kavsak", "yaya", "sehir"})
        for yasak in ("banyo", "mutfak", "pazar", "kutuphane", "cayir", "tren", "bahce", "deniz", "orman"):
            with self.subTest(sahne=yasak):
                self.assertFalse(sahne_temaya_uygun(b, yasak))
        for izinli in ("araba", "yol", "otopark", "trafik", "kavsak"):
            with self.subTest(sahne=izinli):
                self.assertTrue(sahne_temaya_uygun(b, izinli))

    def test_havuz_ve_storyboard_kilide_uyar(self):
        from robot.yazar import _ayarla, SAHNE_HAVUZ
        from robot.kalite_kurallari import mekan_havuzu

        b = _bolum()
        self.assertTrue(set(SAHNE_HAVUZ["kemer"]) <= set(mekan_havuzu(b)))
        c = copy.deepcopy(b)
        _ayarla(c, c.get("hedef") or [124, 168])
        arka_planlar = [bt["background"] for q in c["sarkilar"] for x in q["bolumler"] for bt in x["beatler"]]
        self.assertTrue(set(arka_planlar) <= set(mekan_havuzu(b)), set(arka_planlar) - set(mekan_havuzu(b)))

    def test_baska_konu_kilitlenmez(self):
        from robot.kalite_kurallari import mekan_havuzu

        for konu in ("Banyo Zamanı: Ördekcik", "Dört Mevsim Şarkısı", "Renklerin Sihri"):
            with self.subTest(konu=konu):
                self.assertEqual(mekan_havuzu({"konu": konu}), ())


class KemerIkonlari(unittest.TestCase):
    def test_kemer_kurdelesi_yerine_gercek_kemer(self):
        from robot.cizim import NESNELER
        from robot.sozler import kelime_nesnesi, nesne_adi

        for ad in ("kemer", "kemer_tokasi", "cocuk_koltugu", "arka_koltuk"):
            self.assertIn(ad, NESNELER)
        self.assertEqual(kelime_nesnesi("kemer"), "kemer")
        self.assertEqual(kelime_nesnesi("kemerini"), "kemer")
        self.assertEqual(kelime_nesnesi("toka"), "kemer_tokasi")
        self.assertEqual(kelime_nesnesi("klik"), "kemer_tokasi")          # büyüteç/tekerlek değil
        self.assertEqual(kelime_nesnesi("koltuğuna"), "cocuk_koltugu")    # sinema/uçak koltuğu değil
        # Bölümün emoji tablosundaki kurdela (🎗️) bu nesneyi ezemez.
        self.assertEqual(nesne_adi({"nesneler": {"kemer": "🎗️"}}, "kemer"), "kemer")

    def test_yeni_nesneler_cizilebiliyor(self):
        import skia

        from robot.cizim import nesne

        for ad in ("kemer", "kemer_tokasi", "cocuk_koltugu", "arka_koltuk"):
            with self.subTest(ad=ad):
                s = skia.Surface(240, 240)
                c = s.getCanvas()
                c.translate(120, 120)
                nesne(c, ad, 0.0)
                self.assertEqual(s.makeImageSnapshot().width(), 240)


class SoruCevapKaldirildi(unittest.TestCase):
    def test_soru_ve_kalip_ovgu_temizlenir(self):
        from robot.sozler import sorucevap_sadelestir

        b = {"sarkilar": [{"bolumler": [{"tur": "kita", "satirlar": [
            "Yavaş yürür mü minik karınca?",
            "Evet! Yavaş yürür, bravo sana!",
            "Kemer takılır mı?",
            "Kemer takıldı, klik duyuldu.",
        ]}]}]}
        self.assertEqual(sorucevap_sadelestir(b), 3)
        satirlar = b["sarkilar"][0]["bolumler"][0]["satirlar"]
        self.assertEqual(satirlar[0], "Yavaş yürür mü minik karınca")
        self.assertEqual(satirlar[1], "Yavaş yürür, bravo sana!")
        self.assertEqual(satirlar[3], "Kemer takıldı, klik duyuldu.")
        self.assertEqual(sorucevap_sadelestir(b), 0)                   # idempotent

    def test_sorulu_plan_denetimde_geri_cevrilir(self):
        from robot.sozler import denetle

        b = _bolum()
        c = copy.deepcopy(b)
        c["sarkilar"][0]["bolumler"][1]["satirlar"][0] = "Arabada kim zıplıyor?"
        self.assertTrue([h for h in denetle(c) if "soru işareti" in h])

    def test_ayarla_sorulari_kendisi_temizler(self):
        from robot.yazar import _ayarla

        b = _bolum()
        c = copy.deepcopy(b)
        _ayarla(c, c.get("hedef") or [124, 168])
        satirlar = [s for q in c["sarkilar"] for x in q["bolumler"] for s in x["satirlar"]]
        self.assertFalse([s for s in satirlar if "?" in s])


class KarakterYerlesimi(unittest.TestCase):
    def test_karakterler_birbirini_saklamaz_ve_guvenli_bolgede(self):
        from robot.klip import SAFE_X, X_SPACING, yerlesim

        for ekip in (["lunis", "boncuk"], ["lunis", "boncuk", "tonton"],
                     ["lunis", "boncuk", "tonton", "karamel"],
                     ["lunis", "boncuk", "tonton", "karamel", "vakvak"]):
            with self.subTest(ekip=len(ekip)):
                oy = sorted(yerlesim(ekip), key=lambda o: o.x)
                for a, b in zip(oy, oy[1:]):
                    gerek = X_SPACING * max(0.55, min(a.olcek, b.olcek))
                    self.assertGreaterEqual(b.x - a.x, gerek - 1.0, f"{a.ad} / {b.ad}")
                for o in oy:
                    self.assertGreaterEqual(o.x, SAFE_X[0] - 1)
                    self.assertLessEqual(o.x, SAFE_X[1] + 1)
                    self.assertLessEqual(o.y, 980)

    def test_araba_ici_kadraj_ve_olcek(self):
        from robot.klip import SAHNE_KARAKTER_OLCEK
        from robot.sahneler import Araba, Sahne

        self.assertIsNot(Araba.on, Sahne.on)          # ön katman (tavan/torpido) tanımlı
        self.assertLess(SAHNE_KARAKTER_OLCEK["araba"], 1.0)

    def test_on_koltuk_satiri_arka_koltuğu_gosterir(self):
        from robot.storyboard import storyboard_uret

        b = dict(konu="Emniyet Kemeri: Klik Sesi Neden Önemli?", baslik="Emniyet Kemeri",
                 kimlik="test-kemer", nesneler={}, hedef=[124, 168],
                 sarkilar=[dict(ad="Test", bas="lunis", ekip=[], bpm=110, sure=84, bolumler=[
                     dict(tur="kita", sahne="araba", satirlar=["Ön koltukta oturulmaz"], oyunlar=[""])])])
        storyboard_uret(b, ["araba", "yol", "otopark"])
        bt = b["sarkilar"][0]["bolumler"][0]["beatler"][0]
        self.assertEqual(bt["background"], "araba")
        self.assertEqual(bt.get("prop"), "arka_koltuk")


if __name__ == "__main__":
    unittest.main()
