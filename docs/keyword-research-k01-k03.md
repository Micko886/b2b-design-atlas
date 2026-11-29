# K01–K03 · B2B Design Atlas keyword research

## Reproduce the matrix

Run `node scripts/build-keyword-matrix-k02.mjs` to generate `reports/keyword-candidates-k02.csv`. Run the same command with `--check` to detect stale output. No dependencies, production credentials, database writes or automatic page creation.

The seed contains EN and ZH query candidates, not proven demand. US is the first English research market; ZH_UNSPECIFIED deliberately leaves Chinese search-engine geography unresolved. Research mainland China/Baidu and Google Chinese markets independently. Treat broad head terms as long-term research, not verified high-KD queries.

## Data intake (K03)

Keep provider observations in a separate file or database; never overwrite the generated candidate CSV with measured metrics. Suggested key: normalized keyword + language + country/region + search engine + provider + observation date. Keep raw export, source identifier, measurement date and period. Record monthly volume, KD (with provider scale), CPC (with currency), paid competition, 12-month trend and SERP sample separately. Missing is null, not zero; don't merge markets or provider scores. Google Ads competition is not organic KD. A zero reported by a provider is not proof of zero demand.

Start with the core and secondary P0/P1 rows and representative stretch/module candidates. Expand the remaining long tails only after relevance and actual demand checks. Review unnatural combinations, synonyms, service-only intent, duplicate SERPs, and ambiguous words before a keyword can become approved. Priorities are editorial hypotheses; do not infer traffic from candidate count.

## Mapping and editorial policy

Each language has one proposed primary keyword per existing core route; all mappings remain candidates. Existing route does not mean current live SEO or that its content fully meets the query. Unmapped terms are research opportunities, not permission to create URLs. Cluster by search intent and SERP overlap, resolve cannibalization, confirm enough genuine cases/analysis and locale availability, and use CMS draft/review/publish for content metadata changes. Keep CMS Chinese; default public locale EN and ZH mirror. Never auto-publish titles, generate thin pages or use hidden keyword stuffing.

After K03, prepare the approved per-language URL map (primary, secondary, long-tail, evidence and review status) before changing title, description, H1, supporting copy, image alt, structured data or internal links. High-difficulty terms remain in the strategy; actual KD is provider-dependent and is not a ranking guarantee.
