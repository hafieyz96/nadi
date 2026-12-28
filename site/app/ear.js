'use strict';
// host/Spectrum.cs and host/Band.cs for a browser: sound at 44100 Hz goes in, the same reports come out, one every 38 ms.
// Used by the browser extension and by the live view on the website. The names are those of the C# files, which explain the ideas.
const {sin,cos,exp,min,max,floor,log2,log10,sqrt,round,trunc,PI,abs,pow}=Math,reals=n=>new Float64Array(n);
const hann_=n=>Float64Array.from({length:n},(_,i)=>.5-.5*cos(2*PI*i/(n-1)));
const orders=new Map(),turns=new Map();
function order(n){ // Where each sample goes before the transform
  let o=orders.get(n);if(o)return o;o=new Uint16Array(n);
  for(let i=0,j=0;i<n;i++){o[i]=j;let mask=n>>1;while(j&mask){j^=mask;mask>>=1}j|=mask}
  orders.set(n,o);return o;
}
function transform(real,imag,n){
  let t=turns.get(n);if(!t){t=[reals(n/2),reals(n/2)];for(let i=0;i<n/2;i++){t[0][i]=cos(-2*PI*i/n);t[1][i]=sin(-2*PI*i/n)}turns.set(n,t)}
  const [tc,ts]=t;
  for(let len=2;len<=n;len*=2){
    const half=len/2,skip=n/len;
    for(let start=0;start<n;start+=len)for(let i=start,k=0;i<start+half;i++,k+=skip){
      const j=i+half,c=tc[k],s=ts[k],x=real[j]*c-imag[j]*s,y=real[j]*s+imag[j]*c;
      real[j]=real[i]-x;imag[j]=imag[i]-y;real[i]+=x;imag[i]+=y;
    }
  }
}
// The middle of the first n values, which it sorts.
function middle(v,n){for(let i=1;i<n;i++){const x=v[i];let j=i-1;while(j>=0&&v[j]>x){v[j+1]=v[j];j--}v[j+1]=x}return v[n>>1]}

const N=2048,HOP=512,HALF=N/2,PAST=15,TOP=720,QUIET=1e-3,shape=hann_(N);
class Hit{
  constructor(gap,usual,least){Object.assign(this,{gap,usual,least,rises:reals(128),sorted:reals(128),at:0,since:99,last:0,top:.001,count:0,power:0})}
  hear(rise,allowed){
    this.sorted.set(this.rises);this.sorted.sort();
    const usually=this.sorted[76],second=(this.at+126)%128,peak=this.last,edge=max(this.least,usually*this.usual+this.least*.5);
    const hit=allowed&&peak>=rise&&peak>this.rises[second]&&peak>edge&&peak>this.top*.28&&this.since*HOP/44100>=this.gap;
    this.top=max(this.top*.9985,peak);this.rises[this.at]=rise;this.at=(this.at+1)%128;this.last=rise;this.since++;
    if(!hit)return false;
    this.since=0;this.count=(this.count+1)%10000;this.power=trunc(min(255,80+175*min(1,peak/this.top)));return true;
  }
}
const rows=n=>Array.from({length:n},()=>reals(6));
class Drums{
  constructor(){Object.assign(this,{level:rows(8),rise:rows(8),over:rows(8),top:reals(6).fill(1e-6),usual:reals(6).fill(.05),plain:reals(12),at:[-99,-99,-99],n:0,kicks:0,loud:1e-6,playing:0,count:[0,0,0],power:[0,0,0]})}
  best(v,q){const n=this.n;return max(v[n&7][q],v[(n-1)&7][q],v[(n-2)&7][q],v[(n-3)&7][q],v[(n-4)&7][q])}
  add(k,strength){this.count[k]=(this.count[k]+1)%10000;this.power[k]=trunc(255*max(.35,min(1,strength)));this.at[k]=this.n}
  hear(now,all){
    const n=++this.n,{level,rise,over,top,usual,at}=this,was=level[(n-3)&7],lv=level[n&7],r=rise[n&7],z=over[n&7];
    this.loud=max(QUIET,this.loud*.9985,all);this.playing*=.99768;
    for(let q=0;q<6;q++){top[q]=max(top[q]*.9985,now[q]);r[q]=max(0,now[q]-was[q])/top[q];z[q]=r[q]/(usual[q]*2.2+.1);usual[q]+=(min(r[q],.5)-usual[q])*.012}
    lv.set(now);if(n<9)return;
    const loud=this.loud,mine=over[(n-2)&7],[zl,z1,z2,z3,z4,z5]=[0,1,2,3,4,5].map(q=>this.best(over,q)),[rl,r1,r2,r3,r4,r5]=[0,1,2,3,4,5].map(q=>this.best(rise,q));
    const noisy=top[3]>.01*loud,kick=min(zl,3)*.6+min(z3+z4,4)*.25,snare=(min(z1,3)*.7+min(z2,3)+min(z3,3)+min(z4,3)*.8)/3.5,body=r1+r2+r3,there=this.playing>1.6;
    let like=.8;const known=min(this.kicks,12);if(known>0)like=this.plain.slice(0,known).sort()[known>>2];
    const noise=v=>v[1]+v[2]+v[3]+v[4];let crest=true;for(let d=0;d<5;d++)if(noise(over[(n-d)&7])>noise(mine))crest=false;
    if(there&&crest&&noisy&&r2>.22&&r3>.25&&max(r2,r3)>.35&&snare>1.15&&body>max(.9,1.3*like)&&n-at[1]>10)this.add(1,body/2.4);
    if(noisy&&top[0]>.12*loud&&max(lv[0],level[(n-1)&7][0])>.35*top[0]&&mine[0]>=zl&&rl>.38&&zl>1.1&&r3+r4>.18&&kick>1.15&&n-at[0]>7){this.add(0,.25+.75*rl);this.plain[this.kicks%12]=body;this.kicks++;this.playing=min(4,this.playing+1)}
    if(there&&mine[5]>=z5&&top[5]>.0022*loud&&r5>.2&&z5>1.2&&n-at[2]>6)this.add(2,r5);
  }
}
class Tone{
  constructor(slow,size,low,count){
    const k=Math.tan(PI*.36*2/slow/2),q=.7071,n=1/(1+k/q+k*k);
    Object.assign(this,{slow,size,low,count,ring:reals(size),hann:hann_(size),wr:reals(size*2),wi:reals(size*2),mag:reals(size),z:reals(8),place:0,skip:0,tone:0,clear:0,loud:0,a0:k*k*n,a1:2*k*k*n,b1:2*(k*k-1)*n,b2:(1-k/q+k*k)*n});
  }
  pass(x,o){const z=this.z,y=this.a0*x+z[o];z[o]=this.a1*x-this.b1*y+z[o+1];z[o+1]=this.a0*x-this.b2*y;return y}
  take(x){const hold=this.pass(this.pass(this.pass(x,0),2),4);if(++this.skip<this.slow)return;this.skip=0;this.ring[this.place]=hold;this.place=(this.place+1)%this.size}
  look(){
    const {size,ring,place,hann,wr,wi,mag,low,count}=this,n=size*2,to_=order(n);let power=0;wr.fill(0);wi.fill(0);
    for(let i=0;i<size;i++){const v=ring[(place+i)%size];power+=v*v;wr[to_[i]]=v*hann[i]}
    transform(wr,wi,n);const step=44100/this.slow/n;
    for(let k=0;k<size;k++)mag[k]=sqrt(wr[k]*wr[k]+wi[k]*wi[k])*4/size;
    let best=0,where=0,total=1e-9;const from=trunc(440*pow(2,(low-70)/12)/step),to=min(size-2,trunc(440*pow(2,(low+count-69)/12)*3/step));
    for(let k=max(1,from);k<to;k++)total+=mag[k]*mag[k];
    for(let t=0;t<count*4;t++){
      const f=440*pow(2,(low+t/4-69)/12);let s=0,weight=1;
      for(let h=1;h<=6;h++,weight*=.8){const at=f*h/step,k=round(at);if(k+2>=size)break;const half=round(at+f/step/2);s+=weight*(max(mag[k],max(mag[k-1],mag[k+1])*.8)-(half<size?.5*mag[half]:0))}
      if(s>best){best=s;where=t}
    }
    const root=440*pow(2,(low+where/4-69)/12);let own=0;
    for(let h=1;h<=8;h++){const k=round(root*h/step);if(k+3>=to)break;for(let d=-3;d<=3;d++)own+=mag[k+d]*mag[k+d]}
    this.loud=trunc(max(0,min(255,(10*log10(1e-10+power/size)+70)*255/70)));this.clear=trunc(min(255,255*own/total));this.tone=this.loud>40?low*10+round(where*2.5):0;
  }
}
const decibels=(v,all)=>trunc(max(0,min(255,(20*log10(1e-9+v/all)+80)*255/80)));
const mean=(v,a,b)=>{let s=0;for(let k=a;k<b;k++)s+=v[k];return s/(b-a)};
class Band{
  constructor(){
    Object.assign(this,{left:reals(N),right:reals(N),re:reals(N),im:reals(N),all:reals(HALF),side:reals(HALF),heart:reals(HALF),floor:reals(HALF),keep:reals(HALF),line:reals(HALF),
      past:Array.from({length:PAST},()=>reals(HALF)),pick:reals(PAST),near:reals(17),parts:reals(6),lows:reals(26),write:0,fresh:0,turn:0,place:0,wide:0,grit:0,tonal:0,narrow:1,loud:1e-6,deepest:0,bright:0,
      pluck:new Hit(.09,1.9,.3),drums:new Drums(),bass:new Tone(8,1024,26,30),guitar:new Tone(4,2048,40,37)});
  }
  take(l,r){
    this.left[this.write]=l;this.right[this.write]=r;this.write=(this.write+1)&(N-1);
    this.bass.take((l+r)/2);this.guitar.take((l-r)/2+(l+r)*.5*this.narrow);
    if(++this.fresh>=HOP){this.fresh=0;this.frame()}
  }
  frame(){
    const {left,right,re,im,all,side,heart,floor,keep,line,past,pick,near,parts,lows,write}=this,to=order(N);
    for(let i=0;i<N;i++){const j=to[i],k=(write+i)&(N-1);re[j]=left[k]*shape[i];im[j]=right[k]*shape[i]}
    transform(re,im,N);let middles=0,sides=0,whole=0,deep=0;
    for(let k=1;k<TOP+10;k++){
      const n=N-k,lr=(re[k]+re[n])/2,li=(im[k]-im[n])/2,rr=(im[k]+im[n])/2,ri=(re[n]-re[k])/2,m=(lr+rr)*(lr+rr)+(li+ri)*(li+ri),s=(lr-rr)*(lr-rr)+(li-ri)*(li-ri);
      all[k]=sqrt((m+s)/2)*2/N;side[k]=sqrt(s)*2/N;heart[k]=sqrt(max(0,m-s))/N;whole+=(m+s)/(N*N);
      if(k<6&&k>1)deep+=m/(N*N);if(k>8&&k<170){middles+=m;sides+=s}
    }
    this.wide+=(sides/(middles+sides+1e-12)-this.wide)*.01;this.narrow=this.wide<.012?1:0;
    for(let k=8;k<TOP;k++){const from=k<300?heart:all;for(let d=0;d<17;d++)near[d]=from[k-8+d];floor[k]=middle(near,17)}
    parts[0]=sqrt(deep);let b=0;for(let k=8;k<16;k++)b+=heart[k]*heart[k];parts[1]=sqrt(b);
    parts[2]=mean(floor,16,46);parts[3]=mean(floor,46,116);parts[4]=mean(floor,116,280);parts[5]=mean(floor,340,TOP);
    this.drums.hear(parts,sqrt(whole));this.loud=max(QUIET,this.loud*.9992,sqrt(whole));
    lows[this.place]=parts[0];this.place=(this.place+1)%26;this.deepest=lows.slice().sort()[10];
    const now=past[this.turn],sound=this.narrow>0?all:side;this.turn=(this.turn+1)%PAST;for(let k=1;k<TOP;k++)now[k]=sound[k];
    let held=0,dense=0,rise=0,high=0,body=1e-7;
    for(let k=10;k<250;k++){for(let t=0;t<PAST;t++)pick[t]=past[t][k];keep[k]=middle(pick,PAST)}
    for(let k=18;k<162;k++){for(let d=0;d<17;d++)near[d]=keep[k-8+d];held+=keep[k];dense+=middle(near,17)}
    for(let k=8;k<140;k++){const over=max(0,sound[k]-1.5*keep[k]);rise+=max(0,over-line[k]*1.15);line[k]=max(over,line[k]*.93)}
    for(let k=95;k<240;k++)high+=keep[k];for(let k=10;k<47;k++)body+=keep[k];
    this.bright+=(high/body-this.bright)*.03;this.tonal=held/144;this.grit+=((held>1e-6?dense/held:0)-this.grit)*.08;
    this.pluck.hear(min(3,rise/132/(this.tonal*.25+1e-4)),this.tonal>2e-5);
  }
  report(){
    const {bass,guitar,drums:{count:c,power:p},pluck,loud}=this;bass.look();guitar.look();
    return [c[0],p[0],c[1],p[1],c[2],p[2],decibels(this.deepest,loud),bass.clear,bass.tone,decibels(this.tonal,loud),trunc(255*min(1,this.grit)),guitar.clear,guitar.tone,pluck.count,pluck.power,trunc(1000*this.wide),trunc(min(255,this.drums.playing*64)),trunc(min(999,1000*this.bright)),bass.loud];
  }
}
const M=4096,STEPS=48,LOW=55,TONES=150,GRID=330,long_=hann_(M);
class Ear{
  constructor(){Object.assign(this,{left:reals(N),right:reals(N),real:reals(N),imag:reals(N),write:0,mid:reals(M),mr:reals(M),mi:reals(M),size:reals(M/2),sum:reals(M/2+1),grid:reals(GRID),score:reals(TONES),place:0,tone:0,clear:0,band:new Band()})}
  /** Two blocks of 1676 samples (38 ms) from -1 to 1, see collect.js. Returns 46 numbers, as Spectrum.exe writes them. */
  hear(left,right){
    for(let i=0;i<left.length;i++){
      const l=left[i],r=right[i];this.left[this.write]=l;this.right[this.write]=r;this.write=(this.write+1)&(N-1);
      this.mid[this.place]=(l+r)/2;this.place=(this.place+1)&(M-1);this.band.take(l,r);
    }
    return this.report();
  }
  lead(){
    const {mid,mr,mi,size,sum,grid,score,place}=this,to=order(M);
    for(let i=0;i<M;i++){const j=to[i];mr[j]=mid[(place+i)&(M-1)]*long_[i];mi[j]=0}
    transform(mr,mi,M);for(let k=0;k<M/2;k++){size[k]=10*log10(1e-10+(mr[k]*mr[k]+mi[k]*mi[k])*16/(M*M));sum[k+1]=sum[k]+size[k]}
    grid.fill(0);
    for(let k=17;k<1100;k++){
      if(size[k]<size[k-1]||size[k]<size[k+1]||size[k]<-75)continue;
      const wide=max(9,trunc(k/7)),a=max(2,k-wide),b=min(M/2-1,k+wide),over=min(30,size[k]-(sum[b+1]-sum[a])/(b+1-a)-5);if(over<=0)continue;
      const bend=size[k-1]-2*size[k]+size[k+1],at=k+(bend<0?.5*(size[k-1]-size[k+1])/bend:0),step=STEPS*log2(at*44100/M/440)+(69-LOW)*STEPS/12;
      for(let g=max(0,trunc(step)-2);g<=min(GRID-1,trunc(step)+3);g++)grid[g]=max(grid[g],over*exp(-.5*(g-step)*(g-step)/1.7));
    }
    let best=0,where=0;
    for(let t=0;t<TONES;t++){
      let total=0,weight=1,all=0;
      for(let h=1;h<9;h++,weight*=.82){const g=t+round(STEPS*log2(h));if(g>=GRID)break;total+=weight*grid[g];all+=weight}
      total/=all*30;if(grid[t]<4&&grid[t+STEPS]<4)total*=.5;score[t]=total;best=max(best,total);
    }
    while(best>0&&score[where]<best*.86)where++;while(where+1<TONES&&score[where+1]>score[where])where++;
    this.tone=best>.05?LOW*10+round(where*120/STEPS):0;this.clear=trunc(min(255,best*255));
  }
  report(){
    const {left,right,real,imag,write}=this,to=order(N),bands=[];
    for(let i=0;i<N;i++){const j=to[i],k=(write+i)&(N-1);real[j]=left[k]*shape[i];imag[j]=right[k]*shape[i]}
    transform(real,imag,N);this.lead();let lo=2,voice=0,heart=0;
    for(let i=0;i<24;i++){
      const hi=max(lo+1,round(48*pow(310,(i+1)/24)*N/44100));let peak=0;
      for(let j=lo;j<hi;j++){
        const k=N-j,lr=(real[j]+real[k])/2,li=(imag[j]-imag[k])/2,rr=(imag[j]+imag[k])/2,ri=(real[k]-real[j])/2,both=((lr+rr)*(lr+rr)+(li+ri)*(li+ri))/4;
        peak=max(peak,both);if(i<9||i>17)continue;
        const same=2*(lr*rr+li*ri)/(lr*lr+li*li+rr*rr+ri*ri+1e-20),mid=both*max(0,(same-.8)/.2);voice+=mid;if(i>10&&i<16)heart+=mid;
      }
      bands.push(trunc(max(0,min(255,(10*log10(1e-14+peak*16/(N*N))+84)*255/76))));lo=hi;
    }
    const loud=5*log10(1e-10+voice*16/(N*N))+5*log10(1e-10+heart*16/(N*N));
    return [...bands,round(10*(loud+100)),this.tone,this.clear,...this.band.report()];
  }
}
