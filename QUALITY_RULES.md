# Luniş — 7 Kalıcı Kalite Kuralı (Q1–Q7)

Bu dosya projenin değişmez kalite sözleşmesidir. Yeni konu, bölüm veya render
ister; `robot/kalite_kurallari.py` içindeki doğrudan Python doğrulamaları ve
render kapıları bu kuralları uygular. Kuralı yalnız promptta yazmak yeterli
dür; senaryo, beat, ses ve altyazı kayıtları da denetlenir.

## Q1 — Safe Zone ve Yumuşak Kamera

- Sabit crop ve karakterleri kenardan kesen kadraj yasaktır.
- Kamera ölçeği **1.00–1.05** bandında kalır; oyun kamera yardımcıları da aynı
  alt/üst sınıra kilitlenir. Görünür pencere orijinal karenin dışına taşamaz.
- Luniş ve arkadaşlarının yüz/kulakları ekran kenarından kesilmez. Merkez %80
  güvenli alan 1920×1080 için `(192,108)–(1728,972)`dir.
- Her beat `safe_zone="center_80"` metadata'sını taşır. İsteğe bağlı
  `character_bounds`/`character_box` kayıtları bu bölgenin dışına taşarsa Q1
  hatası verilir.
- Uygulama: `Klip._kamera_uygula`, `canlandir.kamera`, `Klip.kam` ve
  `kamera_merkezi_kilitle()` aynı sınırı kullanır. Oyun karelerinde çifte
  kamera dönüşümü ve ek giriş ölçeği yoktur. JSON'da alt/üst sınır dışı zoom,
  `crop` veya eksik safe-zone kaydı renderı durdurur.
- `kaynak_kamera_ihlalleri()` yalnızca sayısal literal ile yetinmez; `vsec`,
  tuple/list, basit değişken ataması ve `z0`/`z1` anahtar argümanlarını da
  tarar. Kanıtlanamayan dinamik zoom Q1 bulgusu olarak raporlanır.
- Kapak/açılış/kapanış dahil tüm yeni üretim yüzeylerinde zoom bandı aynıdır;
  kapak karakter yerleşimi de merkez %80 safe zone içinde tutulur. Doğrudan
  `Klip.yaz()` çağrısı da Q1–Q7 kapısından geçer.

## Q2 — Tek Kaynaklı Nesne–Hedef Eşleşmesi

- Nesne, renk, sayı ve hayvan öğretilirken uçan görsel, hedef ve `popup_label`
  rastgele seçilemez.
- Geri dönüşümde tek otorite `RECYCLING_MAP`tir:
  `plastik_sise → Sarı Kutu/Sarı`, `kagit → Mavi Kutu/Mavi`,
  `cam_sise → Yeşil Kutu/Yeşil`.
- `kavram_bagla()` metin/oyun kaydından kanonik bağ üretir. Beat'teki
  `quality_binding` otorite değildir; yeniden üretilen kanonik bağla karşılaştırılır.
  Çok nesneli cümlelerde bütün kayıtlar `object_keys` içinde tutulur; popup veya
  açık oyun kaydı `object_key` olur. Rastgele tek nesne seçilmez ve belirsiz
  popup metin/oyunla eşleşmiyorsa render durdurulur.
  `object_key`, `target_key`, renk ve popup alanlarındaki uyuşmazlık renderı
  durdurur. Geri dönüşümde object/target kayıtları zorunludur. Çizilemeyen
  veya doğrulanamayan nesne anahtarları da Q2/Q4 hatasıdır; `RECYCLING_MAP`
  anahtarları kendi renderer'ıyla kanonik olarak desteklenir.
- ``cam şişe``/``plastik şişe`` malzeme+nitelik çiftleri tek atık kaydıdır;
  ``şişe süt`` veya ``camdan`` gibi cümleler tek başına geri dönüşüm bağlamı değildir.
  Genel soru atık seçmez; belirsiz/çelişkili atık veya renk kaydı hata verir.
- Nesne gerektiren oyun planında metindeki kanonik nesneler açık oyun
  suffix'leriyle birleştirilir; adım oyunları (`el_yikama`, `yatakyap` gibi)
  adım anahtarlarını korur. Renkli fırça varyantları aynı nesnenin varyantıdır.
- `yedi` sözcüğü nesne/tane/adet bağlamı yoksa sayı değil yeme fiili olarak
  değerlendirilir; popup'a yanlış `7` üretmez. Aynı kural diğer sayılar için
  de uygulanır: nesne/birim veya açık sayma dizisi gerekir; `Bir sonraki
  videoda` ifadesi sayı rozeti üretmez.
- Fiil/sıfat öneki nesneye dönüştürülmez: `fırçala`, `dairesel`, `köpürsün`
  ve `yeşillikler` popup/oyun nesnesi değildir. Plan ile `quality_binding`
  fırça temel/varyant listesini ortak `kanonik_nesne_listesi` ile aynı şekilde
  kanonikleştirir; temel kayıt ile renkli varyant birlikte listelenmez.

## Q3 — Soru–Cevap (Active Recall)

- Seslendirme bitince **tam 2.5 sn** işaret/geri sayım penceresi vardır.
  Sonraki konuşma satırı varsa soru bitişi ile cevap başlangıcı arasındaki
  boşluk da tam 2.5 sn olmalıdır; fazla veya eksik boşluk kabul edilmez.
- Eksik süre WAV'a müzikli dolgu eklenerek, fazlalık yalnız soru ile cevap
  arasındaki enstrümantal kuyruktan kısaltılarak düzeltilir. Sonraki satır ve
  kelime timestamp'leri sesle birlikte kaydırılır; konuşma kırpılmaz.
- Soru işareti ve noktalar yalnız `[soru_sonu, soru_sonu + 2.5]` penceresinde
  ve üst boş alandadır. Cevap sahnesinde işaret katmanı kalmaz; soru sonrası
  ara sahne bekleme penceresini bölmez.
- BGM kesilmez; `montaj._ducking` gerçek `question_wait` penceresini kullanan
  yumuşak seviyelendirme yapar. Konuşma sırasında %85, beklemede %35 envelope.
- Zamanlı soru beat'inde `question_wait_seconds=2.5`, `question_wait`
  penceresi ve `question_marker_zone="top_center"` zorunludur. Gerçek sesli
  soru satırında pencere eksikse yalnızca boşluk bırakılması kabul edilmez.

## Q4 — Temiz Popup ve İkon Yerleşimi

- Rozetler sade, yüksek kontrastlı ve doğru renkli olmalıdır; çok kelimeli veya
  doğrulanmamış etiket kabul edilmez.
- Popup merkezleri `(300,110)` veya `(1620,110)`dir; kutu boyutları
  `340×120` px'dir ve çerçeve dışına taşmaz.
- `popup_yuz_cakisimi()` ile verilen yüz/göz bounding box'larıyla kesişim
  denetlenebilir. Popup karakter yüzünü/gözünü/kulağını kapatmaz.
- Soru satırında, soru beklemesinde ve bekleme penceresinde popup bulunmaz.
  Uzun adım etiketleri merkezde en fazla 900 px tutulur. Geri dönüşümde ikinci
  oyun içi renk etiketi çizilmez; yalnız kanonik popup kullanılır. Yeni
  storyboard kayıtlarında popup varsa kanonik üst köşe `popup_pos` yazılır;
  çizilemeyen nesne/ikon anahtarı render öncesi reddedilir.

## Q5 — Tema ve Arka Plan Filtresi

- Gündüz/eğitici temalarda `gece`, `gece kampı`, `kamp`, `çadır`, `karanlık`,
  `karanlık ortam`, `uzay` ve `lamba` arka planları seçilemez. Kontrol
  normalize edilmiş tam kelime/ifade eşleşmesi kullanır; alt dize yanılgısı
  oluşturmaz.
- Tema havuzu hem bölüm planında hem beat üretiminde aynı
  `sahne_temaya_uygun()`/`temaya_gore_havuz()` fonksiyonlarından geçer.
- Açıkça uyku/gece/karanlık/uzay temalı konularda gece filtresi muaftır.
  Gündüz/eğitici konu adlarında güvenli varsayılan gündüz havuzudur.

## Q6 — Telaffuz ve Altyazı Senkronizasyonu

- Ekran metni ve ses metni aynı bölüm satırından türetilir. `PRONUNCIATION_DICT`
  yalnız sese giden fonetik metni değiştirir; altyazı orijinal metni korur.
- `text_sanitizer` her ACE/TTS girdisinde zorunludur. `sarki.istek()` ve ses
  klonu `_soyle()` TTS ön-kontrolünden geçer; `tts_girdi_kontrolu()` ve
  `tts_metni_kontrolu()` doğrudan Python ile çağrılabilir.
- Altyazı `bas`/`son` değerleri gerçek ses/kelime timestamp'lerinden gelir;
  uydurulmuş sabit/oransal süre SRT/ASS yazıcılarında kullanılamaz. Her kelime
  `[metin, bas, son, True]` dört alanlı gerçek Whisper kaydı olmalıdır;
  üç alanlı legacy kayıt, `False` işaretli tahmin ve `tahmin/estimated/legacy`
  kaynak etiketi Q6 hatasıdır. `kelime_timestamp_gecerli()` doğrudan
  çağrılabilir; SRT/ASS ve render kapısı aynı kontrolü kullanır.
- Klon anons sidecar'ında da her kelimenin gerçek timestamp'i doğrulanır;
  geçersiz kayıt klon yolunu `None` yaparak normal şarkı fallback'ine döner.
  Cache v3 eski çift sanitizer üretili anons WAV'larını kullanmaz.
- Ekran karaoke ve SRT öbekleri en fazla 4 kelimedir. ASS kopyasında
  `Alignment=2`, yan margin 192 px ve alt margin 108 px ile alt merkez %80
  safe zone korunur.

## Q7 — Doğal Nesne Hareketi

- Lastik kol uzaması yasaktır; kol segmentleri sabittir ve yerel erişim
  `MAX_ARM_REACH = 126 px` (66+60) ile sınırlanır. Uzak hedef kola uzatılmaz.
- Etkileşimli nesneler elden hedefe doğrusal değil, `parabolic_arc()` ile yay
  çizerek gider. Hedefli veya açıkça uçan nesne metadata'sında
  `object_motion="parabolic_arc"` zorunludur. Uçuşun başlangıcı bağımsız bir
  `bas_x` sabiti değil, `cizim.karakter_eli_noktasi()` ile hesaplanan çizili
  karakterin gerçek el noktasıdır; kol segmentleri sabit kalır.
- Geri dönüşümde uçan nesne, hedef ve hareket kaynağı aynı `RECYCLING_MAP`
  kaydını kullanır; hedef `kutu_x`/`hedef_y` de bu kayıttan okunur ve
  `motion_source="RECYCLING_MAP"` kaydedilir.

## Doğrudan Python doğrulama ve render kanıtı

```python
from robot.kalite_kurallari import (
    kalite_raporu, validate_storyboard, on_render_kontrol, klip_render_kontrolu,
    tts_girdi_kontrolu, popup_yuz_cakisimi, parabolic_arc, kaynak_kamera_ihlalleri,
)

rapor = validate_storyboard(storyboard_json, bolum_plan, satirlar=gercek_ses_satirlari)
on_render_kontrol(bolum_plan, storyboard_json, gercek_ses_satirlari)
klip_render_kontrolu(sarki_plan, gercek_ses_satirlari, sarki_suresi)
tts_hatalar = tts_girdi_kontrolu(sarki_plan)
kamera_hatalar = kaynak_kamera_ihlalleri("robot")
from robot.altyazi import kelime_timestamp_gecerli
timestamp_ok = kelime_timestamp_gecerli(gercek_ses_satirlari[0])
```

1. `python -m robot uret`, TTS/ffmpeg başlamadan önce plan için kalite kapısını
   çalıştırır; hatada kullanıcı onayı beklemeden metadata onarımı/recheck yapılır.
2. `montaj.video()` doğrudan çağrıldığında da aynı render öncesi kapıdan geçer.
   `acilis()` ve `kapak()` yardımcıları da yüzey/ffmpeg açılmadan tema, kamera,
   safe-zone ve nesne/ikon anahtarı ön-kontrolünden geçer.
3. `sarki.istek()` ACE isteğini TTS ön-kontrolünden geçirir; `Klip.yaz()`
   tüm Q1–Q7 metadata'sını, soru penceresini ve altyazı zamanlamasını render
   başlamadan denetler. `tests/test_permanent_quality.py` yedi kuralın
   kalıcı regresyon testleridir (`python3 -m unittest discover -s tests -v`).
4. Render sonrası zamanlı storyboard ve gerçek ses satırlarıyla
   `kalite-raporu.json` yazılır; `denetle_video.py` ayrıca video dosyasını denetler.
5. SRT/ASS üretim hatası sessizce atlanmaz; Q6 hatası olarak üretimi durdurur.
6. `QUALITY_RULES.md` ve `robot/kalite_kurallari.py` birlikte güncellenir; bir
   kuralın yalnızca birinde değişmesi kabul edilmez.
7. `tests/test_permanent_quality.py` içindeki bütün bölüm planı testi,
   `bolumler/*.json` içindeki her planı render öncesi kapıdan geçirir; yeni
   bölüm dosyası otomatik olarak bu kalıcı kontrolün kapsamına girer.
