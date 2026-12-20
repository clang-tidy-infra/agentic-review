"""Optional CTIT snapshots. Never substitute a commit ID for the patch digest."""

import hashlib
import json
import re
from http.client import HTTPException
from urllib.request import urlopen

SITE = 'https://clang-tidy.com/CTIT-results/'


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
                if run['patch'] and not re.fullmatch('[0-9a-f]{64}', run['patch']):
                    return {}
        return data
    except (OSError, HTTPException, ValueError, KeyError, TypeError):
        return {}


def match(run, digest):
    if not digest or not run['patch']:
        return 'unverified'
    return 'match' if run['patch'] == digest else 'outdated'
