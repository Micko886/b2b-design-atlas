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
        self.assertIn("B2B Website Design Inspiration",en.body.decode())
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
    def test_k06_collection_metadata_and_approved_overrides(self):
        import json,re
        expected={
            "websites":("B2B Website Design Examples","B2B 网站设计案例"),
            "sections":("Website Section Design Inspiration","网页模块设计灵感"),
            "patterns":("B2B UX Design Patterns","B2B UX 设计模式"),
            "insights":("B2B Website Design Research","B2B 网站设计研究"),
        }
        for path,(en_title,zh_title) in expected.items():
            with patch.object(seo_routes,"read_page_seo",return_value={}):
                for prefix,title in (("",en_title),("zh/",zh_title)):
                    with self.subTest(path=prefix+path):
                        page=locale_routes.localized_document(prefix+path)
                        self.assertEqual(page.status_code,200)
                        body=page.body.decode()
                        self.assertIn("<title>"+title,body)
                        match=re.search(r'<script id="atlas-seo-schema" type="application/ld\+json">(.*?)</script>',body,re.S)
                        self.assertIsNotNone(match)
                        self.assertTrue(json.loads(match[1]).get("keywords"))
        override={"sections":{"seo_title":"Approved section headline","seo_description":"Approved section description","seo_keywords":"approved keyword"}}
        with patch.object(seo_routes,"read_page_seo",return_value=override):
            page=locale_routes.localized_document("sections").body.decode()
            self.assertIn("<title>Approved section headline",page)
            self.assertIn("Approved section description",page)
            self.assertIn('"keywords": "approved keyword"',page)
    def test_home_keyword_owner_and_all_published_detail_metadata(self):
        import json,re
        from app import locale_content
        base=seo_routes.base_catalog()
        with patch.object(seo_routes,"read_page_seo",return_value={}),patch.object(seo_routes,"catalog",return_value=base):
            for path,primary in (("", "B2B website design inspiration"),("zh/","B2B网站设计灵感")):
                response=locale_routes.localized_document(path)
                body=response.body.decode()
                match=re.search(r'<script id="atlas-seo-schema" type="application/ld\\+json">(.*?)</script>',body,re.S)
                self.assertIsNotNone(match)
                self.assertEqual(json.loads(match[1])["keywords"].split(",")[0],primary)
            for lang in ("en","zh"):
                catalog=locale_content.project_catalog(base,lang)
                titles=set()
                for route,group in locale_routes.CORE_COLLECTIONS.items():
                    for slug,item in catalog[group].items():
                        with self.subTest(lang=lang,route=route,slug=slug):
                            record=seo_routes.seo_record("/"+route+"/"+slug,catalog,{})
                            self.assertTrue(record["indexed"])
                            self.assertTrue(record["title"].strip())
                            self.assertTrue(record["description"].strip())
                            self.assertTrue(record["keywords"].strip())
                            normalized=" ".join(record["title"].casefold().split())
                            self.assertNotIn(normalized,titles)
                            titles.add(normalized)
    def test_k06_industry_topic_translation_matches_record(self):
        from app import seo_topics,seo_standalone_locale
        for slug,info in seo_topics.TOPICS.items():
            with self.subTest(slug=slug):
                translated=seo_standalone_locale.record_en({"kind":"topic","topic":slug,"path":"/topics/"+slug,"title":info["title"],"description":info["description"]},{})
                self.assertEqual(translated["title"],seo_standalone_locale.TOPIC_EN[slug]["title"])
                self.assertEqual(translated["description"],seo_standalone_locale.TOPIC_EN[slug]["description"])
                self.assertTrue(translated["keywords"])
if __name__=="__main__":unittest.main()
