"""Route-aware HTTP status and SEO for B2BVisly' SPA.
Only public, published resources receive indexable metadata.
No user data enters HTML, sitemap or social tags.
"""
from __future__ import annotations
import html, json, os, re, mimetypes
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, PlainTextResponse, Response

# V78: slim Linux MIME tables can serve valid WebP as octet-stream.
# Register this before Starlette's FileResponse resolves media types.
mimetypes.add_type("image/webp",".webp",strict=True)

BASE = Path(__file__).resolve().parents[1]
STATIC = BASE / "static"
ORIGIN = os.getenv("ATLAS_PUBLIC_ORIGIN","https://b2b-design-atlas-preview.onrender.com").rstrip("/")
PUBLIC = {
    "":("B2BVisly · B2B 网站设计灵感库","发现真实工业、科技与企业网站设计灵感，浏览网站案例、页面模块、视觉风格和可复用的 UX 设计模式。"),
    "websites":("B2B 网站设计案例","浏览真实 B2B 网站案例，按行业、视觉风格和布局寻找设计参考，研究工业产品展示与转化路径。"),
    "sections":("网页模块设计灵感 · B2B 页面案例","浏览真实 B2B 网站的首屏、产品展示、案例与信任模块，研究网页布局、信息层级和设计细节。"),
    "patterns":("B2B UX 设计模式 · 真实案例研究","从真实工业与科技网站研究可复用的 UX 设计模式，包括产品导航、询价路径、技术证据和视觉叙事。"),
    "insights":("B2B 网站设计研究 · 原创文章","阅读基于真实案例的 B2B 网站设计分析，研究工业产品页面、信息架构、视觉系统、信任证据与询价转化。")
}
# K06 editorial defaults; approved CMS overrides retain precedence.
PUBLIC_KEYWORDS = {
    "home":"B2B网站设计灵感, 企业官网设计灵感, B2B设计参考",
    "websites":"B2B网站设计案例, 企业官网案例, B2B网站案例库",
    "sections":"网页模块设计灵感, B2B页面模块, 产品展示模块, 信任背书",
    "patterns":"B2B UX设计模式, 产品导航, 询价路径, 技术证据",
    "insights":"B2B网站设计研究, 工业产品页面, 信息架构, 询价转化",
}
PRIVATE = {
    "account":("个人中心","管理个人资料、收藏与研究板。"),
    "collections":("我的收藏","你保存的 B2B 设计参考资料。"),
    "discover":("我的收藏","浏览已收藏的设计资源。"),
    "board":("研究工作台","整理设计资料、个人笔记和项目研究。"),
    "login":("登录账户","登录你的 B2BVisly 账户。"),
    "register":("创建账户","创建 B2BVisly 账户并收藏参考资料。"),
    "forgot-password":("找回密码","通过一次性安全链接重置 B2BVisly 账户密码。"),
    "reset-password":("重置密码","设置新的 B2BVisly 登录密码。"),
    "compare":("网站对比","登录后可保存和管理你的网站横向对比研究。")
}
def read_json(path, default):
    try:return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError,ValueError):return default

def _snapshot_if_present(item,folder):
    """Fill legacy missing preview fields using actual, shipped screenshot files.

    Only repository-backed records are touched. Do not fabricate images for
    new CMS entries or overwrite existing approved screenshot choices.
    """
    if not isinstance(item,dict):return item
    current=item.get("screenshot_url")
    if isinstance(current,str) and current.strip():
        return item
    slug=item.get("id")
    if not isinstance(slug,str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,110}",slug):
        return item
    candidate=f"/screenshots/{folder}/{slug}.webp"
    if (BASE/candidate.lstrip("/")).is_file():
        return {**item,"screenshot_url":candidate}
    return item


@lru_cache(maxsize=1)
def base_catalog():
    src=read_json(BASE/"app"/"source_index.json",{})
    modules=read_json(BASE/"app"/"module_catalog.json",[])
    patterns=read_json(STATIC/"assets"/"patterns.json",[])
    articles=read_json(STATIC/"assets"/"articles.json",{})
    return {
        "sites":{x["id"]:_snapshot_if_present(x,"sites") for x in src.get("sites",[]) if x.get("id")},
        "modules":{x["id"]:_snapshot_if_present(x,"modules") for x in modules if x.get("id")} if isinstance(modules,list) else {},
        "patterns":{x["id"]:x for x in patterns if x.get("id")} if isinstance(patterns,list) else {},
        "articles":{x["id"]:x for x in articles.get("articles",[]) if x.get("id")}
    }

def catalog():
    # Keep original source files cached, apply only *published* CMS snapshots.
    # Drafts, submitted reviews and audit records never reach public views.
    base=base_catalog()
    try:
        from app.cms_routes import merge_catalog
    except ImportError:
        return base
    return merge_catalog(base)
catalog.cache_clear=base_catalog.cache_clear

def read_page_seo():
    # The public HTML and browser navigation must use approved snapshots only.
    try:
        from app.seo_pages import published_pages
        return published_pages()
    except Exception:
        return {}


def seo_record(path,collection=None,page_overrides=None):
    parts=[x for x in path.strip("/").split("/") if x]
    if not parts or (len(parts)==1 and parts[0] in PUBLIC):
        k=parts[0] if parts else ""
        page="home" if not parts else k
        cfg=(page_overrides if page_overrides is not None else read_page_seo()).get(page,{})
        return {"title":cfg.get("seo_title") or PUBLIC[k][0],
                "description":cfg.get("seo_description") or PUBLIC[k][1],
                "image":public_image(cfg.get("seo_image")),
                "keywords":cfg.get("seo_keywords",PUBLIC_KEYWORDS.get(page,"")) or "",
                "path":"/"+k if k else "/","indexed":True}
    if parts==["methodology"]:
        from app import seo_methodology
        return dict(seo_methodology.RECORD)
    if parts and parts[0]=="topics":
        from app import seo_topics
        return seo_topics.record(parts,collection if collection is not None else catalog())
    if len(parts)==1 and parts[0] in PRIVATE:
        k=parts[0]
        return {"title":PRIVATE[k][0],"description":PRIVATE[k][1],"path":"/"+k,"indexed":False}
    if parts and parts[0]=="directory":
        from app import seo_directory
        return seo_directory.record(parts,collection if collection is not None else catalog())
    if len(parts)!=2:return None
    category,slug=parts
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,120}",slug):return None
    c=collection if collection is not None else catalog()
    if category=="websites" and slug in c["sites"]:
        x=c["sites"][slug]
        return {"title":x.get("seo_title") or x.get("name",slug)+" · 网站设计研究",
                "description":x.get("seo_description") or x.get("summary") or x.get("focus") or "研究 "+x.get("name",slug)+" 的网站设计。",
                "path":path,"indexed":True,"image":resource_image(category,x,c),
                "keywords":x.get("seo_keywords") or ""}
    if category=="sections" and slug in c["modules"]:
        x=c["modules"][slug]
        return {"title":x.get("seo_title") or x.get("title",slug)+" · 页面模块研究",
                "description":x.get("seo_description") or x.get("lesson") or x.get("summary") or "从真实 B2B 案例中研究页面结构和模块设计。",
                "path":path,"indexed":True,"image":resource_image(category,x,c),
                "keywords":x.get("seo_keywords") or ""}
    if category=="patterns" and slug in c["patterns"]:
        x=c["patterns"][slug]
        return {"title":x.get("seo_title") or x.get("title",slug)+" · 设计模式",
                "description":x.get("seo_description") or x.get("question") or x.get("principle") or "B2B 数字产品设计方法研究。",
                "path":path,"indexed":True,"image":resource_image(category,x,c),
                "keywords":x.get("seo_keywords") or ""}
    if category=="insights" and slug in c["articles"]:
        x=c["articles"][slug]
        return {"title":x.get("seo_title") or x.get("title",slug),
                "description":x.get("seo_description") or x.get("subtitle") or "B2BVisly 原创设计研究文章",
                "path":path,"indexed":True,"kind":"article",
                "published":x.get("published_at",""),"author":x.get("author","B2BVisly 编辑部"),
                "image":resource_image(category,x,c),
                "keywords":x.get("seo_keywords") or ", ".join(t for t in x.get("tags",[]) if isinstance(t,str)) if isinstance(x.get("tags"),list) else x.get("seo_keywords") or ""}
    return None

def safe(v,maxlen=300):
    return html.escape(str(v or "")[:maxlen],quote=True)


_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,120}")
_MEDIA_IMAGE = re.compile(r"/api/media/[0-9a-f-]{36}")
_SHOT_IMAGE = re.compile(r"/screenshots/(?:sites|modules)/[a-z0-9][a-z0-9/_-]*\.(?:webp|png|jpe?g)",re.I)


def public_image(value):
    """Only known local public image paths can enter metadata or HTML."""
    if isinstance(value,str) and (_MEDIA_IMAGE.fullmatch(value) or _SHOT_IMAGE.fullmatch(value)):
        return value
    return None



@lru_cache(maxsize=512)
def _file_image_dimensions(filename):
    """Read real packaged image dimensions, never infer a CMS media size."""
    try:
        from PIL import Image
        with Image.open(filename) as picture:
            width,height=picture.size
        return (width,height) if 0<width<=65535 and 0<height<=65535 else None
    except (OSError,ValueError):
        return None


def image_dimensions(path):
    """Only known local screenshots can supply verifiable OG dimensions."""
    if not isinstance(path,str) or not _SHOT_IMAGE.fullmatch(path):
        return None
    filename=BASE/path.lstrip("/")
    return _file_image_dimensions(str(filename)) if filename.is_file() else None


def resource_image(kind, item, collection):
    """Use the editor's sharing override only for social and structured metadata."""
    return public_image(item.get("seo_image")) or content_image(kind,item,collection)


def content_image(kind,item,collection):
    """The original visual belongs in the article body, even with a custom share card."""
    if kind in ("websites","sections"):
        return public_image(item.get("screenshot_url"))
    if kind=="insights":
        cover=public_image(item.get("cover_image"))
        if cover:return cover
        site_slug=item.get("cover_site")
        if isinstance(site_slug,str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,110}",site_slug):
            # Bundled case screenshots are authoritative for editorial cover art.
            # A missing source record must never substitute an unrelated site.
            original="/screenshots/sites/"+site_slug+".webp"
            if (BASE/original.lstrip("/")).is_file():
                return original
        site=collection["sites"].get(site_slug)
        return public_image(site.get("screenshot_url")) if isinstance(site,dict) else None
    if kind=="patterns":
        for mid in item.get("modules",[]) if isinstance(item.get("modules"),list) else []:
            module=collection["modules"].get(mid)
            if isinstance(module,dict):
                cover=public_image(module.get("screenshot_url"))
                if cover:return cover
    return None


def _paragraph(value,limit=2000):
    if not isinstance(value,str) or not value.strip():return ""
    # The article editor supports **emphasis**; keep crawler HTML readable
    # without interpreting untrusted HTML or arbitrary Markdown links.
    escaped=safe(value,limit)
    emphasized=re.sub(r"\*\*(.{1,500}?)\*\*",r"<strong>\1</strong>",escaped)
    return "<p>"+emphasized+"</p>"


def _bullet_list(values,limit=12):
    if not isinstance(values,list):return ""
    items=[safe(x,650) for x in values[:limit] if isinstance(x,str) and x.strip()]
    return "<ul>"+"".join("<li>"+x+"</li>" for x in items)+"</ul>" if items else ""


def _research_table(rows):
    """Preserve readable, semantic comparison tables in crawler HTML."""
    if not isinstance(rows,list) or not rows:return ""
    normalized=[r[:8] for r in rows[:40] if isinstance(r,list) and r]
    if not normalized:return ""
    width=len(normalized[0])
    header="<thead><tr>"+''.join('<th scope="col">'+safe(str(cell),550)+'</th>' for cell in normalized[0])+"</tr></thead>"
    body="<tbody>"+''.join("<tr>"+''.join(
        "<td>"+safe(str(row[i]) if i<len(row) else "",850)+"</td>"
        for i in range(width))+"</tr>" for row in normalized[1:])+"</tbody>"
    return '<div role="region" aria-label="研究对比表格"><table>'+header+body+"</table></div>"


def source_url(value):
    """Recognize external reference URLs without performing network requests."""
    if not isinstance(value,str) or len(value)>650 or not re.fullmatch(r"https?://[^<>\s\"'\\]+",value,re.I):
        return None
    from urllib.parse import urlsplit
    try:
        parsed=urlsplit(value)
        if not parsed.hostname or parsed.username or parsed.password:
            return None
    except ValueError:
        return None
    return value


def article_sources(item,collection,limit=24):
    """Sources from explicit research links and referenced public websites.

    References are drawn only from published catalog snapshots; other content,
    hidden drafts and non-HTTP schemes never become citations.
    """
    sources=[]
    seen=set()
    if not isinstance(item,dict) or not isinstance(collection,dict):return sources
    sections=item.get("sections") if isinstance(item.get("sections"),list) else []
    for section in sections:
        if not isinstance(section,dict):continue
        for block in section.get("blocks",[]) if isinstance(section.get("blocks"),list) else []:
            if not isinstance(block,dict) or block.get("type")!="link":continue
            url=source_url(block.get("url"))
            if url and url not in seen:
                sources.append((str(block.get("text") or "参考资料")[:200],url))
                seen.add(url)
            if len(sources)>=limit:return sources
    # V84: include the exact original page of cited modules, not only homepages.
    groups={"website":("sites","name","原始案例网站"),"module":("modules","title","原始页面模块")}
    for ref in item.get("references",[]) if isinstance(item.get("references"),list) else []:
        if (not isinstance(ref,(tuple,list)) or len(ref)!=2 or
            not isinstance(ref[0],str) or ref[0] not in groups or
            not isinstance(ref[1],str) or not _SLUG.fullmatch(ref[1])):continue
        key,field,label=groups[ref[0]]
        group=collection.get(key,{})
        source=group.get(ref[1]) if isinstance(group,dict) else None
        if not isinstance(source,dict):continue
        url=source_url(source.get("url"))
        if url and url not in seen:
            sources.append((label+" · "+str(source.get(field) or ref[1])[:140],url))
            seen.add(url)
        if len(sources)>=limit:break
    return sources


def _record_link(kind, slug, item):
    if not isinstance(slug,str) or not _SLUG.fullmatch(slug) or not isinstance(item,dict):
        return ""
    name=item.get("name") if kind=="websites" else item.get("title")
    description=item.get("summary") or item.get("lesson") or item.get("question") or item.get("subtitle")
    return ('<li><a href="/'+kind+'/'+slug+'">'+safe(name or slug,180)+'</a>'
            +_paragraph(description,250)+'</li>')



def _visual_record_link(kind, slug, item, collection, index=0):
    """A visible, usable server-rendered reference, using the published record only."""
    original=_record_link(kind,slug,item)
    if not original:return ""
    cover=content_image(kind,item,collection)
    if not cover:return original.replace("<li>","<li class=\"ssr-reference ssr-reference-text\">",1)
    name=item.get("name") if kind=="websites" else item.get("title")
    priority=' loading="eager" fetchpriority="high"' if index==0 else ' loading="lazy"'
    preview='<a class="ssr-reference-cover" href="/'+kind+'/'+slug+'" aria-label="'+safe(name or slug,180)+'"><img src="'+safe(cover,650)+'" alt=""'+priority+' decoding="async"></a>'
    return original.replace("<li>",'<li class="ssr-reference">'+preview,1)

def _linked_research(kind, entries, title, limit=8):
    """Cross-link only resources already present in the published catalog."""
    links=[]
    for slug,item in entries:
        if len(links)>=limit:break
        entry=_record_link(kind,slug,item)
        if entry:links.append(entry)
    if not links:return ""
    return '<section><h2>'+safe(title,100)+'</h2><ul>'+''.join(links)+'</ul></section>'


def citing_articles(collection,kind,slug,limit=6):
    """V83: reverse links from explicit, public editorial references only."""
    from app import seo_topics
    result=[]
    articles=collection.get("articles",{})
    for aid,article in articles.items() if isinstance(articles,dict) else []:
        if not isinstance(aid,str) or not _SLUG.fullmatch(aid) or not isinstance(article,dict):
            continue
        if kind=="article" and aid==slug:continue
        refs=seo_topics.references(collection,article)
        if any(k==kind and sid==slug for k,sid,_ in refs):
            result.append((aid,article))
    result.sort(key=lambda row:(str(row[1].get("published_at") or ""),row[0]),reverse=True)
    return result[:limit]


def _home_industry_index(collection, language):
    """Editorial gallery; only actual published screenshots and exact sector counts."""
    english=language=="en"
    groups=(
        ("manufacturing","工业制造","Manufacturing",["manufacturing","工业制造","制造"],["fictiv","prima-power","hadrian","machina-labs"]),
        ("robotics","机器人与自动化","Robotics & automation",["robotics","automation","机器人","自动化"],["universal-robots","figure-robotics","kuka"]),
        ("aerospace","航天科技","Aerospace",["aerospace","space","航天","航空"],["vast","saronic"]),
        ("energy","新能源","Clean energy",["energy","新能源","能源"],["vestas","ge-vernova","helion"]),
        ("software","企业软件","Enterprise software",["software","企业软件","软件"],["retool","mercury","ramp"]),
    )
    arrow="<svg viewBox=\"0 0 24 24\" width=\"21\" height=\"21\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M6 18 18 6M8 6h10v10\"/></svg>"
    sites=list(collection.get("sites",{}).values())
    used=set()
    tiles=[]
    for identifier,zh,en,terms,preferred in groups:
        matching=[item for item in sites if isinstance(item.get("sector"),str) and item["sector"] not in used and any(term in item["sector"].lower() for term in terms)]
        if not matching:continue
        chosen=next((item for slug in preferred for item in matching if item.get("id")==slug),matching[0])
        sector=chosen["sector"]
        used.add(sector)
        members=[item for item in sites if item.get("sector")==sector]
        cover_item=next((item for slug in preferred for item in members if item.get("id")==slug and public_image(item.get("screenshot_url"))),None)
        if cover_item is None:cover_item=next((item for item in members if public_image(item.get("screenshot_url"))),None)
        cover=public_image(cover_item.get("screenshot_url")) if cover_item else None
        if cover:
            alt=str(cover_item.get("name") or "")+(" website design reference" if english else " 网站设计参考")
            visual='<img src="'+safe(cover,650)+'" alt="'+safe(alt,220)+'" loading="lazy" decoding="async">'
        else:
            visual='<span class="industry-gallery-unavailable">'+("Capture unavailable" if english else "暂无截图")+'</span>'
        count=len(members)
        url="/websites?sector="+quote(sector,safe="")
        unit=("reference" if count==1 else "references") if english else "个网站案例"
        tiles.append('<a class="industry-tile industry-'+identifier+'" href="'+safe(url,650)+'" data-link="'+safe(url,650)+'"><div class="industry-gallery-media">'+visual+'</div><div class="industry-gallery-caption"><div><strong>'+safe(en if english else zh,100)+'</strong><small><span class="industry-reference-count">'+str(count)+'</span> '+unit+'</small></div><b aria-hidden="true">'+arrow+'</b></div></a>')
    if not tiles:return ""
    title="Explore design across industries" if english else "跨行业探索设计"
    desc="Find design approaches informed by industry and business context." if english else "从行业与业务背景出发，发现更多值得借鉴的表达方式。"
    all_label="View all ↗" if english else "查看全部 ↗"
    return '<section class="shell content-section industries"><div class="eyebrow">06 / INDUSTRIES</div><div class="section-heading"><div><h2>'+title+'</h2><p>'+desc+'</p></div><a href="/websites" data-link="/websites">'+all_label+'</a></div><div class="industry-gallery industry-count-'+str(len(tiles))+'">'+''.join(tiles)+'</div></section>'


def public_prerender(path, record, collection,language=None):
    """Serve meaningful, escaped body text without relying on JavaScript execution.

    Hydrated SPA replaces this content when ready. Only the published catalog
    is passed here; no drafts, profile data, or private collection is included.
    """
    if not record or not record.get("indexed") or collection is None:return ""
    if record.get("kind")=="topic":
        from app import seo_topics
        return seo_topics.prerender(path,record,collection)
    if record.get("kind")=="methodology":
        from app import seo_methodology
        return seo_methodology.prerender()
    if record.get("kind")=="directory":
        from app import seo_directory
        return seo_directory.prerender(path,record,collection)
    nav='<nav aria-label="设计研究目录"><a href="/websites">网站案例</a> · <a href="/sections">页面模块</a> · <a href="/patterns">设计模式</a> · <a href="/insights">研究文章</a></nav>'
    sections={"websites":"sites","sections":"modules","patterns":"patterns","insights":"articles"}
    parts=[x for x in path.strip("/").split("/") if x]
    if not parts:
        groups=[]
        for route,key in sections.items():
            label=PUBLIC[route][0]
            entries=list(collection[key].items())[:12]
            groups.append('<section><h2><a href="/'+route+'">'+safe(label,120)+'</a></h2><ul>'
                          +''.join(_visual_record_link(route,slug,item,collection,i) for i,(slug,item) in enumerate(entries))+'</ul></section>')
        from app import seo_directory
        # Keep the first viewport in the same visual family as homeView().
        # All real text and catalog links remain present in the normal document.
        english=language=="en"
        sites=collection["sites"]
        preferred=["vast","figure-robotics","fictiv","skydio","lumafield","helion","saronic","cfs-energy"]
        featured=[(slug,sites[slug]) for slug in preferred if slug in sites]
        featured.extend((slug,item) for slug,item in sites.items() if slug not in preferred)
        previews=[]
        for slug,item in featured:
            if not _SLUG.fullmatch(slug):continue
            cover=content_image("websites",item,collection)
            if not cover:continue
            i=len(previews)
            priority=' fetchpriority="high"' if i==0 else ""
            previews.append('<a class="hero-preview hero-preview-'+str(i)+'" href="/websites/'+slug+'" aria-label="'+safe(item.get("name") or slug,180)+'"><img src="'+safe(cover,650)+'" alt="" loading="eager"'+priority+' decoding="async"></a>')
            if len(previews)==3:break
        heading='B2B Website Design<br><span>Inspiration.</span>' if english else 'B2B 网站设计<br><span>灵感库。</span>'
        desc=('Discover outstanding websites, interface sections and design methods for industrial, technology and enterprise products. Understand the design behind the reference.' if english else record["description"])
        searchlabel="Search websites, companies, sections or design patterns" if english else "搜索网站、公司、页面模块或设计模式…"
        button="Search ↗" if english else "搜索 ↗"
        quick=[]
        quick_cards=(
            ("websites","sites","Websites","完整网站 · 设计研究档案","Complete websites · Design studies","探索","个真实案例","Explore","real websites","<svg viewBox=\"0 0 24 24\" width=\"25\" height=\"25\" aria-hidden=\"true\"><circle cx=\"12\" cy=\"12\" r=\"9\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.5\"/><circle cx=\"12\" cy=\"12\" r=\"6.8\" fill=\"currentColor\" stroke=\"none\"/></svg>"),
            ("sections","modules","Sections","局部页面 · 模块灵感参考","Interface sections · Design references","发现","个页面模块","Discover","interface sections","<svg viewBox=\"0 0 24 24\" width=\"25\" height=\"25\" aria-hidden=\"true\"><path d=\"M6.8 7.5h15l-5.6 9H1.2z\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.6\"/></svg>"),
            ("patterns","patterns","Patterns","设计方法 · 可复用解决方案","Design methods · Reusable solutions","学习","个设计模式","Study","design patterns","<svg viewBox=\"0 0 24 24\" width=\"25\" height=\"25\" aria-hidden=\"true\"><path d=\"M12 2v20M2 12h20M5 5l14 14M19 5 5 19\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.65\" stroke-linecap=\"round\"/></svg>"),
        )
        quick_arrow="<svg viewBox=\"0 0 24 24\" width=\"19\" height=\"19\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.65\" stroke-linecap=\"round\" stroke-linejoin=\"round\" aria-hidden=\"true\"><path d=\"M6 18 18 6M8 6h10v10\"/></svg>"
        for route,key,label,zh,en_label,verb_zh,unit_zh,verb_en,unit_en,icon in quick_cards:
            quick.append('<a href="/'+route+'" data-link="/'+route+'" class="quick-card quick-'+route+'"><span class="quick-icon">'+icon+'</span><span class="quick-copy"><strong>'+label+'</strong><small>'+safe(en_label if english else zh,100)+'</small></span><span class="quick-footer"><em>'+(verb_en if english else verb_zh)+' <span class="quick-count">'+str(len(collection[key]))+'</span> '+(unit_en if english else unit_zh)+'</em><b aria-hidden="true">'+quick_arrow+'</b></span></a>')
        hero=('<div class="home-v38 ssr-home"><section class="hero-area"><div class="shell hero-grid"><div class="hero-left"><span class="eyebrow">B2B VISUAL RESEARCH LIBRARY</span><h1>'+heading+'</h1>'+_paragraph(desc)+'<form class="hero-search" action="/websites" method="get"><span aria-hidden="true">⌕</span><input name="q" aria-label="'+safe(searchlabel,160)+'" placeholder="'+safe(searchlabel,160)+'"><button>'+button+'</button></form><div class="hero-popular"><a href="/websites">Websites</a><a href="/sections">Sections</a><a href="/patterns">Patterns</a><a href="/insights">Insights</a></div></div><div class="hero-right"><div class="hero-visual">'+''.join(previews)+'</div><div class="hero-caption"><span>● CURATED REFERENCES</span><strong>'+('Real design references' if english else '真正值得收藏的设计案例')+'</strong></div></div></div></section><section class="shell home-quick-nav">'+''.join(quick)+'</section>')
        return hero+'<div class="shell listing seo-prerender ssr-home-content">'+nav+seo_directory.aggregate_backlinks(path,collection,language or "zh")+'<div class="ssr-home-catalog">'+''.join(groups)+'</div></div>'+_home_industry_index(collection,language)+'</div>'
    kind=parts[0]
    if kind not in sections:return ""
    entries=collection[sections[kind]]
    if len(parts)==1:
        from app import seo_directory
        return ('<div class="shell listing seo-prerender"><h1>'+safe(record["title"],180)+'</h1>'
                +_paragraph(record["description"])+nav+seo_directory.aggregate_backlinks(path,collection,language or "zh")+'<p><a href="/directory">查看完整公开资源目录</a></p><ul>'
                +''.join(_visual_record_link(kind,slug,item,collection,i) for i,(slug,item) in enumerate(list(entries.items())[:100]))
                +'</ul></div>')
    if len(parts)!=2:return ""
    item=entries.get(parts[1])
    if not isinstance(item,dict):return ""
    title=item.get("name") if kind=="websites" else item.get("title")
    english=language=="en"
    heading=safe(title or parts[1],220)
    image=content_image(kind,item,collection)
    back_label={"websites":"Websites","sections":"Sections","patterns":"Patterns","insights":"Insights"}[kind]
    back='<a href="/'+kind+'">← '+back_label+'</a>'
    figure=('<figure><img src="'+safe(image,550)+'" loading="eager" fetchpriority="high" decoding="async" alt="'+safe(title or "页面研究截图",200)+'"></figure>') if image else ""
    if kind in ("websites","sections"):
        owner=collection["sites"].get(item.get("site_id"),{}) if kind=="sections" else item
        intro=item.get("summary") or item.get("lesson") or item.get("focus") or ""
        specs=[]
        for label,value in ((("Company" if english else "企业"),owner.get("name")),(("Industry" if english else "所属行业"),owner.get("sector")),(("Business focus" if english else "业务方向"),owner.get("focus")),(("Section" if english else "模块分类"),item.get("category"))):
            if isinstance(value,str) and value.strip():specs.append('<div><dt>'+label+'</dt><dd>'+safe(value,500)+'</dd></div>')
        visual=figure or '<div class="ssr-empty-cover">'+("Capture unavailable" if english else "暂无截图")+'</div>'
        out=['<div class="shell dossier dossier-v38 ssr-detail"><div class="detail-back-row">'+back+'</div><article><div class="detail-top"><div class="detail-visual ssr-detail-visual">'+visual+'</div><div class="detail-overview"><div class="eyebrow">'+("WEBSITE RESEARCH" if kind=="websites" else "SECTION STUDY")+'</div><div class="detail-title-line"><h1>'+heading+'</h1></div>'+('<p class="detail-intro">'+safe(intro,2000)+'</p>' if intro else "")+'<dl class="specs">'+''.join(specs)+'</dl></div></div><div class="ssr-detail-body">']
    elif kind=="patterns":
        out=['<div class="shell pattern-study ssr-detail"><div class="breadcrumb">'+back+'</div><article><div class="pattern-study-head"><div><span class="eyebrow">'+safe(item.get("family") or "DESIGN PATTERN",160)+'</span><h1>'+heading+'</h1>'+_paragraph(item.get("question"))+'</div></div><div class="ssr-pattern-cover">'+figure+'</div><div class="ssr-detail-body">']
    else:
        meta=[]
        if item.get("author"):meta.append('<span>'+safe(item["author"],150)+'</span>')
        date=valid_date(item.get("published_at"))
        if date:meta.append('<time datetime="'+date+'">'+date+'</time>')
        out=['<div class="shell insight-article ssr-detail"><nav class="insight-breadcrumb">'+back+'</nav><article><header class="insight-article-header"><span class="eyebrow">'+safe(item.get("category") or "INSIGHTS",150)+'</span><h1>'+heading+'</h1>'+_paragraph(item.get("subtitle"))+'<div class="insight-article-meta">'+''.join(meta)+'</div></header><div class="ssr-insight-cover">'+figure+'</div><div class="insight-prose ssr-detail-body ssr-article-body">']
    if kind=="websites":
        for key,label in (("sector","行业"),("summary","研究概述"),("focus","业务聚焦"),
                          ("model","商业模式"),("visual_style","视觉风格"),("takeaway","设计启示")):
            if item.get(key):
                out.append('<section><h2>'+label+'</h2>'+_paragraph(item[key])+'</section>')
        strengths=_bullet_list(item.get("design_strengths"))
        if strengths:out.append('<section><h2>设计优势</h2>'+strengths+'</section>')
        url=item.get("url")
        if isinstance(url,str) and re.fullmatch(r"https?://[^<>\s\"']+",url,re.I):
            out.append('<p>原始网站：<a rel="nofollow noopener noreferrer" href="'+safe(url,550)+'">'+safe(url,400)+'</a></p>')
        out.append(_linked_research("sections",
            ((mid,mod) for mid,mod in collection["modules"].items()
             if isinstance(mod,dict) and mod.get("site_id")==parts[1]),
            "此网站的页面模块"))
    elif kind=="sections":
        for key,label in (("category","模块分类"),("lesson","设计要点"),("summary","模块说明")):
            if item.get(key):out.append('<section><h2>'+label+'</h2>'+_paragraph(item[key])+'</section>')
        site=item.get("site_id")
        if isinstance(site,str) and _SLUG.fullmatch(site) and site in collection["sites"]:
            out.append('<p>关联案例：<a href="/websites/'+site+'">'+safe(collection["sites"][site].get("name",site))+'</a></p>')
        out.append(_linked_research("patterns",
            ((pid,p) for pid,p in collection["patterns"].items()
             if isinstance(p,dict) and isinstance(p.get("modules"),list) and parts[1] in p["modules"]),
            "运用此模块的设计模式"))
    elif kind=="patterns":
        for key,label in (("family","设计类型"),("question","设计问题"),("principle","核心原则"),
                          ("when","适用场景"),("compare","比较视角")):
            if item.get(key):out.append('<section><h2>'+label+'</h2>'+_paragraph(item[key])+'</section>')
        module_links=[]
        for mid in item.get("modules",[]) if isinstance(item.get("modules"),list) else []:
            if isinstance(mid,str) and _SLUG.fullmatch(mid) and mid in collection["modules"]:
                module_links.append('<li><a href="/sections/'+mid+'">'+safe(collection["modules"][mid].get("title",mid))+'</a></li>')
        if module_links:out.append('<section><h2>参考页面模块</h2><ul>'+''.join(module_links)+'</ul></section>')
    elif kind=="insights":
        if item.get("author"):out.append('<p>作者：'+safe(item["author"],150)+'</p>')
        published=valid_date(item.get("published_at"))
        modified=article_lastmod(item)
        if published:out.append('<p>发布：<time datetime="'+published+'">'+published+'</time></p>')
        if modified and published and modified>published:
            out.append('<p>更新：<time datetime="'+modified+'">'+modified+'</time></p>')
        out.append(_paragraph(item.get("subtitle")))
        out.append('<p>独立编辑研究；设计建议和第三方技术事实应分别核验。<a href="/methodology">研究方法与引用说明</a></p>')
        points=_bullet_list(item.get("takeaways"))
        if points:out.append('<section id="insight-takeaways"><h2>核心观点</h2>'+points+'</section>')
        for i,section in enumerate(item.get("sections",[]) if isinstance(item.get("sections"),list) else []):
            if not isinstance(section,dict):continue
            out.append('<section id="insight-section-'+str(i+1)+'"><h2>'+safe(section.get("title") or "章节 "+str(i+1),200)+'</h2>')
            blocks=section.get("blocks")
            if isinstance(blocks,list):
                for block in blocks:
                    if not isinstance(block,dict):continue
                    t=block.get("type")
                    if t=="heading":out.append('<h3>'+safe(block.get("text"),500)+'</h3>')
                    elif t in ("paragraph","quote","callout"):out.append(_paragraph(block.get("text")))
                    elif t=="list":out.append(_bullet_list(block.get("items"),30))
                    elif t=="table":
                        table=_research_table(block.get("rows"))
                        if table:out.append(table)
                    elif t=="image":
                        image=public_image(block.get("src"))
                        if image:out.append('<figure><img loading="lazy" src="'+safe(image,550)+'" alt="'+safe(block.get("alt") or "文章配图",200)+'"></figure>')
                    elif t=="link":
                        external=block.get("url")
                        if isinstance(external,str) and re.fullmatch(r"https?://[^<>\s\"']+",external,re.I):
                            out.append('<p>参考链接：<a rel="nofollow noopener noreferrer" href="'+safe(external,550)+'">'+safe(block.get("text") or external,240)+'</a></p>')
            else:
                for text in section.get("paragraphs",[]) if isinstance(section.get("paragraphs"),list) else []:
                    out.append(_paragraph(text))
                out.append(_bullet_list(section.get("bullets"),30))
                out.append(_paragraph(section.get("callout")))
            out.append('</section>')
        refs=[]
        paths={"website":("websites","sites"),"module":("sections","modules"),"pattern":("patterns","patterns"),"article":("insights","articles")}
        for ref in item.get("references",[]) if isinstance(item.get("references"),list) else []:
            if not isinstance(ref,(list,tuple)) or len(ref)<2:continue
            r=paths.get(ref[0])
            if r and isinstance(ref[1],str) and _SLUG.fullmatch(ref[1]) and ref[1] in collection[r[1]]:
                target=collection[r[1]][ref[1]]
                name=target.get("name") if r[0]=="websites" else target.get("title")
                refs.append('<li><a href="/'+r[0]+'/'+ref[1]+'">'+safe(name or ref[1],220)+'</a></li>')
        if refs:out.append('<section><h2>相关研究与参考资料</h2><ul>'+''.join(refs)+'</ul></section>')
        sources=article_sources(item,collection)
        if sources:
            links=['<li><a href="'+safe(url,650)+'" rel="nofollow noopener noreferrer">'
                   +safe(label,200)+'</a></li>' for label,url in sources]
            out.append('<section aria-label="研究来源"><h2>参考资料与原始来源</h2>'
                       +'<p>资料链接供读者核对公开信息；案例观察不等于第三方性能验证。</p>'
                       +'<ul>'+''.join(links)+'</ul></section>')
    reference_kind={"websites":"website","sections":"module","patterns":"pattern","insights":"article"}[kind]
    if kind!="insights":
        out.append(_linked_research("insights",citing_articles(collection,reference_kind,parts[1]),
                                    "引用此资料的研究文章",limit=6))
    if kind=="insights":
        out.append('<p class="research-methodology-link"><a href="/methodology">研究方法与引用说明</a></p>')
    from app import seo_directory
    lang=item.get("_content_locale","zh")
    out.append(seo_directory.aggregate_backlinks(path,collection,lang if lang in ("en","zh") else "zh"))
    out.append('</div></article>'+nav+'</div>')
    return ''.join(out)



def valid_date(value):
    """Use only actual calendar dates in search metadata."""
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
        return None
    from datetime import date
    try:date.fromisoformat(value)
    except ValueError:return None
    return value


def article_lastmod(article):
    """Only published/edited dates present on the public content snapshot."""
    if not isinstance(article,dict):return None
    published=valid_date(article.get("published_at"))
    updated=valid_date(article.get("updated_at"))
    return updated if updated and (not published or updated>=published) else published


def sitemap_items(collection):
    """Yield valid, indexable URL paths and verifiable article dates."""
    for route in ("","websites","sections","patterns","insights"):
        yield ("/"+route if route else "/"),None
    for route,key in (("websites","sites"),("sections","modules"),
                      ("patterns","patterns"),("insights","articles")):
        entries=collection.get(key,{}) if isinstance(collection,dict) else {}
        if not isinstance(entries,dict):continue
        for slug,item in sorted(entries.items()):
            if not isinstance(slug,str) or not _SLUG.fullmatch(slug):continue
            yield "/"+route+"/"+slug,(article_lastmod(item) if route=="insights" else None)
    yield "/methodology",None
    from app import seo_directory,seo_topics
    yield from seo_directory.sitemap_entries(collection)
    yield from seo_topics.sitemap_entries(collection)


def llms_document(collection):
    """An optional AI-readable navigation index, not a claim of AI endorsement.

    The published catalog is the only source; no drafts, user profiles, or
    editorial review records are included.
    """
    def label(value):
        value=re.sub(r"[\[\]()<>#*\\\r\n]+"," ",str(value or "")[:160])
        return re.sub(r"\s+"," ",value).strip()
    lines=[
        "# B2BVisly", "",
        "> 工业、科技与企业产品网站的独立视觉设计研究库，整理公开案例、页面模块、设计模式与研究文章。", "",
        "## 公开研究栏目",
        "- [网站案例]("+ORIGIN+"/websites)",
        "- [页面模块]("+ORIGIN+"/sections)",
        "- [设计模式]("+ORIGIN+"/patterns)",
        "- [研究文章]("+ORIGIN+"/insights)",
        "- [所有公开资源目录]("+ORIGIN+"/directory)",
        "- [研究方法与引用说明]("+ORIGIN+"/methodology)",
        "- [研究文章 RSS]("+ORIGIN+"/feed.xml)", "",
        "## 研究文章"
    ]
    articles=collection.get("articles",{}) if isinstance(collection,dict) else {}
    if isinstance(articles,dict):
        ordered=sorted(articles.items(),
                       key=lambda pair:(str(pair[1].get("published_at") or "") if isinstance(pair[1],dict) else "",str(pair[0])),
                       reverse=True)
        count=0
        for slug,item in ordered:
            if count>=30:break
            if not isinstance(slug,str) or not _SLUG.fullmatch(slug) or not isinstance(item,dict):continue
            title=label(item.get("title"))
            if title:
                summary=label(item.get("seo_description") or item.get("subtitle"))
                date=article_lastmod(item)
                context=(" — "+summary if summary else "")+("（更新 "+date+"）" if date else "")
                lines.append("- ["+title+"]("+ORIGIN+"/insights/"+slug+")"+context)
                count+=1
    from app import seo_topics
    topics=seo_topics.live_topics(collection)
    if topics:
        lines.extend(["","## 行业专题"])
        for slug,info in topics:
            lines.append("- ["+info["title"]+"]("+ORIGIN+"/topics/"+slug+") — "+label(info["description"]))
    from app import seo_directory
    aggregates=seo_directory.aggregate_llms(collection,"zh",ORIGIN)
    if aggregates:lines.extend(["","## 设计灵感专题集合",*aggregates])
    lines.extend(["", "## 来源与使用说明",
        "- 文章页面列出其公开参考链接与原始案例，便于读者核对。",
        "- 网站案例的编辑观察不等于对第三方产品或性能的独立验证。",
        "- 本索引仅包含正式发布的公开资料，不包含个人收藏、后台信息和审核中草稿。",
        "- [XML Sitemap]("+ORIGIN+"/sitemap.xml)", ""])
    return "\n".join(lines)


def seo_schema(path,record,collection,canonical,image):
    """Single route-aware JSON-LD node; avoid guessed performance claims."""
    parts=[x for x in path.strip("/").split("/") if x]
    base={"@context":"https://schema.org"}
    if record.get("kind")=="topic":
        from app import seo_topics
        return seo_topics.schema(record,collection,ORIGIN)
    if record.get("kind")=="methodology":
        return {**base,"@type":"AboutPage","name":record["title"],
                "url":canonical,"description":record["description"],"inLanguage":"zh-CN"}
    if record.get("kind")=="directory":
        data={**base,"@type":"CollectionPage","name":record["title"],
                "url":canonical,"description":record["description"],"inLanguage":"zh-CN"}
        if record.get("aggregate"):
            from app import seo_directory
            info=seo_directory.AGGREGATES[tuple(parts[1:])]
            rows=seo_directory.aggregate_rows(parts,collection)
            data["inLanguage"]="en" if record.get("language")=="en" else "zh-CN"
            data["keywords"]=record["keywords"]
            data["mainEntity"]={"@type":"ItemList","itemListElement":[{"@type":"ListItem","position":i,"name":item.get("name" if info["route"]=="websites" else "title") or slug,"url":ORIGIN+"/"+info["route"]+"/"+slug} for i,(slug,item,_image) in enumerate(rows,1)]}
        return data
    if not parts or len(parts)==1:
        item={"@type":"WebSite" if not parts else "CollectionPage",
              "name":"B2BVisly" if not parts else record["title"],
              "url":ORIGIN+"/" if not parts else canonical,
              "description":record["description"],"inLanguage":"zh-CN"}
        if record.get("keywords"):item["keywords"]=record["keywords"]
        return {**base,**item}
    breadcrumbs={"@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"首页","item":ORIGIN+"/"},
        {"@type":"ListItem","position":2,"name":PUBLIC[parts[0]][0],"item":ORIGIN+"/"+parts[0]},
        {"@type":"ListItem","position":3,"name":record["title"],"item":canonical}]}
    if record.get("kind")!="article":
        webpage={"@type":"WebPage","name":record["title"],"url":canonical,
                 "description":record["description"],"inLanguage":"zh-CN",
                 "breadcrumb":breadcrumbs}
        if record.get("image"):webpage["primaryImageOfPage"]=image
        if record.get("keywords"):webpage["keywords"]=record["keywords"]
        return {**base,"@graph":[webpage,breadcrumbs]}
    article={"@type":"Article","headline":record["title"],"description":record["description"],
             "inLanguage":"zh-CN","author":{"@type":"Organization","name":record.get("author") or "B2BVisly 编辑部"},
             "publisher":{"@type":"Organization","name":"B2BVisly","url":ORIGIN+"/"},
              "isAccessibleForFree":True,
             "mainEntityOfPage":canonical}
    if record.get("image"):article["image"]=image
    original=collection.get("articles",{}).get(parts[1]) if isinstance(collection,dict) else None
    if original:
        citations=[url for _label,url in article_sources(original,collection)]
        if citations:article["citation"]=citations
    if record.get("keywords"):article["keywords"]=record["keywords"]
    published=valid_date(record.get("published"))
    if published:article["datePublished"]=published
    modified=valid_date(original.get("updated_at")) if isinstance(original,dict) else None
    if modified and (not published or modified>=published):article["dateModified"]=modified
    return {**base,"@graph":[article,breadcrumbs]}


def route_first_paint(path, found, language):
    """Safe anonymous shell for private routes and a real 404; never embeds account data."""
    english=language=="en"
    key=path.strip("/")
    labels={"account":("Your account","个人中心"),"collections":("Your saved references","我的收藏"),"discover":("Your saved references","我的收藏"),"board":("Your research board","研究工作台"),"compare":("Compare websites","网站对比"),"login":("Sign in","登录账户"),"register":("Create an account","注册账户"),"forgot-password":("Recover your account","找回密码"),"reset-password":("Reset your password","设置新密码")}
    if not found:
        heading="Page not found" if english else "页面走丢了，灵感还在这里。"
        desc="This reference may have moved. Continue exploring the design library." if english else "这个链接可能已更改或移除。你可以继续探索设计资源库。"
        return '<div class="missing-landing"><div class="shell"><section class="missing-stage"><div class="missing-left"><div class="missing-small">ERROR 404 · LOST REFERENCE</div><div class="missing-number" aria-hidden="true">404<span class="missing-number-dot">.</span></div><h1>'+heading+'</h1><p>'+desc+'</p><div class="missing-actions"><a class="access-primary" href="/">'+("Back to home ↗" if english else "返回首页 ↗")+'</a><a class="access-secondary" href="/websites">Websites ↗</a></div></div></section></div></div>'
    if key not in labels:return ""
    heading=labels[key][0 if english else 1]
    status="Checking account access…" if english else "正在确认账户状态…"
    if key in ("login","register","forgot-password","reset-password"):
        intro="Save references and organize your own design research." if english else "收藏优质案例，建立自己的设计研究板。"
        return '<div class="shell auth-page"><div class="auth-aside"><span class="eyebrow">YOUR B2BVISLY LIBRARY</span><h1>'+heading+'</h1><p>'+intro+'</p></div><section class="auth-card ssr-account-shell" aria-busy="true"><span class="eyebrow">ACCOUNT</span><h2>'+heading+'</h2><p role="status">'+status+'</p><div class="ssr-field-placeholder" aria-hidden="true"></div><div class="ssr-field-placeholder" aria-hidden="true"></div></section></div>'
    return '<div class="shell account-page ssr-account-shell" aria-busy="true"><div class="account-head"><div><span class="eyebrow">YOUR REFERENCE LIBRARY</span><h1>'+heading+'</h1><p role="status">'+status+'</p></div></div><div class="ssr-account-placeholder" aria-hidden="true"></div></div>'


def seo_document(full_path,collection_override=None,language=None):
    clean="/"+full_path.strip("/") if full_path.strip("/") else "/"
    parts=[part for part in clean.strip("/").split("/") if part]
    collection=(collection_override if collection_override is not None else catalog()) if (not parts or parts[0] in PUBLIC or parts[0] in ("directory","topics")) else ({} if parts==["methodology"] else None)
    page_overrides=read_page_seo() if collection is not None else {}
    record=seo_record(clean,collection,page_overrides)
    found=record is not None
    if not found:record={"title":"404 · 页面未找到","description":"页面不存在或已移动。探索 B2BVisly 的网站、页面模块和设计文章。","path":clean,"indexed":False}
    standalone_en=language=="en" and record.get("kind") in ("directory","methodology","topic")
    if standalone_en:
        from app import seo_standalone_locale
        record=seo_standalone_locale.record_en(record,collection)
    canonical=ORIGIN+record["path"]
    title=record["title"] if record["title"].startswith("B2BVisly") else record["title"]+" · B2BVisly"
    desc=record["description"]
    template=(STATIC/"index.html").read_text(encoding="utf-8")
    if record.get("kind") in ("directory","methodology","topic"):
        # Standalone public HTML is never replaced by the SPA's unrelated 404.
        from app import seo_directory,seo_methodology,seo_topics
        template=re.sub(r'<script src="/assets/app\.js[^"]*" defer></script>',"",template,count=1)
        styles={"directory":seo_directory.STYLE,"methodology":seo_methodology.STYLE,
                "topic":seo_topics.STYLE}
        template=template.replace("</head>",styles[record["kind"]]+"</head>",1)
    template=re.sub(r"<title>.*?</title>","<title>"+safe(title,220)+"</title>",template,count=1,flags=re.S)
    template=re.sub(r'<meta name="description" content="[^"]*">','<meta name="description" content="'+safe(desc,270)+'">',template,count=1)
    image=ORIGIN+(record.get("image") or "/assets/visual-placeholder.svg")
    dimensions=image_dimensions(record.get("image"))
    extras=(
        ('<link rel="canonical" href="'+safe(canonical,650)+'">' if record["indexed"] else '') +
        '<meta name="robots" content="'+("index, follow" if record["indexed"] else "noindex, follow")+'">'
        '<meta property="og:type" content="'+("article" if record.get("kind")=="article" else "website")+'">'
        '<meta property="og:site_name" content="B2BVisly">'
        '<meta property="og:locale" content="zh_CN">'
        '<meta property="og:title" content="'+safe(title,220)+'">'
        '<meta property="og:description" content="'+safe(desc,270)+'">'
        '<meta property="og:url" content="'+safe(canonical,650)+'">'
        '<meta property="og:image" content="'+safe(image,650)+'">'
        '<meta property="og:image:alt" content="'+safe(record["title"],220)+'">'
        '<meta name="twitter:card" content="summary_large_image">'
        '<meta name="twitter:title" content="'+safe(title,220)+'">'
        '<meta name="twitter:description" content="'+safe(desc,270)+'">'
        '<meta name="twitter:image" content="'+safe(image,650)+'">'
        '<meta name="twitter:image:alt" content="'+safe(record["title"],220)+'">'
    )
    if standalone_en:extras=extras.replace('property="og:locale" content="zh_CN"','property="og:locale" content="en_US"')
    if dimensions:
        width,height=dimensions
        mime={"webp":"image/webp","png":"image/png","jpg":"image/jpeg","jpeg":"image/jpeg"}.get(
            record["image"].rsplit(".",1)[-1].lower())
        extras+='<meta property="og:image:width" content="'+str(width)+'">'
        extras+='<meta property="og:image:height" content="'+str(height)+'">'
        if mime:extras+='<meta property="og:image:type" content="'+mime+'">'
    if record["indexed"]:
        extras+=verification_meta_tags()
        data=seo_schema(clean,record,collection,canonical,image)
        if standalone_en:data=seo_standalone_locale.schema_en(data)
        extras+='<script id="atlas-seo-schema" type="application/ld+json">'+json.dumps(data,ensure_ascii=False).replace("<","\\u003c")+'</script>'
    # Hydration must keep title/description/image identical to server response.
    settings_json=json.dumps(page_overrides,ensure_ascii=False).replace("<","\\u003c").replace("&","\\u0026")
    extras+='<script id="atlas-page-seo-data" type="application/json">'+settings_json+'</script>'
    if record["indexed"] and collection is not None and not record.get("kind") in ("directory","methodology","topic"):
        from app import seo_directory
        link_data=json.dumps(seo_directory.aggregate_link_map(collection),ensure_ascii=False).replace("<","\\u003c").replace("&","\\u0026")
        extras+='<script id="atlas-collection-links" type="application/json">'+link_data+'</script>'
    template=template.replace("</head>",extras+"</head>",1)
    prerender=public_prerender(clean,record,collection,language)
    if not prerender and (not found or not record["indexed"]):
        prerender=route_first_paint(clean,found,language)
    if prerender:
        if standalone_en:prerender=seo_standalone_locale.body_en(prerender)
        template=template.replace('<div class="shell loading">正在加载设计资源…</div>',prerender,1)
    headers={"Cache-Control":"no-cache","X-Robots-Tag":"noindex" if not record["indexed"] else "index, follow"}
    template=google_tracking_markup(template,found and record["indexed"])
    return HTMLResponse(template,status_code=200 if found else 404,headers=headers)

# V73: single shared source for crawler documents and optional platform proof.
_VERIFICATION_CODE=re.compile(r"^[A-Za-z0-9_-]{8,180}$")
_VERIFICATION_VARS={
    "google":"ATLAS_GOOGLE_SITE_VERIFICATION",
    "bing":"ATLAS_BING_SITE_VERIFICATION",
}

def verification_state():
    """The token is public in HTML; return status only to the private dashboard."""
    result={}
    for provider,name in _VERIFICATION_VARS.items():
        token=os.getenv(name,"").strip()
        result[provider]="configured" if token and _VERIFICATION_CODE.fullmatch(token) else ("invalid" if token else "missing")
    return result


def verification_meta_tags():
    meta={"google":"google-site-verification","bing":"msvalidate.01"}
    result=[]
    for provider,environment in _VERIFICATION_VARS.items():
        token=os.getenv(environment,"").strip()
        if _VERIFICATION_CODE.fullmatch(token):
            result.append('<meta name="'+meta[provider]+'" content="'+safe(token,190)+'">')
    return "".join(result)


def is_staging_environment():
    """Explicit staging flag and the dedicated Render preview service."""
    return (os.getenv("ATLAS_ENV", "").strip().lower() == "staging"
            or os.getenv("RENDER_SERVICE_NAME", "") == "b2b-design-atlas-preview")


def google_tracking_markup(template, public_page):
    """Enable only an explicit production container, never staging or private HTML."""
    if is_staging_environment() or os.getenv("ATLAS_ENV","").strip().lower()!="production":
        return template
    if os.getenv("ATLAS_GTM_ENABLED","").strip().lower() not in ("1","true"):
        return template
    container=os.getenv("ATLAS_GTM_ID","").strip()
    origin=os.getenv("ATLAS_PUBLIC_ORIGIN","").strip().rstrip("/")
    if not re.fullmatch(r"GTM-[A-Z0-9]{4,20}",container):
        return template
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?",origin):
        return template
    markup='<meta name="atlas-google-tracking" content="enabled">'
    if public_page:
        markup+=('<script src="/assets/google-analytics.js?v=1" defer data-gtm-id="'
                 +container+'" data-origin="'+html.escape(origin,quote=True)+'"></script>')
    return template.replace("</head>",markup+"</head>",1)


def robots_document():
    if is_staging_environment():
        # Allow public crawling so search engines can observe X-Robots-Tag.
        # Do not advertise production or preview sitemaps here.
        return ("User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /api/\n"
                "Disallow: /account\nDisallow: /collections\nDisallow: /board\n")
    return ("User-agent: *\nDisallow: /admin\nDisallow: /api/admin\nDisallow: /account"
            "\nDisallow: /collections\nDisallow: /board\nDisallow: /login"
            "\nDisallow: /register\nDisallow: /forgot-password"
            "\nDisallow: /reset-password\nDisallow: /compare\nSitemap: "+ORIGIN+"/sitemap.xml\nSitemap: "+ORIGIN+"/sitemap-zh.xml\n")


def sitemap_xml(collection):
    """The exact XML consumed by crawlers and by the V73 readiness preflight."""
    urls=[]
    for path,lastmod in sitemap_items(collection):
        date_tag="<lastmod>"+lastmod+"</lastmod>" if lastmod else ""
        urls.append("<url><loc>"+safe(ORIGIN+path,700)+"</loc>"+date_tag+"</url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            +"".join(urls)+"</urlset>")


def screenshot_cache_policy(path,method,status,content_type):
    """Cache only successful public image responses, never SPA or error pages."""
    if method not in ("GET","HEAD") or status not in (200,206,304):
        return None
    if path=="/assets/responsive-media-v116.json":
        return "no-cache" if status==304 or content_type.split(";",1)[0]=="application/json" else None
    if status!=304 and content_type.split(";",1)[0] not in ("image/webp","image/png","image/jpeg"):
        return None
    if re.fullmatch(r"/screenshots/responsive/(sites|modules)/[a-zA-Z0-9_-]+-[0-9a-f]{16}-(480|800|1280)\.webp",path):
        # Source hashes identify the capture, but encoder changes may alter bytes.
        return "public, max-age=604800"
    if re.fullmatch(r"/screenshots/(sites|modules|featured|research)/[a-zA-Z0-9_-]+\.(webp|png|jpe?g)",path):
        return "no-cache"
    return None


def register_seo_routes(app:FastAPI):
    @app.get("/robots.txt",include_in_schema=False)
    def robots():
        return PlainTextResponse(robots_document(),headers={"Cache-Control":"public, max-age=3600"})
    @app.get("/sitemap.xml",include_in_schema=False)
    def sitemap():
        return Response(sitemap_xml(catalog()),media_type="application/xml",
                        headers={"Cache-Control":"public, max-age=3600"})

    @app.get("/sitemap-zh.xml",include_in_schema=False)
    def sitemap_zh():
        from app.locale_routes import translated_sitemap
        return Response(translated_sitemap(catalog()),media_type="application/xml",
                        headers={"Cache-Control":"public, max-age=3600"})

    @app.get("/llms.txt",include_in_schema=False)
    def llms():
        return PlainTextResponse(llms_document(catalog()),headers={"Cache-Control":"public, max-age=3600"})

    @app.get("/feed-en.xml",include_in_schema=False)
    def feed_en():
        from app import seo_feed
        return Response(seo_feed.build(catalog(),ORIGIN,"en"),media_type="application/rss+xml",
                        headers={"Cache-Control":"public, max-age=600"})

    @app.get("/feed-zh.xml",include_in_schema=False)
    def feed_zh():
        from app import seo_feed
        return Response(seo_feed.build(catalog(),ORIGIN,"zh"),media_type="application/rss+xml",
                        headers={"Cache-Control":"public, max-age=600"})

    @app.get("/llms-en.txt",include_in_schema=False)
    def llms_en():
        from app.locale_routes import localized_llms
        return PlainTextResponse(localized_llms(catalog(),"en"),headers={"Cache-Control":"public, max-age=3600"})

    @app.get("/llms-zh.txt",include_in_schema=False)
    def llms_zh():
        from app.locale_routes import localized_llms
        return PlainTextResponse(localized_llms(catalog(),"zh"),headers={"Cache-Control":"public, max-age=3600"})

    @app.get("/feed.xml",include_in_schema=False)
    def feed():
        from app import seo_feed
        return Response(seo_feed.build(catalog(),ORIGIN),media_type="application/rss+xml",
                        headers={"Cache-Control":"public, max-age=600"})

    @app.middleware("http")
    async def security_headers(request,call_next):
        response=await call_next(request)
        policy=screenshot_cache_policy(request.url.path,request.method,response.status_code,response.headers.get("content-type",""))
        if policy:response.headers["Cache-Control"]=policy
        if is_staging_environment():
            response.headers["X-Robots-Tag"]="noindex, nofollow"
            if (request.url.path == "/robots.txt"
                    or response.headers.get("content-type","").split(";",1)[0] == "text/html"):
                response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"]="DENY"
        response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
        if request.url.scheme=="https" or request.headers.get("x-forwarded-proto")=="https":
            response.headers["Strict-Transport-Security"]="max-age=31536000; includeSubDomains"
        return response
