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


def api(*args, check=True, timeout=None):
    return subprocess.run(["gh", "api", *args], stdout=subprocess.PIPE, text=True,
                          check=check, timeout=timeout).stdout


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


def reviewed_findings(number, head):
    """Only prepare or acknowledge evidence against the same reviewed head in both files."""
    review = json.loads((ctit.REVIEWS / "json" / f"{number}.json").read_text())
    if (review["version"] != 2 or review["pr"] != int(number) or review["head_sha"] != head
            or recorded_sha(ctit.REVIEWS / f"{number}.md") != head):
        raise SystemExit(f"Sync both v2 reviews for #{number} with the prepared head first")
    return [f["id"] for f in review["findings"]]


def quiet_prs(heads):
    """Batch optional lookups without fetching file lists outside the activity window."""
    numbers = sorted(heads)
    for start in range(0, len(numbers), 50):
        batch = numbers[start:start + 50]
        fields = " ".join(f"p{n}: pullRequest(number: {n}) {{ state number title url author {{ login }} "
                          "draft:isDraft head_sha:headRefOid updated_at:updatedAt }" for n in batch)
        query = '{ repository(owner:"llvm", name:"llvm-project") { ' + fields + ' } }'
        try:
            # gh exits nonzero even when only one alias was unavailable.
            response = api("graphql", "-f", f"query={query}", check=False, timeout=30)
            repo = json.loads(response)["data"]["repository"]
            for n in batch:
                pr = repo[f"p{n}"]
                if pr and pr["number"] == n and pr["state"] == "OPEN" and pr["head_sha"] == heads[n]:
                    yield n, pr
        except (subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError) as error:
            print(f"Quiet CTIT lookups deferred: {error}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=2)
    parser.add_argument("--reviews-dir", type=Path, default=ctit.REVIEWS)
    args = parser.parse_args()
    since = (datetime.datetime.now(datetime.timezone.utc)
             - datetime.timedelta(days=args.days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    found = {p["number"]: p for p in recent(since) if touches_tidy(p)}
    pending, quiet = {}, {}
    for pr, runs in ctit.fetch().items():
        number = int(pr)
        if attempts := ctit.pending(args.reviews_dir, number, runs):
            pending[number] = attempts
            if number not in found and (head := recorded_sha(args.reviews_dir / f"{number}.md")):
                quiet[number] = head
    found.update(quiet_prs(quiet))

    to_review, skipped = [], []
    for number, entry in sorted(found.items()):
        entry.pop("files", None)
        entry["author"] = (entry["author"] or {}).get("login")
        previous = quiet.get(number) or recorded_sha(args.reviews_dir / f"{number}.md")
        if not previous:
            to_review.append({**entry, "action": "full"})
        elif previous != entry["head_sha"]:
            to_review.append({**entry, "action": "update", "previous_sha": previous})
        else:
            candidates = pending.get(number, {})
            digest = ctit.patch_hash(number) if candidates else None
            ids = [key for key, run in candidates.items() if ctit.match(run, digest) == "match"]
            if ids:
                to_review.append({**entry, "action": "ctit", "patch_sha256": digest, "run_ids": ids})
            elif number not in quiet:
                skipped.append({**entry, "reason": "head unchanged since review"})
    print(json.dumps({"since": since, "to_review": to_review, "skipped": skipped}, indent=2))


if __name__ == "__main__":
    main()
