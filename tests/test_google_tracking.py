"""Production configuration and public/private markup regression gates."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from app import seo_routes

TEMPLATE='<html><head><title>Atlas</title></head><body></body></html>'
CONFIG={"ATLAS_ENV":"production","ATLAS_GTM_ENABLED":"true",
        "ATLAS_GTM_ID":"GTM-EXAMPLE1","ATLAS_PUBLIC_ORIGIN":"https://example.org"}

class GoogleTrackingTests(unittest.TestCase):
    def markup(self, public=True, **overrides):
        with patch.dict(os.environ,dict(CONFIG,**overrides),clear=True):
            return seo_routes.google_tracking_markup(TEMPLATE,public)

    def test_public_production_has_one_local_bootstrap(self):
        body=self.markup()
        self.assertEqual(body.count('/assets/google-analytics.js'),1)
        self.assertIn('data-gtm-id="GTM-EXAMPLE1"',body)
        self.assertIn('data-origin="https://example.org"',body)
        self.assertNotIn('googletagmanager.com',body)

    def test_private_document_has_only_navigation_boundary_marker(self):
        body=self.markup(False)
        self.assertIn('atlas-google-tracking',body)
        self.assertNotIn('google-analytics.js',body)
        self.assertNotIn('GTM-',body)

    def test_disabled_staging_and_invalid_values_fail_closed(self):
        for values in ({"ATLAS_GTM_ENABLED":"false"},{"ATLAS_ENV":"staging"},
                       {"ATLAS_ENV":""},{"RENDER_SERVICE_NAME":"b2b-design-atlas-preview"},
                       {"ATLAS_GTM_ID":"G-EXAMPLE1"},{"ATLAS_GTM_ID":"GTM-X,GTM-Y"},
                       {"ATLAS_GTM_ID":'GTM-XXX"><script>'},
                       {"ATLAS_PUBLIC_ORIGIN":"https://example.org/private"},
                       {"ATLAS_PUBLIC_ORIGIN":""}):
            with self.subTest(values=values):
                self.assertEqual(self.markup(**values),TEMPLATE)

    def test_assets_shipped_and_hook_present(self):
        js=(seo_routes.STATIC/"assets/google-analytics.js").read_text(encoding="utf-8")
        app=(seo_routes.STATIC/"assets/app.js").read_text(encoding="utf-8")
        self.assertIn("atlas_page_view",js)
        self.assertIn("globalPrivacyControl",js)
        self.assertIn("window.atlasGoogleAnalytics?.page()",app)
        for event in ("atlas_search_use","atlas_filter_apply","atlas_content_preview",
                      "atlas_outbound_click","atlas_content_scroll","atlas_collection_add",
                      "atlas_collection_remove","atlas_board_add","atlas_board_remove",
                      "atlas_language_switch"):
            self.assertIn(event,js)
        self.assertIn("Object.prototype.hasOwnProperty.call(events,name)",js)
        self.assertIn("persistPendingFavorite(next)",app)
        self.assertIn("takePendingFavorite()",app)
        self.assertIn("saved.destination!==authDestination()",app)
        self.assertNotIn("event('search_use',cleaned)",app)
        self.assertNotIn("event('outbound_click',dest",app)

if __name__=="__main__":
    unittest.main()
