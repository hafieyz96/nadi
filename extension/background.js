'use strict';
// Joins three places: player.js in the music tab, ear.html that hears it, and bridge.js in the live view of the website.
// Nothing happens in a tab before the user clicks the icon there.
const LIVE='https://nadi.newra.app/live',ports={};
const state=chrome.storage.session.get({music:0,live:0}); // The worker may be stopped and started again between two clicks.
const keep=async what=>chrome.storage.session.set(Object.assign(await state,what));
const send=(name,m)=>{try{ports[name]?.postMessage(m)}catch{}};
let leaving=0,last=null;

chrome.action.onClicked.addListener(async tab=>{
  const s=await state,onLive=tab.url?.startsWith(LIVE);
  if(onLive||!/^https?:/.test(tab.url||'')){
    if(!onLive)await show();
    return send('live',{joined:!!s.music,note:'Click the icon in the tab with your music, not in this one.'});
  }
  try{
    if(!(await chrome.offscreen.hasDocument()))await chrome.offscreen.createDocument({url:'ear.html',reasons:['USER_MEDIA'],justification:'Hears the music of the tab where the user clicked, to move the picture with it.'});
    if(s.music!==tab.id||!await chrome.runtime.sendMessage({to:'ear',hears:true})){
      await chrome.runtime.sendMessage({to:'ear',stop:true}); // A tab can be captured once.
      const id=await chrome.tabCapture.getMediaStreamId({targetTabId:tab.id});
      const got=await chrome.runtime.sendMessage({to:'ear',listen:id});if(got!==true)throw Error(got);
    }
    last=null;await keep({music:tab.id});await follow(tab.id);
    send('live',{joined:true});await show();
  }catch(e){console.warn(e);await end('Nadi could not hear that tab. Load it again, then click the icon once more.');await show()}
});
const follow=id=>chrome.scripting.executeScript({target:{tabId:id},files:['player.js']});
/** Bring the live view to the front, or open it. */
async function show(){
  const s=await state;
  try{const t=await chrome.tabs.update(s.live,{active:true});await chrome.windows.update(t.windowId,{focused:true});
    // A page that was open before the extension was installed does not know it yet.
    setTimeout(()=>{if(!ports.live)chrome.tabs.reload(t.id)},700)}
  catch{const t=await chrome.tabs.create({url:LIVE});await keep({live:t.id})}
}
async function end(note=''){
  await keep({music:0});last=null;send('live',{joined:false,note});
  if(await chrome.offscreen.hasDocument())await chrome.offscreen.closeDocument(); // The tab plays its own sound again.
}
// The music tab went to another page. The click still counts there while it is the same site.
chrome.tabs.onUpdated.addListener(async(id,change)=>{const s=await state;if(id===s.music&&change.status==='complete')follow(id).catch(()=>end('The music tab went to another site. Click the icon there again.'))});
chrome.tabs.onRemoved.addListener(async id=>{const s=await state;if(id===s.music)end('The music tab was closed.');if(id===s.live){await keep({live:0});if(s.music)end()}});

chrome.runtime.onConnect.addListener(port=>{
  const {name}=port;if(!['ear','live','player'].includes(name))return;
  ports[name]=port;
  port.onDisconnect.addListener(()=>{if(ports[name]===port){delete ports[name];if(name==='live')leaving=setTimeout(()=>{if(!ports.live)state.then(s=>s.music&&end())},5000)}});
  port.onMessage.addListener(m=>take(name,m,port));
  if(name==='live'){clearTimeout(leaving);state.then(async s=>{await keep({live:port.sender.tab.id});send('live',{joined:!!s.music});if(last)send('live',last)})}
});
async function take(name,m,port){
  const s=await state;
  if(name==='ear'){if(m.report)send('live',m);else if(m.ended&&s.music)end('Nadi no longer hears the music tab. Click the icon there again.')}
  else if(name==='player'){if(port.sender.tab.id===s.music){last=m;send('live',m)}}
  else if(m.fetch)port.postMessage({answer:m.fetch,...await read(m.url)});
  else if(m.do)send('player',m);
}
/** For the engine in the live view: these sites answer an extension, but no web page. No cookies are sent. */
async function read(address){
  try{
    const url=new URL(address),place=url.origin+url.pathname;
    if(!['https://music.163.com/api/search/get','https://music.163.com/api/song/lyric','https://www.youtube.com/results','https://www.youtube.com/watch'].includes(place))throw Error('Not allowed');
    const r=await fetch(url,{credentials:'omit',headers:{'Accept-Language':'en'},signal:AbortSignal.timeout(10000)});
    return {status:r.status,kind:r.headers.get('content-type')||'',retry:r.headers.get('retry-after')||'',text:await r.text()};
  }catch{return {status:0,kind:'',retry:'',text:''}}
}
