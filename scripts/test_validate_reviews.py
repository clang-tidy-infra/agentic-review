import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from jsonschema import Draft202012Validator

from validate_reviews import ROOT, main, validate


class ReviewFormatTest(unittest.TestCase):
    def setUp(self):
        self.validator = Draft202012Validator(json.loads((ROOT / 'review.schema.json').read_text()))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root / 'json').mkdir()
        self.meta = dict(head_sha='a' * 40, rules_sha='b' * 40, reviewed_at='2026-12-01', verdict='APPROVE')
        self.disclosure = 'AI-generated review\n\n'
        self.comment = 'Nit: Could you use `empty()` here for clarity?'

    def check_review(self, pr, **fields):
        meta = dict(self.meta, pr=pr)
        header = '\n'.join(f'{k}: {v}' for k, v in meta.items())
        summary = self.disclosure + 'One naming nit.'
        (self.root / f'{pr}.md').write_text(f'---\n{header}\n---\n{summary}\n\n{self.comment}')
        path = self.root / f'json/{pr}.json'
        finding = dict(id='style-1', severity='nit', category='Impl', rules=['2.1'], **fields)
        path.write_text(json.dumps(dict(meta, version=2, summary=summary, findings=[finding])))
        validate(path, self.validator)
        return path

    def test_archive_reports_all_errors_and_counts_each_review_once(self):
        self.check_review(1, comment=self.comment)
        self.check_review(2, comment=self.comment)
        markdown = (self.root / '2.md').read_text()
        for pr in (3, 4, 5):
            (self.root / f'{pr}.md').write_text(markdown.replace('pr: 2', f'pr: {pr}'))
        (self.root / 'json/3.json').write_text('{')
        review = json.loads((self.root / 'json/2.json').read_text())
        (self.root / 'json/6.json').write_text(json.dumps(dict(review, pr=6)))
        finding = review['findings'][0]
        review.update(pr=5, summary=[], findings=[None, dict(finding, id=[], rules=None, details=3),
                                                 finding, dict(finding, rules=['bug'], start_line=4)])
        (self.root / 'json/5.json').write_text(json.dumps(review))
        summary = self.root / 'summary'
        with patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(summary)), redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(main(self.root), 1)
        for location in ('3.json:', '4.json:', '5.json: $.summary:', '5.json: $.findings[0]:',
                         '5.json: $.findings[1].rules:', '5.json: $.findings[3].line:',
                         '5.json: $.findings[3].id: duplicate', '5.json: $.findings[3].verified:', '6.md:'):
            self.assertIn(location, errors.getvalue())
        self.assertIn('| Total reviews | Valid | Invalid |', summary.read_text())
        self.assertIn('| 6 | 2 | 4 |', summary.read_text())

    def test_empty_archive(self):
        summary = self.root / 'summary'
        with patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(summary)):
            self.assertEqual(main(self.root), 0)
        self.assertIn('| 0 | 0 | 0 |', summary.read_text())

    def test_v1_rejected_even_without_findings(self):
        path = self.check_review(1, comment=self.comment)
        review = json.loads(path.read_text())
        review.update(version=1, findings=[])
        path.write_text(json.dumps(review))
        with self.assertRaisesRegex(ValueError, r'\$\.version:'):
            validate(path, self.validator)

    def test_v2_rejects_legacy_fields(self):
        legacy = dict(body='Use empty().', suggestion='Prefer the predicate.',
                      suggested_comment=self.disclosure + self.comment)
        for key, value in legacy.items():
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                self.check_review(2, comment=self.comment, **{key: value})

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
