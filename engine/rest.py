"""What Nadi does while nothing plays, or a pause lasts: tells a pause from an end, and now and then remembers a line of a song that was played."""
import random,re
from string import capwords

AFTER=90 # Seconds without a song before the first line comes, then one every EVERY seconds.
EVERY=75
UNTIL=600 # After ten minutes the stage gets dark, and stays empty.
AWAY=5 # Seconds of a pause after which the words leave, and the stage becomes a screen saver.
FIRST,OFTEN=14,40 # There the first line comes after FIRST seconds, then one every OFTEN.
CLOSING=3 # Seconds in which the title of the song that ended is offered to the page.
STEM=re.compile(r'\s*\[\d{1,6}s\].*$')

def line(text):
    """A line that can stand alone: a few words, and no credits or sound effects."""
    words=text.split()
    return 3<=len(words)<=9 and 12<=len(text)<=52 and not re.search(r'[\[\](){}:：*/\\@#|♪]|https?|www\.',text) and len({w.casefold() for w in words})>2

class Rest:
    def __init__(self,folders,load,names):
        self.folders=folders;self.load=load;self.names=names # names: file name without its end -> (artist, song)
        self.state='';self.since=0;self.halt=None;self.away=False;self.ran=-99;self.title=('','');self.closing=False
        self.next=0;self.quote=None;self.count=0;self.told=[]
    def pick(self):
        """(line, song, artist) from a lyric file on this PC, or None. Lines of the chorus first."""
        files=[p for folder in self.folders if folder.is_dir() for p in folder.iterdir() if p.suffix.lower() in ('.lrc','.srt','.vtt')]
        fresh=[p for p in files if p.name not in self.told] or files
        random.shuffle(fresh)
        for p in fresh[:12]:
            try:lyrics=self.load(p)
            except (OSError,ValueError):continue
            lines=[c for c in lyrics.cues if line(c.text)]
            best=[c for c in lines if any(a<=c.start<b for a,b in lyrics.chorus)] or lines
            artist,track=self.names(STEM.sub('',p.stem))
            if best and track:
                self.told=[*self.told,p.name][-max(1,min(40,len(files)-1)):]
                artist=re.sub(r'(?i)\s+-\s+topic$','',lyrics.artist or capwords(artist))
                if track.casefold().startswith(artist.casefold()+' '):track=track[len(artist):].strip(' -')
                return random.choice(best).text,capwords(track),artist
        return None
    def hear(self,d,left,sounding,title,now,silent=False):
        """Call for every frame. left: seconds of the song that are left, or None when nobody knows its length.
        silent: a player says that it plays, but nothing was heard for some seconds.
        Returns '' while something plays, 'pause', or 'end' when the stage is empty: the song is over, its player is gone,
        or, with away set, a pause or a silence lasts."""
        running=sounding or bool(d and d['running'])
        paused=not running and bool(d) and (left is None or left>1.5)
        self.halt=(now if self.halt is None else self.halt) if paused else None
        self.away=running and silent or paused and now-self.halt>=AWAY
        state='end' if self.away else '' if running else 'pause' if paused else 'end'
        if d and d['running']:self.ran=now;self.title=title
        if state!=self.state:
            # Only a song that has just ended says goodbye with its title.
            self.closing=state=='end' and not self.away and now-self.ran<5 and bool(self.title[1])
            self.state=state;self.since=now;self.quote=None;self.next=now+(FIRST-AWAY if self.away else AFTER)
        if now-self.since>CLOSING:self.closing=False
        if state=='end' and now>=self.next and now-self.since<UNTIL-15:
            self.next=now+(OFTEN if self.away else EVERY);found=self.pick()
            if found:self.count+=1;self.quote=[self.count,*found]
        return state
