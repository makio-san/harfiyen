# Harfiyen

Türkçe talimat takibi için doğrulanabilir ödülle eğitim. Küçük bir dil modeline, cevabın kurala uyup uymadığını kodla kontrol ederek ödül veriyoruz; sonra sonucu ölçüyoruz.

*Alt başlık: küçük dil modellerinde Türkçe talimat takibi için doğrulanabilir ödüllü pekiştirmeli öğrenme.*

**Durum (Hafta 1):** kural kontrol kodu ve IFEval-TR puanlayıcısı hazır. Henüz hiçbir model eğitilmedi ya da ölçülmedi.

## İçindekiler

| Yol | Ne işe yarar |
|---|---|
| `src/harfiyen/trtext.py` | Türkçeye duyarlı metin araçları: I/ı ve İ/i, kesme işaretli ekler (Türkiye'nin tek kelime), kısaltmalar (Dr., vb.), sıra sayıları (3. sınıf). `naive` modu İngilizce mantığı taklit eder; "kontrol kodunun Türkçeye uygun olması fark yaratıyor mu?" ablasyonu için. |
| `src/harfiyen/constraints.py` | IFEval-TR'deki 24 kural türünün kontrol kodu |
| `src/harfiyen/ifeval_tr.py` | IFEval-TR puanlayıcısı: strict/loose, istek ve kural düzeyi, kural türüne göre döküm |
| `src/harfiyen/stats.py` | Bootstrap güven aralığı, eşleşik fark |
| `scripts/fetch_ifeval_tr.py` | Veriyi indirir (`data/` altına, depoya girmez) |
| `scripts/audit_ifeval_tr.py` | Kural argümanları istek metniyle tutarlı mı? |
| `tests/` | 125 test |

## Kullanım

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/python scripts/fetch_ifeval_tr.py
.venv/bin/python -m pytest -q
PYTHONPATH=src .venv/bin/python -m harfiyen.ifeval_tr --responses cevaplar.jsonl --mode tr
```

`cevaplar.jsonl` her satırda `{"key": "1000", "response": "..."}` içerir.

## Bilinen sınırlar ve veri sorunları

- **Resmî puanlama kodu yok.** [IFEval_tr](https://huggingface.co/datasets/bezir/IFEval_tr) veri kartında "Repository: COMING SOON" yazıyor. Buradaki puanlayıcı IFEval mantığını izler ama resmî kodla aynı olduğu doğrulanmadı; sayıları başkalarının sayılarıyla doğrudan karşılaştırma.
- **Üç istekte veri hatası** (350 istekten 3'ü; `scripts/audit_ifeval_tr.py` bulur): kural argümanı kendi istek metniyle çelişiyor.
  - `1012`: `prompt_to_repeat` ("küçüktür işaretleri") istekteki metinden ("çift açılı ayraçlar") farklı.
  - `2395`: yasak kelimeler `['ucuz', 'yenijson']`; istek 'json', 'ucuz' ve 'yeni' diyor.
  - `5116`: `first_word` "president"; istek "Cumhurbaşkanı" diyor.
  
  Sonuçları bu üçü dahil ve hariç raporlamak gerekir.
- **Taban değerler.** Her isteğe "Merhaba dünya." yazan sahte cevap istek düzeyinde strict ≈ %11, isteği aynen yansıtan sahte cevap ≈ %27 alıyor. Eğitilmiş bir modelin skoru bu tabanlarla birlikte okunmalı.
- **Sayım farkı.** 350 gerçek Türkçe istek metninde `naive` kelime sayımı 87 istekte, cümle sayımı 53 istekte `tr` modundan farklı çıkıyor.
- Anahtar kelime kuralları yüzey biçimine bakar; ekli biçimleri ("işler" → "iş") tanımaz.
- `change_case:turkish_*` yalnızca büyük/küçük harfe bakar; dil kontrolü henüz yok.
