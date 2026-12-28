"""Runs the engine in a browser, for the live view on the website. It is the same engine as in the app.
What a browser does in another way is replaced here: threads, web requests, fonts, and what the PC plays and sounds like."""
import io,json,os,sys,threading,time,types
from email.message import Message
from urllib.error import HTTPError,URLError
from pyodide.ffi import create_proxy,run_sync
import page # From worker.js: fetch, measure, later and order.

os.environ['NADI_DATA']='/data'
class Thread:
    """The engine uses threads to wait for answers from the web. In a browser a function that waits lets the others go on."""
    def __init__(self,target,args=(),daemon=None):self.target=target;self.args=args
    def start(self):page.later(create_proxy(lambda:self.target(*self.args)))
    def join(self,timeout=None):raise RuntimeError('Nothing can wait for this')
threading.Thread=Thread
time.sleep=lambda seconds:run_sync(page.sleep(seconds))

class Font:
    def __init__(self,name,size):self.name=name;self.size=size
    def getlength(self,text):return page.measure(self.name,self.size,text)
pil=types.ModuleType('PIL');pil.ImageFont=types.SimpleNamespace(truetype=Font);sys.modules['PIL']=pil

class Answer(io.BytesIO):headers=None
def urlopen(request,timeout=10):
    status,kind,retry,data=run_sync(page.fetch(request.full_url,timeout)).to_py()
    if not status:raise URLError('No answer')
    headers=Message()
    if kind:headers['Content-Type']=kind
    if retry:headers['Retry-After']=retry
    if status!=200:raise HTTPError(request.full_url,status,'',headers,None)
    answer=Answer(bytes(data));answer.headers=headers
    return answer

import catalog,engine,setlist
from band import FIELDS
from media import convert
catalog.urlopen=setlist.urlopen=urlopen
engine.order=lambda **what:page.order(json.dumps(what))

class Heard:
    """In place of Spectrum.exe: the reports of ear.js."""
    def __init__(self):self.reading=self.voice=self.lead=self.band=None
    def hear(self,values):
        if len(values)!=27+FIELDS or not all(type(v) is int for v in values) or not all(0<=v<=255 for v in values[:24]):return
        now=time.monotonic()
        self.voice=(now,values[24]);self.lead=(now,*values[24:27]);self.band=(now,values[27:]);self.reading=(now,values[:24])
    def levels(self,now):
        r=self.reading
        return r[1] if r and now-r[0]<.35 else []

engine.LIB.mkdir(parents=True,exist_ok=True)
panel=engine.Panel();panel.spectrum=Heard()
media=None;media_at=-99;previous=None;written=0
def hear(text):panel.spectrum.hear(json.loads(text))
def plays(text):
    global media,media_at
    media=convert(json.loads(text),panel.known);media_at=time.monotonic()
def act(what):
    if engine.ACTS.fullmatch(what):panel.asked.append(what)
def tick():
    """The next frame for the page, or None when nothing changed. See serve() in engine.py."""
    global previous,written
    now=time.monotonic();d=media if now-media_at<4 else None
    try:
        while panel.asked:panel.command(panel.asked.pop(0),d)
        data=json.dumps(panel.frame(d,now))
    except (OSError,UnicodeError,ValueError):return None
    if data==previous and now-written<=1:return None
    previous=data;written=now
    return data
def pace():return 33 if media and media['running'] or panel.sounding else 80
