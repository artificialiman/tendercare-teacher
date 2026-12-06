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
ST={'complete':('#1e7a46','Complete (CA + exam)'),'partial':('#5b2d8e','Exams partly in'),'ca':('#d9a400','CA in, exam to come'),'none':('#ddd5c6','Not in yet')}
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
        state='none' if ca==0 and ex==0 else 'ca' if ex==0 else 'complete' if both==ca and ex>=ca else 'partial'
        subs.append(dict(id=s,name=subjects[s],state=state,ca=ca,ex=ex,both=both,avg=(sum(cav)/len(cav)/CAMAX(cid)*100 if cav else None)))
    data.append(dict(id=cid,label=c['label'],size=len(m),subs=subs))
def brand(fig,title,sub):
    fig.patch.set_facecolor(SURF); H=fig.get_figheight()
    fig.text(0.04,1-0.25/H,title,fontsize=17,fontweight='bold',color='#3a1a5c',va='top')
    fig.text(0.04,1-0.58/H,sub,fontsize=10,color=MUTED,va='top')
    fig.text(0.04,0.015,'Tender Care Comprehensive College · 2026/2027 First Term · from the record sheets entered up to '+__import__('datetime').date.today().strftime('%-d %b %Y').replace(' ',' ',1),fontsize=8,color=MUTED)
# 1 overview: stacked bars per class
fig,ax=plt.subplots(figsize=(11,6.4),dpi=170); brand(fig,'Results completion by class','Subjects in each class by how much of the term’s result is in the system')
fig.subplots_adjust(left=0.13,right=0.97,top=0.80,bottom=0.12); ax.set_facecolor(SURF)
labels=[d['label'] for d in data][::-1]; left=[0]*len(labels)
for k in ['complete','partial','ca','none']:
    vals=[sum(1 for s in d['subs'] if s['state']==k) for d in data][::-1]
    ax.barh(labels,vals,left=left,color=ST[k][0],edgecolor=SURF,linewidth=2,height=0.62,label=ST[k][1])
    for i,(v,l) in enumerate(zip(vals,left)):
        if v: ax.text(l+v/2,i,str(v),ha='center',va='center',fontsize=9,color='#fff' if k in('complete','partial') else INK,fontweight='bold')
    left=[a+b for a,b in zip(left,vals)]
ax.set_xlabel('Subjects on the class’s timetable'); ax.spines[['top','right','left']].set_visible(False); ax.tick_params(axis='y',length=0)
ax.legend(ncol=4,loc='lower left',bbox_to_anchor=(0,1.0),frameon=False,fontsize=9)
fig.savefig(OUT/'1_completion_by_class.png',facecolor=SURF); plt.close(fig)
# 2 matrix
allsubs=sorted({s['id'] for d in data for s in d['subs']},key=lambda x:subjects[x])
fig,ax=plt.subplots(figsize=(13,7.2),dpi=170); brand(fig,'Completion status — class × subject','Each cell: students scored out of the class size. Blank = not on that class’s timetable.')
fig.subplots_adjust(left=0.10,right=0.98,top=0.80,bottom=0.17); ax.set_facecolor(SURF)
for i,d in enumerate(data):
    by={s['id']:s for s in d['subs']}
    for j,sid in enumerate(allsubs):
        s=by.get(sid)
        if not s: continue
        col=ST[s['state']][0]
        ax.add_patch(FancyBboxPatch((j+0.06,i+0.08),0.88,0.84,boxstyle='round,pad=0,rounding_size=0.12',fc=col,ec='none'))
        txt={'complete':f"{s['both']}/{d['size']}",'partial':f"{s['both']}/{d['size']}",'ca':f"{s['ca']}/{d['size']}",'none':'—'}[s['state']]
        ax.text(j+0.5,i+0.5,txt,ha='center',va='center',fontsize=7.2,color='#fff' if s['state'] in('complete','partial') else INK)
ax.set_xlim(0,len(allsubs)); ax.set_ylim(len(data),0)
ax.set_xticks([j+0.5 for j in range(len(allsubs))]); ax.set_xticklabels([subjects[s] for s in allsubs],rotation=55,ha='right',fontsize=8.5)
ax.set_yticks([i+0.5 for i in range(len(data))]); ax.set_yticklabels([f"{d['label']} ({d['size']})" for d in data],fontsize=9)
ax.tick_params(length=0); [s.set_visible(False) for s in ax.spines.values()]
ax.legend(handles=[Patch(color=ST[k][0],label=ST[k][1]) for k in ST],ncol=4,loc='lower left',bbox_to_anchor=(0,1.0),frameon=False,fontsize=9)
fig.savefig(OUT/'2_status_matrix.png',facecolor=SURF); plt.close(fig)
# 3 CA average % heatmap (sequential purple)
from matplotlib.colors import LinearSegmentedColormap
cmap=LinearSegmentedColormap.from_list('p',['#efe7f7','#3a1a5c'])
subs_ca=sorted({s['id'] for d in data for s in d['subs'] if s['avg'] is not None},key=lambda x:subjects[x])
fig,ax=plt.subplots(figsize=(12,6.6),dpi=170); brand(fig,'Average CA by class and subject','Mean CA as % of its maximum (juniors /40, seniors /30). Darker = higher.')
fig.subplots_adjust(left=0.10,right=0.98,top=0.82,bottom=0.21); ax.set_facecolor(SURF)
for i,d in enumerate(data):
    by={s['id']:s for s in d['subs']}
    for j,sid in enumerate(subs_ca):
        s=by.get(sid)
        if not s or s['avg'] is None: continue
        v=s['avg']; ax.add_patch(FancyBboxPatch((j+0.06,i+0.08),0.88,0.84,boxstyle='round,pad=0,rounding_size=0.12',fc=cmap((v-40)/60),ec='none'))
        ax.text(j+0.5,i+0.5,f'{v:.0f}',ha='center',va='center',fontsize=8.5,color='#fff' if v>70 else INK)
ax.set_xlim(0,len(subs_ca)); ax.set_ylim(len(data),0)
ax.set_xticks([j+0.5 for j in range(len(subs_ca))]); ax.set_xticklabels([subjects[s] for s in subs_ca],rotation=45,ha='right')
ax.set_yticks([i+0.5 for i in range(len(data))]); ax.set_yticklabels([d['label'] for d in data])
ax.tick_params(length=0); [s.set_visible(False) for s in ax.spines.values()]
fig.savefig(OUT/'3_ca_average_heatmap.png',facecolor=SURF); plt.close(fig)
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
