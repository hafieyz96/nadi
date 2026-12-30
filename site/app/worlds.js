'use strict';
// Worlds: a whole stage for a kind of music, drawn on the graphics card. Drums, bass, guitar and piano each have a form of their own in it.
// Worlds(canvas) gives wear(name) and frame(bands,seconds): 24 levels from 0 to 1, low notes first, and in bands.band what fields() in band.py says.
function Worlds(cv,calm=false){
const {sin,cos,exp,min,max,floor,random,PI,abs,hypot,atan2,sqrt}=Math,TAU=PI*2,clamp=(v,a=0,b=1)=>max(a,min(b,v)),mix=(a,b,t)=>a+(b-a)*t;
const gl=cv.getContext('webgl2',{antialias:false,alpha:false});if(!gl)return null;gl.getExtension('EXT_color_buffer_float');gl.getExtension('OES_texture_float_linear');

// ---- hearing: every band against its own past
const N=24,lv=new Float32Array(N),top=new Float32Array(N).fill(.35),mid=new Float32Array(N).fill(.2),was=[],quick=[];
let T=0,way=0,heat=0,bass=0,body=0,air=0,loudest=.55,lowest=.55;const hit=()=>({v:0,usual:.03,since:9,n:0}),kick=hit(),snare=hit(),hat=hit();
function onset(o,x,gap,edge,dt){o.since+=dt;o.v*=exp(-dt*7);const yes=x>o.usual*2.1+edge&&o.since>gap;o.usual+=(min(x,.4)-o.usual)*(1-exp(-dt*1.6));if(yes){o.since=0;o.n++;o.v=clamp(.55+x*2)}return yes}
function hear(b,dt){
  const mean=(a,z,v=b)=>{let s=0;for(let i=a;i<z;i++)s+=v[i];return s/(z-a)},old=was.length>2?was.shift():b;was.push(Float32Array.from(b));
  const rise=(a,z)=>{let s=0;for(let i=a;i<z;i++)s+=max(0,b[i]-old[i]);return s/(z-a)},ease=(v,w,r)=>v+(w-v)*(1-exp(-dt*r));
  for(let i=0;i<N;i++){top[i]=max(b[i],top[i]-dt*.02,.2);mid[i]=ease(mid[i],b[i],.7);const lo=mid[i]*.8,x=b[i]<.05?0:clamp((b[i]-lo)/(top[i]-lo+.03));lv[i]=ease(lv[i],x,x>lv[i]?40:8)}
  const all=mean(0,N),low=mean(0,7);loudest=max(all,loudest-dt*.0015,.35);lowest=max(low,lowest-dt*.0015,.35);
  const want=clamp((.65*all/loudest+.35*low/lowest-.38)/.6);heat=ease(heat,want,want>heat?4:1.4);bass=ease(bass,mean(0,6,lv),12);body=ease(body,mean(6,15,lv),10);air=ease(air,mean(15,N,lv),12);
  const f=b.f;if(!f)return [onset(kick,rise(0,7),.13,.018,dt),onset(snare,rise(10,18),.17,.022,dt),onset(hat,rise(19,24),.09,.02,dt)];
  quick.push([T,...f]);while(quick.length>2&&T-quick[1][0]>.028)quick.shift();const q=quick[0],[l,m,h]=[1,2,3].map(i=>max(0,f[i-1]-q[i]));
  return [onset(kick,l,.14,.05,dt),onset(snare,h*.5+m,.19,.08,dt),onset(hat,h,.1,.03,dt)];
}

// ---- the players: drums, bass, guitar, piano. x is a report as fields() in band.py gives it.
const cast=[0,0,0,0],ring=[0,0,0,0],solo=[0,0,0,0],amp=[0,0,0,0],notes=Array.from({length:12},()=>({x:.5,age:99,p:0,id:0})),track=new Float32Array(64),nv=new Float32Array(48),STEP_=.09;
let told=null,tone=.5,toneTo=.5,deep_=.3,deepTo=.3,grit=0,slide=0,only=-1,lonely=0,star=0,E_=0,fresh=[0,0,0,0];
function play(x,dt){
  fresh=[0,0,0,0];if(!x){x=[1,kick.n,.8,snare.n,.8,hat.n,.5,1,36,0,1,55,0,0,0]}
  const here=[x[0],x[7],+(x[10]===1),+(x[10]===2)];for(let i=0;i<4;i++)cast[i]+=(here[i]-cast[i])*(1-exp(-dt*(here[i]?5:2)));
  if(told){if(x[1]!==told[1]){ring[0]=1;fresh[0]=1}if(x[3]!==told[3]){ring[0]=max(ring[0],.85);fresh[0]=2}
    if(x[9]!==told[9]&&x[8]){ring[1]=1;fresh[1]=1;deepTo=clamp((x[8]-26)/26)}
    if(x[12]!==told[12]&&x[11]){const q=x[10]===2?3:2,v=clamp((x[11]-43)/40),p=.45+.55*(x[13]||.6);ring[q]=max(ring[q],p);fresh[q]=1;if(q===2)toneTo=v;else{const n=notes.pop();n.x=v;n.age=0;n.p=p;n.id=(notes[0].id+1)%997;notes.unshift(n)}}}
  told=x;for(let i=0;i<4;i++)ring[i]*=exp(-dt*[5,1.5,1.3,1.9][i]);grit+=((x[14]||0)-grit)*(1-exp(-dt*4));tone+=(toneTo-tone)*(1-exp(-dt*16));deep_+=(deepTo-deep_)*(1-exp(-dt*9));for(const n of notes)n.age+=dt;
  // One that plays alone for a moment takes the whole stage. The buttons can ask for it too.
  const n=here.reduce((a,b)=>a+b,0);lonely=n===1?lonely+dt:0;const who=only>=0?only:lonely>1?here.indexOf(1):-1;star=0;for(let i=0;i<4;i++){solo[i]+=((i===who)-solo[i])*(1-exp(-dt*3));star=max(star,solo[i])}
  for(let i=0;i<4;i++){const others=max(...solo.filter((_,j)=>j!==i));amp[i]=clamp(ring[i]*(.35+.65*cast[i])*(1-others))}
  E_=max(heat,.62*star);slide+=dt/STEP_;while(slide>=1){slide--;track.copyWithin(2,0,62)}track[0]=tone;track[1]=amp[2];
  notes.forEach((n,i)=>nv.set([n.x,n.age,n.p*(1-max(solo[0],solo[1],solo[2])),n.id],i*4))}
const path=t=>{let x=clamp(t)*29;x=x<slide?x/max(slide,.001):x+1-slide;const i=min(30,floor(x)),f=x-i;return mix(track[i*2],track[i*2+2],f)};

// ---- the director: two places that everything gathers around, and how much each side takes part. They move with the phrases of the song.
const P=[0,0],Q=[.5,.3],side=[.3,.3,1,.3],go=[0,0,.6,.4,0,0,1,0],vel=go.map(()=>0);let phrase=0,since=0,wasHot=false,turn=0,turnTo=0;
const SPOTS=[[-.62,.1],[.62,-.05],[0,.62],[0,-.6],[-.55,-.5],[.55,.5],[.55,-.5],[-.55,.5],[0,0]];
function next(){
  phrase++;since=0;const a=SPOTS[floor(random()*9)],far=SPOTS.filter(s=>hypot(s[0]-a[0],s[1]-a[1])>.6),b=far[floor(random()*far.length)];go[0]=a[0];go[1]=a[1];go[2]=b[0];go[3]=b[1];
  const s=[0,0,0,0],one=floor(random()*4),how=random();s[one]=1;if(how>.35)s[(one+2)%4]=.9;if(how>.8)s[(one+1)%4]=s[(one+3)%4]=.8;for(let i=0;i<4;i++)go[4+i]=s[i]; // top, right, bottom, left
  turnTo+=(random()<.5?-1:1)*PI/2}

// ---- machinery
const VS='#version 300 es\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0,1);}';
const HEAD=`#version 300 es
precision highp float;out vec4 o;uniform vec2 R;uniform float T,Y,B,M,A,E,K,S,NK,NS,G,X;uniform vec4 PQ,W,I,Z,J,N[12];uniform vec2 C[32];uniform float L[24];uniform sampler2D a;
float h1(float n){return fract(sin(n*127.1)*43758.5453);}float h2(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
vec2 h22(vec2 p){float n=h2(p);return vec2(n,h2(p+n+7.1));}mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,-s,s,c);}
float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h2(i),h2(i+vec2(1,0)),f.x),mix(h2(i+vec2(0,1)),h2(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){float s=0.,w=.5;for(int i=0;i<5;i++){s+=w*n2(p);p=mat2(1.6,1.2,-1.2,1.6)*p;w*=.5;}return s;}
// I: how much drums, bass, guitar and piano sound now. Z: which one plays alone. J: note of the guitar, note of the bass, slide, grit. N: notes of the piano (pitch, age, strength, number). C: where the guitar has been.
vec2 path(float t){float x=clamp(t,0.,1.)*29.;x=x<J.z?x/max(J.z,.001):x+1.-J.z;int i=int(min(30.,floor(x)));return mix(C[i],C[i+1],x-float(i));}
float star(){return max(max(Z.x,Z.y),max(Z.z,Z.w));}int lead(){return Z.x>.5?0:Z.y>.5?1:Z.z>.5?2:3;}
float lev(float t){return L[int(clamp(t,0.,.999)*24.)];}
// How near a point is to the sides that take part now: 1 at the edge
float sides(vec2 p,float k){vec4 d=vec4(p.y+1.,k-p.x,1.-p.y,p.x+k);d=vec4(1.-p.y,k-p.x,1.+p.y,k+p.x);d=exp(-d*1.6)*W;return max(max(d.x,d.y),max(d.z,d.w));}
`;
function program(fs,vs=VS){const p=gl.createProgram();for(const [t,s] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){const q=gl.createShader(t);gl.shaderSource(q,s);gl.compileShader(q);if(!gl.getShaderParameter(q,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(q)+s.split('\n').slice(0,3));gl.attachShader(p,q)}gl.linkProgram(p);const at={};return {p,u:n=>at[n]??=gl.getUniformLocation(p,n)}}
const empty=gl.createVertexArray(),texture=()=>{const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);for(const [k,v] of [[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_MIN_FILTER,gl.LINEAR]])gl.texParameteri(gl.TEXTURE_2D,k,v);return t};
let w=2,h=2,scale=1;
function use(p,to,ww,hh,tex){
  gl.useProgram(p.p);gl.bindFramebuffer(gl.FRAMEBUFFER,to);gl.viewport(0,0,ww,hh);gl.bindVertexArray(empty);gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,tex||null);gl.uniform1i(p.u('a'),0);
  gl.uniform2f(p.u('R'),ww,hh);const m=calm?.25:1;for(const [k,v] of Object.entries({T:T%3600,Y:way,B:bass,M:body,A:air,E:E_,K:kick.v*m*(1-max(solo[1],solo[2],solo[3])),S:snare.v*m*(1-max(solo[1],solo[2],solo[3])),NK:kick.n%4096,NS:snare.n%4096,G:turn,X:phrase}))gl.uniform1f(p.u(k),v);
  gl.uniform4f(p.u('PQ'),P[0],P[1],Q[0],Q[1]);gl.uniform4f(p.u('W'),...side);gl.uniform1fv(p.u('L'),lv);
  gl.uniform4f(p.u('I'),...amp);gl.uniform4f(p.u('Z'),...solo);gl.uniform4f(p.u('J'),tone,deep_,slide,grit);gl.uniform4fv(p.u('N'),nv);gl.uniform2fv(p.u('C'),track);
}
const draw=(fs,to=null,ww=w,hh=h,tex)=>{use(fs,to,ww,hh,tex);gl.drawArrays(gl.TRIANGLES,0,3)};
const once=fs=>{let p;return ()=>p??=program(HEAD+fs)};
const START='vec2 u=gl_FragCoord.xy/R;float k=R.x/R.y;vec2 p=(u*2.-1.)*vec2(k,1);vec2 P=PQ.xy*vec2(k,1),Q=PQ.zw*vec2(k,1);';

// Pop: soft candy that drips out of the sides, melts together and bounces
const candy=once(`
float smin(float a,float b,float k){float h=max(k-abs(a-b),0.)/k;return min(a,b)-h*h*k*.25;}
float ratio;vec4 dr[4],pi_[6],ba;vec3 gu[7];float gr[7];vec4 who;
float seg(vec3 q,vec3 a,vec3 b,float r1,float r2){vec3 d=b-a,e=q-a;float h=clamp(dot(e,d)/dot(d,d),0.,1.);return length(e-d*h)-mix(r1,r2,h);}
void place(){
 for(int i=0;i<4;i++){float f=float(i),s=Y*(.7+.13*f)+f*2.4,far=.3+.6*h1(f+3.)*(.35+E);dr[i]=vec4((i<2?PQ.xy:PQ.zw)*vec2(ratio,1)*1.15+vec2(cos(s),sin(s*1.3))*far,.4*sin(s*.8+f),(.13+.1*h1(f+9.)+.3*max(K,S*.8)*(.5+.5*h1(f+floor(NK)))+.32*Z.x*I.x)-.6*max(Z.y,max(Z.z,Z.w)));}
 float up=clamp((W.x-W.z)*2.,-1.,1.);up=up>=0.?max(up,.6):min(up,-.6);ba=vec4((J.y*2.-1.)*ratio*.7+.12*sin(T*31.)*I.y*I.y*.4,up*(1.75-.75*I.y),-.3,.42+.62*I.y+.25*Z.y);
 for(int i=0;i<7;i++){float t=float(i)/6.;vec2 a=path(t*.8);gu[i]=vec3((1.-2.*t)*ratio*1.12*(PQ.x>0.?1.:-1.),(a.x*2.-1.)*1.05+.1*sin(T*2.+t*7.),.45+.25*sin(t*9.+T));gr[i]=a.y*(.06+.17*a.y+.05*sin(t*20.-T*9.)*J.w)-.06*(1.-smoothstep(.0,.1,a.y))*1.5;}
 for(int i=0;i<6;i++){vec4 n=N[i];float a=n.y;pi_[i]=vec4((n.x*2.-1.)*ratio*1.05,-1.75+(2.1+1.1*h1(n.w))*sin(min(a*2.1,3.2)),.75,(a<1.5?.13+.13*n.z+.07*exp(-a*8.):-.5)*step(.05,n.z));}}
float map(vec3 q){float a=9.,b,c=9.,e=9.;for(int i=0;i<4;i++)a=smin(a,length(q-dr[i].xyz)-dr[i].w,.42);
 b=length((q-ba.xyz)*vec3(.72,1.,1.))-ba.w;
 for(int i=0;i<6;i++)c=smin(c,seg(q,gu[i],gu[i+1],gr[i],gr[i+1]),.1);for(int i=0;i<6;i++)e=min(e,length(q-pi_[i].xyz)-pi_[i].w);
 vec4 far=vec4(1.45-q.y,ratio*1.45-q.x,1.45+q.y,ratio*1.45+q.x),bump;for(int i=0;i<4;i++){float s=(i%2==0?q.x:q.y)*2.1+float(i)*4.;bump[i]=W[i]*(.34+.3*E+.3*(sin(s+Y*.8)*.5+sin(s*1.9-Y*.6+float(i))*.35)+.4*K*E)-(1.-W[i])*.6;}
 far-=bump;far+=abs(q.z)*.35;a=smin(a,min(min(far.x,far.y),min(far.z,far.w))*.7,.5);who=vec4(a,b,c,e);return smin(smin(smin(a,b,.4),c,.16),e,.06);}
vec3 nor(vec3 p){vec2 e=vec2(.004,-.004);return normalize(e.xyy*map(p+e.xyy)+e.yyx*map(p+e.yyx)+e.yxy*map(p+e.yxy)+e.xxx*map(p+e.xxx));}
vec3 sky(vec2 p){float c=X*.37;vec3 s=mix(vec3(1.,.55,.72),vec3(.45,.74,1.),smoothstep(-1.,1.,p.y+.4*sin(p.x+T*.2+c)));return mix(s,vec3(1.,.9,.55),.45*smoothstep(1.4,0.,length(p-vec2(1.2*sin(c),.8))));}
void main(){${START}ratio=k;place();vec3 ro=vec3(0,0,3.6),rd=normalize(vec3(p*.98,-3.3));float t=1.9,d;for(int i=0;i<60;i++){d=map(ro+rd*t);if(d<.003||t>6.)break;t+=d*.75;}
 vec3 c=sky(p);c*=1.-.1*smoothstep(.9,1.6,length(p)/k);
 if(d<.02){vec3 q=ro+rd*t;map(q);vec4 m=exp(-max(who,0.)*16.);m/=m.x+m.y+m.z+m.w;vec3 n=nor(q);float f=pow(1.-max(0.,-dot(n,rd)),3.);
  vec3 base=m.x*mix(vec3(1.,.16,.42),vec3(1.,.42,.3),.5+.5*sin(q.x*2.+X))+m.y*mix(vec3(.38,.14,1.),vec3(.2,.1,.75),.5+.5*sin(q.x*3.+T))+m.z*mix(vec3(1.,.72,.05),vec3(1.,.4,.02),.5+.5*sin(q.x*9.-T*4.))+m.w*vec3(.03,.82,.82);
  float dif=.5+.5*dot(n,normalize(vec3(-.4,.8,.5)));vec3 r=reflect(rd,n);float win=smoothstep(.72,.78,r.y)*smoothstep(.5,.4,abs(r.x))+.8*pow(max(0.,dot(r,normalize(vec3(.6,.35,.7)))),60.);
  float ao=clamp(map(q+n*.18)/.18,0.,1.);c=base*(.45+.75*dif)*(.65+.35*ao)+base*base*.25+vec3(1.)*win*.85+sky(r.xy*1.5)*f*.7;}
 c+=.05*S;o=vec4(c+(h2(u*R)-.5)*.015,1);}`);

// Sad songs: ink in water. It is a real flow: every picture carries the one before it along.
const inkFlow=once(`void main(){${START}vec2 v=vec2(0);float e=.004;
 for(int i=0;i<3;i++){float s=1.1*pow(2.1,float(i)),w=.42/pow(1.75,float(i));vec2 z=p*s+vec2(T*.05,-T*.07)*s+float(i)*9.;float n=n2(z),nx=n2(z+vec2(.05,0)),ny=n2(z+vec2(0,.05));v+=w*vec2(ny-n,n-nx)/.05;}
 float push=.004+.011*E+.005*K;vec2 back=p-v*push-(p-P)*.0012*E+vec2(0,.0011)*(1.-E);for(int i=0;i<4;i++){vec4 n=N[i];if(n.y<1.4){vec2 d=p-vec2((n.x*2.-1.)*k*.8,.75*sin(n.w*2.4));float z=length(d);back-=d/(z+.05)*.012*n.z*exp(-pow((z-n.y*.5)*7.,2.))*(1.4-n.y);}}
 back-=(p-P)/(length(p-P)+.1)*.02*K*exp(-pow((length(p-P)-(1.-K)*1.5)*4.,2.));vec4 c=texture(a,(back/vec2(k,1))*.5+.5);c*=.9965-.0015*E;
 float l1=length(p-P-.05*vec2(sin(T*3.),cos(T*2.3)));c.r+=smoothstep(.05+.07*E,0.,l1)*(.02+.06*E)*(1.-star());
 // Bass: a cloud from below. Guitar: a brush that goes up and down with the tune. Piano: one drop for every note.
 vec2 bs=vec2((J.y*2.-1.)*k*.7,-.95+.35*I.y);c.r+=smoothstep(.2+.5*I.y,0.,length((p-bs)*vec2(.7,1.)))*.16*I.y*I.y;
 vec2 at=vec2(k*.78*sin(T*.5+X),(J.x*2.-1.)*.8);c.g+=smoothstep(.05+.12*I.z,.0,length(p-at))*.3*smoothstep(.05,.5,I.z);
 for(int i=0;i<4;i++){vec4 n=N[i];if(n.y<.22){float z=length(p-vec2((n.x*2.-1.)*k*.8,.75*sin(n.w*2.4)));float r=(.05+.09*n.z)*(.6+.4*h1(n.w));c.a+=(smoothstep(r,r*.3,z)*.07+smoothstep(.02,0.,abs(z-r*1.7))*.05)*step(.05,n.z);}}
 vec4 d=vec4(1.-p.y,k-p.x,1.+p.y,k+p.x);for(int i=0;i<4;i++){float s=i%2==0?p.x:p.y;c.r+=W[i]*smoothstep(.05,0.,d[i])*pow(n2(vec2(s*2.5+T*.13,float(i)*7.+T*.1)),3.)*(.01+.3*E*E)*.8*(1.-.8*star());}
 float kr=length(p-P);c.b+=K*K*smoothstep(.035,0.,abs(kr-.1-(1.-K)*.5)+.05*n2(p*5.+NK))*.3;c.b+=smoothstep(.03+.08*S,0.,length(p-mix(P,Q,.5+.45*sin(NS*2.4))-.25*vec2(sin(NS*7.),cos(NS*5.))))*S*.2;o=min(c,vec4(1.6));}`);
const inkShow=once(`void main(){${START}vec2 e=1./R;vec4 c=texture(a,u);float g=(c.r+c.g+c.a)-(texture(a,u+vec2(-2,3)*e).r+texture(a,u+vec2(-2,3)*e).g+texture(a,u+vec2(-2,3)*e).a);
 vec3 paper=vec3(.93,.92,.88)-.05*fbm(p*9.)-.06*dot(p,p)*.4;vec3 x=paper;x*=exp(-c.r*vec3(2.9,1.75,.75)*1.25);x*=exp(-c.g*vec3(1.5,2.3,1.5)*1.1);x*=exp(-c.b*vec3(.25,2.3,1.9)*1.6);x*=exp(-c.a*vec3(2.6,.75,1.05)*1.3);x+=g*.12;o=vec4(x+(h2(u*R)-.5)*.02,1);}`);

// Electronic: a room of blocks. Floor, walls and roof rise in turn, and the room turns over.
const room=once(`
float part(int m,vec2 c,float w,float z){float a=h2(c+w*17.);vec2 g=(c+.5)*.44; // How high one instrument lifts this block
 if(m==0)return .95*I.x*a*a*(.4+E)+.8*S*step(.8,h2(c+NS))+.55*exp(-abs(z-(1.-K)*8.)*1.1)*step(.01,K);
 if(m==1)return 1.05*I.y*(.55+.45*cos(z*1.1-T*3.))*exp(-pow((g.x-(J.y*2.-1.)*.9)*1.1,2.))*(.75+.25*a);
 if(m==2){vec2 h=path(z*.11);return 1.1*h.y*smoothstep(.42,.1,abs(g.x-(h.x*2.-1.)*1.25))*(.8+.2*a+.4*J.w*a);}
 float s=0.;for(int i=0;i<5;i++){vec4 n=N[i];s=max(s,1.25*n.z*exp(-n.y*2.)*step(abs(g.x-(n.x*2.-1.)*1.3),.23)*step(abs(z-1.6-mod(n.w*1.9,5.)),.34));}return s;}
float tall(vec2 c,float w,float z){float a=h2(c+w*17.),st=star();int me=int(w);float x=st>.98?0.:part(me,c,w,z);if(st>.02)x=mix(x,part(lead(),c,w,z),st);return .06+.16*a*a*E+x;}
float map(vec3 q,out float id,out float up){float s=1.55,d=9.;id=0.;up=0.;
 for(int i=0;i<4;i++){float w=float(i);vec2 g=i==0?vec2(q.x,s-q.y):i==1?vec2(q.y,s-q.x):i==2?vec2(q.x,s+q.y):vec2(q.y,s+q.x);
  float z=q.z;vec2 c=floor(vec2(g.x,z)/.44);vec2 f=(fract(vec2(g.x,z)/.44)-.5)*.44;float hh=tall(c,w,z-Y*3.);vec3 b=abs(vec3(f.x,g.y,f.y))-vec3(.195,hh,.195);float e=length(max(b,0.))+min(max(b.x,max(b.y,b.z)),0.)-.015;e=min(e,g.y+.0);if(e<d){d=e;id=h2(c+w*17.);up=clamp(g.y/hh,0.,1.);}}return d;}
vec3 hue(int m){return m==0?vec3(1.,.16,.42):m==1?vec3(.42,.16,1.):m==2?vec3(1.,.66,.06):vec3(.05,.95,.88);}float wall;
void main(){${START}vec2 q=rot(G+.1*sin(T*.3))*p;vec3 ro=vec3(PQ.xy*.35,Y*3.),rd=normalize(vec3(q-PQ.xy*.25,1.25-.25*K*E));float t=.05,d,id,up;for(int i=0;i<120;i++){d=map(ro+rd*t,id,up);if(d<.0035*t||t>13.)break;vec3 at=ro+rd*t,g=at/.44,nx=(mix(floor(g),floor(g)+1.,step(0.,rd))*.44-at)/(rd+vec3(1e-5));t+=min(d*.93,max(min(nx.x,min(nx.y,nx.z)),0.)+.004);}
 vec3 s=ro+rd*t;float x1,x2;vec2 e=vec2(.01,0);vec4 wl=vec4(1.55-s.y,1.55-s.x,1.55+s.y,1.55+s.x);float w0=min(min(wl.x,wl.y),min(wl.z,wl.w));int me=w0==wl.x?0:w0==wl.y?1:w0==wl.z?2:3;if(star()>.5)me=lead();vec3 n=normalize(vec3(map(s+e.xyy,x1,x2),map(s+e.yxy,x1,x2),map(s+e.yyx,x1,x2))-map(s,x1,x2));
 vec3 c2=hue(me),c1=mix(c2,vec3(1.),.35),base=mix(vec3(.05,.04,.1),vec3(.13,.09,.26),id);
 float lit=max(0.,dot(n,normalize(vec3(.3,.7,-.6)))),cz=(floor(s.z/.44)+.5)*.44-Y*3.,g1=me%2==0?s.x:s.y;float mine=clamp(part(me,vec2(floor(g1/.44),floor(s.z/.44)),float(w0==wl.x?0:w0==wl.y?1:w0==wl.z?2:3),s.z-Y*3.),0.,1.3);
 vec3 c=base*(.5+1.5*lit)+c2*(.05+.1*id)*(.4+lit);c+=c2*mine*(.35+1.5*smoothstep(-.1,1.,up)*(.5+lit))+c1*.8*smoothstep(.1,0.,1.-up)*step(up,.985)*(.15+1.6*mine);
 float fog=exp(-t*.2);vec3 end=mix(vec3(.3,.1,.5),hue(lead()),star()*.6)*(.18+.6*E*(.4+K));c=mix(end,c,fog);c+=end*.25*exp(-length(q-PQ.xy*.25)*4.)*E;o=vec4(c/(1.+.25*c)+(h2(u*R)-.5)*.02,1);}`);

// Hip hop: a wall of printed tiles. Each kick turns some of them over, each snare pushes a row or a column.
const tiles=once(`
vec3 ink(float n){int i=int(mod(n,6.));return i==0?vec3(.96,.91,.8):i==1?vec3(.09,.08,.09):i==2?vec3(.98,.36,.12):i==3?vec3(.99,.76,.12):i==4?vec3(.1,.34,.8):vec3(.93,.55,.68);}
float shape(vec2 f,int m,float v,float l){vec2 b=abs(f);float r=length(f); // Drums: crosses and wedges. Bass: discs. Guitar: stripes that slide. Piano: keys and dots.
 if(m==0)return v<.5?min(b.x,b.y)-(.04+.24*l):f.x+f.y-(l-.45)*.95;
 if(m==1)return v<.6?r-(.12+.36*l):abs(r-.1-.3*l)-(.05+.08*l);
 if(m==2)return v<.6?abs(fract((f.x+f.y)*2.5+J.x*3.-T*.4*l)-.5)-.08-.3*l:max(abs(abs(f.y-.17*sin(f.x*6.283+T*(2.+9.*l))*(.3+l*1.6))-.0)-(.05+.1*l),-1.);
 if(v<.5){float c=floor((f.x+.5)*4.);return max(abs(fract((f.x+.5)*4.)-.5)-.36*1.,-(f.y+.5)+.86*(1.-l*(.35+.65*h1(c+floor(N[0].w)))));}vec2 g=(fract(f*4.)-.5)/4.;return length(g)-(.025+.09*l);}
void main(){${START}float many=2.+mod(X*1.,3.);p=rot((mod(X,4.)<1.?.18:0.)*sin(X))*p;p*=1.-.07*K*E;p+=vec2(.13,.09)*T*.35+PQ.xy*.3;vec2 g=p*many*.5;
 float ks=smoothstep(0.,1.,1.-S);float row=floor(g.y),col=floor(g.x);if(mod(NS,2.)<1.)g.x+=(h1(row+NS)-.5>0.?1.:-1.)*step(.45,h1(row*3.+NS))*ks+floor(NS*.5);else g.y+=(h1(col+NS)>.5?1.:-1.)*step(.45,h1(col*3.+NS))*ks;
 vec2 c=floor(g),f=fract(g)-.5;float big=step(.72,h2(floor(c*.5)+floor(X)));if(big>.5){vec2 g2=g*.5;c=floor(g2)+91.;f=fract(g2)-.5;}
 float id=h2(c+3.),beat=floor((NK+id*5.)/3.),turning=step(mod(NK+floor(id*5.),3.),.5);float flip=turning*(1.-K)<1.&&turning>.5?smoothstep(0.,.85,1.-K):1.;float sq=abs(cos(flip*3.1416));if(turning>.5&&flip<.5)beat-=1.;
 float s=h2(c+beat*1.7);f.x/=max(.02,sq);int m=int(h2(c*1.9+2.)*3.999);if(star()>h2(c+5.))m=lead();float l=clamp((m==0?max(K,S):I[m])*(.75+.35*id),0.,1.);if(m==3)for(int i=0;i<4;i++)l=max(l*.75,step(abs(id-N[i].x),.14)*N[i].z*exp(-N[i].y*2.5));
 vec2 e=f;if(m!=3)f=rot(floor(s*4.)*1.5708)*f;float d=shape(f,m,h2(c*1.3+beat),l);
 float aa=many/R.y*1.6;float k1=floor(h2(c+beat*.7+.3)*6.),k2=mod(k1+1.+floor(h2(c+beat*.9+.6)*5.),6.);vec3 x=mix(ink(k2),ink(k1),smoothstep(-aa,aa,d));x+=.12*l;if(abs(e.x)>.5)x=vec3(.05);
 x*=.72+.28*sq;vec2 q=abs(e)-.5;x*=1.-.35*smoothstep(-.012,0.,max(q.x,q.y));float grit=fbm(u*R*.35);x=mix(x,vec3(.95,.9,.8),.5*smoothstep(.62,.8,grit));x*=.94+.1*h2(floor(u*R/1.5));o=vec4(x,1);}`);

// Jazz and lo-fi: layers of cut paper with lamps between them. The hole in the middle wanders.
const paper=once(`
vec2 nn[6];float ns[6],kk;float hill(vec2 p,float i){return -1.+(.05+1.2*I.y)*(1.3-.13*i)*(.72+.28*cos((p.x-(J.y*2.-1.)*kk*.7)*2.2+i*.5));} // Piano: a window opens for every note. Guitar: a torn strip with light behind it. Bass: hills of paper.
float extra(vec2 p,float i){float x=-.24*smoothstep(1.3,.2,length(p-PQ.xy*vec2(kk,1)));for(int j=0;j<6;j++)x-=ns[j]*smoothstep(.34+.02*i,.03,length(p-nn[j]));
 vec2 h=path((kk-p.x*(PQ.x>0.?1.:-1.))/(2.*kk)*.85);x-=1.15*h.y*smoothstep(.24+.018*i,.0,abs(p.y-(h.x*2.-1.)*.75-.03*sin(p.x*5.+i)));
 return x+4.*step(2.,i)*smoothstep(.02,.1,I.y)*smoothstep(.012,-.012,p.y-hill(p,i));}
float land(vec2 p,float i){float s=i*.9;p+=.22*vec2(sin(T*.32+s),cos(T*.27+s*1.3));float n=n2(p*.95+s*3.1+vec2(Y*.09,0))*.8+n2(p*2.1-s*2.)*.28;float hole=min(length((p-PQ.xy*vec2(R.x/R.y,1.))*vec2(1.,1.25)),length((p-PQ.zw*vec2(R.x/R.y,1.))*vec2(1.2,1.))+.25);
 return n+.47*hole-.42*sides(p,R.x/R.y)*0.+.3*sides(p,R.x/R.y)-(.57+.062*i)-.1*E-.1*K*(.3+E)+extra(p,i);}
vec3 tone(float i){float c=mod(X,3.);vec3 a=c<1.?vec3(.05,.17,.2):c<2.?vec3(.2,.07,.13):vec3(.1,.12,.25),b=c<1.?vec3(.1,.45,.44):c<2.?vec3(.78,.27,.2):vec3(.36,.42,.62),d=vec3(.97,.72,.36);float t=i/7.;return t<.5?mix(d,b,t*2.):mix(b,a,t*2.-1.);}
void main(){${START}kk=k;for(int j=0;j<6;j++){vec4 n=N[j];nn[j]=vec2((n.x*2.-1.)*k*.85,.62*sin(n.w*2.4));ns[j]=1.25*n.z*exp(-n.y*1.1)*min(1.,n.y*14.);}vec3 c=mix(vec3(1.,.93,.7),vec3(1.,.8,.42),length(p)*.5)*(.8+.35*E);
 for(int i=0;i<8;i++){float f=float(i),d=land(p,f),aa=.006;float sh=smoothstep(-.02,.13,land(p+vec2(-.035,.05)*(1.+.12*f),f));c*=1.-.58*sh;vec2 e=vec2(.02,0);float edge=smoothstep(.02,.0,abs(d-.008));vec3 t=tone(f)*(.86+.2*n2(p*vec2(60.,75.)+f*9.)*.6+.1*n2(p*7.+f));t+=edge*.16*vec3(1.,.8,.5);t=mix(t,tone(max(0.,6.5-f)),.75*smoothstep(.05,.5,I.y)*step(2.,f)*smoothstep(.01,.0,p.y-hill(p,f)));t*=1.+.12*S;c=mix(c,t,smoothstep(0.,aa,d));}
 float smoke=fbm(p*1.3+vec2(T*.06,-T*.09)+fbm(p*2.+T*.04));c+=vec3(1.,.8,.55)*.13*smoothstep(.45,.9,smoke);o=vec4(c*(1.-.12*dot(p,p)*.4),1);}`);

// Rock and metal: armour plates over fire. Hits break them away where the riff is.
const plates=once(`
vec4 cell(vec2 p){vec2 n=floor(p),f=fract(p),mg,mr;float d=9.;for(int j=-1;j<2;j++)for(int i=-1;i<2;i++){vec2 g=vec2(i,j),r=g+h22(n+g)*.92-f;float l=dot(r,r);if(l<d){d=l;mr=r;mg=g;}}
 float e=9.;for(int j=-2;j<3;j++)for(int i=-2;i<3;i++){vec2 g=mg+vec2(i,j),r=g+h22(n+g)*.92-f;if(dot(mr-r,mr-r)>1e-5)e=min(e,dot(.5*(mr+r),normalize(r-mr)));}return vec4(n+mg,e,length(mr));}
vec3 fire(vec2 p){float s=fbm(p*2.+vec2(0,-T*.7)+1.6*fbm(p*3.-T*.25));return mix(vec3(.35,.01,0.),mix(vec3(1.,.22,.02),vec3(1.,.86,.45),smoothstep(.55,.85,s)),smoothstep(.25,.62,s))*(.3+.7*E+.5*K+1.7*I.y*smoothstep(1.3,-1.,p.y));}
void main(){${START}vec2 at=p;p+=.03*E*vec2(sin(T*57.),cos(T*49.))*(K+S);vec3 c=fire(p);vec2 gh=path((k-p.x*(mod(X,2.)<1.?1.:-1.))/(2.*k)*.9);float gy=abs(p.y-(gh.x*2.-1.)*.72-.05*(n2(p*6.)-.5)),gz=gh.y*smoothstep(.42,.05,gy);c=mix(c,vec3(.55,.8,1.)*(1.2+1.4*fbm(p*4.-vec2(T*3.,0))),clamp(gz*1.3,0.,1.));
 for(int j=0;j<3;j++){float f=float(j),s=1.35+1.05*(2.-f)*.9;vec2 q=p*(1.+.1*f*(1.-.4*K*E));q=rot(.35*f+.1*sin(T*.1+f)+.08*S*(f-1.))*q;q+=vec2(X*1.7+f*5.3,f*3.1);vec4 v=cell(q*s);float id=h2(v.xy+f*9.),l=lev(fract(id*.77));
  vec2 ctr=p;float near=exp(-1.7*length(p-P))+.8*exp(-2.*length(p-Q))+1.1*sides(p,k);float torn=clamp(near*(.35+1.1*E)*(.45+.8*l)*(1.-.75*star())+(.7*K+.6*Z.x*I.x)*(.35+E)*exp(-1.2*length(p-P))+.5*S*Z.x*id+1.25*gz+1.5*I.y*smoothstep(.35,-1.,p.y)*(.4+.6*id)-.12*f+.06,0.,1.5);
  float gap=.012+.34*torn*(.4+.6*id);float in_=smoothstep(gap,gap+.012,v.z);if(torn>.62+.5*id+.15*(2.-f))in_=0.;
  float glow=exp(-max(0.,v.z-gap)*(9.-3.*E));vec2 tilt=(h22(v.xy+f)-.5)*(1.+2.*torn);vec3 n=normalize(vec3(tilt+.35*vec2(n2(q*7.),n2(q*7.+9.))-.17,1.));float li=max(0.,dot(n,normalize(vec3(-.5,.7,.6)))),sp=pow(max(0.,dot(n,normalize(vec3(.1,.45,.9)))),24.);
  float scratch=n2(rot(id*6.)*q*vec2(2.,55.));vec3 m=vec3(.045,.043,.05)*(.6+1.5*li)+vec3(.23,.22,.25)*sp*(.5+scratch*.8);m*=.75+.5*id;float rim=smoothstep(.03,.0,v.z-gap);m+=rim*vec3(.55,.5,.5)*(.25+li)*.6;m+=vec3(1.,.25,.03)*glow*(.1+.9*E*torn+.35*K*E)*(1.-.8*gz);m+=vec3(.35,.65,1.)*(glow*gz*1.3);for(int i=0;i<5;i++){vec4 n=N[i];float w=n.z*exp(-n.y*1.7)*exp(-3.2*length(p-vec2((n.x*2.-1.)*k*.85,.7*sin(n.w*2.4))));m+=vec3(.12,.95,.8)*w*(.25+1.1*step(.35,id))*(.5+li+rim*2.);}
  c*=mix(1.,.55,in_*0.);c=mix(c*(1.-.28*smoothstep(gap-.05,gap,v.z)),m,in_);}
 float a1=NS*2.4;vec2 d=vec2(cos(a1),sin(a1));float cut=abs(dot(at-P*.5,vec2(-d.y,d.x))+.05*(n2(at*9.+NS)-.5));c+=vec3(1.,.75,.45)*S*S*E*exp(-cut*70.)*1.6;
 float sparks=0.;for(int i=0;i<14;i++){float f=float(i),t=fract(T*(.35+.4*h1(f))+h1(f*3.));vec2 g=vec2((h1(f+floor(T*.4+h1(f*3.)))*2.-1.)*k+.2*sin(T*2.+f),-1.+2.3*t);sparks+=.0009/(dot(p-g,p-g)+.0002)*(1.-t);}c+=vec3(1.,.45,.12)*sparks*(.1+E);o=vec4(c/(1.+.3*c)+(h2(u*R+T)-.5)*.03,1);}`);

// Classical and calm: an evening sky for the birds
const evening=once(`void main(){${START}float s=u.y;vec3 hi=mix(vec3(.17,.23,.42),vec3(.22,.12,.33),.5+.5*sin(X*.9)),lo=mix(vec3(1.,.62,.38),vec3(1.,.5,.45),.5+.5*sin(X*.9+1.));vec3 c=mix(lo,hi,smoothstep(.0,.95,s+.12*n2(p*1.2)));
 vec2 sun=vec2(-Q.x*.6,-.35+.35*E);float d=length(p-sun);c+=vec3(1.,.72,.42)*(.85*smoothstep(.2+.16*I.y,.19+.155*I.y,d)+.32*exp(-d*2.)*(.6+.5*E+.9*I.y));float cl=fbm(p*vec2(.9,3.2)+vec2(T*.02+Y*.05,X*.3));c=mix(c,vec3(1.,.78,.7),.42*smoothstep(.48,.8,cl)*(1.-s*.5));
 for(int i=0;i<3;i++){float f=float(i),y=-.98+.2*(2.-f)+.17*fbm(vec2(p.x*(1.1+f*.5)+f*7.+T*.006*(f+1.),f))+I.y*(.1+.05*f)*(1.+sin(p.x*2.+f*2.+J.y*6.));if(i==0)for(int j=0;j<12;j++){vec4 n=N[j];if(n.y>6.)continue;vec2 q=p-vec2((n.x*2.-1.)*k*.9,.25+.6*sin(n.w*2.4)*.9);float w=n.z*min(1.,n.y*12.)*(exp(-n.y*3.)+.55*smoothstep(6.,1.,n.y)),z=length(q);vec2 b=abs(q);c+=vec3(1.,.95,.8)*w*(.00045/(z*z+.0003)+.35*exp(-z*(14.-7.*exp(-n.y*3.)))+smoothstep(.006,0.,min(b.x,b.y))*smoothstep(.22*exp(-n.y*1.5)+.03,0.,z))+vec3(1.,.9,.7)*.35*n.z*smoothstep(.012,0.,abs(z-n.y*.45))*exp(-n.y*2.6);}c=mix(c,mix(vec3(.45,.28,.4),vec3(.07,.05,.13),f/2.),smoothstep(.004,-.004,p.y-y));}o=vec4(c+(h2(u*R)-.5)*.02,1);}`);

// Lo-fi: a rainy night behind glass. Piano: windows light up. Guitar: a string of lamps. Bass: the warm lamp in the room. Drums: drops hit the glass.
const rain=once(`
vec3 city(vec2 p,float k,float s){vec3 c=mix(vec3(.3,.17,.36),vec3(.06,.08,.2),smoothstep(-.7,.9,p.y));c+=vec3(.35,.14,.2)*.55*exp(-abs(p.y+.35)*2.6);
 for(int j=0;j<3;j++){float f=float(j),w=.34-.05*f,x=p.x+f*3.3+X*.7+T*.004*(f+1.),n=floor(x/w),top=-.72+.95*h1(n+f*31.)*(1.-.24*f)+.2*(2.-f)*.7;float in_=smoothstep(s,-s,p.y-top)*smoothstep(0.,s+.004,min(fract(x/w)*w,w-fract(x/w)*w-.012));vec3 b=mix(vec3(.17,.13,.28),vec3(.05,.045,.11),f/2.);
  vec2 g=vec2(fract(x/w)*4.,p.y*13.),id=floor(g),q=abs(fract(g)-.5);float lit=step(.74,h2(id+vec2(n*4.,f*9.)));float pane=smoothstep(.36+s*5.,.3-s*5.,q.x)*smoothstep(.34+s*5.,.28-s*5.,q.y)*step(.5,id.x)*step(id.x,2.5)*step(g.y,top*13.-.6);b+=pane*lit*mix(vec3(1.,.62,.26),vec3(.6,.75,1.),step(.8,h2(id+n)))*.75;
  for(int i=0;i<8;i++){vec4 m=N[i];vec2 a=vec2((m.x*2.-1.)*k*.92,-.72+.85*h1(m.w+.5));float near=length((p-a)*vec2(1.,1.2));float on=m.z*min(1.,m.y*9.)*exp(-m.y*.55);b+=pane*step(near,.17)*on*vec3(1.,.74,.34)*1.5;}
  c=mix(c,b,in_);}
 for(int i=0;i<8;i++){vec4 m=N[i];c+=vec3(1.,.6,.25)*m.z*exp(-m.y*.9)*.28*exp(-6.*length(p-vec2((m.x*2.-1.)*k*.92,-.72+.85*h1(m.w+.5))));}
 for(int i=0;i<10;i++){float t=float(i)/9.;vec2 a=path(t*.8);vec2 q=vec2((1.-2.*t)*k*.96,(a.x*2.-1.)*.55+.18-.07*sin(t*18.8+T*.4));float z=length(p-q),R1=.05+.05*a.y;c+=mix(vec3(1.,.5,.25),vec3(1.,.36,.5),h1(float(i)))*(smoothstep(R1+s*2.+.01,R1-.01,z)*(.55+.45*smoothstep(R1*.5,R1,z))+.5*exp(-z*9.))*a.y*1.1;}
 return c;}
void main(){${START}vec2 q=p,off=vec2(0);float wet=0.;
 for(int j=0;j<2;j++){float f=float(j),n=7.+5.*f;vec2 g=p*n+f*7.,c=floor(g);float h=h2(c+f*50.),a=fract(T*.05+h*7.),r=(.16+.2*h)*smoothstep(0.,.05,a)*smoothstep(1.,.6,a)*step(.45,h);float hit=step(.86,h2(c+NK+f*3.));r=max(r,hit*.44*I.x);vec2 d=fract(g)-.5-(h22(c)-.5)*.45;d.x*=1.12;float z=length(d);float m=smoothstep(r,r-.09,z)*step(.04,r);off+=d*m/n*4.5;wet=max(wet,m);}
 for(int j=0;j<2;j++){float f=float(j),n=3.5+2.*f,x=p.x*n+f*3.1,c=floor(x),h=h1(c+f*17.),a=fract(T*(.05+.06*h)+h*9.),y=1.25-2.6*(a+.05*sin(a*40.)),wx=fract(x)-.5-.28*sin(p.y*5.+h*30.)*.5-(h-.5)*.3;vec2 d=vec2(wx/n,(p.y-y)*.62);float r=.022+.014*h,head=smoothstep(r,r*.45,length(d)),tail=smoothstep(r*.55,r*.2,abs(d.x))*smoothstep(0.,.05,p.y-y)*smoothstep(1.1,.1,p.y-y);off+=d*head*7.+vec2(d.x,0)*tail*5.;wet=max(wet,max(head,tail*.65));}
 vec3 c=mix(city(p,k,.03),city(p-off*2.2,k,.004)*1.18+.03,wet);c*=1.-.1*(1.-wet)*fbm(p*5.);
 vec2 l=vec2(PQ.x>0.?k:-k,-.75);c+=vec3(1.,.55,.22)*(.16+1.15*I.y)*exp(-length((p-l)*vec2(.7,1.))*(2.1-1.2*I.y));c+=wet*vec3(.75,.85,1.)*.3*I.x;c*=1.-.16*dot(p,p)/k;o=vec4(c+(h2(u*R+T)-.5)*.025,1);}`);

// Relaxing: the edge of the sea from above. Bass: the wave comes in. Guitar: light that wanders in the water. Piano: rings. Drums: foam.
const shore=once(`
float lace(vec2 p){float w=0.;for(int i=0;i<2;i++){vec2 n=floor(p),f=fract(p);float a=9.,b=9.;for(int y=-1;y<2;y++)for(int x=-1;x<2;x++){vec2 g=vec2(x,y),q=h22(n+g);q=.5+.38*sin(T*.7+6.28*q);float d=length(g+q-f);if(d<a){b=a;a=d;}else b=min(b,d);}w=max(w,smoothstep(.16,.02,b-a)*(1.-.35*float(i)));p=p*1.9+4.;}return w;}
void main(){${START}vec2 q=p+.1*vec2(sin(T*.16),cos(T*.13));float wob=.2*(fbm(q*1.2+vec2(T*.05,X))-.5)+.05*sin(q.x*3.+q.y*2.+T*.5);vec4 d=vec4(1.-p.y,k-p.x,1.+p.y,k+p.x);float go=.3+.12*sin(T*.45)+.42*I.y+.12*E;vec4 e=d-W*go*vec4(1.,1.2,1.,1.2)+(1.-W)*.5;float s=min(min(e.x,e.y),min(e.z,e.w))+wob;
 s=-log(exp(-7.*e.x)+exp(-7.*e.y)+exp(-7.*e.z)+exp(-7.*e.w))/7.+wob;float day=.5+.5*sin(X*.7);vec3 sand=mix(vec3(.93,.83,.68),vec3(.86,.72,.66),day)*(.93+.1*fbm(q*7.)+.04*h2(floor(u*R/2.)));sand*=1.-.05*smoothstep(.4,.6,n2(q*vec2(3.,14.)+fbm(q*3.)*3.));
 float rings=0.;for(int i=0;i<8;i++){vec4 n=N[i];float z=length(p-vec2((n.x*2.-1.)*k*.88,.72*sin(n.w*2.4)));float w=z-n.y*.24;rings+=n.z*exp(-n.y*.75)*min(1.,n.y*8.)*(sin(w*46.)*exp(-w*w*90.)+.45*exp(-z*z*60.)*exp(-n.y*2.));}
 vec2 gp=path((k-p.x*(PQ.x>0.?1.:-1.))/(2.*k)*.9);float light=gp.y*exp(-pow((p.y-(gp.x*2.-1.)*.75)*4.2,2.));
 float wet=smoothstep(.2+.1*I.y,.0,s);vec3 c=sand*(1.-.26*wet);c+=vec3(1.,.95,.85)*rings*.16+vec3(1.,.8,.42)*light*(.12+.5*lace(q*2.2))*.75;
 float deep=smoothstep(0.,-.9,s);vec3 sea=mix(mix(vec3(.5,.83,.78),vec3(.62,.8,.8),day),mix(vec3(.05,.4,.5),vec3(.14,.3,.47),day),pow(deep,.6));float net=lace(q*2.6+rings*.25);sea+=net*vec3(.9,1.,.9)*(.1+.95*light)*(1.-.5*deep)+vec3(1.,.93,.65)*light*.3+rings*.24;
 float in_=smoothstep(.006,-.006,s);c=mix(c,sea,in_*mix(.72,1.,smoothstep(0.,-.12,s)));
 float w=.035+.05*I.x+.03*E,foam=exp(-pow(s/w,2.))*(.55+.45*net);for(int i=1;i<3;i++){float f=float(i),a=s+.24*f+.06*sin(T*.4+f*2.);foam+=exp(-pow(a/(w*1.2),2.))*lace(q*4.5+f)*(.75-.2*f);}c=mix(c,vec3(1.,.995,.97),clamp(foam,0.,1.)*.93);
 c+=vec3(1.)*step(.985,h2(floor(u*R/3.)+NK))*I.x*in_*.5;o=vec4(c*(1.-.05*dot(p,p)),1);}`);

// Focus: a garden of raked sand. Everything is slow. Piano: rings from a note. Guitar: the rake. Bass: the rings around the stones grow. Drums: the ridges get a little deeper.
const zen=once(`
vec3 st[3];float kk;
float high(vec2 p){float x=p.y+.13*sin(p.x*1.1+X)+.1*(n2(p*.8+X)-.5);float f=sin(x*66.);
 vec2 g=path((kk-p.x*(PQ.x>0.?1.:-1.))/(2.*kk)*.9);float y=p.y-(g.x*2.-1.)*.7,m=smoothstep(.02,.16,g.y)*smoothstep(.2+.1*g.y,.17+.1*g.y,abs(y));f=mix(f,cos(y*105.)*1.7,m);f-=2.6*smoothstep(.02,.16,g.y)*exp(-pow((abs(y)-.19-.1*g.y)*48.,2.));
 for(int i=0;i<3;i++){float z=length((p-st[i].xy)*vec2(.86,1.)),r=st[i].z+.16+.3*I.y*(1.-.2*float(i));f=mix(f,cos((z-st[i].z)*66.),smoothstep(r+.012,r-.012,z));}
 f*=.8+.35*I.x;for(int i=0;i<7;i++){vec4 n=N[i];float z=length(p-vec2((n.x*2.-1.)*kk*.86,.7*sin(n.w*2.4))),r=.42*n.z*(1.-exp(-n.y*2.2)),a=min(1.,n.y*6.)*smoothstep(5.,2.,n.y);f=mix(f,cos((z-r)*66.)*1.3,smoothstep(r+.01,r-.01,z)*a*step(.05,n.z));}return f;}
void main(){${START}kk=k;st[0]=vec3(P*vec2(.85,.8),.17);st[1]=vec3(Q*vec2(.85,.8),.12);st[2]=vec3(P*vec2(.85,.8)+vec2(P.x>0.?-.27:.27,-.12),.075);
 float a=1.57+.65*sin(T*.05+X);vec3 sun=normalize(vec3(cos(a),sin(a),.75));vec2 e=vec2(.0035,0);float h=high(p),hx=high(p+e.xy),hy=high(p+e.yx);vec3 n=normalize(vec3(h-hx,h-hy,1.9));float l=dot(n,sun);
 float c0=mod(X,3.);vec3 base=c0<1.?vec3(.86,.83,.77):c0<2.?vec3(.78,.82,.82):vec3(.88,.8,.72);vec3 c=base*(.42+.85*l)*(.96+.06*h2(floor(u*R/1.5))+.05*fbm(p*3.));
 for(int i=0;i<7;i++){vec4 m=N[i];float z=length(p-vec2((m.x*2.-1.)*k*.86,.7*sin(m.w*2.4)));c+=vec3(1.,.86,.6)*.2*m.z*exp(-m.y*1.6)*exp(-z*z*14.);}
 for(int i=0;i<3;i++){vec2 d=p-st[i].xy;float r=st[i].z;d+=.03*(vec2(n2(p*5.+float(i)*9.),n2(p*5.+30.))-.5);float sh=length((d+sun.xy*r*.55)*vec2(.86,1.))-r;c*=1.-.42*smoothstep(.09,-.03,sh);float z=length(d*vec2(.86,1.))/r;if(z<1.03){vec3 m=normalize(vec3(d/r,sqrt(max(0.,1.-z*z))+.12));m=normalize(m+.35*(vec3(fbm(p*9.+3.),fbm(p*9.+8.),.5)-.5));float li=max(0.,dot(m,sun));vec3 q=mix(vec3(.2,.21,.23),vec3(.34,.33,.32),fbm(p*14.))*(.35+1.25*li);q=mix(q,vec3(.3,.42,.2)*(.4+li),smoothstep(.52,.68,fbm(p*6.+float(i)*4.))*smoothstep(.2,.8,m.y+.4));c=mix(c,q,smoothstep(1.02,.98,z));}}
 o=vec4(c*(1.-.09*dot(p,p)/k),1);}`);

const show=once('void main(){vec2 u=gl_FragCoord.xy/R;o=vec4(texture(a,vec2(u.x,1.-u.y)).rgb,1);}');
const plain=(fs,o)=>()=>({...o,draw:()=>draw(fs())});
const WORLDS={
  pop:plain(candy,{pace:5,stay:4,most:1000}),
  sedih(){
    const both=[0,1].map(()=>({t:texture(),f:gl.createFramebuffer()}));let ww=0,hh=0;
    return {pace:1.6,stay:6,most:1280,draw(){const a=floor(w*.75),b=floor(h*.75);if(abs(a-ww)>2||abs(b-hh)>2){ww=a;hh=b;for(const x of both){gl.bindTexture(gl.TEXTURE_2D,x.t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA16F,ww,hh,0,gl.RGBA,gl.HALF_FLOAT,null);gl.bindFramebuffer(gl.FRAMEBUFFER,x.f);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,x.t,0);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT)}}
      draw(inkFlow(),both[1].f,ww,hh,both[0].t);both.reverse();draw(inkShow(),null,w,h,both[0].t)}}},
  edm:plain(room,{pace:6,stay:3.6,most:1000}),
  hiphop:plain(tiles,{pace:5,stay:4.5,most:1600}),
  lofi:plain(rain,{pace:1.2,stay:9,most:1100}),
  relaks:plain(shore,{pace:.8,stay:10,most:1100}),
  fokus:plain(zen,{pace:.45,stay:16,most:1300}),
  jazz:plain(paper,{pace:1.8,stay:6,most:1100}),
  rock:plain(plates,{pace:9,stay:3.2,most:1000}),
  klasik(){ // A flock. Every bird follows a point that dances around one of the two places.
    const n=5200,x=new Float32Array(n*4),v=new Float32Array(n*3),own=Float32Array.from({length:n},random),off=Float32Array.from({length:n*3},()=>(random()+random()+random()-1.5)*1.1);for(let i=0;i<n;i++){x[i*4]=(random()-.5)*2;x[i*4+1]=(random()-.5);x[i*4+2]=random()-.5}
    const buf=gl.createBuffer(),vao=gl.createVertexArray();gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,x,gl.DYNAMIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,4,gl.FLOAT,false,0,0);
    const p=program(`#version 300 es
precision highp float;in vec2 q;in vec2 q2;out vec4 o;flat in float an,fl,deep;void main(){vec2 p=gl_PointCoord*2.-1.;p.y=-p.y;float c=cos(an),s=sin(an);p=mat2(c,-s,s,c)*p;float w=abs(p.y);float y=p.x+.55*w*w-fl*w*.7+.1;float d=abs(y)-.2*(1.-w)-.03;if(d>.05||w>.95)discard;o=vec4(mix(vec3(.05,.03,.1),vec3(.42,.26,.4),deep),1.);}`.replace('in vec2 q;in vec2 q2;',''),`#version 300 es
layout(location=0) in vec4 a;uniform vec2 R;uniform float T;flat out float an,fl,deep;void main(){float z=1.6/(1.6-a.z);gl_Position=vec4(a.x*z*R.y/R.x,a.y*z,0,1);gl_PointSize=max(2.5,R.y*.0115*z*z);an=a.w;fl=sin(T*5.+float(gl_VertexID)*1.7);deep=clamp(.45-a.z*.6,0.,1.);}`);
    let clock=random()*50,first=true;
    return {pace:.75,stay:10,most:1600,draw(dt,hits,hot){
      clock+=dt*(.16+.16*E_);const k=w/h,s=clock,speed=.22+.2*E_,wide=.16+.36*heat+.16*bass,ex=hits[0]||hits[1]?(.35+.4*E_)*max(kick.v,snare.v):0,lift=clamp(cast[2]*1.3)*(1-max(solo[0],solo[1],solo[3])),dirn=P[0]>0?1:-1,line=[];for(let i=0;i<=40;i++)line.push((path(i/40*.85)*2-1)*.8);
      for(let i=0;i<n;i++){let o=own[i],j=i*4,m=i*3,g=i%3===0?1:0,cx=(g?Q[0]:P[0])*k*.72,cy=(g?Q[1]:P[1])*.55+.12,r=wide*(.8+.7*lv[floor(o*23)]*heat),u=off[m],e=off[m+1],z=off[m+2],a=s*(g?-.8:.8)+u*1.6,
          // The flock is a cloth that folds over itself while it turns
          lx=u*1.9+.45*sin(e*3+s),ly=e*(.35+.55*sin(s*.6+u*2.2)**2)+.5*sin(u*2.6+s*1.1),tx=cx+(cos(a*.35)*lx-sin(a*.35)*ly)*r*1.5,ty=cy+(sin(a*.35)*lx*.7+cos(a*.35)*ly)*r*1.15,tz=(z+.6*sin(u*3+s))*r*1.6,follow=(g||solo[2]>.4?1:.25)*lift,qa=clamp(u*.62+.5),py=line[floor(qa*40)]+(e*.5+.12*sin(u*9+T*2))*(.22+.5*ring[2])*(.4+qa),px=(1-2*qa)*k*.95*dirn;tx+=(px-tx)*follow;ty+=(py-ty)*follow;if(first){x[j]=tx;x[j+1]=ty;x[j+2]=clamp(tz,-1,.8)}const dx=tx-x[j],dy=ty-x[j+1],dz=tz-x[j+2];
        // A slow wind that all of them share
        const wx=sin(x[j+1]*4+T*.9)+.6*sin(x[j+2]*5-T),wy=cos(x[j]*3.2-T*.8);
        v[m]+=(dx*5.5*speed+wx*.2-v[m]*2.4)*dt;v[m+1]+=(dy*5.5*speed+wy*.16-v[m+1]*2.4)*dt;v[m+2]+=(dz*1.2-v[m+2]*2)*dt;if(ex){const q=(.7+.7*solo[0])*ex*(.4+o);v[m]+=(x[j]-cx)*q/(.25+hypot(x[j]-cx,x[j+1]-cy));v[m+1]+=(x[j+1]-cy)*q/(.25+hypot(x[j]-cx,x[j+1]-cy))}
        const fast_=hypot(v[m],v[m+1]),most_=.3+.12*E_;if(fast_>most_){v[m]*=most_/fast_;v[m+1]*=most_/fast_}
        x[j]+=v[m]*dt;x[j+1]+=v[m+1]*dt;x[j+2]=clamp(x[j+2]+v[m+2]*dt,-1,.8);const turn_=((atan2(v[m+1],v[m])-x[j+3]+PI)%TAU+TAU)%TAU-PI;x[j+3]+=turn_*(1-exp(-dt*4))}first=false;
      draw(evening());gl.useProgram(p.p);gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferSubData(gl.ARRAY_BUFFER,0,x);gl.uniform2f(p.u('R'),w,h);gl.uniform1f(p.u('T'),T%600);gl.drawArrays(gl.POINTS,0,n)}}},
  akustik(){ // A garden in batik. Stems grow in from the sides, and the notes open the flowers.
    const c=document.createElement('canvas'),g=c.getContext('2d'),t=texture(),vines=[],ground=document.createElement('canvas');let H=900,W=1600,shade=0,made='';
    const SETS=[['#14264a','#1c3562','#f3e3c3','#d9653b','#e9a93a','#5f9c8b'],['#3a1420','#521d2c','#f7dfc0','#ef8b4b','#e8c15a','#7fa77a'],['#0f3a37','#164c47','#f6ead0','#e2725b','#f2b84b','#9cc28b']];let set=SETS[0];
    const cloth=()=>{ground.width=W;ground.height=H;const q=ground.getContext('2d');q.fillStyle=set[0];q.fillRect(0,0,W,H);q.strokeStyle=set[1];q.lineWidth=2;const s=74;for(let y=0;y<H+s;y+=s)for(let x=(y/s%2)*s/2;x<W+s;x+=s){q.beginPath();for(let i=0;i<4;i++){const a=i*PI/2+PI/4;q.moveTo(x,y);q.quadraticCurveTo(x+cos(a-.5)*24,y+sin(a-.5)*24,x+cos(a)*32,y+sin(a)*32);q.quadraticCurveTo(x+cos(a+.5)*24,y+sin(a+.5)*24,x,y)}q.stroke();q.fillStyle=set[1];q.beginPath();q.arc(x+s/2,y,3,0,TAU);q.fill()}
      q.strokeStyle='#ffffff0c';q.lineWidth=1;for(let i=0;i<150;i++){let x=random()*W,y=random()*H,a=random()*TAU;q.beginPath();q.moveTo(x,y);for(let k=0;k<9;k++){a+=(random()-.5)*1.3;x+=cos(a)*26;y+=sin(a)*26;q.lineTo(x,y)}q.stroke()}};
    const seed=()=>{let s=0,r=random()*(side[0]+side[1]+side[2]+side[3]+.01);while(s<3&&(r-=side[s])>0)s++;const u=.08+.84*random(),[x,y,a]=[[u*W,-10,PI/2],[W+10,u*H,PI],[u*W,H+10,-PI/2],[-10,u*H,0]][s];vines.push({p:[[x,y]],a:a+(random()-.5)*.7,b:(random()<.5?-1:1)*(.5+random()),parts:[],age:0,len:0,max:26+random()*30,w:5+random()*5,s:random()*99})};
    const petal=(x,y,a,l,w_,col,line)=>{g.beginPath();g.moveTo(x,y);const ex=x+cos(a)*l,ey=y+sin(a)*l,nx=-sin(a)*w_,ny=cos(a)*w_;g.bezierCurveTo(x+cos(a)*l*.35+nx,y+sin(a)*l*.35+ny,x+cos(a)*l*.8+nx,y+sin(a)*l*.8+ny,ex,ey);g.bezierCurveTo(x+cos(a)*l*.8-nx,y+sin(a)*l*.8-ny,x+cos(a)*l*.35-nx,y+sin(a)*l*.35-ny,x,y);g.fillStyle=col;g.fill();if(line){g.strokeStyle=line;g.lineWidth=2.4;g.stroke()}};
    let hold=0,fall=[];
    return {pace:2.4,stay:5,most:1400,draw(dt,hits,hot){
      const ww=floor(900*clamp(w/h,.45,2.4)),id=ww+'|'+floor(phrase/5)%3;if(made!==id){made=id;W=c.width=ww;H=c.height=900;set=SETS[floor(phrase/5)%3];cloth()}
      hold+=dt*(.25+.7*heat);if((hold>1||fresh[2])&&vines.length<28){hold=0;seed()}const pluck=ring[2]*(1-max(solo[0],solo[1],solo[3]));
      for(const v of vines){v.age+=dt;let room=dt*(4+6*heat+44*pluck);v.len+=v.len<v.max?room:0;
        while(v.p.length<v.len){const e=v.p[v.p.length-1],i=v.p.length,to=atan2((i%2?P:Q)[1]*-H/2+H/2-e[1],P[0]*W/2+W/2-e[0]);let d=((to-v.a+PI)%TAU+TAU)%TAU-PI;v.a+=d*.035+v.b*.1*sin(i*.16+v.s)+v.b*(i>v.max*.72?.2:0);v.p.push([e[0]+cos(v.a)*19,e[1]+sin(v.a)*19]);if(i%3===0)v.parts.push({i,k:'leaf',s:i%2?1:-1,g:0,r:.7+.6*random(),n:0})}}
      // Every note of the piano opens a flower: low ones large, high ones small, from left to right
      if(fresh[3]){const want=(.06+.88*notes[0].x)*W;let best=null,far=1e9;for(const v of vines)for(let i=3;i<v.p.length-2;i+=2){const d=abs(v.p[i][0]-want)+random()*90+(v.parts.some(o=>o.k!=='leaf'&&abs(o.i-i)<4)?500:0);if(d<far){far=d;best=[v,i]}}
        if(far>170){const v={p:[],a:0,b:1,parts:[],age:3,len:0,max:0,w:4.5,s:random()*60},x=want+(random()-.5)*70,y=H*(.14+.72*random());let a=PI/2+(random()-.5);const pts=[[x,y]];for(let i=0;i<9;i++){a+=.17*(notes[0].id%2?1:-1);pts.push([pts[i][0]+cos(a)*17,pts[i][1]+sin(a)*17])}v.p=pts.reverse();v.parts.push({i:3,k:'leaf',s:1,g:0,r:.8,n:0},{i:5,k:'leaf',s:-1,g:0,r:.7,n:0});vines.push(v);best=[v,8]}
        if(best){const big=notes[0].x<.5;best[0].parts.push({i:best[1],k:big?'big':'bud',g:0,r:(1.35-.75*notes[0].x)*(big?1:1.5),n:5+floor(random()*4),c:3+floor(random()*2),s:1,b:0,t:T})}}
      if(fresh[0]&&fall.length<150)for(let i=0;i<(fresh[0]===2?14:7)*(1+solo[0]);i++)fall.push({x:random()*W,y:random()*H*.8,vx:(random()-.5)*500,vy:-120-random()*320,a:random()*TAU,s:(random()-.5)*9,r:16+random()*26,c:3+floor(random()*2),t:0});
      for(let i=vines.length-1;i>=0;i--)if(vines[i].age>11+vines[i].s*.05)vines.splice(i,1);
      g.setTransform(1,0,0,1,0,0);g.drawImage(ground,0,0);const lift=1+.03*amp[0];g.translate(W/2,H/2);g.scale(lift,lift);g.translate(-W/2,-H/2);g.lineCap=g.lineJoin='round';
      const sway=(q,s)=>[q[0]+sin(T*1.1+q[1]*.006+s)*(5+20*amp[1])+(random()-.5)*7*amp[0],q[1]+cos(T*.9+q[0]*.006+s)*(4+16*amp[1])];
      // Bass: great fans of leaves that open from the edge
      {const b=amp[1],edge=side[0]>side[2]?-1:1;for(const [cx_,q] of [[(.12+.76*deep_)*W,1],[(.88-.76*deep_)*W,.55]]){const l=(90+390*b)*q,y=edge>0?H+14:-14;for(let i=0;i<9;i++){const a=-edge*PI/2+(i-4)*.33*(.55+.45*b)+.03*sin(T*2+i);petal(cx_,y,a,l*(1-.05*abs(i-4)),l*.15,i%2?set[1]:set[5],set[2]);petal(cx_,y,a,l*.62*(1-.05*abs(i-4)),l*.07,i%2?set[5]:set[4],null)}}}
      for(const v of vines){if(v.p.length<2)continue;const life=clamp((11+v.s*.05-v.age)/1.6),m=min(v.p.length,max(2,floor(v.p.length*life))),pts=v.p.slice(0,m).map(q=>sway(q,v.s));
        for(const [col,wd] of [[set[0],v.w+7],[set[2],v.w]]){g.strokeStyle=col;for(let part=0;part<3;part++){const a=floor(m*part/3),b=min(m,floor(m*(part+1)/3)+1);if(b-a<2)continue;g.lineWidth=max(1.5,wd*(1-.28*part));g.beginPath();g.moveTo(...pts[a]);for(let i=a+1;i<b;i++)g.lineTo(...pts[i]);g.stroke()}}
        for(const o of v.parts){o.g+=(1-o.g)*(1-exp(-dt*5));if(o.i>=m-1)continue;const [x,y]=pts[o.i],q=pts[o.i+1],a=atan2(q[1]-y,q[0]-x);
          if(o.k==='leaf')petal(x,y,a+o.s*(.95+.18*sin(T*1.7+o.i)+.5*amp[0]),60*o.r*o.g*life,17*o.r*o.g,o.i%2?set[5]:set[1],set[2])}}
      for(const v of vines){const life=clamp((11+v.s*.05-v.age)/1.6),m=min(v.p.length,max(2,floor(v.p.length*life)));for(const o of v.parts){if(o.k==='leaf'||o.i>=m-1)continue;const [x,y]=sway(v.p[o.i],v.s),l=max(0,1-(T-o.t)*1.6),r=(o.k==='big'?92:48)*o.r*o.g*(1+.4*l+.08*amp[0]),sp=T*.12*(o.n%2?1:-1)+o.i;
          for(let i=0;i<o.n;i++)petal(x,y,sp+i/o.n*TAU,r,r*.36,set[o.c],set[2]);for(let i=0;i<o.n;i++)petal(x,y,sp+(i+.5)/o.n*TAU,r*.55,r*.2,set[7-o.c],null);g.beginPath();g.arc(x,y,r*.17,0,TAU);g.fillStyle=set[2];g.fill();g.fillStyle=set[0];for(let i=0;i<6;i++){const a=i/6*TAU-sp;g.beginPath();g.arc(x+cos(a)*r*.1,y+sin(a)*r*.1,r*.022+1,0,TAU);g.fill()}}}
      for(let i=fall.length-1;i>=0;i--){const f=fall[i];f.t+=dt;if(f.t>2.4){fall.splice(i,1);continue}f.vy+=520*dt;f.vx*=exp(-dt);f.vy*=exp(-dt*.8);f.x+=f.vx*dt;f.y+=f.vy*dt;f.a+=f.s*dt;petal(f.x,f.y,f.a,f.r*1.7,f.r*.6*abs(cos(f.a*1.3))+2,set[f.c],set[2])}
      gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);draw(show(),null,w,h,t)}}},
};

let world=null,name='';
function wear(n){name=n;world=WORLDS[n]();told=null;scale=min(1,scale*1.25);next()}
let slowFor=0,ms=12,box=[1280,720],slow=24; // box: how large the picture is shown. slow: a picture that takes more milliseconds than this is late.
function size(){const [cw,ch]=box,q=min(1,(world?.most||1600)/cw)*scale,a=max(2,floor(cw*q)),b=max(2,floor(ch*q));if(a!==w||b!==h){w=cv.width=a;h=cv.height=b}}
function frame(b,real,took=real){
  const dt=clamp(real,.001,.05);T+=dt;if(!world)return;
  if(took<.12)ms+=(took*1000-ms)*.04;if(ms>slow&&(slowFor+=dt)>1.5&&scale>.45){scale*=.82;slowFor=0;ms=16}else if(ms<=slow)slowFor=0; // A slow computer gets a softer picture, not a jerky one
  size();const hits=hear(b,dt),x=b.band;if(x&&!x[0]){kick.v=snare.v=hat.v=0;hits.fill(false)}else if(x&&told){if(x[1]!==told[1]){if(kick.since>.1)kick.n++;kick.v=max(kick.v,.6+.4*x[2]);hits[0]=true}if(x[3]!==told[3]){if(snare.since>.1)snare.n++;snare.v=max(snare.v,.6+.4*x[4]);hits[1]=true}}play(x,dt);since+=dt;way+=dt*(.12+1.1*heat*heat+.5*bass*heat+.5*kick.v*heat);
  const hot=wasHot?heat>.36:heat>.55;if(hot!==wasHot){wasHot=hot;next()}else if(hits[0]&&since>world.stay*(hot?1:1.7)||since>world.stay*2.6)next();
  const k=world.pace*(hot?1:.4);for(let i=0;i<8;i++){vel[i]+=((go[i]-[...P,...Q,...side][i])*k*k-vel[i]*k*1.25)*dt}
  P[0]+=vel[0]*dt;P[1]+=vel[1]*dt;Q[0]+=vel[2]*dt;Q[1]+=vel[3]*dt;for(let i=0;i<4;i++)side[i]=max(0,side[i]+vel[4+i]*dt);turn+=(turnTo-turn)*(1-exp(-dt*world.pace*.7));
  world.draw(dt,hits,hot);
}
return {canvas:cv,frame,wear,next,alone:i=>only=i,calm:v=>calm=v,size:(a,b,c)=>{box=[a,b];slow=c},lost:()=>gl.isContextLost(),names:Object.keys(WORLDS),state:()=>({name,heat:+heat.toFixed(2),k:kick.n,s:snare.n,cast:cast.map(v=>+v.toFixed(1)),solo:solo.map(v=>+v.toFixed(1)),phrase,w,h,ms:+ms.toFixed(1)})};
}
