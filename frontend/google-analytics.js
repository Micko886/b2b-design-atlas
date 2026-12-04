/* Optional, consent-gated Google Tag Manager for public B2BVisly content. */
(() => {
  'use strict';
  const config=document.currentScript;
  const id=config?.dataset.gtmId;
  if(!/^GTM-[A-Z0-9]{4,20}$/.test(id||'') || location.origin!==config.dataset.origin) return;
  const key='atlas-google-analytics-consent-v1';
  const optedOut=()=>navigator.doNotTrack==='1'||navigator.globalPrivacyControl===true;
  const choice=()=>{try{return localStorage.getItem(key)}catch(_){return null}};
  let consent=choice()==='granted', loaded=false, last='', previous='';
  const publicPath=path=>{
    const p=path.replace(/^\/zh(?=\/|$)/,'')||'/';
    return /^(?:\/|\/(?:websites|sections|patterns|insights)(?:\/[a-z0-9-]+)?\/?|\/(?:directory|topics|methodology)(?:\/[a-z0-9-]+)*\/?)$/.test(p);
  };
  function safeReferrer(){
    try {
      const u=new URL(document.referrer);
      if(!['https:','http:'].includes(u.protocol))return '';
      return u.origin===location.origin&&publicPath(u.pathname)?u.origin+u.pathname:u.origin+'/';
    }catch(_){return ''}
  }
  function page(){
    if(!consent||optedOut()||!publicPath(location.pathname))return;
    if(document.querySelector('#app .missing-landing')){last='';return}
    const url=location.origin+location.pathname;
    if(url===last)return;
    const context={atlas_page_location:url,atlas_page_title:document.title,
      atlas_page_referrer:previous||safeReferrer(),atlas_language:location.pathname.match(/^\/zh(?:\/|$)/)?'zh':'en'};
    window.dataLayer=window.dataLayer||[];
    if(!loaded){
      // Consent Mode signals are queued locally before the container starts.
      function gtag(){window.dataLayer.push(arguments)}
      gtag('consent','default',{analytics_storage:'granted',ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied'});
      window.dataLayer.push(context);
      window.dataLayer.push({'gtm.start':Date.now(),event:'gtm.js'});
      const script=document.createElement('script');
      script.async=true;script.src='https://www.googletagmanager.com/gtm.js?id='+id;
      script.referrerPolicy='strict-origin';
      document.head.appendChild(script);
      loaded=true;
    }
    window.dataLayer.push({...context,event:'atlas_page_view'});
    last=url;previous=url;
  }
  window.atlasGoogleAnalytics={page};
  function remember(value){
    try{localStorage.setItem(key,value)}catch(_){}
  }
  function setup(){
    if(!publicPath(location.pathname)||optedOut())return;
    const zh=location.pathname.match(/^\/zh(?:\/|$)/);
    const button=document.createElement('button');
    button.type='button';button.className='icon-button';
    button.style.cssText='width:auto;padding:8px 12px;font-size:12px;white-space:normal';
    button.textContent=zh?'统计隐私设置':'Analytics privacy';
    const panel=document.createElement('section');
    panel.setAttribute('aria-label',zh?'统计隐私设置':'Analytics privacy');
    panel.style.cssText='position:fixed;z-index:1000;bottom:16px;right:16px;max-width:min(360px,calc(100vw - 32px));padding:16px;background:#fff;color:#182230;border:1px solid #ccd5e0;border-radius:12px;box-shadow:0 8px 32px #0002;font:14px/1.5 system-ui';
    const copy=document.createElement('p');
    copy.textContent=zh?'允许使用 Google Analytics 了解公开设计内容的使用情况？可拒绝或随时修改。':'Allow Google Analytics to measure use of public design content? You can decline or change this at any time.';
    const actions=document.createElement('div');
    actions.style.cssText='display:flex;flex-wrap:wrap;gap:10px';
    const allow=document.createElement('button'),deny=document.createElement('button');
    for(const b of [allow,deny]){b.type='button';b.style.cssText='padding:8px 12px;border:1px solid #66758b;border-radius:6px;background:white;color:#182230;cursor:pointer'}
    allow.textContent=zh?'允许统计':'Allow analytics';deny.textContent=zh?'拒绝统计':'Decline analytics';
    function show(open){panel.hidden=!open;button.setAttribute('aria-expanded',String(open))}
    button.addEventListener('click',()=>show(panel.hidden));
    allow.addEventListener('click',()=>{remember('granted');consent=true;show(false);page();button.focus()});
    deny.addEventListener('click',()=>{remember('denied');consent=false;show(false);if(loaded)location.reload();else button.focus()});
    actions.append(deny,allow);panel.append(copy,actions);
    (document.querySelector('.footer-bottom')||document.body).append(button);
    document.body.append(panel);show(!choice());page();
    window.addEventListener('storage',event=>{if(event.key===key&&event.newValue!=='granted'){consent=false;if(loaded)location.reload()}});
    window.addEventListener('pageshow',event=>{if(event.persisted&&loaded&&(choice()!=='granted'||optedOut()))location.reload()});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',setup,{once:true});else setup();
})();
