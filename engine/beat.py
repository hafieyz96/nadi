"""Find beats in the 24 levels with spectral flux: how much louder all bands got since the last report."""
from collections import deque
from statistics import median

GAP=.15 # Seconds. Two hits closer than this look like one.
USUAL,LEAST=1.5,.004
class Beat:
    """n counts the beats, so a display that skips a frame still sees that there was a new one."""
    def __init__(self):
        self.n=0;self.strength=0.
        self.levels=None;self.source='';self.at=self.hit=-9.
        self.past=deque() # (time, rise) of the last second.
    def hear(self,bands,source,now):
        if bands is self.levels:return # The same report again.
        # After silence, a pause or a change of sound source there is nothing to compare with.
        fresh=self.levels and source==self.source and now-self.at<.5
        before,self.levels,self.source,self.at=self.levels,bands if any(bands) else None,source,now
        if not fresh or not self.levels:return
        rise=sum(max(0,b-a) for a,b in zip(before,bands))/255/len(bands)
        while self.past and now-self.past[0][0]>1:self.past.popleft()
        usual=[r for _,r in self.past]
        self.past.append((now,rise))
        # A beat rises above what is usual right now, so a wall of guitars does not hide it.
        if len(usual)<4 or rise<=median(usual)*USUAL+LEAST or now-self.hit<GAP:return
        self.n+=1;self.hit=now
        self.strength=round(.35+.65*rise/max(rise,*usual),2)
