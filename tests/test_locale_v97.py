"""V97: language routing and truthful temporary indexing."""
import unittest
from app import locale_routes,seo_routes
from unittest.mock import patch
class LocaleTests(unittest.TestCase):
    def test_route_resolution(self):
        for url,expected in (("/",("en","/")),("/zh/",("zh","/")),("/zh/websites/vast",("zh","/websites/vast")),("/websites/vast",("en","/websites/vast")),("/zh-other",("en","/zh-other"))):
            self.assertEqual(locale_routes.split_path(url),expected)
    def test_default_english_and_chinese_mirror(self):
        en=locale_routes.localized_document("")
        zh=locale_routes.localized_document("zh")
        self.assertEqual(en.status_code,200)
        self.assertEqual(zh.status_code,200)
        self.assertIn('<html lang="en">',en.body.decode())
        self.assertIn('<html lang="zh-CN">',zh.body.decode())
        self.assertEqual(en.headers["content-language"],"en")
        self.assertEqual(zh.headers["content-language"],"zh-CN")
        self.assertIn("B2B Design Research Library",en.body.decode())
        self.assertEqual(zh.headers["x-robots-tag"],"index, follow")
        self.assertIn('href="/zh/websites"',zh.body.decode())
        self.assertIn('hreflang="zh-CN"',zh.body.decode())
        self.assertIn('rel="canonical" href="'+seo_routes.ORIGIN+'/zh/"',zh.body.decode())
    def test_private_and_invalid_localized_routes(self):
        for url in ("zh/account","zh/login","zh/board"):
            r=locale_routes.localized_document(url)
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.headers["x-robots-tag"],"noindex")
        for url in ("zh/admin","zh/api/admin","zh/not-a-page"):
            self.assertEqual(locale_routes.localized_document(url).status_code,404)
    def test_legacy_content_stays_available_and_no_duplicate_index(self):
        # Simulate a published article whose translation has not yet been supplied.
        # Do not tie this regression to an intentionally untranslated real article.
        collection=seo_routes.base_catalog()
        slug="industrial-photography-and-3d"
        original=collection["articles"][slug]
        legacy={k:v for k,v in original.items() if k!="translations"}
        collection={**collection,"articles":{**collection["articles"],slug:legacy}}
        with patch.object(seo_routes,"catalog",return_value=collection):
            en=locale_routes.localized_document("insights/"+slug)
            zh=locale_routes.localized_document("zh/insights/"+slug)
        self.assertEqual(en.status_code,200)
        self.assertEqual(zh.status_code,200)
        self.assertIn("Editorial content may be shown",en.body.decode())
        self.assertEqual(zh.headers["x-robots-tag"],"noindex")
        self.assertIn('rel="canonical" href="'+seo_routes.ORIGIN+'/insights/'+slug+'"',zh.body.decode())
if __name__=="__main__":unittest.main()
