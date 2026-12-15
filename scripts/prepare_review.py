#!/usr/bin/env python3
"""Write the inputs for one clang-tidy-review pass into a work directory.

Usage: scripts/prepare_review.py PR_NUMBER --skills DIR --out DIR
                                 [--previous-sha SHA]

Follows Steps 1-3 of the clang-tidy-review skill (fetch PR data, load
guidelines, partition the diff) and saves the results as files, so each review
agent gets a path instead of a pasted diff:

  pr.json                     PR metadata, including headRefOid
  full.diff                   the whole PR diff
  test.diff impl.diff docs.diff   diff slices per agent group
  guidelines/{test,ast,docs,style}.md   guideline sections per agent
  since.diff                  how the PR's files changed from --previous-sha to
                              the head (updates only)
"""

import argparse
import difflib
import json
import re
import subprocess
from pathlib import Path

REPO = "llvm/llvm-project"
SECTIONS = {"test": [5], "ast": [3, 4, 11], "docs": [6, 7],
            "style": [0, 1, 2, 8, 9, 10]}


def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True,
                          check=True).stdout


def raw(path, sha):
    """File lines at a commit; empty when the file does not exist there."""
    try:
        return gh("api", f"repos/{REPO}/contents/{path}?ref={sha}", "-H",
                  "Accept: application/vnd.github.raw").splitlines(True)
    except subprocess.CalledProcessError:
        return []


def group(path):
    if path.startswith(("clang-tools-extra/test/", "clang-tools-extra/unittests/")):
        return "test"
    if path.startswith("clang-tools-extra/docs/") or path.endswith((".rst", ".md")):
        return "docs"
    # Include build files, scripts and configuration in the style review.
    return "impl"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pr", type=int)
    parser.add_argument("--skills", required=True,
                        help="checkout of vbvictor/llvm-ai-skills")
    parser.add_argument("--out", required=True)
    parser.add_argument("--previous-sha")
    args = parser.parse_args()
    out = Path(args.out)
    (out / "guidelines").mkdir(parents=True, exist_ok=True)

    meta = gh("pr", "view", str(args.pr), "-R", REPO, "--json",
              "title,body,url,files,additions,deletions,author,headRefOid")
    (out / "pr.json").write_text(meta)
    diff = gh("pr", "diff", str(args.pr), "-R", REPO)
    (out / "full.diff").write_text(diff)

    slices = {"test": [], "impl": [], "docs": []}
    for chunk in re.split(r"(?m)^(?=diff --git )", diff):
        m = re.match(r'diff --git "?a/.+? "?b/(.+)', chunk)
        if m:
            slices[group(m.group(1))].append(chunk)
    for name, chunks in slices.items():
        (out / f"{name}.diff").write_text("".join(chunks))

    refs = Path(args.skills) / ".claude/skills/clang-tidy-review/references"
    text = (refs / "review-guidelines.md").read_text()
    parts = {int(m.group(1)): m.group(0) for m in re.finditer(
        r"(?ms)^## (\d+)\..*?(?=^## \d+\.|\Z)", text)}
    for name, numbers in SECTIONS.items():
        body = "\n".join(parts[n] for n in numbers)
        if name == "test":
            body += "\n" + (refs / "robust-check-guidelines.md").read_text()
        (out / "guidelines" / f"{name}.md").write_text(body)

    if args.previous_sha:
        # Diff each PR file between the two heads. A commit compare would also
        # include everything the author merged in from main.
        info = json.loads(meta)
        since = []
        for f in info["files"]:
            path = f["path"]
            old, new = (raw(path, sha) for sha in (args.previous_sha,
                                                   info["headRefOid"]))
            since += difflib.unified_diff(old, new, f"a/{path}", f"b/{path}")
        (out / "since.diff").write_text("".join(since))

    print(out)


if __name__ == "__main__":
    main()
