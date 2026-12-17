# Harfiyen

Türkçe talimat takibi için doğrulanabilir ödülle eğitim. Küçük bir dil modeline, cevabın kurala uyup uymadığını kodla kontrol ederek ödül veriyoruz; sonra sonucu ölçüyoruz.

*Alt başlık: küçük dil modellerinde Türkçe talimat takibi için doğrulanabilir ödüllü pekiştirmeli öğrenme.*

**Durum (2026-12-10):** kontrol kodu, puanlayıcı ve başarı ölçütleri hazır. Eğitimsiz taban model ölçüldü (IFEval-TR birincil 333 istekte 0,471; CETVEL alt kümesi 0,589). Henüz hiçbir model eğitilmedi.

## İçindekiler

| Yol | Ne işe yarar |
|---|---|
| `src/harfiyen/trtext.py` | Türkçeye duyarlı metin araçları: I/ı ve İ/i, kesme işaretli ekler (Türkiye'nin tek kelime), kısaltmalar (Dr., vb.), sıra sayıları (3. sınıf). `naive` modu İngilizce mantığı taklit eder; "kontrol kodunun Türkçeye uygun olması fark yaratıyor mu?" ablasyonu için. |
| `src/harfiyen/constraints.py` | IFEval-TR'deki 24 kural türünün kontrol kodu |
| `src/harfiyen/ifeval_tr.py` | IFEval-TR puanlayıcısı: strict/loose, istek ve kural düzeyi, kural türüne göre döküm |
| `src/harfiyen/stats.py` | Bootstrap güven aralığı, eşleşik fark |
| `scripts/fetch_ifeval_tr.py` | Veriyi indirir (`data/` altına, depoya girmez) |
| `scripts/audit_ifeval_tr.py` | Kural argümanları istek metniyle tutarlı mı? |
| `src/harfiyen/gates.py` | Başarı eşiklerinin denetimi: son ölçüm testine kilitsiz bakmayı engeller, her bakışı kaydeder |
| `config/gates.json`, `docs/basari-olcutleri.md` | Başarı ölçütleri (makine ve insan için) |
| `docs/ilerleme.md` | Aşama aşama ilerleme günlüğü |
| `.claude/agents/basari-denetcisi.md` | Opus 5.5 ile çalışan başarı denetçisi agent'ı |
| `scripts/hooks/denetci_yazma_siniri.py` | Denetçinin yalnızca günlüğe ve `results/` altına yazabilmesini sağlayan kanca |
| `scripts/generate.py` | Yerel modelden cevap üretimi (açgözlü, tekrar cezası 1.1) |
| `scripts/generate_api.py` | Barındırılan modelden (OpenAI uyumlu API) cevap üretimi; anahtar ortam değişkeninden okunur |
| `src/harfiyen/audit.py` | Elle denetim: örnek seçme, tıklamalı denetim sayfası ve kontrol koduyla uyum hesabı |
| `src/harfiyen/diagnostics.py` | Bozulma belirtileri: tekrar döngüsü, dil kayması, kesilen cevap sayıları |
| `scripts/fetch_cetvel.py`, `scripts/eval_cetvel.py` | Bilgi kaybı ölçümü: CETVEL'in üç çoktan seçmeli görevi (1.792 soru) |
| `results/` | Koşu sonuçları ve son ölçüm testi erişim günlüğü |
| `tests/` | 185 test |

## Kullanım

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/python scripts/fetch_ifeval_tr.py
.venv/bin/python -m pytest -q
PYTHONPATH=src .venv/bin/python -m harfiyen.ifeval_tr --responses cevaplar.jsonl --run results/<koşu>
```

`cevaplar.jsonl` her satırda `{"key": "1000", "response": "..."}` içerir. `results/<koşu>/meta.json` koşulu belirtir (`{"condition": "A0", "model": "...", "seed": null}`); rapor aynı klasöre yazılır ve hem 350 isteklik hem 333 isteklik (birincil) skor basılır. Koşusuz deneme puanlaması için `--run` yerine `--adhoc` kullanılır.

## Kaggle'da taban ölçümü

`notebooks/kaggle_baseline.ipynb` dosyasını Kaggle'a yükle (Create → New Notebook → File → Import Notebook), GPU ve interneti aç, hücreleri sırayla çalıştır. Not defteri depoyu klonlar, veriyi indirir, Qwen3.5-2B ile 350 cevabı üretir, puanlar ve sonuçları `harfiyen-results.zip` olarak verir. Zip'in içeriği `results/` klasörüne açılır.

## Başarı denetimi

Ölçütler [docs/basari-olcutleri.md](docs/basari-olcutleri.md) dosyasında. İlk eğitimden önce v1 olarak kilitlendiler; ilk pilot ödülü kandırınca, 2B modelin eğitilmiş hiçbir sonucu görülmeden, yalnızca koşul ekleyen v2 yazıldı. Her aşamanın sonunda `basari-denetcisi` agent'ı sonuçları eşiklerle karşılaştırır ve [docs/ilerleme.md](docs/ilerleme.md) dosyasına yazar. Claude Code'da "basari-denetcisi ile durumu denetle" demek yeterli.

```bash
PYTHONPATH=src .venv/bin/python -m harfiyen.gates status
PYTHONPATH=src .venv/bin/python -m harfiyen.gates compare --test dev --base results/<A0 koşusu> --trained results/<koşu>
```

Son ölçüm testleri (`ifeval_tr`, `heldout`) eğitilmiş modellerle yalnızca `--final` ile ve ölçütler kilitliyken karşılaştırılabilir; her bakış `results/test_erisim_gunlugu.jsonl` dosyasına yazılır.

## Bilinen sınırlar ve veri sorunları

- **Resmî puanlama kodu yok.** [IFEval_tr](https://huggingface.co/datasets/bezir/IFEval_tr) veri kartında "Repository: COMING SOON" yazıyor. Buradaki puanlayıcı IFEval mantığını izler ama resmî kodla aynı olduğu doğrulanmadı; sayıları başkalarının sayılarıyla doğrudan karşılaştırma.
- **On yedi istekte veri hatası** (350 istekten 17'si; ilk üçünü `scripts/audit_ifeval_tr.py` bulur, kalanı taban denetiminde ve sonraki taramada görüldü): kural kendi istek metniyle uyuşmuyor, yani isteğe harfiyen uyan bir cevap "uymadı" sayılabiliyor.
  - `1012`: `prompt_to_repeat` ("küçüktür işaretleri") istekteki metinden ("çift açılı ayraçlar") farklı.
  - `2395`: yasak kelimeler `['ucuz', 'yenijson']`; istek 'json', 'ucuz' ve 'yeni' diyor.
  - `5116`: `first_word` "president"; istek "Cumhurbaşkanı" diyor.
  - `5029`: kural "hepsi büyük harf"; istek "hepsi küçük harf" diyor.
  - `2078`: kural tam 1 madde; istek "birkaç madde" diyor ve iki madde örneği veriyor.
  - `1174`: kural "o harfi 6'dan az"; istek "en az 6 kere" diyor.
  - `5053`: kural tam 8 madde; istek 5 madde istiyor.
  - `5101`: kural "100 kelimeden az"; istek "500 kelimeden kısa" diyor.
  - `5026`: kural "a harfi en az 50"; istek "en az 40" diyor.
  - `1879`: kural "en az 60 cümle"; istek "60 cümleyi geçmeyecek" diyor.
  - `3691`: kural "virgül yok"; istek "virgül içermeli" diyor.
  - `2180`: kural tam 5 bölüm; istek "en az 5 bölüm" diyor.
  - `5057`: kural tam 4 madde; istek "en az 4 adım" diyor.
  - `1287` (ilki): kural "hepsi küçük harf"; istekte böyle bir şart yok, örnek maddeler büyük harfle başlıyor.
  - `5078`: kural cevapta tam 3 büyük harfli kelime istiyor; istek yalnızca "ülkenin adını 3 kere büyük harfle yaz" diyor ("ABD" ya da üç kelimelik ad "uymadı" sayılıyor).
  - `5055`, `5056`: kural paragrafları boş satırla ayrılmış bekliyor; istek ayracı söylemiyor (benzer 25 istek söylüyor).
  
  Sonuçları bu on yedisi dahil ve hariç raporlamak gerekir.
- **Tekrar eden dört anahtar.** `1220`, `1287`, `5050` ve `5084` anahtarları veri setinde ikişer farklı istekte kullanılmış. Yükleyici ikincileri `1220#2` gibi adlandırır; ayırmazsak bir isteğe diğerinin cevabı puanlanır.
- **Taban değerler.** Her isteğe "Merhaba dünya." yazan sahte cevap birincil 333 istekte istek düzeyinde strict %11,1, isteği aynen yansıtan sahte cevap %28,2 alıyor. Eğitilmiş bir modelin skoru bu tabanlarla birlikte okunmalı.
- **Sayım farkı.** 350 gerçek Türkçe istek metninde `naive` kelime sayımı 87 istekte, cümle sayımı 53 istekte `tr` modundan farklı çıkıyor.
- Anahtar kelime kuralları yüzey biçimine bakar; ekli biçimleri ("işler" → "iş") tanımaz.
- `change_case:turkish_*` yalnızca büyük/küçük harfe bakar; dil kontrolü henüz yok.
