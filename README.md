# AI reviews for clang-tidy pull requests

[Find your PR](https://clang-tidy.com/agentic-review/) by number or title. If it’s already closed or merged, [search all reviews](https://clang-tidy.com/agentic-review/archive.html).

We use AI to review changes to clang-tidy in [llvm/llvm-project](https://github.com/llvm/llvm-project).

Want to see what a review looks like? [Here’s one for `bugprone-use-after-move`](https://clang-tidy.com/agentic-review/225804.html). It points out a case where the check treats `s * 2` as a pointer dereference.

## Read comments on GitHub

Install [Violentmonkey](https://violentmonkey.github.io/get-it/), then [install the userscript](https://clang-tidy.com/agentic-review/agentic-review.user.js). Open a reviewed PR and go to **Files changed**. You’ll see comments next to the code, visible only to you.

If the PR has changed since the review, click **Show old review** to see what the comments referred to. If you share a comment, check it first and keep the `AI-generated review` label.

## What does “AI FP” mean?

[CTIT](https://github.com/clang-tidy-infra/CTIT) runs clang-tidy on real projects. **AI FP** counts warnings that AI flagged as possible false positives. Click **CTIT** to see the code that triggered them, even if there’s no review yet.

Check whether the same warning appeared without the patch. If there’s no baseline to compare against, the count alone can’t tell you whether the PR introduced it.

## How reviews get updated

We look for open PRs that touched clang-tidy and had activity in the last 48 hours. When you push more commits, we check which issues you fixed and review what changed. New CTIT results can prompt another look even if you haven’t pushed anything.

See [how the reviews work](AGENTS.md) or browse the [Markdown](reviews/) and [JSON](reviews/json/) files.
