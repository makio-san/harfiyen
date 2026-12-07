"""CETVEL alt kümesi: bilgi kaybı ölçümü için çoktan seçmeli üç görev.

Eğitim modele kurallara uymayı öğretirken bildiklerini unutturabilir. Bunu görmek için
CETVEL'in (KUIS-AI, arXiv:2508.16431) çoktan seçmeli görevlerinden üçü kullanılır:

    exams_tr     lise sınav soruları (mhardalov/exams, crosslingual_tr, validation)
    belebele_tr  okuduğunu anlama (facebook/belebele, tur_Latn, test)
    xcopa_tr     neden-sonuç, sağduyu (cambridgeltl/xcopa, tr, test)

Ölçüm: soru sohbet biçiminde sorulur, modelin ilk cevap token'ında seçenek harflerine (A, B, ...)
verdiği puanlar karşılaştırılır; en yüksek puanlı harf modelin cevabıdır. Tek ileri geçiş,
üretim yok, rastgelelik yok. Sonuç: görev başına doğruluk ve üç görevin düz ortalaması (mean).

Not: veri setleri CETVEL'inkiyle aynı, ama istek biçimi bu projeye özgü (CETVEL devam metni
olasılığını ölçer). Buradaki sayılar CETVEL tablosundaki sayılarla karşılaştırılamaz; yalnızca
aynı modelin eğitim öncesi ve sonrası birbiriyle karşılaştırılır.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

TASKS = ("exams_tr", "belebele_tr", "xcopa_tr")
LETTERS = "ABCDE"
PROMPT_VERSION = 1
INSTRUCTION = "Yalnızca doğru seçeneğin harfini yaz."


def normalize(task: str, raw: Mapping, index: int) -> dict | None:
    """Ham satırı ortak biçime çevirir: id, task, context, question, choices, answer (sıra no).

    Cevap anahtarı seçenekler arasında olmayan bozuk satırlar için None döner.
    """
    if task == "exams_tr":
        choices = raw["question"]["choices"]
        labels = [l.strip() for l in choices["label"]]
        key = raw["answerKey"].strip()
        if key not in labels or not 2 <= len(labels) <= len(LETTERS):
            return None
        return {
            "id": f"exams_tr:{raw['id']}", "task": task, "context": "",
            "question": raw["question"]["stem"].strip(),
            "choices": [t.strip() for t in choices["text"]], "answer": labels.index(key),
        }
    if task == "belebele_tr":
        return {
            "id": f"belebele_tr:{index}", "task": task, "context": raw["flores_passage"].strip(),
            "question": raw["question"].strip(),
            "choices": [raw[f"mc_answer{i}"].strip() for i in range(1, 5)],
            "answer": int(raw["correct_answer_num"]) - 1,
        }
    if task == "xcopa_tr":
        question = {"cause": "Bunun nedeni hangisidir?", "effect": "Bunun sonucu hangisidir?"}[raw["question"]]
        return {
            "id": f"xcopa_tr:{raw['idx']}", "task": task, "context": raw["premise"].strip(),
            "question": question, "choices": [raw["choice1"].strip(), raw["choice2"].strip()],
            "answer": int(raw["label"]),
        }
    raise ValueError(f"bilinmeyen görev: {task}")


def build_prompt(item: Mapping) -> str:
    """Modele kullanıcı mesajı olarak verilen soru metni."""
    parts = []
    if item["context"]:
        parts.append(f"Metin: {item['context']}")
    parts.append(f"Soru: {item['question']}")
    parts += [f"{LETTERS[i]}) {c}" for i, c in enumerate(item["choices"])]
    parts.append(INSTRUCTION)
    return "\n".join(parts)


def pick(letter_scores: Sequence[float], n_choices: int) -> int:
    """Geçerli seçenekler arasında en yüksek puanlı olanın sıra numarası (eşitlikte ilki)."""
    scores = list(letter_scores[:n_choices])
    return scores.index(max(scores))


def summarize(items: Sequence[Mapping], predictions: Mapping[str, int]) -> dict:
    """Görev başına doğruluk ve görevlerin düz ortalaması. Eksik tahmin varsa hata verir."""
    missing = [i["id"] for i in items if i["id"] not in predictions]
    if missing:
        raise KeyError(f"{len(missing)} soru için tahmin yok (ilk 3: {missing[:3]})")
    tasks: dict[str, dict] = {}
    for item in items:
        t = tasks.setdefault(item["task"], {"n": 0, "correct": 0, "chance": 0.0})
        t["n"] += 1
        t["correct"] += predictions[item["id"]] == item["answer"]
        t["chance"] += 1 / len(item["choices"])
    for t in tasks.values():
        t["acc"] = t["correct"] / t["n"]
        t["chance"] = t["chance"] / t["n"]
    return {
        "mean": sum(t["acc"] for t in tasks.values()) / len(tasks),
        "chance_mean": sum(t["chance"] for t in tasks.values()) / len(tasks),
        "n": len(items),
        "tasks": tasks,
    }


def load_items(data_dir: str | Path, tasks: Sequence[str] = TASKS) -> list[dict]:
    items = []
    for task in tasks:
        with open(Path(data_dir) / f"{task}.jsonl", encoding="utf-8") as f:
            items += [json.loads(line) for line in f if line.strip()]
    return items
