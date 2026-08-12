#!/usr/bin/env python3
"""
Fetches the live "recently published" feed from paperswithcode.co's public
JSON API (found by inspecting its frontend bundle: GET /api/v1/papers/ with
order_by=date_published and either time={today,week,month} or an explicit
published_after / published_before date window). No API key required.

Note: the browser cannot call this API directly from a file:// page (CORS
blocks it — verified), so all fetching happens here in Python at page-build
time and the results are baked into the HTML.

Usage (as a library, used by render_html.py):
    from fetch_pwc_feed import fetch_feed
    papers = fetch_feed(time="month", max_results=100)
    papers = fetch_feed(published_after="2026-07-01", published_before="2026-07-31")

Usage (CLI, for debugging):
    python3 fetch_pwc_feed.py --time week --max-results 100
    python3 fetch_pwc_feed.py --published-after 2026-07-01 --published-before 2026-07-31
"""
import argparse
import json
import sys
import urllib.parse
import urllib.request

API_BASE = "https://paperswithcode.co/api/v1/papers/"
REQUEST_HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def fetch_feed(time=None, published_after=None, published_before=None,
               max_results=100, page_size=100, has_code=None,
               include_resources=True):
    """
    Returns a list of paper dicts, ordered by publish date (newest first),
    pulled across as many pages as needed to reach max_results.

    Pass either `time` ('today'|'week'|'month') OR an explicit
    published_after/published_before window (YYYY-MM-DD).
    """
    gathered = []
    page_num = 1
    while len(gathered) < max_results:
        query_params = {
            "order_by": "date_published",
            "page": page_num,
            "page_size": min(page_size, max_results - len(gathered)),
            "include_resources": str(include_resources).lower(),
        }
        if time is not None:
            query_params["time"] = time
        if published_after is not None:
            query_params["published_after"] = published_after
        if published_before is not None:
            query_params["published_before"] = published_before
        if has_code is not None:
            query_params["has_code"] = str(has_code).lower()

        request_url = f"{API_BASE}?{urllib.parse.urlencode(query_params)}"
        req = urllib.request.Request(request_url, headers=REQUEST_HEADERS)
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.load(resp)

        page_results = payload.get("results", [])
        gathered.extend(page_results)

        if not payload.get("next_page") or not page_results:
            break
        page_num += 1

    return gathered[:max_results]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--time", choices=["today", "week", "month"], default=None)
    parser.add_argument("--published-after", default=None, help="YYYY-MM-DD")
    parser.add_argument("--published-before", default=None, help="YYYY-MM-DD")
    parser.add_argument("--max-results", type=int, default=100)
    parser.add_argument("--has-code", action="store_true")
    opts = parser.parse_args()

    if opts.time is None and opts.published_after is None and opts.published_before is None:
        opts.time = "today"

    print(f"[fetch_pwc_feed] time={opts.time} after={opts.published_after} "
          f"before={opts.published_before} max_results={opts.max_results} has_code={opts.has_code}",
          file=sys.stderr)
    papers = fetch_feed(time=opts.time, published_after=opts.published_after,
                        published_before=opts.published_before,
                        max_results=opts.max_results,
                        has_code=opts.has_code or None)
    print(f"[fetch_pwc_feed] {len(papers)} results", file=sys.stderr)

    for idx, paper in enumerate(papers, start=1):
        repo_list = paper.get("repositories") or []
        repo_url = repo_list[0]["url"] if repo_list else ""
        star_count = repo_list[0].get("num_stars", 0) if repo_list else 0
        print(f"{idx}. {paper['title']}  —  {paper.get('published', 'unknown date')}"
              + (f"  —  {star_count} stars" if repo_list else ""))
        print(f"    {paper.get('url_abs', '')}")
        if repo_url:
            print(f"    repo: {repo_url}")


if __name__ == "__main__":
    main()
