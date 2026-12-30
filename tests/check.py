"""Offline tests of the engine. No network, no sound and no player."""
import io,json,os,random,sys,tempfile,threading,time,unittest,urllib.error,urllib.request
from pathlib import Path
os.environ['NADI_DATA']=tempfile.mkdtemp(prefix='nadi-test-')
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'engine'))
from unittest.mock import patch
import catalog,engine,follow,kinetic,media,setlist,sound,voice
from moments import Moments
from band import Band,FIELDS
from feeling import feelings
from director import HARD,Director
from lyrics import Lyrics
from sound import Force,Hits,Shape
engine.Spectrum.start=lambda self:None
LRC='[ar:Band]\n[00:10.00]One two three\n[00:14.00]Four five six\n[00:18.00]'
def said(**k):
    return dict(dict(app='MSEdge',title='Band - Song (Official Video)',artist='BandVEVO',album='',playing=True,rate=1,pos=11,duration=200,seek=True,stamp=time.time()*1000),**k)
def panel(text=LRC):
    p=engine.Panel();engine.LIB.mkdir(parents=True,exist_ok=True)
    f=engine.LIB/'Band - Song.lrc'
    f.write_text(text,encoding='utf-8') if text else f.unlink(missing_ok=True)
    p.genres.get=lambda *a:{'rock':3};p.catalog.status=lambda *a:'asked'
    return p

class Media(unittest.TestCase):
    def test_heading(self):
        h=media.heading
        self.assertEqual(h('Spotify.exe','Bohemian Rhapsody - Remastered 2011','Queen','A Night'),'Queen - Bohemian Rhapsody')
        self.assertEqual(h('Spotify.exe','Creep - Acoustic','Radiohead','x'),'Radiohead - Creep (Acoustic)')
        self.assertEqual(h('MSEdge','Queen - Song','QueenVEVO',''),'Queen - Song')
        self.assertEqual(h('MSEdge','Creep','Radiohead - Topic',''),'Radiohead - Creep')
        self.assertEqual(h('Chrome','Hello','AdeleVEVO',''),'Adele - Hello')
        self.assertEqual(h('Chrome','Creep','Radiohead','Pablo Honey'),'Radiohead - Creep')
        # A plain video keeps the name of its channel to itself, unless the artist is known.
        self.assertEqual(h('Chrome','How I fixed my car','Some Person',''),'How I fixed my car')
        self.assertEqual(h('Chrome','Famous Last Words','My Chemical Romance','',lambda n:n=='my chemical romance'),'My Chemical Romance - Famous Last Words')
    def test_any_browser(self):
        # Windows says that this unknown app is a browser: the channel stays private and the name is shown.
        m=said(app='Zen.7F3A',browser='Zen Browser',title='How I fixed my car',artist='Some Person')
        self.assertEqual([media.convert(m)[k] for k in ('title','app')],['How I fixed my car','Zen Browser'])
        self.assertEqual(media.convert(said(app='Chrome',browser='Google Chrome'))['app'],'Chrome')
        self.assertEqual(media.convert(said(app='Spotify.exe',browser=''))['app'],'Spotify')
        self.assertIsNotNone(media.convert(said(browser=5)))
    def test_labels(self):
        for t in ('(Official Musik Video)','[Official Muzik Video]','(Official Musik Video) HD','| Official Musik Video','(Musik Video Official)','Official Musik Video','(Video Muzik Rasmi)',
                '(Official Lyric Video) 4K','OFFICIAL M/V','(Lirik Rasmi)','(Video Klip Official)','- Official Lirik Video','(Official Music Video) (4K)','[MV]','(Audio)'):
            self.assertEqual(engine.song('Band - Song '+t),('Band','Song'),t)
        for t in ('Song (Live)','Radio Video','Video Killed The Radio Star','New Music','Full Moon (Remix)'):self.assertEqual(engine.song('Band - '+t),('Band',t))
        self.assertEqual(engine.song('Lirik - Video'),('Lirik','Video'))
        self.assertEqual(engine.song('Biar Putih Tulang - Dinamik -  Trending Lyric Video'),('Biar Putih Tulang','Dinamik'))
        self.assertEqual(engine.song('Wali Band - Cari Jodoh (Official Music Video) | NAGASWARA'),('Wali Band','Cari Jodoh'))
        self.assertEqual(engine.song('Dinamik - Biar Putih Tulang (First Version)'),('Dinamik','Biar Putih Tulang'))
    def test_versions(self):
        same=catalog.same;v='Dinamik - Biar Putih Tulang '
        for t in ('(First Version)','(Versi Asal)','[Album Version]','(Original Version)'):self.assertTrue(same(v+t,'Dinamik','Biar Putih Tulang'),t);self.assertEqual(catalog.query(v+t),'dinamik biar putih tulang')
        for t in ('(Live Version)','(Second Version)','(Acoustic)'):self.assertFalse(same(v+t,'Dinamik','Biar Putih Tulang'),t)
        row=lambda i,long,start:dict(id=i,artistName='Dinamik',trackName='Biar Putih Tulang',duration=long,syncedLyrics='[00:%02d.00]satu dua tiga\n[00:%02d.00]empat lima'%(start,start+6))
        with tempfile.TemporaryDirectory() as folder,patch.object(catalog,'fetch',lambda url,*a:[row(5,294,30)] if 'lrclib' in url else {}):
            f=Path(folder)/'x.lrc';self.assertEqual(catalog.lookup('Dinamik','Biar Putih Tulang (Second Version)',310,f),'Lyrics saved')
            self.assertEqual(catalog.Lyrics(f.read_text()).near,16)
        with patch.object(catalog,'fetch',lambda url,*a:[row(5,294,30)] if 'lrclib' in url else {}):
            self.assertIn('Line timing',catalog.lookup('','Biar Putih Tulang',294,raw='Biar Putih Tulang (Official Music Video)'))
            self.assertIn('No matching',catalog.lookup('','Biar Putih Tulang',294,raw='Biar Putih Tulang'))
    def test_any_length(self):
        """A music video has another length than the record. Its words are the same, and Nadi can listen for them."""
        row=lambda **k:dict(dict(id=5,artistName='Two Door Cinema Club',trackName='Bad Decisions',duration=233,syncedLyrics='[00:10.00]one two\n[00:20.00]three four'),**k)
        look=lambda title,long,listens,rows:catalog.lookup('Two Door Cinema Club',title,long,Path(folder)/'y.lrc',raw='Two Door Cinema Club - '+title,listens=listens)
        with tempfile.TemporaryDirectory() as folder:
            for title in ('Bad Decisions','Bad Decisions (Official Video)','Bad Decisions (Live at Home)','Bad Decisions (Some Film) [4K]'):
                with patch.object(catalog,'fetch',lambda url,*a:[row()] if 'lrclib' in url else {}):
                    self.assertEqual(look(title,200,True,0),'Lyrics saved',title);self.assertEqual(catalog.Lyrics((Path(folder)/'y.lrc').read_text()).near,33)
                    self.assertIn('No matching',look(title,200,False,0))
            with patch.object(catalog,'fetch',lambda url,*a:[row()] if 'lrclib' in url else {}):
                for title in ('Bad Decisions (Remix)','Bad Decisions (Instrumental)','Something Else'):self.assertIn('No matching',look(title,233,True,0),title)
    def test_slow_answers(self):
        """One question that hangs does not hold up the others, and silence is not taken for a no."""
        row=dict(id=5,artistName='Band',trackName='Song',duration=200,syncedLyrics='[00:10.00]one two')
        def fetch(url,*a):
            if 'lrclib' not in url:return {}
            if 'track_name' in url:time.sleep(2);return []
            return [row]
        with tempfile.TemporaryDirectory() as folder,patch.object(catalog,'fetch',fetch):
            t=time.monotonic();self.assertEqual(catalog.lookup('Band','Song',200,Path(folder)/'z.lrc'),'Lyrics saved');self.assertLess(time.monotonic()-t,1.2)
            with patch.object(catalog,'PATIENCE',.3),patch.object(catalog.together,'__defaults__',(None,.3)):row['trackName']='Other';self.assertRaises(TimeoutError,catalog.lookup,'Band','Song',200,Path(folder)/'n.lrc')
    def test_new_song_does_not_wait(self):
        c=catalog.Catalog();asked=[]
        with patch.object(catalog,'lookup',lambda a,t,*k:asked.append(t) or time.sleep(.3) or 'no'):
            say=lambda t,now:c.status('Band',t,dict(duration=200,video=t,title=t,running=True),now)
            say('A',1);say('A',2);say('B',3);say('B',4);time.sleep(.1);self.assertEqual(asked,['A','B']);time.sleep(.4)
            self.assertEqual(say('B',5),'no');self.assertFalse(c.pending)
    def test_sync_button(self):
        """Sync forgets every timing of the song, keeps the lines where they are while it listens, and says what came of it."""
        p=panel();f=p.finder;d=media.convert(said(pos=11,stamp=time.time()*1000));p.frame(d,100);key=d['video']
        f.able=True;f.sound.append(b'0'*88200);f.end=11.;p.prefs[key]=2500;p.command('sync',d);self.assertNotIn(key,p.prefs)
        now=time.monotonic();p.frame(d,now);self.assertEqual((f.asked,len(f.sound),p.delay(d),p.tip),(2.5,1,2500,'Matching the words…'))
        f.parts=[(0.,-3.)];p.frame(d,now+.4);self.assertEqual(p.delay(d),2500) # Not sure yet
        f.sure=True;f.asked=None;p.frame(d,now+.5);self.assertEqual(p.delay(d),-3000);self.assertIn('Synced with the voice  ·  -3.0 s',p.tip);self.assertIsNone(p.wrong)
        # When it finds nothing, everything is as it was.
        p.prefs[key]=700;kept={'text':p.print_(),'lines':{'0':[10.5,[0.]*len(p.lyrics.cues[0].text.split())]}};w=p.words_file(d);w.parent.mkdir(exist_ok=True);w.write_text(json.dumps(kept))
        p.command('sync',d);p.command('sync',d);p.frame(d,time.monotonic());self.assertFalse(f.heard);p.frame(d,time.monotonic()+99);self.assertIn('No clear words',p.tip);self.assertIsNone(p.syncing)
        p.frame(d,time.monotonic()+99.1);self.assertEqual((p.prefs[key],list(f.heard)),(700,[0]));self.assertTrue(w.exists());w.unlink();p.prefs.pop(key);engine.put(p.settings,json.dumps(p.prefs))
        self.assertTrue(engine.ACTS.fullmatch('sync'))
    def test_lent_word_times(self):
        text='[00:10.00]satu dua tiga\n[00:12.00]lain sekali\n';file='lines:\n- start_ms: 50000\n  words:\n  - {start_ms: 50000, text: "Satu "}\n  - {start_ms: 50600, text: "dua "}\n  - {start_ms: 51000, text: tiga}\n'
        cues=catalog.Lyrics(catalog.lend(text,'A','B',[dict(artistName='A',trackName='B',lyricsfile=file)])).cues
        self.assertEqual([round(t,2) for t,_,_ in cues[0].words],[10,10.6,11]);self.assertEqual((cues[0].text,cues[1].words),('satu dua tiga',[]))
    def test_split(self):
        for app,title,artist,want in (('Spotify.exe','Bohemian Rhapsody - Live at Wembley','Queen',('Queen','Bohemian Rhapsody (Live at Wembley)')),):
            self.assertEqual(engine.song(media.heading(app,title,artist,'x')),want)
    def test_convert(self):
        d=media.convert(said())
        self.assertEqual((d['app'],d['running'],len(d['video']),d['seek']),('Edge',True,11,True))
        self.assertEqual(d['video'],media.convert(said(pos=90,duration=30))['video'])
        for bad in (None,[],{},said(title=''),said(title=None)):self.assertIsNone(media.convert(bad))
        d=media.convert(said(pos='x',duration=float('nan'),rate=-1,stamp=None))
        self.assertEqual((d['pos'],d['duration'],d['rate'],d['seek']),(0,0,1,False))

class Frames(unittest.TestCase):
    def test_line(self):
        p=panel();f=p.frame(media.convert(said()),100);r=f['row']
        self.assertEqual((r[3],r[10],f['track'],f['artist'],f['paused']),('One two three','LINE','Song','Band',False))
        self.assertEqual(r[38+7],3);self.assertEqual(len(r),38+8+3*8+19)
        json.dumps(f)
    def test_paused(self):
        p=panel();f=p.frame(media.convert(said(playing=False)),100)
        self.assertTrue(f['paused']);self.assertEqual(f['row'][38+3],0)
    def test_idle(self):
        p=panel();go=lambda now,**k:p.frame(media.convert(said(**k)) if k else None,now)
        f=go(100,pos=11);self.assertEqual((f['idle'],f['closing'],f['quote']),('',[],None))
        self.assertEqual(go(101,pos=12,playing=False)['idle'],'pause')
        self.assertEqual(go(102,pos=12)['idle'],'')
        # A player that stops on the last second has ended, and so has one that went away.
        f=go(103,pos=199.5,playing=False);self.assertEqual((f['idle'],f['closing'][0][0]),('end','SONG' if f['closing'][0][0].isupper() else 'Song'))
        f=go(104);self.assertEqual(f['idle'],'end');json.dumps(f)
        self.assertEqual(go(108)['closing'],[])
        # A long pause does not end with a title.
        go(110,pos=11);go(111,pos=12,playing=False);self.assertEqual(go(200)['closing'],[])
    def test_long_pause(self):
        p=panel('[ar:Band]\n[00:01.00]One two three four\n[00:12.00]');go=lambda now,**k:p.frame(media.convert(said(**k)),now)
        go(100,pos=2)
        for now,idle in ((101,'pause'),(105.9,'pause'),(106.1,'end')):self.assertEqual(go(now,pos=2,playing=False)['idle'],idle)
        f=go(107,pos=2,playing=False);self.assertEqual((f['away'],f['closing'],f['quote']),(True,[],None))
        self.assertEqual(go(116,pos=2,playing=False)['quote'][1],'One two three four') # The screen saver has lines of songs too.
        f=go(117,pos=2);self.assertEqual((f['idle'],f['away'],f['quote']),('',False,None))
    def test_silence(self):
        p=panel();go=lambda now,**k:p.frame(media.convert(said(pos=11,**k)),now)
        for i in range(100):f=go(100+i/10)
        self.assertEqual(f['idle'],'') # Never heard: it may play on another device.
        p.spectrum.levels=lambda now:[90]*24;go(110)
        p.spectrum.levels=lambda now:[0]*24
        self.assertEqual(go(115)['idle'],'');self.assertEqual((go(117)['idle'],go(117.1)['away']),('end',True))
        p.spectrum.levels=lambda now:[90]*24;self.assertEqual(go(118)['idle'],'')
    def test_remembered_line(self):
        p=panel('[ar:Band]\n[00:01.00]One two three four\n[00:05.00]Words by: Some One Else\n[00:09.00]Hey\n[00:12.00]')
        p.frame(None,100);self.assertIsNone(p.frame(None,150)['quote'])
        q=p.frame(None,191)['quote'];self.assertEqual(q,[1,'One two three four','Song','Band'])
        self.assertEqual(p.frame(None,200)['quote'],q);self.assertEqual(p.frame(None,270)['quote'][0],2)
        p.frame(None,690);n=p.frame(None,700)['quote'][0];self.assertEqual(p.frame(None,5000)['quote'][0],n) # Dark by then
        self.assertIsNone(p.frame(media.convert(said()),5001)['quote'])
    def test_nothing(self):
        f=panel().frame(None,100);self.assertEqual(f['row'][10],'READY');self.assertFalse(f['seek'])
    def test_song_change(self):
        p=panel();p.frame(media.convert(said()),100)
        f=p.frame(media.convert(said(title='Other - Thing')),101)
        self.assertEqual((f['row'][10],f['row'][2]),('VIDEO','Other'));self.assertFalse(p.lyrics.cues)
    def test_short_is_not_looked_up(self):
        p=panel(None);self.assertEqual(p.draw(media.convert(said(duration=15)),100)[4],'No lyrics')
        self.assertEqual(p.draw(media.convert(said()),101)[4],'asked')
    def test_offset(self):
        p=panel();d=media.convert(said());p.frame(d,100)
        p.command('plus',d);p.command('plus',d);self.assertEqual(p.frame(d,101)['row'][11],'+200 ms')
        self.assertEqual(engine.Panel().prefs[d['video']],200)
        p.command('reset',d);self.assertEqual(p.frame(d,102)['row'][11],'+0 ms')
    def test_orders(self):
        p=panel();d=media.convert(said());got=[]
        with patch.object(engine,'order',lambda **k:got.append(k)):
            for c in ('toggle','next','seek 300','seek 12.5'):p.command(c,d)
            p.command('seek 5',media.convert(said(seek=False)))
        self.assertEqual(got,[{'do':'toggle'},{'do':'next'},{'do':'seek','at':199.8},{'do':'seek','at':12.5}])
    def test_pc_sound(self):
        p=panel()
        with patch.object(p.spectrum,'levels',lambda now:[90]*24):
            for i in range(60):f=p.frame(None,100+i*.05)
        self.assertEqual(f['row'][10],'AUDIO')

class Impact(unittest.TestCase):
    def test_hits(self):
        """Kick, snare and the moment the band comes in are told apart. A steady sound is none of them."""
        calm,kick,snare=[150]*24,[215]*4+[150]*20,[150]*14+[205]*10
        h=Hits();h.hear(list(calm),0)
        for i in range(1,160):h.hear(list(kick if i%20 in (0,1) else snare if i%20 in (10,11) else calm),i*.035)
        self.assertIn(h.kick.n,(6,7));self.assertIn(h.snare.n,(7,8));self.assertEqual(h.drops,0);self.assertTrue(.4<=h.kick.strength<=1)
        n=h.kick.n,h.snare.n
        for i in range(160,320):h.hear([90]*24,i*.035)
        self.assertEqual((h.kick.n,h.snare.n),n)
        for i in range(320,400):h.hear([215]*24,i*.035)
        self.assertEqual(h.drops,1)
    def test_song_decides(self):
        """A soft song of a metal band stays calm, a hard one hits, at any volume. A soft start may turn hard, and a quiet part of a hard song changes no look."""
        soft=[120,150,170,190,200,200,190,180,170,160,150,140,120,100,80,60,50,40,30,30,20,20,20,20];hard=[190+i%3*8 for i in range(24)]
        def play(*parts,tender=0):
            f=Force();calm=[];t=0
            for bands,seconds in parts:
                for _ in range(int(seconds/.04)):t+=.04;f.hear(bands,t);calm.append(f.gentle(tender))
            return f,calm
        for quieter in (0,20):
            low=lambda b:[max(0,x-quieter) for x in b]
            f,calm=play((low(soft),20));self.assertLess(f.now,.1);self.assertIs(calm[-1],True);self.assertIsNone(calm[20])
            f,calm=play((low(hard),20));self.assertGreater(f.now,.9);self.assertIs(calm[-1],False)
        self.assertEqual([play((soft,20),(hard,30))[1][-1],play((hard,20),(soft,60))[1][-1]],[False,False])
        self.assertIs(play((hard,20),tender=.8)[1][-1],True)
        f=Force();f.hear([0]*24,1);f.hear([0]*24,1.03);self.assertIsNone(f.now)
    def test_tuning(self):
        """The ring turns after every change of song until the song is known, not in a pause, and never for ever."""
        def play(p,title,levels,start,seconds,playing=True):
            out=[]
            for i in range(int(seconds/.04)):
                p.spectrum.levels=lambda now:list(levels);d=media.convert(said(title=title,playing=playing,stamp=time.time()*1000));out.append(p.frame(d,start+i*.04)['tuning'])
            return out
        p=panel();hard=[200]*24
        a=play(p,'Band - Song',hard,100,8);self.assertEqual((a[5],a[-1]),(1,2));self.assertTrue(5<=a.index(2)*.04<=6,a.index(2))
        self.assertEqual(set(play(p,'Band - Song',hard,108,1,False)),{0});self.assertEqual(set(play(p,'Band - Song',hard,109,1)),{2})
        b=play(p,'Band - Other',hard,110,8);self.assertEqual((b[5],b[-1]),(1,2))
        self.assertEqual(set(play(p,'Band - Silent',[0]*24,120,5)),{0})
        p.force.gentle=lambda tender:None;self.assertEqual(play(p,'Band - Third',hard,130,21)[-1],2)
    def test_level(self):
        """Auto goes with the song and does not flicker. Hardcore needs a hard song and its loud part."""
        l=engine.Level();hear=lambda heavy,loud,drops,a,b:[(l.hear(heavy,loud,drops,a+i*.04),l.now)[1] for i in range(int((b-a)/.04))]
        self.assertEqual(hear(.33,True,0,0,10)[-1],1);self.assertEqual(hear(.55,True,0,10,20)[-1],2)
        self.assertEqual(hear(.95,False,0,20,30)[-1],3);self.assertEqual(hear(.95,True,0,30,40)[-1],4);self.assertEqual(hear(.95,False,0,40,50)[-1],3)
        self.assertEqual(hear(.95,False,1,50,50.1)[-1],4);self.assertEqual(hear(.95,False,1,50.1,64)[-1],3)
        self.assertEqual(len(set(hear(.66,False,1,70,71)+[(l.hear(.66+.03*(i%2),False,1,71+i*.04),l.now)[1] for i in range(500)])),1)
    def test_levels(self):
        """Every level can be picked, moves more than the one before, and is saved. What older versions saved still counts."""
        p=panel();d=lambda:media.convert(said(stamp=time.time()*1000));power=[]
        for n,name in enumerate(engine.LEVELS):
            self.assertTrue(engine.ACTS.fullmatch('level '+name));p.command('level '+name,None)
            for i in range(120):f=p.frame(d(),200+n*10+i*.04)
            self.assertEqual((f['level'],f['row'][13],p.prefs['animate']),(n,int(n>0),name));power.append(p.power)
            page=(engine.WEB/'app.html').read_text(encoding='utf-8');self.assertIn("'"+' '.join(engine.LEVELS)+"'",page)
        self.assertEqual(power,sorted(power));self.assertGreater(power[4],1.2);self.assertLess(power[1],.35)
        p.command('level nothing',None);self.assertEqual(p.prefs['animate'],'hardcore');p.command('motion',None);self.assertEqual(p.mode('animate'),'auto')
        for degree,quiet in ((4,2),(3,1),(2,0),(1,0)):
            p.degree.now=degree;p.switches.animated=True;self.assertEqual(p.level(),degree);p.switches.animated=False;self.assertEqual(p.level(),quiet)
        for old,new in (('off','lowest'),('on','medium'),(5,'auto')):p.prefs['animate']=old;self.assertEqual(p.mode('animate'),new)
    def test_calm_look(self):
        """A calm song never keeps a look that is made to hit. A look that the user picked stays."""
        metal={'nu metal':9,'metalcore':5,'metal':3};s=kinetic.Styles();v=lambda n:dict(video='a%d'%n,ad=False)
        for n in range(8):
            s.choose(v(n),metal,None,1);look=s.choose(v(n),metal,None,9,True)
            self.assertTrue(kinetic.soft(look));self.assertEqual(s.choose(v(n),metal,None,10,True),look)
        self.assertNotEqual(s.choose(v(7),metal,None,30,False),look)
        s.pick(22);self.assertEqual(s.choose(v(7),metal,None,40,True),21)
    def test_tender(self):
        """Slow lines and words of longing make a ballad. Fierce words do not. Nothing hits in a calm song."""
        words=lambda line,step:Lyrics('\n'.join('[00:%02d.00]%s'%(i*step,line) for i in range(10)))
        d=Director()
        for line,step,least,most in (('Ku rindu padamu',5,.9,1),('Burn it all to hell and scream',5,0,0),('We walk along the road today and sing',3,0,0)):
            d.use(words(line,step));self.assertTrue(least<=d.tender<=most,(line,d.tender))
        for i in range(10):self.assertNotIn(d.choose(d.lyrics,i,'flow',1,True),HARD)
    def test_shape(self):
        """Impact spreads a wall of sound over the whole height. Without it the levels stay as they are, and silence stays silent."""
        wall=[[200+(12 if i%8==0 else 0)-j for j in range(24)] for i in range(120)]
        def run(prefs,heavy):
            s=Shape();out=[]
            for i,b in enumerate(wall):s.set(prefs,heavy);out.append(s.apply(list(b),i*.05))
            return s,out[60:]
        flat=dict(knobs=dict(impact=30,bass=0,mid=0,treble=0,gain=0));self.assertEqual(run(flat,1)[1],wall[60:])
        s,out=run({},1);swing=lambda rows:max(r[0] for r in rows)-min(r[0] for r in rows)
        self.assertGreater(swing(out),4*swing(wall));self.assertTrue(all(0<=v<=255 for r in out for v in r));self.assertEqual(s.apply([0]*24,9),[0]*24)
        self.assertGreater(sound.heaviness({'metalcore':9}),.95);self.assertLess(sound.heaviness({'jazz':9}),.36)
    def test_knobs(self):
        """Auto until the user turns a knob. It is saved and stays in its range, and the page has the same knobs."""
        page=(engine.WEB/'app.html').read_text(encoding='utf-8')
        for k,(low,high,step) in sound.KNOBS.items():self.assertRegex(page,r"%s:\['\w+',%d,%d,%d,"%(k,low,high,step))
        p=panel();knobs=lambda:p.frame(None,1)['row'][-1]
        self.assertEqual(knobs().count(':1'),6)
        for c in ('knob bass 90','knob mid -4','knob nothing 4','knob speed 1'):
            self.assertTrue(engine.ACTS.fullmatch(c));p.command(c,None)
        self.assertEqual(engine.Panel().prefs['knobs'],dict(bass=12,mid=-4,speed=1));self.assertIn('bass:12:0',knobs())
        p.command('knob bass auto',None);self.assertNotIn('bass',p.prefs['knobs'])
        p.command('knob all auto',None);self.assertEqual(sound.knobs(engine.Panel().prefs),{})
        self.assertIsNone(engine.ACTS.fullmatch('knob bass 9999'))
    def test_styles(self):
        for i,s in enumerate(kinetic.STYLES):self.assertTrue(s['name'] and s['viz'],i)
        self.assertEqual(len(kinetic.STYLES),44)
        # Every world of the last styles exists.
        worlds=(engine.WEB/'worlds.js').read_text(encoding='utf-8')
        for s in kinetic.STYLES[33:]:self.assertRegex(worlds,r'(?m)^  %s[:(]'%s['world'])
        # Fonts that come with Nadi are there, and the page knows them.
        page=(engine.WEB/'app.html').read_text(encoding='utf-8')
        for s in kinetic.STYLES[23:33]:
            self.assertTrue(all((engine.WEB/s[k]).is_file() and s[k] in page for k in ('file','thinfile')),s['name']);self.assertIn('"%s"'%s['font'],page)
            self.assertIsNotNone(kinetic.face(kinetic.STYLES.index(s)))
    def test_feelings(self):
        f=lambda *lines:feelings(Lyrics('\n'.join('[00:%02d.00]%s'%(i,l) for i,l in enumerate(lines,1))))
        self.assertEqual(list(f('Pulanglah sayang ku rindu','Masih menunggu kau kembali','Rumah ini')),['feel longing'])
        self.assertEqual(list(f('I cry alone tonight','all these tears','you left me broken')),['feel heartbreak'])
        self.assertEqual(f('The train goes over the bridge','and the man reads a book'),{})
        v=dict(video='x',ad=False);name=lambda *a:kinetic.STYLES[a[0].choose(v,*a[1:])]
        for _ in range(8):
            self.assertRegex(name(kinetic.Styles(),{'folk metal':3},None,1,None,{'feel longing':3})['genre'],'feel longing|metal')
            self.assertNotIn('feel',name(kinetic.Styles(),{'deathcore':5},None,1,None,{'feel longing':3})['genre'])
        s=kinetic.Styles();s.choose(v,{'pop':3},None,1,None,None);self.assertTrue(s.waiting) # The lyrics are on their way.
        self.assertEqual(name(s,{'lo-fi':4},None,2,None,{})['name'],'Lofi') if s.used[0]==23 else None

class Moment(unittest.TestCase):
    def play(self,m,seconds,voice,tone=lambda t:0,clear=30,words=True,start=0):
        """The highest cry and solo in this part."""
        top=[0,0]
        for i in range(int(seconds/.038)):
            t=i*.038;m.hear(start+t,int(voice(t)*10),int(tone(t)*10),clear,words,not words);top=[max(top[0],m.cry),max(top[1],m.solo)]
        return top
    def test_scream(self):
        """Words are no scream, a held one is, and it lasts as long as the voice does."""
        words=lambda t:80 if t%.45<.3 else 62
        m=Moments();self.assertLess(self.play(m,20,words)[0],.05);self.assertEqual(m.cries,0)
        self.assertGreater(self.play(m,17,lambda t:80+t%.2*8,start=20)[0],.95);self.assertGreater(m.cry,.95);self.assertEqual(m.cries,1)
        self.play(m,1,lambda t:62,start=37);self.assertLess(m.cry,.05)
        # The band alone, however loud, is none.
        m=Moments();self.assertLess(self.play(m,30,lambda t:78+t%.5)[0],.05)
    def test_solo(self):
        """A leading tone counts while nobody sings. Its notes are counted, a held one opens up, and a wrong octave is not a note."""
        tune=lambda t:(67,71,74,76)[int(t/.3)%4]
        m=Moments();self.assertLess(self.play(m,6,lambda t:70,tune,90,True)[1],.05)
        m=Moments();self.assertGreater(self.play(m,6,lambda t:70,tune,90,False)[1],.95);self.assertTrue(12<=m.notes<=20,m.notes)
        n=m.notes;self.play(m,2,lambda t:70,lambda t:76+12*(t%.5<.1),90,False,6);self.assertGreater(m.bend,.8);self.assertLessEqual(m.notes-n,1)
        m=Moments();self.assertLess(self.play(m,6,lambda t:70,tune,30,False)[1],.05)
    def test_frame(self):
        """The page gets it with every frame, also from a phone, which does not listen."""
        p=panel();d=media.convert(said());self.assertEqual(p.frame(d,100)['moment'],[0,0,0,.5,0,0])
        for i in range(300):
            p.spectrum.lead=(100+i*.038,800 if i>200 or i%12<8 else 620,0,30);f=p.frame(media.convert(said(stamp=time.time()*1000)),100+i*.038)
        self.assertGreater(f['moment'][0],.9);del p.spectrum.lead;p.frame(d,120)
        self.assertEqual(p.frame(d,121)['moment'][0],0)

class Instruments(unittest.TestCase):
    def report(self,**k):
        """What Band.cs writes: kick, power, snare, power, hat, power, deep, clear, tone, held, grit, clear, tone, plucks, power, width, drums, bright, loud."""
        names='kick kp snare sp hat hp deep clear tone held grit gclear gtone plucks pp wide kit bright loud'.split()
        x=dict(dict.fromkeys(names,0),**k);self.assertEqual(len(names),FIELDS);return [x[n] for n in names]
    def play(self,b,seconds,start=0,**k):
        for i in range(int(seconds/.038)):
            t=start+i*.038;b.hear(t,self.report(**{n:v(i*.038) if callable(v) else v for n,v in k.items()}))
        return b.fields()
    def test_who_plays(self):
        """Each one is there when it is heard and goes when it rests. A piano has no bass, and is no guitar."""
        self.assertEqual([self.play(Band(),4)[i] for i in (0,7,10)],[0,0,0])
        b=Band();f=self.play(b,4,kit=200,kick=lambda t:int(t*2));self.assertEqual((f[0],f[1],f[7],f[10]),(1,7,0,0))
        f=self.play(b,4,4,kit=200,deep=210,clear=190,tone=330);self.assertEqual((f[7],f[8],f[10]),(1,33,0))
        f=self.play(b,5,8,held=130,grit=230,bright=900,gclear=120,gtone=520);self.assertEqual((f[0],f[7],f[10],f[11]),(0,0,1,52))
        f=self.play(Band(),8,deep=160,clear=185,tone=470,held=130,grit=155,bright=130,gclear=150,gtone=600);self.assertEqual((f[7],f[10]),(0,2))
        f=self.play(Band(),4,held=100,grit=218,bright=60,gclear=170,gtone=500);self.assertEqual(f[10],1) # Dull, but dense: a guitar
    def test_notes(self):
        """A new note counts once, one wrong report does not, and a string that is struck again does."""
        b=Band();self.play(b,4,held=130,grit=230,bright=900,gclear=120,gtone=lambda t:520 if t%1<.5 else 570);self.assertEqual(b.high.n,8)
        b=Band();self.play(b,4,held=130,grit=230,bright=900,gclear=120,gtone=lambda t:690 if .5<t%1<.53 else 520);self.assertEqual(b.high.n,1)
        b=Band();self.play(b,4,held=130,grit=230,bright=900,gclear=120,gtone=520,plucks=lambda t:int(t*3));self.assertGreaterEqual(b.high.n,10)
    def test_frame(self):
        """The page gets them until the user turns them off. They stop with the song, and a phone has none."""
        self.addCleanup(lambda:(engine.DATA/'preferences.json').unlink(missing_ok=True))
        p=panel();p.prefs.pop('band',None);d=lambda **k:media.convert(said(stamp=time.time()*1000,**k))
        for i in range(60):p.spectrum.band=(100+i*.038,self.report(kit=200,kick=i//10));f=p.frame(d(),100+i*.038)
        self.assertEqual(f['band'][:2],[1,5]);self.assertEqual(p.frame(d(playing=False),102.3)['band'][0],0)
        self.assertTrue(engine.ACTS.fullmatch('band'));p.command('band',None);self.assertIsNone(p.frame(d(),103)['band']);self.assertIs(engine.Panel().prefs['band'],False)
        p.command('band',None);del p.spectrum.band;self.assertIs(p.frame(d(),104)['band'],False)

def sung(late,seed=4,noise=8):
    """Timed lines at uneven times, and the level of a voice that sings them `late` seconds later."""
    r=random.Random(seed);t=6;lines=[]
    while t<170:lines.append((t,' '.join(['word']*r.randint(2,7))));t+=r.choice((2.4,3.1,3.8,5.2,8.5))
    text='\n'.join('[%02d:%05.2f]%s'%(a//60,a%60,w) for a,w in lines)
    loud=lambda at:600+r.gauss(0,noise*10)+(150 if any(a+late<=at<a+late+.35+.075*len(w) for a,w in lines) else 0)
    return text,loud
class Voice(unittest.TestCase):
    def play(self,p,loud,until=110,**k):
        """The song from the start, faster than it is."""
        for i in range(int(until/.05)):
            now=1000+i*.05;at=i*.05;d=media.convert(said(pos=at,stamp=time.time()*1000,**k))
            p.spectrum.voice=(now-.001,int(loud(at)));p.follow(d,at,now)
            if p.voice.job:p.voice.job.join()
        return d
    def test_matched(self):
        """Lyrics that are off are moved once the voice is clear, and the next time at once. What the user sets wins."""
        for late in 1.6,-2.2:
            text,loud=sung(late);p=panel(text);p.prefs.pop('auto',None);d=media.convert(said(pos=1));p.frame(d,999)
            self.play(p,loud,30);self.assertEqual(p.delay(d),0) # Too early to say.
            p.voice.reset();self.play(p,loud);self.assertAlmostEqual(p.delay(d)/1000,late,delta=.31)
            found=p.delay(d);self.assertEqual(p.frame(d,2000)['row'][11],'Auto %+d ms'%found)
            q=panel(text);q.frame(d,1);self.assertEqual(q.delay(d),found)
            q.command('plus',d);self.assertEqual(q.delay(d),found+100);self.play(q,loud);self.assertEqual(q.delay(d),found+100)
            q.command('reset',d);self.assertEqual(q.delay(d),found) # Back to Auto,
            q.command('reset',d);self.assertEqual(q.delay(d),0);self.play(q,loud);self.assertEqual(q.delay(d),0) # and without it.
            q.command('reset',d);self.assertEqual(q.delay(d),found)
            other=panel(text.replace('[00:06.00]','[00:05.00]'));other.frame(d,1);self.assertEqual(other.delay(d),0) # Other lyrics
            p.prefs.pop('auto');engine.put(p.settings,'{}')
    def test_in_time(self):
        text,loud=sung(.1);p=panel(text);d=media.convert(said(pos=1));p.frame(d,999);self.play(p,loud);self.assertEqual((p.delay(d),p.prefs.get('auto',{})),(0,{}))
    def test_no_voice(self):
        """Nothing moves for a karaoke version, or for the voice of another song."""
        for seed in range(4):
            text,_=sung(0,seed);r=random.Random(seed);_,other=sung(0,seed+50)
            for loud in (lambda at:600+r.gauss(0,80)+100*(at%.5<.1)),other:
                p=panel(text);d=media.convert(said(pos=1));p.frame(d,999);self.play(p,loud);self.assertEqual(p.delay(d),0,seed)

class LongVideo(unittest.TestCase):
    """A video that is longer than the song."""
    def play(self,text,loud,extra,every=lambda at:150,until=175,step=.05):
        f=follow.Follower(Lyrics(text),extra);seen=[]
        for i in range(int(until/step)):at=i*step;f.hear(at,loud(at),every(at));seen.append((at,f.shift(at)))
        return f,seen
    def test_story_first(self):
        """Nothing is shown before Nadi knows where the song is. Then it is right, also when not all that is extra comes first."""
        for late,seed in (20,4),(16,7):
            text,_=sung(0,seed);_,loud=sung(late,seed)
            f,seen=self.play(text,lambda at:loud(at) if at>=late else 400,20,lambda at:150 if at>=late else 20)
            first=next(at for at,s in seen if s is not None);self.assertTrue(late+6<first<late+45,first)
            self.assertTrue(all(abs(s-late)<.5 for _,s in seen if s is not None),{s for _,s in seen});self.assertTrue(f.result())
    def test_scene_in_the_middle(self):
        text,_=sung(0);_,early=sung(10);_,late=sung(35)
        f,seen=self.play(text,lambda at:early(at) if at<90 else 420 if at<115 else late(at),35,lambda at:20 if at<10 or 90<=at<115 else 150)
        self.assertAlmostEqual(dict((round(a,2),s) for a,s in seen)[80.],10,delta=.5);self.assertAlmostEqual(seen[-1][1],35,delta=.5)
        (a,x),(b,y)=f.result();self.assertEqual(a,0);self.assertAlmostEqual(b/1000,115,delta=2);self.assertAlmostEqual((y-x)/1000,25,delta=.6)
    def test_frames(self):
        """No line during the story, the right one after it, and at once the next time. − and + still win."""
        self.addCleanup(lambda:(engine.DATA/'preferences.json').unlink(missing_ok=True))
        text,_=sung(0);_,loud=sung(20);p=panel('[made:200]\n'+text);p.prefs.clear();made=lambda at:media.convert(said(pos=at,duration=220,stamp=time.time()*1000));shown=[]
        for i in range(int(110/.05)):
            at=i*.05;now=1000+at;level=150 if at>=20 else 20
            p.spectrum.levels=lambda now:[level]*24;p.spectrum.voice=(now-.001,int(loud(at) if at>=20 else 400));shown.append((at,p.frame(made(at),now)['row'][10]))
        self.assertFalse([at for at,m in shown if at<26 and m!='BREAK']);self.assertTrue([at for at,m in shown if at<70 and m=='LINE'])
        self.assertAlmostEqual(p.delay(made(100))/1000,20,delta=.5)
        q=panel('[made:200]\n'+text);q.frame(made(1),1);self.assertAlmostEqual(q.delay(made(1))/1000,20,delta=.5)
        found=q.delay(made(1));q.command('plus',made(1));self.assertEqual(q.delay(made(1)),found+100)
        q.command('reset',made(1));self.assertEqual(q.delay(made(1)),found);q.command('reset',made(1));q.frame(made(1),2);self.assertIsNone(q.place(made(1),1))
    def test_recording(self):
        """Lyrics of the album that someone saved under the length of the video are recognised, and so is a video that nobody has timed."""
        lrc=lambda shift:'\n'.join('[00:%02d.00]line %d'%(10+i*4+shift,i) for i in range(8))
        row=lambda n,l,shift=0:dict(id=n,artistName='Band',trackName='Song',duration=l,syncedLyrics=lrc(shift),hasSyncedLyrics=True)
        album=[row(i,200) for i in range(1,4)];made=lambda rows,text='':catalog.recording('Band','Song',260,rows,'',text)
        self.assertEqual(made(album),200);self.assertEqual(made([*album,row(9,260)],lrc(0)),200)
        self.assertEqual(made([*album,row(9,260,11)],lrc(11)),0);self.assertEqual(made([row(1,100)]),0);self.assertEqual(made([row(1,300)]),0)
        f=engine.DATA/'Lyrics'/'x.lrc'
        with patch.object(catalog,'fetch',lambda url,*a:album if 'lrclib' in url else {}):self.assertEqual(catalog.lookup('Band','Song',260,f),'Lyrics saved')
        l=Lyrics(f.read_text(encoding='utf-8'));self.assertEqual((l.made,l.edition,l.artist),(200,catalog.EDITION,'Band'));f.unlink()

class LineEnds(unittest.TestCase):
    TEXT='[00:10.00]One two three\n[00:30.00]Four five six\n[00:33.00]Seven eight nine'
    def shown(self,voice,heard=None):
        p=panel(self.TEXT);out=[]
        for i in range(int(48/.05)):
            at=i*.05;now=100+at;loud=voice(at);p.spectrum.lead=None if loud is None else (now-.001,loud,0,30)
            if heard and i:p.finder.heard=heard;p.finder.parts=[(0.,0.)]
            r=p.frame(media.convert(said(pos=at,stamp=time.time()*1000)),now)['row'];out.append((at,r[3] if r[10]=='LINE' else ''))
        return lambda text:[at for at,t in out if t==text]
    def test_leaves(self):
        """A line goes when its words are done, sooner when no voice is heard, and the last one too."""
        sings=lambda *spans,word=.35:lambda at:800 if any(a<=at<b for a,b in spans) and at%.5<word or at<8 and at%2<1 else 620
        s=self.shown(sings((10,13),(30,36)));a=s('One two three');self.assertTrue(12<a[-1]<14.5,a[-1]);self.assertGreater(s('Four five six')[-1],32.8);self.assertLess(s('Seven eight nine')[-1],37.5)
        self.assertLess(self.shown(lambda at:None)('One two three')[-1],16) # Nadi hears nothing on this PC
        self.assertTrue(14.5<self.shown(sings((10,28),word=9))('One two three')[-1]<31) # A long note
    def test_waits(self):
        """After a rest the first words come with the voice, and at last without it."""
        sings=lambda *spans:lambda at:800 if any(a<=at<b for a,b in spans) or at<8 and at%2<1 else 620
        self.assertAlmostEqual(self.shown(sings((10.9,14)))('One two three')[0],11,delta=.15)
        self.assertAlmostEqual(self.shown(sings((14,15)))('One two three')[0],11.4,delta=.2)
        c=Lyrics(self.TEXT).cues;i=next(i for i,c in enumerate(c) if c.text=='One two three')
        early=self.shown(sings((14,15)),{i:(c[i].start,[0.,.4,.8])})('One two three')[0];self.assertLess(early,c[i].start+.1) # It is known when it is sung.
    def test_word_times(self):
        """Without word times the words spread over the line as people sing, and do not all come at the start."""
        c=Lyrics('[00:10.00]One extraordinary two\n[00:20.00]').cues[0];t=kinetic.starts(c,kinetic.arrange(0,c.text))
        self.assertEqual(t[0],10);self.assertGreater(t[2]-t[1],2*(t[1]-t[0]));self.assertTrue(12.5<t[2]<18)

class Films(unittest.TestCase):
    def test_no_name(self):
        """The names of films and series are not shown and not looked up. Music is never taken for one."""
        film=lambda **k:media.convert(said(**dict(dict(app='Chrome',title='Netflix',artist='netflix.com',duration=6000),**k)))
        for k in ({},dict(title='Some Film | Netflix',artist=''),dict(browser='Netflix',title='S1:E2 Pilot',artist=''),dict(title='Prime Video: Some Film',artist=''),dict(title='Some Film (1999) Full Movie',artist='A Channel'),dict(app='4DF9E0F8.Netflix_mcm4njqhnhss8!Netflix.App',title='Some Film',artist='')):
            d=film(**k);self.assertTrue(d['film'],k);p=panel(None);p.catalog.status=lambda *a:self.fail(a);p.genres.get=lambda a,now:self.fail(a) if a else {}
            f=p.frame(d,100);self.assertEqual((f['row'][0],f['row'][1],f['row'][2],f['track'],f['artist'],f['row'][38+7]),('','','','','',0),k)
            self.assertNotRegex(json.dumps(f),r'(?i)netflix|some film|pilot')
        for k in (dict(title='Best Rock Songs Playlist',artist='A Channel'),dict(title='Band - Song',artist='BandVEVO',duration=200),dict(app='Spotify.exe',title='Netflix',artist='Band',album='X',duration=200),dict(title='Maximum - Song (Official Video)',artist='X',duration=200)):self.assertFalse(film(**k)['film'],k)

class Compilation(unittest.TestCase):
    TEXT='Enjoy!\n00:00 01. First Song - Band\n03:20 02. 99 Problems\n[00:06:40] - 03. Third - Singer\nMail: a@b.c'
    def video(self,**k):return media.convert(said(**dict(dict(title='Best Rock Songs Playlist',artist='Some Channel',duration=800,pos=210),**k)))
    def panel(self,rows):
        p=panel(None);p.setlists.get=lambda d,now:rows
        return p
    ROWS=[[0,200,'Band - Song'],[200,400,'Other - Thing'],[400,800,'Third']]
    def test_list(self):
        self.assertEqual(setlist.listed(self.TEXT),[(0,'First Song - Band'),(200,'99 Problems'),(400,'Third - Singer')])
        self.assertEqual(setlist.listed('1. 00:00:00 - Sesuci\n2. 00:03:58 - Nazam\n0:08:00 - 08:10 7 Rings'),[(0,'Sesuci'),(238,'Nazam'),(480,'7 Rings')])
        self.assertEqual(setlist.listed('Out at 20:30 tonight\n0:00 One\n4:00\nTwo\n8:00 Three'),[(0,'One'),(240,'Two'),(480,'Three')])
    def test_shape(self):
        self.assertEqual(setlist.songs([(0,'A'),(200,'B'),(400,'C')],800),[[0,200,'A'],[200,400,'B'],[400,800,'C']])
        for rows,n in (([(0,'A'),(200,'B')],400),([(0,'Intro'),(10,'Verse'),(30,'Chorus'),(50,'End')],700),([(500,'A'),(700,'B'),(900,'C')],1200)):self.assertEqual(setlist.songs(rows,n),[])
        # A list that stops half way does not name what comes after it.
        self.assertEqual(len(setlist.songs([(0,'A'),(200,'B'),(400,'C')],5000)),2)
    def test_private(self):
        s=setlist.Setlists(engine.DATA/'none')
        self.assertTrue(s.wanted(self.video()))
        for k in (dict(title='How I fixed my car'),dict(duration=300),dict(app='Spotify.exe'),dict(title='Best Rock Songs Live in Concert')):self.assertFalse(s.wanted(self.video(**k)),k)
    def test_which(self):
        row=lambda i,t,l,o:dict(videoRenderer=dict(videoId=i,title=dict(runs=[dict(text=t)]),lengthText=dict(simpleText=l),ownerText=dict(runs=[dict(text=o)])))
        data=dict(x=[row('a'*11,'Best Songs','13:20','Other'),row('b'*11,'Best Songs','1:13:20','Me'),row('c'*11,'Best  songs','13:21','Me')])
        self.assertEqual(setlist.which(data,'Best Songs','Me',800),'c'*11);self.assertEqual(setlist.which(data,'Best Songs','You',800),'')
    def test_part(self):
        p=self.panel(self.ROWS);f=p.frame(self.video(),100);r=f['row']
        self.assertEqual((f['artist'],f['track'],f['duration'],f['place']),('Other','Thing',800,'2 / 3'))
        self.assertTrue(r[8].startswith('3:30   /   13:20'),r[8]);self.assertAlmostEqual(r[9],210/800,2)
        first=p.vid;self.assertEqual(p.frame(self.video(pos=11),101)['track'],'Song');self.assertNotEqual(p.vid,first)
    def test_lyrics_and_offset(self):
        p=panel();p.setlists.get=lambda d,now:[[0,100,'X - Y'],[100,300,'Band - Song'],[300,800,'Z']]
        d=self.video(pos=111);self.assertEqual(p.frame(d,100)['row'][3],'One two three')
        p.command('plus',d);self.assertEqual(p.frame(d,101)['row'][11],'+100 ms')
        self.assertNotIn(d['video'],p.prefs)
        self.assertEqual(p.frame(self.video(pos=11),102)['row'][11],'+0 ms')
    def test_seek_is_whole(self):
        p=self.panel(self.ROWS);got=[]
        with patch.object(engine,'order',lambda **k:got.append(k)):p.command('seek 700',self.video())
        self.assertEqual(got,[{'do':'seek','at':700}])
    def test_waiting(self):
        p=self.panel(None);asked=[];p.catalog.status=lambda *a:asked.append(a) or 'asked'
        self.assertIn('Finding the songs',p.draw(self.video(),100)[4]);self.assertFalse(asked)
        # The name of the whole video is no artist to ask about.
        p.genres.get=lambda *a:self.fail(a);p.frame(self.video(title='Best Songs - Rock Playlist'),100.5)
        p.setlists.get=lambda d,now:[];self.assertEqual(p.draw(self.video(),101)[4],'asked')
    def test_next_is_early(self):
        p=self.panel(self.ROWS);asked=[];p.catalog.status=lambda a,t,d,now:asked.append(t) or 'asked'
        p.frame(self.video(pos=210),100);p.frame(self.video(pos=390),101);self.assertEqual(asked,['Thing','Third'])
    def test_kept(self):
        s=setlist.Setlists(engine.DATA/'Setlists');d=self.video();calls=[]
        with patch.object(setlist,'lookup',lambda *a:calls.append(a) or self.ROWS):
            self.assertIsNone(s.get(d,10));self.assertIsNone(s.get(d,12))
            for i in range(100):
                if s.busy is None:break
                time.sleep(.01)
            self.assertEqual(s.get(d,13),self.ROWS)
        self.assertEqual(calls,[('Best Rock Songs Playlist','Some Channel',800)])
        self.assertEqual(setlist.Setlists(engine.DATA/'Setlists').get(d,1),self.ROWS)
    def test_performer(self):
        row=lambda a,l=200,text='one two three four',t='Home':dict(artistName=a,trackName=t,duration=l,syncedLyrics='[00:01.00]'+text)
        who=lambda rows,hint='':catalog.performer('Home',200,rows,hint)
        self.assertEqual(who([row('A'),row('A'),row('B')]),'A')
        self.assertEqual(who([row('A'),row('B',text='five six seven eight')]),'')
        self.assertEqual(who([row('A'),row('A'),row('B',text='five six seven eight')],'Best Songs of B Full Album'),'B')
        self.assertEqual(who([row('A',l=230),row('A',t='Homes')]),'')
    def test_voice_per_song(self):
        """The timing that Nadi finds by listening belongs to the song, not to the whole video."""
        self.addCleanup(lambda:(engine.DATA/'preferences.json').unlink(missing_ok=True))
        p=panel();p.prefs.clear();p.setlists.get=lambda d,now:[[0,100,'X - Y'],[100,300,'Band - Song'],[300,800,'Z']]
        d=self.video(pos=111);p.frame(d,100);key=p.vid
        with patch.object(p.voice,'check',lambda l:1500):p.spectrum.voice=(101,500);p.frame(self.video(pos=112),101)
        self.assertEqual(list(p.prefs['auto']),[key]);self.assertNotEqual(key,d['video'])
        f=p.frame(self.video(pos=112),102);self.assertEqual(f['row'][11],'Auto +1500 ms')
        p.spectrum.voice=None;self.assertEqual(p.frame(self.video(pos=11),103)['row'][11],'+0 ms')
        self.assertFalse(p.voice.sums)

class Fonts(unittest.TestCase):
    def test_other_pc(self):
        s=kinetic.substitute(dict(font='Tw Cen MT',file='TCB_____.TTF',thinfile='TCM_____.TTF'),lambda f:False)
        self.assertEqual((s['font'],s['thin']),('Segoe UI','Segoe UI Light'))

class Server(unittest.TestCase):
    def test_access(self):
        server=engine.ThreadingHTTPServer(('127.0.0.1',0),engine.Handler)
        server.panel=engine.Panel();server.stage=engine.Stage();server.closing=False
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base='http://127.0.0.1:%d'%server.server_address[1]
        def ask(path,body=None,**h):
            try:
                with urllib.request.urlopen(urllib.request.Request(base+path,body,{k.replace('_','-'):v for k,v in h.items()}),timeout=3) as r:return r.status
            except urllib.error.HTTPError as e:return e.code
        self.assertEqual(ask('/?view=widget'),200);self.assertEqual(ask('/styles.txt'),200);self.assertEqual(ask('/worlds.js'),200);self.assertEqual(ask('/engine.py'),404)
        self.assertEqual(ask('/',Origin='https://evil.example'),403);self.assertEqual(ask('/',Host='evil.example'),403)
        self.assertEqual(ask('/act',b'next',X_Nadi='1'),204);self.assertEqual(server.panel.asked,['next'])
        for body,h in ((b'next',{}),(b'next',dict(X_Nadi='1',Origin='https://evil.example')),(b'format c',dict(X_Nadi='1')),(b'x'*99,dict(X_Nadi='1'))):
            self.assertEqual(ask('/act',body,**h),403)
        server.shutdown();server.server_close()
    def test_input_ends(self):
        box=engine.Inbox(io.BytesIO(b'nonsense\n[]\n'+json.dumps(dict(media=said())).encode()+b'\n'),lambda n:False)
        time.sleep(.2);self.assertFalse(box.open);self.assertEqual(box.media['app'],'Edge')
if __name__=='__main__':unittest.main()
