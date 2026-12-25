"""What makes the visualizer hit: kick, snare and drops apart, and the levels it shows, shaped by the user's knobs.
Nothing here changes what you hear. The rest of Nadi, such as beats, melody and style, keeps the plain levels."""
from collections import deque
from statistics import median
import math

# The knobs of the visualizer: lowest, highest and one step. A knob that was not turned is on Auto and follows the song.
KNOBS=dict(impact=(0,150,10),bass=(-12,12,2),mid=(-12,12,2),treble=(-12,12,2),gain=(-12,12,2),speed=(-5,5,1))

HEAVY=('metal','core','thrash','djent','grindcore','sludge','doom','screamo','hard rock','industrial')
LIVELY=('rock','punk','grunge','electro','techno','house','dance','edm','dubstep','drum and bass','trap','hip hop','rap','breakbeat','phonk')
def heaviness(tags):
    """0.3 for a calm artist up to 1 for metal, from the music tags."""
    total=sum((tags or {}).values())
    if not total:return .35
    kind=lambda t:1 if any(h in t for h in HEAVY) and t not in ('hardcore hip hop','breakcore') else .65 if any(l in t for l in LIVELY) else .3
    return min(1,1.15*sum(kind(t)*n for t,n in tags.items())/total)

class Force:
    """How hard this song itself plays, whatever its artist is known for. Distorted guitars and loud drums fill every band.
    A piano, a soft voice or a quiet verse leaves the high ones far below the loudest. The volume does not matter."""
    def __init__(self):self.reset()
    def reset(self):self.now=self.long=None;self.heard=0.;self.at=0.;self.calm=None
    def hear(self,bands,now):
        """now follows the part of the song, long the last 15 seconds. Both are 0 to 1, or None before anything was heard."""
        step,self.at=now-self.at,now
        if not any(bands) or not 0<step<.5:return
        top=max(bands)/255;full=top-sum(bands)/len(bands)/255;dull=(sum(bands[6:14])/8-sum(bands[15:23])/8)/255
        hard=max(0,min(1,(.32-full)/.09,(.3-dull)/.1))
        if self.now is None:self.now=self.long=hard*.5
        self.heard+=step
        self.now+=(hard-self.now)*(1-math.exp(-step/(1.5 if hard>self.now else 4)))
        self.long+=(hard-self.long)*(1-math.exp(-step/min(15,max(2,self.heard))))
    def gentle(self,tender):
        """Whether the song should look calm, or None before that is known. A song that opens softly may still turn hard, once.
        A hard song does not turn calm in a quiet part."""
        if tender>=.6:self.calm=True
        elif self.long is not None and self.heard>5:
            if self.calm is None:
                # When it is still rising, the band is about to come in.
                if self.heard>12 or self.now<.2 or self.long>.6:self.calm=self.long<.35 and self.now<.45
            elif self.calm and self.long>.55:self.calm=False
        return self.calm

class Drum:
    """Hits in a few bands: a rise above what is usual there in the last second."""
    def __init__(self,low,high,usual,least,gap):
        self.range=slice(low,high);self.size=high-low;self.usual=usual;self.least=least;self.gap=gap
        self.n=0;self.strength=0.;self.reset()
    def reset(self):self.past=deque();self.at=-9.
    def hear(self,before,bands,now,blocked=False):
        rise=sum(max(0,b-a) for a,b in zip(before[self.range],bands[self.range]))/255/self.size
        while self.past and now-self.past[0][0]>1:self.past.popleft()
        past=[r for _,r in self.past];self.past.append((now,rise))
        if blocked or len(past)<4 or rise<=median(past)*self.usual+self.least or now-self.at<self.gap:return False
        self.n+=1;self.at=now;self.strength=round(.4+.6*rise/max(rise,*past),2)
        return True

SMOOTH=.45
class Hits:
    """n counts, so a display that skips a frame still sees a new hit."""
    def __init__(self):
        self.kick=Drum(0,4,1.4,.02,.1);self.snare=Drum(14,24,2.2,.014,.12)
        self.drops=0;self.levels=self.soft=None;self.at=self.dropped=self.since=-9.;self.fast=self.slow=0.
    def hear(self,bands,now):
        if bands is self.levels:return
        fresh=self.levels and now-self.at<.5
        before,step=self.soft,now-self.at
        self.levels,self.at=bands if any(bands) else None,now
        if not self.levels:return
        # The levels come as they are, and tremble with every string.
        bands=self.soft=[a+(b-a)*SMOOTH for a,b in zip(before,bands)] if fresh else list(bands)
        level=sum(bands)/len(bands)/255
        if not fresh:
            self.kick.reset();self.snare.reset();self.fast=self.slow=level;self.since=now
            return
        # A snare has some low sound too. It is not a kick as well.
        snare=self.snare.hear(before,bands,now)
        self.kick.hear(before,bands,now,snare)
        # The band comes in after a quieter part: the moment for the biggest hit.
        self.fast+=(level-self.fast)*(1-math.exp(-step/.12))
        if self.fast-self.slow>.085 and self.fast>.42 and now-self.dropped>5 and now-self.since>3:
            self.drops+=1;self.dropped=now;self.slow=self.fast
        self.slow+=(level-self.slow)*(1-math.exp(-step/2.5))

def knobs(prefs):
    """The knobs that the user turned. The others are on Auto."""
    saved=prefs.get('knobs') if isinstance(prefs.get('knobs'),dict) else {}
    return {k:max(low,min(high,saved[k])) for k,(low,high,_) in KNOBS.items() if type(saved.get(k)) is int}
def turn(prefs,name,how,now):
    """how: up, down, auto or a number. now: where Auto has the knob, so that turning starts from there."""
    low,high,step=KNOBS[name];mine=knobs(prefs)
    if how=='auto':mine.pop(name,None)
    else:
        at=mine.get(name,now)
        value=math.floor(at/step+1)*step if how=='up' else math.ceil(at/step-1)*step if how=='down' else round(int(how)/step)*step
        mine[name]=max(low,min(high,value))
    prefs['knobs']=mine

def speeds(speed):
    """How much of the way to a new level a bar goes in 1/30 second: up, down."""
    s=speed/5
    return (.72+.24*s,.26+.24*s) if s>0 else (.72+.42*s,.26+.17*s)

DB=255/76 # Steps of the level per decibel, see Spectrum.cs.
class Shape:
    """The levels that the visualizer shows, and where the knobs are."""
    def __init__(self):self.floor=self.roof=None;self.top=200.;self.at=0;self.at_knob={};self.mine={}
    def set(self,prefs,heavy):
        """Auto: heavy songs hit harder, with more bass and treble and quicker bars. Calm songs look as before."""
        mine=knobs(prefs);much=max(0,min(1,(heavy-.35)/.65))
        auto=dict(impact=round(100*heavy),bass=round(4*much),mid=round(-2*much),treble=round(6*much),
            gain=round(max(-2,min(10,(212-self.top)/3.4))*(self.top>70)),speed=round(3*much))
        self.at_knob={k:mine.get(k,v) for k,v in auto.items()};self.mine=mine
        return self.at_knob
    def text(self):
        """name:value:1 when it is on Auto, for the displays."""
        return ';'.join('%s:%d:%d'%(k,v,k not in self.mine) for k,v in self.at_knob.items())
    def apply(self,bands,now):
        if not any(bands):return bands
        step=min(.2,max(0,now-self.at));self.at=now;fade=lambda s:1-math.exp(-step/s)
        self.top+=(max(bands)-self.top)*fade(.3 if max(bands)>self.top else 6)
        k=self.at_knob;out=[]
        for i,b in enumerate(bands):
            # Bass up to 130 Hz, the middle around 700 Hz, treble from 3 kHz.
            tone=k['bass'] if i<5 else k['treble'] if i>16 else k['bass']+(k['mid']-k['bass'])*(i-4)/7 if i<11 else k['mid']+(k['treble']-k['mid'])*(i-11)/6
            out.append(max(0,b+(k['gain']+tone)*DB) if b else 0)
        # A wall of guitars keeps every bar near the top. Each band is measured against its own last seconds,
        # so that the hits move the whole height.
        if self.floor is None:self.floor=[max(0,b-60) for b in out];self.roof=[max(b,60) for b in out]
        amount=max(0,min(.85,(k['impact']-35)/65*.75));shown=[]
        for i,b in enumerate(out):
            self.floor[i]+=(b-self.floor[i])*(1 if b<self.floor[i] else fade(1.6))
            self.roof[i]+=(b-self.roof[i])*(1 if b>self.roof[i] else fade(2.2))
            low,high=self.floor[i],self.roof[i];room=max(34,high-low)
            wide=min(255,high)*(.12+.88*max(0,min(1,1-(high-b)/room))**1.25)
            shown.append(int(max(0,min(255,b+(wide-b)*amount))))
        return shown
