# V136 — UI/UX 设计知识基础设施
## Scope
No new table, public navigation, automatic enrichment or Skills/MCP. Existing four kinds, CMS roles, draft/review/publish and URLs remain authoritative. New optional design_knowledge_meta v1 uses stable domain IDs, declared research level, evidence links to existing fields and rights declarations. Unknown remains unknown. No private notes, credentials or license documents in public-safe metadata. Research level is independent from publication state; declaration is not verification.
## Mapping
| Owner | Existing fields reused | Future gaps |
|---|---|---|
| Website | name/url/sector/summary/focus/model/takeaway/visual_style/design_strengths/captures | audience and research observations |
| Section | site_id/category/title/lesson/summary/capture | layout/component/state/responsive observations |
| Pattern | family/question/principle/compare/when/modules | explicit exceptions and checks |
| Insight | sections/takeaways/tags/references | knowledge links |
| Legacy research.json | site ID, audience/style/fonts/colors/breakdown/structure/fit/sources/captures/patterns/checked | reviewed mapping, no automatic duplication |
## Taxonomy and identity
Existing categories/tags and public filters are preserved. Six knowledge domains are a new cross-kind classification, with EN/ZH labels and aliases; deeper terms require review. Existing IDs and typed relations are preserved: module.site_id, pattern.modules, article.cover_site/references. No new IDs for dossiers. Later Design Knowledge is one type, not a table for every domain.
## Evidence and quality
Evidence associates an existing field with source URL, observation date and type. Rights declarations are not legal proof. Published catalog audit reports field presence (not truth), category counts, duplicate URL/spelling candidates, invalid metadata and broken relations. No fabricated coverage denominator, auto-merge or forced backfill. Legacy dossiers need separate migration review.
## Runtime and verification
Authenticated GET /api/admin/content/knowledge-schema and /api/admin/content/knowledge-audit. Audit reads published merged catalog only; no writes or private content. Optional metadata validated by existing cleaned() before save. Docker build runs regression tests. Existing frontend and database remain unchanged.
## Next
Review actual audit findings; V137 progressive editing and existing dossier mapping; V138 one knowledge entity; V139+ governance and internal retrieval. Do not activate MCP/Skills before evidence, rights, retrieval and data quality gates are met.
