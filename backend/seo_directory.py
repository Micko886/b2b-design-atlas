"""V64 public index: stable HTML discovery pages for published resources only.

These pages are distinct from the interactive masonry browsing experience.
No drafts or personal data enter this module: callers pass seo_routes.catalog().
"""
from __future__ import annotations
import math
import re

PAGE_SIZE=60
KINDS={
    "websites":("sites","网站案例"),
    "sections":("modules","页面模块"),
    "patterns":("patterns","设计模式"),
    "insights":("articles","研究文章")
}
STYLE="""<style id="atlas-directory-style">
.atlas-directory{padding:44px 0 80px;max-width:1040px}
.atlas-directory-intro{border-bottom:1px solid #dce4ef;padding-bottom:28px;margin-bottom:32px}
.atlas-directory-eyebrow{font-size:11px!important;letter-spacing:.14em;text-transform:uppercase;color:#426be0!important;font-weight:800}
.atlas-directory h1{font-size:clamp(28px,4vw,44px);line-height:1.2;letter-spacing:-.04em;margin:12px 0}
.atlas-directory h2{font-size:22px;margin:0 0 20px}
.atlas-directory p{line-height:1.7;color:#66758b}
.atlas-directory a{color:#2155c8;text-decoration:none}
.atlas-directory a:hover{text-decoration:underline}
.atlas-directory-categories,.atlas-directory-entries{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.atlas-directory-categories li,.atlas-directory-entries li{min-width:0;padding:17px 19px;border:1px solid #e0e7f2;border-radius:12px;background:var(--surface,#fff)}
.atlas-directory-entries li a{font-weight:750}
.atlas-directory-entries li p{margin:9px 0 0;font-size:13px;color:#69778b;overflow-wrap:anywhere}
.atlas-directory-categories li a{display:block;font-weight:750}
.atlas-directory-categories li span,.atlas-directory-count{font-size:13px;color:#67768b}
.atlas-directory-categories li span{display:block;margin-top:7px}
.atlas-directory-pagination{display:flex;flex-wrap:wrap;gap:9px;align-items:center;justify-content:center;margin-top:32px}
.atlas-directory-pagination a,.atlas-directory-pagination span{padding:9px 12px;border:1px solid #dce4f0;border-radius:8px}
.atlas-directory-pagination [aria-current]{background:#2155c8;color:#fff;border-color:#2155c8}
.atlas-directory-note{font-size:12px;margin-top:30px}
.atlas-directory:has(.atlas-aggregate-cards){max-width:1320px}
.atlas-directory-entries.atlas-aggregate-cards{display:block;columns:3;column-gap:16px}
.atlas-aggregate-cards li{break-inside:avoid;margin:0 0 16px;padding:10px}
.atlas-aggregate-cards img{display:block;width:100%;height:auto;object-fit:contain;background:var(--surface-2,#eef2f7);border-radius:8px;margin-bottom:10px}
@media(max-width:1000px){.atlas-directory-entries.atlas-aggregate-cards{columns:2}}
@media(max-width:600px){.atlas-directory-entries.atlas-aggregate-cards{columns:1}}
.atlas-aggregate-cards h3{font-size:17px;line-height:1.4;margin:0}
.atlas-aggregate-answers{margin-top:32px}
.atlas-aggregate-answers article{border-top:1px solid #e0e7f2;padding:18px 0}
.atlas-aggregate-answers h3{font-size:18px;margin:0 0 10px}
@media(max-width:720px){.atlas-directory{padding:25px 0 50px}
.atlas-directory-categories,.atlas-directory-entries{grid-template-columns:1fr}
.atlas-directory-categories li,.atlas-directory-entries li{padding:15px}}
</style>"""



# K08: editorially selected collections, not automatically generated keyword pages.
# Explicit membership is rechecked against the current published catalog on every request.
AGGREGATES={
    ("industry","industrial"): {
        "route":"websites","ids":("prima-power","rosler","tekna-machines","aixtron","lumafield","vention","sandvik-coromant","kuka","arburg","igus","keyence","beckhoff","sick","ifm","mcmaster-carr","danfoss"),
        "en":("Industrial Website Design Inspiration","Explore real industrial website examples, from equipment families and engineering products to technical navigation and industrial imagery.","Compare how these sites organize equipment, specifications and application pathways. Look for evidence in original sources rather than assuming visual quality proves commercial results.","industrial website design inspiration, industrial website examples, engineering website design"),
        "zh":("工业网站设计灵感与案例","浏览真实工业官网案例，研究设备系列、工程产品、技术导航和工业影像。","比较设备分类、规格信息与应用场景入口的组织方式。设计观察不代表已验证的商业效果。","工业网站设计灵感, 工业网站设计案例, 工程网站设计"),
        "related":("/topics/automation","/insights/technical-spec-content-architecture")
    },
    ("industry","energy"): {
        "route":"websites","ids":("helion","cfs-energy","ge-vernova","schneider-electric","hitachi-energy","vestas","fluence-energy"),
        "en":("Energy Website Design Examples","Explore real energy-sector websites, including fusion, wind, grid infrastructure and energy storage.","Compare how energy companies communicate system scale, technical context and project evidence. Consult the original source for actual performance and deployment claims.","energy website design examples, energy website design inspiration, energy technology websites"),
        "zh":("能源网站设计案例与灵感","浏览聚变能源、风电、电网基础设施和储能企业的真实网站案例。","比较能源企业如何表达系统尺度、技术背景和项目证据。实际性能与部署情况以原始来源为准。","能源网站设计案例, 能源官网设计灵感, 能源科技网站"),
        "related":("/insights/vast-cinematic-engineering","/patterns/technical-evidence-boundaries")
    },
    ("module","hero"): {
        "route":"sections","ids":("vast-hero","figure-robotics-hero","skydio-hero","helion-hero","prima-power-hero","lumafield-hero","vention-hero","machina-labs-hero","fictiv-capability-hero","formlabs-applications-hero","oshcut-hero","materialise-hero"),
        "en":("B2B Hero Section Examples","Study real B2B website hero sections, including product-led imagery, capability statements and audience-specific entry points.","Compare the first-screen message, visual subject and next action. These are captured interface examples, not measured conversion experiments.","B2B hero section examples, website hero design, industrial homepage inspiration"),
        "zh":("B2B 网站首屏设计案例","研究真实 B2B 网站首屏，包括产品影像、业务能力表达与面向不同受众的入口。","比较首屏信息、视觉主体和下一步行动。截图是界面研究样本，并非转化率实验结果。","B2B首屏设计案例, 网站Hero设计, 工业首页设计灵感"),
        "related":("/insights/b2b-homepage-value-proposition","/patterns/object-first-hero")
    }

    ,("industry","additive-manufacturing"): {
        "route":"websites","ids":("formlabs","carbon3d","caracol-am","materialise","weerg","stratasys","3dsystems"),
        "en":("3D Printing Website Design Examples","Browse real additive manufacturing websites, including printer systems, materials, production services and applications.","Compare machine selection, process explanations and material navigation. Distinguish equipment vendors from production services and avoid inferring print performance from visual design.","3D printing website design examples, additive manufacturing website design, industrial 3D printing websites"),
        "zh":("3D 打印网站设计案例","浏览真实增材制造网站，研究打印设备、材料、生产服务及应用场景的组织方式。","比较设备选型、工艺解释和材料导航，区分设备厂商与生产服务，不从视觉设计推断打印性能。","3D打印网站设计案例, 增材制造网站设计, 工业3D打印网站"),
        "related":("/insights/technical-spec-content-architecture","/insights/industrial-photography-and-3d")
    },
    ("industry","logistics"): {
        "route":"websites","ids":("flexport","project44","fourkites","freightos","shipbob","terminal-industries"),
        "en":("Logistics Website Design Examples","Explore real logistics websites for freight, fulfillment, supply chain visibility and yard operations.","Compare service categories, workflow diagrams and platform explanations. A service marketplace and a visibility platform answer different buying questions; keep their entry paths distinct.","logistics website design examples, freight website design inspiration, supply chain website examples"),
        "zh":("物流网站设计案例","浏览货运、履约、供应链可视化和场站运营的真实网站案例。","比较服务分类、流程图与平台能力解释。服务交易平台与供应链可视化平台面向不同采购问题，应提供不同入口。","物流网站设计案例, 货运网站设计灵感, 供应链网站案例"),
        "related":("/patterns/service-capability-navigation","/patterns/real-interface-storytelling")
    },
    ("module","product-navigation"): {
        "route":"sections","ids":("aixtron-detail","stratasys-detail","3dsystems-detail","sandvik-product-launch","igus-product-family","tekna-machines-detail","danfoss-detail","medtronic-detail","novanta-photonics-detail"),
        "en":("B2B Product Navigation Examples","Study real product-family navigation and equipment discovery sections from B2B websites.","Compare category labels, equipment families and entry points into evaluation details. Navigation examples are distinct from a complete product detail page or a universal taxonomy.","B2B product navigation examples, product category navigation design, industrial product navigation"),
        "zh":("B2B 产品导航设计案例","研究真实 B2B 网站的产品系列导航、设备分类与产品发现模块。","比较分类命名、设备系列与评估资料入口。这些导航样本不等于完整产品详情页或通用分类规范。","B2B产品导航设计案例, 产品分类导航设计, 工业产品导航"),
        "related":("/insights/product-navigation-families","/patterns/equipment-family-system")
    }

    ,("module","product-presentation"): {
        "route":"sections","ids":("figure-robotics-detail","saronic-detail","helion-detail","vention-detail","carbon3d-detail","fluence-energy-detail","skydio-detail"),
        "en":("B2B Product Presentation Design Examples","Study how real B2B websites introduce physical products, connected systems and technical capabilities using imagery and explanatory content.","Compare the visual subject, capability explanation and relationship between hardware and software. Unlike product navigation, this collection focuses on communicating what a product is and how it works.","B2B product presentation design examples, industrial product showcase design, technical product visualization"),
        "zh":("B2B 产品展示设计案例","研究真实 B2B 网站如何通过影像与解释内容介绍实体产品、系统及技术能力。","比较视觉主体、能力解释以及软硬件关系。不同于产品导航，本专题重点研究如何说明产品是什么及其工作方式。","B2B产品展示设计案例, 工业产品展示设计, 技术产品可视化"),
        "related":("/insights/industrial-photography-and-3d","/patterns/technical-evidence-boundaries")
    },
    ("module","project-proof"): {
        "route":"sections","ids":("gensler-project-gallery","studiored-detail","ideo-detail","hatch-detail","shipbob-detail","fourkites-detail","cly-del-detail"),
        "en":("B2B Case Study and Project Proof Examples","Browse real project portfolios, client-work narratives and technical proof sections from design, engineering and business service websites.","Compare how project context, delivered work and evidence are organized. These screenshots illustrate presentation choices, not independently verified client outcomes or conversion rates.","B2B case study design examples, project portfolio website design, B2B project proof sections"),
        "zh":("B2B 案例展示与项目证据设计","浏览设计、工程和企业服务网站中的真实作品集、客户项目叙事及技术证据模块。","比较项目背景、交付工作及证据的组织方式。截图用于研究信息呈现，并不代表独立核实过的客户成果或转化率。","B2B案例展示设计, 项目作品集网页设计, B2B项目证据模块"),
        "related":("/patterns/project-proof","/patterns/case-study-structure","/insights/b2b-trust-signals")
    }
}
MIN_AGGREGATE_SOURCES=4

def aggregate_rows(parts,collection):
    from app import seo_routes as seo,locale_content
    if len(parts)!=3 or parts[0]!="directory":return []
    info=AGGREGATES.get(tuple(parts[1:]))
    if not info or not isinstance(collection,dict):return []
    route=info["route"]
    group,kind=("sites","site") if route=="websites" else ("modules","module")
    rows=collection.get(group,{})
    sites=collection.get("sites",{})
    result=[]
    sources=set()
    for slug in info["ids"]:
        item=rows.get(slug)
        if not isinstance(item,dict):continue
        if not (item.get("_paired") if "_paired" in item else all(locale_content.complete(kind,item,lang) for lang in ("en","zh"))):continue
        source=slug if route=="websites" else item.get("site_id")
        if not isinstance(source,str) or source not in sites:continue
        image=seo.content_image(route,item,collection)
        # Only packaged, decodable screenshots count toward this gallery gate.
        # CMS uploads are not assumed to be locally verified captures.
        if not image or not seo.image_dimensions(image):continue
        result.append((slug,item,image))
        sources.add(source)
    return result if len(sources)>=MIN_AGGREGATE_SOURCES else []

def aggregate_record(parts,collection):
    if not aggregate_rows(parts,collection):return None
    info=AGGREGATES[tuple(parts[1:])]
    title,desc,lead,keywords=info["zh"]
    return {"title":title,"description":desc,"lead":lead,"keywords":keywords,"path":"/"+"/".join(parts),
            "indexed":True,"kind":"directory","aggregate":True,"language":"zh"}

def aggregate_links(collection,lang):
    from app import seo_routes as seo
    links=[]
    for key,info in AGGREGATES.items():
        parts=["directory",*key]
        if aggregate_rows(parts,collection):
            links.append('<li><a href="/'+"/".join(parts)+'">'+seo.safe(info[lang][0],180)+'</a><span>'+seo.safe(info[lang][1],300)+'</span></li>')
    if not links:return ""
    heading="Design inspiration collections" if lang=="en" else "设计灵感专题集合"
    return '<section><h2>'+heading+'</h2><ul class="atlas-directory-categories">'+''.join(links)+'</ul></section>'


# K09: visible editorial answers, supported by explicitly linked published research.
# Not FAQPage rich-result markup; no AI citation or ranking guarantee.
AGGREGATE_ANSWERS=(
    (("industry","industrial"),"/insights/technical-spec-content-architecture",("What should an industrial website make easy to find?","Make product families and specifications easy to locate. Separate technical specifications, applicability and real applications, and connect navigation to evaluation information."),("工业网站应该让哪些信息容易查找？","先让产品系列和技术规格可定位，再区分参数、适用范围和实际应用，并通过导航连接评估所需资料。")),
    (("industry","industrial"),"/insights/industrial-photography-and-3d",("When should industrial website design use photography or 3D?","Photography can show physical products and application context. 3D can explain internal structures and abstract processes. Label each medium so an illustration is not mistaken for verified performance."),("工业网站设计什么时候使用实拍或 3D？","实拍适合展示实物和应用场景，3D 适合解释内部结构及抽象过程。应明确标注媒介性质，不能把示意图当作性能验证。")),
    (("industry","energy"),"/patterns/technical-evidence-boundaries",("How can energy website imagery communicate technical credibility?","Distinguish product imagery, explanations, demonstrations and public test evidence. Link technical claims to original sources and state what remains unverified."),("能源网站的影像如何表达技术可信度？","区分产品影像、原理解释、实际演示和公开测试依据。关键技术陈述应连接原始来源，并标明尚未核实的内容。")),
    (("industry","energy"),"/insights/b2b-trust-signals",("Where should trust evidence appear on an energy website?","Place relevant evidence near the claim or decision it supports. Distinguish brand endorsement, technical proof and delivery evidence rather than treating a logo or rendering as proof."),("能源网站应在哪里展示可信证据？","在相应陈述或决策位置附近展示证据，区分品牌背书、技术证明和交付证明，不把标志或效果图直接当作证明。")),
    (("module","hero"),"/insights/b2b-homepage-value-proposition",("What should a B2B hero section communicate?","Explain the business capability, intended audience and next action before expanding into vision or brand personality. Offer a clear next step without crowding every entry into the first screen."),("B2B 网站首屏应该表达什么？","先明确业务能力、目标客户和下一步行动，再展开愿景与品牌个性。提供清楚的下一步，而非将所有入口堆在首屏。")),
    (("module","hero"),"/patterns/object-first-hero",("When is a product-led hero useful?","When the physical product is the strongest visual explanation, let its proportions, texture and technical details convey identity. The image should support rather than replace an understandable message."),("什么时候适合产品主导型首屏？","当实物是最有解释力的视觉主体时，可用比例、质感和技术细节表达品牌特征。影像应辅助清晰的信息，而不是取代信息。")),
    (("industry","additive-manufacturing"),"/insights/technical-spec-content-architecture",("What should a 3D printing website explain before detailed specifications?","Help visitors locate the machine or process family, then distinguish supported materials, applicable conditions and technical specifications. Link to original data rather than treating a gallery as product verification."),("3D 打印网站应先解释哪些内容？","先帮助用户找到设备或工艺系列，再区分支持材料、适用条件与技术规格。需要核对原始技术资料，而不能把案例截图当成产品验证。")),
    (("industry","additive-manufacturing"),"/insights/industrial-photography-and-3d",("How can 3D printing websites use product imagery?","Use photography to establish the physical machine and produced objects, and labeled illustrations to explain internal processes. Avoid presenting an illustrative render as evidence of a print result."),("3D 打印网站如何使用产品影像？","用实拍展示设备及成品，用明确标注的示意图解释内部工艺，避免将示意渲染误作实际打印结果。")),
    (("industry","logistics"),"/patterns/service-capability-navigation",("How should a logistics website organize service navigation?","Separate the service categories and their intended tasks. Explain which part of the shipment or fulfillment journey each service addresses before directing visitors to more detailed information."),("物流网站如何组织服务导航？","区分服务类别及对应任务，先解释各服务覆盖运输或履约流程的哪个环节，再引导用户查看详细资料。")),
    (("industry","logistics"),"/patterns/real-interface-storytelling",("When are software interface previews helpful on logistics websites?","When an interface explains how an operational task is performed, show it in context. Label illustrative screens and do not infer service performance from a product preview."),("物流网站什么时候适合展示软件界面？","当界面能解释运营任务如何完成时，将其放在实际使用情境中展示。标注示意界面，不从产品预览推断服务绩效。")),
    (("module","product-navigation"),"/insights/product-navigation-families",("What makes a B2B product navigation example useful?","A useful example shows how visitors find a product family and move toward evaluation details. Compare category names, the available entry points and whether the next step is clear."),("什么样的 B2B 产品导航案例值得参考？","观察用户如何找到产品系列并继续进入评估资料，比较分类命名、可用入口及下一步是否清晰。")),
    (("module","product-navigation"),"/patterns/equipment-family-system",("How can equipment families be presented in navigation?","Organize the range around understandable product families and their relationships. Use consistent labels and links that lead to more specific information rather than relying on imagery alone."),("设备系列如何在导航中展示？","按可理解的产品系列及其关系组织设备范围，保持命名和跳转逻辑一致，不仅依靠图片传递分类信息。")),
    (("module","product-presentation"),"/insights/industrial-photography-and-3d",("How should a B2B website introduce a complex product visually?","Use product photography to show real hardware and labeled illustrations to explain internal structures. Keep the purpose and operating context clear before adding visual detail."),("B2B 网站如何用视觉介绍复杂产品？","用实拍展示真实设备，用明确标注的示意图解释内部结构。先讲清产品用途与使用情境，再增加视觉细节。")),
    (("module","product-presentation"),"/patterns/technical-evidence-boundaries",("How can product visuals support technical claims?","Separate illustrative renders, demonstrations and verifiable technical evidence. Link claims to original documentation and explain what each visual does and does not establish."),("产品影像如何支持技术陈述？","区分示意渲染、实际演示与可核实的技术证据，将关键陈述链接至原始资料，并说明影像能够证明和不能证明的内容。")),
    (("module","project-proof"),"/patterns/case-study-structure",("What information should a B2B case study section include?","Explain the client context, the work performed and the supporting evidence. Distinguish reported outcomes from visual examples, and give visitors a route to the full project study."),("B2B 案例展示模块应该包含哪些信息？","说明客户背景、实际工作和支持证据。区分报告成果与视觉示例，并为访客提供完整项目研究入口。")),
    (("module","project-proof"),"/patterns/project-proof",("How should a website present project proof?","Select relevant work and describe the specific capability each example demonstrates. Use photographs and concise labels to make the evidence easier to understand without inventing outcomes."),("网站如何呈现项目证据？","选择相关作品，说明每个项目体现的具体能力。用照片与精简说明帮助理解证据，不虚构项目成果。")),
)

def paired_research(path,collection,lang):
    from app import locale_content
    parts=path.strip("/").split("/")
    if len(parts)!=2:return None
    groups={"insights":("articles","article"),"patterns":("patterns","pattern")}
    if parts[0] not in groups:return None
    group,kind=groups[parts[0]]
    item=collection.get(group,{}).get(parts[1])
    if not isinstance(item,dict):return None
    if not (item.get("_paired") if "_paired" in item else all(locale_content.complete(kind,item,l) for l in ("en","zh"))):return None
    return item.get("title") or path

def aggregate_answers(parts,collection,lang):
    from app import seo_routes as seo
    items=[]
    for key,path,en,zh in AGGREGATE_ANSWERS:
        if key!=tuple(parts[1:]):continue
        title=paired_research(path,collection,lang)
        if not title:continue
        q,a=en if lang=="en" else zh
        items.append('<article><h3>'+seo.safe(q,220)+'</h3>'+seo._paragraph(a,500)
                     +'<p><a href="'+path+'">'+("Related study: " if lang=="en" else "研究依据：")+seo.safe(title,180)+'</a></p></article>')
    if not items:return ""
    return '<section class="atlas-aggregate-answers"><h2>'+("Design questions and answers" if lang=="en" else "设计问题与解答")+'</h2>'+''.join(items)+'</section>'

def aggregate_llms(collection,lang,origin):
    prefix="" if lang=="en" else "/zh"
    return ["- ["+info[lang][0]+"]("+origin+prefix+"/directory/"+"/".join(key)+") — "+info[lang][1]
            for key,info in AGGREGATES.items() if aggregate_rows(["directory",*key],collection)]

def aggregate_link_map(collection):
    result={}
    for key,info in AGGREGATES.items():
        rows=aggregate_rows(["directory",*key],collection)
        if not rows:continue
        target="/directory/"+"/".join(key)
        link={"path":target,"en":info["en"][0],"zh":info["zh"][0],"count":len(rows),"image":rows[0][2]}
        paths=set(info["related"])|{source for k,source,_,_ in AGGREGATE_ANSWERS if k==key}
        paths.update("/"+info["route"]+"/"+slug for slug,_,_ in rows)
        paths.add("/"+info["route"])
        paths.add("/")
        for path in sorted(paths):result.setdefault(path,[]).append(link)
    return result

def aggregate_backlinks(path,collection,lang):
    from app import seo_routes as seo
    links=aggregate_link_map(collection).get(path,[])
    if not links:return ""
    return '<section><h2>'+("Explore related design collections" if lang=="en" else "探索相关设计案例集合")+'</h2><ul>'+''.join('<li><a href="'+link["path"]+'">'+seo.safe(link[lang],180)+'</a></li>' for link in links)+'</ul></section>'

def aggregate_prerender(parts,record,collection):
    from app import seo_routes as seo
    info=AGGREGATES[tuple(parts[1:])]
    route=info["route"]
    en=record.get("language")=="en"
    cards=[]
    for slug,item,image in aggregate_rows(parts,collection):
        name=item.get("name" if route=="websites" else "title") or slug
        desc=item.get("summary") or item.get("lesson") or ""
        cards.append('<li><a href="/'+route+'/'+slug+'"><img src="'+seo.safe(image,550)+'" alt="'+seo.safe(name,200)+'" loading="lazy"><h3>'+seo.safe(name,180)+'</h3></a>'+seo._paragraph(desc,250)+'</li>')
    related=[]
    for path in info["related"]:
        rec=seo.seo_record(path,collection,{})
        if rec and rec.get("indexed"):
            label=rec["title"]
            if en and path.startswith("/topics/"):
                from app import seo_standalone_locale
                label=seo_standalone_locale.record_en(rec,collection)["title"]
            related.append('<li><a href="'+path+'">'+seo.safe(label,180)+'</a></li>')
    heading="Real design references" if en else "真实设计参考"
    return ('<div class="shell atlas-directory"><div class="atlas-directory-intro"><p class="atlas-directory-eyebrow">DESIGN INSPIRATION / B2B ATLAS</p>'
            '<h1>'+seo.safe(record["title"],220)+'</h1>'+seo._paragraph(record["description"],300)+seo._paragraph(record["lead"],400)
            +'<p><a href="/directory">'+("Public resource index" if en else "全部公开资源索引")+'</a> · <a href="/'+route+'">'+("Browse all references" if en else "浏览全部参考")+'</a></p></div>'
            +'<section><h2>'+heading+'</h2><ul class="atlas-directory-entries atlas-aggregate-cards">'+''.join(cards)+'</ul></section>'
            +('<section><h2>'+("Related research" if en else "相关研究")+'</h2><ul>'+''.join(related)+'</ul></section>' if related else "")
            +aggregate_answers(parts,collection,"en" if en else "zh")
            +aggregate_links(collection,"en" if en else "zh")+'</div>')


def entries(collection,kind):
    """Only valid slugs in the published catalog, sorted consistently."""
    from app import seo_routes as seo
    rows=collection.get(KINDS[kind][0],{}) if isinstance(collection,dict) else {}
    if not isinstance(rows,dict):return []
    valid=[(slug,item) for slug,item in rows.items()
           if isinstance(slug,str) and seo._SLUG.fullmatch(slug) and isinstance(item,dict)]
    return sorted(valid,key=lambda pair:(
        str(pair[1].get("_directory_sort") or (pair[1].get("name") if kind=="websites" else pair[1].get("title")) or "").casefold(),pair[0]))


def page_count(collection,kind):
    return max(1,math.ceil(len(entries(collection,kind))/PAGE_SIZE))


def record(parts,collection):
    if parts==["directory"]:
        return {"title":"全部公开研究资源索引",
                "description":"按栏目和页码查找 B2B Atlas 已发布的网站案例、页面模块、设计模式与研究文章。",
                "path":"/directory","indexed":True,"kind":"directory"}
    if len(parts)==3 and parts[0]=="directory" and tuple(parts[1:]) in AGGREGATES:
        return aggregate_record(parts,collection)
    if len(parts)!=3 or parts[0]!="directory" or parts[1] not in KINDS:
        return None
    kind,n=parts[1],parts[2]
    if not re.fullmatch(r"[1-9][0-9]{0,5}",n):return None
    if int(n)>page_count(collection,kind):return None
    title=KINDS[kind][1]
    return {"title":title+" · 公开资源目录 · 第 "+n+" 页",
            "description":"浏览已发布的"+title+"；当前为第 "+n+" 页，共 "+str(page_count(collection,kind))+" 页。每条资料可打开独立研究页面。",
            "path":"/directory/"+kind+"/"+n,"indexed":True,"kind":"directory"}


def sitemap_entries(collection):
    yield "/directory",None
    for key in AGGREGATES:
        parts=["directory",*key]
        if aggregate_rows(parts,collection):yield "/"+"/".join(parts),None
    for kind in KINDS:
        for page in range(1,page_count(collection,kind)+1):
            yield "/directory/"+kind+"/"+str(page),None


def prerender(path,record,collection):
    from app import seo_routes as seo
    parts=[part for part in path.strip("/").split("/") if part]
    if record.get("aggregate"):return aggregate_prerender(parts,record,collection)
    intro=('<div class="shell atlas-directory"><div class="atlas-directory-intro">'
           '<p class="atlas-directory-eyebrow">PUBLIC RESOURCE INDEX / B2B ATLAS</p>'
           '<h1>'+seo.safe(record["title"],220)+'</h1>'
           '<p>'+seo.safe(record["description"],300)+'</p>'
           '<p><a href="/">首页</a> / <a href="/directory">全部公开资源索引</a></p></div>')
    if len(parts)==1:
        groups=[]
        for kind,(_key,label) in KINDS.items():
            rows=entries(collection,kind)
            groups.append('<li><a href="/directory/'+kind+'/1">'+seo.safe(label,120)+'</a>'
                          '<span>'+str(len(rows))+' 条已发布资源 · '+str(page_count(collection,kind))+' 页</span></li>')
        return (intro+'<section><h2>按栏目浏览</h2><ul class="atlas-directory-categories">'
                +''.join(groups)+'</ul></section>'+aggregate_links(collection,record.get("language","zh"))+'<p class="atlas-directory-note">'
                '此目录仅收录正式发布的公开资料，不包括审核中的草稿和个人内容。</p></div>')
    kind,page=parts[1],int(parts[2])
    rows=entries(collection,kind)
    selected=rows[(page-1)*PAGE_SIZE:page*PAGE_SIZE]
    total=page_count(collection,kind)
    pagination=['<nav class="atlas-directory-pagination" aria-label="资源目录分页">']
    if page>1:
        pagination.append('<a rel="prev" href="/directory/'+kind+'/'+str(page-1)+'">← 上一页</a>')
    for p in range(1,total+1):
        pagination.append('<span aria-current="page">'+str(p)+'</span>' if p==page
                          else '<a href="/directory/'+kind+'/'+str(p)+'">'+str(p)+'</a>')
    if page<total:
        pagination.append('<a rel="next" href="/directory/'+kind+'/'+str(page+1)+'">下一页 →</a>')
    pagination.append('</nav>')
    return (intro+'<p class="atlas-directory-count">共 '+str(len(rows))+' 条已发布资料 · 第 '
            +str(page)+' / '+str(total)+' 页</p><ul class="atlas-directory-entries">'
            +''.join(seo._record_link(kind,slug,item) for slug,item in selected)
            +'</ul>'+''.join(pagination)
            +'<p class="atlas-directory-note">目录仅包含公开发布的资源；可从标题进入完整研究页面。</p></div>')
