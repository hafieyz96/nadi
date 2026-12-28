// Runs the engine of the app, which is Python, beside the page. See web/live.py.
import {loadPyodide} from './python/pyodide.mjs';
const here=new URL('.',import.meta.url).href,ruler=new OffscreenCanvas(8,8).getContext('2d'),asked=new Map();
let count=0,py=null,live=null,saving=null,save_=0;
const early=[]; // What came before the engine was ready
async function web(url,wait){
  // The page asks, because only the page can talk to the extension.
  const id=++count,answer=new Promise(done=>asked.set(id,done));postMessage({fetch:id,url});
  const late=setTimeout(()=>asked.get(id)?.([0,'','',new Uint8Array()]),wait*1000+1500),got=await answer;
  clearTimeout(late);asked.delete(id);return got;
}
const bridge={
  fetch:web,
  sleep:s=>new Promise(done=>setTimeout(done,s*1000)),
  measure(name,size,text){const [font,weight]=name.split('|');ruler.font=`${weight} ${size}px "${font}",sans-serif`;return ruler.measureText(text).width},
  later(f){setTimeout(()=>f.callPromising().catch(e=>console.warn(String(e))).finally(()=>f.destroy()))},
  order:text=>postMessage({order:JSON.parse(text)}),
};
// The settings and the lyrics that were found stay in this browser.
function save(){
  if(saving)return;saving=new Promise(done=>py.FS.syncfs(false,done)).then(()=>{saving=null;save_=performance.now()});
}
async function start({styles,fonts}){
  const engine=fetch(here+'engine.zip').then(r=>{if(!r.ok)throw Error('engine '+r.status);return r.arrayBuffer()});
  await Promise.all(fonts.map(async([name,file,weight])=>{const f=new FontFace(name,`url(${new URL(file,here+'../')})`,{weight});self.fonts.add(await f.load())}).map(p=>p.catch(()=>0)));
  py=await loadPyodide({indexURL:here+'python/'});
  py.unpackArchive(await engine,'zip',{extractDir:'/engine'});py.FS.writeFile('/engine/Styles.txt',styles);
  py.FS.mkdirTree('/data');py.FS.mount(py.FS.filesystems.IDBFS,{},'/data');
  await new Promise(done=>py.FS.syncfs(true,done)); // A private window may refuse. Then nothing is kept.
  py.registerJsModule('page',bridge);py.runPython("import sys;sys.path.insert(0,'/engine')");
  live=py.pyimport('live');postMessage({ready:true});
  for(const m of early.splice(0))take(m);
  (function next(){
    const from=performance.now();let wait=80;
    try{const data=live.tick();if(data)postMessage({frame:data});wait=live.pace()}catch(e){console.error(String(e))}
    if(performance.now()-save_>30000)save();
    setTimeout(next,Math.max(1,wait-(performance.now()-from)));
  })();
}
function take(m){
  if(m.report)live.hear(JSON.stringify(m.report));
  else if('media' in m)live.plays(JSON.stringify(m.media));
  else if(m.act){live.act(m.act);save_=Math.min(save_,performance.now()-29000)}
}
onmessage=e=>{
  const m=e.data;
  if(m.start)start(m.start).catch(e=>{console.error(e);postMessage({failed:String(e)})});
  else if(m.answer)asked.get(m.answer)?.(m.got);
  else if(live)take(m);
  else if(!m.report)early.push(m);
};
