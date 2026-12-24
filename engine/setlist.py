"""One video with many songs: the songs in it and when each one starts, from the video's own description on YouTube.

Windows tells the title, the channel and the length, but not which video it is. So the video is looked up by its title,
and only one with the same title, channel and length counts."""
import json
import re
import threading
import time
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from catalog import canonical

LONG=600 # Seconds. A shorter video is one song, or too little to look for.
# Only a title that speaks of music is ever sent, so that other videos stay private.
MIX=re.compile(r'(?i)\b(?:songs?|lagu2?|music|mu[sz]ik|mix(?:tape)?|megamix|playlists?|hits|albums?|medley|non[- ]?stop|[ck]ompila(?:tion|si)|best of|'
    r'greatest|ballads?|anthems?|dj set|ost|soundtracks?|lirik|lyrics?|nasyid|dangdut|rock|punk|pop|jazz|hip[- ]?hop|r&b|lo-?fi|reggae|jiwang|balada)\b')
# These are other recordings than the ones that lyrics are timed for.
OTHER=re.compile(r'(?i)\b(?:live|concert|konsert|covers?|instrumental|instrumen|piano|nightcore|sped|slowed)\b')
STAMP=re.compile(r'(?<![\d:.])(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?![\d:])')
EDGE=' \t-–—−~|•·*:.,>»→=_#▶►♪♫🎵🎶\u200b\ufeff'

def clean(text,place):
    """The name of a song in a list, without its number and the marks around it."""
    text=re.sub(r'[\[(]\s*[-–—~]?\s*[\])]',' ',STAMP.sub(' ',text))
    text=' '.join(text.split()).strip(EDGE)
    number=re.match(r'(\d{1,3})\s*([.)\]:\-–—]*)\s*(?=\S)',text)
    # "99 Problems" keeps its number, "02. Title" and "2 - Title" do not.
    if number and number[2] and (number[2][0] in '.)]' or int(number[1]) in (place,place+1)) or number and number[1][0]=='0' and int(number[1]) in (place,place+1):
        text=text[number.end():]
    return text.strip(EDGE)[:160]

def listed(text):
    """[(start,name),...] from the lines of a description that have a time."""
    lines=[l.strip() for l in text.splitlines()]
    found=[]
    for i,line in enumerate(lines):
        m=STAMP.search(line)
        if not m or int(m[3])>59:continue
        start=int(m[1] or 0)*3600+int(m[2])*60+int(m[3])
        if found and start<=found[-1][0]:
            # The real list can come after a lone time in the text above it.
            if start>5 or len(found)>2:continue
            found=[]
        name=clean(line,len(found))
        if not name and i+1<len(lines) and not STAMP.search(lines[i+1]):name=clean(lines[i+1],len(found))
        if re.search(r'\w',name):found.append((start,name))
    return found

def songs(rows,duration):
    """The rows as [[start,end,name],...], or [] when they do not look like songs one after the other."""
    rows=[r for r in rows if r[0]<duration-5]
    if len(rows)<3 or rows[0][0]>120:return []
    out=[[a,b,name] for (a,name),b in zip(rows,[r[0] for r in rows[1:]]+[duration])]
    middle=sorted(b-a for a,b,_ in out)[len(out)//2]
    # A much longer piece is a hole in the list: nobody knows what plays there.
    return [r for r in out if r[1]-r[0]<=900] if 30<=middle<=720 else []

def page(url):
    request=Request(url,headers={'User-Agent':'Nadi/1.0 (desktop lyrics app)','Accept-Language':'en'})
    with urlopen(request,timeout=10) as response:
        text=response.read(8*1024*1024).decode('utf-8','replace')
    at=text.find('var ytInitialData')
    if at<0:raise ValueError()
    return json.JSONDecoder().raw_decode(text,text.index('{',at))[0]

def walk(data,key):
    """Every value under this key, wherever YouTube puts it."""
    todo=[data]
    while todo:
        x=todo.pop()
        if isinstance(x,dict):
            if key in x:yield x[key]
            todo.extend(reversed(list(x.values())))
        elif isinstance(x,list):todo.extend(reversed(x))

def written(x):
    if not isinstance(x,dict):return ''
    return str(x.get('simpleText') or x.get('content') or ''.join(str(r.get('text','')) for r in x.get('runs') or [] if isinstance(r,dict)))

def length(text):
    parts=text.split(':')
    return sum(int(p)*60**i for i,p in enumerate(reversed(parts))) if all(p.isdecimal() for p in parts) else 0

def which(data,title,channel,duration):
    """The id of this very video in the search results, or ''."""
    for v in walk(data,'videoRenderer'):
        if not isinstance(v,dict) or not re.fullmatch(r'[\w-]{11}',str(v.get('videoId'))):continue
        if canonical(written(v.get('title')))!=canonical(title) or abs(length(written(v.get('lengthText')))-duration)>2:continue
        if channel and canonical(written(v.get('ownerText')))!=canonical(channel):continue
        return v['videoId']
    return ''

def lookup(title,channel,duration):
    video=which(page('https://www.youtube.com/results?'+urlencode({'search_query':(title+' '+channel).strip()})),title,channel,duration)
    if not video:return []
    data=page('https://www.youtube.com/watch?v='+video)
    for text in walk(data,'attributedDescription'):
        found=songs(listed(written(text)),duration)
        if found:return found
    # Chapters that YouTube shows although the description has no times.
    rows=[]
    for c in walk(data,'chapterRenderer'):
        start=c.get('timeRangeStartMillis') if isinstance(c,dict) else None
        if type(start) is int and (not rows or start/1000>rows[-1][0]):rows.append((start//1000,clean(written(c.get('title')),len(rows))))
    return songs([r for r in rows if r[1]],duration)

def good(rows):
    return isinstance(rows,list) and all(isinstance(r,list) and len(r)==3 and all(type(x) in (int,float) for x in r[:2]) and isinstance(r[2],str) for r in rows)

class Setlists:
    """The songs of the videos that were played, kept on this PC."""
    def __init__(self,folder):
        self.folder=Path(folder);self.known={};self.wait={};self.busy=None;self.seen=None
    def wanted(self,d):
        return bool(d and d.get('web') and d['duration']>=LONG and MIX.search(d['name']) and not OTHER.search(d['name']))
    def get(self,d,now):
        """[[start,end,name],...], [] when there is no list, or None while the answer is on its way."""
        if not self.wanted(d):return []
        key='%s-%d'%(d['video'],round(d['duration']))
        if key in self.known:return self.known[key]
        if self.seen is None or self.seen[0]!=key:
            self.seen=(key,now)
            try:rows=json.loads((self.folder/(key+'.json')).read_text(encoding='utf-8'))
            except (OSError,ValueError):rows=None
            if rows and good(rows):
                self.known[key]=rows
                return rows
        if self.wait.get(key,0)>now:return []
        # Someone who skips through videos does not need the list of each.
        if self.busy is None and d['running'] and now-self.seen[1]>1.5:
            self.busy=key
            threading.Thread(target=self.background,args=(key,d['name'],d['channel'],d['duration'],now),daemon=True).start()
        return None
    def background(self,key,title,channel,duration,now):
        try:
            rows=lookup(title,channel,duration)
            if rows:
                self.folder.mkdir(parents=True,exist_ok=True)
                part=self.folder/(key+'.new')
                part.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8');part.replace(self.folder/(key+'.json'))
            self.known[key]=rows
        except (OSError,ValueError,HTTPException,RecursionError):self.wait[key]=now+120
        finally:self.busy=None
