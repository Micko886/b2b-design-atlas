"""V116 responsive previews derived solely from verified local screenshot files."""
import json,hashlib,re
from PIL import Image
from audit_media_v79 import BASE,OUTPUT
MANIFEST=BASE/"static/assets/responsive-media-v116.json"
DEST=BASE/"screenshots/responsive"
WIDTHS=(480,800,1280)
def main():
    report=json.loads(OUTPUT.read_text(encoding="utf-8"))
    manifest={}
    count=0
    for row in [*report["images"]["site"],*report["images"]["module"]]:
        if row["status"]!="present":continue
        url=row["path"]
        if not re.fullmatch(r"/screenshots/(sites|modules)/[a-zA-Z0-9_-]+\.(webp|jpg|jpeg|png)",url):continue
        if url in manifest:continue
        source=BASE/url.lstrip("/")
        size=row["size"]
        digest=hashlib.sha256(source.read_bytes()).hexdigest()[:16]
        record={"width":size["width"],"height":size["height"],"bytes":size["bytes"],"variants":[]}
        group=source.parent.name
        directory=DEST/group
        directory.mkdir(parents=True,exist_ok=True)
        with Image.open(source) as original:
            im=original.convert("RGBA" if "A" in original.getbands() else "RGB")
            for width in WIDTHS:
                if width>=im.width*0.88:continue
                height=max(1,round(im.height*width/im.width))
                filename=f"{source.stem}-{digest}-{width}.webp"
                path=directory/filename
                im.resize((width,height),Image.Resampling.LANCZOS).save(path,"WEBP",quality=86,method=4)
                n=path.stat().st_size
                if n>=size["bytes"]*0.90:
                    path.unlink()
                    continue
                record["variants"].append({"url":"/screenshots/responsive/"+group+"/"+filename,"width":width,"height":height,"bytes":n})
                count+=1
        manifest[url]=record
    MANIFEST.write_text(json.dumps(manifest,separators=(",",":"),sort_keys=True)+"\n",encoding="utf-8")
    usable=[r for r in manifest.values() if r["variants"]]
    ratios=[r["variants"][0]["bytes"]/r["bytes"] for r in usable]
    print("V116_RESPONSIVE_MEDIA",json.dumps({"originals":len(manifest),"variants":count,"with_variants":len(usable),"mean_smallest_variant_byte_ratio":round(sum(ratios)/len(ratios),3) if ratios else None}),flush=True)
if __name__=="__main__":main()
