import copy
import unittest
from unittest.mock import patch
from fastapi import FastAPI,HTTPException
from app import cms_routes,design_knowledge as d

class KnowledgeFoundationTests(unittest.TestCase):
    def setUp(self):
        self.site={"id":"acme","name":"Acme","url":"https://example.com/","sector":"Manufacturing","summary":"Research"}
        self.meta={"schema_version":d.VERSION,"domains":["visual-design"],"research_level":"structured","rights":"unknown",
            "evidence":[{"field":"summary","type":"official-page","url":"https://example.com/","observed_on":"2026-11-24"}]}

    def test_legacy_and_new(self):
        self.assertEqual(cms_routes.cleaned("site","acme",self.site),self.site)
        value={**self.site,d.META:self.meta}
        self.assertEqual(cms_routes.cleaned("site","acme",value),value)

    def test_invalid_metadata(self):
        for bad in ({"schema_version":"2"},{**self.meta,"domains":["unknown"]},{**self.meta,"domains":["visual-design","visual-design"]},
                {**self.meta,"evidence":[{**self.meta["evidence"][0],"field":"nonexistent"}]},
                {**self.meta,"evidence":[{**self.meta["evidence"][0],"url":"file:///etc/passwd"}]},
                {**self.meta,"evidence":[{**self.meta["evidence"][0],"observed_on":"2026-02-30"}]}):
            value={**self.site,d.META:bad};old=copy.deepcopy(value)
            with self.assertRaises(HTTPException):cms_routes.cleaned("site","acme",value)
            self.assertEqual(value,old)

    def test_taxonomy(self):
        self.assertEqual(d.term_index()["用户体验"],"ux-experience")
        self.assertEqual(d.term_index()["ux"],"ux-experience")
        self.assertEqual(len(d.taxonomy()),6)
        self.assertEqual(d.metadata_schema()["properties"]["schema_version"]["const"],d.VERSION)

    def test_audit_read_only(self):
        catalog={"sites":{"acme":self.site,"other":{**self.site,"id":"other","url":"http://EXAMPLE.com","sector":"manufacturing"}},
            "modules":{"hero":{"id":"hero","title":"Hero","site_id":"missing","category":"Hero","lesson":"Text"}},
            "patterns":{"pattern":{"id":"pattern","title":"Pattern","family":"Layout","question":"Q","principle":"P","modules":["hero"]}},
            "articles":{"article":{"id":"article","title":"A","subtitle":"B","category":"methods","author":"A","sections":[{}],"references":[["website","acme"],["pattern","missing"]]}}}
        old=copy.deepcopy(catalog);report=d.audit(catalog)
        self.assertEqual(catalog,old)
        self.assertEqual(report["duplicate_url_candidates"],[["acme","other"]])
        self.assertEqual(report["category_spelling_candidates"]["site"],[["Manufacturing","manufacturing"]])
        self.assertEqual(report["issue_counts"]["missing_reference"],2)
        self.assertEqual(report["kinds"]["site"]["declared_research_levels"],{"not_recorded":2})
        self.assertEqual(report["kinds"]["site"]["field_presence"]["screenshot_url"],{"present":0,"total":2})

    def test_protected_routes(self):
        app=FastAPI();cms_routes.register_cms_routes(app)
        for path in ("/api/admin/content/knowledge-schema","/api/admin/content/knowledge-audit"):
            route=next(r.endpoint for r in app.routes if getattr(r,"path","")==path)
            with patch.object(cms_routes,"require_admin",side_effect=HTTPException(401,"login")),patch.object(cms_routes.seo_routes,"catalog") as read:
                with self.assertRaises(HTTPException):route(object())
                read.assert_not_called()
        with patch.object(cms_routes,"require_admin"),patch.object(cms_routes.seo_routes,"catalog",return_value={"sites":{"acme":self.site}}):
            self.assertEqual(route(object())["kinds"]["site"]["total"],1)
