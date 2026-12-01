"""Install reviewed V144 captures at native pixel size, with source provenance."""
import hashlib
import json
from pathlib import Path
from PIL import Image

BASE=Path(__file__).resolve().parent
def main():
    manifest=json.loads((BASE/"reports/reviewed-captures-v144.json").read_text(encoding="utf-8"))
    assert manifest["status"]=="visually_reviewed"
    source_path=BASE/"app/source_index.json"
    modules_path=BASE/"app/module_catalog.json"
    source=json.loads(source_path.read_text(encoding="utf-8"))
    modules=json.loads(modules_path.read_text(encoding="utf-8"))
    for item in manifest["captures"]:
        sid=item["id"]
        source_file=BASE/item["source_file"]
        raw=source_file.read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==item["git_blob"], sid
        matches=[r for r in source["sites"] if r["id"]==sid]
        if matches:
            assert len(matches)==1,sid
            row=matches[0]
            if "site" in item:
                assert row.get("url")==item["site"]["url"],sid
        else:
            row=dict(item["site"])
            assert row["id"]==sid and row["url"]==item["source_url"],sid
            assert not any(r.get("domain")==row.get("domain") for r in source["sites"]),sid
            source["sites"].append(row)
        module=dict(item["module"])
        assert module["site_id"]==sid
        cover=BASE/"screenshots/sites"/(sid+".webp")
        crop=BASE/"screenshots/modules"/(module["id"]+".webp")
        with Image.open(source_file) as im:
            assert im.format=="JPEG" and list(im.size)==manifest["native_size"],sid
            l,t,r,b=module["crop_px"]
            assert 0<=l<r<=im.width and 0<=t<b<=im.height and r-l>=1080 and b-t>=330
            if item.get("cover",True):
                im.convert("RGB").save(cover,"WEBP",quality=94,method=6)
            im.crop((l,t,r,b)).convert("RGB").save(crop,"WEBP",quality=94,method=6)
        if item.get("cover",True):
            row["screenshot_url"]="/screenshots/sites/"+cover.name
            row["capture_source_url"]=item["source_url"]
            row["capture_observed_at"]=item["captured_at"]
        module["image_file"]=crop.name
        module["screenshot_url"]="/screenshots/modules/"+crop.name
        module["source_capture"]="/"+item["source_file"]
        module["capture_observed_at"]=item["captured_at"]
        existing=[x for x in modules if x["id"]==module["id"]]
        if existing:
            assert existing==[module],module["id"]
        else:
            modules.append(module)
        print("V144_REVIEWED_CAPTURE",json.dumps({"site":sid,"module":module["id"],"native_size":manifest["native_size"],"crop_size":[r-l,b-t],"source_url":item["source_url"]}),flush=True)
    for path, obj in ((source_path,source),(modules_path,modules)):
        path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
