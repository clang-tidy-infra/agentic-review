"""Check structured reviews against the schema and their Markdown headers."""

import json

from jsonschema import Draft202012Validator, FormatChecker

from build_site import ROOT, load


def validate(path, validator):
    review = json.loads(path.read_text())
    for error in validator.iter_errors(review):
        raise ValueError(f"{error.json_path}: {error.message}")

    meta, body = load(path.parent.parent / f"{path.stem}.md")
    if str(review["pr"]) != path.stem:
        raise ValueError("PR number does not match filename")
    for field in ("pr", "head_sha", "rules_sha", "reviewed_at", "verdict"):
        if str(review[field]) != meta.get(field):
            raise ValueError(f"{field} differs from Markdown")

    if review.get("patch_sha256") != meta.get("patch_sha256"):
        raise ValueError("patch_sha256 differs from Markdown")
    if review["summary"] not in body:
        raise ValueError("summary differs from Markdown")
    levels = [f["severity"] for f in review["findings"]]
    if levels.count("nit") > 5:
        raise ValueError("more than five nits")
    verdict = ("REQUEST CHANGES" if "critical" in levels else
               "COMMENT" if "suggestion" in levels else "APPROVE")
    if review["verdict"] != verdict:
        raise ValueError(f"expected {verdict} for these findings")
    ids = set()
    for finding in review["findings"]:
        key = finding["id"]
        if key in ids:
            raise ValueError(f"duplicate finding id: {key}")
        ids.add(key)
        if "bug" in finding["rules"] and "verified" not in finding:
            raise ValueError(f"{key}: missing verification status")
        for section, text in finding.get("details", {}).items():
            if text.strip() == finding["comment"].strip():
                raise ValueError(f"{key}: {section} repeats comment")
            if section == "verification" and text.strip().lower().rstrip(".") == "verified: no":
                raise ValueError(f"{key}: verification only repeats metadata")
        if review["version"] == 1 and finding["severity"] == "nit" and not finding["suggested_comment"].startswith(
                "AI-generated review\n\nNit: "):
            raise ValueError(f"{key}: missing Nit: prefix")
        if "start_line" in finding and finding["start_line"] > finding["line"]:
            raise ValueError(f"{key}: start_line exceeds line")


if __name__ == "__main__":
    schema = json.loads((ROOT / "review.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    if {p.stem for p in (ROOT / "reviews").glob("*.md")} != {
            p.stem for p in (ROOT / "reviews/json").glob("*.json")}:
        raise SystemExit("Markdown and JSON review sets differ")
    for path in sorted((ROOT / "reviews/json").glob("*.json")):
        try:
            validate(path, validator)
        except (ValueError, OSError) as error:
            raise SystemExit(f"{path}: {error}")
        print(f"Validated {path.name}")
