# clang-tidy new-check reviews

Automated reviews of open llvm/llvm-project pull requests that add a new
clang-tidy check, refreshed daily. See [AGENTS.md](AGENTS.md) for how the
pass runs. Read them at https://clang-tidy.com/agentic-review/ or in the
table below, which `scripts/build_site.py --readme` regenerates.

## Review button on GitHub

1. Install [Violentmonkey](https://violentmonkey.github.io/get-it/).
2. Open [agentic-review.user.js](https://clang-tidy.com/agentic-review/agentic-review.user.js)
   and click **Install**.

Open **Files changed** on a reviewed PR. Use the controls beside **Review**
under the PR title to filter or hide local comments. **Other** lists findings without a visible
line. If the diff changed, use **Review: VERDICT** to read the older review.
The script never posts to GitHub.

## Review data

Agents save [Markdown](reviews/) for readers and [JSON](reviews/json/) for
tools. CI checks the [schema](review.schema.json) and matches each JSON review
to its Markdown header. Older Markdown-only reviews can be transcribed later.

## Reviews

<!-- reviews:start -->
| PR | Title | Verdict | Last update |
|---|---|---|---|
| [#251872](https://github.com/llvm/llvm-project/pull/251872) | [[clang-tidy] Add performance-unnecessary-const-ref-param check](reviews/251872.md) | REQUEST CHANGES | 2026-12-15 |
| [#251551](https://github.com/llvm/llvm-project/pull/251551) | [[clang-tidy] Add `bugprone-unchecked-expected-access` check [PR 5/5]](reviews/251551.md) | APPROVE | 2026-12-15 |
| [#251420](https://github.com/llvm/llvm-project/pull/251420) | [[clang][dataflow] Add bugprone-dataflow-dead-code checker](reviews/251420.md) | REQUEST CHANGES | 2026-12-12 |
| [#239430](https://github.com/llvm/llvm-project/pull/239430) | [[clang-tidy] Add portability-function-pointer-equality lint](reviews/239430.md) | COMMENT | 2026-12-12 |
| [#181570](https://github.com/llvm/llvm-project/pull/181570) | [[clang-tidy] Add bugprone-smart-ptr-initialization check](reviews/181570.md) | REQUEST CHANGES | 2026-12-12 |
<!-- reviews:end -->
