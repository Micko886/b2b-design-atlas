"""English standalone research pages; preserve source-linked catalog data and stable paging."""
import re,html
LABELS={
  "B2B 行业网站研究专题": "B2B industry website research topics",
  "按制造业、机器人和工业自动化三个有公开案例和引用依据的研究专题，探索网站信息架构、信任证据和转化路径。": "Explore information architecture, trust evidence and conversion paths through three source-backed research topics: manufacturing, robotics and industrial automation.",
  "行业专题": "Industry topics",
  "行业研究": "Industry research",
  "首页": "Home",
  "行业研究专题": "Industry research topics",
  "按真实案例进入行业研究": "Explore industry research through real cases",
  "研究方法与引用说明": "Research methodology and citations",
  "全部公开资源目录": "Full public resource directory",
  "网站案例": "Website studies",
  "页面模块": "Interface sections",
  "设计模式": "Design patterns",
  "延伸研究": "Further research",
  "研究关注的问题": "Research questions",
  "完整行业研究": "Full industry study",
  "研究结论与观察": "Findings and observations",
  "其他行业专题": "Other industry topics",
  "第三方产品能力和商业表现需以原始来源为准。": "Consult original sources for third-party product capabilities and business performance. ",
  "阅读研究方法与引用说明": "Read the research methodology and citations",
  "全部公开研究资源索引": "Public research resource index",
  "按栏目和页码查找 B2BVisly 已发布的网站案例、页面模块、设计模式与研究文章。": "Browse B2BVisly's published website studies, interface sections, design patterns and research articles by category and page.",
  "全部公开资源索引": "Public resource index",
  "研究文章": "Research articles",
  "按栏目浏览": "Browse by category",
  "此目录仅收录正式发布的公开资料，不包括审核中的草稿和个人内容。": "This directory contains published public resources only, not drafts or personal content.",
  "资源目录分页": "Resource directory pagination",
  "← 上一页": "← Previous page",
  "下一页 →": "Next page →",
  "目录仅包含公开发布的资源；可从标题进入完整研究页面。": "The directory includes only published resources. Open any title for the full study.",
  "制造业": "Manufacturing",
  "制造业网站设计案例与询价路径研究": "Manufacturing Website Design Examples and RFQ Research",
  "通过真实制造业网站案例，研究加工能力、技术约束、质量证据与 RFQ 询价流程的信息组织。": "Explore real manufacturing website design examples and study how process capabilities, technical constraints, quality evidence and RFQ workflows are presented.",
  "制造业官网不只是设备展示册。工程团队关心工艺、材料、公差与质量，采购团队还需要报价步骤、交期说明以及可核对的服务边界。": "A manufacturing website is more than a machinery catalogue. Engineers need process, material, tolerance and quality information; buyers also need quotation steps, lead-time context and verifiable service boundaries.",
  "客户能否快速确认工艺与材料是否适配？": "Can buyers quickly determine whether a process and material are suitable?",
  "报价前需准备的文件和规格是否明确？": "Are the files and specifications required for a quotation clear?",
  "验证材料能否对应具体生产能力与业务场景？": "Does evidence correspond to specific production capabilities and business tasks?",
  "机器人": "Robotics",
  "机器人网站设计案例与能力证据研究": "Robotics Website Design Examples and Capability Evidence",
  "浏览真实机器人网站案例，研究产品演示、能力边界、应用任务以及硬件与软件信息的组织方式。": "Explore real robotics website design examples and study product demonstrations, capability boundaries, application tasks and hardware and software information.",
  "机器人官网常以动态演示抓住注意力，但视频展示的动作、已公开的产品能力与实际部署条件并不等价。阅读网站时应同时寻找场景边界和出处。": "Robotics websites often attract attention through dynamic demonstrations, but demonstrated actions, published product capabilities and actual deployment conditions are not equivalent. Look for context, limitations and sources.",
  "演示对应的任务条件和适用边界是否清晰？": "Are the task conditions and applicability boundaries of demonstrations clear?",
  "硬件、软件、场景与部署信息能否互相印证？": "Do hardware, software, applications and deployment information corroborate one another?",
  "视觉表达是否区分演示与可核验事实？": "Does the visual narrative distinguish demonstrations from verifiable facts?",
  "工业自动化": "Industrial automation",
  "工业自动化网站设计与设备选型研究": "Industrial Automation Website Design and Equipment Selection",
  "通过工业自动化网站案例，研究设备选型、工程任务、系统架构以及集成部署信息的浏览路径。": "Study industrial automation website design through real cases, focusing on equipment selection, engineering tasks, system architecture and integration information.",
  "自动化设备的选型可能从型号、系统兼容性或目标任务开始。有效的网站结构应让不同角色找到同一个方案的组成关系，而非只看到漂亮的产品图。": "Automation equipment selection may begin with a model, system compatibility or a target task. A useful website helps different roles understand the same solution's components and relationships rather than merely displaying attractive products.",
  "能否按设备、应用任务与系统架构进入？": "Can visitors start with equipment, application tasks or system architecture?",
  "产品规格、兼容性及集成步骤是否可交叉查找？": "Can specifications, compatibility and integration steps be cross-referenced?",
  "方案说明是否明确来源与适用边界？": "Do solution explanations identify sources and applicability boundaries?",
  "了解 B2BVisly 如何展示第三方网站截图、文章来源、编辑观察及资料的验证边界。": "Learn how B2BVisly presents third-party website captures, article sources, editorial observations and the limits of verification.",
  "B2BVisly 整理公开 B2B 网站、页面模块和设计模式，帮助读者观察信息层级、视觉选择与产品叙事。我们区分“可以从页面直接观察的内容”和“需要独立核验的事实”。": "B2BVisly organizes public B2B websites, interface sections and design patterns to study information hierarchy, visual choices and product narratives. We distinguish directly observable page content from facts requiring independent verification.",
  "资料是什么": "What these resources contain",
  "网站案例记录的是第三方公开页面的视觉与内容表现。案例页面中可提供原始网站链接，文章也会在相关位置列出公开参考来源。网站、商标、产品及其内容归各自权利人所有。": "Website studies document visual and content presentation on third-party public pages. Case pages may link to the original website, and articles list public references where relevant. Websites, trademarks, products and their content belong to their respective rights holders.",
  "编辑观察与事实边界": "Editorial observations and factual boundaries",
  "页面布局、模块顺序、截图色彩和文案呈现可以用于设计研究；这不构成对第三方产品性能、交付质量、安全性、转化率或商业结果的验证。研究观点不是第三方品牌的官方背书。": "Page layouts, section order, screenshot colors and copy presentation can inform design research. They do not verify third-party product performance, delivery quality, safety, conversion rates or business outcomes. Research opinions are not official endorsements by third-party brands.",
  "如何核对文章引用": "How to check article references",
  "研究文章中的来源区域列出已关联的公开案例和文章正文提供的外部资料链接。读者可以沿原始链接核对信息；如果没有明确依据，不应把编辑推断当作已核实的产品事实。": "Article source sections list linked public studies and external resources referenced in the text. Follow the original links to verify information; without clear evidence, editorial inference should not be treated as verified product fact.",
  "发布日期与更新记录": "Publication dates and updates",
  "文章公开展示的日期来自内容记录。只有存在有效日期时，站点才会在结构化数据和站点地图中呈现日期；不会仅为了搜索排名虚构更新时间。": "Displayed article dates come from content records. Structured data and sitemaps include dates only when valid dates exist; update dates are not fabricated for search rankings.",
  "公开范围": "Public scope",
  "仅正式发布的内容进入公开检索页面与资源索引。个人收藏、账户资料、待审核草稿和内部审核记录不属于公开研究内容。": "Only published content enters public search and resource indexes. Personal collections, account information, pending drafts and internal review records are not public research content.",
  "继续研究": "Continue researching",
  "查看研究文章": "View research articles",
  "查看全部公开资源目录": "View the full public resource directory",
  "半导体设备": "Semiconductor equipment",
  "半导体设备网站设计案例与技术信息研究": "Semiconductor Equipment Website Design Examples",
  "通过 ASML 和 Lam Research 的真实案例，研究技术首屏、设备产品组合及工程信息的组织方式。": "Study real ASML and Lam Research website examples, technology heroes, equipment portfolios and engineering information architecture.",
  "半导体设备官网需要在技术视觉与专业信息之间建立连接。访客既需要理解设备属于哪个技术领域，也需要找到可进一步核对的产品和技术资料。": "Semiconductor equipment websites must connect technical imagery with specialist information. Visitors need to identify the technology context and find products and documentation for further evaluation.",
  "技术首屏是否清楚解释设备所属领域？": "Does the hero clearly identify the technology context?",
  "产品组合能否支持已知型号和探索式查找？": "Does the portfolio support known-model lookup and exploration?",
  "技术视觉与可核验工程资料是否明确区分？": "Are technical visuals distinguished from verifiable engineering documentation?",
  "通过有公开案例和引用依据的行业研究专题，探索网站信息架构、技术视觉、信任证据和转化路径。": "Explore information architecture, technical imagery, trust evidence and conversion paths through source-backed industry research topics.",
  "工业工程软件": "Engineering software",
  "工业工程软件网站设计与软件评估体验": "Engineering Software Website Design and Evaluation UX",
  "以 PTC Creo 的真实案例为基础，研究工程软件首屏、试用与购买入口、版本资料和评估路径。": "A focused PTC Creo case study on engineering software heroes, trial and purchase paths, edition information and evaluation UX.",
  "工程软件不是单纯展示功能的消费品。设计需要让工程师理解软件用途、评估方式和实施条件，也要让采购人员找到商业信息。": "Engineering software websites should help engineers understand the tool and its evaluation requirements, while helping buyers locate commercial information.",
  "首屏是否明确软件适用的工程任务？": "Does the hero identify the engineering task?",
  "试用和购买是否具有清晰的独立路径？": "Are trial and purchase paths distinct?",
  "评估条件、版本资料和支持资源是否容易查找？": "Can visitors find evaluation requirements, edition information and support?",
  "新能源技术": "Energy technology",
  "新能源与储能网站设计研究": "Energy and Storage Website Design Research",
  "以 ESS 储能解决方案页为真实案例，研究设备摄影、方案介绍、应用信息与专家咨询入口。": "A focused ESS storage solution case study on equipment photography, solution introductions, application information and expert consultation.",
  "储能等新能源技术网站需要连接可见设备、业务场景和后续技术核对。品牌表达应帮助访客理解方案范围，而不是用视觉代替性能证据。": "Energy technology websites need to connect visible equipment, business contexts and further technical evaluation. Brand storytelling should explain the scope of a solution without substituting imagery for performance evidence.",
  "设备摄影是否说明方案所属的技术语境？": "Does equipment imagery establish the solution context?",
  "方案介绍能否帮助访客定位需要核对的信息？": "Does the introduction help visitors identify information to verify?",
  "咨询入口是否区分一般了解和技术评估？": "Does the inquiry path distinguish general discovery from technical evaluation?",
  "工业3D打印": "Additive manufacturing",
  "工业3D打印网站设计案例与设备选择研究": "Additive Manufacturing Website Design and Printer Discovery",
  "以 Formlabs 专业打印机目录为真实案例，研究设备卡片、型号查找和购买与详情的双路径。": "Study Formlabs professional printer cards, model discovery and distinct purchase and product-detail paths.",
  "增材制造设备目录应帮助访客先理解产品系列，再核对材料、工艺、适用范围与采购条件。": "Additive manufacturing catalogues should help visitors understand printer families before checking materials, processes, applicability and purchasing requirements.",
  "设备卡片能否清楚识别型号？": "Can visitors identify models from the cards?",
  "购买与了解详情是否有独立入口？": "Are purchase and detail exploration distinct?",
  "材料、工艺和设备适用条件是否容易核对？": "Can material, process and equipment requirements be verified?",
  "工业检测与测量": "Industrial metrology",
  "工业检测与测量网站设计及产品导航研究": "Industrial Metrology Website Design and Product Navigation",
  "以 Mitutoyo 的产品与解决方案页为真实案例，研究实测场景、设备分类和测量资料查找。": "Study Mitutoyo's product portfolio, measurement-in-use imagery, equipment discovery and technical information paths.",
  "精密测量网站需要将测量任务、设备系列与可核对的技术条件连接起来，而不是仅展示仪器外观。": "Precision measurement websites should connect measurement tasks, instrument families and verifiable technical conditions, not merely show equipment appearance.",
  "场景摄影能否说明测量任务？": "Does in-use photography establish the measurement task?",
  "产品分组能否帮助不同用户定位设备？": "Can different visitors find the right instrument family?",
  "精度、量程及适用条件是否有正式依据？": "Are accuracy, range and applicability traceable to formal sources?",
  "工业材料与元器件": "Industrial materials and components",
  "工业材料与元器件网站设计案例研究": "Industrial Materials and Components Website Design Examples",
  "对照 Hexcel 的碳纤维材质首屏与 Parker 的元器件分类目录，研究材料叙事与结构化产品查找。": "Compare Hexcel's carbon-fiber material hero with Parker's instrumentation category grid to study material storytelling and structured product discovery.",
  "材料产品往往需要解释抽象的物理形态，而元器件采购通常需要清晰的分类、料号和技术资料。两类信息任务需要不同的视觉策略。": "Materials often need explanation of an abstract physical form, while component discovery relies on categories, part numbers and technical documentation. These tasks call for different visual strategies.",
  "材质视觉是否清楚传递产品身份？": "Does material imagery establish the product identity?",
  "料号搜索与分类入口是否容易定位？": "Are part-number search and category entry easy to locate?",
  "可见设计与产品性能是否明确区分？": "Is visible design distinguished from product performance?",
  "航空航天与先进制造": "Aerospace and advanced manufacturing",
  "航空航天与先进制造网站设计研究": "Aerospace and Advanced Manufacturing Website Design Research",
  "以 Varda 的先进制造平台页面为真实案例，研究陌生技术的分屏叙事、视觉语境与进一步探索路径。": "Study Varda's reviewed platform page, split-screen storytelling, visual context and further exploration paths for unfamiliar technology.",
  "先进制造网站需要解释陌生的技术概念、业务对象和应用语境，让视觉叙事与可核验资料之间形成清晰连接。": "Advanced manufacturing websites need to explain unfamiliar technology, business offerings and application context, connecting visual storytelling with verifiable information.",
  "首屏能否让访客识别平台的业务对象？": "Can visitors identify the platform's offering from the hero?",
  "概念图像与真实业务说明是否有明确关系？": "Do conceptual visuals connect clearly to business explanations?",
  "访客能否进一步了解应用和资料来源？": "Can visitors explore applications and information sources?"
}
KINDS={"websites":"Website studies","sections":"Interface sections","patterns":"Design patterns","insights":"Research articles"}
TOPIC_EN={
  "manufacturing": {
    "name": "Manufacturing",
    "title": "Manufacturing Website Design Examples and RFQ Research",
    "description": "Explore real manufacturing website design examples and study how process capabilities, technical constraints, quality evidence and RFQ workflows are presented.",
    "lead": "A manufacturing website is more than a machinery catalogue. Engineers need process, material, tolerance and quality information; buyers also need quotation steps, lead-time context and verifiable service boundaries.",
    "questions": [
      "Can buyers quickly determine whether a process and material are suitable?",
      "Are the files and specifications required for a quotation clear?",
      "Does evidence correspond to specific production capabilities and business tasks?"
    ]
  },
  "robotics": {
    "name": "Robotics",
    "title": "Robotics Website Design Examples and Capability Evidence",
    "description": "Explore real robotics website design examples and study product demonstrations, capability boundaries, application tasks and hardware and software information.",
    "lead": "Robotics websites often attract attention through dynamic demonstrations, but demonstrated actions, published product capabilities and actual deployment conditions are not equivalent. Look for context, limitations and sources.",
    "questions": [
      "Are the task conditions and applicability boundaries of demonstrations clear?",
      "Do hardware, software, applications and deployment information corroborate one another?",
      "Does the visual narrative distinguish demonstrations from verifiable facts?"
    ]
  },
  "automation": {
    "name": "Industrial automation",
    "title": "Industrial Automation Website Design and Equipment Selection",
    "description": "Study industrial automation website design through real cases, focusing on equipment selection, engineering tasks, system architecture and integration information.",
    "lead": "Automation equipment selection may begin with a model, system compatibility or a target task. A useful website helps different roles understand the same solution's components and relationships rather than merely displaying attractive products.",
    "questions": [
      "Can visitors start with equipment, application tasks or system architecture?",
      "Can specifications, compatibility and integration steps be cross-referenced?",
      "Do solution explanations identify sources and applicability boundaries?"
    ]
  },
  "semiconductor": {
    "name": "Semiconductor equipment",
    "title": "Semiconductor Equipment Website Design Examples",
    "description": "Study real ASML and Lam Research website examples, technology heroes, equipment portfolios and engineering information architecture.",
    "lead": "Semiconductor equipment websites must connect technical imagery with specialist information. Visitors need to identify the technology context and find products and documentation for further evaluation.",
    "questions": [
        "Does the hero clearly identify the technology context?",
        "Does the portfolio support known-model lookup and exploration?",
        "Are technical visuals distinguished from verifiable engineering documentation?"
    ]
},
  "engineering-software": {
    "name": "Engineering software",
    "title": "Engineering Software Website Design and Evaluation UX",
    "description": "A focused PTC Creo case study on engineering software heroes, trial and purchase paths, edition information and evaluation UX.",
    "lead": "Engineering software websites should help engineers understand the tool and its evaluation requirements, while helping buyers locate commercial information.",
    "questions": [
      "Does the hero identify the engineering task?",
      "Are trial and purchase paths distinct?",
      "Can visitors find evaluation requirements, edition information and support?"
    ]
  },
  "energy-technology": {
    "name": "Energy technology",
    "title": "Energy and Storage Website Design Research",
    "description": "A focused ESS storage solution case study on equipment photography, solution introductions, application information and expert consultation.",
    "lead": "Energy technology websites need to connect visible equipment, business contexts and further technical evaluation. Brand storytelling should explain the scope of a solution without substituting imagery for performance evidence.",
    "questions": [
      "Does equipment imagery establish the solution context?",
      "Does the introduction help visitors identify information to verify?",
      "Does the inquiry path distinguish general discovery from technical evaluation?"
    ]
  },
  "additive-manufacturing": {
    "name": "Additive manufacturing",
    "title": "Additive Manufacturing Website Design and Printer Discovery",
    "description": "Study Formlabs professional printer cards, model discovery and distinct purchase and product-detail paths.",
    "lead": "Additive manufacturing catalogues should help visitors understand printer families before checking materials, processes, applicability and purchasing requirements.",
    "questions": [
      "Can visitors identify models from the cards?",
      "Are purchase and detail exploration distinct?",
      "Can material, process and equipment requirements be verified?"
    ]
  },
  "metrology": {
    "name": "Industrial metrology",
    "title": "Industrial Metrology Website Design and Product Navigation",
    "description": "Study Mitutoyo's product portfolio, measurement-in-use imagery, equipment discovery and technical information paths.",
    "lead": "Precision measurement websites should connect measurement tasks, instrument families and verifiable technical conditions, not merely show equipment appearance.",
    "questions": [
      "Does in-use photography establish the measurement task?",
      "Can different visitors find the right instrument family?",
      "Are accuracy, range and applicability traceable to formal sources?"
    ]
  },
  "industrial-materials-components": {
    "name": "Industrial materials and components",
    "title": "Industrial Materials and Components Website Design Examples",
    "description": "Compare Hexcel's carbon-fiber material hero with Parker's instrumentation category grid to study material storytelling and structured product discovery.",
    "lead": "Materials often need explanation of an abstract physical form, while component discovery relies on categories, part numbers and technical documentation. These tasks call for different visual strategies.",
    "questions": [
      "Does material imagery establish the product identity?",
      "Are part-number search and category entry easy to locate?",
      "Is visible design distinguished from product performance?"
    ]
  },
  "aerospace-advanced-manufacturing": {
    "name": "Aerospace and advanced manufacturing",
    "title": "Aerospace and Advanced Manufacturing Website Design Research",
    "description": "Study Varda's reviewed platform page, split-screen storytelling, visual context and further exploration paths for unfamiliar technology.",
    "lead": "Advanced manufacturing websites need to explain unfamiliar technology, business offerings and application context, connecting visual storytelling with verifiable information.",
    "questions": [
      "Can visitors identify the platform's offering from the hero?",
      "Do conceptual visuals connect clearly to business explanations?",
      "Can visitors explore applications and information sources?"
    ]
  }
}
def record_en(record,collection):
    out=dict(record)
    if record.get("kind")=="directory":out["language"]="en"
    if record.get("aggregate"):
        from app import seo_directory
        title,desc,lead,keywords=seo_directory.AGGREGATES[tuple(record["path"].strip("/").split("/")[1:])]["en"]
        out.update(title=title,description=desc,lead=lead,keywords=keywords)
        return out
    if record.get("kind")=="directory" and record["path"]!="/directory":
        from app import seo_directory
        _,kind,n=record["path"].strip("/").split("/")
        title=KINDS[kind]
        out["title"]=title+" · Public resource directory · Page "+n
        out["description"]="Browse published "+title.lower()+". Page "+n+" of "+str(seo_directory.page_count(collection,kind))+". Open each resource for its full study."
    else:
        for k in ("title","description"):
            out[k]=LABELS.get(record[k],record[k])
    if record.get("topic"):
        out["keywords"]={"manufacturing":"manufacturing website design examples, manufacturing websites, RFQ, process capabilities","robotics":"robotics website design examples, product demonstrations, capability evidence, robotics websites","automation":"industrial automation website design, equipment selection, system architecture, system integration","semiconductor":"semiconductor equipment website design, semiconductor website examples, technical imagery, product portfolio","engineering-software":"engineering software website design, CAD website, software trial UX, B2B software evaluation","energy-technology":"energy technology website design, energy storage website, equipment photography, solution UX","additive-manufacturing":"additive manufacturing website design, 3D printer website, product cards, equipment discovery","metrology":"metrology website design, precision measurement equipment website, instrument navigation, industrial UX","industrial-materials-components":"industrial materials website design, components website, carbon fiber, part number search, B2B catalogue","aerospace-advanced-manufacturing":"aerospace website design, advanced manufacturing website, technology storytelling, industrial platform UX"}[record["topic"]]
    return out
def body_en(body):
    # Translate the exact known editorial shell labels. All resource titles and
    # descriptions have already been projected from the published catalog.
    for old,new in sorted(LABELS.items(),key=lambda pair:-len(pair[0])):
        body=body.replace(">"+html.escape(old,quote=False)+"<",">"+html.escape(new,quote=False)+"<")
        body=body.replace('aria-label="'+html.escape(old,quote=True)+'"','aria-label="'+html.escape(new,quote=True)+'"')
    body=body.replace(">首页</a> / 行业专题</p>",">Home</a> / Industry topics</p>")
    body=body.replace(">Home</a> / 行业专题</p>",">Home</a> / Industry topics</p>")
    body=body.replace(">第三方产品能力和商业表现需以原始来源为准。<",">Consult original sources for third-party product capabilities and business performance. <")
    body=body.replace("</a>。</p>","</a>.</p>")
    body=re.sub(r"(\d+) 个已发布来源案例 · (\d+) 篇研究文章",r"\1 published source cases · \2 research articles",body)
    body=re.sub(r"(\d+) 条已发布资源 · (\d+) 页",r"\1 published resources · \2 pages",body)
    body=re.sub(r"共 (\d+) 条已发布资料 · 第 (\d+) / (\d+) 页",r"\1 published resources · Page \2 of \3",body)
    return body
def schema_en(value):
    if isinstance(value,list):return [schema_en(x) for x in value]
    if isinstance(value,dict):return {k:("en" if k=="inLanguage" else schema_en(v)) for k,v in value.items()}
    return LABELS.get(value,value) if isinstance(value,str) else value
