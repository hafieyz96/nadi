"""Local timed text, all positions in seconds. Positive user delay moves cues later."""
import bisect, html, re
from collections import defaultdict
from dataclasses import dataclass

timecode = r'(?:\d+:)?\d+:\d{1,2}(?:[.,]\d{1,3})?'
stamp = re.compile(r'\[('+timecode+r')\]')
word = re.compile(r'<('+timecode+r')>')
span = re.compile(r'('+timecode+r')\s*-->\s*('+timecode+r')')
def seconds(value):
    n=0
    for part in value.replace(',','.').split(':'):
        n=n*60+float(part)
    return n

def clean(s):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>','',s)).split())

@dataclass
class Cue:
    start: float
    end: float
    text: str
    words: list
    ends: bool=False # True when the file says where the singing stops.
    pace: float=1. # How much slower than usual this song is sung, see words.py

def cue(start,end,text,shift=0):
    parts=word.split(text)
    full=clean(text)
    chunks=[]
    prefix=parts[0]
    for i in range(1,len(parts),2):
        prefix+=parts[i+1]
        # Derive character offsets after collapsing spaces and removing markup.
        length=len(clean(prefix))
        left=len(clean(prefix[:-len(parts[i+1])])) if parts[i+1] else length
        if full[left:left+1]==' ': left+=1
        chunks.append((seconds(parts[i])+shift,left,max(0,length-left)))
    return Cue(start+shift,end+shift,full,sorted(chunks))

def choruses(cues):
    """[(start,end),...] of the chorus: the block of two to eight lines that comes back most, at least 25 seconds later."""
    cues=[c for c in cues if c.text]
    keys=[' '.join(re.findall(r'\w+',c.text.casefold())) for c in cues]
    best,found,size=0,[],0
    for n in range(2,9):
        places=defaultdict(list)
        for i in range(len(keys)-n+1):
            block=tuple(keys[i:i+n])
            if all(block) and len(set(block))>1 and (not places[block] or i-places[block][-1]>=n):places[block].append(i)
        for block,at in places.items():
            # A block that is sung twice in a row is one chorus.
            times=1;last=cues[at[0]].start
            for i in at[1:]:
                if cues[i].start-last>25:times+=1;last=cues[i].start
            score=(times-.6)*min(160,sum(map(len,set(block))))
            if times>1 and score>best:best,found,size=score,at,n
    spans=[]
    for i in found:
        a,b=cues[i].start,cues[i+size-1].end
        if spans and a-spans[-1][1]<1:spans[-1]=(spans[-1][0],b)
        else:spans.append((a,b))
    return spans

class Lyrics:
    def __init__(self,raw=''):
        lines=raw.lstrip('\ufeff').replace('\r','').splitlines()
        cues=[]
        offset=re.search(r'(?i)\[offset:\s*([+-]?\d+)\]',raw)
        shift=-int(offset[1])/1000 if offset else 0
        if any(span.search(l) for l in lines):
            for i,l in enumerate(lines):
                m=span.search(l)
                if not m: continue
                block=[]
                for j in range(i+1,len(lines)):
                    if not lines[j].strip() or span.search(lines[j]): break
                    block.append(lines[j])
                a,b=map(seconds,m.groups())
                if b>a:cues.append(cue(a,b,' '.join(block)))
        else:
            for l in lines:
                times=stamp.findall(l)
                for t in times:
                    a=seconds(t)
                    c=cue(a,float('inf'),stamp.sub('',l),shift)
                    if t!=times[0]:
                        c.words=[(s+a-seconds(times[0]),i,n) for s,i,n in c.words]
                    cues.append(c)
        self.cuts=sorted((float(a),float(b)) for a,b in re.findall(r'\[cut:([\d.]+)-([\d.]+)\]',raw))
        found=re.search(r'(?m)^\[ar:([^\]\n]+)\]',raw);self.artist=found[1].strip() if found else ''
        found=re.search(r'(?m)^\[near:(\d+)\]',raw);self.near=int(found[1]) if found else 0
        found=re.search(r'(?m)^\[made:(\d+)\]',raw);self.made=int(found[1]) if found else 0 # Length of the recording, when the video is longer
        found=re.search(r'(?m)^\[nadi:(\d+)\]',raw);self.edition=int(found[1]) if found else 0
        self.plain=[]
        if not cues:
            self.plain=[clean(l) for l in lines if clean(l) and not l.startswith('[')]
        self.cues=sorted(cues,key=lambda c:c.start)
        self.times=[c.start for c in self.cues]
        for i,c in enumerate(self.cues):
            if c.end==float('inf'):
                c.end=self.times[i+1] if i+1<len(cues) else c.start+9
                c.ends=i+1<len(cues) and not self.cues[i+1].text
        self.chorus=choruses(self.cues)

    def song_time(self,t):
        """Video time to song time. None while the video shows something else."""
        shift=0
        for a,b in self.cuts:
            if a<=t<b:return None
            if t>=b:shift+=b-a
        return t-shift

    def first(self):
        """Video time of the first sung line."""
        t=next((c.start for c in self.cues if c.text),float('inf'))
        for a,b in self.cuts:
            if t>=a:t+=b-a
        return t

    def frame(self,t,page=0):
        if t is None:t=float('-inf')
        if self.plain:
            i=min(max(page,0),len(self.plain)-1)
            return (self.plain[i-1] if i else '', self.plain[i], self.plain[i+1] if i+1<len(self.plain) else '',0,0,1,'TEXT  %d/%d'%(i+1,len(self.plain)))
        i=bisect.bisect_right(self.times,t)-1
        c=self.cues[i] if i>=0 else None
        after=self.cues[i+1].text if i+1<len(self.cues) else ''
        if not c or c.end<=t or not c.text:
            return ('','',after,0,0,1,'BREAK')
        prev=self.cues[i-1].text if i else ''
        active=next((w for w in reversed(c.words) if t>=w[0]),None)
        left,n=active[1:] if active else (0,0)
        return prev,c.text,after,left,n,min(1,(t-c.start)/.32),'WORD' if c.words else 'LINE'

def decode(data):
    if data.startswith((b'\xff\xfe',b'\xfe\xff')):return data.decode('utf-16')
    return data.decode('utf-8-sig')

