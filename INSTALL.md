# Installation Guide

A step-by-step guide to installing and running **Carrier** (Naukri Job Search)
on your own computer. No prior experience with Python projects is assumed.

> This tool runs entirely on **your** machine. Nothing is uploaded anywhere, and
> you don't connect to anyone else's computer.

---

## 1. What you need first (prerequisites)

Before anything else, make sure these two things are installed:

### a) Python 3.9 or newer

Check if you already have it. Open a terminal and run:

```bash
python --version
```

If you see `Python 3.9.x` or higher, you're good. If it says "not found" or
shows a version below 3.9:

- **Windows:** download from <https://www.python.org/downloads/> and, during
  install, **tick "Add Python to PATH"**.
- **macOS:** `brew install python` (or download from python.org).
- **Linux:** `sudo apt install python3 python3-pip` (Debian/Ubuntu) or your
  distro's equivalent.

> On some systems the command is `python3` instead of `python`. If `python`
> doesn't work, try `python3` (and `pip3` instead of `pip`) everywhere below.

### b) Google Chrome

This tool controls a **real Chrome browser** to fetch jobs. Chrome must be
installed. Playwright's own bundled browser will **not** work — Naukri blocks it.

- Download Chrome from <https://www.google.com/chrome/> if you don't have it.

---

## 2. Download the project

If you have **git**:

```bash
git clone https://github.com/haldarjan15/carrier.git
cd carrier
```

If you **don't have git**, go to
<https://github.com/haldarjan15/carrier>, click the green **Code** button →
**Download ZIP**, unzip it, and open a terminal inside the unzipped folder.

---

## 3. (Recommended) Create a virtual environment

This keeps the project's packages separate from the rest of your system. It's
optional but recommended.

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

When active, your terminal prompt shows `(.venv)`. To leave it later, run
`deactivate`.

---

## 4. Install the dependencies

```bash
pip install -r requirements.txt
python -m playwright install
```

- The first line installs Flask (web server) and Playwright (browser control).
- The second line downloads Playwright's driver. (Chrome itself must already be
  installed from step 1b — this does not install Chrome.)

---

## 5. Run it

### Option A — Web UI (recommended)

```bash
python app.py
```

You'll see something like `Running on http://127.0.0.1:5000`.
Open that address in your browser, type a job keyword (e.g. `python developer`),
optionally a location, and click **Search**.

> The first search takes ~10–20 seconds because it launches a browser in the
> background. That's normal.

To stop the server, press **Ctrl + C** in the terminal.

### Option B — Command line

```bash
python naukri_search.py "python developer" --location bangalore
```

See the [README](README.md#cli-usage) for all CLI options (freshness, domain,
JSON output, etc.).

---

## 6. Verify it's working

Run a quick CLI search:

```bash
python naukri_search.py "python developer" -l bangalore -n 3
```

If you see a few jobs printed with titles, companies, and links — you're all
set. 🎉

---

## Common problems

| Problem | Fix |
|---|---|
| `python: command not found` | Try `python3` / `pip3`. On Windows, reinstall Python with "Add to PATH" ticked. |
| `Could not launch Google Chrome` | Install **Google Chrome** (step 1b). The bundled Chromium won't work. |
| `403 Access Denied` / "No job data" | Naukri showed a bot challenge. Wait a minute and retry; avoid rapid repeated searches. Use `--show` to watch the browser. |
| `pip install` fails | Make sure Python 3.9+ is active; try upgrading pip: `python -m pip install --upgrade pip`. |
| Port 5000 already in use | Run on another port: `PORT=5001 python app.py` (macOS/Linux) or set `PORT` first on Windows: `$env:PORT=5001; python app.py`. |

More troubleshooting is in the [README](README.md#troubleshooting).

---

## Uninstall / clean up

This project doesn't install anything system-wide (beyond the pip packages). To
remove it completely:

1. Delete the `carrier` folder.
2. If you made a virtual environment, deleting the folder removes it too.
3. Optionally remove Playwright's browsers cache with
   `python -m playwright uninstall` (only if you don't use Playwright elsewhere).

---

## A note on responsible use

This is a personal/educational tool. It reads publicly visible Naukri search
results by automating a browser. Please don't run it at high volume or deploy it
as a public service — respect
[Naukri's Terms of Service](https://www.naukri.com/terms-conditions).
