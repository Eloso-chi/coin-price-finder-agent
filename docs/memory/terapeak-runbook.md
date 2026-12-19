# Terapeak Export -- Startup Runbook

## Canonical Identity Reclassification

Preview stored-row classification without mutating the store:

```bash
node scripts/reclassify-comps.js
```

The #335H live import guards count rows as `identityExcluded` if a modern proof pilot title lacks matching, unambiguous composition, or a targeted 1942/1950 Jefferson nickel title lacks matching mint evidence. The 1942 targets also need copper-nickel or Type 1 evidence. These guards do not change the offline reclassification command or remove previously stored rows.

The dry run classifies rows as `valid`, `wrong_dataset`, `ambiguous`, or `unknown`. Only a pure weight mismatch may be rerouted; conflicting series, year, mint, metal, grade, finish, designation, or pool is excluded and recorded for rollback. The command writes ignored artifacts under `.local/reclassification/`:

Fractional canonical keys are normalized before classification even when token sorting separates `oz` from `twentieth`, `tenth`, `quarter`, or `half`. Review reroute totals for those weights in the manifest; no manual key rewrite is required.

An upload's import summary includes `weightUnplaceable`: comps dropped because the dataset key derived for their weight was rejected by the explicit-weight analyzer. A non-zero count is worth a look but never fails the upload. An HTTP 400 `CONTRADICTORY_WEIGHT` response with `derivedKey: true` means the rejected string was a key derived during reclassification, not the term that was uploaded; `searchTermLength` is the rejected string's length. Weight parsing now ignores purity marks and silver-content figures written as a leading-dot decimal (`.999 oz`, `.3617 oz`) and reads known fractions written that way (`.5 oz` is 0.5), so a `scripts/reclassify-comps.js` dry run after #327H classifies those comps differently. Over the unique oz titles in the CSVs under `data/terapeak/`, 96 of 24,109 change: 62 lose a wrong weight (such as 3617 oz) and no longer reroute to a bogus key, and 33 read a correct, different weight and reroute to that weight's dataset (1 more changes from one wrong weight to another). Re-run the dry run and check the manifest before `--apply`; that script has no analyzer guard on its target keys (backlog #327H, deferred item c).

- `identity-reclassification-manifest.json` -- parser version, before/after counts, classification totals, and reroute counts.
- `identity-reclassification-rollback.json` -- original rows removed or moved, including source dataset and index.

Review both artifacts before applying. Apply mode is an operational data mutation and requires explicit approval:

```bash
node scripts/reclassify-comps.js --apply
```

Use `--store <path>` and `--output-dir <path>` for isolated validation. Apply only on the authoritative environment while the application server and all import processes are stopped. The script creates an exclusive `.reclassify.lock`, and live Terapeak persistence defers writes while that lock exists, but an offline apply remains mandatory to eliminate in-flight write races.

The migration holds the source, transformed store, rollback rows, and serialized artifacts in memory. Before applying a production-scale store, ensure free memory comfortably exceeds several times the store size; use an explicit Node heap limit when needed, for example `node --max-old-space-size=4096 scripts/reclassify-comps.js --apply`. The script aborts if the source fingerprint changes after reading and before replacement.

After apply, restart the application to invalidate pricing caches. Re-running after apply must report `storeChanged: false`, `identityUpdated: 0`, and `changed: 0`.

## Quick Start (run these in order)

This manual quick start is for the W Codespace path. The H Surface/WSL path
uses [the local scraper runbook](../runbooks/local-scraper-wsl2.md) and its
canonical `terapeak-operator.sh` launcher.

### 1. Secure visible display (W Codespace)
```bash
# One-time per machine; type the password directly into this terminal.
sudo apt update && sudo apt install -y tigervnc-standalone-server novnc python3-websockify
mkdir -p ~/.vnc && chmod 700 ~/.vnc && vncpasswd && chmod 600 ~/.vnc/passwd

# Start an authenticated VNC server and the noVNC web proxy.
bash scripts/terapeak-display.sh start
```

Wait for Codespaces to open the private-forwarded noVNC page on port 6080 and
confirm it loads before starting a visible login. Only port 6080 is forwarded;
the VNC port 5901 remains unforwarded and VNC itself listens on loopback.
Never use `SecurityTypes None` or change the noVNC port to public visibility.
If the page does not load or the helper reports an unexpected listener, stop
and inspect it rather than killing an unknown process.

### 2. App Server
```bash
cd "$(git rev-parse --show-toplevel)"

# Inspect any existing listener before starting the server.
listener_pids=$(lsof -tiTCP:3000 -sTCP:LISTEN 2>/dev/null || true)
if [ -n "$listener_pids" ]; then
  for pid in $listener_pids; do
    ps -p "$pid" -o pid=,args=
    readlink -f "/proc/$pid/cwd" || true
  done
  # Stop a listener only after confirming its command and cwd identify this
  # checkout's node server.js. If ownership is unclear, do not kill it.
fi
```

Then start `node server.js` in a background/async terminal. Do not append `&`
or run it synchronously; the server does not exit. This repository-owner check
is also listed in `scripts/README.md` and the onboarding hard rules.

### 3. Reset Terapeak Quota
```bash
curl -s -X POST http://localhost:3000/api/terapeak/quota/reset \
  -H "x-api-key: $ADMIN_API_KEY"
# ADMIN_API_KEY is loaded from .env (run `bash scripts/load-secrets.sh` to populate from Azure Key Vault)
```

### 4. eBay Login via VNC
```bash
cd "$(git rev-parse --show-toplevel)" && DISPLAY=":${TERAPEAK_VNC_DISPLAY:-1}" python3 scripts/terapeak-export.py --login
# Run only after the noVNC page is open and confirmed
# Solve CAPTCHA/2FA and log in in the noVNC browser
# Press Enter in the launching terminal after signing in; leave the browser open.
# The helper opens Research at most once if needed, then waits up to 600s for
# confirmed Research UI, allowing permitted manual login challenges to clear.
# Recognized manual verification (including /splashui/captcha) stays open.
# A completed but unrecognized 403 on the initial trusted sign-in document
# gives you 120s to refresh manually. The helper never refreshes automatically.
# Explicit denials, identifiable hard warnings, and HTTP 429 stop in Cooldown.
# Other inconclusive 403s and a refresh timeout stop without writing risk state.
# No cookies are saved on timeout/unconfirmed access; no compulsory second login.
# A hard bot-warning stops with exit 2; do not retry or bypass it.
```

Direct exporter entrypoints enforce persisted risk state: ad-hoc collection is
allowed only in `Normal`; `Elevated` collection requires the canonical H/W
operator's bounded pacing gates. Recovery login is blocked until Cooldown
expires. Logging in after the wait does not clear Cooldown; the canonical
machine operator must complete its live cookie probe and state reset first.

### 5. Keepalive (prevents Codespace idle shutdown)
```bash
while true; do echo "keepalive $(date)"; sleep 300; done
# Run as background process
```

**Why this specific shape works (and why a `curl` loop alone does not):**
Per the [GitHub Codespaces idle-timeout docs](https://docs.github.com/en/codespaces/setting-your-user-preferences/setting-your-timeout-period-for-github-codespaces#inactivity-defined),
activity is reset by "typing or using the mouse" **and by** "terminal
activity, either input or output." The `echo` above writes to a real PTY
attached to the codespace shell, which counts as terminal output.

A `nohup curl ... > keepalive.log 2>&1 &` loop -- the obvious-looking
alternative -- does **not** reset the timer: the process has no controlling
terminal (stdout is redirected to a file), so no TTY activity is generated.
Empirically verified 2026-06-29: a codespace died at ~02:50Z despite three
successful `curl` keepalive pings against its own forwarded port.

For unattended long runs (e.g. operator-codespace.sh overnight) prefer
any of:
- `tail -F cache/operator-cs.log` in a VS Code terminal -- streams operator
  activity through a real PTY for as long as the operator is running.
- The `while true; do echo ...; sleep 300; done` loop above, started in a
  VS Code terminal (not via `nohup` + `>` redirect).
- `screen` or `tmux` sessions -- the multiplexer keeps a PTY allocated even
  when no client is attached.

The 240-minute hard cap on idle-timeout still applies; nothing below that
threshold matters as long as PTY output is flowing.

### 6. Launch Page 1 Export
```bash
cd "$(git rev-parse --show-toplevel)" && DISPLAY=:1 python3 scripts/terapeak-export.py --run --resume 2>&1 | tee cache/terapeak_export.log
# --resume skips already-completed coins
# --filter "REGEX" to target specific coins
# --dry-run to preview without collecting
```

Page-one and page-two scripts automatically exclude search terms with malformed or contradictory explicit ounce weights. The freshness report marks matching legacy datasets as quarantined with the `contradictory-weight` action; these entries are not queued. The guard does not rename or remove existing data. The inventory-only audit may be run against explicit input paths for review, but only on a filesystem that enforces POSIX permissions:

```bash
node scripts/audit-contradictory-weights.js --meta data/terapeak-meta.json --store cache/terapeak_sold.json
```

The audit refuses existing output paths and never overwrites its metadata/store inputs. Audit output requires a filesystem that enforces POSIX file permissions. WSL on a Windows-mounted path such as `/mnt/c` is not sufficient; the publisher checks the staged file’s effective permissions and refuses to serialize data when group/world access remains. Use a private POSIX filesystem, not native Windows or a permission-incompatible mount. Review the generated inventory and rollback-source artifact separately; no target or collision analysis is performed.

### 7. Launch Deep Pagination (Pages 2-5)
```bash
# Dashboard mode (interactive priority menu -- no flags needed):
cd "$(git rev-parse --show-toplevel)" && python3 scripts/sales-aggregator.py

# Direct run:
cd "$(git rev-parse --show-toplevel)" && DISPLAY=:1 python3 scripts/sales-aggregator.py --run --filter "REGEX" --min-rows 25 2>&1 | tee cache/terapeak_p2.log
# Non-gold bullion auto-detects to pages 2-5 (max 250 results)
# Gold bullion and non-bullion: page 2 only (max 100 results)
# --max-pages N to override (e.g. --max-pages 3)
# --dry-run to preview candidates
```

### 8. Resume After Interruption (codespace restart, etc.)
```bash
# Resume uses the previous log to skip already-completed coins:
cd "$(git rev-parse --show-toplevel)" && DISPLAY=:1 python3 scripts/sales-aggregator.py --run --resume cache/terapeak_p2.log --filter "REGEX" --min-rows 25 2>&1 | tee cache/terapeak_p2_resume.log
# --resume LOGFILE is required (path to the interrupted run's log)
# Data is uploaded per-coin, so partial runs save all completed work
# Always commit partial data before resuming so nothing is lost
```

**Recovery checklist after codespace restart:**
1. Authenticated VNC/noVNC display (step 1; create the password file if this is a new machine)
2. App server (step 2)
3. eBay login via VNC (step 4) -- cookies expire on restart
4. Commit any uncommitted data: `git add data/terapeak/ && git diff --cached --stat`
5. Resume with `--resume <old-log>` (step 8)

For an explicit missing/expired-cookie refresh, first confirm the W risk state
passes the canonical cooldown-ready gate. Then start the authenticated display with
`bash scripts/terapeak-display.sh start`, wait for the private noVNC page to
load, and only then run `DISPLAY=:1 python3 scripts/terapeak-export.py --login`
with the repo environment loaded. The WSL
Surface operator path is separate and uses `terapeak-operator.sh`.

## Long-running operator (codespace / W machine)

`scripts/terapeak-operator-codespace.sh` is the W-machine sibling of
`scripts/terapeak-operator.sh` (which targets the H-machine WSL Surface path
and requires `~/.env.surface`). The codespace flavor:

- Trusts repo `.env` and process env -- no `~/.env.surface` dependency
- Uses system `python3` (no project venv discovery)
- Runs preflight checks: runtime, server health, cookie health
  (`scripts/cookie-health-check.py`)
- Loops with randomized per-pass batch size (30-35 default) and jittered
  pause (600s +/- 90s default) for anti-detection
- Default `--max-passes 0` = unlimited; loops until pass failure or cookie
  health degrade. Set `--max-passes N` to install a cap
- Quota is logged informationally only; never enforced (there is no
  published Terapeak quota -- the in-app counter is a politeness signal)
- Single-instance lock via `flock` on `cache/terapeak-operator-codespace.lock`

```bash
# Run until something stops it (recommended default)
nohup bash scripts/terapeak-operator-codespace.sh > cache/operator-cs.log 2>&1 &

# Capped run, custom batch range
bash scripts/terapeak-operator-codespace.sh --max-passes 4 --batch-min 20 --batch-max 35

# Dry-run -- validate preflights without executing passes
bash scripts/terapeak-operator-codespace.sh --dry-run
```

Per-run artifacts:
- `cache/terapeak-operator-codespace_<RUN_ID>.log` -- master log
- `cache/terapeak-operator-codespace-passes/<RUN_ID>/pass-NNNN.log` -- per-pass logs
- `cache/terapeak-operator-codespace.state.json` -- latest state (overwritten each run)

## Structured run history

The operator appends one record per pass to a JSONL ledger so prior runs
can be reviewed later:

| File | Schema |
|---|---|
| `cache/terapeak-runs/passes.jsonl` | One JSON object per pass (run_id, machine, batch_size, attempted, succeeded, empty, failed, no_comps, no_comps_cluster, new_rows, dup_rows, duration_sec, ...) |
| `cache/terapeak-runs/coins.jsonl` | One JSON object per coin attempt (run_id, pass, idx, coin, status, new, dups, dormant, no_comps) |

`scripts/_parse-terapeak-pass.py` does the parsing. It is best-effort and
never fails the operator -- parse errors are logged but the loop continues.

Datasets the server rejects with HTTP 422 "No valid comps found" are reported
as no data and, when the current run created the CSV, set aside (not deleted)
in the git-ignored `cache/terapeak-rejected/`; see
`docs/runbooks/local-scraper-wsl2.md`. Both operators stop after a pass with a
cluster of such rejections (`no_comps_cluster`). A fallback-tier scrape whose rows all lack an Item Title and Item ID is printed as `HEADLESS`, set aside the same way without a merge or upload, and reported as no data (not a soft-risk signal and not a cluster input; breaker after 3 in a row).

Both operators also fill batch slots that P0 to P2 leaves empty from five
ordered P3 fallback tiers and end cleanly when nothing is eligible (#330H):
the exporter is called with `--fallback-tiers all --exit-on-drained` by
default, and its exit 20 is recorded as a completed zero-coin pass followed by
a `drained` state (`cache/terapeak-startup-state.json` for H,
`cache/terapeak-operator-codespace.state.json` for W) and exit 0, leaving the
risk state unchanged. `--no-fallback` restores the old behavior; `--include-thin`
turns the tiers off but keeps the drained exit (generic benchmark items do not
count as eligible work). Pass records carry
`fallback_filled`, `tier_yield` (rows appended to each tier's dataset CSVs; the
upload `new` count overstates fresh rows), `tier_attempted`, `tier_productive`,
`headless` and `drained`. A yield gate suspends a fallback tier for 7 days when its
last 3 passes kept rows on under 15% of at least 30 attempts
(`--fallback-gate-min-rate`, env `TERAPEAK_FALLBACK_GATE_MIN_RATE`; 0 disables).
Details: `docs/runbooks/local-scraper-wsl2.md`.

US types and Mint sets with no dataset are seeded from
`data/research/us-type-seed.json` (#334H). When a machine opts in with
`TERAPEAK_US_SEED_PHASE` (off by default; 0 is the probe set), the freshness
report adds the terms up to that phase in memory as missing datasets, which queue
as P2 `initial-fetch` ahead of the P3 fallback tiers, capped at
`TERAPEAK_US_SEED_MAX_PER_PASS` (default 5) guaranteed slots per pass;
`scripts/us-type-seed-status.js` reports how each group is doing before the next
phase is enabled. An empty seeded term is searched twice before it goes dormant,
and seeds are skipped when the synced meta file has no datasets. Ranks 22-29 of
the seed file are the bar maker groups (#333H): they run with the same phase
setting, and once their datasets exist `node scripts/bar-premiums.js --lines`
shows which line names recur in sold titles before any is added to the catalog.

View the ledger with `scripts/show-terapeak-runs.sh`:

```bash
bash scripts/show-terapeak-runs.sh recent          # last 20 passes across all runs
bash scripts/show-terapeak-runs.sh runs            # aggregated rows per run
bash scripts/show-terapeak-runs.sh run <RUN_ID>    # pass-by-pass breakdown
bash scripts/show-terapeak-runs.sh coin morgan     # per-coin history (regex)
bash scripts/show-terapeak-runs.sh totals          # lifetime totals
bash scripts/show-terapeak-runs.sh --since 2026-06-29 runs   # date filter
```

For a status report in chat, run `python3 scripts/operator-status.py` (read-only): it reads this Codespace operator's pass logs and log under `cache/terapeak-operator-codespace-passes/` and `cache/terapeak-operator-codespace_<RUN_ID>.log` and prints the runbook status contract plus a cumulative run view. The contract itself is in `docs/runbooks/local-scraper-wsl2.md` (Status report contract).

Both ledger files are append-only; no rotation, no truncation. They survive
across runs and codespace stop/resume within the same workspace. The ledger
lives under `cache/` (gitignored), so a fresh clone or recreated codespace
starts from empty. For long-term cross-machine history, periodically sync
`cache/terapeak-runs/*.jsonl` to blob storage or commit a snapshot via a
separate data-checkpoint PR.

Smoke-test the parser before changes: `python3 scripts/test_parse_terapeak_pass.py`
(asserts pass/coin record fields against a synthetic fixture; exit 0 = pass).

### Pacing A/B pilot (#280H)

Baseline remains the production default. Run only one profile at a time and
never bypass the #284H hard-challenge stop or Cooldown gates.

```bash
# A arm
TERAPEAK_PACING_PILOT_ID=pilot-20260812 TERAPEAK_PACING_PROFILE=baseline \
  bash scripts/terapeak-operator-codespace.sh --max-passes 1

# B arm: applies only while the pass starts in Normal risk state
TERAPEAK_PACING_PILOT_ID=pilot-20260812 TERAPEAK_PACING_PROFILE=normal-tuned \
  bash scripts/terapeak-operator-codespace.sh --max-passes 1
```

Use the exact 12-pass crossover order
`A, B, B, A, B, A, A, B, B, A, B, A`, which yields six Normal passes per
arm. Use a fresh pilot ID and the same ID for all 12 runs. Keep machine,
network, browser version, batch range,
`--include-thin`, upload mode, and queue priorities unchanged. The tuned arm
scales centralized exporter idle and action delays to 80%. Elevated and
Cooldown passes force effective `baseline`; scrolling, coffee breaks, and
browser recycling remain unchanged.

Pass telemetry records both `pacing_profile_requested` and
`pacing_profile_effective`. Analyze attempt-weighted speed and safety metrics:

```bash
python3 scripts/analyze-pacing-pilot.py --pilot-id pilot-20260812 cache/terapeak-runs/passes.jsonl
python3 scripts/analyze-pacing-pilot.py --pilot-id pilot-20260812 --json cache/terapeak-runs/passes.jsonl
```

Do not adopt the tuned profile unless it improves seconds per attempt by at
least 10% with no worse challenge, failure, success, or Normal-to-Elevated
rates. The analyzer rejects mixed machine/operator/include-thin cohorts,
incomplete telemetry, outcome-count mismatches, or the wrong crossover order.
Any hard challenge stops the pilot immediately and produces a reject decision.

## Post-run progress PR

After an operator run, preview the exact data files and telemetry totals that
would be committed, then create the data PR:

```bash
bash scripts/commit-terapeak-progress.sh --dry-run
bash scripts/commit-terapeak-progress.sh
```

The helper requires Bash, Git, Python, an authenticated `gh` CLI, and an
`origin` whose `main` exactly matches local `main`. It refuses pre-staged
changes and untracked files outside its conservative Terapeak filename
allowlist. It accepts only regular `data/terapeak/*.csv` files and
`data/terapeak-meta.json`, creates a
`data/terapeak-refresh-<RUN_ID>` branch, pushes it, and opens a PR. The run ID
comes from codespace state when present, otherwise H-machine state; use
`--run-id ID` or `--state-file PATH` to select it explicitly. PR merge remains
manual. If PR creation fails after a successful push, rerun `gh pr create`
against the existing branch. For a clean retry, return to `main` and remove
both the generated remote and local branches first.

## Two Scripts

| Script | Purpose | Pages | When to use |
|--------|---------|-------|-------------|
| `terapeak-export.py` | Page 1 export (initial data) | 1 | New coins, empty CSVs |
| `sales-aggregator.py` | Deep pagination (enrich existing) + dashboard | 2-5 for non-gold bullion; 2 otherwise | CSVs with 25+ rows, or dashboard mode |

Both scripts:
- Sort by "Date last sold" (descending) before collecting
- Include "Quantity Sold" column in CSV output
- Use human-like actions (typing with typos, scrolling, clicking with offset)
- Upload each CSV through the configured `UPLOAD_MODE`: `api` POSTs to `/api/terapeak/import`, `blob` writes Azure Blob Storage, and `auto` tries Blob before API fallback

The page-1 exporter overlaps one upload with the next scrape, drains every upload before replacing it and before handled exits, and falls back to synchronous uploads after two consecutive drain timeouts. An upload still active after the 35-second maximum wait stops collection rather than allowing concurrent uploads. Deep pagination retains its existing overlap behavior and uses the same fail-closed timeout rule.

## Useful Commands

| Action | Command |
|--------|---------|
| Check progress | `tail -20 cache/terapeak_*.log` |
| Count completed | `grep -c "OK (" cache/terapeak_*.log` |
| Count new rows | `grep -oP '\+\K\d+(?= new from)' LOG \| python3 -c "import sys; print(sum(int(l) for l in sys.stdin))"` |
| Check cookies | `python3 scripts/terapeak-export.py --check` |
| Dry run p1 | `python3 scripts/terapeak-export.py --dry-run --filter "REGEX"` |
| Dry run p2 | `python3 scripts/sales-aggregator.py --dry-run --filter "REGEX" --min-rows 25` |
| Server health | `curl -s http://localhost:3000/api/health` |

## Anti-Detection Features
- **Shuffled order** -- coins processed in random order (not alphabetical)
- **Human typing** -- character-by-character at 50-120ms, ~4% typo rate with backspace correction
- **Human click/scroll** -- random offset mouse movements, incremental pixel scrolling
- **Page 1 delays** -- 8-18s between searches, coffee breaks every 12-25 coins
- **Page 2+ delays** -- 2.5-6s between pages, occasional 4-10s "reading" pauses, 30% chance of 15-45s micro-breaks between coins for deep pagination
- **Browser recycling** -- every 80 coins in `terapeak-export.py` and every 120 coins in `sales-aggregator.py` (prevents OOM)

## Bullion Detection (sales-aggregator.py)
18 regex patterns in BULLION_PATTERNS match: Libertad, Silver/Gold Eagle, Panda, Perth (Kookaburra, Kangaroo, Lunar, Koala), RCM (Maple Leaf, Polar Bear), Royal Mint (Britannia), Krugerrand, Philharmonic, Gold Buffalo, Platinum/Palladium Eagle.

`is_bullion_term(term)` returns True if any pattern matches. Non-gold bullion gets pages 2-5; gold bullion and non-bullion get page 2 only.

## Key Facts
- Repository CSV inventory changes continuously; count `data/terapeak/*.csv` locally and use admin endpoints for production truth.
- ADMIN_API_KEY: stored in local `.env` (gitignored) and Azure Key Vault secret `ADMIN-API-KEY` (prod). Bootstrap a fresh machine with `bash scripts/load-secrets.sh`. Never commit the value.
- Cookie file: cache/ebay_cookies.json (gitignored)
- Progress tracking: cache/terapeak_export_progress.json (for --resume)
- Session expires: usually ~24-48 hours; use the machine's canonical operator and guarded exporter login after the persisted Cooldown gate allows recovery. Open the authenticated noVNC URL before continuing.
- Terapeak provides up to 3 years of historical paid sales data
- Default sort is Best Match; scripts click "Date last sold" for chronological order
