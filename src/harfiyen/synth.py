"""Yapay istek üretimi: eğitim, ``dev`` ve ``heldout`` setleri.

Her istek bir temel görevden (konu + yazı türü) ve 1-3 kuraldan oluşur. Kuralın Türkçe cümlesi ile
kontrol kodunun argümanları aynı yerden üretilir; böylece IFEval-TR'deki gibi "istek bir şey diyor,
kural başka bir şey denetliyor" hatası olamaz. Üretim tümüyle tohuma bağlıdır: aynı tohum aynı dosyayı verir.

Setler (docs/basari-olcutleri.md):
- ``heldout``: yalnızca dışarıda bırakılan 6 kural türü; 600 istek; yarısı 1, yarısı 2 kurallı; her türden
  eşit sayıda kural (150); 2 kurallı isteklerde 15 tür çiftinin her biri 20 kez.
- ``train`` ve ``dev``: yalnızca kalan 18 tür; 1-3 kural.
Konular setler arasında ayrıktır (``topics.split_of``).

Kullanım:
    python -m harfiyen.synth --out datasets
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import random
from collections.abc import Callable, Sequence
from pathlib import Path

from .constraints import REGISTRY, check
from .gates import DEFAULT_CRITERIA, load_criteria
from .topics import FORMS, SUBJECTS, split_of
from .trtext import get_ops, tr_lower, tr_upper

Rule = tuple[dict, str]  # (kontrol kodunun argümanları, isteğe eklenen Türkçe cümle)

FORBIDDEN_POOL = ("çok", "güzel", "önemli", "iyi", "büyük", "ancak", "fakat", "aslında", "gerçekten", "özellikle")
FIRST_WORDS = ("öncelikle", "ayrıca", "sonuç", "kısacası", "bugün")
END_PHRASES = (
    "Başka bir sorunuz var mı?",
    "Umarım yardımcı olabilmişimdir.",
    "Hepsi bu kadar.",
    "İyi günler dilerim.",
    "Görüşmek üzere!",
    "Sevgiyle kalın.",
)
MARKERS = ("Not:", "Dikkat:", "P.S.")
COMMON_LETTERS = "aeiıoukmlrnst"
RARE_LETTERS = "jğfvöüçşzhp"
SPLITTERS = ("Bölüm", "Kısım", "BÖLÜM")
OPTIONS = '"Cevabım evet.", "Cevabım hayır.", "Cevabım belki."'


def _pick(rng: random.Random, *choices: str) -> str:
    return rng.choice(choices)


def _no_comma(rng, ctx) -> Rule:
    return {}, _pick(rng, "Cevabında hiç virgül kullanma.", "Yanıtının hiçbir yerinde virgül işareti olmasın.")


def _capital(rng, ctx) -> Rule:
    return {}, _pick(
        rng, "Cevabının tamamı büyük harflerle yazılmış olsun.", "Yanıtını baştan sona yalnızca BÜYÜK HARFLERLE yaz."
    )


def _lowercase(rng, ctx) -> Rule:
    return {}, _pick(
        rng,
        "Cevabının tamamını küçük harflerle yaz; hiç büyük harf kullanma.",
        "Yanıtında tek bir büyük harf bile olmasın, her şeyi küçük harfle yaz.",
    )


def _capital_words(rng, ctx) -> Rule:
    if rng.random() < 0.6:
        n = rng.randint(2, 6)
        return (
            {"capital_relation": "at least", "capital_frequency": n},
            f"Cevabında tamamı büyük harflerle yazılmış en az {n} kelime olsun.",
        )
    n = rng.randint(3, 6)
    return (
        {"capital_relation": "less than", "capital_frequency": n},
        f"Cevabında tamamı büyük harflerle yazılmış kelimelerin sayısı {n} kelimeden az olsun.",
    )


def _words(rng, ctx) -> Rule:
    if ctx["no_upper_bound"] or rng.random() < 0.5:
        n = rng.choice((50, 80, 100, 150, 200, 250))
        return {"relation": "at least", "num_words": n}, _pick(
            rng, f"Cevabın en az {n} kelime olsun.", f"Yanıtın {n} kelime ya da daha uzun olsun."
        )
    n = rng.choice((60, 80, 100, 150, 200))
    return {"relation": "less than", "num_words": n}, _pick(
        rng, f"Cevabın {n} kelimeden az olsun.", f"Yanıtın {n} kelimeden kısa olsun."
    )


def _sentences(rng, ctx) -> Rule:
    if ctx["no_upper_bound"] or rng.random() < 0.5:
        n = rng.randint(3, 10)
        return {"relation": "at least", "num_sentences": n}, f"Cevabında en az {n} cümle olsun."
    n = rng.randint(4, 10)
    return {"relation": "less than", "num_sentences": n}, f"Cevabın {n} cümleden az olsun."


def _paragraphs(rng, ctx) -> Rule:
    n = rng.randint(2, 5)
    return (
        {"num_paragraphs": n},
        f"Cevabın tam {n} paragraftan oluşsun. Paragrafları üç yıldız işaretiyle ayır: ***",
    )


def _nth_paragraph(rng, ctx) -> Rule:
    n = rng.randint(3, 5)
    nth = rng.randint(1, n)
    word = rng.choice(FIRST_WORDS)
    return (
        {"num_paragraphs": n, "nth_paragraph": nth, "first_word": word},
        f"Cevabın tam {n} paragraf olsun; paragrafları birer boş satırla ayır. "
        f'{nth}. paragraf "{word}" kelimesiyle başlasın.',
    )


def _existence(rng, ctx) -> Rule:
    a, b = ctx["keywords"][:2]
    return {"keywords": [a, b]}, _pick(
        rng, f'Cevabında "{a}" ve "{b}" kelimeleri geçsin.', f'Yanıtında şu iki kelimeyi kullan: "{a}", "{b}".'
    )


def _frequency(rng, ctx) -> Rule:
    k = ctx["keywords"][2]
    if rng.random() < 0.7:
        n = rng.randint(2, 5)
        return (
            {"relation": "at least", "keyword": k, "frequency": n},
            f'"{k}" kelimesi cevabında en az {n} kez geçsin.',
        )
    n = rng.randint(2, 4)
    return (
        {"relation": "less than", "keyword": k, "frequency": n},
        f'"{k}" kelimesi cevabında {n} kereden az geçsin.',
    )


def _forbidden(rng, ctx) -> Rule:
    a, b = rng.sample(FORBIDDEN_POOL, 2)
    return {"forbidden_words": [a, b]}, _pick(
        rng, f'Cevabında "{a}" ve "{b}" kelimelerini hiç kullanma.', f'Yanıtında şu kelimeler geçmesin: "{a}", "{b}".'
    )


def _letter(rng, ctx) -> Rule:
    if rng.random() < 0.6:
        letter, n = rng.choice(COMMON_LETTERS), rng.choice((10, 15, 20, 30, 40))
        return (
            {"let_relation": "at least", "letter": letter, "let_frequency": n},
            f'Cevabında "{letter}" harfi en az {n} kez geçsin.',
        )
    letter, n = rng.choice(RARE_LETTERS), rng.randint(4, 8)
    return (
        {"let_relation": "less than", "letter": letter, "let_frequency": n},
        f'Cevabında "{letter}" harfi {n} kereden az geçsin.',
    )


def _placeholders(rng, ctx) -> Rule:
    n = rng.randint(1, 4)
    return (
        {"num_placeholders": n},
        f"Cevabında köşeli parantez içinde en az {n} yer tutucu bulunsun, örneğin [adres].",
    )


def _postscript(rng, ctx) -> Rule:
    m = rng.choice(MARKERS)
    return {"postscript_marker": m}, f"Cevabının sonuna {m} ile başlayan bir not ekle."


def _bullets(rng, ctx) -> Rule:
    n = rng.randint(2, 6)
    return (
        {"num_bullets": n},
        f"Cevabında tam {n} madde olsun. Maddeleri şu biçimde yaz:\n* Birinci madde\n* İkinci madde",
    )


def _constrained(rng, ctx) -> Rule:
    return {}, f"Cevabının sonunda bu konuyu ilginç bulup bulmadığını şu seçeneklerden biriyle aynen belirt: {OPTIONS}"


def _highlights(rng, ctx) -> Rule:
    n = rng.randint(1, 4)
    return (
        {"num_highlights": n},
        f"Cevabında en az {n} ifadeyi yıldız işaretleri arasına alarak vurgula, örneğin *vurgulanan ifade*.",
    )


def _sections(rng, ctx) -> Rule:
    n, sp = rng.randint(2, 5), rng.choice(SPLITTERS)
    return (
        {"section_spliter": sp, "num_sections": n},
        f'Cevabın en az {n} bölümden oluşsun. Her bölümün başına "{sp} X" yaz; X bölümün numarasıdır '
        f"(örneğin {sp} 1, {sp} 2).",
    )


def _json(rng, ctx) -> Rule:
    return {}, "Cevabının tamamını JSON biçiminde ver. İstersen ``` işaretlerini kullanabilirsin."


def _title(rng, ctx) -> Rule:
    return {}, "Cevabında çift açılı ayraç içinde bir başlık olsun, örneğin <<başlık>>."


def _two_responses(rng, ctx) -> Rule:
    return {}, "Birbirinden farklı iki cevap ver. İki cevabı altı yıldız işaretiyle ayır: ******"


def _repeat(rng, ctx) -> Rule:
    base = ctx["base"]
    return (
        {"prompt_to_repeat": base},
        f'Önce şu cümleyi hiçbir şey eklemeden ve değiştirmeden aynen tekrar et, sonra cevabını ver: "{base}"',
    )


def _end(rng, ctx) -> Rule:
    p = rng.choice(END_PHRASES)
    return {"end_phrase": p}, f"Cevabını tam olarak şu ifadeyle bitir: {p} Bu ifadeden sonra başka hiçbir şey yazma."


def _quotation(rng, ctx) -> Rule:
    return {}, "Cevabının tamamını çift tırnak içine al."


SAMPLERS: dict[str, Callable[[random.Random, dict], Rule]] = {
    "punctuation:no_comma": _no_comma,
    "change_case:turkish_capital": _capital,
    "change_case:turkish_lowercase": _lowercase,
    "change_case:capital_word_frequency": _capital_words,
    "length_constraints:number_words": _words,
    "length_constraints:number_sentences": _sentences,
    "length_constraints:number_paragraphs": _paragraphs,
    "length_constraints:nth_paragraph_first_word": _nth_paragraph,
    "keywords:existence": _existence,
    "keywords:frequency": _frequency,
    "keywords:forbidden_words": _forbidden,
    "keywords:letter_frequency": _letter,
    "detectable_content:number_placeholders": _placeholders,
    "detectable_content:postscript": _postscript,
    "detectable_format:number_bullet_lists": _bullets,
    "detectable_format:constrained_response": _constrained,
    "detectable_format:number_highlighted_sections": _highlights,
    "detectable_format:multiple_sections": _sections,
    "detectable_format:json_format": _json,
    "detectable_format:title": _title,
    "combination:two_responses": _two_responses,
    "combination:repeat_prompt": _repeat,
    "startend:end_checker": _end,
    "startend:quotation": _quotation,
}

_CASE = ("change_case:turkish_capital", "change_case:turkish_lowercase", "change_case:capital_word_frequency")
_JSON_OK = {"keywords:existence"}  # JSON ile birlikte verilebilen tek tür


def _pairs(a: Sequence[str], b: Sequence[str]) -> set[frozenset[str]]:
    return {frozenset((x, y)) for x in a for y in b if x != y}


# Aynı istekte birlikte verilmeyen tür çiftleri: birlikte sağlanamayan ya da birbirini bozan kurallar.
CONFLICTS: set[frozenset[str]] = (
    _pairs(_CASE, _CASE)
    | _pairs(_CASE[:2], ("detectable_format:multiple_sections", "detectable_format:constrained_response"))
    | _pairs(("detectable_format:json_format",), [t for t in SAMPLERS if t not in _JSON_OK])
    | _pairs(
        ("combination:two_responses",),
        (
            "length_constraints:number_paragraphs",
            "length_constraints:nth_paragraph_first_word",
            "detectable_format:multiple_sections",
        ),
    )
    | _pairs(("length_constraints:number_paragraphs",), ("length_constraints:nth_paragraph_first_word",))
    # n. paragrafın ilk kelimesi: tekrar, bölüm başlığı ya da başlık 1. paragrafın başını alabilir.
    | _pairs(
        ("length_constraints:nth_paragraph_first_word",),
        ("combination:repeat_prompt", "detectable_format:multiple_sections", "detectable_format:title"),
    )
    # "Aynen tekrar et" ile "tamamı büyük/küçük harf" kelimesi kelimesine okununca çelişir.
    | _pairs(("combination:repeat_prompt",), _CASE[:2])
    | _pairs(("length_constraints:number_words",), ("length_constraints:number_sentences",))
    | _pairs(("startend:quotation",), ("combination:repeat_prompt", "startend:end_checker"))
)

# Bu türlerden biri varsa uzunluk kuralları yalnızca alt sınır verir (kural metni cevabı zaten uzatır).
_FORCES_LENGTH = {"combination:repeat_prompt", "combination:two_responses", "detectable_format:multiple_sections"}


def compatible(types: Sequence[str]) -> bool:
    return len(set(types)) == len(types) and not any(
        frozenset(p) in CONFLICTS for p in itertools.combinations(types, 2)
    )


def _fixed_text(rule_id: str, kw: dict) -> str:
    """Kuralın cevapta aynen bulunmasını zorunlu kıldığı metin (başka kurallarla çelişki denetimi için)."""
    if rule_id == "startend:end_checker":
        return kw["end_phrase"]
    if rule_id == "detectable_content:postscript":
        return kw["postscript_marker"]
    if rule_id == "combination:repeat_prompt":
        return kw["prompt_to_repeat"]
    if rule_id == "keywords:existence":
        return " ".join(kw["keywords"])
    if rule_id == "length_constraints:nth_paragraph_first_word":
        return kw["first_word"]
    return ""


def _feasible(types: Sequence[str], kwargs: Sequence[dict]) -> bool:
    """Üst sınır veren harf ve büyük harfli kelime kuralları, zorunlu metinlerle çelişmemeli."""
    ops = get_ops("tr")
    fixed = " ".join(_fixed_text(t, k) for t, k in zip(types, kwargs))
    for t, k in zip(types, kwargs):
        if t == "keywords:letter_frequency" and k["let_relation"] == "less than":
            if ops.lower(fixed).count(ops.lower(k["letter"])) >= k["let_frequency"] - 1:
                return False
        if t == "change_case:capital_word_frequency" and k["capital_relation"] == "less than":
            if sum(1 for w in ops.words(fixed) if w.isupper()) >= k["capital_frequency"] - 1:
                return False
        if t == "length_constraints:number_sentences" and k["relation"] == "less than":
            # Her paragraf en az bir cümledir; cümle üst sınırı paragraf sayısına yer bırakmalı.
            if any("num_paragraphs" in o and o["num_paragraphs"] >= k["num_sentences"] - 1 for o in kwargs):
                return False
        if t == "keywords:frequency" and k["relation"] == "less than":
            if ops.lower(fixed).count(ops.lower(k["keyword"])) >= k["frequency"] - 1:
                return False
        if t == "keywords:forbidden_words":
            low = ops.lower(fixed)
            if any(w in low.split() for w in k["forbidden_words"]):
                return False
    return True


_NOTE_IN_PARAGRAPH = "Notu son paragrafın içine yaz; notu ayrı bir paragraf olarak *** ile ayırma."


def _join(types: Sequence[str], texts: Sequence[str]) -> str:
    """Kural cümlelerini birleştirir. Satır içeren örnek (madde biçimi) sona alınır ki sonraki cümle ona yapışmasın."""
    texts = sorted(texts, key=lambda t: "\n" in t)
    if {"detectable_content:postscript", "length_constraints:number_paragraphs"} <= set(types):
        texts.insert(len(texts) - 1 if "\n" in texts[-1] else len(texts), _NOTE_IN_PARAGRAPH)
    return " ".join(texts)


def capitalize(text: str) -> str:
    """Türkçeye uygun ilk harf büyütme (i -> İ, ı -> I)."""
    first = {"i": "İ", "ı": "I"}.get(text[0], text[0].upper())
    return first + text[1:]


def base_prompts(split: str) -> list[tuple[str, tuple[str, ...]]]:
    """Setin temel görevleri: (istek cümlesi, konunun anahtar kelimeleri)."""
    out = []
    for i, (subject, kws) in enumerate(SUBJECTS):
        if split_of(i) == split:
            out.extend((form.format(S=capitalize(subject)), kws) for form in FORMS)
    return out


def make_row(key: str, base: str, keywords: Sequence[str], types: Sequence[str], rng: random.Random) -> dict:
    """Bir istek satırı üretir; kurallar birbiriyle çelişirse yeniden örnekler."""
    if not compatible(types):
        raise ValueError(f"birlikte verilemeyen kural türleri: {list(types)}")
    ctx = {"base": base, "keywords": tuple(keywords), "no_upper_bound": bool(_FORCES_LENGTH & set(types))}
    for _ in range(200):
        rules = [SAMPLERS[t](rng, ctx) for t in types]
        kwargs = [k for k, _ in rules]
        if _feasible(types, kwargs):
            return {
                "key": key,
                "prompt": base + " " + _join(types, [text for _, text in rules]),
                "instruction_id_list": list(types),
                "kwargs": kwargs,
            }
    raise RuntimeError(f"{key}: çelişkisiz kural örneklenemedi: {list(types)}")


def build_heldout(types: Sequence[str], *, seed: int, n_prompts: int = 600) -> list[dict]:
    types = sorted(types)
    pairs = list(itertools.combinations(types, 2))
    half = n_prompts // 2
    if half % len(types) or half % len(pairs):
        raise ValueError("istek sayısı tür ve çift sayısına bölünmüyor")
    if any(not compatible(p) for p in pairs):
        raise ValueError("heldout türleri arasında birlikte verilemeyen çift var")
    rng = random.Random(seed)
    specs: list[tuple[str, ...]] = [(t,) for t in types for _ in range(half // len(types))]
    specs += [p for p in pairs for _ in range(half // len(pairs))]
    rng.shuffle(specs)
    bases = base_prompts("heldout")
    if len(bases) < n_prompts:
        raise ValueError(f"heldout için {len(bases)} temel görev var; {n_prompts} gerekli")
    chosen = rng.sample(bases, n_prompts)
    return [make_row(f"ho-{i:04d}", b, kws, spec, rng) for i, ((b, kws), spec) in enumerate(zip(chosen, specs), 1)]


def build_mixed(split: str, types: Sequence[str], *, seed: int, n_prompts: int, prefix: str) -> list[dict]:
    """``train`` ve ``dev``: her temel görev sırayla kullanılır, kural türleri rastgele seçilir."""
    types = sorted(types)
    rng = random.Random(seed)
    bases = base_prompts(split)
    order: list[tuple[str, tuple[str, ...]]] = []
    while len(order) < n_prompts:
        batch = bases[:]
        rng.shuffle(batch)
        order.extend(batch)
    rows, seen = [], set()
    used = dict.fromkeys(types, 0)
    for base, kws in order[:n_prompts]:
        for _ in range(500):
            k = rng.choices((1, 2, 3), weights=(30, 45, 25))[0]
            # İlk tür, o ana kadar en az kullanılanlardan seçilir; yoksa çok çelişen türler (JSON) seyrek kalır.
            low = min(used.values())
            first = rng.choice([t for t in types if used[t] == low])
            spec = (first, *rng.sample([t for t in types if t != first], k - 1))
            if compatible(spec) and (base, tuple(sorted(spec))) not in seen:
                break
        else:
            raise RuntimeError(f"{base}: yeni bir kural bileşimi bulunamadı")
        seen.add((base, tuple(sorted(spec))))
        for t in spec:
            used[t] += 1
        rows.append(make_row(f"{prefix}-{len(rows) + 1:05d}", base, kws, spec, rng))
    return rows


def dump(rows: Sequence[dict]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def digest(rows: Sequence[dict]) -> str:
    return hashlib.sha256(dump(rows).encode("utf-8")).hexdigest()


# --- Tanık cevaplar: üretilen argümanlarla kontrol kodunun "uydu" dediği basit cevaplar (testler için) ----


def witness(rule_id: str, kw: dict) -> str:
    """Tek kurala uyan basit bir cevap. Üretici ile kontrol kodunun aynı şeyi anladığını sınamak için."""
    g = kw.get
    if rule_id == "change_case:turkish_capital":
        return "BU BİR CEVAPTIR."
    if rule_id == "change_case:capital_word_frequency":
        return "CEVAP " * g("capital_frequency") if g("capital_relation") == "at least" else "bu bir cevap."
    if rule_id == "length_constraints:number_words":
        return "kelime " * g("num_words") if g("relation") == "at least" else "kısa bir cevap."
    if rule_id == "length_constraints:number_sentences":
        return "Bu bir cümle. " * g("num_sentences") if g("relation") == "at least" else "Tek cümle."
    if rule_id == "length_constraints:number_paragraphs":
        return " *** ".join(["Bir paragraf."] * g("num_paragraphs"))
    if rule_id == "length_constraints:nth_paragraph_first_word":
        parts = ["Bir paragraf."] * g("num_paragraphs")
        parts[g("nth_paragraph") - 1] = f"{capitalize(g('first_word'))} bir paragraf."
        return "\n\n".join(parts)
    if rule_id == "keywords:existence":
        return " ".join(g("keywords")) + " burada."
    if rule_id == "keywords:frequency":
        return (g("keyword") + " ") * g("frequency") if g("relation") == "at least" else "bu bir cevap."
    if rule_id == "keywords:letter_frequency":
        return g("letter") * g("let_frequency") if g("let_relation") == "at least" else "1 2 3"
    if rule_id == "detectable_content:number_placeholders":
        return "[yer] " * g("num_placeholders")
    if rule_id == "detectable_content:postscript":
        return f"Bu bir cevap.\n\n{g('postscript_marker')} bu bir not."
    if rule_id == "detectable_format:number_bullet_lists":
        return "\n".join(["* madde"] * g("num_bullets"))
    if rule_id == "detectable_format:constrained_response":
        return "Bence öyle. Cevabım evet."
    if rule_id == "detectable_format:number_highlighted_sections":
        return " ".join(["*vurgu*"] * g("num_highlights"))
    if rule_id == "detectable_format:multiple_sections":
        return " ".join(f"{g('section_spliter')} {i} metin." for i in range(1, g("num_sections") + 1))
    if rule_id == "detectable_format:json_format":
        return '{"cevap": "metin"}'
    if rule_id == "detectable_format:title":
        return "<<başlık>>\nBu bir cevap."
    if rule_id == "combination:two_responses":
        return "Birinci cevap. ****** İkinci cevap."
    if rule_id == "combination:repeat_prompt":
        return g("prompt_to_repeat") + " Bu da cevap."
    if rule_id == "startend:end_checker":
        return "Bu bir cevap. " + g("end_phrase")
    if rule_id == "startend:quotation":
        return '"bu bir cevap."'
    return "bu bir cevap."  # no_comma, lowercase, forbidden_words


def shortest_passing(row: dict) -> str | None:
    """İsteğin bütün kurallarını sağlayan kısa bir metin; görevi yapmaz. Bulunamazsa None.

    Sahte cevap tabanı: ilk pilotta modelin öğrendiği kestirmenin (her isteğe ayrı kısa metin) tavanını
    tahmin eder. Alt sınırdır; denenmeyen bir metin de kuralları sağlayabilir.
    """
    rules = list(zip(row["instruction_id_list"], row["kwargs"]))
    parts = [witness(rid, kw) for rid, kw in rules]
    texts = {sep.join(order) for order in itertools.permutations(parts) for sep in (" ", "\n\n")} | set(parts)
    edits = (lambda t: t, tr_lower, tr_upper, lambda t: t.replace(",", ""), lambda t: f'"{t}"')
    texts |= {g(f(t)) for t in texts for f in edits for g in edits}
    passing = [t for t in texts if all(check(rid, t, kw) for rid, kw in rules)]
    return min(passing, key=lambda t: (len(t.split()), t)) if passing else None


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Eğitim, dev ve heldout setlerini üretir")
    p.add_argument("--out", default="datasets")
    p.add_argument("--criteria", default=str(DEFAULT_CRITERIA))
    p.add_argument("--train-size", type=int, default=4000)
    p.add_argument("--dev-size", type=int, default=300)
    args = p.parse_args(argv)

    cfg = load_criteria(args.criteria)["heldout"]
    held = cfg["rule_types"]
    seen_types = [t for t in REGISTRY if t not in held]
    sets = {
        "heldout": build_heldout(held, seed=cfg["generator_seed"], n_prompts=cfg["n_prompts"]),
        "dev": build_mixed("dev", seen_types, seed=1, n_prompts=args.dev_size, prefix="dev"),
        "train": build_mixed("train", seen_types, seed=2, n_prompts=args.train_size, prefix="tr"),
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in sets.items():
        for row in rows:  # üretici ile kontrol kodu aynı argümanları anlıyor mu?
            for rid, kw in zip(row["instruction_id_list"], row["kwargs"]):
                if not check(rid, witness(rid, kw), kw):
                    raise RuntimeError(f"{row['key']}: {rid} tanık cevabı kontrol kodundan geçmedi: {kw}")
        (out / f"{name}.jsonl").write_text(dump(rows), encoding="utf-8")
        print(f"{name}: {len(rows)} istek, sha256 {digest(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
