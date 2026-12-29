"""Finds the song inside a video that is longer than it: a story before the music, a scene in the middle, credits at the end.

Lyrics are timed for the recording. A music video can start it a minute later and stop it half way. Every place where the song
can be now has a score. It rises when the voice is heard where the lyrics have words and rests where they have none, and it falls
when words should be sung and the video is silent. The song may also stand still for a while, which costs some score.
Nothing is shown before one place is clearly better than the others. See voice.py for what is heard; no sound is saved."""
from math import exp,sqrt
from voice import STEP,level,smooth,words

BEFORE,AFTER=2.,10. # Seconds that the song may start before and after the time that the lengths suggest.
BACK,AHEAD=60,20 # Slots that a level is compared with. AHEAD is also how much later Nadi thinks than it hears.
SPREAD=3. # Seconds. Most videos have all that is extra before the song.
FLOOR=-3.5 # The score of a song that starts anywhere else.
EXACT=2. # More for a video that has everything extra before the song, to the second.
RISE=3. # More for a song that starts where the sound does, at most.
DIP=6. # What it costs to stop the song in the middle, where the sound falls away, until it comes back.
FALL,HOLD=22,30 # So much below what this song usually has, of 255, for so many slots, is such a fall.
SILENT=45 # Mean of the 24 levels. A song is hardly ever below this.
SURE,CLEAR=3.2,1.5 # Lead over every other place to be shown at once, and after it has held for STEADY slots.
STEADY=40
MOVE,RESUME=12.,3. # Lead that another place needs to replace the one that is shown, and one behind a break.
KEEP,LONG=6.,90. # Lead that makes a result worth keeping for the next time, or seconds in which nothing better was found.
NEVER=-1e9

class Follower:
    def __init__(self,lyrics,extra):
        self.lyrics=lyrics;self.extra=extra;self.low=-round(BEFORE/STEP);n=self.size=round((extra+AFTER)/STEP)-self.low
        off=[(self.low+i)*STEP-extra for i in range(n)]
        self.run=[max(FLOOR,-(v/SPREAD)**2/2)+EXACT*exp(-(v/.6)**2/2) for v in off]
        self.stop=[NEVER]*n;self.since=[0]*n;self.was=[None]*n;self.left=[None]*n
        self.sums=[];self.counts=[];self.all=[];self.done=0;self.last=None;self.high=0.;self.wide=36.
        self.parts=[];self.chosen=0;self.same=0;self.best=None;self.lead=0.;self.halted=False;self.usual=0.;self.fell=0
        end=max((c.end for c in lyrics.cues if c.text),default=0);self.end=round(end/STEP)
        size=self.end+200;w=smooth(words(lyrics,size),1);self.sung=w;self.want=[.6*v for v in level(w,[1]*size,BACK,AHEAD)]
    def hear(self,pos,loud,every):
        """loud: see Voice.hear. every: mean of the 24 levels."""
        i=int(pos/STEP)
        if not 0<=i<36000:return
        while i>=len(self.sums):self.sums.append(0.);self.counts.append(0);self.all.append(0.)
        if self.last is not None and not -1<=i-self.last<=15:self.jump(i)
        self.last=i
        if i<self.done:return # Heard before
        self.sums[i]+=loud/10;self.counts[i]+=1;self.all[i]+=every
        while self.done<i-AHEAD-5:self.think(self.done);self.done+=1
    def jump(self,i):
        """The viewer went to another place in the video. What lies between was not heard."""
        if i<=self.done:return
        self.stop=[NEVER]*self.size;top=NEVER;who=None
        for k in range(self.size): # The song may have stood still there.
            if top-DIP>self.run[k]:self.run[k]=top-DIP;self.since[k]=i;self.was[k]=who
            if self.run[k]>top:top=self.run[k];who=k
        self.done=i
    def tidy(self,a,b):
        out=[];v=0.
        for i in range(a,b):
            if self.counts[i]:v=self.sums[i]/self.counts[i]
            out.append(v)
        return out
    def think(self,t):
        if not self.counts[t]:return
        a=t
        while a>0 and a>t-BACK-5 and any(self.counts[max(0,a-4):a]):a-=1 # A short hole is a slow report. A long one is a jump.
        while not self.counts[a]:a+=1
        raw=self.tidy(a,t+AHEAD+5);x=smooth(raw,1.5)[:t-a+AHEAD];near=x[max(0,t-a-BACK):]
        loud=raw[t-a];x=x[t-a]-sum(near)/len(near)
        self.high=max(self.high-.01,loud);self.wide+=(x*x-self.wide)*.003
        z=.3*max(-3.,min(2.5,x/sqrt(max(9.,self.wide))));quiet=.25 if loud<self.high-18 else 0.;every=self.all[t]/self.counts[t];silent=every<SILENT
        run,stop,since,was,left=self.run,self.stop,self.since,self.was,self.left;want,sung,n=self.want,self.sung,len(self.want)
        # Where the sound falls away the song may stand still, until the sound is back.
        if self.usual and every<self.usual-FALL:self.fell+=1
        else:
            if self.fell>=HOLD:
                for k in range(self.size):
                    if stop[k]>run[k]:run[k]=stop[k];since[k]=t;was[k]=left[k]
                self.stop=stop=[NEVER]*self.size
            self.fell=0;self.usual+=(every-self.usual)*(.01 if self.usual else 1)
        if self.fell>HOLD:stop=[NEVER,*stop[:-1]];left=[None,*left[:-1]]
        elif self.fell==HOLD:stop=[NEVER]*HOLD+[v-DIP for v in run[:-HOLD]];left=[None]*HOLD+list(range(self.size-HOLD))
        self.stop,self.left=stop,left
        for k in range(self.size):
            s=t-self.low-k
            if 0<=s<n:
                w=want[s];run[k]+=w*z-.15*w*w-quiet*sung[s]
                if silent and 3<s<self.end:run[k]-=.3
        k=t-self.low
        if t>=20 and k<self.size:
            mean=lambda a,b:sum(self.all[a:b])/max(1,sum(self.counts[a:b]))
            run[k]+=max(0.,min(RISE,(mean(t,t+15)-mean(t-20,t-1))/12))
        self.choose(t)
    def choose(self,t):
        run=self.run;k=max(range(self.size),key=run.__getitem__)
        rest=max(max(run[:max(0,k-7)],default=NEVER),max(run[k+8:],default=NEVER));self.lead=run[k]-rest
        self.halted=self.fell>=HOLD and max(self.stop)>run[k]
        self.same=self.same+1 if self.best is not None and abs(k-self.best)<=4 else 0;self.best=k
        s=t-self.low-k # Before the first word there is nothing to be sure of.
        if self.parts:
            now=self.parts[-1][1]
            if abs(k-now)<=7:
                # The same place, heard better.
                if k!=now and abs(k-self.first)<=7 and self.same>=STEADY and self.lead>CLEAR:self.parts[-1]=(self.parts[-1][0],k)
                return
            if run[k]-max(run[max(0,now-3):now+4])<(RESUME if self.since[k] and self.was[k] is not None and abs(self.was[k]-now)<=7 else MOVE) or self.same<10:return
        elif not (self.lead>SURE and self.same>=10 or self.lead>CLEAR and self.same>=STEADY) or s*STEP<self.lyrics.first()+2:return
        self.chosen=t;self.first=k # What is heard later moves this by a little at most, so that the lyrics do not wander.
        if self.since[k] and self.was[k] is not None:
            # The song stood still. Before that it was in another place.
            before=[p for p in self.parts if p[0]<self.since[k]-10]
            if not before or abs(before[-1][1]-self.was[k])>7:before=[(0,self.was[k])]
            self.parts=[*before,(self.since[k],k)]
        else:self.parts=[(0,k)]
    def shift(self,pos):
        """Seconds that the song runs behind the video at this position, or None while that is not clear."""
        found=None
        for start,k in self.parts:
            if found is None or pos>=start*STEP:found=(self.low+k)*STEP
        if found is None and self.best is not None and self.heard()>self.lyrics.first()+self.extra+30:
            found=(self.low+self.best)*STEP # Better a good guess than no lyrics at all.
        return found
    def heard(self):return self.done*STEP
    def result(self):
        """[[start of the part, shift],...] in milliseconds, or None when it is not sure enough to keep."""
        return [[round(a*STEP*1000),round((self.low+k)*STEP*1000)] for a,k in self.parts] if self.parts and (self.lead>KEEP and self.parts[-1][1]==self.best or (self.done-self.chosen)*STEP>LONG) else None
