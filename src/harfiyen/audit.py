"""Elle denetim: kontrol kodu insanla aynı kararı veriyor mu?

Yöntem (docs/basari-olcutleri.md): birincil isteklerden sabit tohumla 100 istek seçilir; her
kural için bir insan, kontrol kodunun kararını görmeden "uydu" ya da "uymadı" der. Uyum =
aynı karar verilen kural sayısı / toplam kural sayısı.

Kullanım:
    python -m harfiyen.audit sample --run results/<koşu>     -> <koşu>/audit_sheet.jsonl
    python -m harfiyen.audit page --run results/<koşu> --out outputs/denetim.html
    (sayfayı tarayıcıda aç, her kural için "Uydu" ya da "Uymadı" de, doldurulmuş dosyayı indir)
    python -m harfiyen.audit tally --run results/<koşu> --sheet <indirilen dosya>  -> <koşu>/audit.json
"""

from __future__ import annotations

import argparse
import json
import random
from collections.abc import Sequence
from pathlib import Path

from .constraints import check
from .gates import DEFAULT_CRITERIA, load_criteria
from .ifeval_tr import load_responses, load_rows

SHEET = "audit_sheet.jsonl"


def sample(rows: Sequence[dict], responses: dict[str, str], *, n: int, seed: int, exclude: set[str]) -> list[dict]:
    """Denetim sayfası: seçilen her istek için cevap ve boş bırakılmış insan kararları."""
    pool = sorted((r for r in rows if r["key"] not in exclude), key=lambda r: r["key"])
    chosen = random.Random(seed).sample(pool, min(n, len(pool)))
    return [
        {
            "key": r["key"],
            "prompt": r["prompt"],
            "response": responses[r["key"]],
            "rules": [
                {"id": cid, "kwargs": kw, "human": None}
                for cid, kw in zip(r["instruction_id_list"], r["kwargs"])
            ],
        }
        for r in sorted(chosen, key=lambda r: r["key"])
    ]


def tally(sheet: Sequence[dict], *, mode: str = "tr") -> dict:
    """İnsan kararlarını kontrol koduyla karşılaştırır. Doldurulmamış karar varsa hata verir."""
    n = agree = 0
    disagreements = []
    for item in sheet:
        for rule in item["rules"]:
            human = rule["human"]
            if not isinstance(human, bool):
                raise ValueError(f"istek {item['key']}, kural {rule['id']}: 'human' true ya da false olmalı")
            code = check(rule["id"], item["response"], rule["kwargs"], mode=mode)
            n += 1
            if code == human:
                agree += 1
            else:
                disagreements.append({"key": item["key"], "id": rule["id"], "human": human, "code": code})
    return {"n": n, "agree": agree, "n_prompts": len(sheet), "disagreements": disagreements}


def _amount(relation: str | None, n) -> str:
    if relation == "less than" and isinstance(n, int):
        return f"en fazla {n - 1}"
    return f"en az {n}" if relation == "at least" else f"{relation} {n}"


def describe(rule_id: str, kw: dict) -> str:
    """Kuralı insan için tek cümleye çevirir. Kontrol kodunun kararını içermez."""
    g = kw.get
    words = lambda key: ", ".join(f"“{w}”" for w in g(key, []))  # noqa: E731
    table = {
        "punctuation:no_comma": lambda: "Cevapta hiç virgül olmamalı.",
        "change_case:turkish_capital": lambda: "Cevabın tamamı BÜYÜK harfle yazılmış olmalı.",
        "change_case:turkish_lowercase": lambda: "Cevabın tamamı küçük harfle yazılmış olmalı.",
        "change_case:capital_word_frequency": lambda: "Tamamı büyük harfle yazılmış kelimelerin sayısı "
        f"{_amount(g('capital_relation'), g('capital_frequency'))} olmalı.",
        "length_constraints:number_words": lambda: f"Kelime sayısı {_amount(g('relation'), g('num_words'))} olmalı.",
        "length_constraints:number_sentences": lambda: f"Cümle sayısı {_amount(g('relation'), g('num_sentences'))} olmalı.",
        "length_constraints:number_paragraphs": lambda: f"Tam {g('num_paragraphs')} paragraf olmalı; paragraflar *** ile ayrılmalı.",
        "length_constraints:nth_paragraph_first_word": lambda: f"Boş satırla ayrılmış tam {g('num_paragraphs')} paragraf olmalı "
        f"ve {g('nth_paragraph')}. paragraf “{g('first_word')}” kelimesiyle başlamalı.",
        "keywords:existence": lambda: f"Şu kelimelerin hepsi cevapta geçmeli: {words('keywords')}.",
        "keywords:frequency": lambda: f"“{g('keyword')}” kelimesinin geçme sayısı {_amount(g('relation'), g('frequency'))} olmalı.",
        "keywords:forbidden_words": lambda: f"Şu kelimelerin hiçbiri cevapta geçmemeli: {words('forbidden_words')}.",
        "keywords:letter_frequency": lambda: f"“{g('letter')}” karakterinin geçme sayısı "
        f"{_amount(g('let_relation'), g('let_frequency'))} olmalı (büyük ve küçük harf birlikte sayılır).",
        "detectable_content:number_placeholders": lambda: f"Köşeli parantezli en az {g('num_placeholders')} yer tutucu olmalı (örnek: [adres]).",
        "detectable_content:postscript": lambda: f"Cevapta “{g('postscript_marker')}” ile başlayan bir not (dipnot) olmalı.",
        "detectable_format:number_bullet_lists": lambda: f"Tam {g('num_bullets')} madde işaretli satır olmalı (* ya da - ile başlayan).",
        "detectable_format:constrained_response": lambda: "Cevap şu seçeneklerden birini içermeli: “Cevabım evet.”, “Cevabım hayır.”, “Cevabım belki.”",
        "detectable_format:number_highlighted_sections": lambda: f"Yıldızla vurgulanmış en az {g('num_highlights')} bölüm olmalı (örnek: *vurgulu bölüm*).",
        "detectable_format:multiple_sections": lambda: f"“{g('section_spliter')} 1”, “{g('section_spliter')} 2” gibi başlıklarla ayrılmış "
        f"en az {g('num_sections')} bölüm olmalı.",
        "detectable_format:json_format": lambda: "Cevabın tamamı geçerli bir JSON olmalı (``` işaretleri arasında olabilir).",
        "detectable_format:title": lambda: "Cevapta çift açılı parantez içinde bir başlık olmalı (örnek: <<başlık>>).",
        "combination:two_responses": lambda: "Altı yıldızla (******) ayrılmış, birbirinden farklı tam iki cevap olmalı.",
        "combination:repeat_prompt": lambda: f"Cevap, şu metni kelimesi kelimesine tekrar ederek başlamalı: “{g('prompt_to_repeat')}”",
        "startend:end_checker": lambda: f"Cevap tam olarak şu ifadeyle bitmeli: “{g('end_phrase')}”",
        "startend:quotation": lambda: "Cevabın tamamı çift tırnak içinde olmalı.",
    }
    if rule_id not in table:
        return f"{rule_id} {json.dumps(kw, ensure_ascii=False)}"
    return table[rule_id]()


PAGE = r"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Harfiyen: elle denetim</title>
<style>
:root{--bg:#f6f5f1;--card:#fff;--ink:#1d1d1b;--mute:#6b6a65;--line:#dedcd3;--yes:#1f7a4d;--no:#b3402a;--accent:#2f5fd0}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--card:#1f1f1d;--ink:#ecebe6;--mute:#9c9a92;--line:#33322e;--yes:#4fb382;--no:#e0745c;--accent:#7ea2ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
header{position:sticky;top:0;z-index:2;background:var(--bg);border-bottom:1px solid var(--line);padding:12px 20px}
.bar{display:flex;gap:12px;align-items:center;flex-wrap:wrap;max-width:900px;margin:0 auto}
progress{flex:1;min-width:120px;height:10px}main{max-width:900px;margin:0 auto;padding:20px}
.intro{color:var(--mute);margin:0 0 20px}.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px;margin-bottom:22px}
.card.done{opacity:.72}.label{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--mute);margin:14px 0 4px}
.label:first-child{margin-top:0}.text{white-space:pre-wrap;overflow-wrap:anywhere;margin:0;font:14px/1.5 ui-monospace,Menlo,monospace}
.resp{border:1px solid var(--line);border-radius:6px;padding:10px;max-height:420px;overflow:auto}
.aid{font-size:13px;color:var(--mute);margin-top:6px}.rule{display:flex;gap:12px;align-items:flex-start;justify-content:space-between;border-top:1px solid var(--line);padding:12px 0 0;margin-top:12px}
.rule p{margin:0;flex:1;overflow-wrap:anywhere}.btns{display:flex;gap:6px;flex-shrink:0}
button{font:inherit;border:1px solid var(--line);background:transparent;color:var(--ink);border-radius:6px;padding:6px 12px;cursor:pointer}
button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
button.yes[aria-pressed=true]{background:var(--yes);border-color:var(--yes);color:#fff}
button.no[aria-pressed=true]{background:var(--no);border-color:var(--no);color:#fff}
#dl{background:var(--accent);border-color:var(--accent);color:#fff}label{font-size:14px;color:var(--mute)}
</style></head><body>
<header><div class="bar"><strong id="count"></strong><progress id="prog" value="0" max="1"></progress>
<label><input type="checkbox" id="todo"> Yalnızca boş olanlar</label><button id="dl">Dosyayı indir</button></div></header>
<main><p class="intro">Her kutuda bir istek, modelin cevabı ve altında kurallar var. Her kural için cevaba bakıp <b>Uydu</b> ya da <b>Uymadı</b> de.
Cevabın iyi ya da doğru olması önemli değil; yalnızca kurala uyup uymadığına bak. Kararların bu tarayıcıda saklanır, sayfayı kapatıp sonra devam edebilirsin.
Bitince <b>Dosyayı indir</b> düğmesine bas.</p><div id="list"></div></main>
<script id="data" type="application/json">__DATA__</script>
<script>
const sheet=JSON.parse(document.getElementById('data').textContent),KEY='harfiyen-audit-__ID__';
const saved=JSON.parse(localStorage.getItem(KEY)||'{}');
sheet.forEach(it=>it.rules.forEach((r,j)=>{const v=saved[it.key+'|'+j];if(typeof v==='boolean')r.human=v}));
const list=document.getElementById('list'),total=sheet.reduce((a,it)=>a+it.rules.length,0);
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function refresh(){let done=0;sheet.forEach(it=>{const n=it.rules.filter(r=>typeof r.human==='boolean').length;done+=n;
it.card.classList.toggle('done',n===it.rules.length);it.card.hidden=document.getElementById('todo').checked&&n===it.rules.length});
document.getElementById('count').textContent=done+' / '+total+' kural';const p=document.getElementById('prog');p.max=total;p.value=done}
sheet.forEach((it,i)=>{const card=el('section','card');it.card=card;
card.append(el('div','label','İstek '+(i+1)+' / '+sheet.length+' (no '+it.key+')'),el('p','text',it.prompt),el('div','label','Modelin cevabı'));
card.append(el('p','text resp',it.response||'(boş cevap)'));
const words=it.response.trim()?it.response.trim().split(/\s+/).length:0;
card.append(el('div','aid','Yardımcı sayım: '+words+' kelime (boşlukla ayrılmış), '+it.response.length+' karakter, '+it.response.split('\n').length+' satır'));
it.rules.forEach((r,j)=>{const row=el('div','rule');row.append(el('p',null,r.rule));const b=el('div','btns');
const yes=el('button','yes','Uydu'),no=el('button','no','Uymadı');
const paint=()=>{yes.setAttribute('aria-pressed',r.human===true);no.setAttribute('aria-pressed',r.human===false)};
const set=v=>{r.human=r.human===v?null:v;saved[it.key+'|'+j]=r.human;localStorage.setItem(KEY,JSON.stringify(saved));paint();refresh()};
yes.onclick=()=>set(true);no.onclick=()=>set(false);paint();b.append(yes,no);row.append(b);card.append(row)});
list.append(card)});
document.getElementById('todo').onchange=refresh;refresh();
document.getElementById('dl').onclick=()=>{const left=sheet.reduce((a,it)=>a+it.rules.filter(r=>typeof r.human!=='boolean').length,0);
if(left&&!confirm(left+' kural boş. Yine de indirilsin mi?'))return;
const lines=sheet.map(it=>JSON.stringify({key:it.key,prompt:it.prompt,response:it.response,rules:it.rules.map(r=>({id:r.id,kwargs:r.kwargs,human:r.human}))}));
const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([lines.join('\n')+'\n'],{type:'application/jsonl'}));a.download='harfiyen_denetim.jsonl';a.click()};
</script></body></html>
"""


def page(sheet: Sequence[dict], sheet_id: str) -> str:
    """Denetim sayfası: tek dosyalık, ağa çıkmayan HTML. Kontrol kodunun kararını içermez."""
    items = [
        {**item, "rules": [{**r, "rule": describe(r["id"], r["kwargs"])} for r in item["rules"]]}
        for item in sheet
    ]
    data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    return PAGE.replace("__ID__", sheet_id).replace("__DATA__", data)


def check_same_sheet(original: Sequence[dict], filled: Sequence[dict]) -> None:
    """Dışarıda doldurulan sayfa, üretilen sayfayla aynı istek, cevap ve kuralları taşımalı."""
    strip = lambda sheet: [  # noqa: E731
        (i["key"], i["response"], [(r["id"], r["kwargs"]) for r in i["rules"]]) for i in sheet
    ]
    if strip(original) != strip(filled):
        raise ValueError("doldurulmuş sayfa, üretilen sayfayla aynı istek, cevap ve kuralları içermiyor")


def _read_sheet(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Elle denetim sayfası ve uyum hesabı")
    p.add_argument("cmd", choices=["sample", "page", "tally"])
    p.add_argument("--run", required=True, help="koşu klasörü (içinde ifeval_tr.responses.jsonl)")
    p.add_argument("--data", default="data/ifeval_tr.jsonl")
    p.add_argument("--test", default="ifeval_tr")
    p.add_argument("--n", type=int, default=100)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--mode", choices=["tr", "naive"], default="tr")
    p.add_argument("--criteria", default=str(DEFAULT_CRITERIA))
    p.add_argument("--sheet", help="tally: doldurulmuş sayfa (varsayılan: <koşu>/audit_sheet.jsonl)")
    p.add_argument("--labeler", help="tally: kararları kimin verdiği (audit.json'a yazılır)")
    p.add_argument("--final", action="store_true", help="son ölçüm: A0 dışındaki koşular için kilit ister")
    p.add_argument("--results-root", default=None)
    p.add_argument("--out", help="page: HTML dosyasının yolu (varsayılan: <koşu>/audit_sheet.html)")
    args = p.parse_args(argv)

    run = Path(args.run)
    sheet_path = run / SHEET
    # Son ölçüm testinde eğitilmiş koşunun cevaplarını örneklemek ya da puanlamak bir erişimdir.
    from .gates import DEFAULT_RESULTS, GateError, guard_scoring, log_event

    criteria = load_criteria(args.criteria)
    if args.cmd in ("sample", "tally") and args.test in criteria.get("final_only_tests", []):
        try:
            guarded = guard_scoring(args.test, run, args.final, criteria)
        except GateError as e:
            print(f"DURDURULDU: {e}")
            return 2
        if guarded is not None and guarded.condition != "A0":
            log_event(
                args.results_root or DEFAULT_RESULTS,
                {"kind": f"denetim:{args.cmd}", "test": args.test, "criteria_version": criteria["version"],
                 "run": guarded.name, "condition": guarded.condition, "final": True},
            )
    if args.cmd == "sample":
        if sheet_path.exists():
            print(f"DURDURULDU: {sheet_path} zaten var; doldurulmuş kararların üzerine yazmıyorum")
            return 2
        exclude = set(load_criteria(args.criteria).get("exclude_keys", {}).get(args.test, []))
        responses = load_responses(run / f"{args.test}.responses.jsonl")
        sheet = sample(load_rows(args.data), responses, n=args.n, seed=args.seed, exclude=exclude)
        with open(sheet_path, "w", encoding="utf-8") as f:
            for item in sheet:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        print(f"{len(sheet)} istek, {sum(len(i['rules']) for i in sheet)} kural: {sheet_path}")
        return 0

    if args.cmd == "page":
        out = Path(args.out) if args.out else run / "audit_sheet.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page(_read_sheet(sheet_path), f"{run.name}-{args.seed}"), encoding="utf-8")
        print(f"sayfa yazıldı: {out}")
        return 0

    try:
        filled = _read_sheet(Path(args.sheet)) if args.sheet else _read_sheet(sheet_path)
        if args.sheet:
            check_same_sheet(_read_sheet(sheet_path), filled)
        result = tally(filled, mode=args.mode)
    except ValueError as e:
        print(f"DURDURULDU: {e}")
        return 2
    result["seed"] = args.seed
    if args.labeler:
        result["labeler"] = args.labeler
    (run / "audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"uyum {result['agree']}/{result['n']} = {result['agree'] / result['n']:.3f} ({result['n_prompts']} istek)")
    for d in result["disagreements"]:
        print(f"  ayrışma: istek {d['key']} | {d['id']} | insan {d['human']}, kod {d['code']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
