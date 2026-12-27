"""Optional CTIT snapshots. Never substitute a commit ID for the patch digest."""

import hashlib
import json
import re
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen

SITE = 'https://clang-tidy.com/CTIT-results/'
REVIEWS = Path(__file__).resolve().parent.parent / 'reviews'


def patch_hash(number):
    try:
        with urlopen(f'https://github.com/llvm/llvm-project/pull/{number}.diff', timeout=8) as response:
            data = response.read()
            if response.status == 200 and data.startswith(b'diff --git '):
                return hashlib.sha256(data).hexdigest()
    except (OSError, HTTPException, ValueError):
        pass
    return None


def fetch(number=None):
    path = f'pr/{number}' if number else 'index'
    try:
        with urlopen(f'{SITE}api/{path}.json', timeout=8) as response:
            data = json.load(response)
        if number and str(data['pr']) != str(number):
            return {}
        entries = {str(number): data['runs']} if number else data
        if not isinstance(entries, dict):
            return {}
        for pr, runs in entries.items():
            if not re.fullmatch('[1-9][0-9]{0,8}', pr) or not isinstance(runs, list):
                return {}
            for run in runs:
                if not re.fullmatch(r'run/[\w.-]+\.html', run['report']):
                    return {}
                if not isinstance(run['check'], str) or not isinstance(run['complete'], bool):
                    return {}
                if any(type(run[k]) is not int or run[k] < 0 for k in
                       ('fp', 'new', 'existing', 'warnings', 'unclassified', 'comparable', 'project_count')):
                    return {}
                if not number and not isinstance(run['groups'], dict):
                    return {}
                for example in run.get('new_examples', []):
                    if not all(isinstance(example[k], (str, int)) for k in ('project', 'file', 'line', 'column')):
                        return {}
                    if not isinstance(example['message'], str):
                        return {}
                if run['patch'] is not None and not re.fullmatch('[0-9a-f]{64}', run['patch']):
                    return {}
        return data
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        return {}


def match(run, digest):
    if not digest or not run['patch']:
        return 'unverified'
    return 'match' if run['patch'] == digest else 'outdated'


def baseline_status(run):
    """A baseline must use the same unpatched LLVM revision as this run."""
    if not run.get('baseline'):
        return 'missing'
    if (not run['patch'] or not 0 < run['comparable'] <= run['project_count'] or
            run.get('llvm_revision') != f"{run['baseline']}+patch:{run['patch']}"):
        return 'unverified'
    return 'comparable' if run['comparable'] == run['project_count'] else 'partial'


def history(reviews, number):
    path = reviews / 'ctit' / f'{number}.json'
    return json.loads(path.read_text()) if path.exists() else {}


def pending(reviews, number, runs):
    """Select unseen attempts before spending a GitHub request on the current diff."""
    if not runs:
        return {}
    seen = history(reviews, number)
    candidates = {}
    for run in runs:
        # CTIT's full ID includes the workflow run, attempt and architecture.
        key = run.get('id')
        if (not isinstance(key, str) or key in seen or not re.fullmatch(fr'pr-{number}-\d+-\d+-[\w.-]+', key)
                or run['report'] != f'run/{key}.html'):
            continue
        if run.get('repeat') or run.get('status') != 'COMPLETED' or not run['complete']:
            continue
        revision = run.get('llvm_revision')
        if not run['patch'] or not isinstance(revision, str) or not re.fullmatch(
                r'[0-9a-f]{40}\+patch:' + run['patch'], revision):
            continue
        # New checks often have no baseline: unknown examples are leads too.
        leads = run['fp'] - run['existing']
        if leads <= 0 or run['new'] > leads or run['fp'] > run['warnings']:
            continue
        candidates[key] = run
    return candidates


def has_examples(run):
    """Require the PR feed to account for every new or unknown FP before recording a run."""
    projects = run.get('projects')
    if not isinstance(projects, list) or len(projects) != run['project_count']:
        return False
    counts = {'new': 0, 'unknown': 0}
    for project in projects:
        if (not isinstance(project, dict) or project.get('status') != 'COMPLETED'
                or not project.get('name') or not isinstance(project.get('examples'), list)):
            return False
        for example in project['examples']:
            if not isinstance(example, dict):
                return False
            change = example.get('change')
            if change == 'existing':
                continue
            if (change not in ('new', 'unknown')
                    or not all(isinstance(example.get(k), str) and example[k].strip() for k in ('file', 'message'))
                    or not all(type(example.get(k)) is int and example[k] > 0 for k in ('line', 'column'))):
                return False
            counts[change] += 1
    return counts['new'] == run['new'] and sum(counts.values()) == run['fp'] - run['existing']
