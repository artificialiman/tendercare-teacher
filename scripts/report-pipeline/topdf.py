"""One-page, full-A4 report sheets: 7 mm border, card runs full width, table rows padded so the content reaches the bottom."""
import json,os,re,sys
from playwright.sync_api import sync_playwright
SRC,OUT,IDS=sys.argv[1],sys.argv[2],sys.argv[3]
ids=[l.strip() for l in open(IDS) if l.strip()]
ro={s['id']:s for s in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../roster/students.json')))['students']}
MM=96/25.4; M=7; PW=round((210-2*M)*MM)-2; PH=round((297-2*M)*MM)-4
CSS="""html,body{background:#fff!important;padding:0!important;margin:0!important;min-height:0!important}
.page-wrap{max-width:none!important;width:100%!important;margin:0!important;padding:0!important}
.panel-viewport,.term-panel{margin:0!important;padding:0!important}
.card-inner{box-shadow:none!important;margin:0!important;border-radius:0!important;max-width:none!important}
.archive-header,.nav-shell,.gate-wrap{display:none!important}"""
CARD=".term-panel:not([hidden]) .card-inner"
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']); pg=b.new_page(viewport={'width':PW,'height':PH})
    pg.route("**/*", lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
    pg.emulate_media(media='print')
    for sid in ids:
        s=ro[sid]; pg.set_viewport_size({'width':PW,'height':PH})
        pg.goto('file://'+os.path.abspath(f'{SRC}/{sid}.html')); pg.add_style_tag(content=CSS); pg.wait_for_timeout(80)
        meas=lambda: pg.evaluate(f"()=>document.querySelector('{CARD}').getBoundingClientRect().height")
        W=PW
        while meas()*PW/W>PH and W<2*PW:
            W+=10; pg.set_viewport_size({'width':W,'height':PH})
        scale=PW/W; target=PH/scale
        pg.evaluate("""([sel,T])=>{const c=document.querySelector(sel);const H=()=>c.getBoundingClientRect().height;const h0=H();
          if(h0<T){const trs=[...c.querySelectorAll('.report-table tbody tr')];const extra=(T-h0-4)/trs.length;
            trs.forEach(tr=>tr.querySelectorAll('td').forEach(td=>{const p=parseFloat(getComputedStyle(td).paddingTop);
              td.style.paddingTop=(p+extra/2)+'px';td.style.paddingBottom=(p+extra/2)+'px';}));}}""",[CARD,target])
        d=f"{OUT}/{s['class_id']}"; os.makedirs(d,exist_ok=True)
        name=re.sub(r"[^\w .-]","",' '.join(s['full_name'].split()))
        pg.pdf(path=f"{d}/{name} {sid}.pdf",format='A4',print_background=True,scale=scale,margin={k:f'{M}mm' for k in('top','bottom','left','right')})
    b.close()
print(len(ids))
