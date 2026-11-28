/* V97: URL is authoritative; preference is stored, never overrides explicit links. */
(function(){
'use strict';
const dict={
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
  "汇集工业、科技与企业产品的优秀网站、页面模块和设计方法。发现灵感，更深入地理解设计背后的逻辑。": "Explore exceptional B2B websites, interface sections and design methods across industry and technology. Find inspiration and understand the reasoning behind it.",
  "搜索设计资源": "Search design references",
  "搜索网站、公司、页面模块或设计模式…": "Search websites, companies, sections or patterns…",
  "搜索": "Search",
  "搜索 ↗": "Search ↗",
  "热门探索": "Popular searches",
  "工业制造": "Manufacturing",
  "机器人与自动化": "Robotics & automation",
  "航天科技": "Aerospace",
  "新能源": "Clean energy",
  "企业软件": "Enterprise software",
  "医疗科技": "Medical technology",
  "询盘转化": "RFQ conversion",
  "精选网站预览": "Featured website previews",
  "真正值得收藏的设计案例": "References worth saving",
  "完整网站 · 设计研究档案": "Complete websites · Design studies",
  "局部页面 · 模块灵感参考": "Interface sections · Design references",
  "设计方法 · 可复用解决方案": "Design methods · Reusable solutions",
  "本周精选网站": "Featured websites",
  "从真实的 B2B 产品案例中，发现清晰、有力量的视觉表达。": "Discover distinctive visual approaches from real B2B product websites.",
  "查看全部 ↗": "View all ↗",
  "编辑精选": "Editor's picks",
  "按名称浏览": "Browse by name",
  "不只好看，更值得研究": "Go beyond visual inspiration",
  "从视觉、信息架构和 B2B 转化路径，理解一个优秀网站的设计价值。": "Understand design value through visual direction, information architecture and B2B conversion paths.",
  "查看研究 ↗": "View study ↗",
  "真实案例": "Real case",
  "阅读完整案例 ↗": "Read full case ↗",
  "优秀页面，从细节开始": "Great pages start with details",
  "拆解真正有效的 Hero、产品展示、技术能力和询盘模块。": "Study effective heroes, product presentations, capability sections and RFQ modules.",
  "按设计任务发现": "Explore by design task",
  "全部模块 ↗": "All sections ↗",
  "让灵感成为方法": "Turn inspiration into methods",
  "从真实案例中总结可复用的思考框架，而不是复制一张截图。": "Extract reusable frameworks from real cases instead of copying screenshots.",
  "资讯与深度研究": "Insights & research",
  "关于 B2B 数字体验的案例拆解、视觉观察与可复用的设计方法。": "Case studies, visual observations and reusable methods for B2B digital experiences.",
  "查看全部文章 ↗": "View all articles ↗",
  "跨行业探索设计": "Explore design across industries",
  "从行业与业务背景出发，发现更多值得借鉴的表达方式。": "Find design approaches informed by industry and business context.",
  "从一个好设计，": "Start your next project",
  "开始下一个好项目。": "with a great reference.",
  "探索资源、收藏灵感、建立自己的研究板。": "Explore references, save inspiration and build your research board.",
  "开始探索 ↗": "Start exploring ↗",
  "全部网站": "All websites",
  "全部模块": "All sections",
  "视觉优先的 B2B 网站灵感库。浏览真实案例，探索不同行业的设计语言。": "A visual-first library of real B2B websites. Explore design approaches across industries.",
  "按设计任务发现真实网页中的高质量模块，研究页面细节和信息组织。": "Discover real interface sections by design task and study their details and information hierarchy.",
  "搜索网站、行业、设计风格…": "Search websites, industries or styles…",
  "搜索页面模块、应用场景或公司…": "Search sections, applications or companies…",
  "搜索资源": "Search references",
  "行业": "Industry",
  "模块类型": "Section type",
  "风格": "Style",
  "配色": "Color",
  "自然瀑布流": "Natural masonry",
  "标准瀑布流": "Standard masonry",
  "紧凑瀑布流": "Compact masonry",
  "紧凑模式": "Compact view",
  "行业分类": "Industry categories",
  "研究这个模块 ↗": "Study this section ↗",
  "精选网页": "Curated websites",
  "页面模块参考": "Interface section references",
  "不同风格、不同业务，从视觉出发自由探索。": "Explore different styles and businesses through visual references.",
  "从真实 B2B 网站中拆解可借鉴的设计。": "Study reusable design approaches from real B2B websites.",
  "高级研究筛选": "Advanced research filters",
  "全部网站类型": "All website types",
  "目标客户关键词": "Audience keywords",
  "页面结构关键词": "Page structure keywords",
  "已核实视觉风格": "Reviewed visual styles",
  "有人工检查档案": "Has reviewed profile",
  "研究资料完整度": "Research coverage",
  "目标客户按企业档案中的英文关键词匹配；页面结构来自已记录的模块顺序；“已核实”仅表示有人工检查的研究档案，不代表网站质量排名。未记录的字段不会被推测。": "Audience and page-structure filters use recorded research. Reviewed means a manually checked profile, not a quality ranking. Unrecorded fields are not inferred.",
  "全部清除": "Clear all",
  "个网站案例": "website references",
  "个页面模块": "interface sections",
  "没有找到匹配的资源": "No matching references",
  "试试其他关键词，或者清除筛选。": "Try another keyword or clear your filters.",
  "清除筛选": "Clear filters",
  "收藏案例": "Save reference",
  "取消收藏": "Remove saved reference",
  "收藏": "Save",
  "快速预览": "Quick preview",
  "加入网站对比": "Add to website comparison",
  "从对比中移除": "Remove from comparison",
  "加入对比": "Add to comparison",
  "查看设计方法 ↗": "View design method ↗",
  "收藏设计模式": "Save design pattern",
  "好的设计，": "Good design",
  "背后都有方法。": "has a method.",
  "理解设计问题、解决原则与适用场景，再借助真实案例验证你的判断。": "Understand the design problem, principle and context, then study real examples.",
  "探索设计模式 ↗": "Explore patterns ↗",
  "识别问题": "Identify the problem",
  "明确 B2B 用户的决策任务，而不是先选择视觉形式。": "Identify the B2B user's decision task before choosing a visual approach.",
  "研究案例": "Study examples",
  "查看实际页面如何组织内容、功能与证据。": "Examine how real pages organize content, functions and evidence.",
  "提炼方法": "Extract methods",
  "比较不同案例，把灵感转化为可复用的设计策略。": "Compare examples and turn inspiration into reusable strategies.",
  "按问题探索设计模式": "Explore patterns by problem",
  "设计模式类别": "Pattern categories",
  "全部模式": "All patterns",
  "从一种模式，找到更多真实参考": "Find more real references through a pattern",
  "研究模式和网站之间的关联，而不是孤立地复制页面。": "Study relationships between patterns and websites instead of copying pages in isolation.",
  "完整网站研究": "Complete website studies",
  "真实页面模块": "Real interface sections",
  "资讯与研究": "Insights & research",
  "关于 B2B 网站、工业产品与数字体验的观察、案例和设计方法。": "Observations, cases and methods for B2B websites, industrial products and digital experiences.",
  "从真实参考中找到值得带进下一个项目的思路。": "Find ideas from real references to bring into your next project.",
  "原创研究文章": "Original research articles",
  "研究主题": "Research topics",
  "精选研究": "Featured research",
  "精选文章": "Featured article",
  "专题研究": "Research series",
  "阅读完整文章": "Read full article",
  "文章列表": "Articles",
  "探索全部文章": "Explore all articles",
  "案例研究 · 设计方法 · 视觉系统 · 转化与内容策略": "Case studies · Design methods · Visual systems · Conversion & content strategy",
  "文章分类": "Article categories",
  "全部": "All",
  "搜索研究文章…": "Search research articles…",
  "搜索文章": "Search articles",
  "排序": "Sort",
  "最新文章": "Latest articles",
  "按标题排序": "Sort by title",
  "把研究转化成设计参考。": "Turn research into design references.",
  "阅读文章之外，还可以从真实网站、局部模块和设计模式中验证这些方法。": "Explore real websites, sections and patterns to study these methods further.",
  "更多精选文章": "More featured articles",
  "搜索结果": "Search results",
  "没有找到相关内容": "No matching content",
  "换个关键词，或浏览其他分类。": "Try another keyword or category.",
  "从真实官网、原始资料和设计问题出发，不只收集截图。": "Research real websites, original sources and design problems—not just screenshots.",
  "浏览全部文章 ↗": "Browse all articles ↗",
  "查看专题研究 ↗": "View research series ↗",
  "搜索全部设计资源": "Search all design references",
  "公司、行业、设计模式、研究文章…": "Companies, industries, patterns, research articles…",
  "搜索全部资源": "Search all references",
  "试试“工业制造”、“RFQ”或“产品选型”。": "Try manufacturing, RFQ or product selection.",
  "网站案例": "Websites",
  "页面模块": "Sections",
  "设计模式": "Patterns",
  "研究文章": "Research articles",
  "没有匹配资源，请尝试其他关键词。": "No matches. Try another keyword.",
  "关闭弹窗": "Close dialog",
  "设计资料预览与搜索": "Design reference preview and search",
  "登录 / 注册": "Sign in / Register",
  "请登录后使用收藏或研究板": "Sign in to use saved references or your research board",
  "已移除": "Removed",
  "已保存到个人账号": "Saved to your account",
  "图片预览暂不可用": "Image preview unavailable"
};
const routes=new Set(['websites','sections','patterns','insights','account','collections','discover','board','login','register','forgot-password','reset-password','compare','topics','directory','methodology']);
function split(path){const zh=/^\/zh(?:\/|$)/.test(path);return {locale:zh?'zh':'en',path:zh?(path.slice(3)||'/'):path||'/'}}
function known(path){return path==='/'||routes.has(path.split('/').filter(Boolean)[0])}
function href(value,locale){
 if(typeof value!=='string'||!value.startsWith('/')||value.startsWith('//'))return value;
 const u=new URL(value,location.origin),p=split(u.pathname).path;
 if(!known(p))return value;
 return (locale==='zh'?'/zh'+(p==='/'?'/':p):p)+u.search+u.hash;
}
function current(){return split(location.pathname).locale}
function text(value){if(current()!=='en'||typeof value!=='string')return value;return Object.prototype.hasOwnProperty.call(dict,value)?dict[value]:value}
function translateNode(node){
 const original=node.nodeValue,trimmed=original.trim();
 let translated=text(trimmed);
 if(translated===trimmed){
  const patterns=[[/^探索 (\d+) 个真实案例$/,'Explore $1 real websites'],[/^发现 (\d+) 个页面模块$/,'Discover $1 interface sections'],[/^学习 (\d+) 个设计模式$/,'Study $1 design patterns'],[/^(\d+) 个与真实页面关联的研究主题$/,'$1 research topics linked to real pages'],[/^查看其余 (\d+) 条结果$/,'View $1 more results'],[/^(\d+) 篇$/,'$1 articles'],[/^约 (\d+) 分钟$/,'$1 min read'],[/^当前筛选 · (\d+)$/,'Active filters · $1']];
  for(const [pattern,replacement] of patterns){if(pattern.test(trimmed)){translated=trimmed.replace(pattern,replacement);break}}
 }
 if(translated!==trimmed)node.nodeValue=original.replace(trimmed,translated);
}
function apply(root){
 if(!root)return;
 const locale=current();
 if(locale==='en'){
  const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,{acceptNode:n=>n.parentElement?.closest('script,style,textarea,[contenteditable],.library-annotation-form,[data-user-content]')?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT});
  while(walker.nextNode())translateNode(walker.currentNode);
  root.querySelectorAll('[title],[aria-label],[placeholder]').forEach(el=>['title','aria-label','placeholder'].forEach(k=>{if(el.hasAttribute(k))el.setAttribute(k,text(el.getAttribute(k)))}));
 }
 root.querySelectorAll('a[href]:not([data-language])').forEach(a=>{
  const value=a.getAttribute('href');if(!value||a.target==='_blank')return;
  a.setAttribute('href',href(value,locale));
  if(a.hasAttribute('data-link'))a.dataset.link=href(a.dataset.link,locale);
 });
}
function sync(){
 const locale=current();document.documentElement.lang=locale==='zh'?'zh-CN':'en';
 document.querySelectorAll('[data-language]').forEach(a=>{
  a.href=href(split(location.pathname).path+location.search+location.hash,a.dataset.language);
  if(a.dataset.language===locale)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current');
 });
 try{localStorage.setItem('atlas-language',locale)}catch(_){}
}
const fields={"site":["name","summary","focus","model","takeaway","visual_style","design_strengths","capture_label"],"module":["title","summary","lesson"],"pattern":["title","question","principle","compare","when"],"article":["title","subtitle","author","tags","takeaways","sections"]},required={"site":["name","summary"],"module":["title","lesson"],"pattern":["title","question","principle"],"article":["title","subtitle","author","sections"]},seoFields=["seo_title","seo_description","seo_keywords"];
function sourceLocale(kind,item){return ['en','zh'].includes(item.source_locale)?item.source_locale:/[\u3400-\u9fff]/.test(JSON.stringify(fields[kind].map(k=>item[k]||'')))?'zh':'en'}
function equivalentSections(original,translated){
 if(!Array.isArray(original)||!Array.isArray(translated)||original.length!==translated.length)return false;
 return original.every((old,i)=>{const next=translated[i];if(!old||!next?.title)return false;
  if(Array.isArray(old.blocks))return Array.isArray(next.blocks)&&old.blocks.length===next.blocks.length&&old.blocks.every((b,j)=>{const n=next.blocks[j];return b&&n&&b.type===n.type&&(b.type!=='link'||b.url===n.url)&&(b.type!=='image'||b.src===n.src)&&['text','items','rows','alt','caption'].every(k=>!b[k]?.length||n[k]?.length)});
  return ['paragraphs','bullets','callout','image','image_caption'].every(k=>!old[k]?.length||next[k]?.length)&&old.image===next.image
 })
}
function complete(kind,item,lang){if(lang===sourceLocale(kind,item))return true;const alt=item.translations?.[lang]||{},need=new Set([...required[kind],...fields[kind].filter(k=>item[k]?.length)]);return [...need].every(k=>alt[k]?.length&& (['sections','tags','takeaways','design_strengths'].includes(k)?Array.isArray(alt[k]):typeof alt[k]==='string'))&&(kind!=='article'||equivalentSections(item.sections,alt.sections))}
function project(kind,item,lang=current()){const source=sourceLocale(kind,item),ready=complete(kind,item,lang),out={...item,_content_locale:source,_translation_complete:ready};if(lang===source||!ready)return out;const alt=item.translations[lang];for(const k of [...fields[kind],...seoFields]){if(Object.prototype.hasOwnProperty.call(alt,k))out[k]=alt[k];else if(seoFields.includes(k))delete out[k]}out._content_locale=lang;return out}
window.AtlasLocale={split,href,current,text,apply,sync,known,project,complete,sourceLocale};
})();
