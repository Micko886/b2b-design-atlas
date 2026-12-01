"""V140 — read-only asset governance, independent of SEO scoring and AI."""
from collections import Counter,defaultdict
from datetime import date,datetime,timezone
from app import design_knowledge as d, cms_routes as cms, locale_content as locale, user_auth

def groups(index):
    return [sorted(set(ids)) for _,ids in sorted(index.items()) if len(set(ids))>1]

def report(catalog,knowledge_rows,dossiers,today=None):
    today=today or datetime.now(timezone.utc).date()
    baseline=d.audit(catalog)
    issues=[];duplicates={};taxonomy={};coverage={}
    names=defaultdict(list);module_keys=defaultdict(list);module_shots=defaultdict(list)
    industry=defaultdict(lambda:{"sites":0,"sites_with_modules":0,"modules":0})
    per_site=Counter()
    sites=catalog.get("sites",{})
    def issue(kind,slug,code,field):
        issues.append({"kind":kind,"id":slug,"code":code,"field":field})
    for slug,item in catalog.get("modules",{}).items():
        if not isinstance(item,dict):continue
        site=item.get("site_id");title=d.normalized(item.get("title"));category=d.normalized(item.get("category"))
        if isinstance(site,str) and site in sites:
            per_site[site]+=1
            if title and category:module_keys[(site,category,title)].append(slug)
            shot=item.get("screenshot_url")
            if isinstance(shot,str) and shot.strip():module_shots[(site,shot)].append(slug)
    for slug,item in sites.items():
        if not isinstance(item,dict):continue
        name=d.normalized(item.get("name"))
        if name:names[name].append(slug)
        sector=item.get("sector")
        if not isinstance(sector,str) or not sector.strip():sector="(未记录)"
        v=industry[sector];v["sites"]+=1;v["modules"]+=per_site[slug];v["sites_with_modules"]+=int(per_site[slug]>0)
        if not per_site[slug]:issue("site",slug,"no_modules","site_id")
    duplicates={"site_url":baseline["duplicate_url_candidates"],"site_name":groups(names),
                "module_title_same_site_category":groups(module_keys),"module_capture_same_site":groups(module_shots)}
    tags=defaultdict(set);tag_counts=Counter()
    for slug,item in catalog.get("articles",{}).items():
        if not isinstance(item,dict):continue
        values=item.get("tags",[])
        if not isinstance(values,list):continue
        local=Counter()
        for tag in values:
            norm=d.normalized(tag)
            if not norm:continue
            tags[norm].add(tag);tag_counts[tag]+=1;local[norm]+=1
        if any(n>1 for n in local.values()):issue("article",slug,"duplicate_tags","tags")
    taxonomy={"category_variants":baseline["category_spelling_candidates"],
              "tag_variants":[sorted(v) for _,v in sorted(tags.items()) if len(v)>1],
              "tag_counts":dict(sorted(tag_counts.items())),"domain_dictionary":d.taxonomy()}
    rights=Counter();evidence_age=Counter();language={}
    for kind,collection in d.COLLECTIONS.items():
        data=catalog.get(collection,{})
        counts=Counter();research=Counter()
        for slug,item in data.items():
            if not isinstance(item,dict):continue
            counts["total"]+=1
            try:
                if locale.complete(kind,item,"en") and locale.complete(kind,item,"zh"):counts["paired"]+=1
                else:issue(kind,slug,"translation_incomplete","translations")
            except (TypeError,ValueError,KeyError,AttributeError):
                issue(kind,slug,"translation_invalid","translations")
            keys=d.research_keys(kind)
            n=sum(isinstance(item.get(key),str) and bool(item[key].strip()) for key in keys)
            research["present"]+=n;research["possible"]+=len(keys)
            if n:research["with_any"]+=1
            if n==len(keys):research["all_present"]+=1
            meta=item.get(d.META)
            if not isinstance(meta,dict):meta={}
            status=meta.get("rights")
            rights[status if status in ("permitted","restricted","unknown") else "not_recorded"]+=1
            dates=[]
            for e in meta.get("evidence",[]) if isinstance(meta.get("evidence"),list) else []:
                if isinstance(e,dict) and d.valid_date(e.get("observed_on")):
                    observed=date.fromisoformat(e["observed_on"])
                    if observed>today:issue(kind,slug,"future_evidence_date","evidence")
                    else:dates.append(observed)
            if not dates:evidence_age["no_valid_date"]+=1
            elif (today-max(dates)).days>365:
                evidence_age["over_365_days"]+=1;issue(kind,slug,"evidence_review_due","evidence")
            else:evidence_age["within_365_days"]+=1
        language[kind]={"total":counts["total"],"paired":counts["paired"]}
        coverage[kind]={"total":counts["total"],"research_present":research["present"],"research_possible":research["possible"],
                        "with_research":research["with_any"],"all_research_fields_present":research["all_present"]}
    statuses=Counter();approved_domains=Counter();approved_types=Counter();approved=0;linked=0
    for row in knowledge_rows:
        statuses[row["status"]]+=1
        if row["status"]=="archived" or not row["approved_json"]:continue
        p=cms.parse_json(row["approved_json"])
        if not isinstance(p,dict):issue("knowledge",row["slug"],"invalid_approved_snapshot","approved_json");continue
        approved+=1
        if isinstance(p.get("domain"),str):approved_domains[p["domain"]]+=1
        if isinstance(p.get("type"),str):approved_types[p["type"]]+=1
        refs=p.get("references",[])
        if not isinstance(refs,list):refs=[];issue("knowledge",row["slug"],"invalid_reference","references")
        if refs:linked+=1
        for r in refs:
            if not isinstance(r,dict) or not isinstance(r.get("kind"),str) or r["kind"] not in d.COLLECTIONS or not isinstance(r.get("id"),str) or r["id"] not in catalog.get(d.COLLECTIONS[r["kind"]],{}):
                issue("knowledge",row["slug"],"broken_approved_reference","references")
    legacy_ids=sorted(slug for slug,item in dossiers.items() if isinstance(item,dict)) if isinstance(dossiers,dict) else []
    legacy={"total":len(legacy_ids),"linked_published_sites":sum(slug in sites for slug in legacy_ids),
            "unlinked_ids":[slug for slug in legacy_ids if slug not in sites]}
    issues.sort(key=lambda x:(x["kind"],x["id"],x["code"],x["field"]))
    return {"version":"140.1","as_of":today.isoformat(),"baseline":baseline,
            "duplicates":duplicates,"taxonomy":taxonomy,"coverage":coverage,"languages":language,
            "industries":[{"industry":name,**value} for name,value in sorted(industry.items())],
            "knowledge":{"total":len(knowledge_rows),"statuses":dict(statuses),"approved_snapshots":approved,"approved_with_references":linked,
                         "approved_domains":{key:approved_domains[key] for key in d.TERMS},"approved_types":dict(approved_types)},
            "legacy_dossiers":legacy,"rights_declarations":dict(rights),"evidence_recency":dict(evidence_age),
            "additional_issue_count":len(issues),"additional_issue_counts":dict(Counter(x["code"] for x in issues)),
            "additional_issues":issues[:500],"additional_issues_truncated":len(issues)>500,
            "note":"覆盖度为实际分类分布与字段存在率，不是质量评分；选填字段缺失不代表缺陷。重复候选不自动合并。365 天仅为编辑复查阈值；授权声明不是法律证明。已审核知识快照独立于公开资源，草稿不计入已审核分布。"}

# V140.7: inspect published references only, not unreferenced media or drafts.
# Explicit bounds keep the manual audit suitable for a small Render instance.
MEDIA_LIMIT=1500
MAX_IMAGE_BYTES=20_000_000
MEDIA_MINIMUM={"site":(1080,650),"module":(750,330)}

def inspect_capture(content):
    import hashlib
    from io import BytesIO
    from PIL import Image
    if len(content)>MAX_IMAGE_BYTES:
        return {"status":"not_inspected_size"}
    try:
        with Image.open(BytesIO(content)) as image:
            width,height=image.size
            fmt=image.format
            if fmt not in ("WEBP","JPEG","PNG"):
                return {"status":"invalid"}
            image.verify()
        return {"status":"present","width":width,"height":height,
                "bytes":len(content),"format":fmt,"sha256":hashlib.sha256(content).hexdigest()}
    except (OSError,ValueError,SyntaxError,Image.DecompressionBombError):
        return {"status":"invalid"}

def media_report(catalog,base,load_uploaded):
    import re
    from pathlib import Path
    root=(Path(base)/"screenshots").resolve()
    cache={};items=[];issues=[];hashes=defaultdict(set)
    def inspect(url):
        if not isinstance(url,str) or not url.strip():
            return {"status":"missing_reference"}
        if url in cache:return cache[url]
        if len(cache)>=MEDIA_LIMIT:return {"status":"not_inspected_limit"}
        result={"status":"unsupported_reference"}
        if re.fullmatch(r"/screenshots/[a-zA-Z0-9_./-]{1,200}",url) and ".." not in url:
            try:
                p=(root/url[len("/screenshots/"):]).resolve()
                if not p.is_relative_to(root):
                    result={"status":"unsupported_reference"}
                elif not p.is_file():
                    result={"status":"missing"}
                elif p.stat().st_size>MAX_IMAGE_BYTES:
                    result={"status":"not_inspected_size"}
                else:
                    with p.open("rb") as f:
                        result=inspect_capture(f.read(MAX_IMAGE_BYTES+1))
            except (OSError,RuntimeError,ValueError):
                result={"status":"unreadable"}
        elif re.fullmatch(r"/api/media/[0-9a-f-]{36}",url):
            try:
                raw=load_uploaded(url.rsplit("/",1)[-1])
                result=inspect_capture(raw) if raw is not None else {"status":"missing"}
            except (ValueError,TypeError):
                result={"status":"invalid"}
        cache[url]=result
        return result
    def add(kind,slug,field,url):
        info=inspect(url)
        row={"kind":kind,"id":slug,"field":field,
             "path":url if isinstance(url,str) and url.startswith(("/screenshots/","/api/media/")) else "",
             **{k:v for k,v in info.items() if k!="sha256"}}
        if info["status"]=="present":
            minimum=MEDIA_MINIMUM[kind]
            row["low_pixels"]=info["width"]<minimum[0] or info["height"]<minimum[1]
            if row["low_pixels"]:
                issues.append({"kind":kind,"id":slug,"field":field,"code":"capture_low_pixels"})
            hashes[info["sha256"]].add(url)
        elif not info["status"].startswith("not_inspected"):
            issues.append({"kind":kind,"id":slug,"field":field,"code":"capture_"+info["status"]})
        items.append(row)
    for kind,collection in (("site","sites"),("module","modules")):
        for slug,item in sorted(catalog.get(collection,{}).items()):
            if not isinstance(item,dict):continue
            add(kind,slug,"screenshot_url",item.get("screenshot_url"))
            if kind=="site" and isinstance(item.get("gallery"),list):
                for index,shot in enumerate(item["gallery"]):
                    if isinstance(shot,dict):add(kind,slug,"gallery."+str(index),shot.get("url"))
    duplicates=sorted(sorted(paths) for paths in hashes.values() if len(paths)>1)
    counts=dict(Counter(row["status"] for row in items))
    low=sum(bool(row.get("low_pixels")) for row in items)
    return {"total_references":len(items),"unique_paths_inspected_or_attempted":len(cache),
            "status_counts":counts,"low_pixels":low,"minimum_pixels":MEDIA_MINIMUM,
            "byte_identical_path_group_count":len(duplicates),"byte_identical_path_groups":duplicates[:200],
            "items":items[:500],"items_truncated":len(items)>500,
            "issue_count":len(issues),"issue_counts":dict(Counter(x["code"] for x in issues)),
            "issues":issues[:500],"issues_truncated":len(issues)>500,
            "note":"仅检查已发布网站及模块截图和网站图集；尺寸阈值沿用 V79，低像素不是模糊判定。SHA-256 相同表示文件字节一致，不代表需要删除。未检查项不计为损坏。不联网、不修改图片。"}

def evidence_report(catalog,today=None):
    """Field-level published evidence observations; no network validation."""
    today=today or datetime.now(timezone.utc).date()
    counts=Counter();types=Counter();rows=[];resources=Counter()
    for kind,collection in d.COLLECTIONS.items():
        for slug,item in sorted(catalog.get(collection,{}).items()):
            if not isinstance(item,dict):continue
            resources["total"]+=1
            meta=item.get(d.META)
            entries=meta.get("evidence",[]) if isinstance(meta,dict) else []
            if not isinstance(entries,list):
                resources["invalid_evidence_list"]+=1
                continue
            if not entries:
                resources["no_evidence"]+=1
                continue
            resources["with_evidence"]+=1
            seen=set()
            for index,e in enumerate(entries):
                field=e.get("field") if isinstance(e,dict) else None
                typ=e.get("type") if isinstance(e,dict) else None
                url=e.get("url") if isinstance(e,dict) else None
                observed=e.get("observed_on") if isinstance(e,dict) else None
                valid=(isinstance(e,dict) and set(e)=={"field","type","url","observed_on"}
                       and isinstance(field,str) and field not in (d.META,"id","translations")
                       and d.present(item.get(field)) and isinstance(typ,str) and typ in d.EVIDENCE
                       and d.source_url(url) and d.valid_date(observed))
                if not valid:status="invalid"
                else:
                    key=(field,typ,url,observed)
                    when=date.fromisoformat(observed)
                    if key in seen:status="duplicate"
                    elif when>today:status="future"
                    elif (today-when).days>365:status="review_due"
                    else:status="within_365_days"
                    seen.add(key)
                counts[status]+=1
                if isinstance(typ,str) and typ in d.EVIDENCE:types[typ]+=1
                if status!="within_365_days":
                    rows.append({"kind":kind,"id":slug,"field":field if isinstance(field,str) else "",
                                 "type":typ if isinstance(typ,str) and typ in d.EVIDENCE else "",
                                 "observed_on":observed if d.valid_date(observed) else "",
                                 "status":status,"index":index})
    return {"resources":dict(resources),"status_counts":dict(counts),"type_counts":dict(types),
            "total_evidence":sum(counts.values()),"review_count":len(rows),"review_items":rows[:500],
            "review_items_truncated":len(rows)>500,
            "note":"逐条统计已发布字段证据；新证据不会覆盖其他旧证据。365 天是人工复查阈值，不代表失效；来源真实性和授权须人工核实。未登记证据不代表错误。"}

# V140.9–10: compare approved snapshots, never drafts or archived knowledge.
# Bounded comparison, no AI calls; a reviewer decides the relationship.
KNOWLEDGE_SCAN_LIMIT=250
KNOWLEDGE_CANDIDATE_LIMIT=200
REVIEW_DECISIONS=("distinct","duplicate","conflict","needs_revision")
PAIR_REVIEW_SCHEMA="""CREATE TABLE IF NOT EXISTS atlas_knowledge_pair_reviews (
    left_slug TEXT NOT NULL, right_slug TEXT NOT NULL, fingerprint TEXT NOT NULL,
    decision TEXT NOT NULL, reason TEXT NOT NULL, reviewer_id TEXT NOT NULL,
    reviewed_at TEXT NOT NULL, PRIMARY KEY(left_slug,right_slug,fingerprint)
)"""

def knowledge_snapshot(row):
    import hashlib
    from app import knowledge_entries as k
    if row["status"]=="archived" or not row["approved_json"]:return None
    p=cms.parse_json(row["approved_json"])
    if not isinstance(p,dict) or not isinstance(p.get("title"),str) or not p["title"].strip():return None
    refs=set()
    for ref in p.get("references",[]) if isinstance(p.get("references"),list) else []:
        if isinstance(ref,dict) and isinstance(ref.get("kind"),str) and isinstance(ref.get("id"),str):
            refs.add((ref["kind"],ref["id"]))
    return {"slug":row["slug"],"payload":p,"refs":refs,
            "hash":hashlib.sha256(k.encode(p).encode("utf-8")).hexdigest(),
            "title":k.similarity_grams(p.get("title")),
            "guidance":k.similarity_grams(p.get("guidance"))}

def knowledge_pair(left,right):
    import hashlib
    from app import knowledge_entries as k
    if not left or not right or left["slug"]==right["slug"]:return None
    if left["slug"]>right["slug"]:left,right=right,left
    a,b=left["payload"],right["payload"]
    title=k.gram_similarity(left["title"],right["title"])
    guidance=k.gram_similarity(left["guidance"],right["guidance"])
    exact_title=d.normalized(a.get("title"))==d.normalized(b.get("title"))
    exact_guidance=bool(d.normalized(a.get("guidance"))) and d.normalized(a.get("guidance"))==d.normalized(b.get("guidance"))
    shared=sorted(left["refs"]&right["refs"])
    same_domain=bool(a.get("domain")) and a.get("domain")==b.get("domain")
    if not (exact_title or exact_guidance or title>=.55 or guidance>=.5 or (shared and same_domain)):
        return None
    if exact_guidance:kind="exact_guidance"
    elif exact_title or title>=.55:kind="related_title"
    elif guidance>=.5:kind="similar_guidance"
    else:kind="shared_context"
    def context(snapshot):
        p=snapshot["payload"]
        return {"slug":snapshot["slug"],**{key:p.get(key,"") for key in ("title","domain","type","source_locale","guidance","applicability","limitations","implementation","checks","references","evidence")}}
    return {"left":context(left),"right":context(right),"kind":kind,
            "title_similarity":round(title,3),"guidance_similarity":round(guidance,3),
            "shared_references":[{"kind":k,"id":v} for k,v in shared],
            "fingerprint":hashlib.sha256((left["hash"]+":"+right["hash"]).encode("ascii")).hexdigest()}

def knowledge_candidates(rows,reviews=()):
    snapshots=[x for row in rows if (x:=knowledge_snapshot(row)) is not None]
    total=len(snapshots)
    snapshots=sorted(snapshots,key=lambda x:x["slug"])[:KNOWLEDGE_SCAN_LIMIT]
    reviewed={(r["left_slug"],r["right_slug"],r["fingerprint"]):dict(r) for r in reviews}
    candidates=[];counts=Counter();decisions=Counter()
    for i,left in enumerate(snapshots):
        for right in snapshots[i+1:]:
            pair=knowledge_pair(left,right)
            if not pair:continue
            counts[pair["kind"]]+=1
            key=(pair["left"]["slug"],pair["right"]["slug"],pair["fingerprint"])
            previous=reviewed.get(key)
            pair["review"]={k:previous[k] for k in ("decision","reason","reviewed_at")} if previous else None
            decisions[previous["decision"] if previous else "pending"]+=1
            # Keep only identifiers and scores in the list; full approved
            # comparison is fetched on demand to avoid huge audit responses.
            for side in ("left","right"):
                pair[side]={k:pair[side][k] for k in ("slug","title","domain","source_locale")}
            candidates.append(pair)
    candidates.sort(key=lambda p:(p["review"] is not None,p["kind"]!="exact_guidance",-max(p["title_similarity"],p["guidance_similarity"]),p["left"]["slug"],p["right"]["slug"]))
    return {"eligible_snapshots":total,"scanned_snapshots":len(snapshots),"scan_truncated":total>len(snapshots),
            "candidate_count":len(candidates),"candidate_counts":dict(counts),"review_counts":dict(decisions),
            "items":candidates[:KNOWLEDGE_CANDIDATE_LIMIT],"items_truncated":len(candidates)>KNOWLEDGE_CANDIDATE_LIMIT,
            "note":"仅已审核快照；标题/正文字符相似度及同领域共享资源是候选线索，不是语义等价或冲突判定。跨语言同义可能遗漏。人工判断绑定内容指纹，内容改变后需重新复查；不自动合并、归档或发布。"}

def pair_from_db(db,left,right):
    if not isinstance(left,str) or not isinstance(right,str) or not cms.SLUG.fullmatch(left) or not cms.SLUG.fullmatch(right) or left>=right:
        user_auth.error(422,"知识对 ID 无效")
    rows=[db.one("SELECT slug,status,approved_json FROM atlas_design_knowledge WHERE slug=?",(slug,)) for slug in (left,right)]
    if not all(rows):user_auth.error(404,"知识不存在")
    pair=knowledge_pair(*(knowledge_snapshot(row) for row in rows))
    if not pair:user_auth.error(409,"当前已审核快照不再构成候选，请刷新")
    return pair

def pair_detail(left,right):
    cms.ensure_cms()
    with user_auth.db() as db:
        db.execute(PAIR_REVIEW_SCHEMA)
        pair=pair_from_db(db,left,right)
        row=db.one("SELECT decision,reason,reviewed_at FROM atlas_knowledge_pair_reviews WHERE left_slug=? AND right_slug=? AND fingerprint=?",(left,right,pair["fingerprint"]))
        pair["review"]=dict(row) if row else None
    return pair

def record_pair_review(left,right,fingerprint,decision,reason,reviewer_id):
    if decision not in REVIEW_DECISIONS or not isinstance(reason,str) or not 4<=len(reason.strip())<=1000:
        user_auth.error(422,"请选择复查结论并填写 4–1000 字依据")
    cms.ensure_cms()
    with user_auth.db() as db:
        db.execute(PAIR_REVIEW_SCHEMA)
        pair=pair_from_db(db,left,right)
        if fingerprint!=pair["fingerprint"]:user_auth.error(409,"知识版本已更新，请重新比较")
        # First explicit review of this exact approved pair wins; later
        # content versions have a different fingerprint and a fresh review.
        result=db.execute("""INSERT INTO atlas_knowledge_pair_reviews(left_slug,right_slug,fingerprint,decision,reason,reviewer_id,reviewed_at)
            VALUES(?,?,?,?,?,?,?) ON CONFLICT(left_slug,right_slug,fingerprint) DO NOTHING""",
            (left,right,fingerprint,decision,reason.strip(),reviewer_id,cms.utc_now()))
        if result.rowcount!=1:user_auth.error(409,"此版本的复查结论已记录，请刷新")
    return {"ok":True,"decision":decision}

# V143: editorial intake priorities, derived from current catalog and pending drafts.
# No new content status or arbitrary quality score.
def editorial_backlog(catalog,content_rows,dossiers):
    sites={i:v for i,v in catalog.get("sites",{}).items() if isinstance(v,dict)}
    modules={i:v for i,v in catalog.get("modules",{}).items() if isinstance(v,dict)}
    patterns={i:v for i,v in catalog.get("patterns",{}).items() if isinstance(v,dict)}
    published_by_site=defaultdict(list);pending_by_site=defaultdict(list)
    linked_modules=set();categories=defaultdict(Counter);industries=defaultdict(Counter)
    for slug,m in modules.items():
        site=m.get("site_id")
        if not isinstance(site,str) or site not in sites:continue
        published_by_site[site].append(slug)
        category=m.get("category")
        if isinstance(category,str) and category.strip():
            sector=sites[site].get("sector")
            if not isinstance(sector,str) or not sector.strip():sector="(未记录)"
            categories[sector][category]+=1
    for row in content_rows:
        if row["kind"]!="module" or row["status"] not in ("draft","review"):continue
        try:payload=cms.parse_json(row["draft_json"])
        except (ValueError,TypeError):continue
        if not isinstance(payload,dict):continue
        site=payload.get("site_id")
        if not isinstance(site,str) or site not in sites:continue
        pending_by_site[site].append({"id":row["slug"],"status":row["status"]})
    for p in patterns.values():
        refs=p.get("modules")
        if isinstance(refs,list):
            linked_modules.update(x for x in refs if isinstance(x,str) and x in modules)
    site_gaps=[];pattern_gaps=[];research_gaps=[]
    for slug,item in sorted(sites.items()):
        sector=item.get("sector")
        if not isinstance(sector,str) or not sector.strip():sector="(未记录)"
        counts=industries[sector];counts["sites"]+=1
        published=published_by_site[slug];pending=sorted(pending_by_site[slug],key=lambda x:x["id"])
        counts["modules"]+=len(published)
        if not published:
            counts["without_modules"]+=1
            counts["pending_module_work"]+=int(bool(pending))
            site_gaps.append({"id":slug,"title":item.get("name") or slug,"industry":sector,
                              "pending":pending[:10],"pending_count":len(pending)})
        research=any(isinstance(item.get(f),str) and item[f].strip() for f in d.research_keys("site"))
        legacy=isinstance(dossiers,dict) and isinstance(dossiers.get(slug),dict) and bool(dossiers[slug])
        if not research and not legacy:
            counts["without_research_record"]+=1
            research_gaps.append({"id":slug,"title":item.get("name") or slug,"industry":sector})
    for slug,item in sorted(patterns.items()):
        refs=item.get("modules")
        if not isinstance(refs,list) or not any(isinstance(x,str) and x in modules for x in refs):
            pattern_gaps.append({"id":slug,"title":item.get("title") or slug,"family":item.get("family") or ""})
    site_gaps.sort(key=lambda x:(bool(x["pending_count"]),x["industry"],x["id"]))
    industry_rows=[{"industry":sector,**{key:counts[key] for key in ("sites","modules","without_modules","pending_module_work","without_research_record")},
                    "module_categories":dict(sorted(categories[sector].items()))} for sector,counts in sorted(industries.items())]
    return {"industries":industry_rows,"site_without_modules":len(site_gaps),
            "site_without_modules_pending":sum(bool(x["pending_count"]) for x in site_gaps),
            "pattern_without_valid_module":len(pattern_gaps),"modules_without_pattern":len(set(modules)-linked_modules),
            "site_without_research_record":len(research_gaps),
            "site_queue":site_gaps[:100],"pattern_queue":pattern_gaps[:100],"research_queue":research_gaps[:100],
            "queue_limit":100,
            "note":"优先补充已有案例，而非盲目增加数量。待审核/草稿模块不会计入公开覆盖，但会提示避免重复创建；已有旧研究档案不列为无研究记录。未关联模式或无研究记录仅是编辑机会，不代表质量缺陷。"}


def current_report():
    cms.ensure_cms()
    catalog=cms.seo_routes.catalog()
    dossiers=cms.seo_routes.read_json(cms.seo_routes.STATIC/"assets"/"research.json",{})
    with user_auth.db() as db:
        rows=db.all("SELECT slug,status,approved_json FROM atlas_design_knowledge ORDER BY slug")
        content_rows=db.all("SELECT kind,slug,status,draft_json FROM atlas_cms_entries WHERE kind='module' AND status IN ('draft','review')")
        db.execute(PAIR_REVIEW_SCHEMA)
        reviews=db.all("SELECT left_slug,right_slug,fingerprint,decision,reason,reviewed_at FROM atlas_knowledge_pair_reviews")
    result=report(catalog,rows,dossiers)
    import base64
    def load_uploaded(media_id):
        row=db.one("SELECT content_b64 FROM atlas_cms_media WHERE id=?",(media_id,))
        return base64.b64decode(row["content_b64"],validate=True) if row else None
    with user_auth.db() as db:
        media=media_report(catalog,cms.seo_routes.BASE,load_uploaded)
    result["media"]=media
    result["evidence"]=evidence_report(catalog)
    result["knowledge_candidates"]=knowledge_candidates(rows,reviews)
    result["editorial_backlog"]=editorial_backlog(catalog,content_rows,dossiers)
    result["module_category_dictionary"]=d.module_category_dictionary(catalog.get("modules",{}))
    result["version"]="143.6"
    result["additional_issue_count"]+=media["issue_count"]
    combined=Counter(result["additional_issue_counts"])
    combined.update(media["issue_counts"])
    result["additional_issue_counts"]=dict(combined)
    result["additional_issues_truncated"]=result["additional_issues_truncated"] or media["issues_truncated"] or len(result["additional_issues"])+len(media["issues"])>500
    result["additional_issues"]=(result["additional_issues"]+media["issues"])[:500]
    return result
