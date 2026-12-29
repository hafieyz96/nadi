"""Hears the moments that people remember: a voice that holds a long scream or note, and an instrument that plays a solo.
The 24 levels only say how loud it is. This follows the voice in the middle of the stereo picture and the leading tone, see Spectrum.cs."""
from collections import deque
from statistics import median
import math

QUIET=48 # Clearness of the leading tone. Chords and drums alone stay below this most of the time.
HELD=.75 # Seconds. Words are shorter than this between two dips of the voice, a held one is longer.
def ramp(x,a,b):
    x=max(0.,min(1.,(x-a)/(b-a)));return x*x*(3-2*x)

class Moments:
    """cry: 0 to 1, how far a long scream has built up. solo: 0 to 1, how sure it is that an instrument leads.
    note: height of the leading tone, 0 to 1. bend: 0 to 1, how long that tone is held. cries and notes count, as in beat.py."""
    def __init__(self):self.cries=self.notes=0;self.reset()
    def reset(self):
        self.at=self.first=None;self.voice=deque(maxlen=5);self.past=deque() # (time, voice) of the last half minute, ten per second
        self.cry=self.solo=self.bend=self.clear=0.;self.note=.5;self.top=0.;self.since=None;self.dip=0.;self.ripe=False;self.home=None
        self.tones=deque(maxlen=3);self.tone=None;self.began=0.;self.free=0.;self.low=self.high=None;self.sung=None;self.heard=0.;self.steady=0.
    def range(self,now,loud):
        """The usual level of the middle without and with a voice, in decibels."""
        # A long scream must not become what is usual, or it would end by itself.
        if self.since is not None and HELD<now-self.since<25:return
        if not self.past or now-self.past[-1][0]>=.1:
            self.past.append((now,loud))
            while now-self.past[0][0]>30:self.past.popleft()
            if len(self.past)>=30:
                a=sorted(v for _,v in self.past);self.low=a[len(a)//5];self.high=a[len(a)*9//10]
    def hear(self,now,voice,tone,clear,words,empty):
        """One report. voice in tenths of a decibel, tone in tenths of a semitone.
        words: something is sung on stage now. empty: the lyrics say that nobody sings, or there are none."""
        if self.at is not None and not 0<now-self.at<.6:self.reset()
        step=.038 if self.at is None else now-self.at;self.at=now
        fade=lambda s:1-math.exp(-step/s)
        self.voice.append(voice/10);loud=median(self.voice);self.range(now,loud)
        # The leading tone: the middle of three reports, and nothing while it is not clear.
        self.clear+=(clear-self.clear)*fade(.7)
        if tone and clear>QUIET*.8:self.tones.append(tone/10)
        fresh=False
        if len(self.tones)==3 and clear>QUIET*.8:
            t=median(self.tones)
            # The octave is often heard wrong, the note is not. Take the octave that is nearest to where the tune has been.
            if self.home is not None:
                while t-self.home>8.5:t-=12
                while t-self.home<-8.5:t+=12
            if self.tone is None or abs(t-self.tone)>.75:
                # One report alone is a mistake of the ear, not a note.
                near=sum(abs((x-t+6)%12-6)<.5 for x in self.tones)>1
                if near:fresh=now-self.began>.09;self.began=now if fresh else self.began;self.tone=t
            else:self.tone+=(t-self.tone)*.5
            if self.tone is not None:
                self.home=self.tone if self.home is None else self.home+(self.tone-self.home)*fade(5)
                self.note=max(0.,min(1.,.5+(self.tone-self.home)/18))
        # Held: loud like a voice, and no dip since it began.
        wide=self.high-self.low if self.low is not None else 0
        sung=wide>5 and loud>self.low+.55*wide
        self.sung=loud>self.low+.45*wide if wide>5 else None # None when the music hides it
        if self.sung is not False:self.heard=now
        self.top=max(loud,self.top-step*3) if self.since is not None else loud
        if sung and loud>self.top-6:
            if self.since is None:self.since=now;self.top=loud
            self.dip=0.
        else:
            self.dip+=step
            if self.dip>.07:self.since=None
        # A clear tone that moves on is a melody, and no long note.
        if self.since is not None and fresh and clear>70:self.since=max(self.since,now-HELD*.6)
        long=now-self.since if self.since is not None else 0.
        want=ramp(long,HELD,HELD+1.5) if words and self.solo<.5 else 0.
        self.cry+=(want-self.cry)*(fade(.1) if want>self.cry else fade(.16))
        if want>.12 and not self.ripe:self.ripe=True;self.cries+=1
        elif self.ripe and self.cry<.05:self.ripe=False
        # Solo: nobody sings, and one tone stands out for longer than a moment.
        self.free=self.free+step if empty else 0.
        want=ramp(self.clear,QUIET,QUIET+14) if self.free>.8 else 0.
        self.solo+=(want-self.solo)*(fade(.5) if want>self.solo else fade(1.4 if empty else .25))
        if fresh and self.solo>.25:self.notes+=1
        hold=ramp(now-self.began,.35,1.5) if self.solo>.25 and clear>QUIET*.8 else 0.
        self.bend+=(hold-self.bend)*fade(.12)
    def fields(self):
        return [round(self.cry,2),self.cries,round(self.solo,2),round(self.note,3),self.notes,round(self.bend,2)]
