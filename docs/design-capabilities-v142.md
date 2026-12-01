# V142 — Internal design capability validation

The internal capability service is a read-only deterministic layer on top of the published catalog and approved knowledge snapshots. It does not generate UI, assemble layouts, perform a live UX audit, or call an external model. It adds no database table.

## Operations
- atlas_references: published websites and patterns; matching approved knowledge.
- atlas_modules: published modules with a current published parent site, plus patterns; separate candidate references, not a verified page composition.
- atlas_guidelines: approved design guidance, applicability, limitations, implementation and evidence.
- atlas_ux_checklist: checks copied from matched approved knowledge, with ID and snapshot SHA-256. All checks initially not_assessed. No implied test result.

Inputs are explicit structured fields (query, industry, page_type, goal, domain, locale, limit). English stop words and normalized lexical terms are extracted; a Chinese phrase remains contiguous. Query terms match independently; partial matches are labeled via matched fields, not a guarantee of satisfying the entire brief. Domain and locale constrain knowledge only, not catalog references. An empty result is reported as a coverage gap, not filled with invented resources. Scope is capped at 2000 per resource type and 1000 approved knowledge snapshots, with scan flags. Ranking is weighted lexical matching, not confidence or design quality. No outbound API calls, draft reads or public writes.

## Internal interfaces
GET /api/admin/design-capabilities/schema lists task options and transport-neutral tool descriptors. POST /api/admin/design-capabilities/run accepts a task and structured brief; POST /api/admin/design-capabilities/tool-call accepts {name, arguments} and dispatches to the same service. Existing authenticated view permission is required for all endpoints; POST additionally validates origin and CSRF. These are internal HTTP contracts, not an MCP JSON-RPC implementation or public service. Tool descriptor input schemas describe allowed fields; server validation additionally requires a usable query term or valid domain.

CMS > Design Knowledge > Design Capability Lab exposes all four tasks. Review the actual reference, approved snapshot and source evidence before drawing conclusions.

## Verification and next steps
Regression fixtures cover permissions/CSRF, draft and archived exclusion, missing parent sites, evidence preservation, empty results, tool registry and dispatch parity. Docker includes the module and existing unittest suite. Runtime tests and deployed browser verification still required. Next: representative real queries and labeled references, coverage-based readiness criteria, optional AI brief interpretation with budget safeguards, deliberate page composition and UX evidence workflow, Skills packaging and MCP protocol transport/authentication. Do not expose internal data through external tools before the operator chooses disclosure policy and permissions.
