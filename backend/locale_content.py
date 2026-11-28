"""V100: locale overlays are text-only, immutable projections of published snapshots."""
import re,json
FIELDS={"site":["name","summary","focus","model","takeaway","visual_style","design_strengths","capture_label"],"module":["title","summary","lesson"],"pattern":["title","question","principle","compare","when"],"article":["title","subtitle","author","tags","takeaways","sections"]}
REQUIRED={"site":["name","summary"],"module":["title","lesson"],"pattern":["title","question","principle"],"article":["title","subtitle","author","sections"]}
SEO=["seo_title","seo_description","seo_keywords"]
KIND={"sites":"site","modules":"module","patterns":"pattern","articles":"article"}
def source_locale(kind,item):
    value=item.get("source_locale")
    if value in ("en","zh"):return value
    return "zh" if re.search(r"[\u3400-\u9fff]",json.dumps([item.get(k,"") for k in FIELDS[kind]],ensure_ascii=False)) else "en"
def complete(kind,item,lang):
    if lang==source_locale(kind,item):return True
    data=item.get("translations",{})
    alt=data.get(lang,{}) if isinstance(data,dict) else {}
    if not isinstance(alt,dict):return False
    need=set(REQUIRED[kind])|{k for k in FIELDS[kind] if item.get(k)}
    return all(alt.get(k) and isinstance(alt[k],list if k in ("sections","tags","takeaways","design_strengths") else str) for k in need)
def project(kind,item,lang):
    source=source_locale(kind,item)
    result={**item,"_content_locale":source,"_translation_complete":complete(kind,item,lang)}
    if lang==source or not result["_translation_complete"]:return result
    alt=item["translations"][lang]
    for key in FIELDS[kind]+SEO:
        if key in alt:result[key]=alt[key]
        elif key in SEO:result.pop(key,None)
    result["_content_locale"]=lang
    return result
def project_catalog(catalog,lang):
    return {key:{slug:project(KIND[key],item,lang) for slug,item in rows.items()} if key in KIND else rows for key,rows in catalog.items()}
