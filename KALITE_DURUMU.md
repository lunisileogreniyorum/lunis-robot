# Q1–Q7 Uygulama Durumu

Bu dosya geçici üretim durumunu tutar; kalıcı kural sözleşmesi `QUALITY_RULES.md` içindedir.

## Doğrulama komutları

Bu dosyadaki sayılar şu iki komutun çıktısıdır (geçici `/tmp` günlüklerine değil):

```bash
python -m unittest discover -s tests -v      # 24 test
ruff check --select F,E9 robot tests          # statik kontrol
```

Aynı kontroller `.github/workflows/ci.yml` içinde her push ve pull request'te
otomatik koşar; test kırmızıysa değişiklik birleşmez.

## Tamamlanan kontroller

- Kalite testleri: **24/24** geçiyor (16 plan/kapı testi + 8 geri dönüşüm/popup regresyon testi).
- `bolumler/*.json` içindeki **19 bölüm / 978 beat** render öncesi Q1–Q7 kapısından **0 hata** ile geçiyor.
  (Kanalda yayında olan konuların ikinci kopyaları `bolumler/arsiv/` altında; üretim sırasına girmez.)
- `python -m compileall -q robot tests` temiz; `ruff check --select F,E9` temiz (tanımsız isim, kullanılmayan import yok).
- 12. bölüm: `Günde iki kez fırçala` → popup `2`, binding `disfircasi_mavi`.
- 16. bölüm: iki `Yepyeni bir renk doğar` satırı → popup `yeşil`, binding `renk_yesil`.
- Açılış/kapanış/kapak render ön-kontrolü ve negatif testleri mevcut.
- 17. bölüm kapakları yeniden üretildi ve görsel olarak kontrol edildi.

## Bu turda kapatılan kalite kapısı açıkları

Aşağıdaki üç durum üretimi durduruyordu; kural zayıflatılmadan, kapı ile render
motoru aynı davranışa getirildi:

1. **Nötr geri dönüşüm beat'i hata veriyordu.** Geri dönüşüm konulu bölümde her
   satır geri dönüşüm oyununu oynar; atık adı vermeyen satırlarda
   (`Çimenlerin arasında`) kapı "belirsiz" diyordu. Oysa
   `oyun_gunluk.geridonusumyap` bu durumda rastgele atık seçmez, üç atığı/üç
   kutuyu nötr çizer. Kapı artık bağsız beat'i kabul eder; **metin bir atık
   söylerken açık oyun kaydı başka atık istiyorsa hata sürer** (test:
   `test_text_and_game_conflict_still_blocks_render`).
2. **"Kutuyu getir" geri dönüşüm sanılıyordu.** Oyuncak kutusu/raf gibi hedefler
   yüzünden oyuncak toplama bölümü geri dönüşüm bağına zorlanıyordu. Geri
   dönüşüm bağlamı artık geri dönüşüm oyunundan veya açık `geri dönüşüm/atık/çöp`
   sözünden gelir; düz "kutu" sözü yetmez.
3. **Soru satırında rozet sızıntısı.** Yazarın `popup_etiketleri` alanı doluysa
   soru satırında da rozet çıkıyordu (`Ağaçlar neşeyle mi parlar?`). Artık soru
   satırı etiket üretmez. Ek/çoğul farkı (`Sepet` / `Sepetlerle`) tek kavram
   sayılır ve rozet kanonik yazımı kullanır.

23 ve 25. bölümlerin depoya yazılmış `beatler` kayıtları eski şemadaydı
(`safe_zone`, `quality_binding`, `popup_zone` yok); sözler değiştirilmeden
güncel storyboard ile yeniden üretildi.

## Açık işler / dış bağımlılıklar

- Gerçek TTS/WAV/BGM + `montaj.video()` kanıtı henüz yok: ACE `ace-lm` ve model
  kurulumu eksik. Mevcut WAV dosyalarında gerçek word-level timestamp sidecar
  bulunmuyor; tahminli timestamp kanıt olarak kabul edilmez.
- `Bir iki üç...` sayma dizisinde popup semantik kararı henüz verilmedi; mevcut
  davranış ilk sayıyı (`1`) rozet olarak üretir ve bu davranış sessizce değiştirilmez.
- Genel `sozler.denetle` içinde iki eski içerik notu var: 09. bölümün süre hedefi
  dışında olması ve 14. bölümün ikinci şarkısında dört satırın `Luniş` ile
  bitmesi. Bunlar Q1–Q7 hata raporu değildir; içerik/süre kararı ayrıca yapılmalıdır.
  Bu iki not yüzünden `python -m robot denetle` sıfırdan farklı kodla çıkar; CI
  bu yüzden `denetle` yerine `unittest` çalıştırır.
