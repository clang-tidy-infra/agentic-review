# clang-tidy PR reviews

We review open llvm/llvm-project PRs touching clang-tidy in the last 48 hours,
including tests, docs and infrastructure. A new CTIT result can also prompt a
[focused follow-up](AGENTS.md#ctit-follow-up) on an unchanged open PR, even
after 48 hours of inactivity. The reviewer investigates possible false positives
on the current patch. AI labels alone never change the review or verdict.
The [site](https://clang-tidy.com/agentic-review/) lists open PRs.
The [table below](#reviews) includes closed and merged PRs too.

GitHub Pages checks PR status on pushes to `main` and hourly, including
reopened PRs. If GitHub reports a specific PR as not found, the build logs
its number and skips it on the homepage. Other lookup failures leave the last
successful site online. Direct review links and the userscript work for all reviews.
To rebuild locally, sign in with `gh` and run
`uv run --with markdown-it-py scripts/build_site.py --readme`.

## Review button on GitHub

1. Install [Violentmonkey](https://violentmonkey.github.io/get-it/).
2. Open [agentic-review.user.js](https://clang-tidy.com/agentic-review/agentic-review.user.js)
   and click **Install**.

Click the verdict under the PR title to open the review. In **Files changed**, use the controls
under the PR title to filter or hide local comments. **Other** lists findings without a visible
line. If the commit changed, **Review outdated** shows the reviewed SHA.
Use **Show old review** to see the original findings and source links without
attaching them to the new diff. **Cannot verify diff** means the script could
not determine the commit. Use **Retry review** if loading failed.
**Copy comment** copies the original Markdown with `AI-generated review` and a blank line prepended, including when you copy manually after a clipboard error. Keep that disclosure when sharing. The script never posts to GitHub.
**Technical details** holds extra evidence when available. The floating arrows and **Expand all** open findings without opening their details.

**CTIT** works even without a review. Open the panel to see possible false positives.
The script checks the public GitHub Actions summary for each displayed run when
the panel opens. **CTIT issue #…** links to the issue that triggered that run.
Manual runs, ambiguous links and failed lookups leave the button out.
Allow requests to `github.com` and
`patch-diff.githubusercontent.com` for the public PR diff. When CTIT has runs,
the script hashes the original bytes and caches the digest for two minutes
per PR, head and base. Reopen the page to pick up later runs. The site checks
the current patch at build time and compares the reviewed patch separately
when the review saved `patch_sha256`. Older reviews have no such evidence.

**Has AI FP** includes unverified patches, but excludes known outdated runs.
Counts are per run, never added across retries. Expand a project for AI FP
examples or open the full report for all warnings. Only new examples on a
matching patch with a comparable baseline and complete run are Critical
candidates. These labels do not change the review verdict.

## Review data

Agents save [Markdown](reviews/) for readers and [JSON](reviews/json/) for
tools. CI checks the [schema](review.schema.json) and matches each JSON review
to its Markdown header. All reviews require `version: 2`, even when `findings` is empty. Each open finding has one ready-to-send `comment` and optional `details`, for example:

```json
{
  "id": "ast-3",
  "severity": "critical",
  "category": "Correctness",
  "rules": ["bug"],
  "verified": "no",
  "path": "clang-tools-extra/clang-tidy/bugprone/UseAfterMoveCheck.cpp",
  "side": "RIGHT",
  "line": 471,
  "comment": "Binary `s * 2` also matches, so multiplication can trigger a dereference warning. Could you require one argument for `operator*` and test both overloads?",
  "details": {
    "reasoning": "`hasArgument(0, DeclRefMatcher)` binds the object in both overloads.",
    "reproducer": "```cpp\nstruct SmartHandle { int operator*(int) const; };\nvoid f(SmartHandle s) {\n  std::move(s);\n  s * 2; // No dereference\n}\n```",
    "suggested_fix": "Add `argumentCountIs(1)` to the overloaded `*` matcher in access-only mode. Keep `(*s).foo()` as the positive test.",
    "verification": "Static inspection found no arity check. This example was not run with a build of the PR.",
    "references": "- [Matcher at the reviewed revision](https://github.com/llvm/llvm-project/blob/b3dbdde73f35dad8f9ca383b712145117f203043/clang-tools-extra/clang-tidy/bugprone/UseAfterMoveCheck.cpp#L471)"
  }
}
```

Each section is an optional nonempty Markdown string. Omit sections that add nothing, and omit `details` if none remain. The card shows **Why this happens**, **Reproducer**, **Suggested fix**, **Verification** and **References** in that order inside one collapsed panel.

When updating a review, keep the IDs of open findings and recheck their evidence against the new head. Daily sync checks every review and repairs missing or outdated JSON from Markdown in v2 without re-reviewing the PR. It preserves the original metadata and finding IDs and leaves matching copies unchanged.

## Reviews

<!-- reviews:start -->
| PR | Title | Verdict | Last update |
|---|---|---|---|
| [#256476](https://github.com/llvm/llvm-project/pull/256476) | [[clang-tidy] Add bugprone-unique-ptr-non-virtual-destructor check](reviews/256476.md) | REQUEST CHANGES | 2026-12-27 |
| [#256422](https://github.com/llvm/llvm-project/pull/256422) | [[clang-tidy] Fix false positive in bugprone-tagged-union-member-count for templates](reviews/256422.md) | REQUEST CHANGES | 2026-12-27 |
| [#256245](https://github.com/llvm/llvm-project/pull/256245) | [[clang-tidy][docs] Rewrite top-level docs to Markdown [2/2]](reviews/256245.md) | APPROVE | 2026-12-27 |
| [#256411](https://github.com/llvm/llvm-project/pull/256411) | [[clang-tidy] Fix misc-no-recursion crash on Objective-C methods and blocks](reviews/256411.md) | APPROVE | 2026-12-26 |
| [#255715](https://github.com/llvm/llvm-project/pull/255715) | [[clang-tidy] Ignore signedness of bitwise shift counts](reviews/255715.md) | COMMENT | 2026-12-26 |
| [#254677](https://github.com/llvm/llvm-project/pull/254677) | [[clang][Analysis] Handle dependent member calls in findPointeeMemberMutation](reviews/254677.md) | COMMENT | 2026-12-26 |
| [#254604](https://github.com/llvm/llvm-project/pull/254604) | [[clang-tidy] Skip constant-evaluation-only throws in std-exception-baseclass (fixes #245912)](reviews/254604.md) | REQUEST CHANGES | 2026-12-26 |
| [#256244](https://github.com/llvm/llvm-project/pull/256244) | [[clang-tidy][docs] Rename top-level docs to Markdown [2/2]](reviews/256244.md) | APPROVE | 2026-12-25 |
| [#256242](https://github.com/llvm/llvm-project/pull/256242) | [[clang-tidy][docs] Rewrite top-level docs to Markdown [1/2]](reviews/256242.md) | APPROVE | 2026-12-25 |
| [#256241](https://github.com/llvm/llvm-project/pull/256241) | [[clang-tidy][docs] Rename top-level docs to Markdown [1/2]](reviews/256241.md) | APPROVE | 2026-12-25 |
| [#256111](https://github.com/llvm/llvm-project/pull/256111) | [[FlowSensitive][Expected] Model GoogleTest `ASSERT_TRUE` and `ASSERT_FALSE` in `UncheckedExpectedAccessModel`](reviews/256111.md) | REQUEST CHANGES | 2026-12-25 |
| [#256099](https://github.com/llvm/llvm-project/pull/256099) | [[clang][dataflow] Fix crash and false positives on `ASSERT_TRUE` with a temporary optional](reviews/256099.md) | APPROVE | 2026-12-24 |
| [#256071](https://github.com/llvm/llvm-project/pull/256071) | [[clang-tidy] Only check assert() conditions from macro arguments](reviews/256071.md) | REQUEST CHANGES | 2026-12-24 |
| [#256042](https://github.com/llvm/llvm-project/pull/256042) | [[clang-tidy] Fix crash in bugprone-implicit-widening-of-multiplicatio…](reviews/256042.md) | COMMENT | 2026-12-24 |
| [#255970](https://github.com/llvm/llvm-project/pull/255970) | [[clang-tidy] Don't print unspellable types in use-trailing-return-type](reviews/255970.md) | REQUEST CHANGES | 2026-12-24 |
| [#244989](https://github.com/llvm/llvm-project/pull/244989) | [[clang-tidy] Validate macro expansions before enum conversion](reviews/244989.md) | REQUEST CHANGES | 2026-12-24 |
| [#243430](https://github.com/llvm/llvm-project/pull/243430) | [[clang-tidy] Start the largest files first in run-clang-tidy](reviews/243430.md) | COMMENT | 2026-12-24 |
| [#242955](https://github.com/llvm/llvm-project/pull/242955) | [[clang-tidy] Add readability-redundant-override check](reviews/242955.md) | REQUEST CHANGES | 2026-12-24 |
| [#242945](https://github.com/llvm/llvm-project/pull/242945) | [[clang-tidy] Detect redundant control flow in nested scopes](reviews/242945.md) | REQUEST CHANGES | 2026-12-24 |
| [#181570](https://github.com/llvm/llvm-project/pull/181570) | [[clang-tidy] Add bugprone-smart-ptr-initialization check](reviews/181570.md) | REQUEST CHANGES | 2026-12-24 |
| [#255762](https://github.com/llvm/llvm-project/pull/255762) | [Disable the warning about replacing `assert` with `static_assert` in .clang-tidy](reviews/255762.md) | APPROVE | 2026-12-23 |
| [#255572](https://github.com/llvm/llvm-project/pull/255572) | [[LoopFlatten] Clear samesign when flattening loops](reviews/255572.md) | REQUEST CHANGES | 2026-12-23 |
| [#253669](https://github.com/llvm/llvm-project/pull/253669) | [[clang-tidy][misc] Avoid false positive in const-correctness for decl…](reviews/253669.md) | REQUEST CHANGES | 2026-12-23 |
| [#252903](https://github.com/llvm/llvm-project/pull/252903) | [[clang-tidy]  in `readability-isolation-declaration-check`  supressed wrong fix-its on case of reference decl in type collide with variable](reviews/252903.md) | REQUEST CHANGES | 2026-12-23 |
| [#247637](https://github.com/llvm/llvm-project/pull/247637) | [[clang-tidy] Fix duplicated struct body in modernize-use-using](reviews/247637.md) | REQUEST CHANGES | 2026-12-23 |
| [#245347](https://github.com/llvm/llvm-project/pull/245347) | [[clang-tidy][false-positive] misc-const-correctness warns for expression dependent on pack expansion](reviews/245347.md) | REQUEST CHANGES | 2026-12-23 |
| [#242598](https://github.com/llvm/llvm-project/pull/242598) | [[clang-tidy] fix  sideeffect in conjunction and add support for disjunction and conjuction chain in bugprone-redundant-branch-condition-check](reviews/242598.md) | REQUEST CHANGES | 2026-12-22 |
| [#254699](https://github.com/llvm/llvm-project/pull/254699) | [[clang-tidy] Fix false positives in misc-static-assert with glibc 2.44](reviews/254699.md) | COMMENT | 2026-12-21 |
| [#254603](https://github.com/llvm/llvm-project/pull/254603) | [[clang-tidy] Skip constexpr suggestions for macros expanded in directives](reviews/254603.md) | COMMENT | 2026-12-21 |
| [#254602](https://github.com/llvm/llvm-project/pull/254602) | [[clang-tidy] Avoid duplicating lambdas in isolate-declaration fixes (fixes #247067)](reviews/254602.md) | COMMENT | 2026-12-21 |
| [#235711](https://github.com/llvm/llvm-project/pull/235711) | [[clang-tidy] Add Base URI support to SARIF output](reviews/235711.md) | REQUEST CHANGES | 2026-12-21 |
| [#240117](https://github.com/llvm/llvm-project/pull/240117) | [[clang-tidy] Fix use-trailing-return-type insert location for lambdas](reviews/240117.md) | REQUEST CHANGES | 2026-12-20 |
| [#240116](https://github.com/llvm/llvm-project/pull/240116) | [[clang-tidy] Add parameter clause in use-trailing-return-type lambda fixes](reviews/240116.md) | COMMENT | 2026-12-20 |
| [#253280](https://github.com/llvm/llvm-project/pull/253280) | [[clang-tidy] Add clangTidyMainNoInit for callers that own InitLLVM](reviews/253280.md) | APPROVE | 2026-12-19 |
| [#251551](https://github.com/llvm/llvm-project/pull/251551) | [[clang-tidy] Add `bugprone-unchecked-expected-access` check [PR 5/5]](reviews/251551.md) | COMMENT | 2026-12-19 |
| [#231260](https://github.com/llvm/llvm-project/pull/231260) | [[clang-tidy] Fixed missing-std-forward false positives in lambdas](reviews/231260.md) | COMMENT | 2026-12-19 |
| [#247371](https://github.com/llvm/llvm-project/pull/247371) | [[clang-tidy] Add google-objc-protocol-order check](reviews/247371.md) | REQUEST CHANGES | 2026-12-18 |
| [#236086](https://github.com/llvm/llvm-project/pull/236086) | [[clang-tidy] Only flag uses of moved field in bugprone-use-after-move](reviews/236086.md) | COMMENT | 2026-12-18 |
| [#235410](https://github.com/llvm/llvm-project/pull/235410) | [[clang-tidy] Fix macro-repeated-side-effects false positive on assert](reviews/235410.md) | REQUEST CHANGES | 2026-12-18 |
| [#253564](https://github.com/llvm/llvm-project/pull/253564) | [[clang-tidy][docs] Rewrite objc, openmp and portability check docs in Markdown](reviews/253564.md) | APPROVE | 2026-12-17 |
| [#253563](https://github.com/llvm/llvm-project/pull/253563) | [[clang-tidy][docs] Rename objc, openmp and portability check docs to Markdown](reviews/253563.md) | APPROVE | 2026-12-17 |
| [#253426](https://github.com/llvm/llvm-project/pull/253426) | [[include-cleaner] Count a derived-to-base conversion as a use of the derived class](reviews/253426.md) | REQUEST CHANGES | 2026-12-17 |
| [#235716](https://github.com/llvm/llvm-project/pull/235716) | [[clang-tidy] Cache completed exception analyses within a traversal](reviews/235716.md) | COMMENT | 2026-12-17 |
| [#230133](https://github.com/llvm/llvm-project/pull/230133) | [[include-cleaner] Report project declarations of standard library names](reviews/230133.md) | REQUEST CHANGES | 2026-12-17 |
| [#227870](https://github.com/llvm/llvm-project/pull/227870) | [[clang-tidy] Report invalid header filter regexes](reviews/227870.md) | COMMENT | 2026-12-17 |
| [#227600](https://github.com/llvm/llvm-project/pull/227600) | [[clang-tidy][doc] Document that Class* options apply only to static members](reviews/227600.md) | COMMENT | 2026-12-17 |
| [#217627](https://github.com/llvm/llvm-project/pull/217627) | [[clang-tidy][docs] Document identifier-naming option fallbacks](reviews/217627.md) | APPROVE | 2026-12-17 |
| [#252958](https://github.com/llvm/llvm-project/pull/252958) | [ [clang-tidy] readability-redundant-smartptr-get: Handle type aliases ](reviews/252958.md) | REQUEST CHANGES | 2026-12-16 |
| [#245996](https://github.com/llvm/llvm-project/pull/245996) | [[clang-tidy] Allow disabling color in clang-tidy-diff](reviews/245996.md) | APPROVE | 2026-12-16 |
| [#245468](https://github.com/llvm/llvm-project/pull/245468) | [[clang-tidy] Report presumed location on preprocessed file](reviews/245468.md) | REQUEST CHANGES | 2026-12-16 |
| [#243931](https://github.com/llvm/llvm-project/pull/243931) | [[clang-tidy] Fix llvm-header-guard for nested llvm directories](reviews/243931.md) | REQUEST CHANGES | 2026-12-16 |
| [#242929](https://github.com/llvm/llvm-project/pull/242929) | [[clang-tidy] Handle inclusive array bounds in modernize-loop-convert](reviews/242929.md) | REQUEST CHANGES | 2026-12-16 |
| [#241556](https://github.com/llvm/llvm-project/pull/241556) | [[clang-tidy] Fix readability-trailing-comma after multi-line comments](reviews/241556.md) | APPROVE | 2026-12-16 |
| [#239637](https://github.com/llvm/llvm-project/pull/239637) | [[clang-tidy] Fix readability-redundant-parentheses removing required parentheses in address-of](reviews/239637.md) | APPROVE | 2026-12-16 |
| [#236597](https://github.com/llvm/llvm-project/pull/236597) | [[clang][Lex] Exclude leading escaped newlines from token ranges](reviews/236597.md) | REQUEST CHANGES | 2026-12-16 |
| [#234687](https://github.com/llvm/llvm-project/pull/234687) | [[clang-tidy][clangd] modernize-use-ranges: use token-based comma removal](reviews/234687.md) | COMMENT | 2026-12-16 |
| [#222159](https://github.com/llvm/llvm-project/pull/222159) | [[clang-tidy] Add performance-inefficient-container-assignment check](reviews/222159.md) | REQUEST CHANGES | 2026-12-16 |
| [#221961](https://github.com/llvm/llvm-project/pull/221961) | [[clang-tidy] Fix loading clang-tidy as a Clang frontend plugin](reviews/221961.md) | COMMENT | 2026-12-16 |
| [#208762](https://github.com/llvm/llvm-project/pull/208762) | [[clang-tidy] Fix invalid code generation for member typedefs in readability-use-std-min-max](reviews/208762.md) | REQUEST CHANGES | 2026-12-16 |
| [#200173](https://github.com/llvm/llvm-project/pull/200173) | [[clang-tidy] Change AllowCastToVoid default to true in bugprone-unused-return-value](reviews/200173.md) | APPROVE | 2026-12-16 |
| [#252701](https://github.com/llvm/llvm-project/pull/252701) | [[clang-tidy] Avoid invalid string comparison fixes for overloaded arrows](reviews/252701.md) | COMMENT | 2026-12-15 |
| [#251872](https://github.com/llvm/llvm-project/pull/251872) | [[clang-tidy] Add performance-unnecessary-const-ref-param check](reviews/251872.md) | REQUEST CHANGES | 2026-12-15 |
| [#251420](https://github.com/llvm/llvm-project/pull/251420) | [[clang][dataflow] Add bugprone-dataflow-dead-code checker](reviews/251420.md) | REQUEST CHANGES | 2026-12-15 |
| [#251325](https://github.com/llvm/llvm-project/pull/251325) | [[clang-tidy] Ignore deleted functions in exception-escape](reviews/251325.md) | APPROVE | 2026-12-15 |
| [#251028](https://github.com/llvm/llvm-project/pull/251028) | [[clang-tidy] Add IgnoreBadAlloc option to bugprone-exception-escape](reviews/251028.md) | REQUEST CHANGES | 2026-12-15 |
| [#250110](https://github.com/llvm/llvm-project/pull/250110) | [[clang-tidy] Fix later names of multi-name typedefs in modernize-use-using](reviews/250110.md) | REQUEST CHANGES | 2026-12-15 |
| [#249248](https://github.com/llvm/llvm-project/pull/249248) | [[clang-tidy] Ignore internal-linkage functions in concurrency-mt-unsafe](reviews/249248.md) | APPROVE | 2026-12-15 |
| [#246962](https://github.com/llvm/llvm-project/pull/246962) | [Fix UDL suffix false positive in default member initializer](reviews/246962.md) | REQUEST CHANGES | 2026-12-15 |
| [#246921](https://github.com/llvm/llvm-project/pull/246921) | [[clang-tidy] Preserve NaN semantics in De Morgan fixes](reviews/246921.md) | APPROVE | 2026-12-15 |
| [#246912](https://github.com/llvm/llvm-project/pull/246912) | [[clang-tidy]  Fix unnecessary-value-param AllowedTypes for specializations](reviews/246912.md) | REQUEST CHANGES | 2026-12-15 |
| [#242976](https://github.com/llvm/llvm-project/pull/242976) | [[clang-tidy] Qualify the AllowExplicitObjectParameters rationale](reviews/242976.md) | COMMENT | 2026-12-15 |
| [#242936](https://github.com/llvm/llvm-project/pull/242936) | [[clang-tidy] Avoid brace fixes across conditional compilation regions](reviews/242936.md) | COMMENT | 2026-12-15 |
| [#239430](https://github.com/llvm/llvm-project/pull/239430) | [[clang-tidy] Add portability-function-pointer-equality lint](reviews/239430.md) | COMMENT | 2026-12-15 |
| [#237775](https://github.com/llvm/llvm-project/pull/237775) | [[clang-tidy][readability] Fix comment misplacement in isolate-declaration](reviews/237775.md) | REQUEST CHANGES | 2026-12-15 |
| [#237768](https://github.com/llvm/llvm-project/pull/237768) | [[clang-tidy] Add PushLikeFunctions option to modernize-use-emplace](reviews/237768.md) | REQUEST CHANGES | 2026-12-15 |
| [#234722](https://github.com/llvm/llvm-project/pull/234722) | [[clang-tidy] Also check string_view in bugprone-string-literal-with-embedded-nul](reviews/234722.md) | COMMENT | 2026-12-15 |
| [#228604](https://github.com/llvm/llvm-project/pull/228604) | [[clang-tidy] Add `bugprone-rethrow-caught-exception` check](reviews/228604.md) | REQUEST CHANGES | 2026-12-15 |
| [#228399](https://github.com/llvm/llvm-project/pull/228399) | [[clang-tidy] readability-enum-initial-value: add AllowConsecutiveInitialValuesExceptLast](reviews/228399.md) | REQUEST CHANGES | 2026-12-15 |
| [#225804](https://github.com/llvm/llvm-project/pull/225804) | [[clang-tidy] Add `ReportAccessOnlyUseForTypes` option to `bugprone-use-after-move`](reviews/225804.md) | REQUEST CHANGES | 2026-12-15 |
| [#209657](https://github.com/llvm/llvm-project/pull/209657) | [[clang-tidy] Add performance-substr-self-assignment check](reviews/209657.md) | REQUEST CHANGES | 2026-12-15 |
| [#189962](https://github.com/llvm/llvm-project/pull/189962) | [[clang-tidy] Add `modernize-use-bit-cast` check](reviews/189962.md) | REQUEST CHANGES | 2026-12-15 |
<!-- reviews:end -->
