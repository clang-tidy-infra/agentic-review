# clang-tidy new-check reviews

Automated reviews of open llvm/llvm-project pull requests that add a new
clang-tidy check, refreshed daily. See [AGENTS.md](AGENTS.md) for how the
pass runs. Read them at https://clang-tidy.com/agentic-review/ or in the
table below, which `scripts/build_site.py --readme` regenerates.

## Review button on GitHub

[`userscript/agentic-review.user.js`](userscript/agentic-review.user.js) adds
a **Review: VERDICT** button next to the title of every llvm/llvm-project PR
that has a review here. It only reads the site's `reviews.json`.

1. Install [Violentmonkey](https://violentmonkey.github.io/get-it/).
2. Open https://clang-tidy.com/agentic-review/agentic-review.user.js and
   click **Install**. Updates install on their own when `@version` changes.
3. Open or reload a reviewed PR, such as
   [#251872](https://github.com/llvm/llvm-project/pull/251872).

## Reviews

<!-- reviews:start -->
| PR | Title | Verdict | Last update |
|---|---|---|---|
| [#251872](https://github.com/llvm/llvm-project/pull/251872) | [[clang-tidy] Add performance-unnecessary-const-ref-param check](reviews/251872.md) | REQUEST CHANGES | 2026-12-12 |
| [#251551](https://github.com/llvm/llvm-project/pull/251551) | [[clang-tidy] Add `bugprone-unchecked-expected-access` check [PR 5/5]](reviews/251551.md) | APPROVE | 2026-12-12 |
| [#251420](https://github.com/llvm/llvm-project/pull/251420) | [[clang][dataflow] Add bugprone-dataflow-dead-code checker](reviews/251420.md) | REQUEST CHANGES | 2026-12-12 |
| [#239430](https://github.com/llvm/llvm-project/pull/239430) | [[clang-tidy] Add portability-function-pointer-equality lint](reviews/239430.md) | COMMENT | 2026-12-12 |
| [#181570](https://github.com/llvm/llvm-project/pull/181570) | [[clang-tidy] Add bugprone-smart-ptr-initialization check](reviews/181570.md) | REQUEST CHANGES | 2026-12-12 |
<!-- reviews:end -->
