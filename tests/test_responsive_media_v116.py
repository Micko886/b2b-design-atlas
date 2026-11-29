"""V116 native-sized, source-linked responsive previews."""
import json,unittest,hashlib
from pathlib import Path
from PIL import Image
BASE=Path(__file__).resolve().parents[1]
class ResponsiveMediaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=json.loads((BASE/"static/assets/responsive-media-v116.json").read_text())
        cls.audit=json.loads((BASE/"reports/media-quality-v79.json").read_text())
    def test_public_screenshot_cache_policy(self):
        from app.seo_routes import screenshot_cache_policy as policy
        hashed="/screenshots/responsive/sites/fictiv-0123456789abcdef-480.webp"
        original="/screenshots/sites/fictiv.webp"
        for status in (200,206,304):
            self.assertEqual(policy(hashed,"GET",status,"image/webp"),"public, max-age=604800")
            self.assertEqual(policy(original,"HEAD",status,"image/webp"),"no-cache")
        self.assertEqual(policy("/assets/responsive-media-v116.json","GET",200,"application/json"),"no-cache")
        for path,method,status,mime in (
            (hashed,"GET",404,"image/webp"),(hashed,"GET",200,"text/html"),
            (hashed,"POST",200,"image/webp"),("/api/media/example","GET",200,"image/webp"),
            ("/screenshots/responsive/sites/no-hash-480.webp","GET",200,"image/webp"),
            ("/account","GET",200,"text/html"),
            ("/assets/responsive-media-v116.json","GET",200,"text/html"),
        ):
            with self.subTest(path=path,method=method,status=status,mime=mime):
                self.assertIsNone(policy(path,method,status,mime))
    def test_v122_article_and_gallery_use_bounded_fallbacks(self):
        js=(BASE/"static/assets/app.js").read_text()
        self.assertIn("86vw, 920px",js)
        self.assertIn("image.dataset.placeholderRetried",js)
        self.assertIn("const retry=image.hasAttribute('srcset')",js)
        self.assertIn(".capture-thumbs,.pattern-media,.insight-cover,.image-modal",js)
    def test_recapture_queue_matches_audit_defects(self):
        from urllib.parse import urlsplit
        expected={}
        for kind,rows in self.audit["images"].items():
            for row in rows:
                reasons=[]
                if row["status"]!="present":reasons.append(row["status"])
                if row["low_pixels"]:reasons.append("low_pixels")
                if reasons:expected[(kind,row["id"])]=reasons
        queue=self.audit["capture_queue"]
        self.assertEqual(len(queue),len(expected))
        self.assertEqual({(x["kind"],x["id"]):x["reasons"] for x in queue},expected)
        for row in queue:
            self.assertEqual(row["action"],"reviewed_native_recapture")
            self.assertEqual(row["minimum_size"],[1080,650] if row["kind"]=="site" else [750,330])
            if row["source_url"]:
                url=urlsplit(row["source_url"])
                self.assertIn(url.scheme,("http","https"))
                self.assertTrue(url.hostname)
                self.assertIsNone(url.username)
                self.assertIsNone(url.password)
        self.assertEqual(queue,sorted(queue,key=lambda x:(0 if "missing" in x["reasons"] or "invalid" in x["reasons"] else 1,x["kind"],x["id"])))
    def test_manifest_only_contains_verified_present_originals(self):
        expected={r["path"] for rows in self.audit["images"].values() for r in rows if r["status"]=="present"}
        self.assertEqual(set(self.manifest),expected)
        for row in self.manifest.values():
            self.assertGreater(row["width"],0)
            self.assertGreater(row["height"],0)
    def test_all_variants_are_smaller_and_preserve_native_ratio(self):
        total=0
        for url,record in self.manifest.items():
            source=BASE/url.lstrip("/")
            digest=hashlib.sha256(source.read_bytes()).hexdigest()[:16]
            for v in record["variants"]:
                total+=1
                with self.subTest(path=v["url"]):
                    self.assertIn(digest,v["url"])
                    self.assertLess(v["width"],record["width"])
                    self.assertLess(v["bytes"],record["bytes"])
                    self.assertLessEqual(abs(v["height"]-record["height"]*v["width"]/record["width"]),1)
                    path=BASE/v["url"].lstrip("/")
                    self.assertEqual(path.stat().st_size,v["bytes"])
                    with Image.open(path) as im:
                        self.assertEqual(im.size,(v["width"],v["height"]))
                        self.assertEqual(im.format,"WEBP")
        self.assertGreater(total,100)
    def test_client_uses_exact_source_manifest_and_retains_full_size_detail(self):
        js=(BASE/"static/assets/app.js").read_text()
        self.assertIn("state.responsiveMedia[url]",js)
        self.assertIn("responsiveAttrs(entityImage(x)",js)
        self.assertIn("data-original-src",js)
        self.assertIn("image.dataset.originalRetried",js)
        self.assertIn('id="detail-image" src="${img(data[0].url)}"',js)
        self.assertIn("locale.sync()",js)
    def test_gallery_keeps_original_and_resets_missing_state_on_switch(self):
        js=(BASE/"static/assets/app.js").read_text()
        css=(BASE/"static/assets/app.css").read_text()
        for token in ("captureDimensions(url)","captureSizeLabel(url)","originalDimensions(data[0].url)","responsiveAttrs(x.url","hero.classList.remove('visual-load-failed')","image.src=x.url||'/assets/visual-placeholder.svg'","image.removeAttribute('width')"):
            self.assertIn(token,js)
        self.assertIn("if(!x||!x.url||",js)
        self.assertIn("id=\"detail-image\" src=\"${img(data[0].url)}\"",js)
        self.assertIn("grid-template-columns:repeat(auto-fill,minmax(88px,1fr))",css)
        self.assertIn('button[data-action="compare-toggle"]',css)
    def test_fictiv_native_recapture_has_reviewed_provenance_and_valid_dimensions(self):
        from app import seo_routes,locale_content
        m=json.loads((BASE/"reports/reviewed-recapture-v117.json").read_text())
        row=seo_routes.base_catalog()["modules"][m["id"]]
        self.assertEqual(row["url"],m["source_url"])
        self.assertEqual(row["source_capture"],"/"+m["source_path"])
        self.assertEqual(row["crop_px"],m["crop_px"])
        self.assertEqual(hashlib.sha256((BASE/m["source_path"]).read_bytes()).hexdigest(),m["source_sha256"])
        left,top,right,bottom=m["crop_px"]
        with Image.open(BASE/row["screenshot_url"].lstrip("/")) as im:
            self.assertEqual(im.size,(right-left,bottom-top))
        self.assertNotIn(m["id"],self.audit["summary"]["module"]["low_pixels"])
        self.assertTrue(locale_content.complete("module",row,"en"))
        self.assertTrue(locale_content.complete("module",row,"zh"))
if __name__=="__main__":unittest.main()
