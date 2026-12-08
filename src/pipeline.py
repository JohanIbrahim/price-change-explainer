"""STEP 5: pipeline.py - read both folders once and get everything the page needs (no AI here).

files -> importer (clean records) -> precise prices -> costing check against CS03 -> reasons per product
"""
import hashlib
from pathlib import Path

from costing import cost_bom
from importer import load_company, load_sap, precise_prices
from reasons import analyse, costing_date_from


def fingerprint(*folders: Path) -> str:
    """Changes when any file in the folders changes, so the page re-reads only then."""
    h = hashlib.sha256()
    for folder in folders:
        for f in sorted(Path(folder).rglob("*")):
            if f.is_file():
                h.update(f"{f}|{f.stat().st_size}|{f.stat().st_mtime_ns}".encode())
    return h.hexdigest()


def load(exports: Path, company_dir: Path) -> dict:
    sap = load_sap(exports)
    sap["costing_date"] = costing_date_from(exports / "SAP_EXPORT_COSTED_BOM.csv")
    company = load_company(company_dir)
    joined = precise_prices(sap, company)
    products = {}
    for r in sap["costed"]:
        products.setdefault(r["product"], r["product_name"])
    checks = {}
    for product in products:
        lines = [r for r in sap["costed"] if r["product"] == product]
        rebuilt = cost_bom(lines, sap["conditions"], sap["rates"], sap["costing_date"])
        checks[product] = {"sap": sap["material_cost"].get(product, {}).get("value"),
                           "rebuilt": rebuilt["material_cost"],
                           "lines_differ": sum(a["value"] != b["value"] for a, b in zip(rebuilt["lines"], lines))}
    return {"sap": sap, "company": company, "unmatched": joined["unmatched"], "products": products,
            "checks": checks, "problems": company["problems"]}


def product_view(data: dict, product: str) -> dict:
    return analyse(product, data["sap"], data["company"], data["unmatched"])
