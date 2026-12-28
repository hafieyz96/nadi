'use strict';
// Hears the music tab. Only 46 numbers per report leave this page, never the sound.
let now_=null,port=null;
function connect(){port=chrome.runtime.connect({name:'ear'});port.onDisconnect.addListener(()=>{port=null;setTimeout(connect,300)})}
connect();
const say=m=>{try{port?.postMessage(m)}catch{}};
function stop(){if(!now_)return;const n=now_;now_=null;n.stream.getTracks().forEach(t=>t.stop());n.context.close()}
async function listen(id){
  stop();
  const stream=await navigator.mediaDevices.getUserMedia({audio:{mandatory:{chromeMediaSource:'tab',chromeMediaSourceId:id}},video:false});
  const play=new AudioContext(),context=new AudioContext({sampleRate:44100}),ear=new Ear(),mine={stream,context:{close(){play.close();context.close()}}};
  play.createMediaStreamSource(stream).connect(play.destination); // Chrome mutes a tab that is captured. This plays it on.
  await context.audioWorklet.addModule('collect.js');
  const node=new AudioWorkletNode(context,'nadi-ear',{numberOfOutputs:0});context.createMediaStreamSource(stream).connect(node);
  node.port.onmessage=e=>{if(now_===mine)say({report:ear.hear(...e.data)})};
  stream.getAudioTracks()[0].onended=()=>{if(now_===mine){stop();say({ended:true})}};
  now_=mine;
}
chrome.runtime.onMessage.addListener((m,from,answer)=>{
  if(m.to!=='ear')return;
  if(m.hears)answer(!!now_);
  else if(m.stop){stop();answer(true)}
  else if(m.listen){listen(m.listen).then(()=>answer(true),e=>{stop();answer(String(e))});return true}
});
