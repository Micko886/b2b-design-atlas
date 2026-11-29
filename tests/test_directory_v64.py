"""V64: published resources have stable, crawlable directory routes."""
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import seo_routes,seo_directory


class DirectoryV64(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.real_static=seo_routes.STATIC
        (self.root/"index.html").write_text(
            '<html><head><title>Initial</title><meta name="description" content="default">'
            '<script src="/assets/app.js?v=seo-geo-v62-1" defer></script></head>'
            '<body><main id="app"><div class="shell loading">正在加载设计资源…</div></main></body></html>',
            encoding="utf-8")
        self.catalog={
            "sites":{"site-%03d"%i:{"name":"Company %03d"%i,
                     "summary":"Public research %03d"%i} for i in range(125)},
            "modules":{"hero":{"title":"Industrial Hero","lesson":"Public module"}},
            "patterns":{"evidence":{"title":"Evidence first","question":"Trust?"}},
            "articles":{"guide":{"title":"Published Article","subtitle":"Public research"}}
        }
        for key,value in (("STATIC",self.root),("catalog",lambda:self.catalog)):
            override=patch.object(seo_routes,key,value)
            override.start()
            self.addCleanup(override.stop)

    def get(self,path):
        response=seo_routes.seo_document(path)
        return response.status_code,response.body.decode(),response.headers

    def test_every_large_catalog_item_is_in_one_numbered_page(self):
        all_urls=[]
        for page,expected in ((1,60),(2,60),(3,5)):
            status,body,headers=self.get("directory/websites/"+str(page))
            self.assertEqual(status,200)
            self.assertEqual(headers["X-Robots-Tag"],"index, follow")
            self.assertNotIn('src="/assets/app.js',body)
            self.assertIn('<h1>网站案例 · 公开资源目录 · 第 '+str(page)+' 页</h1>',body)
            links=re.findall(r'<a href="(/websites/site-\d{3})">',body)
            self.assertEqual(len(links),expected)
            all_urls.extend(links)
        self.assertEqual(len(set(all_urls)),125)
        self.assertIn('rel="next" href="/directory/websites/2"',self.get("directory/websites/1")[1])
        self.assertIn('rel="prev" href="/directory/websites/2"',self.get("directory/websites/3")[1])

    def test_index_sitemap_and_canonical_are_consistent(self):
        status,home,_=self.get("directory")
        self.assertEqual(status,200)
        for kind in seo_directory.KINDS:
            self.assertIn('href="/directory/'+kind+'/1"',home)
        paths=[p for p,_ in seo_routes.sitemap_items(self.catalog)]
        self.assertEqual([p for p in paths if p.startswith("/directory/websites/")],
                         ["/directory/websites/1","/directory/websites/2","/directory/websites/3"])
        self.assertIn("/directory",paths)
        self.assertIn("/websites/site-124",paths)
        self.assertIn("/insights/guide",paths)
        detail=self.get("directory/insights/1")[1]
        self.assertIn('rel="canonical" href="'+seo_routes.ORIGIN+'/directory/insights/1"',detail)
        self.assertIn('"@type": "CollectionPage"',detail)
        self.assertIn('href="/insights/guide"',detail)
        self.assertNotIn("正在加载设计资源…",detail)

    def test_invalid_page_does_not_resolve_or_index(self):
        for path in ("directory/websites/0","directory/websites/04","directory/websites/4",
                     "directory/websites/9999","directory/unknown/1","directory/sections/no"):
            with self.subTest(path=path):
                status,body,headers=self.get(path)
                self.assertEqual(status,404)
                self.assertEqual(headers["X-Robots-Tag"],"noindex")
                self.assertNotIn('rel="canonical"',body)

    def test_k08_aggregate_requires_four_distinct_published_bilingual_sources(self):
        from app import locale_routes
        parts=["directory","industry","industrial"]
        ids=seo_directory.AGGREGATES[("industry","industrial")]["ids"][:4]
        self.catalog["sites"]={slug:{"id":slug,"name":slug,"summary":"Source study","source_locale":"en",
            "translations":{"zh":{"name":slug,"summary":"真实案例"}},"screenshot_url":"/screenshots/sites/"+slug+".webp"} for slug in ids}
        with patch.object(seo_routes,"image_dimensions",side_effect=lambda path:(1200,800) if path else None):
            self.assertEqual(len(seo_directory.aggregate_rows(parts,self.catalog)),4)
            path="/"+"/".join(parts)
            self.assertIn(path,[p for p,_ in seo_routes.sitemap_items(self.catalog)])
            self.assertTrue(locale_routes.standalone_pair(path,self.catalog))
            for lang,prefix,title in (("en","","Industrial Website Design Inspiration"),("zh","/zh","工业网站设计灵感与案例")):
                response=locale_routes.localized_document(prefix+path)
                self.assertEqual(response.status_code,200)
                body=response.body.decode()
                self.assertIn(title,body)
                self.assertIn('"@type": "ItemList"',body)
                self.assertIn('href="'+prefix+'/websites/'+ids[0]+'"',body)
                self.assertIn('rel="canonical" href="'+seo_routes.ORIGIN+prefix+path+'"',body)
                self.assertNotIn('src="/assets/app.js',body)
            self.catalog["sites"].pop(ids[0])
            self.assertEqual(self.get(path)[0],404)
            self.assertNotIn(path,[p for p,_ in seo_routes.sitemap_items(self.catalog)])

    def test_k08_actual_catalog_supports_all_curated_collections(self):
        # The fixture STATIC contains only index.html, not the real research JSON.
        seo_routes.base_catalog.cache_clear()
        with patch.object(seo_routes,"STATIC",self.real_static):
            base=seo_routes.base_catalog()
        self.addCleanup(seo_routes.base_catalog.cache_clear)
        for key in seo_directory.AGGREGATES:
            with self.subTest(key=key):
                rows=seo_directory.aggregate_rows(["directory",*key],base)
                self.assertGreaterEqual(len(rows),seo_directory.MIN_AGGREGATE_SOURCES)
                self.assertTrue(all(seo_routes.image_dimensions(image) for _,_,image in rows))

    def test_k09_answers_and_discovery_are_source_gated(self):
        from app import locale_routes,locale_content
        # The fixture STATIC contains only index.html, not the real research JSON.
        seo_routes.base_catalog.cache_clear()
        with patch.object(seo_routes,"STATIC",self.real_static):
            base=seo_routes.base_catalog()
        self.addCleanup(seo_routes.base_catalog.cache_clear)
        for key in seo_directory.AGGREGATES:
            parts=["directory",*key]
            path="/"+"/".join(parts)
            for lang,prefix in (("en",""),("zh","/zh")):
                projected=locale_content.project_catalog(base,lang)
                answers=seo_directory.aggregate_answers(parts,projected,lang)
                self.assertIn("atlas-aggregate-answers",answers)
                self.assertEqual(answers.count("<article>"),2)
                self.assertIn(seo_routes.ORIGIN+prefix+path,locale_routes.localized_llms(base,lang))
                links=seo_directory.aggregate_link_map(projected)
                for k,source,en,zh in seo_directory.AGGREGATE_ANSWERS:
                    if k==key:self.assertIn(path,[link["path"] for link in links[source]])
        key=("module","hero")
        slug="b2b-homepage-value-proposition"
        removed={**base,"articles":{k:v for k,v in base["articles"].items() if k!=slug}}
        projected=locale_content.project_catalog(removed,"en")
        answers=seo_directory.aggregate_answers(["directory",*key],projected,"en")
        self.assertNotIn("/insights/"+slug,answers)
        self.assertEqual(answers.count("<article>"),1)
        empty={**base,"modules":{}}
        self.assertNotIn("/directory/module/hero",locale_routes.localized_llms(empty,"en"))
        self.assertNotIn("/directory/module/hero",[link["path"] for values in seo_directory.aggregate_link_map(empty).values() for link in values])

    def test_catalog_changes_do_not_expose_unpublished_content(self):
        # Published-only caller contract; an item removed from that view
        # must vanish from both HTML and sitemap without redeploy.
        self.catalog["sites"].pop("site-124")
        status,body,_=self.get("directory/websites/3")
        self.assertEqual(status,200)
        self.assertNotIn("/websites/site-124",body)
        self.assertEqual(len(re.findall(r'<a href="/websites/site-\d{3}">',body)),4)
        self.assertNotIn("/websites/site-124",[p for p,_ in seo_routes.sitemap_items(self.catalog)])


if __name__=="__main__":
    unittest.main()
