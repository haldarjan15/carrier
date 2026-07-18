#!/usr/bin/env python3
"""Search jobs on Naukri.com from the command line.

Naukri's internal search endpoint (/jobapi/v3/search) is protected by Akamai
bot detection and a JS-generated token, so it cannot be called from a plain
HTTP client (it returns 403 / "recaptcha required"). Instead we drive a real
Chrome browser via Playwright: the page's own JavaScript calls the search API
with a valid token, and we intercept that network response to get clean JSON.

Requirements:
    pip install playwright
    Google Chrome must be installed (we use channel="chrome"; the bundled
    Chromium headless shell is blocked by Akamai).

Usage:
    python naukri_search.py "python developer" --location bangalore
    python naukri_search.py "data engineer" -l pune -n 40 --json
    python naukri_search.py "qa" --show   # show the browser window
"""

import argparse
import json
import math
import sys
import textwrap
from urllib.parse import urlencode

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

RESULTS_PER_PAGE = 20

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# Injected before page scripts run, to hide the automation fingerprint that
# Akamai/Naukri look for.
STEALTH_JS = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
window.chrome = {runtime: {}};
"""

JOB_TUPLE_SELECTOR = "div.srp-jobtuple-wrapper, article.jobTuple, .cust-job-tuple"


def _slug(text):
    return "-".join(text.lower().split())


def build_search_url(keyword, location=None, page=1, job_age=None, industry_gid=None):
    """Build the human-facing Naukri search URL (the page whose JS calls the API).

    job_age: freshness in days (1/3/7/15/30) -> passed as ?jobAge=.
    industry_gid: Naukri industry id (domain) -> passed as ?industryTypeIdGid=.
    Both are read by the page's JS and forwarded to the search API.
    """
    path = f"{_slug(keyword)}-jobs"
    if location:
        path += f"-in-{_slug(location)}"
    if page > 1:
        path += f"-{page}"

    params = {}
    if job_age:
        params["jobAge"] = job_age
    if industry_gid:
        params["industryTypeIdGid"] = industry_gid

    url = f"https://www.naukri.com/{path}"
    if params:
        url += "?" + urlencode(params)
    return url


def extract_domains(payload):
    """Return the industry (domain) facets from a payload: [{id, label, count}]."""
    clusters = payload.get("clusters") or {}
    domains = []
    for item in clusters.get("industryTypeGid") or []:
        domains.append({
            "id": str(item.get("id")),
            "label": item.get("label", ""),
            "count": item.get("count", 0),
        })
    return domains


def fetch_pages(keyword, location=None, num_results=20, headless=True, timeout=60000,
                job_age=None, industry_gid=None):
    """Drive Chrome, intercept the search API JSON, return a list of raw payloads.

    Navigates one URL per page until enough results are collected.
    job_age / industry_gid apply the freshness and domain filters.
    """
    pages_needed = max(1, math.ceil(num_results / RESULTS_PER_PAGE))
    payloads = []

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(
                headless=headless,
                channel="chrome",
                args=["--disable-blink-features=AutomationControlled"],
            )
        except Exception as e:
            raise RuntimeError(
                "Could not launch Google Chrome via Playwright. Make sure Chrome "
                "is installed (this tool needs channel='chrome'; the bundled "
                f"Chromium is blocked by Naukri).\nOriginal error: {e}"
            )

        ctx = browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1366, "height": 900},
            locale="en-US",
        )
        ctx.add_init_script(STEALTH_JS)
        page = ctx.new_page()

        # Capture every search-API response the page fires.
        captured = []

        def on_response(resp):
            if "jobapi/v3/search" in resp.url:
                try:
                    captured.append(resp.json())
                except Exception:
                    pass

        page.on("response", on_response)

        for page_no in range(1, pages_needed + 1):
            captured.clear()
            url = build_search_url(keyword, location, page_no,
                                   job_age=job_age, industry_gid=industry_gid)
            resp = page.goto(url, wait_until="domcontentloaded", timeout=timeout)

            if resp and resp.status == 403:
                raise RuntimeError(
                    "Naukri blocked the request (403 Access Denied). Try again, "
                    "or run with --show to solve any challenge in a visible window."
                )

            try:
                page.wait_for_selector(JOB_TUPLE_SELECTOR, timeout=15000)
            except PWTimeout:
                pass
            page.wait_for_timeout(2500)

            if captured:
                payloads.append(captured[-1])
            elif page_no == 1:
                # No API response and it's the first page -> nothing to work with.
                raise RuntimeError(
                    "No job data was returned. Naukri may have served a challenge "
                    "page. Retry, or use --show to watch the browser."
                )
            else:
                break  # ran out of pages

        browser.close()

    return payloads


def parse_jobs(payload):
    """Extract a clean list of job dicts from one raw API payload."""
    jobs = []
    for item in payload.get("jobDetails", []) or []:
        placeholders = {
            ph.get("type"): ph.get("label")
            for ph in item.get("placeholders", []) or []
        }
        url = item.get("jdURL", "") or ""
        if url.startswith("/"):
            url = "https://www.naukri.com" + url

        tags = item.get("tagsAndSkills", "")
        skills = tags.split(",") if isinstance(tags, str) and tags else []

        jobs.append({
            "title": (item.get("title") or "").strip(),
            "company": (item.get("companyName") or "").strip(),
            "experience": placeholders.get("experience", ""),
            "salary": placeholders.get("salary", ""),
            "location": placeholders.get("location", ""),
            "skills": [s.strip() for s in skills if s.strip()],
            "posted": item.get("footerPlaceholderLabel", ""),
            "job_id": item.get("jobId", ""),
            "url": url,
        })
    return jobs


def collect_jobs(payloads, limit):
    """Flatten payloads into a deduplicated job list, capped at `limit`."""
    seen = set()
    jobs = []
    for payload in payloads:
        for job in parse_jobs(payload):
            key = job["job_id"] or job["url"] or (job["title"], job["company"])
            if key in seen:
                continue
            seen.add(key)
            jobs.append(job)
            if len(jobs) >= limit:
                return jobs
    return jobs


def print_jobs(jobs, total=None):
    if not jobs:
        print("No jobs found.")
        return
    header = f"\nShowing {len(jobs)} job(s)"
    if total:
        header += f" (of ~{total} on Naukri)"
    print(header + ":\n")

    for i, job in enumerate(jobs, 1):
        print(f"{i}. {job['title'] or '(no title)'}")
        print(f"   Company : {job['company'] or 'N/A'}")
        detail = []
        if job["experience"]:
            detail.append(f"Exp: {job['experience']}")
        if job["salary"]:
            detail.append(f"Salary: {job['salary']}")
        if job["location"]:
            detail.append(f"Location: {job['location']}")
        if detail:
            print("   " + " | ".join(detail))
        if job["skills"]:
            print(f"   Skills  : {', '.join(job['skills'][:8])}")
        if job["posted"]:
            print(f"   Posted  : {job['posted']}")
        if job["url"]:
            print(f"   Link    : {job['url']}")
        print()


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="naukri_search",
        description="Search jobs on Naukri.com from the command line.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent(
            """\
            examples:
              python naukri_search.py "python developer" -l bangalore
              python naukri_search.py "data engineer" -l pune -n 40
              python naukri_search.py "qa" --json > jobs.json
            """
        ),
    )
    parser.add_argument("keyword", help="Job title / keyword to search for")
    parser.add_argument("-l", "--location", help="Location to filter by")
    parser.add_argument(
        "-n", "--num-results", type=int, default=20,
        help="Number of results to fetch (default: 20)",
    )
    parser.add_argument(
        "-f", "--freshness", type=int, choices=[1, 3, 7, 15, 30], metavar="DAYS",
        help="Only jobs posted within the last N days (1/3/7/15/30)",
    )
    parser.add_argument(
        "--industry", metavar="GID",
        help="Domain/industry filter by Naukri industry id (e.g. 112=Banking). "
             "Use --list-domains after a search to discover ids.",
    )
    parser.add_argument(
        "--list-domains", action="store_true",
        help="Print the available domains (industries) for this search and exit",
    )
    parser.add_argument(
        "--show", action="store_true",
        help="Show the browser window (non-headless); useful for debugging/challenges",
    )
    parser.add_argument(
        "--json", action="store_true", dest="as_json",
        help="Output results as JSON instead of pretty text",
    )
    args = parser.parse_args(argv)

    try:
        payloads = fetch_pages(
            args.keyword,
            location=args.location,
            num_results=args.num_results,
            headless=not args.show,
            job_age=args.freshness,
            industry_gid=args.industry,
        )
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    if args.list_domains:
        domains = extract_domains(payloads[0]) if payloads else []
        if not domains:
            print("No domains found for this search.")
        else:
            print("\nAvailable domains (industries) for this search:\n")
            for d in domains:
                print(f"  {d['id']:>6}  {d['label']} ({d['count']})")
        return 0

    total = payloads[0].get("noOfJobs") if payloads else None
    jobs = collect_jobs(payloads, args.num_results)

    if args.as_json:
        print(json.dumps(jobs, indent=2, ensure_ascii=False))
    else:
        print_jobs(jobs, total=total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
