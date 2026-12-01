"""V138 internal reviewed design knowledge. Never included in public catalogs."""
import json
import re
from typing import Literal
from fastapi import FastAPI, Request
from pydantic import BaseModel, Field
from app import cms_routes as cms, user_auth, design_knowledge as d

TYPES={"principle":"设计原则","rule":"设计规则","guideline":"设计指南","method":"设计方法",
       "checklist":"验收清单","anti-pattern":"反面案例","specification":"技术及设计规范","definition":"专业概念"}
SCHEMA=[
    """CREATE TABLE IF NOT EXISTS atlas_design_knowledge (
        slug TEXT PRIMARY KEY, draft_json TEXT NOT NULL, approved_json TEXT,
        status TEXT NOT NULL CHECK(status IN ('draft','review','approved','archived')),
        revision INTEGER NOT NULL, created_by TEXT NOT NULL REFERENCES atlas_users(id),
        updated_by TEXT NOT NULL REFERENCES atlas_users(id), created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL, approved_by TEXT, approved_at TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS atlas_design_knowledge_history (
        slug TEXT NOT NULL, revision INTEGER NOT NULL, action TEXT NOT NULL,
        actor_id TEXT NOT NULL, created_at TEXT NOT NULL, snapshot_json TEXT NOT NULL,
        reason TEXT NOT NULL DEFAULT '', PRIMARY KEY(slug,revision)
    )""",
    """CREATE INDEX IF NOT EXISTS atlas_design_knowledge_status ON atlas_design_knowledge(status,updated_at)"""
]
TEXT={"title":160,"guidance":4000,"applicability":2000,"limitations":2000,"implementation":3000}
FIELDS={"id","schema_version","type","domain","source_locale","checks","references","evidence",*TEXT}

class Create(BaseModel):
    slug:str
    payload:dict

class Draft(BaseModel):
    expected_revision:int=Field(ge=1)
    payload:dict

def invalid(message):user_auth.error(422,message)

def clean(slug,payload):
    if not isinstance(slug,str) or not cms.SLUG.fullmatch(slug):invalid("知识标识无效")
    if not isinstance(payload,dict) or set(payload)-FIELDS:invalid("知识字段无效")
    if payload.get("id",slug)!=slug or payload.get("schema_version",d.VERSION)!=d.VERSION:invalid("知识标识或版本无效")
    if not isinstance(payload.get("type"),str) or payload["type"] not in TYPES or not isinstance(payload.get("domain"),str) or payload["domain"] not in d.TERMS:invalid("请选择知识类型和领域")
    if payload.get("source_locale") not in ("en","zh"):invalid("请选择原文语言")
    out={"id":slug,"schema_version":d.VERSION,"type":payload["type"],"domain":payload["domain"],"source_locale":payload["source_locale"]}
    for key,limit in TEXT.items():
        value=payload.get(key,"")
        if not isinstance(value,str) or len(value)>limit:invalid("知识字段无效或过长："+key)
        if key=="title" and not value.strip():invalid("请填写标题")
        if value.strip():out[key]=value.strip()
    checks=payload.get("checks",[])
    if not isinstance(checks,list) or len(checks)>20 or any(not isinstance(x,str) or not x.strip() or len(x)>500 for x in checks):invalid("验收清单格式无效")
    out["checks"]=list(dict.fromkeys(x.strip() for x in checks))
    refs=payload.get("references",[])
    if not isinstance(refs,list) or len(refs)>40:invalid("关联资源列表无效")
    unique=set();out["references"]=[]
    for ref in refs:
        if not isinstance(ref,dict) or set(ref)!={"kind","id"} or not isinstance(ref["kind"],str) or ref["kind"] not in d.COLLECTIONS or not isinstance(ref["id"],str) or not cms.SLUG.fullmatch(ref["id"]):invalid("关联资源必须使用现有资源类型和稳定 ID")
        key=(ref["kind"],ref["id"])
        if key in unique:invalid("关联资源重复")
        unique.add(key);out["references"].append(dict(ref))
    evidence=payload.get("evidence",[])
    if not isinstance(evidence,list) or len(evidence)>24:invalid("证据列表无效")
    unique=set();out["evidence"]=[]
    for e in evidence:
        if not isinstance(e,dict) or set(e)!={"url","observed_on","claim","type"}:invalid("证据须包含来源、日期、类型与支持的论点")
        if not d.source_url(e["url"]) or not d.valid_date(e["observed_on"]) or e["type"] not in d.EVIDENCE or not isinstance(e["claim"],str) or not e["claim"].strip() or len(e["claim"])>1000:invalid("证据格式无效")
        key=(e["url"],e["observed_on"],e["claim"].strip(),e["type"])
        if key in unique:invalid("证据重复")
        unique.add(key);out["evidence"].append({**e,"claim":e["claim"].strip()})
    return out

def check_review(payload,catalog):
    if not payload.get("guidance"):invalid("请填写核心知识内容")
    if not payload["evidence"]:invalid("审核前至少填写一条可核查证据")
    if payload["type"]!="definition" and not payload.get("applicability"):invalid("请填写适用条件")
    if payload["type"] in ("rule","checklist","anti-pattern","specification") and not payload["checks"]:invalid("请填写至少一条验收标准")
    for ref in payload["references"]:
        if ref["id"] not in catalog.get(d.COLLECTIONS[ref["kind"]],{}):invalid("关联资源尚未发布或不存在："+ref["kind"]+":"+ref["id"])

def encode(payload):return json.dumps(payload,ensure_ascii=False,sort_keys=True)
def record(db,slug,revision,action,uid,now,payload,reason=""):
    db.execute("""INSERT INTO atlas_design_knowledge_history(slug,revision,action,actor_id,created_at,snapshot_json,reason)
        VALUES(?,?,?,?,?,?,?)""",(slug,revision,action,uid,now,encode(payload),reason))

def get_row(db,slug):
    row=db.one("SELECT * FROM atlas_design_knowledge WHERE slug=?",(slug,))
    if not row:user_auth.error(404,"知识条目不存在")
    return row

def check_revision(row,expected):
    if row["revision"]!=expected:user_auth.error(409,"版本已更新，请重新打开")

def similarity_grams(text):
    text=re.sub(r"[\W_]+","",d.normalized(text))[:4000]
    return {text[i:i+2] for i in range(len(text)-1)} if len(text)>1 else set()

def gram_similarity(a,b):
    return len(a&b)/len(a|b) if a and b else 0.0

def similarity(a,b):
    """Conservative lexical candidates, not semantic equivalence."""
    return gram_similarity(similarity_grams(a),similarity_grams(b))

def similar_knowledge(payload,reference=None,exclude=None):
    cms.ensure_cms()
    with user_auth.db() as db:
        rows=db.all("SELECT slug,status,draft_json,approved_json FROM atlas_design_knowledge WHERE status<>'archived' ORDER BY updated_at DESC,slug LIMIT 2001")
    result=[]
    for row in rows[:2000]:
        if row["slug"]==exclude:continue
        variants=[("draft",cms.parse_json(row["draft_json"]))]
        if row["approved_json"]:variants.append(("approved",cms.parse_json(row["approved_json"])))
        matches=[]
        for version,p in variants:
            title=similarity(payload.get("title",""),p.get("title",""))
            guidance=similarity(payload.get("guidance",""),p.get("guidance",""))
            exact=bool(d.normalized(payload.get("title",""))) and d.normalized(payload.get("title",""))==d.normalized(p.get("title",""))
            shared=bool(reference and reference in p.get("references",[]))
            if exact or title>=.55 or guidance>=.5 or shared:
                matches.append({"slug":row["slug"],"title":p["title"],"status":row["status"],"version":version,
                    "exact_title":exact,"title_similarity":round(title,3),"guidance_similarity":round(guidance,3),"shared_reference":shared})
        if matches:result.append(max(matches,key=lambda x:(x["exact_title"],max(x["title_similarity"],x["guidance_similarity"]),x["shared_reference"],x["version"]=="approved")))
    result.sort(key=lambda x:(not x["exact_title"],-max(x["title_similarity"],x["guidance_similarity"]),not x["shared_reference"],x["slug"]))
    return {"items":result[:8],"truncated":len(rows)>2000,"method":"lexical-bigram-and-reference","note":"仅相似候选，不代表重复；跨语言同义知识可能遗漏。"}

class SimilarRequest(BaseModel):
    title:str=Field(max_length=160)
    guidance:str=Field(default="",max_length=4000)
    exclude:str|None=None


# V141: bounded, deterministic retrieval over reviewed knowledge, not drafts.
SEARCH_LIMIT=1000
SEARCH_WEIGHTS={"title":8,"guidance":5,"applicability":4,"limitations":3,
                "implementation":3,"checks":3,"evidence_claims":2,"references":2,"id":2}

def search_terms(text):
    # Chinese phrases remain intact; English terms are normalized words.
    return list(dict.fromkeys(re.findall(r"[^\W_]+",d.normalized(text))))

def search_text(value):
    if isinstance(value,str):return d.normalized(value)
    if isinstance(value,list):return " ".join(d.normalized(v) for v in value if isinstance(v,str))
    return ""

def term_matches(term,text):
    if re.search(r"[\u3400-\u9fff]",term):return term in text
    return bool(re.search(r"(?<![a-z0-9])"+re.escape(term)+r"(?![a-z0-9])",text))

def approved_retrieval(rows,catalog,q="",domain="",kind="",locale="",reference_kind="",reference_id="",offset=0,limit=20):
    import hashlib
    terms=search_terms(q)
    candidates=[];invalid_rows=0;scanned=0
    for row in rows[:SEARCH_LIMIT]:
        if row["status"]=="archived" or not row["approved_json"]:continue
        scanned+=1
        try:p=cms.parse_json(row["approved_json"])
        except (ValueError,TypeError):invalid_rows+=1;continue
        if not isinstance(p,dict) or not isinstance(p.get("title"),str) or not p["title"].strip():
            invalid_rows+=1;continue
        if domain and p.get("domain")!=domain or kind and p.get("type")!=kind or locale and p.get("source_locale")!=locale:continue
        refs=[];ref_text=[]
        for ref in p.get("references",[]) if isinstance(p.get("references"),list) else []:
            if not isinstance(ref,dict):continue
            rk,rid=ref.get("kind"),ref.get("id")
            if not isinstance(rk,str) or rk not in d.COLLECTIONS or not isinstance(rid,str):continue
            resource=catalog.get(d.COLLECTIONS[rk],{}).get(rid)
            exists=isinstance(resource,dict)
            name=(resource.get("name") or resource.get("title") or rid) if exists else rid
            name=name if isinstance(name,str) else rid
            refs.append({"kind":rk,"id":rid,"title":name,"published":exists})
            if exists:ref_text.extend((rid,name))
        if reference_kind and not any(x["kind"]==reference_kind and x["published"] and (not reference_id or x["id"]==reference_id) for x in refs):continue
        evidence=[]
        for e in p.get("evidence",[]) if isinstance(p.get("evidence"),list) else []:
            if isinstance(e,dict) and d.source_url(e.get("url")) and d.valid_date(e.get("observed_on")) and isinstance(e.get("claim"),str) and isinstance(e.get("type"),str) and e["type"] in d.EVIDENCE:
                evidence.append({k:e[k] for k in ("url","observed_on","claim","type")})
        texts={key:search_text(p.get(key)) for key in ("title","guidance","applicability","limitations","implementation","checks")}
        texts.update(id=search_text(row["slug"]),references=search_text(ref_text),evidence_claims=search_text([e["claim"] for e in evidence]))
        hits={key:[term for term in terms if term_matches(term,text)] for key,text in texts.items()}
        matched=set(t for values in hits.values() for t in values)
        if terms and not all(t in matched for t in terms):continue
        score=sum(SEARCH_WEIGHTS[key]*len(values) for key,values in hits.items())
        if terms and d.normalized(q)==texts["title"]:score+=20
        if terms and d.normalized(q)==texts["id"]:score+=20
        candidates.append({"id":row["slug"],"title":p["title"],"domain":p.get("domain"),"type":p.get("type"),
                           "source_locale":p.get("source_locale"),"guidance":p.get("guidance",""),
                           "applicability":p.get("applicability",""),"limitations":p.get("limitations",""),
                           "implementation":p.get("implementation",""),"checks":p.get("checks",[]),
                           "references":refs,"evidence":evidence,"approved_at":row.get("approved_at"),
                           "snapshot_sha256":hashlib.sha256(encode(p).encode("utf-8")).hexdigest(),
                           "matched_fields":[key for key,values in hits.items() if values],"score":score})
    candidates.sort(key=lambda x:(-x["score"],x["id"]))
    return {"items":candidates[offset:offset+limit],"total":len(candidates),"offset":offset,"limit":limit,
            "scanned_snapshots":scanned,"scan_truncated":len(rows)>SEARCH_LIMIT,"invalid_snapshots":invalid_rows,
            "method":"weighted-lexical-v1","scope":"internal-approved-snapshots",
            "note":"只检索未归档的已审核快照，所有查询词均需命中；分数是词项匹配排序，不是知识质量或事实置信度。关联资源来自当前已发布目录，证据须人工核实；暂不支持跨语言语义检索。"}

def search_approved(q="",domain="",kind="",locale="",reference_kind="",reference_id="",offset=0,limit=20):
    if (len(q)>160 or (q.strip() and not search_terms(q)) or (domain and domain not in d.TERMS)
        or (kind and kind not in TYPES) or locale not in ("","en","zh")
        or (reference_kind and reference_kind not in d.COLLECTIONS)
        or (reference_id and (not reference_kind or not cms.SLUG.fullmatch(reference_id)))
        or not 0<=offset<=100000 or not 1<=limit<=20):
        invalid("检索参数无效")
    cms.ensure_cms()
    with user_auth.db() as db:
        rows=db.all("SELECT slug,status,approved_json,approved_at FROM atlas_design_knowledge WHERE status<>'archived' AND approved_json IS NOT NULL ORDER BY slug LIMIT ?",(SEARCH_LIMIT+1,))
    return approved_retrieval(rows,cms.seo_routes.catalog(),q,domain,kind,locale,reference_kind,reference_id,offset,limit)


def retrieval_metrics(ranked,expected,top_k=10):
    """Metrics against explicit binary relevance labels, not inferred truth."""
    import math
    ids=list(dict.fromkeys(ranked))[:top_k];expected=set(expected)
    if not expected:return None
    hits=[int(slug in expected) for slug in ids]
    dcg=sum(hit/math.log2(i+2) for i,hit in enumerate(hits))
    ideal=sum(1/math.log2(i+2) for i in range(min(top_k,len(expected))))
    return {"precision_at_k":sum(hits)/top_k,"recall_at_k":sum(hits)/len(expected),
            "reciprocal_rank":next((1/(i+1) for i,hit in enumerate(hits) if hit),0.0),
            "ndcg_at_k":dcg/ideal,"hits":sum(hits)}

def evaluate_retrieval(cases,top_k=10):
    if type(top_k) is not int or not 1<=top_k<=20 or not isinstance(cases,list) or not 1<=len(cases)<=10:
        invalid("评估最多 10 个查询，K 为 1–20")
    for case in cases:
        if not isinstance(case,dict) or set(case)!={"q","expected_ids"}:invalid("评估用例格式无效")
        q,ids=case["q"],case["expected_ids"]
        if not isinstance(q,str) or not q.strip() or len(q)>160 or not search_terms(q) or not isinstance(ids,list) or not 1<=len(ids)<=40 or any(not isinstance(x,str) or not cms.SLUG.fullmatch(x) for x in ids):
            invalid("评估查询或预期知识 ID 无效")
    cms.ensure_cms()
    with user_auth.db() as db:
        rows=db.all("SELECT slug,status,approved_json,approved_at FROM atlas_design_knowledge WHERE status<>'archived' AND approved_json IS NOT NULL ORDER BY slug LIMIT ?",(SEARCH_LIMIT+1,))
    catalog=cms.seo_routes.catalog()
    scope=approved_retrieval(rows,catalog,limit=SEARCH_LIMIT)
    available={x["id"] for x in scope["items"]}
    results=[]
    for case in cases:
        expected=set(case["expected_ids"]);missing=sorted(expected-available)
        result=approved_retrieval(rows,catalog,q=case["q"],limit=top_k)
        ranked=[x["id"] for x in result["items"]]
        metrics=retrieval_metrics(ranked,expected,top_k) if not missing else None
        results.append({"q":case["q"],"expected_ids":sorted(expected),"unavailable_ids":missing,
                        "returned_ids":ranked,"metrics":metrics})
    valid=[r["metrics"] for r in results if r["metrics"] is not None]
    averages={key:sum(m[key] for m in valid)/len(valid) for key in ("precision_at_k","recall_at_k","reciprocal_rank","ndcg_at_k")} if valid else None
    return {"method":"weighted-lexical-v1","top_k":top_k,"cases":results,"evaluated_cases":len(valid),
            "averages":averages,"scan_truncated":scope["scan_truncated"],"scanned_snapshots":scope["scanned_snapshots"],
            "note":"使用人工指定相关知识 ID，仅衡量此标签集合；标签缺失或不在当前扫描范围的用例不计入平均值。不是线上真实用户准确率，不调用模型。"}

def register_routes(app:FastAPI):
    @app.post("/api/admin/knowledge/similar",include_in_schema=False)
    def similar(data:SimilarRequest,request:Request):
        cms.require_admin(request,mutate=True,permission="edit")
        if not data.title.strip() and not data.guidance.strip():invalid("请先填写标题或核心知识")
        if data.exclude and not cms.SLUG.fullmatch(data.exclude):invalid("知识 ID 无效")
        return similar_knowledge({"title":data.title,"guidance":data.guidance},exclude=data.exclude)

    @app.get("/api/admin/knowledge/retrieve",include_in_schema=False)
    def retrieve(request:Request,q:str="",domain:str="",kind:str="",locale:str="",reference_kind:str="",reference_id:str="",offset:int=0,limit:int=20):
        cms.require_admin(request,permission="view")
        return search_approved(q,domain,kind,locale,reference_kind,reference_id,offset,limit)

    @app.get("/api/admin/knowledge/embedding-status",include_in_schema=False)
    def embedding_status(request:Request):
        cms.require_admin(request,permission="view")
        from app import knowledge_embeddings as emb
        return emb.status()

    @app.post("/api/admin/knowledge/embedding-index",include_in_schema=False)
    def embedding_index(data:dict,request:Request):
        cms.require_admin(request,mutate=True,permission="edit")
        from app import knowledge_embeddings as emb
        if set(data)!={"id"} or not isinstance(data["id"],str):invalid("索引参数无效")
        return emb.index_one(data["id"])

    @app.post("/api/admin/knowledge/hybrid",include_in_schema=False)
    def hybrid_search(data:dict,request:Request):
        cms.require_admin(request,mutate=True,permission="edit")
        from app import knowledge_embeddings as emb
        allowed={"q","domain","kind","locale","reference_kind","reference_id"}
        if set(data)-allowed or any(not isinstance(v,str) for v in data.values()):invalid("检索参数无效")
        return emb.hybrid(**data) if "q" in data else invalid("请输入查询词")

    @app.post("/api/admin/knowledge/retrieval-evaluate",include_in_schema=False)
    def retrieval_evaluate(data:dict,request:Request):
        cms.require_admin(request,mutate=True,permission="view")
        if set(data)-{"cases","top_k"} or "cases" not in data:invalid("评估参数无效")
        return evaluate_retrieval(data["cases"],data.get("top_k",10))

    @app.get("/api/admin/knowledge/schema",include_in_schema=False)
    def schema(request:Request):
        cms.require_admin(request,permission="view")
        return {"version":d.VERSION,"types":TYPES,"domains":d.taxonomy(),"reference_kinds":list(d.COLLECTIONS),
                "evidence_types":list(d.EVIDENCE),"note":"内部知识；证据格式合规不等于事实已验证。"}

    @app.get("/api/admin/knowledge",include_in_schema=False)
    def list_items(request:Request,q:str="",status:str="",domain:str="",offset:int=0,limit:int=50):
        cms.require_admin(request,permission="view");cms.ensure_cms()
        if len(q)>160 or status not in ("","draft","review","approved","archived") or (domain and domain not in d.TERMS) or not 0<=offset<=100000 or not 1<=limit<=100:invalid("筛选参数无效")
        with user_auth.db() as db:
            rows=db.all("SELECT slug,status,revision,updated_at,draft_json,approved_json FROM atlas_design_knowledge ORDER BY updated_at DESC,slug")
        items=[]
        for row in rows:
            p=cms.parse_json(row["draft_json"])
            if status and row["status"]!=status or domain and p["domain"]!=domain:continue
            if q and q.casefold() not in (row["slug"]+" "+p["title"]).casefold():continue
            items.append({"slug":row["slug"],"title":p["title"],"type":p["type"],"domain":p["domain"],
                "status":row["status"],"revision":row["revision"],"updated_at":row["updated_at"],"has_approved":bool(row["approved_json"])})
        return {"items":items[offset:offset+limit],"total":len(items),"offset":offset,"limit":limit}

    @app.get("/api/admin/knowledge/related",include_in_schema=False)
    def related(request:Request,kind:Literal["site","module","pattern","article"],id:str,offset:int=0,limit:int=30):
        cms.require_admin(request,permission="view");cms.ensure_cms()
        if not cms.SLUG.fullmatch(id) or not 0<=offset<=100000 or not 1<=limit<=100:invalid("关联查询参数无效")
        with user_auth.db() as db:
            rows=db.all("SELECT slug,status,revision,draft_json,approved_json FROM atlas_design_knowledge ORDER BY updated_at DESC,slug")
        items=[]
        ref={"kind":kind,"id":id}
        for row in rows:
            draft=cms.parse_json(row["draft_json"]);approved=cms.parse_json(row["approved_json"]) or {}
            in_draft=ref in draft.get("references",[])
            in_approved=ref in approved.get("references",[])
            if in_draft or in_approved:
                items.append({"slug":row["slug"],"title":draft["title"],"status":row["status"],"revision":row["revision"],
                    "draft_reference":in_draft,"approved_reference":in_approved})
        return {"items":items[offset:offset+limit],"total":len(items),"offset":offset,"limit":limit}

    @app.get("/api/admin/knowledge/{slug}/diff",include_in_schema=False)
    def diff(slug:str,request:Request,revision:int=0):
        cms.require_admin(request,permission="view");cms.ensure_cms()
        if revision<0:invalid("版本号无效")
        with user_auth.db() as db:
            row=get_row(db,slug)
            if revision:
                history=db.one("SELECT snapshot_json FROM atlas_design_knowledge_history WHERE slug=? AND revision=?",(slug,revision))
                if not history:user_auth.error(404,"历史版本不存在")
                baseline=cms.parse_json(history["snapshot_json"])
            else:baseline=cms.parse_json(row["approved_json"])
        current=cms.parse_json(row["draft_json"])
        fields=[{"field":key,"before":(baseline or {}).get(key),"after":current.get(key)}
                for key in sorted(set(baseline or {})|set(current)) if (baseline or {}).get(key)!=current.get(key)]
        return {"baseline":"history" if revision else "approved","baseline_exists":baseline is not None,
                "revision":row["revision"],"changed":fields}

    @app.get("/api/admin/knowledge/{slug}",include_in_schema=False)
    def detail(slug:str,request:Request):
        cms.require_admin(request,permission="view");cms.ensure_cms()
        with user_auth.db() as db:
            row=get_row(db,slug)
            history=db.all("SELECT revision,action,actor_id,created_at,reason FROM atlas_design_knowledge_history WHERE slug=? ORDER BY revision DESC LIMIT 100",(slug,))
        return {"slug":slug,"status":row["status"],"revision":row["revision"],"payload":cms.parse_json(row["draft_json"]),
                "approved":cms.parse_json(row["approved_json"]),"approved_at":row["approved_at"],"history":history}

    @app.post("/api/admin/knowledge",include_in_schema=False,status_code=201)
    def create(data:Create,request:Request):
        session=cms.require_admin(request,mutate=True,permission="edit")
        p=clean(data.slug,data.payload);cms.ensure_cms();uid=session["user_id"];now=cms.utc_now()
        with user_auth.db() as db:
            result=db.execute("""INSERT INTO atlas_design_knowledge(slug,draft_json,status,revision,created_by,updated_by,created_at,updated_at)
                VALUES(?,?,'draft',1,?,?,?,?) ON CONFLICT(slug) DO NOTHING""",(data.slug,encode(p),uid,uid,now,now))
            if result.rowcount!=1:user_auth.error(409,"知识标识已存在")
            record(db,data.slug,1,"create",uid,now,p)
        return {"slug":data.slug,"revision":1,"status":"draft"}

    @app.put("/api/admin/knowledge/{slug}",include_in_schema=False)
    def save(slug:str,data:Draft,request:Request):
        session=cms.require_admin(request,mutate=True,permission="edit")
        p=clean(slug,data.payload);cms.ensure_cms();uid=session["user_id"];now=cms.utc_now()
        with user_auth.db() as db:
            row=get_row(db,slug);check_revision(row,data.expected_revision);rev=row["revision"]+1
            result=db.execute("""UPDATE atlas_design_knowledge SET draft_json=?,status='draft',revision=?,updated_by=?,updated_at=?
                WHERE slug=? AND revision=?""",(encode(p),rev,uid,now,slug,data.expected_revision))
            if result.rowcount!=1:user_auth.error(409,"版本冲突")
            record(db,slug,rev,"save",uid,now,p)
        return {"slug":slug,"revision":rev,"status":"draft"}

    def transition(slug,expected,action,session,reason=""):
        cms.ensure_cms();uid=session["user_id"];now=cms.utc_now()
        catalog=cms.seo_routes.catalog() if action in ("submit","approve") else {}
        with user_auth.db() as db:
            row=get_row(db,slug);check_revision(row,expected)
            p=clean(slug,cms.parse_json(row["draft_json"]));approved=row["approved_json"];by=row["approved_by"];at=row["approved_at"]
            if action=="submit" and row["status"]=="draft":
                check_review(p,catalog);status="review"
            elif action=="approve" and row["status"]=="review":
                check_review(p,catalog);status="approved";approved=encode(p);by=uid;at=now
            elif action=="reject" and row["status"]=="review":
                cms.validate_review_reason(reason);status="draft"
            elif action=="archive" and (row["status"]=="approved" or approved):
                status="archived";approved=None;by=None;at=None
            else:user_auth.error(409,"当前状态不允许此操作")
            rev=row["revision"]+1
            result=db.execute("""UPDATE atlas_design_knowledge SET status=?,approved_json=?,approved_by=?,approved_at=?,revision=?,updated_by=?,updated_at=?
                WHERE slug=? AND revision=?""",(status,approved,by,at,rev,uid,now,slug,expected))
            if result.rowcount!=1:user_auth.error(409,"版本冲突")
            record(db,slug,rev,action,uid,now,p,reason.strip())
        return {"slug":slug,"revision":rev,"status":status}

    @app.post("/api/admin/knowledge/{slug}/submit",include_in_schema=False)
    def submit(slug:str,data:cms.Change,request:Request):
        return transition(slug,data.expected_revision,"submit",cms.require_admin(request,mutate=True,permission="edit"))

    @app.post("/api/admin/knowledge/{slug}/approve",include_in_schema=False)
    def approve(slug:str,data:cms.Change,request:Request):
        return transition(slug,data.expected_revision,"approve",cms.require_admin(request,mutate=True,permission="review"))

    @app.post("/api/admin/knowledge/{slug}/reject",include_in_schema=False)
    def reject(slug:str,data:cms.RejectDecision,request:Request):
        return transition(slug,data.expected_revision,"reject",cms.require_admin(request,mutate=True,permission="review"),data.reason)

    @app.post("/api/admin/knowledge/{slug}/archive",include_in_schema=False)
    def archive(slug:str,data:cms.Change,request:Request):
        return transition(slug,data.expected_revision,"archive",cms.require_admin(request,mutate=True,permission="review"))

    @app.post("/api/admin/knowledge/{slug}/restore",include_in_schema=False)
    def restore(slug:str,data:cms.Restore,request:Request):
        session=cms.require_admin(request,mutate=True,permission="edit");cms.ensure_cms();uid=session["user_id"];now=cms.utc_now()
        with user_auth.db() as db:
            row=get_row(db,slug);check_revision(row,data.expected_revision)
            old=db.one("SELECT snapshot_json FROM atlas_design_knowledge_history WHERE slug=? AND revision=?",(slug,data.revision))
            if not old:user_auth.error(404,"历史版本不存在")
            p=clean(slug,cms.parse_json(old["snapshot_json"]));rev=row["revision"]+1
            result=db.execute("""UPDATE atlas_design_knowledge SET draft_json=?,status='draft',revision=?,updated_by=?,updated_at=?
                WHERE slug=? AND revision=?""",(encode(p),rev,uid,now,slug,data.expected_revision))
            if result.rowcount!=1:user_auth.error(409,"版本冲突")
            record(db,slug,rev,"restore",uid,now,p)
        return {"slug":slug,"revision":rev,"status":"draft"}
