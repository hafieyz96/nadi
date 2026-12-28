// Does web/ear.js hear the same as Spectrum.exe? Run it after build.ps1: node tests/ear.js [command that starts Spectrum.exe]
const fs=require('fs'),path=require('path'),{spawnSync}=require('child_process'),root=path.join(__dirname,'..');
const Ear=new Function(fs.readFileSync(path.join(root,'web/ear.js'),'utf8')+';return Ear')();
const command=process.argv.length>2?process.argv.slice(2):[path.join(root,'dist/Nadi/Spectrum.exe')];
// Twelve seconds of a made up band: kick, snare, hi-hat, bass, two guitars at the sides and a voice in the middle.
const RATE=44100,BLOCK=1676,{sin,exp,PI}=Math,blocks=Math.floor(RATE*12/BLOCK),sound=new Int16Array(blocks*BLOCK*2);
let seed=7;const noise=()=>(seed=seed*16807%2147483647)/1073741823.5-1,tones=(f,t,n)=>{let s=0;for(let k=1;k<=n;k++)s+=sin(2*PI*f*k*t)/k;return s};
for(let i=0;i<sound.length/2;i++){
  const t=i/RATE,b=t%.5,s=(t+.5)%1,f=55*2**([0,3,5,7][Math.floor(t/2)%4]/12);
  const middle=.6*exp(-b*18)*sin(2*PI*(50+90*exp(-b*40))*b)+.35*exp(-s*20)*noise()+.12*exp(-(t%.25)*60)*noise()+.18*tones(f,t,2)+(t%4<2?.12*tones(440,t+.0002*sin(33*t),4):0);
  sound[i*2]=20000*(middle+.05*tones(f*4,t,5));sound[i*2+1]=20000*(middle+.05*tones(f*6,t,5));
}
const run=spawnSync(command[0],[...command.slice(1),'pipe'],{input:Buffer.from(sound.buffer),maxBuffer:1e8});
if(run.error)throw run.error;
const want=run.stdout.toString().trim().split(/\r?\n/).map(l=>l.split(',').map(Number)),ear=new Ear();let off=0,cells=0;
if(want.length!==blocks)throw Error(`${want.length} reports instead of ${blocks}`);
want.forEach((line,n)=>{
  const at=k=>Float32Array.from({length:BLOCK},(_,i)=>sound[(n*BLOCK+i)*2+k]/32768),got=ear.hear(at(0),at(1));
  if(got.length!==line.length)throw Error('Other number of fields');
  got.forEach((v,i)=>{cells++;if(Math.abs(v-line[i])>1){off++;if(off<9)console.log(`report ${n}, field ${i}: ${v} instead of ${line[i]}`)}});
});
const [kicks,snares]=[27,29].map(i=>want.at(-1)[i]);
console.log(`${cells} numbers, ${off} differ. Kicks ${kicks}, snares ${snares}.`);
if(!kicks||!snares||off>cells*.002)process.exit(1);
