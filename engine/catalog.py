"""Background LRCLIB lookup. Timed lyrics are saved as LRC files in a local cache."""
import json
import re
import threading
import time
import unicodedata
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from lyrics import Lyrics,seconds
try:import yaml
except ImportError:yaml=None

def canonical(value):
    return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',value).casefold()))

LABEL=re.compile(r'(?i)\s*[\[(]\s*(?:(?:official|original|animated|music|muzik|rasmi|lagu|lyrics?|lyrical|lirik|versi lirik|color coded|video|audio|clip|klip|karaoke|with|visuali[sz]er|explicit|hd|hq|uhd|4k|1080p|m/?v)\b[\s/|,.-]*)+[\])]')
GUEST=re.compile(r'(?i)\s*[\[(]\s*(?:feat|ft|featuring)\b[^\])]*[\])]|\s+(?:feat\.|ft\b\.?|featuring\b)\s*[^\[(]+')

# These say that it is the usual recording of a song, not another one.
PLAIN=r'(?:(?:first|1st|original|official|album|studio|single|full|main)\s+versi(?:on|e)?|versi\s+(?:asal|asli|original|pertama|penuh|album|studio|full))'
USUAL=re.compile(r'(?i)\s*[\[(]\s*'+PLAIN+r'\s*[\])]|(?:\s+-)?\s+\b'+PLAIN+r'\s*$')
OTHER=re.compile(r'(?i)\s*[\[(][^\])]*\b(?:version|versi|ver)\b[^\])]*[\])]')
def bare(value):
    """Drop video labels and guest credits. (Live) or (Remix) stay: they are other recordings."""
    # YouTube wraps @handles in invisible direction marks.
    value=''.join(c for c in value if unicodedata.category(c)!='Cf')
    value=re.sub(r'(?<!\w)@(?=\w)','',value)
    text=' '.join(GUEST.sub(' ',LABEL.sub(' ',USUAL.sub(' ',value))).split()) or value.strip()
    return re.sub(r'^["“”](.+)["“”]$',r'\1',text)

def credits(artist):
    """The full credit first ("Simon & Garfunkel"), then each name in it."""
    parts=re.split(r'(?i)\s*[,;&/×]\s*|\s+(?:x|and|with|feat\.?|ft\.?|featuring)\s+',artist)
    return list(dict.fromkeys(p for p in (artist,*parts) if canonical(p)))

def names(artist):
    # Without spaces, so the handle ElectricCallboy equals Electric Callboy.
    return {canonical(p).replace(' ','') for p in credits(artist)}

# Words around a song name that say nothing about the recording, in English and Malay.
NOISE=set("""official original video videos audio music muzik lyric lyrics lirik liriks lyrical clip klip mv m v rasmi
hd hq uhd 4k 1080p 720p full lagu song visualizer visualiser color colour coded explicit remaster remastered karaoke
with dengan the and dan by oleh feat ft featuring ost tema theme new baru terbaru lyricby""".split())
# Another performance has other timing, so these must be on both sides.
VERSION=re.compile(r'(?:live|cover|remix|acoustic|akustik|unplugged|instrumental|reimagined|reprise|demo|piano|sped|slowed|nightcore|'
    r'medley|mashup|konsert|concert|versi|version|ver|edit|parodi|parody|reaction|tutorial|practice|dj|koplo|orkestra|acapella|'
    r'(?:ajl|sfmm|ffm|jamminghot)\d*)$')
HONORIFIC=set('dato datuk datin dato\' tan sri seri dr tun puan ustaz'.split())
SPLIT=re.compile(r'[|()\[\]{}"“”‘:/•]|\s[-–—~]+|[-–—~]+\s|(?<!\w)[\'’]|[\'’](?!\w)')

SONG=re.compile(r'(?i)\b(?:lirik|lyrics?|official|rasmi|m/?v|lagu|ost|karaoke|music video|muzik)\b')

MIX=re.compile(r'(?i)\b(?:songs?|lagu2?|music|mu[sz]ik|mix(?:tape)?|megamix|playlists?|hits|albums?|medley|non[- ]?stop|[ck]ompila(?:tion|si)|best of|'
    r'greatest|ballads?|anthems?|dj set|ost|soundtracks?|lirik|lyrics?|nasyid|dangdut|rock|punk|pop|jazz|hip[- ]?hop|r&b|lo-?fi|reggae|jiwang|balada)\b')

def words(text):return canonical(re.sub(r"(?<=\w)['’`](?=\w)",'',text)).split()
def person(name):
    out=[w for w in words(name) if w not in HONORIFIC] or words(name)
    return out[:-1] if len(out)>1 and out[-1]=='band' else out
def pieces(text):return [w for w in map(words,SPLIT.split(text)) if w]
def within(small,big):
    """Where the name is in the words, also when one side is written without spaces."""
    goal=''.join(small)
    for i in range(len(big)):
        run=''
        for j in range(i,len(big)):
            run+=big[j]
            if run==goal:return i,j+1
            if len(run)>=len(goal):break
    return None

def same(video,artist,track):
    """Does this video title name the artist and the track, and no other version of it?"""
    text=USUAL.sub(' ',re.sub(r'(?i)\bversi lirik\b','lirik',video))
    text=''.join(c for c in GUEST.sub(' ',text) if unicodedata.category(c)!='Cf')
    track=re.sub(r'(?i)\s+-\s+topic$','',track);artist=re.sub(r'(?i)\s+-\s+topic$','',artist);track=USUAL.sub(' ',track).strip() or track
    # Someone saved the lyrics under the name of the video itself.
    if len(words(track))>3 and words(track)==words(video):return True
    parts=[[w for w in p if w not in HONORIFIC] for p in pieces(text)]
    people=[p for p in map(person,credits(artist)) if p]
    everyone=[p for p in people if any(within(p,q) for q in parts)]
    if not everyone:return False
    # The record's own title, without credits such as "(OST ...)" or a repeated artist.
    own=[p for p in pieces(GUEST.sub(' ',track)) if not p[0] in ('ost','from','feat','ft','with') and p not in people]
    own=[q for q in ([w for w in p if w not in NOISE] for p in own) if q] or pieces(GUEST.sub(' ',track))
    if not own:return False
    said={w for p in parts for w in p}
    versions=lambda ws:{w for w in ws if VERSION.match(w)}
    if versions(said)!=versions(w for p in pieces(track) for w in p):return False
    forms=[own[0]] if all(set(p)<=said for p in own[1:]) else []
    if len(own)>1:forms.append([w for p in own for w in p])
    joined=lambda ws:''.join(ws)
    for goal in forms:
        for i in range(len(parts)):
            for j in (i+1,i+2):
                seg=[w for p in parts[i:j] for w in p]
                # Take the artist out of a piece such as "Iklim-Suci Dalam Debu", but not when it is the title itself.
                tries=[seg] if any(within(p,q) for p in people for k,q in enumerate(parts) if not i<=k<j) else []
                for p in everyone:
                    at=within(p,seg)
                    if at:tries.append(seg[:at[0]]+seg[at[1]:])
                for t in tries:
                    if joined(t)==joined(goal) or joined(w for w in t if w not in NOISE)==joined(w for w in goal if w not in NOISE)!='':return True
    return False

def query(video):
    """The title without labels, for a free search."""
    text=''.join(c for c in video if unicodedata.category(c)!='Cf')
    return ' '.join(w for p in pieces(GUEST.sub(' ',USUAL.sub(' ',text))) for w in p if w not in NOISE and w not in HONORIFIC)

def matches(artist,title,duration,records,video='',slack=2):
    """Same song within two seconds, as (kind,delta,id), word timing first."""
    candidates=[]
    other=False
    text=video or (artist+' - '+title if artist else title)
    for row in records:
        if not isinstance(row,dict):continue
        if not all(isinstance(row.get(k),str) for k in ('artistName','trackName')):continue
        if type(row.get('duration')) not in (int,float):continue
        if not same(text,row['artistName'],row['trackName']):continue
        delta=abs(row['duration']-duration)
        if not delta<=slack:
            other=True
            continue
        kind=next((i for i,k in enumerate((('hasWordSync',),('hasSyncedLyrics','syncedLyrics'),('hasPlainLyrics','plainLyrics'),('instrumental',)))
                   if any(row.get(x) for x in k)),4)
        candidates.append((kind,delta,row['id'] if type(row.get('id')) is int else 0))
    return sorted(candidates),other

def availability(artist,title,duration,records,video=''):
    candidates,other=matches(artist,title,duration,records,video)
    if not candidates:return 'LRCLIB  ·  No matching version' + ('  ·  Other version exists' if other else '')
    kind=candidates[0][0]
    return ('LRCLIB  ·  Word timing found  ·  Not saved',
            'LRCLIB  ·  Line timing found  ·  Not saved',
            'LRCLIB  ·  Untimed text only',
            'LRCLIB  ·  Instrumental','LRCLIB  ·  No lyrics')[kind]

def fetch(path,kind,limit,form='application/json'):
    request=Request(path,headers={
        'User-Agent':'Nadi/1.0 (desktop lyrics app)',
        'Accept':'application/json'})
    with urlopen(request,timeout=6) as response:
        if response.headers.get_content_type() not in ('application/json',form):raise ValueError()
        data=json.loads(response.read(limit))
        if not isinstance(data,kind):raise ValueError()
        return data

PATIENCE=4.5 # Seconds that several questions together may take. What has come by then must do.
def together(jobs,enough=None,patience=PATIENCE):
    """(results of all jobs, whether all of them answered). They run at the same time. One that fails does no harm while another has an answer.
    enough(results): these will do. The others get a moment more, because the more files, the better the choice."""
    done=[None]*len(jobs);began=time.monotonic();since=None
    def run(i):
        try:done[i]=(jobs[i](),None)
        except (ValueError,OSError,HTTPException) as exc:done[i]=(None,exc)
    for i in range(len(jobs)):threading.Thread(target=run,args=(i,),daemon=True).start()
    seen=-1
    while None in done:
        now=time.monotonic();here=[d for d in done if d]
        if enough and since is None and len(here)!=seen:
            seen=len(here)
            if enough([d[0] for d in here if d[1] is None]):since=now
        if since is not None and now-since>.6 or now-began>patience:break
        time.sleep(.02)
    here=[d for d in done if d];good=[r for r,exc in here if exc is None]
    if jobs and not good:raise here[0][1] if here else TimeoutError()
    return good,len(good)==len(jobs)

def timecode(ms):
    return '%02d:%02d.%03d'%(ms//60000,ms//1000%60,ms%1000)

def word_lrc(source):
    """LRCLIB lyricsfile (YAML) to LRC with a <time> before every word."""
    if yaml is None or not isinstance(source,str):return ''
    try:data=yaml.load(source,getattr(yaml,'CSafeLoader',yaml.SafeLoader))
    except yaml.YAMLError:return ''
    lines=data.get('lines') if isinstance(data,dict) else None
    good=lambda x:type(x) is int and 0<=x<36000000
    rows=[l for l in lines if isinstance(l,dict) and good(l.get('start_ms'))] if isinstance(lines,list) else []
    rows.sort(key=lambda l:l['start_ms'])
    out=[]
    for i,line in enumerate(rows):
        words=line.get('words')
        words=[w for w in words if isinstance(w,dict) and good(w.get('start_ms'))] if isinstance(words,list) else []
        flat=lambda x:re.sub(r'\s+',' ',str(x or '')).replace('<','‹').replace('>','›')
        text=''.join('<%s>%s'%(timecode(w['start_ms']),flat(w.get('text'))) for w in words) or flat(line.get('text'))
        out.append('[%s]%s'%(timecode(line['start_ms']),text))
        # Clear the line only for a real vocal break, not for a breath.
        end=line.get('end_ms')
        following=rows[i+1]['start_ms'] if i+1<len(rows) else float('inf')
        if good(end) and end>line['start_ms'] and following-end>2000:
            out.append('[%s]'%timecode(end+400))
    return '\n'.join(out)

def timed(record):
    """Best timed text in a record, or '' when it has none that Nadi can show."""
    for text in (word_lrc(record.get('lyricsfile')),record.get('syncedLyrics')):
        if isinstance(text,str) and any(c.text for c in Lyrics(text).cues):return text
    return ''

def segments(video,duration):
    """Windows does not tell which video plays, so the parts that are not music are unknown here."""
    return []

def choose(artist,title,duration,records,video='',slack=2):
    """Timed (text, length difference, artist) on which most uploads of this recording agree, word timing first."""
    rows={}
    for row in records:
        if isinstance(row,dict) and type(row.get('id')) is int:rows[row['id']]=row
    options=[]
    for kind,delta,number in matches(artist,title,duration,list(rows.values()),video,slack)[0]:
        text=timed(rows[number]) if kind<2 and number else ''
        if text:options.append((kind,delta,next(c.start for c in Lyrics(text).cues if c.text),text,number))
    if slack>2:options=[o for o in options if o[1]<=min(x[1] for x in options)+1]
    if not options:return None
    first=sorted(o[2] for o in options)
    middle=first[(len(first)-1)//2]
    best=min(options,key=lambda o:(abs(o[2]-middle)>1,o[0],abs(o[2]-middle),o[1]))
    return best[3],best[1],rows[best[4]]['artistName']

def lend(text,artist,title,records,video=''):
    """Give lines without word times those of the same line in another file of this song, which is sung much the same."""
    mine=Lyrics(text).cues
    if any(c.words for c in mine):return text
    known={};video=video or (artist+' - '+title if artist else title)
    for row in records:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) for k in ('artistName','trackName')) or not row.get('lyricsfile') or not same(video,row['artistName'],row['trackName']):continue
        for c in Lyrics(word_lrc(row['lyricsfile'])).cues:
            if len(c.words)>1:known.setdefault(canonical(c.text),[t-c.start for t,_,n in c.words if n])
    if not known:return text
    out=[]
    for line in text.splitlines():
        m=re.match(r'^\[(\d+(?::\d+)+(?:[.,]\d+)?)\](.*)$',line);said=m[2].split() if m else [];rel=known.get(canonical(m[2])) if m else None
        if rel and len(rel)==len(said):
            start=seconds(m[1]);room=next((c.start for c in mine if c.start>start),start+60)-start;fit=min(1,room*.95/max(.1,rel[-1]+.3))
            line='[%s]'%m[1]+' '.join('<%s>%s'%(timecode(round(1000*(start+max(0,t)*fit))),w) for t,w in zip(rel,said))
        out.append(line)
    return '\n'.join(out)

EXTRA=8,.5 # Seconds that a video must be longer than the recording to count as a longer cut of it, and the part of it that may be extra.
def recording(artist,title,duration,records,video='',text=''):
    """The length of the recording that these lyrics are timed for, or 0 when they fit the video as far as anyone can tell.
    People save the lyrics of the album under the length of the music video. The same times under another length give that away.
    Without text: the length of the shorter recording that most uploads of this song have."""
    starts=lambda t:[c.start for c in Lyrics(t).cues if c.text]
    mine=starts(text) if text else [];seen=set();lengths=[];rows=[]
    for row in records:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) for k in ('artistName','trackName')):continue
        if type(row.get('duration')) not in (int,float) or row.get('id') in seen or not same(video or (artist+' - '+title if artist else title),row['artistName'],row['trackName']):continue
        seen.add(row.get('id'));its=timed(row)
        if not its:continue
        if mine:
            its=starts(its);rows.append((round(row['duration']),its))
            # A second apart is still the same: several people timed the same song.
            if not its or abs(its[0]-mine[0])>1.2 or abs(its[-1]-mine[-1])>3 and sum(any(abs(a-b)<=1.2 for b in its) for a in mine)<.8*len(mine):continue
        lengths.append(round(row['duration']))
    if not lengths:return 0
    # A copy has the very same times. Who listened to this video and timed it again knows where its words are.
    if mine:
        copied=lambda a:any(EXTRA[0]<duration-n<=duration*EXTRA[1] and sum(any(abs(x-y)<.06 for y in b) for x in a)>.6*len(a) for n,b in rows)
        if not copied(mine):return 0
    fits=sum(abs(n-duration)<=NEAR for n in lengths);short=[n for n in lengths if EXTRA[0]<duration-n<=duration*EXTRA[1]]
    if not short or mine and len(short)<=fits:return 0
    return max(sorted(set(short)),key=lambda n:sum(abs(n-m)<=1 for m in short))

# A line such as "composer : name" in Chinese at the top of a NetEase file.
CREDIT=re.compile(r'(?m)^\[[\d:.]+\]\s*[\u4e00-\u9fff][^:：\n]{0,14}[:：].*\n?')
def netease(artist,title,duration,video,text):
    """Records in the shape LRCLIB uses, from NetEase Cloud Music. Only the song and artist name are sent."""
    site='https://music.163.com/api/'
    found=[]
    data=fetch(site+'search/get?'+urlencode({'s':text,'type':1,'limit':10}),dict,1024*1024,'text/plain')
    result=data.get('result')
    for s in (result.get('songs') if isinstance(result,dict) else None) or []:
        try:row=dict(id=-int(s['id']),trackName=str(s['name']),artistName=', '.join(str(a['name']) for a in s['artists']),duration=s['duration']/1000)
        except (KeyError,TypeError,ValueError):continue
        if len(found)>2 or not any(matches(artist,title,duration,[row],video,NEAR)):continue
        if abs(row['duration']-duration)>NEAR:continue
        part=fetch(site+'song/lyric?'+urlencode({'id':-row['id'],'lv':1,'kv':1,'tv':-1}),dict,1024*1024,'text/plain').get('lrc')
        lyric=part.get('lyric') if isinstance(part,dict) else None
        if isinstance(lyric,str):found.append(dict(row,syncedLyrics=CREDIT.sub('',lyric)))
    return found

EDITION=4 # Goes up when Nadi learns to choose better. Lyrics that an older one saved are looked up once more.
NEAR=8 # Seconds. Such a version is still used when nothing fits better, with a note that it may be off.
def questions(artist,title,text):
    """LRCLIB searches from exact to free. It answers with 20 songs at most, so the wording matters."""
    for name in credits(artist)[:3]:yield {'track_name':title,'artist_name':name}
    parts=[q for q in (query(' '.join(p)) for p in pieces(GUEST.sub(' ',text))) if q]
    seen=set()
    for q in (query(text),' '.join(parts[:2]),' '.join(parts[-2:])):
        if q and q not in seen and len(q)<120:
            seen.add(q)
            yield {'q':q}

def performer(title,duration,records,hint=''):
    """Who sings this song, when a list of songs names only the title. '' when that is not sure."""
    found={}
    for row in records:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) for k in ('artistName','trackName')):continue
        if type(row.get('duration')) not in (int,float) or abs(row['duration']-duration)>2:continue
        if canonical(bare(row['trackName']))!=canonical(bare(title)):continue
        text=timed(row)
        if text:found.setdefault(canonical(row['artistName']),[]).append((abs(row['duration']-duration),row['artistName'],text))
    if not found:return ''
    around=words(hint)
    named=[k for k in found if any(within(p,around) for p in map(person,credits(found[k][0][1])) if p)]
    best=max(named or found,key=lambda k:(len(found[k]),-min(r[0] for r in found[k])))
    if not named:
        # Covers have the same words. Other words mean another song with the same name.
        said=lambda k:{w for c in Lyrics(found[k][0][2]).cues for w in canonical(c.text).split()}
        mine=said(best)
        if any(len(mine&said(k))<.5*min(len(mine),len(said(k))) for k in found if k!=best):return ''
    return found[best][0][1]

BRACKET=re.compile(r'\s*(?:\[[^\]]*\]|\([^)]*\)|（[^）]*）|【[^】]*】)')
# Such a recording has other words, or none.
CHANGED=re.compile(r'(?:remix|instrumental|karaoke|mashup|medley|parodi|parody|reaction|tutorial|practice|dj|nightcore|cover|reprise)$')
def simpler(artist,title,text,listens):
    """(title, text) without what stands in brackets, when the words of the song are the same without it. None when there is nothing to drop.
    Another performance has other timing, so its brackets only go when Nadi can listen for the words."""
    drop=(BRACKET if listens else OTHER);plain=' '.join(drop.sub(' ',text).split());short=' '.join(drop.sub(' ',title).split())
    if plain==' '.join(text.split()) or not words(short) or not words(plain) or any(VERSION.match(w) for w in words(plain)):return None
    if any(CHANGED.match(w) for w in words(' '.join(m[0] for m in drop.finditer(text)))):return None
    return short,plain

def lookup(artist,title,duration,target=None,video='',raw='',hint=None,listens=False):
    """hint is the name of the video when the song is one of many in it. listens: Nadi can recognise sung words, so any recording of the song will do."""
    data=[];search=lambda ask:fetch('https://lrclib.net/api/search?'+urlencode(ask),list,4*1024*1024);whole=True
    if hint is not None and not artist:
        data=fetch('https://lrclib.net/api/search?'+urlencode({'q':title[:120]}),list,4*1024*1024)
        artist=performer(title,duration,data,hint)
        if not artist:return 'LRCLIB  ·  No matching version'
        raw=artist+' - '+title
    elif not artist and SONG.search(raw or title):
        # A music video that does not name its artist. The length and the words of the files must agree on one song.
        data=fetch('https://lrclib.net/api/search?'+urlencode({'q':query(title)[:120]}),list,4*1024*1024)
        artist=performer(title,duration,data)
        if artist:raw=artist+' - '+title
    cuts=segments(video,duration) if target else []
    song=duration-sum(b-a for a,b in cuts or [])
    text=raw or (artist+' - '+title if artist else title)
    asks=list(questions(artist,title,text))
    # Lists write both Artist - Song and Song - Artist, so a search that does not say which is which goes first.
    if hint is not None:asks.sort(key=lambda a:'q' not in a)
    flat=lambda lists:[r for rows in lists for r in rows]
    fits=lambda more=():any(k<2 for k,_,_ in matches(artist,title,song,data+flat(more),text)[0])
    plain=simpler(artist,title,text,listens)
    # The exact question and the free one go out together: who has the answer first saves the wait for the other.
    if not fits():
        first=[a for a in asks if 'q' not in a][:1]+[a for a in asks if 'q' in a][:1]
        rows,whole=together([lambda a=a:search(a) for a in first],fits);data+=flat(rows)
        if not fits():
            # All other questions at once, too: nobody waits for one after the other while the song plays.
            more=[a for a in asks if a not in first]
            if plain:more+=[a for a in questions(artist,*plain) if a not in first and a not in more][:3]
            jobs=[lambda a=a:search(a) for a in more[:6]]
            if target:jobs.append(lambda:netease(artist,title,song,text,query(text)))
            if jobs:
                try:rows,all_=together(jobs,fits);data+=flat(rows);whole=whole and all_
                except (ValueError,OSError,HTTPException):whole=False # The first questions were answered.
    if target:
        def pick(rows,slack=2):
            # Without its spoken parts the video should be as long as the recording.
            best=choose(artist,title,song,rows,text,slack)
            if best:return best,cuts or []
            return (choose(artist,title,duration,rows,text,slack) if cuts else None),[]
        best,used=pick(data)
        if not best:
            best,used=pick(data,NEAR)
            if not best and plain:
                # Nobody wrote down this version. The words are the same, and Nadi listens for when they are sung.
                best=choose(artist,plain[0],song,data,plain[1],120 if listens else 60);used=[]
                if best:best=(best[0],max(3,best[1]),best[2])
        made=recording(artist,title,song,data,text,best[0] if best else '')
        if made:
            whole=choose(artist,title,made,data,text)
            if whole:best=whole;used=[]
            elif not best:made=0
        # A shorter cut, or a video with a scene. The words are the same here, too.
        if not best and listens:best,used=choose(artist,title,song,data,text,120),[]
        if best:
            lyric,delta,singer=best;lyric=lend(lyric,artist,title,data,text)
            # follow.py finds where the recording is in a longer video.
            head='[nadi:%d]\n[ar:%s]\n'%(EDITION,re.sub(r'[\[\]\n]',' ',singer))+('[made:%d]\n'%made if made else '[near:%.0f]\n'%delta if delta>2 else '')
            lyric=head+''.join('[cut:%.3f-%.3f]\n'%cut for cut in used)+lyric
            if cuts is None:target=target.with_suffix('.unchecked.lrc')
            target.parent.mkdir(exist_ok=True)
            part=target.with_suffix('.new')
            part.write_text(lyric,encoding='utf-8')
            part.replace(target)
            return 'Lyrics saved'
        if not whole:raise TimeoutError() # Someone did not answer. That does not mean that there are none.
    return availability(artist,title,song,data,text)

class Catalog:
    def __init__(self,folder=None):
        self.folder=Path(folder) if folder else None
        self.current=None
        self.pending=set() # Songs that are asked for now. A new song does not wait for the last one.
        self.results=[]
        self.cache={}
        self.raw={} # What the player calls it, and the video it is a part of.
        self.retry=0;self.failed=0 # Times in a row without an answer
        self.listens=False # Can Nadi recognise sung words?

    def target(self,key):
        artist,title=canonical(key[0])[:80].strip(),canonical(key[1])[:80].strip()
        if not self.folder or not title or not (artist or key[3]):return None
        return self.folder/f'{artist}{" - "*bool(artist)}{title} [{key[2]}s]{" "*bool(key[3])}{key[3]}.lrc'

    def saved(self,artist,title,d):
        """Lyrics already downloaded for this video, without any network use."""
        return self.find((artist,title,round(d['duration']),d.get('video','')))

    def find(self,key):
        path=self.target(key)
        if not path or path.is_file():return path
        # Saved while SponsorBlock did not answer: use it for a day, then look again.
        path=path.with_suffix('.unchecked.lrc')
        return path if path.is_file() and time.time()-path.stat().st_mtime<86400 else None

    def background(self,key):
        try:
            result=lookup(*key[:3],self.target(key),key[3],*self.raw.get(key,('',None)),self.listens)
            self.failed=0;self.results.append((key,result,0))
        except HTTPError as exc:
            retry=exc.headers.get('Retry-After','')
            self.results.append((key,'LRCLIB  ·  Will try again soon',int(retry) if retry.isdecimal() and len(retry)<9 else 60))
        except (ValueError,OSError,HTTPException):
            # Most of the time the next try works.
            self.failed+=1;self.results.append((key,'LRCLIB  ·  Connection failed',(3,10,45)[min(self.failed,3)-1]))

    def again(self):
        """Forget that nothing was found, and ask once more."""
        self.cache.clear();self.retry=self.failed=0
    def status(self,artist,title,d,now):
        key=(artist,title,round(d['duration']),d.get('video',''))
        # A title without an artist is only looked up when it says that it is a song.
        if not title or not 1<=key[2]<=3600 or not artist and not (key[3] and (d.get('whole') or SONG.search(d.get('title','')))):
            self.current=None
            return 'No lyrics yet'
        while self.results:
            done,message,delay=self.results.pop(0)
            self.pending.discard(done)
            if delay:self.retry=now+delay
            # A saved file speaks for itself. If it is deleted later, look it up again.
            if message!='Lyrics saved' or not self.find(done):
                self.cache[done]=(now+(delay or 21600),message)
            if len(self.cache)>128:self.cache.pop(next(iter(self.cache)))
        if key!=self.current:
            self.current=key;self.raw={key:(d.get('title',''),d['whole']['name'] if d.get('whole') else None)}
            self.ready=now+.3
        cached=self.cache.get(key)
        if cached and cached[0]>now:return cached[1]
        if now<self.retry:return 'LRCLIB  ·  Will try again soon'
        if key not in self.pending and not d['running']:return 'No lyrics yet'
        if now>=self.ready and key not in self.pending and len(self.pending)<3:
            self.pending.add(key)
            threading.Thread(target=self.background,args=(key,),daemon=True).start()
        return 'LRCLIB  ·  Finding lyrics…'

