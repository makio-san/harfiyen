import itertools
from collections import Counter

import pytest

from harfiyen.constraints import REGISTRY, check
from harfiyen.gates import DEFAULT_CRITERIA, load_criteria
from harfiyen.synth import (
    SAMPLERS,
    base_prompts,
    build_heldout,
    build_mixed,
    capitalize,
    compatible,
    digest,
    make_row,
    witness,
)
from harfiyen.topics import SUBJECTS, split_of

HELD = load_criteria(DEFAULT_CRITERIA)["heldout"]
SEEN = [t for t in REGISTRY if t not in HELD["rule_types"]]


def test_every_rule_type_has_a_sampler():
    assert set(SAMPLERS) == set(REGISTRY)


def test_subjects_are_unique_and_have_three_keywords():
    assert len({s for s, _ in SUBJECTS}) == len(SUBJECTS) == 240
    assert all(len(k) == 3 for _, k in SUBJECTS)


def test_splits_do_not_share_subjects_or_base_prompts():
    sets = {name: {b for b, _ in base_prompts(name)} for name in ("train", "dev", "heldout")}
    for a, b in itertools.combinations(sets, 2):
        assert not sets[a] & sets[b]
    assert Counter(split_of(i) for i in range(len(SUBJECTS))) == {"train": 160, "heldout": 60, "dev": 20}


def test_capitalize_follows_turkish_casing():
    assert capitalize("ilk yardım bilgisi") == "İlk yardım bilgisi"
    assert capitalize("ışık kirliliği") == "Işık kirliliği"


def test_heldout_matches_the_locked_definition():
    rows = build_heldout(HELD["rule_types"], seed=HELD["generator_seed"], n_prompts=HELD["n_prompts"])
    assert len(rows) == 600 and len({r["prompt"] for r in rows}) == 600
    sizes = Counter(len(r["instruction_id_list"]) for r in rows)
    assert sizes == {1: 300, 2: 300}
    per_type = Counter(t for r in rows for t in r["instruction_id_list"])
    assert set(per_type) == set(HELD["rule_types"]) and set(per_type.values()) == {150}
    pairs = Counter(frozenset(r["instruction_id_list"]) for r in rows if len(r["instruction_id_list"]) == 2)
    assert len(pairs) == 15 and set(pairs.values()) == {20}


def test_generation_is_deterministic():
    a = build_heldout(HELD["rule_types"], seed=0, n_prompts=600)
    b = build_heldout(HELD["rule_types"], seed=0, n_prompts=600)
    assert digest(a) == digest(b)
    assert digest(a) != digest(build_heldout(HELD["rule_types"], seed=1, n_prompts=600))


def test_train_rows_use_only_seen_types_and_are_balanced():
    rows = build_mixed("train", SEEN, seed=2, n_prompts=900, prefix="tr")
    per_type = Counter(t for r in rows for t in r["instruction_id_list"])
    assert set(per_type) == set(SEEN)
    assert max(per_type.values()) - min(per_type.values()) <= 1
    assert all(compatible(r["instruction_id_list"]) for r in rows)
    assert len({r["prompt"] for r in rows}) == len(rows)


def test_conflicting_types_are_never_combined():
    assert not compatible(["change_case:turkish_capital", "change_case:turkish_lowercase"])
    assert not compatible(["detectable_format:json_format", "punctuation:no_comma"])
    assert not compatible(["startend:quotation", "startend:end_checker"])
    assert compatible(["detectable_format:json_format", "keywords:existence"])
    with pytest.raises(ValueError):
        make_row("x", "Çay hakkında yaz.", ("çay", "demlik", "bardak"), ["punctuation:no_comma"] * 2, __import__("random").Random(0))


def test_generated_arguments_are_understood_by_the_checker():
    rows = build_heldout(HELD["rule_types"], seed=0, n_prompts=600)
    rows += build_mixed("train", SEEN, seed=2, n_prompts=600, prefix="tr")
    for r in rows:
        for rid, kw in zip(r["instruction_id_list"], r["kwargs"]):
            assert check(rid, witness(rid, kw), kw), (r["key"], rid, kw)


def test_upper_bounds_do_not_contradict_required_text():
    # "less than" harf kuralı, bitiş ifadesinin zorunlu kıldığı harflerle çelişmemeli.
    rows = build_heldout(HELD["rule_types"], seed=0, n_prompts=600)
    for r in rows:
        kws = dict(zip(r["instruction_id_list"], r["kwargs"]))
        letter, end = kws.get("keywords:letter_frequency"), kws.get("startend:end_checker")
        if letter and end and letter["let_relation"] == "less than":
            assert end["end_phrase"].lower().count(letter["letter"]) < letter["let_frequency"] - 1


def test_the_rule_sentence_states_the_same_number_as_the_arguments():
    rows = build_mixed("dev", SEEN, seed=1, n_prompts=300, prefix="dev")
    for r in rows:
        for rid, kw in zip(r["instruction_id_list"], r["kwargs"]):
            for value in kw.values():
                if isinstance(value, int):
                    assert str(value) in r["prompt"], (r["key"], rid)
