# Building DataInsight Studio into an installer

This turns the app into a standalone Windows program (`.exe`) **and** a polished
installer (`DataInsightStudio-Setup.exe`) that anyone can run — no Python needed.

You only do this on a **Windows** computer (installers are Windows-only files).

---

## What you need (one time)

1. **Python** — already installed if you've been running the app.
2. **Inno Setup** (free) — this is what builds the pretty installer. Download and
   install it from **https://jrsoftware.org/isdl.php** (pick the latest "Inno
   Setup" — just click through the installer with defaults).

That's it. You don't need anything else.

---

## The easy way — one click

1. Open the `datainsight_studio` folder.
2. **Double-click `build.bat`.**
3. A black window opens and does everything automatically:
   - installs the Python libraries,
   - builds the app (`PyInstaller`),
   - builds the installer (`Inno Setup`).
4. Wait until it says **DONE** (the first build can take a few minutes).

When it finishes you'll have two things inside the new `dist` folder:

| File | What it is |
|------|------------|
| `dist\DataInsightStudio\DataInsightStudio.exe` | The standalone app (a whole folder). |
| `dist\DataInsightStudio-Setup.exe` | **The installer** you share with people. |

Double-click `DataInsightStudio-Setup.exe` to test it — you'll see the branded
wizard, it installs the app, adds Start-menu/desktop shortcuts, and launches with
your splash screen.

---

## If you don't install Inno Setup

`build.bat` still works — it just builds the standalone app folder
(`dist\DataInsightStudio\`) and skips the installer step, telling you so. Install
Inno Setup later and run `build.bat` again to get the installer too.

---

## Doing it manually (only if the one-click fails)

Open a terminal in the folder (type `cmd` in the address bar) and run, in order:

```
python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm DataInsightStudio.spec
ISCC installer\DataInsightStudio.iss
```

(The last line needs Inno Setup installed. If `ISCC` isn't recognised, open
`installer\DataInsightStudio.iss` in the Inno Setup app and press **F9**.)

---

## Good to know

- **Editing later:** your `.py` source files are never touched. Edit them, test
  with `streamlit run app/main.py`, and re-run `build.bat` whenever you want the
  exe/installer to catch up.
- **AI (Ollama):** the optional AI feature talks to Ollama, which users install
  separately from ollama.com. Nothing about the build changes for it.
- **First launch is a little slow** — the app unpacks itself; the splash screen
  covers that wait.
- **Antivirus / SmartScreen warning:** because the app isn't code-signed, Windows
  may show "Unknown publisher." That's normal for self-built apps; click *More
  info → Run anyway*. Code-signing requires a paid certificate (optional, later).
- **Branding files** live in `installer\assets\` (icon, wizard images, splash) —
  swap them and rebuild to change the look.
