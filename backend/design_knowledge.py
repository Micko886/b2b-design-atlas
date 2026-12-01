"""V136: additive knowledge metadata, controlled vocabulary and read-only audit."""
from collections import Counter, defaultdict
from datetime import date
from urllib.parse import urlsplit
import re
import unicodedata

VERSION="1.0.0"
META="design_knowledge_meta"
COLLECTIONS={"site":"sites","module":"modules","pattern":"patterns","article":"articles"}
REQUIRED={
    "site":("name","url","sector","summary"),
    "module":("title","site_id","category","lesson"),
    "pattern":("title","family","question","principle"),
    "article":("title","subtitle","category","author","sections"),
}
OPTIONAL={
    "site":("focus","model","takeaway","visual_style","design_strengths","screenshot_url","gallery"),
    "module":("summary","screenshot_url","source_capture"),
    "pattern":("compare","when","modules"),
    "article":("tags","takeaways","references","cover_site","published_at"),
}
RESEARCH_FIELDS={
  "site": [
    {
      "id": "research_audience",
      "zh": "目标用户",
      "group": "商业与用户"
    },
    {
      "id": "research_user_tasks",
      "zh": "主要用户任务",
      "group": "商业与用户"
    },
    {
      "id": "research_layout",
      "zh": "页面布局与信息层级",
      "group": "视觉与界面"
    },
    {
      "id": "research_typography",
      "zh": "字体与排版观察",
      "group": "视觉与界面"
    },
    {
      "id": "research_color",
      "zh": "色彩体系观察",
      "group": "视觉与界面"
    },
    {
      "id": "research_interaction",
      "zh": "交互与导航体验",
      "group": "体验与质量"
    },
    {
      "id": "research_conversion",
      "zh": "转化路径",
      "group": "体验与质量"
    },
    {
      "id": "research_responsive",
      "zh": "响应式观察",
      "group": "体验与质量"
    },
    {
      "id": "research_accessibility",
      "zh": "无障碍观察",
      "group": "体验与质量"
    },
    {
      "id": "research_limitations",
      "zh": "设计不足与限制",
      "group": "体验与质量"
    }
  ],
  "module": [
    {
      "id": "research_page_type",
      "zh": "所在页面类型",
      "group": "结构与目标"
    },
    {
      "id": "research_layout",
      "zh": "布局与组件结构",
      "group": "结构与目标"
    },
    {
      "id": "research_objective",
      "zh": "模块功能目标",
      "group": "结构与目标"
    },
    {
      "id": "research_visual",
      "zh": "视觉层级与排版",
      "group": "视觉与体验"
    },
    {
      "id": "research_interaction",
      "zh": "交互与状态",
      "group": "视觉与体验"
    },
    {
      "id": "research_responsive",
      "zh": "响应式表现",
      "group": "视觉与体验"
    },
    {
      "id": "research_applicability",
      "zh": "适用条件",
      "group": "设计评价"
    },
    {
      "id": "research_limitations",
      "zh": "局限与注意事项",
      "group": "设计评价"
    }
  ],
  "pattern": [
    {
      "id": "research_implementation",
      "zh": "实现建议",
      "group": "设计实现"
    },
    {
      "id": "research_exceptions",
      "zh": "不适用条件",
      "group": "设计实现"
    },
    {
      "id": "research_anti_pattern",
      "zh": "常见反面做法",
      "group": "质量验收"
    },
    {
      "id": "research_acceptance",
      "zh": "验收标准",
      "group": "质量验收"
    }
  ],
  "article": [
    {
      "id": "research_scope",
      "zh": "研究范围",
      "group": "研究方法"
    },
    {
      "id": "research_method",
      "zh": "研究方法",
      "group": "研究方法"
    },
    {
      "id": "research_limitations",
      "zh": "研究局限",
      "group": "研究方法"
    }
  ]
}
RESEARCH_MAX=1800
def research_fields(kind):
    return [dict(x) for x in RESEARCH_FIELDS.get(kind,[])]

def research_keys(kind):
    return [x["id"] for x in RESEARCH_FIELDS.get(kind,[])]

def validate_research(kind,payload):
    allowed=set(research_keys(kind))
    for key,value in payload.items():
        if isinstance(key,str) and key.startswith("research_"):
            if key not in allowed or not isinstance(value,str) or len(value)>RESEARCH_MAX:
                raise ValueError("研究字段不适用于当前资源或内容过长："+key)

TERMS={
    "visual-design":("Visual design","视觉设计",[]),
    "ui-architecture":("UI architecture","界面结构",[]),
    "ux-experience":("UX experience","用户体验",["UX","User experience"]),
    "design-quality":("Design quality","设计质量",[]),
    "design-engineering":("Design engineering","设计工程",[]),
    "design-methodology":("Design methodology","设计方法",[]),
}
LEVELS=("basic","structured","deep")
RIGHTS=("unknown","restricted","permitted")
EVIDENCE=("official-page","capture","measurement","published-reference")

def normalized(value):
    return " ".join(unicodedata.normalize("NFKC",value).casefold().split()) if isinstance(value,str) else ""

def taxonomy():
    return [{"id":k,"en":v[0],"zh":v[1],"aliases":list(v[2])} for k,v in TERMS.items()]

def term_index():
    result={}
    for k,(en,zh,aliases) in TERMS.items():
        for label in (k,en,zh,*aliases):
            n=normalized(label)
            if n in result and result[n]!=k:raise ValueError("ambiguous alias")
            result[n]=k
    return result

def source_url(value):
    if not isinstance(value,str) or len(value)>2000 or any(c.isspace() or ord(c)<32 for c in value):return False
    try:
        p=urlsplit(value)
        return p.scheme in ("http","https") and bool(p.hostname) and p.username is None and p.password is None
    except ValueError:return False

def valid_date(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):return False
    try:date.fromisoformat(value);return True
    except ValueError:return False

def present(value):
    if isinstance(value,str):return bool(value.strip())
    if isinstance(value,(list,dict)):return bool(value)
    return value is not None

def metadata_schema():
    evidence={"type":"object","additionalProperties":False,"required":["field","type","url","observed_on"],
        "properties":{"field":{"type":"string","pattern":"^[a-z][a-z0-9_]{0,63}$"},
        "type":{"enum":list(EVIDENCE)},"url":{"type":"string","format":"uri","maxLength":2000,"pattern":"^https?://"},
        "observed_on":{"type":"string","format":"date"}}}
    return {"$schema":"https://json-schema.org/draft/2020-12/schema","title":"Design knowledge metadata",
        "type":"object","additionalProperties":False,"required":["schema_version"],
        "properties":{"schema_version":{"const":VERSION},"research_level":{"enum":list(LEVELS)},
        "domains":{"type":"array","uniqueItems":True,"maxItems":len(TERMS),"items":{"enum":list(TERMS)}},
        "rights":{"enum":list(RIGHTS)},"evidence":{"type":"array","maxItems":24,"uniqueItems":True,"items":evidence}}}

def validate_metadata(payload):
    """Optional extension; legacy items unchanged. No assertions of verified facts."""
    if META not in payload:return
    m=payload[META]
    if not isinstance(m,dict) or set(m)-set(metadata_schema()["properties"]):raise ValueError("研究元数据结构无效")
    if m.get("schema_version")!=VERSION:raise ValueError("研究数据版本无效")
    if "research_level" in m and m["research_level"] not in LEVELS:raise ValueError("研究成熟度无效")
    if "rights" in m and m["rights"] not in RIGHTS:raise ValueError("授权状态无效")
    domains=m.get("domains",[])
    if not isinstance(domains,list) or len(domains)>len(TERMS) or any(not isinstance(v,str) or v not in TERMS for v in domains) or len(set(domains))!=len(domains):
        raise ValueError("设计知识分类必须使用唯一标准 ID")
    evidence=m.get("evidence",[])
    if not isinstance(evidence,list) or len(evidence)>24:raise ValueError("研究证据列表无效")
    seen=set()
    for item in evidence:
        if not isinstance(item,dict) or set(item)!={"field","type","url","observed_on"}:raise ValueError("证据字段无效")
        f=item["field"]
        if not isinstance(f,str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}",f) or f in (META,"id","translations") or not present(payload.get(f)):
            raise ValueError("证据必须关联实际存在的字段")
        if item["type"] not in EVIDENCE or not source_url(item["url"]) or not valid_date(item["observed_on"]):raise ValueError("证据来源或日期无效")
        key=(f,item["type"],item["url"],item["observed_on"])
        if key in seen:raise ValueError("研究证据重复")
        seen.add(key)

def canonical_url(value):
    if not source_url(value):return None
    try:
        p=urlsplit(value)
        host=p.hostname.casefold()
        if p.port and (p.scheme,p.port) not in (("https",443),("http",80)):host+=":"+str(p.port)
        return host+(p.path.rstrip("/") or "/")+("?" + p.query if p.query else "")
    except ValueError:return None


# V143.6: conservative editorial category suggestions. Never migrate public labels
# automatically: category strings are part of existing public navigation.
def module_category_dictionary(modules):
    observed=Counter()
    for item in modules.values():
        if isinstance(item,dict) and isinstance(item.get("category"),str) and item["category"].strip():
            observed[item["category"]]+=1
    variants=defaultdict(list)
    for label in observed:variants[normalized(label)].append(label)
    groups=[]
    for key,labels in sorted(variants.items()):
        preferred=sorted(labels,key=lambda label:(-observed[label],label!=label.strip(),label.casefold(),label))[0]
        groups.append({"preferred":preferred,"count":sum(observed[x] for x in labels),
                       "variants":[{"label":x,"count":observed[x]} for x in sorted(labels)]})
    return {"groups":groups,"total_categorized":sum(observed.values()),
            "variant_groups":sum(len(g["variants"])>1 for g in groups),
            "note":"仅合并大小写、空白与 Unicode 规范化后的同名候选；不把不同语义分类自动合并。推荐使用现有常用名称，旧内容须人工审核后修改。"}

def audit(catalog):
    """Read-only published data observations. Candidate duplicates are not merged."""
    stats={};issues=[];urls=defaultdict(list);groups={}
    lookup={"website":"sites","site":"sites","module":"modules","section":"modules","pattern":"patterns","article":"articles"}
    def issue(kind,slug,code,field):
        issues.append({"kind":kind,"id":slug,"code":code,"field":field})
    def relation(owner,slug,kind,target,field):
        if not isinstance(target,str) or target not in catalog.get(lookup[kind],{}):
            issue(owner,slug,"missing_reference",field)
    for kind,collection in COLLECTIONS.items():
        entries=catalog.get(collection,{})
        fields=Counter();counts=Counter();observed=Counter();levels=Counter();variants=defaultdict(set);domains=Counter()
        attr={"site":"sector","module":"category","pattern":"family","article":"category"}[kind]
        for slug,item in sorted(entries.items()):
            if not isinstance(item,dict):issue(kind,slug,"invalid_record","record");continue
            counts["records"]+=1
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,110}",slug) or item.get("id")!=slug:issue(kind,slug,"identity_mismatch","id")
            for f in REQUIRED[kind]+OPTIONAL[kind]+tuple(research_keys(kind)):
                if present(item.get(f)):fields[f]+=1
                elif f in REQUIRED[kind]:issue(kind,slug,"missing_required",f)
            category=item.get(attr)
            if isinstance(category,str) and normalized(category):
                observed[category]+=1;variants[normalized(category)].add(category)
            if kind=="site":
                key=canonical_url(item.get("url"))
                if key:urls[key].append(slug)
                elif present(item.get("url")):issue(kind,slug,"invalid_source_url","url")
            if kind=="module":relation(kind,slug,"site",item.get("site_id"),"site_id")
            if kind=="pattern":
                refs=item.get("modules",[])
                if isinstance(refs,list):
                    for target in refs:relation(kind,slug,"module",target,"modules")
                else:issue(kind,slug,"invalid_reference","modules")
            if kind=="article":
                if item.get("cover_site"):relation(kind,slug,"site",item["cover_site"],"cover_site")
                refs=item.get("references",[])
                if isinstance(refs,list):
                    for target in refs:
                        if isinstance(target,(list,tuple)) and len(target)==2 and isinstance(target[0],str) and target[0] in lookup:
                            relation(kind,slug,target[0],target[1],"references")
                        else:issue(kind,slug,"unclassified_reference","references")
                else:issue(kind,slug,"invalid_reference","references")
            if META not in item:levels["not_recorded"]+=1
            else:
                try:validate_metadata(item)
                except ValueError:issue(kind,slug,"invalid_metadata",META);levels["invalid"]+=1
                else:
                    counts["metadata_records"]+=1;meta=item[META]
                    levels[meta.get("research_level","not_recorded")]+=1
                    domains.update(meta.get("domains",[]))
                    if meta.get("evidence"):counts["records_with_evidence_links"]+=1
                    if meta.get("rights") in ("permitted","restricted"):counts["rights_declarations"]+=1
        total=counts["records"]
        stats[kind]={"total":total,"field_presence":{f:{"present":fields[f],"total":total} for f in REQUIRED[kind]+OPTIONAL[kind]+tuple(research_keys(kind))},
            "metadata_records":counts["metadata_records"],"declared_research_levels":dict(levels),
            "records_with_evidence_links":counts["records_with_evidence_links"],"rights_declarations":counts["rights_declarations"],
            "domain_counts":{k:domains[k] for k in TERMS},"observed_categories":dict(sorted(observed.items()))}
        groups[kind]=[sorted(v) for _,v in sorted(variants.items()) if len(v)>1]
    return {"schema_version":VERSION,"scope":"published_catalog","kinds":stats,
        "duplicate_url_candidates":[sorted(v) for _,v in sorted(urls.items()) if len(v)>1],
        "category_spelling_candidates":groups,"issue_count":len(issues),"issue_counts":dict(Counter(i["code"] for i in issues)),
        "issues":issues[:500],"issues_truncated":len(issues)>500,
        "note":"字段存在不等于验证；重复候选仅供复查；未记录不等于不适用；授权声明不等于授权证明。"}
