"""Cut the small sample out of the full legacy folders, by script (SUBMISSION.md 3.6). Nothing is edited by hand.

Usage: python sample_data/make_sample.py <full exports folder> <full company_files folder>
Keeps 3 products (eval/split.json "sample_data", never the unseen evaluation products) and only the lines, items,
suppliers, price lists and old BOM sheets they use. Lines are copied byte for byte, so the layout is unchanged.
The data is the course's fictional legacy data: no real companies or people.
"""
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPLIT = json.loads((HERE.parent / "eval" / "split.json").read_text())
PRODUCTS = SPLIT["sample_data"]
assert not set(PRODUCTS) & set(SPLIT["holdout_unseen"]), "the sample must not contain evaluation products"


def numbers(line: str) -> set[str]:
    """The short codes (100015, 200002) in one line."""
    return {code.lstrip("0") for code in re.findall(r"\b0*(\d{6})\b", line)}


def cut_list(source: Path, target: Path, keep) -> None:
    """Copy title, page and column lines; copy a data line only when keep(line) says so."""
    lines = source.read_text(encoding="utf-8-sig").splitlines(keepends=True)
    out = [line for line in lines if not (line[:1].isdigit() or line.startswith("*")) or keep(line)]
    target.write_text("".join(out), encoding="utf-8")


def main(exports: Path, company: Path) -> None:
    out_exports, out_company = HERE / "exports", HERE / "company_files"
    for folder in (out_exports, out_company):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    bom_lines = [line for line in (exports / "SAP_EXPORT_BOM.csv").read_text(encoding="utf-8-sig").splitlines()
                 if line[:1].isdigit() and numbers(line.split(";")[0]) & set(PRODUCTS)]
    items = {line.split(";")[3].strip().lstrip("0") for line in bom_lines}
    for name in ("SAP_EXPORT_BOM.csv", "SAP_EXPORT_COSTED_BOM.csv"):
        cut_list(exports / name, out_exports / name, lambda line: bool(numbers(line) & set(PRODUCTS)))
    vendors = set()

    def keep_condition(line: str) -> bool:
        cells = line.split(";")
        if line.startswith("*"):
            return False  # per-vendor count lines would no longer be true
        if cells[2].strip().lstrip("0") in items:
            vendors.add(cells[0].strip().lstrip("0"))
            return True
        return False

    cut_list(exports / "SAP_EXPORT_PRICE_CONDITIONS.csv", out_exports / "SAP_EXPORT_PRICE_CONDITIONS.csv",
             keep_condition)
    for name, key in (("SE16_MARA.txt", items | set(PRODUCTS)), ("SE16_LFA1.txt", vendors), ("SE16_TCURR.txt", None)):
        lines = (exports / name).read_text(encoding="utf-8-sig").splitlines(keepends=True)
        start = next(i for i, line in enumerate(lines) if "\t" in line)
        body = [line for line in lines[start + 1:] if key is None or line.split("\t")[0].lstrip("0") in key]
        head = [re.sub(r"\d+\s*$", f"{len(body)}\n", line) if "entries selected" in line else line
                for line in lines[:start + 1]]
        (out_exports / name).write_text("".join(head + body), encoding="utf-8")
    (out_company / "Old Product Bom").mkdir()
    (out_company / "price_lists").mkdir()
    for f in (company / "Old Product Bom").glob("*.xls*"):
        if any(f"_{p}_" in f.name for p in PRODUCTS):
            shutil.copy2(f, out_company / "Old Product Bom" / f.name)
    for f in (company / "price_lists").glob("*.xls*"):
        if re.search(r"_(\d{6})_", f.name)[1] in items:
            shutil.copy2(f, out_company / "price_lists" / f.name)
    print(f"sample: products {PRODUCTS}, {len(items)} items, {len(vendors)} vendors")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
