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

def current_report():
    cms.ensure_cms()
    catalog=cms.seo_routes.catalog()
    dossiers=cms.seo_routes.read_json(cms.seo_routes.STATIC/"assets"/"research.json",{})
    with user_auth.db() as db:
        rows=db.all("SELECT slug,status,approved_json FROM atlas_design_knowledge ORDER BY slug")
    result=report(catalog,rows,dossiers)
    import base64
    def load_uploaded(media_id):
        row=db.one("SELECT content_b64 FROM atlas_cms_media WHERE id=?",(media_id,))
        return base64.b64decode(row["content_b64"],validate=True) if row else None
    with user_auth.db() as db:
        media=media_report(catalog,cms.seo_routes.BASE,load_uploaded)
    result["media"]=media
    result["evidence"]=evidence_report(catalog)
    result["version"]="140.8"
    result["additional_issue_count"]+=media["issue_count"]
    combined=Counter(result["additional_issue_counts"])
    combined.update(media["issue_counts"])
    result["additional_issue_counts"]=dict(combined)
    result["additional_issues_truncated"]=result["additional_issues_truncated"] or media["issues_truncated"] or len(result["additional_issues"])+len(media["issues"])>500
    result["additional_issues"]=(result["additional_issues"]+media["issues"])[:500]
    return result
