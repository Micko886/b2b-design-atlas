#!/usr/bin/env node
// Research only; no automatic SEO edits or publication.
import {readFileSync,writeFileSync} from "node:fs";
const read=p=>readFileSync(new URL("../"+p,import.meta.url),"utf8");
function run(raw,review,articles,patterns,seed){
 const norm=s=>s.normalize("NFKC").toLowerCase().trim().replace(/\s+/g," ");
 const key=(l,k)=>l+"|"+norm(k);
 const lines=raw.trimEnd().split(/\r?\n/),heads=lines.shift().split(",");
 const rows=lines.map((line,i)=>{const a=[...line.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)];if(a.length!==heads.length||a.map(x=>x[0]).join("")!==line)throw Error("invalid CSV "+i);return Object.fromEntries(heads.map((h,j)=>[h,a[j][1]===undefined?a[j][2]:a[j][1].replace(/""/g,'"')]));});
 const index=new Map(rows.map(r=>[key(r.language,r.keyword),r]));if(index.size!==rows.length)throw Error("duplicate candidate");
 const allowed=new Set(["/","/websites","/sections","/patterns","/insights","/topics/manufacturing","/topics/robotics","/topics/automation",...articles.articles.map(x=>"/insights/"+x.id),...patterns.map(x=>"/patterns/"+x.id)]);
 const owner=new Map(), routes=[], additional=[];
 for(const [path,intent,en,zh,sen,szh,conflict] of seed.specs){
  if(!allowed.has(path))throw Error("unknown route "+path);
  for(const [language,primary,secondary] of [["en",en,sen],["zh",zh,szh]]){
   const url=language==="zh"?"/zh"+path:path;
   if(routes.some(x=>x.url===url))throw Error("duplicate route");
   const terms=[primary,...secondary];
   for(let i=0;i<terms.length;i++){
    const k=key(language,terms[i]);if(owner.has(k))throw Error("cross-page ownership "+terms[i]);
    owner.set(k,{url,role:i===0?"primary":"secondary"});
    if(!index.has(k))additional.push({keyword:terms[i],language,market:language==="en"?"US":"ZH_UNSPECIFIED",target_url:url,role:i===0?"primary":"secondary",validation_status:"pending",search_volume:null,kd:null});
   }
   routes.push({url,language,intent,primary,secondary,conflict_group:conflict||null,approval:"draft_research",evidence:"editorial_fit_only",content_status:"source_route_exists_locale_live_unverified"});
  }
 }
 const metrics=new Set(review.metrics.filter(x=>x.market_match).map(x=>key(x.language,x.keyword)));
 const samples=new Set(review.samples.map(x=>key(x.language,x.keyword)));
 const decisions=rows.map(r=>{
  const k=key(r.language,r.keyword),o=owner.get(k);
  const state=o?"mapped_draft":r.level==="stretch"?"long_term_research":r.intent==="mixed"?"mixed_intent_review":r.target_url?"previous_hint_review":"unmapped_research";
  return {keyword:r.keyword,language:r.language,market:r.market,cluster:r.cluster,intent:r.intent,level:r.level,priority:r.priority,state,target_url:o?.url||null,role:o?.role||null,previous_hint:r.target_url||null,public_reference:metrics.has(k),serp_sample:samples.has(k),validation_status:"pending"};
 });
 const a=review.samples.find(x=>norm(x.keyword)==="b2b website design inspiration"),b=review.samples.find(x=>norm(x.keyword)==="b2b website design examples");
 const shared=a&&b?a.urls.filter(u=>b.urls.includes(u)):[];
 const counts={};for(const d of decisions)counts[d.state]=(counts[d.state]||0)+1;
 return {schema:1,candidates:rows.length,route_count:routes.length,base_routes:seed.specs.length,counts,additional_research_terms:additional.length,metric_verified:0,conflicts:[{group:"home-vs-websites",routes:["/","/websites","/zh/","/zh/websites"],shared_sample_urls:shared,decision:"hold distinct primary SEO changes until same-market SERP and content differentiation review; nonranked sample overlap is not full SERP overlap"},{group:"topic-vs-study",decision:"topic owns examples/discovery; flagship article owns specific research question"},{group:"pattern-vs-guide",decision:"pattern owns reusable method; article owns explanation and implementation question"},{group:"section-vs-guide",decision:"section gallery owns examples; article owns homepage value proposition guidance"},{group:"module-aggregation",decision:"module examples are gallery-level provisional secondary terms; no new routes before inventory review"}],routes,additional,decisions};
}
const report=run(read("reports/keyword-candidates-k02.csv"),JSON.parse(read("reports/keyword-review-k03.json")),JSON.parse(read("frontend/articles.json")),JSON.parse(read("frontend/patterns.json")),JSON.parse(read("reports/keyword-page-seed-k05.json")));
const target=new URL("../reports/keyword-page-map-k05.json",import.meta.url);
const output=JSON.stringify(report,null,2)+"\n";
if(process.argv.includes("--check")){if(readFileSync(target,"utf8")!==output)throw Error("stale map");}else writeFileSync(target,output);
console.log(JSON.stringify({candidates:report.candidates,routes:report.route_count,counts:report.counts,additional:report.additional_research_terms}));
