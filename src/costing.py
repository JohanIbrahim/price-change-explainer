"""STEP 3: costing.py - how SAP costs a BOM, rebuilt in code (all Decimal, no AI).

Rule (found in CS03 and written on the old BOM sheets): for each component, take every supplier price that is
valid on the costing date, turn it into MYR for one unit (price / per x exchange rate of that date),
and take the simple average. Unit cost = average rounded to 5 decimals; line value = qty x unit cost rounded
to 4 decimals; material cost = sum of the line values. Rounding copies SAP's floating point (legacy_round). See docs/reconciliation.md.
"""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from importer import rate_on

UNIT = Decimal("0.00001")
VALUE = Decimal("0.0001")


def legacy_round(value: Decimal, places: Decimal) -> Decimal:
    """Round the way the legacy system does. It works in binary floating point, so 0.93595 is really
    0.93594999... and rounds DOWN to 0.9359. We copy that only to reproduce SAP's printed numbers:
    Decimal(float(x)) is the exact value of the nearest double, then half-up rounding."""
    return Decimal(float(value)).quantize(places, rounding=ROUND_HALF_UP)


def valid_on(conditions: list[dict], item: str, day: date) -> list[dict]:
    return [c for c in conditions if c["item"] == item and c["valid_from"] <= day
            and (c["valid_to"] is None or day <= c["valid_to"])]


def unit_cost(conditions: list[dict], rates: list[dict], item: str, day: date) -> tuple[Decimal | None, list[dict]]:
    """(exact average MYR per unit, not rounded; the supplier prices used with their MYR value)."""
    used = []
    for c in valid_on(conditions, item, day):
        rate, rate_row = rate_on(rates, c["currency"], day)
        myr = c.get("exact_price", c["price"]) / (c["per"] or Decimal(1)) * rate
        used.append({**c, "rate": rate, "rate_src": rate_row["src"] if rate_row else "MYR", "myr_per_unit": myr})
    if not used:
        return None, used
    average = sum(u["myr_per_unit"] for u in used) / len(used)
    return average, used


def cost_bom(lines: list[dict], conditions: list[dict], rates: list[dict], day: date) -> dict:
    """lines: [{"pos", "item", "qty"}] -> each line costed, plus the material cost."""
    out, total, missing = [], Decimal(0), []
    for line in lines:
        cost, used = unit_cost(conditions, rates, line["item"], day)
        if cost is None:
            missing.append(line["item"])
            out.append({**line, "unit_cost": None, "value": None, "used": []})
            continue
        unit = legacy_round(cost, UNIT)
        value = legacy_round(line["qty"] * unit, VALUE)
        total += value
        out.append({**line, "unit_cost": unit, "exact_unit_cost": cost, "value": value, "used": used})
    return {"lines": out, "material_cost": total, "missing": missing, "date": day}
