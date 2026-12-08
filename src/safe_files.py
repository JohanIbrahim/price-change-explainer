"""STEP 1: safe_files.py - open the legacy files safely, read only.

- only .csv / .xlsx / .xlsm / .xls types, and a size limit, so a wrong or huge file is refused with a clear message
- Excel is opened read only and formulas are never run: we read the value Excel saved, and note the formula
- a cell that starts with = + - @ is shown as text, so it cannot become a formula again when someone exports it
- every row keeps its file, sheet and row number, so each reason can be traced to its source
"""
import csv
import io
from pathlib import Path

MAX_BYTES = 25 * 1024 * 1024
ALLOWED = {".csv", ".txt", ".xlsx", ".xlsm"}
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


class FileProblem(Exception):
    """A file we refuse to read. The message is shown to the user."""


def check(path: Path) -> None:
    if path.suffix.lower() not in ALLOWED:
        raise FileProblem(f"{path.name}: file type {path.suffix or '(none)'} is not read (allowed: {sorted(ALLOWED)}).")
    if path.stat().st_size > MAX_BYTES:
        raise FileProblem(f"{path.name}: larger than {MAX_BYTES // 1024 // 1024} MB, not read.")
    if path.stat().st_size == 0:
        raise FileProblem(f"{path.name}: the file is empty.")


def read_text(path: Path) -> str:
    """CSV exports may be UTF-8 (with or without BOM) or Windows-1252. Try them in that order."""
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise FileProblem(f"{path.name}: unknown text encoding.")


def csv_rows(path: Path) -> list[dict]:
    """Every row as {"file", "sheet", "row", "cells"}; row numbers are the line numbers a user sees in Excel."""
    check(path)
    text = read_text(path)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = []
    for number, cells in enumerate(csv.reader(io.StringIO(text), dialect), start=1):
        rows.append({"file": path.name, "sheet": "", "row": number, "cells": [c.strip() for c in cells]})
    return rows


def excel_rows(path: Path) -> dict[str, list[dict]]:
    """{sheet name: rows}. Values come from the cached results; formulas are kept only as a note."""
    check(path)
    from openpyxl import load_workbook  # imported here so a CSV-only run does not need it

    try:
        values = load_workbook(path, read_only=True, data_only=True)
        formulas = load_workbook(path, read_only=True, data_only=False)
    except Exception as error:  # malformed or password-protected workbook
        raise FileProblem(f"{path.name}: cannot be opened as an Excel workbook ({type(error).__name__}).") from error
    sheets = {}
    for ws in values.worksheets:
        fws = formulas[ws.title]
        fills = {}  # row -> fill colours, e.g. yellow "no reply yet from supplier"
        for number, row in enumerate(ws.iter_rows(), start=1):
            colours = [c.fill.fgColor.rgb for c in row if getattr(c, "fill", None) is not None
                       and c.fill.fill_type == "solid" and isinstance(c.fill.fgColor.rgb, str)]
            if colours:
                fills[number] = colours
        rows = []
        for number, (cells, raw) in enumerate(zip(ws.iter_rows(values_only=True), fws.iter_rows(values_only=True)),
                                              start=1):
            note = [i for i, v in enumerate(raw) if isinstance(v, str) and v.startswith("=")]
            rows.append({"file": path.name, "sheet": ws.title, "row": number, "cells": list(cells),
                         "formula_columns": note, "fills": fills.get(number, [])})
        sheets[ws.title] = rows
    values.close()
    formulas.close()
    return sheets


def safe_cell(value) -> str:
    """Text for display or export: a leading = + - @ is escaped so a spreadsheet never runs it."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(FORMULA_START) else text


def source(row: dict) -> str:
    """'file > sheet > row 12' - the trace shown next to every reason."""
    parts = [row["file"]] + ([row["sheet"]] if row.get("sheet") else []) + [f"row {row['row']}"]
    return " > ".join(parts)
