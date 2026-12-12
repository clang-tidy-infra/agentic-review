#!/usr/bin/env python3
"""Find open llvm/llvm-project PRs that add a new clang-tidy check.

Usage: scripts/find_prs.py [--days N] [--reviews-dir DIR]

Searches PRs updated in the last N days (default 2) that are labeled
`clang-tidy` or have "clang-tidy" in the title, keeps only PRs that add a new
check, and compares each PR's head SHA with the one recorded in
reviews/<number>.md. Prints JSON to stdout:

  {"since": ..., "to_review": [...], "skipped": [...]}

Each to_review entry has "action": "full" (no review yet) or "update" (head
changed; "previous_sha" is the SHA the existing review covers).
Requires an authenticated `gh` CLI.
"""

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = "llvm/llvm-project"
TIDY = "clang-tools-extra/clang-tidy/"
CHECK_DOCS = "clang-tools-extra/docs/clang-tidy/checks/"
# ReleaseNotes.rst before the docs moved to Markdown, ReleaseNotes.md after.
RELEASE_NOTES = "clang-tools-extra/docs/ReleaseNotes."


def gh_json(*args):
    out = subprocess.run(["gh", "api", *args], capture_output=True, text=True,
                         check=True).stdout
    # --paginate --slurp returns a list of pages.
    return json.loads(out)


def search(query):
    pages = gh_json("-X", "GET", "search/issues", "--paginate", "--slurp",
                    "-f", f"q={query}", "-f", "per_page=100")
    return [item for page in pages for item in page["items"]]


def pr_files(number):
    pages = gh_json(f"repos/{REPO}/pulls/{number}/files?per_page=100",
                    "--paginate", "--slurp")
    return [f for page in pages for f in page]


def is_heading(lines, i):
    """Markdown `## Title`, or an RST title followed by an underline."""
    return (lines[i].startswith("#") or (
        i + 1 < len(lines) and lines[i].strip() != ""
        and re.fullmatch(r"([=\-^~\"'])\1{3,}", lines[i + 1]) is not None))


def release_notes_adds_new_check(head_sha, notes):
    """True if the patch adds a line inside the "New checks" section."""
    patch = notes.get("patch")
    if not patch:
        return False
    text = subprocess.run(
        ["gh", "api",
         f"repos/{REPO}/contents/{notes['filename']}?ref={head_sha}",
         "-H", "Accept: application/vnd.github.raw"],
        capture_output=True, text=True, check=True).stdout.splitlines()
    start = next((i + 1 for i, row in enumerate(text)
                  if row.lstrip("# ").strip() == "New checks"
                  and is_heading(text, i)), None)
    if start is None:
        return False
    # Skip the RST underline, then stop at the next heading.
    end = next((i for i in range(start + 1, len(text)) if is_heading(text, i)),
               len(text))
    line = 0
    for row in patch.splitlines():
        m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", row)
        if m:
            line = int(m.group(1))
        elif row.startswith("+"):
            if start <= line - 1 < end and row[1:].strip():
                return True
            line += 1
        elif not row.startswith("-"):
            line += 1
    return False


def new_check_signals(pr, files):
    added = [f["filename"] for f in files if f["status"] == "added"]
    sources = [f for f in added if f.startswith(TIDY)
               and f.endswith("Check.cpp") and "/test/" not in f]
    docs = [f for f in added if f.startswith(CHECK_DOCS)
            and f.endswith((".rst", ".md"))]
    notes = next((f for f in files if f["filename"].startswith(RELEASE_NOTES)),
                 None)
    in_notes = bool(notes) and release_notes_adds_new_check(
        pr["head"]["sha"], notes)
    return {"added_check_sources": sources, "added_check_docs": docs,
            "release_notes_new_checks": in_notes}


def recorded_sha(path):
    if not path.exists():
        return None
    m = re.search(r"^head_sha:\s*(\w+)", path.read_text(), re.M)
    return m.group(1) if m else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=2)
    parser.add_argument("--reviews-dir", default=str(
        Path(__file__).resolve().parent.parent / "reviews"))
    args = parser.parse_args()

    since = (datetime.datetime.now(datetime.timezone.utc)
             - datetime.timedelta(days=args.days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    base = f"repo:{REPO} is:pr is:open updated:>={since}"
    found = {i["number"]: i for q in (f"{base} label:clang-tidy",
                                      f'{base} "clang-tidy" in:title')
             for i in search(q)}

    to_review, skipped = [], []
    for number in sorted(found):
        pr = gh_json(f"repos/{REPO}/pulls/{number}")
        entry = {"number": number, "title": pr["title"], "url": pr["html_url"],
                 "author": pr["user"]["login"], "draft": pr["draft"],
                 "head_sha": pr["head"]["sha"], "updated_at": pr["updated_at"]}
        files = pr_files(number)
        if not any(f["filename"].startswith(TIDY) for f in files):
            skipped.append({**entry, "reason": "does not touch clang-tidy"})
            continue
        signals = new_check_signals(pr, files)
        if not (signals["added_check_sources"]
                or signals["release_notes_new_checks"]):
            skipped.append({**entry, "reason": "does not add a new check"})
            continue
        entry["signals"] = signals
        previous = recorded_sha(Path(args.reviews_dir) / f"{number}.md")
        if previous == entry["head_sha"]:
            skipped.append({**entry, "reason": "head unchanged since review"})
        elif previous:
            to_review.append({**entry, "action": "update",
                              "previous_sha": previous})
        else:
            to_review.append({**entry, "action": "full"})

    json.dump({"since": since, "to_review": to_review, "skipped": skipped},
              sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
