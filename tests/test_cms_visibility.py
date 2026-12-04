"""V50 public-catalog visibility regression tests (run during Docker build)."""
import json
import unittest
from app.cms_routes import published_overrides, public_catalog_response


def entry(status, published_json=None, kind="article", slug="original-article"):
    return {"status": status, "published_json": published_json, "kind": kind, "slug": slug}


class ContentVisibilityTests(unittest.TestCase):
    def test_archived_original_does_not_reappear_while_drafting(self):
        key = ("article", "original-article")
        self.assertEqual(published_overrides([entry("archived")], {key}), {key: None})
        self.assertEqual(published_overrides([entry("draft")], {key}), {key: None})
        self.assertEqual(published_overrides([entry("review")], {key}), {key: None})

    def test_republishing_archived_record_replaces_tombstone(self):
        key = ("article", "original-article")
        snapshot = {"id": "original-article", "title": "Restored publicly"}
        self.assertEqual(
            published_overrides([entry("published", json.dumps(snapshot))], {key}),
            {key: snapshot},
        )

    def test_public_catalog_conditional_response_tracks_published_representation(self):
        payload={"articles":[{"id":"public","title":"Published"}]}
        first=public_catalog_response(payload)
        self.assertEqual(first.status_code,200)
        tag=first.headers["etag"]
        self.assertEqual(first.headers["cache-control"],"no-cache")
        self.assertEqual(json.loads(first.body),payload)
        self.assertNotIn("set-cookie",first.headers)
        self.assertRegex(tag,r'^W/"[a-f0-9]{64}"
        self.assertEqual(updated.status_code,200)
        self.assertNotEqual(updated.headers["etag"],tag)

    def test_draft_never_leaks_new_resource(self):
        self.assertEqual(published_overrides([entry("draft", slug="new")], set()), {})

    def test_published_snapshot_stays_visible_during_subsequent_edit(self):
        key = ("article", "original-article")
        snapshot = {"id": "original-article", "title": "Previously published"}
        self.assertEqual(
            published_overrides([entry("draft", json.dumps(snapshot))], set()),
            {key: snapshot},
        )


if __name__ == "__main__":
    unittest.main()
)
        for supplied in (tag, tag.removeprefix("W/"), "*", '"other", '+tag):
            with self.subTest(supplied=supplied):
                same=public_catalog_response(payload,supplied)
                self.assertEqual(same.status_code,304)
                self.assertEqual(same.body,b"")
                self.assertEqual(same.headers["etag"],tag)
        stale=public_catalog_response(payload,'W/"stale"')
        self.assertEqual(stale.status_code,200)
        self.assertEqual(json.loads(stale.body),payload)
        self.assertEqual(stale.headers["etag"],tag)
        updated=public_catalog_response({"articles":[]},tag)
        self.assertEqual(updated.status_code,200)
        self.assertNotEqual(updated.headers["etag"],tag)

    def test_draft_never_leaks_new_resource(self):
        self.assertEqual(published_overrides([entry("draft", slug="new")], set()), {})

    def test_published_snapshot_stays_visible_during_subsequent_edit(self):
        key = ("article", "original-article")
        snapshot = {"id": "original-article", "title": "Previously published"}
        self.assertEqual(
            published_overrides([entry("draft", json.dumps(snapshot))], set()),
            {key: snapshot},
        )


if __name__ == "__main__":
    unittest.main()
