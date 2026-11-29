"""Replace the Fictiv process module with a verified native-pixel crop only."""
import hashlib,json,re
from pathlib import Path
from PIL import Image
BASE=Path(__file__).resolve().parent
def main():
    manifest=json.loads((BASE/"reports/reviewed-recapture-v117.json").read_text())
    assert manifest["status"]=="visually_reviewed" and manifest["id"]=="fictiv-process-stages"
    source=BASE/manifest["source_path"]
    assert hashlib.sha256(source.read_bytes()).hexdigest()==manifest["source_sha256"]
    module_path=BASE/"app/module_catalog.json"
    rows=json.loads(module_path.read_text())
    row=next(r for r in rows if r["id"]==manifest["id"])
    assert row["site_id"]==manifest["site_id"] and row["url"]==manifest["source_url"]
    # Legacy catalog rows may carry image_file but not screenshot_url.
    # Derive the canonical path, but reject any conflicting explicit URL.
    name=row["image_file"]
    assert isinstance(name,str) and re.fullmatch(r"[a-zA-Z0-9_-]+\.webp",name), f"Unsafe module image filename: {name!r}"
    expected="/screenshots/modules/"+name
    assert row.get("screenshot_url") in (None,"",expected), "Conflicting module screenshot URL"
    assert (BASE/expected.lstrip("/")).is_file(), "Original module image missing"
    left,top,right,bottom=manifest["crop_px"]
    with Image.open(source) as im:
        assert list(im.size)==manifest["native_size"] and im.format=="WEBP"
        assert 0<=left<right<=im.width and 0<=top<bottom<=im.height
        assert right-left>=1080 and bottom-top>=330
        crop=im.crop((left,top,right,bottom)).convert("RGB")
        crop.save(BASE/expected.lstrip("/"),"WEBP",quality=94,method=6)
    row["screenshot_url"]=expected
    row["source_capture"]="/"+manifest["source_path"]
    row["crop_px"]=manifest["crop_px"]
    module_path.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("V117_REVIEWED_RECAPTURE",json.dumps({"id":row["id"],"width":right-left,"height":bottom-top,"source":row["source_capture"]}),flush=True)
if __name__=="__main__":main()
