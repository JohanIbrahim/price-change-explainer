"""Check the costing rule against SAP (CS03 export) and the old BOM sheets, line by line, exact decimals.

Usage: python scripts/reconcile.py <exports folder> <company folder> [--all]
Holdout products (eval/split.json) are skipped unless --all is given (used only after the code is frozen).
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from costing import cost_bom  # noqa: E402
from importer import load_company, load_sap, precise_prices  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main(exports: Path, company: Path, include_holdout: bool) -> int:
    split = json.loads((ROOT / "eval" / "split.json").read_text())
    skip = set() if include_holdout else set(split["holdout_unseen"])
    sap = load_sap(exports)
    files = load_company(company)
    joined = precise_prices(sap, files)
    print(f"conditions with an exact price-list price: {joined['matched']}, without: {len(joined['unmatched'])}")
    for c in joined["unmatched"]:
        print(f"   no exact price: item {c['item']} vendor {c['vendor']} from {c['valid_from']} {c['price']} {c['currency']}")
    problems = 0
    for product in sorted({r["product"] for r in sap["costed"]} - skip):
        lines = [r for r in sap["costed"] if r["product"] == product]
        result = cost_bom(lines, sap["conditions"], sap["rates"], date(2026, 12, 1))
        bad = [(r, line) for r, line in zip(result["lines"], lines)
               if r["unit_cost"] != line["unit_cost"] or r["value"] != line["value"]]
        sap_total = sap["material_cost"][product]["value"]
        old = files["old_boms"].get(product)
        old_ok = "no old BOM"
        if old:
            old_result = cost_bom(old["lines"], sap["conditions"], sap["rates"], old["costing_date"])
            old_bad = [(r, line) for r, line in zip(old_result["lines"], old["lines"])
                       if r["unit_cost"] != line["unit_cost"] or r["value"] != line["value"]]
            old_ok = (f"old {old['material_cost']['value']} vs rebuilt {old_result['material_cost']} "
                      f"({'match' if old_result['material_cost'] == old['material_cost']['value'] else 'DIFF'}, "
                      f"{len(old_bad)} line diffs)")
            for r, line in old_bad:
                print(f"   old {product} {line['item']}: sheet {line['unit_cost']}/{line['value']} "
                      f"rebuilt {r['unit_cost']}/{r['value']} [{line['src']}]")
            problems += len(old_bad)
        flag = "match" if result["material_cost"] == sap_total and not bad else "DIFF"
        print(f"{product}: CS03 {sap_total} rebuilt {result['material_cost']} {flag}, {len(bad)} line diffs | {old_ok}")
        for r, line in bad:
            print(f"   {line['item']}: SAP {line['unit_cost']}/{line['value']} rebuilt {r['unit_cost']}/{r['value']}")
        problems += len(bad) + (result["material_cost"] != sap_total)
    print("problems:", problems)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2]), "--all" in sys.argv))
