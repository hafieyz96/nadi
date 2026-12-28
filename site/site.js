'use strict';
{
const $=id=>document.getElementById(id),calm=matchMedia('(prefers-reduced-motion:reduce)'),clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
const box=$('nadi'),stage=$('stage'),LEVELS=['Lowest','Low','Medium','Hard','Hardcore'];
// Each part of the song: its style, how the words move, its energy and what is sung. One line lasts two bars.
const ACTS=[
  {name:'Intro',style:1,move:'pulse',energy:3,lines:['Turn it up','Every beat moves the words','Feel it hit','Lyrics that move with your music']},
  {name:'Beat',style:15,move:'slam',energy:3,lines:['Hit it','Feel the kick','Hear the snare','Now you play']},
  {name:'Band',style:17,move:'wave',energy:2,small:true,lines:['Here comes the bass','Guitar on the right','Now the keys','Play along']},
  {name:'Solo',style:13,move:'flow',energy:3,lines:[]},
  {name:'Scream',style:21,move:'pulse',energy:4,lines:['Take a breath','Hold it in','Get ready','Let it out']},
  {name:'Styles',style:2,move:'flow',energy:3,chorus:true,lines:['Change the mood','Pick a look','Make it yours','Turn it up again']},
];
let act=0,own=0,level=3,ready=false,started=0,screaming=0,cries=0,shownPart=-1,look=0;
const n={beat:0,kicks:0,snares:0,drops:0},band=[1,0,0,0,0,0,0,1,45,0,1,57,0,.8,.7];let kickPower=1,snarePower=1,pitch=.5,notes=0,bend=0,bendTill=0,beatAt=-9,pushed=0;

// ---- the style
function wear(i){
  if(look===i)return;look=i;const L=LOOKS[i-1],css=document.documentElement.style;
  css.setProperty('--sky',`rgb(${L.bg})`);css.setProperty('--sign',`rgb(${L.ink})`); // Only the picture and what lies on it. The page keeps the colours of the icon.
  for(const b of $('styles').children)b.setAttribute('aria-pressed',String(+b.dataset.i===own));
}
// ---- what plays now goes to Nadi
const send=m=>box.contentWindow.postMessage(m,'*');
function happen({type,a},t){
  Music.feel(type,type==='kick'||type==='snare'||type==='hat'||type==='crash'?a[0]:1);
  if(type==='part'){shownPart=a[0];started=t}
  else if(type==='kick'){n.kicks++;kickPower=a[0];band[1]++;band[2]=a[0];if(a[0]>.9){n.beat++;beatAt=t}}
  else if(type==='snare'){n.snares++;snarePower=a[0];band[3]++;band[4]=a[0]}
  else if(type==='hat'){band[5]++;band[6]=Math.min(.7,a[0])}
  else if(type==='crash'){band[5]++;band[6]=1}
  else if(type==='drop')n.drops++;
  else if(type==='bass'){band[8]=a[0];band[9]++}
  else if(type==='guitar'){band[10]=1;band[11]=a[0]<52?a[0]:a[0]-12;band[12]++;band[14]=a[2]?.8:.1}
  else if(type==='keys'){band[10]=2;band[11]=a[0];band[12]++}
  else if(type==='lead'){pitch=clamp((a[0]-66)/22);notes++;bend=a[2]?1:0;bendTill=t+a[1]}
}
function frame(){
  requestAnimationFrame(frame);
  Music.run();const t=Music.now()-Music.late;
  for(let i=0;i<Music.told.length;){if(Music.told[i].t<=t){happen(Music.told[i],t);Music.told.splice(i,1)}else i++}
  const levels=Music.hear(),A=ACTS[Math.max(0,shownPart)],style=own||A.style;wear(style);
  if(ready&&onStage){
    const bar=Math.floor((t-started)/Music.BAR),i=Math.floor(bar/2),from=started+i*2*Music.BAR,B=Music.BEAT;let line=null;
    if(screaming)line={text:'SCREAM',at:[screaming],till:screaming+20,end:screaming+20,tall:214};
    else if(A.lines.length&&t>=started){const text=A.lines[i%A.lines.length],count=text.split(' ').length,gap=count>5?1:count<3?2:1;line={text,at:Array.from({length:count},(_,k)=>from+k*gap*B),till:from+(count+1)*gap*B,end:from+2*Music.BAR,tall:A.small?120:214}}
    const cry=screaming?1:0,solo=shownPart===3?1:0,heat=[.15,.35,.6,.85,1.15][level];
    send({now:{style,pos:t,rate:Music.playing?1:0,kind:i%5,mode:line?'WORD':'BREAK',bands:Array.from(levels,v=>Math.round(v*255)),motion:!calm.matches,line,
      beat:n.beat,strength:1,move:A.move,play:A.move,chorus:!!A.chorus||shownPart===0&&i%4===3,note:solo?pitch*2-1:levels[14]-.4,swell:levels[10]-.3,
      animate:calm.matches?'lowest':'auto',level:calm.matches?0:level,impact:calm.matches?.1:heat,kicks:n.kicks,kickPower,snares:n.snares,snarePower,drops:n.drops,
      paused:!Music.playing,idle:Music.playing?'':'pause',moment:[cry,cries,solo,pitch,notes,solo&&t<bendTill?bend:0],band:shownPart===2||shownPart===1?[1,...band.slice(1,7),+(shownPart===2),band[8],band[9],shownPart===2?band[10]:0,...band.slice(11)]:null}});
  }
  dance(levels,t);glide();
}
// ---- the rest of the page moves with the same beat
const meter=[...document.querySelectorAll('.meter i')],letters=$('letters'),wave=$('wave'),ink=wave.getContext('2d'),line=new Float32Array(1024),throbs=[...document.querySelectorAll('.throb,.big,.widget img,.screen')];
letters.innerHTML=[...'NADI'].map((c,i)=>`<button type="button" aria-label="Play note ${i+1}"><span>${c}</span></button>`).join('');
const spans=[...letters.querySelectorAll('span')];let waveOn=false,footOn=false,pull=null;
function dance(v,t){
  const hop=calm.matches||!Music.playing?0:Math.exp(-Math.max(0,t-beatAt)*7);
  meter.forEach((e,i)=>e.style.transform=`scaleY(${(.18+.82*(Music.sound?v[i*6+1]:0)).toFixed(2)})`);
  const size=`scale(${(1+.022*hop).toFixed(4)})`;for(const e of throbs)e.style.transform=size;
  if(footOn&&!calm.matches)spans.forEach((e,i)=>{e.style.transform=`scaleY(${(.55+.5*Math.max(v[i*5+1],v[i*5+3])).toFixed(3)})`});
  if(waveOn){
    const W=wave.width,H=wave.height;ink.clearRect(0,0,W,H);Music.wave(line);const c=getComputedStyle(wave).color,bars=calm.matches?0:1;ink.fillStyle=ink.strokeStyle=c;
    const count=Math.round(W/22);for(let i=0;i<count;i++){const u=i/(count-1),f=Math.abs(u*2-1)*22,l=v[Math.floor(f)]*bars,near=pull===null?0:Math.exp(-(((u-pull)*9)**2)),h=H*(.04+.8*Math.min(1,l*.85+near*.5));ink.fillRect(i*W/count+3,(H-h)/2,W/count-6,h)}
  }
}
const seen=new IntersectionObserver(all=>{for(const e of all){if(e.target===wave)waveOn=e.isIntersecting;else footOn=e.isIntersecting}});seen.observe(wave);seen.observe(letters);
const fit=new ResizeObserver(()=>{wave.width=wave.clientWidth;wave.height=wave.clientHeight});fit.observe(wave);
wave.onpointermove=e=>{pull=e.offsetX/wave.clientWidth};wave.onpointerleave=()=>{pull=null};
letters.querySelectorAll('button').forEach((b,i)=>{b.onpointerenter=()=>hit('keys',[57,64,69,76][i],.7);b.onclick=()=>hit('guitar',[45,48,50,52][i],.6,true)});

// ---- scrolling goes through the parts of the song
const show=$('show'),pin=show.firstElementChild,parts=[...$('acts').children],REST=.3;let onStage=true,step=1,end=1,sway=0,at=0,drawn=-1,ticked=0;
// The sizes come from the pinned screen, not from innerHeight, which jumps when a phone hides its address bar.
function measure(){
  end=show.offsetHeight-pin.offsetHeight;step=end/(ACTS.length-1+REST);
  const free=$('acts').clientHeight-Math.max(...parts.map(p=>{const r=[...p.children].map(c=>c.getBoundingClientRect());return Math.max(...r.map(q=>q.bottom))-Math.min(...r.map(q=>q.top))}));
  sway=clamp(free,10,120);drawn=-1;scrolled();
}
// The words and the bar follow every bit of scrolling, a little softened, so a mouse wheel does not make them jump.
function glide(){
  const now=performance.now(),to=clamp((scrollY-show.offsetTop)/step,0,ACTS.length-1+REST),soft=calm.matches?1:1-Math.exp(-(now-ticked)/70);ticked=now;
  at+=(to-at)*soft;if(Math.abs(to-at)<.001)at=to;if(at===drawn)return;drawn=at;
  parts.forEach((p,k)=>{p.style.transform=calm.matches?'none':`translateY(${(clamp(k-at,-.5,.5)*sway).toFixed(1)}px)`});
  [...$('song').children].forEach((b,k)=>b.style.setProperty('--done',clamp(at-k+.5).toFixed(3)));
  const i=clamp(Math.round(at),0,ACTS.length-1);if(i!==act)setAct(i);
}
$('song').innerHTML=ACTS.map((a,i)=>`<button type="button" data-i="${i}">${a.name}</button>`).join('');
$('song').onclick=e=>{const i=e.target.dataset.i;if(i)scrollTo({top:show.offsetTop+i*step,behavior:calm.matches?'auto':'smooth'})};
function setAct(i){
  act=i;Music.want=i;if(!setAct.hand){level=ACTS[i].energy;tell()}
  parts.forEach((p,k)=>{p.inert=k!==i;p.classList.toggle('on',k===i)});
  [...$('song').children].forEach((b,k)=>{if(k===i)b.setAttribute('aria-current','true');else b.removeAttribute('aria-current')});
  if(i!==4)scream(false);if(i!==3)Music.mine=null;
}
function scrolled(){
  const y=scrollY-show.offsetTop,P=pin.offsetHeight,far=y>end+P*.4;if(far!==scrolled.far){scrolled.far=far;Music.far=far}
  onStage=y<end+P;document.querySelector('nav').classList.toggle('solid',y>end+P-70);
}
addEventListener('scroll',scrolled,{passive:true});addEventListener('resize',measure);document.fonts?.ready.then(measure);
function tell(){$('energy').value=level;$('level').textContent=LEVELS[level];Music.energy=level}
$('energy').oninput=e=>{setAct.hand=true;level=+e.target.value;tell()};

// ---- sound, pause
async function sound(on){
  await (turning=Music.turn(on));Music.far=!!scrolled.far;$('sound').setAttribute('aria-pressed',on);$('soundtext').textContent=on?'Sound on':'Sound off';$('start').textContent=on?'Turn off the sound':'Turn on the sound';
}
$('sound').onclick=$('start').onclick=()=>{if(!Music.playing)pause(false);sound(!Music.sound)};
const ICON={play:'M7 4.500v15l12-7.500z',pause:'M7 4.500h3.500v15H7zM13.500 4.500H17v15h-3.500z'};
function pause(on){Music.pause(on);$('toggle').setAttribute('aria-label',on?'Play':'Pause');$('toggle').querySelector('path').setAttribute('d',on?ICON.play:ICON.pause)}
$('toggle').onclick=()=>pause(Music.playing);

// ---- playing along. The first touch also turns the sound on, because that is what it asks for.
async function hit(type,...a){
  if(!Music.playing)return;if(!Music.sound&&type!=='keys')await sound(true);
  Music.cue(type,Music.now(),...a);
}
// A finger that turns out to be scrolling did not ask for sound.
let quiet=false,turning=null;
addEventListener('pointerdown',()=>{quiet=!Music.sound},true);
addEventListener('pointercancel',async()=>{if(quiet){quiet=false;await turning;if(Music.sound)sound(false)}},true);
const PADS=[['kick','Kick','A',[1]],['snare','Snare','S',[1]],['hat','Hi-hat','D',[.9]],['crash','Crash','F',[1]]];
$('pads').innerHTML=PADS.map(([t,name,k])=>`<button type="button" data-t="${t}">${name}<kbd>${k}</kbd></button>`).join('');
const KEYS='ASDFGHJK';$('keys').innerHTML=Music.SCALE.map((m,i)=>`<button type="button" data-i="${i}" aria-label="Note ${i+1}" style="--h:${40+i*8.5}%"><kbd>${KEYS[i]}</kbd></button>`).join('');
const flashOf=b=>{b.classList.add('hit');setTimeout(()=>b.classList.remove('hit'),120)};
function pad(b){flashOf(b);const p=PADS.find(q=>q[0]===b.dataset.t);hit(p[0],...p[3]);if(p[0]==='crash')Music.told.push({t:Music.now(),type:'drop',a:[]})}
async function key(b){flashOf(b);if(!Music.sound&&Music.playing)await sound(true);hit(band[10]===2?'keys':'guitar',Music.SCALE[b.dataset.i]-(band[10]===2?0:12),.6,false)}
for(const b of $('pads').children){b.onpointerdown=()=>pad(b);b.onclick=e=>{if(!e.detail)pad(b)}}
for(const b of $('keys').children)b.onclick=e=>{if(!e.detail)key(b)};
let last=null;const under=e=>{const b=document.elementFromPoint(e.clientX,e.clientY)?.closest('#keys button');if(b!==last){last=b;if(b)key(b)}};
$('keys').onpointerdown=e=>{e.target.releasePointerCapture?.(e.pointerId);last=null;under(e)};$('keys').onpointermove=e=>{if(e.buttons)under(e)};
// The solo: from left to right, or from low to high over the picture
const ribbon=$('ribbon'),LEADS=[69,72,74,76,79,81,84,86,88];let rest=0;
function bow(u){
  const m=LEADS[clamp(Math.floor(u*LEADS.length),0,LEADS.length-1)];Music.mine=m;ribbon.style.setProperty('--x',clamp(u)*100+'%');ribbon.setAttribute('aria-valuenow',LEADS.indexOf(m));ribbon.classList.add('on');
  clearTimeout(rest);rest=setTimeout(()=>{Music.mine=null;ribbon.classList.remove('on')},1200);
}
const slide=e=>{const r=ribbon.getBoundingClientRect();bow((e.clientX-r.left)/r.width)};
ribbon.onpointerdown=e=>{ribbon.setPointerCapture(e.pointerId);if(!Music.sound)sound(true);slide(e)};ribbon.onpointermove=e=>{if(e.buttons||e.pointerType==='mouse')slide(e)};
ribbon.onkeydown=e=>{const d={ArrowRight:1,ArrowUp:1,ArrowLeft:-1,ArrowDown:-1}[e.key];if(d){e.preventDefault();bow((clamp(+ribbon.getAttribute('aria-valuenow')+d,0,8)+.5)/9)}};
ribbon.setAttribute('aria-valuemax',LEADS.length-1);
// The scream
let tooLong=0;
async function scream(on){
  if(on===!!screaming)return;clearTimeout(tooLong);
  if(on){screaming=Music.now();cries++;$('scream').classList.add('hit');tooLong=setTimeout(()=>scream(false),6000);if(!Music.sound)await sound(true);if(screaming)Music.scream(true)}
  else{screaming=0;$('scream').classList.remove('hit');Music.scream(false);if(Music.playing){Music.cue('crash',Music.now(),1);Music.told.push({t:Music.now(),type:'drop',a:[]})}}
}
$('scream').onpointerdown=e=>{e.target.setPointerCapture(e.pointerId);scream(true)};$('scream').onpointerup=$('scream').onpointercancel=$('scream').onblur=()=>scream(false);$('scream').oncontextmenu=e=>e.preventDefault();
$('scream').onkeydown=e=>{if((e.key===' '||e.key==='Enter')){e.preventDefault();if(!e.repeat)scream(true)}};$('scream').onkeyup=e=>{if(e.key===' '||e.key==='Enter')scream(false)};
// Styles
$('styles').innerHTML='<button type="button" data-i="0">Auto</button>'+LOOKS.map((l,i)=>`<button type="button" data-i="${i+1}" style="--a:rgb(${l.accent});--b:rgb(${l.accent2})"><i></i>${l.name}</button>`).join('');
$('styles').onclick=e=>{const b=e.target.closest('button');if(!b)return;own=+b.dataset.i;look=0;Music.told.push({t:Music.now(),type:'drop',a:[]});if(Music.sound)Music.cue('crash',Music.now(),.6)};
// Over the picture: sparks follow the pointer, and a click is a drop
const place=e=>{const r=stage.getBoundingClientRect();return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height]};
stage.onpointermove=e=>{if(e.pointerType!=='mouse'||calm.matches)return;const [x,y]=place(e),t=performance.now();if(t-pushed>45){pushed=t;send({spark:[x,y,2,150]})}if(act===3)bow(1-y*1.15)};
stage.onclick=e=>{const [x,y]=place(e);if(!calm.matches)send({spark:[x,y,34,760]});hit('crash',.9);hit('kick',1);Music.told.push({t:Music.now(),type:'drop',a:[]})};
addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.repeat||!onStage||e.target.matches('input'))return;const k=e.key.toUpperCase();
  if(act===4&&k==='L')scream(true);
  else if(act===2&&KEYS.includes(k))key($('keys').children[KEYS.indexOf(k)]);
  else{const i=PADS.findIndex(p=>p[2]===k);if(i>=0)pad($('pads').children[i])}
});
addEventListener('keyup',e=>{if(e.key.toUpperCase()==='L')scream(false)});

// ---- the newest version; the page keeps its own numbers when GitHub does not answer
const fill=(name,text)=>document.querySelectorAll(`[data-${name}]`).forEach(e=>{e.textContent=text});
fetch('https://api.github.com/repos/hafieyz96/nadi/releases/latest').then(r=>r.ok?r.json():null).then(release=>{
  const file=release?.assets?.find(a=>a.name==='NadiSetup.exe'),hash=/^sha256:([0-9a-f]{64})$/.exec(file?.digest||'');
  if(!hash||!file.browser_download_url.startsWith('https://github.com/hafieyz96/nadi/releases/download/'))return;
  document.querySelectorAll('[data-download]').forEach(a=>{a.href=file.browser_download_url});
  fill('version',release.tag_name.replace(/^v/,''));fill('size',(file.size/1048576).toFixed(1)+' MB');
}).catch(()=>{});
addEventListener('message',e=>{if(e.source===box.contentWindow&&e.data==='ready')ready=true});
box.addEventListener('load',()=>{ready=true});
wear(1);setAct(0);measure();pause(false);$('toggle').querySelector('path').setAttribute('d',ICON.pause);requestAnimationFrame(frame);
}
