"""V79: verify actual screenshot files match the non-fabricated media audit."""
import json
import unittest
from pathlib import Path
from PIL import Image
from app import seo_routes

BASE=Path(__file__).resolve().parents[1]
REPORT=BASE/"reports"/"media-quality-v79.json"

class HonestScreenshotInventoryV79(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads(REPORT.read_text(encoding="utf-8"))
        cls.public=seo_routes.base_catalog()

    def test_scanned_records_equal_exact_original_catalog(self):
        summary=self.report["summary"]
        self.assertGreaterEqual(summary["site"]["total"],86)
        self.assertGreaterEqual(summary["module"]["total"],176)
        self.assertEqual(summary["site"]["total"],len(self.public["sites"]))
        self.assertEqual(summary["module"]["total"],len(self.public["modules"]))
        self.assertEqual(self.report["kind"],"public_source_snapshot_only")

    def test_missing_or_invalid_sources_are_not_reported_as_working_images(self):
        for kind,rows in self.report["images"].items():
            seen=set()
            for entry in rows:
                with self.subTest(kind=kind,id=entry["id"]):
                    self.assertNotIn(entry["id"],seen);seen.add(entry["id"])
                    self.assertIn(entry["status"],("present","missing","invalid"))
                    source=BASE/entry["path"].lstrip("/")
                    if entry["status"]=="present":
                        self.assertTrue(source.is_file())
                        with Image.open(source) as image:
                            self.assertEqual(
                                (image.width,image.height),
                                (entry["size"]["width"],entry["size"]["height"]))
                        self.assertGreater(entry["size"]["bytes"],800)
                    else:
                        self.assertIsNone(entry["size"])
                        self.assertFalse(entry["status"]=="missing" and source.is_file())

    def test_media_summary_counts_are_reproducible_not_aspirational(self):
        for kind,rows in self.report["images"].items():
            counts=self.report["summary"][kind]
            self.assertEqual(counts["present"],sum(x["status"]=="present" for x in rows))
            for flag in ("missing","invalid","low_pixels","large_files"):
                if flag in ("missing","invalid"):
                    expected=sorted(x["id"] for x in rows if x["status"]==flag)
                else:
                    key="low_pixels" if flag=="low_pixels" else "large_file"
                    expected=sorted(x["id"] for x in rows if x[key])
                self.assertEqual(sorted(counts[flag]),expected)

    def test_missing_site_screenshots_never_get_substituted_cover_paths(self):
        rows={x["id"]:x for x in self.report["images"]["site"]}
        for slug in ("molex","festo"):
            with self.subTest(site=slug):
                row=rows[slug]
                public=self.public["sites"][slug]
                if row["status"]=="present":
                    self.assertEqual(public["screenshot_url"],row["path"])
                else:
                    self.assertFalse(public.get("screenshot_url"))

    def test_retina_screenshots_have_full_published_resolution(self):
        for slug in ("vast","figure-robotics","fictiv","skydio"):
            path=BASE/"screenshots"/"sites"/(slug+".webp")
            with Image.open(path) as im:
                self.assertEqual(im.size,(2880,1840))
            self.assertEqual(
                seo_routes.image_dimensions("/screenshots/sites/"+slug+".webp"),
                (2880,1840))

if __name__=="__main__":unittest.main()
