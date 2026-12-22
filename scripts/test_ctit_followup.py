import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ctit
import find_prs
import prepare_review
import record_ctit

HEAD = 'a' * 40
BASE = 'b' * 40
DIGEST = 'c' * 64
FIRST = 'pr-42-123-1-ARM64'
RETRY = 'pr-42-123-2-ARM64'


def run(key=FIRST, **changes):
    example = {'change': 'new' if changes.get('new', 1) else 'unknown',
               'file': 'x.cpp', 'line': 3, 'column': 4, 'message': 'example'}
    return {
        'id': key, 'report': f'run/{key}.html', 'check': 'misc-example', 'patch': DIGEST,
        'llvm_revision': f'{BASE}+patch:{DIGEST}', 'status': 'COMPLETED', 'complete': True,
        'fp': 1, 'new': 1, 'existing': 0, 'warnings': 1, 'unclassified': 0, 'groups': {'lib': 1},
        'baseline': BASE, 'comparable': 1, 'project_count': 1,
        'projects': [{'name': 'lib', 'status': 'COMPLETED', 'examples': [example]}],
        **changes,
    }


def active(number=42, head=HEAD):
    return {'number': number, 'head_sha': head, 'author': None,
            'files': {'nodes': [{'path': 'clang-tools-extra/clang-tidy/x.cpp'}]}}


class FollowupTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.out = self.root / 'prepared'
        reviews = self.root / 'reviews'
        (reviews / 'json').mkdir(parents=True)
        self.enterContext(patch.object(ctit, 'REVIEWS', reviews))
        self.md = reviews / '42.md'
        self.md.write_text(f'---\nhead_sha: {HEAD}\n---\nEarlier finding')
        self.structured = reviews / 'json/42.json'
        self.structured.write_text(json.dumps({'head_sha': HEAD, 'findings': [{'id': 'keep'}]}))
        self.digest = self.enterContext(patch('ctit.patch_hash', return_value=DIGEST))
        self.llvm = self.enterContext(patch('find_prs.api'))
        self.quiet = {'state': 'open', 'head': {'sha': HEAD}, 'title': 'Change a check',
                      'html_url': 'https://github.com/llvm/llvm-project/pull/42',
                      'draft': False, 'user': None, 'updated_at': '2020-01-01T00:00:00Z'}
        self.llvm.return_value = json.dumps(self.quiet)
        self.get = self.enterContext(patch('ctit.urlopen'))

    def discover(self, runs, *recent):
        self.get.return_value = io.BytesIO(json.dumps({'42': runs}).encode())
        with (patch('find_prs.recent', return_value=recent),
              patch('sys.argv', ['find_prs.py']), patch('sys.stdout', new_callable=io.StringIO) as out):
            find_prs.main()
        return json.loads(out.getvalue())

    def prepare(self, runs, *args, head=HEAD, state='OPEN'):
        skill = self.root / 'skills/clang-tidy-review'
        (skill / 'references').mkdir(parents=True, exist_ok=True)
        for name in ('SKILL.md', 'references/review-guidelines.md', 'references/robust-check-guidelines.md'):
            (skill / name).touch()
        self.get.return_value = io.BytesIO(json.dumps({'pr': 42, 'runs': runs}).encode())
        refs = json.dumps({'number': 42, 'headRefOid': head, 'baseRefOid': BASE, 'state': state, 'files': []})
        argv = ['prepare_review.py', '42', '--skills', str(self.root), '--out', str(self.out), *args]
        with (patch('sys.argv', argv), patch('sys.stdout', new_callable=io.StringIO),
              patch('subprocess.check_output', return_value='d' * 40),
              patch('prepare_review.gh', side_effect=[refs, 'diff', '[]', '[]', '[]', refs])):
            prepare_review.main()
        return json.loads((self.out / 'ctit.json').read_text())

    def test_quiet_legacy_review_followed_once_per_attempt(self):
        before = self.md.read_bytes(), self.structured.read_bytes()
        action, = self.discover([run(), run()])['to_review']
        self.llvm.assert_called_once_with('repos/llvm/llvm-project/pulls/42')
        self.assertEqual(action['action'], 'ctit')
        self.assertEqual(action['run_ids'], [FIRST])
        self.assertEqual(action['patch_sha256'], DIGEST)
        result = self.prepare([run(), run(RETRY, repeat=True)], '--ctit-only')
        self.assertEqual([r['id'] for r in result['runs']], [FIRST])
        self.assertEqual(result['runs'][0]['baseline_status'], 'comparable')
        self.assertEqual(result['runs'][0]['reviewed_patch'], 'match')
        self.assertFalse((self.out / 'since.diff').exists())
        # Even an inconclusive assessment consumes only what the reviewer saw.
        with self.assertRaises(SystemExit):
            record_ctit.record(self.out, [RETRY])
        self.assertEqual(self.discover([run()])['to_review'], [action])
        record_ctit.record(self.out, [FIRST])
        self.assertEqual(self.discover([run()])['to_review'], [])
        retry, = self.discover([run(RETRY), run()])['to_review']
        self.assertEqual(retry['run_ids'], [RETRY])
        self.prepare([run(RETRY), run()], '--ctit-only')
        record_ctit.record(self.out, [RETRY])
        self.assertEqual(self.discover([run(), run(RETRY)])['to_review'], [])
        self.assertEqual((self.md.read_bytes(), self.structured.read_bytes()), before)

    def test_recent_pr_has_only_one_action_and_full_reviews_can_consume_attempts(self):
        result = self.discover([run()], active(), active(43))
        self.assertEqual([p['action'] for p in result['to_review']], ['ctit', 'full'])
        self.assertEqual(result['skipped'], [])
        self.llvm.assert_not_called()
        self.prepare([run()])
        record_ctit.record(self.out, [FIRST])
        skipped, = self.discover([run()], active())['skipped']
        self.assertEqual(skipped['reason'], 'head unchanged since review')
        update, = self.discover([run(RETRY)], active(head='e' * 40))['to_review']
        self.assertEqual((update['action'], update['previous_sha']), ('update', HEAD))

    def test_quiet_pr_must_be_reviewed_open_and_unchanged(self):
        for changes in ({'state': 'closed'}, {'head': {'sha': 'f' * 40}}):
            self.llvm.return_value = json.dumps({**self.quiet, **changes})
            self.assertEqual(self.discover([run()])['to_review'], [])
        self.md.unlink()
        self.llvm.reset_mock()
        self.assertEqual(self.discover([run()])['to_review'], [])
        self.llvm.assert_not_called()
        self.digest.assert_not_called()

    def test_no_signal_or_no_current_patch(self):
        for changes in ({'fp': 0, 'new': 0}, {'existing': 1, 'new': 0}, {'repeat': True},
                        {'complete': False}, {'status': 'FAILED'}, {'patch': None},
                        {'id': 'pr-99-123-1-ARM64'}, {'id': None}, {'llvm_revision': BASE},
                        {'report': 'run/other.html'}, {'fp': '1'}):
            with self.subTest(changes=changes):
                self.assertEqual(self.discover([run(**changes)], active())['to_review'], [])
        self.digest.assert_not_called()
        self.md.write_text(f'---\nhead_sha: {HEAD}\npatch_sha256: {DIGEST}\n---\n')
        for digest in (None, 'd' * 64):
            self.digest.return_value = digest
            self.assertEqual(self.discover([run()], active())['to_review'], [])

    def test_baseline_limits_do_not_turn_leads_into_regressions(self):
        for changes, expected in [({'baseline': None, 'comparable': 0, 'new': 0}, 'missing'),
                                  ({'baseline': 'f' * 40}, 'unverified'),
                                  ({'comparable': 0}, 'unverified'),
                                  ({'project_count': 2}, 'partial')]:
            with self.subTest(changes=changes):
                rows = self.prepare([run(**changes)], '--ctit-only')['runs']
                self.assertEqual(rows[0]['baseline_status'], expected)

    def test_preparation_rechecks_head_state_and_current_patch(self):
        with self.assertRaises(SystemExit):
            self.prepare([run(projects=[])], '--ctit-only')
        for changes in ({'state': 'MERGED'}, {'head': 'e' * 40}):
            with self.assertRaises(SystemExit):
                self.prepare([run()], '--ctit-only', **changes)
        self.digest.return_value = 'f' * 64
        with self.assertRaises(SystemExit):
            self.prepare([run()], '--ctit-only')
        self.assertFalse(self.out.exists())

    def test_partial_assessment_keeps_other_checks_pending(self):
        other = 'pr-42-456-1-X64'
        rows = [run(), run(other, check='misc-other')]
        action, = self.discover(rows, active())['to_review']
        self.assertEqual(action['run_ids'], [FIRST, other])
        self.prepare(rows, '--ctit-only')
        record_ctit.record(self.out, [other])
        remaining, = self.discover(rows, active())['to_review']
        self.assertEqual(remaining['run_ids'], [FIRST])
        self.assertEqual([r['id'] for r in self.prepare(rows, '--ctit-only')['runs']], [FIRST])

    def test_dropped_findings_and_stale_reviews_block_recording(self):
        self.prepare([run()], '--ctit-only')
        self.structured.write_text(json.dumps({'head_sha': HEAD, 'findings': []}))
        with self.assertRaisesRegex(SystemExit, 'keep'):
            record_ctit.record(self.out, [FIRST])
        self.md.write_text('head_sha: changed\n')
        with self.assertRaisesRegex(SystemExit, 'prepared head'):
            record_ctit.record(self.out, [FIRST])
        self.assertFalse((ctit.REVIEWS / 'ctit').exists())

    def test_optional_lookups_do_not_block_normal_work(self):
        self.llvm.side_effect = subprocess.CalledProcessError(1, 'gh')
        with patch('sys.stderr', new_callable=io.StringIO):
            self.assertEqual(self.discover([run()], active(43))['to_review'][0]['action'], 'full')
        self.get.side_effect = TimeoutError
        result = self.discover([run()], active(head='e' * 40), active(43))
        self.assertEqual([p['action'] for p in result['to_review']], ['update', 'full'])
        self.assertEqual(self.prepare([], '--previous-sha', HEAD), {})
        with self.assertRaises(SystemExit):
            self.prepare([], '--ctit-only')
        self.assertFalse((ctit.REVIEWS / 'ctit').exists())
