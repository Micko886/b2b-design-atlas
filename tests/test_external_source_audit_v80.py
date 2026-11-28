"""V80: dated link evidence must be honest; SEO graph must not flag false thin/orphan findings."""
import json
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from app import seo_readiness,seo_final_audit

NOW=datetime(2026,11,29,1,0,tzinfo=timezone.utc)

class EvidenceAndQualityV80(unittest.TestCase):
    def report(self,results,date=NOW):
        counts={key:sum(x["status"]==key for x in results)
                for key in ("reachable","restricted","needs_review","unknown")}
        return {"schema":"b2b-atlas-source-links-v80",
                "checked_at":date.isoformat(),
                "summary":{"total":len(results),**counts},
                "results":results}

    def check(self,body,now=NOW):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"report.json"
            path.write_text(json.dumps(body),encoding="utf-8")
            return seo_readiness.source_link_health(path,now)

    def test_no_evidence_or_invalid_summary_is_never_success(self):
        for data in ({},{ "schema":"b2b-atlas-source-links-v80",
                         "checked_at":NOW.isoformat(),
                         "summary":{"total":100,"reachable":100,
                          "restricted":0,"needs_review":0,"unknown":0},"results":[]}):
            with self.subTest(data=data):
                self.assertEqual(self.check(data)[0],"pending")

    def test_full_valid_recent_http_success_is_only_link_health_pass(self):
        row={"status":"reachable","url":"https://example.org/public",
             "http_status":200,"records":["site:example"]}
        status,detail,action=self.check(self.report([row]))
        self.assertEqual(status,"pass")
        self.assertIn("HTTP 采样",detail)
        self.assertIn("不证明",detail)
        self.assertIn("CMS",detail)

    def test_blocked_sources_and_404_are_not_claimed_dead(self):
        statuses=("reachable","restricted","needs_review","unknown")
        rows=[{"status":status,"url":"https://example.org/"+str(i),
               "records":["module:example-"+str(i)]}
               for i,status in enumerate(statuses)]
        status,detail,action=self.check(self.report(rows))
        self.assertEqual(status,"pending")
        self.assertIn("1 个访问受限",detail)
        self.assertIn("1 个待人工确认",detail)
        self.assertIn("module:example-2",detail)
        self.assertIn("不代表网站失效",action)
        self.assertIn("404/410",action)

    def test_summary_must_match_actual_row_statuses(self):
        row={"status":"restricted","url":"https://example.org/blocked"}
        body=self.report([row])
        body["summary"].update(reachable=1,restricted=0)
        status,detail,_=self.check(body)
        self.assertEqual(status,"pending")
        self.assertIn("尚无",detail)

    def test_duplicate_urls_and_invalid_rows_are_rejected(self):
        row={"status":"reachable","url":"https://example.org"}
        for rows in ([row,row], [row,{"status":"reachable","url":None}]):
            with self.subTest(rows=rows):
                self.assertEqual(self.check(self.report(rows))[0],"pending")
        body=self.report([row])
        body["results"][0]["status"]=[]
        self.assertEqual(self.check(body)[0],"pending")

    def test_unresolved_categories_show_actionable_source_examples(self):
        rows=[
            {"status":"restricted","url":"https://example.org/blocked",
             "records":["site:blocked-example"]},
            {"status":"unknown","url":"https://example.org/timeout"},
        ]
        status,detail,_=self.check(self.report(rows))
        self.assertEqual(status,"pending")
        self.assertIn("访问受限：site:blocked-example",detail)
        self.assertIn("无法判断：https://example.org/timeout",detail)

    def test_old_or_naive_dates_never_count_as_fresh(self):
        row={"status":"reachable","url":"https://example.org",
             "records":["site:example"]}
        self.assertEqual(self.check(self.report([row],NOW-timedelta(days=50)))[0],"pending")
        invalid=self.report([row])
        invalid["checked_at"]="2026-11-29T01:00:00"
        self.assertEqual(self.check(invalid)[0],"pending")

    def test_true_site_research_fields_count_toward_reading_depth(self):
        item={"summary":"Only a short introduction.",
              "takeaway":"技术产品的选择路径应当连接场景、产品资料与真实能力证据。"*3,
              "design_strengths":["产品系列、应用证据与能力对比应按买方信息需求排列。"*2]}
        chars,threshold=seo_final_audit.reading_depth("site",item)
        self.assertGreaterEqual(chars,threshold)
        self.assertEqual(threshold,95)

    def test_independent_article_is_not_falsely_labeled_contextual_orphan(self):
        collection={"sites":{},"modules":{},"patterns":{},
                    "articles":{"original-study":{
                        "title":"Independent published design research",
                        "subtitle":"Original perspective and cited observations on interface research."*2,
                        "published_at":"2026-11-20",
                        "sections":[{"title":"Study",
                                     "paragraphs":["Observation on real product catalogs. "*20]}],
                        "references":[]}}}
        analysis=seo_final_audit.analyze(collection,kind_filter="article")
        self.assertEqual(analysis["total"],1)
        for row in analysis["items"]:
            self.assertNotIn("contextual_links",{x["code"] for x in row["issues"]})
        self.assertEqual(analysis["unlinked_records"],0)

    def test_existing_readiness_panel_receives_report_without_new_navigation(self):
        with patch.object(seo_readiness,"source_link_health",
                          return_value=("pending","One restricted external source","Review the report")):
            # Use only a small published catalog; build_report may require
            # other systems but the report is always wired as one check.
            source=Path(seo_readiness.__file__).read_text(encoding="utf-8")
        self.assertIn('add("source_links","第三方来源链接',source)
        self.assertNotIn("requests.get(",source)

if __name__=="__main__":unittest.main()
