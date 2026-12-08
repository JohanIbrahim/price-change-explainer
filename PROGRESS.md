# Progress checklist (Scenario 1)

Status key: [x] done and verified · [~] built, not yet verified on real data · [ ] not started · PENDING = needs Johan

## Data
Legacy system started 2026-12-08 (docker compose up); 6 SAP exports, 12 old BOMs, 49 price lists.

## Done
- [x] Repo scaffold: .gitignore (SUBMISSION.md §2 list), .env.example, LICENSE (MIT), requirements, pyproject
- [x] `src/settings.py` one loader: environment, then %APPDATA%\PriceChangeExplainer\settings.json
- [x] `src/money.py` exact decimals; `src/safe_files.py` type/size limits, formulas never run, CSV escaping
- [x] `src/explain.py` + `prompts/explain_v1.md`: reason quality in code, minimal evidence, validated citations,
      number check, deterministic fallback, daily call cap, retries, redacted run log
- [x] `src/launcher.py` first-run window (masked key, Test key gates Save, folder check in plain words,
      Use sample data), page on 127.0.0.1 + free port, closing the window stops it. No setup web endpoint.
- [x] Window clicked through on the installed copy 2026-12-08 (`docs/installer_test.md`)
- [x] 10 tests pass with a stand-in model (`pytest`), ruff clean, 2026-12-08

## Next (needs data)
- [x] Unseen evaluation products reserved first at random: 200001, 200003, 200009 (`eval/split.json`)
- [x] `src/importer.py` reads all real layouts (SAP lists, SE16, old BOM, 4 price-list layouts)
- [x] `src/costing.py` reproduces CS03 for all 9 non-holdout products and every FY2025 old BOM sheet: 0 line
      differences (`scripts/reconcile.py`, `docs/reconciliation.md`)
- [x] `src/compare.py` contributions add up exactly to the material-cost change for all 9 products
- [x] `src/reasons.py`: suppliers old vs now, split into own-price and exchange-rate effect (code), 2026 remarks
      with file > sheet > row, 2027 quotes only in the outlook; flags: blank, vague, contradicts the price move,
      SAP vs list conflict, list price not in SAP, supplier not in SAP, no reply yet, unreadable cells
- [x] `prompts/explain_v2.md` (adds "doubts"); AI calls share ONE time budget (LLM_TIMEOUT) then fall back
- [x] `src/app.py` Streamlit page: KPI row, "reproduces CS03" check, answer per item, items/suppliers,
      2027 outlook, data quality; supplier text escaped; `?product=` link. Checked in the browser 2026-12-08
- [x] `sample_data/make_sample.py` cut 200005/200008/200012 (42 items, 18 vendors); sample reproduces CS03
- [x] 26 tests pass (incl. injected-instruction remark on a temp copy, file limits, formula escape)
- [x] Real AI answer verified 2026-12-08 on development product 200002 with hosted gpt-6-luna (explain_v2):
      status ok, 19.3 s, 2,553 tokens in / 3,130 out, 0 validation problems, no key in the log.
      The model refuses temperature 0, so the call drops it and retries once (tested). Earlier local
      llama3.1:8b timed out and the fallback answered as designed
- [x] Two-model evaluation 2026-12-08 (`submission/evaluation.md`): 12 hand-written questions on unseen
      200001/200003/200009, gpt-6-luna vs gpt-4.1-mini. First run (v2): 8/12 and 12/12; after prompt explain_v3 and
      two code guards (tried on development products first): 12/12 both, 0 made-up reasons after manual check.
      Evaluation found a real checker bug (numbers in item names like "WASHER 4MM" dropped): fixed and tested
- [x] Cost (`submission/cost_estimate.md`): gpt-6-luna $0.0017 per question, about $0.34 for 200 questions a month;
      matches the run log exactly; OpenAI prices read 2026-12-08. Default model now gpt-6-luna, LLM_TIMEOUT 30
- [x] Run log `logs/runs.jsonl` scanned: no key, email, name or local path (21 records)
- [x] Measured: full load 2.6 s once (cached), each product 33-48 ms
- [x] All 12 products (unseen ones included) reproduce CS03 and FY2025 after the code was frozen, 0 line diffs
- [x] Installer: `installer/build.py` (PyInstaller, 225 MB folder, checks for keys/.env/extra data) + `installer/pcx.iss`
      (Inno Setup, 67 MB Setup .exe) + `.github/workflows/release.yml` (tests, build, attach on a `v*` tag)
- [x] Installed-copy test 2026-12-08 (`docs/installer_test.md`): silent install, first-run window (wrong key rejected,
      right key accepted, sample data), page reproduces CS03, AI fallback, launcher kill stops the page, uninstall
      keeps data by default. Two fixes made: parent-watch in the page; SuppressibleMsgBox in both installers
- [x] README, DEVELOPING, ARCHITECTURE, `docs/architecture.png` (from `docs/architecture.html`), demo script
- [x] `.env.example` with empty values (both repos); 26 tests and ruff pass; 101 files to commit, 1 MB, no key,
      `.env`, e-mail or local path

- [x] 2026-12-08 installed copy with the real key and real data: 6 real AI answers (19-26 s), Test key accepts the
      real key and rejects a wrong one (`docs/installer_test.md`). Sidebar now shows only the last two folder names
- [x] Time saved filled in: about 67 -> 5.5 minutes per question (92 %); machine steps measured, reading and reply
      estimated (README)
- [x] Improvement plan written (README); edit it into your own words before submitting
- [x] Demo video recorded: `..\demo_videos\scenario1_demo.webm`, 2:40, 2.7 MB (re-recorded with the SAP look), subtitles, typing, real AI answer,
      hard case (blank remarks -> unexplained)
- [x] 2026-12-08 SAP Fiori Horizon-like look: theme in `.streamlit/config.toml`, `assets/style.css`, header bar and
      status bar (`src/ui/`). Checked in the browser at 1440, 1280 and 1024 px and on a phone width; keyboard focus
      visible. 30 tests and ruff pass. New README screenshot `docs/images/page.png` (sample data, placeholder key)

## Pending (needs Johan)
- [x] GitHub user name JohanIbrahim filled in (READMEs, DEVELOPING, `johan_ibrahim_capstone1.txt`)
- [ ] Commit and push yourself; push tag `v1.0.0`; check the Release has the Setup .exe and Actions is green
- [x] Uploaded `scenario1_demo.webm` (GITHUB_GUIDE.md step 6) and pasted the link under "Demo video" in the README
- [ ] Clean-PC install test (this PC is Windows 11 Home: no Windows Sandbox) (`docs/installer_test.md`)
- [ ] Optional: a stopwatch rehearsal to replace the "read and reply" estimate in Time saved
- [ ] Read the improvement plan and make it your own; be ready to explain it and the code in the live demo
