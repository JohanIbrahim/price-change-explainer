# Architecture

![Architecture and data flow](docs/architecture.png)

The diagram is drawn from `docs/architecture.html` (`python scripts/render_diagram.py`).

One Python program reads the legacy files, re-costs each product in code, and shows a Streamlit page on this computer
only. There is no database and no server for other people: each user runs their own copy with their own key. If you
change a file layout, a port or a setting, update this file in the same pull request.

## What comes from the legacy system, and what is new

| From the legacy system (read only) | Used for |
| --- | --- |
| `SAP_EXPORT_COSTED_BOM.csv` (CS03, costing date 01.12.2026) | the cost **now**, line by line; the target our costing must reproduce |
| `SAP_EXPORT_BOM.csv` | the products and their components |
| `SAP_EXPORT_PRICE_CONDITIONS.csv` (ME13) | supplier prices with their validity dates |
| `SE16_MARA.txt`, `SE16_LFA1.txt`, `SE16_TCURR.txt` | item names, supplier names, exchange rates |
| `Old Product Bom/OldBOM_FY2025_*.xlsx` | the cost **last year**, line by line |
| `price_lists/PriceList_*.xlsx` | the supplier remarks (2026 = reasons, 2027 = outlook), with file, sheet and row |

The program never connects to the legacy database and never writes to any of these files. It opens them read only;
Excel formulas are never run (`src/safe_files.py`).

| New | Where |
| --- | --- |
| The costing rule rebuilt in code, checked against CS03 | `src/costing.py`, `docs/reconciliation.md` |
| Signed item contributions, suppliers, remarks, outlook, flags | `src/compare.py`, `src/reasons.py` |
| The AI answer and its checks, the answer without AI | `src/explain.py`, `prompts/explain_v3.md` |
| The page | `src/app.py`; its look in `src/ui/`, `assets/style.css` and `.streamlit/config.toml` |
| Settings, first-run window, launcher | `src/settings.py`, `src/launcher.py` |
| The AI run log | `logs/runs.jsonl` (source) or `%APPDATA%\PriceChangeExplainer\logs\runs.jsonl` (installed) |

## From the files to one answer

| Step | What happens | File |
| --- | --- | --- |
| 1 | Open each file read only, check its type and size, keep file › sheet › row on every row | `src/safe_files.py` |
| 2 | Read the SAP report lists (title lines, repeated headers, `;`, decimal comma) and the 4 price-list layouts into clean records; read every number as an exact decimal or flag it | `src/importer.py`, `src/money.py` |
| 3 | Re-cost each product: for each component, the simple average of the supplier prices valid on the costing date, each × the latest exchange rate on or before that date, rounded like SAP. The page shows whether it equals CS03 | `src/costing.py` |
| 4 | Compare each line now with last year's line: the signed contribution. The contributions add up exactly to the change in material cost | `src/compare.py` |
| 5 | For each changed item: the suppliers last year and now, how much is the supplier's own price and how much the exchange rate, the 2026 remarks as reasons, the 2027 quotes apart as outlook, and the flags | `src/reasons.py` |
| 6 | Read both folders once and keep the result in memory (re-read on the button or when a file changes) | `src/pipeline.py`, `src/app.py` |
| 7 | The user chooses a product: the page shows the cost, the check, the items and the flags (no AI) | `src/app.py` |
| 8 | The user presses **Explain with AI**: see the next section | `src/explain.py` |

## Where the AI is called, and how its answer is checked

The AI is called in one place only, `ask_ai()` in `src/explain.py`, when the user presses **Explain with AI**.

1. **Remark quality in code, before any call** (`reason_quality`): blank, vague, suspicious or ok.
2. **Minimal evidence** (`build_evidence`): only changed items; only their 2026 remarks of quality ok; for each, an id
   (E1, E2…), the item code and name, up or down, the supplier's company name and the remark text. No file paths, no
   people, no numbers the program did not calculate. The remarks are wrapped as untrusted data.
3. **The call:** the versioned prompt (`prompts/explain_v3.md`), the key from the settings, one time budget for the
   whole answer (`LLM_TIMEOUT`), up to 2 retries, a daily call cap (`LLM_MAX_CALLS_PER_DAY`). Every call is logged
   with tokens and time, never the key.
4. **Checks on the answer** (`validate`):
   - every cited id must exist and belong to that item;
   - every quote must be the supplier's exact words;
   - every number must be in the data;
   - anything that fails is removed and listed as "checked and corrected".
5. **Fallback** (`fallback`): when there is no key, the AI is slow or down, the cap is reached, or the answer explains
   nothing that survives the checks, the page shows the same answer shape built from keyword themes in code, with the
   remarks as written.

The numbers on the page never come from the AI.

## The two layouts

| | From source (developers) | Installed (users) |
| --- | --- | --- |
| How to get it | `git clone`, `pip install -r requirements-dev.txt` | `PriceChangeExplainer-Setup-<version>.exe` from the Releases page |
| What runs | `streamlit run src\app.py`, or `python src\launcher.py` | `PriceChangeExplainer.exe` (PyInstaller folder with Python inside), started by the Start menu shortcut |
| Where the code is | the clone | `%LOCALAPPDATA%\Programs\PriceChangeExplainer` |
| Settings | `.env` first, then `%APPDATA%\PriceChangeExplainer\settings.json` | `%APPDATA%\PriceChangeExplainer\settings.json`, written by the first-run window |
| AI run log | `logs\runs.jsonl` in the clone | `%APPDATA%\PriceChangeExplainer\logs\runs.jsonl` |
| Address | http://localhost:8501 | http://127.0.0.1:8501, or a free port when 8501 is busy |
| Built by | — | `installer/build.py` (PyInstaller) and `installer/pcx.iss` (Inno Setup); `.github/workflows/release.yml` on a tag |

Installed, the launcher has two parts: the small window (first-run window, then "running" window) and the page,
started as a second copy of the same exe (`--serve <port>`). Closing the window stops the page; if the launcher is
killed, the page notices and stops too (`watch_parent` in `src/launcher.py`).

## Protection points

| What | How |
| --- | --- |
| **Where the key lives** | In `.env` (developers) or `%APPDATA%\PriceChangeExplainer\settings.json` (users), read by `src/settings.py` only. It goes from Python straight to the AI service in a header. It is never put in the page, the log or the installer (`installer/build.py` checks); the page shows it masked (`****abcd`). The first-run window never shows a saved key again |
| **No setup web endpoint** | The key and folders are entered in a desktop window (`src/launcher.py`), not a web page, so nothing on the network can change them |
| **Who can open the page** | It listens on 127.0.0.1 only: other computers cannot reach it |
| **Supplier text cannot steer the AI** | Remarks go in as data with ids, marked untrusted in the prompt; suspicious remarks (text that reads like instructions to the AI, such as "ignore previous") are never sent; the answer is checked against the data; supplier text on the page is escaped so it cannot format or link anything |
| **The legacy files cannot be changed or run** | Read only; size and type limits; formulas never run; a cell starting with `= + - @` is shown as text |
| **Cost** | A daily call cap and one time budget per answer; the answer without AI is always there |
| **Where the settings file is read** | `src/settings.py` `load()`: environment first, then the settings file; the same names as `.env.example` |
