#!/usr/bin/env python3
"""Web UI for the Naukri job search.

A small Flask app that reuses the Playwright-based fetch from naukri_search.py
and renders job openings as a card grid in the browser.

Run:
    pip install -r requirements.txt
    python app.py
Then open http://127.0.0.1:5000
"""

import json
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from naukri_search import collect_jobs, extract_domains, fetch_pages
from linkedin_search import search_linkedin

app = Flask(__name__)

# Curated list of Naukri industry domains (harvested into domains.json), used to
# pre-populate the domain dropdown so a domain can be picked before searching.
_domains_file = Path(__file__).with_name("domains.json")
CURATED_DOMAINS = json.loads(_domains_file.read_text(encoding="utf-8")) if _domains_file.exists() else []


@app.route("/")
def index():
    return render_template("index.html", domains=CURATED_DOMAINS)


@app.route("/api/search")
def api_search():
    keyword = (request.args.get("keyword") or "").strip()
    location = (request.args.get("location") or "").strip() or None
    try:
        num = int(request.args.get("num", 20))
    except ValueError:
        num = 20
    num = max(1, min(num, 100))  # keep it sane

    # Freshness: last N days (1/3/7/15/30). Anything else -> no filter.
    try:
        freshness = int(request.args.get("freshness", 0))
    except ValueError:
        freshness = 0
    job_age = freshness if freshness in (1, 3, 7, 15, 30) else None

    # Domain: Naukri industry id (Naukri only).
    industry_gid = (request.args.get("domain") or "").strip() or None

    # Source: which site to search.
    source = (request.args.get("source") or "naukri").strip().lower()

    if not keyword:
        return jsonify({"error": "Please enter a keyword to search."}), 400

    if source == "linkedin":
        try:
            jobs = search_linkedin(
                keyword,
                location=location,
                num_results=num,
                job_age=job_age,
            )
        except RuntimeError as e:
            return jsonify({"error": str(e)}), 502
        except Exception as e:  # network / parse issues
            return jsonify({"error": f"LinkedIn search failed: {e}"}), 502
        # LinkedIn's guest endpoint gives no total count and no domain facets.
        return jsonify({
            "total": None,
            "count": len(jobs),
            "jobs": jobs,
            "domains": [],
            "source": "linkedin",
        })

    # Default: Naukri.
    try:
        payloads = fetch_pages(
            keyword,
            location=location,
            num_results=num,
            job_age=job_age,
            industry_gid=industry_gid,
        )
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 502

    total = payloads[0].get("noOfJobs") if payloads else 0
    jobs = collect_jobs(payloads, num)
    domains = extract_domains(payloads[0]) if payloads else []
    return jsonify({
        "total": total,
        "count": len(jobs),
        "jobs": jobs,
        "domains": domains,
        "source": "naukri",
    })


if __name__ == "__main__":
    import os

    # Debug is OFF by default: the Werkzeug debugger allows remote code
    # execution, so never expose it. Enable locally with FLASK_DEBUG=1.
    debug = os.environ.get("FLASK_DEBUG") == "1"
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=debug)
