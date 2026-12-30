"""Make the parts of the website that come from the app. Run it after a change to web/ or engine/.

site/stage.html is the picture on the first page. site/live.html is the live view: the page of the app, with the engine in
site/app/engine.zip and the hearing in ear.js, which the browser extension uses too."""
import json,re,shutil,zipfile
from pathlib import Path
import yaml
repo=Path(__file__).parent;out=repo/'site/stage.html'
page=(repo/'web/app.html').read_text(encoding='utf-8');styles=(repo/'engine/Styles.txt').read_text(encoding='utf-8')
ALL='Promise.all([...document.fonts].map(f=>f.load())).then(()=>sprites.clear()).catch(()=>0);\n'
def swap(a,b):
    global page
    assert page.count(a)==1,(a,page.count(a));page=page.replace(a,b)
swap(ALL,'')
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
swap('src="/worlds.js"','src="app/worlds.js"')
out.write_text(page,encoding='utf-8')

# ---- the live view. The letters of the styles are loaded when they are needed, not all at once.
page=(repo/'web/app.html').read_text(encoding='utf-8')
own=[list(f) for f in re.findall(r'@font-face\{font-family:"([^"]+)";src:url\((/fonts/[^)]+)\);font-weight:(\d+)\}',page)] # For the worker, which measures words
swap('<title>Nadi</title>',"""<title>Nadi live view</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="Watch the lyrics of your music move, in your browser.">
<link rel="canonical" href="https://nadi.newra.app/live"><meta name="theme-color" content="#230b26"><link rel="icon" href="favicon.ico" sizes="any">""")
swap(ALL,'')
swap('</style></head>','</style><link rel="stylesheet" href="app/live.css"></head>')
page=page.replace('"Segoe Fluent Icons","Segoe MDL2 Assets"','"Segoe Fluent Icons","Segoe MDL2 Assets","Nadi Icons"')
swap('Nadi follows YouTube, Spotify and other players on this PC','Nadi follows the tab with your music')
i=page.index("fetch('/styles.txt').then(r=>r.text()).then(t=>{");j=page.index('\n});',i)
body=page[i+len("fetch('/styles.txt').then(r=>r.text()).then(t=>{"):j];page=page[:i]+'function wear(t){'+body+'\n}'+page[j+4:]
swap("const events=new EventSource('/events');",'const events={};')
swap("function act(what){fetch('/act',{method:'POST',headers:{'X-Nadi':'1'},body:what}).catch(()=>{})}",'function act(what){Live.act(what)}')
swap("const host=m=>window.chrome?.webview?.postMessage(m);",'const host=m=>Live.host(m);')
swap("window.chrome?.webview?.addEventListener('message',e=>setView(e.data));",'')
swap("setView(new URLSearchParams(location.search).get('view')||'widget')","setView('cinema')")
swap('</script></body>','\nconst STYLES='+json.dumps(styles,ensure_ascii=False)+',OWN='+json.dumps(own)+';\n</script><script src="app/live.js"></script></body>')
swap('src="/worlds.js"','src="app/worlds.js"')
(repo/'site/live.html').write_text(page,encoding='utf-8')
shutil.copyfile(repo/'web/worlds.js',repo/'site/app/worlds.js')
for folder in ('site/app','extension'):
    for name in ('ear.js','collect.js'):shutil.copyfile(repo/'web'/name,repo/folder/name)
for f in sorted((repo/'web/fonts').iterdir()):shutil.copyfile(f,repo/'site/fonts'/('LICENSES-nadi.txt' if f.suffix=='.txt' else f.name))
with zipfile.ZipFile(repo/'site/app/engine.zip','w',zipfile.ZIP_DEFLATED) as z:
    # Styles.txt is not in it: live.js sends it, with fonts that this computer has.
    files=[(p.name,p) for p in sorted((repo/'engine').glob('*.py'))]+[('live.py',repo/'web/live.py')]
    files+=[('yaml/'+p.name,p) for p in sorted(Path(yaml.__file__).parent.glob('*.py'))]
    for name,p in files:z.writestr(zipfile.ZipInfo(name),p.read_text(encoding='utf-8'),zipfile.ZIP_DEFLATED)
