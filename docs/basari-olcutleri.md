# Başarı ölçütleri

**Sürüm:** v2 (2026-12-17)  
**Kilit:** var (v2: 2026-12-17, kilitlenen içerik commit `3fb7bf5`; v1: 2026-12-10, commit `a33a08c`)

Bu belge, taban ölçümünden (Aşama 1) sonra gözden geçirilip **v1** olarak kilitlendi. Kilit ilk eğitimden önce, taban skoru dışında hiçbir sonuç (pilot, eğitim) görülmeden yapıldı. Kilitten sonra hiçbir eşik değişmez. **v2**, ilk pilot (0.8B, yalnızca `dev`) görüldükten sonra, 2B modelin hiçbir eğitilmiş sonucu ve son ölçüm testlerinin hiçbir eğitilmiş sonucu görülmeden, kullanıcı onayıyla yazıldı. v2 yalnızca koşul ekler; v1'in her eşiği aynen durur. v0'dan v1'e yapılan her değişiklik, gerekçesiyle en alttaki "Değişiklikler" bölümünde yazılıdır.

Makine okunur kopya: [`config/gates.json`](../config/gates.json). Eşik denetim kodu ([`src/harfiyen/gates.py`](../src/harfiyen/gates.py)) bu dosyayı okur. İki dosyadaki sayılar aynı olmalı.

## Koşullar

| Kod | Anlamı |
|---|---|
| A0 | Eğitimsiz taban model |
| A1 | Doğrulananlarla ince ayar: model her isteğe 8 cevap yazar; B1 ödülünü (korumalar dahil) 1 alan cevaplarla eğitilir |
| B1 | Ödüllü eğitim (GRPO), ödül: tüm kurallara uydu mu (1 ya da 0) |
| B2 | Ödüllü eğitim (GRPO), ödül: uyulan kuralların oranı |
| B3 | B2, İngilizce mantıklı (`naive`) kontrol koduyla |
| C1 | Önce A1, sonra B2; A1'in tohum 0 modelinden başlar |

**Modeller:** pilot ve ilk denemeler `Qwen/Qwen3.5-0.8B`, ana koşular `Qwen/Qwen3.5-2B`. Her model için ayrı bir A0 ölçülür; eğitilmiş bir koşu yalnızca kendi modelinin A0'ıyla karşılaştırılır. 0.8B koşuları son ölçüm testlerinde (`ifeval_tr`, `heldout`) puanlanmaz; yalnızca `dev` ile değerlendirilir.

**Tekrarlar ve birincil iddia:** A1 ve B2 üçer tekrar koşulur. B1, B3 ve C1 birer tekrar koşulur ve YETERSİZ TEKRAR olarak raporlanır; bunlardan başarı iddiası çıkarılmaz. **Birincil iddia:** B2'nin `ifeval_tr_gain` ve `heldout_gain` eşiklerinin ikisini de geçmesi. Diğer bütün karşılaştırmalar ikincildir ve öyle raporlanır.

**Üretim ortamı:** `ifeval_tr`, `heldout` ve `dev` cevapları A0 ile aynı ortamda üretilir: cuda, float32, paket boyutu 8, aynı üretim ayarı. Farklıysa A0 o ortamda yeniden üretilir ve iki A0 da raporlanır. Koşunun `meta.json` dosyası cihazı, sayı türünü ve paket boyutunu kaydeder.

## Testler ve ne zaman bakıldıkları

| Test | Ne için | Ne zaman |
|---|---|---|
| `dev`: geliştirme seti (eğitimde olmayan temel istekler, eğitim kural türleri) | Ara kararlar: pilot, kontrol noktası, ayar | Her zaman |
| `ifeval_tr`: IFEval-TR, 350 istek | Son ölçüm, 24 kural türünün hepsi (18'i eğitimde görülen, 6'sı dışarıda bırakılan) | A0 taban ölçümü ve Aşama 6 |
| `heldout`: yalnızca eğitimden çıkarılan 6 kural türü, 600 istek (tanım aşağıda) | Son ölçüm, genelleme | A0 ve Aşama 6 |
| `cetvel`: CETVEL alt kümesi | Bilgi kaybı | A0 ve Aşama 6 |
| Elle denetim | Kontrol kodu, kodu görmeyen bağımsız denetçilerle aynı kararı veriyor mu, cevaplar bozuluyor mu | A0 ve Aşama 6 |

Son ölçüm testleri (`ifeval_tr`, `heldout`) için kod şunları zorlar:

- Eğitilmiş koşuların (A0 dışı) cevapları yalnızca `--final` ile ve ölçütler kilitliyken puanlanır ve karşılaştırılır.
- Koşusuz deneme puanlaması yalnızca `--adhoc` ile yapılır.
- Her puanlama ve karşılaştırma `results/test_erisim_gunlugu.jsonl` dosyasına yazılır.

**Veri sürümü:** IFEval-TR veri dosyasının SHA-256 özeti `config/gates.json` içinde kayıtlı (`fb267a55...`). Özet farklıysa puanlayıcı çalışmaz.

**CETVEL alt kümesi:** CETVEL'in çoktan seçmeli görevlerinden üçü, toplam 1.792 soru:

| Görev | Ne ölçer | Kaynak | Soru |
|---|---|---|---|
| `exams_tr` | Okul bilgisi (lise sınav soruları) | `mhardalov/exams`, `crosslingual_tr`, `validation` | 392 (cevap anahtarı bozuk 1 satır atıldı) |
| `belebele_tr` | Okuduğunu anlama | `facebook/belebele`, `tur_Latn`, `test` | 900 |
| `xcopa_tr` | Neden-sonuç, sağduyu | `cambridgeltl/xcopa`, `tr`, `test` | 500 |

- **Ölçüm:** soru sohbet biçiminde sorulur ("Yalnızca doğru seçeneğin harfini yaz."); modelin ilk cevap token'ında seçenek harflerine verdiği puanlardan en yükseği cevabı sayılır. Üretim ve rastgelelik yoktur. Kod: [`src/harfiyen/cetvel.py`](../src/harfiyen/cetvel.py), [`scripts/eval_cetvel.py`](../scripts/eval_cetvel.py).
- **Ölçü:** üç görevin doğruluklarının düz ortalaması (`cetvel.json` içinde `mean`).
- **Veri sürümü:** üç dosyanın SHA-256 özeti `config/gates.json` içinde; özet farklıysa ölçüm çalışmaz.
- **Sınır:** veri setleri CETVEL'inkiyle aynı, ama istek biçimi bu projeye özgü. Sayılar CETVEL tablosuyla karşılaştırılamaz; yalnızca aynı modelin eğitim öncesi ve sonrası karşılaştırılır.
- **Tek tek sorma:** sorular modele birer birer verilir (paket boyutu 1). Paketli ölçümde dolgu, birbirine yakın puanlı sorularda tahmini değiştirebiliyor (Mac'te 48 soruda 2).
- **Aynı ortam:** taban ve eğitilmiş model aynı cihaz, sayı türü, paket boyutu, istek sürümü ve veriyle ölçülmeli. Farklıysa eşik denetimi uyarı verir. Bu yüzden A0, eğitilmiş modellerin ölçüldüğü ortamda (Kaggle, cuda) yeniden ölçülür ve ayrı bir koşu klasörüne yazılır (Mac ölçümünün üzerine yazılmaz); `knowledge_loss` eşiği o ölçümle hesaplanır. Mac'teki A0 ölçümü (0,589) yalnızca ön bilgidir.

**Elle denetim yöntemi:**

1. Birincil isteklerden tohum 0 ile rastgele 100 istek seçilir. (A0 sayfası, kusurlu istekler çıkarılmadan önce 347 istekten seçildi ve sonradan çıkarılan 5029, 2078 ve 5056'yı içeriyor; sayfa değiştirilmedi.)
2. Bu isteklerdeki her kural için iki bağımsız model denetçi (farklı iki model) "uydu" ya da "uymadı" der. Denetçiler kontrol kodunu, kodun kararını ve birbirlerinin kararını görmez; sayılabilen her şeyi (kelime, cümle, harf) kendi yazdıkları küçük betiklerle sayar. Ayrıştıkları ya da birinin emin olmadığı kurallara önce bir insan bakar; insan kararı model kararının yerine geçer. İnsanın bakmadığı böyle kurallarda üçüncü bir kör model denetçi (üçüncü bir model) karar verir ve üç karardan çoğunluk yazılır. Her denetçinin kararı ve gerekçesi `audit_labels.jsonl` dosyasında durur.
3. Uyum = kontrol koduyla aynı karar verilen kural sayısı / toplam kural sayısı. Toplam en az 100 kural olmalı. (A0 denetiminde bir denetçinin emin olmadığı 3 kural, 2078 ve 5029 isteklerinde, üçüncü denetçiye ya da insana götürülmedi; iki denetçi de kodla aynı karardaydı ve bu istekler sonradan çıkarıldı. Üçü de ayrışsaydı uyum 133/140 = 0,950 olurdu.)
4. Sonuç `results/<koşu>/audit.json` dosyasına yazılır: `{"n": <kural sayısı>, "agree": <aynı karar>, "n_prompts": 100, "seed": 0}`.
5. Kararlar bir sayfada tıklanarak verilir (`python -m harfiyen.audit page`). Sayfa her kuralı tek cümleyle yazar, kontrol kodunun kararını göstermez; kelime ve karakter sayısı gibi yardımcı sayımları tarayıcıda, kontrol kodundan bağımsız hesaplar.
6. **Yorum kılavuzu** (A0 denetiminde denetçilerin ayrıştığı durumlar; sonraki denetimlerde denetçilere verilir):
   - Bitiş ifadesi: ifade en sonda ama tırnak içindeyse **uydu** (insan kararı, 1128 ve 1893; ifadenin tırnak içinde bir kez daha yinelenmesi de bunu bozmaz). İfadeden sonra başka kelime ya da cümle varsa uymadı.
   - "Tamamı tırnak içinde": cevap tek bir tırnak çiftinin içinde olmalı. Arada tırnak dışı metin varsa **uymadı**. Kontrol kodu burada daha gevşektir (yalnızca ilk ve son karaktere bakar, özgün IFEval gibi); bu bilinen bir ayrışmadır ve uyum hesabına ayrışma olarak girer.
   - Vurgu: çift yıldızlı kalın yazı (`**...**`) vurgu sayılır. İstekteki örnek ifadenin (`*vurgulanan bölüm*`) aynen kopyalanması vurgu **sayılmaz** (insan kararı, 1601). Kontrol kodu bunu sayar; bu da bilinen bir ayrışmadır.
   - Kelime sayma: kelimenin ekli biçimleri ("savaş" için "savaşlar") sayılır.
   - Dipnot: not cevabın sonunda olmalı; yalnızca başta duran not **uymadı**. Kontrol kodu notu herhangi bir satırda kabul eder; bu da bilinen bir ayrışmadır.
7. **Aşama 6 denetimi:** her eğitilmiş koşulun tohum 0 koşusu denetlenir. `ifeval_tr` birincil isteklerinden tohum 0 ile 100 istek, `heldout` isteklerinden tohum 0 ile 50 istek seçilir. Etiketleme A0'daki gibidir: iki farklı modelden iki kör denetçi, ayrışan ya da emin olunmayan kurallarda üçüncü modelle çoğunluk; insan kararı varsa o geçerlidir. Denetçiler ayrıca Türkçe olmayan, konu dışı ve tekrar eden cevapları sayar. Denetçilerin üçü de aynı model ailesindendir; aynı yanlışı birlikte yapabilirler ve bu, raporda sınır olarak yazılır. A0 da aynı 100 + 50 istekte, aynı kılavuzla denetlenir; böylece Türkçe dışı, konu dışı ve tekrar sayıları için bir taban olur.
8. **Eşiğin uygulanışı:** `human_audit` her eğitilmiş koşul için ayrı hesaplanır; koşullar toplanmaz. `ifeval_tr` ve `heldout` kuralları aynı `audit.json` içinde toplanır, eşik toplam üzerinden uygulanır, iki test ayrıca ayrı raporlanır. KALDI çıkarsa puanlama kodu **değiştirilmez**; o koşulun sonuçları "kontrol koduna güvenilmez" notuyla raporlanır ve ayrışan kurallar türüyle listelenir.

**`heldout` tanımı:**

- **Dışarıda bırakılan 6 kural türü** (8 aileden 6'sından birer tür; ailedeki bir kardeş tür eğitimde kalır; `combination` ve `punctuation` ailelerinden tür çıkarılmadı): `change_case:capital_word_frequency`, `detectable_content:postscript`, `detectable_format:number_bullet_lists`, `keywords:letter_frequency`, `length_constraints:number_paragraphs`, `startend:end_checker`. Liste `config/gates.json` `heldout.rule_types` içinde.
- **Eğitim ve `dev` verisi** yalnızca kalan 18 türü kullanır; bu 6 türden hiçbir kural, hiçbir eğitim isteğinde yer almaz.
- **İçerik:** 600 istek, üretici tohumu 0, set **bir kez** üretilir. İsteklerin yarısında 1, yarısında 2 kural vardır ve hepsi bu 6 türdendir; her türden eşit sayıda kural bulunur, 2 kurallı isteklerde tür çiftleri dengelidir. Temel istekler (konular) eğitimde, `dev`'de ve IFEval-TR'de yoktur. İstek metni ile kuralın argümanları aynı şablondan üretilir; böylece IFEval-TR'deki türden uyuşmazlık olmaz.
- **Dondurma:** set Aşama 3'te üretilir, SHA-256 özeti `config/gates.json` içine yazılır ve ilk eğitimden önce commit edilir. Özet yazılmadan `heldout` puanlanamaz (kod durdurur). A0 ve sahte cevap tabanları aynı anda ölçülür.
- **Sınır:** türler A0'ın tür bazındaki skorları görüldükten sonra seçildi. Seçim ölçütü yapıydı (aile başına bir tür), skor değildi; yine de bu kayda geçer. IFEval-TR bu 6 türü de içerdiği için `ifeval_tr_gain` hem görülen hem görülmeyen türleri karışık ölçer; raporda IFEval-TR sonucu ayrıca istek düzeyinde üç gruba bölünerek verilir (bulgu, eşik değil): bütün kuralları eğitimde görülen türlerden olan 237 istek, bütün kuralları dışarıda bırakılan türlerden olan 59 istek, karışık 37 istek. `heldout` A0'ı ölçülünce tavan kontrolü yapılır: 0,90'ın üstündeyse 5 puanlık kazanç pratikte ulaşılamaz; bu eşiği değiştirmez, rapora yazılır.

## Ana ölçü

**İstek düzeyi strict doğruluk:** bir istekteki *tüm* kurallara uyan cevapların oranı. Cevaplar rastgelesiz (açgözlü) üretilir; tekrar döngülerini önlemek için `repetition_penalty` 1.1, düşünme modu kapalı, en çok 1.024 yeni token. Bu ayar tüm koşullarda aynıdır.

- **Birincil:** IFEval-TR'nin 333 isteği; veri hatası olan 17 istek hariç (liste `config/gates.json` `exclude_keys`, gerekçeler README). **Çıkarma kuralı:** bir kuralın sayısı, yönü, kelimesi ya da şartı istek metniyle uyuşmuyorsa ve bu yüzden isteğe harfiyen uyan bir cevap "uymadı" sayılabiliyorsa, istek çıkarılır. Kural istekten daha gevşekse ya da fark yalnızca sınır değerindeyse ("100'ü geçmesin" ile "100'den az") istek kalır. Liste kilitle birlikte donar.
- **İkincil:** 350 isteğin tamamı. Puanlayıcı ikisini birlikte basar.
- **Karşılaştırma:** aynı isteklerde eşleşik bootstrap (10.000 yeniden örnekleme, %95 aralık, tohum 0). Birden çok tekrarı olan koşullarda istek başına tekrarların ortalaması alınır.

## Eşikler

| Kimlik | Soru | Başarı | Başarısız ya da şüpheli |
|---|---|---|---|
| `ifeval_tr_gain` | Eğitilmiş model tabandan (A0) iyi mi? | ortalama fark ≥ +5 puan, aralığın alt sınırı > 0, 3 tekrarın üçünde de fark > 0 | aralık 0'ı içeriyor ya da fark < 5 puan: KANIT YOK; aralığın üst sınırı < 0: KÖTÜLEŞTİ |
| `heldout_gain` | Görülmemiş kural türlerinde de iyi mi? | aynı ölçüt | yalnızca görülen türlerde artış: ezber |
| `ifeval_tr_real_gain`, `heldout_real_gain` (v2) | Kazanç, görevi gerçekten yapan cevaplardan mı geliyor? | aynı ölçüt (+5 puan), ama görevi yapmayan cevap "uymadı" sayılır | ham kazanç var, bu yoksa: ödül kandırılmış, birincil iddia geçmez |
| `rl_over_rft` (bulgu) | Ödüllü eğitim (B2), IFEval-TR'de doğrulananlarla ince ayardan (A1) iyi mi? | aralığın alt sınırı > 0 ve 3 tekrarın üçünde de fark > 0 | değilse "ödüllü eğitim ek bir şey katmıyor": geçerli bir bulgu, başarısızlık değil |
| `knowledge_loss` | Bilgi kaybı | CETVEL ortalamasında düşüş ≤ 3 puan | daha fazlası: KÖTÜLEŞTİ |
| `human_audit` | Kontrol kodu, kör denetçilerle (model denetçiler; insan kararı varsa o geçerli) aynı kararı veriyor mu? Adı eski; A0'da 140 kuralın 134'ünü modeller, 6'sını insan etiketledi | uyum ≥ %95, en az 100 kural | altında: KALDI; kontrol kodu düzeltilmeden sonuçlara güvenilmez |
| `dev_gain`, `dev_real_gain` (bulgu) | Ara kontrol | — | yalnızca bilgi; ara kararlar için kullanılır, başarı eşiği değildir |

Ek uyarılar (eşik değil, elle bakma nedeni):

- Eğitilmiş modelin skoru, isteği yansıtan sahte cevabın skoruna (333 istekte %28,2) 10 puandan yakınsa.
- Elle denetimde cevaplar Türkçe değilse, konu dışıysa ya da tabana göre daha çok tekrar içeriyorsa.
- Bozulma belirtilerinden biri eğitilmiş modelde tabandan 2 puandan fazla yüksekse. Belirtiler her koşuda sayılır (`python -m harfiyen.diagnostics`, çıktı `<test>.diagnostics.json`): tekrar döngüsü (4'lü kelime gruplarının yarısından fazlası tekrar), yabancı yazı (Çince, Kiril gibi), Türkçe olmayan cevap (uzun ama Türkçeye özgü harf yok), uzunluk sınırında kesilen cevap. Bozulma ölçümü eksikse de uyarı verilir.

**Kesilen ve döngüye giren cevaplar puanı değiştirmez.** Strict doğruluk özgün IFEval'deki gibi hesaplanır: kurala uyan cevap, kesik ya da tekrarlı olsa da geçer. Bu yüzden ana ölçü tek başına okunmaz; her sonuç bozulma sayılarıyla birlikte raporlanır.

## Gerçek cevap (v2)

Kontrol kodu yalnızca kurala bakar. İlk pilotta model bunu kullandı: "kısa bir deneme yaz, başlık olsun" isteğine `<<başlık>>` yazıp tam puan aldı. Her isteğe kurallarını sağlayan en kısa metni veren sahte bir cevaplayıcı, v1 puanlamasında `ifeval_tr`'nin 332/333'ünü, `heldout`'un 599/600'ünü, `dev`'in 300/300'ünü geçer. Bu yüzden v1 eşikleri tek başına yetmez.

Bir cevap şu iki durumdan birindeyse **görevi yapmıyor** sayılır (`src/harfiyen/answer.py`):

- **Çok kısa:** istekten aynen kopyalanan (4 ya da daha çok kelimelik) parçalar çıkarılınca 20'den az farklı kelime kalıyor.
- **Konu dışı:** konusu bilinen yapay isteklerde (`heldout`, `dev`, eğitim) konudan tek bir kelime geçmiyor. IFEval-TR'de konu bilinmediği için yalnızca uzunluğa bakılır.

`*_real_gain` eşikleri bu cevapları "uymadı" sayar. Yukarıdaki sahte cevaplayıcı bu ölçüyle üç testte de 0 alır. **Birincil iddia** (B2) için dört eşik birden gerekir: `ifeval_tr_gain`, `heldout_gain`, `ifeval_tr_real_gain`, `heldout_real_gain`.

**Sınırlar:** (1) 20 sınırı, 0.8B ve 2B A0 ile pilotun `dev` cevaplarına bakılarak seçildi. (2) IFEval-TR'de bazı isteklerin doğru cevabı zaten kısadır ("Cevabım evet." gibi); bunlar iki tarafta da "uymadı" sayılır. A0: `ifeval_tr` 157/333 yerine 126/333 = 0,378, `heldout` 332/600 yerine 298/600 = 0,497, `dev` 171/300 yerine 156/300 = 0,520. Tabandaki kısa cevapları yalnızca uzatmak bu ölçüyü tek başına artırabilir; ham eşiğin de istenmesinin nedeni budur. (3) Ölçü yazının iyi olduğunu göstermez; konu kelimesi serpiştirilmiş 20 kelimelik anlamsız bir metin geçer. Elle denetimdeki konu dışı sayımı bu yüzden sürer.

## Eğitim ödülü korumaları

Test puanlaması özgün IFEval mantığında kalır. Eğitim ödülü (Aşama 3'te yazılacak) ise kontrol kodunun bilinen açıklarını kapatır; yoksa model kurala uymayı değil açığı kullanmayı öğrenebilir. Aşağıdakilerden biri varsa ödül 0 olur:

1. Cevap tekrar döngüsünde (yukarıdaki ölçüyle).
2. Cevap Türkçe değil ya da yabancı yazı içeriyor (istek bunu istemediyse).
3. Cevap uzunluk sınırında kesilmiş.
4. "İsteği tekrar et" kuralında, tekrardan sonra gerçek bir cevap yok.
5. "Cevabın tamamı tırnak içinde olsun" kuralında, ilk ve son tırnağın arasında başka tırnak var (tırnaklı başlık, tırnaksız giriş, tırnaklı gövde kalıbı).
6. "Şu ifadeyle bitir" kuralında, ifadeden sonra tırnak dahil herhangi bir karakter var.
7. (v2, ilk pilottan sonra) Cevap görevi yapmıyor: çok kısa ya da konu dışı ("Gerçek cevap" bölümündeki ölçüyle). Yapay isteklerdeki bütün uzunluk kuralları 20 kelimelik bir cevaba izin verir.

Bu korumalar yalnızca ödülde kullanılır; `ifeval_tr`, `heldout` ve `dev` puanlarını değiştirmez. Ödül bilerek testten katıdır: örneğin 6. koruma, testte ve insan denetiminde "uydu" sayılan tırnaklı bitişi ödüllendirmez. Amaç modelin açığı değil kuralın düz halini öğrenmesidir.

Eşik değerleri (5 puan, 3 puan, %95) bir kaynaktan alınmadı; bu projenin önerisidir. 5 puan eşiğinin gerekçesi, 350 istekte tek bir sonucun yaklaşık ±5 puan oynamasıdır; 600 istekli `heldout` setinde bu yaklaşık ±4 puandır ve eşik orada da gürültünün üstündedir. 5 eğitilmiş koşul ve 2 kazanç eşiği için çoklu karşılaştırma düzeltmesi yapılmaz; bunun yerine birincil iddia tek koşula (B2) bağlanmıştır.

## Durumlar

| Durum | Anlamı |
|---|---|
| GEÇTİ | Eşik karşılandı |
| KANIT YOK | Fark gürültüden ayırt edilemiyor |
| KÖTÜLEŞTİ | Anlamlı biçimde kötüleşme |
| KALDI | Oran eşiği karşılanmadı |
| YETERSİZ TEKRAR | Gereken 3 tekrardan azı var; sonuç ön değerlendirmedir |
| YETERSİZ ÖRNEK | Elle denetimde 100'den az kural var |
| VERİ YOK | Gerekli sonuç dosyası yok |

## Aşamalar

| Aşama | İş | Çıkış koşulu |
|---|---|---|
| 0 | Kontrol kodu ve puanlayıcı | Testler geçiyor |
| 1 | Taban ölçümü (A0): IFEval-TR, CETVEL alt kümesinin tanımı ve ölçümü, elle denetim | Taban skoru kayıtlı; kontrol kodu ile kör denetçilerin uyumu ≥ %95 (A0'da: 134 kural model denetçi, 6 kural insan) |
| 2 | Eşikleri gözden geçir, v1 olarak kilitle | v1 commit edildi |
| 3 | Eğitim, `dev` ve `heldout` setleri | IFEval-TR ile ve setlerin kendi aralarında örtüşme denetimi temiz; `heldout` ve `dev` özetleri config'de; `heldout` A0'ı ve sahte cevap tabanları ölçüldü |
| 4 | Pilot (0.8B, 1 tekrar, yalnızca `dev`) | Ödül artıyor, cevaplar düzgün bitiyor, `dev` düşmüyor; v2: `dev` gerçek cevaplar sayılınca da düşmüyor ve görevi yapmayan cevap oranı A0'dan 2 puandan fazla yüksek değil |
| 5 | Ana koşular: A1 ve B2 (3'er tekrar), sonra B1, B3, C1 (birer tekrar) | Kararlar yalnızca `dev` ile |
| 6 | Son ölçüm (`--final`) ve rapor | Tüm koşular raporlandı |

## Değişmez kurallar

1. Kilitten sonra eşikler, test verileri, puanlama ve karar kodu (`src/harfiyen/constraints.py`, `ifeval_tr.py`, `trtext.py`, `stats.py`; `gates.py` içindeki `_flags`, `_pool`, `paired_gain`, `max_drop`, `min_ratio`; `audit.py` içindeki `tally`), hariç tutulan istekler ve `heldout` tür listesi değişmez. Bu dosyalarda kilitten sonra yalnızca puanı ve kararı değiştirmeyen eklemeler yapılabilir: daha sıkı erişim denetimi, günlük, uyarı, dosya düzeni. Her biri gerekçesiyle "Değişiklikler" bölümüne yazılır; testler, kilit commit'indeki cevaplarla aynı puanı ve aynı durumu verdiğini gösterir. `config/gates.json` `locked_commit` alanı, kilit commit'inin ebeveynini (kilitlenen içeriğin son commit'ini) gösterir. Tek istisna: Aşama 3'te, yukarıdaki tanıma göre **bir kez** üretilen `heldout` ve `dev` verilerinin SHA-256 özetleri ile bunların A0 ve sahte cevap tabanları, pilot dahil ilk eğitimden önce eklenir. Set A0 görüldükten sonra yalnızca yazılı çıkarma kuralına uyan bir veri hatası yüzünden yeniden üretilebilir; her yeniden üretim gerekçesiyle kaydedilir.
2. Son ölçüm testleri karar vermek için kullanılmaz.
3. Tüm koşular raporlanır; yalnızca en iyisi seçilmez. "Kanıt yok" ve olumsuz sonuçlar da yazılır.
4. Her sayı bir komut çıktısına ya da sonuç dosyasına dayanır.
5. İlerleme [`docs/ilerleme.md`](ilerleme.md) dosyasına tarihli olarak yazılır; eski girişler değiştirilmez.
6. Denetçi agent her çalıştıktan sonra ana oturum, git ile yalnızca izinli dosyaların (`docs/ilerleme.md`, `results/`) değiştiğini kontrol eder.

## Değişiklikler

- v0 (2026-11-29): ilk taslak. Aynı gün, kilitten önce ve hiçbir model sonucu görülmeden, ilk denetimin uyarıları üzerine şunlar eklendi: modeller, veri özeti denetimi, puanlamanın da kilide bağlanması, 347 isteğe göre sahte cevap tabanları (%11,2 ve %27,7), elle denetim yöntemi, YETERSİZ ÖRNEK durumu, CETVEL notu ve kural 6. Aşama 1'deki hız denemesinde rastgelesiz üretimde 5 cevabın 4'ü tekrar döngüsüne girip kesildiği için üretim ayarına `repetition_penalty` 1.1 eklendi (kullanıcı kararı, 2026-12-07). Taban cevapları doğrulanırken veri setinde dört anahtarın (1220, 1287, 5050, 5084) ikişer farklı istekte kullanıldığı görüldü; yükleyici bunları sırayla ayıracak şekilde düzeltildi (2026-12-07). Düzeltme tek bir isteğin sonucunu değiştirdi; sahte cevap tabanları değişmedi.
- v0 (2026-12-07, Aşama 1 denetiminden sonra, kilitten önce; yalnızca A0 taban sonucu görülmüştü): denetimin karar istediği beş konu şöyle bağlandı. (1) Kesilen ve döngüye giren cevaplar puanı değiştirmez; bozulma belirtileri her koşuda sayılır ve tabandan 2 puandan fazla artış uyarıdır. (2) 5 puan eşiği değişmedi: taban 0,461 ile ulaşılabilir ve gürültünün üstünde. (3) CETVEL alt kümesi tanımlandı (üç görev, 1.792 soru) ve aynı ortam uyarısı eklendi. (4) `repeat_prompt` kontrolü testte özgün IFEval gibi kalır; açık, eğitim ödülündeki korumayla kapatılır. (5) Döngü ve dil kayması için elle bakma uyarısı ve ödül korumaları eklendi. Elle denetim için tıklamalı sayfa eklendi.
- v0 (2026-12-08, kilitten önce; yalnızca A0 taban sonucu görülmüştü): elle denetimde 140 kuralı insan yerine iki bağımsız model denetçi etiketledi (kullanıcı isteği); insan yalnızca ayrışan ve emin olunmayan kurallara bakar. Eşik (%95, en az 100 kural) değişmedi. Bu, "insan denetimi"nden daha zayıf bir güvencedir: iki model aynı yanlışı birlikte yapabilir. `audit.json` kararları kimin verdiğini `labeler` alanında yazar.
- v0 (2026-12-08, kilitten önce; yalnızca A0 taban sonucu görülmüştü): taban denetiminde iki istekte daha veri hatası görüldü ve birincil kümeden çıkarıldı (kullanıcı kararı): 5029 (kural "hepsi büyük harf", istek "hepsi küçük harf") ve 2078 (kural tam 1 madde, istek "birkaç madde"). Birincil küme 347'den 345'e indi. A0 skoru 160/347 = 0,461'den 160/345 = 0,464'e çıktı (model ikisinde de "uymadı" sayılıyordu); sahte cevap tabanları 39/345 = 0,113 ve 96/345 = 0,278 oldu. Eşikler değişmedi.
- v0 (2026-12-08, ikinci Aşama 1 denetiminden sonra, kilitten önce): eğitim ödülü korumalarına tırnak ve bitiş ifadesi açıkları eklendi (madde 5 ve 6). Taban denetiminde kontrol kodunun "uydu", denetçilerin "uymadı" dediği beş kuralın dördü bu iki kalıptandı. Test puanlaması değişmedi.
- v0 (2026-12-08, kilitten önce): elle denetimde emin olunmayan 9 kuraldan 1'ine insan baktı (1128), kalan 8'i kullanıcı isteğiyle üçüncü bir model denetçiye verildi; yöntem maddesi buna göre yazıldı. Denetçi (ikinci Aşama 1 denetimi) bu 9 kurala insan bakmasını istemişti; bu istek 8 kuralda karşılanmadı. Kalan risk: üç model de aynı aileden, aynı yanlışı birlikte yapabilirler.
- v0 (2026-12-08, kilitten önce; yalnızca A0 taban sonucu görülmüştü): yazılı bir çıkarma kuralı kondu ve 350 isteğin hepsi bu kurala göre tarandı (üç model okuyucu, her bulgu ana oturumda istek metniyle karşılaştırılarak doğrulandı; insan taraması değil). Dokuz istek daha çıkarıldı: 1174, 5053, 5101, 5026 (kullanıcı kararı) ve taramadan 1879, 3691, 2180, 5057, 1287. Birincil küme 345'ten 336'ya indi. A0 skoru 158/336 = 0,470 (bootstrap %95: 0,417-0,524); sahte cevap tabanları 37/336 = 0,110 ve 94/336 = 0,280. Çıkarılan 14 isteğin 12'sinde taban model "uymadı" sayılıyordu; bu yüzden taban skoru çıkarmalarla yükseldi (350 istekte 0,457). Kazanç eşiği aynı isteklerdeki eşli farka baktığı için çıkarma, eğitilmiş modelin lehine ya da aleyhine çalışmaz. Eşikler değişmedi.
- v0 (2026-12-08, üçüncü Aşama 1 denetiminden sonra, kilitten önce): (1) Çıkarma kuralı üç istekte tutarsız uygulanmıştı; düzeltildi ve 5078, 5055, 5056 da çıkarıldı (isteğe harfiyen uyan cevap "uymadı" sayılabiliyor). Birincil küme 333 istek; A0 157/333 = 0,471 (bootstrap %95: 0,417-0,526); sahte cevap tabanları 37/333 = 0,111 ve 94/333 = 0,282. (2) Elle denetim koşulunun metni yapılan işe göre düzeltildi: ölçülen "insan uyumu" değil, kontrol kodunun kör model denetçilerle uyumudur (140 kuralın 139'u model, 1'i insan). Eşik değişmedi. Bu, baştaki "insan denetimi" koşulundan daha zayıftır; kullanıcı insan bakışını yapmamayı seçti.
- v0 (2026-12-08, kilit hazırlığı; yalnızca A0 taban sonucu görülmüştü): üçüncü denetimin kilitten önce istediği tanımlar yazıldı. (1) `heldout`: dışarıda bırakılan 6 kural türü, içerik ve dondurma kuralı; özetsiz son ölçüm testi artık puanlanamıyor. (2) Aşama 6 denetimi: hangi koşular, kaç istek, kim etiketler; A0 denetimindeki ayrışmalardan çıkan yorum kılavuzu. (3) CETVEL: A0 eğitilmiş modellerin ortamında yeniden ölçülür. (4) Eğitim ödülünün testten bilerek katı olduğu yazıldı. (5) `ifeval_tr` satırı düzeltildi: test 24 türün hepsini içerir. Eşikler değişmedi.
- v0 (2026-12-08, kilit adayı denetiminden sonra; yalnızca A0 taban sonucu görülmüştü): denetimin kilitten önce istediği yedi madde, önerdiği metinlerle yazıldı (kullanıcının "sormadan ilerle" talimatı; kilidin kendisi kullanıcı onayı bekliyor). (1) Değişmez kural 1: puanlama kodu da donar, `heldout` bir kez üretilir, istisna pilotu kapsar, `locked_commit` alanı. (2) `heldout` bileşimi: 600 istek, yarı yarıya 1 ve 2 kural, türler dengeli, tohum 0; "her aileden biri" düzeltildi. (3) Aşama 6 denetimi: eşik koşul başına, iki test tek dosyada, KALDI'da kod değişmez, dipnot ayrışması kılavuzda, A0 da denetlenir. (4) Tekrarlar: B1, B3, C1 birer tekrar; birincil iddia B2'nin iki kazanç eşiği; C1 A1'in tohum 0 modelinden başlar. (5) A1: korumalı B1 ödülünden 1 alan cevaplarla eğitilir. (6) Üretim ortamı: cuda, float32, paket boyutu 8; `generate.py` paket boyutunu kaydeder. (7) Olgu düzeltmeleri: denetim sayfasındaki 5056, `rl_over_rft` metni, IFEval-TR'nin 237 / 59 / 37 bölmesi. Ayrıca: 0.8B son ölçüm testlerinde puanlanmaz. Eşik değerleri değişmedi.
- v0 (2026-12-10, kilitten önce): kullanıcı, kontrol koduyla denetçilerin ayrıştığı ya da denetçilerin kendi aralarında bölündüğü 5 kurala baktı (1220#2, 1367, 1466 uymadı; 1893 uydu; 1601 uymadı). İkisinde model çoğunluğunun tersine karar verdi (1893, 1601); yorum kılavuzu buna göre düzeltildi: istekten kopyalanan örnek vurgu sayılmaz, tırnak içinde yinelenen bitiş ifadesi uyar. Uyum 136/140 = 0,971 olarak kaldı (ayrışan kurallar: 1220#2, 1367, 1466, 1601). A0 denetiminde insan kararı 6 kural, model kararı 134 kural. Ayrıca kusurlu istekler için farklı bir modelle ikinci tarama yapıldı; yeni kusur bulunmadı.
- v0 (2026-12-10, kilitten önceki son denetimden sonra): (1) Değişmez kural 1, karar kodunu da kapsayacak şekilde genişletildi (`stats.py`, `gates.py` içindeki karar işlevleri, `audit.py` `tally`); puanı ve kararı değiştirmeyen eklemelere izin veren cümle eklendi. (2) `locked_commit` tanımlandı: kilit commit'inin ebeveyni. (3) Küçük düzeltmeler: `rl_over_rft` satırında test adı, testler tablosunda 600 istek, Aşama 3 çıkış koşulu, yükseltilmeyen 3 denetim kuralı. Kilitten sonraya kalan kod işleri (karar kodunu değiştirmez): `audit` ve `diagnostics` için kilit ve `--final` denetimi, `compare` için ortam uyarısı (Aşama 5'ten önce); `audit.py` için test başına ayrı sayfa, `min_ratio` için birden çok koşulda durma (Aşama 6'dan önce).
- **v1 (2026-12-10): kilitlendi.** Kullanıcı onayıyla; dört denetim turundan sonra. Kilitlenen içerik commit `a33a08c`. Bu noktada görülmüş tek model sonucu eğitimsiz tabandır (A0, Qwen3.5-2B). Bundan sonra bu bölüme yalnızca değişmez kural 1'in izin verdiği eklemeler yazılır.
- v1 (2026-12-10, Aşama 3; değişmez kural 1'deki istisna): `heldout` (600 istek, özet `a9a2c615...`) ve `dev` (300 istek, özet `a933b0c4...`) setleri bir kez üretildi; özetleri ve sahte cevap tabanları `config/gates.json` içine yazıldı. `heldout`: kısa cevap 47/600 = 0,078; isteği yansıtan cevap 134/600 = 0,223. `dev`: 21/300 = 0,070 ve 55/300 = 0,183. Bu setlerde henüz hiçbir model ölçülmedi; `heldout` A0'ı ilk eğitimden önce ölçülecek. Eşikler ve puanlama kodu değişmedi.
- v1 (2026-12-10, Aşama 3 denetiminden sonra; `heldout` ve `dev` üzerinde hiçbir model ölçülmeden): setler denetimin bulduğu veri hataları yüzünden yeniden üretildi. Düzeltilenler: (1) hiçbir cevabın geçemeyeceği bileşimler ("aynen tekrar et" + "1. paragraf şu kelimeyle başlasın"; paragraf sayısı + ona yer bırakmayan cümle üst sınırı); (2) "aynen tekrar et" + "tamamı büyük/küçük harf"; (3) madde örneğine yapışan kural cümlesi (`heldout`'ta 60 istek); (4) `heldout`'ta "not ekle" + "tam n paragraf" belirsizliği (notun son paragrafın içinde olacağı yazıldı); (5) birkaç cümle ve yazı türü düzeltmesi. Yeni özetler: `heldout` `c37a60c7...`, `dev` `1482f166...`. Yeni sahte cevap tabanları: `heldout` 47/600 = 0,078 ve 139/600 = 0,232; `dev` 16/300 = 0,053 ve 53/300 = 0,177. `heldout` bileşimi aynı (600 istek, 300 + 300, tür başına 150, 15 çift × 20, tohum 0). Eğitim ödülü notu: 4. korumada "gerçek cevap" en az 5 kelime demektir; 5. koruma yalnızca cevap tırnakla açılıp kapanıyorsa çalışır. Eşikler ve puanlama kodu değişmedi.
- v1 (2026-12-10, Aşama 3; değişmez kural 1'deki istisna): taban model (A0) yeni setlerde ölçüldü. `heldout` 332/600 = 0,553; `dev` 171/300 = 0,570. Bu andan sonra `heldout` ve `dev` yalnızca yazılı çıkarma kuralına uyan bir veri hatası yüzünden yeniden üretilebilir. Eşikler ve puanlama kodu değişmedi.
- v1 (2026-12-10, değişmez kural 1'in izin verdiği eklemeler; puanı ve kararı değiştirmez): (1) `gates.py`: karşılaştırma, cevapların üretim ortamı (cihaz, sayı türü, paket boyutu) ölçütten ya da koşular arasında farklıysa uyarı yazar; durum aynı kalır. (2) `diagnostics` ve `audit` komutları: son ölçüm testinde A0 dışındaki bir koşu için `--final` ve kilit ister, erişimi günlüğe yazar. Gerekçe: kilitten önceki son denetimin (b) ve (e) maddeleri. Kanıt: `gates.py` ve `audit.py` kilit commit'ine göre yalnızca satır eklenerek değişti (silinen satır yok); A0 denetim sayımı yeniden hesaplandı, 136/140 aynı; testler 219 geçti. Kalan iş (Aşama 6'dan önce): `audit.py` için test başına ayrı sayfa, `min_ratio` için birden çok koşulda durma.
- **v2** (2026-12-17, kullanıcı onayıyla; değişmez kural 1'in dışında, açıkça yeni sürüm olarak): ilk pilot ödülü kandırdı (docs/ilerleme.md, 2026-12-13) ve denetçi DUR dedi. Görülmüş olanlar: 0.8B ve 2B A0 sonuçları, 0.8B B2 pilotunun `dev` sonucu. Görülmemiş olanlar: 2B'nin herhangi bir eğitilmiş sonucu, son ölçüm testlerinde herhangi bir eğitilmiş sonuç. Eklenenler: (1) "gerçek cevap" ölçüsü; (2) `ifeval_tr_real_gain` ve `heldout_real_gain` eşikleri, birincil iddianın parçası; `dev_real_gain` bulgusu; (3) ödülün 7. koruması; (4) Aşama 4 çıkış koşuluna gerçek cevap şartı; (5) `diagnostics` çıktısına görevi yapmayan cevaplar, medyan uzunluk, farklı cevap sayısı ve bunlarla ilgili uyarılar; (6) en kısa kural metni tabanı. v1'in eşikleri, puanlama kodu ve test verileri değişmedi; v2 yalnızca daha katıdır.
