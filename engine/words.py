"""Finds the place in the lyrics from the words that are sung.

A small model for speech, Whisper, runs on this PC. It is not asked to write down what it hears, which goes wrong with music.
It gets every line of the lyrics and says how much better the line fits these seconds of sound than it fits silence.
The right line stands far above the others, so a few seconds of singing tell where the song is, whatever the video shows
before it. The sound stays in memory for some seconds. It is not saved and not sent.
The browser has no such model. There voice.py and follow.py do it alone."""
import base64,json,os,re,sys,threading,time
from collections import deque
from pathlib import Path

FOLDER=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent.parent/'build'))/'ear'
RATE=16000
LOOK=6. # Seconds of sound that are compared with the lyrics at once
HOP=1.5 # Seconds between two looks while the place is not known, and
CALM=9. # after it is known.
PACE=2.5 # Seconds between two searches for the times of the words
KEEP=24. # Seconds of sound that are kept
LONGEST=22 # Tokens of a line that count
STEP=.25 # Seconds between two places that are tried
FAR=45. # Seconds that lyrics may be off
STRONG=8. # Evidence for a line that is surely sung, in natural logarithms. Other lines stay below 5 most of the time.
MOST=14.
SURE=11. # Lead over all other places
NEAR=2.5 # Seconds. Places closer than this are the same one, and are told apart by the beginning of the line.
ASKED=4. # The same, when the user asks for it with the Sync button and a line is surely heard
PATIENT=25. # Seconds that such a search may take
SMALL=.6 # Lyrics that are off by less stay as they are. voice.py does the rest.
TONGUES='en ms id es pt fr de it tl ja ko zh hi ta ar th ru tr vi nl sv pl'.split()

class Tokens:
    """Text to the numbers that the model knows."""
    def __init__(self,path):
        self.rank={}
        for line in path.read_text(encoding='ascii').splitlines():
            word,_,n=line.partition(' ')
            if n:self.rank[base64.b64decode(word)]=int(n)
        self.known={}
    def piece(self,data):
        if data in self.known:return self.known[data]
        parts=[data[i:i+1] for i in range(len(data))]
        while len(parts)>1:
            n,i=min((self.rank.get(parts[i]+parts[i+1],1<<30),i) for i in range(len(parts)-1))
            if n==1<<30:break
            parts[i:i+2]=[parts[i]+parts[i+1]]
        self.known[data]=[self.rank[p] for p in parts if p in self.rank];return self.known[data]
    def of(self,text):
        found=re.findall(r"'(?:s|t|re|ve|m|ll|d)| ?[^\W\d_]+| ?\d+| ?(?:[^\w\s]|_)+",' '+text.strip())
        return [n for w in found for n in self.piece(w.encode())]

class Model:
    def __init__(self,folder=None,threads=2):
        import numpy as np,onnxruntime as ort
        folder=folder or FOLDER
        self.np=np;options=ort.SessionOptions();options.intra_op_num_threads=threads;options.inter_op_num_threads=1;options.log_severity_level=3
        options.enable_cpu_mem_arena=False
        load=lambda name:ort.InferenceSession(str(folder/name),options,providers=['CPUExecutionProvider'])
        self.hear_=load('hear.onnx');self.words_=load('words.onnx');self.tokens=Tokens(folder/'tokens.txt')
        meta=self.hear_.get_modelmeta().custom_metadata_map
        self.tongue=dict(zip(meta['all_language_codes'].split(','),map(int,meta['all_language_tokens'].split(','))))
        self.head=lambda tongue:[int(meta['sot']),self.tongue[tongue],int(meta['transcribe']),int(meta['no_timestamps'])]
        # The scale that Whisper was trained with: 80 triangles, straight up to 1000 Hz and logarithmic above.
        up=lambda f:np.where(f<1000,f*3/200,15+np.log(np.maximum(f,1)/1000)*27/np.log(6.4));down=lambda m:np.where(m<15,m*200/3,1000*np.exp(np.log(6.4)/27*(m-15)))
        edge=down(np.linspace(up(np.array(0.)),up(np.array(8000.)),82));f=np.linspace(0,8000,201)
        rise=(f[None]-edge[:-2,None])/(edge[1:-1]-edge[:-2])[:,None];fall=(edge[2:,None]-f[None])/(edge[2:]-edge[1:-1])[:,None]
        self.mel=np.maximum(0,np.minimum(rise,fall))*(2/(edge[2:]-edge[:-2]))[:,None];self.window=np.hanning(401)[:-1]
    def hear(self,sound):
        """What the model makes of some seconds of sound: two tables that score() needs."""
        np=self.np;x=np.concatenate([np.asarray(sound,np.float64),np.zeros(RATE)]);x=np.pad(x,200,mode='reflect')
        n=(len(x)-400)//160;frames=x[np.arange(n)[:,None]*160+np.arange(400)]*self.window
        power=np.abs(np.fft.rfft(frames,axis=1))**2;m=np.log10(np.maximum(self.mel@power.T,1e-10));m=(np.maximum(m,m.max()-8)+4)/4
        return self.hear_.run(None,{'mel':m[None].astype(np.float32)})
    def score(self,heard,texts,tongues):
        """How likely each text (numbers of tokens) is with this sound. tongues: one language, or one for each text."""
        np=self.np;out=[]
        if isinstance(tongues,str):tongues=[tongues]*len(texts)
        for at in range(0,len(texts),16):
            some=texts[at:at+16];rows=[self.head(t)+x for t,x in zip(tongues[at:at+16],some)];n=max(map(len,rows));a=len(rows)
            said=np.full((a,n),50257,np.int64);next_=np.full((a,n),50257,np.int64)
            for i,r in enumerate(rows):said[i,:len(r)]=r;next_[i,:len(r)-1]=r[1:]
            room=np.zeros((6,a,n,512),np.float32);k,v=(np.repeat(x,a,axis=1) for x in heard)
            s=self.words_.run(['score'],dict(tokens=said,targets=next_,in_n_layer_self_k_cache=room,in_n_layer_self_v_cache=room,n_layer_cross_k=k,n_layer_cross_v=v,offset=np.zeros(1,np.int64)))[0]
            out+=[float(s[i,3:len(r)-1].sum()) for i,r in enumerate(rows)]
        return out

    def align(self,sound,words,tongue):
        """(start,trust) of every word in this sound, in seconds, from where the model looks when it reads them. Trust: 0 to 1."""
        np=self.np;heard=self.hear(sound);head=self.head(tongue);tokens=[];of=[]
        for i,w in enumerate(words):
            t=self.tokens.of(w);tokens+=t;of+=[i]*len(t)
        if not tokens:return []
        row=head+tokens+[50257];n=len(row);room=np.zeros((6,1,n,512),np.float32)
        look=self.words_.run(['look'],dict(tokens=np.array([row],np.int64),targets=np.zeros((1,n),np.int64),in_n_layer_self_k_cache=room,in_n_layer_self_v_cache=room,
            n_layer_cross_k=heard[0],n_layer_cross_v=heard[1],offset=np.zeros(1,np.int64)))[0][0]
        frames=min(look.shape[2],int(len(sound)/RATE*50));look=look[:,len(head)-1:-1,:frames];sight=look.mean(0) # What the model looks at to say the next token
        wide=np.pad(look,((0,0),(0,0),(3,3)),mode='edge');look=np.median(np.lib.stride_tricks.sliding_window_view(wide,7,axis=2),axis=3)
        look=((look-look.mean(1,keepdims=True))/(look.std(1,keepdims=True)+1e-9)).mean(0)
        # The best way through the table: from token to token, and always forward in time.
        a,b=look.shape;best=np.full((a+1,b+1),-np.inf);best[0]=0;way=np.zeros((a+1,b+1),np.int8)
        for i in range(1,a+1): # Row by row. stay: this token goes on for another moment.
            here,above,row_=best[i],best[i-1],look[i-1]
            for j in range(1,b+1):
                new,stay=above[j-1],here[j-1]
                if stay>new:here[j]=stay+row_[j-1];way[i,j]=1
                else:here[j]=new+row_[j-1]
        i,j=a,int(np.argmax(best[a,1:]))+1;first=[0]*a;last=[0]*a
        while i>0 and j>0:
            if not last[i-1]:last[i-1]=j
            first[i-1]=j-1
            if not way[i,j]:i-=1
            j-=1
        out=[]
        for w in range(len(words)):
            mine=[i for i,o in enumerate(of) if o==w]
            if not mine:out.append((None,0.));continue
            i=mine[0];f,l=first[i],last[i];some=np.convolve(sight[i,f:l],np.ones(3)/3,'same') if l-f>8 else sight[i,f:l]
            # A pause before a word is not a part of it.
            if l-f>8:f+=int(np.argmax(some>=.3*some.max()))
            out.append((f/50,float(np.mean([sight[k,max(0,(f if k==i else first[k])-5):last[k]+6].sum() for k in mine]))))
        return out

def places(looks,cues,low,high,np,hint=None,near=None):
    """(place, lead over all others) of the song in the video: its seconds behind the video. looks: [(start,{text: evidence})]."""
    from kinetic import lasts
    tried=np.arange(low,high+STEP,STEP);total=np.zeros(len(tried));by={}
    for c in cues:by.setdefault(c.text,[]).append((c.start,max(1.,lasts(c))))
    for start,found in looks:
        for text,e in found.items():
            seen=np.zeros(len(tried))
            for s,long in by.get(text,()):
                a=np.maximum(start,s+tried);b=np.minimum(start+LOOK,s+long+tried);seen=np.maximum(seen,np.clip((b-a)/min(long,LOOK),0,1))
            # A line that is whole in this sound should be heard, and one that is not in it should not. Half a line says little.
            total+=np.clip((seen-.55)/.35,0,1)*max(-3.,min(MOST,e))-np.clip((.4-seen)/.3,0,1)*max(0.,min(MOST,e)-4.5)
    if hint is not None:total+=3*(np.abs(tried-hint)<1.5)
    # A chorus fits in many places. The one that is not far off is the likely one.
    if near is not None:total-=np.minimum(5,.1*np.abs(tried-near))
    top=total.max();here=np.flatnonzero(total>=top-.5);k=here[len(here)//2] if tried[here[-1]]-tried[here[0]]<NEAR else int(total.argmax())
    rest=total[np.abs(tried-tried[k])>NEAR]
    return float(tried[k]),float(top-(rest.max() if len(rest) else 0))

class Finder:
    """Listens beside the display. parts: [(from this second of the video, seconds that the song is behind the video)]."""
    def __init__(self,model=None):
        self.model=model;self.able=bool(model) or (FOLDER/'words.onnx').is_file();self.lock=threading.Lock();self.thread=None;self.closed=False;self.learned=None;self.reset()
    def reset(self,lyrics=None,range_=(-FAR,FAR),hint=0.,asked=None):
        """Start with other lyrics, or none. asked: the user says that this place, in seconds, is wrong. Search in what was just heard."""
        with self.lock:
            self.job=object();self.lyrics=lyrics if lyrics and lyrics.cues else None;self.range=range_;self.hint=hint
            if asked is None:self.sound=deque();self.end=None
            self.asked=asked;self.parts=[];self.looks=[];self.looked=-99.;self.misses=self.vain=0;self.sure=False;self.heard={};self.tried={};self.traced=-99.
            self.given={i for i,c in enumerate(self.lyrics.cues) if c.words} if self.lyrics else set()
    def hear(self,pos,data):
        """data: 16-bit sound at 44100 Hz that ended at this second of the video."""
        if not self.able or not self.lyrics:return
        long=len(data)/88200
        with self.lock:
            # The viewer jumped, or some sound is missing.
            if self.end is None or abs(pos-long-self.end)>.35:
                self.sound.clear();self.looked=self.traced=-99.
                if self.end is not None and not self.parts:self.looks=[]
                self.end=pos-long
            self.sound.append(data);self.end+=long
            # The clock of the player and that of the sound differ a little.
            self.end+=.02*(pos-self.end)
            while sum(map(len,self.sound))/88200>KEEP+1:self.sound.popleft()
        if self.thread is None:
            self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def shift(self,pos):
        found=None
        for start,d in self.parts:
            if found is None or pos>=start:found=d
        return found
    def piece(self,start,long=LOOK):
        """Sound of the video from this second on, or None when it is not there."""
        np=self.model.np
        with self.lock:data=b''.join(self.sound);end=self.end
        begin=end-len(data)/88200
        if start<begin-.05 or start+1>end:return None
        a=max(0,round((start-begin)*44100));x=np.frombuffer(data,np.int16)[a:a+round(long*44100)]/32768
        n=len(x)*RATE//44100;f=np.fft.rfft(x);return np.fft.irfft(f[:n//2+1],n)*n/len(x)
    def run(self):
        try:
            if not self.model:self.model=Model()
            mine=None
            while not self.closed:
                time.sleep(.1)
                with self.lock:job,lyrics,end,have=self.job,self.lyrics,self.end,sum(map(len,self.sound))/88200
                if not lyrics or end is None or have<LOOK:continue
                if mine is job and self.sure and end-self.traced>=PACE:self.traced=end;self.trace(job,lyrics,end)
                if end-self.looked<(CALM if self.sure else HOP+min(3.,self.vain*.25)):continue
                if mine is not job:self.learn(lyrics);mine=job;self.looked=-99.;continue
                if self.asked is not None and not self.looks and not self.sure and self.search(job,lyrics,end):continue
                self.look(job,lyrics,end)
        except Exception as exc: # Without it Nadi works as before.
            self.able=False;print('words: %r'%exc,file=sys.stderr,flush=True)
    def learn(self,lyrics):
        """What every line is worth without any voice, and which language it is."""
        m=self.model;texts={};same=[c.text for c in lyrics.cues]
        if self.learned==same:return
        for c in lyrics.cues:
            t=m.tokens.of(c.text)[:LONGEST] if c.text else []
            if len(t)>2:texts[c.text]=t
        self.texts=dict(list(texts.items())[:120]);nothing=m.hear(m.np.random.default_rng(1).normal(size=int(LOOK*RATE))*1e-3)
        some=[n for t in list(self.texts.values())[:4] for n in t][:40]
        if not some:self.tongue='en';self.empty={};return
        known=[t for t in TONGUES if t in m.tongue];s=m.score(nothing,[some]*len(known),known);self.tongue=known[s.index(max(s))]
        self.empty=dict(zip(self.texts,m.score(nothing,list(self.texts.values()),self.tongue)));self.learned=same
    def compare(self,sound,texts):
        s=self.model.score(self.model.hear(sound),[self.texts[t] for t in texts],self.tongue)
        return {t:v-self.empty[t] for t,v in zip(texts,s)}
    def search(self,job,lyrics,end):
        """After a press of Sync: go back through the sound of the last seconds until it is clear where the song is. True when it is."""
        self.looked=end;looks=[]
        if not self.texts:return False
        for back in (0,6,12,3,9,15,18):
            start=end-LOOK-back;sound=self.piece(start) if start>0 else None
            if sound is None or len(sound)<(LOOK-.1)*RATE or float((sound**2).mean())<1e-6:continue
            found=self.compare(sound,list(self.texts));looks=sorted([*looks,(start,found)],key=lambda x:x[0])
            if self.job is not job:return True
            if self.settled(job,looks,lyrics,end,SURE if back<12 else ASKED):return True
        self.looks=[l for l in looks if max(l[1].values())>=STRONG*.75];return False
    def settled(self,job,looks,lyrics,end,lead_):
        """Take the place that these looks give, for the Sync button, when it leads by so much or when the words of two lines agree on it."""
        if max(max(f.values()) for _,f in looks)<STRONG:return False
        cues=lyrics.cues;d,lead=places(looks,cues,*self.range,self.model.np,near=self.asked);self.note(end,looks[-1][1],d,lead)
        if lead<lead_ and lead_>ASKED:return False
        with self.lock:
            if self.job is not job:return True
            self.parts=[(0.,d)];self.heard={};self.tried={}
        # That place is some seconds rough, above all with a line that is held or comes back. When each word is sung tells it well.
        for _ in range(4):
            n=len(self.heard),len(self.tried);self.trace(job,lyrics,end)
            if self.job is not job:return True
            if (len(self.heard),len(self.tried))==n:break
        off=sorted(v-cues[i].start for i,(v,_) in self.heard.items());middle=off[len(off)//2] if off else d
        agree=sum(abs(o-middle)<1 for o in off);good=agree>=2 and agree>len(off)/2 or lead>=ASKED and len(off)==1 or lead>=SURE and not off
        with self.lock:
            if self.job is not job:return True
            if not good:self.parts=[];self.heard={};self.tried={};return False
            self.heard={i:h for i,h in self.heard.items() if abs(h[0]-cues[i].start-middle)<1.5}
        if self.heard:self.settle()
        with self.lock:
            if self.job is not job:return True
            self.looks=looks[-4:];self.sure=True;self.misses=0;self.traced=-99.;self.asked=None
        return True
    def look(self,job,lyrics,end):
        start=end-LOOK;sound=self.piece(start);self.looked=end
        if sound is None or not self.texts or float((sound**2).mean())<1e-6:return
        cues=lyrics.cues;now=self.shift(end)
        if self.sure: # Is it still where it was?
            near={c.text for c in cues if c.text in self.texts and c.start+now<end and c.start+now>start-8};whole=[c.text for c in cues if c.text in self.texts and c.start+now>start-.3 and c.start+now+min(3,.12*len(c.text))<end]
            if not whole:return
            found=self.compare(sound,list(near|set(whole)));self.note(end,found,now,0)
            if max(found.values())>=STRONG*.75:self.misses=0;self.looks=[*self.looks[-3:],(start,found)];return
            self.misses+=1
            if self.misses<2:self.looked=end-CALM+2.5;return
            self.looks=[];self.sure=False;self.traced=end # A scene without the song, or another part of it. Search again.
        found=self.compare(sound,list(self.texts));best=max(found.values())
        if best>=STRONG*.75 or self.looks:self.looks=[*self.looks[-7:],(start,found)]
        if best<STRONG*.75:self.vain+=1;self.note(end,found);return
        self.vain=0
        if self.asked is not None:self.settled(job,self.looks,lyrics,end,ASKED);return
        d,lead=places(self.looks,cues,*self.range,self.model.np,self.hint if now is None else now)
        self.note(end,found,d,lead)
        if lead<SURE or self.job is not job:return
        with self.lock:
            if self.job is not job:return
            if now is None:self.parts=[(0.,d)]
            elif abs(d-now)>(NEAR+.5 if self.heard else SMALL):
                self.heard={i:h for i,h in self.heard.items() if h[0]<start-1};self.tried={}
                # The song stood still, or the viewer jumped over a scene.
                self.parts=[p for p in self.parts if p[0]<start-1] or [];self.parts.append((max(0.,start-2) if self.parts else 0.,d))
            self.sure=True;self.misses=0;self.traced=-99.
    def note(self,end,found,d=None,lead=0):
        """For tests with real songs: with NADI_LOG set, every look goes to that file."""
        if not os.environ.get('NADI_LOG'):return
        best=sorted(found.items(),key=lambda x:-x[1])[:3]
        with open(os.environ['NADI_LOG'],'a',encoding='utf-8') as f:
            f.write(json.dumps(dict(at=round(end,1),sure=self.sure,shift=d if d is None else round(d,2),lead=round(lead,1),best=[(t,round(v,1)) for t,v in best]),ensure_ascii=False)+'\n')
    def trace(self,job,lyrics,end):
        """Find when every word of the lines that were just sung was sung. That gives the place of each line, and moves the colour with the voice."""
        cues=lyrics.cues;now=self.shift(end);late=[v-cues[i].start for i,(v,_) in sorted(self.heard.items())[-3:]]
        wide=1.2 if len(late)>1 and max(late)-min(late)<1.5 else 4. # Seconds that the place may still be off
        with self.lock:begin=self.end-sum(map(len,self.sound))/88200
        long=lambda i:min(cues[i+1].start if i+1<len(cues) else cues[i].start+9,cues[i].start+1.5+.25*len(cues[i].text))-cues[i].start
        at=lambda i:self.heard[i][0] if i in self.heard else cues[i].start+self.shift(cues[i].start+now)
        if any(self.tried.get(i) for i,c in enumerate(cues) if i not in self.heard and end-14<at(i)<end):wide=4. # It was not where it should be. Look around.
        lines=[i for i,c in enumerate(cues) if c.text in self.texts and i not in self.heard and self.tried.get(i,0)<2 and at(i)-min(wide,1.5)>begin and at(i)+long(i)+wide*.6<end]
        if not lines:return
        # Lines that follow each other are read together, with the one before them: the middle of a text is found best.
        first=lines[0];group=[first]
        while group[-1]+1<len(cues) and at(group[-1]+1)+long(group[-1]+1)-at(first)<13 and (group[-1]+1 in lines or not cues[group[-1]+1].text):group.append(group[-1]+1)
        group=[i for i in group if cues[i].text];lead=next((i for i in range(first-1,-1,-1) if cues[i].text),None)
        if lead is not None and lead in self.heard and at(first)-at(lead)<7 and at(lead)-.4>begin:group.insert(0,lead)
        a=max(begin,at(group[0])-(.4 if group[0] in self.heard else wide));b=min(end,at(group[-1])+long(group[-1])+wide);sound=self.piece(a,b-a);self.traced=end
        if sound is None:return
        words=[w for i in group for w in cues[i].text.split()];found=self.model.align(sound,words,self.tongue);k=0;new=0
        for i in group:
            n=len(cues[i].text.split());mine=found[k:k+n];k+=n
            if i in self.heard:continue
            good=[t for _,t in mine[1:] or mine];trust=sum(good)/len(good);starts=[f for f,_ in mine]
            own=[t for t,_,q in cues[i].words if q] if i in self.given else []
            if n>1:starts[0]=self.opening(starts,own if len(own)==n else [],mine[0][1],at(i)-a if len(self.heard)>1 else None,cues[i].text)
            known=[f for f in starts if f is not None]
            if trust<TRUST or n<2 or starts[0] is None or abs(a+starts[0]-at(i))>wide+1.5:self.tried[i]=self.tried.get(i,0)+1;continue
            for w in range(n):
                if starts[w] is None:starts[w]=starts[w-1] if w else known[0]
            if trust<CLEAR and len(own)==n:starts=[starts[0]+t-own[0] for t in own] # The file knows better.
            if self.job is not job:return
            self.heard[i]=(round(a+starts[0],2),[round(f-starts[0],2) for f in starts]);new+=1
        self.note(end,{cues[i].text:self.heard[i][0]-cues[i].start for i in group if i in self.heard},now,-1)
        if new:self.settle()
    @staticmethod
    def opening(starts,own,trust,expected,text):
        """When the first word of a line begins. A pause before it looks like a part of it, and singers hold it, so the other words tell."""
        rest=[(f,w) for w,f in enumerate(starts) if w and f is not None]
        if not rest:return None
        if own:
            off=sorted(f-own[w] for f,w in rest);return own[0]+off[len(off)//2]
        second=rest[0][0];first=starts[0]
        if first is not None and trust>=.2 and second-first<1.2:return first
        # Where the lines around it say that it is, or as long before the second word as such a word takes.
        if expected is not None and .15<second-expected<4:return expected
        if first is not None and second-first<1.2:return first
        return second-.2-.06*len(text.split()[0])
    def settle(self):
        """Take the place of every line, and the time of its words, from the lines that were heard."""
        cues=self.lyrics.cues;rows=sorted((v,i,rel) for i,(v,rel) in self.heard.items());parts=[]
        for v,i,_ in rows:
            d=v-cues[i].start
            if not parts or abs(d-parts[-1][1])>.12:parts.append((v-1.,d) if parts else (0.,d))
        # What comes next is most likely as far off as the last lines were.
        last=sorted(v-cues[i].start for v,i,_ in rows[-3:]);v,i,_=rows[-1];parts.append((v+max(1.,lasts_(cues[i])),last[len(last)//2]))
        with self.lock:self.parts=parts
        spans=lambda c,rel:[(round(c.start+t,3),m.start(),m.end()-m.start()) for t,m in zip(rel,re.finditer(r'\S+',c.text))]
        said={};pace=[]
        for v,i,rel in rows:
            c=cues[i];said[c.text.casefold()]=rel
            c.words=spans(c,rel)
            sizes=[len(w)+1 for w in c.text.split()];guess=(1+.15*len(c.text))*sum(sizes[:-1])/sum(sizes)
            if len(sizes)>2:pace.append(rel[-1]/guess)
        pace=min(2.2,max(.6,sorted(pace)[len(pace)//2])) if len(pace)>2 else 1.
        for i,c in enumerate(cues):
            if i in self.heard or i in self.given:continue
            c.pace=pace;rel=said.get(c.text.casefold())
            # A line that comes back is sung much like the first time.
            if rel:room=(c.end-c.start)*.95;c.words=spans(c,[t*min(1,room/max(.1,rel[-1]+.3)) for t in rel])
    def record(self):
        """What it knows about this song, to be kept for the next time."""
        with self.lock:return {str(i):[v,rel] for i,(v,rel) in self.heard.items()}
    def recall(self,kept):
        """Start with what was heard another time."""
        if not self.able or not self.lyrics:return
        cues=self.lyrics.cues
        for i,row in kept.items():
            if i.isdigit() and int(i)<len(cues) and isinstance(row,list) and len(row)==2 and isinstance(row[1],list) and len(row[1])==len(cues[int(i)].text.split())>0 and all(isinstance(x,(int,float)) for x in (row[0],*row[1])):
                self.heard[int(i)]=(row[0],row[1])
        if self.heard:self.sure=True;self.settle()
TRUST=.38 # How much of the attention must be where the words are. With other words it is .1.
CLEAR=.5 # The same, to put them above word times that came with the lyrics
def lasts_(c):
    from kinetic import lasts
    return lasts(c)
