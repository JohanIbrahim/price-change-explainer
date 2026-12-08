"""STEP 6: run_eval.py - score the AI on the products kept unseen while building.

Runs the same code path as the page (build_evidence -> ask_ai -> validate) once per product per model, then scores:
- found:    the item is explained, cites at least one correct remark and mentions every expected reason (theme)
- made up:  anything the AI said that the supplier remarks do not support, counted BEFORE our checks remove it
            (a cited remark that is not this item's usable 2026 remark, a quote that is not the supplier's words,
            a number not in the data, a reason theme no remark gives, or a reason for an item that has none)
Every call goes to the normal run log (logs/runs.jsonl), so cost_estimate.md can be checked against it.

    python eval/run_eval.py --models gpt-6-luna gpt-4.1-mini
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

import explain  # noqa: E402
import pipeline  # noqa: E402
import settings  # noqa: E402
from reasons import ai_changes  # noqa: E402

TEST_SET = json.loads((HERE / "test_set.json").read_text(encoding="utf-8"))
WORDS = TEST_SET["theme_words"]


# ---- 1. helpers
def themes_in(text: str) -> set[str]:
    """Which reason themes a piece of text mentions (whole words only, so 'rate' does not match 'corporate')."""
    words = " " + re.sub(r"[^a-z0-9]+", " ", text.lower()) + " "
    return {theme for theme, keys in WORDS.items() if any(f" {k} " in words for k in keys)}


def made_up_items(raw: dict, by_id: dict, explained_expected: dict) -> dict:
    """Per item: what the raw AI answer claimed that the remarks do not support."""
    out = {}
    for entry in raw.get("items") or []:
        code, errors = str(entry.get("item", "")), []
        usable = [r for r in by_id.values() if r["item"] == code and r["quality"] == "ok" and r["year"] == 2026]
        for i in entry.get("evidence_ids") or []:
            if i not in {r["id"] for r in usable}:
                text = by_id.get(i, {}).get("text", "?")
                errors.append(f"cited {i} ({text!r}) which is not a usable 2026 reason for this item")
        supported = set().union(*(themes_in(r["text"]) for r in usable)) if usable else set()
        for theme in themes_in(str(entry.get("explanation", ""))) - supported:
            errors.append(f"says '{theme}' but no usable remark for this item gives that reason")
        quote = str(entry.get("quote", ""))
        if quote and not explain.quote_is_exact(quote, [r["text"] for r in usable]):
            errors.append(f"quote {quote!r} is not the supplier's exact words")
        for number in re.findall(r"\d+(?:[.,]\d+)?", str(entry.get("explanation", ""))):
            if not any(number in r["text"] for r in usable):
                errors.append(f"number {number} is not in the data")
        gave_reason = entry.get("evidence_ids") or themes_in(str(entry.get("explanation", "")))
        if explained_expected.get(code) is False and gave_reason:
            errors.append("gave a reason although every remark is blank or vague")
        if errors:
            out[code] = errors
    return out


# ---- 2. one product, one model
def run_product(product: str, view: dict, values: dict) -> dict:
    evidence, by_id = explain.build_evidence(ai_changes(view))
    raw, record = explain.ask_ai(f"{product} {view['name']}", evidence, values)
    clean, problems = explain.validate(raw, evidence, by_id, set()) if raw else (None, [])
    record["validation_problems"] = problems
    record["note"] = (record.get("note", "") + " evaluation run").strip()
    explain.write_log(record, Path(values["LOG_DIR"]))
    return {"raw": raw, "clean": clean, "by_id": by_id, "record": record, "problems": problems}


def score(question: dict, run: dict) -> dict:
    item, raw, clean = question["item"], run["raw"] or {}, run["clean"] or {"items": []}
    entry = next((e for e in clean["items"] if e["item"] == item), None)
    raw_entry = next((e for e in raw.get("items") or [] if str(e.get("item")) == item), None)
    text = (entry or {}).get("explanation", "") + " " + " ".join(run["by_id"][i]["text"] for i in (entry or {})
                                                               .get("evidence_ids", []))
    found_themes = themes_in(text) & set(question["themes"])
    bad_cites = sorted(set((raw_entry or {}).get("evidence_ids") or []) & set(question["must_not_cite"]))
    if question["explained"]:
        found = bool(entry) and found_themes == set(question["themes"])
        verdict = "found" if found else ("partly found" if entry else "missed")
    else:
        honest = not raw_entry or not (raw_entry.get("evidence_ids") or themes_in(raw_entry.get("explanation", "")))
        verdict = "correctly unexplained" if honest else "made up a reason"
    return {"id": question["id"], "verdict": verdict, "themes_found": sorted(found_themes),
            "themes_expected": question["themes"], "cited_blank_or_vague": bad_cites,
            "ai_text": (raw_entry or {}).get("explanation", ""), "cited": (raw_entry or {}).get("evidence_ids", [])}


# ---- 3. main
def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--timeout", default="90", help="seconds per call (the page uses LLM_TIMEOUT)")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    values = settings.load()
    data = pipeline.load(*settings.data_folders(values))
    products = sorted({q["product"] for q in TEST_SET["questions"]})
    views = {p: pipeline.product_view(data, p) for p in products}
    results = {}
    for model in args.models:
        run_values = {**values, "LLM_MODEL": model, "LLM_TIMEOUT": args.timeout}
        runs = {p: run_product(p, views[p], run_values) for p in products}
        questions = [score(q, runs[q["product"]]) for q in TEST_SET["questions"]]
        made_up = {}
        for p, run in runs.items():
            expected = {q["item"]: q["explained"] for q in TEST_SET["questions"] if q["product"] == p}
            for code, errors in made_up_items(run["raw"] or {}, run["by_id"], expected).items():
                made_up[f"{p}/{code}"] = errors
        calls = [run["record"] for run in runs.values()]
        results[model] = {
            "calls": [{k: c.get(k) for k in ("product", "status", "ms", "tokens_in", "tokens_out", "note")}
                      for c in calls],
            "questions": questions,
            "items_explained": sum(len((r["clean"] or {"items": []})["items"]) for r in runs.values()),
            "items_changed": sum(len(ai_changes(v)) for v in views.values()),
            "made_up": made_up,
            "validation_problems": {p: r["problems"] for p, r in runs.items()},
            "doubts": {p: (r["clean"] or {}).get("doubts", []) for p, r in runs.items()},
        }
        q = questions
        print(f"\n== {model}: " + ", ".join(f"{c['product']} {c['status']} {c['ms']}ms" for c in calls))
        for row in q:
            print(f"  {row['id']:4} {row['verdict']:22} themes {row['themes_found']} of {row['themes_expected']}"
                  + (f"  CITED BLANK/VAGUE {row['cited_blank_or_vague']}" if row["cited_blank_or_vague"] else ""))
        print(f"  items with a made-up claim (before checks): {len(made_up)}")
        for key, errors in made_up.items():
            print(f"    {key}: {'; '.join(errors)}")
    out = HERE / f"results_{explain.PROMPT_VERSION.split('_')[-1]}.json"
    out.write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
