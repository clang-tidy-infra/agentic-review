# Daily clang-tidy new-check review

This repository stores automated reviews of llvm/llvm-project pull requests
that add a new clang-tidy check, one file per PR in `reviews/<number>.md`.
A daily pass finds PRs with activity in the last 2 days, reviews new ones,
updates reviews whose PR head changed, and skips the rest.

The review method is the `clang-tidy-review` skill from
https://github.com/vbvictor/llvm-ai-skills (Steps 1-5: fetch, load guidelines,
partition, four parallel reviewers, consolidate). Never run its Step 6: this
pipeline does not post anything to GitHub.

## Daily pass

1. Get the skills:
   `git clone --depth 1 https://github.com/vbvictor/llvm-ai-skills /tmp/llvm-ai-skills`
   (or `git -C /tmp/llvm-ai-skills pull` if it exists). Read
   `/tmp/llvm-ai-skills/.claude/skills/clang-tidy-review/SKILL.md`.
2. Run `scripts/find_prs.py > /tmp/found.json`. It searches open PRs labeled
   `clang-tidy` or titled with "clang-tidy", keeps only PRs that add a new
   check (an added `*Check.cpp` under `clang-tools-extra/clang-tidy/`, or an
   added line in the release notes' "New checks" section), and compares each
   head SHA with `head_sha:` in `reviews/<number>.md`. Every `to_review` entry
   has `action` `full` or `update`; everything in `skipped` needs no work.
   If a PR in `to_review` turns out not to add a new check (for example a
   check rename), skip it and say so in the report.
3. For each `to_review` PR run
   `scripts/prepare_review.py <number> --skills /tmp/llvm-ai-skills --out /tmp/review/<number>`
   adding `--previous-sha <previous_sha>` for updates. It writes `pr.json`,
   `full.diff`, `test.diff`, `impl.diff`, `docs.diff`,
   `guidelines/{test,ast,docs,style}.md` and, for updates, `since.diff`.
   These are exactly the inputs SKILL.md Steps 1-3 produce. `since.diff` diffs
   each PR file between the old and new head, so shared files such as
   `ReleaseNotes.md`, `list.md`, `*TidyModule.cpp` and `CMakeLists.txt` can show
   unrelated upstream changes when the author merged main; ignore those.
4. Review each PR following SKILL.md Steps 4-5: four reviewers (Test, AST,
   Docs, Style) with the prompt templates from SKILL.md, each given its diff
   slice and guideline file, then consolidate. PRs are independent, so review
   them in parallel (for example one subagent per PR that runs the four
   reviewer roles and writes the review file).
   - `full`: review the whole PR.
   - `update`: read the existing `reviews/<number>.md` first. For every earlier
     finding, check the current head (`full.diff`) and decide whether it is
     fixed or still open. Review `since.diff` for new problems introduced since
     the last review. Then rewrite the file from scratch so it describes only
     the current head: open findings (old and new) in the findings sections,
     fixed ones only as one line each under "Since last review", and a new
     summary and verdict. Do not keep stale findings or old summaries.
5. Write `reviews/<number>.md` in the format below, then run
   `scripts/find_prs.py` again and confirm every reviewed PR now reports
   `head unchanged since review`.
   Then refresh the review table in `README.md` with
   `uv run --with markdown-it-py scripts/build_site.py --out /tmp/site --readme`.
6. Commit the new and changed review files and `README.md` with a message such as
   `Daily review pass YYYY-MM-DD: #123 (new), #456 (updated)` and push to
   `main`.

Write findings the way the skill's consolidated report does (severity, file,
line, rule, description, suggestion), quoting exact code from the diff. Be
honest: if the PR looks good, say so; do not manufacture issues; mark
uncertain points as questions.

## Reading the reviews

`.github/workflows/pages.yml` runs `scripts/build_site.py` on every push to
`main` and publishes an index of all reviews (number, title, verdict, last
update, PR link) plus one page per review to GitHub Pages. `README.md` holds
the same table, linking to the review files, for reading on GitHub itself.
The site also serves `reviews.json` and `userscript/agentic-review.user.js`,
a userscript that adds a review button to reviewed PRs on GitHub. Bump its
`@version` whenever you change it, or installed copies will not update.

## Review file format

```markdown
---
pr: 251872
title: "[clang-tidy] Add performance-foo check"
url: https://github.com/llvm/llvm-project/pull/251872
author: someone
head_sha: 0123456789abcdef0123456789abcdef01234567
reviewed_at: 2026-12-12
verdict: REQUEST CHANGES
---

# PR #251872: [clang-tidy] Add performance-foo check

**Author**: someone | **Files changed**: 17 | **+1200 -3**
**Reviewed head**: `0123456` on 2026-12-12

## Summary
What the check does and the overall assessment of the current head.

## Since last review
Only on updates: one line per earlier finding that is now fixed, and a line on
what the new commits changed. Omit this section on a first review.

## Critical issues
- `[Test]` **path/to/file.cpp:42** (5.3) -- description
  > suggestion

## Suggestions
## Nits

## Verdict: REQUEST CHANGES
One or two sentences. REQUEST CHANGES if any critical issue is open.

**Stats**: X critical, Y suggestions, Z nits
```

`head_sha` must be the full `headRefOid` from `pr.json`; `find_prs.py` reads
it to decide whether a PR needs another pass.
