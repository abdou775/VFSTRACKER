function killerStatus(raw){
  // Locate entries without reformatting their original contents.
  const text=raw.replace(/[\r\n]+$/,'');
  const time=/\[(\d{1,2}:\d\d:\d\d(?:[.,]\d+)?)\]/g;
  const stamps=Array.from(text.matchAll(time));
  const entries=stamps.length?stamps.map((m,i)=>({
    stamp:m[1],text:text.slice(m.index,stamps[i+1]?.index??text.length)
  })):[{stamp:'',text}];
  let phase='Waiting',error='',stamp='',lastEntry='',run=false,consecutive=false,entriesSeparator='';
  for(const item of entries){
    const original=item.text.replace(/[\r\n]+$/,'');
    if(!original.trim())continue;
    const line=original.replace(/\s+/g,' ');
    stamp=item.stamp;lastEntry=original;
    const noSlots=/no (?:appointment )?slots? (?:are )?(?:currently )?available|\b10673\b/i.test(line);
    const failed=/applicant create failed/i.test(line);
    const problem=noSlots||failed||/❌|❎|✖|⛔|🔴|⚠|\b(?:error|exception|failed|failure|denied|invalid|expired|timeout|oops|blocked|erreur|échec|refusé|indisponible)\b|timed out|unable to|not available|try again|خطأ|فشل|غير متاح/i.test(line);
    if(problem){
      phase=failed?'Applicant failed':noSlots?'No slots':'Error';
      error=consecutive?error+entriesSeparator+original:original;
    }else if(/get available slots/i.test(line)){phase='Searching';error='';run=true;}
    else if(/uploading passport succeeded/i.test(line))phase='Passport uploaded';
    else if(/uploading passport/i.test(line))phase='Uploading passport';
    else if(/creating applicant/i.test(line))phase='Creating applicant';
    else if(/applicant (created|create succeeded)/i.test(line))phase='Applicant created';
    else if(/waiting for/i.test(line))phase='Waiting';
    else phase='Killer message';
    consecutive=problem;
    entriesSeparator=item.text.slice(original.length);
  }
  return {phase,error,stamp,lastEntry:error?'':lastEntry,run};
}
let killerBox,lastLog,lastStatus,manualLog;
const logSelector='textarea#log_textarea,textarea[readonly],textarea[id*="log" i]';
const textKey=s=>String(s||'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
function identifyLog(el){
  let node=el.parentElement,score=0;
  for(let depth=0;node&&depth<18;depth++){
    if(node.querySelectorAll(logSelector).length>1)break;
    // A nested card can enclose only the textarea. Continue to the panel title.
    const titles=node.querySelectorAll('#cardHeader,.card-header,.custom-card-header,[class*="title" i],h1,h2,h3,h4,h5,h6,legend,strong,b,label,span,div');
    for(const h of titles){
      if(h.childElementCount>4||h.contains(el))continue;
      const title=textKey(h.textContent);
      if(title==='killer'||title==='killer log'||title==='killer calendar interaction')return 100;
      if(['hunter','trigger','manager','booker','system','helper','killer hunter trigger','killer hunter helper'].includes(title))return -1;
    }
    const buttons=Array.from(node.querySelectorAll('button,[role="button"]'),b=>textKey(b.textContent));
    if(buttons.includes('get available slots')&&buttons.some(t=>['get applications','get fees','create applicant','get days'].includes(t)))score=90;
    const parent=node.parentElement||node.getRootNode()?.host;
    node=parent;
  }
  const host=el.getRootNode()?.host;
  const label=textKey([host?.id,host?.localName,el.id,el.getAttribute('aria-label')].join(' '));
  if(/\b(hunter|trigger|manager|booker|helper)\b/.test(label))return -1;
  if(/\bkiller\b/.test(label))score=Math.max(score,85);
  if(/get available slots|available calendar slots|uploading passport|creating applicant|applicant create failed|no (appointment )?slots (are )?(currently )?available/i.test(el.value))score=Math.max(score,75);
  return score;
}
function killerInfo(scopes){
  const found=new Set();
  for(const scope of scopes)for(const el of scope.querySelectorAll(logSelector)){
    if(el.isConnected)found.add(el);
  }
  let method='manual';
  killerBox=manualLog?.isConnected?manualLog:null;
  if(!killerBox){
    const candidates=[...found].map(el=>({el,score:identifyLog(el),visible:el.getClientRects().length>0}))
      .filter(c=>c.score>0).sort((a,b)=>b.score-a.score||Number(b.visible)-Number(a.visible));
    const [a,b]=candidates;
    if(a&&(!b||a.score!==b.score||a.visible!==b.visible)){
      killerBox=a.el;
      method=a.score===100?'title':a.score===90?'controls':a.score===85?'label':'entries';
    }
  }
  if(!killerBox){
    lastLog=undefined;
    return {phase:'Killer: Alt + click',error:'',stamp:'',source:'not linked ('+found.size+' boxes)'};
  }
  const raw=killerBox.value;
  if(raw!==lastLog){lastLog=raw;lastStatus=killerStatus(raw);}
  return {...lastStatus,source:method};
}
