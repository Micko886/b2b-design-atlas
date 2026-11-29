"""V53.0 navigation, cross-kind review queue and admin permission regressions."""
import re
import unittest
from pathlib import Path

STATIC=Path("/srv/atlas/static")
PRIMARY=("工作台","内容管理","媒体资源","审核发布","运营中心","系统设置")


class V530WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.admin=(STATIC/"admin.html").read_text(encoding="utf-8")
        cls.cms=(STATIC/"cms.html").read_text(encoding="utf-8")
        cls.js=(STATIC/"assets/cms.js").read_text(encoding="utf-8")
        cls.admin_js=(STATIC/"assets/admin.js").read_text(encoding="utf-8")
        cls.css=(STATIC/"assets/cms.css").read_text(encoding="utf-8")
        cls.admin_css=(STATIC/"assets/admin.css").read_text(encoding="utf-8")
        cls.browser=Path("/srv/atlas/tests/browser/cms-v525.spec.mjs").read_text(encoding="utf-8")

    def test_six_primary_destinations_match_both_pages(self):
        for page in (self.admin,self.cms):
            segment=page.split('<nav class="side-nav atlas-v521-nav atlas-v530-nav"',1)[1].split("</nav>",1)[0]
            for name in PRIMARY:
                with self.subTest(page="admin" if page is self.admin else "cms",name=name):
                    self.assertEqual(segment.count("<span>"+name+"</span>"),1)
            self.assertIn('href="/"',segment)
        self.assertIn("atlas-v530-nav",self.admin_css)

    def test_settings_and_media_are_single_destinations_with_unique_ids(self):
        for id in ("cms-review-shortcut","cms-media-open","cms-schedules-open",
                   "cms-settings-open","cms-review-dialog","cms-review-queue",
                   "cms-settings-dialog","cms-tools-menu","cms-categories-open",
                   "cms-tags-open","cms-team-open","cms-export"):
            with self.subTest(id=id):
                self.assertEqual(self.cms.count('id="'+id+'"'),1)
        self.assertIn('id="cms-settings-open" class="side-link',self.cms)
        self.assertIn('id="cms-media-open" class="side-link',self.cms)
        self.assertIn('cms-v530-settings-tools',self.cms)

    def test_review_queue_fetches_all_four_types_and_handles_partial_failures(self):
        self.assertIn("async function refreshReviewQueue()",self.js)
        self.assertIn("Object.keys(kinds)",self.js)
        self.assertIn("Promise.allSettled(types.map(kind=>api('/api/admin/content?kind='+kind))",self.js)
        self.assertIn("out.value.items.filter(x=>x.status==='review')",self.js)
        self.assertIn("部分栏目读取失败",self.js)
        self.assertIn("data-review-open-kind",self.js)
        self.assertIn("data-review-open-slug",self.js)
        self.assertIn("async function openReviewRecord(kind,slug)",self.js)
        self.assertIn("if(state.selected?.slug!==slug||state.selected?.kind!==kind)return",self.js)
        self.assertIn("setEditorTab('review')",self.js)

    def test_permission_checks_precede_sensitive_ui_actions(self):
        self.assertIn("if(!can('view')){message('当前账号没有内容查看权限。'",self.js)
        self.assertIn("if(!can('view')){message('当前账号没有查看设置的权限。'",self.js)
        self.assertIn("$('#cms-settings-open').hidden=!can('view')",self.js)
        self.assertIn("$('#cms-media-open').hidden=!can('media')",self.js)
        self.assertIn("$('#cms-review-shortcut').hidden=!can('view')",self.js)
        self.assertIn("$('#cms-tools-menu').hidden=true",self.js)
        self.assertIn('data-owner-only hidden',self.cms)

    def test_media_schedule_review_settings_are_valid_deep_links(self):
        for item in ("media","review","schedule","settings"):
            with self.subTest(item=item):
                self.assertIn("routeParams.get('workspace')==='"+item+"'",self.js)
                self.assertIn("workspace="+item,self.admin)
        for kind in ("site","module","pattern","article"):
            self.assertIn(kind+":{title:",self.js)
        self.assertIn("markWorkspace('operations')",self.js)

    def test_content_editor_and_mobile_responsiveness_preserved(self):
        self.assertIn("function setStudioMode(editing)",self.js)
        self.assertIn("root.innerHTML=topbar+siteHeader+rejectionNote+tabs",self.js)
        self.assertIn("@media(max-width:600px)",self.css)
        self.assertIn(".cms-v530-review-row",self.css)
        self.assertIn(".cms-v530-settings-tools",self.css)
        self.assertIn(".atlas-v530-nav",self.admin_css)

    def test_first_autosave_unlocks_submit_after_busy_state(self):
        self.assertIn("function syncBusyButtonState(button,disabled)",self.js)
        self.assertIn("if(state.busy)button.dataset.cmsBeforeBusy=disabled?'1':'0'",self.js)
        self.assertIn("button.disabled=state.busy?true:disabled",self.js)
        self.assertIn("syncBusyButtonState($('[data-editor-submit]'),false)",self.js)
        self.assertIn("button.disabled=button.dataset.cmsBeforeBusy==='1'",self.js)
        self.assertIn("site editor autosaves and reviewer transitions work",self.browser)

    def test_browser_regression_includes_navigation_roles_and_no_db_writes(self):
        for term in ("V53.0 unified review inbox opens all four types",
                     "V53.0 media and settings are separate role-gated entries",
                     "V53.0 low-privilege roles cannot open settings",
                     "V53.0 admin and CMS navigation share six labels",
                     "no production writes"):
            with self.subTest(term=term):
                self.assertIn(term,self.browser)

    def test_versions_are_explicit_for_all_shell_assets(self):
        for value in ("admin.css?v=5300",):
            self.assertIn(value,self.cms)
        self.assertRegex(self.cms,r"cms\.js\?v=\d{4,}")
        self.assertRegex(self.cms,r"cms\.css\?v=\d{4,}")
        for value in ("admin.js?v=5300","admin.css?v=5300"):
            self.assertIn(value,self.admin)

    def test_no_single_dom_selector_iteration(self):
        for pattern in (r"(?<!\$)\$\([^)]*\)\.forEach",r"for\s*\([^)]*\bof\s+\$\("):
            self.assertFalse(re.search(pattern,self.js))


class K10KeywordResearchTests(unittest.TestCase):
    def test_snapshot_preserves_research_status_and_pagination(self):
        from app import keyword_research as k
        data=k.search()
        self.assertEqual(data["total"],2099)
        self.assertEqual(data["summary"]["direct_verified"],0)
        self.assertEqual(data["summary"]["market_references"],3)
        self.assertEqual(len(data["items"]),25)
        self.assertTrue(data["read_only"])
        second=k.search(offset=25)
        self.assertFalse({(r["language"],r["keyword"]) for r in data["items"]}&{(r["language"],r["keyword"]) for r in second["items"]})
        selected=k.search(language="en",level="stretch",limit=100)
        self.assertEqual(selected["matched"],13)
        self.assertTrue(all(r["language"]=="en" and r["level"]=="stretch" for r in selected["items"]))
        self.assertEqual(k.search(evidence="reference")["matched"],3)
        self.assertTrue(all(r["validation"]=="pending" for r in k.snapshot()))
    def test_endpoint_authorization_and_private_response(self):
        from app import cms_routes,keyword_research
        from fastapi import FastAPI,HTTPException
        from unittest.mock import patch
        import json
        app=FastAPI()
        cms_routes.register_cms_routes(app)
        endpoint=next(r.endpoint for r in app.routes if r.path=="/api/admin/seo/keywords")
        with patch.object(cms_routes,"require_admin",side_effect=HTTPException(403,"Forbidden")),patch.object(keyword_research,"search") as search:
            with self.assertRaises(HTTPException) as err:endpoint(object())
            self.assertEqual(err.exception.status_code,403)
            search.assert_not_called()
        with patch.object(cms_routes,"require_admin",return_value={"user_id":"test"}),patch.object(cms_routes,"ensure_cms"),patch.object(cms_routes.user_auth,"db"),patch.object(keyword_research,"reviewed_history",return_value={}):
            response=endpoint(object(),language="zh",limit=5)
            self.assertEqual(response.headers["cache-control"],"private, no-store")
            self.assertEqual(response.headers["x-robots-tag"],"noindex")
            self.assertEqual(len(json.loads(response.body)["items"]),5)
            with self.assertRaises(HTTPException) as err:endpoint(object(),limit=101)
            self.assertEqual(err.exception.status_code,422)

class K12KeywordImportTests(unittest.TestCase):
    def sample(self,**overrides):
        from app import keyword_imports as k
        import csv,io
        row=dict(zip(k.FIELDS,("b2b website design","en","US","Google","Example provider","2026-01-01","0","10","","","","https://example.org/report")))
        row.update(overrides)
        out=io.StringIO()
        writer=csv.DictWriter(out,fieldnames=k.FIELDS)
        writer.writeheader();writer.writerow(row)
        return out.getvalue()
    def test_validation_rejects_invalid_metrics_and_preserves_zero(self):
        from app import keyword_imports as k
        rows=k.parse_import(self.sample())
        self.assertEqual(rows[0]["volume"],0)
        self.assertIsNone(rows[0]["cpc"])
        self.assertEqual(rows[0]["confidence"],"imported_unverified")
        for invalid in ({"kd":"101"},{"market":"UNKNOWN"},{"cpc":"2.50"},{"source_url":"http://example.org"},{"observed_at":"2999-01-01"},{"keyword":"nonexistent-unknown-phrase-xxxx"},{"search_volume":"-1"},{"search_volume":"1.5"},{"paid_competition_pct":"101"}):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                k.parse_import(self.sample(**invalid))
        raw=self.sample()
        with self.assertRaises(ValueError):k.parse_import(raw+raw.splitlines()[1]+"\n")
    def test_import_review_roundtrip_and_permissions(self):
        import tempfile,json
        from pathlib import Path
        from unittest.mock import patch
        from fastapi import FastAPI,HTTPException
        from app import cms_routes as c,user_auth
        app=FastAPI();c.register_cms_routes(app)
        routes={(r.path,m):r.endpoint for r in app.routes for m in (r.methods or set())}
        base="/api/admin/seo/keyword-imports"
        data=c.KeywordImportData(csv=self.sample())
        save=routes[(base,"POST")]
        with patch.object(c,"require_admin",side_effect=HTTPException(403,"Forbidden")),patch.object(c,"ensure_cms") as ensure:
            with self.assertRaises(HTTPException):save(data,object())
            ensure.assert_not_called()
        with tempfile.TemporaryDirectory() as tmp,patch.object(user_auth,"PG_URL",""),patch.object(user_auth,"SQLITE_DEMO",True),patch.object(user_auth,"SQLITE_FILE",str(Path(tmp)/"test.db")),patch.object(c,"ensure_cms"),patch.object(c,"require_admin",return_value={"user_id":"test"}) as auth:
            with user_auth.db() as db:
                for sql in c.SCHEMA:
                    if "atlas_keyword_import_batches" in sql:db.execute(sql)
            preview=routes[(base+"/validate","POST")](data,object())
            self.assertEqual(preview["status"],"validation_only")
            self.assertEqual(json.loads(routes[(base,"GET")](object()).body)["items"],[])
            batch=save(data,object())
            self.assertEqual(batch["status"],"pending")
            with self.assertRaises(HTTPException) as error:save(data,object())
            self.assertEqual(error.exception.status_code,409)
            review=routes[(base+"/{batch_id}/review","POST")]
            review(batch["id"],c.KeywordReviewData(status="reviewed",note="Checked the supplied source"),object())
            self.assertEqual(auth.call_args.kwargs["permission"],"review")
            detail=json.loads(routes[(base+"/{batch_id}","GET")](batch["id"],object()).body)
            self.assertEqual(detail["status"],"reviewed")
            self.assertEqual(detail["items"][0]["confidence"],"imported_unverified")
            from app import keyword_research as k
            with user_auth.db() as db:
                history=k.reviewed_history(db)
            data=k.search(q="b2b website design",language="en",evidence="reviewed",history=history)
            self.assertEqual(data["matched"],1)
            self.assertEqual(data["summary"]["reviewed_observations"],1)
            self.assertEqual(data["summary"]["direct_verified"],0)
            self.assertEqual(data["items"][0]["evidence"][-1]["confidence"],"reviewed_import_unverified")
            self.assertFalse(any(x.get("confidence")=="reviewed_import_unverified" for r in k.snapshot() for x in r["evidence"]))
            metrics=json.loads(routes[("/api/admin/seo/keyword-metrics","GET")](object(),"b2b website design","en").body)
            self.assertEqual(metrics["series"][0]["latest"]["volume"],0)
            self.assertFalse(metrics["direct_verified"])

            with self.assertRaises(HTTPException) as error:review(batch["id"],c.KeywordReviewData(status="rejected",note="Repeated review"),object())
            self.assertEqual(error.exception.status_code,409)

class K122MetricHistoryTests(unittest.TestCase):
    def test_series_comparisons_separate_markets_providers_currencies_and_conflicts(self):
        from app import keyword_research as k
        def obs(day,volume,**changes):
            return {"market":"US","engine":"Google","provider":"Example","currency":"USD","observed_at":day,"volume":volume,"kd":10,"cpc":2,"paid_competition_pct":None,"confidence":"reviewed_import_unverified",**changes}
        points=[obs("2026-01-01",0),obs("2026-02-01",100),obs("2026-02-01",100),
                obs("2026-02-01",99,market="GB"),obs("2026-02-01",88,provider="Other"),
                obs("2026-02-01",77,currency="EUR"),obs("2026-02-01",66,engine="Bing"),
                obs("2026-03-01",999,confidence="imported_unverified")]
        series=k.metric_series(points)
        self.assertEqual(len(series),5)
        primary=next(r for r in series if r["market"]=="US" and r["engine"]=="Google" and r["provider"]=="Example" and r["currency"]=="USD")
        self.assertEqual(primary["latest"]["date"],"2026-02-01")
        self.assertEqual(primary["latest"]["observations"],2)
        self.assertEqual(primary["delta"]["volume"],100)
        self.assertIsNone(primary["delta"]["paid_competition_pct"])
        points.append(obs("2026-02-01",101))
        primary=next(r for r in k.metric_series(points) if r["market"]=="US" and r["engine"]=="Google" and r["provider"]=="Example" and r["currency"]=="USD")
        self.assertTrue(primary["latest"]["conflict"])
        self.assertIsNone(primary["latest"]["volume"])
        self.assertIsNone(primary["delta"]["volume"])

    def test_only_reviewed_batches_are_selected(self):
        from app import keyword_research as k
        from unittest.mock import Mock
        import json
        db=Mock()
        db.all.return_value=[{"id":"one","reviewed_at":"2026-02-01","rows_json":json.dumps([{"keyword":"B2B website design","language":"en","market":"US"}])}]
        rows=k.reviewed_history(db)
        self.assertIn("WHERE status='reviewed'",db.all.call_args.args[0])
        self.assertEqual(rows[("en","b2b website design")][0]["confidence"],"reviewed_import_unverified")

if __name__=="__main__":
    unittest.main()
