"""Offline tests of the engine. No network, no sound and no player."""
import io,json,os,random,sys,tempfile,threading,time,unittest,urllib.error,urllib.request
from pathlib import Path
os.environ['NADI_DATA']=tempfile.mkdtemp(prefix='nadi-test-')
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'engine'))
from unittest.mock import patch
import catalog,engine,kinetic,media,setlist,sound,voice
from sound import Hits,Shape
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
        self.assertEqual(len(kinetic.STYLES),23)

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
        self.assertEqual(ask('/?view=widget'),200);self.assertEqual(ask('/styles.txt'),200);self.assertEqual(ask('/engine.py'),404)
        self.assertEqual(ask('/',Origin='https://evil.example'),403);self.assertEqual(ask('/',Host='evil.example'),403)
        self.assertEqual(ask('/act',b'next',X_Nadi='1'),204);self.assertEqual(server.panel.asked,['next'])
        for body,h in ((b'next',{}),(b'next',dict(X_Nadi='1',Origin='https://evil.example')),(b'format c',dict(X_Nadi='1')),(b'x'*99,dict(X_Nadi='1'))):
            self.assertEqual(ask('/act',body,**h),403)
        server.shutdown();server.server_close()
    def test_input_ends(self):
        box=engine.Inbox(io.BytesIO(b'nonsense\n[]\n'+json.dumps(dict(media=said())).encode()+b'\n'),lambda n:False)
        time.sleep(.2);self.assertFalse(box.open);self.assertEqual(box.media['app'],'Edge')
if __name__=='__main__':unittest.main()
