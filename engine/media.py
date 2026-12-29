"""Turns what Windows says about the playing media into what the rest of Nadi works with."""
import base64, hashlib, re, unicodedata
from catalog import MIX, SONG, canonical

# The window names the browsers that Windows lists. These are the ones from the Store and portable copies, which are not on that list.
BROWSER=re.compile(r'(?i)edge|chrom|firefox|mozilla|brave|opera|vivaldi|thebrowsercompany|librewolf|waterfox|floorp|thorium|duckduckgo|yandex|maxthon|palemoon|seamonkey|browser|308046B0AF4A39CB')
NAMES=(('msedge','Edge'),('edge','Edge'),('chrome','Chrome'),('firefox','Firefox'),('308046b0af4a39cb','Firefox'),('spotify','Spotify'),
    ('applemusic','Apple Music'),('itunes','iTunes'),('zunemusic','Media Player'),('brave','Brave'),('opera','Opera'),('vivaldi','Vivaldi'),('vlc','VLC'),('tidal','TIDAL'))
# "- Remastered 2011" and the like name the same recording.
EDITION=re.compile(r'(?i)\s+-\s+(?:(?:\d{4}\s+)?(?:digital(?:ly)?\s+)?remaster(?:ed)?(?:\s+(?:version|\d{4}))*|(?:single|album|original|mono|stereo)\s+(?:version|mix)|bonus track)\s*$')
OWNER=re.compile(r'(?i)(?:\s+-\s+topic|(?<=\w)vevo)$')

# Films and series are nobody's business: their names are not shown and not looked up.
CINEMA=re.compile(r'(?i)netflix|disney ?(?:\+|plus)|prime ?video|hotstar|\bhbo\b|\bhulu\b|\bviu\b|\biq(?:iyi|\.com)?$|\biqiyi|\bwetv\b|crunchyroll|\btonton\b|astro ?go|\bsooka\b|paramount ?(?:\+|plus)|peacock ?tv|tv\.apple|apple ?tv|\bmubi\b|\bvidio\b|\bplex\b|zunevideo')
LONG=40*60 # Seconds. A video of this length that does not speak of music is a film or a talk.
def film(app,browser,title,artist,album,duration):
    """browser: the extension puts the name of the site here. Where a page tells no artist, browsers put its address there."""
    if any(CINEMA.search(x) for x in (app,browser)) or not album and re.fullmatch(r'[\w-]+(?:\.[\w-]+)+',artist) and CINEMA.search(artist):return True
    if re.fullmatch(r'(?i)netflix|(?:.+\s[|–—-]\s|)(?:netflix(?:\s.*)?|disney\+.*|prime video|viu|iq\.com|hbo max|max)|prime video:.*',title) and not album:return True
    return duration>=LONG and not album and not MIX.search(title) and not SONG.search(title)

def app_name(app):
    low=app.casefold()
    return next((n for k,n in NAMES if k in low),re.split(r'[\\/!]',app)[-1].removesuffix('.exe')[:24] or 'Player')

def flat(text,size=200):
    return ' '.join(''.join(c for c in str(text or '') if unicodedata.category(c) not in ('Cf','Cc')).split())[:size]

def heading(app,title,artist,album,known=lambda name:False,browser=False):
    """'Artist - Song'. The name of a channel is only an artist when something says so:
    the titles of other videos are then never sent to a lyrics service."""
    title,artist=flat(title),flat(artist)
    if not title:return ''
    browser=browser or bool(BROWSER.search(app))
    if artist and (album or not browser):
        title=EDITION.sub('',title)
        # A dash separates artist and song later, so the song must not have one of its own.
        head,*rest=re.split(r'\s+[-–—]\s+',title)
        return artist+' - '+head+''.join(' (%s)'%r for r in rest)
    if re.search(r'\s[-–—]\s',title) or not artist:return title
    owner=OWNER.sub('',artist)
    return owner+' - '+title if owner!=artist or SONG.search(title) or known(canonical(artist)) else title

def number(value,top=1e14):
    return float(value) if type(value) in (int,float) and 0<=value<top else 0.

def convert(m,known=lambda name:False):
    """A message of the window, or None when nothing is open. The key stands for the song, so that its settings come back."""
    if not isinstance(m,dict):return None
    app,browser=flat(m.get('app'),200),flat(m.get('browser'),40)
    title=heading(app,m.get('title'),m.get('artist'),m.get('album'),known,bool(browser))
    if not title:return None
    duration=number(m.get('duration'),86400)
    key=base64.urlsafe_b64encode(hashlib.sha256(title.casefold().encode()).digest())[:11].decode()
    seen=film(app,browser,flat(m.get('title')),flat(m.get('artist')),flat(m.get('album')),duration)
    if seen:title=''
    return dict(film=seen,video=key,title=title,name='' if seen else re.sub(r'\s+-\s+YouTube(?: Music)?$','',flat(m.get('title'))),channel=flat(m.get('artist')),web=bool(browser or BROWSER.search(app)),app='' if seen else browser.removeprefix('Microsoft ').removeprefix('Google ').removeprefix('Mozilla ') or app_name(app),ad=False,running=bool(m.get('playing')),paused=not m.get('playing'),
        pos=min(number(m.get('pos')),duration or 1e9),duration=duration,rate=min(16,number(m.get('rate'))) or 1.,stamp=number(m.get('stamp')),
        seek=bool(m.get('seek')) and duration>0)
