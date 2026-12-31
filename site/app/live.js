'use strict';
// Joins the page of the app to a browser: the engine runs in worker.js, and the music comes from the Nadi extension,
// or from a tab whose sound the visitor shares. Without the extension nobody tells which song plays, so there are no lyrics.
const Live=(()=>{
const STORE=''; // The address of the extension in the Chrome Web Store, once it is there.
const FALL={'Tw Cen MT Condensed':'Barlow','Agency FB':'Barlow','Perpetua Titling MT':'Cinzel'};
const able='Suspending' in WebAssembly&&!matchMedia('(pointer:coarse) and (hover:none)').matches;
let worker=null,ready=false,failed=false,extension=false,joined=false,shared=null,hearing=null,note='',awake=null;

// ---- the panel that helps to connect
const box=document.createElement('div');box.id='connect';
box.innerHTML=`<a class="home" href="./"><img src="img/nadi.png" width="36" height="36" alt="">Nadi</a><div class="in"><h1>Live view</h1><p class="note" role="status"></p>
<div data-for="none"><p>Nadi draws your music right here, with nothing to install on your PC.</p>
<button class="big" id="share" type="button">Share a tab’s sound</button><p>Choose the tab with your music and keep “Also share tab audio” on. You get the visualizer, without lyrics.</p>
<section><p><b>For lyrics you need the Nadi extension.</b> A web page cannot see which song plays in another tab. The extension tells it. <span id="store"></span></p></section></div>
<div data-for="extension"><ol><li><span>Open your music in another tab, such as YouTube or Spotify, and press play.</span></li><li><span>In that tab, click the Nadi icon <img src="img/nadi.png" alt=""> in the toolbar. If you do not see it, look behind the puzzle piece.</span></li></ol><p>Nadi hears only the tab where you click.</p></div>
<div data-for="unable"><p>The live view needs Chrome or Edge on a computer, version 137 or newer. On this device, see <a href="./">what Nadi looks like</a>.</p></div>
<div data-for="failed"><p>Nadi could not start. Load this page again. If that does not help, <a href="https://github.com/hafieyz96/nadi/issues">tell us</a>.</p></div></div>`;
document.body.append(box);
if(STORE)$('store').innerHTML=`<br><a class="big" href="${STORE}">Add the extension</a>`;else $('store').textContent='It is not in the Chrome Web Store yet.';
function show_(){
  const need=!able?'unable':failed?'failed':joined||shared?'':extension?'extension':'none';
  document.body.classList.toggle('connecting',!!need);box.querySelector('.note').textContent=need==='none'||need==='extension'?note:'';
  for(const e of box.querySelectorAll('[data-for]'))e.hidden=e.dataset.for!==need;
}
function wake(on){ // The screen stays on while music plays.
  if(on&&!awake&&!document.hidden){awake=navigator.wakeLock?.request('screen').then(l=>{l.onrelease=()=>{awake=null};return l}).catch(()=>null)}
  else if(!on&&awake){awake.then(l=>l?.release());awake=null}
}

// ---- the engine
const has=name=>{const c=document.createElement('canvas').getContext('2d'),w=f=>{c.font='700 80px '+f;return c.measureText('mmMWQgil147').width};return ['monospace','serif'].some(f=>w(`"${name}",${f}`)!==w(f))};
/** Styles.txt with fonts that this computer has. "file" is the font that kinetic.py measures with. */
function dressed(){
  const got=new Map(),there=n=>got.get(n)??(got.set(n,n.startsWith('Nadi ')||has(n)),got.get(n));
  return STYLES.trim().split('\n').map(line=>{
    const s=Object.fromEntries(line.split('\t').map(p=>[p.slice(0,p.indexOf('=')),p.slice(p.indexOf('=')+1)]));
    if(!there(s.font)||!there(s.thin)){
      s.font=s.thin=FALL[s.font]||'Outfit';s.weight=String(Math.max(700,+s.weight));s.thinweight=s.font==='Cinzel'?'400':'300';
    }
    s.file=s.font+'|'+s.weight;s.thinfile=s.thin+'|'+s.thinweight;return Object.entries(s).map(p=>p.join('=')).join('\t');
  }).join('\n')+'\n';
}
const FONTS=[['Outfit','fonts/outfit.woff2','100 900'],['Cinzel','fonts/cinzel.woff2','400 900'],['Barlow','fonts/barlow-300.woff2','300'],['Barlow','fonts/barlow-800.woff2','700 900'],...OWN];
const calls=new Map();let count=0; // Web requests that the extension makes for the engine
async function ask(url){
  // These two answer any web page. The others only answer the extension.
  if(/^https:\/\/(lrclib\.net|musicbrainz\.org)\//.test(url)){
    const r=await fetch(url,{credentials:'omit',headers:{Accept:'application/json'}});
    return [r.status,(r.headers.get('content-type')||''),r.headers.get('retry-after')||'',new Uint8Array(await r.arrayBuffer())];
  }
  if(!extension)return [0,'','',new Uint8Array()];
  const id=++count,got=await new Promise(done=>{calls.set(id,done);tell({fetch:id,url});setTimeout(()=>done(null),20000)});calls.delete(id);
  return got?[got.status,got.kind,got.retry,new TextEncoder().encode(got.text)]:[0,'','',new Uint8Array()];
}
function start(){
  if(worker||!able)return;
  const styles=dressed();wear(styles);
  Promise.all(['300 20px Outfit','800 20px Outfit','400 20px Cinzel','700 20px Cinzel','300 20px Barlow','800 20px Barlow','17px "Nadi Icons"'].map(f=>document.fonts.load(f))).then(()=>sprites.clear()).catch(()=>0);
  worker=new Worker('app/worker.js',{type:'module'});
  worker.onmessage=async({data:m})=>{
    if(m.frame){events.onmessage({data:m.frame});wake(!!st&&!st.paused&&!st.idle)}
    else if(m.fetch){let got;try{got=await ask(m.url)}catch{got=[0,'','',new Uint8Array()]}worker.postMessage({answer:m.fetch,got})}
    else if(m.order)tell(m.order);
    else if(m.ready)ready=true;
    else if(m.failed){failed=true;show_()}
  };
  worker.onerror=()=>{if(!ready){failed=true;show_()}};
  worker.postMessage({start:{styles,fonts:FONTS}});
}
const give=m=>worker?.postMessage(m);

// ---- the extension. bridge.js of the extension passes these on.
const tell=m=>postMessage({to:'nadi-extension',...m},location.origin);
addEventListener('message',e=>{
  const m=e.data;if(e.source!==window||e.origin!==location.origin||m?.from!=='nadi-extension')return;
  if(m.report){if(joined)give({report:m.report})}
  else if('media' in m){if(joined)give({media:m.media})}
  else if(m.answer)calls.get(m.answer)?.(m);
  else if('extension' in m){extension=m.extension;if(!extension)joined=false;else start();show_()}
  else if('joined' in m){joined=m.joined;note=m.note||'';if(joined){stop();start()}else{give({media:null});if(document.fullscreenElement)document.exitFullscreen()}show_()}
});
tell({hello:true});

// ---- without the extension: the sound of a tab that the visitor shares
function stop(){if(!shared)return;const s=shared;shared=null;s.stream.getTracks().forEach(t=>t.stop());s.context.close();show_()}
$('share').onclick=async()=>{
  note='';show_();let stream;
  try{stream=await navigator.mediaDevices.getDisplayMedia({video:true,audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false,channelCount:2,suppressLocalAudioPlayback:false},systemAudio:'include',selfBrowserSurface:'exclude',surfaceSwitching:'include'})}
  catch(e){if(e.name!=='NotAllowedError'){note='This browser did not share any sound.';show_()}return}
  const [track]=stream.getAudioTracks();
  if(!track){stream.getTracks().forEach(t=>t.stop());note='That had no sound. Choose a tab, and keep “Also share tab audio” on.';return show_()}
  start();
  const context=new AudioContext({sampleRate:44100});await context.audioWorklet.addModule('app/collect.js');
  const node=new AudioWorkletNode(context,'nadi-ear',{numberOfOutputs:0});context.createMediaStreamSource(new MediaStream([track])).connect(node);
  if(!hearing){hearing=new Worker('app/hearing.js');hearing.onmessage=e=>{if(shared)give({report:e.data})}}
  node.port.onmessage=e=>hearing.postMessage(e.data);
  for(const t of stream.getTracks())t.onended=()=>{note='The sharing has ended.';stop()};
  shared={stream,context};show_();
};

// ---- the window
const full=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen().catch(()=>0);
function sign(){const on=!!document.fullscreenElement,b=$('leave');b.textContent=on?'\uE73F':'\uE740';b.title=b.ariaLabel=on?'Leave full screen (F)':'Full screen (F)'}
document.addEventListener('fullscreenchange',sign);sign();show_();
$('leave').onclick=cv.ondblclick=full;
addEventListener('keydown',e=>{
  // While the visitor reads how to connect, the keys do nothing to the player.
  if(document.body.classList.contains('connecting'))e.stopImmediatePropagation();
  else if(e.key.toLowerCase()==='f'&&!e.ctrlKey&&!e.altKey&&!e.metaKey){full();e.stopImmediatePropagation()}
},true);
return {act(what){give({act:what})},host(m){if(m==='back'&&document.fullscreenElement)document.exitFullscreen()}};
})();
