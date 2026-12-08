# Developing

For developers who want to run the program from source, test it, or continue the work. Users install it from the
Releases page instead (`README.md`).

## What you need

- Windows 10 or 11, PowerShell.
- **Python 3.12 or later** (built and tested with 3.14). Tkinter comes with the python.org installer.
- Git.
- For the AI part only: a key for an OpenAI-compatible service. The tests do not need one.

## Get the code

```powershell
git clone https://github.com/JohanIbrahim/price-change-explainer.git
cd price-change-explainer
```

To suggest a change to someone else's copy, fork it on GitHub, clone your fork and open a pull request.

## Run it from source (Windows PowerShell)

1. Copy the settings template and fill in your key. Never share or commit this file:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   - `LLM_API_KEY`: your key. Leave it empty to see the answer without AI.
   - `EXPORTS_DIR` and `COMPANY_DIR`: the legacy system's `exports` and `company_files` folders (read only), or
     leave both empty and set `USE_SAMPLE_DATA=1` to use `sample_data/`.

2. Install what the project needs:

   ```powershell
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   ```

3. Start the page:

   ```powershell
   .venv\Scripts\python.exe -m streamlit run src\app.py
   ```

   Open http://localhost:8501. Choose a product on the left.

To try the program the way users get it (first-run window, then the page, then the small running window), start the
launcher instead. It uses `%APPDATA%\PriceChangeExplainer\settings.json` when `.env` does not set a value:

```powershell
.venv\Scripts\python.exe src\launcher.py
```

Settings are read in this order: environment variables (your `.env`), then `%APPDATA%\PriceChangeExplainer\settings.json`
(`src/settings.py`).

## Tests

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check .
```

- 26 tests, about 10 seconds. They use a stand-in AI model inside the test, so they cost nothing and need no key.
- They run on `sample_data/` and check: the costing reproduces CS03, the contributions add up exactly, 2027 quotes
  never become reasons, the AI checks reject made-up citations, quotes and numbers, an injected instruction in a
  remark is not followed, the file limits and formula escaping, the launcher's folder check.
- The GitHub Actions release workflow runs the same tests before it builds the installer.

Checking the costing against the full legacy data (exact decimals, every line):

```powershell
.venv\Scripts\python.exe scripts\reconcile.py C:\path\to\Capstone1_student\exports C:\path\to\Capstone1_student\company_files
```

The evaluation (`submission/evaluation.md`) calls the real AI and costs a few cents:

```powershell
.venv\Scripts\python.exe eval\run_eval.py --models gpt-6-luna gpt-4.1-mini
```

## Build the installer

Two steps: PyInstaller makes a folder with Python and every library inside; Inno Setup packs that folder into one
Setup `.exe`.

1. Install [Inno Setup 6](https://jrsoftware.org/isinfo.php).
2. Build:

   ```powershell
   .venv\Scripts\python.exe installer\build.py
   & "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" /DAppVersion=1.0.0 installer\pcx.iss
   ```

   (Use `C:\Program Files (x86)\Inno Setup 6\ISCC.exe` if Inno Setup was installed for all users.)

3. The result is `installer\Output\PriceChangeExplainer-Setup-1.0.0.exe` (about 67 MB).

If ISCC stops with "The system cannot find the path specified", the project folder path is too long for Windows.
Map a short drive letter for the build, then remove it:

```powershell
subst P: (Get-Location)
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" /DAppVersion=1.0.0 P:\installer\pcx.iss
subst P: /D
```

`installer/build.py` fails the build if it finds a `.env`, a database, a run log, anything that looks like a key
(`sk-...`), or more than the 3 sample products in the bundle.

**Release:** push a tag such as `v1.0.0`. `.github/workflows/release.yml` runs the tests, builds the installer on a
Windows runner and attaches it to the GitHub Release. Or build it yourself as above and attach the file on the
Releases page.

**Test it on a clean machine** (a PC or a Windows Sandbox without Python): download, install, open, check that the
first-run window rejects a wrong key, accepts a right one with the sample data, and answers a question. The record of
the last test is in `docs/installer_test.md`.

## Working rules

- Work on a branch and merge through a pull request. Commit small.
- Never commit `.env`, installer files (`installer/dist`, `installer/Output`), a key, or the company's files. Only the
  small sample cut by `sample_data/make_sample.py` belongs in Git.
- Before you push, run the two checks from the course's `SUBMISSION.md` section 2 (no `.env` tracked, no key in the
  files); both must print nothing:

  ```powershell
  git ls-files | Select-String -Pattern '(^|/)\.env$'
  git grep -n -I -E "sk-[A-Za-z0-9_-]{20,}"
  ```

- A pull request says what changed and how you checked it (tests, reconcile, the page).
- If you change a prompt, add a new version (`prompts/explain_v4.md`) instead of editing the old one, and re-run the
  evaluation on development products first (`eval/dev_check.py`).

## Changing the look

- Colours, font, font sizes and corner radius: `[theme]` in `.streamlit/config.toml`. Try that first.
- Only what the theme cannot do goes in `assets/style.css`. Give the element a `key="name"` and style `.st-key-name`;
  that class is part of Streamlit's public API. Rules that use `data-testid` or `data-baseweb` are Streamlit internals:
  each is marked `VERSION-SENSITIVE (Streamlit 1.58)`. After a Streamlit upgrade, open the page and check them.
- No `<` in `assets/style.css`, not even in a comment: Streamlit's HTML cleaner then drops the whole stylesheet
  without an error. `tests/test_theme.py` checks this.
- No `!important` except in the reduced-motion block, and no web fonts (the installed program must work offline).
- The page code never uses `unsafe_allow_html`; the stylesheet is loaded with `st.html()` on the `.css` file.

## Where things live

| To change | Edit |
| --- | --- |
| The AI instructions | `prompts/explain_v3.md` (new version as a new file; the version in use is `PROMPT_VERSION` in `src/explain.py`) |
| What is sent to the AI, and the checks on its answer | `src/explain.py` (`build_evidence`, `validate`, `fallback`) |
| Which remarks count as blank, vague or suspicious | `src/explain.py` (`reason_quality`) |
| Reading a new file layout | `src/importer.py`; file types and size limits in `src/safe_files.py` |
| Reading messy numbers | `src/money.py` |
| The costing rule and SAP rounding | `src/costing.py` (check with `scripts/reconcile.py`) |
| Contributions and the old-to-new comparison | `src/compare.py` |
| Suppliers, remarks, 2027 outlook and the flags | `src/reasons.py` |
| The page | `src/app.py` |
| The look: colours, font, corners | `.streamlit/config.toml` (`[theme]`) |
| The look: header bar, status bar, cards, tabs, focus ring, small screens | `assets/style.css` (loaded by `src/ui/sap_theme.py`), header and status bar in `src/ui/sap_layout.py` |
| The first-run window and the launcher | `src/launcher.py` |
| Settings names and defaults | `src/settings.py` and `.env.example` |
| The installer | `installer/build.py` and `installer/pcx.iss` |
| The sample data | `sample_data/make_sample.py` (re-run it; never edit the sample by hand) |
