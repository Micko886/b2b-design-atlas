"""Install only reviewed V96 captures; preserve source pixels and CMS overlays."""
import hashlib,json
from pathlib import Path
from PIL import Image
from install_reviewed_v95 import append_once,read,write
BASE=Path(__file__).resolve().parent
def main():
    manifest=read(BASE/"reports"/"reviewed-captures-v96.json")
    assets={a["id"]:a for a in manifest["assets"]}
    for asset in assets.values():
        path=BASE/asset["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest()!=asset["sha256"]:
            raise ValueError("Reviewed asset hash mismatch: "+asset["id"])
        with Image.open(path) as image:
            if image.format!="WEBP" or image.size!=(1600,1000):
                raise ValueError("Native capture dimensions invalid")
    source=read(BASE/"app"/"source_index.json")
    modules=read(BASE/"app"/"module_catalog.json")
    for row in manifest["sites"]:
        append_once(source["sites"],row)
    for row in manifest["modules"]:
        asset=next(a for a in assets.values() if "/"+a["path"]==row["source_capture"])
        if asset["source_url"]!=row["url"] or asset["crop_px"]!=row["crop_px"]:
            raise ValueError("Module source or crop differs from reviewed capture")
        left,top,right,bottom=row["crop_px"]
        if not (0<=left<right<=1600 and 0<=top<bottom<=1000):
            raise ValueError("Crop outside native capture")
        target=BASE/row["screenshot_url"].lstrip("/")
        target.parent.mkdir(parents=True,exist_ok=True)
        with Image.open(BASE/asset["path"]) as image:
            image.crop(tuple(row["crop_px"])).convert("RGB").save(target,"WEBP",quality=92,method=6)
        append_once(modules,row)
    write(BASE/"app"/"source_index.json",source)
    write(BASE/"app"/"module_catalog.json",modules)
    print("V96 installed",len(manifest["sites"]),"reviewed sites and",len(manifest["modules"]),"native crops")
if __name__=="__main__":main()
