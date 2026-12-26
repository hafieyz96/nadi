'use strict';
// The song of this page. Every sound is made here with Web Audio: there are no recordings.
// The same notes go to the picture through `told`, also when the sound is off.
const Music=(()=>{
  const BPM=132,BEAT=60/BPM,STEP=BEAT/4,BAR=BEAT*4;
  const ROOT=[45,41,48,43],CHORD=[[57,60,64],[57,60,65],[55,60,64],[55,59,62]]; // Am F C G
  const SCALE=[69,72,74,76,79,81,84,86]; // A minor pentatonic
  // The solo, eight bars: [step, note, length, bend]
  const LEAD=[[[0,69,2],[2,72,2],[4,76,4],[8,74,2],[10,72,2],[12,69,4]],[[0,72,6,1],[6,76,2],[8,77,4],[12,76,4]],[[0,79,3],[3,76,3],[6,79,2],[8,84,8,1]],[[0,83,2],[2,79,2],[4,74,4],[8,76,8,1]],
    [69,72,74,76,79,76,74,72,76,79,81,84,81,79,76,74].map((n,i)=>[i,n,1]),[[0,81,8,1],[8,77,8,1]],[72,76,79,84,79,76,72,76,79,84,88,84,79,76,79,84].map((n,i)=>[i,n,1]),[[0,83,6],[6,86,10,1]]];
  // What plays in each part. drums: 1 light, 2 full. high: 'g'uitar, 'k'eys, 'b'oth in turns.
  const PARTS=[{drums:2,bass:1,high:'g',arp:1},{drums:2,bass:1},{drums:2,bass:1,high:'b'},{drums:1,bass:1,pad:1,lead:1},{drums:2,bass:1,high:'g'},{drums:2,bass:1,high:'b',arp:1}];
  let ac=null,out,dirty,wet,muffle,voice,ears,noise,sound=false,shift=0,playing=true,stopped=0,paused=0;
  let next=0,step=0,part=0,want=0,energy=3,mine=null,leadUntil=0;
  const told=[],bands=new Float32Array(24);
  const clock=()=>(sound&&ac.state==='running'?ac.currentTime+shift:performance.now()/1000)-paused;
  const now=()=>playing?clock():stopped;
  const at=t=>Math.max(ac.currentTime,t+paused-shift); // Song time to audio time

  function build(){
    ac=new (window.AudioContext||window.webkitAudioContext)({latencyHint:'interactive'});
    out=ac.createGain();out.gain.value=0;const press=ac.createDynamicsCompressor();press.threshold.value=-14;press.ratio.value=5;press.attack.value=.004;press.release.value=.16;
    muffle=ac.createBiquadFilter();muffle.type='lowpass';muffle.frequency.value=19000;
    ears=ac.createAnalyser();ears.fftSize=4096;ears.smoothingTimeConstant=.5;
    // The last stage rounds off peaks, so that nothing crackles
    const round=ac.createWaveShaper(),soft=new Float32Array(2048);for(let i=0;i<2048;i++)soft[i]=Math.tanh((i/1023.5-1)*1.6)*.95;round.curve=soft;const down=ac.createGain();down.gain.value=.5;
    press.connect(down).connect(round);round.connect(ears);round.connect(muffle).connect(out).connect(ac.destination);Music.bus=press;
    noise=ac.createBuffer(1,ac.sampleRate*2,ac.sampleRate);const d=noise.getChannelData(0);for(let i=0;i<d.length;i++)d[i]=Math.random()*2-1;
    const room=ac.createBuffer(2,ac.sampleRate*1.8,ac.sampleRate);for(let c=0;c<2;c++){const r=room.getChannelData(c);for(let i=0;i<r.length;i++)r[i]=(Math.random()*2-1)*(1-i/r.length)**3}
    const hall=ac.createConvolver();hall.buffer=room;wet=ac.createGain();wet.gain.value=.3;wet.connect(hall).connect(press);
    // An amplifier and its box
    dirty=ac.createGain();const amp=ac.createWaveShaper(),box=ac.createBiquadFilter(),low=ac.createBiquadFilter(),level=ac.createGain(),curve=new Float32Array(1024);
    for(let i=0;i<1024;i++)curve[i]=Math.tanh((i/512-1)*9);amp.curve=curve;amp.oversample='2x';box.type='lowpass';box.frequency.value=3600;low.type='highpass';low.frequency.value=90;level.gain.value=.17;
    dirty.connect(amp).connect(box).connect(low).connect(level).connect(press);level.connect(wet);
  }
  function osc(type,f,t,len,to,gain,attack=.004,detune=0){
    const o=ac.createOscillator(),g=ac.createGain();o.type=type;o.frequency.setValueAtTime(f,t);o.detune.value=detune;
    g.gain.setValueAtTime(.0001,t);g.gain.linearRampToValueAtTime(gain,t+attack);g.gain.exponentialRampToValueAtTime(.0001,t+attack+len);
    o.connect(g).connect(to);o.start(t);o.stop(t+attack+len+.05);return o;
  }
  function hiss(t,len,type,f,gain,q=.8){
    const s=ac.createBufferSource(),b=ac.createBiquadFilter(),g=ac.createGain();s.buffer=noise;b.type=type;b.frequency.value=f;b.Q.value=q;
    g.gain.setValueAtTime(gain,t);g.gain.exponentialRampToValueAtTime(.0001,t+len);s.connect(b).connect(g);g.connect(Music.bus);if(len>.5)g.connect(wet);s.start(t,Math.random());s.stop(t+len);
  }
  const hz=m=>440*2**((m-69)/12);
  const PLAY={
    kick(t,p){const o=osc('sine',170,t,.3,Music.bus,1*p,.002);o.frequency.exponentialRampToValueAtTime(44,t+.11);hiss(t,.02,'highpass',2500,.3*p)},
    snare(t,p){hiss(t,.19,'bandpass',2100,.85*p,.6);const o=osc('triangle',240,t,.12,Music.bus,.5*p,.002);o.frequency.exponentialRampToValueAtTime(150,t+.08);hiss(t,.13,'highpass',5500,.3*p)},
    hat(t,p){hiss(t,p>.75?.22:.05,'highpass',8200,.24*p)},
    crash(t,p){hiss(t,1.7,'highpass',5200,.38*p);hiss(t,.5,'bandpass',3300,.2*p)},
    bass(t,m,len){const f=ac.createBiquadFilter();f.type='lowpass';f.frequency.setValueAtTime(1300,t);f.frequency.exponentialRampToValueAtTime(190,t+len);f.connect(Music.bus);osc('sawtooth',hz(m),t,len,f,.4);osc('sine',hz(m),t,len,Music.bus,.32)},
    guitar(t,m,len,hard){const to=hard?dirty:Music.bus,g=hard?.3:.09;for(const [d,c] of hard?[[0,-7],[0,8],[7,3],[12,-4]]:[[0,0],[0,6]])osc('sawtooth',hz(m+d),t,len,to,g,.004,c);if(!hard)osc('triangle',hz(m),t,len*1.4,wet,.2)},
    keys(t,m,len){osc('triangle',hz(m),t,len,Music.bus,.26);osc('sine',hz(m)*2,t,len*.6,Music.bus,.09);osc('sine',hz(m)*4,t,.08,wet,.1)},
    arp(t,m){osc('square',hz(m),t,.11,Music.bus,.035);osc('square',hz(m),t,.09,wet,.05)},
    pad(t,m,len){osc('sawtooth',hz(m),t,len,wet,.05,.3,-8);osc('sawtooth',hz(m),t,len,wet,.05,.3,8)},
    lead(t,m,len,bend){const f=ac.createBiquadFilter();f.type='lowpass';f.frequency.value=3400;f.Q.value=2;f.connect(Music.bus);f.connect(wet);
      for(const [type,c,g] of [['sawtooth',-5,.15],['square',6,.08]]){const o=osc(type,hz(m),t,len+.08,f,g,.008,c);if(bend){o.frequency.setValueAtTime(hz(m-2),t);o.frequency.exponentialRampToValueAtTime(hz(m),t+.13);const v=ac.createOscillator(),d=ac.createGain();v.frequency.value=6;d.gain.setValueAtTime(0,t);d.gain.linearRampToValueAtTime(28,t+len);v.connect(d).connect(o.detune);v.start(t);v.stop(t+len+.2)}}},
  };
  // How each sound looks in the 24 ranges when nobody can hear it
  const SHAPE={kick:[0,5,1],snare:[8,19,.75],hat:[18,24,.6],crash:[14,24,1],bass:[2,8,.7],guitar:[6,17,.7],keys:[8,16,.65],arp:[13,20,.45],pad:[7,14,.4],lead:[11,20,.8]};
  function cue(type,t,...a){ // Play a sound, and tell the picture
    if(sound&&playing&&ac.state==='running')PLAY[type](at(t),...a);
    if(type!=='arp'||!sound)told.push({t,type,a});
  }
  function bar(s,t){ // One sixteenth
    const P=PARTS[part],n=s%16,b=Math.floor(s/16),r=ROOT[b%4],c=CHORD[b%4],hard=energy>=3,fill=b%4===3&&n>=12;
    if(s===0){cue('crash',t,.9);told.push({t,type:'drop',a:[]})}else if(n===0&&b%8===0)cue('crash',t,.7);
    if(P.drums===2||P.drums&&energy>1){
      if(energy===4&&P.drums===2?n%2===0:n%4===0||hard&&P.drums===2&&(n===10||n===7&&b%2))if(energy||n%8===0)cue('kick',t,n%4===0?1:.7);
      if(energy&&(n===4||n===12))cue('snare',t,P.drums===2?1:.6);if(fill&&hard&&n>12)cue('snare',t,.55+.1*(n-12));
      if(n%4===2)cue('hat',t,energy>1?.9:.5);else if(energy>1)cue('hat',t,.4);
    }
    if(P.bass&&[0,3,6,8,11,14].includes(n))cue('bass',t,(n===14?r:r-12),STEP*2.4);
    const guitar=P.high==='g'||P.high==='b'&&b%8<4;
    if(guitar&&(energy===4?[0,2,3,6,8,10,11,14]:[0,3,6,10,12]).includes(n))cue('guitar',t,r,STEP*(n===12||n===6?4:2.4),hard);
    if(P.high==='b'&&!guitar&&n%2===0)cue('keys',t,c[[0,1,2,1,2,1,0,2][n/2]]+(n>7?12:0),.5);
    if(P.arp&&energy>0)cue('arp',t,c[n%3]+(n%4===3?24:12));
    if(P.pad&&n===0)for(const m of c)cue('pad',t,m,BAR);
    if(P.lead){
      if(mine!==null){if(n%2===0){cue('lead',t,mine,STEP*2,0)}leadUntil=t}
      else if(t>leadUntil+BEAT)for(const [k,m,len,bend] of LEAD[b%8])if(k===n)cue('lead',t,m,len*STEP,bend);
    }
  }
  function run(){
    if(!playing)return;const t=now();if(t-next>.4)next=t+.05;
    while(next<t+.12){
      if(step%4===0&&want!==part){part=want;step=0;told.push({t:next,type:'part',a:[part]})}
      if(step===0&&!run.told){run.told=true;told.push({t:next,type:'part',a:[part]})}
      bar(step,next);step++;next+=STEP;
    }
  }
  const range=[];
  function hear(){ // 24 levels from 0 to 1
    if(sound&&playing&&ac.state==='running'){
      if(!range.length){for(let i=0;i<=24;i++)range.push(45*(13000/45)**(i/24)/ac.sampleRate*4096);hear.data=new Uint8Array(ears.frequencyBinCount);ears.minDecibels=-88;ears.maxDecibels=-20}
      ears.getByteFrequencyData(hear.data);
      for(let i=0;i<24;i++){let top=0;for(let k=Math.floor(range[i]);k<=Math.max(range[i],range[i+1]-1);k++)top=Math.max(top,hear.data[k]);bands[i]=Math.min(1,Math.max(0,top/255*1.25-.28+i*.008))}
    }else for(let i=0;i<24;i++)bands[i]*=playing?.88:.8;
    return bands;
  }
  const feel=(type,p=1)=>{if(sound&&playing)return;const s=SHAPE[type];if(s)for(let i=s[0];i<s[1];i++)bands[i]=Math.max(bands[i],Math.min(1,s[2]*p*(.75+.3*Math.random())))};
  async function turn(on){
    if(on){
      if(!ac)build();const t=now();await ac.resume();
      shift=t+paused-ac.currentTime;sound=true;out.gain.cancelScheduledValues(ac.currentTime);out.gain.setTargetAtTime(.75,ac.currentTime,.04);
      // The song opens with a bang when it is first heard
      if(!turn.done){turn.done=true;step=0;next=t+.06}
    }else if(ac){const t=now();out.gain.setTargetAtTime(0,ac.currentTime,.03);sound=false;paused+=performance.now()/1000-paused-t;setTimeout(()=>{if(!sound)ac.suspend()},200)}
  }
  function scream(on){
    if(!sound)return;
    if(on&&!voice){
      const t=ac.currentTime,g=ac.createGain(),mix=ac.createGain(),grit=ac.createWaveShaper(),curve=new Float32Array(512);for(let i=0;i<512;i++)curve[i]=Math.tanh((i/256-1)*5);grit.curve=curve;
      const all=[];for(const [f,c] of [[392,-9],[392,11],[196,0]]){const o=ac.createOscillator();o.type='sawtooth';o.frequency.setValueAtTime(f*.7,t);o.frequency.exponentialRampToValueAtTime(f,t+.16);o.frequency.linearRampToValueAtTime(f*1.13,t+4);o.detune.value=c;const v=ac.createOscillator(),d=ac.createGain();v.frequency.value=6.3;d.gain.value=26;v.connect(d).connect(o.detune);v.start(t);o.connect(mix);o.start(t);all.push(o,v)}
      const s=ac.createBufferSource(),q=ac.createGain();s.buffer=noise;s.loop=true;q.gain.value=.9;s.connect(q).connect(mix);s.start(t);all.push(s);
      for(const [f,w,k] of [[850,5,1],[1250,7,.7],[2800,8,.5]]){const b=ac.createBiquadFilter();b.type='bandpass';b.frequency.value=f;b.Q.value=w;const h=ac.createGain();h.gain.value=k*1.6;mix.connect(b).connect(h).connect(grit)}
      grit.connect(g);g.connect(Music.bus);g.connect(wet);g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(.34,t+.06);voice={g,all};
    }else if(!on&&voice){const t=ac.currentTime,{g,all}=voice;voice=null;g.gain.cancelScheduledValues(t);g.gain.setTargetAtTime(0,t,.09);for(const o of all)o.stop(t+.7)}
  }
  document.addEventListener('visibilitychange',()=>{if(!sound||!playing)return;if(document.hidden)ac.suspend();else{const t=performance.now()/1000;ac.resume().then(()=>{shift=t-ac.currentTime})}});
  return {BEAT,BAR,SCALE,told,run,now,hear,feel,turn,scream,cue,bus:null,
    get sound(){return sound},get playing(){return playing},get part(){return part},get late(){return sound?ac.outputLatency||0:0},
    set want(v){want=v},set energy(v){energy=v},set mine(v){mine=v},
    set far(v){if(ac)muffle.frequency.setTargetAtTime(v?700:19000,ac.currentTime,.25)},
    pause(on){if(on===!playing)return;if(on){stopped=now();playing=false;if(sound)ac.suspend()}else{const go=()=>{paused+=clock()-stopped;playing=true};if(sound)ac.resume().then(go);else go()}},
    wave(a){if(sound&&playing)ears.getFloatTimeDomainData(a);else a.fill(0)}};
})();
