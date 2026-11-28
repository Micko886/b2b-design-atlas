"""Install one editor-reviewed, hash-verified source capture during the image build."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from PIL import Image

BASE=Path(__file__).resolve().parent
SOURCE=BASE/"app"/"source_index.json"
MODULES=BASE/"app"/"module_catalog.json"
CAPTURE=BASE/"screenshots"/"sites"/"sendcutsend.webp"
CROP=BASE/"screenshots"/"modules"/"sendcutsend-hero.webp"
HASH="6be6c567b240558f72d6288f85fd8a30c34a5643e2babbb41abaf07069dfb972"
ORIGINAL="https://sendcutsend.com/"
SITE={
 "id":"sendcutsend","name":"SendCutSend","url":ORIGINAL,
 "domain":"sendcutsend.com","sector":"Manufacturing",
 "focus":"定制板材加工与 CNC 制造服务",
 "model":"按项目需求提供定制制造服务",
 "summary":"SendCutSend 是面向定制零件加工需求的制造服务网站。本次真实首页采集显示深色加工场景背景、大字号白色价值主张、红色行动按钮，以及材料、服务、资源、搜索和登录等清晰入口。设计研究关注首页如何同时满足采购人员的服务发现和已有需求者的下一步行动。页面宣传不代表独立验证的加工能力或交期。",
 "takeaway":"让核心服务与主要行动保持清晰对比；在顶部导航保留材料、服务、资源等研究入口，使尚未确定工艺的访客不必立即进入询价。",
 "visual_style":"深色工业影像、居中大字排版、高对比红色 CTA",
 "design_strengths":["高对比度价值主张与主要行动","材料、服务和资源分层导航","搜索入口与主要转化入口并存"],
 "featured":False,"curation_batch":"v95-reviewed",
 "screenshot_url":"/screenshots/sites/sendcutsend.webp",
 "seo_title":"SendCutSend 官网设计案例：数字制造与询价入口",
 "seo_description":"基于真实 1600×1000 首页截图，研究 SendCutSend 的工业影像、价值主张、材料与服务导航、高对比行动按钮及采购入口设计。",
 "seo_keywords":"SendCutSend,数字制造,B2B 网站设计,工业服务,询价入口"
}
MODULE={
 "id":"sendcutsend-hero","site_id":"sendcutsend",
 "title":"SendCutSend · 价值主张与询价入口",
 "category":"Hero","type":"Hero","url":ORIGINAL,
 "summary":"首页首屏以深色加工场景衬托居中的大字号价值主张，短描述指出板材加工与 CNC 制造服务，红色主要按钮集中引导下一步。该模块截取真实首页主体区域，不包含顶部导航与下一屏留白；页面宣传内容未作独立性能或交期验证。",
 "lesson":"先用一句具体价值主张说明服务，再以单一高对比行动承接需求；让背景图服务于文字可读性，而非争夺注意力。",
 "image_file":"sendcutsend-hero.webp",
 "screenshot_url":"/screenshots/modules/sendcutsend-hero.webp",
 "source_capture":"/screenshots/sites/sendcutsend.webp",
 "crop_px":[0,80,1584,940],
 "seo_title":"SendCutSend 首页首屏设计：工业背景与主要 CTA",
 "seo_description":"真实 SendCutSend 首页首屏裁切研究，分析工业加工影像、居中标题、服务说明和红色主要行动按钮的视觉层次。"
}

def read(path):return json.loads(path.read_text(encoding="utf-8"))
def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def append_once(rows,record):
    matches=[x for x in rows if x.get("id")==record["id"]]
    if matches:
        if matches!=[record]:raise ValueError("Existing record conflicts with approved capture")
        return
    rows.append(record)

def main():
    if hashlib.sha256(CAPTURE.read_bytes()).hexdigest()!=HASH:
        raise ValueError("Reviewed screenshot hash mismatch")
    with Image.open(CAPTURE) as image:
        if image.format!="WEBP" or image.size!=(1600,1000):
            raise ValueError("Expected exact native capture dimensions")
        CROP.parent.mkdir(parents=True,exist_ok=True)
        image.crop(tuple(MODULE["crop_px"])).convert("RGB").save(CROP,"WEBP",quality=92,method=6)
    source=read(SOURCE);modules=read(MODULES)
    append_once(source["sites"],SITE)
    append_once(modules,MODULE)
    write(SOURCE,source);write(MODULES,modules)
    print("V95 installed 1 reviewed source and 1 native crop")

if __name__=="__main__":main()
