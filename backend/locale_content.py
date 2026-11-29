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
def equivalent_sections(original,translated):
    if not isinstance(original,list) or not isinstance(translated,list) or len(original)!=len(translated):return False
    for old,new in zip(original,translated):
        if not isinstance(old,dict) or not isinstance(new,dict) or not new.get("title"):return False
        if isinstance(old.get("blocks"),list):
            a,b=old["blocks"],new.get("blocks")
            if not isinstance(b,list) or len(a)!=len(b):return False
            for x,y in zip(a,b):
                if not isinstance(x,dict) or not isinstance(y,dict) or x.get("type")!=y.get("type"):return False
                if x.get("type")=="link" and x.get("url")!=y.get("url"):return False
                if x.get("type")=="image" and x.get("src")!=y.get("src"):return False
                for key in ("text","items","rows","alt","caption"):
                    if x.get(key) and not y.get(key):return False
                for key in ("items","rows"):
                    if isinstance(x.get(key),list) and (not isinstance(y.get(key),list) or len(x[key])!=len(y[key])):return False
                if x.get("type")=="table" and any(len(a)!=len(b) for a,b in zip(x.get("rows",[]),y.get("rows",[]))):return False
        else:
            for key in ("paragraphs","bullets","callout","image","image_caption"):
                if old.get(key) and not new.get(key):return False
            for key in ("paragraphs","bullets"):
                if isinstance(old.get(key),list) and (not isinstance(new.get(key),list) or len(old[key])!=len(new[key])):return False
            if old.get("image")!=new.get("image"):return False
    return True
def complete(kind,item,lang):
    if lang==source_locale(kind,item):return True
    data=item.get("translations",{})
    alt=data.get(lang,{}) if isinstance(data,dict) else {}
    if not isinstance(alt,dict):return False
    need=set(REQUIRED[kind])|{k for k in FIELDS[kind] if item.get(k)}
    return all(alt.get(k) and isinstance(alt[k],list if k in ("sections","tags","takeaways","design_strengths") else str) for k in need) and (kind!="article" or equivalent_sections(item.get("sections"),alt.get("sections")))
def project(kind,item,lang):
    source=source_locale(kind,item)
    result={**item,"_directory_sort":item.get("name") if kind=="site" else item.get("title"),"_content_locale":source,"_translation_complete":complete(kind,item,lang),"_paired":complete(kind,item,"en") and complete(kind,item,"zh")}
    if lang==source or not result["_translation_complete"]:return result
    alt=item["translations"][lang]
    for key in FIELDS[kind]+SEO:
        if key in alt:result[key]=alt[key]
        elif key in SEO:result.pop(key,None)
    result["_content_locale"]=lang
    return result
def project_catalog(catalog,lang):
    return {key:{slug:project(KIND[key],item,lang) for slug,item in rows.items()} if key in KIND else rows for key,rows in catalog.items()}
