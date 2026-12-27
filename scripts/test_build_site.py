import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_site


class ReviewIndexTest(unittest.TestCase):
    def setUp(self):
        self.ctit = self.enterContext(patch('ctit.fetch', return_value={}))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.site = self.root / '_site'
        self.index = self.site / 'index.html'
        (self.root / 'reviews/json').mkdir(parents=True)
        (self.root / 'review.schema.json').write_text('{}')
        self.archive = self.site / 'archive.html'
        for pr in (1, 2, 3):
            (self.root / f'reviews/{pr}.md').write_text(
                f'---\npr: {pr}\ntitle: Review {pr}\nurl: https://example.org/{pr}\n'
                'verdict: APPROVE\nhead_sha: abc\nreviewed_at: 2020-01-01\n---\nBody')
            (self.root / f'reviews/json/{pr}.json').write_text(json.dumps({'pr': pr}))

    def build(self, *states, errors=None):
        repository = {f'p{i}': {'state': state} if state else None
                      for i, state in enumerate(states, 1)}
        response = json.dumps({'data': {'repository': repository}, 'errors': errors}).encode()
        if errors:
            response = subprocess.CalledProcessError(1, 'gh', output=response)
        with patch.object(build_site, 'ROOT', self.root), \
                patch('sys.argv', ['build_site.py']), \
                patch('subprocess.check_output', side_effect=[response]):
            build_site.main()

    @patch('sys.stderr', new_callable=io.StringIO)
    @patch('ctit.patch_hash', return_value=None)
    def test_not_found_skips_only_unavailable_prs(self, digest, stderr):
        run = dict(check='check', report='run/test.html', groups={}, fp=0, new=0,
                   existing=0, complete=True, warnings=0, unclassified=0)
        self.ctit.return_value = {'4': [run], '5': [run]}
        self.build('OPEN', None, 'MERGED', None, 'OPEN', errors=[
            {'type': 'NOT_FOUND', 'path': ['repository', 'p2']},
            {'type': 'NOT_FOUND', 'path': ['repository', 'p4']},
        ])
        index = self.index.read_text()
        self.assertIn('1.html', index)
        self.assertIn('5.html', index)
        self.assertNotIn('3.html', index)
        for pr in (2, 4):
            self.assertIn(f'PR #{pr}', stderr.getvalue())
            self.assertNotIn(f'{pr}.html', index)
        self.assertIn('Body', (self.site / '2.html').read_text())
        self.assertTrue((self.site / 'reviews/json/2.json').exists())
        self.assertIn('2.html', self.archive.read_text())
        self.assertNotIn('5.html', self.archive.read_text())
        manifest = json.loads((self.site / 'reviews.json').read_text())
        self.assertEqual({r['number'] for r in manifest}, {1, 2, 3})

    def test_global_error_preserves_last_index(self):
        self.build('OPEN', 'OPEN', 'MERGED')
        before = self.index.read_bytes()
        self.ctit.return_value = {'4': []}
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            self.build('CLOSED', 'CLOSED', 'MERGED', None, errors=[
                {'type': 'NOT_FOUND', 'path': ['repository', 'p4']},
                {'type': 'FORBIDDEN', 'message': 'Access denied'},
            ])
        self.assertEqual(before, self.index.read_bytes())

    def test_only_index_tracks_state(self):
        self.build('OPEN', 'CLOSED', 'MERGED')
        index = self.index.read_text()
        self.assertIn('<strong>1</strong>', index)
        self.assertIn('1.html', index)
        self.assertNotIn('2.html', index)
        self.assertNotIn('3.html', index)
        manifest = json.loads((self.site / 'reviews.json').read_text())
        self.assertEqual({r['number'] for r in manifest}, {1, 2, 3})
        self.assertIn('href="archive.html"', index)
        archive = self.archive.read_text()
        for pr in (1, 2, 3):
            self.assertIn(f'href="{pr}.html"', archive)
            self.assertIn('Body', (self.site / f'{pr}.html').read_text())
            self.assertEqual(json.loads((self.site / f'reviews/json/{pr}.json').read_text())['pr'], pr)
        self.build('CLOSED', 'OPEN', 'MERGED')
        self.assertIn('2.html', self.index.read_text())
        self.assertNotIn('1.html', self.index.read_text())

    @patch('ctit.patch_hash', return_value='a' * 64)
    def test_late_run_does_not_change_verdict(self, digest):
        run = dict(check='check', report='run/test.html', groups={'lib': 3},
                   patch='a' * 64, fp=3, new=1, existing=2, complete=True, warnings=4,
                   new_examples=[dict(project='lib', file='a.cpp', line=42, column=3, message='<warn>')],
                   baseline='base', comparable=1, project_count=1, unclassified=0)
        self.ctit.return_value = {'1': [run], '4': [run]}
        self.build('OPEN', 'CLOSED', 'MERGED', 'OPEN')
        text = (self.site / '1.html').read_text()
        self.assertIn('1 new · Critical candidates', text)
        self.assertIn('lib/a.cpp:42:3: &lt;warn&gt;', text)
        self.assertIn('2 existing', text)
        self.assertIn('Reviewed patch: unverified', text)
        self.assertIn('No review yet', (self.site / '4.html').read_text())
        self.assertIn('APPROVE', self.index.read_text())
        self.assertEqual(self.index.read_text().count('data-fp="yes"'), 2)
        self.assertEqual(len(json.loads((self.site / 'reviews.json').read_text())), 3)
        digest.return_value = 'b' * 64
        self.build('OPEN', 'CLOSED', 'MERGED', 'OPEN')
        self.assertIn('Outdated', self.index.read_text())
        self.assertNotIn('data-fp="yes"', self.index.read_text())
        self.assertNotIn('Critical candidates', (self.site / '1.html').read_text())

    def test_partial_response_preserves_last_index(self):
        self.build('OPEN', 'OPEN', 'MERGED')
        before = self.index.read_bytes()
        with self.assertRaisesRegex(ValueError, 'PR #3'):
            self.build('CLOSED', 'CLOSED')
        self.assertEqual(before, self.index.read_bytes())
