"""Install reviewed native WebP captures, preserving existing site covers."""
import hashlib
import json
from pathlib import Path
from PIL import Image

BASE=Path(__file__).resolve().parent

def main():
    manifest=json.loads((BASE/"reports/reviewed-captures-v146.json").read_text(encoding="utf-8"))
    assert manifest["status"]=="visually_reviewed"
    source_path=BASE/"app/source_index.json"
    modules_path=BASE/"app/module_catalog.json"
    source=json.loads(source_path.read_text(encoding="utf-8"))
    modules=json.loads(modules_path.read_text(encoding="utf-8"))
    for item in manifest["captures"]:
        sid=item["id"]
        raw_path=BASE/item["source_file"]
        assert hashlib.sha256(raw_path.read_bytes()).hexdigest()==item["sha256"], sid
        existing=[r for r in source["sites"] if r["id"]==sid]
        assert len(existing)<=1,sid
        new=not existing
        if new:
            row=dict(item["site"])
            assert row["id"]==sid and row["url"]==item["source_url"],sid
            assert not any(r.get("domain","").removeprefix("www.")==row["domain"] for r in source["sites"]),sid
            assert item["cover_crop_px"],sid
            source["sites"].append(row)
        else:
            row=existing[0]
        module=dict(item["module"])
        assert module["site_id"]==sid and module["url"]==item["source_url"],sid
        cover=BASE/"screenshots/sites"/(sid+".webp")
        crop=BASE/"screenshots/modules"/(module["id"]+".webp")
        with Image.open(raw_path) as im:
            assert im.format=="WEBP" and list(im.size)==manifest["native_size"],sid
            def save_bounds(bounds,dest):
                l,t,r,b=bounds
                assert 0<=l<r<=im.width and 0<=t<b<=im.height and r-l>=1080 and b-t>=330,sid
                im.crop((l,t,r,b)).convert("RGB").save(dest,"WEBP",quality=95,method=6)
            if new:
                assert not cover.exists(),sid
                save_bounds(item["cover_crop_px"],cover)
                row["screenshot_url"]="/screenshots/sites/"+cover.name
                row["capture_source_url"]=item["source_url"]
                row["capture_observed_at"]=item["captured_at"]
                row["capture_crop_px"]=item["cover_crop_px"]
            save_bounds(module["crop_px"],crop)
        module["image_file"]=crop.name
        module["screenshot_url"]="/screenshots/modules/"+crop.name
        module["source_capture"]="/"+item["source_file"]
        module["capture_observed_at"]=item["captured_at"]
        old=[r for r in modules if r["id"]==module["id"]]
        if old:
            assert old==[module],module["id"]
        else:
            modules.append(module)
        print("V146_REVIEWED_CAPTURE",json.dumps({"site":sid,"new_site":new,"module":module["id"],"crop_size":[module["crop_px"][2]-module["crop_px"][0],module["crop_px"][3]-module["crop_px"][1]]}),flush=True)
    for path,obj in ((source_path,source),(modules_path,modules)):
        path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
