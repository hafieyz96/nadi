"""Choose how each line of the lyrics moves, and follow the melody, so that the motion suits the song."""
import math, re, zlib

# For each kind of style: moves for a calm, a normal and a strong line.
PLAY=dict(
    hard=(('focus','flow','float'),('flow','pulse','focus'),('pulse','flow','rise')),
    soft=(('focus','float','drift'),('flow','wave','rise'),('pulse','rise','flow')))
HARD=('pulse','shake','glitch','slam','stamp')
FAMILY=dict.fromkeys(HARD,'hard') # The others are soft.
# Words that ask for a move of their own, in English and Malay.
MEANING=[(move,re.compile(r'(?i)\b(?:'+words+r')\b')) for move,words in (
    ('drift','fall|falls|falling|fell|rain|tears|jatuh|gugur|hujan'),
    ('rise','fly|flying|rise|rising|sky|higher|terbang|langit'),
    ('wave','wave|waves|sea|ocean|river|laut|ombak|sungai'),
    ('float','dream|dreams|dreaming|sleep|mimpi|bermimpi|tidur'),
    ('pulse','run|running|jump|dance|dancing|lari|berlari|lompat|menari'),
    ('pulse','fire|burn|burning|crash|scream|fight|kill|api|bakar|terbakar|hancur|jerit'),
    ('focus','broken|insane|crazy|lost|gila|hilang'),
    ('pulse','stop|stand|march|berhenti|bangkit'),
    ('pulse','heartbeat|jantung'))]

# Words of sad and tender songs, and words that no such song is about, in English and Malay.
TENDER,FIERCE=(re.compile(r'(?i)\b(?:'+words+r')\b') for words in (
    'cry|cries|crying|cried|tears?|goodbye|goodnight|lonely|alone|miss you|missing you|sorry|sorrow|grief|memory|memories|without you|heartache|'
    r'rindu\w*|merindu\w*|sedih|tangis\w*|menangis|air ?mata|pergi|sepi|sunyi|luka|kecewa|derita|duka|pilu|sayu|kenangan|berpisah|perpisahan|merana|kasih\w*|cinta\w*|sayang',
    r"kill\w*|hate|fight\w*|scream\w*|burn\w*|blood|fire|war|hell|fuck\w*|shit|rage|destroy\w*|thunder\w*|guns?|crush\w*|perang|darah|benci|marah|bakar|hancur"))
def tenderness(lyrics,paces):
    """0 to 1: how much these words are those of a ballad. They are sung slowly, or speak of longing.
    Slow rock has guitars as full as metal, so the sound alone does not tell."""
    lines=[c.text for c in lyrics.cues if c.text];pace=sorted(p for p in paces if p)
    if len(lines)<8:return 0
    share=lambda words:sum(bool(words.search(l)) for l in lines)/len(lines)
    return max(0,min(1,max(0,min(1,(1.3-pace[len(pace)//2])/.4))+2*share(TENDER)-5*share(FIERCE)))

class Loudness:
    """Whether the music is louder or quieter now than usual in this song."""
    def __init__(self):self.reset()
    def reset(self):self.now=self.usual=self.heard=0.
    def hear(self,bands,step):
        level=sum(bands)/len(bands)/255 if bands else 0
        if level<=.01 or step<=0:return
        self.heard+=step
        if self.heard==step:self.now=self.usual=level
        self.now+=(level-self.now)*min(1,step/1.2)
        self.usual+=(level-self.usual)*min(1,step/min(40,max(2,self.heard)))
    def rank(self):
        """-1 quiet, 0 as usual, 1 loud."""
        if self.heard<8:return 0
        return 1 if self.now>self.usual*1.1 else -1 if self.now<self.usual*.85 else 0

class Switches:
    """Whether the words are animated and the visualizer is shown, as it suits this part of the song.
    Strong parts get both, quiet verses get calm. They change with a line or on a beat, never more than once in HOLD seconds."""
    HOLD=6
    def __init__(self):self.reset()
    def reset(self):
        self.animated=self.visual=True;self.now=self.usual=self.heard=0.;self.line=self.beat=None
        self.moved=self.shown=self.sung=-99.
    def hear(self,bands,step):
        level=sum(bands)/len(bands)/255 if bands else 0
        if level<=.01 or step<=0:return
        if not self.heard:self.now=self.usual=level
        self.heard+=step
        self.now+=(level-self.now)*min(1,step/2);self.usual+=(level-self.usual)*min(1,step/min(45,max(2,self.heard)))
    def decide(self,at,line,beat,own,chorus,singing,verse=False,pace=0):
        """at is the time now, line the number of the lyrics line, own the move of the style.
        verse: this song has a chorus, but this line is not in it. pace: -1 for a slow line, 1 for a fast one."""
        new=line!=self.line;hit=beat!=self.beat;self.line=line;self.beat=beat
        if singing:self.sung=at
        power=max(-1.2,min(1.2,(self.now/self.usual-1)*6)) if self.heard>=8 else 0
        # The lyrics know the chorus before it comes. The loudness only knows what was heard already.
        score=power+bool(chorus)-.3*verse+.25*pace+dict(hard=.2,soft=-.03)[FAMILY.get(own,'soft')]
        if singing and new and at-self.moved>=self.HOLD:
            want=score>(-.5 if self.animated else -.4)
            if want!=self.animated:self.animated=want;self.moved=at
        if (new or hit) and at-self.shown>=self.HOLD:
            # Between the words the stage belongs to the visualizer.
            want=at-self.sung>1.5 or (score>(-.34 if self.visual else -.15) if singing else self.visual)
            if want!=self.visual:self.visual=want;self.shown=at

# How much everything moves. The user picks one, or Auto goes through them with the song. STRENGTH is the impact of each.
LEVELS=('lowest','low','medium','hard','hardcore');STRENGTH=(.3,.32,.6,.9,1.3)
class Level:
    """The level that suits this part of the song, 1 to 4. In quiet lines Panel.level() goes below it, see Switches."""
    HOLD=4
    def __init__(self):self.reset()
    def reset(self):self.now=2;self.at=self.hot=-99.;self.drops=None
    def hear(self,heavy,loud,drops,now,known=True):
        """heavy is that of Panel.weight(), loud says that this part is a chorus or louder than usual.
        Before the song is known, see Panel.tuning(), nothing goes over the middle."""
        if self.drops not in (None,drops):self.hot=now+8 # The band just came in.
        self.drops=drops
        over=lambda edge,level:heavy>edge+(.02 if self.now<level else -.04)
        want=1+over(.42,2)+over(.66,3)
        if want==3 and over(.84,4) and (loud or now<self.hot):want=4
        if not known:want=min(want,2)
        if want!=self.now and (now-self.at>=self.HOLD or want==4 and now<self.hot):self.now=want;self.at=now

class Melody:
    """Where the tune is against its usual place, and how loud it is, both from -1 to 1.
    24 levels hold no real notes. The middle of the loud tones goes up and down with the tune, though."""
    def __init__(self):self.reset()
    def reset(self):
        self.tone=None;self.home=self.loud=self.normal=0.;self.range=2.;self.swing=.06;self.note=self.swell=0.
    def hear(self,bands,step):
        step=min(.2,max(0,step));fade=lambda seconds:1-math.exp(-step/seconds)
        weights=[max(0,b/255-.35)**2 for b in bands[4:]];total=sum(weights);note=swell=0.
        if total>.01:
            tone=sum(i*w for i,w in enumerate(weights))/total;loud=sum(bands)/len(bands)/255
            if self.tone is None:self.tone=self.home=tone;self.loud=self.normal=loud
            self.tone+=(tone-self.tone)*fade(.16);self.home+=(self.tone-self.home)*fade(4)
            self.range+=(abs(self.tone-self.home)-self.range)*fade(6)
            self.loud+=(loud-self.loud)*fade(.12);self.normal+=(self.loud-self.normal)*fade(4)
            self.swing+=(abs(self.loud-self.normal)-self.swing)*fade(6)
            note=(self.tone-self.home)/max(.6,2*self.range);swell=(self.loud-self.normal)/max(.03,2*self.swing)
        # It never jumps, also when the sound stops or starts.
        self.note+=(max(-1,min(1,note))-self.note)*fade(.13);self.swell+=(max(-1,min(1,swell))-self.swell)*fade(.13)

class Director:
    def __init__(self):
        self.lyrics=None;self.key=None;self.move='';self.known={};self.meant=-9;self.tender=0
    def paces(self,lyrics):
        """Words per second of each line."""
        out=[]
        for c in lyrics.cues:
            starts=[s for s,_,n in c.words if n]
            n=len(c.text.split());time=starts[-1]-starts[0] if len(starts)>1 else c.end-c.start
            out.append((max(1,len(starts)-1) if len(starts)>1 else n)/max(.4,time) if c.text else 0)
        return out
    def use(self,lyrics):
        if lyrics is not self.lyrics:
            self.lyrics=lyrics;self.key=None;self.move='';self.known={};self.meant=-9;self.pace=self.paces(lyrics)
            self.tender=tenderness(lyrics,self.pace)
    def speed(self,lyrics,i):
        """-1 when line i is slow for this song, 1 when it is fast."""
        self.use(lyrics);others=[p for p in self.pace if p]
        rank=sum(p<self.pace[i] for p in others)/max(1,len(others)-1)
        return 1 if rank>.75 else -1 if rank<.25 else 0
    def level(self,lyrics,i,loud):
        """0 calm, 1 normal, 2 strong."""
        c=lyrics.cues[i];speed=self.speed(lyrics,i)
        chorus=any(a<=c.start<b for a,b in lyrics.chorus)
        # A chorus often has long notes. That does not make it calm.
        score=1+chorus+loud+(0 if chorus and speed<0 else .5*speed)
        return 0 if score<.75 else 1 if score<1.75 else 2
    def choose(self,lyrics,i,own,loud=0,calm=False):
        """The move for line i. own is the move of the style. calm: nothing hits in this song. A line keeps its move until the next one."""
        self.use(lyrics)
        if self.key==(i,own):return self.move
        text=' '.join(re.findall(r'\w+',lyrics.cues[i].text.casefold()))
        level=min(1 if calm else 2,self.level(lyrics,i,loud));last=self.move;self.key=(i,own)
        # The same words move the same way when they come back.
        found=self.known.get((text,level,own))
        if not found or found==last:
            found=next((m for m,words in MEANING if words.search(text)),None) if abs(i-self.meant)>2 else None
            if found and (found==last or (calm or not level) and found in HARD):found=None
            if found:self.meant=i
            else:
                options=PLAY[FAMILY.get(own,'soft')][level]
                # The style's own move comes back most, so the style stays itself.
                if level==1 or own in options:options=(own,own,*(m for m in options if m!=own))
                n=zlib.crc32(text.encode())%len(options)
                found=next(m for m in options[n:]+options[:n] if m!=last)
            self.known[text,level,own]=found
        self.move=found
        return found
