# V125–V132 Release and migration checklist

Status: preparatory, not a completed release. The GitHub main branch is not evidence that Render deployed it. No production database, DNS, plan or account changes are authorized by this checklist.

## Stage 1 — deployment

- Record the exact main SHA, Render deploy ID and build outcome; do not mark a release live until /api/atlas-build matches the tested SHA.
- Investigate missing automatic deploy events in Render and the GitHub integration. Do not bypass a failed build or disable existing regression gates.
- Run the Docker build and all included unit tests. Run `EXPECTED_SHA=<40-character-sha> python scripts/verify-preview-smoke.py` against the preview after deployment.
- Verify Fictiv source hash, crop dimensions and responsive manifest; keep Molex/Festo capture gaps visible until reviewed real captures exist.

## Stage 2 — bilingual and search acceptance

- English at root, Chinese at /zh; check home, listings, detail pages, articles, directory, topics and methodology.
- Verify self-canonical, reciprocal hreflang for complete translations, language-specific sitemaps/RSS/llms files, status codes and structured data.
- Keep incomplete translations non-indexable where applicable. Never infer search-engine indexing from the existence of a sitemap.
- Account and private workspace pages remain noindex; CMS remains Chinese.

## Stage 3 — UI, CMS, account and safety

- Check mobile, tablet and desktop at light/dark settings; ensure keyboard navigation, meaningful image alt, independent image fallback, no horizontal overflow.
- Use separate disposable test accounts for registration, sign-in, password recovery, saved items, boards, comparison and cross-account isolation.
- Verify anonymous/low-permission admin denial, CSRF, draft versus public visibility, media validation, review/publish/archive and revision restore.
- Check operational analytics against actual events; exclude personal details and avoid synthetic production events.
- No Playwright suite expansion. Read-only HTTP smoke and existing unit tests first; manual visual checks still required.
- Do not fabricate new captures or remove source provenance; keep content gaps separate from defects.

## Stage 4 — migration and official domain (not executed)

Prerequisites: approved target host, production hostname, PostgreSQL version and destination database, TLS/DNS access, maintenance and rollback plan, secure configuration transfer channel. Keep secrets out of Git, logs and screenshots.

1. Pin the last accepted SHA; build the same Docker image on target infrastructure. Set the canonical public origin through ATLAS_PUBLIC_ORIGIN and review environment settings (database, email delivery, admin allowlist, cookie and origin controls).
2. Use scripts/backup-postgres.sh with a secured off-host backup destination and age recipient. Preserve encrypted archive and SHA256 manifest; do not commit either.
3. Verify using scripts/verify-postgres-backup.sh; rehearse restoration in a new empty disposable database only, with the existing restore guard. Compare table counts and application-level checks. No destructive production restoration as part of rehearsal.
4. Plan final write freeze, fresh backup, controlled restore to the approved production destination and validation before DNS cutover. Avoid concurrent writes to both databases.
5. Verify TLS, health, authentication, media, public/private routes and canonical/alternate URLs on the final hostname. Existing preview smoke deliberately permits only the preview host; adapt its allowlist explicitly for the approved production hostname before running it there.
6. Switch DNS only after approval; retain the previous deployment and database for rollback. Verify redirects, robots, sitemap, RSS, llms, Search Console/Bing ownership and submit sitemaps after the official hostname is established.
7. Record backup restoration evidence, release SHA, deploy ID, domain, acceptance evidence and rollback owner. Mark each stage complete only after its checks actually pass.

## Outstanding evidence

- Latest Render deployment SHA and full Docker tests.
- Real image captures for Molex and Festo.
- Authenticated user/CMS integration and manual mobile visual review.
- Destination host/domain approval, verified backup restoration, production cutover and webmaster ownership.

No paid plan upgrade, database migration, domain change or scheduled backup was performed by creating this document.
