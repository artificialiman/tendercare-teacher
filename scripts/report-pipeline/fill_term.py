#!/usr/bin/env python3
"""
Fill the current term of every students/*.json from the office's term scores,
with Class Teacher's and Principal's comments (see comments.py).

    python3 fill_term.py                 # the term in scripts/current_term.json (default)
    python3 fill_term.py --term 2026-2027-T2

What goes on a report sheet:
- Subjects with both CA and exam: listed, totalled, graded, averaged.
- Subjects with only a CA or only an exam so far (office, 11 Dec 2026): shown
  with the missing column as a dash and counted as they stand, the missing
  part as 0, in the subject total, grade, term total and average.
- Subjects with no score at all: left off. They are either not taken by the
  student's department or not done yet.
A student with no score at all keeps the term as "not yet digitized".

Scores come from scripts/scores/term_scores/<term>.json, which holds the
office's record-sheet scores (the same data every teacher's device shows).

A class teacher's own comment, written in the teacher app and approved by the
office, replaces the automatic one: remark_overrides.json (written by
scripts/scores/ingest.py). The automatic comment is kept beside it as
teacher_remark_auto so the app can show both.
"""
import argparse
import json
import re
from pathlib import Path

from comments import principal_comment, teacher_comment
from generate import compute_class_term_stats, CLASS_PUBLISH_THRESHOLD

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
OVERRIDES = ROOT / 'remark_overrides.json'

REPORT_NAME = {
    'english': 'English Language', 'mathematics': 'Mathematics', 'cca': 'Cultural & Creative Arts',
    'crs': 'CRS', 'irs': 'IRS', 'bt': 'Basic Technology', 'dt': 'Digital Technology',
    'nve': 'National Values Education', 'phe': 'Physical & Health Education', 'business-studies': 'Business Studies',
    'history': 'History', 'horticulture': 'Horticulture', 'yoruba': 'Yoruba', 'french': 'French',
    'livestock': 'Livestock', 'cit-heritage': 'Civic Education', 'agriculture': 'Agricultural Science',
    'biology': 'Biology', 'government': 'Government', 'literature': 'Literature in English',
    'commerce': 'Commerce', 'marketing': 'Marketing', 'economics': 'Economics', 'accounting': 'Accounting',
    'further-math': 'Further Mathematics', 'physics': 'Physics', 'chemistry': 'Chemistry',
    'data-processing': 'Digital Technology', 'intermediate-science': 'Intermediate Science',
    'social-cit-ed': 'Social & Citizenship Education', 'computer': 'Computer Studies', 'basic-science': 'Basic Science',
}
TERM_NAMES = {1: 'First', 2: 'Second', 3: 'Third'}


def class_subject_order() -> dict[str, list[str]]:
    td = (REPO / 'src/lib/teacherData.ts').read_text()
    pairs = json.loads(re.search(r'export const classSubjects\b[^=]*= \(?(\[.*?\])(?:;\n| as )', td, re.S).group(1))
    out: dict[str, list[str]] = {}
    for c, s in pairs:
        out.setdefault(c, [])
        if s not in out[c]:
            out[c].append(s)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--term', default=json.loads((REPO / 'scripts/current_term.json').read_text())['term_id'])
    a = ap.parse_args()
    overrides = json.loads(OVERRIDES.read_text())["terms"].get(a.term, {}) if OVERRIDES.exists() else {}
    m = re.fullmatch(r'(\d{4})-(\d{4})-T([123])', a.term)
    year, term_name = f'{m[1]}/{m[2]}', TERM_NAMES[int(m[3])]

    rows = {}
    for r in json.loads((REPO / f'scripts/scores/term_scores/{a.term}.json').read_text())['rows']:
        rows[(r['student_id'], r['subject_id'])] = r
    order = class_subject_order()

    files = sorted((ROOT / 'students').glob('TCH-20*.json'))
    docs = {f: json.loads(f.read_text()) for f in files}
    stats = compute_class_term_stats(list(docs.values()))
    i = ['First', 'Second', 'Third'].index(term_name)

    filled = blank = 0
    results = {}  # student_id -> (file, term dict, average)
    for f, d in docs.items():
        sid, cls = d['student_id'], d['class_arm']
        ids = list(order.get(cls, []))
        ids += sorted({s for (st, s) in rows if st == sid and s not in ids})
        done, pending = [], []
        for s in ids:
            r = rows.get((sid, s))
            if not r:
                continue
            ca, ex = r.get('ca'), r.get('exam')
            if ca is not None and ex is not None:
                done.append({'name': REPORT_NAME.get(s, s), 'ca': ca, 'exam': ex})
            elif ca is not None or ex is not None:
                # Office 2026-12-11: counted as it stands, missing part as 0.
                pending.append({'name': REPORT_NAME.get(s, s), 'ca': ca, 'exam': ex, 'count_partial': True})
        y = next((y for y in d['years'] if y['academic_year'] == year), None)
        if y is None:
            y = {'academic_year': year, 'class_at_time': cls, 'is_current': True,
                 'terms': [{'term_name': n, 'digitized': False} for n in ('First', 'Second', 'Third')]}
            d['years'].append(y)
        if done or pending:
            t = {'term_name': term_name, 'digitized': True, 'subjects': done + pending,
                 'pending_subjects': [],
                 'teacher_remark': None, 'principal_remark': None}
            y['terms'][i] = t
            counted = [dict(x, ca=x['ca'] or 0, exam=x['exam'] or 0) for x in done + pending]
            results[sid] = (d, t, counted, sum(x['ca'] + x['exam'] for x in counted) / len(counted))
            filled += 1
        else:
            y['terms'][i] = {'term_name': term_name, 'digitized': False}
            blank += 1

    # Class position and class average, per arm, by term average.
    by_class = {}
    for sid, (d, t, done, avg) in results.items():
        by_class.setdefault(d['class_arm'], []).append((avg, sid))
    for cls, lst in by_class.items():
        cavg = sum(a for a, _ in lst) / len(lst)
        for avg, sid in lst:
            d, t, done, _ = results[sid]
            pos = 1 + sum(1 for a2, _ in lst if a2 > avg)
            t['teacher_remark'] = teacher_comment(sid, done, pos, len(lst), cavg)
            own = overrides.get(sid, {}).get('teacher_remark')
            if own:
                t['teacher_remark_auto'] = t['teacher_remark']
                t['teacher_remark'] = own
            # Earlier published terms on this student's record (same gate the report pages use).
            earlier = []
            for yy in d['years']:
                for k, tt in enumerate(yy['terms']):
                    if (yy['academic_year'], k) >= (year, i):
                        continue
                    st = stats.get((d['class_arm'], yy['academic_year'], tt['term_name']), {'pct': 0})
                    if tt.get('digitized') and st['pct'] >= CLASS_PUBLISH_THRESHOLD:
                        earlier += [x['ca'] + x['exam'] for x in tt.get('subjects', []) if x.get('ca') is not None and x.get('exam') is not None and x['ca'] + x['exam'] <= 100]  # skip impossible old entries
            t['principal_remark'] = principal_comment(sid, [x['ca'] + x['exam'] for x in done], earlier, d.get('entry_year') == year)

    for f, d in docs.items():
        f.write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
    print(f'{a.term}: {filled} report sheets filled ({len(results)} with at least one completed subject), {blank} students with no score')


if __name__ == '__main__':
    main()
