# B2BVisly release process

## Environments

- develop: Render preview, independent staging database, synthetic test accounts.
- main: production image published to GHCR after regression and smoke tests; Alibaba Cloud pulls the published image.

## One-time configuration

1. In the existing Render service settings set Branch to develop, Auto-Deploy to On Commit.
2. Set ATLAS_ENV=staging and ATLAS_PUBLIC_ORIGIN=https://b2b-design-atlas-preview.onrender.com on Render only.
3. Confirm Render uses its own database and media storage. Do not copy production credentials or production personal data to staging. Do not connect staging to the Alibaba database. The existing Render database must be reviewed for retained personal data and expiry before reuse.
4. In GitHub protect main, require a pull request and the Develop regression / regression check, disallow force pushes and deletion. Check the rule applies to maintainers as appropriate. Do not require an unavailable status check before the workflow has run.
5. The staging render.yaml declares develop and the preview origin, with no production custom domain. Review the Blueprint plan before applying or enabling auto-sync. Do not attach the production domain to Render.

## Each release

1. Make changes in develop, run regression checks, verify Render deploys the intended commit.
2. Review the actual UI and feature behavior on staging; for schema changes review migration and rollback compatibility and pause production automatic updates until approved.
3. Open a pull request develop -> main only after acceptance; merge only after required checks and release approval.
4. Verify the production publishing workflow succeeds and the production server has pulled the intended image. Check homepage, auth availability, and the affected functionality.
5. If verification fails, stop further automatic updates and use the previous application container as appropriate; database migrations may need a separate recovery plan.

The staging response header X-Robots-Tag: noindex, nofollow allows crawlers to see the noindex directive. It is not access control and does not guarantee immediate removal of already indexed URLs. Do not expose real customer data in a public staging environment.

No workflow on develop publishes a production image.

## Live staging acceptance

After Render switches to develop and deploys the exact candidate SHA, run from the matching Git checkout:

```sh
EXPECTED_SHA="$(git rev-parse HEAD)" EXPECT_STAGING=1 python scripts/verify-preview-smoke.py
```

This read-only check verifies the candidate identity, public catalog, protected routes, staging noindex, and the existing asset/ETag contracts. Do not treat a stale preview build as an acceptance of a newer candidate. Do not waive ETag failures; inspect the status, response length, and validator diagnostics first. The Preview Deployment Verification workflow now targets develop and checks the exact live SHA with EXPECT_STAGING=1. The workflow remains ineffective until the existing Render service actually switches to develop. A main pull request must be reviewed against the exact tested develop head; the live check is not automatically a required branch rule.
