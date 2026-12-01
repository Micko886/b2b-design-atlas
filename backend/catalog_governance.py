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

def current_report():
    cms.ensure_cms()
    catalog=cms.seo_routes.catalog()
    dossiers=cms.seo_routes.read_json(cms.seo_routes.STATIC/"assets"/"research.json",{})
    with user_auth.db() as db:
        rows=db.all("SELECT slug,status,approved_json FROM atlas_design_knowledge ORDER BY slug")
    return report(catalog,rows,dossiers)
