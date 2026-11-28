"""V73: technical SEO/GEO launch preflight for the *current published* site.

No remote claims: domain DNS, Google/Bing ownership, crawl and indexing
must be verified in their respective platforms after the real domain is bound.
"""
from __future__ import annotations

import os
import re
import json
from pathlib import Path
from datetime import datetime,timezone
import xml.etree.ElementTree as ET
from collections import Counter
from urllib.parse import urlsplit

from fastapi import FastAPI, Request

from app import cms_routes, seo_routes

SITEMAP_NS="{http://www.sitemaps.org/schemas/sitemap/0.9}"
MAX_EXAMPLES=14
PRIVATE_PATHS=("/admin","/api/admin","/account","/collections",
               "/board","/login","/register","/forgot-password",
               "/reset-password","/compare")


def valid_origin(origin):
    """Only a single HTTPS origin without credentials, URL path or query."""
    try:
        u=urlsplit(origin)
        return bool(u.scheme=="https" and u.hostname and u.netloc and
                    not u.username and not u.password and
                    u.port in (None,443) and not u.path and not u.query and
                    not u.fragment and " " not in origin and
                    u.hostname==u.hostname.lower() and
                    re.fullmatch(r"[a-z0-9.-]+",u.hostname))
    except ValueError:
        return False


def schema_canonical(schema,canonical):
    """Require a URL anchor for the page, not merely a source citation URL."""
    if not isinstance(schema,dict) or schema.get("@context")!="https://schema.org":
        return False
    nodes=schema.get("@graph") or [schema]
    if not isinstance(nodes,list):return False
    return any(isinstance(node,dict) and
               (node.get("url")==canonical or node.get("mainEntityOfPage")==canonical)
               for node in nodes)



# V80: read-only dated results from a separate GitHub HTTP checker.
# No network calls, user data, CMS drafts, or automatic link deletion.
SOURCE_REPORT=Path(__file__).resolve().parents[1]/"reports"/"source-links-v80.json"

def source_link_health(path=SOURCE_REPORT,now=None):
    pending=("pending","尚无第三方公开来源 HTTP 检查结果。",
             "运行 V80 外部链接检查并查看 reports/source-links-v80.json。")
    try:
        report=json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(report,dict) or report.get("schema")!="b2b-atlas-source-links-v80":
            return pending
        data=report.get("summary")
        rows=report.get("results")
        if not isinstance(data,dict) or not isinstance(rows,list):return pending
        keys=("reachable","restricted","needs_review","unknown")
        count=[data.get(key) for key in keys]
        total=data.get("total")
        if (type(total)!=int or total<1 or len(rows)!=total or
            any(type(v)!=int or v<0 for v in count) or sum(count)!=total):
            return pending
        # V81: a structurally valid summary alone cannot prove actual link health.
        # Reconcile every row, rejecting duplicate URLs and unknown result states.
        seen=set()
        actual=Counter()
        for row in rows:
            if not isinstance(row,dict):return pending
            url=row.get("url")
            status=row.get("status")
            if (not isinstance(url,str) or not url.startswith(("https://","http://"))
                or url in seen or not isinstance(status,str) or status not in keys):
                return pending
            seen.add(url)
            actual[status]+=1
        if any(actual[key]!=data[key] for key in keys):return pending
        when=report.get("checked_at")
        if not isinstance(when,str):return pending
        checked=datetime.fromisoformat(when.replace("Z","+00:00"))
        if checked.tzinfo is None:return pending
        age=((now or datetime.now(timezone.utc))-checked).total_seconds()/86400
        if age < -1:return pending
        label=(checked.date().isoformat()+" 对原始来源 "+str(total)+" 个 URL 做 HTTP 采样："
              +str(count[0])+" 个有响应、"+str(count[1])+" 个访问受限、"
              +str(count[2])+" 个待人工确认、"+str(count[3])+" 个无法判断。"
              +"不包括 CMS 已发布覆盖数据，也不证明内容未变化或被搜索引擎收录。")
        # Keep the existing CMS view; surface every unresolved status category.
        # Put confirmed review candidates first, then restricted and unknown.
        for state,heading in (("needs_review","待复查"),("restricted","访问受限"),
                              ("unknown","无法判断")):
            examples=[]
            for row in rows:
                if row["status"]!=state:continue
                ref=row.get("records")
                names=[x[:70] for x in ref if isinstance(x,str) and x] if isinstance(ref,list) else []
                examples.append(names[0] if names else row["url"][:120])
                if len(examples)>=3:break
            if examples:
                label+=" "+heading+"："+", ".join(examples)
                if actual[state]>len(examples):
                    label+=" 等 "+str(actual[state])+" 个来源"
                label+="。"
        action=("详情见 reports/source-links-v80.json。403/429、验证码、超时"
                "不代表网站失效；404/410 需要人工确认，不自动删链接。")
        if age>30:return "pending",label+" 已超过 30 天，建议重检。",action
        return ("pass" if count[0]==total else "pending"),label,action
    except (OSError,ValueError,TypeError,OverflowError):
        return pending

def build_report(collection):
    """Check the same sitemap, robots, JSON-LD and llms data used in HTTP."""
    checks=[]
    errors=[]
    def add(code,title,status,detail,action=""):
        checks.append({"code":code,"title":title,"status":status,
                       "detail":detail,"action":action})
    def failure(code,path,detail):
        errors.append({"code":code,"path":str(path)[:240],
                       "detail":str(detail)[:220]})

    origin=seo_routes.ORIGIN
    origin_valid=valid_origin(origin)
    if not origin_valid:
        add("origin","Canonical 主域名","fail",
            "ATLAS_PUBLIC_ORIGIN 不符合单一 HTTPS 主域名格式。",
            "将 ATLAS_PUBLIC_ORIGIN 设置为 https://正式域名（不包含路径或结尾斜杠），重新部署。")
    elif (not os.getenv("ATLAS_PUBLIC_ORIGIN","").strip() or
          ".onrender.com" in urlsplit(origin).hostname):
        add("origin","Canonical 主域名","pending",
            "目前仍使用 Render 预览域名作为 Canonical，不代表正式域名已绑定。",
            "确认最终域名，完成 DNS/HTTPS/Render 绑定后设置 ATLAS_PUBLIC_ORIGIN，重新部署并复查。")
    else:
        add("origin","Canonical 主域名","pass",
            "已配置自定义 HTTPS Canonical："+origin+"。此项不验证外部 DNS 或 HTTP 重定向。",
            "上线时仍需确认外部访问、HTTPS、旧域名 301 跳转和唯一主域名。")

    robots=seo_routes.robots_document()
    robots_ok=("User-agent: *" in robots and
               "Sitemap: "+origin+"/sitemap.xml" in robots and
               all("Disallow: "+p+"\n" in robots for p in PRIVATE_PATHS) and
               all("Disallow: "+p not in robots for p in
                   ("/websites","/sections","/patterns","/insights","/topics","/directory")))
    add("robots","Robots.txt 公开与私有路径","pass" if robots_ok else "fail",
        "已核对管理员/账户路径排除规则和 Sitemap 指向。" if robots_ok else
        "Robots.txt 的私有路径排除或 Sitemap 地址不一致。",
        "" if robots_ok else "修复 Robots.txt 并保持公开研究路径可抓取。")

    entries=list(seo_routes.sitemap_items(collection))
    paths=[path for path,_ in entries]
    duplicate_count=len(paths)-len(set(paths))
    for path,n in Counter(paths).items():
        if n>1:failure("duplicate_sitemap",path,"重复出现在 Sitemap 中："+str(n)+" 次")
    public_paths=set(paths)
    for path in paths:
        if (not isinstance(path,str) or not path.startswith("/") or
            any(path==private or path.startswith(private+"/") for private in PRIVATE_PATHS)):
            failure("private_sitemap",path,"不应进入 Sitemap 的非公开路径。")
            continue
        try:
            record=seo_routes.seo_record(path,collection)
            if not record or not record.get("indexed") or record.get("path")!=path:
                failure("not_indexable",path,"Sitemap URL 无有效、可索引的公开 SEO 记录。")
                continue
            canonical=origin+path
            schema=seo_routes.seo_schema(
                path,record,collection,canonical,
                origin+(record.get("image") or "/assets/visual-placeholder.svg"))
            if not schema_canonical(schema,canonical):
                failure("schema_canonical",path,"JSON-LD 未与该页面 Canonical URL 对齐。")
        except Exception as exc:
            failure("route_error",path,"公开路由或结构化数据生成失败："+type(exc).__name__)

    try:
        root=ET.fromstring(seo_routes.sitemap_xml(collection))
        locs=[node.text for node in root.iter(SITEMAP_NS+"loc")]
        canonical_urls={origin+path for path in paths}
        xml_ok=(len(locs)==len(paths) and set(locs)==canonical_urls and
                len(locs)==len(set(locs)) and duplicate_count==0)
    except (ET.ParseError,ValueError,TypeError):
        locs=[]
        xml_ok=False
    add("sitemap","XML Sitemap 与 Canonical 一致性",
        "pass" if xml_ok else "fail",
        str(len(locs))+" 个 Sitemap URL，"+str(duplicate_count)+" 个重复；"
        +("与已发布路由一致。" if xml_ok else "存在缺失、重复或 XML 解析错误。"),
        "" if xml_ok else "修复 URL 重复或非公开路径，并重新检查 Sitemap XML。")

    # V85: verify that indexable resources actually expose readable HTML.
    # This catches empty SPA placeholders and missing editorial body regressions.
    before=len(errors)
    rendered=0
    for path in paths:
        if not isinstance(path,str) or path not in public_paths:continue
        try:
            record=seo_routes.seo_record(path,collection)
            if not record or not record.get("indexed"):continue
            body=seo_routes.public_prerender(path,record,collection)
            if not isinstance(body,str) or not re.search(r"<h1(?:\s|>)",body,re.I):
                failure("missing_public_body",path,"公开页面缺少可阅读的 H1 正文。")
                continue
            rendered+=1
            if "正在加载设计资源…" in body:
                failure("placeholder_body",path,"公开正文仅提供加载占位内容。")
        except Exception as exc:
            failure("prerender_error",path,"公开正文生成失败："+type(exc).__name__)
    body_ok=len(errors)==before
    add("public_body","公开页面正文与无 JS 可读性","pass" if body_ok else "fail",
        str(rendered)+" 个公开页面生成可阅读正文；"+str(len(errors)-before)+" 处异常。",
        "" if body_ok else "修复对应公开页面的服务端正文。")
    metadata_ok=not errors
    add("metadata","全量公开路由与 Schema 自检",
        "pass" if metadata_ok else "fail",
        "已检查 "+str(len(paths))+" 个 URL 的可索引状态、Canonical 和 JSON-LD；"
        +str(len(errors))+" 处不一致。",
        "" if metadata_ok else "查看下方示例，修复已发布路由后重新执行技术验收。")

    from app import seo_feed
    llms=seo_routes.llms_document(collection)
    links=re.findall(r"\]\((https?://[^)\s]+)\)",llms)
    allowed={origin+path for path in public_paths}|{origin+"/sitemap.xml",origin+"/feed.xml"}
    bad=[link for link in links if link not in allowed]
    try:
        feed=ET.fromstring(seo_feed.build(collection,origin))
        feed_links=[node.text for node in feed.findall("./channel/item/link")]
        bad.extend(link for link in feed_links if link not in allowed)
        feed_valid=True
    except (ET.ParseError,ValueError,TypeError):
        feed_valid=False
    for link in bad[:MAX_EXAMPLES]:failure("discovery_link",link,"AI 导航或 RSS 中存在非 Sitemap 的公开内容链接。")
    discovery_ok=feed_valid and not bad and origin_valid
    add("discovery","GEO 目录与研究 RSS 来源一致性",
        "pass" if discovery_ok else "fail",
        "AI 导航 "+str(len(links))+" 条链接，RSS "+str(len(feed_links) if feed_valid else 0)
        +" 条文章链接；"+str(len(bad))+" 条异常链接。",
        "" if discovery_ok else "修复 llms.txt 或 feed.xml 中无法对应公开资源的链接。")

    src_status,src_detail,src_action=source_link_health()
    add("source_links","第三方来源链接 · HTTP 采样",src_status,src_detail,src_action)

    platforms=seo_routes.verification_state()
    for provider,label,var in (
            ("google","Google Search Console","ATLAS_GOOGLE_SITE_VERIFICATION"),
            ("bing","Bing Webmaster Tools","ATLAS_BING_SITE_VERIFICATION")):
        state=platforms[provider]
        if state=="configured":
            detail="HTML 所有权验证标签已配置；平台是否通过验证仍需在其控制台确认。"
            action="在对应的站长平台添加正式域名并完成验证后，提交 Sitemap。"
        elif state=="invalid":
            detail="环境变量中的验证字符串未通过安全格式校验，标签不会注入页面。"
            action="使用平台提供的验证 meta 标签 content 值设置 "+var+"，重新部署。"
        else:
            detail="尚未配置 HTML 验证标签；若使用 DNS 验证则无需此标签。"
            action=("在对应站长平台获取验证信息；URL 前缀站点可使用 "+var+
                    "，域名级属性应依平台提示使用 DNS 验证。")
        add("verify_"+provider,label,
            "pass" if state=="configured" else ("fail" if state=="invalid" else "pending"),
            detail,action)

    pending_external=(
        "确认正式域名 DNS 解析、证书与 www/非 www 的唯一主域名及重定向。",
        "在 Google Search Console/Bing 站长平台完成所有权验证，提交正式域名 Sitemap。",
        "上线后使用各平台的 URL 检查工具确认实际抓取、索引和 Schema；本报告不能代替外部验证。"
    )
    counts=dict(Counter(item["status"] for item in checks))
    code_ok=not any(x["status"]=="fail" for x in checks if not x["code"].startswith("verify_"))
    return {
        "origin":origin,"sitemap_url":origin+"/sitemap.xml",
        "inspected_urls":len(paths),"issue_count":len(errors),
        "examples":errors[:MAX_EXAMPLES],"checks":checks,
        "counts":{status:counts.get(status,0) for status in ("pass","pending","fail")},
        "technical_passed":code_ok,
        "external_verification_pending":True,
        "launch_status":"blocked" if not code_ok else
                        ("domain_pending" if any(x["code"]=="origin" and
                                                   x["status"]=="pending" for x in checks)
                         else "external_review"),
        "outside_checks":list(pending_external),
        "note":"这是服务器自身的静态/动态输出一致性检查；不执行外部 DNS/索引查询，不代表搜索平台认可或已收录。"
    }


def register_readiness_routes(app:FastAPI):
    @app.get("/api/admin/seo/readiness",include_in_schema=False)
    def seo_readiness(request:Request):
        cms_routes.require_admin(request,permission="view")
        return build_report(seo_routes.catalog())
