#!/usr/bin/env python3
"""V79 truthful media-quality inventory from packaged public source files.

The report is for editorial review; it never generates pictures, rewrites
published CMS snapshots or calls a third-party URL.
"""
from __future__ import annotations
import json
from datetime import datetime,timezone
from pathlib import Path
from PIL import Image,UnidentifiedImageError

BASE=Path(__file__).resolve().parent
SITE=BASE/"app"/"source_index.json"
MODULE=BASE/"app"/"module_catalog.json"
OUTPUT=BASE/"reports"/"media-quality-v79.json"

def dimensions(path):
    if not path.is_file():return None
    try:
        with Image.open(path) as image:
            size=image.size
            fmt=image.format
            image.verify()
        if fmt not in ("WEBP","JPEG","PNG"):return None
        return {"width":size[0],"height":size[1],"bytes":path.stat().st_size,
                "format":fmt}
    except (OSError,ValueError,UnidentifiedImageError):
        return None

def scan():
    source=json.loads(SITE.read_text(encoding="utf-8"))
    modules=json.loads(MODULE.read_text(encoding="utf-8"))
    records={"site":[],"module":[]}
    for row in source["sites"]:
        slug=row["id"]
        p=BASE/"screenshots"/"sites"/(slug+".webp")
        shape=dimensions(p)
        records["site"].append({"id":slug,
              "path":"/screenshots/sites/"+slug+".webp",
              "status":"present" if shape else ("invalid" if p.exists() else "missing"),
              "size":shape,
              "low_pixels":bool(shape and (shape["width"]<1080 or shape["height"]<650)),
              "large_file":bool(shape and shape["bytes"]>1_500_000)})
    for row in modules:
        slug=row["id"]
        name=row.get("image_file") or (slug+".webp")
        if not isinstance(name,str) or "/" in name or "\\" in name or ".." in name:
            shape=None;p=None
        else:
            p=BASE/"screenshots"/"modules"/name
            shape=dimensions(p)
        records["module"].append({"id":slug,"site_id":row.get("site_id"),
              "path":"/screenshots/modules/"+name if isinstance(name,str) else "",
              "status":"present" if shape else ("invalid" if p and p.exists() else "missing"),
              "size":shape,
              "low_pixels":bool(shape and (shape["width"]<750 or shape["height"]<330)),
              "large_file":bool(shape and shape["bytes"]>1_500_000)})
    summary={}
    for kind,items in records.items():
        summary[kind]={
           "total":len(items),
           "present":sum(x["status"]=="present" for x in items),
           "missing":[x["id"] for x in items if x["status"]=="missing"],
           "invalid":[x["id"] for x in items if x["status"]=="invalid"],
           "low_pixels":[x["id"] for x in items if x["low_pixels"]],
           "large_files":[x["id"] for x in items if x["large_file"]]
        }
    return {"kind":"public_source_snapshot_only",
            "note":"No approved CMS media overrides or external HTTP checks are represented here.",
            "generated_at":datetime.now(timezone.utc).isoformat(),
            "summary":summary,"images":records}

def main():
    report=scan()
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    OUTPUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",
                      encoding="utf-8")
    print("V79_AUTHENTIC_MEDIA_INVENTORY",json.dumps(
        report["summary"],ensure_ascii=False),flush=True)
    return report

if __name__=="__main__":main()
