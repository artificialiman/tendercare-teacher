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
import json as _tj, pathlib as _tp
TERM_ID = _tj.loads((_tp.Path(__file__).resolve().parents[1] / 'current_term.json').read_text())['term_id']  # scripts/current_term.json
TERM_TAG = TERM_ID[:9] + '_' + TERM_ID[10:]  # e.g. 2026-2027_T1


T = Path(__file__).resolve().parents[2]
OUT = T / f'scripts/scores/sources/ca_{TERM_TAG}'
td = (T / 'src/lib/teacherData.ts').read_text()
arr = lambda n: json.loads(re.search(rf'export const {n}\b[^=]*= \(?(\[.*?\])(?:\)| as |;)', td, re.S).group(1))
SUBJ = {s['id']: s['name'] for s in arr('subjects')}
SUBJ.update({'cit-heritage': 'Civic', 'bt': 'Basic Tech'})
classes = sorted(arr('classes'), key=lambda c: c['sort_order'])
ARMS = [c['id'] for c in classes if c['id'] != 'SS1 Unassigned']
roster = {s['id']: s for s in json.loads((T / 'scripts/roster/students.json').read_text())['students'] if s['status'] == 'active'}
rows = json.loads((T / f'scripts/scores/term_scores/{TERM_ID}.json').read_text())['rows']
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
(OUT / f'performance_{TERM_TAG}.html').write_text(doc)
print('performance:', len(subs_seen), 'subjects with results;', sum(len(v) for v in RES.values()), 'results')

# ---- PNG versions (for the status page and for sharing) ----
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image
SURF = '#fbf8f2'; INK = '#2a2233'; MUTED = '#7a7084'; PURPLE = '#3a1a5c'; GREEN = '#1e7a46'; GOLD = '#d9a400'
plt.rcParams.update({'font.family': 'Inter', 'font.size': 10})
STAMP = f'Tender Care Comprehensive College · 2026/2027 First Term · results entered up to {datetime.date.today():%-d %b %Y} · a result is CA + exam out of 100'
MEDAL = {1: GOLD, 2: '#9aa3ad', 3: '#b9824c'}

def cards_png(fname, title, sub, cards, ncols=3, lines_max=5):
    """cards: [(heading, note, [(rank, name, detail, value)])]"""
    rows = -(-len(cards) // ncols)
    ch = 0.62 + 0.31 * lines_max + 0.35
    W = 4.3 * ncols + 0.4; H = 1.45 + rows * (ch + 0.22) + 0.35
    fig = plt.figure(figsize=(W, H), dpi=170); fig.patch.set_facecolor(SURF)
    fig.text(0.3 / W, 1 - 0.25 / H, title, fontsize=17, fontweight='bold', color=PURPLE, va='top')
    fig.text(0.3 / W, 1 - 0.62 / H, sub, fontsize=9.5, color=MUTED, va='top')
    fig.text(0.3 / W, 0.12 / H, STAMP, fontsize=7.5, color=MUTED)
    ax = fig.add_axes([0, 0, 1, 1]); ax.axis('off'); ax.set_xlim(0, W); ax.set_ylim(H, 0)
    for k, (head, note, items) in enumerate(cards):
        r, c = divmod(k, ncols); x = 0.25 + c * 4.3; y = 1.15 + r * (ch + 0.22)
        ax.add_patch(FancyBboxPatch((x, y), 4.1, ch, boxstyle='round,pad=0,rounding_size=0.08', fc='#ffffff', ec='#e3d9c4', lw=0.8))
        ax.text(x + 0.15, y + 0.28, head, fontsize=11, fontweight='bold', color=PURPLE, va='center')
        ax.text(x + 0.15, y + 0.55, note, fontsize=7.3, color=MUTED, va='center')
        if not items:
            ax.text(x + 0.15, y + 0.95, 'Not enough complete results yet', fontsize=8.5, color=MUTED, va='center'); continue
        for i, (rk, nm, det, val) in enumerate(items[:lines_max]):
            yy = y + 0.92 + i * 0.31
            ax.add_patch(plt.Circle((x + 0.27, yy), 0.11, fc=MEDAL.get(rk, '#ddd5c6'), ec='none'))
            ax.text(x + 0.27, yy, str(rk), fontsize=7.5, ha='center', va='center', color='#fff' if rk in MEDAL else INK, fontweight='bold')
            nm_s = nm if len(nm) <= (28 if not det else 24) else nm[:(27 if not det else 23)] + '…'
            ax.text(x + 0.48, yy, nm_s, fontsize=8.8, color=INK, va='center')
            if det: ax.text(x + 3.42, yy, det, fontsize=7, color=MUTED, va='center', ha='right')
            ax.text(x + 3.95, yy, val, fontsize=9, color=GREEN, va='center', ha='right', fontweight='bold')
    fig.savefig(OUT / 'analytics' / fname, facecolor=SURF); plt.close(fig)
    im = Image.open(OUT / 'analytics' / fname).convert('RGB')
    im = im.resize((im.width * 6 // 10, im.height * 6 // 10), Image.LANCZOS)
    im.quantize(colors=64, method=Image.Quantize.MEDIANCUT).save(T / 'static/office/status' / fname, optimize=True)

short = lambda subs: 'over ' + (', '.join(SUBJ[s] for s in subs) if subs else '—')
pngs = []
for title, groups in GROUPS:
    top = 3 if title == 'Class arm' else 5
    cards = []
    for g, sids in groups:
        common, ranked = ranking(sids, top)
        cards.append((g, short(common) if common else 'no subject has results for most of this group yet',
                      [(rk, name(s), '' if title == 'Class arm' else roster[s]['class_id'], f'{v:.1f}') for rk, s, v in ranked]))
    fn = {'Class arm': '5_best_per_arm.png', 'Class': '6_best_per_class.png', 'Department': '7_best_per_department.png'}[title]
    cards_png(fn, f'Best students per {title.lower()}',
              f'Top {top} · average over the subjects at least 80% of the {title.lower()} have results in · a student needs every one of them to be ranked',
              cards, ncols=3 if title != 'Department' else 3, lines_max=top + 1)
    pngs.append(fn)
# per subject, per class
cards = []
for l in dict.fromkeys(level(a) for a in ARMS):
    arms = [a for a in ARMS if level(a) == l]
    for sj in subs_seen:
        got = sorted(((RES[s][sj], s) for a in arms for s in members[a] if sj in RES[s]), key=lambda x: -x[0])
        if not got: continue
        out, rank = [], 0
        for i, (v, s) in enumerate(got):
            if i == 0 or v != got[i - 1][0]: rank = i + 1
            if rank > 3: break
            out.append((rank, name(s), roster[s]['class_id'], str(v)))
        allv = [v for v, _ in got]
        cards.append((f'{l} · {SUBJ[sj]}', f'{len(got)} students · class average {sum(allv)/len(allv):.1f}', out))
cards_png('8_best_per_subject.png', 'Best students per subject', 'Top 3 in each subject for each class, across its arms (ties included) · result out of 100', cards, ncols=4, lines_max=5)
pngs.append('8_best_per_subject.png')
print('performance pngs:', pngs)

# subject summary table
trs=[]
for d in dict.fromkeys(dept(a) for a in ARMS):
    arms=[a for a in ARMS if dept(a)==d]
    for sj in subs_seen:
        got=[(RES[s][sj],s) for a in arms for s in members[a] if sj in RES[s]]
        if not got: continue
        v=[x for x,_ in got]; hi=max(got)
        trs.append((d,SUBJ[sj],f'{sum(v)/len(v):.1f}',str(len(v)),str(max(v)),str(min(v)),f'{name(hi[1])} ({roster[hi[1]]["class_id"]})'))
COLS=[('Department',0.25,'left'),('Subject',2.55,'left'),('Average',5.0,'right'),('Students',6.2,'right'),('Highest',7.35,'right'),('Lowest',8.45,'right'),('Top scorer',8.9,'left')]
W=13.2; H=1.55+0.36*(len(trs)+1)+0.4
fig=plt.figure(figsize=(W,H),dpi=170); fig.patch.set_facecolor(SURF)
fig.text(0.3/W,1-0.25/H,'Average result per subject',fontsize=17,fontweight='bold',color=PURPLE,va='top')
fig.text(0.3/W,1-0.62/H,'Each department, over every student with CA and exam in · result out of 100',fontsize=9.5,color=MUTED,va='top')
fig.text(0.3/W,0.12/H,STAMP,fontsize=7.5,color=MUTED)
ax=fig.add_axes([0,0,1,1]); ax.axis('off'); ax.set_xlim(0,W); ax.set_ylim(H,0)
y0=1.25
for t,x,ha in COLS: ax.text(x,y0,t,fontsize=9,color=MUTED,fontweight='bold',ha=ha,va='center')
ax.plot([0.25,W-0.25],[y0+0.2,y0+0.2],color='#cfc5b4',lw=0.8)
prev=None
for i,r in enumerate(trs):
    y=y0+0.38*(i+1)+0.05
    if i%2==0: ax.add_patch(plt.Rectangle((0.2,y-0.18),W-0.4,0.36,fc='#f3ecdf',ec='none'))
    for (t,x,ha),val in zip(COLS,r):
        if t=='Department' and val==prev: val=''
        ax.text(x,y,val,fontsize=9.3,ha=ha,va='center',color=GREEN if t=='Average' else INK,fontweight='bold' if t in('Subject','Average') else 'normal')
    prev=r[0]
fig.savefig(OUT/'analytics'/'4_subject_summary.png',facecolor=SURF); plt.close(fig)
im=Image.open(OUT/'analytics'/'4_subject_summary.png').convert('RGB'); im=im.resize((im.width*6//10,im.height*6//10),Image.LANCZOS)
im.quantize(colors=64,method=Image.Quantize.MEDIANCUT).save(T/'static/office/status'/'4_subject_summary.png',optimize=True)
print('summary rows',len(trs))
