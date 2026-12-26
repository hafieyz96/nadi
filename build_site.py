"""Make site/stage.html from web/app.html and Styles.txt, so that the website shows the real Nadi. Run it after a change to either."""
import json
from pathlib import Path
repo=Path(__file__).parent;out=repo/'site/stage.html'
page=(repo/'web/app.html').read_text(encoding='utf-8');styles=(repo/'engine/Styles.txt').read_text(encoding='utf-8')
def swap(a,b):
    global page
    assert page.count(a)==1,(a,page.count(a));page=page.replace(a,b)
swap('</style></head>','''#head,#dock,#hide,#sheet,#tuning,#hello,#place{display:none!important}body.cinema{cursor:auto}
@font-face{font-family:Outfit;src:url(fonts/outfit.woff2);font-weight:100 900}@font-face{font-family:Cinzel;src:url(fonts/cinzel.woff2);font-weight:400 900}
@font-face{font-family:Barlow;src:url(fonts/barlow-300.woff2);font-weight:300}@font-face{font-family:Barlow;src:url(fonts/barlow-800.woff2);font-weight:700 900}
</style></head>''')
i=page.index("fetch('/styles.txt').then(r=>r.text()).then(t=>{");j=page.index('\n});',i)
body=page[i+len("fetch('/styles.txt').then(r=>r.text()).then(t=>{"):j]
body=body.replace('relook();','LOOK=STAGE;');page=page[:i]+'{const t='+json.dumps(styles,ensure_ascii=False)+';'+body+'\n}'+page[j+4:]
swap("const events=new EventSource('/events');",'const events={};')
swap("function act(what){fetch('/act',{method:'POST',headers:{'X-Nadi':'1'},body:what}).catch(()=>{})}",'function act(){}')
swap('innerWidth<1920?devicePixelRatio||1:1','min(2,devicePixelRatio||1,1680/innerWidth)')
swap("const bar=view==='cinema'?",'const bar=false?')
swap("setView(new URLSearchParams(location.search).get('view')||'widget')","setView('cinema')")
swap('</script></body>','</script><script src="stage.js"></script></body>')
out.write_text(page,encoding='utf-8')
