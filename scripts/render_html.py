#!/usr/bin/env python3
"""
Builds a tabbed HTML page of trending AI papers, styled after Brett's
papers.codes dashboard (see /home/brett/Desktop/pwc/build_site.py on wgssh),
and opens it in Chrome.

Tabs:
  - Trending : bdytx5/pwc-api dataset. Each paper carries star-gain numbers
               for every window (3d/7d/14d/30d/60d/90d/180d). A "Star gain
               over" selector re-ranks the list by the chosen window,
               client-side. Ranking is by star gain, independent of publish
               date.
  - Today / This Week / This Month : newest papers by publish date, from
               paperswithcode.co's public JSON API (see fetch_pwc_feed.py).

The header "Filter" button opens the original papers.codes date-range modal
(Quick Presets / Select Year / Custom Range). It filters the currently
active tab by *publication date*, and composes with the gain-window
selector on the Trending tab.

Usage:
  python3 render_html.py [--top-n N] [--pwc-feed-size 100] [--no-pwc-feed]
      [--out /path/out.html] [--no-open]
"""
import argparse
import os
import subprocess
import sys
import tempfile
import webbrowser
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from pwc_papers import search
except ImportError:
    print("[ERROR] pwc_papers not installed. Run: pip install git+https://github.com/bdytx5/pwc-api.git",
          file=sys.stderr)
    sys.exit(1)

from fetch_pwc_feed import fetch_feed

# (label, gain-field, data-attr suffix)
GAIN_WINDOWS = [
    ("3d", "stars_3d_gain", "3d"),
    ("7d", "stars_7d_gain", "7d"),
    ("14d", "stars_14d_gain", "14d"),
    ("30d", "stars_30d_gain", "30d"),
    ("60d", "stars_60d_gain", "60d"),
    ("90d", "stars_90d_gain", "90d"),
    ("180d", "stars_180d_gain", "180d"),
]
DEFAULT_GAIN_WINDOW = "7d"
# Papers this recent are never dropped by the --top-n page cap.
RECENT_KEEP_DAYS = 180

CALENDAR_ICON_SVG = (
    "<svg class='btn-icon' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
    "stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
    "<rect x='3' y='4' width='18' height='18' rx='2'/><line x1='16' y1='2' x2='16' y2='6'/>"
    "<line x1='8' y1='2' x2='8' y2='6'/><line x1='3' y1='10' x2='21' y2='10'/></svg>"
)

PAGE_STYLE = """
body { font-family: Arial, sans-serif; background: #f9f9f9; margin: 0; padding: 0; }
.update-banner { background: #ff6600; color: white; padding: 8px 20px; text-align: center; font-size: 13px; border-bottom: 1px solid #e65c00; }
.update-banner strong { font-weight: bold; }
.main-wrapper { padding: 20px; }
.container { max-width: 1200px; margin: auto; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
h1 { text-align: center; margin-bottom: 10px; color: #333; }
.subtitle { text-align: center; color: #666; margin-top: -10px; font-size: 14px; margin-bottom: 20px; }
.header-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; gap: 10px; flex-wrap: wrap; }
.header-controls { display: inline-flex; align-items: center; gap: 14px; }
.tabs { display: flex; justify-content: center; gap: 5px; flex-wrap: wrap; flex: 1; }
.tab { padding: 10px 20px; background: #eee; cursor: pointer; border-radius: 4px; transition: background 0.2s; }
.tab:hover { background: #ddd; }
.tab.active { background: #0645AD; color: white; }
.tab-content { display: none; }
.btn-icon { width: 15px; height: 15px; flex-shrink: 0; }
.filter-toggle-btn { display: inline-flex; align-items: center; gap: 7px; padding: 10px 18px; background: #0645AD; color: white; border: none; cursor: pointer; border-radius: 4px; font-size: 14px; font-weight: bold; }
.filter-toggle-btn:hover { background: #053d8c; }
.clear-filter-btn { padding: 10px 18px; background: #dc3545; color: white; border: none; cursor: pointer; border-radius: 4px; font-size: 14px; font-weight: bold; display: none; }
.clear-filter-btn:hover { background: #c82333; }
.clear-filter-btn.active { display: inline-block; }
.modal { display: none; position: fixed; z-index: 1000; left: 0; top: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); }
.modal-content { background: white; margin: 10% auto; padding: 25px; border-radius: 8px; width: 500px; max-width: 90%; box-shadow: 0 4px 6px rgba(0,0,0,0.3); }
.modal-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.modal-title { font-size: 20px; font-weight: bold; color: #333; }
.close-btn { font-size: 28px; font-weight: bold; color: #999; cursor: pointer; border: none; background: none; }
.close-btn:hover { color: #333; }
.filter-section { margin-bottom: 20px; }
.filter-label { display: block; font-weight: bold; color: #555; margin-bottom: 8px; }
.preset-buttons { display: flex; gap: 8px; flex-wrap: wrap; }
.preset-btn { padding: 8px 16px; background: white; border: 1px solid #ccc; cursor: pointer; border-radius: 4px; transition: all 0.2s; }
.preset-btn:hover { background: #e8e8e8; }
.preset-btn.active { background: #0645AD; color: white; border-color: #0645AD; }
.gain-wrap { display: inline-flex; align-items: center; gap: 8px; margin-right: 4px; font-size: 13px; color: #555; font-weight: bold; vertical-align: middle; }
.gain-select { padding: 10px 12px; border: 1px solid #0645AD; background: white; color: #0645AD; border-radius: 4px; font-size: 14px; font-weight: bold; cursor: pointer; height: 40px; }
.gain-select:hover { background: #f0f4fb; }
.gain-select:focus { outline: 2px solid #0645AD; outline-offset: 1px; }
.year-select { width: 100%; padding: 8px; border: 1px solid #ccc; border-radius: 4px; font-size: 14px; }
.custom-inputs { display: flex; gap: 15px; margin-top: 10px; }
.custom-inputs label { display: flex; flex-direction: column; flex: 1; }
.custom-inputs input { padding: 8px; border: 1px solid #ccc; border-radius: 4px; margin-top: 5px; }
.modal-actions { display: flex; gap: 10px; justify-content: flex-end; margin-top: 25px; }
.apply-btn { padding: 10px 20px; background: #28a745; color: white; border: none; cursor: pointer; border-radius: 4px; font-weight: bold; }
.apply-btn:hover { background: #218838; }
.clear-btn { padding: 10px 20px; background: #dc3545; color: white; border: none; cursor: pointer; border-radius: 4px; }
.clear-btn:hover { background: #c82333; }
table { border-collapse: collapse; width: 100%; }
th, td { padding: 10px 8px; border-bottom: 1px solid #ddd; text-align: left; }
th { background: #eee; font-weight: bold; position: sticky; top: 0; }
tr:hover { background: #f9f9f9; }
a { text-decoration: none; color: #0645AD; }
a:hover { text-decoration: underline; }
.icon-btn { background: none; border: 1px solid #ddd; cursor: pointer; font-size: 11px; padding: 2px 6px; margin: 0 2px; border-radius: 3px; transition: all 0.2s; color: #666; font-weight: normal; }
.icon-btn:hover { background: #f0f0f0; border-color: #999; color: #333; }
.download-btn { background: #0645AD; color: white; border-color: #0645AD; font-size: 12px; }
.download-btn:hover { background: #053d8c; border-color: #053d8c; }
.view-btn { display: inline-flex; align-items: center; justify-content: center; padding: 3px 5px; }
.code-btn { font-family: monospace; font-size: 11px; }
.preview-modal { display: none; position: fixed; z-index: 2000; left: 0; top: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.8); }
.preview-modal-content { background: white; margin: 2% auto; padding: 0; border-radius: 8px; width: 90%; height: 90%; box-shadow: 0 4px 6px rgba(0,0,0,0.3); display: flex; flex-direction: column; }
.preview-modal-header { display: flex; justify-content: space-between; align-items: center; padding: 15px 20px; border-bottom: 1px solid #ddd; }
.preview-modal-title { font-size: 16px; font-weight: bold; color: #333; }
.preview-modal-close { font-size: 28px; font-weight: bold; color: #999; cursor: pointer; border: none; background: none; }
.preview-modal-close:hover { color: #333; }
.preview-iframe { width: 100%; height: 100%; border: none; flex: 1; }
.empty-state td { padding: 30px; text-align: center; color: #888; }
"""

PAGE_SCRIPT = """
let dateFrom = null, dateTo = null;

function showTab(tabId) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.style.display = 'none');
    document.getElementById(tabId).style.display = 'block';
    document.getElementById(tabId + '-tab').classList.add('active');
    renderActiveTab();
}

function inRange(pub) {
    if (!dateFrom || !dateTo || pub === 'unknown date' || pub === '') return true;
    return pub >= dateFrom && pub <= dateTo;
}

function setEmptyState(tabContent, visible) {
    const table = tabContent.querySelector('table');
    let emptyRow = tabContent.querySelector('tr.empty-state');
    if (visible === 0 && dateFrom && dateTo) {
        if (!emptyRow) {
            emptyRow = document.createElement('tr');
            emptyRow.className = 'empty-state';
            const cols = tabContent.querySelectorAll('th').length || 6;
            const msg = 'No papers published between ' + dateFrom + ' and ' + dateTo + ' on this tab.';
            emptyRow.innerHTML = '<td colspan="' + cols + '">' + msg + '</td>';
            table.appendChild(emptyRow);
        }
        emptyRow.style.display = '';
    } else if (emptyRow) {
        emptyRow.style.display = 'none';
    }
}

function filterTable(tabContent) {
    const rows = tabContent.querySelectorAll('tr[data-published]');
    let shown = 0;
    rows.forEach(row => {
        if (inRange(row.getAttribute('data-published'))) {
            row.style.display = '';
            row.querySelector('td:first-child').textContent = ++shown;
        } else {
            row.style.display = 'none';
        }
    });
    setEmptyState(tabContent, shown);
}

function renderActiveTab() {
    const active = document.querySelector('.tab-content:not([style*="display: none"])');
    if (active) filterTable(active);
}

// ---- Date-range filter modal (original papers.codes UI) ----
function openFilterModal() { document.getElementById('filterModal').style.display = 'block'; }
function closeFilterModal() { document.getElementById('filterModal').style.display = 'none'; }

function selectPreset(days, btn) {
    document.querySelectorAll('.preset-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById('year-select').value = '';
    document.getElementById('date-from').value = '';
    document.getElementById('date-to').value = '';
}
function selectYear() {
    document.querySelectorAll('.preset-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('date-from').value = '';
    document.getElementById('date-to').value = '';
}

function applyFilter() {
    dateFrom = null; dateTo = null;
    const activePreset = document.querySelector('.preset-btn.active');
    if (activePreset) {
        const days = parseInt(activePreset.dataset.days);
        const today = new Date();
        const from = new Date();
        from.setDate(today.getDate() - days);
        dateFrom = from.toISOString().split('T')[0];
        dateTo = today.toISOString().split('T')[0];
    }
    const yearSelect = document.getElementById('year-select');
    if (yearSelect.value) { dateFrom = yearSelect.value + '-01-01'; dateTo = yearSelect.value + '-12-31'; }
    const cf = document.getElementById('date-from').value, ct = document.getElementById('date-to').value;
    if (cf || ct) { dateFrom = cf || '1900-01-01'; dateTo = ct || '2100-12-31'; }

    renderActiveTab();
    document.getElementById('clearFilterBtn').classList.toggle('active', !!(dateFrom && dateTo));
    closeFilterModal();
}


function clearFilter() {
    document.querySelectorAll('.preset-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('year-select').value = '';
    document.getElementById('date-from').value = '';
    document.getElementById('date-to').value = '';
    document.getElementById('clearFilterBtn').classList.remove('active');
    dateFrom = null; dateTo = null;
    renderActiveTab();
    if (document.getElementById('filterModal').style.display === 'block') closeFilterModal();
}

function showPDFPreview(arxivUrl) {
    const modal = document.getElementById('previewModal');
    document.getElementById('previewTitle').textContent = 'PDF Preview';
    document.getElementById('previewIframe').src = arxivUrl.replace('/abs/', '/pdf/') + '.pdf';
    modal.style.display = 'block';
}
function showRepoPreview(githubUrl) {
    const modal = document.getElementById('previewModal');
    document.getElementById('previewTitle').textContent = 'GitHub Repo Preview (github1s)';
    document.getElementById('previewIframe').src = githubUrl.replace('github.com', 'github1s.com');
    modal.style.display = 'block';
}
function closePreviewModal() {
    document.getElementById('previewIframe').src = '';
    document.getElementById('previewModal').style.display = 'none';
}
window.onclick = function(event) {
    if (event.target === document.getElementById('previewModal')) closePreviewModal();
    if (event.target === document.getElementById('filterModal')) closeFilterModal();
}
"""


def esc(value):
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def title_cell(title, arxiv_url):
    cell_html = f"<a href='{esc(arxiv_url)}' target='_blank'>{esc(title)}</a>"
    if "arxiv.org/abs/" in arxiv_url:
        pdf_url = arxiv_url.replace("/abs/", "/pdf/") + ".pdf"
        cell_html += (
            f" <a href='{esc(pdf_url)}' download title='Download PDF'>"
            f"<button class='icon-btn download-btn'>Download</button></a>"
            f" <button class='icon-btn view-btn' onclick=\"showPDFPreview('{esc(arxiv_url)}')\" "
            f"title='Preview PDF'>Preview</button>"
        )
    return cell_html


def repo_cell(github_url, star_count=None):
    if not github_url:
        return "-"
    star_suffix = f" ({star_count:,}★)" if star_count is not None else ""
    return (
        f"<a href='{esc(github_url)}' target='_blank'>Repo{star_suffix}</a> "
        f"<button class='icon-btn code-btn' onclick=\"showRepoPreview('{esc(github_url)}')\" "
        f"title='Preview Repo'>&lt;/&gt;</button>"
    )


GAIN_SORT_SCRIPT = r"""
// --- gain window = a SORT, never a filter -------------------------------
// Rows carry every window as data-g-*, so switching window reorders what is
// already on the page. It never changes which papers are present - that is
// the date filter's job alone.
function sortTrending() {
  var sel = document.getElementById('gain-select');
  if (!sel) return;
  var win = sel.value;
  var table = document.querySelector('#trending table');
  if (!table) return;

  var head = table.querySelector('th:nth-child(5)');
  if (head) head.textContent = win + ' gain';

  var rows = Array.prototype.slice.call(table.querySelectorAll('tr')).filter(function (r) {
    return r.querySelector('td');
  });
  rows.sort(function (a, b) {
    var av = parseInt(a.getAttribute('data-g-' + win) || '0', 10);
    var bv = parseInt(b.getAttribute('data-g-' + win) || '0', 10);
    return bv - av;
  });

  var rank = 1;
  rows.forEach(function (r) {
    var g = parseInt(r.getAttribute('data-g-' + win) || '0', 10);
    var gc = r.querySelector('.gain-cell');
    if (gc) gc.textContent = (g > 0 ? '+' : '') + g;
    table.appendChild(r);                       // reorder in place
    var rc = r.querySelector('.rank-cell');
    // rank only the rows the date filter is currently showing
    if (rc) rc.textContent = (r.style.display === 'none') ? '' : rank++;
  });
}

// Re-rank after the date filter runs, without touching its implementation.
(function () {
  ['renderActiveTab', 'applyFilter', 'clearFilter'].forEach(function (name) {
    var orig = window[name];
    if (typeof orig !== 'function') return;
    window[name] = function () {
      var out = orig.apply(this, arguments);
      try { sortTrending(); } catch (e) {}
      return out;
    };
  });
  // Gain sorting only makes sense on the Trending tab; hide it elsewhere.
  var origShowTab = window.showTab;
  if (typeof origShowTab === 'function') {
    window.showTab = function (name) {
      var out = origShowTab.apply(this, arguments);
      var w = document.getElementById('gainWrap');
      if (w) w.style.display = (name === 'trending') ? '' : 'none';
      return out;
    };
  }
})();
"""


def render_trending_rows(paper_pool, row_cap):
    """Emit EVERY paper in the pool, carrying all gain windows as data-*.

    Membership must not depend on the gain window. Ranking by a gain window
    and then truncating - which this used to do - means the page only ever
    contains papers that happen to be climbing right now, and those skew old
    and famous. Filtering that to "last 30 days" then matches almost nothing,
    which looks broken because it is. The gain window is a SORT, applied in
    the browser; the date filter decides what you see.

    row_cap caps how many rows are written at all (a page-size guard), applied
    after sorting by total stars so the cap drops the most obscure papers
    rather than the most recent ones.
    """
    field_by_suffix = dict((suffix, field) for _, field, suffix in GAIN_WINDOWS)
    ranked = sorted(paper_pool, key=lambda r: int(r.get("stars", 0) or 0), reverse=True)
    if row_cap and row_cap > 0 and len(ranked) > row_cap:
        # Capping by stars alone silently deletes every recent paper - recent
        # papers have not had time to accumulate stars, so they sort last and
        # get cut first. That makes the date filter come up empty and look
        # broken. Keep everything recent unconditionally, then fill the
        # remaining budget with the biggest names.
        recency_cutoff = (datetime.now() - timedelta(days=RECENT_KEEP_DAYS)).strftime("%Y-%m-%d")
        recent_papers = [r for r in ranked if (r.get("date_published") or "") >= recency_cutoff]
        older_papers = [r for r in ranked if (r.get("date_published") or "") < recency_cutoff]
        ranked = recent_papers + older_papers[:max(0, row_cap - len(recent_papers))]
    default_field = field_by_suffix[DEFAULT_GAIN_WINDOW]
    # present in default-window order so the page looks right before any JS runs
    ranked.sort(key=lambda r: int(r.get(default_field, 0) or 0), reverse=True)

    row_html_list = []
    for idx, paper in enumerate(ranked, start=1):
        title = paper.get("title") or "(untitled)"
        star_count = int(paper.get("stars", 0) or 0)
        pub_date = paper.get("date_published") or "unknown date"
        arxiv_url = paper.get("arxiv_url") or ""
        github_url = paper.get("github_url") or ""
        gain_attrs = "".join(
            f" data-g-{suffix}='{int(paper.get(field, 0) or 0)}'"
            for _, field, suffix in GAIN_WINDOWS
        )
        gain_value = int(paper.get(default_field, 0) or 0)
        row_html_list.append(
            f"<tr data-published='{esc(pub_date)}' data-stars='{star_count}'{gain_attrs}>"
            f"<td class='rank-cell'>{idx}</td>"
            f"<td>{title_cell(title, arxiv_url)}</td>"
            f"<td>{repo_cell(github_url)}</td>"
            f"<td>{star_count:,}</td>"
            f"<td class='gain-cell'>{'+' if gain_value > 0 else ''}{gain_value}</td>"
            f"<td>{esc(pub_date)}</td></tr>"
        )
    return "".join(row_html_list)


def render_feed_rows(papers):
    row_html_list = []
    for idx, paper in enumerate(papers, start=1):
        title = paper.get("title") or "(untitled)"
        arxiv_url = paper.get("url_abs") or ""
        pub_date = paper.get("published") or "unknown date"
        repo_list = paper.get("repositories") or []
        github_url = repo_list[0]["url"] if repo_list else ""
        star_count = repo_list[0].get("num_stars") if repo_list else None
        title_html = (title_cell(title, arxiv_url) if "arxiv.org/abs/" in arxiv_url
                      else f"<a href='{esc(arxiv_url)}' target='_blank'>{esc(title)}</a>")
        row_html_list.append(
            f"<tr data-published='{esc(pub_date)}'><td>{idx}</td><td>{title_html}</td>"
            f"<td>{repo_cell(github_url, star_count)}</td><td>{esc(pub_date)}</td></tr>"
        )
    return "".join(row_html_list)


def collect_years(trending_pool, pwc_feeds):
    year_set = set()
    for paper in trending_pool:
        pub_date = paper.get("date_published") or ""
        if len(pub_date) >= 4 and pub_date[:4].isdigit():
            year_set.add(pub_date[:4])
    for papers in pwc_feeds.values():
        for paper in papers:
            pub_date = paper.get("published") or ""
            if len(pub_date) >= 4 and pub_date[:4].isdigit():
                year_set.add(pub_date[:4])
    return sorted(year_set, reverse=True)


def build_html(trending_pool, pwc_feeds, row_cap):
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    tabs_html = '<div class="tab active" id="trending-tab" onclick="showTab(\'trending\')">Trending (papers)</div>'
    contents_html = f"""<div id="trending" class="tab-content" style="display:block">
<table>
<tr><th>Rank</th><th>Title</th><th>GitHub Repo</th><th>Stars</th><th>{DEFAULT_GAIN_WINDOW} gain</th><th>Published</th></tr>
{render_trending_rows(trending_pool, row_cap)}
</table>
</div>"""

    time_labels = {"today": "Today", "week": "This Week", "month": "This Month"}
    for time_key, papers in pwc_feeds.items():
        label = time_labels.get(time_key, time_key)
        tabs_html += f'<div class="tab" id="{time_key}-tab" onclick="showTab(\'{time_key}\')">{esc(label)} (paperswithcode.co)</div>'
        contents_html += f"""<div id="{time_key}" class="tab-content">
<table>
<tr><th>Rank</th><th>Title</th><th>GitHub Repo</th><th>Published</th></tr>
{render_feed_rows(papers)}
</table>
</div>"""

    year_options = "".join(f'<option value="{y}">{y}</option>' for y in collect_years(trending_pool, pwc_feeds))
    gain_options = "".join(
        f'<option value="{suffix}"{" selected" if suffix == DEFAULT_GAIN_WINDOW else ""}>last {suffix}</option>'
        for _, _field, suffix in GAIN_WINDOWS
    )
    full_script = PAGE_SCRIPT + GAIN_SORT_SCRIPT

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>trending_ai_papers</title>
<style>{PAGE_STYLE}</style>
</head>
<body>
<div class="update-banner"><strong>Generated:</strong> {generated_at}</div>
<div class="main-wrapper">
<div class="container">
<h1>trending_ai_papers</h1>
<div class="header-row">
<div class="tabs">{tabs_html}</div>
<div class="header-controls">
<label id="gainWrap" class="gain-wrap">Star gain over
<select id="gain-select" class="gain-select" onchange="sortTrending()">
{gain_options}
</select>
</label>
<button class="filter-toggle-btn" onclick="openFilterModal()">{CALENDAR_ICON_SVG}Filter publish date</button>
<button id="clearFilterBtn" class="clear-filter-btn" onclick="clearFilter()">Clear date filter</button>
</div>
</div>
{contents_html}
</div>
</div>
<div id="filterModal" class="modal">
<div class="modal-content">
<div class="modal-header">
<span class="modal-title">Filter by Publication Date</span>
<button class="close-btn" onclick="closeFilterModal()">&times;</button>
</div>
<div class="filter-section">
<label class="filter-label">Quick Presets:</label>
<div class="preset-buttons">
<button class="preset-btn" data-days="7" onclick="selectPreset(7, this)">Last 7 Days</button>
<button class="preset-btn" data-days="30" onclick="selectPreset(30, this)">Last 30 Days</button>
<button class="preset-btn" data-days="365" onclick="selectPreset(365, this)">Last Year</button>
</div>
</div>
<div class="filter-section">
<label class="filter-label">Select Year:</label>
<select id="year-select" class="year-select" onchange="selectYear()">
<option value="">-- Select a year --</option>
{year_options}
</select>
</div>
<div class="filter-section">
<label class="filter-label">Custom Date Range:</label>
<div class="custom-inputs">
<label>From:<input type="date" id="date-from"></label>
<label>To:<input type="date" id="date-to"></label>
</div>
</div>
<div class="modal-actions">
<button class="clear-btn" onclick="clearFilter()">Clear</button>
<button class="apply-btn" onclick="applyFilter()">Apply Filter</button>
</div>
</div>
</div>
<div id="previewModal" class="preview-modal">
<div class="preview-modal-content">
<div class="preview-modal-header">
<span id="previewTitle" class="preview-modal-title">Preview</span>
<button class="preview-modal-close" onclick="closePreviewModal()">&times;</button>
</div>
<iframe id="previewIframe" class="preview-iframe"></iframe>
</div>
</div>
<script>{full_script}</script>
</body>
</html>
"""


def fetch_trending_pool(stars_pool_size, per_window_pool_size, recent_days=120, recent_n=2000):
    """Build a large, date-diverse pool so the date Filter has real depth:
      - top-N by total stars (covers years well: lots of 2023-2025 papers)
      - union top-M for every gain window (the real top gainers, which drive
        the default ranking)
      - recently-published papers (so filtering to the last days/weeks
        actually surfaces fresh papers, which are too new to be high-star)
    Each result already carries all gain fields."""
    pool_by_key = {}

    def merge(rows):
        for row in rows:
            row_key = row.get("arxiv_url") or row.get("title")
            if row_key:
                pool_by_key[row_key] = row

    print(f"[render_html] fetching top {stars_pool_size} by stars", file=sys.stderr)
    merge(search(source="papers", top_n=stars_pool_size, sort_by="stars"))
    for _label, field, _suffix in GAIN_WINDOWS:
        print(f"[render_html] fetching top {per_window_pool_size} by {field}", file=sys.stderr)
        merge(search(source="papers", top_n=per_window_pool_size, sort_by=field))

    recency_cutoff = (datetime.now() - timedelta(days=recent_days)).strftime("%Y-%m-%d")
    print(f"[render_html] fetching up to {recent_n} papers published since {recency_cutoff}", file=sys.stderr)
    merge(search(source="papers", top_n=recent_n, sort_by="stars", date_from=recency_cutoff))

    print(f"[render_html] trending pool: {len(pool_by_key)} unique papers", file=sys.stderr)
    return list(pool_by_key.values())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--top-n", type=int, default=0,
                     help="Max rows on the Trending tab. 0 (default) = no cap, render "
                          "every paper in the pool. Only set this if the page is too big.")
    parser.add_argument("--pool-by-stars", type=int, default=500,
                     help="Papers fetched by total stars for the trending pool (date coverage)")
    parser.add_argument("--pool-per-window", type=int, default=30,
                     help="Papers fetched per gain window to build the trending pool")
    parser.add_argument("--pwc-feed-size", type=int, default=100,
                     help="Max rows per Week/Month tab from paperswithcode.co (paginated)")
    parser.add_argument("--no-pwc-feed", action="store_true",
                     help="Skip the paperswithcode.co Today/Week/Month tabs")
    parser.add_argument("--out", default=None, help="Output HTML path (default: temp file)")
    parser.add_argument("--no-open", action="store_true", help="Don't launch a browser")
    opts = parser.parse_args()

    trending_pool = fetch_trending_pool(opts.pool_by_stars, opts.pool_per_window)
    if not trending_pool:
        print("No trending results.")
        return

    feed_caps = {"today": max(opts.pwc_feed_size, 30), "week": opts.pwc_feed_size, "month": opts.pwc_feed_size}
    pwc_feeds = {}
    if not opts.no_pwc_feed:
        for time_key in ("today", "week", "month"):
            print(f"[render_html] fetching paperswithcode.co feed time={time_key} (up to {feed_caps[time_key]})", file=sys.stderr)
            try:
                pwc_feeds[time_key] = fetch_feed(time=time_key, max_results=feed_caps[time_key])
                print(f"[render_html] {len(pwc_feeds[time_key])} results for time={time_key}", file=sys.stderr)
            except Exception as exc:
                print(f"[WARN] failed to fetch paperswithcode.co feed for time={time_key}: {exc}", file=sys.stderr)
                pwc_feeds[time_key] = []

    html_output = build_html(trending_pool, pwc_feeds, opts.top_n)

    output_path = opts.out
    if not output_path:
        fd, output_path = tempfile.mkstemp(prefix="trending_ai_papers_", suffix=".html")
        os.close(fd)
    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write(html_output)
    print(f"[render_html] wrote {output_path}", file=sys.stderr)

    if not opts.no_open:
        if sys.platform == "darwin" and os.path.exists("/Applications/Google Chrome.app"):
            subprocess.run(["open", "-a", "Google Chrome", output_path])
        else:
            webbrowser.open(f"file://{output_path}")

    print(output_path)


if __name__ == "__main__":
    main()
