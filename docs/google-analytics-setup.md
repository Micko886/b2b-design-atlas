# Google Analytics / GTM deployment

## One container, one destination

Both supplied IDs (GTM-PCVQT67C and GTM-WQL55Z4H) are container IDs. Select one published web container in Tag Manager and connect the correct GA4 web data stream to it. The GA4 Measurement ID begins with G-. Do not load the second container or a separate gtag.js snippet.

## Production environment

Set these values in the existing Alibaba Cloud service/container environment, not in the image or Render preview:
```dotenv
ATLAS_ENV=production
ATLAS_PUBLIC_ORIGIN=https://YOUR-PRODUCTION-DOMAIN
ATLAS_GTM_ENABLED=false
ATLAS_GTM_ID=
```
Use the actual canonical HTTPS origin, with no path. Once the correct container and published GA4 settings have been confirmed, set ATLAS_GTM_ID and change ATLAS_GTM_ENABLED to true, then recreate the container with its existing deployment procedure. Staging is always excluded. Changing a host env file alone does not update a running Docker container. Do not change database, mail or other existing settings. Rollback: disable ATLAS_GTM_ENABLED and recreate the container.

## Tag Manager and GA4 settings (manual, required)

1. In GA4 Admin > Data streams > Web, copy the Measurement ID (G-...). Confirm the site's URL.
2. In the selected GTM container create Data Layer Variables (Version 2): atlas_page_location, atlas_page_title, atlas_page_referrer, atlas_language.
3. Create a Google tag with the GA4 Measurement ID; set configuration parameter send_page_view to false. Map page_location, page_title and page_referrer to the corresponding data layer variables, so initialization uses sanitized values. Use Initialization - All Pages; require analytics_storage consent. No advertising tags.
4. In GA4 Web stream Enhanced measurement, turn off automatic history-based page views and disable other enhanced measurement events for this initial integration (particularly site search, forms, and outbound clicks). Do not create a history-change trigger.
5. Create a GA4 Event tag named page_view. Map event parameters page_location, page_title, page_referrer and optionally atlas_language to the corresponding variables. Trigger: Custom Event exactly atlas_page_view. Require analytics_storage consent. No separate automatic page-view tags.
6. Preview with Tag Assistant, verify GA4 DebugView, then publish the container. Confirm one event per initial view, public SPA navigation and back/forward, and no event for filter or hash changes. Confirm English, Chinese and standalone directory/topic/methodology pages. Decline consent and check there are no requests to Google; grant then revoke and verify the document reloads without loading GTM. Check private account, board, login, CMS, reset routes, staging, DNT and GPC. Check query strings and private identifiers never enter event payloads. Test real network payloads, not just dataLayer. Do not enable production if any check fails.

The application sends only public path (no query/hash), title, sanitized referrer and locale for manual pageviews. No raw search terms, notes, identity or account events are intentionally sent. Attribution from URL query parameters is not included in these manual events; existing first-party UTM statistics remain independent. GTM is arbitrary third-party code: container configuration and real network validation are necessary to prevent other collection. Consent is opt-in before any GTM requests; no noscript iframe is installed, deliberately, to avoid bypassing consent. Analytics consent is granted only after opt-in and advertising consent remains denied. The basic consent UI is not a complete legal compliance assessment; review privacy notice and consent requirements before enabling. First-party aggregated statistics remain unchanged.

## G05: optional public engagement events

Configure individual GA4 Event tags with Custom Event triggers matching the dataLayer names below. Map the listed parameters via version-2 Data Layer Variables. Require analytics_storage consent on each tag. Map page_location, page_title, page_referrer and atlas_language as in the page view tag. Do not forward arbitrary dataLayer variables or enable automatic search/form tracking.

| GTM custom event | GA4 event name | Additional parameter |
| --- | --- | --- |
| atlas_search_use | search_use | none (no search terms) |
| atlas_filter_apply | filter_apply | filter_name <- atlas_filter_name (category only) |
| atlas_content_preview | content_preview | none |
| atlas_outbound_click | outbound_click | none (no destination URL) |
| atlas_content_scroll | content_scroll | scroll_depth <- atlas_scroll_depth |
| atlas_collection_add | add_to_collection | resource_type <- atlas_resource_type |
| atlas_collection_remove | remove_from_collection | resource_type <- atlas_resource_type |
| atlas_board_add | add_to_board | resource_type <- atlas_resource_type |
| atlas_board_remove | remove_from_board | resource_type <- atlas_resource_type |
| atlas_language_switch | language_switch | target_language <- atlas_target_language |

Collection/board events fire only after a successful API operation and only from an eligible public page; they do not represent every account collection operation. Login, registration, password reset, research-note and private-board export events are deliberately excluded from Google tracking. Keep those metrics first-party and aggregate if implemented separately. Search event is debounced and deduplicated with existing first-party search logic. For reports, register appropriate event-scoped custom dimensions or metrics in GA4; mark only approved business outcomes as key events. Verify real network payloads in Tag Assistant before publishing. Unknown event names, filter keys, resource types and scroll depths must not be forwarded. No actual Google tags have been published by this code change.

## Search Console

Existing ATLAS_GOOGLE_SITE_VERIFICATION and ATLAS_BING_SITE_VERIFICATION configuration is unchanged. Prefer DNS domain verification in Search Console; submit /sitemap.xml and /sitemap-zh.xml after verifying the canonical production domain. No GA4 API or GSC API credentials belong in the public repo.
