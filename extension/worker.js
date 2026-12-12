let claimQueue=Promise.resolve();
const base='http://127.0.0.1:8765';
const pattern='https://visa.vfsglobal.com/dza/en/ita/*';
let live=null, busy=false;
const id=chrome.storage.local.get('client').then(async ({client})=>{
  if(!client){client=crypto.randomUUID();await chrome.storage.local.set({client});}
  return client;
});
async function publish(data){
  live=data;
  const tabs=await chrome.tabs.query({url:pattern});
  for(const t of tabs) chrome.tabs.sendMessage(t.id,{type:'settings',data}).catch(()=>{});
}
async function listen(){
  if(busy)return;
  busy=true;
  try{
    const client=await id;
    while(true){
      const r=await fetch(base+'/settings?cid='+client+'&v='+(live?.v||''),{signal:AbortSignal.timeout(25000)});
      if(!r.ok)throw Error(r.status);
      const data=await r.json();
      if(!data.groups||!data.v)throw Error('Use Launcher V2');
      if(data.v!==live?.v)await publish(data);
    }
  }catch(e){
    if(live)await publish(null);
    setTimeout(listen,10000);
  }finally{busy=false;}
}
chrome.runtime.onMessage.addListener((m,s,reply)=>{
  if(m.type==='helperLow'||m.type==='helperReady'){
    claimQueue=claimQueue.then(async()=>{
      const d=live?.groups?.[m.group];
      if(!d?.hunter||!d.helper)return false;
      const {helperLatch,helperLast=0}=await chrome.storage.local.get(['helperLatch','helperLast']);
      if(m.type==='helperReady'){
        if(helperLatch)await chrome.storage.local.remove('helperLatch');
        return true;
      }
      if(helperLatch||Date.now()-helperLast<300000)return false;
      await chrome.storage.local.set({helperLatch:true,helperLast:Date.now()});
      return true;
    }).catch(()=>false);
    claimQueue.then(reply);
    return true;
  }
  if(m.type==='claim'||m.type==='claimGo'){
    claimQueue=claimQueue.then(async()=>{
      if(!live||m.slot!==String(Math.floor(Date.now()/60000)))return false;
      const key=m.type==='claimGo'?'hunterGoSlot':'loginSlot';
      if(key==='hunterGoSlot'){
        const cfg=live.groups[m.group];
        if(!cfg?.hunter||cfg.helper||!cfg.go.includes(new Date().getMinutes()))return false;
      }
      const stored=await chrome.storage.local.get(key);
      if(stored[key]===m.slot)return false;
      await chrome.storage.local.set({[key]:m.slot});
      return true;
    }).catch(()=>false);
    claimQueue.then(reply);
    return true;
  }
  if(m.type==='profile'&&m.profile.pid){
    payQueue=payQueue.then(async()=>{
      const {owner}=await chrome.storage.session.get('owner');
      const pid=m.profile.pid;
      const name=m.profile.name||(owner?.pid===pid?owner.name:'');
      await chrome.storage.session.set({owner:{pid,name}});
    }).catch(()=>{});
  }
  if(m.type==='profile'){
    id.then(client=>fetch(base+'/event',{method:'POST',redirect:'error',headers:{'Content-Type':'application/json'},body:JSON.stringify({client,profile:m.profile})})).then(r=>reply(r.ok)).catch(()=>reply(false));
    return true;
  }
  if(m.type==='read'){reply(live);listen();}
  if(m.type==='event')id.then(client=>fetch(base+'/event',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({msg:client.slice(0,6)+' '+m.msg})})).catch(()=>{});
  if(m.type==='wake'&&s.tab)chrome.alarms.create('tab'+s.tab.id,{when:m.when});
});
chrome.tabs.onRemoved.addListener(n=>chrome.alarms.clear('tab'+n));
chrome.alarms.onAlarm.addListener(a=>{
  listen();
  if(a.name.startsWith('tab'))chrome.tabs.sendMessage(Number(a.name.slice(3)),{type:'wake'}).catch(()=>{});
});
chrome.alarms.create('connect',{periodInMinutes:1});
listen();

function paymentType(raw){
  try{
    const u=new URL(raw);
    if(u.username||u.password)return '';
    if(u.origin==='https://payments.vfsglobal.dz'&&u.pathname==='/PG-Component/Payment/PayRequest'&&u.searchParams.get('payLoad')?.trim())return 'PayRequest';
    if(u.origin==='https://cib.satim.dz'&&u.pathname==='/payment/epg/merchants/merchantsatim/payment.html'&&u.searchParams.get('mdOrder')?.trim())return 'SATIM';
  }catch{}
  return '';
}
let payQueue=Promise.resolve();
function queuePayment(raw){
  if(!paymentType(raw))return;
  payQueue=payQueue.then(async()=>{
    const {owner,waiting=[]}=await chrome.storage.session.get(['owner','waiting']);
    if(waiting.some(x=>x.url===raw))return;
    waiting.push({url:raw,owner:owner||{},client:await id});
    await chrome.storage.session.set({waiting});
    await flushPayments();
  }).catch(()=>{});
}
async function flushPayments(){
  const {waiting=[]}=await chrome.storage.session.get('waiting');
  while(waiting.length){
    const r=await fetch(base+'/payment',{method:'POST',redirect:'error',signal:AbortSignal.timeout(5000),headers:{'Content-Type':'application/json'},body:JSON.stringify(waiting[0])});
    if(!r.ok)return;
    waiting.shift();
    await chrome.storage.session.set({waiting});
  }
}
chrome.alarms.onAlarm.addListener(a=>{if(a.name==='connect')payQueue=payQueue.then(flushPayments).catch(()=>{});});

// A completed top-level GET is required. Never use tabs.reload on a moving tab.
const payFilter={urls:['https://payments.vfsglobal.dz/PG-Component/Payment/PayRequest*'],types:['main_frame']};
const recordKey=n=>'payGet:'+n;
chrome.webRequest.onBeforeRequest.addListener(d=>{
  chrome.storage.session.remove(recordKey(d.tabId));
  if(paymentType(d.url)==='PayRequest')queuePayment(d.url);
},payFilter);
chrome.webRequest.onCompleted.addListener(d=>{
  if(d.tabId<0||d.method!=='GET'||paymentType(d.url)!=='PayRequest')return;
  if(!(d.statusCode===200||[500,502,504].includes(d.statusCode)))return;
  chrome.storage.session.set({[recordKey(d.tabId)]:{url:d.url,doc:d.documentId,at:d.timeStamp}});
},payFilter);
chrome.tabs.onRemoved.addListener(n=>chrome.storage.session.remove(recordKey(n)));
let stoppedAt=0;
function observePayment(raw){
  const kind=paymentType(raw);
  if(!kind)return;
  if(kind==='SATIM'){
    stoppedAt=Date.now();
    chrome.storage.session.set({satimAt:stoppedAt});
  }
  queuePayment(raw);
}
chrome.tabs.onUpdated.addListener((n,c,t)=>{
  if(c.url||c.status==='complete')observePayment(c.url||t.url);
});
chrome.tabs.onCreated.addListener(t=>{if(t.url)observePayment(t.url);});
async function mayRetry(sender){
  if(!sender.tab||sender.frameId!==0||paymentType(sender.url)!=='PayRequest')return false;
  const n=sender.tab.id,k=recordKey(n);
  const state=await chrome.storage.session.get([k,'satimAt']);
  const r=state[k];
  if(!r||!r.doc||r.doc!==sender.documentId||r.url!==sender.url.split('#')[0]||r.at<=Math.max(stoppedAt,state.satimAt||0))return false;
  const satim=await chrome.tabs.query({url:'https://cib.satim.dz/payment/epg/merchants/merchantsatim/payment.html*'});
  if(satim.some(t=>paymentType(t.url)==='SATIM'))return false;
  const response=await fetch(base+'/retry-enabled',{cache:'no-store',redirect:'error',signal:AbortSignal.timeout(3000)});
  if(!response.ok||await response.text()!=='1')return false;
  const tab=await chrome.tabs.get(n);
  return !tab.pendingUrl&&tab.url===sender.url&&tab.status==='complete'&&r.at>stoppedAt;
}
chrome.runtime.onMessage.addListener((m,s,reply)=>{
  if(m.type!=='allowOops')return;
  mayRetry(s).then(reply).catch(()=>reply(false));
  return true;
});
