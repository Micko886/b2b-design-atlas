/* B2BVisly CMS V47 — data-backed editor. No third-party dependencies.
   Public preview loads only public source data; all editing requires server auth. */
(()=>{
'use strict';
const $=(q,root=document)=>root.querySelector(q), $$=(q,root=document)=>Array.from(root.querySelectorAll(q));
const icon=n=>'<svg class="icon" aria-hidden="true"><use href="#i-'+n+'"></use></svg>';
const h=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const mode=document.body.dataset.cmsMode==='admin'?'admin':'preview';
const kinds={site:{title:'网站内容',label:'Websites',icon:'globe',public:'/api/source-library',url:'/websites/'},
 module:{title:'页面模块',label:'Sections',icon:'layers',public:'/api/module-library',url:'/sections/'},
 pattern:{title:'设计模式',label:'Patterns',icon:'shapes',public:'/assets/patterns.json',url:'/patterns/'},
 article:{title:'研究文章',label:'Insights',icon:'article',public:'/assets/articles.json',url:'/insights/'}};
const state={kind:new URLSearchParams(location.search).get('kind')||'site',items:[],records:{},selected:null,mediaField:null,csrf:'',user:null,dirty:false,q:'',status:'',busy:false,selectedSlugs:new Set(),page:1,pageSize:24,sort:'recent',taxonomy:{},tagSuggestions:[],mediaTarget:null,categoryRecords:[],categoryEditing:null,tagRecords:[],tagEditing:null,tagSearch:'',role:null,capabilities:[],scheduleItems:[],teamPeople:[],teamSelected:null,siteChoices:[],moduleChoices:[]};
if(!kinds[state.kind])state.kind='site';
const fieldSpecs={
 site:[
  ['name','网站名称','text',true],['url','官网 URL','url',true],['sector','所属行业','text',true],['summary','案例描述','long',true],
  ['focus','业务聚焦','text'],['model','业务模式','text'],['takeaway','设计启示','long'],['visual_style','视觉风格','text'],
  ['screenshot_url','站内截图路径','text'],['domain','网站域名','text'],['design_strengths','设计优势（JSON 数组）','json'],
  ['featured','精选案例','bool']
 ],
 module:[
  ['title','模块标题','text',true],['site_id','关联网站 ID','text',true],['category','模块分类','text',true],['lesson','设计方法摘要','long',true],
  ['summary','模块说明','long'],['url','原始页面','url'],['screenshot_url','模块截图路径','text'],
  ['type','模块类型','text'],['crop_px','截图区域（JSON 数组）','json']
 ],
 pattern:[
  ['title','模式名称','text',true],['family','模式类别','text',true],['question','设计问题','long',true],
  ['principle','核心原则','long',true],['compare','比较视角','long'],['when','适用场景','long'],
  ['modules','关联模块 ID（JSON 数组）','json']
 ],
 article:[
  ['title','文章标题','text',true],['subtitle','文章摘要','long',true],['category','文章分类','text',true],
  ['author','作者','text',true],['seo_title','SEO 标题','text'],['seo_description','SEO 描述','long'],['cover_site','封面关联网站 ID','text'],['cover_image','媒体封面 URL','text'],['published_at','发布日期（YYYY-MM-DD）','text'],
  ['reading_minutes','阅读时长（分钟）','number'],['featured','精选文章','bool'],
  ['tags','关键词（JSON 数组）','json'],['takeaways','核心观点（JSON 数组）','json'],
  ['sections','文章章节（JSON 数组）','json'],['references','关联引用（JSON 数组）','json']
 ]
};
const statusText={source:'原始收录 · 可编辑',draft:'草稿',review:'待审核',published:'后台已发布',archived:'已归档',public:'公开内容'};
let toastTimer=0;
let contentListScrollY=0;
function message(text,success=true){const el=$('#cms-toast');el.textContent=text;el.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove('show'),3200);if(!success)console.warn('CMS',text)}
function theme(saved=false){try{const s=localStorage.getItem('atlas-admin-theme');return s==='dark'?'dark':'light'}catch{return 'light'}}
function setTheme(value){document.documentElement.dataset.theme=value;document.documentElement.style.colorScheme=value;$$('[data-set-theme]').forEach(x=>x.setAttribute('aria-pressed',String(x.dataset.setTheme===value)));const meta=$('meta[name=theme-color]');if(meta)meta.content=value==='dark'?'#0b111c':'#f5f7fb';try{localStorage.setItem('atlas-admin-theme',value)}catch{}}
async function api(path,options={}){
 const headers={Accept:'application/json',...options.headers};
 if(options.body)headers['Content-Type']='application/json';
 if(options.method&&!['GET','HEAD'].includes(options.method.toUpperCase())&&state.csrf)headers['X-CSRF-Token']=state.csrf;
 const r=await fetch(path,{...options,headers,credentials:'same-origin',cache:'no-store'});
 let v={};try{v=await r.json()}catch{}
 if(!r.ok){const e=Error(typeof v.detail==='string'?v.detail:r.status===403?'管理员权限不足':r.status===401?'请先登录':'内容接口错误 HTTP '+r.status);e.status=r.status;throw e}
 return v;
}
// V51.13 · Network-backed autosave, optimistic revision lock and tab recovery.
let autosaveTimer=0,editGeneration=0,autosavePaused=false;
function autosaveLabel(text,kind=''){
 const el=$('#cms-autosave-status');if(el){el.textContent=text;el.dataset.state=kind}
 const retry=$('[data-autosave-retry]'),backup=$('[data-autosave-copy]');
 if(retry)retry.hidden=kind!=='error'||autosavePaused;
 if(backup)backup.hidden=kind!=='error'||!autosavePaused;
}
function recoveryKey(){
 return 'atlas-cms-working-v1:'+(state.user?.id||'admin')+':'+state.selected?.kind+':'+state.selected?.slug;
}
function clearRecovery(key){try{sessionStorage.removeItem(key||recoveryKey())}catch(_){}}
function keepRecovery(payload){
 if(!state.selected||mode!=='admin')return;
 try{sessionStorage.setItem(recoveryKey(),JSON.stringify({
  revision:state.selected.revision,updatedAt:Date.now(),payload
 }))}catch(_){}
}
function markDraftDirty(){
 if(mode!=='admin'||!state.selected)return;
 state.dirty=true;editGeneration++;
 autosaveLabel('修改未保存 · 3 秒后自动保存','pending');
 clearTimeout(autosaveTimer);
 if(!autosavePaused)autosaveTimer=setTimeout(()=>persistDraft(true),3200);
 try{keepRecovery(takeFields())}catch(_){}
 if(state.selected?.kind==='article')refreshArticleHealth();
}
function syncBusyButtonState(button,disabled){
 if(!button)return;
 // An automatic save can legitimately unlock "Submit for review". Updating
 // the desired state while the form is busy prevents btnDisable(false) from
 // restoring the obsolete pre-save disabled state.
 if(state.busy)button.dataset.cmsBeforeBusy=disabled?'1':'0';
 button.disabled=state.busy?true:disabled;
}
function applyDraftResult(target,res,payload){
 target.revision=res.revision;target.status='draft';target.payload=payload;
 if(seoTargetMatches(target.kind,target.slug))seoAuditTarget.stage='draft';
 const version=$('.cms-editor-meta strong');if(version)version.textContent='v'+res.revision;
 const status=$('.cms-editor-meta .cms-item-state, .cms-easy-header-side .cms-item-state');
 if(status){status.dataset.status='draft';status.textContent=statusText.draft}
 syncBusyButtonState($('#cms-edit-form [data-transition="submit"]'),false);
 syncBusyButtonState($('[data-editor-submit]'),false);
 const submitButton=$('[data-editor-submit]');if(submitButton)submitButton.hidden=false;
 const previousStageLink=$('[data-editor-state-link]');if(previousStageLink)previousStageLink.hidden=true;
 syncBusyButtonState($('#cms-edit-form [data-transition="publish"]'),true);
 syncBusyButtonState($('#cms-edit-form [data-transition="archive"]'),true);
 const row=state.items.find(x=>x.slug===target.slug);
 if(row){row.revision=res.revision;row.status='draft';drawItems();updateSummary()}
}
async function persistDraft(automatic=false){
 clearTimeout(autosaveTimer);
 if(mode!=='admin'||!state.selected||!state.dirty||autosavePaused)return false;
 if(state.busy){if(automatic)autosaveTimer=setTimeout(()=>persistDraft(true),1600);return false}
 const target=state.selected,generation=editGeneration;
 let payload;
 try{payload=takeFields()}catch(e){
   autosaveLabel('保存检查未通过：'+e.message,'error');
   if(!automatic)message(e.message,false);return false
 }
 const cache=recoveryKey();keepRecovery(payload);
 btnDisable(true);autosaveLabel(automatic?'正在自动保存…':'正在保存草稿…','saving');
 try{
   const res=await api('/api/admin/content/'+target.kind+'/'+target.slug,{
     method:'PUT',body:JSON.stringify({payload,expected_revision:target.revision})});
   applyDraftResult(target,res,payload);
   if(generation===editGeneration&&state.selected===target){
     state.dirty=false;clearRecovery(cache);
     autosaveLabel('草稿已保存 · v'+res.revision,'saved');
   }else{
     state.dirty=true;
     autosaveLabel('上一版已保存，继续同步最新修改…','pending');
   }
   if(!automatic)message('草稿已保存 · v'+res.revision);
   return true;
 }catch(e){
   if(e.status===409){
     autosavePaused=true;
     autosaveLabel('版本冲突 · 自动保存已暂停。先复制当前修改，再重新打开最新记录。','error');
   }else autosaveLabel('保存失败：'+e.message+' · 可手动重试','error');
   if(!automatic)message(e.message,false);
   return false
 }finally{
   btnDisable(false);
   if(state.dirty&&!autosavePaused&&generation!==editGeneration)
     autosaveTimer=setTimeout(()=>persistDraft(true),1400);
 }
}
async function offerDraftRecovery(item){
 if(mode!=='admin')return;
 try{
   const key=recoveryKey(),cache=JSON.parse(sessionStorage.getItem(key)||'null');
   if(!cache)return;
   if(!cache.payload||cache.revision!==item.revision||Date.now()-cache.updatedAt>86400000){
     clearRecovery(key);return
   }
   if(JSON.stringify(cache.payload)===JSON.stringify(item.payload)){clearRecovery(key);return}
   if(confirm('此标签页存在未提交的内容修改。是否恢复并自动保存为草稿？')){
     state.selected.payload=cache.payload;
     renderForm(state.selected);
     clearRecovery(key);markDraftDirty();
   }else clearRecovery(key)
 }catch(_){}
}
function can(permission){return mode==='admin'&&state.capabilities.includes(permission)}
function markWorkspace(name){
 for(const element of $$('[data-workspace-link]')){
   const active=element.dataset.workspaceLink===name;
   element.classList.toggle('active',active);
   if(active)element.setAttribute('aria-current','page');
   else element.removeAttribute('aria-current');
 }
}
function setEditorTab(tab){
 const root=$('#cms-editor-body');if(!root||root.hidden)return;
 const options=Array.from(root.querySelectorAll('[data-editor-tab]'));
 const selected=options.some(x=>x.dataset.editorTab===tab)?tab:'content';
 state.editorTab=selected;
 for(const button of options){
   const name=button.dataset.editorTab,active=name===selected;
   const tabId='cms-editor-tab-'+name,paneId='cms-editor-pane-'+name;
   button.id=tabId;
   button.setAttribute('aria-controls',paneId);
   button.setAttribute('aria-selected',String(active));
   button.tabIndex=active?0:-1;
   const panel=root.querySelector('[data-editor-pane="'+name+'"]');
   if(panel){
     panel.id=paneId;
     panel.setAttribute('role','tabpanel');
     panel.setAttribute('aria-labelledby',tabId);
     panel.tabIndex=0;
     panel.hidden=!active;
   }
 }
 if(selected==='preview')refreshContentPreview();
}
// Horizontal editor tabs follow the same arrow / Home / End keyboard pattern on all screens.
function onEditorTabKeyDown(event){
 const button=event.target.closest?.('[data-editor-tab]');
 const bar=button?.closest('.atlas-v521-editor-tabs');
 if(!bar||!$('#cms-editor-body')?.contains(bar))return;
 const options=Array.from(bar.querySelectorAll('[data-editor-tab]'));
 const current=options.indexOf(button);if(current<0)return;
 let next;
 if(event.key==='ArrowRight')next=(current+1)%options.length;
 else if(event.key==='ArrowLeft')next=(current-1+options.length)%options.length;
 else if(event.key==='Home')next=0;
 else if(event.key==='End')next=options.length-1;
 else return;
 event.preventDefault();
 const target=options[next];
 setEditorTab(target.dataset.editorTab);
 target.focus({preventScroll:true});
 target.scrollIntoView({block:'nearest',inline:'nearest'});
}
async function logoutCms(){
 if(state.busy){message('草稿正在保存，请稍后再退出。',false);return}
 if(state.dirty&&!confirm('有尚未保存的修改。确认退出登录？'))return;
 const btn=$('#cms-logout');btn.disabled=true;
 try{await api('/api/auth/logout',{method:'POST'});
   location.assign('/login?next=%2Fadmin%2Fcontent');
 }catch(err){btn.disabled=false;message('退出失败：'+err.message,false)}
}
let keywordOffset=0,keywordRequest=0,keywordRows=[],keywordQuery=null;
const keywordLevels={core:'核心词',secondary:'关联词',long_tail:'长尾词',stretch:'长期竞争词'};
const keywordStates={mapped_draft:'映射草案',unmapped_research:'待映射',mixed_intent_review:'混合意图待复核',previous_hint_review:'原映射待复核',long_term_research:'长期研究'};
async function refreshKeywordResearch(offset=0,reset=false){
 const dialog=$('#cms-keyword-dialog'),status=$('#cms-keyword-status');
 if(!dialog.open||!can('view'))return;
 if(reset||!keywordQuery)keywordQuery=Object.fromEntries(['q','language','level','state','priority','formula','evidence'].map(k=>[k,$('#cms-keyword-'+k).value]));
 const request=++keywordRequest;
 const params=new URLSearchParams({...keywordQuery,offset:String(offset),limit:'25'});
 keywordRows=[];$('#cms-keyword-rows').textContent='';status.textContent='正在读取关键词研究数据…';
 for(const id of ['prev','next','copy'])$('#cms-keyword-'+id).disabled=true;
 try{
  const data=await api('/api/admin/seo/keywords?'+params);
  if(request!==keywordRequest||!dialog.open)return;
  keywordOffset=data.offset;keywordRows=data.items||[];
  const sum=data.summary||{};
  $('#cms-keyword-summary').textContent='候选词 '+data.total+' · 映射草案 '+sum.mapped+' · 同市场公开参考 '+sum.market_references+' · 已审核词 '+(sum.reviewed_keywords??0)+' · 已审核观测 '+(sum.reviewed_observations??0)+' · 直接数据验证 '+sum.direct_verified+' · 长期竞争词 '+sum.stretch;
  const formula=$('#cms-keyword-formula'),selected=keywordQuery.formula;
  formula.innerHTML='<option value="all">全部</option>'+(data.filters?.formula||[]).map(v=>'<option value="'+h(v)+'">'+h(v)+'</option>').join('');
  formula.value=selected;
  status.textContent='匹配 '+data.matched+' 条'+(keywordRows.length?' · 第 '+(keywordOffset+1)+'–'+(keywordOffset+keywordRows.length)+' 条':'')+'。所有词仍需真实搜索数据验证。';
  $('#cms-keyword-rows').innerHTML=keywordRows.map(r=>{
   const observations=(r.evidence||[]).map(m=>{
    const url=typeof m.url==='string'&&/^https:\/\//i.test(m.url)?m.url:'';
    return '<div class="cms-keyword-evidence"><strong>'+h(m.provider||'公开来源')+' · '+h(m.market||'未知市场')+'</strong><p>月搜索量：'+h(m.volume??'未提供')+' · KD：'+h(m.kd??'未提供')+' · CPC：'+h(m.cpc??'未提供')+' '+h(m.currency||'')+' · 广告竞争度：'+h(m.paid_competition_pct??'未提供')+'</p><p>'+h(m.observed_at||m.period||'统计时间未披露')+' · '+(m.confidence==='reviewed_import_unverified'?'已审核导入，非独立验证':'公开历史参考，非直接验证')+(m.market===r.market?'':' · 市场不匹配')+'</p><p>'+h(m.note||'')+(url?' <a href="'+h(url)+'" target="_blank" rel="noopener noreferrer">查看来源</a>':'')+'</p></div>';
   }).join('');
   return '<article class="cms-keyword-row"><div><strong>'+h(r.keyword)+'</strong><small>'+h(r.language.toUpperCase())+' · '+h(r.market)+' · '+h(keywordLevels[r.level]||r.level)+' · '+h(r.priority)+' · '+h(r.formula)+'</small></div><p>'+h(keywordStates[r.state]||r.state)+' · '+h(r.role||'未分配')+' · '+h(r.target_url||'未分配目标页面')+'</p><small>'+h(r.cluster)+' · '+h(r.intent)+' · '+(r.serp_sample?'已有搜索结果抽样':'搜索结果待复核')+'</small>'+(observations||'<p>搜索量 / KD：待验证</p>')+(r.has_reviewed?'<details class="cms-keyword-evidence" data-keyword-metrics="'+h(r.keyword)+'" data-metric-language="'+h(r.language)+'"><summary>历史指标对比（'+h(r.reviewed_count)+' 条已审核观测）</summary><div data-metric-results></div></details>':'')+'</article>';
  }).join('');
  $('#cms-keyword-prev').disabled=keywordOffset===0;
  $('#cms-keyword-next').disabled=keywordOffset+keywordRows.length>=data.matched;
  $('#cms-keyword-copy').disabled=!keywordRows.length;
 }catch(err){if(request===keywordRequest&&dialog.open)status.textContent='读取失败：'+err.message;}
}


async function loadKeywordMetrics(el){
 if(!el.open||el.dataset.loaded==='yes'||el.dataset.loaded==='loading')return;
 const out=el.querySelector('[data-metric-results]');if(!out)return;
 el.dataset.loaded='loading';out.textContent='正在读取历史指标…';
 try{
  const params=new URLSearchParams({keyword:el.dataset.keywordMetrics,language:el.dataset.metricLanguage});
  const r=await api('/api/admin/seo/keyword-metrics?'+params);
  if(!el.isConnected)return;
  const fmt=x=>x===null||x===undefined?'未知':h(x);
  const delta=x=>x===null||x===undefined?'不可比较':h((x>0?'+':'')+x);
  out.innerHTML=(r.series||[]).map(s=>'<section class="cms-keyword-evidence"><strong>'+h(s.market)+' · '+h(s.engine)+' · '+h(s.provider)+' · '+h(s.currency||'无币种')+'</strong><p>最新观测 '+h(s.latest.date)+'：'+(s.latest.conflict?'同日数据冲突，暂不采用':'搜索量 '+fmt(s.latest.volume)+' · KD '+fmt(s.latest.kd)+' · CPC '+fmt(s.latest.cpc))+'</p>'+(s.previous?'<p>较 '+h(s.previous.date)+'：搜索量 '+delta(s.delta.volume)+' · KD '+delta(s.delta.kd)+' · CPC '+delta(s.delta.cpc)+'</p>':'<p>仅一期数据，无法比较。</p>')+'<details><summary>全部日期记录（'+s.points.length+' 期）</summary>'+s.points.map(p=>'<p>'+h(p.date)+' · '+(p.conflict?'同日冲突':'搜索量 '+fmt(p.volume)+' · KD '+fmt(p.kd)+' · CPC '+fmt(p.cpc)+' · 广告竞争度 '+fmt(p.paid_competition_pct))+'</p>').join('')+'</details></section>').join('')||'<p>暂无可比较的审核记录。</p>';
  el.dataset.loaded='yes';
 }catch(err){if(el.isConnected){out.textContent='读取失败：'+err.message+'；关闭后重新展开可重试。';el.dataset.loaded='';}}
}

let keywordValidated=null,keywordImportBusy=false,keywordImportGeneration=0;
const keywordImportBase='/api/admin/seo/keyword-imports';
const keywordBatchStatus={pending:'待审核',reviewed:'已审核（非独立验证）',rejected:'已退回'};
function resetKeywordValidation(){
 keywordValidated=null;$('#cms-keyword-save').disabled=true;$('#cms-keyword-preview').textContent='';
}
function keywordEvidenceRows(rows){
 return (rows||[]).map(r=>'<article class="cms-keyword-row"><strong>'+h(r.keyword)+'</strong><p>'+h(r.language)+' · '+h(r.market)+' · '+h(r.engine)+' · '+h(r.provider)+' · '+h(r.observed_at)+'</p><p>月搜索量 '+h(r.volume??'未知')+' · KD '+h(r.kd??'未知')+' · CPC '+h(r.cpc??'未知')+' '+h(r.currency||'')+' · 广告竞争度 '+h(r.paid_competition_pct??'未知')+'</p><p>'+h(r.url)+'</p></article>').join('');
}
function keywordImportStatus(text){$('#cms-keyword-import-status').textContent=text;}
async function refreshKeywordHistory(){
 const gen=keywordImportGeneration;
 try{
  const result=await api(keywordImportBase);
  if(gen!==keywordImportGeneration)return;
  $('#cms-keyword-history').innerHTML=(result.items||[]).map(r=>'<article class="cms-keyword-row"><strong>'+h(keywordBatchStatus[r.status]||r.status)+' · '+h(r.row_count)+' 条</strong><p>'+h(r.created_at)+' '+h(r.review_note||'')+'</p><button type="button" class="cms-btn-secondary" data-keyword-batch="'+h(r.id)+'">查看完整批次</button></article>').join('')||'<p>暂无导入记录。</p>';
 }catch(err){if(gen===keywordImportGeneration)keywordImportStatus('读取历史失败：'+err.message)}
}
async function validateKeywordImport(save=false){
 if(!can('edit')||keywordImportBusy)return;
 const raw=$('#cms-keyword-csv').value,gen=keywordImportGeneration;
 if(save&&keywordValidated!==raw)return;
 keywordImportBusy=true;
 $('#cms-keyword-validate').disabled=true;$('#cms-keyword-save').disabled=true;
 keywordImportStatus(save?'正在保存待审核批次…':'正在校验…');
 try{
  const result=await api(keywordImportBase+(save?'':'/validate'),{method:'POST',body:JSON.stringify({csv:raw})});
  if(gen!==keywordImportGeneration)return;
  if(save){resetKeywordValidation();$('#cms-keyword-csv').value='';$('#cms-keyword-file').value='';keywordImportStatus('已登记 '+result.row_count+' 条观测，等待审核。');await refreshKeywordHistory();}
  else if($('#cms-keyword-csv').value===raw){
   keywordValidated=raw;keywordImportStatus('校验通过，共 '+result.row_count+' 条。预览前 5 条；尚未写入数据库。');
   $('#cms-keyword-preview').innerHTML=keywordEvidenceRows(result.items);
  }
 }catch(err){if(gen===keywordImportGeneration){resetKeywordValidation();keywordImportStatus(err.message);}}
 finally{keywordImportBusy=false;$('#cms-keyword-validate').disabled=false;$('#cms-keyword-save').disabled=keywordValidated===null;}
}
async function showKeywordBatch(id){
 const gen=keywordImportGeneration;
 try{
  const r=await api(keywordImportBase+'/'+encodeURIComponent(id));
  if(gen!==keywordImportGeneration)return;
  $('#cms-keyword-batch-detail').innerHTML='<h3>批次详情 · '+h(keywordBatchStatus[r.status]||r.status)+'</h3>'+keywordEvidenceRows(r.items)+(r.status==='pending'&&can('review')?'<label>审核说明<textarea id="cms-keyword-review-note" rows="2" maxlength="500" placeholder="至少 5 字，说明数据来源及检查情况"></textarea></label><div class="cms-form-actions"><button type="button" class="cms-btn-primary" data-keyword-review="reviewed" data-batch-id="'+h(id)+'">审核通过</button><button type="button" class="cms-btn-secondary" data-keyword-review="rejected" data-batch-id="'+h(id)+'">退回</button></div>':'');
 }catch(err){if(gen===keywordImportGeneration)keywordImportStatus(err.message)}
}
async function reviewKeywordBatch(id,status){
 if(!can('review')||keywordImportBusy)return;
 const note=$('#cms-keyword-review-note')?.value.trim()||'',gen=keywordImportGeneration;
 if(note.length<5){keywordImportStatus('请填写至少 5 字审核说明。');return;}
 keywordImportBusy=true;
 try{
  await api(keywordImportBase+'/'+encodeURIComponent(id)+'/review',{method:'POST',body:JSON.stringify({status,note})});
  if(gen!==keywordImportGeneration)return;
  keywordImportStatus('审核状态已记录，不会修改线上 SEO。');
  await refreshKeywordHistory();await showKeywordBatch(id);await refreshKeywordResearch(keywordOffset);
 }catch(err){if(gen===keywordImportGeneration)keywordImportStatus(err.message)}
 finally{keywordImportBusy=false;}
}

function openKeywordResearch(){
 if(!can('view'))return;
 const settings=$('#cms-settings-dialog');if(settings.open)settings.close();
 const dialog=$('#cms-keyword-dialog');if(!dialog.open)dialog.showModal();
 $('#cms-keyword-import-editor').hidden=!can('edit');
 refreshKeywordResearch(0,true);
}

function setCmsRole(){
 const title={owner:'最高管理员',editor:'内容编辑',reviewer:'审核员'}[state.role]||'未授权';
 $('#cms-role').textContent=(state.user?.display_name||'Atlas')+' · '+title;
 $('#cms-logout').hidden=mode!=='admin';
 $('#cms-tools-menu').hidden=!can('view');
 $('#cms-settings-open').hidden=!can('view');
 $('#cms-page-seo-open').hidden=!can('view');
 $('#cms-keyword-open').hidden=!can('view');
 $$('[data-owner-only]').forEach(el=>el.hidden=!can('team'));
 $('#cms-new').hidden=!can('edit');
 $('#cms-export').hidden=!can('export');
 $('#cms-media-open').hidden=!can('media');
 $('#cms-categories-open').hidden=!can('taxonomy');
 $('#cms-tags-open').hidden=!can('taxonomy');
 $('#cms-team-open').hidden=!can('team');
 $('#cms-schedules-open').hidden=!can('view');
 $('#cms-review-shortcut').hidden=!can('view');
 $$('.side-nav a[href="/admin"],.side-nav a[href="/admin#traffic"]').forEach(a=>a.hidden=!can('team'));
 const options=[];
 if(can('edit'))options.push(['submit','提交审核']);
 if(can('review'))options.push(['publish','批量发布'],['archive','归档下线']);
 $('#cms-bulk-action').innerHTML=options.map(([key,label])=>'<option value="'+key+'">'+label+'</option>').join('');
}
function btnDisable(value){
 state.busy=value;
 $$('[data-editor-pane] button,#cms-editor-body .cms-edit-quick-actions button,#cms-new,#cms-refresh,#cms-export').forEach(button=>{
  if(button.dataset.alwaysEnabled)return;
  if(value){
   if(button.dataset.cmsBeforeBusy===undefined)button.dataset.cmsBeforeBusy=button.disabled?'1':'0';
   button.disabled=true;
  }else if(button.dataset.cmsBeforeBusy!==undefined){
   button.disabled=button.dataset.cmsBeforeBusy==='1';
   delete button.dataset.cmsBeforeBusy;
  }
 });
}
function setNotice(text,error=false){const el=$('#cms-notice');el.innerHTML='<div>'+icon(error?'lock':mode==='preview'?'lock':'check')+'<span>'+h(text)+'</span></div><span>'+(error?'REQUIRES ACTION':mode==='preview'?'PUBLIC PREVIEW':'ADMIN ONLY')+'</span>';el.hidden=mode==='admin'&&!error;el.classList.toggle('cms-notice-error',error)}
function listUrl(){return editorUrl(null)}
function showKind(){
 $('#cms-current-kind').textContent=kinds[state.kind].label.toUpperCase();
 $('#cms-browser-title').textContent=kinds[state.kind].title;
 const subtitle=$('#cms-browser-subtitle');if(subtitle)subtitle.textContent='选择一条记录，查看详情或直接编辑。';
 $$('[data-kind-link]').forEach(a=>{a.classList.toggle('active',a.dataset.kindLink===state.kind);a.href='?kind='+a.dataset.kindLink});
 $('#cms-create-kind').value=state.kind;
}
function stateClasses(x){return '<span class="cms-item-state" data-status="'+h(x)+'">'+h(statusText[x]||x)+'</span>'}
function renderListContext(filtered){
 const banner=$('#cms-v559-filter-context'),label=$('#cms-v559-filter-description');
 if(!banner||!label)return;
 const bits=[];
 if(state.status)bits.push('状态：'+(statusText[state.status]||state.status));
 if(state.q.trim())bits.push('搜索：“'+state.q.trim().slice(0,80)+'”');
 banner.hidden=!bits.length;
 label.textContent=bits.length?'当前筛选 · '+bits.join(' · ')+' · 找到 '+filtered.length+' 条':'';
}
function renderListFailure(error,slug=''){
 const root=$('#cms-v559-load-failure');if(!root)return;
 const status=Number(error?.status)||0,login=status===401||/会话已过期|请先登录/.test(String(error?.message||''));
 const detail=login?'登录已失效，重新登录后可继续管理内容。'
  :status===403?'当前账号没有权限读取这项内容，请联系管理员。'
  :'读取失败。请检查网络后重试，刷新不会自动提交或发布内容。';
 root.hidden=false;
 root.innerHTML='<div><strong>'+(slug?'这条内容暂时打不开':'内容列表暂时无法读取')+'</strong>'
  +'<p>'+h(detail)+'</p><small>'+h(error?.message||'未取得服务器响应')+'</small></div>'
  +'<div class="cms-v559-retry-actions">'
  +(login?'<a href="/login?next=%2Fadmin%2Fcontent">重新登录</a>'
   :'<button type="button" data-v559-retry-load="'+h(slug)+'">重新尝试</button>')+'</div>';
}
function clearListFailure(){const root=$('#cms-v559-load-failure');if(root){root.hidden=true;root.innerHTML=''}}

function updateSummary(){
 const counts={source:0,draft:0,review:0,published:0,archived:0,public:0};
 for(const x of state.items)counts[x.status]=(counts[x.status]||0)+1;
 const numbers=[state.items.length,counts.source+counts.public,counts.draft,counts.review,counts.published];
 document.querySelectorAll('.cms-metric strong').forEach((el,i)=>el.textContent=numbers[i].toLocaleString('zh-CN'));
 const button=$('#cms-review-filter');
 if(button){button.hidden=mode!=='admin'||!can('review')||!counts.review;button.textContent='待审核 '+counts.review+' 条 · 直接处理'}
}
function listFiltered(){
 const q=state.q.toLocaleLowerCase().trim();
 const items=state.items.filter(x=>(!state.status||x.status===state.status)&&(!q||(x.label+' '+x.sector+' '+x.slug).toLocaleLowerCase().includes(q)));
 const names=(a,b)=>String(a.label||a.slug).localeCompare(String(b.label||b.slug),'zh-CN',{numeric:true,sensitivity:'base'});
 if(state.sort==='name')return items.sort(names);
 if(state.sort==='status'){
  const rank={review:0,draft:1,published:2,archived:3,source:4,public:5};
  return items.sort((a,b)=>(rank[a.status]??6)-(rank[b.status]??6)||names(a,b));
 }
 return items.sort((a,b)=>(Date.parse(b.updated_at||'')||0)-(Date.parse(a.updated_at||'')||0)||names(a,b));
}
function listPage(filtered=listFiltered()){
 const count=Math.max(1,Math.ceil(filtered.length/state.pageSize));
 state.page=Math.min(count,Math.max(1,state.page));
 const offset=(state.page-1)*state.pageSize;
 return filtered.slice(offset,offset+state.pageSize);
}
function updateListPager(filtered,items){
 const pager=$('#cms-list-pager');if(!pager)return;
 const pages=Math.max(1,Math.ceil(filtered.length/state.pageSize));
 const first=items.length?(state.page-1)*state.pageSize+1:0;
 const last=items.length?first+items.length-1:0;
 pager.hidden=pages<=1;
 $('#cms-page-info').textContent='第 '+state.page+' / '+pages+' 页';
 $('#cms-page-prev').disabled=state.page<=1;
 $('#cms-page-next').disabled=state.page>=pages;
 $('#cms-browser-footer').textContent='显示 '+first+'–'+last+' 条，共 '+filtered.length+' 条'+(filtered.length!==state.items.length?'（总计 '+state.items.length+' 条）':'');
}
function changeListPage(direction){
 const count=Math.max(1,Math.ceil(listFiltered().length/state.pageSize));
 const page=Math.min(count,Math.max(1,state.page+direction));
 if(page===state.page)return;
 state.page=page;state.selectedSlugs.clear();
 drawItems();
 $('#cms-items').scrollTop=0;
 $('#cms-page-info').focus({preventScroll:true});
}
const bulkActionRules={
 submit:{status:'draft',permission:'edit',verb:'提交审核',button:'提交审核',help:'草稿'},
 publish:{status:'review',permission:'review',verb:'发布',button:'批量发布',help:'待审核内容'},
 archive:{status:'published',permission:'review',verb:'归档下线',button:'归档下线',help:'已发布内容'}
};
function bulkEligibility(item,action=$('#cms-bulk-action')?.value||'submit'){
 const rule=bulkActionRules[action];
 if(!rule)return {ok:false,reason:'请先选择批量操作'};
 if(!can(rule.permission))return {ok:false,reason:'当前账号没有此操作权限'};
 if(item.status!==rule.status)return {ok:false,reason:'此操作仅支持'+rule.help};
 if(!(Number(item.revision)>0))return {ok:false,reason:'此内容还没有可操作的版本'};
 return {ok:true,reason:''};
}
function setStudioMode(editing){
 if(editing)closeSeoAudit();
 const layout=$('.cms-split');if(layout)layout.classList.toggle('cms-editing',Boolean(editing));
 document.body.classList.toggle('cms-editor-active',Boolean(editing));
 const metrics=$('#cms-metrics');if(metrics)metrics.hidden=Boolean(editing);
 const guide=$('.cms-workflow-guide');if(guide)guide.hidden=Boolean(editing);
}
function editorUrl(slug){
 const url=new URL(location.href);url.searchParams.set('kind',state.kind);
 url.searchParams.delete('edit');url.searchParams.delete('workspace');url.searchParams.delete('status');
 if(slug)url.searchParams.set('edit',slug);
 return url.pathname+url.search;
}
function closeEditor(push=true){
 if(state.busy){message('草稿正在保存，请完成后返回。',false);return false}
 if(state.dirty&&!confirm('修改尚未保存，确定放弃并返回内容列表吗？'))return false;
 clearTimeout(autosaveTimer);editGeneration++;autosavePaused=false;
 if(state.dirty)clearRecovery();state.dirty=false;state.selected=null;
 $('#cms-editor-body').hidden=true;$('#cms-empty').hidden=false;
 setStudioMode(false);drawItems();clearListFailure();
 if(push)history.pushState({},'',editorUrl(null));
 // Restore the content list position instead of leaving users halfway down the page.
 window.scrollTo({top:contentListScrollY,behavior:'instant'});
 const listHeading=$('#cms-browser-title');if(listHeading){listHeading.setAttribute('tabindex','-1');listHeading.focus({preventScroll:true})}
 return true;
}
function rowImage(x){
 if(x.kind==='site')return '/screenshots/sites/'+x.slug+'.webp';
 if(x.kind==='module')return '/screenshots/modules/'+x.slug+'.webp';
 return '';
}
function listNextAction(item){
 if(mode==='preview')return '查看公开内容 →';
 if(item.status==='source')return can('edit')?'完善内容并保存草稿 →':'查看收录资料 →';
 if(item.status==='draft')return can('edit')?'继续编辑 · 提交审核 →':'查看草稿 →';
 if(item.status==='review')return can('review')?'核对修改 · 审核发布 →':'查看审核进度 →';
 if(item.status==='published')return can('edit')?'查看已发布内容 · 可更新 →':'查看发布记录 →';
 if(item.status==='archived')return can('edit')?'查看归档 · 可重新编辑 →':'查看归档记录 →';
 return '查看内容 →';
}
// V56: On-demand audit of published content. The scan never changes CMS drafts.
let seoAuditGeneration=0,seoAuditData=null,seoAuditShown=12;
let seoAuditTarget=null;
function seoTargetMatches(kind,slug){
 return seoAuditTarget&&seoAuditTarget.kind===kind&&seoAuditTarget.slug===slug;
}
function seoTargetSummary(result){
 const previous=new Set((seoAuditTarget?.issues||[]).map(x=>x.code));
 const current=result.issues||[];
 const outstanding=current.filter(x=>previous.has(x.code)).length;
 if(outstanding)return '仍需整改：原有问题有 '+outstanding+' 项未消除，当前公开版本共有 '+current.length+' 项建议。';
 if(current.length)return '原有问题已消除，但公开版本仍有 '+current.length+' 项其他建议。';
 return 'SEO 复查通过：原有问题已经消除，公开版本无基础质量警告。';
}
async function verifySeoPublished(){
 const selected=seoAuditTarget;
 if(!selected||selected.stage!=='published')return null;
 const response=await api('/api/admin/seo/audit/item?kind='+encodeURIComponent(selected.kind)
                          +'&slug='+encodeURIComponent(selected.slug));
 if(selected!==seoAuditTarget)return null;
 selected.lastChecked=response;
 return seoTargetSummary(response);
}
function renderSeoAuditFollowup(label=''){
 const node=$('#cms-audit-followup');
 if(node){node.hidden=!label;node.textContent=label;}
}
function focusSeoIssue(issue){
 if(!can('edit')||!state.selected)return;
 const fields={
  title:['#field-seo_title','#field-name','#field-title'],
  duplicate_title:['#field-seo_title','#field-name','#field-title'],
  description:['#field-seo_description','#field-summary','#field-subtitle','#field-lesson','#field-question'],
  duplicate_description:['#field-seo_description','#field-summary','#field-subtitle','#field-lesson','#field-question'],
  source:['#field-url'],source_url:['#field-url'],image:['#field-screenshot_url','#field-cover_image'],
  date:['#field-published_at'],context:['#field-when'],links:['#field-modules','#field-site_id'],
  depth:state.selected.kind==='article'
   ?['[data-block-text]','[data-v51-paragraphs]']
   :['#field-summary','#field-focus','#field-lesson','#field-principle','#field-when'],
  alt:['[data-block-alt]','[data-v513-caption]'],
  invalid_links:['[data-block-url]'],sources:['#field-references','[data-block-url]'],
  broken_refs:['#field-references'],image_labels:['[data-gallery-label]']
 };
 setEditorTab('content');
 const target=(fields[issue.code]||[]).map(selector=>$(selector)).find(Boolean);
 if(target){
  const details=target.closest('details');if(details)details.open=true;
  target.scrollIntoView({behavior:'smooth',block:'center'});target.focus?.({preventScroll:true});
 }else $('.cms-audit-editor-note')?.scrollIntoView({behavior:'smooth',block:'start'});
}

function closeSeoAudit(clear=false){
 seoAuditGeneration++;
 const panel=$('#cms-audit-panel'),button=$('#cms-audit-open');
 if(panel)panel.hidden=true;
 if(button)button.setAttribute('aria-expanded','false');
 if(clear)seoAuditData=null;
}
function renderSeoAuditOverview(data){
 const root=$('#cms-audit-overview');
 if(!root)return;
 root.hidden=!data;
 if(!data){root.textContent='';return;}
 const groups=(data.sections||[]).map(x=>'<div class="cms-audit-overview-kind"><span>'
  +h(x.label)+'</span><strong>'+Number(x.flagged||0)+' / '+Number(x.total||0)+'</strong>'
  +'<small>'+Number(x.high||0)+' 条优先</small></div>').join('');
 const issues=(data.top_issues||[]).slice(0,6).map(x=>'<span class="cms-audit-issue-chip">'
  +h(x.label)+' · '+Number(x.count||0)+'</span>').join('');
 root.innerHTML='<div class="cms-audit-overview-title"><strong>全站公开内容概览</strong><small>'
  +Number(data.total||0)+' 条公开 · '+Number(data.flagged||0)+' 条建议完善 · '+Number(data.high||0)
  +' 条优先</small></div><div class="cms-audit-overview-kinds">'+groups+'</div>'
  +(issues?'<p class="cms-audit-overview-caption">最常见的问题</p><div class="cms-audit-issue-chips">'+issues+'</div>':'');
}
function renderSeoAuditRows(){
 const list=$('#cms-audit-list'),more=$('#cms-audit-more');
 if(!list||!more||!seoAuditData)return;
 const priority=$('#cms-audit-priority')?.value||'all';
 const issues=(seoAuditData.items||[]).filter(x=>priority==='all'||x.priority===priority);
 list.innerHTML=issues.length?issues.slice(0,seoAuditShown).map(item=>
  '<article class="cms-audit-item"><div><strong>'+h(item.title)+'</strong>'
  +'<small>'+(item.priority==='high'?'优先处理 · ':'一般建议 · ')+item.issue_count+' 项 · '+h(item.issues.slice(0,3).map(x=>x.label).join('、'))+'</small></div>'
  +'<button type="button" data-seo-audit-edit="'+h(item.slug)+'">'+(can('edit')?'定位并整改':'定位并查看')+'</button></article>'
 ).join(''):'<p class="cms-audit-empty">当前筛选条件下没有待改善的记录，可切换其他筛选项查看。</p>';
 more.hidden=seoAuditShown>=issues.length;
 if(!more.hidden)more.textContent='继续查看（剩余 '+(issues.length-seoAuditShown)+' 条）';
}
// V72: explicit snapshots of published-only SEO issues, with saved-history comparison.
function seoHistoryDate(v){
 const date=new Date(v);
 return Number.isNaN(date.getTime())?String(v||''):date.toLocaleString('zh-CN',{
  year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'});
}
function renderSeoHistoryComparison(data){
 const el=$('#cms-audit-history-compare');if(!el)return;
 if(!data){el.textContent='保存至少两次快照后，才能对比新增、持续、解决及下线的问题。';return}
 const a=data.changes||{};
 const count=[['已消除','resolved_count'],['新增','introduced_count'],
              ['持续','persisting_count'],['随内容下线','unpublished_issue_count']];
 let html='<div class="cms-audit-history-stats">'+count.map(([label,key])=>
  '<div class="cms-audit-history-stat"><span>'+h(label)+'</span><strong>'
   +Number(a[key]||0)+'</strong></div>').join('')+'</div>';
 html+='<p class="cms-audit-history-note">新增公开记录 '+Number(a.new_record_count||0)
    +' 条 · 下线公开记录 '+Number(a.unpublished_record_count||0)
    +' 条。下线或归档不代表修复。</p>';
 const kinds={site:'网站案例',module:'页面模块',pattern:'设计模式',article:'研究文章'};
 for(const [label,key,num] of [['已消除问题','resolved','resolved_count'],
     ['新出现的问题','introduced','introduced_count'],
     ['内容下线（不算修复）','unpublished','unpublished_issue_count']]){
  const list=(a[key]||[]).slice(0,7);
  if(!list.length)continue;
  html+='<div class="cms-audit-history-group"><strong>'+h(label)+'</strong><ul>'
   +list.map(item=>'<li><span>'+h(kinds[item.kind]||item.kind)+' · '
     +h(item.title||item.slug)+'</span><small>'+h(item.label||item.code)+'</small></li>').join('')
   +'</ul>'+(Number(a[num]||0)>list.length?'<small>只展示部分示例，统计覆盖全部问题。</small>':'')
   +'</div>';
 }
 el.innerHTML=html;
}
function renderSeoHistory(data){
 const el=$('#cms-audit-history-content');if(!el)return;
 const list=Array.isArray(data.snapshots)?data.snapshots:[];
 if(!list.length){el.textContent='还没有保存历史基准。点击“保存全站巡检快照”即可记录当前公开内容。日常刷新不会自动记录。';
  renderSeoHistoryComparison(null);return}
 const option=list.map(item=>'<option value="'+h(item.id)+'">'
  +h(seoHistoryDate(item.created_at))+' · '+Number(item.summary?.flagged||0)+' 条待优化</option>').join('');
 el.innerHTML='<p class="cms-audit-history-note">最近 '+list.length+' 次已保存巡检，最新：'
  +h(seoHistoryDate(list[0].created_at))+' · '+Number(list[0].summary?.flagged||0)
  +' 条待优化。</p>'
  +(list.length>1?'<div class="cms-audit-history-choose"><label>基准时间'
   +'<select id="cms-audit-history-base">'+option+'</select></label><label>对比时间'
   +'<select id="cms-audit-history-current">'+option+'</select></label>'
   +'<button type="button" id="cms-audit-history-compare-button">比较变化</button></div>':'');
 if(list.length>1){
  $('#cms-audit-history-base').value=list[1].id;
  $('#cms-audit-history-current').value=list[0].id;
 }
 renderSeoHistoryComparison(data.latest_comparison);
}
async function refreshSeoHistory(){
 const parent=$('#cms-audit-history'),el=$('#cms-audit-history-content');
 if(mode!=='admin'||!parent||!el)return;
 parent.hidden=false;$('#cms-audit-save-history').hidden=!can('edit');
 const generation=seoAuditGeneration,kind=state.kind;
 el.textContent='正在读取历史巡检快照…';
 try{
  const data=await api('/api/admin/seo/history');
  if(generation!==seoAuditGeneration||kind!==state.kind||$('#cms-audit-panel').hidden)return;
  renderSeoHistory(data);
 }catch(err){
  if(generation!==seoAuditGeneration||kind!==state.kind||$('#cms-audit-panel').hidden)return;
  el.textContent='历史加载失败：'+err.message;
 }
}
async function saveSeoHistory(){
 if(!can('edit'))return;
 const btn=$('#cms-audit-save-history');if(!btn||btn.disabled)return;
 btn.disabled=true;btn.textContent='正在保存全站快照…';
 try{
  const value=await api('/api/admin/seo/history',{method:'POST'});
  message('巡检快照已保存 · '+Number(value.summary?.flagged||0)+' 条建议优化');
  await refreshSeoHistory();
 }catch(err){message('保存巡检快照失败：'+err.message,false)}
 finally{btn.disabled=false;btn.textContent='保存全站巡检快照'}
}
async function compareSeoHistorySelection(){
 const base=$('#cms-audit-history-base')?.value,current=$('#cms-audit-history-current')?.value;
 const out=$('#cms-audit-history-compare');
 if(!base||!current||!out)return;
 if(base===current){out.textContent='请选择两个不同时间的快照。';return}
 const generation=seoAuditGeneration;out.textContent='正在对比两次巡检…';
 try{
  const data=await api('/api/admin/seo/history/compare?base='+encodeURIComponent(base)
                        +'&current='+encodeURIComponent(current));
  if(generation!==seoAuditGeneration||$('#cms-audit-panel').hidden)return;
  renderSeoHistoryComparison(data);
 }catch(err){
  if(generation!==seoAuditGeneration||$('#cms-audit-panel').hidden)return;
  out.textContent='无法对比快照：'+err.message;
 }
}

// V73: view-only technical SEO/GEO preflight. No indexing or DNS claims.
function renderSeoReadiness(data){
 const el=$('#cms-seo-readiness'),summary=$('#cms-seo-readiness-summary');
 if(!el||!summary)return;
 const counts=data.counts||{};
 const headline=data.launch_status==='blocked'?'存在需要修复的技术问题':
  data.launch_status==='domain_pending'?'技术检查已执行 · 正式域名尚未绑定':
  '技术检查已执行 · 外部验证仍需确认';
 summary.textContent=headline+' · '+Number(data.inspected_urls||0)+' 个公开 URL · '
  +Number(counts.pass||0)+' 项通过 · '+Number(counts.pending||0)+' 项待配置 · '
  +Number(counts.fail||0)+' 项需处理';
 const classes={pass:'通过',pending:'待配置',fail:'需修复'};
 $('#cms-seo-readiness-checks').innerHTML=(data.checks||[]).map(c=>{
  const status=['pass','pending','fail'].includes(c.status)?c.status:'pending';
  return '<div class="cms-seo-readiness-check"><div><strong>'+h(c.title)+'</strong>'
   +'<small class="cms-seo-readiness-state" data-status="'+h(status)+'">'+classes[status]+'</small></div>'
   +'<p>'+h(c.detail)+'</p>'+(c.action?'<p class="cms-seo-readiness-action">'+h(c.action)+'</p>':'')
   +'</div>';
 }).join('');
 const issues=(data.examples||[]).slice(0,8);
 $('#cms-seo-readiness-examples').innerHTML=
  '<p class="cms-seo-readiness-caption">DNS、旧域名跳转及实际收录需要上线后从站外验证。</p>'
  +(issues.length?'<details><summary>查看 '+Number(data.issue_count||0)+' 处技术问题中的示例</summary><ul>'
   +issues.map(x=>'<li>'+h(x.path)+' · '+h(x.detail)+'</li>').join('')+'</ul></details>':'');
 el.hidden=false;
}
async function refreshSeoReadiness(){
 const root=$('#cms-seo-readiness');
 if(!root||mode!=='admin')return;
 root.hidden=false;
 const generation=seoAuditGeneration,kind=state.kind;
 const summary=$('#cms-seo-readiness-summary');
 summary.textContent='正在检查 Sitemap、Canonical、Schema 与站长验证配置…';
 try{
  const data=await api('/api/admin/seo/readiness');
  if(generation!==seoAuditGeneration||kind!==state.kind||$('#cms-audit-panel').hidden)return;
  renderSeoReadiness(data);
 }catch(error){
  if(generation!==seoAuditGeneration||kind!==state.kind||$('#cms-audit-panel').hidden)return;
  summary.textContent='技术验收失败：'+error.message;
 }
}

// V74: structured published-only content/link audit. A directory-listed page is
// not considered crawl-orphaned just because no editorial citation points at it.
let seoFinalRows=[],seoFinalRequest=0;
function renderSeoFinalItems(rows,append=false){
 const list=$('#cms-final-list');if(!list)return;
 if(!append)list.innerHTML='';
 const names={site:'网站案例',module:'页面模块',pattern:'设计模式',article:'研究文章'};
 const items=rows.map(x=>'<article class="cms-final-item"><div><strong>'+h(x.title)+'</strong>'
    +'<small>'+h(names[x.kind]||x.kind)+' · '+Number(x.issue_count||0)+' 项'
    +' · '+h((x.issues||[]).slice(0,3).map(y=>y.label).join('、'))+'</small></div>'
    +'<button type="button" data-final-open="'+h(x.kind)+':'+h(x.slug)+'">'
    +(can('edit')?'查看并整改':'查看记录')+'</button></article>').join('');
 if(items)list.insertAdjacentHTML('beforeend',items);
 else if(!append)list.innerHTML='<p class="cms-audit-empty">当前筛选条件没有待处理记录。</p>';
}
function renderSeoFinalSummary(data){
 const info=$('#cms-final-summary');if(!info)return;
 info.textContent=Number(data.total||0)+' 条公开资料 · '+Number(data.flagged||0)
  +' 条有建议 · '+Number(data.broken_records||0)+' 条关联需核对 · '
  +Number(data.thin_records||0)+' 条内容较薄 · '
  +Number(data.unlinked_records||0)+' 条缺少编辑关联';
 const tip=$('#cms-final-note');if(tip)tip.textContent=data.note||'';
}
async function refreshSeoFinalAudit(offset=0){
 if(mode!=='admin')return;
 const root=$('#cms-final-panel'),list=$('#cms-final-list'),more=$('#cms-final-more');
 if(!root||!list||!more)return;
 root.hidden=false;
 const currentKind=state.kind,kind=$('#cms-final-kind')?.value||'all';
 const generation=seoAuditGeneration,request=++seoFinalRequest;
 if(offset===0){seoFinalRows=[];list.innerHTML='<p class="cms-loading">正在检查公开内容关联和研究证据…</p>';}
 more.hidden=true;
 try{
  const result=await api('/api/admin/seo/final-audit?kind='+encodeURIComponent(kind)
    +'&offset='+offset+'&limit=12');
  if(request!==seoFinalRequest||generation!==seoAuditGeneration||
     currentKind!==state.kind||$('#cms-audit-panel').hidden)return;
  seoFinalRows.push(...(result.items||[]));
  renderSeoFinalSummary(result);
  renderSeoFinalItems(result.items||[],offset>0);
  more.hidden=!result.has_more;
  more.dataset.nextOffset=String(offset+(result.items||[]).length);
  if(result.has_more)more.textContent='继续查看（剩余 '+Math.max(0,result.matched-seoFinalRows.length)+' 条）';
 }catch(error){
  if(request!==seoFinalRequest||generation!==seoAuditGeneration||
      currentKind!==state.kind||$('#cms-audit-panel').hidden)return;
  if(offset===0)list.innerHTML='<p class="cms-audit-empty">内容与关联检查失败：'+h(error.message)+'</p>';
  else message('更多问题加载失败：'+error.message,false);
 }
}
async function openSeoFinalFinding(kind,slug){
 const issue=seoFinalRows.find(x=>x.kind===kind&&x.slug===slug);
 if(!issue||state.busy)return;
 const original=seoAuditTarget;
 if(kind!==state.kind){
  if(!await changeKind(kind))return;
 }
 if(!state.items.some(x=>x.slug===slug)){
  message('内容已不在当前列表，请刷新后重新检查。',false);return;
 }
 seoAuditTarget={kind,slug,issues:issue.issues.map(x=>({...x})),
  stage:'editing',lastChecked:null};
 const opened=await selectItem(slug,true);
 if(!opened){seoAuditTarget=original;return;}
 if(can('edit')){
  const first=issue.issues.find(x=>x.priority==='high')||issue.issues[0];
  if(first)focusSeoIssue(first);
 }
}

async function runPublishedSeoAudit(){
 if(mode!=='admin')return;
 const panel=$('#cms-audit-panel'),trigger=$('#cms-audit-open');
 if(!panel||!trigger)return;
 panel.hidden=false;trigger.setAttribute('aria-expanded','true');
 const kind=state.kind,generation=++seoAuditGeneration;
 seoAuditShown=12;
 renderSeoAuditOverview(null);
 $('#cms-audit-summary').textContent='正在检查当前栏目已公开的内容…';
 $('#cms-audit-list').innerHTML='<p class="cms-loading">正在分析标题、描述、来源和关联资料…</p>';
 $('#cms-audit-more').hidden=true;
 renderSeoAuditFollowup('');
 try{
  const data=await api('/api/admin/seo/audit?kind='+encodeURIComponent(kind));
  if(generation!==seoAuditGeneration||kind!==state.kind||panel.hidden)return;
  seoAuditData=data;
  renderSeoAuditOverview(data.overview);
  $('#cms-audit-summary').textContent='共 '+data.total+' 条公开资料 · '+data.flagged+' 条有优化建议（'+data.high+' 条需优先处理） · '+data.clear+' 条通过基础检查';
  $('#cms-audit-note').textContent=data.note+(data.remaining?' · 列表仅列出前 '+data.items.length+' 条优先处理内容。':'');
  renderSeoAuditRows();
  await Promise.all([refreshSeoHistory(),refreshSeoReadiness(),refreshSeoFinalAudit()]);
  if(seoAuditTarget?.kind===kind){
   if(seoAuditTarget.stage==='published'){
    try{
     const status=await verifySeoPublished();
     if(status&&generation===seoAuditGeneration&&!panel.hidden)
      renderSeoAuditFollowup('「'+seoAuditTarget.slug+'」'+status);
    }catch(error){
     if(generation===seoAuditGeneration&&!panel.hidden)
      renderSeoAuditFollowup('公开 SEO 复查失败：'+error.message+'。可重新巡检。');
    }
   }else renderSeoAuditFollowup('「'+seoAuditTarget.slug+'」'+(
     seoAuditTarget.stage==='review'?'正在等待审核，公开版本未更改。':
     seoAuditTarget.stage==='draft'?'已保存草稿，但还没有更新公开版本。':
     '尚未完成公开 SEO 整改。'));
  }
 }catch(error){
  if(generation!==seoAuditGeneration||kind!==state.kind||panel.hidden)return;
  $('#cms-audit-summary').textContent='本次巡检没有完成';
  $('#cms-audit-list').innerHTML='<div class="cms-error">'+h(error.message)+'</div>';
 }
}

function drawItems(){
 const filtered=listFiltered(),items=listPage(filtered),root=$('#cms-items');
 root.innerHTML=items.length?items.map(item=>{
   const img=rowImage(item),actionLabel=can('edit')?'编辑内容':can('review')?'查看并审核':'查看内容';
   const bulkRule=bulkEligibility(item),bulkChecked=state.selectedSlugs.has(item.slug);
   const bulkSelect=mode==='admin'&&item.status!=='source'
    ?'<label class="cms-v51-select" aria-label="选择 '+h(item.label)+'"><input type="checkbox" data-bulk-select="'+h(item.slug)+'" '+(bulkChecked?'checked':'')+(!bulkRule.ok?' disabled title="'+h(bulkRule.reason)+'"':'')+'></label>':'';
   const compare=mode==='admin'&&can('review')&&item.status==='review'
    ?'<button type="button" class="cms-v555-row-compare" data-review-compare="'+h(item.slug)+'" aria-label="对比 '+h(item.label)+' 的待审核修改">对比修改</button>':'';
   return '<div class="cms-v51-row">'+bulkSelect+'<button type="button" class="cms-item '+(state.selected?.slug===item.slug?'active':'')+'" data-pick="'+h(item.slug)+'" aria-label="'+actionLabel+'：'+h(item.label)+'">'
   +'<span class="cms-item-thumb">'+(img?'<img src="'+h(img)+'" loading="lazy" alt="">':icon(kinds[state.kind].icon))+'</span>'
   +'<span class="cms-item-copy"><strong>'+h(item.label)+'</strong><small>'+h(item.sector||item.slug)+'</small><small class="cms-item-open-label">'+h(listNextAction(item))+'</small></span>'
   +stateClasses(item.status)+'</button>'+compare+'</div>';
 }).join(''):'<div class="cms-empty-results" role="status"><strong>'+(state.q||state.status?'没有匹配的内容':'当前还没有内容')+'</strong><p>'+(state.q||state.status?'请使用上方“清除筛选”，或调整关键词和状态。'
   :mode==='preview'?'此栏目暂未收录公开内容，可以先查看其他栏目。'
   :can('edit')?'这里还没有内容，点击下方按钮创建第一条草稿。'
   :'这里还没有内容，请联系具有编辑权限的团队成员添加。')+'</p>'
  +(!(state.q||state.status)&&can('edit')?'<button type="button" data-v559-create-first>新建第一条内容</button>':'')+'</div>';
 $('#cms-count').textContent=filtered.length+' 条';
 renderListContext(filtered);
 updateListPager(filtered,items);
  // Bulk actions are progressive enhancement: never discard a loaded content list if toolbar rendering fails.
  try{updateBulkToolbar()}catch(error){
    console.error('[CMS] bulk toolbar rendering failed; content list remains available',error);
    const toolbar=$('#cms-bulk-toolbar');if(toolbar)toolbar.hidden=true;
  }
}
async function loadKind(keep=false){
 closeSeoAudit(true);
 $('#cms-audit-open').hidden=mode!=='admin';
 showKind();
 $('#cms-items').innerHTML='<div class="cms-loading">正在读取内容…</div>';
 let records=[],items=[];
 try{
  if(mode==='admin'){
   const res=await api('/api/admin/content?kind='+state.kind);
   if(!Array.isArray(res.items))throw Error('内容服务返回的数据格式不正确。');
   items=res.items;
  }else{
   const json=await api(kinds[state.kind].public);
   records=state.kind==='site'?json.sites:state.kind==='module'?json.modules:state.kind==='article'?json.articles:json;
   if(!Array.isArray(records))throw Error('公开栏目返回的数据格式不正确。');
   for(const p of records){const slug=p.id;state.records[slug]=p;
    items.push({kind:state.kind,slug,label:p.name||p.title||slug,status:'public',source:'repository',revision:0,
     url:kinds[state.kind].url+slug,sector:p.sector||p.category||p.family||''});
   }
   items.sort((a,b)=>a.label.localeCompare(b.label,'zh'));
  }
 }catch(error){
  state.items=[];state.selected=null;state.selectedSlugs.clear();
  setStudioMode(false);updateSummary();drawItems();renderListFailure(error);
  throw error;
 }
 clearListFailure();
 if($('#cms-notice')?.classList.contains('cms-notice-error'))
  setNotice('内容已成功重新加载，可以继续安全编辑。');
 state.items=items;state.selectedSlugs.clear();updateSummary();drawItems();
 if(keep&&state.selected){
  const target=items.find(x=>x.slug===state.selected.slug);
  if(target)await selectItem(target.slug);
  else{state.selected=null;setStudioMode(false);drawItems()}
 }
}
function formField(spec,values,editable){
 const [name,label,type,required]=spec,value=values[name]??((type==='json'||type==='lines')?[]:type==='bool'?false:'');
 const inputName='field-'+name,disabled=editable?'':' disabled';
 const mediaField=(name==='cover_image'||name==='screenshot_url')&&editable&&can('media');
 const attr='id="'+inputName+'" data-field="'+h(name)+'" data-type="'+h(type)+'"';
 let input='';
 if(name==='sector'&&state.kind==='site'&&type==='text'){
   input='<input '+attr+disabled+' list="cms-site-sector-options" type="text" value="'+h(value)+'"'+(required?' required':'')+' placeholder="例如 工业制造">';
 }
 else if(name==='cover_site'&&state.kind==='article'&&state.siteChoices.length){
   const options=state.siteChoices;
   input='<select '+attr+disabled+'><option value="">不关联网站（使用独立封面）</option>'
     +(!options.some(x=>x.id===value)&&value?'<option value="'+h(value)+'" selected>'+h(value)+'（现有案例）</option>':'')
     +options.map(x=>'<option value="'+h(x.id)+'"'+(value===x.id?' selected':'')+'>'+h(x.name||x.id)+'</option>').join('')+'</select>';
 }
 else if((name==='category'&&state.kind==='module'||name==='family'&&state.kind==='pattern')&&type==='text'){
   const canonical=(state.moduleCategoryDictionary?.groups||[]).map(x=>x.preferred);
   const options=Array.from(new Set((state.kind==='module'&&canonical.length?canonical:state.taxonomy[state.kind]||[]).filter(x=>typeof x==='string'&&x.trim()))).sort();
   input='<input '+attr+disabled+' list="cms-existing-'+name+'" type="text" value="'+h(value)+'"'+(required?' required':'')+' placeholder="选择已有分类或输入新分类">'
     +'<datalist id="cms-existing-'+name+'">'+options.map(x=>'<option value="'+h(x)+'"></option>').join('')+'</datalist>';
 }
 else if(name==='site_id'&&state.kind==='module'&&state.siteChoices.length){
   const options=state.siteChoices;
   input='<select '+attr+disabled+' required><option value="">选择关联的网站案例</option>'
     +(!options.some(x=>x.id===value)&&value?'<option value="'+h(value)+'" selected>'+h(value)+'（现有案例）</option>':'')
     +options.map(x=>'<option value="'+h(x.id)+'"'+(value===x.id?' selected':'')+'>'+h(x.name||x.id)+'</option>').join('')+'</select>';
 }
 else if(name==='category'&&state.kind==='article'){
   const items=state.categoryRecords.length?state.categoryRecords.map(x=>({id:x.id,name:x.name})):
     (state.taxonomy.article||[]).map(id=>({id,name:id}));
   if(value&&!items.some(x=>x.id===value))items.unshift({id:value,name:value+'（待核对）'});
   input='<select '+attr+disabled+' required><option value="">选择文章分类</option>'
     +items.map(x=>'<option value="'+h(x.id)+'"'+(value===x.id?' selected':'')+'>'+h(x.name)+' · '+h(x.id)+'</option>').join('')+'</select>';
 }
 else if(type==='bool')input='<select '+attr+disabled+'><option value="false"'+(!value?' selected':'')+'>否</option><option value="true"'+(value?' selected':'')+'>是</option></select>';
 else if(type==='json'){
   const pretty=typeof value==='string'?value:JSON.stringify(value,null,2);
   input='<textarea '+attr+disabled+' rows="7" spellcheck="false">'+h(pretty)+'</textarea>';
 }else if(type==='lines'&&name==='modules'&&state.kind==='pattern'){
   input='<textarea '+attr+disabled+' rows="4" placeholder="每行一个模块标识">'+h(Array.isArray(value)?value.join('\n'):String(value||''))+'</textarea>'
    +(editable&&state.moduleChoices.length?'<div class="cms-module-picker"><label for="cms-module-search">查找已公开模块</label><input id="cms-module-search" type="search" placeholder="标题、网站、分类或 ID"><div><select id="cms-module-choice" aria-label="页面模块"><option value="">选择模块…</option>'+state.moduleChoices.map(m=>'<option value="'+h(m.id)+'">'+h(m.title)+' · '+h(m.site)+(m.category?' · '+h(m.category):'')+'</option>').join('')+'</select><button type="button" data-add-module>添加</button></div></div>':'')
    +'<small>保留已有模块标识；添加的模块不会在草稿审核前公开。</small>';
 }else if(type==='lines')input='<textarea '+attr+disabled+' rows="4" placeholder="每行写一条设计亮点">'+h(Array.isArray(value)?value.join('\n'):String(value||''))+'</textarea>';
 else if(type==='long')input='<textarea '+attr+disabled+' rows="4"'+(required?' required':'')+'>'+h(value)+'</textarea>';
 else input='<input '+attr+(name==='category'&&state.kind==='article'?' list="v51-categories"':'')+disabled+' type="'+(type==='url'?'url':type==='number'?'number':'text')+'" value="'+h(value)+'"'+(required?' required':'')+'>';
 return '<div class="cms-field" data-json="'+(type==='json')+'" data-multiline="'+(type==='long')+'"><label for="'+inputName+'">'+h(label)+(required?' *':'')+'</label>'+input+(mediaField?'<button type="button" class="cms-field-media-pick" data-editor-pick-media="'+h(inputName)+'">从媒体库选择或上传图片</button>':'')+'</div>';
}
// V52.1 · A small, beginner-friendly site editor. Keep source fields, not a JSON textarea.
function validSiteShot(url){
 return typeof url==='string'&&((/^\/screenshots\/[a-zA-Z0-9_./-]{1,200}$/.test(url)&&!url.includes('..'))||/^\/api\/media\/[0-9a-f-]{36}$/.test(url));
}
function galleryValue(){
 try{const items=JSON.parse($('#field-gallery')?.value||'[]');
  return Array.isArray(items)?items.filter(x=>x&&validSiteShot(x.url)).slice(0,16):[];
 }catch{return []}
}
function galleryCards(items){
 const editable=can('edit');
 if(!items.length)return '<p class="cms-gallery-empty">还没有其他页面截图。上传产品页、解决方案页、移动端等截图，案例详情页就能切换查看。</p>';
 return items.map((x,i)=>'<article class="cms-gallery-card" data-gallery-index="'+i+'">'
 +'<img class="cms-gallery-thumb" src="'+h(x.url)+'" alt="'+h(x.label||'页面截图')+'" loading="lazy">'
 +'<div class="cms-gallery-info"><label>截图名称<input type="text" data-gallery-label maxlength="80" value="'+h(x.label||'')+'" placeholder="例如 产品详情页"'+(editable?'':' disabled')+'></label>'
 +'<div class="cms-gallery-actions">'+(editable?'<button type="button" data-gallery-cover="'+i+'">设为封面</button>'
 +'<button type="button" data-gallery-move="'+i+'" data-gallery-direction="-1"'+(i===0?' disabled':'')+' aria-label="前移截图">↑</button>'
 +'<button type="button" data-gallery-move="'+i+'" data-gallery-direction="1"'+(i===items.length-1?' disabled':'')+' aria-label="后移截图">↓</button>'
 +'<button type="button" data-gallery-remove="'+i+'" class="cms-gallery-delete">移除</button>':'')+'</div></div></article>').join('');
}
function renderGalleryCards(){
 const list=$('#cms-gallery-list');if(!list)return;
 const gallery=galleryValue();list.innerHTML=galleryCards(gallery);
 const count=$('#cms-gallery-count');if(count)count.textContent=gallery.length+' 张';
}
function updateGallery(gallery){
 const input=$('#field-gallery');if(!input)return;
 input.value=JSON.stringify(gallery);renderGalleryCards();markDraftDirty();
}
function syncGalleryLabels(){
 const gallery=galleryValue(),input=$('#field-gallery');if(!input)return;
 for(const row of document.querySelectorAll('[data-gallery-index]')){
  const idx=Number(row.dataset.galleryIndex);
  if(gallery[idx])gallery[idx].label=row.querySelector('[data-gallery-label]')?.value.trim().slice(0,80)||'';
 }
 input.value=JSON.stringify(gallery);markDraftDirty();
}
function addGalleryImages(urls){
 const gallery=galleryValue();let added=0;
 for(const url of urls){
  if(!validSiteShot(url)||gallery.some(x=>x.url===url))continue;
  if(gallery.length>=16){message('最多可以添加 16 张页面截图。',false);break}
  gallery.push({url,label:'页面截图 '+(gallery.length+1)});added++;
 }
 if(added){updateGallery(gallery);message('已添加 '+added+' 张页面截图，草稿会自动保存。')}
 else message('这些图片已添加，或已达到 16 张上限。',false);
 return added;
}
function siteEditorForm(values,editable){
 const disabled=editable?'':' disabled';
 const basic=[
   ['name','网站名称','text',true],
   ['url','网站网址','url',true],
   ['sector','所属行业','text',true],
   ['summary','案例简介','long',true]
 ];
 const extra=[
   ['focus','业务方向','text'],
   ['model','业务模式','text'],
   ['takeaway','值得借鉴的设计','long'],
   ['visual_style','视觉风格','text'],
   ['domain','网站域名','text'],
   ['design_strengths','设计亮点（每行一条）','lines'],
   ['featured','设为精选案例','bool']
 ];
 const raw=String(values.screenshot_url||'');
 const picture=/^\/screenshots\/[a-zA-Z0-9_./-]{1,200}$/.test(raw)&&!raw.includes('..')||
   /^\/api\/media\/[0-9a-f-]{36}$/.test(raw);
 return '<section class="cms-easy-intro"><div><h3>基本信息</h3><p>填写名称、网址、行业和简介，再选一张封面图即可。其他内容均为选填。</p></div></section>'
 +'<div class="cms-easy-layout"><div class="cms-easy-fields">'
 +basic.map(spec=>formField(spec,values,editable)).join('')
 +'<datalist id="cms-site-sector-options"><option value="工业制造"><option value="工业软件"><option value="机器人"><option value="新能源"><option value="医疗科技"><option value="航空航天"></datalist>'
 +'</div><aside class="cms-easy-visual"><strong>案例封面</strong><p>这张图片会用于网站案例展示。</p>'
 +'<div class="cms-easy-shot"><img id="cms-site-image" src="'+(picture?h(raw):'')+'" alt="案例封面预览"'+(picture?'':' hidden')+'>'
 +'<div id="cms-site-image-empty"'+(picture?' hidden':'')+'>还没有设置封面图片</div></div>'
 +'<input id="field-screenshot_url" data-field="screenshot_url" data-type="text" type="hidden" value="'+h(raw)+'">'
 +(editable&&can('media')?'<button type="button" class="cms-easy-upload" data-editor-pick-media="field-screenshot_url">上传或更换图片</button>':'')
 +'<small>支持 JPG、PNG、WebP；完全相同的上传图片会复用媒体记录。</small>'+(editable?'<button type="button" data-capture-evidence>记录封面截图来源</button>':'')+'</aside></div>'
 +'<details class="cms-easy-advanced cms-easy-gallery"><summary>添加更多页面截图 <span>选填 · 默认只展示一张案例封面</span></summary><section class="cms-gallery-editor"><div class="cms-gallery-heading"><div><strong>页面截图 <span id="cms-gallery-count">'+(Array.isArray(values.gallery)?values.gallery.length:0)+' 张</span></strong><p>添加产品页、方案页等图片；可调整顺序、重命名或设为主封面。</p></div>'
 +(editable&&can('media')?'<button type="button" data-gallery-add>＋ 添加截图</button>':'')+'</div>'
 +'<input id="field-gallery" type="hidden" data-field="gallery" data-type="json" value="'+h(JSON.stringify(Array.isArray(values.gallery)?values.gallery:[]))+'">'
 +'<div id="cms-gallery-list" class="cms-gallery-list">'+galleryCards(Array.isArray(values.gallery)?values.gallery.filter(x=>x&&validSiteShot(x.url)).slice(0,16):[])+'</div></section></details>'
 +'<details class="cms-easy-advanced"><summary>更多设置 <span>选填 · 业务信息与设计亮点</span></summary>'
 +'<div class="cms-easy-extra">'+extra.map(spec=>formField(spec,values,editable)).join('')+'</div></details>';
}
// V52.4: Plain-language editors share the same focused layout without modifying CMS payload schemas.
function easyImagePreview(field,values,editable,explanation){
 const url=String(values[field]||''),fallback=field==='cover_image'?state.siteChoices.find(x=>x.id===values.cover_site)?.image:'',display=validSiteShot(url)?url:fallback,valid=validSiteShot(display);
 return '<aside class="cms-easy-visual"><strong>展示图片</strong><p>'+h(explanation)+'</p>'
  +'<div class="cms-easy-shot"><img id="cms-site-image" src="'+(valid?h(display):'')+'" alt="当前图片"'+(valid?'':' hidden')+'>'
  +'<div id="cms-site-image-empty"'+(valid?' hidden':'')+'>暂未添加图片</div></div>'
  +'<input type="hidden" id="field-'+field+'" data-field="'+field+'" data-type="text" value="'+h(url)+'">'
  +(editable&&can('media')?'<button type="button" class="cms-easy-upload" data-editor-pick-media="field-'+field+'">选择或上传图片</button>':'')
  +'<small>从媒体库选择现有图片，或上传 JPG、PNG、WebP。</small>'+(editable&&field==='screenshot_url'?'<button type="button" data-capture-evidence>记录截图来源</button>':'')+'</aside>';
}
function simpleEditorForm(kind,values,editable){
 let title='基本信息',description='',basic=[],extra=[],aside='';
 if(kind==='module'){
   title='基本信息';description='填写模块标题、所属网站和设计说明，右侧可更换截图。';
   basic=[['title','模块标题','text',true],['site_id','所属网站','text',true],
     ['category','模块分类','text',true],['lesson','设计方法','long',true],['summary','模块介绍','long']];
   extra=[['url','原始页面链接','url'],['type','模块类型','text']];
   aside=easyImagePreview('screenshot_url',values,editable,'这张截图会展示在页面模块卡片和详情页中。');
 }else if(kind==='pattern'){
   title='基本信息';description='描述设计要解决的问题、核心方法，以及适合什么场景。';
   basic=[['title','模式名称','text',true],['family','所属类别','text',true],
     ['question','解决什么问题','long',true],['principle','核心设计原则','long',true]];
   extra=[['when','适用场景','long'],['compare','可以比较什么','long'],
     ['modules','关联页面模块','lines']];
   aside='<aside class="cms-easy-visual cms-pattern-preview"><strong>即时预览</strong>'
    +'<div class="cms-pattern-preview-card"><small id="cms-preview-category">'+h(values.family||'设计模式')+'</small>'
    +'<h3 id="cms-preview-title">'+h(values.title||'设计模式名称')+'</h3>'
    +'<p id="cms-preview-description">'+h(values.question||'这里会显示设计问题')+'</p>'
    +'<div id="cms-preview-principle">'+h(values.principle||'这里会显示核心设计原则')+'</div></div>'
    +'<small>预览只在当前浏览器显示，未发布的内容不会公开。</small></aside>';
 }else{
   title='基本信息';description='先填写标题、摘要和分类，再在下方逐章编辑文章正文。';
   basic=[['title','文章标题','text',true],['subtitle','文章摘要','long',true],
     ['category','文章分类','text',true],['author','作者','text',true]];
   extra=[['cover_site','关联网站案例','text'],['published_at','发布日期','text'],
     ['reading_minutes','阅读时长（分钟）','number'],['featured','设为精选文章','bool']];
   aside=easyImagePreview('cover_image',values,editable,'这张封面用于文章列表和详情页展示。');
 }
 return '<section class="cms-easy-intro"><div><h3>'+title+'</h3><p>'+description+'</p></div></section>'
  +'<div class="cms-easy-layout"><div class="cms-easy-fields">'+basic.map(spec=>formField(spec,values,editable)).join('')+'</div>'+aside+'</div>'
  +'<details class="cms-easy-advanced"><summary>更多设置 <span>不常用的内容放在这里</span></summary>'
  +'<div class="cms-easy-extra">'+extra.map(spec=>formField(spec,values,editable)).join('')+'</div></details>';
}
function syncSimplePreview(){
 if(!state.selected)return;
 const kind=state.selected.kind;
 const title=$('.cms-easy-heading h2'),source=$('#field-name')||$('#field-title');
 if(title&&source)title.textContent=source.value.trim()||state.selected.slug;
 if(kind==='pattern'){
  const set=(id,field,fallback)=>{const target=$(id),input=$('#field-'+field);if(target&&input)target.textContent=input.value.trim()||fallback};
  set('#cms-preview-title','title','设计模式名称');
  set('#cms-preview-category','family','设计模式');
  set('#cms-preview-description','question','这里会显示设计问题');
  set('#cms-preview-principle','principle','这里会显示核心设计原则');
 }
}
async function loadSiteChoices(){
 if(state.siteChoices.length)return;
 try{
   const res=await api('/api/source-library');
   state.siteChoices=Array.isArray(res.sites)?res.sites.map(x=>({id:x.id,name:x.name||x.id,image:x.screenshot_url||''})): [];
 }catch(e){console.warn('[CMS] site options unavailable',e)}
}
async function loadModuleChoices(){
 try{
   await loadSiteChoices();
   const res=await api('/api/module-library'),names=new Map(state.siteChoices.map(x=>[x.id,x.name]));
   state.moduleChoices=(Array.isArray(res.modules)?res.modules:[]).filter(x=>typeof x.id==='string'&&x.id&&x.title).map(x=>({id:x.id,title:x.title,site:names.get(x.site_id)||x.site_id||'',category:x.category||''})).sort((a,b)=>a.site.localeCompare(b.site)||a.title.localeCompare(b.title));
 }catch(e){state.moduleChoices=[];console.warn('[CMS] module options unavailable',e)}
}
function filterPatternModuleChoices(query){
 const select=$('#cms-module-choice');if(!select)return;
 const terms=String(query||'').trim().toLocaleLowerCase().split(/\s+/).filter(Boolean),old=select.value;
 const rows=state.moduleChoices.filter(m=>terms.every(t=>[m.id,m.title,m.site,m.category].join(' ').toLocaleLowerCase().includes(t)));
 select.innerHTML='<option value="">'+(rows.length?'选择模块…':'没有匹配模块')+'</option>'+rows.map(m=>'<option value="'+h(m.id)+'">'+h(m.title)+' · '+h(m.site)+(m.category?' · '+h(m.category):'')+'</option>').join('');
 if(rows.some(x=>x.id===old))select.value=old;
}
function syncSiteTitle(){
 if(!state.selected)return;
 syncSimplePreview();
}
function syncSiteImage(){
 if(!state.selected||state.selected.kind==='pattern')return;
 const field=$('#field-screenshot_url')||$('#field-cover_image'),img=$('#cms-site-image'),empty=$('#cms-site-image-empty');
 if(!field||!img||!empty)return;
 const explicit=field.value.trim();
 const value=explicit|| (state.selected.kind==='article'?state.siteChoices.find(x=>x.id===$('#field-cover_site')?.value)?.image||'':'');
 const safe=(/^\/screenshots\/[a-zA-Z0-9_./-]{1,200}$/.test(value)&&!value.includes('..'))||
   /^\/api\/media\/[0-9a-f-]{36}$/.test(value);
 img.hidden=!safe;empty.hidden=Boolean(safe);
 if(safe&&img.getAttribute('src')!==value)img.src=value;
}
// V52.7 · Private render-only preview of the current form. Never uses the public API.
function previewSafeHref(uri){
 try{const u=new URL(String(uri||''));return ['https:','http:'].includes(u.protocol)?u.href:''}catch{return ''}
}
function sitePreviewPhotos(data){
 const chosen=[],seen=new Set();
 const add=(url,label)=>{if(validSiteShot(url)&&!seen.has(url)){chosen.push({url,label});seen.add(url)}};
 add(data.screenshot_url,'案例封面');
 for(const shot of (Array.isArray(data.gallery)?data.gallery:[]).slice(0,16)){
  if(shot&&typeof shot==='object')add(shot.url,String(shot.label||'页面截图').slice(0,80));
 }
 return chosen;
}
function contentPreviewMarkup(kind,data){
 const title=h(data.name||data.title||'未填写名称'),summary=h(data.summary||data.subtitle||data.question||'暂无简介');
 if(kind==='article')return '<div class="cms-private-article">'+previewMarkup(data)+'</div>';
 if(kind==='site'){
  const photos=sitePreviewPhotos(data),cover=photos[0],link=previewSafeHref(data.url);
  const specs=[['企业',data.name],['所属行业',data.sector],['业务方向',data.focus],['网站类型',data.model||'企业网站']].filter(x=>x[1]);
  const tags=[data.visual_style,...(Array.isArray(data.design_strengths)?data.design_strengths:[])].filter(Boolean).slice(0,8);
  return '<div class="cms-public-like"><div class="cms-public-sample-label">网站案例 · 前台视觉示意</div>'
   +'<div class="cms-public-card-sample"><div class="cms-public-card-photo">'
   +(cover?'<img src="'+h(cover.url)+'" alt="'+title+' 网站封面" loading="lazy">':'<span>案例封面尚未上传</span>')
   +'</div><div class="cms-public-card-copy"><small>'+h(data.sector||'未分类')+'</small><h3>'+title+'</h3><p>'+summary+'</p></div></div>'
   +'<div class="cms-public-detail-sample"><div class="cms-public-detail-info"><span class="cms-public-sample-label">WEBSITE RESEARCH / 案例研究</span><h2>'+title+'</h2>'
   +'<p>'+summary+'</p><div class="cms-public-meta"><span>'+h(data.sector||'')+'</span>'
   +(data.model?'<span>'+h(data.model)+'</span>':'')
   +(link?'<a href="'+h(link)+'" target="_blank" rel="noopener noreferrer nofollow">访问官方网站 ↗</a>':'')
   +'</div><dl class="cms-public-specs">'+specs.map(([label,value])=>'<div><dt>'+h(label)+'</dt><dd>'+h(value)+'</dd></div>').join('')+'</dl>'
   +(tags.length?'<div class="cms-public-style-tags"><strong>设计风格</strong><div>'+tags.map(tag=>'<span>'+h(tag)+'</span>').join('')+'</div></div>':'')
   +'</div><div class="cms-public-gallery">'
   +(cover?'<img id="cms-preview-hero" src="'+h(cover.url)+'" alt="'+h(cover.label)+'">':'<div class="cms-public-photo-empty">暂无截图</div>')
   +(photos.length>1?'<div class="cms-public-thumbs" role="group" aria-label="切换案例截图">'+photos.map((photo,i)=>
     '<button type="button" data-preview-photo="'+i+'" data-preview-src="'+h(photo.url)+'" data-preview-alt="'+h(photo.label)+'" aria-pressed="'+(i===0?'true':'false')+'">'
      +'<img src="'+h(photo.url)+'" alt=""><span>'+h(photo.label)+'</span></button>').join('')+'</div>':'')
   +'<p class="cms-public-gallery-note">当前预览主封面与新增截图。前台保留的原有研究截图仍可能补充展示。</p></div>'+(data.takeaway?'<section class="cms-public-takeaway"><h3>设计启示</h3><p>'+h(data.takeaway)+'</p></section>':'')
   +(Array.isArray(data.design_strengths)&&data.design_strengths.length?
     '<section class="cms-public-takeaway"><h3>值得借鉴</h3><ul>'+data.design_strengths.slice(0,12).map(x=>'<li>'+h(x)+'</li>').join('')+'</ul></section>':'')
   +'</div></div>';
 }
 if(kind==='module'){
  const image=validSiteShot(data.screenshot_url)?data.screenshot_url:'';
  return '<div class="cms-public-like"><div class="cms-public-sample-label">页面模块 · 前台视觉示意</div>'
   +'<div class="cms-public-card-sample"><div class="cms-public-card-photo">'
   +(image?'<img src="'+h(image)+'" alt="'+title+' 截图" loading="lazy">':'<span>尚未选择模块截图</span>')
   +'</div><div class="cms-public-card-copy"><small>'+h(data.category||'页面模块')+'</small><h3>'+title+'</h3>'
   +'<p>'+h(data.lesson||data.summary||'尚未填写设计方法')+'</p></div></div>'
   +'<section class="cms-public-takeaway"><h3>模块设计方法</h3><p>'+h(data.lesson||'')+'</p>'
   +(data.summary?'<p>'+h(data.summary)+'</p>':'')+'</section></div>';
 }
 const modules=Array.isArray(data.modules)?data.modules:[];
 return '<div class="cms-public-like"><div class="cms-public-sample-label">设计模式 · 前台视觉示意</div>'
  +'<div class="cms-public-pattern"><span>'+h(data.family||'设计模式')+'</span><h2>'+title+'</h2>'
  +'<h3>设计要解决的问题</h3><p>'+h(data.question||'')+'</p><h3>核心原则</h3><p>'+h(data.principle||'')+'</p>'
  +(data.when?'<h3>适用场景</h3><p>'+h(data.when)+'</p>':'')
  +(modules.length?'<small>关联模块 '+modules.length+' 个</small>':'')+'</div></div>';
}
function refreshContentPreview(){
 const pane=$('[data-editor-pane="preview"]');
 if(!pane||pane.hidden||!state.selected)return;
 const target=$('#cms-private-preview'),error=$('#cms-private-preview-error');
 if(!target||!error)return;
 try{
  const data=takeFields();
  target.innerHTML=contentPreviewMarkup(state.selected.kind,data);
  error.hidden=true;
  const stateLabel=$('#cms-private-preview-state');
  if(stateLabel)stateLabel.textContent=state.dirty?'当前未保存修改 · 仅本页可见':'当前草稿内容 · 仅本页可见';
 }catch(e){target.innerHTML='';error.hidden=false;error.textContent='预览无法生成：'+e.message}
}
function compareValue(field,value){
 if(value===undefined||value===null||value==='')return '<span class="cms-review-blank">未填写</span>';
 if(typeof value==='boolean')return value?'是':'否';
 if(Array.isArray(value)){
  if(!value.length)return '<span class="cms-review-blank">无</span>';
  if(field==='gallery')return h(value.length+' 张截图 · '+value.map(x=>x.label||'未命名').slice(0,5).join('、'));
  if(field==='sections')return h(value.length+' 个章节 · '+value.map(x=>x.title||'未命名').slice(0,5).join('、'));
  return h(value.slice(0,8).map(x=>typeof x==='string'?x:JSON.stringify(x)).join('、')).slice(0,300);
 }
 if(typeof value==='object')return h(JSON.stringify(value).slice(0,300));
 const text=String(value);
 if(['screenshot_url','cover_image'].includes(field)&&validSiteShot(text))
  return '<img class="cms-review-photo" src="'+h(text)+'" alt="截图">';
 if(field==='cover_image'&&/^\/api\/media\/[0-9a-f-]{36}$/.test(text))
  return '<img class="cms-review-photo" src="'+h(text)+'" alt="文章封面">';
 return '<span>'+h(text.slice(0,300))+(text.length>300?'…':'')+'</span>';
}
function inlineReviewComparison(item){
 if(item.status!=='review')return '';
 const before=item.published||null,after=item.payload||{};
 const labels={gallery:'页面截图',crop_px:'图片展示区域',modules:'关联页面模块',sections:'文章章节',design_strengths:'设计亮点',design_knowledge_meta:'研究元数据',...Object.fromEntries((item.research_fields||[]).map(x=>[x.id,x.zh])),...Object.fromEntries((fieldSpecs[item.kind]||[]).map(x=>[x[0],x[1]]))};
 const fields=before?Array.from(new Set([...Object.keys(before),...Object.keys(after)])).filter(k=>
    JSON.stringify(before[k]??null)!==JSON.stringify(after[k]??null)):[];
 if(!before)return '<div class="cms-review-inline"><h4>首次发布</h4><p>这条内容尚未公开，请使用「发布前预览」检查内容、图片和排版。</p></div>';
 if(!fields.length)return '<div class="cms-review-inline"><h4>没有内容差异</h4><p>当前待审核稿与公开版本相同。</p></div>';
 const shown=fields.slice(0,8);
 return '<section class="cms-review-inline"><h4>修改内容对照 <span>共 '+fields.length+' 项</span></h4>'
  +'<div class="cms-review-inline-heading"><strong>当前公开版本</strong><strong>待审核版本</strong></div>'
  +shown.map(field=>'<div class="cms-review-compare-field"><div class="cms-review-compare-label">'+h(labels[field]||field)+'</div>'
   +'<div class="cms-review-compare-cols"><div>'+compareValue(field,before[field])+'</div><div>'+compareValue(field,after[field])+'</div></div></div>').join('')
  +(fields.length>shown.length?'<p>还有 '+(fields.length-shown.length)+' 项修改，请打开下方完整版本对比。</p>':'')
  +'</section>';
}
function nextReviewSlug(currentSlug){
 const pending=state.items.filter(item=>item.status==='review')
  .sort((a,b)=>String(b.updated_at||'').localeCompare(String(a.updated_at||''))||String(a.label||a.slug).localeCompare(String(b.label||b.slug),'zh-CN'));
 if(!pending.length)return null;
 const index=pending.findIndex(item=>item.slug===currentSlug);
 const next=index>=0?pending[(index+1)%pending.length]:pending[0];
 return next?.slug===currentSlug?null:next?.slug||null;
}
function reviewNavigation(item){
 if(mode!=='admin'||!can('review')||item.status!=='review')return '';
 const pending=state.items.filter(x=>x.status==='review').length,next=nextReviewSlug(item.slug);
 return '<nav class="cms-v555-review-nav" aria-label="当前栏目审核导航"><div><strong>审核进度 · '+pending+' 条待处理</strong><span>检查差异，确认后发布或退回</span></div><div>'
  +(next?'<button type="button" data-v555-next-review="'+h(next)+'">下一条待审核</button>':'')
  +'<button type="button" data-v555-review-list>查看待审核列表</button></div></nav>';
}
function reviewBrief(item){
 if(mode!=='admin'||item.status!=='review')return '';
 const original=item.published||null,current=item.payload||{};
 const changed=original?Array.from(new Set([...Object.keys(original),...Object.keys(current)])).filter(k=>
   JSON.stringify(original[k]??null)!==JSON.stringify(current[k]??null)):[];
 const labels={gallery:'页面截图',crop_px:'图片展示区域',modules:'关联页面模块',sections:'文章章节',design_strengths:'设计亮点',design_knowledge_meta:'研究元数据',...Object.fromEntries((item.research_fields||[]).map(x=>[x.id,x.zh])),...Object.fromEntries((fieldSpecs[item.kind]||[]).map(x=>[x[0],x[1]]))};
 return '<div class="cms-review-brief"><div class="cms-review-brief-head"><div><span class="section-eyebrow">REVIEW GATE · v'+item.revision+'</span><h3>审核此内容版本</h3>'
 +'<p>对照公开快照检查字段更改，确认后再正式发布。</p></div><span class="cms-review-state">等待审核</span></div>'
 +(original?'<div class="cms-review-changes"><strong>对比已发布内容 · '+changed.length+' 项字段变化</strong>'
 +(changed.length?'<div class="cms-review-chips">'+changed.slice(0,20).map(k=>'<span>'+h(labels[k]||k)+'</span>').join('')+'</div>':'<p>草稿与当前公开内容一致。</p>')+'</div>'
 :'<div class="cms-review-changes"><strong>首次发布审查</strong><p>没有可对比的公开快照，请重点核对媒体、链接和正文。</p></div>')
 +inlineReviewComparison(item)
 +'<p class="cms-review-helper">退回操作会记录审核原因，已发布内容仍保持公开版本。</p>'
 +'<button type="button" class="cms-review-preview-link" data-editor-tab-link="preview">预览待审核稿</button>'
 +'<button type="button" class="cms-review-diff-btn" data-review-diff>打开逐段版本对比 ↗</button></div>';
}
let activeDiffRequest=0;
async function openReviewDiff(revision=0){
 if(!can('view')||!state.selected)return;
 const requestId=++activeDiffRequest;
 const item=state.selected,dialog=$('#cms-diff-dialog');
 if(!dialog.open)dialog.showModal();
 $('#cms-diff-results').innerHTML='<p class="cms-loading">正在读取版本快照…</p>';
 $('#cms-diff-summary').textContent='读取中…';
 try{
   const result=await api('/api/admin/content/'+item.kind+'/'+item.slug+'/diff?revision='+Number(revision||0));
   if(requestId!==activeDiffRequest||!dialog.open)return;
   const select=$('#cms-diff-baseline');
   select.innerHTML='<option value="0">当前公开版本</option>'
    +(result.revisions||[]).map(row=>'<option value="'+row.revision+'">历史 v'+row.revision+' · '+h(row.action)+'</option>').join('');
   select.value=String(revision||0);
   $('#cms-diff-left-title').textContent=result.baseline_label;
   const rightTitle=$('#cms-diff-right-title');
   if(rightTitle)rightTitle.textContent=({review:'待审核稿',published:'当前已发布稿',archived:'当前归档稿'}[item.status]||'当前草稿')+' · v'+result.current_revision;
   const summary=result.summary||{};
   $('#cms-diff-summary').textContent='变化字段 '+result.changed_fields.length+' 项 · 新增 / 修改 '+(summary.added||0)+' 行 · 移除 / 修改 '+(summary.removed||0)+' 行';
   const changes=result.chunks||[];
   $('#cms-diff-results').innerHTML=changes.length?changes.map(chunk=>{
     const total=Math.max(chunk.before?.length||0,chunk.after?.length||0);
     const rows=Array.from({length:Math.max(total,1)},(_,i)=>
       '<div class="cms-diff-row" data-diff-tag="'+h(chunk.tag)+'">'
        +'<pre>'+h(chunk.before?.[i]||'')+'</pre><pre>'+h(chunk.after?.[i]||'')+'</pre></div>').join('');
     return rows+(chunk.collapsed?'<div class="cms-diff-collapsed">… 已折叠 '+chunk.collapsed+' 行未变化正文</div>':'');
   }).join(''):'<p class="cms-loading">暂无正文差异。</p>';
 }catch(e){if(requestId===activeDiffRequest&&dialog.open)
   $('#cms-diff-results').innerHTML='<div class="cms-error">'+h(e.message)+'</div>'}
}
// One beginner-friendly SEO panel for all content types; empty values use the published fallback.
function seoSettings(v,kind,editable){
 const locked=editable?'':' disabled',heading=v.name||v.title||'内容标题';
 const suffix={site:' · 网站设计研究',module:' · 页面模块研究',pattern:' · 设计模式',article:''}[kind]||'';
 const summary=(kind==='site'?v.summary||v.focus:kind==='module'?v.lesson||v.summary:kind==='pattern'?v.question||v.principle:v.subtitle)||'内容摘要';
 const url=location.host+(kinds[kind]?.url||'/websites/')+(state.selected?.slug||'');
 return '<details class="cms-easy-advanced cms-seo-settings"><summary>SEO 设置 <span>选填 · 不填自动生成</span></summary>'
  +'<div class="cms-seo-fields">'
  +'<label for="field-seo_title">SEO 标题 <small>不填则使用内容标题</small></label>'
  +'<input id="field-seo_title" data-field="seo_title" data-type="text" maxlength="100" placeholder="'+h(heading+suffix)+'" value="'+h(v.seo_title||'')+'"'+locked+'>'
  +'<label for="field-seo_description">SEO 描述 <small>不填则使用内容简介</small></label>'
  +'<textarea id="field-seo_description" data-field="seo_description" data-type="long" maxlength="300" rows="3" placeholder="'+h(summary)+'"'+locked+'>'+h(v.seo_description||'')+'</textarea>'
  +'<label for="field-seo_keywords">主题关键词 <small>逗号分隔 · 不生成 meta keywords</small></label>'
  +'<input id="field-seo_keywords" data-field="seo_keywords" data-type="text" maxlength="240" placeholder="例如：工业网站设计, 企业品牌视觉" value="'+h(v.seo_keywords||'')+'"'+locked+'>'
  +'<label for="field-seo_image">分享封面 <small>仅用于社交分享，不影响正文封面</small></label>'
  +'<div class="cms-seo-image-field"><input id="field-seo_image" data-field="seo_image" data-type="text" type="text" readonly placeholder="自动使用内容封面" value="'+h(v.seo_image||'')+'"'+locked+'>'
  +(editable&&can('media')?'<button type="button" data-editor-pick-media="field-seo_image">选择图片</button>':'')
  +(editable?'<button type="button" data-seo-image-clear>恢复默认</button>':'')+'</div>'
  +'<div class="cms-seo-inline-preview"><span class="cms-seo-inline-eyebrow">Google 搜索展示预览 · 仅供参考</span>'
  +'<small id="cms-seo-preview-url">'+h(url)+'</small><strong id="cms-seo-preview-title">'+h(heading+suffix)+' · B2BVisly</strong>'
  +'<p id="cms-seo-preview-desc">'+h(summary)+'</p><img id="cms-seo-preview-image" loading="lazy" alt="分享图片预览" hidden>'
  +'<p id="cms-seo-inline-status" role="status" aria-live="polite"></p></div>'
  +'<p class="cms-seo-inline-note">Canonical 自动维护。所有修改保存为草稿，审核发布后才会更新公开页面；实际搜索展示由搜索引擎决定。</p>'
  +'</div></details>';
}

// V51.19 · Content SEO preflight (editor unsaved preview, reviewer saved snapshot).
function seoStudio(v){
 return '<section id="cms-seo-panel" class="cms-seo-panel"><div class="cms-seo-head"><div>'
   +'<span class="section-eyebrow">EDITORIAL SEO / PRE-PUBLISH</span><h3>SEO 与发布质量检查</h3>'
   +'<p>检查标题、摘要、内容深度、图片替代文字和来源。检查分数不是搜索排名预测。</p></div>'
   +'<div class="cms-seo-panel-actions"><button type="button" data-open-seo-settings>编辑 SEO 设置</button><button type="button" data-seo-check>运行质量检查 ↗</button></div></div>'
   +'<div class="cms-seo-snippet"><span id="cms-seo-url">b2b-design-atlas-preview.onrender.com/insights/'+h(state.selected?.slug||'')+'</span>'
   +'<strong id="cms-seo-title">'+h(v.seo_title||v.title||'文章标题')+'</strong>'
   +'<p id="cms-seo-desc">'+h(v.seo_description||v.subtitle||'请填写文章摘要')+'</p></div>'
   +'<div id="cms-seo-result" class="cms-seo-result"><p>检查当前草稿，了解可以改善的可访问性与搜索展示问题。</p></div></section>';
}
function refreshSeoSnippet(){
 if(!state.selected||!$('#cms-edit-form'))return;
 const kind=state.selected.kind,heading=($('#field-name')||$('#field-title'))?.value.trim()||'内容标题';
 const description=(kind==='site'?$('#field-summary')?.value||$('#field-focus')?.value:
   kind==='module'?$('#field-lesson')?.value||$('#field-summary')?.value:
   kind==='pattern'?$('#field-question')?.value||$('#field-principle')?.value:
   $('#field-subtitle')?.value)||'内容简介';
 const suffix={site:' · 网站设计研究',module:' · 页面模块研究',pattern:' · 设计模式',article:''}[kind]||'';
 const title=$('#field-seo_title')?.value.trim()||heading+suffix;
 const desc=$('#field-seo_description')?.value.trim()||description;
 const fullTitle=title.startsWith('B2BVisly')?title:title+' · B2BVisly';
 if($('#cms-seo-preview-title'))$('#cms-seo-preview-title').textContent=fullTitle;
 if($('#cms-seo-preview-desc'))$('#cms-seo-preview-desc').textContent=desc;
 const image=$('#field-seo_image')?.value.trim()||
   (kind==='site'||kind==='module'?$('#field-screenshot_url')?.value:
    kind==='article'?$('#field-cover_image')?.value:'');
 const preview=$('#cms-seo-preview-image');
 if(preview){
  preview.hidden=!validSiteShot(image);
  if(!preview.hidden)preview.src=image;else preview.removeAttribute('src');
 }
 const issues=[];
 if(title.length>70)issues.push('标题较长');
 if(desc.length<35)issues.push('描述可以更具体');
 if(desc.length>170)issues.push('描述较长');
 if(!validSiteShot(image))issues.push('没有可用分享图片');
 if($('#cms-seo-inline-status'))$('#cms-seo-inline-status').textContent=
   '标题 '+title.length+' 字 · 描述 '+desc.length+' 字'+(issues.length?' · '+issues.join('、'):' · 基础检查通过');
 if($('#cms-seo-title'))$('#cms-seo-title').textContent=title;
 if($('#cms-seo-desc'))$('#cms-seo-desc').textContent=desc;
}
async function runSeoAudit(){
 if(mode!=='admin'||!state.selected||state.selected.kind!=='article')return;
 const root=$('#cms-seo-result');root.innerHTML='<p>正在计算内容质量…</p>';
 try{
   let data;
   if(can('edit')){
     const payload=takeFields();
     data=await api('/api/admin/seo/check',{method:'POST',
       body:JSON.stringify({slug:state.selected.slug,payload})});
   }else data=await api('/api/admin/seo/article/'+state.selected.slug);
   root.innerHTML='<div class="cms-seo-score"><strong>'+data.score+'<small> / 100</small></strong><span>内容质量提示 · '+data.checks.length+' 项</span></div>'
     +'<div class="cms-seo-checks">'+data.checks.map(item=>
       '<div class="cms-seo-check" data-seo-status="'+h(item.status)+'"><span class="cms-seo-dot"></span>'
       +'<div><strong>'+h(item.label)+'</strong>'+(item.advice?'<p>'+h(item.advice)+'</p>':'')+'</div></div>').join('')+'</div>'
     +'<p class="cms-seo-note">'+h(data.note)+'</p>';
 }catch(err){root.innerHTML='<div class="cms-error">'+h(err.message)+'</div>'}
}
const translationFields={"site":["name","summary","focus","model","takeaway","visual_style","design_strengths","capture_label"],"module":["title","summary","lesson"],"pattern":["title","question","principle","compare","when"],"article":["title","subtitle","author","tags","takeaways","sections"]},translationSEO=["seo_title","seo_description","seo_keywords"];
const translationLabels={name:'网站名称',title:'标题',summary:'简介',focus:'业务方向',model:'商业模式',takeaway:'设计启示',visual_style:'视觉风格',design_strengths:'设计优势（每行一条）',capture_label:'截图说明',lesson:'设计方法',question:'设计问题',principle:'核心原则',compare:'比较视角',when:'适用场景',subtitle:'文章摘要',author:'作者',tags:'关键词（每行一条）',takeaways:'核心观点（每行一条）',seo_title:'SEO 标题',seo_description:'SEO 描述',seo_keywords:'SEO 关键词'};

/* V137: one optional research panel, driven by the server's field dictionary. */
// V139.5–6: preview research extracted from the published resource only.
const resourceAI=new WeakMap();
async function generateResourceResearch(panel,task='research'){
 const item=state.selected;
 if(!item||!can('edit')||(!['site','module'].includes(item.kind)&&task!=='classify'))return;
 const status=$('[data-resource-ai-status]',panel),preview=$('[data-resource-ai-preview]',panel),buttons=$('[data-resource-ai-generate]',panel);
 if(buttons.some(b=>b.disabled))return;
 buttons.forEach(b=>b.disabled=true);preview.hidden=true;resourceAI.delete(panel);status.textContent='正在检查模型配置…';
 try{
   const c=await api('/api/admin/knowledge-ai/status');
   if(!panel.isConnected||state.selected!==item)return;
   if(!c.enabled){status.textContent='AI 服务尚未启用，可继续手动研究。';return}
   if(task==='vision'&&!c.vision_enabled){status.textContent='视觉功能尚未启用；需要支持图片的模型与独立视觉开关。';return}
   const scope=task==='vision'?'已发布且已声明许可的内置截图（请确认拥有向模型供应商传输及处理该图的权利）':'已发布的部分文字';
   if(!confirm('使用 '+c.provider+' / '+c.model+' 分析当前资源的'+scope+'，消耗一次调用额度。不会发送当前草稿。继续？')){status.textContent='已取消';return}
   status.textContent='正在生成研究建议…';
   const language=$('#cms-translation-source')?.value==='zh'?'zh':'en';
   const result=await api('/api/admin/knowledge-ai/'+task,{method:'POST',body:JSON.stringify({kind:item.kind,id:item.slug,language})});
   if(!panel.isConnected||state.selected!==item)return;
   if(task==='classify'){
     const tax=item.research_taxonomy||[],domains=(result.domains||[]).filter(id=>tax.some(t=>t.id===id));
     resourceAI.set(panel,{item,domains,language,task});
     preview.innerHTML='<p>'+h(result.note)+'</p>'+domains.map(id=>'<p>'+h(tax.find(t=>t.id===id)?.zh||id)+'</p>').join('')+(domains.length?'<button type="button" data-resource-ai-apply>添加建议领域（保留已有选择）</button>':'<p>现有文字不足以支持分类建议。</p>');
     preview.insertAdjacentHTML('beforeend',aiFeedbackHtml(result.request_id));
     preview.hidden=false;status.textContent='分类建议已生成，尚未应用。';return
   }
   const fields=item.research_fields||[],suggestions=Object.entries(result.suggestions||{}).filter(([key,value])=>fields.some(f=>f.id===key)&&typeof value==='string'&&value.trim());
   resourceAI.set(panel,{item,suggestions,language,task});
   preview.innerHTML='<p>'+h(result.note)+'</p>'+(result.source?'<p>截图：'+h(result.source.path)+' · '+h(result.source.width)+' × '+h(result.source.height)+'<br>SHA-256: '+h(result.source.sha256)+'</p>':'')+suggestions.map(([key,value])=>'<div class="cms-resource-ai-suggestion"><strong>'+h(fields.find(f=>f.id===key)?.zh||key)+'</strong><p>'+h(value)+'</p></div>').join('')+(suggestions.length?'<button type="button" data-resource-ai-apply>填入空白研究字段</button>':'<p>现有公开文字不足以支持新增研究字段，请补充真实研究资料。</p>');
   preview.insertAdjacentHTML('beforeend',aiFeedbackHtml(result.request_id));
   preview.hidden=false;status.textContent='生成 '+suggestions.length+' 项待核实建议，尚未应用。';
 }catch(e){if(panel.isConnected)status.textContent=e.message}
 finally{buttons.forEach(b=>{if(b.isConnected)b.disabled=false})}
}
function applyResourceResearch(panel){
 const data=resourceAI.get(panel);
 if(!data||state.selected!==data.item||!can('edit'))return;
 if(data.task==='classify'){
   const checks=$('[data-research-domain]',panel).filter(el=>!el.disabled&&!el.checked&&data.domains.includes(el.dataset.researchDomain));
   if(!checks.length){$('[data-resource-ai-status]',panel).textContent='没有需要新增的领域';return}
   if(!confirm('添加 '+checks.length+' 个知识领域并保存草稿？保留已有分类。'))return;
   checks.forEach(el=>el.checked=true);
   resourceAI.delete(panel);$('[data-resource-ai-preview]',panel).hidden=true;
   $('[data-resource-ai-status]',panel).textContent='已添加建议领域，请核实后审核。';markDraftDirty();return
 }
 if(($('#cms-translation-source')?.value==='zh'?'zh':'en')!==data.language){$('[data-resource-ai-status]',panel).textContent='原文语言已变化，请重新生成';return}
 const updates=data.suggestions.map(([key,value])=>[document.getElementById('field-'+key),value]).filter(([el])=>el&&panel.contains(el)&&!el.disabled&&!el.value.trim());
 if(!updates.length){$('[data-resource-ai-status]',panel).textContent='没有可填入的空白字段';return}
 if(!confirm('应用 '+updates.length+' 项待核实建议到空白字段，并按现有 CMS 自动保存草稿？原内容不会覆盖，仍需人工核实和审核。'))return;
 updates.forEach(([el,value])=>el.value=value);
 resourceAI.delete(panel);$('[data-resource-ai-preview]',panel).hidden=true;
 $('[data-resource-ai-status]',panel).textContent='已应用 '+updates.length+' 项建议，请核实后再提交审核。';
 markDraftDirty();
}


/* V140.8: explicit evidence edits, serialized by the existing draft workflow. */
const resourceEvidenceTypes={'official-page':'官网页面',capture:'截图观察',measurement:'实测数据','published-reference':'公开参考资料'};

function openCaptureEvidence(){
 if(!can('edit')||!state.selected)return;
 const shot=$('#field-screenshot_url')?.value;
 if(!validSiteShot(shot)){message('请先选择真实截图，再记录来源。',false);return}
 const panel=$('.cms-research-panel'),section=panel&&$('.cms-resource-evidence',panel);
 if(!section){message('当前资源没有证据编辑区。',false);return}
 panel.open=true;
 $('[data-re-reset]',section)?.click();
 const field=$('[data-re-field]',section),type=$('[data-re-type]',section),url=$('[data-re-url]',section);
 if(!Array.from(field.options).some(x=>x.value==='screenshot_url'))field.add(new Option('截图','screenshot_url'));
 field.value='screenshot_url';type.value='capture';
 // Homepage is a hint for site covers only; module source may be a distinct page.
 url.value=$('#field-url')?.value||'';
 $('[data-re-status]',section).textContent='请核对原始页面 URL，并填写真实采集日期，再应用证据。未自动确认截图来源。';
 section.scrollIntoView({block:'start'});url.focus({preventScroll:true});
}

function resourceEvidencePanel(item,values,editable){
 const meta=values.design_knowledge_meta||{},rows=Array.isArray(meta.evidence)?meta.evidence:[];
 const choices=new Map((fieldSpecs[item.kind]||[]).map(x=>[x[0],x[1]]));
 for(const f of item.research_fields||[])choices.set(f.id,f.zh);
 for(const k of Object.keys(values))if(/^[a-z][a-z0-9_]{0,63}$/.test(k)&&!['id','translations','design_knowledge_meta'].includes(k)&&!choices.has(k))choices.set(k,k);
 for(const e of rows)if(e&&typeof e.field==='string'&&!choices.has(e.field))choices.set(e.field,e.field);
 return '<section class="cms-research-group cms-resource-evidence"><h4>字段证据来源</h4><p class="cms-research-note">记录真实来源和实际观察日期，关联具体字段。仅在点击应用证据后进入草稿自动保存；审核前不会变更公开版本。</p>'
 +'<input type="hidden" data-resource-evidence-value value="'+h(JSON.stringify(rows))+'"><div data-resource-evidence-list>'+resourceEvidenceList(rows,editable)+'</div>'
 +(editable?'<div class="cms-research-grid"><label>关联字段<select data-re-field><option value="">选择字段</option>'+[...choices].map(([key,label])=>'<option value="'+h(key)+'">'+h(label)+'</option>').join('')+'</select></label><label>来源类型<select data-re-type>'+Object.entries(resourceEvidenceTypes).map(([key,label])=>'<option value="'+key+'">'+h(label)+'</option>').join('')+'</select></label><label>观察日期<input type="date" data-re-date></label><label>来源 URL<input type="url" maxlength="2000" data-re-url placeholder="https://…"></label></div><div class="cms-research-ai-actions"><button type="button" data-re-apply>应用证据</button><button type="button" data-re-reset>清空输入</button></div><p data-re-status role="status" aria-live="polite"></p>':'')+'</section>';
}
function resourceEvidenceList(rows,editable){
 return rows.length?rows.map((e,i)=>'<div class="cms-resource-evidence-row"><strong>'+h(e?.field||'未知字段')+' · '+h(resourceEvidenceTypes[e?.type]||e?.type||'未知类型')+'</strong><small>'+h(e?.observed_on||'未记录日期')+'</small><p>'+h(e?.url||'未记录来源')+'</p>'+(editable?'<button type="button" data-re-edit="'+i+'">编辑</button> <button type="button" data-re-remove="'+i+'">移除</button>':'')+'</div>').join(''):'<p class="cms-research-note">暂无字段证据。未记录不等于已验证。</p>';
}
function resourceEvidenceClick(button){
 const panel=button.closest('.cms-resource-evidence');
 if(!panel||!can('edit')||state.busy||!$('[data-re-apply]',panel))return;
 const value=$('[data-resource-evidence-value]',panel),rows=JSON.parse(value.value),status=$('[data-re-status]',panel);
 const field=$('[data-re-field]',panel),type=$('[data-re-type]',panel),date=$('[data-re-date]',panel),url=$('[data-re-url]',panel);
 const reset=()=>{delete panel.dataset.editIndex;field.value='';type.selectedIndex=0;date.value='';url.value='';$('[data-re-apply]',panel).textContent='应用证据'};
 const write=()=>{value.value=JSON.stringify(rows);$('[data-resource-evidence-list]',panel).innerHTML=resourceEvidenceList(rows,true);reset();markDraftDirty();status.textContent='证据已应用到当前草稿，仍须保存并审核。'};
 if(button.matches('[data-re-reset]')){reset();status.textContent='输入已清空，未改变已应用证据。';return}
 if(button.matches('[data-re-edit]')){
   const index=Number(button.dataset.reEdit),e=rows[index];if(!e)return;
   panel.dataset.editIndex=String(index);field.value=e.field;type.value=e.type;date.value=e.observed_on;url.value=e.url;
   $('[data-re-apply]',panel).textContent='应用修改';status.textContent='修改完成后请点击应用。';field.focus();return;
 }
 if(button.matches('[data-re-remove]')){
   const index=Number(button.dataset.reRemove);if(!rows[index]||!confirm('从当前草稿移除这条证据？公开版本仍需审核后才会更新。'))return;
   rows.splice(index,1);write();return;
 }
 if(!button.matches('[data-re-apply]'))return;
 const e={field:field.value,type:type.value,url:url.value.trim(),observed_on:date.value};
 const index=panel.dataset.editIndex===undefined?-1:Number(panel.dataset.editIndex);
 let parsed;try{parsed=new URL(e.url)}catch(_){}
 if(!e.field||!resourceEvidenceTypes[e.type]||!parsed||!/^https?:$/.test(parsed.protocol)||!/^https?:\/\//.test(e.url)||!parsed.hostname||parsed.username||parsed.password||/\s/.test(e.url)||e.url.length>2000||!e.observed_on||e.observed_on>new Date().toISOString().slice(0,10)){status.textContent='请选择字段、真实 HTTP(S) 来源及不晚于今天（UTC）的观察日期。';return}
 let payload;try{payload=takeFields()}catch(err){status.textContent=err.message;return}
 const linked=payload[e.field];
 if(linked==null||(typeof linked==='string'&&!linked.trim())||(Array.isArray(linked)&&!linked.length)||(typeof linked==='object'&&!Object.keys(linked).length)){status.textContent='请先填写所关联的字段。';return}
 if(rows.some((r,i)=>i!==index&&r.field===e.field&&r.type===e.type&&r.url===e.url&&r.observed_on===e.observed_on)){status.textContent='该证据已存在。';return}
 if(index<0){if(rows.length>=24){status.textContent='最多 24 条证据。';return}rows.push(e)}
 else if(rows[index])rows[index]=e;else return;
 write();
}

function researchProgress(panel){
 if(!panel)return;
 const fields=$$('[data-research-field]',panel),filled=fields.filter(el=>el.value.trim()).length;
 const count=$('[data-research-count]',panel);if(count)count.textContent='选填 · '+filled+' / '+fields.length+' 个研究字段';
 const groups=$$('[data-research-group]',panel);
 for(const group of groups){const items=$$('[data-research-field]',group),done=items.filter(el=>el.value.trim()).length;const label=$('[data-research-group-count]',group);if(label)label.textContent=done+' / '+items.length;}
}
function researchPanel(item,values,editable){
 const fields=Array.isArray(item.research_fields)?item.research_fields:[];
 const tax=Array.isArray(item.research_taxonomy)?item.research_taxonomy:[];
 if(!fields.length)return '';
 const locked=editable?'':' disabled',meta=values.design_knowledge_meta||{},legacy=item.legacy_research||{};
 const selected=Array.isArray(meta.domains)?meta.domains:[];
 const groups=[...new Set(fields.map(f=>f.group))];
 const labels={audience:'目标用户',style:'视觉风格',fonts:'字体',colors:'色彩',structure:'页面结构',fit:'适用场景',sources:'来源',checked:'研究日期'};
 const old=Object.entries(legacy).map(([k,v])=>'<div><strong>'+h(labels[k]||k)+'</strong><p>'+h(typeof v==='string'?v:JSON.stringify(v))+'</p></div>').join('');
 const fieldsHtml=groups.map(g=>'<section class="cms-research-group" data-research-group><h4>'+h(g)+' <small data-research-group-count>'+fields.filter(f=>f.group===g&&typeof values[f.id]==='string'&&values[f.id].trim()).length+' / '+fields.filter(f=>f.group===g).length+'</small></h4><div class="cms-research-grid">'+fields.filter(f=>f.group===g).map(f=>'<label>'+h(f.zh)+'<textarea id="field-'+h(f.id)+'" data-research-field="'+h(f.id)+'" maxlength="1800" rows="3" placeholder="未研究可留空"'+locked+'>'+h(values[f.id]||'')+'</textarea></label>').join('')+'</div></section>').join('');
 const opts=(arr,current)=>'<option value="">未记录</option>'+arr.map(([id,label])=>'<option value="'+id+'"'+(current===id?' selected':'')+'>'+h(label)+'</option>').join('');
 const count=fields.filter(f=>typeof values[f.id]==='string'&&values[f.id].trim()).length;
 return '<details class="cms-easy-advanced cms-research-panel"><summary>专业研究 <span data-research-count>选填 · '+count+' / '+fields.length+' 个研究字段</span></summary>'
  +'<p class="cms-research-note">先研究真实页面，再写具体观察与可复用启示，最后记录来源和日期。无需填满所有字段；未研究留空，不重复简介或旧档案。内容经审核发布后公开。</p>'
  +(old?'<details class="cms-research-legacy"><summary>已有深度研究档案（只读参考）</summary><div class="cms-research-legacy-grid">'+old+'</div><p>保留原始研究，不自动复制或覆盖。</p></details>':'')
  +(editable?'<details class="cms-research-ai"><summary>AI 辅助研究 <small>仅分析已发布资料</small></summary><p class="cms-research-note">按任务选择文字、截图或知识领域推荐。截图需核实授权；不访问实时官网，不自动生成证据，不覆盖已有内容。</p><div class="cms-research-ai-actions">'+(['site','module'].includes(item.kind)?'<button type="button" data-resource-ai-generate="research">文字研究</button><button type="button" data-resource-ai-generate="vision">截图视觉分析</button>':'')+'<button type="button" data-resource-ai-generate="classify">知识领域推荐</button></div><p data-resource-ai-status role="status" aria-live="polite"></p><div data-resource-ai-preview hidden></div></details>':'')
  +'<div class="cms-research-meta"><label>研究成熟度<select id="cms-research-level"'+locked+'>'+opts([['basic','基础收录'],['structured','结构化研究'],['deep','深度研究']],meta.research_level)+'</select></label>'
  +'<label>授权声明<select id="cms-research-rights"'+locked+'>'+opts([['unknown','未知'],['restricted','受限制'],['permitted','已声明许可']],meta.rights)+'</select></label></div>'
  +'<div class="cms-research-domains"><strong>知识领域</strong><div>'+tax.map(t=>'<label><input type="checkbox" id="research-domain-'+h(t.id)+'" data-research-domain="'+h(t.id)+'"'+(selected.includes(t.id)?' checked':'')+locked+'> '+h(t.zh)+'</label>').join('')+'</div></div>'
  +'<p class="cms-research-note">研究成熟度与审核状态独立；授权声明不是法律授权证明。</p>'+fieldsHtml+resourceEvidencePanel(item,values,editable)+(can('view')?'<button type="button" data-resource-knowledge>查看此资源关联的设计知识</button>':'')+'</details>';
}
function applyResearchFields(base){
 const panel=$('.cms-research-panel');
 if(!panel)return;
 $$('[data-research-field]',panel).forEach(el=>{const key=el.dataset.researchField,value=el.value.trim();if(value)base[key]=value;else delete base[key]});
 const level=$('#cms-research-level',panel).value,rights=$('#cms-research-rights',panel).value;
 const domains=$$('[data-research-domain]:checked',panel).map(el=>el.dataset.researchDomain);
 const evidence=JSON.parse($('[data-resource-evidence-value]',panel)?.value||'[]');
 if(Object.prototype.hasOwnProperty.call(base,'design_knowledge_meta')||level||rights||domains.length||evidence.length){
   const meta={...(base.design_knowledge_meta||{}),schema_version:'1.0.0'};
   if(level)meta.research_level=level;else delete meta.research_level;
   if(rights)meta.rights=rights;else delete meta.rights;
   if(domains.length)meta.domains=domains;else delete meta.domains;
   if(evidence.length||Object.prototype.hasOwnProperty.call(meta,'evidence'))meta.evidence=evidence;
   base.design_knowledge_meta=meta;
 }
}


/* V139.9: one published field per explicit model call, never overwrite an existing translation. */
const translationAI=new WeakMap();
function translationControl(panel,key){return $$('[data-translation-key]',panel).find(el=>el.dataset.translationKey===key)}
function matchingTranslationSource(panel,result){
 try{
   const source=$('#cms-translation-source')?.value,current=takeFields()[result.field];
   return source===result.source_locale&&JSON.stringify(current)===JSON.stringify(result.source);
 }catch(_){return false}
}
async function generateTranslation(panel){
 const item=state.selected,button=$('[data-translation-ai-generate]',panel),status=$('[data-translation-ai-status]',panel),preview=$('[data-translation-ai-preview]',panel);
 const field=$('[data-translation-ai-field]',panel).value,control=translationControl(panel,field);
 if(!item||!can('edit')||!control||button.disabled)return;
 if(control.value.trim()){status.textContent='该字段已有译文，不会覆盖。请选择空白字段。';return}
 button.disabled=true;preview.hidden=true;translationAI.delete(panel);status.textContent='正在检查模型配置…';
 try{
   const c=await api('/api/admin/knowledge-ai/status');
   if(!panel.isConnected||state.selected!==item)return;
   if(!c.enabled){status.textContent='模型尚未启用，可继续手动翻译。';return}
   if(!confirm('使用 '+c.provider+' / '+c.model+' 翻译所选字段的已发布原文，消耗一次 AI 请求额度。不会发送当前草稿。继续？')){status.textContent='已取消';return}
   const source=$('#cms-translation-source')?.value,language=source==='zh'?'en':'zh';
   status.textContent='正在翻译…';
   const result=await api('/api/admin/knowledge-ai/translate',{method:'POST',body:JSON.stringify({kind:item.kind,id:item.slug,field,language})});
   if(!panel.isConnected||state.selected!==item)return;
   const matched=matchingTranslationSource(panel,result);
   const format=v=>Array.isArray(v)?v.join('\n'):v;
   translationAI.set(panel,{item,result});
   preview.innerHTML='<p>'+h(result.note)+'</p><div class="cms-translation-ai-compare"><div><strong>已发布原文</strong><p>'+h(format(result.source))+'</p></div><div><strong>AI 译文建议</strong><p>'+h(format(result.translation))+'</p></div></div>'+(matched?'<button type="button" data-translation-ai-apply>填入空白译文</button>':'<p>当前编辑原文与已发布版本不同，请先核实或手动翻译；不能应用旧原文的译文。</p>');
   preview.insertAdjacentHTML('beforeend',aiFeedbackHtml(result.request_id));
   preview.hidden=false;status.textContent='译文已生成，尚未保存。';
 }catch(e){if(panel.isConnected)status.textContent=e.message}
 finally{if(button.isConnected)button.disabled=false}
}
function applyTranslation(panel){
 const data=translationAI.get(panel);
 if(!data||state.selected!==data.item||!can('edit'))return;
 const {result}=data,control=translationControl(panel,result.field),status=$('[data-translation-ai-status]',panel);
 if(!control||control.disabled||control.value.trim()||!matchingTranslationSource(panel,result)){status.textContent='原文或译文已变化，不能覆盖，请重新检查。';return}
 if(!confirm('将已核对的译文填入空白字段并保存草稿？仍需人工审核。'))return;
 control.value=Array.isArray(result.translation)?result.translation.join('\n'):result.translation;
 translationAI.delete(panel);$('[data-translation-ai-preview]',panel).hidden=true;status.textContent='已填入译文，请审核后发布。';
 markDraftDirty();
}

function translationPanel(kind,values,editable){
 const optional=(state.selected?.research_fields||[]).filter(f=>values[f.id]||values.translations?.en?.[f.id]||values.translations?.zh?.[f.id]);
 const fields=[...translationFields[kind],...optional.map(f=>f.id)],source=['en','zh'].includes(values.source_locale)?values.source_locale:/[\u3400-\u9fff]/.test(JSON.stringify(fields.map(k=>values[k]||'')))?'zh':'en',other=source==='en'?'zh':'en',alt=values.translations?.[other]||{},locked=editable?'':' disabled';
 const controls=[...fields.filter(k=>k!=='sections'),...translationSEO].map(key=>{
  const list=['tags','takeaways','design_strengths'].includes(key),value=alt[key],original=values[key],valueText=list?(Array.isArray(value)?value.join('\n'):''):value||'',originalText=Array.isArray(original)?original.join(' · '):original||'';
  return '<label class="cms-translation-field"><span>'+h(translationLabels[key]||optional.find(f=>f.id===key)?.zh||key)+'</span><small lang="'+(source==='zh'?'zh-CN':'en')+'">'+h(originalText||'—')+'</small><textarea rows="'+(list?3:2)+'" data-translation-key="'+h(key)+'" data-translation-list="'+String(list)+'" lang="'+(other==='zh'?'zh-CN':'en')+'" placeholder="填写译文"'+locked+'>'+h(valueText)+'</textarea></label>';
 }).join('');
 return '<details class="cms-translations"><summary>EN / 中文 · 双语内容 <small>原文 '+source.toUpperCase()+' → '+other.toUpperCase()+'</small></summary><p>只翻译文字，图片、URL、分类关系和收藏仍共用。翻译随草稿保存并审核；完整译文才会替换原文。</p><input type="hidden" id="cms-translation-source" value="'+source+'">'+(editable?'<div class="cms-translation-ai"><strong>AI 辅助翻译</strong><p>一次选择一个已发布文字字段，只填空白译文；原文已修改时不允许应用。</p><label>选择字段<select data-translation-ai-field>'+[...fields.filter(k=>k!=='sections'),...translationSEO].map(key=>'<option value="'+h(key)+'">'+h(translationLabels[key]||optional.find(f=>f.id===key)?.zh||key)+'</option>').join('')+'</select></label><button type="button" data-translation-ai-generate>生成译文建议</button><p data-translation-ai-status role="status" aria-live="polite"></p><div data-translation-ai-preview hidden></div></div>':'')+'<div class="cms-translation-grid">'+controls+'</div>'+(kind==='article'?'<p>正文双语块编辑将在后续开放；当前先维护标题、摘要、关键词及 SEO。已有完整正文译文保持不变。</p>':'')+'</details>';
}
function renderForm(item){
 const isPreview=mode==='preview',values=item.payload||{},editable=can('edit');
 const specs=fieldSpecs[item.kind];
 const s=item.status;
 // Editing actions live here; review, preview and history stay in the tab strip.
 // Avoid duplicate stage-navigation buttons above the same tabs, especially on mobile.
 const quickActions=editable?'<div class="cms-edit-quick-actions"><button type="button" data-editor-save>保存草稿</button>'
   +'<button type="button" data-editor-submit '+(s==='draft'?'':s==='source'?'disabled title="先保存草稿，才能提交审核"':'hidden disabled')+'>提交审核</button>'
   +'</div>':'';
 const topbar='<div class="cms-edit-topbar"><button type="button" class="cms-edit-back" data-close-editor>← 返回列表</button><span class="cms-edit-context">'+h(kinds[item.kind].title)+' / '+h(item.slug)+'</span>'+quickActions+'</div>';
 const content='<div class="cms-editor-title"><div><div class="section-eyebrow">EDIT / '+kinds[item.kind].label.toUpperCase()+'</div><h2>'+h(values.name||values.title||item.slug)+'</h2><p>URL 标识：'+h(item.slug)+' · '+h(item.source==='cms'?'CMS 内容记录':'原始内容资料')+'</p></div>'
  +'<a target="_blank" rel="noopener" href="'+h(kinds[item.kind].url+item.slug)+'">'+icon('arrow-up-right')+' 查看前台</a></div>';
 const statusHint={source:'填写内容并保存草稿，审核通过后才会更新前台。',draft:'草稿不会自动公开，确认内容后可以提交审核。',review:'这份内容正在等待审核；修改后保存会生成新草稿。',published:'当前版本已发布；修改内容会生成新的待审草稿。',archived:'内容已归档，需要重新走审核流程才能公开。'}[s]||'查看和管理当前内容。';
 // A new draft may have no public page. Do not offer a misleading broken link.
 const hasPublicPage=s==='source'||s==='public'||s==='published'||(s!=='archived'&&Boolean(item.published));
 const publicLink=hasPublicPage?'<a class="cms-easy-public-link" target="_blank" rel="noopener" href="'+h(kinds[item.kind].url+item.slug)+'">查看前台 ↗</a>':'';
 const siteHeader='<div class="cms-easy-header"><div class="cms-easy-heading"><span class="cms-easy-kicker">'+h(kinds[item.kind].title)+'</span><h2>'+h(values.name||values.title||item.slug)+'</h2><p>'+h(statusHint)+'</p></div>'
  +'<div class="cms-easy-header-side">'+stateClasses(s)+publicLink+'</div></div>';
 const statuses=['draft','review','published'];
 const index=s==='source'||s==='public'?-1:statuses.indexOf(s);
 const steps='<div class="cms-steps">'+['内容准备','保存草稿','提交审核','正式发布'].map((title,i)=>'<span class="cms-step '+(i===index+1?'current':i<index+1?'passed':'')+'"><span>'+String(i+1).padStart(2,'0')+'</span>'+title+'</span>'+(i<3?'<span class="cms-step-line"></span>':'')).join('')+'</div>';
 const meta='<div class="cms-editor-meta">'+stateClasses(s)+'<span>修订版本 <strong>v'+item.revision+'</strong></span><span>内容来源：'+h(item.source==='cms'?'PostgreSQL CMS':'项目内容文件')+'</span>'+(item.published_at?'<span>发布时间：'+h(item.published_at.slice(0,16))+'</span>':'')+'</div>';
 const mediaHint=item.kind==='site'?'':mode==='admin'&&can('media')?'<div class="cms-editor-media-hint"><span>需要上传或更换图片？</span><button type="button" data-editor-open-media>打开媒体库 / 上传图片</button></div>':'';
 const auditHint=seoTargetMatches(item.kind,item.slug)
   ?{issues:seoAuditTarget.issues}
   :(seoAuditData?.kind===item.kind?seoAuditData.items?.find(x=>x.slug===item.slug):null);
 const auditNote=auditHint?'<aside class="cms-audit-editor-note"><strong>公开版本的巡检建议</strong><p>这里显示的是上次扫描公开页面时发现的问题；如已有更新草稿，请核对后再修改。</p><ul>'
  +auditHint.issues.map(x=>'<li>'+h(x.label)+'：'+h(x.advice)+'</li>').join('')+'</ul></aside>':'';
 const auditProgress=seoTargetMatches(item.kind,item.slug)
  ?'<p class="cms-audit-fix-status" role="status">'
   +h({editing:'请修改并保存草稿，正式发布后才可复查。',
       draft:'草稿已保存，公开版本尚未更改。',
       review:'已提交审核，公开版本尚未更改。',
       published:'正式发布已完成，请点击 SEO 复查核验结果。',
       rejected:'审核已退回，请修改并重新提交。'}[seoAuditTarget.stage]||'公开内容尚未核验。')+'</p>'
  :'';
 const form='<div class="cms-editor-content"><form id="cms-edit-form" class="cms-form">'
  +(item.kind==='site'?siteEditorForm(values,editable):simpleEditorForm(item.kind,values,editable))
  +researchPanel(item,values,editable)
  +seoSettings(values,item.kind,editable)
  +translationPanel(item.kind,values,editable)
  +(item.kind==='article'?articleStudio(values,editable):'')
  +(editable?'<div class="cms-easy-save-note"><span class="cms-autosave-led" aria-hidden="true"></span><span id="cms-autosave-status" role="status" aria-live="polite">修改后自动保存草稿</span><button type="button" data-autosave-retry hidden>重试保存</button><button type="button" data-autosave-copy hidden>复制未保存内容</button></div>':'')
  +'</form></div>';
 const schedule=item.schedule||null;
 const isPending=schedule?.status==='pending';
 const reviewActions=can('review')?
   '<section class="cms-v514-review-actions"><div class="cms-v514-review-heading"><div><span class="section-eyebrow">APPROVAL / RELEASE</span><h3>审核与发布控制</h3><p>只有审核员与最高管理员可批准、退回和安排发布。</p></div></div>'
   +(s==='review'?'<div class="cms-v514-review-buttons">'
    +'<button type="button" class="primary" data-transition="publish" '+(isPending?'disabled title="请先取消现有排期"':'')+'>审核并立即发布</button>'
    +'<button type="button" data-schedule-open class="cms-v556-review-calendar">预约发布</button>'
    +'<button type="button" data-transition="reject" class="cms-review-reject">退回修改</button></div>'
    +'<label class="cms-v514-reason">审核意见（退回时必填）<textarea id="cms-review-reason" maxlength="400" rows="3" placeholder="说明需要修改的内容、引用或设计问题"></textarea></label>'
    +'<details class="cms-review-schedule"'+(isPending?' open':'')+'><summary>预约发布时间 <span>可选 · 不立即发布</span></summary><div class="cms-v514-release-box"><label>预约发布时间（当前设备本地时间）<input id="cms-schedule-local" type="datetime-local" aria-label="选择计划发布时间"></label>'
    +'<button type="button" data-schedule-save>保存发布排期</button>'
    +(isPending?'<button type="button" data-schedule-cancel>取消排期</button>':'')
    +'</div>'
    +(isPending?'<p class="cms-v514-schedule-state">已预约 · '+h(formatScheduleTime(schedule.publish_at))+' · v'+schedule.revision+'</p>':'')
    +(isPending?'<button type="button" class="cms-v556-calendar-jump" data-schedule-calendar>在运营日历中查看</button>':'')
    +(schedule?.status==='failed'||schedule?.status==='stale'?'<p class="cms-v514-schedule-error">'+h(schedule.error||'原排期已失效')+'</p>':'')
    +'<small>仅针对已审核的当前版本。免费开发环境采用下一次目录访问触发到期发布。</small></details>'
    :s==='published'?'<div class="cms-v514-review-buttons"><button type="button" class="warn" data-transition="archive">归档下线</button></div>'
    :'<p>当前内容状态为 '+h(statusText[s]||s)+'，无法直接执行发布审核。</p>')
   +'</section>':'';
const history=item.history||[];
 const latestRejection=s==='draft'?history.find(v=>v.action==='reject'&&typeof v.reason==='string'&&v.reason.trim()):null;
 const rejectionNote=latestRejection?
   '<aside class="cms-v546-rejection-note" role="note"><div><strong>审核已退回 · 需要修改</strong><p>'+h(latestRejection.reason)+'</p><small>按意见修改后保存草稿，再重新提交审核。公开版本不会因此改变。</small></div><button type="button" data-editor-tab-link="history">查看审核记录</button></aside>':'';
 const historyActions={create:'创建草稿',save:'保存草稿',submit:'提交审核',publish:'正式发布',archive:'归档下线',restore:'从历史恢复',reject:'审核退回'};
 const timeline=isPreview?'':('<section class="cms-timeline"><div class="cms-history-heading"><div><h3>版本记录</h3><p>查看过去的修改，或把旧版本复制为新草稿。恢复不会改变正在公开的内容。</p></div><span>共 '+history.length+' 条记录</span></div>'
 +(history.length?history.slice(0,15).map(v=>{
   const current=v.revision===item.revision;
   return '<div class="cms-timeline-row'+(current?' is-current':'')+'" data-history-revision="'+h(v.revision)+'">'
    +'<span class="cms-timeline-dot" aria-hidden="true"></span>'
    +'<div class="cms-timeline-content"><b>v'+h(v.revision)+' · '+h(historyActions[v.action]||v.action)+'</b>'
    +'<span>'+h(v.created_at?.replace('T',' ').slice(0,19)||'')+'</span>'
    +(v.reason?'<em class="cms-review-reason">退回意见：'+h(v.reason)+'</em>':'')+'</div>'
    +'<div class="cms-history-row-actions">'
    +(current?'<span class="cms-history-current">当前版本</span>'
      :'<button type="button" data-review-diff="'+h(v.revision)+'">对比当前</button>'
        +(editable?'<button type="button" class="cms-history-restore" data-restore="'+h(v.revision)+'">恢复为新草稿</button>':''))
    +'</div></div>';
 }).join(''):'<p class="cms-history-empty">这条内容还没有历史记录，首次保存后会自动开始记录。</p>')
 +(history.length>15?'<p class="cms-history-footnote">此处仅显示最近 15 条记录。</p>':'')
 +'</section>');
 const root=$('#cms-editor-body');
 const tabs='<div class="atlas-v521-editor-tabs" role="tablist" aria-label="内容工作台">'
  +'<button type="button" data-editor-tab="content" role="tab">编辑</button>'
  +'<button type="button" data-editor-tab="preview" role="tab">预览</button>'
  +(item.kind==='article'?'<button type="button" data-editor-tab="seo" role="tab">SEO · 选填</button>':'')
  +'<button type="button" data-editor-tab="review" role="tab">审核'+(s==='review'?' · 待处理':'')+'</button>'
  +'<button type="button" data-editor-tab="history" role="tab">历史</button></div>';
 const seoPanel=item.kind==='article'?seoStudio(values):'';
 root.classList.toggle('cms-easy-mode',true);
 root.innerHTML=topbar+siteHeader+rejectionNote+tabs
  +'<div id="cms-transition-feedback" class="cms-transition-feedback" role="status" aria-live="polite" hidden></div>'
  +'<div data-editor-pane="content">'+auditNote+auditProgress+form+'</div>'
  +'<div class="cms-private-preview-pane" data-editor-pane="preview" hidden><div class="cms-preview-heading"><div><h3>发布前预览</h3><p>模拟前台视觉效果，显示当前草稿和未保存修改；预览本身不会发布内容。</p></div><span id="cms-private-preview-state">仅当前浏览器可见</span></div><p id="cms-private-preview-error" role="alert" hidden></p><div id="cms-private-preview"></div></div>'
  +(item.kind==='article'?'<div data-editor-pane="seo" hidden>'+seoPanel+'</div>':'')
  +'<div data-editor-pane="review" hidden>'+reviewNavigation(item)+reviewBrief(item)+reviewActions
  +(can('review')?'':s==='review'?'<p class="atlas-v521-readonly-tip">已提交审核，审核员处理后会在这里更新状态。</p>':'')+'</div>'
  +'<div data-editor-pane="history" hidden>'+timeline+'</div>';
 root.hidden=false;
 setStudioMode(true);
 refreshSeoSnippet();
 if(item.kind==='article')refreshArticleHealth();
 setEditorTab(state.editorTab||'content');
 syncScheduleEditor(item);
 $('#cms-empty').hidden=true;
 state.dirty=false;autosavePaused=false;
}
async function selectItem(slug,push=false,afterWrite=false){
 // The form stays locked during a successful review/restore, but its own reload is safe.
 if(state.busy&&!afterWrite){message('草稿正在保存，请完成后打开其他内容。',false);return false}
 const item=state.items.find(x=>x.slug===slug);if(!item)return false;
 if(state.dirty&&!confirm('当前修改还未保存。确定放弃这些更改吗？'))return false;
 if(state.dirty)clearRecovery();
 if(!state.selected)contentListScrollY=window.scrollY;
 clearTimeout(autosaveTimer);editGeneration++;autosavePaused=false;state.dirty=false;
 $('#cms-editor-body').hidden=true;$('#cms-empty').hidden=false;$('#cms-empty').innerHTML='<div class="cms-loading">正在读取 '+h(item.label)+'…</div>';
 try{
   const result=mode==='admin'?await api('/api/admin/content/'+state.kind+'/'+slug):
    {kind:state.kind,slug,source:'repository',status:'public',revision:0,payload:state.records[slug],history:[]};
   state.selected=result;
   clearListFailure();
   resetArticleStructureHistory();
   if(['module','article'].includes(result.kind))await loadSiteChoices();
   if(result.kind==='pattern')await loadModuleChoices();
   state.editorTab=result.status==='review'&&can('review')?'review':'content';
   renderForm(result);drawItems();if(push)history.pushState({},'',editorUrl(slug));
   window.scrollTo({top:0,behavior:'instant'});
   const heading=$('#cms-editor-body .cms-easy-heading h2');if(heading){heading.setAttribute('tabindex','-1');heading.focus({preventScroll:true})}
   await offerDraftRecovery(result);
   return true;
 }catch(e){
  state.selected=null;setStudioMode(false);drawItems();
  renderListFailure(e,slug);
  message('无法打开内容：'+e.message,false);
  return false;
 }
}
// One serializer for save, undo/redo and live image SEO inspection.
function readArticleSections(){
 return Array.from(document.querySelectorAll('[data-v51-section]')).map(section=>{
     const title=section.querySelector('[data-v51-title]').value.trim();
     const mode=section.querySelector('[data-blocks-mode]');
     if(mode&&!mode.hidden){
       const blocks=Array.from(section.querySelectorAll('[data-cms-block]')).map(el=>{
         const type=el.dataset.blockType,value=el.querySelector('[data-block-text]')?.value||'';
         if(type==='list')return {type,items:value.split('\n').map(x=>x.trim()).filter(Boolean)};
         if(type==='table')return {type,rows:value.split('\n').map(line=>line.split('\t').map(x=>x.trim())).filter(row=>row.some(Boolean))};
         if(type==='image')return {type,src:el.querySelector('[data-block-image]')?.value||'',
           alt:el.querySelector('[data-block-alt]')?.value.trim()||'',caption:el.querySelector('[data-block-caption]')?.value.trim()||''};
         if(type==='link')return {type,text:value.trim(),url:el.querySelector('[data-block-url]')?.value.trim()||''};
         return {type,text:value.trim()};
       });
       return {title,blocks};
     }
     return {title,
       paragraphs:section.querySelector('[data-v51-paragraphs]').value.split(/\n\s*\n/).map(x=>x.trim()).filter(Boolean),
       bullets:section.querySelector('[data-v51-bullets]').value.split('\n').map(x=>x.trim()).filter(Boolean),
       callout:section.querySelector('[data-v51-callout]').value.trim(),
       image:section.querySelector('[data-v513-image]').value.trim(),
       image_caption:section.querySelector('[data-v513-caption]').value.trim()
     };
   })
}
function takeFields(){
 const base=JSON.parse(JSON.stringify(state.selected.payload)),controls=$$('#cms-edit-form [data-field]');
 for(const el of controls){
   const name=el.dataset.field,type=el.dataset.type,value=el.value;
   if(type==='json'){
     try{base[name]=JSON.parse(value)}catch{throw Error('「'+name+'」需要填写有效 JSON。')}
   }else if(type==='lines')base[name]=value.split('\n').map(x=>x.trim()).filter(Boolean);
   else if(type==='bool')base[name]=value==='true';
   else if(type==='number')base[name]=value===''?null:Number(value);
   else base[name]=value.trim();
 }
 applyResearchFields(base);
 const source=$('#cms-translation-source')?.value;
 if(source){
   base.source_locale=source;
   const other=source==='en'?'zh':'en',all={...(base.translations||{})},alt={...(all[other]||{})};
   document.querySelectorAll('#cms-edit-form [data-translation-key]').forEach(el=>{
     const key=el.dataset.translationKey,value=el.value.trim();
     if(value)alt[key]=el.dataset.translationList==='true'?value.split('\n').map(x=>x.trim()).filter(Boolean):value;
     else delete alt[key];
   });
   if(Object.keys(alt).length)all[other]=alt;else delete all[other];
   if(Object.keys(all).length)base.translations=all;else delete base.translations;
 }
 if(state.selected.kind==='article'){
   base.tags=linesFrom('#v51-tags');
   base.takeaways=linesFrom('#v51-takeaways');
   base.sections=readArticleSections();
   if(!base.sections.length)throw Error('请至少保留一个文章章节。');
 }
 return base;
}
async function saveDraft(event){
 event.preventDefault();
 if(state.selected?.status==='source'&&!state.dirty)state.dirty=true;
 if(autosavePaused){message('版本冲突时不可覆盖远端草稿，请先复制内容并刷新。',false);return}
 await persistDraft(false);
}
// V52.8 · Persistent, actionable review feedback. No auto-retry of release writes.
function clearTransitionFeedback(){
 const panel=$('#cms-transition-feedback');if(panel){panel.hidden=true;panel.innerHTML=''}
}
function transitionErrorInfo(error,action,applied=false){
 if(applied)return {title:'操作已提交，但页面刷新失败',detail:'请重新读取服务器状态后再继续，避免重复发布。'};
 if(error.status===409)return {title:'内容版本已经变化',detail:'其他窗口或编辑人员可能修改了这条内容。重新加载最新版本后再决定是否操作。'};
 if(error.status===401)return {title:'登录已失效',detail:'请重新登录。原来的公开版本未因本次请求发生变化。'};
 if(error.status===403)return {title:'没有执行权限',detail:'请使用具备审核权限的账号，或联系最高管理员。'};
 if(error.status===422)return action==='reject'?{title:'退回意见还不够明确',detail:'请在审核页面写明需要修改的地方，至少 4 个字符。'}:{title:action==='publish'?'暂时无法发布':'内容校验未通过',detail:'请根据下方错误检查图片、分类、正文及关联内容，修改后再提交。'};
 return {title:'操作未确认成功',detail:'请检查网络并重新读取内容状态，避免重复执行操作。'};
}
function showTransitionFeedback(error,action,applied=false){
 const panel=$('#cms-transition-feedback');if(!panel)return;
 const info=transitionErrorInfo(error,action,applied);
 const needsReason=error.status===422&&action==='reject'&&!applied;
 panel.dataset.state='error';
 panel.setAttribute('role','alert');
 panel.setAttribute('aria-live','assertive');
 panel.hidden=false;
 panel.innerHTML='<div><strong>'+h(info.title)+'</strong><p>'+h(error.message||'服务器没有返回详细原因')+'</p><small>'+h(info.detail)+'</small></div>'
  +(needsReason?'':'<button type="button" data-review-reload>重新读取服务器状态</button>');
 panel.scrollIntoView({block:'nearest',behavior:'smooth'});
 if(needsReason){
   const input=$('#cms-review-reason');
   if(input){
     input.setAttribute('aria-invalid','true');
     input.setAttribute('aria-describedby','cms-transition-feedback');
     input.focus({preventScroll:true});
     input.scrollIntoView({block:'nearest'});
     input.addEventListener('input',()=>{
       input.removeAttribute('aria-invalid');
       input.removeAttribute('aria-describedby');
       clearTransitionFeedback();
     },{once:true});
   }
 }
}
function showTransitionSuccess(action,item){
 const panel=$('#cms-transition-feedback');if(!panel||!item)return;
 const next=can('review')&&['publish','reject'].includes(action)?nextReviewSlug(item.slug):null;
 const summaries={
   submit:['已提交审核','草稿进入待审核状态。审核员确认后才会更新前台。','review','查看审核状态'],
   reject:['已退回修改','审核意见已记录。编辑员可在基本信息上方查看原因，修改后重新提交。','content','查看修改意见'],
   publish:['审核通过，已正式发布','当前审核版本已进入公开目录。后续修改仍需重新审核。','history','查看发布记录'],
   archive:['内容已归档','内容已从公开目录撤下；历史记录和草稿仍可查看。','history','查看历史记录']
 };
 const info=summaries[action];if(!info)return;
 panel.hidden=false;
 panel.dataset.state='success';
 panel.setAttribute('role','status');
 panel.setAttribute('aria-live','polite');
 panel.innerHTML='<div><strong>'+h(info[0])+'</strong><p>'+h(info[1])+'</p></div>'
  +'<div class="cms-v546-result-actions"><button type="button" data-editor-tab-link="'+h(info[2])+'">'+h(info[3])+'</button>'
  +(action==='publish'?'<a target="_blank" rel="noopener" href="'+h(kinds[item.kind].url+item.slug)+'">查看前台 ↗</a>':'')
  +(action==='publish'&&seoTargetMatches(item.kind,item.slug)
   ?'<button type="button" data-seo-audit-verify>复查已发布 SEO</button>':'')
  +(next?'<button type="button" data-v555-next-review="'+h(next)+'">继续审核下一条 →</button>':'')
  +(can('review')&&['publish','reject'].includes(action)?'<button type="button" data-v555-review-queue>查看全部待审核</button>':'')+'</div>';
 panel.scrollIntoView({block:'nearest'});
}
async function transition(action){
 if(mode!=='admin'||state.busy||!state.selected)return;
 if(state.dirty||autosavePaused){message('请先等待自动保存成功或解决版本冲突，再继续审核。',false);return}
 const item=state.selected;
 let reason='';
 if(action==='reject'){
   reason=$('#cms-review-reason')?.value?.trim()||'';
   if(reason.trim().length<4){const error=Object.assign(new Error('退回原因至少 4 个字符，请填写具体修改意见。'),{status:422});showTransitionFeedback(error,action);message(error.message,false);return}
   $('#cms-review-reason')?.removeAttribute('aria-invalid');
   $('#cms-review-reason')?.removeAttribute('aria-describedby');
 }
 if(action==='archive'&&!confirm('确定归档「'+(item.payload.name||item.payload.title||item.slug)+'」？该页面将从前台列表移除。'))return;
 clearTransitionFeedback();
 btnDisable(true);
 let applied=false;
 try{
   await api('/api/admin/content/'+item.kind+'/'+item.slug+'/'+action,{
    method:'POST',body:JSON.stringify({expected_revision:item.revision,...(action==='reject'?{reason}:{})})});
   applied=true;
   if(seoTargetMatches(item.kind,item.slug)){
    seoAuditTarget.stage={submit:'review',publish:'published',reject:'rejected',archive:'archived'}[action]||seoAuditTarget.stage;
    seoAuditTarget.lastChecked=null;
   }
   state.dirty=false;await loadKind(false);
   if(!await selectItem(item.slug,false,true))throw Error('操作已提交，但最新内容尚未成功载入。');
   showTransitionSuccess(action,state.selected);
   message({submit:'已提交审核',publish:'内容已发布到前台',archive:'已归档下线',reject:'已退回草稿并记录审核意见'}[action]||'操作完成');
 }catch(e){showTransitionFeedback(e,action,applied);message(applied?'操作可能已完成，请重新读取服务器状态':e.message,false)}
 finally{btnDisable(false)}
}
async function restoreRevision(revision){
 if(mode!=='admin'||!can('edit')||!state.selected||state.busy)return;
 const targetRevision=Number(revision);
 if(!Number.isSafeInteger(targetRevision)||targetRevision<1||targetRevision>=state.selected.revision
    ||!state.selected.history?.some(v=>v.revision===targetRevision)){
   message('请选择历史记录中的有效旧版本进行恢复。',false);return;
 }
 if(state.dirty||autosavePaused){message('请先保存当前编辑，或解决版本冲突后再恢复历史。',false);return}
 if(!confirm('将历史 v'+targetRevision+' 复制为新的草稿？当前 v'+state.selected.revision+' 的公开内容不会被覆盖，恢复后仍需提交审核。'))return;
 const target=state.selected;btnDisable(true);
 try{
   await api('/api/admin/content/'+target.kind+'/'+target.slug+'/restore',{
    method:'POST',body:JSON.stringify({expected_revision:target.revision,revision:targetRevision})});
   state.dirty=false;await loadKind(false);
   if(!await selectItem(target.slug,false,true))throw Error('恢复已提交，但最新内容尚未成功载入。');
   message('已从历史版本生成新草稿');
 }catch(e){message(e.status===409?'版本已经变化，请刷新记录后再恢复历史。':e.message,false)}
 finally{btnDisable(false)}
}
function createDefault(kind,slug,fields){
 const v={id:slug};
 if(kind==='site')return {...v,name:fields.name,url:fields.url,sector:fields.sector,summary:fields.summary,screenshot_url:'',featured:false,design_strengths:[]};
 if(kind==='module')return {...v,title:fields.name,site_id:fields.site_id,category:fields.sector,lesson:fields.summary,summary:fields.summary,screenshot_url:''};
 if(kind==='pattern')return {...v,title:fields.name,family:fields.sector,question:fields.summary,principle:fields.principle,modules:[]};
 return {...v,title:fields.name,subtitle:fields.summary,category:fields.sector,author:fields.author||'B2BVisly 编辑部',sections:[{title:'正文',blocks:[{type:'paragraph',text:''}]}],tags:[],takeaways:[],featured:false,reading_minutes:3};
}
// V55.1 · Beginner creation: server still validates stable ASCII slugs, UI generates them.
let createSlugAuto=true,createSlugSuffix='';
function newCreateSuffix(){
 return Math.random().toString(36).slice(2,8).padEnd(6,'0');
}
function suggestedCreateSlug(title,kind){
 const ascii=String(title||'').normalize('NFKD').toLowerCase()
  .replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,'-')
  .replace(/^-+|-+$/g,'').slice(0,76).replace(/-+$/,'');
 const day=new Date().toISOString().slice(0,10).replace(/-/g,'');
 return (ascii||kind+'-'+day)+'-'+createSlugSuffix;
}
function syncCreateSlug(){
 const input=$('#cms-create-slug');if(!input)return;
 const title=$('#cms-create-fields [name="name"]')?.value||'';
 if(createSlugAuto)input.value=suggestedCreateSlug(title,$('#cms-create-kind').value);
 const preview=$('#cms-create-slug-preview');if(preview)preview.textContent=input.value;
}
function createFormError(text){
 const target=$('#cms-create-error');if(!target)return;
 target.hidden=!text;target.textContent=text||'';
}

let intakeGeneration=0;
function resetIntakeCheck(){
 intakeGeneration++;const root=$('#cms-intake-result');if(root){root.innerHTML='';root.hidden=true}
}
async function checkIntake(fields,kind){
 const generation=++intakeGeneration,root=$('#cms-intake-result');
 if(!['site','module'].includes(kind))return {total:0};
 const query=new URLSearchParams({kind,name:String(fields.name||''),url:String(fields.url||''),site_id:String(fields.site_id||''),category:String(fields.sector||'')});
 root.hidden=false;root.textContent='正在检查已有案例及草稿…';
 const result=await api('/api/admin/content/intake-check?'+query);
 if(generation!==intakeGeneration||!$('#cms-create-dialog').open)return null;
 const labels={same_url:'相同网址',same_host:'相同域名',same_title:'相同名称',same_site_title:'同网站同标题'};
 root.innerHTML=result.total?'<strong>发现 '+h(result.total)+' 个可能重复的条目</strong><p>先核对现有内容；同域名不同页面仍可分别收录。</p>'+result.items.map(x=>'<p><a href="?kind='+encodeURIComponent(kind)+'&amp;edit='+encodeURIComponent(x.id)+'" target="_blank" rel="noopener">'+h(x.title)+'</a> · '+h(x.reasons.map(k=>labels[k]||k).join('、'))+' · '+h(x.status)+'</p>').join(''):'<p>当前未发现匹配候选。此结果不是唯一性保证。</p>';
 return result;
}

function updateCreateFields(){
 resetIntakeCheck();
 const kind=$('#cms-create-kind').value,target=$('#cms-create-fields');
 if(!target)return;
 $('#cms-intake-check').hidden=!['site','module'].includes(kind);
 const fields=[
  ['name',kind==='site'?'网站名称':kind==='module'?'模块标题':kind==='pattern'?'设计模式名称':'文章标题',true],
  ['sector',kind==='site'?'所属行业':kind==='module'?'模块分类':kind==='pattern'?'模式类别':'文章分类',true],
  ['summary',kind==='site'?'案例简介':kind==='module'?'设计方法':kind==='pattern'?'要解决的问题':'文章摘要',true]
 ];
 if(kind==='site')fields.splice(1,0,['url','官方网站 URL',true]);
 if(kind==='module')fields.splice(1,0,['site_id','所属网站',true]);
 if(kind==='pattern')fields.push(['principle','核心设计原则',true]);
 // An optional author uses createDefault's editorial byline.
 if(kind==='article')fields.push(['author','作者',false]);
 target.innerHTML=fields.map(([id,label,required])=>{
  if(id==='sector'&&kind==='module'){
   const labels=(state.moduleCategoryDictionary?.groups||[]).map(x=>x.preferred);const options=labels.length?labels:state.taxonomy.module||[];
   return '<label>'+h(label)+'<input name="sector" list="cms-intake-module-categories" required maxlength="1800" placeholder="优先选择现有分类"><datalist id="cms-intake-module-categories">'+options.map(x=>'<option value="'+h(x)+'"></option>').join('')+'</datalist></label>';
  }
  if(id==='site_id'&&state.siteChoices.length){
   return '<label>'+h(label)+'<select name="site_id" required><option value="">请选择已公开的网站</option>'
    +state.siteChoices.map(site=>'<option value="'+h(site.id)+'">'+h(site.name)+' · '+h(site.id)+'</option>').join('')+'</select></label>';
  }
  if(kind==='article'&&id==='sector'){
   const cats=state.categoryRecords.length?state.categoryRecords.map(x=>({id:x.id,name:x.name}))
    :(state.taxonomy.article||[]).map(id=>({id,name:id}));
   return '<label>'+h(label)+'<select name="sector" required><option value="">请选择文章分类</option>'
    +cats.map(cat=>'<option value="'+h(cat.id)+'">'+h(cat.name)+'</option>').join('')+'</select>'
    +(cats.length?'':'<small>请先在系统设置中添加文章分类。</small>')+'</label>';
  }
  if(id==='summary'||id==='principle')
   return '<label>'+h(label)+'<textarea name="'+id+'" rows="3" '+(required?'required ':'')+'maxlength="1800" placeholder="'+h(label)+'"></textarea></label>';
  const hint=id==='url'?'https://example.com':id==='name'?'输入内容标题':id==='site_id'?'网站英文标识':'';
  return '<label>'+h(label)+(required?'':' <small>选填</small>')+'<input name="'+id+'" '+(id==='url'?'type="url"':'type="text"')+(required?' required':'')+' maxlength="1800" placeholder="'+h(hint||label)+'"></label>';
 }).join('');
 createFormError('');
 syncCreateSlug();
}
async function createNew(e){
 e.preventDefault();if(mode!=='admin')return;
 const form=$('#cms-create-form');
 if(form.dataset.submitting==='true'||!form.reportValidity())return;
 const fd=new FormData(form),kind=String(fd.get('kind')||''),slug=String(fd.get('slug')||'').trim();
 if(!/^[a-z0-9][a-z0-9-]{1,110}$/.test(slug)){
  createFormError('网址标识只能包含英文小写、数字和短横线。');
  $('#cms-create-advanced').open=true;$('#cms-create-slug').focus();return
 }
 const fields=Object.fromEntries(fd.entries()),payload=createDefault(kind,slug,fields);
 const button=form.querySelector('button[type="submit"]');
 form.dataset.submitting='true';button.disabled=true;button.textContent='正在创建草稿…';createFormError('');
 try{
  if(['site','module'].includes(kind)){
    const checked=await checkIntake(fields,kind);
    if(!checked)return;
    if(checked.total&&!confirm('发现可能重复的资源。确认这是需要单独收录的内容，并继续创建草稿？'))return;
    const current=Object.fromEntries(new FormData(form).entries());
    if(JSON.stringify(fields)!==JSON.stringify(current)){createFormError('检查期间内容已修改，请重新提交。');return}
  }
  await api('/api/admin/content',{method:'POST',body:JSON.stringify({kind,slug,payload})});
  $('#cms-create-dialog').close();form.reset();state.kind=kind;state.selected=null;state.q='';state.status='';state.page=1;
  $('#cms-search').value='';$('#cms-status').value='';
  history.replaceState({},'',listUrl());await loadKind();
  if(!await selectItem(slug,true))throw Error('草稿已创建，但编辑器尚未成功载入，请刷新内容列表。');
  message('草稿已创建，可以继续编辑图片和正文。');
 }catch(err){
  const detail=err.status===409?'网址标识已被使用。请展开高级选项更换标识，再次创建。':err.message;
  createFormError(detail);message(detail,false);
  if(err.status===409)$('#cms-create-advanced').open=true;
 }finally{
  form.dataset.submitting='false';button.disabled=false;button.textContent='创建草稿并继续编辑';
 }
}
async function exportCms(){
 if(mode==='preview'){message('请登录已授权的管理员账号后导出 CMS 内容。',false);return}
 try{
   const d=await api('/api/admin/content/export');
   const u=URL.createObjectURL(new Blob([JSON.stringify(d,null,2)],{type:'application/json;charset=utf-8'}));
   const a=document.createElement('a');a.href=u;a.download='atlas-cms-content-'+new Date().toISOString().slice(0,10)+'.json';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1200);message('内容与版本记录已导出');
 }catch(e){message(e.message,false)}
}
function closeMobile(){document.body.classList.remove('sidebar-open');$('#cms-backdrop').hidden=true;$('#cms-menu').setAttribute('aria-expanded','false')}
async function changeKind(kind,push=true){
 if(!kinds[kind])return false;
 if(state.busy){message('草稿正在保存，请完成后切换内容类型。',false);return false}
 if(state.dirty&&!confirm('当前修改尚未保存，确定切换？'))return false;
 if(state.dirty)clearRecovery();
 clearTimeout(autosaveTimer);editGeneration++;autosavePaused=false;
 state.kind=kind;state.items=[];state.selected=null;state.dirty=false;state.records={};
 setStudioMode(false);state.q='';state.status='';state.page=1;state.selectedSlugs.clear();
 markWorkspace('content');
 $('#cms-search').value='';$('#cms-status').value='';
 $('#cms-empty').hidden=false;$('#cms-editor-body').hidden=true;
 $('#cms-empty').innerHTML='<div class="cms-empty-symbol">✳</div><span class="section-eyebrow">CONTENT EDITOR</span><h2>选择一条内容，开始编辑。</h2><p>打开一条记录后，可以直接修改并保存草稿。</p>';
 if(push)history.pushState({},'',listUrl());
 closeMobile();
 try{await loadKind();return true}catch(e){message(e.message,false);return false}
}
// V51 · Structured editorial studio, taxonomy, media and bulk workflow.
function linesFrom(selector){
 const input=$(selector);return input?input.value.split('\n').map(x=>x.trim()).filter(Boolean):[];
}
// V51.17 · Type-safe editorial blocks; legacy sections remain editable.
const articleBlockTypes={paragraph:'正文段落',heading:'小标题',quote:'引用',callout:'重点提示',
 list:'要点列表',image:'图片',table:'表格',link:'外部链接'};
function articleBlock(block={},index=0,editable=true){
 const type=articleBlockTypes[block.type]?block.type:'paragraph';
 const disabled=editable?'':' disabled';
 const value=type==='list'?(block.items||[]).join('\n'):
   type==='table'?(block.rows||[]).map(row=>row.join('\t')).join('\n'):block.text||'';
 const controls=editable?'<div class="cms-block-tools"><button type="button" data-block-move="-1" aria-label="上移内容块">↑</button>'
   +'<button type="button" data-block-move="1" aria-label="下移内容块">↓</button>'
   +'<button type="button" data-block-remove aria-label="删除内容块">×</button></div>':'';
 const textKind=type==='table'?'表格数据：列用 Tab 分隔，每行一条':
   type==='list'?'每行一个列表要点':type==='quote'?'引用文字':type==='heading'?'小标题文字':
   type==='callout'?'要强调的结论':type==='link'?'链接显示文字':'正文（支持加粗、斜体和行内代码）';
 const text=type==='image'?'':('<label>'+textKind+'<textarea data-block-text rows="'+(type==='paragraph'?5:3)+'"'+disabled+' placeholder="'+h(textKind)+'">'+h(value)+'</textarea></label>');
 const format=editable&&['paragraph','quote','callout'].includes(type)?'<div class="cms-block-inline-tools"><button type="button" data-block-format="bold">加粗</button>'
  +'<button type="button" data-block-format="italic">斜体</button><button type="button" data-block-format="code">行内代码</button></div>':'';
 const media=type==='image'?'<div class="cms-block-image-picker"><label>已选媒体 URL<input data-block-image readonly value="'+h(block.src||'')+'" placeholder="点击选择媒体库图片"></label>'
   +(editable?'<button type="button" data-block-pick-image>选择图片</button>':'')
   +'</div><label>图片替代文字（无障碍及 SEO）<input data-block-alt maxlength="240"'+disabled+' value="'+h(block.alt||'')+'" placeholder="简洁说明图片主体"></label>'
   +'<label>图注与来源<input data-block-caption maxlength="240"'+disabled+' value="'+h(block.caption||'')+'" placeholder="说明图片来源"></label>'
   +(block.src&&/^\/api\/media\/[0-9a-f-]{36}$/.test(block.src)?'<img class="cms-block-preview-image" alt="'+h(block.alt||'媒体缩略图')+'" src="'+h(block.src)+'">':''):'';
 const link=type==='link'?'<label>链接 URL<input data-block-url type="url"'+disabled+' value="'+h(block.url||'')+'" placeholder="https://example.com"></label>':'';
 return '<div class="cms-editor-block" data-cms-block data-block-type="'+type+'" draggable="'+String(editable)+'">'
  +'<div class="cms-editor-block-head"><span class="cms-block-drag" title="拖动排序" aria-hidden="true">⠿</span><strong>'+String(index+1).padStart(2,'0')+' · '+articleBlockTypes[type]+'</strong>'
  +controls+'</div><div class="cms-editor-block-body">'+format+text+media+link+'</div></div>';
}
function articleSection(section={},index=0,editable=true){
 const disabled=editable?'':' disabled',usesBlocks=Array.isArray(section.blocks);
 const head='<div class="cms-v51-section-top"><strong>章节 '+(index+1)+'</strong>'
  +(editable?'<div><button type="button" data-v51-move="-1" aria-label="上移章节">↑</button><button type="button" data-v51-move="1" aria-label="下移章节">↓</button><button type="button" data-v51-remove aria-label="删除章节">删除</button></div>':'')+'</div>'
  +'<label>章节标题<input data-v51-title maxlength="180" required'+disabled+' value="'+h(section.title||'')+'" placeholder="为这一节写一个明确的标题"></label>';
 const legacy='<div data-legacy-article '+(usesBlocks?'hidden':'')+'>'
  +'<label>正文段落 <small>空行分段 · 可转换为块编辑</small></label>'
  +(editable?'<div class="cms-v514-toolbar" role="toolbar" aria-label="正文格式工具"><button type="button" data-v514-format="bold">B 加粗</button><button type="button" data-v514-format="italic">斜体</button><button type="button" data-v514-format="code">代码</button></div>':'')
  +'<textarea data-v51-paragraphs rows="7"'+disabled+' placeholder="直接输入正文，空行分隔段落">'+h((section.paragraphs||[]).join('\n\n'))+'</textarea>'
  +'<label>要点列表<textarea data-v51-bullets rows="3"'+disabled+'>'+h((section.bullets||[]).join('\n'))+'</textarea></label>'
  +'<label>重点提示<textarea data-v51-callout rows="2"'+disabled+'>'+h(section.callout||'')+'</textarea></label>'
  +'<div class="cms-v513-image-row"><label>章节配图<input data-v513-image value="'+h(section.image||'')+'" readonly></label>'
  +(editable?'<button type="button" data-v513-pick-image>选择图片</button><button type="button" data-v513-clear-image>移除配图</button>':'')+'</div>'
  +'<label>配图说明<input data-v513-caption maxlength="240"'+disabled+' value="'+h(section.image_caption||'')+'"></label>'
  +(editable?'<button type="button" class="cms-block-convert" data-block-convert>转换为专业块编辑器 ↗</button>':'')+'</div>';
 const editor='<div data-blocks-mode '+(!usesBlocks?'hidden':'')+'>'
  +'<div class="cms-editor-block-list" data-block-list>'+((section.blocks||[]).map((b,i)=>articleBlock(b,i,editable)).join(''))+'</div>'
  +(editable?'<div class="cms-block-add-row cms-v552-add-row" aria-label="插入正文内容">'
      +'<div class="cms-v552-quick-add"><button type="button" data-block-quick="paragraph">＋ 正文</button>'
      +'<button type="button" data-block-quick="image">＋ 图片</button>'
      +'<button type="button" data-block-quick="heading">＋ 小标题</button>'
      +'<button type="button" data-block-quick="list">＋ 列表</button></div>'
      +'<details class="cms-v552-more-blocks"><summary>更多内容类型</summary><div>'
      +'<select data-block-add-type aria-label="添加更多内容块类型">'
      +Object.entries(articleBlockTypes).filter(([key])=>!['paragraph','image','heading','list'].includes(key)).map(([key,label])=>'<option value="'+key+'">'+label+'</option>').join('')+'</select>'
      +'<button type="button" data-block-add>添加内容块</button></div></details>'
      +'<small>系统自动保存草稿。右上角箭头可以调整内容顺序。</small></div>':'')+'</div>';
 return '<div class="cms-v51-section cms-v517-section" data-v51-section>'+head+legacy+editor+'</div>';
}
function reindexBlocks(list){
 if(!list)return;
 Array.from(list.children).filter(x=>x.matches('[data-cms-block]')).forEach((el,i)=>{
   const t=el.querySelector('.cms-editor-block-head strong');
   if(t)t.textContent=String(i+1).padStart(2,'0')+' · '+articleBlockTypes[el.dataset.blockType]
 });
}
function convertLegacyChapter(node){
 const legacy=node.querySelector('[data-legacy-article]'),mode=node.querySelector('[data-blocks-mode]');
 if(!legacy||!mode||!mode.hidden)return;
 const paragraphs=node.querySelector('[data-v51-paragraphs]').value.split(/\n\s*\n/).map(x=>x.trim()).filter(Boolean);
 const bullets=node.querySelector('[data-v51-bullets]').value.split('\n').map(x=>x.trim()).filter(Boolean);
 const note=node.querySelector('[data-v51-callout]').value.trim();
 const image=node.querySelector('[data-v513-image]').value.trim();
 const caption=node.querySelector('[data-v513-caption]').value.trim();
 const blocks=paragraphs.map(text=>({type:'paragraph',text}));
 if(bullets.length)blocks.push({type:'list',items:bullets});
 if(note)blocks.push({type:'callout',text:note});
 if(image)blocks.push({type:'image',src:image,alt:caption,caption});
 if(!blocks.length)blocks.push({type:'paragraph',text:''});
 mode.querySelector('[data-block-list]').innerHTML=blocks.map((b,i)=>articleBlock(b,i,true)).join('');
 legacy.hidden=true;mode.hidden=false;markDraftDirty();refreshArticlePreview();
 message('章节已转换为内容块，保存草稿后生效');
}
function applyBlockFormat(button){
 const field=button.closest('[data-cms-block]')?.querySelector('[data-block-text]');if(!field)return;
 const start=field.selectionStart,end=field.selectionEnd;
 const marker={bold:'**',italic:'*',code:'\x60'}[button.dataset.blockFormat];
 if(!marker)return;
 const text=field.value.slice(start,end)||'文字';
 field.setRangeText(marker+text+marker,start,end,'select');
 field.setSelectionRange(start+marker.length,start+marker.length+text.length);
 field.focus();markDraftDirty();refreshArticlePreview();
}
let draggedCmsBlock=null;
function installBlockDrag(){
 const root=$('#cms-editor-body');
 root.addEventListener('dragstart',e=>{
   const el=e.target.closest('[data-cms-block]');
   if(!el||!can('edit')||e.target.closest('textarea,input'))return;
   draggedCmsBlock=el;el.classList.add('is-dragging');
   if(e.dataTransfer){e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain','atlas-block')}
 });
 root.addEventListener('dragover',e=>{
   const el=e.target.closest('[data-cms-block]');
   if(el&&draggedCmsBlock&&el!==draggedCmsBlock&&el.parentElement===draggedCmsBlock.parentElement){
     e.preventDefault();if(e.dataTransfer)e.dataTransfer.dropEffect='move'
   }
 });
 root.addEventListener('drop',e=>{
   const el=e.target.closest('[data-cms-block]');
   if(!draggedCmsBlock||!el||el===draggedCmsBlock||el.parentElement!==draggedCmsBlock.parentElement)return;
   e.preventDefault();
   if(!captureArticleStructure())return;
   const rect=el.getBoundingClientRect();
   if(e.clientY<rect.top+rect.height/2)el.before(draggedCmsBlock);
   else el.after(draggedCmsBlock);
   reindexBlocks(el.parentElement);markDraftDirty();refreshArticlePreview();
 });
 root.addEventListener('dragend',()=>{
   if(draggedCmsBlock)draggedCmsBlock.classList.remove('is-dragging');
   draggedCmsBlock=null
 });
}
// V53.1 · Undo/redo structural changes without overriding the browser's native text undo.
const articleStructureHistory={key:'',undo:[],redo:[]};
function resetArticleStructureHistory(){
 articleStructureHistory.key=state.selected?.kind+':'+state.selected?.slug;
 articleStructureHistory.undo=[];articleStructureHistory.redo=[];
 syncArticleStructureButtons();
}
function ensureArticleStructureHistory(){
 const key=state.selected?.kind+':'+state.selected?.slug;
 if(articleStructureHistory.key!==key)resetArticleStructureHistory();
}
function syncArticleStructureButtons(){
 const undo=$('[data-article-undo]'),redo=$('[data-article-redo]');
 if(undo)undo.disabled=!can('edit')||!articleStructureHistory.undo.length||state.busy;
 if(redo)redo.disabled=!can('edit')||!articleStructureHistory.redo.length||state.busy;
}
function captureArticleStructure(){
 if(!can('edit')||state.selected?.kind!=='article'||state.busy)return false;
 ensureArticleStructureHistory();
 const snapshot=JSON.stringify(readArticleSections());
 if(articleStructureHistory.undo.at(-1)!==snapshot){
  articleStructureHistory.undo.push(snapshot);
  if(articleStructureHistory.undo.length>20)articleStructureHistory.undo.shift();
 }
 articleStructureHistory.redo.length=0;
 syncArticleStructureButtons();
 return true;
}
function restoreArticleStructure(direction){
 if(!can('edit')||state.selected?.kind!=='article'||state.busy)return;
 ensureArticleStructureHistory();
 const history=articleStructureHistory,source=direction==='undo'?history.undo:history.redo,
  target=direction==='undo'?history.redo:history.undo;
 if(!source.length)return;
 const previous=source.pop(),current=JSON.stringify(readArticleSections());
 target.push(current);if(target.length>20)target.shift();
 const sections=JSON.parse(previous);
 if(!Array.isArray(sections)||!sections.length)return;
 $('#cms-v51-sections').innerHTML=sections.map((section,i)=>articleSection(section,i,true)).join('');
 reindexSections();markDraftDirty();refreshArticlePreview();refreshArticleHealth();
 syncArticleStructureButtons();
 message(direction==='undo'?'已撤销上一次结构修改':'已重做结构修改');
}
// Prepublish photo audit, computed locally from unsaved article blocks.
function refreshArticleHealth(){
 if(state.selected?.kind!=='article')return;
 const status=$('#cms-article-health-status'),details=$('#cms-article-health-list'),stats=$('#cms-article-stat');
 if(!status||!details||!stats)return;
 const sections=readArticleSections(),issues=[];
 let blocks=0,images=0,characters=0;
 sections.forEach((section,chapter)=>{
  characters+=String(section.title||'').length;
  if(Array.isArray(section.blocks)){
   section.blocks.forEach((block,index)=>{
    blocks++;
    characters+=String(block.text||(block.items||[]).join(' ')||'').length;
    if(block.type==='image'){
     images++;
     // Stable editor order: chapter and block index (not a database row number).
     if(!String(block.src||'').trim())issues.push({label:'章节 '+(chapter+1)+'：图片块尚未选择图片',chapter,index,action:'image'});
     else if(!String(block.alt||'').trim())issues.push({label:'章节 '+(chapter+1)+'：图片缺少替代文字 ALT',chapter,index,action:'alt'});
     if(block.src&&!String(block.caption||'').trim())issues.push({label:'章节 '+(chapter+1)+'：建议补充图注或来源',chapter,index,action:'caption',advisory:true});
    }
   });
  }else{
   blocks+=(section.paragraphs||[]).length+(section.bullets?.length?1:0)+(section.callout?1:0);
   characters+=(section.paragraphs||[]).join('').length;
   if(section.image){images++;issues.push({label:'章节 '+(chapter+1)+'：旧版配图没有独立 ALT 字段',chapter,action:'convert'})}
  }
 });
 const cover=$('#field-cover_image')?.value||'';
 if(cover)images++;
 stats.textContent=sections.length+' 个章节 · '+blocks+' 个正文块 · '+characters+' 字符';
 const required=issues.filter(x=>!x.advisory).length;
 status.textContent=images+' 张图片 · '+(required?required+' 项需要处理':'替代文字已检查')+(issues.some(x=>x.advisory)?' · 有图注建议':'');
 status.dataset.health=required?'warning':'ok';
 details.innerHTML=issues.length?issues.map(item=>
  '<button type="button" class="cms-v531-health-row" data-article-health-chapter="'+item.chapter+'"'
  +(item.index!==undefined?' data-article-health-block="'+item.index+'"':'')
  +' data-article-health-action="'+item.action+'"><span>'+h(item.label)+'</span><strong>'
  +(item.action==='convert'?'转换章节':item.action==='image'?'选择图片':'定位编辑')+' ↗</strong></button>').join('')
  :'<p class="cms-v531-health-clear">图片检查通过。这里检查文章配图的缺失项，不会自动发布内容。</p>';
}
function focusArticleHealth(button){
 const chapter=$$('#cms-v51-sections [data-v51-section]')[Number(button.dataset.articleHealthChapter)];
 if(!chapter)return;
 if(button.dataset.articleHealthAction==='convert'){
  if(!captureArticleStructure())return;
  convertLegacyChapter(chapter);
  const field=chapter.querySelector('[data-block-alt]');if(field)field.focus();
  refreshArticleHealth();syncArticleStructureButtons();return;
 }
 const block=$$('[data-cms-block]',chapter)[Number(button.dataset.articleHealthBlock)];
 if(!block)return;
 const action=button.dataset.articleHealthAction;
 if(action==='image'){const pick=block.querySelector('[data-block-pick-image]');if(pick)pick.click();return}
 const input=block.querySelector(action==='alt'?'[data-block-alt]':'[data-block-caption]');
 if(input){input.focus();input.scrollIntoView({block:'center',behavior:'smooth'})}
}

function articleStudio(v,editable){
 const disabled=editable?'':' disabled';
 const categorySuggestions=(state.taxonomy.article||[]).map(x=>'<option value="'+h(x)+'"></option>').join('');
 return '<section class="cms-v51-studio cms-v552-studio"><div class="cms-v51-studio-head"><div><span class="section-eyebrow">文章正文</span><h3>编写文章正文</h3><p>先写章节，再添加正文或图片；标题、图片和段落可随时调整顺序。</p></div></div>'
 +'<div class="cms-v531-editor-bar"><div><strong>文章结构</strong><span id="cms-article-stat">正在计算章节和字数…</span></div>'
 +'<div class="cms-v531-undo-actions">'+(editable?'<button type="button" data-article-undo disabled title="撤销章节或内容块的增删、移动、转换">↶ 撤销操作</button><button type="button" data-article-redo disabled title="重做上一次结构修改">↷ 重做</button>':'')+'</div></div>'
 +'<div class="cms-v51-chapter-head"><strong>正文与章节</strong>'+(editable?'<button type="button" data-v51-add>＋ 新建章节</button>':'')+'</div>'
 +'<div id="cms-v51-sections">'+(v.sections||[]).map((s,i)=>articleSection(s,i,editable)).join('')+'</div>'
 +'<details class="cms-v552-optional-content"><summary>文章标签与核心观点 <small>选填 · 不影响正文编辑</small></summary>'
 +'<div class="cms-v51-taxonomy"><label>文章标签 <small>每行一个关键词</small><textarea id="v51-tags" rows="3"'+disabled+'>'+h((v.tags||[]).join('\n'))+'</textarea></label>'
 +'<label>核心观点 <small>每行一条摘要</small><textarea id="v51-takeaways" rows="3"'+disabled+'>'+h((v.takeaways||[]).join('\n'))+'</textarea></label></div>'
 +'<div class="cms-v512-suggestions"><span>常用标签</span>'+(state.tagSuggestions.length?state.tagSuggestions.slice(0,12).map(tag=>'<button type="button" data-v512-tag="'+h(tag)+'"'+(editable?'':' disabled')+'>'+h(tag)+'</button>').join(''):'<small>暂无常用标签</small>')+'</div>'
 +'<datalist id="v51-categories">'+categorySuggestions+'</datalist></details>'
 +'<div class="cms-v531-media-health"><div class="cms-v531-health-head"><div><strong>发布前图片检查</strong><p>添加图片后，这里会提醒补全图片描述；点击提示即可定位。</p></div><span id="cms-article-health-status" role="status">等待检查…</span></div><div id="cms-article-health-list"></div></div>'
 +'<details class="cms-v552-article-tools"><summary>写作帮助与文章预览 <small>选填</small></summary>'
 +'<p class="cms-v531-undo-note">撤销操作仅记录最近 20 次章节和内容块结构修改；正文文字可用 Ctrl/⌘+Z 撤销。</p>'
 +'<p class="cms-v51-guidance">正文、列表、重点提示和图片可以组合使用。完整的 SEO 检查可在顶部「SEO」页完成。</p>'
 +'<div class="cms-v512-preview-actions"><button type="button" data-v512-preview aria-expanded="false">预览当前文章（无需保存）</button><small>只在当前浏览器展示，不会公开</small></div>'
 +'<section id="cms-v512-preview" class="cms-v512-preview" hidden><div class="cms-v512-preview-heading"><strong>文章排版预览</strong><span>PRIVATE · UNSAVED</span></div>'
 +'<p id="cms-v512-preview-error" hidden role="alert"></p><div id="cms-v512-preview-content"></div></section></details></section>';
}
// V51.2: Private, unsaved preview. All user content is HTML-escaped.
// Limited inline emphasis syntax. Always escape text BEFORE applying tags.
function inlineArticleText(value){
 const escaped=h(value);
 return escaped
  .replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>')
  .replace(/(^|[^*])\*([^*\n]+)\*/g,'$1<em>$2</em>')
  .replace(/`([^`\n]+)`/g,'<code>$1</code>');
}
function applyArticleFormat(button){
 const field=button.closest('[data-v51-section]')?.querySelector('[data-v51-paragraphs]');
 if(!field)return;
 const start=field.selectionStart,end=field.selectionEnd;
 const markers={bold:'**',italic:'*',code:'`'};
 const mark=markers[button.dataset.v514Format];if(!mark)return;
 const selected=field.value.slice(start,end);
 field.setRangeText(mark+(selected||'文字')+mark,start,end,'select');
 field.setSelectionRange(start+mark.length,start+mark.length+(selected||'文字').length);
 field.focus();markDraftDirty();refreshArticlePreview();
}
function sectionImageMarkup(s){
 if(!s.image||!/^\/api\/media\/[0-9a-f-]{36}$/.test(s.image))return '';
 return '<figure class="cms-v513-figure"><img src="'+h(s.image)+'" alt="'+h(s.image_caption||s.title||'配图')+'">'
   +(s.image_caption?'<figcaption>'+h(s.image_caption)+'</figcaption>':'')+'</figure>';
}
function previewArticleBlock(block){
 if(!block||typeof block!=='object')return '';
 const type=block.type,text=inlineArticleText(block.text||'');
 if(type==='paragraph')return '<p>'+text+'</p>';
 if(type==='heading')return '<h3 class="cms-block-subheading">'+text+'</h3>';
 if(type==='quote')return '<blockquote class="cms-block-quote">'+text+'</blockquote>';
 if(type==='callout')return '<aside class="cms-block-callout">'+text+'</aside>';
 if(type==='list')return '<ul>'+((block.items||[]).map(item=>'<li>'+inlineArticleText(item)+'</li>').join(''))+'</ul>';
 if(type==='image'){
   if(!/^\/api\/media\/[0-9a-f-]{36}$/.test(block.src||''))return '';
   return '<figure class="cms-v513-figure"><img src="'+h(block.src)+'" alt="'+h(block.alt||'文章配图')+'">'
       +(block.caption?'<figcaption>'+h(block.caption)+'</figcaption>':'')+'</figure>';
 }
 if(type==='table')return '<div class="cms-block-table-scroll"><table><tbody>'
    +((block.rows||[]).map(row=>'<tr>'+row.map(cell=>'<td>'+h(cell)+'</td>').join('')+'</tr>').join(''))
    +'</tbody></table></div>';
 if(type==='link')return /^https?:\/\/[^<>\s]+$/i.test(block.url||'')
    ?'<p><a target="_blank" rel="nofollow noopener noreferrer" href="'+h(block.url)+'">'+(text||h(block.url))+' ↗</a></p>':'';
 return '';
}
function previewMarkup(article){
 const sections=Array.isArray(article.sections)?article.sections:[];
 const tags=Array.isArray(article.tags)?article.tags:[];
 const cover=new RegExp('^/api/media/[0-9a-f-]{36}$').test(article.cover_image||'')?article.cover_image:'';
 return '<article class="cms-v512-article">'
   +'<div class="cms-v512-kicker">'+h(article.category||'未分类')+' · '+h(article.author||'编辑部')+'</div>'
   +'<h1>'+h(article.title||'未命名文章')+'</h1><p class="cms-v512-deck">'+h(article.subtitle||'请填写文章摘要')+'</p>'
   +(cover?'<img class="cms-v512-cover" src="'+h(cover)+'" alt="文章封面">':'')
   +'<div class="cms-v512-tags">'+tags.map(x=>'<span>'+h(x)+'</span>').join('')+'</div>'
   +sections.map((s,i)=>'<section><h2>'+h(s.title||'章节 '+(i+1))+'</h2>'
     +(Array.isArray(s.blocks)?s.blocks.map(previewArticleBlock).join(''):
       (Array.isArray(s.paragraphs)?s.paragraphs:[]).map(p=>'<p>'+inlineArticleText(p)+'</p>').join('')
       +(Array.isArray(s.bullets)&&s.bullets.length?'<ul>'+s.bullets.map(x=>'<li>'+h(x)+'</li>').join('')+'</ul>':'')
       +sectionImageMarkup(s)
       +(s.callout?'<blockquote>'+h(s.callout)+'</blockquote>':''))+'</section>').join('')
   +'</article>';
}
function refreshArticlePreview(){
 const target=$('#cms-v512-preview');if(!target||target.hidden||!state.selected||state.selected.kind!=='article')return;
 try{
   const draft=takeFields();
   $('#cms-v512-preview-content').innerHTML=previewMarkup(draft);
   $('#cms-v512-preview-error').hidden=true;
 }catch(err){
   $('#cms-v512-preview-error').textContent=err.message;
   $('#cms-v512-preview-error').hidden=false;
 }
}
function toggleArticlePreview(){
 const target=$('#cms-v512-preview');if(!target)return;
 target.hidden=!target.hidden;
 const button=$('[data-v512-preview]');
 if(button)button.setAttribute('aria-expanded',String(!target.hidden));
 if(!target.hidden)refreshArticlePreview();
}
function reindexSections(){
 document.querySelectorAll('#cms-v51-sections [data-v51-section]').forEach((el,i)=>el.querySelector('.cms-v51-section-top strong').textContent='章节 '+(i+1));
}
function updateBulkToolbar(){
 const bar=$('#cms-bulk-toolbar');if(!bar)return;
 const selectable=state.items.filter(x=>x.status!=='source');
 const visibleEligible=listPage(listFiltered()).filter(x=>bulkEligibility(x).ok);
 const action=$('#cms-bulk-action')?.value||'submit',rule=bulkActionRules[action];
 bar.hidden=mode!=='admin'||!(can('edit')||can('review'))||selectable.length===0;
 const chosen=state.selectedSlugs.size;
 bar.dataset.hasSelection=chosen?'true':'false';
 const count=$('#cms-selected-count'),run=$('#cms-bulk-run'),clear=$('#cms-bulk-clear');
 count.textContent=chosen?'已选 '+chosen+' / 20 条':'';
 count.hidden=!chosen;
 clear.hidden=!chosen;
 run.hidden=!chosen;
 run.textContent=(rule?.button||'执行操作')+(chosen?'（'+chosen+'）':'');
 $('#cms-bulk-help').textContent=(rule?'仅支持'+rule.help+'；':'')+'本页 '+visibleEligible.length+' 条符合条件，每批最多 20 条。';
 const cap=Math.min(visibleEligible.length,20);
 const selectedVisible=visibleEligible.filter(x=>state.selectedSlugs.has(x.slug)).length;
 $('#cms-select-all').checked=cap>0&&selectedVisible===cap;
 $('#cms-select-all').disabled=cap===0;
 document.querySelectorAll('[data-bulk-select]').forEach(input=>{
  const item=state.items.find(x=>x.slug===input.dataset.bulkSelect);
  const eligibility=item?bulkEligibility(item):{ok:false,reason:'记录已变化，请刷新列表'};
  const atLimit=chosen>=20&&!input.checked;
  input.disabled=!eligibility.ok||atLimit;
  input.title=!eligibility.ok?eligibility.reason:atLimit?'每批最多选择 20 条':'';
 });
}
async function runBulk(){
 if(mode!=='admin'||state.busy)return;
 if(state.dirty||autosavePaused){message('请先完成草稿保存，再执行批量操作。',false);return}
 const action=$('#cms-bulk-action').value,rule=bulkActionRules[action];
 if(!rule||!can(rule.permission)){message('当前角色没有该批量操作权限。',false);return}
 const items=state.items.filter(x=>state.selectedSlugs.has(x.slug));
 if(!items.length){message('请先选择符合条件的内容。',false);return}
 if(items.some(x=>!bulkEligibility(x,action).ok)){
  message('所选内容状态已变化，请重新选择符合条件的内容。',false);return;
 }
 if(items.length>20){message('每批最多操作 20 条内容，请分批处理。',false);return}
 if(!confirm('确定对 '+items.length+' 条内容执行「'+rule.verb+'」？该操作将写入版本历史。'))return;
 btnDisable(true);$('#cms-bulk-run').disabled=true;
 try{
   const res=await api('/api/admin/content/bulk',{method:'POST',body:JSON.stringify({
     kind:state.kind,action,items:items.map(x=>({slug:x.slug,expected_revision:x.revision}))
   })});
   state.dirty=false;await loadKind(false);
   message('批量操作成功：'+res.results.length+' 条，所有记录已更新。');
 }catch(e){message(e.message,false)}finally{btnDisable(false);updateBulkToolbar()}
}
async function openMedia(){
 if(mode!=='admin'||!can('media')){message('当前账号没有媒体管理权限，请联系管理员。',false);return}
 const dialog=$('#cms-media-dialog'),picking=Boolean(state.mediaField||state.mediaTarget);
 const gallery=state.mediaField==='field-gallery',inline=Boolean(state.mediaTarget);
 dialog.classList.toggle('cms-media-picker-mode',picking);
 dialog.setAttribute('aria-label',picking?'为当前内容选择图片':'媒体资源与 SEO 工作台');
 $('#cms-media-dialog-title').textContent=picking?(gallery?'添加案例页面截图':inline?'插入文章图片':'选择展示图片'):'媒体资源与 SEO';
 $('#cms-media-dialog-description').textContent=picking
  ?(gallery?'选择已有截图，或上传多张图片加入案例。默认只展示封面，其他截图可稍后管理。'
    :inline?'选择图片插入当前章节，也可以直接上传一张新图片。'
    :'选择已有图片，或上传一张新图片自动填入当前内容。')
  :'查找图片、维护可复用的 ALT 与图注、查看引用关系。删除引用中的图片会被服务器阻止。';
 $('#cms-media-picker-intro').hidden=!picking;
 hideBulkAltEditor();
 if(picking){
  // A previously filtered SEO workbench must never look like an empty image picker.
  Object.assign(mediaWorkbench,{query:'',usage:'all',fileType:'all',seo:'all',offset:0});
  mediaWorkbench.selected.clear();
  $('#cms-media-search').value='';
  $('#cms-media-usage').value='all';
  $('#cms-media-type').value='all';
  $('#cms-media-seo').value='all';
 }
 if(!dialog.open)dialog.showModal();
 $('#cms-media-status').textContent='正在加载已有图片…';
 await refreshMedia();
 if(picking)$('#cms-media-search').focus({preventScroll:true});
}
let cropBitmap=null,cropFilename='';
async function openCrop(mediaId){
 if(!can('media'))return;
 const media=(state.mediaRecords||[]).find(x=>x.id===mediaId);
 if(!media)return;
 try{
   const response=await fetch(media.url,{credentials:'same-origin',cache:'no-store'});
   if(!response.ok)throw Error('媒体无法读取，状态 '+response.status);
   if(typeof createImageBitmap!=='function')throw Error('浏览器不支持图片裁剪。');
   const bitmap=await createImageBitmap(await response.blob());
   if(cropBitmap&&cropBitmap.close)cropBitmap.close();
   cropBitmap=bitmap;cropFilename=media.file_name.replace(/\.[^.]+$/,'')||'atlas-image';
   $('#cms-crop-ratio').value='16:9';$('#cms-crop-x').value='50';$('#cms-crop-y').value='50';
   $('#cms-crop-dialog').showModal();paintCrop();
 }catch(err){message(err.message,false)}
}
function drawCrop(canvas,width){
 if(!cropBitmap)return;
 const [x,y]=$('#cms-crop-ratio').value.split(':').map(Number),aspect=x/y;
 const iw=cropBitmap.width,ih=cropBitmap.height;
 let sw=iw,sh=ih;
 if(iw/ih>aspect)sw=ih*aspect;else sh=iw/aspect;
 const sx=(iw-sw)*Number($('#cms-crop-x').value)/100;
 const sy=(ih-sh)*Number($('#cms-crop-y').value)/100;
 canvas.width=Math.max(1,Math.round(width));
 canvas.height=Math.max(1,Math.round(width/aspect));
 const ctx=canvas.getContext('2d');if(!ctx)throw Error('无法初始化裁剪画布。');
 ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
 ctx.clearRect(0,0,canvas.width,canvas.height);
 ctx.drawImage(cropBitmap,sx,sy,sw,sh,0,0,canvas.width,canvas.height);
}
function paintCrop(){
 if(!cropBitmap)return;
 drawCrop($('#cms-crop-canvas'),640);
 for(const axis of ['x','y'])$('#cms-crop-'+axis+'-label').textContent=$('#cms-crop-'+axis).value+'%';
 $('#cms-crop-notice').textContent='正在预览裁剪比例；生成的新图片不会覆盖原文件。';
}
function closeCrop(){
 if($('#cms-crop-dialog').open)$('#cms-crop-dialog').close();
 if(cropBitmap&&cropBitmap.close)cropBitmap.close();
 cropBitmap=null;
}
async function saveCrop(){
 if(!cropBitmap||!can('media'))return;
 const button=$('#cms-crop-save');button.disabled=true;button.textContent='正在处理图片…';
 try{
   const canvas=document.createElement('canvas');
   let output=null;
   for(const width of [1600,1200,960]){
     drawCrop(canvas,Math.min(width,cropBitmap.width));
     const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/webp',0.82));
     if(blob&&blob.type==='image/webp'&&blob.size<=1500000){output=blob;break}
   }
   if(!output)throw Error('裁剪图片仍超过 1.5MB，请选择其他比例或使用更小的图片。');
   const file=new File([output],cropFilename+'-crop.webp',{type:'image/webp'});
   const uploaded=await uploadMedia([file]);
   if(!uploaded)throw Error('裁剪版本上传失败，请重试。');
   closeCrop();message('裁剪副本已保存，原始资源不变。');
 }catch(err){message(err.message,false)}
 finally{button.disabled=false;button.textContent='生成并保存裁剪图片'}
}
// V53.2 · Server-backed media search and revision-safe management.
const mediaWorkbench={query:'',usage:'all',fileType:'all',seo:'all',offset:0,limit:24,total:0,selected:new Set(),request:0};
function mediaFilters(){
 const p=new URLSearchParams({q:mediaWorkbench.query,usage:mediaWorkbench.usage,
  file_type:mediaWorkbench.fileType,seo:mediaWorkbench.seo,
  offset:String(mediaWorkbench.offset),limit:String(mediaWorkbench.limit)});
 return p.toString();
}
function mediaReferenceLinks(item){
 const refs=Array.isArray(item.used_by)?item.used_by:[];
 if(!refs.length)return '<p>未发现当前 CMS 草稿或已发布内容引用。</p>';
 return '<div class="cms-v532-refs">'+refs.map(ref=>
  '<a href="/admin/content?kind='+encodeURIComponent(ref.kind)+'&edit='+encodeURIComponent(ref.slug)+'" target="_blank" rel="noopener noreferrer">'
   +h(kinds[ref.kind]?.title||ref.kind)+' · '+h(ref.slug)+'</a>').join('')+'</div>';
}
// V121: derive displayed dimensions from the loaded original, not its CSS thumbnail.
function bindMediaImageQuality(grid){
 for(const card of grid.querySelectorAll('[data-media-id]')){
  const photo=card.querySelector('.cms-v532-photo img'),label=card.querySelector('[data-media-quality]');
  if(!photo||!label)continue;
  const failed=()=>{label.textContent='图片无法读取 · 请核查原文件';label.dataset.status='error'};
  const loaded=()=>{
   const w=photo.naturalWidth,h=photo.naturalHeight;
   if(!w||!h){failed();return}
   const small=w<1080||h<330;
   label.textContent=w+' × '+h+' px'+(small?' · 截图尺寸偏小':'');
   label.dataset.status=small?'warning':'ready';
  };
  photo.addEventListener('load',loaded,{once:true});
  photo.addEventListener('error',failed,{once:true});
  if(photo.complete){if(photo.naturalWidth)loaded();else if(photo.getAttribute('src'))failed()}
 }
}
function renderMediaCards(){
 const grid=$('#cms-media-grid'),items=state.mediaRecords||[];
 const visibleIds=new Set(items.filter(x=>!x.usage_count).map(x=>x.id));
 for(const id of mediaWorkbench.selected)if(!visibleIds.has(id))mediaWorkbench.selected.delete(id);
 grid.innerHTML=items.length?items.map(item=>{
  const used=Number(item.usage_count||0),isSelected=mediaWorkbench.selected.has(item.id),alt=String(item.alt_text||''),caption=String(item.caption||'');
  return '<article class="cms-v51-media-item cms-v532-media-item" data-media-id="'+h(item.id)+'">'
   +'<div class="cms-v532-photo"><img src="'+h(item.url)+'" alt="'+h(alt||item.file_name||'媒体缩略图')+'" loading="lazy">'
   +'<label class="cms-v532-select"><input type="checkbox" data-media-check="'+h(item.id)+'"'+(isSelected?' checked':'')+(used?' disabled':'')+' aria-label="选择 '+h(item.file_name)+' 以批量删除"><span>选择</span></label></div>'
   +'<strong title="'+h(item.file_name)+'">'+h(item.file_name)+'</strong>'
   +'<small>'+Math.round(Number(item.byte_size||0)/1024)+' KB · '+h(String(item.mime_type||'').replace('image/','').toUpperCase())+' · '+h(String(item.created_at||'').slice(0,10))+'</small>'
   +'<small data-media-quality aria-live="polite">图片尺寸待检测</small>'
   +(state.mediaTarget?'<button type="button" class="cms-v550-select-photo" data-v513-use-inline="'+h(item.url)+'">插入这张图片</button>'
     :state.mediaField?'<button type="button" class="cms-v550-select-photo" data-v51-use-media="'+h(item.url)+'">'+(state.mediaField==='field-gallery'?'添加这张截图':'使用这张图片')+'</button>':'')
   +'<div class="cms-v532-state"><span data-media-seo-status="'+(alt.trim()?'ready':'missing')+'">'+(alt.trim()?'已填写 ALT':'待补 ALT')+'</span><span>'+(used?'引用 '+used+' 条内容':'未引用')+'</span></div>'
   +(!alt.trim()&&can('media')?'<button type="button" class="cms-v557-alt-edit" data-v557-edit-alt="'+h(item.id)+'">补充图片 ALT</button>':'')
   +(used&&!state.mediaField&&!state.mediaTarget?'<button type="button" class="cms-v558-refs-open" data-v558-open-refs="'+h(item.id)+'">查看引用（'+used+'）</button>':'')
   +'<details class="cms-v532-details"><summary>SEO 信息与引用关系</summary><div class="cms-v532-details-body">'
   +'<label>图片 ALT（复用建议）<input data-media-alt maxlength="240" value="'+h(alt)+'" placeholder="说明图片内容，而不是堆砌关键词"></label>'
   +'<label>图片说明或来源<textarea data-media-caption maxlength="320" rows="2" placeholder="可选：图片背景和来源">'+h(caption)+'</textarea></label>'
   +(can('media')?'<button type="button" data-media-meta-save="'+h(item.id)+'">保存 SEO 资料</button>':'')
   +'<div class="cms-v532-references" tabindex="-1"><strong>当前引用（CMS 草稿与已发布内容）</strong>'+mediaReferenceLinks(item)
   +(used>20?'<p>引用数量较多，当前最多显示 20 条。</p>':'')+'</div></div></details>'
   +(can('media')?'<button type="button" data-media-crop="'+h(item.id)+'">裁剪 / 设置焦点</button>':'')
   +'<button type="button" data-v51-copy-media="'+h(item.url)+'">复制图片地址</button>'
   +(can('media')?'<button type="button" data-v51-delete-media="'+h(item.id)+'" class="cms-v51-delete"'+(used?' disabled title="被内容引用，不能删除"':'')+'>'+(used?'引用中 · 不可删除':'删除图片')+'</button>':'')
   +'</article>';
 }).join(''):'<p class="cms-loading">没有匹配的媒体。可以修改筛选条件，或上传新图片。</p>';
 bindMediaImageQuality(grid);
 const total=$('#cms-media-total');if(total)total.textContent='找到 '+mediaWorkbench.total+' 张 · 本页 '+items.length+' 张';
 const missing=items.filter(item=>!String(item.alt_text||'').trim()).length;
 const audit=$('#cms-v557-media-audit'),auditText=$('#cms-v557-alt-count'),auditButton=$('#cms-v557-show-missing');
 if(audit&&auditText&&auditButton){
  audit.hidden=Boolean(state.mediaField||state.mediaTarget);
  const inUse=items.filter(item=>Number(item.usage_count||0)>0).length;
  auditText.textContent='本页 '+missing+' 张待补 ALT · '+inUse+' 张已被引用'
   +(mediaWorkbench.seo==='missing'?' · 仅显示未填写':'');
  auditButton.textContent=mediaWorkbench.seo==='missing'?'查看全部媒体':'只看待补 ALT';
  const batch=$('#cms-v558-bulk-alt-open');
  batch.disabled=!missing||!can('media');
  batch.textContent='批量补 ALT（'+Math.min(20,missing)+'）';
 }
 const page=$('#cms-media-page');if(page)page.textContent='第 '+(Math.floor(mediaWorkbench.offset/mediaWorkbench.limit)+1)+' 页';
 const prev=$('#cms-media-prev'),next=$('#cms-media-next');
 if(prev)prev.disabled=mediaWorkbench.offset===0;
 if(next)next.disabled=mediaWorkbench.offset+mediaWorkbench.limit>=mediaWorkbench.total;
 updateMediaBulkSelection();
}
function updateMediaBulkSelection(){
 const count=mediaWorkbench.selected.size,button=$('#cms-media-bulk-delete');
 if(button){button.disabled=!count||!can('media');button.textContent='删除选中（'+count+'）'}
 const text=$('#cms-media-selected');if(text)text.textContent='已选择 '+count+' 张';
}
function hideBulkAltEditor(){
 const panel=$('#cms-v558-bulk-alt-panel');if(panel)panel.hidden=true;
}
function resetMediaFilters(){
 mediaWorkbench.offset=0;mediaWorkbench.selected.clear();hideBulkAltEditor();
}
function openBulkAltEditor(){
 if(!can('media')||state.mediaField||state.mediaTarget)return;
 const rows=(state.mediaRecords||[]).filter(item=>!String(item.alt_text||'').trim()).slice(0,20);
 if(!rows.length){message('本页图片已经全部填写了 ALT。');return}
 const root=$('#cms-v558-bulk-alt-inputs'),panel=$('#cms-v558-bulk-alt-panel');
 root.innerHTML=rows.map(item=>
  '<label class="cms-v558-alt-row"><span><strong>'+h(item.file_name)+'</strong><small>'
   +(item.usage_count?'已被 '+Number(item.usage_count)+' 条 CMS 内容引用':'尚未被 CMS 内容引用')
   +'</small></span><input type="text" data-v558-bulk-alt-id="'+h(item.id)+'" maxlength="240"'
   +' autocomplete="off" placeholder="例如：工业机器人在生产线上的操作界面" aria-label="为 '+h(item.file_name)+' 填写图片 ALT"></label>'
 ).join('');
 panel.hidden=false;
 $('#cms-v558-alt-note').textContent=rows.length+' 张可编辑；留空的图片不会提交。'
  +((state.mediaRecords||[]).filter(x=>!String(x.alt_text||'').trim()).length>20?'本批最多处理 20 张，请保存后继续。':'');
 updateBulkAltProgress();
 root.querySelector('input')?.focus({preventScroll:true});
}
function updateBulkAltProgress(){
 const inputs=Array.from(document.querySelectorAll('#cms-v558-bulk-alt-inputs [data-v558-bulk-alt-id]'));
 const done=inputs.filter(input=>input.value.trim()).length;
 $('#cms-v558-alt-progress').textContent='已填写 '+done+' / '+inputs.length+' 张';
 $('#cms-v558-alt-save').disabled=!done||!can('media');
}
async function saveBulkAlt(){
 if(!can('media')||state.mediaField||state.mediaTarget)return;
 const inputs=Array.from(document.querySelectorAll('#cms-v558-bulk-alt-inputs [data-v558-bulk-alt-id]'));
 const items=inputs.map(input=>({id:input.dataset.v558BulkAltId,alt_text:input.value.trim()}))
  .filter(item=>item.alt_text);
 if(!items.length){message('请至少填写一张图片的 ALT。',false);return}
 if(items.length>20){message('每批最多提交 20 张图片。',false);return}
 const current=new Map((state.mediaRecords||[]).map(item=>[item.id,item]));
 if(items.some(item=>!current.has(item.id)||String(current.get(item.id).alt_text||'').trim())){
  message('图片列表已经变化，请刷新后再保存。',false);return;
 }
 const save=$('#cms-v558-alt-save');save.disabled=true;
 try{
  const result=await api('/api/admin/media/bulk-alt',{method:'POST',body:JSON.stringify({items})});
  hideBulkAltEditor();
  await refreshMedia();
  message('已保存 '+result.updated+' 张图片 ALT。不会自动修改现有已发布页面。');
 }catch(e){
  $('#cms-v558-alt-note').textContent='保存未完成：'+e.message+'。请刷新图片列表后核对，已有输入仍保留。';
  message(e.message,false);
 }finally{updateBulkAltProgress()}
}
async function refreshMedia(){
 const seq=++mediaWorkbench.request;
 try{
  const res=await api('/api/admin/media?'+mediaFilters());
  if(seq!==mediaWorkbench.request)return false;
  const items=Array.isArray(res.items)?res.items:[];
  state.mediaRecords=items;
  mediaWorkbench.total=Number.isFinite(res.total)?res.total:items.length;
  // If the last image was deleted on a later page, return to the previous one.
  if(!items.length&&mediaWorkbench.total&&mediaWorkbench.offset>=mediaWorkbench.total){
   mediaWorkbench.offset=Math.max(0,mediaWorkbench.offset-mediaWorkbench.limit);
   return refreshMedia();
  }
  $('#cms-media-status').textContent=mediaWorkbench.total?'已加载 '+mediaWorkbench.total+' 张符合条件的图片。':'媒体库暂无图片或没有匹配结果 · 可上传 JPG、PNG 或 WebP。';
  renderMediaCards();return true;
 }catch(e){
  if(seq!==mediaWorkbench.request)return false;
  $('#cms-media-status').textContent='媒体列表加载失败：'+e.message;
  message(e.message,false);return false
 }
}
function applyMediaSeoDefaults(container,url){
 const record=(state.mediaRecords||[]).find(x=>x.url===url);
 if(!record||!container)return;
 const alt=container.querySelector('[data-block-alt]'),caption=container.querySelector('[data-block-caption]');
 if(alt&&!alt.value.trim())alt.value=record.alt_text||'';
 if(caption&&!caption.value.trim())caption.value=record.caption||'';
}
async function saveMediaSeo(button){
 if(!can('media'))return;
 const card=button.closest('[data-media-id]'),id=card?.dataset.mediaId;
 if(!id)return;
 const alt_text=card.querySelector('[data-media-alt]').value.trim(),
  caption=card.querySelector('[data-media-caption]').value.trim();
 button.disabled=true;
 try{
  await api('/api/admin/media/'+id+'/metadata',{method:'PUT',body:JSON.stringify({alt_text,caption})});
  message('图片 SEO 资料已保存。已发布文章中的 ALT 不会被自动修改。');
  await refreshMedia();
 }catch(e){$('#cms-media-status').textContent='SEO 资料保存失败：'+e.message;message(e.message,false)}
 finally{button.disabled=false}
}
async function bulkDeleteMedia(){
 if(!can('media')||!mediaWorkbench.selected.size)return;
 const ids=[...mediaWorkbench.selected];
 if(ids.length>20){message('每次最多删除 20 张图片。',false);return}
 const used=ids.filter(id=>(state.mediaRecords||[]).find(item=>item.id===id)?.usage_count);
 if(used.length){message('当前选择含有引用中的图片，已取消操作。',false);return}
 if(!confirm('确定永久删除选中的 '+ids.length+' 张未引用图片？此操作无法撤销，服务端会再次校验所有引用。'))return;
 const button=$('#cms-media-bulk-delete');button.disabled=true;
 try{
  const result=await api('/api/admin/media/bulk-delete',{method:'POST',body:JSON.stringify({ids})});
  mediaWorkbench.selected.clear();
  await refreshMedia();
  message('已安全删除 '+result.deleted+' 张未引用图片。');
 }catch(e){$('#cms-media-status').textContent='批量删除失败：'+e.message;message(e.message,false)}
 finally{updateMediaBulkSelection()}
}
// V51.6 · Optimize oversized images locally; never upload unsupported content.
async function optimizeMediaFile(original){
 if(!['image/jpeg','image/png','image/webp'].includes(original.type))
   throw Error(original.name+'：仅支持 JPG、PNG 或 WebP。');
 if(original.size<=1500000)return original;
 if(original.size>12000000)throw Error(original.name+'：原始图片不能超过 12MB。');
 if(typeof createImageBitmap!=='function')throw Error('当前浏览器不支持自动压缩，请先将图片压缩到 1.5MB 以下。');
 const bitmap=await createImageBitmap(original);
 try{
   const canvas=document.createElement('canvas');
   const context=canvas.getContext('2d',{alpha:true});
   if(!context)throw Error('浏览器无法创建图片压缩画布。');
   for(const limit of [2400,1800,1400,1100]){
     const factor=Math.min(1,limit/Math.max(bitmap.width,bitmap.height));
     canvas.width=Math.max(1,Math.round(bitmap.width*factor));
     canvas.height=Math.max(1,Math.round(bitmap.height*factor));
     context.clearRect(0,0,canvas.width,canvas.height);
     context.drawImage(bitmap,0,0,canvas.width,canvas.height);
     for(const quality of [0.86,0.74,0.62]){
       const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/webp',quality));
       if(blob&&blob.type==='image/webp'&&blob.size>0&&blob.size<=1500000)
         return new File([blob],(original.name.slice(0,original.name.lastIndexOf('.'))||'atlas-image')+'.webp',{type:'image/webp'});
     }
   }
   throw Error(original.name+'：图片优化后仍超过 1.5MB，请使用更小的图片。');
 }finally{if(typeof bitmap.close==='function')bitmap.close()}
}
async function uploadMedia(files){
 if(mode!=='admin'||!can('media')){message('没有上传图片权限',false);return 0}
 const batch=Array.from(files||[]).slice(0,10);
 if(!batch.length)return 0;
 const picker=$('#cms-media-select'),dropzone=$('#cms-media-drop');
 picker.disabled=true;dropzone.disabled=true;
 let uploaded=0,failed=0,lastUrl='',uploadedUrls=[];
 for(const original of batch){
   try{
     $('#cms-media-status').textContent='正在处理 '+original.name;
     const file=await optimizeMediaFile(original);
     $('#cms-media-status').textContent='正在上传 '+file.name+'（'+Math.round(file.size/1024)+' KB）';
     const base64=await new Promise((resolve,reject)=>{
       const reader=new FileReader();reader.onerror=()=>reject(Error('文件读取失败'));
       reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.readAsDataURL(file);
     });
     const saved=await api('/api/admin/media',{method:'POST',body:JSON.stringify({name:file.name,mime:file.type,content:base64,reuse_identical:true})});
     lastUrl=saved.url||'';
     if(lastUrl&&!uploadedUrls.includes(lastUrl))uploadedUrls.push(lastUrl);
     uploaded++;
     const q=saved.quality;
     const dimensions=q&&q.width&&q.height?' · '+q.width+' × '+q.height+' px':'';
     const small=Array.isArray(q?.warnings)&&q.warnings.includes('low_pixels');
     message((saved.reused?'已复用相同图片：':file!==original?'已优化并上传：':'媒体已保存：')+file.name+dimensions+(small?' · 截图尺寸偏小，建议核对用途':''));
   }catch(err){failed++;console.error('[CMS] media upload failed',err);message(original.name+' 上传失败：'+err.message,false)}
 }
 picker.disabled=false;dropzone.disabled=false;
 const refreshed=await refreshMedia();
 $('#cms-media-status').textContent='上传完成：成功 '+uploaded+' 张'+(failed?'，失败 '+failed+' 张，请检查文件格式及权限。':'。图片已保存到媒体库。')+(refreshed?'':'（列表刷新失败，请稍后重试）');
 if(uploadedUrls.length&&state.mediaField==='field-gallery'){
   state.mediaField=null;$('#cms-media-dialog').close();addGalleryImages(uploadedUrls);return uploaded;
 }
 if(uploaded===1&&lastUrl&&state.mediaField){
   const target=document.getElementById(state.mediaField);
   if(target){const pageImage=state.mediaField==='cms-page-seo-image';target.value=lastUrl;state.mediaField=null;$('#cms-media-dialog').close();if(pageImage){siteSeoDirty=true;previewSiteSeo();message('已选择分享图片，请保存 SEO 草稿')}else{markDraftDirty();syncSiteImage();refreshArticlePreview();refreshSeoSnippet();message('图片已关联到当前字段，请保存草稿')}}
 }
 if(uploaded===1&&lastUrl&&state.mediaTarget){
   const target=state.mediaTarget.querySelector('[data-block-image],[data-v513-image]');
   if(target){target.value=lastUrl;applyMediaSeoDefaults(state.mediaTarget,lastUrl);state.mediaTarget=null;$('#cms-media-dialog').close();markDraftDirty();refreshArticlePreview();refreshArticleHealth();message('图片已插入正文，记得保存草稿')}
 }
 return uploaded;
}

// V51.5 · Manage article categories separately from individual articles.
async function loadCmsTaxonomy(){
 if(mode!=='admin')return;
 const [taxonomy,categories,tags]=await Promise.all([
   api('/api/admin/content/taxonomy'),api('/api/admin/categories'),api('/api/admin/tags')
 ]);
 state.taxonomy=taxonomy.categories||{};
 state.moduleCategoryDictionary=taxonomy.module_category_dictionary||{groups:[]};
 state.tagSuggestions=taxonomy.article_tags||[];
 state.categoryRecords=categories.items||[];
 state.tagRecords=tags.items||[];
}
function refreshEditorCategoryChoices(){
 const select=$('#field-category');
 if(state.kind!=='article'||!select||select.tagName!=='SELECT')return;
 const selected=select.value;
 select.innerHTML='<option value="">选择文章分类</option>'
  +(selected&&!state.categoryRecords.some(x=>x.id===selected)?'<option value="'+h(selected)+'" selected>'+h(selected)+'（待核对）</option>':'')
  +state.categoryRecords.map(x=>'<option value="'+h(x.id)+'"'+(selected===x.id?' selected':'')+'>'+h(x.name)+' · '+h(x.id)+'</option>').join('');
}
function drawCategories(){
 const root=$('#cms-v515-category-items');
 if(!root)return;
 root.innerHTML=state.categoryRecords.length?state.categoryRecords.map(cat=>
   '<button type="button" data-v515-pick="'+h(cat.id)+'" class="cms-v515-category">'
   +'<span><strong>'+h(cat.name)+'</strong><small>'+h(cat.id)+' · '+h(cat.description||'暂无分类说明')+'</small></span>'
   +'<span class="cms-v515-usage">'+cat.usage+' 篇</span></button>').join('')
   :'<p class="cms-loading">暂无分类，请新建。</p>';
}
function chooseCategory(id=null){
 const item=state.categoryRecords.find(x=>x.id===id);
 state.categoryEditing=item?item.id:null;
 $('#cms-v515-id').value=item?.id||'';
 $('#cms-v515-name').value=item?.name||'';
 $('#cms-v515-description').value=item?.description||'';
 $('#cms-v515-id').readOnly=Boolean(item);
 $('#cms-v515-form-title').textContent=item?'EDIT CATEGORY':'NEW CATEGORY';
 $('#cms-v515-save').textContent=item?'保存修改':'创建分类';
 $('#cms-v515-delete').hidden=!item;
 $('#cms-v515-info').textContent=item
   ?'被 '+item.usage+' 篇文章使用 · '+(item.source==='repository'?'原始分类':'CMS 分类')
   :'分类 ID 创建后不可更改；新分类会同步到前台资讯筛选。';
 $$('#cms-v515-category-items [data-v515-pick]').forEach(button=>{
   button.classList.toggle('active',button.dataset.v515Pick===id);
   button.setAttribute('aria-pressed',String(button.dataset.v515Pick===id));
 });
}
async function openCategoryManager(){
 if(mode!=='admin')return;
 $('#cms-categories-dialog').showModal();
 try{await loadCmsTaxonomy();drawCategories();chooseCategory(state.categoryEditing)}
 catch(err){message(err.message,false);$('#cms-v515-category-items').textContent='读取分类失败：'+err.message}
}
async function syncCategoryUpdates(){
 await loadCmsTaxonomy();drawCategories();refreshEditorCategoryChoices();
}
async function saveCategory(event){
 event.preventDefault();if(mode!=='admin'||state.busy)return;
 const id=$('#cms-v515-id').value.trim(),name=$('#cms-v515-name').value.trim();
 const description=$('#cms-v515-description').value.trim();
 if(!/^[a-z0-9][a-z0-9-]{1,47}$/.test(id)||!name){message('请填写有效的分类 ID 和显示名称',false);return}
 const editing=state.categoryEditing;
 $('#cms-v515-save').disabled=true;
 try{
   await api(editing?'/api/admin/categories/'+encodeURIComponent(editing):'/api/admin/categories',{
     method:editing?'PUT':'POST',body:JSON.stringify({id,name,description})
   });
   await syncCategoryUpdates();chooseCategory(id);
   message(editing?'分类修改已同步到前台':'分类创建成功');
 }catch(err){message(err.message,false)}
 finally{$('#cms-v515-save').disabled=false}
}
async function deleteCategory(){
 const id=state.categoryEditing;if(mode!=='admin'||!id)return;
 const cat=state.categoryRecords.find(x=>x.id===id);
 if(!confirm('确认删除分类「'+(cat?.name||id)+'」？仍被文章引用时无法删除。'))return;
 $('#cms-v515-delete').disabled=true;
 try{
   await api('/api/admin/categories/'+encodeURIComponent(id),{method:'DELETE'});
   state.categoryEditing=null;await syncCategoryUpdates();chooseCategory();
   message('分类已删除');
 }catch(err){message(err.message,false)}
 finally{$('#cms-v515-delete').disabled=false}
}

function paintSuggestedTags(){
 const box=$('.cms-v512-suggestions');
 if(!box)return;
 box.innerHTML='<span>常用标签</span>'
  +(state.tagSuggestions.length?state.tagSuggestions.slice(0,18).map(name=>
    '<button type="button" data-v512-tag="'+h(name)+'">'+h(name)+'</button>').join('')
  :'<small>暂无标签，点击顶部「标签管理」创建</small>');
}
function drawTags(){
 const box=$('#cms-tag-items');if(!box)return;
 const q=state.tagSearch.toLowerCase().trim();
 const items=state.tagRecords.filter(x=>!q||(x.name+' '+x.description).toLowerCase().includes(q));
 box.innerHTML=items.length?items.map(x=>
   '<button type="button" class="cms-v515-category cms-v513-tag-item" data-v513-tag="'+h(x.name)+'">'
   +'<span><strong>'+h(x.name)+'</strong><small>'+h(x.description||'尚无运营说明')+'</small></span>'
   +'<span class="cms-v515-usage">'+x.usage+' 篇</span></button>').join('')
   :'<p class="cms-loading">尚无标签，或搜索无结果。</p>';
 $$('#cms-tag-items [data-v513-tag]').forEach(button=>{
   const selected=button.dataset.v513Tag===state.tagEditing;
   button.classList.toggle('active',selected);
   button.setAttribute('aria-pressed',String(selected));
 });
}
function chooseTag(name=null){
 const selected=state.tagRecords.find(x=>x.name===name);
 state.tagEditing=selected?.name||null;
 $('#cms-tag-name').value=selected?.name||'';
 $('#cms-tag-description').value=selected?.description||'';
 $('#cms-tag-name').readOnly=Boolean(selected);
 $('#cms-tag-form-title').textContent=selected?'EDIT TAG':'NEW TAG';
 $('#cms-tag-save').textContent=selected?'保存标签说明':'创建标签';
 $('#cms-tag-delete').hidden=!selected;
 $('#cms-tag-info').textContent=selected
  ?'目前有 '+selected.usage+' 篇内容引用 · '+(selected.source==='content'?'收录内容标签':'后台管理标签')
  :'创建标签后可在文章编辑区快速添加；名称不可直接重命名。';
 drawTags();
}
async function openTagManager(){
 if(mode!=='admin')return;
 $('#cms-tags-dialog').showModal();
 try{await loadCmsTaxonomy();drawTags();chooseTag(state.tagEditing)}
 catch(e){message(e.message,false);$('#cms-tag-items').textContent='标签读取失败：'+e.message}
}
async function refreshTagsAfterEdit(){
 await loadCmsTaxonomy();drawTags();paintSuggestedTags();
}
async function saveTag(e){
 e.preventDefault();if(mode!=='admin'||state.busy)return;
 const name=$('#cms-tag-name').value.trim(),description=$('#cms-tag-description').value.trim();
 if(!name||name.length>32||/[<>]/.test(name)){message('标签名称不合法',false);return}
 $('#cms-tag-save').disabled=true;
 try{
   const editing=state.tagEditing;
   await api(editing?'/api/admin/tags/'+encodeURIComponent(editing):'/api/admin/tags',{
     method:editing?'PUT':'POST',body:JSON.stringify({name,description})
   });
   await refreshTagsAfterEdit();chooseTag(name);
   message(editing?'标签说明已更新':'标签创建成功');
 }catch(err){message(err.message,false)}
 finally{$('#cms-tag-save').disabled=false}
}
async function deleteTag(){
 const name=state.tagEditing;if(!name||mode!=='admin')return;
 const tag=state.tagRecords.find(t=>t.name===name);
 if(!confirm('删除标签「'+name+'」？仍被 '+(tag?.usage||0)+' 篇文章引用的标签不可删除。'))return;
 $('#cms-tag-delete').disabled=true;
 try{
   await api('/api/admin/tags/'+encodeURIComponent(name),{method:'DELETE'});
   state.tagEditing=null;await refreshTagsAfterEdit();chooseTag();
   message('标签已删除');
 }catch(err){message(err.message,false)}
 finally{$('#cms-tag-delete').disabled=false}
}
// V51.14 · Schedule queue and owner-controlled editorial permissions.
function datetimeLocal(iso){
 const d=new Date(iso);if(!Number.isFinite(d.valueOf()))return '';
 const pad=x=>String(x).padStart(2,'0');
 return d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate())+'T'+pad(d.getHours())+':'+pad(d.getMinutes());
}
function formatScheduleTime(iso){
 const date=new Date(iso);
 if(!Number.isFinite(date.valueOf()))return '时间未知';
 return date.toLocaleString('zh-CN',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false});
}
function syncScheduleEditor(item){
 const input=$('#cms-schedule-local');if(!input)return;
 input.min=datetimeLocal(new Date(Date.now()+61000).toISOString());
 if(item.schedule?.status==='pending')input.value=datetimeLocal(item.schedule.publish_at);
}
function focusReviewSchedule(){
 if(!can('review')||state.selected?.status!=='review')return;
 setEditorTab('review');
 const schedule=$('#cms-editor-body .cms-review-schedule');
 if(!schedule)return;
 schedule.open=true;
 const input=$('#cms-schedule-local');
 if(input){input.scrollIntoView({block:'nearest'});input.focus({preventScroll:true})}
}
async function openItemCalendar(){
 if(!can('view')||!state.selected)return;
 const publishAt=state.selected.schedule?.publish_at;
 if(!publishAt){message('这条内容尚未安排发布日期。',false);return}
 const date=new Date(publishAt);
 if(!Number.isFinite(date.getTime())){message('日期无效，请刷新内容后再查看日历。',false);return}
 calendarCursor=new Date(date.getFullYear(),date.getMonth(),date.getDate());
 $('#cms-calendar-status').value='pending';
 await openScheduleQueue();
}
async function saveSchedule(){
 if(!can('review')||state.busy||!state.selected)return;
 const item=state.selected;
 if(state.dirty||autosavePaused){message('需要先完成草稿保存才能设置发布排期。',false);return}
 if(item.status!=='review'){message('只有待审核内容可安排发布。',false);return}
 const input=$('#cms-schedule-local');
 if(!input?.value){message('请先选择发布的本地日期和时间。',false);return}
 const date=new Date(input.value);
 if(!Number.isFinite(date.getTime())){message('发布时间无效。',false);return}
 btnDisable(true);
 try{
   const schedule=await api('/api/admin/content/'+item.kind+'/'+item.slug+'/schedule',{
     method:'POST',body:JSON.stringify({expected_revision:item.revision,publish_at:date.toISOString()})});
   item.schedule={...schedule,revision:item.revision};
   renderForm(item);syncScheduleEditor(item);
   message('发布排期已保存 · '+formatScheduleTime(schedule.publish_at)+'（本地时间）');
 }catch(e){message(e.message,false)}
 finally{btnDisable(false)}
}
async function cancelSchedule(){
 if(!can('review')||state.busy||!state.selected)return;
 const item=state.selected;
 if(!confirm('确定取消当前待发布排期？已审核的草稿仍保留。'))return;
 btnDisable(true);
 try{
   await api('/api/admin/content/'+item.kind+'/'+item.slug+'/schedule',{method:'DELETE'});
   item.schedule={...item.schedule,status:'cancelled'};
   renderForm(item);
   message('已取消发布排期');
 }catch(e){message(e.message,false)}
 finally{btnDisable(false)}
}
// V51.18 · Month/week editorial calendar with accessible move controls.
let calendarCursor=new Date(),calendarView='month';
function calendarDateKey(d){
 const pad=n=>String(n).padStart(2,'0');
 return d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate());
}
function scheduleIssue(item,now=Date.now()){
 if(['stale','failed'].includes(item.status))return item.status==='stale'
  ?'排期版本失效，请重新确认内容版本后预约。'
  :'自动发布检查失败，请核对内容和图片，再重新预约。';
 if(item.status!=='pending')return '';
 if(Number.isFinite(Number(item.current_revision))&&item.current_revision!=null&&Number(item.current_revision)!==Number(item.revision))
  return '排期版本与当前内容不一致，请重新确认审核版本。';
 const at=Date.parse(item.publish_at);
 if(Number.isFinite(at)&&at<=now)return '计划时间已到，尚未确认发布；请刷新排期核对实际状态。';
 return '';
}
function calendarVisibleRows(){
 const status=$('#cms-calendar-status')?.value||'all';
 return state.scheduleItems.filter(item=>status==='all'||(status==='attention'?Boolean(scheduleIssue(item)):item.status===status));
}
function paintScheduleSummary(){
 const root=$('#cms-v556-schedule-summary');if(!root)return;
 const counts={pending:0,published:0,failed:0,stale:0};
 state.scheduleItems.forEach(item=>{if(Object.hasOwn(counts,item.status))counts[item.status]++});
 const attention=state.scheduleItems.filter(item=>scheduleIssue(item)).length;
 const now=Date.now();
 const nextDay=state.scheduleItems.filter(item=>item.status==='pending'&&!scheduleIssue(item)&&Date.parse(item.publish_at)>now&&Date.parse(item.publish_at)<=now+86400000).length;
 root.innerHTML='<button type="button" data-v556-schedule-filter="pending" aria-pressed="'+String($('#cms-calendar-status').value==='pending')+'"><strong>'+counts.pending+'</strong><span>待发布</span></button>'
  +'<button type="button" data-v556-schedule-filter="published" aria-pressed="'+String($('#cms-calendar-status').value==='published')+'"><strong>'+counts.published+'</strong><span>已发布</span></button>'
  +'<button type="button" data-v556-schedule-filter="attention" aria-pressed="'+String($('#cms-calendar-status').value==='attention')+'"'+(!attention?' disabled':'')+'><strong>'+attention+'</strong><span>需处理</span></button>';
 const hint=$('#cms-v557-schedule-alert');
 if(hint){
  hint.hidden=!attention&&!nextDay;
  hint.textContent=(attention?'有 '+attention+' 条排期需要核对；点击“需处理”集中查看。':'')
   +(attention&&nextDay?' ':'')+(nextDay?'未来 24 小时内有 '+nextDay+' 条计划发布。':'')
   +' 排期到期检查依赖服务器请求，刷新可核对最新状态。';
 }
}
function calendarStart(){
 const d=calendarView==='month'
   ?new Date(calendarCursor.getFullYear(),calendarCursor.getMonth(),1)
   :new Date(calendarCursor.getFullYear(),calendarCursor.getMonth(),calendarCursor.getDate());
 d.setDate(d.getDate()-(d.getDay()+6)%7);
 return d;
}
function paintCalendar(){
 const root=$('#cms-calendar-grid');if(!root)return;
 const start=calendarStart(),days=calendarView==='month'?42:7;
 const today=calendarDateKey(new Date()),dateRows=new Map();
 for(const item of calendarVisibleRows()){
   const date=new Date(item.publish_at);if(!Number.isFinite(date.getTime()))continue;
   const key=calendarDateKey(date);
   if(!dateRows.has(key))dateRows.set(key,[]);
   dateRows.get(key).push(item)
 }
 $('#cms-calendar-label').textContent=calendarView==='month'
   ?calendarCursor.getFullYear()+'年 '+(calendarCursor.getMonth()+1)+'月'
   :calendarDateKey(start)+' – '+calendarDateKey(new Date(start.getFullYear(),start.getMonth(),start.getDate()+6));
 $$('[data-cal-view]').forEach(btn=>btn.setAttribute('aria-pressed',String(btn.dataset.calView===calendarView)));
 root.dataset.calendarView=calendarView;
 const statusLabels={pending:'待发布',published:'已发布',failed:'发布失败',stale:'版本失效',cancelled:'已取消'};
 root.innerHTML=Array.from({length:days},(_,i)=>{
   const date=new Date(start.getFullYear(),start.getMonth(),start.getDate()+i);
   const key=calendarDateKey(date),items=dateRows.get(key)||[];
   const outside=calendarView==='month'&&date.getMonth()!==calendarCursor.getMonth();
   const entries=items.slice(0,4).map(item=>{
     const draggable=can('review')&&item.status==='pending'&&item.current_revision===item.revision;
     return '<button type="button" class="cms-calendar-event" data-calendar-status="'+h(item.status)+'"'
       +' data-v514-schedule-open="'+h(item.kind)+':'+h(item.slug)+'"'
       +(draggable?' draggable="true" data-cal-drag="'+h(item.kind)+':'+h(item.slug)+'"':'')
       +' title="'+h(item.slug)+' · '+h(statusLabels[item.status]||item.status)+'">'
       +'<span>'+h(item.slug)+'</span><small>'+h(new Date(item.publish_at).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'}))+'</small></button>'
   }).join('');
   return '<div role="gridcell" class="cms-calendar-day'+(outside?' outside':'')+(key===today?' today':'')+'" data-cal-date="'+key+'">'
     +'<div class="cms-calendar-day-head"><time datetime="'+key+'">'+date.getDate()+'</time>'
     +(items.length?'<span>'+items.length+' 项</span>':'')+'</div><div class="cms-calendar-events">'
     +entries+(items.length>4?'<small>另有 '+(items.length-4)+' 项，查看明细</small>':'')
     +'</div></div>';
 }).join('');
}
function shiftCalendar(delta){
 if(calendarView==='month')calendarCursor=new Date(calendarCursor.getFullYear(),calendarCursor.getMonth()+delta,1);
 else calendarCursor=new Date(calendarCursor.getFullYear(),calendarCursor.getMonth(),calendarCursor.getDate()+delta*7);
 paintCalendar();
}
function installCalendarDrag(){
 const root=$('#cms-calendar-grid');let current=null;
 root.addEventListener('dragstart',e=>{
   const source=e.target.closest('[data-cal-drag]');
   if(!source||!can('review'))return;
   current=source.dataset.calDrag;
   if(e.dataTransfer){e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',current)}
 });
 root.addEventListener('dragover',e=>{
   const day=e.target.closest('[data-cal-date]');
   if(!day||!current||!can('review'))return;
   e.preventDefault();if(e.dataTransfer)e.dataTransfer.dropEffect='move';
 });
 root.addEventListener('drop',async e=>{
   const day=e.target.closest('[data-cal-date]'),name=current;current=null;
   if(!day||!name||!can('review'))return;
   e.preventDefault();
   const [kind,slug]=name.split(':');
   const item=state.scheduleItems.find(x=>x.kind===kind&&x.slug===slug);
   if(!item||item.status!=='pending'||item.current_revision!==item.revision){
      message('排期版本已更新，请刷新后再调整。',false);return
   }
   const old=new Date(item.publish_at);
   const local=calendarDateKey(old),newDay=day.dataset.calDate;
   if(local===newDay)return;
   const hour=String(old.getHours()).padStart(2,'0'),minute=String(old.getMinutes()).padStart(2,'0');
   const adjusted=new Date(newDay+'T'+hour+':'+minute+':00');
   if(!Number.isFinite(adjusted.getTime())||adjusted.getTime()<Date.now()+65000){
     message('请选择至少 1 分钟后的日期。',false);return
   }
   if(!confirm('将「'+slug+'」的发布日期调整为 '+newDay+' '+hour+':'+minute+'？'))return;
   try{
     await api('/api/admin/content/'+kind+'/'+slug+'/schedule',{
       method:'POST',body:JSON.stringify({expected_revision:item.revision,publish_at:adjusted.toISOString()})});
     await refreshSchedules();message('发布日期已调整');
   }catch(err){message(err.message,false)}
 });
 root.addEventListener('dragend',()=>{current=null});
}
function paintScheduleQueue(){
 const box=$('#cms-schedule-items');
 const rows=calendarVisibleRows();
 paintScheduleSummary();
 $('#cms-schedule-count').textContent=rows.length+' 条排期记录';
 const labels={pending:'等待发布',published:'按计划发布',cancelled:'已取消',stale:'版本已失效',failed:'校验失败'};
 box.innerHTML=rows.length?rows.map(item=>{
   const issue=scheduleIssue(item),canResolve=Boolean(issue)&&can('review');
   const label=issue&&item.status==='pending'?'待核对':labels[item.status]||item.status;
   return '<div class="cms-v514-schedule-item'+(issue?' cms-v557-schedule-issue':'')+'" role="listitem"><div class="cms-v514-schedule-item-top">'
    +'<strong>'+h(item.slug)+'</strong><span data-schedule-status="'+h(item.status)+'">'+h(label)+'</span></div>'
    +'<p>'+h(kinds[item.kind]?.title||item.kind)+' · '+h(formatScheduleTime(item.publish_at))+'（本地） · v'+item.revision+'</p>'
    +(item.error?'<small>'+h(item.error)+'</small>':'')
    +(issue?'<p class="cms-v557-schedule-help" role="note">'+h(issue)+'</p>':'')
    +'<button type="button" data-v514-schedule-open="'+h(item.kind)+':'+h(item.slug)+'"'
    +(canResolve?' data-v557-schedule-resolve="true"':'')+'>'+(canResolve?'处理此排期':'打开内容')+'</button></div>';
 }).join('')
    :'<p class="cms-loading">暂无符合条件的排期。可调整筛选或刷新检查发布状态。</p>';
}
async function refreshSchedules(){
 if(mode!=='admin'||!can('view'))return;
 try{
   const res=await api('/api/admin/schedules');
   state.scheduleItems=res.items||[];
   paintScheduleQueue();
   paintCalendar();
   $('#cms-schedule-note').textContent=res.execution_note||'到期检查随公开目录访问执行。';
 }catch(e){$('#cms-schedule-items').innerHTML='<div class="cms-error">'+h(e.message)+'</div>'}
}
// V53.0 — One cross-category review inbox instead of reviewing one hidden filter at a time.
async function refreshReviewQueue(){
 if(!can('view'))return;
 const status=$('#cms-review-queue-status'),root=$('#cms-review-queue');
 status.textContent='正在读取四类内容的待审核稿…';
 root.innerHTML='<p class="cms-loading">读取中…</p>';
 const types=Object.keys(kinds);
 const settled=await Promise.allSettled(types.map(kind=>api('/api/admin/content?kind='+kind)));
 const pending=[],failures=[],counts={};
 settled.forEach((out,i)=>{
  const kind=types[i];
  if(out.status!=='fulfilled'||!Array.isArray(out.value?.items)){failures.push(kinds[kind].title);return}
  const entries=out.value.items.filter(x=>x.status==='review');
  counts[kind]=entries.length;
  entries.forEach(item=>pending.push({...item,kind}));
 });
 pending.sort((a,b)=>String(b.updated_at||b.updatedAt||'').localeCompare(String(a.updated_at||a.updatedAt||''),'zh'));
 const count=$('#cms-review-total');
 if(count){count.textContent=String(pending.length);count.hidden=!pending.length}
 status.dataset.state=failures.length?'warning':'ready';
 if(failures.length){
   status.textContent='部分栏目读取失败：'+failures.join('、')+'。已读取 '+pending.length+' 条待审核内容，请刷新后再核对。';
 }else{
   status.innerHTML='<strong>待审核 '+pending.length+' 条</strong>'
     +'<span>网站 '+(counts.site||0)+' · 模块 '+(counts.module||0)+' · 模式 '+(counts.pattern||0)+' · 文章 '+(counts.article||0)+'</span>';
 }
 root.innerHTML=pending.length?pending.map(item=>
  '<article class="cms-v530-review-row"><div><span>'+h(kinds[item.kind].title)+'</span>'
   +'<strong>'+h(item.label||item.slug)+'</strong><small>待审核 · v'+h(item.revision??0)+' · '+h(item.slug)+'</small></div>'
   +'<button type="button" data-review-open-kind="'+h(item.kind)+'" data-review-open-slug="'+h(item.slug)+'" aria-label="查看 '+h(item.label||item.slug)+' 的审核变更">'+(can('review')?'查看并审核':'查看审核进度')+'</button></article>').join('')
  :'<p class="cms-v530-review-empty">'+(failures.length?'已读取的栏目暂无待审核稿，其他栏目尚未成功读取。':'目前没有待审核内容，可以继续编辑或计划发布。')+'</p>';
}
async function openReviewQueue(){
 if(!can('view')){message('当前账号没有内容查看权限。',false);return}
 markWorkspace('review');
 const dialog=$('#cms-review-dialog');
 if(!dialog.open)dialog.showModal();
 closeMobile();
 try{await refreshReviewQueue()}catch(e){
  $('#cms-review-queue-status').textContent='审核队列读取失败，请点击刷新重试。';
  $('#cms-review-queue').textContent=e.message;
 }
}
// V57 · A compact SEO editor for homepage and four public catalog entry pages.
let siteSeoPages=[],siteSeoDirty=false,siteSeoBusy=false,siteSeoLast='home';
function selectedSiteSeo(){return siteSeoPages.find(x=>x.page===$('#cms-page-seo-page')?.value)}
function previewSiteSeo(){
 const item=selectedSiteSeo();if(!item)return;
 const title=$('#cms-page-seo-title').value.trim()||item.default_title;
 const desc=$('#cms-page-seo-desc').value.trim()||item.default_description;
 const suffix=title.startsWith('B2BVisly')?'':' · B2BVisly';
 $('#cms-page-seo-preview-url').textContent=location.host+(item.page==='home'?'/':'/'+item.page);
 $('#cms-page-seo-preview-title').textContent=title+suffix;
 $('#cms-page-seo-preview-desc').textContent=desc;
 const warnings=[];
 if(title.length>70)warnings.push('标题较长');
 if(desc.length<35)warnings.push('描述可以更具体');
 if(desc.length>170)warnings.push('描述较长');
 $('#cms-page-seo-preview-warnings').textContent='标题 '+title.length+' 字 · 描述 '+desc.length+' 字'+(warnings.length?' · '+warnings.join('、'):' · 基础检查通过');
}
function renderSiteSeo(){
 const item=selectedSiteSeo();if(!item)return;
 siteSeoLast=item.page;siteSeoDirty=false;
 const p=item.payload||{};
 for(const [field,value] of [['title',p.seo_title||''],['desc',p.seo_description||''],['keywords',p.seo_keywords||''],['image',p.seo_image||'']]){
  $('#cms-page-seo-'+field).value=value;
  $('#cms-page-seo-'+field).disabled=!can('edit');
 }
 $('#cms-page-seo-title').placeholder=item.default_title;
 $('#cms-page-seo-desc').placeholder=item.default_description;
 const labels={default:'使用系统默认 SEO',draft:'草稿（未公开）',review:'待审核（未公开）',published:'已发布（修改需重新审核）'};
 $('#cms-page-seo-state').textContent=labels[item.status]||item.status;
 $('#cms-page-seo-save').hidden=!can('edit');
 $('#cms-page-seo-submit').hidden=!can('edit')||item.status!=='draft';
 $('#cms-page-seo-publish').hidden=!can('review')||item.status!=='review';
 $('#cms-page-seo-reject').hidden=!can('review')||item.status!=='review';
 $('#cms-page-seo-pick-image').hidden=!can('edit')||!can('media');
 $('#cms-page-seo-clear-image').hidden=!can('edit');
 previewSiteSeo();
}
async function refreshSiteSeo(){
 const key=$('#cms-page-seo-page').value;
 const data=await api('/api/admin/seo/pages');
 siteSeoPages=data.pages||[];
 if(siteSeoPages.some(x=>x.page===key))$('#cms-page-seo-page').value=key;
 renderSiteSeo();
}
async function openSiteSeo(){
 if(!can('view'))return;
 if(state.dirty){message('请先保存或放弃当前内容草稿。',false);return}
 if($('#cms-settings-dialog').open)$('#cms-settings-dialog').close();
 const modal=$('#cms-page-seo-dialog');if(!modal.open)modal.showModal();
 markWorkspace('settings');closeMobile();
 $('#cms-page-seo-state').textContent='正在读取设置…';
 try{await refreshSiteSeo()}catch(e){$('#cms-page-seo-state').textContent='加载失败：'+e.message;message(e.message,false)}
}
async function updateSiteSeo(action){
 if(siteSeoBusy)return;
 const item=selectedSiteSeo();if(!item)return;
 if(action!=='save'&&siteSeoDirty){message('请先保存当前修改，再执行审核操作。',false);return}
 siteSeoBusy=true;
 for(const id of ['save','submit','publish','reject','refresh'])$('#cms-page-seo-'+id).disabled=true;
 try{
  const path='/api/admin/seo/pages/'+encodeURIComponent(item.page);
  const payload=action==='save'
   ?{expected_revision:item.revision,payload:{
     seo_title:$('#cms-page-seo-title').value,
     seo_description:$('#cms-page-seo-desc').value,
     seo_keywords:$('#cms-page-seo-keywords').value,
     seo_image:$('#cms-page-seo-image').value}}
   :{expected_revision:item.revision};
  await api(path+(action==='save'?'':'/'+action),{method:action==='save'?'PUT':'POST',body:JSON.stringify(payload)});
  await refreshSiteSeo();
  message(({save:'SEO 草稿已保存（尚未公开）',submit:'SEO 设置已提交审核',publish:'SEO 设置已正式发布',reject:'SEO 设置已退回草稿'})[action]);
 }catch(e){$('#cms-page-seo-state').textContent='操作失败：'+e.message;message(e.message,false)}
 finally{siteSeoBusy=false;for(const id of ['save','submit','publish','reject','refresh'])$('#cms-page-seo-'+id).disabled=false}
}

async function openSettingsHub(){
 if(!can('view')){message('当前账号没有查看设置的权限。',false);return}
 markWorkspace('settings');
 const dialog=$('#cms-settings-dialog');if(!dialog.open)dialog.showModal();
 closeMobile();
}
async function openReviewRecord(kind,slug){
 if(!can('view')||!kinds[kind]||!slug)return;
 // changeKind/selectItem already prompt for unsaved edits; do not ask twice.
 if(kind!==state.kind){await changeKind(kind,false);if(state.kind!==kind)return}
 const item=state.items.find(x=>x.slug===slug);
 if(!item){message('该条目已从待审核队列中移除，请刷新队列。',false);await refreshReviewQueue();return}
 await selectItem(slug,true);
 if(state.selected?.slug!==slug||state.selected?.kind!==kind)return;
 $('#cms-review-dialog').close();
 setEditorTab('review');
 markWorkspace('review');
}
async function openScheduleQueue(){
 if(!can('view'))return;
 markWorkspace('operations');
 $('#cms-schedules-dialog').showModal();
 await refreshSchedules();
}
function paintTeam(){
 const root=$('#cms-team-people');
 const term=String($('#cms-team-search')?.value||'').trim().toLowerCase();
 const rows=state.teamPeople.filter(person=>!term||(
   person.id+' '+person.email+' '+person.display_name
 ).toLowerCase().includes(term));
 const label={owner:'最高管理员',editor:'内容编辑',reviewer:'审核员'};
 root.innerHTML=rows.length?rows.map(p=>
   '<button type="button" class="cms-v514-person '+(p.id===state.teamSelected?'active':'')+'" data-v514-team-id="'+h(p.id)+'">'
    +'<span><strong>'+h(p.display_name||p.email)+'</strong><small>'+h(p.email)+' · '+h(p.id)+'</small></span>'
    +'<b>'+h(label[p.role]||'普通用户')+'</b></button>').join('')
    :'<p class="cms-loading">没有匹配的已注册账号。</p>';
}
function chooseTeamPerson(id=null){
 const person=state.teamPeople.find(p=>p.id===id);
 state.teamSelected=person?.id||null;
 $('#cms-team-person-name').textContent=person?.display_name||'选择一个用户';
 $('#cms-team-person-id').textContent=person?person.email+' · ID '+person.id:'从左侧选择已注册账号';
 $('#cms-team-role').value=person?.role==='reviewer'?'reviewer':'editor';
 const locked=!person||person.role==='owner';
 $('#cms-team-role').disabled=locked;
 $('#cms-team-grant').disabled=locked;
 $('#cms-team-revoke').disabled=locked||!person?.role;
 $('#cms-team-info').textContent=person?.role==='owner'
   ?'最高管理员由部署环境固定授权，无法在此撤销。'
   :person?'按用户 ID 保存权限，授权立即影响下一次服务器操作。':'编辑可修改草稿；审核员仅能审核、发布、退回与排期。';
 paintTeam();
}
async function refreshTeam(){
 const res=await api('/api/admin/team');
 state.teamPeople=res.people||[];
 chooseTeamPerson(state.teamSelected);
}
async function openTeam(){
 if(!can('team'))return;
 $('#cms-team-dialog').showModal();
 try{await refreshTeam()}catch(e){message(e.message,false)}
}
async function grantTeamRole(e){
 e.preventDefault();if(!can('team')||!state.teamSelected)return;
 const id=state.teamSelected,role=$('#cms-team-role').value;
 $('#cms-team-grant').disabled=true;
 try{
   await api('/api/admin/team/role',{method:'PUT',
     body:JSON.stringify({user_id:id,role})});
   await refreshTeam();message('角色已更新：'+role);
 }catch(e){message(e.message,false)}
 finally{$('#cms-team-grant').disabled=false}
}
async function revokeTeamRole(){
 if(!can('team')||!state.teamSelected)return;
 if(!confirm('确定撤销此用户的内容后台权限？'))return;
 const id=state.teamSelected;
 try{
   await api('/api/admin/team/role/'+encodeURIComponent(id),{method:'DELETE'});
   await refreshTeam();message('后台角色已撤销');
 }catch(e){message(e.message,false)}
}
function boot(){
 setTheme(theme());
 // A missing screenshot should show a neutral icon, never a broken-image glyph.
 $('#cms-items').addEventListener('error',event=>{
   const img=event.target;
   if(!img.matches?.('.cms-item-thumb img'))return;
   const thumb=img.closest('.cms-item-thumb');
   if(!thumb||!thumb.contains(img))return;
   thumb.classList.add('cms-thumb-missing');
   thumb.innerHTML=icon(kinds[state.kind].icon);
 },true);
 // Start every privileged action hidden until /api/admin/team/me succeeds.
 $('#cms-audit-open').hidden=mode!=='admin';
 $('#cms-audit-open').addEventListener('click',()=>{
  if($('#cms-audit-panel').hidden)runPublishedSeoAudit();
  else closeSeoAudit();
 });
 $('#cms-audit-refresh').addEventListener('click',runPublishedSeoAudit);
 $('#cms-seo-readiness-refresh').addEventListener('click',refreshSeoReadiness);
 $('#cms-final-refresh').addEventListener('click',()=>refreshSeoFinalAudit());
 $('#cms-final-kind').addEventListener('change',()=>refreshSeoFinalAudit());
 $('#cms-final-more').addEventListener('click',event=>{
  refreshSeoFinalAudit(Number(event.currentTarget.dataset.nextOffset||0));
 });
 $('#cms-final-list').addEventListener('click',async event=>{
  const button=event.target.closest('[data-final-open]');if(!button)return;
  const value=button.dataset.finalOpen,split=value.indexOf(':');
  if(split<0)return;
  await openSeoFinalFinding(value.slice(0,split),value.slice(split+1));
 });
 $('#cms-audit-save-history').addEventListener('click',saveSeoHistory);
 $('#cms-audit-history-content').addEventListener('click',event=>{
  if(event.target.closest('#cms-audit-history-compare-button'))compareSeoHistorySelection();
 });
 $('#cms-audit-close').addEventListener('click',()=>closeSeoAudit());
 $('#cms-audit-more').addEventListener('click',()=>{seoAuditShown+=12;renderSeoAuditRows()});
 $('#cms-audit-priority').addEventListener('change',()=>{seoAuditShown=12;renderSeoAuditRows()});
 $('#cms-audit-list').addEventListener('click',async event=>{
  const button=event.target.closest('[data-seo-audit-edit]');
  if(!button)return;
  const slug=button.dataset.seoAuditEdit;
  const finding=seoAuditData?.items?.find(x=>x.slug===slug);
  if(!finding||!state.items.some(x=>x.slug===slug)){
   message('该内容不在当前列表，请刷新后重试。',false);return;
  }
  const previous=seoAuditTarget;
  seoAuditTarget={kind:state.kind,slug,issues:finding.issues.map(x=>({...x})),
                  stage:'editing',lastChecked:null};
  const opened=await selectItem(slug,true);
  if(!opened){seoAuditTarget=previous;return;}
  if(can('edit')&&state.selected?.slug===slug){
   const first=finding.issues.find(x=>x.priority==='high')||finding.issues[0];
   if(first)focusSeoIssue(first);
  }
 });
 for(const id of ['cms-new','cms-export','cms-media-open','cms-categories-open',
                  'cms-tags-open','cms-review-shortcut','cms-schedules-open',
                  'cms-settings-open','cms-team-open','cms-logout'])$('#'+id).hidden=true;
 $('#cms-tools-menu').hidden=true;
 $('#cms-login-link').hidden=mode!=='preview';
 $('#cms-role').textContent=mode==='admin'?'管理员 · 内容维护':'公开只读预览';
 setNotice(mode==='admin'?'管理员工作区：编辑先保存草稿，审核通过后才会进入公开目录。':'只读预览：这里展示公开网站资料，不会提供编辑或发布权限。');
 if(mode==='preview')$('#cms-state').innerHTML='<span class="status-led"></span> PUBLIC PREVIEW';
 document.addEventListener('click',async e=>{
   if(e.target.closest('[data-add-module]')){
     if(!can('edit')||state.busy||state.selected?.kind!=='pattern')return;
     const choice=$('#cms-module-choice'),field=$('#field-modules'),id=choice?.value;
     if(!field||!id||!state.moduleChoices.some(x=>x.id===id))return;
     const existing=field.value.split('\n').map(x=>x.trim()).filter(Boolean);
     if(existing.includes(id)){message('此模块已经关联');return}
     field.value=[...existing,id].join('\n');choice.value='';field.dispatchEvent(new Event('input',{bubbles:true}));return;
   }
   if(e.target.closest('[data-v559-create-first]')){
     if(!can('edit'))return;
     $('#cms-new').click();return;
   }
   const retry=e.target.closest('[data-v559-retry-load]');
   if(retry){
     if(state.busy)return;
     const slug=retry.dataset.v559RetryLoad;
     if(slug&&state.items.some(item=>item.slug===slug)){await selectItem(slug,true);return}
     if(slug){message('该记录当前不在列表中，请先刷新列表。',false)}
     try{await loadKind(false);message('内容列表已恢复')}
     catch(error){message('读取仍然失败：'+error.message,false)}
     return;
   }
   if(e.target.closest('[data-clear-content-filters]')){
     state.q='';state.status='';state.page=1;state.selectedSlugs.clear();$('#cms-search').value='';$('#cms-status').value='';
     markWorkspace('content');drawItems();$('#cms-search').focus();return;
   }
   if(e.target.closest('[data-schedule-open]')){focusReviewSchedule();return}
   if(e.target.closest('[data-schedule-calendar]')){await openItemCalendar();return}
   if(e.target.closest('[data-schedule-save]')){await saveSchedule();return}
   if(e.target.closest('[data-schedule-cancel]')){await cancelSchedule();return}
   const queueEntry=e.target.closest('[data-v514-schedule-open]');
   if(queueEntry){
     const [kind,...slugParts]=queueEntry.dataset.v514ScheduleOpen.split(':');
     const slug=slugParts.join(':'),resolveIssue=queueEntry.hasAttribute('data-v557-schedule-resolve');
     $('#cms-schedules-dialog').close();
     if(kind!==state.kind&&!await changeKind(kind))return;
     if(!await selectItem(slug,true)||state.selected?.kind!==kind||state.selected?.slug!==slug)return;
     if(resolveIssue&&can('review')){
      if(state.selected.status==='review'){
       focusReviewSchedule();
       message('请核对当前审核版本，选择未来的发布时间并重新保存。');
      }else{
       setEditorTab(state.selected.status==='draft'?'content':'history');
       message(state.selected.status==='draft'
        ?'这条内容需要先完成修改并重新提交审核，才能预约发布。'
        :'这条内容目前不能重新预约，请核对状态与版本历史。');
      }
     }
     return;
   }
   const teamEntry=e.target.closest('[data-v514-team-id]');
   if(teamEntry){chooseTeamPerson(teamEntry.dataset.v514TeamId);return}
   const close=e.target.closest('[data-v514-close]');
   if(close){$('#cms-'+close.dataset.v514Close+'-dialog').close();return}
   if(e.target.closest('[data-seo-audit-verify]')){
    if(!state.selected||!seoTargetMatches(state.selected.kind,state.selected.slug)
        ||state.selected.status!=='published'||state.busy||state.dirty){
     message('请先审核并正式发布，再复查公开版本。',false);return;
    }
    const button=e.target.closest('[data-seo-audit-verify]');
    button.disabled=true;button.textContent='正在复查公开版本…';
    try{
     const status=await verifySeoPublished();
     if(!status)return;
     const panel=$('#cms-transition-feedback');
     panel.hidden=false;panel.dataset.state='success';
     panel.innerHTML='<div><strong>已复查正式发布版本</strong><p>'+h(status)
      +'</p><small>复查不会自动修改公开页面或审核中的草稿。</small></div>'
      +'<div class="cms-v546-result-actions"><button type="button" data-seo-audit-return>返回 SEO 巡检</button></div>';
     panel.scrollIntoView({block:'nearest'});
    }catch(error){
     message('公开 SEO 复查失败：'+error.message,false);
     button.disabled=false;button.textContent='重新复查 SEO';
    }
    return;
   }
   if(e.target.closest('[data-seo-audit-return]')){
    if(!closeEditor())return;
    await runPublishedSeoAudit();
    return;
   }
   if(e.target.closest('[data-close-editor]')){closeEditor();return}
   if(e.target.closest('[data-editor-save]')){if(!state.dirty&&state.selected?.status!=='source')message('当前没有待保存的修改。');else if($('#cms-edit-form')?.reportValidity())await saveDraft({preventDefault(){}});return}
   if(e.target.closest('[data-editor-submit]')){await transition('submit');return}
   if(e.target.closest('[data-review-reload]')){if(state.busy||!state.selected)return;const slug=state.selected.slug;try{await loadKind(false);await selectItem(slug);clearTransitionFeedback();message('已重新读取服务器状态')}catch(e){showTransitionFeedback(e,'reload',false)}return}
   if(e.target.closest('[data-gallery-add]')){state.mediaTarget=null;state.mediaField='field-gallery';await openMedia();return}
   const galleryRemove=e.target.closest('[data-gallery-remove]');
   if(galleryRemove){const items=galleryValue();items.splice(Number(galleryRemove.dataset.galleryRemove),1);updateGallery(items);return}
   const galleryMove=e.target.closest('[data-gallery-move]');
   if(galleryMove){const items=galleryValue(),i=Number(galleryMove.dataset.galleryMove),j=i+Number(galleryMove.dataset.galleryDirection);if(j>=0&&j<items.length){[items[i],items[j]]=[items[j],items[i]];updateGallery(items)}return}
   const galleryCover=e.target.closest('[data-gallery-cover]');
   if(galleryCover){const photo=galleryValue()[Number(galleryCover.dataset.galleryCover)],input=$('#field-screenshot_url');if(photo&&input){input.value=photo.url;syncSiteImage();markDraftDirty();message('已设为案例封面。')}return}
   const mediaPicker=e.target.closest('[data-editor-pick-media]');
   if(mediaPicker){state.mediaTarget=null;state.mediaField=mediaPicker.dataset.editorPickMedia;await openMedia();return}
   if(e.target.closest('[data-seo-image-clear]')){const input=$('#field-seo_image');if(input){input.value='';markDraftDirty();refreshSeoSnippet()}return}
   const stageLink=e.target.closest('[data-editor-state-link]');
   if(stageLink){
     const tab=stageLink.dataset.editorStateLink;
     setEditorTab(tab);
     const focusTab=$('#cms-editor-body [data-editor-tab="'+tab+'"]');
     if(focusTab)focusTab.focus({preventScroll:true});
     const pane=$('#cms-editor-body [data-editor-pane="'+tab+'"]');
     if(pane)pane.scrollIntoView({block:'start'});
     return;
   }
   const tab=e.target.closest('[data-editor-tab]');
   if(tab){setEditorTab(tab.dataset.editorTab);return}
   const tabLink=e.target.closest('[data-editor-tab-link]');
   if(tabLink){setEditorTab(tabLink.dataset.editorTabLink);return}
   const photo=e.target.closest('[data-preview-photo]');
   if(photo){const hero=$('#cms-preview-hero'),group=photo.parentElement;
     if(hero){hero.src=photo.dataset.previewSrc;hero.alt=photo.dataset.previewAlt;}
     for(const button of group?.querySelectorAll('[data-preview-photo]')||[])button.setAttribute('aria-pressed',String(button===photo));return}
   const themeButton=e.target.closest('[data-set-theme]');if(themeButton){setTheme(themeButton.dataset.setTheme);return}
   if(e.target.closest('[data-editor-open-media]')){state.mediaTarget=null;state.mediaField=state.selected?.kind==='article'?'field-cover_image':state.selected?.kind==='site'||state.selected?.kind==='module'?'field-screenshot_url':null;await openMedia();return}
   const type=e.target.closest('[data-kind-link]');if(type){e.preventDefault();await changeKind(type.dataset.kindLink);return}
   const quickCompare=e.target.closest('[data-review-compare]');
   if(quickCompare){
     if(!can('review')||state.busy)return;
     const slug=quickCompare.dataset.reviewCompare;
     if(!state.items.some(item=>item.slug===slug&&item.status==='review')){message('该记录已不在待审核列表，请刷新。',false);return}
     if(!await selectItem(slug,true))return;
     if(state.selected?.slug!==slug||state.selected.status!=='review')return;
     setEditorTab('review');markWorkspace('review');
     await openReviewDiff(0);return;
   }
   const reviewNext=e.target.closest('[data-v555-next-review]');
   if(reviewNext){
     if(!can('review')||state.busy)return;
     const slug=reviewNext.dataset.v555NextReview;
     if(!state.items.some(item=>item.slug===slug&&item.status==='review')){message('该内容的状态可能已变化，请刷新列表。',false);return}
     if(!await selectItem(slug,true))return;
     if(state.selected?.slug===slug){setEditorTab('review');markWorkspace('review')}
     return;
   }
   if(e.target.closest('[data-v555-review-list]')){
     if(!closeEditor())return;
     state.status='review';state.q='';state.page=1;state.selectedSlugs.clear();
     $('#cms-status').value='review';$('#cms-search').value='';
     markWorkspace('review');drawItems();return;
   }
   if(e.target.closest('[data-v555-review-queue]')){await openReviewQueue();return}
   const choice=e.target.closest('[data-pick]');if(choice){if(state.busy)return;await selectItem(choice.dataset.pick,true);return}
   const action=e.target.closest('[data-transition]');if(action){await transition(action.dataset.transition);return}
   const restore=e.target.closest('[data-restore]');if(restore){await restoreRevision(Number(restore.dataset.restore));return}
   const bulkCheck=e.target.closest('[data-bulk-select]');if(bulkCheck){
     const slug=bulkCheck.dataset.bulkSelect;
     if(bulkCheck.checked){
       if(state.selectedSlugs.size>=20){bulkCheck.checked=false;message('每批最多选择 20 条内容，请先执行或清空当前选择。',false);return}
       state.selectedSlugs.add(slug);
     }else state.selectedSlugs.delete(slug);
     updateBulkToolbar();return;
   }
   const tagPick=e.target.closest('[data-v513-tag]');if(tagPick){chooseTag(tagPick.dataset.v513Tag);return}
   if(e.target.closest('[data-v513-close-tags]')){$('#cms-tags-dialog').close();return}
   const picked=e.target.closest('[data-v515-pick]');if(picked){chooseCategory(picked.dataset.v515Pick);return}
   if(e.target.closest('[data-v515-close]')){$('#cms-categories-dialog').close();return}
   if(e.target.closest('[data-autosave-retry]')){if(autosavePaused){message('请先备份当前内容，再重新打开最新版本。',false);return}await persistDraft(false);return}
   if(e.target.closest('[data-autosave-copy]')){
     if(!state.selected||!autosavePaused)return;
     let backup='';
     try{
       const payload=takeFields();
       backup=JSON.stringify({kind:state.selected.kind,slug:state.selected.slug,payload},null,2);
     }catch(_){
       backup=Array.from($('#cms-edit-form')?.querySelectorAll('input,textarea,select')||[])
         .filter(el=>el.id&&el.value).map(el=>el.id+': '+el.value).join('\n');
     }
     if(!backup){message('无法生成备份，请手动复制当前表单内容。',false);return}
     try{
       await navigator.clipboard.writeText(backup);
       message('当前编辑内容已复制。请粘贴到本地文档备份，再重新打开最新记录。');
     }catch(_){message('浏览器不允许写入剪贴板，请手动复制表单内容后再刷新。',false)}
     return;
   }
   const tag=e.target.closest('[data-v512-tag]');if(tag){const field=$('#v51-tags');if(!field)return;const existing=linesFrom('#v51-tags');if(!existing.includes(tag.dataset.v512Tag)){field.value=[...existing,tag.dataset.v512Tag].join(String.fromCharCode(10));markDraftDirty();refreshArticlePreview()}return}
   const diffButton=e.target.closest('[data-review-diff]');
   if(diffButton){await openReviewDiff(Number(diffButton.dataset.reviewDiff||0));return}
    if(e.target.closest('[data-v518-close-diff]')){$('#cms-diff-dialog').close();return}
    const convert=e.target.closest('[data-block-convert]');
   if(convert){if(captureArticleStructure())convertLegacyChapter(convert.closest('[data-v51-section]'));return}
   const quickBlock=e.target.closest('[data-block-quick]'),addBlock=e.target.closest('[data-block-add]');
   if(quickBlock||addBlock){
     const mode=(quickBlock||addBlock).closest('[data-blocks-mode]');
     const type=quickBlock?quickBlock.dataset.blockQuick:mode?.querySelector('[data-block-add-type]')?.value;
     if(!mode||!articleBlockTypes[type]||!captureArticleStructure())return;
     const list=mode.querySelector('[data-block-list]');
     list.insertAdjacentHTML('beforeend',articleBlock({type},list.children.length,true));
     reindexBlocks(list);markDraftDirty();refreshArticlePreview();refreshArticleHealth();
     const inserted=list.lastElementChild;
     if(type==='image'){
       const pick=inserted.querySelector('[data-block-pick-image]');if(pick)pick.click();
     }else{
       const input=inserted.querySelector('[data-block-text]');if(input){input.focus();input.scrollIntoView({block:'nearest'});}
     }
     return;
   }
   const removeBlock=e.target.closest('[data-block-remove]');
   if(removeBlock){const el=removeBlock.closest('[data-cms-block]'),list=el.parentElement;
     if(list.children.length<=1){message('每章至少保留一个内容块',false);return}
     if(!captureArticleStructure())return;
     el.remove();reindexBlocks(list);markDraftDirty();refreshArticlePreview();return}
   const moveBlock=e.target.closest('[data-block-move]');
   if(moveBlock){const el=moveBlock.closest('[data-cms-block]'),n=Number(moveBlock.dataset.blockMove);
     const near=n<0?el.previousElementSibling:el.nextElementSibling;
     if(near&&captureArticleStructure()){if(n<0)near.before(el);else near.after(el);
       reindexBlocks(el.parentElement);markDraftDirty();refreshArticlePreview()}
     return}
   const blockFormat=e.target.closest('[data-block-format]');
   if(blockFormat){applyBlockFormat(blockFormat);return}
   const blockPick=e.target.closest('[data-block-pick-image]');
   if(blockPick){state.mediaField=null;state.mediaTarget=blockPick.closest('[data-cms-block]');await openMedia();return}
   if(e.target.closest('[data-open-seo-settings]')){setEditorTab('content');const seo=$('#cms-edit-form .cms-seo-settings');if(seo){seo.open=true;seo.scrollIntoView({block:'start',behavior:'smooth'});seo.querySelector('#field-seo_title')?.focus({preventScroll:true})}return}
    if(e.target.closest('[data-seo-check]')){await runSeoAudit();return}
    const formatter=e.target.closest('[data-v514-format]');if(formatter){applyArticleFormat(formatter);return}
   if(e.target.closest('[data-v512-preview]')){toggleArticlePreview();return}
   if(e.target.closest('[data-article-undo]')){restoreArticleStructure('undo');return}
   if(e.target.closest('[data-article-redo]')){restoreArticleStructure('redo');return}
   const health=e.target.closest('[data-article-health-action]');if(health){focusArticleHealth(health);return}
   if(e.target.closest('[data-v51-add]')){if(!captureArticleStructure())return;const root=$('#cms-v51-sections');root.insertAdjacentHTML('beforeend',articleSection({blocks:[{type:'paragraph',text:''}]},root.children.length,true));reindexSections();markDraftDirty();refreshArticlePreview();return}
   if(e.target.closest('[data-v51-remove]')){const blocks=document.querySelectorAll('#cms-v51-sections [data-v51-section]');if(blocks.length<=1){message('至少保留一个章节',false);return}if(!captureArticleStructure())return;e.target.closest('[data-v51-section]').remove();reindexSections();markDraftDirty();return}
   const move=e.target.closest('[data-v51-move]');if(move){const block=move.closest('[data-v51-section]'),target=Number(move.dataset.v51Move)<0?block.previousElementSibling:block.nextElementSibling;if(target&&captureArticleStructure()){if(Number(move.dataset.v51Move)<0)target.before(block);else target.after(block);reindexSections();markDraftDirty()}return}
   const useInline=e.target.closest('[data-v513-use-inline]');
   if(useInline&&state.mediaTarget){
     const input=state.mediaTarget.querySelector('[data-block-image],[data-v513-image]');
     if(input)input.value=useInline.dataset.v513UseInline;
     applyMediaSeoDefaults(state.mediaTarget,useInline.dataset.v513UseInline);
     state.mediaTarget=null;$('#cms-media-dialog').close();markDraftDirty();refreshArticlePreview();refreshArticleHealth();
     message('图片已加入章节，保存草稿后生效');return;
   }
   const crop=e.target.closest('[data-media-crop]');
    if(crop){await openCrop(crop.dataset.mediaCrop);return}
    if(e.target.closest('[data-crop-close]')){closeCrop();return}
    const deleteMedia=e.target.closest('[data-v51-delete-media]');
   if(deleteMedia){
     if(!confirm('确定删除这张媒体图片？仍被草稿或文章引用的图片会受到保护。'))return;
     try{await api('/api/admin/media/'+deleteMedia.dataset.v51DeleteMedia,{method:'DELETE'});await refreshMedia();message('图片已删除')}
     catch(err){message(err.message,false)}
     return;
   }
   const pickInline=e.target.closest('[data-v513-pick-image]');
   if(pickInline){state.mediaField=null;state.mediaTarget=pickInline.closest('[data-v51-section]');await openMedia();return}
   const clearInline=e.target.closest('[data-v513-clear-image]');
   if(clearInline){clearInline.closest('[data-v51-section]').querySelector('[data-v513-image]').value='';markDraftDirty();refreshArticlePreview();return}
   const useMedia=e.target.closest('[data-v51-use-media]');if(useMedia){if(state.mediaField==='field-gallery'){state.mediaField=null;$('#cms-media-dialog').close();addGalleryImages([useMedia.dataset.v51UseMedia]);return}const target=state.mediaField?document.getElementById(state.mediaField):null;if(target){const pageImage=state.mediaField==='cms-page-seo-image';target.value=useMedia.dataset.v51UseMedia;state.mediaField=null;$('#cms-media-dialog').close();if(pageImage){siteSeoDirty=true;previewSiteSeo();message('已选择分享图片，请保存 SEO 草稿')}else{markDraftDirty();syncSiteImage();refreshArticlePreview();refreshSeoSnippet();message('图片已选择，请保存草稿')}}return}
   const copy=e.target.closest('[data-v51-copy-media]');if(copy){try{await navigator.clipboard.writeText(location.origin+copy.dataset.v51CopyMedia);message('图片地址已复制')}catch{message('请从媒体列表中手动复制地址',false)}return}
   if(e.target.closest('[data-media-close]')){state.mediaTarget=null;state.mediaField=null;$('#cms-media-dialog').close();return}
   if(e.target.closest('[data-dialog-close]')){$('#cms-create-dialog').close();return}
 });
 document.addEventListener('input',e=>{if(e.target.closest('.cms-translation-ai,.cms-resource-evidence'))return;if(e.target.closest('[data-gallery-label]')){syncGalleryLabels();return}if(e.target.closest('#cms-edit-form')){if(e.target.id==='cms-module-search'){filterPatternModuleChoices(e.target.value);return}if(e.target.id==='cms-module-choice')return;if(e.target.matches('[data-research-field]'))researchProgress(e.target.closest('.cms-research-panel'));markDraftDirty();syncSiteTitle();refreshArticlePreview();if(e.target.id==='field-cover_site')syncSiteImage();refreshSeoSnippet();refreshContentPreview()}});
 $('#cms-review-filter').addEventListener('click',()=>{
  if(mode!=='admin'||!can('review'))return;
  state.status='review';state.q='';state.page=1;state.selectedSlugs.clear();
  $('#cms-status').value='review';$('#cms-search').value='';
  markWorkspace('review');drawItems();
  const heading=$('#cms-browser-title');if(heading){heading.setAttribute('tabindex','-1');heading.focus({preventScroll:true})}
 });
 $('#cms-search').addEventListener('input',e=>{state.q=e.target.value;state.page=1;state.selectedSlugs.clear();drawItems()});
 $('#cms-status').addEventListener('change',e=>{state.status=e.target.value;state.page=1;state.selectedSlugs.clear();markWorkspace(state.status==='review'?'review':'content');drawItems()});
 $('#cms-sort').addEventListener('change',e=>{state.sort=e.target.value;state.page=1;state.selectedSlugs.clear();drawItems()});
 $('#cms-page-prev').addEventListener('click',()=>changeListPage(-1));
 $('#cms-page-next').addEventListener('click',()=>changeListPage(1));
 $('#cms-refresh').addEventListener('click',async()=>{
  if(state.dirty&&!confirm('当前草稿还有未保存的修改。确认重新读取服务器内容吗？'))return;
  try{await loadKind(true);message('内容列表已刷新')}catch(e){message(e.message,false)}
 });
 $('#cms-logout').addEventListener('click',logoutCms);
 $('#cms-export').addEventListener('click',exportCms);
 $('#cms-new').addEventListener('click',async()=>{
   if(state.busy||state.dirty){message('请先保存当前草稿，或返回列表后再新建内容。',false);return}
   if(['article','module'].includes(state.kind))try{await loadCmsTaxonomy()}catch(err){message(err.message,false)}
   if(['module','article'].includes(state.kind))await loadSiteChoices();
   const form=$('#cms-create-form');form.reset();
   $('#cms-create-kind').value=state.kind;$('#cms-create-advanced').open=false;
   createSlugAuto=true;createSlugSuffix=newCreateSuffix();updateCreateFields();
   $('#cms-create-dialog').showModal();
   $('#cms-create-fields [name="name"]')?.focus({preventScroll:true});
 });
 $('#cms-create-kind').addEventListener('change',async()=>{
  const kind=$('#cms-create-kind').value;
  if(['module','article'].includes(kind))await loadSiteChoices();
  if(['article','module'].includes(kind))try{await loadCmsTaxonomy()}catch(err){message(err.message,false)}
  if($('#cms-create-kind').value===kind)updateCreateFields();
 });
 $('#cms-create-fields').addEventListener('input',e=>{
  resetIntakeCheck();if(e.target.name==='name')syncCreateSlug();
  createFormError('');
 });
 $('#cms-create-slug').addEventListener('input',()=>{
  createSlugAuto=false;syncCreateSlug();createFormError('');
 });
 $('#cms-create-slug-auto').addEventListener('click',()=>{
  createSlugAuto=true;syncCreateSlug();$('#cms-create-slug').focus();
 });
 $('#cms-diff-baseline').addEventListener('change',e=>openReviewDiff(Number(e.target.value)));
 $('#cms-tags-open').addEventListener('click',openTagManager);
 $('#cms-tag-add').addEventListener('click',()=>chooseTag());
 $('#cms-tag-form').addEventListener('submit',saveTag);
 $('#cms-tag-delete').addEventListener('click',deleteTag);
 $('#cms-tag-search').addEventListener('input',e=>{state.tagSearch=e.target.value;drawTags()});
 $('#cms-review-shortcut').addEventListener('click',openReviewQueue);
 $('#cms-review-refresh').addEventListener('click',refreshReviewQueue);
 $('#cms-settings-open').addEventListener('click',openSettingsHub);
 $('#cms-page-seo-open').addEventListener('click',openSiteSeo);
 $('#cms-keyword-open').addEventListener('click',openKeywordResearch);
 $('#cms-keyword-rows').addEventListener('toggle',event=>{if(event.target.matches('details[data-keyword-metrics]'))loadKeywordMetrics(event.target);},true);
 $('#cms-keyword-import-panel').addEventListener('toggle',()=>{if($('#cms-keyword-import-panel').open)refreshKeywordHistory();});
 $('#cms-keyword-history-refresh').addEventListener('click',refreshKeywordHistory);
 $('#cms-keyword-csv').addEventListener('input',resetKeywordValidation);
 $('#cms-keyword-file').addEventListener('change',async()=>{
  resetKeywordValidation();const file=$('#cms-keyword-file').files?.[0],gen=keywordImportGeneration;
  if(!file)return;if(file.size>256000){keywordImportStatus('文件超过 256 KB。');return;}
  try{const raw=await file.text();if(gen===keywordImportGeneration){$('#cms-keyword-csv').value=raw;keywordImportStatus('文件已读取，请先校验。');}}catch(err){keywordImportStatus('文件读取失败。');}
 });
 $('#cms-keyword-template').addEventListener('click',()=>{
  const blob=new Blob(['keyword,language,market,engine,provider,observed_at,search_volume,kd,cpc,currency,paid_competition_pct,source_url\n'],{type:'text/csv;charset=utf-8'});
  const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='keyword-evidence-template.csv';a.click();URL.revokeObjectURL(url);
 });
 $('#cms-keyword-validate').addEventListener('click',()=>validateKeywordImport(false));
 $('#cms-keyword-save').addEventListener('click',()=>validateKeywordImport(true));
 $('#cms-keyword-history').addEventListener('click',e=>{const b=e.target.closest('[data-keyword-batch]');if(b)showKeywordBatch(b.dataset.keywordBatch);});
 $('#cms-keyword-batch-detail').addEventListener('click',e=>{const b=e.target.closest('[data-keyword-review]');if(b)reviewKeywordBatch(b.dataset.batchId,b.dataset.keywordReview);});
 $('#cms-keyword-dialog').addEventListener('close',()=>{keywordImportGeneration++;resetKeywordValidation();$('#cms-keyword-csv').value='';$('#cms-keyword-file').value='';$('#cms-keyword-history').textContent='';$('#cms-keyword-batch-detail').textContent='';$('#cms-keyword-import-panel').open=false;});

 $('#cms-keyword-close').addEventListener('click',()=>$('#cms-keyword-dialog').close());
 $('#cms-keyword-dialog').addEventListener('close',()=>{keywordRequest++;keywordRows=[];$('#cms-keyword-rows').textContent='';});
 $('#cms-keyword-form').addEventListener('submit',event=>{event.preventDefault();refreshKeywordResearch(0,true);});
 $('#cms-keyword-prev').addEventListener('click',()=>refreshKeywordResearch(Math.max(0,keywordOffset-25)));
 $('#cms-keyword-next').addEventListener('click',()=>refreshKeywordResearch(keywordOffset+25));
 $('#cms-keyword-copy').addEventListener('click',async()=>{try{await navigator.clipboard.writeText(keywordRows.map(r=>r.keyword).join('\n'));message('已复制本页关键词。')}catch(err){message('复制失败，请手动选择关键词。',false)}});

 $('#cms-page-seo-close').addEventListener('click',()=>{
   if(siteSeoDirty&&!confirm('SEO 设置尚未保存，确定放弃修改吗？'))return;
   siteSeoDirty=false;$('#cms-page-seo-dialog').close();
 });
 $('#cms-page-seo-page').addEventListener('change',()=>{
   if(siteSeoDirty&&!confirm('当前修改未保存，确定切换页面吗？')){
     $('#cms-page-seo-page').value=siteSeoLast;return;
   }
   renderSiteSeo();
 });
 for(const id of ['title','desc','keywords'])$('#cms-page-seo-'+id).addEventListener('input',()=>{
   siteSeoDirty=true;previewSiteSeo();
 });
 $('#cms-page-seo-refresh').addEventListener('click',async()=>{
   if(siteSeoDirty&&!confirm('放弃未保存的修改并重新读取吗？'))return;
   try{await refreshSiteSeo()}catch(e){message(e.message,false)}
 });
 $('#cms-page-seo-pick-image').addEventListener('click',async()=>{
   state.mediaField='cms-page-seo-image';state.mediaTarget=null;await openMedia();
 });
 $('#cms-page-seo-clear-image').addEventListener('click',()=>{
   $('#cms-page-seo-image').value='';siteSeoDirty=true;previewSiteSeo();
 });
 for(const action of ['save','submit','publish','reject'])
   $('#cms-page-seo-'+action).addEventListener('click',()=>updateSiteSeo(action));
 for(const area of ['review','settings']){
  const dialog=$('#cms-'+area+'-dialog');
  dialog.addEventListener('close',()=>markWorkspace(state.selected?.status==='review'?'review':'content'));
 }
 $('#cms-settings-dialog').addEventListener('click',event=>{
  if(event.target.closest('.cms-v530-tool'))$('#cms-settings-dialog').close();
 });
 $('#cms-schedules-open').addEventListener('click',openScheduleQueue);
 $('#cms-schedules-dialog').addEventListener('close',()=>markWorkspace(state.status==='review'?'review':'content'));
 $('#cms-schedule-refresh').addEventListener('click',refreshSchedules);
 $('#cms-calendar-status').addEventListener('change',()=>{paintCalendar();paintScheduleQueue()});
 $('#cms-v556-schedule-summary').addEventListener('click',e=>{
  const button=e.target.closest('[data-v556-schedule-filter]');
  if(!button||button.disabled)return;
  const target=button.dataset.v556ScheduleFilter,select=$('#cms-calendar-status');
  select.value=select.value===target?'all':target;
  paintCalendar();paintScheduleQueue();
 });
 $('#cms-calendar-today').addEventListener('click',()=>{calendarCursor=new Date();paintCalendar()});
 $$('[data-cal-view]').forEach(button=>button.addEventListener('click',()=>{
   calendarView=button.dataset.calView;paintCalendar()
 }));
 $$('[data-cal-shift]').forEach(button=>button.addEventListener('click',()=>shiftCalendar(Number(button.dataset.calShift))));
 installCalendarDrag();
 $('#cms-team-open').addEventListener('click',openTeam);
 $('#cms-team-search').addEventListener('input',paintTeam);
 $('#cms-team-form').addEventListener('submit',grantTeamRole);
 $('#cms-team-revoke').addEventListener('click',revokeTeamRole);
 $('#cms-categories-open').addEventListener('click',openCategoryManager);
 $('#cms-v515-add').addEventListener('click',()=>chooseCategory());
 $('#cms-v515-form').addEventListener('submit',saveCategory);
 $('#cms-v515-delete').addEventListener('click',deleteCategory);
 $('#cms-crop-ratio').addEventListener('change',paintCrop);
 $('#cms-crop-x').addEventListener('input',paintCrop);
 $('#cms-crop-y').addEventListener('input',paintCrop);
 $('#cms-crop-save').addEventListener('click',saveCrop);
 $('#cms-media-open').addEventListener('click',()=>{state.mediaTarget=null;state.mediaField=null;markWorkspace('media');closeMobile();openMedia()});
 $('#cms-media-dialog').addEventListener('close',()=>{mediaWorkbench.selected.clear();updateMediaBulkSelection();markWorkspace(state.selected?.status==='review'?'review':'content')});
 document.addEventListener('click',async event=>{
  const close=event.target.closest('[data-v530-close]');
  if(close){$('#cms-'+close.dataset.v530Close+'-dialog').close();return}
  const entry=event.target.closest('[data-review-open-kind][data-review-open-slug]');
  if(entry)await openReviewRecord(entry.dataset.reviewOpenKind,entry.dataset.reviewOpenSlug);
 });
 let mediaSearchTimer=0;
 $('#cms-media-search').addEventListener('input',e=>{
  mediaWorkbench.query=e.target.value;resetMediaFilters();clearTimeout(mediaSearchTimer);
  mediaSearchTimer=setTimeout(()=>refreshMedia(),240)
 });
 for(const [id,key] of [['cms-media-usage','usage'],['cms-media-type','fileType'],['cms-media-seo','seo']]){
  $('#'+id).addEventListener('change',e=>{mediaWorkbench[key]=e.target.value;resetMediaFilters();refreshMedia()});
 }
 $('#cms-media-prev').addEventListener('click',()=>{if(mediaWorkbench.offset>0){mediaWorkbench.offset-=mediaWorkbench.limit;mediaWorkbench.selected.clear();hideBulkAltEditor();refreshMedia()}});
 $('#cms-media-next').addEventListener('click',()=>{if(mediaWorkbench.offset+mediaWorkbench.limit<mediaWorkbench.total){mediaWorkbench.offset+=mediaWorkbench.limit;mediaWorkbench.selected.clear();hideBulkAltEditor();refreshMedia()}});
 $('#cms-media-select-unused').addEventListener('click',()=>{
  const available=(state.mediaRecords||[]).filter(item=>!item.usage_count).slice(0,20);
  mediaWorkbench.selected=new Set(available.map(x=>x.id));renderMediaCards();
  if((state.mediaRecords||[]).filter(item=>!item.usage_count).length>20)message('一次最多可以批量选择 20 张图片。')
 });
 $('#cms-media-bulk-delete').addEventListener('click',bulkDeleteMedia);
 $('#cms-media-grid').addEventListener('change',event=>{
  const input=event.target.closest('[data-media-check]');if(!input)return;
  if(input.checked){
   if(mediaWorkbench.selected.size>=20){input.checked=false;message('每次最多选择 20 张图片。',false);return}
   mediaWorkbench.selected.add(input.dataset.mediaCheck)
  }else mediaWorkbench.selected.delete(input.dataset.mediaCheck);
  updateMediaBulkSelection();
 });
 $('#cms-media-grid').addEventListener('click',async event=>{
  const refs=event.target.closest('[data-v558-open-refs]');
  if(refs){
   const card=refs.closest('[data-media-id]'),details=card?.querySelector('.cms-v532-details');
   const target=details?.querySelector('.cms-v532-references');
   if(details&&target){details.open=true;target.focus({preventScroll:true});target.scrollIntoView({block:'nearest'})}
   return;
  }
  const editAlt=event.target.closest('[data-v557-edit-alt]');
  if(editAlt){
   if(!can('media'))return;
   const card=editAlt.closest('[data-media-id]'),details=card?.querySelector('.cms-v532-details');
   if(details){details.open=true;details.querySelector('[data-media-alt]')?.focus()}
   return;
  }
  const save=event.target.closest('[data-media-meta-save]');if(save){await saveMediaSeo(save);return}
 });
 $('#cms-v557-show-missing').addEventListener('click',()=>{
  if(!can('media')||state.mediaField||state.mediaTarget)return;
  mediaWorkbench.seo=mediaWorkbench.seo==='missing'?'all':'missing';
  $('#cms-media-seo').value=mediaWorkbench.seo;
  resetMediaFilters();refreshMedia();
 });
 $('#cms-v558-bulk-alt-open').addEventListener('click',openBulkAltEditor);
 $('#cms-v558-alt-cancel').addEventListener('click',hideBulkAltEditor);
 $('#cms-v558-alt-save').addEventListener('click',saveBulkAlt);
 $('#cms-v558-bulk-alt-inputs').addEventListener('input',updateBulkAltProgress);
 $('#cms-media-select').addEventListener('click',()=>$('#cms-media-file').click());
 $('#cms-media-file').addEventListener('change',async e=>{const files=Array.from(e.target.files||[]);e.target.value='';await uploadMedia(files)});
 const drop=$('#cms-media-drop');
 drop.addEventListener('click',()=>$('#cms-media-file').click());
 for(const eventName of ['dragenter','dragover']){
   drop.addEventListener(eventName,e=>{
     e.preventDefault();if(mode!=='admin')return;
     if(e.dataTransfer)e.dataTransfer.dropEffect='copy';
     drop.classList.add('dragging');
   });
 }
 for(const eventName of ['dragleave','dragend'])drop.addEventListener(eventName,()=>drop.classList.remove('dragging'));
 drop.addEventListener('drop',e=>{
   e.preventDefault();drop.classList.remove('dragging');
   if(mode!=='admin'||!e.dataTransfer?.files?.length)return;
   uploadMedia(e.dataTransfer.files);
 });
 installBlockDrag();
 $('#cms-bulk-run').addEventListener('click',runBulk);
 $('#cms-bulk-action').addEventListener('change',()=>{
   state.selectedSlugs.clear();drawItems();
   message('已切换批量操作，请重新选择符合条件的内容。');
 });
 $('#cms-bulk-clear').addEventListener('click',()=>{
   state.selectedSlugs.clear();drawItems();message('已清空批量选择。');
 });
 $('#cms-select-all').addEventListener('change',e=>{
   const eligible=listPage(listFiltered()).filter(item=>bulkEligibility(item).ok);
   if(e.target.checked){
     state.selectedSlugs=new Set(eligible.slice(0,20).map(item=>item.slug));
     if(eligible.length>20)message('符合条件的内容有 '+eligible.length+' 条，已选择前 20 条。请分批处理。');
   }else{
     for(const item of eligible)state.selectedSlugs.delete(item.slug);
   }
   drawItems();
 });
 $('#cms-create-form').addEventListener('submit',createNew);
 $('#cms-intake-check').addEventListener('click',async()=>{
   const form=$('#cms-create-form'),fields=Object.fromEntries(new FormData(form).entries()),button=$('#cms-intake-check');
   if(!['site','module'].includes(fields.kind))return;
   button.disabled=true;
   try{await checkIntake(fields,fields.kind)}catch(err){createFormError(err.message)}
   finally{button.disabled=false}
 });
 $('#cms-create-dialog').addEventListener('close',resetIntakeCheck);
 $('#cms-menu').addEventListener('click',()=>{const open=!document.body.classList.contains('sidebar-open');document.body.classList.toggle('sidebar-open',open);$('#cms-backdrop').hidden=!open;$('#cms-menu').setAttribute('aria-expanded',String(open))});
 $('#cms-backdrop').addEventListener('click',closeMobile);
 document.addEventListener('keydown',e=>{onEditorTabKeyDown(e);if(e.key==='Escape')closeMobile()});
 window.addEventListener('beforeunload',e=>{if(state.dirty&&mode==='admin'){e.preventDefault();e.returnValue=''}});
 // A cancelled browser Back/Forward must not leave URL and editor out of sync.
 window.addEventListener('popstate',async()=>{
   const previous=editorUrl(state.selected?.slug||null);
   const route=new URLSearchParams(location.search),kind=route.get('kind')||'site',slug=route.get('edit');
   if(state.busy){message('草稿正在保存，请完成后再导航。',false);history.pushState({},'',previous);return}
   if(state.dirty){
     if(!confirm('当前修改还未保存。确定放弃这些更改吗？')){history.pushState({},'',previous);return}
     clearRecovery();clearTimeout(autosaveTimer);editGeneration++;state.dirty=false;autosavePaused=false;
   }
   if(kind!==state.kind&&!await changeKind(kind,false)){history.pushState({},'',previous);return}
   if(slug&&state.items.some(x=>x.slug===slug)){
     if(!await selectItem(slug))history.replaceState({},'',editorUrl(state.selected?.slug||null));
     return;
   }
   if(state.selected)closeEditor(false);
   if(slug)history.replaceState({},'',editorUrl(null));
 });
 document.addEventListener('submit',e=>{if(e.target.id==='cms-edit-form')saveDraft(e)});
 (async()=>{
   try{
     if(mode==='admin'){
       const me=await api('/api/auth/me');
       if(!me.authenticated)throw Error('会话已过期，请登录');
       state.csrf=me.csrf_token;state.user=me.user;
       const role=await api('/api/admin/team/me');
       state.role=role.role;state.capabilities=role.capabilities||[];
       setCmsRole();
       $('#cms-knowledge-open').hidden=!can('view');
       $('#cms-governance-open').hidden=!can('view');
       try{await loadCmsTaxonomy()}catch(err){console.warn('分类列表读取失败',err.message)}
     }
     const routeParams=new URLSearchParams(location.search);
     if(routeParams.get('status')==='review'){
       state.status='review';$('#cms-status').value='review';markWorkspace('review');
     }
     await loadKind();
     if(routeParams.get('edit')&&state.items.some(x=>x.slug===routeParams.get('edit'))){
       const opened=await selectItem(routeParams.get('edit'));
       if(opened&&['evidence','research'].includes(routeParams.get('focus'))){
         setEditorTab('content');const panel=$('.cms-research-panel');if(panel){panel.open=true;(routeParams.get('focus')==='evidence'?$('.cms-resource-evidence',panel):panel)?.scrollIntoView({block:'start'})}
       }
     }
     if(routeParams.get('create_for_site')&&state.kind==='module'&&can('edit')&&!state.selected){
       await loadSiteChoices();
       const site=state.siteChoices.find(x=>x.id===routeParams.get('create_for_site'));
       if(site){
         const form=$('#cms-create-form');form.reset();$('#cms-create-kind').value='module';$('#cms-create-advanced').open=false;
         createSlugAuto=true;createSlugSuffix=newCreateSuffix();updateCreateFields();
         const field=$('#cms-create-fields [name="site_id"]');if(field)field.value=site.id;
         $('#cms-create-dialog').showModal();$('#cms-create-fields [name="name"]')?.focus();
         history.replaceState({},'',listUrl());
       }else message('所属网站当前不可用，请重新选择。',false);
     }
     if(routeParams.get('workspace')==='schedule'&&can('view'))await openScheduleQueue();
     if(routeParams.get('workspace')==='media'&&can('media')){markWorkspace('media');await openMedia()}
     if(routeParams.get('workspace')==='review'&&can('view'))await openReviewQueue();
     if(routeParams.get('workspace')==='settings'&&can('view'))await openSettingsHub();
     if(routeParams.get('workspace')==='knowledge'&&can('view')){await openKnowledge();if(routeParams.get('knowledge')&&knowledge.schema)await selectKnowledge(routeParams.get('knowledge'))}
   }catch(e){
     console.error('[CMS] initial content load failed',e);
     setNotice('无法读取后台内容：'+e.message,true);
     renderListFailure(e);
   }
 })();
}

/* V138: private knowledge workspace; never uses public catalog writes. */
const knowledge={schema:null,item:null,dirty:false,busy:false,offset:0,total:0,related:null,listGeneration:0};
const knowledgeStatus={draft:'草稿',review:'待审核',approved:'已审核',archived:'已归档'};
const knowledgeRoot='/api/admin/knowledge';
const knowledgeLabels={site:'网站案例',module:'页面模块',pattern:'设计模式',article:'研究文章'};
const knowledgeEvidenceLabels={'official-page':'官网页面',capture:'截图观察',measurement:'实测数据','published-reference':'公开参考资料'};
function knowledgeNote(s){$('#knowledge-status').textContent=s}
function knowledgeOptions(rows,value){return rows.map(([k,v])=>'<option value="'+h(k)+'"'+(k===value?' selected':'')+'>'+h(v)+'</option>').join('')}
function knowledgeCanLeave(){return !knowledge.busy&&(!knowledge.dirty||confirm('放弃尚未保存的知识修改？'))}

/* V141: independent approved-only retrieval, separate from draft management. */
const krState={offset:0,query:null,generation:0};
const krFields={title:'标题',guidance:'核心知识',applicability:'适用条件',limitations:'局限',implementation:'实施建议',checks:'验收标准',evidence_claims:'证据论点',references:'关联资源',id:'知识 ID'};

/* V142 internal design capabilities, uses published references and reviewed knowledge. */
let dcGeneration=0;
function resetDesignCapability(){
 dcGeneration++;$('#dc-status').textContent='';$('#dc-results').innerHTML='';
}
function designResourceResult(item){
 return '<article class="cms-resource-evidence-row"><strong>'+h(item.title)+' · '+h(item.category||'')+'</strong>'
 +'<p>'+h(item.excerpt||'未记录设计说明')+'</p><small>词项命中：'+h(Object.entries(item.matched_fields).map(([f,v])=>f+'：'+v.join('、')).join('；'))+'</small>'
 +(item.parent_site?'<p>所属网站：'+h(item.parent_site.title)+'</p>':'')
 +'<p><a href="?kind='+encodeURIComponent(item.kind)+'&amp;edit='+encodeURIComponent(item.id)+'" target="_blank" rel="noopener">查看收录资源</a></p></article>';
}
async function runDesignCapability(){
 if(!can('view'))return;
 const data={task:$('#dc-task').value,query:$('#dc-query').value.trim(),industry:$('#dc-industry').value.trim(),page_type:$('#dc-page-type').value.trim(),goal:$('#dc-goal').value.trim(),domain:$('#dc-domain').value,locale:$('#dc-locale').value};
 const generation=++dcGeneration,root=$('#dc-results'),status=$('#dc-status');
 status.textContent='正在匹配已审核知识和已发布资源…';root.innerHTML='';
 try{
   const r=await api('/api/admin/design-capabilities/run',{method:'POST',body:JSON.stringify(data)});
   if(generation!==dcGeneration||!$('#cms-knowledge-dialog').open)return;
   const gapLabels={no_matching_approved_knowledge:'没有匹配的已审核知识',no_matching_resource_for_some_types:'部分资源类型无匹配',no_matching_review_checks:'没有匹配的已审核验收标准'};
   status.textContent=r.note;
   root.innerHTML='<p>匹配词项：'+h(r.brief.terms.join('、')||'仅领域筛选')+'</p>'
    +(r.gaps.length?'<p>'+h(r.gaps.map(x=>gapLabels[x]||x).join('；'))+'</p>':'')
    +Object.entries(r.resources).map(([kind,v])=>'<details class="cms-gov-section" open><summary>'+h(knowledgeLabels[kind]||kind)+' · '+h(v.items.length)+' / '+h(v.matches)+' 个匹配</summary>'+(v.items.map(designResourceResult).join('')||'<p>无匹配资源</p>')+(v.truncated?'<p>扫描达到上限。</p>':'')+'</details>').join('')
    +'<details class="cms-gov-section" open><summary>已审核知识 · '+h(r.knowledge.items.length)+' / '+h(r.knowledge.matches)+' 条匹配</summary>'+(r.knowledge.items.map(retrievalResult).join('')||'<p>当前知识库没有足够匹配的内容。</p>')+(r.knowledge.truncated?'<p>扫描达到上限。</p>':'')+'</details>'
    +(r.brief.task==='ux-checklist'?'<details class="cms-gov-section" open><summary>待人工验证的 UX 检查项</summary>'+(r.checks.length?'<ul>'+r.checks.map(x=>'<li>'+h(x.check)+' <small> · '+h(x.knowledge_id)+' · 未评估</small></li>').join('')+'</ul>':'<p>没有匹配的检查项。</p>')+'</details>':'');
 }catch(e){if(generation===dcGeneration)status.textContent='执行失败：'+e.message}
}

function setupKnowledgeRetrieval(){
 const setOptions=(id,options)=>{const el=$('#'+id),old=el.value;el.innerHTML='<option value="">全部</option>'+knowledgeOptions(options,old)};
 setOptions('kr-domain',knowledge.schema.domains.map(x=>[x.id,x.zh]));
 setOptions('dc-domain',knowledge.schema.domains.map(x=>[x.id,x.zh]));
 setOptions('kr-kind',Object.entries(knowledge.schema.types));
 setOptions('kr-reference-kind',knowledge.schema.reference_kinds.map(k=>[k,knowledgeLabels[k]||k]));
 $('[data-kr-related]').hidden=!knowledge.related;
}

let krEmbeddingGeneration=0,krEmbeddingBusy=false;
async function loadEmbeddingStatus(){
 const generation=++krEmbeddingGeneration,root=$('#kr-embedding-items'),status=$('#kr-embedding-status');
 root.innerHTML='';status.textContent='读取索引覆盖…';$('[data-kr-hybrid]').hidden=true;
 try{
   const r=await api(knowledgeRoot+'/embedding-status');
   if(generation!==krEmbeddingGeneration||!$('#cms-knowledge-dialog').open)return;
   status.textContent=(r.ready?'已配置':'未启用或预算配置不完整')+' · '+(r.model||'未配置模型')+' · 当前有效向量 '+r.indexed+' / '+r.eligible+(r.scan_truncated?' · 扫描有上限':'');
   $('[data-kr-hybrid]').hidden=!(r.ready&&can('edit'));
   if(r.ready&&can('edit'))root.innerHTML=r.missing.map(x=>'<p>'+h(x.title)+' <button type="button" data-kr-index="'+h(x.id)+'">建立索引（计费）</button></p>').join('')+(r.missing_truncated?'<p>仅展示前 30 个未索引条目。</p>':'');
 }catch(e){if(generation===krEmbeddingGeneration)status.textContent=e.message}
}
async function indexEmbedding(button){
 if(krEmbeddingBusy||!can('edit')||!confirm('将此已审核知识正文发送给已配置的向量模型并计入 AI 预算？'))return;
 krEmbeddingBusy=true;button.disabled=true;
 try{await api(knowledgeRoot+'/embedding-index',{method:'POST',body:JSON.stringify({id:button.dataset.krIndex})});if($('#cms-knowledge-dialog').open)await loadEmbeddingStatus()}
 catch(e){if($('#cms-knowledge-dialog').open)$('#kr-embedding-status').textContent=e.message}
 finally{krEmbeddingBusy=false;button.disabled=false}
}
async function runHybridRetrieval(button){
 if(krEmbeddingBusy||!can('edit'))return;
 const query={q:$('#kr-q').value.trim(),domain:$('#kr-domain').value,kind:$('#kr-kind').value,locale:$('#kr-locale').value,reference_kind:$('#kr-reference-kind').value,reference_id:$('#kr-reference-id').value.trim()};
 if(!query.q){$('#kr-status').textContent='请输入混合检索查询词。';return}
 if(!confirm('将查询词发送给已配置的向量模型？有有效索引时会计入 AI 预算。'))return;
 krEmbeddingBusy=true;button.disabled=true;const generation=++krState.generation;
 $('#kr-status').textContent='正在混合检索…';$('#kr-results').innerHTML='';$('#kr-pagination').hidden=true;
 try{
   const r=await api(knowledgeRoot+'/hybrid',{method:'POST',body:JSON.stringify(query)});
   if(generation!==krState.generation||!$('#cms-knowledge-dialog').open)return;
   $('#kr-results').innerHTML=r.items.map(retrievalResult).join('')||'<p>没有符合条件的知识。</p>';
   $('#kr-status').textContent=r.method+' · 有效向量 '+r.indexed+' / '+r.eligible+' · 显示 '+r.items.length+' / '+r.total+' 条候选 · '+r.note+(r.scan_truncated?' · 扫描达到上限':'');
 }catch(e){if(generation===krState.generation)$('#kr-status').textContent=e.message+'；可使用普通关键词检索。'}
 finally{krEmbeddingBusy=false;button.disabled=false}
}

async function evaluateKnowledgeRetrieval(button){
 if(button.disabled||!can('view'))return;
 const root=$('#kr-eval-result'),q=$('#kr-eval-q').value.trim(),ids=[...new Set($('#kr-eval-ids').value.split(/[,，\s]+/).filter(Boolean))],top_k=Number($('#kr-eval-k').value);
 if(!q||!ids.length){root.textContent='请填写查询与人工标注相关知识 ID。';return}
 button.disabled=true;root.textContent='正在评估…';
 const generation=krEmbeddingGeneration;
 try{
   const r=await api(knowledgeRoot+'/retrieval-evaluate',{method:'POST',body:JSON.stringify({cases:[{q,expected_ids:ids}],top_k})});
   if(generation!==krEmbeddingGeneration||!$('#cms-knowledge-dialog').open)return;
   const c=r.cases[0],m=c.metrics;
   root.innerHTML='<p>'+h(r.note)+'</p>'+(m?govTable(['指标','结果'],[['Precision@K',(m.precision_at_k*100).toFixed(1)+'%'],['Recall@K',(m.recall_at_k*100).toFixed(1)+'%'],['MRR',m.reciprocal_rank.toFixed(3)],['nDCG@K',m.ndcg_at_k.toFixed(3)]])+'<p>检索结果：'+h(c.returned_ids.join('、')||'无')+'</p>':'<p>无法评估，当前扫描中不存在：'+h(c.unavailable_ids.join('、'))+'</p>')+(r.scan_truncated?'<p>扫描达到上限。</p>':'');
 }catch(e){if(generation===krEmbeddingGeneration)root.textContent=e.message}
 finally{button.disabled=false}
}

function resetRetrieval(){
 resetDesignCapability();
 krState.generation++;krEmbeddingGeneration++;krState.offset=0;krState.query=null;
 $('#kr-eval-result').innerHTML='';$('#kr-embedding-items').innerHTML='';$('#kr-embedding-status').textContent='';$('[data-kr-hybrid]').hidden=true;
 $('#kr-results').innerHTML='';$('#kr-status').textContent='';$('#kr-pagination').hidden=true;
}
function retrievalResult(item){
 const refs=item.references.map(ref=>'<li>'+h(knowledgeLabels[ref.kind]||ref.kind)+' · '+h(ref.title)+' · '+(ref.published?'<a href="?kind='+encodeURIComponent(ref.kind)+'&amp;edit='+encodeURIComponent(ref.id)+'" target="_blank" rel="noopener">查看资源</a>':'关联资源不再发布或不存在')+'</li>').join('');
 const evidence=item.evidence.map(e=>'<li><strong>'+h(knowledgeEvidenceLabels[e.type]||e.type)+'</strong> · '+h(e.observed_on)+'<p>'+h(e.claim)+'</p><p>'+h(e.url)+'</p></li>').join('');
 return '<details class="cms-gov-section"><summary>'+h(item.title)+' · '+h(item.id)+'</summary>'
 +'<p>'+h(knowledge.schema.types[item.type]||item.type)+' · '+h(knowledge.schema.domains.find(d=>d.id===item.domain)?.zh||item.domain)+' · '+h(item.source_locale)+' · 匹配分 '+h(item.score)+'</p>'
 +'<p>命中字段：'+h(item.matched_fields.map(k=>krFields[k]||k).join('、')||'筛选浏览')+'</p>'
 +Object.entries({guidance:'核心知识',applicability:'适用条件',limitations:'限制与例外',implementation:'实施建议'}).filter(([k])=>item[k]).map(([k,label])=>'<h4>'+label+'</h4><p>'+h(item[k])+'</p>').join('')
 +(item.checks.length?'<h4>验收标准</h4><ul>'+item.checks.map(v=>'<li>'+h(v)+'</li>').join('')+'</ul>':'')
 +'<h4>关联资源</h4>'+(refs?'<ul>'+refs+'</ul>':'<p>无关联资源</p>')
 +'<h4>来源证据</h4>'+(evidence?'<ul>'+evidence+'</ul>':'<p>无有效格式的证据</p>')
 +'<p>审核时间：'+h(item.approved_at||'未记录')+'</p><p>快照 SHA-256：'+h(item.snapshot_sha256)+'</p>'
 +'<button type="button" data-knowledge-id="'+h(item.id)+'">进入知识管理（可能含更新草稿）</button></details>';
}
async function runKnowledgeRetrieval(fresh=true){
 if(!can('view')||!knowledge.schema)return;
 if(fresh){
   krState.offset=0;
   krState.query={q:$('#kr-q').value.trim(),domain:$('#kr-domain').value,kind:$('#kr-kind').value,locale:$('#kr-locale').value,reference_kind:$('#kr-reference-kind').value,reference_id:$('#kr-reference-id').value.trim()};
 }
 if(!krState.query)return;
 const generation=++krState.generation,query=new URLSearchParams({...krState.query,offset:String(krState.offset),limit:'10'});
 const status=$('#kr-status'),root=$('#kr-results');
 status.textContent='正在检索已审核快照…';root.innerHTML='';$('#kr-pagination').hidden=true;
 try{
   const r=await api(knowledgeRoot+'/retrieve?'+query);
   if(generation!==krState.generation||!$('#cms-knowledge-dialog').open)return;
   root.innerHTML=r.items.map(retrievalResult).join('')||'<p>没有符合条件的已审核知识；请调整查询词或筛选条件。</p>';
   status.textContent='本次扫描 '+r.scanned_snapshots+' 条快照 · '+r.note+(r.scan_truncated?' 扫描达到上限，结果并非全量。':'')+(r.invalid_snapshots?' 跳过 '+r.invalid_snapshots+' 条异常快照。':'');
   $('#kr-count').textContent='本次匹配 '+r.total+' 条 · 第 '+(Math.floor(r.offset/r.limit)+1)+' 页';
   $('[data-kr-prev]').disabled=r.offset===0;$('[data-kr-next]').disabled=r.offset+r.limit>=r.total;
   $('#kr-pagination').hidden=r.total===0;
 }catch(e){if(generation===krState.generation)status.textContent='检索失败：'+e.message}
}

async function openKnowledge(related=null){
 if(!can('view'))return;
 knowledge.related=related&&related.kind&&related.id?related:null;
 const d=$('#cms-knowledge-dialog');if(!d.open)d.showModal();
 knowledgeNote('正在读取知识中心…');
 try{knowledge.schema=await api(knowledgeRoot+'/schema');resetRetrieval();setupKnowledgeRetrieval();knowledge.offset=0;await knowledgeList()}catch(e){knowledgeNote(e.message)}
}
async function knowledgeList(){
 knowledge.dirty=false;knowledge.item=null;
 $('#knowledge-editor-pane').hidden=true;$('#knowledge-list-pane').hidden=false;
 const generation=++knowledge.listGeneration,related=knowledge.related;
 const banner=$('#knowledge-related-banner');banner.hidden=!related;
 banner.innerHTML=related?'<span>关联资源：'+h(knowledgeLabels[related.kind]||related.kind)+' · '+h(related.id)+'</span><button type="button" data-knowledge-clear-related>查看全部知识</button>':'';
 $('.cms-knowledge-toolbar').hidden=!!related;
 $('[data-kr-related]').hidden=!related;
 const query=new URLSearchParams(related?{...related,offset:String(knowledge.offset),limit:'30'}:{q:$('#knowledge-query').value.trim(),status:$('#knowledge-filter').value,offset:String(knowledge.offset),limit:'30'});
 knowledgeNote('正在读取知识…');
 try{
   const r=await api(knowledgeRoot+(related?'/related':'')+'?'+query);
   if(generation!==knowledge.listGeneration||!$('#cms-knowledge-dialog').open)return;
   knowledge.total=r.total;
   $('#knowledge-items').innerHTML=(r.items||[]).map(x=>'<button class="cms-knowledge-item" type="button" data-knowledge-id="'+h(x.slug)+'"><div><strong>'+h(x.title)+'</strong><small>'+h(related?'资源关联':(knowledge.schema.types[x.type]||x.type)+' · '+(knowledge.schema.domains.find(d=>d.id===x.domain)?.zh||x.domain))+'</small></div><span>'+h(knowledgeStatus[x.status]||x.status)+' · v'+h(x.revision)+(related?' · '+h(x.approved_reference?'已审核快照关联':'仅当前草稿关联'):'')+'</span></button>').join('')||(related?'<p class="cms-knowledge-empty">此资源暂无关联知识。</p>':'<p class="cms-knowledge-empty">暂无知识条目。可先积累有证据的设计规则、方法和反面案例。</p>');
   $('#knowledge-count').textContent='共 '+r.total+' 条';
   $('[data-knowledge-prev]').disabled=knowledge.offset===0;
   $('[data-knowledge-next]').disabled=knowledge.offset+30>=r.total;
   $('[data-knowledge-new]').hidden=!can('edit');
   knowledgeNote('');
 }catch(e){knowledgeNote(e.message)}
}
function knowledgeEvidenceRow(e={},editable=true){
 const disabled=editable?'':' disabled';
 return '<div class="cms-knowledge-evidence-row" data-k-evidence><label>证据类型<select data-k-type'+disabled+'>'+knowledgeOptions(knowledge.schema.evidence_types.map(k=>[k,knowledgeEvidenceLabels[k]||k]),e.type||'published-reference')+'</select></label><label>观察日期<input data-k-date type="date" value="'+h(e.observed_on||'')+'"'+disabled+'></label><label class="cms-k-full">来源 URL<input data-k-url type="url" maxlength="2000" value="'+h(e.url||'')+'"'+disabled+' placeholder="https://…"></label><label class="cms-k-full">支持的具体论点<textarea data-k-claim maxlength="1000" rows="2"'+disabled+'>'+h(e.claim||'')+'</textarea></label>'+(editable?'<button type="button" data-k-remove>移除证据</button>':'')+'</div>';
}
function knowledgeReferenceRow(r={},editable=true){
 const disabled=editable?'':' disabled';
 return '<div class="cms-knowledge-ref-row" data-k-reference><label>资源类型<select data-k-kind'+disabled+'>'+knowledgeOptions(knowledge.schema.reference_kinds.map(k=>[k,knowledgeLabels[k]||k]),r.kind||'site')+'</select></label><label>资源 ID<input data-k-id maxlength="111" value="'+h(r.id||'')+'"'+disabled+' placeholder="例如 fictiv"></label>'+(editable?'<button type="button" data-k-remove>移除</button>':'')+'</div>';
}
function renderKnowledge(item){
 aiWorkspace.generation++;aiWorkspace.result=null;aiWorkspace.enabled=false;
 knowledge.item=item;knowledge.dirty=false;
 const p=item.payload||{},editable=can('edit'),disabled=editable?'':' disabled';
 const field=(key,label,rows,max)=>'<label>'+label+'<textarea id="knowledge-'+key+'" rows="'+rows+'" maxlength="'+max+'"'+disabled+'>'+h(p[key]||'')+'</textarea></label>';
 const existing=!!item.slug,review=can('review');
 const diffPanel=existing?'<details class="cms-knowledge-history"><summary>知识版本对比</summary><div class="cms-knowledge-usage-head"><label>对比基线<select id="knowledge-diff-revision"><option value="0">当前已审核快照</option>'+knowledgeOptions((item.history||[]).map(v=>[String(v.revision),'v'+v.revision+' · '+v.action]),'0')+'</select></label><button type="button" data-knowledge-diff>查看字段差异</button></div><div id="knowledge-diff-result" aria-live="polite"></div></details>':'';
 const previous=item.approved?'<details class="cms-knowledge-history"><summary>上次审核通过的快照</summary><pre>'+h(JSON.stringify(item.approved,null,2))+'</pre></details>':'';
 const history=(item.history||[]).map(v=>'<div><span>v'+h(v.revision)+' · '+h(({create:'新建',save:'修改',submit:'提交审核',approve:'通过审核',reject:'退回',archive:'归档',restore:'恢复'})[v.action]||v.action)+' · '+h(v.created_at)+'</span>'+(v.reason?'<p>'+h(v.reason)+'</p>':'')+(editable?'<button type="button" data-k-restore="'+h(v.revision)+'">恢复为草稿</button>':'')+'</div>').join('');
 $('#knowledge-editor').innerHTML='<button type="button" data-knowledge-back>← 返回知识列表</button><h3>'+h(existing?p.title:'新建知识')+'</h3><p>'+h(existing?(knowledgeStatus[item.status]||item.status)+' · v'+item.revision:'尚未保存')+'</p>'
  +'<form id="knowledge-form" class="cms-knowledge-form"><label>知识 ID<input id="knowledge-slug" value="'+h(item.slug||'')+'" maxlength="111" placeholder="responsive-card"'+(existing||!editable?' disabled':'')+'></label><label>知识标题<input id="knowledge-title" value="'+h(p.title||'')+'" maxlength="160"'+disabled+'></label><div class="cms-knowledge-grid"><label>知识类型<select id="knowledge-type"'+disabled+'>'+knowledgeOptions(Object.entries(knowledge.schema.types),p.type||'rule')+'</select></label><label>领域<select id="knowledge-domain"'+disabled+'>'+knowledgeOptions(knowledge.schema.domains.map(d=>[d.id,d.zh]),p.domain||'ui-architecture')+'</select></label><label>原文语言<select id="knowledge-locale"'+disabled+'>'+knowledgeOptions([['en','English'],['zh','中文']],p.source_locale||'zh')+'</select></label></div>'
  +field('guidance','核心知识 / 设计指导',4,4000)+(editable?'<button type="button" data-k-similar>检查相似知识（不消耗 AI 额度）</button><div id="knowledge-similar-result" aria-live="polite"></div>':'')+field('applicability','适用条件',3,2000)+field('limitations','限制与例外',3,2000)+field('implementation','实现建议',3,3000)
  +'<label>验收标准（每行一条）<textarea id="knowledge-checks" rows="3"'+disabled+'>'+h((p.checks||[]).join('\n'))+'</textarea></label>'
  +(editable?aiPanel():'')
  +'<section class="cms-knowledge-section"><h4>关联资源</h4><p>填写现有网站、模块、模式或文章的稳定 ID；提交审核时校验是否存在且已发布。</p><div id="knowledge-refs">'+(p.references||[]).map(r=>knowledgeReferenceRow(r,editable)).join('')+'</div>'+(editable?'<button type="button" data-k-add-ref>＋ 关联资源</button>':'')+'</section>'
  +'<section class="cms-knowledge-section"><h4>研究证据</h4><p>至少一条来源与具体论点，审核员需核实真实性；不自动生成证据。</p><div id="knowledge-evidence">'+(p.evidence||[]).map(e=>knowledgeEvidenceRow(e,editable)).join('')+'</div>'+(editable?'<button type="button" data-k-add-evidence>＋ 添加证据</button>':'')+'</section>'
  +'<div class="cms-dialog-actions cms-knowledge-actions">'+(editable?'<button type="submit">保存草稿</button>':'')+(editable&&existing&&item.status==='draft'?'<button type="button" data-k-action="submit">提交审核</button>':'')+(review&&existing&&item.status==='review'?'<button type="button" data-k-action="approve">审核通过</button><button type="button" data-k-action="reject">退回修改</button>':'')+(review&&existing&&item.approved?'<button type="button" data-k-action="archive">归档</button>':'')+'</div></form>'+diffPanel+previous+(history?'<details class="cms-knowledge-history"><summary>版本记录</summary>'+history+'</details>':'');
 $('#knowledge-list-pane').hidden=true;$('#knowledge-editor-pane').hidden=false;
}
function readKnowledge(){
 const value=id=>$('#knowledge-'+id).value.trim();
 return {title:value('title'),type:value('type'),domain:value('domain'),source_locale:value('locale'),guidance:value('guidance'),applicability:value('applicability'),limitations:value('limitations'),implementation:value('implementation'),checks:value('checks').split('\n').map(x=>x.trim()).filter(Boolean),references:$$('[data-k-reference]').map(r=>({kind:$('[data-k-kind]',r).value,id:$('[data-k-id]',r).value.trim()})),evidence:$$('[data-k-evidence]').map(r=>({type:$('[data-k-type]',r).value,observed_on:$('[data-k-date]',r).value,url:$('[data-k-url]',r).value.trim(),claim:$('[data-k-claim]',r).value.trim()}))};
}
async function selectKnowledge(slug){
 knowledgeNote('读取知识…');
 try{renderKnowledge(await api(knowledgeRoot+'/'+encodeURIComponent(slug)));knowledgeNote('')}catch(e){knowledgeNote(e.message)}
}
async function mutateKnowledge(action,revision){
 if(knowledge.busy)return;
 const item=knowledge.item;if(!item)return;
 if(action!=='save'&&knowledge.dirty){knowledgeNote('请先保存当前修改，再执行审核或恢复。');return}
 let reason='';
 if(action==='reject'){reason=prompt('请输入退回原因（至少 4 字）')||'';if(reason.trim().length<4)return}
 if(action==='archive'&&!confirm('归档后，已审核快照将不再可用。确定继续？'))return;
 if(action==='restore'&&!confirm('将历史版本恢复为新草稿？'))return;
 knowledge.busy=true;knowledgeNote('正在提交…');
 const controls=$$('#knowledge-editor button,#knowledge-editor input,#knowledge-editor select,#knowledge-editor textarea').map(el=>[el,el.disabled]);
 let persisted=false;
 try{
   let path=knowledgeRoot,method='POST',body;
   if(action==='save'){
     const payload=readKnowledge();
     if(item.slug){path+='/'+encodeURIComponent(item.slug);method='PUT';body={payload,expected_revision:item.revision}}
     else body={slug:$('#knowledge-slug').value.trim(),payload};
   }else{path+='/'+encodeURIComponent(item.slug)+'/'+action;body={expected_revision:item.revision};if(action==='reject')body.reason=reason;if(action==='restore')body.revision=revision}
   controls.forEach(([el])=>el.disabled=true);
   const r=await api(path,{method,body:JSON.stringify(body)});persisted=true;knowledge.dirty=false;
   // If the refresh fails, keep the committed ID/revision to prevent duplicate creation.
   knowledge.item={...item,slug:r.slug,revision:r.revision,status:r.status,payload:body.payload||item.payload};
   renderKnowledge(knowledge.item);
   await selectKnowledge(r.slug);
 }catch(e){knowledgeNote((persisted?'保存成功，刷新失败：':'操作未完成：')+e.message)}
 finally{knowledge.busy=false;controls.forEach(([el,old])=>{if(el.isConnected)el.disabled=old})}
}

/* V139: explicit resource selection and preview-only model suggestion. */
const aiWorkspace={generation:0,resource:null,result:null,enabled:false};
function aiPanel(){
 return '<details class="cms-knowledge-section cms-knowledge-ai"><summary>AI 研究助手 / 资源选择器 <small>选填 · 不自动保存</small></summary><p>搜索已发布案例。可直接关联资源，或在模型已配置时生成草稿建议。仅将所选资源的部分公开文本发送给模型服务，不发送截图、草稿或用户资料。</p><div class="cms-knowledge-grid"><label>资源类型<select id="knowledge-ai-kind">'+knowledgeOptions(Object.entries(knowledgeLabels),'site')+'</select></label><label>搜索资源<input id="knowledge-ai-query" maxlength="160" placeholder="名称或 ID"></label><button type="button" data-ai-search>搜索</button></div><label>选择资源<select id="knowledge-ai-resource"><option value="">先搜索资源</option></select></label><div class="cms-knowledge-actions"><button type="button" data-ai-link>关联选中资源</button><button type="button" data-ai-generate>生成 AI 建议</button></div><p id="knowledge-ai-status" role="status" aria-live="polite">未检查模型配置</p><div id="knowledge-ai-preview" hidden></div></details>';
}
async function aiSearch(){
 const panel=$('.cms-knowledge-ai');if(!panel)return;
 const generation=++aiWorkspace.generation;
 aiWorkspace.resource=null;aiWorkspace.result=null;
 $('#knowledge-ai-preview').hidden=true;
 const status=$('#knowledge-ai-status'),select=$('#knowledge-ai-resource');
 status.textContent='搜索中…';select.innerHTML='<option value="">读取中…</option>';
 const kind=$('#knowledge-ai-kind').value,q=$('#knowledge-ai-query').value.trim();
 try{
   const params=new URLSearchParams({kind,q,limit:'50'});
   const [r,c]=await Promise.all([api('/api/admin/knowledge-ai/resources?'+params),api('/api/admin/knowledge-ai/status')]);
   if(generation!==aiWorkspace.generation||!panel.isConnected)return;
   select.innerHTML='<option value="">选择一个资源</option>'+r.items.map(x=>'<option value="'+h(x.id)+'">'+h(x.title)+' · '+h(x.id)+'</option>').join('');
   select.dataset.kind=kind;
   aiWorkspace.enabled=c.enabled;
   status.textContent='找到 '+r.total+' 条'+(r.total>50?'，请缩小搜索范围':'')+'；'+(c.enabled?'模型已启用 · '+c.provider+' / '+c.model:'模型尚未启用，仍可手动关联资源');
   $('[data-ai-generate]',panel).disabled=!c.enabled;
 }catch(e){if(generation===aiWorkspace.generation&&panel.isConnected){status.textContent=e.message;select.innerHTML='<option value="">搜索失败</option>';aiWorkspace.enabled=false;}}
}
function aiSelected(){
 const el=$('#knowledge-ai-resource');
 if(!el||!el.value||!knowledgeLabels[el.dataset.kind])return null;
 return {kind:el.dataset.kind,id:el.value};
}
function aiAddRef(ref){
 if(!ref)return false;
 if($$('[data-k-reference]').some(r=>$('[data-k-kind]',r).value===ref.kind&&$('[data-k-id]',r).value.trim()===ref.id))return true;
 if($$('[data-k-reference]').length>=40){knowledgeNote('最多 40 条关联');return false}
 $('#knowledge-refs').insertAdjacentHTML('beforeend',knowledgeReferenceRow(ref));knowledge.dirty=true;return true;
}
async function aiGenerate(){
 const panel=$('.cms-knowledge-ai'),ref=aiSelected();
 if(!panel||!ref||knowledge.busy||!can('edit')){knowledgeNote('请先搜索并选择资源');return}
 if(!aiWorkspace.enabled){$('#knowledge-ai-status').textContent='模型尚未配置启用';return}
 if(!confirm('将选中资源的公开文本发送至模型服务，消耗一次 AI 请求额度。继续？'))return;
 const generation=++aiWorkspace.generation;
 knowledge.busy=true;
 const status=$('#knowledge-ai-status'),preview=$('#knowledge-ai-preview');
 const controls=$$('#knowledge-editor button,#knowledge-editor input,#knowledge-editor select,#knowledge-editor textarea').map(el=>[el,el.disabled]);
 controls.forEach(([el])=>el.disabled=true);
 preview.hidden=true;status.textContent='正在生成建议…';
 try{
   const data=await api('/api/admin/knowledge-ai/suggest',{method:'POST',body:JSON.stringify({...ref,language:$('#knowledge-locale').value})});
   if(generation!==aiWorkspace.generation||!panel.isConnected)return;
   aiWorkspace.result=data;
   const labels={title:'标题',guidance:'核心知识',applicability:'适用条件',limitations:'限制与例外',implementation:'实现建议',checks:'验收标准'};
   preview.innerHTML='<h4>待核实的 AI 建议</h4><p>'+h(data.note)+'</p>'+Object.entries(labels).filter(([key])=>data.suggestion[key]?.length).map(([key,label])=>'<div><strong>'+label+'</strong><p>'+h(Array.isArray(data.suggestion[key])?data.suggestion[key].join('\n'):data.suggestion[key])+'</p></div>').join('')+'<p>建议分类：'+h(knowledge.schema.types[data.suggestion.type]||data.suggestion.type)+' / '+h(knowledge.schema.domains.find(x=>x.id===data.suggestion.domain)?.zh||data.suggestion.domain)+'</p>'+similarKnowledgeHtml(data.similar_knowledge)+'<button type="button" data-ai-apply>填入空白字段并关联来源</button>';
   preview.insertAdjacentHTML('beforeend',aiFeedbackHtml(data.request_id));
   preview.hidden=false;status.textContent='建议已生成，尚未保存；请逐项核对。';
 }catch(e){if(panel.isConnected)status.textContent=e.message}
 finally{knowledge.busy=false;controls.forEach(([el,old])=>{if(el.isConnected)el.disabled=old})}
}

function similarKnowledgeHtml(data){
 if(!data)return '';
 const rows=data.items||[];
 return '<section class="cms-knowledge-similar"><h4>相似知识 / 复用候选</h4><p>'+h(data.note)+(data.truncated?' · 检索范围有限':'')+'</p>'+
 (rows.length?rows.map(x=>'<div><strong>'+h(x.title)+'</strong><small>'+h(x.slug)+' · '+h(x.version==='approved'?'已审核快照':'草稿')+' · '+h(knowledgeStatus[x.status]||x.status)+'</small><p>'+h([x.exact_title?'标题相同':'',x.shared_reference?'同一参考资源':'','标题相似 '+Math.round(x.title_similarity*100)+'%','正文相似 '+Math.round(x.guidance_similarity*100)+'%'].filter(Boolean).join(' · '))+'</p><button type="button" data-k-similar-open="'+h(x.slug)+'">查看已有知识</button></div>').join(''):'<p>本次未发现候选，不代表不存在重复。</p>')+'</section>';
}
async function checkSimilarKnowledge(){
 if(!can('edit')||knowledge.busy||!knowledge.item)return;
 const item=knowledge.item,root=$('#knowledge-similar-result');
 if(!root)return;
 const title=$('#knowledge-title').value.trim(),guidance=$('#knowledge-guidance').value.trim();
 if(!title&&!guidance){root.textContent='请先填写标题或核心知识。';return}
 root.textContent='正在本地查重…';
 try{
   const data=await api(knowledgeRoot+'/similar',{method:'POST',body:JSON.stringify({title,guidance,exclude:item.slug||null})});
   if(knowledge.item!==item||!root.isConnected)return;
   if(title!==$('#knowledge-title').value.trim()||guidance!==$('#knowledge-guidance').value.trim()){root.textContent='知识内容已修改，请重新检查。';return}
   root.innerHTML=similarKnowledgeHtml(data);
 }catch(e){if(root.isConnected)root.textContent=e.message}
}

function aiApply(){
 const result=aiWorkspace.result;if(!result||!can('edit'))return;
 if(result.similar_knowledge?.items?.length&&!confirm('存在相似知识候选，请先查看是否可以复用。仍要填入当前草稿吗？'))return;
 const wasBlank=!$('#knowledge-title').value.trim(),s=result.suggestion;
 for(const key of ['title','guidance','applicability','limitations','implementation','checks']){
   const el=$('#knowledge-'+key);
   if(el&&!el.value.trim()&&s[key])el.value=Array.isArray(s[key])?s[key].join('\n'):s[key];
 }
 if(wasBlank&&!knowledge.item.slug){
   $('#knowledge-type').value=s.type;
   $('#knowledge-domain').value=s.domain;
 }
 aiAddRef(result.reference);
 knowledge.dirty=true;$('#knowledge-ai-status').textContent='已填入空白字段。请检查内容、补充人工核实的证据，再手动保存。';
 $('#knowledge-ai-preview').hidden=true;aiWorkspace.result=null;
}


const aiTaskLabels={suggest:'知识提取',research:'文字研究',vision:'视觉分析',classify:'领域推荐',translate:'双语翻译'};
const aiQualityLabels={pending:'待确认',validated:'结构校验通过',empty:'无建议',request_failed:'调用或校验失败'};
const aiFeedbackLabels={useful:'有参考价值',needs_revision:'需要修订',incorrect:'存在错误'};
function aiFeedbackHtml(id){
 if(!id||!can('review'))return '';
 return '<div class="cms-ai-feedback" data-ai-feedback-id="'+h(id)+'"><small>审核员反馈（评价建议本身，不代表审核发布）</small><div>'+Object.entries(aiFeedbackLabels).map(([key,label])=>'<button type="button" data-ai-rating="'+key+'">'+h(label)+'</button>').join('')+'</div><p data-ai-feedback-status role="status" aria-live="polite"></p></div>';
}
async function submitAiFeedback(button){
 if(!can('review'))return;
 const root=button.closest('[data-ai-feedback-id]');if(!root)return;
 const buttons=$$('[data-ai-rating]',root),status=$('[data-ai-feedback-status]',root);
 if(buttons.some(b=>b.disabled))return;
 buttons.forEach(b=>b.disabled=true);
 try{
  const r=await api('/api/admin/knowledge-ai/feedback',{method:'POST',body:JSON.stringify({request_id:root.dataset.aiFeedbackId,rating:button.dataset.aiRating})});
  status.textContent='已记录：'+(aiFeedbackLabels[r.rating]||r.rating);
 }catch(e){status.textContent=e.message}
 finally{buttons.forEach(b=>b.disabled=false)}
}
function governanceHtml(g){
 const dollars=v=>v==null?'未配置 / 未知':'$'+(Number(v)/1000000).toFixed(6);
 const counts={};for(const row of g.groups||[]){const task=counts[row.task]||(counts[row.task]={calls:0,validated:0,empty:0,failed:0,feedback:0,useful:0});task.calls+=row.calls;if(row.quality==='validated')task.validated+=row.calls;if(row.quality==='empty')task.empty+=row.calls;if(row.quality==='request_failed')task.failed+=row.calls;if(row.feedback)task.feedback+=row.calls;if(row.feedback==='useful')task.useful+=row.calls}
 return '<section class="cms-ai-governance"><h4>成本估算与预算（USD）</h4><div class="cms-knowledge-usage-metrics">'+[['今日已估算金额',dollars(g.today_estimated_micros)],['未知费用预留',dollars(g.today_held_micros)],['每日估算预算',dollars(g.policy.budget_micros)],['费用未知请求',g.today_unknown],['输入 / 百万 Token',dollars(g.policy.input_rate)],['输出 / 百万 Token',dollars(g.policy.output_rate)]].map(([label,v])=>'<div><small>'+h(label)+'</small><strong>'+h(v)+'</strong></div>').join('')+'</div><p>'+h(g.note)+'</p><h4>任务质量统计（所选区间）</h4><div class="cms-knowledge-usage-table"><table><thead><tr><th>任务</th><th>请求</th><th>校验通过</th><th>无建议</th><th>失败</th><th>有价值 / 已评价</th></tr></thead><tbody>'+Object.entries(aiTaskLabels).map(([key,label])=>{const v=counts[key]||{};return '<tr><td>'+h(label)+'</td>'+['calls','validated','empty','failed'].map(k=>'<td>'+h(v[k]||0)+'</td>').join('')+'<td>'+h((v.useful||0)+' / '+(v.feedback||0))+'</td></tr>'}).join('')+'</tbody></table></div><p>没有人工评价的请求不计入评价结果；结构校验不是准确率。</p><details><summary>提示词模板与版本（只读）</summary>'+(g.prompts||[]).map(p=>'<details class="cms-ai-prompt"><summary>'+h(aiTaskLabels[p.task]||p.task)+' · '+h(p.version)+'</summary><pre>'+h(p.template)+'</pre></details>').join('')+'</details><details><summary>最近 30 条调用元数据</summary><div class="cms-knowledge-usage-table"><table><thead><tr><th>时间</th><th>任务</th><th>模型 / 版本</th><th>校验</th><th>反馈</th><th>估算费用</th></tr></thead><tbody>'+(g.recent||[]).map(r=>'<tr><td>'+h(r.created_at)+'</td><td>'+h(aiTaskLabels[r.task]||r.task)+'</td><td>'+h(r.model)+' / '+h(r.prompt_version)+'</td><td>'+h(aiQualityLabels[r.quality]||r.quality)+'</td><td>'+h(aiFeedbackLabels[r.feedback]||'未评价')+'</td><td>'+h(dollars(r.estimated_micros))+'</td></tr>').join('')+'</tbody></table></div></details></section>';
}

async function loadKnowledgeUsage(){
 const root=$('#knowledge-usage-result');if(!root)return;
 root.textContent='正在读取实际调用数据…';
 const days=$('#knowledge-usage-days').value;
 try{
   const [c,u,g]=await Promise.all([api('/api/admin/knowledge-ai/status'),api('/api/admin/knowledge-ai/usage?days='+days),api('/api/admin/knowledge-ai/governance?days='+days).catch(e=>({error:e.message}))]);
   if(!$('#cms-knowledge-dialog').open)return;
   const t=u.today;
   const metrics=[['今日请求',t.requests+' / '+u.daily_limit],['剩余额度',u.remaining],['成功 / 失败',t.success+' / '+t.failed],['待确认 / 未追踪',t.pending+' / '+t.untracked],['已记录输入 Token',t.measured?t.input_tokens.toLocaleString():'—'],['已记录输出 Token',t.measured?t.output_tokens.toLocaleString():'—']];
   root.innerHTML='<p><strong>'+h(c.enabled?'模型已启用':'模型未启用')+'</strong> · '+h(c.provider)+(c.model?' / '+h(c.model):'')+'</p><p>开关：'+(c.switch_on?'开启':'关闭')+' · 密钥：'+(c.key_configured?'已配置':'未配置')+' · 模型：'+(c.model_configured?'已配置':'未配置')+'。密钥只在服务端管理。</p><div class="cms-knowledge-usage-metrics">'+metrics.map(([label,v])=>'<div><small>'+h(label)+'</small><strong>'+h(v)+'</strong></div>').join('')+'</div><p>每次最大输出 '+h(u.max_output_tokens)+' Token；统计按 UTC 日期。'+h(u.note)+'</p><div class="cms-knowledge-usage-table"><table><thead><tr><th>UTC 日期</th><th>请求</th><th>成功</th><th>失败</th><th>已记录 Token（输入 / 输出）</th></tr></thead><tbody>'+u.days.map(d=>'<tr><td>'+h(d.day)+'</td><td>'+h(d.requests)+'</td><td>'+h(d.success)+'</td><td>'+h(d.failed)+'</td><td>'+h(d.measured?d.input_tokens+' / '+d.output_tokens:'—')+'</td></tr>').join('')+'</tbody></table></div>';
   root.insertAdjacentHTML('beforeend',g.error?'<p>预算或质量统计读取失败：'+h(g.error)+'</p>':governanceHtml(g));
 }catch(e){root.textContent='统计读取失败：'+e.message}
}
async function loadKnowledgeDiff(){
 const item=knowledge.item,root=$('#knowledge-diff-result');if(!item?.slug||!root)return;
 root.textContent='正在读取版本差异…';
 const revision=Number($('#knowledge-diff-revision').value);
 try{
   const data=await api(knowledgeRoot+'/'+encodeURIComponent(item.slug)+'/diff?revision='+revision);
   if(knowledge.item?.slug!==item.slug||!root.isConnected)return;
   if(data.revision!==item.revision){root.textContent='当前版本已变化，请重新打开条目。';return}
   const label={title:'标题',guidance:'核心知识',applicability:'适用条件',limitations:'限制与例外',implementation:'实现建议',checks:'验收标准',references:'关联资源',evidence:'证据',type:'知识类型',domain:'知识领域',source_locale:'原文语言'};
   const display=v=>v==null?'—':typeof v==='string'?v:JSON.stringify(v,null,2);
   root.innerHTML='<p>'+h(data.baseline_exists?'与所选版本比较':'尚无已审核快照，以下为新增字段')+' · '+data.changed.length+' 项变更。仅比较服务器已保存草稿。</p>'+data.changed.map(x=>'<section class="cms-knowledge-diff"><strong>'+h(label[x.field]||x.field)+'</strong><div><div><small>基线</small><pre>'+h(display(x.before))+'</pre></div><div><small>当前草稿</small><pre>'+h(display(x.after))+'</pre></div></div></section>').join('');
 }catch(e){root.textContent=e.message}
}


/* V140: read-only asset governance; no new edits or deletion paths. */
const govKinds={...knowledgeLabels,knowledge:'设计知识'};
const govCodes={missing_required:'基础字段缺失',identity_mismatch:'资源 ID 不一致',missing_reference:'关联资源不存在',invalid_reference:'关联格式无效',unclassified_reference:'关联类型待识别',invalid_metadata:'研究元数据无效',invalid_source_url:'来源地址格式无效',invalid_record:'记录结构无效',no_modules:'尚无页面模块',duplicate_tags:'文章标签重复',translation_incomplete:'双语内容未完整',translation_invalid:'译文结构待检查',future_evidence_date:'证据日期晚于当前日期',evidence_review_due:'证据超过复查阈值',broken_approved_reference:'已审核知识关联失效',invalid_approved_snapshot:'审核快照异常'};
Object.assign(govCodes,{capture_missing_reference:'未设置截图',capture_missing:'截图文件不存在',capture_invalid:'截图损坏或格式不支持',capture_unreadable:'截图无法读取',capture_unsupported_reference:'截图引用不受支持',capture_low_pixels:'截图尺寸低于复查阈值'});

function govEvidence(r){
 if(!r)return '';
 const labels={invalid:'结构或关联无效',duplicate:'完全重复',future:'观察日期在未来',review_due:'超过 365 天待复查',within_365_days:'365 天内'};
 const review=r.review_items.map(x=>'<tr><td>'+h(govKinds[x.kind]||x.kind)+'</td><td>'+h(x.id)+'</td><td>'+h(x.field)+'</td><td>'+h(x.observed_on||'—')+'</td><td>'+h(labels[x.status]||x.status)+'</td><td><a href="?kind='+encodeURIComponent(x.kind)+'&amp;edit='+encodeURIComponent(x.id)+'&amp;focus=evidence" target="_blank" rel="noopener">打开资源</a></td></tr>').join('');
 return '<h3>字段证据复查</h3>'+govMetrics([['证据条目',r.total_evidence],['有证据资源',r.resources.with_evidence||0],['未登记资源',r.resources.no_evidence||0],['待复查证据',r.review_count]])
 +'<p class="cms-gov-note">'+h(r.note)+'</p>'
 +govDetails('证据状态分布',govTable(['状态','条数'],Object.entries(r.status_counts).map(([k,v])=>[labels[k]||k,v])))
 +govDetails('字段复查清单 · '+r.review_count,'<div class="cms-governance-table"><table><thead><tr><th>资源类型</th><th>ID</th><th>字段</th><th>观察日期</th><th>状态</th><th>处理</th></tr></thead><tbody>'+review+'</tbody></table></div>'+(r.review_items_truncated?'<p>仅展示前 500 条复查记录。</p>':''));
}


const govPairKinds={exact_guidance:'核心内容相同',related_title:'标题相近',similar_guidance:'核心内容相近',shared_context:'同领域共享资源'};
const govPairDecisions={distinct:'保留独立知识',duplicate:'确认重复',conflict:'确认观点冲突',needs_revision:'需要补充或修订'};
function govKnowledgeLink(slug){
 return '<a href="?workspace=knowledge&amp;knowledge='+encodeURIComponent(slug)+'" target="_blank" rel="noopener">打开知识</a>';
}
function govKnowledgeCandidates(r){
 if(!r)return '';
 const rows=r.items.map(p=>'<tr><td>'+h(p.left.title)+' / '+h(p.right.title)+'</td><td>'+h(govPairKinds[p.kind]||p.kind)+'</td><td>'+h(Math.round(p.title_similarity*100))+'% / '+h(Math.round(p.guidance_similarity*100))+'%</td><td>'+h(p.review?govPairDecisions[p.review.decision]:'待人工复查')+'</td><td><button type="button" data-gov-pair-left="'+h(p.left.slug)+'" data-gov-pair-right="'+h(p.right.slug)+'">对照复查</button></td></tr>').join('');
 return '<h3>知识重复与冲突复查</h3>'+govMetrics([['已审核快照',r.eligible_snapshots],['本次扫描',r.scanned_snapshots],['候选关系',r.candidate_count],['待人工判断',r.review_counts.pending||0]])+'<p class="cms-gov-note">'+h(r.note)+'</p>'
 +(r.scan_truncated||r.items_truncated?'<p class="cms-gov-note">扫描或展示达到上限；不代表所有知识均已覆盖。</p>':'')
 +govDetails('人工复查结论',govTable(['结论','数量'],Object.entries(r.review_counts).map(([key,n])=>[govPairDecisions[key]||'待人工复查',n])))
 +govDetails('知识候选清单','<div class="cms-governance-table"><table><thead><tr><th>知识条目</th><th>线索</th><th>标题 / 正文相似度</th><th>处理状态</th><th>操作</th></tr></thead><tbody>'+rows+'</tbody></table></div>')+'<div id="gov-pair-detail"></div>';
}
let govPairGeneration=0;
async function openGovPair(left,right){
 const root=$('#gov-pair-detail');if(!root)return;
 const generation=++govPairGeneration;
 root.innerHTML='<p role="status">正在读取当前已审核快照…</p>';
 root.scrollIntoView({block:'nearest'});
 try{
   const p=await api('/api/admin/content/governance/knowledge-pair?'+new URLSearchParams({left,right}));
   if(generation!==govPairGeneration||!root.isConnected)return;
   const fields={title:'知识标题',domain:'领域',type:'类型',source_locale:'原文语言',guidance:'核心内容',applicability:'适用条件',limitations:'限制与例外',implementation:'实施建议',checks:'验收标准',references:'关联资源',evidence:'证据'};
   const display=v=>typeof v==='string'?v:JSON.stringify(v,null,2);
   root.innerHTML='<section class="cms-gov-section"><h3>已审核知识对照</h3><p>请结合适用条件与证据判断；相似度不能直接证明重复或冲突。</p>'+govTable(['字段',p.left.slug,p.right.slug],Object.entries(fields).map(([key,label])=>[label,display(p.left[key]),display(p.right[key])]))
    +'<p>'+govKnowledgeLink(p.left.slug)+' · '+h(p.left.slug)+'　/　'+govKnowledgeLink(p.right.slug)+' · '+h(p.right.slug)+'</p>'
    +(p.review?'<p>已记录：'+h(govPairDecisions[p.review.decision])+' · '+h(p.review.reviewed_at)+'</p><p>'+h(p.review.reason)+'</p>':can('review')?'<div class="cms-governance-filters"><label>人工结论<select id="gov-pair-decision"><option value="">请选择</option>'+Object.entries(govPairDecisions).map(([k,v])=>'<option value="'+k+'">'+h(v)+'</option>').join('')+'</select></label><label>判断依据<textarea id="gov-pair-reason" rows="3" maxlength="1000"></textarea></label></div><button type="button" data-gov-pair-save data-left="'+h(p.left.slug)+'" data-right="'+h(p.right.slug)+'" data-fingerprint="'+h(p.fingerprint)+'">记录人工结论</button>':'<p>仅审核员可记录结论。</p>')+'<p id="gov-pair-status" role="status"></p></section>';
   root.scrollIntoView({block:'nearest'});
 }catch(e){if(generation===govPairGeneration&&root.isConnected)root.textContent=e.message}
}
async function saveGovPair(b){
 if(!can('review')||b.disabled)return;
 const status=$('#gov-pair-status'),decision=$('#gov-pair-decision')?.value,reason=$('#gov-pair-reason')?.value.trim();
 if(!decision||!reason||reason.length<4){status.textContent='请选择结论并填写至少 4 字判断依据。';return}
 if(!confirm('记录此版本的人工复查结论？不会自动合并、归档或修改知识。'))return;
 b.disabled=true;
 try{
   await api('/api/admin/content/governance/knowledge-pair',{method:'POST',body:JSON.stringify({left:b.dataset.left,right:b.dataset.right,fingerprint:b.dataset.fingerprint,decision,reason})});
   message('人工结论已记录，未修改知识内容。');await openGovernance();
 }catch(e){if(status.isConnected)status.textContent=e.message;b.disabled=false}
}
function govIssueLink(x){
 if(x.kind==='knowledge')return govKnowledgeLink(x.id);
 if(!knowledgeLabels[x.kind])return '';
 const focus=/evidence|metadata/.test(x.code)?'&amp;focus=evidence':'';
 return '<a href="?kind='+encodeURIComponent(x.kind)+'&amp;edit='+encodeURIComponent(x.id)+focus+'" target="_blank" rel="noopener">打开资源</a>';
}

function govMedia(m){
 if(!m)return '';
 const labels={present:'有效文件',missing:'文件不存在',missing_reference:'未设置截图',invalid:'损坏或格式不支持',unreadable:'无法读取',unsupported_reference:'不支持的引用',not_inspected_size:'超过检查大小上限',not_inspected_limit:'超过本次检查数量上限'};
 return '<h3>截图质量</h3>'+govMetrics([['截图引用',m.total_references],['有效文件引用',m.status_counts.present||0],['低像素引用',m.low_pixels],['不同路径相同文件',m.byte_identical_path_group_count]])
 +'<p class="cms-gov-note">'+h(m.note)+'</p>'
 +govDetails('截图检查结果',govTable(['状态','引用数'],Object.entries(m.status_counts).map(([key,n])=>[labels[key]||key,n]))+govTable(['截图类型','最低复查尺寸'],Object.entries(m.minimum_pixels).map(([key,v])=>[govKinds[key],v.join(' × ')])))
 +govDetails('尺寸不足及缺图清单',govTable(['资源类型','ID','字段','截图状态','实际尺寸'],m.items.filter(x=>x.status!=='present'||x.low_pixels).map(x=>[govKinds[x.kind],x.id,x.field,x.low_pixels?'低像素':labels[x.status]||x.status,x.width?x.width+' × '+x.height:'—']))+(m.items_truncated?'<p>仅显示前 500 个引用中的问题；汇总包含本次完整检查结果。</p>':''))
 +govDetails('不同路径字节一致候选',govTable(['图片路径（需人工确认）'],m.byte_identical_path_groups.map(v=>[v.join(' / ')]))+(m.byte_identical_path_group_count>m.byte_identical_path_groups.length?'<p>仅展示前 200 组。</p>':''));
}
let govReport=null,govGeneration=0,govPage=0;
function govTable(headers,rows){
 return '<div class="cms-governance-table"><table><thead><tr>'+headers.map(v=>'<th>'+h(v)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+h(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function govRatio(n,d){return n+' / '+d+(d?' · '+Math.round(n/d*100)+'%':' · —')}
function govMetrics(items){return '<div class="cms-knowledge-usage-metrics">'+items.map(([k,v])=>'<div><small>'+h(k)+'</small><strong>'+h(v)+'</strong></div>').join('')+'</div>'}
function govDetails(title,body){return '<details class="cms-gov-section"><summary>'+h(title)+'</summary>'+body+'</details>'}

/* V143: turn actual coverage gaps into editorial actions. */
function govEditorialBacklog(b){
 if(!b)return '';
 const edit=(kind,id,focus='')=>'?kind='+encodeURIComponent(kind)+'&amp;edit='+encodeURIComponent(id)+(focus?'&amp;focus='+encodeURIComponent(focus):'');
 const link=(kind,id,label,focus='')=>'<a href="'+edit(kind,id,focus)+'" target="_blank" rel="noopener">'+h(label)+'</a>';
 const rows=b.site_queue.map(x=>'<tr><td>'+link('site',x.id,x.title)+'</td><td>'+h(x.industry)+'</td><td>'+(x.pending_count?x.pending.map(p=>link('module',p.id,p.id+' · '+(p.status==='review'?'待审核':'草稿'))).join('<br>')+(x.pending_count>x.pending.length?' · 共 '+h(x.pending_count)+' 条':''):'尚未创建')+'</td><td>'+(!x.pending_count&&can('edit')?'<a href="?kind=module&amp;create_for_site='+encodeURIComponent(x.id)+'" target="_blank" rel="noopener">补充模块</a>':x.pending_count?'继续已有内容':'查看案例')+'</td></tr>').join('');
 const table=(headers,body)=>'<div class="cms-governance-table"><table><thead><tr>'+headers.map(x=>'<th>'+h(x)+'</th>').join('')+'</tr></thead><tbody>'+body+'</tbody></table></div>';
 return '<h3>内容建设 · 下一步</h3>'+govMetrics([['无公开模块的网站',b.site_without_modules],['其中已有待办模块',b.site_without_modules_pending],['无有效模块关联的模式',b.pattern_without_valid_module],['无研究记录的网站',b.site_without_research_record]])+'<p class="cms-gov-note">'+h(b.note)+'</p>'
 +govDetails('优先补充页面模块 · '+b.site_without_modules+' 个网站',rows?table(['网站','行业','现有编辑进度','操作'],rows):'<p>当前没有此类缺口。</p>')
 +govDetails('行业与页面模块分布',govTable(['行业','网站','已发布模块','无模块网站','其中已有待办','已观察模块分类'],b.industries.map(x=>[x.industry,x.sites,x.modules,x.without_modules,x.pending_module_work,Object.entries(x.module_categories).map(([key,n])=>key+' '+n).join('、')||'未收录'])))
 +govDetails('设计模式关联待补充 · '+b.pattern_without_valid_module+' 条',table(['模式','类别','操作'],b.pattern_queue.map(x=>'<tr><td>'+h(x.title)+'</td><td>'+h(x.family)+'</td><td>'+link('pattern',x.id,'补充关联')+'</td></tr>').join(''))+'<p>尚未被任何模式引用的模块：'+h(b.modules_without_pattern)+' 个。不是所有模块都必须加入模式。</p>')
 +govDetails('专业研究待积累 · '+b.site_without_research_record+' 个网站',table(['网站','行业','操作'],b.research_queue.map(x=>'<tr><td>'+h(x.title)+'</td><td>'+h(x.industry)+'</td><td>'+link('site',x.id,'进入专业研究','research')+'</td></tr>').join('')))
 +'<p class="cms-gov-note">每类待办最多展示 '+h(b.queue_limit)+' 条；总数为完整目录统计。</p>';
}

function renderGovernance(r){
 const base=r.baseline,k=r.knowledge;
 const fields=Object.entries(base.kinds).map(([kind,data])=>govDetails(govKinds[kind]+' · '+data.total+' 条',govTable(['字段','存在率（不是验证率）'],Object.entries(data.field_presence).map(([key,v])=>[key,govRatio(v.present,v.total)]))));
 const duplicateLabels={site_url:'网站 URL',site_name:'网站名称',module_title_same_site_category:'同站同分类模块标题',module_capture_same_site:'同站截图路径'};
 const dup=Object.entries(r.duplicates).flatMap(([key,groups])=>groups.map(ids=>[duplicateLabels[key]||key,ids.join(' / ')]));
 const variants=Object.entries(r.taxonomy.category_variants).flatMap(([kind,groups])=>groups.map(v=>[govKinds[kind],v.join(' / ')]));
 const tagVariants=r.taxonomy.tag_variants.map(v=>['文章标签',v.join(' / ')]);
 const coverage=Object.entries(r.coverage).map(([kind,x])=>[govKinds[kind],x.total,govRatio(x.research_present,x.research_possible),govRatio(x.with_research,x.total),govRatio(r.languages[kind].paired,x.total)]);
 const industryRows=r.industries.map(x=>[x.industry,x.sites,x.modules,govRatio(x.sites_with_modules,x.sites)]);
 const domains=r.taxonomy.domain_dictionary.map(t=>[t.zh,...Object.keys(base.kinds).map(kind=>base.kinds[kind].domain_counts[t.id]||0),k.approved_domains[t.id]||0]);
 const rights=Object.entries(r.rights_declarations).map(([key,v])=>[({permitted:'已声明许可',restricted:'受限制',unknown:'未知',not_recorded:'未记录'})[key]||key,v]);
 const recency=Object.entries(r.evidence_recency).map(([key,v])=>[({no_valid_date:'无有效观察日期',over_365_days:'超过 365 天',within_365_days:'365 天内'})[key]||key,v]);
 const knowledgeStatusRows=Object.entries(k.statuses).map(([key,v])=>[knowledgeStatus[key]||key,v]);
 const combined=[...base.issues,...r.additional_issues];
 const codes=[...new Set(combined.map(x=>x.code))].sort();
 $('#gov-result').innerHTML=govMetrics([...Object.entries(base.kinds).map(([kind,v])=>[govKinds[kind],v.total]),['已审核知识快照',k.approved_snapshots],['旧版研究档案',r.legacy_dossiers.total]])
 +'<p class="cms-gov-note">'+h(r.note)+'</p>'
 +govEditorialBacklog(r.editorial_backlog)
 +(r.module_category_dictionary?govDetails('模块分类规范 · '+r.module_category_dictionary.variant_groups+' 组同名候选', '<p>'+h(r.module_category_dictionary.note)+'</p>'+govTable(['建议名称','资源数','现有名称'],r.module_category_dictionary.groups.map(x=>[x.preferred,x.count,x.variants.map(v=>v.label+' ('+v.count+')').join('、')]))):'')
 +'<h3>覆盖度与完整度</h3>'+govTable(['资源','数量','选填研究字段','有研究字段的资源','完整双语'],coverage)
 +govDetails('行业分布 · '+r.industries.length+' 个已观察分类',govTable(['行业','网站','模块','已关联模块的网站'],industryRows))
 +govDetails('知识领域分布',govTable(['领域',...Object.keys(base.kinds).map(kind=>govKinds[kind]),'已审核知识'],domains))
 +govDetails('逐字段完整度',fields.join(''))
 +govDetails('内部知识状态与旧档案',govTable(['状态','数量'],knowledgeStatusRows)+'<p>已审核快照 '+h(k.approved_snapshots)+' 条，其中有关联资源 '+h(k.approved_with_references)+' 条。旧版档案关联已发布网站 '+h(r.legacy_dossiers.linked_published_sites)+' / '+h(r.legacy_dossiers.total)+'。</p>'+govTable(['未关联网站的旧档案 ID'],r.legacy_dossiers.unlinked_ids.map(id=>[id])))
 +'<h3>冗余与证据</h3>'
 +govDetails('重复候选 · '+dup.length+' 组',govTable(['候选类型','资源 ID（须人工确认）'],dup))
 +govDetails('分类及标签拼写候选 · '+(variants.length+tagVariants.length)+' 组',govTable(['类型','名称'],[...variants,...tagVariants])+govTable(['文章标签','使用次数'],Object.entries(r.taxonomy.tag_counts)))
 +govDetails('证据日期与授权声明',govTable(['授权声明','资源数'],rights)+govTable(['证据最近观察日期','资源数'],recency))
 +govMedia(r.media)+govEvidence(r.evidence)+govKnowledgeCandidates(r.knowledge_candidates)
 +'<h3>待复查事项</h3><p class="cms-gov-note">基础审计 '+h(base.issue_count)+' 项；扩展审计 '+h(r.additional_issue_count)+' 项。同一资源可能有多个事项。'+(base.issues_truncated||r.additional_issues_truncated?'清单已截断，请勿视为全部问题。':'')+'</p>'
 +'<div class="cms-governance-filters"><label>资源类型<select id="gov-kind"><option value="">全部</option>'+Object.entries(govKinds).map(([key,label])=>'<option value="'+key+'">'+h(label)+'</option>').join('')+'</select></label><label>事项<select id="gov-code"><option value="">全部</option>'+codes.map(key=>'<option value="'+h(key)+'">'+h(govCodes[key]||key)+'</option>').join('')+'</select></label></div><div id="gov-issues"></div><div class="cms-governance-toolbar"><button type="button" data-gov-prev>上一页</button><span id="gov-page"></span><button type="button" data-gov-next>下一页</button></div>';
 govPage=0;renderGovIssues();
}
function renderGovIssues(){
 if(!govReport)return;
 const r=govReport,kind=$('#gov-kind').value,code=$('#gov-code').value;
 const rows=[...r.baseline.issues,...r.additional_issues].filter(x=>(!kind||x.kind===kind)&&(!code||x.code===code));
 govPage=Math.min(govPage,Math.max(0,Math.ceil(rows.length/30)-1));
 const view=rows.slice(govPage*30,govPage*30+30);
 $('#gov-issues').innerHTML=view.length?'<div class="cms-governance-table"><table><thead><tr><th>资源类型</th><th>ID</th><th>事项</th><th>字段</th><th>操作</th></tr></thead><tbody>'+view.map(x=>'<tr><td>'+h(govKinds[x.kind]||x.kind)+'</td><td>'+h(x.id)+'</td><td>'+h(govCodes[x.code]||x.code)+'</td><td>'+h(x.field)+'</td><td>'+govIssueLink(x)+'</td></tr>').join('')+'</tbody></table></div>':'<p class="cms-gov-note">当前筛选无待复查事项。</p>';
 $('#gov-page').textContent='已加载 '+rows.length+' 项 · 第 '+(govPage+1)+' / '+Math.max(1,Math.ceil(rows.length/30))+' 页';
 $('[data-gov-prev]').disabled=govPage===0;$('[data-gov-next]').disabled=(govPage+1)*30>=rows.length;
}
async function openGovernance(){
 if(!can('view'))return;
 const dialog=$('#cms-governance-dialog');if(!dialog.open)dialog.showModal();
 const status=$('#gov-status'),button=$('[data-gov-refresh]'),generation=++govGeneration;
 button.disabled=true;status.textContent='正在读取真实资源并审计…';
 try{
   const r=await api('/api/admin/content/governance');
   if(generation!==govGeneration||!dialog.open)return;
   govReport=r;renderGovernance(r);status.textContent='审计日期 '+r.as_of+'（UTC）· 只读';
 }catch(e){if(generation===govGeneration){status.textContent='审计失败：'+e.message;$('#gov-result').innerHTML='';govReport=null}}
 finally{if(generation===govGeneration)button.disabled=false}
}
function installGovernance(){
 const dialog=$('#cms-governance-dialog');
 $('#cms-governance-open').addEventListener('click',openGovernance);
 dialog.addEventListener('click',e=>{
   const b=e.target.closest('button');if(!b)return;
   if(b.matches('[data-gov-pair-left]')){openGovPair(b.dataset.govPairLeft,b.dataset.govPairRight);return}
   if(b.matches('[data-gov-pair-save]')){saveGovPair(b);return}
   if(b.matches('[data-gov-close]'))dialog.close();
   if(b.matches('[data-gov-refresh]'))openGovernance();
   if(b.matches('[data-gov-prev]')){govPage=Math.max(0,govPage-1);renderGovIssues()}
   if(b.matches('[data-gov-next]')){govPage++;renderGovIssues()}
 });
 dialog.addEventListener('change',e=>{if(e.target.matches('#gov-kind,#gov-code')){govPage=0;renderGovIssues()}});
 dialog.addEventListener('close',()=>{govGeneration++;govPairGeneration++;$('[data-gov-refresh]').disabled=false;govReport=null;$('#gov-result').innerHTML=''});
}

function installKnowledge(){
 const dialog=$('#cms-knowledge-dialog');
 document.addEventListener('click',e=>{const b=e.target.closest('[data-ai-rating]');if(b)submitAiFeedback(b)});
 document.addEventListener('click',e=>{
   const b=e.target.closest('[data-translation-ai-generate],[data-translation-ai-apply]');if(!b)return;
   const panel=b.closest('.cms-translations');if(!panel)return;
   if(b.matches('[data-translation-ai-generate]'))generateTranslation(panel);else applyTranslation(panel);
 });
 document.addEventListener('click',e=>{
   const b=e.target.closest('[data-resource-ai-generate],[data-resource-ai-apply]');if(!b)return;
   const panel=b.closest('.cms-research-panel');if(!panel)return;
   if(b.matches('[data-resource-ai-generate]'))generateResourceResearch(panel,b.dataset.resourceAiGenerate||'research');else applyResourceResearch(panel);
 });
 document.addEventListener('click',e=>{if(e.target.closest('[data-capture-evidence]'))openCaptureEvidence()});
 document.addEventListener('click',e=>{const b=e.target.closest('[data-re-edit],[data-re-remove],[data-re-apply],[data-re-reset]');if(b)resourceEvidenceClick(b)});
 document.addEventListener('click',e=>{const b=e.target.closest('[data-resource-knowledge]');if(b&&can('view')&&state.selected){openKnowledge({kind:state.selected.kind,id:state.selected.slug});}});
 $('#cms-knowledge-open').addEventListener('click',()=>openKnowledge());
 dialog.addEventListener('cancel',e=>{if(!knowledgeCanLeave())e.preventDefault()});
 dialog.addEventListener('close',()=>{resetRetrieval();knowledge.listGeneration++;knowledge.related=null;aiWorkspace.generation++;aiWorkspace.result=null;knowledge.dirty=false;knowledge.item=null;$('#knowledge-editor').innerHTML=''});
 dialog.addEventListener('input',e=>{if(e.target.closest('.cms-knowledge-ai'))return;if(e.target.closest('#knowledge-form'))knowledge.dirty=true});
 dialog.addEventListener('change',e=>{if(e.target.id==='knowledge-ai-kind'){aiWorkspace.generation++;aiWorkspace.result=null;$('#knowledge-ai-resource').innerHTML='<option value="">请重新搜索</option>';$('#knowledge-ai-preview').hidden=true;return}if(e.target.closest('.cms-knowledge-ai'))return;if(e.target.closest('#knowledge-form'))knowledge.dirty=true});
 dialog.addEventListener('submit',e=>{if(e.target.id==='knowledge-form'){e.preventDefault();mutateKnowledge('save')}if(e.target.id==='knowledge-retrieval-form'){e.preventDefault();runKnowledgeRetrieval()}if(e.target.id==='design-capability-form'){e.preventDefault();runDesignCapability()}});
 dialog.addEventListener('click',e=>{
   if(knowledge.busy)return;
   const b=e.target.closest('button');if(!b)return;
   if(b.matches('[data-knowledge-close]')){if(knowledgeCanLeave())dialog.close();return}
   if(b.matches('[data-knowledge-back]')){if(knowledgeCanLeave())knowledgeList();return}
   if(b.matches('[data-kr-evaluate]')){evaluateKnowledgeRetrieval(b);return}
   if(b.matches('[data-kr-embedding-status]')){loadEmbeddingStatus();return}
   if(b.matches('[data-kr-index]')){indexEmbedding(b);return}
   if(b.matches('[data-kr-hybrid]')){runHybridRetrieval(b);return}
   if(b.matches('[data-kr-related]')&&knowledge.related){$('#kr-reference-kind').value=knowledge.related.kind;$('#kr-reference-id').value=knowledge.related.id;runKnowledgeRetrieval();return}
   if(b.matches('[data-kr-prev]')){krState.offset=Math.max(0,krState.offset-10);runKnowledgeRetrieval(false);return}
   if(b.matches('[data-kr-next]')){krState.offset+=10;runKnowledgeRetrieval(false);return}
   if(b.matches('[data-knowledge-usage]')){loadKnowledgeUsage();return}
   if(b.matches('[data-knowledge-diff]')){loadKnowledgeDiff();return}
   if(b.matches('[data-knowledge-clear-related]')){knowledge.related=null;knowledge.offset=0;knowledgeList();return}
   if(b.matches('[data-knowledge-search]')){knowledge.offset=0;knowledgeList();return}
   if(b.matches('[data-knowledge-prev]')){knowledge.offset=Math.max(0,knowledge.offset-30);knowledgeList();return}
   if(b.matches('[data-knowledge-next]')){knowledge.offset+=30;knowledgeList();return}
   if(b.matches('[data-knowledge-new]')&&can('edit')){renderKnowledge({payload:{}});return}
   if(b.dataset.knowledgeId){selectKnowledge(b.dataset.knowledgeId);return}
   if(b.matches('[data-ai-search]')){aiSearch();return}
   if(b.matches('[data-ai-link]')){const ref=aiSelected();if(!ref){knowledgeNote('请先搜索并选择资源');return}if(aiAddRef(ref))knowledgeNote('已关联选中资源，尚未保存。');return}
   if(b.matches('[data-ai-generate]')){aiGenerate();return}
   if(b.matches('[data-ai-apply]')){aiApply();return}
   if(b.matches('[data-k-similar]')){checkSimilarKnowledge();return}
   if(b.dataset.kSimilarOpen){if(knowledgeCanLeave())selectKnowledge(b.dataset.kSimilarOpen);return}
   if(b.matches('[data-k-add-evidence]')&&can('edit')){if($$('[data-k-evidence]').length>=24){knowledgeNote('最多 24 条证据');return}$('#knowledge-evidence').insertAdjacentHTML('beforeend',knowledgeEvidenceRow());knowledge.dirty=true;return}
   if(b.matches('[data-k-add-ref]')&&can('edit')){if($$('[data-k-reference]').length>=40){knowledgeNote('最多 40 条关联');return}$('#knowledge-refs').insertAdjacentHTML('beforeend',knowledgeReferenceRow());knowledge.dirty=true;return}
   if(b.matches('[data-k-remove]')&&can('edit')){b.closest('[data-k-evidence],[data-k-reference]')?.remove();knowledge.dirty=true;return}
   if(b.dataset.kAction){mutateKnowledge(b.dataset.kAction);return}
   if(b.dataset.kRestore){mutateKnowledge('restore',Number(b.dataset.kRestore));return}
 });
 window.addEventListener('beforeunload',e=>{if(knowledge.dirty){e.preventDefault();e.returnValue=''}});
}

installKnowledge();
installGovernance();
boot();
})();