"""STEP 3: reasons.py - link every changed item to its suppliers, their prices and the remark for each change.

For one product:
- which suppliers priced the item last year (FY2025 costing date) and now (CS03 costing date)
- how much of the item's change is the supplier's own price and how much is the exchange rate (code, exact)
- the 2026 remarks (between the two costing dates) with file > sheet > row: these are the reasons
- the 2027 quotes: shown apart, as what is likely to change next, never as a reason for today's price
- flags: blank / vague / suspicious remark, remark that contradicts the price move, SAP and price list disagree,
  price in the list but not in SAP, supplier name not in SAP, "no reply yet", unreadable cells
"""
import re
from datetime import date
from decimal import Decimal

from compare import compare_product
from costing import valid_on
from explain import reason_quality
from importer import match_supplier, name_key, rate_on

NEW_DATE = date(2026, 12, 1)  # CS03 costing date in the export header
UP_WORDS = re.compile(r"(?i)\b(increase|increased|up|rise|rose|surge|higher|hike|naik|more expensive|inflation)\b")
DOWN_WORDS = re.compile(r"(?i)\b(reduc\w*|decrease\w*|discount|lower|cheaper|down|promo\w*|rebate)\b")
SAME_WORDS = re.compile(r"(?i)\b(unchanged|no change|same as last year|same price|maintain\w*)\b")
ZERO = Decimal(0)


def costing_date_from(path) -> date:
    """'Plant: 1000   Costing date: 01.12.2026' in the CS03 export header; falls back to NEW_DATE."""
    try:
        head = path.read_text(encoding="utf-8-sig", errors="replace")[:400]
        match = re.search(r"Costing date:\s*(\d{2})\.(\d{2})\.(\d{4})", head)
        return date(int(match[3]), int(match[2]), int(match[1])) if match else NEW_DATE
    except OSError:
        return NEW_DATE


def direction_conflict(remark: str, move: Decimal) -> str | None:
    """A remark that says the opposite of what the price did."""
    if move > 0 and DOWN_WORDS.search(remark) and not UP_WORDS.search(remark):
        return "the remark suggests a decrease, but the price went up"
    if move < 0 and UP_WORDS.search(remark) and not DOWN_WORDS.search(remark):
        return "the remark suggests an increase, but the price went down"
    if move != 0 and SAME_WORDS.search(remark):
        return "the remark says unchanged, but the price changed"
    return None


def supplier_prices(conditions: list[dict], rates: list[dict], item: str, day: date) -> dict:
    """{vendor: {price, per, currency, rate, myr}} valid on the day."""
    out = {}
    for c in valid_on(conditions, item, day):
        rate, _ = rate_on(rates, c["currency"], day)
        price = c.get("exact_price", c["price"])
        out[c["vendor"]] = {"price": price, "per": c["per"] or Decimal(1), "currency": c["currency"], "rate": rate,
                            "myr": price / (c["per"] or Decimal(1)) * rate, "src": c.get("price_src", c["src"]),
                            "condition": c}
    return out


def analyse(product: str, sap: dict, company: dict, unmatched_conditions: list[dict]) -> dict:
    old_sheet = company["old_boms"].get(product)
    result = compare_product(product, sap, old_sheet)
    old_date = (old_sheet or {}).get("costing_date") or date(2025, 12, 31)
    new_date = sap.get("costing_date", NEW_DATE)
    result.update(old_date=old_date, new_date=new_date, evidence=[], outlook=[], product_flags=[])
    if old_sheet is None:
        result["product_flags"].append("No Old Product Bom sheet for this product: last year's cost is unknown.")
    if old_sheet:
        result["product_flags"] += old_sheet["flags"]
    conflicts = {(c["item"], c["vendor"]) for c in unmatched_conditions}
    counter = 0
    for row in result["rows"]:
        item = row["item"]
        sheet = company["price_lists"].get(item)
        row.update(suppliers=[], remarks=[], flags=[], price_effect=ZERO, fx_effect=ZERO, mix_effect=ZERO)
        if sheet is None:
            row["flags"].append("No price list file for this item.")
            sheet = {"entries": [], "flags": []}
        row["flags"] += sheet["flags"]
        old_p = supplier_prices(sap["conditions"], sap["rates"], item, old_date)
        new_p = supplier_prices(sap["conditions"], sap["rates"], item, new_date)
        qty = row["new_qty"] or row["old_qty"] or Decimal(1)
        n_new = len(new_p) or 1
        for code in sorted(set(old_p) | set(new_p)):
            o, n = old_p.get(code), new_p.get(code)
            entry = {"vendor": code, "name": sap["vendors"].get(code, {}).get("name", code), "old": o, "new": n,
                     "status": "same supplier" if o and n else "new supplier" if n else "dropped supplier"}
            if o and n:
                at_old_rate = n["price"] / n["per"] * o["rate"]
                entry["price_effect"] = qty * (at_old_rate - o["myr"]) / n_new  # MYR in this product
                entry["fx_effect"] = qty * (n["myr"] - at_old_rate) / n_new
                entry["own_change"] = (n["price"] / n["per"]) - (o["price"] / o["per"])  # in its own currency
                row["price_effect"] += entry["price_effect"]
                row["fx_effect"] += entry["fx_effect"]
            row["suppliers"].append(entry)
            if (item, code) in conflicts:
                row["flags"].append(f"SAP and the price list disagree on {entry['name']}'s price: SAP's price is used "
                                    "for the cost (see reconciliation).")
        exact_unit_change = (sum(p["myr"] for p in new_p.values()) / n_new
                             - (sum(p["myr"] for p in old_p.values()) / (len(old_p) or 1)) if old_p and new_p else ZERO)
        row["mix_effect"] = qty * exact_unit_change - row["price_effect"] - row["fx_effect"]
        row["rounding"] = row["delta"] - qty * exact_unit_change if old_p and new_p else ZERO
        if any(s["status"] != "same supplier" for s in row["suppliers"]):
            row["flags"].append("The set of suppliers changed since last year: part of the change is the new average "
                                "over different suppliers.")

        # remarks from the item manager's price list, oldest first per supplier, so each row knows its own move
        previous = {}
        for e in sorted(sheet["entries"], key=lambda x: (x["date"] or date.min, x["row"])):
            code, how = match_supplier(e["supplier"], sap["vendors"])
            when = e["date"]
            key = code or name_key(e["supplier"])
            before = e["old_price"] if e["old_price"] is not None else previous.get(key)
            if e["price"] is not None:
                previous[key] = e["price"]
            record = {"supplier_text": e["supplier"], "vendor": code, "match": how, "date": when,
                      "price": e["price"], "currency": e["currency"], "text": e["remark"],
                      "quality": reason_quality(e["remark"]), "file": e["file"], "sheet": e["sheet"],
                      "row": e["row"], "src": e["src"], "no_reply": e["no_reply"], "problems": e["problems"]}
            if when is None:
                row["flags"].append(f"Unreadable date {e['raw_date']!r} at {e['src']}: row not used.")
                continue
            if code is None and when.year >= 2026:
                row["flags"].append(f"Supplier {e['supplier']!r} at {e['src']} is not a vendor in SAP (LFA1): "
                                    "shown, not used for the cost.")
            if when.year >= 2027 or when > new_date:
                record["year"] = when.year
                row.setdefault("outlook", []).append(record)
                result["outlook"].append({**record, "item": item, "item_name": row["name"]})
                continue
            if not (old_date < when <= new_date):
                continue
            counter += 1
            record.update(id=f"E{counter}", year=2026, item=item)
            move = e["price"] - before if e["price"] is not None and before is not None else None
            record["price_move"] = move
            record["uncertain"] = e["remark"].rstrip().endswith("?")
            if move is not None and record["quality"] in ("ok", "vague"):
                if conflict := direction_conflict(e["remark"], move):
                    record["conflict"] = conflict
                    record["quality"] = "conflicting"
            if e["no_reply"]:
                record["quality"] = "no reply yet"
            in_sap = [c for c in valid_on(sap["conditions"], item, when) if c["vendor"] == code]
            sap_price = in_sap[0].get("exact_price", in_sap[0]["price"]) if in_sap else None
            if code and e["price"] is not None and sap_price is not None and sap_price != e["price"]                     and (item, code) not in conflicts:
                record["not_in_sap"] = True
                row["flags"].append(f"Price change on {when:%d.%m.%Y} from {e['supplier']} ({e['src']}) is in the "
                                    "price list but not in SAP: the SAP cost does not include it.")
            for problem in e["problems"]:
                row["flags"].append(f"{e['src']}: {problem}.")
            row["remarks"].append(record)
            result["evidence"].append(record)

        if row["direction"] != "same" and row["price_effect"] == 0 and row["fx_effect"] != 0 and not row["mix_effect"]:
            row["flags"].append("Only the exchange rate moved: no supplier changed its own price.")
        usable = [r for r in row["remarks"] if r["quality"] == "ok"]
        row["explained"] = bool(usable) or (row["price_effect"] == 0 and row["mix_effect"] == 0)
        if row["direction"] != "same" and not usable and row["price_effect"] != 0:
            row["flags"].append("No usable 2026 reason recorded for this change (blank, vague or conflicting remarks).")
    return result


def ai_changes(result: dict) -> list[dict]:
    """The rows explain.explain() needs: only items that moved, with their 2026 remarks."""
    out = []
    for row in result["rows"]:
        if row["direction"] == "same":
            continue
        out.append({"item": row["item"], "name": row["name"], "direction": row["direction"],
                    "remarks": [{"id": r["id"], "supplier": (r["vendor"] and next(
                        (s["name"] for s in row["suppliers"] if s["vendor"] == r["vendor"]), r["supplier_text"]))
                        or r["supplier_text"], "year": 2026, "text": r["text"], "quality": r["quality"],
                        "file": r["file"], "sheet": r["sheet"], "row": r["row"]} for r in row["remarks"]]})
    return out
