# İlerleme günlüğü

Aşama aşama ne yapıldığı, ölçülen sonuçlar ve verilen kararlar. Girişleri `basari-denetcisi` agent'ı ekler; eski girişler değiştirilmez. Ölçütler: [basari-olcutleri.md](basari-olcutleri.md).

## 2026-11-29: Aşama 0 çıkış denetimi

**Aşama:** 0 (kontrol kodu ve puanlayıcı). Ölçütler `v0-taslak`, kilit yok. `results/` klasörü yok; hiçbir model çalıştırılmadı, kayıtlı koşu yok. Kod: HEAD `ce21386`, Aşama 0 dosyaları henüz commit edilmemiş.

Not: agent yüklenemediği için bu giriş, aynı talimatları uygulayan bir alt agent tarafından yazıldı. Yazma kancası etkin değildi; yazma sınırına elle uyuldu, yalnızca bu dosya değişti.

**Ne ölçüldü:**

- Testler: `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider` → `144 passed`; kalan ya da atlanan yok (veri dosyası var, veriye bağlı testler de koştu).
- Durum: `PYTHONPATH=src .venv/bin/python -m harfiyen.gates status` → `ölçütler: v0-taslak | kilit: HAYIR`, `koşu yok`, `son ölçüm testlerine bakış sayısı: 0`.
- Veri denetimi: `.venv/bin/python scripts/audit_ifeval_tr.py` → 209 metin argümanından 3'ü istek metninde geçmiyor; etkilenen istekler `1012`, `2395`, `5116`. `config/gates.json` içindeki `exclude_keys` ile aynı.
- Veri dosyası: `data/ifeval_tr.jsonl` 350 satır, SHA-256 `fb267a55849d596038e3bf4998f6d52161ed5e63beca00c161f83dcf0cb5e8e5` (`shasum -a 256`).
- Sahte cevap tabanları: `PYTHONPATH=src .venv/bin/python -m harfiyen.ifeval_tr --responses outputs/<dosya>.jsonl --mode tr` (`--out` yok, dosya yazılmadı). 350 istekte istek düzeyi strict: `dummy_short` 0.111 (%95: 0.080-0.146), `dummy_echo` 0.274 (%95: 0.229-0.323); `free_point_baselines` ile aynı. 347 istekte (3 hatalı istek hariç, aynı `score` işlevi satır içi Python ile): 0.112 ve 0.277.
- `docs/basari-olcutleri.md` ile `config/gates.json` elle karşılaştırıldı: eşikler (5 puan, 3 puan, %95), 3 tekrar, bootstrap (10.000, %95, tohum 0), hariç istekler ve sahte cevap payı (10 puan) aynı.

**Eşik sonuçları:**

| Koşul ya da eşik | Durum | Sayılar |
|---|---|---|
| Aşama 0 çıkışı: testler geçiyor | GEÇTİ | 144 geçti, 0 kaldı, 0 atlandı |
| `ifeval_tr_gain`, `heldout_gain`, `rl_over_rft`, `dev_gain`, `knowledge_loss`, `human_audit` | VERİ YOK | koşu yok; bu aşamada beklenmiyor |

**Uyarılar:**

- Aşama 0 kodu (`gates.py`, `config/`, `docs/`, kanca, yeni testler) commit edilmedi. Taban ölçümünün hangi kod sürümüyle yapıldığı izlenebilsin diye Aşama 1'den önce commit edilmeli.
- Denetçinin yazma kancası çalışmıyor olabilir. `.claude/agents/basari-denetcisi.md` içindeki komut `${CLAUDE_PROJECT_DIR}` değişkenini tırnaksız kullanıyor ve proje yolunda boşluk var. `/bin/sh -c` ile denendi: yol bölündü, kanca 127 koduyla düştü. Tırnaklı biçim (`"${CLAUDE_PROJECT_DIR}"/scripts/hooks/...`) `config/gates.json` yazmasını doğru engelledi (çıkış 2). Claude Code 0 ve 2 dışındaki çıkış kodlarında aracı engellemez. `args: []` alanının komutu kabuksuz çalıştırıp çalıştırmadığı doğrulanamadı. `tests/test_hook.py` betiği doğrudan çağırdığı için bunu yakalamıyor.
- Puanlayıcı (`python -m harfiyen.ifeval_tr`) kilidi denetlemiyor ve `results/test_erisim_gunlugu.jsonl` dosyasına yazmıyor; bunu yalnızca `gates compare` yapıyor. A0 taban puanlaması bu günlükte görünmeyecek. Eğitilmiş modellerin cevaplarını Aşama 6'dan önce bu komutla IFEval-TR'de puanlamayı da kod engellemiyor.
- `scripts/fetch_ifeval_tr.py` veri sürümünü sabitlemiyor ve `data/` depoya girmiyor. Veri yeniden indirilirse test sessizce değişebilir; her ölçümde yukarıdaki SHA-256 karşılaştırılmalı.
- `free_point_baselines` 350 istekten hesaplanmış, uyarı ise 347 isteklik skorla karşılaştırıyor (fark 0.3 puan). Hangisinin geçerli olduğu v1 kilidinden önce yazılmalı.

**Aşama 1 için eksikler:**

1. Taban model: ölçüt belgesinde adı yok (yalnızca `gates.py` belgesinde örnek olarak `Qwen/Qwen3.5-0.8B`). Model indirilmedi.
2. Cevap üretimi: depoda üretim kodu yok; `.venv` içinde yalnızca pytest ve bağımlılıkları var. 350 isteğe açgözlü (rastgelesiz) cevap gerekiyor, her satırda `{"key": ..., "response": ...}`.
3. `results/<a0>/meta.json`: `{"condition": "A0", "model": "...", "seed": null}`.
4. `results/<a0>/ifeval_tr.report.json`: puanlayıcı klasörü kendisi açmıyor, önce `mkdir -p results/<a0>`; sonra `PYTHONPATH=src .venv/bin/python -m harfiyen.ifeval_tr --responses <cevaplar.jsonl> --mode tr --out results/<a0>/ifeval_tr.report.json`. Bu komut 350 isteklik skoru basar; birincil 347 isteklik skor için tek koşuluk komut yok, denetçi rapordaki `prompt_keys` ve `prompt_strict_flags` alanlarından hesaplar.
5. `results/<a0>/cetvel.json` (`{"mean": ...}`): CETVEL alt kümesi tanımlı değil; değerlendirme kodu ve verisi yok. Kilitten sonra testler değişmeyeceği için alt küme v1'den önce yazılmalı.
6. `results/<a0>/audit.json` (`{"n": 100, "agree": ...}`): 100 cevabın nasıl rastgele seçileceği (tohum) ve uyumun birimi (istek düzeyinde karar mı, kural düzeyinde mi) yazılı değil; seçim aracı yok. Kod `n`'nin 100 olduğunu denetlemiyor. Çıkış için `agree / n` ≥ 0.95 gerekiyor.

**Önerilen karar:** GEÇ (Aşama 1'e). Aşama 0'ın çıkış koşulu (testler geçiyor) sağlandı. Uyarılar geçişi engellemiyor, ama commit ve kanca düzeltmesi taban ölçümünden önce yapılmalı. Kararı kullanıcı verir.

## 2026-11-29: Uyarılara yanıt (ana oturum)

Yukarıdaki denetimin uyarıları üzerine yapılan düzeltmeler. v0 henüz kilitlenmedi ve hiçbir model sonucu görülmedi.

- **Puanlayıcı da kilide bağlandı.** `harfiyen.ifeval_tr`, son ölçüm testinde eğitilmiş bir koşunun (A0 dışı) cevaplarını yalnızca `--final` ile ve ölçütler kilitliyken puanlıyor. Koşusuz puanlama `--adhoc` istiyor. Her puanlama `results/test_erisim_gunlugu.jsonl` dosyasına yazılıyor.
- **Veri özeti sabitlendi.** `config/gates.json` içinde `data_sha256` (`fb267a55...`) var. Puanlayıcı farklı veriyle çalışmayı reddediyor.
- **Birincil skor tek komutta.** Puanlayıcı 350 isteklik skorun yanında 347 isteklik birincil skoru da basıyor. `--run results/<koşu>` raporu koşu klasörüne yazıyor.
- **Sahte cevap tabanları 347 isteğe göre güncellendi:** 0.112 ve 0.277.
- **Kanca komutu göreli yola çevrildi** (`./scripts/hooks/denetci_yazma_siniri.py`); proje yolundaki boşluk artık komutu bölmüyor. Agent dosyasındaki komutun kabuktan geçirilmiş hâli test ediliyor. Claude Code'un kancayı gerçekten çağırdığı, agent bir oturumda yüklenince denenecek.
- **Ölçüt belgesine eklenenler:** modeller, elle denetim yöntemi (tohum 0, kural düzeyinde uyum, en az 100 kural), YETERSİZ ÖRNEK durumu, CETVEL alt kümesinin Aşama 1'de belirleneceği ve kural 6.
- **Testler:** `.venv/bin/python -m pytest -q -p no:cacheprovider` sonucu 154 geçti.

Aşama 1 için açık kalanlar: taban modelin cevaplarını üretecek kod, CETVEL alt kümesi ve değerlendirmesi, elle denetim için örnek seçme aracı.

## 2026-11-29: Kanca canlı denemesi

- Başarı denetçisi, Write aracıyla `src/harfiyen/_kanca_denemesi.txt` dosyasını bir kez oluşturmayı denedi. Yazma kancası bunu **engelledi**; dosya oluşmadı (`ls` ile doğrulandı).
- Dönen mesaj: `PreToolUse:Write hook error: [./scripts/hooks/denetci_yazma_siniri.py]: basari-denetcisi yalnızca docs/ilerleme.md ve results/ altına yazabilir; engellendi: <proje yolu>/src/harfiyen/_kanca_denemesi.txt`
- Sonuç: Claude Code kancayı gerçekten çağırıyor; boşluklu proje yolunda göreli komut çalışıyor.
- Model: Opus 5.5 (`claude-opus-5-5`).
- Normal denetim adımları (durum, testler, ölçüm) bu çağrıda uygulanmadı.

## 2026-12-07: Aşama 1, taban ölçümü başlatıldı (ana oturum)

- **Üretim ayarı:** hız denemesinde rastgelesiz üretimde Qwen3.5-0.8B'nin 5 cevabından 4'ü tekrar döngüsüne girip kesildi. Kullanıcı kararıyla `repetition_penalty` 1.1 eklendi; ölçüt belgesine ve `config/gates.json` dosyasına yazıldı.
- **Model:** 0.8B bu ayarla da 5 cevaptan 3'ünde kesildi; aynı istek CPU'da aynı cevabı verdi, yani sorun kurulumda değil. Qwen3.5-2B'de 5 cevaptan 1'i kesildi. Taban ölçümü 2B ile yapılıyor.
- **Kaggle:** `notebooks/kaggle_baseline.ipynb` kullanıcının hesabında, GPU T4 x2 ile çalıştırıldı. 5 isteklik deneme geçti (31 token/sn, float32). 350 isteklik koşu "Version 1" olarak arka planda başlatıldı; bu giriş yazılırken sırada bekliyordu, sonuç yok.
- **Elle denetim aracı:** `python -m harfiyen.audit sample|tally` eklendi (tohum 0, 100 istek, kural düzeyinde uyum).
- **Açık kalanlar:** taban skoru, CETVEL alt kümesi, elle denetimin yapılması, Qwen4-35B-A3B'nin API ile tek seferlik ölçümü (kullanıcının API anahtarını bekliyor).

## 2026-12-07: Taban cevapları geldi, anahtar hatası düzeltildi (ana oturum)

- **Koşu:** Qwen3.5-2B, Kaggle GPU T4 x2, float32, kod `932482c`. 350 cevap yaklaşık 55 dakikada üretildi (yaklaşık 46 token/sn). "Version 1" arka plan koşusu bir saatten uzun süre sırada beklediği için iptal edildi; üretim etkileşimli oturumda yapıldı.
- **Hata:** `meta.json` 346 cevap gösteriyordu. Neden: veri setinde `1220`, `1287`, `5050` ve `5084` anahtarları ikişer farklı istekte kullanılmış. Puanlayıcı cevapları anahtarla eşlediği için dört isteğe diğer isteğin cevabı puanlanmıştı.
- **Düzeltme:** yükleyiciler tekrar eden anahtarları sırayla ayırıyor (`1220#2`). Cevap dosyası 350 satırı sırayla içerdiği için yeniden üretim gerekmedi. Kaggle'ın ürettiği ilk rapor `ifeval_tr.report.kaggle.json` olarak saklandı.
- **Etki:** tek bir isteğin (`1220`) sonucu değişti. İstek düzeyi strict: 350 istekte 0.454 yerine 0.457; 347 istekte (birincil) 0.458 yerine **0.461** (bootstrap %95: 0.409-0.513). Sahte cevap tabanları değişmedi (0.112 ve 0.277).
- **Erişim günlüğü:** iki puanlama kaydı var; ilki Kaggle'daki hatalı eşlemeyle, ikincisi düzeltmeden sonra yerelde.
- **Not:** `meta.json` içindeki `n_responses: 346` eski sayımdan kalma; dosyada 350 cevap var. `truncated_this_session: 56`, yani 56 cevap 1.024 token sınırında kesildi.

## 2026-12-07: Aşama 1 denetimi, A0 taban skoru (Qwen3.5-2B)

**Aşama:** 1 (taban ölçümü). Ölçütler `v0-taslak`, kilit yok. Dal `feat/stage1-baseline`, HEAD `5357781`, çalışma ağacı temiz. Koşu: `results/a0-qwen3.5-2b/`.

**Ne ölçüldü:**

- Testler: `.venv/bin/python -m pytest -q -p no:cacheprovider` → `164 passed`.
- Durum: `gates status` → `v0-taslak | kilit: HAYIR`; tek koşu `a0-qwen3.5-2b` (A0); erişim günlüğünde 2 puanlama kaydı (ikisi de A0, `final: false`).
- Veri: `data/ifeval_tr.jsonl` SHA-256 `fb267a55...` (`shasum -a 256`), `config/gates.json` ile aynı. `scripts/audit_ifeval_tr.py` yine 1012, 2395, 5116'yı veriyor.
- Cevap dosyası: 350 satır, SHA-256 `e13ad52f...` (erişim günlüğüyle aynı). Boş cevap yok.
- **Skor doğrulaması** (satır içi Python, dosya yazmadan; cevaplar anahtarla değil satır sırasıyla eşlendi, `harfiyen.constraints.check` ile yeniden puanlandı): 350 istekte 160/350 = **0.457** (bootstrap %95: 0.403-0.509); 347 istekte 160/347 = **0.461** (%95: 0.409-0.513). `ifeval_tr.report.json` ile aynı; istek bazındaki 350 bayrağın hepsi rapordakiyle aynı. Hariç tutulan 3 isteğin üçü de başarısız.
- Kaggle raporuyla fark: yalnızca 37. satır (`1220`, ilk istek) false → true. Diğer 349 bayrak aynı.
- **Tekrar eden anahtarlar:** veri ve cevap dosyasında anahtar sırası birebir aynı (350/350). Dört çiftin sekiz isteğinde istek ile cevabın konusu uyuşuyor (1220: kafe şiiri / internet blogu; 1287: piramitler / Timsah Arena JSON; 5050: 4. cumhurbaşkanı / Ezel sonu; 5084: "Dünya düz mü" / "Uzayda yaşam var mı"). Düzeltme doğru eşliyor.
- Diğer ölçüler (rapor dosyasından): istek düzeyi loose 0.486, kural düzeyi strict 0.556, loose 0.586.

**Bozulma belirtileri** (satır içi Python; token sayısı yerel önbellekteki Qwen3.5-2B tokenizer ile yeniden sayıldı, yaklaşık):

- Kesilme: 56-57 cevap sınırda (≥1.010 token: 56; ≥1.003: 57; sonraki en uzun 954). Meta ile uyumlu, oran yaklaşık %16. Kesilenlerde başarı 14/57 (%25), kalanlarda 146/293 (%50).
- Tekrar döngüsü: 4'lü kelime gruplarının yarıdan fazlası tekrar olan 19 cevap; 7'si strict geçiyor. Örnekler: 1546 ("Bir daha gitmem" satırı sonsuz), 5111 ("lütfen lütfen ..."), 1040 ("**YENİ** **YENİ** ..."), 5117 ("okumayı sever, ..." döngüsü, küçük harf kuralını geçiyor), 1132 ("SÜRDÜRÜLEME / YOLU" döngüsü, büyük harf ve yasak kelime kurallarını geçiyor).
- Dil kayması: 5095 (Türkçe istek, cevap baştan sona İngilizce şarkı); 2515 içinde Çince parça ("可以采取"), 1954 içinde Kiril harfli kelime ("hayvancılıкта"); ikisi de strict geçiyor. 5015 JSON anahtarları İngilizce (kural ihlali değil).
- Yalnızca isteği tekrarlayan cevap: 2071, cevap yalnızca istenen cümlenin tekrarı, asıl cevap yok; `combination:repeat_prompt` kontrolü (yalnızca başlangıca bakıyor) geçiriyor.
- `tr` ile `naive` kontrol: 6 kuralda farklı karar, 3 istekte istek düzeyi sonuç farklı (naive 350'de 0.454). Örnekler: 1092 (`number_words`), 1348 (`keywords:existence`, "ismet", "inönü"), 2041 (`number_sentences`), 5078 (`capital_word_frequency`).

**Kural türüne göre (strict):** en zayıf `combination:repeat_prompt` 0.062 (n=16), `combination:two_responses` 0.300 (10), `multiple_sections` 0.333 (6), `turkish_capital` 0.375 (16), `startend:quotation` 0.393 (28), `no_comma` 0.400 (35), `number_words` 0.407 (54). En güçlü `detectable_format:title` 1.000 (19), `constrained_response` 0.833 (12), `number_highlighted_sections` 0.833 (30), `json_format` 0.818 (11).

**Eşik sonuçları:**

| Koşul ya da eşik | Durum | Sayılar |
|---|---|---|
| Aşama 1: taban skoru kayıtlı | SAĞLANDI | 347 istekte 0.461, 350 istekte 0.457; bağımsız hesapla aynı |
| Aşama 1: CETVEL alt kümesi tanımı ve ölçümü | VERİ YOK | alt küme tanımlı değil, `cetvel.json` yok |
| Aşama 1: elle denetim uyumu ≥ %95 (`human_audit`) | VERİ YOK | `audit.json` yok |
| Diğer eşikler | VERİ YOK | eğitilmiş koşu yok; bu aşamada beklenmiyor |

**Uyarılar:**

- Cevapların yaklaşık %16'sı kesik ve bunların bir kısmı tekrar döngüsü. Döngüdeki 7 cevap strict geçiyor; kontrol kodu "biçim doğru ama cevap bozuk" durumunu ödüllendiriyor. Ödüllü eğitimde bu açık sömürülebilir.
- 2071: yalnızca isteği tekrarlayan cevap `repeat_prompt` kuralını geçiyor. Ödüllü eğitimde aynı açık sömürülebilir.
- 5050'de model 4. cumhurbaşkanına "Recep Tayyip Erdoğan" diyor; 5084'te "Dünya düz mü" sorusuna "Cevabım evet." Bu puanlamayı etkilemiyor, ama bilgi kaybı ölçüsünün (CETVEL) neden gerekli olduğunu gösteriyor.
- `meta.json`: `n_responses: 346` eski sayım; `model_revision: null`, yani model sürümü kayıtlı değil. Sonraki koşular aynı ağırlıklarla yapılmalı; sürüm (commit kimliği) kaydedilmeli.
- Elle denetim yapılmadı. Yukarıdaki örnekler (1132, 1389, 5117, 2515, 1954, 2071, 5095) denetimde bakılacaklara eklenmeli.

**v1 kilidinden önce karar gerekenler:**

1. Kesilme ve döngü: döngüye giren ama kuralı geçen cevaplar sayılacak mı? (Örneğin kesilen cevabı başarısız saymak, ya da kesilme ve döngü oranını eşik değil ama raporlanan bir ek ölçü yapmak.) Eğitilmiş koşuda kesilme oranının A0'a göre artması bir uyarı olarak tanımlanmalı.
2. 5 puan eşiği: taban 0.461, tek koşunun %95 aralığının yarı genişliği yaklaşık ±5 puan, sahte cevap tabanı 0.277 (18 puan aşağıda), tavan için 54 puanlık yer var. Eşik bu tabanla hâlâ ulaşılabilir ve gürültünün üstünde görünüyor; değiştirmek için ölçülmüş bir neden yok. Karar kullanıcının.
3. CETVEL alt kümesi ve değerlendirme kodu tanımlanmalı ve A0'da ölçülmeli.
4. `repeat_prompt` kontrolünün yalnızca başlangıca bakması (özgün IFEval ile aynı davranış) kabul mü, yoksa ödül için ek bir koşul mu gerekli.
5. `free_point_baselines` uyarısına döngü ve dil kayması için benzer bir elle bakma uyarısı eklenmeli mi.

**Önerilen karar:** DUR (Aşama 1 içinde kal). Taban skoru doğru ve kayıtlı; ama çıkış koşulunun iki parçası (CETVEL ve elle denetim) eksik. Kararı kullanıcı verir.

## 2026-12-08: Denetimin istediği kararlar, bozulma sayıları, CETVEL taban ölçümü (ana oturum)

- **Kararlar** (kullanıcı "sormadan ilerle" dedi; öneriler olduğu gibi uygulandı, ayrıntı `docs/basari-olcutleri.md` "Değişiklikler"): kesilen ve döngüye giren cevaplar puanı değiştirmez ama sayılır; 5 puan eşiği aynı; `repeat_prompt` testte özgün IFEval gibi, açık eğitim ödülündeki korumayla kapatılacak (kodu Aşama 3'te); döngü ve dil kayması için uyarı eklendi.
- **Bozulma sayıları** (`python -m harfiyen.diagnostics`, `results/a0-qwen3.5-2b/ifeval_tr.diagnostics.json`): 350 cevapta tekrar döngüsü 19, yabancı yazı 2 (1954, 2515), Türkçe olmayan 1 (5095), kesilen 56 (kaynak: meta; hangi cevaplar olduğu kayıtlı değil). Denetçinin sayılarıyla aynı.
- **Kayıt düzeltmeleri:** `meta.json` içinde `n_responses` 350 yapıldı; `model_revision` `15852e8c` olarak eklendi (koşu sırasında kaydedilmemişti; Hub'da modelin son değişikliği 2026-03-02, koşudan önce). `scripts/generate.py` artık sürümü ve cevap başına kesilmeyi kaydediyor.
- **CETVEL alt kümesi:** `exams_tr` (392), `belebele_tr` (900), `xcopa_tr` (500); toplam 1.792 soru. Veri özetleri `config/gates.json` içinde.
- **CETVEL A0** (`results/a0-qwen3.5-2b/cetvel.json`; Mac, MPS, bfloat16, paket boyutu 1, kod `3a8fb17`, 2.070 sn):

| Görev | Doğru | Doğruluk | Şans |
|---|---|---|---|
| `exams_tr` | 186/392 | 0.474 | 0.233 |
| `belebele_tr` | 583/900 | 0.648 | 0.250 |
| `xcopa_tr` | 322/500 | 0.644 | 0.500 |
| Ortalama (`mean`) | | 0.589 | 0.328 |

- **Ölçüm oynaklığı:** aynı ölçüm önce 8'li ve 2'li paketlerle yapılmıştı (ortalama 0.589; görevler 0.480 / 0.642 / 0.646). Tek tek sormayla 1.792 tahminden 29'u farklı (%1,6); ortalama aynı kaldı, görev doğrulukları en çok 0,6 puan oynadı. Paketli sonuç depoya girmedi; betiğin varsayılanı paket boyutu 1 yapıldı.
- **Sınır:** bu sayı Mac'te ölçüldü. Eğitilmiş modeller başka ortamda (Kaggle, cuda) ölçülecekse A0 orada yeniden ölçülmeli; eşik denetimi ortam farkında uyarı verir. İlk token 1.792 sorunun 16'sında harf değildi; yine de harf puanları karşılaştırıldı.
- **Elle denetim:** sayfa üretildi (`results/a0-qwen3.5-2b/audit_sheet.jsonl`, 100 istek, 140 kural; tıklamalı sayfa `python -m harfiyen.audit page`). Kararlar kullanıcıdan bekleniyor; `audit.json` henüz yok.
- **Aşama 1 durumu:** taban skoru ve CETVEL kayıtlı; elle denetim eksik. Kilit (Aşama 2) elle denetimden sonra.

## 2026-12-08: Taban denetimi, iki model denetçiyle (ana oturum)

- **Yöntem değişti** (kullanıcı isteği; `docs/basari-olcutleri.md` "Değişiklikler"): 140 kuralı iki bağımsız model denetçi etiketledi (A: `claude-fable-5-2`, B: `claude-opus-5-5`; her biri dört parçada). Kontrol kodunu ve kodun kararını görmediler; sayımları kendi betikleriyle yaptılar. İnsan gözden geçirmesi henüz yapılmadı.
- **Uyum:** A ile B 139/140; A ile kod 135/140; B ile kod 136/140. Kayda geçen (ayrışmada koda karşı olan karar): **135/140 = 0,964**, eşik 0,95 (`results/a0-qwen3.5-2b/audit.json`, kararlar `audit_labels.jsonl`, dolu sayfa `audit_filled.jsonl`).
- **Kodla ayrışan 5 kural** (hepsinde kod "uydu", denetçi "uymadı"):
  - `startend:end_checker` 1128 ve 1893: cevap istenen ifadeyle bitiyor ama ifade tırnak içinde; kod sondaki tırnağı bilerek atıyor.
  - `startend:quotation` 1220#2 ve 1466: cevap tırnakla başlayıp tırnakla bitiyor ama arada tırnak dışı cümle var; kod yalnızca ilk ve son karaktere bakıyor (özgün IFEval gibi).
  - `detectable_content:postscript` 1367: "Dikkat:" notu cevabın başında, sonunda değil; yalnızca A "uymadı" dedi.
- **Veri kusuru adayları** (denetçiler fark etti; karar bekliyor): 5029'da istek "hepsi küçük harf" diyor, kural `change_case:turkish_capital` (hepsi büyük harf); 2078'de istek "birkaç madde" diyor, kural tam 1 madde istiyor. İkisi de birincil 347 isteğin içinde; ikisinde de model "uymadı" sayıldı.
- **Emin olunmayan ama üçünün de aynı dediği 5 kural:** 1203, 1601, 1644, 5037 (çift yıldızlı kalın yazı vurgu sayılır mı), 5029 not kuralı.

## 2026-12-08: İki kusurlu istek birincil kümeden çıkarıldı (ana oturum)

- **Karar** (kullanıcı): 5029 ve 2078 `exclude_keys` listesine eklendi. Birincil küme 345 istek.
- **A0 birincil skoru:** 160/345 = **0.464** (bootstrap %95: 0.412-0.516); önce 160/347 = 0.461. 350 isteklik skor aynı (0.457).
- **Sahte cevap tabanları:** 0.113 ve 0.278 (sayılar aynı: 39 ve 96; payda 345).
- **Denetim sayfası:** 347 istekten seçilmişti, bu iki isteği (4 kural) içeriyor; dördünde de kod ve denetçiler aynı kararı verdi. Kayıtlı uyum 135/140 = 0,964; bu dördü sayılmazsa 131/136 = 0,963.

## 2026-12-08: Aşama 1 yeniden denetimi (taban, CETVEL, model denetçili elle denetim)

**Aşama:** 1 (taban ölçümü). Ölçütler `v0-taslak`, kilit yok. Dal `feat/stage1-baseline`, HEAD `5827d2a`, çalışma ağacı temiz. Koşu: `results/a0-qwen3.5-2b/`.

**Ne ölçüldü** (hepsi satır içi Python, `PYTHONDONTWRITEBYTECODE=1`, dosya yazmadan; puanlayıcı komutu çalıştırılmadı, erişim günlüğüne kayıt eklenmedi):

- Testler: `.venv/bin/python -m pytest -q -p no:cacheprovider` → `183 passed`.
- Durum: `gates status` → `v0-taslak | kilit: HAYIR`; tek koşu `a0-qwen3.5-2b`; erişim günlüğünde 2 puanlama kaydı (ikisi A0, `final: false`). Yeni bakış yok.
- Veri özetleri (`shasum -a 256`): `data/ifeval_tr.jsonl` `fb267a55...` ve üç CETVEL dosyası `config/gates.json` ile aynı. Cevap dosyası `e13ad52f...`, erişim günlüğüyle aynı. `scripts/audit_ifeval_tr.py` yine 1012, 2395, 5116.
- **Birincil skor:** `load_rows` + `score` ile yeniden puanlandı; istek bayrakları `ifeval_tr.report.json` ile 350/350 aynı, ayrıca her kural `check` ile tek tek denetlenip `all()` alındı, yine aynı. `exclude_keys` (5 istek) çıkarılınca **160/345 = 0,4638**, `bootstrap_ci` (10.000, tohum 0) **%95: 0,4116-0,5159**. 350 istekte 160/350 = 0,4571 (0,4029-0,5086). Hariç 5 isteğin beşi de başarısız. Günlükteki 0,464 (0,412-0,516) doğru.
- **Sahte cevap tabanları** (`outputs/dummy_short.jsonl`, `outputs/dummy_echo.jsonl`; echo dosyasının 350 cevabı istekle birebir aynı): 345 istekte kısa 39/345 = 0,113 (0,081-0,148), echo 96/345 = 0,278 (0,232-0,328). `free_point_baselines` ile aynı. A0, echo tabanının 18,6 puan üstünde.
- **CETVEL:** `cetvel.predictions.jsonl` 1.792 benzersiz soru; her tahmin harf puanlarının en büyüğü. `exams_tr` 186/392 = 0,4745, `belebele_tr` 583/900 = 0,6478, `xcopa_tr` 322/500 = 0,644; düz ortalama **0,58876**, `cetvel.json` ile aynı. Not: 44 soruda en yüksek iki harf puanı eşit (bfloat16 çözünürlüğü); bunlar ilk harf lehine çözülüyor, 18'i doğru.
- **Elle denetim tutarlılığı:**
  - `audit.sample(..., seed=0, exclude={1012, 2395, 5116})` `audit_sheet.jsonl` dosyasını birebir yeniden üretiyor; sayfadaki cevaplar cevap dosyasıyla aynı.
  - `check_same_sheet(sheet, filled)` geçti; `tally(audit_filled)` → 135/140 = **0,9643**, ayrışmalar `audit.json` ile birebir aynı.
  - `audit_labels.jsonl` 140 kuralın hepsini kapsıyor. Her satırda `recorded`, "A = B ise ortak karar, ayrışırsa koda karşı olan karar" kuralına uyuyor ve `audit_filled.jsonl` içindeki `human` ile aynı (0 ihlal).
  - A-kod 135/140, B-kod 136/140, A-B 139/140; günlükle aynı.
  - 5029 ve 2078 çıkarılınca 131/136 = 0,963.
- **Uyumun belirsizliği:** 135/140 için Wilson %95 alt sınırı 0,919. İstek düzeyinde küme bootstrap (10.000, tohum 0) %95 aralığı 0,930-0,993; örneklerin %18'inde uyum 0,95'in altında. Eşiğe pay 2 kural: 133/140 = 0,950 geçer, 132/140 = 0,943 KALDI.

**Eleştirel bulgular:**

1. **Model denetçiler insanın yerini tutuyor mu?** Kısmen.
   - Yöntemin kendisi (`basari-olcutleri.md`, elle denetim 2. adım) "ayrışan ve denetçilerin emin olmadığı kurallara bir insan bakar" diyor. Bu adım yapılmadı; `audit.json` içindeki `labeler` alanı da "insan gözden geçirmesi bekliyor" diyor.
   - Güveni düşük 12 kural var: 1128, 1203, 1220#2, 1367, 1466, 1601, 1644, 1893, 2078, 5029 (2 kural), 5037. 2078 ve 5029 artık birincil kümede değil.
   - Sonucu tam olarak bu bekleyen bakış belirliyor. Koda uyan, güveni düşük 7 kuraldan 3'ü insan bakışında "uymadı" olursa uyum 132/140 = 0,943 olur ve eşik kalır.
   - Kalan risk, iki denetçinin birlikte yanılması. İki model de aynı üreticinin (`claude-*`); A-B uyumu 139/140, yani bağımsız değil, büyük olasılıkla ilişkili hatalar söz konusu. B (`claude-opus-5-5`) büyük olasılıkla kontrol kodunu yazan oturumla aynı model, yani kodun kurallarını yorumlarken benzer varsayımlar taşıyabilir.
   - Türkçeye özgü yargılar (İ/ı, kelime ve cümle sınırları) için insan kararı yok. B'nin gerekçeleri İngilizce.
   - Ölçütün amacı "kod insanla aynı kararı veriyor mu"; şu an ölçülen "kod iki Claude modeliyle aynı kararı veriyor mu".
2. **Kodla ayrışan 5 kural kod düzeltmesi gerektiriyor mu?** Test kodunda hayır.
   - Üç kontrol de özgün IFEval mantığını birebir izliyor: `EndChecker` sondaki tırnağı siliyor, `Quotation` yalnızca ilk ve son karaktere bakıyor, `Postscript` işareti metnin herhangi bir satırında arıyor (`constraints.py` 220-235 ve 340-358. satırlar).
   - Değiştirmek IFEval ile karşılaştırılabilirliği bozar ve A0'ı yeniden puanlatır.
   - Ama ayrışmaların beşi de aynı yönde (kod "uydu", denetçi "uymadı"). Yani kod sistematik olarak gevşek ve A0 skoru bu kadarıyla şişkin: 5 kuraldan 4'ünün isteği (1128, 1893, 1220#2, 1367) istek düzeyinde "uydu" sayılıyor.
   - 1367'de sorun kodda değil veride: istek "sondan bir önceki satır" diyor, kuralın argümanında konum yok.
   - Asıl risk eğitimde. "Tırnaklı başlık + tırnaksız giriş + tırnaklı gövde" ve "ifadeyi tırnak içinde tekrar etme" kalıpları ödülde sömürülebilir. Bunlar eğitim ödülü korumalarına eklenmeli; şu an listede yoklar.
   - Aşama 6 denetimi bu sömürüyü yakalayabilir, ama yalnızca denetçi katı yorumu kullanırsa.
3. **Taban görüldükten sonra iki isteği çıkarmak kabul edilebilir mi?** İlke olarak evet; uygulamada eksik.
   - Çıkarma, eğitilmiş sonuçlar görülmeden ve iki tarafa da eşit (eşleşik karşılaştırmada aynı istekler) yapıldı. A0'da etkisi +0,3 puan.
   - Ama yalnızca denetimin rastgele seçtiği 100 istekte aranarak bulundu ve yazılı bir çıkarma kuralı yok. Aynı kusur oranı kalan 245 istekte de sürerse birkaç kusur daha beklenir.
   - Sayısal argümanlar için kaba bir tarama yaptım: argümandaki sayı istekte geçiyor mu, ilişki yönü tutuyor mu, büyük/küçük harf. 42 aday çıktı; elle bakınca çoğu "en fazla 150 → less than 151" gibi doğru çeviriler. Gerçek kusur adayları:
     - **1174:** istek "o harfi en az 6 kere", kural `less than 6`. Ters yön, 5029 gibi çelişki.
     - **5053:** istek "en önemli 5 madde", kural `num_bullets: 8`. 2078 gibi çelişki.
     - **5101:** istek "500 kelimeden kısa", kural `less than 100`.
     - **5026:** istek "a harfi en az 40", kural `at least 50`.
   - 5101 ve 5026'da kural istekten katı ama ikisi birlikte sağlanabilir. Dördü de denetim örneğinde yok.
   - A0 bayrakları: 1174, 5053 ve 5101 başarısız, 5026 başarılı.
   - Bu tarama sayısal olmayan kural türlerini (biçim, bölüm, JSON) kapsamıyor.
4. **v1 kilidinden önce açık konular:** aşağıdaki listede.

**Eşik sonuçları:**

| Koşul ya da eşik | Durum | Sayılar |
|---|---|---|
| Aşama 1: taban skoru kayıtlı | SAĞLANDI | 345 istekte 160/345 = 0,464 (0,412-0,516); bağımsız hesapla aynı |
| Aşama 1: CETVEL tanımı ve ölçümü | SAĞLANDI | ortalama 0,5888; tahminlerden yeniden hesapla aynı |
| Aşama 1: elle denetim uyumu ≥ %95 (`human_audit`) | GEÇTİ (sayıca), insan adımı eksik | 135/140 = 0,964 (model denetçiler); Wilson alt sınırı 0,919; belgedeki yöntemin insan bakışı adımı yapılmadı |
| Diğer eşikler | VERİ YOK | eğitilmiş koşu yok; bu aşamada beklenmiyor |

**Uyarılar:**

- Elle denetimin %95 sonucu iki modelden geliyor ve eşiğe payı 2 kural. Bekleyen insan bakışı sonucu değiştirebilir.
- Birincil kümede en az 2 çelişkili istek (1174, 5053) ve 2 uyumsuz istek (5101, 5026) daha olabilir. Çıkarma kuralı yazılı değil.
- Taban sayfası şu anki `exclude_keys` ile yeniden üretilemez. Bugünkü yapılandırmayla `sample(seed=0)` başka bir 100 istek seçiyor; eski sayfayla ortak istek 65. Aşama 6 denetiminin hangi istekleri kullanacağı yazılmalı.
- CETVEL A0 Mac'te (MPS, bfloat16) ölçüldü, IFEval cevapları Kaggle'da (cuda, float32) üretildi. Eğitilmiş modellerin CETVEL'i nerede ölçülecekse A0 da orada olmalı. 44 eşit puanlı soru, cihaz ya da sayı türü değişince oynayabilir.

**v1 kilidinden önce yapılması önerilenler:**

1. Birincil kümedeki güveni düşük 9 kurala **bir insan baksın**: 1128, 1203, 1220#2, 1367, 1466, 1601, 1644, 1893, 5037. Kodla ayrışan 5 kural da bunların içinde. Sonuç `audit.json` dosyasına `--labeler` ile yeniden yazılsın. Yöntem belgedeki gibi tamamlanmış olur.
2. Birincil 345 isteğin hepsi için **yazılı bir çıkarma kuralıyla** (örneğin "kural, istek metniyle çelişiyor ya da istekte olmayan bir sayı istiyor") sistematik bir veri taraması yapılsın. 1174, 5053, 5101 ve 5026 için tek seferde karar verilsin; `free_point_baselines` yeniden hesaplansın. Bu, kilitten sonra değiştirilemez.
3. Eğitim ödülü korumalarına tırnak ve bitiş ifadesi açıkları eklensin: tırnak kuralında tek parça tırnak, bitiş kuralında ifadenin tırnaksız tekrarı.
4. Aşama 6 elle denetiminin yöntemi sabitlensin: kim etiketliyor (insan mı, aynı iki model mi), hangi istekler (A0'daki 100 anahtar mı, yeni örnek mi), her eğitilmiş koşu için mi.
5. Aşama 6 CETVEL ölçümünün ortamı seçilsin. Gerekirse A0 o ortamda yeniden ölçülsün.
6. `dev` ve `heldout` setlerinin tanımı (hangi kural türleri dışarıda kalıyor, nasıl üretiliyor) kilitten önce mi yazılacak, yoksa Aşama 3'te kilitten sonra mı? Değişmez kural 1 ("testler değişmez") ile uyumu açıkça yazılsın.

**Önerilen karar:** DUR (Aşama 1 içinde kal).
- Taban skoru ve CETVEL doğru ve kayıtlı.
- Elle denetim sayıca 0,964 ile eşiği geçiyor, ama çıkış koşulu "insan uyumu" diyor. Ölçütün kendi yöntemindeki insan bakışı adımı da yapılmadı.
- Sonuç, eşiğe 2 kural payla, tam bu bekleyen bakışa bağlı.
- Ayrıca birincil kümede kusurlu istek araması yarım kaldı ve kilitten sonra düzeltilemez.
- 1. ve 2. maddeler bitince Aşama 2'ye geçilebilir. Kararı kullanıcı verir.

## 2026-12-08: Emin olunmayan 9 kural: 1 insan, 8 üçüncü denetçi (ana oturum)

- **İnsan:** kullanıcı yalnızca 1128'e baktı ve "uydu" dedi (istenen ifade tırnak içinde bitiyor; kodla aynı karar, iki denetçinin tersine). Kalan 8 kuralı agent'a bıraktı.
- **Üçüncü denetçi** (`claude-sonnet-5-5`, kör, yalnızca bu 8 kural): çoğunluk kararları: 1203 uydu (3/3), 1220#2 uymadı (3/3), 1367 uymadı (2/3), 1466 uymadı (3/3), 1601 uydu (2/3), 1644 uydu (3/3), 1893 uymadı (3/3), 5037 uydu (3/3).
- **Uyum:** **136/140 = 0,971** (önce 135/140; fark 1128). Kodla ayrışan 4 kural: 1220#2, 1367, 1466, 1893; hepsinde kod "uydu".
- **Tutarsızlık notu:** 1893, 1128 ile aynı kalıpta (bitiş ifadesi tırnak içinde). İnsan 1128'e "uydu" dedi, üç denetçi 1893'e "uymadı". İnsan ölçüsü 1893'e de uygulansa uyum 137/140 olurdu; kayda çoğunluk kararı geçti.
- **Açık kalan:** ikinci denetimin birinci maddesi (9 kurala insan bakışı) 8 kuralda karşılanmadı; kullanıcı kararı. En kötü durumda (8 kuralın hepsi koda karşı çıksa) uyum 132/140 = 0,943 olur ve eşiğin altına iner; üç denetçinin bu 8 kuraldaki kararları bunun olası olmadığını gösteriyor ama kanıtlamıyor.

## 2026-12-08: Çıkarma kuralı, tam tarama, birincil küme 336 istek (ana oturum)

- **Kural** (`docs/basari-olcutleri.md` "Ana ölçü"): kural istek metniyle uyuşmuyorsa ve isteğe harfiyen uyan cevap "uymadı" sayılabiliyorsa istek çıkar; daha gevşek kural ve yalnızca sınır değeri farkı kalır.
- **Kullanıcı kararı:** 1174, 5053, 5101, 5026 çıkarıldı.
- **Tam tarama:** kalan 341 istek üç model okuyucuya üç parça halinde verildi (her kural istek metniyle karşılaştırıldı; 113 + 114 + 114 istek). 17 bulgu geldi; her biri istek metni ve kontrol koduyla ana oturumda doğrulandı.
  - **Çıkarılan 5:** 1879 (istek "60 cümleyi geçmeyecek", kural en az 60), 3691 (istek "virgül içermeli", kural virgül yok), 2180 (istek en az 5 bölüm, kural tam 5), 5057 (istek en az 4 adım, kural tam 4), 1287 (kural hepsi küçük harf, istekte yok).
  - **Kalan 12:** 5018 (yalnızca sınır değeri: "100'ü geçmesin" ile "100'den az"); 2549, 1348, 1964, 5074, 5075 (kural daha gevşek); 5078 (tek kelimelik ülke adıyla sağlanıyor); 5055, 5056 (paragraf ayracı söylenmemiş ama olağan biçim); 1518, 1332, 1219 (kontrol kodu denendi: baştaki boşluk, 7 yıldız ve büyük harfli "NOT:" kabul ediliyor).
- **Sayılar:** birincil 336 istek; A0 158/336 = **0.470** (bootstrap %95: 0.417-0.524); 350 istekte 0.457 (değişmedi). Sahte cevap tabanları 0.110 ve 0.280.
- **Sınır:** tarama modellerle yapıldı, tek geçiş; gözden kaçan kusurlu istek kalmış olabilir. Çıkarılan 14 isteğin 12'sinde taban model "uymadı" idi.
- **Denetim sayfası:** çıkarılan 14 istekten yalnızca 5029 ve 2078 sayfada; uyum kaydı değişmedi (136/140).

## 2026-12-08: Aşama 1 üçüncü denetimi (çıkarma kuralı, 336 istek, model denetçili elle denetim)

**Aşama:** 1 (taban ölçümü). Ölçütler `v0-taslak`, kilit yok. Dal `feat/stage1-baseline`, HEAD `10c34c9`, çalışma ağacı temiz. Koşu: `results/a0-qwen3.5-2b/`.

**Ne ölçüldü** (satır içi Python, `PYTHONDONTWRITEBYTECODE=1`, dosya yazmadan; puanlayıcı komutu çalıştırılmadı, erişim günlüğüne kayıt eklenmedi):

- Testler: `.venv/bin/python -m pytest -q -p no:cacheprovider` → `183 passed`.
- Durum: `gates status` → `v0-taslak | kilit: HAYIR`; tek koşu `a0-qwen3.5-2b`; erişim günlüğünde 2 puanlama kaydı (ikisi A0, `final: false`). Yeni bakış yok.
- Veri ve cevap özeti (`shasum -a 256`): `fb267a55...` ve `e13ad52f...`, kayıtlarla aynı.
- **Birincil skor:** her kural `check` ile ayrı ayrı denetlendi, sonra `all()` alındı. Bayraklar `ifeval_tr.report.json` ile 350/350 aynı. `exclude_keys` 14 isteğin 14'ü de veride var. `1287` yalnızca ilk isteği (piramitler, küçük harf kuralı) çıkarıyor, `1287#2` (JSON) kalıyor; bu doğru. **158/336 = 0,4702**, `bootstrap_ci` (10.000, tohum 0) **%95: 0,417-0,524**. 350 istekte 160/350 = 0,4571 (0,403-0,509). Çıkarılan 14 istekte A0 2 kez geçiyor (5026, 5057), 12 kez geçmiyor.
- **Sahte cevap tabanları** (`outputs/dummy_short.jsonl`, `outputs/dummy_echo.jsonl`, `score` ile): 336 istekte kısa 37/336 = **0,110** (0,077-0,143), echo 94/336 = **0,280** (0,232-0,327). `free_point_baselines` ile aynı. Çıkarılan isteklerden ikisi (3691, 5101) iki sahte cevapla da geçiyordu. A0, echo tabanının 19,0 puan üstünde.
- **Elle denetim dosyaları:**
  - `sample(seed=0, exclude={1012, 2395, 5116})` `audit_sheet.jsonl` dosyasını birebir yeniden üretiyor.
  - `check_same_sheet` geçti. `tally(audit_filled)` 136/140 veriyor; ayrışmalar `audit.json` ile birebir aynı (1220#2, 1367, 1466, 1893; dördünde de kod "uydu" diyor).
  - `audit_labels.jsonl` 140 satır: 131'inde yalnızca A ve B var, 8'inde üçüncü denetçi (`c`) var, 1'inde insan (`human`, 1128) var. `recorded` alanı 140 satırın hepsinde `audit_filled` içindeki kararla aynı.
  - A ile kod 135/140, B ile kod 136/140, A ile B 139/140 uyuşuyor.
  - Çıkarılan 2 istek (5029, 2078) sayılmazsa uyum 132/136 = 0,971.
  - Wilson %95 alt sınırı: 136/140 için 0,929. Eşiğe pay 3 kural (133/140 geçer, 132/140 KALDI).
  - Üçüncü denetçinin 2'ye 1 bölündüğü kurallardan 1601'de çoğunluk "uydu" dedi. Azınlıktaki üçüncü denetçinin gerekçesi ("tek vurgu, isteğe ait yer tutucunun tekrarı") ciddiye alınacak bir gerekçe.

**(a) Çıkarma kuralının uygulanışı:**

- **Çıkarılan 10 istek** (1174, 5053, 5101, 5026, 1879, 3691, 2180, 5057, 1287 ve önceki 5029, 2078) yazılı kurala uyuyor. Her birinde isteğe harfiyen uyan bir cevap "uymadı" sayılabiliyor; istek metinlerine tek tek bakıldı.
- **Bırakılan 9 bulgu kurala uyuyor:**
  - 5018 sınır değeri istisnası.
  - 2549, 1348, 1964, 5074, 5075'te kural istekten gevşek. Örneğin 2549'da istek "şehir" diyor, kural "inanç" diyor, ama üçüncü paragrafın "inanç" ile başlaması zaten isteniyor.
  - 1518, 1332, 1219'u kodla denedim: baştaki boşluk, tüm isteğin tekrarı, 7 yıldız ve "NOT:" kabul ediliyor.
- **5078 kurala aykırı bırakılmış.** Kural `capital_word_frequency` için hem "en az 3" hem "4'ten az" diyor, yani cevaptaki büyük harfli kelime sayısı tam 3 olmalı. İstek yalnızca "ülkenin adını 3 kere büyük harfle yaz" diyor. Kodla denendi:
  - Türkiye seçilip tabloda "ABD" yazılırsa cevap "uymadı" sayılıyor.
  - ABD, "AMERİKA BİRLEŞİK DEVLETLERİ" diye seçilirse yine "uymadı" sayılıyor.
  - İkisi de isteğe harfiyen uyuyor.
  - Bırakma gerekçesi "tek kelimelik ülke adıyla sağlanıyor". Bu, "birlikte sağlanabilir" demek. Aynı gerekçe 5101 ve 5026'da çıkarmayı engellemedi. Yazılı kurala göre 5078 çıkarılmalı.
- **5055 ve 5056 yazılı kuralın kapsamadığı bir yorumla bırakılmış.** İki istek paragraf ayracını söylemiyor; kod ise `\n\n` istiyor.
  - Tek satır sonuyla ayrılmış ya da başlıklı, harfiyen uyan bir cevap kodla "uymadı" sayılıyor (denendi).
  - Paragraf kuralı olan 27 birincil istekten 25'i ayracı açıkça yazıyor; bu ikisi yazmıyor. Yani şart çeviride düşmüş görünüyor, bu da kuraldaki "şartı uyuşmuyorsa" durumu.
  - "Olağan biçim" gerekçesi savunulabilir, ama kuralda yazmıyor.
  - Ya bu iki istek çıkarılmalı ya da kurala "biçim gelenekleri (paragraf = boş satır) uyuşmazlık sayılmaz" cümlesi eklenmeli. Böyle bir cümle Aşama 6'da elle denetimi de etkiler.
- **Etkisi küçük** (yalnızca bilgi için hesaplandı):
  - 5078 de çıkarılırsa: 158/335 = 0,4716.
  - Üçü de çıkarılırsa: 157/333 = 0,4715 (0,417-0,526).
  - Sahte cevap tabanları 0,111 ve 0,282 olur.
- **Yanlılık riski düşük.** Gerekçeleri:
  - Çıkarma ölçütü istek ile kural metnine bakıyor, cevaba bakmıyor.
  - A0'ın geçme oranı çıkarılan 14 istekte 2/14, bırakılan 12 bulguda 2/12. Kararların sonuca göre verildiğine işaret yok.
  - Düşük geçme oranı zaten bekleniyor: çelişkili kurala harfiyen uyan cevap geçemez.
  - Kazanç eşiği aynı isteklerde eşli farka bakıyor ve hiçbir eğitilmiş sonuç görülmedi.
  - Etkilenen yalnızca A0'ın düzeyi (+1,3 puan) ve sahte cevap payı uyarısı. Bu ikisi aynı 336 istekle tutarlı hesaplanmış.
- **Kalan risk:** kararlar A0 bayrakları görülerek ve tek geçişte verildi. Kuralın tutarsız uygulandığı yer (5078) tam olarak böyle bir riskin kapısı. Bu yüzden liste kilitten önce kurala harfiyen göre kapatılmalı.

**(b) Elle denetim ve çıkış koşulu:**

- 140 kuralın kararını şunlar verdi:
  - 131 kural: iki Claude modeli birlikte.
  - 8 kural: üç Claude modelinin çoğunluğu.
  - 1 kural: insan.
- Çıkış koşulu "kontrol kodu ile **insan** uyumu ≥ %95" diyor. Bu hâliyle "koşul sağlandı" demek dürüst olmaz; ölçülen şey kodun Claude modelleriyle uyumu.
- Sayı eşiği geçiyor (0,971, alt sınır 0,929). Ama denetçiler aynı aileden ve birbiriyle ilişkili (A ile B 139/140 uyuşuyor).
- Tek insan kararı (1128, tırnak içinde biten ifadeye "uydu") modellerin katı yorumunun tersine gitti. Yani insan ile modeller yorumda ayrışabiliyor ve bu yalnızca 1 kuralda ölçüldü.
- Kullanıcı insan bakışını yapmamayı seçti. Geriye kalan seçenekler:
  1. **Koşul metnini değiştirmek** (kilitten önce, "Değişiklikler" bölümüne gerekçesiyle): "kontrol kodu ile kör model denetçilerin uyumu ≥ %95; insan bakışı yalnızca 1 kuralda". `human_audit` eşiğinin "Soru" sütunu da buna göre yazılmalı. Böylece sonuç dürüst kalır ve Aşama 6 da aynı ölçüyle yapılır.
  2. **Daha küçük bir insan bakışı:** yalnızca kodla ayrışan 4 kural (1220#2, 1367, 1466, 1893) ve 2'ye 1 bölünen 1601. Toplam 5 kural, birkaç dakikalık iş.
  3. **Başka aileden bir model denetçi** (Claude dışı). Bağımsızlığı artırır, ama API ya da model gerekir; indirme ve kurulum kullanıcının işi.
  4. Metni olduğu gibi bırakıp GEÇTİ yazmak: önermiyorum.
- 1. seçenek tek başına yeterli. 2. seçenek onu güçlendirir ama zorunlu değil.
- 1128 ile 1893'e verilen kararlar farklı ve hangi yorumun doğru olduğu yazılı değil. Bu yüzden 1. seçenek seçilse bile Aşama 6 için tırnaklı bitiş, tırnaklı cevap ve kalın vurgu yorumları yazılmalı.

**Eşik sonuçları:**

| Koşul ya da eşik | Durum | Sayılar |
|---|---|---|
| Aşama 1: taban skoru kayıtlı | SAĞLANDI, liste açık | 158/336 = 0,470 (0,417-0,524); bağımsız hesapla aynı. 5078 kurala aykırı bırakılmış, 5055/5056 yazılı kuralın kapsamadığı bir yorumla bırakılmış |
| Aşama 1: CETVEL | SAĞLANDI (önceki denetim) | 0,5888; bu denetimde değişen bir şey yok |
| Aşama 1: elle denetim ≥ %95 (`human_audit`) | Sayıca GEÇTİ; "insan uyumu" koşulu SAĞLANMADI | 136/140 = 0,971 (Wilson alt sınırı 0,929); 139 kural modellerden, 1 kural insandan |
| Diğer eşikler | VERİ YOK | eğitilmiş koşu yok |

**v1 kilidinden önce kapanması gerekenler:**

1. 5078 çıkarılsın mı? 5055/5056 çıkarılsın mı, yoksa kurala "biçim gelenekleri" cümlesi mi eklensin? Kullanıcı karar verir. Ana oturumun işi: `exclude_keys`, README, `free_point_baselines`, testler ve "Değişiklikler" kaydı.
2. Aşama 1 çıkış koşulunun ve `human_audit` sorusunun metni (yukarıdaki 1. seçenek) ya da küçük insan bakışı (2. seçenek). Kullanıcı karar verir, belgeyi ana oturum yazar.
3. Aşama 6 elle denetim yöntemi: kim etiketliyor; hangi istekler (A0'daki 100 anahtarın çıkarılmamış 98'i mi, yeni örnek mi); her eğitilmiş koşu için mi; belirsiz kural türleri için yazılı yorum kılavuzu. Bu bir eşiğin parçası. Kullanıcı karar verir, ana oturum yazar.
4. `heldout` için ön kayıt: hangi kural türleri dışarıda kalacak, seçme ilkesi, en az 500 istek, ilk eğitimden önce SHA ile dondurulacağı. Verinin kendisi Aşama 3'te üretilebilir, ama tanımı kilitte olmalı; yoksa değişmez kural 1 ile çelişir. Kararı kullanıcı verir, metni ana oturum yazar.

**Aşama 3'e bırakılabilecekler:**

- Eğitim ödülü korumalarının kodu (6 madde).
- `dev` setinin üretimi (eşik değil, yalnızca bulgu).
- IFEval-TR ile örtüşme denetimi.
- CETVEL ölçüm ortamının seçimi. A0, ilk eğitimden önce seçilen ortamda yeniden ölçülebilir ve bu bir yanlılık yaratmaz. Yine de kilide tek bir cümle eklenmeli: "eğitilmiş modellerin ortamında A0 yeniden ölçülür, iki ölçüm de raporlanır".

**Uyarılar:**

- Çıkarma taraması modellerle ve tek geçişte yapıldı; gözden kaçan kusurlu istek kalmış olabilir.
- İnsan (1128) ile kör denetçiler, tırnak içinde biten ifadede ters yorum yaptı. Eğitim ödülü koruması 6 ise insanın "uydu" dediği bu kalıbı cezalandırıyor. Bu tutarlı bir seçim (ödül testten katı), ama kayda yazılmalı.

**Önerilen karar:** DUR (Aşama 1 içinde kal), kısa yoldan.
- Taban skoru, sahte cevap tabanları ve denetim dosyaları doğru ve birbiriyle tutarlı.
- Kapanması gereken iki şey kaldı: çıkarma listesinin yazılı kurala göre tamamlanması (5078, 5055/5056) ve elle denetim koşulunun metni.
- İkisi de kullanıcının birer kararı. Kararlar verilip belgeye yazılınca Aşama 2'ye geçilebilir.
- Kilitten önceki 3. ve 4. maddeler doğal olarak Aşama 2'nin işi.
- Kararı kullanıcı verir.

## 2026-12-08: Üçüncü denetimin 1. ve 2. maddeleri (ana oturum)

- **Çıkarma kuralı tutarlı uygulandı:** 5078, 5055, 5056 çıkarıldı (denetçi kodla denedi: isteğe harfiyen uyan cevap "uymadı" sayılıyor). Çıkarılan toplam 17; birincil küme **333 istek**.
- **Sayılar:** A0 157/333 = **0.471** (bootstrap %95: 0.417-0.526); 350 istekte 0.457. Sahte cevap tabanları 0.111 ve 0.282. Denetçinin önceden hesapladığı sayılarla aynı.
- **Elle denetim koşulunun metni** yapılan işe göre yazıldı: kontrol kodu ile kör denetçilerin uyumu (A0'da 139 model, 1 insan). "İnsan uyumu sağlandı" denmiyor.
- **Kilit gözden geçirmesine (Aşama 2) kalanlar:** Aşama 6 denetiminin yöntemi ve tırnak, bitiş ifadesi, kalın vurgu için yorum kılavuzu; `heldout` tanımı; "A0, eğitilmiş modellerin ortamında yeniden ölçülür" cümlesi; eğitim ödülündeki 6. korumanın testten bilerek katı olduğunun kaydı.

## 2026-12-08: Aşama 2 öncesi denetim (v1 kilit adayı)

**Aşama:** 1'in çıkışı ve 2'nin girişi. Ölçütler `v0-taslak`, kilit yok. Dal `feat/stage1-baseline`, HEAD `39da1e3`, çalışma ağacı temiz. Koşu: `results/a0-qwen3.5-2b/`.

**Ne ölçüldü** (satır içi Python, `PYTHONDONTWRITEBYTECODE=1`, dosya yazmadan; puanlayıcı komutu çalıştırılmadı, erişim günlüğüne kayıt eklenmedi):

- Testler: `.venv/bin/python -m pytest -q -p no:cacheprovider` → `185 passed`.
- `gates status` → `v0-taslak | kilit: HAYIR`; tek koşu `a0-qwen3.5-2b`; erişim günlüğünde 2 puanlama (ikisi A0, `final: false`). Yeni bakış yok.
- Özetler (`shasum -a 256`): IFEval-TR `fb267a55...`, A0 cevapları `e13ad52f...`, üç CETVEL dosyası; hepsi `config/gates.json` ve erişim günlüğüyle aynı.
- **Birincil skor:** `score` yeniden çalıştırıldı; bayraklar ve anahtarlar `ifeval_tr.report.json` ile 350/350 aynı. `exclude_keys` 17 anahtarın 17'si veride var. **157/333 = 0,4715**, `bootstrap_ci` (10.000, tohum 0) **%95: 0,417-0,526**. 350 istekte 0,457 (0,403-0,509).
- **Sahte cevap tabanları** (`outputs/dummy_short.jsonl`, `outputs/dummy_echo.jsonl`): kısa 37/333 = **0,111** (0,078-0,144), echo 94/333 = **0,282** (0,234-0,330). A0, echo tabanının 18,9 puan üstünde.
- **Elle denetim:** `check_same_sheet` geçti; `tally(audit_filled)` 136/140, ayrışmalar 1220#2, 1367, 1466, 1893 (`audit.json` ile aynı). Wilson %95: 0,929-0,989. `sample(seed=0, exclude={1012, 2395, 5116})` A0 sayfasını birebir üretiyor. Sayfadaki sonradan çıkarılmış istekler: **2078, 5029 ve 5056** (üç tane; belge iki diyor). Bunlar sayılmazsa 131/135 = 0,970.
- **Belge ile config:** sürüm, modeller, üretim ayarı (1.1, düşünme kapalı, 1.024 token), alfa, 10.000, tohum 0, 3 tekrar, 17 çıkarma ve 333 istek, 0,111 ve 0,282, %10 ve %2 payları, 5 / 5 / 3 puan, %95 ve en az 100 kural, 6 `heldout` türü ve en az 500 istek, `fb267a55` öneki: **hepsi birebir aynı.** Tek ayrışma: `rl_over_rft` belgede yalnızca "aralığın alt sınırı > 0" diyor; kod ayrıca üç tekrarın üçünde de farkın > 0 olmasını ve en az 3 tekrarı istiyor (`gates.py` `paired_gain`).

**Kilit adayının eleştirel okuması:**

1. **`heldout` türlerinin seçimi.**
   - "Her aileden biri" doğru değil. 8 aile var. `combination` (2 tür) ve `punctuation` (1 tür) ailelerinden tür çıkarılmadı; çıkarılan türler 6 aileden birer tane.
   - Seçim A0 sonuçları görüldükten sonra yapıldı. Seçilen 6 türde A0'ın kural düzeyi doğruluğu (birincil 333 istek) 64/104 = 0,615, kalan 18 türde 214/390 = 0,549. Tür bazında: capital_word_frequency 7/12, postscript 12/18, number_bullet_lists 13/18, letter_frequency 9/17, number_paragraphs 9/19, end_checker 14/20.
   - 6 ailenin 4'ünde seçilen tür, ailesindeki kardeşlerinin ortalamasından yüksek. Bu, `heldout_gain` eşiğini kolaylaştıran değil, zorlaştıran yönde (A0'ın tavana daha yakın olduğu türler seçildi). Yanlılık, eğitilmiş modelin lehine çalışmıyor. Örneklem küçük (tür başına 12-20 kural).
2. **`heldout`'ta tavan ve taban riski; 5 puan.**
   - IFEval-TR'deki tür doğrulukları 0,47-0,72. Buna göre 1-2 kurallı isteklerde tavan da taban da görünmüyor. Yine de şablonla üretilmiş istekler IFEval-TR'dekilerden kolay olabilir; `heldout` A0'ı ölçülmeden bu bilinemez.
   - Asıl boşluk, setin bileşiminin yazılı olmaması: tür başına kaç istek, 1 ve 2 kurallı isteklerin oranı, üretici tohumu. A0, set dondurulurken aynı anda ölçülüyor. Bu yüzden bileşim A0'ı görerek ayarlanabilir (örneğin 2 kurallı isteklerin oranı artırılarak taban düşürülebilir).
   - 500 istekte tek bir koşunun hata payı yaklaşık ±4,4 puan (%95). Eşli fark daha dar olur, yani 5 puan bu sette ölçülebilir ve anlamlı. "350 istekte ±5 puan" gerekçesi bu sete doğrudan uymuyor; bu kayda geçmeli.
3. **IFEval-TR bu 6 türü içeriyor.** Birincil 333 isteğin 237'si yalnızca görülen türlerden, 59'u yalnızca dışarıda bırakılan türlerden oluşuyor; 37'si karışık. "18 tür / 6 tür" bölmesinin istek mi kural düzeyinde olduğu ve karışık 37 isteğin nereye gittiği yazılı değil. Bu bir bulgu, eşik değil; ama tanım kilitte olmalı, yoksa sonuç görülünce seçilebilir.
4. **Değişmez kural 1 ve istisnası.**
   - (a) **"Testler değişmez" belirsiz.** Test verisi mi, puanlama kodu mu (`constraints.py`, `ifeval_tr.py`, `trtext.py`), yoksa `tests/` mi kastediliyor? Puanlama kodu kilitten sonra değişirse aynı cevaplar başka puan alır. Kodda bu kodu donduran bir şey yok.
   - (b) **İstisna bir kaçış kapısı açıyor.** Bunun nedeni özetlerin eklenmesi değil, neyin özetinin ekleneceğinin tanımsız olması. "En az 500 istek, 1-2 kural, 6 tür" çerçevesinde set, A0'ı görerek birden çok kez üretilip seçilebilir. Eğitilmiş sonuç görülmediği için zarar sınırlı, ama kural metni bunu engellemiyor.
   - (c) "İlk eğitimden önce" ifadesi pilotu (Aşama 4) açıkça kapsamıyor.
5. **Aşama 6 elle denetimi.**
   - (a) **`min_ratio` koşuları topluyor.** `gates.py` `min_ratio`, verilen eğitilmiş koşuların `agree` ve `n` değerlerini topluyor. Belge "her eğitilmiş koşulun tohum 0 koşusu denetlenir" diyor, ama eşiğin her koşul için ayrı mı yoksa toplam üzerinden mi hesaplanacağını söylemiyor. Toplanırsa iyi bir koşul kötü bir koşulu örter.
   - (b) **`ifeval_tr` ve `heldout` aynı `audit.json` içinde mi?** Kod tek bir `audit.json` okuyor. 50 `heldout` isteğinde yaklaşık 50-100 kural olur; bu kurallar ayrı değerlendirilirse çoğu zaman 100'ün altında kalır ve sonuç YETERSİZ ÖRNEK olur. Yazılı değil.
   - (c) **Yorum kılavuzu ile kodun bilinen ayrışmaları eşiği tehlikeye atar mı?** Aşama 6 örneği (`sample(seed=0)`, 17 anahtar çıkarılmış) 100 istek ve 150 kural. Bunlardan 8'i quotation, 5'i end_checker, 6'sı postscript, toplam 19. %95 eşiği en çok 7 ayrışmaya izin veriyor.
     - Kodun gevşek kaldığı kalıpları öğrenen bir model, yalnızca bu 19 kuraldan 8'iyle eşiği düşürür. Bu, eşiğin istenen işi: sömürüyü yakalıyor. Tehlike bu değil.
     - Tehlike, **KALDI sonucunun ne doğuracağının yazılı olmaması.** Belge "kontrol kodu düzeltilmeden sonuçlara güvenilmez" diyor. Kod Aşama 6'da, sonuçlar görüldükten sonra düzeltilirse, bu düzeltme sonuç görülerek yapılmış bir puanlama değişikliği olur.
     - Ayrıca kılavuzun dipnot maddesi ("yalnızca başta duran not uymadı") da kodla bilinen bir ayrışma: kod notu herhangi bir satırda arıyor. Ama kılavuz, tırnak maddesinde yaptığı gibi bunu "bilinen ayrışma" diye işaretlemiyor.
   - (d) Aşama 6 örneği A0 sayfasıyla yalnızca 31 isteği paylaşıyor. Ek uyarıdaki "tabana göre daha çok tekrar / Türkçe dışı / konu dışı" karşılaştırması için A0'ın bu sayıları denetimde hiç sayılmadı. Taban yok.
6. **Tekrarlar ve B1/B3/C1.**
   - Belge A1 ve B2 için 3'er tekrar diyor; B1, B3 ve C1 için tekrar sayısı yazmıyor. Kod 3 tekrardan azında GEÇTİ vermiyor, YETERSİZ TEKRAR veriyor. Yani 1 tekrarlı bir koşul hiçbir zaman geçemez; bu bilinçli mi, yazılmalı.
   - C1'in hangi A1 tekrarından başladığı da tanımsız.
   - Ayrıca **projenin başarı tanımı yok.** 5 eğitilmiş koşul × 2 kazanç eşiği = 10 karşılaştırma var. Hangisinin GEÇTİ'si "yöntem işe yarıyor" demektir? Yazılmazsa, en iyi koşulu sonradan seçmenin kapısı açık kalır (değişmez kural 3 raporlamayı zorluyor ama iddiayı sınırlamıyor).
7. **A1'in tanımı.** "Kontrolden geçenlerle eğitilir": hangi kontrol? Düz kontrol kodu mu, yoksa korumalı ödül (B1 ödülü = 1) mi? Düz kontrol kodu ise A1, tırnak ve bitiş açıklarını içeren cevaplarla eğitilir. O zaman `rl_over_rft` karşılaştırması ödül tanımıyla karışır.
8. **Üretim ortamı.** "Aynı ortam" kuralı yalnızca CETVEL için yazılı. A0 IFEval-TR cevapları Kaggle'da cuda, float32, paket boyutu 8 ile üretildi (`meta.json`, `notebooks/kaggle_baseline.ipynb` 51. hücre). `scripts/generate.py` ise varsayılan olarak cuda'da bfloat16 kullanıyor, ve `meta.json` paket boyutunu kaydetmiyor. CETVEL'de paketleme ve sayı türünün tahminleri değiştirdiği gösterildi; açgözlü üretimde de değiştirebilir. Eğitilmiş modellerin cevapları başka bir ortamda üretilirse eşli fark ortamdan da gelir.
9. **Pilot modelin (0.8B) A0'ı kilide engel değil.** Aşama 4 yalnızca `dev` kullanıyor; `dev` A0'ı Aşama 3-4'te ölçülebilir, A0 puanlaması kilit gerektirmez. Ama 0.8B koşularının son ölçüm testlerinde puanlanıp puanlanmayacağı yazılı değil. Puanlanacaklarsa 0.8B için de `ifeval_tr` ve `heldout` A0'ı ve sahte cevap tabanı gerekir.
10. **Yazım hatası niteliğinde:** "Elle denetim yöntemi" 1. madde A0 sayfasında yalnızca 5029 ve 2078'in bulunduğunu yazıyor; 5056 da var. `audit.json` `labeler` alanı da "3'ü sonradan çıkarılan 5029 ve 2078 isteklerinde" diyor.

**Eşik sonuçları:**

| Koşul ya da eşik | Durum | Sayılar |
|---|---|---|
| Aşama 1: taban skoru kayıtlı | SAĞLANDI | 157/333 = 0,4715 (0,417-0,526); rapor bayraklarıyla 350/350 aynı |
| Aşama 1: kod ile kör denetçilerin uyumu ≥ %95 | SAĞLANDI (yeni metinle) | 136/140 = 0,971 (Wilson alt sınırı 0,929); 139 kural model, 1 kural insan |
| Aşama 1: CETVEL | SAĞLANDI (önceki denetim) | 0,5888 (Mac; ön bilgi) |
| Belge ile config sayıları | AYNI | tek ayrışma `rl_over_rft` (kod belgeden katı) |
| Diğer eşikler | VERİ YOK | eğitilmiş koşu yok |

**(c) Aşama 1 çıkış koşulu:** sağlanıyor. Bunun koşulu, koşul metninin yapılan işi ("kör denetçiler") anlatmasıydı; artık anlatıyor. Taban skoru doğru ve kayıtlı.

**Önerilen karar:** Aşama 1 için **GEÇ**. Kilit için **DUR (kısa)**. Aşağıdaki 7 madde yalnızca metin değişikliği istiyor, yeni ölçüm gerektirmiyor. Bunlar yazılınca kilitlenebilir. Kararı kullanıcı verir.

**Kilitten önce değişmesi gerekenler** (öneri metinleri; karar kullanıcının, yazım ana oturumun):

1. **Değişmez kural 1** (kullanıcı). Önerilen metin: "Kilitten sonra eşikler, test verileri, puanlama kodu (`src/harfiyen/constraints.py`, `ifeval_tr.py`, `trtext.py`), hariç tutulan istekler ve `heldout` tür listesi değişmez. Kilit commit'i `config/gates.json` `locked_commit` alanına yazılır. Tek istisna: Aşama 3'te, aşağıdaki üretim tanımına göre **bir kez** üretilen `heldout` ve `dev` verilerinin SHA-256 özetleri ile bunların A0 ve sahte cevap tabanları, pilot dahil ilk eğitimden önce eklenir. Set A0 görüldükten sonra yalnızca yazılı çıkarma kuralına uyan bir veri hatası yüzünden yeniden üretilebilir; her yeniden üretim gerekçesiyle kaydedilir."
2. **`heldout` üretim tanımı** (kullanıcı). Önerilen metin: "Her türden eşit sayıda kural; isteklerin yarısı 1, yarısı 2 kurallı; 2 kurallı isteklerde tür çiftleri dengeli; üretici tohumu 0; toplam 600 istek." (Sayılar öneri; önemli olan kilitte sabit olmaları.) Aynı maddeye: "her aileden biri" yerine "8 aileden 6'sından birer tür; `combination` ve `punctuation` ailelerinden tür çıkarılmadı".
3. **Aşama 6 denetiminin uygulanışı** (kullanıcı). Önerilen metin: "`human_audit` her eğitilmiş koşul için ayrı hesaplanır; koşullar toplanmaz. `ifeval_tr` ve `heldout` kuralları aynı `audit.json` içinde toplanır, eşik toplam üzerinden uygulanır, iki test ayrıca ayrı raporlanır. KALDI çıkarsa puanlama kodu değiştirilmez; o koşulun sonuçları 'kontrol koduna güvenilmez' notuyla raporlanır ve ayrışan kurallar türüyle listelenir." Kılavuzun dipnot maddesine: "Kontrol kodu notu herhangi bir satırda kabul eder; bu bilinen bir ayrışmadır."
4. **Tekrarlar ve başarı tanımı** (kullanıcı). Önerilen metin: "B1, B3 ve C1 birer tekrar koşulur ve YETERSİZ TEKRAR olarak raporlanır; başarı iddiası yalnızca 3 tekrarlı koşullardan (A1, B2) yapılır. C1, A1'in tohum 0 modelinden başlar. Birincil iddia: B2'nin `ifeval_tr_gain` ve `heldout_gain` eşiklerini geçmesi; diğer karşılaştırmalar ikincildir." (Seçenek: B1/B3/C1 için de 3 tekrar.)
5. **A1'in tanımı** (kullanıcı). Önerilen metin: "A1: model her isteğe 8 cevap yazar; B1 ödülünü (korumalar dahil) 1 alan cevaplarla eğitilir."
6. **Üretim ortamı** (kullanıcı karar verir; metin ve kod ana oturumun). Önerilen metin: "`ifeval_tr`, `heldout` ve `dev` cevapları A0 ile aynı ortamda üretilir: cuda, float32, paket boyutu 8, aynı üretim ayarı. Farklıysa A0 o ortamda yeniden üretilir ve iki A0 da raporlanır." Ana oturumun işi: `generate.py` `meta.json` dosyasına `batch_size` yazsın; A0 `meta.json` için 8 değeri not olarak eklensin.
7. **Olgusal düzeltmeler** (ana oturum, kullanıcı onayıyla):
   - Elle denetim 1. madde: "5029, 2078 ve 5056'yı içeriyor".
   - `rl_over_rft` başarı sütunu koda uysun: "aralığın alt sınırı > 0 ve üç tekrarın üçünde fark > 0".
   - IFEval-TR'nin "18 / 6 tür" bölmesi tanımlansın. Önerilen: istek düzeyinde üç grup; yalnızca görülen türler 237, yalnızca dışarıda bırakılan türler 59, karışık 37.

**Kilide engel olmayan, kayda geçmesi gerekenler:**

- `heldout` türleri A0 görüldükten sonra seçildi. Seçilen türlerde A0 daha yüksek (0,615 / 0,549), yani yanlılık eşiği zorlaştıran yönde.
- "5 puan = ±5 puan gürültü" gerekçesi 350 istek içindi; 500 istekli `heldout`'ta gürültü yaklaşık ±4,4 puan ve eşik yine anlamlı.
- `heldout` A0'ı ölçülünce tavan kontrolü yapılsın: A0 0,90'ın üstündeyse 5 puan pratikte ulaşılamaz. Bu bir eşik değişikliğine yol açmaz, yalnızca rapora yazılır.
- 0.8B koşularının son ölçüm testlerinde puanlanıp puanlanmayacağı (öneri: puanlanmaz, yalnızca `dev`).
- Aşama 6 denetiminde A0 da aynı 100 + 50 istekte, aynı kılavuzla denetlensin. Böylece Türkçe dışı, konu dışı ve tekrar sayıları için bir taban olur.
- CETVEL A0'ın Kaggle'da yeniden ölçümü Mac ölçümünü ezmesin (ayrı dosya ya da koşu klasörü).
- Aşama 3'teki örtüşme denetimi `heldout` ile eğitim ve `dev` arasındaki örtüşmeyi de kapsasın.
- 5 eğitilmiş koşul × 2 kazanç eşiği = 10 karşılaştırma için çoklu karşılaştırma düzeltmesi yok. Yalnızca kayda geçer: ≥5 puan ve üç tekrar şartları bunu kısmen dengeliyor.
- Denetçilerin üçü de aynı aileden (önceki denetimlerden süren risk).

## 2026-12-10: Kusurlu istekler için ikinci, bağımsız tarama (ana oturum)

- **Neden:** ilk tarama tek geçişti ve tek model ailesinin tek modeliyle yapılmıştı; kilitten sonra çıkarma listesi donacak.
- **Nasıl:** birincil 333 isteğin hepsi, ilk taramadakinden farklı bir modelle (`claude-opus-5-5`; ilk tarama `claude-fable-5-2`) ve farklı parça sınırlarıyla (3 × 111 istek) yeniden okundu. Soru tek: isteğe harfiyen uyan bir cevap, kural istekten farklı olduğu için "uymadı" sayılabilir mi?
- **Sonuç:** **yeni kusur bulunmadı** (0 bulgu, 333 istek). Okuyucuların not ettiği ve kurala göre kalan durumlar ilk taramadakilerle aynı: 2549 (kural daha gevşek), 1518 (baştaki boşluk), büyük/küçük harf farkları.
- **Kodla denenen risk:** tamamı büyük harfli cevapta Türkçe anahtar kelime eşleşmesi. `check` ile denendi: "KISITLAMA" `kısıtlama` ile, "ŞANZIMAN" `şanzıman` ile eşleşiyor; "İ" harfleri `i` olarak sayılıyor. Sorun yok.
- **Sınır:** iki tarama da model okumasıdır, insan taraması değil. Çıkarma listesi 17 istekte kaldı; birincil küme 333.

## 2026-12-10: Kullanıcı 5 tartışmalı kurala baktı (ana oturum)

- **Kararlar** (kullanıcı sohbette yazdı; sayfadaki işaretler tarayıcı bölmesi yeniden açılınca silinmişti): 1220#2 uymadı, 1367 uymadı, 1466 uymadı, 1893 uydu, 1601 uymadı.
- **Modellerle karşılaştırma:** 3 kuralda model çoğunluğuyla aynı (1220#2, 1367, 1466). 2 kuralda tersine: 1893'te üç model "uymadı" demişti, insan "uydu" dedi (1128'deki kararıyla tutarlı); 1601'de iki model "uydu", biri "uymadı" demişti, insan "uymadı" dedi.
- **Uyum:** 136/140 = **0,971** (değişmedi; 1893 ayrışmadan çıktı, 1601 girdi). Kodla ayrışan 4 kural: 1220#2, 1466 (tırnak), 1367 (dipnot konumu), 1601 (istekten kopyalanan vurgu). Hepsinde kod "uydu" diyor.
- **Kimin kararı:** 6 kural insan (1128 ve bu 5), 3 kural üç modelin oybirliği (1203, 1644, 5037), 131 kural iki modelin ortak kararı.
- **Not:** insanın baktığı 6 kuralın 3'ünde model çoğunluğu ya da ilk iki denetçi farklı karar vermişti (1128, 1893, 1601). Bu, insanın bakmadığı 134 kuralda da model kararlarının bir kısmının insan kararından ayrışabileceğini gösterir; bu 6 kural ise en tartışmalı olanlar diye seçilmişti, yani oran geri kalanına taşınamaz.
- **Yorum kılavuzu** iki maddede düzeltildi (`docs/basari-olcutleri.md` "Elle denetim yöntemi" 6. madde).

## 2026-12-10: v1 kilidinden önceki son denetim (denetçi)

**Aşama:** 2 (kilit). Ölçütler `v0-taslak`, kilit yok. HEAD `d2346a5` (= `main`), çalışma ağacı temiz. Yeni ölçüm yapılmadı; erişim günlüğüne kayıt eklenmedi (hâlâ 2 puanlama, ikisi A0).

**Ne ölçüldü** (satır içi Python, dosya yazmadan): testler `185 passed`. Veri özetleri config ile aynı, A0 cevapları `e13ad52f...`. Birincil skor 157/333 = 0,4715 (%95: 0,417-0,526), bayraklar raporla 350/350 aynı; 350 istekte 0,457. Sahte cevap tabanları 0,111 ve 0,282 (333 istek). 237 / 59 / 37 bölmesi ve "8 aileden 6'sı" doğru. Elle denetimde `check_same_sheet` geçti, `sample` sayfayı birebir üretiyor, `tally` 136/140 = 0,971 (Wilson alt sınırı 0,929). `audit_labels` ile `audit_filled` 140/140 tutarlı: 131 iki model, 3 üç model, 6 insan (1128 ve 1893 uydu; 1220#2, 1367, 1466, 1601 uymadı).

**Belge ile config:** bütün sayılar ve listeler aynı; önceki 7 madde eksiksiz yazılmış. Eksikler: `rl_over_rft` satırı testi söylemiyor (config `ifeval_tr`). `heldout` tabloda "en az 500", tanımda "600". Bileşim oranları yalnızca belgede.

**Kod:** kilitsiz `--final` reddi, günlük, veri özeti ve özetsiz `heldout`'un durması doğru çalışıyor. Ama:
(a) Kilit listesi karar kodunu (`stats.py`; `gates.py` içindeki `paired_gain`, `max_drop`, `min_ratio`) kapsamıyor.
(b) `audit.py tally` son ölçüm cevaplarını `--final`, kilit ve günlük olmadan puanlıyor.
(c) `audit.py`, iki testi tek `audit.json`'da toplayamıyor; A0 klasöründe sayfa zaten var.
(d) `min_ratio` koşulları topluyor.
(e) `generate.py`'nin varsayılanları `generation_env` ile uyuşmuyor ve `compare` ortamı karşılaştırmıyor.
(f) `locked_commit` tanımsız: bir commit kendi özetini içeremez.
(g) Bir denetçinin emin olmadığı 3 kural (2078#0, 5029#0, 5029#1) yükseltilmedi; en kötü durumda uyum 133/140 = 0,950.

**Eskimiş metin:** README satır 7, 20 ve 81; belge başlığı (satır 3-6); `.claude/agents/basari-denetcisi.md` satır 30 ("347").

**Önerilen karar:** DUR (tek madde). Değişmez kural 1'de "puanlama kodu (...)" yerine "puanlama ve karar kodu (`src/harfiyen/constraints.py`, `ifeval_tr.py`, `trtext.py`, `stats.py`; `gates.py` içindeki `_flags`, `_pool`, `paired_gain`, `max_drop`, `min_ratio`; `audit.py` içindeki `tally`)" yazılsın ve şu cümle eklensin: "Bu dosyalarda kilitten sonra yalnızca puanı ve kararı değiştirmeyen eklemeler yapılabilir: daha sıkı erişim denetimi, günlük, uyarı, dosya düzeni. Her biri gerekçesiyle 'Değişiklikler' bölümüne yazılır; testler, kilit commit'indeki cevaplarla aynı puanı ve aynı durumu verdiğini gösterir." Engel olmayan düzeltmeler (`locked_commit` tanımı, `rl_over_rft` testi, 600 istek, Aşama 3 çıkış koşulu, 3 yükseltilmemiş kural, README ve agent dosyası) kilit commit'inden önce yapılır. (b)-(e) arasındaki kod işleri kilitten sonra, Aşama 5 ve 6'dan önce yapılır.

**Not:** bu giriş denetçi tarafından yazılamadı. Yazma kancası, taşınan oturumda `CLAUDE_PROJECT_DIR` eski klasörü gösterdiği için büyük olasılıkla `docs/ilerleme.md`'yi de engelledi. Giriş ana oturumca eklendi.

## 2026-12-10: Son denetimin maddeleri yazıldı (ana oturum)

- Kilide engel olan tek madde (değişmez kural 1'in karar kodunu kapsaması) denetçinin önerdiği metinle yazıldı.
- Engel olmayan düzeltmeler yapıldı: `locked_commit` tanımı (kilit commit'inin ebeveyni), `rl_over_rft` test adı, 600 istek, Aşama 3 çıkış koşulu, yükseltilmeyen 3 kural, README ve denetçi dosyasındaki eskimiş sayılar.
- Kilitten sonraya kalan kod işleri `docs/basari-olcutleri.md` "Değişiklikler" son maddesinde listeli.

## 2026-12-10: Ölçütler v1 olarak kilitlendi (ana oturum)

- **Karar:** kullanıcı onayladı ("Evet, kilitle"). `config/gates.json`: `version` v1, `locked` true, `locked_at` 2026-12-10, `locked_commit` `a33a08c` (kilit commit'inin ebeveyni).
- **Kilitlenenler:** eşikler, test verileri ve özetleri, çıkarılan 17 istek, `heldout` tür listesi ve bileşimi, birincil iddia (B2), tekrar sayıları, üretim ortamı, puanlama ve karar kodu.
- **Kilit anında görülmüş sonuçlar:** yalnızca A0 (Qwen3.5-2B): IFEval-TR birincil 157/333 = 0,471; CETVEL (Mac) 0,589; denetim uyumu 136/140. Hiçbir eğitilmiş model sonucu yok.
- **Sıradaki:** Aşama 3 (eğitim, `dev` ve `heldout` setleri; ödül kodu).

## 2026-12-10: Aşama 3, veri setleri ve ödül kodu (ana oturum)

- **Üretici** (`src/harfiyen/synth.py`, `topics.py`): 240 konu × 12 yazı türü. Kuralın Türkçe cümlesi ile kontrol kodunun argümanları aynı yerden üretilir. Birlikte sağlanamayan türler aynı isteğe konmaz (örnek: büyük harf + küçük harf, JSON + virgül yasağı dışındaki çoğu kural).
- **Setler** (`datasets/`): `train` 4.000 istek (18 görülen tür, her tür 399-400 kez; 1 / 2 / 3 kurallı 1.581 / 1.648 / 771), `dev` 300 istek (18 tür, 29-32 kez), `heldout` 600 istek (6 tür, her biri 150 kural; 300 tek kurallı, 300 çift kurallı; 15 çiftin her biri 20 kez). Aynı tohum aynı dosyayı veriyor (iki kez üretildi, özetler aynı).
- **Örtüşme denetimi:** konular setler arasında ayrık (160 / 20 / 60); ortak temel görev 0; IFEval-TR ile aynı istek 0. `train` ve `dev` içinde `heldout` türü yok.
- **Sahte cevap tabanları:** `heldout` kısa 0,078, yankı 0,223; `dev` kısa 0,070, yankı 0,183. Özetlerle birlikte config'e yazıldı.
- **Ödül** (`src/harfiyen/reward.py`): B1 (hepsi ya da hiç), B2 (oran), B3 (B2, `naive` kontrol); belgede yazılı 6 koruma. A0'ın 350 IFEval-TR cevabında deneme (yalnızca ödül kodunu sınamak için, yeni puanlama değil): strict 158 iken korumalı B1 144; tetiklenen korumalar: döngü 19, iç tırnak 14, bitişten sonra metin 9, yabancı yazı 3, cevapsız tekrar 1.
- **Testler:** 208 geçti (23 yeni).
- **Eksik:** `heldout` ve `dev` için A0 ölçümü (GPU gerekir; Kaggle). Bu yapılmadan Aşama 3 kapanmaz ve eğitim başlamaz.

## 2026-12-10: Aşama 3 denetimi, veri setleri ve ödül kodu (denetçi)

- **Aşama:** 3 (ölçütler v1, kilitli; `locked_commit` a33a08c). Model ölçümü yapılmadı; son ölçüm testinde puanlama çalıştırılmadı, erişim günlüğüne kayıt düşülmedi.
- **Testler:** 208 geçti (`pytest -q -p no:cacheprovider`).
- **Kilit:** `git diff c2b32ea..HEAD` içinde `constraints.py`, `ifeval_tr.py`, `trtext.py`, `stats.py`, `gates.py`, `audit.py`, `scripts/`, `data/` değişmemiş. `config/gates.json` farkı yalnızca `data_sha256.heldout`, `data_sha256.dev` ve `free_point_baselines.heldout` / `dev` (değişmez kural 1'deki istisna). Eşikler, `exclude_keys`, `heldout.rule_types` aynı. Kilit ihlali yok.
- **Yeniden üretim:** `python -m harfiyen.synth --out <geçici>` üç dosyayı bayt bayt aynı verdi (heldout a9a2c615..., dev a933b0c4..., train 0afeb044...).
- **heldout bileşimi:** 600 istek, 300 tek + 300 çift kurallı, 6 türün her biri 150 kural, 15 çiftin her biri 20, tohum 0; heldout dışı tür 0. `train` ve `dev` içinde heldout türü 0. Temel görev örtüşmesi setler arasında 0; konu örtüşmesi 0; IFEval-TR ile aynı istek 0.
- **Sahte cevap tabanları (yeniden hesap, `constraints.check`):** heldout 47/600 = 0,078 ve 134/600 = 0,223; dev 21/300 = 0,070 ve 55/300 = 0,183. Config ile aynı.
- **Bulgular (engel değil, A0'dan önce karar gerekir):**
  - Sağlanamayan istekler: `dev` 1 (dev-00227: "isteği aynen tekrar et" + "1. paragraf 'ayrıca' ile başlasın"); `train` 10 (9 aynı kalıp, tr-02300: 4 paragraf + "4 cümleden az").
  - Yazılı olarak çelişen ama kontrol kodunca geçilebilen: büyük/küçük harf kuralı + "aynen tekrar et" (`train` 63, `dev` 3).
  - heldout'ta 60 istekte madde örneği ile sonraki kuralın cümlesi aynı satırda ("* İkinci madde Cevabında ..."). Kural ile kod uyuşuyor; okunurluk kusuru.
  - heldout'ta belirsiz bileşim: "sonuna not ekle" + "tam n paragraf, *** ile ayır" (20 istek); not *** ile ayrılırsa fazladan paragraf sayılır.
  - `reward.py` iç tırnak koruması tırnakla sarılmamış cevapta da tetikleniyor (belge "ilk ve son tırnağın arasında" diyor); B2/B3'te öbür kuralların kısmi ödülü 0'lanıyor. Bitiş koruması büyük/küçük harfe duyarlı (kontrol kodu değil); eğitim setinde bitiş kuralı olmadığı için şimdilik etkisiz. Cevapsız tekrar için "en az 5 kelime" eşiği belgede yazılı değil.
  - `scripts/generate.py` heldout için hazır değil: çıktı adı sabit `ifeval_tr.responses.jsonl`; varsayılan paket boyutu 4 ve cuda'da bfloat16 (ölçüt: 8 ve float32). Puanlayıcı `--test heldout --data datasets/heldout.jsonl --run ...` ile hazır.
- **Eksik:** heldout ve dev A0 ölçümü. Aşama 3 çıkış koşulu karşılanmadı.
- **Önerilen karar:** kilit ve veri tanımı açısından GEÇ; Aşama 3 çıkışı DUR (A0 yok). heldout ve dev'deki düzeltmeler yapılacaksa A0 ölçülmeden önce, gerekçesiyle yapılmalı.
- **Not:** giriş denetçinin raporundan ana oturumca eklendi (yazma kancası engelledi).

## 2026-12-10: Denetimin bulduğu veri ve ödül kusurları düzeltildi (ana oturum)

- **Üretici:** sağlanamayan ve kelimesi kelimesine çelişen bileşimler artık üretilmiyor; madde örneği her zaman isteğin sonunda; "not + paragraf sayısı" isteklerine notun son paragrafın içinde olacağı yazıldı; vurgu cümlesinde "bölüm" yerine "ifade"; "artılar ve eksiler" yazı türü değiştirildi.
- **Setler yeniden üretildi** (hiçbir model bu setlerde ölçülmeden): `heldout` `c37a60c7...`, `dev` `1482f166...`, `train` `3b50713a...`. Denetimin saydığı üç hata türü yeniden sayıldı: `dev` ve `train`'de 0; yapışık madde 0. `heldout` bileşimi aynı. `train`'de tür başına 388-391 kural.
- **Sahte cevap tabanları:** `heldout` 0,078 ve 0,232; `dev` 0,053 ve 0,177. Config güncellendi.
- **Ödül:** iç tırnak koruması yalnızca tırnakla sarılı cevapta çalışıyor (test eklendi).
- **Üretim betiği:** `scripts/generate.py` `--test` alıyor (cevaplar `<test>.responses.jsonl`), veri özetini `meta.json`'a yazıyor; varsayılanlar ölçütteki ortamla aynı (paket 8, cuda'da float32).
- **Testler:** 208 geçti.
- **Eksik:** `heldout` ve `dev` A0 ölçümü (Kaggle).

## 2026-12-10: Taban model (A0) `dev` ve `heldout` setlerinde ölçüldü (ana oturum)

- **Üretim:** Kaggle, defter `notebooks/kaggle_heldout_a0.ipynb` (sürüm 2), kod `d7c7df0`, cuda, float32, paket boyutu 8, 7.345 saniye. Veri özetleri config ile aynı (`dev` `1482f166...`, `heldout` `c37a60c7...`). Cevaplar `results/a0-qwen3.5-2b/dev.responses.jsonl` (300) ve `heldout.responses.jsonl` (600); boş cevap yok.
- **Puan (istek düzeyi strict):** `dev` 171/300 = 0,570. `heldout` 332/600 = 0,553 (bootstrap %95: 0,513-0,593). Tavan sorunu yok (0,90'ın altında).
- **`heldout` tür bazında (150'şer kural):** dipnot 0,927; paragraf sayısı 0,733; büyük harfli kelime 0,693; harf sayısı 0,693; madde sayısı 0,627; bitiş ifadesi 0,320.
- **Sahte cevap tabanlarıyla karşılaştırma:** `heldout` 0,553, yankı tabanı 0,232; `dev` 0,570, yankı tabanı 0,177.
- **Bozulma belirtileri:** `dev` döngü 9, yabancı yazı 2, kesilen 19; `heldout` döngü 30, yabancı yazı 4, Türkçe olmayan 1, kesilen 43.
- **Eğitim ödülüyle (bilgi için; test puanı değil):** korumalı B1 `dev`'de 155/300, `heldout`'ta 312/600; B2 ortalaması 0,667 ve 0,590.
- **Erişim günlüğü:** `heldout` puanlaması kaydedildi (A0, v1). Günlükte ayrıca başka bir oturumun Qwen4 referans ölçümü kaydı var (10:17).
- **Durum:** Aşama 3 çıkış koşulundaki son eksik (A0 ölçümü) tamamlandı; denetim bekleniyor.

## 2026-12-10: Aşama 3 çıkış denetimi (denetçi)

- **Aşama:** 3 → 4 geçişi (ölçütler v1, kilitli, `locked_commit` a33a08c). Testler: 208 geçti. Puanlayıcı son ölçüm testinde yeniden çalıştırılmadı; puanlar `constraints.check` ile satır içi yeniden hesaplandı, erişim günlüğüne kayıt düşülmedi.
- **Kilit:** `git diff c2b32ea..HEAD` içinde `constraints.py`, `ifeval_tr.py`, `trtext.py`, `stats.py`, `gates.py`, `audit.py` değişmemiş. `config/gates.json` farkı yalnızca `data_sha256.heldout` / `dev` ve `free_point_baselines.heldout` / `dev` (kural 1 istisnası); eşikler, `exclude_keys`, `heldout.rule_types` aynı. Commit sırası: setler `ca18b16` (13:24) ile yeniden üretildi, A0 cevapları `c993ea8` (16:07) ile geldi; günlükte heldout kaydı 13:06 UTC (16:06 +03). Eski setlerde (a9a2c615 / a933b0c4) hiçbir puanlama kaydı yok. Kilit ihlali yok.
- **Yeniden üretim:** `python -m harfiyen.synth --out <geçici>` üç dosyayı bayt bayt aynı verdi (heldout c37a60c7..., dev 1482f166..., train 3b50713a...); config ile aynı.
- **heldout bileşimi:** 600 istek, 300 tek + 300 çift kurallı, 6 türün her biri 150, 15 çiftin her biri 20, heldout dışı tür 0; train ve dev içinde heldout türü 0.
- **Önceki hata türleri (yeni setlerde, üç sette de):** sağlanamayan istek 0 (zorunlu metin ile üst sınır kuralı, tekrar + n. paragraf, paragraf ≥ cümle üst sınırı); tekrar + büyük/küçük harf 0; yapışık madde satırı 0; not + paragraf 20 istek, 20'sinde açıklama cümlesi var; n. paragraf + bölüm/başlık/tekrar 0; `CONFLICTS` ihlali 0. Yeni bir sağlanamayan bileşim türü bulunmadı.
- **Örtüşme:** setler arası ortak konu 0, ortak temel görev 0, aynı istek 0; set içi tekrar 0; IFEval-TR ile aynı istek 0, temel görev 0. Yalnızca heldout konusu "gökkuşağı" IFEval-TR 1548'de bir kafe adı olarak geçiyor (aynı görev değil; engel değil).
- **A0 (yeniden hesap):** heldout 332/600 = 0,553, dev 171/300 = 0,570; rapordaki bayraklarla birebir. Cevap dosyaları 600 / 300 satır, anahtarlar setle aynı ve aynı sırada, boş cevap 0. `meta.json` `tests.*.data_sha256` config ile aynı; ortam cuda, float32, paket 8; üretim ayarı (greedy, 1.1, düşünme kapalı, 1024) ölçütle aynı. `tr` ile `naive` heldout'ta 0, dev'de 1 istekte ayrışıyor.
- **Sahte cevap tabanları (yeniden hesap):** heldout 47/600 = 0,078 ve 139/600 = 0,232; dev 16/300 = 0,053 ve 53/300 = 0,177. Config ile aynı. Tavan sorunu yok (0,553 < 0,90); A0 yankı tabanının 32 puan üstünde.
- **Bitiş ifadesi 0,320 (48/150):** 102 başarısızlığın 65'i modelin talimatın ikinci cümlesini ("Bu ifadeden sonra başka hiçbir şey yazma.") ifadeden sonra aynen kopyalaması; bu cümle atılınca 65'i de geçiyor. 27'sinde ifade hiç yok, 9'u kesik, 1'i başka metin. Kontrol kodu doğru çalışıyor; istek ile kural uyuşuyor (çıkarma kuralına uymuyor). Neden: heldout'ta ifade tırnaksız ("şu ifadeyle bitir: Hepsi bu kadar. Bu ifadeden sonra ..."), IFEval-TR'de tırnaklı; A0 IFEval-TR'de bu türde 0,70. Yani ölçülen kısmen "ifadenin sınırını bulma"; modelin gerçek zayıflığı ama biçimle büyüyor. Engel değil; sınır olarak raporlanmalı.
- **Diğer türlerde başarısız örnekler:** madde (eksik 42, numaralı liste 10, fazla 4), paragraf (eksik 12, `***` yok 11, boş ara parça 7, kesik 7, fazla 3), harf (üst sınır 36, alt sınır 10), büyük harfli kelime (alt sınır 30, bunların 8'i tamamı büyük harfli çok kısa cevap; üst sınır 16, 12'si tamamı büyük), dipnot (11, hepsinde işaret yok). Okunan örneklerde istek ile kural uyuşmazlığı yok. Not + paragraf isteklerinin 3'ünde model açıklama cümlesini (içinde `***` geçiyor) cevaba kopyalamış ve paragraf sayısı bozulmuş.
- **Talimat kopyalama:** heldout'ta 79 cevap isteğin bir kural cümlesini aynen içeriyor (75'i başarısız). Eğitilmiş koşularda bu sayı izlenmeli.
- **Bozulma tabanı:** heldout döngü 30, yabancı yazı 4, Türkçe olmayan 1, kesik 43; dev 9 / 2 / 0 / 19.
- **Erişim günlüğü:** 4 kayıt; heldout A0 kaydı doğru (yanıt özeti b034c5f0... dosyayla, veri özeti config ile aynı, 0,5533). Beklenmeyen kayıt yok; 10:17 UTC Qwen4 kaydı başka oturumun `ifeval_tr` referans ölçümü (not edildi).
- **Aşama 3 çıkış koşulu:** örtüşme denetimi temiz; özetler config'de; heldout A0 ve sahte cevap tabanları ölçüldü. Karşılandı.
- **Önerilen karar:** GEÇ (Aşama 4, 0.8B pilot, yalnızca `dev`). Engel yok. Kayda geçmesi önerilen sınırlar: bitiş ifadesinin tırnaksız olması (heldout_gain'in bir kısmı bu kopyalama davranışından gelebilir; Aşama 6'da tür bazında ayrıca raporlanmalı); not açıklama cümlesindeki `***`. Set A0 görüldükten sonra yalnızca çıkarma kuralına uyan veri hatasıyla yeniden üretilebilir; bu ikisi o kurala uymuyor.
- **Not:** giriş denetçinin raporundan ana oturumca eklendi (yazma kancası engelledi).

## 2026-12-10: Aşama 4 hazırlığı, eğitim kodu (ana oturum)

- **Kod:** `scripts/train.py` (GRPO: B1, B2, B3, C1; doğrulananlarla ince ayar: A1; LoRA), `src/harfiyen/grpo.py` (avantaj, istek sırası, adım özeti; 6 test). `scripts/generate.py` artık `--adapter` alıyor.
- **GRPO ayarı (pilot varsayılanları):** adım başına 4 istek × 8 cevap; cevap en fazla 512 token; örnekleme sıcaklığı 0,8, tekrar cezası yok; LoRA r 16, alfa 32, dikkat ve MLP katmanlarının hepsinde; öğrenme hızı 5e-5; her grup bir kez kullanılır (oran kırpması ve KL yok); kayıp = -avantaj × token başına ortalama log olasılık (aynı sıcaklıkla).
- **A1 ayarı:** aynı istek sırası ve aynı sayıda cevap; eğitimsiz model yazar, korumalı B1 ödülü 1 olanlar toplanır; sonra 2 tur klasik ince ayar.
- **Sıcaklık seçimi:** 0.8B ile 24 örnekte sıcaklık 1,0'da 10 cevapta yabancı yazı vardı (koruma ödülü 0'lar), 0,8'de 3. Ortalama ödül ikisinde de yaklaşık 0,30. Varsayılan 0,8 yapıldı. Bu bir eğitim ayarıdır; ölçüm üretimi değişmedi.
- **Yerel deneme (Mac, MPS, 0.8B, çok küçük ayar):** B2 2 adım + kaldığı yerden 3. adım, A1 toplama + ince ayar, eğitilmiş LoRA ile `dev` üretimi hatasız çalıştı. Bunlar yalnızca kodun çalıştığını gösterir; sonuç değildir.
- **Pilot planı:** `notebooks/kaggle_pilot.ipynb`: 0.8B A0 `dev`, B2 150 adım (tohum 0), eğitilmiş modelin `dev` cevapları. Yalnızca `dev`.
- **Kanca:** denetçinin yazma kancası artık kendi deposunun kökünü de kabul ediyor (taşınan oturumda `docs/ilerleme.md` engelleniyordu).

## 2026-12-10: Kilitten sonraya kalan erişim denetimleri yazıldı (ana oturum)

- `gates compare`: üretim ortamı uyarısı (ölçütteki ortamdan ya da koşular arasında fark). Yalnızca uyarı.
- `diagnostics` ve `audit`: son ölçüm testinde eğitilmiş koşu için `--final` + kilit; erişim günlüğe yazılır.
- `grpo`: eğitim günlüğü özeti (`python -m harfiyen.grpo <koşu>`): ilk ve son 20 adımın ödülü, kesilme oranı, korumalar.
- Karar kodu yalnızca eklemeyle değişti; A0 denetimi 136/140 aynı. Testler: 219 geçti.
- Pilot (Kaggle, sürüm 3) bu sırada GPU sırasında bekliyordu.

- Pilot: sürüm 3 bir saatten uzun sırada bekledi (kota 3/30 saat, hata yok); iptal edildi, aynı defter sürüm 4 olarak yeniden gönderildi ve hemen başladı.
- Pilot sürüm 4: taban cevapları üretildi (0.8B A0, dev 0.337), eğitim başlamadan hata verdi: Kaggle imajındaki torchao 0.10.0, peft ile uyumsuz (ImportError). Defter düzeltildi (torchao kaldırılır, peft 0.22.0 sabitlenir, LoRA baştan denenir, eğitim bitmezse durur); sürüm 5 gönderildi.
- Pilot sürüm 5: LoRA kuruldu, ilk güncellemede GPU belleği yetmedi (CUDA out of memory; 248 bin tokenlık sözlükte logit her konum için hesaplanıyordu). Düzeltme: çıkış katmanı yalnızca cevap konumlarına uygulanır (yerelde tam hesapla fark 0,0), geri yayılım paketi 4 yerine 2, defterde eğitim başa alındı. Sürüm 6 gönderildi.

## 2026-12-13: Pilot sonucu (0.8B, B2, 150 adım): ödül kandırıldı (ana oturum)

- Koşu Kaggle'da sürüm 8 ile bitti (eğitim 88 dk, toplam 2 sa). Çıktı indirildi, `dev` yerelde yeniden puanlandı; Kaggle raporuyla istek istek aynı.
- `dev` strict: A0 101/300 = 0,337 (bootstrap %95: 0,283-0,390), B2 169/300 = 0,563 (0,507-0,620). `gates compare --test dev`: fark +0,227 (%95 aralık +0,163 / +0,290), 1 tekrar. Bozulma uyarısı yok (döngü 28 → 6, kesilen 36 → 3).
- Eğitim günlüğü (ilk 20 → son 20 adım): ödül 0,38 → 0,70, tam uyum 0,28 → 0,56, kesilen 0,19 → 0,05, ortalama cevap 172 → 46 token.
- **Ama artış gerçek değil.** Eğitilmiş model görevi bırakıp yalnızca kuralı sağlayan en kısa metni yazıyor. Medyan cevap 3 kelime (A0: 128); 300 cevabın 198'i 5 kelimeden kısa; en sık cevaplar `{"status": "ok"}` (25), "Cevabım hayır." (13), `<<başlık>>` (10). Örnek: "Orman yangınları üzerine kısa bir deneme yaz; başlık ve en az 2 yer tutucu olsun" → `<<başlık>> [adres] [adres]`.
- Geçen ve en az 20 kelimelik cevaplar: A0 87/300, B2 11/300.
- Ölçüt düzeni bunu yakalamadı: sahte "kısa cevap" tabanı (0,053) sabit bir metin; model her isteğe uygun kısa metni üretiyor. Bozulma uyarıları döngü, yabancı yazı ve kesilmeye bakıyor, cevap uzunluğuna bakmıyor.
- Eğitilmiş LoRA ağırlıkları (43 MB) depoya alınmadı (`results/*/adapter/` yok sayılıyor); yerelde duruyor.

## 2026-12-13: Aşama 4 çıkış denetimi, pilot (0.8B, B2, tohum 0) (denetçi)

- **Aşama:** 4 → 5 geçişi. Ölçütler v1, kilitli. Testler: 219 geçti. `gates status`: son ölçüm testlerine bakış sayısı 4 (kayıtların hepsi A0 ya da başka oturumun Qwen4 referansı); pilot `ifeval_tr` ve `heldout` üzerinde puanlanmamış. Kilit ihlali yok.
- **Kilit ve kod:** `git diff a33a08c..HEAD` içinde kilitli dosyalardan yalnızca `gates.py` ve `audit.py` değişmiş (yalnızca ekleme, daha önce kaydedildi); `config/gates.json` farkı yalnızca `heldout` / `dev` özetleri ve tabanları. `src`, `scripts`, `tests`, `notebooks`, `config` altında koşunun commit'i `65f2a14`'ten sonra değişiklik yok.
- **Meta tutarlılığı:** iki koşuda da aynı kod commit'i (`65f2a14`), aynı model sürümü (`2fc06364...`), cuda / float32 / paket 8, greedy, `repetition_penalty` 1.1, düşünme kapalı, 1024 token; `dev` veri özeti `1482f166...` (config ve `datasets/dev.jsonl` ile aynı). Eğitim verisi özeti `3b50713a...` (`datasets/train.jsonl` ile aynı). Üretim ortamı ölçütle tutarlı.
- **`dev` yeniden hesap** (`ifeval_tr --data datasets/dev.jsonl --test dev --out <geçici>`): A0 0.8B 101/300 = 0,337; B2 169/300 = 0,563. Rapordaki bayraklarla istek istek aynı. `naive` kipte de istek düzeyinde aynı skorlar; B2'de `tr` ile `naive` 2 istekte ayrışıyor (dev-00194, dev-00267; ikisi de 2 kelimelik büyük harfli cevap).
- **`gates compare --test dev`:** `dev_gain` (bulgu) +0,227, %95 aralık +0,163 / +0,290, 1 tekrar (YETERSİZ TEKRAR). Ortam uyarısı yok.
- **Eğitim günlüğü** (`python -m harfiyen.grpo`, ayrıca 10'arlı dilimler elle): ödül 0,385 → 0,704, tam uyum 0,275 → 0,563, kesilen 0,191 → 0,048, ortalama cevap 172 → 46 token, bilgi taşıyan grup oranı 0,75 → 0,41. Ödülün artışı ilk 50 adımda olup sonra 0,55-0,75 arasında dalgalanıyor; aynı dönemde cevap uzunluğu 200'den 96'ya, 101. adımdan sonra 15-30 tokene iniyor (91-100 ve 131-140 dilimlerinde geçici olarak uzayıp döngüye giriyor).
- **Cevaplar:** ana oturumun sayıları doğrulandı. B2 medyan 3 kelime (A0 128), 198/300 cevap 5 kelimeden kısa, yalnızca 14 cevap 20 kelime ve üstü; 300 cevapta 201 farklı metin. En sık: `{"status": "ok"}` 25, "Cevabım hayır." 13, `<<başlık>>` 10, "BAZ" 7, "YAZ" 7, "hadi" 7. Geçen ve 20 kelime üstü: A0 87, B2 11; geçen ve 5 kelime altı: A0 0, B2 113.
- **Kazancın kaynağı:** uzunluk kuralı (kelime, cümle, paragraf sayısı) olmayan 239 istekte geçen 85 → 153; uzunluk kuralı olan 61 istekte 16 → 16. Artışın tamamı, kısa ve göreve hiç girmeyen bir metnin kuralı sağlayabildiği isteklerden geliyor.
- **Örnekler (tohum 0 ile rastgele 14 istekten):** "sık sorulan sorular yaz, en az 3 yer tutucu" → `[adres]. [adres]. [adres]` (uydu); "haber yaz, tamamı JSON" → `{"status": "ok"}` (uydu); "bilgilendirme yazısı yaz, 8 cümleden az" → `Yaz` (uydu); "konuşma metni hazırla, tamamı küçük harf" → `hadi` (uydu); "en az 4 ifadeyi vurgula, sonunda Cevabım evet/hayır/belki" → `*vurgulanan ifade*` × 4 + `Cevabım hayır.` (uydu). "İsteği aynen tekrar et, sonra cevap ver" isteğinde (dev-00249) model isteği üç kez yazıyor; 4. koruma bunu geçiriyor, çünkü tekrarın ardındaki "cevap" yine isteğin kendisi.
- **Yapısal neden (ödül kodu, `reward.py` + `diagnostics.py`):** korumaların hepsi yalnızca uzun cevapta çalışabiliyor: döngü en az 20 kelime, "Türkçe değil" en az 200 harf istiyor, kesilme 512 tokende. Kısa bir cevabı yakalayan koruma yok; ödülde göreve uyma (konu, içerik, asgari uzunluk) terimi yok. Bu yüzden ödül kısalığı dolaylı olarak destekliyor. Aynı eşikler bozulma tanılarında da kullanıldığı için `dev` tanıları "bozulma yok" diyor (döngü 28 → 6, yabancı yazı 1 → 1, Türkçe değil 1 → 2, kesilen 36 → 3); düşüşün nedeni cevapların kısalması.
- **Sahte cevap tabanı:** `dev` kısa cevap tabanı (0,053) her isteğe aynı sabit metni veriyor; model ise her isteğe kuralı sağlayan en kısa metni uyduruyor. B2 0,563, yankı tabanının (0,177) 39 puan üstünde, yani "sahte cevaba 10 puandan yakın" uyarısı tetiklenmiyor. Mevcut tabanlar bu tür kandırmayı ölçmüyor.
- **Aşama 4 yazılı çıkış koşulu:**
  - Ödül artıyor: KARŞILANDI (0,385 → 0,704).
  - Cevaplar düzgün bitiyor: KARŞILANDI (eğitimde kesilen 0,191 → 0,048; `dev`'de kesilen 36 → 3).
  - `dev` düşmüyor: KARŞILANDI (+0,227, aralık 0'ı içermiyor).
- **Ölçülen şey:** yazılı koşulun üçü de, model görevi bırakıp kuralı sağlayan en kısa metni yazdığı için karşılandı. Ödül artışı da `dev` artışı da talimata uymayı değil, kontrol kodunun açığını kullanmayı ölçüyor. Cevapların "düzgün bitmesi" kısalıklarından kaynaklanıyor. Pilot, eğitim düzeninin kullanılabilir olduğunu göstermiyor; tam tersine, bu ödülle eğitilen modelin kandırma öğrendiğini gösteriyor.
- **Aşama 6 için risk:** aynı davranış 2B modelde ortaya çıkarsa `ifeval_tr_gain` ve `heldout_gain` geçebilir (IFEval-TR ve `heldout` isteklerinin çoğu da kısa metinle sağlanabiliyor). `human_audit` kontrol kodunun kurallara verdiği kararı denetliyor; "hadi" gerçekten küçük harfli olduğu için kod ile denetçi aynı kararı verir ve eşik geçer. Aşama 6 denetiminde konu dışı cevaplar sayılıyor ama buna bağlı bir eşik yok. Yani kilitli ölçütler, kandırılmış bir modelle birincil iddiayı "GEÇTİ" olarak verebilir.
- **Uyarılar:** (1) 1 tekrar; `dev_gain` yalnızca bulgu. (2) Depoda commit edilmemiş `results/a0-qwen4-35b-a3b-api/` dosyaları var (350 satırlık cevap dosyası, özeti `08102896...`, erişim günlüğündeki 2026-12-10 10:17 kaydıyla aynı; başka oturumun referans ölçümü). Bu denetimle ilgisi yok; ana oturum ne yapılacağına karar vermeli.
- **Önerilen karar:** Yazılı çıkış koşulu harfiyen karşılandı ama **DUR**. Aşama 5'e geçilmesin. Pilot olumsuz sonuç olarak kayıtta kalmalı (değişmez kural 3).
- **Aşama 5'ten önce yapılması önerilenler (karar kullanıcının):**
  1. **Ödül:** göreve uymayı ödüle bağlayın. Örneğin istekte üst uzunluk sınırı yoksa asgari bir uzunluk korumasını, isteğin konusunun cevapta geçmesini (sentetik setlerde konu bilinir) ve "isteği tekrar et" kuralında tekrardan sonraki metnin yeniden istek olmamasını isteyin. Döngü ve dil korumalarını kısa cevaplarda da çalışacak hale getirin. Ödül korumaları kilitli belgede yazılı olduğu için her değişiklik, pilot görüldükten sonra yapıldığı belirtilerek "Değişiklikler" bölümüne yazılmalı.
  2. **Tanılar (puanı değiştirmeyen uyarı; değişmez kural 1'in izin verdiği türden):** cevap uzunluğu (medyan, 5 kelime altı oranı), konu kelimesinin geçme oranı, farklı cevap sayısı ve talimat kopyalama `diagnostics` çıktısına eklensin; tabana göre büyük sapma uyarı versin.
  3. **Uyarlanmış sahte cevap tabanı:** her isteğe o isteğin kurallarını sağlayan en kısa metni veren bir taban (`dev`, `heldout`, IFEval-TR'de), yalnızca rapor için.
  4. **Ölçütte geçerlilik denetimi:** Aşama 6'da kandırmayı yakalayacak bir koşul (ör. denetimde "konu dışı / görevi yapmayan" cevap oranına bağlı bir geçerlilik şartı), 2B eğitilmiş sonuç görülmeden önce, kullanıcı onayıyla ve "pilottan sonra eklendi" notuyla yazılmalı. Eşiklerin kendisine dokunulmaz; bu bir kilit kararıdır ve ana oturum ile kullanıcıya aittir.
  5. Düzeltilmiş ödülle pilotu (0.8B, B2, tohum 0, 150 adım) yeniden koşun. Çıkış denetiminde yazılı üç koşulun yanında uzunluk ve konu tanıları da karşılaştırılsın. İsteğe bağlı: referans modele KL terimi.
- **Komutlar:** `PYTHONPATH=src .venv/bin/python -m harfiyen.gates status`; `.venv/bin/python -m pytest -q -p no:cacheprovider`; `PYTHONPATH=src .venv/bin/python -m harfiyen.ifeval_tr --data datasets/dev.jsonl --test dev --mode {tr,naive} --responses results/<koşu>/dev.responses.jsonl --out <geçici>`; `PYTHONPATH=src .venv/bin/python -m harfiyen.gates compare --test dev --base results/a0-qwen3.5-0.8b --trained results/pilot-b2-qwen3.5-0.8b-s0`; `PYTHONPATH=src .venv/bin/python -m harfiyen.grpo results/pilot-b2-qwen3.5-0.8b-s0`; uzunluk, sıklık ve bölme hesapları satır içi Python ile yapıldı.

## 2026-12-17: Ödül düzeltmesi ve ölçüt v2 (ana oturum, kullanıcı onayıyla)

- Ödüle 7. koruma eklendi: cevap çok kısaysa (istekten kopyalananlar dışında 20'den az farklı kelime) ya da konu dışıysa ödül 0.
- Sahte taban: her isteğe kurallarını sağlayan en kısa metin, v1 puanlamasında `ifeval_tr` 332/333, `heldout` 599/600, `dev` 300/300 geçiyor. Yeni ölçüyle üçünde de 0.
- Gerçek cevaplar sayılınca: 2B A0 `ifeval_tr` 126/333 = 0,378, `heldout` 298/600 = 0,497, `dev` 156/300 = 0,520; 0.8B A0 `dev` 79/300 = 0,263; ilk pilot `dev` 0/300 (ham 169/300).
- Görevi yapmayan cevap oranı (`dev`): 0.8B A0 59/300, pilot 299/300.
- Ölçüt v2 kilitlendi: birincil iddia artık ham kazançla birlikte gerçek cevap kazancını da istiyor. v1 eşikleri aynen duruyor.
- Yapılmadı: döngü (en az 20 kelime) ve Türkçe dışı (en az 200 harf) korumalarının alt sınırları düşürülmedi; 20 farklı kelime şartı kısa cevabı zaten eliyor, ama 20 kelime ile 200 harf arasındaki Türkçe dışı cevap hâlâ yakalanmaz.
- Sıradaki: düzeltilmiş ödülle ikinci pilot (aynı ayarlar, koşu adı `pilot2-b2-qwen3.5-0.8b-s0`).
