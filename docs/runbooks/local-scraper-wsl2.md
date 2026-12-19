# Local scraper on Surface laptop (WSL2 + Ubuntu)

> **Audience:** owner running the Terapeak scraper from their Surface laptop on
> a residential IP. This is the **preferred** path because it gives eBay/Akamai
> a stable IP + device fingerprint, which keeps the cookie jar trusted for
> longer (typical 1-7 days between forced re-logins; cookies on a fresh
> Codespace VM trip CAPTCHA within hours).
>
> **Travel fallback:** see [scraper-travel-mode.md](scraper-travel-mode.md) for
> when you only have the Codespace available.

## Why this path exists (#250)

eBay's Akamai bot-management ties session trust to the IP + browser
fingerprint that first authenticated. A Codespace VM gets a rotating Azure
data-center IP (currently Moses Lake WA on the `turbo-goggles-...` codespace,
verified by externally-observed source IP), which Akamai treats as a
data-center range and challenges aggressively. The Surface laptop on a
residential ISP looks like a normal human, so the same cookies live longer
there. Running the scraper from the laptop and POSTing results to the deployed
Azure App Service is dramatically more reliable than running it inside the
Codespace.

## One-time setup

### 0. Fast path (recommended)

If you want the quickest repeatable setup, run the bootstrap script from repo
root. It installs deps, creates the venv, installs Playwright Chromium,
creates `~/cpf/state`, and writes `~/.env.surface` + `~/load-cpf-env.sh`.

```bash
bash scripts/bootstrap-surface-wsl.sh
~/set-cpf-admin-key.sh
source ~/load-cpf-env.sh
```

`~/set-cpf-admin-key.sh` stores the raw `ADMIN_API_KEY` in
`~/.config/cpf/admin_api_key` with mode `600`, so you do not re-paste it every
session.

### 1. WSL2 + Ubuntu

You confirmed: default distribution Ubuntu, default version 2. Verify from
PowerShell:

```powershell
wsl -l -v
# Should show:  NAME      STATE     VERSION
#               Ubuntu    Running   2
```

Open Ubuntu and run the rest from inside WSL.

**Important:** run from a real Ubuntu terminal, not a VS Code devcontainer
terminal. If `whoami` shows `devcontainers` *and* you are inside a remote
container workspace, you are on the wrong path.

**Ubuntu version support:** Playwright Chromium currently fails on Ubuntu 26.04
in this workflow (`Playwright does not support chromium on ubuntu26.04-x64`).
Use Ubuntu 24.04 LTS or 22.04 LTS for the Surface path.

### 2. System dependencies

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
# Playwright Chromium needs these system libs:
sudo apt install -y \
  libnss3 libnspr4 libdbus-1-3 libatk1.0-0 libatk-bridge2.0-0 libcups2 \
  libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libxkbcommon0 \
  libpango-1.0-0 libcairo2 libasound2t64
```

If your distro still uses `libasound2` instead of `libasound2t64`, install the
available one.

### 3. Clone the repo

```bash
mkdir -p ~/cpf && cd ~/cpf
git clone https://github.com/Eloso-chi/coin-price-finder-agent.git
cd coin-price-finder-agent
```

### 4. Python env + Playwright Chromium

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install playwright requests
python3 -m playwright install chromium
```

### 5. Surface-specific cookie jar

To keep the laptop's cookies separate from anything in the codespace, store
them under your home dir, not in the repo:

```bash
mkdir -p ~/cpf/state
# Empty file is fine -- the first --login run will populate it.
```

### 6. Environment variables

Create `~/cpf/coin-price-finder-agent/.env.surface` (do **not** commit this file):

```env
# --- target ---
APP_URL=https://coinpricefinder-h3a3b5g0dmdydna4.azurewebsites.net
ADMIN_API_KEY_FILE=/home/<your-wsl-user>/.config/cpf/admin_api_key

# --- per-machine cookie jar (KEY for #250) ---
COOKIE_FILE=/home/<your-wsl-user>/cpf/state/cookies-surface.json
```

`ADMIN_API_KEY` must be the **raw secret value**. Do not use App Service
reference syntax like:

```env
ADMIN_API_KEY=@Microsoft.KeyVault(SecretUri=...)
```

That syntax is resolved only by App Service runtime, not by your local shell,
and causes auth failures (`401`) in local scraper runs.

Then `source .env.surface` (or use `set -a; source .env.surface; set +a` for
auto-export) before running the scraper. Prefer `source ~/load-cpf-env.sh`
because it validates key format and loads from `ADMIN_API_KEY_FILE`.

Verify the App Service is reachable:

```bash
curl -s -o /dev/null -w 'health=%{http_code}\n' "$APP_URL/api/health"
# Expect: health=200
```

If you ever see a 401 instead, the admin key is wrong. If you see a 000, your
network is blocking outbound HTTPS.

Quick auth check (expects `admin=200`):

```bash
curl -s -o /dev/null -w 'admin=%{http_code}\n' \
  -H "x-api-key: $ADMIN_API_KEY" \
  "$APP_URL/api/admin/stale-datasets?days=30&limit=1"
```

## First sign-in

The visible login uses an authenticated local VNC display. Set its password
once in the WSL Ubuntu terminal; type the password there, never in chat:

```bash
sudo apt update && sudo apt install -y tigervnc-standalone-server novnc python3-websockify
mkdir -p ~/.vnc && chmod 700 ~/.vnc && vncpasswd && chmod 600 ~/.vnc/passwd
```

The canonical operator starts/checks the display and pauses after printing its
noVNC URL. Open that URL, connect, and verify that the remote desktop responds.
Type `READY` and press Enter in the operator terminal; a bare Enter does not
start login. VNC and noVNC bind to
WSL loopback, and no VNC port is forwarded publicly.

For a manual first sign-in, start the display and open the printed URL before
running the command below:

```bash
cd ~/cpf/coin-price-finder-agent
source .venv/bin/activate
set -a; source .env.surface; set +a
bash scripts/terapeak-display.sh start
export DISPLAY=":${TERAPEAK_VNC_DISPLAY:-1}"
python3 scripts/terapeak-export.py --login
```

A real Chromium window will appear in noVNC. Sign in to eBay manually, resolve
permitted login CAPTCHA/2FA, then press Enter in the launching terminal.
Leave the browser open: the helper opens Research once if necessary and waits
up to 600 seconds for a visible Research search input on the eBay Research
page. A recognizable manual verification page, including `/splashui/captcha`,
stays visible even when it mentions a security measure or unusual activity.
During interactive login only, a completed HTTP 403 response is allowed when
its text identifies human verification on an allowed HTTPS eBay host; an
ordinary sign-in URL is not sufficient. You may operate that page manually;
the helper does not solve, refresh, or retry it. Explicit access denials,
HTTP 429, and hard security-page warnings (including identifiable hard
warnings in completed, trusted HTTP 403s) still persist Cooldown and stop
with exit 2. If the initial trusted sign-in document returns a completed
but unrecognized 403, the terminal prints `[risk:WAITING]`. Use the reload
button in the browser **inside noVNC**, not in the outer Chrome window.
You have 120 seconds for a new, successful main document to become ready on
`https://signin.ebay.com`, `https://www.ebay.com`, or `https://ebay.com`
(effective port 443). After it is ready, finish signing in and press Enter
in the terminal. The helper checks the live sign-in page and queued navigation
evidence again before Research verification. A generic warning at that point
stops for manual review without changing Cooldown. The helper never refreshes
automatically. Other inconclusive 403s, a recovery timeout, or a main-document
redirect outside those origins stop with exit 2 and leave Cooldown unchanged,
even if a later page looks ready. Explicit denials, rate limits, and identifiable
hard warnings still take precedence.
Unconfirmed access times out without saving cookies. If verification returns
during cookie retrieval, it must clear within the same 600-second deadline
and cookies are retrieved again before writing.
Only confirmed Research access writes `$COOKIE_FILE`; the helper then closes
the browser itself. There is no mandatory second login or second CAPTCHA.
This login-only distinction does not relax collection-time bot detection or
clear a previously persisted Cooldown.

Direct exporter entrypoints enforce the persisted risk state: ad-hoc collection
is allowed only in `Normal`; `Elevated` collection requires the canonical H/W
operator's bounded pacing gates. Recovery login is blocked until Cooldown
expires. A recovery login does not clear Cooldown; complete the canonical
operator's live cookie probe and state reset before collecting.

> **Do not** copy this file into the repo. The whole point of the env override
> is that the laptop's cookies stay on the laptop -- moving them between
> machines is exactly what trips Akamai.

## Daily use

### Canonical startup (deterministic)

Use the operator wrapper instead of ad-hoc command chains. It enforces a
strict sequence and writes run state to `cache/terapeak-startup-state.json`.

The wrapper auto-resolves Python in this order:
1. Active venv (`$VIRTUAL_ENV/bin/python`)
2. `.venv-u24b/bin/python`
3. `.venv-u24/bin/python`
4. `.venv/bin/python`
5. system `python3`

It also enforces a single-instance lock (`cache/terapeak-operator.lock`) so
you cannot accidentally launch overlapping operator runs.

#### Visible Windows/VS Code handoff

Use the checked-in `.vscode/tasks.json` tasks on Windows with `Ubuntu-24.04`:

1. For a first handoff check, run **Tasks: Run Task** ->
   **Terapeak: verify visible terminal (no services)**. It must print
   `TERMINAL_INPUT_READY_PRESS_ENTER`; press Enter in that terminal and verify
   `TERMINAL_HANDOFF_OK`. This starts no services or login.
2. For an authorized run, select **Terapeak: H operator (visible login and loop)**.
   It runs the canonical launcher with `--loop` from the open checkout in one
   dedicated, revealed terminal. Do not start a second copy.
3. Open its exact printed noVNC URL in ordinary Chrome. Enter the VNC password
   privately. Before telling the user to continue, verify the authenticated
   remote desktop is visible and responds to input; a loaded Chrome tab,
   noVNC controls, or ready listeners do not count. If the coordinator cannot
   verify it, report `WAITING` at the display handoff. Once verified, the user
   types `READY` and presses Enter in the terminal to open eBay inside noVNC.
   After signing in, a separate Enter begins bounded Research verification.
   Neither chat confirmation nor a tool's task-launch result sends Enter.

The coordinating assistant uses the VS Code task API, not a noninteractive
shell call or a separate Command Prompt. With the task tools, the IDs are
`process: Terapeak: verify visible terminal (no services)` and
`process: Terapeak: H operator (visible login and loop)`. The assistant opens
Chrome and observes stage output; the user handles passwords and terminal
Enter prompts. If a visible interactive terminal or connected browser cannot
be verified, stop at that named stage rather than inventing another launcher.
Other supported Ubuntu installations must explicitly select their own distro;
do not silently substitute the default WSL distro.

```bash
# One pass, interactive login included
bash scripts/terapeak-operator.sh

# Normal continuous freshness-only operation, with interactive login
bash scripts/terapeak-operator.sh --loop

# Explicit cookie reuse; only when login is not requested and risk gates permit.
# Each pass blends fixed 15x P0.1 + randomized 15-20x non-P0.1.
bash scripts/terapeak-operator.sh --no-login --loop

# Smoke-test blended queue selection only (no scraping):
node scripts/generate-freshness-report.js --stale 15
python3 scripts/terapeak-export.py --dry-run \
  --backlog cache/freshness-report.json \
  --mixed-p01-fixed 15 --mixed-extra-min 15 --mixed-extra-max 20
```

The wrapper always does:
1. `terapeak-startup-preflight.sh --mode login`
2. Starts and verifies authenticated VNC/noVNC, waits for confirmation that
  the noVNC page is open, then runs `terapeak-export.py --login` (unless
  `--no-login`)
3. `terapeak-startup-preflight.sh --mode loop`
4. `run-surface-freshness-loop.sh --skip-deep --skip-probe --fallback-tiers all --exit-on-drained`
   (the last two flags are omitted with `--no-fallback`)

Normal defaults are 30-35 terms and a 600-second post-pass pause. Elevated
uses 15-20 terms and a minimum 900-second wall-clock pacing gate, not necessarily
900 additional seconds after pass completion. Hard-challenge Cooldown defaults
to 7200 seconds plus guarded recovery. `--pause-between 900` explicitly selects
a 900-second Normal pause; it is not the default and does not replace Cooldown.

Display readiness verifies ownership/authentication configuration, HTTP, and a
valid RFB greeting within two seconds. It does not authenticate a browser client
or prove framebuffer responsiveness; the visible confirmation remains required.
If HTTP works but the RFB check fails, stop before login and preserve the display
for diagnosis. Do not repeatedly restart it or alter bindings/authentication.
The November 2026 freeze was confirmed as an Xtigervnc user-space CPU spin
before its RFB greeting; that symptom alone does not establish its cause.
Stack diagnosis requires an explicitly approved, bounded debugger attachment,
with no frame arguments, locals, credential reads, or memory dumps.

#### Offline consecutive-pass acceptance

From the checkout in Ubuntu-24.04, run:

```bash
npm test -- --runInBand --runTestsByPath __tests__/terapeakDrainedOperators.test.js
```

The consecutive-pass case runs the real H launcher, pass parser, risk-state
transitions, Elevated wait, and exporter gate against a temporary project.
Display/login and external collection actions are simulated; no real service,
browser, cookie jar, operator cache, or network is used. One shared virtual
wall clock controls timestamps, sleep, and gate calculations across processes.
Sleep deliberately advances only half its requested duration.

The first productive pass moves Normal to Elevated on three soft signals.
The exporter gate rejects an immediate second pass, then the operator's wait
converges on 900.5 virtual seconds before admitting the second productive
pass. Its clean result returns Elevated to Normal. A third, empty/drained
pass terminates the otherwise continuous loop cleanly. The test checks the
pass ledger, batch bounds, gate reservation timestamp, and final state.
This is simulated operational acceptance evidence, not proof that the real
VNC freeze or live eBay login is repaired.

#### P3 fallback and the `drained` exit (#330H)

By default the operator fills batch slots that P0 to P2 leaves empty from five
P3 tiers, in this order and only after every eligible item of the higher tiers
has been picked for the pass: `probe-with-data`, `near-viable`, `probe-no-data`
(one attempt each), `thin-low`, `confirmed-thin`. P0.1 items beyond the fixed
share take open slots before any fallback item. Batch size and pacing do not
change, so a pass with a short P0 to P2 queue sends the usual number of requests
rather than idling. Generic benchmark items are never selected: a dataset whose
search term contains the word "Generic" (for example "American Gold Eagle 1oz
Generic") is tagged `generic` in the freshness report, because Terapeak answers
those synthetic terms with no results for most of them.

When a valid report (generated within the last 120 minutes; the operators
regenerate it before every exporter call) has no eligible dataset in P0 to P2 or any
tier, the exporter exits 20. The operator records that pass as a completed
zero-coin pass, leaves the risk state and Cooldown handling unchanged, writes the
state `drained` (status `ok`) to `cache/terapeak-startup-state.json`, prints
`Queue drained`, and exits 0. Nothing should restart it in a loop: a drained run
ends until datasets age back into the queue (the 14-day recently-confirmed-stale
window) or new coins are added. An invalid report (generator failure, no
datasets, or older than 120 minutes) is an error, not a drain. A run narrowed
with `--focus`, `--coin-type`, `--filter`, `--priority-include` or
`--priority-exclude` never reports drained.

- `--no-fallback` restores the previous behavior (no fallback tiers, no drained
  exit).
- `--include-thin` mixes all of P3 into the draw as before; it turns the tiers
  off but keeps the drained exit, with generic benchmark items not counting as
  eligible work.
- The exporter prints `Fallback pool:` and `Fallback fill:` lines (plus
  `P0.1 surplus fill:` when surplus P0.1 items took open slots) and, on its own
  line after each dataset's upload outcome, one
  `[yield] tier=<tier|primary> appended=<rows> term=<term>` line. If a
  no-valid-comps rejection sets the CSV aside after that line, a second line with
  `appended=0` follows and the parser keeps the last line per term.
  `appended` is the number of rows the merge added to the dataset CSV; the
  upload `new` count overstates fresh rows (the whole merged file is uploaded),
  so compare tiers on appended rows. The pass record carries `fallback_filled`,
  `tier_yield` and `drained`.
- Headless scrapes: Terapeak lists some older and thin-market sales without an
  Item Title or Item ID. For a fallback dataset whose scrape has neither on any
  row, the exporter prints `HEADLESS (N rows without Item Title or Item ID; not
  merged or uploaded)`, moves the file to `cache/terapeak-rejected/`, reports the
  dataset as no data (so it goes dormant after repeated attempts) and continues
  through the normal delay, coffee break and progress save. After more than three
  consecutive headless scrapes with no successful upload in between it prints a
  `[dataset] WARN ... systemic` line and stops reporting no data. The line is not a `NO EXPORT` line, so it is not a soft-risk signal, and it
  does not count toward the no-comps cluster stop. P0-P2 datasets keep the old
  path: merge, upload, and a 422 counts toward the cluster stop, which still
  catches a systemic export or parser fault. Status shows the coin as
  `NO DATA (headless)`.
- Yield gate: before reading the backlog the exporter reads the last three passes
  that used each fallback tier, counting only passes from the last 7 days, from
  `cache/terapeak-runs/passes.jsonl` (`tier_attempted`, `tier_productive`). If a
  tier had at least 30 attempts and
  fewer than 15% of them kept rows, it prints `Fallback gate: <tier> suspended:
  ...` and leaves the tier out of the pool until 7 days after its newest
  evidence. When every remaining tier is suspended the run drains (exit 20) with
  `DRAINED: nothing eligible in P0-P2 or an active fallback tier (suspended by
  the yield gate: <tiers>)`; the operator state message is the generic drained
  text. An out-of-range rate (not between 0 and 1) is an error for the option
  (exit 2) and a warning plus the default for the environment variable.
  Tune with `--fallback-gate-min-rate RATE` or the environment variable
  `TERAPEAK_FALLBACK_GATE_MIN_RATE` (default 0.15; 0 disables); the operators
  use the default, so set the variable in the env file to change it.
- US type seed (#334H): `data/research/us-type-seed.json` lists search terms for
  US types and Mint sets with no dataset. Seeding is off until a machine opts in
  with `TERAPEAK_US_SEED_PHASE` (0 = the probe set, up to 3; `off` or
  unset disables), so W and H never probe the same terms at once. The freshness
  report adds the terms whose phase is at most that value as missing datasets,
  which queue as P2 `initial-fetch` ahead of the P3 fallback tiers. The exporter
  guarantees seed items at most `TERAPEAK_US_SEED_MAX_PER_PASS` (default 5, or
  `--us-seed-max-per-pass N`) of the non-P0.1 slots each pass so a large phase
  cannot crowd out P0 refreshes; slots P0-P2 cannot fill go to more seed items
  before any fallback tier. For #335H, wait until the server import guards
  are deployed, then start H with `TERAPEAK_US_SEED_PHASE=0` from current,
  non-archived `main`. Phase 3 is cumulative, not probe-only. After a
  successful fresh metadata sync, run `node scripts/us-type-seed-status.js --phase 0`
  and record usable sold comps per target; the report counts stored rows, not
  verified comparables. Review thin, mixed, or unverified results before
  enabling the next phase; do not promote a group based on a single passing
  target (at least 10 matching sales). All four modern proof pilot terms
  (#335H) are already in phase 0; raising the phase does not expand the pilot.
  Import rejects pilot rows that lack matching, unambiguous silver or clad
  evidence in the listing title. A search term alone does not establish
  composition; copper-nickel in the title is treated as clad for this pilot.
  The mint-specific 1942 and 1950 Jefferson nickel keys also require matching
  mint evidence; the 1942 keys require copper-nickel or Type 1 evidence.
  Before adding more modern proof terms, verify the imported rows are individual
  ungraded proofs of the right design and composition, and confirm that pricing
  uses the matching sold comps without mixing issues.
  A seeded term that returns no data is searched twice before it goes
  dormant (dormancy needs two no-data reports), and dormancy expires after 60
  days, so a term that never has data is retried about every 60 days. A term with
  a CSV on disk but no app entry (usually a failed upload) is skipped and named in
  a warning. Seeds are skipped when the synced meta file has no datasets, so a
  failed meta sync still produces an invalid report. Nothing is written to
  `terapeak-meta.json` by the seed itself. Report counts (Missing, untested, P2)
  include the seeded entries, and seeded yields are logged under the `primary` tier.

If preflight fails, fix the reported issue first; do not continue with manual
startup commands.

If no project venv is found and system python is missing dependencies, create
or update a repo venv first:

```bash
python3 -m venv .venv-u24
source .venv-u24/bin/activate
pip install playwright requests
python3 -m playwright install chromium
```

### Legacy alternative: `scripts/cpf-go` (#258)

Historical bootstrap/alternative tooling, not the canonical daily operator.
It is not an alias for `terapeak-operator.sh`: it may switch to a home-directory
clone, update/install dependencies, and use different defaults. Do not substitute
it for the guarded visible-terminal procedure above. The examples below document
legacy options, not the recommended startup or a Cooldown recovery path.

> **Meta sidecar auto-sync (#259; merge commit reads #253):** before each freshness pass,
> `run-surface-freshness-loop.sh` pulls the canonical
> `data/terapeak-meta.json` from Azure
> (`GET /api/admin/terapeak-meta`, auth via `ADMIN_API_KEY`) and atomically
> replaces the local copy. Without this step the local sidecar is git-frozen
> and the freshness classifier keeps re-targeting already-scraped coins,
> making the loop appear to make zero progress. If the sync fails (no key,
> non-200, non-JSON, transport error) the loop logs a `[warn]` and continues
> with the existing on-disk copy. Look for the
> `== Sync terapeak-meta.json from $APP_URL ==` line in the log to confirm
> it ran.

```bash
# First run on a fresh machine (clones repo, installs everything, opens login
# browser, runs one pass):
~/cpf-go

# Re-use existing cookies (no browser), single pass:
scripts/cpf-go --no-login

# Continuous backlog drain until completion or the first hard challenge:
scripts/cpf-go --no-login --loop --skip-deep \
  --page1-batch 25 --pause-between=600

# Focused pass on one coin family (refreshes cookies first), then drain
# the general P0 backlog in a loop:
scripts/cpf-go --skip-deep --include-thin \
  --focus "1oz.*libertad.*proof|libertad.*1oz.*proof" --page1-batch 40 \
  && sleep 600 \
  && scripts/cpf-go --no-login --loop --skip-deep \
       --page1-batch 25 --pause-between=600
```

Flags consumed by `cpf-go` itself:

| Flag | Default | Purpose |
|------|---------|---------|
| `--no-login` | login on | Reuse existing cookie jar; skip the interactive Playwright login. |
| `--loop` | off | Keep re-running `./surface` until it exits non-zero (bot block, end of backlog, etc.). |
| `--pause-between=SEC` | `300` | Seconds to sleep between loop passes. Recommended >=600 for overnight runs. |

Any other flags are forwarded to `./surface` (and then
`run-surface-freshness-loop.sh`). The most common forwarded flags are:

| Flag | Purpose |
|------|---------|
| `--skip-deep` | Skip the deep-pagination stage (sales-aggregator.py). Page-1 only. |
| `--include-thin` | Include P3 monitor / evidence-probe entries in the backlog. |
| `--fallback-tiers LIST\|all` | Mixed backlog mode: fill slots P0-P2 leaves empty from the named P3 tiers, in order (`all` = `probe-with-data, near-viable, probe-no-data, thin-low, confirmed-thin`). Operators pass `all` by default (#330H). |
| `--exit-on-drained` | Mixed backlog mode: exit 20 when a valid report has nothing eligible in P0-P2 or any tier. Operators pass it by default and treat exit 20 as a clean `drained` stop. |
| `--page1-batch N` | Number of terms per page-1 batch (default 15). |
| `--batch-min N` | Minimum randomized total page-1 picks per pass when `--page1-batch` is not explicitly set (default 30). |
| `--batch-max N` | Maximum randomized total page-1 picks per pass when `--page1-batch` is not explicitly set (default 35). |
| `--deep-limit N` | Number of terms per deep-pagination batch (default 10). |
| `--focus "REGEX"` | Filter the backlog to terms matching `REGEX` (case-insensitive). |
| `--coin-type NAME` | Built-in alias (`libertads`, `morgans`, `eagles`, `pandas`, `lunars`, `barbers`). |

Operator log outputs:
- Run log: `cache/terapeak-operator-<RUN_ID>.log`
- Per-pass logs (persistent across restarts): `cache/terapeak-operator-passes/<RUN_ID>/pass-XXXX.log`
- Shared pass telemetry: `cache/terapeak-runs/passes.jsonl`
- Validate telemetry: `python3 scripts/validate-pass-telemetry.py cache/terapeak-runs/passes.jsonl`

#### Operational guardrails

- **Risk-state contract:** [anti-bot-operations.md](../memory/anti-bot-operations.md)
  defines the canonical Normal, Elevated, Challenged, and Cooldown states.
- **Loop exit condition:** the first explicit hard challenge stops the exporter
  and operator with a nonzero exit and persists Cooldown. It does not retry the
  challenged page. The H operator also exits nonzero if the Elevated pacing
  wait does not elapse (unreadable inputs or no progress). Both operators also
  stop, without changing the risk state, after a pass that logs
  `[parse] WARN no_comps cluster` (see
  [anti-bot-operations.md](../memory/anti-bot-operations.md) item 7): check
  whether the Terapeak export format or the server CSV parser changed before
  restarting.
- **Akamai cooldown:** once eBay serves a `/splashui/captchaP` challenge, the
  operator enforces at least a two-hour wait by default. Restart requires an
  interactive login and a successful live probe. Longer waits may be needed.
- **Rollback:** `TERAPEAK_RISK_STATE_ENABLED=0` disables stateful decisions but
  retains signal telemetry and the immediate hard-challenge stop. Use only for
  diagnosis, never to bypass Cooldown.
- **Two scrapers at once = instant CAPTCHA.** If a loop is running, kill it
  before starting a focused pass:
  ```bash
  pkill -f cpf-go              # stops the wrapper
  pkill -f run-surface         # stops the in-flight pass
  pkill -f terapeak-export     # stops the scraper itself
  pkill -f 'ms-playwright/chromium'   # closes the headed browser
  ```
- **Sleep prevention:** WSL2 idles down when no Linux processes are running,
  but a long-running scraper keeps it alive. Windows system sleep, however,
  pauses the VM. Plug in and run `powercfg /change standby-timeout-ac 0`
  from PowerShell before overnight runs.

#### Quick status check

```bash
# Are scraper processes still alive?
pgrep -af 'cpf-go|run-surface|terapeak-export|playwright' || echo 'idle'

# How many search terms have been touched this session?
python3 -c "
import json
d = json.load(open('cache/terapeak_export_progress.json'))
print('completed:', len(d.get('completed', [])))
print('failed:   ', len(d.get('failed', [])))"

# How many actionable datasets remain in the backlog?
node scripts/generate-freshness-report.js --stale 15 >/dev/null
python3 -c "
import json
from collections import Counter
d = json.load(open('cache/freshness-report.json'))
c = Counter()
for it in d['datasets']:
    for a in it.get('actions', []): c[a] += 1
for k in ('refresh','initial-fetch','deep-paginate','evidence-probe'):
    print(f'{k:20s} {c.get(k, 0)}')"
```

#### Status report contract

Generate the report with `python3 scripts/operator-status.py` (read-only; reads `cache/terapeak-runs/`, the newest pass log and the operator log) and paste its output unmodified. Hand-built status text is out of policy (WASTE-LEDGER INC-023). When reporting scraper status in chat, the script prints this exact template, followed by a labelled cumulative run view:

```text
Pass N | Batch: XX coins | ~YY min

  Run totals: XXX coins | XXX new | XXX dups

  Coin                                New   Dups  Result
  ----------------------------------- ----  ----  -------
  1884-O Morgan Silver Dollar MS64     48    87   OK
  2015 Canada Goat Gold Lunar          --    --   NO DATA
  ...

  Batch total: XX new, XX dups, X no-export out of XX coins

  Queue: X,XXX stale | XXX ok | XXX dormant | XX deep-paginate pending

  Highlights: cookie/probe/risk transition, failures, ledger errors, server health, or none
```

Rules:
- `Batch` must come from either `Exporting N coins...` or `randomized --page1-batch=N`.
- `~YY min` is approximate. If pass is still running, print `in progress`.
- Per-coin rows include only `OK` and `NO DATA` outcomes.
- `Batch total` must aggregate only the current pass (or current partial pass if in progress).
- `Run totals` must aggregate coins, new rows, and duplicate rows across all passes in the current run.
- `Queue` must report only stale(refresh), ok, dormant, and deep-paginate counts.
- `Highlights` is mandatory; write `none` when no unusual event occurred.
- When a P3 fallback tier filled slots in the current pass or earlier in the run, the script adds `P3 fill: N slots this pass | M this run` and `Appended rows this pass: <tier> N (K items) | ...` between `Batch total` and `Queue`; a drained pass adds `queue drained: no eligible dataset in any tier` to `Highlights`. Paste them unmodified (#330H).
- Do not include the full freshness report body unless explicitly requested.

#### CRLF warning

`scripts/cpf-go` and other shell scripts **must** stay LF-only. CRLF line
endings cause bash to treat the trailing `\r` on `exec ./surface "$@"` as an
empty extra argument, which surfaces downstream as
`Unknown argument:` from `run-surface-freshness-loop.sh` and crashes the run.
The repo's `.gitattributes` enforces LF for `*.sh` and `scripts/cpf-go`. If
you ever hand-edit on Windows and see this error, fix with:

```bash
sed -i 's/\r$//' scripts/cpf-go
```

### Manual path (legacy)

If you need to drive each step yourself (e.g. debugging the login flow):

```bash
cd ~/cpf/coin-price-finder-agent
source .venv/bin/activate
set -a; source .env.surface; set +a

# 1. Pre-flight: is the session still good?
python3 scripts/cookie-health-check.py
case $? in
  0) echo "HEALTHY -- proceed" ;;
  1) echo "EXPIRED -- run --login then retry" ; exit 1 ;;
  2) echo "CHALLENGED -- wait a few hours, try again, then --login" ; exit 1 ;;
  3) echo "MISSING -- first-time setup" ; exit 1 ;;
esac

# 2. Run the scraper (example: 20 terms in one resume-aware batch)
python3 scripts/terapeak-export.py --batch 20
```

For a repeatable long-run loop, use:

```bash
bash scripts/run-surface-freshness-loop.sh --env-file ~/.env.surface

# Focus only on one coin family (examples):
bash scripts/run-surface-freshness-loop.sh --env-file ~/.env.surface --coin-type libertads
bash scripts/run-surface-freshness-loop.sh --env-file ~/.env.surface --focus "morgan|peace"
```

This wires freshness triage into page-1 refresh and deep pagination in one
command.

Notes:
- The loop uses `--limit` for page-1 batches (not `--batch`) to avoid
  resume-history skipping of valid backlog refresh candidates.
- `SAVED but upload failed` with HTTP 422 (`No valid comps found`) does not
  change metadata inside the import endpoint. The exporter recognizes that
  response and separately calls `POST /api/terapeak/report-no-data`, advancing
  dormant tracking through the explicit no-result route. When that CSV was
  created by the current run the exporter also moves it to the git-ignored
  `cache/terapeak-rejected/` (never deleting it) and prints
  `[dataset] <term>: no valid comps; reported as no data, moved unusable CSV to cache/terapeak-rejected/<file>`;
  a dataset file that already existed, or that another term merged into or
  changed after this run created it, is left in place. After more than three
  consecutive rejections in one run the exporter stops reporting no data
  (`[dataset] WARN ... look systemic`) until an upload succeeds, but still sets
  the CSV aside; genuine failures and `NO EXPORT` neither advance nor reset
  that count. Pass telemetry counts
  the coin as `empty` with `no_comps`, not as `failed`, and a pass where many
  coins are rejected this way logs `[parse] WARN no_comps cluster` (see
  `docs/memory/operator-status-format.md`).
- P3 monitor/evidence-probe entries are excluded from the uniform draw by
  default; the operators reach them only through the ordered fallback tiers
  described under "P3 fallback and the `drained` exit". Use `--include-thin`
  when you intentionally want P3 mixed into every pass, or `--no-fallback` to
  keep P3 out entirely.

### Upload mode (UPLOAD_MODE) -- #251

Direct `surface` / `run-surface-freshness-loop.sh` runs default to
`UPLOAD_MODE=blob` when unset. The canonical `scripts/terapeak-operator.sh`
wrapper defaults `UPLOAD_MODE=api` and exports it before invoking the loop.
The exporter (`terapeak-export.py`) supports three modes:

| Mode  | Behavior                                                                                     | Ingestion latency                                                |
|-------|----------------------------------------------------------------------------------------------|------------------------------------------------------------------|
| `api` | POST every CSV to `APP_URL/api/terapeak/import`. Immediate import + dormancy progression.    | Immediate.                                                       |
| `blob`| Upload to Azure Blob only. No API fallback. Errors if blob env vars are missing.             | Deferred until server startup or explicit `/api/terapeak/reimport`. |
| `auto`| Legacy: blob first if configured, else API.                                                  | Mixed -- not recommended for daily ops.                          |

Local-ops profile (recommended): use `bash scripts/terapeak-operator.sh`
and leave `UPLOAD_MODE` unset (operator defaults to `api`), while keeping
`TERAPEAK_BLOB_ACCOUNT` / `TERAPEAK_BLOB_CONTAINER` unset. Bulk-backfill profile:
set `UPLOAD_MODE=blob` plus blob env vars and follow up with a manual call to
`POST /api/terapeak/reimport`.

Set `VERIFY_IMPORT=1` to surface explicit warnings whenever the upload path
cannot confirm immediate ingestion (always the case in blob mode).

## When the session goes stale

Symptoms:
- `cookie-health-check.py --probe` returns CHALLENGED.
- Scraper logs show `/splashui/captchaP` redirects.
- Persistent 401s from `/api/terapeak/import` (different cause, but check both).

Recovery, in order:
1. `python3 scripts/terapeak-export.py --login`. Solve CAPTCHA in the headed
   window. New jar overwrites `$COOKIE_FILE`.
2. If CAPTCHA keeps re-appearing immediately after solving, **stop**. Your IP
   is on a temporary Akamai blocklist. Wait 6-24h.
3. Never copy a Codespace-sourced jar onto the Surface (or vice versa) to
   "fix" it -- you will permanently degrade trust on the receiving machine.

## Operational rules

- One cookie jar per machine. Always. Enforce via distinct `COOKIE_FILE`
  paths.
- Run the cookie-health-check before every batch. The probe (`--probe`)
  costs one Terapeak quota unit; the offline check is free.
- Use the canonical operator defaults: randomized 30-35 term Normal passes and
  bounded 15-20 term Elevated passes. Do not increase them after a challenge.
- If you're going to be off the laptop for >7 days, plan to re-login on
  return. Persistent identity tier survives, but Akamai short-tier tokens
  expire and the bot-management state may not transfer cleanly.
