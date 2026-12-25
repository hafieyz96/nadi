"""Which instruments play now, and what each of them does, from what Band.cs hears in the whole mix.
Drums are hits. The bass is what stays deep between the kicks. A guitar and a piano share their notes: the lines of a piano
are few and dull, those of a guitar are many, or bright. The mix is never taken apart for real, so this is a good guess."""
from collections import deque
from statistics import median
import math

FIELDS=19 # Numbers per report of Band.cs.
def near(x,a,b):return max(0.,min(1.,(x-a)/(b-a)))

class Player:
    """An instrument that comes and goes. It must be heard for a moment before it is there, and may rest between two notes."""
    def __init__(self,come,rest):self.come=come;self.rest=rest;self.reset()
    def reset(self):self.sure=0.;self.on=False
    def hear(self,yes,step):
        self.sure=min(1,self.sure+step/self.come) if yes else max(0,self.sure-step/self.rest)
        if self.sure>=1:self.on=True
        elif self.sure<=0:self.on=False
        return self.on

class Notes:
    """Follows the notes of one instrument. n counts them. One odd report is a mistake of the ear, not a note."""
    def __init__(self,low,high):self.low=low;self.high=high;self.n=0;self.reset()
    def reset(self):self.last=deque(maxlen=3);self.tone=None;self.at=-9.
    def hear(self,tone,now,struck=False):
        if self.low<=tone<=self.high:
            self.last.append(tone)
            t=median(self.last)
            if len(self.last)==3 and sum(abs(x-t)<.6 for x in self.last)>1 and (self.tone is None or abs(t-self.tone)>.75):
                self.tone=t;struck=True
        if struck and self.tone is not None and now-self.at>.09:self.n+=1;self.at=now

class Band:
    def __init__(self):
        self.kit=Player(.3,.8);self.bass=Player(.5,1.6);self.strings=Player(.4,1.4);self.low=Notes(24,55);self.high=Notes(40,77);self.hits=[0]*6;self.plucks=0;self.reset()
    def reset(self):
        for p in (self.kit,self.bass,self.strings,self.low,self.high):p.reset()
        self.at=None;self.piano=.5;self.keys=False;self.grit=0.;self.deep=deque(maxlen=26);self.loud=deque([0]*4,maxlen=4);self.picked=None;self.power=0.
    def hear(self,now,x):
        """One report: x as Band.cs writes it."""
        if self.at is not None and not 0<now-self.at<.6:self.reset()
        step=.038 if self.at is None else now-self.at;self.at=now
        kick,kp,snare,sp,hat,hp,deep,clear,tone,held,grit,gclear,gtone,plucks,pp,_,playing,bright,loud=x
        self.hits=[kick,round(kp/255,2),snare,round(sp/255,2),hat,round(hp/255,2)]
        self.kit.hear(playing>102,step)
        # The left hand of a piano is deep too, but it seldom goes below the A that a bass plays all the time.
        if deep>140 and tone:self.deep.append(tone/10)
        lowly=len(self.deep)>12 and median(self.deep)<41.5
        self.bass.hear(deep>188 or deep>152 and lowly and clear>120,step)
        self.loud.append(loud)
        self.low.hear(tone/10 if clear>110 else 0,now,loud-self.loud[0]>14)
        there=held>90 or held>45 and gclear>140
        self.strings.hear(there,step)
        if there:
            few=near(200,grit,grit+24)*near(240,bright,bright+80) # 1 for the lines of a piano
            self.piano+=(few-self.piano)*(1-math.exp(-step/2.5));self.grit+=(near(grit,195,240)-self.grit)*(1-math.exp(-step/.8))
        self.keys=self.piano>(.4 if self.keys else .6)
        struck=self.picked not in (None,plucks) and there;self.picked=plucks
        if struck:self.power=round(pp/255,2)
        self.high.hear(gtone/10 if gclear>75 else 0,now,struck)
    def fields(self):
        """Drums there, kick, snare and hi-hat with their strength | bass there, note, count | 0, 1 guitar or 2 piano, note, count, strength, how distorted."""
        return [int(self.kit.on),*self.hits,int(self.bass.on),round(self.low.tone or 0,1),self.low.n,
            (2 if self.keys else 1) if self.strings.on else 0,round(self.high.tone or 0,1),self.high.n,self.power,round(self.grit,2)]
