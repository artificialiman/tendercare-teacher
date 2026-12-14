import json,collections,html,os,sys
from playwright.sync_api import sync_playwright
import json as _tj, pathlib as _tp
TERM_ID = _tj.loads((_tp.Path(__file__).resolve().parents[1] / 'current_term.json').read_text())['term_id']  # scripts/current_term.json
TERM_TAG = TERM_ID[:9] + '_' + TERM_ID[10:]  # e.g. 2026-2027_T1
TERM_WORD = {'1': 'First', '2': 'Second', '3': 'Third'}[TERM_ID[-1]] + ' Term'  # e.g. First Term
TERM_YEARS = TERM_ID[:9]  # e.g. 2026-2027

T=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../')
ro={s['id']:s for s in json.load(open(T+'scripts/roster/students.json'))['students'] if s.get('status','active')=='active'}
R=json.load(open(T+f'scripts/scores/term_scores/{TERM_ID}.json'))['rows']
NT={'agriculture','basic-science','social-cit-ed'}
N={'english':'English','mathematics':'Maths','cca':'CCA','crs':'CRS','irs':'IRS','bt':'Basic Tech','dt':'Digital Tech','nve':'NVE','phe':'PHE','business-studies':'Business','history':'History','horticulture':'Horticulture','yoruba':'Yoruba','french':'French','intermediate-science':'Int. Science','computer':'Computer',
 'physics':'Physics','chemistry':'Chemistry','biology':'Biology','further-math':'Further Maths','data-processing':'Digital Tech','commerce':'Commerce','marketing':'Marketing','agriculture':'Agric','livestock':'Livestock','economics':'Economics','cit-heritage':'Civic','government':'Government','literature':'Literature','accounting':'Accounting'}
ORDER=['english','mathematics','physics','chemistry','biology','further-math','intermediate-science','bt','dt','data-processing','computer','cca','business-studies','commerce','marketing','accounting','economics','government','literature','history','cit-heritage','horticulture','agriculture','livestock','nve','phe','yoruba','french','crs','irs']
GR=[(75,'A'),(65,'B'),(50,'C'),(45,'D'),(0,'E')]
g=lambda a:next(x for f,x in GR if a>=f)
sc={(r['student_id'],r['subject_id']):(r.get('ca'),r.get('exam')) for r in R if r['student_id'] in ro}
def jss(c): return c.startswith('JSS')
classes=sorted({s['class_id'] for s in ro.values()},key=lambda c:(not jss(c),c))
CSS="""@page{size:A5 landscape;margin:7mm 6mm 8mm}
*{box-sizing:border-box}body{font-family:'DejaVu Sans',Arial,sans-serif;color:#1c2357;margin:0}
h1{font-size:11pt;margin:0;letter-spacing:.04em}.sub{font-size:8pt;margin:1mm 0 2mm;display:flex;justify-content:space-between}
table{border-collapse:collapse;width:100%;font-size:7.4pt}
thead{display:table-header-group}tr{page-break-inside:avoid}
th,td{border:.25mm solid #9aa3c2;padding:.7mm .6mm;text-align:center}
th{background:#1c2357;color:#fff;font-weight:600;font-size:6.6pt;line-height:1.05}
th.v{height:20mm;vertical-align:bottom}th.v span{writing-mode:vertical-rl;transform:rotate(180deg);white-space:nowrap}
td.n{text-align:left;white-space:nowrap;font-size:7.2pt}td.id{font-size:6.2pt;color:#555}
tbody tr:nth-child(even){background:#f1f3fa}td.s{font-weight:700;background:#e6e9f5}
td.x{color:#9aa3c2}td.p{color:#a3360f;font-style:italic}tr.f td{background:#fff7d6;font-weight:600;font-size:6.6pt}
.key{font-size:6.4pt;margin-top:1.5mm;color:#444}"""
def page(c):
  st=sorted([s for s in ro.values() if s['class_id']==c],key=lambda s:s['full_name'].lower())
  subs=[x for x in ORDER if not (jss(c) and x in NT) and any(sc.get((s['id'],x),(None,None))!=(None,None) for s in st)]
  rows=[];colv=collections.defaultdict(list);avgs=[]
  for i,s in enumerate(st,1):
    tds=[];tot=n=0
    for x in subs:
      ca,ex=sc.get((s['id'],x),(None,None))
      if ca is not None and ex is not None:
        t=ca+ex;tot+=t;n+=1;colv[x].append(t);tds.append(f'<td>{t:g}</td>')
      elif ca is None and ex is None: tds.append('<td class="x"></td>')
      else:
        # Office 2026-12-11: CA-only or exam-only counts as it stands (missing part 0), as on the report sheets.
        t=(ca or 0)+(ex or 0);tot+=t;n+=1;colv[x].append(t);tds.append(f'<td class="p">{t:g}*</td>')
    av=tot/n if n else None
    if av is not None: avgs.append(av)
    rows.append(f'<tr><td>{i}</td><td class="n">{html.escape(s["full_name"])}</td><td class="id">{s["id"][4:]}</td>'+''.join(tds)+
      (f'<td class="s">{tot:g}</td><td>{n}</td><td class="s">{av:.1f}</td><td class="s">{g(av)}</td>' if n else '<td class="s">–</td><td>0</td><td class="s">–</td><td class="s">–</td>')+'</tr>')
  foot='<tr class="f"><td></td><td class="n">Subject average</td><td></td>'+''.join(f'<td>{sum(colv[x])/len(colv[x]):.0f}</td>' if colv[x] else '<td></td>' for x in subs)+f'<td></td><td></td><td>{(sum(avgs)/len(avgs)) if avgs else 0:.1f}</td><td></td></tr>'
  head='<tr><th>#</th><th>Student</th><th>ID</th>'+''.join(f'<th class="v"><span>{N.get(x,x)}</span></th>' for x in subs)+'<th class="v"><span>Total</span></th><th class="v"><span>Subjects</span></th><th class="v"><span>Average</span></th><th class="v"><span>Grade</span></th></tr>'
  mx='CA 40 + Exam 60' if jss(c) else 'CA 30 + Exam 70'
  return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}{"th,td{padding:.28mm .5mm}th.v{height:16mm}table{font-size:7.1pt}" if len(st)>40 else ""}</style></head><body>
<h1>TENDER CARE COMPREHENSIVE COLLEGE — BROADSHEET</h1><div class="sub"><span><b>{html.escape(c)}</b> · {TERM_WORD} {TERM_YEARS.replace('-', '/')} · {len(st)} students</span><span>Subject totals out of 100 ({mx})</span></div>
<table><thead>{head}</thead><tbody>{''.join(rows)}{foot}</tbody></table>
<div class="key">Blank: no score for that subject. *: CA or exam still missing; counted as it stands, the missing part as 0 (as on the report sheets). Average is over every subject with a score. Grade: A 75+, B 65–74, C 50–64, D 45–49, E below 45.</div></body></html>"""
# usage: broadsheet_pdf.py [OUT_DIR] [all|junior|senior]
OUT=sys.argv[1] if len(sys.argv)>1 else f'Tendercare Broadsheets {TERM_YEARS} {TERM_WORD}'; os.makedirs(OUT,exist_ok=True)
which=sys.argv[2] if len(sys.argv)>2 else 'all'
classes=[c for c in classes if which=='all' or (which=='junior')==jss(c)]
classes=[c for c in classes if jss(c) or c.split(' ',1)[-1] in ('Science','Actuarial')]
with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); pg=b.new_page()
  for c in classes:
    open('t.html','w').write(page(c)); pg.goto('file://'+os.path.abspath('t.html'))
    pg.pdf(path=f'{OUT}/Broadsheet {c} {TERM_YEARS} {TERM_WORD}.pdf',prefer_css_page_size=True,print_background=True)
  b.close()
