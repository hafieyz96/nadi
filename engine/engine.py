"""The brain of the Nadi app. The window (Nadi.exe) starts it, writes what Windows plays to its input as JSON lines,
and reads orders for the player from its output. The page gets its frames from a small server on this PC."""
import base64,bisect,hashlib,json,os,re,sys,threading,time,traceback
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from lyrics import Lyrics,decode
from catalog import EDITION,Catalog,bare,canonical,credits
from spectrum import Spectrum
from beat import Beat
from kinetic import LEAD,MOVES,STYLES,Styles,headline,lasts,pack
from director import FAMILY,LEVELS,STRENGTH,Director,Level,Loudness,Melody,Switches
from genre import Genres,Mood
from media import convert
from sound import KNOBS,Force,Hits,Shape,heaviness,speeds,turn
from voice import LEAST,Voice
from follow import Follower
from words import FAR,PATIENT,SMALL,Finder
from feeling import feelings
from moments import Moments
from band import Band
from setlist import Setlists
from rest import Rest

ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
WEB=ROOT/'web' if getattr(sys,'frozen',False) else ROOT.parent/'web'
DATA=Path(os.environ.get('NADI_DATA') or Path(os.environ['LOCALAPPDATA'])/'NadiApp')
LIB=DATA/'Library'

def put(path,data):
    tmp=path.with_suffix('.new')
    tmp.write_text(data,encoding='utf-8')
    for attempt in range(4):
        try:os.replace(tmp,path);return
        except PermissionError:time.sleep(.002)

ACTS=re.compile(r'shuffle|motion|band|level [a-z]+|visual|catalog|toggle|next|previous|plus|minus|reset|sync|style \d\d?|move [a-z]+|knob [a-z]+ (?:up|down|auto|-?\d{1,3})|seek \d{1,5}(?:\.\d{1,2})?')
class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*a):pass
    def local(self):
        """Only the app's own page. Web sites cannot read or press anything here."""
        host='127.0.0.1:%d'%self.server.server_address[1]
        return self.headers.get('Host')==host and self.headers.get('Origin') in (None,'http://'+host)
    def answer(self,data,kind):
        self.send_response(200)
        for k,v in (('Content-Type',kind),('Content-Length',str(len(data))),('Cache-Control','no-cache'),
                    ('X-Frame-Options','DENY'),('X-Content-Type-Options','nosniff')):self.send_header(k,v)
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        self.connection.settimeout(5)
        if not self.local():return self.send_error(403)
        path=self.path.partition('?')[0]
        if path=='/events':return self.stream()
        if path=='/':return self.answer((WEB/'app.html').read_bytes(),'text/html; charset=utf-8')
        if path=='/worlds.js':return self.answer((WEB/'worlds.js').read_bytes(),'text/javascript; charset=utf-8')
        if re.fullmatch(r'/fonts/[a-z-]+\.ttf',path) and (WEB/path[1:]).is_file():return self.answer((WEB/path[1:]).read_bytes(),'font/ttf')
        if path=='/styles.txt': # After substitute(): the page must use the same fonts as the layout.
            return self.answer('\n'.join('\t'.join('%s=%s'%p for p in s.items()) for s in STYLES).encode(),'text/plain; charset=utf-8')
        self.send_error(404)
    def stream(self):
        """Send every new frame to the page until it closes."""
        self.close_connection=True
        self.send_response(200)
        for k,v in (('Content-Type','text/event-stream'),('Cache-Control','no-store'),('Connection','close')):self.send_header(k,v)
        self.end_headers()
        stage=self.server.stage;sent=None
        try:
            while not self.server.closing:
                with stage.changed:
                    fresh=stage.changed.wait_for(lambda:stage.data is not sent,1) and stage.data
                    sent=stage.data
                self.wfile.write(b'data: '+fresh+b'\n\n' if fresh else b': wait\n\n')
                self.wfile.flush()
        except OSError:pass
    def do_POST(self):
        self.connection.settimeout(2)
        size=self.headers.get('Content-Length','')
        # Read a wrong body too: Windows resets a connection that closes with unread data, and the answer is lost.
        body=self.rfile.read(min(int(size),8192)).decode('ascii','replace') if size.isdecimal() and len(size)<5 else ''
        if self.path!='/act' or not self.local() or self.headers.get('X-Nadi')!='1' or not ACTS.fullmatch(body):
            self.close_connection=True
            return self.send_error(403)
        self.server.panel.asked.append(body)
        self.send_response(204);self.end_headers()

class Stage:
    """The newest frame for the page."""
    def __init__(self):self.data=None;self.changed=threading.Condition()
    def send(self,data):
        with self.changed:self.data=data;self.changed.notify_all()

def load(path):
    if not path.exists() or path.stat().st_size>2_000_000:return Lyrics()
    return Lyrics(decode(path.read_bytes()))

def positions(d,now):
    elapsed=min(1.4,max(0,now-d['stamp']/1000)) if d['running'] else 0
    pos=d['pos']+elapsed*d['rate']
    return min(pos,d['duration']) if d['duration'] else pos

def clock(t):return '%d:%02d'%divmod(int(t),60)

MUSIC=r'(?:official\s+(?:(?:music|lyrics?|lirik|karaoke)\s+)?(?:video|audio|lyrics?|lirik|mv)|lyrics?(?:\s+video)?|(?:versi\s+)?lirik(?:\s+(?:video|lagu))?|video lirik|mu[sz]ik? video(?:\s+rasmi)?|karaoke|kinetic typography|visuali[sz]er)'
# Labels are written in many ways and languages. So it is the single words that count, and one of them must be about a video or its lyrics.
LABEL=r'(?:official|offical|oficial|rasmi|music|mu[sz]i[kc]?|m[uú]sica|full|new|with|dengan|video|videoclip|clip|klip|mv|m/v|audio|lyrics?|lirik|hd|hq|uhd|4k|1080p|720p)'
LABELS=re.compile(r'(?i)\s*(?:[\[(（【]\s*(?=[^\])）】]*\b(?:official|rasmi|video|clip|klip|mv|m/v|audio|lyrics?|lirik|hd|hq|4k)\b)%s(?:[\s/|,&+-]+%s)*\s*[\])）】]|(?<=\s)(?=[^\[(]*\b(?:video|videoclip|klip|mv|m/v|audio|lyrics?|lirik)\b)(?:[|–—-]\s*)?%s(?:\s+%s)+|[|–—]\s*%s|(?<=[\])）】])\s*(?:hd|hq|4k))\s*$'%((LABEL,)*5))
def unlabel(title):
    # "Song - Artist - Trending Lyric Video"
    parts=re.split(r'\s+[-–—]\s+',title)
    if len(parts)>2 and re.search(r'(?i)\b(?:video|lyrics?|lirik|karaoke|audio)\b',parts[-1]):title=' - '.join(parts[:-1])
    while (short:=LABELS.sub('',title)).strip(' -|') and short!=title:title=short
    left,bar,_=title.partition('|') # "Artist - Song | Name of the label"
    if bar and re.search(r'\S\s+[-–—]\s+\S',left):title=left.strip()
    return title
def song(title):
    suffix=r'(?i)(?:\s*(?:[\[(]'+MUSIC+r'[\])]|[|–—-]\s*'+MUSIC+r'))+\s*$'
    title=unlabel(re.sub(r'^\(\d+\)\s+','',title.strip()))
    title=re.sub(r'(?i)(?:\s+[|–—-]\s+[\[(]?'+MUSIC+r'[\])]?)+\s*$','',title)
    artist,_,track=re.sub(r'\s+[–—-]\s+',' - ',title).rpartition(' - ')
    if re.search(suffix,artist):artist,track=track,artist
    track=bare(re.sub(suffix,'',track))
    return bare(artist),re.sub(r'(?i)(?<=\S)\s+(?:'+MUSIC+r')$','',track)

MARK=re.compile(r'(?i)[\[(][^\])]*\b(?:official|video|audio|lyrics?|lirik|mv|4k|hd)\b')
TAIL=re.compile(r'(?i)(?:\s*[\[(][^\])]*\b(?:official|4k|hd|upgrade|remastered)\b[^\])]*[\])]|\s+official\s(?:.*\s)?(?:video|audio|mv|lyrics?)\b.*|\s+(?:hd|4k)\s+upgrade)+\s*$')
def billing(title,tag='',known=lambda name:False):
    """(artist, song) to show. Many titles are written the other way round: Song - Artist.
    tag is the artist that the lyrics name, known tells whether an artist of that name exists."""
    artist,track=song(title)
    if artist and track:
        real=lambda s:any(known(n) for n in credits(s))
        named=lambda s:bool(tag) and canonical(tag)==canonical(s)
        left,_,right=re.sub(r'\s+[–—-]\s+',' - ',title).rpartition(' - ')
        if real(artist)!=real(track):turned=real(track)
        elif named(artist)!=named(track):turned=named(track)
        # A video label stands behind the name of the song.
        else:turned=bool(MARK.search(left)) and not MARK.search(right) and canonical(bare(left))==canonical(artist)
        if turned:artist,track=track,artist
    artist,track=[TAIL.sub('',s) or s for s in (artist,track)]
    if artist and track.casefold().startswith(artist.casefold()+' '):track=track[len(artist):].strip(' -–—:|') or track
    return artist or tag,track

def signature(parts):
    return tuple(' '.join(re.findall(r'\w+',s.casefold())) for s in parts)

class Library:
    """The user's own files, named Artist - Title.lrc or Artist - Title [197s].lrc"""
    def __init__(self):
        self.stamp=None;self.index={};self.check_at=0;self.query=None;self.result=None
    def match(self,d,now):
        query=(d['title'],round(d['duration']))
        if query==self.query and now<self.check_at:return self.result
        self.query=query;self.check_at=now+.75;self.result=None
        if not LIB.is_dir():return None
        stamp=LIB.stat().st_mtime_ns
        if stamp!=self.stamp:
            index={}
            for p in LIB.iterdir():
                if p.suffix.lower() not in ('.lrc','.vtt','.srt','.txt') or not p.is_file():continue
                stem=p.stem
                tag=re.search(r'\s*\[(\d{1,6})s\]$',stem,re.I)
                name=signature(song(stem[:tag.start()] if tag else stem))
                if all(name):index.setdefault(name,[]).append((int(tag[1]) if tag else None,p))
            self.index=index;self.stamp=stamp
        name=signature(song(d['title']))
        ranked=[]
        for length,p in self.index.get(name,[]) or self.index.get(name[::-1],[]):
            delta=abs(length-query[1]) if length is not None else 3
            if length is not None and delta>2:continue
            ranked.append(((delta,p.suffix.lower()=='.txt'),p))
        ranked.sort()
        if ranked and (len(ranked)==1 or ranked[0][0]!=ranked[1][0]):self.result=ranked[0][1]
        return self.result

def order(**what):
    """An order for the player, which the window gives to Windows."""
    print(json.dumps(what),flush=True)

WAIT=1.5 # Seconds that the first words after a rest wait for the voice, at most.
STAY=4 # Seconds that a line stays after its last word while something like a voice is heard. Guitars can sound like one.
TITLE=6 # Seconds a title stays, on stage or below the first lines.
SOUND=40 # Level of the loudest band that counts as sound from the PC.
NOISE=16 # Below this the loudest band is silence.
HUSH=6 # Seconds of silence after which a song counts as muted or stuck.
SHORTEST=45 # Seconds. Ads and clips below this are not looked up.
class Panel:
    def __init__(self):
        self.library=Library();self.catalog=Catalog(DATA/'Lyrics');self.setlists=Setlists(DATA/'Setlists')
        self.spectrum=Spectrum();self.beat=Beat();self.hits=Hits();self.shape=Shape();self.heavy=.35;self.weighed=0;self.force=Force();self.degree=Level();self.power=.35;self.tuned=['',0.,False,0.];self.voice=Voice();self.sung=0;self.follower=None;self.finder=Finder();self.catalog.listens=self.finder.able;self.syncing=self.wrong=self.before=None;self.told=-9.;self.gone=None;self.held=None;self.kept=0;self.kept_words=None;self.moments=Moments();self.told=0;self.band=Band();self.played=0;self.worded=-9
        self.busy=self.heard=self.since=0;self.sounding=0;self.plays=0;self.pcmood=Mood()
        self.styles=Styles();self.genres=Genres(DATA/'genres.json');self.mood=Mood()
        self.director=Director();self.loudness=Loudness();self.melody=Melody();self.switches=Switches();self.move=''
        self.rest=Rest((LIB,DATA/'Lyrics'),load,billing)
        self.asked=[]
        self.feel=None # What the lyrics are about
        self.noise=0;self.noisy=False # When this song was last heard, and whether it was heard at all
        self.shown=0;self.drawn=0;self.enter=None # Seconds the title was visible, and when it came.
        self.vid='';self.page=0;self.version=None
        self.tip='';self.until=0;self.spec=0;self.lyrics=Lyrics();self.switched=0
        self.quiet=0. # Seconds since Nadi last heard the PC
        self.settings=DATA/'preferences.json'
        try:self.prefs=json.loads(self.settings.read_text(encoding='utf-8'))
        except (OSError,ValueError):self.prefs={}
        if not isinstance(self.prefs,dict):self.prefs={}
        self.prefs.pop('places',None) # Version 1.2 took some videos for longer than their song.
        if not isinstance(self.prefs.get('found',{}),dict):self.prefs.pop('found')
        saved=self.prefs.get('auto')
        if saved is not None:self.prefs['auto']={k:v for k,v in saved.items() if isinstance(v,list) and len(v)==2 and type(v[0]) is int} if isinstance(saved,dict) else {}
        self.styles.pick(self.prefs.get('style',0))
    def songs(self,d,now):
        """The songs in this video: a list, [] for one song, None while they are looked up."""
        return self.setlists.get(d,now) if self.prefs.get('catalog',True) else []
    def part(self,d,now):
        """The song that plays now, when the video holds many. It then counts as a song of its own."""
        rows=self.songs(d,now)
        if not rows:return d
        at=positions(d,time.time())
        i=bisect.bisect_right([r[0] for r in rows],at)-1
        return self.piece(d,rows,i) if i>=0 and at<=rows[i][1] else d
    def piece(self,d,rows,i):
        start,end,name=rows[i]
        key=base64.urlsafe_b64encode(hashlib.sha256(('%s %s'%(d['video'],start)).encode()).digest())[:11].decode()
        return dict(d,video=key,title=name,pos=d['pos']-start,duration=end-start,whole=d,start=start,place=i,count=len(rows))
    def upcoming(self,d,now):
        """The next song in this video when it is close, so that its lyrics are there from the first word."""
        if not d.get('whole') or not d['running'] or d['duration']-positions(d,time.time())>25 or d['place']+1>=d['count']:return None
        n=self.piece(d['whole'],self.songs(d['whole'],now),d['place']+1)
        return None if self.catalog.saved(*song(n['title']),n) else n
    def message(self,text):
        self.tip=text;self.until=time.monotonic()+2.6
    def known(self,name):return bool(self.genres.known.get(name))
    def mode(self,what):
        """'auto', 'on' or 'off' for 'visual', 'auto' or one of LEVELS for 'animate'."""
        found=self.prefs.get(what,'auto')
        if what=='animate':found=dict(off='lowest',on='medium').get(found,found) # As saved by older versions.
        return found if found in (('auto',*LEVELS) if what=='animate' else ('auto','on','off')) else 'auto'
    def level(self):
        """How much moves now: a place in LEVELS."""
        mode=self.mode('animate')
        if mode!='auto':return LEVELS.index(mode)
        # A quiet verse goes two steps down: to Low in a hard song, and to Lowest in a soft one.
        return self.degree.now if self.switches.animated else max(0,self.degree.now-2)
    def on(self,what):
        if what=='animate':return self.level()>0
        mode=self.mode(what)
        return mode=='on' or mode=='auto' and self.switches.visual
    def command(self,cmd,d):
        if cmd in ('toggle','next','previous'):return order(do=cmd)
        if cmd.startswith('seek '):
            if d and d['seek']:order(do='seek',at=min(float(cmd[5:]),max(0,d['duration']-.2)))
            else:self.message('This player does not allow jumping')
            return
        if cmd in ('motion','visual') or cmd.startswith('level '):
            # Auto follows the song. The user's own choice always wins. "motion" goes on to the next level.
            what,all_='visual',('auto','off','on')
            if cmd!='visual':what,all_='animate',('auto',*LEVELS)
            mode=cmd[6:] if cmd.startswith('level ') else all_[(all_.index(self.mode(what))+1)%len(all_)]
            if mode not in all_:return
            self.prefs[what]=mode
            self.message(('Visualizer' if what=='visual' else 'Animation')+'  ·  '+('Auto, follows the song' if mode=='auto' else mode.capitalize()))
        elif cmd=='shuffle':self.styles.next();self.prefs['style']=0
        elif cmd.startswith('style '):self.prefs['style']=int(cmd[6:]);self.styles.pick(self.prefs['style'])
        elif cmd.startswith('move '):
            if cmd[5:] in ('auto',*MOVES):self.prefs['move']=cmd[5:]
        elif cmd.startswith('knob '):
            _,name,how=cmd.split()
            if name=='all' and how=='auto':self.prefs.pop('knobs',None)
            elif name in KNOBS:turn(self.prefs,name,how,self.shape.at_knob.get(name,0))
        elif cmd=='band':
            self.prefs['band']=not self.prefs.get('band',True)
            self.message('Instruments '+('on' if self.prefs['band'] else 'off'))
        elif cmd=='catalog':
            self.prefs['catalog']=not self.prefs.get('catalog',True)
            self.message('Online lyrics on' if self.prefs['catalog'] else 'Online lyrics off')
        elif cmd=='sync':
            if not d:return self.message('Play a song first')
            self.sync(self.part(d,time.monotonic()))
        elif cmd in ('plus','minus','reset'):
            if not d:return self.message('Play a song first')
            d=self.part(d,time.monotonic())
            step=1 if cmd=='plus' else -1;key=d['video']
            if self.lyrics.plain:self.page=0 if cmd=='reset' else max(0,min(self.page+step,len(self.lyrics.plain)-1))
            elif cmd!='reset':self.prefs[key]=max(-600000,min(600000,self.delay(d)+100*step))
            elif key in self.prefs:self.prefs.pop(key)
            elif self.lyrics.made or key in self.prefs.get('found',{}) or self.finder.parts:
                self.prefs.get('found',{}).pop(key,None);self.words_file(d).unlink(missing_ok=True);self.version=None;self.message('Nadi listens for the song again')
            elif self.matched(d):self.prefs[key]=0;self.message('Lyrics as they came  ·  Click again for Auto')
            # A choice of 0 only has to be kept when Auto would say something else.
            if not self.prefs.get(key) and not self.matched(d) and not self.lyrics.made:self.prefs.pop(key,None)
        put(self.settings,json.dumps(self.prefs))
    def sync(self,d):
        """The user says that the lyrics are off. Forget every timing of this song and match what was just sung with the lyrics."""
        if not self.lyrics.cues:
            if not self.prefs.get('catalog',True):return self.message('Online lyrics are off')
            self.catalog.again();return self.message('Lyrics without timing  ·  Looking for others…' if self.lyrics.plain else 'Looking for the lyrics again…')
        key=d['video'];self.wrong=self.delay(d)/1000
        self.restore() # A second press, before the first one was done
        self.before=key,[(name,saved[key]) for name in ('','found','auto') if key in (saved:=self.prefs.get(name,{}) if name else self.prefs)]
        for saved in (self.prefs,self.prefs.get('found',{}),self.prefs.get('auto',{})):saved.pop(key,None)
        self.version=None # The lyrics are read again, as they came.
        if self.finder.able:self.syncing=time.monotonic();self.message('Matching the words…')
        else:self.wrong=self.before=None;self.words_file(d).unlink(missing_ok=True);self.message('Nadi listens for the song again')
    def restore(self):
        """Sync found nothing: what was known before is better than nothing."""
        if self.before:
            for name,value in self.before[1]:(self.prefs.setdefault(name,{}) if name else self.prefs)[self.before[0]]=value
            put(self.settings,json.dumps(self.prefs))
        self.before=None
    def synced(self,d,now):
        """What came of it."""
        if self.syncing is None or self.version is None:return
        if self.finder.parts and self.finder.asked is None:self.syncing=self.wrong=self.before=None;self.told=now;self.words_file(d).unlink(missing_ok=True);self.message('Synced with the voice  ·  %+.1f s'%self.finder.parts[-1][1])
        elif now-self.syncing>PATIENT or not self.finder.able:self.syncing=self.wrong=self.version=None;self.restore();self.message('No clear words heard  ·  Press Sync again while someone sings')
        else:self.tip='Matching the words…';self.until=now+.5
    def print_(self):
        """Tells these lyrics from other lyrics for the same song."""
        return '%d %d'%(len(self.lyrics.cues),self.lyrics.first()*1000) if self.lyrics.cues else ''
    def matched(self,d):
        """The shift that Nadi found by listening, in milliseconds. 0 when there is none."""
        found=self.prefs.get('auto',{}).get(d['video'])
        return found[0] if found and found[1]==self.print_() else 0
    def delay(self,d):
        """How much later the lyrics come. What the user set always wins."""
        if d['video'] in self.prefs:return self.prefs[d['video']]
        if self.wrong is not None:return round(1000*self.wrong)
        found=self.place(d,positions(d,time.time()));fine=self.matched(d)
        if self.finder.heard:return 0 if abs(found)<.15 else round(1000*found)
        if not self.lyrics.made and (found is None or abs(fine/1000-found)<1):return fine
        return round(1000*(max(0,d['duration']-self.lyrics.made) if found is None else found))
    def place(self,d,pos):
        """How many seconds the song runs behind a video that is longer than it. None while nobody knows. See follow.py."""
        f=self.follower;found=self.prefs.get('found',{}).get(d['video'])
        # Words that are recognised are the best sign, and what it hears now is newer than what it wrote down a minute ago.
        if self.wrong is not None:return self.wrong # Until Sync has found it, nothing jumps.
        at=self.finder.shift(pos)
        if at is not None:return 0. if not self.lyrics.made and not self.finder.heard and abs(at)<=SMALL else at
        if found and found[1]==self.print_() and not (f and f.fresh and f.parts):
            return next((b for a,b in reversed(found[0]) if a<=pos*1000),found[0][0][1])/1000
        if not f:return None
        if not f.done and self.quiet>8:return f.extra # Nadi cannot hear this PC. Most videos have the extra time first.
        return None if f.halted else f.shift(pos)
    def listen_in(self,d,pos,now):
        """Give the sound of this song to the part that recognises words."""
        sound=getattr(self.spectrum,'sound',None)
        while sound:
            at,data=sound.popleft()
            if d['running'] and not d['ad'] and self.lyrics.cues and now-at<1:self.finder.hear(pos-(now-at+.025)*d['rate'],data)
    def follow(self,d,pos,now):
        """Listen for the voice while a song with timed lyrics plays, and move the lyrics when it is clear by how much."""
        heard=self.spectrum.voice
        if not d['running'] or not self.lyrics.cues:return
        fresh=heard and heard[0]!=self.sung and now-heard[0]<=.3
        self.quiet=0. if fresh else self.quiet+min(.2,max(0,now-self.drawn))
        if not fresh:return
        self.sung=heard[0]
        if self.wrong is not None:return
        if self.finder.parts:
            self.keep(d,now)
            if self.finder.heard or self.lyrics.made or abs(self.finder.parts[-1][1])>SMALL:return # Else voice.py may still do the last tenths.
        if self.follower:
            bands=self.spectrum.levels(now)
            self.follower.hear(pos-(now-heard[0]+.025)*d['rate'],heard[1],sum(bands)/len(bands) if bands else 0)
            return self.keep(d,now)
        # Of the sound in one report, the middle is 25 ms old.
        self.voice.hear(pos-(now-heard[0]+.025)*d['rate'],heard[1])
        shift=self.voice.check(self.lyrics)
        if shift is None or abs(shift-self.matched(d))<LEAST:return
        if self.finder.parts and abs(shift)>=1000:return # The words say something else, and they are the better sign.
        if abs(shift)<LEAST:shift=0
        saved=self.prefs.setdefault('auto',{});saved.pop(d['video'],None)
        # Songs that are in time need no entry.
        if shift:saved[d['video']]=[shift,self.print_()]
        while len(saved)>500:saved.pop(next(iter(saved)))
        put(self.settings,json.dumps(self.prefs))
        if d['video'] not in self.prefs:self.message('Lyrics matched to the voice  ·  %+.1f s'%(shift/1000))
    def keep(self,d,now):
        """Remember where the song is in this video, so that the next time it is right from the start."""
        if now-self.kept<5:return
        self.kept=now;f=self.finder
        if f.heard:return self.write_words(d)
        if f.parts:found=[[round(a*1000),round(b*1000)] for a,b in f.parts] if f.sure else None
        else:found=self.follower.result()
        if not found:return
        saved=self.prefs.setdefault('found',{});old=saved.get(d['video'])
        # Lyrics that fit as they came need no entry.
        if not self.lyrics.made and all(abs(b)<=1000*SMALL for _,b in found):
            if old:saved.pop(d['video']);put(self.settings,json.dumps(self.prefs))
            return
        if old and old[1]==self.print_() and len(old[0])==len(found) and all(abs(x-y)<300 for p,q in zip(old[0],found) for x,y in zip(p[1:],q[1:])):return
        saved.pop(d['video'],None);saved[d['video']]=[found,self.print_()]
        if f.parts and d['video'] not in self.prefs and now-self.told>4:self.message('Lyrics matched to the words  ·  %+.1f s'%(found[-1][1]/1000))
        while len(saved)>500:saved.pop(next(iter(saved)))
        put(self.settings,json.dumps(self.prefs))
    def words_file(self,d):return DATA/'Words'/(re.sub(r'[^\w-]','_',d['video'])+'.json')
    def recall(self,d):
        """When each word is sung, from the last time that this video was heard."""
        try:kept=json.loads(self.words_file(d).read_text(encoding='utf-8')) if self.lyrics.cues else None
        except (OSError,ValueError):return
        if isinstance(kept,dict) and kept.get('text')==self.print_() and isinstance(kept.get('lines'),dict):self.finder.recall(kept['lines'])
    def write_words(self,d):
        lines=self.finder.record()
        if lines==self.kept_words:return
        if self.kept_words is None and d['video'] not in self.prefs and time.monotonic()-self.told>4:self.message('Lyrics matched to the words  ·  %+.1f s'%self.finder.parts[-1][1])
        self.kept_words=lines;file=self.words_file(d);file.parent.mkdir(exist_ok=True);put(file,json.dumps(dict(text=self.print_(),lines=lines)))
        old=sorted(file.parent.glob('*.json'),key=lambda p:p.stat().st_mtime)
        for p in old[:-500]:p.unlink(missing_ok=True)
    def over(self,d,pos,now):
        """True when the line of this moment is not sung: its words are done and the voice is gone, or it has not begun."""
        at=self.song_time(pos,d)
        if at is None:return False
        cues=self.lyrics.cues;i=bisect.bisect_right(self.lyrics.times,at+LEAD)-1
        if i<0 or not cues[i].text:return False
        c=cues[i];ends=lambda c:max(c.start+1.5,c.words[-1][0]+.9 if c.words else c.start+lasts(c)+.6)
        m=self.moments;there=m.sung if m.at is not None and now-m.at<.5 else None
        # After a rest the first words wait a moment for the voice, unless it is known when they are sung.
        before=next((x for x in reversed(cues[:i]) if x.text),None)
        if self.held!=c.start and i not in self.finder.heard and there is False and at<c.start+WAIT and (before is None or c.start-ends(before)>2):return True
        self.held=c.start
        if self.gone==c.start:return at>=ends(c)
        after=next((x.start for x in cues[i+1:] if x.text),float('inf'));end=ends(c)
        if at<end+.4 or after-end<1.5:return False
        if m.cry>.1 and at<end+20:return False # A held note may last.
        if there is None and at<end+2 or there is not None and now-m.heard<.6 and at<end+STAY:return False
        self.gone=c.start
        return True
    def song_time(self,pos,d):
        if d['video'] not in self.prefs:
            found=self.place(d,pos)
            if self.lyrics.made:return None if found is None else self.lyrics.song_time(pos-found)
            if found is not None:at=self.lyrics.song_time(pos);return None if at is None else at-self.delay(d)/1000
        at=self.lyrics.song_time(pos)
        return None if at is None else at-self.delay(d)/1000
    def listen(self,d,bands,now):
        """Levels of the PC while no known player plays, or None if there is nothing to hear."""
        if d and d['running']:self.busy=now
        if now-self.busy<2:self.sounding=self.heard=0;return None
        if max(bands,default=0)>SOUND:
            if now-self.heard>.5:self.since=now
            self.heard=now
        # A short beep is not music. A short silence is not the end of it.
        if not self.sounding and self.heard==now and now-self.since>1:
            self.sounding=now;self.plays+=1;self.pcmood.reset();self.force.reset()
        elif self.sounding and now-self.heard>4:self.sounding=0
        return (bands or [0]*24) if self.sounding else None
    def billed(self,d):return billing(d['title'],self.lyrics.artist,lambda name:self.known(canonical(name)))
    def opening(self,d,row,pos,playing,step,quiet):
        """A song with lyrics: (title on stage, seconds until it leaves, title below the lines)."""
        _,track=self.billed(d)
        rate=d['rate'] or 1
        gap=(self.lyrics.first()+self.delay(d)/1000-pos)/rate if self.lyrics.cues else 0
        if row[10]=='BREAK' and gap>0 and track:
            if not playing:return track,None,''
            left=min(TITLE-self.shown,gap-.05)
            # Too short to read on stage: leave it to the small title.
            if left>0 and (self.enter is not None or left>1.5):
                self.shown+=step
                return track,left,''
        if playing and quiet and self.shown<TITLE and track:
            self.shown+=step
            return '',None,'♪  '+'  ·  '.join(filter(None,(track,self.billed(d)[0])))
        return '',None,''
    def chorus(self,d):
        """1 while the chorus of these lyrics is sung."""
        if not d or self.sounding or not self.lyrics.cues:return 0
        t=self.song_time(positions(d,time.time()),d)
        return int(t is not None and any(a<=t<b for a,b in self.lyrics.chorus))
    def scene(self,d,now,row):
        """Kinetic layout for the row that draw() returned. Sets whether this line is animated, row[13]."""
        whole=row
        self.melody.hear(row[14:38],now-self.drawn)
        self.move=self.prefs.get('move','auto')
        if self.move=='auto':self.move=''
        if row[10]=='AUDIO':
            self.pcmood.hear(row[14:38]);self.drawn=now
            self.switches.animated=self.switches.visual=True # Nothing but the visualizer is on stage.
            style=self.styles.choose(None if d else dict(video='pc%d'%self.plays,ad=False),None,self.pcmood.tags(),now,self.force.gentle(0))
            return pack(style,row,Lyrics(),now-self.sounding,1,self.tip if now<self.until else '','your choice' if self.styles.fixed else '')
        playing=bool(d and d['running'])
        pos=positions(d,time.time()) if d else 0
        if self.lyrics.cues and row[10] in ('WORD','LINE'):pos=self.song_time(pos,d) or 0
        quiet=now>=self.until;step=min(.2,max(0,now-self.drawn))
        caption=self.tip if not quiet else row[4] if not d or row[10]=='VIDEO' else ''
        artist,track=self.billed(d) if d else ('','')
        tags=self.genres.get(artist,now) if self.prefs.get('catalog',True) and d and (not d['duration'] or d['duration']>=SHORTEST) and (d.get('whole') or not self.setlists.wanted(d)) else {}
        label='your choice' if self.styles.fixed else next(iter(tags or {}),'')
        if playing:self.mood.hear(row[14:38]);self.loudness.hear(row[14:38],step)
        # Without lyrics the title only opens the song. Then the stage belongs to the visualizer.
        leave=None
        if row[10]=='VIDEO':
            if track:row=[*row[:3],track,*row[4:]]
            if playing and self.spec>now:
                self.shown+=step
                leave=TITLE-self.shown
                if leave<=0:row=[*row[:3],'·',*row[4:]];caption=self.tip if now<self.until else ''
        elif d and (self.lyrics.cues or self.lyrics.plain):
            title,leave,small=self.opening(d,row,pos if row[10]=='BREAK' else 0,playing,step,quiet)
            if title:row=[*row[:3],title,*row[4:]]
            if quiet:caption=small
        self.drawn=now
        # The title keeps its place in time, also when lyrics are found while it is on stage.
        if playing and row[10] in ('VIDEO','BREAK') and not row[3].startswith('·'):
            self.enter=pos if self.enter is None else min(self.enter,pos)
        calm=self.force.gentle(self.tender(d))
        style=self.styles.choose(d,tags,self.mood.tags(),now if playing else None,calm,self.feel if self.feel is not None or now-self.switched<3 else {})
        if self.prefs.get('style') and not self.styles.fixed:
            self.prefs['style']=0;put(self.settings,json.dumps(self.prefs))
        singing=bool(self.lyrics.cues) and row[10] in ('WORD','LINE')
        i=max(0,bisect.bisect_right(self.lyrics.times,pos+LEAD)-1) if singing else -1
        if playing:
            self.switches.hear(row[14:38],step)
            if self.lyrics.cues:
                chorus=self.chorus(d)
                self.switches.decide(now,i,self.beat.n,STYLES[style]['move'],chorus,singing,
                    bool(self.lyrics.chorus) and not chorus,self.director.speed(self.lyrics,i) if singing else 0)
            else:self.switches.animated=self.switches.visual=True
            row[13]=whole[13]=int(self.on('animate'))
        if not self.move and singing:
            self.move=self.direct(i,STYLES[style]['move'],calm)
        return pack(style,row,self.lyrics,pos,d['rate'] if playing else 0,caption,label,leave,self.enter or 0,not row[13],artist)
    def direct(self,i,own,calm):
        """The move for line i, as strong as the level."""
        level=self.level();loud=self.loudness.rank()
        if level<2 or level<3 and self.mode('animate')=='auto' and calm:own,calm='flow' if FAMILY.get(own)=='hard' else own,True
        else:calm=False
        if level>2:own='pulse'
        return self.director.choose(self.lyrics,i,own,2 if level==4 else loud,calm)
    def tender(self,d):
        """How much the lyrics are those of a ballad, 0 to 1."""
        if not d or self.sounding or not self.lyrics.cues:return 0
        self.director.use(self.lyrics)
        return self.director.tender
    def weight(self,d,now,bands):
        """How heavy this music is, 0.3 to 1: from the genre, else from the sound. It glides, so nothing jumps.
        The genre belongs to the artist. A band that is known for metal plays soft songs too, so the song itself decides."""
        self.force.hear(bands,now)
        tags=None
        if d and not self.sounding:
            artist=self.billed(d)[0]
            tags=self.genres.known.get(canonical(artist)) if artist else None
        want=heaviness(tags or (self.pcmood if self.sounding else self.mood).tags())
        if self.force.now is not None:want=.3+(want-.3)*self.force.now*(1-.7*self.tender(d))
        # Some styles are made to hit hard. They do, whatever is playing, when the user picked one.
        if self.styles.fixed:want=max(want,float(STYLES[self.styles.style].get('punch',0)))
        step=max(0,now-self.weighed);self.weighed=now
        self.heavy+=(want-self.heavy)*min(1,step/1.5)
        self.degree.hear(self.heavy,self.loudness.rank()>0 or self.chorus(d),self.hits.drops,now,
            self.force.calm is not None or self.tuned[1]>2 and not self.tuned[2])
        # At a level that the user picked everything is as strong as that. Auto goes with the song, and over the top in Hardcore.
        mode=self.mode('animate')
        level=self.level()
        want=STRENGTH[level] if mode!='auto' else self.heavy*1.3 if level==4 else min(self.heavy,STRENGTH[level]+.12)
        self.power+=(want-self.power)*min(1,step/.5)
        return self.power
    def impact(self,d,now,row):
        """Shape the levels in this row for the page, and return what else it needs to hit hard."""
        self.shape.set(self.prefs,self.weight(d,now,row[14:38]))
        row[14:38]=self.shape.apply(row[14:38],now)
        h=self.hits;up,down=speeds(self.shape.at_knob['speed'])
        return [round(self.shape.at_knob['impact']/100,2),h.kick.n,h.kick.strength,h.snare.n,h.snare.strength,h.drops,round(up,3),round(down,3),self.shape.text()]
    def tuning(self,d,now):
        """1 while Nadi still listens to find out what a new song is like, 2 when it knows, 0 when there is nothing to hear."""
        key='pc%d'%self.plays if self.sounding else d['video'] if d and d['running'] and not d['ad'] else ''
        if not key:self.tuned[3]=now;return 0
        if key!=self.tuned[0]:self.tuned=[key,0.,False,now]
        t=self.tuned;t[1]+=min(.2,max(0,now-t[3]));t[3]=now;t[2]=t[2] or self.spec>now or bool(self.sounding)
        # Shorter than this would be a flicker. Something that is too quiet to judge must not turn for ever.
        if t[1]<20 and (t[1]<2 or self.force.calm is None or self.styles.waiting):return int(t[2])
        return 2
    def moment(self,d,now,row):
        """Long screams and solos in this row, for the page. See moments.py."""
        lead=getattr(self.spectrum,'lead',None);m=self.moments
        if lead and lead[0]!=self.told and now-lead[0]<.3 and (self.sounding or d and d['running']):
            self.told=lead[0];words=row[10] in ('WORD','LINE')
            if words and self.lyrics.cues:
                # Many files have no empty line before a solo. Long after the last word of a line nobody sings either.
                at=self.song_time(positions(d,time.time()),d) or 0
                c=self.lyrics.cues[max(0,bisect.bisect_right(self.lyrics.times,at)-1)]
                last=c.words[-1][0] if c.words else c.start+min(4,.35+.075*len(c.text))
                words=at<last+5 or m.cry>.1 # A scream may last as long as it likes.
            if words:self.worded=now
            # The voice often holds on after the line has ended. That is still the same scream, and no solo yet.
            else:words=m.cry>.1 or m.since is not None and m.since<self.worded and now-self.worded<1.5
            m.hear(lead[0],*lead[1:],words,not words)
        elif not lead or now-lead[0]>.5:m.reset()
        return m.fields()
    def instruments(self,d,now):
        """What the drums, the bass and the guitar or piano do now, for the page. See band.py. Nothing when the user turned them off."""
        if not hasattr(self.spectrum,'band'):return False # A phone does not listen.
        heard=self.spectrum.band
        if heard and heard[0]!=self.played and now-heard[0]<.3 and (self.sounding or d and d['running']):self.played=heard[0];self.band.hear(*heard)
        elif not heard or now-heard[0]>.5 or not (self.sounding or d and d['running']):self.band.reset()
        return self.band.fields()
    def draw(self,d,now):
        motion=int(self.on('animate'))
        bands=self.spectrum.levels(now)
        sound=self.listen(d,bands,now)
        key=d['video'] if d else ''
        if self.vid!=key:
            self.mood.reset();self.force.reset();self.degree.reset();self.tuned=['',0.,False,now];self.loudness.reset();self.melody.reset();self.switches.reset();self.voice.reset();self.moments.reset();self.band.reset();self.follower=None;self.finder.reset();self.gone=self.held=None;self.quiet=0.
            self.vid=key;self.noisy=False;self.version=None;self.feel=None;self.shown=0;self.enter=None;self.page=0;self.spec=0;self.lyrics=Lyrics();self.switched=now
        if sound:
            self.beat.hear(sound,'PC',now);self.hits.hear(sound,now)
            return ['THIS PC','','','','',0,0,1,'',0,'AUDIO','+0 ms','',motion,*sound]
        if not d:return ['','','','','',0,0,1,'',0,'READY','+0 ms','',motion,*([0]*24)]
        path=self.library.match(d,now)
        if not path and self.prefs.get('catalog',True):path=self.catalog.saved(*song(d['title']),d)
        version=(path,path.stat().st_mtime_ns) if path and path.is_file() else 0
        if version!=self.version:
            try:self.lyrics=load(path) if version else Lyrics()
            except (ValueError,UnicodeError,OSError):
                self.lyrics=Lyrics();self.message('File could not be read. Try UTF-8.')
            self.version=version;self.feel=feelings(self.lyrics) if version else None;self.page=0;self.voice.run=[];self.gone=self.held=None
            extra=d['duration']-self.lyrics.made;self.follower=Follower(self.lyrics,extra) if self.lyrics.made and self.lyrics.cues and extra>0 else None
            if self.follower:self.follower.fresh=d['video'] not in self.prefs.get('found',{})
            if self.syncing is not None and now-self.syncing>1:self.syncing=self.wrong=None;self.restore() # Another song came.
            far=max(FAR,self.lyrics.near+15)
            self.kept_words=None;self.finder.reset(self.lyrics,(-far,max(far,extra+15) if self.lyrics.made else far),max(0,extra) if self.lyrics.made else 0.,self.wrong)
            if self.wrong is None:self.recall(d)
            first=self.lyrics.first() if self.lyrics.cues else 0
            # Without a word, a long intro looks as if there were no lyrics.
            if first-positions(d,time.time())>8 and self.syncing is None:self.tip='Lyrics ready  ·  First words at '+clock(first);self.until=now+5
            if self.lyrics.near:self.tip='Other version of this song  ·  Nadi listens for the right timing';self.until=now+7
        pos=positions(d,time.time());duration=d['duration'];self.synced(d,now)
        self.listen_in(d,pos,now);self.follow(d,pos,now);delay=self.delay(d)
        look=self.prefs.get('catalog',True) and duration>=SHORTEST and not d['film']
        coming=look and self.upcoming(d,now)
        early=self.catalog.status(*song(coming['title']),coming,now) if coming and coming['duration']>=SHORTEST else ''
        # An older Nadi took lyrics that do not fit long videos. They are looked up once more, and used until there is an answer.
        if look and not coming and path and path.parent==self.catalog.folder and self.lyrics.edition<EDITION:self.catalog.status(*song(d['title']),d,now)
        if self.lyrics.cues or self.lyrics.plain:
            at=self.song_time(pos,d)
            row=list(self.lyrics.frame(None if at is None else at+LEAD,self.page))
            if row[6] in ('WORD','LINE') and d['running'] and self.over(d,pos,now):row=['','',row[2],0,0,1,'BREAK']
            if not row[1]:row[1]='·   ·   ·'
        elif d['film']:row=['','·','',0,0,1,'VIDEO']
        else:
            artist,track=song(d['title'])
            if look and self.songs(d.get('whole') or d,now) is None:notice='Finding the songs in this video…' if d['running'] else 'No lyrics yet'
            else:notice=early or (self.catalog.status(artist,track,d,now) if look else 'No lyrics')
            row=[artist,track or d['app'],notice,0,0,min(1,(now-self.switched)/.45),'VIDEO']
        if not d['running']:bands=[]
        self.beat.hear(bands,'PC',now);self.hits.hear(bands,now)
        if any(bands):self.spec=now+1.35
        # The time bar is that of the whole video.
        if d.get('whole'):pos+=d['start'];duration=d['whole']['duration']
        return [d['app'],d['title'],*row[:6],clock(pos)+'   /   '+(clock(duration) if duration else 'LIVE'),
            pos/duration if duration else 0,row[6],'Line' if self.lyrics.plain else 'Auto '*(delay!=0 and key not in self.prefs)+'%+d ms'%delay,
            'PC' if self.spec>now else 'NO AUDIO',motion,*(bands or [0]*24)]
    def frame(self,d,now):
        """Everything the page needs."""
        d=self.part(d,now) if d else None
        row=self.draw(d,now);raw=row[14:38]
        row+=self.scene(d,now,row)
        row+=[self.beat.n,self.beat.strength,self.prefs.get('move','auto'),self.move,self.chorus(d),round(self.melody.note,2),round(self.melody.swell,2),
            int(self.on('visual')),self.mode('animate'),self.mode('visual')]
        moment=self.moment(d,now,row);row+=self.impact(d,now,row)
        artist,track=self.billed(d) if d else ('','')
        whole=(d.get('whole') or d) if d else None
        if not d or not d['running'] or max(raw,default=0)>NOISE:self.noise=now;self.noisy=self.noisy or bool(d and d['running'])
        idle=self.rest.hear(d,whole['duration']-positions(whole,time.time()) if whole and whole['duration'] else None,self.sounding,(artist,track),now,self.noisy and now-self.noise>HUSH)
        closing=[w[:1]+w[3:] for w in headline(self.styles.style,*self.rest.title[::-1])] if self.rest.closing else []
        return dict(idle=idle,away=self.rest.away,closing=closing,quote=self.rest.quote,row=row,moment=moment,band=(ears:=self.instruments(d,now)) and (ears if self.prefs.get('band',True) else None),ears=ears,tuning=self.tuning(d,now),level=self.level(),place='%d / %d'%(d['place']+1,d['count']) if d and d.get('whole') else '',artist=artist,track=track,paused=not (d and d['running']) and not self.sounding,duration=(d.get('whole') or d)['duration'] if d else 0,
            seek=bool(d and d['seek']),online=self.prefs.get('catalog',True),fixed=self.styles.style+1 if self.styles.fixed else 0)

class Inbox:
    """What the window says, one JSON object per line. The end of the input is the end of the app."""
    def __init__(self,pipe,known):
        self.media=None;self.at=-99;self.open=True;self.pipe=pipe;self.known=known
        threading.Thread(target=self.read,daemon=True).start()
    def read(self):
        try:
            for line in self.pipe:
                try:self.media=convert(json.loads(line.decode('utf-8-sig')).get('media'),self.known);self.at=time.monotonic()
                except (ValueError,AttributeError):continue
        except OSError:pass
        self.open=False

def serve():
    LIB.mkdir(parents=True,exist_ok=True)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    panel=server.panel=Panel();stage=server.stage=Stage()
    server.closing=False;server.daemon_threads=True
    threading.Thread(target=server.serve_forever,daemon=True).start()
    inbox=Inbox(sys.stdin.buffer,panel.known)
    order(port=server.server_address[1])
    previous=None;written=0
    while inbox.open:
        now=time.monotonic()
        d=inbox.media if now-inbox.at<4 else None
        try:
            while panel.asked:panel.command(panel.asked.pop(0),d)
            data=json.dumps(panel.frame(d,now)).encode()
            if data!=previous or now-written>1:stage.send(data);previous=data;written=now
        except (OSError,UnicodeError,ValueError):pass
        time.sleep(.033 if d and d['running'] or panel.sounding else .08)
    panel.spectrum.stop()
    server.closing=True
    server.shutdown() # Its thread must be done before Python ends, or that ends in a crash.
    server.server_close()

if __name__=='__main__':
    if sys.argv[1:]==['words']: # A test of the build: is the model for words there, and does it run?
        from words import Model
        m=Model();print('words',m.score(m.hear(m.np.zeros(16000)),[m.tokens.of('one two three')],'en'));sys.exit()
    try:serve()
    except Exception:
        (DATA/'error.log').write_text(traceback.format_exc(),encoding='utf-8')
        raise
