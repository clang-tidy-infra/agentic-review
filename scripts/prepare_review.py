#!/usr/bin/env python3
"""Write the inputs for one clang-tidy-review pass into a work directory.

Usage: scripts/prepare_review.py PR_NUMBER --skills DIR --out DIR
                                 [--previous-sha SHA]

All three passes share one head, full diff, discussion and skill snapshot.
"""

import argparse
import difflib
import json
import shutil
import subprocess
from pathlib import Path

import ctit

REPO = "llvm/llvm-project"


def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True,
                          check=True).stdout


def raw(path, sha):
    """File lines at a commit; empty when the file does not exist there."""
    try:
        return gh("api", f"repos/{REPO}/contents/{path}?ref={sha}", "-H",
                  "Accept: application/vnd.github.raw").splitlines(True)
    except subprocess.CalledProcessError as error:
        if "HTTP 404" in error.stderr:
            return []
        raise


def discussion(pr):
    for endpoint in (f"pulls/{pr}/comments", f"pulls/{pr}/reviews", f"issues/{pr}/comments"):
        pages = gh("api", f"repos/{REPO}/{endpoint}?per_page=100", "--paginate", "--slurp")
        for page in json.loads(pages):
            for item in page:
                if item["body"]:
                    yield {"url": item["html_url"], "author": (item["user"] or {}).get("login"),
                           "path": item.get("path"), "line": item.get("line") or item.get("original_line"),
                           "body": item["body"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pr", type=int)
    parser.add_argument("--skills", required=True,
                        help="checkout of vbvictor/llvm-ai-skills")
    parser.add_argument("--out", required=True)
    parser.add_argument("--previous-sha")
    args = parser.parse_args()
    out = Path(args.out)
    skill = (Path(args.skills) / "skills/clang-tidy-review").resolve()
    revision = subprocess.check_output(["git", "-C", skill, "rev-parse", "HEAD"], text=True).strip()
    pr = str(args.pr)
    for _ in range(3):
        info = json.loads(gh("pr", "view", pr, "-R", REPO, "--json",
                             "title,body,url,files,additions,deletions,author,headRefOid,baseRefOid,state"))
        diff = gh("pr", "diff", pr, "-R", REPO)
        digest = ctit.patch_hash(pr)
        comments = list(discussion(pr))
        refs = json.loads(gh("pr", "view", pr, "-R", REPO, "--json", "headRefOid,baseRefOid"))
        if all(refs[k] == info[k] for k in ("headRefOid", "baseRefOid")):
            break
    else:
        raise SystemExit(f"PR #{pr} kept changing during fetch; retry preparation")

    (out / "references").mkdir(parents=True, exist_ok=True)
    shutil.copy(skill / "SKILL.md", out)
    for ref in ("review-guidelines.md", "robust-check-guidelines.md"):
        shutil.copy(skill / "references" / ref, out / "references")
    info["rules_sha"] = revision
    if digest:
        info["patch_sha256"] = digest
    results = ctit.fetch(pr)
    for run in results.get("runs", []):
        run["reviewed_patch"] = ctit.match(run, digest)
    (out / "ctit.json").write_text(json.dumps(results, indent=2))
    (out / "pr.json").write_text(json.dumps(info, indent=2))
    (out / "comments.json").write_text(json.dumps(comments, indent=2, ensure_ascii=False))
    (out / "full.diff").write_text(diff)

    if args.previous_sha:
        # Diff each PR file between the two heads. A commit compare would also
        # include everything the author merged in from main.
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
