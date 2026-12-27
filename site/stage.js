'use strict';
// Runs after Nadi's own page. The website says what plays; this composes the words and hands both to Nadi.
{
const FALL={'Tw Cen MT Condensed':'Barlow','Agency FB':'Barlow','Perpetua Titling MT':'Cinzel'},laid=new Map(),SMALL=new Set('a the it and of on in to with your you is that now'.split(' '));
const ruler=document.createElement('canvas').getContext('2d');
// See arrange() in engine/kinetic.py: as few rows as fill the stage well.
function arrange(style,text,tall){
  const id=[style,text,tall].join('|');let out=laid.get(id);if(out)return out;
  const L=LOOK[style],lead=+L.lead,space=+L.space,words=text.toUpperCase().split(' '),n=words.length;
  const want=n===1?1:Math.max(1,Math.round(n*.36)),order=[...words.keys()].filter(i=>!SMALL.has(words[i].toLowerCase())).sort((a,b)=>words[b].length-words[a].length||a-b),bold=new Set(order.slice(0,want));
  const wide=words.map((w,i)=>{ruler.font=`${bold.has(i)?L.weight:L.thinweight} 100px "${bold.has(i)?L.font:L.thin}",sans-serif`;return ruler.measureText(w).width/100});
  const span=(i,j)=>wide.slice(i,j).reduce((a,b)=>a+b,0)+space*(j-i-1),options=[];
  const cuts=(from,rows)=>rows===1?[[[from,n]]]:Array.from({length:n-rows-from+1},(_,k)=>from+k+1).flatMap(j=>cuts(j,rows-1).map(r=>[[from,j],...r]));
  for(let rows=1;rows<=Math.min(3,n);rows++){
    const lines=cuts(0,rows).sort((a,b)=>Math.max(...a.map(r=>span(...r)))-Math.max(...b.map(r=>span(...r))))[0],len=lines.map(r=>span(...r));
    let size=len.map(l=>Math.min(120,592/l));const least=Math.min(...size);size=size.map(s=>Math.min(s,least*1.4));
    const fit=Math.min(1,tall/(size.reduce((a,b)=>a+b)*lead));size=size.map(s=>s*fit);options.push([len.reduce((a,l,i)=>a+l*size[i]**2,0),lines,len,size]);
  }
  const top=Math.max(...options.map(o=>o[0])),[,lines,len,size]=options.find(o=>o[0]>=top*.8);
  out=[];let y=(tall<200?212:186)-size.reduce((a,b)=>a+b)*lead/2;
  lines.forEach(([i,j],r)=>{const s=size[r];let x=360-len[r]*s/2;for(let k=i;k<j;k++){out.push({t:words[k],x:x+wide[k]*s/2,y:y+s*lead/2,pt:s*.75,row:r+(bold.has(k)?10:0)});x+=(wide[k]+space)*s}y+=s*lead});
  laid.set(id,out);return out;
}
addEventListener('message',e=>{
  if(e.source!==parent)return;const m=e.data;
  if(m.spark){emit(m.spark[2],m.spark[0]*W,m.spark[1]*H,m.spark[3]*Z,60*Z,1.1,1.1);return}
  if(!m.now||LOOK.length<2)return;
  const {line,...now}=m.now;
  const words=line?arrange(now.style,line.text,line.tall).map((w,i)=>({...w,at:line.at[i]-.1,sing:line.at[i],till:line.at[i+1]??line.till})):[];
  take({name:'',caption:'',status:'',title:'Nadi',clock:'',along:0,delay:'',artist:'',place:'',duration:0,seek:false,online:true,fixed:0,tuning:0,closing:[],quote:null,knobs:'',viz:'on',visual:true,up:.8,down:.3,...now,words,end:line?line.end:1e6});
});
for(const L of STAGE)if(L){const f=FALL[L.font]||'Outfit';if(L.font!=='Georgia'){L.font+=`","${f}`;L.thin+=`","${f}`}if(+L.thinweight>300&&L.font!=='Georgia')L.thinweight='300'}
// On this page the visualizers that stand on the floor are taller: they rise to half of the picture, behind the words.
const tall=(i,n)=>Math.pow(twin(i/(n-1)),.62);
VIZ.bars=(L,e)=>{
  const n=W<H*1.2?34:72,w=W/n,y=H*.95,q=g.createLinearGradient(0,y,0,H*.45);q.addColorStop(0,rgb(L.accent,.9));q.addColorStop(1,rgb(L.accent2,.55));g.fillStyle=q;g.beginPath();
  for(let i=0;i<n;i++){const h=H*.012+tall(i,n)*H*.46*Math.min(1.1,e);g.roundRect(i*w+w*.2,y-h,w*.6,h,[w*.3,w*.3,0,0])}g.fill();
};
VIZ.slabs=(L,e)=>{
  const n=W<H*1.2?16:26,w=W/n,y=H*.95,q=g.createLinearGradient(0,y,0,H*.45);q.addColorStop(0,rgb(L.accent,.95));q.addColorStop(1,rgb(L.accent2,.55));
  for(let i=0;i<n;i++){const h=H*.012+tall(i,n)*H*.46*Math.min(1.1,e);caps[i]=Math.max(h,caps[i]-(H*.0035+(caps[i]-h)*.03));g.fillStyle=q;g.fillRect(i*w+w*.09,y-h,w*.82,h);g.fillStyle=rgb(L.on||L.accent,.9);g.fillRect(i*w+w*.09,y-caps[i]-5*Z,w*.82,3.4*Z)}
};
for(const [name,up] of [['lines',.24],['sea',.12]]){const was=VIZ[name];VIZ[name]=(L,e)=>{g.save();g.translate(0,H*(1-up));g.scale(1,1.8);g.translate(0,-H);was(L,e);g.restore()}}
// On a phone the band stands below the menu of the page.
const band=players;players=L=>{g.save();if(innerWidth<600)g.translate(0,38*W/innerWidth);band(L);g.restore()};
relook();setView('cinema');
const fonts=['300 40px Outfit','800 40px Outfit','300 40px Barlow','800 40px Barlow','700 40px Cinzel'];
Promise.all(fonts.map(f=>document.fonts.load(f).catch(()=>0))).then(()=>{laid.clear();sprites.clear();parent.postMessage('ready','*')});
}
