"""What kind of music an artist makes, from MusicBrainz, a free and open music encyclopedia."""
import json
import threading
import time
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode
from catalog import canonical, credits, fetch, names

def ask(url):
    # MusicBrainz is often busy. The sound chooses the style if this takes long.
    for wait in (2,4,10,20,40,None):
        try:return fetch(url,dict,1024*1024)
        except OSError as exc:
            if isinstance(exc,HTTPError) and exc.code!=503 or wait is None:raise
        time.sleep(wait)

def lookup(artist):
    """{tag: votes} for the artist, or {} when nobody has tagged them. Only the name is sent."""
    for i,name in enumerate(credits(artist)[:2]):
        if i:time.sleep(1.1) # MusicBrainz allows one request per second.
        quoted='"'+name.replace('\\',' ').replace('"',' ')+'"'
        data=ask('https://musicbrainz.org/ws/2/artist?'+urlencode({'query':'artist:'+quoted,'fmt':'json','limit':5}))
        for row in data.get('artists') or []:
            if not isinstance(row,dict) or not isinstance(row.get('name'),str) or not names(row['name'])&names(name):continue
            tags={}
            for t in row.get('tags') or []:
                if isinstance(t,dict) and isinstance(t.get('name'),str) and type(t.get('count')) is int and t['count']>0:
                    tags[t['name'].casefold()[:40]]=t['count']
            if tags:return dict(sorted(tags.items(),key=lambda x:-x[1])[:12])
    return {}

class Genres:
    def __init__(self,path):
        self.path=path;self.busy=set();self.failed={}
        try:self.known=json.loads(path.read_text(encoding='utf-8'))
        except (OSError,ValueError):self.known={}
        if not isinstance(self.known,dict):self.known={}
    def get(self,artist,now):
        """Tags, {} when there are none, or None while the answer is on its way."""
        key=canonical(artist)
        if not key:return {}
        if key in self.known:return self.known[key]
        if self.failed.get(key,0)>now:return {}
        if key not in self.busy:
            self.busy.add(key)
            threading.Thread(target=self.background,args=(artist,key,now),daemon=True).start()
        return None
    def background(self,artist,key,now):
        try:
            self.known[key]=lookup(artist)
            while len(self.known)>500:self.known.pop(next(iter(self.known)))
            part=self.path.with_suffix('.new')
            part.write_text(json.dumps(self.known,ensure_ascii=False),encoding='utf-8');part.replace(self.path)
        except (OSError,ValueError,HTTPException):self.failed[key]=now+300
        finally:self.busy.discard(key)

class Mood:
    """A rough guess from the sound itself, for artists without tags."""
    def __init__(self):self.reset()
    def reset(self):self.n=0;self.level=self.low=self.high=0.
    def hear(self,bands):
        if any(bands):
            self.n+=1;self.level+=sum(bands)/len(bands);self.low+=sum(bands[:8])/8;self.high+=sum(bands[16:])/8
    def tags(self):
        """None until about ten seconds were heard."""
        if self.n<300:return None
        level,bright=self.level/self.n/255,self.high/max(1,self.low)
        if level>.55:return {'metal':3,'hard rock':3,'punk':2,'metalcore':2} if bright>.6 else {'hip hop':3,'electronic':3,'dance':2}
        if level>.4:return {'pop':3,'indie':2,'funk':2,'synthpop':2,'alternative':2}
        return {'folk':3,'classical':2,'ballad':2} if bright>.45 else {'jazz':3,'soul':3,'ambient':3}
