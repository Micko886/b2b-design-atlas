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


## V141.5–6, 8 — Optional embeddings and explicit quality evaluation

The OpenAI adapter uses the official embeddings endpoint with text-embedding-3-small or text-embedding-3-large, 256 dimensions, no redirect, normalized vectors and a 7000-byte text input cap. It stores one vector per knowledge ID/model/text schema in atlas_knowledge_embeddings, bound to the exact approved snapshot hash. Stale/archived vectors are not retrieved. No independent vector DB or automatic indexing. Only approved title/guidance/applicability/limitations/implementation/checks are sent when an editor explicitly indexes an item; the query is sent only for an explicitly confirmed hybrid search. Never include private content in these fields or query. External provider processing must be approved by the operator.

Configuration (off by default): ATLAS_AI_ENABLED, ATLAS_EMBEDDING_ENABLED, ATLAS_EMBEDDING_MODEL, ATLAS_AI_OPENAI_KEY (or existing OpenAI fallback key), ATLAS_EMBEDDING_PRICE_MODEL=openai:<model>, ATLAS_EMBEDDING_INPUT_USD_PER_MILLION, ATLAS_EMBEDDING_REQUEST_RESERVE_USD, ATLAS_AI_DAILY_BUDGET_USD. Uses shared daily request count and estimated budget, independent embedding rate with zero output-token rate. Reservation must cover at least 8192 input tokens at configured rate. No guessed pricing, no new provider calls unless explicitly enabled. Budget estimate is not a guarantee of provider billing. GET embedding-status is read-only with respect to knowledge and never calls provider; POST embedding-index and hybrid require edit permission and CSRF. Hybrid combines lexical and cosine ranks via reciprocal rank fusion (k=60); without valid vectors uses lexical fallback without a model call. No relevance threshold calibration yet; top-ranked semantic candidates are not proof of relevance. Exact scan is bounded to 1000 approved snapshots, 10 returned hybrid candidates. No paid automatic pagination. Model availability and real API response still require operator-configured verification.

POST /api/admin/knowledge/retrieval-evaluate supports 1–10 human-labeled queries, each with 1–40 expected approved IDs; top_k 1–20. Reports precision@k, recall@k, reciprocal rank and binary nDCG. Missing labels are explicitly excluded from aggregate. UI supports one query at a time. No provider requests and no persisted labels. This evaluates lexical baseline only; a real representative corpus and semantic/hybrid benchmark remain pending. Regression fixtures are synthetic, not measured live quality.

API reference: https://developers.openai.com/api/reference/resources/embeddings/methods/create

Remaining: actual runtime tests, operator-selected provider/rates, live index coverage and quality labels, calibrated hybrid ranking, external Skills/MCP service authentication and exposure decision.
