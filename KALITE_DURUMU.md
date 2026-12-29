# Q1–Q7 Uygulama Durumu

Bu dosya geçici üretim durumunu tutar; kalıcı kural sözleşmesi `QUALITY_RULES.md` içindedir.

## Tamamlanan kontroller

- Tam regresyon: **31/31** (`/tmp/tum-kod-testi-permanent-q-final3.log`).
- Kalıcı Q1–Q7 testleri: **11/11**; `bolumler/*.json` içindeki bütün planlar render öncesi kapıdan geçirilir.
- Statik bölüm audit'i: **17 bölüm / 902 beat / 0 hata**.
- 12. bölüm: `Günde iki kez fırçala` → popup `2`, binding `disfircasi_mavi`.
- 16. bölüm: iki `Yepyeni bir renk doğar` satırı → popup `yeşil`, binding `renk_yesil`.
- Açılış/kapanış/kapak render ön-kontrolü ve negatif testleri eklendi.
- 17. bölüm kapakları yeniden üretildi ve görsel olarak kontrol edildi.

## Açık işler / dış bağımlılıklar

- Gerçek TTS/WAV/BGM + `montaj.video()` kanıtı henüz yok: ACE `ace-lm` ve model kurulumu eksik. Mevcut WAV dosyalarında gerçek word-level timestamp sidecar bulunmuyor; tahminli timestamp kanıt olarak kabul edilmez.
- `Bir iki üç...` sayma dizisinde popup semantik kararı henüz verilmedi; mevcut davranış ilk sayıyı (`1`) rozet olarak üretir ve bu davranış sessizce değiştirilmez.
- Genel `sozler.denetle` içinde iki eski içerik notu var: 09. bölümün süre hedefi dışında olması ve 14. bölümün ikinci şarkısında dört satırın `Luniş` ile bitmesi. Bunlar Q1–Q7 hata raporu değildir; içerik/süre kararı ayrıca yapılmalıdır.
