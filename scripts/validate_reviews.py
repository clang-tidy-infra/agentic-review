"""Check structured reviews against the schema and their Markdown headers."""

import json

from jsonschema import Draft202012Validator, FormatChecker

from build_site import ROOT, load


def validate(path, validator):
    review = json.loads(path.read_text())
    for error in validator.iter_errors(review):
        raise ValueError(f"{error.json_path}: {error.message}")

    meta, _ = load(path.parent.parent / f"{path.stem}.md")
    if str(review["pr"]) != path.stem:
        raise ValueError("PR number does not match filename")
    for field in ("pr", "head_sha", "reviewed_at", "verdict"):
        if str(review[field]) != meta.get(field):
            raise ValueError(f"{field} differs from Markdown")

    ids = set()
    for finding in review["findings"]:
        key = finding["id"]
        if key in ids:
            raise ValueError(f"duplicate finding id: {key}")
        ids.add(key)
        if "start_line" in finding and finding["start_line"] > finding["line"]:
            raise ValueError(f"{key}: start_line exceeds line")


if __name__ == "__main__":
    schema = json.loads((ROOT / "review.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for path in sorted((ROOT / "reviews/json").glob("*.json")):
        try:
            validate(path, validator)
        except (ValueError, OSError) as error:
            raise SystemExit(f"{path}: {error}")
        print(f"Validated {path.name}")
