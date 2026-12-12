(()=>{
  const original=location.href;
  const url=new URL(original);
  if(url.pathname!=='/PG-Component/Payment/PayRequest'||!url.searchParams.get('payLoad')?.trim())return;
  let active=true,timer,busy=false;
  function errorVisible(){
    if(!active||location.href!==original||document.readyState!=='complete')return false;
    const text=document.body?.innerText||'';
    return /\boops\b/i.test(text)&&!/(payment (successful|pending|processing|completed)|already paid|do not refresh|too many requests|access denied|captcha|expired|session terminée)/i.test(text)
      &&!Array.from(document.querySelectorAll('input:not([type=hidden]),select,textarea,iframe')).some(e=>e.getClientRects().length);
  }
  async function attempt(){
    timer=null;
    if(busy||!errorVisible())return;
    busy=true;
    const allowed=await chrome.runtime.sendMessage({type:'allowOops'}).catch(()=>false);
    busy=false;
    if(allowed&&errorVisible()){
      active=false;
      location.reload();
    }else if(active&&errorVisible())timer=setTimeout(attempt,15000);
  }
  function schedule(){
    if(active&&!busy&&!timer&&errorVisible())timer=setTimeout(attempt,15000);
    else if(timer&&!errorVisible()){clearTimeout(timer);timer=null;}
  }
  const observer=new MutationObserver(schedule);
  observer.observe(document.documentElement,{childList:true,subtree:true,characterData:true});
  window.addEventListener('load',schedule);
  window.addEventListener('pagehide',()=>{active=false;clearTimeout(timer);observer.disconnect();},{once:true});
  schedule();
})();
