# V143 — Resource and editorial operations first

Product scope: B2BVisly remains a website design reference and professional research library. Skills, MCP protocol transport, public knowledge API and AI design generation are deferred. Existing internal search/experimental capability contracts remain available to authorized CMS users; no expansion of those interfaces. Embeddings remain optional and disabled unless explicitly configured.

## Current editorial queue
The existing Data Quality workbench now opens with content-building priorities, derived from merged published resources and pending module drafts. No new table or status system.
- Sites without a published module: show existing draft/review modules separately, so editors continue existing work rather than automatically creating duplicates.
- Industry and observed module-category distribution: actual counts, no invented quotas or completeness targets.
- Patterns without an existing module reference: link to pattern editor.
- Sites with neither recorded research fields nor a legacy research dossier: link directly to professional research.
- Modules not referenced by any pattern: an editorial opportunity only, not a requirement.

Each queue displays at most 100 rows; totals cover the catalog. Module intake opens the existing create form with a published parent site preselected; no automatic draft creation, publication or deletion. Existing editing and review permissions apply.

## Acceptance and next work
Run the existing Docker regression suite and inspect current deployed authenticated CMS before claiming operational completion. Read the live editorial counts, then prioritize specific missing modules/cases and enrich actual screenshots and research. Keep the daily editing interface simple; advanced diagnostics remain secondary. Do not create fictional resources, evidence, review decisions or content merely to improve counts.
