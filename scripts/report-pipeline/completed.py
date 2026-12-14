"""Students whose current-term result is complete, for the office PDF zips.

Junior (JSS): complete when heldback.py does not hold the student back
(every subject in the class list, CRS/IRS counted once, has CA and exam).
Senior (SS): complete when every subject the student has any score in has both
CA and exam, and no core subject is missing (English, Mathematics, Civic Education;
plus Physics and Chemistry in Science arms).

Writes /tmp/complete_ids.txt (one ID per line) and prints the incomplete
students per class with what is missing. Run heldback.py first.

Office rule (2026-12-11): incomplete results stay in the database and portal;
only completed students are printed.
"""
import json, os, subprocess, collections, sys
import json as _tj, pathlib as _tp
TERM_ID = _tj.loads((_tp.Path(__file__).resolve().parents[1] / 'current_term.json').read_text())['term_id']  # scripts/current_term.json
TERM_TAG = TERM_ID[:9] + '_' + TERM_ID[10:]  # e.g. 2026-2027_T1


HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, '../..') + '/'
subprocess.run([sys.executable, os.path.join(HERE, 'heldback.py')], check=True, stdout=subprocess.DEVNULL)
held = set(open('/tmp/held.txt').read().split())

ro = {s['id']: s for s in json.load(open(T + 'scripts/roster/students.json'))['students'] if s.get('status', 'active') == 'active'}
term = json.load(open(T + f'scripts/scores/term_scores/{TERM_ID}.json'))['rows']
NT = {'agriculture', 'basic-science', 'social-cit-ed'}
subs = collections.defaultdict(dict)
for r in term:
    if r['student_id'] in ro and r['subject_id'] not in NT and (r.get('ca') is not None or r.get('exam') is not None):
        subs[r['student_id']][r['subject_id']] = (r.get('ca'), r.get('exam'))

# Senior core subjects every student in the arm takes; electives (Government,
# Accounting, Biology, Livestock, ...) vary by student and are not assumed.
CORE = {'english', 'mathematics', 'cit-heritage'}
core = {c: CORE | ({'physics', 'chemistry'} if c.endswith('Science') else set())
        for c in {s['class_id'] for s in ro.values() if s['class_id'].startswith('SS')}}

complete, incomplete = [], collections.defaultdict(list)
for sid, s in ro.items():
    if not subs.get(sid):
        continue  # no score this term: phased out, never printed
    if s['class_id'].startswith('JSS'):
        ok = sid not in held
        why = 'held back (see heldback.py)'
    else:
        gaps = [f"{sub}: {'no CA' if c is None else 'no exam'}" for sub, (c, e) in sorted(subs[sid].items()) if c is None or e is None]
        gaps += [f"{sub}: no CA, no exam" for sub in sorted(core.get(s['class_id'], ())) if sub not in subs[sid]]
        # Office 2026-12-11: a senior result whose only gap is Digital Technology is printed.
        ok = not [g for g in gaps if not g.startswith('data-processing')]
        why = '; '.join(gaps)
    (complete.append(sid) if ok else incomplete[s['class_id']].append(f"{s['full_name']} | {why}"))

open('/tmp/complete_ids.txt', 'w').write('\n'.join(sorted(complete)))
per = collections.Counter(ro[i]['class_id'] for i in complete)
for c in sorted(set(per) | set(incomplete)):
    print(f"{c}: {per[c]} complete, {len(incomplete[c])} incomplete")
    for line in incomplete[c]:
        print('   ', line)
print(f"total complete: {len(complete)}")
