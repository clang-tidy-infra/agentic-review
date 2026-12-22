"""Record explicitly assessed attempts from a prepared review, never the live feed."""

import argparse
import json
from pathlib import Path

import ctit
from find_prs import recorded_sha


def record(directory, ids):
    info = json.loads((directory / 'pr.json').read_text())
    number, head = info['number'], info['headRefOid']
    if not set(ids) <= set(info['ctit_run_ids']):
        raise SystemExit('Only record matching CTIT attempts from this preparation')
    review = json.loads((ctit.REVIEWS / 'json' / f'{number}.json').read_text())
    if (review['head_sha'] != head or recorded_sha(ctit.REVIEWS / f'{number}.md') != head):
        raise SystemExit('Both reviews must cover the prepared head')
    missing = set(info.get('previous_finding_ids', [])) - {f['id'] for f in review['findings']}
    if missing:
        raise SystemExit(f'CTIT follow-up dropped findings: {sorted(missing)}')

    history = ctit.history(ctit.REVIEWS, number)
    for key in ids:
        history[key] = {'head_sha': head, 'patch_sha256': info['patch_sha256']}
    path = ctit.REVIEWS / 'ctit' / f'{number}.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(history, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Output directory from prepare_review.py')
    parser.add_argument('ids', nargs='+', help='Full CTIT run IDs actually assessed')
    args = parser.parse_args()
    record(args.directory, args.ids)
