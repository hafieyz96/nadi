'use strict';
// In the tab where the user clicked: tells which song plays and where it is, and presses the buttons of the player.
// It runs again after every page load; the newest one works.
(()=>{
self.nadiStop?.();
const $=q=>q?document.querySelector(q):null,site=location.hostname.replace(/^(www|open|music|listen|play|web)\./,'');
// Players that hide their sound element, or whose buttons have no plain name. Times are read from what the page shows.
const SITES={
  'music.youtube.com':{name:'YouTube Music',next:'ytmusic-player-bar .next-button',previous:'ytmusic-player-bar .previous-button'},
  'www.youtube.com':{name:'YouTube',next:'.ytp-next-button',previous:'.ytp-prev-button',ad:'.html5-video-player.ad-showing'},
  'open.spotify.com':{name:'Spotify',next:'[data-testid=control-button-skip-forward]',previous:'[data-testid=control-button-skip-back]',toggle:'[data-testid=control-button-playpause]',at:'[data-testid=playback-position]',length:'[data-testid=playback-duration]'},
  'soundcloud.com':{name:'SoundCloud',next:'.skipControl__next',previous:'.skipControl__previous',toggle:'.playControl',at:'.playbackTimeline__timePassed [aria-hidden]',length:'.playbackTimeline__duration [aria-hidden]'},
  'music.apple.com':{name:'Apple Music'},'www.deezer.com':{name:'Deezer'},'listen.tidal.com':{name:'TIDAL'},
};
const here=SITES[location.hostname]||{name:site.split('.').slice(-2,-1).join('').replace(/^./,c=>c.toUpperCase())||site};
const NEXT=/^(next|skip)( track| song)?\b|^(seterusnya|lagu seterusnya)$/i,BACK=/^prev(ious)?( track| song)?\b|^(sebelumnya|lagu sebelumnya)$/i;
const named=re=>[...document.querySelectorAll('button,[role=button]')].find(b=>re.test(b.ariaLabel||b.title||''));
const seconds=t=>/^-?\d+(:\d\d){1,2}$/.test(t=(t||'').trim())?t.replace('-','').split(':').reduce((a,b)=>a*60+ +b,0):null;
/** The sound or video that plays. Of several, one that is heard and long comes first: covers and previews are short and mute. */
function media(){
  const all=[...document.querySelectorAll('video,audio')].filter(m=>m.readyState>0&&(m.duration>0));
  const worth=m=>(m.paused?0:4)+(m.muted||!m.volume?0:2)+(m.duration>30?1:0);
  return all.sort((a,b)=>worth(b)-worth(a))[0]||null;
}
let shown='',turned=0; // The time on the page has no parts of a second. They are counted from when it changes.
function look(){
  const about=navigator.mediaSession?.metadata,m=media(),base={app:'browser',browser:here.name,title:about?.title||document.title,artist:about?.artist||'',album:about?.album||'',stamp:Date.now()};
  if($(here.ad))return null; // An advertisement is no song.
  if(m){
    const length=isFinite(m.duration)?m.duration:0;
    return {...base,playing:!m.paused&&!m.ended&&m.readyState>2,rate:m.playbackRate,pos:m.currentTime,duration:length,seek:length>0};
  }
  const text=$(here.at)?.textContent,at=seconds(text),length=seconds($(here.length)?.textContent);
  if(!about||at===null)return null;
  if(text!==shown){shown=text;turned=performance.now()}
  const since=(performance.now()-turned)/1000,label=$(here.toggle)?.ariaLabel||'',playing=/pause|jeda/i.test(label)||!/^play|^main/i.test(label)&&since<1.6;
  // Some players show the time that is left in place of the length.
  return {...base,playing,rate:1,pos:at+(playing?Math.min(since,1):0),duration:/^\s*-/.test($(here.length)?.textContent)?at+length:length||0,seek:false};
}
function order({do:what,at}){
  const m=media();
  if(what==='toggle'){const b=$(here.toggle);if(m&&!b)m.paused?m.play().catch(()=>0):m.pause();else(b||named(/^(play|pause)\b/i))?.click()}
  else if(what==='next')($(here.next)||named(NEXT))?.click();
  else if(what==='previous')($(here.previous)||named(BACK))?.click();
  else if(what==='seek'&&m)m.currentTime=at;
  setTimeout(tell,60);
}
let port=null,sent='',when=0,over=false;
function connect(){
  if(over)return;
  try{port=chrome.runtime.connect({name:'player'})}catch{return self.nadiStop()} // The extension is gone.
  port.onMessage.addListener(order);port.onDisconnect.addListener(()=>{port=null;sent='';setTimeout(connect,300)});tell();
}
function tell(){
  if(!port)return;
  const d=look(),key=JSON.stringify(d&&[d.title,d.artist,d.album,d.playing,d.rate,Math.round(d.duration),Math.round((d.pos-(d.playing?d.stamp/1000*d.rate:0))*8)]);
  if(key===sent&&Date.now()-when<900)return;
  sent=key;when=Date.now();try{port.postMessage({media:d})}catch{}
}
const EVENTS=['play','playing','pause','seeked','ratechange','loadedmetadata','ended','waiting'];
for(const e of EVENTS)document.addEventListener(e,tell,true);
const clock=setInterval(tell,here.at?50:200); // Often, to see the moment when a second on the page changes
self.nadiStop=()=>{over=true;clearInterval(clock);for(const e of EVENTS)document.removeEventListener(e,tell,true);port?.disconnect();self.nadiStop=null};
connect();
})();
