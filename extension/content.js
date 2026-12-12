(() => {
  if (window.__triggerHunterOnlyLoaded) return;
  window.__triggerHunterOnlyLoaded = true;
  function isOnLoginPage() {
    return location.pathname.toLowerCase().replace(/\/+$/, '') === '/dza/en/ita/login';
  }
  function report(msg, tag = 'info') {
    chrome.runtime.sendMessage({ type: 'event', msg, tag }).catch(() => {});
  }

  function collectRoots(root, out = []) {
    if (!root) return out;
    out.push(root);
    const els = root.querySelectorAll ? root.querySelectorAll('*') : [];
    for (const el of els) {
      if (el.shadowRoot) collectRoots(el.shadowRoot, out);
    }
    const frames = root.querySelectorAll ? root.querySelectorAll('iframe') : [];
    for (const fr of frames) {
      try {
        if (fr.contentDocument) collectRoots(fr.contentDocument, out);
      } catch (_) {}
    }
    return out;
  }

  function findById(id) {
    const direct=document.getElementById(id);if(direct)return direct;
    for (const r of collectRoots(document, [])) {
      if (!r.getElementById) continue;
      const el = r.getElementById(id);
      if (el) {watch(r);return el;}
    }
    return null;
  }

  function findClickableById(id) {
    const el = findById(id);
    if (el && !el.disabled && el.getAttribute('aria-disabled') !== 'true') return el;
    return null;
  }

  function setNativeSelectValue(sel, val) {
    if (!sel) return false;
    sel.value = val;
    sel.dispatchEvent(new Event('input', { bubbles: true }));
    sel.dispatchEvent(new Event('change', { bubbles: true }));
    return true;
  }

  function isKillerRunning() {
    const roots = collectRoots(document, []);
    for (const r of roots) {
      const text = (r.body?.innerText || r.textContent || '').toLowerCase();
      if (
        text.includes('killer running') ||
        text.includes('killer active') ||
        text.includes('booking in progress') ||
        text.includes('slot hunting') ||
        text.includes('waiting for slot')
      ) {
        return true;
      }
      const runningEls = r.querySelectorAll
        ? [...r.querySelectorAll('[class*="running"], [class*="active"], [data-running="true"], [aria-pressed="true"]')]
        : [];
      for (const el of runningEls) {
        const txt = ((el.innerText || el.textContent || '') + ' ' + (el.id || '') + ' ' + (el.className || '')).toLowerCase();
        if (txt.includes('killer') && (txt.includes('stop') || txt.includes('running') || txt.includes('active'))) {
          return true;
        }
      }
      const stopBtns = r.querySelectorAll
        ? [...r.querySelectorAll('button, [role="button"]')]
        : [];
      for (const b of stopBtns) {
        const label = ((b.innerText || b.textContent || '') + ' ' + (b.id || '') + ' ' + (b.title || '')).toLowerCase();
        const visible = !b.hidden && b.offsetParent !== null;
        if (visible && label.includes('killer') && label.includes('stop')) {
          return true;
        }
      }
    }
    return false;
  }

  function next(now,minutes){
    return Math.min(...minutes.map(m=>{
      const t=new Date(now);
      t.setMinutes(m,0,0);
      if(+t<=now)t.setHours(t.getHours()+1);
      return +t;
    }));
  }
  const classify=value=>value.trim()?'BOOKING':'SEARCH';
  const action=t=>'killer_calendar_book_'+String(new Date(t).getMinutes()).padStart(2,'0')+'_00_(ita)';
  let config,field,group='',armed='',pending='',timer,debounce,lastError='';
  let lastPath=location.pathname, previousSelect=null;
  const loginURL='https://visa.vfsglobal.com/dza/en/ita/login';
  function onceError(s){if(lastError!==s){lastError=s;report(s);}}
  function stop(){
    pending='';
    if(!armed)return;
    const b=findClickableById('automatic_trigger_stop')||findClickableById('stop_automatic_trigger')||findClickableById('trigger_manager_clear');
    if(b)b.click();else report('Check previous Trigger manually: stop not available');
    armed='';
  }
  function plan(d,now){
    const minutes=[...(d.hunter?[...(d.helper?[]:d.go),...d.login]:[]),...(d.trigger?d.times:[])];
    clearTimeout(timer);
    if(!minutes.length)return;
    const when=next(now,minutes)+1100;
    timer=setTimeout(run,Math.max(1,when-Date.now()));
    chrome.runtime.sendMessage({type:'wake',when}).catch(()=>{});
  }
  let helperNode=null,helperMode='',helperBusy=false,helperHandled=false;
  function secondsLeft(node){
    if(!node?.isConnected)return null;
    const match=/^(\d{1,2}):([0-5]\d)$/.exec(node.textContent.trim());
    if(!match)return null;
    const n=Number(match[1])*60+Number(match[2]);
    return n<=1800?n:null;
  }
  const helperObserver=new MutationObserver(()=>checkHelper());
  function attachHelper(){
    if(!config?.[group]?.helper||!config[group].hunter)return;
    if(!helperNode?.isConnected){
      helperObserver.disconnect();
      helperNode=null;
      for(const scope of scopes){
        const node=scope.querySelector('#countdown_container');
        if(node?.isConnected){helperNode=node;break;}
      }
      if(helperNode)helperObserver.observe(helperNode,{childList:true,characterData:true,subtree:true});
    }
    checkHelper();
  }
  async function checkHelper(){
    const g=group,d=config?.[g];
    if(!d?.hunter||!d.helper||helperBusy)return;
    const secs=secondsLeft(helperNode);
    if(secs===null){
      if(helperMode!=='missing')report(g+' Helper: waiting for valid MM:SS');
      helperMode='missing';
      return;
    }
    if(secs>=300){
      if(helperMode!=='healthy'){
        report(g+' Helper '+helperNode.textContent.trim()+' — session active');
        helperMode='healthy';
        helperHandled=false;
        chrome.runtime.sendMessage({type:'helperReady',group:g}).catch(()=>{helperMode='';});
      }
      return;
    }
    if(helperHandled)return;
    helperMode='low';
    helperBusy=true;
    let allowed;
    try{allowed=await chrome.runtime.sendMessage({type:'helperLow',group:g});}
    catch{helperBusy=false;return;}
    helperBusy=false;
    if(!config?.[g]?.hunter||!config[g].helper||group!==g)return;
    const current=secondsLeft(helperNode);
    if(current===null||current>=300)return;
    helperHandled=true;
    if(!allowed){changed();return;}
    pending='';
    report(g+' Helper '+helperNode.textContent.trim()+' → Login (once)');
    location.replace(loginURL);
  }
  let attemptedGo='';
  async function goOnce(slot,g){
    if(attemptedGo===slot)return;
    attemptedGo=slot;
    const alreadyThere=isOnLoginPage();
    const granted=await chrome.runtime.sendMessage({type:'claimGo',slot,group:g}).catch(()=>false);
    if(!granted||config?.[g]?.helper||!config?.[g]?.hunter||group!==g||slot!==String(Math.floor(Date.now()/60000))||
       !config[g].go.includes(new Date().getMinutes()))return;
    if(alreadyThere||isOnLoginPage()){
      report(g+' Hunter: already on Login, no reload');
      return;
    }
    report(g+' Hunter → Login (once)');
    location.assign(loginURL);
  }
  async function clickLogin(slot,g){
    if(sessionStorage.getItem("v2Login")===slot)return;
      const btn=findClickableById('login');
      const title=btn?.closest('.custom-card')?.querySelector('#cardHeader')?.textContent?.trim();
      if(btn?.tagName==='BUTTON'&&(!title||title==='Hunter')){
        const ok=await chrome.runtime.sendMessage({type:'claim',slot}).catch(()=>false);
        if(!ok||!config||!isOnLoginPage()||btn.disabled||!btn.isConnected)return;
        sessionStorage.setItem('v2Login',slot);
        btn.click();report(g+' Hunter Login clicked');
      }else onceError(g+' Login button not ready');
  }
  let sent='',sampleId=null,scopes=[],scanAt=0,profileState='';
  function activeProfile(roots){
    const read=el=>String(el?.type==='password'||el?.type==='hidden'?'':(el?.value??el?.textContent??'')).trim().slice(0,100);
    const options=[];
    for(const scope of roots){
      for(const input of scope.querySelectorAll('input#profile_label')){
        if(!input.isConnected||input.type==='password'||input.type==='hidden')continue;
        const card=input.closest('.card-body')||scope;
        const get=s=>read(card.querySelector(s));
        const pid=get('#profile_id'),name=read(input),aid=get('#appointment_id'),visa=get('#appointment_label');
        const visible=input.getClientRects().length>0;
        options.push({pid,name,aid,visa,rank:8*visible+4*!!name+2*!!pid+!!visa});
      }
    }
    const best=options.sort((a,b)=>b.rank-a.rank)[0];
    if(!best)return {pid:'',name:'',aid:'',visa:''};
    delete best.rank;
    return best;
  }
  const pickRoots=new WeakSet();
  function bindPicker(scope){
    if(pickRoots.has(scope))return;
    pickRoots.add(scope);
    scope.addEventListener('click',ev=>{
      if(!ev.isTrusted||!ev.altKey)return;
      const el=ev.composedPath().find(n=>n.matches?.('textarea'));
      if(!el||manualLog===el||(!el.readOnly&&el.id!=='log_textarea'))return;
      manualLog=el;
      const prev=el.style.outline;
      el.style.outline='4px solid #16c784';
      setTimeout(()=>{el.style.outline=prev;},1800);
      sent='';lastLog=undefined;
      if(config&&group)metadata(group);
    },true);
  }
  function metadata(g){
    const now=Date.now();
    if(now>=scanAt||!scopes.length||scopes.some(r=>r.host&&!r.host.isConnected||r.nodeType===9&&r!==document&&!r.defaultView)){
      scopes=collectRoots(document);
      scopes.forEach(bindPicker);
      scanAt=now+30000;
    }
    const data=activeProfile(scopes);
    const profile={...killerInfo(scopes),group:g,...data,bridge:'3.2.2'};
    const state=!data.pid&&!data.name?'Active Profile: fields missing or empty':!data.name?'Active Profile: waiting for name':'Active Profile: name detected';
    if(state!==profileState){profileState=state;report(state);}
    if(profile.pid!==sampleId){
      sampleId=profile.pid;
      for(const ms of [600,2000,5000])setTimeout(()=>{
        if(config&&group){
          if(!data.pid)scanAt=0;
          metadata(group);
        }
      },ms);
    }
    const key=JSON.stringify(profile);
    if(key!==sent){
      sent=key;
      chrome.runtime.sendMessage({type:'profile',profile}).catch(()=>false).then(ok=>{if(!ok&&sent===key)sent='';});
    }
  }
  function run(){
    if(!config)return;
    const now=Date.now(),date=new Date(now),m=date.getMinutes();
    const path=location.pathname;
    if(lastPath!==path){lastPath=path;armed=pending='';}
    if(!field?.isConnected)field=findById('urn_input');
    const g=field?classify(field.value):sessionStorage.getItem('v2Group');
    if(!g&&isOnLoginPage()){
      const a=config.SEARCH,b=config.BOOKING;
      if(a.hunter&&b.hunter){
        const common=a.login.filter(x=>b.login.includes(x));
        plan({hunter:true,go:[],login:common,trigger:false},now);
        if(common.includes(m))clickLogin(String(Math.floor(now/60000)),'Hunter');
      }
      return;
    }
    if(!g||!config[g])return;
    metadata(g);
    if(group!==g){
      if(group)stop();
      group=g;sessionStorage.setItem('v2Group',group);
      report(group);
    }
    const d=config[g];
    plan(d,now);
    const slot=String(Math.floor(now/60000));
    attachHelper();
    if(helperBusy)return;
    if(d.hunter&&!d.helper&&d.go.includes(m)){
      pending='';
      goOnce(slot,g);
      if(!isOnLoginPage())return;
    }
    if(isOnLoginPage()){
      if(!d.hunter||!d.login.includes(m)||sessionStorage.getItem('v2Login')===slot)return;
      clickLogin(slot,g);
      return;
    }
    if(!d.trigger){stop();return;}
    if(!field)return;
    const target=next(now,d.times),key=g+target;
    const sel=findById('automatic_trigger_action');
    if(!sel)return;
    if(previousSelect!==sel){previousSelect=sel;armed=pending='';}
    if(armed===key||pending===key)return;
    if(isKillerRunning())return;
    const val=action(target);
    if(!Array.from(sel.options).some(o=>o.value===val&&!o.disabled)){
      onceError(g+' missing option '+val);return;
    }
    if(armed&&Number(armed.slice(group.length))>now)stop();
    pending=key;
    if(sel.value!==val)setNativeSelectValue(sel,val);
    setTimeout(()=>{
      if(pending!==key)return;
      pending='';
      if(!config?.[g]?.trigger||!field?.isConnected||classify(field.value)!==g||isOnLoginPage()||
        !sel.isConnected||sel.value!==val||next(Date.now(),config[g].times)!==target||isKillerRunning())return;
      const btn=findClickableById('automatic_trigger_submit');
      if(!btn){onceError(g+' Trigger button not ready');return;}
      armed=key;lastError='';
      btn.click();report(g+' Trigger clicked → '+new Date(target).toLocaleTimeString());
    },250);
  }
  function changed(){
    if(debounce)return;
    debounce=setTimeout(()=>{debounce=null;run();},300);
  }
  const observer=new MutationObserver(records=>{
    if(!config)return;
    if(records.every(r=>r.target===helperNode||r.target.parentElement===helperNode&&helperNode))return;
    if(!field?.isConnected||location.pathname!==lastPath||records.some(r=>
      r.target===field||r.target.matches?.('#profile_id,#appointment_id')||r.target.closest?.('#automatic_trigger_action,#login,#automatic_trigger_submit,.custom-card')||
      Array.from(r.addedNodes).some(n=>n.matches?.('textarea#log_textarea,#profile_label,#appointment_label,#profile_id,#appointment_id,#urn_input,#login,#automatic_trigger_action,.custom-card')||n.querySelector?.('textarea#log_textarea,#profile_label,#appointment_label,#profile_id,#appointment_id,#urn_input,#login,#automatic_trigger_action,.custom-card'))
    ))changed();
  });
  const watched=new WeakSet();
  function watch(root){
    if(watched.has(root))return;
    watched.add(root);
    observer.observe(root,{subtree:true,childList:true,attributes:true,attributeFilter:['disabled','aria-disabled','value']});
    for(const ev of ['input','change','click'])root.addEventListener(ev,changed,true);
  }
  watch(document);
  // Read live values even when the Killer panel has not been created.
  setInterval(()=>{if(config&&group){metadata(group);attachHelper();}},5000);
  window.addEventListener('popstate',changed);
  window.navigation?.addEventListener('navigatesuccess',changed);
  document.addEventListener('visibilitychange',changed);
  function update(data){
    scanAt=0;sent='';config=data?.groups;
    clearTimeout(timer);pending='';
    if(!config){stop();return;}
    run();
  }
  chrome.runtime.onMessage.addListener(m=>{
    if(m.type==='settings')update(m.data);
    if(m.type==='wake')run();
  });
  chrome.runtime.sendMessage({type:'read'}).then(update).catch(()=>{});
})();
