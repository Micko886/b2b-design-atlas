#!/usr/bin/env node
// K03: validate public secondary observations and prepare a separate research queue.
import { readFileSync, writeFileSync } from "node:fs";
function parseMatrix(raw){
 const lines=raw.trimEnd().split(/\r?\n/),header=lines.shift().split(",");
 if(!["keyword","language","market","priority","level","target_url","role"].every(x=>header.includes(x)))throw Error("invalid candidate header");
 return lines.map((line,i)=>{const matches=[...line.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)];if(matches.map(m=>m[0]).join("")!==line||matches.length!==header.length)throw Error("invalid candidate row "+(i+2));return Object.fromEntries(header.map((h,j)=>[h,matches[j][1]===undefined?matches[j][2]:matches[j][1].replace(/""/g,'"')]));});
}
function analyze(rows,data){
 const norm=s=>s.normalize("NFKC").trim().replace(/\s+/g," ").toLowerCase();
 const key=(lang,word)=>lang+"|"+norm(word);
 const idx=new Map(rows.map(r=>[key(r.language,r.keyword),r]));if(idx.size!==rows.length)throw Error("duplicate candidates");
 const isnum=(v,min,max)=>v===null||(typeof v==="number"&&Number.isFinite(v)&&v>=min&&v<=max);
 const seen=new Set(),joined=[];
 for(const m of data.metrics){
  if(!m.keyword||!["en","zh"].includes(m.language)||!m.market||!m.provider||!m.engine||!m.evidence_type||!/^https:\/\//.test(m.url)||!/^\d{4}-\d{2}-\d{2}$/.test(m.retrieved))throw Error("missing provenance");
  if(!isnum(m.volume,0,Number.MAX_SAFE_INTEGER)||(m.volume!==null&&!Number.isInteger(m.volume))||!isnum(m.kd,0,100)||!isnum(m.cpc,0,Number.MAX_SAFE_INTEGER)||!isnum(m.paid_competition_pct,0,100)||(m.cpc!==null&&!/^[A-Z]{3}$/.test(m.currency||"")))throw Error("invalid metric range or currency");
  if(m.trend_12m!==null&&(!Array.isArray(m.trend_12m)||m.trend_12m.length!==12||m.trend_12m.some(v=>!isnum(v,0,Number.MAX_SAFE_INTEGER))))throw Error("invalid trend");
  if(m.period!==null&&!/^\d{4}(-(?:0[1-9]|1[0-2]))?$/.test(m.period))throw Error("invalid observation period");
  const id=[key(m.language,m.keyword),m.market,m.engine,m.provider,m.period,m.url].join("|");if(seen.has(id))throw Error("duplicate observation");seen.add(id);
  const candidate=idx.get(key(m.language,m.keyword));joined.push({...m,candidate_match:!!candidate,market_match:!!candidate&&candidate.market===m.market,confidence:"reference_only",target_url:candidate?.target_url||null});
 }
 const priorities={P0:0,P1:1,P2:2,P3:3};
 const matched=new Set(joined.filter(m=>m.market_match).map(m=>key(m.language,m.keyword)));
 const queue=rows.slice().sort((a,b)=>(priorities[a.priority]??9)-(priorities[b.priority]??9)||Number(b.role==="primary_proposed")-Number(a.role==="primary_proposed")||(a.language===b.language?0:a.language==="en"?-1:1)||a.keyword.localeCompare(b.keyword,"en"));
 const brief=({keyword,language,market,priority,level,target_url})=>({keyword,language,market,priority,level,target_url,public_reference:matched.has(key(language,keyword)),direct_verification:"pending"});
 const sampled=data.samples.map(s=>{if(!s.keyword||!Array.isArray(s.urls)||!s.urls.length||s.urls.some(u=>!/^https:\/\//.test(u))||s.sample_type!=="public_web_results_non_ranked")throw Error("invalid sample");return {...s,candidate_match:idx.has(key(s.language,s.keyword))};});
 return {candidates:rows.length,observations:joined.length,candidate_matches:joined.filter(m=>m.candidate_match).length,market_matches:joined.filter(m=>m.market_match).length,direct_provider_verified:0,sample_queries:sampled.length,first_batch:queue.slice(0,100).map(brief),stretch_batch:queue.filter(x=>x.level==="stretch").map(brief),remaining_without_matching_public_reference:rows.length-matched.size,metrics:joined,samples:sampled};
}
const rows=parseMatrix(readFileSync(new URL("../reports/keyword-candidates-k02.csv",import.meta.url),"utf8"));
const data=JSON.parse(readFileSync(new URL("../reports/keyword-evidence-k03.json",import.meta.url),"utf8"));
const report=analyze(rows,data);
const target=new URL("../reports/keyword-review-k03.json",import.meta.url);
const output=JSON.stringify(report,null,2)+"\n";
if(process.argv.includes("--check")){if(readFileSync(target,"utf8")!==output)throw Error("review output stale");}else writeFileSync(target,output);
console.log(JSON.stringify({candidates:report.candidates,observations:report.observations,market_matches:report.market_matches,sample_queries:report.sample_queries,direct_provider_verified:report.direct_provider_verified}));
