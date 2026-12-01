# V141 — Internal approved knowledge retrieval

## Scope
GET /api/admin/knowledge/retrieve is authenticated and requires the existing view capability. It is not a public endpoint or MCP server. It uses approved_json only; a newer draft does not affect the approved result. Archived entries are excluded.

Query parameters: q (0–160 characters), domain, kind (knowledge type), locale (en/zh), reference_kind, reference_id (requires reference_kind), offset, limit (1–20). Blank query supports filtered browsing. Every normalized query term must match a supported field. Chinese contiguous phrases use substring matching; English words use lexical boundaries. Weighted matching and stable ID tie-break are deterministic. At most 1000 approved snapshots are scanned in slug order. Responses expose the scan limit condition and invalid snapshot count; total is the number of matches in that scan, not a global estimate.

## Result contract
Items include stable knowledge ID, title, type, domain, source locale, approved guidance, applicability, limitations, implementation, checks, matched fields, lexical score, approved_at and SHA-256 of the canonical approved JSON. Evidence includes source URL, observed date, type and claim when format-valid. References are resolved against current published resources; missing references remain visible and are excluded from reference-filter matches. Evidence and reference resolution are not proof of factual correctness. Do not treat rank as confidence. No provider calls, no new storage, no vector DB, no automatic modifications.

## Workbench
Open CMS > Design Knowledge > Approved Knowledge Retrieval. Separate from draft management. Results can expand approved content and provenance; management links explicitly may show newer drafts. Existing related resource can be used as a filter.

## Verification and next stages
Regression fixtures cover permissions, draft/archived exclusion, immutable approved hash, query/filter behavior, ranking, Chinese phrase matching and scan bounds. The existing Docker test gate executes the suite. Full runtime verification still required. V141.5–6 (embedding adapter and hybrid retrieval), a real labeled quality evaluation set, and external Skills/MCP service authentication remain pending; choose an embedding provider only when resource scale and quality evaluation justify it. The pure retrieval function and response contract are the starting point.
