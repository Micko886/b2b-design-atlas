"""V69: editorial industry topic landing pages backed by approved public studies.

No keyword-driven page factory. Only individually authored, source-backed
topics appear while their flagship study AND cited website remain published.
"""
from __future__ import annotations

TOPICS={
    "manufacturing":{
        "article":"industry-manufacturing-web-experience",
        "name":"制造业",
        "title":"制造业网站设计案例与询价路径研究",
        "description":"通过真实制造业网站案例，研究加工能力、技术约束、质量证据与 RFQ 询价流程的信息组织。",
        "lead":"制造业官网不只是设备展示册。工程团队关心工艺、材料、公差与质量，采购团队还需要报价步骤、交期说明以及可核对的服务边界。",
        "questions":["客户能否快速确认工艺与材料是否适配？","报价前需准备的文件和规格是否明确？","验证材料能否对应具体生产能力与业务场景？"]
    },
    "robotics":{
        "article":"industry-robotics-web-experience",
        "name":"机器人",
        "title":"机器人网站设计案例与能力证据研究",
        "description":"浏览真实机器人网站案例，研究产品演示、能力边界、应用任务以及硬件与软件信息的组织方式。",
        "lead":"机器人官网常以动态演示抓住注意力，但视频展示的动作、已公开的产品能力与实际部署条件并不等价。阅读网站时应同时寻找场景边界和出处。",
        "questions":["演示对应的任务条件和适用边界是否清晰？","硬件、软件、场景与部署信息能否互相印证？","视觉表达是否区分演示与可核验事实？"]
    },
    "automation":{
        "article":"industry-automation-web-experience",
        "name":"工业自动化",
        "title":"工业自动化网站设计与设备选型研究",
        "description":"通过工业自动化网站案例，研究设备选型、工程任务、系统架构以及集成部署信息的浏览路径。",
        "lead":"自动化设备的选型可能从型号、系统兼容性或目标任务开始。有效的网站结构应让不同角色找到同一个方案的组成关系，而非只看到漂亮的产品图。",
        "questions":["能否按设备、应用任务与系统架构进入？","产品规格、兼容性及集成步骤是否可交叉查找？","方案说明是否明确来源与适用边界？"]
    }
    ,"semiconductor":{
    "article": "industry-semiconductor-web-experience",
    "name": "半导体设备",
    "title": "半导体设备网站设计案例与技术信息研究",
    "description": "通过 ASML 和 Lam Research 的真实案例，研究技术首屏、设备产品组合及工程信息的组织方式。",
    "lead": "半导体设备官网需要在技术视觉与专业信息之间建立连接。访客既需要理解设备属于哪个技术领域，也需要找到可进一步核对的产品和技术资料。",
    "questions": [
        "技术首屏是否清楚解释设备所属领域？",
        "产品组合能否支持已知型号和探索式查找？",
        "技术视觉与可核验工程资料是否明确区分？"
    ]
},
    "engineering-software": {
        "article": "industry-engineering-software-web-experience",
        "name": "工业工程软件",
        "title": "工业工程软件网站设计与软件评估体验",
        "description": "以 PTC Creo 的真实案例为基础，研究工程软件首屏、试用与购买入口、版本资料和评估路径。",
        "lead": "工程软件不是单纯展示功能的消费品。设计需要让工程师理解软件用途、评估方式和实施条件，也要让采购人员找到商业信息。",
        "questions": [
            "首屏是否明确软件适用的工程任务？",
            "试用和购买是否具有清晰的独立路径？",
            "评估条件、版本资料和支持资源是否容易查找？"
        ]
    },
    "energy-technology": {
        "article": "industry-energy-technology-web-experience",
        "name": "新能源技术",
        "title": "新能源与储能网站设计研究",
        "description": "以 ESS 储能解决方案页为真实案例，研究设备摄影、方案介绍、应用信息与专家咨询入口。",
        "lead": "储能等新能源技术网站需要连接可见设备、业务场景和后续技术核对。品牌表达应帮助访客理解方案范围，而不是用视觉代替性能证据。",
        "questions": [
            "设备摄影是否说明方案所属的技术语境？",
            "方案介绍能否帮助访客定位需要核对的信息？",
            "咨询入口是否区分一般了解和技术评估？"
        ]
    },
    "additive-manufacturing": {
        "article": "industry-additive-manufacturing-web-experience",
        "name": "工业3D打印",
        "title": "工业3D打印网站设计案例与设备选择研究",
        "description": "以 Formlabs 专业打印机目录为真实案例，研究设备卡片、型号查找和购买与详情的双路径。",
        "lead": "增材制造设备目录应帮助访客先理解产品系列，再核对材料、工艺、适用范围与采购条件。",
        "questions": [
            "设备卡片能否清楚识别型号？",
            "购买与了解详情是否有独立入口？",
            "材料、工艺和设备适用条件是否容易核对？"
        ]
    },
    "metrology": {
        "article": "industry-metrology-web-experience",
        "name": "工业检测与测量",
        "title": "工业检测与测量网站设计及产品导航研究",
        "description": "以 Mitutoyo 的产品与解决方案页为真实案例，研究实测场景、设备分类和测量资料查找。",
        "lead": "精密测量网站需要将测量任务、设备系列与可核对的技术条件连接起来，而不是仅展示仪器外观。",
        "questions": [
            "场景摄影能否说明测量任务？",
            "产品分组能否帮助不同用户定位设备？",
            "精度、量程及适用条件是否有正式依据？"
        ]
    },
    "industrial-materials-components": {
        "article": "industry-industrial-materials-components-web-experience",
        "name": "工业材料与元器件",
        "title": "工业材料与元器件网站设计案例研究",
        "description": "对照 Hexcel 的碳纤维材质首屏与 Parker 的元器件分类目录，研究材料叙事与结构化产品查找。",
        "lead": "材料产品往往需要解释抽象的物理形态，而元器件采购通常需要清晰的分类、料号和技术资料。两类信息任务需要不同的视觉策略。",
        "questions": [
            "材质视觉是否清楚传递产品身份？",
            "料号搜索与分类入口是否容易定位？",
            "可见设计与产品性能是否明确区分？"
        ]
    },
    "aerospace-advanced-manufacturing": {
        "article": "industry-aerospace-advanced-manufacturing-web-experience",
        "name": "航空航天与先进制造",
        "title": "航空航天与先进制造网站设计研究",
        "description": "以 Varda 的先进制造平台页面为真实案例，研究陌生技术的分屏叙事、视觉语境与进一步探索路径。",
        "lead": "先进制造网站需要解释陌生的技术概念、业务对象和应用语境，让视觉叙事与可核验资料之间形成清晰连接。",
        "questions": [
            "首屏能否让访客识别平台的业务对象？",
            "概念图像与真实业务说明是否有明确关系？",
            "访客能否进一步了解应用和资料来源？"
        ]
    }
}
# V83: individually selected supporting studies; not keyword-generated pages.
SUPPORTING_STUDIES={
    "manufacturing":("industrial-rfq-journey","technical-spec-content-architecture",
                     "b2b-trust-signals","industrial-technical-download-center"),
    "robotics":("industrial-photography-and-3d","vast-cinematic-engineering",
                "sections-as-research-unit"),
    "automation":("product-navigation-families","technical-spec-content-architecture",
                  "website-to-pattern-workflow","industrial-technical-download-center",
                  "industrial-product-model-comparison"),
}

REFERENCE_TYPES={
    "website":("sites","websites","网站案例"),
    "module":("modules","sections","页面模块"),
    "pattern":("patterns","patterns","设计模式"),
    "article":("articles","insights","延伸研究")
}
STYLE="""<style id="atlas-topics-style">
.atlas-topics{max-width:1100px;padding:48px 0 85px}
.atlas-topics a{color:#2355cc;text-decoration:none}
.atlas-topics a:hover{text-decoration:underline}
.atlas-topics .topics-kicker{font-size:11px;font-weight:800;letter-spacing:.14em;color:#2759cb;margin:0 0 10px}
.atlas-topics .topics-breadcrumb{font-size:12px;margin:0 0 26px;color:#8290a7}
.atlas-topics h1{font-size:clamp(32px,4vw,50px);letter-spacing:-.05em;line-height:1.16;margin:0 0 18px}
.atlas-topics .topics-lead{font-size:17px;line-height:1.85;color:#485874;max-width:850px;margin:0 0 30px}
.atlas-topics h2{font-size:22px;letter-spacing:-.025em;margin:0 0 18px}
.atlas-topics h3{font-size:16px;margin:0 0 10px;line-height:1.5}
.atlas-topics section{padding:27px 0;border-top:1px solid #e0e7f1}
.atlas-topics p,.atlas-topics li{line-height:1.75;color:#59677e}
.atlas-topics .topics-cards{padding:0;list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}
.atlas-topics .topics-cards>li{border:1px solid #dde6f4;border-radius:13px;background:#fff;padding:20px}
.atlas-topics .topics-cards strong{font-size:17px;display:block;margin:0 0 12px;color:#1e3a70}
.atlas-topics .topics-cards p{font-size:13px;margin:8px 0 0}
.atlas-topics .topics-feature{background:#f3f6fc;border-radius:14px;padding:22px;margin:14px 0 0}
.atlas-topics .topics-feature a{font-weight:750}
.atlas-topics .topics-feature p{margin:8px 0 0}
.atlas-topics .topics-questions{padding-left:23px;margin:8px 0 0}
.atlas-topics .topics-related{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 28px;padding-left:20px}
.atlas-topics .topics-note{font-size:13px;margin-top:22px}
@media(max-width:730px){.atlas-topics{padding:28px 0 54px}
.atlas-topics .topics-cards,.atlas-topics .topics-related{grid-template-columns:1fr}
.atlas-topics .topics-cards>li{padding:17px}.atlas-topics .topics-lead{font-size:15px}}
</style>"""


def study(collection,slug):
    """Require verifiable existing article plus one cited published website."""
    info=TOPICS.get(slug)
    if not info or not isinstance(collection,dict):return None
    articles=collection.get("articles",{})
    if not isinstance(articles,dict):return None
    a=articles.get(info["article"])
    if not isinstance(a,dict) or a.get("industry_topic")!=slug or not str(a.get("title") or "").strip():
        return None
    refs=references(collection,a)
    if not any(kind=="website" for kind,_,_ in refs):return None
    if len(refs)<2:return None
    return a


def references(collection,article):
    """Only explicit article citations resolved within approved public maps."""
    from app import seo_routes
    matches=[]
    used=set()
    raw=article.get("references",[]) if isinstance(article,dict) else []
    for ref in raw if isinstance(raw,list) else []:
        if not isinstance(ref,(list,tuple)) or len(ref)!=2:continue
        kind,slug=ref
        if not isinstance(kind,str) or kind not in REFERENCE_TYPES or not isinstance(slug,str) or not seo_routes._SLUG.fullmatch(slug):
            continue
        key,route,_label=REFERENCE_TYPES[kind]
        item=collection.get(key,{}) if isinstance(collection,dict) else {}
        item=item.get(slug) if isinstance(item,dict) else None
        if not isinstance(item,dict) or (kind,slug) in used:continue
        name=item.get("name") if kind=="website" else item.get("title")
        if not isinstance(name,str) or not name.strip():continue
        used.add((kind,slug))
        matches.append((kind,slug,item))
    return matches


def live_topics(collection):
    return [(slug,info) for slug,info in TOPICS.items() if study(collection,slug) is not None]


def record(parts,collection):
    if parts==["topics"]:
        if not live_topics(collection):return None
        return {"title":"B2B 行业网站研究专题",
                "description":"通过有公开案例和引用依据的行业研究专题，探索网站信息架构、技术视觉、信任证据和转化路径。",
                "path":"/topics","indexed":True,"kind":"topic"}
    if len(parts)!=2 or parts[0]!="topics":return None
    slug=parts[1]
    a=study(collection,slug)
    if a is None:return None
    info=TOPICS[slug]
    return {"title":info["title"],"description":info["description"],
            "path":"/topics/"+slug,"indexed":True,"kind":"topic",
            "keywords":{"manufacturing":"制造业网站设计案例, 制造业官网, RFQ询价, 加工能力","robotics":"机器人网站设计案例, 产品演示, 能力边界, 机器人官网","automation":"工业自动化网站设计, 设备选型, 系统架构, 系统集成","semiconductor":"半导体设备网站设计, 半导体官网, 技术视觉, 产品组合","engineering-software":"工业工程软件网站设计, CAD 官网, 软件试用 UX, B2B 软件评估","energy-technology":"新能源网站设计, 储能官网设计, 工业设备摄影, 解决方案 UX","additive-manufacturing":"工业3D打印网站设计, 增材制造官网, 产品卡片, 设备选型","metrology":"工业测量网站设计, 精密测量设备官网, 产品导航, 检测设备 UX","industrial-materials-components":"工业材料网站设计, 元器件官网设计, 碳纤维, 料号搜索, B2B 产品目录","aerospace-advanced-manufacturing":"航空航天网站设计, 先进制造官网, 技术品牌叙事, 工业平台 UX"}[slug],
            "topic":slug}


def sitemap_entries(collection):
    current=live_topics(collection)
    if current:
        yield "/topics",None
        for slug,_ in current:
            yield "/topics/"+slug,None


def _links(collection,article):
    result=[]
    refs=references(collection,article)
    topic=article.get("industry_topic")
    if isinstance(topic,str) and topic in SUPPORTING_STUDIES:
        extra={"references":[["article",slug] for slug in SUPPORTING_STUDIES[topic]]}
        used={(kind,slug) for kind,slug,_ in refs}
        refs.extend(ref for ref in references(collection,extra)
                    if (ref[0],ref[1]) not in used)
    for kind,slug,item in refs:
        _key,route,label=REFERENCE_TYPES[kind]
        title=item.get("name") if kind=="website" else item.get("title")
        description=item.get("summary") or item.get("question") or item.get("lesson") or item.get("subtitle")
        result.append({"kind":kind,"path":"/"+route+"/"+slug,"name":title,
                       "label":label,"description":description or ""})
    return result


def schema(record,collection,origin):
    """CollectionPage with real linked ItemList, not invented reviews/results."""
    from app import seo_routes
    path=record["path"]
    data={"@context":"https://schema.org","@type":"CollectionPage",
          "name":record["title"],"url":origin+path,
          "description":record["description"],"inLanguage":"zh-CN"}
    if record.get("keywords"):data["keywords"]=record["keywords"]
    if path=="/topics":
        links=[{"name":info["title"],"path":"/topics/"+slug} for slug,info in live_topics(collection)]
    else:
        article=study(collection,record["topic"])
        links=([{"name":article["title"],"path":"/insights/"+TOPICS[record["topic"]]["article"]}]
               +_links(collection,article))
    data["mainEntity"]={"@type":"ItemList","itemListElement":[
        {"@type":"ListItem","position":i,"name":link["name"],"url":origin+link["path"]}
        for i,link in enumerate(links[:30],1)]}
    data["breadcrumb"]={"@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"首页","item":origin+"/"},
        {"@type":"ListItem","position":2,"name":"行业研究专题","item":origin+"/topics"}
    ]+([{"@type":"ListItem","position":3,"name":record["title"],"item":origin+path}]
       if path!="/topics" else [])}
    return data


def prerender(path,record,collection):
    """Readable HTML without JS, based on explicit, published research links."""
    from app import seo_routes as seo
    if path=="/topics":
        cards=[]
        for slug,info in live_topics(collection):
            article=study(collection,slug)
            links=_links(collection,article)
            count=sum(link["kind"]=="website" for link in links)
            studies=1+sum(link["kind"]=="article" for link in links)
            cards.append('<li><strong>'+seo.safe(info["name"])+'</strong>'
                         '<h2><a href="/topics/'+slug+'">'+seo.safe(info["title"])+'</a></h2>'
                         '<p>'+seo.safe(info["description"],300)+'</p>'
                         '<p>'+str(count)+' 个已发布来源案例 · '+str(studies)+' 篇研究文章</p></li>')
        return ('<div class="shell atlas-topics" aria-label="行业专题">'
                '<p class="topics-kicker">INDUSTRY / RESEARCH</p>'
                '<p class="topics-breadcrumb"><a href="/">首页</a> / 行业专题</p>'
                '<h1>'+seo.safe(record["title"])+'</h1>'
                '<p class="topics-lead">'+seo.safe(record["description"])+'</p>'
                '<section><h2>按真实案例进入行业研究</h2><ul class="topics-cards">'
                +''.join(cards)+'</ul></section>'
                +'<p class="topics-note"><a href="/methodology">研究方法与引用说明</a> · <a href="/directory">全部公开资源目录</a></p></div>')
    slug=record["topic"]
    info=TOPICS[slug]
    article=study(collection,slug)
    from app import seo_directory
    related_collections=seo_directory.aggregate_backlinks(path,collection,"en" if record.get("title")!=info["title"] else "zh")
    refs=_links(collection,article)
    grouped=[]
    for kind,(_key,_route,label) in REFERENCE_TYPES.items():
        related=[ref for ref in refs if ref["kind"]==kind]
        if not related:continue
        grouped.append('<section><h2>'+seo.safe(label)+'</h2><ul class="topics-cards">'
                       +''.join('<li><h3><a href="'+ref["path"]+'">'+seo.safe(ref["name"],200)+'</a></h3>'
                                +('<p>'+seo.safe(ref["description"],280)+'</p>' if ref["description"] else '')
                                +'</li>' for ref in related[:12])+'</ul></section>')
    conclusions=article.get("takeaways",[])
    conclusions=conclusions if isinstance(conclusions,list) else []
    takeaways=''.join('<li>'+seo.safe(v,450)+'</li>' for v in conclusions[:6] if isinstance(v,str) and v.strip())
    questions=''.join('<li>'+seo.safe(v,220)+'</li>' for v in info["questions"])
    siblings=''.join('<li><a href="/topics/'+s+'">'+seo.safe(data["name"])+'</a></li>'
                     for s,data in live_topics(collection) if s!=slug)
    return ('<div class="shell atlas-topics" aria-label="行业研究">'
            '<p class="topics-kicker">INDUSTRY / RESEARCH</p>'
            '<p class="topics-breadcrumb"><a href="/">首页</a> / <a href="/topics">行业专题</a> / '+seo.safe(info["name"])+'</p>'
            '<h1>'+seo.safe(info["title"],210)+'</h1>'
            '<p class="topics-lead">'+seo.safe(info["lead"],480)+'</p>'
            '<section><h2>研究关注的问题</h2><ol class="topics-questions">'+questions+'</ol></section>'
            '<section><h2>完整行业研究</h2><div class="topics-feature">'
            '<h3><a href="/insights/'+info["article"]+'">'+seo.safe(article["title"],210)+'</a></h3>'
            '<p>'+seo.safe(article.get("seo_description") or article.get("subtitle") or "",480)+'</p>'
            '</div></section>'
            +('<section><h2>研究结论与观察</h2><ul>'+takeaways+'</ul></section>' if takeaways else '')
            +''.join(grouped)
            +related_collections
            +('<section><h2>其他行业专题</h2><ul class="topics-related">'+siblings+'</ul></section>' if siblings else '')
            +'<p class="topics-note">第三方产品能力和商业表现需以原始来源为准。'
            '<a href="/methodology">阅读研究方法与引用说明</a>。</p>'
            '</div>')
