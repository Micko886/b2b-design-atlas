#!/usr/bin/env python3
"""Capture a reviewed intake page with a real local Chromium session.

Requires selenium, Pillow and a compatible local Chrome/Chromium + chromedriver.
Never publishes, alters the live catalog, bypasses consent or solves challenges.
A human must review each output before it can be used as an Atlas screenshot.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
INTAKE=ROOT/"reports"/"editorial-intake-v95.json"

def host(url):
    parsed=urlsplit(url)
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Only reviewed HTTPS pages are permitted")
    return parsed.hostname.lower().removeprefix("www.")

def candidate_page(candidate_id,index):
    intake=json.loads(INTAKE.read_text(encoding="utf-8"))
    row=next((x for x in intake["candidates"] if x["id"]==candidate_id),None)
    if row is None or not re.fullmatch(r"[a-z0-9-]+",candidate_id):
        raise ValueError("Unknown intake candidate")
    if not 1<=index<=len(row["pages"]):
        raise ValueError("Page index out of range")
    page=row["pages"][index-1]
    if host(page["url"])!=host(row["url"]):
        raise ValueError("Unexpected intake domain")
    return page

def encode_capture(raw,width,height):
    from PIL import Image
    with Image.open(io.BytesIO(raw)) as image:
        image.load()
        if image.format!="PNG" or image.width<width or image.height<height:
            raise ValueError("Capture does not meet native viewport requirements")
        output=io.BytesIO()
        image.convert("RGB").save(output,format="WEBP",quality=90,method=6)
        return output.getvalue(),image.size

def is_browser_error(title,body):
    if not title.strip() or re.search(r"access denied|just a moment|captcha|verify you are human|403 forbidden|404 not found",title,re.I):
        return True
    return bool(re.search(r"ERR_[A-Z0-9_]+|This site can.t be reached|This webpage is not available",body[:1500],re.I))

def capture(candidate,index,destination):
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.support.ui import WebDriverWait
    page=candidate_page(candidate,index)
    target=destination.resolve()
    if target==ROOT.resolve() or ROOT.resolve() in target.parents:
        raise ValueError("Store review captures outside the repository and public assets")
    target.mkdir(parents=True,exist_ok=True)
    stem=f"{candidate}-{index:02d}"
    path=target/(stem+".webp")
    manifest=target/(stem+".json")
    if path.exists() or manifest.exists():
        raise FileExistsError("Capture already exists; use a fresh review directory")
    opts=webdriver.ChromeOptions()
    opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1600,1000")
    opts.add_argument("--force-device-scale-factor=1")
    opts.add_argument("--disable-extensions")
    if os.environ.get("ATLAS_CHROME_BINARY"):opts.binary_location=os.environ["ATLAS_CHROME_BINARY"]
    driver_path=os.environ.get("ATLAS_CHROMEDRIVER")
    if not driver_path:
        raise ValueError("Set ATLAS_CHROMEDRIVER to an installed compatible driver")
    with tempfile.TemporaryDirectory(prefix="atlas-capture-") as profile:
        opts.add_argument("--user-data-dir="+profile)
        driver=webdriver.Chrome(service=Service(driver_path),options=opts)
        try:
            driver.set_page_load_timeout(35)
            driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",{
                "width":1600,"height":1000,"deviceScaleFactor":1,"mobile":False})
            driver.get(page["url"])
            WebDriverWait(driver,15).until(lambda d:d.execute_script("return document.readyState")== "complete")
            driver.set_script_timeout(8)
            driver.execute_async_script("const done=arguments[0]; Promise.race([document.fonts.ready,new Promise(r=>setTimeout(r,4000))]).then(()=>done())")
            final=driver.current_url
            if host(final)!=host(page["url"]):
                raise ValueError("Redirect left the reviewed domain")
            title=driver.title
            if is_browser_error(title,driver.execute_script("return document.body?.innerText || ''")):
                raise ValueError("Possible blocked or error page; no capture accepted")
            viewport=driver.execute_script("return [innerWidth,innerHeight,devicePixelRatio]")
            if viewport[0]<1440 or viewport[1]<900:
                raise ValueError("Actual viewport is below required dimensions")
            data,size=encode_capture(driver.get_screenshot_as_png(),1440,900)
            record={"candidate":candidate,"page_index":index,"requested_url":page["url"],
                    "actual_url":final,"page_title":title,"captured_at":datetime.now(timezone.utc).isoformat(),
                    "viewport":{"width":viewport[0],"height":viewport[1],"device_pixel_ratio":viewport[2]},
                    "image":{"file":path.name,"format":"WEBP","width":size[0],"height":size[1],
                             "sha256":hashlib.sha256(data).hexdigest()},
                    "task":page["task"],"status":"visual_review_required",
                    "alt_text":None,"editorial_observation":None,"crop_bounds":None,
                    "note":"Not a published case; verify content, consent overlays and image before approval."}
        finally:
            driver.quit()
    with path.open("xb") as f:f.write(data)
    with manifest.open("x",encoding="utf-8") as f:json.dump(record,f,ensure_ascii=False,indent=2)
    print(manifest)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate")
    parser.add_argument("--page",type=int,default=1)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    capture(args.candidate,args.page,args.output)

if __name__=="__main__":
    main()
