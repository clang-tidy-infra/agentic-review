#!/usr/bin/env python3
"""Build a static site from reviews/*.md.

Usage: scripts/build_site.py [--out DIR]

Writes index.html (open PRs, queried with authenticated gh), archive.html
(all reviews), individual PR pages, review data and the GitHub userscript.
Requires markdown-it-py (pip install markdown-it-py), a CommonMark renderer,
so nested lists, quotes and code fences render as they do on GitHub.
"""

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import ctit
from review_page import render_review

ROOT = Path(__file__).resolve().parent.parent
USERSCRIPT = ROOT / "userscript" / "agentic-review.user.js"
STYLE = """
body { font: 15px/1.55 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
       max-width: 980px; margin: 0 auto; padding: 24px; color: #1f2328; }
a { color: #0969da; text-decoration: none; } a:hover { text-decoration: underline; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid #d0d7de;
         vertical-align: top; }
th { background: #f6f8fa; }
code { background: #f6f8fa; padding: 1px 4px; border-radius: 4px; font-size: 90%; }
pre { background: #f6f8fa; padding: 12px; overflow-x: auto; border-radius: 6px; }
pre code { padding: 0; }
blockquote { margin: 4px 0 8px; padding: 0 12px; color: #57606a;
             border-left: 3px solid #d0d7de; }
.verdict { display: inline-block; padding: 1px 8px; border-radius: 10px;
           font-size: 12px; font-weight: 600; white-space: nowrap; }
.APPROVE { background: #dafbe1; color: #116329; }
.COMMENT { background: #fff8c5; color: #7d4e00; }
.REQUEST-CHANGES { background: #ffebe9; color: #a40e26; }
nav { margin-bottom: 16px; font-size: 14px; }
.ctit { padding: 12px 16px; margin: 12px 0; border-radius: 8px; background: #f6f8fa; overflow-wrap: anywhere; }
.ctit.alert { background: #fff8c5; border-left: 4px solid #bf8700; }
.ctit summary { cursor: pointer; font-weight: 600; }
.ctit article { margin-top: 8px; }
.ctit strong { color: #9a3412; }
@media (prefers-color-scheme: dark) {
  :root { color-scheme: dark; }
  body { background: #0d1117; color: #f0f6fc; }
  a { color: #79c0ff; }
  th, td, blockquote { border-color: #3d444d; }
  th, pre, .ctit { background: #161b22; }
  code { background: #262c36; }
  pre code { background: transparent; }
  blockquote { color: #b1bac4; }
  .APPROVE { background: #123820; color: #7ee787; }
  .COMMENT, .ctit.alert { background: #352a14; color: #ffdf8b; }
  .REQUEST-CHANGES { background: #481c24; color: #ffa198; }
  .ctit strong { color: #ffb86c; }
}
"""

REVIEW_TABLE = r"""
<style>
.lists { display: flex; gap: 4px; border-bottom: 1px solid #d0d7de; margin-top: 24px; }
.lists a { padding: 8px 14px; color: inherit; border-bottom: 2px solid transparent; }
.lists a[aria-current] { border-color: #fd8c73; font-weight: 600; }
.lists a:hover { background: #f6f8fa; text-decoration: none; }
.search { margin-bottom: 16px; }
.search label { margin-left: 12px; cursor: pointer; white-space: nowrap; }
.fp { position: relative; }
.fp span { display: none; position: absolute; bottom: calc(100% + 8px); left: 50%;
  transform: translateX(-50%); width: 236px; white-space: normal; padding: 8px 12px;
  color: white; background: #25292e; font-size: 13px; border-radius: 6px; }
.fp:hover span, .fp:has(:focus-visible) span { display: block; }
.search input[type=search] { width: min(100%, 380px); padding: 8px 12px; font: inherit;
                border: 1px solid #8c959f; border-radius: 6px; }
.search output { margin-left: 10px; color: #57606a; font-size: 14px; }
.reviews { overflow-x: auto; }
.reviews table { table-layout: fixed; min-width: 780px; }
.reviews th:nth-child(4) { width: 10em; }
.reviews td:nth-child(4) { font-size: 13px; }
.reviews [data-fp=yes] td:nth-child(4) a { color: #805000; font-weight: 600; }
.reviews th:first-child { width: 6em; }
.reviews td:first-child a::after { content: ' ↗'; font-size: 12px; }
.reviews td:nth-child(2) a { display: block; }
.reviews th:nth-child(3) { width: 10em; }
.reviews th:last-child { width: 8em; }
.reviews td:nth-child(2) { overflow-wrap: anywhere; }
.reviews td:last-child { white-space: nowrap; }
th button { border: 0; padding: 0; background: none; cursor: pointer;
            font: inherit; color: inherit; white-space: nowrap; }
th button:hover, th[aria-sort] button { color: #0969da; }
th button::after { content: ' ↕'; color: #57606a; }
th[aria-sort=ascending] button::after { content: ' ↑'; color: inherit; }
th[aria-sort=descending] button::after { content: ' ↓'; color: inherit; }
@media (prefers-color-scheme: dark) {
  .lists { border-color: #3d444d; }
  .lists a:hover { background: #21262d; }
  .search input[type=search] { background: #0d1117; color: inherit; border-color: #6e7681; }
  .search input::placeholder, .search output, th button::after { color: #b1bac4; }
  .fp span { background: #e6edf3; color: #0d1117; }
  .reviews [data-fp=yes] td:nth-child(4) a { color: #ffdf8b; }
  th button:hover, th[aria-sort] button { color: #79c0ff; }
}
</style>
<nav class="lists" aria-label="Review lists">
  <a href="index.html"{open}>Open PRs</a>
  <a href="archive.html"{archive}>All reviews</a>
</nav>
<div class="search" hidden>
  <input type="search" aria-label="Search by PR number, title or GitHub URL"
         placeholder="Search by PR number, title or GitHub URL">
  {review_filter}
  <label class="fp"><input type="checkbox" id="fp" aria-describedby="fp-help"> Has AI FP
    <span role="tooltip" id="fp-help">AI flagged possible false positives in CTIT. Excludes outdated runs.</span>
  </label>
  <output></output>
</div>
<div class="reviews">
<table>
  <thead><tr><th>GitHub</th><th>Review / CTIT report</th><th>Verdict</th><th>CTIT</th>
    <th aria-sort="descending">Last update</th></tr></thead>
  <tbody>{rows}</tbody>
</table>
</div>
<script type="module">
const search = document.querySelector('.search');
const input = search.querySelector('[type=search]');
const fp = document.querySelector('#fp');
const reviewed = document.querySelector('#reviewed');
const otherList = document.querySelector('.lists a:not([aria-current])');
const params = new URLSearchParams(location.search);
input.value = params.get('q') || '';
fp.checked = params.has('fp');
if (reviewed) reviewed.checked = params.has('reviewed');
const table = document.querySelector('.reviews table');
const body = table.tBodies[0];
const rows = Array.from(body.rows);

function filterReviews() {
  const text = input.value.trim();
  const url = text.match(/^https?:\/\/github\.com\/llvm\/llvm-project\/pull\/(\d+)(?:[/?#]|$)/i);
  const query = text.toLowerCase();
  let matches = 0;
  for (const row of rows) {
    const number = row.cells[0].textContent;
    const found = url ? number === '#' + url[1] : number.includes(query) ||
                  row.cells[1].textContent.toLowerCase().includes(query);
    row.hidden = (fp.checked && row.dataset.fp !== 'yes') ||
                 (reviewed?.checked && !row.querySelector('.verdict')) || !found;
    if (!row.hidden) matches++;
  }
  search.querySelector('output').textContent = !query && !fp.checked && !reviewed?.checked ? '' :
    matches ? `${matches} of ${rows.length}` : 'No matching PRs';
  const next = new URL(otherList.href);
  next.search = '';
  if (text) next.searchParams.set('q', url ? url[1] : text);
  if (fp.checked) next.searchParams.set('fp', '1');
  if (reviewed?.checked ?? params.has('reviewed')) next.searchParams.set('reviewed', '1');
  otherList.href = next.href;
}

search.hidden = false;
input.addEventListener('input', filterReviews);
fp.addEventListener('change', filterReviews);
reviewed?.addEventListener('change', filterReviews);
filterReviews();

const collator = new Intl.Collator('en', {numeric: true});
for (const column of [0, 2, 4]) {
  const header = table.tHead.rows[0].cells[column];
  const button = document.createElement('button');
  button.textContent = header.textContent;
  header.replaceChildren(button);
  button.addEventListener('click', () => {
    const ascending = header.getAttribute('aria-sort') !== 'ascending';
    table.querySelector('[aria-sort]').removeAttribute('aria-sort');
    header.setAttribute('aria-sort', ascending ? 'ascending' : 'descending');
    rows.sort((a, b) => {
      const order = collator.compare(a.cells[column].textContent,
                                     b.cells[column].textContent);
      if (order) return ascending ? order : -order;
      return collator.compare(b.cells[0].textContent, a.cells[0].textContent);
    });
    body.replaceChildren(...rows);
  });
}
</script>
"""


def review_table(rows, *, archive):
    current = ' aria-current="page"'
    review_filter = '<label><input type="checkbox" id="reviewed"> Has review</label>'
    return (REVIEW_TABLE.replace('{open}', '' if archive else current)
            .replace('{archive}', current if archive else '')
            .replace('{review_filter}', '' if archive else review_filter)
            .replace('{rows}', ''.join(rows)))


def load(path):
    """Front matter dict and Markdown body of a review file."""
    text = path.read_text()
    _, front, body = text.split("---\n", 2)
    meta = {}
    for line in front.splitlines():
        key, _, value = line.partition(":")
        value = value.strip()
        meta[key.strip()] = json.loads(value) if value.startswith('"') else value
    return meta, body


def badge(verdict):
    return (f'<span class="verdict {verdict.replace(" ", "-")}">'
            f"{html.escape(verdict)}</span>")


def page(title, body):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{STYLE}</style></head>"
            f"<body>{body}</body></html>\n")


def open_prs(numbers):
    """Require a known state or an explicit per-PR NOT_FOUND for every lookup."""
    opened = set()
    for start in range(0, len(numbers), 50):
        batch = numbers[start:start + 50]
        fields = " ".join(f"p{n}: pullRequest(number: {n}) {{ state }}" for n in batch)
        query = '{ repository(owner: "llvm", name: "llvm-project") { ' + fields + ' } }'
        try:
            response = json.loads(subprocess.check_output(
                ["gh", "api", "graphql", "-f", f"query={query}"], timeout=90))
        except subprocess.CalledProcessError as exc:
            # gh exits 1 even when GraphQL returns data alongside field errors.
            if exc.returncode != 1 or not exc.output:
                raise
            response = json.loads(exc.output)
            if not response.get("errors"):
                raise

        repository = (response.get("data") or {}).get("repository")
        if not isinstance(repository, dict):
            raise ValueError(f"GitHub repository lookup failed: {response.get('errors')}")
        missing = {("repository", f"p{n}"): n for n in batch if repository.get(f"p{n}") is None}
        unavailable = set()
        for error in response.get("errors") or []:
            n = missing.get(tuple(error.get("path", [])))
            if error.get("type") != "NOT_FOUND" or n is None:
                raise ValueError(f"GitHub PR lookup failed: {error}")
            unavailable.add(n)
        for n in batch:
            if n in unavailable:
                print(f"Warning: GitHub could not find PR #{n}; omitting it from the homepage.",
                      file=sys.stderr)
                continue
            state = (repository.get(f"p{n}") or {}).get("state")
            if state == "OPEN":
                opened.add(n)
            elif state not in ("CLOSED", "MERGED"):
                raise ValueError(f"Missing or unknown GitHub state for PR #{n}: {state}")
    return opened


def critical_examples(run):
    items = []
    for example in run.get('new_examples', []):
        source = html.escape(f"{example['project']}/{example['file']}:{example['line']}:{example['column']}")
        url = example.get('url')
        if isinstance(url, str) and url.startswith('https://github.com/'):
            source = f'<a href="{html.escape(url)}">{source}</a>'
        items.append(f'<li>{source}: {html.escape(example["message"])}</li>')
    if not items:
        return ''
    return ('<details><summary>Inspect Critical candidates</summary><ul>'
            + ''.join(items) + '</ul></details>')


def ctit_links(run):
    report = f'<a href="{ctit.SITE}{run["report"]}">{html.escape(run["check"])}</a>'
    match = re.fullmatch(r'run/pr-\d+-(\d+)-(\d+)-[\w.-]+\.html', run['report'])
    if not match:
        return report
    run_id, attempt = match.groups()
    url = f'https://github.com/clang-tidy-infra/CTIT/actions/runs/{run_id}/attempts/{attempt}'
    return f'{report} · <a href="{url}">GitHub Actions ↗</a>'


def ctit_summary(runs, current, reviewed):
    if not runs:
        return '', '—', False
    matching = [r for r in runs if ctit.match(r, current) == 'match']
    selected = matching or runs[:1]
    outdated = ctit.match(selected[0], current) == 'outdated'
    alert = not outdated and any(r['fp'] for r in selected)
    labels, articles = [], []
    for r in selected:
        label = [f"{r['fp']} AI FP"]
        if not r['warnings'] and r['complete']:
            label = ['No warnings']
        if not matching:
            label.append('Outdated' if outdated else 'Patch unverified')
        if not r['complete']:
            label.append('Incomplete')
        if r['unclassified']:
            label.append(f"{r['unclassified']} unclassified")
        if not r.get('baseline'):
            label.append('No baseline')
        elif r['comparable'] != r['project_count'] or not r['comparable']:
            label.append('Incomplete baseline')
        if r['existing']:
            label.append(f"{r['existing']} existing")
        if r['new']:
            label.append(f"{r['new']} new" + (' · Critical candidates' if matching and r['complete'] else ''))
        labels.append(' · '.join(label))
        groups = ' · '.join(f'{html.escape(name)} ({html.escape(str(count))})'
                            for name, count in r['groups'].items())
        review = ctit.match(r, reviewed)
        examples = critical_examples(r) if matching and r['complete'] else ''
        articles.append(f'<article>{ctit_links(r)}'
                        f' · <strong>{labels[-1]}</strong><br>{groups} '
                        f'<div>Current patch at build: {ctit.match(r, current)} · Reviewed patch: {review}</div>{examples}</article>')
    history = ''.join(f'<li>{ctit_links(r)}'
                      f' · {r["fp"]} AI FP · Current: {ctit.match(r, current)} · Reviewed: {ctit.match(r, reviewed)}</li>'
                      for r in runs if r not in selected)
    heading = 'Check possible false positives' if alert else 'Run details'
    panel = (f'<details id="ctit" class="ctit{" alert" if alert else ""}"{" open" if alert else ""}>'
             f'<summary>CTIT · {heading}</summary>{"".join(articles)}'
             + (f'<details><summary>Other patches</summary><ul>{history}</ul></details>' if history else '')
             + '</details>')
    return panel, '<br>'.join(labels), alert


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "_site"))
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    reviews = [load(p) for p in (ROOT / "reviews").glob("*.md")]
    reviews.sort(key=lambda r: (r[0]["reviewed_at"], int(r[0]["pr"])),
                 reverse=True)

    index = ctit.fetch()
    reviewed = {int(meta['pr']) for meta, _ in reviews}
    opened = open_prs(sorted(reviewed.union(map(int, index))))
    unreviewed = opened - reviewed
    pages = reviews + [({'pr': str(n), 'title': index[str(n)][0]['check'],
                         'url': f'https://github.com/llvm/llvm-project/pull/{n}'}, '')
                       for n in sorted(unreviewed, reverse=True) if index[str(n)]]
    numbers = [m['pr'] for m, _ in pages if index.get(m['pr'])]
    with ThreadPoolExecutor(max_workers=5) as pool:
        current = dict(zip(numbers, pool.map(ctit.patch_hash, numbers)))
    rows = []
    archive = []
    for meta, body in pages:
        number, title = meta["pr"], meta["title"]
        panel, label, alert = ctit_summary(index.get(number), current.get(number), meta.get('patch_sha256'))
        cell = f'<a href="{number}.html#ctit">{label}</a>' if panel else '—'
        if body:
            review = json.loads((ROOT / f'reviews/json/{number}.json').read_text())
            content = render_review(review, body, badge(review['verdict']))
        else:
            content = f'<h1>PR #{number}: {html.escape(title)}</h1><p>No review yet.</p>'
        nav = (f'<nav><a href="index.html">&larr; Open PRs</a> &middot; '
               '<a href="archive.html">All reviews</a> &middot; '
               f'<a href="{meta["url"]}">PR #{number} on GitHub</a></nav>')
        (out / f"{number}.html").write_text(
            page(f"#{number} {title}", nav + panel + content))
        row = (
            f'<tr data-fp="{"yes" if alert else "no"}"><td><a href="{meta["url"]}" title="Open PR on GitHub">#{number}</a></td>'
            f'<td><a href="{number}.html" title="{"Read review" if body else "View CTIT results"}">{html.escape(title)}</a></td>'
            f'<td>{badge(meta["verdict"]) if body else "No review yet"}</td><td>{cell}</td>'
            f'<td>{meta.get("reviewed_at", "")}</td></tr>')
        if int(number) in opened:
            rows.append(row)
        if body:
            archive.append(row)

    intro = (
        "<h1>clang-tidy PR reviews</h1>"
        "<h2>Add the review button to GitHub</h2>"
        '<p>Install <a href="https://violentmonkey.github.io/get-it/">Violentmonkey</a>, '
        f'then <a href="{USERSCRIPT.name}">install the userscript</a>.</p>'
        "<p>On a reviewed PR, click <b>AI Review</b> under the title for the full review "
        "or open <b>Files changed</b> to read comments next to the code.</p>")
    (out / "index.html").write_text(page("clang-tidy PR reviews", intro + review_table(rows, archive=False)))
    (out / "archive.html").write_text(page("All clang-tidy reviews", intro + review_table(archive, archive=True)))

    # Read by the userscript to find which PRs have a review.
    (out / "reviews.json").write_text(json.dumps([
        {"number": int(meta["pr"]), "title": meta["title"],
         "verdict": meta["verdict"], "url": f'{meta["pr"]}.html',
         "pr_url": meta["url"], "updated": meta["reviewed_at"],
         "head_sha": meta["head_sha"], **({'patch_sha256': meta['patch_sha256']}
                                        if 'patch_sha256' in meta else {})} for meta, _ in reviews], indent=1))
    shutil.copy(USERSCRIPT, out / USERSCRIPT.name)
    shutil.copy(ROOT / "review.schema.json", out)
    structured = out / "reviews/json"
    structured.mkdir(parents=True, exist_ok=True)
    for path in (ROOT / "reviews/json").glob("*.json"):
        shutil.copy(path, structured)


if __name__ == "__main__":
    main()
