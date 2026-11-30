"""V100-V102: immutable localized published projections, completeness and CMS safeguards."""
import unittest,json
from app import locale_content,locale_routes,seo_routes,cms_routes
from unittest.mock import patch
class TranslationTests(unittest.TestCase):
    def test_all_22_patterns_have_both_languages(self):
        rows=seo_routes.base_catalog()["patterns"]
        self.assertGreaterEqual(len(rows),22)
        for slug,row in rows.items():
            with self.subTest(slug=slug):
                if not row.get("source_locale"):continue
                for lang in ("en","zh"):
                    p=locale_content.project("pattern",row,lang)
                    self.assertTrue(p["_translation_complete"])
                    self.assertEqual(p["_content_locale"],lang)
                    self.assertEqual(p["modules"],row["modules"])
                    self.assertEqual(p["id"],slug)
                self.assertNotEqual(locale_content.project("pattern",row,"en")["title"],locale_content.project("pattern",row,"zh")["title"])
    def test_recent_sites_modules_and_full_article_translated(self):
        base=seo_routes.base_catalog()
        for kind,group,ids in (("site","sites",("sendcutsend","instrumental","robotiq")),("module","modules",("sendcutsend-hero","instrumental-hero","robotiq-resource-hero","sendcutsend-sheet-cutting")),("article","articles",("industrial-quote-price-transparency",))):
            for slug in ids:
                with self.subTest(slug=slug):
                    row=base[group][slug]
                    p=locale_content.project(kind,row,"en")
                    self.assertTrue(p["_translation_complete"])
                    self.assertEqual(p["_content_locale"],"en")
                    self.assertEqual(p["id"],row["id"])
                    for field in ("url","site_id","screenshot_url","references"):
                        self.assertEqual(p.get(field),row.get(field))
    def test_partial_overlay_does_not_mix_or_change_original(self):
        row={"id":"sample","title":"原文","question":"问题","principle":"原则","translations":{"en":{"title":"English","id":"bad"}}}
        p=locale_content.project("pattern",row,"en")
        self.assertFalse(p["_translation_complete"])
        self.assertEqual(p["title"],"原文")
        self.assertEqual(p["id"],"sample")
        self.assertNotIn("_content_locale",row)
        with self.assertRaises(Exception) as ctx:
            cms_routes.cleaned("pattern","sample",{**row,"family":"Proof"})
        self.assertEqual(ctx.exception.status_code,422)
    def test_article_translation_cannot_change_source_link(self):
        row={"title":"原文","subtitle":"摘要","author":"编辑","sections":[{"title":"来源","blocks":[{"type":"link","text":"来源","url":"https://example.org/"}]}],"translations":{"en":{"title":"English","subtitle":"Summary","author":"Editor","sections":[{"title":"Source","blocks":[{"type":"link","text":"Source","url":"https://different.example/"}]}]}}}
        self.assertFalse(locale_content.complete("article",row,"en"))
    def test_rendered_english_article_uses_translated_body(self):
        response=locale_routes.localized_document("insights/industrial-quote-price-transparency")
        self.assertEqual(response.status_code,200)
        body=response.body.decode()
        self.assertIn("Price examples should help buyers understand procurement",body)
        self.assertIn('"inLanguage": "en"',body)
        self.assertIn("https://sendcutsend.com/pricing/",body)
        self.assertNotIn("Editorial content may be shown",body)
    def test_complete_pair_has_reciprocal_alternates_and_chinese_self_canonical(self):
        path="/patterns/object-first-hero"
        for prefix in ("","/zh"):
            response=locale_routes.localized_document(prefix+path)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers["x-robots-tag"],"index, follow")
            body=response.body.decode()
            self.assertIn('rel="canonical" href="'+seo_routes.ORIGIN+prefix+path+'"',body)
            for code,p in (("en",""),("zh-CN","/zh"),("x-default","")):
                self.assertIn('hreflang="'+code+'" href="'+seo_routes.ORIGIN+p+path+'"',body)
        import xml.etree.ElementTree as ET
        root=ET.fromstring(locale_routes.translated_sitemap(seo_routes.base_catalog()))
        urls={n.text for n in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
        self.assertIn(seo_routes.ORIGIN+"/zh"+path,urls)
        self.assertIn(seo_routes.ORIGIN+"/zh/insights/industrial-photography-and-3d",urls)
        self.assertNotIn(seo_routes.ORIGIN+"/zh/account",urls)
    def test_v107_translated_articles_modules_and_discovery_feeds(self):
        from app import seo_feed
        import xml.etree.ElementTree as ET
        base=seo_routes.base_catalog()
        for slug in ("industrial-technical-download-center","industrial-product-model-comparison"):
            self.assertTrue(locale_content.complete("article",base["articles"][slug],"en"))
        for slug in ("skydio-drone-products","figure-robotics-figure-03","fictiv-process-stages","arburg-product-family"):
            self.assertTrue(locale_content.complete("module",base["modules"][slug],"en"))
        for lang,prefix in (("en",""),("zh","/zh")):
            feed=ET.fromstring(seo_feed.build(base,seo_routes.ORIGIN,lang))
            urls={x.text for x in feed.findall("./channel/item/link")}
            self.assertIn(seo_routes.ORIGIN+prefix+"/insights/industrial-technical-download-center",urls)
            self.assertIn(seo_routes.ORIGIN+prefix+"/insights/industrial-photography-and-3d",urls)
            index=locale_routes.localized_llms(base,lang)
            self.assertIn(seo_routes.ORIGIN+prefix+"/insights/industrial-product-model-comparison",index)
            self.assertNotIn(seo_routes.ORIGIN+prefix+"/account",index)
    def test_six_foundational_articles_have_complete_translations(self):
        base=seo_routes.base_catalog()["articles"]
        for slug in ("b2b-homepage-value-proposition","vast-cinematic-engineering","industrial-rfq-journey","design-palette-beyond-screenshot","sections-as-research-unit","technical-spec-content-architecture"):
            original=base[slug]
            localized=locale_content.project("article",original,"en")
            self.assertTrue(localized["_paired"],slug)
            self.assertEqual(localized["_content_locale"],"en")
            self.assertEqual(localized["references"],original["references"])
            self.assertEqual(len(localized["sections"]),len(original["sections"]))
            for source,translation in zip(original["sections"],localized["sections"]):
                for field in ("paragraphs","bullets"):
                    self.assertEqual(len(source.get(field,[])),len(translation.get(field,[])))
                self.assertEqual(bool(source.get("callout")),bool(translation.get("callout")))
    def test_all_published_base_articles_are_bilingual(self):
        import xml.etree.ElementTree as ET
        from app import seo_feed
        base=seo_routes.base_catalog()
        articles=base["articles"]
        self.assertGreaterEqual(len(articles),16)
        sitemap=ET.fromstring(locale_routes.translated_sitemap(base))
        urls={n.text for n in sitemap.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
        for lang,prefix in (("en",""),("zh","/zh")):
            feed=ET.fromstring(seo_feed.build(base,seo_routes.ORIGIN,lang))
            feed_urls={n.text for n in feed.findall("./channel/item/link")}
            for slug,article in articles.items():
                with self.subTest(slug=slug,lang=lang):
                    projected=locale_content.project("article",article,lang)
                    self.assertTrue(projected["_paired"])
                    self.assertEqual(projected["_content_locale"],lang)
                    self.assertEqual(projected["references"],article["references"])
                    self.assertIn(seo_routes.ORIGIN+prefix+"/insights/"+slug,feed_urls)
                    self.assertIn(seo_routes.ORIGIN+"/zh/insights/"+slug,urls)
        slug="industrial-photography-and-3d"
        partial={k:v for k,v in articles[slug].items() if k!="translations"}
        fixture={**base,"articles":{slug:partial}}
        for lang in ("en","zh"):
            feed=ET.fromstring(seo_feed.build(fixture,seo_routes.ORIGIN,lang))
            self.assertEqual(feed.findall("./channel/item"),[])
            self.assertNotIn("/insights/"+slug,locale_routes.localized_llms(fixture,lang))
        self.assertNotIn("/zh/insights/"+slug,locale_routes.translated_sitemap(fixture))
    def test_all_88_website_records_have_complete_language_pairs(self):
        from pathlib import Path
        from curate_editorial_v76 import SITES,BASE
        base=seo_routes.base_catalog()
        report=json.loads((BASE/"reports"/"site-translations-v110.json").read_text(encoding="utf-8"))
        self.assertEqual(len(report["records"]),85)
        self.assertGreaterEqual(len(base["sites"]),88)
        for slug,row in base["sites"].items():
            with self.subTest(slug=slug):
                en=locale_content.project("site",row,"en")
                zh=locale_content.project("site",row,"zh")
                self.assertTrue(en["_paired"])
                self.assertEqual(en["_content_locale"],"en")
                self.assertEqual(zh["_content_locale"],"zh")
                self.assertNotEqual(en["summary"],zh["summary"])
                for field in ("id","url","domain","sector","screenshot_url"):
                    self.assertEqual(en.get(field),row.get(field))
                    self.assertEqual(zh.get(field),row.get(field))
                if slug in SITES:
                    self.assertEqual(zh["summary"],SITES[slug][1])
                    self.assertEqual(en["summary"],report["revised_summary_en"][slug])
        for prefix,expected in (("","English"),("/zh","Chinese")):
            path=prefix+"/websites/sick"
            response=locale_routes.localized_document(path)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers["x-robots-tag"],"index, follow")
            self.assertIn('hreflang="zh-CN"',response.body.decode())
            self.assertIn('rel="canonical" href="'+seo_routes.ORIGIN+path+'"',response.body.decode())
    def test_all_179_modules_have_complete_language_pairs(self):
        from curate_editorial_v76 import BASE,MODULES_EDIT
        base=seo_routes.base_catalog()
        report=json.loads((BASE/"reports"/"module-translations-v111.json").read_text(encoding="utf-8"))
        self.assertEqual(len(report["records"]),157)
        self.assertEqual(set(report["curated_title_zh"]),set(MODULES_EDIT))
        self.assertGreaterEqual(len(base["modules"]),179)
        for slug,row in base["modules"].items():
            with self.subTest(slug=slug):
                en=locale_content.project("module",row,"en")
                zh=locale_content.project("module",row,"zh")
                self.assertTrue(en["_paired"])
                self.assertEqual(en["_content_locale"],"en")
                self.assertEqual(zh["_content_locale"],"zh")
                self.assertNotEqual(en["title"],zh["title"])
                for field in ("id","url","site_id","screenshot_url","source_capture","crop_px"):
                    self.assertEqual(en.get(field),row.get(field))
                    self.assertEqual(zh.get(field),row.get(field))
                if slug in MODULES_EDIT:
                    self.assertEqual(en["title"],MODULES_EDIT[slug][1])
                    self.assertEqual(zh["summary"],MODULES_EDIT[slug][2])
                    self.assertEqual(zh["lesson"],MODULES_EDIT[slug][3])
        import xml.etree.ElementTree as ET
        root=ET.fromstring(locale_routes.translated_sitemap(base))
        urls={n.text for n in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
        for group,route in (("sites","websites"),("modules","sections"),("patterns","patterns"),("articles","insights")):
            for slug in base[group]:
                self.assertIn(seo_routes.ORIGIN+"/zh/"+route+"/"+slug,urls)
    def test_complete_core_collection_pairs_and_incomplete_collection_guard(self):
        import xml.etree.ElementTree as ET
        base=seo_routes.base_catalog()
        for path in ("/","/websites","/sections","/patterns","/insights"):
            self.assertTrue(locale_routes.collection_pair(path,base))
            for prefix in ("","/zh"):
                response=locale_routes.localized_document(prefix+path)
                self.assertEqual(response.headers["x-robots-tag"],"index, follow")
                self.assertIn('rel="canonical" href="'+seo_routes.ORIGIN+prefix+path+'"',response.body.decode())
                self.assertIn('hreflang="zh-CN"',response.body.decode())
        root=ET.fromstring(locale_routes.translated_sitemap(base))
        urls={n.text for n in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
        self.assertIn(seo_routes.ORIGIN+"/zh/",urls)
        self.assertIn(seo_routes.ORIGIN+"/zh/websites",urls)
        broken={**base,"sites":{"sample":{"id":"sample","name":"Example","summary":"Original only"}}}
        self.assertFalse(locale_routes.collection_pair("/",broken))
        self.assertFalse(locale_routes.collection_pair("/websites",broken))
        self.assertTrue(locale_routes.collection_pair("/insights",broken))
    def test_standalone_public_pages_have_real_locale_pairs(self):
        import xml.etree.ElementTree as ET
        from app import seo_directory,seo_topics
        base=seo_routes.base_catalog()
        paths=["/methodology"]+[p for p,_ in seo_directory.sitemap_entries(base)]+[p for p,_ in seo_topics.sitemap_entries(base)]
        sitemap=ET.fromstring(locale_routes.translated_sitemap(base))
        urls={n.text for n in sitemap.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
        for path in paths:
            with self.subTest(path=path):
                self.assertTrue(locale_routes.standalone_pair(path,base))
                for prefix,language in (("","en"),("/zh","zh-CN")):
                    response=locale_routes.localized_document(prefix+path)
                    body=response.body.decode()
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(response.headers["x-robots-tag"],"index, follow")
                    self.assertEqual(response.headers["content-language"],language)
                    self.assertIn('rel="canonical" href="'+seo_routes.ORIGIN+prefix+path+'"',body)
                    self.assertIn('hreflang="zh-CN"',body)
                    self.assertNotIn('Editorial content may be shown',body)
                    self.assertNotIn('/assets/app.js',body)
                self.assertIn(seo_routes.ORIGIN+"/zh"+path,urls)
        self.assertIn("Research methodology and citations",locale_routes.localized_document("methodology").body.decode())
        self.assertIn("Manufacturing Website Design Examples and RFQ Research",locale_routes.localized_document("topics/manufacturing").body.decode())
        self.assertIn("Page 1 of",locale_routes.localized_document("directory/sections/1").body.decode())
        for kind in seo_directory.KINDS:
            en=seo_directory.entries(locale_content.project_catalog(base,"en"),kind)
            zh=seo_directory.entries(locale_content.project_catalog(base,"zh"),kind)
            self.assertEqual([slug for slug,_ in en],[slug for slug,_ in zh])
        self.assertEqual(locale_routes.localized_document("zh/directory/sections/999").status_code,404)
    def test_k07_detail_seo_coverage_and_locale_integrity(self):
        base=seo_routes.base_catalog()
        for group,kind in (("articles","article"),("patterns","pattern"),("sites","site"),("modules","module")):
            for slug,row in base[group].items():
                for lang in ("en","zh"):
                    with self.subTest(group=group,slug=slug,lang=lang):
                        projected=locale_content.project(kind,row,lang)
                        self.assertTrue(projected.get("seo_keywords"))
                        self.assertLessEqual(len(projected["seo_keywords"]),240)
                        self.assertEqual(projected["_content_locale"],lang)
                        self.assertEqual(projected["id"],slug)
                        if kind in ("article","pattern"):
                            self.assertTrue(projected.get("seo_title"))
                            self.assertTrue(projected.get("seo_description"))
        original={"name":"Example","summary":"Real site study","focus":"Industrial products","source_locale":"en","seo_keywords":"reviewed terms"}
        self.assertEqual(locale_content.project("site",original,"en")["seo_keywords"],"reviewed terms")
        original["seo_keywords"]=""
        self.assertEqual(locale_content.project("site",original,"en")["seo_keywords"],"")
        original.pop("seo_keywords")
        projected=locale_content.project("site",original,"en")
        self.assertIn("Example website design",projected["seo_keywords"])
        self.assertNotIn("seo_keywords",original)
    def test_frontend_sitemap_inventory_and_collection_discovery(self):
        import xml.etree.ElementTree as ET
        from app import seo_directory
        base=seo_routes.base_catalog()
        ns="{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
        urls={}
        for lang,xml in (("en",seo_routes.sitemap_xml(base)),("zh",locale_routes.translated_sitemap(base))):
            items=[node.text for node in ET.fromstring(xml).iter(ns)]
            self.assertEqual(len(items),len(set(items)))
            urls[lang]=set(items)
        self.assertEqual(urls["en"],{seo_routes.ORIGIN+url[len(seo_routes.ORIGIN)+3:] for url in urls["zh"]})
        groups={}
        links=seo_directory.aggregate_link_map(base)
        for key in seo_directory.AGGREGATES:
            path="/directory/"+"/".join(key)
            rows=seo_directory.aggregate_rows(["directory",*key],base)
            self.assertGreaterEqual(len(rows),4)
            self.assertIn(seo_routes.ORIGIN+path,urls["en"])
            self.assertIn(seo_routes.ORIGIN+"/zh"+path,urls["zh"])
            self.assertIn(path,[r["path"] for r in links["/"]])
            card=next(r for r in links["/"] if r["path"]==path)
            self.assertEqual(card["count"],len(rows))
            self.assertEqual(card["image"],rows[0][2])
            self.assertTrue(seo_routes.image_dimensions(card["image"]))

            groups[path]=len(rows)
        print("FRONTEND_SEO_INVENTORY "+json.dumps({"english":len(urls["en"]),"chinese":len(urls["zh"]),"total":sum(len(v) for v in urls.values()),"detail":{k:len(base[k]) for k in ("sites","modules","patterns","articles")},"collections":groups},sort_keys=True),flush=True)
if __name__=="__main__":unittest.main()
