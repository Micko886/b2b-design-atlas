"""V142: internal read-only design capability service, grounded in catalog and reviewed knowledge."""
from app import cms_routes as cms, knowledge_entries as k, design_knowledge as d, user_auth

VERSION="1.0.0"
TASKS={"references":"设计参考","modules":"页面模块参考","guidelines":"设计规范参考","ux-checklist":"UX 自查清单"}
FIELDS={"site":("name","sector","summary","focus","model","takeaway","visual_style","design_strengths"),
        "module":("title","category","summary","lesson","type"),
        "pattern":("title","family","question","principle","when"),
        "article":("title","subtitle","category","tags","takeaways")}
WEIGHTS={"name":6,"title":6,"sector":5,"category":5,"family":5,"focus":3}
STOP={"a","an","the","and","or","for","to","of","with","in","on","design","website","page","ui","ux"}
MAX_SCAN=2000

def normalize_brief(data):
    allowed={"task","query","industry","page_type","goal","domain","locale","limit"}
    if not isinstance(data,dict) or set(data)-allowed:user_auth.error(422,"设计需求参数无效")
    task=data.get("task","references")
    if not isinstance(task,str) or task not in TASKS:user_auth.error(422,"任务类型无效")
    out={"task":task}
    for key,cap in (("query",160),("industry",100),("page_type",100),("goal",160),("domain",80),("locale",2)):
        v=data.get(key,"")
        if not isinstance(v,str) or len(v)>cap:user_auth.error(422,"设计需求字段无效："+key)
        out[key]=v.strip()
    if out["domain"] and out["domain"] not in d.TERMS or out["locale"] not in ("","en","zh"):user_auth.error(422,"知识领域或原文语言无效")
    limit=data.get("limit",6)
    if type(limit) is not int or not 1<=limit<=10:user_auth.error(422,"返回数量须为 1–10")
    out["limit"]=limit
    out["terms"]=list(dict.fromkeys(t for field in ("query","industry","page_type","goal") for t in k.search_terms(out[field]) if t not in STOP))[:20]
    if not out["terms"] and not out["domain"]:user_auth.error(422,"请填写具体查询词或知识领域")
    return out

def match_resource(item,kind,terms,parent=None):
    matched={};score=0
    fields={f:k.search_text(item.get(f)) for f in FIELDS[kind]}
    if parent:
        fields["parent_site"]=k.search_text([parent.get("name"),parent.get("sector")])
    for f,text in fields.items():
        hits=[term for term in terms if k.term_matches(term,text)]
        if hits:matched[f]=hits;score+=WEIGHTS.get(f,2)*len(hits)
    return score,matched

def resource_candidates(catalog,brief,kind):
    source=catalog.get(d.COLLECTIONS[kind],{})
    sites=catalog.get("sites",{})
    rows=[]
    for slug,item in sorted(source.items())[:MAX_SCAN]:
        if not isinstance(item,dict):continue
        parent=sites.get(item.get("site_id")) if kind=="module" else None
        if kind=="module" and not isinstance(parent,dict):continue
        score,hits=match_resource(item,kind,brief["terms"],parent)
        if not score:continue
        result={"kind":kind,"id":slug,"title":item.get("name") or item.get("title") or slug,
                "score":score,"matched_fields":hits,"source":"published_catalog",
                "category":item.get("sector") or item.get("category") or item.get("family") or "",
                "excerpt":next((item[f] for f in ("takeaway","lesson","principle","summary","subtitle") if isinstance(item.get(f),str) and item[f].strip()),"")[:1000]}
        if kind=="site" and d.source_url(item.get("url")):result["source_url"]=item["url"]
        if kind=="module":result["parent_site"]={"id":item["site_id"],"title":parent.get("name") or item["site_id"]}
        rows.append(result)
    rows.sort(key=lambda x:(-x["score"],x["id"]))
    return {"items":rows[:brief["limit"]],"matches":len(rows),"scanned":min(len(source),MAX_SCAN),"truncated":len(source)>MAX_SCAN}

def knowledge_candidates(rows,catalog,brief):
    scope=k.approved_retrieval(rows,catalog,domain=brief["domain"],locale=brief["locale"],limit=k.SEARCH_LIMIT)
    matched=[]
    for item in scope["items"]:
        texts={key:k.search_text(item.get(key)) for key in ("title","guidance","applicability","limitations","implementation","checks")}
        texts["evidence_claims"]=k.search_text([e["claim"] for e in item["evidence"]])
        texts["references"]=k.search_text([r["title"] for r in item["references"] if r["published"]])
        hits={f:[t for t in brief["terms"] if k.term_matches(t,text)] for f,text in texts.items()}
        fields=[f for f,v in hits.items() if v]
        score=sum(k.SEARCH_WEIGHTS.get(f,2)*len(hits[f]) for f in fields)
        if brief["terms"] and not score:continue
        matched.append({**item,"score":score,"matched_fields":fields})
    matched.sort(key=lambda x:(-x["score"],x["id"]))
    return {"items":matched[:brief["limit"]],"matches":len(matched),"scanned":scope["scanned_snapshots"],
            "truncated":scope["scan_truncated"],"invalid_snapshots":scope["invalid_snapshots"]}

def run_capability(data,catalog,rows):
    brief=normalize_brief(data)
    knowledge=knowledge_candidates(rows,catalog,brief)
    task=brief["task"]
    kinds={"references":("site","pattern"),"modules":("module","pattern"),"guidelines":(),"ux-checklist":()}[task]
    resources={kind:resource_candidates(catalog,brief,kind) for kind in kinds}
    checks=[]
    if task=="ux-checklist":
        for item in knowledge["items"]:
            for check in item["checks"]:
                if isinstance(check,str) and check.strip() and len(checks)<30:
                    checks.append({"check":check,"knowledge_id":item["id"],"snapshot_sha256":item["snapshot_sha256"],"status":"not_assessed"})
    gaps=[]
    if not knowledge["items"]:gaps.append("no_matching_approved_knowledge")
    if any(not v["items"] for v in resources.values()):gaps.append("no_matching_resource_for_some_types")
    if task=="ux-checklist" and not checks:gaps.append("no_matching_review_checks")
    return {"version":VERSION,"brief":brief,"knowledge":knowledge,"resources":resources,"checks":checks,"gaps":gaps,
            "method":"structured-brief-weighted-lexical-v1","scope":"internal_read_only",
            "note":"资源是已发布参考，知识是已审核快照；匹配分不是设计质量或事实置信度。仅按输入词项推荐，不自动组合页面、不判断实际 UX 是否通过。证据需人工核实。无模型调用。"}

def execute(data):
    normalize_brief(data)
    cms.ensure_cms()
    with user_auth.db() as db:
        rows=db.all("SELECT slug,status,approved_json,approved_at FROM atlas_design_knowledge WHERE status<>'archived' AND approved_json IS NOT NULL ORDER BY slug LIMIT ?",(k.SEARCH_LIMIT+1,))
    return run_capability(data,cms.seo_routes.catalog(),rows)

def tool_catalog():
    """Transport-neutral contracts for a later authenticated Skills/MCP adapter."""
    fields={"query":{"type":"string","maxLength":160},"industry":{"type":"string","maxLength":100},
            "page_type":{"type":"string","maxLength":100},"goal":{"type":"string","maxLength":160},
            "domain":{"type":"string","enum":["",*d.TERMS.keys()]},
            "locale":{"type":"string","enum":["","en","zh"]},"limit":{"type":"integer","minimum":1,"maximum":10}}
    descriptions={"references":"Find published site and pattern references with matching reviewed design knowledge.",
                  "modules":"Find published modules with valid parent sites and related patterns; not an assembled layout.",
                  "guidelines":"Retrieve matching reviewed design guidance with evidence and applicability.",
                  "ux-checklist":"Return source-linked review checks, all initially not assessed."}
    return [{"name":"atlas_"+task.replace("-","_"),"description":descriptions[task],
             "inputSchema":{"type":"object","properties":fields,"additionalProperties":False,
                            "anyOf":[{"required":[field]} for field in ("query","industry","page_type","goal","domain")]},
             "annotations":{"readOnlyHint":True,"destructiveHint":False,"openWorldHint":False}} for task in TASKS]

def execute_tool(name,arguments):
    names={"atlas_"+task.replace("-","_"):task for task in TASKS}
    if not isinstance(name,str) or name not in names or not isinstance(arguments,dict) or "task" in arguments:
        user_auth.error(422,"能力名称或参数无效")
    return execute({**arguments,"task":names[name]})

def schema():
    return {"version":VERSION,"tasks":TASKS,"domains":d.taxonomy(),"fields":{"query":160,"industry":100,"page_type":100,"goal":160},
            "scope":"internal_read_only","model_calls":False,"tools":tool_catalog()}

def register_routes(app):
    from fastapi import Request
    @app.get("/api/admin/design-capabilities/schema",include_in_schema=False)
    def get_schema(request:Request):
        cms.require_admin(request,permission="view")
        return schema()
    @app.post("/api/admin/design-capabilities/run",include_in_schema=False)
    def run(data:dict,request:Request):
        cms.require_admin(request,mutate=True,permission="view")
        return execute(data)

    @app.post("/api/admin/design-capabilities/tool-call",include_in_schema=False)
    def tool_call(data:dict,request:Request):
        cms.require_admin(request,mutate=True,permission="view")
        if set(data)!={"name","arguments"}:user_auth.error(422,"能力调用参数无效")
        return execute_tool(data["name"],data["arguments"])
