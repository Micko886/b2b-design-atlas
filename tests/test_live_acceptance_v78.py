"""V78: browser-free live acceptance contracts and opt-in test policy."""
import ast
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class BrowserFreeAcceptanceV78(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script=(ROOT/"scripts"/"verify-preview-smoke.py").read_text(encoding="utf-8")

    def test_live_smoke_is_valid_python_without_playwright(self):
        ast.parse(self.script)
        self.assertNotIn("import playwright",self.script.lower())
        self.assertNotIn("from playwright",self.script.lower())
        self.assertIn("urllib.request",self.script)
        self.assertIn("NoRedirect",self.script)

    def test_live_smoke_verifies_actual_published_routes_and_robots(self):
        for required in ("/websites/vast","/sections/fictiv-process-stages",
                         "/insights/industrial-rfq-journey","/api/source-library",
                         "/api/module-library","/sitemap.xml","/robots.txt",
                         "/llms.txt","/feed.xml"):
            with self.subTest(path=required):
                self.assertIn(required,self.script)
        self.assertIn('rel="canonical"',self.script)
        self.assertIn("application/ld+json",self.script)
        self.assertIn("ET.fromstring(body)",self.script)

    def test_live_smoke_denies_private_cms_and_seo_access_to_guests(self):
        for protected in ("/admin/content","/api/admin/content?kind=site",
                          "/api/admin/media","/api/admin/seo/readiness",
                          "/api/admin/seo/final-audit"):
            with self.subTest(path=protected):
                self.assertIn(protected,self.script)
        self.assertIn("status == 401",self.script)
        self.assertIn('destination.path == "/login"',self.script)

    def test_retina_assets_are_exercised_in_real_http_smoke(self):
        self.assertIn('"/screenshots/featured/{sid}-800.webp"',self.script)
        self.assertIn("data[8:12] == b\"WEBP\"",self.script)
        self.assertIn("status == 200",self.script)
        self.assertIn("EXPECTED_SHA",self.script)

    def test_server_declares_webp_as_image_not_octet_stream(self):
        from app import seo_routes
        import mimetypes
        self.assertEqual(mimetypes.guess_type("featured.webp")[0],"image/webp")

if __name__=="__main__":unittest.main()
