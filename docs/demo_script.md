# Demo script (video, up to 3 minutes)

The grading asks for:
- the prototype working from input to answer;
- **one hard case**;
- a video that plays inside the README.

Record at 1280×720, browser zoom 100 %. Use **screen recording only, no webcam**, and say what you do while you do
it. Keep it under 10 MB (GITHUB_GUIDE.md).

## Before you record (not filmed)

1. Install the program from the Setup `.exe` (or run `python src\launcher.py` from source).
2. Start the legacy system (`system_start.bat`) so the export files are fresh.
3. Have the AI key ready in a password manager. **Never show it on screen.** Paste it only while the key field is
   masked.
4. Close notifications and other windows.
5. Rehearse once and time it with a stopwatch: this gives the "after" minutes for the README's "Time saved".

## Script

| Time | Screen | Say |
| --- | --- | --- |
| 0:00–0:15 | README top: the diagram | "Scenario 1: nothing changes for the company. The program reads the SAP exports and the Excel price lists as they are, and answers: why did this product cost more? Numbers come from code; the AI only groups the supplier remarks." |
| 0:15–0:40 | Start menu → **Price Change Explainer**: the first-run window | Paste the key (masked), press **Test key**: "Key accepted." Choose the SAP exports folder and the company files folder; the window says what it found. **Save and start**. "The key stays on this computer; the browser never sees it." |
| 0:40–1:10 | The page, product **200002 RICE COOKER 1.0L** | "Last year 67.05, SAP now 71.87, up 7.2 %. The green line says our re-costing gives exactly SAP's CS03 cost." Open **Items and suppliers**: "each item's signed share; they add up exactly to 4.83." Point at one item: its suppliers then and now, own price versus exchange rate, and its 2026 remark with file, sheet and row. |
| 1:10–1:50 | **Answer** tab: press **Explain with AI** | Wait about 20 s. "The AI groups the remarks into themes: raw material, labour, duty." Click one cited source: "every quote is the supplier's exact words, checked in code." Point at a doubt: "a vague remark is shown as a doubt, not a reason." |
| 1:50–2:20 | **Hard case:** item **100012 COPPER HEATING COIL** | "This item went *down*, and every 2026 remark is blank. So the answer says *unexplained* instead of guessing. That is the honest answer, and the item manager knows whom to ask." |
| 2:20–2:40 | **Data quality** tab: item **100018 AIR FRYER BASKET** | "SAP and the price list disagree on one supplier's price. The program uses SAP's price for the cost, and shows the disagreement instead of hiding it." |
| 2:40–2:55 | **2027 outlook** tab | "2027 quotes are what will change next. They are never used to explain today's cost." |
| 2:55–3:00 | Close the small window | "Closing the window stops the page. Nothing in SAP or the Excel files was changed." End. |

## Fallback if the AI is slow on the day

Press **Explain with AI** anyway. After the time budget (30 s) the page shows "AI not available: showing remarks as
written". Say: "The AI is slow today, so the program shows the remarks as written; the numbers and sources are the
same." This is also a hard case worth showing.

## After recording

1. Watch it once: no key, password, e-mail or private path on screen.
2. Compress to under 10 MB and drag it into the README on GitHub (GITHUB_GUIDE.md), under "Demo video".

## How the video in `demo_videos/` was made

The recorded video follows this script. It was recorded by a browser script on the installed program, with the real
legacy files (Scenario 1) or the sample data (Scenario 2) and the real AI key: the pointer moves to each button, the
inputs are typed letter by letter, and subtitles say what happens. In the live demo you do the same steps yourself.
