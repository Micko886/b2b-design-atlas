#!/usr/bin/env python3
"""V79 capture *missing real website evidence*, not browser tests.

Reads official source URLs from the original versioned site catalog. Only a
validated, genuine Chromium capture of the exact site may fill a missing cover.
Do not replace screenshots when a website blocks automated access.
"""
from __future__ import annotations
import asyncio
import io
import json
import re
import tarfile
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image,ImageStat
from playwright.async_api import async_playwright

ROOT=Path(__file__).resolve().parents[1]
ARCHIVE=ROOT/"atlas-source-v23.tar.gz"
SCREENS=ROOT/"screenshots"/"sites"
REPORT=ROOT/"screenshots"/"quality-v79"/"capture-report.json"
# Same official company domains only; record the exact captured URL on success.
TARGETS={
 "molex":("molex.com",("https://www.molex.com/en-us/","https://www.molex.com/")),
 "festo":("festo.com",("https://www.festo.com/us/en/","https://www.festo.com/"))
}
REJECT=re.compile(r"reject all|reject optional|decline all|necessary only|only essential|do not accept",re.I)
ACCEPT=re.compile(r"accept all|allow all|accept cookies|agree|okay|got it",re.I)
BLOCKED=re.compile(r"just a moment|checking your browser|captcha|access denied|"
                   r"verify you are human|robot check|enable javascript",re.I)

def sources():
    with tarfile.open(ARCHIVE,"r:gz") as bundle:
        matches=[m for m in bundle.getmembers() if m.isfile()
                 and m.name.lstrip("./").endswith("app/source_index.json")]
        if len(matches)!=1:raise ValueError("Expected exactly one source catalog in archive")
        f=bundle.extractfile(matches[0])
        if f is None:raise ValueError("Original catalog not in archive")
        rows=json.load(f)["sites"]
    sites={r["id"]:r for r in rows}
    for slug,(domain,alternates) in TARGETS.items():
        url=sites[slug]["url"]
        p=urlsplit(url)
        host=(p.hostname or "").lower()
        if p.scheme!="https" or not (host==domain or host.endswith("."+domain)):
            raise ValueError("Unexpected canonical source "+slug+": "+url)
    return sites

async def dismiss(page):
    for pattern in (REJECT,ACCEPT):
        for frame in page.frames:
            try:
                btn=frame.get_by_role("button",name=pattern).first
                if await btn.count() and await btn.is_visible(timeout=500):
                    await btn.click(timeout=2500)
                    await page.wait_for_timeout(550)
                    return True
            except Exception:pass
    return False

def variation(img):
    sample=img.resize((96,64),Image.Resampling.BILINEAR).convert("RGB")
    return max(ImageStat.Stat(sample).stddev)

async def capture(browser,slug,url,domain,alternates):
    dest=SCREENS/(slug+".webp")
    if dest.is_file():
        with Image.open(dest) as existing:
            if existing.width>=1440 and existing.height>=800:
                return {"site":slug,"url":url,"status":"verified-existing",
                        "pixels":list(existing.size)}
        raise ValueError("Noncompliant existing image requires manual review: "+slug)
    reasons=[]
    # The canonical category page is tried first. If it blocks browser capture,
    # an accessible official homepage is acceptable as the company case cover,
    # but provenance always exposes which URL was actually captured.
    for capture_url in (url,*alternates):
        p=urlsplit(capture_url)
        host=(p.hostname or "").lower()
        if p.scheme!="https" or not (host==domain or host.endswith("."+domain)):
            reasons.append("Rejected off-source alternate "+capture_url)
            continue
        page=await browser.new_page(viewport={"width":1440,"height":920},
             device_scale_factor=2,locale="en-US",color_scheme="light")
        try:
            resp=await page.goto(capture_url,wait_until="domcontentloaded",timeout=30000)
            if not resp or resp.status>=400:
                raise ValueError("HTTP "+str(resp.status if resp else "no-response"))
            actual=(urlsplit(page.url).hostname or "").lower()
            if actual!=domain and not actual.endswith("."+domain):
                raise ValueError("Unexpected external redirect to "+actual)
            await page.wait_for_timeout(2300)
            await dismiss(page)
            await page.keyboard.press("Escape")
            await page.mouse.move(1410,900)
            await page.evaluate("""async () => {
              document.querySelectorAll('img[loading="lazy"]').forEach(x => {x.loading='eager'});
              if(document.fonts)await document.fonts.ready;
            }""")
            await page.wait_for_timeout(1400)
            title=(await page.title())[:180]
            body=(await page.locator("body").inner_text(timeout=5000))[:2400]
            if BLOCKED.search(title+" "+body[:650]) or len(body.strip())<95:
                raise ValueError("No verified visible public content / bot challenge")
            png=await page.screenshot(type="png",full_page=False,animations="disabled",
                                      timeout=20000)
            with Image.open(io.BytesIO(png)) as frame:
                im=frame.convert("RGB")
            if im.size!=(2880,1840) or variation(im)<12:
                raise ValueError("Incorrect pixel density or blank/low-variation screenshot")
            temp=dest.with_suffix(".v79.tmp")
            try:
                im.save(temp,"WEBP",quality=90,method=6)
                with Image.open(temp) as check:
                    if check.size!=(2880,1840) or check.format!="WEBP":
                        raise ValueError("Image codec or dimensions mismatch")
                temp.replace(dest)
            finally:temp.unlink(missing_ok=True)
            return {"site":slug,"url":url,"captured_url":page.url,
                    "capture_type":"canonical-page" if capture_url==url else "official-homepage",
                    "status":"captured","pixels":[2880,1840],
                    "bytes":dest.stat().st_size,
                    "captured_at":datetime.now(timezone.utc).isoformat()}
        except Exception as exc:
            reasons.append(capture_url+": "+(str(exc) or type(exc).__name__)[:140])
        finally:await page.close()
    return {"site":slug,"url":url,"status":"not-captured",
            "reason":"; ".join(reasons)[:550]}

async def main():
    catalog=sources()
    async with async_playwright() as playwright:
        browser=await playwright.chromium.launch(channel="chrome",headless=True,
                                                  args=["--no-sandbox","--disable-dev-shm-usage","--disable-http2"])
        try:
            result=[]
            for slug,(domain,alternates) in TARGETS.items():
                outcome=await capture(browser,slug,catalog[slug]["url"],domain,alternates)
                result.append(outcome)
                print("V79_SOURCE_IMAGE",json.dumps(outcome,ensure_ascii=False),flush=True)
        finally:await browser.close()
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    REPORT.write_text(json.dumps({"method":"Original public company-domain browser capture at 2x DPR; may use an explicitly reported official homepage if the catalog page blocks access; no generated images",
                   "results":result},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    good=sum(x["status"] in ("captured","verified-existing") for x in result)
    print("V79_AUTHENTIC_SITE_COVERS",good,"of",len(result),flush=True)
    # Preserve not-captured records instead of inventing an image or claiming success.

if __name__=="__main__":asyncio.run(main())
