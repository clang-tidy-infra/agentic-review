# clang-tidy PR reviews

Each day we review open llvm/llvm-project PRs touching clang-tidy in the last
48 hours, including tests, docs and infrastructure. See [AGENTS.md](AGENTS.md) for how the
pass runs. The [site](https://clang-tidy.com/agentic-review/) lists open PRs.
The [table below](#reviews) includes closed and merged PRs too.

GitHub Pages checks PR status on pushes to `main` and hourly, including
reopened PRs. If GitHub fails to return all statuses, the last successful
site stays online. Direct review links and the userscript work for all PRs.
To rebuild locally, sign in with `gh` and run
`uv run --with markdown-it-py scripts/build_site.py --readme`.

## Review button on GitHub

1. Install [Violentmonkey](https://violentmonkey.github.io/get-it/).
2. Open [agentic-review.user.js](https://clang-tidy.com/agentic-review/agentic-review.user.js)
   and click **Install**.

Open **Files changed** on a reviewed PR. Use the controls beside **Review**
under the PR title to filter or hide local comments. **Other** lists findings without a visible
line. If the diff changed, use **Review: VERDICT** to read the older review.
**Copy suggested comment** copies only the English draft shown in the card.
Keep the AI disclosure when sharing a draft. The script never posts to GitHub.

## Review data

Agents save [Markdown](reviews/) for readers and [JSON](reviews/json/) for
tools. CI checks the [schema](review.schema.json) and matches each JSON review
to its Markdown header. A daily Amp task checks every Markdown review and
fills in missing or outdated JSON copies and missing `suggested_comment`
drafts without reviewing the PR again.

## Reviews

<!-- reviews:start -->
| PR | Title | Verdict | Last update |
|---|---|---|---|
| [#252958](https://github.com/llvm/llvm-project/pull/252958) | [ [clang-tidy] readability-redundant-smartptr-get: Handle type aliases ](reviews/252958.md) | REQUEST CHANGES | 2026-12-16 |
| [#252903](https://github.com/llvm/llvm-project/pull/252903) | [[clang-tidy]  in `readability-isolation-declaration-check` bug fix supress wrong fix-its on case of reference decl in type coincide with variable](reviews/252903.md) | REQUEST CHANGES | 2026-12-16 |
| [#252701](https://github.com/llvm/llvm-project/pull/252701) | [[clang-tidy] Avoid invalid string comparison fixes for overloaded arrows](reviews/252701.md) | COMMENT | 2026-12-15 |
| [#251872](https://github.com/llvm/llvm-project/pull/251872) | [[clang-tidy] Add performance-unnecessary-const-ref-param check](reviews/251872.md) | REQUEST CHANGES | 2026-12-15 |
| [#251551](https://github.com/llvm/llvm-project/pull/251551) | [[clang-tidy] Add `bugprone-unchecked-expected-access` check [PR 5/5]](reviews/251551.md) | REQUEST CHANGES | 2026-12-15 |
| [#251420](https://github.com/llvm/llvm-project/pull/251420) | [[clang][dataflow] Add bugprone-dataflow-dead-code checker](reviews/251420.md) | REQUEST CHANGES | 2026-12-15 |
| [#251325](https://github.com/llvm/llvm-project/pull/251325) | [[clang-tidy] Ignore deleted functions in exception-escape](reviews/251325.md) | APPROVE | 2026-12-15 |
| [#251028](https://github.com/llvm/llvm-project/pull/251028) | [[clang-tidy] Add IgnoreBadAlloc option to bugprone-exception-escape](reviews/251028.md) | REQUEST CHANGES | 2026-12-15 |
| [#250110](https://github.com/llvm/llvm-project/pull/250110) | [[clang-tidy] Fix later names of multi-name typedefs in modernize-use-using](reviews/250110.md) | REQUEST CHANGES | 2026-12-15 |
| [#249248](https://github.com/llvm/llvm-project/pull/249248) | [[clang-tidy] Ignore internal-linkage functions in concurrency-mt-unsafe](reviews/249248.md) | APPROVE | 2026-12-15 |
| [#247637](https://github.com/llvm/llvm-project/pull/247637) | [[clang-tidy] Fix duplicated struct body in modernize-use-using](reviews/247637.md) | REQUEST CHANGES | 2026-12-15 |
| [#246962](https://github.com/llvm/llvm-project/pull/246962) | [Fix UDL suffix false positive in default member initializer](reviews/246962.md) | REQUEST CHANGES | 2026-12-15 |
| [#246921](https://github.com/llvm/llvm-project/pull/246921) | [[clang-tidy] Preserve NaN semantics in De Morgan fixes](reviews/246921.md) | APPROVE | 2026-12-15 |
| [#246912](https://github.com/llvm/llvm-project/pull/246912) | [[clang-tidy]  Fix unnecessary-value-param AllowedTypes for specializations](reviews/246912.md) | REQUEST CHANGES | 2026-12-15 |
| [#245347](https://github.com/llvm/llvm-project/pull/245347) | [[clang-tidy][false-positive] misc-const-correctness warns for expression dependent on pack expansion](reviews/245347.md) | REQUEST CHANGES | 2026-12-15 |
| [#244989](https://github.com/llvm/llvm-project/pull/244989) | [[clang-tidy] Validate macro expansions before enum conversion](reviews/244989.md) | REQUEST CHANGES | 2026-12-15 |
| [#243430](https://github.com/llvm/llvm-project/pull/243430) | [[clang-tidy] Start the largest files first in run-clang-tidy](reviews/243430.md) | COMMENT | 2026-12-15 |
| [#242976](https://github.com/llvm/llvm-project/pull/242976) | [[clang-tidy] Qualify the AllowExplicitObjectParameters rationale](reviews/242976.md) | COMMENT | 2026-12-15 |
| [#242936](https://github.com/llvm/llvm-project/pull/242936) | [[clang-tidy] Avoid brace fixes across conditional compilation regions](reviews/242936.md) | COMMENT | 2026-12-15 |
| [#242598](https://github.com/llvm/llvm-project/pull/242598) | [[clang-tidy] fix  sideeffect in conjunction and add support for disjunction and conjuction chain in bugprone-redundant-branch-condition-check](reviews/242598.md) | REQUEST CHANGES | 2026-12-15 |
| [#239430](https://github.com/llvm/llvm-project/pull/239430) | [[clang-tidy] Add portability-function-pointer-equality lint](reviews/239430.md) | COMMENT | 2026-12-15 |
| [#237775](https://github.com/llvm/llvm-project/pull/237775) | [[clang-tidy][readability] Fix comment misplacement in isolate-declaration](reviews/237775.md) | REQUEST CHANGES | 2026-12-15 |
| [#237768](https://github.com/llvm/llvm-project/pull/237768) | [[clang-tidy] Add PushLikeFunctions option to modernize-use-emplace](reviews/237768.md) | REQUEST CHANGES | 2026-12-15 |
| [#235711](https://github.com/llvm/llvm-project/pull/235711) | [[clang-tidy] Add Base URI support to SARIF output](reviews/235711.md) | REQUEST CHANGES | 2026-12-15 |
| [#234722](https://github.com/llvm/llvm-project/pull/234722) | [[clang-tidy] Also check string_view in bugprone-string-literal-with-embedded-nul](reviews/234722.md) | COMMENT | 2026-12-15 |
| [#228604](https://github.com/llvm/llvm-project/pull/228604) | [[clang-tidy] Add `bugprone-rethrow-caught-exception` check](reviews/228604.md) | REQUEST CHANGES | 2026-12-15 |
| [#228399](https://github.com/llvm/llvm-project/pull/228399) | [[clang-tidy] readability-enum-initial-value: add AllowConsecutiveInitialValuesExceptLast](reviews/228399.md) | REQUEST CHANGES | 2026-12-15 |
| [#225804](https://github.com/llvm/llvm-project/pull/225804) | [[clang-tidy] Add `ReportAccessOnlyUseForTypes` option to `bugprone-use-after-move`](reviews/225804.md) | REQUEST CHANGES | 2026-12-15 |
| [#209657](https://github.com/llvm/llvm-project/pull/209657) | [[clang-tidy] Add performance-substr-self-assignment check](reviews/209657.md) | REQUEST CHANGES | 2026-12-15 |
| [#189962](https://github.com/llvm/llvm-project/pull/189962) | [[clang-tidy] Add `modernize-use-bit-cast` check](reviews/189962.md) | REQUEST CHANGES | 2026-12-15 |
| [#181570](https://github.com/llvm/llvm-project/pull/181570) | [[clang-tidy] Add bugprone-smart-ptr-initialization check](reviews/181570.md) | REQUEST CHANGES | 2026-12-15 |
<!-- reviews:end -->
