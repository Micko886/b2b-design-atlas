"""V97 staged locale routing. Legacy editorial text remains in its original language.
Only complete translated detail pairs receive independent locale indexing.
"""
import json,re,html
from fastapi.responses import HTMLResponse
from app import seo_routes, locale_content

ROUTES={"websites","sections","patterns","insights","account","collections","discover","board","login","register","forgot-password","reset-password","compare","topics","directory","methodology"}
EN_PAGES={
 "":("B2B Atlas · B2B Website Design Inspiration","Discover real B2B website design inspiration across industry and technology, with website examples, interface sections, visual styles and reusable UX patterns."),
 "websites":("B2B Website Design Examples","Browse real B2B website examples by industry, visual style and layout. Study industrial product presentation and conversion journeys."),
 "sections":("Website Section Design Inspiration","Explore real B2B website sections, from hero and product presentations to case studies and trust signals. Study layout and information hierarchy."),
 "patterns":("B2B UX Design Patterns","Study reusable UX patterns from industrial and technology websites, including product navigation, quotation paths, technical evidence and visual storytelling."),
 "insights":("B2B Website Design Research","Read original B2B website design analysis based on real cases, covering industrial product pages, information architecture, visual systems and RFQ journeys.")
}
EN_KEYWORDS={
    "":"B2B website design inspiration, B2B design inspiration, enterprise website inspiration",
    "websites":"B2B website design examples, B2B website examples, B2B website gallery",
    "sections":"website section design inspiration, B2B interface sections, product presentation sections, trust signals",
    "patterns":"B2B UX design patterns, product navigation, quotation paths, technical evidence",
    "insights":"B2B website design research, industrial product pages, information architecture, RFQ journeys",
}
SHELL={
  "跳转到主要内容": "Skip to main content",
  "首页": "Home",
  "研究板": "Research board",
  "我的收藏": "Saved references",
  "个人中心": "Account",
  "个人中心 / 登录": "Account / Sign in",
  "资讯文章": "Insights",
  "正在加载设计资源…": "Loading design references…",
  "更聪明地发现、理解与收藏优秀的 B2B 设计。": "Discover, understand and save exceptional B2B design.",
  "专注工业、科技和企业产品的视觉研究。": "Visual research for industry, technology and enterprise products.",
  "Websites 网站": "Websites",
  "Sections 页面模块": "Sections",
  "Patterns 设计模式": "Patterns",
  "Insights 资讯与研究": "Insights",
  "行业研究专题": "Industry research",
  "全部公开资源索引": "Public resource directory",
  "研究方法与引用说明": "Research methodology & sources",
  "研究文章 RSS": "Research RSS",
  "网站研究档案": "Website studies",
  "真实页面参考": "Real interface references",
  "可复用设计方法": "Reusable design methods",
  "设计研究文章": "Design research articles",
  "研究工作台": "Research board",
  "探索更多案例": "Explore more references",
  "独立设计研究 · 基于真实网站截图": "Independent design research · Real website captures",
  "发现值得研究的": "Discover design",
  "B2B 数字设计。": "worth studying.",
  "汇集工业、科技与企业产品的优秀网站、页面模块和设计方法。发现灵感，更深入地理解设计背后的逻辑。": "Explore exceptional B2B websites, interface sections and design methods across industry and technology. Find inspiration and understand the reasoning behind it."
}
def split_path(full_path):
    path="/"+full_path.strip("/") if full_path.strip("/") else "/"
    if path=="/zh" or path.startswith("/zh/"):
        return "zh",path[3:] or "/"
    return "en",path
def known(path):
    return path=="/" or path.strip("/").split("/")[0] in ROUTES
def localized_path(path,lang):
    if not known(path):return path
    return ("/zh"+path) if lang=="zh" else path
CORE_COLLECTIONS={"websites":"sites","sections":"modules","patterns":"patterns","insights":"articles"}
def collection_pair(path,collection):
    if not collection:return False
    groups=list(CORE_COLLECTIONS.values()) if path=="/" else [CORE_COLLECTIONS[path.strip("/")]] if path.strip("/") in CORE_COLLECTIONS else []
    return bool(groups and all(collection.get(group) and all(item.get("_paired") if "_paired" in item else all(locale_content.complete(locale_content.KIND[group],item,lang) for lang in ("en","zh")) for item in collection[group].values()) for group in groups))

def standalone_pair(path,collection):
    if path=="/methodology":return True
    parts=path.strip("/").split("/")
    if parts[0]=="directory":
        from app import seo_directory
        record=seo_directory.record(parts,collection)
        if not record:return False
        if record.get("aggregate"):return True  # aggregate_rows already requires complete bilingual pairs
        return collection_pair("/" if len(parts)==1 else "/"+parts[1],collection)
    if parts[0]=="topics":
        from app import seo_topics
        if not seo_topics.record(parts,collection):return False
        # Only linked published studies contribute to the topic's language pair.
        topics=seo_topics.live_topics(collection) if len(parts)==1 else [(parts[1],seo_topics.TOPICS[parts[1]])]
        def paired(kind,item):
            return item.get("_paired") if "_paired" in item else all(locale_content.complete(kind,item,lang) for lang in ("en","zh"))
        for slug,info in topics:
            article=seo_topics.study(collection,slug)
            if not article or not paired("article",article):return False
            for link in seo_topics._links(collection,article):
                route,ident=link["path"].strip("/").split("/")
                group=CORE_COLLECTIONS[route]
                if not paired(locale_content.KIND[group],collection[group][ident]):return False
        return bool(topics)
    return False

def localized_document(full_path):
    lang,path=split_path(full_path)
    # Never remap private admin/API paths into the SPA.
    if lang=="zh" and not known(path):
        path="/__unknown_locale_route__"
    parts=path.strip("/").split("/")
    kind={"websites":"sites","sections":"modules","patterns":"patterns","insights":"articles"}.get(parts[0])
    projected=locale_content.project_catalog(seo_routes.catalog(),lang) if kind or path=="/" or parts[0] in ("directory","topics") else None
    item=projected.get(kind,{}).get(parts[1]) if projected is not None and kind and len(parts)==2 else None
    response=seo_routes.seo_document(path,projected,lang)
    body=response.body.decode("utf-8")
    indexed=response.headers.get("X-Robots-Tag")!="noindex" and response.status_code==200
    paired=bool(indexed and ((item and item.get("_paired")) or (not item and (collection_pair(path,projected) or standalone_pair(path,projected)))))
    body=re.sub(r'<html lang="[^"]*"', '<html lang="'+("zh-CN" if lang=="zh" else "en")+'"',body,count=1)
    for lang_id in ("en","zh"):
        target=localized_path(path,lang_id) if known(path) else ("/zh/" if lang_id=="zh" else "/")
        body=re.sub(r'href="[^"]*" data-language="'+lang_id+'"', 'href="'+html.escape(target,quote=True)+'" data-language="'+lang_id+'"'+(' aria-current="true"' if lang==lang_id else ''),body,count=1)
    if lang=="en":
        # Only translate static shell strings, not editorial content or account data.
        for old,new in SHELL.items():
            body=body.replace(">"+old+"<",">"+html.escape(new)+"<")
            body=body.replace('title="'+old+'"','title="'+html.escape(new,quote=True)+'"')
            body=body.replace('aria-label="'+old+'"','aria-label="'+html.escape(new,quote=True)+'"')
        for route,(english_title,_) in EN_PAGES.items():
            if not route:continue
            old=seo_routes.PUBLIC[route][0]
            body=body.replace(">"+html.escape(old)+"<",">"+html.escape(english_title)+"<")
        for old,new in (("设计研究目录","Design research directory"),("面包屑","Breadcrumb"),("查看完整公开资源目录","View the full public resource directory"),("网站案例","Website studies"),("页面模块","Interface sections"),("设计模式","Design patterns"),("研究文章","Research articles")):
            body=body.replace(">"+old+"<",">"+new+"<").replace('aria-label="'+old+'"','aria-label="'+new+'"')
        key=path.strip("/")
        if indexed and key in EN_PAGES:
            title,desc=EN_PAGES[key]
            overrides=seo_routes.read_page_seo().get(key or "home",{})
            for field in ("seo_title","seo_description"):
                value=overrides.get(field)
                if isinstance(value,str) and value and not re.search(r"[\u3400-\u9fff]",value):
                    if field=="seo_title":title=value
                    else:desc=value
            full=title if title.startswith("B2B Atlas") else title+" · B2B Atlas"
            body=re.sub(r"<title>.*?</title>",lambda _: "<title>"+html.escape(full)+"</title>",body,count=1,flags=re.S)
            for attr,value in (('name="description"',desc),('property="og:title"',full),('property="og:description"',desc),('name="twitter:title"',full),('name="twitter:description"',desc),('property="og:locale"',"en_US")):
                body=re.sub(r'(<meta '+attr+r' content=")[^"]*(")',lambda m:m[1]+html.escape(value,quote=True)+m[2],body,count=1)
            body=re.sub(r'(<div class="shell listing seo-prerender"><h1>).*?(</h1>)',lambda m:m[1]+html.escape(title)+m[2],body,count=1,flags=re.S)
            body=re.sub(r'(<div class="shell listing seo-prerender"><h1>.*?</h1><p>).*?(</p>)',lambda m:m[1]+html.escape(desc)+m[2],body,count=1,flags=re.S)
            schema={"@context":"https://schema.org","@type":"WebSite" if not key else "CollectionPage","name":"B2B Atlas" if not key else title,"url":seo_routes.ORIGIN+path,"description":desc,"inLanguage":"en"}
            keywords=overrides.get("seo_keywords",EN_KEYWORDS.get(key,""))
            if isinstance(keywords,str) and re.search(r"[\u3400-\u9fff]",keywords):keywords=EN_KEYWORDS.get(key,"")
            if isinstance(keywords,str) and keywords:schema["keywords"]=keywords
            body=re.sub(r'(<script id="atlas-seo-schema" type="application/ld\+json">).*?(</script>)',lambda m:m[1]+json.dumps(schema,ensure_ascii=False).replace("<","\\u003c")+m[2],body,count=1,flags=re.S)
        elif indexed and item and item["_content_locale"]=="en":
            # Translated detail metadata must match the projected record, not the legacy suffix.
            original=seo_routes.seo_record(path,projected)
            title=original["title"]
            for old,new in ((" · 网站设计研究"," · Website design study"),(" · 页面模块研究"," · Interface section study"),(" · 设计模式"," · Design pattern")):
                title=title.replace(old,new)
            full=title if title.startswith("B2B Atlas") else title+" · B2B Atlas"
            body=re.sub(r"<title>.*?</title>",lambda _: "<title>"+html.escape(full)+"</title>",body,count=1,flags=re.S)
            for attr,value in (('property="og:title"',full),('name="twitter:title"',full),('property="og:locale"',"en_US")):
                body=re.sub(r'(<meta '+attr+r' content=")[^"]*(")',lambda m:m[1]+html.escape(value,quote=True)+m[2],body,count=1)
            def schema_en(match):
                try:
                    node=json.loads(match[2])
                    def translate(value):
                        if isinstance(value,list):return [translate(x) for x in value]
                        if not isinstance(value,dict):return value
                        return {k:("en" if k=="inLanguage" else title if k in ("headline","name") and v==original["title"] else translate(v)) for k,v in value.items()}
                    return match[1]+json.dumps(translate(node),ensure_ascii=False).replace("<","\\u003c")+match[3]
                except (ValueError,TypeError):return match[0]
            body=re.sub(r'(<script id="atlas-seo-schema" type="application/ld\+json">)(.*?)(</script>)',schema_en,body,count=1,flags=re.S)
            labels={"研究概述":"Research overview","业务聚焦":"Business focus","商业模式":"Business model","视觉风格":"Visual style","设计启示":"Design takeaway","设计优势":"Design strengths","行业":"Industry","模块分类":"Section category","设计要点":"Design lesson","模块说明":"Section overview","设计类型":"Pattern family","设计问题":"Design problem","核心原则":"Core principle","适用场景":"When to use","比较视角":"Comparison","参考页面模块":"Reference sections","核心观点":"Key takeaways","相关研究与参考资料":"Related research","参考资料与原始来源":"References and original sources","引用此资料的研究文章":"Research citing this reference","此网站的页面模块":"Sections from this website","运用此模块的设计模式":"Patterns using this section"}
            for old,new in labels.items():body=body.replace(">"+old+"<",">"+new+"<")
            for old,new in (("作者：","Author: "),("发布：","Published: "),("更新：","Updated: "),("原始网站：","Original website: "),("关联案例：","Related case: "),("参考链接：","Reference: ")):
                body=body.replace("<p>"+old,"<p>"+new)
            body=body.replace("独立编辑研究；设计建议和第三方技术事实应分别核验。","Independent editorial research; verify design recommendations and third-party technical facts separately. ")
            body=body.replace(">研究方法与引用说明<",">Research methodology and citations<")
        elif indexed and parts[0] not in ("directory","topics","methodology"):
            body=body.replace('<main id="app" tabindex="-1">','<main id="app" tabindex="-1"><p class="locale-original-notice">Editorial content may be shown in its original language while translations are being prepared.</p>',1)
    else:
        # Prefix genuine public/private app navigation only; assets, admin and external links stay untouched.
        def rebase(m):
            value=m[2]
            if value.startswith("//"):return m[0]
            base=re.split(r"[?#]",value,maxsplit=1)[0]
            return m[1]+'="/zh'+value+'"' if known(base) else m[0]
        # Keep language switch links explicit; rebase before restoring the switch.
        body=re.sub(r'(href|data-link)="(/[^"]*)"',rebase,body)
        for lang_id in ("en","zh"):
            target=localized_path(path,lang_id) if known(path) else ("/zh/" if lang_id=="zh" else "/")
            body=re.sub(r'href="[^"]*" data-language="'+lang_id+'"', 'href="'+html.escape(target,quote=True)+'" data-language="'+lang_id+'"',body,count=1)
        if paired:
            canonical=seo_routes.ORIGIN+"/zh"+path
            body=re.sub(r'(<link rel="canonical" href=")[^"]*(")',lambda m:m[1]+html.escape(canonical,quote=True)+m[2],body,count=1)
            body=re.sub(r'(<meta property="og:url" content=")[^"]*(")',lambda m:m[1]+html.escape(canonical,quote=True)+m[2],body,count=1)
            def schema_zh(match):
                node=json.loads(match[2])
                def localized(value):
                    if isinstance(value,list):return [localized(x) for x in value]
                    if not isinstance(value,dict):return value
                    out={}
                    for key,val in value.items():
                        if key in ("url","item","mainEntityOfPage") and isinstance(val,str) and val.startswith(seo_routes.ORIGIN+"/"):
                            suffix=val[len(seo_routes.ORIGIN):]
                            if known(suffix):val=seo_routes.ORIGIN+"/zh"+suffix
                        out[key]=localized(val)
                    return out
                return match[1]+json.dumps(localized(node),ensure_ascii=False).replace("<","\\u003c")+match[3]
            body=re.sub(r'(<script id="atlas-seo-schema" type="application/ld\+json">)(.*?)(</script>)',schema_zh,body,count=1,flags=re.S)
        else:
            body=body.replace('name="robots" content="index, follow"','name="robots" content="noindex, follow"')
            body=re.sub(r'<script id="atlas-seo-schema" type="application/ld\+json">.*?</script>',"",body,flags=re.S)
    feed_path="/feed-"+lang+".xml"
    body=body.replace('href="/feed.xml"','href="'+feed_path+'"')
    body=body.replace('title="B2B Atlas 研究文章"','title="'+("B2B Atlas research articles" if lang=="en" else "B2B Atlas 研究文章")+'"')
    if paired:
        alternates="".join('<link rel="alternate" hreflang="'+code+'" href="'+html.escape(seo_routes.ORIGIN+prefix+path,quote=True)+'">' for code,prefix in (("en",""),("zh-CN","/zh"),("x-default","")))
        body=body.replace("</head>",alternates+"</head>",1)
    headers={"Cache-Control":"no-cache","Content-Language":"zh-CN" if lang=="zh" else "en","X-Robots-Tag":"index, follow" if indexed and (lang=="en" or paired) else "noindex"}
    return HTMLResponse(body,status_code=response.status_code,headers=headers)


def translated_sitemap(collection):
    """Independent Chinese sitemap: only published, complete translated detail pairs."""
    nodes=[]
    from app import seo_directory,seo_topics
    standalone=["/methodology"]+[path for path,_ in seo_directory.sitemap_entries(collection)]+[path for path,_ in seo_topics.sitemap_entries(collection)]
    for path in ("/","/websites","/sections","/patterns","/insights",*standalone):
        if not (collection_pair(path,collection) or standalone_pair(path,collection)):continue
        links="".join('<xhtml:link rel="alternate" hreflang="'+code+'" href="'+html.escape(seo_routes.ORIGIN+prefix+path,quote=True)+'"/>' for code,prefix in (("en",""),("zh-CN","/zh"),("x-default","")))
        nodes.append("<url><loc>"+html.escape(seo_routes.ORIGIN+"/zh"+path)+"</loc>"+links+"</url>")
    for group,route in (("sites","websites"),("modules","sections"),("patterns","patterns"),("articles","insights")):
        for slug,item in sorted(collection.get(group,{}).items()):
            if not seo_routes._SLUG.fullmatch(slug):continue
            kind=locale_content.KIND[group]
            if not all(locale_content.complete(kind,item,lang) for lang in ("en","zh")):continue
            path="/"+route+"/"+slug
            lastmod=seo_routes.article_lastmod(item) if group=="articles" else None
            date="<lastmod>"+lastmod+"</lastmod>" if lastmod else ""
            links="".join('<xhtml:link rel="alternate" hreflang="'+code+'" href="'+html.escape(seo_routes.ORIGIN+prefix+path,quote=True)+'"/>' for code,prefix in (("en",""),("zh-CN","/zh"),("x-default","")))
            nodes.append("<url><loc>"+html.escape(seo_routes.ORIGIN+"/zh"+path)+"</loc>"+date+links+"</url>")
    return '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'+"".join(nodes)+"</urlset>"


def localized_llms(collection,lang):
    """Language-specific published research links; never invent a translation."""
    english=lang=="en"
    prefix="" if english else "/zh"
    origin=seo_routes.ORIGIN
    def label(value):
        return re.sub(r"\s+"," ",re.sub(r"[\[\]()<>#*\\\r\n]+"," ",str(value or "")[:240])).strip()
    lines=["# B2B Atlas","","> "+("Independent design research using real B2B websites and interface captures. Editorial observations are not independent verification of supplier performance." if english else "基于真实 B2B 网站和界面截图的独立设计研究。编辑观察不等于供应商性能的独立验证。"),"",
           "## "+("Available localized research" if english else "已发布的双语研究")]
    for group,route,en_title,zh_title in (("sites","websites","Website studies","网站案例"),("modules","sections","Interface sections","页面模块"),("patterns","patterns","Design patterns","设计模式"),("articles","insights","Research articles","研究文章")):
        lines.extend(["","### "+(en_title if english else zh_title)])
        for slug,item in sorted(collection.get(group,{}).items()):
            if not isinstance(slug,str) or not seo_routes._SLUG.fullmatch(slug):continue
            row=locale_content.project(locale_content.KIND[group],item,lang)
            if not row["_translation_complete"] or (not english and not row["_paired"]):continue
            title=label(row.get("title") or row.get("name"))
            if not title:continue
            lines.append("- ["+title+"]("+origin+prefix+"/"+route+"/"+slug+")")
    from app import seo_directory,seo_topics,seo_standalone_locale
    aggregates=seo_directory.aggregate_llms(collection,lang,origin)
    if aggregates:lines.extend(["","## "+("Design inspiration collections" if english else "设计灵感专题集合"),*aggregates])
    topics=[]
    for slug,info in seo_topics.live_topics(collection):
        path="/topics/"+slug
        if not standalone_pair(path,collection):continue
        title=seo_standalone_locale.TOPIC_EN[slug]["title"] if english else info["title"]
        topics.append("- ["+label(title)+"]("+origin+prefix+path+")")
    if topics:lines.extend(["","## "+("Industry research topics" if english else "行业研究专题"),*topics])
    lines.extend(["","## "+("Navigation and feeds" if english else "导航与订阅"),
      "- [English RSS]("+origin+"/feed-en.xml)",
      "- [中文 RSS]("+origin+"/feed-zh.xml)",
      "- [English sitemap]("+origin+"/sitemap.xml)",
      "- [中文 Sitemap]("+origin+"/sitemap-zh.xml)",
      "- ["+("中文 AI 索引" if english else "English AI index")+"]("+origin+("/llms-zh.txt" if english else "/llms-en.txt")+")",""])
    return "\n".join(lines)
