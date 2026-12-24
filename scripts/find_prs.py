#!/usr/bin/env python3
"""Find recent clang-tidy changes and late CTIT evidence on reviewed heads."""

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

import ctit

REPO = "llvm/llvm-project"
TIDY = ("clang-tools-extra/clang-tidy/", "clang-tools-extra/test/clang-tidy/",
        "clang-tools-extra/unittests/clang-tidy/", "clang-tools-extra/docs/clang-tidy/",
        "clang-tools-extra/clang-tidy-vs/")
SHARED = {"clang-tools-extra/docs/ReleaseNotes.md", "clang-tools-extra/docs/ReleaseNotes.rst",
          "clang-tools-extra/CMakeLists.txt", "clang-tools-extra/test/CMakeLists.txt",
          "clang-tools-extra/unittests/CMakeLists.txt"}

# Batch paths with PR metadata: titles and labels miss untagged changes.
QUERY = """query($cursor:String) {
  repository(owner:"llvm", name:"llvm-project") {
    pullRequests(first:50, after:$cursor, states:OPEN, orderBy:{field:UPDATED_AT,direction:DESC}) {
      pageInfo { endCursor hasNextPage }
      nodes {
        number title url author { login } draft:isDraft head_sha:headRefOid updated_at:updatedAt
        files(first:50) { nodes { path changeType } pageInfo { hasNextPage } }
      }
    }
  }
}"""


def api(*args):
    return subprocess.check_output(["gh", "api", *args], text=True)


def recent(since):
    cursor = []
    while True:
        data = json.loads(api("graphql", "-f", f"query={QUERY}", *cursor))
        page = data["data"]["repository"]["pullRequests"]
        for pr in page["nodes"]:
            if pr["updated_at"] < since:
                return
            yield pr
        if not page["pageInfo"]["hasNextPage"]:
            return
        cursor = ["-f", "cursor=" + page["pageInfo"]["endCursor"]]


def tidy_path(path):
    return path.startswith(TIDY) or path in {
        "clang-tools-extra/docs/clang-tidy.md", "clang-tools-extra/docs/clang-tidy.rst",
        "clang-tools-extra/.clang-tidy", ".clang-tidy"}


def shared_change(file, sha):
    path = file["filename"]
    patch = file.get("patch", "")
    if path.endswith("CMakeLists.txt"):
        return bool(re.search(r"(?im)^[+-].*clang-?tidy", patch))
    if file.get("status") == "removed":
        return bool(re.search(r"(?im)^-.*clang-tidy", patch))
    # A release note can name only the check. Locate changed hunks under
    # clang-tidy, including deletions, without matching adjacent clangd notes.
    text = api(f"repos/{REPO}/contents/{path}?ref={sha}", "-H",
               "Accept: application/vnd.github.raw").splitlines()
    lines = set()
    active = False
    for i, row in enumerate(text, 1):
        if re.match(r"^#{1,3} ", row) or (i < len(text) and re.fullmatch(r"[=-]{4,}", text[i])):
            active = "clang-tidy" in row.lower()
        if active:
            lines.add(i)
    line = 0
    for row in patch.splitlines():
        if match := re.match(r"@@ -\S+ \+(\d+)", row):
            line = int(match[1])
        elif row.startswith(("+", "-")) and line in lines:
            return True
        elif not row.startswith("-"):
            line += 1
    return False


def touches_tidy(pr):
    files = pr["files"]
    if any(tidy_path(f["path"]) for f in files["nodes"]):
        return True
    # REST also provides rename sources and patches for shared files.
    if files["pageInfo"]["hasNextPage"] or any(
            f["path"] in SHARED or f["changeType"] == "RENAMED" for f in files["nodes"]):
        pages = json.loads(api(f"repos/{REPO}/pulls/{pr['number']}/files?per_page=100",
                               "--paginate", "--slurp"))
        for page in pages:
            for f in page:
                if tidy_path(f["filename"]) or tidy_path(f.get("previous_filename", "")):
                    return True
                if f["filename"] in SHARED and shared_change(f, pr["head_sha"]):
                    return True
    return False


def recorded_sha(path):
    if not path.exists():
        return None
    m = re.search(r"^head_sha:\s*(\w+)", path.read_text(), re.MULTILINE)
    return m.group(1) if m else None


def ctit_followup(reviews, number, previous, entry, runs):
    candidates = ctit.pending(reviews, number, previous, runs)
    if not candidates:
        return None
    if not entry:
        # CTIT publishes independently of LLVM's updatedAt. Only look up quiet
        # PRs with a review and a potentially actionable new attempt.
        try:
            pr = json.loads(api(f"repos/{REPO}/pulls/{number}"))
            if pr["state"] != "open" or pr["head"]["sha"] != previous:
                return None
            entry = {"number": number, "head_sha": previous, "title": pr["title"],
                     "url": pr["html_url"], "draft": pr["draft"],
                     "author": (pr["user"] or {}).get("login"), "updated_at": pr["updated_at"]}
        except (subprocess.CalledProcessError, ValueError, KeyError, TypeError) as error:
            print(f"CTIT follow-up deferred for #{number}: {error}", file=sys.stderr)
            return None
    digest = ctit.patch_hash(number)
    ids = [key for key, run in candidates.items() if ctit.match(run, digest) == "match"]
    if ids:
        return {**entry, "action": "ctit", "patch_sha256": digest, "run_ids": ids}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=2)
    parser.add_argument("--reviews-dir", type=Path, default=ctit.REVIEWS)
    args = parser.parse_args()
    since = (datetime.datetime.now(datetime.timezone.utc)
             - datetime.timedelta(days=args.days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    found = {p["number"]: p for p in recent(since) if touches_tidy(p)}
    index = ctit.fetch()
    to_review, skipped = [], []
    for number in sorted(found.keys() | set(map(int, index))):
        entry = found.get(number)
        previous = recorded_sha(args.reviews_dir / f"{number}.md")
        if entry:
            del entry["files"]
            entry["author"] = (entry["author"] or {}).get("login")
            if not previous:
                to_review.append({**entry, "action": "full"})
                continue
            if previous != entry["head_sha"]:
                to_review.append({**entry, "action": "update", "previous_sha": previous})
                continue
        if previous:
            followup = ctit_followup(args.reviews_dir, number, previous, entry, index.get(str(number), []))
            if followup:
                to_review.append(followup)
            elif entry:
                skipped.append({**entry, "reason": "head unchanged since review"})
    print(json.dumps({"since": since, "to_review": to_review, "skipped": skipped}, indent=2))


if __name__ == "__main__":
    main()
