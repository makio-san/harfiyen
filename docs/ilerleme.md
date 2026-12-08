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

