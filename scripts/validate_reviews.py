"""Check structured reviews against the schema and their Markdown headers."""

import json
import os
import sys

from jsonschema import Draft202012Validator, FormatChecker

from build_site import ROOT, load


def validate(path, validator):
    errors = []
    markdown = path.parent.parent / f"{path.stem}.md"
    try:
        meta, body = load(markdown)
    except (ValueError, OSError, RecursionError) as error:
        errors.append(f"{markdown.name}: {error}")
        meta, body = None, None
    try:
        review = json.loads(path.read_text())
    except (ValueError, OSError, RecursionError) as error:
        errors.append(f"{path.name}: {error}")
    else:
        for error in validator.iter_errors(review):
            field = error.json_path
            # jsonschema points to the parent for missing properties.
            if error.validator in ("required", "dependentRequired") and error.message.startswith("'"):
                field += "." + error.message.split("'")[1]
            errors.append(f"{path.name}: {field}: {error.message}")
        if isinstance(review, dict):
            for error in review_errors(review, path.stem, meta, body):
                errors.append(f"{path.name}: {error}")
    if errors:
        raise ValueError("\n".join(errors))
    return review["version"]


def review_errors(review, stem, meta, body):
    if "pr" in review and str(review["pr"]) != stem:
        yield "$.pr: PR number does not match filename"
    if meta is not None:
        for field in ("pr", "head_sha", "rules_sha", "reviewed_at", "verdict"):
            if field in review and str(review[field]) != meta.get(field):
                yield f"$.{field}: differs from Markdown"
        if review.get("patch_sha256") != meta.get("patch_sha256"):
            yield "$.patch_sha256: differs from Markdown"
        if isinstance(review.get("summary"), str) and review["summary"] not in body:
            yield "$.summary: differs from Markdown"

    findings = review.get("findings")
    if not isinstance(findings, list):
        return
    levels = [f.get("severity") for f in findings if isinstance(f, dict)]
    if levels.count("nit") > 5:
        yield "$.findings: more than five nits"
    verdict = ("REQUEST CHANGES" if "critical" in levels else
               "COMMENT" if "suggestion" in levels else "APPROVE")
    if ("verdict" in review and review["verdict"] != verdict and len(levels) == len(findings)
            and all(level in ("critical", "suggestion", "nit") for level in levels)):
        yield f"$.verdict: expected {verdict} for these findings"
    ids = set()
    for index, finding in enumerate(findings):
        if not isinstance(finding, dict):
            continue
        field = f"$.findings[{index}]"
        key = finding.get("id")
        if isinstance(key, str):
            if key in ids:
                yield f"{field}.id: duplicate finding id: {key}"
            ids.add(key)
        rules = finding.get("rules")
        if isinstance(rules, list) and "bug" in rules and "verified" not in finding:
            yield f"{field}.verified: missing verification status"
        details = finding.get("details")
        comment = finding.get("comment")
        if isinstance(details, dict):
            for section, text in details.items():
                if not isinstance(text, str):
                    continue
                if isinstance(comment, str) and text.strip() == comment.strip():
                    yield f"{field}.details.{section}: repeats comment"
                if section == "verification" and text.strip().lower().rstrip(".") == "verified: no":
                    yield f"{field}.details.verification: only repeats metadata"
        draft = finding.get("suggested_comment")
        if (review.get("version") == 1 and finding.get("severity") == "nit"
                and isinstance(draft, str) and not draft.startswith("AI-generated review\n\nNit: ")):
            yield f"{field}.suggested_comment: missing Nit: prefix"
        start, end = finding.get("start_line"), finding.get("line")
        if isinstance(start, (int, float)) and isinstance(end, (int, float)) and start > end:
            yield f"{field}.start_line: start_line exceeds line"


def main(directory):
    schema = json.loads((ROOT / "review.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    stems = {p.stem for p in directory.glob("*.md")} | {p.stem for p in directory.glob("json/*.json")}
    versions = {1: 0, 2: 0}
    invalid = 0
    for stem in sorted(stems):
        path = directory / "json" / f"{stem}.json"
        try:
            version = validate(path, validator)
        except ValueError as error:
            invalid += 1
            print(error, file=sys.stderr)
        else:
            versions[version] += 1
            print(f"Validated {path.name}")

    total = len(stems)
    progress = versions[2] / total if total else 0
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as output:
            print("## Review validation\n", file=output)
            print("| Total reviews | Schema v1 | Schema v2 | Invalid | Migration progress |", file=output)
            print("| ---: | ---: | ---: | ---: | ---: |", file=output)
            print(f"| {total} | {versions[1]} | {versions[2]} | {invalid} | {progress:.2%} |", file=output)
    return int(invalid > 0)


if __name__ == "__main__":
    sys.exit(main(ROOT / "reviews"))
