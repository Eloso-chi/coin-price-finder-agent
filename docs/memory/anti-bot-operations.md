# Terapeak Anti-Bot Operations

This is the canonical #284H risk-state and escalation contract for local and
Codespace Terapeak operators. Runbooks may summarize it but must not define
different state names or transitions.

## Risk states

| State | Meaning | Operator behavior |
|---|---|---|
| Normal | Cookies are healthy and no risk cluster is present. | Use the configured randomized batch and pause range. |
| Elevated | One pass contains at least three soft signals such as timeouts, browser crashes, or `NO EXPORT` outcomes (a `HEADLESS` fallback skip is not a soft signal). | Use 15-20 terms and at least a 900-second pause, measured on the wall clock the exporter gate uses (the H operator, `terapeak-operator.sh`, waits via `_terapeak_risk.py wait-elevated-pause`; the W Codespace operator still uses a fixed sleep, tracked as #329H). One clean pass (exit 0 and at least one coin attempted) returns to Normal; a pass that attempted nothing or exited non-zero leaves Elevated unchanged. |
| Challenged | Collection encounters an explicit bot block, unusual-activity page, CAPTCHA/hCaptcha, splash challenge, or HTTP 403/429. Interactive login has the narrowly scoped human-verification exception below. | Transient decision state only. Stop the pass immediately; do not retry. |
| Cooldown | Persisted stop state entered from Challenged. | Launch no scraper browser until the wait, re-login, and live-probe gates all pass. |

The executable hard-signal transition is logged as `state_after=Cooldown` with
`transition_reason=hard_challenge_signal`; the reason represents the
Challenged decision between the prior state and persisted Cooldown.

## Escalation and recovery

1. Soft-signal clusters move Normal to Elevated. Continue only with bounded
   smaller batches and longer pauses.
2. Any hard challenge moves the run through Challenged to Cooldown and stops
   the exporter and operator with a nonzero exit. The exporter persists the
   machine-specific Cooldown state at challenge detection, before releasing
   its action lock; the operator parser then records the pass telemetry.
3. Cooldown lasts at least `TERAPEAK_COOLDOWN_SECONDS` (default 7200 seconds).
4. Local restart requires an interactive login followed by
   `cookie-health-check.py --probe` returning HEALTHY.
5. Codespace restart requires a cookie file refreshed after the incident and
   the same live probe returning HEALTHY.
6. A failed gate leaves Cooldown active. Do not bypass the state file.
7. A pass whose pass record sets `no_comps_cluster` (a cluster of uploads the
   server rejected as HTTP 422 "No valid comps found": at least 3 coins, at
   least 30% of the batch, and at least twice the successful uploads) stops
   both operators with a nonzero exit. This is a data-quality stop, not a risk
   signal: it does not change the persisted risk state, start Cooldown, or
   require a re-login, and the transition the parser already recorded for that
   pass still applies. The check also runs when `TERAPEAK_RISK_STATE_ENABLED=0`.
   It exists because that pattern points at a Terapeak export-format change or
   a server CSV parser fault, and continuing would keep marking datasets as
   having no data. Investigate (rejected CSVs are in
   `cache/terapeak-rejected/`), then restart. The check fails closed: an
   unreadable pass summary also stops the operator.

Stateful behavior is enabled by default. Set
`TERAPEAK_RISK_STATE_ENABLED=0` only as a rollback during incident diagnosis;
telemetry continues to classify and record signals without adaptive state or
pacing changes. The first-hard-challenge stop remains a non-bypassable safety
invariant in rollback mode.

## Compliance guardrails

- Use only the authorized account, research surface, and data-access workflow.
- Respect applicable site terms, access limits, privacy obligations, and law.
- Do not automate CAPTCHA solving or bypass an access challenge.
- Do not rotate proxies, accounts, cookie jars, IP addresses, fingerprints, or
  machines to evade a block.
- Do not run parallel operators or retry while Cooldown is active.
- Do not collect or persist credentials, private account data, or unrelated
  personal information in logs or telemetry.
- A visible, user-solvable CAPTCHA encountered during the interactive VNC
   login flow may be solved manually by the authorized user. The login helper
   waits up to 600 seconds after terminal confirmation for an HTTPS eBay
   `/sh/research` page with a visible Research search input before saving cookies.
   Recognizable human-verification prompts, including `/splashui/captcha`,
   stay open rather than becoming hard stops solely because they mention a
   security measure or unusual activity. During this login-only handoff, a
   main-document HTTP 403 is permitted only when its completed response text
   identifies a manual challenge on an allowed HTTPS eBay host. A sign-in URL
   alone is not proof; script/head text does not establish a manual challenge.
   Explicit access denials override challenge wording. Confirmed denials,
   HTTP 429, and hard security-page warnings (including identifiable hard
   warnings in completed, trusted HTTP 403s) persist Cooldown and exit 2.
   A completed but unrecognized 403 on the initial trusted sign-in document
   (including generic retry/security wording alone) leaves the browser open
   for up to 120 seconds so the user can refresh it. Live warning and document
   checks run in a Chromium-isolated JavaScript world. The helper waits for a new
   successful main document on an allowed HTTPS eBay origin and does not
   navigate or retry on its own. Incomplete, unreadable, untrusted, or repeated
   inconclusive 403s stop with exit 2 and do not write risk state. A recovery
   timeout also stops without writing risk state. Observed hard blocks still
   take precedence, even if a later page looks ready.
   The helper opens Research at most once when needed and never refreshes a
   challenge. The user may operate the visible verification page manually;
   this does not authorize automated solving, refreshes, retries, or bypasses.
   Cookie saving rechecks Research access after cookie retrieval; if a manual
   challenge intervenes, it waits within the same deadline and retrieves fresh
   cookies only after Research is confirmed again. Closed browsers, timeouts,
   and unconfirmed access do not overwrite the cookie jar. This exception does
   not change collection detection, pacing, or an already persisted Cooldown.
- A workflow change affecting challenge detection, identity, pacing, or retry
  behavior requires the scraper risk/compliance PR checklist.

## Canonical operator defaults

| Profile | Command | Upload mode | Normal batch/pause | Cooldown re-login proof |
|---|---|---|---|---|
| H local WSL2 | `bash scripts/terapeak-operator.sh --loop` | `api` | 30-35 / 600s | Interactive `--login` in the operator |
| W Codespace | `bash scripts/terapeak-operator-codespace.sh` | Existing exporter environment | 30-35 / 600s +/- jitter | Cookie file modification after incident |
| Explicit bulk backfill | Purpose-built direct command | `blob` | Operator-defined, non-looping | Not a Cooldown bypass |

The H visible VS Code task runs the same `--loop` command, not a separate
operator. Normal's 600-second pause, Elevated's 900-second minimum pacing gate,
and hard-challenge Cooldown's 7200-second minimum are distinct; a configured
Normal pause does not change the latter gates.

Both operators emit pass records to `cache/terapeak-runs/passes.jsonl` and
coin records to `cache/terapeak-runs/coins.jsonl`.
