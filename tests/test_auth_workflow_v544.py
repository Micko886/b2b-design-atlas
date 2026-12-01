"""V54.4: real auth/session/CSRF/CMS role lifecycle on a disposable local SQLite database.

No fixture uses Render PostgreSQL, an existing account, an email address belonging
to a person, or the public preview's mutation endpoints.
"""
import os
import tempfile
import unittest
import uuid
from contextlib import ExitStack
from http.cookies import SimpleCookie
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI, HTTPException, Request, Response
from app import admin_routes, cms_access, cms_routes, seo_routes, user_auth


class AuthenticatedWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.tmp=self.stack.enter_context(tempfile.TemporaryDirectory(prefix="atlas-auth-flow-"))
        self.stack.enter_context(patch.dict(os.environ,{"ATLAS_BOOTSTRAP_ADMIN_PASSWORD":""}))
        self.stack.enter_context(patch.object(user_auth,"PG_URL",""))
        self.stack.enter_context(patch.object(user_auth,"SQLITE_DEMO",True))
        self.stack.enter_context(patch.object(user_auth,"SQLITE_FILE",str(Path(self.tmp)/"auth.sqlite3")))
        self.stack.enter_context(patch.object(user_auth,"READY",False))
        self.stack.enter_context(patch.object(cms_access,"ROLE_READY",False))
        self.stack.enter_context(patch.object(cms_routes,"CMS_READY",False))
        self.owners=set()
        self.stack.enter_context(patch.object(cms_access,"OWNER_IDS",self.owners))
        self.stack.enter_context(patch.object(admin_routes,"ADMIN_IDS",self.owners))
        self.base={"sites":{},"modules":{},"patterns":{},"articles":{}}
        self.stack.enter_context(patch.object(cms_routes,"base_maps",return_value=self.base))
        self.stack.enter_context(patch.object(cms_routes.seo_routes,"catalog",
                                              side_effect=lambda:cms_routes.merge_catalog(self.base)))
        self.stack.enter_context(patch("app.cms_schedule.publish_due",return_value=0))
        cms_routes.invalidate()
        self.addCleanup(cms_routes.invalidate)
        app=FastAPI()
        # The auth module mounts an APIRouter. Capture its child endpoints
        # explicitly: this also works with lightweight FastAPI route wrappers.
        with patch.object(app,"include_router",wraps=app.include_router) as mount:
            user_auth.register_auth_routes(app)
        auth_router=mount.call_args.args[0]
        cms_routes.register_cms_routes(app)
        admin_routes.register_admin_routes(app)
        all_routes=[(route.path,route) for route in app.routes
                    if getattr(route,"methods",None)]
        all_routes.extend((route.path,route)
                          for route in auth_router.routes
                          if getattr(route,"methods",None))
        self.endpoints={(url,method):route.endpoint for url,route in all_routes
                        for method in route.methods}

    def call(self,method,path,*args):
        return self.endpoints[(path,method)](*args)

    def request(self,method="GET",token=None,csrf=None,origin="https://atlas.test"):
        headers=[(b"host",b"atlas.test")]
        if origin is not None:headers.append((b"origin",origin.encode()))
        if token is not None:
            headers.append((b"cookie",("atlas_session="+token).encode()))
        if csrf is not None:
            headers.append((b"x-csrf-token",csrf.encode()))
        return Request({"type":"http","method":method,"path":"/","scheme":"https",
                        "headers":headers,"query_string":b"",
                        "client":("127.0.0.1",10101),"server":("atlas.test",443)})

    def register(self,account):
        response=Response()
        email=account+"@example.test"
        result=self.call("POST","/api/auth/register",
                         user_auth.Register(email=email,display_name="Atlas "+account,
                                            password="Test-Password-234!"),
                         self.request("POST"),response)
        cookie=SimpleCookie()
        cookie.load(response.headers["set-cookie"])
        token=cookie[user_auth.COOKIE].value
        self.assertGreaterEqual(len(token),32)
        self.assertIn("httponly",response.headers["set-cookie"].lower())
        self.assertIn("secure",response.headers["set-cookie"].lower())
        return {"id":result["user"]["id"],"email":email,"token":token,"csrf":result["csrf_token"]}

    def authed(self,account,method="GET",csrf=True,origin="https://atlas.test"):
        return self.request(method,account["token"],
                            account["csrf"] if csrf else None,origin)

    def grant(self,account,role,actor):
        cms_access.ensure_roles()
        with user_auth.db() as db:
            db.execute("""INSERT INTO atlas_cms_roles(user_id,role,granted_by,updated_at)
                          VALUES(?,?,?,?)""",(account["id"],role,actor["id"],user_auth.now()))

    @staticmethod
    def draft(slug,summary):
        return {"id":slug,"name":"QA Reference","url":"https://example.org",
                "sector":"Industrial","summary":summary,"screenshot_url":""}

    def test_loopback_http_is_only_allowed_for_disposable_sqlite(self):
        local=self.request("POST",origin="http://localhost:8765")
        local.scope["headers"]=[(b"host",b"localhost:8765"),
                                (b"origin",b"http://localhost:8765")]
        user_auth.origin(local)
        with patch.object(user_auth,"SQLITE_DEMO",False):
            with self.assertRaises(HTTPException) as denied:
                user_auth.origin(local)
            self.assertEqual(denied.exception.status_code,403)
        with patch.object(user_auth,"PG_URL","postgresql://example.invalid/test"):
            with self.assertRaises(HTTPException) as denied:
                user_auth.origin(local)
            self.assertEqual(denied.exception.status_code,403)
        with self.assertRaises(HTTPException) as denied:
            user_auth.origin(self.request("POST",origin="http://attacker.example"))
        self.assertEqual(denied.exception.status_code,403)

    def test_session_cookie_login_logout_and_csrf_guards(self):
        owner=self.register("owner")
        self.owners.add(owner["id"])
        identity=self.call("GET","/api/auth/me",self.authed(owner),Response())
        self.assertTrue(identity["authenticated"])
        self.assertEqual(identity["user"]["id"],owner["id"])
        self.assertNotIn("password_hash",identity["user"])
        with self.assertRaises(HTTPException) as missing:
            self.call("POST","/api/auth/logout",self.authed(owner,"POST",csrf=False),Response())
        self.assertEqual(missing.exception.status_code,403)
        with self.assertRaises(HTTPException) as wrong_origin:
            self.call("POST","/api/auth/logout",
                      self.authed(owner,"POST",origin="https://attacker.example"),Response())
        self.assertEqual(wrong_origin.exception.status_code,403)
        self.assertTrue(self.call("POST","/api/auth/logout",self.authed(owner,"POST"),Response())["ok"])
        self.assertFalse(self.call("GET","/api/auth/me",self.authed(owner),Response())["authenticated"])
        with self.assertRaises(HTTPException) as invalid:
            self.call("POST","/api/auth/login",user_auth.Login(
                email=owner["email"],password="invalid"),self.request("POST"),Response())
        self.assertEqual(invalid.exception.status_code,401)
        login=self.call("POST","/api/auth/login",user_auth.Login(
            email=owner["email"],password="Test-Password-234!"),self.request("POST"),Response())
        self.assertEqual(login["user"]["id"],owner["id"])
        self.assertTrue(login["authenticated"])

    def test_roles_protect_actual_draft_review_publish_and_public_snapshot(self):
        owner=self.register("owner")
        editor=self.register("editor")
        reviewer=self.register("reviewer")
        ordinary=self.register("ordinary")
        self.owners.add(owner["id"])
        self.grant(editor,"editor",owner)
        self.grant(reviewer,"reviewer",owner)
        slug="verified-qa-case"
        payload=self.draft(slug,"Only a private draft")
        create=cms_routes.Create(kind="site",slug=slug,payload=payload)
        with self.assertRaises(HTTPException) as guest:
            self.call("POST","/api/admin/content",create,self.request("POST"))
        self.assertEqual(guest.exception.status_code,401)
        with self.assertRaises(HTTPException) as ordinary_denied:
            self.call("POST","/api/admin/content",create,self.authed(ordinary,"POST"))
        self.assertEqual(ordinary_denied.exception.status_code,403)
        with self.assertRaises(HTTPException) as missing_csrf:
            self.call("POST","/api/admin/content",create,self.authed(editor,"POST",csrf=False))
        self.assertEqual(missing_csrf.exception.status_code,403)
        with self.assertRaises(HTTPException) as reviewer_denied:
            self.call("POST","/api/admin/content",create,self.authed(reviewer,"POST"))
        self.assertEqual(reviewer_denied.exception.status_code,403)
        created=self.call("POST","/api/admin/content",create,self.authed(editor,"POST"))
        self.assertEqual(created["status"],"draft")
        self.assertNotIn(slug,[x["id"] for x in cms_routes.public_payload("site")["sites"]])
        submitted=self.call("POST","/api/admin/content/{kind}/{slug}/submit",
                            "site",slug,cms_routes.Change(expected_revision=1),
                            self.authed(editor,"POST"))
        self.assertEqual(submitted["status"],"review")
        with self.assertRaises(HTTPException) as edit_publish:
            self.call("POST","/api/admin/content/{kind}/{slug}/publish",
                      "site",slug,cms_routes.Change(expected_revision=submitted["revision"]),
                      self.authed(editor,"POST"))
        self.assertEqual(edit_publish.exception.status_code,403)
        with self.assertRaises(HTTPException) as stale:
            self.call("POST","/api/admin/content/{kind}/{slug}/publish",
                      "site",slug,cms_routes.Change(expected_revision=1),
                      self.authed(reviewer,"POST"))
        self.assertEqual(stale.exception.status_code,409)
        self.assertNotIn(slug,[x["id"] for x in cms_routes.public_payload("site")["sites"]])
        published=self.call("POST","/api/admin/content/{kind}/{slug}/publish",
                            "site",slug,cms_routes.Change(expected_revision=submitted["revision"]),
                            self.authed(reviewer,"POST"))
        self.assertEqual(published["status"],"published")
        public=next(x for x in cms_routes.public_payload("site")["sites"] if x["id"]==slug)
        self.assertEqual(public["summary"],"Only a private draft")
        with self.assertRaises(HTTPException) as reviewer_edit:
            self.call("PUT","/api/admin/content/{kind}/{slug}",
                      "site",slug,cms_routes.Draft(
                          expected_revision=published["revision"],
                          payload=self.draft(slug,"Never from reviewer")),
                      self.authed(reviewer,"PUT"))
        self.assertEqual(reviewer_edit.exception.status_code,403)
        updated=self.call("PUT","/api/admin/content/{kind}/{slug}",
                          "site",slug,cms_routes.Draft(
                              expected_revision=published["revision"],
                              payload=self.draft(slug,"Unreviewed changes")),
                          self.authed(editor,"PUT"))
        self.assertEqual(updated["status"],"draft")
        public=next(x for x in cms_routes.public_payload("site")["sites"] if x["id"]==slug)
        self.assertEqual(public["summary"],"Only a private draft")

    def test_all_four_seo_content_types_publish_only_after_approval(self):
        """HTTP SEO output follows actual CMS snapshots, not any unreviewed draft.

        This workflow uses the same disposable SQLite fixture as auth tests.
        No production users, PostgreSQL rows, or preview pages are modified.
        """
        owner=self.register("seo-owner")
        editor=self.register("seo-editor")
        reviewer=self.register("seo-reviewer")
        self.owners.add(owner["id"])
        self.grant(editor,"editor",owner)
        self.grant(reviewer,"reviewer",owner)
        categories=cms_routes.article_categories()
        self.assertTrue(categories,"At least one published article category is required")
        source_kind=[
            ("site","qa-seo-site","websites",{
                "name":"Research Source", "url":"https://example.org",
                "sector":"Manufacturing", "summary":"Original industry observation",
                "screenshot_url":"/screenshots/sites/vast.webp"}),
            ("module","qa-seo-module","sections",{
                "title":"Evidence Hero", "site_id":"qa-seo-site","category":"Hero",
                "lesson":"Show verifiable product context",
                "screenshot_url":"/screenshots/modules/qa-seo-module.webp"}),
            ("pattern","qa-seo-pattern","patterns",{
                "title":"Proof-first design", "family":"Navigation",
                "question":"How do buyers evaluate a product?",
                "principle":"Show sources near claims",
                "modules":["qa-seo-module"]}),
            ("article","qa-seo-article","insights",{
                "title":"How to evaluate B2B designs",
                "subtitle":"Original editorial introduction",
                "category":categories[0]["id"],"author":"B2B Atlas 编辑部",
                "cover_site":"qa-seo-site",
                "sections":[{"title":"Research findings",
                             "blocks":[{"type":"paragraph",
                                        "text":"Evidence-backed case analysis with original context."}]}],
                "references":[["website","qa-seo-site"],
                              ["module","qa-seo-module"],["pattern","qa-seo-pattern"]]
            })
        ]
        from fastapi import FastAPI
        seo_app=FastAPI()
        seo_routes.register_seo_routes(seo_app)
        sitemap=next(route.endpoint for route in seo_app.routes
                     if getattr(route,"path","")=="/sitemap.xml")
        def html(route):
            return seo_routes.seo_document(route).body.decode("utf-8")
        def sitemap_text():
            return sitemap().body.decode("utf-8")
        for kind,slug,route,data in source_kind:
            with self.subTest(kind=kind):
                original_title="Approved "+kind+" research"
                original_desc="Approved "+kind+" SEO summary based on published evidence."
                payload={**data,"id":slug,"seo_title":original_title,
                         "seo_description":original_desc,
                         "seo_keywords":"B2B, documented research",
                         "seo_image":"/screenshots/sites/vast.webp"}
                path=route+"/"+slug
                created=self.call("POST","/api/admin/content",
                                  cms_routes.Create(kind=kind,slug=slug,payload=payload),
                                  self.authed(editor,"POST"))
                self.assertEqual(created["status"],"draft")
                self.assertEqual(seo_routes.seo_document(path).status_code,404)
                self.assertNotIn(path,sitemap_text())
                self.assertNotIn(original_desc,html(route))
                submitted=self.call("POST","/api/admin/content/{kind}/{slug}/submit",
                                    kind,slug,cms_routes.Change(expected_revision=created["revision"]),
                                    self.authed(editor,"POST"))
                self.assertEqual(submitted["status"],"review")
                self.assertEqual(seo_routes.seo_document(path).status_code,404)
                published=self.call("POST","/api/admin/content/{kind}/{slug}/publish",
                                    kind,slug,cms_routes.Change(expected_revision=submitted["revision"]),
                                    self.authed(reviewer,"POST"))
                self.assertEqual(published["status"],"published")
                response=seo_routes.seo_document(path)
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.headers["X-Robots-Tag"],"index, follow")
                body=response.body.decode("utf-8")
                self.assertIn(original_title,body)
                self.assertIn(original_desc,body)
                self.assertIn('name="description"',body)
                self.assertIn('rel="canonical"',body)
                self.assertIn('application/ld+json',body)
                self.assertIn('"keywords": "B2B, documented research"',body)
                self.assertIn("https://b2b-design-atlas-preview.onrender.com/screenshots/sites/vast.webp",body)
                self.assertIn(path,sitemap_text())
                pending={**payload,"seo_title":"UNREVIEWED "+original_title,
                         "seo_description":"UNREVIEWED "+original_desc}
                updated=self.call("PUT","/api/admin/content/{kind}/{slug}",
                                  kind,slug,cms_routes.Draft(
                                      expected_revision=published["revision"],
                                      payload=pending),self.authed(editor,"PUT"))
                self.assertEqual(updated["status"],"draft")
                body=html(path)
                self.assertIn(original_title,body)
                self.assertIn(original_desc,body)
                self.assertNotIn("UNREVIEWED",body)
                self.assertIn(path,sitemap_text())
        # The private draft of one record never changes its published snapshot.
        kind,slug,route,_=source_kind[-1]
        archived=self.call("POST","/api/admin/content/{kind}/{slug}/archive",
                           kind,slug,cms_routes.Change(expected_revision=4),
                           self.authed(reviewer,"POST"))
        self.assertEqual(archived["status"],"archived")
        self.assertEqual(seo_routes.seo_document(route+"/"+slug).status_code,404)
        self.assertNotIn(route+"/"+slug,sitemap_text())

    def test_favorites_are_isolated_and_require_valid_csrf(self):
        user_a=self.register("collector-a")
        user_b=self.register("collector-b")
        item=user_auth.Item(collection="saved",key="site:verified-reference")
        with self.assertRaises(HTTPException) as guest:
            self.call("POST","/api/me/library",item,self.request("POST"))
        self.assertEqual(guest.exception.status_code,401)
        with self.assertRaises(HTTPException) as csrf:
            self.call("POST","/api/me/library",item,self.authed(user_a,"POST",csrf=False))
        self.assertEqual(csrf.exception.status_code,403)
        self.assertTrue(self.call("POST","/api/me/library",item,self.authed(user_a,"POST"))["ok"])
        a=self.call("GET","/api/me/library",self.authed(user_a),Response())
        b=self.call("GET","/api/me/library",self.authed(user_b),Response())
        self.assertIn("site:verified-reference",a["saved"])
        self.assertNotIn("site:verified-reference",b["saved"])
        self.call("DELETE","/api/me/library/{collection}/{kind}/{slug}",
                  "saved","site","verified-reference",self.authed(user_a,"DELETE"))
        self.assertNotIn("site:verified-reference",
                         self.call("GET","/api/me/library",self.authed(user_a),Response())["saved"])


    def test_private_workspace_folder_note_comparison_and_export_isolation(self):
        a=self.register("workspace-a")
        b=self.register("workspace-b")
        key="site:verified-reference"
        for collection in ("saved","board"):
            self.call("POST","/api/me/library",user_auth.Item(collection=collection,key=key),self.authed(a,"POST"))
        note=user_auth.Note(key=key,note="Private research note")
        self.call("PATCH","/api/me/library/note",note,self.authed(a,"PATCH"))
        with self.assertRaises(HTTPException) as denied:
            self.call("PATCH","/api/me/library/note",note,self.authed(b,"PATCH"))
        self.assertEqual(denied.exception.status_code,404)
        folder=self.call("POST","/api/me/folders",user_auth.FolderPayload(name="Private folder"),self.authed(a,"POST"))
        self.call("POST","/api/me/folders/{folder_id}/items",folder["id"],user_auth.FolderItem(key=key),self.authed(a,"POST"))
        with self.assertRaises(HTTPException) as denied:
            self.call("DELETE","/api/me/folders/{folder_id}",folder["id"],self.authed(b,"DELETE"))
        self.assertEqual(denied.exception.status_code,404)
        annotation=user_auth.Annotation(key=key,note="Private annotation",tags=["research"])
        self.call("PATCH","/api/me/library/annotation",annotation,self.authed(a,"PATCH"))
        comparison=self.call("POST","/api/me/comparisons",user_auth.ComparisonPayload(name="Private comparison",site_ids=["vast","fictiv"]),self.authed(a,"POST"))
        with self.assertRaises(HTTPException) as denied:
            self.call("DELETE","/api/me/comparisons/{comparison_id}",comparison["id"],self.authed(b,"DELETE"))
        self.assertEqual(denied.exception.status_code,404)
        response=Response()
        exported=self.call("GET","/api/me/export",self.authed(a),response)
        self.assertEqual(response.headers["Cache-Control"],"no-store")
        self.assertEqual(exported["library"]["notes"][key],note.note)
        self.assertIn(key,exported["library"]["folderItems"][folder["id"]])
        self.assertEqual(exported["library"]["annotations"][key]["note"],annotation.note)
        self.assertEqual(exported["library"]["comparisons"][0]["id"],comparison["id"])
        other=self.call("GET","/api/me/export",self.authed(b),Response())["library"]
        for field in ("saved","board","folders","comparisons"):
            self.assertEqual(other[field],[])
        for field in ("notes","annotations","folderItems"):
            self.assertEqual(other[field],{})
        self.call("DELETE","/api/me/library/{collection}/{kind}/{slug}","board","site","verified-reference",self.authed(a,"DELETE"))
        with self.assertRaises(HTTPException) as gone:
            self.call("PATCH","/api/me/library/note",note,self.authed(a,"PATCH"))
        self.assertEqual(gone.exception.status_code,404)


    def test_internal_knowledge_lifecycle_and_isolation(self):
        from app import knowledge_entries as k
        owner=self.register("knowledge-owner");self.owners.add(owner["id"])
        editor=self.register("knowledge-editor");reviewer=self.register("knowledge-reviewer")
        outsider=self.register("knowledge-outsider")
        self.grant(editor,"editor",owner);self.grant(reviewer,"reviewer",owner)
        slug="responsive-card";root="/api/admin/knowledge";item=root+"/{slug}"
        p={"title":"Responsive cards","type":"rule","domain":"ui-architecture","source_locale":"en",
           "guidance":"Use content-aware layout.","applicability":"Card grids","checks":["No clipping"],
           "evidence":[{"url":"https://example.org/reference","observed_on":"2026-11-24","claim":"Example supports rule","type":"published-reference"}]}
        with self.assertRaises(HTTPException):
            self.call("GET",root,self.authed(outsider))
        with self.assertRaises(HTTPException):
            self.call("POST",root,k.Create(slug=slug,payload=p),self.authed(editor,"POST",csrf=False))
        result=self.call("POST",root,k.Create(slug=slug,payload=p),self.authed(editor,"POST"))
        self.assertEqual(result["revision"],1)
        with self.assertRaises(HTTPException):
            self.call("POST",item+"/approve",slug,cms_routes.Change(expected_revision=1),self.authed(reviewer,"POST"))
        self.call("POST",item+"/submit",slug,cms_routes.Change(expected_revision=1),self.authed(editor,"POST"))
        with self.assertRaises(HTTPException):
            self.call("POST",item+"/approve",slug,cms_routes.Change(expected_revision=2),self.authed(editor,"POST"))
        self.call("POST",item+"/approve",slug,cms_routes.Change(expected_revision=2),self.authed(reviewer,"POST"))
        data=self.call("GET",item,slug,self.authed(owner))
        self.assertEqual(data["approved"]["guidance"],p["guidance"])
        self.assertNotIn(slug,str(cms_routes.seo_routes.catalog()))
        self.call("PUT",item,slug,k.Draft(expected_revision=3,payload={**p,"guidance":"New draft"}),self.authed(editor,"PUT"))
        data=self.call("GET",item,slug,self.authed(reviewer))
        self.assertEqual(data["approved"]["guidance"],p["guidance"])
        self.assertEqual(data["payload"]["guidance"],"New draft")
        with self.assertRaises(HTTPException):
            self.call("PUT",item,slug,k.Draft(expected_revision=3,payload=p),self.authed(editor,"PUT"))
        self.call("POST",item+"/archive",slug,cms_routes.Change(expected_revision=4),self.authed(reviewer,"POST"))
        self.call("POST",item+"/restore",slug,cms_routes.Restore(expected_revision=5,revision=1),self.authed(editor,"POST"))
        self.assertIsNone(self.call("GET",item,slug,self.authed(owner))["approved"])

    def test_knowledge_review_gates(self):
        from app import knowledge_entries as k
        p={"title":"Rule","type":"rule","domain":"design-quality","source_locale":"en","guidance":"Observe layout","applicability":"Cards","checks":["No clipping"]}
        with self.assertRaises(HTTPException):
            k.check_review(k.clean("rule",p),self.base)
        p["evidence"]=[{"url":"https://example.org","observed_on":"2026-11-24","claim":"Observation","type":"capture"}]
        p["references"]=[{"kind":"site","id":"missing"}]
        with self.assertRaises(HTTPException):
            k.check_review(k.clean("rule",p),self.base)
        p["references"]=[]
        k.check_review(k.clean("rule",p),self.base)

    def test_ai_suggestion_is_opt_in_bounded_and_read_only(self):
        from app import knowledge_ai as ai
        owner=self.register("ai-owner");self.owners.add(owner["id"])
        outsider=self.register("ai-outsider")
        self.base["sites"]["sample"]={"id":"sample","name":"Sample","summary":"Product overview","secret":"do not send"}
        root="/api/admin/knowledge-ai"
        data=ai.SuggestionRequest(kind="site",id="sample",language="en")
        with self.assertRaises(HTTPException):
            self.call("GET",root+"/resources",self.authed(outsider))
        rows=self.call("GET",root+"/resources",self.authed(owner),"site","Sample",0,30)
        self.assertEqual(rows["items"],[{"kind":"site","id":"sample","title":"Sample"}])
        with patch.object(ai,"config",return_value=(False,"","",1)),patch.object(ai,"request_model") as model:
            with self.assertRaises(HTTPException):self.call("POST",root+"/suggest",data,self.authed(owner,"POST"))
            model.assert_not_called()
        with patch.object(ai,"config",return_value=(True,"test-only","test-model",1)),patch.object(ai,"request_model",return_value=({"title":"Rule","guidance":"Example","type":"rule","domain":"ui-architecture","checks":[]},{"input_tokens":120,"output_tokens":40})) as model:
            with self.assertRaises(HTTPException):self.call("POST",root+"/suggest",data,self.authed(owner,"POST",csrf=False))
            result=self.call("POST",root+"/suggest",data,self.authed(owner,"POST"))
            self.assertTrue(result["requires_review"])
            self.assertNotIn("secret",model.call_args.args[2])
            self.assertEqual(model.call_args.args[2]["summary"],"Product overview")
            with self.assertRaises(HTTPException) as capped:self.call("POST",root+"/suggest",data,self.authed(owner,"POST"))
            self.assertEqual(capped.exception.status_code,429)
            model.assert_called_once()
            usage=self.call("GET",root+"/usage",self.authed(owner),7)
            self.assertEqual(usage["today"]["requests"],1)
            self.assertEqual(usage["today"]["success"],1)
            self.assertEqual(usage["today"]["input_tokens"],120)
            self.assertEqual(usage["today"]["output_tokens"],40)
            self.assertEqual(usage["remaining"],0)
        self.assertEqual(self.call("GET","/api/admin/knowledge",self.authed(owner))["total"],0)
        sanitized=ai.normalize_suggestion({"title":"Rule","guidance":"Example","type":"rule","domain":"ui-architecture","checks":[],"evidence":[{"url":"https://fake.example"}]})
        self.assertNotIn("evidence",sanitized)

    def test_knowledge_reverse_relation_and_diff(self):
        from app import knowledge_entries as k
        owner=self.register("relation-owner");self.owners.add(owner["id"])
        self.base["sites"]["sample"]={"id":"sample","name":"Sample"}
        root="/api/admin/knowledge";item=root+"/{slug}"
        payload={"title":"Rule","type":"rule","domain":"ui-architecture","source_locale":"en","references":[{"kind":"site","id":"sample"}]}
        self.call("POST",root,k.Create(slug="rule",payload=payload),self.authed(owner,"POST"))
        related=self.call("GET",root+"/related",self.authed(owner),"site","sample",0,30)
        self.assertEqual(related["total"],1)
        self.assertFalse(related["items"][0]["approved_reference"])
        self.call("PUT",item,"rule",k.Draft(expected_revision=1,payload={**payload,"guidance":"New text"}),self.authed(owner,"PUT"))
        diff=self.call("GET",item+"/diff","rule",self.authed(owner),1)
        self.assertEqual(diff["changed"],[{"field":"guidance","before":None,"after":"New text"}])

    def test_ai_failure_keeps_quota_and_unknown_tokens(self):
        from app import knowledge_ai as ai
        owner=self.register("ai-failure-owner");self.owners.add(owner["id"])
        self.base["sites"]["sample"]={"id":"sample","name":"Sample"}
        root="/api/admin/knowledge-ai"
        with patch.object(ai,"config",return_value=(True,"test-key","test-model",2)),patch.object(ai,"request_model",side_effect=HTTPException(502,"mock")):
            with self.assertRaises(HTTPException):
                self.call("POST",root+"/suggest",ai.SuggestionRequest(kind="site",id="sample"),self.authed(owner,"POST"))
            usage=self.call("GET",root+"/usage",self.authed(owner),7)
            self.assertEqual(usage["today"]["failed"],1)
            self.assertEqual(usage["today"]["measured"],0)
            self.assertEqual(usage["remaining"],1)
        self.assertEqual(ai.token_usage({"usage":{"input_tokens":True,"output_tokens":-1}}),{})

    def test_provider_credentials_separated_and_research_allowlist(self):
        from app import knowledge_ai as ai
        with patch.dict(os.environ,{"ATLAS_AI_PROVIDER":"deepseek","ATLAS_AI_API_KEY":"openai-only","ATLAS_AI_DEEPSEEK_KEY":"","ATLAS_AI_ENABLED":"true","ATLAS_AI_MODEL":"test"}):
            self.assertFalse(ai.config()[0])
            self.assertEqual(ai.provider_key(),"")
        with patch.dict(os.environ,{"ATLAS_AI_PROVIDER":"unknown","ATLAS_AI_API_KEY":"test","ATLAS_AI_ENABLED":"true","ATLAS_AI_MODEL":"test"}):
            self.assertFalse(ai.config()[0])
        blank={key:"" for key in ai.d.research_keys("site")}
        self.assertEqual(ai.normalize_research("site",{**blank,"research_audience":" Engineers "}),{"research_audience":"Engineers"})
        with self.assertRaises(ValueError):ai.normalize_research("site",{**blank,"evidence":[]})
        with self.assertRaises(ValueError):ai.normalize_research("site",{**blank,"research_audience":["bad"]})

    def test_ai_resource_research_does_not_write(self):
        from app import knowledge_ai as ai
        owner=self.register("research-ai-owner");self.owners.add(owner["id"])
        self.base["sites"]["sample"]={"id":"sample","name":"Sample","summary":"Tools for engineers","secret":"not sent"}
        root="/api/admin/knowledge-ai"
        with patch.object(ai,"config",return_value=(True,"test-key","test-model",1)),patch.object(ai,"request_research",return_value=({"research_audience":"Engineers"},{"input_tokens":10,"output_tokens":5})) as model:
            result=self.call("POST",root+"/research",ai.SuggestionRequest(kind="site",id="sample"),self.authed(owner,"POST"))
            self.assertEqual(result["suggestions"],{"research_audience":"Engineers"})
            self.assertNotIn("secret",model.call_args.args[3])
            self.assertNotIn("research_audience",self.base["sites"]["sample"])
            self.assertEqual(self.call("GET",root+"/usage",self.authed(owner),7)["remaining"],0)

    def test_vision_local_image_and_classification_boundaries(self):
        from app import knowledge_ai as ai
        from PIL import Image
        root=Path(self.tmp)/"screenshots";(root/"sites").mkdir(parents=True)
        file=root/"sites"/"sample.webp"
        Image.new("RGB",(32,24),"white").save(file,"WEBP")
        item={"screenshot_url":"/screenshots/sites/sample.webp",ai.d.META:{"rights":"permitted"}}
        data,source=ai.packaged_image(item,root)
        self.assertTrue(data.startswith("data:image/webp;base64,"))
        self.assertEqual((source["width"],source["height"]),(32,24))
        self.assertEqual(len(source["sha256"]),64)
        for bad in ({**item,ai.d.META:{"rights":"unknown"}},{**item,"screenshot_url":"https://example.org/image.webp"},{**item,"screenshot_url":"/screenshots/sites/../sample.webp"}):
            with self.assertRaises(HTTPException):ai.packaged_image(bad,root)
        self.assertEqual(ai.normalize_domains({"domains":["visual-design"]}),["visual-design"])
        with self.assertRaises(ValueError):ai.normalize_domains({"domains":["unknown"]})
        with self.assertRaises(ValueError):ai.normalize_vision("site",{"research_layout":"Grid","research_accessibility":"Tested"})

    def test_vision_and_classification_are_metered_and_read_only(self):
        from app import knowledge_ai as ai
        owner=self.register("vision-owner");self.owners.add(owner["id"])
        self.base["sites"]["sample"]={"id":"sample","name":"Sample","summary":"Product layout"}
        root="/api/admin/knowledge-ai"
        data=ai.SuggestionRequest(kind="site",id="sample")
        with patch.object(ai,"config",return_value=(True,"test-key","test-model",2)),patch.object(ai,"vision_enabled",return_value=False):
            with self.assertRaises(HTTPException):self.call("POST",root+"/vision",data,self.authed(owner,"POST"))
        with patch.object(ai,"config",return_value=(True,"test-key","test-model",2)),patch.object(ai,"vision_enabled",return_value=True),patch.object(ai,"packaged_image",return_value=("data:image/webp;base64,AA==",{"path":"/screenshots/sites/sample.webp"})),patch.object(ai,"request_vision",return_value=({"research_layout":"Visible grid"},{"input_tokens":10,"output_tokens":5})),patch.object(ai,"request_domains",return_value=(["ui-architecture"],{})):
            result=self.call("POST",root+"/vision",data,self.authed(owner,"POST"))
            self.assertEqual(result["suggestions"],{"research_layout":"Visible grid"})
            result=self.call("POST",root+"/classify",data,self.authed(owner,"POST"))
            self.assertEqual(result["domains"],["ui-architecture"])
            self.assertEqual(self.call("GET",root+"/usage",self.authed(owner),7)["remaining"],0)
        self.assertNotIn("research_layout",self.base["sites"]["sample"])

    def test_translation_only_published_and_shape_preserving(self):
        from app import knowledge_ai as ai
        owner=self.register("translation-owner");self.owners.add(owner["id"])
        self.base["sites"]["sample"]={"id":"sample","name":"Sample","summary":"Tools for engineers","source_locale":"en"}
        root="/api/admin/knowledge-ai"
        with patch.object(ai,"config",return_value=(True,"test-key","test-model",1)),patch.object(ai,"request_translation",return_value=("工程师工具",{"input_tokens":10,"output_tokens":5})) as model:
            with self.assertRaises(HTTPException):
                self.call("POST",root+"/translate",ai.TranslationRequest(kind="site",id="sample",field="url",language="zh"),self.authed(owner,"POST"))
            result=self.call("POST",root+"/translate",ai.TranslationRequest(kind="site",id="sample",field="summary",language="zh"),self.authed(owner,"POST"))
            self.assertEqual(result["source"],"Tools for engineers")
            self.assertEqual(result["translation"],"工程师工具")
            self.assertNotIn("translations",self.base["sites"]["sample"])
            model.assert_called_once()
        with self.assertRaises(ValueError):ai.normalize_translation("tags",["one","two"],{"translation":["一"]})
        with self.assertRaises(ValueError):ai.normalize_translation("seo_title","one",{"translation":"x"*101})
        self.assertEqual(ai.normalize_translation("tags",["one","two"],{"translation":["一","二"]}),["一","二"])

    def test_similarity_candidates_are_read_only_and_excludable(self):
        from app import knowledge_entries as k
        owner=self.register("similar-owner");self.owners.add(owner["id"])
        root="/api/admin/knowledge"
        p={"title":"Responsive cards","type":"rule","domain":"ui-architecture","source_locale":"en","guidance":"Keep card content visible."}
        self.call("POST",root,k.Create(slug="responsive",payload=p),self.authed(owner,"POST"))
        result=self.call("POST",root+"/similar",k.SimilarRequest(title="Responsive cards",guidance=p["guidance"]),self.authed(owner,"POST"))
        self.assertEqual(result["items"][0]["slug"],"responsive")
        self.assertTrue(result["items"][0]["exact_title"])
        result=self.call("POST",root+"/similar",k.SimilarRequest(title="Responsive cards",exclude="responsive"),self.authed(owner,"POST"))
        self.assertEqual(result["items"],[])
        self.assertEqual(self.call("GET",root,self.authed(owner))["total"],1)

    def test_ai_budget_reservation_and_review_feedback(self):
        from app import knowledge_ai as ai
        owner=self.register("budget-owner");self.owners.add(owner["id"])
        editor=self.register("budget-editor");self.grant(editor,"editor",owner)
        root="/api/admin/knowledge-ai"
        self.base["sites"]["sample"]={"id":"sample","name":"Sample","summary":"Product overview"}
        settings={"ATLAS_AI_PROVIDER":"openai","ATLAS_AI_MODEL":"test","ATLAS_AI_PRICE_MODEL":"openai:test",
                  "ATLAS_AI_INPUT_USD_PER_MILLION":"1","ATLAS_AI_OUTPUT_USD_PER_MILLION":"2",
                  "ATLAS_AI_DAILY_BUDGET_USD":"0.010","ATLAS_AI_REQUEST_RESERVE_USD":"0.006"}
        with patch.dict(os.environ,settings),patch.object(ai,"config",return_value=(True,"test-key","test",10)),patch.object(ai,"request_domains",return_value=(["visual-design"],{"input_tokens":1000,"output_tokens":500})):
            r=self.call("POST",root+"/classify",ai.SuggestionRequest(kind="site",id="sample"),self.authed(owner,"POST"))
            g=self.call("GET",root+"/governance",self.authed(owner),7)
            self.assertEqual(g["today_estimated_micros"],2000)
            self.assertEqual(g["today_held_micros"],0)
            self.assertEqual(g["recent"][0]["prompt_version"],ai.prompt_revision("classify"))
            data=ai.FeedbackRequest(request_id=r["request_id"],rating="useful")
            with self.assertRaises(HTTPException):self.call("POST",root+"/feedback",data,self.authed(editor,"POST"))
            self.call("POST",root+"/feedback",data,self.authed(owner,"POST"))
            self.assertEqual(self.call("GET",root+"/governance",self.authed(owner),7)["recent"][0]["feedback"],"useful")
            with patch.object(ai,"request_domains",side_effect=HTTPException(502,"mock")):
                with self.assertRaises(HTTPException):self.call("POST",root+"/classify",ai.SuggestionRequest(kind="site",id="sample"),self.authed(owner,"POST"))
            g=self.call("GET",root+"/governance",self.authed(owner),7)
            self.assertEqual(g["today_held_micros"],6000)
            self.assertEqual(g["today_unknown"],1)
            with self.assertRaises(HTTPException) as capped:
                self.call("POST",root+"/classify",ai.SuggestionRequest(kind="site",id="sample"),self.authed(owner,"POST"))
            self.assertEqual(capped.exception.status_code,429)
            self.assertEqual(self.call("GET",root+"/usage",self.authed(owner),7)["today"]["requests"],2)

    def test_ai_prompt_registry_and_quality_boundaries(self):
        from app import knowledge_ai as ai
        self.assertEqual(set(ai.PROMPTS),{"suggest","research","vision","classify","translate"})
        self.assertEqual(len({p["version"] for p in ai.prompt_catalog()}),5)
        self.assertIn("Chinese",ai.prompt_text("translate","zh"))
        self.assertIsNone(ai.cost_micros({},1000000,2000000))
        self.assertEqual(ai.cost_micros({"input_tokens":1000,"output_tokens":500},1000000,2000000),2000)
        with self.assertRaises(ValueError):ai.normalize_domains({"domains":["fabricated-category"]})
        with self.assertRaises(ValueError):ai.normalize_translation("seo_title","source",{"translation":"x"*101})
        self.assertEqual(ai.normalize_vision("module",{"research_layout":"","research_visual":""}),{})
        with patch.dict(os.environ,{"ATLAS_AI_DAILY_BUDGET_USD":"1","ATLAS_AI_PRICE_MODEL":"wrong-provider:wrong-model"}):
            with self.assertRaises(HTTPException):ai.budget_config()

    def test_governance_scope_and_coverage(self):
        import copy
        from datetime import date
        from app import catalog_governance as g,knowledge_entries as k
        owner=self.register("governance-owner");self.owners.add(owner["id"])
        outsider=self.register("governance-outsider")
        self.base["sites"]["sample"]={"id":"sample","name":"Sample","url":"https://example.com","sector":"Industrial","summary":"Tools","source_locale":"en"}
        self.base["sites"]["other"]={**self.base["sites"]["sample"],"id":"other","url":"http://example.com/"}
        self.base["modules"]["hero"]={"id":"hero","site_id":"sample","title":"Hero","category":"Hero","lesson":"Example","screenshot_url":"/screenshots/modules/hero.webp"}
        self.base["modules"]["hero-copy"]={**self.base["modules"]["hero"],"id":"hero-copy"}
        original=copy.deepcopy(self.base)
        p={"title":"Rule","type":"rule","domain":"ui-architecture","source_locale":"en","references":[{"kind":"site","id":"sample"}]}
        self.call("POST","/api/admin/knowledge",k.Create(slug="rule",payload=p),self.authed(owner,"POST"))
        root="/api/admin/content/governance"
        with self.assertRaises(HTTPException):self.call("GET",root,self.authed(outsider))
        report=self.call("GET",root,self.authed(owner))
        self.assertEqual(report["duplicates"]["site_url"],[["other","sample"]])
        self.assertEqual(report["duplicates"]["module_capture_same_site"],[["hero","hero-copy"]])
        self.assertEqual(report["industries"][0]["sites_with_modules"],1)
        self.assertEqual(report["knowledge"]["statuses"],{"draft":1})
        self.assertEqual(report["knowledge"]["approved_snapshots"],0)
        self.assertEqual(report["coverage"]["site"]["research_possible"],20)
        self.assertEqual(self.base,original)
        approved={"slug":"approved","status":"draft","approved_json":k.encode({**p,"references":[{"kind":"site","id":"missing"}]})}
        result=g.report(self.base,[approved],{"sample":{},"missing":{}},date(2026,12,1))
        self.assertEqual(result["knowledge"]["approved_snapshots"],1)
        self.assertEqual(result["additional_issue_counts"]["broken_approved_reference"],1)
        self.assertEqual(result["legacy_dossiers"]["linked_published_sites"],1)


    def test_capture_governance_actual_bytes(self):
        from app import catalog_governance as g
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from io import BytesIO
        from PIL import Image
        buf=BytesIO()
        Image.new("RGB",(800,400),"white").save(buf,format="PNG")
        raw=buf.getvalue()
        mid="12345678-1234-1234-1234-123456789abc"
        with TemporaryDirectory() as directory:
            root=Path(directory)/"screenshots"
            root.mkdir()
            (root/"one.png").write_bytes(raw)
            (root/"two.png").write_bytes(raw)
            (root/"bad.png").write_bytes(b"not an image")
            catalog={"sites":{"one":{"screenshot_url":"/screenshots/one.png","gallery":[{"url":"/screenshots/two.png"},{"url":"/screenshots/bad.png"},{"url":"/screenshots/absent.png"}]},
                              "empty":{},"unsafe":{"screenshot_url":"/screenshots/../private.png"}},
                     "modules":{"uploaded":{"screenshot_url":"/api/media/"+mid}}}
            seen=[]
            def load(media_id):
                seen.append(media_id)
                return raw if media_id==mid else None
            report=g.media_report(catalog,directory,load)
            self.assertEqual(seen,[mid])
            self.assertEqual(report["total_references"],7)
            self.assertEqual(report["status_counts"],{"present":3,"invalid":1,"missing":1,"missing_reference":1,"unsupported_reference":1})
            self.assertEqual(report["low_pixels"],2)
            self.assertEqual(report["byte_identical_path_group_count"],1)
            self.assertEqual(set(report["byte_identical_path_groups"][0]),{"/screenshots/one.png","/screenshots/two.png","/api/media/"+mid})
            self.assertEqual((root/"one.png").read_bytes(),raw)
            with patch.object(g,"MEDIA_LIMIT",1):
                capped=g.media_report(catalog,directory,load)
            self.assertGreater(capped["status_counts"].get("not_inspected_limit",0),0)
            self.assertNotIn("capture_not_inspected_limit",capped["issue_counts"])


    def test_field_evidence_independent_recency(self):
        from app import catalog_governance as g, design_knowledge as d
        from datetime import date
        e={"field":"summary","type":"official-page","url":"https://example.com","observed_on":"2026-11-01"}
        old={**e,"observed_on":"2024-01-01"}
        future={**e,"observed_on":"2027-01-01"}
        broken={**e,"field":"research_layout"}
        item={"summary":"Observed",d.META:{"schema_version":d.VERSION,"evidence":[e,old,future,broken,e]}}
        result=g.evidence_report({"sites":{"test":item,"empty":{}}},date(2026,12,1))
        self.assertEqual(result["total_evidence"],5)
        self.assertEqual(result["status_counts"],{"within_365_days":1,"review_due":1,"future":1,"invalid":1,"duplicate":1})
        self.assertEqual(result["resources"]["no_evidence"],1)
        self.assertEqual(result["review_count"],4)
        self.assertEqual(result["review_items"][0]["field"],"summary")
        self.assertEqual(len(item[d.META]["evidence"]),5)

    def test_approved_pair_review_permissions_and_snapshot_fingerprint(self):
        from app import catalog_governance as g, knowledge_entries as k
        owner=self.register("pair-owner");self.owners.add(owner["id"])
        editor=self.register("pair-editor");self.grant(editor,"editor",owner)
        outsider=self.register("pair-outsider")
        root="/api/admin/knowledge";item=root+"/{slug}"
        endpoint="/api/admin/content/governance/knowledge-pair"
        p={"title":"Use visible specifications","type":"rule","domain":"ui-architecture","source_locale":"en",
           "guidance":"Display technical specifications near the product title.","applicability":"Industrial product detail pages",
           "checks":["Specifications visible"],"evidence":[{"url":"https://example.com","observed_on":"2026-11-01","claim":"Example specification display","type":"official-page"}]}
        for slug in ("pair-a","pair-b"):
            self.call("POST",root,k.Create(slug=slug,payload=p),self.authed(owner,"POST"))
            self.call("POST",item+"/submit",slug,cms_routes.Change(expected_revision=1),self.authed(owner,"POST"))
            self.call("POST",item+"/approve",slug,cms_routes.Change(expected_revision=2),self.authed(owner,"POST"))
        self.call("POST",root,k.Create(slug="pair-draft",payload=p),self.authed(owner,"POST"))
        with self.assertRaises(HTTPException):
            self.call("GET",endpoint,self.authed(outsider),"pair-a","pair-b")
        pair=self.call("GET",endpoint,self.authed(owner),"pair-a","pair-b")
        self.assertEqual(pair["kind"],"exact_guidance")
        self.assertIsNone(pair["review"])
        report=self.call("GET","/api/admin/content/governance",self.authed(owner))["knowledge_candidates"]
        self.assertEqual(report["eligible_snapshots"],2)
        self.assertEqual(report["candidate_count"],1)
        data={"left":"pair-a","right":"pair-b","fingerprint":pair["fingerprint"],"decision":"distinct","reason":"Separate usage contexts"}
        for actor,csrf in ((editor,True),(owner,False)):
            with self.assertRaises(HTTPException):
                self.call("POST",endpoint,data,self.authed(actor,"POST",csrf=csrf))
        self.call("POST",endpoint,data,self.authed(owner,"POST"))
        with self.assertRaises(HTTPException):
            self.call("POST",endpoint,data,self.authed(owner,"POST"))
        self.assertEqual(self.call("GET",endpoint,self.authed(owner),"pair-a","pair-b")["review"]["decision"],"distinct")
        self.call("PUT",item,"pair-b",k.Draft(expected_revision=3,payload={**p,"limitations":"Not for overview pages"}),self.authed(owner,"PUT"))
        self.assertEqual(self.call("GET",endpoint,self.authed(owner),"pair-a","pair-b")["fingerprint"],pair["fingerprint"])
        self.call("POST",item+"/submit","pair-b",cms_routes.Change(expected_revision=4),self.authed(owner,"POST"))
        self.call("POST",item+"/approve","pair-b",cms_routes.Change(expected_revision=5),self.authed(owner,"POST"))
        changed=self.call("GET",endpoint,self.authed(owner),"pair-a","pair-b")
        self.assertNotEqual(changed["fingerprint"],pair["fingerprint"])
        self.assertIsNone(changed["review"])
        with self.assertRaises(HTTPException) as stale:
            self.call("POST",endpoint,data,self.authed(owner,"POST"))
        self.assertEqual(stale.exception.status_code,409)

    def test_approved_retrieval_scope_and_provenance(self):
        from app import knowledge_entries as k
        owner=self.register("retrieval-owner");self.owners.add(owner["id"])
        outsider=self.register("retrieval-outsider")
        self.base["sites"]["sample"]={"id":"sample","name":"Sample Robotics","url":"https://example.com","sector":"Industrial","summary":"Factory equipment"}
        p={"title":"Technical specifications","type":"rule","domain":"ui-architecture","source_locale":"en",
           "guidance":"Show specifications beside the product title.","applicability":"Industrial product detail pages",
           "checks":["Specifications visible"],"references":[{"kind":"site","id":"sample"}],
           "evidence":[{"url":"https://example.com","observed_on":"2026-11-01","claim":"Specification panel","type":"official-page"}]}
        root="/api/admin/knowledge";item=root+"/{slug}";endpoint=root+"/retrieve"
        for slug,payload in (("technical-specs",p),("draft-only",{**p,"title":"Private draft marker"})):
            self.call("POST",root,k.Create(slug=slug,payload=payload),self.authed(owner,"POST"))
        self.call("POST",item+"/submit","technical-specs",cms_routes.Change(expected_revision=1),self.authed(owner,"POST"))
        self.call("POST",item+"/approve","technical-specs",cms_routes.Change(expected_revision=2),self.authed(owner,"POST"))
        with self.assertRaises(HTTPException):self.call("GET",endpoint,self.authed(outsider))
        result=self.call("GET",endpoint,self.authed(owner),"specifications robotics","ui-architecture","rule","en","site","sample")
        self.assertEqual(result["total"],1)
        found=result["items"][0]
        self.assertEqual(found["id"],"technical-specs")
        self.assertIn("title",found["matched_fields"])
        self.assertIn("references",found["matched_fields"])
        self.assertTrue(found["references"][0]["published"])
        self.assertEqual(found["evidence"][0]["claim"],"Specification panel")
        self.assertEqual(len(found["snapshot_sha256"]),64)
        self.assertEqual(self.call("GET",endpoint,self.authed(owner),"Private draft marker")["total"],0)
        self.assertEqual(self.call("GET",endpoint,self.authed(owner),"specifications absentword")["total"],0)
        self.assertEqual(self.call("GET",endpoint,self.authed(owner),"specifications","","","zh")["total"],0)
        self.call("PUT",item,"technical-specs",k.Draft(expected_revision=3,payload={**p,"guidance":"New unsaved public candidate"}),self.authed(owner,"PUT"))
        self.assertEqual(self.call("GET",endpoint,self.authed(owner),"unsaved")["total"],0)
        self.assertEqual(self.call("GET",endpoint,self.authed(owner),"specifications")["items"][0]["snapshot_sha256"],found["snapshot_sha256"])
        with self.assertRaises(HTTPException):self.call("GET",endpoint,self.authed(owner),"","","","","","sample")
        self.call("POST",item+"/archive","technical-specs",cms_routes.Change(expected_revision=4),self.authed(owner,"POST"))
        self.assertEqual(self.call("GET",endpoint,self.authed(owner))["total"],0)

    def test_retrieval_rank_and_bounds(self):
        from app import knowledge_entries as k
        rows=[]
        for slug,title,guidance in (("a","Other","Navigation"),("z","Navigation","Other"),("zh","设计导航","清晰的信息架构")):
            payload={"title":title,"guidance":guidance,"domain":"ui-architecture","type":"principle","source_locale":"zh" if slug=="zh" else "en"}
            rows.append({"slug":slug,"status":"approved","approved_json":k.encode(payload),"approved_at":"2026-12-01"})
        catalog={"sites":{},"modules":{},"patterns":{},"articles":{}}
        result=k.approved_retrieval(rows,catalog,q="navigation",limit=1)
        self.assertEqual(result["total"],2)
        self.assertEqual(result["items"][0]["id"],"z")
        self.assertEqual(k.approved_retrieval(rows,catalog,q="navigation",offset=1,limit=1)["items"][0]["id"],"a")
        self.assertEqual(k.approved_retrieval(rows,catalog,q="信息架构")["items"][0]["id"],"zh")
        with patch.object(k,"SEARCH_LIMIT",1):
            self.assertTrue(k.approved_retrieval(rows,catalog)["scan_truncated"])

    def test_embedding_fusion_and_stale_vector_exclusion(self):
        import json
        from app import knowledge_embeddings as emb
        a={"id":"a","snapshot_sha256":"new","score":4,"matched_fields":["title"]}
        b={"id":"b","snapshot_sha256":"b1","score":0,"matched_fields":[]}
        c={"id":"c","snapshot_sha256":"c1","score":0,"matched_fields":[]}
        v=[1.0]+[0.0]*(emb.DIMENSIONS-1)
        w=[0.0,1.0]+[0.0]*(emb.DIMENSIONS-2)
        rows=[{"slug":"a","snapshot_sha256":"old","vector_json":json.dumps(v)},
              {"slug":"b","snapshot_sha256":"b1","vector_json":json.dumps(v)},
              {"slug":"c","snapshot_sha256":"c1","vector_json":json.dumps(w)}]
        vectors=emb.current_vectors([a,b,c],rows)
        self.assertEqual(set(vectors),{"b","c"})
        result=emb.fuse([a,b,c],[a],vectors,v,3)
        self.assertEqual([x["id"] for x in result],["a","b","c"])
        self.assertIsNone(result[0]["cosine_similarity"])
        self.assertEqual(result[1]["cosine_similarity"],1.0)
        for bad in ([0.0]*emb.DIMENSIONS,[float("nan")]*emb.DIMENSIONS,[1]):
            with self.assertRaises(ValueError):emb.normalize_vector(bad)
        self.assertNotIn("private draft",emb.document_text({"title":"Approved","draft":"private draft"}))

    def test_embedding_permissions_and_no_automatic_provider_call(self):
        from app import knowledge_embeddings as emb
        owner=self.register("embedding-owner");self.owners.add(owner["id"])
        outsider=self.register("embedding-outsider")
        root="/api/admin/knowledge"
        with patch.dict(os.environ,{"ATLAS_EMBEDDING_ENABLED":"0","ATLAS_EMBEDDING_MODEL":"text-embedding-3-small"}):
            with patch.object(emb,"request_vector") as provider:
                self.assertFalse(self.call("GET",root+"/embedding-status",self.authed(owner))["ready"])
                with self.assertRaises(HTTPException):
                    self.call("GET",root+"/embedding-status",self.authed(outsider))
                with self.assertRaises(HTTPException):
                    self.call("POST",root+"/hybrid",{"q":"navigation"},self.authed(owner,"POST",csrf=False))
                with self.assertRaises(HTTPException):
                    self.call("POST",root+"/hybrid",{"q":"navigation"},self.authed(owner,"POST"))
                provider.assert_not_called()

    def test_retrieval_labeled_metrics(self):
        from app import knowledge_entries as k
        result=k.retrieval_metrics(["unrelated","a","b"],["a","b","c"],3)
        self.assertAlmostEqual(result["precision_at_k"],2/3)
        self.assertAlmostEqual(result["recall_at_k"],2/3)
        self.assertEqual(result["reciprocal_rank"],.5)
        self.assertTrue(0<result["ndcg_at_k"]<1)
        self.assertIsNone(k.retrieval_metrics(["a"],[],3))
        owner=self.register("eval-owner");self.owners.add(owner["id"])
        response=self.call("POST","/api/admin/knowledge/retrieval-evaluate",{"cases":[{"q":"navigation","expected_ids":["missing"]}],"top_k":5},self.authed(owner,"POST"))
        self.assertEqual(response["evaluated_cases"],0)
        self.assertIsNone(response["averages"])
        self.assertEqual(response["cases"][0]["unavailable_ids"],["missing"])

    def test_design_capabilities_approved_knowledge_and_published_resources(self):
        from app import design_capabilities as dc, knowledge_entries as k
        owner=self.register("design-cap-owner");self.owners.add(owner["id"])
        outsider=self.register("design-cap-outsider")
        self.base["sites"]["industrial-example"]={"id":"industrial-example","name":"Industrial Example","url":"https://example.com","sector":"Industrial","summary":"Product specifications"}
        self.base["modules"]["spec-panel"]={"id":"spec-panel","site_id":"industrial-example","title":"Product specifications","category":"Technical details","lesson":"Present product details clearly"}
        self.base["modules"]["orphan"]={"id":"orphan","site_id":"missing-site","title":"Product specifications","category":"Technical details","lesson":"Orphan module"}
        p={"title":"Product specifications","type":"rule","domain":"ui-architecture","source_locale":"en",
           "guidance":"Show specifications clearly.","applicability":"Industrial product detail pages",
           "checks":["Specifications visible"],"references":[{"kind":"site","id":"industrial-example"}],
           "evidence":[{"url":"https://example.com","observed_on":"2026-11-01","claim":"Specification panel","type":"official-page"}]}
        root="/api/admin/knowledge";item=root+"/{slug}";endpoint="/api/admin/design-capabilities/run"
        for slug,payload in (("spec-rule",p),("draft-marker",{**p,"title":"Unapproved design marker"})):
            self.call("POST",root,k.Create(slug=slug,payload=payload),self.authed(owner,"POST"))
        self.call("POST",item+"/submit","spec-rule",cms_routes.Change(expected_revision=1),self.authed(owner,"POST"))
        self.call("POST",item+"/approve","spec-rule",cms_routes.Change(expected_revision=2),self.authed(owner,"POST"))
        with self.assertRaises(HTTPException):
            self.call("POST",endpoint,{"query":"specifications"},self.authed(outsider,"POST"))
        with self.assertRaises(HTTPException):
            self.call("POST",endpoint,{"query":"specifications"},self.authed(owner,"POST",csrf=False))
        result=self.call("POST",endpoint,{"task":"references","query":"specifications","industry":"industrial"},self.authed(owner,"POST"))
        schema=self.call("GET","/api/admin/design-capabilities/schema",self.authed(owner))
        self.assertEqual(len(schema["tools"]),4)
        dispatched=self.call("POST","/api/admin/design-capabilities/tool-call",{"name":"atlas_references","arguments":{"query":"specifications","industry":"industrial"}},self.authed(owner,"POST"))
        self.assertEqual(dispatched,result)
        with self.assertRaises(HTTPException):
            self.call("POST","/api/admin/design-capabilities/tool-call",{"name":"atlas_unknown","arguments":{"query":"specifications"}},self.authed(owner,"POST"))
        self.assertEqual(result["resources"]["site"]["items"][0]["id"],"industrial-example")
        self.assertEqual([x["id"] for x in result["knowledge"]["items"]],["spec-rule"])
        self.assertEqual(result["knowledge"]["items"][0]["evidence"][0]["claim"],"Specification panel")
        modules=self.call("POST",endpoint,{"task":"modules","query":"specifications"},self.authed(owner,"POST"))
        self.assertEqual([x["id"] for x in modules["resources"]["module"]["items"]],["spec-panel"])
        checks=self.call("POST",endpoint,{"task":"ux-checklist","query":"specifications"},self.authed(owner,"POST"))
        self.assertEqual(checks["checks"][0]["status"],"not_assessed")
        self.assertEqual(checks["checks"][0]["knowledge_id"],"spec-rule")
        self.assertEqual(checks["checks"][0]["snapshot_sha256"],result["knowledge"]["items"][0]["snapshot_sha256"])
        empty=self.call("POST",endpoint,{"task":"ux-checklist","query":"unmatchedterm"},self.authed(owner,"POST"))
        self.assertIn("no_matching_approved_knowledge",empty["gaps"])
        self.assertEqual(empty["checks"],[])
        for invalid in ({"task":"unknown","query":"specifications"},{"limit":True,"query":"specifications"},{"query":"design website"},{"query":"x","locale":"fr"}):
            with self.assertRaises(HTTPException):dc.normalize_brief(invalid)
        self.call("PUT",item,"spec-rule",k.Draft(expected_revision=3,payload={**p,"guidance":"new-draft-only-marker"}),self.authed(owner,"PUT"))
        self.assertEqual(self.call("POST",endpoint,{"query":"new-draft-only-marker"},self.authed(owner,"POST"))["knowledge"]["matches"],0)
        self.call("POST",item+"/archive","spec-rule",cms_routes.Change(expected_revision=4),self.authed(owner,"POST"))
        self.assertEqual(self.call("POST",endpoint,{"query":"specifications"},self.authed(owner,"POST"))["knowledge"]["matches"],0)

    def test_editorial_backlog_preserves_existing_work_and_legacy_research(self):
        import json
        from app import catalog_governance as g
        catalog={"sites":{"a":{"name":"A","sector":"Manufacturing"},"b":{"name":"B","sector":"Manufacturing"},"c":{"name":"C","sector":"Software","research_layout":"Documented"}} ,
                 "modules":{"m":{"site_id":"c","category":"Navigation"}},
                 "patterns":{"valid":{"modules":["m"]},"missing":{"modules":["unknown"]}},"articles":{}}
        pending=[{"kind":"module","slug":"draft-b","status":"draft","draft_json":json.dumps({"site_id":"b"})},
                 {"kind":"module","slug":"archived-a","status":"archived","draft_json":json.dumps({"site_id":"a"})}]
        result=g.editorial_backlog(catalog,pending,{"a":{"style":"Legacy observation"}})
        self.assertEqual(result["site_without_modules"],2)
        self.assertEqual(result["site_without_modules_pending"],1)
        self.assertEqual([x["id"] for x in result["site_queue"]],["a","b"])
        self.assertEqual(result["site_queue"][1]["pending"][0]["id"],"draft-b")
        self.assertEqual(result["pattern_without_valid_module"],1)
        self.assertEqual(result["pattern_queue"][0]["id"],"missing")
        self.assertEqual(result["modules_without_pattern"],0)
        self.assertEqual([x["id"] for x in result["research_queue"]],["b"])
        self.assertEqual(result["industries"][1]["module_categories"],{"Navigation":1})
        self.assertEqual(g.editorial_backlog({"sites":{}},[],{})["site_without_modules"],0)

    def test_intake_check_includes_published_and_pending_without_merging(self):
        owner=self.register("intake-owner");self.owners.add(owner["id"])
        outsider=self.register("intake-outsider")
        self.base["sites"]["existing"]={"id":"existing","name":"Example","url":"https://example.org/","sector":"Industrial","summary":"Published"}
        self.call("POST","/api/admin/content",cms_routes.Create(kind="site",slug="pending-site",payload={**self.draft("pending-site","Pending"),"name":"Other","url":"https://www.example.org/products"}),self.authed(owner,"POST"))
        path="/api/admin/content/intake-check"
        result=self.call("GET",path,self.authed(owner),"site","Example","http://example.org")
        self.assertEqual(result["total"],2)
        self.assertEqual(result["items"][0]["id"],"existing")
        self.assertIn("same_url",result["items"][0]["reasons"])
        self.assertEqual(result["items"][1]["status"],"draft")
        self.assertIn("same_host",result["items"][1]["reasons"])
        self.assertEqual(self.call("GET",path,self.authed(owner),"site","Different","https://different.example")["total"],0)
        with self.assertRaises(HTTPException):
            self.call("GET",path,self.authed(outsider),"site","Example","https://example.org")
        self.base["modules"]["module-a"]={"id":"module-a","title":"Navigation","site_id":"existing","category":"Navigation"}
        self.base["modules"]["module-b"]={"id":"module-b","title":"Navigation","site_id":"another","category":"Navigation"}
        found=self.call("GET",path,self.authed(owner),"module","Navigation","","existing","Navigation")
        self.assertEqual([x["id"] for x in found["items"]],["module-a"])

    def test_media_intake_optional_exact_byte_reuse(self):
        import base64
        from io import BytesIO
        from PIL import Image
        owner=self.register("media-reuse-owner");self.owners.add(owner["id"])
        output=BytesIO();Image.new("RGB",(12,12),(10,20,30)).save(output,format="PNG")
        data=base64.b64encode(output.getvalue()).decode()
        endpoint="/api/admin/media"
        first=self.call("POST",endpoint,cms_routes.MediaUpload(name="first.png",mime="image/png",content=data),self.authed(owner,"POST"))
        reused=self.call("POST",endpoint,cms_routes.MediaUpload(name="second.png",mime="image/png",content=data,reuse_identical=True),self.authed(owner,"POST"))
        self.assertTrue(reused["reused"])
        self.assertEqual(reused["id"],first["id"])
        self.assertEqual(reused["name"],"first.png")
        separate=self.call("POST",endpoint,cms_routes.MediaUpload(name="third.png",mime="image/png",content=data),self.authed(owner,"POST"))
        self.assertNotEqual(separate["id"],first["id"])

    def test_module_category_dictionary_uses_observed_counts_without_mutation(self):
        from app import design_knowledge as d
        source={"a":{"category":"Hero"},"b":{"category":"Hero"},"c":{"category":" hero "},
                "d":{"category":"ＨＥＲＯ"},"e":{"category":"Product Details"},"f":{"category":"Product Detail"},
                "g":{"category":None}}
        result=d.module_category_dictionary(source)
        self.assertEqual(result["total_categorized"],6)
        self.assertEqual(result["variant_groups"],1)
        hero=next(x for x in result["groups"] if x["preferred"]=="Hero")
        self.assertEqual(hero["count"],4)
        self.assertEqual(len(hero["variants"]),3)
        self.assertEqual(source["c"]["category"]," hero ")
        self.assertEqual(len(result["groups"]),3)
        self.assertEqual(d.module_category_dictionary({})["groups"],[])

if __name__=="__main__":
    unittest.main()
