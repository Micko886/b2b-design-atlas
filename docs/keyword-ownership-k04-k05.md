# K04–K05 · Editorial keyword ownership draft

The K02 candidate inventory and K03 evidence remain unchanged. K05 adds editorially proposed intent clusters and one primary research term per language/route; these are not approved search targets or live metadata.

## Route families

| Existing source route | Proposed EN primary | Proposed ZH primary | Editorial intent |
| --- | --- | --- | --- |
| `/` | B2B website design inspiration | B2B网站设计灵感 | discovery |
| `/websites` | B2B website design examples | B2B网站设计案例 | examples |
| `/sections` | website section design inspiration | 网页模块设计灵感 | module-browse |
| `/patterns` | B2B UX design patterns | B2B UX设计模式 | pattern-browse |
| `/insights` | B2B website design research | B2B网站设计研究 | research-browse |
| `/topics/manufacturing` | manufacturing website design examples | 制造业网站设计案例 | industry-examples |
| `/topics/robotics` | robotics website design examples | 机器人网站设计案例 | industry-examples |
| `/topics/automation` | industrial automation website design | 工业自动化网站设计 | industry-research |

The other proposed targets cover 16 existing articles and 22 existing patterns, each in EN and ZH. The source slugs are checked; the language variants and published CMS overrides require live verification. No missing route is automatically created.

## Ownership gates

- Homepage versus Websites: K03 nonranked public samples share one URL. This is not a measured same-market SERP overlap score. Hold separate primary title changes until the discovery page and the browsable examples gallery demonstrate distinct search intent. If intent overlaps substantially, assign one canonical keyword owner and use the other page as a navigational support page, without automatically changing canonicals.
- Topic versus flagship study: the topic should own industry example/discovery queries; the article should answer its specific research question.
- Sections versus article: examples belong to the gallery; design explanation belongs to the related research article.
- Patterns versus guides: reusable pattern reference versus explanatory editorial guide. Do not duplicate primary terms across routes.
- Keep broad/high-difficulty candidate themes as research priorities; do not label a term high KD before provider verification. No target route for broad terms until content and intent are reviewed.

## Reproduce and review

`node scripts/build-keyword-page-map-k05.mjs --check`

The output is deterministic from the K02 CSV, K03 review, source articles/patterns and K05 seed. It classifies all 2,023 K02 rows and records additional editorial terms separately. No metric is inferred from mapping. A previous K02 route hint is not sufficient to activate a target.

Before K06, verify keyword metrics and same-market intent for the selected core terms, check published overrides and both locale URLs, confirm unique ownership and approve copy individually. Do not write production TDK or create an indexable page based solely on this draft. The CMS remains Chinese.
