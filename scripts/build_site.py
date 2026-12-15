#!/usr/bin/env python3
"""Build a static site from reviews/*.md.

Usage: scripts/build_site.py [--out DIR] [--readme]

Writes DIR/index.html (open PRs, queried with authenticated gh) and DIR/<number>.html
(one page per review), plus reviews.json and the userscript from
userscript/ for the GitHub review button. With --readme, also rewrites the
review table in README.md, which GitHub renders on the repository page.
Requires markdown-it-py (pip install markdown-it-py), a CommonMark renderer,
so nested lists, quotes and code fences render as they do on GitHub.
"""

import argparse
import html
import json
import re
import shutil
import subprocess
from pathlib import Path

from markdown_it import MarkdownIt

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
"""

REVIEW_TABLE = """
<style>
.search { margin-bottom: 16px; }
.search input { width: min(100%, 380px); padding: 8px 12px; font: inherit;
                border: 1px solid #8c959f; border-radius: 6px; }
.search output { margin-left: 10px; color: #57606a; font-size: 14px; }
.reviews { overflow-x: auto; }
.reviews table { table-layout: fixed; min-width: 610px; }
.reviews th:first-child { width: 5em; }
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
</style>
<div class="search" hidden>
  <input type="search" aria-label="Search by PR number or title"
         placeholder="Search by PR number or title">
  <output></output>
</div>
<div class="reviews">
<table>
  <thead><tr><th>PR</th><th>Title</th><th>Verdict</th>
    <th aria-sort="descending">Last update</th></tr></thead>
  <tbody>{rows}</tbody>
</table>
</div>
<script type="module">
const search = document.querySelector('.search');
const input = search.querySelector('input');
const table = document.querySelector('.reviews table');
const body = table.tBodies[0];
const rows = Array.from(body.rows);

function filterReviews() {
  const query = input.value.trim().toLowerCase();
  let matches = 0;
  for (const row of rows) {
    row.hidden = !row.cells[0].textContent.includes(query) &&
                 !row.cells[1].textContent.toLowerCase().includes(query);
    if (!row.hidden) matches++;
  }
  search.querySelector('output').textContent = !query ? '' :
    matches ? `${matches} of ${rows.length}` : 'No matching reviews';
}

search.hidden = false;
input.addEventListener('input', filterReviews);
filterReviews();

const collator = new Intl.Collator('en', {numeric: true});
for (const column of [0, 2, 3]) {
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
    """Require a complete snapshot before replacing the published index."""
    opened = set()
    for start in range(0, len(numbers), 50):
        batch = numbers[start:start + 50]
        fields = " ".join(f"p{n}: pullRequest(number: {n}) {{ state }}" for n in batch)
        query = '{ repository(owner: "llvm", name: "llvm-project") { ' + fields + ' } }'
        response = json.loads(subprocess.check_output(
            ["gh", "api", "graphql", "-f", f"query={query}"], timeout=90))
        if response.get("errors"):
            raise ValueError(f"GitHub PR lookup failed: {response['errors']}")
        repository = response["data"]["repository"]
        for n in batch:
            state = (repository.get(f"p{n}") or {}).get("state")
            if state == "OPEN":
                opened.add(n)
            elif state not in ("CLOSED", "MERGED"):
                raise ValueError(f"Missing or unknown GitHub state for PR #{n}: {state}")
    return opened


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "_site"))
    parser.add_argument("--readme", action="store_true")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    reviews = [load(p) for p in (ROOT / "reviews").glob("*.md")]
    reviews.sort(key=lambda r: (r[0]["reviewed_at"], int(r[0]["pr"])),
                 reverse=True)

    opened = open_prs([int(meta["pr"]) for meta, _ in reviews])
    rows = []
    for meta, body in reviews:
        number, title = meta["pr"], meta["title"]
        content = MarkdownIt("commonmark").enable("table").render(body)
        nav = (f'<nav><a href="index.html">&larr; Open PRs</a> &middot; '
               f'<a href="{meta["url"]}">PR #{number} on GitHub</a></nav>')
        (out / f"{number}.html").write_text(
            page(f"#{number} {title}", nav + content))
        if int(number) not in opened:
            continue
        rows.append(
            f'<tr><td><a href="{meta["url"]}">#{number}</a></td>'
            f'<td><a href="{number}.html">{html.escape(title)}</a></td>'
            f'<td>{badge(meta["verdict"])}</td>'
            f'<td>{meta["reviewed_at"]}</td></tr>')

    (out / "index.html").write_text(page("clang-tidy PR reviews", (
        "<h1>clang-tidy PR reviews</h1>"
        f"<p>Open pull requests with reviews: <strong>{len(rows)}</strong>. "
        '<a href="https://github.com/clang-tidy-infra/agentic-review#reviews">'
        "All reviews, including closed and merged PRs</a></p>"
        + REVIEW_TABLE.replace("{rows}", "".join(rows)) +
        "<h2>Review button on GitHub</h2><ol>"
        '<li>Install <a href="https://violentmonkey.github.io/get-it/">'
        "Violentmonkey</a>.</li>"
        f'<li>Open <a href="{USERSCRIPT.name}">{USERSCRIPT.name}</a> and click'
        " <b>Install</b>.</li></ol>"
        "<p>Open <b>Files changed</b> on a reviewed PR to see local comments."
        " <b>Copy suggested comment</b> copies only the draft shown in the card."
        " The script never posts to GitHub.</p>")))

    # Read by the userscript to find which PRs have a review.
    (out / "reviews.json").write_text(json.dumps([
        {"number": int(meta["pr"]), "title": meta["title"],
         "verdict": meta["verdict"], "url": f'{meta["pr"]}.html',
         "pr_url": meta["url"], "updated": meta["reviewed_at"],
         "head_sha": meta["head_sha"]} for meta, _ in reviews], indent=1))
    shutil.copy(USERSCRIPT, out / USERSCRIPT.name)
    shutil.copy(ROOT / "review.schema.json", out)
    structured = out / "reviews/json"
    structured.mkdir(parents=True, exist_ok=True)
    for path in (ROOT / "reviews/json").glob("*.json"):
        shutil.copy(path, structured)

    if args.readme:
        table = ["| PR | Title | Verdict | Last update |", "|---|---|---|---|"]
        for meta, _ in reviews:
            title = meta["title"].replace("|", "\\|")
            table.append(f'| [#{meta["pr"]}]({meta["url"]}) | '
                         f'[{title}](reviews/{meta["pr"]}.md) | '
                         f'{meta["verdict"]} | {meta["reviewed_at"]} |')
        readme = ROOT / "README.md"
        start, end = "<!-- reviews:start -->", "<!-- reviews:end -->"
        text = readme.read_text()
        readme.write_text(re.sub(f"(?s){start}.*{end}",
                                 lambda _: "\n".join([start, *table, end]), text))


if __name__ == "__main__":
    main()
