"""Senior Digital Technology (stored as data-processing) in the discrepancy register.

- Refreshes the Data Processing line of every senior class in the checklist (s0).
- Writes section s13: per-class counts, the flat-20 CA rule, and every active
  senior student with no Digital Technology exam yet.

    python3 scripts/scores/dt_senior_register.py
"""
import html
import json
import re
from datetime import date
from pathlib import Path
import json as _tj, pathlib as _tp
TERM_ID = _tj.loads((_tp.Path(__file__).resolve().parents[1] / 'current_term.json').read_text())['term_id']  # scripts/current_term.json
TERM_TAG = TERM_ID[:9] + '_' + TERM_ID[10:]  # e.g. 2026-2027_T1


T = Path(__file__).resolve().parents[2]
F = T / f'scripts/scores/sources/ca_{TERM_TAG}/ca_discrepancies_{TERM_TAG}.html'
SUBJ = 'data-processing'
CLASSES = ['SS1 Science', 'SS1 Actuarial', 'SS2 Science', 'SS2 Actuarial', 'SS3 Science', 'SS3 Actuarial']
UNREAD = {'TCH-2026-116': 'exam written over a crossed-out 36; reads 21 or 28'}

ro = [s for s in json.loads((T / 'scripts/roster/students.json').read_text())['students'] if s['status'] == 'active']
rows = {r['student_id']: r for r in json.loads((T / f'scripts/scores/term_scores/{TERM_ID}.json').read_text())['rows']
        if r['subject_id'] == SUBJ}
flat = {e['student_id'] for e in json.loads((T / 'scripts/scores/applied/tendercare-scores-recordsheets-20261211e.json').read_text())['edits']}
flat |= {'TCH-2025-220'}  # release 50: exam from the office, CA by the same rule

s = F.read_text()
stats, missing = {}, []
for c in CLASSES:
    st = [x for x in ro if x['class_id'] == c]
    ca = sum(1 for x in st if rows.get(x['id'], {}).get('ca') is not None)
    ex = sum(1 for x in st if rows.get(x['id'], {}).get('exam') is not None)
    f20 = sum(1 for x in st if x['id'] in flat)
    stats[c] = (len(st), ca, ex, f20)
    missing += [(c, x) for x in sorted(st, key=lambda x: x['full_name'].lower()) if rows.get(x['id'], {}).get('exam') is None]

    # checklist line for this class
    m = re.search(r'<div class="ck"><div class="ckh"><b>%s</b>.*?</ul></div>' % re.escape(c), s, re.S)
    if not m:
        continue
    card = m.group(0)
    li = (f'<li class="done"><span class="box">✔</span>Digital Tech (Data Processing)'
          f'<span class="cnt">{ca}/{len(st)} · <span class="ex">exam {ex}</span></span></li>') if ca or ex else \
         '<li class="pending"><span class="box"></span>Digital Tech (Data Processing)<span class="cnt">—</span><span class=nt>no sheet yet</span></li>'
    card2 = re.sub(r'<li class="[a-z]+"><span class="box">[^<]*</span>(?:Data Processing|Digital Tech \(Data Processing\))<span class="cnt">.*?</li>', li, card, count=1, flags=re.S)
    items = re.findall(r'<li class="(done|pending)"', card2)
    d = items.count('done')
    card2 = re.sub(r'(<b>%s</b><span>)\d+/\d+( subjects)' % re.escape(c), rf'\g<1>{d}/{len(items)}\2', card2)
    card2 = re.sub(r'<i style="width:\d+%">', f'<i style="width:{round(100 * d / len(items))}%">', card2, count=1)
    s = s.replace(card, card2)

e = lambda t: html.escape(str(t))
crow = ''.join(f'<tr><td>{c}</td><td>{n}</td><td>{ca}/{n}</td><td>{ex}/{n}</td><td>{f}</td><td>{n - ex}</td></tr>'
               for c, (n, ca, ex, f) in stats.items())
mrow = ''.join(f'<tr><td>{e(c)}</td><td>{e(x["full_name"])}</td><td>{x["id"]}</td><td>'
               f'{e(UNREAD.get(x["id"], "CA " + str(rows[x["id"]]["ca"]) + " on record, no exam" if x["id"] in rows else "not on any Digital Technology sheet received"))}</td></tr>'
               for c, x in missing)
sec = (f'<section id="s13"><h2>Senior Digital Technology (Data Processing) <span class="n">{len(missing)}</span></h2>'
       '<p class="lead">Every senior Digital Technology score received in any session is entered: the SS1/SS2 exam sheets '
       '(release 30), SS3 CA and exam (42), SS1/SS2 CAs (43) and Oladipo Oluwabukola (50). Office rule of 11 December 2026: '
       'a senior Digital Technology record with no CA carries a flat 20 (release 44). A senior result whose only gap is '
       'Digital Technology is printed without the row.</p>'
       '<table><thead><tr><th>Class</th><th>Students</th><th>With CA</th><th>With exam</th><th>CA set to 20</th><th>No exam</th></tr></thead>'
       f'<tbody>{crow}</tbody></table>'
       '<p class="lead">Students still without a Digital Technology exam. Send the exam and the CA follows the flat-20 rule.</p>'
       f'<table><thead><tr><th>Class</th><th>Student</th><th>ID</th><th>Why</th></tr></thead><tbody>{mrow}</tbody></table></section>')
s = re.sub(r'<section id="s13">.*?</section>', '', s, flags=re.S)
i = s.rfind('</section>') + len('</section>')
s = s[:i] + sec + s[i:]
if 'href="#s13"' not in s:
    s = s.replace('</nav>', '<a href="#s13">Senior Digital Technology</a></nav>', 1)
s = re.sub(r'updated \d+ [A-Z][a-z]+ 2026', f'updated {date.today().day} {date.today():%B %Y}', s)
F.write_text(s)
print({c: v for c, v in stats.items()}, 'no exam:', len(missing))
