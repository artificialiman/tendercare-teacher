"""Performance report for 2026/2027 T1: subject averages and best students by arm, class, department and subject.

Read-only analytics; run after ingest + generate_teacher_data.py.
A result is CA + exam (out of 100) and is counted only when both are in.
Students are ranked only on the subjects their whole group has results for (>= 80% of the group),
and only if they have a result in every one of those subjects, so rankings compare like with like.
"""
import json, re, html, datetime
from pathlib import Path
from collections import defaultdict
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch

T = Path(__file__).resolve().parents[2]
OUT = T / 'scripts/scores/sources/ca_2026-2027_T1'
td = (T / 'src/lib/teacherData.ts').read_text()
arr = lambda n: json.loads(re.search(rf'export const {n}\b[^=]*= \(?(\[.*?\])(?:\)| as |;)', td, re.S).group(1))
SUBJ = {s['id']: s['name'] for s in arr('subjects')}
SUBJ.update({'cit-heritage': 'Civic', 'bt': 'Basic Tech'})
classes = sorted(arr('classes'), key=lambda c: c['sort_order'])
ARMS = [c['id'] for c in classes if c['id'] != 'SS1 Unassigned']
roster = {s['id']: s for s in json.loads((T / 'scripts/roster/students.json').read_text())['students'] if s['status'] == 'active'}
rows = json.loads((T / 'scripts/scores/term_scores/2026-2027-T1.json').read_text())['rows']
RES = defaultdict(dict)  # student -> subject -> total
for r in rows:
    if r['student_id'] in roster and r.get('ca') is not None and r.get('exam') is not None:
        RES[r['student_id']][r['subject_id']] = r['ca'] + r['exam']
members = defaultdict(list)
for sid, s in roster.items(): members[s['class_id']].append(sid)
level = lambda c: c[:4] if c.startswith('JSS') else c.split()[0]          # JSS1 / SS2
dept = lambda c: 'Junior school' if c.startswith('JSS') else 'Senior · ' + c.split()[1]
name = lambda sid: roster[sid]['full_name']
E = html.escape
COVER = 0.8

def ranking(sids, top):
    """Common subjects for the group, then students ranked by mean over them."""
    cnt = defaultdict(int)
    for s in sids:
        for sj in RES[s]: cnt[sj] += 1
    common = sorted(sj for sj, n in cnt.items() if n >= COVER * len(sids))
    if not common: return common, []
    scored = [(sum(RES[s][sj] for sj in common) / len(common), s) for s in sids if all(sj in RES[s] for sj in common)]
    scored.sort(key=lambda x: -x[0])
    out, rank = [], 0
    for i, (v, s) in enumerate(scored):
        if i == 0 or round(v, 1) != round(scored[i - 1][0], 1): rank = i + 1
        if rank > top: break
        out.append((rank, s, v))
    return common, out

def stats(vals):
    return (sum(vals) / len(vals), max(vals), min(vals), len(vals)) if vals else None

# ---- subject averages per arm ----
avg = {}  # (arm, subj) -> stats
for a in ARMS:
    by = defaultdict(list)
    for s in members[a]:
        for sj, v in RES[s].items(): by[sj].append(v)
    for sj, v in by.items(): avg[(a, sj)] = stats(v)
subs_seen = sorted({sj for (_, sj) in avg}, key=lambda s: SUBJ[s])

# ---- groups ----
GROUPS = [('Class arm', [(a, members[a]) for a in ARMS]),
          ('Class', [(l, [s for a in ARMS if level(a) == l for s in members[a]]) for l in dict.fromkeys(level(a) for a in ARMS)]),
          ('Department', [(d, [s for a in ARMS if dept(a) == d for s in members[a]]) for d in dict.fromkeys(dept(a) for a in ARMS)])]

# (the per-subject average chart is 3_subject_averages.png, made by analytics_pngs.py)

# ---- HTML ----
def table(head, body):
    return '<table><thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in body) + '</tbody></table>'

sec = []
# 1 subject averages, by department then arm
body = []
for d in dict.fromkeys(dept(a) for a in ARMS):
    arms = [a for a in ARMS if dept(a) == d]
    for sj in subs_seen:
        cells = [avg.get((a, sj)) for a in arms]
        if not any(cells): continue
        allv = [RES[s][sj] for a in arms for s in members[a] if sj in RES[s]]
        m, hi, lo, n = stats(allv)
        best = max((s for a in arms for s in members[a] if sj in RES[s]), key=lambda s: RES[s][sj])
        body.append([E(d), f'<b>{E(SUBJ[sj])}</b>', f'<b>{m:.1f}</b>', n, hi, lo,
                     ' · '.join(f'{E(a)} {c[0]:.0f}' for a, c in zip(arms, cells) if c), f'{E(name(best))} ({E(roster[best]["class_id"])})'])
sec.append(('Average result per subject', 'Department average over every student with a result, then each arm. CA + exam out of 100.',
            table(['Department', 'Subject', 'Average', 'Students', 'Highest', 'Lowest', 'By arm', 'Top scorer'], body)))

# 2-4 best students by arm, class, department
for title, groups in GROUPS:
    top = 3 if title == 'Class arm' else 5
    body = []
    for g, sids in groups:
        common, ranked = ranking(sids, top)
        subs = ', '.join(SUBJ[s] for s in common) or '—'
        if not ranked:
            body.append([f'<b>{E(g)}</b>', '', '<span class="mut">not enough complete results yet</span>', '', E(subs)]); continue
        for k, (rk, s, v) in enumerate(ranked):
            body.append([f'<b>{E(g)}</b>' if k == 0 else '', rk, E(name(s)) + ('' if title == 'Class arm' else f' <span class="mut">{E(roster[s]["class_id"])}</span>'), f'{v:.1f}', E(subs) if k == 0 else ''])
    sec.append((f'Best students per {title.lower()}',
                f'Top {top}. Ranked on the average over the subjects at least 80% of the {title.lower()} have results in; a student needs a result in every one of them to be ranked.',
                table([title, 'Rank', 'Student', 'Average', 'Over these subjects'], body)))

# 5 best per subject, per class
body = []
for l in dict.fromkeys(level(a) for a in ARMS):
    arms = [a for a in ARMS if level(a) == l]
    for sj in subs_seen:
        got = sorted(((RES[s][sj], s) for a in arms for s in members[a] if sj in RES[s]), key=lambda x: -x[0])
        if not got: continue
        cut = got[min(2, len(got) - 1)][0]
        tops = [x for x in got if x[0] >= cut]
        body.append([f'<b>{E(l)}</b>', E(SUBJ[sj]), len(got), '<br>'.join(f'{v} — {E(name(s))} <span class="mut">{E(roster[s]["class_id"])}</span>' for v, s in tops)])
sec.append(('Best students per subject', 'Top 3 in each subject for each class (ties included), across its arms.',
            table(['Class', 'Subject', 'Students', 'Top results']+[], body)))

css = """:root{--cream:#F7F1E3;--purple:#3A1A5C;--purple2:#5B2D8E;--green:#1E7A46;--ink:#221a2b;--line:#e3d9c4}
*{box-sizing:border-box}body{margin:0;background:var(--cream);color:var(--ink);font:14px/1.45 Inter,system-ui,sans-serif}
header{background:var(--purple);color:#fff;padding:18px 28px;border-bottom:4px solid var(--green)}header h1{margin:0;font-size:21px}header p{margin:4px 0 0;opacity:.85;font-size:13px}
main{max-width:1180px;margin:0 auto;padding:18px}nav{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:14px}nav a{font-size:12px;color:var(--purple2);border:1px solid var(--line);background:#fff;border-radius:14px;padding:3px 10px;text-decoration:none}
section{background:#fff;border:1px solid var(--line);border-radius:8px;padding:14px 16px;margin-bottom:14px}h2{margin:0 0 4px;font-size:17px;color:var(--purple)}
.lead{margin:0 0 10px;color:#5a4f63;font-size:13px}table{width:100%;border-collapse:collapse;font-size:13px}
th{text-align:left;background:#f3ecfa;color:var(--purple);font-weight:600;padding:6px 8px;border-bottom:2px solid var(--purple2)}
td{padding:5px 8px;border-bottom:1px solid #eee5d3;vertical-align:top}.mut{color:#8a7f92;font-size:12px}img{max-width:100%}
@media print{body{background:#fff}nav{display:none}section{border:none;padding:0}}"""
doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
       f'<title>Performance — 2026/2027 First Term — Tender Care Comprehensive College</title><style>{css}</style></head><body>'
       f'<header><h1>Performance — subject averages and best students</h1><p>Tender Care Comprehensive College · 2026/2027 First Term · from results entered up to {datetime.date.today():%-d %B %Y} · a result is CA + exam out of 100, counted only when both are in</p></header><main>'
       '<nav>' + ''.join(f'<a href="#p{i}">{E(t)}</a>' for i, (t, _, _) in enumerate(sec)) + '</nav>'
       + ''.join(f'<section id="p{i}"><h2>{E(t)}</h2><p class="lead">{E(l)}</p>{b}</section>' for i, (t, l, b) in enumerate(sec))
       + '</main></body></html>')
(OUT / 'performance_2026-2027_T1.html').write_text(doc)
print('performance:', len(subs_seen), 'subjects with results;', sum(len(v) for v in RES.values()), 'results')
