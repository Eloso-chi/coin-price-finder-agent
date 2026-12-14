# Terapeak Data Structure Analysis (April 12, 2026)

## Context
User asked for a deep analysis of how Terapeak data is structured after 2002 Libertad page 2 scrape returned 0 new rows despite Terapeak showing 102 different sellers.

## Key Findings

### 1. Page 2 Scraper Navigation: CONFIRMED WORKING
- Debug screenshots (`cache/terapeak_downloads/_debug_p2_page1_*.png` and `_debug_p2_page2_*.png`) show distinct listings on each page.
- **Default sort is Best Match (not chronological)** -- dates jump around within a page.
- Page 1 and Page 2 each contain 50 results ranked by keyword relevance.
- The 0-new-rows result was because the original page 2 enrichment run (#76-78) had already captured this data.
- **FIX APPLIED**: Both scripts now click "Date last sold" column header (descending) before scraping so pages are chronological (newest first).

### 2. CSV Structure: Multi-Quantity Listings Create Sub-Rows
- A single eBay listing that sold N times appears as:
  - 1 row WITH an Item ID (primary listing)
  - (N-1) sub-rows with BLANK Item IDs but different dates/prices
- Example: "2002 1 OZ SILVER .999 MEXICO LIBERTAD" sold 7 times = 1 ID row + 6 blank-ID sub-rows
- This is how Terapeak structures repeat/multi-quantity sales in the DOM table

### 3. 2002 Libertad CSV Breakdown (54 rows)

| Metric | Value |
|---|---|
| Total CSV rows | 54 |
| Unique listings (with Item ID) | 28 |
| Sub-rows (blank ID, repeat sales) | 26 |
| Unique titles | 26 |
| Date range | Oct 19, 2025 -- Apr 10, 2026 |

Content types in the CSV:
- Raw 1oz Libertads: ~17
- Non-1oz variants: 5 (1/2 oz x3, 1/4 oz NGC MS68, 1/10 oz)
- Graded coins: 6 (PCGS MS67, MS68, MS69; NGC PF69 UCAM)
- Wrong year: 1 ("2022 Mexico 1 oz .999 Silver Libertad")
- Multi-coin lot: 1 ("2002 and 2005 Mexico 1oz Silver Libertads")

### 4. Server Comp Funnel (post cache-fix, commit 92c80eb)

| Window | In Window | After Filters | Key Removals |
|---|---|---|---|
| 365 days | 54 | 34 comps | 4 weight, 2 year, 1 outlier |
| 90 days (UI default) | 26 | 13 comps | 3 weight, 1 year, 3 outlier |

FMV at 365d: $109.23, confidence 88%, bullion-spot-premium method

### 5. "102 Sellers" vs 34 Comps -- Why the Gap
- Terapeak Research tab "102 sellers" = all sellers across ALL time for the search term
- **Terapeak provides up to 3 years of historical sales data**
- Includes all denominations (1/20, 1/10, 1/4, 1/2, 1 oz)
- Includes all conditions (raw + graded)
- Sold Items pages use Best Match ordering by default (not chronological)
- We capture pages 1-5 for non-gold bullion (max 250 listings) and pages 1-2 for gold bullion and non-bullion (max 100); with date sorting, these are the most recent
- After filtering (correct year, 1oz, raw, time window), usable pool shrinks
- **Only paid transactions appear** -- cancelled/refunded sales are excluded
- **Sold Price = actual price paid** (includes accepted Best Offers and discounts)

### 6. Root Cause of Original 12-13 Comp Issue
The low comp count was caused by **stale eBay disk cache** (`cache/ebay_cache.json`), NOT a scraper failure.
- Cache survived server restarts with 1-hour TTL persistence
- Fixed by calling `ebayService.clearCache()` in `importComps()` when new data is added
- Dedup keys also tightened: `title|price|soldDate` (Node) and `title|id|date|price` (Python)
- All fixes committed in `92c80eb`

### 7. Dedup Key Reference
- **Node `importComps()`**: normalized `title|priceInCents|soldDate` (was `title|price`)
- **Python `append_to_csv()`**: `title|itemId|soldDate|soldPrice` (was `id|date|price`)
- Old keys were too aggressive -- collapsed different listings with same price or blank IDs
- Node fallback keys preserve distinct no-ID sales at nearby prices, such as `$100.10` and `$100.40`.

### 8. Targeted Folder Import
- `autoImportFolder(folder, { includeFiles })` accepts an array of exact child filenames.
- Entries are matched against files returned by the target directory, so unknown and traversal-like names are ignored.
- Omitting `includeFiles` preserves the full-folder startup import.
- Seeded integrity tests use this option for their sampled and pinned cohort, with a strict-majority resolution assertion to prevent reduced setup from becoming soft-skipped coverage.

### 9. Canonical Product Identity
- Imported comps persist an internal `_productIdentity` resolved by the versioned canonical parser.
- Stored identity includes series, year, mint, metal, nominal weight, grade, finish, designation, pool, pool constraint, weight evidence, and parser version.
- Import validation carries the resolved identity through weight-only reroutes instead of reparsing the title before persistence.
- Ambiguous identities and non-weight identity mismatches are excluded. Pure weight mismatches may be rerouted to the matching dataset.
- Canonical key sorting can separate fractional weight tokens (for example, `oz silver tenth`). Dataset-key parsing reconstructs the unambiguous `tenth oz` phrase before identity comparison; comp-title parsing still requires adjacent weight language.
- Generic Terapeak datasets may retain raw, graded, proof, and reverse-proof source records. This does not merge valuation pools: FMV selection still enforces the requested pool strictly.
- Public responses remove `_productIdentity`; admin responses may retain it for diagnostics and reproducibility.
- `scripts/reclassify-comps.js` dry-runs by default and requires `--apply` to replace the store. Apply mode writes versioned manifest and rollback artifacts before an atomic store replacement.
- Live writers and migration share an ownership-aware lock. Successful apply leaves a restart-required marker; startup loads migrated state before clearing it. Dead writer locks are recovered by PID, while active migration locks are retained.
- Canonical collisions group every alias before mutation, stable-sort source entries, preserve known and unknown dataset/aggregation fields, and deterministically resolve duplicate comp payloads independent of alias insertion order.

### 10. Explicit Weight Quarantine (#316H)
- `src/utils/explicitWeight.js` and `scripts/_explicit_weight.py` classify explicit ounce weights in dataset/search terms with parity tests for numeric, fractional/mixed, word-form, and `ozt` notation.
- Import and no-data metadata writes reject invalid or contradictory explicit weights before persistence. The API responds with HTTP 400 and `code: "CONTRADICTORY_WEIGHT"`; the `error` text says "contradictory" only for two or more weights and reports an invalid explicit weight otherwise (the wording differs slightly between the route pre-check and the service) (#327H).
- Import-time reclassification derives a target dataset key for each comp whose weight differs from the dataset's. If the analyzer rejects that derived key (for example a weight above the cap), the comp is counted in `weightUnplaceable` and not stored, instead of aborting the whole upload. `pcgsService.parseDescription` ignores a leading-dot decimal that is not a known fractional ounce (`.999 oz` purity, `.3617 oz` silver content) so those never become target keys.
- The four #335H pilot keys require positive, matching silver or clad evidence in the sold title before import. Unknown, contradictory, or wrong composition is counted in `identityExcluded`; this is not a retroactive cleanup.
- The four mint-specific #335H 1942/1950 Jefferson keys require matching mint evidence and reject explicitly identified proofs and silver war nickels. The 1942 keys also require copper-nickel or Type 1 title evidence. Rejected rows count in `identityExcluded`.
- Freshness reports expose quarantined legacy entries and omit refresh/deep-pagination actions. Page-one and page-two scripts independently recheck local/server/backlog candidates.
- `scripts/audit-contradictory-weights.js` is inventory-only and writes separate report/rollback-source artifacts. It does not infer a replacement target, inspect collisions, or mutate the source store or sidecar.
