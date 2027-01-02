"""Klon giriş/vedası olan şarkılarda bölüm indekslerinin korunması."""
import json
import tempfile
import unittest
from pathlib import Path

from robot import sarki
from robot.klip import Klip
from robot.sozler import tts_metni_duzenle


ROOT = Path(__file__).resolve().parents[1]


def _plan():
    return {
        "ad": "Test",
        "bolumler": [
            {"tur": "giris", "satirlar": ["Merhaba"]},
            {"tur": "kita", "satirlar": ["Elma"]},
            {"tur": "nakarat", "satirlar": ["Mavi"]},
            {"tur": "veda", "satirlar": ["Hoşça kal"]},
        ],
    }


def _row(metin, bolum):
    return {
        "metin": metin, "spoken_text": metin,
        "bas": 0.1 + bolum, "son": 0.5 + bolum,
        "bolum": bolum, "satir": 0, "timestamp_kaynagi": "whisper_word",
        "k": [[metin, 0.1 + bolum, 0.5 + bolum, True]],
    }


class AnonsSectionMapTests(unittest.TestCase):
    def test_cache_hit_returns_original_indices_but_keeps_filtered_cache(self):
        q = _plan()
        filtered, index_map = sarki._anons_bolum_plan(q, True)
        self.assertEqual(index_map, [1, 2])
        lyrics = tts_metni_duzenle(
            sarki.ace_sozu(filtered, True),
            anahtar_kelimeler=q.get("anahtar_kelime_telaffuz"),
        )
        rows = [_row("Elma", 0), _row("Mavi", 1)]
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "sarki1.json"
            cache.write_text(json.dumps({
                "sozler": lyrics, "tts_rate": 0.9,
                "timestamp_kaynagi": "whisper_word", "satirlar": rows,
                "question_pause_applied": True, "question_pause_version": 2,
            }), encoding="utf-8")
            result = sarki.yap(q, directory, 1, {"speed": 0.9}, anons_ayri=True)
            self.assertEqual([s["bolum"] for s in result["satirlar"]], [1, 2])
            cached = json.loads(cache.read_text(encoding="utf-8"))
            self.assertEqual([s["bolum"] for s in cached["satirlar"]], [0, 1])

    def test_klip_accepts_intro_and_outro_without_sung_rows(self):
        bolum = json.loads((ROOT / "bolumler" / "01-lunisin-bir-gunu.json").read_text(encoding="utf-8"))
        q = bolum["sarkilar"][0]
        rows = []
        for bi, x in enumerate(q["bolumler"]):
            if x.get("tur") in ("giris", "veda") or not x.get("satirlar"):
                continue
            metin = x["satirlar"][0]
            rows.append({
                "metin": metin, "spoken_text": metin,
                "bas": bi * 2 + 0.2, "son": bi * 2 + 1.2,
                "bolum": bi, "satir": 0, "timestamp_kaynagi": "whisper_word",
                "k": [[w, bi * 2 + 0.2 + i * 0.2, bi * 2 + 0.4 + i * 0.2, True]
                      for i, w in enumerate(metin.split())],
            })
        klip = Klip(q, rows, [], 100, "#ff5d8f", bolum.get("nesneler"), [],
                    konu=bolum.get("konu") or "")
        aktif = [i for i, x in enumerate(q["bolumler"])
                 if any(s["bolum"] == i for s in rows)]
        self.assertEqual(klip._bolum_indeksleri, aktif)
        self.assertEqual(len(klip.bolum), len(aktif))
        self.assertEqual(klip.bolum[0], 0.0)
        self.assertEqual(klip._bolum_indeks(0), aktif[0])


if __name__ == "__main__":
    unittest.main()
