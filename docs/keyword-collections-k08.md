# K08 curated keyword landing pages

Three source-backed collections reuse the existing public directory routes; they do not add a generic keyword page generator.

| English URL | Chinese URL | Proposed primary intent | Selected resources |
|---|---|---|---:|
| /directory/industry/industrial | /zh/directory/industry/industrial | Industrial website design inspiration | 16 |
| /directory/industry/energy | /zh/directory/industry/energy | Energy website design examples | 7 |
| /directory/module/hero | /zh/directory/module/hero | B2B hero section examples | 12 |

Membership is an explicit editorial selection, checked at request time against the published catalog, complete language pairs, distinct source sites, and packaged screenshot dimensions. At least four distinct sources are required; otherwise the route returns 404 and is excluded from the sitemaps. CMS media overrides without verifiable packaged dimensions are excluded from these collections. Counts are selection ceilings, not measured live availability.

The pages provide real screenshots, distinct editorial introductions, related research, an ItemList and reciprocal language metadata. The directory links to eligible collections. They do not reuse the three existing manufacturing, robotics and industrial automation topic routes, and no service claims or performance metrics are invented.

The hero gallery is the proposed owner of hero examples; the homepage research article owns value proposition and design guidance. Industrial inspiration should remain distinct from the manufacturing and automation research topics. K05 is a research draft, not a live-ranking report; review the mappings before further expansion. Search volume and KD are still pending.

Regression coverage is added to tests/test_directory_v64.py, including source withdrawal and both language URLs. Run the existing Docker test suite before declaring these pages live.
