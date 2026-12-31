"""Compose a timed lyric into big positioned words. app.html animates them."""
import bisect, random, re, sys, unicodedata, zlib
from functools import lru_cache
from pathlib import Path
try:from PIL import ImageFont
except ImportError:ImageFont=None

# Styles.txt holds every look: one style per line, shared with app.html.
STYLES=[dict(pair.split('=',1) for pair in line.split('\t'))
        for line in (Path(__file__).parent/'Styles.txt').read_text(encoding='utf-8').splitlines() if line]
ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent.parent))/'web'
def letters(file):
    """Fonts that come with Nadi are in web/fonts. All others belong to Windows."""
    return str(ROOT/file) if file.startswith('fonts/') else file
def installed(file):
    try:ImageFont.truetype(letters(file),20);return True
    except (OSError,AttributeError):return False
def substitute(style,has=installed):
    """Some fonts come with Microsoft Office. A PC without them gets the fonts that every Windows has."""
    if not (has(style['file']) and has(style['thinfile'])):
        style.update(font='Segoe UI',file='segoeuib.ttf',weight='700',thin='Segoe UI Light',thinfile='segoeuil.ttf',thinweight='300')
    return style
for style_ in STYLES:substitute(style_)
WIDTH,HEIGHT,CENTER_X,CENTER_Y=592,214,360,186
LARGEST=120 # A short line does not fill the stage.
HEAVY=10 # Added to the row number of a word in bold letters. The others are thin.
MAX_WORDS=24
ALWAYS=-100
HOLD=1.2 # Seconds. Before a pause nobody knows how long a word was sung.
SHORT=.9 # The same, when nothing says that the word is held. Cinema shows one of a second or more as a held note.
# Ways for the words to arrive and move. Each style has its own; the user can choose one for all styles.
# Auto uses the first seven. The others come from the menu only.
MOVES=('flow','focus','pulse','rise','wave','float','drift','shake','hop','glitch','liquid','slam','stamp','swing','pop','zoom','step','type')

def part(a,b):return re.search(r'(?<![\w-])'+re.escape(a)+r'(?![\w-])',b)
def fitting(tags):
    """Styles that suit these music tags, best first."""
    scores=[]
    for i,style in enumerate(STYLES):
        score=0
        for tag,votes in tags.items():
            score+=votes*max(1 if g==tag else .4 if part(g,tag) else .25 if part(tag,g) else 0 for g in style['genre'].split(','))
        scores.append((score,i))
    scores=sorted((s for s in scores if s[0]),reverse=True)
    return [i for n,(score,i) in enumerate(scores[:6]) if n<3 or score>=scores[0][0]*.4]

# What a calm song looks like when its artist is known for something else.
GENTLE={'ballad':3,'singer-songwriter':3,'dream pop':3,'piano':2,'ambient':2,'soft':2,'ethereal':2,'acoustic':1}
def soft(i):return STYLES[i]['move']!='pulse' and not float(STYLES[i].get('punch',0))

class Styles:
    """A style that suits the music, and not the same one twice in a row."""
    def __init__(self):
        self.used=random.sample(range(len(STYLES)),len(STYLES)) # Longest unused first.
        self.key=None;self.style=self.used[-1];self.waiting=False;self.fit=[];self.calm=None
        self.fixed=False # True after the user picked a style from the menu. It holds for the song that is playing.
        self.since=None;self.mine=None # The song that the picked style belongs to.
    def pick(self,number):
        """Keep style 1 to the last for this song. 0 goes back to the style that suits the music."""
        self.fixed=0<number<=len(STYLES);self.mine=self.key
        if self.fixed:
            self.style=number-1;self.used.remove(self.style);self.used.append(self.style)
        self.waiting=not self.fixed
    def next(self):
        """Styles that fit the song first, then all others."""
        options=[i for i in self.fit if i!=self.style] or [i for i in self.used if i!=self.style]
        self.style=next(i for i in self.used if i in options)
        self.used.remove(self.style);self.used.append(self.style)
        self.fit=[i for i in self.fit if i!=self.style]
        self.waiting=self.fixed=False
    def suiting(self,tags,mood,calm,feel=None):
        fit=fitting(tags or {}) or (fitting(mood) if mood else [])
        # What the words are about comes first, but not in music that is made to hit hard.
        if feel and calm is not False and not (fit and float(STYLES[fit[0]].get('punch',0))):fit=[*dict.fromkeys(fitting(feel)+fit[:1])]
        return [i for i in dict.fromkeys(fit+fitting(GENTLE)) if soft(i)] if calm else fit
    def choose(self,d,tags=None,mood=None,now=None,calm=None,feel=()):
        """tags is None while the genre is being looked up. mood is None until enough was heard.
        feel is None while the lyrics are being looked up, else what they are about, see feeling.py.
        Whichever answers first decides, so a song changes its look only once.
        calm says how the song itself sounds, see Force. When the look does not suit that, it changes once more.
        When nothing answers in 12 seconds, another style comes anyway: no song looks like the one before."""
        if d and not d['ad'] and self.key!=d['video']:
            new=d['video']
            # After a reload the style belongs to the first song, also when other sound of the PC came before it.
            if self.mine is None:self.mine=None if re.fullmatch(r'pc\d+',new) else new
            elif new!=self.mine:self.fixed=False
            self.key=new;self.waiting=not self.fixed;self.fit=[];self.since=now;self.calm=None
        if d and not d['ad'] and not self.fixed:
            if self.waiting and (tags is not None or mood) and feel is not None:
                self.fit=self.suiting(tags,mood,calm,feel);self.calm=calm
                if self.fit:self.next()
            if now is not None:
                if self.since is None:self.since=now
                if self.waiting and now-self.since>12:self.next()
            if calm is not None and calm!=self.calm and not self.waiting:
                self.calm=calm
                if calm!=soft(self.style):
                    self.fit=self.suiting(tags,mood,calm,feel)
                    if self.fit and self.style not in self.fit:self.next()
        return self.style

@lru_cache(maxsize=2*len(STYLES))
def face(style,bold=True):
    try:return ImageFont.truetype(letters(STYLES[style]['file' if bold else 'thinfile']),100)
    except (OSError,AttributeError):return None

def measure(style,word,bold=True):
    font=face(style,bold)
    wide=sum(unicodedata.east_asian_width(c) in 'WF' for c in word)
    latin=''.join(c for c in word if unicodedata.east_asian_width(c) not in 'WF')
    return max(.25,wide+(font.getlength(latin)/100 if font else len(latin)*.6))

# Small words, in English and Malay. They stay thin, so the others stand out.
SMALL=set("""a an the and or but so if of to in on at by for from with as is are was were be been am do does did have has had will would can could
i i'm i'll i'd you your you're we we're our they their he his she her it it's its me my us them this that there's 'cause cause just than then
yang dan di ke dari itu ini aku saya kau kamu awak dia kita kami mereka ku mu nya pada untuk dengan akan telah sudah dah lah pun atau tapi jika kalau bila agar supaya ada""".split())
def stressed(words):
    """Which words are in bold letters: about a third of the line, the ones that carry it."""
    plain=[re.sub(r"^\W+|\W+$",'',w.casefold().replace('\u2019',"'")) for w in words]
    if len(words)==1:return set() if plain[0] in SMALL else {0}
    found=sorted((i for i,w in enumerate(plain) if w and w not in SMALL),key=lambda i:(-len(plain[i]),i))
    return set(found[:max(1,round(len(words)*.36))])

def tokens(text):
    """(left,right) of each word. Long unspaced text such as Japanese is cut into short runs."""
    spans=[]
    for m in re.finditer(r'\S+',text):
        a,b=m.span()
        wide=any(unicodedata.east_asian_width(c) in 'WF' for c in m.group())
        step=5 if wide and b-a>7 else b-a
        spans+=[(i,min(b,i+step)) for i in range(a,b,step)]
    while len(spans)>MAX_WORDS:
        spans=[(spans[i][0],spans[min(i+1,len(spans)-1)][1]) for i in range(0,len(spans),2)]
    return spans

def split(widths,space,rows):
    """Break words into rows with the smallest possible longest row."""
    n=len(widths)
    span=lambda i,j:sum(widths[i:j])+space*(j-i-1)
    best={(0,0):(0,())}
    for r in range(1,rows+1):
        for j in range(r,n+1):
            best[r,j]=min((max(best[r-1,i][0],span(i,j)),best[r-1,i][1]+((i,j),))
                          for i in range(r-1,j) if (r-1,i) in best)
    return best[rows,n][1]

@lru_cache(maxsize=256)
def arrange(style,text):
    """((word,left,right,x,y,points,row),...) in the middle of the stage."""
    look=STYLES[style];upper,leading,space=look['upper']=='1',float(look['lead']),float(look['space'])
    spans=tokens(text)
    if not spans:return ()
    words=[text[a:b].upper() if upper else text[a:b] for a,b in spans]
    bold=stressed(words)
    widths=[measure(style,w,i in bold) for i,w in enumerate(words)]
    options=[]
    for rows in range(1,min(4,len(words))+1):
        lines=split(widths,space,rows)
        length=[sum(widths[i:j])+space*(j-i-1) for i,j in lines]
        size=[min(LARGEST,WIDTH/l) for l in length]
        # Short rows are larger, but the line still reads as one block.
        size=[min(s,min(size)*1.4) for s in size]
        fit=min(1,HEIGHT/(sum(size)*leading))
        size=[s*fit for s in size]
        options.append((sum(l*s*s for l,s in zip(length,size)),lines,length,size))
    # As few rows as possible, unless more of them fill the stage clearly better.
    top=max(o[0] for o in options)
    _,lines,length,size=next(o for o in options if o[0]>=top*.8)
    result=[]
    y=CENTER_Y-sum(size)*leading/2
    for row,((i,j),l,s) in enumerate(zip(lines,length,size)):
        x=CENTER_X-l*s/2
        for k in range(i,j):
            result.append((words[k],*spans[k],round(x+widths[k]*s/2,1),round(y+s*leading/2,1),max(8,int(s*.75)),row+HEAVY*(k in bold)))
            x+=(widths[k]+space)*s
        y+=s*leading
    return tuple(result)

@lru_cache(maxsize=64)
def headline(style,title,artist):
    """The title of the song, and below it the artist in smaller letters."""
    layout=arrange(style,title)
    if not layout or not artist or len(layout)>=MAX_WORDS:return layout
    lead=float(STYLES[style]['lead'])
    artist=artist[:60].upper() if STYLES[style]['upper']=='1' else artist[:60]
    half=lambda w:w[5]/.75*lead/2
    top,bottom=min(w[4]-half(w) for w in layout),max(w[4]+half(w) for w in layout)
    small=max(20,min(44,min(w[5] for w in layout)/.75*.42))
    small=min(small,WIDTH*.9/measure(style,artist,False))
    gap=8;line=small*max(1,lead)
    fit=min(1,(HEIGHT-gap-line)/(bottom-top))
    start=CENTER_Y-((bottom-top)*fit+gap+line)/2
    words=[(w,a,b,round(CENTER_X+(x-CENTER_X)*fit,1),round(start+(y-top)*fit,1),max(8,int(points*fit)),row)
           for w,a,b,x,y,points,row in layout]
    return (*words,(artist,0,0,CENTER_X,round(start+(bottom-top)*fit+gap+line/2,1),max(8,int(small*.75)),layout[-1][6]%HEAVY+1))

def lasts(cue):
    """How long a line without word timing is sung."""
    return min((cue.end-cue.start)*(.8 if cue.pace==1 else .9),cue.pace*(1+.15*len(cue.text)))

def starts(cue,layout):
    """When each word appears. Without word timing, spread them over the first part of the line."""
    if cue.words:
        found=[]
        for _,a,b,*_ in layout:
            hits=[s for s,left,n in cue.words if n>0 and left<b and left+n>a]
            found.append(max(min(hits,default=cue.start),found[-1] if found else cue.start))
        return found
    # Long words take longer. In 763 lines with known word times this came within half a second of the voice on average.
    size=[b-a+1 for _,a,b,*_ in layout];rate=lasts(cue)/sum(size)
    return [cue.start+sum(size[:i])*rate for i in range(len(size))]

def singing(cue,times):
    """(start,end) of the singing of each word."""
    out=[(a,min(b,a+(HOLD if cue.words else SHORT))) for a,b in zip(times,times[1:])]
    a,b=times[-1],cue.end
    # catalog.py clears a line .4 seconds after its last word.
    held=cue.words and cue.ends and b-a>=1.4
    return [*out,(a,min(b-.4,a+4) if held else min(b,a+SHORT))]

LEAD=.1 # Seconds. Words start to arrive this much before they are sung, so they land with the voice.
GROUP=dict(one=(1,.3),two=(2,.55),few=(4,1.1)) # Words shown together, and for how long at least.
def phrase(style,cue,pos,calm=False):
    """(layout, word times, end, when each word is sung) of what is on stage now. Lines take turns between the style's ways to arrive."""
    text=cue.text
    way=STYLES[style]['flow'].split(',')
    way=way[zlib.crc32(('%.2f'%cue.start+text).encode())%len(way)]
    if calm:way='all' # With reduced animation the whole line fades in, and only the colour runs.
    whole=arrange(style,text)
    times=starts(cue,whole) if whole else []
    sung=singing(cue,times) if whole else []
    if way=='all':return whole,[times[0]]*len(times),cue.end,sung
    if way in GROUP and len(whole)>GROUP[way][0]:
        size,least=GROUP[way]
        first=[0]
        for i in range(1,len(whole)):
            if i-first[-1]>=size and times[i]-times[first[-1]]>=least:first.append(i)
        # A last word that would only flash by stays with the others.
        if len(first)>1 and cue.end-times[first[-1]]<least:first.pop()
        n=max(0,sum(times[i]<=pos for i in first)-1)
        a,b=first[n],first[n+1] if n+1<len(first) else len(whole)
        part=arrange(style,text[whole[a][1]:whole[b-1][2]])
        if len(part)==b-a:return part,times[a:b],times[b] if b<len(whole) else cue.end,sung[a:b]
    return whole,times,cue.end,sung

def pack(style,row,lyrics,pos,rate,caption,label='',leave=None,enter=0,calm=False,artist=''):
    """Fields for app.html: name, clock, rate, end, caption, variant, count, then eight per word."""
    mode,text,end,times,sung=row[10],row[3],1e6,None,None
    if lyrics.cues and mode in ('WORD','LINE'):
        cue=lyrics.cues[max(0,bisect.bisect_right(lyrics.times,pos+LEAD)-1)]
        text=cue.text
        layout,times,end,sung=phrase(style,cue,pos+LEAD,calm)
        times=[t-LEAD for t in times];end-=LEAD
        text+=str(times[0]) if times else ''
    else:
        layout=() if text.startswith('·') else headline(style,text,artist)
        # A title enters word by word, then stays. A long one does not take longer.
        step=min(.25,1.5/max(1,len(layout)))
        times=[round(enter+i*step,3) if mode in ('VIDEO','BREAK') and rate else ALWAYS for i in range(len(layout))]
    if leave is not None and layout:end=pos+leave*rate
    name=STYLES[style]['name']+('  ·  '+label if label else '')
    head=[style+1,name,round(pos,3),rate,round(end,3),caption,zlib.crc32(text.encode())%5,len(layout)]
    for (word,_,_,x,y,points,line),start,(a,b) in zip(layout,times,sung or [(ALWAYS,ALWAYS)]*len(layout)):
        head+=[word,x,y,points,round(start,3),line,round(a,3),round(b,3)]
    return head
