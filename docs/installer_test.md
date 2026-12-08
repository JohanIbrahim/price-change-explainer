# Installer test

**Date:** 2026-12-08. **Machine:** the development PC (Windows 11). **Not yet a clean machine: PENDING (Johan)**, see
the end.

## Build

| Check | Result |
| --- | --- |
| `installer/build.py` (PyInstaller 6.22.3, Python 3.14) | Passed: folder 225 MB; sample products 200005, 200008, 200012 only; no `.env`, key, database or run log found |
| `ISCC.exe /DAppVersion=1.0.0 installer\pcx.iss` (Inno Setup 6) | Passed: `PriceChangeExplainer-Setup-1.0.0.exe`, 67 MB |
| First compile failed | Streamlit's bundled `.agents` notes have very long paths. `build.py` now removes that folder (the page does not use it) |

## Install, first run, use, uninstall

| Step | Result |
| --- | --- |
| Install silently into a test folder (`/VERYSILENT /DIR=...`) | Exit 0; exe, uninstaller, Start menu and desktop shortcuts created; no administrator prompt |
| First start with no settings | The first-run window opens (screenshot `docs/images/first-run-window.jpg`) |
| Wrong key, **Test key** (against a local stand-in AI service, so no real key was typed) | "The AI service rejected this key."; the key field shows dots; **Save and start** stays disabled |
| Right key, **Test key** | "Key accepted."; **Save and start** enabled |
| **Use sample data**, **Save and start** | `settings.json` written to `%APPDATA%\PriceChangeExplainer` (not the install folder); the page started on 127.0.0.1:8501 |
| The page | 200005 BLENDER 1.5L: "Our re-costing reproduces SAP's CS03 cost exactly (RM 62.8377)"; remarks with file, sheet and row; the key shown as `****` plus its last 4 characters |
| **Explain with AI** with the AI service unreachable | "AI not available: showing remarks as written", the comparison and remarks still shown |
| Launcher killed (not closed) | The page stopped within 3 s (`watch_parent`); port 8501 closed |
| Uninstall, silent | Program folder, shortcuts and the uninstall entry removed; the data folder **kept** (default answer No) |

Two problems found and fixed during this test:
1. If the launcher was killed, the page kept running. Fix: the page watches the launcher and stops with it.
2. A silent uninstall waited on the "Also remove my data?" question. Fix: `SuppressibleMsgBox`, which answers No when
   run silently (the same fix was made in Scenario 2's installer). Re-tested: the uninstall finishes in seconds and
   keeps the data.

The test folders and the test settings (stand-in key only) were deleted afterwards.

## Real key and real data on the installed copy (2026-12-08)

| Step | Result |
| --- | --- |
| Rebuilt installer (after the sidebar change below), silent install | Exit 0 |
| **Test key** with the real OpenAI key (the same `test_key` function the window calls; the key was read from `.env`, never typed or shown) | "Key accepted."; a wrong key: "The AI service rejected this key." |
| Started with the real key and the two real legacy folders | Page on 127.0.0.1:8501; first read of all files 7.7 s |
| Three real questions on products kept unseen while building (200001, 200003, 200009) | AI answered all three ("Done"), 19.0, 25.4 and 22.7 s; run log: status ok, 0 validation problems, tokens 2,070–2,706 in and 2,925–3,974 out, no key in the log |
| Three more real questions on 200002 during the video recordings | 20.9, 25.2 and 26.3 s |

Change made during this test: the sidebar showed the full folder paths, which include the Windows user name. It now
shows only the last two folder names (`…\Capstone1_student\exports`), so screenshots and videos do not show personal
data.

## PENDING (Johan)

This PC runs Windows 11 **Home**, which has no Windows Sandbox, and no clean Windows image was available for a virtual
machine. The tests above ran with nothing but the installed program (it carries its own Python), which is the
closest check possible here.

- On a **clean** Windows PC or Windows Sandbox (no Python): download the Setup from the GitHub Release, install, open,
  wrong key rejected, your real key accepted, sample data or the two real folders, ask one real question.
- Closing the small "running" window by hand stops the page (the code path is `stop()` in `src/launcher.py`; the
  kill test above covers the same result).
