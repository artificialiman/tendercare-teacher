"""Completion-status and CA analytics PNGs for 2026/2027 T1 (run after ingest + generate_teacher_data.py)."""
import json,re
from pathlib import Path
from collections import defaultdict
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, FancyBboxPatch
plt.rcParams.update({'font.family':'Inter','font.size':10,'axes.edgecolor':'#cfc5b4','axes.labelcolor':'#3b3245','xtick.color':'#3b3245','ytick.color':'#3b3245'})
T=Path(__file__).resolve().parents[2]; OUT=T/'scripts/scores/sources/ca_2026-2027_T1/analytics'; OUT.mkdir(parents=True,exist_ok=True)
td=(T/'src/lib/teacherData.ts').read_text()
arr=lambda name: json.loads(re.search(rf'export const {name}\b[^=]*= \(?(\[.*?\])(?:\)| as |;)',td,re.S).group(1))
classes=sorted(arr('classes'),key=lambda c:c['sort_order']); subjects={s['id']:s['name'] for s in arr('subjects')}; subjects['cit-heritage']='Civic'; subjects['bt']='Basic Tech'
cs=defaultdict(set)
NT=json.loads(re.search(r'export const notTaught\b[^=]*= (\[.*?\]) as',td,re.S).group(1))
for c,s in arr('classSubjects'):
    if not any(c.startswith(a) and s==b for a,b in NT): cs[c].add(s)
roster=json.loads((T/'scripts/roster/students.json').read_text())['students']
members=defaultdict(list)
for s in roster:
    if s['status']=='active': members[s['class_id']].append(s['id'])
rows=json.loads((T/'scripts/scores/term_scores/2026-2027-T1.json').read_text())['rows']
sc={(r['student_id'],r['subject_id']):r for r in rows}
SENIOR=lambda c:c.startswith('SS')
CAMAX=lambda c:30 if SENIOR(c) else 40
INK='#2a2233'; MUTED='#7a7084'; SURF='#fbf8f2'
# Electives are judged against the students who take them (those on the subject's sheet);
# CRS against the class minus IRS students (office rule, 8 Dec 2026).
ELECTIVE={'irs','commerce','marketing','accounting','further-math'}
COMPLETE_AT=0.67  # a subject is complete once 67% of the arm have CA and exam in (office rule, 8 Dec 2026)
ST={'complete':('#1e7a46','Complete (CA + exam for 67%+ of the class)'),'partial':('#5b2d8e','Exams partly in'),'ca':('#d9a400','CA in, exam to come'),'none':('#ddd5c6','Not in yet')}
data=[]
for c in classes:
    cid=c['id']; m=members[cid]
    if not m or cid=='SS1 Unassigned': continue
    subs=[]
    for s in cs[cid]:
        ca=ex=both=0; cav=[]
        for st in m:
            r=sc.get((st,s)); hc=r is not None and r['ca'] is not None; he=r is not None and r['exam'] is not None
            ca+=hc; ex+=he; both+=hc and he
            if hc: cav.append(r['ca'])
        takers=len(m)
        if s in ELECTIVE or (s in ('economics','history') and 'Actuarial' in cid): takers=sum(1 for st in m if sc.get((st,s)) is not None and (sc[(st,s)]['ca'] is not None or sc[(st,s)]['exam'] is not None))
        elif s=='crs': takers=len(m)-sum(1 for st in m if sc.get((st,'irs')) is not None and (sc[(st,'irs')]['ca'] is not None or sc[(st,'irs')]['exam'] is not None))
        state='none' if ca==0 and ex==0 else 'ca' if ex==0 else 'complete' if both>=COMPLETE_AT*takers else 'partial'
        subs.append(dict(id=s,name=subjects[s],state=state,ca=ca,ex=ex,both=both,avg=(sum(cav)/len(cav)/CAMAX(cid)*100 if cav else None)))
    data.append(dict(id=cid,label=c['label'],size=len(m),subs=subs))
def brand(fig,title,sub):
    fig.patch.set_facecolor(SURF); H=fig.get_figheight()
    fig.text(0.04,1-0.25/H,title,fontsize=17,fontweight='bold',color='#3a1a5c',va='top')
    fig.text(0.04,1-0.58/H,sub,fontsize=10,color=MUTED,va='top')
    fig.text(0.04,0.015,'Tender Care Comprehensive College · 2026/2027 First Term · from the record sheets entered up to '+__import__('datetime').date.today().strftime('%-d %b %Y').replace(' ',' ',1),fontsize=8,color=MUTED)
# shared: departments, full class names, subjects in a fixed reading order
FULLNAME={'Sci':'Science','Act':'Actuarial'}
fullname=lambda l:' '.join(FULLNAME.get(w,w) for w in l.split())
DEPTS=[('Junior school',[d for d in data if d['id'].startswith('JSS')]),
       ('Senior school · Science',[d for d in data if d['id'].endswith('Science')]),
       ('Senior school · Actuarial',[d for d in data if d['id'].endswith('Actuarial')])]
FIRST=['english','mathematics']
def order(ids,ds):
    takers=lambda x:sum(1 for d in ds if any(t['id']==x for t in d['subs']))
    return sorted(ids,key=lambda x:(x not in FIRST, FIRST.index(x) if x in FIRST else 0, -takers(x), subjects[x]))
wrap=lambda t:t.replace(' & ','\n& ').replace(' ','\n') if len(t)>9 else t
def panels(fname,title,sub,cell,legend,only=None):
    """One panel per department; only that department's subjects; full class names; words in the cells."""
    blocks=[]
    for g,ds in DEPTS:
        ids={t['id'] for d in ds for t in d['subs'] if only is None or only(d,t)}
        if ids: blocks.append((g,ds,order(ids,ds)))
    ncol=max(len(c) for _,_,c in blocks)
    hr=[len(ds)+1.9 for _,ds,_ in blocks]
    W=max(10.5,2.3+0.78*ncol); H=1.7+0.42*sum(hr)
    fig=plt.figure(figsize=(W,H),dpi=170); brand(fig,title,sub)
    gs=fig.add_gridspec(len(blocks),1,height_ratios=hr,left=1.9/W,right=1-0.15/W,top=1-1.35/H,bottom=0.45/H,hspace=0.05)
    for k,(g,ds,cols) in enumerate(blocks):
        ax=fig.add_subplot(gs[k]); ax.set_facecolor(SURF); ax.axis('off')
        ax.set_xlim(-2.4,max(ncol,(W-2.3)/0.78)); ax.set_ylim(len(ds)+0.05,-1.9)
        ax.text(-2.4,-1.55,g.upper(),fontsize=10,fontweight='bold',color='#3a1a5c',va='center')
        for j,sid in enumerate(cols): ax.text(j+0.5,-0.12,wrap(subjects[sid]),ha='center',va='bottom',fontsize=7.6,color=INK,linespacing=1.05)
        for i,d in enumerate(ds):
            ax.text(-0.12,i+0.5,f"{fullname(d['label'])}\n",ha='right',va='center',fontsize=9,color=INK)
            ax.text(-0.12,i+0.66,f"{d['size']} students",ha='right',va='center',fontsize=7,color=MUTED)
            by={t['id']:t for t in d['subs']}
            for j,sid in enumerate(cols):
                t=by.get(sid)
                if t is None: ax.text(j+0.5,i+0.5,'not taken',ha='center',va='center',fontsize=6.5,color='#c4bbb0'); continue
                fc,big,small,tc=cell(d,t)
                ax.add_patch(FancyBboxPatch((j+0.05,i+0.07),0.9,0.86,boxstyle='round,pad=0,rounding_size=0.1',fc=fc,ec='none'))
                ax.text(j+0.5,i+0.4,big,ha='center',va='center',fontsize=8.6,fontweight='bold',color=tc)
                if small: ax.text(j+0.5,i+0.73,small,ha='center',va='center',fontsize=6.4,color=tc)
    if legend: fig.legend(handles=legend,ncol=len(legend),loc='upper left',bbox_to_anchor=(0.035,1-0.92/H),frameon=False,fontsize=8.5)
    fig.savefig(OUT/fname,facecolor=SURF); plt.close(fig)

# 1 subjects fully in, per class arm
fig,ax=plt.subplots(figsize=(11,6.6),dpi=170); brand(fig,'How far each class arm has got','Each bar is one class arm’s subjects, split by how much of the term’s result is in')
fig.subplots_adjust(left=0.17,right=0.97,top=0.80,bottom=0.12); ax.set_facecolor(SURF)
labels=[fullname(d['label']) for d in data][::-1]; left=[0]*len(labels)
for k in ['complete','partial','ca','none']:
    vals=[sum(1 for t in d['subs'] if t['state']==k) for d in data][::-1]
    ax.barh(labels,vals,left=left,color=ST[k][0],edgecolor=SURF,linewidth=2,height=0.62,label=ST[k][1])
    for i,(v,l) in enumerate(zip(vals,left)):
        if v: ax.text(l+v/2,i,str(v),ha='center',va='center',fontsize=9,color='#fff' if k in('complete','partial') else INK,fontweight='bold')
    left=[x+y for x,y in zip(left,vals)]
ax.set_xlabel('Number of subjects'); ax.spines[['top','right','left']].set_visible(False); ax.tick_params(axis='y',length=0)
ax.legend(ncol=4,loc='lower left',bbox_to_anchor=(0,1.0),frameon=False,fontsize=9)
fig.savefig(OUT/'1_completion_by_class.png',facecolor=SURF); plt.close(fig)

# 2 subject by subject, in words
def status_cell(d,t):
    n=d['size']
    if t['state']=='complete': return ST['complete'][0],'Done',f"{t['both']} of {n}",'#fff'
    if t['state']=='partial':  return ST['partial'][0],'Exams in',f"{t['ex']} of {n}",'#fff'
    if t['state']=='ca':       return ST['ca'][0],'CA only',f"{t['ca']} of {n}",INK
    return ST['none'][0],'Not in','',MUTED
panels('2_status_matrix.png','Which subjects are in, class arm by class arm',
       'Done = CA and exam in for 67%+ of the class · Exams in = some exam scores in · CA only = exam still to come · counts are students with a score',
       status_cell,[Patch(color=ST[k][0],label=l) for k,l in [('complete','Done'),('partial','Exams partly in'),('ca','CA only'),('none','Not in yet')]])

# 3 average result (CA + exam out of 100) per subject, students with both scores in
res=defaultdict(list)
for r in rows:
    if r.get('ca') is not None and r.get('exam') is not None: res[(r['student_id'],r['subject_id'])]=r['ca']+r['exam']
for d in data:
    for t in d['subs']:
        v=[res[(st,t['id'])] for st in members[d['id']] if (st,t['id']) in res]
        t['res']=(sum(v)/len(v),len(v)) if v else None
from matplotlib.colors import LinearSegmentedColormap
gcm=LinearSegmentedColormap.from_list('g',['#efe6d2','#9fc9a8','#1e7a46'])
def avg_cell(d,t):
    if not t['res']: return '#f1ebdf','—','none yet',MUTED
    m,n=t['res']; return gcm(float(max(0.0,min(1.0,(m-35)/50)))),f'{m:.0f}',f'{n} students' if n!=1 else '1 student','#fff' if m>72 else INK
panels('3_subject_averages.png','Average result per subject','CA + exam out of 100, over students with both scores in · darker green = higher',
       avg_cell,None,only=lambda d,t:t['res'] is not None)
# 4 at a glance: every count says out of what, for which department, class and arm
tot={k:sum(1 for d in data for s in d['subs'] if s['state']==k) for k in ST}; n=sum(tot.values())
scored=len({r['student_id'] for r in rows}); fields=sum((r['ca'] is not None)+(r['exam'] is not None) for r in rows)
pupils=sum(d['size'] for d in data)
cmeta={c['id']:c for c in classes}
FULL={'Sci':'Science','Act':'Actuarial'}
nice=lambda l:' '.join(FULL.get(w,w) for w in l.split())
def dept(d):
    c=cmeta[d['id']]
    return 'Junior School (JSS)' if c['stage']=='JSS' else f"Senior School · {FULL.get(d['label'].split(' ',1)[1],d['label'].split(' ',1)[1])}"
groups={}
for d in data: groups.setdefault(dept(d),[]).append(d)
lines=[]
for g,ds in groups.items():
    lines.append(('head',g,None))
    for d in ds: lines.append(('row',nice(d['label']),[d]))
    if len(ds)>1: lines.append(('sub',f'All {g.split(" · ")[-1] if "·" in g else "JSS"} classes',ds))
lines.append(('total','Whole school',data))
H=1.55+0.36*len(lines)+0.5
fig=plt.figure(figsize=(14,H),dpi=170)
brand(fig,'Results status at a glance',f'Class-arm rows count the subjects that arm takes · department and school rows count each subject once, across all its arms · {len(data)} class arms · {pupils} students on roll')
ax=fig.add_axes([0.03,0.04,0.95,1-1.25/H-0.04]); ax.axis('off'); ax.set_xlim(0,100); ax.set_ylim(len(lines)+1,0)
COL=[('Department / class · arm',0,'left'),('Students',22,'right'),('Subjects',29,'right'),('Complete',37,'right'),('Exams partly in',46.5,'right'),('CA only',53,'right'),('Not in yet',60.5,'right')]
for t,x,ha in COL: ax.text(x,0.5,t,fontsize=9,color=MUTED,ha=ha,va='center',fontweight='bold')
ax.text(63,0.5,'Share of subjects',fontsize=9,color=MUTED,va='center',fontweight='bold')
ax.text(82,0.5,'Complete / partly in',fontsize=9,color=MUTED,va='center',fontweight='bold')
ax.plot([0,100],[1,1],color='#cfc5b4',lw=0.8)
for i,(kind,label,ds) in enumerate(lines,start=1):
    y=i+0.5
    if kind=='head':
        ax.text(0,y,label.upper(),fontsize=9.5,color='#3a1a5c',fontweight='bold',va='center'); continue
    if kind=='row': subs=ds[0]['subs']
    else:  # one entry per subject: complete only when complete in every arm that takes it
        agg={}
        for d in ds:
            for x in d['subs']: agg.setdefault(x['id'],[]).append(x['state'])
        def one(sts):
            if all(t=='complete' for t in sts): return 'complete'
            if any(t in('complete','partial') for t in sts): return 'partial'
            if any(t=='ca' for t in sts): return 'ca'
            return 'none'
        subs=[dict(id=k,name=subjects[k],state=one(v)) for k,v in agg.items()]
    N=len(subs); c={k:sum(1 for s in subs if s['state']==k) for k in ST}
    bold='bold' if kind in('sub','total') else 'normal'
    if kind in('sub','total'): ax.add_patch(plt.Rectangle((0,i+0.06),100,0.88,fc='#f1ebdf' if kind=='sub' else '#e9e0f3',ec='none'))
    ax.text(1.2 if kind=='row' else 0,y,label,fontsize=9.5,color=INK,va='center',fontweight=bold)
    ax.text(22,y,str(sum(d['size'] for d in ds)),fontsize=9.5,ha='right',va='center',color=INK,fontweight=bold)
    ax.text(29,y,str(N),fontsize=9.5,ha='right',va='center',color=INK,fontweight=bold)
    for k,x in zip(['complete','partial','ca','none'],[37,46.5,53,60.5]):
        ax.text(x,y,f'{c[k]} of {N}',fontsize=9.5,ha='right',va='center',color=INK if c[k] else '#b5aaa0',fontweight=bold)
    left=63
    for k in ['complete','partial','ca','none']:
        w=17*c[k]/N if N else 0
        if w: ax.add_patch(plt.Rectangle((left,i+0.28),w,0.44,fc=ST[k][0],ec=SURF,lw=1))
        left+=w
    if kind=='row':
        done=sorted(s['name'] for s in subs if s['state']=='complete')
        part=sorted(s['name'] for s in subs if s['state']=='partial')
        t='; '.join(x for x in [', '.join(done),('partly in: '+', '.join(part)) if part else ''] if x) or '—'
        ax.text(82,y,t if len(t)<46 else t[:44]+'…',fontsize=8.3,color=INK if done or part else '#b5aaa0',va='center')
ax.legend(handles=[Patch(color=ST[k][0],label=ST[k][1]) for k in ST],ncol=4,loc='upper right',bbox_to_anchor=(1,1.0+0.62/(1-1.25/H-0.04)/H),frameon=False,fontsize=8.5)
fig.text(0.97,0.015,f'{scored} students have at least one score · {fields:,} CA/exam scores entered',fontsize=8,color=MUTED,ha='right')
fig.savefig(OUT/'0_at_a_glance.png',facecolor=SURF); plt.close(fig)
print(tot,n,scored,fields)

# Light copies for the teacher app's Result Completion Status page (precached for offline, so kept small).
from PIL import Image
WEB = T / 'static/office/status'; WEB.mkdir(parents=True, exist_ok=True)
for f in sorted(OUT.glob('*.png')):
    im = Image.open(f).convert('RGB')
    im = im.resize((im.width * 6 // 10, im.height * 6 // 10), Image.LANCZOS)
    im.quantize(colors=48, method=Image.Quantize.MEDIANCUT).save(WEB / f.name, optimize=True)
print('web copies:', {f.name: f.stat().st_size for f in sorted(WEB.glob('*.png'))})
