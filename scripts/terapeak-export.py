#!/usr/bin/env python3
"""
terapeak-export.py -- Semi-automated Terapeak CSV exporter

Automates the eBay Seller Hub Research (Terapeak) export workflow:
  Phase 1 (manual):  You log in via a visible browser. Cookies are saved.
  Phase 2 (automated): Script searches each coin, exports CSV, uploads to the app.

Usage:
  # First run -- opens browser for manual login, saves cookies:
  python3 scripts/terapeak-export.py --login

  # Export all coins (uses saved cookies):
  python3 scripts/terapeak-export.py --run

  # Export specific coins:
  python3 scripts/terapeak-export.py --run --filter "Morgan"
  python3 scripts/terapeak-export.py --run --filter "Libertad"

  # Export first 10 coins only:
  python3 scripts/terapeak-export.py --run --limit 10

  # Resume from where you left off after interruption:
  python3 scripts/terapeak-export.py --run --resume

  # Refresh stale data (refresh CSVs older than N days):
  python3 scripts/terapeak-export.py --run --refresh --max-age 14
  python3 scripts/terapeak-export.py --run --refresh --max-age 30 --filter "Morgan"

  # Exclude low-signal datasets (fewer than N comps in terapeak-meta.json):
  python3 scripts/terapeak-export.py --run --refresh --max-age 15 --min-comps 10

  # Dry run -- show what would be exported:
  python3 scripts/terapeak-export.py --dry-run

  # Check cookie freshness:
  python3 scripts/terapeak-export.py --check

Requirements:
  pip install playwright requests
  python3 -m playwright install chromium
"""

import argparse
import asyncio
import csv
import fcntl
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

SCRIPT_MODULE_DIR = Path(__file__).resolve().parent
if str(SCRIPT_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_MODULE_DIR))

from _terapeak_pacing import BASELINE, authorized_effective_profile, scale_range, scale_seconds, validate_profile
from _terapeak_risk import cooldown_remaining_seconds, load_state, write_state
from _explicit_weight import has_contradictory_weight_sources, has_contradictory_weights

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
except ImportError:
    print("ERROR: playwright not installed. Run: pip install playwright && python3 -m playwright install chromium")
    sys.exit(1)

try:
    import requests
except ImportError:
    print("ERROR: requests not installed. Run: pip install requests")
    sys.exit(1)

# ── Config ──────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent
PROJECT_DIR = SCRIPT_DIR.parent

# #250: COOKIE_FILE env override lets the same script run from multiple machines
# (e.g. Surface laptop on residential IP + Codespace as travel fallback) without
# their cookie jars colliding -- Akamai treats one persistent identity on two
# disparate IPs/fingerprints as a fraud signal and trips CAPTCHA.
# Keep the in-repo default (cache/ebay_cookies.json) so existing single-machine
# workflows are unchanged. Override with e.g. COOKIE_FILE=~/cpf/cookies-surface.json.
COOKIE_FILE = Path(os.path.expanduser(
    os.environ.get("COOKIE_FILE", str(PROJECT_DIR / "cache" / "ebay_cookies.json"))
))
PROGRESS_FILE = PROJECT_DIR / "cache" / "terapeak_export_progress.json"
DOWNLOAD_DIR = PROJECT_DIR / "cache" / "terapeak_downloads"
TERAPEAK_DIR = PROJECT_DIR / "data" / "terapeak"
CSV_DIR = TERAPEAK_DIR  # where to save exported CSVs

APP_URL = os.environ.get("APP_URL", "http://localhost:3000")
ADMIN_API_KEY = os.environ.get("ADMIN_API_KEY", "")

# Azure Blob config (for direct-to-blob upload, bypassing local server)
BLOB_ACCOUNT = os.environ.get("TERAPEAK_BLOB_ACCOUNT", "")
BLOB_CONTAINER = os.environ.get("TERAPEAK_BLOB_CONTAINER", "")

# Upload mode selection (#251 -- local vs codespaces parity)
#   api  -- POST every CSV to APP_URL /api/terapeak/import (default; deterministic;
#           triggers immediate import + freshness/dormancy progression).
#   blob -- Upload to Azure Blob only; ingestion is DEFERRED until the server's
#           startup blob import or an explicit POST /api/terapeak/reimport call.
#   auto -- Legacy behavior: blob first if configured, fall back to API.
UPLOAD_MODE = os.environ.get("UPLOAD_MODE", "api").strip().lower()
if UPLOAD_MODE not in ("api", "blob", "auto"):
    print(f"[warn] UPLOAD_MODE='{UPLOAD_MODE}' is invalid; falling back to 'api'.")
    UPLOAD_MODE = "api"

# Optional: when set to a truthy value, emit explicit warnings whenever the
# upload path cannot confirm immediate ingestion (e.g. blob mode).
VERIFY_IMPORT = os.environ.get("VERIFY_IMPORT", "").strip().lower() in ("1", "true", "yes", "on")

REQUESTED_PACING_PROFILE = validate_profile(os.environ.get("TERAPEAK_PACING_PROFILE", BASELINE))
_candidate_pacing_profile = validate_profile(os.environ.get("TERAPEAK_EFFECTIVE_PACING_PROFILE", BASELINE))
_risk_state_path = os.environ.get("TERAPEAK_RISK_STATE_FILE", "")
_persisted_risk_state = (
    load_state(_risk_state_path).get("state", "Cooldown")
    if _risk_state_path and os.path.isfile(_risk_state_path)
    else "Cooldown"
)
EFFECTIVE_PACING_PROFILE = authorized_effective_profile(
    REQUESTED_PACING_PROFILE,
    _candidate_pacing_profile,
    _persisted_risk_state,
    os.environ.get("TERAPEAK_PACING_PILOT_ID", ""),
)

# Auto-read keys from .env if not set in environment
if not ADMIN_API_KEY or not BLOB_ACCOUNT:
    env_file = PROJECT_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("ADMIN_API_KEY=") and not ADMIN_API_KEY:
                ADMIN_API_KEY = line.split("=", 1)[1].strip()
            elif line.startswith("TERAPEAK_BLOB_ACCOUNT=") and not BLOB_ACCOUNT:
                BLOB_ACCOUNT = line.split("=", 1)[1].strip()
            elif line.startswith("TERAPEAK_BLOB_CONTAINER=") and not BLOB_CONTAINER:
                BLOB_CONTAINER = line.split("=", 1)[1].strip()

EBAY_RESEARCH_URL = "https://www.ebay.com/sh/research"
EBAY_LOGIN_URL = "https://signin.ebay.com/ws/eBayISAPI.dll?SignIn"

# Human-like delays (seconds) -- staggered to avoid pattern detection
DELAY_BETWEEN_SEARCHES = (5, 12)   # base delay between coins
DELAY_AFTER_EXPORT = (2, 5)        # after clicking Export
DELAY_PAGE_LOAD = (2, 4)           # after navigation
DELAY_TYPING = (0.03, 0.10)        # per-character typing speed
DELAY_BEFORE_CLICK = (0.3, 0.9)    # pause before clicking a button
DELAY_MICRO = (0.15, 0.6)          # tiny pauses between actions

# Every N coins, take a longer "coffee break" to look natural
COFFEE_BREAK_EVERY = (20, 40)      # random interval
COFFEE_BREAK_DURATION = (15, 45)   # 15-45 second pause

import random
import math
import subprocess


def has_display():
    """Check if a graphical display is available (X11/Wayland)."""
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))

def rand_delay(range_tuple):
    """Sleep for a random duration within the given range."""
    time.sleep(random.uniform(*scale_range(range_tuple, EFFECTIVE_PACING_PROFILE)))


# ── Human mouse/scroll simulation ──────────────────────────
# Distil and similar fingerprinters track mouse trajectory, speed curves,
# and scroll behavior.  Teleporting the cursor is a dead giveaway.

def _bezier_point(t, p0, p1, p2, p3):
    """Cubic bezier interpolation at parameter t."""
    u = 1 - t
    return (u**3 * p0 + 3 * u**2 * t * p1
            + 3 * u * t**2 * p2 + t**3 * p3)


def human_mouse_move(page, target_x, target_y, steps=None):
    """Move mouse along a slightly curved bezier path to (target_x, target_y).
    Mimics natural hand tremor with small random offsets per step."""
    # Get current mouse position (default to a random spot if unknown)
    start_x = getattr(page, '_mouse_x', random.randint(100, 400))
    start_y = getattr(page, '_mouse_y', random.randint(100, 300))

    dist = math.hypot(target_x - start_x, target_y - start_y)
    if steps is None:
        steps = max(12, int(dist / 8) + random.randint(-3, 5))

    # Two random control points for a natural curve
    cp1x = start_x + (target_x - start_x) * 0.3 + random.uniform(-40, 40)
    cp1y = start_y + (target_y - start_y) * 0.2 + random.uniform(-30, 30)
    cp2x = start_x + (target_x - start_x) * 0.7 + random.uniform(-30, 30)
    cp2y = start_y + (target_y - start_y) * 0.8 + random.uniform(-20, 20)

    for i in range(1, steps + 1):
        t = i / steps
        # Ease-out curve: fast start, slow finish (like a real hand)
        t_ease = 1 - (1 - t) ** 2.2
        x = _bezier_point(t_ease, start_x, cp1x, cp2x, target_x)
        y = _bezier_point(t_ease, start_y, cp1y, cp2y, target_y)
        # Tiny tremor
        x += random.uniform(-1.5, 1.5)
        y += random.uniform(-1.5, 1.5)
        page.mouse.move(x, y)
        # Variable speed: faster in the middle, slower at endpoints
        speed = 0.003 + 0.012 * (1 - abs(2 * t - 1))
        time.sleep(speed + random.uniform(0, 0.005))

    # Snap to exact target at the end
    page.mouse.move(target_x, target_y)
    page._mouse_x = target_x
    page._mouse_y = target_y


def human_click(page, element):
    """Move mouse to element center with bezier path, then click."""
    box = element.bounding_box()
    if not box:
        element.click()
        return
    # Click slightly off-center (real users don't hit dead center)
    cx = box["x"] + box["width"] * random.uniform(0.3, 0.7)
    cy = box["y"] + box["height"] * random.uniform(0.35, 0.65)
    human_mouse_move(page, cx, cy)
    rand_delay((0.05, 0.15))
    page.mouse.click(cx, cy)
    rand_delay(DELAY_MICRO)


def human_scroll(page, direction="down", distance=None):
    """Scroll using mouse wheel events with variable speed, like a real scroll wheel."""
    if distance is None:
        distance = random.randint(250, 600)
    # Number of discrete wheel ticks
    ticks = random.randint(4, 10)
    per_tick = distance / ticks
    sign = 1 if direction == "down" else -1

    for _ in range(ticks):
        delta = per_tick * sign + random.uniform(-20, 20)
        page.mouse.wheel(0, delta)
        time.sleep(random.uniform(0.04, 0.18))

    # Tiny pause after scroll, like a human reading
    time.sleep(random.uniform(0.3, 1.0))


def human_idle(page):
    """Simulate a brief idle period -- human looking at the page. Occasionally
    wiggle the mouse a little."""
    idle_time = scale_seconds(random.uniform(1.5, 4.0), EFFECTIVE_PACING_PROFILE)
    end = time.time() + idle_time
    while time.time() < end:
        if random.random() < 0.3:
            # Small mouse wiggle
            dx = random.uniform(-30, 30)
            dy = random.uniform(-20, 20)
            cx = getattr(page, '_mouse_x', 640) + dx
            cy = getattr(page, '_mouse_y', 450) + dy
            cx = max(10, min(1260, cx))
            cy = max(10, min(880, cy))
            page.mouse.move(cx, cy)
            page._mouse_x = cx
            page._mouse_y = cy
        time.sleep(scale_seconds(random.uniform(0.3, 0.8), EFFECTIVE_PACING_PROFILE))


# ── Smart render waits (#198) ───────────────────────────────
# Replace blanket `time.sleep(3)` after page transitions with a selector-bounded
# wait. We wait up to `total_seconds` for the relevant DOM element to appear;
# if it arrives early we proceed immediately, otherwise we fall back to a
# fixed sleep covering the remaining budget. Worst-case wall-clock is exactly
# `total_seconds` -- identical to the original blanket sleep.
#
# Note (PR #67 review finding #2): we intentionally only key on positive-render
# selectors (results table / search input). Empty-results selectors were dropped
# because they're speculative and would inflate worst-case waits if they don't
# match the live DOM.

# Terapeak results table marker (set in EXTRACT_TABLE_JS, line 507).
_RESULTS_READY_SELECTOR = 'tr.research-table-header'

# Research-page UI marker for post-goto session verification.
_RESEARCH_PAGE_SELECTOR = (
    'input[placeholder*="keyword"], '
    'input[placeholder*="MPN"], '
    '#researchKeywords'
)


def _wait_for_selector_or_fallback(page, selector, total_seconds):
    """Wait up to `total_seconds` for `selector`, then sleep any remaining
    budget. Worst-case wall-clock == total_seconds (matches original blanket
    sleep). Returns True if the selector appeared, False if we fell back."""
    start = time.monotonic()
    try:
        page.wait_for_selector(selector, timeout=int(total_seconds * 1000), state="attached")
        return True
    except Exception:
        remaining = total_seconds - (time.monotonic() - start)
        if remaining > 0:
            time.sleep(remaining)
        return False


def wait_for_results_render(page, total_seconds=3.0):
    """Wait for the Terapeak results table to render after a search/pagination.
    Worst-case wall-clock == total_seconds. Returns True on selector hit."""
    return _wait_for_selector_or_fallback(page, _RESULTS_READY_SELECTOR, total_seconds)


def wait_for_research_page(page, total_seconds=3.0):
    """Wait for the Terapeak Research page UI (search input) to render after
    a navigation. Worst-case wall-clock == total_seconds."""
    return _wait_for_selector_or_fallback(page, _RESEARCH_PAGE_SELECTOR, total_seconds)


# Characters near each key on a QWERTY keyboard for realistic typos
_NEARBY_KEYS = {
    'a': 'sqwz', 'b': 'vghn', 'c': 'xdfv', 'd': 'sfecx', 'e': 'wrsdf',
    'f': 'dgrtcv', 'g': 'fhtyb', 'h': 'gjyun', 'i': 'ujko', 'j': 'hkuinm',
    'k': 'jloi', 'l': 'kop', 'm': 'njk', 'n': 'bhjm', 'o': 'iklp',
    'p': 'ol', 'q': 'wa', 'r': 'edft', 's': 'adwxz', 't': 'rfgy',
    'u': 'yhji', 'v': 'cfgb', 'w': 'qase', 'x': 'zsdc', 'y': 'tghu',
    'z': 'asx', '1': '2q', '2': '13qw', '3': '24we', '4': '35er',
    '5': '46rt', '6': '57ty', '7': '68yu', '8': '79ui', '9': '80io',
    '0': '9op',
}


def human_type(element, text, page=None):
    """Type text character by character with random delays, like a human.
    Occasionally makes a typo (nearby key), pauses, backspaces, and retypes.
    If page is provided, occasionally pause mid-word (like thinking).

    For long strings (>20 chars), pastes most of the text and types the
    last few characters -- mimics a common copy-paste-then-adjust pattern
    that real users exhibit when entering saved search terms.
    """
    # For long terms, paste the bulk and type the tail (natural copy-paste)
    PASTE_THRESHOLD = 20
    TAIL_LEN = random.randint(4, 8)
    if len(text) > PASTE_THRESHOLD and page:
        paste_part = text[:-TAIL_LEN]
        type_part = text[-TAIL_LEN:]
        # Clipboard paste (Ctrl+V / Meta+V)
        element.fill(paste_part)
        time.sleep(random.uniform(0.2, 0.5))
        # Place cursor at end and type remaining chars naturally
        element.press("End")
        time.sleep(random.uniform(0.1, 0.3))
        text = type_part  # fall through to char-by-char loop below

    for i, ch in enumerate(text):
        # ~4% chance of typo on letters/digits (skip spaces and punctuation)
        if ch.lower() in _NEARBY_KEYS and random.random() < 0.04:
            # Type a wrong (nearby) key
            wrong = random.choice(_NEARBY_KEYS[ch.lower()])
            if ch.isupper():
                wrong = wrong.upper()
            element.type(wrong, delay=random.uniform(*DELAY_TYPING) * 1000)
            # Brief pause -- "oh wait, that's wrong"
            time.sleep(random.uniform(0.15, 0.45))
            element.press("Backspace")
            time.sleep(random.uniform(0.08, 0.2))
            # Now type the correct character
        element.type(ch, delay=random.uniform(*DELAY_TYPING) * 1000)
        # Occasional mid-word pause (thinking about what to type next)
        if page and random.random() < 0.06 and i > 0:
            time.sleep(random.uniform(0.3, 0.8))
    rand_delay(DELAY_MICRO)


# ── Cookie Management ───────────────────────────────────────
def save_cookies(context, before_write=None):
    """Save browser cookies to disk."""
    COOKIE_FILE.parent.mkdir(parents=True, exist_ok=True)
    cookies = context.cookies()
    if before_write is not None:
        before_write()
    with open(COOKIE_FILE, "w") as f:
        json.dump(cookies, f, indent=2)
    print(f"  Saved {len(cookies)} cookies to {COOKIE_FILE}")


def load_cookies(context):
    """Load saved cookies into browser context."""
    if not COOKIE_FILE.exists():
        return False
    with open(COOKIE_FILE) as f:
        cookies = json.load(f)
    # Normalize for Playwright: sameSite must be Strict|Lax|None
    VALID_SAME_SITE = {"Strict", "Lax", "None"}
    for c in cookies:
        ss = c.get("sameSite", "")
        if ss not in VALID_SAME_SITE:
            # Map common Cookie-Editor values
            mapped = {"strict": "Strict", "lax": "Lax", "none": "None",
                      "no_restriction": "None", "unspecified": "Lax"}
            c["sameSite"] = mapped.get(ss.lower(), "Lax") if ss else "Lax"
        # Remove fields Playwright doesn't accept
        for key in ["hostOnly", "storeId", "id"]:
            c.pop(key, None)
    context.add_cookies(cookies)
    print(f"  Loaded {len(cookies)} cookies from {COOKIE_FILE}")
    return True


def check_cookies():
    """Check if saved cookies exist and are recent."""
    if not COOKIE_FILE.exists():
        print("No saved cookies found. Run with --login first.")
        return False
    mtime = datetime.fromtimestamp(COOKIE_FILE.stat().st_mtime)
    age_hours = (datetime.now() - mtime).total_seconds() / 3600
    print(f"Cookie file: {COOKIE_FILE}")
    print(f"Last saved: {mtime.strftime('%Y-%m-%d %H:%M:%S')} ({age_hours:.1f} hours ago)")
    if age_hours > 12:
        print("WARNING: Cookies may be expired. Run --login to refresh.")
        return False
    print("Cookies look fresh.")
    return True


# ── Progress Tracking ───────────────────────────────────────
def load_progress():
    """Load export progress (for --resume)."""
    if PROGRESS_FILE.exists():
        with open(PROGRESS_FILE) as f:
            return json.load(f)
    return {"completed": [], "failed": [], "last_run": None}


def save_progress(progress):
    """Save export progress."""
    PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
    progress["last_run"] = datetime.now().isoformat()
    with open(PROGRESS_FILE, "w") as f:
        json.dump(progress, f, indent=2)


# ── Search Terms ────────────────────────────────────────────
# Negative keywords appended to proof searches to exclude graded/slabbed results.
# These items are captured by their own graded-specific search terms instead.
PROOF_NEGATIVE_KEYWORDS = " -NGC -PCGS -graded -slab -certified"

# Pattern to detect proof search terms that are NOT already grade-specific.
# A term like "1986 Mexico 1oz Silver Libertad Proof" is raw-proof.
# A term like "1986 Morgan Silver Dollar MS65" is already grade-specific.
# Exclude "Proof Set" which are sealed government sets, not individual coins.
import re as _re
_GRADE_SUFFIX_RE = _re.compile(r'\b(MS|PR|PF|SP|AU|XF|EF|VF|VG|AG|FR|PO)\s*\d{1,2}\+?\s*$', _re.IGNORECASE)
_PROOF_COIN_RE = _re.compile(r'\bproof\b(?![\s\-_/]*set)', _re.IGNORECASE)


def get_search_terms():
    """Get search terms from existing CSV filenames in data/terapeak/."""
    terms = []
    for f in sorted(TERAPEAK_DIR.glob("*.csv")):
        meta = f.with_suffix(".meta")
        if meta.exists():
            term = meta.read_text().strip()
        else:
            term = f.stem.replace("_", " ")

        # Build search query: append negative keywords for raw proof coin searches
        # (not proof sets, not already-graded searches)
        search_query = term
        if _PROOF_COIN_RE.search(term) and not _GRADE_SUFFIX_RE.search(term):
            search_query = term + PROOF_NEGATIVE_KEYWORDS

        terms.append({
            "term": term,
            "filename": f.name,
            "search_query": search_query,
                "quarantined": has_contradictory_weight_sources(f.stem, term),
        })
    return terms


# ── CSV Merge (preserves deep-paginated data on refresh) ────
def _count_data_rows(path):
    """Rows with at least four columns, excluding the header; 0 when unreadable."""
    try:
        with open(path, "r", newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader, None)
            return sum(1 for row in reader if len(row) >= 4)
    except (OSError, csv.Error, UnicodeDecodeError):
        return 0


def _headless_row_count(path):
    """Data rows when every one lacks both Item Title and Item ID, else 0.

    Terapeak lists some older or thin-market sales without listing details; the server rejects a
    file made only of those rows as "no valid comps" (#328H).
    """
    try:
        with open(path, "r", newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = [cell.strip().lower() for cell in (next(reader, None) or [])]
            title_at = header.index("item title") if "item title" in header else 0
            id_at = header.index("item id") if "item id" in header else 1
            rows = 0
            for row in reader:
                if len(row) < 4:
                    continue
                title = row[title_at].strip() if len(row) > title_at else ""
                item_id = row[id_at].strip() if len(row) > id_at else ""
                if title or item_id:
                    return 0
                rows += 1
            return rows
    except (OSError, csv.Error, UnicodeDecodeError):
        return 0


# Rows the latest _merge_csv call added to the dataset file (0 when it kept the file as is).
_LAST_MERGE = {"appended": 0}


def _merge_csv(new_csv_path, existing_csv_path):
    """Merge new CSV rows into existing CSV, deduplicating by Item ID and
    title+price+date.  Returns the path of the merged file (always existing_csv_path).
    If the existing file doesn't exist, simply moves new_csv into place."""
    _LAST_MERGE["appended"] = 0
    if not existing_csv_path.exists():
        _LAST_MERGE["appended"] = _count_data_rows(new_csv_path)
        new_csv_path.rename(existing_csv_path)
        return existing_csv_path

    # Read existing rows
    existing_rows = {}  # dedup key -> row
    existing_ids = set()
    header = None
    with open(existing_csv_path, "r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        for row in reader:
            if len(row) < 4:
                continue
            item_id = row[1].strip() if len(row) > 1 else ""
            title = row[0].strip().lower()[:80]
            price = row[3].strip() if len(row) > 3 else ""
            date = row[2].strip() if len(row) > 2 else ""
            dedup_key = f"{title}|{price}|{date}"
            if item_id:
                existing_ids.add(item_id)
            existing_rows[dedup_key] = row

    # Read new rows and merge
    new_count = 0
    with open(new_csv_path, "r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        new_header = next(reader, None)
        if header is None:
            header = new_header
        for row in reader:
            if len(row) < 4:
                continue
            item_id = row[1].strip() if len(row) > 1 else ""
            title = row[0].strip().lower()[:80]
            price = row[3].strip() if len(row) > 3 else ""
            date = row[2].strip() if len(row) > 2 else ""
            # Skip if item ID already exists
            if item_id and item_id in existing_ids:
                continue
            dedup_key = f"{title}|{price}|{date}"
            if dedup_key in existing_rows:
                continue
            existing_rows[dedup_key] = row
            if item_id:
                existing_ids.add(item_id)
            new_count += 1

    # Shrink guard: refuse to write if merged result would be smaller than existing
    all_rows = list(existing_rows.values())
    existing_row_count = sum(1 for _ in open(existing_csv_path, encoding="utf-8")) - 1  # minus header
    if len(all_rows) < existing_row_count:
        print(f"    SHRINK GUARD: merged ({len(all_rows)}) < existing ({existing_row_count}) -- keeping existing")
        if new_csv_path.exists() and new_csv_path != existing_csv_path:
            new_csv_path.unlink()
        return existing_csv_path

    # Write merged result (sorted by date descending for readability)
    # Sort by sold date descending (column index 2)
    def sort_key(row):
        try:
            from datetime import datetime as _dt
            return _dt.strptime(row[2].strip().strip('"'), "%b %d, %Y")
        except (ValueError, IndexError):
            return datetime.min
    all_rows.sort(key=sort_key, reverse=True)

    with open(existing_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if header:
            writer.writerow(header)
        writer.writerows(all_rows)
    _LAST_MERGE["appended"] = new_count

    # Clean up temp file
    if new_csv_path.exists() and new_csv_path != existing_csv_path:
        new_csv_path.unlink()

    return existing_csv_path


# ── Upload to Azure Blob Storage ────────────────────────────
def upload_to_blob(csv_path):
    """Upload a CSV file directly to Azure Blob Storage.
    Returns (True, message) on success, (False, message) on failure."""
    if not BLOB_ACCOUNT or not BLOB_CONTAINER:
        return False, "Blob not configured (set TERAPEAK_BLOB_ACCOUNT + TERAPEAK_BLOB_CONTAINER)"
    try:
        from azure.storage.blob import BlobServiceClient
        from azure.identity import DefaultAzureCredential
    except ImportError:
        return False, "azure-storage-blob or azure-identity not installed"

    try:
        blob_name = os.path.basename(csv_path)
        url = f"https://{BLOB_ACCOUNT}.blob.core.windows.net"
        credential = DefaultAzureCredential()
        service = BlobServiceClient(
            url,
            credential=credential,
            connection_timeout=10,
            read_timeout=30,
            retry_total=0,
        )
        container = service.get_container_client(BLOB_CONTAINER)
        with open(csv_path, "rb") as f:
            container.upload_blob(blob_name, f, overwrite=True,
                                  content_settings={"content_type": "text/csv"})
        size_kb = os.path.getsize(csv_path) / 1024
        return True, f"blob:{blob_name} ({size_kb:.1f} KB)"
    except Exception as e:
        return False, f"Blob upload error: {e}"


# ── Upload to App ───────────────────────────────────────────
def upload_csv(csv_path, search_term, aggregation_meta=None):
    """Upload a CSV honoring UPLOAD_MODE.

    Modes (set via the UPLOAD_MODE env var):
      api  -- POST to APP_URL /api/terapeak/import. Immediate import +
              freshness/dormancy progression. Recommended default.
      blob -- Upload only to Azure Blob. Ingestion is DEFERRED until server
              startup blob import or a POST to /api/terapeak/reimport. No API
              fallback in this mode; failures are returned to the caller.
      auto -- Legacy: blob first if configured, fall back to API.

    aggregation_meta (optional dict): keys like page1At, deepAt, maxPageReached,
    lastRefreshAt to track aggregation depth per dataset.
    """
    # Pure blob mode -- explicit, no API fallback
    if UPLOAD_MODE == "blob":
        if not (BLOB_ACCOUNT and BLOB_CONTAINER):
            return False, ("UPLOAD_MODE=blob but TERAPEAK_BLOB_ACCOUNT/"
                           "TERAPEAK_BLOB_CONTAINER are unset")
        ok, msg = upload_to_blob(csv_path)
        if ok and VERIFY_IMPORT:
            print(f"    [verify] blob upload ok; ingestion DEFERRED until "
                  f"server startup or /api/terapeak/reimport ({msg})")
        elif ok:
            # Brief note so logs make the deferred nature obvious even without VERIFY_IMPORT
            print(f"    [blob mode] ingestion deferred -- run reimport to surface {msg}")
        return ok, msg

    # Auto (legacy) mode -- try blob first when configured, then API
    if UPLOAD_MODE == "auto" and BLOB_ACCOUNT and BLOB_CONTAINER:
        ok, msg = upload_to_blob(csv_path)
        if ok:
            if VERIFY_IMPORT:
                print(f"    [verify] auto-mode blob path succeeded; "
                      f"ingestion DEFERRED ({msg})")
            return True, msg
        # Blob failed -- fall back to server POST
        print(f"    [blob fallback] {msg}")

    # api mode (default) and auto-mode fallthrough -- POST to server
    url = f"{APP_URL}/api/terapeak/import"
    headers = {}
    if ADMIN_API_KEY:
        headers["x-api-key"] = ADMIN_API_KEY

    try:
        with open(csv_path, "rb") as f:
            files = {"file": (os.path.basename(csv_path), f, "text/csv")}
            data = {"searchTerm": search_term}
            # Include aggregationMeta fields if provided
            if aggregation_meta:
                for k, v in aggregation_meta.items():
                    if v is not None:
                        data[k] = str(v)
            resp = requests.post(url, files=files, data=data, headers=headers, timeout=30)

        if resp.status_code == 200:
            result = resp.json()
            imp = result.get("import", {})
            return True, f"{imp.get('newComps', '?')} new, {imp.get('duplicatesSkipped', '?')} dups"
        elif resp.status_code == 401:
            return False, "Auth failed -- set ADMIN_API_KEY env var"
        elif resp.status_code == 429:
            return False, "Quota exceeded"
        else:
            return False, f"HTTP {resp.status_code}: {resp.text[:200]}"
    except requests.exceptions.ConnectionError:
        return False, f"Cannot connect to {APP_URL} -- is the server running?"
    except Exception as e:
        return False, str(e)


import threading

# Last async upload result -- checked before starting the next coin
_last_upload_result = {"ok": None, "msg": None, "term": None, "thread": None}
_async_upload_timeouts = 0
_async_upload_disabled = False
ASYNC_UPLOAD_TIMEOUT_LIMIT = 2
ASYNC_UPLOAD_MAX_WAIT = 35


class UploadPipelineStalled(RuntimeError):
    pass


class CooldownPersistenceError(RuntimeError):
    """A hard challenge was detected but its mandatory stop state could not be saved."""


def upload_csv_async(csv_path, search_term, aggregation_meta=None, cleanup=False):
    """Start one background upload so it can overlap the next coin scrape."""
    drain_upload()
    if _async_upload_disabled:
        try:
            ok, msg = upload_csv(csv_path, search_term, aggregation_meta)
        finally:
            if cleanup:
                try:
                    Path(csv_path).unlink(missing_ok=True)
                except Exception:
                    pass
        if not ok:
            print(f"  [sync upload] {search_term}: failed -- {msg}")
        return {"term": search_term, "ok": ok, "msg": msg}

    active = _last_upload_result.get("thread")
    if active is not None and active.is_alive():
        raise RuntimeError("previous async upload must be drained first")

    def _worker():
        try:
            ok, msg = upload_csv(csv_path, search_term, aggregation_meta)
            _last_upload_result["ok"] = ok
            _last_upload_result["msg"] = msg
        except Exception as e:
            _last_upload_result["ok"] = False
            _last_upload_result["msg"] = str(e)
        finally:
            if cleanup:
                try:
                    Path(csv_path).unlink(missing_ok=True)
                except Exception:
                    pass

    _last_upload_result["term"] = search_term
    _last_upload_result["ok"] = None
    _last_upload_result["msg"] = None
    t = threading.Thread(target=_worker, daemon=False)
    _last_upload_result["thread"] = t
    t.start()
    return None


def drain_upload(timeout=10, log_result=True):
    """Finish and return the pending upload, enabling sync fallback if slow."""
    global _async_upload_timeouts, _async_upload_disabled

    t = _last_upload_result.get("thread")
    if t is None:
        return None

    t.join(timeout=timeout)
    timed_out = t.is_alive()
    term = _last_upload_result.get("term", "?")
    if timed_out:
        _async_upload_timeouts += 1
        print(f"  [async upload] {term}: timed out after {timeout}s")
        remaining_wait = max(0, ASYNC_UPLOAD_MAX_WAIT - timeout)
        t.join(timeout=remaining_wait)
        if t.is_alive():
            _async_upload_disabled = True
            raise UploadPipelineStalled(
                f"async upload for {term} still active after {ASYNC_UPLOAD_MAX_WAIT}s"
            )
        if _async_upload_timeouts >= ASYNC_UPLOAD_TIMEOUT_LIMIT:
            _async_upload_disabled = True
            print("  [async upload] repeated timeouts; using synchronous uploads for remainder of run")
    else:
        _async_upload_timeouts = 0

    result = {
        "term": term,
        "ok": _last_upload_result.get("ok"),
        "msg": _last_upload_result.get("msg", "?"),
    }
    _last_upload_result.update({"ok": None, "msg": None, "term": None, "thread": None})
    if log_result and not result["ok"]:
        print(f"  [async upload] {term}: failed -- {result['msg']}")
    return result


def _record_upload_result(result, progress):
    """Apply one completed async upload to counters and resume state."""
    if result is None:
        return 0, 0, 0
    term = result["term"]
    if result["ok"]:
        _note_upload_success(term)
        print(f"  [async upload] {term}: OK ({result['msg']})")
        progress.setdefault("completed", []).append(term)
        return 1, 1, 0

    print(f"  [async upload] {term}: failed -- {result['msg']}")
    _settle_failed_upload(term, result["msg"])
    progress.setdefault("failed", []).append(term)
    return 0, 0, 1


def _record_sync_upload_result(term, ok, msg, progress):
    """Apply one synchronous upload result; returns (success, uploaded, failed) deltas."""
    if ok:
        _note_upload_success(term)
        print(f"OK ({msg})")
        progress.setdefault("completed", []).append(term)
        return 1, 1, 0

    print(f"SAVED but upload failed: {msg}")
    _settle_failed_upload(term, msg)
    progress.setdefault("failed", []).append(term)
    return 0, 0, 1


def _note_upload_success(term):
    """A successful upload keeps its CSV and proves the server parser is working."""
    global _consecutive_no_comps, _consecutive_headless
    _new_dataset_paths.pop(term, None)
    _consecutive_no_comps = 0
    _consecutive_headless = 0


def _settle_failed_upload(term, msg):
    """A 422/no-valid-comps rejection is an empty scrape signal: report it so dormant
    tracking can converge, and set the unusable CSV aside. Any other failure keeps the CSV.

    More than NO_COMPS_BREAKER_LIMIT consecutive rejections look systemic (a Terapeak export
    format change or a server parser fault), not like empty markets, so from then on they are
    not reported as no data until an upload succeeds. The unusable CSV is still set aside
    (moved, never deleted) so it cannot be committed as dataset data."""
    global _consecutive_no_comps
    if not _is_no_valid_comps_error(msg):
        _new_dataset_paths.pop(term, None)
        return
    _consecutive_no_comps += 1
    if _consecutive_no_comps > NO_COMPS_BREAKER_LIMIT:
        print(
            f"  [dataset] WARN {term}: {_consecutive_no_comps} consecutive no-valid-comps rejections "
            "look systemic; not reporting no data until an upload succeeds"
        )
        _discard_no_comps_dataset(term, reported=False)
        return
    _report_no_data(term)
    _discard_no_comps_dataset(term)


# Consecutive 422 no-valid-comps rejections in this run; any successful upload resets it.
NO_COMPS_BREAKER_LIMIT = 3
_consecutive_no_comps = 0
# Consecutive headless fallback scrapes in this run; any successful upload resets it.
HEADLESS_BREAKER_LIMIT = 3
_consecutive_headless = 0


def _begin_run():
    """Reset run-scoped tracking at the start of an export run."""
    global _consecutive_no_comps, _consecutive_headless
    _new_dataset_paths.clear()
    _dataset_yield.clear()
    _consecutive_no_comps = 0
    _consecutive_headless = 0


# Dataset CSVs created (not merged into an existing file) during this run, keyed by
# search term, with a size/mtime fingerprint taken right after creation. A server 422
# "no valid comps" means the file holds nothing usable, so only these files are set
# aside, and only while they still match the fingerprint; a pre-existing dataset, or one
# another term has since merged into, is never touched. Files are moved to REJECTED_DIR
# (git-ignored cache/) rather than deleted, so a server-side parser regression stays
# debuggable. The commit helper refuses unusual files under data/terapeak/, so the
# quarantine must live outside that directory.
_new_dataset_paths = {}
REJECTED_DIR = PROJECT_DIR / "cache" / "terapeak-rejected"

# Rows each term's latest merge added to its dataset CSV (#330H yield). `printed` marks that the
# [yield] line is already in the log, so a later correction is only emitted when it has to be.
_dataset_yield = {}


def _emit_yield(term):
    """Print the term's [yield] line on its own line; the parser keeps the last line per term."""
    entry = _dataset_yield.get(term)
    if entry:
        print(f"  [yield] tier={entry['tier']} appended={entry['appended']} term={term}")
        entry["printed"] = True


def _stage_dataset(csv_path, dest, term):
    """Merge a fresh export into its dataset file and remember whether this run created it."""
    existed = dest.exists()
    merged = _merge_csv(csv_path, dest)
    _dataset_yield[term] = {"tier": "primary", "appended": _LAST_MERGE["appended"], "printed": False}
    if existed:
        # The file already held data (possibly another term's, after a filename collision):
        # it is no longer disposable for any term.
        for other, entry in list(_new_dataset_paths.items()):
            if entry["path"] == merged:
                del _new_dataset_paths[other]
    else:
        stat = merged.stat()
        _new_dataset_paths[term] = {
            "path": merged,
            "size": stat.st_size,
            "mtime_ns": stat.st_mtime_ns,
        }
    return merged


def _discard_no_comps_dataset(term, reported=True):
    """Set aside the unusable CSV this run created for `term`. Returns True if moved."""
    status = "reported as no data" if reported else "not reported as no data (systemic breaker)"
    entry = _new_dataset_paths.pop(term, None)
    if entry is None:
        print(f"  [dataset] {term}: no valid comps; {status}")
        return False
    path = Path(entry["path"])
    try:
        stat = path.stat()
    except FileNotFoundError:
        print(f"  [dataset] {term}: no valid comps; {status}, CSV already gone")
        return False
    except OSError as error:
        print(f"  [dataset] WARN {term}: no valid comps; {status}, could not inspect CSV {path.name}: {error}")
        return False
    if stat.st_size != entry["size"] or stat.st_mtime_ns != entry["mtime_ns"]:
        print(f"  [dataset] {term}: no valid comps; {status}, kept {path.name} (changed since this run created it)")
        return False
    stamp = datetime.now().strftime('%Y%m%dT%H%M%S%f')
    target = REJECTED_DIR / f"{path.stem}-{stamp}.csv"
    try:
        REJECTED_DIR.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise FileExistsError(f"{target.name} already exists")
        shutil.move(str(path), str(target))
    except OSError as error:
        print(f"  [dataset] WARN {term}: no valid comps; {status}, could not set CSV aside, {path.name} stays in data/terapeak/: {error}")
        return False
    print(f"  [dataset] {term}: no valid comps; {status}, moved unusable CSV to cache/terapeak-rejected/{target.name}")
    # The set-aside file no longer holds this term's rows; correct a [yield] line already logged.
    moved_yield = _dataset_yield.get(term)
    if moved_yield:
        moved_yield["appended"] = 0
        if moved_yield["printed"]:
            _emit_yield(term)
    return True


def _set_aside_headless(csv_path, term):
    """Move a scrape with no Item Title or Item ID on any row to the rejected directory."""
    name = re.sub(r"[^\w\-]+", "_", term).strip("_")[:80] or "dataset"
    target = REJECTED_DIR / f"{name}-{datetime.now().strftime('%Y%m%dT%H%M%S%f')}.csv"
    try:
        REJECTED_DIR.mkdir(parents=True, exist_ok=True)
        shutil.move(str(csv_path), str(target))
    except OSError as error:
        print(f"  [dataset] WARN {term}: could not set headless CSV aside: {error}")
        try:
            Path(csv_path).unlink()
        except OSError:
            pass


def _report_headless_no_data(term):
    """Report a headless fallback scrape as no data, unless too many in a row look systemic.

    Like the no-comps breaker: more than HEADLESS_BREAKER_LIMIT consecutive headless scrapes with no
    successful upload in between suggest a page-extraction fault rather than thin markets, so stop
    marking datasets dormant until an upload succeeds."""
    global _consecutive_headless
    _consecutive_headless += 1
    if _consecutive_headless > HEADLESS_BREAKER_LIMIT:
        print(
            f"  [dataset] WARN {term}: {_consecutive_headless} consecutive headless scrapes look systemic; "
            "not reporting no data until an upload succeeds"
        )
        return
    _report_no_data(term)


def _skip_headless_fallback(entry, csv_path, term, progress):
    """Handle a fallback dataset whose scrape has no Item Title or Item ID on any row.

    The server cannot use such a file, so it is set aside instead of merged and uploaded. Returns True
    when the scrape was handled; the caller counts it as failed and still runs the shared pacing tail.
    P0-P2 datasets are never skipped here: their 422 path feeds the no-comps cluster stop."""
    if not entry.get("_fallback_tier") or not csv_path:
        return False
    headless_rows = _headless_row_count(csv_path)
    if not headless_rows:
        return False
    print(f"HEADLESS ({headless_rows} rows without Item Title or Item ID; not merged or uploaded)")
    _set_aside_headless(csv_path, term)
    _report_headless_no_data(term)
    progress.setdefault("failed", []).append(term)
    return True


def _report_no_data(search_term):
    """Notify the server that Terapeak returned no results for this dataset.
    Increments noDataCount so the freshness triage can mark it dormant."""
    url = f"{APP_URL}/api/terapeak/report-no-data"
    headers = {"Content-Type": "application/json"}
    if ADMIN_API_KEY:
        headers["x-api-key"] = ADMIN_API_KEY
    try:
        resp = requests.post(url, json={"searchTerm": search_term}, headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            count = data.get("noDataCount", "?")
            if int(count) >= 2:
                # The term lets the pass parser attribute this line to the right coin
                # even when it prints after a later coin's line (async uploads).
                print(f"  (dormant: {count} consecutive empty attempts) [{search_term}]")
        else:
            print(f"  WARNING: report-no-data failed ({resp.status_code}): {resp.text[:120]}")
    except Exception as e:
        print(f"  WARNING: report-no-data request failed: {e}")


def _is_no_valid_comps_error(msg):
    """Best-effort classifier for upload responses that indicate zero valid
    parsed comps (HTTP 422 no-valid-comps)."""
    if not msg:
        return False
    low = str(msg).lower()
    return "http 422" in low and "no valid comps" in low


# ── Login Flow ──────────────────────────────────────────────
def allowed_manual_login_origin(url):
    try:
        location = urlsplit(url)
        return (
            location.scheme == "https"
            and location.hostname in ("www.ebay.com", "ebay.com", "signin.ebay.com")
            and location.port in (None, 443)
        )
    except ValueError:
        return False


def manual_login_page_state(url, body):
    """Keep human verification distinct from an explicit login access denial."""
    if not allowed_manual_login_origin(url):
        return "unconfirmed"
    location = urlsplit(url)
    path = location.path.lower()
    body = body.lower()
    if any(
        marker in body for marker in (
            "access denied", "access has been denied", "request denied",
            "request blocked", "request has been blocked", "you have been blocked",
            "you've been blocked", "temporarily blocked",
            "temporarily restricted", "too many requests",
            "account locked", "account suspended",
        )
    ):
        return "explicit_denial"
    if any(marker in path for marker in ("distil", "block")):
        return "hard_challenge"
    challenge_path = path.rstrip("/") in ("/captcha", "/splashui/captcha")
    manual_prompt = any(marker in body for marker in (
        "are you a human", "verify you are human", "verify you're human",
        "verify yourself", "press and hold", "press & hold",
        "complete the captcha", "enter the captcha",
    ))
    manual_verification = manual_prompt or (
        challenge_path and any(marker in body for marker in ("captcha", "human"))
    )
    if "unusual activity" in body and not manual_verification:
        return "hard_challenge"
    if "try again later" in body:
        return "generic_warning"
    if manual_verification:
        return "solvable_challenge"
    if "/splashui/" in path or "security measure" in body:
        return "generic_warning"
    if "signin" in location.hostname or "signin" in path:
        return "signin"
    return "pending"


class ManualLoginResponseText(HTMLParser):
    """Read completed response text without mistaking scripts for a challenge."""
    def __init__(self):
        super().__init__()
        self.ignored = []
        self.fragments = []
        self.remaining = 12000

    def handle_starttag(self, tag, attrs):
        if tag in ("head", "script", "style", "template", "noscript"):
            self.ignored.append(tag)

    def handle_endtag(self, tag):
        if tag in self.ignored:
            del self.ignored[self.ignored.index(tag):]

    def handle_data(self, data):
        if not self.ignored and self.remaining > 0:
            self.fragments.append(data[:self.remaining])
            self.remaining -= len(self.fragments[-1])


class ManualLoginPageChanged(RuntimeError):
    """Research access changed before the cookie file could be written."""


def manual_research_access_state(page):
    """Distinguish a visible login challenge from confirmed Research access."""
    body = page.inner_text("body", timeout=1000)[:12000]
    state = manual_login_page_state(page.url, body)
    if state in ("explicit_denial", "generic_warning"):
        return "hard_challenge"
    if state != "pending":
        return state
    path = urlsplit(page.url).path.lower()
    if path.rstrip("/") == "/sh/research" and page.locator(
        _RESEARCH_PAGE_SELECTOR
    ).first.is_visible():
        return "ready"
    return "pending"


def wait_for_manual_research_access(page, timeout_seconds=600, has_http_block=None, navigation_state=None):
    """Allow manual resolution without refreshing or retrying a challenge."""
    from playwright.sync_api import Error as PlaywrightError

    deadline = time.monotonic() + timeout_seconds
    if navigation_state is None:
        navigation_state = {"research_requested": False}
    print(f"Waiting up to {timeout_seconds}s for visible Research access.")
    print("Solve permitted login CAPTCHA/2FA yourself in noVNC; leave the browser open.")
    while time.monotonic() < deadline:
        if page.is_closed():
            return "closed"
        if has_http_block is not None:
            page.wait_for_timeout(0)
            if has_http_block():
                return "hard_challenge"
        try:
            state = manual_research_access_state(page)
        except PlaywrightTimeout:
            state = "navigating"
        except PlaywrightError as error:
            if "Execution context was destroyed" not in str(error):
                raise
            state = "navigating"
        if has_http_block is not None and has_http_block():
            return "hard_challenge"
        if state in ("ready", "hard_challenge", "unconfirmed"):
            return state
        if state == "pending" and not navigation_state["research_requested"]:
            navigation_state["research_requested"] = True
            print("Opening Research once to confirm access; no automatic challenge retries.")
            remaining_ms = max(1, int((deadline - time.monotonic()) * 1000))
            response = page.goto(
                EBAY_RESEARCH_URL, wait_until="domcontentloaded",
                timeout=min(30000, remaining_ms),
            )
            if response is not None and (
                response.status == 429 or (
                    response.status == 403 and (
                        has_http_block is None or has_http_block()
                    )
                )
            ):
                return "hard_challenge"
            continue
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(2, remaining))
    return "challenge_timeout"


def do_login():
    """Open a visible browser for manual eBay login. Save cookies when done."""
    from playwright.sync_api import Error as PlaywrightError

    if not has_display():
        print("\nERROR: No display available (running in a container/Codespace).")
        print("Use --login-manual instead to paste cookies from your own browser.")
        print("")
        print("Quick steps:")
        print("  1. Open https://www.ebay.com in your own browser and log in")
        print("  2. Open DevTools (F12) -> Console tab")
        print("  3. Paste this and press Enter:")
        print("")
        print('     document.cookie.split("; ").map(c => { const [n,...v] = c.split("="); return {name:n,value:v.join("="),domain:".ebay.com",path:"/"}; })')
        print("")
        print("  4. Right-click the output -> Copy Object")
        print("  5. Run: python3 scripts/terapeak-export.py --login-manual")
        print("  6. Paste the JSON when prompted")
        return False

    print("\n=== Manual Login Phase ===")
    print("A browser window will open. Log in to your eBay account normally.")
    print("Handle any CAPTCHA or 2FA prompts yourself.")
    print("Once you're logged in and see the eBay home page, press ENTER here.\n")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        vw = 1280 + random.randint(-40, 40)
        vh = 900 + random.randint(-30, 30)
        context = browser.new_context(
            viewport={"width": vw, "height": vh},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/134.0.0.0 Safari/537.36"
            ),
        )
        context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => false });
        """)
        http_denials = set()
        inconclusive_forbidden = set()
        unrecognized_forbidden = []
        pending_forbidden = {}
        completed_forbidden = set()
        navigation_revision = 0
        last_main_response = None
        response_awaiting_commit = None
        last_committed_response = None
        ready_response = None
        ready_document_id = None
        untrusted_navigation = False

        def remember_login_origin(url):
            nonlocal untrusted_navigation
            if not allowed_manual_login_origin(url):
                untrusted_navigation = True

        def observe_login_request(request):
            nonlocal response_awaiting_commit, last_committed_response, ready_response
            if not request.is_navigation_request():
                return
            try:
                main_frame = request.frame == page.main_frame
            except PlaywrightError:
                return  # The frame may not yet exist; also check response and commit.
            if main_frame:
                response_awaiting_commit = last_committed_response = ready_response = None
                remember_login_origin(request.url)

        def observe_login_response(response):
            nonlocal navigation_revision, last_main_response, response_awaiting_commit
            nonlocal last_committed_response, ready_response
            if (
                response.request.is_navigation_request()
                and response.frame == page.main_frame
            ):
                navigation_revision += 1
                last_committed_response = ready_response = None
                last_main_response = response_awaiting_commit = response
                remember_login_origin(response.url)
                if response.status in (301, 302, 303, 307, 308):
                    target = response.headers.get("location")
                    if target:
                        try:
                            remember_login_origin(urljoin(response.url, target))
                        except ValueError:
                            remember_login_origin("")
                if response.status == 429:
                    http_denials.add(429)
                elif response.status == 403:
                    pending_forbidden[id(response.request)] = response

        def observe_login_navigation(frame):
            nonlocal navigation_revision, response_awaiting_commit, last_committed_response
            if frame == page.main_frame:
                navigation_revision += 1
                # History and fragment updates do not clear or establish readiness.
                if response_awaiting_commit is not None:
                    last_committed_response = response_awaiting_commit
                    response_awaiting_commit = None
                remember_login_origin(frame.url)

        def observe_login_readiness():
            nonlocal ready_response, ready_document_id, last_committed_response
            ready_response = last_committed_response
            ready_document_id = None
            last_committed_response = None

        def complete_login_response(request):
            if id(request) in pending_forbidden:
                completed_forbidden.add(id(request))

        def fail_login_response(request):
            key = id(request)
            if key in pending_forbidden and key not in completed_forbidden:
                del pending_forbidden[key]
                inconclusive_forbidden.add("response_not_completed")

        def has_http_block():
            # Body reads can yield to Playwright; keep unresolved evidence until classified.
            while completed_forbidden:
                response = pending_forbidden.pop(completed_forbidden.pop())
                try:
                    text = ManualLoginResponseText()
                    text.feed(response.text())
                except (PlaywrightError, UnicodeDecodeError):
                    inconclusive_forbidden.add("unreadable_response")
                else:
                    state = manual_login_page_state(response.url, " ".join(text.fragments))
                    if state == "solvable_challenge":
                        print("Manual login verification is required; leave the browser open and complete it yourself.")
                    elif state in ("explicit_denial", "hard_challenge"):
                        http_denials.add(403)
                    elif state == "unconfirmed":
                        inconclusive_forbidden.add("untrusted_response_origin")
                    else:
                        unrecognized_forbidden.append(response)
            return bool(http_denials or inconclusive_forbidden or unrecognized_forbidden or pending_forbidden)

        def stop_on_http_block(defer_pending=False):
            if not has_http_block():
                return
            if defer_pending and pending_forbidden and not http_denials:
                return
            if http_denials:
                persist_hard_challenge_cooldown()
                print(f"[risk:FAIL] Main-document HTTP {sorted(http_denials)} access denial, hard warning, or rate limit during login; Cooldown persisted. Stop.")
            else:
                reasons = set(inconclusive_forbidden)
                if unrecognized_forbidden:
                    reasons.add("unrecognized_response")
                if pending_forbidden:
                    reasons.add("response_not_completed")
                print(f"[risk:FAIL] Main-document HTTP 403 inconclusive during login ({', '.join(sorted(reasons))}); Cooldown unchanged. Stop for manual review.")
            raise SystemExit(2)

        def inspect_login_document(snapshot_deadline):
            nonlocal ready_document_id
            response = ready_response
            revision = navigation_revision
            timeout_ms = min(1000, (snapshot_deadline - time.monotonic()) * 1000)
            if response is None or not allowed_manual_login_origin(page.url) or timeout_ms <= 0:
                return None

            async def read_isolated_document():
                world = await login_cdp._impl_obj.send("Page.createIsolatedWorld", {
                    "frameId": login_frame_id,
                    "worldName": "terapeak-manual-login",
                })
                return await login_cdp._impl_obj.send("Runtime.evaluate", {
                    "contextId": world["executionContextId"],
                    "returnByValue": True,
                    "timeout": timeout_ms,
                    "expression": """(() => {
                        const nav = performance.getEntriesByType('navigation')[0];
                        if (!nav || !document.body || document.readyState === 'loading') return null;
                        return JSON.stringify([
                            location.href, nav.name, nav.responseStatus, performance.timeOrigin,
                            document.body.innerText.slice(0, 12000),
                        ]);
                    })()""",
                })

            try:
                # CDPSession.send has no timeout. Bound both commands on the
                # existing Playwright loop, including time queued in Chromium.
                result = login_cdp._sync(asyncio.wait_for(read_isolated_document(), timeout_ms / 1000))
            except (asyncio.TimeoutError, PlaywrightTimeout):
                return None
            except PlaywrightError as error:
                if not any(reason in str(error) for reason in (
                    "Execution context was destroyed",
                    "Cannot find context with specified id",
                    "Execution was terminated",
                )):
                    raise
                return None
            wire = result.get("result", {}).get("value") if "exceptionDetails" not in result else None
            if not isinstance(wire, str) or navigation_revision != revision or ready_response is not response:
                return None
            try:
                snapshot = json.loads(wire)
            except (ValueError, RecursionError):
                return None
            if not isinstance(snapshot, list) or len(snapshot) != 5:
                return None
            url, document_url, status, document_id, body = snapshot
            if (
                not all(isinstance(value, str) for value in (url, document_url, body))
                or type(status) is not int
                or type(document_id) not in (int, float)
                or not -sys.float_info.max <= document_id <= sys.float_info.max
                or len(body) > 12000
                or url != page.url or not allowed_manual_login_origin(url)
                or document_url.partition("#")[0] != response.url.partition("#")[0]
                or status != response.status
                or (ready_document_id is not None and document_id != ready_document_id)
            ):
                return None
            ready_document_id = document_id
            return response, document_id, revision, manual_login_page_state(url, body)

        def current_login_state(snapshot):
            if (
                snapshot is not None and snapshot[0] is ready_response
                and snapshot[2] == navigation_revision
            ):
                return snapshot[3]
            return None

        def stop_on_live_login_warning(state):
            if state in ("explicit_denial", "hard_challenge"):
                persist_hard_challenge_cooldown()
                print("[risk:FAIL] Hard login warning or explicit denial; Cooldown persisted. Stop.")
                raise SystemExit(2)

        def stop_on_untrusted_recovery():
            if untrusted_navigation:
                print("[risk:FAIL] Manual sign-in recovery reached an untrusted origin; cookies were not saved. Stop.")
                raise SystemExit(2)

        def wait_for_manual_login_reload(initial_response, initial_document):
            timeout_seconds = 120
            deadline = time.monotonic() + timeout_seconds
            print("[risk:WAITING] Main-document HTTP 403 inconclusive during login (unrecognized_response); Cooldown unchanged.")
            print(f"You have {timeout_seconds}s to refresh the sign-in page yourself in noVNC. The helper will not reload it.")
            while not page.is_closed():
                # Pump even at the deadline to classify already-queued hard evidence.
                page.wait_for_timeout(0)
                has_http_block()
                if http_denials:
                    stop_on_http_block()
                if page.is_closed():
                    break
                snapshot = inspect_login_document(deadline)
                if not page.is_closed():
                    page.wait_for_timeout(0)
                has_http_block()
                if http_denials:
                    stop_on_http_block()
                state = current_login_state(snapshot)
                stop_on_live_login_warning(state)
                stop_on_http_block(defer_pending=True)
                if not pending_forbidden:
                    stop_on_untrusted_recovery()
                    if state is not None:
                        response, document_id, _, _ = snapshot
                        if (
                            response is not initial_response
                            and document_id != initial_document
                            and 200 <= response.status < 300
                            and state != "generic_warning"
                            and not page.is_closed()
                            and time.monotonic() < deadline
                        ):
                            return
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                page.wait_for_timeout(min(2000, remaining * 1000))
            stop_on_http_block()
            stop_on_untrusted_recovery()
            print("[risk:FAIL] Manual sign-in recovery did not complete; cookies were not saved. Stop.")
            raise SystemExit(2)

        def confirm_login_document():
            deadline = time.monotonic() + 1
            while True:
                has_http_block()
                if http_denials:
                    stop_on_http_block()
                if page.is_closed():
                    stop_on_http_block()
                    stop_on_untrusted_recovery()
                    return False
                response, revision = ready_response, navigation_revision
                snapshot = inspect_login_document(deadline)
                if not page.is_closed():
                    page.wait_for_timeout(0)
                has_http_block()
                if http_denials:
                    stop_on_http_block()
                state = current_login_state(snapshot)
                stop_on_live_login_warning(state)
                stop_on_http_block()
                stop_on_untrusted_recovery()
                if not page.is_closed() and time.monotonic() < deadline:
                    if (
                        state is None and response is not None
                        and ready_response is response and revision != navigation_revision
                    ):
                        continue  # The same ready document moved; read it at its new URL.
                    if state is not None and state != "generic_warning":
                        return True
                print("[risk:FAIL] Live login page inconclusive; cookies were not saved. Stop for manual review.")
                raise SystemExit(2)

        def confirm_cookie_write():
            stop_on_http_block()
            ready = not page.is_closed() and manual_research_access_state(page) == "ready"
            stop_on_http_block()
            if (
                not ready or navigation_revision != snapshot_revision
                or page.url != snapshot_url or time.monotonic() >= deadline
            ):
                raise ManualLoginPageChanged()

        try:
            page = context.new_page()
            page.on("request", observe_login_request)
            page.on("response", observe_login_response)
            page.on("requestfinished", complete_login_response)
            page.on("requestfailed", fail_login_response)
            page.on("framenavigated", observe_login_navigation)
            page.on("domcontentloaded", observe_login_readiness)
            login_cdp = context.new_cdp_session(page)
            login_frame_id = login_cdp.send("Page.getFrameTree")["frameTree"]["frame"]["id"]
            print("Opening eBay login page...")
            initial_response = page.goto(
                EBAY_LOGIN_URL, wait_until="domcontentloaded", timeout=30000,
            )
            has_http_block()
            if (
                initial_response is not None
                and initial_response is last_main_response
                and initial_response.url == page.url
                and unrecognized_forbidden == [initial_response]
                and not (http_denials or inconclusive_forbidden or pending_forbidden)
            ):
                snapshot = inspect_login_document(time.monotonic() + 1)
                has_http_block()
                if http_denials:
                    stop_on_http_block()
                state = current_login_state(snapshot)
                stop_on_live_login_warning(state)
                if (
                    state is not None and snapshot[0] is initial_response
                    and unrecognized_forbidden == [initial_response]
                    and not (http_denials or inconclusive_forbidden or pending_forbidden)
                ):
                    stop_on_untrusted_recovery()
                    unrecognized_forbidden.clear()
                    wait_for_manual_login_reload(initial_response, snapshot[1])
            if not confirm_login_document():
                return False

            input("\n>>> Log in to eBay, then press ENTER in this terminal. Leave the browser open... ")
            if not page.is_closed():
                page.wait_for_timeout(0)
            if not confirm_login_document():
                return False
            deadline = time.monotonic() + 600
            navigation_state = {"research_requested": False}
            while time.monotonic() < deadline:
                outcome = wait_for_manual_research_access(
                    page, timeout_seconds=deadline - time.monotonic(),
                    has_http_block=has_http_block,
                    navigation_state=navigation_state,
                )
                stop_on_http_block()
                if outcome == "hard_challenge":
                    persist_hard_challenge_cooldown()
                    print("[risk:FAIL] Hard login warning; Cooldown persisted. Do not retry or bypass it.")
                    raise SystemExit(2)
                if outcome != "ready":
                    print(f"ERROR: Research access not confirmed ({outcome}); cookies were not saved.")
                    return False

                try:
                    snapshot_revision = navigation_revision
                    snapshot_url = page.url
                    save_cookies(context, before_write=confirm_cookie_write)
                except ManualLoginPageChanged:
                    print("Research access changed before saving cookies; waiting for manual verification.")
                    continue
                print("\nLogin complete. Research access confirmed and cookies saved.")
                return True
            print("ERROR: Research verification timed out; cookies were not saved.")
            return False
        except PlaywrightTimeout:
            stop_on_http_block()
            print("ERROR: Login browser timed out; cookies were not saved. Stop and inspect the display.")
            return False
        except PlaywrightError:
            stop_on_http_block()
            print("ERROR: Login browser failed; cookies were not saved. Stop and inspect the display.")
            return False
        finally:
            browser.close()


def do_login_manual():
    """Import cookies by pasting JSON from the user's own browser."""
    print("\n=== Manual Cookie Import ===")
    print("This lets you paste eBay cookies from your own browser.\n")
    print("Steps:")
    print("  1. Open https://www.ebay.com in your browser and make sure you're logged in")
    print("  2. Open DevTools (F12) -> Console tab")
    print("  3. Paste this one-liner and press Enter:\n")
    print('     JSON.stringify(document.cookie.split("; ").map(c => { const [n,...v] = c.split("="); return {name:n,value:v.join("="),domain:".ebay.com",path:"/"}; }))')
    print("")
    print("  4. Copy the entire JSON output (it starts with [ and ends with ])")
    print("  5. Paste it below:\n")

    lines = []
    print(">>> Paste cookie JSON, then press ENTER:")
    while True:
        try:
            line = input()
        except EOFError:
            break
        lines.append(line)
        # If we have what looks like complete JSON, stop immediately
        joined = "\n".join(lines).strip()
        if joined and joined.startswith("[") and joined.endswith("]"):
            break
        if joined and joined.startswith("'[") and joined.endswith("]'"):
            break
        # Also stop on empty line after content
        if not line.strip() and lines:
            break

    raw = "\n".join(lines).strip()
    if not raw:
        print("ERROR: No input received.")
        return False

    # Strip surrounding quotes (browser console wraps JSON.stringify output in quotes)
    if (raw.startswith("'") and raw.endswith("'")) or (raw.startswith('"') and raw.endswith('"')):
        raw = raw[1:-1]

    try:
        cookies = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON: {e}")
        print("Make sure you copied the full output starting with [ and ending with ]")
        return False

    if not isinstance(cookies, list) or len(cookies) == 0:
        print("ERROR: Expected a JSON array of cookie objects.")
        return False

    # Ensure required fields
    for c in cookies:
        if "name" not in c or "value" not in c:
            print(f"ERROR: Cookie missing 'name' or 'value': {c}")
            return False
        c.setdefault("domain", ".ebay.com")
        c.setdefault("path", "/")

    COOKIE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(COOKIE_FILE, "w") as f:
        json.dump(cookies, f, indent=2)

    print(f"\n  Saved {len(cookies)} cookies to {COOKIE_FILE}")
    print("  You can now run --run to start exporting.")
    return True


def do_cookie_file(filepath):
    """Import cookies from a JSON file."""
    p = Path(filepath)
    if not p.exists():
        print(f"ERROR: File not found: {filepath}")
        return False

    raw = p.read_text().strip()
    # Strip surrounding quotes (browser console wraps output in quotes)
    if (raw.startswith("'") and raw.endswith("'")) or (raw.startswith('"') and raw.endswith('"')):
        raw = raw[1:-1]

    try:
        cookies = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON in {filepath}: {e}")
        return False

    if not isinstance(cookies, list) or len(cookies) == 0:
        print("ERROR: Expected a JSON array of cookie objects.")
        return False

    for c in cookies:
        if "name" not in c or "value" not in c:
            print(f"ERROR: Cookie missing 'name' or 'value': {c}")
            return False
        c.setdefault("domain", ".ebay.com")
        c.setdefault("path", "/")

    COOKIE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(COOKIE_FILE, "w") as f:
        json.dump(cookies, f, indent=2)

    print(f"Saved {len(cookies)} cookies from {filepath} to {COOKIE_FILE}")
    return True


def scraper_machine_id():
    machine_id_path = PROJECT_DIR / ".machine-id"
    try:
        machine_id = machine_id_path.read_text(encoding="utf-8").strip()
    except OSError:
        machine_id = "W" if os.environ.get("CODESPACES", "").lower() == "true" else ""
    if machine_id not in ("H", "W"):
        raise RuntimeError("Cannot determine H/W risk-state file; configure .machine-id before scraping")
    return machine_id


def scraper_risk_state_path():
    machine_id = scraper_machine_id()
    canonical_path = PROJECT_DIR / "cache" / f"terapeak-risk-state-{machine_id}.json"
    configured_path = os.environ.get("TERAPEAK_RISK_STATE_FILE", "").strip()
    if configured_path and Path(os.path.expanduser(configured_path)).resolve() != canonical_path.resolve():
        raise RuntimeError("TERAPEAK_RISK_STATE_FILE does not match the machine-specific risk-state file")
    return canonical_path


def guard_scraper_action(action, state_path=None, cooldown_seconds=None, args=None):
    """Block direct scraper entrypoints from bypassing persisted Cooldown."""
    state_path = Path(state_path) if state_path else scraper_risk_state_path()
    state_record = load_state(str(state_path))
    state = state_record.get("state", "Cooldown")

    if action == "run":
        state_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = state_path.with_suffix(state_path.suffix + ".run.lock")
        lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            state_record = load_state(str(state_path))
            state = state_record.get("state", "Cooldown")
            if state == "Elevated":
                if (
                    not getattr(args, "backlog", None)
                    or getattr(args, "mixed_p01_fixed", None) != 15
                    or getattr(args, "mixed_extra_min", None) is None
                    or getattr(args, "mixed_extra_max", None) is None
                ):
                    raise RuntimeError("Elevated collection requires the canonical bounded backlog batch")
                try:
                    extra_min = int(args.mixed_extra_min)
                    extra_max = int(args.mixed_extra_max)
                    minimum_pause = int(os.environ.get("TERAPEAK_ELEVATED_PAUSE_SECONDS", "900"))
                except (KeyError, TypeError, ValueError):
                    raise RuntimeError("Elevated collection has invalid batch or pause settings") from None
                if extra_min != extra_max or extra_min < 0 or extra_max > 5 or minimum_pause < 900:
                    raise RuntimeError("Elevated batch bounds do not match the canonical 15-20 item range")
                changed_at = state_record.get("changed_at")
                try:
                    elevated_since = datetime.fromisoformat(changed_at.replace("Z", "+00:00"))
                    last_run_path = state_path.with_suffix(state_path.suffix + ".last-run")
                    if last_run_path.exists():
                        last_run = datetime.fromisoformat(last_run_path.read_text(encoding="utf-8").strip().replace("Z", "+00:00"))
                        if last_run > elevated_since:
                            elevated_since = last_run
                    now = datetime.now(elevated_since.tzinfo)
                    elapsed = (now - elevated_since).total_seconds()
                except (AttributeError, TypeError, ValueError):
                    raise RuntimeError("Elevated pacing timestamp is invalid; refusing collection") from None
                if elapsed < minimum_pause:
                    raise RuntimeError(f"Elevated pacing requires {minimum_pause}s between passes; {int(minimum_pause - elapsed)}s remain")
                last_run_path.parent.mkdir(parents=True, exist_ok=True)
                temp_path = last_run_path.with_suffix(last_run_path.suffix + ".tmp")
                temp_path.write_text(now.isoformat().replace("+00:00", "Z"), encoding="utf-8")
                os.replace(temp_path, last_run_path)
                try:
                    os.chmod(last_run_path, 0o600)
                except OSError:
                    pass
        finally:
            fcntl.flock(lock_fd, fcntl.LOCK_UN)
            os.close(lock_fd)
        if state not in ("Normal", "Elevated"):
            raise RuntimeError(
                f"Terapeak risk state is {state}; collection is blocked until canonical Cooldown recovery completes"
            )
        return

    if action == "login":
        display_helper = PROJECT_DIR / "scripts" / "terapeak-display.sh"
        if not display_helper.is_file():
            raise RuntimeError("Authenticated display helper is missing; refusing headed login")
        result = subprocess.run(
            ["bash", str(display_helper), "check"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            message = result.stderr.strip() or result.stdout.strip() or "display check failed"
            raise RuntimeError(f"Authenticated VNC display is not verified: {message}")

    if action not in ("login", "login-manual", "cookie-file"):
        return
    if state == "Cooldown":
        minimum_seconds = cooldown_seconds
        if minimum_seconds is None:
            minimum_seconds = int(os.environ.get("TERAPEAK_COOLDOWN_SECONDS", "7200"))
        remaining = cooldown_remaining_seconds(state_record, minimum_seconds)
        if remaining > 0:
            raise RuntimeError(
                f"Terapeak Cooldown is active for another {remaining}s; refusing {action}"
            )
        print("[risk] Cooldown elapsed; recovery input is allowed, but collection remains blocked until the canonical live probe passes")
    elif state not in ("Normal", "Elevated"):
        raise RuntimeError(f"Terapeak risk state is {state}; refusing {action}")


# ── Export Flow ─────────────────────────────────────────────
def is_logged_in(page):
    """Quick check if the page indicates a logged-in session."""
    url = page.url.lower()
    if "signin" in url:
        return False
    # Check cookies for eBay login indicator (sin=in means signed in)
    cookies = page.context.cookies()
    for c in cookies:
        if c.get("name") == "ebay" and "sin" in c.get("value", "") and "in" in c.get("value", ""):
            return True
    # Fallback: check for common logged-in DOM indicators
    try:
        page.wait_for_selector('[data-testid="gh-user-btn"], #gh-ug, .gh-user, #gh-eb-u', timeout=5000)
        return True
    except PlaywrightTimeout:
        # Last resort: check if page content has user-specific elements
        content = page.content()
        if "Sign out" in content or "My eBay" in content:
            return True
        return False


## ── Sort state tracking (#200) ─────────────────────────────
# eBay Terapeak persists the sort preference within a session.
# After the first sort-by-date, subsequent searches keep the same order.
# We skip the 2 sort clicks + 2 networkidle waits for subsequent coins,
# saving ~6s per coin.  Reset on browser recycle.
_sort_confirmed = False


def reset_sort_state():
    """Call after browser recycle to force re-sort on next search."""
    global _sort_confirmed
    _sort_confirmed = False


def challenge_indicators(page, response=None):
    """Return challenge evidence visible without relying on a redirect."""
    indicators = []
    url = page.url.lower()
    status = response.status if response is not None else None
    if status in (403, 429):
        indicators.append(f"HTTP {status}")
    if any(marker in url for marker in ("/splashui/", "/captcha", "distil", "block")):
        indicators.append(f"challenge URL: {page.url}")
    try:
        body = page.content()[:12000].lower()
    except Exception:
        body = ""
    if any(marker in body for marker in (
        "unusual activity", "are you a human", "security measure",
        "hcaptcha", "captcha",
    )):
        indicators.append("challenge DOM")
    return indicators


def persist_hard_challenge_cooldown():
    """Share the fail-closed Cooldown boundary between login and collection."""
    risk_path = scraper_risk_state_path()
    run_id = os.environ.get("TERAPEAK_RUN_ID", f"exporter-{os.getpid()}")
    try:
        write_state(str(risk_path), "Cooldown", "hard_challenge_signal", run_id)
    except Exception as error:
        raise CooldownPersistenceError(
            "Hard challenge detected but Cooldown could not be persisted; stopping immediately"
        ) from error


def record_hard_challenge(progress, term):
    """Persist the failed term and Cooldown before another action can start."""
    progress.setdefault("failed", []).append(term)
    persist_hard_challenge_cooldown()
    save_progress(progress)
    return True


def do_search_and_export(page, search_term, download_dir):
    """
    Perform a Terapeak search and trigger CSV export.
    Returns the path to the downloaded CSV, or None on failure.
    """
    global _sort_confirmed
    # Navigate to Research page
    response = page.goto(EBAY_RESEARCH_URL, wait_until="domcontentloaded")
    rand_delay(DELAY_PAGE_LOAD)

    indicators = challenge_indicators(page, response)
    if indicators:
        print(f"    BOT BLOCKED: {', '.join(indicators)}")
        page.screenshot(path=str(download_dir / f"_debug_challenge_{search_term[:30]}.png"))
        return "BOT_BLOCKED"

    # Simulate human arrival: idle look-around + small scroll
    human_idle(page)
    human_scroll(page, "down", random.randint(80, 200))
    time.sleep(random.uniform(0.5, 1.5))
    human_scroll(page, "up", random.randint(60, 150))

    # Debug: log redirects (keep this -- it's useful)
    actual_url = page.url
    if "/sh/research" not in actual_url:
        print(f"    WARNING: Redirected to {actual_url}")
        page.screenshot(path=str(download_dir / f"_debug_redirect_{search_term[:30]}.png"))
        # Bot detection wall -- return sentinel so caller can abort
        if challenge_indicators(page, response):
            return "BOT_BLOCKED"

    # Find and fill the Terapeak search box (NOT the main eBay search bar)
    # Terapeak input placeholder: "Enter keywords, MPN, UPC, EPID, EAN or ISBN"
    search_selectors = [
        'input[placeholder*="keywords, MPN"]',
        'input[placeholder*="Enter keywords"]',
        'input[placeholder*="keyword"]',
        '#researchKeywords',
        '.research-bar input',
    ]

    search_input = None
    for sel in search_selectors:
        try:
            search_input = page.wait_for_selector(sel, timeout=3000)
            if search_input:
                break
        except PlaywrightTimeout:
            continue

    if not search_input:
        print(f"    ERROR: Cannot find Terapeak search input on Research page")
        page.screenshot(path=str(download_dir / "_debug_no_search.png"))
        return None

    # Clear and type search term like a human
    rand_delay(DELAY_BEFORE_CLICK)
    human_click(page, search_input)
    search_input.fill("")
    rand_delay(DELAY_MICRO)
    human_type(search_input, search_term, page=page)
    rand_delay(DELAY_MICRO)

    # Click the "Research" button (not Enter, which triggers main eBay search)
    research_btn_selectors = [
        'button.search-input-panel__research-button',
        'button.btn--primary:not(#gh-search-btn):has-text("Research")',
    ]
    research_btn = None
    for sel in research_btn_selectors:
        try:
            research_btn = page.wait_for_selector(sel, timeout=5000)
            if research_btn and research_btn.is_visible():
                break
            research_btn = None
        except PlaywrightTimeout:
            continue

    if research_btn:
        rand_delay(DELAY_BEFORE_CLICK)
        human_click(page, research_btn)
    else:
        # Fallback to Enter on the Terapeak input
        rand_delay(DELAY_BEFORE_CLICK)
        search_input.press("Enter")

    rand_delay(DELAY_PAGE_LOAD)

    # Wait for results to load
    try:
        page.wait_for_load_state("networkidle", timeout=20000)
    except PlaywrightTimeout:
        pass  # Continue anyway -- networkidle can be flaky

    # Extra wait for Terapeak SPA to render results (#198: selector-bounded)
    wait_for_results_render(page)

    indicators = challenge_indicators(page)
    if indicators:
        print(f"    BOT BLOCKED: {', '.join(indicators)}")
        page.screenshot(path=str(download_dir / f"_debug_challenge_{search_term[:30]}.png"))
        return "BOT_BLOCKED"

    # ── S0: Active Listings Guard (tab check) ──────────────────
    # When Terapeak has no sold results, eBay may auto-switch to
    # "Active listings" tab. Detect this and abort early.
    active_tab_detected = page.evaluate("""() => {
        // Look for tab/pill indicating "Active listings" is selected
        const tabs = document.querySelectorAll(
            '[role="tab"][aria-selected="true"], '
            + '.tab--active, .tab-item--active, '
            + 'button[aria-pressed="true"]'
        );
        for (const tab of tabs) {
            const txt = tab.innerText.toLowerCase();
            if (txt.includes('active') && !txt.includes('sold')) return true;
        }
        // Also check for "Active listings" in breadcrumb/heading context
        const headings = document.querySelectorAll('h1, h2, h3, [class*="tab-label"]');
        for (const h of headings) {
            if (h.innerText.toLowerCase().includes('active listings')) return true;
        }
        return false;
    }""")
    if active_tab_detected:
        print(f"    WARNING: Active Listings tab detected (no sold data) -- skipping")
        page.screenshot(path=str(download_dir / f"_debug_active_tab_{search_term[:30]}.png"))
        return None

    # Scroll down progressively with mouse wheel to reveal sold listings table
    for _ in range(random.randint(3, 5)):
        human_scroll(page, "down", random.randint(200, 500))
        time.sleep(random.uniform(0.3, 0.8))
    # Brief idle -- human scanning results
    human_idle(page)

    # ── Sort by "Date last sold" (descending = most recent first) ──
    # Default sort is Best Match.  Clicking the column header once sorts
    # ascending (oldest first); clicking again sorts descending (newest first).
    # We want descending so page 1 captures the most recent sales.
    # Optimization (#200): eBay persists sort within session -- skip after first.
    if not _sort_confirmed:
        try:
            date_header = page.query_selector(
                'th:has-text("Date last sold"), '
                'th:has-text("Date Last Sold"), '
                'button:has-text("Date last sold")'
            )
            if date_header:
                rand_delay(DELAY_BEFORE_CLICK)
                human_click(page, date_header)
                time.sleep(random.uniform(1.5, 3.0))
                try:
                    page.wait_for_load_state("networkidle", timeout=10000)
                except PlaywrightTimeout:
                    pass
                # Check sort direction via JS (handles both th and button inside th)
                sort_dir = date_header.evaluate(
                    "el => (el.getAttribute('aria-sort') || el.closest('th')?.getAttribute('aria-sort') || '')"
                )
                if sort_dir == "ascending":
                    rand_delay(DELAY_BEFORE_CLICK)
                    human_click(page, date_header)
                    time.sleep(random.uniform(1.5, 3.0))
                    try:
                        page.wait_for_load_state("networkidle", timeout=10000)
                    except PlaywrightTimeout:
                        pass
                _sort_confirmed = True
                # Re-scroll after sort reloads
                for _ in range(random.randint(2, 4)):
                    human_scroll(page, "down", random.randint(200, 500))
                    time.sleep(random.uniform(0.3, 0.7))
        except Exception as e:
            print(f"    (sort by date skipped: {e})")

    # Debug: viewport-only screenshot (full_page=True can OOM on heavy pages)
    page.screenshot(path=str(download_dir / f"_debug_after_search_{search_term[:30]}.png"))

    # ── Extract sold listings directly from DOM ──────────────────
    # Terapeak no longer provides a CSV Export button.
    # Read the results table and generate CSV ourselves.
    #
    # Known Terapeak column layout (Apr 2026):
    #   0: Listing (image + title)     4: Total sold (qty)
    #   1: Actions ("Edit")            5: Item sales (total $)
    #   2: Avg sold price + format     6: Bids
    #   3: Avg shipping + % info       7: Date last sold
    #
    # No <tbody> -- <tr> are direct children of <table>.
    # Some rows are policy-violation stubs with only 1 cell -- skip them.
    extracted = page.evaluate("""() => {
        let target = null;
        document.querySelectorAll('table').forEach(t => {
            if (t.querySelector('tr.research-table-header')) target = t;
        });
        if (!target) {
            let bestCount = 0;
            document.querySelectorAll('table').forEach(t => {
                const n = t.querySelectorAll('tr').length;
                if (n > bestCount) { bestCount = n; target = t; }
            });
        }
        if (!target) return { rows: [], tableCount: document.querySelectorAll('table').length };

        const rows = [];
        target.querySelectorAll('tr').forEach(tr => {
            if (tr.querySelector('th')) return;
            const tds = tr.querySelectorAll('td');
            if (tds.length < 6) return;

            // Use innerText split by newline -- first line has the value,
            // subsequent lines have sub-labels ("Fixed price", "100% Free shipping")
            const line0 = (i) => {
                if (i >= tds.length) return '';
                const lines = tds[i].innerText.trim().split('\\n');
                return lines[0] ? lines[0].trim() : '';
            };
            const line1 = (i) => {
                if (i >= tds.length) return '';
                const lines = tds[i].innerText.trim().split('\\n');
                return lines[1] ? lines[1].trim() : '';
            };

            const link = tr.querySelector('a[href*="/itm/"]');
            const title = link ? link.innerText.trim().split('\\n')[0] : '';
            const url = link ? link.href.split('?')[0] : '';

            // Extract item ID from URL or from "Item ID xxx" text
            let itemId = '';
            if (url) {
                const m = url.match(/\\/itm\\/(\\d+)/);
                if (m) itemId = m[1];
            }
            if (!itemId) {
                const txt = tds[0].innerText;
                const m2 = txt.match(/Item ID\\s*(\\d+)/i);
                if (m2) itemId = m2[1];
            }

            rows.push({
                title: title,
                itemId: itemId,
                url: url,
                price: line0(2),       // "$812.40"
                format: line1(2),      // "Fixed price" / "Auction"
                shipping: line0(3),    // "$0.00"
                qty: line0(4),         // "15"
                total: line0(5),       // "$12,185.99"
                bids: line0(6),        // "-" or "5"
                date: line0(7),        // "Mar 30, 2026"
            });
        });
        return { rows, tableCount: document.querySelectorAll('table').length };
    }""")

    rows = extracted.get("rows", [])

    if not rows:
        print(f"    WARNING: No data rows found ({extracted.get('tableCount', 0)} tables on page)")
        page.screenshot(path=str(download_dir / f"_debug_no_data_{search_term[:30]}.png"))
        return None

    # ── S0: Active Listings Guard (date validation) ────────────
    # Sold listings have a parseable date ("Mar 30, 2026").
    # Active listings have no date or show "Active" / blank.
    # If <20% of rows have a valid date, assume active listings page.
    DATE_PATTERN = re.compile(
        r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},?\s+\d{4}',
        re.IGNORECASE
    )
    rows_with_date = sum(1 for r in rows if DATE_PATTERN.search(r.get("date", "")))
    date_ratio = rows_with_date / len(rows) if rows else 0
    if len(rows) >= 3 and date_ratio < 0.2:
        print(f"    WARNING: Only {rows_with_date}/{len(rows)} rows have valid sold dates "
              f"({date_ratio:.0%}) -- likely Active Listings, skipping")
        page.screenshot(path=str(download_dir / f"_debug_no_dates_{search_term[:30]}.png"))
        return None

    # Convert extracted rows to CSV records
    csv_rows = []
    for row in rows:
        title = row.get("title", "")
        price = row.get("price", "")

        # Skip rows with no title and no price (policy-violation stubs)
        if not title and not price:
            continue

        # Use "Item ID" text as fallback title for removed listings
        if not title and row.get("itemId"):
            title = f"[Removed] Item {row['itemId']}"

        # Clean up bids: "-" means no bids
        bids = row.get("bids", "")
        if bids == "-":
            bids = ""

        # Determine condition from format text (Terapeak doesn't show condition directly)
        condition = ""
        format_type = row.get("format", "")

        csv_rows.append([
            title,
            row.get("itemId", ""),
            row.get("date", ""),
            price,
            row.get("shipping", ""),
            condition,
            "",  # seller (not shown in Terapeak table)
            format_type,
            row.get("url", ""),
            row.get("qty", ""),
        ])

    if not csv_rows:
        print(f"    WARNING: Extracted {len(rows)} rows but none had usable title+price")
        page.screenshot(path=str(download_dir / f"_debug_no_data_{search_term[:30]}.png"))
        return None

    # Write CSV
    safe_name = re.sub(r'[^\w\s\-]', '', search_term).replace(' ', '_')[:80]
    csv_path = download_dir / f"{safe_name}.csv"
    with open(csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Item Title", "Item ID", "Sold Date", "Sold Price",
                         "Shipping", "Condition", "Seller", "Format", "Item URL",
                         "Quantity Sold"])
        writer.writerows(csv_rows)

    # ── Validate date sort order (#200) ────────────────────────
    # If dates are NOT descending, the sort preference was lost (e.g. eBay
    # reset after a redirect).  Clear the flag so next search re-sorts.
    dates_parsed = []
    for r in csv_rows:
        d = r[2]  # Sold Date column
        if d:
            try:
                dates_parsed.append(datetime.strptime(d[:10], "%Y-%m-%d"))
            except (ValueError, IndexError):
                try:
                    dates_parsed.append(datetime.strptime(d[:10], "%m/%d/%Y"))
                except (ValueError, IndexError):
                    pass
    if len(dates_parsed) >= 3:
        # Check if first date >= last date (descending order)
        if dates_parsed[0] < dates_parsed[-1]:
            _sort_confirmed = False  # will re-sort on next search

    return csv_path


# P3 fallback (#330H): spare batch slots are filled from these tiers, in this order.
# The freshness report tags each P3 dataset with `p3Tier`; generic benchmark items are never used.
FALLBACK_TIER_ORDER = ("probe-with-data", "near-viable", "probe-no-data", "thin-low", "confirmed-thin")
# Exit status when no dataset is eligible in P0-P2 or any fallback tier (nothing left to run).
EXIT_DRAINED = 20
# A report only counts as fresh evidence of an empty queue if it was generated this recently.
REPORT_MAX_AGE_MINUTES = 120


def parse_fallback_tiers(value):
    """Ordered tuple of fallback tier names; 'all' means the default order, empty means off."""
    text = (value or "").strip()
    if not text:
        return ()
    if text.lower() == "all":
        return FALLBACK_TIER_ORDER
    tiers = []
    for raw in text.split(","):
        tier = raw.strip()
        if not tier:
            continue
        if tier not in FALLBACK_TIER_ORDER:
            raise ValueError(f"unknown fallback tier '{tier}' (known: {', '.join(FALLBACK_TIER_ORDER)})")
        if tier not in tiers:
            tiers.append(tier)
    return tuple(tiers)


def _fallback_sort_key(term):
    """Order within a tier. Probe and near-viable tiers: observed sale rate, then stalest.
    Thin and confirmed-thin tiers: most comps, then most recent sale."""
    stale = term.get("_stale_days")
    if term.get("_fallback_tier") in ("thin-low", "confirmed-thin"):
        return (-(term.get("_comp_count") or 0), stale if stale is not None else float("inf"), term["term"])
    rate = term.get("_p3_sale_rate")
    return (
        0 if rate is not None else 1,
        -(rate or 0),
        -(stale if stale is not None else float("inf")),
        term["term"],
    )


def select_fallback_terms(pool, tiers, slots):
    """Fill up to `slots` from `pool`, tier by tier in the given order. A lower tier only
    contributes after every eligible item of the higher tiers has been picked."""
    picked = []
    for tier in tiers:
        if len(picked) >= slots:
            break
        in_tier = sorted((t for t in pool if t.get("_fallback_tier") == tier), key=_fallback_sort_key)
        picked.extend(in_tier[: slots - len(picked)])
    return picked


def report_is_valid(report, now=None, max_age_minutes=REPORT_MAX_AGE_MINUTES):
    """(ok, reason). A report counts only if it lists datasets and was generated just now."""
    if not isinstance(report, dict):
        return False, "report is not a JSON object"
    datasets = report.get("datasets")
    if not isinstance(datasets, list) or not datasets:
        return False, "report lists no datasets"
    try:
        generated = datetime.fromisoformat(str(report.get("generatedAt")).replace("Z", "+00:00"))
    except ValueError:
        return False, "report has no valid generatedAt"
    if generated.tzinfo is None:
        generated = generated.replace(tzinfo=timezone.utc)
    age_minutes = ((now or datetime.now(timezone.utc)) - generated).total_seconds() / 60
    if age_minutes < -5:
        return False, "report generatedAt is in the future"
    if age_minutes > max_age_minutes:
        return False, f"report is {age_minutes:.0f} minutes old"
    return True, ""


# Yield gate: a fallback tier that keeps returning too little usable data is suspended for a while.
# The evidence is the pass ledger (`tier_attempted` and `tier_productive` per pass record), so no
# extra state is stored. A tier is judged on its last FALLBACK_GATE_WINDOW_PASSES passes and stays
# suspended until the newest of them is older than FALLBACK_GATE_EXPIRY_DAYS.
FALLBACK_GATE_WINDOW_PASSES = 3
FALLBACK_GATE_MIN_ATTEMPTS = 30
FALLBACK_GATE_EXPIRY_DAYS = 7
FALLBACK_GATE_DEFAULT_MIN_RATE = 0.15


def pass_ledger_path():
    runs_dir = os.environ.get("TERAPEAK_RUNS_DIR") or str(PROJECT_DIR / "cache" / "terapeak-runs")
    return Path(runs_dir) / "passes.jsonl"


def read_pass_ledger(path=None):
    """Pass records in file order; unreadable files and lines yield nothing."""
    records = []
    try:
        with open(path or pass_ledger_path(), encoding="utf-8", errors="replace") as handle:
            for line in handle:
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                if isinstance(record, dict):
                    records.append(record)
    except OSError:
        pass
    return records


def _safe_count(value):
    try:
        return max(int(value), 0)
    except (TypeError, ValueError, OverflowError):
        return 0


def _ledger_time(record):
    text = str(record.get("end_ts") or record.get("ended_at") or "")
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def gate_rate_from_env():
    """TERAPEAK_FALLBACK_GATE_MIN_RATE as a rate in 0..1; anything else warns and uses the default."""
    text = os.environ.get("TERAPEAK_FALLBACK_GATE_MIN_RATE", "").strip()
    if not text:
        return FALLBACK_GATE_DEFAULT_MIN_RATE
    try:
        value = float(text)
    except ValueError:
        value = None
    if value is None or not 0 <= value <= 1:
        print(
            f"WARNING: TERAPEAK_FALLBACK_GATE_MIN_RATE={text!r} is not a rate between 0 and 1; "
            f"using {FALLBACK_GATE_DEFAULT_MIN_RATE}",
            file=sys.stderr,
        )
        return FALLBACK_GATE_DEFAULT_MIN_RATE
    return value


US_SEED_DEFAULT_MAX_PER_PASS = 5


def us_seed_cap_from_env():
    """TERAPEAK_US_SEED_MAX_PER_PASS as a count >= 0; anything else warns and uses the default."""
    text = os.environ.get("TERAPEAK_US_SEED_MAX_PER_PASS", "").strip()
    if not text:
        return US_SEED_DEFAULT_MAX_PER_PASS
    if not re.fullmatch(r"[0-9]+", text):
        print(
            f"WARNING: TERAPEAK_US_SEED_MAX_PER_PASS={text!r} is not a count of 0 or more; "
            f"using {US_SEED_DEFAULT_MAX_PER_PASS}",
            file=sys.stderr,
        )
        return US_SEED_DEFAULT_MAX_PER_PASS
    return int(text)


def suspended_fallback_tiers(tiers, records, min_rate, now=None):
    """{tier: reason} for tiers whose recent passes produced too few datasets that kept rows.

    Only passes newer than FALLBACK_GATE_EXPIRY_DAYS count, so a tier is re-probed once its evidence
    ages out and is judged on fresh passes, not on a mix of old and new."""
    suspended = {}
    if not min_rate or min_rate <= 0:
        return suspended
    now = now or datetime.now(timezone.utc)
    horizon = now - timedelta(days=FALLBACK_GATE_EXPIRY_DAYS)
    for tier in tiers:
        recent = []
        for record in records:
            attempts = record.get("tier_attempted")
            when = _ledger_time(record)
            if isinstance(attempts, dict) and when is not None and when > horizon and _safe_count(attempts.get(tier)) > 0:
                recent.append((when, record))
        recent = recent[-FALLBACK_GATE_WINDOW_PASSES:]
        attempted = sum(_safe_count(r["tier_attempted"].get(tier)) for _, r in recent)
        if attempted < FALLBACK_GATE_MIN_ATTEMPTS:
            continue
        productive = sum(
            _safe_count(r["tier_productive"].get(tier)) if isinstance(r.get("tier_productive"), dict) else 0
            for _, r in recent
        )
        if productive / attempted < min_rate:
            expires = recent[-1][0] + timedelta(days=FALLBACK_GATE_EXPIRY_DAYS)
            suspended[tier] = (
                f"{productive} of {attempted} attempts kept rows over the last {len(recent)} passes "
                f"(below {min_rate:.0%}); retry after {expires.strftime('%Y-%m-%d')}"
            )
    return suspended


def mixed_selection_targets(p01_fixed, extra_target, p01_available):
    selected_p01_target = min(p01_fixed, p01_available)
    total_target = p01_fixed + extra_target
    return selected_p01_target, total_target - selected_p01_target, total_target


def do_export_run(args):
    """Main export loop -- iterate search terms, export CSVs, upload to app."""
    if not args.dry_run and not COOKIE_FILE.exists():
        print("ERROR: No saved cookies. Run --login first.")
        return

    # Prepare directories
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    _begin_run()

    # Load search terms
    terms = get_search_terms()
    quarantined_count = sum(1 for term in terms if term.get("quarantined"))
    terms = [term for term in terms if not term.get("quarantined")]
    if quarantined_count:
        print(f"Quarantined {quarantined_count} contradictory-weight search terms")
    print(f"Found {len(terms)} search terms from data/terapeak/")

    # Apply filters
    if args.filter:
        pattern = re.compile(args.filter, re.IGNORECASE)
        terms = [t for t in terms if pattern.search(t["term"])]
        print(f"Filtered to {len(terms)} terms matching '{args.filter}'")

    # Optional backlog priority filters (comma-separated exact priority labels)
    include_priorities = None
    if getattr(args, "priority_include", None):
        include_priorities = {
            p.strip() for p in str(args.priority_include).split(",")
            if p.strip()
        }
    exclude_priorities = set()
    if getattr(args, "priority_exclude", None):
        exclude_priorities = {
            p.strip() for p in str(args.priority_exclude).split(",")
            if p.strip()
        }

    # P3 fallback (#330H): ordered tiers that may fill batch slots P0-P2 leaves empty.
    try:
        fallback_tiers = parse_fallback_tiers(getattr(args, "fallback_tiers", None))
    except ValueError as error:
        print(f"ERROR: {error}")
        sys.exit(2)
    exit_on_drained = bool(getattr(args, "exit_on_drained", False))
    if fallback_tiers or exit_on_drained:
        if not args.backlog:
            print("ERROR: --fallback-tiers and --exit-on-drained require --backlog")
            sys.exit(2)
        if args.mixed_p01_fixed is None and args.mixed_extra_min is None and args.mixed_extra_max is None:
            print("ERROR: --fallback-tiers and --exit-on-drained require mixed selection")
            sys.exit(2)
    if fallback_tiers and getattr(args, "include_thin", False):
        print("ERROR: --fallback-tiers cannot be combined with --include-thin")
        sys.exit(2)
    gate_min_rate = float(getattr(args, "fallback_gate_min_rate", 0) or 0)
    if not 0 <= gate_min_rate <= 1:
        print("ERROR: --fallback-gate-min-rate must be a rate between 0 and 1")
        sys.exit(2)
    us_seed_cap = getattr(args, "us_seed_max_per_pass", US_SEED_DEFAULT_MAX_PER_PASS)
    if us_seed_cap < 0:
        print("ERROR: --us-seed-max-per-pass must be 0 or more")
        sys.exit(2)
    requested_fallback_tiers = fallback_tiers
    gated = {}
    if fallback_tiers and gate_min_rate > 0:
        gated = suspended_fallback_tiers(fallback_tiers, read_pass_ledger(), gate_min_rate)
        for gated_tier, gate_reason in gated.items():
            print(f"Fallback gate: {gated_tier} suspended: {gate_reason}")
        fallback_tiers = tuple(tier for tier in fallback_tiers if tier not in gated)
    report_valid, report_invalid_reason = True, ""

    # Apply backlog: read freshness report and keep only datasets needing page1 refresh
    if args.backlog:
        import json as _json
        backlog_path = Path(args.backlog)
        if not backlog_path.exists():
            print(f"ERROR: Backlog file not found: {args.backlog}")
            sys.exit(1)
        with open(backlog_path) as f:
            report = _json.load(f)
        report_valid, report_invalid_reason = report_is_valid(report)
        backlog_filter = re.compile(args.filter, re.IGNORECASE) if args.filter else None
        # Only include priority tiers P0-P2 by default (viable markets).
        # P3 (thin-market monitor) is excluded unless --include-thin is passed.
        allowed_priorities = {"P0.1", "P0", "P1", "P2"}
        if getattr(args, "include_thin", False):
            allowed_priorities.add("P3")
        backlog_keys = set()
        backlog_search_terms = {}
        backlog_priorities = {}
        backlog_fallback = {}
        dormant_count = 0
        thin_skipped = 0
        priority_filtered = 0
        for item in report.get("datasets", []):
            item_search_term = item.get("searchTerm", item["key"])
            if (item.get("quarantined")
                    or item.get("quarantineReason") == "contradictory-weight"
                    or has_contradictory_weight_sources(item["key"], item_search_term)):
                continue
            if backlog_filter and not (backlog_filter.search(item_search_term) or backlog_filter.search(item["key"])):
                continue
            actions = item.get("actions", [])
            priority = item.get("priority")
            if "dormant" in actions:
                dormant_count += 1
                continue
            if include_priorities is not None and priority not in include_priorities:
                priority_filtered += 1
                continue
            if priority in exclude_priorities:
                priority_filtered += 1
                continue
            # New taxonomy: filter by priority tier
            if priority and priority in allowed_priorities:
                backlog_keys.add(item["key"])
                backlog_search_terms[item["key"]] = item.get("searchTerm", item["key"])
                backlog_priorities[item["key"]] = priority
                if priority == "P3" and item.get("p3Tier") == "generic":
                    backlog_fallback[item["key"]] = {"_generic": True}
                elif item.get("usSeed"):
                    backlog_fallback[item["key"]] = {"_us_seed": True}
            # Legacy fallback: old action names (no priority field)
            elif priority is None and any(a in actions for a in ("refresh-page1", "needs-data")):
                backlog_keys.add(item["key"])
                backlog_search_terms[item["key"]] = item.get("searchTerm", item["key"])
                backlog_priorities[item["key"]] = None
            elif fallback_tiers and priority == "P3" and item.get("p3Tier") in fallback_tiers:
                backlog_keys.add(item["key"])
                backlog_search_terms[item["key"]] = item.get("searchTerm", item["key"])
                backlog_priorities[item["key"]] = "P3"
                backlog_fallback[item["key"]] = {
                    "_fallback_tier": item["p3Tier"],
                    "_p3_sale_rate": item.get("p3SaleRate"),
                    "_stale_days": item.get("staleDays"),
                    "_comp_count": item.get("compCount") or 0,
                }
            elif priority == "P3":
                thin_skipped += 1
        if dormant_count:
            print(f"Skipping {dormant_count} dormant datasets (no Terapeak results on prior attempts)")
        if thin_skipped:
            hint = "outside the fallback tiers" if (fallback_tiers or gated) else "P3 monitor cadence, use --include-thin to include"
            print(f"Skipping {thin_skipped} thin-market datasets ({hint})")
        if priority_filtered:
            print(f"Skipping {priority_filtered} datasets by priority include/exclude filters")
        # Filter existing terms to backlog keys
        existing_keys = {t["term"] for t in terms}
        before = len(terms)
        terms = [t for t in terms if t["term"] in backlog_keys]
        for t in terms:
            t["_backlog_priority"] = backlog_priorities.get(t["term"])
            t.update(backlog_fallback.get(t["term"], {}))
        # Inject needs-data keys that have no CSV yet (new exports).
        # Try to find an existing CSV on disk via word-set matching so we
        # don't create duplicate files with a different naming convention.
        missing_keys = backlog_keys - existing_keys
        _csv_word_lookup = {}
        for _f in sorted(TERAPEAK_DIR.glob("*.csv")):
            _ws = frozenset(_f.stem.lower().replace("_", " ").replace("-", " ").split())
            _csv_word_lookup[_ws] = _f.name
        for key in sorted(missing_keys):
            key_ws = frozenset(key.lower().replace("-", " ").split())
            existing_csv = _csv_word_lookup.get(key_ws)
            if existing_csv:
                # CSV exists under a different naming -- use its filename
                search_term = existing_csv.replace(".csv", "").replace("_", " ")
                if backlog_filter and not (backlog_filter.search(search_term) or backlog_filter.search(key)):
                    continue
                terms.append({
                    "term": search_term,
                    "filename": existing_csv,
                    "_backlog_priority": backlog_priorities.get(key),
                    **backlog_fallback.get(key, {}),
                })
            else:
                # Genuinely new -- use the searchTerm from report as eBay query
                st = backlog_search_terms.get(key, key)
                if backlog_filter and not (backlog_filter.search(st) or backlog_filter.search(key)):
                    continue
                filename = re.sub(r'[^\w\s\-]', '', st).replace(' ', '_')[:80] + ".csv"
                terms.append({
                    "term": st,
                    "filename": filename,
                    "_backlog_priority": backlog_priorities.get(key),
                    **backlog_fallback.get(key, {}),
                })
        print(f"Backlog mode: {len(terms)} from report ({len(missing_keys)} new, {len(terms) - len(missing_keys)} existing), skipping {before - (len(terms) - len(missing_keys))} not in backlog")

    mixed_selection_applied = False
    if args.mixed_p01_fixed is not None or args.mixed_extra_min is not None or args.mixed_extra_max is not None:
        if not args.backlog:
            print("ERROR: mixed selection requires --backlog")
            sys.exit(2)
        p01_fixed = args.mixed_p01_fixed if args.mixed_p01_fixed is not None else 15
        extra_min = args.mixed_extra_min if args.mixed_extra_min is not None else 15
        extra_max = args.mixed_extra_max if args.mixed_extra_max is not None else 20
        if p01_fixed < 0 or extra_min < 0 or extra_max < 0:
            print("ERROR: mixed selection values must be non-negative")
            sys.exit(2)
        if extra_min > extra_max:
            print("ERROR: --mixed-extra-min cannot exceed --mixed-extra-max")
            sys.exit(2)

        def _pick(pool, count):
            if count <= 0 or not pool:
                return []
            take = min(len(pool), count)
            if args.shuffle:
                return random.sample(pool, take)
            return pool[:take]

        fallback_pool = [t for t in terms if t.get("_fallback_tier")]
        p01_pool = [t for t in terms if t.get("_backlog_priority") == "P0.1"]
        # US type seed items (#334H) are capped per pass so a large seed phase cannot crowd out P0-P2 refreshes.
        seed_pool = [
            t for t in terms
            if t.get("_us_seed") and t.get("_backlog_priority") != "P0.1" and not t.get("_fallback_tier")
        ]
        other_pool = [
            t for t in terms
            if t.get("_backlog_priority") != "P0.1" and not t.get("_fallback_tier") and not t.get("_us_seed")
        ]
        # Drained: nothing eligible in P0-P2 or any fallback tier. Only a valid, unfiltered
        # report may say so; an invalid report is a failure, never a drain. Generic benchmark
        # items (admitted by --include-thin) never leave P3 and do not count as eligible.
        unfiltered = not args.filter and include_priorities is None and not exclude_priorities
        if exit_on_drained and unfiltered and not any(not t.get("_generic") for t in terms):
            if not report_valid:
                print(f"ERROR: freshness report is not valid ({report_invalid_reason}); "
                      "refusing to treat an empty queue as drained")
                sys.exit(1)
            if gated:
                print("DRAINED: nothing eligible in P0-P2 or an active fallback tier "
                      f"(suspended by the yield gate: {', '.join(gated)})")
            else:
                print("DRAINED: no eligible dataset in P0-P2 or any fallback tier")
            return "drained"
        extra_target = random.randint(extra_min, extra_max)
        p01_target, other_target, total_target = mixed_selection_targets(
            p01_fixed, extra_target, len(p01_pool)
        )
        selected_p01 = _pick(p01_pool, p01_target)
        selected_seed = _pick(seed_pool, min(us_seed_cap, other_target))
        selected_other = _pick(other_pool, other_target - len(selected_seed))
        # Non-P0.1 slots that P0-P2 cannot fill go to more seed items, before any fallback tier.
        spare_other = other_target - len(selected_seed) - len(selected_other)
        if spare_other > 0:
            chosen_seed = {id(t) for t in selected_seed}
            selected_seed = selected_seed + _pick([t for t in seed_pool if id(t) not in chosen_seed], spare_other)
        selected_other = selected_other + selected_seed
        # Slots P0-P2 left empty first go to P0.1 items beyond the fixed share, then to the fallback
        # tiers, so the pass still uses the full batch size and no P0-P2 item waits behind a fallback.
        open_slots = max(0, total_target - len(selected_p01) - len(selected_other))
        surplus_p01 = []
        if requested_fallback_tiers and open_slots:
            chosen = {id(t) for t in selected_p01}
            surplus_p01 = _pick([t for t in p01_pool if id(t) not in chosen], open_slots)
            open_slots -= len(surplus_p01)
        selected_fallback = select_fallback_terms(fallback_pool, fallback_tiers, open_slots)
        terms = selected_p01 + surplus_p01 + selected_other + selected_fallback
        if args.shuffle and len(terms) > 1:
            random.shuffle(terms)
        mixed_selection_applied = True
        print(
            "Mixed backlog selection: "
            f"P0.1 {len(selected_p01)}/{p01_fixed}, "
            f"non-P0.1 {len(selected_other)}/{other_target}, "
            f"total {len(terms)}/{total_target}"
        )
        if surplus_p01:
            print(f"P0.1 surplus fill: {len(surplus_p01)} (open slots used by P0.1 items beyond the fixed share)")
        if seed_pool:
            print(f"US type seed: {len(selected_seed)} selected from {len(seed_pool)} eligible (guaranteed up to {us_seed_cap} per pass; spare slots go to more seed items)")
        if fallback_tiers:
            def _per_tier(items):
                return ", ".join(
                    f"{tier}={sum(1 for t in items if t['_fallback_tier'] == tier)}" for tier in fallback_tiers
                )
            print(f"Fallback pool: {len(fallback_pool)} eligible ({_per_tier(fallback_pool)})")
            print(f"Fallback fill: {len(selected_fallback)} ({_per_tier(selected_fallback)})")

    # Apply resume
    progress = load_progress()
    if args.resume:
        completed = set(progress.get("completed", []))
        before = len(terms)
        terms = [t for t in terms if t["term"] not in completed]
        print(f"Resuming: skipping {before - len(terms)} already completed")

    # Apply refresh mode: only keep coins whose CSV is older than --max-age days
    if args.refresh:
        cutoff = time.time() - (args.max_age * 86400)
        before = len(terms)
        stale_terms = []
        for t in terms:
            csv_path = CSV_DIR / t['filename']
            if not csv_path.exists():
                stale_terms.append(t)  # missing = needs scraping
            elif csv_path.stat().st_mtime < cutoff:
                stale_terms.append(t)  # older than max-age = stale
            # else: fresh enough, skip
        terms = stale_terms
        print(f"Refresh mode (max-age {args.max_age}d): {len(terms)} stale, skipping {before - len(terms)} fresh")

    # Apply terapeak-meta.json based filters (--min-comps, --exclude-low-volume).
    # Both filters read the same sidecar; load it once and share the lookup helper.
    if args.min_comps > 0 or args.exclude_low_volume:
        meta_path = PROJECT_DIR / "data" / "terapeak-meta.json"
        if meta_path.exists():
            import json as _json
            with open(meta_path) as f:
                _meta = _json.load(f)

            def _meta_entry(t):
                # Keys in terapeak-meta.json are lowercased search terms.
                term = t.get('term') or t.get('search_term', '')
                return _meta.get(term.lower()) or _meta.get(term)

            def _apply_meta_filter(terms, predicate, label):
                """Drop terms where predicate(entry) returns True. Logs skip count."""
                kept = []
                skipped = 0
                for t in terms:
                    if predicate(_meta_entry(t)):
                        skipped += 1
                    else:
                        kept.append(t)
                print(f"{label}: skipped {skipped} datasets")
                return kept

            if args.min_comps > 0:
                terms = _apply_meta_filter(
                    terms,
                    lambda entry: ((entry or {}).get('compCount') or 0) < args.min_comps,
                    f"Min-comps filter ({args.min_comps})",
                )

            if args.exclude_low_volume:
                terms = _apply_meta_filter(
                    terms,
                    lambda entry: bool(((entry or {}).get('identifiers') or {}).get('is_low_volume_candidate')),
                    "Exclude-low-volume filter (durable identifiers)",
                )
        else:
            if args.min_comps > 0:
                print(f"WARNING: --min-comps specified but {meta_path} not found, skipping filter")
            if args.exclude_low_volume:
                print(f"WARNING: --exclude-low-volume specified but {meta_path} not found, skipping filter")

    # Priority sort: thin-data CSVs first (fewest existing rows)
    if args.priority:
        def _csv_rows(t):
            csv_path = CSV_DIR / t['filename']
            if csv_path.exists():
                try:
                    return sum(1 for _ in open(csv_path)) - 1  # subtract header
                except Exception:
                    return 999
            return 0  # missing file = top priority
        terms.sort(key=_csv_rows)
        print(f"Priority sort: thin-data coins first")

    # Shuffle to avoid predictable alphabetical access patterns
    # (default on; disable with --no-shuffle when order matters)
    if args.shuffle and not mixed_selection_applied:
        random.shuffle(terms)
        print(f"Shuffled order for human-like access pattern")

    # Apply limit
    if args.limit:
        terms = terms[:args.limit]

    if not terms:
        print("No terms to process.")
        return

    if args.dry_run:
        print(f"\nDRY RUN -- would export {len(terms)} coins:")
        for i, t in enumerate(terms, 1):
            print(f"  {i}. {t['term']}")
        est_min = len(terms) * 15 / 60  # ~15 sec per coin
        print(f"\nEstimated time: ~{est_min:.0f} minutes")
        return

    print(f"\nExporting {len(terms)} coins...")
    print(f"App URL: {APP_URL}")
    print(f"Admin key: {'configured' if ADMIN_API_KEY else 'NOT SET (uploads will fail)'}")

    # Use headed mode when a display is available (VNC or desktop).
    # Headed mode avoids bot detection (headless gets CAPTCHA'd by eBay).
    use_headless = not has_display()
    if use_headless:
        print("  WARNING: No display detected. Headless mode may trigger CAPTCHA.")
        print("  Tip: Start a VNC server first, then export DISPLAY=:1")
    else:
        print(f"  Using display: {os.environ.get('DISPLAY', 'default')}")

    # ── Browser lifecycle helpers ─────────────────────────────
    # Chromium leaks memory on long-running SPA navigations.
    # Recycle the browser every BROWSER_RECYCLE_EVERY coins to avoid OOM crashes.
    # #199: Bumped default 40 -> 80 to reduce recycle overhead; env-tunable so
    # ops can dial back (e.g., to 40) if memory pressure returns, or raise
    # further (e.g., 120) once stability is confirmed in a long run.
    BROWSER_RECYCLE_EVERY = int(os.environ.get("BROWSER_RECYCLE_EVERY", "80"))

    pw_instance = sync_playwright().start()
    browser = None
    context = None
    page = None

    def launch_browser():
        nonlocal browser, context, page
        if browser:
            try:
                save_cookies(context)
                browser.close()
            except Exception:
                pass
        browser = pw_instance.chromium.launch(
            headless=use_headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-infobars",
                "--window-size=1280,900",
            ],
        )
        vw = 1280 + random.randint(-40, 40)
        vh = 900 + random.randint(-30, 30)
        context = browser.new_context(
            viewport={"width": vw, "height": vh},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/134.0.0.0 Safari/537.36"
            ),
        )
        context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => false });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
            window.chrome = { runtime: {} };
        """)
        load_cookies(context)
        page = context.new_page()
        return page

    # Initial launch + verify
    page = launch_browser()
    print("Verifying session...")
    page.goto(EBAY_RESEARCH_URL, wait_until="domcontentloaded")
    wait_for_research_page(page)  # #198: selector-bounded, sleep(3) fallback
    verify_url = page.url
    print(f"  Verification URL: {verify_url}")
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(DOWNLOAD_DIR / "_debug_verify_session.png"))

    if not is_logged_in(page):
        print("ERROR: Session expired. Run --login-manual to refresh cookies.")
        browser.close()
        pw_instance.stop()
        return

    print("Session valid. Starting exports...\n")

    success = 0
    failed = 0
    uploaded = 0
    consecutive_crashes = 0
    bot_blocked = False
    next_coffee = random.randint(*COFFEE_BREAK_EVERY)

    for i, entry in enumerate(terms):
        term = entry["term"]
        search_query = entry.get("search_query", term)
        pct = round((i + 1) / len(terms) * 100)

        # Recycle browser every N coins to prevent OOM
        if i > 0 and i % BROWSER_RECYCLE_EVERY == 0:
            print(f"  ... recycling browser (memory management) ...")
            try:
                page = launch_browser()
                reset_sort_state()
                consecutive_crashes = 0
            except Exception as e:
                print(f"  FATAL: Browser restart failed: {e}")
                break

        print(f"  [{pct:3d}%] {term}...", end=" ", flush=True)

        try:
            csv_path = do_search_and_export(page, search_query, DOWNLOAD_DIR)

            # Bot detection abort
            if csv_path == "BOT_BLOCKED":
                print("BOT BLOCKED")
                print("\n  BOT DETECTION: hard challenge signal. Stopping now for mandatory Cooldown.")
                failed += 1
                bot_blocked = record_hard_challenge(progress, term)
                break

            if _skip_headless_fallback(entry, csv_path, term, progress):
                failed += 1
            elif csv_path and csv_path.exists():
                # Verify CSV has content
                size = csv_path.stat().st_size
                if size < 50:
                    print(f"EMPTY (file too small: {size}B)")
                    failed += 1
                    progress.setdefault("failed", []).append(term)
                    continue

                # Merge with existing CSV (preserve deep-paginated data)
                dest = CSV_DIR / entry["filename"]
                dest = _stage_dataset(csv_path, dest, term)
                _dataset_yield[term]["tier"] = entry.get("_fallback_tier") or "primary"

                # Upload to app with aggregationMeta
                now = datetime.now().isoformat()
                meta = {"page1At": now}
                if args.refresh:
                    meta["lastRefreshAt"] = now

                prior_result = drain_upload(log_result=False)
                success_delta, upload_delta, failed_delta = _record_upload_result(
                    prior_result, progress
                )
                success += success_delta
                uploaded += upload_delta
                failed += failed_delta

                if not _async_upload_disabled:
                    upload_csv_async(dest, term, aggregation_meta=meta)
                    print("SAVED (upload pending)")
                else:
                    ok, msg = upload_csv(dest, term, aggregation_meta=meta)
                    success_delta, upload_delta, failed_delta = _record_sync_upload_result(
                        term, ok, msg, progress
                    )
                    success += success_delta
                    uploaded += upload_delta
                    failed += failed_delta
                _emit_yield(term)
            else:
                print("NO EXPORT (no results or button not found)")
                _report_no_data(term)
                failed += 1
                progress.setdefault("failed", []).append(term)

        except CooldownPersistenceError as error:
            print(f"FATAL: {error}", file=sys.stderr)
            bot_blocked = True
            try:
                browser.close()
            except Exception:
                pass
            break
        except PlaywrightTimeout:
            print("TIMEOUT")
            failed += 1
            progress.setdefault("failed", []).append(term)
        except Exception as e:
            err_str = str(e)
            print(f"ERROR: {err_str}")
            failed += 1
            progress.setdefault("failed", []).append(term)

            if isinstance(e, UploadPipelineStalled):
                print("\n  UPLOAD PIPELINE STALLED. Stopping to avoid concurrent uploads.")
                save_progress(progress)
                break

            # Auto-recover from page/browser crashes
            if "crash" in err_str.lower() or "target closed" in err_str.lower():
                consecutive_crashes += 1
                if consecutive_crashes >= 5:
                    print("\n  TOO MANY CRASHES. Stopping to avoid infinite loop.")
                    save_progress(progress)
                    break
                print(f"  ... browser crashed, restarting ({consecutive_crashes}/5) ...")
                try:
                    page = launch_browser()
                except Exception as e2:
                    print(f"  FATAL: Browser restart failed: {e2}")
                    save_progress(progress)
                    break
            else:
                consecutive_crashes = 0

        # Save progress after each item (for resume)
        save_progress(progress)

        # Human-like delay between searches
        if i < len(terms) - 1:
            # Occasional "coffee break" -- long pause to look natural
            if (i + 1) >= next_coffee:
                pause = random.uniform(*COFFEE_BREAK_DURATION)
                print(f"  ... taking a {pause:.0f}s break (human pacing) ...")
                time.sleep(pause)
                next_coffee = i + 1 + random.randint(*COFFEE_BREAK_EVERY)
            else:
                rand_delay(DELAY_BETWEEN_SEARCHES)

        # Re-check login every 25 searches (sessions can expire)
        if (i + 1) % 25 == 0:
            if not is_logged_in(page):
                print("\n  SESSION EXPIRED. Saving progress...")
                save_progress(progress)
                print(f"  Run --login to refresh, then --run --resume to continue.")
                break

    try:
        final_result = drain_upload(log_result=False)
    except UploadPipelineStalled as e:
        print(f"  WARNING: {e}; process will wait for the active non-daemon upload")
        final_result = None
    success_delta, upload_delta, failed_delta = _record_upload_result(final_result, progress)
    success += success_delta
    uploaded += upload_delta
    failed += failed_delta
    save_progress(progress)

    # Cleanup
    try:
        save_cookies(context)
        browser.close()
    except Exception:
        pass
    pw_instance.stop()

    print(f"\n=== Export Complete ===")
    print(f"  Succeeded:  {success}")
    print(f"  Uploaded:   {uploaded}")
    print(f"  Failed:     {failed}")
    print(f"  Remaining:  {len(terms) - success - failed}")
    if failed > 0:
        print(f"\n  Run with --resume to retry failed coins next time.")
    return not bot_blocked


# ── CLI ─────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Semi-automated Terapeak CSV exporter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 scripts/terapeak-export.py --login                 # Browser login (needs display)
  python3 scripts/terapeak-export.py --login-manual          # Paste cookies interactively
  python3 scripts/terapeak-export.py --cookie-file c.json    # Import cookies from file
  python3 scripts/terapeak-export.py --run                   # Export all coins
  python3 scripts/terapeak-export.py --run --limit 10   # Export first 10
  python3 scripts/terapeak-export.py --run --filter "Morgan"  # Morgans only
  python3 scripts/terapeak-export.py --run --resume     # Continue after interruption
  python3 scripts/terapeak-export.py --run --refresh --max-age 30  # Refresh CSVs older than 30 days
  python3 scripts/terapeak-export.py --run --refresh --max-age 14 --filter "Morgan"  # Refresh stale Morgans
  python3 scripts/terapeak-export.py --batch 10              # Smart batch: 10 coins, priority order
  python3 scripts/terapeak-export.py --batch 8 --filter "Perth"  # 8 Perth coins, thinnest first
  python3 scripts/terapeak-export.py --dry-run --priority    # Show order with priority sort
  python3 scripts/terapeak-export.py --check            # Check cookie freshness
        """,
    )
    parser.add_argument("--login", action="store_true", help="Open browser for manual eBay login (needs display)")
    parser.add_argument("--login-manual", action="store_true", help="Paste cookies interactively (for Codespaces)")
    parser.add_argument("--cookie-file", type=str, metavar="PATH", help="Import cookies from a JSON file")
    parser.add_argument("--run", action="store_true", help="Run the export loop (headless in containers)")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be exported")
    parser.add_argument("--check", action="store_true", help="Check if cookies are still valid")
    parser.add_argument("--resume", action="store_true", help="Skip already-completed coins")
    parser.add_argument("--refresh", action="store_true", help="Refresh mode: only process coins whose CSV is older than --max-age days")
    parser.add_argument("--max-age", type=int, default=14, metavar="DAYS", help="Max CSV age in days for --refresh mode (default: 14)")
    parser.add_argument("--min-comps", type=int, default=0, metavar="N", help="Skip datasets with fewer than N comps in terapeak-meta.json (excludes low-signal coins, e.g. --min-comps 10)")
    parser.add_argument("--exclude-low-volume", action="store_true", help="Skip datasets tagged identifiers.is_low_volume_candidate in terapeak-meta.json (durable tag from build-evidence-index.js)")
    parser.add_argument("--filter", type=str, help="Only export terms matching this regex")
    parser.add_argument("--limit", type=int, help="Max number of coins to export")
    parser.add_argument("--priority", action="store_true", help="Sort by data quality: thin-data coins first")
    parser.add_argument("--shuffle", action="store_true", default=True, help="Shuffle order for human-like patterns (default: on)")
    parser.add_argument("--no-shuffle", action="store_false", dest="shuffle", help="Disable shuffle (preserve alphabetical order)")
    parser.add_argument("--batch", type=int, metavar="N", help="Run N coins then stop (use with cron/scheduler)")
    parser.add_argument("--backlog", type=str, metavar="FILE", help="Read freshness-report.json and use its refresh-page1 items as work queue")
    parser.add_argument("--include-thin", action="store_true", help="Include P3 thin-market datasets in backlog mode (default: P0-P2 only)")
    parser.add_argument("--priority-include", type=str, metavar="LIST", help="Backlog-only: comma-separated priority allowlist (e.g. 'P0.1,P0')")
    parser.add_argument("--priority-exclude", type=str, metavar="LIST", help="Backlog-only: comma-separated priority denylist (e.g. 'P0.1')")
    parser.add_argument("--mixed-p01-fixed", type=int, metavar="N", help="Backlog-only mixed mode: fixed count drawn from P0.1 queue")
    parser.add_argument("--mixed-extra-min", type=int, metavar="N", help="Backlog-only mixed mode: minimum random count drawn from non-P0.1 queue")
    parser.add_argument("--mixed-extra-max", type=int, metavar="N", help="Backlog-only mixed mode: maximum random count drawn from non-P0.1 queue")
    parser.add_argument("--fallback-tiers", type=str, metavar="LIST", help="Mixed backlog mode: comma-separated P3 tiers (or 'all') that fill batch slots P0-P2 leaves empty, in order: " + ", ".join(FALLBACK_TIER_ORDER))
    parser.add_argument("--exit-on-drained", action="store_true", help=f"Mixed backlog mode: exit {EXIT_DRAINED} when a valid report has no eligible dataset in P0-P2 or any fallback tier")
    parser.add_argument("--fallback-gate-min-rate", type=float, metavar="RATE", default=gate_rate_from_env(), help=f"Suspend a fallback tier for {FALLBACK_GATE_EXPIRY_DAYS} days when, over its last {FALLBACK_GATE_WINDOW_PASSES} passes (at least {FALLBACK_GATE_MIN_ATTEMPTS} attempts), fewer than this share of its datasets kept rows (default {FALLBACK_GATE_DEFAULT_MIN_RATE}; 0 disables; env TERAPEAK_FALLBACK_GATE_MIN_RATE)")
    parser.add_argument("--us-seed-max-per-pass", type=int, metavar="N", default=us_seed_cap_from_env(), help=f"Mixed backlog mode: slots guaranteed to US type seed items (#334H) each pass, so they cannot crowd out P0-P2 refreshes; unfilled non-P0.1 slots still go to more seed items (default {US_SEED_DEFAULT_MAX_PER_PASS}; 0 = only spare slots; env TERAPEAK_US_SEED_MAX_PER_PASS)")

    args = parser.parse_args()

    # --batch N implies --run --resume --priority --limit N
    if args.batch:
        args.run = True
        args.resume = True
        args.priority = True
        if not args.limit:
            args.limit = args.batch

    scraper_action = None
    if args.login:
        scraper_action = "login"
    elif args.login_manual:
        scraper_action = "login-manual"
    elif args.cookie_file:
        scraper_action = "cookie-file"
    elif args.run and not args.dry_run:
        scraper_action = "run"
    action_lock = None
    if scraper_action:
        machine_id = scraper_machine_id()
        lock_path = PROJECT_DIR / "cache" / f"terapeak-risk-state-{machine_id}.scraper.lock"
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        action_lock = open(lock_path, "a", encoding="utf-8")
        try:
            fcntl.flock(action_lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("[risk:FAIL] Another Terapeak exporter action is active; refusing parallel login or collection", file=sys.stderr)
            action_lock.close()
            sys.exit(2)

    try:
        if scraper_action:
            try:
                guard_scraper_action(scraper_action, state_path=None, cooldown_seconds=None, args=args)
            except (OSError, RuntimeError, ValueError) as error:
                print(f"[risk:FAIL] {error}", file=sys.stderr)
                sys.exit(2)
        ok = True
        if args.login:
            ok = do_login()
        elif args.login_manual:
            ok = do_login_manual()
        elif args.cookie_file:
            ok = do_cookie_file(args.cookie_file)
        elif args.run or args.dry_run:
            ok = do_export_run(args)
        elif args.check:
            check_cookies()
        else:
            parser.print_help()

        if ok == "drained":
            sys.exit(EXIT_DRAINED)
        if ok is False:
            sys.exit(1)
    finally:
        if action_lock:
            fcntl.flock(action_lock.fileno(), fcntl.LOCK_UN)
            action_lock.close()


if __name__ == "__main__":
    main()
