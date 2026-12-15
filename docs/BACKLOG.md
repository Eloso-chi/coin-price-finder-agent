# Backlog

Open work items, ordered by priority within each category.
Items marked DONE are kept for historical reference.

---

## Scraping & Data Pipeline

### #335H. Seed pre-1965 Jefferson nickels and individual proof coins; align H seeding with current main [P2 -- DATA-COVERAGE / SCRAPER] -- PARTIAL 2026-12-13

**Origin:** Production report 2026-12-12: pricing "1950-P Washington Quarter Proof" returned an asking-prices-only FMV (32 active eBay listings, almost all slabbed NGC/PCGS proofs, 0 sold comps, confidence 46). Checked against production with `GET /api/terapeak/lookup?q=...`: the query resolved to the `1950-D Washington quarter` dataset (9 comps), and `1955 Franklin Half Dollar Proof` resolved to `1955-D Franklin half dollar` (2 comps); `1960 Lincoln Cent Proof` and `1950 Jefferson Nickel` found no dataset.

**Problem:**
1. **Individual proof coins were never targeted.** #334H seeds proof sets (`proof-sets-1950-64`, `proof-sets-1936-42`) but no individual proof coin. These new terms target ungraded proofs, but initial fetch uses the seed term as written, without the slab exclusions applied to existing CSV terms. Verify that imported rows are individual ungraded proofs before treating them as such.
2. **Jefferson nickels were excluded as "modern clad".** The #334H scope list and `usTypeSeed.test.js` banned Jefferson, Roosevelt and Kennedy terms. The silver war nickel datasets do not cover the 1942 copper-nickel business strikes from Philadelphia and Denver.
3. **H has two archived WSL checkouts, not a confirmed stale active operator.** On H, `~/.env.surface` sets `TERAPEAK_US_SEED_PHASE=3`. Both legacy WSL checkouts are marked `ARCHIVED-DO-NOT-USE.txt` and retained in place for their local data. Their metadata is historical, not production evidence. The VS Code task launches from the open workspace; verify that workspace against GitHub's current `main` before running collection.

**Implementation:** `data/research/us-type-seed.json` gains 135 classic terms in three groups:
- `jefferson-nickel-1938-64` (rank 4, shared with the wheat cent gaps): 26 terms for 1938-42 and 1946-64, including separate 1942 copper-nickel Philadelphia and Denver business strikes. Phase-0 probes are 1939, 1950 Philadelphia, and 1950 Denver; the rest are phase 1. The 1942 and 1950 mint-specific keys require positive listing mint evidence; the 1942 keys also require copper-nickel or Type 1 evidence. Other year-only nickel seeds are discovery targets, not mint-specific pricing pools.
- `proof-singles-1950-64` (rank 9): Lincoln cent, Jefferson nickel, Roosevelt dime and Washington quarter proofs 1950-64, Franklin half proofs 1950-63 and the 1964 Kennedy half proof (75 terms); probes `1950 Washington Quarter Proof`, `1955 Franklin Half Dollar Proof`, `1960 Lincoln Cent Proof` and `1957 Roosevelt Dime Proof`, the rest phase 2.
- `proof-singles-1936-42` (rank 17): Lincoln cent, Mercury dime, Washington quarter and Walking Liberty half proofs 1936-42, Jefferson nickel proofs 1938-41, and Buffalo nickel proofs 1936-37 (34 terms); probes `1936 Walking Liberty Half Dollar Proof` and `1939 Washington Quarter Proof`, the rest phase 3. The [1942 Type 1 copper-nickel and Type 2 silver proofs](https://www.pcgs.com/coinfacts/coin/1942-5c-nickel/4179) are deferred rather than pooled.
Ranks are shared with groups of similar expected volume; phase-0 results guide expansion. The tests pin the 1942 and 1950 Jefferson scope, the 1964 Kennedy proof, and the 1950-64 Roosevelt proofs. Sacagawea, Presidential, Susan B. Anthony, Lincoln Memorial and Union Shield terms remain excluded.

**Modern proof pilot:** Added four phase-0 terms (690 total, 35 groups, 69 probes): 2024-S Celia Cruz quarters and Kennedy half dollars, each with a separate clad and silver search term. The U.S. Mint documents the [standard proof set](https://www.usmint.gov/news/press-releases/2024-united-states-mint-proof-set-available-march-14) and [silver proof set](https://www.usmint.gov/news/press-releases/2024-united-states-mint-silver-proof-set-available-june-27). The importer requires matching composition evidence in the listing title; the search term alone does not count. These are individual ungraded-proof targets, not full sets or graded variants. Before expanding, verify the design, strike, grade status, and composition of the sold rows and confirm pricing uses those same rows. No comparable-sale yield has been measured.

**Not done:**
- Expand modern individual proof coverage beyond the pilot to all verified issues, including Roosevelt dimes, Jefferson nickels and Lincoln cents. Keep full sets and circulation strikes out of these proof terms; distinguish silver and clad where both were issued.
- Once the import guards are deployed, set `TERAPEAK_US_SEED_PHASE=0` on H before the first run from current, non-archived `main`. Phase 3 is cumulative and is not a probe-only run.
- Dedicated graded proof terms (for example `1950 Washington Quarter PR65`) are not seeded.
- `lookupComps` returned a different series or mint for several queries in production: `1938 Jefferson Nickel` -> `1938-D Buffalo Nickel`, `1950 Washington Quarter Proof` -> `1950-D Washington quarter`, `1955 Franklin Half Dollar Proof` -> `1955-D Franklin half dollar`. A local check confirmed the pricing filter rejects an explicitly named Buffalo nickel for a Jefferson query and an explicitly Denver-marked quarter for a Philadelphia query. The public lookup itself is unchanged, and this check does not establish what happens when the listing omits the mint.

**Acceptance criteria:**
- After H runs phase 0, verify a successful fresh metadata sync and run `node scripts/us-type-seed-status.js --phase 0`. Record usable sold comps per target; the report counts stored rows, not verified comparables. Treat at least 10 matching sales as a passing probe. Review thin, unverified, or mixed results before enabling the next phase rather than promoting the whole group on one passing probe.
- Verify the resolved dataset for both the seeded `1950 Washington Quarter Proof` lookup and the `1950-P Washington Quarter Proof` pricing request. Confirm the rows actually used are individual Philadelphia proof sales, not asking prices or wrong-mint sales.
- Tests check seed-internal normalized uniqueness and the contradictory-weight guard. Before rollout, compare normalized new seed keys against the current synced metadata and CSV inventory without modifying them; investigate any exact overlaps before enabling collection.

**Files:** `data/research/us-type-seed.json`; `__tests__/usTypeSeed.test.js`; `docs/runbooks/local-scraper-wsl2.md`; `docs/BACKLOG.md`.

**Related:** #334H, #316H.

---

### #334H. Collect history for untracked US coin types and Mint sets, ranked by likely eBay volume [P3 -- DATA-COVERAGE / SCRAPER] -- PARTIAL 2026-11-05

**Origin:** Coverage review on 2026-11-05 (H machine) of the 5,383 dataset keys in `data/terapeak-meta.json` against the US type list and the Mint annual-set record. The tracked universe is mostly world bullion (Libertad, Maple Leaf, Lunar, Panda, Philharmonic) plus a deep core of Morgan, Barber, Walking Liberty, Mercury and Seated types.

**Problem:** Many official US types have no dataset, and several tracked types have large year gaps. Dataset keys are word-order-independent token bags (for example `1948 d dollar franklin half`), so any coverage check must match by token, not by phrase. Modern clad and circulation types (Lincoln Memorial and Shield, Jefferson, Kennedy clad, Roosevelt clad, Washington clad, State, ATB and Women quarters, SBA, Sacagawea, Presidential) are out of scope: mostly face value. (Update 2026-12-13, #335H: pre-1965 Jefferson nickels and individual 1936-42 and 1950-64 proof coins were added to the seed.)

**Verified coverage (nothing to collect, do not redo):**
- **Mint sets:** 74 `YYYY american mint set` keys cover 1947-2025 except 1965-67 (three `mint set sms special` keys cover the Special Mint Sets) and 1982-83 (no Mint Sets were issued; Souvenir Sets instead, see below). Uncirculated variants exist for 1990, 2018 and 2021. Median 94 comps, all 74 viable (10 or more comps).
- **Clad proof sets:** 58 `YYYY american proof set` keys cover 1968-2025 with no gap. Median 68 comps, all viable.
- **Silver proof sets:** 34 `YYYY american proof set silver` keys cover 1992-2025 with no gap. Median 82 comps, all viable.
- **Complete by year:** Morgan (1878-1904, 1921), Peace, Roosevelt silver dime (1946-64), Barber dime, quarter and half, Mercury dime, Washington silver quarter (1932-64), Franklin half, Standing Liberty quarter, Capped Bust half, Shield and Liberty V nickels, Buffalo nickel, Indian Head cent, Eisenhower dollar. Not gaps: Buffalo 1922, 1932, 1933 and Eisenhower 1975 (no strikes or Bicentennial dual date).

**Likelihood ranking.** Volume is estimated from analogous tracked groups in our own data (median comps per dataset: Barber 116, Capped Bust half 117, Morgan 110, Indian Head cent 93, Mercury dime 92, Seated half 60, Seated dime 54, Walking Liberty 38, Peace 38) and from general collector demand. These are estimates; Phase 0 replaces them with measured comp counts.

| Rank | Group | Datasets (approx.) | Likelihood and rationale |
|---|---|---|---|
| 1 | Pre-1968 proof sets 1950-64 | 15 | High. Same buyer pool as the clad proof sets we track (median 68 comps). |
| 2 | 1976 Bicentennial 3-piece silver sets (proof and uncirculated) | 2 | High. Constant listing volume; the dated 40% silver pieces are collector staples. |
| 3 | Large cents: Coronet 1816-39, Braided Hair 1839-57 | about 40 | High. Raw and graded volume is deep; Indian Head cent analog is 93 median comps. |
| 4 | Lincoln Wheat cent year gaps (35 of 50 years missing, incl. 1916-21, 1923, 1925) | about 35 | High. We already track 15 years at 95 median comps. |
| 5 | Silver Eagle sets (proof, uncirculated, anniversary sets) | 10-15 | High. Silver Eagles are one of our largest tracked US lines (168 keys). |
| 6 | Prestige proof sets (issued 1983, 1984, 1986-97; verify against the Mint catalog) | about 14 | Medium to high. Common sets with a commemorative dollar; priced like proof sets. |
| 7 | Classic silver commemoratives 1892-1954, most common designs first (Columbian half, Isabella quarter, Lafayette dollar, Oregon Trail, Stone Mountain, Boone, Texas, Hawaii, Maine, Pilgrim) | 15 first, up to about 144 | Medium to high in aggregate; each design is moderate. |
| 8 | Flying Eagle cent 1856-58 | 3 | Medium to high. Few dates but heavy demand. |
| 9 | Two-cent 1864-73 and three-cent nickel 1865-89 and silver 1851-73 | about 55 | Medium. Popular type-set coins; thinner than cents. |
| 10 | Modern silver commemoratives 1982-2023 (silver dollars and halves) | about 100 | Medium. Many designs, moderate per design. |
| 11 | Souvenir Sets 1982-83 | 2 | Medium. Few sets, mid-range volume. |
| 12 | Seated Liberty year gaps: half (40 years), dollar (22), quarter, dime | about 100 | Medium. Tracked half, dollar and dime median 54-61 comps, but the quarter is thin (median 2), so probe each denomination. |
| 13 | America the Beautiful 5 oz silver (2010-21) | about 56 | Medium. Bullion-like, moderate volume. |
| 14 | Seated Liberty half dime 1837-73 | about 35 | Medium to low. |
| 15 | Capped Bust dime (1809-37) and quarter (1815-38) | about 50 | Medium to low. |
| 16 | Walking Liberty missing years (1923, 1927-29) | 4 | Medium. Small fill on a type we already track. |
| 17 | Proof sets 1936-42 | 7 | Low to medium. High price per set means few sales. |
| 18 | Half cents (four designs) | about 30 | Low. Thin; expect many confirmed-thin datasets. |
| 19 | Flowing Hair and Draped Bust half dime, dime, quarter, half dollar and dollar | about 60 | Low. High prices, few sales per month. |
| 20 | Twenty-cent piece 1875-78 | 4 | Low. Four dates. |
| 21 | Gold types (maintainer guidance: gold is lower priority): $20 Saint-Gaudens and Liberty, $10 and $5 Indian and Liberty, $2.50 Indian, gold dollar, $3 | about 200 | Medium to high for $20, $10 and $5, but deferred until gold is unblocked. |
| 22 | Modern dollars (SBA, Sacagawea, Presidential, Innovation): proof, set and error variants only | -- | Deferred; face-value circulation. |

**Optional variety splits inside sets we already cover** (only if collectors price them separately; verify against the Mint catalog and sold titles before adding): 1960 small and large date proof sets, and the no-S proof varieties (1968, 1970, 1971, 1975, 1983, 1990). Tracked proof set keys do not distinguish them today.

**H rollout superseded by #335H:** The phase-0 next step in the historical implementation note below is not authorization to run now. Wait for the import guards to deploy, then start phase 0 from current, non-archived `main` and follow the #335H verification checklist.

**Implementation (2026-11-05):** the seeding mechanism and the full seed list are built; the probe results and the measured ranking are still to come. `data/research/us-type-seed.json` holds 551 terms in 31 groups (ranks 1 to 29; rank 9 covers two-cent, three-cent nickel and three-cent silver; ranks 22 to 29 are the #333H bar terms). Phase 0 is 56 probe terms (one or more per group, none for gold or rank 21, so 30 groups), phase 1 has 201 terms (ranks 1, 3 to 8 and 22 to 29; rank 2 is probe-only), so running through phase 1 covers ranks 1 to 8 and 22 to 29, phase 2 has 273 (ranks 9 to 16) and phase 3 has 21 (ranks 17 to 21). Seeding is off by default: each operator machine opts in with `TERAPEAK_US_SEED_PHASE` (0 to 3; `--us-seed-phase N` overrides on the report generator), so two machines never probe the same terms at once. `scripts/generate-freshness-report.js` adds the terms whose phase is at most the selected phase in memory as missing, untested datasets, so they queue as P2 `initial-fetch` ahead of the P3 fallback tiers. The exporter guarantees seed items at most `TERAPEAK_US_SEED_MAX_PER_PASS` (default 5) of the non-P0.1 slots each pass, so a large phase cannot crowd out P0 refreshes; slots P0 to P2 cannot fill go to more seed items before any fallback tier. Nothing is written to `terapeak-meta.json`. A term already tracked with comps is skipped; a term whose meta entry has no comps yet (after a first no-data report) is retried under its seed text; a term with a CSV but no app entry is named in a warning because its upload probably failed. An empty meta file gets no seeds, so a failed sync still gives an invalid report. A term that returns no data is searched twice before it goes dormant, and dormancy expires after 60 days. `node scripts/us-type-seed-status.js` reports pending, no-data, thin, viable and csv-only counts and median comps per group. Seed terms use the same key conventions as existing datasets and none trips the contradictory-weight guard (tested). Prestige set years, commemorative designs and anniversary-set names were written from the Mint catalog as recalled and are checked by the probes. Next: set `TERAPEAK_US_SEED_PHASE=0` on H, run phase 0, review the status report, then raise the phase one step at a time.

**Proposed approach:**
1. **Phase 0, seed list and probe.** Build a seed list of search terms for ranks 1-21 using the existing key conventions (token-bag normalization, #266H) and the explicit-weight guard (#316H). Probe one page-1 scrape per design group to measure real comp counts. A group is viable at 10 or more comps, thin at 1 to 9. Record the results next to this entry. Drop groups that probe thin or empty instead of scheduling them.
2. **Phase 1.** Seed ranks 1-8 as datasets with no data, so the freshness report classifies them as missing and untested and queues them as P2 initial-fetch. Confirm this mechanism on one dataset first (a key with no CSV becomes `initial-fetch`; see `scripts/generate-freshness-report.js`).
3. **Phase 2.** Ranks 9-16 only for groups whose probe showed 10 or more comps.
4. **Phase 3.** Ranks 17-22 only on request. Gold follows the maintainer's gold guidance.
5. Track fresh versus thin counts per phase and update this entry with the measured ranking.

**Acceptance criteria:**
- The seed list and the probe results are recorded, with one measured comp count per design group.
- Phase 1 datasets appear in the freshness report as `initial-fetch` and end up either fresh or marked confirmed-thin or dormant by the existing rules, with no manual edits to `terapeak-meta.json`.
- No seeded key trips the contradictory-weight guard or collides with an existing key after normalization.
- This entry is updated with the measured ranking and the viable-group count per phase.

**Files:** `data/research/us-type-seed.json`; `src/utils/usTypeSeed.js`; `scripts/generate-freshness-report.js`; `scripts/us-type-seed-status.js`; `__tests__/usTypeSeed.test.js`; `__tests__/freshnessReportUsSeed.test.js`; `README.md`, `scripts/README.md`, `docs/ARCHITECTURE.md`, `docs/data-dictionary.md`, `docs/runbooks/local-scraper-wsl2.md`, `docs/memory/terapeak-runbook.md`, `docs/BACKLOG.md`.

**Tier:** M for the seeding mechanism (report generator, new utility and script, new env var); later phase changes are configuration only.

**Out of scope:** the modern clad and circulation types named above; foreign and world bullion; pricing logic changes (#333H covers bars); changing the fallback tiers.

**Related:** #330H (fallback tiers and the P3 yield gate; seeded datasets enter the same queue), #316H (weight-token guard), #266H (key normalization), #333H (bar pricing).

---

### #331H. Add a graceful stop (stop-request file and signal handling) to the Terapeak operators [P2 -- OPERATIONS / RELIABILITY] -- PROPOSED 2026-11-03

**Origin:** Stopping H operator run `20261101T172803Z-344805` after pass 86 on 2026-11-03.

**Problem:** There is no supported way to stop an operator. In `scripts/terapeak-operator.sh` and `scripts/run-surface-freshness-loop.sh` there is no stop file or other control file, no handler for SIGTERM or SIGINT, and the only exit hook is `trap cleanup EXIT`. The only stop guidance in `docs/runbooks/local-scraper-wsl2.md` is `pkill` on the wrapper, loop, exporter and browser, written for killing a loop before a focused pass. The 2026-11-03 stop was safe only because a one-off watcher timed it to a pass boundary (pass recorded in `passes.jsonl`, no loop child running, then SIGTERM during the Elevated wait). Afterward the startup state still read "Pass 86 completed" (status ok), so nothing recorded that the run had been stopped; the locks were free because `flock` releases them when the process dies. A stop landing mid-coin could leave a partial export, a pending async upload, or a CSV that was merged but not uploaded.

**Proposed approach:**
1. A stop-request file, for example `cache/terapeak-operator.stop`. The operator checks it at the top of each pass and while it waits between passes (the Elevated wait already runs through `_terapeak_risk.py wait-elevated-pause`). The exporter checks it between coins, finishes the current coin and its upload, and exits with a dedicated exit code that the operator treats as a stop, not a failure.
2. `scripts/terapeak-operator-stop.sh [--after-pass | --after-coin] [--timeout SEC]` writes the file, waits for the operator to exit, then verifies that no operator, loop, exporter or browser process is left and both locks are free, and prints the last pass and the risk state.
3. SIGTERM and SIGINT handlers in the operator and the loop set the same flag and forward to the exporter; a second signal exits immediately.
4. A stop is not a risk signal. The risk state is unchanged (Elevated stays Elevated). `cache/terapeak-startup-state.json` gets a distinct `stopped` stage so a stop is distinguishable from a failure and from "Pass N completed", and a partial pass writes telemetry with a `stopped` outcome so `passes.jsonl` and `scripts/operator-status.py` stay consistent.
5. Startup detects a stale stop file from an earlier run and clears it or refuses with a clear message, so the next start does not stop immediately.
6. Replace the `pkill` guidance for normal stops with the new procedure and keep `pkill` as the documented emergency path.

**Acceptance criteria:**
- Tests run the real operator path with stubs: a stop request during a pass finishes the current coin and its upload, writes partial-pass telemetry, records the `stopped` state, and leaves no process or lock behind.
- A stop request during the between-pass wait exits before the next pass starts.
- A stale stop file does not stop a new run unexpectedly.
- A stop does not change the risk state; hard-challenge and Cooldown stops behave as before.
- The emergency `pkill` path stays documented.

**Files (anticipated):** `scripts/terapeak-operator.sh`; `scripts/terapeak-operator-codespace.sh`; `scripts/run-surface-freshness-loop.sh`; `scripts/terapeak-export.py`; `scripts/_parse-terapeak-pass.py`; new `scripts/terapeak-operator-stop.sh`; `docs/runbooks/local-scraper-wsl2.md`; `scripts/README.md`; `docs/memory/anti-bot-operations.md`; `.github/agents/terapeak-operator.agent.md`; matching tests.

**Tier:** M. Operator control flow changes; review against `docs/memory/anti-bot-operations.md` (a stop must not weaken Cooldown).

**Out of scope:** changing hard-challenge or Cooldown stop behavior; any UI for stopping a run.

**Related:** #330H, #325H, #320H.

---

### #330H. Fill empty operator batch slots from a tiered P3 fallback and exit cleanly when the queue is drained [P2 -- OPERATIONS / DATA-COVERAGE] -- IMPLEMENTED 2026-11-04

**Origin:** H operator run `20261101T172803Z-344805`, stopped after pass 86 with about 90 P0 datasets left (288 when this was first measured). The operator never reads P3, and nothing handles an empty queue.

**Problem:**
1. P3 is excluded unless `--include-thin`, which is fixed at launch and mixes all P3 datasets into the uniform random sample. In the 2026-11-03 freshness report P3 held 1,421 datasets against 288 P0, so adding the flag would put about 83 percent of the draws on P3 and slow P0. The launchers do not pass the exporter's `--priority-include` for the main (P0 to P2) batch; only the bullion fast-lane batch does.
2. P3 is not uniformly low value. In that report: 62 of the 83 evidence-probe items already have data (56 viable and 6 thin, 4 to 189 comps, newest sale within 12 months) and have never been refreshed by the operator; 223 thin datasets have 5 to 9 comps and a sale in the last 12 months, so one or two new sales would make them viable; 299 confirmed-thin datasets have 11 to 200 or more refreshes and almost no yield; about 760 thin datasets have 1 to 4 comps; 21 probes have no data (several are synthetic "generic" keys).
3. When P0 to P2 are empty, `terapeak-operator.sh` has no exit: the exporter prints "No terms to process." and the loop sleeps and repeats until items return after the 14-day recently-confirmed-stale window (`RECENTLY_REFRESHED_DAYS` in `src/services/freshnessClassifier.js`). How the pass parser and monitor handle a zero-coin pass has not been verified.
4. Upload telemetry overstates fresh rows. The exporter uploads the whole merged dataset file and the server's "new" count is relative to its own store, so run `20261101T172803Z-344805` reported 108,624 new rows while the CSV delta against main was 54,181 (at most 50 rows per page-1 scrape). A yield measure must use the CSV delta, not the `new` telemetry.

**Proposed approach:**
1. `scripts/generate-freshness-report.js` adds a `p3Tier` field to P3 entries (probe with data, near-viable, probe without data, thin low-comp, confirmed-thin, generic) so selection is data-driven and testable.
2. `scripts/terapeak-export.py` gets `--fallback-tiers LIST` (ordered). Fallback items are used only when the P0 to P2 pool is smaller than the slots to fill, and they fill as many of the remaining slots as there are eligible items, so the pass uses the full batch size the operator already picked (its existing per-pass batch range, and the Elevated range when Elevated). Slots are filled in tier order across tiers, so a lower tier joins a pass only after every eligible item of the higher tiers has been selected for it, and a batch is short only when all tiers are exhausted. There is no separate fallback cap: total batch size and pacing do not change, so per-pass request volume is unchanged (today a drained operator idles and sends almost no requests; this keeps full batches going until the pool is empty). Within a tier, order by estimated sale rate (comps divided by sale span), then staleness; tiers 4 and 5 use the ordering in item 3.
3. Tier order: (1) probes with data (about 62); (2) near-viable thin datasets (about 223, plus about 52 already in P3 with a page-1 fetch in the last 6 months and an estimated 2 or more new sales since); (3) probes without data, one attempt each; (4) the remaining thin 1-to-4-comp datasets (about 760), run only once tiers 1 to 3 have no eligible item; (5) the confirmed-thin datasets (about 299), run last, once tiers 1 to 4 have no eligible item (maintainer decisions 2026-11-03). Tiers 4 and 5 are ordered by comps (high to low) and then by most recent sale. The generic benchmark items stay outside the fallback pool.
4. Both operators pass the fallback flags by default. The pass parser records the fallback fill count, and `scripts/operator-status.py` shows P3 fill separately from P0.
5. Drained behavior (maintainer decision 2026-11-03): when the freshly generated report has no eligible item in P0 to P2 or in any of the five fallback tiers, the operator records a `drained` state and exits 0 instead of idling. A report is valid only if the generator exited 0, it was generated in this pass, and it lists a non-zero number of datasets; an invalid report is a failure, not a drain. The generic benchmark items outside the pool do not count.
6. Yield reporting: report each tier's yield per pass as rows appended to the dataset CSVs, not by upload telemetry. No automatic bar stops a tier; the maintainer can stop the run from the report.

**Maintainer decisions (2026-11-03):** no separate fallback cap (fill the batch size the operator already picks); thin 1-to-4-comp datasets run fourth and confirmed-thin datasets fifth, after everything else is drained; the operator exits when everything is drained. **Open decision:** whether the generic benchmark items should join the last tier so the pool is the whole report (the drain rule would then count them).

**Acceptance criteria:**
- With a P0 to P2 pool smaller than the slots to fill, the batch holds fallback items in tier order up to the pass batch size; with enough P0 to P2 items, no fallback item is selected.
- Slots are filled in tier order across tiers: a tier contributes only after every eligible item of the higher tiers has been selected for the pass, so tier 4 items appear only when tiers 1 to 3 are exhausted and tier 5 only when tiers 1 to 4 are, in the current report (an item is eligible when the report lists it in that tier for this pass).
- Batch size, pacing, dormancy rules and hard-challenge stops are unchanged.
- A fixture with the 2026-11-03 distribution produces the expected `p3Tier` counts.
- The drained path exits 0 with a recorded state when the report has no eligible item in any tier; an invalid report (generator failed, stale, or zero datasets) is not treated as drained; a zero-coin pass parses without a telemetry failure.
- The pass parser records the fallback fill count and each tier's appended CSV rows per pass; generic benchmark items are never selected by the fallback.
- A `drained` exit is visible to launchers and the runbook (exit 0 plus the recorded state) so nothing restarts the operator in a loop, and the exit path leaves the risk state and Cooldown handling unchanged.
- Status output separates fallback fill from P0, and tests do not weaken existing assertions.

**Files (anticipated):** `scripts/generate-freshness-report.js`; `scripts/terapeak-export.py`; `scripts/terapeak-operator.sh`; `scripts/terapeak-operator-codespace.sh`; `scripts/_parse-terapeak-pass.py`; `scripts/operator-status.py`; matching tests under `__tests__/` and `scripts/test_*.py`; `docs/memory/terapeak-runbook.md`; `docs/runbooks/local-scraper-wsl2.md`.

**Tier:** M. Scraper selection changes; review against `docs/memory/anti-bot-operations.md` (per-pass request volume and pacing unchanged).

**Resolution (2026-11-04):** `src/services/freshnessClassifier.js` gains `classifyP3Tier` (with `p3SaleRatePerMonth` and `P3_FALLBACK_TIER_ORDER`); `scripts/generate-freshness-report.js` adds `p3Tier` and `p3SaleRate` to every P3 entry, `summary.p3TierCounts`, and a console line. Tiers, in fill order: `probe-with-data`, `near-viable` (thin with 5 or more comps and a sale within 365 days, or a page-1 fetch 0 to 180 days ago with an estimated 2 or more sales since), `probe-no-data` (one attempt each), `thin-low`, `confirmed-thin`; generic benchmark items get no tier and are never selected, so the open decision above stays open (the pool is not the whole report). `scripts/terapeak-export.py` adds `--fallback-tiers LIST|all` and `--exit-on-drained` (both require `--backlog` and mixed selection). Fallback items fill only the slots P0 to P2 leaves empty (P0.1 items beyond the fixed share take open slots first, so no P0-P2 item waits behind a fallback item), in tier order across tiers, so batch size and pacing are unchanged; within `probe-with-data`, `near-viable` and `probe-no-data` the order is estimated sale rate then staleness, within `thin-low` and `confirmed-thin` it is comps (high to low) then most recent sale. It prints `Fallback pool:` and `Fallback fill:` lines, and one `[yield] tier=<tier|primary> appended=<rows> term=<term>` line per exported dataset, where `appended` is the CSV row delta of that merge (not the upload `new` count). The line is printed on its own line after the upload outcome; when a no-valid-comps rejection sets the CSV aside after the line was logged, a second line with `appended=0` corrects it, and the parser keeps the last line per term. Drained: when the report is valid (an object listing a non-zero number of datasets whose `generatedAt` is within `REPORT_MAX_AGE_MINUTES`, 120, and not in the future; the loop regenerates it every pass and a generator failure stops the pass first) and no unfiltered term is eligible in P0 to P2 or any tier, it prints `DRAINED: ...` and exits 20 (`EXIT_DRAINED`); an invalid report is an error, not a drain. Generic benchmark items admitted by `--include-thin` do not count as eligible, and a run narrowed by `--filter` (so also `--focus` and `--coin-type`) or by `--priority-include` or `--priority-exclude` never reports drained. The 120-minute age limit is the exporter's check that the report is recent; the operators regenerate it before every exporter call, which is what makes it this pass's report. Both operators pass `--fallback-tiers all --exit-on-drained` by default (`--no-fallback` restores the old behavior; `--include-thin` turns the tiers off but keeps `--exit-on-drained`; `scripts/run-surface-freshness-loop.sh` passes both through). Exit 20 is a completed zero-coin pass: the pass is recorded, the risk state and Cooldown handling are left as they were (a zero-attempt pass already holds Elevated under #320H), the operator writes a `drained` state with status `ok`, prints `Queue drained`, and exits 0 (H) or leaves its loop and writes `drained` instead of `finished` (Codespace). `scripts/_parse-terapeak-pass.py` adds `fallback_filled`, `tier_yield` (`{tier: {items, appended_rows}}`, with non-fallback datasets under `primary`) and `drained` to each pass record. `scripts/operator-status.py` prints `P3 fill: N slots this pass | M this run` and `Appended rows this pass: ...` only when a fallback tier was used, and adds `queue drained: no eligible dataset in any tier` to Highlights. Tests: `__tests__/freshnessP3Tier.test.js`, `__tests__/terapeakFallbackSelection.test.js`, `__tests__/terapeakDrainedOperators.test.js` (parser fields plus both operators executed end to end against stubs), `__tests__/operatorStatus.test.js`.

**Follow-ups (not in this change):** (a) `p3SaleRatePerMonth` clamps the sale span to at least one month, so a thin dataset whose few comps all sold on one day can reach `near-viable`; decide whether to require a minimum span or minimum comps. (b) The fallback order is deterministic and ignores `--shuffle`, so a dataset whose upload keeps failing without stamping `lastRefreshAt` stays at the top of its tier and is re-picked each pass; add a per-run attempted memory or a random tiebreak within a tier. (c) The acceptance fixture is a 9-dataset miniature of the 2026-11-03 distribution, not the full proportions; boundaries are covered at the unit level.

**Post-merge finding (2026-11-04, first live run):** in passes 4 and 5 the `probe-with-data` tier produced almost nothing: 11 items in pass 4 gave 1 OK (2 appended rows) and 10 no-export, and pass 5 opened with 6 of 7 no-export. 40 of the 61 items in that tier had the word "Generic" in their search term (for example "American Gold Eagle 1oz Generic"), which Terapeak answers with `0 tables on page` for most of them. The report's generic test (`isGenericCoin`) only matched a key ending in "generic", and report keys are word-sorted, so it missed them. `scripts/generate-freshness-report.js` now also tags a P3 dataset `generic` when its search term contains the word "Generic" (`hasGenericWord`), which keeps it out of every fallback tier; which datasets are P3 is unchanged. Not fixed here: P0-P2 items with "Generic" in the term (for example "Britannia British Generic Gold Oz Tenth") hit the same no-data result and go dormant after repeated attempts; and each no-data run reports the dataset to the server's dormancy counters even when the dataset already holds comps.

**Second finding and fix (2026-11-04, passes 5 to 10):** with the generic-term items gone, the `near-viable` tier ran from pass 9 and pass 10 stopped on the no-comps cluster stop (8 of 18 coins rejected, risk state unchanged, operator exited 1 with state `no-comps-cluster-stop`). The rejected CSVs in `cache/terapeak-rejected/` had a blank `Item Title` and `Item ID` on every row: Terapeak lists some older and thin-market sales without listing details, so the server rejects the file (the #328H pattern), and thin and near-viable datasets are made mostly of such sales. Over passes 4 to 10 probe-with-data produced about half a row per slot and near-viable about 3.6, against about 25 per exported item for P0-P2 work. Every NO DATA from the tiers was also a soft-risk signal, so the state stayed Elevated from pass 3 on. After four or more consecutive 422s the systemic breaker stopped reporting no data, so the same datasets were re-picked. Fix: (1) `scripts/terapeak-export.py` skips a fallback dataset whose scrape has no Item Title or Item ID on any row (`HEADLESS (...)` line): it is not merged or uploaded, the file moves to `cache/terapeak-rejected/`, and the dataset is reported as no data so it goes dormant. After more than three consecutive headless scrapes with no successful upload in between it stops reporting (the same breaker idea as the no-comps one), so a page-extraction fault cannot mark many datasets dormant. The skip still runs the shared tail of the export loop, so the delay between searches, the coffee break, the progress save and the session re-check are unchanged. That line is not a soft-risk signal and not a cluster-stop input; P0-P2 datasets keep the merge, upload and cluster-stop path, which still guards against a systemic export or parser fault. (2) A yield gate: before reading the backlog the exporter reads each fallback tier's last three passes from the ledger (only passes from the last 7 days count) and suspends the tier for 7 days when it had at least 30 attempts and fewer than 15 percent kept rows (`--fallback-gate-min-rate`, `TERAPEAK_FALLBACK_GATE_MIN_RATE`, default 0.15, 0 disables); when every remaining tier is suspended the run drains with a distinct DRAINED: ... (suspended by the yield gate: ...) line (the operator state message stays generic). The rate option must be between 0 and 1. (3) Pass records gain `tier_attempted`, `tier_productive` and `headless`, coin records gain `headless`, and status shows `NO DATA (headless)`. **Open decision (not changed here):** whether a NO DATA from a fallback dataset should count as a soft-risk signal. The signal feeds the Elevated state and the pacing gate (`docs/memory/anti-bot-operations.md`), so it needs a maintainer decision. Tests: `__tests__/terapeakFallbackSelection.test.js`, `__tests__/terapeakDrainedOperators.test.js`, `__tests__/operatorStatus.test.js`.

**Related:** #331H, #325H, #320H, #323H, #328H.

---

### #329H. Apply the Elevated wall-clock pause and clean-pass rule to the Codespace operator and the `evaluate` command [P2 -- RISK-STATE / OPERATIONS] -- PROPOSED 2026-10-31

**Origin:** Deep review of PR #359 (finding 9). #325H and #320H fixed the H operator; the same exporter and risk helper serve the W operator, which was out of scope.

**Problem:** `scripts/terapeak-operator-codespace.sh` (around lines 473 to 478) still sleeps a fixed `PAUSE` for Elevated passes. The exporter's Elevated gate measures wall-clock time, so any early return from `sleep` would again leave the next pass short of the gate and exit the loop. On H a 120 second `sleep` measured 113.9 seconds of wall time (about 5 percent early); Codespaces has not been measured. Separately, `python3 scripts/_terapeak_risk.py evaluate` still calls `evaluate_transition` without `pass_clean`, so it defaults to clean and disagrees with the pass parser.

**Proposed approach:**
1. Measure `sleep` against the wall clock in a Codespace to see whether the same drift occurs.
2. Make the Codespace operator wait through `_terapeak_risk.py wait-elevated-pause` for Elevated passes, as `terapeak-operator.sh` does through `pause_before_next_pass`.
3. Give `evaluate` a `--pass-clean` argument (or remove the subcommand if unused) so it cannot clear Elevated on a pass that attempted nothing.

**Acceptance criteria:**
- The Codespace operator's Elevated pause is covered by a test that executes the real code path with stubs, like `__tests__/terapeakElevatedPacing.test.js`.
- `evaluate` and the parser agree on every clean-pass case.
- No hard-challenge or Cooldown behavior changes.

**Files (anticipated):** `scripts/terapeak-operator-codespace.sh`; `scripts/_terapeak_risk.py`; `__tests__/terapeakElevatedPacing.test.js` or a sibling test.

**Related:** #325H, #320H, PR #359.

---

### #328H. Treat a 422 "No valid comps found in CSV" upload as no data, not as an upload failure [P2 -- DATA-QUALITY / SCRAPER] -- IMPLEMENTED 2026-11-01

**Origin:** Operator runs `20261031T003645Z-230493`, `20261031T154735Z-235989` and `20261031T193332Z-241090`. Five datasets were saved and then rejected by the server with `HTTP 422 {"error":"No valid comps found in CSV"}` (1 or 2 rows in the file, all skipped): 2013 Half Lunar Oz Perth Silver Snake, 1oz 2018 Dog Gold Lunar Perth, 2010 Libertad Mexican Oz Proof Quarter Silver, 1997 Chinese Half Oz Panda Silver and 2014 Horse Lunar Rcm Silver.

**Problem:** Running the server's own parser (`parseCSV` and `rowToComp` in `src/services/terapeakService.js`) on these files reproduces 0 comps and every row skipped. Four of the five have a blank `Item Title` and `Item ID` on every row (continuation rows of multi-sale listings with no title row in the file), and `rowToComp` returns null when there is no title because metal, grade and lot filtering all depend on it. The fifth has only a multi-coin lot title that `isDenied` rejects. The server is right to refuse them, but the exporter reports them as upload failures, keeps the CSV in `data/terapeak/` as a new untracked file, and does not record the dataset as having no usable data, so it is likely to be queued again. The operator's pass parser also counts them inconsistently (#323H).

**Proposed approach:**
1. In `scripts/terapeak-export.py`, treat a 422 with that error as a no-data result: call the existing `_report_no_data` path so the dataset's dormant counters advance, and do not keep the CSV.
2. Optionally pre-check the CSV before uploading and skip the upload when every row has a blank title.
3. Report these as their own outcome in the pass log and summary rather than as a failure.

**Acceptance criteria:**
- Replaying the five rejected files yields a no-data outcome, no retained CSV, and an advanced dormant counter for each dataset.
- A genuine upload error (network failure, 5xx, `CONTRADICTORY_WEIGHT`) is still reported as an upload failure.
- Pass summaries count the new outcome separately; tests cover both paths without weakening existing assertions.

**Files (anticipated):** `scripts/terapeak-export.py` (upload and no-data reporting); `scripts/_parse-terapeak-pass.py`; matching tests under `__tests__/`.

**Related:** #323H (pass outcome counts), #327H (a different `CONTRADICTORY_WEIGHT` rejection).

**Resolution (2026-11-01):** Correction to the problem statement above: the exporter already reported a 422 no-valid-comps upload to `POST /api/terapeak/report-no-data` (the `(dormant: N consecutive empty attempts)` lines after each rejection confirm the counters advance), so the dataset was not being re-queued blindly. What remained was the retained untracked CSV and the failure label in pass telemetry. `scripts/terapeak-export.py` now tracks CSVs created by the current run (`_stage_dataset` records a size and mtime fingerprint in `_new_dataset_paths`) and, on a 422 no-valid-comps result, moves that file to the git-ignored `cache/terapeak-rejected/` via `_discard_no_comps_dataset` (it is set aside, not deleted, so a server-side parser regression stays debuggable) and prints `[dataset] <term>: no valid comps; reported as no data, moved unusable CSV to cache/terapeak-rejected/<file>`. A dataset file that existed before the run, one another term has since merged into (filename collision), or one that changed after this run created it is never touched, and genuine failures (network, 5xx, `CONTRADICTORY_WEIGHT`) keep their CSV and are not reported as no data. The dormant line now carries the term (`(dormant: N consecutive empty attempts) [term]`) so the parser can attribute it. The exporter's `Failed:` tail count is unchanged, so `failed_reported` can exceed the parsed `failed` by the no-comps coins; `scripts/_parse-terapeak-pass.py` classifies the coin as `empty` with `no_comps` (separate `no_comps` count in the pass record, a flag per `coins.jsonl` record, and `no_comps=N` on the `[parse]` line) and flags a pass where at least 3 coins, at least 30% of the batch, and at least twice the successful uploads were rejected (`no_comps_cluster` in the pass record plus a `[parse] WARN no_comps cluster` line), because a systemic run of rejections points at a Terapeak export-format change or a server parser regression rather than empty markets. Two safeguards act on it: after more than three consecutive rejections in one run the exporter stops reporting no data until an upload succeeds (it still sets the CSV aside; genuine failures and `NO EXPORT` neither advance nor reset that count), and both operators (`terapeak-operator.sh`, `terapeak-operator-codespace.sh`) stop after a pass whose record sets `no_comps_cluster`, via the read-only, fail-closed `_terapeak_risk.py no-comps-cluster` subcommand. That stop is a data-quality stop, not a risk signal: it does not change the persisted risk state, start Cooldown or require a re-login (see `docs/memory/anti-bot-operations.md` item 7). The optional pre-upload blank-title check was not added because the server response already identifies these files. Evidence: all 8 rejected datasets across runs 1, 4 and 7 had a blank title on every row (7, 11 and 2 rows in three of them) except the 2013 Half Lunar Snake lot title, which `isDenied` rejects. Tests: `__tests__/terapeakNoCompsOutcome.test.js`.

**Deferred follow-ups (not in this change):** (1) the five datasets named in the origin already exist on disk from earlier runs, so each run still merges new unusable rows into them, re-uploads and gets another 422; they need a one-off cleanup or a pre-upload blank-title skip. (2) Pass records written before this change classify a 422 as `failed`, so `scripts/analyze-pacing-pilot.py` failure rates are not directly comparable across the boundary; add `no_comps` back into the rate or record a parser version. (3) Pre-existing and unchanged here: `_stage_dataset` for the next coin runs before the previous coin's async upload is drained, so on a filename collision `_merge_csv` can rewrite a file the previous upload thread is still reading, which could produce a false 422; fix by draining before staging when two terms map to one file. (4) Nothing purges `cache/terapeak-rejected/`; add an age-based prune if disk use grows.

---

### #327H. Deployed server rejected a valid 1oz Libertad upload as CONTRADICTORY_WEIGHT with no weights [P2 -- DATA-QUALITY / SCRAPER] -- IMPLEMENTED 2026-11-01

**Origin:** Operator run `20261031T172953Z-237070`, pass 1. The exporter saved `data/terapeak/2022_Mexican_Silver_Libertad_1oz.csv` and uploaded it with search term `2022 Mexican Silver Libertad 1oz`. The deployed API answered `HTTP 400 {"error":"Contradictory explicit weights in search term:  oz","code":"CONTRADICTORY_WEIGHT","explicitWeights":[]}` (request id `ba2ad91c-fc39-4ba8-b5dc-ed29d2998f01`). The 10 other uploads in that pass succeeded.

**Problem:** `importComps` and `updateDatasetMeta` in `src/services/terapeakService.js` throw only when `analyzeExplicitWeights(searchTerm)` is `invalid` or returns 2 or more weights. The response reports zero weights, so the analyzer must have returned `invalid: true`. In this repo, `analyzeExplicitWeights('2022 Mexican Silver Libertad 1oz')` returns `{ weights: [1], invalid: false }` (also for the Proof variant, 2021, 2024, and `1oz 2005 Lunar Perth Rooster Silver`), so the rejection is not reproducible from the current source. The upload was lost for this pass and the dataset was not updated.

**Proposed approach:**
1. Establish what the deployed build runs (commit or version) and compare its `src/utils/explicitWeight.js` with main, since the server may lag or differ from the H checkout.
2. Capture the exact bytes of the failing `searchTerm` (for example hidden or non-ASCII characters from the CSV-derived name) and test the analyzer with them.
3. If the analyzer can return `invalid: true` with no weights, make the error message and `explicitWeights` explain why (the current text, `Contradictory explicit weights in search term:  oz`, is misleading) and fix the cause.
4. Re-upload `2022_Mexican_Silver_Libertad_1oz.csv` once resolved; it is saved locally but not on the server.

**Acceptance criteria:**
- The failing term is reproduced locally or on the deployed build, with the cause identified.
- An `invalid` result yields an accurate error that does not claim contradictory weights when none were found.
- A regression test covers the identified input.
- The affected dataset is uploaded and appears in the freshness report.

**Files (anticipated):** `src/utils/explicitWeight.js`; `src/services/terapeakService.js`; `src/routes/terapeakRoute.js`; matching tests under `__tests__/`.

**Related:** #316H (explicit-weight analysis), #323H (pass outcome counts).

**Resolution (2026-11-01):** Reproduced locally by running the real `importComps` on the production CSV (`2022_Mexican_Silver_Libertad_1oz.csv`): it threw the same error. The uploaded term was never the problem, and the 400 text was misleading in two ways. The route's own pre-check passed (its message reads "searchTerm contains ..."), so the failing message came from the service, and `Contradictory explicit weights in search term:  oz` is the weights list (empty) followed by "oz", not part of the term. The throw came from the import-time reclassifier's recursive `importComps(targetKey, ...)`: one comp titled `2022 Mexico Libertad Onza .999 oz Silver - PCGS MS 70` made `pcgsService.parseDescription` read the purity mark `.999 oz` as a weight of 999 oz (its weight regex had no guard against a leading decimal point, unlike `detectWeightsFromTitle`). The reroute then built the target dataset key `2022 999oz libertad mexican silver`, the analyzer rejected it as invalid, and the whole upload was discarded, including the legitimate comps. Fixes: (1) `pcgsService.parseDescription` now finds the weight through `findOunceWeight`: a leading-dot decimal is ignored unless it is a known fractional ounce (`.05`, `.1`, `.25`, `.5`, so `.999 oz` purity and `.3617 oz` silver content read nothing while `.5 oz` reads 0.5), spaced fractions are read only for `1 / N` with a known N (`1 /20 oz` is 0.05), `30g/1oz`, `Libertad/1 OZ` and `MS70/1 oz` keep their 1 oz through the denominator rule described below, a letter-glued dot is punctuation (`coins.1 oz`), and a `..` ellipsis admits only fractions (`..1/2 OZ` is 0.5, `..999 oz` reads nothing); (2) a reroute whose derived target key the analyzer rejects now counts that comp in a new `weightUnplaceable` field and stores nothing, instead of aborting the import; (3) the service and route say `Invalid explicit weight in search term (...)` when no contradictory weights were found, reserving `Contradictory ...` for two or more weights, and every 400 (the route pre-check and all three catch handlers) now carries `searchTermLength` (never the term) and `derivedKey: true` when the rejected string was a reroute-derived key rather than the uploaded term. On the real CSV the import now succeeds: 230 new, 41 duplicates, 31 rerouted, 10 ambiguous, 1 excluded, 0 unplaceable, no analyzer rejection. Measured with the real old (origin/main) and new `parseDescription` over every unique title that mentions `oz` in the CSVs under `data/terapeak/`, parsed with `csv-parse` (3,540 files, 266,229 rows, 24,109 unique titles, 0 parse failures): 96 titles change. 62 lose a wrong weight (silver-content figures such as `.7734 Oz`, `.3617 OZ`, `.1808 OZ`, `.181 Troy Oz` and `.0723 troy oz` read as 7734, 3617, 1808, 181 and 723 oz, now nothing) and 33 now read a different, correct weight (`.1 oz` Gold Panda 1 -> 0.1, `.5 Oz` Gold Eagle 5 -> 0.5, `1 /20 Oz` Libertad 20 -> 0.05, `.0321 oz 1 Gram` Gold Bar 321 -> 0.032); one more title changes but stays wrong (`(51/10 oz - .9999 2015 Gold Canada Coin`, a 1/10 oz coin: 5.1 before, 10 now), so 96 = 62 + 33 + 1. None gain a weight from nothing. An earlier measurement in this entry (88 of 23,660) came from splitting CSV lines on commas, which truncated quoted titles, and was not reproducible. Three earlier versions of the fix were wrong and were caught in review: the first ignored every leading-dot decimal and left about 35 genuine fractional-ounce coins weightless in the 1 oz dataset, and the second read a spaced slash such as `2018 / 1 oz` or `MS 65 / 1 Troy Oz` as a 2018 or 65 oz fraction, which made genuine 1 oz comps ambiguous or rerouted them, and the third still read lot counts such as `5 / 10 oz` as 0.5 oz and lost `MS70/1 oz`. The final rule: a fraction is read as written only when its numerator is below its denominator, and a spaced one only for `1 / N` with N in 2, 3, 4, 5, 8, 10, 20, 25, 40, 50, 100, 1000; any other `N / D` is a year, grade or lot count before a slash and reads the denominator (as the old parser did for those forms); a zero denominator reads nothing; a letter-glued dot no longer admits a purity mark of three or more digits other than 100 and 1000 (`Silver.999 oz`, but `Bar.100 oz` stays); `weightRaw` shows the text that was read. Tests: `__tests__/terapeakPurityWeightImport.test.js` and three cases in `__tests__/terapeakRoute.test.js`. The dataset uploads on the next pass that selects it.

**Deferred follow-ups (not in this change):** (a) `PRODUCT_IDENTITY_PARSER_VERSION` is unchanged, so comps already stored with an identity computed from the old reading (weights such as 5, 25, 50, 999 or 3617) are reused on later imports; bumping it needs its own check of every `_productIdentity` read path. (b) Datasets that earlier imports created from the misreading are not cleaned up. The metadata holds 34 keys with a weight of 100 oz or more; most are real bars and kilo coins, but `999oz round silver tenth` and `999oz quarter round silver` (54 comps) are consistent with this bug and a few `200oz ... american eagle gold` keys look suspect; none is verified, so they need review before any purge. (c) `scripts/reclassify-comps.js` writes reroute target keys with no analyzer guard like the one added to `importComps`. (d) The singular `detectWeightFromTitle` and the live eBay weight filter still read `.NN oz` and spaced fractions wrongly, and `detectWeightsFromTitle` ignores them; changing that alters live filtering and needs its own item. (e) Mixed fractions such as `1-1/2 oz` and `1 1/2 oz` read as 0.5 in `parseDescription`, as before. (f) Known remaining quirks of the new rules: a seller who writes a silver-content figure that happens to equal a known fraction (`1964 Washington Quarter .25 oz silver`) still reads that fraction (it read 25 before); real fractions outside `.05/.1/.25/.5` (for example `.04` for a 1/25 oz coin) read nothing (the old parser read 4 oz) and bullion queries then default as before; a double-dot typo (`Coins..1 oz`) now reads nothing; a denomination glued to a real fraction (`(51/10 oz`, a 1/10 oz coin) reads the denominator, 10, where the old parser read 5.1 (one title in the current data); a genuine heavy bar written after a letter-glued dot (`Bar.200 oz`) reads nothing; a leading-dot proper fraction (`.1/2 oz`) reads nothing; a spaced `1 / 2 oz` reads 0.5 in `parseDescription` while `detectWeightsFromTitle` reads 2, so the identity resolver reports it ambiguous instead of silently pricing a wrong weight.

**Prior evidence (2026-11-01, before the cause was found):** The failure is deterministic, not a one-off. In run `20261031T193332Z-241090` the same term failed again in passes 6, 8, 9, 10 and 11 with the identical response (`"search term:  oz"`, `explicitWeights: []`), so the dataset has not been updated since. Ruled out so far: the repo analyzer returns `{ weights: [1], invalid: false }` for this term and for all 3,560 search terms derived from the dataset filenames; the deployed app runs latest main (health uptime matched the last deploy); the exporter sends only `searchTerm`, the file and aggregation meta. The route rejects terms over 500 characters with a different error, so length alone does not explain it. The text after `search term:` is the detected weights list followed by `oz` (compare `0.1, 999 oz` in the other rejection), so `search term:  oz` only shows that the list was empty, which is consistent with `invalid: true` and says nothing about the term itself. Next step is a small server change that adds the received term's length and code points to the 400 details and fixes the misleading `Contradictory ...` text when `invalid` is true with no weights, so the next occurrence explains itself (historical: this step is implemented, see the Resolution above; it did not find the cause, which was in the reclassifier's derived key). A different, legitimate rejection also seen on H (`999 Half Oz Round Silver`: `Contradictory explicit weights in search term: 0.1, 999 oz`) is correct server behavior for an ambiguous term and is not part of this item.

---

### #326H. Resolve npm audit failures blocking CI on main [P1 -- SECURITY / CI] -- IMPLEMENTED 2026-12-11

**Resolution (2026-12-11):** The advisory set grew to 9 (6 moderate, 3 high): the original `minimatch` chain, plus `unzipper` Zip Slip (GHSA-2756-j7rr-9464, high), `glob` (GHSA-c6wh-w8c3-cv3g) and `fast-xml-parser`. Fixed without the breaking exceljs downgrade: `npm audit fix` (patched `minimatch` and `fast-xml-parser`), plus `overrides` pinning `unzipper@^0.12.5` and `glob@^15.0.3` under the exceljs chain. `npm audit --audit-level=moderate --omit=dev` now reports 0 vulnerabilities. `__tests__/exceljsMinimatchOverride.test.js` now also pins the `unzipper` and `glob` fixes; its lockfile minimatch copy-count floor dropped from 3 to 1 because the tree deduplicated (every remaining copy is asserted patched).

**Origin:** PR #358 CI (2026-10-31). The `test` job fails in "Audit dependencies" (`npm audit --audit-level=moderate --omit=dev`) with 8 moderate advisories: `minimatch` (GHSA-g3hv-75wg-m249, denial of service via globparts amplification) and its dependents `glob`, `archiver-utils`, `archiver`, `readdir-glob`, `zip-stream`, `rimraf` and `exceljs`. The same failure reproduces on main's lockfile; main's previous deploy run (the #357 merge) passed, so the advisory is new.

**Problem:** Every PR to main, and the next deploy, fails the audit step until the advisories are resolved. The only automatic fix is `npm audit fix --force`, which installs `exceljs@4.1.1` (a breaking downgrade).

**Proposed approach:** Establish which of these are reachable at runtime (exceljs is used for exports; dev-only paths are excluded by `--omit=dev`). Prefer a non-breaking resolution first: an `overrides` entry pinning a patched `minimatch` for the affected transitive dependents, or an exceljs/archiver version that already depends on a fixed release. Only if neither works, evaluate the exceljs downgrade and its export behavior. Do not suppress the audit step or lower `--audit-level` without explicit approval.

**Acceptance criteria:**
- `npm audit --audit-level=moderate --omit=dev` exits 0 on main's lockfile.
- Existing export tests (`exceljs` paths) pass unchanged; no assertions weakened.
- Canonical `npm test` and CI pass.

**Files (anticipated):** `package.json`; `package-lock.json`; export-related tests if behavior changes.

**Related:** #358 (blocked), #325H.

---

### #325H. Elevated sleep and exporter pacing gate disagree, so the loop exits at pass 2 [P1 -- OPERATIONS / RISK-STATE] -- PROPOSED 2026-10-31

**Origin:** Operator runs `20261031T003645Z-230493`, `20261031T012537Z-231475`, `20261031T151611Z-235302` and `20261031T154735Z-235989`. After every Elevated pass the operator slept the nominal 900 seconds, then the exporter's Elevated gate (added in PR #357) refused the next pass with 28, 29, 48 and 46 seconds remaining and 0 coins attempted. The loop exited each time (4 of 4), where before #357 it carried on until a hard challenge.

**Problem:** `scripts/terapeak-operator.sh` sleeps a fixed `ELEVATED_PAUSE_SECONDS`, while `scripts/terapeak-export.py` measures elapsed time from the risk state file's `changed_at` (or `.last-run`). The two clocks disagree by roughly 30 to 50 seconds. The cause of the gap is not yet identified, and raising `TERAPEAK_ELEVATED_PAUSE_SECONDS` cannot fix it because both the sleep and the gate read the same value and the gate rejects values below 900. The loop therefore cannot run unattended in Elevated.

**Proposed approach:**
1. Add a `pause-remaining` subcommand to `scripts/_terapeak_risk.py` that returns the seconds until the exporter gate would pass, from the same `changed_at` and `.last-run` timestamps.
2. Replace the single `sleep` in the operator with a loop that sleeps the remainder plus a small margin and re-checks until the remainder is zero.
3. Log sleep-start, sleep-end and gate-check timestamps in the operator log so the unexplained gap can be explained from data.
4. Keep the gate and the guardrail that the loop exits on the first non-zero pass; this fix removes the cause rather than retrying through failures.

**Acceptance criteria:**
- A test that drives sleep followed by the gate fails on the current code and passes after the fix.
- The `pause-remaining` helper returns 0 only when the exporter gate would accept the pass, using fabricated state timestamps.
- A hard challenge still persists Cooldown and stops the run; no existing risk-state assertion is weakened.
- A looped Elevated run completes at least two passes without manual restart (manual verification on H).

**Files (anticipated):** `scripts/terapeak-operator.sh`; `scripts/_terapeak_risk.py`; `scripts/terapeak-export.py` (only if the gate reference needs aligning); `__tests__/terapeakOperator.test.js`; `__tests__/terapeakRiskState.test.js`.

**Related:** #320H (zero-attempt pass resets Elevated), PR #357.

---

### ~~#324H. Decide VNC authentication policy for loopback-only H operator logins [P3 -- OPERATIONS / DX] -- CLOSED: DECIDED 2026-11-03 (was PROPOSED 2026-10-31)~~

**Resolution (2026-11-03):** The policy is already enforced in code and documented: `scripts/terapeak-display.sh` requires an owner-only VNC password file and starts VNC with `-localhost yes`, and `docs/memory/terapeak-runbook.md` forbids `SecurityTypes None` and public noVNC visibility. Decision: keep the password even though VNC is loopback-only. No further work.

**Origin:** First H operator run after PR #357 (2026-10-31). The operator login flow now requires a user-created `~/.vnc/passwd` and starts Xtigervnc with `-SecurityTypes VncAuth`. The previous Codespace flow (`docs/memory/terapeak-runbook.md`) used `SecurityTypes None`. H has no VNC at all before #357.

**Problem:** A first-time H login is blocked until the operator creates a VNC password in their own terminal. On H, VNC (5901) and noVNC (6080) bind to WSL loopback only, so the password may be redundant, but this tradeoff was not an explicit recorded decision.

**Proposed approach:** Record an explicit decision: keep the mandatory password (document it as one-time setup), allow `SecurityTypes None` only when every listener is verified loopback-only, or keep VncAuth but make the failure message and runbook prerequisite more prominent. Whatever is chosen must keep the non-loopback and Codespaces paths authenticated.

**Acceptance criteria:**
- The decision and its threat-model rationale are recorded in `docs/memory/anti-bot-operations.md` or the runbook.
- If the password becomes optional on loopback, `__tests__/terapeakDisplay.test.js` proves it is still required for any non-loopback bind.

**Files (anticipated):** `scripts/terapeak-display.sh`; `docs/runbooks/local-scraper-wsl2.md`; `__tests__/terapeakDisplay.test.js`.

**Related:** #302W (vnc-login/probe noVNC handoff), #318H, #319H.

---

### #323H. Pass parse line miscounts outcomes versus the pass log [P3 -- REPORTING / OPERATIONS] -- IMPLEMENTED 2026-11-01

**Origin:** Operator run `20261031T003645Z-230493`, pass 1. The pass log shows 25 uploaded coins, 5 `NO EXPORT` results, and 3 saved coins whose uploads were rejected (two HTTP 422 "No valid comps found in CSV", one HTTP 400 `CONTRADICTORY_WEIGHT`).

**Problem:** The `[parse]` line reported `ok=25 empty=4 failed=4` for the same pass. Counts for empty and failed do not match the 5 and 3 visible in the log, so per-pass reporting and cumulative tables built from `passes.jsonl` disagree with the log.

**Proposed approach:** Define the outcome classes explicitly (OK, NO DATA, upload failed) and make `_parse-terapeak-pass.py` classify each coin by the exact log markers. Add a fixture-based test using the real pass-1 log excerpt.

**Acceptance criteria:**
- Parsing the pass-1 shape yields ok=25, empty=7 (5 `NO EXPORT` plus 2 no-comps, flagged `no_comps`), failed=1 (the `CONTRADICTORY_WEIGHT` upload) and matching new/dup totals (1,222 new, 1,001 dups). The original 25/5/3 split was superseded by #328H, which counts a 422 no-valid-comps rejection as no data.
- `cache/terapeak-runs/passes.jsonl` and `coins.jsonl` records agree with the log for the fixture.

**Files (anticipated):** `scripts/_parse-terapeak-pass.py`; matching parser tests under `__tests__/`.

**Related:** #320H.

**Resolution (2026-11-01):** Root causes were in `parse_pass_log`: (1) a standalone `[async upload] X: failed -- HTTP ...` line (the final drain after the last coin) was applied to coin X and then also fell through to the continuation rules, flipping the coin currently open (a `NO EXPORT` coin) from `empty` to `failed`, which produced `empty=4 failed=4` instead of 5 and 3; (2) coins that ended in `TIMEOUT`, `ERROR:`, `EMPTY (file too small)` or a same-line `SAVED but upload failed` stayed `unknown` and dropped out of the printed counts (and would abort `commit-terapeak-progress.sh`, which requires `attempted = succeeded + empty + failed`); (3) the `(dormant: ...)` line after an async 422 was credited to the next coin. All fixed with the 422 no-valid-comps reclassification from #328H. For the run `20261031T003645Z-230493` pass 1 shape the parser now reports ok=25 and empty=7 (5 `NO EXPORT` plus 2 no-comps, `no_comps=2`) and failed=1 (the `CONTRADICTORY_WEIGHT` upload), instead of the 25/5/3 split originally listed, because no-comps uploads are now counted as no data. Verification was a re-parse of all 24 real pass logs on H, which reconciles exactly with raw log counts (0 mismatches; before, 2 passes disagreed); the committed test uses synthetic fixtures shaped after those logs rather than the full 33-coin excerpt. Tests: `__tests__/terapeakNoCompsOutcome.test.js`.

---

### #322H. Add a Node dependency check to H operator preflight and runbook [P2 -- OPERATIONS / DOCS] -- PROPOSED 2026-10-31

**Origin:** Operator run `20261031T002753Z-229475`, pass 1. After a successful login, the freshness-report step failed with `Cannot find module 'csv-parse/sync'`, the pass failed with `attempted=0`, and the loop exited.

**Problem:** The H checkout had no `node_modules`. Neither `scripts/terapeak-startup-preflight.sh` nor `docs/runbooks/local-scraper-wsl2.md` requires or checks Node dependencies, so the failure surfaced only after an interactive login.

**Proposed approach:** Add a preflight check for `node_modules/csv-parse` (and a clear remediation message naming `npm ci`) in both login and loop modes, and add the install step to the runbook's one-time setup.

**Acceptance criteria:**
- Preflight fails fast before login when `node_modules/csv-parse` is missing, with the `npm ci` remediation.
- The runbook lists the dependency install in H setup.
- `__tests__` cover the missing-dependency preflight case.

**Files (anticipated):** `scripts/terapeak-startup-preflight.sh`; `docs/runbooks/local-scraper-wsl2.md`; operator and preflight tests.

---

### #321H. Display script start races on listener inspection and warns on binary reads [P2 -- OPERATIONS / RELIABILITY] -- PROPOSED 2026-10-31

**Origin:** Operator run `20261031T002042Z-228287`. `scripts/terapeak-display.sh` failed with `Cannot inspect listener process 228365` shortly after starting the noVNC proxy, and its cleanup stopped both servers. An immediate manual `start` succeeded. Every start also printed `warning: command substitution: ignored null byte in input`.

**Problem:** `verify_process` rejects a listener whose `/proc/<pid>/exe` or `cmdline` is not yet readable, so a timing window can abort a healthy start. The warning comes from `head -n 1` reading the binary `Xtigervnc` to test for a shebang. The root cause of the unreadable process is not confirmed.

**Proposed approach:** First reproduce and identify why the process was uninspectable. Then retry the `/proc` inspection for a short bounded period before failing, and test for a shebang with `head -c 2` so binaries are not read into a shell variable.

**Acceptance criteria:**
- A start with a briefly uninspectable listener passes within a bounded wait; a persistently uninspectable one still fails and cleans up.
- No `ignored null byte` warning is emitted for a binary executable.
- Tests in `__tests__/terapeakDisplay.test.js` cover both cases without weakening existing assertions.

**Files (anticipated):** `scripts/terapeak-display.sh`; `__tests__/terapeakDisplay.test.js`.

**Related:** #318H, #319H.

---

### #320H. Zero-attempt pass must not reset Elevated risk state to Normal [P1 -- RISK-STATE / SAFETY] -- PROPOSED 2026-10-31

**Origin:** Operator run `20261031T003645Z-230493`. Pass 1 recorded 5 `NO EXPORT` outcomes and moved the state to Elevated. Pass 2 was stopped by the 900-second pacing gate before any eBay request (`attempted=0`, `pass_exit_code=2`, 4 seconds), yet its summary recorded `state_before=Elevated`, `state_after=Normal`, `transition_reason=clean_pass_after_elevated`.

**Problem:** The contract says one clean pass returns Elevated to Normal. A pass that attempted nothing is not a clean pass. The next run therefore started at full 32-coin Normal pacing instead of the Elevated bounds (15 to 20 terms, at least 900 seconds).

**Proposed approach:** Require `attempted > 0` and a zero pass exit code before any Elevated to Normal transition, and leave the state unchanged otherwise. Review the other transitions for the same zero-attempt hole.

**Acceptance criteria:**
- A pass with `attempted=0` or a non-zero exit code leaves Elevated unchanged and records a distinct transition reason.
- A genuine clean pass still returns to Normal.
- `__tests__/terapeakRiskState.test.js` covers both cases; hard-challenge and Cooldown behavior are unchanged.

**Files (anticipated):** `scripts/_terapeak_risk.py`; `scripts/terapeak-operator.sh`; `__tests__/terapeakRiskState.test.js`.

**Related:** #323H; risk contract in `docs/memory/anti-bot-operations.md`.

---

### #319H. Display servers inherit and hold the operator lock [P1 -- OPERATIONS / RELIABILITY] -- PROPOSED 2026-10-31

**Origin:** Operator run `20261031T002753Z-229475`. After the run, a `--no-login` restart exited with "Another Terapeak operator run is active". `lsof` showed Xtigervnc (229509) and websockify (229545) holding `cache/terapeak-operator.lock` on fd 10 after the operator had exited.

**Problem:** `scripts/terapeak-operator.sh` acquires the `flock` lock on an inherited file descriptor and then starts the display servers from `scripts/terapeak-display.sh`. The long-lived servers inherit that descriptor and keep the lock indefinitely, blocking every later run until they are killed by hand.

**Proposed approach:** Start the display servers with the lock descriptor closed (for example `10>&-` or by closing `LOCK_FD` in the child), and document that display servers outlive the operator.

**Acceptance criteria:**
- After the operator exits, a second operator invocation acquires the lock while the display servers are still running.
- A test asserts the display processes do not hold the lock file open.

**Files (anticipated):** `scripts/terapeak-display.sh`; `scripts/terapeak-operator.sh`; `__tests__/terapeakOperator.test.js`; `__tests__/terapeakDisplay.test.js`.

**Related:** #318H, #321H.

---

### #318H. Display script aborts when VNC and noVNC are already running [P1 -- OPERATIONS / RELIABILITY] -- PROPOSED 2026-10-31

**Origin:** Operator runs `20261031T002423Z-228775` and `20261031T002600Z-229301`. With VNC and noVNC already listening, the launcher printed the noVNC URL and exited immediately, never showing the "press Enter to continue" prompt or reaching login.

**Problem:** At the end of `start_vnc` in `scripts/terapeak-display.sh`, `[[ -n "$vnc_pid" ]] && printf 'VNC PID: ...'` returns status 1 under `set -e` when the servers were not started by this invocation (empty PID). The script exits non-zero and the operator treats the display step as failed.

**Proposed approach:** Replace the `[[ ... ]] && printf` lines with `if` blocks (or `|| true` guards) so a reused display returns success after `check_ready`. Add a test that runs `start` twice and asserts the second run exits 0 and prints the URL.

**Acceptance criteria:**
- `start` exits 0 when both listeners already exist and verify as authenticated loopback.
- The operator reaches the Enter prompt on a reused display.
- Existing partial-start cleanup tests keep their current assertions.

**Files (anticipated):** `scripts/terapeak-display.sh`; `__tests__/terapeakDisplay.test.js`.

**Related:** #319H, #321H.

---

### #317H. Replace ambiguous Greysheet `:all` snapshots with condition-aware raw and graded coverage [P1 -- PRICING-ACCURACY / DATA-GOVERNANCE] -- PROPOSED 2026-09-13

**Origin:** Production coverage audit on 2026-09-13 found that the bulk refresh labels grade-unspecified Type-GSID responses as `:all`, even though Greysheet returns a specific first pricing row. Representative results included Silver Eagle `MS63`, Gold Eagle `MS66`, and Morgan and Walking Liberty `P1`. These are type-level graded references, not raw/ungraded prices.

**Problem:** The 2026-09-13 audit snapshot counted 2,009 static PCGS numbers targeted at grade 63 plus 77 manually mapped Type GSIDs without an explicit grade. At that time, production had records for 1,238 PCGS targets and 75 Type GSIDs, while 773 configured targets had never produced a record. The `:all` key discards the returned grade identity and can let an arbitrary condition-specific guide value appear to represent an ungraded coin. Raw, certified, proof, and reverse-proof markets require separate valuation treatment.

**Proposed approach:**
1. Replace grade-unspecified Type-GSID collection with explicit grade selection. Persist the requested and returned grade/grade label in each snapshot identity; never store a condition-specific response under `:all`.
2. Define a bounded, series-aware grade ladder instead of requesting every grade: representative circulated and mint-state conditions for classic coins, and appropriate BU/MS and proof conditions for modern bullion where Greysheet supports them.
3. For a raw coin with a user-supplied or defensibly estimated condition, request the matching Greysheet condition as guide context while keeping raw sold comps as the primary market evidence. If condition is unknown, omit the Greysheet value or use a separately named, documented generic benchmark; never present an arbitrary first pricing row as raw.
4. Preserve strict `raw`, `graded`, `proof`, and `reverse-proof` pool isolation throughout lookup, history, valuation, and UI attribution.
5. Build a dry-run migration for existing `*:all` history that processes bounded batches and can resume from a checkpoint. Relabel only snapshots whose returned grade identity can be proven; quarantine ambiguous history from valuation rather than guessing or deleting it. Require explicit approval before applying production data mutation.
6. Add durable run telemetry and an authenticated status endpoint reporting authoritative cache location, target counts, actual inserted snapshots, changed versus unchanged values, new keys, no-data responses, failures, last completion, and next due time. `totalSnapshots` must count successful `recordSnapshot()` insertions rather than successful API responses.
7. Classify repeated no-data targets and back them off until target definitions or upstream catalog metadata change, instead of retrying them every run.

**Acceptance criteria:**
- No new Greysheet history key uses `:all` for a response carrying a specific grade or grade label.
- Raw valuation without a known or estimated condition cannot consume a condition-specific Greysheet value as though it were raw.
- Condition-aware raw guide lookup and certified-grade lookup remain explicitly distinguishable in API responses, history, valuation evidence, and UI labels.
- A reviewed migration dry run inventories every existing `:all` key and classifies each as provably relabelable or quarantined before production mutation.
- The migration processes history in bounded batches, can resume after interruption, and accounts for every key before any production mutation.
- Run status distinguishes targets, API successes, inserted snapshots, changed values, unchanged values, no-data responses, and failures, using the configured `CACHE_DIR` rather than a repository-relative cache path.
- Focused Greysheet service, history, refresh, route, valuation, and migration tests pass, followed by canonical `npm test`, ESLint, deep review, and commit-tied Onboard acceptance before merge.

**Files (anticipated):** `src/services/greysheetService.js`; `src/services/greysheetHistoryService.js`; `scripts/greysheet-refresh.js`; `server.js`; Greysheet-consuming pricing and history routes/services; an authenticated admin status route; a dry-run migration script; focused Jest tests under `__tests__/`; `README.md`; `docs/ARCHITECTURE.md`; `docs/api-reference.md`; `docs/data-dictionary.md`; `docs/memory/background-processes-status.md`; and `docs/BACKLOG.md`.

**Out of scope:** Treating guide values as sold-market evidence; merging raw and certified comp pools; scraping the entire Greysheet catalog without a bounded product requirement; requesting every grade for every coin; deleting or rewriting production history without a reviewed migration; changing Greysheet credentials or licensed-data exposure rules. The seven-day refresh cadence is tracked separately in #338 and is not part of this item.

**Related:** #287H (world-PCGS target extraction and refresh single-flight), #282H (proof valuation and Greysheet fallback), #302H (canonical product identity), #338 (seven-day refresh cadence).

---

### ~~#316H. Prevent contradictory weight tokens in Terapeak dataset keys and queues [DONE]~~

Implemented on `fix/316h-explicit-weight-clean-main`: JavaScript and Python now share parity-tested explicit-weight analysis, including supported ounce abbreviations and fractional/mixed quantities. Contradictory or malformed terms are rejected before Terapeak imports/metadata writes and excluded from freshness, page-one, and page-two queues. Existing records are inventoried only; no target remapping, collision analysis, or data mutation is claimed. The audit writes a separate inventory and rollback-source artifact without overwriting inputs.

Verification: focused parser/service/route/freshness/audit/scraper tests pass; full Jest suite passes. Independent review follow-ups covered valid mixed fractions, `ozt`, and mismatched canonical key/display term checks.

**Related:** #266H (key normalization and duplicate-key migration), #283W (shared title-weight parsing and import rerouting), #302H (canonical product identity).

---




---

### ~~S0. Active Listings Guard in Aggregator [DONE]~~

Both `terapeak-export.py` and `sales-aggregator.py` now guard against active listings:
- Tab check: detects "Active listings" tab via DOM after results load
- Date validation: if <20% of collected rows have parseable sold dates, aborts with warning

---

### ~~S2a. Apply Low-Signal Exclusions to Deep-Needed Candidate List [DONE]~~

Added three opt-in query params to `GET /api/terapeak/aggregation-status`:
- `excludeLowVolume=1` -- drops datasets flagged `identifiers.is_low_volume_candidate` (S7)
- `excludeBarberNonHalf=1` -- drops Barber quarter/dime/dollar datasets (S8)
- `excludeNoData=1` -- drops datasets with `aggregationMeta.noDataAt` stamped (Terapeak empirically empty)

Response `summary.excluded` now reports per-filter drop counts. `scripts/sales-aggregator.py` defines `DEEP_NEEDED_EXCLUDE_PARAMS` and passes all three on every `needs=deep` query (candidate fetch + both dashboard variants). All 294 terapeak tests still pass.

**Files:** `src/routes/terapeakRoute.js`, `scripts/sales-aggregator.py`

---

### ~~S2b. Page 2+ Deep Pagination [DONE]~~

After S2a went in and the candidate list was re-measured (2026-05-31), only **1 dataset** remained: `2011 china tenth oz gold panda` (50 comps, bullion, not low-volume). 1308 datasets are deep-aggregated; the historical "165 remaining" figure was stale. Treating S2b as effectively complete -- the single straggler can be picked up in a normal stale-refresh pass.

**Verification:** `curl -H "x-api-key: $KEY" "http://localhost:3000/api/terapeak/aggregation-status?needs=deep&minComps=50&excludeLowVolume=1&excludeBarberNonHalf=1&excludeNoData=1"` -> 1 dataset.

---

### S3. Eliminate Disk-CSV Dual-Write from Export Script [MEDIUM]

**Problem:** `terapeak-export.py` writes CSVs to both `data/terapeak/` (disk) and blob storage. This dual-write caused the data-loss bug fixed in `fix/csv-merge-on-refresh` -- naive file moves overwrote deep-paginated data with page-1 results.

**Proposed change:**
1. Export script uploads CSVs directly to blob storage only (already does this).
2. Remove the `_merge_csv` / file-move step that writes to `data/terapeak/`.
3. Server imports exclusively from blob on startup (`autoImportFromBlob`).
4. `data/terapeak/` becomes a read-only cache populated by the server, not the script.

**Benefits:** Single source of truth (blob); eliminates file-overwrite bug class; no git churn.
**Trade-offs:** Requires blob availability for imports; slower restart (network vs disk); lose git-tracked comp history (mitigated by blob versioning).

---

### ~~S4. Refresh Stale 14-30 Days [MEDIUM -- defer after S2] -- CLOSED: SUPERSEDED 2026-11-03~~

**Resolution (2026-11-03):** S2 is complete and the freshness pipeline now covers this item. `scripts/generate-freshness-report.js` assigns stale viable datasets to the P1 `refresh` tier (very-stale to P0), and `RECENTLY_REFRESHED_DAYS = 14` in `src/services/freshnessClassifier.js` parks recently checked datasets as `recently-confirmed-stale`. The operator loop works these tiers automatically.

---

### ~~S5. Gold Year-Specific CSVs [WONTFIX 2026-07-05]~~

**Original problem:** Gold Libertad, Gold Panda, and Gold Eagle all lack year-specific datasets; gold queries hit mixed-metal generic datasets causing 95-99% attrition.

**Original status (May 2026):** 89 empty stubs remained (84 Gold Eagle fractional, 4 Gold Libertad, 1 Gold Panda). Populated: 50 Gold Libertad, 59 Gold Panda, 43+ Gold Eagle 1oz, 79-80 each fractional.

**Resolution (2026-07-05):** Closed as WONTFIX because the automated freshness pipeline already handles these stubs correctly with zero additional manual scraping effort:

- **Freshness classifier**: [src/services/freshnessClassifier.js](../src/services/freshnessClassifier.js) `classify()` promotes any single-refresh with `lastRefreshNewComps === 0` straight to `marketDepth: 'confirmed-thin'` (per #248 escalation, PR #100 -- "dry-confirmed-thin escalation").
- **Skip gate**: `shouldSkipRefresh()` returns `skip: true` for `confirmed-thin` datasets until `CONFIRMED_THIN_CADENCE_DAYS` elapses; `generate-freshness-report.js` then assigns `priority: null` (drops from the operator queue entirely).
- **Underlying market reality (#263)**: 84 of the 89 remaining stubs are fractional AGE (1/10, 1/4, 1/2 oz); the rest are Gold Libertad + fractional Panda. Per #263's evidence: "foreign / fractional gold (Krugerrand, fractional Panda, Libertad) is essentially all raw with sample sizes of 1-10 rows per series" and fractional AGE tracks the same pattern. No manual re-scrape produces the volume that isn't on eBay.

Net: the operator naturally probes each stub once, records the empty result, and the classifier suppresses further attempts. That is the correct behaviour. Explicit manual work here is either duplicative (operator does it anyway) or futile (the market flow is bullion-dealer OTC, not eBay).

---

### ~~S6. Dashboard Gold Bullion & Gold Bars Staleness Categories [DONE]~~

Implemented in both `dashboard()` and `headless_dashboard()`. Stale split into: main (excl. gold/bars/low-vol/barber), gold bullion, gold bars, low volume, barber non-half. Each has its own menu entry [4]/[5] with count and independent launch.

**Files:** `scripts/sales-aggregator.py`

---

### ~~S7. Low-Volume Coin Dashboard Filter [DONE]~~

All pieces implemented:
1. `build-evidence-index.js` run (May 2026): 3879 keys stamped, 464 low-volume candidates flagged
2. `terapeakService.js` preserves identifiers across imports (non-destructive merge)
3. Dashboard menu item [6] "Low volume stale" excludes flagged datasets from main stale list
4. `GET /api/terapeak/aggregation-status` returns identifiers in response

**Files:** `scripts/build-evidence-index.js`, `scripts/sales-aggregator.py`, `src/services/terapeakService.js`, `src/routes/terapeakRoute.js`

---

### ~~S8. Barber Quarter/Dime/Dollar Dashboard Filter [DONE]~~

Added `is_barber_nonhalf_term()` filter (regex: `\bbarber\b(?!.*\bhalf\b)`). Barber non-halves (297 datasets) get their own dashboard category [7], excluded from main stale list. Both interactive and headless dashboards updated.

**Files:** `scripts/sales-aggregator.py`

---

### ~~24. Proof Libertad Search Term Quality [DATA QUALITY] -- CLOSED: ALREADY IMPLEMENTED 2026-11-03~~

**Resolution (2026-11-03):** `PROOF_NEGATIVE_KEYWORDS` in `scripts/terapeak-export.py` (`-NGC -PCGS -graded -slab -certified`) is appended to raw proof coin searches. Proof sets and searches that are already grade-specific are excluded from the suffix.

**Problem:** Proof Libertad searches return results dominated by NGC/PCGS slabbed coins. Need to split "raw proof" vs "graded proof" or add negative keywords.

**Options:**
- (a) Add `-NGC -PCGS -graded -slab` negative keywords in search terms
- (b) Create separate graded vs raw CSV files
- (c) Post-process filter in the valuation pipeline (already partially done via grade-pool split)

**Affects:** 40 proof Libertad placeholders (1986-2025) and likely other proof series.

---

## Pricing Accuracy

### #333H. Bar pricing: segment branded versus generic bars on every route, and normalize sold comps to premium over spot at the sale date [P2 -- PRICING-ACCURACY / DATA-QUALITY] -- PHASE 1 IMPLEMENTED 2026-11-05 (PR #386); phases 2-3 PROPOSED

**Status (2026-11-06, phase 3 branch):** Phase 3 built except the data that needs the new datasets and spot history: the bar seed group (96 terms, ranks 22-29) is in `data/research/us-type-seed.json` and runs with `TERAPEAK_US_SEED_PHASE`; `scripts/bar-premiums.js` and `src/utils/barPremiumStats.js` produce `data/bar-premiums.json` (regenerated 2026-11-07 with a full spot history (production plus GoldAPI.io daily prices back to 2024-10-29): 167 segments, 56 of them reliable, and 13 maker-over-generic ratios, after dropping molds, accessories, mixed-metal titles, lots, variation listings and sales more than 15% under the metal value; premiums are not capped, because a collectible bar's premium is the minted product's price, and the price band applies only to comps with no spot price); `dealerPremiums.lookupPremiumRange` consumes usable segment data for bars with a `barSegment`; ten private-label, dealer and vintage makers joined the registry (generic now means unbranded only, which shrinks the generic pool). Not done: new `BAR_SERIES` lines (the `--lines` report on today's data shows only Engelhard poured/loaf, Scottsdale archangel/vortex/imperium and PAMP dragon-themed titles recurring 5 to 38 times, too thin to catalogue; re-run after the seeds are collected), and platinum and palladium bar ranges (no bar datasets exist). To fill the premium fields run `node scripts/bar-premiums.js --metals-history <production metals_history.json>`. Production history starts 2026-03-03 (a 44-day hole to 2026-04-16) while the bar comps reach back to 2024-11, so `scripts/backfill-metals-history.js` (2026-11-07) builds the missing days from GoldAPI.io (27 requests; 740 days per metal, 2024-10-29 to 2026-11-07). Production's 2026-03-03 values are the hardcoded fallback prices (platinum 1050 against a real 2114), recorded because the metals poller stores whatever price it is given, whatever the source; use `--replace-days 2026-03-03`. With the full history every classified comp has a spot price: 56 of 167 segments are reliable, 1 oz gold generic runs about +6% and 1 oz silver generic about +26%, and 0.5 g gold about +100%. Done 2026-11-07: the metals poller no longer records stale or `hardcoded-fallback` prices, history is kept 800 days (it was 400, which would have evicted the backfilled days on the next restart), and `POST /api/admin/metals-history/import` with `scripts/import-metals-history.js` loads the backfilled days into the production store. Deferred from the Phase 3 review (PR #387): add `data/bar-premiums.json` to the config version hash when a route consumes it (today only scripts and tests call `lookupPremiumRange` with a segment); `terapeakService` parses sold dates in local time, which can move a sale across a UTC day boundary; `--all` mode reads every CSV (about 18 s and 380 MB).

**Status (2026-11-05):** Phase 1 implemented (one bar identity in `src/utils/barIdentity.js`, brand classes `series`/`brand`/`generic` on every route, melt floor and ceiling on `/api/bar-price`, complete size parsing with 400 on unrecognized sizes, metal-based premium ceiling, merged brand registry with the `jm` and `sunshine` fixes, UI size options). Phases 2 and 3 are not started; the existing -5% / +40% / +100% clamp stays in place.

**Deferred from the Phase 1 review (PR #386), not yet scheduled:** `bulkEvaluateService` has its own `isBar` and does not build a segment; `scripts/bar-pricing-health.js` queries without the word "bar" are not segmented; bar versus round form isolation; fineness versus gross weight in `pureOzt`; retailer house brands (APMEX, A-Mark) are treated as makers; unregistered makers (OPM, Highland, Golden State, Baird) count as generic until Phase 3; `Argor-Heraeus Kinebar` titles are not a Heraeus match and need a live-title check; per-comp caching of brand detection and of `resolveProductIdentity` and a sorted-dates cache in `getSpotOnDate`. Small gold bars are capped at +40% over spot until Phase 2 (the old rule allowed +100% for pieces with total spot of 500 or less).

**Origin:** Review of the bar catalog and bar pricing path on 2026-11-04 (H machine), after asking whether brands carry value over generic bars and how the metal price at the time of sale is handled. Related: #285W (bar-series variant filter, coin route), #196 (dealer premium benchmark), #187 (bar pricing health script), #270W (raw-bullion comp signal).

**Problem:**
1. **Segmentation is inconsistent between endpoints.** `POST /api/bar-price` ([src/routes/barPriceRoute.js](src/routes/barPriceRoute.js)) builds `expected` with `brand` and `barSeries` but never sets `barBrand` or `meltPerOz`, and calls `computeValuation` without `barSeries`. The hard brand+series comp filter (`ebayService.js`, `if (expected.barBrand && expected.barSeries)`), the series scoring bonus, the "fewer than 3 series comps returns no FMV" rule, and the melt floor and ceiling filters therefore do not run on that route. It gets only the soft brand score in `scoreBarMatch` (+20 on a title match, -25 on a mismatch). The general path (`pricingService.js`, `pricingBatchRoute.js`, via `coinIntent.js`) does set both, as #285W intended. The same bar is isolated on one endpoint and pooled on the other.
2. **There is no generic bar segment.** A request with no brand has no brand logic at all, so named-maker comps (PAMP, Geiger) pool with unbranded bars and move the generic FMV. There is no way to ask for "unbranded only". A brand-only request does not hard-filter by brand.
3. **Comp prices are not normalized to the metal price at sale time.** `valuationService.js` computes `rawPremium = (ebayMedian - spotPrice) / spotPrice`, clamps it to -5% up to +40% (+100% when the bar's total spot is 500 or less), and returns `spotPrice * (1 + premiumPct)`. `ebayMedian` is the median of raw dollar sold prices from different dates, compared against today's spot. If the metal moved after those sales the premium is wrong, and the clamp hides the error. `metalsHistoryService.getSpotOnDate` (daily, 800 days) exists, but its only consumer is the melt-floor filter in `ebayService.js`, which does not run for bars on `/api/bar-price` because `meltPerOz` is unset. Nothing converts a comp to a premium over spot at its sale date.
4. **The premium cap depends on bar size, not metal.** `maxPremium = spotPrice > 500 ? 0.40 : 1.00` tests the bar's total spot (spot times weight), so a 10 oz silver bar gets 40% and a 1 oz silver bar 100%.
5. **Weight handling.** `sizeMap` in `barPriceRoute.js` omits 25 g, 250 g, 500 g, fractional ounces, 20 oz, 50 oz, 100 oz and 1000 oz, and falls back to `|| 1`, so `pureOzt` is reported as 1 oz for those sizes. We already scrape a 25 g PAMP dataset and a 100 oz silver dataset. The UI offers 0.5 g to 10 oz only.
6. **Dataset contamination.** Rows of the wrong weight sit in weight-keyed datasets (see evidence).
7. **Catalog gaps.** 7 brands are registered, and only PAMP and Geiger have bar datasets (26 PAMP keys, 10 Geiger bar keys among 86 bar and round keys of 5,383). Valcambi, Perth bars and Scottsdale are in code with no sold data. Argor-Heraeus, Sunshine, Asahi, SilverTowne, OPM, Engelhard, Johnson Matthey, Sunshine Mining, US Assay, RCM, Royal Mint, Metalor and Umicore have no series entries and no data. There are no platinum or palladium bar datasets and no premium range for them in `dealerPremiums.js`. Two brand lists exist (`BAR_BRANDS` with 7 entries, and the 20 tokens in `marketAggregator.js`), and `\bjm\b` matches JM Bullion listings as Johnson Matthey while `/sunshine/` merges Sunshine Minting with Sunshine Mining.

**Evidence (2026-11-04, local Terapeak CSVs):**
- `Silver_Bar_1oz_Generic.csv`, monthly median sold price: $33 (2024-12), $66 (2025-12), $87 (2026-01), $100 (2026-04). The metal roughly tripled in under two years.
- `Silver_Bar_100oz_Generic.csv`: $3.1k (2024-12), $7.1k (2026-01), $8.6k (2026-02), then $747 (2026-03) and $600 (2026-04) from smaller bars mixed in.
- `PAMP_Suisse_1_oz_Gold_Bar.csv`: $4.3k to $5.0k by month, with one month at $1,040.
- Branded versus generic medians cannot be compared cleanly from the current datasets because of the contamination above and the time spread.
- Local spot history was not available in the H clone, so production history coverage is unverified. Sold-comp rows also carry Shipping, Condition, Format and Quantity Sold columns that are not used for bar pricing.

**Proposed approach:**
1. **Phase 1 -- one bar identity and one segmentation (Tier M).**
   - Resolve every bar request to `(metal, form, weight bucket, brand class)`. Brand class is `series` (maker and series), `brand` (maker only) or `generic` (no recognized maker). Bars and rounds are separate forms.
   - `generic` hard-excludes every recognized maker. `brand` hard-filters on maker. `series` hard-filters on maker and series. Fewer than three survivors returns no FMV with an explicit label rather than falling through silently.
   - The bar route and the general path share one builder; the route sets `barBrand` and `meltPerOz` and passes `barSeries` to `computeValuation`.
   - Fix `sizeMap` (add the missing sizes, remove the `|| 1` default, offer the sizes in the UI) and replace the `spotPrice > 500` cap test with a metal- and segment-based cap.
   - Narrow the `\bjm\b` and `sunshine` tokens; merge the two brand lists into one registry.
2. **Phase 2 -- spot-normalized comps (Tier L; formula change).**
   - For each comp compute `premium = (price + shipping) / (weight_oz * spotOnDate(sold date)) - 1`. Use a recency-weighted, outlier-trimmed median per segment.
   - `FMV = spot_today * weight * (1 + segment premium)`. Comps without a sold date, or dates outside history, fall back to today's behavior.
   - Fallback ladder, reported in the result: series comps, then brand comps, then generic comps of the same weight bucket, then the dealer premium range. A branded request never falls to generic without saying so.
   - Add weight-bucket validation of dataset rows (reject a "100 oz" row priced like a 10 oz bar).
3. **Phase 3 -- brand premium data and catalog (Tier M).**
   - A script writes `data/bar-premiums.json` with the median and spread of premium over spot per segment, with sample size and date range, and a brand-over-generic uplift figure. `dealerPremiums.js` consumes it for brand-specific ranges, including platinum and palladium.
   - Expand makers and series by priority: (1) Sunshine Minting, Asahi, PAMP Cast and Minted, Valcambi, Perth bars, Scottsdale data; (2) Argor-Heraeus, RCM, SilverTowne, OPM, Royal Mint, platinum and palladium bars; (3) vintage Engelhard, Johnson Matthey, Sunshine Mining, US Assay, legacy Swiss gold. Line names must be checked against live eBay sold titles before they are added.
   - Operator queue: add the new bar datasets by brand and weight (they enter the freshness report and the #330H fallback tiers like any other dataset).

**Decisions needed (maintainer):**
- Whether Phase 1 ships first as its own PR (it fixes live endpoint inconsistency independent of the spot work). Recommended.
- Historical spot: how far back production history reaches and, if it is shorter than the comp dates, which provider to use for a one-time backfill.
- Whether to keep the existing -5% / +40% / +100% clamp as a safety net during the rollout of Phase 2.

**Acceptance criteria:**
- The same bar request returns the same comp set and segment on `/api/bar-price`, `/api/price` and `/api/pricing-batch`.
- A generic request admits no comp that `detectBarBrands` recognizes; a brand-only request admits no other maker; a brand+series request admits no other series. Each case has a route-level test, not only a mocked-service test.
- `/api/bar-price` applies the melt floor and ceiling, and reports `pureOzt` correctly for every size in `sizeMap` and the UI. An unlisted size is rejected or parsed, never defaulted to 1 oz.
- Phase 2: with a fixture whose comps were sold at different spot prices, FMV tracks today's spot and the premium matches the per-comp normalization; comps without dates keep today's result; existing bullion tests in `computeValuation.test.js` still pass unchanged.
- The response names the segment used, the comp count, and any fallback step.
- Mutation-check the segment filters and the normalization before merge.

**Files (anticipated):** `src/routes/barPriceRoute.js`; `src/services/ebayService.js`; `src/services/valuationService.js`; `src/services/metalsHistoryService.js`; `src/services/marketAggregator.js`; `src/data/barSeries.js`; `src/data/dealerPremiums.js`; `src/utils/coinMetalProfile.js`; `public/index.html` (size options); `scripts/bar-pricing-health.js`; a new premium-data script; matching tests under `__tests__/` (`barPriceRoute`, `barSeries`, `computeValuation`, `ebayFetchSoldComps`, `dealerPremiums`, `metalsHistoryService`); `docs/ARCHITECTURE.md`, `docs/data-dictionary.md`, `docs/memory` pricing docs.

**Tier:** M for Phases 1 and 3; L for Phase 2 (valuation formula change affecting every bar FMV), with manual smoke on silver and gold bars across weights.

**Related:** #285W, #196, #187, #270W, #316H (contradictory weight keys), #330H (fallback tiers feed new bar datasets).

---

### ~~P0-A. MintMismatch Over-Filtering on Over-Mintmark Varieties [DONE]~~

Fixed in `a1e02ca` (May 1). Uses `matchAll` + over-mintmark detection (`O/S`, `O over S`). 1882-S Morgan: $74.85 -> $133.21.

---

### ~~P0-B. Batch Route Missing Year in Keywords [DONE]~~

Fixed in `a1e02ca` (May 1). `pricingBatchRoute.js` now passes year/mint into `buildKeywords`. Gold Libertad: $18.74 -> $104.14.

---

### ~~P1-A. Gold Libertad Pipeline Leak -- 99% Attrition [DONE]~~

Fixed May 6. Two changes:
- `buildKeywords` adds `-silver` exclusion for gold queries (and `-gold` for silver) to reduce wrong-metal eBay results
- `meltFloor` filter now uses historical spot price at comp's sale date (via `metalsHistoryService.getSpotOnDate()`) instead of today's spot, preventing false-positive removal of older comps when metals have rallied
- Files: `ebayService.js`, `metalsHistoryService.js`

---

### ~~P1-B. 2024 Krugerrand 1oz -- 93% Weight Attrition [DONE]~~

Fixed May 6 (same metal-exclusion + historical meltFloor changes as #171). Remaining thinness is data quality in the CSV (mixed weights from Terapeak scrape).

---

### ~~#180. AGE Type 1 vs Type 2 Variant Disambiguation [DONE]~~

Fixed May 6:
- `parseDescription()` detects "Type 1" / "Type 2" in query text, sets `result.label`
- Parsed label flows into `validLabel` in both routes (user-explicit label takes priority)
- `buildKeywords` appends Type token to eBay search
- New `typeMismatch` hard filter in `applyFilters` removes comps with the wrong type
- Files: `pcgsService.js`, `ebayService.js`, `priceRoute.js`, `pricingBatchRoute.js`

---

### ~~P1. LowRelevance Over-Filtering on Empty-Title Terapeak Comps [WONTFIX]~~

Empty titles are already filtered at CSV import (`rowToComp` returns null). The `lowRelevance` gate (score < 20) only fires for truly irrelevant comps (multiple mismatches: wrong year + wrong series + wrong weight). High attrition on ASE/Krugerrand is caused by eBay's broad search returning off-topic results in the Terapeak dataset, not by the gate threshold. Survival rates (30/100 for ASE, 8/45 for Krugerrand) are adequate for FMV calculation.

---

### ~~#167. Graded Morgan Cross-Route FMV Divergence [DONE]~~

Added cross-route consistency tests for graded Morgan MS65 (no mint), Walking Liberty MS64 (no mint), and 30g Silver Panda. Tests verify Discovery and Batch routes produce consistent FMV within 25% tolerance.

**Merged:** PR #3 (May 12)

---

### ~~#166. lowRelevance Over-Filtering on 30g Pandas [DONE]~~

Added gram-based weight parsing to `parseDescription()` in `pcgsService.js`. "30g", "30 gram", "31.1g" now correctly convert to troy oz (÷ 31.1035). Matches existing gram handling in `detectWeightFromTitle`.

**Merged:** PR #3 (May 12)

---

### ~~#178. Gold Coins 95-99% Attrition in Mixed-Metal Datasets [DONE]~~

Fixed by #171: `buildKeywords()` adds `-silver` for gold queries / `-gold` for silver queries. `meltFloor` uses `getSpotOnDate()` for historical spot pricing. Long-term: gold-specific datasets (S5).

---

### ~~#181. 2025 ASE Cross-Route FMV Delta [DONE]~~

Resolved: recency half-life is centralized in `valuationService.js` (`halfLifeDays = isBullion ? 30 : 90`), not per-route. Both routes pass `isBullion` identically -- no configuration divergence possible.

---

### ~~#182. Proof Coin FMV Accuracy -- Slabbed Proof Classification Fix [DONE]~~

Fixed: `classifyGradeType()` now checks `PROOF_RE` when `conditionId=2000` (or `_certificationAspect` set). Slabbed proofs (e.g., PCGS PR69 DCAM) classified as `'proof'` instead of `'graded'`. Same logic applied in `terapeakService.classifyGradeType()`. 20 tests in `classifyGradeType.test.js`.

**Files:** `ebayService.js`, `terapeakService.js`, `__tests__/classifyGradeType.test.js`

---

### ~~#183. Designation-Aware Comp Scoring (DCAM/CAM) [DONE]~~

`scoreMatch()` now applies `+10` for designation match and `-15` for mismatch, gated on `expected.designation && userWantsProof`. Soft scoring preserves thin pools.

**Files:** `ebayService.js` (`scoreMatch`)

---

### ~~#184. Block Proof-to-BU Fallback in Pool Selection [DONE]~~

Fixed: Proof pool used regardless of comp count. 0 comps = null FMV with explanation. 1-2 comps = lowData flag. BU comps never mixed in. Proof intent detected from `opts.isProof` or userGrade prefix (PR/PF/Proof). 7 tests in `computeValuation.test.js`.

**Files:** `valuationService.js`, `__tests__/computeValuation.test.js`

---

### ~~#186. Bulk Lot Evaluator FMV Divergence from Price Discovery [DONE]~~

Fixed: `evaluateOneCoin()` in `bulkEvaluateService.js` now matches price discovery config -- `timeWindowDays: 180`, `maxPages: 3`, `usMinComps: 8` (3 for rolls). `expected.metal` is set explicitly from `parsed.metal || detectedMetal` before the `fetchSoldComps` call. All four divergences from the original table are resolved.

**Files:** `src/services/bulkEvaluateService.js` (`evaluateOneCoin`)

---

### ~~#202. Investigate Lot Evaluator Batch: Silver Libertad 1 oz (1985-2024) [DIAGNOSTIC SCRIPT SHIPPED]~~

**Problem:** A specific Silver Libertad batch submitted to Lot Evaluator needs investigation for pricing consistency, comp utilization, and potential attrition/filtering anomalies.

**Batch under investigation (13 coins):**
- Silver Libertad 1 oz	1985
- Silver Libertad 1 oz	1993
- Silver Libertad 1 oz	1993
- Silver Libertad 1 oz	2004
- Silver Libertad 1 oz	2004
- Silver Libertad 1 oz	2009
- Silver Libertad 1 oz	2009
- Silver Libertad 1 oz	2011
- Silver Libertad 1 oz	2014
- Silver Libertad 1 oz	2014
- Silver Libertad 1 oz	2016
- Silver Libertad 1 oz	2020
- Silver Libertad 1 oz	2024

**Investigation scope:**
1. Re-run this exact batch through `/api/bulk-evaluate` and capture per-row FMV, confidence, and comp counts.
2. Compare each year against single-coin `/api/price` output using equivalent inputs.
3. Review filter attrition breakdown (`metalMismatch`, `lowRelevance`, `meltFloor`, etc.) for years with thin comps or large FMV deltas.
4. Confirm duplicate years (1993, 2004, 2009, 2014) return stable per-coin outputs and only differ by lot-level discounting logic.

**Expected outcome:**
- Document whether divergence is route config drift, data freshness/thinness, or a regression in batch path normalization/filtering.

**Files:** `src/services/bulkEvaluateService.js`, `src/routes/bulkEvaluateRoute.js`, `src/services/ebayService.js`, `src/services/valuationService.js`

**Status notes:** Added May 26, 2026 per user-reported Lot Evaluator batch. Diagnostic script shipped at `scripts/investigate-libertad-batch.js` — re-runs the 13-coin batch via `/api/price`, cross-checks each row against the dealer-premium band from #196, surfaces low-data/thin-comp/high-attrition rows, and flags duplicate-query FMV instability (>5% spread). Run with the server up: `node scripts/investigate-libertad-batch.js [--out cache/libertad-202.json]`. Findings will be appended when the script is executed against a live server.

---

### #233. Tier B Audience Gating -- Competitive Weighting Math [P3 -- DEFERRED]

**Problem:** #232 (Tier A) sanitized licensed dollar amounts (Greysheet/CPG) and source-brand attribution in public-facing valuation `explanation` text. Tier B covers *internal competitive weighting math* that still leaks today: dynamic grade-weight curves (#51), sliding buy spread tiers (#52), low-pop confidence penalty thresholds (#50), Greysheet blend weight schedule (5%/10%/15%/20% by comp count), and recency half-life constants. These reveal our proprietary scoring approach to scrapers/competitors.

**Why deferred:** Stripping them entirely would gut the explainability the UI relies on; need a design pass on a "summary-only" mode that preserves *narrative* (e.g. "high-comp count → minimal wholesale anchor") without exposing exact thresholds. Likely a follow-on to #232 once we observe what admins vs anonymous users actually need.

**Files (when picked up):** `src/services/valuationService.js`, plus any UI tooltip that currently surfaces these numbers.

---

### ~~#243. Terapeak Source-Label Redaction for Non-Admin Responses [SECURITY -- P1 -- DONE]~~

**Status (DONE):** Shipped on branch `fix/redact-terapeak-public`. Option A scope: rewrite `_source: "terapeak"` -> `"ebay-sold"` (and `source: "terapeak"` -> `"ebay-sold"` in `/api/coin-history`) for non-admin callers. Admins (JWT `isAdmin === true` or `x-api-key: ADMIN_API_KEY`) still see the real label for dealer/debug tooling.

**Problem (resolved):** Audit of an anonymous `POST /api/price` for `1882-S Morgan Silver Dollar` showed every entry in `ebay.us.comps[]` shipping `_source: "terapeak"` -- a provenance label that advertises our use of licensed eBay Seller Hub Research data. Across ~4,800 cached datasets this label was leaking on every public price request, every batch (`/api/pricing-batch`), every bulk-evaluate SSE/poll, every history chart, and every bar-price call.

**Fix:** New utility `src/utils/redactForPublic.js` (`redactCompsForPublic(response, isAdmin)`) wired into the response path of: `priceRoute`, `barPriceRoute`, `pricingBatchRoute`, `bulkEvaluateRoute` (SSE replay + GET poll + `_runJob` per-coin emit), and `coinHistoryRoute` (top-level `source` field). The utility shallow-clones `ebay.us`/`ebay.global` and each rewritten comp so the upstream `ebayService` TTL cache and `terapeakService` in-memory dataset cache are never mutated -- regression-tested explicitly (anon call followed by admin call still returns the real `"terapeak"` label to admin).

**Trade-offs accepted:**
- Public UI's `c._source === 'terapeak'` branch in `public/index.html` (lines 3389, 3597) becomes a no-op for anon viewers -- they see uniform "SOLD" badges instead of the distinct "TERAPEAK" badge. Admins still see the badge. Intentional.
- This is a label-only redaction. `itemId`, `url`, `title`, `totalUsd`, `soldDate` etc. are still shipped. If compliance ever escalates, two escalation paths are pre-scoped: **Option B** -- strip `itemId` + `url` from non-admin comps (lose deep-links but keep tabular comp data); **Option C** -- strip `comps[]` entirely for non-admin, return only aggregated `stats` (most defensible, biggest UX hit).

**Files:** `src/utils/redactForPublic.js` (new), `src/routes/priceRoute.js`, `src/routes/barPriceRoute.js`, `src/routes/pricingBatchRoute.js`, `src/routes/bulkEvaluateRoute.js`, `src/routes/coinHistoryRoute.js`, `__tests__/redactForPublic.test.js` (new, 11 cases incl. cache-poisoning regression), `__tests__/coinHistoryRoute.test.js` (assertion updated).

---

### #244. Reverse-Proof Morgan Dollar Pipeline-Leak [P2 -- TRIAGE] -- DONE 2026-06-04

**Status:** Telemetry gap fixed on `fix/244-prefilter-telemetry`. Root cause was the Terapeak pre-filter path in `ebayService.js` (lines ~1373-1407) -- the grade-pool split and time-window narrowing dropped comps without incrementing any `removed.*` bucket. Added `preFilterRemoved = { prefilterPoolSize, prefilterStrikeSplit, prefilterTimeWindow }` (provenance-neutral key names, see review item 3), hoisted to function scope so partial-seed paths (Finding/Browse supplement) preserve it through downstream `usResult` rebuilds. Added a runtime `console.warn('[telemetry-leak]')` guard that fires when `reportedTotal + tolerance < droppedTotal` (catches both fully-silent AND partial-attribution gaps). `pricing-health-full.js` now prints the top non-zero `removed.*` bucket per RED issue with a stable tie-break. Test coverage: 5 new cases in `__tests__/ebayFetchSoldComps.test.js` (strike-split, zero-drop sanity, time-window, partial-seed path, guard no-fire). Schema-safe: `priceResponse.schema.js` has `additionalProperties: true`.

**Follow-up:** The underlying data-quality issue (2023 Reverse Proof Morgan dataset is contaminated with regular Proof/BU comps that get correctly rejected) is tracked separately -- the 200 drops are now visible as `prefilterStrikeSplit=N` and represent CORRECT REJECTIONS, not a bug in the filter. Open as a fresh backlog entry if intake-side cleanup is wanted (no ID reserved -- see #252 / #253 for the related findings that emerged from the post-merge Maple pricing-health run).

**Original problem:** Pricing health full-run on 100 Morgans (`cache/health-morgan-100.json`) flagged `2023 Reverse Proof Morgan Silver Dollar` RED: 205 Terapeak rows enter the discovery pipeline but only 3 US comps survive (98.5% attrition) with `discovery.removed.*` ALL reporting 0. The filter that's killing the comps was silently dropping them without reporting to the `removed` telemetry buckets.

**Repro:** `ADMIN_API_KEY="$(grep '^ADMIN_API_KEY' .env | cut -d= -f2-)" node scripts/pricing-health-full.js --full --filter "Morgan" --limit 100 --min 10 --out cache/health-morgan-100.json` then inspect the RED row.

**Files:** `src/services/ebayService.js`, `scripts/pricing-health-full.js`, `__tests__/ebayFetchSoldComps.test.js`.

---

### #245. Freshness Triage Safeguards Not Firing [P1 -- DATA-QUALITY] -- DONE 2026-06-02

**Status:** Resolved via 5 commits on `fix/freshness-safeguards-245`. All 4 fixes (A/B/C/D) landed + a Fix C.1 patch for a corruption bug in the backfill script. Verified end-to-end: initial-fetch 171→40, dormant 0→473, evidence-low-vol 196→54 (numbers settle after Fix C applied 255 historical noDataCount stamps). 89/89 suites pass, 3164 tests.

**Problem (original):** Freshness triage keeps recommending scrapes for coins that should be excluded by existing safeguards (dormancy, low-volume evidence, recently-empty refresh). Diagnostic on `data/terapeak-meta.json` (4,812 entries) on 2026-06-02 confirms multiple chain breaks:

| Bug | Hard-number evidence |
|-----|---------------------|
| **B1. Dormancy never fires** | `0 / 4,812` entries have `noDataCount > 0`. Logs show **485 "NO EXPORT (no results)" hits in last 30 days** -- ALL went unrecorded. `shouldSkipRefresh()` gates on `noDataCount >= 2`, so dormancy is dead code. |
| **B2. Classifier ignores `identifiers` block** | `196` entries have `identifiers.is_low_volume_candidate=true` + `identifier_confidence='High'` (built by `build-evidence-index.js`); `freshnessClassifier.js` never reads them. `84` of the `171` P0 initial-fetch queue and `4` of the `1,313` P1 refresh queue are known-low-vol-High but still queued. |
| **B3. 421 evidence-only orphans** | 421 entries have ONLY the `identifiers` block (no `page1At`, `compCount`, `refreshCount`). Classifier sees `marketDepth='untested'` → permanently queued for initial-fetch. |
| **B4. `refreshCount` only counts successes** | Entries scraped and returned empty get `page1At` stamped but `refreshCount` stays 0, `compCount` stays `null`. The `recently-confirmed-stale` guard requires `marketDepth='viable'`, so empty scrapes get no protection and cycle back into the queue every report. |

**Root cause of B1:** Python `_report_no_data()` only fires on the "NO EXPORT (no results or button not found)" branch and is wrapped in `try/except: pass`. When the export button DOES appear but returns 0 rows, the script uploads an empty CSV which stamps `page1At` and skips the no-data signal entirely. POST failures are silent.

**Why it matters:** Wasted aggregation runs on known-dud datasets. ~485 untracked no-data events in last 30 days; ~196 high-confidence low-vol candidates re-queued every refresh; 421 entries permanently stuck in `initial-fetch`. After fixes, the actionable queue is projected to drop from `2,477` to roughly `800-1,200` (~50-65% reduction).

**Fix order (separate small commits, each testable):**
1. **Fix A** -- `freshnessClassifier.js` reads `identifiers`. When `is_low_volume_candidate=true && confidence='High'`, treat as `confirmed-thin` (skip initial-fetch + refresh). ~30 LOC + classifier tests. Projected drainage: 88 queue items immediately.
2. **Fix B** -- `terapeakService.importComps()` auto-stamps `noDataCount++` + `noDataAt` when `comps.length === 0`. Stops relying on Python's optional POST. ~10 LOC + unit test.
3. **Fix C** -- `scripts/backfill-no-data.js` (new): parse `cache/terapeak_*.log` for "NO EXPORT" hits since 2026-04-01, stamp historical `noDataCount` + `noDataAt`. One-shot; activates B1's safeguard retroactively for ~485 documented events.
4. **Fix D** -- Split `refreshCount` (successes) from `attemptCount` (all tries). Extend `recently-confirmed-stale` guard to gate on either when `compCount === 0` after an attempt. Small schema migration + meta sidecar update.

**Verification:** After all four fixes + re-run `generate-freshness-report.js`, the `1990 Great Britain 1oz Gold Britannia` / `1968 South Africa 1oz Gold Krugerrand` family should move from `initial-fetch` to `dormant` / `confirmed-thin`. Re-running the diagnostic in `/tmp/diag-phase1.js` should show `noDataCount > 0` for ~200+ entries.

**Files:**
- MOD `src/services/freshnessClassifier.js` (A, D)
- MOD `src/services/terapeakService.js` (B, D)
- NEW `scripts/backfill-no-data.js` (C)
- NEW `__tests__/freshnessClassifierIdentifiers.test.js` (A)
- NEW `__tests__/terapeakServiceNoDataStamp.test.js` (B)
- MOD `__tests__/freshnessClassifier.test.js` (D regression)

**Out of scope (separate item #246):** dataset-key deduplication across naming variants (`"south africa 1oz gold krugerrand"` vs `"gold krugerrand 1oz"`). That mutates `terapeak-meta.json` and needs its own approval gate.

---

### #246. Dataset-Key Duplication Across Naming Variants [P2 -- DATA-QUALITY] -- DONE 2026-06-03

**Status (2026-06-03):** Complete. Meta sidecar deduped (PR #95) and Cosmos cleaned up (operator run via PR #97). 0 / 146 loser docs remaining in `terapeak-sold` after the migration. App Service stopped during the window and restarted clean.

| PR | Merged | Scope |
|---|---|---|
| #90 | yes | Phase 1 audit (`scripts/audit-duplicate-keys.js`, read-only) |
| #91 | yes | PR A -- canonicalize 133 `.meta` files + Python placeholder script (preventive; no runtime data touched) |
| #92 | yes | PR B' -- `_mergeAggregationMeta` hydration helper (fixes latent first-wins bug in `loadMetaSidecar` / `hydrateMetaFromCosmos`) |
| #93 | yes | PR C -- `scripts/merge-duplicate-keys.js` (dry-run + `--apply` + `--migrate-cosmos`) |
| #95 | yes (2026-06-02) | Operator run, meta-only: `--apply` against `data/terapeak-meta.json`. 4,812 -> 4,666 keys. 146 losers archived to `data/archive/terapeak-meta-orphans-2026-06-02T20-37-59-494Z.json`. Cosmos NOT touched. |
| #96 | yes (2026-06-02) | `scripts/export-cosmos-terapeak-sold.js` -- pre-migration safety dump (107MB rollback artifact). |
| #97 | yes (2026-06-02) | `--from-archive` flag for Cosmos-only follow-up + S1 fix for `applyCosmosMigration` partition-key bug (was passing sanitized id as both id and pk; `terapeak-sold` pk is `/searchTerm`, the raw key). |

**Cosmos migration results (2026-06-03T00:05:48Z, run from this codespace via `az`-resolved creds):**

| Metric | Predicted | Actual |
|---|---|---|
| Loser deletes | 101 | **101** |
| Losers missing (already absent) | 45 | **45** |
| Winner upserts | up to 144 | **99** (45 skipped where `didChange=false`) |
| Comps merged into winners | up to 2,317 | **643** (rest dedup'd against existing winner comps) |
| Errors | 0 | **0** |

Post-migration verification probe: 0 / 146 losers present in Cosmos; 101 / 43 winners present-vs-absent (the 43 absent are local-meta-only entries with no losers in Cosmos and no comps to migrate -- meta sidecar already has them from PR #95). App Service stopped before apply, restarted after, HTTP 200 confirmed.

**Runbook for future similar operations:**

```bash
# 1. Stop App Service to prevent write-through races
az webapp stop --name coinpricefinder --resource-group CoinPriceFinder_group-82d5

# 2. Resolve Cosmos creds from Azure
export COSMOS_ENDPOINT="$(az cosmosdb show --name coinpricefinder-cosmos --resource-group CoinPriceFinder_group-82d5 --query documentEndpoint -o tsv)"
export COSMOS_KEY="$(az cosmosdb keys list --name coinpricefinder-cosmos --resource-group CoinPriceFinder_group-82d5 --query primaryMasterKey -o tsv)"
export COSMOS_DB="coinprice"

# 3. Take fresh dump (rollback artifact) + persistent off-tree backup
node scripts/export-cosmos-terapeak-sold.js
ROLLBACK_DUMP=$(ls -t data/archive/cosmos-terapeak-sold-*.json | head -1)
cp "$ROLLBACK_DUMP" ~/cpf-rollback-$(date -u +%Y%m%dT%H%M%SZ).json   # survives codespace rebuild (~/ is persisted; /tmp/ is not)

# 4. Bind the orphans archive once (latest from PR #95-era run, or rerun the planner first)
ORPHANS_ARCHIVE=$(ls -t data/archive/terapeak-meta-orphans-*.json | head -1)

# 5. Dry-run (--verbose for full group list) -- probe will show real Cosmos scope
node scripts/merge-duplicate-keys.js --from-archive="$ORPHANS_ARCHIVE" --verbose

# 6. Apply (after operator eyeball-review of #5)
node scripts/merge-duplicate-keys.js --from-archive="$ORPHANS_ARCHIVE" --apply --migrate-cosmos

# 7. Re-probe to verify 0/N losers present
node scripts/merge-duplicate-keys.js --from-archive="$ORPHANS_ARCHIVE"

# 8. Restart App Service
az webapp start --name coinpricefinder --resource-group CoinPriceFinder_group-82d5
```

Rollback if `--migrate-cosmos` goes wrong: re-upsert every doc from `$ROLLBACK_DUMP` (or the `~/cpf-rollback-*.json` copy) back into the `terapeak-sold` container (one-off script, not pre-built; the export is full-fidelity including `_etag`).

**Phase 1 complete.** `scripts/audit-duplicate-keys.js` shipped (read-only) with regression coverage in `__tests__/auditDuplicateKeys.test.js`. Audit output committed at `docs/reports/duplicate-keys-report.json` for review.

**Phase 1 findings (against `data/terapeak-meta.json` post-#245, 4,812 keys):**
- 144 duplicate groups (290 keys total)
- **30 mixed-class groups** (one form populated, another empty) -- HIGH PRIORITY
- 85 all-populated groups (merge candidates)
- 29 all-empty groups (low priority)
- Largest delta: 223 comps fragmented between `"2025 perth lunar snake 1oz silver"` (223 comps) and `"perth lunar 2025 snake silver 1oz"` (0 comps)

Numbers are more conservative than the spec's "620/1,242" estimate because phase-1 deepCanonical applies only a high-precision alias map (country aliases + ounce normalization + token sort). Phase 2 normalizeSearchKey extension can widen the net.

**Phase A complete (PR A, 2026-06-02): source cleanup.** Investigation during phase 2 design revealed the root cause is NOT a missing normalizer feature -- it's that two placeholder scripts (`scripts/create_placeholders.py` and `scripts/generateAllCoinData.js`) emit different search-term conventions for the same coin:
- `create_placeholders.py` wrote `"1990 Great Britain 1 oz Gold Britannia"` (long-form, spaced ounce) into `.meta` files.
- CSV filenames used `"1990_British_Gold_Britannia_1oz.csv"` (short-form, collapsed ounce).
- Result: every Britannia and Krugerrand year had two cache keys -- one from each convention -- and historical scrape runs over time populated both intermittently, producing the fragmentation visible in the audit report.

PR A is a *preventive* fix: it rewrites 133 `.meta` files to match the CSV filename convention (`British` / `Gold Krugerrand 1oz`) and updates `create_placeholders.py` so future placeholder runs are canonical. It does NOT touch `data/terapeak-meta.json` (the historical cache) or Cosmos -- the existing duplicates persist until a separate cleanup PR (PR C). PR A guarantees that re-importing the affected CSVs going forward will write to the canonical key form instead of re-creating the long-form duplicate.

**Investigation summary (in support of PR A):**
- Britannia: 78 cache keys with `great britain` form, 78 with `british` form -- same data, two keys.
- Krugerrand: 103 with `south africa` prefix, 73 without -- same data, two keys.
- Panda / Maple Leaf / Philharmonic also have country-vs-demonym splits (~700 keys), but the audit showed 0 / 0 / 3 mixed-class years respectively -- the forms exist in parallel but are not fragmenting data. Out of scope for PR A.
- PCGS service does NOT touch search-term strings (it works with cert numbers / grade codes) -- this is purely a Terapeak-scrape-pipeline issue.

**PR B (deferred -- needs decision):** Extend `normalizeSearchKey()` with alias rules (`great britain` -> `british`, `south africa` strip for Krugerrand, `one ounce` -> `1oz`) to defensively collapse any *historical* search terms that still come in long-form (e.g. from old log replays in `build-evidence-index.js`). Also fix `loadCosmosHydration()` to merge comps arrays when two docs collapse to the same key (currently last-write-wins drops the first doc's comps in memory).

**PR C (deferred -- needs decision):** Extend `scripts/prune-ghost-keys.js` with (1) archive write to `data/archive/terapeak-meta-orphans-YYYYMMDD.json` before delete, (2) `--migrate-cosmos` flag to dedup Cosmos docs whose `id` derives from a stale key form. Run after PR B is live in prod.

**Phases 2-4 still open.** See the original plan below.

**Problem:** `data/terapeak-meta.json` has **620 duplicate groups (1,242 keys)** that represent the same coin under two or more naming forms. **106 of those groups have a mix of populated + empty entries** -- so the same coin was scraped twice into different keys, and one form returned data while the other silently dropped its 0-row "result."

**Examples (from 2026-06-02 freshness-report inspection):**

| Long form (0 comps) | Short form (has data) |
|---|---|
| `1996 South Africa 1oz Gold Krugerrand` | `1996 Gold Krugerrand 1oz` (1 comp) |
| `2006 South Africa 1oz Gold Krugerrand` | `2006 Gold Krugerrand 1oz` (5 comps) |
| `1990 Great Britain 1oz Gold Britannia` | `1990 British Gold Britannia 1oz` (1 comp) |
| `2018 Great Britain 1oz Gold Britannia` | `2018 British Silver Britannia 1oz` (62 comps) |

**Root cause:** `terapeakService.normalizeSearchKey()` doesn't collapse:
- country aliases (`south africa` ↔ ∅, `great britain` ↔ `british`, `royal mint` ↔ `royalmint`)
- ounce notation (`1oz` ↔ `1 oz` ↔ `one ounce`)
- word order (`gold krugerrand 1oz` ↔ `1oz gold krugerrand`)

**Why it matters:** Comp data is fragmented across keys -- valuation lookups miss data that exists under the alternative key. Refresh queues waste pulls re-scraping orphan keys. Adds noise to every dashboard.

**Plan (gated -- audit first, merge second):**
1. **Audit (read-only)** -- `scripts/audit-duplicate-keys.js` produces `docs/reports/duplicate-keys-report.json`: groups, suggested canonical form per group, comp-count delta, identifier confidence. Output reviewed before any write. **[DONE 2026-06-02]**
2. **Extend `normalizeSearchKey()`** -- add alias map (countries + series + ounce notation) + sorted-token canonicalization. Add unit tests for each alias rule before applying merges.
3. **Backfill merger (one-shot)** -- `scripts/merge-duplicate-keys.js` reads the audit report, merges comps into the canonical key, archives the orphan to `data/archive/terapeak-meta-orphans-YYYYMMDD.json`. Includes `--dry-run` flag.
4. **Cosmos write-through** -- migration must propagate to Cosmos `terapeak-sold` container or the orphans resurrect on next hydration.

**Risk:** Direct mutation of canonical data store. Mitigations: dry-run default, archived orphans, audit report committed before merger run, Cosmos backup taken first.

**Files:**
- NEW `scripts/audit-duplicate-keys.js` **[DONE]**
- NEW `__tests__/auditDuplicateKeys.test.js` **[DONE]**
- NEW `docs/reports/duplicate-keys-report.json` **[DONE]**
- NEW `scripts/merge-duplicate-keys.js`
- MOD `src/services/terapeakService.js` (`normalizeSearchKey` alias map)
- NEW `__tests__/normalizeSearchKey.test.js`

**Dependency:** Should be done AFTER #245 so the audit isn't polluted by entries that should be marked dormant first.

---

### #266H. Ship Phase 2 + Phase 3 of #246 -- normalizeSearchKey alias map + duplicate-key merger [P2 -- DATA-QUALITY] -- Phase 2 DONE 2026-06-18 (PR #155); Phase 3 script DONE 2026-06-18 (PR #157); live migration OPEN

**Status (2026-06-18):** Phase 2 shipped in PR #155. Phase 3 (one-shot merger script) remains OPEN -- see the Phase 3 block below.

**Phase 2 resolution (PR #155, merge commit `e7ca5bf`):**
- `normalizeSearchKey()` extended with country aliases (`mexican` <-> `mexico`, `chinese` <-> `china`, `american` <-> `usa` / `us` / `u.s.` / `united states`, `british` <-> `great britain` / `united kingdom`, `royalmint` <-> `royal mint`), decimal-fraction oz forms (`0.05`/`0.1`/`0.25`/`0.5 oz`), `one oz` / `troy oz` aliases, Krugerrand south-africa stripping, and deterministic sorted+deduped token canonicalization (alphabetical, `new Set(...)` dedupe).
- Formal grade hyphens are also canonicalized away (`MS-65` -> `ms65`) so the `lookupComps` grade-augmented key path actually matches.
- Lazy in-place migration on `loadStore()` via `_rekeyStoreInPlace` + `_mergeStoreEntries` -- legacy keys are rewritten to canonical form on first load, and collisions MERGE comps + aggregationMeta instead of last-write-wins. `loadMetaSidecar` now canonicalizes raw keys on read so a pre-Phase-2 sidecar cannot re-inject legacy stubs.
- New tests: `__tests__/normalizeSearchKey.test.js` (per-alias + golden duplicate-pair regression from `docs/reports/duplicate-keys-report.json`), `__tests__/rekeyStore.test.js` (migration fast-path identity, collision merge, fingerprint dedupe, defensive non-array `comps` guard), `__tests__/loadMetaSidecarCanonicalize.test.js` (legacy raw keys canonicalize on read).
- Full suite: 3981/3981 stable across 3 consecutive runs at fixup-commit verification; CI green at merge (test, CodeQL JS/TS, Python, Actions).
- Deep-review (`.github/skills/code-review/SKILL.md` framework) ran on PR #155 -- 4 S2-High findings + 3 S3-Medium + 2 S4-Low; all applied in fixup commit `694cb4f` before merge.

**Original problem statement (Phase 2 + Phase 3, retained for Phase 3 history):**

**Problem:** #246 shipped only Phase 1 (read-only audit). The PR B (`normalizeSearchKey` extension) and PR C (`scripts/merge-duplicate-keys.js --apply --migrate-cosmos`) phases were deferred. In the 12 days since the committed audit (2026-06-02), duplicate-key drift has continued and `data/terapeak-meta.json` is actively double-scraping a growing set of variant pairs.

**Evidence (re-running `node scripts/audit-duplicate-keys.js --top 1` against today's meta, 2026-06-15):**

| Metric | 2026-06-02 (committed) | 2026-06-15 (fresh) | Delta |
|---|---:|---:|---:|
| metaKeyCount | 4,812 | 5,115 | +303 |
| canonicalGroupCount | 4,666 | 4,948 | +282 |
| duplicateGroupCount | 144 | 165 | **+21** |
| duplicateKeyCount | 290 | 332 | +42 |
| mixed-populated-and-empty | 30 | 1 | -29 |
| **all-populated (both halves scraping)** | **85** | **164** | **+79** |
| all-empty | 29 | 0 | -29 |

The "all-populated" tier nearly doubled -- those are pairs where BOTH variants are actively returning comps to two separate keys, e.g.:

- `2025 perth lunar snake 1oz silver` (190c) vs `perth lunar 2025 snake silver 1oz` (0c)
- `2021 perth lunar ox 1oz silver` (256c) vs `perth lunar 2021 ox silver 1oz` (13c)
- `2024 perth lunar dragon 1oz silver` (174c) vs `perth lunar 2024 dragon silver 1oz` (4c)
- `perth lunar 2022 tiger silver half oz` (231c) vs `2022 perth lunar tiger half oz silver` (88c)
- `perth lunar 2023 rabbit silver 1oz` (305c) vs `2023 perth lunar rabbit 1oz silver` (168c)

Pattern is always token-order ambiguity (`<year> perth lunar <animal> <oz> <metal>` vs `perth lunar <year> <animal> <metal> <oz>`). Phase-1 audit catches these because it does token-sort + alias collapse internally, but the live ingest path through `normalizeSearchKey()` does not, so each variant remains its own key.

A second class of duplicates does NOT surface in the v1 audit because the alias map is too narrow. Example surfaced during the 2026-06-15 freshness triage:

- `2025 mexico half oz silver libertad` (102c, 126d stale) vs `2025 mexican silver libertad half oz` (107c, 126d stale)

Same coin, ~100 comps in each bucket, both very-stale, scheduled to be scraped again in the same P0 pass. The `mexican` <-> `mexico` country alias is not in v1.

**Goal:** Land the two deferred phases of #246 so new duplicates stop accumulating and the existing 165 groups merge into their canonical keys.

**Phase 2 -- `normalizeSearchKey()` extension (PR B):**
- Extend `src/services/terapeakService.js#normalizeSearchKey()` (and any other call sites) with an alias map covering at minimum:
  - Country aliases: `mexican` <-> `mexico`, `chinese` <-> `china`, `american` <-> `usa` / `us`, `british` <-> `great britain`, `royalmint` <-> `royal mint`, drop bare `south africa` for Krugerrand entries.
  - Ounce notation: `half oz` <-> `0.5 oz` <-> `1/2 oz`, `quarter oz` <-> `0.25 oz` <-> `1/4 oz`, `tenth oz` <-> `0.1 oz` <-> `1/10 oz`, `twentieth oz` <-> `0.05 oz` <-> `1/20 oz`, `one ounce` <-> `1oz`.
  - Sorted-token canonicalization: after alias substitution, sort the remaining tokens deterministically so `<year> perth lunar <animal> <metal> <oz>` and `perth lunar <year> <animal> <oz> <metal>` collapse to the same key.
- Fix `loadCosmosHydration()` last-write-wins drop: when two source docs canonicalize to the same key, MERGE comps arrays (dedupe by item id) instead of overwriting.
- Add `__tests__/normalizeSearchKey.test.js` with one test per alias rule plus golden-input regression cases drawn from the top 20 duplicate groups in `docs/reports/duplicate-keys-report.json`.

**Phase 3 -- one-shot merger (PR C):**
- Build `scripts/merge-duplicate-keys.js` that reads `docs/reports/duplicate-keys-report.json` and for each group:
  1. Picks the canonical key (the report's `suggestedCanonicalKey`).
  2. Merges all member comps into the canonical entry (`compCount` recomputed from the deduped union, `refreshCount` summed, `lastRefreshAt` = max, `noDataCount` summed, identifiers from the highest-confidence member).
  3. Renames orphan CSVs under `data/terapeak/` to point at the canonical filename (or archives them if the canonical already has a CSV with newer mtime).
  4. Archives the pre-merge state to `data/archive/terapeak-meta-orphans-YYYYMMDD.json` for rollback.
- Flags: `--dry-run` (default), `--apply`, `--migrate-cosmos` (also writes the merge through to the Cosmos `terapeak-sold` container), `--from-archive=PATH` (rerun against a previously-archived orphan set), `--verbose`.
- Take a Cosmos backup before any `--apply --migrate-cosmos` run (documented in the PR description; not automated in the script).

**Acceptance criteria:**
- After Phase 2 ships, a fresh run of `node scripts/audit-duplicate-keys.js` against an unchanged meta file produces a strictly-shrinking or equal duplicate count over time -- new ingests stop creating fresh variants.
- After Phase 2 + Phase 3 ship (in that order), the audit report shows `duplicateGroupCount: 0` for the alias categories covered by the new map. Residual duplicates are limited to genuinely-different coins that happen to share a canonical-form collision (flagged for manual review).
- The 5 example pairs above (4 Perth Lunar token-order pairs + the Mexican Libertad half-oz pair) all merge cleanly in `--dry-run`, with the report showing the expected canonical key and merged `compCount`.
- Cosmos query for any merged key returns the unioned comps (no comp lost to last-write-wins).
- Cross-route consistency check (`@pricing-health`) on any merged coin returns the same FMV from `/api/price`, `/api/pricing-batch`, `/api/bulk-evaluate`, and `/api/market/ebay`.
- The two existing #246-Phase-1 tests in `__tests__/auditDuplicateKeys.test.js` continue to pass.
- Server smoke: `npm test` zero failures; freshness report still generates without errors.

**Files:**
- MOD `src/services/terapeakService.js` (`normalizeSearchKey` alias map + sorted-token canonicalization)
- MOD `src/services/<wherever loadCosmosHydration lives>` (merge instead of overwrite on key collision)
- NEW `__tests__/normalizeSearchKey.test.js`
- NEW `scripts/merge-duplicate-keys.js`
- NEW `__tests__/mergeDuplicateKeysSmoke.test.js` (dry-run shape + no-mutation safety)
- MOD `docs/BACKLOG.md` (close out #246 fully once both phases ship)

**Risk:**
- Direct mutation of `data/terapeak-meta.json` and Cosmos. Mitigation: `--dry-run` default, archived orphans, audit-report-pinned source of truth, manual Cosmos backup before `--apply --migrate-cosmos`, separate PRs for Phase 2 vs Phase 3.
- `normalizeSearchKey()` change may shift live cache hit/miss patterns. Mitigation: ship Phase 2 first, observe one freshness pass, then run Phase 3.

**Dependency:** Picks up exactly where #246 left off. No new prerequisites. Recommended to land BEFORE the next bulk Terapeak refresh pass so the merger sees a quiescent meta file.

**Status notes:** Filed from the H machine during the 2026-06-15 freshness-triage session. Highest-leverage data-quality item currently open -- estimated 332 keys collapse to ~165 (saving ~165 redundant scrape slots per refresh cycle) plus prevention of further drift. See also: `docs/reports/duplicate-keys-report.json` for the full list of candidate groups.

---

### #267H. `lookupComps` returns empty parallel-key dataset over populated one [P1 -- BUG] -- DONE 2026-06-15

**Problem:** Production Azure valuation for `2010 Perth Mint Lunar Tiger Series II in 1/2 oz` returned `compCount: 0`, `method: bullion-spot-premium`, `confidence: 0`, `lowData: true` despite 21 verified sold comps existing on disk under a parallel storage key.

**Root cause:** Azure's Terapeak store contains two entries for the same coin keyed differently by `normalizeSearchKey()`:
- `2010 lunar tiger half oz silver` -- 21 real sold comps (populated)
- `perth lunar 2010 tiger silver half oz` -- 0 comps (empty stub, created by an earlier aggregator run with a different search phrasing)

`lookupComps()` scored both candidates on token overlap alone. The empty stub shared more tokens with the user's verbose query (`perth`, `lunar`, `2010`, `tiger`, `half`, `oz`, `silver`) and won the fuzzy match, returning 0 comps. The pipeline then fell back to bullion-spot-premium with live active-listing prices, yielding a useless valuation.

**Verified on Azure (2026-06-15):**
```
GET /api/terapeak/lookup?q=2010+Perth+Mint+Lunar+Tiger+Series+II+in+1/2+oz
  -> searchTerm=perth lunar 2010 tiger silver half oz, compCount=0
GET /api/terapeak/lookup?q=2010+Lunar+Tiger+Half+oz+Silver
  -> searchTerm=2010 lunar tiger half oz silver, compCount=21
```

**Fix (shipped):** In `src/services/terapeakService.js`, `lookupComps()` now skips datasets with zero comps:
- Exact-match branch: falls through to fuzzy when the matched dataset is empty.
- Fuzzy loop: `continue` at top of iteration if `(data.comps || []).length === 0`.

An empty dataset can never produce a useful match, so skipping outright is purely a behavioral win.

**Regression test:** `__tests__/terapeakEmptyDatasetSkip.test.js` (4 tests covering: populated wins over empty stub; empty-only store still returns null; exact-match path falls through on empty; populated exact match unchanged).

**Test results:** All 4 new tests pass. Full suite: 3,336 passing; 5 pre-existing failures unrelated to this change (`freshnessReportDeepPaginate`, `freshnessReportEvidenceGates`, `imageProxyRoute` SSRF allowlist) -- confirmed by re-running the same 3 suites without the fix applied.

**Relationship to #266H:** This is a tactical hotfix that mitigates the user-visible symptom of the underlying duplicate-key drift. #266H remains the structural fix -- merging the duplicate keys at the data layer so empty stubs never exist in the first place. After #266H ships, this empty-dataset skip becomes belt-and-suspenders defense rather than the only line of protection.

**Files:**
- MOD `src/services/terapeakService.js` (+16 lines: empty-dataset guard in exact-match + fuzzy loop)
- NEW `__tests__/terapeakEmptyDatasetSkip.test.js`

**Follow-up (open):** Audit Azure's actual store to scope how many other coins are affected. The `GET /api/terapeak/datasets` endpoint is admin-gated; needs a one-off audit run with admin auth to enumerate all `compCount=0` keys and check whether a populated parallel exists. If non-zero, log a one-shot cleanup that deletes the empty stubs (deferred until #266H is in flight, since #266H's merger handles them anyway).

---

### #268H. Randomize cpf-go loop-pass batch size to evade bot-detection patterning [P2 -- TOOLING / BOT-EVASION] -- DONE 2026-06-15

**Problem:** `scripts/cpf-go --loop` was running a perfectly constant batch size every pass -- default `--page1-batch=15` forwarded verbatim to `terapeak-export.py` -- producing a "fetch exactly 15 page-1 queries, sleep exactly N minutes, repeat" footprint. Bot-detection systems trivially fingerprint that periodicity even with otherwise-randomized cookies, viewport, mouse trajectories, and inter-action delays. The first thing a defender's volume model keys on is "predictable count per window." Surfaced during the 2026-06-15 local-scraper session ("didnt we add a randomizer, so that it didnt always grab 15, but somethign between 15 and 30?").

**Fix:** Per-pass batch-size jitter in `scripts/cpf-go`.
- New flags `--batch-min=N` (default 15) and `--batch-max=N` (default 30).
- Before each `./surface` invocation in the loop, pick `BATCH=$(shuf -i $MIN-$MAX -n 1)` and forward `--page1-batch "$BATCH"`.
- If the caller explicitly passed `--page1-batch`, the jitter is suppressed (caller intent wins). Detection: tracked via `USER_PASSED_PAGE1_BATCH` flag during the arg parse loop.
- Falls back to `$((MIN + RANDOM % span))` if `shuf` is missing (slight bias acceptable -- bot evasion only needs visible variability, not uniform distribution).
- Validates `MIN >= 1 && MAX >= MIN` and both are positive integers; fails loudly otherwise.
- Single-pass mode (no `--loop`) is unchanged -- the jitter only applies when looping.

**Behavior change:**
- Before: every pass scraped exactly 15 coins.
- After: each pass scrapes a different count in `[15..30]`, drawn fresh per pass.
- Logged per pass: `Pass N -- randomized --page1-batch=23 (range 15..30)`.

**Smoke tests (manual):**
- `bash -n scripts/cpf-go` -- syntax clean.
- 10x `shuf -i 15-30 -n 1` -- saw spread `27 27 30 25 20 22 26 19 28 22` (good distribution, no clustering).
- `cpf-go --batch-min=foo --batch-max=30` -- exits 1 with clear error message.
- `cpf-go --batch-min=30 --batch-max=10` -- exits 1 with clear error message.

**Files:**
- MOD `scripts/cpf-go` (+34 lines: new flag parsing, validation block, `pick_batch_size()` helper, loop body uses jittered size unless caller forced one).

**Why no unit test:** `cpf-go` is a thin orchestrator script; the random selection just shells out to `shuf` and the validation is checked by the smoke tests above. Adding a Bats harness for one script isn't worth the dependency.

**Related:** #265H (unified launcher / status -- this is a small incremental hardening of the existing launcher, doesn't depend on or block #265H).

---

### #269H. Meta-sync swallows local state on Azure POST failure -- HTTP 422 coins keep re-scraping forever [P1 -- DATA-QUALITY / SCRAPER] -- DONE 2026-06-16

**Problem:** When `terapeak-export.py` finishes a coin, it tries to POST the CSV to Azure (`/api/admin/terapeak/import`) AND sync the resulting canonical meta back into `data/terapeak-meta.json`. When the POST fails (HTTP 422 "No valid comps found in CSV", or HTML/auth-redirect from Azure), the local meta-sync logs:

```
[warn] meta sync returned non-JSON payload; keeping existing data/terapeak-meta.json
```

...and bails -- **without persisting the local in-memory state delta** (`lastFetchedAt`, `lastEmptyAt`, `noDataCount++`, `dormant=true`-on-2nd-strike). The next freshness pass therefore re-classifies the coin as stale and the scraper re-fetches it. Loop forever.

**Evidence (2026-06-15 local-scraper session):**

| Coin | Hit count this session | Outcome |
|---|---|---|
| `1997 American Gold Eagle Tenth oz` | 2 passes (412, 948) | HTTP 422, 3 rows, all skipped |
| `1989 China Twentieth Oz Gold Panda` | pre-restart session | HTTP 422, 2 rows, all skipped |
| `1982 Gold Krugerrand Quarter Oz` | post-restart pass 1 | HTTP 422, similar |

Meta inspection of `1997 American Gold Eagle Tenth oz` after 2 failures:

```
key:            1997 american gold eagle tenth oz
compCount:      20
lastFetchedAt:  None     <- never persisted
lastEmptyAt:    None     <- never persisted
noDataCount:    1        <- only 1 of 2 failures recorded
dormant:        False    <- should be True after 2 strikes
lastUpdated:    None
```

The scraper's in-flight stdout literally prints `(dormant: 2 consecutive empty attempts)` right next to the 2nd failure -- proving the dormant promotion is computed but never persisted.

**Impact:**
- Wasted scraper cycles re-fetching coins that will keep returning unparseable data.
- Bot-detection exposure (predictable re-pulls of the same key).
- Freshness telemetry shows misleading "P0 stale" entries that are actually broken.
- Empty-dataset fix from #267H gives stale entries free credit because their `lastFetchedAt` is `None` (the recently-confirmed-stale gate can't fire).

**Root cause (hypothesis -- to verify):** `scripts/terapeak-export.py` (or its caller `run-surface-freshness-loop.sh` meta-sync step) treats the Azure round-trip as the sole authoritative source for meta updates. When Azure returns non-JSON (HTML auth page) or HTTP error, the local-only path is short-circuited instead of falling back to writing local state.

**Historical proposed fix (superseded by `25a99162`; not current behavior):**

1. **Fail-open meta persistence:** If the Azure meta POST/GET fails, still write the local in-memory deltas (`lastFetchedAt`, `lastEmptyAt`, `noDataCount`, `dormant` flag) to `data/terapeak-meta.json` directly. Treat Azure as eventually-consistent, not authoritative.
2. **HTTP 422 = empty:** Any 422 from the Azure import endpoint should be treated as a confirmed-empty outcome for that coin. Bump `noDataCount`, set `lastEmptyAt`, promote to dormant after the 2nd strike -- same as a real "0 tables on page" empty.

Fix 2 is the narrow patch; Fix 1 is the structural one. Recommend doing both: Fix 2 short-term to unblock the current scraper, Fix 1 when there's time to test.

**Historical acceptance (superseded):**
- After 2 consecutive HTTP 422 outcomes for the same coin, the coin is marked dormant in `data/terapeak-meta.json` and excluded from subsequent freshness passes.
- `lastFetchedAt` is non-null for every coin the scraper has touched (regardless of Azure POST result).
- The 3 known-affected coins above stop appearing in new passes (or get explicitly dormant-promoted).
- Regression test in `__tests__/` exercises the meta-write path with a mocked Azure 422 response.

**Files (expected):**
- `scripts/terapeak-export.py` (meta-sync handler around HTTP 422 / non-JSON response)
- Possibly `scripts/run-surface-freshness-loop.sh` if the meta-sync invocation lives there
- New `__tests__/terapeakExportMetaPersistence.test.js` (or `.py` equivalent if the logic stays Python-side)

**Related:**
- #267H (empty-dataset skip in lookupComps) -- this issue means #267H's gate is bypassed for these specific stuck coins.
- #245 (freshness safeguards) -- the dormancy classifier works correctly; the bug is upstream of it, in the meta writer.
- The `meta sync returned non-JSON payload` warning has been present in logs for a while -- worth a one-shot audit to see how many coins have `lastFetchedAt=None` cluster-wide.

**Resolved 2026-06-16 (PR #132 -- wave-1/269h-import-422-self-heal), route behavior superseded 2026-06-25 (`25a99162`):** PR #132 initially added `_stampNoDataMeta` inside the zero-comp 422 route branch. The later correction removed that direct write. Current `/api/terapeak/import` and `/api/terapeak/import-text` behavior returns 422 without changing no-data or page-one metadata; the canonical exporter recognizes `No valid comps found` and separately calls `/api/terapeak/report-no-data`, preserving dormant convergence. Route regression coverage remains in `__tests__/terapeakImport422SelfHeal.test.js`.

---

### #271H. Followups from PR #132 deep review -- noDataCount cap, integration test, /report-no-data parity [P3 -- TECH-DEBT / TEST-HARDENING] -- DONE 2026-06-19 (PR #163)

**Origin:** Deep code review of PR #132 (#269H fix) surfaced four non-blocking quality issues that were deferred from the merge so Wave 1 could ship clean. Bundling here.

**Items:**

1. **Cap `noDataCount` at 5 in `_stampNoDataMeta`** (review finding M-1). The helper in `src/routes/terapeakRoute.js` currently does an unconditional `prevCount + 1`, while the existing `importComps` dormancy path caps at `NO_DATA_CAP = 5` (proved by `__tests__/terapeakServiceNoDataStamp.test.js` "noDataCount is capped at 5"). Functionally harmless above 5 but inconsistent. One-line change + one test case.

2. **End-to-end integration test joining route + classifier** (review finding M-2). The current proof of the first #269H acceptance bullet ("coin is marked dormant after 2 consecutive 422s and excluded from subsequent passes") is transitive: PR #132 tests assert `noDataCount=2`, separate classifier tests assert `noDataCount>=2 + recent noDataAt -> isDormant -> shouldSkipRefresh skip=true`. Add one test (`__tests__/terapeakImport422DormancyIntegration.test.js`) that posts two 422s with the real `terapeakService` against a temp store, then calls `freshnessClassifier.classify` and `shouldSkipRefresh` on the resulting meta and asserts `isDormant: true` and `{ skip: true, reason: 'dormant' }`. ~30 lines.

3. **Wrap `/report-no-data` `updateDatasetMeta` in try/catch** (review finding m-1). The prior-art handler at `src/routes/terapeakRoute.js:405` does NOT wrap its `updateDatasetMeta` call -- if the meta-write throws, the route returns 500. Should mirror the throw-safety pattern from `_stampNoDataMeta` and return 200 (or 500-with-context) instead of leaking the storage error to the python client. One try/catch + one test case.

4. **`/report-no-data` regression test** (review finding m-2). The endpoint has zero test coverage today. Add `__tests__/terapeakReportNoDataRoute.test.js` with 4 cases: 400 on missing searchTerm, 200 + meta-write on new dataset, 200 + increment on existing entry with noDataCount=1, payload shape unchanged. Reuses the mock pattern from `__tests__/terapeakImport422SelfHeal.test.js`. ~50 lines.

**Acceptance:**
- Items 1 + 3 land as code changes in `src/routes/terapeakRoute.js`.
- Items 2 + 4 land as new test files.
- `npm test` passes with all 4 changes applied.
- No regression in the 10 cases already shipped in `__tests__/terapeakImport422SelfHeal.test.js`.
- Pre-existing failing suites (`freshnessReport`, `freshnessReportDeepPaginate`, `imageProxyRoute`) remain out of scope -- track separately.

**Files (expected):**
- MOD `src/routes/terapeakRoute.js` (cap + try/catch)
- NEW `__tests__/terapeakImport422DormancyIntegration.test.js`
- NEW `__tests__/terapeakReportNoDataRoute.test.js`
- MOD `__tests__/terapeakImport422SelfHeal.test.js` (one extra case for the cap)

**Sizing:** ~150 lines total. Could ride along with Wave 2 (silent-drift suite) or Wave 3, or land as a quick standalone PR between waves.

**Related:**
- #269H (parent fix) -- now closed.
- Wave 2 / Wave 3 of the senior-QA test plan -- these followups should not block the silent-drift suite.

---

### #273H. `auditDuplicateKeys` <-> `identifierPersistence` jest-worker race on `data/terapeak-meta.json` [P2 -- TEST-INFRA / CI-FLAKE] -- DONE 2026-06-18 (PR #153)

**Resolution (PR #153, merge commit `f8ce824`):** Shipped fix #1 from the options list (preferred). Added a `_resolveMetaSidecarPath()` hook in `src/services/terapeakService.js` (`process.env.META_PATH || path.join(__dirname, '../../data/terapeak-meta.json')`) and the same env hook on `scripts/generate-freshness-report.js`. New `__tests__/setup/meta-path.js` jest `setupFiles` entry creates a per-worker tmpdir, seeds it with the real meta file, and points `process.env.META_PATH` at the tmp copy. `__tests__/freshnessReport*.test.js` updated to pass `env: process.env` explicitly to `execFileSync` (jest sandboxes `process.env`, so child processes do NOT inherit `setupFiles` mutations by default). `__tests__/identifierPersistence.test.js` prefers `process.env.META_PATH` for its direct writes. `package.json` registers the setup hook and ignores `__tests__/setup/` from test discovery. `__tests__/auditDuplicateKeys.test.js` and `scripts/audit-duplicate-keys.js` were intentionally left untouched -- both stay pointed at the real repo path as the canary. Verification at merge: targeted META suites (9 files, 154 tests) x20 with `--maxWorkers=auto` -> 20/20 green; full suite 3x back-to-back -> 3923/3923 each; `data/terapeak-meta.json` sha256 unchanged before vs after each full run.

**Origin:** Three Dependabot PRs in a row (#123 eslint, #134 Wave 2 Batch G, #125 csv-parse 7.0.0) have failed CI on the *exact same* assertion -- `__tests__/auditDuplicateKeys.test.js:53` `expect(metaHashAfter).toBe(metaHashBefore)` -- despite the change under review having zero relationship to `audit-duplicate-keys.js` or to the meta sidecar. Each time, the suite passes when run in isolation (`npx jest __tests__/auditDuplicateKeys.test.js` -> 5/5 green), and each PR was force-merged with `--admin`. The pattern is now a tax on every dependency bump and any future PR that happens to spin up the right worker layout.

**Root cause (verified):**

- `__tests__/auditDuplicateKeys.test.js` is intentionally a read-only safety probe: it `sha256`s `data/terapeak-meta.json` in `beforeAll`, runs the audit script, then `sha256`s it again in the `does NOT mutate data/terapeak-meta.json` test and asserts equality (see lines 12, 21-27, 50-53).
- `__tests__/identifierPersistence.test.js` writes the **same file path** (`path.join(__dirname, '../data/terapeak-meta.json')`, line 10) at lines 108 and 127 to set up fixtures, and restores the original in `afterAll`.
- Jest defaults to parallel workers. When the two suites land on different workers and overlap, the identifierPersistence write lands between the audit suite's `beforeAll` hash and its `metaHashAfter` hash -- producing the deterministic `Expected: ffc3e0e4... Received: 8335b521...` failure seen in the CI logs (job 81730207197). Same hashes on every reproduction confirms it is a write race, not a stochastic data corruption.

**Other suites currently entangled in the same shared-fixture surface area (they go flaky together):**
- `__tests__/imageProxyRoute.test.js`
- `__tests__/freshnessReport.test.js`
- `__tests__/freshnessReportDeepPaginate.test.js`
- `__tests__/terapeakDataIntegrity.test.js`
- `__tests__/terapeakImportEviction.test.js`
- `__tests__/mergeDuplicateKeys.test.js`

All pass cleanly when run in isolation. The root cause for each is the same class: production code paths under test read or hash repo-root state files (`data/terapeak-meta.json`, `cache/*.json`) while sibling tests write them.

**Acceptance:**

Pick one of the three fixes below. Any one of them closes the issue; preference order is 1 > 2 > 3.

1. **`META_PATH` env override + tmpdir** (preferred -- ~30 lines, no perf cost). Add a `META_PATH` env-var hook to `src/services/terapeakService.js` (`META_SIDECAR_PATH = process.env.META_PATH || path.join(__dirname, '../../data/terapeak-meta.json')`) and route every test that writes the sidecar (`identifierPersistence`, the two `freshnessReport*` suites, anything in the entangled list above) through `fs.mkdtempSync` + `process.env.META_PATH = tmpFile` in `beforeAll`. The `auditDuplicateKeys` suite stays pointed at the real repo path -- but no other worker can touch it because no other test still writes there.

2. **Jest project group with `--runInBand` for shared-fixture suites** (~10 lines `jest.config.js` change). Move the entangled suites into a `projects: [{ displayName: 'shared-fixtures', testMatch: [...], maxWorkers: 1 }, { displayName: 'unit', testMatch: ['<rootDir>/__tests__/**/*.test.js'] }]` layout. Cheaper to ship but trades CI speed for safety.

3. **Move the audit's `beforeAll` snapshot inside the test** + use a content-equal compare against an in-memory copy taken just before `runScript()`. Robust but adds an extra read per test run and only fixes the audit suite -- the other six suites remain flaky.

**Verification:**

- Reproduce: run `npx jest __tests__/identifierPersistence.test.js __tests__/auditDuplicateKeys.test.js --maxWorkers=2` (no `--runInBand`) in a loop of ~10 invocations on `main` -- expect at least one failure with `Expected ffc3e0e4... Received 8335b521...`.
- Fix is good when: same loop produces 10/10 green AND `npm test` (full suite) shows zero auditDuplicateKeys failures across 5 consecutive runs.
- Adversarial: the next Dependabot PR (whichever lands first after the fix) must reach all-green CI without `--admin` override.

**Files (expected, fix #1):**
- MOD `src/services/terapeakService.js` (env-var hook, one line)
- MOD `__tests__/identifierPersistence.test.js` (route writes to tmp path)
- MOD `__tests__/freshnessReport.test.js` and `freshnessReportDeepPaginate.test.js` (same)
- MOD `__tests__/terapeakDataIntegrity.test.js`, `terapeakImportEviction.test.js`, `mergeDuplicateKeys.test.js` if they also write the sidecar
- No change to `__tests__/auditDuplicateKeys.test.js` -- it stays as the canary

**Sizing:** ~80-120 lines depending on how many sibling suites need rerouting. Standalone PR; should not ride along with feature work.

**Related:**
- PR #123 (eslint bump) -- merged with `--admin`, CI red on this exact failure.
- PR #134 (Wave 2 Batch G) -- initial CI red on same failure, passed on retry.
- PR #125 (csv-parse 7.0.0) -- merged with `--admin` 2026-06-16, CI red on same failure.
- Job that exhibits the canonical failure: `https://github.com/Eloso-chi/coin-price-finder-agent/actions/runs/27637987660/job/81730207197`.

---

### #274H. `dedupeRecords` merge-strategy decision -- first-wins silently discards corrected re-scrape payloads [P3 -- CORRECTNESS / DATA-QUALITY] -- DONE 2026-06-19 (PR #165)

**Resolution (PR #165, merge commit `4076e95`):** Shipped **option 3 (field-merge)** per user decision. `dedupeRecords` in `src/services/auctionPriceService.js` now does: when two records share the `LotNo|Auctioneer|Date|Price` key, non-null/non-undefined fields from the incoming record overwrite the existing values; null/undefined incoming fields do NOT clobber existing non-null values. Existing records are shallow-cloned before merge so caller arrays are not mutated in place. Intra-incoming key collisions also field-merge into the first record. The `added` counter unchanged (collisions still don't count as new). Falsy-but-defined values (`0`, `""`, `false`) ARE treated as present and win -- only `null`/`undefined` are 'absent'. Test `__tests__/auctionDedupCollision.test.js` "records sharing the key but differing in non-key fields" rewritten to assert the new field-merge contract; FOUR new cases added (null/undefined preservation, falsy-but-defined wins, shallow-clone contract, intra-incoming field-merge). Verification at merge: 32/32 in collision + errorPaths suites, 3995/3995 full suite. Deep review on the fix returned APPROVED FOR MERGE with zero S1/S2 findings; two S3 follow-ups logged but not blockers (monitoring-threshold sanity-check and end-to-end Heritage re-grade integration test).

**Origin:** Surfaced by the retroactive deep review of PR #135 (Wave 3 test build-out, finding S3 in `__tests__/auctionDedupCollision.test.js`).

**Issue:** `src/services/auctionPriceService.js:156` (`dedupeRecords`) keys auction records on `LotNo|Auctioneer|Date|Price`. When two records share the same key but differ in non-key fields (e.g., the second scrape carries a corrected grade `MS66` instead of the originally-misread `MS65`), the **existing record wins** and the incoming corrected payload is silently dropped. The Wave 3 test `auctionDedupCollision.test.js` "records sharing the key but differing in non-key fields are dedup'd" documents this behavior as a contract, but the deep review flagged that it is more likely a latent bug than a desired contract.

**Concrete consequence:** Heritage / Stack's Bowers occasionally re-publish corrected metadata (grade, holder, lot description) after the auction closes. The first scrape captures the original; a follow-up pull intended to refresh metadata is a no-op because `dedupeRecords` discards the corrected payload. The user sees stale grade/holder values for the affected lots.

**Decision required:** Pick ONE of:

1. **Keep first-wins** (current behavior). Acceptable only if the team confirms that auction houses' post-close edits are not relevant for valuation. Update the test comment in `__tests__/auctionDedupCollision.test.js` to make the intentional choice explicit.

2. **Switch to last-wins.** Trivial change (~3 lines) -- replace the `keySet` short-circuit with an "overwrite existing index" pass. Risk: a stale or partial re-scrape could overwrite richer data with thinner data.

3. **Field-merge** (preferred if any auction metadata is actionable). For records sharing a key, prefer non-null incoming values field-by-field over existing values. Slightly more code (~15-20 lines), preserves the richest payload across multiple pulls.

**Acceptance:**

- Decision documented in this entry and in `src/services/auctionPriceService.js` above the `dedupeRecords` function.
- If option 2 or 3 is chosen, `__tests__/auctionDedupCollision.test.js` test "records sharing the key but differing in non-key fields are dedup'd" is rewritten to assert the new contract (corrected `grade: 'MS66'` wins, or non-null fields merge through).
- If option 1 is chosen, the existing test stays but the comment is rewritten to "INTENTIONAL: first-wins -- post-close auction edits are not consumed".
- No regression in `auctionPriceService.test.js`.

**Files (option 3, expected):**
- MOD `src/services/auctionPriceService.js` (`dedupeRecords` body + doc comment)
- MOD `__tests__/auctionDedupCollision.test.js` (rewrite the differing-payload test)

**Related:**
- PR #135 (Wave 3 test build-out) -- shipped the test that documents the current contract.
- Review report finding S3 #5.

---

### #275H. `mintages.normalizeSeries` throws TypeError on non-string input vs `pcgsNumbers.lookupPCGSNumber` returns null -- API contract inconsistency [P4 -- TECH-DEBT] -- OPEN 2026-06-16

**Origin:** Surfaced by the retroactive deep review of PR #135 (Wave 3 test build-out, finding S3 in `__tests__/dataFileIntegrity.test.js`).

**Issue:** Two adjacent data-lookup APIs in the same domain have opposite defensive behavior for non-string `series` arguments:

- `src/data/mintages.js:2233` (`normalizeSeries`) -- does `series.toLowerCase()` without an `instanceof String` / `typeof` check. Crashes with `TypeError: series.toLowerCase is not a function` for non-string non-nullish input.
- `src/data/pcgsNumbers.js:819` (`lookupPCGSNumber`) -- does `String(series).trim()` internally, so non-string inputs are tolerated and return `null` gracefully.

Reproducible by `lookupMintage(123, 1921, 'P')` vs `lookupPCGSNumber(123, 1921, 'P')`.

**Concrete consequence:** If any caller ever passes a non-string `series` (e.g., a route reads `req.query.series` and receives an array because the client sent `?series=a&series=b`, or a downstream pipeline forwards a number), `lookupMintage` 500s the whole request while `lookupPCGSNumber` quietly returns null. The inconsistent behavior makes it hard to write a single defensive caller.

**Fix:** Add a `typeof series !== 'string'` guard at the top of `normalizeSeries`:

```js
function normalizeSeries(series) {
  if (!series || typeof series !== 'string') return null;
  const s = series.toLowerCase().trim()
    // ...rest unchanged
}
```

**Acceptance:**

- One-line guard added to `src/data/mintages.js#normalizeSeries`.
- `__tests__/dataFileIntegrity.test.js` "throws TypeError for non-string series" test rewritten to assert `lookupMintage(123, 1921, 'P').mintage === null` instead of `.toThrow(TypeError)`.
- `__tests__/dataFileIntegrity.test.js` "normalizeSeries accepts nullish and string inputs without throwing" test extended to cover non-string non-nullish (e.g., `normalizeSeries(123)` -> null).
- No regression in `mintages.test.js`.

**Sizing:** ~1 line of production change, ~6 lines of test rewrite. Low priority -- bug is only reachable via caller error today.

**Related:**
- PR #135 (Wave 3 test build-out) -- shipped the test documenting the current (inconsistent) behavior.
- Review report finding S3 #6.

---

### #277H. Colorized / specialty-variant coins -- end-to-end disambiguation, comp filtering, and FMV math [P2 -- FEATURE / PRICING-ACCURACY] -- Phases 1-2 DONE 2026-06-21; Phases 3-4 OPEN

**Origin:** Conversation 2026-06-16 after 25-coin pricing-health run. Question: "how should we deal with colorized coins?" Triggered a full audit of how variant coins (colorized, gilded, privy, high-relief, antiqued, burnished, proof, reverse-proof) flow through search, dataset storage, comp filtering, and valuation.

**Numismatic context:** A mint-issued colorized 1 oz Silver Perth Lunar shares dies + silver content + face value with the BU sibling, but has 1/10 - 1/30 the mintage and retails at 2-5x spot vs the BU's 1.05-1.30x. Aftermarket "novelty" colorized coins (third-party-painted ASEs etc.) trade at a *discount* under base BU -- same word, opposite price direction. Sub-tiers (proof-colorized, gilded-and-colorized, full-color vs spot-color) add a second axis.

**Audit findings:**

- **G1. No UI variant picker.** [public/index.html](public/index.html) has no `<select>` for variant/label. Users must guess and type "colorized" into the free-text query for any of the downstream variant code to engage.
- **G2. Single Terapeak dataset per coin.** [src/services/terapeakService.js](src/services/terapeakService.js) keys by normalized search string; BU and colorized comps for the same coin commingle unless the original aggregator query already included "colorized". Sales aggregator + freshness report cannot see variant coverage separately.
- **G3. Variant filter treats all specialty variants as one bucket.** [src/services/ebayService.js](src/services/ebayService.js#L643-L688) and [src/services/ebayService.js](src/services/ebayService.js#L1079-L1118) score and hard-filter against a flat `VARIANT_TOKENS` array. A "colorized" search keeps "gilded" comps, distorting FMV across variant families.
- **G4. Valuation premium clamp is variant-blind.** [src/services/valuationService.js](src/services/valuationService.js#L173-L180) `bullion-spot-premium` mode caps silver premium at +100% and gold at +40%. Legitimate colorized 1oz Perth Lunars regularly retail $80-$180 vs $35-$40 spot -- a 2-5x premium that the clamp truncates. Systematic underestimate for variant coins.
- **G5. No mint-issue vs aftermarket distinction.** Aftermarket painted ASEs / Morgans pull a "colorized" search's FMV in the wrong direction.
- **G6. PCGS price guide not queried with the variant cert#.** Variant-specific wholesale anchor unused.
- **G7. "High filter attrition 65%" warning has no UX off-ramp** (observed on 2010 Perth Lunar Tiger deep-dive; FMV $65.17, range $37.94-$92.40, confidence 48/100). User sees the warning but has no path to disambiguate.

**Proposed phased approach** (each phase is its own PR; later phases depend on earlier ones for clean data):

- **Phase 1 -- Disambiguation at input (low risk).** Add a "Variant" `<select>` to the search form populated from a curated subset of `ALLOWED_LABELS` in [src/data/constants.js](src/data/constants.js#L80-L88): *Auto-detect (default), Standard (BU), Proof, Reverse Proof, Colorized, Gilded, Privy, High Relief, Antiqued, Burnished*. Wires into existing `req.body.label` pipe -- no server changes needed for the UI. When `label` is set, append a canonical token to the Terapeak dataset key so colorized comps land in their own bucket (old keys keep working alongside). Render a clickable variant chip on results.
- **Phase 2 -- Variant-aware comp filtering (medium risk). DONE 2026-06-21.** Refactor comp filtering in [src/services/ebayService.js](src/services/ebayService.js) to a **colorized-first policy**: hard filtering/scoring treats only colorized as a strong pricing variant. Rule: for non-colorized queries, filter out colorized comps; for colorized queries, keep colorized comps or plain BU and drop other specialty-family-only comps. Keep mint-issue vs aftermarket sub-classifier for colorized (+10 for "Perth Mint / RCM / Royal Mint / with COA / PCGS Colorized / NGC Colorized"; -10 for "novelty / painted by / custom / art coin / hand painted"). Privy remains informational metadata, not a hard FMV-separating filter.
- **Phase 3 -- Variant-aware valuation (higher risk).** Add `variantPremiumProfile` to [src/services/valuationService.js](src/services/valuationService.js) opts. When `label === 'Colorized'` and `isBullion`: raise `maxPremium` from 1.00 -> 5.00 for silver, 0.40 -> 2.00 for gold; use variant-filtered comp median only; if <5 variant-matching comps, return `null` FMV with `dataSource='insufficient-variant-comps'` (don't fall back to spot -- wrong number, not missing). Wire PCGS price-guide to use the variant cert# when `expected.finish === 'Colorized'`.
  - **Update 2026-06-19:** The proof-specific slice of this phase ships separately in #282H under a stricter contract: instead of widening `maxPremium` for proof, the engine now SKIPS the `bullion-spot-premium` branch entirely when proof / reverse-proof intent is set, using the existing proof-only comp pool via the standard comp-blend path (raw-blend / certified-blend).
  - **Update 2026-06-21:** Phase 3 rollout is now scoped to colorized-first valuation behavior. Privy stays informational (telemetry/explanation) unless later data proves a consistent FMV effect.
- **Phase 4 -- Dataset hygiene (pipeline).** One-time migration script: scan existing Terapeak datasets, split variant-heavy ones (>10% variant tokens) into variant-suffixed keys. Dry-run + audit + approval gate before write. Update `sales-aggregator.py` + `freshnessReport` to recognize the new keys.

**Recommendation:** Ship Phase 1 first as its own PR. Small, reversible, gives users disambiguation today, and starts collecting cleanly-tagged search data needed to validate Phases 2-4. Phases 2-3 depend on 1-2 weeks of variant-tagged comp data before tuning new premium ceilings.

**Open questions (deferred until pickup):**

1. Phase 1 only, or full roadmap approved as separate sequential PRs?
2. Variant labels beyond the curated 9 -- should "First Strike / Early Releases" be treated as FMV-affecting variants or are they slab-only?
3. Aftermarket novelty colorized handling -- exclude entirely from comps when `label='Colorized'`, or price in own bucket with different premium ceiling? Recommendation: exclude (safer until validated).
4. Does PCGS price-guide endpoint accept a designation filter, or must we maintain a local variant cert# map?

**Acceptance (Phase 1):**

- Search form exposes Variant `<select>` matching curated label subset.
- Selecting a variant routes to a variant-suffixed Terapeak dataset key (old keys still work).
- Result page shows clickable variant chip; clicking clears or swaps.
- Existing pricing-health 25-coin run remains GREEN (no regression on non-variant queries).

**Sizing:** Phase 1 ~150-250 lines (UI select + 1-2 small server wiring touches + dataset-key suffix). Phases 2-4 sized after Phase 1 lands.

**Related:**
- 2010 Perth Lunar Tiger deep-dive (this session) -- FMV $65.17, conf 48, "65% filter attrition" warning.
- [src/data/constants.js](src/data/constants.js#L80-L88) `ALLOWED_LABELS`.
- [src/services/ebayService.js](src/services/ebayService.js#L643-L688) variant scoring.
- [src/services/ebayService.js](src/services/ebayService.js#L1079-L1118) variant hard filter.
- [src/services/valuationService.js](src/services/valuationService.js#L169-L195) bullion-spot-premium clamp.
- [src/services/terapeakService.js](src/services/terapeakService.js) dataset keying.
- [src/utils/coinIntent.js](src/utils/coinIntent.js) `FINISH_CANONICAL` (already normalizes most variant words).

---

### #278H. `imageProxyRoute.test.js` `accepts .<ext>` cases hit live `en.numista.com` -- recurring CI flake [P2 -- TEST-INFRA / CI-FLAKE] -- DONE 2026-06-19

**Resolution (2026-06-19):** Fix shipped to `__tests__/imageProxyRoute.test.js` -- `https.get` is now stubbed at file scope (via a top-level `beforeAll`/`afterAll`), so any test in the file that reaches the upstream-fetch stage gets an immediate synthetic error and the route's error handler responds 502. The route's URL-parser, allowlist, and path-extension parser still run end-to-end; only the live network call is short-circuited.

The stub deliberately covers BOTH originally-failing test blocks:
- `path extension validation > accepts .<ext>` (6 cases) -- the direct flake source from PR #159.
- `SSRF host allowlist > allows en.numista.com` and `allows www.numista.com` (2 cases) -- same network-dependency profile, hadn't flaked yet but would have eventually (deep-review S3 finding rolled into the same PR).

The `upstream response handling` describe block is intentionally untouched -- it uses a real localhost `http.createServer` on 127.0.0.1, which the route reaches via `http.get` (not `https.get`), so the stub never intercepts it.

Verified:
- `npx jest __tests__/imageProxyRoute.test.js` -- 28/28 in 0.63 s (was 4.4 s pre-fix).
- Full suite `npx jest` -- 130/130 suites, 3981/3981 tests in 88 s (was 115 s; whole-suite speedup from eliminating network waits).

**Related:**
- #250 (Numista allowlist baseline -- DONE 2026-06-18).
- #273H (jest-worker race on `terapeak-meta.json` -- DONE 2026-06-18 PR #153). Same flake-class, different mechanism.

**Files:** `__tests__/imageProxyRoute.test.js`

---

### ~~#279H. Page-1 export loop still blocks on synchronous upload per coin -- overlap upload with next scrape [P2 -- PERFORMANCE / SCRAPER] -- CLOSED: ALREADY IMPLEMENTED 2026-11-03 (was OPEN 2026-06-19)~~

**Resolution (2026-11-03):** `upload_csv_async()` in `scripts/terapeak-export.py` starts one background upload that overlaps the next coin's scrape, and the prior upload is drained before another starts (see `docs/memory/terapeak-export-automation.md`).

**Problem:** `scripts/terapeak-export.py` still uploads each CSV synchronously in the main page-1 loop (`ok, msg = upload_csv(...)`). The browser waits on network/API latency before starting the next coin. Deep pagination already has async upload overlap, but page-1 does not.

**Proposed change:**
1. Switch page-1 loop to use `upload_csv_async(...)` and drain with `drain_upload()` at safe boundaries.
2. Preserve current semantics for no-data/dormant progression (422 handling and `report-no-data`).
3. Add final guaranteed drain on all exits (normal completion, session-expired stop, crash stop).
4. Keep a fallback path: if async upload times out repeatedly, fall back to synchronous upload for remainder of run.

**Expected gain:**
- Overlap hides most per-coin upload wait.
- Estimated +5% to +15% end-to-end throughput in current loop shape.
- Practical pass-level savings: roughly 40 to 100 seconds for 27-35 coin passes, depending on API latency.

**Acceptance:**
- No ingestion regressions (new/dup counts remain stable vs baseline over matched sample).
- No lost final upload on early exit.
- Pass runtime reduced on A/B comparison over at least 3 passes each.

**Files:** `scripts/terapeak-export.py`

---

### #280H. Static "human behavior" delays are conservative and always-on -- add adaptive pacing by risk signal [P2 -- BOT-EVASION / PERFORMANCE] -- PARTIAL 2026-08-12

**Audit update (2026-08-12):** #284H completed the risk-state and operator-orchestration portion of this item for both canonical operators: Normal/Elevated/Cooldown transitions, risk-driven batch sizing, longer Elevated between-pass pauses, persisted transition reasons, a rollback switch, and a one-week safety pilot. Focused risk-state/operator tests pass (46/46). The residual performance scope remains open: `terapeak-export.py` and `sales-aggregator.py` still use fixed human-idle, scroll, per-coin delay, coffee-break, and browser-recycle policies without risk-state input. The #284H pilot does not establish the proposed throughput gain; across its three runs, Normal passes averaged about 66 seconds per attempted coin and Elevated passes about 67 seconds. Defer lower-level pacing changes until a controlled A/B pilot is approved; do not treat the safety-state rollout as evidence that stable-session scraping became 15-30% faster.

**Pilot instrumentation (2026-08-12):** Added fail-closed `baseline` / `normal-tuned` profile selection to both canonical operators. `normal-tuned` scales centralized page-1 exporter idle/action delays to 80% only for passes that start in Normal; Elevated and Cooldown force effective baseline, and the exporter independently verifies persisted Normal state. Pass telemetry records requested/effective profiles and a scoped pilot ID. `scripts/analyze-pacing-pilot.py` requires an exact 12-pass crossover, complete reconciled telemetry, and a comparable machine/operator/include-thin cohort; it reports attempt-weighted speed and safety rates and rejects any hard challenge. Baseline remains the default. Live A/B evidence and the residual `sales-aggregator.py` deep-pagination pacing remain open.

**Problem:** The scraper always applies heavy idle/scroll/pause behavior even when session health is stable. This reduces throughput substantially and may be overpaying for stealth on low-risk stretches.

**Proposed change:**
1. Introduce pacing modes (`normal`, `elevated`) driven by runtime risk signals.
2. Risk-up triggers: redirects/challenge hints, rising no-export streak, repeated timeout/crash, frequent 422/no-valid-comps for a block of terms.
3. In `normal`: shorten baseline delays and reduce extra idle/scroll loops.
4. In `elevated`: restore/increase current delays, add longer breaks, recycle browser sooner.
5. Expose env toggles for operators (`SCRAPER_PACING_MODE`, optional thresholds) with safe defaults.

**Expected gain:**
- Better average throughput without removing anti-bot behavior.
- Estimated +15% to +30% faster in stable sessions while retaining conservative fallback when risk rises.

**Acceptance:**
- No increase in bot-block stop frequency over a one-week observation window.
- Improved pass completion speed in stable windows.
- Logs show pacing mode transitions and trigger reason.

**Files:** `scripts/terapeak-export.py`, `scripts/sales-aggregator.py`

---

### #281H. Loop orchestration does redundant full freshness/report work and pure random queueing -- optimize for burn-down efficiency [P3 -- OPERATIONS / PERFORMANCE] -- OPEN 2026-06-19

**Problem:** The loop currently runs full sync/report cycles multiple times per pass and uses fully shuffled queue order. This helps randomness but leaves easy efficiency gains on the table for P0/P1 burn-down.

**Proposed change:**
1. Keep randomness but switch from pure shuffle to weighted shuffle (priority-aware random ordering).
2. Reduce redundant report generation when a stage made zero ingestion changes.
3. Optional cadence split: quick report every pass, full report every N passes.
4. Preserve current `--include-thin` and backlog semantics.

**Expected gain:**
- Lower per-pass orchestration overhead.
- Faster urgent backlog depletion without deterministic access patterns.
- Estimated +8% to +20% effective burn-down improvement (combined ordering + overhead reduction).

**Acceptance:**
- No change to classification correctness vs current freshness report.
- Measurable reduction in per-pass non-scrape overhead.
- P0 queue decline rate improves across comparable run windows.

**Files:** `scripts/run-surface-freshness-loop.sh`, `scripts/generate-freshness-report.js`, `scripts/terapeak-export.py`

---

### #299H. Lot evaluator: single/thin-comp large-denomination coins produce unreliable outlier FMVs [P2 -- CORRECTNESS / PRICING-ACCURACY] -- DONE 2026-08-21

**Resolution:** Generalized the five-times-expected-melt ceiling from fractional-only to all positive bullion weights; added an explicit shared `SINGLE-COMP ESTIMATE` explanation; preserved `confidence: 0`, `lowData`, valuation comp count, method, and explanation through pricing-batch and bulk results; and added a visible Lot Evaluator single-comp warning plus zero-safe screen/CSV rendering. Regression coverage includes 1 oz and 5 oz ceiling cases, valuation warning semantics, Price/Batch/Bulk parity, and UI source contracts.

**Origin:** User ran the Bulk/Lot Evaluator against the full 2016 Mexican Silver Libertad Proof weight run (1/20 oz through 5 oz). Six of seven rows tracked a smooth, expected FMV-to-melt premium curve; the 5 oz row returned $2,206.48 against $334.25 melt (6.6x), breaking the trend the other six sizes established (~2.0-7.6x, trending down as weight increases). Expected FMV based on the established curve was roughly $600-750, consistent with the user's real-market expectation ($500-600).

**Root cause (confirmed via code read of `valuationService.js` / `ebayService.js`):**
1. The 5 oz row's `compCount = 1` -- FMV was set almost entirely by a single eBay comp with zero cross-validation possible.
2. MAD outlier removal (`ebayService.js` ~L1430-1433) requires >= 2 price points to operate; it cannot catch a bad single comp.
3. The melt-based sanity ceiling only guards `expected.weight < 1` (`ebayService.js` ~L1187: `if (expected.meltPerOz && expected.weight && expected.weight < 1)`). Coins >= 1 oz (2 oz, 5 oz, kilo, etc.) have **no ceiling protection at all**, so one mismatched/rare/bundled comp can set an arbitrarily high FMV.
4. `computeConfidence()` genuinely returned 0 for this row (thin sample, no PCGS coverage, `usCompCount < 5` penalty, etc.), but `public/index.html` L6770 renders confidence with `(coin.confidence || '--')` -- since `0` is JS-falsy, a real 0-confidence result displays as `--` (looks like "no data" rather than "we don't trust this number"), masking the app's own low-confidence signal from the user.

**Proposed fix (two independent, low-risk tracks):**

*Track A -- extend outlier/ceiling protection to >= 1 oz coins:*
- Generalize the melt-ceiling check in `ebayService.js` to also apply when `expected.weight >= 1`, scaled proportionally (e.g. a multiple of `expected.meltPerOz * expected.weight`), rather than being fractional-bullion-only.
- Add an explicit low-confidence / single-comp warning path in `valuationService.js` when `compCount === 1` for any bullion-weighted coin, mirroring the existing `lowData` / `browseOnly` explanation pattern (do not silently return a high-confidence-looking number).

*Track B -- fix the confidence display bug (independent, trivial):*
- Change `public/index.html` L6770 from `(coin.confidence || '--')` to a null/undefined-safe check (e.g. `(coin.confidence != null ? coin.confidence : '--')`) so a genuine `confidence: 0` renders as `0`, not `--`.
- Audit for the same falsy-check pattern elsewhere in `public/index.html` (the `_fmt` epsilon check at L6655 and similar `|| '--'` renders) in case the same bug exists for other zero-valued numeric fields.

**Universal shared-engine scope:**
- Implement the large-weight plausibility guard and single/thin-comp disclosure in the shared `ebayService` / `valuationService` path, not as Lot Evaluator-only behavior.
- Apply identical FMV, confidence, `lowData`, comp-count, method-label, and explanation semantics to `POST /api/price`, `POST /api/pricing-batch`, and `POST /api/bulk-evaluate` for equivalent deterministic inputs. `POST /api/ai/price` must preserve the same semantics whenever it delegates to deterministic pricing; it must not calculate or present a conflicting value.
- Render the warning and a genuine `confidence: 0` consistently in both the Price Discovery result and Lot Evaluator result. Any other UI surface that consumes the shared deterministic response must preserve, rather than suppress, the warning.
- Preserve strict raw / graded / proof pool isolation on every route. No route-specific fallback may bypass the guard or substitute a different strike pool.

**Acceptance criteria:**
- Re-running the same 7-size Libertad Proof lot no longer returns an FMV for the 5 oz coin that breaks the melt-premium trend of the other six sizes by more than a documented tolerance, OR the response explicitly flags the result as low-confidence/single-comp instead of presenting a bare high number.
- New unit test(s) in `__tests__/computeValuation.test.js` (or `__tests__/ebayFetchSoldComps.test.js`) covering: a single, high-priced comp for a >= 1 oz bullion coin does not silently produce an unguarded FMV.
- New unit test in a `public/index.html`-adjacent front-end test (or manual QA note, if no existing FE test harness covers this file) confirming `confidence: 0` renders as `0`.
- A cross-route regression sends the same 5 oz Proof Libertad fixture through `/api/price`, `/api/pricing-batch`, and `/api/bulk-evaluate` and verifies equivalent FMV/null outcome, confidence, `lowData`, comp count, method label, and warning semantics. AI-price coverage verifies deterministic provenance and no conflicting value when that route delegates to the same result.
- Price Discovery and Lot Evaluator visibly distinguish a guarded single/thin-comp result; neither surface renders `confidence: 0` as missing data.
- API reference, architecture/data-flow documentation, decision-engine documentation, and relevant UI/workflow documentation are updated in the implementation PR. Onboard documentation acceptance must PASS against the implementation commit.
- No regression to existing sub-1oz ceiling behavior or existing bullion valuation tests.

**Files (anticipated):** `src/services/ebayService.js` (ceiling generalization), `src/services/valuationService.js` (single-comp warning), `public/index.html` (confidence display fix and shared warning rendering), `__tests__/computeValuation.test.js`, `__tests__/ebayFetchSoldComps.test.js`, cross-route integration tests, and mapped API/architecture/valuation/UI documentation.

**Out of scope:** Re-tuning the general confidence-scoring formula (`computeConfidence()`) beyond what's needed to surface the single-comp case; broader bulk-evaluator UX changes.

**Related:** #282H (proof valuation weight sanity cap -- same code area, established the pattern for defensive fixes here), #270W (pool-isolation / comp-recovery umbrella -- same family of "thin comp pool" problems, different mechanism).

---

### #300H. Type-cohort composite FMV fallback for thin same-year comp pools (large/rare denominations) [P3 -- PRICING-ACCURACY / DATA-QUALITY] -- DONE 2026-08-20

**Origin:** Follow-on from #299H. Once #299H's guardrails prevent a single unrepresentative comp from producing an unguarded FMV, the residual gap is that genuinely thin-market coins (e.g. 5 oz Proof Libertad) may still have no usable direct-year FMV at all. This item proposes an explicitly-labeled composite estimate as a last-resort fallback, discussed and scoped across two chat sessions (2026-08-20) covering both the technical approach and a numismatic key-date/rarity risk review.

**Problem:** Large/rare denominations within a series (e.g. 2 oz and 5 oz Proof Libertads) are structurally low-mintage every year, not just in occasional "key date" years, so the existing year-specific comp pool is often too thin (<3 comps, sometimes 0-1) even after existing lookback-window widening (#270W Option #1). Today the only outcomes are an honest "insufficient comps" null FMV (post-#299H) or a single-comp number -- there is no attempt to derive a reasonable estimate from other, similar sales of the same coin type.

**Proposed approach -- "type-cohort composite":**
1. **Trigger:** only when the direct-year pool (after existing lookback widening) remains below a minimum threshold (e.g. `compCount < 3`, especially `=== 1` or `0`).
2. **Cohort search:** run a secondary query for the same series + same weight + same finish/grade-pool (raw stays raw, proof stays proof -- pool-isolation contract unchanged), with the year constraint dropped or widened to a bounded window (default **+/-3 years**, tunable) rather than left fully unbounded.
3. **Blend:** merge cohort comps with any direct-year comps (dedupe by item ID); reuse the existing recency-weighted median in `computeWeightedMedian()` (`valuationService.js`) -- no new normalization math required for v1, since existing half-life decay already down-weights older sales.
4. **Minimum cohort size:** require e.g. >= 3 (ideally >= 5) cohort comps before using this path; otherwise fall through to the existing honest "insufficient comps" result.

**Key-date / rarity risk (numismatic review, 2026-08-20):** Large Libertad sizes are low-mintage in essentially every year (a structural, not occasional, condition), so blending across nearby years risks masking a real per-year premium or discount. Decision after review: **do not build a hand-curated "key dates by size/year" table** -- exact historical mintage figures per year/size are not reliably verifiable from model memory and would introduce an uncited numismatic claim as a pricing guardrail. Instead:
- Use the **existing PCGS population signal** (`pcgs.population.thisGrade`, already wired into the #50 low-population confidence penalty in `valuationService.js`) as an optional gate: when population data for the target year is well below the cohort's typical population, either skip the composite or apply a materially lower confidence cap and a sharper warning.
- Because most Libertads trade raw (not PCGS-certified -- confirmed by every row in the originating lot evaluator run using `raw-blend`), population data will frequently be unavailable. When it is unavailable, default to conservative behavior: keep the +/-3 year bound, require the larger end of the minimum-cohort-size range, and disclose explicitly that year-specific rarity could not be verified.
- The +/-3 year window is a blast-radius bound, not a substitute for the population check -- a year 1 away could still be a legitimate key date; a year 5 away could be perfectly ordinary. Both guards are complementary, not either/or.

**Mandatory disclosure (both consumption surfaces):**
- New `dataSource.label` value, e.g. `'cross-year-composite'`.
- New structured field, e.g. `gradePool.compositeBasis: { usedCohort: true, cohortYears: [...], cohortCompCount, exactYearCompCount, populationGateApplied: boolean }`.
- Explicit explanation line, e.g.: `"\u26a0 COMPOSITE ESTIMATE: only 1 direct sale of this exact year found. FMV is derived from N sales of other-year 5 oz Proof Libertads (years: ...) as a substitute -- treat as an approximation, not a confirmed price for this exact date."` Add a second line when population data could not verify relative rarity for the target year.
- Confidence hard cap (e.g. max ~35-40), same pattern as the existing `browseOnly` penalty -- this is a proxy estimate, never a directly-observed price.
- Visible UI badge (not just buried explanation text) on both the Pricing tab result card and the Lot Evaluator results table (e.g. `raw-blend (composite)` in the Method column) -- the Lot Evaluator gets this for free once implemented in the shared `computeValuation()` path (`bulkEvaluateService.js` calls the same valuation service), but still needs its own badge rendering.

**Universal shared-engine scope:**
- Implement cohort selection, blending, confidence capping, provenance, and disclosure once in the shared deterministic pricing path. Do not add a Lot Evaluator-only composite calculation.
- Apply the same composite decision and response contract to `POST /api/price`, `POST /api/pricing-batch`, and `POST /api/bulk-evaluate` for equivalent inputs. `POST /api/ai/price` must preserve the deterministic result, provenance, confidence cap, and warning whenever it delegates to this path.
- Price Discovery and Lot Evaluator must both display the composite badge and warning. Other consumers must retain the structured `dataSource.label`, `compositeBasis`, explanation, and capped confidence.
- Route parity does not relax pool isolation: cohort expansion may widen year only, never weight, finish, designation, or raw / graded / proof pool.

**Acceptance criteria:**
- Composite fallback only activates when the direct-year pool (post-lookback-widening) is below the minimum threshold; never overrides a pool that already has adequate direct data.
- Cohort comps never cross the raw/graded/proof pool-isolation boundary.
- Every composite-derived response includes the new `dataSource.label`, `compositeBasis` field, explicit explanation text, and a confidence value at or below the documented cap.
- Both UI surfaces (Pricing tab, Lot Evaluator) visibly distinguish composite estimates from direct sold-comp results.
- New unit tests in `__tests__/computeValuation.test.js` and/or `__tests__/ebayFetchSoldComps.test.js` covering: cohort trigger conditions, minimum cohort size enforcement, pool-isolation preservation in the cohort search, confidence cap enforcement, and the population-gate branch (both when population data is present and when it is unavailable).
- A cross-route regression sends the same thin-pool 5 oz Proof Libertad fixture through `/api/price`, `/api/pricing-batch`, and `/api/bulk-evaluate` and verifies equivalent FMV, provenance, cohort basis, confidence cap, and warning semantics. AI-price coverage verifies deterministic provenance and no conflicting value when it delegates to the shared result.
- API reference, architecture/data-flow documentation, decision-engine documentation, and relevant UI/workflow documentation are updated in the implementation PR. Onboard documentation acceptance must PASS against the implementation commit.
- No regression to existing lookback-widening (#270W Option #1) or direct-year valuation behavior when direct data is already sufficient.

**Files (anticipated):** `src/services/ebayService.js` (cohort/year-window search), `src/services/valuationService.js` (composite blend, confidence cap, disclosure fields), `public/index.html` (composite badge on both surfaces), `src/services/bulkEvaluateService.js` (badge/label passthrough if needed), `__tests__/computeValuation.test.js`, `__tests__/ebayFetchSoldComps.test.js`, cross-route integration tests, and mapped API/architecture/valuation/UI documentation.

**Out of scope:** A hand-curated key-date/mintage table (explicitly rejected per the numismatic review above); historical spot-price normalization of cohort comps (not required for v1 since cohort comps are bounded to sales that are still reasonably recent); automatic detection of key dates without a verifiable data source.

**Implemented:** Terapeak-backed cohorts widen year only to +/-3 years, require five merged comps, preserve pool isolation, and expose structured provenance. Confidence is capped at 30 without population data or 35 with it; a known target population below 50 blocks substitution. Price Discovery, Lot Evaluator, CSV, deterministic/LLM AI provenance, and all deterministic pricing routes disclose the composite.

**Related:** #299H (guards against the unguarded single-comp FMV this item builds on top of), #270W (existing lookback-widening pattern this reuses/extends into a new axis), #50 (existing low-population confidence penalty, reused here as an optional gate).

---

### #302H. Canonical, versioned product identity across pricing and Terapeak pipelines [P2 -- CORRECTNESS / PRICING-ARCHITECTURE] -- IMPLEMENTED 2026-08-25

**Implemented:** Shared parser version `1.0.0` resolves structured query and comp identity across single-price, pricing-batch, bulk evaluation, deterministic AI, direct/composite filtering, and Terapeak import. Multi-weight or conflicting identity fails closed; accepted comps persist internal identity evidence; public responses redact internal comp evidence. The migration script is dry-run-first, idempotent, and emits before/after plus rollback artifacts. Production migration remains separately approval-gated and was not applied by this implementation.

**Origin:** Follow-up to the expanded Pricing Health audit of #300H on 2026-08-22. Thin-market 5 oz Proof Libertad cohorts exposed mixed-weight titles whose first detectable weight could be treated as the listing's single product identity. A subsequent read-only architecture and numismatic review found the same scalar-first parsing assumption at import, lookup, scoring, filtering, cohort, and route boundaries.

**Problem:** Product identity is currently reconstructed independently from lossy text in multiple parts of the pipeline. `detectWeightFromTitle()` and `detectWeightFromQuery()` return one scalar, generally the first matching weight, so a multi-product or mixed-weight title such as `1/20 oz Proof and 1/10 oz UNC` can acquire a false single-weight identity. Route-specific parsing and expected-object construction can also drift before requests reach the shared pricing service. A composite-only weight regex would contain the known #300H symptom but leave direct comps, Terapeak import rerouting, fuzzy lookup, future recovery paths, and cross-route parity exposed to the same defect class.

**Proposed approach -- canonical product identity:**
1. Introduce one shared, versioned identity resolver for query intent and comp evidence. Its structured result should cover at least series, year, mint, metal, nominal weight, weight evidence/provenance, finish, designation, and target raw/graded/proof/reverse-proof pool, plus `parserVersion` and an explicit ambiguity state.
2. Replace scalar-only internal weight parsing with evidence such as `{ status: 'none' | 'single' | 'ambiguous', valuesOz, mentions }`. Preserve `detectWeightFromTitle()` temporarily as a compatibility wrapper that returns a scalar only for unambiguous evidence, allowing a staged migration without a flag-day rewrite.
3. Resolve expected identity once at the shared deterministic pricing boundary and pass it unchanged through Price Discovery, pricing batch, bulk evaluation, and deterministic AI delegation. Structured request fields outrank unambiguous query evidence; conflicting structured/text evidence must fail validation rather than silently selecting one value. The existing 1 oz default may apply only when evidence is absent, never when it is ambiguous.
4. Treat product-identity dimensions as invariants during comp acquisition and recovery. Fuzzy dataset lookup may find candidates, but weight, metal, finish, designation, and pool must be verified before valuation. Type-cohort expansion may relax year only; it must not infer permission to relax any other identity dimension.
5. Persist parsed comp identity, evidence provenance, and parser version at the Terapeak boundary. Import may reroute only a uniquely identified wrong-dataset row. Ambiguous multi-product rows must be quarantined or excluded, never routed according to the first match or duplicated into every mentioned weight.
6. Make composite provenance derive from the qualifying structured year attached to each accepted comp, not every year token in its title. Include target identity, parser version, source dataset keys, eligible counts, and identity-rejection counts in internal/admin observability while preserving the existing public redaction contract.
7. Keep the mandatory pool-isolation gate unchanged throughout rollout. Canonical identity must consume the governing classification decisions; it must not merge or weaken raw, graded, standard-proof, reverse-proof, specialty-finish, or designation boundaries.

**Weight-evidence policy:**
- One explicit compatible weight: eligible, subject to the other identity filters.
- Multiple distinct explicit weights: ambiguous; reject from FMV and quarantine at import.
- No explicit weight: retain the existing benefit-of-doubt and melt-sanity behavior with lower evidence confidence; do not require SEO-style weight text from every legitimate listing.
- Nominal equivalents such as 30 g Silver Panda versus 1 oz intent must continue using the documented tolerance/equivalence rules rather than exact floating-point equality.

**Migration / rollout:**
1. Add the versioned resolver and contract/property tests while compatibility wrappers preserve existing callers.
2. Instrument shadow comparison between legacy scalar parsing and canonical evidence; publish counts for `weightMismatch`, `weightAmbiguous`, `weightMissing`, and structured/text conflicts before changing valuation behavior broadly.
3. Move shared comp filtering and composite construction to canonical evidence, retaining a defense-in-depth ambiguity rejection at the cohort boundary.
4. Move Terapeak import/reclassification and fuzzy candidate verification to the same resolver.
5. Extend `scripts/reclassify-comps.js` with an idempotent dry-run that classifies stored rows as `valid`, `wrong_dataset`, `ambiguous`, or `unknown`; emit a before/after manifest and rollback export. Apply migration only after explicit operational approval, then recompute dataset metadata and invalidate affected pricing caches.
6. Remove compatibility parsers only after route parity, stored-data migration, Pricing Health, and rollback acceptance pass.

**Acceptance criteria:**
- One shared resolver produces the same canonical expected identity for equivalent Price Discovery, pricing-batch, bulk-evaluate, and deterministic AI inputs; route handlers no longer independently reinterpret identity fields.
- Order-independent mixed-title tests prove `1/20 + 1/10`, reversed `1/10 + 1/20`, `1 oz + 5 oz`, and reversed `5 oz + 1 oz` are ambiguous and cannot survive direct, yearless-merge, live-eBay, or composite valuation paths.
- Import tests prove ambiguous rows are quarantined rather than rerouted or duplicated; uniquely identified wrong-dataset rows still reroute correctly.
- Composite tests prove year is the only relaxed dimension and `cohortYears` contains only the qualifying structured years within the configured window.
- Existing 30 g Panda tolerance, gram/kilo bars, Spanish `onza` forms, raw/graded/proof/reverse-proof isolation, specialty-finish isolation, designation filtering, and no-explicit-weight benefit-of-doubt behavior remain covered and unchanged unless separately approved.
- The migration supports dry-run, is idempotent, reports deterministic before/after counts without exposing seller PII, and has a tested rollback artifact before any local, Cosmos, or Blob-backed store is changed.
- Focused tests, full `npm test`, cross-route consistency tests, Pricing Health with thin/deep and mixed-weight controls, and `@numismatic-audit` pass. Mapped architecture, API/data-contract, decision-engine, data-dictionary, and operations documentation is updated; Onboard acceptance reports no delta-scoped actionable gaps.

**Files (anticipated):** new shared identity/evidence module under `src/utils/` or `src/services/`; `src/utils/coinMetalProfile.js`; `src/services/pricingService.js`; `src/services/ebayService.js`; `src/services/terapeakService.js`; pricing route/bulk consumers only as needed to remove duplicate parsing; `scripts/reclassify-comps.js`; focused parser/import/filter/composite/cross-route tests; mapped architecture, API, data-contract, decision-engine, data-dictionary, and migration/runbook documentation.

**Out of scope:** Immediate containment for the currently observed #300H mixed-weight cohort defect; changing FMV blend math or confidence formulas; requiring explicit weight text on every listing; weakening pool isolation; applying a production data migration in the implementation PR without a reviewed dry-run and explicit operational approval.

**Related:** #300H (composite path that exposed the defect class), #261W (fractional-weight collision and melt-sanity precedent), #283W (shared title-weight parsing and import-rerouting precedent), #284W (production reclassification precedent), #287W (valuation/config versioning), #292H (shared deterministic pricing boundary).

---

### ~~#301H. New operator run type: max batch size 20, same P0.1 rules, P0/P1-only backfill when P0.1 backlog is empty [P3 -- OPERATIONS / TOOLING] -- CLOSED: WONTFIX 2026-11-03 (was PROPOSED 2026-08-20)~~

**Resolution (2026-11-03):** Closed by owner decision; the preset was not built. What exists instead: the Elevated risk state runs 15-20 coin batches with a pause of at least 900 seconds (`ELEVATED_BATCH_MIN`, `ELEVATED_BATCH_MAX` in `scripts/terapeak-operator.sh`), and `--batch-min` / `--batch-max` make the bounds configurable. Not implemented: the P0/P1-only restriction on the backfill pool. Backlog mode still allows P2 (`allowed_priorities` in `scripts/terapeak-export.py`) and the operator does not restrict the non-P0.1 pool with `--priority-include`. Open a new item if P2 must be excluded from backfill.

**Origin:** User request 2026-08-20 for a smaller, discoverable operator run preset (max batch 20) that reuses the existing P0.1 fixed-slice + non-P0.1 backfill pattern already used by the larger default mixed-mode runs.

**What already exists (confirmed via code read):**
- `scripts/terapeak-export.py` `mixed_selection_targets(p01_fixed, extra_target, p01_available)` (~L1334) already implements the core rule: `selected_p01_target = min(p01_fixed, p01_available)`, and the full `total_target` (p01_fixed + extra_target) shifts entirely to the non-P0.1 pool when the P0.1 pool is empty. This already satisfies "if P0.1 backlog = 0, the run fills entirely from the next tiers" structurally.
- `scripts/run-surface-freshness-loop.sh` exposes `--mixed-page1`, `--mixed-p01-fixed` (default 15), `--mixed-extra-min` (default 15), and `--mixed-extra-max` (default 20); the operator scripts invoke this mixed-selection path internally. Today's default mixed run caps at a 35-item total.
- `--priority-include` / `--priority-exclude` flags already exist on `terapeak-export.py` for restricting the backlog priority pool (e.g. `--priority-include "P0.1,P0,P1"`).

**Gap to close:** Today's default `allowed_priorities = {"P0.1","P0","P1","P2"}` (~L1385) means the non-P0.1 backfill pool can include P2 datasets. The user's rule is P0/P1 only during backfill (no P2), so this needs the existing `--priority-include` flag applied at the term-loading stage before the mixed split runs, not new filtering logic.

**Proposed approach:**
1. Add a new named preset (e.g. `--max20` flag, or a dedicated wrapper) to the operator shell scripts that wires:
   - `--mixed-page1 --mixed-p01-fixed <N> --mixed-extra-min <M> --mixed-extra-max <K>` with `N + K` capped at 20 total (exact split TBD -- e.g. `p01_fixed=10, extra_min=8, extra_max=10`).
   - `--priority-include "P0.1,P0,P1"` forwarded through, so the backfill pool is P0/P1 only, never P2.
2. Preserve the existing P0.1-fixed-then-extra selection mechanism unchanged (`mixed_selection_targets`) -- no new core selection logic required.
3. Decide (open question, needs user input): should the 20-cap be a hard fixed total every pass, or a jittered range (e.g. 15-20) consistent with this repo's existing bot-evasion randomization pattern (#268H, `pick_batch_size`)?

**Acceptance criteria:**
- New preset produces a total selected-term count that never exceeds 20 per pass.
- When the P0.1 pool is non-empty, the pass still draws its fixed P0.1 slice first, exactly as today's mixed mode does.
- When the P0.1 pool is empty, 100% of the pass's selected terms come from P0/P1 only -- never P2 -- verified by a focused test.
- No regression to the existing default (35-cap) mixed-mode behavior; the new preset is additive, not a replacement.

**Files (anticipated):** `scripts/run-surface-freshness-loop.sh` (preset and `--priority-include` forwarding), operator wrapper scripts if needed for discoverability, `docs/runbooks/local-scraper-wsl2.md`, `docs/memory/terapeak-runbook.md`, and a new/extended focused test (e.g. alongside `__tests__/terapeakExportUploadMode.test.js`). `scripts/terapeak-export.py` already supports the required priority flag and should change only if implementation reveals a missing contract.

**Open questions (deferred until pickup):**
1. Hard 20 total, or a jittered range like 15-20 for bot-evasion consistency with `pick_batch_size`?
2. Exact `p01_fixed` / `extra_min` / `extra_max` split within the 20-cap.

**Related:** #268H (existing batch-size randomization for bot evasion), #284H (anti-bot operations hardening umbrella), the existing `--mixed-page1` mode this extends.

---

### #284H. Anti-bot operations hardening: staged rollout for process, telemetry contract, and risk-state transitions [P2 -- OPERATIONS / BOT-RESILIENCE] -- DONE 2026-08-10

**Closure (2026-08-10):** Stages 1-3 are implemented for both canonical operators, and the one-week H-machine pilot produced sufficient acceptance evidence to close the item. Because no comparable pre-Stage-3 structured ledger exists, the user accepted avoided post-detection work as the challenge-waste proxy instead of requiring a retrospective decline calculation.

- Observation window: `2026-08-03T01:50:26Z` through `2026-08-10T01:53:33Z`.
- Runs: `20260803T014918Z-31818`, `20260807T014217Z-2334`, and `20260809T193443Z-6334`.
- Coverage: 51 passes with 100% completeness across the canonical 17-field telemetry contract (867/867 required values present; threshold: >=95%).
- Work completed: 971 attempted coins, 691 successful exports, 15,324 new rows, and 61,869 duplicates identified.
- State behavior: Normal -> Elevated, Elevated -> Normal, and hard-challenge -> Cooldown transitions were all observed and attributable from structured telemetry.
- Challenge handling: three hard-challenge events each caused an immediate exit with no retry loop. The stop decisions abandoned 30 still-requested selections across the three terminal passes, providing the accepted measurable avoided-work proxy.
- Data integrity: the post-pilot CSV/meta checkpoint passed the full suite (147 suites, 4,311 tests), and the P0.1 backfill exercised during the pilot was separately reviewed and merged in PR #260.

The visible second-challenge recovery gap discovered during Cooldown is tracked separately in #302W. It does not invalidate the #284H state machine: challenge detection, immediate stop, persisted Cooldown, and restart gating behaved as designed.

**Problem:** Current scraper safety controls are strong but fragmented across runbooks and scripts. We need one staged plan that hardens operator behavior first, then standardizes observability, then introduces controlled runtime state transitions without forcing all changes in one risky PR.

**Outcome target:** Increase pass reliability and reduce block/challenge waste by making anti-bot handling explicit, measurable, and automation-assisted.

**Stage 1. Docs-only process update package**

Scope:
1. Add a canonical "risk-state" operating model (Normal, Elevated, Challenged, Cooldown) to the runbooks.
2. Add an escalation ladder policy that defines allowed responses and explicit stop conditions.
3. Define legal/compliance guardrails for data collection workflow changes.
4. Clarify upload-mode/operator defaults in one canonical table to remove drift across docs.

Deliverables:
1. Runbook sections documenting state definitions, triggers, required operator actions, and prohibited actions.
2. PR-review checklist additions requiring risk-state + compliance review for scraper changes.
3. WASTE-LEDGER addendum template for anti-bot incidents (what to log, minimum evidence fields).

Acceptance:
1. A first-time operator can run one full session using only docs, without ad-hoc chat guidance.
2. All scraper runbooks reference the same state names and transition rules.
3. No script behavior changes in Stage 1.

**Stage 2. Docs + script logging contract (no behavior changes)**

Scope:
1. Define and implement one pass-level telemetry schema shared by Surface and Codespace flows.
2. Emit risk-relevant signals to logs/JSONL without changing scraper decisions.
3. Keep all existing scrape pacing, stop logic, and queue logic unchanged.

Deliverables:
1. Logging contract spec (required fields, optional fields, value formats, event timing).
2. Script updates to output the contract for each pass (and key phase boundaries) with stable keys.
3. One parser/report helper that validates schema completeness and highlights missing fields.

Minimum required pass fields:
1. `run_id`, `pass_id`, `started_at`, `ended_at`, `duration_sec`
2. `batch_size_requested`, `batch_size_executed`
3. `new_count`, `dup_count`, `no_data_count`, `no_export_count`
4. `cookie_health_status`, `probe_status`, `challenge_signal_count`
5. `state_before`, `state_after`, `transition_reason` (informational only in Stage 2)

Acceptance:
1. Existing scrape behavior and throughput envelope remain unchanged relative to baseline.
2. Contract fields are emitted for >=95% of passes in a one-week pilot.
3. Missing/invalid field reports are machine-readable and human-readable.

**Stage 3. Docs + script behavior updates for risk-state transitions**

Scope:
1. Turn the Stage 1 state model into executable script behavior.
2. Introduce deterministic transition logic driven by Stage 2 telemetry signals.
3. Add bounded adaptive pacing and recovery actions per state.

Transition baseline:
1. Normal -> Elevated on repeated risk hints (challenge markers, timeout/error clusters, rising no-export streak).
2. Elevated -> Challenged on explicit challenge/probe failures or threshold breach.
3. Challenged -> Cooldown with mandatory stop + wait window + re-login gate.
4. Cooldown -> Normal only after health checks pass and cooldown criteria are satisfied.

Behavior updates:
1. State-aware batch sizing and pause windows (bounded ranges, no unbounded backoff loops).
2. Mandatory preflight/probe gates for restart after challenge.
3. Explicit "stop now" semantics on hard challenge signals to prevent retry storms.
4. State transition events persisted in the shared telemetry schema.

Acceptance:
1. Block/challenge-induced wasted runs decline versus pre-Stage-3 baseline.
2. No regression in data integrity semantics (no changes to merge/dedup correctness).
3. Operator can explain every stop/slowdown decision from logs alone.
4. Rollback switch exists to disable stateful behavior and keep Stage 2 logging.

**Dependencies / related items:** #279H, #280H, #281H, #268H, #250

**Files (expected):** `docs/runbooks/local-scraper-wsl2.md`, `docs/runbooks/scraper-travel-mode.md`, `scripts/README.md`, `docs/WASTE-LEDGER.md`, `scripts/terapeak-operator.sh`, `scripts/run-surface-freshness-loop.sh`, `scripts/terapeak-export.py`, `scripts/sales-aggregator.py`, `scripts/operator-monitor.sh`.

---

### #282H. Proof valuation: skip spot-premium math, Greysheet anchor for BU fallback, weight sanity cap [P2 -- CORRECTNESS / PRICING-ACCURACY] -- DONE 2026-06-20 (PR #167)

**Origin:** 143-coin Libertad pricing-health run (cache/health-report-libertads-20260619-193020.json) returned 78 HEALTHY / 14 YELLOW / **51 RED**. The 51 REDs split into three root causes:

1. **30 proof Silver Libertads (1986-2025)** all collapsed to FMV $123-$129 regardless of date. Classifier `rp-melt-floor` flagged them: proof intent + >=10 surviving proof comps + method `bullion-spot-premium`. Root cause: `bullion-spot-premium` branch in [src/services/valuationService.js](src/services/valuationService.js#L173-L180) fires for any `isBullion=true` query and clamps premium to spot * 2 for silver / spot * 1.4 for gold. For proof coins whose real market price is $100-$500+ regardless of metal content, this silently truncates real collector premiums and collapses dozens of distinct dates to one number. The proof pool isolation gate (lines L80-86, added in #184 / #260W) was already correct -- the bug was that the spot-premium override ran AFTER pool selection and ignored the carefully-filtered proof comp median.

2. **"1000oz gold libertad" -> FMV $4,156,700.** Junk Terapeak dataset whose stored comp titles were all "L#NNNN 1/1000oz Gold ... Niue novelty" pieces selling for $21-$60. `detectWeightFromTitle` in [src/utils/coinMetalProfile.js](src/utils/coinMetalProfile.js) parsed "1000oz" -> 1000 troy oz, spotPrice = gold_spot * 1000, all 39 comps then dropped by meltFloor, fell to `bullion-spot-only` -> spotPrice ($4.15M). Casa de Moneda has never struck a 1000oz coin -- this is a typo / phantom dataset.

3. **Out of scope for this ticket:** 2024 Mexico 1 oz Gold Libertad shows 99/118 comps dropped as metalMismatch (silver comps polluting the gold dataset) and 2025 Silver Libertad Proof shows 84 prefilterStrikeSplit drops (year-too-new heuristic). Both are dataset-hygiene / prefilter tuning issues tracked separately.

**Numismatic context:** Numismatic premium for proof and reverse-proof coins is structurally decoupled from spot. Limited mintage + slab grade + key-date status set the price, not silver/gold spot. The spot+premium model is the WRONG model for proof, not just the wrong constant -- widening `maxPremium` would not fix it. Pool isolation already gives a clean proof-only ebayMedian; the engine just needs to use it.

**Approved changes (this PR):**

- **Fix 1 -- skipSpotMath gate.** Add `const skipSpotMath = wantsProof || wantsReverseProof;` near the blend section in [src/services/valuationService.js](src/services/valuationService.js). Guard BOTH the `bullion-spot-premium` gate (L173) AND the `bullion-spot-only` / `bullion-greysheet-anchor` fallback gate (L213) with `&& !skipSpotMath`. Proof traffic with proof comps flows to the comp-blend path (raw-blend / certified-blend) which correctly uses the proof-only ebayMedian + PCGS guide + Greysheet. Proof traffic with NO proof comps and no guide / Greysheet returns null FMV with a sharper explanation citing "no proof comps; BU not substituted (would give a wrong number, not a missing one)".

- **Fix 2 -- weight sanity cap.** Add `MAX_PLAUSIBLE_WEIGHT_OZ = 200` constant to [src/utils/coinMetalProfile.js](src/utils/coinMetalProfile.js) and guard the integer-oz match in `detectWeightFromTitle`. Returns `null` for anything above 200 oz rather than silently rewriting "1000oz" to 1000. 200oz ceiling is generous enough to accept any retail bullion bar (100oz silver is the largest commonly-listed; the 1-tonne Perth Mint gold coin is one-of-a-kind, not retail). Refusing is safer than silently rewriting user input -- callers fall through to other detection paths or treat weight as unknown.

- **Fix 3 -- Greysheet-anchor BU fallback ladder.** Revise the bullion-no-comps fallback in [src/services/valuationService.js](src/services/valuationService.js#L213) to a 2-step ladder (BU only; proof skipped by `skipSpotMath`):
  1. If `greysheetVal != null && greysheetVal >= spotPrice * 0.8` -> `fmv = 0.7 * greysheetVal + 0.3 * spotPrice`, method `bullion-greysheet-anchor`. Greysheet is dealer wholesale (CDN), licensed and curated; when it sits meaningfully above spot it represents a real, defensible bullion FMV. The 30% spot weight keeps the number responsive to metal-price moves. The 80%-of-spot guard rejects nominal / stale Greysheet rows that would drag FMV well below current metal value.
  2. Otherwise -> legacy `bullion-spot-only` (FMV = spot, 0% premium). Unchanged behavior for the case where no anchoring is possible.

- **Documentation updates (this PR):** This BACKLOG entry; cross-reference note in #277H Phase 3 (below) explaining that the proof-specific slice ships here instead of being folded into the larger variant-disambiguation phase; FMV-mode section in [docs/memory/decision-engine-spec.md](docs/memory/decision-engine-spec.md) updated to describe the new `bullion-greysheet-anchor` method and the proof skip-gate.

**Deferred (NOT in this PR):**

- One-off admin DELETE for the phantom "1000oz gold libertad" Terapeak dataset (operator action after merge).
- Dataset-hygiene investigation for 2024 Mexico 1 oz Gold Libertad metalMismatch drops.
- prefilterStrikeSplit tuning for 2025 (new-year) coins.

**Acceptance:**

- 30 `rp-melt-floor` RED proof Libertads disappear from the next pricing-health run. Some proof coins with very thin pools may newly surface as YELLOW low-confidence (honest reporting -- previously masked by the false-positive FMV).
- "1000oz gold libertad" row either drops to ~$40 with low confidence (Fix 2 reroutes weight detection) or is filtered out entirely.
- Non-regression: 50-coin random pricing-health stays all-HEALTHY; existing `bullion-spot-premium` BU tests continue to pass.
- New tests pin the contract: proof + 10+ comps avoids spot-premium; proof + 0 comps + no anchors returns null with explicit explanation; BU + no comps + Greysheet >= 80% spot uses `bullion-greysheet-anchor`; BU + no comps + no Greysheet stays on `bullion-spot-only`; 1000oz title returns null weight; 100oz / 200oz / kilo titles unchanged.

**Files:** `src/services/valuationService.js`, `src/utils/coinMetalProfile.js`, `__tests__/coinMetalProfileWeightCap.test.js` (new), `__tests__/valuationServiceProofLadder.test.js` (new), `docs/BACKLOG.md` (this entry + #277H note), `docs/memory/decision-engine-spec.md`.

**Related:**

- #184 (proof pool isolation -- the necessary precondition this PR builds on).
- #260W (reverse-proof pool routing -- same rationale, different tier).
- #277H Phase 3 (variant-aware valuation roadmap -- the colorized / specialty premium-clamp work; this PR ships the proof-specific slice early under a stricter contract).
- #188 (original `bullion-spot-only` fallback -- retained as the bottom of the new ladder).

---

### #283H. Proof / RP bullion uses 30-day half-life like BU -- should use 90-day (collector-paced, not metal-paced) [P3 -- PRICING-ACCURACY] -- DONE 2026-06-20 (PR #169)

**Resolution (PR #169):** Shipped the 5-line override per spec. `computeWeightedMedian` now accepts `wantsProof` and `wantsReverseProof` and computes `halfLifeDays = (isBullion && !wantsProof && !wantsReverseProof) ? 30 : 90`.  Proof / RP bullion now uses the 90-day numismatic curve; BU bullion retains the 30-day curve unchanged.  Both `computeValuation` call sites updated to pass the new flags through.

`computeWeightedMedian` was added to `module.exports` for unit testing (production callers continue to go through `computeValuation`).  11 unit tests added in `__tests__/valuationServiceProofHalfLife.test.js` pinning: (a) the helper's dispatch directly (BU/proof/RP/numismatic combinations + back-compat default args + empty-pool contract) and (b) end-to-end via `computeValuation` for proof / RP / BU intent.  Test scenario: 4 stable comps at $200 sold 200 days ago + 1 fresh outlier at $400 sold today -- under 30-day half-life the fresh outlier dominates (median $400); under 90-day half-life the older comps push back (median $200).  Pinned at 228/228 across all related suites.

**Deferred for future evidence (this PR ships the override only):** open questions 1-3 below remain open.  No "proof-fmv-jumpy" classifier added to `pricing-health` yet; deferred to a separate observability ticket if needed.

---

**[Historical context]**

**Origin:** Surfaced during #282H deep-review discussion. With #282H merged, proof / RP bullion traffic correctly routes through `raw-blend` / `certified-blend` using a proof-only `ebayMedian`. That median is computed by `computeWeightedMedian()` in [src/services/valuationService.js](src/services/valuationService.js#L634-L640), which sets the recency half-life from a single boolean:

```js
const halfLifeDays = isBullion ? 30 : 90;
```

Every bullion query -- BU Silver Eagle, BU Gold Maple, Silver Libertad **Proof**, **Reverse Proof** -- shares the 30-day half-life. The 30-day choice is correct for BU (a generic Silver Eagle is just silver; its price moves with spot), but wrong for proof / RP, which are collector products whose price is driven by mintage, slab grade, and date desirability -- not silver / gold spot. A 2010 Silver Libertad Proof was ~$250 in 2022 silver and ~$250 in 2026 silver.

**Recency weight comparison** (`recencyWeight = 1 / (1 + daysSince / halfLife)`):

| Comp age | `halfLife=30` | `halfLife=90` |
|---|---|---|
| 0 days | 1.00 | 1.00 |
| 30 days | 0.50 | 0.75 |
| 90 days | 0.25 | 0.50 |
| 180 days | 0.14 | 0.33 |
| 365 days | 0.08 | 0.20 |

**Failure modes** (each one is hypothetical until validated with a follow-up health pass; the catastrophic "$127 for every proof date" bug from #282H is already gone):

1. **Thin proof pool with one fresh outlier.** 8 proof comps in the last year, seven at $180-$210, one fresh Best-Offer sale at $400. Under 30-day half-life the $400 comp weighs 0.91 and the year-old $190 comp weighs 0.07 -- weighted median pulls toward the outlier. Under 90-day half-life the older comps push back ~3x harder.
2. **Stale-but-correct comps effectively discarded.** Low-mintage dates (1992 Gold Libertad Proof etc.) often have 4 comps in 12 months. Under 30-day, only the 1-2 most recent dominate, leaving an effective 1-2-comp sample -- no smoothing of buyer-specific noise.
3. **Temporary metal-spike contamination.** If silver spikes 20% in a month, BU Silver Libertad should rally 20% (correct). Proof Libertad historically does not. But the same comps-aging math is applied to both pools, so a proof query mid-spike heavily weights the in-spike sales and reports a phantom 15-20% proof premium that decays as soon as spot reverts.

**Why this didn't surface in #282H validation:** The `rp-melt-floor` classifier in [scripts/lib/pricingHealthClassifiers.js](scripts/lib/pricingHealthClassifiers.js) fires on `method === 'bullion-spot-premium'`. Once #282H reroutes proof traffic to `raw-blend`, the classifier stops looking. FMVs are no longer catastrophically wrong, just noisier than they should be in the most-recent-sale direction. We do not currently have a classifier that catches "proof FMV moved >X% in 30 days without a comparable comp-volume change".

**Proposed change** (5-line override at L640):

```js
const halfLifeDays = (isBullion && !wantsProof && !wantsReverseProof) ? 30 : 90;
```

(`wantsProof` / `wantsReverseProof` would need to be passed through `computeWeightedMedian`'s call sites at L132-133 since those flags currently live in the outer scope.)

**Acceptance:**

- Re-run `pricing-health-full --filter "Libertad Proof"` before and after the change; capture FMV-stability delta (date-to-date FMV variance should narrow).
- Non-regression: BU Silver Eagle / Gold Maple / etc. health classification unchanged (30-day half-life retained for them).
- Add unit test pinning that proof intent on bullion uses 90d half-life and BU on bullion uses 30d.

**Open questions (deferred to pickup):**

1. Is 90 days the right number, or should proof default to the same 90d as numismatics, or to a wider window (e.g. 180d) to handle low-mintage dates with sparse comp history? Probably needs evidence from a follow-up pricing-health pass before deciding.
2. Should this also widen for `bullion-multioz` (5oz / 10oz collector pieces) and proof-bar variants, or strictly proof / RP?
3. Add a "proof FMV stability" classifier to `pricing-health` first (so a regression from the half-life change is observable), or ship the engine change with a manual before/after diff?

**Recommendation:** Land #282H, run libertad pricing-health daily for a week to gather evidence of failure mode (1) or (2), then open this ticket as a separate small PR with the override + tests + before/after report. Do NOT bundle with #282H.

**Files:** [src/services/valuationService.js](src/services/valuationService.js#L132-L133) (signature update for `wantsProof` / `wantsReverseProof` passthrough), [src/services/valuationService.js](src/services/valuationService.js#L634-L640) (`halfLifeDays` calc), `__tests__/valuationServiceProofLadder.test.js` (extend), `scripts/lib/pricingHealthClassifiers.js` (optional new "proof-fmv-jumpy" classifier).

**Related:**

- #282H (proof skip-gate; necessary precondition that proof traffic actually reaches `computeWeightedMedian` instead of the spot+premium override).
- #184 (proof pool isolation).

---

### #276H. `pricing-health-full.js` mislabels missing-credentials as "pipeline-leak" -- pre-flight credential probe needed [P3 -- TOOLING / OPERATIONS] -- DONE 2026-06-16 (PR #140)

**Origin:** First 25-coin pricing-health run after fresh checkout on this workstation. Every coin reported `pipeline-leak (N teak -> 0 comps)` and `null-fmv`, suggesting filter attrition. Root cause was empty `.env` values for `EBAY_APP_ID`, `EBAY_CLIENT_SECRET`, and `PCGS_API_KEY` -- the comp path never ran. The "pipeline-leak" label was misleading because comps were not *dropped*, they were never *fetched*.

**Issue:** `scripts/pricing-health-full.js` has no pre-flight check that upstream APIs are reachable. A missing-credentials environment burns full run time and looks like a pricing-pipeline regression in the output report.

**Fix (shipped on `fix/pricing-health-credential-preflight`):**

- Added a single `/api/price` probe after the `/api/health` check. Inspects `probe.ebay.us.error.message` and `probe.pcgs.limitations[]` for "credentials not configured" / "API key not configured" patterns.
- If detected, prints a `=== CREDENTIALS MISSING ===` block listing each missing service and exits with code `2` (distinct from `1` = server-down).
- Added `--skip-credential-check` flag so Terapeak-only flows can still be tested when upstream auth is intentionally absent.

**Acceptance:**

- Running with empty `.env` exits 2 with the named services in the missing list.
- Running with valid credentials proceeds to the normal sample loop without observable overhead beyond one extra HTTP call.
- `--skip-credential-check` flag bypasses the probe.

**Sizing:** ~35 lines added in `scripts/pricing-health-full.js#main`. No production changes.

**Related:**
- PR #140 (merged 2026-06-16): `fix/pricing-health-credential-preflight` branch.

---

---

### #249. Unattended Scheduler for Local Scraper Path [P3 -- OPERATIONS] -- BACKLOG

**Status:** Deferred. Phase 1 (dual-path scraper -- Surface laptop + Codespace fallback) will be added first. This entry covers the optional automation layer that runs the scraper on a schedule once the manual workflow is validated.

**Why deferred:** Per operator request, manual `--run` invocations for the first ~2 weeks of the local-scraper rollout. Build operator confidence, observe Akamai/eBay session behavior on residential IP, tune batch size and cadence empirically. Only then automate.

**Goal:** Hands-off scraping run on the local machine that:
1. Runs `--check` first; bails (with non-zero exit + log line) if the session is challenged or expired.
2. Runs `--run --limit N` against the priority queue.
3. Logs to a rotating file under `~/cpf-scraper/logs/`.
4. Surfaces failures without spamming success (push notification on `--check` fail, daily summary email/Slack on completion -- optional).

**Platform-specific plans:**
- **Windows / Surface Laptop:** Task Scheduler entry triggered nightly at a configurable hour (default 03:00 local). Wakes-from-sleep optional via "Wake the computer to run this task." Battery: skip if on battery and below 30%.
- **Mac (future):** `launchd` plist under `~/Library/LaunchAgents/com.cpf.scraper.daily.plist` (sample sketched in chat history for #248 session). Runs at next wake if Mac slept through the scheduled time.
- **Linux (future):** systemd user timer + service unit.

**Out of scope:**
- Codespace-side scheduling -- the codespace path is explicitly travel-only / ad-hoc; never automated.
- Multi-account / multi-region. One scraper per local machine, one cookie jar per machine.
- Cloud-hosted scheduler (Azure Function, GitHub Actions). Defeats the residential-IP fix that motivates the local-path approach.

**Pre-requisites (must land first):**
- Dual-path scraper PR (next in line) -- introduces `COOKIE_FILE` env override, runbooks for Surface + Codespace paths, and `scripts/cookie-health-check.py`.
- 2 weeks of stable manual operation from the local machine.

**Risks / open questions:**
- Surface goes on the road with operator -> scheduled run targets the wrong network (hotel WiFi, tether). Mitigation: scheduled job checks egress IP against a known-good prefix before running; if mismatch, skip.
- Cookie jar rotation mid-batch -> partial batch could land on a degraded session. Mitigation: scheduler runs `--check` between every N coins, halts on first challenge.
- Operator forgets the scheduled job exists, queue dries up silently. Mitigation: daily heartbeat ping (low-priority alert if 24h with no scrape activity in Cosmos audit log).

**Estimate:** Small (~150 lines incl. PowerShell scheduler script, docs, the IP-prefix safety guard).

**Open question:** Notification channel. Operator preferences unknown -- email, Pushover, Slack webhook, Discord, Windows toast. Defer to implementation time.

---

### #248. Freshness queue leaks A + B -- Medium-conf low-vol probe + dry-confirmed-thin escalation [P2 -- DATA-QUALITY] -- DONE 2026-06-03 (PR #100)

**Status:** Fixed via two surgical changes that close gaps left by #245 Fix A and #247:
1. `evidence-probe` action -- Medium-confidence `is_low_volume_candidate` entries that have never been runtime-touched (`refreshCount === 0`) are demoted to a single P3 page-1 probe instead of being queued as P0/P1 refresh.
2. `dryConfirmedThin` escalation -- a single dry refresh (`refreshCount >= 1 && lastRefreshNewComps === 0`) on a thin market (`compCount < THIN_MARKET_THRESHOLD`) marks `marketDepth = 'confirmed-thin'` immediately, instead of waiting for `CONFIRMED_THIN_REFRESHES` (=3) cycles.

**Problem:** Two related leaks in the freshness queue, both made visible by the 2026-06-03 safe-176 batch audit (the user's question: "shouldn't some of these fractional silvers be low signal or dormant?"):
- **Leak A (Medium-confidence low-vol):** The High-confidence evidence gate from #245 Fix A only fires on `identifier_confidence === 'High'`. Medium-confidence entries (74 P0 in the 2026-06-03 report -- e.g. `2024 American Gold Eagle 1oz Bu`, `2013 China 1oz Gold Panda`, `1993 China Half Oz Silver Panda`) flow straight through into P0 refresh on every cycle, even though the evidence index already flagged them as probable low-volume. They are not yet provably low-volume (Medium != High), but they also do not deserve P0 treatment. The correct action is one cheap page-1 probe, then re-classify based on runtime data.
- **Leak B (slow confirmed-thin escalation):** Today a thin entry must accumulate `refreshCount >= 3` to be marked `confirmed-thin` and dropped to the 90-day cadence. If a single live refresh on a 5-comp entry adds 0 new listings, that is already definitive proof the market is structurally thin -- waiting for 2 more refreshes burns 2x quota with zero information gain. 917 entries in the 2026-06-03 report match this single-cycle-confirmable shape (`refreshCount=0, 0<compCount<10`); they will compound the queue every two months under the old logic.

**Trigger location:**
- `src/services/freshnessClassifier.js:classify()` -- the `marketDepth` derivation for `compCount < THIN_MARKET_THRESHOLD` only checks `refreshCount >= CONFIRMED_THIN_REFRESHES`.
- `scripts/generate-freshness-report.js` -- the priority-action chain only checks `isHighConfLowVol`, not `isMediumConfLowVol`.

**Hard-number evidence** (report generated 2026-06-03T00:15Z against `data/terapeak-meta.json` post-#247):

| Metric | Value |
|---|---|
| P0 entries total | 731 |
| P0 with `refreshCount = 0` | 731 (100%) -- all P0 today are evidence-hydrated, never runtime-touched |
| P0 with `identifier_source = historical_evidence_index` | 656 (90%) |
| P0 with `is_low_volume_candidate && confidence === 'Medium'` | **74** (these get demoted to evidence-probe/P3 by Leak A fix) |
| P0 with `is_low_volume_candidate && confidence === 'High'` | 0 (already handled by #245 Fix A) |
| All-priority candidates for single-cycle confirmed-thin (`refreshCount=0, 0<compCount<10`) | **917** (these will resolve to `confirmed-thin` after 1 probe instead of 3 under Leak B fix) |

**Top 5 examples (Leak A, would be demoted to evidence-probe/P3):**

| compCount | refreshes | searchTerm |
|---:|---:|---|
| 34 | 0 | 2006 Canada Half Oz Silver Maple Leaf |
| 66 | 0 | 2003 Mexico Tenth Oz Silver Libertad |
| 18 | 0 | 2024 American Gold Eagle 1oz Bu |
| 14 | 0 | 2013 China 1oz Gold Panda |
| 14 | 0 | 1993 China Half Oz Silver Panda |

**Top 5 examples (Leak B, would resolve to confirmed-thin in 1 cycle):**

| compCount | priority | identifier_source | searchTerm |
|---:|---|---|---|
| 1 | P3 | fallback_live | 2003 China Quarter Oz Gold Panda |
| 1 | P3 | fallback_live | 2006 Canada Twentieth Oz Gold Maple Leaf |
| 1 | P3 | fallback_live | 2019 Canada Half Oz Gold Maple Leaf |
| 1 | P3 | historical_evidence_index | Perth Lunar 1997 Ox Gold Half Oz |
| 1 | P3 | fallback_live | 2024 American Gold Eagle Half Oz Bu |

**Why it matters:**
- Leak A: 74 P0s per cycle wasted on entries the evidence index already half-flagged. Equivalent to a 10% phantom-budget tax on every P0 batch.
- Leak B: each affected entry burns 3x the quota and 3x the bot-detection exposure before settling on the same `confirmed-thin` verdict. Compounds in lock-step with the queue size.
- Both interact with PR #98 / migration #246: the cleaner the meta gets, the more these long-tail wastes dominate.

**Fix (two-part, surgical):**

1. `src/services/freshnessClassifier.js`:
   - New helper `_isMediumConfidenceLowVolEvidence(meta)` (parallel to existing `_isHighConfidenceLowVolEvidence`).
   - `classify()` market-depth branch: escalate to `confirmed-thin` if `refreshCount >= CONFIRMED_THIN_REFRESHES OR (refreshCount >= 1 AND lastRefreshNewComps === 0)`.
   - Export the new helper.
2. `scripts/generate-freshness-report.js`:
   - Mirror the `dryConfirmedThin` rule in market-depth derivation (so report and classifier stay in lock-step -- avoids the Fix-D-class wiring oversight).
   - After existing `evidenceLowVolSkip` branch, add `evidenceProbeNeeded = isMediumConfLowVol && refreshCount === 0` and a new action branch `{ actions: ['evidence-probe'], priority: 'P3' }`.

**Files:**
- MOD `src/services/freshnessClassifier.js` (~30 lines incl. helper, comment, classify() change, export)
- MOD `scripts/generate-freshness-report.js` (~20 lines incl. mirror of marketDepth logic + new evidence-probe branch)
- NEW `__tests__/freshnessReportEvidenceGates.test.js` -- 12 assertions covering: Medium-conf low-vol demotion at refreshCount=0, no demotion at refreshCount>=1, High-conf path unchanged, viable bullion unaffected, dryConfirmedThin at refreshCount=1 + lastRefreshNewComps=0, NOT dryConfirmedThin if lastRefreshNewComps>0, classic refreshCount>=3 path preserved, report-classifier parity, helper boundary cases.
- MOD `__tests__/freshnessReport.test.js` -- "LowSignalMarketData -- few comps" expectation updated: Medium-conf low-vol + refreshCount=0 now asserts `evidence-probe` (P3) instead of `monitor-refresh`. Behavioral change, not a regression.

**Expected impact:**
- 74 P0 entries -> demoted to P3 evidence-probe immediately (10% P0 queue reduction).
- 917 thin candidates -> resolve to `confirmed-thin` in 1 cycle vs 3 (~67% quota savings on the long-tail thin band over a refresh window).
- Note: evidence-probe at P3 is NOT run by default by `scripts/terapeak-export.py` (it only runs P0-P2 unless `--include-thin` is passed). That is the desired behavior -- probes are explicit, not automatic.

**Out of scope:**
- `Low` confidence evidence (none in current report). Same shape as Medium could be added later as `evidence-probe` if useful.
- Cosmos-hydrated entries. They have non-zero `refreshCount` so they bypass the evidence-probe gate naturally.
- Re-classifying entries that already passed through the old logic. The fix is forward-only; the next report regeneration will surface the corrected priorities.

**Sequence dependency:** None. Independent of PR #98 and #247 (which is already merged).

**Reference investigation (2026-06-03):** Counts derived inline from `cache/freshness-report.json` (4,666 datasets):
```js
const r = require('./cache/freshness-report.json').datasets;
const p0 = r.filter(d => d.priority === 'P0');                                  // 731
const p0LowVolMed = p0.filter(d => d.identifiers?.is_low_volume_candidate && d.identifiers?.identifier_confidence === 'Medium'); // 74
const probeCandidates = r.filter(d => d.priority !== null && (d.refreshCount || 0) === 0 && d.compCount > 0 && d.compCount < 10); // 917
```

---

### #247. Deep-Paginate Over-Triggers on Evidence-Hydrated Entries [P2 -- DATA-QUALITY] -- DONE 2026-06-02

**Status:** Fixed via 1-line gate change in `scripts/generate-freshness-report.js` (added `&& refreshCount >= 1`). Regression coverage in `__tests__/freshnessReportDeepPaginate.test.js` (4 cases incl. the critical Python-stamped `lastRefreshAt`-only case). Live verification: `deep-paginate` count dropped 407 -> 0 immediately. The 407 entries remain queued via `refresh` and will graduate to deep-paginate naturally on the next cycle once `refreshCount >= 1`.

**Problem:** Freshness triage flags 407 datasets as `deep-paginate` even though they have **`refreshCount = 0`** -- the runtime scraper has never successfully touched them. Their `compCount` values (50-587) come entirely from the `historical_evidence_index` hydration, not from a live page-1 fetch. Deep-paginating them risks spending budget on multi-page scrapes against eBay searches whose underlying listings may no longer exist / may have been re-keyed.

**Trigger location:** `scripts/generate-freshness-report.js:315` (gate `if`; line 314 is the comment)
```js
if (compCount >= 50 && !hasDeepAt && marketDepth === 'viable') {
  actions.push('deep-paginate');
}
```
The gate trusts `compCount` regardless of whether it came from runtime data or evidence-index hydration.

**Hard-number evidence** (report generated 2026-06-02T02:16Z against `data/terapeak-meta.json` at commit `6ce0784`, post-#245):

| Metric | Value |
|---|---|
| Total `deep-paginate` flagged | 407 |
| Of those, `refreshCount = 0` | 407 (100%) |
| Of those, `identifier_source = historical_evidence_index` | 407 (100%) |
| Of those, `hasDeepAt = true` | 0 (gate correctly suppresses re-deep) |
| Of those, `lastRefreshAt` set but `page1At` null (Python-stamped only) | 217 (53%) |
| Of those, neither `lastRefreshAt` nor `page1At` set (pure evidence hydration) | 190 (47%) |
| compCount distribution | 50-99: 213 \| 100-199: 74 \| 200-499: 119 \| 500+: 1 |

**Top 5 examples (all `refreshCount=0`, all `deepAt=null`, all sourced from evidence index):**

| Comps | newestSale | Term |
|---|---|---|
| 587 | 2026-05-02 | Silver Round 1oz Generic |
| 387 | 2026-05-02 | Australian Lunar Silver 1oz Generic |
| 332 | 2026-05-01 | 1982 Mexican Silver Libertad 1oz |
| 325 | 2026-05-03 | Chinese Silver Panda 1oz Generic |
| 323 | 2026-05-?? | Perth Lunar 2016 Monkey Silver 1oz |

The comp counts are *plausible* (these are very common eBay listings) -- this is not a bad-data problem. It's a **dispatch sequencing problem**: deep-pagination should only fire after the cheap page-1 refresh has confirmed the listings still exist on the live marketplace.

**Why it matters:**
- Wastes scrape budget: a deep-pagination run is 5-10 page-loads vs. 1 for page-1.
- Risks bot-detection bursts on stale search terms (cf. INC-004).
- If the evidence-hydrated `compCount` doesn't match what eBay currently surfaces, the deep scrape will dredge up either nothing (wasted) or noise (wrong listings under a re-keyed search term -- cf. #246 duplicates).

**Fix (small):** Add `refreshCount >= 1` to the deep-paginate gate in `scripts/generate-freshness-report.js`:
```js
// Deep-paginate: viable + >=50 comps + not yet deep-paged + at least one runtime-confirmed page-1
if (compCount >= 50 && !hasDeepAt && marketDepth === 'viable' && refreshCount >= 1) {
  actions.push('deep-paginate');
}
```

**Do NOT use `entry.page1At` as the gate.** It is *not* equivalent to `refreshCount >= 1`. The JS terapeak route writes `page1At`; the Python scraper's report path writes only `lastRefreshAt`. Post-Fix D (PR #86), `refreshCount` increments on *either* signal, so it is the canonical "has been runtime-touched" marker. Of the 407 flagged entries, 217 (53%) have `lastRefreshAt` only -- gating on `page1At` would still over-trigger on every one of those. This is the exact wiring-oversight class of bug logged as INC-011; do not repeat it.

After the cheap page-1 refresh runs on these entries (which they're already queued for via `refresh` / `refresh-urgent`), they naturally graduate to `deep-paginate` on the next report -- in the correct sequence.

**Expected impact:** 407 -> ~0 `deep-paginate` immediately. The 407 stay in the `refresh` queue (where they already also are -- the current report shows their action as `refresh+deep-paginate`, so neither goal is lost). Over the next 1-2 scrape cycles, the ones that genuinely have viable depth will re-enter `deep-paginate` legitimately with `refreshCount > 0`.

**Files:**
- MOD `scripts/generate-freshness-report.js` (1-line gate change)
- NEW `__tests__/freshnessReportDeepPaginate.test.js` -- four assertions:
  1. `refreshCount=0, compCount=500, deepAt=null, page1At=null, lastRefreshAt=null` (pure evidence hydration) -> action does NOT include `deep-paginate`.
  2. `refreshCount=0, compCount=500, deepAt=null, page1At=null, lastRefreshAt=<recent>` (Python-stamped only, 53% of current flagged set) -> action does NOT include `deep-paginate`. **Critical regression case** -- gating on `page1At` instead of `refreshCount` would let this through.
  3. `refreshCount=1, compCount=500, deepAt=null` -> action DOES include `deep-paginate`.
  4. `refreshCount=0, compCount=500, deepAt=null, page1At=null, lastRefreshAt=null` -> action set still includes the pre-existing `refresh` (or `refresh-urgent`) entry. The fix must be surgical to the `deep-paginate` push and not affect other actions.
- Verify: re-run `node scripts/generate-freshness-report.js`, expect "deep-paginate" count to drop from 407 to a small number (whatever subset has `refreshCount >= 1` and no `deepAt`).

**Out of scope:**
- Cosmos-hydrated entries are also evidence-only-ish but they at least come from a prior runtime scrape, so they have non-zero `refreshCount`. No change needed there.
- Don't fix in `freshnessClassifier.js`'s `shouldSkipRefresh()` -- this is a report-only action, not a skip decision. The classifier doesn't currently emit `deep-paginate`; only the report does.

**Sequence dependency:** None. Can land independently of #246.

**Reference investigation (2026-06-02):** A one-off node script (not committed, lived in tmpfs during the diagnostic session) loaded `cache/freshness-report.json`, filtered for entries whose `actions` array contained `deep-paginate`, then cross-referenced each against `data/terapeak-meta.json`. Findings: 100% of the 407 flagged had `refreshCount=0` and `identifier_source=historical_evidence_index`. The 217/190 split between `lastRefreshAt`-only and pure-evidence is reproducible by walking the same JSON pair. To re-derive: load both files, filter the report by `(e.actions || []).includes('deep-paginate')`, then for each filtered key check `meta[key].lastRefreshAt` and `meta[key].page1At`.

---

### #185. World Proof Greysheet Year-Specific Fallback [LOW -- DEFERRED]

**Status (May 31, 2026):** Considered for the #24/#198/#185 PR batch but deferred -- design work needed to define the year-specific proof lookup API path (no clean way to construct a year-specific proof query without a PCGS number, which `fetchTypePrice()` doesn't have). Tracked here for future spike.

**Problem:** When a proof query has no mapped Type GSID, the Greysheet blend falls through to the MS Type entry, producing MS wholesale instead of proof pricing.

**Background:** Catalog walks (verified 2025-01-27 and 2026-04-19, recorded in `greysheetTypeMap.js`) confirm Greysheet has **no proof Type entries** for: Gold Krugerrand (all weights), Kookaburra, Philharmonic (silver + gold), Gold Maple Leaf. These cannot be fixed by adding map entries -- the upstream data does not exist. Silver Krugerrand Proof (GSID 373710) is already mapped.

**Remaining work:** Year-specific proof fallback in `fetchTypePrice()`. When a proof finish is detected, no proof GSID is mapped, and the query includes a year:
1. Look up the year-specific proof GSID via `GetPricingRequest`
2. If found, use year-specific proof pricing instead of MS Type
3. If no year, keep MS Type behavior but flag as imprecise

**Trade-offs:** Helps only when (a) a year is present and (b) Greysheet has the specific year's proof. Kookaburra / Philharmonic may yield nothing even with a year. Low expected hit-rate -- consider closing as WONTFIX if proof-blend coverage becomes adequate from eBay/Terapeak comps alone.

**Files:** `src/services/greysheetService.js` (`fetchTypePrice`)

---

## Scraper Performance

### ~~#200. Sort-Skip Optimization in Terapeak Scrapers [DONE]~~

Both `terapeak-export.py` and `sales-aggregator.py` now skip re-sorting when the "Date sold" column is already confirmed descending. A module-level `_sort_confirmed` flag persists across pages; validated by date-order check after CSV write. Resets on browser recycle, bot-block, or crash recovery.

**Merged:** `d08f63a` (May 18)

---

## Infrastructure & Automation

### ~~#201. Admin User Role System [DONE]~~

Delivered in PR #60 (`774f136 feat(auth): admin role + audit log + login hardening`) plus PR #61 (`4f5341b feat(audit): auto-provision Cosmos admin-audit container`). `authService.js` exposes `grantAdmin`/`revokeAdmin`/`listAdmins`, `isAdmin` flag on accounts and tokens, `middleware/requireAdminOrKey.js` accepts JWT-with-admin or `x-api-key`, `server.js` L195-209 bootstraps from env, `scripts/grant-admin.js` CLI, audit log writes username/userId for JWT path. Tests in `__tests__/authServiceAdmin.test.js`.

**Deferred follow-ups tracked separately:** #216 (self-service UI), #218-224 (S3/S4 review findings).

---

### ~~114. Cookie Blob Persistence [MEDIUM] -- CLOSED: WONTFIX 2026-11-03~~

**Resolution (2026-11-03):** Closed by owner decision, not because the code changed. Persisting eBay session cookies in blob storage is not pursued: after a hard challenge `docs/memory/anti-bot-operations.md` requires an interactive re-login and live probe (H) or a cookie file refreshed after the incident (W), and the H operator keeps its cookie jar on local disk (`COOKIE_FILE`).

**Problem:** eBay cookies expire when codespace restarts. Manual CAPTCHA solve required every session.

**Fix:**
- Save `cache/ebay_cookies.json` to Azure Blob on successful login
- Restore on codespace start
- Sessions last 24-48h, skip re-login if fresh
- Reduces CAPTCHA frequency from every session to every 24-48h

**Files:** `scripts/terapeak-export.py`, `scripts/vnc-login.py`, new blob upload/download helper

---

### 115. GitHub Actions Scheduled Aggregation [LOW -- long-term]

**Problem:** Scraping requires manual codespace start + CAPTCHA. Automating the non-CAPTCHA parts reduces friction.

**Design:**
- Weekly cron starts codespace, restores cookies from blob, checks validity
- Valid cookies: auto-runs stale refresh, commits, pushes, stops codespace
- Expired cookies: sends push notification (GitHub Mobile / Slack) for CAPTCHA
- Only manual part is 30-second CAPTCHA solve when cookies expire

**Depends on:** #114 (Cookie Blob Persistence)

---

### ~~116. Add Test + Lint Gate to CI Pipeline [DONE]~~

Split CI workflow into `test` + `deploy` jobs. Test job runs full `npm ci` + `npm test`; deploy depends on test passing. Lint step deferred to #118.

**Commit:** `9738bda` (May 12)

---

### ~~117. Enable Branch Protection on main [DONE]~~

Classic branch protection rule added: require `test` status check, require PR before merging (0 approvals), require up-to-date branches, block force-push and deletions.

**Configured:** May 12 (GitHub Settings)

---

### ~~118. Add ESLint Configuration [DONE]~~

Installed ESLint with flat config (`@eslint/js` recommended rules, CommonJS sourceType, Node/Jest globals). Added `npm run lint` script. Fixed all blocking errors: `const` reassignment bug in `numistaService.js`, 5 duplicate keys in `mintages.js`. 83 `no-unused-vars` warnings remain (non-blocking).

**Merged:** PR #2 (May 12)

---

### ~~119. Add Dependency Security Scanning to CI [DONE]~~

Added `npm audit --audit-level=high` step to CI (xlsx excluded -- unmaintained, no fix). Added `dependabot.yml` for weekly npm + GitHub Actions scanning. Upgraded axios 1.15→1.16, express-rate-limit updated. Added `pull_request` trigger to CI workflow so checks run on PRs.

**Merged:** PR #1 (May 12)

---

### ~~120. Structured Logging [LOW -- long-term] -- CLOSED: SUPERSEDED BY #300W 2026-11-03~~

**Resolution (2026-11-03):** `pino` is now a dependency, `src/utils/logger.js` provides the structured logger and injects the request correlation ID from `src/middleware/requestId.js`, and `src/middleware/requestLogger.js` logs API request completion (#290W, #300W phase 1). Migrating the remaining `console.*` calls is tracked under the later phases of #300W.

**Problem:** All logging is raw `console.log`/`console.warn` across 10 services and 9 routes. No structured format, no log levels, no correlation IDs. Production debugging requires Azure log stream with manual grep.

**Fix:**
- Adopt `pino` (fast, JSON-structured, low overhead)
- Add request correlation ID middleware (X-Request-ID header)
- Replace `console.*` calls incrementally (service-by-service)
- Configure Azure App Service to ingest JSON logs

**Files:** All service + route files, new `src/utils/logger.js`

---

### 121. Wire Copilot Agents to CI [LOW -- long-term]

**Problem:** 12 Copilot agents exist (security review, code review, pre-commit) but only run on manual invocation. No automated trigger on PR creation.

**Fix:**
- Add GitHub Actions workflow triggered on `pull_request` that invokes Copilot code review
- Leverage `security-review.sub.agent.md` + `code-reviewer.approval-gated.agent.md` via Copilot PR review
- Evaluate GitHub Copilot for PRs (auto-review) as alternative to custom workflow

**Files:** `.github/workflows/` (new workflow), agent configs

---

## Numismatic Data Gaps

Items below were tracked only in repo memory until now. Imported May 31, 2026 during backlog reconciliation. Numbers preserved from memory unless noted.

### 43. Clad Kennedy Half Dollars (1971-2024) [P2]

**Problem:** Zero Terapeak coverage for clad Kennedys. Only 1964 (90% silver) and 1970-D (40% silver) have data.

**Fix:** Scrape generic clad Kennedy file plus key dates (1972 no FG, 1976 bicentennial, proof-only years).

---

### ~~44. 40% Silver Kennedy D-Mints (1968-D, 1969-D) [DONE]~~

Both `data/terapeak/1968-D_Kennedy_Half_Dollar_40_Silver.csv` and `data/terapeak/1969-D_Kennedy_Half_Dollar_40_Silver.csv` exist. Verified May 31, 2026.

---

### ~~45. Walking Liberty Common Dates [P3] -- CLOSED: OBSOLETE 2026-11-03~~

**Resolution (2026-11-03):** The generic datasets are now populated: `data/terapeak-meta.json` records 50 comps for `generic half liberty walking` and for `dollar generic half liberty walking`, and many year-specific Walking Liberty files exist.

**Problem:** Key dates covered (1916, 1916-S, 1919-D, 1921 all mints, 1938-D). Many common dates (1917-1939) lack year-specific files. Generic file only 27 rows.

**Fix:** Scrape common-date year-specific files; refresh generic with broader terms.

---

### ~~46. Franklin Half Dollar D/S-Mint Gaps [DONE]~~

`data/terapeak/` now has 1948-D through 1952-D (and beyond), plus 1948-S, 1950-S, 1951-S, 1952-S files. Coverage gap closed. Verified May 31, 2026.

---

### ~~47. Barber Half/Quarter/Dime Generics [P3] -- CLOSED: OBSOLETE 2026-11-03~~

**Resolution (2026-11-03):** The generic datasets are no longer nearly empty: `data/terapeak-meta.json` records 50 comps each for `barber generic quarter`, `barber dime generic`, and `barber dollar generic half`, plus 57 for `barber quarter` and 28 for `barber dime`.

**Problem:** Generic files nearly empty (2-5 rows).

**Fix:** Fresh scrapes for Barber Half, Quarter, and Dime generics with refined search terms.

---

### ~~48. Mercury Dime Generics [P3] -- CLOSED: OBSOLETE 2026-11-03~~

**Resolution (2026-11-03):** `data/terapeak-meta.json` records 46 comps for `dime generic mercury`, and year-specific Mercury dime files exist.

**Problem:** Generic file only 34 rows. Common dates lack year-specific files.

**Fix:** Generic refresh + common date year-specifics (covered by #72 done for some years).

---

### ~~49. Washington Quarter Silver Generics [P3] -- CLOSED: OBSOLETE 2026-11-03~~

**Resolution (2026-11-03):** `data/terapeak-meta.json` records 50 comps for `generic quarter silver washington`, and year-specific Washington quarter files exist.

**Problem:** Generic file only 27 rows. Only key dates (1932-D, 1932-S) have dedicated files.

**Fix:** Generic refresh + common-date files (partially covered by #73).

---

### ~~83. Gold Page 2 Enrichment for Existing 50-Row CSVs [WONTFIX 2026-07-05]~~

**Original problem:** 8 gold coins qualified for page-2 deep pagination: 1986 AGE 1oz, 2024 AGE 1/10oz, 2025 AGE 1oz/1/10oz, AGE Generic 1oz/1/10oz, Gold Libertad Generic 1oz/1/2oz.

**Resolution (2026-07-05):** Closed as WONTFIX for the same reason as S5. Of the 8 listed items:

- 3 are 1oz AGE (US bullion, better signal) but still bound by the same eBay coverage ceiling documented in #263 ("~40-50% graded share" is already the ceiling; adding more page-2 rows does not create new sold volume that doesn't exist).
- 3 are fractional AGE (1/10oz) -- per #263, tracks the same low-signal pattern as foreign fractional gold.
- 2 are Gold Libertad Generic -- per #263, essentially all raw with 1-10 rows per series.

The automated freshness loop already deep-paginates datasets that legitimately warrant it (`compCount >= 50` gate in [scripts/generate-freshness-report.js](../scripts/generate-freshness-report.js), with #248's dry-refresh escalation preventing wasted probes). Explicitly running `terapeak-page2.py` on these 8 items is duplicative of what the operator already does when the datasets meet the criteria.

---

### ~~84. Gold Page 2 for New CSVs from S5 [WONTFIX 2026-07-05]~~

**Original problem:** Any year-specific gold CSV from S5 (Gold Libertad/Panda/Eagle) that crossed 50 rows would need a page-2 follow-up.

**Resolution (2026-07-05):** Cascades from S5 (WONTFIX 2026-07-05). With S5 closed and the freshness loop's dry-refresh escalation (#248) + automatic deep-paginate promotion in `generate-freshness-report.js`, this item has no residual manual work. New gold year-specifics that legitimately cross 50 rows will be picked up by the operator without an explicit backlog task.

---

### ~~226. Gold Libertad Year-Specific Re-Scrape -- Thin Comp Data [WONTFIX 2026-07-05]~~

> Originally memory #185 -- renumbered to avoid collision with backlog #185 (World Proof Greysheet Fallback).

**Original problem:** Gold Libertad year-specific datasets had <10 gold comps surviving after metal/weight filtering; 2019 hit 100% attrition; most others 93-96%. Fix proposal: re-scrape with gold-specific search terms, target 20-50 gold-only comps per year, scope ~45 CSVs.

**Original evidence:** pricing-health Libertad run May 9, 2026. RED: 2024 (95.5%), 2023, 2022, 2019, 2016 (95.7%), 1992 (93.8%).

**Resolution (2026-07-05):** Closed as WONTFIX. The 20-50 comps/year target is unreachable because the underlying trade flow is not on eBay:

- Per #263 (2026-06-29 measurement): "foreign / fractional gold (Krugerrand, fractional Panda, Libertad) is essentially all raw with sample sizes of 1-10 rows per series" -- 10 is the empirical ceiling, not 20-50.
- Better search terms do not create supply that isn't there. The 93-96% attrition is a data-source symptom, not a filter/query problem.
- The freshness classifier + operator already probe these stubs organically and escalate to `confirmed-thin` via #248 (PR #100), so no manual re-scrape effort adds value.

Remaining raw-gold FMV coverage is addressed by the spot+premium fallback path in #263's Fix #2 (currently a separate open item), not by re-scraping eBay.

**Related:** #263 (raw / ungraded gold coverage), S5 (WONTFIX 2026-07-05), #248 (PR #100 dry-confirmed-thin).

---

### ~~227. Silver Libertad Proof Year-Specific Re-Scrape -- Thin Comp Data [DONE 2026-05]~~

> Originally memory #186 -- renumbered to avoid collision with backlog #186 (Bulk Evaluator FMV Divergence -- DONE).

**Original problem:** Silver Libertad Proof datasets mixed BU and Proof comps; variant filter removed BU leaving 3-4 proof comps.

**Resolution (2026-07-05 audit):** Marked DONE. Three independent workstreams that together closed this item:

- **Data refresh** -- commit `3fe319a` "data: Silver Libertad Proof refresh - 17/19 completed" landed the re-scrape for 17 of the ~19 in-scope year files with proof-specific search terms.
- **Underlying pricing signal fix** -- PR **#254** ("fix(#254): Live eBay Tracker + Price History silent-drops the proof signal") addressed the classification path where proof comps were being dropped downstream of the scrape, which was the actual FMV divergence root cause the re-scrape was trying to work around.
- **Recency tuning** -- commit `6c4fca7` "#283H: proof / RP bullion uses 90-day recency half-life (not 30-day)" widened the recency window so the smaller proof sample sizes carry more effective weight in FMV.

Remaining year-specific proof CSVs that still show thin comps fall to the same freshness-classifier confirmed-thin path as any other genuinely low-volume market.

**Related:** #24 (proof Libertad search term quality), #109 (Greysheet proof support -- DONE), #254, #283H.

---

## Pricing Accuracy -- Additional Open Items

### ~~168. ASE Type 1 -- 97% yearMismatch Attrition [DONE]~~

`data/terapeak/2021_American_Silver_Eagle_Type_1.csv` exists -- Type 1 / Type 2 disambiguation dataset is in place. Combined with #165 (yearMismatch relaxation) and #180 (Type variant detection), root cause closed. Verified May 31, 2026.

---

### ~~170. 1870-CC Seated Liberty Half -- Suspect $29 FMV [DONE -- data gap closed]~~

Dedicated `data/terapeak/1870-CC_Seated_Liberty_Half_Dollar.csv` exists; `src/data/keyDates.js` L131 has `{ series: 'seated liberty half dollar', year: 1870, mint: 'CC', tier: 'key' }` ensuring key-date weighting. Verified May 31, 2026.

**Note:** If a $29 FMV symptom reappears post-data, file as a new pricing item (likely filter regression, not data).

---

### ~~#184. American Platinum Eagle 1oz Cross-Route FMV Divergence [DONE]~~

Platinum metal detection wired through the shared pipeline: `coinMetalProfile.js` recognizes Platinum Eagle (verified by `__tests__/coinMetalProfile.test.js`), `applyFilters.test.js` L579 confirms `detectMetalFromTitle('2024 American Platinum Eagle 1 oz') === 'platinum'`, and `buildKeywords` adds `-silver -gold` exclusions for platinum series (`__tests__/coinSearch.ebayKeywords.test.js` L199). Both routes now share the same metal detection path.

**Follow-up (optional):** Add an explicit Platinum Eagle row to `crossRouteConsistency.test.js`. Track as a separate item if regression risk warrants.

---

### ~~225. Normalize "Suisse" Out of PAMP Brand Before Tokenization [DONE]~~

`src/data/barSeries.js` L95: `const key = brand.toLowerCase().replace(/\s+suisse$/i, '');` -- trailing "Suisse" stripped before lookup/tokenization. Verified May 31, 2026.

---

### #261W. Fractional Gold Maple Leaf -- 1/10 and 1/20 oz Pools Collide, FMV $4,987 (10-50x too high) [P1 -- BUG] -- DONE 2026-06-17

**Status:** Fixed in `src/services/ebayService.js`. Both the comp filter and the comp scorer now scale the melt-sanity ceiling by `expected.weight` instead of using a flat full-oz multiplier. Regression test added at [__tests__/fractionalGoldMeltCeiling.test.js](__tests__/fractionalGoldMeltCeiling.test.js) (13 cases covering filter, scorer, boundary, $50 floor, and 1 oz no-op).

**Symptom (discovered 2026-06-04 pricing-health top-100):**
- `Canada 1/10 Gold Maple Leaf`: FMV=$4986.93, conf=92, comps=145, method=`bullion-spot-premium`
- `Canada 1/20 Gold Maple Leaf`: FMV=$4986.93, conf=92, comps=145, method=`bullion-spot-premium`
- Expected: 1/10 oz ~$300-400, 1/20 oz ~$150-200 at June 2026 gold spot. Identical `compCount=145` for both confirmed the same pool was leaking through.

**Root cause (investigation):**
Hypotheses A (weight regex confusion) and B (greysheet map gap for 1/20 oz) were both ruled out:
- `detectWeightFromTitle` regex explicitly enumerates `(1/20|1/10|1/4|1/2)` -- correctly distinguishes them.
- Greysheet entry for 1/20 oz is missing (documented at `data/greysheetTypeMap.js#L50`) but Terapeak is the comp source for these queries, not Greysheet.

Actual cause: two parallel sites used a melt ceiling based on **full-oz melt** instead of **expected-weight melt**.

| Site | Old check | Effective ceiling at $5k/oz spot, 1/20 oz query |
|---|---|---|
| Filter `applyFilters` ~L1010-1024 | `meltPerOz * 1.8` | $9,000 (let 1-oz comps at $5k through) |
| Scorer `scoreMatch` ~L711-714 | `meltPerOz * 2` | $10,000 (no `price-exceeds-melt` penalty) |

For 1/20 oz queries, the old ceilings were `1.8 / 0.05 = 36x` and `2 / 0.05 = 40x` the **expected**-weight melt -- absurdly loose at any spot price; the bug only surfaced visibly once gold spot rose enough that 1-oz comp prices fell under the flat ceiling.

**Fix:**
```js
// Filter
const meltCeiling = Math.max(expected.meltPerOz * expected.weight * 5, 50);
// Scorer
if (comp.totalUsd > expected.meltPerOz * expected.weight * 5 && !detectWeightFromTitle(tLow)) { score -= 20; ... }
```

5x of expected-weight melt is generous enough for typical fractional premiums (1/20 oz gold often carries 100-300% premium over melt). $50 floor keeps the filter tolerant for cheap silver fractionals.

**Verification:**
- `__tests__/fractionalGoldMeltCeiling.test.js`: 13/13 pass
- `applyFilters` / `applyFiltersRegression` / `scoreMatchWeight` / `fractionalGoldMeltCeiling`: 117/117 pass
- Full suite: 3575/3576 (only #273H flake in `terapeakDataIntegrity`, unrelated, 105/105 in isolation)
- The pre-existing `applyFilters -- melt ceiling (fractional)` test at `__tests__/applyFilters.test.js#L149-162` still passes because the new `Math.max(..., 50)` floor (= $50) covers the silver-eagle 0.25 oz @ $30/oz case (raw = $37.50, floored to $50).

**Impact closed:**
- Fractional Gold Maple Leaf 1/10 and 1/20 oz pools no longer collide.
- Same fix applies generically to all fractional bullion: Gold Eagle, Britannia, Krugerrand, Panda fractional, etc.

**Related:** PR #33 (5% weight tolerance for filter), #266W (port same pattern to scorer -- this PR completes the filter+scorer parity by also fixing the melt-sanity branch in both), #244 (telemetry made the discovery possible).

**Files:**
- `src/services/ebayService.js` (filter + scorer, with `#261W` comment markers)
- `__tests__/fractionalGoldMeltCeiling.test.js` (new, 13 cases)

---

### #262W. pricing-health-full.js classifier misses obvious RED issues [P2 -- TOOLING] -- DONE 2026-06-17
- **Symptom**: `scripts/pricing-health-full.js` rated the top-100 run "HEALTHY" (99 GREEN / 1 YELLOW / 0 RED) when it should have surfaced at least 3 RED items:
  - 2023 Reverse Proof Morgan returning silver melt (caught only as YELLOW low-confidence; the 73%-below-expected FMV was not flagged).
  - Canada 1/10 and 1/20 Gold Maple Leaf returning identical $4986.93 (not flagged at all).
- **Root cause**: Classifier rules only flag `attritionPct > threshold` and `confidence < 30`. They do not:
  - Compare related-dataset FMVs (1/10 vs 1/20 vs 1/4 vs 1/2 should be monotonically increasing by weight).
  - Compare FMV to a sanity floor (e.g., RP Morgan should never return melt-only when 150 RP-tagged comps exist).
  - Cross-reference `dealerPremiums.js` benchmark bands (the #196 drift monitor exists separately but is not called from pricing-health-full).
- **Missing data point**: The "ADMIN_API_KEY required for `--full` mode" is not documented in `.github/agents/pricing-health.agent.md`. A missing key silently produces "0 datasets tested -> HEALTHY". Add a hard precondition check.
- **Proposed fix**:
  1. Add a fractional-collision check: for any pair of `{series, weight=A/B}` and `{series, weight=A/(B*2)}` datasets, flag RED if FMVs are within 1% of each other.
  2. Add a melt-floor sanity check: for any RP/proof intent with >=10 surviving Terapeak comps, flag RED if final FMV is within 10% of spot+5% (the bullion-spot-premium method should not win when proof comps exist).
  3. Integrate `dealerPremiums.js` band check directly (call `computePremium` and flag RED if outside the band).
  4. Hard-fail at startup if `--full` mode is set and `ADMIN_API_KEY` is unset.
  5. Update `.github/agents/pricing-health.agent.md` Prerequisites section to call out the env var.
- **Files**: `scripts/pricing-health-full.js`, `.github/agents/pricing-health.agent.md`.
- **Related**: #196 (dealer premium drift monitor), #261W (the fractional-gold finding this missed), #260W (the RP Morgan finding this only partially flagged).
- **Status (2026-06-17)**: All 5 sub-items shipped. Pure classifier logic extracted to `scripts/lib/pricingHealthClassifiers.js` for direct unit testing:
  1. `findFractionalCollisions` -- post-pass over all results; groups by `(metal, series)`, flags 2:1 weight pairs with FMV within 1%.
  2. `classifyRpMeltFloor` -- per-coin; flags RED when proof/RP intent + `usComps >= 10` + `method === 'bullion-spot-premium'`.
  3. `classifyDealerPremium` -- per-coin; calls `lookupPremiumRange` + `computePremium`; flags RED when realized premium is outside the band. Fail-quiet for queries whose series is not in the dealerPremiums coverage table (no false RED).
  4. Hard-fail at startup with `process.exit(3)` if `--full`/`--limit`/`--filter` is set without `ADMIN_API_KEY`. Distinct from server-down (exit 1) and creds-missing (exit 2).
  5. Agent doc Prerequisites + Analysis Rules sections updated with the env var requirement and the three new issue types.
- **Implementation**: NEW `scripts/lib/pricingHealthClassifiers.js`, MOD `scripts/pricing-health-full.js`, MOD `.github/agents/pricing-health.agent.md`, NEW `__tests__/pricingHealthClassifiers.test.js` (33 unit tests), MOD `__tests__/pricingHealthCredentialProbe.test.js` (+8 source-invariant assertions for the new wiring and hard-fail). Full suite: 118 suites / 3616 tests pass.

---

### 263. Raw / Ungraded Gold Auction Data -- Prioritize APR Gold Prefetch + Spot-Premium Fallback [P3 -- DATA COVERAGE / OBSERVATIONAL]

> **Status update 2026-07-05:** Fix #1 ("Add bullion-priority tier to `prefetchScheduler.buildQueue()`") shipped in **PR-2b** (commit `af16756`, merged 2026-06-30) as the round-robin merge over `us_classic / us_bullion / world_bullion`. First empirical yield captured 2026-07-05 nightly run (via #277W's `lastPerCategory` telemetry, now live in prod): `us_bullion=303 attempted / 58 newRecords`; `world_bullion=348 attempted / 0 newRecords`. The 0-yield on world bullion is not a bug -- it confirms the data-source limitation described below (foreign / fractional gold does not reach PCGS-indexed auctions in volume). Item **demoted from P2 to P3** because the residual is observational: whether APR gold coverage grows over 30-90 days is now measurable via `/api/admin/prefetch-status` and (proposed) #280W history persistence. Fixes #2, #3, #4, #5 remain as-written below.

**Problem (discovered 2026-06-29 freshness triage):** Gold corpus is the weakest segment of the valuation pipeline. Bias-corrected freshness measurement (viable datasets only, marketDepth >= 10 comps):

| Metal | Viable datasets | Fresh % | Stale % |
|---|---|---|---|
| Other | 988 | 60% | 40% |
| Silver | 1,291 | 44% | 56% |
| **Gold** | **479** | **8%** | 92% |

Among 1,481 total gold datasets, 802 (54%) are `LowSignalMarketData` (<10 comps ever). Median viable gold dataset has 20 comps and hasn't seen a sale in 61 days (p75: 82 days). This is not a scraper failure -- secondary fractional gold (Pandas, Lunars, Libertads, fractional Maple Leafs / Eagles) trades primarily through bullion dealers (APMEX, JM Bullion, Provident) and traditional auction houses, not eBay.

**Composition of existing gold CSVs (15-file sample, 788 rows):** 79% raw / 21% graded titles, with 51% additional blank-title rows that Terapeak hides. Popular US bullion (Gold Eagle, Gold Buffalo) reaches ~40-50% graded share; foreign / fractional gold (Krugerrand, fractional Panda, Libertad) is essentially all raw with sample sizes of 1-10 rows per series.

**Why PCGS APR (already integrated via `src/services/auctionPriceService.js`) helps indirectly:**
- `GetAPRByGrade` requires `PCGSNo + GradeNo` (integer); no slot for raw lots
- PCGS APR catalogs auction realizations of PCGS-graded specimens only
- It serves *graded* gold queries directly when populated
- It can **anchor** raw FMV via grade-premium back-out: `raw_fmv ≈ slabbed_ms69_fmv / (1 + grade_premium)` -- this is the underused leverage
- It does NOT cover the bullion-grade common-date trade flow (Eagles, Maples) because those rarely go to major auction houses

**APR cache reality check (measured 2026-06-29):**

| Metric | Count |
|---|---|
| PCGS#s in catalog (`pcgsNumbers.js`) | 1,229 |
| PCGS#s with any APR cache file | 343 (28%) |
| Cache files with >=1 record | 249 |
| Total auction records cached | 13,072 |
| **Gold-bullion PCGS#s in catalog** | **168** |
| **Gold-bullion PCGS#s with APR cache** | **0 (0%)** |

Root cause: the nightly prefetch in [src/services/prefetchScheduler.js](src/services/prefetchScheduler.js#L121-L131) iterates `extractAllPcgsNumbers()` in file-order of `pcgsNumbers.js` (Lincoln Cents -> Morgan -> Peace -> ... -> Gold Eagle -> Krugerrand last). At ~990 calls/night and ~7,374 catalog combos, the queue has been chewing US silver for ~30 days since #214 went in and has never reached gold. So "leverage existing PCGS APR for gold" cannot happen without a prefetch-priority change.

**Re-evaluation of CoinArchives Pro (after reading their TOS):**

Earlier draft of this entry suggested trialing CoinArchives Pro as the cheapest path. That recommendation was wrong and is withdrawn. CoinArchives Pro [Terms of Service](https://pro.coinarchives.com/terms.php) §2 (verbatim):

> "Information accessed from the Service may not be stored or harvested using automated means. CoinArchives, LLC monitors access and has put into place safeguards to prevent automated harvesting of data."

And §3:

> "Access to the Service may not be sublicensed or otherwise re-sold."

This rules out using CoinArchives Pro as a data pipeline of any kind:
- Automated extraction is prohibited regardless of whether the final stored output is raw records or only derived coefficients -- "harvesting using automated means" describes the activity, not the persistence outcome
- API responses derived from their data would constitute sublicense / resale (§3)
- They have technical safeguards explicitly designed to detect bot patterns; account termination is non-refundable (§5)
- Subscription is annual-only at US$600/yr (no monthly, no one-time perpetual)

**Legitimate use of CoinArchives Pro (if purchased):** human researcher, one seat, one device, manual sessions only. Output is a *handful of derived numbers* (premium bands for `dealerPremiums.js`) committed to our code; raw records stay on their server. This is a developer research-tools line item (comparable to a Bloomberg seat), not infrastructure. Realistic throughput: 5-15 series tuned per focused hour, 10-20 hours total for top-200 bullion series.

**Candidate alternative sources (covers raw -- if/when needed):**

| Source | Raw coverage | Access | Notes |
|---|---|---|---|
| Heritage HA.com | Excellent (US + world) | No public coin API; scrape public archive | ~2-3 weeks to build production scraper; Cloudflare anti-bot |
| NumisBids | Excellent (world bullion focus, ~50 European houses) | No public API; scrape public search | Best world-bullion coverage; gentler anti-bot than Heritage |
| Stack's Bowers | Yes (US-heavy mix) | No public API; scrape | Lower priority once HA + NumisBids in place |
| Direct API partnership (Heritage / Stack's) | Yes | Business agreement, dealer accounts | Months to negotiate; out of scope for now |

**Recommendation -- ordered by leverage / effort:**

1. **Add bullion-priority tier to `prefetchScheduler.buildQueue()`.** Push the 168 gold PCGS#s ahead of remaining US silver in the nightly run. ~10-line code change; gold APR populated within 1-2 nights of merging. Then measure whether APR can serve our graded gold queries and anchor raw-pricing via grade-premium back-out.

2. **Wire spot+dealer-premium fallback** ([src/services/rawBullionFallback.js](src/services/rawBullionFallback.js) -- NEW). For raw bullion queries with `compCount < THIN_MARKET_THRESHOLD`, fall back to `weight x spot x premium_mid` using `metalsSpotPrice.js` + `dealerPremiums.js`. Tag response as `confidence=LOW, source=spot-premium`. Closes the gap for 638 low-signal gold datasets without new external dependencies.

3. **Tighten `DRY_REFRESH_TIER1/2` cadence for confirmed-thin gold.** Only 8 datasets are currently in dry-refresh backoff (out of 638 low-signal gold). Backoff is underused -- the freshness classifier still sends the operator to retry datasets where eBay genuinely has no data. Wasted quota.

4. **(Optional) Purchase one CoinArchives Pro seat for the developer maintaining the pricing model.** Use for manual calibration of `dealerPremiums.js` premium bands. Not a pipeline integration. $600/yr line item. Defer until #1, #2, #3 are shipped and we have data showing premium-band tuning is the next bottleneck.

5. **(If #1-#4 still leave measurable gaps in our raw-bullion FMV accuracy)** scope a NumisBids public-archive scraper as a new backlog item. Heritage second. Stack's third.

**What we should NOT do:**
- Expand PCGS APR for raw -- physically impossible (slab-only endpoint)
- Subscribe to CoinArchives Pro as a data feed -- forbidden by their TOS §2 / §3
- Automate any access to CoinArchives Pro (for "tuning" or any other purpose) -- still §2; activity itself is prohibited regardless of downstream use
- Build all three auction-house scrapers in parallel without evidence the data improves valuations beyond what spot+premium + APR-gold-prefetch already deliver

**Decision gates (in order):**
- [ ] #1 Bullion-priority tier in prefetch (code change, ~half day with tests)
- [ ] Wait 1-2 nights post-merge; re-measure gold APR coverage; report
- [ ] #2 Spot+premium fallback service + valuationService wiring (~2 days)
- [ ] #3 DRY_REFRESH cadence tuning (~half day)
- [ ] Re-run pricing-health on a 100-coin gold sample; compare to pre-changes baseline
- [ ] #4 Decide whether $600/yr CoinArchives Pro seat is worth it for premium-band calibration
- [ ] #5 If gaps remain: open a new backlog item for NumisBids scraper

**Files (if/when work begins):**
- `src/services/prefetchScheduler.js` MOD (bullion priority tier)
- `src/services/rawBullionFallback.js` NEW (spot+premium fallback service)
- `src/services/valuationService.js` MOD (consume fallback in pool resolution)
- `src/schemas/priceResponse.schema.js` MOD (new `source: 'spot-premium'` enum value, new confidence band)
- `__tests__/rawBullionFallback.test.js` NEW
- `__tests__/prefetchSchedulerBullionPriority.test.js` NEW
- `docs/data-dictionary.md` MOD (document fallback source)
- `docs/ARCHITECTURE.md` MOD (valuation flow diagram)

**Related:**
- #214 (world-bullion PCGS prefetch -- this was the precondition, but priority ordering means gold still hasn't been touched)
- BACKLOG "Pricing Accuracy" section

---

## Scraper Performance -- Additional Open Items

### ~~198. Smart SPA Render Wait Instead of 3s Hard Pause [DONE]~~

**Resolution:** Shipped in PR #67. Replaced the blanket `time.sleep(3)` after `networkidle` with `wait_for_results_render()` / `wait_for_research_page()` helpers in `scripts/terapeak-export.py` (selector-bounded wait keyed on `tr.research-table-header` for results and the keyword input for the research page). Worst-case wall-clock matches the original 3s sleep (used as fallback); typical case returns immediately on selector hit. `scripts/sales-aggregator.py` re-imports both helpers so both flows benefit.

**Files:** `scripts/terapeak-export.py`, `scripts/sales-aggregator.py`

---

### ~~199. Increase Browser Recycle Interval From 40/80 to 120 [DONE]~~

**Resolution:** Recycle threshold is now env-tunable via `BROWSER_RECYCLE_EVERY` in both scrapers. Defaults bumped conservatively:
- `scripts/terapeak-export.py`: 40 -> 80 (2x; matches the previous aggregator default)
- `scripts/sales-aggregator.py`: 80 -> 120 (1.5x, the backlog target)

Ops can override to any value (e.g., `BROWSER_RECYCLE_EVERY=40 python scripts/terapeak-export.py ...`) without code changes if memory pressure returns. Profile RSS in the next long run; raise both defaults further once stability is confirmed.

**Files:** `scripts/terapeak-export.py`, `scripts/sales-aggregator.py`

---

### 229. Align `/api/admin/stale-datasets` with Freshness-Report Exclusions [P1 -- blocks #228 -- DONE]

> Implemented in PR (this branch). Closed by commit `065dcb9`.

**Problem:** `src/services/adminService.js::getStaleDatasets()` (used by `/api/admin/stale-datasets` -> `scripts/refresh-stale.sh`) flagged datasets stale purely on `newestSaleDate < cutoff` and sorted by ageDays. It ignored every exclusion that `scripts/generate-freshness-report.js` applies:

- `noDataCount >= 2 && noDataAgeDays < 60` (dormant)
- `compCount < 10 && refreshCount >= 3` (confirmed-thin)
- `compCount < 10 && lastRefreshDays < 60` (thin-wait)
- `lastRefreshDays < 14` on stale/very-stale datasets (recently-confirmed-stale)
- `consecutiveDryRefreshes >= 2/4` within 30d/60d (dry-refresh-backoff tier 1/2)

**Impact:** Every `refresh-stale.sh` run wasted scrapes on datasets the freshness report would skip. With ~885 recently-confirmed-stale + ~438 dormant in current data, up to ~50% of the top-N stalest list was no-op work. Blocked #228.

**Fix:**
1. New `src/services/freshnessClassifier.js` exports `THRESHOLDS` + `classify()` + `shouldSkipRefresh(meta, now)` -> `{skip, reason, state}` -- single source of truth.
2. `getStaleDatasets()` calls `shouldSkipRefresh()` and filters skipped rows by default; attaches `skipReason` when present; new `summary.skippedCount` + `summary.skippedByReason`.
3. `/api/admin/stale-datasets` accepts `?includeSkipped=true`. `filterRegex` never includes skipped rows so `refresh-stale.sh` stays safe even with `includeSkipped=true`.
4. `generate-freshness-report.js` refactored to import thresholds from the shared classifier. Regression-verified byte-identical output.

**Tests:** 9 new in `__tests__/adminServiceStaleDatasets.test.js`. Pre-existing `adminService.test.js` + `adminRoute.test.js` updated. Full suite: 80 suites / 3052 tests pass.

**Files:** NEW `src/services/freshnessClassifier.js`, MOD `src/services/adminService.js`, MOD `src/routes/adminRoute.js`, MOD `scripts/generate-freshness-report.js`, NEW `__tests__/adminServiceStaleDatasets.test.js`, MOD `__tests__/adminService.test.js`, MOD `__tests__/adminRoute.test.js`, DOCS `README.md` + `docs/ARCHITECTURE.md`.

---

### ~~228. Page 1 Refresh Run -- Libertads, ASEs, Perth Lunars [P1 -- SUPERSEDED 2026-06-30]~~

> Originally memory #183 -- renumbered to avoid collision with backlog #183 (Designation-Aware Comp Scoring -- DONE).

> **2026-06-30 CLOSURE -- SUPERSEDED by infrastructure.** The original framing (one-time manual catchup) has been overtaken by three landed pieces of infrastructure: (1) PR #229's `freshnessClassifier` -- single source of truth for skip-thin / skip-dormant / dry-refresh-backoff; (2) the continuous surface-freshness loop (`scripts/run-surface-freshness-loop.sh`) which rotates through stale year-specific keys daily; (3) the `low_volume_candidate` classifier in `data/terapeak-meta.json` which correctly parks rare bullion entries after 2-4 dry runs.
>
> **Reassessment of remaining work (2026-06-30, against current `data/terapeak-meta.json`):**
>
> | Series | <30d | 30-60d | 60-90d | 90-180d | >=180d | No data |
> |---|---:|---:|---:|---:|---:|---:|
> | ASE (74) | 61 | 7 | 0 | 6 | 0 | 0 |
> | Libertad (453) | 54 | 113 | 146 | 134 | 3 | 3 |
> | Lunar (423) | 51 | 55 | 98 | 129 | 12 | 78 |
>
> - ASE 6 "stale" entries are misshapen keys (`1997 1997oz american eagle silver` typo, multi-oz proofs with 1-2 comps) -- data-model issues, not refresh issues.
> - All Libertad/Lunar entries with `newestSaleDate: null` carry `noDataAt` + `noDataCount: 2-4` and `is_low_volume_candidate: true` -- they have been attempted and correctly parked. Sample: `1998 1oz gold libertad mexican` (4/4 dry runs), `1oz 2022 gold lunar perth tiger` (2/2 dry runs).
> - Entries in the 90-180d band are being naturally serviced by the continuous loop.
>
> Running `python3 scripts/sales-aggregator.py --filter "Perth Lunar"` today would thrash ~200 keys already classified low-volume and return zero new comps. No actionable work remains.
>
> Cross-reference: #229 (the "blocks #228" entry above -- actually obsoletes it). Future refresh gaps will be surfaced by `/api/admin/stale-datasets` and serviced by the loop; no separate backlog item needed.

**Problem:** Three highest-volume bullion series age quickly. New sold listings appear daily and aren't in current page-1 data.

**Fix:** Run aggregator in page-1 mode (no `--min-rows`, no deep pagination) for:
- Libertads (~131 datasets, ~12.4K comps)
- American Silver Eagles (~51 datasets, ~7.5K comps)
- Perth Lunars (~173 datasets, ~8.5K comps)

**Execution:** `python3 scripts/sales-aggregator.py --filter "Libertad"` then repeat for ASE / Lunar.

**Scope:** ~355 datasets, ~4-5 hours total.

**Status notes:**
- Commit `567dc17` (May 30) refreshed 122 datasets as part of a general loop run -- NOT the targeted sweep.
- Commit `7ec679e` (May 31, "pass 1") refreshed 181 CSVs for #228. Breakdown vs meta-key totals:
  - **ASEs: 92 CSVs refreshed (target ~51) -- COMPLETE / exceeded.**
  - **Libertads: 79 CSVs refreshed (target ~131) -- PARTIAL (~60%).**
  - **Perth Lunars: only 17 of ~436 meta keys touched on May 31; 272 keys have never been scanned; 147 last scanned in April -- BARELY STARTED.**
- Pass 1 appears to have run ASE + Libertad to near-completion then only sampled a token slice of Lunars before terminating.
- **Still open.** Remaining work: ~52 Libertad gaps + Perth Lunar bulk sweep (419 remaining meta keys). Recommend running `python3 scripts/sales-aggregator.py --filter "Perth Lunar"` and `--filter "Lunar"` as a dedicated pass 2.

---

## Tooling & Observability

### #265H. Unified `cpf` launcher + agent-readable status for the Terapeak aggregator [P2 -- TOOLING/OBSERVABILITY] -- OPEN 2026-06-14
- **Problem**: Launching and monitoring the local Terapeak aggregator is fragmented and opaque. To start a run a human needs to remember the WSL distro, source `~/load-cpf-env.sh`, run `~/cpf-go` (with the right combination of `--no-login`, `--loop`, `--pause-between=...`, `--skip-deep`, `--include-thin`, `--focus`, etc.), then watch stdout for the ENTER-to-continue CAPTCHA prompt. To answer "is it still running and how far along is it?" the only signals are `ps`, the mtime of CSVs under `data/terapeak/`, and the `completed`/`failed` counters in `cache/terapeak_export_progress.json`. A Copilot agent (or a returning operator) cannot get a one-shot answer without re-deriving the architecture from the scripts each session -- exactly what happened in the 2026-06-14 chat session that surfaced this item.
- **Goal**: A single top-level name (`cpf`) that covers launch, status, logs, stop, login, and preflight; a structured status file so the agent reads progress in one read instead of inferring from filesystem side-effects; a Windows-side shim so PowerShell can call `cpf <verb>` without `wsl -d ...` quoting gymnastics (which broke twice in the same session, including stripping `&&`/`||` operators).
- **Proposed layers** (do in order; each is independently shippable):
  1. **Memory note** -- write `/memories/repo/aggregator-ops.md` documenting current commands, file locations, failure modes, and what each status value means. Zero code risk; benefits next agent session immediately.
  2. **Unified launcher** `scripts/cpf` (bash, ~150 LOC) dispatches to existing scripts. Subcommands: `start` (login + single pass), `run` (reuse cookies, single pass), `loop` (continuous), `status` (pretty-print the JSON below), `logs` (`tail -F`), `stop` (TERM the loop, wait for graceful exit), `login` (cookie refresh only), `doctor` (preflight: cookie age, server reachable, key set, disk space, Playwright Chromium present). Symlink at `~/cpf`. Does NOT modify existing scripts -- `cpf-go`, `surface`, `terapeak-export.py --login`, `sales-aggregator.py --run` keep working as-is for muscle memory and existing docs.
  3. **Tee logs** to `cache/cpf.log` (rotated daily, kept 7) so `cpf logs` and any agent have a known file to read instead of relying on terminal scrollback.
  4. **Windows shim** `scripts/cpf.ps1` (and a `.cmd` wrapper on PATH) so `cpf status` works from PowerShell -- and from any Copilot agent's `run_in_terminal` -- without the `wsl -d Ubuntu-24.04 -- bash -lc '...'` heredoc dance.
  5. **Structured status file** `cache/cpf-status.json` written on start, per-term, on-error, on-exit, plus a ~30s heartbeat. Schema (proposed):
     ```json
     {
       "state": "running",
       "phase": "page1-refresh",
       "pid": 406,
       "started_at": "2026-06-14T13:54:31Z",
       "last_heartbeat": "2026-06-14T14:02:07Z",
       "current_term": "1880 Morgan Silver Dollar MS65",
       "batch": { "index": 7, "size": 15 },
       "this_run": { "completed": 7, "failed": 1, "uploads_ok": 7, "uploads_failed": 0 },
       "cookies": { "path": "/home/athch/cpf/state/cookies-surface.json", "age_hours": 0.1 },
       "last_bot_strike": null
     }
     ```
     Allowed `state`: `idle | logging-in | running | sleeping | stopped | error | bot-detected`. Allowed `phase`: `page1-refresh | deep-pagination | sleeping | login`. Helper module `scripts/lib/status.py` shared by `terapeak-export.py`, `sales-aggregator.py`, and `run-surface-freshness-loop.sh`. Add unit tests for the helper.
  6. **(Optional)** `.vscode/tasks.json` entries for **CPF: Start / Status / Stop / Logs** so they live in the Command Palette. Skip if YAGNI.
- **Backwards compat**: All existing entry points (`cpf-go`, `./surface`, `python3 scripts/terapeak-export.py --run ...`, `python3 scripts/sales-aggregator.py --run ...`) keep working unchanged. `cpf` is purely additive.
- **Sequencing recommendation**: ship layer 1 (memory note) immediately; ship 2+3+4 (launcher + tee + PS shim) as one PR; ship 5 (status file) as a separate PR with its own tests; defer 6 unless asked.
- **Acceptance criteria**:
  - `cpf status` returns a one-screen summary in <1s, both from inside WSL and from Windows PowerShell.
  - A Copilot agent can answer "is the aggregator running, what phase, and what term?" with a single `cat cache/cpf-status.json` -- no `ps | grep`, no `ls -lt cache/...`, no inference from CSV mtimes.
  - `cpf doctor` exits non-zero with an actionable message when any preflight fails.
  - `cpf logs` shows the last 50 lines and follows new output.
  - Backwards-compat smoke: `~/cpf-go --no-login --loop` still works.
  - Status file write points are unit-tested (no live browser needed).
- **Files (when picked up)**: NEW `scripts/cpf`, NEW `scripts/cpf.ps1`, NEW `scripts/cpf.cmd`, NEW `scripts/lib/status.py`, NEW `/memories/repo/aggregator-ops.md`, edits to `scripts/run-surface-freshness-loop.sh` (tee log + status writes), `scripts/terapeak-export.py` (status writes at term boundaries + errors), `scripts/sales-aggregator.py` (status writes), optional `.vscode/tasks.json`.
- **Open questions to resolve before implementation**:
  - Confirm top-level name -- proposal is `cpf` (matches `~/cpf/` and the existing `cpf-go`); alternatives: `harvest`, `peak`, `comps`, `aggregate`.
  - Confirm scope for the first PR -- layers 1+2+3+4 bundled, or split further.
  - Branch name -- `chore/cpf-unified-launcher` proposed.
- **Status notes**: Surfaced in the 2026-06-14 chat session while running the aggregator end-to-end on the home (H) machine. The session itself hit the friction this item is designed to remove: (a) two PowerShell heredoc attempts had their `&&`/`||` and `if` blocks stripped before reaching WSL, requiring a temp-file workaround; (b) determining run status required ad-hoc probes of `ps`, `terapeak_export_progress.json`, and CSV mtimes instead of reading a single status file. Not blocking the current production aggregator runs.

---

### ~~#277W. Prefetch status observability -- per-category counters + skip-clobber fix [DONE 2026-07-04 via PR #220]~~
- **Resolution**: Shipped in PR #220 (merge commit `055f7a6`, 2026-07-04). All three deliverables landed:
  - `lastPerCategory` populated in `/api/admin/prefetch-status` (verified live in prod 2026-07-05: `us_classic=339 / us_bullion=303 / world_bullion=348 / unknown=0`)
  - Skip branch (`available <= 0`) now writes `lastAttempt` / `lastAttemptStatus` / `lastAttemptReason` and leaves `status` / `lastRun` intact
  - Backward compat: pre-migration status files return `null` for the new fields (verified by regression test)
  - Bonus follow-ups included in the same PR: unknown-category `console.warn` guard + double-skip refresh regression test (deep-review APPLY 1 + 2)
- **Cross-refs**: post-merge investigation on 2026-07-05 confirmed correct behaviour and surfaced two follow-up items (#279W weighted round-robin, #280W yield history).
- **Original problem** (preserved for reference): `/api/admin/prefetch-status` (and the GH Actions nightly-prefetch workflow that reads it) has two operator-hostile behaviours documented against production runs 28428064772 / 28501997783 / 28572716369 / 28644954256 on 2026-06-30 through 2026-07-03:
  1. **`lastStatus: 'skipped'` clobbers `lastStatus: 'completed'`.** The GH Actions safety-net fires ~1h after the in-process 23:00 PT scheduler. When Pacific-date rollover causes `triggerManual` to re-invoke `executePrefetchRun`, the second call hits the `available <= 0` branch and `saveStatus({...loadStatus(), status: 'skipped', ...})` overwrites the field the workflow reports as the day's result. `lastRun`, `callsMade`, and `newRecords` survive via the spread, so the on-disk numbers keep looking like a completed run's numbers -- but `lastStatus` reads as "nothing happened".
  2. **No per-category attribution.** PR-2b (`af16756`, 2026-06-30) added the round-robin merge across `us_classic / us_bullion / world_bullion`, but the status file has no way to prove that `world_bullion` actually received its ~1-in-3 share on any given night. The claim "world coins are being gathered" cannot be verified without SSHing into App Service to read `apr_manifest.json` directly.
- **Follow-ups landed elsewhere** (out of scope for #277W but tracked):
  - In-process 23:00 PT scheduler now confirmed alive as of 2026-07-05 (`lastRun: 2026-07-05T06:03:33Z` -- 23:03 PT trigger fired for the first observable time). "Appears dead in production" concern retracted.
  - `init()` missed-run catch-up widening still deferred.

---

### #278W. Move Terapeak Operator invocation from Copilot chat into the Admin tab [P2 -- OBSERVABILITY / UX] -- PROPOSED 2026-07-05
- **Problem**: Starting a Terapeak operator run currently requires opening Copilot Chat, invoking the `@terapeak-operator` agent, and letting the chat session shell out to `scripts/terapeak-operator.sh` (H) or `scripts/terapeak-operator-codespace.sh` (W). This means:
  - The user has to be in a Copilot chat window to start, stop, or check on scraping.
  - Options must be typed as CLI flags via natural language, with no persistent UI memory of the last configuration.
  - Chat sessions time out; the operator keeps running but observability is scattered across `cache/terapeak-startup-state.json`, the JSONL ledger, `ps`, and the operator log file.
  - Two machines (H, W) with two launcher scripts and slightly different option surfaces amplify the ad-hoc feel documented in #265H.
- **Hard constraint (do not try to relax)**: The scrape itself MUST run locally -- eBay/Terapeak treats Azure datacenter IPs as bots and cookies live on the local Playwright profile behind VNC. Any proposal that runs scraping on Azure App Service, GH Actions hosted runners, or Azure Functions is invalid. See [BACKLOG.md](docs/BACKLOG.md) note under item #263 ("Cloud-hosted scheduler... defeats the residential-IP fix").
- **Recommended architecture (Option A -- local Node route on the same machine)**:
  1. New `src/routes/operatorRoute.js` mounted at `/api/admin/operator/*`, guarded by `process.env.TERAPEAK_OPERATOR_ENABLED === 'true'`. Default undefined -> route not mounted; Azure production never sees it.
  2. Endpoints (all behind existing `requireAdminOrKey` middleware):
     - `GET  /api/admin/operator/status` -- current run state, last pass, cookie health verdict, machine letter
     - `POST /api/admin/operator/start` -- body carries depth/selection/batch/loop options; refuses if `cache/terapeak-operator.lock.pid` present and PID alive
     - `POST /api/admin/operator/stop` -- SIGTERM the PID in the lock file, wait 15s, SIGKILL if needed
     - `GET  /api/admin/operator/passes?limit=20` -- tail `cache/terapeak-runs/passes.jsonl` (already the source for `scripts/show-terapeak-runs.sh`)
     - `GET  /api/admin/operator/log?tail=100` -- last N lines of the current run log
     - `POST /api/admin/operator/cookies/check` -- run `scripts/cookie-health-check.py` and return verdict (never runs `vnc-login.py` -- that needs human hands + CAPTCHA)
  3. Route uses `child_process.spawn` with argv arrays (no `shell:true`, no string interpolation of user input) to launch the machine-appropriate launcher, reading `.machine-id` for H vs W.
  4. New "Terapeak Operator" section inside `#panel-admin` in `public/index.html`. Section is hidden by default; probes `/api/admin/operator/status` on tab open. If 404 (prod URL, or local server with the flag off) surface a helpful placeholder: "This machine cannot run the operator. Open http://localhost:3000/#admin on the machine that has your VNC + cookies to control scraping." Not a hard hide.
  5. UI form fields required for MVP:
     - **Depth**: radio -- `Page 1 only` (default) vs `Deep pagination` (H only in phase 1; see open questions).
     - **Coin selection**: radio -- `Backlog burndown` (default, no focus) vs `Focused set` (dropdown of built-in aliases: libertads, morgans, panda, kookaburra, etc.) vs `Custom regex` (free text, client-validated).
     - **Batch size**: numeric min/max inputs (15/30 defaults).
     - **Mode**: radio -- `Single pass` vs `Loop`. Loop reveals pause-seconds and jitter checkbox.
     - **Include thin markets**: checkbox.
     - Recent-passes table (last 20) + live log tail (poll every 3s while running).
- **Files affected (planned)**:
  - `src/routes/operatorRoute.js` (NEW, ~200 lines)
  - `server.js` (mount the new route conditionally; ~5 lines)
  - `public/index.html` (new Admin-tab section + JS wiring; ~250 lines)
  - `docs/api-reference.md` (admin endpoints table; ~6 rows)
  - `docs/memory/terapeak-runbook.md` ("Admin-tab operator" subsection; ~30 lines)
  - `.github/agents/terapeak-operator.agent.md` (deprecation note pointing to the new UX; ~10 lines)
  - `__tests__/operatorRoute.test.js` (NEW; happy-path + validation + lock-file + spawn stub; ~250 lines)
  - No changes to Azure deployment path -- `TERAPEAK_OPERATOR_ENABLED` is a local-only env var.
- **Alternatives considered (rejected)**:
  - **Option B: reverse tunnel (cloudflared / ngrok)** so `coinpricefinder.azurewebsites.net/api/admin/operator/*` proxies to the local machine. Rejected: adds a third-party dependency, tunnel lifetime = operator lifetime, exposes local machine indirectly via the prod attack surface.
  - **Option C: queue + local worker (Azure writes run request to Cosmos; local companion polls)**. Rejected as MVP: overkill for one user; adds queue infra and click-to-execution latency. Reserve as a future Phase 3 add-on if cross-machine dispatch ever matters.
- **Phased delivery**:
  - **Phase 1 (M-tier PR)**: route file, feature flag, status + start + stop + passes endpoints, minimal UI (Start form with depth + selection + batch + mode + Stop + recent passes table), placeholder on prod URL. H-only depth/focus in this phase.
  - **Phase 2 (S-tier PR)**: live log tail, cookie health probe, coin-type dropdown wiring, custom regex input with server-side validation, W-machine parity (teach `terapeak-operator-codespace.sh` `--focus` / `--skip-deep`).
  - **Phase 3 (optional, S-tier)**: SSE for streaming logs, jitter/pause controls exposed, and -- only if needed -- queue+worker hybrid (Option C bolted onto the same UI) for cross-machine dispatch.
- **Open questions (required before Phase 1 kick-off)**:
  1. **Confirm Option A** (local Node route) is the chosen architecture, or pick B (tunnel) / C (queue+worker) instead.
  2. **Feature flag name**: `TERAPEAK_OPERATOR_ENABLED=true` proposed. Alternate names considered: `LOCAL_OPERATOR`, `OPERATOR_UI`. Default MUST be undefined (route unmounted).
  3. **W-machine parity approach**: (a) Phase 1 hides Depth/Focus controls on W and adds them in Phase 2 by teaching the codespace operator new flags, or (b) Phase 1 teaches the codespace operator the missing flags up-front (`--focus`, `--coin-type`, `--skip-deep`) at the cost of ~1 extra day and slightly larger Phase 1 diff.
  4. **Prod-URL fallback UX**: (a) hide the section entirely on 404, or (b) show the helpful placeholder "This machine cannot run the operator. Open http://localhost:3000/#admin on the machine that has your VNC + cookies." Placeholder recommended -- clearer for users who occasionally hit prod expecting operator access.
  5. **Live log delivery**: polling every 3s (dead simple, fine for one user) vs SSE (fancier, adds Express middleware). Polling recommended for MVP.
  6. **Stale-lock handling**: if `node server.js` restarts mid-run, `cache/terapeak-operator.lock.pid` may reference a dead PID. UI approach: on Status endpoint, if lock file exists but `kill -0 <pid>` fails, mark state as "stale-lock" and show a "Clear stale lock" button. Confirm this vs auto-cleanup on Status GET.
  7. **Options I might have missed** the operator to support in the UI (date-range restriction? specific priority tier only? per-category preference?) -- capture here or defer to Phase 2.
- **Not affected / out of scope**:
  - Terapeak scrape logic itself (unchanged).
  - PCGS prefetch scheduler (separate subsystem; see #277W).
  - Cross-machine dispatch (queue+worker) unless Phase 3 is elected.
  - Automated cookie refresh -- still requires human hands via `scripts/vnc-login.py`. UI will show the command to run, never execute it.
- **Success criteria**:
  - Start a scrape from Admin tab without touching Copilot chat or the terminal.
  - Stop a running scrape from Admin tab.
  - See current pass status, cookie health, and last 20 passes at a glance.
  - `TERAPEAK_OPERATOR_ENABLED` unset -> no visible or reachable operator surface on Azure production.

---

### #279W. Weighted round-robin for prefetch categories (down-weight zero-yield buckets) [P3 -- EFFICIENCY] -- PROPOSED 2026-07-05
- **Problem**: The 2026-07-05 nightly production run (990 attempts, `lastStatus: 'partial'`, 58 new records) split cleanly under PR-2b's 1:1:1 round-robin -- `us_classic=339 / us_bullion=303 / world_bullion=348` -- but yielded newRecords {0, 58, 0}. **All 58 new records came from `us_bullion`.** Verified empirically: sampled world_bullion PCGS numbers (526437 Libertad, 32496 Silver Maple, plus 5 more iconic samples) show `lastFetched` stamps from 2026-06-30 with `records: 0`. PCGS APR has no auction data for these coins -- world bullion trades bullion-dealer OTC and rarely reaches PCGS-indexed numismatic auctions (documented context in #263). us_classic is heavily saturated and additionally absorbed ~375 timeouts (all 20 stored `lastErrors` are 4-digit us_classic PCGS numbers). Net effect: ~35% of the daily quota is being spent on a category (world_bullion) that has yielded zero net-new records so far.
- **Constraints**:
  - Do NOT stop fetching world_bullion. New coverage may appear over time (PCGS backfills auctions; new series are added); a permanent skip would silently miss it.
  - Do NOT break the "world bullion isn't starved" invariant that #214 and PR-2b established. The starvation symptom was "0 of 749 bullion cached after 30 nightly runs".
- **Proposed approach (Option 1 -- weighted array in `PHASE2_ROUND_ROBIN_ORDER`)**:
  ```js
  // Down-weight world_bullion from 1:1:1 to 1:1:0.2 by expanding the schedule array.
  // Every 5-slot window emits us_classic, us_bullion, us_classic, us_bullion, world_bullion.
  const PHASE2_ROUND_ROBIN_ORDER = [
    'us_classic', 'us_bullion',
    'us_classic', 'us_bullion',
    'world_bullion'
  ];
  ```
  Round-robin merge in `buildQueue` already iterates the array; no logic change beyond the array contents. Test coverage: extend the existing "Phase 2 interleaves world_bullion within first 30 entries" test to assert the new 1:5 (not 1:3) ratio.
- **Kill-switch (mandatory)**: if `lastPerCategory.world_bullion.newRecords > 0` for 3 consecutive nightly runs, restore 1:1:1. Rationale: down-weighting is only correct while world_bullion yields nothing. Once PCGS starts returning data, we want the original share. Implementation: read the last 3 status entries (needs #280W to land first, or a small helper that keeps a rolling window in `prefetch_status.json`).
- **Data required to decide (blocks Phase 1)**:
  - Confirm the 0-record pattern holds after 30-day freshness expires on the 06-30 batch. If some world_bullion combos DO produce records on refetch (say August 2026), a permanent 1:5 weighting is wrong.
  - Wait for at least 3 more nightly runs post-#277W deploy to establish the yield baseline is stable, not a one-night PCGS outage artifact.
- **Files affected (planned)**:
  - `src/services/prefetchScheduler.js` -- 3-line change to `PHASE2_ROUND_ROBIN_ORDER` (+ kill-switch logic)
  - `__tests__/prefetchScheduler.test.js` -- update the 1:1:1 assertion, add a kill-switch test
  - `docs/ARCHITECTURE.md` -- amend the round-robin sub-section under "PCGS Prefetch Scheduler queue construction"
- **Open questions**:
  1. Weighted ratio: 1:5 (this proposal) vs 1:3 (status quo) vs 0:0 (permanent skip -- rejected)? Data-driven answer after #280W provides history.
  2. Kill-switch trigger: 3 nights vs N nights? 3 is a starting guess; may need tuning.
  3. Should us_classic also be down-weighted given its saturation + timeout affinity? Probably not -- Phase 1 already handles the key dates and Phase 2 us_classic covers the non-key-date long tail where new auctions occasionally land.
- **Alternatives considered**:
  - **Permanent skip world_bullion** -- rejected. Silently loses future coverage. Violates the #214 lesson.
  - **Move world_bullion to a weekly cadence** -- more complex. Weighted round-robin achieves the same effect within a single-file change.
  - **Increase `FRESHNESS_DAYS` for world_bullion specifically** -- rejected. Same effect but adds a category-conditional in the freshness path, more surface area to test.
- **Success criteria**:
  - Daily quota (~990 calls) spent proportionally to yield: 4 slots to us_classic + us_bullion for every 1 slot to world_bullion.
  - When PCGS starts producing world bullion data, kill-switch restores 1:1:1 automatically within 3 nights.
  - Existing "world bullion not starved" guarantee (from PR-2b + #214) maintained: world_bullion still receives ~200 calls/night at 1:5, above the 100-combo floor.

---

### #280W. Persist per-category yield history across nights (rolling window in `prefetch_status.json`) [P3 -- OBSERVABILITY] -- PROPOSED 2026-07-05
- **Problem**: #277W added `lastPerCategory` to `/api/admin/prefetch-status`, but it's overwritten each run. To decide whether to weight-adjust categories (see #279W), a data-driven kill-switch, or answer "how did yield trend after we changed X", we need the previous N runs' per-category numbers alongside the current one. Today the only historical trail is the GH Actions workflow logs -- fragile (workflow bug in #279W-follow-up would prevent the log from capturing the run it triggered), incomplete (workflow exits early on `todayCompleted: true` from a prior partial), and awkward to query.
- **Proposed approach**: extend `prefetch_status.json` with a rolling `history` array. Each real-run `saveStatus` call pushes the current run's summary onto the front and truncates to the last N entries (proposal: N = 14, two weeks). Sub-object shape:
  ```json
  "history": [
    {
      "ranAt": "2026-07-05T09:17:34Z",
      "status": "partial",
      "durationSec": 7243.9,
      "callsMade": 990,
      "newRecords": 58,
      "errorCount": 20,
      "perCategory": {
        "us_classic":    { "attempted": 339, "newRecords":  0 },
        "us_bullion":    { "attempted": 303, "newRecords": 58 },
        "world_bullion": { "attempted": 348, "newRecords":  0 },
        "unknown":       { "attempted":   0, "newRecords":  0 }
      }
    },
    { ... older ... }
  ]
  ```
  Write path lives in `executePrefetchRun`'s three real-run `saveStatus` calls (all-fresh, normal completion, failed catch). The skip branch already preserves via spread and should NOT push to history (no real work happened). Read path: expose in `getSchedulerStatus` as `history`; the size cap keeps the endpoint response small.
- **Non-goals**:
  - Not a full audit log. Per-call error attribution stays out of the history entry (there's already `lastErrors` for that).
  - Not a Cosmos-backed time series. File-only, rolling window. If deeper history is ever needed, dual-write to Cosmos as a follow-up.
- **Backward compat**: history is a new nullable field. Pre-migration status files return `history: []`. GH Actions workflow's `jq` reads are unaffected.
- **Files affected (planned)**:
  - `src/services/prefetchScheduler.js` -- ~20 lines: helper `pushHistory(summary)` that clones + truncates + writes; called from the three real-run saveStatus paths; add `history` to `getSchedulerStatus` return
  - `__tests__/prefetchScheduler.test.js` -- new tests: window truncation at N=14, skip-branch does NOT push, backward compat when history absent
  - `docs/ARCHITECTURE.md` -- one-line note in the "Status observability (#277W...)" sub-section
  - `docs/api-reference.md` -- description update for `/api/admin/prefetch-status`
- **Open questions**:
  1. Window size: 14 nights (~2 weeks) proposed. 7 nights (compact, 1 week) or 30 nights (full quota-cycle) also reasonable.
  2. Whether to include the `lastErrors` array in each history entry. Recommend NO (bloats file, redundant with the current run's `lastErrors`).
  3. Whether to store history in a separate file (`prefetch_history.jsonl`) instead of embedding in `prefetch_status.json`. Embedded is simpler for the admin endpoint; JSONL is more log-native. Embedded recommended for consistency with #277W's shape.
  4. Trigger for #279W's kill-switch: read `history[0..2].perCategory.world_bullion.newRecords` and require any to be > 0. Confirm this is the read pattern (or a separate `avgYield` helper).
- **Cross-refs**:
  - Blocks #279W's kill-switch logic (must land first)
  - Complements #277W by extending the observability the same PR introduced
  - Not related to #278W (Terapeak operator) despite being in the same session's investigations
- **Success criteria**:
  - `/api/admin/prefetch-status` includes `history` with up to 14 recent runs, each carrying the same shape currently in `last*` fields.
  - #279W's kill-switch can decide "restore 1:1:1" by inspecting `history` alone (no external state).
  - File size of `prefetch_status.json` stays bounded (< 30 KB with 14 entries).

---

### #281W. Fix nightly-prefetch workflow poll bug -- wait for triggered run, not any prior `todayCompleted` [P2 -- OBSERVABILITY / CI] -- DONE 2026-08-02

**Resolution:** The workflow now records its UTC trigger epoch before POSTing, exports it to the polling step, and accepts completion only when both `todayCompleted` is true and `lastRun` is at or after the trigger time with five seconds of clock-skew allowance. A `{ started: false }` response exits without polling and reports its reason. Progress logs include both timestamps for forensics. The job timeout was raised from 5 to 35 minutes so the existing 30-minute polling window can actually complete.
- **Problem**: The GH Actions workflow `.github/workflows/nightly-prefetch.yml` polls `/api/admin/prefetch-status` after POSTing `/api/admin/prefetch-trigger` and exits on the first response where `todayCompleted: true`. But `_todayCompleted` is an **in-memory boolean set by the LAST run's `finally` block regardless of which run set it**. When the safety-net's own trigger happens after an earlier partial run has already set `_todayCompleted = true` (typical when the in-process 23:00 PT scheduler fires and finishes before the safety-net's 07:16 UTC POST), the workflow's very first poll returns true immediately and the workflow declares "✓ Prefetch completed successfully" -- **without ever observing the run it just triggered**.
- **Live evidence (2026-07-05)**: workflow run **28733092962** at 07:16:50 UTC POSTed the trigger, `triggerManual` returned `{ started: true }`, and 11 seconds later the first poll returned `todayCompleted: true` (set by the earlier 06:03 UTC partial). Workflow logged success and exited. The actual safety-net-triggered run ran for another 2h 14m and completed at 09:17:34 UTC with 990 calls / 58 new records -- **completely invisible in the workflow log body**. My initial 2026-07-05 report on the night's results was wrong because I trusted the workflow log alone; only a direct curl against `/api/admin/prefetch-status` two hours later showed the real outcome. Same bug class as the pre-#277W status-file-shape confusion.
- **Impact**: severe observability degradation. The workflow log is the ONLY consumer of the prefetch status without an admin key -- any downstream analysis (chat sessions, standup reports, automated alerts) that reads workflow logs sees the wrong number and misses partial-run patterns entirely. Directly caused a false "prefetch failed" report in this session.
- **Root cause**: `todayCompleted: true` from the response body reflects the module-level `_todayCompleted` flag, which is set by ANY completed run's `finally` block that day. The workflow has no way to distinguish "the run I just triggered finished" from "some prior run finished before I triggered". No trigger correlation is exposed.
- **Proposed fix (Option A -- workflow-side timestamp gate, no server change)**:
  1. Capture `TRIGGER_TIME` in the workflow just before the POST (`TRIGGER_TIME=$(date -u +%s)`).
  2. In the poll loop, extract `lastRun` from the status response and convert to epoch. Only treat the run as complete when `lastRun >= TRIGGER_TIME - 5` (5-second slack for clock skew).
  3. Keep the existing 30-min max-poll timeout as the safety cap.
  4. Also print a "poll N: lastRun=<T>, trigger=<T>, waiting" line every 30s so future forensics can see the wait state, not just success/timeout.
- **Alternative (Option B -- server-side run correlation)**: `triggerManual` returns a `runId` (e.g., ISO timestamp of run start) alongside `started: true`. Poll includes `runId` in the query string; server returns run-specific status. More invasive; adds a code path. Not needed if Option A works.
- **Recommended: Option A.** Workflow-only change, no server code, no test-of-the-server, single-file diff to `.github/workflows/nightly-prefetch.yml`.
- **Files affected (planned)**:
  - `.github/workflows/nightly-prefetch.yml` -- ~10 lines of bash added to the polling step
- **Testing**: this workflow already ships without unit tests. Verification path is a manual `workflow_dispatch` trigger after the fix lands, plus reading the log body to confirm the poll now correctly waits.
- **Success criteria**:
  - Workflow log body captures the actual triggered run's completion (`lastRun >= trigger timestamp`) or times out honestly at 30 min.
  - No future "workflow said success but the triggered run partial-ran with X errors" surprise.
- **Cross-refs**:
  - Same class of latent bug as the pre-#277W status-file shape (skip clobbering completed) -- both hide real state behind stale in-memory flags. That one shipped as #277W; this is its workflow-side counterpart.
  - Not blocked by #280W; independent workflow-side fix.

---

### #282W. Alert on partial-with-elevated-errors -- consecutiveFailures gate misses partial runs [P2 -- ALERTING] -- DONE 2026-08-12

**Completion (2026-08-12):** Added a shared two-run alert gate for partial and fatal PCGS prefetch outcomes. Partial alerts include error and call counts plus the first sanitized error; completed runs reset the streak without alerting. The existing per-topic one-hour limiter now covers both ACS Email delivery and unconfigured fallback logging. Focused tests passed 57/57, and the deterministic full suite passed 160 suites / 4,417 tests with `COIN_TEST_SEED=28220260812`.

- **Problem**: `alertPrefetchFailure` fires only from `executePrefetchRun`'s fatal `catch` block at [src/services/prefetchScheduler.js#L378-L380](../src/services/prefetchScheduler.js#L378): `if (failures >= 2) { alertService.alertPrefetchFailure(failures, err.message); }`. But `consecutiveFailures` also increments on **partial** completions (the normal try-path exit where `status = 'partial'`, per the ternary at [prefetchScheduler.js#L400](../src/services/prefetchScheduler.js#L400)). The result: a run that returns 990 calls with 500 timeouts and `status: 'partial'` increments the counter to 2, 3, N without ever triggering an alert. The catch block only fires on truly fatal errors (uncaught exceptions in the try body), which is a much narrower failure mode than "run degraded to partial N nights running".
- **Live evidence (2026-07-05)**: prod `/api/admin/prefetch-status` shows `consecutiveFailures: 3` after two consecutive partial runs (one with 21 calls / 3 timeouts, one with 990 calls / 20+ stored timeouts / ~375 uncharged timeouts). Zero alerts fired. Even had SendGrid been configured, no alert would have been sent because the catch path never executed.
- **Compounding factor**: SendGrid alerting is documented as **NOT CONFIGURED** in production per [docs/memory/background-processes-status.md](../docs/memory/background-processes-status.md#L48-L64). So the alerting failure is currently double-latent: the code path is broken AND the delivery channel is unconfigured. Both must be fixed for alerts to actually reach an operator.
- **Proposed fix (code side)**: move the alert gate out of the catch block and into a shared post-run helper called from all exit paths (normal completion, partial, failed):
  ```js
  // pseudo:
  function maybeAlert(status, failures, primaryError) {
    if (failures >= ALERT_THRESHOLD) {
      alertService.alertPrefetchFailure(failures, primaryError || `${status} run streak`);
    }
  }
  ```
  Threshold stays at `>= 2` (matching current catch behaviour); primaryError becomes either the exception message (fatal) or a synthesized summary (`"partial: 500 timeouts of 990 calls"`).
- **Additional trigger to consider (open question 1)**: alert on a SINGLE run with error-rate > 20% even if `consecutiveFailures` hasn't reached the threshold yet. Rationale: last night's second run had ~38% timeout rate -- one alert-worthy event, not two.
- **Delivery channel (out of scope for this item, tracked separately)**: configuring SendGrid in Azure Key Vault + App Service settings is a separate follow-up documented in `docs/memory/background-processes-status.md` "To Enable Email Alerts (Priority 3)". Without that, alerts continue to write to `cache/alert_log.json` only.
- **Files affected (planned)**:
  - `src/services/prefetchScheduler.js` -- extract `maybeAlert` helper, wire into normal + partial + failed paths (~15 lines)
  - `__tests__/prefetchScheduler.test.js` -- add tests for: (a) partial run at `consecutiveFailures >= 2` triggers alert, (b) normal completed run does not, (c) fatal catch still triggers as before
  - `docs/memory/background-processes-status.md` -- update the alert-topics list to note "PCGS prefetch partial run (with elevated error rate)" as an alert trigger
- **Open questions**:
  1. Add error-rate threshold trigger alongside consecutiveFailures, or gate only on consecutiveFailures? (Recommend: both, since single-night severe partials also warrant attention.)
  2. Rate-limit the alert. If the underlying PCGS API stays slow for a week, we'd alert every night. `alertService` already has 1-hour rate-limiting per topic (per [docs/memory/background-processes-status.md](../docs/memory/background-processes-status.md#L66)); confirm this covers the case adequately.
  3. Whether to reset `consecutiveFailures` on the FIRST successful (non-partial) run after a streak. Currently only `status === 'completed'` resets to 0; `status === 'partial'` increments; this seems right but worth confirming vs "any non-fatal exit resets".
- **Success criteria**:
  - A partial-status run that lands with `consecutiveFailures >= 2` calls `alertService.alertPrefetchFailure` with a meaningful message.
  - Existing catch-path alert behaviour is preserved (regression test).
  - Alert rate-limit prevents floods on multi-night PCGS API degradation.
- **Cross-refs**:
  - Directly follow-up to #277W's observability work; the same telemetry now shows the alerting gap the observability revealed.
  - #281W (workflow poll bug) is complementary: fixing #281W surfaces partial runs in the workflow log; fixing #282W ensures the operator is notified without needing to read logs. Both should ideally land before configuring SendGrid.

---

### #285H. PCGS APR nightly prefetch stalls on first-request HTTP 429 despite available local quota [P1 -- DATA-AVAILABILITY / OPERATIONS] -- IMPLEMENTED / PRODUCTION VALIDATION PENDING 2026-07-31

**Status update (2026-07-31):** The implementation now persists sanitized upstream cooldown state independently of local quota, gates scheduled and manual starts before reset, permits one bounded recovery probe, preserves unexpired cooldown across restart and Pacific day rollover, and exposes the distinction in admin status. Missing or malformed reset headers use a configurable one-hour fallback. Focused recovery and header-propagation tests pass. This item remains open only for the acceptance observation period of three consecutive productive or valid-empty nightly runs without the one-call-then-429 pattern.

**Follow-up (2026-08-13):** Four consecutive production runs established a repeatable 100-success/101st-request-429 boundary despite the published 1,000-call daily entitlement. The scheduler now defaults `PCGS_PREFETCH_OBSERVED_LIMIT` to 100 and subtracts the existing 10-call reserve, limiting a fresh nightly run to 90 calls without changing `DAILY_LIMIT=1000`. Numeric limit/remaining headers from 429 responses are sanitized, persisted in cooldown state, and exposed through prefetch status. Recovery probes cannot widen the run past its initial observed budget, and partial/fatal alerts now use neutral "degraded" wording. Production validation remains pending; no backlog status or scope change is made by this follow-up.

- **Problem**: The nightly PCGS APR prefetch is firing, but recent production runs stop almost immediately on an upstream HTTP 429. The scheduler's local quota state can still report substantial capacity while PCGS rejects the first request, so the local `remaining` counter is not a reliable signal that work may proceed. The breaker correctly prevents a retry storm within the run, but the next night's run repeats the same one-request failure instead of recovering or waiting for an authoritative upstream cooldown.

- **Production evidence** (GitHub Actions status payloads, observed 2026-07-31):
  - 2026-07-24: `lastCallsMade=101`, `lastNewRecords=0`, `lastStatus='partial'`.
  - 2026-07-26, 2026-07-28, and 2026-07-30: each run attempted 1 call, added 0 records, and ended `partial`.
  - Latest recorded error: `PCGS API rate limit exceeded (429) -- breaker tripped` after 0.6 seconds.
  - `consecutiveFailures=16` and `queueRemaining=13942` while the same status payload reported local quota `used=6`, `remaining=994`, `limit=1000`.
  - The July 31 workflow trigger observed the July 30 result because of the separate stale-completion polling defect tracked in #281W.

- **Goal**: Make upstream rate-limit state authoritative enough that the scheduler stops wasting one request per night, reports why collection is unavailable, and automatically resumes useful work after the upstream limit clears.

- **Proposed approach**:
  1. Capture sanitized 429 metadata from the PCGS response (`Retry-After` and rate-limit/reset headers when present) without logging credentials or full response bodies.
  2. Persist an upstream cooldown record separately from the local daily-call counter: `rateLimitedAt`, `retryAfter`/`resetAt`, reason, and last probe outcome.
  3. Gate scheduled and manual prefetch starts on that cooldown. Do not consume a probe every night before the known reset time.
  4. After cooldown expiry, allow one bounded health probe. Clear the breaker only after a successful PCGS response; on another 429, persist the new cooldown and stop immediately.
  5. Reconcile day-boundary and process-restart behavior so an in-memory breaker reset cannot contradict persisted upstream rate-limit state.
  6. Make same-night triggers idempotent while a run, cooldown, or completed attempt already exists. Coordinate with #281W rather than duplicating its workflow run-correlation change.
  7. Expose local quota and upstream availability as distinct fields in `/api/admin/prefetch-status`; do not present `remaining=994` as runnable capacity while upstream cooldown is active.
  8. Temporarily bound nightly calls below the observed 100-request enforcement point while PCGS investigates the entitlement mismatch; retain the official 1,000-call local entitlement separately.

- **Acceptance criteria**:
  - A mocked first-request 429 stores the upstream cooldown, trips the breaker, ends the run `partial`, and makes no additional PCGS calls.
  - Repeated scheduler invocations before `resetAt` make zero PCGS calls and preserve the prior completed-run metrics.
  - The first invocation after cooldown performs one probe; success clears the upstream block and continues the queue, while another 429 re-arms cooldown without a retry loop.
  - Process restart and UTC/Pacific day rollover do not clear an unexpired upstream cooldown.
  - Status output clearly distinguishes `localQuotaRemaining` from `upstreamAvailability`, including the next eligible probe time and sanitized reason.
  - A production observation window completes at least 3 consecutive nightly runs without the current one-call-then-429 pattern; any remaining zero-yield runs are attributable to valid empty APR results rather than transport/rate-limit failure.
  - Tests cover 429 with and without `Retry-After`, malformed headers, persisted recovery after restart, duplicate trigger suppression, and successful post-cooldown recovery.

- **Files (implemented)**:
  - `src/services/pcgsQuotaService.js` -- persisted upstream cooldown and recovery state.
  - `src/services/auctionPriceService.js` -- capture sanitized 429 metadata and pass it to quota state.
  - `src/services/prefetchScheduler.js` -- cooldown/start gates, bounded probe, and status fields.
  - `src/services/pcgsService.js` -- capture the same sanitized 429 quota headers for CoinFacts calls.
  - `src/services/alertService.js` -- neutral degraded-run alert wording for partial and fatal outcomes.
  - `__tests__/pcgsQuotaService.test.js`, `__tests__/pcgsBreakerInteraction.test.js`, `__tests__/prefetchScheduler.test.js` -- regression and recovery coverage.
  - `docs/api-reference.md` -- document the status distinction.

- **Dependencies / cross-references**:
  - Independent of #281W (workflow polls the wrong completion) and #282W (partial-run alerts); those improve visibility but do not repair the 429 loop.
  - Complete this before #280W/#279W yield-history and weighted-queue tuning. Category optimization is not meaningful while the scheduler cannot progress past its first request.

---

### #286H. Evaluate cert-specific PCGS APR enrichment without contaminating grade-wide history [P3 -- RESEARCH / DATA-COVERAGE] -- PROPOSED / DECISION DEFERRED 2026-08-04

- **Finding**: PCGS cert lookup can return metadata and auction appearances already associated with one slab, but official documentation does not support claims that lookup triggers new venue discovery, event tracking, or ingestion. It is not a replacement for `PCGSNo + Grade` prefetch.
- **Current coverage**: Explicit cert queries already use `GetCoinFactsByCertNo` and feed returned auction statistics into valuation. `GetAPRByCertNo` exists but has no caller; nightly prefetch remains grade-wide.
- **Evidence**: 241,700 tracked Terapeak rows contained 15 explicit PCGS-cert mentions representing 13 unique candidates: 12 US classics, 1 US bullion, and 0 world bullion. Public cert pages showed mixed yield, including invalid seller-supplied certs and many valid certs with no sales history.
- **Risk**: Current `fetchByCertNo` merges specimen-specific records into grade-wide storage and marks the grade fresh for 30 days. Automating it could suppress a broader APR fetch with incomplete specimen history.
- **Decision required before planning**:
  1. Keep cert lookup user-triggered only.
  2. Pilot validated cert extraction and separate cert-scoped storage.
  3. Pursue direct/licensed venue coverage instead.
  4. Decline further work.
- **Non-goals**: No automated generic 7-9 digit extraction; no scheduler changes; no claim that cert lookup discovers unindexed sales.
- **Potential files**: `src/services/auctionPriceService.js`, `src/services/pcgsService.js`, `src/services/terapeakService.js`, scheduler/valuation tests.
- **Status**: Preserve for later decision only. Implementation requires separate approval.

---

### #287H. Recover Greysheet world-PCGS coverage and refresh single-flight guard from frozen recursive branch [P2 -- DATA-COVERAGE / PERFORMANCE] -- PROPOSED 2026-08-14

- **Origin**: Recovery item from INC-018. The mixed commit `465da07b` on frozen branch `fix/pr280-onboard-doc-drift` contains useful Greysheet changes but MUST NOT be cherry-picked because it mixes 38 files and unrelated rollback surfaces.
- **Problem**:
  1. `scripts/greysheet-refresh.js` extracts only 3-5 digit PCGS numbers, excluding representative 6-7 digit world-bullion numbers already present in `src/data/pcgsNumbers.js`.
  2. Expanding the target set can make a refresh overlap the hourly scheduler check because refresh completion is recorded only after the run finishes.
  3. Fixed Type-GSID counts in help/docs drift whenever `TYPE_GSID_MAP` changes.
- **Recovery approach**:
  1. Create a fresh branch from current `main`; do not cherry-pick `465da07b` or `baf0c87c`.
  2. Recover only the relevant hunks from `scripts/greysheet-refresh.js` and `__tests__/greysheetHistoryService.test.js`.
  3. Expand static PCGS extraction to 3-7 digits and retain representative 4-5 digit US coverage.
  4. Add module-level single-flight protection so concurrent callers receive the same in-flight Promise and a later call can start after settlement.
  5. Replace fixed Type-GSID counts with wording that targets are enumerated from `TYPE_GSID_MAP`.
- **Strict file allowlist**:
  - `scripts/greysheet-refresh.js`
  - `__tests__/greysheetHistoryService.test.js`
  - `README.md` and `docs/ARCHITECTURE.md` only where Greysheet target behavior is documented
- **Explicit exclusions**:
  - No PCGS prefetch/quota changes.
  - No edits to `src/data/pcgsNumbers.js` or `greysheetTypeMap.js` data.
  - No unrelated documentation truth-sync, agent, Terapeak, cache, or backlog cleanup.
- **Acceptance criteria**:
  - `getAllPcgsNumbers()` includes representative 4-, 5-, 6-, and 7-digit IDs such as `7130`, `32496`, `114425`, and `1004509`.
  - Two overlapping `runRefresh()` calls return the same Promise and perform one run.
  - A call after settlement returns a new Promise.
  - No fixed Type-GSID count remains in changed Greysheet surfaces.
  - Focused Greysheet tests and canonical CI pass.
- **Review / delivery gates**:
  - Tier M: pre-commit + correctness + performance review.
  - One correction pass maximum, followed by one verification rerun.
  - Onboard is delta-scoped to the changed Greysheet contract; pre-existing findings become backlog debt and cannot expand this PR.
- **Rollback**: Revert this PR only; Greysheet scheduler behavior and target extraction return to the prior implementation without affecting PCGS quota or Terapeak operations.

---

### #288H. Isolate Terapeak eviction tests from persisted local cache state [P2 -- TEST-INFRA / DETERMINISM] -- PROPOSED 2026-08-14

- **Origin**: Recovery item from INC-018. The deterministic reset-order fix exists in mixed commit `465da07b` but must be recovered independently.
- **Problem**: `__tests__/terapeakImportEviction.test.js` calls `clearAll()` before `_resetStoreCache()`. The next test can reload the developer's persisted Terapeak cache, causing exact dataset-count assertions to fail in isolation or during pre-commit review.
- **Recovery approach**:
  1. Start from current `main` on a test-only branch.
  2. Reset the in-memory cache handle before calling `clearAll()` in setup and teardown, so the loaded store is cleared once and cannot be rehydrated unexpectedly.
  3. Preserve all exact assertions; do not weaken counts or replace them with containment checks.
  4. Prove the test passes when a non-empty persisted test cache exists through the existing mocked/test storage boundary.
- **Strict file allowlist**:
  - `__tests__/terapeakImportEviction.test.js`
  - A shared test helper only if required to create deterministic temporary storage
- **Explicit exclusions**:
  - No production changes to `src/services/terapeakService.js`.
  - No changes to real `cache/`, `data/terapeak/`, or metadata sidecars.
  - No assertion reductions, retries, skips, or cleanup of unrelated tests.
- **Acceptance criteria**:
  - The suite passes alone and in canonical CI with exact dataset-count assertions unchanged.
  - Tests never write or clear real repository/operator state.
  - Repeated local runs are deterministic with a non-empty developer cache present.
- **Review / delivery gates**:
  - Tier XS/S test-only PR: pre-commit review and author self-review.
  - One focused run plus canonical CI; no repository-wide audit.
  - Delta-scoped Onboard is not required unless a mapped test-process document changes.
- **Rollback**: Revert the isolated test commit; production behavior is unaffected.

---

### #289H. Recover Terapeak hard-challenge stop and dynamic bullion-loop exhaustion behavior [P1 -- BOT-RESILIENCE / OPERATIONS] -- DONE 2026-08-17 (PR #285)

- **Origin**: Recovery item from INC-018. Relevant committed hunks are in `465da07b`; additional unfinished behavior tests and loop seams remain unstaged in `__tests__/terapeakOperator.test.js`, `docs/memory/terapeak-runbook.md`, and `scripts/run-bullion-loop.sh`. Treat all of them as reference only.
- **Problem**:
  1. Deep aggregation must stop immediately on the first canonical hard-challenge signal rather than continue to another candidate.
  2. The stale-bullion wrapper previously used fixed-total assumptions instead of actual exporter exhaustion output.
  3. Existing source-text assertions do not prove exit code, attempt count, or shell-loop behavior.
- **Recovery approach**:
  1. Create a fresh operator branch from current `main`; recover selected hunks manually, never cherry-pick the mixed commit.
  2. Reuse `terapeak-export.py`'s canonical `challenge_indicators(page, response)` detector in `sales-aggregator.py`, including HTTP 403/429, challenge URLs, CAPTCHA/hCaptcha DOM, unusual-activity text, and security-measure pages.
  3. Stop the deep loop on the first signal, perform normal cleanup, and return/exit with the documented nonzero hard-block code.
  4. Make `run-bullion-loop.sh` stop only when the exporter reports actual backlog exhaustion; propagate exporter failures unchanged.
  5. Add narrow dependency seams for executable tests without real browser or network calls.
- **Strict file allowlist**:
  - `scripts/sales-aggregator.py`
  - `scripts/run-bullion-loop.sh`
  - `__tests__/terapeakOperator.test.js`
  - `docs/memory/terapeak-runbook.md` only for changed operator behavior
- **Explicit exclusions**:
  - No changes to anti-bot thresholds, pacing profiles, cookie identity, IP strategy, or Cooldown duration.
  - Never rotate identity/token/IP to evade a block.
  - No live eBay/Terapeak calls in tests.
  - No broad scraper documentation cleanup or unrelated wrapper modernization.
- **Acceptance criteria**:
  - A fake deep candidate list with two terms and a first-term hard challenge attempts exactly one term and exits with code `2`.
  - Shared canonical challenge detection is used rather than a divergent detector.
  - A fake exporter emitting `No terms to process.` causes the bullion loop to exit `0` with backlog-exhausted status.
  - A fake exporter exiting `7` causes the wrapper to exit `7` without another batch.
  - Python and Bash syntax checks, focused operator tests, and canonical CI pass on Windows/WSL-compatible harness paths.
- **Review / delivery gates**:
  - Tier M: pre-commit + correctness + security review because process termination and browser challenge handling are operational safety surfaces.
  - At most one approved finding pass and one verification rerun.
  - Onboard is delta-scoped to these four files and their direct contract; unrelated docs become separate backlog debt.
- **Rollback**: Revert this PR to restore prior deep-loop/wrapper behavior; no data migration is involved.

---

### #290H. Recover agent/workflow safety rules without production-script changes [P2 -- AGENT-SAFETY / PROCESS] -- DONE 2026-08-17 (PR #286)

- **Origin**: Recovery item from INC-018. Ten agent/skill files in `465da07b` contain potentially useful safety and portability changes but are mixed with production and repository-wide cleanup.
- **Problem**:
  1. Agent commands hardcode one Codespace repository path instead of resolving the active repository root.
  2. Server-start guidance can kill an unknown listener on port 3000 without proving process ownership.
  3. Persistence guidance overstates `NODE_ENV=test` as a universal no-write rule instead of the actual requirement: tests must not reach real repository/operator state and may use no-op, mocks, or temporary paths.
  4. Onboard acceptance lacks an enforced delta/pre-existing-debt classification and cycle limit, enabling INC-018 recurrence.
- **Recovery approach**:
  1. Use the agent-customization workflow on a fresh branch from `main`.
  2. Replace hardcoded repo paths with `git rev-parse --show-toplevel` or equivalent current-workspace resolution.
  3. Require command/cwd verification before stopping a port-3000 listener; unknown listeners must be reported, not killed.
  4. Align review guidance around test persistence isolation using `NODE_ENV=test` no-op or injected mock/temp paths.
  5. Add explicit Onboard output categories: `BLOCKING_DELTA`, `PRE_EXISTING_DEBT`, `OPTIONAL`; only the first may block the target PR.
  6. Enforce one mapped-document correction pass plus one verification rerun; repository-wide zero-gap audits require explicit approval and a separate branch.
- **Strict file allowlist**:
  - `.github/agents/code-reviewer.approval-gated.agent.md`
  - `.github/agents/freshness-triage.agent.md`
  - `.github/agents/implementer.approval-only.agent.md`
  - `.github/agents/onboard.agent.md`
  - `.github/agents/pricing-health.agent.md`
  - `.github/agents/sales-aggregator.agent.md`
  - `.github/agents/test-coverage.agent.md`
  - `.github/agents/test-monitor.agent.md`
  - `.github/skills/code-review/SKILL.md`
  - `.github/skills/testing/TESTING-PLAN.md`
  - `docs/memory/agents-and-prompts.md`
  - `__tests__/agentCustomizationContract.test.js` only for enforceable customization contracts not already merged via PR #281
- **Explicit exclusions**:
  - No production JS/Python/Bash changes.
  - No README/architecture/runbook truth-sync beyond the canonical customization inventory.
  - Do not reapply PR #281's already-merged schema-test changes.
- **Acceptance criteria**:
  - Customization contract tests validate frontmatter, inventory, portable paths, safe listener ownership, and delta-scoped Onboard behavior.
  - No changed agent instructs killing an unknown process or running a foreground server.
  - No hardcoded `/workspaces/coin-price-agent` path remains in changed agents.
  - Agent customization evaluation and canonical CI pass.
- **Review / delivery gates**:
  - Tier M customization PR: pre-commit + approval-gated correctness review.
  - Use the agent-customization skill and update the canonical inventory in the same PR.
  - One correction pass plus one verification rerun; no recursive repository audit.
- **Rollback**: Revert only this customization PR; production code and data remain unchanged.

---

### #291H. Recover documentation truth-sync as bounded thematic patches [P3 -- DOCUMENTATION / MAINTAINABILITY] -- DONE 2026-08-17 (PR #287, thematic slice)

- **Origin**: Recovery item from INC-018. Nineteen documentation files in `465da07b` contain a mixture of valid corrections and audit-driven scope expansion. They MUST NOT be merged as one zero-gap sweep.
- **Problem**: Active docs contain some verified drift (module inventories, scraper defaults, 422 flow, Cosmos audit containers, server-side storage, relative links), but combining every correction creates an oversized rollback surface and recreates the failure documented in INC-018.
- **Recovery approach**:
  1. Treat `465da07b`/`baf0c87c` only as a hunk inventory, not a commit to cherry-pick.
  2. Before editing, classify every candidate hunk as `CURRENT_CONTRACT`, `DATED_HISTORICAL_EVIDENCE`, or `DISCARD`.
  3. Group approved current-contract fixes into small thematic PRs, each from current `main`:
     - storage/auth/module inventory,
     - Terapeak operator defaults and two-step 422 flow,
     - Azure/Cosmos/data dictionary,
     - broken relative links/historical banners.
  4. Leave dated backlog, incident, and test-runtime evidence unchanged unless objectively false in its historical context.
  5. Replace volatile counts with dynamic discovery/admin-endpoint wording rather than updating snapshots repeatedly.
- **Strict file allowlist for triage**:
  - `README.md`, `docs/ARCHITECTURE.md`, `docs/data-dictionary.md`, `docs/BACKLOG.md`
  - `docs/memory/README.md`, `agents-and-prompts.md`, `azure-infrastructure.md`, `bulk-evaluate-feature.md`, `codebase-overview.md`, `decision-engine-spec.md`, `ebay-search-filtering-analysis.md`, `future-edits.md`, `label-feature-context.md`, `pool-isolation-rule.md`, `terapeak-data-structure-analysis.md`, `terapeak-export-automation.md`, `terapeak-runbook.md`
  - `docs/runbooks/local-scraper-wsl2.md`, `docs/runbooks/scraper-travel-mode.md`
  - `scripts/README.md` only when changed script contracts require it
- **Explicit exclusions**:
  - No source, test, agent, skill, workflow, cache, or data changes in a docs-only PR.
  - No repository-wide requirement to reach zero pre-existing gaps.
  - No hardcoded test/dataset/container counts unless generated and intentionally snapshot-dated.
  - No duplicate of INC-018 or PR #281 content.
- **Acceptance criteria for each thematic PR**:
  - PR body lists the exact contract and file allowlist.
  - Relative-link validator passes for changed Markdown files.
  - Claims are grounded in current source or clearly labeled historical evidence.
  - Pre-commit review passes; canonical CI runs once.
  - Delta-scoped Onboard returns no `BLOCKING_DELTA`; `PRE_EXISTING_DEBT` is logged for later and does not expand the PR.
- **Review / delivery gates**:
  - Tier XS/S per thematic docs PR unless load-bearing agents/source are touched (then move that work to #290H or another source backlog item).
  - Maximum one correction pass and one verification rerun per PR.
  - User approval is required before selecting each thematic subgroup for implementation.
- **Rollback**: Each thematic PR is independently revertible; never combine all candidate docs into one merge.

---

### #292H. Phase 0: Extract a shared deterministic pricing boundary [P2 -- AI FOUNDATION] -- IMPLEMENTED 2026-08-25

- **Purpose**: Create a stable `priceCoin(input, trustedContext)` application boundary that preserves the existing structured pricing behavior and can be called by both the current routes and a future conversational interface.
- **Completed**:
  - ✅ `src/services/pricingService.js` exported with `priceCoin(input, trustedContext)` function (commit 7db2da5d)
  - ✅ `priceRoute.js` delegates deterministic calculation to `priceCoin()` while retaining HTTP validation, trusted-context derivation, auditing, redaction, safe error handling, and its legacy response contract.
  - ✅ Semiquincentennial search, key-date, mintage, and coin-variant canonicalization moved into the shared service so structured and AI callers cannot diverge.
  - ✅ Parity tests in `__tests__/pricingService.parity.test.js` (19 tests passing), including semiquincentennial, bullion precedence, denomination guard, lunar intent, and exact limitation-text behavior.
  - ✅ Focused `priceRoute`, `priceRouteValidation`, and `pricingService.parity` coverage passes: 3 suites, 71 tests.
  - ✅ Zero behavior change verified: full suite 174/174 suites, 4562/4562 tests passing.
  - ✅ Trust boundary: `trustedContext.isAdmin` and `trustedContext.audience` gate sensitive data
- **Requirements**:
  - Preserve behavioral parity for existing `/api/price`, batch, bulk, bar, history, and collection workflows.
  - Keep caller-controlled coin input separate from server-derived trusted context, including audience, identity, authorization, and redaction state.
  - Keep deterministic domain services independent of any AI provider or orchestration code.
- **Files**: `src/services/pricingService.js` (new boundary), `src/routes/priceRoute.js` (HTTP adapter), `__tests__/pricingService.parity.test.js`, `__tests__/priceRoute.test.js`, `docs/ARCHITECTURE.md`.
- **Acceptance**: Existing route outputs remain contract-compatible; parity tests cover representative coin, bullion, proof, no-data, and authorization paths; no LLM dependency is required; priceRoute behavior is unchanged after refactor.
- **Depends on**: None. This is the prerequisite for #293H.

### #293H. Phase 1: Add a dual-mode conversational pricing vertical slice [P2 -- AI EXPERIENCE] -- DONE 2026-08-17

- **Purpose**: Add an optional conversational entry point alongside the existing structured experience, starting with natural-language coin identification and pricing.
- **Requirements**:
  - Traditional forms, routes, batch tools, collections, comps, history, and bullion workflows remain first-class and usable without an LLM.
  - The LLM interprets natural-language requests and explains results, while deterministic services remain the sole authority for identification, pricing, collection, and market calculations.
  - The first LLM-powered vertical slice exposes exactly three allowlisted tools: `identify_coin`, `price_coin`, and `evaluate_purchase`.
  - The conversational path calls existing deterministic services through those tools; it must not directly access providers, persistence, collection, market-wide, administrative, or mutation functions.
  - Provider failure, unavailable configuration, and ambiguous input degrade to a clear structured response rather than breaking existing workflows.
- **Files**: LLM provider adapter, AI orchestration service, allowlisted tool registry, validated tool-argument schemas, conversational UI surface, focused tests, and API/UI documentation.
- **Completed scope**:
  - ✅ Deterministic `/api/ai/price` route mounted beside the structured pricing route.
  - ✅ Deterministic collection and market tool routes available for future orchestration.
  - ✅ AI Pricing tab and structured handoff UI shell.
  - ✅ Provenance, redaction, audit, ambiguity, and service-failure response shapes.
- **LLM implementation completed**:
  - ✅ Server-side Azure OpenAI adapter is disabled by default and never exposes provider credentials to the browser.
  - ✅ Orchestrator implements natural-language question -> allowlisted tool -> validated deterministic result -> LLM explanation -> AI UI.
  - ✅ Initial registry contains only `identify_coin`, `price_coin`, and `evaluate_purchase`.
  - ✅ Tool arguments are bounded and projected to safe pricing fields; trusted context is server-derived.
  - ✅ Direct internal service calls reuse deterministic identification and pricing functions; orchestration does not call application routes over HTTP.
  - ✅ System policy, bounded follow-up context, provider-disabled/failure/no-data fallbacks, redaction, token/concurrency limits, and prompt-injection rejection are covered.
  - ✅ Focused provider, registry, orchestration, route, security, context, and end-to-end invocation tests pass.
- **Delivery evidence**:
  - ✅ Clean worktree validation at commit `6ba41a2a`: 173 Jest suites and 4,506 tests passed. This evidence is scoped to that AI implementation lineage; later pricing and security changes have separate validation.
  - ✅ Focused AI tests: 8 suites and 38 tests passed; targeted ESLint clean.
  - ✅ UX Reviewer approved the AI Pricing UI with no remaining S2/S3 blockers.
  - ✅ Onboard documentation acceptance passed for the AI implementation lineage at commit `6ba41a2a`.
- **Initial conversation scenarios**:
  - `What is an 1881-S Morgan MS65 worth?`
  - `Someone wants $245 for it. Is that a good deal?`
  - `Why do you think that?`
  - `What about MS64 instead?`
  - `Price a 1921 Morgan.` -- ask the minimum clarification rather than guessing.
  - `Why is Greysheet lower?` -- explain only from deterministic result/source context.
  - No-data pricing -- return uncertainty or clarification without inventing a numerical answer.
- **Explicitly deferred from the initial LLM tool registry**: collection tools, market analytics tools, bulk/lot tools, history tools, administrative tools, OpenAPI/MCP tools, and write/mutation tools. Their existing deterministic endpoints and services remain unchanged and available to the existing application.
- **Tool-boundary documentation required before implementation**: For `identify_coin`, `price_coin`, and `evaluate_purchase`, document the exact tool name, input schema, output schema, reused service/function, validation rules, provenance, allowed caller context, expected errors, timeout, and tests. Prefer internal service calls.
- **Acceptance**: #293H is complete only when a user can enter a natural-language pricing question, a server-side LLM orchestrator selects only from `identify_coin`, `price_coin`, and `evaluate_purchase`, model-produced arguments are validated, deterministic services calculate all numerical results, the LLM explains those validated results, the response is rendered in the AI UI, bounded follow-up context works, and provider/security/failure/end-to-end tests pass. Direct deterministic route calls or a chat-style UI without an LLM orchestrator do not satisfy #293H. The LLM must not calculate FMV, invent prices, invent comp counts or guide prices, bypass deterministic validation, call arbitrary application functions, or access deferred collection and market-wide tools. The existing non-AI pricing experience must still work unchanged when the LLM provider is disabled.
- **Depends on**: #292H.

### #294H. Phase 2: Add provenance, explainability, history, and cross-mode context [P2 -- AI TRUST / AUDITABILITY] -- DONE 2026-08-17

- **Purpose**: Make conversational answers traceable and allow users to move between structured and conversational views without losing trusted valuation context.
- **Requirements**:
  - Reuse valuation version, source, confidence, comp-count, and audit metadata already exposed by deterministic services.
  - Keep licensed/admin-only details audience-gated and redact public responses consistently.
  - Support structured-to-conversation and conversation-to-structured handoff using allowlisted context only.
- **Completed in current slice**:
  - ✅ Public-safe provenance projection with valuation method, algorithm label, confidence, comp counts, source labels, and reproducibility counts.
  - ✅ Structured-context handoff accepts only pricing fields and ignores caller-supplied trusted context or internal fields.
  - ✅ AI response comp provenance is redacted through the existing public response helper.
  - ✅ Valuation audit records receive algorithm/config versions, computed timestamp, request ID, and authenticated actor context.
  - ✅ History context exposes adjacent-year and auction-history summaries without exposing raw licensed identifiers.
  - ✅ UI supports structured-to-conversation and conversation-to-structured handoff.
- **Files**: AI response schema/service, history or audit integration, UI handoff components, focused tests, and mapped documentation.
- **Acceptance**: A response can be traced to its valuation inputs and algorithm/config versions; public and admin views remain correctly gated; a handoff round-trip preserves the intended structured query without accepting caller-controlled trusted context.
- **Depends on**: #293H.

### #295H. Phase 3: Add authenticated collection intelligence [P2 -- AI COLLECTIONS] -- DONE 2026-08-17

- **Purpose**: Let authenticated users ask questions about their own stored collection through deterministic, permission-checked tools.
- **Requirements**:
  - Enforce user ownership and admin boundaries before any collection tool runs.
  - Keep collection CRUD and structured collection views available without AI.
  - Return actionable gaps, valuation summaries, and uncertainty without exposing another user's records or secrets.
- **Files**: Authenticated AI collection tools/routes, collection-context service, UI views, focused authorization tests, and mapped documentation.
- **Acceptance**: Ownership, empty collection, mixed-quality data, and unauthorized access cases are covered; AI-disabled collection workflows remain unchanged; no tool can access arbitrary user IDs supplied by the model or caller.
- **Completed**:
  - ✅ Authenticated `/api/ai/collection` summary and metadata-gap tools use only the verified JWT user ID.
  - ✅ Unsupported intents normalize to the read-only summary tool; caller-supplied user IDs are ignored.
  - ✅ My Coins provides an authenticated handoff into the AI Pricing surface.
- **Depends on**: #294H.

### #296H. Phase 4: Add deterministic market intelligence and analytics [P3 -- AI MARKET INTELLIGENCE] -- DONE 2026-08-17

- **Purpose**: Expose deterministic cross-coin and market analytics as allowlisted tools that the conversational experience can explain without inventing calculations.
- **Requirements**:
  - Build on existing market, history, comp, freshness, and pricing services.
  - Keep analytics reproducible, bounded, and independently callable from the structured UI/API.
  - Clearly distinguish observed data, derived metrics, estimates, and missing data.
- **Files**: Analytics service/tools, structured API/UI surface, conversational adapters, focused tests, and mapped documentation.
- **Acceptance**: Representative trend, comparison, sparse-data, stale-data, and no-data cases are deterministic and documented; analytics do not silently blend incompatible pools or sources.
- **Completed**:
  - ✅ `/api/ai/market` exposes bounded coverage, comparison, and year-series tools over the existing market matrix.
  - ✅ Outputs distinguish observed completed-sale data, derived matrix metrics, and missing observations.
  - ✅ Comparisons are capped at three series and year-series output explicitly avoids claiming daily temporal trends.
  - ✅ Sparse and invalid-input behavior is covered by focused tests; existing structured market APIs remain unchanged.
- **Depends on**: #295H.

### #297H. Phase 5: Evaluate OpenAPI and external-agent/MCP exposure [P3 -- AI INTEGRATION / GOVERNANCE] -- DONE 2026-08-17

- **Purpose**: Evaluate whether selected deterministic tools should be exposed through OpenAPI or MCP for external agents, without committing to an integration that expands the attack surface unnecessarily.
- **Requirements**:
  - Inventory candidate tools, authentication, authorization, rate limits, redaction, audit, and abuse controls.
  - Compare OpenAPI and MCP against the existing route/tool contracts and operational cost.
  - Produce an explicit adopt, defer, or reject decision; no external exposure is implied by the evaluation.
- **Files**: Evaluation report and, only if approved by the decision, narrowly scoped schema/config/tests and documentation.
- **Acceptance**: The decision records threat model, trust boundary, versioning, rate limits, data classification, and rollback; any prototype is disabled by default and cannot bypass existing authorization.
- **Completed**:
  - ✅ Evaluation report: [docs/AI-EXTERNAL-EXPOSURE-EVALUATION.md](AI-EXTERNAL-EXPOSURE-EVALUATION.md).
  - ✅ Explicit decision: defer OpenAPI/MCP external exposure; no external listener, schema, or prototype enabled.
  - ✅ Candidate tools, data classification, threat model, required controls, versioning, audit, and rollback are recorded.
- **Depends on**: #296H.

### #298H. Evaluate OpenRouter as an additional LLM provider for AI conversational pricing [P3 -- AI FOUNDATION / OPERATIONS] -- PROPOSED 2026-08-20

**Origin:** Chat investigation 2026-08-19/20 into whether OpenRouter could serve as an alternative to the single hard-coded Azure OpenAI provider in the Phase 1 conversational pricing vertical (#293H).

**Problem:** `src/services/llmProviderAdapter.js` supports exactly one provider (`azure-openai`) via `providerEnabled()` / `createLlmProvider()`. There is no way to add a second provider (OpenRouter or otherwise) without a code change, and no existing backlog item tracks that work.

**Proposed approach:**
1. Extend `llmProviderAdapter.js` with an `openrouter` branch selected by `LLM_PROVIDER=openrouter`, using `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` env vars.
2. Reuse the existing `complete(payload)` contract so `aiOrchestratorService.js` and the `/api/ai/*` routes require no changes.
3. Call `https://openrouter.ai/api/v1/chat/completions` with `Authorization: Bearer <OPENROUTER_API_KEY>`, same timeout/concurrency guards as the Azure branch.
4. Keep provider selection strictly server-side (env-driven only); no client-supplied provider/model, consistent with `docs/AI-EXTERNAL-EXPOSURE-EVALUATION.md`.
5. No change to external exposure posture -- this stays behind the existing internal `/api/ai/*` routes; #297H's DEFER decision on OpenAPI/MCP is unaffected.

**Acceptance criteria:**
- `providerEnabled()` returns true only when `LLM_PROVIDER=openrouter` and `OPENROUTER_API_KEY` are both set.
- `createLlmProvider().complete()` posts to the OpenRouter endpoint and returns the same `{ role, content, tool_calls }` shape the orchestrator already expects.
- API key is never logged or returned to the caller (mirrors existing Azure test in `__tests__/llmProviderAdapter.test.js`).
- Azure provider path is unchanged and its existing tests still pass.
- `.env.example` and README env-var table document the new optional vars, disabled by default.

**Files (anticipated):** `src/services/llmProviderAdapter.js`, `__tests__/llmProviderAdapter.test.js`, `.env.example`, `README.md`.

**Out of scope:** External OpenAPI/MCP exposure (remains DEFERRED per #297H), client-selectable providers, multi-provider failover/fallback logic (candidate follow-up, not required for first landing).

**Related:** #293H (Phase 1 conversational pricing), #297H (external exposure evaluation, DEFER decision still in force).

---

### #283W. Libertad tracker + Terapeak pool leak -- "onza" weight synonym + specialty-edition variant [P2 -- PRICING-ACCURACY / POOL-ISOLATION] -- DONE 2026-07-14 (PR #230)
- **Problem**: A user searched `2011 Mexican Silver Libertad Proof` and the Live eBay Tracker returned off-weight and specialty-edition comps (e.g. `2023 Mexico Libertad 1/4 Onza Proof Silver Coin...`, `2022 Mexico Elite Libertad Traders 1 oz .999 Proof Silver Coin with COA`). The FMV path reported "8 verified sold comps used" but the source Terapeak dataset (`1oz 2011 libertad mexican proof silver`, compCount 21) contains at least one comp that was not rerouted at import time (`2011 MO SILVER PROOF MEXICO 1/20 ONZA LIBERTAD NGC PF 69 UC`).
- **Root causes** (two independent gaps, both surfaced by the same query):
  1. **"Onza" not recognised as an oz synonym** in `detectWeightFromTitle` at [src/utils/coinMetalProfile.js#L226](../src/utils/coinMetalProfile.js#L226). The OZ regex enumerates `ounces? / ozt / oz` but omits the Spanish `onza` / `onzas`, even though the codebase already knows about it (`BULLION_OK_RE` in `src/utils/filters.js` L84). Consequence: `"1/4 Onza"` and `"1/20 ONZA"` titles return `null`, which the eBay weight-mismatch filter at [src/services/ebayService.js#L1086-L1088](../src/services/ebayService.js#L1086-L1088) treats as "no weight stated -- benefit of doubt" (kept). The same detector is used by Terapeak import-time reclassification at [src/services/terapeakService.js#L778](../src/services/terapeakService.js#L778), so onza-only fractionals stayed in the wrong pool at import time.
  2. **Mint-issued specialty editions share the `proof` title token but skew premiums.** `VARIANT_FAMILY_TOKENS` in [src/services/ebayService.js#L193-L204](../src/services/ebayService.js#L193-L204) had no family for Casa de Moneda "Elite Libertad" / "Libertad Traders" / "Traders Convention" runs. The variant hard filter at [src/services/ebayService.js#L1183-L1197](../src/services/ebayService.js#L1183-L1197) explicitly keeps any comp whose family set contains `proof` when `wantsProof=true`, so specialty-Proof titles slipped through into the standard-Proof pool.
- **Fix**:
  - Extend the `OZ` token regex in `detectWeightFromTitle` to include `onzas?` (both the fraction regex and the numeric regex reuse this token).  Extend the `quarter` / `half` word-form fallbacks to accept `onzas?` too.
  - Add a `specialtyEdition` family to `VARIANT_FAMILY_TOKENS` seeded with `['elite libertad', 'libertad traders', 'traders convention']` (Casa de Moneda-specific tokens; safe against false positives on generic titles).
  - Insert a specialty-family rejection branch in `applyFilters` **before** the `wantsProof + proof-family` allow branch, so specialty is always rejected regardless of the proof-query allowance. Colorized-query branch already rejects specialty naturally (no family match against `colorized`).
- **Files changed**:
  - `src/utils/coinMetalProfile.js` (~4 lines, regex only)
  - `src/services/ebayService.js` (~15 lines: one new family entry, one new filter branch)
  - `__tests__/coinMetalProfileOnza.test.js` (NEW, 12 tests pinning fractional/integer/mixed onza forms)
  - `__tests__/applyFilters.test.js` (adds Step 8b: 4 specialty-edition tests)
- **Validation**:
  - Standalone: `npx jest __tests__/coinMetalProfileOnza.test.js __tests__/applyFilters.test.js __tests__/coinMetalProfileWeightCap.test.js __tests__/coinMetalProfile.test.js` -> 147/147 pass.
  - Full suite: 4185/4186 pass; the one failure (`freshnessReportEvidenceGates.test.js`) is pre-existing on `main` (verified by `git stash`), unrelated to this change.
- **Deferred (out of scope for this PR)**:
  - Terapeak reclassification pass over stored comps -- the onza regex now catches the missed pool routes at *import*, but the existing 21-comp `1oz 2011 libertad mexican proof silver` dataset still contains the ONZA-only fractional(s) and one 2012 comp. A follow-up should run `scripts/reclassify-comps.js` (or equivalent) so the fix propagates to already-stored comps, not just future imports.
  - Broader specialty-edition token expansion (Numismatic Libertad, mint anniversary runs, other national-mint specialty series). The Casa-specific tokens close the reported case; add more as new leaks are reported.
  - The 8-comps verification remains partly indirect: prod's `1oz 2011 libertad mexican proof silver` dataset is confirmed at compCount 21 in `data/terapeak-meta.json`. Enumerating the exact 8 comps that survived to the FMV requires reading the on-server disk file `/mnt/cache/terapeak_sold.json` (the git-tracked meta sidecar is aggregate-only). **Correction to the merged PR body**: there is no `/api/admin/comp-audit` endpoint -- the only comp-related admin route is `GET /api/admin/terapeak-meta` which returns the aggregate sidecar (`src/routes/adminRoute.js` L171). Post-reclassify verification is best done via (a) `GET /api/admin/terapeak-meta` diff, (b) `GET /api/price?query=2011%20Mexican%20Silver%20Libertad%20Proof` before/after, and (c) the kudu console file listing. Tracked in full under **#284W**.
- **Cross-refs**:
  - #282H (weight sanity cap) established the pattern for defensive regex fixes in `detectWeightFromTitle`.
  - INC-013 (WASTE-LEDGER) pool-isolation contract -- specialty editions are effectively a fourth pool distinct from raw/graded/proof and should not blend into any of them.

---

### #284W. Post-#283W: run `scripts/reclassify-comps.js` against prod to purge already-stored onza-mispooled comps [P2 -- PRICING-ACCURACY / OPERATIONS] -- DONE 2026-08-02

- **Production result (2026-08-02)**:
  - Stopped the App Service before the final snapshot so the in-memory store could not overwrite the migration.
  - Verified rollback backup: `/mnt/cache/terapeak_sold.json.bak-20260802T174341Z`, 133,445,423 bytes, SHA-256 `E797C2A526FB6B02987EB4204680D7B6C5F546755CB8B8D32FC3C5AFF96F6915`. Retain through at least 2026-08-09.
  - The initial broad dry run found 140 moves, including unrelated Pandas, generic rounds, and invalid 70 oz destinations, so apply was stopped. The script was narrowed to fractional Libertad reroutes and source-to-target reporting; the final dry run and apply both reported 125 moves.
  - Corrected store: 133,464,687 bytes, SHA-256 `33CFD09A966DD6A1CBF90C8F429780317B4B3D7FF3E64EF474EE51F9D42797E7`. The uploaded file was downloaded and hash-verified before restart.
  - Libertad Proof one-ounce pool spot checks: 2011 `21 -> 19`, 2013 `37 -> 28`, 2016 `38 -> 31`, 2023 `126 -> 122`. The 2011 `1/20 ONZA` and `1/2 Onza` listings now reside in their fractional datasets.
  - Restart verification: App Service state `Running`; `GET /api/health` returned HTTP 200 with fresh process uptime.
  - Rollback remains: stop the App Service, copy the timestamped backup over `/mnt/cache/terapeak_sold.json`, restart, and verify `/api/health`.

- **Problem**: PR #230 (#283W) fixes `detectWeightFromTitle` and `terapeakService.importComps` so future imports correctly reroute Spanish-onza fractional Libertad comps. But the existing Terapeak store already contains comps that were mis-pooled under the old detector. Concretely: `data/terapeak-meta.json` key `1oz 2011 libertad mexican proof silver` has `compCount: 21` including at least one 1/20 ONZA comp (`2011 MO SILVER PROOF MEXICO 1/20 ONZA LIBERTAD NGC PF 69 UC`) and one 2012 comp; other Libertad Proof year keys will have similar contamination. Until reclassified, FMV for those coin/year/pool combinations reflects the polluted pool.

- **Corpus scale** (from `data/terapeak-meta.json` on 2026-07-14):
  - 4,530 total dataset keys
  - 228,432 total comps
  - 453 Libertad-related keys (primary reroute candidates)

- **How the store is actually persisted** (essential to know before designing the fix):
  - **Comps live only in `terapeak_sold.json`** on disk. On the App Service (`coinpricefinder-h3a3b5g0dmdydna4`), `CACHE_DIR = /mnt/cache` (Azure Files mount), so the authoritative file is `/mnt/cache/terapeak_sold.json`.
  - **Cosmos DB `terapeak-sold` container has aggregate meta ONLY, not individual comps.** See `hydrateMetaFromCosmos()` in [`src/services/terapeakService.js`](src/services/terapeakService.js) L341-L387: the boot-time hydrate reads *aggregationMeta markers* from Cosmos and merges them into the in-memory `_store`; it explicitly does NOT pull comps.
  - **`data/terapeak-meta.json` is git-tracked**, produced server-side by `saveMetaSidecar()`. Local devs pull it via `scripts/sync-terapeak-meta.js` (which is READ-only from prod -- confirmed by reading the script header).
  - **Consequence**: to fix mis-pooled comps in prod, you must rewrite `/mnt/cache/terapeak_sold.json` **on the App Service itself**. Running `scripts/reclassify-comps.js` locally rewrites only the codespace cache, which is `.gitignore`d and irrelevant to prod (per [`docs/memory/production-state-lookup.md`](docs/memory/production-state-lookup.md)).

- **Access-path options** (pick one):
  1. **Kudu SCM console + App Service restart** (simplest, no code change). Run the existing `scripts/reclassify-comps.js --apply` on the App Service, then restart so `_store` re-hydrates from the corrected disk file.
  2. **New admin endpoint** (`POST /api/admin/reclassify-comps`) that calls the reclassify logic in-process against the live `_store` and triggers `saveStore()`. Adds a proper feature under branch protection + tests, but is more work.
  3. **Full local pipeline** (fetch prod store -> reclassify -> push back). Not viable today: `sync-terapeak-meta.js` only pulls *meta*, not comps; there is no built-in push-comps path. Would require ad-hoc scripting.

  **Recommended: option 1.** No new surface area, uses the already-tested script, and the restart is a documented operational action.

- **No `/api/admin/comp-audit` endpoint exists** (verified 2026-07-14 by grepping `src/routes/adminRoute.js` -- the only comp-related admin routes are `GET /terapeak-meta` and `GET /stale-datasets`). Any earlier mention of a comp-audit endpoint (including in the PR #230 body) is aspirational, not implemented.

- **Runbook** (option 1, kudu + restart):

  1. **Prerequisite check** -- confirm no active scraper run. Poll `GET /api/admin/prefetch-status` (via read-only workflow logs or curl with `ADMIN_API_KEY`); wait for `state !== 'running'`. Reason: if the server is actively importing comps, its debounced `saveStore()` will overwrite the reclassified disk file (see `saveStore` in `src/services/terapeakService.js` L52-L70, 500ms debounce). Terapeak scraper cadence is nightly; a mid-morning window is safest.

  2. **Backup the current store on the App Service.** Open the Kudu SCM console (`https://coinpricefinder-h3a3b5g0dmdydna4.scm.azurewebsites.net/webssh/host`, requires the same Azure auth as the portal), then:
     ```bash
     cd /mnt/cache
     TS=$(date -u +%Y%m%dT%H%M%SZ)
     cp terapeak_sold.json terapeak_sold.json.bak-${TS}
     ls -lh terapeak_sold.json.bak-${TS}
     ```
     Note the file size and timestamp; keep them for the post-mortem.

  3. **Dry-run.** From the same shell:
     ```bash
     cd /home/site/wwwroot
     node scripts/reclassify-comps.js
     ```
     (The script defaults to dry-run; `--apply` is required to write.) Capture the summary block ("Total comps reclassified: N", per-target-key added/duplicates/total table). Expected outputs to sanity-check:
     - Total reclassified count should be small relative to 228k -- roughly O(hundreds), not O(thousands).
     - Target keys should be dominated by `libertad.*silver.*(twentieth|tenth|quarter|half)` (the fractional onza destinations). If unrelated coin series appear as targets, the token/regex changes need tightening -- STOP and investigate.
     - Row for `1oz 2011 libertad mexican proof silver` should exist and match the specific bug from #283W.

  4. **Apply** (only if dry-run looks clean):
     ```bash
     node scripts/reclassify-comps.js --apply
     ```
     Note the write confirmation line ("Done. Store saved to /mnt/cache/terapeak_sold.json").

  5. **Restart the App Service.** From an authenticated shell on any workstation:
     ```bash
     az webapp restart --name coinpricefinder-h3a3b5g0dmdydna4 --resource-group <RG>
     ```
     (RG is documented in `docs/memory/azure-infrastructure.md`.) Restart forces the in-memory `_store` to reload from the corrected disk file. Without this, the running process's `_store` still holds the old pooling and will overwrite the fix on the next `saveStore()`.

  6. **Wait for meta refresh.** The server writes the aggregate sidecar (`data/terapeak-meta.json` on the App Service) via `saveMetaSidecar()` on the next store mutation. Force one by touching an admin endpoint (`GET /api/admin/terapeak-meta` returns the current sidecar; issue a light no-op mutation if needed). Give it ~30 seconds.

  7. **Pull the corrected meta sidecar into git.** From a dev workstation:
     ```bash
     node scripts/sync-terapeak-meta.js
     ```
     (No flag = write to `data/terapeak-meta.json`; `--check` for a preview.) Requires `APP_URL` and `ADMIN_API_KEY` env vars.

  8. **Open a follow-up PR** with only the updated `data/terapeak-meta.json` + a brief entry in this backlog item marking it DONE with the actual before/after count deltas for the 2011 Libertad case (and a spot-check of at least three other affected Libertad Proof year keys).

  9. **Verify the original bug is fixed.** Re-run the query that triggered #283W:
     ```bash
     curl -s "https://coinpricefinder-h3a3b5g0dmdydna4.azurewebsites.net/api/price?query=2011%20Mexican%20Silver%20Libertad%20Proof" | jq '.valuation | {method, compCount, fmvCore, confidence}'
     ```
     Expected: `compCount` decreases (from 8 to something smaller, reflecting the ONZA-only fractional dropping out); `fmvCore` adjusts modestly. Also open the Live eBay Tracker with the same query and confirm the year-2023 1/4 Onza row and the year-2022 Elite Traders row no longer appear in the matrix.

- **Files touched** (post-merge; not part of PR #230):
  - Server-side: `/mnt/cache/terapeak_sold.json` (rewritten in place; not git-tracked).
  - Git-tracked: `data/terapeak-meta.json` (pulled fresh via `sync-terapeak-meta.js`) + this backlog entry flipped to DONE.
  - No source-code changes expected.

- **Runtime estimate**:
  - Pure script CPU: **10-30 seconds** (~228k comps * two regexes each on a modern App Service worker; JSON write of ~30MB store is another few seconds).
  - Full operator flow (steps 1-9 above): **30-60 minutes** the first time, mostly waiting on scraper-quiet window + restart + meta refresh. Subsequent runs (if this pattern recurs for another synonym) can be faster.

- **Risk**:
  - **In-flight writes.** If a scraper import fires during the reclassify, `_store` gets rewritten out from under the script. Step 1 mitigates via the prefetch-status gate; the App Service restart in step 5 is the belt-and-suspenders.
  - **False-positive reroutes.** Any dry-run row that targets a key unrelated to the fractional-onza case is a signal that the `detectWeightFromTitle` regex or `weightToKeyToken` mapping needs tightening. Do not `--apply` until the dry-run summary is understood row by row.
  - **Backup retention.** Leave `terapeak_sold.json.bak-<ISO>` in `/mnt/cache/` for at least 7 days so a rollback is trivial (`cp bak.json terapeak_sold.json && az webapp restart ...`).

- **Blocking**: none. PR #230 (#283W) has merged; the reclassifier uses the fixed detector via `require('../src/utils/coinMetalProfile')` at the top of the script.

- **Validation checklist** (to be filled in on the follow-up PR):
  1. `/mnt/cache/terapeak_sold.json` size delta before/after (bytes).
  2. Dry-run summary: total reclassified count, top 10 target keys, any unexpected rows.
  3. `1oz 2011 libertad mexican proof silver` `compCount` before vs. after (expected: 21 -> ~18-20; the 1/20 ONZA and 2012 comps should route out).
  4. Curl output for `/api/price?query=2011%20Mexican%20Silver%20Libertad%20Proof` before vs. after (`compCount`, `fmvCore`, `method`, `confidence`).
  5. Tracker matrix for `2011 Mexican Silver Libertad Proof` -- confirm no year-2023 1/4 Onza and no year-2022 Elite Traders row.
  6. `az webapp restart` timestamp + `ps -ef | grep node` on kudu confirming the process PID changed.

- **Cross-refs**:
  - Follow-up to #283W (PR #230). Explicitly deferred there, with the deferral risk documented in the PR body under "Risk & Rollback".
  - [`docs/memory/production-state-lookup.md`](docs/memory/production-state-lookup.md) -- codespace `cache/` is not prod truth; this task MUST run against prod (kudu SSH on the App Service), not against the codespace cache.
  - [`docs/memory/terapeak-runbook.md`](docs/memory/terapeak-runbook.md) -- general Terapeak operational context.
  - [`docs/memory/azure-infrastructure.md`](docs/memory/azure-infrastructure.md) -- App Service name, resource group, Azure Files mount details.
  - [`src/services/terapeakService.js`](src/services/terapeakService.js) L52-L70 (`saveStore` debounce) and L341-L387 (`hydrateMetaFromCosmos`) explain why an App Service restart is required.

---

### #285W. Bar-series variant filter -- coin route silently mixes all bar designs into one FMV [P2 -- PRICING-ACCURACY] -- DONE 2026-08-08 (PR #253, merge `adbf746f`)

**Status update (2026-08-08):** Implemented cataloged bar brand/series intent across the single and batch coin routes. Positively identified competing series are rejected as `barSeriesMismatch`, exact matches receive a scoring bonus, unknown-series titles remain eligible, and pools with fewer than three survivors return `fmvCore: null` with `dataSource.label = 'insufficient-series-comps'`. The response schema now requires explicit grade-pool attribution. Focused tests, the mandatory numismatic audit, and the full suite (146 suites / 4,310 tests) passed before PR #253 merged as `adbf746f`.

**Origin:** User-reported 2026-08-05. Two reproductions on prod-parity server:

- `POST /api/price {"query": "PAMP Suisse 1 gram gold bar Zodiac - Gemini"}` returned FMV null (confidence 87) with 136 survivors mixing Fortuna, Rosa, Lunar Legends, Good Luck Dragon, Diwali Festival, Multigram+25, Cherry Coke, Veriscan, Lady Fortuna Prosperity. Price range $168-$247.
- `POST /api/price {"query": "PAMP Suisse 1 oz silver bar Lady of Liberty"}` returned FMV null (confidence 86) with 218 survivors mixing Lady of Liberty (2 comps), 250th Anniversary USA, Year of the Dragon, Lunar Legends Horse, Lunar Legends Snake, Lady Fortuna. Range $34.99-$227.50.

Both queries produced `null` FMV alongside a high-confidence stamp, which is nonsensical on its own and indicates a downstream gate silently dropping the number.

**Root cause (three layers):**

1. **Wrong-route dispatch.** `/api/price` is the coin route. It never dispatches bar-shape queries to the bar-aware code path. Bar detection at the coin-route level is `pcgs._isBar` only ([src/services/valuationService.js](src/services/valuationService.js) L515), which rarely fires for retail bullion bars.
2. **Bar-series variant filter is never applied by the coin pipeline.** [src/data/barSeries.js](src/data/barSeries.js) exports `getSeriesForBrand`, `detectBarSeries`, and `detectSeriesFromTitle` covering **7 brands / 44 series** (PAMP 22, Geiger 10, Perth Mint 5, Scottsdale 3, Valcambi 1, Heraeus 1, Credit Suisse 2). Only [src/routes/barPriceRoute.js](src/routes/barPriceRoute.js) consumes them. `buildKeywords` / `applyFilters` / `scoreMatch` in [src/services/ebayService.js](src/services/ebayService.js) have no bar-series awareness -- so a query with brand+series intent gets no per-series filter and no scoring bonus.
3. **The catalog already knows the taxonomy.** `GET /api/bar-price/options` returns PAMP with all 12 individual Zodiac series (`Zodiac - Gemini` with alias `twins`) plus Fortuna, Rosa, Lady of Liberty, Multigram, Coca-Cola. Intended design already treats them as distinct FMV pools -- the coin route just isn't consulting it.

**Why it matters (pool-isolation analogue for bars):**

- Metal content is identical across designs at the same weight -- a 1g PAMP gold bar is $67 in melt regardless of design.
- Retail premium differs substantially by design. Sample from 2026-08-05 comps: common (Fortuna, Rosa, Multigram) $168-$196; novelty (Cherry Coke, Diwali) $232-$237; higher-verification (Veriscan, Multigram+25) $237-$247. Limited annual releases (Zodiac Gemini, Lunar Legends) typically sit in the mid-$200s.
- Silent merge produces the structural wrong-answer pattern from WASTE-LEDGER **INC-013** (raw/graded/proof merged) applied to bars: FMV reflects the average premium of an amalgamated pool that is never the market the user's specific bar trades in.
- Same failure mode across **all metals and all cataloged brands** -- both reproductions above are PAMP; a Geiger Fireworks vs Original query would fail the same way.

**Proposed fix -- Phase 1 (this ticket, ~150 LOC + tests):**

- **Intent extraction:** extend `parseDescription` / `buildKeywords` in [src/services/pcgsService.js](src/services/pcgsService.js) + [src/services/ebayService.js](src/services/ebayService.js) to recognize bar brand + series tokens via `detectBarSeries` / `detectSeriesFromTitle` and stamp `expected.barBrand` + `expected.barSeries` on the pipeline context. Canonicalize in [src/utils/coinIntent.js](src/utils/coinIntent.js) alongside other intent fields.
- **Hard filter in `applyFilters`:** add new `removed.barSeriesMismatch` bucket. When `expected.barSeries` is set and the brand is in the catalog, drop comps whose `detectSeriesFromTitle(brand, title)` returns a different series. Do NOT fall through to blend other series when survivors drop below a threshold -- return `null` FMV with an explicit `dataSource: 'insufficient-series-comps'` label instead, mirroring the [#282H proof-skip contract](docs/BACKLOG.md).
- **Score bump in `scoreMatch`:** +10 for exact series match. Neutral (no penalty) when brand is cataloged but no series detected in the comp title, and neutral when brand is not cataloged (see caveat below).
- **Uncataloged-brand graceful skip:** if `getSeriesForBrand(brand)` returns `[]` (Sunshine Minting, Engelhard, Johnson Matthey, Republic Metals, Northwest Territorial Mint, generic .999 bars), the filter is a no-op for that query. Documented as a known gap; catalog growth is a separate small follow-up ticket.

**Test coverage -- `__tests__/barSeriesVariantFilter.test.js` (new), minimum matrix:**

1. **PAMP + Zodiac Gemini (1g gold)** -- rejects Fortuna, Rosa, other 11 zodiacs, Cherry Coke. Reason: `barSeriesMismatch`.
2. **PAMP + Lady of Liberty (1oz silver)** -- rejects Year of Dragon, Lunar Legends, 250th Anniversary USA, Fortuna.
3. **Geiger + Fireworks (1oz silver)** -- rejects Original, Square, Tree of Life.
4. **Cross-metal composition:** PAMP + Rosa (1g gold) keeps only gold Rosa titles; silver Rosa titles get dropped by existing `metalMismatch`, not `barSeriesMismatch` -- proves gate composition.
5. **`scoreMatch` bonus:** exact series match adds +10; cataloged-brand-no-series-detected is neutral; unknown brand is neutral.
6. **Sparse-pool null contract:** `PAMP + Zodiac Sagittarius` (thin market) with <3 filtered survivors returns FMV `null` + `dataSource: 'insufficient-series-comps'`. Blending is NOT permitted.
7. **Uncataloged-brand skip:** query for `Sunshine Minting` bar has `barSeriesMismatch = 0` for all comps; filter is a no-op.
8. **Response surface:** `/api/price` bar responses expose `expected.barBrand` + `expected.barSeries` + `removed.barSeriesMismatch` so `scripts/pricing-health-full.js` and the [`.github/skills/pricing-health` classifier](scripts/lib/pricingHealthClassifiers.js) can catch regressions.
9. **`variantMismatch` bucket unchanged:** existing coin queries (Type 1/Type 2, colorized, etc.) continue to hit `variantMismatch`, not the new `barSeriesMismatch`. Prevents cross-bucket accounting bugs.
10. **Valuation-service contract test:** mirror the [`__tests__/valuationServiceProofLadder.test.js`](__tests__/valuationServiceProofLadder.test.js) pattern for a bar-series analogue -- proves the isolation-first contract is uniform across coins-and-bars.

**Acceptance:**

- Re-running both user reproductions returns either a sensible FMV in the correct band for the specified series, or an explicit `null` with `dataSource: 'insufficient-series-comps'` and no misleading confidence stamp.
- No cross-series blending in any bar query where brand+series are both provided.
- `npm test` full suite green including the 10 new cases above.
- pricing-health classifier picks up `barSeriesMismatch > 50% of prefilter drops` as a new signal class (or explicitly skips it -- decision documented in the PR body).

**Non-goals for this ticket (tracked separately if picked up):**

- **Route auto-dispatch** (Phase 2): `/api/price` detects bar-shape queries and forwards to `/api/bar-price` internally. Cleaner UX; not required for the FMV correctness fix. File as new item after Phase 1 lands.
- **Dataset hygiene** (Phase 3): one-shot audit for `data/terapeak/` bar CSVs with >20% design-token spread; split by series into distinct keys. Improves comp density per series; Phase 1 filters already handle mixed-key ingest correctly at read time.
- **Catalog growth**: add Sunshine Minting, Engelhard, Johnson Matthey, Republic Metals, Northwest Territorial Mint to [src/data/barSeries.js](src/data/barSeries.js). Small independent PR.

**What NOT to do:**

- Do NOT silently merge across series to inflate the survivor count -- the exact wrong-answer pattern from INC-013.
- Do NOT hard-code a "PAMP Zodiac premium multiplier" -- pricing must stay data-driven.
- Do NOT widen the outlier / melt-sanity gates to force a number out of the null branch -- masks the real signal.

**Files:**

- MOD [src/services/ebayService.js](src/services/ebayService.js) (`buildKeywords`, `applyFilters`, `scoreMatch`)
- MOD [src/services/pcgsService.js](src/services/pcgsService.js) (`parseDescription` bar-brand recognition)
- MOD [src/services/valuationService.js](src/services/valuationService.js) (thread `expected.barSeries`; sparse-pool null path)
- MOD [src/utils/coinIntent.js](src/utils/coinIntent.js) (canonicalize `barBrand`/`barSeries`)
- MOD [src/schemas/priceResponse.schema.js](src/schemas/priceResponse.schema.js) (new `barSeriesMismatch` bucket in `removed`)
- NEW `__tests__/barSeriesVariantFilter.test.js`
- MOD [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (filter list)
- MOD [docs/memory/numismatic-terminology.md](docs/memory/numismatic-terminology.md) (pool-isolation contract addendum for bars)

**Related:**

- **INC-013** (WASTE-LEDGER) -- pool-isolation contract that this fix extends to bars.
- **#282H** -- proof-skip null-FMV contract used as the pattern for insufficient-series-comps.
- **#277H** -- specialty-variant (colorized, gilded, etc.) disambiguation. Different intent axis for coins, same design principle.
- **#262W** -- pricing-health-full classifier; a follow-up may add a bar-series-mismatch signal class.

---

### #302W. vnc-login/probe: expose second Akamai challenge on `/sh/research` to the user via noVNC [P2 -- OPERATIONS / DX] -- DONE 2026-08-17 (PR #288)

**Problem observed 2026-08-06 (this session):** After solving the signin CAPTCHA in noVNC (`scripts/vnc-login.py`) and saving 44 cookies, the operator's Cooldown-recovery gate ran `scripts/cookie-health-check.py --probe`, which navigated to `https://www.ebay.com/sh/research` in **headless** Chromium (line 165: `headless=True`). Akamai served a second challenge on that URL, the probe exited **2 (CHALLENGED)**, and the operator hard-stopped in `stopped/fail` with message `post-login Cooldown probe failed (exit=2)`. **The user was never notified of the second challenge and had no way to solve it via noVNC**, even though a visible Chromium browser was up on `DISPLAY=:1` at that exact moment.

Manual workaround this session: ran a one-shot headed Chromium with the saved cookies, navigated to `/sh/research`, and observed an explicit bot-warning page. Shut down cleanly per anti-bot contract; no bypass attempted.

**Root cause -- flow gap, not a bug:**

- `scripts/vnc-login.py` verifies signin only. It exits as soon as the `sin=in` cookie appears; it does NOT navigate onward to the Research page, so any second challenge that fires on first `/sh/research` visit is never rendered to the user.
- `scripts/cookie-health-check.py --probe` is designed to be a cheap, headless, side-effect-free precondition check. Correct in that role, but wrong as the sole gate when the caller has a display available.
- Operator's Cooldown-recovery script (`scripts/terapeak-operator-codespace.sh` lines 234-260) treats probe exit 2 as unrecoverable and stops the run. That's the correct anti-bot behavior IF the user had a chance to solve; today they don't.

**Impact:** Every attempt to restart the operator after any hard-challenge Cooldown fails silently at the probe stage even when the user is present at noVNC and *would* solve the second challenge in seconds. Wastes cookie-refresh cycles (each triggers Akamai attention) and pushes users toward workarounds that could later evolve into contract violations.

**Approach -- pick one; recommendation is 1:**

1. **Extend `vnc-login.py` to also visit `/sh/research`.** After the signin `sin=in` detection, navigate to the Research URL, poll for up to N minutes for `/splashui/` or `/captcha` to clear, save cookies again, exit. If the URL never clears, exit 2 (CHALLENGED) with a clear message to the user. Cleanest fit -- matches the visible-signin pattern users already know.
2. **Make `cookie-health-check.py --probe` headed when `DISPLAY` is set and `--allow-interactive` is passed.** Add a 10-minute manual-solve window in headed mode; keep headless as the default for CI/cron use. More surgical but adds a new flag surface.
3. **New `scripts/verify-research-access.py` helper.** Same shape as the one-shot inline script used to unblock this session (headed Chromium, navigate to `/sh/research`, poll for clear, save cookies). Add it as an official step between `vnc-login.py` and operator start. Runbook lists it explicitly.

Option 1 is cleanest because it collapses login + first-visit-verification into a single flow the user already trusts. Option 3 leaves login untouched (lower risk to that script) but adds a new required step that users have to remember. Option 2 blurs the responsibilities of `cookie-health-check.py`.

**Acceptance:**

- After running `scripts/vnc-login.py` (with the chosen option applied), a subsequent run of `scripts/cookie-health-check.py --probe` returns 0 (HEALTHY) whenever the user did solve any challenges that fired, and returns non-zero only when eBay actually refuses regardless of user action.
- The operator's Cooldown-recovery gate no longer fails with `post-login Cooldown probe failed (exit=2)` in the case where the user was present and could have solved.
- If Akamai serves a hard bot-warning page (not a solvable CAPTCHA), the flow still detects it and stops cleanly with a distinct exit code / reason. **Anti-bot contract stays intact.**
- Runbook ([docs/memory/terapeak-runbook.md](docs/memory/terapeak-runbook.md)) documents the new flow. Anti-bot doc ([docs/memory/anti-bot-operations.md](docs/memory/anti-bot-operations.md)) still governs hard-stops.

**Files (Option 1, expected):**

- MOD `scripts/vnc-login.py` (post-signin navigate + poll + save)
- MOD [docs/memory/terapeak-runbook.md](docs/memory/terapeak-runbook.md) (step 4 update)
- MOD [docs/memory/anti-bot-operations.md](docs/memory/anti-bot-operations.md) (clarify: solvable challenges via noVNC are legitimate; hard bot-warning pages still stop)
- NEW `scripts/test_vnc_login_flow.py` or shell smoke script (dry-run mode assertions)

**Effort/Risk:** Small (Option 1) / Low. Changes are additive; existing exit codes unchanged.

**Non-goals:**

- Do NOT automate CAPTCHA solving (would violate INC-013-equivalent anti-bot contract).
- Do NOT rotate cookies, IP, or fingerprint to evade -- if the /sh/research page shows an unsolvable bot-warning, we STOP.

**Related:**

- [docs/memory/anti-bot-operations.md](docs/memory/anti-bot-operations.md) -- governing contract (compliance guardrails stay unchanged).
- [docs/memory/terapeak-runbook.md](docs/memory/terapeak-runbook.md) -- step 4 (eBay login via VNC) is where this fits.
- #284H -- anti-bot operations hardening; #302W is a specific UX gap discovered during Cooldown recovery.
- This session's shutdown: 2026-08-06T01:20:00Z (approx), risk state stays `Cooldown` from 2026-08-05T13:04:21Z, no bypass attempted.

**Source:** direct user observation this session -- "you didnt tell me or give me a chance to solve for captcha again?" 2026-08-06.

---

<!-- BEGIN fmv-repository-review batch 2026-08-06 -->
<!-- 16 items filed together from the fmv-repository-review pass. -->

### #286W. Unblock CI npm-audit gate -- red baseline is masking real regressions [P1 -- CI / SECURITY] -- DONE 2026-08-10

**Implementation:** Added npm overrides for patched `qs` and `uuid` releases, clearing all production dependency advisories without downgrading ExcelJS. Replaced the stale `xlsx` exception script with a direct `npm audit --audit-level=moderate --omit=dev` gate, so CI now rejects new moderate, high, or critical production advisories. Clean-install audit reports zero vulnerabilities; the focused Excel import suite and full Jest suite pass with `uuid` 11. PR #259 merged at `73ecd053cbc92d4709d6f7ba8d85e8af7666ab5b` after all required CI checks passed; the admin merge overrode self-review protection, not a failed check.

**Problem:** `.github/workflows/main_coinpricefinder-h3a3b5g0dmdydna4.yml`'s `test` job runs `npm audit --audit-level=high --omit=dev` and has been failing for 6+ days on three high CVEs (`ip-address <=10.3.0`, two `fast-uri` host-confusion CVEs) plus moderate `qs` and `uuid`. Every recent PR (#242, #243, #244, #246, #247, #248 in this session) has been admin-merged. A real Jest regression could ship because "CI is always red anyway."

**Approach (pick one, spelled out for reviewer choice):**

1. **1a. Fix in place**: bump `ip-address >= 10.3.1` (once available; check upstream), `fast-uri` to patched version, `qs >= 6.15.2`, `uuid >= 11.1.1`. The uuid bump forces exceljs major-bump. Requires golden-set FMV regression on the Excel-import path.
2. **1b. Exceptions file**: add `audit-ci.jsonc` (or equivalent) with allowlisted CVE IDs and per-CVE justifications. Gate becomes green immediately; real new alerts still fire.
3. **Hybrid**: apply 1a where fixes exist, 1b where they don't.

**Files:** `package.json`, `package-lock.json`, possibly new `audit-ci.jsonc`, CI workflow (if switching to `audit-ci`).

**Effort/Risk:** Small--Medium / Medium (exceljs major bump is the wildcard).

**Validation:** Full `npm test` green on the bumped-deps branch; run the golden-set 14-coin FMV regression; PR CI turns green without `--admin`.

**Related:** current admin-merge pattern is documented in this session's conversation; `.github/dependabot.yml` already tracks weekly bumps but Dependabot PRs #123 / #125 / #134 all hit this same gate. Source: **fmv-repository-review 2026-08-06** REC-1.

---

### #287W. Algorithm/config versioning + valuation reproducibility fields [P2 -- AUDITABILITY / PRICING-ACCURACY] -- DONE 2026-08-11

**Completion (2026-08-11):** Added semantic `algorithmVersion`, cached SHA-256 `configVersion`, and UTC `computedAt` to every valuation outcome, including null-FMV paths. The response schema requires all three fields and focused tests cover stable hashes plus successful/no-data valuations. Implemented as the prerequisite for #288W.

**Problem:** `/api/price` responses ship a `reproducibility` field at runtime but neither the schema ([src/schemas/priceResponse.schema.js](src/schemas/priceResponse.schema.js)) nor the response body declare an `algorithmVersion` (semver of the valuation logic) or `configVersion` (hash of blend-weight constants + [src/data/dealerPremiums.js](src/data/dealerPremiums.js) + [src/data/greysheetTypeMap.js](src/data/greysheetTypeMap.js)). We cannot answer "which model priced this coin on this date." Schema also has `additionalProperties: true` (per #244 telemetry work), which permits silent contract drift.

**Approach:**

- Add `algorithmVersion` (semver string) at [src/services/valuationService.js](src/services/valuationService.js) module scope. Bump per SEMVER when the FMV formula changes.
- Add `configVersion` hash (sha256 of concatenated versioned config sources) computed at server startup and cached.
- Stamp both on every `valuation` response object alongside `computedAt` ISO timestamp.
- Update [src/schemas/priceResponse.schema.js](src/schemas/priceResponse.schema.js) to declare the three fields as required in `valuation`.
- Phase 2 (separate PR): flip `additionalProperties: false` after audit shows no other undocumented fields.

**Files:** [src/services/valuationService.js](src/services/valuationService.js), [src/schemas/priceResponse.schema.js](src/schemas/priceResponse.schema.js), NEW `src/utils/versionHash.js`, NEW `__tests__/valuationVersionStamp.test.js`.

**Effort/Risk:** Medium / Low.

**Validation:** Regression test that identical input + code produces identical version stamps; snapshot on version increment; schema validation still passes.

**Related:** #288W (audit log depends on this), #244 (schema `additionalProperties` history). Source: **fmv-repository-review 2026-08-06** REC-2.

---

### #288W. Valuation audit log -- write every /api/price call to Cosmos [P2 -- AUDITABILITY] -- DONE 2026-08-11

**Completion (2026-08-11):** Added fire-and-forget audit emission for single, batch, and bulk pricing. Versioned records write to lazily provisioned Cosmos `valuation-audit` (`/computedAtDate`) with daily local JSONL fallback. Anonymous records omit actor/IP, admin records may include them, request IDs are retained, and persistence is disabled under `NODE_ENV=test`. Focused tests cover Cosmos, fallback, privacy, and all route paths.

**Problem:** [src/services/auditService.js](src/services/auditService.js) writes admin actions to Cosmos `admin-audit` (signin, admin-granted, etc.) but no valuation calls are recorded. We cannot answer "who priced what coin at what FMV when," which is a real gap for a pricing service that dealers may rely on.

**Approach:**

- Add `writeValuationAudit({query, fmv, method, confidence, algorithmVersion, configVersion, computedAt, actorId?, ip})` to [src/services/auditService.js](src/services/auditService.js) writing to a new Cosmos container `valuation-audit` (partition key `/computedAt-date` for time-based sharding).
- Call it async (fire-and-forget) from `priceRoute` / `pricingBatchRoute` / `bulkEvaluateRoute` after the response is composed. NEVER block the response on the write.
- Fallback: local JSONL under `cache/valuation-audit-YYYY-MM-DD.jsonl` if Cosmos unavailable (same pattern as existing `alertService`).
- Guard: no-op when `NODE_ENV === 'test'` (per INC-002).

**PII:** log `query` verbatim; do NOT log requester's IP unless admin session; DO NOT log JWT or credentials.

**Files:** [src/services/auditService.js](src/services/auditService.js), [src/routes/priceRoute.js](src/routes/priceRoute.js), [src/routes/pricingBatchRoute.js](src/routes/pricingBatchRoute.js), [src/routes/bulkEvaluateRoute.js](src/routes/bulkEvaluateRoute.js), NEW `__tests__/valuationAudit.test.js`.

**Effort/Risk:** Small / Low.

**Depends on:** #287W (must have version stamps first).

**Validation:** Assert Cosmos write called with correct shape (mocked); assert JSONL fallback under simulated Cosmos outage; assert no-op under `NODE_ENV=test`; assert no admin-only fields leak to the audit payload for anon users.

**Related:** existing `admin-audit` container schema. Source: **fmv-repository-review 2026-08-06** REC-3.

---

### #289W. Deep /api/health with downstream dependency status [P3 -- OBSERVABILITY] -- DONE 2026-08-11 (PR #265, merge `7e48312a`)

**Status update (2026-08-10):** The public shallow endpoint retains `{status, uptime}`. Rate-limited, admin-authorized `GET /api/health?deep=1` adds abortable Cosmos reachability, fresh per-provider metals observations, PCGS quota/upstream state, and already-loaded Terapeak dataset health. App Service resolves Key Vault references outside the process, so Key Vault is explicitly `not_probed` rather than reporting false reachability. Concurrent checks are deduplicated and results cached for 10 seconds. Optional failures return HTTP 200 with `overall: degraded`; configured Cosmos failure returns HTTP 503. Responses omit configuration values, credentials, and raw error details.

**Problem:** [server.js](server.js) `/api/health` returns only `{status: 'ok', uptime}`. Load balancers get what they need, but operators cannot diagnose "which downstream is broken" without SSH + logs.

**Approach:**

- Keep `/api/health` trivial (load-balancer safe).
- Add `/api/health?deep=1` (or `/api/health/deep`) that returns:
  - Cosmos reachability (ping `admin-audit` container `.read()` -- fast, no-op).
  - Key Vault reachability if `AZURE_CLIENT_ID` set.
  - Metals provider round-robin health (last-success-per-provider timestamps).
  - PCGS quota state.
  - Terapeak store dataset count.
- Response schema: per-dependency `{status, latencyMs, lastSuccess}`.
- Return HTTP 200 with `overall: 'degraded'` if any non-critical dep down; 503 if a critical one down.

**Files:** [server.js](server.js) or NEW `src/routes/healthRoute.js`, NEW `__tests__/healthDeep.test.js`.

**Effort/Risk:** Small / Low.

**Validation:** Mock each downstream failure mode; assert response shape; ensure no admin data leaks (deep health should be admin-gated OR return only booleans, not counts).

**Related:** #285H (PCGS 429 state visibility). Source: **fmv-repository-review 2026-08-06** REC-5.

---

### #290W. Correlation-ID (X-Request-ID) middleware [P3 -- OBSERVABILITY] -- DONE 2026-08-10 (PR #263, merge `cffb5d2c`)

**Status update (2026-08-10):** Added global request-ID middleware before rate limiting and routes. Safe caller-supplied IDs are echoed; missing or unsafe values are replaced with a UUID v4 generated by Node's built-in crypto API. The ID is attached to `req.id`, returned in `X-Request-ID`, propagated through asynchronous request context, and automatically added to JSON error bodies. Top-level crash logs and alerts include the active request ID when available. Focused middleware and alert-service tests pass. Threading the ID into valuation-audit records remains deferred to #288W because that writer does not exist yet.

**Problem:** No request correlation across services. When an operator sees a bad valuation and asks "why," we cannot correlate the response to server logs without wall-clock guessing.

**Approach:**

- New `src/middleware/requestId.js`: read `X-Request-ID` from header if present; else generate `uuid.v4()`.
- Attach to `req.id` and response header.
- Include in all response `error` bodies.
- Thread through the top-level crash handlers in [server.js](server.js) (`unhandledRejection`, `uncaughtException`).
- Include in the `valuation-audit` write from #288W.

**Files:** NEW `src/middleware/requestId.js`, [server.js](server.js), NEW `__tests__/requestId.test.js`.

**Effort/Risk:** Small / Low.

**Validation:** Assert response header echoes provided ID; assert generated ID is v4; assert `req.id` reaches error handlers.

**Related:** #300W (structured logging depends on correlation ID for real value). Source: **fmv-repository-review 2026-08-06** REC-6.

---

### #291W. Add AGENTS.md at repo root [P3 -- COPILOT / ONBOARDING] -- DONE 2026-08-12

**Completion (2026-08-12):** Added a root discoverability index covering all 14 workspace agents with one-line purposes and direct definition links. The file points to the canonical inventory for prompts, skills, invocation guidance, and workflow rules; the canonical inventory now links back to the root index.

**Problem:** [docs/memory/agents-and-prompts.md](docs/memory/agents-and-prompts.md) is the canonical agent inventory but lives inside `docs/memory/`. External tooling and new contributors that expect the standard `AGENTS.md` at repo root won't find our 14 agents / 6 prompts / 7 skills.

**Approach:**

- Add root-level `AGENTS.md` that is a short pointer + inline table listing agent name / one-line purpose / path.
- Reference `docs/memory/agents-and-prompts.md` and [.github/skills/](.github/skills/) for full details.
- Zero new domain content -- pure discoverability.

**Files:** NEW `AGENTS.md` at repo root, update [docs/memory/agents-and-prompts.md](docs/memory/agents-and-prompts.md) index to cross-reference `AGENTS.md`.

**Effort/Risk:** Small / Zero.

**Validation:** Human review; no tests.

**Related:** [docs/memory/agent-loading-order.md](docs/memory/agent-loading-order.md). Source: **fmv-repository-review 2026-08-06** REC-7.

---

### #292W. Seed docs/adrs/ with 5 ADRs for load-bearing decisions [P2 -- ARCHITECTURE DOCS] -- DONE 2026-08-11

**Completion (2026-08-11):** Added a Nygard-style ADR template/index and five Accepted records covering FMV pool isolation, the Terapeak-first comp cascade, valuation-mode routing, public/admin audience gating, and the Terapeak anti-bot risk-state machine. Each record links to its governing memory docs, implementation surface, and relevant WASTE-LEDGER incident. Added the ADR index to `docs/ARCHITECTURE.md`.

**Problem:** No ADRs. Five high-stakes decisions with high blast radius live in memory docs + WASTE-LEDGER, which functions as an implicit ADR log but doesn't follow the Context/Decision/Consequences shape. External readers cannot answer "why does this system make this design choice."

**Approach:**

- New `docs/adrs/` directory with the ADR template ([Nygard style](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions.html)).
- Seed with five ADRs:
  1. **ADR-001**: Pool isolation for FMV computation (raw / graded / proof / RP as four distinct pools).
  2. **ADR-002**: Terapeak-first comp cascade (Terapeak > Finding > Browse).
  3. **ADR-003**: Bullion-spot-premium vs certified/raw-blend routing.
  4. **ADR-004**: Public/admin audience gating (`_source: "terapeak"` redaction).
  5. **ADR-005**: Anti-bot risk-state machine (Normal/Elevated/Challenged/Cooldown).
- Each ADR: 1 page, links to related memory docs and WASTE-LEDGER incidents.
- Add index in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

**Files:** NEW `docs/adrs/ADR-001` through `ADR-005`, MOD [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

**Effort/Risk:** Medium / Zero.

**Validation:** Human review; consistency check against source memory docs.

**Related:** [docs/memory/numismatic-terminology.md](docs/memory/numismatic-terminology.md), [docs/memory/anti-bot-operations.md](docs/memory/anti-bot-operations.md), [docs/WASTE-LEDGER.md](docs/WASTE-LEDGER.md) INC-013. Source: **fmv-repository-review 2026-08-06** REC-8.

---

### #293W. Automate post-run Terapeak progress commit [P2 -- OPERATIONS] -- DONE 2026-08-11

**Completion (2026-08-11):** Added a fail-closed post-run helper that resolves either operator state schema, aggregates the selected run's pass telemetry, previews changes without mutation, and permits only Terapeak CSV/meta files. Apply mode requires `main` and a clean staging area, creates a run-specific branch, commits and pushes it, and opens a manual-merge PR with totals. Added temporary-repository Jest coverage for dry-run, no-change, branch/staging/untracked-file guards, and the complete apply workflow, plus runbook and script-catalog documentation.

**Problem:** After a Terapeak operator run (e.g. run 20260805T063214Z-43164 this session), the modified CSVs and freshness sidecar sit as working-tree drift until someone remembers to commit them. Cooldown-terminated runs are the most-forgotten case. Two PRs (#246 and #248) had to be filed manually this session to catch up.

**Approach:**

- NEW `scripts/commit-terapeak-progress.sh` that:
  - Reads `cache/terapeak-operator-codespace.state.json` for `RUN_ID` and stats.
  - `git status` to detect changed CSVs + `data/terapeak-meta.json`.
  - Excludes `cache/greysheet_history.json` and skip-worktree'd deletions.
  - Guards: no changes -> exit 0; not on `main` -> refuse; unusual untracked files -> refuse.
  - Creates branch `data/terapeak-refresh-<RUN_ID>`, commits with canonical message including run totals (from `cache/terapeak-runs/passes.jsonl`).
  - Pushes, opens PR via `unset GITHUB_TOKEN GH_TOKEN && gh pr create`.
  - Prints the PR URL. Merge is still manual.
- Update [docs/memory/terapeak-runbook.md](docs/memory/terapeak-runbook.md) "Post-run" section.
- Phase 2 (separate item): evaluate calling the helper from the operator's EXIT trap after clean stops.

**Files:** NEW `scripts/commit-terapeak-progress.sh`, MOD [docs/memory/terapeak-runbook.md](docs/memory/terapeak-runbook.md), NEW `__tests__/commit-terapeak-progress.test.sh` (bats) or Python smoke test.

**Effort/Risk:** Small / Low (helper is a workflow wrapper).

**Validation:** Manual runs with `--dry-run` on a codespace with a recent run; assert no unexpected files staged; assert PR message contains run stats.

**Related:** PR #246 (CSV commit) + PR #248 (meta commit) established the canonical shape this script codifies. Source: **fmv-repository-review 2026-08-06** REC-9.

---

### #294W. Test suite runtime budget -- shard CI or triage slow suites [P3 -- CI / DX] -- DONE 2026-08-11

**Problem:** A seeded in-band baseline ran 489.9s (513.3s wall clock) against the 60s budget. One integrity suite consumed 341.5s (70% of Jest runtime). See [testing/test-runtime-294w-baseline.md](testing/test-runtime-294w-baseline.md).

**Approach:**

- Phase 1: mine `.test-metrics/test-runs.jsonl` for the top 20 slowest suites and top 20 slowest tests. Deliver an analysis report (no code changes).
- Phase 2 (data-driven): fix the top offenders (usually a slow beforeAll or unnecessary async fanout).
- Phase 3 (if still over budget): introduce `jest --shard` in CI (2-3 shards) and update the workflow to fan out.

**Progress (2026-08-11):** Phase 1 complete. Added a reproducible full-JSON top-20 analyzer and expanded retained metrics to 20 suites/tests. Phase 2 started: caching immutable CSV parses and the global source-price index reduced `terapeakDataIntegrity.test.js` from 341.5s to 55.0s (84%) with all 111 tests passing. Fake timers and production timer cleanup reduced the Excel suite from 16.5s wall time with an open handle to a clean 3.6s Jest run. The canonical suite passes in 96.3s (99.6s wall), still above budget; a four-worker experiment took 89.3s and was rejected.

**Completion (2026-08-11):** A V8 CPU profile showed the remaining critical path was reading and parsing all 3,593 Terapeak CSVs for a seeded suite that exercises only a sampled and pinned cohort. `autoImportFolder({ includeFiles })` now supports targeted real-data imports; the integrity suite fell from 55.0s to 15.1s while retaining a majority-resolution guard. The final hardened canonical run passed 155 suites / 4,346 tests in 47.9s (50.7s wall), meeting the 60s budget. Phase 3 sharding was not needed.

**Files:** [scripts/test-metrics/analyze-slow-tests.cjs](scripts/test-metrics/analyze-slow-tests.cjs), [__tests__/terapeakDataIntegrity.test.js](__tests__/terapeakDataIntegrity.test.js), [src/services/terapeakService.js](src/services/terapeakService.js), [src/utils/excelMapper.js](src/utils/excelMapper.js).

**Effort/Risk:** Small (analysis) + Medium (parallelism) / Low.

**Validation:** Local suite <=60s; CI wall clock reduction >=25%.

**Related:** [docs/testing/test-monitor.md](docs/testing/test-monitor.md) budget. Source: **fmv-repository-review 2026-08-06** REC-10.

---

### #295W. Property-based tests for FMV math [P3 -- TEST-DEPTH] -- DONE 2026-08-17 (PR #289)

**Problem:** Fuzzy numerical functions (`computeWeightedMedian`, `computeConfidence`, `applyFilters` attrition math, weight-based melt-sanity ceiling) are tested with fixed fixtures. Edge cases (empty pools, single-item pools, extreme premium clamps, degenerate weights) rely on human insight to enumerate. Property-based generation would surface classes we don't think to write.

**Approach:**

- Add `fast-check` dev dependency.
- Write property tests for at minimum:
  - `computeWeightedMedian` is monotonic in each comp price.
  - `computeWeightedMedian` result lies between min and max of input prices.
  - `computeConfidence` output is bounded 0-100.
  - `applyFilters` never returns MORE comps than it received.
  - `detectWeightFromTitle` returns null OR a value in (0, MAX_PLAUSIBLE_WEIGHT_OZ].
- Enforce shrinking is disabled or bounded to keep runtime under 5s per property.

**Files:** NEW `__tests__/valuationServiceProperty.test.js`, NEW `__tests__/coinMetalProfileProperty.test.js`, [package.json](package.json) devDependency add.

**Effort/Risk:** Medium / Low.

**Validation:** Full suite + new property tests green; no runtime regression.

**Related:** existing test files that would be complemented (not replaced). Source: **fmv-repository-review 2026-08-06** REC-11.

---

### #296W. Contract tests for external comp sources [P3 -- TEST-DEPTH / RESILIENCE] -- DONE 2026-08-17 (PR #290)

**Problem:** eBay Marketplace Insights, PCGS APR, Greysheet CDN, and Numista responses are all mocked via `axios-mock-adapter`. If any upstream changes response shape, our unit tests happily pass and we discover the drift in production. Terapeak CSV format is documented but not contract-tested against a real export.

**Approach:**

- Record a small set of real-shape responses (one per source, PII-redacted, committed to `__tests__/fixtures/upstream-shapes/`).
- Add contract tests that assert each service parses the real-shape fixtures without error.
- Refresh cadence: manually every 3-6 months or on user report of upstream change.
- Do NOT introduce `pact` broker or full contract-testing infra -- overkill for a repo this size.

**Files:** NEW `__tests__/fixtures/upstream-shapes/{ebay,pcgs-apr,greysheet,numista,terapeak-csv}.json`, NEW `__tests__/upstreamContractShapes.test.js`.

**Effort/Risk:** Small (initial) / Low. Manual refresh is a small ongoing cost.

**Validation:** Fixtures are redacted (no seller usernames, no cert numbers). Contract tests fail if service parser regresses.

**Related:** existing `terapeakDataIntegrity.test.js`. Source: **fmv-repository-review 2026-08-06** REC-12.

---

### #297W. Performance benchmarks for bulk evaluator (500-coin path) [P3 -- PERFORMANCE / PRICING-ACCURACY] -- OPEN 2026-08-06

**Problem:** [src/services/bulkEvaluateService.js](../src/services/bulkEvaluateService.js) supports the current 50-500 coin product range, 10-coin per-job concurrency, and 3 concurrent jobs. No benchmark exists for the 500-coin path. Under load or with unusual comp shapes we may already be slow; we won't know until we ship a regression.

**Approach:**

- NEW `scripts/benchmark-bulk-evaluate.js` -- runs a canonical 100 / 250 / 500-coin lot through the API against a local server. Emits p50/p95/p99 per-coin and end-to-end.
- Record baseline in `docs/performance/baselines/bulk-evaluate.json`.
- Optional CI: PR-triggered benchmark against baseline; alert if p95 regresses >20%.

**Files:** NEW `scripts/benchmark-bulk-evaluate.js`, NEW `docs/performance/baselines/bulk-evaluate.json`, optional CI workflow addition.

**Effort/Risk:** Small (script) + Small (CI wiring) / Low.

**Validation:** Baseline captured; regressions surfaced on subsequent runs.

**Related:** [docs/memory/bulk-evaluate-feature.md](docs/memory/bulk-evaluate-feature.md). Source: **fmv-repository-review 2026-08-06** REC-13.

---

### #298W. SPA refactor -- extract 3,400 LOC inline JS/CSS from public/index.html [P3 -- FRONTEND / SECURITY] -- OPEN 2026-08-06

**Problem:** [public/index.html](public/index.html) contains ~3,400 lines of inline JavaScript and inline CSS. This forces Helmet CSP to permit `unsafe-inline` for `script-src` and `style-src`, weakening XSS defense. It also makes client-side unit testing very difficult -- the frontend test surface is limited compared to what could be tested if code lived in separate modules.

**Approach:**

- Phase 1: extract inline JS into `public/js/*.js` modules (~5-10 files by feature area: coin lookup, portfolio, admin panel, market matrix, imports).
- Phase 2: extract inline CSS into `public/css/*.css`.
- Phase 3: drop `unsafe-inline` from CSP; add nonces for the small residual inline blocks.
- Migrate any client-side state to the existing `public/js/storage.js` pattern.
- Add tests for the extracted modules under [__tests__/frontend/](__tests__/frontend/).

**Files:** NEW `public/js/*.js` modules, NEW `public/css/*.css` files, MOD [public/index.html](public/index.html) (shrinks dramatically), MOD [server.js](server.js) CSP config, NEW `__tests__/frontend/*.test.js` per module.

**Effort/Risk:** Large / Medium (SPA behavioral regression risk without adequate manual QA).

**Validation:** Manual smoke: lookup, portfolio CRUD, admin dashboard, imports. Automated: existing frontend tests + new per-module tests.

**Related:** [server.js](server.js) CSP config note about future refactor target. Source: **fmv-repository-review 2026-08-06** REC-15.

---

### #299W. Frozen valuation snapshot feature [P3 -- AUDITABILITY / FEATURE] -- OPEN 2026-08-06

**Problem:** Once #287W ships version stamps, we can distinguish "this FMV was computed by algorithm 2.4.0 on 2026-08-05" from a new call today. But there is no mechanism to REPLAY an old valuation with the exact algorithm version and config that priced it. Historical portfolio reports will drift as the model evolves.

**Approach:**

- Admin-only endpoint `POST /api/admin/valuation/freeze` accepting `{coinId, computedAt}` -- stores the full response envelope in Cosmos `valuation-frozen`.
- Optional operator UI in the admin panel to freeze a lot at a moment in time.
- `GET /api/admin/valuation/frozen/{id}` returns the frozen envelope verbatim.
- Reports read frozen envelopes for historical rows and live valuations for current rows.
- Do NOT try to replay algorithm 2.3.0 with 2.4.0 code -- freezing the OUTPUT is the reliable path.

**Files:** NEW `src/routes/frozenValuationRoute.js`, MOD [src/services/coinStorageService.js](src/services/coinStorageService.js) (optional linkage), MOD [docs/api-reference.md](docs/api-reference.md), NEW `__tests__/frozenValuation.test.js`.

**Effort/Risk:** Medium / Low.

**Depends on:** #287W (need version stamps to be worth freezing).

**Validation:** Frozen envelope round-trips exactly; version stamps preserved; no accidental live-recompute on frozen fetch.

**Related:** #287W, #288W. Source: **fmv-repository-review 2026-08-06** REC-16.

---

### #300W. Structured logging (pino) with correlation IDs [P3 -- OBSERVABILITY] -- PHASE 1 DONE 2026-08-11 (PR #264, merge `5ecaebb7`); LATER PHASES OPEN

**Status update (2026-08-10):** Phase 1 adds Pino as a production dependency, a JSON logger with `LOG_LEVEL` support and common-secret redaction, automatic #290W request-ID injection, and API completion logs without query strings or client IPs. Server start/crash events and `prefetchScheduler` now emit structured fields. Remaining phases migrate `terapeakService`, `ebayService`, and the long tail of services incrementally; Azure JSON parsing configuration remains an operational follow-up.

**Problem:** All logging is unstructured `console.log|warn|error`. Distributed debugging (Codespace, App Service, workflow logs) is manual grep. #120 is a very old backlog note about this.

**Approach:**

- Add `pino` dev dependency.
- New `src/utils/logger.js` -- pino instance with structured JSON output. Level from `LOG_LEVEL` env var (default `info`).
- Incremental replacement of `console.*` service by service. Start with [src/services/prefetchScheduler.js](src/services/prefetchScheduler.js), [src/services/terapeakService.js](src/services/terapeakService.js), [src/services/ebayService.js](src/services/ebayService.js) -- the noisiest ones.
- Wire the correlation ID from #290W into every log call in request-scoped code.
- Configure Azure App Service to parse JSON stdout.

**Files:** NEW `src/utils/logger.js`, MOD across [src/services/](src/services/) incrementally (multiple small PRs), MOD [server.js](server.js) startup log line, [package.json](package.json).

**Effort/Risk:** Medium (long tail) / Low.

**Depends on:** #290W (correlation ID middleware is the payoff for structured logs).

**Validation:** Sample calls emit valid JSON per line; ndjson parseable by `jq` end-to-end; no log-body PII.

**Related:** legacy backlog #120 (supersedes it). Source: **fmv-repository-review 2026-08-06** REC-17.

---

### #301W. Dockerfile + local docker-compose for developer parity [P3 -- DX] -- OPEN 2026-08-06

**Problem:** No Docker artifacts. Prod deploys via Azure App Service. Developers on non-Codespaces machines rebuild `.env` + `npm ci` + `node server.js` manually. This makes reproducing a prod-shaped bug locally harder than it needs to be. Not urgent -- Codespaces + the Surface path both work today.

**Approach:**

- NEW `Dockerfile` -- Node 22 alpine, `npm ci --omit=dev`, copy source, run `node server.js`. Non-root user.
- NEW `docker-compose.yml` -- app + optional Cosmos emulator + Azurite (Blob emulator).
- NEW `.dockerignore` mirroring `.gitignore`.
- Update [README.md](README.md) Setup section with "Docker (optional)" subsection.
- Do NOT change the App Service deploy pipeline (it uses `azure/webapps-deploy@v3` on source).

**Files:** NEW `Dockerfile`, NEW `docker-compose.yml`, NEW `.dockerignore`, MOD [README.md](README.md).

**Effort/Risk:** Small / Low.

**Validation:** `docker build .` succeeds; `docker compose up` starts app; `curl localhost:3000/api/health` returns 200.

**Related:** [docs/memory/azure-infrastructure.md](docs/memory/azure-infrastructure.md) production topology stays unchanged. Source: **fmv-repository-review 2026-08-06** REC-18.

---

<!-- END fmv-repository-review batch 2026-08-06 -->

### #264W. Per-machine backlog ID convention (W/H suffix) [P2 -- PROCESS] -- DONE 2026-06-04
- **Problem**: This project is worked on from two machines that may both add backlog items without coordinating. Without per-machine namespacing, the first new entry on each machine claims the same next-integer ID, forcing post-hoc renumbering (e.g., this session: drafted #260-#262, collided with PR #118's #260, renumbered to #261-#263, then again to #260W-#262W).
- **Fix**:
  - New top-level convention in `docs/BACKLOG.rules.md` ("Per-machine ID convention"): every ID from #264W onward carries a `W` (Codespace) or `H` (home workstation) suffix; the two series are independent.
  - `.machine-id` file at repo root holds the single letter; gitignored so it never travels in commits.
  - `scripts/machine-id.sh` reads the file, validates it (must be `W` or `H`), prints the letter on stdout; errors with a setup-instructions message on stderr if missing.
  - `.github/copilot-instructions.md` adds a one-line pointer so any Copilot agent reads the rule on session start.
  - `.github/agents/onboard.agent.md` Phase 0 adds a `.machine-id` existence check + a "next-in-series" scan that prints the next available `#NW` and `#NH`.
  - `.github/pull_request_template.md` adds a reminder line under "Backlog Reference".
- **Grandfathered**: All bare-number IDs (#1 .. #263) keep their bare form forever. No retroactive renames.
- **One-time setup per machine**: `echo W > .machine-id` (Codespace) or `echo H > .machine-id` (home). Verified working on this machine: `scripts/machine-id.sh` -> `W`.
- **Files**: `docs/BACKLOG.rules.md`, `.gitignore`, `scripts/machine-id.sh` (NEW), `.github/copilot-instructions.md`, `.github/agents/onboard.agent.md`, `.github/pull_request_template.md`.

---

### ~~177. Holdout Validation Test -- FMV vs Actual Sales [DONE]~~

Implemented as `__tests__/holdoutValidation.test.js` with `holdoutSplit` + IQR comparison. Verified May 31, 2026.

---

### ~~187. Bar Pricing Health Check Script [DONE]~~

`scripts/bar-pricing-health.js` exists with 50+ test cases and melt-floor assertions. Verified May 31, 2026.

---

### ~~190. Classification Audit Agent [DONE]~~

`.github/agents/numismatic-audit.agent.md` exists. Verified May 31, 2026.

---

### ~~191. Pricing Regression Audit Tool [DONE]~~

`scripts/pricing-regression.js` exists with golden coin set, drift checking, and baseline comparison. Verified May 31, 2026.

---

### ~~192. Filter Correctness Audit Tool [DONE]~~

`scripts/classification-audit.js` exists. Verified May 31, 2026.

---

### ~~193. Historical FMV Drift Monitor [DONE]~~

`scripts/fmv-drift-monitor.js` snapshots FMV for 20 benchmark coins (US + world bullion + bars + numismatic) to `cache/fmv-snapshots.json`. On each run, fetches spot via `/api/metals`, prices each benchmark via `/api/price`, compares against the most recent prior snapshot. Flags bullion drift >5% beyond spot movement and numismatic drift >15% (RED if 2× threshold). Premium-band outliers via #196 table. Keeps last 52 snapshots; exits 2 on RED finding for CI integration. `--no-save` for diagnostic runs, `--json` for machine output.

**Files:** `scripts/fmv-drift-monitor.js`, `src/data/dealerPremiums.js`

---

### ~~195. RRV (Retail Replacement Value) Calculation Mode [DONE]~~

`src/services/valuationService.js` L354-368 computes `rrv` from Greysheet CPG retail when available, falls back to spread-derived markup or default 20%. Returned in valuation payload at L421. Verified May 31, 2026.

---

### ~~196. Dealer Premium Benchmark Table for Bullion Anomaly Detection [DONE]~~

`src/data/dealerPremiums.js` exports `PREMIUM_RANGES` (29 rows covering ASE, AGE 1oz + fractional, Gold Buffalo, Maple, Krugerrand, Panda, Libertad, Britannia, Philharmonic, Kookaburra, Lunar, Platinum Eagle, plus generic 1g/small/1oz gold bars and 1oz/10oz/100oz silver bars). Helpers `lookupPremiumRange(parsed)`, `classifyPremium(premium, range)` → `low|normal|high|unknown`, and `computePremium(fmv, melt)`. Consumed by the #193 drift monitor for premium-outlier flags. 17 unit tests in `__tests__/dealerPremiums.test.js`.

**Files:** `src/data/dealerPremiums.js`, `__tests__/dealerPremiums.test.js`, `scripts/fmv-drift-monitor.js`

---

## PCGS World Coin Number Extraction

Tracked from May 2026 audit. All depend on Pop Report extraction; some pages use JS-rendered links requiring Playwright or backward-search workarounds.

### ~~206. Kookaburra 2006-2025 PCGS Numbers [DONE]~~

Full 1992-2026 series populated in `src/data/pcgsNumbers.js` (`AUSTRALIA_KOOKABURRA_SILVER`, lines 477-494). Verified May 31, 2026.

---

### ~~207. Krugerrand 1oz Gold PCGS Numbers [DONE]~~

1967-2026 populated in `SOUTH_AFRICA_KRUGERRAND_GOLD` (lines 497-522). Some years (1986, 1992, 1996, 1997, 2001, 2003, 2006) intentionally missing -- not in PCGS pop report.

---

### ~~208. Kangaroo 1oz Silver PCGS Numbers [DONE]~~

1993-2026 populated in `AUSTRALIA_KANGAROO_SILVER` (lines 524-542). 2012 and 2014 intentionally absent -- not in pop report for base silver coin.

---

### ~~209. Maple Leaf Silver PCGS Numbers [DONE]~~

1988-2026 populated in `CANADA_SILVER_MAPLE_LEAF` (lines 544-563).

---

### ~~210. Britannia Silver PCGS Numbers [DONE]~~

1998-2026 populated in `GREAT_BRITAIN_BRITANNIA_SILVER` (lines 565-582).

---

### ~~211. Philharmonic Silver PCGS Numbers [WONTFIX]~~

**Resolution (May 31, 2026):** PCGS does not appear to maintain a pop-report category for Vienna Philharmonic Silver -- no portal entry, no reverse-lookup path from cert numbers yielded a series. Closed as WONTFIX; revisit if PCGS adds tracking. Other world bullion proceeds without this entry.

---

### ~~212. Panda Silver PCGS Numbers [DONE]~~

1989-2026 populated in `CHINA_PANDA_SILVER` (lines 585-606). Weight changed from 1 oz to 30g in 2016 -- noted in source comment.

---

### ~~213. Lunar Silver (Perth) PCGS Numbers [DONE]~~

All three Perth Lunar series populated:
- `AUSTRALIA_LUNAR_HALF_OZ` 1999-2026 (lines 631-647)
- `AUSTRALIA_LUNAR_SILVER` 1oz 1999-2026 (lines 650-666)
- 2oz series also present in same file

Also includes `CHINA_LUNAR_SILVER` (1997-2011) for completeness.

---

### ~~214. Enable APR Prefetch for World Coins [DONE]~~

**Root cause:** `extractAllPcgsNumbers()` in `src/services/prefetchScheduler.js` matched `:\s*(\d{3,5})\b` -- a regex that silently skipped every 6-7 digit PCGS number. All world bullion series (Kookaburra 114425, Krugerrand 564601, Maple Leaf 1004509, Britannia 1001434, Panda 1000705, Perth Lunar 170456, etc.) were excluded from the nightly queue even though they were present in `pcgsNumbers.js`.

**Fix (May 31, 2026):** Changed regex to `\d{3,7}` in `src/services/prefetchScheduler.js` lines 113-127. Queue size jumps from 745 → 1243 distinct PCGS numbers (+498 world bullion entries from #206-#210, #212, #213). #211 (Philharmonic) closed WONTFIX; no longer a blocker.

**Test:** `__tests__/prefetchScheduler.test.js` -- new `world bullion extraction (#214)` suite asserts seven sample 6-7 digit PCGS numbers reach the extractor. All 14 tests pass.

**Capacity note:** ~498 new numbers × 11 grades ≈ 5,478 new combos; at ~990 calls/night the full first-pass world bullion sweep completes over ~5-6 nights, then settles into normal refresh cadence.

---

### ~~215. Review/Merge/Close Stale Open PRs [DONE]~~

All four PRs already merged on 2026-05-25, six days before this backlog item was imported. Verified via `gh pr list`:
- #18 MERGED 2026-05-25 23:20 UTC (`185-world-proof-type-map-wontfix`)
- #19 MERGED 2026-05-25 23:20 UTC (`184-proof-pool-isolation-tests`)
- #32 MERGED 2026-05-25 23:48 UTC (`feature/perth-mint-expansion`)
- #38 MERGED 2026-05-25 23:46 UTC (`feat/dry-refresh-backoff`)

Current repo state: 63 total PRs, **0 open**. Item was stale-imported; root cause tracked in INC-009.

---

### ~~#24. Proof Libertad Search Quality [DONE]~~

**Problem:** `sales-aggregator.py` deep-pagination passed the raw `term` (e.g. `1986 Mexico 1oz Silver Libertad Proof`) to `do_search_and_collect()`, pulling in graded/slabbed eBay listings that diluted the raw-proof median. `terapeak-export.py` already mitigated this via `PROOF_NEGATIVE_KEYWORDS` (` -NGC -PCGS -graded -slab -certified`) appended to the `search_query` field of each candidate (lines 351-378). The deep-pagination path was missing this hop.

**Fix (May 31, 2026):** Added `PROOF_NEGATIVE_KEYWORDS`, `_GRADE_SUFFIX_RE`, `_PROOF_COIN_RE`, and `build_search_query()` to `scripts/sales-aggregator.py` (mirrors the `terapeak-export.py` constants). The deep-pagination loop now calls `do_search_and_collect(page, build_search_query(term), ...)` so raw-proof terms get the same exclusions in both the bulk export and the deep re-fetch. Already-graded terms (`MS65`, `PR70`, etc.) and `Proof Set` are intentionally excluded from augmentation.

**Files:** `scripts/sales-aggregator.py` lines ~170-195 (helpers), ~1112 (call site).

---

### ~~#198. Smart Render Wait (Replace `time.sleep(3)`) [DONE]~~

**Problem:** Both scrapers used blanket `time.sleep(3)` after page navigations and post-search waits (7 sites across the two files). Total scrape walks burned ~21s of fixed sleep per candidate even when the SPA rendered in <500ms.

**Fix (May 31, 2026):** Added two helpers to `scripts/terapeak-export.py` -- `wait_for_results_render()` (selector: `tr.research-table-header, [data-testid="no-results"], div.research-no-results, [class*="no-results"]`) and `wait_for_research_page()` (selector: `input[placeholder*="keyword"], input[placeholder*="MPN"], #researchKeywords`). Both wait up to 3000ms for the relevant DOM element with `state="attached"`, falling back to `time.sleep(3)` on timeout. Net effect: fast-path on healthy responses, identical worst-case on bot-throttled runs. `sales-aggregator.py` imports both helpers via `_mod.` Replaced 7 call sites: 3 in `terapeak-export.py` (post-login verify, post-search render, session verify), 4 in `sales-aggregator.py` (session check, page-1 results, pagination, launch verify).

**Files:** `scripts/terapeak-export.py` lines ~210-265 (helpers), 663, 912, 1414 (call sites); `scripts/sales-aggregator.py` lines 99-100 (imports), 416, 651, 788, 1088 (call sites).

---

## Infrastructure -- Additional Open Items

### 100. Shared Rate Limiting With Azure Cache for Redis [P2]

**Problem:** `express-rate-limit` uses in-memory store -- per-process, lost on restart. Multi-instance App Service would multiply the allowed rate.

**Fix:** Swap to `rate-limit-redis` backed by Azure Cache for Redis (Basic C0, ~$15/mo). Also useful for shared TTLCache (eBay, PCGS) if scaling beyond one instance.

---

### ~~101. Run Playwright Scraping in Azure Container Instances [P2] -- CLOSED: SUPERSEDED 2026-11-03~~

**Resolution (2026-11-03):** Scraping runs from the H operator (`scripts/terapeak-operator.sh`, WSL2) and the W operator (`scripts/terapeak-operator-codespace.sh`); the repo has no ACI artifacts. `docs/memory/anti-bot-operations.md` requires an interactive re-login and live probe (H) or a refreshed cookie file (W) before restarting after a hard challenge, which needs a person at the display, so an unattended container flow would not meet it. Open a new item if hosted scraping is wanted again.

**Problem:** Three scrapers (`terapeak-export.py`, `terapeak-page2.py`, `vnc-login.py`) need headful Chromium + manual CAPTCHA.

**Fix:** Dockerfile with Chromium + Xvfb + websockify + noVNC + Python + Playwright. ACI starts on-demand, browser-accessible for CAPTCHA, auto-stop. ~$0.04/hr running.

---

### ~~102. Schedule Scraping With Azure Logic Apps [P3] -- CLOSED: SUPERSEDED 2026-11-03~~

**Resolution (2026-11-03):** Closed together with #101, whose ACI lifecycle this item scheduled. See the #101 resolution.

**Problem:** ACI lifecycle (#101) still needs a scheduler.

**Fix:** Logic App or Azure Functions Timer trigger starts ACI at configured intervals. Manual CAPTCHA still required when cookies expire.

**Depends on:** #101

---

### ~~103. Alternative -- Azure VM (B1s) for Scraping [P3] -- CLOSED: SUPERSEDED 2026-11-03~~

**Resolution (2026-11-03):** Closed together with #101 and #102. The H and W operators are the supported scraping paths; see the #101 resolution.

**Problem:** Alternative to #101/#102 for high-frequency scraping.

**Fix:** $7/mo always-on Linux VM with VNC; cron jobs for scheduled scraping. Simpler than ACI lifecycle.

---

### 104. Azure CDN / Front Door for Static Assets [P3]

**Problem:** `public/` served via Express static middleware on every request.

**Fix:** Azure CDN or Front Door for edge caching of static assets; reduces App Service load.

**Why low priority:** Current traffic doesn't warrant it.

---

### ~~182. Sales Aggregator -- Target Azure Directly Instead of Local Server [DONE]~~

`scripts/terapeak-export.py` defines `APP_URL = os.environ.get("APP_URL", "http://localhost:3000")` and `sales-aggregator.py` imports the same via `_mod.APP_URL`. Setting `APP_URL=https://<app-service>` directs all admin API traffic at production Cosmos + Azure Files. Verified May 31, 2026.

---

### 216. Self-Service Admin Management UI [P2]

**Problem:** PR #60 (feat/admin-role) ships with env-var bootstrap + `scripts/grant-admin.js` CLI. CLI is fine for emergency recovery, inconvenient for day-to-day onboarding/offboarding.

**Fix:**
- Backend: `GET /api/admin/users`, `POST /api/admin/users/:username/grant-admin`, `.../revoke-admin`, `.../reset-password` (one-time temp password). Routes reuse CLI primitives.
- Self-revoke guard: cannot revoke own admin if last admin.
- Frontend: "Admin Users" section in Admin tab with list table + actions.
- Audit log entries (already covered by PR #60 audit infra).

**Out of scope:** invite-by-email, MFA enrolment UI.

**Depends on:** #201 (admin role system)

**Files:** new `src/routes/adminUsersRoute.js`, `authService.js`, `public/index.html`, tests.

---

### ~~218. verifyTokenStrict TTL Cache [DONE]~~

**Resolution:** Added module-level `_strictCache` (Map keyed by username) with default 5s TTL, env-tunable via `STRICT_TOKEN_CACHE_TTL_MS` (set 0 to disable). Fast-path lookup in `verifyTokenStrict` skips the Cosmos/file-store `getUser` round-trip when the cached `(userId, tokenVersion, isAdmin)` matches the JWT. Cache is invalidated on every `_saveUser` (covers grantAdmin/revokeAdmin/changePassword/resetPassword) and on `deleteUser`. Tested in `__tests__/authServiceStrictCache.test.js` (9 tests covering population, all invalidation hooks, userId-mismatch rejection, TTL=0 disable, and TTL expiry re-population).

**Source:** PR #60 deferred S3#5

---

### 219. Audit Debounce / Sample on Chatty Endpoints [P3]

**Problem:** Per-request audit writes could become noisy in prod.

**Fix:** Once we have volume data, sample `admin-key-use` and `admin-denied` (e.g. 1-in-N). NEVER sample `bootstrap-admin`, `grantAdmin`, `revokeAdmin`, `token-invalid`.

**Source:** PR #60 deferred S3#6

---

### 220. listAdmins Cosmos Query [P3]

**Problem:** Today reads file mirror only. If Cosmos is enabled and the file mirror is rebuilt from scratch, listAdmins would miss admins until each is re-saved.

**Fix:** Switch to `SELECT * FROM c WHERE c.isAdmin = true` when `cosmos.isEnabled()`, fall back to file otherwise. Mirror-always (PR #60 S2#1) softens the risk.

**Source:** PR #60 deferred S3#7

---

### 221. Case-Insensitive Bearer Scheme [P4]

**Problem:** RFC 6750 says auth scheme is case-insensitive; we currently match `/^Bearer /`.

**Fix:** Switch to `/^Bearer /i`.

**Source:** PR #60 deferred S4#9

---

### 222. HMAC-Then-timingSafeEqual for ADMIN_API_KEY [P3]

**Problem:** `_timingSafeKeyMatch` bails on length mismatch -- still constant-time within equal-length compare but leaks length.

**Fix:** HMAC-SHA256 over both inputs before compare; cheap defense-in-depth.

**Source:** PR #60 deferred S4#10

---

### 223. Per-Username Login Throttle [P2]

**Problem:** express-rate-limit on `/login` is per-IP only; doesn't defeat low-and-slow password spray across rotating IPs.

**Fix:** Small in-memory LRU per-username bucket + Cosmos write on lockout. Tie into audit log.

**Source:** PR #60 deferred S4#13

---

### 224. Admin Chip Styles to CSS Class [P4]

**Problem:** Frontend Admin chip uses inline styles.

**Fix:** Move to `.admin-chip` class in shared stylesheet.

**Source:** PR #60 deferred S4#15

---

### #265W. Rotate `ADMIN_API_KEY` + remove hardcoded fallback from `scripts/bar-pricing-health.js` [P1 -- SECURITY] -- DEFERRED 2026-08-11

**Status update (2026-11-03):** Correction: the two statements below that the live script was already sanitized were wrong. Main still carried the hardcoded fallback at `scripts/bar-pricing-health.js` line 14 (introduced in `d6e0f172`) until this change. It is now removed: the script reads `ADMIN_API_KEY` from the environment and exits with code 3 when it is unset, and `__tests__/noHardcodedKeyFallback.test.js` fails on any key/token/secret/password fallback with a literal of 12 or more characters in `scripts/`, `src/`, `public/js/`, `server.js`, and `greysheet.js`. Evidence that the retired literal is no longer the production key: the `ADMIN_API_KEY` configured for the H operator differs from it (compared by length and equality only; no value printed) and the production app has accepted the operator's uploads with that key. Still OPEN: confirm the retired literal is rejected by production, confirm the W machine's key and the current Key Vault version, and rotate if the current key was exposed after 2026-08-20. The item stays DEFERRED until those checks are done.

**Deferral (2026-08-11):** External Key Vault rotation, App Service restart, both-machine secret refresh, and old-key rejection verification are deferred by user decision. The live code remains sanitized and fail-fast; no credential values were accessed or changed. Resume before treating the exposed historical credential as remediated.

**Status update (2026-07-29):** The hardcoded literal fallback is no longer present in the live `scripts/bar-pricing-health.js`; the script reads `process.env.ADMIN_API_KEY` and fails when no usable key is supplied. The credential remains recoverable from git history, and the current key was also exposed in local terminal output during an H-machine diagnostic on 2026-07-28. Key Vault rotation, App Service restart, both-machine secret refresh, and old-key rejection verification remain OPEN and urgent. Do not place either old or new values in chat, commands, docs, or commits.

**Problem:** The production admin API key value is exposed in git history via
a hardcoded fallback in `scripts/bar-pricing-health.js` line 14
(`const API_KEY = process.env.ADMIN_API_KEY || '<literal>';`, present since
commit `d6e0f17`). Anyone with read access to the repo or its fork history can
run `git log -p d6e0f17 -- scripts/bar-pricing-health.js` and recover the
value.

The key has been in Azure Key Vault (`coinpricefinder-kv`, secret
`ADMIN-API-KEY`, App Service Key Vault reference active) since 2026-04-16, so
the production lookup path was always safe -- but the script's fallback turned
local-tooling convenience into a permanent leak.

**Historical state (2026-06-17, after `docs/memory-corpus-migration` PR):**
- Live tree: value sanitized from `docs/memory/terapeak-runbook.md` and
  `docs/memory/terapeak-export-automation.md` (replaced with references to
  `.env` / `scripts/load-secrets.sh`).
- Live tree: value STILL present at `scripts/bar-pricing-health.js:14`.
- Git history: value present in all of the above + the original
  `/memories/repo/` snapshots (machine-local, gitignored, untouched).
- Backup: machine-local `/memories/repo/terapeak-*.md` on the W machine still
  contains the value, by design (backups are not edited).

**Fix (do all of the following in one PR, coordinated between W and H):**

1. **Generate new key** (32+ chars, URL-safe):
   ```bash
   openssl rand -base64 32 | tr '+/' '-_' | tr -d '='
   ```

2. **Update Azure Key Vault** -- creates a new secret version; the old version
   remains until explicitly disabled:
   ```bash
   az keyvault secret set \
     --vault-name coinpricefinder-kv \
     --name ADMIN-API-KEY \
     --value "<new value>"
   ```

3. **Restart App Service** to pick up the new value (Key Vault reference cache
   can otherwise lag up to 24 h):
   ```bash
   az webapp restart \
     --name coinpricefinder-h3a3b5g0dmdydna4 \
     --resource-group CoinPriceFinder_group-82d5
   ```

4. **Re-sync local `.env` on BOTH machines** (W and H) so local tooling keeps
   working:
   ```bash
   bash scripts/load-secrets.sh    # pulls fresh values from Key Vault
   ```

5. **Remove the hardcoded fallback** in `scripts/bar-pricing-health.js`. Make
   the script fail fast if `ADMIN_API_KEY` is not set, e.g.:
   ```js
   const API_KEY = process.env.ADMIN_API_KEY;
   if (!API_KEY) {
     console.error('ADMIN_API_KEY env var is required. Run: bash scripts/load-secrets.sh');
     process.exit(1);
   }
   ```

6. **Verify** the rotation took effect:
   ```bash
   # The old (leaked) value should now be rejected -- supply it via env to
   # avoid pasting it on the command line:
   #   export OLD_KEY=<paste old value here>
   curl -sS -o /dev/null -w "%{http_code}\n" \
     -X POST https://<app>.azurewebsites.net/api/terapeak/quota/reset \
     -H "x-api-key: $OLD_KEY"              # expect 401/403

   # New value (from refreshed .env) should succeed
   curl -sS -o /dev/null -w "%{http_code}\n" \
     -X POST https://<app>.azurewebsites.net/api/terapeak/quota/reset \
     -H "x-api-key: $ADMIN_API_KEY"        # expect 200
   ```

7. **(Optional) Disable old Key Vault secret version** once both machines have
   the new value and verified:
   ```bash
   # List versions, then disable the prior one
   az keyvault secret list-versions \
     --vault-name coinpricefinder-kv --name ADMIN-API-KEY \
     --query "[?attributes.created < '2026-06-17']" -o table
   az keyvault secret set-attributes \
     --vault-name coinpricefinder-kv --name ADMIN-API-KEY \
     --version <old-version-id> --enabled false
   ```

**Out of scope (do NOT do):** Rewriting git history with `git filter-repo` to
purge the old value. Once rotated, the old value is worthless, and a force-push
on `main` is destructive and breaks every clone. The leak is closed by rotation,
not by erasure.

**Coordination:** Both machines must run step 4 within the same window, or
local tooling on the lagging machine will return 401s. Announce in the shared
notes before starting; verify both machines done before step 7.

**Files:**
- `scripts/bar-pricing-health.js`
- Azure: Key Vault `coinpricefinder-kv` secret `ADMIN-API-KEY`
- Azure: App Service `coinpricefinder-h3a3b5g0dmdydna4`
- Local on W and H: `.env` (gitignored)

**Source:** Discovered during the 2026-06-17 `docs/memory-corpus-migration` PR
audit. See `docs/memory/README.md` "Known remaining exposure" for context.

---

### #266W. `scoreMatch` weight tolerance: port 5% relative check from filter to scorer [P2 -- BUG] -- DONE 2026-06-17

**Status:** Fixed in `src/services/ebayService.js`. Scorer now mirrors the filter's 5% relative tolerance.  Regression test added at [__tests__/scoreMatchWeight.test.js](__tests__/scoreMatchWeight.test.js).

**Problem:** PR #33 (`fix/weight-mismatch-30g-tolerance`) replaced the comp-FILTER weight check from `Math.abs(detW - expected.weight) < 0.01` to a 5% relative tolerance so 2016+ Chinese Silver Pandas (30g actual = 0.9646 oz vs 1.0 oz nominal = 3.5% off) pass.  The comp-SCORER at `scoreMatch` was never updated and still used the 0.01 oz absolute check.  Correct comps (Pandas, and any other bullion where actual metric weight diverges slightly from troy-ounce nominal) were tagged `weight-mismatch` (-35) instead of `weight-match` (+25) -- a 60-point swing that could demote good comps out of the top-K window or downweight their influence on FMV.

**Discovered:** During 2026-06-17 W-branch hygiene review.  The branch `fix/weight-mismatch-30g-tolerance` (archive tag `archive/2026-06-17/fix/weight-mismatch-30g-tolerance`) showed the filter fix landed in main, but cross-check of the scorer in the same file revealed the parallel bug at `scoreMatch`.

**Fix:**
```js
// src/services/ebayService.js (in scoreMatch, around line 687)
const wtRatio = Math.abs(detectedWeight - expected.weight) / Math.max(detectedWeight, expected.weight);
if (wtRatio < 0.05) {
  score += 25; notes.push('weight-match');
} else {
  score -= 35; notes.push('weight-mismatch');
}
```

**Files:**
- `src/services/ebayService.js` (scorer block, ~lines 685-700)
- `__tests__/scoreMatchWeight.test.js` (new, 5 regression cases)

**Related:** PR #33 (filter fix), `#261W` (fractional Gold Maple Leaf has a separate root cause: missing 1/20 oz entry in `data/greysheetTypeMap.js`; not addressed by this fix).

---

### #267W. Bump `multer` to clear high-severity DoS CVEs [P1 -- SECURITY] -- DONE 2026-06-17

**Status:** Fixed via lockfile-only `npm audit fix`. `multer` resolved from `2.1.1` to `2.2.0` (within existing `^2.0.2` range in `package.json`). CI audit gate (`npm audit --audit-level=high --omit=dev`) now passes.

**Problem:** CI test job was failing on every PR (including #143) due to two HIGH-severity DoS advisories against `multer`:
- `GHSA-72gw-mp4g-v24j` -- DoS via deeply nested field names
- `GHSA-3p4h-7m6x-2hcm` -- DoS via incomplete cleanup of aborted uploads

Affected routes (production code paths using `multer`): [src/routes/bulkEvaluateRoute.js](src/routes/bulkEvaluateRoute.js#L8), [src/routes/excelImportRoute.js](src/routes/excelImportRoute.js#L4), [src/routes/terapeakRoute.js](src/routes/terapeakRoute.js#L5).

**Fix:** `npm audit fix` (no `--force`, no breaking changes). Only `package-lock.json` changed -- no API surface change in `multer` 2.1.1 -> 2.2.0.

**Verification:**
- `npm audit --audit-level=high --omit=dev` -> exit 0 (was failing before)
- `__tests__/bulkEvaluateRoute.test.js`, `__tests__/bulkEvaluate.test.js`, `__tests__/excelImport.test.js`, `__tests__/terapeakRoute.test.js` -- 123/123 pass
- Full suite: 3562/3563 (only `terapeakDataIntegrity.test.js` fails in-suite -- known flake #273H, 105/105 pass in isolation, unrelated to this change)

**Out of scope (remaining moderate prod findings):**
- `qs` 6.15.1 (GHSA-q8mj-m7cp-5q26) pinned by `typed-rest-client`; npm cannot bump it without upstream release. Not blocking CI (moderate).
- `uuid` <11.1.1 (GHSA-w5hq-g745-h8pq) requires breaking `exceljs` to 3.4.0 (`--force`). Not blocking CI (moderate). Defer to dedicated upgrade.

**Files:** `package-lock.json` (lockfile-only).

---

### 234. parseDescription Misclassifies "Proof-Like" as Proof [P1] -- DONE 2026-06-02

**Status:** Fixed in `src/services/pcgsService.js` -- the standalone-proof branch now uses `/\bproof\b(?![\s-]*like)/i`. 5 regression cases in `__tests__/pcgsService.test.js` cover `Proof-Like`, `Proof Like`, `DMPL`, `MS64 PL`, and a plain-`Proof` sanity check.

**Source:** numismatic-audit run 2026-06-01 (commit `d85e9bf`).

**Problem:** `parseDescription` in [src/services/pcgsService.js](src/services/pcgsService.js#L365) uses `/\bproof\b/i.test(t)` without the negative-lookahead that `PROOF_RE` in `ebayService.js` and `_detectFinish` in `greysheetTypeMap.js` correctly have. Input `"1881-S Morgan Proof-Like"` returns `{ grade: 'Proof', finish: 'Proof' }` — Proof-Like Morgans get routed to the proof pricing pool instead of the graded MS pool.

**Repro:**
```
node -e "console.log(require('./src/services/pcgsService').parseDescription('1881-S Morgan Proof-Like'))"
// => { grade: 'Proof', finish: 'Proof', series: 'Morgan' }
```

**Fix:** Change line 365 from `/\bproof\b/i.test(t)` to `/\bproof\b(?![\s-]*like)/i.test(t)`.

**Tests:** Add parseDescription cases for `"Proof-Like"`, `"Proof Like"`, `"DMPL"`, `"MS64 PL"` — none should yield `grade === 'Proof'`.

**Impact:** Wrong FMV for any Morgan/Peace dollar with "Proof-Like" in the description when grade is not explicitly stated. PL Morgan premiums differ substantially from true proof Morgan premiums.

---

### 235. parseDescription "BU Proof" Precedence Bug [P2] -- DONE 2026-06-02

**Status:** Fixed in `src/services/pcgsService.js` (option (b) from the spec) -- the standalone-proof branch now also fires when `_gradeSource === 'bu-term'` and clears the BU-derived `grade`/`gradeNum`. Set titles (`Choice BU Proof Set`) are unaffected because the `setMatch` branch above consumes them first. 5 regression cases in `__tests__/pcgsService.test.js`.

**Source:** numismatic-audit run 2026-06-01 (commit `d85e9bf`).

**Problem:** Per SKILL trap table, `"BU Proof Silver Eagle"` should classify as **proof** ("Proof is definitive; BU is informal"). Currently the BU regex at [src/services/pcgsService.js](src/services/pcgsService.js#L277-L289) runs before the proof block, sets `grade='MS60'`, then the `!result.grade` guard at line 365 prevents the proof branch from running.

**Repro:**
```
node -e "console.log(require('./src/services/pcgsService').parseDescription('BU Proof Silver Eagle'))"
// => { grade: 'MS60', series: 'Silver Eagle' }   (expected: grade: 'Proof')
```

**Fix:** Either (a) detect `\bproof\b(?![\s-]*like)` BEFORE the BU regex and skip BU assignment when present, or (b) after BU assignment, if proof is also present in text and no formal numeric grade was matched, override with `grade='Proof'`.

**Impact:** Lower than #234 because the eBay-comp-side `classifyGradeType` is unaffected (already correct), but `parseDescription` drives PCGS price lookups and `pcgs.grade` → `userGrade` plumbing, so PCGS prices and pool-selection signals can be wrong for these titles.

**Tests:** Add cases `"BU Proof Silver Eagle"`, `"Gem BU Proof"`, `"Choice BU Proof Set"` (last should remain `setType='clad'` not graded).

---

### ~~236. Pool Fallback Leaks Proof Comps Into Graded FMV [P2 -- DONE 2026-06-24 via #272W / PR #197]~~

**Disposition:** Complete and superseded by the stricter #272W pool-isolation fix (`5c8519c7`). `valuationService` now always selects the strict graded pool for graded intent and excludes raw, proof, and reverse-proof comps rather than falling back to `usCompsAll`. Regression coverage in `computeValuation.test.js` includes thin and empty graded pools plus explicit proof/reverse-proof non-leakage. The original proposal below is preserved for history.

**Source:** numismatic-audit run 2026-06-01 (commit `d85e9bf`).

**Problem:** SKILL audit checklist requires "Pool fallback never mixes proof comps into graded pool or vice versa." [src/services/valuationService.js](src/services/valuationService.js#L68-L70) currently uses `usGraded.length >= 3 ? usGraded : usCompsAll` — `usCompsAll` includes proof comps. The #176 sold-comp swap only redirects to raw when `rawSold.length >= 10 AND gradedSold.length < 5`, so the middle band (e.g. graded=2, raw=5, proof=4) ends up with a mixed graded+proof+raw pool.

**Fix:** Replace `usCompsAll` fallback on lines 69-70 with `[...usGraded, ...usRaw]` (exclude proof). Same for `glComps`.

**Tests:** Add a `computeValuation` case with `userGrade='MS65'`, `usGraded.length=2`, `usProof.length=4`, `usRaw.length=5` — assert chosen `usComps` does not include any proof-typed comps.

**Impact:** Upward bias on graded MS FMV whenever graded pool is thin and proof comps exist in the dataset. Proof typically commands a premium over graded MS.

---

## Testing Strategy Improvements (2026-06-01 assessment)

> Multi-batch plan from Testing Strategy & Quality Enforcement assessment. Each batch is a separate PR/commit chain. Items reference each other; complete in order.

### 237. Testing Batch 1 — Quick Wins + CI Hygiene [P1] — DONE (PR #77, commit `704aefe`)

**Status (2026-06-01):** Merged. Shipped in [PR #77](https://github.com/Eloso-chi/coin-price-finder-agent/pull/77).
- ✅ 1. Coverage reporting in CI (report-only, text/text-summary/json-summary, totals piped to `$GITHUB_STEP_SUMMARY`).
- ✅ 2. `terapeakDataIntegrity` re-enabled. **Caveat:** the May 12 exclusion was NOT stale — it was masking a seed-dependent flake. Fix: `COIN_TEST_SEED=ci-batch1-stable` pinned in the workflow `env:` block. Multi-seed hardening tracked in #239.
- ✅ 3. Post-deploy smoke step: 3-attempt `/api/health` (15s cold-start backoff) + `/api/price` golden-coin FMV sanity band `[$5, $500]`. Fails deploy on either probe.
- ✅ 4. CodeQL — repo flipped to **public** and **CodeQL Default setup** enabled via GitHub UI. The custom workflow at `.github/workflows/codeql.yml` (originally shipped in PR #77) was deleted because Default setup and Advanced setup are mutually exclusive — keeping the workflow caused SARIF uploads to fail with *"CodeQL analyses from advanced configurations cannot be processed when the default setup is enabled."* Default setup auto-maintains action versions / query packs / language detection, which is the right tradeoff for a single-language JS repo.
- ✅ 5. `.github/dependabot.yml` verified present and correct (weekly npm + GH actions, `xlsx` ignored, `dependencies`/`ci` labels). **Secret Protection** (secret scanning + push protection) enabled via GitHub UI.
- ✅ 6. Env-test audit — `__tests__/ebayFetchSoldComps.test.js` and `__tests__/pcgsService.test.js` already use module-level `jest.mock('axios')`; added defensive comments documenting the invariant.
- ✅ 7. Agent sync — `test-monitor` / `test-coverage` Quick Reference tables corrected: `40 suites / 2,043 tests` → `81 suites / 3,065 tests`; documented coverage-in-CI and terapeakDataIntegrity-in-CI.

**All manual follow-ups complete** (repo made public, Code Scanning + Secret Protection enabled, License updated to All Rights Reserved in PR #79).

---

**Original scope (preserved for history):**

**Source:** Testing Strategy assessment 2026-06-01.

**Scope (6 items, all XS-S effort):**
1. Add `--coverage` (text-summary, no threshold yet) to the `Run tests` step in [.github/workflows/main_coinpricefinder-h3a3b5g0dmdydna4.yml](.github/workflows/main_coinpricefinder-h3a3b5g0dmdydna4.yml). Report-only.
2. **Re-enable `terapeakDataIntegrity`** in CI. Drop `|terapeakDataIntegrity` from `testPathIgnorePatterns`. Investigation 2026-06-01 confirmed the test passes 105/105 in ~31s after stabilization commit `e012f23` (May 26); the May 12 exclusion in PR #1 is stale dead config. Adds ~30s to CI test job — accepted.
3. Add **post-deploy smoke step** to the `deploy` job: `curl /api/health` + `curl /api/price?q=1921+Morgan+Silver+Dollar` and assert FMV is in a sane range (>5 < 500). Fails deploy if smoke fails.
4. Add **CodeQL workflow** at `.github/workflows/codeql.yml` using GitHub's default JS template. Weekly schedule + PR triggers.
5. Verify **Dependabot config** exists (commit `08b7578` claims it was added — confirm `.github/dependabot.yml` is present; if not, add weekly npm + GH actions update schedule). Enable **GitHub secret-scanning push protection** as a repo setting (manual step — not in code).
6. **Audit env-reading tests** [__tests__/ebayFetchSoldComps.test.js](__tests__/ebayFetchSoldComps.test.js) and [__tests__/pcgsService.test.js](__tests__/pcgsService.test.js): ensure no real-network call is possible if `EBAY_*`/`PCGS_*` env vars are set. Force `jest.mock('axios')` or equivalent.
7. **Agent sync** — update [.github/agents/test-monitor.agent.md](.github/agents/test-monitor.agent.md) and [.github/agents/test-coverage.agent.md](.github/agents/test-coverage.agent.md) Quick Reference tables: correct stale test count (40 suites / 2,043 tests → current count from `npm test`), note that `terapeakDataIntegrity` is now in CI, note coverage is reported.

**Tests:** Each step is its own observable. Verify the new test job summary shows coverage, terapeakDataIntegrity appears in results, deploy step logs the smoke result, CodeQL alerts surface, Dependabot opens PRs.

**Notes for executor:**
- `terapeakDataIntegrity` adds 30s to CI. If split into a separate `slow` job later (Batch 4), revisit.
- Coverage gate is REPORT-ONLY in batch 1. Hard floor decision deferred to Batch 2 once baseline is known.
- `xlsx` audit exception lives in workflow YAML; do not touch in this batch.
- **Agent sync (#7) is mandatory** — without it, test-monitor will keep reporting stale fact counts and may flag the newly-enabled terapeakDataIntegrity as broken.

---

### 238. Testing Batch 2 — High-Impact Structural [P2] — DONE (PR #81)

**Shipped:**
1. ajv JSON Schema at [src/schemas/priceResponse.schema.js](src/schemas/priceResponse.schema.js) (Draft-07, no `$schema` key) — covers query/identification/pcgs/ebay/valuation/decisions branches with nullable numerics.
2. [src/utils/responseValidator.js](src/utils/responseValidator.js) `validateSchema()` refactored to compile-once ajv singleton; error messages translated back to legacy substring contract; the other three validators (`validateNumericSanity`, `validateSeriesIntegrity`, `validateFMVReasonability`) + `validateResponse()` unchanged. All 418 existing validator tests still pass.
3. Three jsdom frontend test suites added under `__tests__/frontend/` (15 tests). Achieved by adding a `__testing` seam + CommonJS shim to [public/js/my-coins.js](public/js/my-coins.js) — no behavioral change.
4. Soft coverage floor wired via `jest.coverageThreshold` in [package.json](package.json) at statements:68, branches:61, functions:68, lines:70 (5 pts below 2026-06 baseline of 73/66/73/75).
5. Agent sync — updated [.github/agents/test-coverage.agent.md](.github/agents/test-coverage.agent.md) + [.github/agents/test-monitor.agent.md](.github/agents/test-monitor.agent.md) Quick Reference rows (test count → 84/3080, frontend pragma note, schema location, coverage floor values).

**Post-batch state:** 84 suites / 3,080 tests passing. New devDeps: `ajv`, `jest-environment-jsdom`.

---

### 239. Testing Batch 3 — Maturity Layers [P3] — DONE (workstreams 1, 2, 4; workstream 3 split out as #241)

**Shipped (PR #82):**
1. **Multi-seed holdout** — [__tests__/holdoutValidation.test.js](__tests__/holdoutValidation.test.js) now runs across 5 fixed seeds (42, 7, 1337, 2025, 99) with a cross-seed majority gate (>= 3 of 5 seeds must clear the 70% per-seed pass rate). Single-seed legacy mode preserved via `HOLDOUT_SEED` env var. Suite grew from 11 to 56 tests; runtime still ~2s. All 5 seeds currently passing.
2. **Stryker mutation testing** — added `@stryker-mutator/core` + `@stryker-mutator/jest-runner` as devDeps; `stryker.conf.json` scoped to the 3 spec'd files; `npm run test:mutation` script wired; `reports/mutation/`, `.stryker-tmp/`, `stryker.log` gitignored. Baseline captured for `greysheetTypeMap.js`: **75.47%** mutation score (243 killed / 79 survived, 41 min runtime). Surviving mutants documented in README (regex `.*`→`.` on barber/washington quarter rows, string-literal mutations on `metal` fields). Baselines for `pcgsService.js` (~1.5hr) and `ebayService.js` (~4hr) deferred — config is ready, run `npx stryker run --mutate <file>` when capacity allows.
4. **Agent doc sync** — [.github/agents/test-monitor.agent.md](.github/agents/test-monitor.agent.md) + [.github/agents/test-coverage.agent.md](.github/agents/test-coverage.agent.md) updated with Stryker entries.

**Workstream 3 (agent evals)** — split out as #241 below. Realistic implementation requires LLM-API glue (GitHub Models or equivalent) that wasn't in the original spec; broke it out so this batch could ship.

**Post-batch state:** 84 suites / **3,125 tests passing** (was 3,080; +45 from multi-seed holdout). New devDeps: `@stryker-mutator/core`, `@stryker-mutator/jest-runner`.

---

### 242. Stryker mutation baselines for pcgsService.js + ebayService.js [P3]

**Source:** Deferred from #239 workstream 2 (2026-06-02). Config in `stryker.conf.json` already lists both files in `mutate`; only the actual baseline runs are outstanding.

**Scope:**
1. `npx stryker run --mutate services/pcgsService.js` — estimated ~1.5 hr. Record score + (killed/survived) counts in README mutation baseline table.
2. `npx stryker run --mutate services/ebayService.js` — estimated ~4 hr. Same record-keeping.
3. For each: scan the HTML report under `reports/mutation/` for surviving-mutant clusters, document top 2-3 categories in README (same format as `greysheetTypeMap.js` entry).
4. If surviving-mutant patterns suggest a clear test gap (not just equivalent mutants), file a follow-up issue or fix inline.

**Notes for executor:**
- Re-run greysheetTypeMap.js first as a sanity check that the new `enableFindRelatedTests: false` setting hasn't broken the runner; replace the 75.47% number in README if it drifts (likely lower).
- Run during off-hours / in a separate terminal; full ebayService run will hold a Codespace for ~4 hours.
- Optional: split into two PRs (one per file) to avoid one long-running session blocking the other.

**Tests:** Successful Stryker run with HTML report committed-as-not (gitignored) but score numbers + survivor categories updated in README.

---

### 241. Agent prompt regression evals via GitHub Models [P3]

**Source:** Split out from #239 workstream 3 (2026-06-02). Original spec required CI-invoked agent evals; this was infeasible because `.github/agents/*.agent.md` files are VS Code Copilot Chat artifacts with no programmatic invocation path from GitHub Actions. This issue captures the realistic design.

**Scope:**
1. **`scripts/run-agent-eval.js`** — loads `__tests__/agentEvals/<name>.fixture.json` (`{ agent, input, expect: { keyClaims: [...] } }`), reads `.github/agents/<agent>.agent.md`, strips YAML frontmatter, uses body as system prompt. POSTs to GitHub Models inference endpoint (`models.inference.ai.azure.com`) with workflow's `GITHUB_TOKEN`. Asserts every `keyClaim` substring (case-insensitive) appears in response. Exit code 0 = pass, 1 = fail with diff.
2. **`scripts/run-all-evals.js`** — orchestrates all fixtures, writes `eval-results.md`.
3. **Fixtures** in `__tests__/agentEvals/` (NOT a Jest dir):
   - `numismatic-audit.fixture.json` — input code snippet + expected key claims (mint mark checks, key date detection, etc.)
   - `code-reviewer.fixture.json` — input diff + expected review categories (security, scope, style)
4. **`.github/workflows/agent-eval.yml`** — weekly cron + manual `workflow_dispatch`. `permissions: { models: read, issues: write, contents: read }`. On any failure: `gh issue create --title "Agent eval regression $(date +%F)" --body-file eval-results.md --label agent-eval`.
5. **Agent docs** — update test-monitor / test-coverage with eval workflow location + how to add fixtures.

**Caveats:**
- GitHub Models inference uses gpt-4o (or similar), NOT the model VS Code Copilot Chat is currently routing through (Claude). Tests "is this agent prompt still sound for a competent LLM" — not "does Copilot Chat still behave identically."
- For catching `.agent.md` file regressions (someone deletes "always check mint mark" → eval fails), this is sufficient and useful.
- Free tier: ~50 req/day gpt-4o, plenty for weekly evals on 2-5 fixtures. No new secrets needed.

**Tests:** Workflow runs end-to-end via `workflow_dispatch`; intentional regression (mutate fixture's expected claim) produces an issue.

**Notes for executor:**
- Estimated effort: 2-3 hours implementation + ~10 min verifying workflow.
- If GitHub Models GA terms change, fall back to direct OpenAI / Anthropic API with a secret.

---

### 240. Testing Batch 4 — Long-Term Pyramid Maturity [P4]

**Source:** Testing Strategy assessment 2026-06-01. Depends on #237-239.

**Scope:**
1. **Evaluate `zod` migration** — only if Batch 2's ajv schema becomes painful. Single decision point: pick lib for input validation too. Likely SKIP unless TypeScript migration is in play.
2. **Playwright E2E** for 2-3 critical user journeys:
   - Search → see price card
   - Bulk evaluator submit → SSE results stream
   - Admin login → admin chip visible
   Run only on `main` push, not on every PR (too slow).
3. **Two-stage CI** with Jest `projects: [unit, integration, slow]`:
   - `unit` — runs on every push, must pass < 30s
   - `integration` — supertest + pricingPipeline + crossRouteConsistency, < 60s
   - `slow` — terapeakDataIntegrity + holdoutValidation + bulkLotEstimatorHealth, runs in parallel job
4. **Fault injection** on Azure dependencies — use existing axios-mock-adapter to systematically test Cosmos/Blob/SMTP timeout paths.
5. **Agent sync (final)** — update ALL test-related agents to reflect final test pyramid: `unit` / `integration` / `slow` jest projects, Playwright location (e.g., `e2e/*.spec.js`), how to run each project independently. Add a new entry to each agent's Quick Reference noting that `jest.config.js` (not package.json) is the source of truth.

**Tests:** Playwright tests pass in CI for the 3 journeys. CI total time stays under 5 min despite expansion.

**Notes for executor:**
- Playwright will need browser cache in CI — use `actions/cache@v4`.
- `projects:` config requires migrating from `package.json` jest config to `jest.config.js`. Do this here, not earlier.
- Pull #237's `terapeakDataIntegrity` re-enable into the `slow` project at this stage.

---

### #250. Image Proxy Numista Allowlist Baseline Failures [P2 -- TEST STABILITY] -- DONE 2026-06-18 (verified by audit)

**Resolution (2026-06-18 audit):** Both `allows en.numista.com` and `allows www.numista.com` tests now pass on a clean worktree -- `npx jest __tests__/imageProxyRoute.test.js` returns 28/28 green. The fix landed in a downstream PR that touched `src/routes/imageProxyRoute.js` without explicit cross-reference to this entry. Closing as DONE.

**Original problem:** Baseline test failures remained for Numista allowlist behavior in
`__tests__/imageProxyRoute.test.js`:
- `allows en.numista.com`
- `allows www.numista.com`

These failures reproduce on both `origin/main` and the
`chore/surface-one-word-launcher` PR branch, so they are not introduced by the
Surface launcher work.

**Impact:** Full-suite `npm test` remains red, which blocks clean merge gates
and obscures regressions in unrelated PRs.

**Scope:**
1. Reconcile allowlist logic in `src/routes/imageProxyRoute.js` with the
   expected host rules in `__tests__/imageProxyRoute.test.js`.
2. Keep SSRF protections intact (localhost/private ranges/subdomain bypass).
3. Add/adjust targeted assertions only where behavior and security policy are
   explicitly agreed.
4. Re-run and record focused results for `__tests__/imageProxyRoute.test.js`.

**Definition of done:**
- `__tests__/imageProxyRoute.test.js` passes on a clean worktree.
- No weakening of existing SSRF-blocking assertions.
- Backlog status updated in the same PR that lands the fix.

---

### #251. Local vs Codespaces Scraper Parity and Write-Path Hardening [P1 -- OPERATIONS/DATA-INTEGRITY] -- DONE 2026-06-03

**Status:** Shipped. Exporter now has an explicit `UPLOAD_MODE` selector (default `api`), blob mode no longer silently falls back to the API, and an optional `VERIFY_IMPORT=1` switch surfaces deferred-ingestion warnings. Current launcher defaults are split by entrypoint: direct `surface` / `run-surface-freshness-loop.sh` runs default to `UPLOAD_MODE=blob` when unset, while `scripts/terapeak-operator.sh` defaults to `UPLOAD_MODE=api` and exports it before invoking the loop. Runbooks (Surface + travel) and `scripts/README.md` carry the parity matrix and decision table. A source-level contract test pins the contract.

**Verified Azure write-path truths (recorded for reference):**
1. `POST /api/terapeak/import` runs `importComps` immediately and drives freshness/dormancy progression.
2. Cosmos write-through inside `importComps` is best-effort async and gated on `COSMOS_ENDPOINT` + `COSMOS_KEY`.
3. Blob ingestion is deferred to server startup or an explicit `POST /api/terapeak/reimport`.
4. Pre-#251, blob-first success in the exporter could skip immediate API import.

**Files:**
- MOD `scripts/terapeak-export.py` (UPLOAD_MODE + VERIFY_IMPORT + blob-only branch with no API fallback)
- MOD `scripts/run-surface-freshness-loop.sh` (default `UPLOAD_MODE=blob`, exported; warn on non-api runs)
- MOD `docs/runbooks/local-scraper-wsl2.md` (parity matrix + operator notes)
- MOD `docs/runbooks/scraper-travel-mode.md` (parity matrix + operator notes)
- MOD `scripts/README.md` (UPLOAD_MODE section + decision table)
- NEW `__tests__/terapeakExportUploadMode.test.js` (source-contract assertions, all green)

**Out of scope (kept for follow-up):**
- Making Cosmos write-through blocking/transactional inside `/api/terapeak/import`.
- Scheduling/automation layer (already tracked in #249).
- Runtime verification of import completion beyond response-shape checks.

---

### ~~#252. Bullion Strike-Pool Split Misclassifies Graded Bullion as Off-Pool [P1 -- DATA-QUALITY] -- REVERTED 2026-06-23 (PR #154 reverted; correct path forward tracked in #270W) -- CLOSED: SUPERSEDED BY #270W 2026-11-03~~

**Resolution (2026-11-03):** PR #154 was reverted and the replacement work shipped under #270W: a tiered lookback ladder (Option #1, `src/services/ebayService.js`) and a raw-intent request with no usable comps returning `fmvCore: null` with `dataSource.label: 'metal-only'` (Option #4, PR #186). Any remaining raw-bullion signal work stays in #270W.

**REVERTED 2026-06-23 (pool-isolation violation):** PR #154's "merge graded+raw for >=1oz bullion" approach was reverted because it violates the pool-isolation contract documented in `docs/memory/numismatic-terminology.md`: raw, graded, and proof are THREE DISTINCT POOLS as observed by `classifyGradeType()` and must never be merged in FMV computation. Even for modern bullion (Gold Maple, Gold Eagle, Krugerrand, Britannia, Panda), the slab pool trades differently from raw because every series contains scarce dates, varieties, and first-year / anniversary issues -- the cross-pool dispersion is wide enough to make a blended FMV wrong for both pools. PR #154's `+191 survivors` metric was pool pollution, not a correctness improvement. The original symptom (sparse raw-bullion comps producing thin FMV) is a real problem and is now tracked as **#270W** with pool-preserving solutions (adaptive lookback, better Terapeak seeding for raw, two-pool FMV surfacing, honest "insufficient comps" return). Do NOT re-implement pool merging without first re-reading `docs/memory/numismatic-terminology.md`.

**Original resolution (now reverted) -- PR #154, merge commit `7b72a67`:** Implemented the proposed-fix sketch. `src/services/ebayService.js` (around L1438-L1474): when `expected.weight >= 1.0` and the query is neither proof nor explicit-grade, merges the `graded` and `raw` pools instead of dropping graded comps. Proof + reverse-proof comps stay excluded. Strict split is preserved for (a) fractional bullion `< 1oz` (slab premium IS real for 1/10oz Gold Eagle MS70 etc.), (b) explicit slab grade in the query, (c) proof intent, and (d) non-bullion queries with no weight signal. New `prefilterBullionMerge` telemetry bucket (value 0) is emitted on `result.us.removed` whenever the bullion branch fires, and the console log distinguishes `bullion-merge graded+raw, weight=Noz` vs `raw only`. 5 new cases added to `__tests__/ebayFetchSoldComps.test.js` covering the merge, the explicit-slab-grade fallback, the proof-bullion exclusion, the fractional-bullion guard, and the no-weight-signal defensive path. Verification at merge: full suite 3x consecutive -> 3928/3928 passed; lint clean (0 new warnings); ASCII-only confirmed.

**Problem:** The pre-filter strike/grade-pool split in `fetchSoldComps` (introduced for #182, made visible by #244) treats slabbed bullion as off-pool for raw-bullion queries. For a query like `2024 Canada 1 oz Gold Maple Leaf` the parser sets neither `isProof` nor `grade`, so `targetPool = 'raw'`. Any Terapeak comp with `conditionId=2000` (slabbed PCGS/NGC) -- which is a large share of premium bullion listings -- gets classified as `graded` and dropped via `prefilterStrikeSplit` before scoring or filters ever run.

**Evidence (pricing-health Maple run, 2026-06-04, `cache/health-maple-100.json`):** 9 of 13 RED rows are 1oz Gold Maple Leaf datasets (years 2013, 2014, 2015, 2019, 2021, 2022, 2023, 2024, 2025). Top bucket on every one is `prefilterStrikeSplit` (1-45 comps). Concrete worst case: 2025 Canada 1 oz Gold Maple Leaf -- 164 gathered, 3 survived, 98.2% attrition, `prefilterStrikeSplit=45`. The drops are correct *given the rule* but the rule itself is wrong for bullion: graded 1oz Gold Maple still trades at metal + premium, not at a separate "slabbed" tier worth excluding from FMV.

**Why it matters:** Gold bullion is the highest-value category in the catalog ($4500-$5600 FMV per 1oz comp). Losing 75-95% of Terapeak comps systematically biases FMV toward whatever tiny sample survives -- often 1-3 comps, well below the `usMinComps` threshold, which then triggers downstream Browse fallback to active listings (less reliable). The same logic likely affects Gold Eagle, Krugerrand, Britannia, and any other bullion series; #244 only made it visible.

**Proposed fix (sketch -- needs discussion before APPLY):**
1. In `ebayService.js` around line 1393-1400, add a bullion-aware exception to the strike-pool split: when `expected.weight` is set (a strong bullion indicator already used elsewhere for the `_fromGenericDataset` flag) AND user did not specify `isProof` AND did not specify `grade`, merge the `graded` and `raw` pools instead of choosing one. Proof comps stay excluded.
2. Optional secondary signal: expose a `expected.isBullion` flag from the parser (already inferred in priceRoute via `BULLION_1OZ_DEFAULT` / weight detection) and key off that explicitly rather than re-deriving from `expected.weight`.
3. Keep proof exclusion intact -- a Proof Gold Maple is a different market from bullion Gold Maple.
4. Add a new prefilter bucket `prefilterBullionMerge` set to 0 in the bullion branch so operators can see when the new path is taken.

**Repro:** `ADMIN_API_KEY="$(grep '^ADMIN_API_KEY' .env | cut -d= -f2-)" node scripts/pricing-health-full.js --full --filter "Maple" --limit 100 --min 10 --out cache/health-maple-100.json` and inspect any `1 oz Gold Maple Leaf` RED row -- the `prefilterStrikeSplit` bucket should be the dominant drop.

**Acceptance criteria:**
- Re-running the Maple pricing-health drops Gold 1oz RED count from 9 -> 0 (or downgrades to YELLOW with a sensible `usComps`).
- Proof Gold Maple queries still exclude bullion comps (regression test).
- New unit test in `__tests__/ebayFetchSoldComps.test.js` mirroring the existing strike-split tests but with `expected.weight = 31.1` and asserts graded comps survive.
- Telemetry remains attributed (no `[telemetry-leak]` warnings introduced).

**Files (anticipated):** `src/services/ebayService.js` (pre-filter block + classifier call site), `src/routes/priceRoute.js` (optional: emit `expected.isBullion`), `__tests__/ebayFetchSoldComps.test.js`.

**Risk:** Could pull in unwanted graded-premium comps for sub-1oz fractional bullion where the slab premium IS meaningful (1/10oz Gold Eagle MS70 trades well above bullion). Mitigation: gate the merge on `weight >= 31.0g` (full troy ounce or larger) so fractional bullion still uses the original split. Confirm with a second pricing-health run filtered to `Eagle` after the fix lands.

---

### #253. Malformed Dataset Keys Produce Nonsensical FMVs [P2 -- DATA-QUALITY] -- PARTIAL 2026-07-29

**Status update (2026-07-29):** Track A is DONE via #270W Option #4 (`4c0fc607`, merged as PR #186): a raw-intent request with no usable comps returns `fmvCore: null`, `lowData: true`, and `dataSource.label: 'metal-only'` instead of a melt-derived FMV. Track B remains OPEN: no `scripts/prune-impossible-weights.js` or canonical per-series weight whitelist exists. Current `data/terapeak-meta.json` still contains eight `1000oz` keys, so intake cleanup and the one-time prune are still required.

**Problem:** Three dataset keys in the Maple pricing-health run are malformed -- they describe weights that don't exist as real products, and one is parser-noise where a fractional weight got tokenized incorrectly. Each produces a 100% attrition RED row, but the more concerning issue is that two of the three return a non-null `fmvCore` extrapolated from spot metal price, which would mislead any caller that ignores `usComps`.

**Evidence (`cache/health-maple-100.json`, 2026-06-04):**

| Coin | gathered | usComps | fmvCore | Issue |
|------|----------|---------|---------|-------|
| `2025 canada 1000oz gold maple leaf` | 65 | 0 | **$4,493,300** | `1000oz` is not a real product; FMV is spot-gold * fictitious weight |
| `2004 canada 12oz silver maple leaf` | 21 | 0 | $890.16 | `12oz` is not a real Silver Maple weight (real: 1, 10, 100, kilo) |
| `2003 canada twentieth oz silver maple leaf` | 18 | 0 | $3.71 | `twentieth oz` is parser noise -- `1/20 oz` tokenized as the word "twentieth" |

**Root cause (suspected, two parts):**
1. **Bad dataset keys present in `data/terapeak-meta.json`** -- the keys exist because at some point the scraper or evidence-index ingested them. They survive every refresh because nothing prunes "impossible weight" datasets.
2. **Parser tolerates fractional weight words** -- `pcgsService.parseDescription` or upstream tokenization converts `1/20 oz` to `twentieth oz`, which is then stored as a dataset key. Real Maple weights are: 1oz, 1/2oz, 1/4oz, 1/10oz, 1/20oz (gold) and 1oz, 10oz, 100oz, kilo (silver). `12oz`, `25oz`, `1000oz` are not in the product lineup.

**Why it matters (and limits):**
- A caller hitting `/api/price` with `query="2025 canada 1000oz gold maple leaf"` gets `fmvCore=4,493,300` with `compCount=0`. Any consumer that only renders FMV and ignores `compCount` / `lowData` / `confidence` will display a 7-figure price. That's a public-API trust issue.
- Limit: these queries are unlikely to come from real users; they come from the dataset key list and the curated Terapeak meta. So the blast radius is the pricing-health script and any internal batch consumer.

**Proposed fix (two-track, both small):**

*Track A -- runtime guard (low risk, lands first):*
1. In `valuationService.js`, when `compCount === 0` AND `fmvCore` was computed from metal melt extrapolation alone, set `confidence = 'unreliable'` and `lowData = true` (most likely already true) AND null out `fmvCore`. Force callers to inspect `dataSource` to see there were zero comps.
2. Add an integration assertion to `__tests__/computeValuation.test.js`: "zero comps + metal-only FMV returns null fmvCore".

*Track B -- intake cleanup (one-shot script, no schema change):*
1. Add `scripts/prune-impossible-weights.js` that walks `data/terapeak-meta.json`, flags keys matching weights outside the known canonical set per series, prints a dry-run list, and (with `--apply`) deletes both the meta entry and the corresponding `data/terapeak/<key>.csv`.
2. Canonical weight whitelist lives in `data/constants.js` next to `BULLION_1OZ_DEFAULT`; populate per-series (Maple, Eagle, Britannia, Panda, Libertad, Krugerrand).
3. Run once on the working tree, commit the diff, then add it to the regular freshness loop so it idempotently catches new mistakes.

**Repro:** `node -e "const r=require('./cache/health-maple-100.json'); console.log(r.results.filter(c=>(c.discovery||{}).usComps===0 && c.issues.some(i=>i.severity==='RED')).map(c=>c.coin))"`

**Acceptance criteria:**
- Track A: no `/api/price` response ever returns a non-null `fmvCore` with `compCount === 0`.
- Track B: `data/terapeak-meta.json` no longer contains `1000oz`, `12oz silver`, `25oz gold`, `twentieth oz` keys (and any siblings the pruner finds). Re-running Maple pricing-health drops the three 100%-attrition RED rows because the keys are gone.
- Backlog entry kept open until both tracks land.

**Files (anticipated):** `src/services/valuationService.js`, `__tests__/computeValuation.test.js`, NEW `scripts/prune-impossible-weights.js`, `data/constants.js` (canonical weight whitelist), `docs/runbooks/local-scraper-wsl2.md` (note the prune step).

**Out of scope:** Upstream parser fix for `1/20 oz` tokenization. Once the bad keys are pruned and the source of new bad keys is identified (likely the evidence-index or an old scraper run), open a follow-up at that boundary.

---

### #254. Route-Layer Silent Drops for Grade / Finish / isProof [P1 -- CORRECTNESS] -- DONE 2026-06-04 (PR #109, #111, #112)

**Status:** All tracks shipped on 2026-06-04:
- Backend `coinIntent` helper + route wiring -- PR #109 (`fix/structured-form-silent-drops`, commits `7b913d6`, `1b61f73`)
- Docs (README + ARCHITECTURE) -- PR #111 (`docs/254-architecture-readme`, commit `1461b13`)
- UI Finish dropdown in Identification -- PR #112 (`feat/finish-dropdown`, commit `04215a0`)
- Live eBay Tracker + Price History silent-drop fix -- commit `7d3826a`
- Reverse-Proof pool separation (the gated follow-up) -- PR #114 (commit `0dd8688`), reinforced by PR #126 (`5da13f0` -- #260W)

**Problem:** Three input fields the structured form, Quick search, and API callers can reasonably send were silently dropped by `priceRoute.js` and `pricingBatchRoute.js`, producing the wrong comp pool (raw / graded / proof) and therefore the wrong FMV with no telemetry indication:

1. `coinData.grade: "MS-65"` -- the route's `expected.grade` derivation read only `pcgs.grade || parsed.grade`, never `coinData.grade`. Structured form happens to work today only because `buildQuery` re-appends the grade to the query text so it round-trips through parsing -- fragile and silently breaks for any external API caller or any future change to `buildQuery`. Repro: `POST /api/price {query:"1921 Morgan Dollar", coinData:{grade:"MS-65"}}` returned 71 raw comps + FMV $82.38 (correct: 21 graded comps + FMV $414.76).
2. `options.isProof: true` and `coinData.isProof: true` -- never read at all. Repro: `POST /api/price {query:"2019 mexican silver libertad", options:{isProof:true}}` returned 60 BU comps + FMV $124.51 (correct: 20 proof comps + FMV $144.41).
3. `coinData.finish: "proof"` (lowercase) -- case-sensitive comparison against literal `"Proof"`. Same Libertad symptom, different shape.

**Evidence:** Full route probe in this session showed all three shapes landing in `targetPool='raw'` and being shredded by the `prefilterStrikeSplit` filter shipped under #244. Telemetry from #244 made the drops *visible* (`prefilterStrikeSplit=141` on the Libertad case) but did not surface them as a route-layer bug until manual investigation.

**UI gap (handled in follow-up):** The Proof checkbox lives in the Grade & Price chip but conceptually belongs with Identification (finish is a coin attribute, not a grade attribute). Quick search has no proof toggle at all; users must type "proof" into the query text. Pruned-by-numismatic-correctness proposal:
- Add a **Finish** dropdown to the Identification chip: `Business Strike (default) | Proof | Reverse Proof | Enhanced Reverse Proof | Matte Proof | Burnished | Satin Finish | Antiqued`.
- Remove the Proof checkbox from the Grade chip (no longer needed -- Finish covers it).
- Prune the Label dropdown to slab pedigree only (`First Strike | Early Releases | First Day of Issue | First Releases`); move Burnished / Reverse Proof / Enhanced Reverse Proof / Satin Finish / Antiqued into Finish (they are finishes, not pedigree labels).
- Keep Silver checkbox (composition flag for proof sets).

**Proposed fix (backend -- THIS PR):**
1. New helper [src/utils/coinIntent.js](src/utils/coinIntent.js): `extractCoinIntent({ coinData, options, parsed, pcgs, isSet })` returns canonicalized `{ grade, finish, isProof, designation }`. User-explicit structured input wins over PCGS heuristics over parsed-from-text. `finish` is normalized to PCGS spelling (`Proof`, `Reverse Proof`, etc.). `isProof` is true if any of finish, designation, grade, explicit flag, or parsed grade signals proof intent. `isSet` always nulls grade and isProof (sets are a separate pool).
2. Both [src/routes/priceRoute.js](src/routes/priceRoute.js) and [src/routes/pricingBatchRoute.js](src/routes/pricingBatchRoute.js) call the helper instead of inline derivation, guaranteeing identical behavior.
3. 25 unit tests in [__tests__/coinIntent.test.js](__tests__/coinIntent.test.js) covering precedence, every alias, set-override, and the three exact regression scenarios from this audit.

**Proposed fix (UI -- follow-up PR `feat/finish-dropdown`):**
Move the Proof checkbox into a Finish dropdown in Identification as described above. Backend already accepts both new and legacy shapes (`coinData.finish: 'Reverse Proof'` lands as-is), so the UI PR is pure HTML + the form-serialization tweak in `public/index.html` and a screenshot in the PR description.

**Proposed fix (pricing accuracy -- follow-up PR `feat/reverse-proof-pool-separation`):**
Gated on data: run pricing-health across a Reverse-Proof slate (2023 RP Morgan, 2019-S Enhanced RP ASE, 2024 RP Eagle) BEFORE writing code to measure current attrition. If meaningful, split `classifyGradeType` to return `'reverse-proof'` as a distinct pool, and have the strike-split filter treat it separately from regular Proof. If small, defer to backlog with the measurement attached.

**Repro for THIS PR:** Re-run the 7-case probe in `/tmp/probe2.sh` (in session log) -- all four "BROKEN" rows now land in the correct pool; Proof Set test still correctly forces raw (isSet wins).

**Acceptance criteria:**
- `extractCoinIntent` is the single source of truth for grade/finish/isProof across both routes.
- 25 helper unit tests pass.
- Full ebay/classify/applyFilters/contract test suite (279 tests) passes.
- Manual repro of all four broken shapes shows correct pool selection.

**Files:**
- NEW [src/utils/coinIntent.js](src/utils/coinIntent.js)
- MOD [src/routes/priceRoute.js](src/routes/priceRoute.js) (use helper)
- MOD [src/routes/pricingBatchRoute.js](src/routes/pricingBatchRoute.js) (use helper)
- NEW [__tests__/coinIntent.test.js](__tests__/coinIntent.test.js) (25 tests)
- MOD [docs/BACKLOG.md](docs/BACKLOG.md) (this entry)

**Out of scope (follow-up PRs):**
- UI Finish dropdown (`feat/finish-dropdown`).
- Reverse Proof pool separation (`feat/reverse-proof-pool-separation`, gated on measurement).
- Designation UI control for DCAM/CAM/FS/FB (parser handles from query text today; UI control is a separate UX project).

---

### #310H. PCGS APR invalid-response quarantine and nightly fail-fast observability [P1 -- DATA-AVAILABILITY / OPERATIONS] -- COMPLETED 2026-09-04

**Origin:** Read-only production audit on 2026-09-01. The latest nightly run consumed all 90 available calls but stored zero records, added zero records, and updated no manifest entries. Production held 18,135 valid cached auction records, but its newest auction month was May 2026; only five targets were refreshed in August, all with zero records. This is distinct from #285H: HTTP 429 cooldown recovery is working, while HTTP-success payloads with `IsValidRequest !== true` were silently treated as successful empty results.

**Problem:** `auctionPriceService.fetchByGrade()` returned an empty result for invalid PCGS payloads without preserving a rejection reason or refreshing the manifest. The scheduler consequently reported `completed`, left the same target stale, and could spend the next nightly budget retrying the same unusable request. A broad upstream contract or authorization problem could consume the entire observed budget without becoming an error.

**Implemented approach:**
1. Convert missing or `IsValidRequest !== true` APR payloads into classified `PCGS_INVALID_RESPONSE` errors carrying only bounded, whitespace-normalized `ErrorCode`/`Code` and `ErrorMessage`/`Message`/`Error`/`StatusMessage` details.
2. Persist `lastRejected`, `rejectionReason`, `consecutiveRejections`, and `retryAfter` on the affected `pcgsNo:grade` manifest entry. The 30-day quarantine prevents queue reconstruction from immediately selecting the same rejected target; an explicit forced fetch can still probe it, and a later valid response replaces the rejection metadata.
3. Count invalid responses as run errors, expose `lastInvalidResponses` and capped `lastRejectedTargets` through `/api/admin/prefetch-status`, and stop after five invalid responses in one run so intermittent successes or transport failures cannot hide a predominantly invalid run. An invalid recovery probe stops after its single bounded call.

**Acceptance criteria:**
- Invalid PCGS payloads cannot produce a successful empty result or a `completed` nightly run.
- Rejection details are bounded and contain no raw payload, authorization header, or API key.
- A rejected target is excluded from automatic queueing until its retry time, while forced operator fetches remain possible.
- Five invalid responses in one run stop the current run, and an invalid recovery probe stops after one call.
- Focused auction-service and scheduler tests, canonical `npm test`, ESLint, deep review, and commit-tied Onboard acceptance pass.
- Production validation confirms the next invalid-payload incident consumes no more than five rejected calls and exposes actionable rejection details.

**Production acceptance (2026-09-04):** PASS. PR #317 merged as `92bfc55fefddf820a5cb4d039eb5d0e65c886d2f` after 181 suites / 4,761 tests, focused PCGS tests, ESLint, deep review, pre-commit review, and commit-tied Onboard acceptance at `ebd7aa81dbd05c8f2e0f91b9a06168f854366b1d`. The next observed invalid-payload incident ended `partial` at `2026-09-04T07:22:29.471Z` after exactly five calls, reported `lastInvalidResponses=5`, added zero records, and exposed five bounded `IsValidRequest=false` target summaries through `/api/admin/prefetch-status`. The implementation therefore met its fail-fast and observability production gate. The newly demonstrated distinction between generic systemic rejection and target-specific rejection remains contained and tracked separately by #314H; it does not reopen #310H's completed invalid-response classification scope.

**Files:** `src/services/auctionPriceService.js`, `src/services/prefetchScheduler.js`, focused Jest tests, `docs/ARCHITECTURE.md`, `docs/api-reference.md`, `docs/data-dictionary.md`, and `docs/memory/background-processes-status.md`.

**Tier:** M. Changes a persisted manifest schema, service error contract, public admin response shape, and nightly operational behavior.

---

### #311H. Preserve Maple Leaf metal and exact privy identity through valuation [P1 -- PRICING-ACCURACY / UX] -- IMPLEMENTED 2026-09-01

**Origin:** User repro: a 2015 Canadian Maple Leaf, 1 oz silver, Reverse Proof, EMC2 privy could not express its metal in Structured Entry and failed with `AMBIGUOUS_PRODUCT_IDENTITY (series)` after selecting the generic Privy label.

**Problem:** The structured form exposed the Silver checkbox only for modern US proof denominations. A generic Canadian Maple Leaf name therefore supplied no structured metal, full descriptive names such as `Canadian Maple Leaf Reverse Proof` conflicted with the parser's metal-qualified Maple Leaf series, and the generic Privy label neither captured `EMC2` nor isolated that mark from unrelated privy comps.

**Implemented approach:**
1. Add an explicit Auto/Silver/Gold/Platinum/Palladium metal selector to Structured Entry while retaining the existing transitional US-proof Silver control. The selected metal is preserved in both query text and `coinData.composition`.
2. Show a bounded privy-name/mark input when Label / Variant is Privy, clear it when Privy is deselected, and preserve the detail in query text and `coinData.variantDetail`.
3. Treat a generic Maple Leaf series as compatible with a metal-qualified Silver or Gold Maple Leaf parser result, while continuing to reject explicit Silver-vs-Gold series conflicts and structured-vs-text metal conflicts.
4. Make Privy a requestable variant family. For a specific detail such as `EMC2`, include it in provider keywords and hard-reject comps whose normalized titles do not contain that mark; Reverse Proof privy comps remain eligible for the Reverse Proof pool.

**Acceptance criteria:**
- The exact 2015 Canadian Silver Maple Leaf, 1 oz, Reverse Proof, EMC2 Privy input resolves without a false series ambiguity.
- Structured Entry visibly supports metal selection for world bullion and does not leak stale hidden Silver or privy state.
- Silver and Gold Maple Leaf products remain distinct.
- An EMC2 request cannot derive sold-comp FMV from another privy or a generic Reverse Proof listing; insufficient exact comps use existing low-data/fallback semantics.
- Unsafe or oversized `coinData.variantDetail` values return `400`.
- Focused tests, canonical `npm test`, ESLint, focused UX review, deep review, pre-commit review, and commit-tied Onboard acceptance pass.

**Files:** `public/index.html`, `src/utils/productIdentityResolver.js`, `src/utils/coinIntent.js`, `src/services/pricingService.js`, `src/services/ebayService.js`, `src/routes/priceRoute.js`, focused Jest tests, `docs/ARCHITECTURE.md`, `docs/api-reference.md`, and `docs/BACKLOG.md`.

**Tier:** M. Changes structured input, the public pricing request contract, canonical identity reconciliation, provider keywords, and sold-comp eligibility.

---

### #312H. Registry-backed bullion privy and special-mark identity [P1 -- PRICING-ACCURACY / UX / DATA-GOVERNANCE] -- DONE 2026-09-02

**Origin:** Follow-up to #311H and a read-only numismatic audit on 2026-09-02. The exact `variantDetail` field now lets a user enter a mark such as `EMC2`, but free text does not establish whether a mark is official, applicable to the selected issue, or distinct from a mintmark, security feature, finish, main design, or aftermarket alteration. Major bullion programs contain multiple marked issues with materially different mintages and premiums.

**Problem:** `Privy` is currently represented beside finish-like variants in Label / Variant, while canonical product identity has no special-mark axis. Free-form normalized title matching can isolate an entered token but cannot reliably distinguish `E=mc2`, Titanic, V75, Star, Britannia zodiac marks, or other official issues from unrelated words, dealer-applied marks, grading-label graphics, mintmarks, and security devices. Generic or standard searches can also retain recognized privy comps, allowing scarce marked issues to distort an unmarked valuation. A global privy dropdown or global privy premium would still be incorrect because mark applicability and value are program-, year-, metal-, weight-, denomination-, and finish-specific.

**Proposed approach:**
1. Introduce a versioned, provenance-backed special-mark registry with stable `markId`, canonical name, aliases, issuer, program, mark kind, applicable years, metal, weight, denomination, finish, location, official status, source references, and verification date. Seed only issue-level records verified against sovereign-mint archives/certificates or official mintage publications, with PCGS/NGC and recognized catalogs used as secondary corroboration.
2. Add `specialMarks[]` as an orthogonal canonical identity axis. Keep `finish`, `mintmark`, `securityFeatures[]`, `editionFeatures[]` (colorized, gilded, antiqued, high relief), main design, certification, and special marks separate. A 2015 Silver Maple may therefore be both `finish = reverse-proof` and `markId = rcm.maple.emc2`; a Perth Lunar Dragon remains a main design unless a separately cataloged privy is present.
3. Replace the combined Label / Variant workflow, for supported bullion programs, with separate Finish and Special mark controls. Filter exact-mark options by resolved program, year, metal, weight, denomination, and finish; show a human-readable resolved identity before submission. Preserve a bounded `My mark is not listed` path, but mark it unknown/unverified rather than mapping it silently to a known premium issue.
4. Resolve entered aliases to a program-scoped canonical `markId` before provider lookup. Reject unknown, conflicting, or multiply matching identities for exact-mark valuation. Require stronger contextual evidence for short or ordinary aliases such as `Star`, `Snake`, `Wolf`, letters, and numbers; never infer official status merely because a listing contains `privy`.
5. Enforce exact issue cohorts: same program, metal, weight, design type, finish pool, and canonical mark, plus year/denomination where the registry declares them material. Explicit standard-edition requests exclude positively recognized marked issues. Unspecified requests must disclose mixed identity or present separate estimates instead of silently blending marked and unmarked comps.
6. Never derive `gradePool.usedPool` from a special mark and never relax raw/graded/proof/reverse-proof isolation. Sparse exact-mark evidence may use a wider time window or an issue-specific guide, but must return low confidence/null rather than substitute another mark, finish, certification pool, or a generic privy premium.
7. Add mark-specific matching/rejection telemetry and surface the resolved `markId`, canonical display name, official-status state, and evidence limitations in internal diagnostics and client-safe valuation explanations.

**Initial registry scope:**
- Canadian Maple Leaf: `E=mc2` and other high-value commemorative, zodiac, wildlife, event, or inscription marks verified issue by issue; explicitly classify the micro-engraved maple, radial lines, and Bullion DNA devices as security features rather than privies.
- American Silver/Gold Eagle: V75 and verified Star-mark issues; keep W/S/P mintmarks, Type 1/Type 2, First Strike labels, burnished finish, and reverse-proof finish separate.
- Britannia: verified Lunar/zodiac privy issues; exclude latent padlock/trident, surface animation, tincture lines, microtext, portrait changes, and fineness changes from privy identity.
- Perth Mint Lunar/Kookaburra/Kangaroo: only separately cataloged official privies; do not treat the annual animal, P mintmark, series generation, security letters, colorization, gilding, or high relief as a privy.
- Other high-impact seeds: verified Krugerrand anniversary marks and selected sovereign-mint commemorative marks where sufficient sold-comp evidence exists.

**Acceptance criteria:**
- `EMC2`, `E=mc2`, `E mc2`, and the equivalent superscript-two form resolve to one program-scoped `markId`; `Wolf` does not match `Wolfgang`.
- A 2015 Canadian Silver Maple Leaf, 1 oz, Reverse Proof, E=mc2 request resolves one reproducible identity and cannot use generic, unmarked, other-privy, regular-proof, raw, or MS-graded comps.
- A 2020-W Proof Eagle with V75 preserves mintmark W, special mark V75, and proof pool as three independent facts. V75 does not match `$75`, lot number 75, or a grading-label serial.
- `Star` requires the registered Eagle context and applicable issue constraints; a generic star symbol does not match. A Britannia Snake privy cannot match a Perth Lunar Snake design.
- RCM micro-engraving and modern Britannia security devices resolve as security features, not privies. Perth Lunar animals resolve as main designs unless a verified additional mark is selected.
- Explicit standard-edition valuation excludes recognized marked issues. Unknown/not-listed marks cannot silently fall back to standard, another privy, or a generic privy cohort.
- Conflicting structured and textual marks return `AMBIGUOUS_PRODUCT_IDENTITY`; multiple candidate marks fail closed.
- Every non-null valuation still identifies exactly one `gradePool.usedPool`; Proof and Reverse Proof remain isolated in both prefiltering and final valuation.
- Registry records have authoritative provenance, schema validation, deterministic alias-collision checks, and tests preventing overlapping applicability from producing multiple identities.
- Focused UX review, Numismatic Audit Step 5b, deep correctness/security/performance review, canonical `npm test`, ESLint, documentation updates, and commit-tied Onboard acceptance pass before merge.

**Files (anticipated):** New versioned registry/schema under `src/data/` or `src/schemas/`; `src/utils/productIdentityResolver.js`; `src/utils/coinIntent.js`; `src/services/pricingService.js`; `src/services/ebayService.js`; public pricing routes and response schema; `public/index.html`; focused registry, resolver, route, filtering, pool-isolation, and JSDOM workflow tests under `__tests__/`; `README.md`; `docs/ARCHITECTURE.md`; `docs/api-reference.md`; `docs/data-dictionary.md`; and source/provenance documentation.

**Out of scope:** Applying a universal privy premium; accepting dealer titles as proof that a mark is official; bulk-importing an unreviewed third-party catalog; weakening existing pool isolation; treating mintmarks, security devices, annual designs, grading labels, or aftermarket engraving as official privies; image-based mark recognition in the first implementation.

**Dependencies / sequencing:** Build the registry and collision validator before replacing exact free text. Migrate #311H `variantDetail` as a backward-compatible alias input during a documented API transition. Expand beyond the seed programs only after authoritative issue-level verification and review.

**Tier:** M. Changes canonical product identity, structured UX, public pricing request/response behavior, provider search/filter eligibility, and governed reference data.

**Resolution:** Implemented a versioned, provenance-backed registry seeded with RCM E=mc2 and U.S. Mint V75 silver/gold issues; canonical `specialMarkMode` and `specialMarks` identity fields; bounded registry lookup and pricing/AI request validation; issue-level program, year, metal, weight, denomination, finish, and mint applicability; provider-independent strict raw/graded/proof/reverse-proof filtering; exact, standard, unspecified, and unverified workflows; and an accessible, race-safe structured-form selector. Updated architecture, API, data dictionary, security, README, and structural memory documentation. Verification before commit: canonical Jest 184 suites / 4,823 tests passed, changed-file ESLint and staged diff hygiene passed, and deep correctness, Security, Performance, focused UX, Numismatic Audit Step 5b, and Pre-commit reviews all returned PASS. Commit-tied Onboard acceptance remains the post-commit merge gate.

---

### #313H. Canadian Silver Maple Leaf privy census and Wild Canada issue identity [P1 -- PRICING-ACCURACY / UX / DATA-GOVERNANCE] -- COMPLETED 2026-09-04

**Origin:** Production repro following #312H: a 2015 Canadian Silver Maple Leaf Reverse Proof did not populate E=mc2 when Metal remained Auto, and a 2018 Reverse Proof exposed no applicable privy despite two Wild Canada issues for that year.

**Problem:** The registry foundation contained only E=mc2 and V75 seed records. Structured Entry still used an ambiguous generic Maple Leaf name, did not infer metal from explicit Silver/Gold program names, and could not require an exact choice when multiple issue-level marks shared the same year, metal, weight, denomination, and finish. The project also lacked a governed research census separating catalog leads from runtime-authorized marks.

**Approved approach:**
1. Add explicit Canadian Silver Maple Leaf and Canadian Gold Maple Leaf names and deterministically synchronize their metal while preserving generic Maple Leaf as metal-ambiguous.
2. Promote the six 2016-2018 Wild Canada Reverse Proof Silver Maple Leaf issues only with issuer-authored series evidence plus issue-level secondary corroboration. Keep `issueId`, stable `markId`, finish, metal, weight, denomination, and mintage as separate facts.
3. Require clarification when more than one registered mark applies, return candidate mark IDs from public and AI pricing routes, and prevent exact marks from using cross-year composites.
4. Reject recognized or explicitly described privies from standard cohorts. Unknown marks remain unverified and cannot silently map to standard or another registered issue.
5. Store the broader year-by-year census under `data/research/` with an explicit non-runtime policy, evidence states, record-level source IDs, promotion evidence, and excluded non-mark issues.
6. Version registry-sensitive sold-comp cache identity and keep the structured-form lookup normalized, bounded, cancellable, coalesced, accessible, and stale-response safe.

**Acceptance criteria:**
- 2015 Canadian Silver Maple Leaf, 1 oz, Reverse Proof resolves E=mc2 with Auto metal after the explicit Silver program name is selected.
- 2018 Canadian Silver Maple Leaf, 1 oz, Reverse Proof offers Pronghorn Antelope and Wood Bison and blocks pricing until exact, Standard, or unlisted is selected.
- Canadian Gold Maple Leaf never receives Silver Maple Leaf privies and cannot submit a contradictory Silver composition.
- Exact issue identity is present in cache keys; exact marks cannot use cross-year composites; standard and unspecified cohorts reject explicit privies.
- Runtime records have issuer-traceable verification, complete mintage provenance, deterministic aliases, and valid applicability. Secondary-only census leads remain non-runtime.
- Focused Jest tests, canonical `npm test`, ESLint, diff hygiene, focused UX review, Numismatic Audit Step 5b, deep correctness/security/performance review, Pre-commit review, and commit-tied Onboard acceptance pass before merge.

**Production acceptance (2026-09-04):** PASS at merge commit `e361f72ec3291fcc9fddb5e7527c22edfe57b1c1`. Production registry `1.1.0` resolved the 2015 explicit Silver program with Auto metal to `rcm.maple.emc2`; returned both `rcm.maple.pronghorn-antelope.2018` and `rcm.maple.wood-bison.2018` with `requiresSelection=true` for the 2018 Silver Reverse Proof context; and returned no Silver privies for the equivalent Gold context. The pricing boundary returned HTTP 422 `SPECIAL_MARK_CLARIFICATION_REQUIRED` with both candidate IDs for an unspecified 2018 issue, returned HTTP 422 `UNVERIFIED_SPECIAL_MARK` for an unlisted Edison Light Bulb request, and returned HTTP 400 `AMBIGUOUS_PRODUCT_IDENTITY` for contradictory Gold/Silver input. These canaries confirm the deployed selection, Gold isolation, and fail-closed contracts; the merged focused tests and review record cover exact cache identity, cross-year comp isolation, provenance, accessibility, and stale-response safety.

**Files:** `src/data/specialMarksRegistry.js`, `data/research/silver-maple-leaf-privy-census.json`, `src/routes/specialMarksRoute.js`, `src/routes/priceRoute.js`, `src/routes/aiPriceRoute.js`, `src/utils/productIdentityResolver.js`, `src/services/pricingService.js`, `src/services/ebayService.js`, `public/index.html`, focused Jest tests, `README.md`, `docs/ARCHITECTURE.md`, `docs/api-reference.md`, `docs/data-dictionary.md`, and `docs/BACKLOG.md`.

**Tier:** M. Changes user-facing identity selection, pricing error contracts, runtime reference data, comp eligibility, cache identity, and governed research data.

---

### #314H. Distinguish systemic PCGS APR rejection from target errors and prevent duplicate nightly attempts [P1 -- DATA-AVAILABILITY / OPERATIONS] -- IMPLEMENTED / PRODUCTION VALIDATION PENDING 2026-09-04

**Origin:** Production alert at `2026-09-04T07:22:29.641Z` after #310H reached production: `Partial run: 5 errors in 5 calls. First error: 4965:67 - PCGS rejected APR request: IsValidRequest=false`. Workflow evidence showed five degraded scheduler attempts in roughly 2.5 days, not five separate nights.

**Problem:** PCGS is returning HTTP-success payloads with only `IsValidRequest=false` across unrelated, valid-looking classic U.S. coin and grade targets. #310H correctly prevents those payloads from masquerading as successful empty results, but currently treats every generic rejection as target-specific: each attempt quarantines five more `pcgsNo:grade` entries for 30 days, then the scheduler retries a different set. The dual `6:05/7:05 UTC` daylight-saving safety-net cron can also trigger once near 11 PM Pacific and again after Pacific midnight, incrementing the failure streak twice per night. The workflow reports success when trigger/polling succeeds even if `lastStatus` is `partial`, and the alert wording describes scheduler attempts as consecutive times without clarifying the elapsed nights.

**Production evidence:**
- 2026-09-02: five generic rejections across Morgan dollar targets; zero new records.
- 2026-09-03: five generic rejections across Franklin half dollar and Mercury dime targets; zero new records.
- 2026-09-04: five generic rejections across Mercury dime and Buffalo nickel targets; zero new records.
- Every captured reason was exactly `IsValidRequest=false`; upstream availability remained `available`, so the existing HTTP 429 cooldown path did not apply.
- A bounded one-call diagnostic on 2026-09-04 used the repository-mapped 1881-S Morgan Dollar PCGS 7130 at grade 65 and returned HTTP 200, JSON, `IsValidRequest=true`, and the expected APR top-level field shape. No raw payload or credential was retained.

**Proposed approach (requires implementation approval):**
1. Temporarily contain the incident by disabling both automatic prefetch entry points while preserving the APR cache and manifest. Do not clear quarantines or increase the five-call fail-fast threshold before diagnosis.
2. Add one sanitized known-good APR diagnostic probe that records only HTTP status, content type, top-level response field names, `IsValidRequest`, bounded PCGS error metadata, and a request/correlation ID when supplied. Never persist credentials or a raw payload. Use the result to distinguish an entitlement/contract failure from a temporary upstream outage.
3. Separate explicit target-specific rejection from generic systemic rejection. Quarantine an individual target only when PCGS provides bounded target-specific evidence; otherwise trip a persistent upstream cooldown without poisoning additional manifest entries.
4. Resume queue processing only after one bounded known-good recovery probe succeeds. Preserve the existing HTTP 429 breaker and quota reserve behavior.
5. Make the dual UTC cron DST-safe by retaining both schedule entries but permitting a trigger only during the intended `23:00 America/Los_Angeles` hour. Preserve the existing in-process/manual idempotency guards.
6. Report `completed`, `partial`, and `failed` distinctly in the workflow and alerts. Describe `consecutiveFailures` as scheduler attempts, and include bounded invalid-response counts without leaking response bodies.
7. After the fix is validated, selectively remove only generic `IsValidRequest=false` quarantine metadata created since #310H. Preserve valid APR history, explicit target-specific rejections, and unrelated manifest fields.

**Acceptance criteria:**
- Generic `IsValidRequest=false` responses across unrelated targets stop after the bounded threshold, enter a persisted systemic cooldown, and do not quarantine additional individual targets.
- An explicit, sanitized target-specific PCGS reason can still quarantine only that `pcgsNo:grade` entry for the configured backoff.
- Exactly one bounded known-good probe runs when systemic cooldown expires; a failed probe re-enters cooldown and a successful probe permits normal queue execution.
- During both PDT and PST, the GitHub Actions safety net can trigger at most one intended nightly run; the second UTC schedule exits without calling the admin trigger.
- Workflow summaries and alerts accurately distinguish trigger success from scheduler completion, partial completion, and failure.
- Selective repair removes only incident-created generic rejection metadata and does not delete APR records or explicit target rejections.
- Focused scheduler, auction-service, workflow-contract, persistence, redaction, and migration tests pass, followed by canonical `npm test`, ESLint, deep review, and commit-tied Onboard acceptance.

**Files (anticipated):** `src/services/auctionPriceService.js`, `src/services/prefetchScheduler.js`, `.github/workflows/nightly-prefetch.yml`, focused Jest tests, a bounded repair/diagnostic script if required, `docs/ARCHITECTURE.md`, `docs/api-reference.md`, `docs/data-dictionary.md`, `docs/memory/background-processes-status.md`, and `docs/BACKLOG.md`.

**Out of scope:** Increasing PCGS call limits; clearing the full APR manifest or auction-history cache; treating bare `IsValidRequest=false` as a successful empty result; logging raw PCGS payloads or credentials; weakening the existing HTTP 429 breaker.

**Dependencies / sequencing:** Containment and the single sanitized diagnostic probe precede implementation. The probe result determines whether PCGS account/endpoint remediation is also required. Production repair runs only after the systemic-rejection classifier is deployed and verified.

**Tier:** M. Changes persistent APR failure state, automatic scheduling, operational alert semantics, and production manifest repair behavior.

---

### #315H. Normalized Numista-backed Maple Leaf privy catalog and Edison promotion [P1 -- PRICING-ACCURACY / DATA-GOVERNANCE / UX] -- PROPOSED 2026-09-04

**Origin:** Follow-up to #312H and #313H after the 2018 Edison Light Bulb privy appeared in the research census but remained unavailable in the production special-mark selector. Review of Numista N# 6735, N# 9164, N# 381290, and N# 395194 established a broader issue-level Silver Maple Leaf catalog. Numista N# 381290 and an independent PCGS catalog record agree that the Edison Light Bulb is a distinct 2018 Reverse Proof privy issue, while neither source establishes an issuer-published mintage.

**Problem:** Runtime eligibility currently requires issuer-traceable evidence, so a mark can be known to research yet remain an unverified free-text selection that pricing correctly rejects with `UNVERIFIED_SPECIAL_MARK`. The research census groups some evidence at the year level, obscuring which source supports each issue and field. Maintaining a separate hand-authored runtime registry would duplicate facts and allow the research catalog, API options, alias detection, pricing eligibility, and cache identity to drift. Bulk-promoting every Numista row would create the opposite failure: a single secondary catalog could silently establish official status, normalize ambiguous finish language, or introduce alias collisions such as 2018 Edison Light Bulb versus 2019 Edison Phonograph.

**Evidence assessment:**
- Numista is a reputable catalog source, not the Royal Canadian Mint. A Numista row must never be labeled issuer verified solely because it exists in these tables.
- PCGS and Numista independently corroborate the 2018 Edison Light Bulb issue's program, year, mark identity, one-ounce silver denomination, and Reverse Proof finish. This is sufficient for a controlled catalog-verified runtime tier, not issuer provenance.
- Edison mintage remains unknown. A blank catalog cell must be represented as unknown, never zero and never inferred from another issue or a year-level total.
- The four supplied Numista tables are source inputs for reviewed local data. They are not runtime dependencies and do not authorize automatic promotion of all rows.

**Proposed approach (requires implementation approval):**
1. Replace year-level research rows with a normalized, versioned issue catalog in which one record represents one physical issue. Define a validated schema with stable `issueId` and `markId`; canonical display name and bounded aliases; issuer, program, year, metal, fineness, weight, denomination, and finish; optional mintage with explicit known/unknown state; catalog identifiers; promotion state and rationale; and field-level source references, confidence, and verification dates.
2. Add a deterministic, reviewable importer or curation workflow for Numista N# 6735, N# 9164, N# 381290, and N# 395194. Store only normalized issue facts and source metadata in the repository. Pin source page IDs and retrieval dates, emit a reviewable diff, reject malformed or duplicate records, and never scrape or call Numista during an application request.
3. Extend the evidence policy with a narrowly defined catalog-verified state, represented internally by one canonical value such as `secondary-corroborated`. Require at least two independent reputable sources to agree on the identity fields needed for pricing. Preserve the existing issuer-verified and issuer-authored-secondary-host states as stronger provenance. Make promotion an explicit reviewed decision per issue; source count alone must not auto-promote a record.
4. Generate or load the runtime special-mark projection from the validated local catalog so research and production share stable IDs and identity facts without duplicating records. Keep research-only rows queryable for disclosure but ineligible for exact pricing. Fail closed on unknown evidence states, source-reference failures, overlapping applicability, duplicate issue IDs, or aliases that become ambiguous in the same product context.
5. Promote the 2018 Edison Light Bulb issue as catalog verified using its Numista and PCGS evidence. Keep its mintage unknown and its finish independent from mark identity. Give it aliases that require Silver Maple Leaf context and explicitly prevent `Edison` from resolving to the separate 2019 Edison Phonograph issue; ambiguous shorthand must require clarification rather than choosing by year or substring accident.
6. Update `GET /api/special-marks` to return locally loaded applicable issues with stable identity, evidence label, pricing eligibility, and mintage-known state. Keep query normalization, bounds, cancellation/coalescing behavior, and deterministic ordering. The route must perform no outbound catalog request and must not expose internal review notes or unsafe source content.
7. Update Structured Entry to group or label choices as Issuer verified, Catalog verified, and Research only. Permit exact pricing only for eligible records; keep research-only and unlisted marks visible as non-pricing paths with clear explanation. Continue requiring an explicit choice when multiple issues apply, including the 2018 Pronghorn Antelope, Wood Bison, and Edison Light Bulb options.
8. Preserve strict issue isolation through canonical identity, provider keywords, comparable filtering, valuation, diagnostics, and every cache layer. Edison may use only its exact mark and issue cohort. It cannot fall back to standard, another privy, Edison Phonograph, another year, regular Proof, another finish, or a generic Reverse Proof cohort. Sparse evidence must produce existing low-data/null semantics rather than a substituted valuation.
9. Document evidence-tier semantics, source review and promotion workflow, normalized field definitions, API behavior, and operator steps for refreshing the local catalog. Record the registry/catalog version in cache identity so a reviewed promotion or identity correction cannot reuse stale sold-comparable results.

**Acceptance criteria:**
- The normalized catalog has exactly one validated record per supplied Maple Leaf issue, with deterministic IDs and issue-specific source references; no source is inherited implicitly from a year-level row.
- All four Numista table IDs are represented as pinned source metadata, and application requests succeed with outbound network access disabled.
- Schema validation rejects duplicate `issueId` values, incompatible reuse of a `markId`, ambiguous aliases within overlapping applicability, invalid evidence states, dangling source references, malformed dimensions, and a numeric mintage without field-level provenance.
- Issuer verified, catalog verified, research only, and unknown/unlisted states remain distinguishable in data, API output, diagnostics, and user-facing labels. Catalog verification is never serialized as issuer verification.
- Catalog promotion requires two independent corroborating sources plus explicit review metadata. A single Numista row remains research only unless stronger evidence or an approved exception policy is recorded.
- A 2018 Canadian Silver Maple Leaf, 1 oz, Reverse Proof lookup offers Pronghorn Antelope, Wood Bison, and Edison Light Bulb. Edison submits a stable exact `issueId`/`markId` and is no longer rejected as unverified.
- Edison mintage is returned and displayed as unknown, not `0`, omitted-as-known, borrowed, or estimated.
- Edison Light Bulb and Edison Phonograph cannot collide through `Edison`, token, prefix, substring, or title normalization. Ambiguous context fails closed and returns bounded candidates.
- Exact Edison pricing and cache keys reject standard, other-mark, other-year, cross-finish, and generic Reverse Proof comparables. No fallback path or cache hit can bypass that isolation.
- Research-only and unlisted selections cannot trigger exact pricing or silently map to an eligible record; the UI explains why and preserves a recoverable selection path.
- Import/curation fixture tests, schema and collision tests, registry projection tests, special-mark route tests, identity/title-resolution tests, strict filtering and cache-key tests, pricing-route tests, and JSDOM selector tests cover success and failure paths without real network calls.
- Focused UX review, Numismatic Audit Step 5b, deep correctness/security/performance review, canonical `npm test`, ESLint, diff hygiene, Pre-commit review, documentation updates, and commit-tied Onboard acceptance pass before merge. Because this work is expected to modify more than five test files, the test-only deep-review threshold also applies if production changes are split into another PR.

**Files (anticipated):** `data/research/silver-maple-leaf-privy-census.json`; a new normalized catalog schema and curated source data under `src/schemas/` and `src/data/` or a documented generated equivalent; an offline import/validation script under `scripts/`; `src/data/specialMarksRegistry.js`; `src/routes/specialMarksRoute.js`; `src/routes/priceRoute.js`; `src/routes/aiPriceRoute.js`; `src/utils/productIdentityResolver.js`; `src/services/pricingService.js`; `src/services/ebayService.js`; cache identity helpers; `public/index.html`; focused fixtures and Jest tests under `__tests__/`; `README.md`; `docs/ARCHITECTURE.md`; `docs/api-reference.md`; `docs/data-dictionary.md`; source/provenance documentation; `CONTRIBUTING.md` documentation mapping if required; and `docs/BACKLOG.md`.

**Out of scope:** Live Numista scraping; treating Numista as issuer evidence; bulk-promoting all catalog rows; inventing or estimating Edison mintage; a universal privy premium; cross-year or cross-mark substitution; weakening raw/graded/Proof/Reverse Proof pool isolation; image recognition; and automatic runtime ingestion of unreviewed third-party changes.

**Dependencies / sequencing:** Complete #313H and preserve its stable IDs and exact-cohort guarantees. Land the schema, normalized catalog, validator, and offline curation workflow before switching runtime reads. Add the controlled evidence tier and explicit promotion gate before promoting Edison. Migrate API/UI consumers behind a catalog version boundary, invalidate registry-sensitive caches, then verify exact-cohort behavior before production rollout. Any material API, persistence, workflow, or user-facing change must update every documentation surface mapped by `CONTRIBUTING.md` and pass commit-tied Onboard acceptance.

**Tier:** M. Changes governed reference data, runtime eligibility policy, public special-mark metadata, structured selection behavior, canonical identity, comparable eligibility, and cache identity.

---

## UX, Accessibility, and Interaction

### #303H. Critical authentication accessibility: keyboard mode controls, admin labels, and field errors [P0 -- ACCESSIBILITY / WCAG] -- DONE 2026-08-31

**Origin:** Comprehensive UX Reviewer audit at commit `557095966cb1580f330322beff4cd83042de9cb4` (2026-08-30). This item contains the two S1 release blockers and their directly related form-error semantics.

**Problem:** Signup and account-recovery mode controls are pointer-only anchors without `href`, button semantics, or keyboard focusability. Administrator username and password fields rely on placeholders and have no programmatic labels. Authentication and structured-form errors are not consistently associated with affected inputs or announced to assistive technology.

**Fix / approach:**
1. Replace authentication pseudo-links with native link-styled `<button>` controls and preserve visible focus and native Enter/Space behavior.
2. Add persistent `<label for>` elements to administrator credential fields.
3. Add stable error IDs, `aria-describedby`, and `aria-invalid` during validation across the affected critical forms.
4. Use an appropriate alert region and move focus to the first invalid field after submission.
5. Verify dialog focus entry, keyboard traversal, mode switching, submission, and focus restoration.

**Files (anticipated):** `public/index.html`; focused frontend accessibility contract tests under `__tests__/`.

**Acceptance criteria:**
- Login, signup, recovery, and administrator login are fully operable without a pointer.
- Every credential field has a persistent accessible name.
- Assistive technology receives the field-specific error and users are focused on the first invalid field.
- Automated tests cover keyboard semantics, label association, and error-state attributes for the critical flows.
- Focused `@ux-reviewer` follow-up reports no S1 finding for these flows; `npm test` passes.

**Tier:** M. Critical account-flow behavior changes; focused UX review required.

**Resolution:** Implemented in `public/index.html` with DOM interaction and markup-contract coverage in `__tests__/authAccessibility.test.js`. Authentication mode controls now use native buttons; admin credentials have persistent labels; missing-field errors set and focus only the affected field; ambiguous credential failures use a focused form-level alert without disclosing which credential failed; and login/signup mode switching updates password autocomplete semantics. Verification at implementation commit: focused accessibility tests 20/20 passed, canonical Jest 178 suites / 4,717 tests passed, targeted ESLint and diff hygiene passed, focused UX Reviewer returned PASS with both original S1 blockers resolved, and Pre-commit Reviewer returned PASS.

---

### #304H. Native keyboard semantics for uploads, cross-tab shortcuts, sorting, and locked tabs [P1 -- ACCESSIBILITY / INTERACTION] -- DONE 2026-08-31

**Origin:** Comprehensive UX Reviewer audit at commit `557095966cb1580f330322beff4cd83042de9cb4` (2026-08-30), S2 keyboard and component-semantics findings.

**Problem:** Terapeak and Lot Evaluator file controls are not reliably keyboard reachable; Price Discovery cross-tab shortcuts are click-only pseudo-links; sortable collection headers use the invalid compound role `columnheader button`; and auth-gated tabs advertise `aria-disabled=true` even though activation intentionally opens login.

**Fix / approach:**
1. Use visible native file inputs or focusable buttons with accessible names while retaining drag-and-drop as an enhancement.
2. Replace cross-tab pseudo-links with native buttons or valid links and focus the destination tab or heading after activation.
3. Place a real button inside each sortable `<th>`, retain `aria-sort` on the header, and preserve visible direction indicators.
4. Remove disabled semantics from actionable login gateways; add an accessible description such as "Sign in to open Price History" and announce the login transition.

**Files (anticipated):** `public/index.html`, `public/js/my-coins.js`; focused frontend accessibility contract tests under `__tests__/`.

**Acceptance criteria:**
- All affected controls are reachable and operable with Tab, Enter, and Space as appropriate.
- Each control exposes one valid role and an accessible name.
- Collection sorting exposes and updates `aria-sort` correctly.
- Locked destinations accurately communicate that activation opens login.
- Automated keyboard and semantics regressions pass; focused `@ux-reviewer` follow-up and `npm test` pass.

**Tier:** M. Multiple user-flow semantics change; focused UX review required.

**Resolution:** Implemented visible native browse buttons for Terapeak CSV and Lot Evaluator Excel uploads while retaining Terapeak drag-and-drop. Price Discovery result shortcuts now use native buttons and transfer focus to the activated destination tab unless the authentication dialog owns focus. Authentication-gated tabs remain actionable login gateways without false `aria-disabled` state and disclose the sign-in transition. My Coins sortable headers now use semantic `<th aria-sort>` elements containing native sort buttons, with decorative arrows hidden from assistive technology and focus restored after rerendering. Regression coverage is in `__tests__/keyboardSemantics.test.js` and `__tests__/frontend/myCoinsDelegation.test.js`. Verification: focused tests 2 suites / 11 tests passed; final canonical Jest 179 suites / 4,725 tests passed; targeted ESLint and diff hygiene passed; focused UX Reviewer returned PASS with no S1/S2 findings, and its actionable-tab affordance feedback was applied.

---

### #305H. WCAG contrast remediation and accessible price-history data equivalent [P1 -- ACCESSIBILITY / VISUALIZATION] -- DONE 2026-08-31

**Origin:** Comprehensive UX Reviewer audit at commit `557095966cb1580f330322beff4cd83042de9cb4` (2026-08-30), S2 contrast and canvas-alternative findings.

**Problem:** Declared muted and metadata colors produce normal-text contrast as low as 3.14:1 on current dark-theme backgrounds, below WCAG 1.4.3's 4.5:1 threshold. The price-history canvas exposes only a generic label; dates, medians, ranges, sample counts, outliers, Greysheet references, and metal overlays have no equivalent accessible representation.

**Fix / approach:**
1. Raise the luminance of failing semantic foreground tokens and replace affected hardcoded metadata colors with compliant tokens.
2. Add a concise dynamic chart summary plus an expandable accessible data table generated from the same plotted dataset.
3. Include every rendered series and point needed to understand the visualization and associate the alternative with the canvas through `aria-describedby`.

**Files (anticipated):** `public/index.html`; chart/contrast regression tests under `__tests__/`.

**Acceptance criteria:**
- Normal-sized text reaches at least 4.5:1 against every background on which the token is used.
- All meaningful chart values and series are available without seeing the canvas.
- Summary and table update when the chart query, range, or overlay changes and cannot drift from plotted data.
- Automated token-contrast and chart-alternative tests pass; focused `@ux-reviewer` follow-up and `npm test` pass.

**Tier:** M. User-visible theme and chart output change; focused UX review required.

**Resolution:** Raised secondary and muted dark-theme text tokens to WCAG-compliant contrast and moved every price-history canvas color, fill, grid, and halo behind semantic CSS tokens. Added a responsive HTML legend with non-color series patterns, a query-specific canvas name, a live statistical summary, and an expandable semantic table containing the union of every rendered daily price, range, sample count, outlier, metal spot, and Greysheet point. The canvas, legend, summary, and table share one normalized model, including flat short-series behavior, to prevent representation drift. Loading/errors are announced, query edits invalidate stale requests and restore controls, and the wide table has a labeled keyboard-scroll region. Regression coverage is in `__tests__/historyAccessibility.test.js` and `__tests__/chartContrastCompliance.test.js`. Focused validation passed 3 suites / 45 tests; final canonical Jest passed 181 suites / 4,748 tests; targeted ESLint and diff hygiene passed; and the final focused UX Reviewer returned PASS with no findings.

---

### #306H. Honest collection loading failures and recoverable inline mutation states [P1 -- RELIABILITY-UX / ERROR-RECOVERY] -- IMPLEMENTED 2026-11-03

**Status update (2026-11-03):** Implemented in `public/js/storage.js` (categorized `CollectionError`, 20-second timeout, `getAllDecrypted` never returns `[]` for a failure or a non-array `coins` body), `public/js/my-coins.js` (distinct load-failure views with Log in again / Try again, adjacent saving/validation/server-error text with `aria-invalid` and `aria-describedby`, previous value restored after a failed save, per-item removal with a forced reload and a persistent retry) and `public/index.html` (styles). Tests: `__tests__/frontend/collectionStorageErrors.test.js` (401, 403, 429, 500, timeout, network for the load and each mutation; malformed for the load; 404 handling) and `__tests__/frontend/myCoinsFailureStates.test.js` (load states, edit and delete failures with uncertain vs definitive outcomes, queued-edit coalescing, bulk partial failure, session loss, status region). Retry is offered only for retryable codes. Not changed: `hasCoin`, `getCoin` and `count` in `storage.js` still map failures to `false`, `null` and `0`; the add-coin flows in `public/index.html` use `hasCoin` and `getCoin`, and `addCoin` overwrites an existing entry, so a transient failure there can overwrite a saved coin. A separate follow-up item is recommended; it is not fixed here. Review: pre-commit, code, and UX reviews applied.

**Origin:** Comprehensive UX Reviewer audit at commit `557095966cb1580f330322beff4cd83042de9cb4` (2026-08-30), S2 collection-state and mutation-feedback findings.

**Problem:** `getAllDecrypted()` converts non-success HTTP responses into an empty array, so expired authentication, authorization failures, and server errors are presented as a genuinely empty collection and can falsely imply data loss. Invalid or failed quantity/cost edits use only a temporary border, and failed single-item deletion has no reliable user-facing recovery path.

**Fix / approach:**
1. Return or throw categorized collection errors for expired authentication, forbidden access, rate limiting, server failure, timeout, and malformed responses.
2. Render distinct true-empty, expired-session, unavailable-service, and retry states.
3. Add saving, saved, validation-error, and server-error states to inline editors with adjacent live text.
4. Restore the prior value after a failed save; preserve the row after failed deletion and provide retry guidance.

**Files (anticipated):** `public/js/storage.js`, `public/js/my-coins.js`; collection UI failure-path tests under `__tests__/`.

**Acceptance criteria:**
- No HTTP or parse failure can render the true-empty collection message.
- Expired sessions lead to a login recovery action without implying data loss.
- Every failed edit or deletion provides persistent actionable text and preserves or restores prior UI state.
- Tests cover 401, 403, 429, 500, timeout, malformed response, edit failure, and delete failure.
- Focused `@ux-reviewer` follow-up and `npm test` pass.

**Tier:** M. Collection error contracts and visible mutation states change; focused UX review required.

---

### #332H. My Coins add flows treat a failed lookup as "not in collection" and can overwrite an owned coin [P2 -- DATA-LOSS / ERROR-RECOVERY] -- PROPOSED 2026-11-03

**Origin:** Follow-up to #306H (PR #375). That change made the collection load and the `updateCount`, `updateCostPer` and `removeCoin` calls throw categorized `CollectionError`s, and left `hasCoin`, `getCoin` and `count` unchanged on purpose.

**Problem:**
1. `hasCoin`, `getCoin` and `count` in `public/js/storage.js` return `false`, `null` and `0` for any non-OK response (around lines 105, 123 and 205), so an expired session, a 429 or a 5xx looks the same as "not found". Network failures throw a raw error instead of a `CollectionError`.
2. The add-coin flows in `public/index.html` read that as "not in collection". The single-coin add (`getCoin`, around line 4849) shows the "I have this coin" add button for a coin the user already owns, and the bulk add form (`hasCoin`, around line 6815) takes its add branch. The server's `addCoin` (`src/services/coinStorageService.js`) replaces an existing entry with the same hash in place, so the add resets `count` to the submitted value (default 1), `costPer`, `notes` and `dateAdded`. The loss is silent. It needs a failed lookup followed by an add, so it is rare, but the effect is on the user's saved data.
3. Related defects in the same flows: the bulk add merge path calls `existing.coinHash` after `hasCoin` returned true even when the second lookup (`getCoin`) returned `null`, which throws a TypeError that the form's catch reports as a confusing "Cannot read properties of null" instead of the real cause; the single-add button handler (around line 4879) has no error handling around `addCoin`, so a failure leaves the button disabled on "Adding..." with no message; the owned-quantity minus and plus handlers (around lines 4856 to 4866) change `currentQty` before awaiting `updateCount`, which now rejects with a `CollectionError` on failure, so the handler's internal quantity stops matching the saved one, an unhandled rejection is raised, and the next successful click saves and shows a jumped value.

**Proposed approach:**
1. Make `hasCoin`, `getCoin` and `count` throw `CollectionError` for any failure, reusing the exchange and error mapping added in #306H. A successful response with no coin stays `false` or `null`.
2. In the add flows, show a visible error state on a failed lookup (Log in again or Try again, matching `public/js/my-coins.js`) and do not render the add control or take the add branch. Wrap `addCoin` and the quantity updates in error handling with persistent text, and restore the previous quantity on failure. Guard the bulk merge path against a null second lookup.
3. Optional, decide before starting: add a create-only mode to the server (409 when the coin exists) so a stale client can never overwrite; the client then merges through `updateCount`. This changes a route and raises the tier.

**Acceptance criteria:**
- `hasCoin`, `getCoin` and `count` reject with `CollectionError` for 401, 403, 429, 500, timeout, network failure and a malformed body, and return `false`, `null` or the count only for a successful response.
- With a failing lookup, the single-add UI shows an error and no add control, and the bulk form shows an error and calls neither `addCoin` nor `updateCount`; a test asserts that `POST /api/coins` is not sent and an owned coin's count, cost and notes are unchanged.
- A failed `addCoin` leaves the button usable with persistent error text; a failed plus or minus click restores the previous quantity.
- The existing `__tests__/frontend` failure-state tests keep their assertions.

**Files (anticipated):** `public/js/storage.js`; `public/index.html` (add-coin flows); `public/js/test-my-coins.js` (uses `count`); `__tests__/frontend/` tests; `docs/ARCHITECTURE.md` (the collection error contract paragraph currently says `hasCoin`, `getCoin` and `count` map failures to `false`, `null` and `0`); `src/routes/coinRoute.js`, `src/services/coinStorageService.js` and `docs/api-reference.md` only if option 3 is chosen.

**Tier:** M, or L if option 3 changes the route.

**Related:** #306H, PR #375.

---

### #307H. Lot Evaluator mobile layout, cancellation, and bounded streaming DOM [P2 -- RESPONSIVE / PERFORMANCE-UX] -- PROPOSED 2026-08-31

**Origin:** Comprehensive UX Reviewer audit at commit `557095966cb1580f330322beff4cd83042de9cb4` (2026-08-30), S2 responsive and long-running-operation findings.

**Problem:** The Lot Evaluator input column can force page-level overflow at 360px, and three buy-tier cards do not collapse for narrow screens. Users cannot cancel a mistaken or expensive run. During streaming, all results are appended before pagination is applied, allowing a 500-item job to create an unnecessarily large DOM.

**Fix / approach:**
1. Remove the narrow-screen minimum-width constraint and collapse buy-tier cards to one column at an appropriate breakpoint.
2. Add explicit starting, running, cancelling, cancelled, failed, and completed states with a visible Cancel action.
3. Close the SSE connection immediately on cancellation and add bounded server-side job cancellation if the shared bulk-job contract can support it safely.
4. Retain complete result data for export while rendering only the current page or a bounded row window throughout streaming.

**Files (anticipated):** `public/index.html`; if true server cancellation is adopted, `src/routes/bulkEvaluateRoute.js`, `src/services/bulkEvaluateService.js`, API documentation, and focused route/service/UI tests.

**Acceptance criteria:**
- No page-level horizontal scroll at 360px, 768px, or 1200px.
- Cancellation stops client streaming and, where supported, server work without corrupting job state.
- A 500-item run never places all 500 rows in the DOM simultaneously, while CSV/JSON exports remain complete.
- Cancellation, SSE disconnect, late events, retry, and full-size result cases are tested.
- Focused `@ux-reviewer`, performance review, mapped documentation acceptance, and `npm test` pass.

**Tier:** M. Crosses UI and potentially route/service contracts; design the cancellation contract before implementation.

---

### #308H. Separate collector and operator navigation; expose propagated context and guard cache clearing [P2 -- INFORMATION-ARCHITECTURE / USER-CONTROL] -- PROPOSED 2026-08-31

**Origin:** Comprehensive UX Reviewer audit at commit `557095966cb1580f330322beff4cd83042de9cb4` (2026-08-30), S2 information-architecture, cross-tab, and destructive-action findings.

**Problem:** Ten possible destinations share one horizontally scrolling primary tab bar, mixing frequent collector workflows with operator-only Sold Data and Admin surfaces. `My Coins` is less prominent than several lower-frequency tools. Price Discovery silently primes destination tabs that may immediately start network work. Cache clearing is exposed beside the public pricing form and executes without confirmation.

**Fix / approach:**
1. Produce and approve a navigation design that keeps Price Discovery and My Coins immediately discoverable, groups research/collection tools, and moves Sold Data, Admin, and cache management into operator-only secondary navigation.
2. Preserve stable direct access and keyboard navigation to every destination.
3. Add pending indicators and a visible "From Price Discovery: [coin]" context banner; allow users to edit or clear propagated context before expensive requests begin.
4. Move cache clearing to Admin or require an authorization-aware confirmation dialog with live success/error feedback.

**Files (anticipated):** `public/index.html`; navigation/interaction tests; `README.md`, `docs/ARCHITECTURE.md`, and other mapped user-workflow documentation identified during implementation.

**Acceptance criteria:**
- Collector and operator destinations are clearly separated without reducing discoverability or keyboard access.
- Price Discovery and My Coins remain immediately visible in the primary workflow.
- Propagated context is visible, editable, and clearable before destination network work starts.
- Cache clearing is operator-restricted, confirmed, and announced.
- Direct destination access, auth/admin visibility rules, mobile navigation, and cross-tab behavior have regression coverage.
- Focused `@ux-reviewer`, mapped documentation updates, commit-tied Onboard acceptance, and `npm test` pass.

**Risk / decision gate:** Higher-risk IA change. Approve a concrete sitemap and interaction design before implementation. Related to #278W (Admin-hosted Terapeak operator invocation) but not a duplicate; coordinate the operator navigation surface.

**Tier:** M. Material navigation and user-workflow change; deep review and documentation acceptance required.

---

### #309H. Complete semantic theme tokens and contextual numismatic terminology help [P3 -- THEME / CONTENT] -- PROPOSED 2026-08-31

**Origin:** Comprehensive UX Reviewer audit at commit `557095966cb1580f330322beff4cd83042de9cb4` (2026-08-30), S3 theme-consistency and specialist-content findings.

**Problem:** Components and canvas rendering still use hardcoded foreground, background, and status colors outside the design-token contract, allowing contrast drift. Recurring terms such as PCGS, NGC, BU, COA, CPG, slab, TPG-style grade, and comp are not consistently explained at first use.

**Fix / approach:**
1. Add semantic tokens for chart series, data-source tags, rarity, warning levels, and administrator states; replace component-level hardcoded colors.
2. Add a consistent glossary entry point and define specialist terms at first use, for example "comparable sold listings (comps)."
3. Preserve concise expert-facing labels while making definitions available contextually rather than adding permanent visual clutter.

**Files (anticipated):** `public/index.html`, `public/js/my-coins.js`; theme/content contract tests and mapped user documentation if terminology changes affect documented workflows.

**Acceptance criteria:**
- User-facing semantic colors come from CSS custom properties and meet applicable WCAG contrast requirements.
- Chart and DOM components use the same semantic color vocabulary.
- Specialist terms are defined at first use or consistently link to a keyboard-accessible glossary.
- Focused `@ux-reviewer` follow-up and `npm test` pass.

**Tier:** S unless the implementation changes navigation or workflow; focused UX review required.

---

## Completed (reference)

| # | Item | Commit |
|---|------|--------|
| S0 | Active Listings Guard | Tab check + date validation in both aggregation scripts |
| S1 | Finish Page 1 remaining | Mostly done; 157 remaining are Royal Mint Lunar (no Terapeak data) |
| S3 | Refresh Stale >30d | `0d6c814` -- 1/42 succeeded (all Royal Mint Lunar = no data on eBay) |
| S6 | Dashboard Gold Bullion & Bars categories | May 2026 -- stale split into gold/bars/low-vol/barber |
| S7 | Low-Volume Coin Dashboard Filter | May 2026 -- evidence index (464 flagged), dashboard menu [6] |
| S8 | Barber Non-Half Dashboard Filter | May 2026 -- `is_barber_nonhalf_term()`, dashboard menu [7] |
| P0-A | MintMismatch over-filtering (over-mintmark) | `a1e02ca` -- matchAll + over-mintmark detection |
| P0-B | Batch route missing year in keywords | `a1e02ca` -- pass year/mint into buildKeywords |
| 171 | Gold Libertad pipeline leak (99% attrition) | May 6 -- metal exclusion keywords + historical meltFloor |
| 172 | Krugerrand 93% weight attrition | May 6 -- same as #171 |
| 180 | AGE Type 1/Type 2 disambiguation | May 6 -- parseDescription + typeMismatch filter |
| 91 | Morgan grade-specific datasets (288 CSVs) | Stubs created + scraped |
| 111 | Admin Portal | `public/admin.html` + `/api/admin/*` endpoints |
| 112 | Staleness Tracker Endpoint | `GET /api/admin/stale-datasets` |
| 113 | One-Click Refresh Script | `scripts/refresh-stale.sh` |
| 178 | Gold coins attrition (metal exclusion + historical meltFloor) | May 2026 -- `buildKeywords` + `getSpotOnDate()` |
| 181 | Cross-route FMV delta (centralized half-life) | May 2026 -- `valuationService.js` |
| 182 | Slabbed proof classification fix | May 2026 -- `classifyGradeType()` proof check |
| 183 | DCAM/CAM designation scoring | May 2026 -- `scoreMatch()` +10/-15 |
| 184 | Block proof-to-BU fallback | May 2026 -- proof pool unconditional |
| 186 | Bulk evaluator FMV divergence (config alignment + expected.metal) | May 2026 -- `bulkEvaluateService.js` matches price discovery config |
| S2a | Low-signal exclusions on deep-needed candidate list | May 2026 -- `excludeLowVolume`/`excludeBarberNonHalf`/`excludeNoData` params |
| S2b | Page 2+ deep pagination | May 2026 -- 1308 datasets deep, 1 candidate remaining (2011 1/10 oz Gold Panda) |
| 200 | Sort-skip optimization in Terapeak scrapers | `d08f63a` -- `_sort_confirmed` flag skips re-sort |
| 21 | Batch pricing in My Coins | `my-coins.js` `_fetchPricing` (chunks of 25) |
| 22 | Event delegation | `my-coins.js` `_setupDelegation()` |
| 23 | Client-side spot cache | `my-coins.js` 5-min `SPOT_CACHE_TTL` |
| 11-20 | Code review findings (April 2026) | All resolved -- see README "Recent Changes" |
| 1-10 | Account features, labels, agents | All done |

---

## Reverse Proof Pool Follow-ups (PR #114)

### #255. Split Enhanced Reverse Proof into its own pool [P3 -- DATA-QUALITY] -- DEFERRED 2026-06-19 (VERIFIED 2026-07-29)

**Disposition:** The technical claim remains true: Reverse Proof and Enhanced Reverse Proof intentionally share the `reverse-proof` comp pool. Current data has no same-coin/year RP-versus-ERP conflict, so there is no observed pricing failure to fix. Reopen only when pricing-health or production data shows both finishes competing in one coin/year pool (for example, an Apollo 11 issue). This restores the verified disposition from commit `23e6dc67`, which was lost from the heading during later backlog edits.

- **Context**: PR #114 (`feat/reverse-proof-pool-separation`) introduced a `'reverse-proof'` grade pool. Both "Reverse Proof" and "Enhanced Reverse Proof" titles classify as `'reverse-proof'` and share the pool. Pool selection uses `expected.finish` to route the query, so the user's selected finish does flow in correctly, but within-pool scoring is the only thing distinguishing RP from ERP comps.
- **Why low priority**: No current coin year issues both a Reverse Proof and an Enhanced Reverse Proof of the same coin (ERP exists only for 2019-S ASE, and that year has no plain RP). The risk is purely hypothetical until the US Mint or another issuer produces both in the same year.
- **Proposed fix**: Add an `'enhanced-reverse-proof'` grade type. `classifyGradeType()` checks for "enhanced reverse proof" before "reverse proof". Pool selection routes `expected.finish === 'Enhanced Reverse Proof'` to the new pool.
- **Files**: `src/services/ebayService.js` (classifier + pool selection), `src/routes/coinHistoryRoute.js` (mirror), tests.
- **Related**: PR #114, #189 (numismatic terminology).

### ~~#256. Auto-extend lookback or year-fan-out for thin Reverse Proof pools [P3 -- DATA-QUALITY] -- DONE 2026-06-19 (SUPERSEDED)~~

**Disposition:** Superseded by generic lookback extension (`dd0ef1e`) and #260W reverse-proof pool handling. Reverse-proof queries already use the shared 180/365-day widening path, existing numismatic year tolerance, and explicit low-data warnings. The speculative RP-specific fan-out has no current failure case. This restores the verified disposition from commit `23e6dc67`, which was lost from the heading during later backlog edits.

- **Symptom**: Year-specific RP pools can be very thin in the default 180d window (e.g., 2013-W RP returns 3 comps after the PR #114 split). Existing `lowData` flag surfaces this but FMV becomes noisy.
- **Proposed fix**: When `targetPool === 'reverse-proof'` and the surviving pool has <5 comps, extend lookback to 365d before falling back to Browse-only. Also consider widening the year window by +/-1 for RP coins where the same finish is unchanged across multiple years.
- **Files**: `src/services/ebayService.js` (auto-extend logic), `src/services/valuationService.js` (Browse-only threshold for RP pool).
- **Related**: PR #114, #176 (pool fallback before Browse-only).

### #260W. valuationService has no `reverse-proof` pool selector -- RP queries collapse to silver melt [P1 -- BUG -- REGRESSION] -- DONE 2026-06-04 (PR #126)
- **Symptom**: After PR #114, any query that resolves to `targetPool='reverse-proof'` produces FMV at silver-melt-only with `confidence=0` and `compCount=0`, even when the comp-gathering layer returns a healthy pool of comps. Discovered during pricing-health top-100 run on 2026-06-04:
  - 2023 Reverse Proof Morgan Silver Dollar: 203 teak rows -> 150 surviving RP-tagged comps -> `discovery.fmv=$56.31`, `method='raw-blend'`, `compCount=0`, `confidence=0`. `batch.avgEbay=$205.96` on the same comps (3.7x higher) confirms the comps are present but discarded by the valuation engine.
- **Root cause**: PR #114 added `gradeType='reverse-proof'` in `ebayService.js#classifyGradeType` and the `'reverse-proof'` `targetPool` for prefilter, but did NOT propagate `wantsReverseProof` / `isReverseProof` / finish into `valuationService.evaluate()`. The engine only knows three pools:
  ```js
  // valuationService.js lines 45-50
  const usGraded = usCompsAll.filter(c => c.gradeType === 'graded');
  const usRaw    = usCompsAll.filter(c => c.gradeType === 'raw');
  const usProof  = usCompsAll.filter(c => c.gradeType === 'proof');
  ```
  There is no `usReverseProof` filter and no `wantsReverseProof` branch in the pool-selection ladder (lines 53-105). RP-tagged comps fail every filter and the engine falls through to the default raw branch, which selects zero comps because `gradeType !== 'raw'` for the entire pool. The downstream blend collapses to bullion-spot-premium / silver melt.
- **Impact**: Every coin with a Reverse Proof Terapeak dataset returns wrong FMV. Visible damage: 2023 RP Morgan ($56 vs ~$300-900 real). All 2024 RP Eagle, 2013-W RP Buffalo, etc. likely affected; pricing-health top-100 only caught the Morgan because it appeared in the top-comp-count slate.
- **Why measurement-first missed it**: The PR #114 8-coin slate measured **pool contamination** (RP comps appearing in regular Proof queries -- now 0%). It did NOT measure **FMV plausibility** for RP-intent queries. The contamination measurement was passing while the actual FMV was collapsing silently.
- **Proposed fix**:
  1. Pass `isReverseProof` (or normalized `finish`) from routes (`priceRoute.js`, `pricingBatchRoute.js`, `coinHistoryRoute.js`) into `valuationService.evaluate(opts)`.
  2. In `valuationService.js`, after line 43, add:
     ```js
     const wantsReverseProof = !!(opts.isReverseProof) ||
       /reverse[\s-]*proof/i.test(String(opts.finish || ''));
     const usRevProof = usCompsAll.filter(c => c.gradeType === 'reverse-proof');
     const glRevProof = glCompsAll.filter(c => c.gradeType === 'reverse-proof');
     ```
  3. Insert a `wantsReverseProof` branch BEFORE the `wantsProof` branch (lines 55-67) that mirrors the proof pool's "never mix in non-RP comps; flag lowData when thin; explanation when comps excluded" pattern.
  4. Update `usedPool` telemetry at line 432 to include `'reverse-proof'`.
- **Test plan**:
  - Add pricing-health assertion: any coin with `expected.finish='Reverse Proof'` and >=10 Terapeak rows must produce non-null FMV with confidence > 30 (or `lowData=true` flag must be set explicitly, not collapsed to raw).
  - Unit test in `__tests__/valuationService.test.js`: when `opts.isReverseProof=true` and `usCompsAll` has only `gradeType='reverse-proof'` comps, FMV is computed from those comps (not zero).
  - Regression test in `__tests__/valuationService.test.js`: when `opts.isReverseProof=true` but `usCompsAll` is empty for that gradeType, return explicit "no RP comps" explanation rather than falling through to raw.
- **Files**: `src/services/valuationService.js` (primary), `src/routes/priceRoute.js`, `src/routes/pricingBatchRoute.js`, `src/routes/coinHistoryRoute.js`, `src/services/bulkEvaluateService.js` (pass `isReverseProof` through), tests.
- **Related**: PR #114 (introduced the regression), #244 (telemetry fix that made the silent drops visible elsewhere but not this one), #176 (pool fallback patterns to mirror), #256 (auto-extend lookback -- should be implemented ON TOP of this fix, not instead of it).
- **Note on numbering**: This entry uses the new per-machine W/H suffix convention (see #264W). PR #118 from the other machine claimed the bare number #260; this entry coexists as #260W under the new convention.
- **Status (2026-06-17 -- bookkeeping flip)**: Code fix shipped 2026-06-04 in PR #126 (commit `5da13f0` -- "fix(#260W): add reverse-proof pool selector to valuationService"). Backlog entry was not flipped at the time. Verified in `src/services/valuationService.js#L41-L77` (intent detection, `wantsReverseProof` branch, `usRevProof` filter) and `#L456-L470` (`reverseProofCount` telemetry). Detected during #262W investigation; flipped to DONE in a separate doc-only PR.

---

## Scraper Launcher + Meta Sync (June 2026)

### #257. Documentation: cpf-go launcher + terapeak-meta sync [P3 -- DOCS] -- DONE 2026-06-04
- **Scope**: README.md scripts table + Admin endpoints table + "Recent Changes" entries for #258/#259; docs/ARCHITECTURE.md scripts tree + Persistence tiers section (added 4th tier); docs/runbooks/local-scraper-wsl2.md auto-sync callout.
- **PR**: #116 (`feat/255-docs-cpf-go-meta-sync`).
- **Why a separate ticket**: the two underlying work tickets (#258/#259) shipped first with misnumbered commit subjects. This ticket exists so the documentation update itself has a backlog reference.

### #258. WSL scraper launcher (`scripts/cpf-go`) [P2 -- OPERATIONS] -- DONE 2026-06-04
- **Merge commit**: `baf530c` -- subject reads `#252 add scripts/cpf-go launcher + WSL runbook updates (#110)`. The `#252` reference in the subject is a misnumbering -- that slot was already taken on `main` by "Bullion Strike-Pool Split Misclassifies Graded Bullion as Off-Pool [P1]" (unrelated, OPEN). Canonical backlog ticket = **#258**.
- **What shipped**: `scripts/cpf-go` one-command bootstrap + run wrapper for the WSL/Surface scraper path (apt prereqs -> repo clone/pull -> Python venv + Playwright Chromium -> `npm ci` -> env sanity -> optional interactive cookie refresh -> exec/loop `./surface --skip-probe`); `.gitattributes` LF enforcement for `*.sh` and `scripts/cpf-go` (CRLF would crash the freshness loop with `Unknown argument:`); runbook updates in `docs/runbooks/local-scraper-wsl2.md` ("Fast path" section with flag tables and operational guardrails).
- **Flags consumed by `cpf-go`**: `--no-login`, `--loop`, `--pause-between=SEC` (default 300). All other flags forwarded to `./surface`.

### #259. Remote-scraper terapeak-meta sync [P1 -- OPERATIONS/DATA-INTEGRITY] -- DONE 2026-06-04
- **Merge commit**: `53eba23` -- subject reads `#253 sync terapeak-meta from Azure before freshness report (#113)`. The `#253` reference is a misnumbering -- that slot was already taken on `main` by "Malformed Dataset Keys Produce Nonsensical FMVs [P2]" (unrelated, OPEN). Canonical backlog ticket = **#259**.
- **Root cause**: `data/terapeak-meta.json` is the freshness classifier's only input but its only writer (`saveMetaSidecar()` in `src/services/terapeakService.js`) runs server-side. Remote scrapers using `UPLOAD_MODE=api` POST CSVs to Azure for ingest, so their on-disk sidecar is git-frozen and `generate-freshness-report.js` keeps re-targeting the same coins forever -- the loop appears to run at zero efficiency.
- **What shipped**: new admin endpoint `GET /api/admin/terapeak-meta` in `src/routes/adminRoute.js` (streams sidecar with `X-Meta-Mtime` + `X-Meta-Bytes` headers, `Cache-Control: no-store`, requires `ADMIN_API_KEY` via `requireAdminOrKey`); `sync_meta_from_app()` in `scripts/run-surface-freshness-loop.sh` runs before `generate-freshness-report.js` on every pass (curl + JSON validation + atomic `mv -f`); failure modes log `[warn]` and proceed -- never crashes the loop; 4 new tests in `__tests__/adminRoute.test.js`.

### #260. Windows-side terapeak-meta sync (`scripts/sync-terapeak-meta.js`) [P1 -- OPERATIONS/DATA-INTEGRITY] -- DONE 2026-06-04
- **Discovered**: same-day investigation of "why didn't the freshness report move after running cpf-go all day". The #259 fix only covers the remote scraper box -- it pulls Azure -> WSL before each freshness report on that machine. The Windows developer workstation has no such hook, so `node scripts/generate-freshness-report.js` on Windows keeps reading a git-frozen `data/terapeak-meta.json` while the scraper happily updates Azure. Evidence: WSL `terapeak-meta.json` mtime 2026-06-04 14:31 with 268 entries stamped `page1At` today; Windows `terapeak-meta.json` mtime 2026-06-04 13:26 with zero entries from today. Manual `curl /api/admin/terapeak-meta` -> overwrite confirmed the gap was data-flow, not logic.
- **What shipped**:
  - `scripts/sync-terapeak-meta.js` -- Node script using built-in `https` (no new deps). Loads `APP_URL` + `ADMIN_API_KEY` from `.env` or environment; fetches `GET /api/admin/terapeak-meta` with `x-api-key`; validates JSON; backs up existing file to `data/archive/terapeak-meta.before-azure-sync-<ISO>.json` (skippable with `--no-backup`); atomic write via tmp + rename. Exit codes: 0 ok / 1 config / 2 network. Flags: `--check` (report delta, don't write), `--no-backup`, `--quiet`.
  - `package.json` scripts: `npm run sync:meta` -> standalone sync; `npm run freshness` -> sync then regenerate report (the canonical Windows-side workflow now).
  - `.env.example` -- adds documented `APP_URL` + `ADMIN_API_KEY` entries with comment block explaining the freshness flow.
- **Validation**: ran end-to-end against live Azure (5,094 entries / 3.19 MB pulled, JSON validated, atomic write succeeded). `--check` mode correctly reported `+0 bytes, +0 entries` after a baseline sync. Backup path tested separately (works on native Windows; WSL->Windows mount EPERM is a known cross-FS quirk that does not affect the Windows-native path).
- **Operational note**: this is the second leg of the meta-sync triangle. Triangle is now closed:
  - WSL scraper POSTs CSVs -> Azure (via `UPLOAD_MODE=api`)
  - Azure -> WSL pulled by `sync_meta_from_app()` before each freshness report (#259)
  - Azure -> Windows pulled by `npm run sync:meta` on demand (#260)
- **Follow-up candidate (not blocking)**: integrate sync into `generate-freshness-report.js` itself as an opt-in flag (e.g. `--sync-from APP_URL`), so the report is always honest by default on any machine. Track separately if/when raised.

---

### #270W. Recover raw-bullion comp signal post-#186 [P2 -- DATA-QUALITY] -- PARTIAL 2026-07-29 (OPTIONS #1 AND #4 DONE)

> **2026-06-30 priority change:** The P1 safety case (raw + graded pool pollution risk) was closed by PR #186 (Option #4 -- honest insufficient-comps return, merge SHA `faa852f`). The strict-isolation guarantees in the Hard Constraints below are now enforced by code and tests; thin raw pools return `fmvCore: null` instead of leaking graded comps. Remaining work (Options #1, #2, #3, #5) is comp-recovery -- recovering signal from sparse raw-bullion pools through adaptive lookback, better scraper seeding, two-pool surfacing, or per-pool gate tuning. That's data-quality improvement, not safety, so demoted P1 -> P2.

> **2026-07-29 status correction:** Option #1 also shipped in PR #188 (`cb38e45`, merge `eb464d90`) with a pool-preserving 180/365/730-day Terapeak ladder and per-tier diagnostics. Remaining work is Options #2, #3, and #5 only. The supplemented/API path telemetry mismatch discovered after Option #1 is tracked separately in #275W.

**Context:** Replaces the reverted #252. The original symptom is real and still on the table: the 2026-06-04 Maple pricing-health run had 9/13 RED rows on 1oz Gold Maple Leaf datasets, with `prefilterStrikeSplit` as the top drop bucket (1-45 comps per dataset, worst case 2025 Maple Leaf at 164 gathered / 3 survived / 98.2% attrition). PR #154 attempted to fix this by merging the `graded` and `raw` pools for >=1oz bullion. That approach was reverted on 2026-06-23 because it violates the pool-isolation contract in `docs/memory/numismatic-terminology.md` -- raw, graded, and proof are three distinct pools as observed by `classifyGradeType()`, and modern bullion series still contain scarce dates / varieties / first-year issues where the cross-pool dispersion is wide enough to make a blended FMV wrong for both pools.

**Hard constraints (mandatory for any candidate solution):**
1. MUST NOT merge raw + graded comps into a single FMV.
2. MUST NOT merge raw + proof or graded + proof.
3. MUST NOT merge reverse-proof into any other pool.
4. Any computed FMV is attributed to exactly ONE pool; multi-pool reporting requires side-by-side surfacing, not blending.
5. Any PR touching `classifyGradeType`, the `applyFilters` pool gates, or the `prefilterStrikeSplit` block in `src/services/ebayService.js` must cite `docs/memory/numismatic-terminology.md` in the PR body and explain which pool boundary is being crossed and why.

**Options to evaluate (final scope deferred -- user will decide):**

1. **Adaptive lookback for sparse raw-bullion comps.** Today the Terapeak window is fixed. When the raw pool returns fewer than `usMinComps` after strike-split, extend the lookback 120d -> 180d -> 365d on the raw pool only. Pros: simple, deterministic, doesn't touch pool boundaries, leverages the existing freshness pipeline. Cons: only works if older raw comps exist in the dataset; for newly-issued bullion years there may be no fix.

2. **Better Terapeak seeding for raw bullion.** The scraper today seeds queries that bias toward graded inventory (PCGS/NGC URLs tend to surface slabbed comps). Add a raw-bullion seed pass per series (Gold Maple, Gold Eagle, Krugerrand, Britannia, Panda, Libertad) that explicitly excludes `condition=2000` and targets BU / .9999 / Mint / Tube listings. Pros: structural fix at the data layer, no logic change in `ebayService.js`. Cons: requires scraper changes + a refresh cycle before benefit shows up in FMV. Cross-reference: #253 Track B proposes a canonical-weight whitelist in `data/constants.js`; the seeder here must use the same source of truth (do not duplicate the whitelist).

3. **Two-pool FMV surfacing.** Return BOTH `fmvRaw` and `fmvSlab` side-by-side when both pools have enough comps -- as two distinct numbers, never blended. Frontend renders both. The "primary FMV" defaults to the pool inferred from the query (no slab grade -> raw; explicit grade -> slab). Pros: pool-preserving, lets the operator see both numbers directly, fixes the operator-confusion problem that #252 was trying to paper over. Cons: schema change in response, UI work in `/api/price` consumers, conventions for how to display the secondary pool. Concrete precedent (needs verification before implementation): published price guides for bullion typically separate raw spot-plus-spread from certified-condition pricing -- confirm with the Greysheet / CDN-Bid API contract during scoping.

4. **Honest "insufficient comps" return.** When the raw pool is empty after strike-split AND adaptive lookback fails, return `fmvCore: null` + `confidence: 'unreliable'` + `lowData: true` + `dataSource: 'metal-only'`. Force callers to render the gap instead of fabricating a number. Pros: trivial to implement, no pool boundary crossed, no false confidence in thin data. Cons: rolls some current "GREEN with 1-3 comps" rows back to "honest YELLOW" -- this is a feature, not a bug, but it will change pricing-health output.

5. **Looser deny-list / relevance gates on the raw pool specifically.** Audit `applyFilters` to see whether some raw-bullion comps are being dropped by overly-aggressive deny-list / weight-tolerance / spread gates that are appropriate for numismatic series but too tight for liquid bullion. Tighten or loosen per-pool. Pros: keeps the strict pool split but recovers signal from comps that should have passed. Cons: more nuanced; needs a per-pool config and per-series exception list; risk of regressing other categories if not careful.

**Recommended sequence (subject to user approval):**
- Land #4 first (low risk, immediate honesty win).
- Then #1 (adaptive lookback) -- biggest impact for the smallest surface area, no boundary crossed.
- Then evaluate #2 vs #3 based on how much raw signal still remains after the first two.
- #5 is an audit-then-fix; queue it after the first two if pricing-health still RED.

**Shipped:**

| Option | PR | Merge SHA | Date | Notes |
|---|---|---|---|---|
| #1 -- Adaptive lookback for sparse raw bullion | #188 | `eb464d90` | 2026-06-24 | Pool-preserving 180/365/730-day Terapeak ladder with `candidatesPerTier` diagnostics. Supplemented-path parity remains #275W. |
| #4 -- Honest insufficient-comps return | #186 | `faa852f` | 2026-06-23 | M-tier. Default raw-intent branch now uses strict raw pool (`usComps = usRaw`, no fallback to `usCompsAll`). When raw pool is empty -> `fmvCore: null`, `lowData: true`, `dataSource.label: 'metal-only'`. Null-FMV early return made schema-compliant (emits `dataSource` + `gradePool` telemetry). 7 new pool-isolation tests in `computeValuation.test.js`; 1 existing test (`'no-signal contract: RP comps...'`) updated from defending old violating behavior to defending strict isolation. `valuationInvariants` fixtures threaded with `userGrade`/`opts` intent flags. `@numismatic-audit` Step 5b: PASS. Deep review: GREEN, 0 findings. Discovered the analogous violation in the wantsGraded branch (L120) -- see #272W. |

Options #2, #3, and #5 remain OPEN.

**Acceptance criteria (any candidate fix):**
- 2026-06-04 Maple + Eagle pricing-health re-run: <= 1 RED row on Gold 1oz datasets (down from 9).
- No graded comps appear in any reported raw FMV pool (`result.us.comps` are all `gradeType === 'raw'` when target was raw).
- No proof / reverse-proof comps appear in raw or graded pools (no regression of the existing pool isolation).
- The "primary FMV" returned for a query without an explicit slab grade is computed from raw comps only (or returned as null with `confidence: 'unreliable'` if raw pool is empty).
- New unit tests in `__tests__/ebayFetchSoldComps.test.js` for whichever option(s) ship: each must include a "graded comps do not leak into raw FMV" assertion and a "proof comps do not leak into raw or graded FMV" assertion.

**Files (anticipated, depending on option chosen):** `src/services/ebayService.js` (raw-pool lookback / pool-isolation guards), `src/services/valuationService.js` (honest insufficient-comps return), `src/services/terapeakService.js` (seeding for option 2), `schemas/priceResponse.schema.js` (two-pool surfacing for option 3), `__tests__/ebayFetchSoldComps.test.js`, `__tests__/computeValuation.test.js`, BACKLOG follow-ups.

**Forbidden anti-patterns (record of the 2026-06-18 to 2026-06-23 pollution event):** pool merging in any form, treating slabbed bullion as equivalent to raw bullion in a single FMV stream, using `prefilterStrikeSplit` count as a success metric (it is a correct rejection counter -- a high value is a sparse-pool signal, not a bug to "fix" by widening the gate).

**Cross-reference:** `docs/memory/numismatic-terminology.md` (canonical pool-isolation rule -- contains the full mandatory contract), original symptom in #252 (reverted), related work in #253 / #260W / #244.

---

### #271W. Documentation, agent, and skill gaps from INC-013 audit [P2 -- AGENT-HARDENING] -- CLOSED 2026-06-23

**Closed by:** 7 sub-PRs landed on `main` between 2026-06-23 commits `c8ca857` (PR #178) and `3825b2f` (PR #184 merge). All 19 findings (F1-F19) addressed; F14 and F17 verified already-done in PR #184 (citations in PR body). Constituent PRs:

| PR | Findings | Merge SHA |
|---|---|---|
| #178 | F1 | `c8ca857` |
| #179 | F2 + F3 | `108a86e` |
| #180 | F10 + F11 + F12 | `6d6884c` |
| #181 | F4 + F5 + F16 | `90ac351` |
| #182 | F6 + F9 | `e5cec9a` |
| #183 | F7 + F8 | `5dbc9ed` |
| #184 | F13 + F14 + F15 + F17 + F18 + F19 | `3825b2f` |

WASTE-LEDGER `INC-013` row already documents full remediation. No dangling cross-references to `pool-isolation-rule.md` remain post-cleanup (re-verified under F1 / PR #178).

**Context:** Post-INC-013 audit (see `docs/WASTE-LEDGER.md`) surfaced 19 numbered findings (F1-F19) across documentation, agent definitions, and the skills inventory. INC-013 happened despite the relevant memory doc (`docs/memory/numismatic-terminology.md`) existing -- because the agent never read it, the deep reviewer never read it, and the SKILL that wraps the domain didn't contain the mandatory contract. Closing the foot-guns requires changes in 4 surfaces: skills directory, agent definitions, onboarding procedure, and template/process docs.

**Findings (closed under this umbrella):**

| # | Sev | Area | Sub-PR |
|---|---|---|---|
| F1 | S1 | Doc | THIS PR -- strip dangling `/memories/repo/pool-isolation-rule.md` refs from 3 docs + correct WASTE-LEDGER INC-013 entry |
| F2 | S1 | Skill | Sub-PR -- expand `.github/skills/numismatics/SKILL.md` with MANDATORY pool-isolation contract + applyFilters audit |
| F3 | S1 | Agent | Sub-PR (with F2) -- add Step 5b pool-isolation gate check to `.github/agents/numismatic-audit.agent.md` |
| F4 | S2 | Agent | Sub-PR -- `.github/agents/code-reviewer.approval-gated.agent.md` gains Step 3b Domain Context Load; code-review SKILL gains 8th category Domain Correctness |
| F5 | S2 | Agent | Sub-PR (with F4) -- `.github/agents/pre-commit-reviewer.agent.md` Data Model Sync gains row for `classifyGradeType` / `applyFilters` -> trigger `@numismatic-audit` + `numismatic-terminology.md` |
| F6 | S2 | Process | Sub-PR -- create `.github/skills/workflow/SKILL.md` (canonical PR workflow), shrink `/memories/operating-rules.md` to a pointer, add explicit "Never commit directly to `main`" to `CONTRIBUTING.md` |
| F7 | S2 | Skill | Sub-PR -- create `.github/skills/valuation/SKILL.md` (FMV, confidence, buy/sell, pool routing) |
| F8 | S2 | Skill | Sub-PR (with F7) -- create `.github/skills/comp-data/SKILL.md` (eBay cascade, scoring, attrition, Terapeak quota/format) |
| F9 | S2 | Skill | Sub-PR (with F6) -- create `.github/skills/process-discipline/SKILL.md` with hot-file -> INC mapping and WASTE-LEDGER author guide |
| F10 | S3 | Onboard | Sub-PR -- promote `numismatic-terminology.md` to Phase 1 priority #3 |
| F11 | S3 | Onboard | Sub-PR (with F10) -- add "Hard Rules" section to Readiness Report template |
| F12 | S3 | Onboard | Sub-PR (with F10) -- add WASTE-LEDGER (last 5 INC) to Phase 2 read list |
| F13 | S3 | Doc | Cleanup batch -- update `.github/prompts/onboard.prompt.md` to point to `docs/memory/` (was stale `/memories/repo/`) |
| F14 | S3 | Memory | Cleanup batch -- add MIGRATED banners or retire `/memories/repo/coin-price-agent-overview.md` and `future-edits.md` |
| F15 | S3 | Template | Cleanup batch -- add Review Gates section to `.github/pull_request_template.md` |
| F16 | S3 | Doc | Sub-PR (with F4) -- add JSDoc header banners to key services pointing to governing memory doc(s) + skill(s) |
| F17 | S4 | Doc | Cleanup batch -- skills inventory drift in `docs/memory/agents-and-prompts.md` |
| F18 | S4 | Doc | Cleanup batch -- create agent-loading-order doc |
| F19 | S4 | Doc | Cleanup batch -- update "All 40 suites" stale count in pre-commit reviewer |

**Sequencing (per operating-rules tiered execution):**
1. F1 + this umbrella entry (THIS PR -- XS, pre-commit only)
2. F2 + F3 (M, full review)
3. F10 + F11 + F12 (M, full review)
4. F4 + F5 + F16 (M, full review)
5. F6 + F9 + workflow skill + process-discipline skill (M, full review)
6. F7 + F8 (M, full review)
7. F13 + F14 + F15 + F17 + F18 + F19 cleanup batch (XS, pre-commit only)

**Cross-reference:** `docs/WASTE-LEDGER.md` INC-013, audit report in session a9bc389e (chat transcript).

**Acceptance criteria:** all 19 findings marked closed in the table above (sub-PR column populated), and no dangling cross-references remain from doc-to-doc or doc-to-skill (re-grep `pool-isolation-rule.md` and other unresolved citations after the cleanup batch lands).

---

### #272W. Latent pool-isolation violation in `wantsGraded` branch of `computeValuation` [P1 -- DATA-QUALITY] -- DONE 2026-06-24 (PR #197)

**Discovered while implementing:** #270W Option #4 (PR #186, merge `faa852f`, 2026-06-23). While reading `src/services/valuationService.js` to fix the analogous violation in the default raw-intent branch, the same anti-pattern was found in the `wantsGraded` branch and documented inline at lines 151-156 of that file. It was kept out of scope for #186 per scope discipline.

**Problem:** `src/services/valuationService.js` line ~120 (current `main`, post-`faa852f`):

```javascript
} else if (wantsGraded) {
  usComps = usGraded.length >= 3 ? usGraded : usCompsAll;  // SILENT POOL MERGE
  glComps = glGraded.length >= 3 ? glGraded : glCompsAll;  // SILENT POOL MERGE
  ...
}
```

When the user explicitly asks for a graded coin (via `userGrade`) but the graded pool is thin (< 3 comps), the engine silently falls back to `usCompsAll` -- which **merges raw + proof + reverse-proof comps into the graded FMV**. This is the exact same family of violation that #186 (#270W Option #4) just fixed for the raw branch, and the same family as INC-013 (reverted PR #154, `docs/WASTE-LEDGER.md`).

**Concrete failure mode:** A query for a graded scarce-date Morgan dollar (e.g. 1893-S MS-65) where only 1-2 true MS-65 slabs sold recently would silently anchor on raw circulated comps + proof issues -- producing an FMV that is wildly low (raw dilution) AND falsely represented as a "graded" FMV.

**Hard constraints (same MANDATORY pool-isolation contract as #270W):**
1. MUST NOT merge graded + raw comps into a single FMV.
2. MUST NOT merge graded + proof, graded + reverse-proof, or any cross-pool blend.
3. Any computed graded FMV is attributed to exactly ONE pool.
4. Cite `docs/memory/numismatic-terminology.md` MANDATORY: Pool-Isolation Contract in the fix PR body.

**Proposed fix (mirror of #270W Option #4):** Make the graded pool strict:

```javascript
} else if (wantsGraded) {
  usComps = usGraded;  // STRICT -- no fallback
  glComps = glGraded;  // STRICT -- no fallback
  // Honest explanation messages depending on graded pool size:
  //  - >= 3 graded with non-graded available: "Using N graded comps (M excluded -- pool isolation)"
  //  - 1-2 graded: "thin graded pool" warning
  //  - 0 graded: "no graded comps; non-graded excluded to preserve pool isolation; graded FMV cannot be derived from comps"
  ...
}
```

When the graded pool is empty AND the engine cannot otherwise produce a graded FMV (no PCGS guide, no Greysheet bid), the path naturally falls through to the existing null-FMV early return (which #186 already made schema-compliant with `dataSource.label: 'metal-only'` and `gradePool` telemetry).

**Open questions for scoping (user decision before implementation):**
1. **Threshold:** mirror #270W Option #4 and trigger strict only when `usGraded === 0`, OR be more aggressive (any time `usGraded < 3`)? #270W chose the conservative path (only when 0); this is consistent.
2. **PCGS-guide-only graded FMV:** when graded pool is empty but PCGS price guide for the exact grade exists, should the engine compute graded FMV from the guide alone (with downgraded confidence + label `'guide-only'`), or honest null? PCGS guide is grade-specific so it does NOT cross pools; this is an honest input. Recommend allowing guide-only FMV with a new `dataSource.label` value (`'guide-only'`).
3. **Greysheet handling:** Greysheet bid is also grade-specific (CDN Bid sheet) -- same as PCGS guide, doesn't cross pools. Same recommendation.

**Acceptance criteria:**
- `src/services/valuationService.js:120` (or wherever the wantsGraded branch is after the fix) uses `usComps = usGraded` strictly with no fallback to non-graded pool.
- New tests in `__tests__/computeValuation.test.js` mirroring the 7 added by #186 for the raw branch:
  - acceptance: raw comps DO NOT leak into graded FMV when graded pool empty
  - acceptance: proof comps DO NOT leak into graded FMV when graded pool empty
  - acceptance: 2 graded + 5 raw comps -- strict graded pool, NO merge to mixed
  - acceptance: 3 graded + 5 raw comps -- graded-only with exclusion telemetry
  - (if guide-only path is added) acceptance: PCGS guide for matching grade produces FMV with `dataSource.label: 'guide-only'`
  - acceptance: null-FMV early return path still emits schema-compliant shape
  - cross-pool isolation regression guard for the unchanged proof / reverse-proof branches
- `@numismatic-audit` Step 5b: PASS.
- All callers of `computeValuation` continue to null-coalesce `fmvCore` (already verified during #186: `routes/priceRoute.js:544`, `routes/pricingBatchRoute.js:285`, `services/bulkEvaluateService.js:257`).
- Existing test at `__tests__/computeValuation.test.js:514` (`'falls back to all comps when preferred pool too small'`) -- this test currently defends the violating behavior and must be updated or deleted in the fix PR (same pattern as #186 did for the `'no-signal contract: RP comps'` test).

**Files (anticipated):** `src/services/valuationService.js` (wantsGraded branch only), `__tests__/computeValuation.test.js` (new tests + update `'falls back to all comps when preferred pool too small'`), `__tests__/valuationInvariants.test.js` (verify fixtures still pass with strict graded pool -- should be no change since fixtures already pass `userGrade` post-#186).

**Tier:** M (touches valuationService.js pool selection -- hot file, INC-013 family; full review required including `@numismatic-audit` Step 5b and deep review per `.github/skills/workflow/SKILL.md`).

**Cross-reference:** `docs/memory/numismatic-terminology.md` MANDATORY: Pool-Isolation Contract; `docs/WASTE-LEDGER.md` INC-013; #270W (parent umbrella -- this is the graded-branch counterpart of Option #4); PR #186 (commit `4c0fc60`, merge `faa852f`) inline comment at `valuationService.js:151-156` recording the discovery context.

**Shipped:**

| Change | Detail |
|---|---|
| Strict graded pool (D1) | `usComps = usGraded` always, no count threshold. Matches proof / RP branch semantics. |
| #176 V2 swap tightened (D2) | graded->raw swap now only fires when `gradedSold === 0` AND `rawSold >= 10` AND no PCGS guide AND no Greysheet. Last-resort fallback for the residual case where no grade-specific signal exists. Telemetry preserved: `poolFallback: true`, `usedPool: 'raw (fallback)'`, -10 confidence penalty. |
| Strict global pool inside V2 (D3) | `glComps = glRaw` when V2 fires (no `glCompsAll` fallback). |
| New `'guide-only'` `dataSource.label` (D4, D5) | Distinguishes "0 comps, FMV from grade-specific PCGS guide / Greysheet" from existing `'metal-only'` (0 comps, FMV from spot / bullion Greysheet math). Refined `metalOnly` derivation to check the FMV method. |
| Test inventory (D6) | `__tests__/computeValuation.test.js`: `'falls back to all comps when preferred pool too small'` test FLIPPED to assert strict pool; 8 new pool-isolation tests added (raw / proof / RP non-leak, 2+5 thin pool, 3+5 graded-only, guide-only label, null-FMV schema-compliance, V2 last-resort trigger, V2 guide-signal guard, proof-branch regression guard); 1 unrelated PCGS-verified test patched to supply graded comps under the new strict semantics. Cross-suite: `__tests__/metalMismatchFilter.test.js` `buildComps` helper sets `gradeType: 'graded'`; `__tests__/errorPaths.test.js` `'graded query with all raw comps'` test FLIPPED to assert honest null FMV. |
| Tier (D7) | M -- pre-commit reviewer + deep review + `@numismatic-audit` Step 5b. |

**Files changed (PR #197):**
- `src/services/valuationService.js` -- wantsGraded branch rewritten strict; `metalOnly` / `guideOnly` derivation and `dataSource.label` expression refined; stale out-of-scope comment in default raw branch updated.
- `__tests__/computeValuation.test.js` -- 1 flipped + 8 new tests + 1 unrelated verified-PCGS test patched.
- `__tests__/metalMismatchFilter.test.js` -- `buildComps` helper updated.
- `__tests__/errorPaths.test.js` -- 1 flipped test.
- `docs/BACKLOG.md` -- this status flip.

**Test results:** 4097/4097 pass (baseline 4087; +10 net new tests, 6 modified). 136 suites. ~100s.

---

### #273W. First-class intent + strict pool isolation for `colorized`, `antiqued`, `gilded`, `burnished`, `high-relief` variant families [P2 -- DATA-QUALITY] -- DONE 2026-08-11

**Completion (2026-08-11):** Added canonical positive intent for all five specialty families, strict same-family hard filtering, and generalized mint-issued/aftermarket scoring before top-K selection. Colorized intent no longer admits plain BU. Finish parsing/canonicalization now covers colorized, gilded, antiqued, burnished, and high relief. Terapeak orchestration tests prove requested raw-family comps survive while plain BU, graded, proof, and wrong-family comps are excluded; valuation coverage verifies the isolated antiqued pool produces the expected premium FMV. The mandatory pool-isolation contract is documented in `docs/memory/numismatic-terminology.md`.

**Discovered while:** post-#270W Option #1 (PR #188, branch `feat/270W-option-1-tiered-lookback`) pricing-health investigation. After running 75 health queries (25 Panda / 25 Libertad / 25 Morgan) and validating the "pool routing dominates dropout" thesis, drill-down on `variantMismatch` rejections for the two highest-variant-share libertads (2023 Mexican Silver Libertad, 2018 Mexico 1 oz Silver Libertad) found:
- 2023 Libertad: 25/25 rejections were aftermarket painted/gilded/antiqued novelties -- ALL CORRECT.
- 2018 Libertad: 22/23 rejections were the **official Banco de Mexico Antiqued Finish Libertad** (mintage ~40,000), prices cluster $300-$400. A real, mint-issued, marketable variant with its own price level -- NOT aftermarket noise.

The variant filter correctly excludes these from the raw BU pool. But the system has NO PATH to compute FMV for a query that asks for them (e.g. "2018 Mexico Libertad Antiqued Finish"), because the only positive-intent variant families that exist are `colorized` (mixed with plain BU -- see below) and `proof` / `reverse-proof` (full strike-split pools). The families `antiqued`, `gilded`, `burnished`, `high-relief` exist in `detectVariantFamilies` (`src/services/ebayService.js` L207) but only as **rejection criteria** -- there is no `queryWantsAntiqued` / `queryWantsBurnished` / `queryWantsGilded` / `queryWantsHighRelief` helper, and no routing branch.

Additionally, the existing `wantsColorized` branch (L1199-1209) keeps `colorized OR plain BU` -- mixing the two pools into one FMV. This is the same family of violation as INC-013 (cross-pool contamination, `docs/WASTE-LEDGER.md`) in the opposite direction: instead of mixing graded into raw, it mixes colorized into raw. Fixed in the same ticket for consistency (shared code location, shared principle, shared review cost).

**Problem:**

`src/services/ebayService.js` variant hard-filter at L1183-1209 has two branches today:

```javascript
const wantsColorizedHF = queryWantsColorized(expected);
const wantsProofHF     = queryWantsProof(expected);
if (!wantsColorizedHF) {
  // DEFAULT: reject any title with a non-privy variant family (unless proof+wantsProof)
  ...
} else {
  // COLORIZED BRANCH: keep colorized OR plain BU (VIOLATES pool isolation)
  ...
}
```

Gaps:
1. No intent helpers for antiqued, burnished, gilded, high-relief.
2. No routing branch for any of those four families.
3. Existing colorized branch mixes colorized + plain BU into one FMV (pool-isolation violation).
4. No mint-vs-aftermarket scoring for the four new families (parallel to existing `colorizedMintSignal` at L222).

**Concrete failure modes:**

*Antiqued (worked example: 2018 Mexico Libertad Antiqued Finish):*
- 22 antiqued comps in `cache/terapeak_sold.json` key `1oz 2018 libertad mexican silver`, all `gradeType=raw`, prices $300-$400.
- User queries `"2018 Mexico 1 oz Silver Libertad Antiqued Finish"`.
- Strike-split routes all 22 to raw pool (correct -- they're not slabbed/proof).
- Variant hard filter: `wantsColorized=false`, `wantsProof=false`, no `wantsAntiqued` helper -> default reject -> all 22 dropped as `variantMismatch`.
- FMV falls through to plain raw BU pool (~$120) or returns thin-comp null FMV.
- User receives WRONG FMV ($120 vs market $350) or no FMV at all.

*Colorized (existing branch violation):*
- User queries `"2001 Chinese Silver Panda Colorized"` (Banco-issued Colored Obverse Panda, market ~$80-$170).
- 30 colorized comps in dataset, all `gradeType=raw`, prices $59-$250.
- Plain raw 2001 Panda BU comps in same pool, prices ~$30-$70.
- Current branch keeps BOTH -> blended FMV ~$60 (wrong: dilutes the colorized premium with plain BU).
- Correct behavior: STRICT colorized-only -> FMV ~$100 (median of colorized comps).

*Burnished (American Silver Eagle):* 2006-W onward burnished ASE has its own collector market (mintage 470k-yr vs millions for plain BU) and trades at ~2x plain BU. Current system has no path.

*High-Relief (2009 UHR American Gold Eagle):* UHR commands ~$500-$1000 premium over standard AGE; high-relief American Liberty 2017 similar. No path today.

**Hard constraints (MANDATORY pool-isolation contract):**
1. MUST NOT merge `colorized` comps with plain raw BU comps when serving a colorized query (tightens existing branch).
2. MUST NOT merge `antiqued` / `burnished` / `gilded` / `highRelief` with plain raw BU when serving their respective queries.
3. When the requested family pool is empty AND no guide/sheet covers the variant, return null FMV with `dataSource.label = 'metal-only'` and `gradePool` telemetry (same path as #270W Option #4 / PR #186 raw-pool empty case).
4. Aftermarket comps within a family (negative mintSignal) MUST be filterable out so a `wantsGilded` query does not produce FMV from Day-of-the-Dead Calavera novelties.
5. Cite `docs/memory/numismatic-terminology.md` MANDATORY: Pool-Isolation Contract in the fix PR body.

**Proposed fix (single unified change):**

Stage 1 -- add four new positive-intent helpers (parity with `queryWantsColorized`):

```javascript
function queryWantsAntiqued(expected) {
  const raw = (expected?._rawQuery || '').toLowerCase();
  const label = (expected?.label || '').toLowerCase();
  const finish = (expected?.finish || '').toLowerCase();
  return /\bantique[d]?\b/.test(raw)
    || label === 'antiqued' || finish === 'antiqued' || finish === 'antique finish';
}
function queryWantsBurnished(expected)  { /* same shape, tokens: 'burnished' */ }
function queryWantsGilded(expected)     { /* same shape, tokens: 'gilded','gilt','gold plated' */ }
function queryWantsHighRelief(expected) { /* same shape, tokens: 'high relief','uhr','ultra high relief' */ }
```

Stage 2 -- unify the variant hard filter into ONE branch with a `targetFamily` switch (replaces L1183-1209):

```javascript
const wantsProofHF      = queryWantsProof(expected);
const wantsColorizedHF  = queryWantsColorized(expected);
const wantsAntiquedHF   = queryWantsAntiqued(expected);
const wantsBurnishedHF  = queryWantsBurnished(expected);
const wantsGildedHF     = queryWantsGilded(expected);
const wantsHighReliefHF = queryWantsHighRelief(expected);

// Precedence (most-specific first): highRelief > antiqued > burnished > gilded > colorized
const targetFamily =
  wantsHighReliefHF ? 'highRelief' :
  wantsAntiquedHF   ? 'antiqued'   :
  wantsBurnishedHF  ? 'burnished'  :
  wantsGildedHF     ? 'gilded'     :
  wantsColorizedHF  ? 'colorized'  : null;

if (targetFamily) {
  // STRICT family-only pool -- DO NOT mix with plain BU.
  removed.variantPoolMismatch = 0;
  kept = kept.filter(c => {
    const fams = detectVariantFamilies(c.title);
    if (fams.has(targetFamily)) {
      // Aftermarket guard: reject if mintSignal < 0 for this family
      const signalFn = MINT_SIGNAL_BY_FAMILY[targetFamily]; // colorizedMintSignal, antiquedMintSignal, etc.
      if (signalFn && signalFn(c.title) < 0) {
        removed.variantPoolMismatch++;
        return false;
      }
      return true;
    }
    removed.variantPoolMismatch++;
    return false;
  });
} else {
  // EXISTING default-reject branch (unchanged): reject any non-privy variant title;
  // allow proof family iff wantsProofHF (unchanged behavior).
  removed.variantMismatch = 0;
  kept = kept.filter(c => {
    const fams = detectVariantFamilies(c.title);
    if (fams.size === 0) return true;
    const onlyPrivy = fams.size === 1 && fams.has('privy');
    if (onlyPrivy) return true;
    const hasProofFamily = fams.has('proof') || fams.has('reverseProof');
    if (wantsProofHF && hasProofFamily) return true;
    removed.variantMismatch++;
    return false;
  });
}
```

Stage 3 -- add mint-vs-aftermarket signal functions for the four new families, parallel to existing `colorizedMintSignal` (L222):

```javascript
const ANTIQUED_MINT_ISSUED_TOKENS = ['banco de mexico','perth mint','royal mint','royal canadian mint','rcm']; // mint-issued antiqued
const ANTIQUED_AFTERMARKET_TOKENS = ['private mint','custom','novelty','aftermarket'];
function antiquedMintSignal(title) { /* +10 mint / -10 aftermarket / 0 unknown */ }
// + burnishedMintSignal, gildedMintSignal, highReliefMintSignal in the same shape
```

Stage 4 -- `coinIntent.js` / `coinMetalProfile.js` updated to parse the new `finish` values (`antiqued`, `burnished`, `gilded`, `high relief`) from query strings and expected blobs so the new intent helpers receive populated `_rawQuery` / `finish` fields.

**Open questions for scoping (user decision before implementation):**

1. **Precedence ordering** (when query mentions two families, e.g. "antiqued + gilded combo"): proposed `highRelief > antiqued > burnished > gilded > colorized` -- most-specific first. Alternative: reject ambiguous queries entirely and ask user to disambiguate. Recommend the precedence approach (simpler, matches `colorized > proof` implicit precedence in current code).

2. **Burnished + graded overlap:** 2006-W and later burnished ASEs commonly appear slabbed (PCGS/NGC MS70). For a `"burnished ASE"` query, should the burnished pool be standalone (only ungraded burnished) or paired with a `wantsBurnishedSlab` modifier? Defer to a follow-up if needed; default behavior: burnished pool = raw burnished only; graded burnished requires explicit `wantsGraded + wantsBurnished` combination.

3. **PCGS / Greysheet guide for variants:** PCGS price guide DOES list 2018 Antiqued Libertad and 2009 UHR AGE. Should empty antiqued/highRelief pool fall back to PCGS guide (with `dataSource.label='guide-only'`)? Recommend YES, consistent with the open question #2 from #272W.

4. **Aftermarket scoring strictness:** colorized aftermarket scoring currently uses tokens like `'novelty'`, `'painted by'`, `'custom'`. Should the four new family-mintSignal functions be similarly strict (always reject `mintSignal < 0`) or lenient (warn-only)? Recommend strict for FMV correctness; tag the rejection as `variantAftermarket` for observability.

**Acceptance criteria:**
- New helpers `queryWantsAntiqued`, `queryWantsBurnished`, `queryWantsGilded`, `queryWantsHighRelief` added to `src/services/ebayService.js` matching the shape of `queryWantsColorized`.
- Variant hard filter at L1183 replaced by the unified `targetFamily` switch above, with documented precedence.
- Existing `wantsColorized` branch tightened from "colorized OR plain BU" to strict "colorized-only" (this is a behavioral change; the test that defends the mixed behavior must be updated -- same pattern as the test update in #186).
- New family-specific mint-vs-aftermarket signal functions (`antiquedMintSignal`, `burnishedMintSignal`, `gildedMintSignal`, `highReliefMintSignal`) parallel to `colorizedMintSignal`.
- `coinIntent.js` / `coinMetalProfile.js` parse the new finish tokens from raw query strings.
- New tests in `__tests__/ebayFetchSoldComps.test.js`:
  - `queryWantsAntiqued: 2018 Antiqued Libertad routes to antiqued-only pool, 22 antiqued comps retained, plain BU rejected`
  - `queryWantsBurnished: 2019-W Burnished ASE retains burnished, rejects plain BU`
  - `queryWantsHighRelief: 2009 UHR AGE retains UHR, rejects standard relief`
  - `queryWantsGilded: aftermarket gilded rejected even on gilded query (mintSignal < 0)`
  - precedence: query with both `antiqued` and `colorized` tokens chooses antiqued per the documented order
  - regression guard: query with no variant intent still rejects all variants (existing default-branch behavior unchanged)
- New tests in `__tests__/computeValuation.test.js`:
  - antiqued pool produces its own FMV, distinct from raw BU FMV for the same year
  - colorized-strict produces higher FMV than the current colorized-mixed behavior (regression-as-fix test pinning the new strict numerics)
  - empty antiqued pool returns null FMV with `dataSource.label='metal-only'` (parity with #270W Option #4 raw-empty case)
- Existing test pinning the old colorized-mixed behavior (if any -- audit `__tests__/ebayFetchSoldComps.test.js` for `wantsColorized` tests that assert plain BU stays) must be updated to defend the new strict behavior. Document the test flip in the PR body, same pattern as the `'no-signal contract: RP comps'` test flip in #186.
- `@numismatic-audit` Step 5b: PASS.
- Deep review per `.github/skills/workflow/SKILL.md`: 0 S1/S2/S3 findings.
- Existing 4087 tests remain green (post-update).

**Files (anticipated):** `src/services/ebayService.js` (intent helpers + unified variant hard filter + four mint-signal fns), `src/utils/coinIntent.js` and/or `src/utils/coinMetalProfile.js` (finish parsing for new tokens), `__tests__/ebayFetchSoldComps.test.js` (new tests + colorized-strict update), `__tests__/computeValuation.test.js` (new FMV tests), `docs/memory/numismatic-terminology.md` (document the new family pools in the pool-isolation contract section).

**Tier:** M (touches `ebayService.js` variant hard filter -- hot path; new intent helpers; new pool semantics with behavioral change to colorized branch; full review required including `@numismatic-audit` Step 5b and deep review per `.github/skills/workflow/SKILL.md`).

**Cross-reference:** `docs/memory/numismatic-terminology.md` MANDATORY: Pool-Isolation Contract; `docs/WASTE-LEDGER.md` INC-013 (same violation family, opposite direction -- the colorized-mixed branch is INC-013-shaped); #270W (sibling -- this is the variant-pool counterpart of the strike-pool work); #272W (sibling -- both apply pool isolation to a previously-mixed branch); PR #188 (#270W Option #1) investigation that surfaced this gap; chat transcript `a9bc389e-48bf-48ba-b577-789b39c918e8`.

---

### #275W. Unify Terapeak lookback telemetry across "alone" and "supplemented" paths [P2 -- TELEMETRY] -- OPEN 2026-06-24

**Discovered while:** post-#270W Option #1 (PR #188, commit `cb38e45`) thin-comp validation probe on 2026-06-24. Probed `/api/price` for 18 curated queries chosen to span > 180 days in the Terapeak cache (so the 180d default window would be thin). Result: 7/18 queries silently extended to 365d but their `ebay.lookback` was missing the `tier`, `source`, `candidatesPerTier`, and `reason` fields. Server log confirmed the path taken: `Terapeak partial: N comps (need 8), supplementing with APIs… / Only N sold comps at 180d, extending lookback…` -- i.e. the **legacy supplemented path**, not the #270W Terapeak ladder.

**Problem:**

`src/services/ebayService.js` has **two** lookback emission sites that disagree:

| Aspect | Path #1 (L1670, "Terapeak alone is enough") | Path #2 (L1910, "Terapeak partial + eBay supplemented") |
|---|---|---|
| Trigger condition | Terapeak post-strike-split pool >= `usMinComps` (default 8) | Terapeak post-strike-split pool has 1..7 comps (or 0 with API fallback) |
| Ladder seed | `TERAPEAK_LADDER = [180, 365, 730]` (L1580) | `lookbackTiers = [requested, 180, 365]` (L1691) -- **caps at 365** |
| Lookback shape | `{requested, used, extended, tier, source: 'terapeak', candidatesPerTier, reason}` | `{requested, used, extended}` only -- legacy 3-field shape |
| Operator can see WHICH tier won? | YES (`tier` field) | NO |
| Operator can see PER-TIER counts? | YES (`candidatesPerTier` array) | NO |
| Operator can see WHY it extended? | YES (`reason: 'raw-pool-thin'`) | NO |
| 730d safety net available? | YES | **NO** (capped at 365) |

The asymmetry is unintentional: PR #188 (#270W Option #1) added the ladder + telemetry to path #1 but left path #2 untouched. The "tiered Terapeak lookback ladder" was meant to be the **single** authoritative source of lookback decisions, but only one of two emission sites was rewritten.

**Concrete failure modes:**

*Operator visibility:* a thin-comp query (e.g. `1987 American Gold Eagle 1 oz` -- 1 raw comp after strike-split) returns `lookback: {requested: 180, used: 365, extended: true}`. The operator cannot tell from the response alone:
- whether 730d was attempted,
- how many comps each tier would have produced,
- why the extension fired (raw-pool-thin? partial-supplement? circuit-tripped API?),
- which data source(s) the final pool came from.

This is exactly the operator-visibility gap that the `candidatesPerTier` diagnostic was designed to close in PR #188 -- and it works perfectly for path #1, but is silently bypassed for the more common path #2.

*Coverage cap:* path #2 stops at 365d. A query that goes through path #2 with newest sale > 365d ago will fail to find comps (or return them with no time-window filter at all), where the path #1 equivalent would attempt 730d before falling back to `all`. As of 2026-06-24 the live cache has 0 datasets with newest sale > 365d, so this is currently a latent gap -- but it WILL fire when datasets age beyond 365d.

**Evidence (2026-06-24 probe, see chat transcript `a9bc389e-48bf-48ba-b577-789b39c918e8`):**

Natural-window probe (`timeWindowDays: 180`, 18 queries) routed through path #2 for 7 queries -- all returned the legacy 3-field lookback shape:

```
1987 American Gold Eagle 1 oz   req=180 used=365 tier=(none) ext=true   candsPerTier=(none)
2017 American Gold Eagle 1 oz   req=180 used=365 tier=(none) ext=true   candsPerTier=(none)
2024 American Gold Eagle 1 oz   req=180 used=365 tier=(none) ext=true   candsPerTier=(none)
2017 American Gold Buffalo 1 oz req=180 used=365 tier=(none) ext=true   candsPerTier=(none)
2026 Perth Lunar Horse 1 oz gold req=180 used=365 tier=(none) ext=true  candsPerTier=(none)
2016 Perth Lunar Monkey 1 oz silver req=180 used=365 tier=(none) ext=true candsPerTier=(none)
1986 American Gold Eagle 1 oz   req=180 used=365 tier=(none) ext=true   candsPerTier=(none)
```

Forced-narrow probe (`timeWindowDays: 30`, 15 queries) routed 14/15 through path #1 and returned full telemetry, confirming #270W code is wired correctly -- only path #2 is missing the upgrade:

```
1939-D Washington Quarter   req=30 used=180 tier=180 ext=true  candsPerTier=30=2,180=31,365=34,730=34,all=34
1921 Morgan Silver Dollar   req=30 used=180 tier=180 ext=true  candsPerTier=30=0,180=79,365=145,730=145,all=145
1882-S Morgan Silver Dollar req=30 used=180 tier=180 ext=true  candsPerTier=30=3,180=144,365=183,730=183,all=183
```

**Proposed implementation:**

Stage 1 -- extract a shared `buildLookback({requested, chosenTierDays, tier, source, candidatesPerTier, reason})` helper in `src/services/ebayService.js` near the existing tier-ladder code. Both emission sites call this helper. Helper is the single source of truth for the lookback object's shape.

Stage 2 -- replace path #2's legacy ladder seed at L1691 with the same `TERAPEAK_LADDER`-style design used in path #1:

```javascript
// Before (L1690-1697):
const lookbackTiers = [requestedDays];
if (requestedDays < 180) lookbackTiers.push(180);
if (requestedDays < 365) lookbackTiers.push(365);
const uniqueTiers = [...new Set(lookbackTiers)];

// After (mirrors path #1 L1580-1586):
const API_LADDER = [180, 365, 730]; // matches TERAPEAK_LADDER
const seed = [requestedDays];
for (const t of API_LADDER) if (t > requestedDays) seed.push(t);
const uniqueTiers = [...new Set(seed)].sort((a, b) => a - b);
```

Stage 3 -- thread `apiCandidatesPerTier` through the existing per-tier API loop (L1697-1900 region). For each tier, after the API call returns, push `{days: tierDays, count: kept.length}` to the diagnostic array. Same shape as path #1's `tpCandidatesPerTier`.

Stage 4 -- at L1910, replace the legacy 3-field construction with the helper call:

```javascript
// Before:
const lookback = {
  requested: requestedDays,
  used: actualDays,
  extended: actualDays > requestedDays
};

// After:
const lookback = buildLookback({
  requested: requestedDays,
  chosenTierDays: actualDays,
  tier: actualDays === requestedDays ? 'requested' : actualDays,
  source: apiUsed === 'terapeak' ? 'terapeak' : `terapeak+${apiUsed}`,
  candidatesPerTier: apiCandidatesPerTier,
  reason: actualDays > requestedDays ? 'raw-pool-thin-supplemented' : null
});
```

Stage 5 -- update the path #1 emission site (L1670) to use the same helper, with `source: 'terapeak'` and the existing `reason: 'raw-pool-thin'`. No behavioral change, just shape consolidation.

**Open questions for scoping (user decision before implementation):**

1. **730d cap parity:** confirm path #2 should match path #1's `[180, 365, 730]` (extending the cap from 365 -> 730). Alternative: keep path #2 capped at 365 since it already has eBay API fallback before the 'all' tier. Recommend: extend to 730 -- the operator-visibility argument applies even more when supplemented, and the API ladder is already paying for 365 calls; one extra call for 730 is cheap insurance. Acceptable cost: at most 1 extra eBay API call per thin query.

2. **`source` taxonomy:** path #1 uses `source: 'terapeak'`. For path #2 the source is mixed -- terapeak seed + Finding API supplement + maybe Browse API fallback. Options: (a) single string like `'terapeak+ebay'`, (b) array like `['terapeak', 'finding-api']`, (c) keep `source` simple but add `sources: [...]`. Recommend (c) -- preserves the single-string contract while adding a multi-source diagnostic.

3. **`candidatesPerTier` for path #2:** path #1's `candidatesPerTier` is per-Terapeak-tier (cheap, in-memory filter). Path #2's per-tier counts would be per-API-call (expensive). Options: (a) capture only the API result count per tier (one extra integer per call -- free), (b) skip the diagnostic for path #2 and add a separate `apiAttempts` field, (c) capture both Terapeak-tier counts AND API-tier counts in a unified `candidatesPerTier`. Recommend (a) -- matches the existing field name and shape, cost is zero, operator gets meaningful per-tier counts.

4. **Reason vocabulary:** path #1 uses `reason: 'raw-pool-thin'`. Path #2 reasons could be `'raw-pool-thin-supplemented'`, `'terapeak-partial-extend'`, or kept identical to path #1 for simplicity. Recommend distinct strings so operators can filter telemetry by path; the path #1 reason stays `'raw-pool-thin'` (or rename to `'terapeak-pool-thin'` for clarity), path #2 reason is `'terapeak-partial-supplement-extend'`.

**Acceptance criteria:**
- New shared helper `buildLookback({...})` in `src/services/ebayService.js`; both emission sites call it.
- Path #2 ladder seed extended from `[requested, 180, 365]` to `[requested, 180, 365, 730]` (deduplicated, sorted).
- Path #2 lookback returns the full shape `{requested, used, extended, tier, source, sources, candidatesPerTier, reason}` (same fields as path #1).
- Probe queries that hit path #2 (e.g. `1987 American Gold Eagle 1 oz`, `2017 American Gold Buffalo 1 oz`) show populated `tier`, `source`, `candidatesPerTier`, `reason` fields in the response.
- 730d tier appears in `candidatesPerTier` for path #2 queries whose newest sale is > 365d ago (currently 0 such datasets exist, so a synthetic test fixture validates the code path).
- `priceResponse.schema.js` updated to accept the new `tier`, `source`, `sources`, `candidatesPerTier`, `reason` fields as optional on the existing `lookback` object (and to require them on extended responses).
- New tests in `__tests__/ebayFetchSoldComps.test.js`:
  - `lookback shape is identical between path #1 and path #2 for the same query` (synthetic harness that forces each path with a mocked Terapeak pool size)
  - `path #2 extends to 730d when 365d still insufficient` (synthetic fixture with newest sale > 365d ago)
  - `path #2 emits source: 'terapeak+finding-api' when supplemented from the Finding API` (synthetic API mock)
  - `path #2 emits candidatesPerTier with per-API-call counts` (mocked API returns 0/3/8 across 180/365/730)
- Existing 4087 tests remain green (the only behavioral change is the lookback shape; no FMV math touched).
- `@numismatic-audit` Step 5b: PASS (no pool boundary touched).
- Deep review per `.github/skills/workflow/SKILL.md`: 0 S1/S2/S3 findings.

**Out of scope (deferred to follow-ups):**
- Backfilling tier telemetry into historical responses (this is forward-only).
- Bookkeeping update for #270W Options #1/#4 status table -- separate trivial PR.
- Extending the tier ladder into the global-API path (`globalResult`, L1828-1850) -- low priority; very few queries hit global-only.
- Operator dashboard / UI that surfaces `candidatesPerTier` to humans -- belongs in a separate UX ticket.

**Files (anticipated):** `src/services/ebayService.js` (extract helper, rewrite path #2 ladder + emission, refactor path #1 emission to use helper), `schemas/priceResponse.schema.js` (accept new fields), `__tests__/ebayFetchSoldComps.test.js` (new shape-parity + 730d + multi-source + per-tier-counts tests).

**Tier:** M (touches `ebayService.js` hot path; introduces a shared helper consumed by both lookback emission sites; behavioral change to path #2 ladder cap; full review required including `@numismatic-audit` Step 5b and deep review per `.github/skills/workflow/SKILL.md`).

**Cross-reference:** PR #188 / commit `cb38e45` (#270W Option #1 -- shipped the tier ladder for path #1 only); `src/services/ebayService.js` L1580-1620 (path #1 ladder construction), L1668-1681 (path #1 lookback emission), L1690-1700 (path #2 legacy ladder seed), L1910-1914 (path #2 legacy lookback emission); chat transcript `a9bc389e-48bf-48ba-b577-789b39c918e8` (2026-06-24 thin-comp validation probe that surfaced this gap).

---

### #276W. `/api/price` vs `/api/pricing-batch` produce different FMV for 1/10 oz fractional Gold Eagle [P1 -- DATA-QUALITY] -- DONE 2026-06-30 (PR #219)

**Discovered while:** running `npm test -- --coverage` on `main` (HEAD `375421a`, post-#272W merge) on 2026-06-24 as part of coverage analysis after PR #197. The cross-route consistency suite in `__tests__/terapeakDataIntegrity.test.js` randomly sampled 5 datasets and hit the `2024 American Gold Eagle 1/10 oz` query.

**Problem:**

For the same query (`"2024 American Gold Eagle 1/10 oz"`), the two routes return FMVs that differ by **exactly 10x** -- which matches the fractional weight factor (1/10 oz = 0.10). One route appears to be applying the fractional weight divisor and the other is not.

Failing test:

```
FAIL __tests__/terapeakDataIntegrity.test.js (66.897 s)
  cross-route consistency with real data
    2024 American Gold Eagle 1/10 oz: /api/price and /api/pricing-batch produce consistent FMV

    expect(received).toBe(expected)
    Expected: 3.05    <- singleFmv  (response.valuation.fmvCore from /api/price)
    Received: 30.5    <- batchFmv   (response.results[0].fmv from /api/pricing-batch)
```

The assertion lives at `__tests__/terapeakDataIntegrity.test.js` L543 (`expect(singleFmv).toBe(batchFmv)`), wired to both real routes via `supertest` with `axios` mocked. The same suite passes for the other 4 sampled coins on the same run, so the failure is specific to this fractional-bullion identifier, not a generic cross-route divergence.

**Sampling note:** The cross-route suite picks 5 random datasets each run (`pickRandomDatasets(withData, 5)` at L518). The 1/10 oz Gold Eagle bug is **deterministic when sampled** -- but visibility is intermittent because the random sampler doesn't always pick this coin. This explains why the test has been green on most runs.

**Concrete failure modes:**

- A user querying `/api/price` for a 1/10 oz fractional gold coin gets a FMV that is **1/10 of the correct value** (or 10x, depending on which route is the bug).
- The same coin queried via `/api/pricing-batch` returns a different FMV.
- Operator can construct any wallet-impacting comparison between the two routes and get inconsistent answers.
- Cross-metal mismatch is plausible for ALL fractional bullion (1/2, 1/4, 1/10, 1/20 oz) -- not just Gold Eagles.

**Hypothesis (NOT yet verified -- investigation is part of this item):**

The 10x ratio strongly suggests one route applies `weightOz` (or a derived per-ounce-to-per-coin conversion) and the other does not. Neither `src/routes/priceRoute.js` nor `src/routes/pricingBatchRoute.js` directly references `weightOz` or `fractional`, so the divergence is downstream -- likely in:

- different code paths into `valuationService.computeValuation()` (one passes `metalContext`, one does not),
- different normalization of `coinMetalProfile.weightOz` between single-query and batch-query call sites,
- one route falling through to `metalOnly` short-circuit (which applies fractional weight) while the other reaches `sold-data` (which may not), or
- the spot-price multiplier being applied at different layers.

The investigation must NOT assume the hypothesis is correct -- the first deliverable is a root-cause writeup, not a fix.

**Proposed implementation:**

Stage 1 -- reproduce deterministically. Pin the random seed of the cross-route sampler or write a focused regression test in `__tests__/terapeakDataIntegrity.test.js` (or a new `__tests__/fractionalBullionCrossRoute.test.js`) that ALWAYS queries the 1/10 oz Gold Eagle, plus 1/4 and 1/2 oz variants and a Silver Eagle 1 oz control. Confirm which route is producing the wrong value by hand-checking against the metal-only FMV from spot.

Stage 2 -- diff the call graph. Add `DEBUG` logging or a temporary trace to both routes that emits every intermediate (metal-only FMV, guide FMV, sold pool FMV, blend weights, final FMV) for the same query. Compare side-by-side.

Stage 3 -- root-cause writeup as a comment on this backlog entry. NO code changes until the root cause is confirmed in writing and the user approves the fix scope.

Stage 4 -- fix. Likely either (a) a missing argument at one route's `computeValuation()` call site, (b) a missing `coinMetalProfile.weightOz` lookup in the batch route, or (c) the spot multiplier being applied at the wrong layer. Whatever the fix, it MUST close the gap symmetrically -- both routes share the same single source of truth for the metal-only branch.

Stage 5 -- expand the cross-route consistency test to cover all known fractional weights deterministically (no more random sampling for the bullion cases). Random sampling stays for non-bullion to keep the suite broad.

**Open questions for scoping (user decision before implementation):**

1. **Which route is wrong?** $3.05 for a 1/10 oz Gold Eagle is plausible if the test data has a low-comp sold pool (raw fractional Gold Eagles in worn condition often trade at melt + small premium = roughly $300-$400 / 10 = $30-$40 melt-equivalent). $30.5 is plausible as raw melt for a 1/10 oz Gold Eagle at ~$3000/oz spot (or as a per-oz quote that forgot to scale down). Cannot determine which is wrong without running the trace. Investigation is part of the work.

2. **Scope:** is this just `/api/price` vs `/api/pricing-batch`, or do `/api/coin` and `/api/bulk-evaluate` also diverge? Recommend probe both before fixing, file separately if they diverge differently.

3. **Test sampling strategy:** keep random sampling for the cross-route suite, or pin all fractional bullion identifiers as a non-random subset? Recommend pinned + random hybrid -- never lose visibility on fractional bullion again.

4. **Cross-reference to #261W:** is the previously-tracked fractional bullion cross-metal mismatch (#261W, separate cross-cutting concern) the same root cause, or a sibling symptom of the same upstream gap? Worth confirming during root-cause analysis.

**Acceptance criteria:**

- Root cause documented as a comment on this entry (which route, which line, which omitted parameter or call-site) BEFORE any fix is written.
- Deterministic regression test exists that pins 1/10, 1/4, 1/2 oz Gold Eagle and Silver Eagle 1 oz fractional control -- runs on every test pass, no random sampling for these.
- `/api/price` FMV and `/api/pricing-batch` `results[0].fmv` are identical for the pinned fractional set (delta tolerance: 0 cents).
- `/api/coin` and `/api/bulk-evaluate` checked for the same divergence; either confirmed identical or filed as separate backlog items.
- The fix lands as a single-source-of-truth refactor -- not a copy-paste patch in two routes.
- Existing 4097 tests remain green; the previously-failing test (and the new deterministic regression tests) move to green.
- `@numismatic-audit` Step 5b: PASS (no pool boundary touched -- this is a unit/weight handling fix, not a pool-membership fix).
- Deep review per `.github/skills/workflow/SKILL.md`: 0 S1/S2/S3 findings.

**Out of scope (deferred to follow-ups):**

- Fractional bullion cross-metal mismatch beyond gold (silver, platinum, palladium) -- file as separate items if discovered during investigation.
- UI/dashboard surfacing of "weight-normalized" FMV vs "per-coin" FMV.
- Migration of any historical responses that recorded the wrong FMV.

**Files (anticipated):** `src/routes/priceRoute.js`, `src/routes/pricingBatchRoute.js`, possibly `src/services/valuationService.js` (if the divergence is at the call-site shape rather than inside the route), `src/utils/coinMetalProfile.js` (if weightOz lookup is the issue), `__tests__/terapeakDataIntegrity.test.js` (regression coverage), possibly `__tests__/fractionalBullionCrossRoute.test.js` (new pinned suite).

**Tier:** M (touches at least two route handlers and probably one service; cross-route FMV correctness is a high-confidence-impact area; full review required including `@numismatic-audit` Step 5b and deep review per `.github/skills/workflow/SKILL.md`).

**Cross-reference:** test failure surfaced 2026-06-24 in chat transcript `a9bc389e-48bf-48ba-b577-789b39c918e8` while running coverage analysis after PR #197 (#272W) merged; `__tests__/terapeakDataIntegrity.test.js` L501-560 (cross-route consistency suite, random sampler at L518); possibly related to #261W (fractional bullion cross-metal mismatch -- separate but adjacent concern).

**Additional evidence (2026-06-29):** Same cross-route consistency test failed on a different sampled dataset -- `2024 Perth Lunar III Dragon Silver 2oz` (single FMV 61, batch FMV 30.5, ratio 2.0x exact match to coin weight in oz). Confirms the bug is a generic weight-multiplier divergence affecting both fractional (<1 oz, e.g. 1/10 oz Gold Eagle = 10x) AND multi-oz (>1 oz, e.g. 2 oz Silver Lunar = 2x) bullion -- not gold-specific and not fractional-specific. Surfaced during pre-commit checks for the terapeak operator codespace PR; treated as pre-existing data drift, not a new regression. Operator PR proceeds with documented BLOCK-override citing this entry. Stage 5 acceptance criterion (pinned fractional regression suite) should expand to include multi-oz bullion samples.

**Closure (2026-06-30, PR #219):**

**Root cause (NOT what the original hypothesis proposed):** The bug is in `/api/price`, not `/api/pricing-batch`. The labels in the original test-failure printout were transposed -- `priceRoute` was returning the wrong number (`meltPerOz` with no weight multiplier); `pricingBatchRoute` was returning the correct number (`meltPerOz * weight`). At 1 oz the two agree, which is why the bug only surfaced on fractional / multi-oz queries.

**Mechanism:** `priceRoute.js` L126 derived `resolvedWeight` from `identification.parsed?.weight`, which for verified PCGS lookups is `pcgs.parsed.weight`. When that field was null (as the test mock for `resolveFromDescription` returned), the `BULLION_1OZ_DEFAULT` fallback at L131-136 silently set `resolvedWeight = 1`, masking the real fractional weight. Downstream, `spotPrice = expected.meltPerOz * resolvedWeight` then computed `meltPerOz * 1` instead of `meltPerOz * 0.1`. `pricingBatchRoute` did not have this fragility because it called `pcgsService.parseDescription(query)` directly (L50) and never depended on `pcgs.parsed` shape.

**Production vs test scope:** In production, `resolveFromDescription` always sets `tableResult.parsed = parsed` where `parsed = parseDescription(text)` (`src/services/pcgsService.js` L207), so `pcgs.parsed.weight` was always populated and the bug did NOT manifest at runtime. It was a latent fragility that would have surfaced if any code path (or a future PCGS refactor) ever returned a slim `parsed` object. The test mock had been triggering the latent path because its `parseDescription` mock and `resolveFromDescription` mock did not agree on `parsed.weight`.

**Reproduction matrix (pre-fix):**

| Query | Expected `spotPrice` | priceRoute | batchRoute | Ratio |
|---|---:|---:|---:|---:|
| Gold Eagle 1/10 oz | 3.05 | 30.5 (wrong) | 3.05 | 10x |
| Silver Lunar 2 oz | 61 | 30.5 (wrong) | 61 | 0.5x |
| Gold Eagle 1/4 oz | 7.625 | 30.5 (wrong) | 7.625 | 4x |
| Silver Eagle 1 oz | 30.5 | 30.5 | 30.5 | 1.0x |

**Fix (Option B -- harden priceRoute + fix test mock + pinned regression):**
1. `src/routes/priceRoute.js` L126: added defensive local re-parse -- `resolvedWeight` now falls back to `pcgsService.parseDescription(String(query))?.weight` BEFORE the 1-oz default. Route is now self-sufficient regardless of `pcgs.parsed` shape.
2. `__tests__/terapeakDataIntegrity.test.js`: refactored the `pcgsService` mock so `resolveFromDescription` derives `parsed` from the shared `mockParse` helper. Mock now mirrors production behavior.
3. `__tests__/terapeakDataIntegrity.test.js`: added 5 new `PINNED #276W` cross-route consistency tests for 1/10, 1/4, 1/2, 2 oz fractional and multi-oz bullion (Gold Eagle, Silver Eagle, Perth Lunar). Runs every test pass with strict `not.toBeNull()` guards on both routes; the regression cannot hide behind random sampling or a both-null mock breakage.

**Acceptance criteria status:**
- [x] Root cause documented (this closure block)
- [x] Deterministic regression test for fractional/multi-oz bullion (5 pinned cases)
- [x] `/api/price` and `/api/pricing-batch` produce identical FMV for the pinned set (delta tolerance: 0)
- [x] No pool boundary touched -- `@numismatic-audit` Step 5b N/A (weight handling fix, not pool-membership fix)
- [x] Deep review per `.github/skills/workflow/SKILL.md`: 0 S1/S2 findings; 2 S3/2 S4 addressed in same PR
- [ ] `/api/coin` and `/api/bulk-evaluate` cross-route check -- deferred (see Follow-ups below)

**Follow-ups (deferred, not blocking):**
- Verify `/api/coin` and `/api/bulk-evaluate` for the same divergence; file separately if found. The fix in `priceRoute.js` is local to that route; if those other routes have their own weight-resolution code, they may need the same hardening.
- Consider Option C (extract `resolveCoinWeight(query, coinData, parsedHints)` shared helper) if a third route is added or if the same pattern is repeated elsewhere.
- Deep-review S4 items (deferred as polish): consolidate 3x `parseDescription` calls in `priceRoute.js`; replace `eval(w)` in test-mock helper (pre-existing).
- Deep-review Step 9 workflow gap: codify "single header, edit in place" as the closure convention in `.github/skills/workflow/SKILL.md` (surfaced by this PR's own convention violation -- see WASTE-LEDGER INC-014).
