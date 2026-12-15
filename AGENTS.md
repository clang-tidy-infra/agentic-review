# Daily clang-tidy PR review

This repository stores automated reviews of llvm/llvm-project pull requests
that touch clang-tidy. Readers use `reviews/<number>.md`; the
structured copy lives in `reviews/json/<number>.json`.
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
2. Run `scripts/find_prs.py > /tmp/found.json`. It checks changed files of open PRs active in the last 48 hours regardless of title or label. Review all `to_review` entries, including fixes, options, refactors, infrastructure, tests and docs. Skip unrelated LLVM changes. `skipped` means the Markdown already covers this SHA.
3. For each `to_review` PR run
   `scripts/prepare_review.py <number> --skills /tmp/llvm-ai-skills --out /tmp/review/<number>`
   adding `--previous-sha <previous_sha>` for updates. It writes `pr.json`,
   `full.diff`, `test.diff`, `impl.diff`, `docs.diff`,
   `guidelines/{test,ast,docs,style}.md` and, for updates, `since.diff`.
   `test.diff` includes unit tests and `impl.diff` includes scripts, build files and configuration. `since.diff` diffs
   each PR file between the old and new head, so shared files such as
   `ReleaseNotes.md`, `list.md`, `*TidyModule.cpp` and `CMakeLists.txt` can show
   unrelated upstream changes when the author merged main; ignore those.
4. Review each PR following SKILL.md Steps 4-5: four reviewers (Test, AST,
   Docs, Style) with the prompt templates from SKILL.md, each given its diff
   slice and guideline file, then consolidate. PRs are independent, so review
   them in parallel (for example one subagent per PR that runs the four
   reviewer roles and writes the review file).
   Apply only rules relevant to the change. For example, don't require new-check registration or docs for a bug fix.
   - `full`: review the whole PR.
   - `update`: read the existing `reviews/<number>.md` first. For every earlier
     finding, check the current head (`full.diff`) and decide whether it is
     fixed or still open. Review `since.diff` for new problems introduced since
     the last review. Then rewrite the file from scratch so it describes only
     the current head: open findings (old and new) in the findings sections,
     fixed ones only as one line each under "Since last review", and a new
     summary and verdict. Do not keep stale findings or old summaries.
5. Write the Markdown and JSON reviews as described below. Run
   `uv run --with markdown-it-py --with jsonschema scripts/validate_reviews.py`, then run
   `scripts/find_prs.py` again and confirm every reviewed PR now reports
   `head unchanged since review`.
   Then refresh the review table in `README.md` with
   `uv run --with markdown-it-py scripts/build_site.py --out /tmp/site --readme`.
6. Commit both review formats and `README.md` with a message such as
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

## Structured review

- Write `reviews/json/<number>.json` following [review.schema.json](review.schema.json). See [#251872](reviews/json/251872.json) for two findings on one line.
- During daily Markdown sync, check every review, including unchanged heads. Transcribe missing or outdated JSON from Markdown. If only drafts are missing, add just those fields. Preserve the Markdown, SHA, review date, verdict and existing finding IDs. Do not repeat the review.
- For full reviews, updates and sync, give every open finding a `suggested_comment` separate from `body` and `suggestion`. Follow the skill's “Comment style rules”: write 1–3 short, concrete English sentences to the author. Ask a question when uncertain. Omit headings, severity, rule numbers and other metadata. Refresh drafts when the finding changes and drop resolved findings. Never post drafts to GitHub.
- Include only open findings. Keep each finding's `id` across updates even if the line moves. Preserve Markdown code blocks and questions in `body` or `suggestion`.
- Use the repository-relative path and the actual file line in the reviewed diff. For a range, use `start_line` and the inclusive final `line`. Omit line coordinates when uncertain. Omit `path` too for PR-wide feedback.

## Markdown review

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
What the PR changes and the overall assessment of the current head.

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
