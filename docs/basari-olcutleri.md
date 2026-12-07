# Başarı ölçütleri

**Sürüm:** v0, taslak (2026-11-29)  
**Kilit:** yok

Bu taslak, taban ölçümünden (Aşama 1) sonra gözden geçirilip **v1** olarak kilitlenecek. Kilit ilk eğitimden önce yapılır; taban skoru dışında hiçbir sonuç (pilot, eğitim) görülmeden. Kilitten sonra hiçbir eşik değişmez. v0'dan v1'e yapılan her değişiklik, gerekçesiyle en alttaki "Değişiklikler" bölümüne yazılır.

Makine okunur kopya: [`config/gates.json`](../config/gates.json). Eşik denetim kodu ([`src/harfiyen/gates.py`](../src/harfiyen/gates.py)) bu dosyayı okur. İki dosyadaki sayılar aynı olmalı.

## Koşullar

| Kod | Anlamı |
|---|---|
| A0 | Eğitimsiz taban model |
| A1 | Doğrulananlarla ince ayar: model her isteğe 8 cevap yazar, kontrolden geçenlerle eğitilir |
| B1 | Ödüllü eğitim (GRPO), ödül: tüm kurallara uydu mu (1 ya da 0) |
| B2 | Ödüllü eğitim (GRPO), ödül: uyulan kuralların oranı |
| B3 | B2, İngilizce mantıklı (`naive`) kontrol koduyla |
| C1 | Önce A1, sonra B2 |

**Modeller:** pilot ve ilk denemeler `Qwen/Qwen3.5-0.8B`, ana koşular `Qwen/Qwen3.5-2B`. Her model için ayrı bir A0 ölçülür; eğitilmiş bir koşu yalnızca kendi modelinin A0'ıyla karşılaştırılır.

## Testler ve ne zaman bakıldıkları

| Test | Ne için | Ne zaman |
|---|---|---|
| `dev`: geliştirme seti (eğitimde olmayan temel istekler, eğitim kural türleri) | Ara kararlar: pilot, kontrol noktası, ayar | Her zaman |
| `ifeval_tr`: IFEval-TR, 350 istek | Son ölçüm, görülen kural türleri | A0 taban ölçümü ve Aşama 6 |
| `heldout`: eğitimden çıkarılan kural türleri, en az 500 istek | Son ölçüm, genelleme | Aşama 6 |
| `cetvel`: CETVEL alt kümesi | Bilgi kaybı | A0 ve Aşama 6 |
| Elle denetim | Kontrol kodu insanla aynı kararı veriyor mu, cevaplar bozuluyor mu | A0 ve Aşama 6 |

Son ölçüm testleri (`ifeval_tr`, `heldout`) için kod şunları zorlar:

- Eğitilmiş koşuların (A0 dışı) cevapları yalnızca `--final` ile ve ölçütler kilitliyken puanlanır ve karşılaştırılır.
- Koşusuz deneme puanlaması yalnızca `--adhoc` ile yapılır.
- Her puanlama ve karşılaştırma `results/test_erisim_gunlugu.jsonl` dosyasına yazılır.

**Veri sürümü:** IFEval-TR veri dosyasının SHA-256 özeti `config/gates.json` içinde kayıtlı (`fb267a55...`). Özet farklıysa puanlayıcı çalışmaz.

**CETVEL alt kümesi:** henüz tanımlı değil. Aşama 1'de, v1 kilidinden önce belirlenir.

**Elle denetim yöntemi:**

1. Birincil 347 istekten tohum 0 ile rastgele 100 istek seçilir.
2. Bu isteklerdeki her kural için bir insan "uydu" ya da "uymadı" der, kontrol kodunun kararını görmeden.
3. Uyum = kontrol koduyla aynı karar verilen kural sayısı / toplam kural sayısı. Toplam en az 100 kural olmalı.
4. Sonuç `results/<koşu>/audit.json` dosyasına yazılır: `{"n": <kural sayısı>, "agree": <aynı karar>, "n_prompts": 100, "seed": 0}`.

## Ana ölçü

**İstek düzeyi strict doğruluk:** bir istekteki *tüm* kurallara uyan cevapların oranı. Cevaplar rastgelesiz (açgözlü) üretilir; tekrar döngülerini önlemek için `repetition_penalty` 1.1, düşünme modu kapalı, en çok 1.024 yeni token. Bu ayar tüm koşullarda aynıdır.

- **Birincil:** IFEval-TR'nin 347 isteği; veri hatası olan 1012, 2395 ve 5116 hariç.
- **İkincil:** 350 isteğin tamamı. Puanlayıcı ikisini birlikte basar.
- **Karşılaştırma:** aynı isteklerde eşleşik bootstrap (10.000 yeniden örnekleme, %95 aralık, tohum 0). Birden çok tekrarı olan koşullarda istek başına tekrarların ortalaması alınır.

## Eşikler

| Kimlik | Soru | Başarı | Başarısız ya da şüpheli |
|---|---|---|---|
| `ifeval_tr_gain` | Eğitilmiş model tabandan (A0) iyi mi? | ortalama fark ≥ +5 puan, aralığın alt sınırı > 0, 3 tekrarın üçünde de fark > 0 | aralık 0'ı içeriyor ya da fark < 5 puan: KANIT YOK; aralığın üst sınırı < 0: KÖTÜLEŞTİ |
| `heldout_gain` | Görülmemiş kural türlerinde de iyi mi? | aynı ölçüt | yalnızca görülen türlerde artış: ezber |
| `rl_over_rft` (bulgu) | Ödüllü eğitim (B2), doğrulananlarla ince ayardan (A1) iyi mi? | aralığın alt sınırı > 0 | değilse "ödüllü eğitim ek bir şey katmıyor": geçerli bir bulgu, başarısızlık değil |
| `knowledge_loss` | Bilgi kaybı | CETVEL ortalamasında düşüş ≤ 3 puan | daha fazlası: KÖTÜLEŞTİ |
| `human_audit` | Kontrol kodu insanla aynı kararı veriyor mu? | uyum ≥ %95, en az 100 kural | altında: KALDI; kontrol kodu düzeltilmeden sonuçlara güvenilmez |
| `dev_gain` (bulgu) | Ara kontrol | — | yalnızca bilgi; ara kararlar için kullanılır, başarı eşiği değildir |

Ek uyarılar (eşik değil, elle bakma nedeni):

- Eğitilmiş modelin skoru, isteği yansıtan sahte cevabın skoruna (347 istekte %27,7) 10 puandan yakınsa.
- Elle denetimde cevaplar Türkçe değilse, konu dışıysa ya da tabana göre daha çok tekrar içeriyorsa.

Eşik değerleri (5 puan, 3 puan, %95) bir kaynaktan alınmadı; bu projenin önerisidir. 5 puan eşiğinin gerekçesi, 350 istekte tek bir sonucun yaklaşık ±5 puan oynamasıdır.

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
| 1 | Taban ölçümü (A0): IFEval-TR, CETVEL alt kümesinin tanımı ve ölçümü, elle denetim | Taban skoru kayıtlı; elle denetimde kontrol kodu ile insan uyumu ≥ %95 |
| 2 | Eşikleri gözden geçir, v1 olarak kilitle | v1 commit edildi |
| 3 | Eğitim, `dev` ve `heldout` setleri | IFEval-TR ile örtüşme denetimi temiz |
| 4 | Pilot (0.8B, 1 tekrar, yalnızca `dev`) | Ödül artıyor, cevaplar düzgün bitiyor, `dev` düşmüyor |
| 5 | Ana koşular: A1 ve B2 (3'er tekrar), sonra B1, B3, C1 | Kararlar yalnızca `dev` ile |
| 6 | Son ölçüm (`--final`) ve rapor | Tüm koşular raporlandı |

## Değişmez kurallar

1. Kilitten sonra eşikler, testler ve hariç tutulan istekler değişmez.
2. Son ölçüm testleri karar vermek için kullanılmaz.
3. Tüm koşular raporlanır; yalnızca en iyisi seçilmez. "Kanıt yok" ve olumsuz sonuçlar da yazılır.
4. Her sayı bir komut çıktısına ya da sonuç dosyasına dayanır.
5. İlerleme [`docs/ilerleme.md`](ilerleme.md) dosyasına tarihli olarak yazılır; eski girişler değiştirilmez.
6. Denetçi agent her çalıştıktan sonra ana oturum, git ile yalnızca izinli dosyaların (`docs/ilerleme.md`, `results/`) değiştiğini kontrol eder.

## Değişiklikler

- v0 (2026-11-29): ilk taslak. Aynı gün, kilitten önce ve hiçbir model sonucu görülmeden, ilk denetimin uyarıları üzerine şunlar eklendi: modeller, veri özeti denetimi, puanlamanın da kilide bağlanması, 347 isteğe göre sahte cevap tabanları (%11,2 ve %27,7), elle denetim yöntemi, YETERSİZ ÖRNEK durumu, CETVEL notu ve kural 6. Aşama 1'deki hız denemesinde rastgelesiz üretimde 5 cevabın 4'ü tekrar döngüsüne girip kesildiği için üretim ayarına `repetition_penalty` 1.1 eklendi (kullanıcı kararı, 2026-12-07). Taban cevapları doğrulanırken veri setinde dört anahtarın (1220, 1287, 5050, 5084) ikişer farklı istekte kullanıldığı görüldü; yükleyici bunları sırayla ayıracak şekilde düzeltildi (2026-12-07). Düzeltme tek bir isteğin sonucunu değiştirdi; sahte cevap tabanları değişmedi.
