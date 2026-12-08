"""STEP 3: compare.py - new BOM (SAP CS03 export) against last year's BOM (Old Product Bom sheet), in code.

Each item's contribution = new line value - old line value (MYR, exact). The contributions add up exactly to the
change in material cost, so nothing is lost or hidden. Items added, removed or with a new quantity are labelled.
"""
from decimal import Decimal

ZERO = Decimal(0)


def compare_product(product: str, sap: dict, old: dict | None) -> dict:
    new_lines = {r["item"]: r for r in sap["costed"] if r["product"] == product}
    old_lines = {line["item"]: line for line in (old or {}).get("lines", [])}
    rows = []
    for item in list(new_lines) + [i for i in old_lines if i not in new_lines]:
        new, before = new_lines.get(item), old_lines.get(item)
        new_value = new["value"] if new else ZERO
        old_value = before["value"] if before else ZERO
        delta = new_value - old_value
        label = "added" if not before else "removed" if not new else \
            "quantity changed" if new["qty"] != before["qty"] else ""
        rows.append({"item": item, "name": (new or {}).get("item_name") or before["item_name"],
                     "old_qty": before["qty"] if before else None, "new_qty": new["qty"] if new else None,
                     "old_unit": before["unit_cost"] if before else None, "new_unit": new["unit_cost"] if new else None,
                     "old_value": old_value, "new_value": new_value, "delta": delta,
                     "direction": "up" if delta > 0 else "down" if delta < 0 else "same", "label": label,
                     "new_src": new["src"] if new else None, "old_src": before["src"] if before else None})
    old_total = old["material_cost"]["value"] if old and old.get("material_cost") else None
    new_total = sap["material_cost"].get(product, {}).get("value")
    total_delta = None if old_total is None or new_total is None else new_total - old_total
    check = sum((r["delta"] for r in rows), ZERO)
    rows.sort(key=lambda r: abs(r["delta"]), reverse=True)
    for r in rows:
        r["share"] = (r["delta"] / total_delta * 100) if total_delta else None
    return {"product": product, "name": next(iter(new_lines.values()))["product_name"] if new_lines else "",
            "old_total": old_total, "new_total": new_total, "delta": total_delta,
            "percent": (total_delta / old_total * 100) if total_delta is not None and old_total else None,
            "rows": rows, "sum_of_contributions": check,
            "adds_up": total_delta is not None and check == total_delta,
            "old_date": (old or {}).get("costing_date"), "old_src": (old or {}).get("material_cost", {}).get("src"),
            "new_src": sap["material_cost"].get(product, {}).get("src")}
