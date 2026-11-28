# B2B Atlas · Visual Research Library

A curated library of real B2B websites, page sections, and design patterns. Explore actual screenshots, research design decisions, study source-checked project profiles, and save reference briefs.

## Frontend: clean rebuild

The application now uses **one HTML shell, one CSS design system, and one JavaScript entrypoint**, all under `frontend/`. Historic V24–V36 layered frontend scripts were removed and are not loaded.

- `frontend/index.html` — semantic document, header, overlay and SPA entry.
- `frontend/app.css` — unified responsive design language, white background and electric blue accents.
- `frontend/app.js` — homepage, site and section galleries, pattern studies, research profiles, saved references and project board.
- `frontend/research.json` — five reviewed research profiles (including Vast and Fictiv).
- `frontend/patterns.json` — 22 curated design patterns.

The Docker build preserves the existing Python API and source-attributed screenshots. It replaces the old frontend directly instead of adding another CSS or JS override. Screenshot color palettes are generated from existing image files.

## UX / Design

Home: a compact branded hero and real website preview stack, with search and featured cases.

Websites and Sections: full-width native-ratio masonry gallery, filter bar, compact metadata and three-color swatches. No duplicate navigation sidebar.

Detail: actual source screenshots with a thumbnail gallery, project attributes, color/typography evidence, design breakdowns and linked sections and patterns.

Patterns: independent educational examples tied to actual section captures. Saved items and the research board are account-scoped and stored through authenticated APIs. Browser legacy records are imported only with confirmation.

## Release checks

Review desktop (1440px), tablet (768px) and mobile (390px) for layout overflow, real image loading, category and style filters, search, screenshot switching, source links, patterns, saved items, board notes, export and keyboard access.

See `frontend/README.md` for the design contract.

## V94 · Production migration checklist (not a migration)

The current Render preview and its free service plan remain unchanged. Use a separate target server and PostgreSQL instance; do not point the preview at a production database for testing.

1. Pin the exact Git commit, build the existing Dockerfile and require all regression gates to pass. Keep the source archive and screenshots as part of the immutable image.
2. Inventory the source PostgreSQL schema, database version, storage, and media storage. CMS drafts, published overrides, archive tombstones, users, account collections, media, and analytics must all be included; do not restore just the public JSON catalog.
3. Set the backup database URL, age public recipient and persistent directory outside the container. Run `scripts/backup-postgres.sh`; store the encrypted archive and SHA256 manifest securely. Never commit a connection string or age private identity. Rehearse `scripts/verify-postgres-backup.sh` against a NEW empty disposable database using its explicit guard; compare table counts and sampled media hashes without exposing private records.
4. Configure the target with `ATLAS_USERS_DATABASE_URL`, `ATLAS_ADMIN_USER_IDS`, `ATLAS_PUBLIC_ORIGIN` and required secrets via the deployment platform. Keep ephemeral auth disabled. Set optional SMTP and search-engine verification values only when obtained. Retain the required persistent storage, HTTPS, health check `/api/health`, and a restricted database network.
5. With an approved maintenance window, stop source writes before final backup, restore on the target, validate login, permission boundaries, CMS publish/restore, screenshots, saved items and research notes. Verify the deployed SHA, canonical URLs, robots, sitemap, feed, llms.txt and the public catalog. The existing read-only preview smoke script is deliberately pinned to the preview hostname; adapt its allowlist explicitly for the approved target before use.
6. Switch DNS only after the target passes. Keep the original service and encrypted backup intact during the rollback window. If validation fails before cutover, leave DNS unchanged. After cutover, reconcile any target-side writes before rolling back; never blindly overwrite the source database.
7. Confirm final domain and TLS, then perform Google/Bing verification and sitemap submission. This is external work, not guaranteed indexing.

No production migration, paid upgrade, DNS change, backup execution or restore is implied by this checklist.

## Editorial intake: native capture, not publication

`reports/editorial-intake-v95.json` contains eight candidates and their reviewed page targets.
On a network-enabled capture workstation with Chromium, a matching chromedriver, Selenium and Pillow installed, run:

```sh
ATLAS_CHROMEDRIVER=/path/to/chromedriver \
python scripts/capture_intake.py sendcutsend --page 1 --output /tmp/atlas-review
```

The command captures a native 1600 × 1000 viewport, encodes WebP without resizing, and records the final URL, timestamp, actual viewport, dimensions and SHA-256. Captures go outside the repository and remain `visual_review_required`. Review page identity, consent overlays, meaningful content, crop bounds, alt text, and editorial notes before inclusion. Never publish blocked, blank or synthetic screenshots. No automated publication, production browser dependency or Playwright test is introduced.

### Optional GitHub Actions capture

Open [Editorial screenshot capture](https://github.com/Micko886/b2b-design-atlas/actions/workflows/editorial-capture.yml), select **Run workflow**, choose one candidate and its page index, and retrieve the resulting review artifact after a successful run. The workflow is manual-only, uses read-only repository access, times out after five minutes, and retains artifacts for seven days. It does not write to main, deploy the website or publish any screenshots. Check your Actions allowance before running; no paid service upgrade is required by the workflow itself.
