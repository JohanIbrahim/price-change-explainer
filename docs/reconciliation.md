# Reconciliation: how SAP costs a BOM, and one product checked end to end

Run on 2026-12-08 against the files the legacy system wrote on that date (run date in the files: 01.12.2026).
Reproduce with: `python scripts/reconcile.py <exports folder> <company_files folder>`.

## 1. Evaluation products reserved first
Before any file was opened, 3 of the 12 products were picked at random (`random.Random(20261208)`) and kept
unseen: **200001, 200003, 200009** (`eval/split.json`). They are skipped by every development script and are only
used by the final evaluation. Sample data uses 200005, 200008, 200012; development used the other six.

## 2. The files as they really are
| File | Layout found | How it is read (`src/importer.py`) |
| --- | --- | --- |
| `SAP_EXPORT_BOM.csv`, `SAP_EXPORT_COSTED_BOM.csv`, `SAP_EXPORT_PRICE_CONDITIONS.csv` | SAP report lists: title block and column titles repeated on every page, dashed lines, `*` total lines, `;` separator, decimal comma (`1,000` = 1), dot thousands (`1.000` = 1000), trailing minus (`2,25-`), 18-digit zero-padded numbers, padded text | `sap_list()` keeps only lines that start with a number or `*`, under the last column-title line seen |
| `SE16_MARA.txt`, `SE16_LFA1.txt`, `SE16_TCURR.txt` | title block, then tab-separated table | `se16()` |
| `SE16_TCURR.txt` dates | SAP inverted date: `GDATU = 99999999 - YYYYMMDD` (`79738998` = 2026-10-01) | `tcurr_date()` |
| `Old Product Bom/*.xlsx` (12) | sheets `Costing FY2025`, `FX Rates`, `Summary`; one line per component, then one row per supplier price; merged cells; category sub-totals; labour 8% and overhead 12% below the material total | `old_bom()` finds the `Item / Part No` title row and reads by position under it |
| `price_lists/*.xlsx` (49) | **4 different column layouts**, sheet names `PRICE LIST`, `prices`, `Sheet1`, `Price History`; some sorted newest first; one layout names the supplier only on the first row of a group; yellow fill = "no reply yet from supplier" | `price_list()` maps each column by its title (`COLUMNS`), carries the supplier name down, reads the fill colour |

No workbook contains formulas (cached values and formula cells are the same); formulas would never be run.

## 3. The costing rule (verified)
Written on the old BOM sheets and confirmed against CS03:

1. For each component, take **every** supplier price condition valid on the costing date (`Valid from ≤ date ≤ Valid to`).
2. Use the **full-precision** price. The conditions export prints the net price rounded to 2 decimals
   (`0,69 USD`), but SAP costs with the price in the item manager's list (`0.6852`). `precise_prices()` takes
   the price-list row with the same item, supplier and date whose price rounds to SAP's printed price.
3. Price for one unit in MYR = price ÷ Per (1, 100 or 1000) × exchange rate. The rate is the latest TCURR rate
   that starts on or before the costing date (01.10.2026 for 01.12.2026; the FY2025 sheets used 01.10.2025).
4. Unit cost = simple average over the suppliers, shown with 5 decimals.
5. Line value = qty × unit cost, 4 decimals. Material cost = sum of the line values.
6. **Rounding:** SAP rounds binary floating-point numbers, so an exact tie such as 0.93595 is stored as
   0.935949999… and rounds *down*. `costing.legacy_round()` copies this only to reproduce SAP's printed numbers.
   All differences and contributions are then computed on those numbers as exact decimals.

Result: **all 9 non-holdout products reproduce CS03 to the last decimal, every line, and the same rule rebuilds each
FY2025 old BOM sheet exactly** (0 line differences). Rules tried and rejected on the way, with the evidence, are in section 6.

## 4. One product end to end: 200002 RICE COOKER 1.0L
Material cost FY2025 (old sheet, `Costing FY2025 > row 71`) **67.0459 MYR** → current CS03 (`SAP_EXPORT_COSTED_BOM.csv`)
**71.8726 MYR**: **+4.8267 MYR (+7.20 %)**. The 16 contributions below add up to exactly +4.8267.

| Item | Description | Qty | Unit cost FY2025 → now | Value FY2025 → now | Contribution |
| --- | --- | --- | --- | --- | --- |
| 100018 | AIR FRYER BASKET | 1 | 9.6545 → 10.91120 | 9.6545 → 10.9112 | +1.2567 |
| 100009 | INNER POT STAINLESS 304 | 1 | 11.9928 → 13.02820 | 11.9928 → 13.0282 | +1.0354 |
| 100017 | HEATING ELEMENT MICA | 1 | 5.598 → 6.54280 | 5.598 → 6.5428 | +0.9448 |
| 100010 | ALUMINIUM DIECAST BASE | 1 | 6.93775 → 7.81100 | 6.9378 → 7.8110 | +0.8732 |
| 100013 | ALUMINIUM HEAT PLATE | 1 | 4.536 → 5.26440 | 4.536 → 5.2644 | +0.7284 |
| 100012 | COPPER HEATING COIL 1500W | 1 | 9.17733 → 8.57547 | 9.1773 → 8.5755 | −0.6018 |
| 100004 | PC TRANSPARENT LID | 1 | 3.35784 → 3.63076 | 3.3578 → 3.6308 | +0.2730 |
| 100014 | NON-STICK COATED PAN | 1 | 8.37333 → 8.61133 | 8.3733 → 8.6113 | +0.2380 |
| 100030 | POWER CORD 3-PIN 1.5M | 1 | 3.49475 → 3.28042 | 3.4947 → 3.2804 | −0.2143 |
| 100005 | SILICONE SEAL RING | 1 | 0.60211 → 0.70012 | 0.6021 → 0.7001 | +0.0980 |
| 100015 | BRASS TERMINAL | 2 | 0.45796 → 0.49329 | 0.9159 → 0.9866 | +0.0707 |
| 100048 | THERMAL PASTE | 3 g | 0.11831 → 0.13589 | 0.3549 → 0.4077 | +0.0528 |
| 100022 | THERMAL FUSE 192C | 1 | 0.75305 → 0.78838 | 0.753 → 0.7884 | +0.0354 |
| 100028 | NTC TEMPERATURE SENSOR | 1 | 0.71881 → 0.73993 | 0.7188 → 0.7399 | +0.0211 |
| 100049 | CERAMIC INSULATOR | 1 | 0.42764 → 0.43634 | 0.4276 → 0.4363 | +0.0087 |
| 100047 | COMPRESSION SPRING | 1 | 0.15144 → 0.15801 | 0.1514 → 0.1580 | +0.0066 |

Worked line, 100015 BRASS TERMINAL on 01.12.2026: Bintang 53.64 MYR/100 = 0.5364; Harmoni 47.46 MYR/100 = 0.4746;
Taipei 11.16 USD/100 × 4.28 = 0.477648; Seoul 11.32 USD/100 × 4.28 = 0.484496; average 0.493286 → **0.49329**;
× 2 = 0.98658 → **0.9866** (CS03 shows 0,49329 and 0,9866).

The comparison is material cost to material cost. The old sheet also shows labour (8 %) and overhead (12 %) on top
(total product cost 80.4551); the CS03 export has material cost only, so those are not compared.

## 5. Matching rules
| What | Rule | Why |
| --- | --- | --- |
| Item | by part number only (`100015` = `000000000000100015`) | names differ between files ("ALU HEAT PLATE", "NON-STICK CTD PAN", "Brass Terminal") |
| Product | number in the old BOM file name, checked against cell C2 | flagged if they differ |
| Supplier | text → SAP vendor (LFA1): upper case, company suffixes (SDN BHD, CO LTD, GMBH, INC, JSC) and punctuation removed, then equal (exact) or a unique start-of-name match ("Taipei Thermal" → TAIPEI THERMAL CONTROLS CO LTD) | the lists write the same supplier several ways; an ambiguous or unknown name is **flagged, never guessed** |
| Price-list date | real dates, `01-Jan-24`, `01/10/2025` (read day first), `18-Nov-26` | day-first was confirmed by SAP condition dates (01.10.2025) |
| Price-list row ↔ SAP condition | same item, supplier and date, and the list price rounds (2 decimals) to SAP's price | gives SAP's full-precision price |

## 6. Rules tried and rejected
| Attempt | Result | Lesson |
| --- | --- | --- |
| Prices from the conditions export as printed | 143 line differences over 9 products | the export rounds to 2 decimals |
| Line value from the unrounded average | 26 differences (e.g. 0.01197 × 14 = 0.16758 → SAP 0.1676) | SAP multiplies the rounded unit cost |
| Exact half-up rounding | 16 differences, all exact ties (0.93595 → SAP 0.9359) | SAP rounds binary floating point |

## 7. Unresolved discrepancies (shown to the user, never hidden)
| Where | SAP says | Price list says | Treatment |
| --- | --- | --- | --- |
| 100018 AIR FRYER BASKET, DONGGUAN HENGTAI, valid from 01.09.2026 (`SAP_EXPORT_PRICE_CONDITIONS.csv`; `PriceList_100018… > row 25`) | 2,46 USD | 2.64 USD | looks like swapped digits. CS03 uses 2.46, so the current cost does too; flagged as a **conflict** next to the item |
| 100040 POLYBAG LDPE, UTAMA, from 01.01.2026 (`PriceList_100040… > row 14`) | 82,14 MYR / 1000 | 82.41 | same; flagged |
| 100040 POLYBAG LDPE, UTAMA, 01.07.2026 (`row 16`, 87.12) | no condition | price change recorded | **price in the list but not in SAP**: flagged; SAP's cost does not include it |
| 100040, "Munich Sensortechnik" 2027 quote (`row 17`) | no such vendor in LFA1 | new vendor, "sample approved?" | **unknown supplier**: flagged, not dropped, not used for 2026 |
| 100018 AIR FRYER BASKET inside a rice cooker BOM (200002) | in the BOM | — | unusual but consistent in both years; shown as is |

Other data-quality counts over all 49 price lists: 704 price rows, 181 blank remarks, 5 prices that are not a number,
27 non-numeric "Per" values ("pc"), 5 rows marked yellow "no reply yet", spelling mistakes in remarks, Malay and English
mixed ("gaji min naik"), and remarks that do not fit the item (a brass terminal "Aluminium price increase").

## 8. All 12 products, after the code was frozen

On 2026-12-08, after the evaluation, `python scripts/reconcile.py <exports> <company_files> --all` was run once with the
unseen products included. **All 12 products reproduce CS03 and their FY2025 sheet to the last decimal, 0 line
differences, 0 problems** (200001 61.6005, 200003 50.7320, 200009 47.5909 among them). The costing code was not
changed after this run.
