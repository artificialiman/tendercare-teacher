#!/usr/bin/env python3
"""
Write the report-sheet comments of one term to static/office/remarks.json, so
class teachers can read them in the teacher app's Comments page and write
their own in place of the automatic one.

    python3 export_remarks.py                     # the term in scripts/current_term.json
    python3 export_remarks.py --term 2026-2027-T1

Run after fill_term.py (the release workflow does). The app fetches this file
only when the Comments page is opened, so it adds nothing to the app itself.

Each entry: student id -> [class teacher's comment as printed,
                           principal's comment,
                           automatic comment if a teacher's own replaced it, else null]
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
OUT = REPO / 'static' / 'office' / 'remarks.json'
TERM_NAMES = {'1': 'First', '2': 'Second', '3': 'Third'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--term', default=json.loads((REPO / 'scripts/current_term.json').read_text())['term_id'])
    ap.add_argument('--out', type=Path, default=OUT)
    a = ap.parse_args()
    y1, y2, n = a.term[:4], a.term[5:9], a.term[-1]
    year, term_name = f'{y1}/{y2}', TERM_NAMES[n]

    remarks = {}
    for f in sorted((ROOT / 'students').glob('TCH-20*.json')):
        d = json.loads(f.read_text())
        y = next((y for y in d['years'] if y['academic_year'] == year), None)
        t = next((t for t in (y or {}).get('terms', []) if t.get('term_name') == term_name), None)
        if t and t.get('teacher_remark'):
            remarks[d['student_id']] = [t['teacher_remark'], t.get('principal_remark'), t.get('teacher_remark_auto')]

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({
        'format': 'tendercare-office-remarks',
        'term_id': a.term,
        'published_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'remarks': remarks,
    }, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'{a.term}: {len(remarks)} comments written to {a.out.relative_to(REPO) if a.out.is_relative_to(REPO) else a.out}')


if __name__ == '__main__':
    main()
