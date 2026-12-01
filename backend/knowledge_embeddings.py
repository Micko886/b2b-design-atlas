"""V141.5–6 optional OpenAI embeddings, with existing AI quota and budget.

Index only explicitly selected approved snapshots. No outbound requests on GET,
no user data, drafts, external URLs, or automatic indexing jobs.
"""
import json
import math
import os
from time import monotonic
from urllib.request import Request as HTTPRequest, build_opener
from app import cms_routes as cms, knowledge_entries as k, knowledge_ai as ai, user_auth

MODEL_NAMES=("text-embedding-3-small","text-embedding-3-large")
DIMENSIONS=256
VERSION="approved-fields-v1"
ENDPOINT="https://api.openai.com/v1/embeddings"
SCHEMA="""CREATE TABLE IF NOT EXISTS atlas_knowledge_embeddings (
    slug TEXT NOT NULL, model TEXT NOT NULL, schema_version TEXT NOT NULL,
    snapshot_sha256 TEXT NOT NULL, vector_json TEXT NOT NULL,
    created_at TEXT NOT NULL, PRIMARY KEY(slug,model,schema_version)
)"""

def config():
    model=os.getenv("ATLAS_EMBEDDING_MODEL","").strip()
    key=(os.getenv("ATLAS_AI_OPENAI_KEY","") or (os.getenv("ATLAS_AI_API_KEY","") if ai.provider()=="openai" else "")).strip()
    switched=all(os.getenv(n,"").lower() in ("1","true","yes") for n in ("ATLAS_AI_ENABLED","ATLAS_EMBEDDING_ENABLED"))
    return switched and model in MODEL_NAMES and bool(key),model,key

def policy(model):
    budget=ai.usd_micros("ATLAS_AI_DAILY_BUDGET_USD")
    rate=ai.usd_micros("ATLAS_EMBEDDING_INPUT_USD_PER_MILLION")
    reserve=ai.usd_micros("ATLAS_EMBEDDING_REQUEST_RESERVE_USD")
    if os.getenv("ATLAS_EMBEDDING_PRICE_MODEL","").strip()!="openai:"+model or budget is None or rate is None or reserve is None or reserve<=0:
        user_auth.error(503,"向量服务需配置匹配模型的价格、单次预留与共享每日预算")
    # Input is capped to 7000 UTF-8 bytes; reserve at least 8192 tokens.
    if reserve<(8192*rate+999999)//1000000:
        user_auth.error(503,"向量调用预算预留不足")
    return {"budget_micros":budget,"reserve_micros":reserve,"input_rate":rate,"output_rate":0}

def normalize_vector(v,dimensions=DIMENSIONS):
    if not isinstance(v,list) or len(v)!=dimensions or any(type(x) not in (float,int) or not math.isfinite(x) or abs(x)>1e6 for x in v):
        raise ValueError("invalid embedding")
    norm=math.sqrt(sum(x*x for x in v))
    if norm<=0:raise ValueError("zero embedding")
    return [x/norm for x in v]

def document_text(item):
    # Only reviewed guidance fields, never private draft or URLs.
    parts=[item.get(key,"") for key in ("title","guidance","applicability","limitations","implementation")]
    parts+=item.get("checks",[]) if isinstance(item.get("checks"),list) else []
    return "\n".join(x for x in parts if isinstance(x,str)).encode("utf-8")[:7000].decode("utf-8",errors="ignore")

def request_vector(key,model,text):
    if not isinstance(text,str) or not text.strip() or len(text.encode("utf-8"))>7000:
        user_auth.error(422,"向量输入为空或过长")
    req=HTTPRequest(ENDPOINT,data=json.dumps({"model":model,"input":text,"dimensions":DIMENSIONS,"encoding_format":"float"},ensure_ascii=False).encode(),
                    headers={"Content-Type":"application/json","Authorization":"Bearer "+key},method="POST")
    try:
        with build_opener(ai.NoRedirect()).open(req,timeout=30) as response:raw=response.read(128001)
        if len(raw)>128000:raise ValueError("response too large")
        result=json.loads(raw)
        if result.get("model")!=model or len(result["data"])!=1 or result["data"][0]["index"]!=0:raise ValueError("unexpected result")
        vector=normalize_vector(result["data"][0]["embedding"])
        usage=ai.token_usage({"usage":{"input_tokens":result.get("usage",{}).get("prompt_tokens"),"output_tokens":0}})
        return vector,usage
    except Exception:
        user_auth.error(502,"向量请求失败或返回无效")

def metered_vector(text,task):
    enabled,model,key=config()
    if not enabled:user_auth.error(503,"向量服务未启用或配置不完整")
    _,_,_,limit=ai.config()
    request_id=ai.reserve(limit,"openai:"+model,task,policy=policy(model),revision=VERSION)
    started=monotonic()
    try:vector,usage=request_vector(key,model,text)
    except Exception:
        ai.finish(request_id,"failed",{},started,"request_failed")
        raise
    ai.finish(request_id,"success",usage,started,"validated")
    return vector,model

def snapshots():
    cms.ensure_cms()
    with user_auth.db() as db:
        rows=db.all("SELECT slug,status,approved_json,approved_at FROM atlas_design_knowledge WHERE status<>'archived' AND approved_json IS NOT NULL ORDER BY slug LIMIT ?",(k.SEARCH_LIMIT+1,))
    return rows,cms.seo_routes.catalog()

def vector_rows(model):
    cms.ensure_cms()
    with user_auth.db() as db:
        db.execute(SCHEMA)
        return db.all("SELECT slug,snapshot_sha256,vector_json FROM atlas_knowledge_embeddings WHERE model=? AND schema_version=?",(model,VERSION))

def current_vectors(items,rows):
    by_id={r["slug"]:r for r in rows};out={}
    for item in items:
        row=by_id.get(item["id"])
        if not row or row["snapshot_sha256"]!=item["snapshot_sha256"]:continue
        try:out[item["id"]]=normalize_vector(json.loads(row["vector_json"]))
        except (ValueError,TypeError,OverflowError):continue
    return out

def status():
    enabled,model,_=config()
    rows,catalog=snapshots()
    data=k.approved_retrieval(rows,catalog,limit=k.SEARCH_LIMIT)
    items=data["items"]
    vectors=current_vectors(items,vector_rows(model)) if model in MODEL_NAMES else {}
    missing=[{"id":i["id"],"title":i["title"]} for i in items if i["id"] not in vectors]
    ready=False
    if enabled:
        from fastapi import HTTPException
        try:policy(model);ready=True
        except HTTPException:pass
    return {"configured":enabled,"ready":ready,"model":model if model in MODEL_NAMES else "",
            "dimensions":DIMENSIONS,"eligible":len(items),"indexed":len(vectors),"missing":missing[:30],
            "scan_truncated":data["scan_truncated"],"missing_truncated":len(missing)>30}

def index_one(slug):
    if not isinstance(slug,str) or not cms.SLUG.fullmatch(slug):user_auth.error(422,"知识 ID 无效")
    enabled,model,_=config()
    if not enabled:user_auth.error(503,"向量服务未启用")
    rows,catalog=snapshots()
    items=k.approved_retrieval(rows,catalog,limit=k.SEARCH_LIMIT)["items"]
    item=next((x for x in items if x["id"]==slug),None)
    if not item:user_auth.error(404,"未找到可索引的已审核知识")
    if slug in current_vectors([item],vector_rows(model)):return {"id":slug,"status":"already_current"}
    vector,used_model=metered_vector(document_text(item),"embedding-index")
    # A changed/archived snapshot cannot be installed as current after a request.
    import hashlib
    with user_auth.db() as db:
        db.execute(SCHEMA)
        row=db.one("SELECT status,approved_json FROM atlas_design_knowledge WHERE slug=?",(slug,))
        if not row or row["status"]=="archived" or not row["approved_json"] or hashlib.sha256(k.encode(cms.parse_json(row["approved_json"])).encode("utf-8")).hexdigest()!=item["snapshot_sha256"]:
            user_auth.error(409,"已审核快照已变化，请重新索引")
        db.execute("""INSERT INTO atlas_knowledge_embeddings(slug,model,schema_version,snapshot_sha256,vector_json,created_at)
            VALUES(?,?,?,?,?,?) ON CONFLICT(slug,model,schema_version) DO UPDATE SET snapshot_sha256=excluded.snapshot_sha256,vector_json=excluded.vector_json,created_at=excluded.created_at""",
            (slug,used_model,VERSION,item["snapshot_sha256"],json.dumps(vector),cms.utc_now()))
    return {"id":slug,"status":"indexed"}

def fuse(items,lexical,vectors,query,limit):
    # Reciprocal rank fusion: independent ranked lists; no invented confidence.
    by_id={x["id"]:x for x in items}
    lexical_ids=[x["id"] for x in lexical if x["id"] in by_id]
    semantic=sorted(((slug,sum(a*b for a,b in zip(vector,query))) for slug,vector in vectors.items() if slug in by_id),key=lambda x:(-x[1],x[0]))
    scores={};matched={x["id"]:x for x in lexical}
    for ranking in (lexical_ids,[slug for slug,_ in semantic]):
        for rank,slug in enumerate(ranking,1):scores[slug]=scores.get(slug,0)+1/(60+rank)
    sims=dict(semantic)
    return [{**by_id[slug],"score":round(scores[slug],8),
             "matched_fields":matched.get(slug,{}).get("matched_fields",[]),
             "lexical_score":matched.get(slug,{}).get("score"),
             "cosine_similarity":round(sims[slug],5) if slug in sims else None}
            for slug in sorted(scores,key=lambda s:(-scores[s],s))[:limit]]

def hybrid(q,domain="",kind="",locale="",reference_kind="",reference_id="",limit=10):
    if not isinstance(q,str) or not q.strip() or len(q)>160 or not k.search_terms(q) or not 1<=limit<=20:
        user_auth.error(422,"混合检索需要有效查询词")
    if (domain and domain not in k.d.TERMS or kind and kind not in k.TYPES or locale not in ("","en","zh")
        or reference_kind and reference_kind not in k.d.COLLECTIONS or reference_id and (not reference_kind or not cms.SLUG.fullmatch(reference_id))):
        user_auth.error(422,"检索筛选条件无效")
    enabled,model,_=config()
    if not enabled:user_auth.error(503,"向量检索未启用，请使用关键词检索")
    rows,catalog=snapshots()
    args=(domain,kind,locale,reference_kind,reference_id)
    data=k.approved_retrieval(rows,catalog,"",*args,limit=k.SEARCH_LIMIT)
    items=data["items"];lexical=k.approved_retrieval(rows,catalog,q,*args,limit=k.SEARCH_LIMIT)["items"]
    vectors=current_vectors(items,vector_rows(model))
    if not vectors:
        return {**data,"items":lexical[:limit],"total":len(lexical),"limit":limit,"method":"lexical-fallback-no-index",
                "indexed":0,"eligible":len(items),"note":"没有当前版本向量，未调用模型，使用关键词结果。"}
    query,used_model=metered_vector(q,"embedding-query")
    if used_model!=model:user_auth.error(409,"向量配置已变化，请重新检索")
    return {**data,"items":fuse(items,lexical,vectors,query,limit),"total":len(set(vectors)|{x["id"] for x in lexical}),
            "limit":limit,"method":"hybrid-rrf-v1","indexed":len(vectors),"eligible":len(items),
            "note":"关键词与向量排名融合；向量覆盖可能不完整，排名不是质量或事实置信度。无阈值保证，须人工验证。"}
