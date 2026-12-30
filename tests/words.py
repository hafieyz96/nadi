"""Does the engine find a song by its words? Speech stands in for singing. Run it after build.ps1, which gets the model:
python tests/words.py [folder of the model] [whisper.tar.bz2]"""
import io,sys,tarfile,wave
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(root/'engine'))
import words
from lyrics import Lyrics
words.FOLDER=Path(sys.argv[1]) if len(sys.argv)>1 else root/'build/ear'
said={}
with tarfile.open(sys.argv[2] if len(sys.argv)>2 else root/'build/whisper.tar.bz2') as t:
    for m in t:
        name=m.name.rpartition('/')[2]
        if '/test_wavs/' in m.name and name in ('0.wav','1.wav','trans.txt'):said[name]=t.extractfile(m).read()
sound=lambda n:np.frombuffer(wave.open(io.BytesIO(said[n])).readframes(10**9),np.int16)/32768
one,two=sound('0.wav'),sound('1.wav');text=[l.split(' ',1)[1].lower().split() for l in said['trans.txt'].decode().splitlines() if ' ' in l]
def lines(spoken,start,long):
    """Six words a line. Their times are a guess by the number of letters, good to about half a second."""
    size=lambda w:sum(len(x)+1 for x in w)
    return [(start+size(spoken[:i])/size(spoken)*long,' '.join(spoken[i:i+6])) for i in range(0,len(spoken),6)]
all_=lines(text[0],1,6.4)+lines(text[1],10,16.4)
lyrics=lambda:Lyrics('\n'.join('[%02d:%05.2f]%s'%(*divmod(t,60),x) for t,x in all_)) # New each time: it gets word times
song=np.concatenate([np.zeros(16000),one,np.zeros(9*16000-len(one)),two,np.zeros(48000)])
finder=words.Finder(words.Model());finder.thread=True # The test does the work of the thread, so it does not depend on the speed of the PC.
def play(extra,other=False):
    video=np.concatenate([np.random.default_rng(3).normal(size=int(extra*16000))*.05,song]);n=len(video)
    pcm=(np.interp(np.arange(n*441//160)*160/441,np.arange(n),video).clip(-1,1)*32767).astype(np.int16).tobytes()
    finder.reset(other or lyrics());finder.learn(finder.lyrics);step=3352;due=words.LOOK
    for i in range(0,len(pcm),step):
        now=(i+step)/88200;finder.hear(now,pcm[i:i+step])
        if now>=due:
            due=now+(words.PACE if finder.sure else words.HOP)
            (finder.trace if finder.sure else finder.look)(finder.job,finder.lyrics,finder.end)
    return finder.parts
for extra in (0,17.3):
    found=play(extra);print('behind by',extra,'found',found)
    assert found and abs(found[-1][1]-extra)<1.2,found
wrong=Lyrics('\n'.join('[00:%02d.00]%s'%(3*i,x) for i,x in enumerate(('pulanglah sayang ku rindu','masih menunggu di sini','malam ini hujan turun lagi','aku tulis namamu di buku','kembalilah kepadaku'),1)))
found=play(0,wrong);print('Lyrics of another song:',found);assert not found
assert finder.tongue in ('ms','id'),finder.tongue
o=words.Finder.opening # A first word that is held, or stands after a pause
assert abs(o([.1,5.,5.6],[10.,13.4,14.],.9,None,'ku pergi jauh')-1.6)<.01 # The file says how long it is held.
assert o([1.,1.4],[],.7,3.,'ku pergi')==1. and o([.1,5.],[],.7,2.,'ku pergi')==2. and abs(o([.1,5.],[],.2,None,'ku pergi')-4.68)<.01
# The words, too, as in the recording alone. There the words after a pause began within .2 s of where the sound comes back.
play(17.3);heard={finder.lyrics.cues[i].text:(v,rel) for i,(v,rel) in finder.heard.items()};print(heard);assert len(heard)>=8,len(heard)
v,rel=heard['would light up here and there'];real=[t+1+17.3 for t in (2.56,2.72,3.,3.26,3.5,3.66)]
off=[round(v+r-t,2) for r,t in zip(rel,real)];print('off by',off);assert max(map(abs,off))<.25,off

# The Sync button: the lyrics are off by 9 s, the user presses, and the sound of the last seconds is enough. No second of new sound is needed.
play(17.3);kept=[list(finder.sound),finder.end];finder.sound.clear();finder.sound.extend(kept[0]);finder.end=kept[1]
import time
for wrong_ in (8.,26.):
    finder.reset(lyrics(),asked=wrong_);finder.learn(finder.lyrics);began=time.monotonic();ok=finder.search(finder.job,finder.lyrics,finder.end)
    print('Sync from',wrong_,'found',finder.parts,'in %.1f s'%(time.monotonic()-began));assert ok and abs(finder.parts[-1][1]-17.3)<1.2 and finder.asked is None
finder.reset(wrong,asked=0.);finder.learn(wrong);assert not finder.search(finder.job,wrong,finder.end) and not finder.parts
