# Price Change Explainer

Procurement asks: "why does this product cost more than last year?" This program reads the SAP export files and the
company's Excel files as they are. It shows which items went up or down and by how much. For each change it shows
the supplier's own 2026 remark, with the file, sheet and row it came from. An AI groups those remarks into a short
answer in plain words, and the program checks that answer against the data.

**SHRDC Capstone 1, Scenario 1.**
- **Stack:** Python 3.14, Streamlit, openpyxl.
- **Licence:** MIT.

## Which scenario fits you?
This is **Scenario 1**: the company does not change how it works. Suppliers keep emailing prices and the item
manager keeps the Excel price lists, and this tool finds the reasons behind a price change.
If your company is **ready to adopt a new supplier price submission system**, go to
[Price change explainer extended](https://github.com/JohanIbrahim/price-change-explainer-extended) (Scenario 2).


## Demo video

https://github.com/user-attachments/assets/84946492-5b1e-4525-82cb-98f7348a217a

![Architecture and data flow](docs/architecture.png)

## The problem

**Who is affected:**
- **Procurement** is asked "why did this product cost more than last year?"
- **Item managers** receive supplier price changes by e-mail and keep them in Excel price lists, one workbook per
  item, with a remark per price row.

**What is slow today:**
- The answer needs SAP's costed BOM (CS03), last year's BOM workbook and up to 20 supplier price lists, compared
  item by item, by hand: about an hour per product (see "Time saved").
- The remarks are scattered over many workbooks and layouts, and many are blank or vague ("adjustment").
- The 2027 quotes sit in the same lists and are easy to mistake for this year's reasons.

**What "fast" means here:**
- The cost comparison is on screen in under a second once the files are read.
- The reasons, each traced to file, sheet and row, come in under 30 seconds.
- Nothing changes in SAP or the Excel files: the program only reads them.

## Install and use (Windows)

1. **Download** `PriceChangeExplainer-Setup-<version>.exe` from the
   [Releases page](https://github.com/JohanIbrahim/price-change-explainer/releases).
   **PENDING: the first Release is created when the `v1.0.0` tag is pushed.**
2. **Run it** and follow the screens. Windows may say "Windows protected your PC", because the installer is not
   code-signed: click **More info**, then **Run anyway**. It installs for your Windows user only; no administrator
   rights are needed.
3. **Open** **Price Change Explainer** from the Start menu or the desktop.
4. **First time only**, a small window asks for your settings:

   ![First-run window](docs/images/first-run-window.jpg)

   (In this test screenshot the service address points to a local stand-in; yours stays `https://api.openai.com/v1`.)

   1. Paste your AI service key and press **Test key**. A wrong key is refused, and **Save and start** stays grey
      until a key is accepted.
   2. Choose the folder with the SAP export files and the folder with the company's Excel files (the window says
      what it found in each), or press **Use sample data**.
   3. Press **Save and start**.
5. **Use it:** the page opens in your browser. A small window says where it runs; **keep it open, closing it stops
   the page.** Choose a product on the left. Read the cost change and the items, then press **Explain with AI**.

**Your AI key and its cost.**
- The key is yours, and the AI service charges your account: about **US$0.0017 per question** with gpt-6-luna
  (`submission/cost_estimate.md`).
- A daily cap (200 questions by default) stops surprises.
- Without a key, or when the AI is slow or down, you still get the full comparison and the remarks as written: the
  answer without AI.
- To change the key or the folders later, press **Settings (key and folders)** in the small window.

**Where your data lives:** `%APPDATA%\PriceChangeExplainer`.
- `settings.json` holds the AI key and the two folders.
- `logs\runs.jsonl` is the AI run log (what was asked, tokens, time; never the key). `logs\page.log` has the page's
  messages.
- The program has no database. The legacy files are only read, never changed.

**Uninstall:** Windows Settings, then Apps, then Price Change Explainer. It asks **"Also remove my data?"**; the
default is **No**, so a later reinstall keeps your settings.

### Try it with the sample data

The sample has 3 fictional products, cut from the course's legacy data by `sample_data/make_sample.py`:

| Product | Last year (FY2025) | SAP now (CS03, 01.12.2026) | Change |
| --- | --- | --- | --- |
| 200005 BLENDER 1.5L | 59.2945 | 62.8377 | +3.5432 (+5.98 %) |
| 200008 HAIR DRYER 1800W | 58.2076 | 61.6115 | +3.4039 (+5.85 %) |
| 200012 SLOW COOKER 3.5L | 66.2678 | 71.3584 | +5.0906 (+7.68 %) |

**First question to ask:** "Why does the SLOW COOKER 3.5L (200012) cost 7.68 % more than last year?" Choose 200012,
read the **Items and suppliers** tab, then press **Explain with AI** on the **Answer** tab.

### What the page shows

![The page with the sample data](docs/images/page.png)

The look follows SAP Fiori Horizon colours (blue actions, white cards on a light grey page), so it feels familiar
next to SAP GUI and Fiori apps. It uses no SAP fonts, logos or other SAP material.

| Part | Shows |
| --- | --- |
| Header bar | The program name, a tag saying **Sample data** or **Company data**, and the user area (no sign-in in this version) |
| Sidebar | The product list, then two panels: **Data source** (which folders, when they were read, the **Re-read the files** button) and **AI** (model, last 4 characters of the key) |
| Top of the page | Material cost last year and now, the change, items up and down, and a check that our re-costing gives exactly SAP's CS03 cost |
| **Answer** | The AI's short answer per theme, every claim linked to its remark (file, sheet, row). Doubts and corrections are shown, not hidden |
| **Items and suppliers** | A bar chart of where the change comes from (red = cost up, blue = cost down, biggest first; point at a bar for the numbers), then each item's signed contribution to the change (they add up exactly), its suppliers last year and now, how much is the supplier's own price and how much the exchange rate, and the 2026 remarks |
| **2027 outlook** | The 2027 quotes: what is likely to change next. They are never used to explain today's cost |
| **Data quality** | Flags: blank or vague remarks, a remark that contradicts the price move, SAP and price list disagree, a price or supplier missing in SAP, "no reply yet", unreadable cells |
| Status bar (bottom) | Version, which data and when the files were read, the AI model (or "no key"), and how fast the page was built |

### Troubleshooting

| Problem | What to do |
| --- | --- |
| The page does not open | The small window shows the address (`http://127.0.0.1:<port>`); press **Open in browser**, or type it in |
| "Port in use" | Nothing to do: the program picks a free port when 8501 is busy |
| "The AI service rejected this key" | Check the key at your provider (copied in full, not revoked, credit left). Press **Settings (key and folders)** and test a new key |
| "AI not available: showing remarks as written" | The AI was slow, down, over the daily cap, or its answer failed the checks. The numbers and remarks shown are still correct |
| A folder is not accepted | Choose the folder that directly holds `SAP_EXPORT_BOM.csv` and the other export files, and the folder that holds `price_lists` and `Old Product Bom` |
| "Does not reproduce CS03" | The files changed or a price is unreadable. Trust SAP's number, and see the **Data quality** tab |

## What is built, what is simulated, what is only designed

| | |
| --- | --- |
| **Built and tested** | The importer for every real file layout (SAP report lists, SE16 tables, old BOM workbooks, 4 price-list layouts); the costing rule, which reproduces CS03 exactly for all 12 real products; signed contributions that add up exactly; the reasons with file, sheet and row; the 2027 outlook kept apart; the flags; the AI answer with its checks and the answer without AI; the first-run window; the launcher; the installer. 26 automated tests. |
| **Simulated** | Nothing: the program works on the real exports and Excel files. |
| **Only designed** | Reading SAP directly instead of its export files. Sharing one installation between several people (each person installs it with their own key today). |

## Assumptions

- **Costing:** the SAP cost of an item is the simple average of all its supplier prices valid on the costing date,
  each converted with the latest exchange rate on or before that date, then rounded like SAP (unit 5 decimals, line
  4). This rule was found in the data and checked line by line against CS03 (`docs/reconciliation.md`).
- **Last year** is the FY2025 old BOM workbook of the product; **now** is SAP's CS03 export (costing date
  01.12.2026).
- **Reasons:** 2026 remarks in the price lists (between the two costing dates) explain this year's changes. 2027 quotes
  are forward-looking and are shown apart.
- The files are read as exported: no one cleans or edits them by hand first.

## Risks, and when not to trust the answer

- **The numbers are code, not AI.** If the CS03 check fails for a product (the page says so), use SAP's numbers.
- **The AI only groups remarks that someone wrote.** "Unexplained" means no usable remark exists, not that there is
  no reason. A remark is the supplier's claim, not a fact.
- **Don't trust an answer without a check when:**
  - it rests on a vague remark (shown as a doubt);
  - the item has a data-quality flag (for example, SAP and the price list disagree);
  - the remark contradicts the price move ("price reduced" on an increase).

  Open the cited file, sheet and row before passing the answer on.
- **Prompt injection:** supplier text is sent as data, marked untrusted; suspicious text is never sent; every cited
  remark, quote and number is checked against the files. A determined writer could bias the wording, but not the
  numbers or the sources.

## When the AI fails, and how many users it serves

- **AI slow or down:** after one time budget (30 s) for the whole answer, or at once when there is no key or the daily
  cap is reached, the page shows the comparison and the remarks as written. Nothing else waits on the AI.
- **How many users:** each person runs their own copy on their own PC, with the page open to that PC only, so one
  copy serves one user. Measured: the first read of all files takes 2.6 s, then each product shows in 33–48 ms; an
  AI answer takes 18 s (median). One person can ask about 200 AI questions a day (the default cap, about US$0.34).
  A team of 10 buyers is 10 installs, each with its own cap. For a shared server with sign-in, see Scenario 2.

## Time saved

One question: "why did product 200012 cost 7.68 % more than last year?" The product has 20 items; 18 changed price.

| Step | Before (minutes, estimated) | After (minutes) |
| --- | --- | --- |
| Find the product's CS03 costing and last year's BOM workbook | 5 | 0.1 (type the product into the list; the page shows it in 0.2–1.0 s, **measured**) |
| Line up 20 items, work out each change and its share | 15 | 0 (on screen with the product) |
| For each of the 18 changed items, open the supplier's price list and find the 2026 remark (about 1.5 min each) | 27 | 0.4 (press **Explain with AI**: 19–26 s in 6 runs on the installed copy, **measured**) |
| Check which price and exchange rate applied on the date | 10 | 0 (shown with each supplier) |
| Read the answer, check the doubts, write the reply | 10 | 5 (**estimate**: reading and writing are a person's time) |
| **Per question** | **67** | **about 5.5** |

**Saving per question: about 61.5 minutes, 92 %** (`(67 − 5.5) / 67`).

**How it was measured (2026-12-08):** the installed program, real legacy files, real AI key, driven by a browser script
that clicks and types like a user and logs the time of each step. Six real questions (products 200001, 200003,
200009, and 200002 three times): the product showed in 0.2–1.0 s after the first read of all files (7.7 s, once per
start), and the AI answered in 19.0, 25.4, 22.7, 20.9, 25.2 and 26.3 s.

**Not measured:** the "before" minutes are my estimate of the manual steps, and "read, check and reply" after is an
estimate too. A stopwatch rehearsal by a real buyer would make both firmer.

**Assumptions:**
- one product of about 20 items, as in the data;
- one person who knows where the files are.

## Data protection

- **What goes to the AI service:** item codes and names, numbers, supplier company names and the remark text. Never file
  paths, people's names, e-mails or the key.
- **What is kept:** the settings and the run log on this computer only. The run log keeps the question and answer
  for checking; delete `%APPDATA%\PriceChangeExplainer\logs` to remove it.

## Improvement plan

**The main weakness is not the code, it is the remarks.** The tool can only explain a price change that a supplier
wrote a reason for. About a third of the 2026 remarks are blank or vague ("adjustment", "-"), so for those items the
best the tool can say is "unexplained". A better AI model would not fix this, because the information is not in the
files. So the first thing I would change is the way reasons are captured, not the program.

**What I would do, in this order** (effort is my estimate for one developer):

| # | Change | Why | Effort | Cost | Who has to change |
| --- | --- | --- | --- | --- | --- |
| 1 | **A simple rule for supplier remarks:** every price change must say what changed (material, labour, duty, freight or exchange rate) and by how much | It fixes the biggest weakness at the source, costs nothing, and the tool picks up the better remarks with no change to the code | 1 day (write the rule, one e-mail to suppliers) | none | item managers ask for it; suppliers write it |
| 2 | **Export the answer** to Excel or PDF, with its sources | Today the buyer copies the answer into a reply by hand | 2–3 days | none | nobody |
| 3 | **Remember past answers** per product and date | The same question then costs no AI money and no 20–25 s wait | 2 days | saves about US$0.0017 per repeat | nobody |
| 4 | **Read the SAP export on a schedule** (for example every night) instead of only when someone opens the page | The files are always up to date when a buyer asks | 3 days, plus IT time for the export job | none | IT sets up the scheduled SAP export |
| 5 | **Move to Scenario 2** when suppliers are ready to submit prices on a web page | There a reason is required before a price can be approved, so the remark problem is solved by design | see the Scenario 2 repository | hosting about US$10–20 a month | suppliers, item managers, IT |

**Why this order:** step 1 is the cheapest and helps the most, and it needs no programming. Steps 2–4 make the tool
nicer to use but do not change the quality of the answer. Step 5 is the real long-term fix, but it asks suppliers to
change how they work, so it should come after the simple rule has shown whether suppliers are willing to write better
reasons.

**Risks:**
- Suppliers may ignore the remark rule. The tool still works: blank and vague remarks are shown as "unexplained", so the
  item managers can see which suppliers to remind.
- A supplier sends a new Excel layout. The importer flags that file on the page, and the fix is a few lines in
  `src/importer.py`.
- The AI model or its price changes. The model is a setting, the evaluation (`eval/run_eval.py`) shows whether a new
  model is as good, and the answer without AI always works.

## Evidence

| What | Where |
| --- | --- |
| Reconciliation with CS03 (exact decimals) | `docs/reconciliation.md` |
| Evaluation (two models, unseen products) | `submission/evaluation.md` |
| Cost estimate | `submission/cost_estimate.md` |
| AI run log, without keys or personal data | `logs/runs.jsonl` |
| Installer test | `docs/installer_test.md` |
| Demo script | `docs/demo_script.md` |
| Progress checklist | `PROGRESS.md` |

For developers: `DEVELOPING.md`. How it fits together: `ARCHITECTURE.md`.
