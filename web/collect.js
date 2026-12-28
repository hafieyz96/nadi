// Runs beside the sound and only collects it, so that the music never stutters. ear.js gets one block every 38 ms.
const BLOCK=1676; // As in ear.js
registerProcessor('nadi-ear',class extends AudioWorkletProcessor{
  constructor(){super();this.l=new Float32Array(BLOCK);this.r=new Float32Array(BLOCK);this.n=0}
  process([input]){
    const l=input[0],r=input[1]||l,count=l?l.length:128;
    for(let i=0;i<count;i++){this.l[this.n]=l?l[i]:0;this.r[this.n]=l?r[i]:0;if(++this.n===BLOCK){this.port.postMessage([this.l,this.r]);this.n=0}}
    return true;
  }
});
