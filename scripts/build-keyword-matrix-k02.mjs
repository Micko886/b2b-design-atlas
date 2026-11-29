#!/usr/bin/env node
// K01/K02: Candidate research only. Does not modify SEO, publish pages, or claim demand.
import { readFileSync, writeFileSync } from "node:fs";
const data={
  "industries": [
    [
      "B2B",
      "B2B",
      "/websites"
    ],
    [
      "Industrial",
      "工业",
      ""
    ],
    [
      "Manufacturing",
      "制造业",
      "/topics/manufacturing"
    ],
    [
      "Robotics",
      "机器人",
      "/topics/robotics"
    ],
    [
      "Industrial Automation",
      "工业自动化",
      "/topics/automation"
    ],
    [
      "Aerospace",
      "航空航天",
      ""
    ],
    [
      "Engineering",
      "工程技术",
      ""
    ],
    [
      "Technology",
      "科技",
      ""
    ],
    [
      "SaaS",
      "SaaS",
      ""
    ],
    [
      "Energy",
      "能源",
      ""
    ],
    [
      "Medical Device",
      "医疗器械",
      ""
    ],
    [
      "Logistics",
      "物流",
      ""
    ],
    [
      "Electronics",
      "电子",
      ""
    ],
    [
      "Semiconductor",
      "半导体",
      ""
    ],
    [
      "Machinery",
      "机械设备",
      ""
    ],
    [
      "Enterprise",
      "企业",
      ""
    ]
  ],
  "subjects": [
    [
      "website design",
      "网站设计"
    ],
    [
      "web design",
      "网页设计"
    ],
    [
      "homepage design",
      "官网首页设计"
    ],
    [
      "product page design",
      "产品页设计"
    ],
    [
      "landing page design",
      "落地页设计"
    ]
  ],
  "intents": [
    [
      "examples",
      "案例",
      "examples"
    ],
    [
      "inspiration",
      "灵感",
      "inspiration"
    ],
    [
      "ideas",
      "创意",
      "inspiration"
    ],
    [
      "best practices",
      "最佳实践",
      "learn"
    ]
  ],
  "modules": [
    [
      "hero section",
      "首屏",
      "/insights/b2b-homepage-value-proposition"
    ],
    [
      "product page",
      "产品详情页",
      "/insights/technical-spec-content-architecture"
    ],
    [
      "website navigation",
      "网站导航",
      "/insights/product-navigation-families"
    ],
    [
      "CTA",
      "行动号召",
      ""
    ],
    [
      "RFQ form",
      "询价表单",
      "/insights/industrial-rfq-journey"
    ],
    [
      "case study page",
      "案例详情页",
      ""
    ],
    [
      "about us page",
      "关于我们页面",
      ""
    ],
    [
      "contact page",
      "联系我们页面",
      ""
    ],
    [
      "pricing page",
      "价格页面",
      "/insights/industrial-quote-price-transparency"
    ],
    [
      "website footer",
      "网站页脚",
      ""
    ],
    [
      "product specification page",
      "产品参数页",
      "/insights/technical-spec-content-architecture"
    ],
    [
      "download center",
      "资料下载中心",
      "/insights/industrial-technical-download-center"
    ],
    [
      "product comparison page",
      "产品对比页",
      "/insights/industrial-product-model-comparison"
    ],
    [
      "trust signals",
      "信任背书",
      "/insights/b2b-trust-signals"
    ],
    [
      "product photography",
      "产品摄影",
      "/insights/industrial-photography-and-3d"
    ],
    [
      "3D product visualization",
      "产品3D展示",
      "/insights/industrial-photography-and-3d"
    ],
    [
      "feature section",
      "功能介绍模块",
      ""
    ],
    [
      "testimonial section",
      "客户评价模块",
      ""
    ],
    [
      "process section",
      "服务流程模块",
      ""
    ],
    [
      "application page",
      "应用场景页",
      ""
    ]
  ],
  "styles": [
    [
      "modern",
      "现代"
    ],
    [
      "minimalist",
      "极简"
    ],
    [
      "dark",
      "深色"
    ],
    [
      "high-tech",
      "科技感"
    ],
    [
      "editorial",
      "编辑式"
    ],
    [
      "bold typography",
      "大胆排版"
    ],
    [
      "clean",
      "简洁"
    ],
    [
      "cinematic",
      "电影感"
    ]
  ],
  "primary": [
    [
      "/",
      "B2B website design inspiration",
      "B2B网站设计灵感",
      "inspiration",
      "core"
    ],
    [
      "/websites",
      "B2B website design examples",
      "B2B网站设计案例",
      "examples",
      "core"
    ],
    [
      "/sections",
      "website section design inspiration",
      "网页模块设计灵感",
      "inspiration",
      "core"
    ],
    [
      "/patterns",
      "B2B UX design patterns",
      "B2B UX设计模式",
      "learn",
      "core"
    ],
    [
      "/insights",
      "B2B website design research",
      "B2B网站设计研究",
      "learn",
      "core"
    ],
    [
      "/topics/manufacturing",
      "manufacturing website design examples",
      "制造业网站设计案例",
      "examples",
      "industry"
    ],
    [
      "/topics/robotics",
      "robotics website design examples",
      "机器人网站设计案例",
      "examples",
      "industry"
    ],
    [
      "/topics/automation",
      "industrial automation website design",
      "工业自动化网站设计",
      "learn",
      "industry"
    ]
  ],
  "stretch": [
    [
      "website design inspiration",
      "网站设计灵感"
    ],
    [
      "web design inspiration",
      "网页设计灵感"
    ],
    [
      "website design examples",
      "网站设计案例"
    ],
    [
      "best website designs",
      "优秀网站设计"
    ],
    [
      "web design gallery",
      "网页设计作品库"
    ],
    [
      "UI design inspiration",
      "UI设计灵感"
    ],
    [
      "landing page inspiration",
      "落地页设计灵感"
    ],
    [
      "landing page examples",
      "落地页设计案例"
    ],
    [
      "SaaS website inspiration",
      "SaaS网站设计灵感"
    ],
    [
      "homepage design inspiration",
      "首页设计灵感"
    ],
    [
      "website color palette",
      "网站配色"
    ],
    [
      "UX design patterns",
      "UX设计模式"
    ],
    [
      "website design ideas",
      "网站设计创意"
    ]
  ]
};
function generate(d){
 const rows=new Map(), norm=x=>x.normalize("NFKC").toLowerCase().trim().replace(/\s+/g," ");
 function add(en,zh,formula,cluster,intent,level,priority,path="",role="candidate"){
  for(const [lang,keyword,market] of [["en",en,"US"],["zh",zh,"ZH_UNSPECIFIED"]]){
   const key=lang+"|"+norm(keyword);if(rows.has(key))continue;
   rows.set(key,{keyword:keyword.trim(),language:lang,market,formula,cluster,intent,level,priority,role,target_url:path?(lang==="zh"?"/zh"+path:path):"",mapping_status:path?"existing_route_candidate":"unmapped",search_volume:null,kd:null,cpc:null,ads_competition:null,trend_12m:null,source:null,observed_at:null,validation_status:"pending"});
  }
 }
 for(const [path,en,zh,intent,cluster] of d.primary)add(en,zh,"curated",cluster,intent,"core","P0",path,"primary_proposed");
 for(const [en,zh] of d.stretch)add(en,zh,"A+B","broad","mixed","stretch","P3","","long_term_research");
 add("B2B website design","B2B网站设计","A+B","core","mixed","secondary","P0","/websites","secondary_proposed");
 add("industrial website design inspiration","工业网站设计灵感","A+B+C","industrial","inspiration","core","P0","","candidate");
 add("industrial website design examples","工业网站设计案例","A+B+C","industrial","examples","core","P0","","candidate");
 add("B2B web design gallery","B2B网站设计库","A+B+C","core","inspiration","secondary","P0","/","secondary_proposed");
 for(const [a,z,p] of d.industries){
  const cl=a.toLowerCase().replace(/\s+/g,"-");
  for(const [b,bz] of d.subjects){
   if(b==="website design"||b==="web design")add(`${a} ${b}`,`${z}${bz}`,"A+B",cl,"mixed","secondary",p?"P1":"P2");
   for(const [c,cz,intent] of d.intents){
    if(c==="best practices"&&b==="web design")continue;
    const target=(b==="website design"||b==="web design")&&intent==="examples"&&p?p:"";
    add(`${a} ${b} ${c}`,`${z}${bz}${cz}`,"A+B+C",cl,intent,b==="website design"?"secondary":"long_tail",target?"P1":"P2",target,target?"secondary_proposed":"candidate");
   }
  }
  add(`best ${a} websites`,`优秀${z}网站`,"C+A+B",cl,"examples","secondary",p?"P1":"P2");
 }
 for(const [a,z] of d.industries.filter(x=>["B2B","Industrial","Manufacturing","Industrial Automation","Robotics","SaaS","Technology","Aerospace"].includes(x[0]))){
  for(const [m,mz,p] of d.modules){
   if(m==="pricing page"&&!["B2B","SaaS","Manufacturing"].includes(a))continue;
   if(m==="RFQ form"&&a==="SaaS")continue;
   for(const [c,cz,intent] of d.intents.filter(x=>x[0]!=="ideas")){
    const target=c==="best practices"&&p&&["B2B","Industrial","Manufacturing"].includes(a)?p:"";
    add(`${a} ${m} ${c}`,`${z}${mz}${cz}`,"A+F+C","module:"+m,intent,"long_tail",target?"P1":"P2",target,target?"secondary_proposed":"candidate");
   }
  }
 }
 for(const [a,z] of d.industries.filter(x=>["B2B","Industrial","Manufacturing","Robotics","Technology","SaaS","Aerospace","Industrial Automation"].includes(x[0])))for(const [g,gz] of d.styles)for(const [c,cz,intent] of d.intents.filter(x=>["examples","inspiration"].includes(x[0]))){
  add(`${g} ${a} website design ${c}`,`${gz}${z}网站设计${cz}`,"G+A+B+C","style:"+g,intent,"long_tail","P2");
 }
 for(const [a,z] of d.industries.filter(x=>["B2B","Industrial","Manufacturing","Robotics","Industrial Automation","Technology","SaaS"].includes(x[0]))){
  add(`how to design ${/^[aeiou]/i.test(a)?"an":"a"} ${a} website`,`${z}网站如何设计`,"H+A+B","question","learn","long_tail","P2");
  add(`what makes a good ${a} website`,`${z}优秀网站有哪些设计特点`,"H+A+B","question","learn","long_tail","P2");
  add(`where to find ${a} website design inspiration`,`${z}网站设计灵感哪里找`,"H+A+B+C","question","inspiration","long_tail","P2");
  add(`${a} website design checklist`,`${z}网站设计检查清单`,"A+B+H","question","learn","long_tail","P2");
 }
 for(const [m,mz,p] of d.modules){
  add(`B2B ${m} design guide`,`如何设计B2B${mz}`,"H+A+F","question:"+m,"learn","long_tail",p?"P1":"P2",p,p?"secondary_proposed":"candidate");
 }
 // Chinese-only search language, independently curated; never assume translation = demand.
 for(const [keyword,intent,cluster] of [["外贸网站设计案例","examples","foreign-trade"],["外贸独立站设计灵感","inspiration","foreign-trade"],["工业品外贸网站案例","examples","foreign-trade"],["国外优秀制造业网站","examples","manufacturing"],["工业企业官网设计案例","examples","industrial"],["企业官网设计灵感","inspiration","enterprise"],["优秀国外网站设计案例","examples","broad"],["机械设备官网设计案例","examples","machinery"],["高端科技感网站设计案例","examples","technology"],["工业网站询盘页面设计","learn","rfq"]]){
  const k="zh|"+norm(keyword);if(!rows.has(k))rows.set(k,{keyword,language:"zh",market:"ZH_UNSPECIFIED",formula:"curated_zh",cluster,intent,level:"secondary",priority:"P1",role:"candidate",target_url:"",mapping_status:"unmapped",search_volume:null,kd:null,cpc:null,ads_competition:null,trend_12m:null,source:null,observed_at:null,validation_status:"pending"});
 }
 const result=[...rows.values()];
 const prim=result.filter(x=>x.role==="primary_proposed");if(new Set(prim.map(x=>x.language+"|"+x.target_url)).size!==prim.length)throw Error("duplicate primary route");
 if(result.some(x=>x.validation_status!=="pending"||x.search_volume!==null||x.kd!==null))throw Error("unverified metric");
 return result;
}
function csv(rows){const fields=Object.keys(rows[0]);const quote=v=>v===null?'':`"${String(v).replace(/"/g,'""')}"`;return fields.join(",")+"\n"+rows.map(r=>fields.map(k=>quote(r[k])).join(",")).join("\n")+"\n"}
const rows=generate(data);
const target=new URL("../reports/keyword-candidates-k02.csv",import.meta.url);
const output=csv(rows);
if(process.argv.includes("--check")){if(readFileSync(target,"utf8")!==output)throw Error("Candidate matrix out of date");}
else writeFileSync(target,output,"utf8");
console.log(JSON.stringify({candidates:rows.length,en:rows.filter(r=>r.language==="en").length,zh:rows.filter(r=>r.language==="zh").length,primary:rows.filter(r=>r.role==="primary_proposed").length,mapped:rows.filter(r=>r.target_url).length,validated:0}));
