# Carrier — Job Search (Naukri + LinkedIn)

Search jobs on [Naukri.com](https://www.naukri.com) and
[LinkedIn](https://www.linkedin.com/jobs) from a clean web UI or the command
line — filter by **source**, **keyword**, **location**, **freshness**, and
**domain/industry** (Naukri).

> ⚠️ **Personal / educational use only.** This project is not affiliated with or
> endorsed by Naukri or LinkedIn. It reads publicly visible search results. Do
> not deploy it as a public service or use it at scale — respect
> [Naukri's](https://www.naukri.com/terms-conditions) and
> [LinkedIn's](https://www.linkedin.com/legal/user-agreement) Terms of Service.
> LinkedIn in particular rate-limits and prohibits scraping; use sparingly.

![Carrier web UI](screenshot.png)

## How it works

Naukri has **no public API**. Its internal search endpoint
(`/jobapi/v3/search`) is protected by Akamai bot detection and a
JavaScript-generated token, so it can't be called from a plain HTTP client (you
get `403 Access Denied` / `recaptcha required`).

Instead this tool drives a **real Chrome browser** with Playwright: the Naukri
page's own JavaScript calls the search API with a valid token, and we intercept
that network response to get clean JSON — then render it as a card grid (web UI)
or print it (CLI).

**LinkedIn** is simpler: its public "jobs-guest" endpoint returns job cards as
HTML over a plain HTTP request (no login, no browser), which we parse with
BeautifulSoup into the same job shape. LinkedIn rate-limits this aggressively, so
it's best used for occasional searches, not bulk fetching.

## Prerequisites

- **Python 3.9+**
- **Google Chrome** installed. The tool uses `channel="chrome"`; Playwright's
  bundled Chromium is detected and blocked by Naukri's Akamai protection.

## Install

> 📖 New to Python projects? See the **[step-by-step installation guide (INSTALL.md)](INSTALL.md)**
> for a beginner-friendly walkthrough with per-OS instructions.

```bash
git clone https://github.com/haldarjan15/carrier.git
cd carrier
pip install -r requirements.txt
python -m playwright install     # installs Playwright's driver
```

## Web UI

```bash
python app.py
```

Open <http://127.0.0.1:5000>, enter a keyword (and optionally a location), choose
your filters, and hit **Search**. Each search launches Chrome in the background
to fetch live data, so results take ~10–20s to appear.

**Filters:**
- **Source** — search **Naukri** or **LinkedIn**. (Domain applies to Naukri only;
  it's disabled for LinkedIn, whose public endpoint doesn't expose industry
  facets.)
- **Freshness** — only jobs posted within the last 1 / 3 / 7 / 15 / 30 days.
- **Domain** — filter by industry (Banking, IT Services, Pharma, …). The dropdown
  is pre-loaded with 41 curated Naukri industries (from `domains.json`), so you
  can pick a domain *before* your first search. After each search, live job
  counts are merged in, e.g. "Banking (153)".
- **Results** — how many jobs to fetch (paginates 20 per page).

## CLI usage

```bash
# Basic: keyword + location
python naukri_search.py "python developer" --location bangalore

# More results
python naukri_search.py "data engineer" -l pune -n 40

# Freshness: only jobs from the last 3 days
python naukri_search.py "python developer" -l bangalore -f 3

# Discover domain (industry) ids for a search, then filter by one
python naukri_search.py "python developer" -l bangalore --list-domains
python naukri_search.py "python developer" -l bangalore --industry 112  # Banking

# JSON output (e.g. save to a file)
python naukri_search.py "qa" --json > jobs.json

# Watch the browser (debug / solve a challenge manually)
python naukri_search.py "devops" -l mumbai --show
```

**LinkedIn** has its own CLI (no browser needed):

```bash
python linkedin_search.py "data engineer" -l pune -n 20 -f 7
python linkedin_search.py "product manager" -l mumbai --json > li.json
```

### CLI options

| Flag | Description |
|------|-------------|
| `keyword` | Job title / keyword (required, positional) |
| `-l`, `--location` | Location to filter by |
| `-n`, `--num-results` | Number of results to fetch (default 20; paginates 20/page) |
| `-f`, `--freshness` | Only jobs from the last N days (1/3/7/15/30) |
| `--industry` | Domain filter by Naukri industry id (see `--list-domains`) |
| `--list-domains` | Print available domains (industries) for a search and exit |
| `--json` | Output JSON instead of pretty text |
| `--show` | Show the browser window (non-headless) |

## Project layout

| File | Role |
|------|------|
| `naukri_search.py` | Naukri fetch/parse logic + CLI (Playwright) |
| `linkedin_search.py` | LinkedIn guest-endpoint fetch/parse + CLI (HTTP) |
| `app.py` | Flask web server (`/` page, `/api/search` endpoint) |
| `templates/index.html` | Web UI page + client JS |
| `static/style.css` | Styling |
| `domains.json` | Curated list of Naukri industry domains |

## Notes & caveats

- Naukri returns ~20 jobs per page; `-n` / **Results** paginate by navigating
  page URLs.
- The internal API shape can change without notice — if parsing breaks, that's
  why. `parse_jobs()` in `naukri_search.py` is where fields are mapped.
- If you hit a 403 or an empty result, retry, or use `--show` to see whether
  Naukri served a challenge page. Rapid repeated searches can trigger a
  temporary IP block.
- The web server binds to `127.0.0.1` (local only) and runs with debug **off**
  by default. Enable auto-reload locally with `FLASK_DEBUG=1` — never expose the
  debugger publicly.

## Troubleshooting

**"Could not launch Google Chrome" / browser errors**
The tool needs **Google Chrome** installed (it uses `channel="chrome"`).
Playwright's bundled Chromium is blocked by Naukri, so it won't work as a
substitute. Install Chrome from <https://www.google.com/chrome/>, then retry.
On macOS/Linux, make sure Chrome is on your PATH or installed in the default
location.

**`403 Access Denied` or "No job data was returned"**
Naukri served a bot-challenge page. Wait a minute and retry (rapid repeated
searches can trigger a temporary IP block), or run the CLI with `--show` to
watch the browser and see what happened.

**No results for a domain**
If a domain has zero jobs for your keyword you'll see "No jobs found for these
filters" — that's expected, not an error. Try a broader keyword or "All domains".

**Empty/garbled fields**
Naukri's internal API shape can change without notice. If fields stop parsing,
update `parse_jobs()` in `naukri_search.py`.

## License

[MIT](LICENSE)
