import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_site


class ReviewIndexTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.site = self.root / '_site'
        self.index = self.site / 'index.html'
        (self.root / 'reviews/json').mkdir(parents=True)
        (self.root / 'review.schema.json').write_text('{}')
        (self.root / 'README.md').write_text('<!-- reviews:start -->\n<!-- reviews:end -->')
        for pr in (1, 2, 3):
            (self.root / f'reviews/{pr}.md').write_text(
                f'---\npr: {pr}\ntitle: Review {pr}\nurl: https://example.org/{pr}\n'
                'verdict: APPROVE\nhead_sha: abc\nreviewed_at: 2020-01-01\n---\nBody')
            (self.root / f'reviews/json/{pr}.json').write_text(json.dumps({'pr': pr}))

    def build(self, *states):
        repository = {f'p{i}': {'state': state} for i, state in enumerate(states, 1)}
        response = json.dumps({'data': {'repository': repository}})
        with patch.object(build_site, 'ROOT', self.root), \
                patch('sys.argv', ['build_site.py', '--readme']), \
                patch('subprocess.check_output', return_value=response):
            build_site.main()

    def test_only_index_tracks_state(self):
        self.build('OPEN', 'CLOSED', 'MERGED')
        index = self.index.read_text()
        self.assertIn('<strong>1</strong>', index)
        self.assertIn('1.html', index)
        self.assertNotIn('2.html', index)
        self.assertNotIn('3.html', index)
        manifest = json.loads((self.site / 'reviews.json').read_text())
        self.assertEqual({r['number'] for r in manifest}, {1, 2, 3})
        for pr in (2, 3):
            self.assertIn(f'reviews/{pr}.md', (self.root / 'README.md').read_text())
            self.assertIn('Body', (self.site / f'{pr}.html').read_text())
            self.assertEqual(json.loads((self.site / f'reviews/json/{pr}.json').read_text())['pr'], pr)
        self.build('CLOSED', 'OPEN', 'MERGED')
        self.assertIn('2.html', self.index.read_text())
        self.assertNotIn('1.html', self.index.read_text())

    def test_partial_response_preserves_last_index(self):
        self.build('OPEN', 'OPEN', 'MERGED')
        before = self.index.read_bytes()
        with self.assertRaisesRegex(ValueError, 'PR #3'):
            self.build('CLOSED', 'CLOSED')
        self.assertEqual(before, self.index.read_bytes())
