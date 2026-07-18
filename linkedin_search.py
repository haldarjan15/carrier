#!/usr/bin/env python3
"""Search jobs on LinkedIn via its public (logged-out) guest endpoint.

Unlike Naukri, LinkedIn's "jobs-guest" endpoint returns job cards as HTML with a
plain HTTP request — no browser or login required. We parse the cards and return
job dicts in the SAME shape as naukri_search.parse_jobs(), so the web UI can
render both sources with one code path.

Only the fields LinkedIn exposes without login are available (title, company,
location, posted date, link). Salary/skills/experience are left blank.

Note: LinkedIn aggressively rate-limits this endpoint. Rapid repeated calls can
return HTTP 429 or an auth wall. This is for personal/educational use only;
respect LinkedIn's Terms of Service.
"""

import argparse
import json
import sys
import time

import requests
from bs4 import BeautifulSoup

GUEST_URL = (
    "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
)
RESULTS_PER_PAGE = 10

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.linkedin.com/jobs",
}


def _job_age_param(days):
    """Map freshness in days -> LinkedIn's f_TPR seconds value (r<seconds>)."""
    if not days:
        return None
    return f"r{int(days) * 86400}"


def _text(node):
    return node.get_text(strip=True) if node else ""


def parse_cards(html):
    """Parse LinkedIn guest HTML into job dicts matching the Naukri shape."""
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("li")
    jobs = []
    for li in cards:
        title = _text(li.select_one(".base-search-card__title"))
        if not title:
            continue  # not a job card
        company = _text(li.select_one(".base-search-card__subtitle"))
        location = _text(li.select_one(".job-search-card__location"))

        link_node = li.select_one("a.base-card__full-link") or li.select_one("a[href*='/jobs/view/']")
        url = ""
        if link_node and link_node.get("href"):
            url = link_node["href"].split("?")[0]

        time_node = li.select_one("time")
        posted = _text(time_node) or (time_node.get("datetime") if time_node else "")

        job_id = ""
        holder = li.select_one("[data-entity-urn]") or li.select_one("[data-row]")
        if holder and holder.get("data-entity-urn"):
            job_id = holder["data-entity-urn"].split(":")[-1]

        jobs.append({
            "title": title,
            "company": company,
            "experience": "",
            "salary": "",
            "location": location,
            "skills": [],
            "posted": posted,
            "job_id": job_id or url,
            "url": url,
        })
    return jobs


def search_linkedin(keyword, location=None, num_results=20, job_age=None,
                    timeout=25, pause=1.0):
    """Fetch and parse LinkedIn guest job cards. Returns a list of job dicts.

    Raises RuntimeError on a blocked / non-200 response.
    """
    session = requests.Session()
    session.headers.update(HEADERS)

    tpr = _job_age_param(job_age)
    jobs = []
    seen = set()
    start = 0

    while len(jobs) < num_results:
        params = {"keywords": keyword, "start": start}
        if location:
            params["location"] = location
        if tpr:
            params["f_TPR"] = tpr

        resp = session.get(GUEST_URL, params=params, timeout=timeout)
        if resp.status_code == 429:
            raise RuntimeError(
                "LinkedIn rate-limited the request (HTTP 429). Wait a bit and "
                "retry; avoid rapid repeated searches."
            )
        if resp.status_code != 200:
            raise RuntimeError(
                f"LinkedIn returned HTTP {resp.status_code}. The guest endpoint "
                "may be blocking this request."
            )

        page = parse_cards(resp.text)
        if not page:
            break  # no more results

        for job in page:
            key = job["job_id"] or job["url"] or (job["title"], job["company"])
            if key in seen:
                continue
            seen.add(key)
            jobs.append(job)
            if len(jobs) >= num_results:
                break

        start += RESULTS_PER_PAGE
        if len(jobs) < num_results:
            time.sleep(pause)  # be polite / avoid rate limits

    return jobs[:num_results]


def print_jobs(jobs):
    if not jobs:
        print("No jobs found.")
        return
    print(f"\nShowing {len(jobs)} job(s) from LinkedIn:\n")
    for i, job in enumerate(jobs, 1):
        print(f"{i}. {job['title'] or '(no title)'}")
        print(f"   Company : {job['company'] or 'N/A'}")
        if job["location"]:
            print(f"   Location: {job['location']}")
        if job["posted"]:
            print(f"   Posted  : {job['posted']}")
        if job["url"]:
            print(f"   Link    : {job['url']}")
        print()


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="linkedin_search",
        description="Search jobs on LinkedIn (public guest endpoint).",
    )
    parser.add_argument("keyword", help="Job title / keyword")
    parser.add_argument("-l", "--location", help="Location to filter by")
    parser.add_argument("-n", "--num-results", type=int, default=20,
                        help="Number of results to fetch (default: 20)")
    parser.add_argument("-f", "--freshness", type=int, choices=[1, 3, 7, 15, 30],
                        metavar="DAYS", help="Only jobs from the last N days")
    parser.add_argument("--json", action="store_true", dest="as_json",
                        help="Output JSON instead of pretty text")
    args = parser.parse_args(argv)

    try:
        jobs = search_linkedin(
            args.keyword,
            location=args.location,
            num_results=args.num_results,
            job_age=args.freshness,
        )
    except (RuntimeError, requests.RequestException) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    if args.as_json:
        print(json.dumps(jobs, indent=2, ensure_ascii=False))
    else:
        print_jobs(jobs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
