#!/usr/bin/env python3
"""Write the inputs for one clang-tidy-review pass into a work directory.

Usage: scripts/prepare_review.py PR_NUMBER --skills DIR --out DIR
                                 [--previous-sha SHA | --ctit-only]

All three passes share one head, full diff, discussion and skill snapshot.
"""

import argparse
import difflib
import json
import shutil
import subprocess
from pathlib import Path

import ctit
from find_prs import recorded_sha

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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--previous-sha")
    mode.add_argument("--ctit-only", action="store_true",
                      help="Prepare only pending CTIT evidence on an unchanged reviewed head")
    args = parser.parse_args()
    out = Path(args.out)
    skill = (Path(args.skills) / "skills/clang-tidy-review").resolve()
    revision = subprocess.check_output(["git", "-C", skill, "rev-parse", "HEAD"], text=True).strip()
    pr = str(args.pr)
    for _ in range(3):
        info = json.loads(gh("pr", "view", pr, "-R", REPO, "--json",
                             "number,title,body,url,files,additions,deletions,author,headRefOid,baseRefOid,state"))
        diff = gh("pr", "diff", pr, "-R", REPO)
        digest = ctit.patch_hash(pr)
        comments = list(discussion(pr))
        results = ctit.fetch(pr)
        refs = json.loads(gh("pr", "view", pr, "-R", REPO, "--json", "headRefOid,baseRefOid,state"))
        if all(refs[k] == info[k] for k in ("headRefOid", "baseRefOid", "state")):
            break
    else:
        raise SystemExit(f"PR #{pr} kept changing during fetch; retry preparation")

    head = info["headRefOid"]
    runs = results.get("runs", [])
    for run in runs:
        run["reviewed_patch"] = ctit.match(run, digest)
        run["baseline_status"] = ctit.baseline_status(run)
    candidates = ctit.pending(ctit.REVIEWS, pr, head, runs)
    pending = [key for key, run in candidates.items()
               if run["reviewed_patch"] == "match" and ctit.has_examples(run)]
    if args.ctit_only:
        if (not pending or info["state"] != "OPEN" or
                recorded_sha(ctit.REVIEWS / f"{pr}.md") != head):
            raise SystemExit(f"No current CTIT follow-up for #{pr}; refresh discovery")
        review = json.loads((ctit.REVIEWS / "json" / f"{pr}.json").read_text())
        if review["head_sha"] != head:
            raise SystemExit(f"Sync the JSON review for #{pr} before the CTIT follow-up")
        info["previous_finding_ids"] = [f["id"] for f in review["findings"]]
        results["runs"] = [candidates[key] for key in pending]
    info["ctit_run_ids"] = pending

    (out / "references").mkdir(parents=True, exist_ok=True)
    shutil.copy(skill / "SKILL.md", out)
    for ref in ("review-guidelines.md", "robust-check-guidelines.md"):
        shutil.copy(skill / "references" / ref, out / "references")
    info["rules_sha"] = revision
    if digest:
        info["patch_sha256"] = digest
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
