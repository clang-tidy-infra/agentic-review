#!/usr/bin/env python3
"""List recently active open clang-tidy PRs and compare their heads to reviews."""

import argparse
import datetime
import json
import re
import subprocess
from pathlib import Path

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
    m = re.search(r"^head_sha:\s*(\w+)", path.read_text(), re.M)
    return m.group(1) if m else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=2)
    parser.add_argument("--reviews-dir", type=Path, default=Path(__file__).resolve().parent.parent / "reviews")
    args = parser.parse_args()
    since = (datetime.datetime.now(datetime.timezone.utc)
             - datetime.timedelta(days=args.days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    found = {p["number"]: p for p in recent(since) if touches_tidy(p)}
    to_review, skipped = [], []
    for number, entry in sorted(found.items()):
        del entry["files"]
        entry["author"] = (entry["author"] or {}).get("login")
        previous = recorded_sha(args.reviews_dir / f"{number}.md")
        if previous == entry["head_sha"]:
            skipped.append({**entry, "reason": "head unchanged since review"})
        elif previous:
            to_review.append({**entry, "action": "update", "previous_sha": previous})
        else:
            to_review.append({**entry, "action": "full"})
    print(json.dumps({"since": since, "to_review": to_review, "skipped": skipped}, indent=2))


if __name__ == "__main__":
    main()
