---
name: trending-ai-papers-control
description: Opens a browser dashboard of trending AI/ML papers and GitHub repos, with filters the user controls themselves (source, sort, date range), then summarizes individual entries on request. Backed by the daily-refreshed bdytx5/pwc-api dataset. Use when someone wants to see trending or popular AI papers, "what's hot in AI research", top papers ranked by star growth, or wants a paper from the dashboard summarized.
---

# Trending AI Papers

Pulls trending AI papers and repos from the `pwc_papers` dataset
(https://github.com/bdytx5/pwc-api, rebuilt daily around 2am UTC) and lets the
user drill into any one of them for a summary.

## The one rule: dashboard first, never a plain list

**Always render the HTML dashboard (`scripts/render_html.py`). Never dump the
papers into the chat as a text list.** The dashboard is the actual
deliverable - it opens in the browser, it's scannable, and it has preview
modals plus in-page filtering that a chat list simply can't offer.

Only fall back to a text list if the user explicitly asks for one, in this
same turn - "list them here", "just show me the titles", "don't open a
browser." That request doesn't carry forward to later turns; go back to the
dashboard by default.

Once it's rendered, just say what you built and where it opened. Don't also
summarize the contents, restate the top few entries, or offer a "quick
preview" - that's exactly the list you were told to avoid producing.

## One-time setup
```
pip install git+https://github.com/bdytx5/pwc-api.git
```
`scripts/fetch_trending.py` fails loudly with the install command if the
package isn't there - don't quietly work around that.

## Workflow

1. **Collect filters from the user** (or fall back to sensible defaults if
   they just say "show me trending papers"):
   Usually you need nothing from them - just build the dashboard. Gain
   window and date range are controls inside the page itself; the user
   drives those once it's open. The options below only apply to
   `fetch_trending.py`, i.e. only when a text list was explicitly requested:
   `source` (`papers`/`repos`), `sort_by` (`stars` or a gain window),
   `date_from`/`date_to`, `top_n`.

2. **Build the dashboard:**
   ```
   python3 scripts/render_html.py
   ```
   Run it with NO arguments. It opens in the browser on its own and renders
   every paper in the pool, which is what makes the in-page date filter and
   gain selector actually usable.

   **Never pass `--top-n`.** It caps how many rows make it onto the page. A
   small value quietly guts the dashboard: the cap keeps the biggest-starred
   papers, which are all old and famous, so filtering to a recent date range
   afterward matches nothing and the page looks broken. There's no reason to
   cap it.

   `render_html.py` doesn't take `--source`, `--sort-by`, `--date-from`, or
   `--date-to`. Gain window and date range are controls INSIDE the page - the
   user adjusts them there; you don't re-render for that.

   `scripts/fetch_trending.py` prints the same data as a plain text list.
   **Only use it when the user explicitly asked for a list in conversation**
   (see the rule above). It isn't the default and isn't a fallback - if the
   dashboard fails, fix that or report it rather than quietly printing a list
   in its place.

3. **Wait for the user to ask about a specific entry** ("summarize #3", "tell
   me about the LongCat one"). Resolve it against the row in the dashboard
   you just built (the same invocation - don't re-run with different
   filters, which could reorder or change results before you summarize).

4. **Summarize on request:**
   - For a paper (`source=papers`), fetch the arxiv abstract page at the
     `arxiv_url` (WebFetch) and summarize from the actual abstract - the
     dataset only carries title/stars/dates, not the abstract, so never
     fabricate a summary from the title alone.
   - For a repo (`source=repos`), fetch the GitHub repo page/README (WebFetch
     on `github_url`) and summarize what it actually does.
   - Keep summaries short (a couple sentences) unless the user asks for more
     depth.

## The HTML view

`scripts/render_html.py` builds a tabbed HTML page (matching the visual style
of Brett's `papers.codes` dashboard - orange banner, blue tab bar, striped
table, PDF/repo preview modals) and opens it in Chrome:

```
python3 scripts/render_html.py [--pwc-feed-size 100] [--no-pwc-feed] [--no-open]
```

- The **Trending** tab renders the ENTIRE pool - every paper, no cap. Each row
  carries all seven star-gain windows, and the **"Star gain over"** dropdown
  in the header re-sorts by whichever window the user picks. Gain acts as a
  sort, never a filter: switching it reorders rows without ever removing any.
- It also adds **Today / This Week / This Month** tabs sourced from
  paperswithcode.co's own public JSON API
  (`https://paperswithcode.co/api/v1/papers/?order_by=date_published&time=...`,
  no key needed - reverse-engineered from their frontend bundle, see
  `scripts/fetch_pwc_feed.py`). These reflect papers as they're published,
  not by star growth. Week/Month are paginated up to `--pwc-feed-size` (100)
  so the in-page date Filter has real depth to work with.
- **In-page Filter** (top-right button): date presets plus a custom range,
  applied only to the *currently visible tab*. Important gotcha: all the
  fetching happens here in Python at build time - the browser CANNOT call the
  API live (CORS blocks a file:// page, confirmed). So the Filter only
  narrows rows already baked into the page; it never fetches more. Since the
  Trending tab now holds the whole pool, a recent-date filter has real papers
  to match against. If it comes back empty, something's wrong - most likely
  someone passed `--top-n`.
- To pull a specific historical date window server-side, use
  `fetch_pwc_feed.py --published-after YYYY-MM-DD --published-before
  YYYY-MM-DD` (the API's real date filter, returns hundreds of rows).
- Prints the output HTML path to stdout; opens it via `open -a "Google
  Chrome"` unless `--no-open` is passed.

## Notes
- Never invent star counts, gain numbers, or dates - they come directly from
  the script's output, which comes directly from the dataset.
- If the user's filter combination returns zero results, say so plainly and
  suggest loosening the date range or top_n rather than quietly substituting
  a different query.
