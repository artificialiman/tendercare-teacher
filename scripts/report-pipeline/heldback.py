"""Junior students with a subject missing its CA or exam: listed in the register (s12) and left out of the report-sheet zip.
JSS3A Business Studies and History exams are a class-wide gap (sheets still to come) and do not hold anyone back."""
import json,collections,re,html
import pathlib
import json as _tj, pathlib as _tp
TERM_ID = _tj.loads((_tp.Path(__file__).resolve().parents[1] / 'current_term.json').read_text())['term_id']  # scripts/current_term.json
TERM_TAG = TERM_ID[:9] + '_' + TERM_ID[10:]  # e.g. 2026-2027_T1

T=str(pathlib.Path(__file__).resolve().parents[2])+'/'
F=T+f'scripts/scores/sources/ca_{TERM_TAG}/ca_discrepancies_{TERM_TAG}.html'
CLASS_PENDING=set()
ro={s['id']:s for s in json.load(open(T+'scripts/roster/students.json'))['students'] if s.get('status','active')=='active' and s['class_id'].startswith('JSS')}
R=json.load(open(T+f'scripts/scores/term_scores/{TERM_ID}.json'))['rows']
NT={'agriculture','basic-science','social-cit-ed'}
N={'english':'English','mathematics':'Mathematics','cca':'CCA','crs':'CRS','irs':'IRS','bt':'Basic Tech','dt':'DT','nve':'NVE','phe':'PHE','business-studies':'Business Studies','history':'History','horticulture':'Horticulture','yoruba':'Yoruba','french':'French','intermediate-science':'Intermediate Science','computer':'Computer'}
sc={(r['student_id'],r['subject_id']):(r.get('ca'),r.get('exam')) for r in R if r['student_id'] in ro}
cls=collections.defaultdict(set)
for (sid,sub),(c,e) in sc.items():
  if sub not in NT and (c is not None or e is not None): cls[ro[sid]['class_id']].add(sub)
held=[]
for sid,s in sorted(ro.items(),key=lambda x:(x[1]['class_id'],x[1]['full_name'])):
  c0=s['class_id']; miss=[]
  for sub in sorted(cls[c0],key=lambda x:N.get(x,x)):
    if sub in('crs','irs') or (c0,sub) in CLASS_PENDING: continue
    c,e=sc.get((sid,sub),(None,None))
    if c is None and e is None: miss.append(f'{N.get(sub,sub)}: no CA, no exam')
    elif e is None: miss.append(f'{N.get(sub,sub)}: no exam (CA {c:g})')
    elif c is None: miss.append(f'{N.get(sub,sub)}: no CA (exam {e:g})')
  rel=[(x,)+sc.get((sid,x),(None,None)) for x in('crs','irs') if x in cls[c0]]
  if rel and not any(c is not None and e is not None for _,c,e in rel):
    part=[(x,c,e) for x,c,e in rel if c is not None or e is not None]
    miss.append(f'{N[part[0][0]]}: '+('no exam' if part[0][2] is None else 'no CA') if part else 'CRS/IRS: no CA, no exam')
  if miss: held.append((sid,s['full_name'],c0,miss))
open('/tmp/held.txt','w').write('\n'.join(h[0] for h in held))
rows=''.join(f'<tr><td>{c}</td><td>{html.escape(n)}</td><td>{sid}</td><td>{len(m)}</td><td>{"; ".join(html.escape(x) for x in m)}</td></tr>' for sid,n,c,m in held)
sec=(f'<section id="s12"><h2>Junior report sheets held back <span class="n">{len(held)}</span></h2><p class="lead">These JSS students are missing a CA or an exam in at least one subject, so their report sheets are left out of the report-sheet zip until the score comes in. '
     'The JSS3A Business Studies and History exams are still to come for the whole class and do not hold anyone back. CRS/IRS counts once: a student is held back only if neither is complete.</p>'
     f'<table><thead><tr><th>Class</th><th>Student</th><th>ID</th><th>Papers</th><th>Missing</th></tr></thead><tbody>{rows}</tbody></table></section>')
s=open(F).read()
s=re.sub(r'<section id="s12">.*?</section>','',s,flags=re.S)
i=s.find('</section>',s.find('<section id="s11"'))+len('</section>')
s=s[:i]+sec+s[i:]
if 'href="#s12"' not in s: s=s.replace('</nav>','<a href="#s12">Junior report sheets held back</a></nav>',1)
open(F,'w').write(s)
print(len(held)); [print(' ',c,n,'|','; '.join(m)) for _,n,c,m in held]
