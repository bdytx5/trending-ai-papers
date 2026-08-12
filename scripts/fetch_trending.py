#!/usr/bin/env python3
"""
Lists trending AI papers/repos from the daily-updated bdytx5/pwc-api dataset
(https://github.com/bdytx5/pwc-api, installed as the `pwc_papers` package).

Usage:
  python3 fetch_trending.py --source papers --top-n 20 --sort-by stars_7d_gain \
      [--date-from 2026-01-01] [--date-to 2026-03-31]

Prints a numbered, plain-text list: title, stars (+ gain if sorted by gain),
publish/creation date, and URL. Numbering is stable within one invocation so
the user can say "summarize #3" and the agent can re-resolve it from the
same query.
"""
import argparse
import sys

try:
    from pwc_papers import search
except ImportError:
    print("[ERROR] pwc_papers not installed. Run: pip install git+https://github.com/bdytx5/pwc-api.git",
          file=sys.stderr)
    sys.exit(1)

GAIN_WINDOW_FIELDS = {
    "stars_3d_gain", "stars_7d_gain", "stars_14d_gain",
    "stars_30d_gain", "stars_60d_gain", "stars_90d_gain", "stars_180d_gain",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["papers", "repos"], default="papers")
    parser.add_argument("--top-n", type=int, default=20)
    parser.add_argument("--sort-by", default="stars",
                     choices=["stars"] + sorted(GAIN_WINDOW_FIELDS))
    parser.add_argument("--date-from", default=None, help="YYYY-MM-DD")
    parser.add_argument("--date-to", default=None, help="YYYY-MM-DD")
    opts = parser.parse_args()

    print(f"[fetch_trending] querying source={opts.source} top_n={opts.top_n} "
          f"sort_by={opts.sort_by} date_from={opts.date_from} date_to={opts.date_to}",
          file=sys.stderr)

    results = search(
        source=opts.source,
        top_n=opts.top_n,
        sort_by=opts.sort_by,
        date_from=opts.date_from,
        date_to=opts.date_to,
    )

    print(f"[fetch_trending] {len(results)} results", file=sys.stderr)

    if not results:
        print("No results for that filter combination.")
        return

    for idx, item in enumerate(results, start=1):
        title = item.get("title") or item.get("name") or "(untitled)"
        star_count = item.get("stars", 0)
        pub_date = item.get("date_published") or item.get("date_created") or "unknown date"
        primary_url = item.get("arxiv_url") or item.get("github_url") or ""
        repo_url = item.get("github_url", "")

        line = f"{idx}. {title}  —  {star_count:,} stars"
        if opts.sort_by in GAIN_WINDOW_FIELDS:
            gain_value = item.get(opts.sort_by)
            if gain_value is not None:
                window_label = opts.sort_by.replace("stars_", "").replace("_gain", "")
                line += f" (+{gain_value} in {window_label})"
        line += f"  —  {pub_date}"
        print(line)
        print(f"    {primary_url}")
        if repo_url and repo_url != primary_url:
            print(f"    repo: {repo_url}")


if __name__ == "__main__":
    main()
