"""STEP 2: importer.py - read the legacy files as they are (read only, no hand editing) into clean records.

SAP exports (folder 1)                      company files (folder 2)
- SAP_EXPORT_BOM.csv          BOM listing    - Old Product Bom/OldBOM_FY2025_<product>_<name>.xlsx
- SAP_EXPORT_COSTED_BOM.csv   CS03 cost      - price_lists/PriceList_<item>_<name>.xlsx
- SAP_EXPORT_PRICE_CONDITIONS.csv  ME13 prices
- SE16_MARA.txt / SE16_LFA1.txt / SE16_TCURR.txt   materials, vendors, exchange rates

The SAP files are report lists: title lines, page headers repeated, dashed lines, '*' total lines,
';' between fields, decimal comma (1,000 = one) and dot thousands (1.000 = one thousand), 18-digit numbers.
Every record keeps "src" = file > sheet > row, so each value can be traced back.
"""
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from safe_files import FileProblem, csv_rows, excel_rows, read_text, source

HEADER_STARTS = {"Product", "Vendor"}
SUFFIXES = r"\b(SDN BHD|SDN\. BHD\.|BHD|CO LTD|CO\.? LTD\.?|LTD|GMBH|INC|JSC|CORP|PTE)\b"


# ---- small helpers
def sap_number(text) -> Decimal | None:
    """SAP list numbers: '1,000' -> 1, '1.000' -> 1000, '2,25-' -> -2.25, '' -> None."""
    text = str(text or "").strip()
    if not text:
        return None
    negative = text.endswith("-")
    text = text.rstrip("-").replace(".", "").replace(",", ".")
    if not re.fullmatch(r"\d+(\.\d+)?", text):
        return None
    return -Decimal(text) if negative else Decimal(text)


def material(code) -> str:
    """'000000000000100015' or 100015 -> '100015' (the short number used in the company files)."""
    text = str(code or "").strip()
    if isinstance(code, float) and code.is_integer():
        text = str(int(code))
    return text.lstrip("0") or text


def vendor(code) -> str:
    return str(code or "").strip().lstrip("0")


def sap_date(text) -> date | None:
    """'01.12.2026' -> date; '31.12.9999' means open-ended."""
    match = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{4})", str(text or "").strip())
    return date(int(match[3]), int(match[2]), int(match[1])) if match else None


def any_date(value) -> date | None:
    """The price lists mix real dates, '01-Jan-24', '01/10/2025' (day first) and '18-Nov-26'."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    for pattern in ("%d-%b-%y", "%d-%b-%Y", "%d/%m/%Y", "%d/%m/%y", "%d.%m.%Y", "%Y-%m-%d", "%d %b %Y"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    return None


def excel_decimal(value) -> Decimal | None:
    """Excel stores floats; repr() gives the shortest text that is the same number (3.55 stays 3.55)."""
    if value is None or isinstance(value, bool) or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, (int, float)):
        return Decimal(repr(value)) if isinstance(value, float) else Decimal(value)
    from money import to_decimal
    return to_decimal(value)


def name_key(name: str) -> str:
    """'Bintang Supplies' and 'BINTANG SUPPLIES SDN BHD' -> 'BINTANG SUPPLIES'."""
    text = re.sub(SUFFIXES, " ", str(name or "").upper())
    return re.sub(r"[^A-Z0-9]+", " ", text).strip()


# ---- SAP report lists
def sap_list(path: Path) -> tuple[list[dict], list[dict]]:
    """(data rows, '*' total rows). The header line is found by name, so page breaks do not matter."""
    rows, totals, header = [], [], None
    for row in csv_rows(path):
        cells = row["cells"]
        first = cells[0] if cells else ""
        if first in HEADER_STARTS:  # the column titles, repeated on every page
            header = cells
            continue
        if header is None or not (first[:1].isdigit() or first == "*"):
            continue  # page title, run date, empty or dashed line: data rows start with a number or '*'
        record = {"src": source(row), **dict(zip(header, cells))}
        (totals if first == "*" else rows).append(record)
    return rows, totals


def se16(path: Path) -> list[dict]:
    """SE16 table downloads: a title block, then tab-separated columns."""
    lines = read_text(path).splitlines()
    start = next(i for i, line in enumerate(lines) if "\t" in line)
    header = lines[start].split("\t")
    out = []
    for number, line in enumerate(lines[start + 1:], start=start + 2):
        if line.strip():
            out.append({"src": f"{path.name} > row {number}", **dict(zip(header, line.split("\t")))})
    return out


def tcurr_date(gdatu: str) -> date:
    """SAP keeps exchange-rate dates inverted: 99999999 - YYYYMMDD. 79738998 -> 2026-10-01."""
    value = str(99999999 - int(gdatu))
    return date(int(value[:4]), int(value[4:6]), int(value[6:]))


def load_sap(folder: Path) -> dict:
    data = {"files": []}
    bom, bom_totals = sap_list(folder / "SAP_EXPORT_BOM.csv")
    costed, cost_totals = sap_list(folder / "SAP_EXPORT_COSTED_BOM.csv")
    conditions, _ = sap_list(folder / "SAP_EXPORT_PRICE_CONDITIONS.csv")
    data["bom"] = [{"product": material(r["Product"]), "product_name": r["Product description"].strip(),
                    "pos": r["Item"], "item": material(r["Component"]), "item_name": r["Component description"].strip(),
                    "qty": sap_number(r["Qty"]), "uom": r["UoM"], "src": r["src"]} for r in bom]
    data["costed"] = [{"product": material(r["Product"]), "product_name": r["Product description"].strip(),
                       "pos": r["Item"], "item": material(r["Component"]), "item_name": r["Component description"].strip(),
                       "qty": sap_number(r["Qty"]), "unit_cost": sap_number(r["Unit cost"]),
                       "value": sap_number(r["Value"]), "currency": r["Crcy"], "src": r["src"]} for r in costed]
    data["material_cost"] = {}
    for r in cost_totals:
        match = re.search(r"(\d{6,})", r.get("Component description", "") or " ".join(r.values()))
        if match:
            data["material_cost"][material(match[1])] = {"value": sap_number(r["Value"]), "src": r["src"]}
    data["bom_counts"] = {}
    for r in bom_totals:
        match = re.search(r"(\d{6,})", r.get("Component", ""))
        if match:
            data["bom_counts"][material(match[1])] = int(r.get("Component description") or 0)
    data["conditions"] = [{"vendor": vendor(r["Vendor"]), "vendor_name": r["Vendor name"].strip(),
                           "item": material(r["Material"]), "price": sap_number(r["Net price"]),
                           "currency": r["Crcy"], "per": sap_number(r["Per"]), "uom": r["UoM"],
                           "valid_from": sap_date(r["Valid from"]), "valid_to": sap_date(r["Valid to"]),
                           "src": r["src"]} for r in conditions]
    data["vendors"] = {vendor(r["LIFNR"]): {"name": r["NAME1"], "country": r["LAND1"], "currency": r["WAERS"],
                                            "src": r["src"]} for r in se16(folder / "SE16_LFA1.txt")}
    data["materials"] = {material(r["MATNR"]): {"name": r["MAKTX"], "group": r["MATKL"], "type": r["MTART"],
                                                "uom": r["MEINS"], "src": r["src"]} for r in se16(folder / "SE16_MARA.txt")}
    data["rates"] = sorted(({"from": r["FCURR"], "to": r["TCURR"], "date": tcurr_date(r["GDATU"]),
                             "rate": Decimal(r["UKURS"]) * Decimal(r["TFACT"] or 1) / Decimal(r["FFACT"] or 1),
                             "src": r["src"]} for r in se16(folder / "SE16_TCURR.txt")), key=lambda r: r["date"])
    return data


def rate_on(rates: list[dict], currency: str, day: date) -> tuple[Decimal, dict | None]:
    """The latest rate that started on or before the day (MYR is 1)."""
    if currency == "MYR":
        return Decimal(1), None
    found = [r for r in rates if r["from"] == currency and r["date"] <= day]
    if not found:
        raise ValueError(f"No {currency}->MYR exchange rate on or before {day}")
    return found[-1]["rate"], found[-1]


# ---- company files
def product_from_name(path: Path) -> str | None:
    match = re.search(r"_(\d{6})_", path.name)
    return match[1] if match else None


def old_bom(path: Path) -> dict:
    """One frozen FY2025 costing sheet -> {product, costing_date, lines: [...], material_cost, rates}."""
    sheets = excel_rows(path)
    name = next(n for n in sheets if n.lower().startswith("costing"))
    rows = sheets[name]
    out = {"file": path.name, "sheet": name, "product": product_from_name(path), "lines": [], "flags": []}
    header = None
    current = None
    for row in rows:
        cells = list(row["cells"]) + [None] * 14
        label = str(cells[0] or "").strip()
        if label == "Product" and cells[2] is not None:
            out["product_in_sheet"] = material(cells[2])
            out["product_name"] = str(cells[5] or "").strip()
        if str(cells[5] or "").startswith("Costing date") and cells[6]:
            out["costing_date"] = any_date(cells[6])
        if label == "Item" and str(cells[1]).strip() == "Part No":
            header = row["row"]
            continue
        if header is None:
            continue
        if label.upper().startswith("TOTAL MATERIAL COST"):
            out["material_cost"] = {"value": excel_decimal(cells[12]), "src": source(row)}
        elif label.upper().startswith("TOTAL PRODUCT COST"):
            out["product_cost"] = {"value": excel_decimal(cells[12]), "src": source(row)}
        elif re.fullmatch(r"\d{4}", label) and cells[1] is not None:  # a component line
            current = {"pos": label, "item": material(cells[1]), "item_name": str(cells[2] or "").strip(),
                       "qty": excel_decimal(cells[3]), "uom": cells[4], "unit_cost": excel_decimal(cells[11]),
                       "value": excel_decimal(cells[12]), "suppliers": [], "src": source(row)}
            out["lines"].append(current)
        if current is not None and cells[5] and not label.upper().startswith(("SUB-TOTAL", "TOTAL")) \
                and (re.fullmatch(r"\d{4}", label) or not label):
            current["suppliers"].append({"name": str(cells[5]).strip(), "currency": cells[7],
                                         "price": excel_decimal(cells[8]), "per": excel_decimal(cells[9]),
                                         "myr_per_unit": excel_decimal(cells[10]), "src": source(row)})
        if label and not re.fullmatch(r"\d{4}", label) and cells[1] is None and cells[5] is None:
            current = None  # a category title or a sub-total ends the component
    fx_name = next((n for n in sheets if "fx" in n.lower()), None)
    out["rates"] = {}
    for row in sheets.get(fx_name, []):
        cells = row["cells"]
        if cells and isinstance(cells[0], str) and re.fullmatch(r"[A-Z]{3}", cells[0].strip()):
            out["rates"][cells[0].strip()] = {"rate": excel_decimal(cells[1]), "from": any_date(cells[2]),
                                              "src": source(row)}
    if out.get("product_in_sheet") and out["product_in_sheet"] != out["product"]:
        out["flags"].append(f"File name says product {out['product']} but the sheet says {out['product_in_sheet']}.")
    return out


YEAR_ROW = re.compile(r"-+\s*(\d{4})\s*-+")
# The 49 price lists use 4 layouts. Each column is found by its title, so one reader handles all of them.
COLUMNS = {
    "date": ("eff. date", "date", "effective"),
    "supplier": ("supplier name", "supplier", "vendor"),
    "origin": ("origin", "local/os"),
    "currency": ("ccy", "cur", "curr"),
    "per": ("uom qty", "per"),
    "price": ("unit price", "price", "after", "new price"),
    "old_price": ("before", "old price"),
    "chg": ("chg %", "chg", "%"),
    "remark": ("supplier remarks", "why", "remarks", "reason (supplier)"),
    "received": ("recv", "date rec'd"),
}
YELLOW = ("FFFF00", "FFFF99", "FFEB9C", "FFF2CC", "FFFFCC")


def header_map(cells: list) -> dict[str, int] | None:
    """{role: column index} when this row is the column-title row, else None."""
    titles = [str(c or "").strip().lower() for c in cells]
    found = {role: titles.index(name) for role, names in COLUMNS.items() for name in names if name in titles}
    return found if {"date", "supplier", "price"} <= found.keys() else None


def percent(value) -> Decimal | None:
    """0.0452 (Excel percent) or '+4.5%' (text) -> 0.045 as a fraction."""
    if isinstance(value, str) and value.strip().endswith("%"):
        number = excel_decimal(value.strip().rstrip("%").replace("+", ""))
        return None if number is None else number / 100
    return excel_decimal(value)


def price_list(path: Path) -> dict:
    """One item's master price list -> {item, entries: [{date, supplier, currency, per, price, remark, src}]}."""
    sheets = excel_rows(path)
    name, rows = next(iter(sheets.items()))
    file_item = re.search(r"_(\d{6})_", path.name)
    out = {"file": path.name, "sheet": name, "item": file_item[1] if file_item else None, "entries": [], "flags": []}
    cols = None
    supplier = ""
    for row in rows:
        cells = list(row["cells"]) + [None] * 12
        if cols is None:
            cols = header_map(cells)
            text = " ".join(str(c) for c in cells if c is not None)
            match = re.search(r"(1\d{5})", text)
            if match and cols is None:
                out["item_in_sheet"] = match[1]
            continue
        if all(c is None or str(c).strip() == "" for c in cells) or YEAR_ROW.fullmatch(str(cells[0] or "").strip()):
            continue

        def get(role):
            return cells[cols[role]] if role in cols else None

        supplier = str(get("supplier") or "").strip() or supplier  # layout B names the supplier once per group
        raw_per = get("per")
        entry = {"raw_date": get("date"), "date": any_date(get("date")), "supplier": supplier,
                 "origin": str(get("origin") or "").strip(), "currency": str(get("currency") or "").strip().upper(),
                 "per": excel_decimal(raw_per), "raw_per": raw_per, "price": excel_decimal(get("price")),
                 "old_price": excel_decimal(get("old_price")), "chg": percent(get("chg")),
                 "remark": "" if get("remark") is None else str(get("remark")).strip(),
                 "received": any_date(get("received")), "no_reply": any(str(f).upper().endswith(YELLOW)
                                                                         for f in row.get("fills", [])),
                 "src": source(row), "row": row["row"], "file": path.name, "sheet": name}
        problems = []
        if entry["date"] is None:
            problems.append(f"date {get('date')!r} could not be read")
        if entry["price"] is None:
            problems.append("price is blank or not a number")
        if raw_per is not None and entry["per"] is None:
            problems.append(f"'per' is {raw_per!r}, not a number: SAP's value is used")
        entry["problems"] = problems
        out["entries"].append(entry)
    if cols is None:
        out["flags"].append("No column-title row found: file not read.")
    if out.get("item_in_sheet") and out["item"] and out["item_in_sheet"] != out["item"]:
        out["flags"].append(f"File name says item {out['item']} but the sheet says {out['item_in_sheet']}.")
    return out


def load_company(folder: Path) -> dict:
    boms, lists, problems = {}, {}, []
    for path in sorted((folder / "Old Product Bom").glob("*.xls*")):
        try:
            sheet = old_bom(path)
            boms[sheet["product"]] = sheet
        except (FileProblem, StopIteration, KeyError) as error:
            problems.append(f"{path.name}: {error}")
    for path in sorted((folder / "price_lists").glob("*.xls*")):
        try:
            sheet = price_list(path)
            lists[sheet["item"] or path.stem] = sheet
        except (FileProblem, StopIteration) as error:
            problems.append(f"{path.name}: {error}")
    return {"old_boms": boms, "price_lists": lists, "problems": problems}


def match_supplier(name: str, vendors: dict) -> tuple[str | None, str]:
    """Company-file supplier text -> SAP vendor number. ('exact'|'alias'|'none')."""
    key = name_key(name)
    if not key:
        return None, "none"
    exact = [code for code, v in vendors.items() if name_key(v["name"]) == key]
    if len(exact) == 1:
        return exact[0], "exact"
    starts = [code for code, v in vendors.items() if name_key(v["name"]).startswith(key + " ")
              or key.startswith(name_key(v["name"]) + " ")]
    if len(starts) == 1:
        return starts[0], "alias"
    return None, "none"


CENT = Decimal("0.01")


def precise_prices(sap: dict, company: dict) -> dict:
    """SAP's condition list prints prices rounded to 2 decimals, but SAP costs with the full price.
    The full price is in the item manager's price list. For each condition, find the price-list row with the same
    item, the same supplier and the same date, whose price rounds to SAP's: then use that price.
    Returns {"matched": n, "unmatched": [conditions without a price-list row]} and sets c["exact_price"]."""
    from decimal import ROUND_HALF_UP
    vendors = sap["vendors"]
    by_key = {}
    for item, sheet in company["price_lists"].items():
        for e in sheet["entries"]:
            code, _ = match_supplier(e["supplier"], vendors)
            if code and e["date"] and e["price"] is not None:
                by_key.setdefault((sheet["item"], code, e["date"]), []).append(e)
    matched, unmatched = 0, []
    for c in sap["conditions"]:
        options = [e for e in by_key.get((c["item"], c["vendor"], c["valid_from"]), [])
                   if e["price"].quantize(CENT, rounding=ROUND_HALF_UP) == c["price"]]
        if options:
            c["exact_price"], c["price_src"] = options[0]["price"], options[0]["src"]
            matched += 1
        else:
            c["exact_price"], c["price_src"] = c["price"], c["src"]
            unmatched.append(c)
    return {"matched": matched, "unmatched": unmatched}
