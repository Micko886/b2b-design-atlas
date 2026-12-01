import copy
import unittest
from fastapi import HTTPException
from app import cms_routes,design_knowledge as d,locale_content,cms_diff

class ResearchTests(unittest.TestCase):
    def test_optional_and_typed_fields(self):
        source={"id":"sample","name":"Acme","url":"https://example.com","sector":"Manufacturing","summary":"Example"}
        self.assertEqual(cms_routes.cleaned("site","sample",source),source)
        value={**source,"research_audience":"Engineers","research_responsive":"Observed on mobile"}
        self.assertEqual(cms_routes.cleaned("site","sample",value),value)
        for key,bad in (("research_audience",[]),("research_audience","x"*1801),("research_implementation","wrong kind")):
            with self.assertRaises(HTTPException):cms_routes.cleaned("site","sample",{**source,key:bad})

    def test_all_kinds(self):
        for kind in d.COLLECTIONS:
            self.assertTrue(d.research_fields(kind))
            for key in d.research_keys(kind):d.validate_research(kind,{key:"Observation"})
            self.assertEqual(len(d.research_keys(kind)),len(set(d.research_keys(kind))))

    def test_optional_translation(self):
        item={"id":"sample","title":"Title","family":"Visual","question":"Question","principle":"Principle","source_locale":"en","research_implementation":"Use a grid","translations":{"zh":{"title":"标题","question":"问题","principle":"原则"}}}
        old=copy.deepcopy(item)
        self.assertTrue(locale_content.complete("pattern",item,"zh"))
        self.assertNotIn("research_implementation",locale_content.project("pattern",item,"zh"))
        self.assertEqual(item,old)
        item["translations"]["zh"]["research_implementation"]="使用网格"
        self.assertEqual(cms_routes.cleaned("pattern","sample",item),item)
        self.assertEqual(locale_content.project("pattern",item,"zh")["research_implementation"],"使用网格")

    def test_audit_and_review_diff(self):
        item={"id":"sample","title":"Title","subtitle":"Summary","category":"methods","author":"Editor","sections":[{"title":"One"}]}
        current={**item,"research_scope":"Scope","design_knowledge_meta":{"schema_version":d.VERSION,"research_level":"structured"}}
        self.assertEqual(d.audit({"articles":{"sample":current}})["kinds"]["article"]["field_presence"]["research_scope"]["present"],1)
        lines=cms_diff.content_lines("article",current)
        self.assertTrue(any("research_scope" in line for line in lines))
        self.assertTrue(any("research_level" in line for line in lines))
        self.assertIn("research_scope",cms_diff.compare_payloads("article",item,current)["changed_fields"])
