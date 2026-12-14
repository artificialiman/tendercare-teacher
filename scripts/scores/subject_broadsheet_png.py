"""One broadsheet PNG per subject per class arm: CA, exam, total, grade.

    python3 scripts/scores/subject_broadsheet_png.py [OUT_DIR]

Students are in alphabetical order (no positions). Core subjects list the whole
class; choice subjects (CRS/IRS, Agric/Further Maths, the Art and Commercial
electives) list the students on record and name, under the table, anyone with
no score in either option. Rows with no exam, no CA or no score at all are
highlighted and counted, and left out of the average. Grades use the
report-sheet bands.
"""
import html
import json
import os
import sys
from collections import Counter
from playwright.sync_api import sync_playwright
import json as _tj, pathlib as _tp
TERM_ID = _tj.loads((_tp.Path(__file__).resolve().parents[1] / 'current_term.json').read_text())['term_id']  # scripts/current_term.json
TERM_TAG = TERM_ID[:9] + '_' + TERM_ID[10:]  # e.g. 2026-2027_T1
TERM_WORD = {'1': 'First', '2': 'Second', '3': 'Third'}[TERM_ID[-1]] + ' Term'  # e.g. First Term
TERM_YEARS = TERM_ID[:9]  # e.g. 2026-2027


T = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../')
TERM = f'{TERM_ID}'
ro = {s['id']: s for s in json.load(open(T + 'scripts/roster/students.json'))['students'] if s.get('status', 'active') == 'active'}
R = json.load(open(T + f'scripts/scores/term_scores/{TERM}.json'))['rows']
sc = {(r['student_id'], r['subject_id']): (r.get('ca'), r.get('exam')) for r in R if r['student_id'] in ro}
NAME = {'english': 'English Language', 'mathematics': 'Mathematics', 'cca': 'Cultural & Creative Arts', 'crs': 'CRS', 'irs': 'IRS',
        'bt': 'Basic Technology', 'dt': 'Digital Technology', 'nve': 'National Values Education', 'phe': 'Physical & Health Education',
        'business-studies': 'Business Studies', 'history': 'History', 'horticulture': 'Horticulture', 'yoruba': 'Yoruba', 'french': 'French',
        'intermediate-science': 'Intermediate Science', 'computer': 'Computer', 'physics': 'Physics', 'chemistry': 'Chemistry',
        'biology': 'Biology', 'further-math': 'Further Mathematics', 'data-processing': 'Digital Technology', 'commerce': 'Commerce',
        'marketing': 'Marketing', 'agriculture': 'Agricultural Science', 'livestock': 'Livestock', 'economics': 'Economics',
        'cit-heritage': 'Civic Education', 'government': 'Government', 'literature': 'Literature in English', 'accounting': 'Accounting'}
ORDER = list(NAME)
NT_JSS = {'agriculture', 'basic-science', 'social-cit-ed'}
BANDS = [(75, 'A1'), (70, 'B2'), (65, 'B3'), (60, 'C4'), (55, 'C5'), (50, 'C6'), (45, 'D7'), (40, 'E8'), (0, 'F9')]
grade = lambda t: next(g for f, g in BANDS if t >= f)
num = lambda v: '–' if v is None else f'{v:g}'

CSS = """*{box-sizing:border-box}body{margin:0;background:#fffdf7;font-family:'DejaVu Sans',Arial,sans-serif;color:#1c2357}
#s{width:760px;padding:22px 26px 18px;background:#fffdf7}
.top{border-bottom:3px solid #1e7a46;padding-bottom:8px;margin-bottom:10px}
h1{font-size:15px;margin:0;letter-spacing:.06em;color:#3a1a5c}h2{font-size:21px;margin:6px 0 2px}
.sub{font-size:12.5px;display:flex;justify-content:space-between;color:#444}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{border:1px solid #b9bfd6;padding:4px 7px;text-align:center}
th{background:#3a1a5c;color:#fff;font-weight:600;font-size:12.5px}
td.n{text-align:left}tr.ne td{background:#fdeedd!important}tr.nc td{background:#fff6d6!important}tr.ns td{background:#fbe1e1!important}
td.flag{font-weight:700;color:#a3360f}.miss{font-size:12px;margin-top:8px;padding:7px 10px;border:1px solid #f0c9b8;background:#fff4ee}td.id{font-size:11.5px;color:#666}td.t{font-weight:700}
tbody tr:nth-child(even){background:#f3f0f8}td.x{color:#a0a6be}
.sum{display:flex;gap:18px;flex-wrap:wrap;font-size:12.5px;margin-top:10px;padding:8px 10px;background:#eef6f1;border:1px solid #cfe5d8}
.sum b{color:#1e7a46}.key{font-size:11px;color:#555;margin-top:6px}"""


CHOICE = {'crs', 'irs', 'agriculture', 'further-math', 'commerce', 'marketing', 'accounting', 'economics',
          'government', 'literature', 'history', 'yoruba', 'french', 'computer'}
PAIR = {'crs': 'irs', 'irs': 'crs', 'agriculture': 'further-math', 'further-math': 'agriculture'}


def choice(c, subj):
    if subj in ('crs', 'irs'):
        return True
    if c.startswith('JSS'):
        return subj in ('french', 'computer')
    return subj in CHOICE


def sheet(c, subj, st, note=''):
    jss = c.startswith('JSS')
    cmax, emax = (40, 60) if jss else (30, 70)
    rows, tots, miss = [], [], Counter()
    for i, s in enumerate(st, 1):
        ca, ex = sc.get((s['id'], subj), (None, None))
        cls = ''
        if ca is not None and ex is not None:
            t = ca + ex; tots.append(t)
            tail = f'<td class="t">{t:g}</td><td>{grade(t)}</td>'
        else:
            cls, lab = (('ns', 'NO SCORE') if ca is None and ex is None else ('ne', 'NO EXAM') if ex is None else ('nc', 'NO CA'))
            tail = f'<td class="t x">–</td><td class="flag">{lab}</td>'
            miss[lab] += 1
        rows.append(f'<tr class="{cls}"><td>{i}</td><td class="n">{html.escape(s["full_name"])}</td><td class="id">{s["id"]}</td>'
                    f'<td{" class=x" if ca is None else ""}>{num(ca)}</td><td{" class=x" if ex is None else ""}>{num(ex)}</td>{tail}</tr>')
    dist = Counter(grade(t)[0] for t in tots)
    summ = (f'<span>Complete: <b>{len(tots)} of {len(st)}</b></span>'
            + ''.join(f'<span>{k.capitalize()}: <b style="color:#a3360f">{miss[k]}</b></span>' for k in ('NO EXAM', 'NO CA', 'NO SCORE') if miss[k])
            + (f'<span>Average: <b>{sum(tots) / len(tots):.1f}</b></span><span>Highest: <b>{max(tots):g}</b></span>'
               f'<span>Lowest: <b>{min(tots):g}</b></span><span>Grades: <b>' + ' · '.join(f'{k} {dist[k]}' for k in 'ABCDEF' if dist[k]) + '</b></span>'
               if tots else ''))
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div id="s">
<div class="top"><h1>TENDER CARE COMPREHENSIVE COLLEGE · SUBJECT BROADSHEET</h1><h2>{html.escape(NAME[subj])}</h2>
<div class="sub"><span><b>{html.escape(c)}</b> · {TERM_WORD} {TERM_YEARS.replace('-', '/')}</span><span>CA {cmax} + Exam {emax} = 100</span></div></div>
<table><thead><tr><th>#</th><th>Student</th><th>ID</th><th>CA /{cmax}</th><th>Exam /{emax}</th><th>Total</th><th>Grade</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table><div class="sum">{summ}</div>{note}
<div class="key">Students in alphabetical order. Highlighted rows: NO EXAM (CA in, exam missing), NO CA (exam in, CA missing), NO SCORE (nothing received); these are left out of the average. Grades: A1 75+, B2 70–74, B3 65–69, C4 60–64, C5 55–59, C6 50–54, D7 45–49, E8 40–44, F9 below 40.</div>
</div></body></html>"""


def main(out):
    classes = sorted({s['class_id'] for s in ro.values() if s['class_id'].startswith(('JSS', 'SS1 S', 'SS1 A', 'SS2', 'SS3'))},
                     key=lambda c: (not c.startswith('JSS'), c))
    tmp = os.path.join(out, '_t.html'); n = 0
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 760, 'height': 600}, device_scale_factor=2)
        for c in classes:
            allst = sorted([s for s in ro.values() if s['class_id'] == c], key=lambda s: s['full_name'].lower())
            os.makedirs(os.path.join(out, c), exist_ok=True)
            k = 0
            for subj in ORDER:
                if c.startswith('JSS') and subj in NT_JSS:
                    continue
                has = lambda s, x: sc.get((s['id'], x), (None, None)) != (None, None)
                if not any(has(s, subj) for s in allst):
                    continue
                note = ''
                if choice(c, subj):
                    st = [s for s in allst if has(s, subj)]
                    other = PAIR.get(subj)
                    if other:
                        none = [s['full_name'] for s in allst if not has(s, subj) and not has(s, other)]
                        if none:
                            note = (f'<div class="miss"><b>No score in {html.escape(NAME[subj])} or {html.escape(NAME[other])} ({len(none)}):</b> '
                                    + html.escape(', '.join(none)) + '</div>')
                else:
                    st = allst
                k += 1
                open(tmp, 'w').write(sheet(c, subj, st, note))
                pg.goto('file://' + os.path.abspath(tmp))
                name = NAME[subj].replace('&', 'and')
                pg.locator('#s').screenshot(path=os.path.join(out, c, f'{k:02d} {c} {name}.png'))
                n += 1
        b.close()
    os.remove(tmp)
    print(n, 'subject broadsheets in', out)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else f'Tendercare Subject Broadsheets {TERM_YEARS} {TERM_WORD}')
