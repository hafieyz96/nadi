"""Finds how far the lyrics are from the voice. It compares when words should be heard with when something in the middle
of the stereo picture is loud between 400 Hz and 3 kHz: singers are nearly always there, and wide guitars are not.
One number per tenth of a second is kept while the song plays. No sound is saved."""
import threading
from math import exp,sqrt,sumprod

STEP=.1 # Seconds per slot.
REACH=6 # Seconds. Lyrics that are further away are another version of the song.
LATE=.15 # The voice is loudest a little after a word starts.
ENOUGH,FAR=45,75 # Seconds that must be heard before the lyrics are moved, and before they are moved by more than three seconds.
SURE=.2,.1,3.8 # See find(). Lyrics of another song and songs without a voice stay below this.
LEAST=500 # Milliseconds. Smaller differences are left alone: answers vary by about 0.3 seconds, and the lyrics must not wander.

def smooth(x,s):
    side=int(3*s+.5);k=[exp(-.5*(i/s)**2) for i in range(-side,side+1)];t=sum(k);k=[v/t for v in k]
    x=[x[0]]*side+list(x)+[x[-1]]*side
    return [sumprod(k,x[i:i+len(k)]) for i in range(len(x)-len(k)+1)]
def level(x,heard,wide=60,ahead=None):
    """x without its slow changes, so that a loud chorus does not count as one long voice. 0 where nothing was heard."""
    a,n=[0.],[0]
    for v,h in zip(x,heard):a.append(a[-1]+v*h);n.append(n[-1]+h)
    end=len(x);out=[]
    for i,(v,h) in enumerate(zip(x,heard)):
        lo,hi=max(0,i-wide),min(end,i+(wide if ahead is None else ahead))
        out.append(v-(a[hi]-a[lo])/(n[hi]-n[lo]) if h else 0.)
    return out
def words(lyrics,slots):
    """1 where these lyrics have a word."""
    out=[0.]*slots
    for c in lyrics.cues:
        if not c.text:continue
        at=[w[0] for w in c.words]
        spans=[(a,min(b,a+.9)) for a,b in zip(at,at[1:]+[min(c.end,at[-1]+.8)])] if at else [(c.start,min(c.end,c.start+.35+.075*len(c.text)))]
        for a,b in spans:
            for i in range(max(0,int(a/STEP)),min(slots,int(b/STEP)+1)):out[i]=1.
    return out

class Voice:
    def __init__(self):self.reset()
    def reset(self):self.sums=[];self.counts=[];self.new=0;self.last=None;self.run=[];self.job=None;self.answer=None
    def hear(self,pos,loud):
        """loud: level in the middle at this position of the song, in tenths of a decibel."""
        i=int(pos/STEP)
        if not 0<=i<36000:return
        if i>=len(self.sums):more=i+1-len(self.sums);self.sums+=[0.]*more;self.counts+=[0]*more
        if self.last!=i:
            # Heard again after a jump back: the newest counts.
            if self.counts[i]:self.sums[i]=0.;self.counts[i]=0
            else:self.new+=1
            self.last=i
        self.sums[i]+=loud/10;self.counts[i]+=1
    def seconds(self):return sum(map(bool,self.counts))*STEP
    def find(self,lyrics,reach=REACH):
        """(seconds the voice comes after the lyrics, how sure: r, lead over the next best, height in deviations), or None."""
        n=len(self.sums);heard=[int(bool(c)) for c in self.counts]
        if sum(heard)<100:return None
        x=[];before=0.
        for s,c in zip(self.sums,self.counts):
            if c:before=s/c
            x.append(before)
        x=level(smooth(x,1.5),heard);total=sum(heard)
        wide=sqrt(sumprod(x,x)/total) or 1
        x=[max(-3*wide,min(2.5*wide,v)) for v in x]
        mean=sum(x)/total;x=[v-mean if h else 0. for v,h in zip(x,heard)];size=sqrt(sumprod(x,x)) or 1
        far=int(reach/STEP);room=far+80
        w=level(smooth([0.]*room+words(lyrics,n+far)+[0.]*80,1),[1]*(n+2*far+160))
        mask=[float(h) for h in heard];found=[]
        for lag in range(-far,far+1):
            b=w[room-lag:room-lag+n];m=sumprod(b,mask);square=sumprod([v*v for v in b],mask)-m*m/total
            found.append(sumprod(x,b)/size/sqrt(square)-.01*abs(lag)*STEP if square>1 else 0.)
        i=max(range(len(found)),key=found.__getitem__)
        rest=found[:max(0,i-7)]+found[i+8:];mean=sum(rest)/len(rest);wide=sqrt(sum((v-mean)**2 for v in rest)/len(rest)) or 1
        return (i-far)*STEP,found[i],found[i]-max(rest),(found[i]-mean)/wide

    def judge(self,found,reach=REACH):
        """The shift of the lyrics in milliseconds, once three answers in a row are sure and the same. Else None."""
        if not found:return None
        lag,*sure=found;heard=self.seconds()
        if heard<(ENOUGH if abs(lag)<=3 else FAR) or abs(lag)>reach-.15 or any(a<b for a,b in zip(sure,SURE)):self.run=[];return None
        self.run=[v for v in self.run if abs(v-lag)<.16][-2:]+[lag]
        if len(self.run)<3:return None
        return round((sorted(self.run)[1]-LATE)*10)*100
    def check(self,lyrics,wait=False):
        """Call this often. It thinks beside the display after every five new seconds, and returns what judge() says."""
        if self.job and self.answer is not None:
            mine,found=self.answer;self.job=self.answer=None
            if mine is lyrics:return self.judge(found,self.reach(lyrics))
            self.run=[]
        if not self.job and self.new*STEP>=5 and self.seconds()>=35:
            self.new=0;copy=Voice();copy.sums,copy.counts=self.sums[:],self.counts[:]
            job=self.job=threading.Thread(target=lambda:self.done(job,lyrics,copy),daemon=True)
            job.start()
            if wait:job.join()
        return None
    def reach(self,lyrics):return max(REACH,lyrics.near+2) # Lyrics made for a longer or shorter version
    def done(self,job,lyrics,copy):
        try:found=copy.find(lyrics,self.reach(lyrics))
        except (ValueError,ArithmeticError,IndexError):found=None
        if self.job is job:self.answer=lyrics,found # Unless another song has started.
