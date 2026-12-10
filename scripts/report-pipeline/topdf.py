import sys,asyncio,pathlib,io
from pypdf import PdfReader
from playwright.async_api import async_playwright
SRC=pathlib.Path(sys.argv[1]); OUT=pathlib.Path(sys.argv[2]); ids=[l.strip() for l in open(sys.argv[3]) if l.strip()]
OUT.mkdir(parents=True,exist_ok=True)
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    ctx=await b.new_context()
    await ctx.route('**/*',lambda r: r.abort() if not r.request.url.startswith('file:') else r.continue_())
    pg=await ctx.new_page()
    for i,sid in enumerate(ids):
      f=SRC/f'{sid}.html'
      await pg.goto(f.as_uri(),wait_until='load')
      await pg.emulate_media(media='print')
      for sc in (0.8,0.72,0.65,0.58,0.52):
        data=await pg.pdf(format='A4',print_background=True,scale=sc,margin=dict(top='8mm',bottom='8mm',left='8mm',right='8mm'))
        if len(PdfReader(io.BytesIO(data)).pages)==1: break
      (OUT/f'{sid}.pdf').write_bytes(data)
      if i%50==0: print(i,flush=True)
    await b.close()
asyncio.run(main())
