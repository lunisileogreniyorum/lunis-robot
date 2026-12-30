# Arşiv — yayında olan konuların ikinci kopyaları

Bu klasördeki bölüm dosyaları **silinmedi**, yalnızca üretim sırasından çıkarıldı.
`robot/__main__.py` yalnızca `bolumler/*.json` dosyalarını okur (`glob` alt
klasöre inmez), bu yüzden buradaki planlar yeni video üretiminde kullanılmaz.

## Neden arşivde

Aynı konu kanalda yayında olduğu için ikinci kez video yapılmasın diye:

| Arşivdeki dosya | Konu | Kanalda yayında olan |
|---|---|---|
| `10-dis-fircalama.json` | Diş fırçalama | `9i1SefuXWKE` — 12-dis-fircalama (25 Aralık) |
| `15-yatak-toplama-adim-adim.json` | Yatak toplama | `QdgfXG4_0mY` — 14-yatagimi-topluyorum (25 Aralık) |
| `19-sayilar-cilek.json` | Sepette kaç çilek | `eJIFeE2t0-c` — 20-sayilar-1-10-sepette-kac-cilek-kaldi (28 Aralık) |
| `21-geri-donusum.json` | Geri dönüşüm | `NKulAjl-60I` — 23-geri-donusum (29 Aralık) |
| `22-geri-donusum-sise.json` | Geri dönüşüm (şişe) | `NKulAjl-60I` — 23-geri-donusum (29 Aralık) |
| `24-mevsimler-semsiye-gunes.json` | Dört mevsim | `GSRrI-tB2xE` — 25-dort-mevsim (30 Aralık) |

## Geri almak istersen

```bash
git mv bolumler/arsiv/21-geri-donusum.json bolumler/21-geri-donusum.json
```

Dosyayı geri alırsan `durum.json`'da o bölümün kaydı olmadığı için robot onu
yeniden üretebilir; tekrar yayınlamak istemiyorsan `durum.json`'a kayıt
eklemeden geri alma.
