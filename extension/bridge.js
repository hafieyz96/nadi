'use strict';
// In the live view at nadi.newra.app: passes messages between that page and the extension.
let port=null;
const page=m=>postMessage({from:'nadi-extension',...m},location.origin);
function connect(){
  try{port=chrome.runtime.connect({name:'live'})}catch{port=null;return page({extension:false})} // Removed or updated
  port.onMessage.addListener(page);port.onDisconnect.addListener(()=>{port=null;setTimeout(connect,300)});
}
addEventListener('message',e=>{
  const m=e.data;if(e.source!==window||e.origin!==location.origin||m?.to!=='nadi-extension')return;
  if(m.hello){page({extension:true});if(port)port.disconnect();connect()}
  else if(m.fetch)port?.postMessage({fetch:m.fetch,url:String(m.url)});
  else if(m.do)port?.postMessage({do:String(m.do),at:Number(m.at)||0});
});
