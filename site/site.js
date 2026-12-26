'use strict';
{
const $=id=>document.getElementById(id);

// ---- The newest version. The page already names one; this replaces it only when GitHub answers in full.
const HOME='https://github.com/hafieyz96/nadi/releases/download/';
const fill=(name,text)=>document.querySelectorAll(`[data-${name}]`).forEach(e=>{e.textContent=text});
fetch('https://api.github.com/repos/hafieyz96/nadi/releases/latest').then(r=>r.ok?r.json():null).then(release=>{
  const file=release?.assets?.find(a=>a.name==='NadiSetup.exe'),hash=/^sha256:([0-9a-f]{64})$/.exec(file?.digest||'');
  if(!hash||!file.browser_download_url.startsWith(HOME))return;
  document.querySelectorAll('[data-download]').forEach(a=>{a.href=file.browser_download_url});
  fill('version',release.tag_name.replace(/^v/,''));fill('size',(file.size/1048576).toFixed(1)+' MB');fill('hash',hash[1]);
}).catch(()=>{});

$('elsewhere').hidden=/Windows/.test(navigator.userAgent);
$('copy').onclick=async()=>{
  try{await navigator.clipboard.writeText($('command').textContent);$('copy').textContent='Copied'}
  catch{getSelection().selectAllChildren($('command'));$('copy').textContent='Selected, press Ctrl+C'}
  setTimeout(()=>{$('copy').textContent='Copy command'},2500);
};

// ---- The demo. Colours and fonts are those of engine/Styles.txt; the drawing is a small version of web/app.html.
const LOOKS=[
  {name:'Impact',font:'"Century Gothic",Outfit',thin:300,bold:800,ink:'255,246,240',on:'255,190,120',glow:'255,110,70',bg:['30,8,12','214,46,40','255,120,60','120,16,60']},
  {name:'Neon',font:'"Tw Cen MT",Outfit',thin:400,bold:700,ink:'240,238,255',on:'110,255,220',glow:'70,240,210',bg:['10,8,30','120,40,220','20,150,190','220,50,170']},
  {name:'Noir',font:'Georgia,serif',thin:400,bold:700,ink:'238,236,232',on:'255,202,130',glow:'230,190,140',bg:['12,13,16','66,72,86','40,42,50','104,96,88']},
  {name:'Ocean',font:'"Gill Sans MT",Outfit',thin:300,bold:700,ink:'238,252,255',on:'130,230,255',glow:'90,200,255',bg:['4,20,40','10,110,160','20,170,190','30,70,170']},
  {name:'Blossom',font:'Candara,Outfit',thin:300,bold:700,ink:'112,36,72',on:'214,16,88',glow:'255,255,255',bg:['255,226,236','255,176,204','255,214,196','226,190,240'],light:true},
];
// Rows of words for each moment. A star makes a word heavy.
const LINES=[[['every','*little'],['*light']],[['is','*moving']],[['with','the'],['*sound']],[['so','*stay']],[['a','little'],['*longer']]];
const BEAT=.56,HOLD=5*BEAT;
const film=$('film'),g=film.getContext('2d'),back=document.createElement('canvas'),b=back.getContext('2d');
const still=matchMedia('(prefers-reduced-motion:reduce)');
let W=0,H=0,look=LOOKS[0],scenes=[],clock=1.5,before=0,playing=!still.matches,seen=true,frame=0;
const dust=Array.from({length:34},(_,i)=>({x:(i*.618)%1,y:(i*.377)%1,r:1+(i*7%5),v:.01+(i%6)*.005}));
const rgba=(c,a)=>`rgba(${c},${a})`;

// Every word is drawn once with its glow, then only moved.
function word(text,size,heavy,colour){
  const c=document.createElement('canvas'),q=c.getContext('2d'),font=`${heavy?look.bold:look.thin} ${size}px ${look.font},sans-serif`,pad=size*.35;
  q.font=font;const w=q.measureText(text).width;c.width=Math.ceil(w+pad*2);c.height=Math.ceil(size*1.5);
  q.font=font;q.textBaseline='middle';q.fillStyle=rgba(colour,1);q.shadowColor=rgba(look.glow,.85);q.shadowBlur=size*.2;q.fillText(text,pad,c.height/2);
  return {c,w};
}
function compose(){
  scenes=LINES.map(rows=>{
    const words=[];let n=0;
    const made=rows.map(row=>{
      const plain=row.map(t=>({text:t.replace('*','').toUpperCase(),heavy:t[0]==='*'}));
      let wide=0;for(const p of plain){g.font=`${p.heavy?look.bold:look.thin} 100px ${look.font},sans-serif`;wide+=g.measureText(p.text).width}
      wide+=(plain.length-1)*30;
      return {plain,wide,size:Math.min(W*.84/wide*100,H*(rows.length>1?.27:.4))};
    });
    const tall=made.reduce((s,r)=>s+r.size*.98,0);let y=H*.45-tall/2;
    for(const r of made){
      let x=W/2-r.wide*r.size/200;y+=r.size*.49;
      for(const p of r.plain){
        const a=word(p.text,r.size,p.heavy,look.ink),lit=word(p.text,r.size,p.heavy,look.on);
        words.push({a:a.c,lit:lit.c,x:x+a.w/2,y,size:r.size,at:n++*BEAT});x+=a.w+r.size*.3;
      }
      y+=r.size*.49;
    }
    return words;
  });
}
function size(){
  const k=Math.min(devicePixelRatio||1,2),r=film.getBoundingClientRect();
  W=film.width=Math.max(1,Math.round(r.width*k));H=film.height=Math.max(1,Math.round(r.height*k));
  back.width=Math.ceil(W/4);back.height=Math.ceil(H/4);compose();draw();
}
function light(t,kick){
  const w=back.width,h=back.height,[base,...glows]=look.bg;
  b.globalCompositeOperation='source-over';b.fillStyle=rgba(base,1);b.fillRect(0,0,w,h);
  glows.forEach((c,i)=>{
    const x=w*(.5+.42*Math.sin(t*.21+i*2.3)),y=h*(.5+.38*Math.cos(t*.17+i*1.9)),r=w*(.42+.05*kick),q=b.createRadialGradient(x,y,0,x,y,r);
    q.addColorStop(0,rgba(c,.8));q.addColorStop(1,rgba(c,0));b.fillStyle=q;b.fillRect(0,0,w,h);
  });
  const far=Math.hypot(w,h)*.6,q=b.createRadialGradient(w/2,h*.45,0,w/2,h*.45,far),tone=look.light?'255,255,255':look.on;
  q.addColorStop(0,rgba(tone,0));q.addColorStop(1,rgba(tone,.2+.12*kick));b.fillStyle=q;
  for(let i=0;i<18;i++){
    const a=i*Math.PI/9+t*.04,s=.05+.04*Math.sin(i*2.7+t*.5);
    b.beginPath();b.moveTo(w/2,h*.45);b.lineTo(w/2+Math.cos(a-s)*far*1.3,h*.45+Math.sin(a-s)*far*1.3);b.lineTo(w/2+Math.cos(a+s)*far*1.3,h*.45+Math.sin(a+s)*far*1.3);b.fill();
  }
  g.drawImage(back,0,0,W,H);
}
// The line of the logo, one beat after another.
const BEATS=[[0,0],[.3,0],[.37,-.35],[.45,.6],[.56,-1],[.66,.28],[.71,0],[1,0]];
function pulse(t,kick){
  const step=Math.max(W/4,H*.5),y=H*.79,tall=H*.075*(1+.35*kick),move=(t/BEAT/2%1)*step;
  g.beginPath();
  for(let x=-move-step;x<W+step;x+=step)for(const [u,v] of BEATS)g.lineTo(x+u*step,y+v*tall);
  g.lineJoin=g.lineCap='round';g.strokeStyle=rgba(look.on,.22);g.lineWidth=H*.022;g.stroke();
  g.strokeStyle=rgba(look.light?look.on:look.ink,.95);g.lineWidth=H*.007;g.stroke();
}
function draw(){
  const t=clock,kick=Math.exp(-(t%BEAT)*7);
  light(t,kick);
  g.fillStyle=rgba(look.light?'255,255,255':look.on,.5);
  for(const d of dust){const y=1-((d.y+t*d.v)%1);g.beginPath();g.arc((d.x+.01*Math.sin(t+d.y*9))*W,y*H,d.r*H/620,0,7);g.fill()}
  pulse(t,kick);
  const at=t%HOLD,out=Math.min(1,Math.max(0,(at-HOLD+.3)/.3));
  for(const w of scenes[Math.floor(t/HOLD)%scenes.length]){
    const age=at-w.at*.7;if(age<=0)continue;
    const come=1-Math.pow(1-Math.min(1,age/.38),3),scale=(1+(1-come)*.9)*(1+.025*kick)*(1+out*.12),sung=Math.max(0,1-Math.max(0,age-.25)/.6);
    g.save();g.translate(w.x,w.y-out*H*.04);g.scale(scale,scale);g.globalAlpha=come*(1-out);
    g.drawImage(w.a,-w.a.width/2,-w.a.height/2);
    g.globalAlpha*=sung;g.drawImage(w.lit,-w.lit.width/2,-w.lit.height/2);g.restore();
  }
}
function run(now){
  frame=0;if(!playing||!seen)return;
  clock+=Math.min(.05,(now-before)/1000);before=now;draw();frame=requestAnimationFrame(run);
}
function go(){if(!frame&&playing&&seen){before=performance.now();frame=requestAnimationFrame(run)}}
function choose(next){
  look=next;
  $('stage').style.setProperty('--stage-ink',`rgb(${look.ink})`);$('stage').style.setProperty('--stage-back',`rgb(${look.bg[0]})`);
  for(const e of $('looks').children)e.setAttribute('aria-pressed',e.textContent===look.name);
  compose();draw();
}
for(const l of LOOKS){const e=document.createElement('button');e.type='button';e.textContent=l.name;e.onclick=()=>choose(l);$('looks').append(e)}
const name=()=>{$('pause').textContent=playing?'Pause':'Play'};
$('pause').onclick=()=>{playing=!playing;name();go()};
still.addEventListener('change',()=>{playing=!still.matches;name();go()});
const resized=new ResizeObserver(size);resized.observe(film);
const watched=new IntersectionObserver(e=>{seen=e[0].isIntersecting;go()});watched.observe(film);
name();size();choose(look);go();
document.fonts.load('800 40px Outfit').then(()=>{compose();draw()}).catch(()=>{});
}
