#!/usr/bin/env python3
"""V80 one-off, bounded external-source HTTP check for the original public catalog.

This is NOT an uptime guarantee, site-content endorsement, SEO ranking result,
or a claim that a blocked HTTP client proved a webpage dead. No private CMS
drafts or authenticated data are ever requested. Independent source references
are gathered from public catalog files only. Never follow redirects to local
hosts or plain HTTP.
"""
from __future__ import annotations
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
import ipaddress
import json
import os
import re
import tarfile

ROOT=Path(__file__).resolve().parents[1]
ARCHIVE=ROOT/"atlas-source-v23.tar.gz"
ARTICLES=ROOT/"frontend"/"articles.json"
REPORT=ROOT/"reports"/"source-links-v80.json"
LIMIT=260
WORKERS=8
TIMEOUT=11
RESTRICTED=re.compile(rb"just a moment|checking your browser|"
   rb"captcha|verify you are human|access denied",re.I)
HOST_RE=re.compile(r"^[a-z0-9.-]+$",re.I)
EXCLUDED_SUFFIXES=(".local",".internal",".localhost",".test",".example",".invalid")

def host_is_public(host):
    if not isinstance(host,str) or not host or not HOST_RE.fullmatch(host):
        return False
    h=host.lower().rstrip(".")
    if not h or h=="localhost" or "." not in h or h.endswith(EXCLUDED_SUFFIXES):
        return False
    try:
        ipaddress.ip_address(h)
        return False  # all numeric hosts are disallowed, even public IPs
    except ValueError:
        return True

def sanitized(url):
    if not isinstance(url,str) or not 10<=len(url)<=650:return None
    if any(ord(c)<32 for c in url):return None
    try:
        p=urlsplit(url)
        if p.scheme not in ("http","https") or not host_is_public(p.hostname):
            return None
        if p.username or p.password or p.port not in (None,80,443):return None
        return urlunsplit((p.scheme,p.netloc,p.path or "/",p.query,""))
    except ValueError:
        return None

class SafeRedirect(HTTPRedirectHandler):
    """Keep an external link from redirecting the checker into an internal URL."""
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        safe=sanitized(newurl)
        if not safe or urlsplit(safe).scheme!="https":
            raise ValueError("Redirect outside trusted public HTTPS URL space")
        return super().redirect_request(req,fp,code,msg,headers,safe)

def archived_json(suffix):
    with tarfile.open(ARCHIVE,"r:gz") as archive:
        matches=[m for m in archive.getmembers()
                 if m.isfile() and m.name.lstrip("./").endswith("app/"+suffix)]
        if len(matches)!=1:raise ValueError("Missing or duplicate archive catalog "+suffix)
        stream=archive.extractfile(matches[0])
        if stream is None:raise ValueError("No catalog bytes: "+suffix)
        return json.load(stream)

def targets():
    site=archived_json("source_index.json")
    modules=archived_json("module_catalog.json")
    refs=defaultdict(set)
    def include(value,kind,slug):
        val=sanitized(value)
        if val:refs[val].add(kind+":"+slug)
    for row in site.get("sites",[]):
        if isinstance(row,dict) and isinstance(row.get("id"),str):
            include(row.get("url"),"site",row["id"])
    for row in modules if isinstance(modules,list) else []:
        if isinstance(row,dict) and isinstance(row.get("id"),str):
            include(row.get("url"),"module",row["id"])
    articles=json.loads(ARTICLES.read_text(encoding="utf-8")).get("articles",[])
    for article in articles:
        if not isinstance(article,dict):continue
        aid=article.get("id","")
        if not isinstance(aid,str):continue
        for section in article.get("sections",[]) if isinstance(article.get("sections"),list) else []:
            if not isinstance(section,dict):continue
            for block in section.get("blocks",[]) if isinstance(section.get("blocks"),list) else []:
                if isinstance(block,dict) and block.get("type")=="link":
                    include(block.get("url"),"article",aid)
    return dict(sorted(refs.items(),key=lambda item:(
        not any(label.startswith("site:") for label in item[1]),
        not any(label.startswith("module:") for label in item[1]),item[0]))[:LIMIT])

def check_one(url,records):
    p=urlsplit(url)
    result={"url":url,"records":sorted(records)[:20],"status":"unknown",
            "http_status":None,"redirected":False,"reason":""}
    if p.scheme!="https":
        result.update(status="needs_review",reason="Original source uses insecure HTTP")
        return result
    headers={"User-Agent":"B2B-Atlas-EditorialSourceAudit/1.0",
             "Accept":"text/html,application/pdf,application/xhtml+xml,*/*",
             "Range":"bytes=0-4095"}
    try:
        opener=build_opener(SafeRedirect())
        with opener.open(Request(url,headers=headers,method="GET"),timeout=TIMEOUT) as response:
            status=response.status
            end=response.url
            body=response.read(4096)
        result["http_status"]=status
        result["redirected"]=end!=url
        if end!=url:result["final_url"]=end[:650]
        if RESTRICTED.search(body[:2400]):
            result.update(status="restricted",
                          reason="HTTP success contained an access-verification challenge")
        elif status in (401,403,429):
            result.update(status="restricted",reason="Access limited by external website")
        elif 200<=status<400:
            result.update(status="reachable",reason="HTTP response succeeded (not content verified)")
        elif status in (404,410):
            result.update(status="needs_review",reason="HTTP not found; manual confirmation required")
        else:
            result["reason"]="Unexpected HTTP response; recheck manually"
    except HTTPError as exc:
        result["http_status"]=exc.code
        if exc.code in (401,403,429):
            result.update(status="restricted",reason="External website rejected automated request")
        elif exc.code in (404,410):
            result.update(status="needs_review",reason="HTTP not found; manual confirmation required")
        else:
            result["reason"]="HTTP "+str(exc.code)+"; availability unconfirmed"
    except (URLError,TimeoutError,OSError,ValueError) as exc:
        result["reason"]=type(exc).__name__+": "+str(exc)[:110]
    return result

def run():
    found=targets()
    results=[]
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        pending={pool.submit(check_one,url,records):url
                 for url,records in found.items()}
        for future in as_completed(pending):
            result=future.result()
            results.append(result)
            print("V80_LINK",result["status"],result["http_status"],result["url"][:100],flush=True)
    results.sort(key=lambda row:row["url"])
    counts=Counter(row["status"] for row in results)
    summary={status:counts.get(status,0)
             for status in ("reachable","restricted","needs_review","unknown")}
    report={
        "schema":"b2b-atlas-source-links-v80",
        "checked_at":datetime.now(timezone.utc).isoformat(),
        "scope":"Original publicly curated site/module URLs and explicit article links; excludes CMS overlay revisions",
        "method":"One bounded unauthenticated HTTPS GET per URL (Range 0-4095), no browser or credentials",
        "summary":{"total":len(results),**summary},
        "results":results,
        "note":"403/429/CAPTCHA indicate restricted automated access, not a dead website. "
               "404/410 are candidates for manual review, not automatic URL deletion. "
               "A 2xx response does not prove source facts or search-engine indexing."
    }
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    REPORT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",
                      encoding="utf-8")
    print("V80_SOURCE_LINK_SUMMARY",json.dumps(summary,ensure_ascii=False),flush=True)
    return report

if __name__=="__main__":run()
