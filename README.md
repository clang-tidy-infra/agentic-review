# AI reviews for clang-tidy pull requests

We use AI to review changes to clang-tidy in [llvm/llvm-project](https://github.com/llvm/llvm-project). You can read the comments right in the GitHub diff:

1. Install [Violentmonkey](https://violentmonkey.github.io/get-it/).
2. [Install the userscript](https://clang-tidy.com/agentic-review/agentic-review.user.js).
3. Open a PR and click **Files changed**.

If there’s a review, the script puts each comment next to the code it’s about. Click **AI Review** under the PR title to read the whole thing.

You can also [browse open PRs](https://clang-tidy.com/agentic-review/) or [search all reviews](https://clang-tidy.com/agentic-review/archive.html) without installing anything.

[How we review PRs](AGENTS.md) · [Markdown](reviews/) · [JSON](reviews/json/)
