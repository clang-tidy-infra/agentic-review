import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from validate_reviews import ROOT, validate


class ReviewFormatTest(unittest.TestCase):
    def setUp(self):
        self.validator = Draft202012Validator(json.loads((ROOT / 'review.schema.json').read_text()))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root / 'json').mkdir()
        self.meta = dict(head_sha='a' * 40, rules_sha='b' * 40, reviewed_at='2026-12-01', verdict='APPROVE')
        self.disclosure = 'AI-generated review\n\n'
        self.comment = 'Nit: Could you use `empty()` here for clarity?'

    def check_review(self, version, **fields):
        meta = dict(self.meta, pr=version)
        header = '\n'.join(f'{k}: {v}' for k, v in meta.items())
        summary = self.disclosure + 'One naming nit.'
        (self.root / f'{version}.md').write_text(f'---\n{header}\n---\n{summary}\n\n{self.comment}')
        path = self.root / f'json/{version}.json'
        finding = dict(id='style-1', severity='nit', category='Impl', rules=['2.1'], **fields)
        path.write_text(json.dumps(dict(meta, version=version, summary=summary, findings=[finding])))
        validate(path, self.validator)

    def test_versions_have_distinct_finding_formats(self):
        legacy = dict(body='Use empty().', suggestion='Prefer the predicate.',
                      suggested_comment=self.disclosure + self.comment)
        self.check_review(1, **legacy)
        self.check_review(2, comment=self.comment)
        for key, value in legacy.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check_review(2, comment=self.comment, **{key: value})
        with self.assertRaises(ValueError):
            self.check_review(1, **legacy, comment=self.comment)

    def test_v2_requires_one_undisclosed_comment(self):
        for fields in [{}, {'comment': 'Missing nit prefix.'}, {'comment': self.disclosure + self.comment}]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.check_review(2, **fields)

    def test_v2_details_are_independently_optional(self):
        sections = dict(reasoning='The predicate handles lazy ranges.', reproducer='`if (r.size() == 0)`',
                        suggested_fix='`if (r.empty())`', verification='Compiled with Clang 20.',
                        references='[Source](https://github.com/llvm/llvm-project)')
        self.check_review(2, comment=self.comment, details=sections)
        for key, text in sections.items():
            self.check_review(2, comment=self.comment, details={key: text})
        for details in [{}, 'plain text', dict(sections, extra='unknown'), {'reasoning': '  '},
                        {'reproducer': []}, {'suggested_fix': self.comment}, {'verification': 'Verified: no'}]:
            with self.subTest(details=details), self.assertRaises(ValueError):
                self.check_review(2, comment=self.comment, details=details)
