"""Yazılmış plan seçimi: hazır bölüm, varsayılan süre hedefi yüzünden atlanmasın.

`bolum_hazirla` bir konu işi geldiğinde önce depodaki planlara bakar. Eskiden
yalnız `hedef` alanı birebir tutan plan kabul ediliyordu; konudan süre
yazılmadığında hedef `VARSAYILAN_SURE` olduğu için elle ayarlanmış (örneğin
`[124, 168]`) planlar hiç seçilmiyor, aynı konu Gemini'ye yeniden yazdırılıyordu.
Bu testler yeni iki aşamalı seçimi kilitler.
"""
import unittest
from pathlib import Path
from unittest import mock

from robot.__main__ import _hazir_bolum_sec


def plan(kimlik, konu, hedef, konu_no=None, oyunlar=True):
    return {
        "kimlik": kimlik,
        "konu": konu,
        "hedef": hedef,
        "konu_no": konu_no,
        "sarkilar": [{"bolumler": [{"oyunlar": []} if oyunlar else {"sahne": "bahce"}]}],
    }


def sec(tum, istek, hedef, yapilan=(), uygun=True):
    with mock.patch("robot.__main__._uretilebilir", lambda b: uygun):
        return _hazir_bolum_sec(tum, set(yapilan), istek, hedef)


class HazirBolumSec(unittest.TestCase):
    def test_hedef_farkli_olsa_da_konu_tutunca_secilir(self):
        """Elle ayarlanmış hedef [124,168], istekte süre yok (varsayılan [124,174])."""
        kemer = plan("39-emniyet-kemeri-klik-sesi", "Emniyet Kemeri: Klik Sesi Neden Önemli?", [124, 168])
        tum = [(Path("bolumler/39-emniyet-kemeri-klik-sesi.json"), kemer)]
        s = sec(tum, {"tur": "konu", "konu": "Emniyet Kemeri: Klik Sesi Neden Önemli?"}, [124, 174])
        self.assertIsNotNone(s)
        self.assertEqual(s[1]["kimlik"], "39-emniyet-kemeri-klik-sesi")

    def test_hedefi_birebir_tutan_once_tercih_edilir(self):
        a = plan("34-banyo", "Banyo Zamanı: Ördekcik Neden Kayıyor?", [124, 174])
        b = plan("39-kemer", "Emniyet Kemeri: Klik Sesi Neden Önemli?", [124, 174])
        tum = [(Path("a.json"), a), (Path("b.json"), b)]
        s = sec(tum, {"tur": "konu", "konu": "Emniyet Kemeri: Klik Sesi Neden Önemli?"}, [124, 174])
        self.assertEqual(s[1]["kimlik"], "39-kemer")

    def test_baska_konu_secilmez(self):
        b = plan("39-kemer", "Emniyet Kemeri: Klik Sesi Neden Önemli?", [124, 168])
        s = sec([(Path("b.json"), b)], {"tur": "konu", "konu": "kardeş sevgisi"}, [124, 174])
        self.assertIsNone(s)

    def test_yapilmis_plan_secilmez(self):
        b = plan("39-kemer", "Emniyet Kemeri: Klik Sesi Neden Önemli?", [124, 168])
        s = sec([(Path("b.json"), b)], {"tur": "konu", "konu": "Emniyet Kemeri: Klik Sesi Neden Önemli?"},
                [124, 174], yapilan=["39-kemer"])
        self.assertIsNone(s)

    def test_konu_numarasi_ile_eslesir(self):
        b = plan("40-yeni", "Başka bir başlık", [124, 174], konu_no=7)
        s = sec([(Path("b.json"), b)], {"tur": "konu", "konu": "alakasız", "no": 7}, [124, 174])
        self.assertIsNotNone(s)
        self.assertEqual(s[1]["kimlik"], "40-yeni")

    def test_oyunlari_olmayan_eski_plan_aday_degil(self):
        b = plan("01-eski", "Emniyet Kemeri: Klik Sesi Neden Önemli?", [124, 168], oyunlar=False)
        s = sec([(Path("b.json"), b)], {"tur": "konu", "konu": "Emniyet Kemeri: Klik Sesi Neden Önemli?"},
                [124, 174])
        self.assertIsNone(s)

    def test_denetimden_gecmeyen_plan_atlanir(self):
        b = plan("39-kemer", "Emniyet Kemeri: Klik Sesi Neden Önemli?", [124, 168])
        s = sec([(Path("b.json"), b)], {"tur": "konu", "konu": "Emniyet Kemeri: Klik Sesi Neden Önemli?"},
                [124, 174], uygun=False)
        self.assertIsNone(s)

    def test_ayni_baslikli_eski_kopya_varsa_yenisi_secilir(self):
        """Depoda aynı başlıklı eski kopya (37) kalmışsa düzeltilmiş plan (39) kullanılır."""
        eski = plan("37-emniyet-kemeri", "Emniyet Kemeri: Klik Sesi Neden Önemli?", [124, 168])
        yeni = plan("39-emniyet-kemeri-klik-sesi", "Emniyet Kemeri: Klik Sesi Neden Önemli?", [124, 168])
        tum = [(Path("bolumler/37-emniyet-kemeri.json"), eski),
               (Path("bolumler/39-emniyet-kemeri-klik-sesi.json"), yeni)]
        s = sec(tum, {"tur": "konu", "konu": "Emniyet Kemeri: Klik Sesi Neden Önemli?"}, [124, 174])
        self.assertEqual(s[1]["kimlik"], "39-emniyet-kemeri-klik-sesi")


if __name__ == "__main__":
    unittest.main()
