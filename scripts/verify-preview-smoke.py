#!/usr/bin/env python3
"""Read-only live preview smoke test. No credentials, user creation or mutations."""
from __future__ import annotations

import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = build_opener(NoRedirect)
ORIGIN = os.environ.get("PREVIEW_URL", "https://b2b-design-atlas-preview.onrender.com").rstrip("/")
EXPECTED = os.environ.get("EXPECTED_SHA", "").strip().lower()
STAGING = os.environ.get("EXPECT_STAGING", "") == "1"
RESULTS = []


def check(condition: bool, description: str):
    RESULTS.append((bool(condition), description))
    if not condition:
        print("::error::" + description)
    else:
        print("PASS " + description)


def fetch(path: str, extra_headers=None):
    request = Request(
        ORIGIN + path,
        headers={"Accept": "application/json,text/html,*/*",
                 "Cache-Control": "no-cache",
                 "Accept-Encoding": "identity",
                 "User-Agent": "Atlas-Preview-Smoke/1.0", **(extra_headers or {})},
        method="GET",
    )
    try:
        with OPENER.open(request, timeout=25) as response:
            data = response.read(8 * 1024 * 1024 + 1)
            if len(data) > 8 * 1024 * 1024:
                raise ValueError('Smoke response exceeds 8 MiB: ' + path)
            return response.status, response.headers, data
    except HTTPError as error:
        with error:
            return error.code, error.headers, error.read(2048)


def weak_etag(value):
    # RFC 9110 weak comparison for GET If-None-Match. Missing or malformed
    # validators are not equivalent, and a different opaque value still fails.
    tag=(value or "").strip().removeprefix("W/")
    return tag if re.fullmatch(r'"[a-f0-9]{64}"',tag) else None


def as_json(body):
    try:
        return json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}


def main():
    parsed = urlparse(ORIGIN)
    if parsed.scheme != "https" or parsed.netloc != "b2b-design-atlas-preview.onrender.com":
        raise SystemExit("Refusing unexpected smoke-test target")
    if not re.fullmatch(r"[0-9a-f]{40}", EXPECTED):
        raise SystemExit("EXPECTED_SHA must be the 40-character GitHub commit")

    status, headers, body = fetch("/api/atlas-build")
    build = as_json(body)
    check(status == 200, "deployment fingerprint endpoint returns 200")
    check(build.get("commit") == EXPECTED, "live deployment SHA matches tested commit")
    check(bool(re.fullmatch(r"V[0-9]+(?:\.[0-9]+){1,2}", str(build.get("cms_version", "")))),
          "CMS release version is available")
    check("no-store" in headers.get("Cache-Control", ""), "deployment metadata cannot be cached")
    check("Set-Cookie" not in headers, "version endpoint never creates a session")

    status, _, _ = fetch("/api/health")
    check(status == 200, "application health endpoint returns 200")

    status, headers, body = fetch("/")
    check(status == 200 and bool(body.strip()), "public homepage is accessible")
    if STAGING:
        check("noindex" in headers.get("X-Robots-Tag", "").lower()
              and "nofollow" in headers.get("X-Robots-Tag", "").lower()
              and "no-store" in headers.get("Cache-Control", ""),
              "staging homepage is excluded from indexing and HTML caching")

    status, _, body = fetch("/api/auth/me")
    me = as_json(body)
    check(status == 200 and me.get("authenticated") is False and me.get("user") is None
          and "csrf_token" not in me, "anonymous session is not authenticated")

    status, _, body = fetch("/api/auth/status")
    auth = as_json(body)
    check(status == 200 and auth.get("available") is True,
          "registration/login persistence is ready (auth status)")
    if auth.get("mode") == "demo":
        print("::warning::Auth reports demo persistence; user data may not survive restart")

    for path, expected_next in (
        ("/admin", "/admin"),
        ("/admin/content", "/admin/content"),
    ):
        status, headers, _ = fetch(path)
        location = headers.get("Location", "")
        destination = urlparse(location)
        matches_redirect = (status in (302, 303, 307, 308)
                            and destination.path == "/login"
                            and parse_qs(destination.query).get("next") == [expected_next])
        check(matches_redirect, f"anonymous {path} redirects to login")
        check("no-store" in headers.get("Cache-Control", ""),
              f"anonymous {path} response is not cached")

    for path in (
        "/api/admin/overview",
        "/api/admin/content?kind=site",
        "/api/admin/media",
        "/api/admin/tags",
        "/api/admin/seo/readiness",
        "/api/admin/seo/final-audit",
    ):
        status, _, _ = fetch(path)
        check(status == 401, f"anonymous {path.split('?')[0]} denies private data (401)")

    for path, expected_type in (
        ("/assets/cms.js", "javascript"),
        ("/assets/cms.css", "css"),
    ):
        status, headers, body = fetch(path)
        check(status == 200 and expected_type in headers.get("Content-Type", "").lower()
              and len(body) > 100,
              f"CMS {path.rsplit('.', 1)[-1].upper()} resource loads with correct content type")

    # V78: real public HTTP read-only acceptance; no browser/Playwright.
    # Ensure the deployed SEO content is not just client-side placeholders.
    for path, expected in (
        ("/websites/vast", b"Vast"),
        ("/sections/fictiv-process-stages", b"Fictiv"),
        ("/insights/industrial-rfq-journey", b"RFQ"),
    ):
        status, headers, body = fetch(path)
        html = body.decode("utf-8", "replace")
        check(status == 200 and expected.lower() in body.lower()
              and 'rel="canonical"' in html and "application/ld+json" in html,
              f"public {path} has crawlable canonical and JSON-LD HTML")
        check("text/html" in headers.get("Content-Type", "").lower(),
              f"public {path} serves HTML content type")

    status, headers, body = fetch("/api/source-library")
    sources = as_json(body)
    check(status == 200 and len(sources.get("sites", [])) >= 80
          and any(row.get("id") == "vast" for row in sources.get("sites", [])),
          "published website catalog includes real source records")
    status, headers, body = fetch("/api/module-library")
    modules = as_json(body)
    check(status == 200 and len(modules.get("modules", [])) >= 170
          and any(row.get("id") == "fictiv-process-stages"
                  for row in modules.get("modules", [])),
          "published section catalog includes real source modules")

    import xml.etree.ElementTree as ET
    status, _, body = fetch("/sitemap.xml")
    try:
        root = ET.fromstring(body)
        locs = {n.text for n in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
        sitemap_ok = bool(root.tag.endswith("urlset"))
    except ET.ParseError:
        sitemap_ok, locs = False, set()
    check(status == 200 and sitemap_ok and
          ORIGIN + "/websites/vast" in locs and
          ORIGIN + "/insights/industrial-rfq-journey" in locs,
          "public sitemap contains indexable case and research URLs")

    status, headers, body = fetch("/robots.txt")
    if STAGING:
        check(status == 200 and b"Disallow: /admin" in body
              and not re.search(rb"(?im)^sitemap:", body)
              and "no-store" in headers.get("Cache-Control", ""),
              "staging robots.txt excludes admin and advertises no sitemap")
    else:
        check(status == 200 and ("Sitemap: " + ORIGIN + "/sitemap.xml").encode() in body
              and b"Disallow: /admin" in body,
              "robots.txt provides canonical sitemap and admin exclusion")
    status, _, body = fetch("/llms.txt")
    check(status == 200 and b"/sitemap.xml" in body
          and b"/websites)" in body,
          "AI discovery file exposes real public references")
    status, _, body = fetch("/feed.xml")
    try:
        channel = ET.fromstring(body).find("channel")
        rss_ok = channel is not None and len(channel.findall("item")) > 0
    except ET.ParseError:
        rss_ok = False
    check(status == 200 and rss_ok,
          "research RSS is valid XML with published items")

    # V89: public content is revalidated; private data must never be cached here.
    for path in ("/api/source-library","/api/module-library","/assets/patterns.json","/assets/articles.json"):
        status,headers,body=fetch(path)
        etag=headers.get("ETag","")
        check(status==200 and bool(etag) and headers.get("X-Atlas-Catalog")=="published",
              f"{path} returns a published representation ETag")
        if etag:
            code,revalidated,response_body=fetch(path,{"If-None-Match":etag})
            returned=revalidated.get("ETag","")
            matches=weak_etag(etag) is not None and weak_etag(returned)==weak_etag(etag)
            if code != 304 or response_body or not matches:
                print(f"REVALIDATION_DIAG {path} status={code} bytes={len(response_body)} "
                      f"sent_etag={etag!r} returned_etag={returned!r} "
                      f"cache_control={revalidated.get('Cache-Control', '')}")
            check(code==304 and not response_body and matches,
                  f"{path} supports conditional revalidation without a body")
            stale_code,stale_headers,stale_body=fetch(path,{"If-None-Match":'W/"atlas-stale-validator"'})
            check(stale_code==200 and bool(stale_body)
                  and weak_etag(etag) is not None
                  and weak_etag(stale_headers.get("ETag"))==weak_etag(etag),
                  f"{path} returns the published body for an unmatched validator")

    # V85: cross-check deployed article, topic, canonical, citation and discovery.
    v82_paths=("/insights/industrial-technical-download-center",
               "/insights/industrial-product-model-comparison")
    for path in v82_paths:
        status,headers,body=fetch(path)
        html=body.decode("utf-8","replace")
        check(status==200 and 'rel="canonical" href="'+ORIGIN+path+'"' in html
              and 'id="insight-section-1"' in html and 'id="insight-takeaways"' in html
              and ('aria-label="研究来源"' in html or 'aria-label="Research sources"' in html or 'aria-label="Sources"' in html) and "<table" in html,
              f"V85 {path} has canonical, citable sections and source-backed body")
        check(ORIGIN+path in locs,f"V85 {path} is present in the live sitemap")
    status,_,body=fetch("/topics/automation")
    check(status==200 and all(path in body.decode("utf-8","replace") for path in v82_paths),
          "V85 automation topic contains both new published studies")
    status,_,body=fetch("/websites/vention")
    check(status==200 and b"/insights/industrial-product-model-comparison" in body,
          "V85 case page contains an explicit research backlink")
    status,_,body=fetch("/llms.txt")
    check(status==200 and all(path.encode() in body for path in v82_paths),
          "V85 AI discovery index exposes both new public studies")
    status,headers,body=fetch("/insights/nonexistent-v85-qa")
    check(status==404 and "noindex" in headers.get("X-Robots-Tag","").lower()
          and b'rel="canonical"' not in body,
          "V85 unpublished route returns 404 noindex without canonical")

    # The four V77 cards are genuine, exact-pixel WebP files; read only
    # the response signature here, with geometry verified in Docker tests.
    for sid in ("vast", "figure-robotics", "fictiv", "skydio"):
        path = f"/screenshots/featured/{sid}-800.webp"
        status, headers, data = fetch(path)
        print("V78_ASSET_DIAG",sid,"http",status,"type",headers.get("Content-Type",""),"encoding",headers.get("Content-Encoding",""),"head",repr(data[:12]),"bytes",len(data))
        check(status == 200 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
              and "image/webp" in headers.get("Content-Type", "").lower(),
              f"Retina card {sid} is deployed as a genuine WebP")

    status, _, body = fetch("/assets/app.js?v=retina-v77-1")
    check(status == 200 and b"function featuredCardImage(s)" in body,
          "active frontend contains retina image routing")

    # V123–V125: bilingual release acceptance, without browser automation.
    for path in ("/", "/websites/vast", "/sections/fictiv-process-stages",
                 "/insights/industrial-rfq-journey", "/directory", "/methodology"):
        for prefix,lang in (("", "en"), ("/zh", "zh-CN")):
            target=prefix+path
            status,headers,body=fetch(target)
            html=body.decode("utf-8","replace")
            check(status==200 and headers.get("Content-Language")==lang
                  and '<html lang="'+lang+'">' in html,
                  f"{target} has the requested locale")
            check('rel="canonical" href="'+ORIGIN+target+'"' in html
                  and all('hreflang="'+code+'"' in html for code in ("en","zh-CN","x-default")),
                  f"{target} has self-canonical and paired hreflang")
    for prefix in ("","/zh"):
        for path in ("/account","/collections","/board","/login","/register",
                     "/forgot-password","/reset-password","/compare"):
            status,headers,_=fetch(prefix+path)
            check(status==200 and "noindex" in headers.get("X-Robots-Tag","").lower(),
                  f"{prefix+path} remains non-indexable")
        status,headers,_=fetch(prefix+"/not-found-v125-release")
        check(status==404 and "noindex" in headers.get("X-Robots-Tag","").lower(),
              f"{prefix or '/'} missing page has HTTP 404")
    for path in ("/sitemap-zh.xml","/feed-en.xml","/feed-zh.xml"):
        status,_,body=fetch(path)
        try:
            document=ET.fromstring(body)
            valid=len(document)>0
        except ET.ParseError:
            valid=False
        check(status==200 and valid,f"{path} returns parseable nonempty XML")
    for path in ("/llms-en.txt","/llms-zh.txt"):
        status,_,body=fetch(path)
        check(status==200 and b"/websites" in body,f"{path} exposes public research")
    status,headers,body=fetch("/assets/responsive-media-v116.json")
    manifest=as_json(body)
    check(status==200 and bool(manifest) and "no-cache" in headers.get("Cache-Control",""),
          "responsive media manifest is available and revalidated")
    sample=next((variant.get("url") for entry in manifest.values() if isinstance(entry,dict)
                 for variant in entry.get("variants",[]) if isinstance(variant,dict)
                 and re.fullmatch(r"/screenshots/responsive/(sites|modules)/[a-zA-Z0-9_-]+-[0-9a-f]{16}-(480|800|1280)\.webp",str(variant.get("url","")))),None)
    check(bool(sample),"manifest contains a valid hashed derivative")
    if sample:
        status,headers,body=fetch(sample)
        check(status==200 and body[:4]==b"RIFF" and body[8:12]==b"WEBP"
              and "max-age=604800" in headers.get("Cache-Control",""),
              "responsive WebP is served with the expected cache policy")
    status,headers,_=fetch("/screenshots/sites/vast.webp")
    check(status==200 and "no-cache" in headers.get("Cache-Control",""),
          "mutable original screenshot is revalidated")

    failures = sum(not ok for ok, _ in RESULTS)
    print(f"Live smoke: {len(RESULTS)-failures}/{len(RESULTS)} checks passed.")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (TimeoutError, URLError, OSError, ValueError) as exc:
        print(f"::error::Could not reach live preview: {type(exc).__name__}: {exc}")
        sys.exit(1)
