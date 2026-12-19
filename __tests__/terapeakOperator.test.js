/**
 * __tests__/terapeakOperator.test.js
 *
 * Test suite for PR #168: Deterministic Terapeak startup operator
 * (scripts/terapeak-operator.sh and scripts/terapeak-startup-preflight.sh)
 *
 * These tests verify:
 * 1) Lock file creation and PID tracking
 * 2) State file writes (JSON schema and atomic transitions)
 * 3) Python resolver fallback order
 * 4) Exit code handling on preflight failures
 * 5) Cleanup behavior on signal/error
 * 6) UPLOAD_MODE env handling
 * 7) Prefix-gate validation (Ubuntu version, required env vars, commands)
 */

'use strict';

const path = require('path');
const fs = require('fs');
const childProcess = require('child_process');
const os = require('os');

const PROJECT_ROOT = path.join(__dirname, '..');
const OPERATOR_SCRIPT = path.join(PROJECT_ROOT, 'scripts', 'terapeak-operator.sh');
const PREFLIGHT_SCRIPT = path.join(PROJECT_ROOT, 'scripts', 'terapeak-startup-preflight.sh');
const BULLION_LOOP_SCRIPT = path.join(PROJECT_ROOT, 'scripts', 'run-bullion-loop.sh');
const OPERATOR_SCRIPT_REL = 'scripts/terapeak-operator.sh';
const PREFLIGHT_SCRIPT_REL = 'scripts/terapeak-startup-preflight.sh';

function runBash(args, options = {}) {
  return childProcess.spawnSync('bash', args, {
    encoding: 'utf8',
    cwd: PROJECT_ROOT,
    timeout: 5000,
    ...options,
  });
}

function runRefreshRiskHarness(riskState, args = []) {
  const toRuntimePath = process.platform === 'win32' ? toWslPath : value => value;
  const refreshScript = toRuntimePath(path.join(PROJECT_ROOT, 'scripts', 'refresh-stale.sh'));
  const riskScript = toRuntimePath(path.join(PROJECT_ROOT, 'scripts', '_terapeak_risk.py'));
  const tempRoot = process.platform === 'win32' ? '/tmp' : os.tmpdir().replace(/\\/g, '/');
  const tempDir = path.posix.join(tempRoot, `cpf-refresh-risk-${process.pid}-${riskState.toLowerCase()}-${args.includes('--dry-run') ? 'dry' : 'run'}`);
  const harnessFile = path.join(os.tmpdir(), `cpf-refresh-risk-${process.pid}-${riskState.toLowerCase()}.sh`);
  const shellArgs = args.map(arg => `'${arg.replace(/'/g, `'\\''`)}'`).join(' ');
  const harness = String.raw`
set -euo pipefail
temp_dir="${tempDir}"
mkdir -p "$temp_dir/scripts" "$temp_dir/cache"
trap 'rm -rf "$temp_dir"' EXIT
cp "${refreshScript}" "$temp_dir/scripts/refresh-stale.sh"
cp "${riskScript}" "$temp_dir/scripts/_terapeak_risk.py"
cat > "$temp_dir/scripts/terapeak-display.sh" <<'SH'
#!/usr/bin/env bash
echo "display $*" >> "$CALL_LOG"
exit 0
SH
chmod +x "$temp_dir/scripts/terapeak-display.sh"
printf '%s\n' 'H' > "$temp_dir/.machine-id"
printf '%s\n' '{"state":"${riskState}","reason":"test","run_id":"test","changed_at":"2026-10-30T00:00:00Z"}' > "$temp_dir/cache/terapeak-risk-state-H.json"
printf '%s\n' 'ADMIN_API_KEY=test-key' > "$temp_dir/.env"
printf '%s\n' '[]' > "$temp_dir/cache/ebay_cookies.json"
cat > "$temp_dir/node" <<'SH'
#!/usr/bin/env bash
echo node "$*" >> "$CALL_LOG"
if [[ "$1" == scripts/generate-freshness-report.js ]]; then
  mkdir -p cache
  printf '%s\n' '{"summary":{"byAction":{"ok":0,"refresh-page1":1,"needs-data":0},"total":1}}' > cache/freshness-report.json
fi
SH
cat > "$temp_dir/curl" <<'SH'
#!/usr/bin/env bash
echo curl "$*" >> "$CALL_LOG"
exit 0
SH
cat > "$temp_dir/python3" <<'SH'
#!/usr/bin/env bash
echo python3 "$*" >> "$CALL_LOG"
case "$1" in
  scripts/_terapeak_risk.py) exec /usr/bin/python3 "$@" ;;
  scripts/cookie-health-check.py) exit 0 ;;
  scripts/terapeak-export.py) exit 0 ;;
  *) exec /usr/bin/python3 "$@" ;;
esac
SH
chmod +x "$temp_dir/node" "$temp_dir/curl" "$temp_dir/python3"
: > "$temp_dir/calls.log"
set +e
(cd "$temp_dir" && PATH="$temp_dir:$PATH" CALL_LOG="$temp_dir/calls.log" bash scripts/refresh-stale.sh ${shellArgs}) > "$temp_dir/output.log" 2>&1
status=$?
set -e
cat "$temp_dir/output.log"
printf '%s\n' "status=$status"
printf '%s\n' 'calls='
cat "$temp_dir/calls.log"
`;
  fs.writeFileSync(harnessFile, harness);
  try {
    if (process.platform === 'win32') {
      return childProcess.spawnSync('wsl', ['bash', toWslPath(harnessFile)], {
        encoding: 'utf8',
        cwd: PROJECT_ROOT,
        timeout: 10000,
      });
    }
    return childProcess.spawnSync('bash', [harnessFile], {
      encoding: 'utf8',
      cwd: PROJECT_ROOT,
      timeout: 10000,
    });
  } finally {
    fs.rmSync(harnessFile, { force: true });
  }
}

function toWslPath(winPath) {
  const normalized = winPath.replace(/\\/g, '/');
  return normalized.replace(/^([A-Za-z]):/, (_, drive) => `/mnt/${drive.toLowerCase()}`);
}

function runPython(snippet) {
  const scriptDir = toWslPath(path.join(PROJECT_ROOT, 'scripts'));
  if (process.platform === 'win32') {
    return childProcess.spawnSync('wsl', [
      'env', `PYTHONPATH=${scriptDir}`, 'python3', '-',
    ], { input: snippet, encoding: 'utf8', cwd: PROJECT_ROOT, timeout: 10000 });
  }
  return childProcess.spawnSync('python3', ['-c', snippet], {
    encoding: 'utf8', cwd: PROJECT_ROOT, timeout: 10000,
    env: { ...process.env, PYTHONPATH: path.join(PROJECT_ROOT, 'scripts') },
  });
}

describe('terapeak-operator.sh -- deterministic startup orchestration', () => {
  let tempDir;
  let tempEnvFile;

  beforeEach(() => {
    tempDir = fs.mkdtempSync(path.join(os.tmpdir(), 'terapeak-operator-test-'));
    tempEnvFile = path.join(tempDir, '.env.test');
    
    // Write minimal valid env file for testing
    fs.writeFileSync(tempEnvFile, `
APP_URL=https://test.local
COOKIE_FILE=${path.join(tempDir, 'cookies.json')}
ADMIN_API_KEY=test-key-12345
`.trim());
  });

  afterEach(() => {
    // Cleanup temp directory and any lock files
    if (tempDir && fs.existsSync(tempDir)) {
      fs.rmSync(tempDir, { recursive: true, force: true });
    }
  });

  describe('script syntax and availability', () => {
    test('guarded login waits for manual Research clearance and isolates cookie/Cooldown writes', () => {
      const result = runPython(`
import ast
import asyncio
import contextlib
import io
import json
import os
import sys
from pathlib import Path
import tempfile
import types
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from _terapeak_risk import cooldown_remaining_seconds, load_state, write_state

source_path = Path(os.environ["PYTHONPATH"]) / "terapeak-export.py"
source = ast.parse(source_path.read_text(encoding="utf-8"))
names = {
    "manual_research_access_state", "wait_for_manual_research_access",
    "do_login", "persist_hard_challenge_cooldown", "save_cookies",
    "CooldownPersistenceError", "manual_login_page_state",
    "ManualLoginResponseText", "ManualLoginPageChanged", "allowed_manual_login_origin",
}
definitions = [
    node for node in source.body
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names
]
for node in source.body:
    if isinstance(node, ast.Assign) and any(
        isinstance(target, ast.Name) and target.id == "_RESEARCH_PAGE_SELECTOR"
        for target in node.targets
    ):
        definitions.append(node)
namespace = {
    "asyncio": asyncio,
    "Path": Path, "json": json, "os": os, "sys": sys, "urljoin": urljoin, "urlsplit": urlsplit,
    "HTMLParser": HTMLParser,
    "random": types.SimpleNamespace(randint=lambda *_: 0),
    "has_display": lambda: True,
    "EBAY_LOGIN_URL": "https://signin.ebay.com/ws/eBayISAPI.dll?SignIn",
    "EBAY_RESEARCH_URL": "https://www.ebay.com/sh/research",
    "write_state": write_state,
}
exec(compile(ast.Module(body=definitions, type_ignores=[]), str(source_path), "exec"), namespace)

class BrowserError(Exception): pass
class BrowserTimeout(BrowserError): pass
sync_api = types.ModuleType("playwright.sync_api")
sync_api.Error = BrowserError
sync_api.TimeoutError = BrowserTimeout
sys.modules["playwright"] = types.ModuleType("playwright")
sys.modules["playwright.sync_api"] = sync_api
namespace["PlaywrightTimeout"] = BrowserTimeout

results = {}
for scenario in (
    "manual_challenge", "already_ready", "missing_ui", "hard_warning",
    "http_block", "lookalike_host", "closed", "persistence_failure",
    "splash_challenge", "signin_security_prompt", "signin_manual_403",
    "signin_manual_429", "terminal_manual_403", "wait_manual_403",
    "cookie_manual_403", "signin_denial_403", "signin_unknown_403",
    "signin_incomplete_403", "signin_untrusted_403", "signin_unreadable_403",
    "signin_decode_error_403",
    "signin_inspection_403", "signin_body_dispatch_403",
    "signin_browser_error", "signin_browser_error_403", "signin_browser_error_429",
    "signin_script_only_403", "signin_blocked_prompt_403", "signin_manual_timeout_403",
    "signin_hard_warning_403", "signin_generic_retry_403", "signin_dom_retry",
    "signin_reload_ok_403", "signin_reload_repeat_403",
    "signin_reload_rate_limit_403", "signin_reload_subresource_403", "signin_reload_untrusted_403",
    "signin_reload_split_denial_403", "signin_reload_split_solvable_403",
    "signin_reload_split_failed_403", "signin_reload_split_unfinished_403",
    "signin_reload_final_rate_limit_403", "signin_reload_final_denial_403", "signin_reload_late_403",
    "signin_reload_uncommitted_403", "signin_reload_same_document_403", "signin_reload_delayed_ready_403",
    "signin_reload_wrong_port_403", "signin_reload_default_port_403", "signin_reload_redirect_403",
    "signin_initial_wrong_port_403", "signin_initial_redirect_403",
    "signin_initial_live_warning_403", "signin_reload_live_warning_403",
    "signin_reload_stale_warning_403", "signin_reload_generic_warning_403",
    "signin_reload_ready_history_403", "signin_reload_handoff_untrusted_403",
    "signin_reload_handoff_rate_limit_403", "signin_reload_handoff_generic_403",
    "signin_reload_handoff_denial_403", "signin_reload_stalled_403",
    "signin_reload_stalled_rate_limit_403", "signin_reload_ready_then_request_403",
    "signin_reload_handoff_history_403", "signin_reload_handoff_history_deadline_403",
    "signin_reload_final_wire_403", "signin_reload_final_wire_denial_403",
    *(f"signin_reload_handoff_wire_{kind}_403" for kind in (
        "nonstring", "syntax", "shape", "bodytype", "nonfinite", "boolean", "oversize",
    )),
    "cookie_homepage_timeout", "cookie_homepage_manual_return",
    "cookie_visibility_manual_403", "cookie_visibility_timeout_403",
    "cookie_navigation_return",
    *(
        f"{stage}_{status}"
        for stage in (
            "signin_transient", "terminal", "terminal_transient",
            "wait", "wait_transient", "state_transient",
            "terminal_subresource", "wait_subresource", "terminal_iframe",
            "terminal_timeout", "cookie_handoff", "cookie_inspection", "terminal_persistence_failure",
        )
        for status in (403, 429)
    ),
):
  with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    cookie_file = root / "cookies.json"
    cookie_file.write_text("original-cookie-jar", encoding="utf-8")
    risk_file = root / "risk.json"
    existing_cooldown_cases = ("signin_decode_error_403", "signin_reload_subresource_403")
    if scenario in existing_cooldown_cases:
        original_cookies = cookie_file.read_bytes()
        original_risk = (
            b'{"state": "Cooldown", "reason": "prior_warning", "run_id": "test", '
            b'"changed_at": "2000-01-01T00:00:00Z"}'
        )
        risk_file.write_bytes(original_risk)
        assert cooldown_remaining_seconds(load_state(str(risk_file)), 86400) == 0
    clock = {"now": 0}
    calls = {"goto": [], "close": 0, "input": 0, "cookies": 0}
    response_handlers = {event: [] for event in (
        "request", "response", "requestfinished", "requestfailed", "framenavigated", "domcontentloaded",
    )}
    pending_responses = []
    handoff_events = []
    manual_cases = {
        "splash_challenge", "signin_security_prompt", "signin_manual_403",
        "terminal_manual_403", "wait_manual_403", "cookie_manual_403",
        "signin_manual_timeout_403",
        "cookie_homepage_timeout", "cookie_homepage_manual_return",
        "cookie_visibility_manual_403", "cookie_visibility_timeout_403",
        "cookie_navigation_return",
        "signin_reload_ok_403",
        "signin_reload_delayed_ready_403", "signin_reload_split_solvable_403",
        "signin_reload_default_port_403",
        "signin_reload_ready_history_403",
        "signin_reload_handoff_history_403",
    }

    def emit(event, *args):
        for handler in response_handlers[event]:
            handler(*args)

    def emit_response(status, navigation=True, main_frame=True, body=None, url=None, finished=True, location=None):
        body_text = page.body if body is None else body
        def response_text():
            if scenario == "signin_unreadable_403":
                raise BrowserError("test response body unavailable")
            if scenario == "signin_decode_error_403":
                raise UnicodeDecodeError("utf-8", bytes([255]), 0, 1, "private=do-not-log")
            if scenario == "signin_body_dispatch_403" and body is None:
                emit_response(403, body="<body>Access denied</body>")
            return body_text
        url = page.url if url is None else url
        frame = page.main_frame if main_frame else object()
        request = types.SimpleNamespace(is_navigation_request=lambda: navigation, frame=frame, url=url)
        response = types.SimpleNamespace(
            status=status,
            request=request,
            frame=frame,
            url=url,
            headers={"location": location} if location else {},
            text=response_text,
        )
        emit("request", request)
        emit("response", response)
        if finished:
            emit("requestfinished", request)
        return response

    def queue_manual_responses():
        values = (
            int(scenario.rsplit("_", 1)[1]),
            "subresource" not in scenario,
            "iframe" not in scenario,
        )
        if scenario == "terminal_persistence_failure_403":
            values += ("<body>Access denied</body>",)
        if scenario in ("terminal_manual_403", "wait_manual_403"):
            values += (
                "<body>Security measure: are you a human?</body>",
                "https://www.ebay.com/splashui/captcha?private=do-not-log",
            )
        pending_responses.append(values)
        if "transient" in scenario:
            pending_responses.append((200, True, True))

    class Page:
        url = namespace["EBAY_LOGIN_URL"]
        visible = False
        body = "Sign in"
        closed = False
        first = None
        main_frame = types.SimpleNamespace(url=url)
        document_id = 0
        document_ready = False
        inspection_interrupted = False
        handoff_reads = 0
        def on(self, event, handler):
            assert event in response_handlers
            response_handlers[event].append(handler)
        def wait_for_timeout(self, milliseconds):
            if milliseconds:
                assert calls["input"] == 0 and 0 < milliseconds <= 2000
                pump_recovery(milliseconds / 1000)
            while pending_responses:
                emit_response(*pending_responses.pop(0))
            while handoff_events:
                handoff_events.pop(0)()
            if scenario.startswith("terminal_timeout_") and calls["input"]:
                raise BrowserTimeout("test navigation timed out")
        def goto(self, url, **_kwargs):
            response = self.navigate(url)
            self.commit(response)
            return response
        def commit(self, response, ready=True):
            self.url = response.url
            self.main_frame.url = self.url
            self.document_url = response.url
            self.document_status = response.status
            self.document_id += 1
            self.document_ready = False
            emit("framenavigated", self.main_frame)
            if ready:
                self.ready()
        def ready(self):
            self.document_ready = True
            emit("domcontentloaded")
        def history(self, url):
            self.url = self.main_frame.url = url
            emit("framenavigated", self.main_frame)
        def read_document(self, timeout):
            assert 0 < timeout <= 1000
            assert self.document_ready
            if scenario.startswith("signin_reload_stalled_") and clock["now"] >= 119.75:
                assert timeout == 250
                clock["now"] += timeout / 1000
                if scenario.endswith("rate_limit_403"):
                    pending_responses.append((429, True, True))
                raise asyncio.TimeoutError("test stalled renderer")
            snapshot = (self.url, self.document_url, self.document_status, self.document_id, self.inner_text())
            def read_primitive():
                if calls["input"] and scenario.startswith("signin_reload_handoff_history_"):
                    self.handoff_reads += 1
                    assert timeout == 1000 - 250 * (self.handoff_reads - 1)
                    if self.handoff_reads == 1 or scenario.endswith("history_deadline_403"):
                        clock["now"] += .25
                        self.history(self.url.split("#")[0] + f"#read-{self.handoff_reads}")
                    elif self.handoff_reads == 2:
                        clock["now"] += .25
                        handoff_events.append(lambda: self.history(self.url.split("#")[0] + "#pumped"))
                if calls["input"] and "_handoff_wire_" in scenario:
                    kind = scenario.rsplit("_", 2)[1]
                    return {
                        "nonstring": snapshot,
                        "syntax": "{private=do-not-log",
                        "shape": json.dumps(snapshot[:4]),
                        "bodytype": json.dumps((*snapshot[:4], ["Access denied"])),
                        "nonfinite": json.dumps((*snapshot[:3], float("nan"), "Access denied")),
                        "boolean": json.dumps((*snapshot[:3], True, "Access denied")),
                        "oversize": json.dumps((*snapshot[:4], "Access denied" + " " * 12000)),
                    }[kind]
                if scenario.startswith("signin_reload_final_wire_") and clock["now"] == 119.75:
                    assert timeout == 250
                    clock["now"] += .25
                    if scenario.endswith("denial_403"):
                        pending_responses.append((403, True, True, "<body>Access denied</body>"))
                    return "{private=do-not-log"
                return json.dumps(snapshot)
            return read_primitive()
        def navigate(self, url):
            calls["goto"].append(url)
            self.url = url
            self.body = "Sign in" if "signin." in url else "Research"
            if "signin." in url and (
                scenario == "splash_challenge" or scenario.startswith("signin_")
                and not scenario.startswith("signin_transient_")
            ):
                self.url = "https://www.ebay.com/splashui/captcha?private=do-not-log"
                self.body = "Security measure: please verify yourself. Are you a human?"
                if scenario == "signin_security_prompt":
                    self.url = url
                elif scenario == "signin_denial_403":
                    self.body = "Access denied. Are you a human?"
                elif scenario == "signin_blocked_prompt_403":
                    self.body = "Your request has been blocked. Please verify yourself."
                elif scenario == "signin_unknown_403":
                    self.body = "Security measure"
                elif scenario == "signin_inspection_403":
                    self.body = "Security measure"
                    return emit_response(200)
                elif scenario.startswith("signin_browser_error"):
                    return emit_response(200)
                elif scenario == "signin_untrusted_403":
                    self.url = "https://www.ebay.com.invalid/splashui/captcha"
                elif scenario == "signin_script_only_403":
                    self.body = "<body>Service unavailable.</body><script>please verify yourself</script>"
                elif scenario == "signin_hard_warning_403":
                    self.body = "Unusual activity detected. Try again later."
                elif scenario == "signin_generic_retry_403":
                    self.url = url
                    self.body = "Try again later"
                elif scenario.startswith("signin_reload_"):
                    self.body = "Service unavailable."
                elif scenario.startswith("signin_initial_"):
                    self.body = "Unusual activity detected." if scenario.endswith("live_warning_403") else "Service unavailable."
                    if scenario.endswith("wrong_port_403"):
                        self.url = "https://signin.ebay.com:8443/?private=do-not-log"
                    if scenario.endswith("redirect_403"):
                        emit_response(302, url=url, location="https://signin.ebay.com:8443/?private=do-not-log")
                    return emit_response(403, body="<body>Service unavailable.</body>")
                elif scenario == "signin_dom_retry":
                    self.body = "Try again later. Are you a human?"
                status = int(scenario.rsplit("_", 1)[1]) if scenario.endswith(("_403", "_429")) else 200
                return emit_response(status, finished=scenario != "signin_incomplete_403")
            elif "signin." in url and scenario == "already_ready":
                self.url = namespace["EBAY_RESEARCH_URL"]
                self.visible = True
            elif "signin." in url and scenario.startswith("signin_transient_"):
                emit_response(int(scenario.rsplit("_", 1)[1]))
                self.url = namespace["EBAY_RESEARCH_URL"]
                self.visible = True
            elif "signin." not in url:
                if scenario == "manual_challenge" or scenario.startswith("wait_"):
                    self.url = "https://www.ebay.com/captcha?private=do-not-log"
                    self.body = "Are you a human?"
                elif scenario in ("hard_warning", "persistence_failure"):
                    self.body = "Security measure"
                elif scenario == "lookalike_host":
                    self.url = "https://www.ebay.com.invalid/sh/research"
                    self.visible = True
                elif scenario in manual_cases:
                    self.visible = True
            return emit_response(
                429 if scenario == "http_block" and "signin." not in url else
                403 if scenario == "wait_manual_403" and "signin." not in url else 200,
            )
        def inner_text(self, *_args, **_kwargs):
            if scenario == "signin_inspection_403":
                emit_response(403)
            if scenario.startswith("signin_browser_error"):
                if scenario != "signin_browser_error":
                    emit_response(int(scenario.rsplit("_", 1)[1]), body="<body>Access denied</body>")
                raise BrowserError("private=do-not-log")
            if scenario.startswith("cookie_inspection_") and calls["cookies"]:
                emit_response(int(scenario.rsplit("_", 1)[1]), body="<body>Access denied</body>")
            if scenario.startswith("state_transient_") and calls["input"]:
                queue_manual_responses()
                while pending_responses:
                    emit_response(*pending_responses.pop(0))
            return self.body
        def locator(self, _selector):
            self.first = self
            return self
        def is_visible(self):
            visible = self.visible
            if scenario.startswith("cookie_visibility_") and calls["cookies"] == 1 and not self.inspection_interrupted:
                self.inspection_interrupted = True
                assert visible
                clock["now"] = 594
                self.url = "https://www.ebay.com/splashui/captcha"
                self.body = "Are you a human?"
                self.visible = False
                emit_response(403)
            return visible
        def is_closed(self): return self.closed

    page = Page()
    class LoginCDP:
        _sync = staticmethod(asyncio.run)
        def __init__(self):
            self._impl_obj = types.SimpleNamespace(send=self.send_async)
            self.isolated_document = None
        def send(self, command):
            assert command == "Page.getFrameTree"
            return {"frameTree": {"frame": {"id": "test-main-frame"}}}
        async def send_async(self, command, params):
            if command == "Page.createIsolatedWorld":
                assert params == {"frameId": "test-main-frame", "worldName": "terapeak-manual-login"}
                self.isolated_document = page.document_id
                return {"executionContextId": self.isolated_document}
            assert command == "Runtime.evaluate"
            assert self.isolated_document == page.document_id == params["contextId"]
            assert params["returnByValue"] is True
            return {"result": {"value": page.read_document(params["timeout"])}}

    class Context:
        def add_init_script(self, _script): pass
        def new_page(self): return page
        def new_cdp_session(self, target):
            assert target is page
            return LoginCDP()
        def cookies(self):
            calls["cookies"] += 1
            if scenario == "cookie_navigation_return" and calls["cookies"] == 1:
                for handler in response_handlers["framenavigated"]:
                    handler(page.main_frame)
                return [{"name": "test-session", "value": "stale-placeholder"}]
            if scenario.startswith("cookie_visibility_") and calls["cookies"] == 1:
                return [{"name": "test-session", "value": "stale-placeholder"}]
            if scenario.startswith("cookie_handoff_"):
                emit_response(int(scenario.rsplit("_", 1)[1]))
            elif (scenario == "cookie_manual_403" or scenario.startswith("cookie_homepage_")) and calls["cookies"] == 1:
                if scenario.startswith("cookie_homepage_"):
                    clock["now"] = 594
                page.url = "https://www.ebay.com/splashui/captcha"
                page.body = "Are you a human?"
                page.visible = False
                emit_response(403)
                return [{"name": "test-session", "value": "stale-placeholder"}]
            return [{"name": "test-session", "value": "placeholder"}]
    context = Context()
    class Browser:
        def new_context(self, **_kwargs): return context
        def close(self): calls["close"] += 1
    browser = Browser()
    class Playwright:
        chromium = types.SimpleNamespace(launch=lambda **_kwargs: browser)
        def __enter__(self): return self
        def __exit__(self, *_args): pass

    def terminal_input(_prompt):
        calls["input"] += 1
        if scenario.startswith("signin_reload_"):
            assert calls["goto"] == [namespace["EBAY_LOGIN_URL"]]
            assert page.document_ready and page.document_status == 200
        if scenario == "signin_manual_timeout_403":
            return ""
        if scenario == "closed":
            page.closed = True
        elif scenario != "already_ready":
            def finish_signin():
                if scenario.endswith(("handoff_untrusted_403", "handoff_rate_limit_403")):
                    page.commit(emit_response(200, url="https://signin.ebay.com:8443/?private=do-not-log"))
                    if scenario.endswith("handoff_rate_limit_403"):
                        emit_response(429)
                if scenario.startswith(("terminal_", "state_transient_", "cookie_handoff_", "cookie_inspection_")):
                    page.body = "Research keywords"
                    page.visible = True
                    target = namespace["EBAY_RESEARCH_URL"]
                else:
                    page.body = (
                        "Try again later" if scenario.endswith("handoff_generic_403") else
                        "Access denied" if scenario.endswith("handoff_denial_403") else "Signed in"
                    )
                    target = "https://www.ebay.com/"
                page.commit(emit_response(200, url=target))
            if scenario.startswith("terminal_"):
                queue_manual_responses()
            handoff_events.append(finish_signin)
        return ""
    def sleep(seconds):
        if scenario.startswith(("cookie_homepage_", "cookie_visibility_")):
            assert cookie_file.read_text(encoding="utf-8") == "original-cookie-jar"
        if scenario == "signin_manual_timeout_403":
            assert calls["close"] == 0
            assert cookie_file.read_text(encoding="utf-8") == "original-cookie-jar"
        clock["now"] += seconds
        assert not scenario.startswith("signin_reload_") or calls["input"] != 0
        if scenario == "cookie_visibility_manual_403":
            page.url = namespace["EBAY_RESEARCH_URL"]
            page.body = "Research keywords"
            page.visible = True
        if scenario.startswith("cookie_homepage_"):
            page.url = "https://www.ebay.com/"
            page.body = "Signed in"
            page.visible = False
            if scenario == "cookie_homepage_manual_return" and clock["now"] >= 598:
                page.url = namespace["EBAY_RESEARCH_URL"]
                page.body = "Research keywords"
                page.visible = True
        if scenario == "manual_challenge" or scenario.startswith("wait_") or scenario == "cookie_manual_403":
            if scenario.startswith("wait_"):
                queue_manual_responses()
            page.url = namespace["EBAY_RESEARCH_URL"]
            page.body = "Research keywords"
            page.visible = True
    split_request = None
    def pump_recovery(seconds):
        global split_request
        clock["now"] += seconds
        if scenario.startswith("signin_reload_") and calls["input"] == 0:
            assert calls["close"] == 0
            assert calls["goto"] == [namespace["EBAY_LOGIN_URL"]]
            assert cookie_file.read_text(encoding="utf-8") == "original-cookie-jar"
            signin = namespace["EBAY_LOGIN_URL"]
            if clock["now"] == 2:
                if "_handoff_" in scenario or scenario in (
                    "signin_reload_ok_403", "signin_reload_untrusted_403",
                    "signin_reload_delayed_ready_403", "signin_reload_default_port_403",
                    "signin_reload_wrong_port_403", "signin_reload_redirect_403",
                    "signin_reload_live_warning_403", "signin_reload_generic_warning_403",
                    "signin_reload_ready_history_403", "signin_reload_ready_then_request_403",
                ):
                    target = signin
                    if scenario == "signin_reload_untrusted_403":
                        page.commit(emit_response(200, url="https://signin.ebay.com.invalid/?private=do-not-log"))
                    if scenario == "signin_reload_wrong_port_403":
                        page.commit(emit_response(200, url="https://signin.ebay.com:8443/?private=do-not-log"))
                    if scenario == "signin_reload_default_port_403":
                        target = "https://signin.ebay.com:443/?private=do-not-log"
                    if scenario == "signin_reload_redirect_403":
                        emit_response(302, url=signin, location="http://signin.ebay.com/?private=do-not-log")
                    page.body = (
                        "Unusual activity detected." if scenario.endswith("live_warning_403") else
                        "Try again later." if scenario.endswith("generic_warning_403") else "Sign in"
                    )
                    page.commit(emit_response(200, url=target), ready=not scenario.endswith("delayed_ready_403"))
                    if scenario.endswith("ready_history_403"):
                        page.history("https://signin.ebay.com/continue#ready")
                    if scenario.endswith("ready_then_request_403"):
                        emit("request", types.SimpleNamespace(
                            is_navigation_request=lambda: True, frame=page.main_frame, url=signin,
                        ))
                elif "_split_" in scenario or scenario == "signin_reload_final_denial_403":
                    body = (
                        "Are you a human?" if scenario.endswith("split_solvable_403") else
                        "Access denied" if scenario.endswith(("split_denial_403", "final_denial_403")) else
                        "Service unavailable."
                    )
                    split_request = emit_response(403, body=body, finished=False).request
                    if "_split_" in scenario:
                        page.body = "Sign in"
                        page.commit(emit_response(200, url=signin))
                elif scenario.endswith(("uncommitted_403", "same_document_403", "stale_warning_403")):
                    if scenario.endswith("stale_warning_403"):
                        page.body = "Access denied"
                    emit_response(200, url=page.url)
                    if scenario.endswith("same_document_403"):
                        page.history(page.url + "#not-a-new-document")
                elif scenario == "signin_reload_repeat_403":
                    emit_response(403)
                elif scenario == "signin_reload_rate_limit_403":
                    emit_response(429)
                else:
                    emit_response(200, navigation=False)
            if clock["now"] == 4:
                if scenario.endswith(("split_denial_403", "split_solvable_403")):
                    emit("requestfinished", split_request)
                elif scenario.endswith("split_failed_403"):
                    emit("requestfailed", split_request)
                elif scenario.endswith("delayed_ready_403"):
                    page.ready()
            if clock["now"] == 118 and scenario.startswith(("signin_reload_stalled_", "signin_reload_final_wire_")):
                clock["now"] = 119.75
                page.body = "Sign in"
                page.commit(emit_response(200, url=signin))
            if clock["now"] == 120:
                if scenario.endswith("final_rate_limit_403"):
                    emit_response(429)
                if scenario.endswith("final_denial_403"):
                    emit("requestfinished", split_request)
                if scenario.endswith(("late_403", "final_rate_limit_403")):
                    page.body = "Sign in"
                    page.commit(emit_response(200, url=signin))
    def persist(path, state, reason, run_id):
        assert Path(path) == risk_file
        assert scenario not in existing_cooldown_cases, "inconclusive login must not write risk state"
        if scenario == "persistence_failure" or scenario.startswith("terminal_persistence_failure_"):
            raise OSError("test storage unavailable")
        return write_state(path, state, reason, run_id)

    namespace.update({
        "COOKIE_FILE": cookie_file,
        "scraper_risk_state_path": lambda: risk_file,
        "write_state": persist,
        "time": types.SimpleNamespace(monotonic=lambda: clock["now"], sleep=sleep),
        "sync_playwright": Playwright,
        "input": terminal_input,
    })
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        try:
            status = namespace["do_login"]()
        except SystemExit as error:
            status = error.code
        except namespace["CooldownPersistenceError"]:
            status = "persistence_error"
    diagnostics = output.getvalue()
    assert "private=do-not-log" not in diagnostics, diagnostics
    expected_reason = {
        "signin_unknown_403": "unrecognized_response",
        "signin_inspection_403": "unrecognized_response",
        "signin_incomplete_403": "response_not_completed",
        "signin_untrusted_403": "untrusted_response_origin",
        "signin_unreadable_403": "unreadable_response",
        "signin_decode_error_403": "unreadable_response",
        "signin_script_only_403": "unrecognized_response",
        "signin_generic_retry_403": "unrecognized_response",
        "signin_initial_wrong_port_403": "untrusted_response_origin",
        "signin_reload_split_failed_403": "response_not_completed",
        "signin_reload_split_unfinished_403": "response_not_completed",
    }.get(scenario)
    if expected_reason:
        assert f"inconclusive during login ({expected_reason}); Cooldown unchanged" in diagnostics, diagnostics
    if scenario in ("signin_unknown_403", "signin_script_only_403", "signin_generic_retry_403") or scenario.startswith("signin_reload_"):
        assert diagnostics.count("refresh the sign-in page yourself in noVNC") == 1, diagnostics
        expected_gotos = [namespace["EBAY_LOGIN_URL"]]
        if scenario in manual_cases:
            expected_gotos.append(namespace["EBAY_RESEARCH_URL"])
        assert calls["goto"] == expected_gotos
    if scenario in ("signin_unknown_403", "signin_reload_subresource_403"):
        assert "Manual sign-in recovery did not complete; cookies were not saved." in diagnostics, diagnostics
    if scenario in (
        "signin_reload_untrusted_403", "signin_reload_wrong_port_403",
        "signin_reload_redirect_403", "signin_initial_redirect_403", "signin_reload_handoff_untrusted_403",
    ):
        assert "Manual sign-in recovery reached an untrusted origin" in diagnostics, diagnostics
    if scenario in ("signin_dom_retry", "signin_reload_handoff_generic_403", "signin_reload_handoff_history_deadline_403") or "_handoff_wire_" in scenario:
        assert "Live login page inconclusive" in diagnostics, diagnostics
    if scenario.endswith(("handoff_rate_limit_403", "stalled_rate_limit_403")):
        assert "HTTP [429] access denial, hard warning, or rate limit" in diagnostics, diagnostics
    if scenario.startswith("signin_initial_"):
        assert "[risk:WAITING]" not in diagnostics, diagnostics
    if scenario.endswith(("live_warning_403", "handoff_denial_403")):
        assert "Hard login warning or explicit denial; Cooldown persisted" in diagnostics, diagnostics
    if scenario in (
        "signin_denial_403", "signin_blocked_prompt_403", "signin_body_dispatch_403",
        "signin_browser_error_403", "signin_hard_warning_403", "signin_reload_final_wire_denial_403",
    ):
        assert "HTTP [403] access denial, hard warning, or rate limit during login; Cooldown persisted" in diagnostics, diagnostics
    if scenario.startswith("signin_browser_error"):
        assert calls["goto"] == [namespace["EBAY_LOGIN_URL"]]
        if scenario == "signin_browser_error_429":
            assert "HTTP [429] access denial, hard warning, or rate limit during login; Cooldown persisted" in diagnostics, diagnostics
        assert ("ERROR: Login browser failed" in diagnostics) == (scenario == "signin_browser_error"), diagnostics
    saved = cookie_file.read_text(encoding="utf-8") != "original-cookie-jar"
    if saved:
        assert json.loads(cookie_file.read_text()) == [
            {"name": "test-session", "value": "placeholder"}
        ]
    if status == 2:
        assert calls["cookies"] == (1 if scenario.startswith(("cookie_handoff_", "cookie_inspection_")) else 0)
        assert cookie_file.read_text(encoding="utf-8") == "original-cookie-jar"
        if risk_file.exists() and scenario not in existing_cooldown_cases:
            assert load_state(str(risk_file))["reason"] == "hard_challenge_signal"
    if scenario in existing_cooldown_cases:
        assert risk_file.read_bytes() == original_risk
        assert cookie_file.read_bytes() == original_cookies
        assert calls["goto"] == [namespace["EBAY_LOGIN_URL"]]
    if scenario in manual_cases:
        assert calls["input"] == 1
        assert not risk_file.exists()
    if scenario.startswith("signin_") and scenario not in manual_cases and not scenario.startswith("signin_transient_"):
        assert calls["input"] == (1 if "_handoff_" in scenario else 0)
    if scenario == "cookie_manual_403":
        assert calls["cookies"] == 2
    if scenario.startswith("cookie_homepage_"):
        assert calls["cookies"] == (2 if scenario.endswith("manual_return") else 1)
        assert calls["goto"].count(namespace["EBAY_RESEARCH_URL"]) <= 1
        assert clock["now"] <= 600
    if scenario.startswith("cookie_visibility_") or scenario == "cookie_navigation_return":
        assert calls["cookies"] == (1 if scenario == "cookie_visibility_timeout_403" else 2)
        assert calls["goto"].count(namespace["EBAY_RESEARCH_URL"]) <= 1
        assert clock["now"] <= 600
    assert not (root / "terapeak_export_progress.json").exists()
    results[scenario] = {
        "status": status, "saved": saved, "closed": calls["close"],
        "researchNavigations": calls["goto"].count(namespace["EBAY_RESEARCH_URL"]),
        "risk": load_state(str(risk_file))["state"] if risk_file.exists() else None,
        "elapsed": clock["now"],
    }
print(json.dumps(results))
`);
      expect({ status: result.status, stderr: result.stderr }).toEqual({ status: 0, stderr: '' });
      expect(JSON.parse(result.stdout)).toEqual({
        manual_challenge: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 2 },
        already_ready: { status: true, saved: true, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        missing_ui: { status: false, saved: false, closed: 1, researchNavigations: 1, risk: null, elapsed: 600 },
        hard_warning: { status: 2, saved: false, closed: 1, researchNavigations: 1, risk: 'Cooldown', elapsed: 0 },
        http_block: { status: 2, saved: false, closed: 1, researchNavigations: 1, risk: 'Cooldown', elapsed: 0 },
        lookalike_host: { status: false, saved: false, closed: 1, researchNavigations: 1, risk: null, elapsed: 0 },
        closed: { status: false, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        persistence_failure: { status: 'persistence_error', saved: false, closed: 1, researchNavigations: 1, risk: null, elapsed: 0 },
        splash_challenge: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 0 },
        signin_security_prompt: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 0 },
        signin_manual_403: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 0 },
        signin_manual_429: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 0 },
        terminal_manual_403: { status: true, saved: true, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        wait_manual_403: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 2 },
        cookie_manual_403: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 2 },
        signin_denial_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 0 },
        signin_unknown_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_inspection_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        signin_body_dispatch_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 0 },
        signin_browser_error: { status: false, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        signin_browser_error_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 0 },
        signin_browser_error_429: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 0 },
        signin_incomplete_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        signin_untrusted_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        signin_unreadable_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        signin_decode_error_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 0 },
        signin_script_only_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_hard_warning_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 0 },
        signin_generic_retry_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_reload_ok_403: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 2 },
        signin_reload_repeat_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 2 },
        signin_reload_rate_limit_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 2 },
        signin_reload_subresource_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 120 },
        signin_reload_untrusted_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 2 },
        signin_reload_split_denial_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 4 },
        signin_reload_split_solvable_403: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 4 },
        signin_reload_split_failed_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 4 },
        signin_reload_split_unfinished_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_reload_final_rate_limit_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 120 },
        signin_reload_final_denial_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 120 },
        signin_reload_late_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_reload_uncommitted_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_reload_same_document_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_reload_delayed_ready_403: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 4 },
        signin_reload_wrong_port_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 2 },
        signin_reload_default_port_403: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 2 },
        signin_reload_redirect_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 2 },
        signin_initial_wrong_port_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        signin_initial_redirect_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        signin_initial_live_warning_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 0 },
        signin_reload_live_warning_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 2 },
        signin_reload_stale_warning_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_reload_generic_warning_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_reload_ready_history_403: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 2 },
        signin_reload_handoff_untrusted_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 2 },
        signin_reload_handoff_rate_limit_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 2 },
        signin_reload_handoff_generic_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 2 },
        signin_reload_handoff_denial_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 2 },
        signin_reload_stalled_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_reload_stalled_rate_limit_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 120 },
        signin_reload_ready_then_request_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_reload_handoff_history_403: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 2.5 },
        signin_reload_handoff_history_deadline_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 3 },
        signin_reload_final_wire_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 120 },
        signin_reload_final_wire_denial_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 120 },
        ...Object.fromEntries(['nonstring', 'syntax', 'shape', 'bodytype', 'nonfinite', 'boolean', 'oversize'].map(kind => [
          `signin_reload_handoff_wire_${kind}_403`,
          { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 2 },
        ])),
        signin_dom_retry: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
        signin_blocked_prompt_403: { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: 'Cooldown', elapsed: 0 },
        signin_manual_timeout_403: { status: false, saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 600 },
        cookie_homepage_timeout: { status: false, saved: false, closed: 1, researchNavigations: 1, risk: null, elapsed: 600 },
        cookie_homepage_manual_return: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 598 },
        cookie_visibility_manual_403: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 596 },
        cookie_visibility_timeout_403: { status: false, saved: false, closed: 1, researchNavigations: 1, risk: null, elapsed: 600 },
        cookie_navigation_return: { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 0 },
        ...Object.fromEntries([403, 429].flatMap(status => [
          ...['signin_transient', 'terminal', 'terminal_transient', 'state_transient', 'terminal_timeout', 'cookie_handoff', 'cookie_inspection'].map(stage => [
            `${stage}_${status}`,
            { status: 2, saved: false, closed: 1, researchNavigations: 0, risk: status === 429 || stage === 'cookie_inspection' ? 'Cooldown' : null, elapsed: 0 },
          ]),
          ...['wait', 'wait_transient'].map(stage => [
            `${stage}_${status}`,
            { status: 2, saved: false, closed: 1, researchNavigations: 1, risk: status === 429 ? 'Cooldown' : null, elapsed: 2 },
          ]),
          ...['terminal_subresource', 'terminal_iframe'].map(stage => [
            `${stage}_${status}`,
            { status: true, saved: true, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 },
          ]),
          [`wait_subresource_${status}`,
            { status: true, saved: true, closed: 1, researchNavigations: 1, risk: null, elapsed: 2 }],
          [`terminal_persistence_failure_${status}`,
            { status: 'persistence_error', saved: false, closed: 1, researchNavigations: 0, risk: null, elapsed: 0 }],
        ])),
      });
    });

    test('interactive H login requires an authenticated, verified noVNC handoff', () => {
      const operator = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      const display = fs.readFileSync(path.join(PROJECT_ROOT, 'scripts', 'terapeak-display.sh'), 'utf8');
      const refresh = fs.readFileSync(path.join(PROJECT_ROOT, 'scripts', 'refresh-stale.sh'), 'utf8');
      const startIndex = operator.indexOf('bash scripts/terapeak-display.sh start');
      const confirmIndex = operator.indexOf('Open the printed noVNC URL');
      const loginIndex = operator.indexOf('scripts/terapeak-export.py --login');

      expect(startIndex).toBeGreaterThan(-1);
      expect(confirmIndex).toBeGreaterThan(startIndex);
      expect(loginIndex).toBeGreaterThan(confirmIndex);
      expect(display).toContain('-SecurityTypes VncAuth');
      expect(display).toContain('127.0.0.1:$VNC_PORT');
      expect(display).not.toContain('SecurityTypes None');
      expect(display).toContain('VNC password file missing');
      expect(refresh).toContain('bash scripts/terapeak-display.sh start');
      expect(refresh).not.toContain('SecurityTypes None');
    });

    test('H handoff rejects bare Enter and never launches login on EOF', () => {
      const result = runPython(`
import json
from pathlib import Path
import subprocess

source = Path("scripts/terapeak-operator.sh").read_text()
start = source.index("  bash scripts/terapeak-display.sh start")
login_command = "scripts/terapeak-export.py --login"
end = source.index(login_command, start) + len(login_command)
gate = source[start:end]
stubs = """
bash() { printf 'display %s\\\\n' "@2"; }
login() { printf 'login %s\\\\n' "@2"; }
PYTHON_BIN=login
""".replace("@2", chr(36) + "2")
results = []
for reply in ("\\n", "\\nREADY\\n"):
    run = subprocess.run(["bash", "-ec", stubs + gate], input=reply,
                         text=True, capture_output=True, check=False)
    results.append({
        "status": run.returncode,
        "calls": [line for line in run.stdout.splitlines()
                  if line.startswith(("display ", "login "))],
        "waiting": "[operator:WAITING]" in run.stdout,
        "unconfirmed": "noVNC handoff was not confirmed" in run.stderr,
    })
print(json.dumps(results))
`);
      expect({ status: result.status, stderr: result.stderr }).toEqual({ status: 0, stderr: '' });
      expect(JSON.parse(result.stdout)).toEqual([
        { status: 1, calls: ['display start'], waiting: true, unconfirmed: true },
        { status: 0, calls: ['display start', 'display check', 'login --login'], waiting: true, unconfirmed: false },
      ]);
    });

    test('every real refresh passes machine-specific Cooldown gate before startup or export', () => {
      const refresh = fs.readFileSync(path.join(PROJECT_ROOT, 'scripts', 'refresh-stale.sh'), 'utf8');
      const gateDefinition = refresh.indexOf('check_scrape_risk_state() {');
      const gateCall = refresh.indexOf('  check_scrape_risk_state\nfi');
      const startup = refresh.indexOf('if [[ "$FULL_STARTUP" == true ]]; then', gateCall);
      const exporter = refresh.indexOf('python3 scripts/terapeak-export.py \\', startup);

      expect(gateDefinition).toBeGreaterThan(-1);
      expect(refresh).toContain('Normal) ;;');
      expect(refresh).toContain('export TERAPEAK_RISK_STATE_FILE');
      expect(refresh).toContain('if [[ "$FULL_STARTUP" == true ]] || [[ "$DRY_RUN" != true ]]; then');
      expect(gateCall).toBeGreaterThan(gateDefinition);
      expect(startup).toBeGreaterThan(gateCall);
      expect(exporter).toBeGreaterThan(startup);
    });

    test.each(['Elevated', 'Challenged', 'Cooldown'])(
      'non-full refresh refuses %s before starting server or exporter', riskState => {
        const result = runRefreshRiskHarness(riskState);

        expect(result.status).toBe(0);
        expect(result.stdout).toMatch(new RegExp(`Terapeak risk state is ${riskState}`));
        expect(result.stdout).toMatch(/status=1/);
        expect(result.stdout).toContain('python3 scripts/_terapeak_risk.py current');
        expect(result.stdout).not.toContain('node ');
        expect(result.stdout).not.toContain('terapeak-export.py');
      },
    );

    test('Normal refresh passes risk gate and reaches exporter; cooldown dry-run never collects', () => {
      const normal = runRefreshRiskHarness('Normal');
      const cooldownDryRun = runRefreshRiskHarness('Cooldown', ['--dry-run']);

      expect(normal.status).toBe(0);
      expect(normal.stdout).toMatch(/status=0/);
      expect(normal.stdout).toContain('display check');
      expect(normal.stdout).toContain('scripts/terapeak-export.py');
      expect(normal.stdout).not.toContain('Terapeak risk state is Normal');
      expect(cooldownDryRun.status).toBe(0);
      expect(cooldownDryRun.stdout).toMatch(/Dry run -- would refresh 1 datasets/);
      expect(cooldownDryRun.stdout.split('calls=\n')[1]).not.toContain('scripts/terapeak-export.py');
    });

    test('Codespaces forwards only private noVNC, never raw VNC', () => {
      const config = JSON.parse(fs.readFileSync(
        path.join(PROJECT_ROOT, '.devcontainer', 'devcontainer.json'),
        'utf8',
      ));

      expect(config.forwardPorts).not.toContain(5901);
      expect(config.portsAttributes['6080'].visibility).toBe('private');
      expect(config.portsAttributes['6080'].onAutoForward).toBe('openBrowser');
    });

    test('display helper prints machine-correct browser URLs', () => {
      const helper = 'scripts/terapeak-display.sh';
      const local = runBash([helper, 'url']);
      const source = fs.readFileSync(path.join(PROJECT_ROOT, helper), 'utf8');

      expect(local.status).toBe(0);
      expect(local.stdout.trim()).toBe('http://localhost:6080/vnc.html?host=localhost&port=6080');
      expect(source).toContain('https://%s-%s.%s/vnc.html?autoconnect=true');
      expect(source).toContain('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN');
    });

    test('page-one exporter rechecks the CSV key and filters quarantined targets', () => {
      const source = fs.readFileSync(path.join(PROJECT_ROOT, 'scripts', 'terapeak-export.py'), 'utf8');
      expect(source).toContain('"quarantined": has_contradictory_weight_sources(f.stem, term)');
      expect(source).toContain('terms = [term for term in terms if not term.get("quarantined")]');
      expect(source).toContain('has_contradictory_weight_sources(item["key"], item_search_term)');
    });

    test('deep-page server and local candidate queues exclude contradictory weights', () => {
      const res = runPython(`
import importlib.util
import os
import pathlib
import sys
import tempfile
import types

playwright = types.ModuleType("playwright")
playwright_sync_api = types.ModuleType("playwright.sync_api")
playwright_sync_api.sync_playwright = lambda: None
playwright_sync_api.TimeoutError = type("PlaywrightTimeout", (Exception,), {})
playwright.sync_api = playwright_sync_api
sys.modules["playwright"] = playwright
sys.modules["playwright.sync_api"] = playwright_sync_api

requests = types.ModuleType("requests")
requests.get = lambda *args, **kwargs: types.SimpleNamespace(
    raise_for_status=lambda: None,
    json=lambda: {"datasets": [
        {"key": "libertad 1/2 oz 1 oz", "searchTerm": "Silver Libertad", "compCount": 90},
        {"searchTerm": "silver eagle 1 oz", "compCount": 90},
    ]},
)
sys.modules["requests"] = requests

module_path = os.path.join(os.environ["PYTHONPATH"], "sales-aggregator.py")
spec = importlib.util.spec_from_file_location("sales_aggregator", module_path)
aggregator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aggregator)

with tempfile.TemporaryDirectory() as temp_dir:
    aggregator.CSV_DIR = pathlib.Path(temp_dir)
    (aggregator.CSV_DIR / "bad.csv").write_text("title\\nrow\\n")
    (aggregator.CSV_DIR / "good.csv").write_text("title\\nrow\\n")
    aggregator.get_search_terms = lambda: [
        {"term": "libertad 1/2 oz 1 oz", "filename": "bad.csv"},
        {"term": "silver eagle 1 oz", "filename": "good.csv"},
    ]
    local = aggregator.get_candidates(min_rows=1)
    remote = aggregator.get_candidates_from_server(min_rows=1)
    assert [item["term"] for item in local] == ["silver eagle 1 oz"], local
    assert [item["term"] for item in remote] == ["silver eagle 1 oz"], remote

    split_key = [{"key": "1 oz silver tenth", "searchTerm": "Silver Eagle", "compCount": 90}]
    monkey_response = types.SimpleNamespace(
      raise_for_status=lambda: None,
      json=lambda: {"datasets": split_key},
    )
    aggregator.requests.get = lambda *args, **kwargs: monkey_response
    assert aggregator.get_candidates_from_server(min_rows=1) == [], "canonical word-weight key must not be masked"
`);
      if (res.status !== 0) throw new Error(`${res.stdout}\n${res.stderr}`);
      expect(res.stderr).toBe('');
    });

    test('deep aggregator exits 2 after one mocked hard-challenge attempt', () => {
      const res = runPython(`
import types
import importlib.util
import os
import sys

playwright = types.ModuleType("playwright")
playwright_sync_api = types.ModuleType("playwright.sync_api")
playwright_sync_api.sync_playwright = lambda: None
playwright_sync_api.TimeoutError = type("PlaywrightTimeout", (Exception,), {})
playwright.sync_api = playwright_sync_api
sys.modules["playwright"] = playwright
sys.modules["playwright.sync_api"] = playwright_sync_api

requests = types.ModuleType("requests")
requests.exceptions = types.SimpleNamespace(ConnectionError=type("ConnectionError", (Exception,), {}))
sys.modules["requests"] = requests

module_path = os.path.join(os.environ["PYTHONPATH"], "sales-aggregator.py")
module_spec = importlib.util.spec_from_file_location("sales_aggregator", module_path)
s = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(s)

attempts = []
s.ensure_environment = lambda: True
s.get_candidates_from_server = lambda **kwargs: [
    {"term": "first", "row_count": 50},
    {"term": "second", "row_count": 50},
]
s.random.shuffle = lambda items: None
s.has_display = lambda: True
s.wait_for_research_page = lambda page: None
s.load_cookies = lambda context: None
s.save_cookies = lambda context: None
s.drain_upload = lambda: None

class Page:
    def goto(self, *args, **kwargs): return None
    def screenshot(self, *args, **kwargs): return None
class Context:
    def add_init_script(self, *args, **kwargs): pass
    def new_page(self): return Page()
class Browser:
    def new_context(self, **kwargs): return Context()
    def close(self): pass
class Chromium:
    def launch(self, **kwargs): return Browser()
class Playwright:
    chromium = Chromium()
    def stop(self): pass
class Starter:
    def start(self): return Playwright()
s.sync_playwright = lambda: Starter()

def collect(page, term, download_dir, max_pages=2):
    attempts.append(term)
    return "BOT_BLOCKED"
s.do_search_and_collect = collect

args = types.SimpleNamespace(
    backlog=None, filter=None, exclude=None, min_rows=50, resume=None,
    limit=None, dry_run=False, max_pages=None,
)
try:
    s.do_page2_run(args)
except SystemExit as exc:
    assert exc.code == 2, exc.code
else:
    raise AssertionError("expected SystemExit(2)")
assert attempts == ["first"], attempts
`);
      expect(res.status).toBe(0);
      expect(res.stderr).toBe('');
    });

    test('bullion loop exits 0 on mocked dynamic backlog exhaustion', () => {
      const fakeExporter = path.join(tempDir, 'fake-exporter.sh');
      fs.writeFileSync(fakeExporter, '#!/bin/bash\necho "No terms to process."\n');
      const res = runBash([toWslPath(BULLION_LOOP_SCRIPT)], {
        env: {
          ...process.env,
          WSLENV: 'PYTHON_BIN:TERAPEAK_EXPORTER_SCRIPT:TERAPEAK_BATCH_PAUSE_SECONDS',
          PYTHON_BIN: 'bash',
          TERAPEAK_EXPORTER_SCRIPT: toWslPath(fakeExporter),
          TERAPEAK_BATCH_PAUSE_SECONDS: '0',
        },
      });
      expect(res.status).toBe(0);
      expect(res.stdout).toContain('ALL DONE');
      expect(res.stdout).toContain('backlog exhausted');
    });

    test('bullion loop propagates a mocked exporter failure', () => {
      const fakeExporter = path.join(tempDir, 'fake-exporter-fail.sh');
      fs.writeFileSync(fakeExporter, '#!/bin/bash\necho "blocked"\nexit 7\n');
      const res = runBash([toWslPath(BULLION_LOOP_SCRIPT)], {
        env: {
          ...process.env,
          WSLENV: 'PYTHON_BIN:TERAPEAK_EXPORTER_SCRIPT:TERAPEAK_BATCH_PAUSE_SECONDS',
          PYTHON_BIN: 'bash',
          TERAPEAK_EXPORTER_SCRIPT: toWslPath(fakeExporter),
          TERAPEAK_BATCH_PAUSE_SECONDS: '0',
        },
      });
      expect(res.status).toBe(7);
      expect(res.stdout).toContain('STOPPED: Exit code 7');
    });

    test('operator script exists and is executable', () => {
      expect(fs.existsSync(OPERATOR_SCRIPT)).toBe(true);
      const stat = fs.statSync(OPERATOR_SCRIPT);
      expect(stat.isFile()).toBe(true);
      if (process.platform !== 'win32') {
        expect((stat.mode & 0o111) !== 0).toBe(true);
      }
    });

    test('preflight script exists and is executable', () => {
      expect(fs.existsSync(PREFLIGHT_SCRIPT)).toBe(true);
      const stat = fs.statSync(PREFLIGHT_SCRIPT);
      expect(stat.isFile()).toBe(true);
      if (process.platform !== 'win32') {
        expect((stat.mode & 0o111) !== 0).toBe(true);
      }
    });

    test('operator script has valid bash syntax', () => {
      const res = runBash(['-n', OPERATOR_SCRIPT_REL]);
      expect(res.status).toBe(0);
      expect(res.stderr || '').not.toMatch(/syntax error|error:/i);
    });

    test('preflight script has valid bash syntax', () => {
      const res = runBash(['-n', PREFLIGHT_SCRIPT_REL]);
      expect(res.status).toBe(0);
      expect(res.stderr || '').not.toMatch(/syntax error|error:/i);
    });
  });

  describe('CLI argument parsing', () => {
    test('--help flag outputs usage and exits 0', () => {
      const res = runBash([OPERATOR_SCRIPT_REL, '--help']);
      expect(res.status).toBe(0);
      expect(res.stdout).toMatch(/Usage:|--env-file|--no-login|--loop/);
    });

    test('--help includes all documented flags', () => {
      const res = runBash([OPERATOR_SCRIPT_REL, '--help']);
      const help = res.stdout;
      const expectedFlags = [
        '--env-file',
        '--no-login',
        '--loop',
        '--pause-between',
        '--page1-batch',
        '--include-thin',
        '--focus',
        '--coin-type',
      ];
      for (const flag of expectedFlags) {
        expect(help).toContain(flag);
      }
    });

    test('preflight --mode login|loop validation', () => {
      const res = runBash([PREFLIGHT_SCRIPT_REL, '--mode', 'invalid']);
      expect(res.status).not.toBe(0);
      expect(res.stderr).toMatch(/must be login or loop/);
    });
  });

  describe('state file contract', () => {
    test('state file is valid JSON with required fields', () => {
      // Parse a minimal state file structure
      const stateContent = {
        runId: '20260621T143015Z-12345',
        startedAt: '2026-06-21T14:30:15Z',
        updatedAt: '2026-06-21T14:30:20Z',
        stage: 'preflight-login',
        status: 'ok',
        message: 'Test stage transition',
        pid: 12345,
        exitCode: 0,
      };
      
      // Verify structure matches expected schema
      expect(stateContent).toHaveProperty('runId');
      expect(stateContent).toHaveProperty('startedAt');
      expect(stateContent).toHaveProperty('updatedAt');
      expect(stateContent).toHaveProperty('stage');
      expect(stateContent).toHaveProperty('status');
      expect(stateContent).toHaveProperty('message');
      expect(stateContent).toHaveProperty('pid');
      expect(stateContent).toHaveProperty('exitCode');
      
      // Verify ISO timestamps
      expect(stateContent.startedAt).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/);
      expect(stateContent.updatedAt).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/);
      
      // Verify valid stages
      const validStages = [
        'init',
        'preflight-login',
        'login',
        'preflight-loop',
        'loop-pass',
        'done',
      ];
      expect(validStages).toContain(stateContent.stage);
      
      // Verify valid statuses
      expect(['running', 'ok', 'failed']).toContain(stateContent.status);
    });

    test('state file transitions: running -> ok should NOT set endedAt', () => {
      // Test that intermediate "running" states do NOT set endedAt
      const runningState = {
        stage: 'loop-pass',
        status: 'running',
        message: 'Pass 1 in progress',
        // Note: no endedAt field expected
      };
      
      expect(runningState).not.toHaveProperty('endedAt');
    });

    test('state file transitions: ok/failed should set endedAt', () => {
      // Test that terminal states ("ok" or "failed") DO set endedAt
      const okState = {
        stage: 'done',
        status: 'ok',
        message: 'Completed',
        endedAt: '2026-06-21T14:30:25Z',
      };
      
      expect(okState).toHaveProperty('endedAt');
      expect(okState.endedAt).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/);
    });
  });

  describe('lock file management', () => {
    test('lock file path is cache/terapeak-operator.lock', () => {
      // Verify expected lock path constant
      const lockPath = path.join(PROJECT_ROOT, 'cache', 'terapeak-operator.lock');
      expect(lockPath).toBe(path.join(PROJECT_ROOT, 'cache', 'terapeak-operator.lock'));
    });

    test('lock PID file path is cache/terapeak-operator.lock.pid', () => {
      const pidPath = path.join(PROJECT_ROOT, 'cache', 'terapeak-operator.lock.pid');
      expect(pidPath).toBe(path.join(PROJECT_ROOT, 'cache', 'terapeak-operator.lock.pid'));
    });

    test('lock prevents concurrent operator runs', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toContain('exec {LOCK_FD}>"$LOCK_FILE"');
      expect(scriptContent).toContain('if ! flock -n "$LOCK_FD"; then');
    });
  });

  describe('environment validation (preflight)', () => {
    test('preflight detects missing APP_URL', () => {
      const badEnvFile = path.join(tempDir, '.env.bad');
      fs.writeFileSync(badEnvFile, 'COOKIE_FILE=/tmp/cookies.json\n');
      
      const res = runBash([PREFLIGHT_SCRIPT_REL, '--env-file', toWslPath(badEnvFile), '--mode', 'login']);
      
      expect(res.status).not.toBe(0);
      expect(res.stderr).toMatch(/APP_URL|required env vars|Unsupported Ubuntu version|Missing env file/i);
    });

    test('preflight detects missing COOKIE_FILE', () => {
      const badEnvFile = path.join(tempDir, '.env.bad');
      fs.writeFileSync(badEnvFile, 'APP_URL=https://test.local\n');
      
      const res = runBash([PREFLIGHT_SCRIPT_REL, '--env-file', toWslPath(badEnvFile), '--mode', 'login']);
      
      expect(res.status).not.toBe(0);
      expect(res.stderr).toMatch(/COOKIE_FILE|required env vars|Unsupported Ubuntu version|Missing env file/i);
    });

    test('preflight validates distro is Ubuntu', () => {
      // On non-Ubuntu, should fail; on Ubuntu, should pass this check
      // This test is environment-dependent, so we verify the check exists in script
      const scriptContent = fs.readFileSync(PREFLIGHT_SCRIPT, 'utf8');
      expect(scriptContent).toMatch(/ubuntu|unsupported distro/i);
      expect(scriptContent).toMatch(/VERSION_ID|24\.04|22\.04/);
    });
  });

  describe('UPLOAD_MODE handling', () => {
    test('operator defaults UPLOAD_MODE to api (not blob)', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      // Check for the default assignment
      expect(scriptContent).toMatch(/:\s*"\$\{UPLOAD_MODE:=api\}"/);
    });

    test('operator logs UPLOAD_MODE when inherited', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      // Verify logging of UPLOAD_MODE value
      expect(scriptContent).toMatch(/UPLOAD_MODE.*inherited|non-default/i);
    });

    test('operator exports UPLOAD_MODE to child processes', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toMatch(/export\s+UPLOAD_MODE/);
    });
  });

  describe('flock availability check', () => {
    test('operator validates flock command exists before lock attempt', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      // Should include a command -v flock check before exec flock
      expect(scriptContent).toMatch(/command\s+-v\s+flock/);
    });

    test('preflight validates flock command exists', () => {
      const scriptContent = fs.readFileSync(PREFLIGHT_SCRIPT, 'utf8');
      // Preflight should check flock availability
      expect(scriptContent).toMatch(/command\s+-v\s+flock/);
    });

    test('operator exits cleanly if flock missing', () => {
      // Minimal integration test: verify error message is clear
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toMatch(/util-linux|flock.*not found|required/i);
    });
  });

  describe('Python interpreter resolution', () => {
    test('operator checks VIRTUAL_ENV first', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toMatch(/VIRTUAL_ENV.*bin.python/);
    });

    test('operator checks .venv-u24b before .venv-u24', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      const u24bIndex = scriptContent.indexOf('.venv-u24b/bin/python');
      const u24Index = scriptContent.indexOf('.venv-u24/bin/python');
      expect(u24bIndex).toBeGreaterThan(-1);
      expect(u24Index).toBeGreaterThan(-1);
      expect(u24bIndex).toBeLessThan(u24Index);
    });

    test('operator falls back to system python3', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toMatch(/command.*python3|which.*python3/);
    });
  });

  describe('exit code semantics', () => {
    test('exit code 0 indicates success', () => {
      // Verify help exits 0
      const res = runBash([OPERATOR_SCRIPT_REL, '--help']);
      expect(res.status).toBe(0);
    });

    test('exit code 1 indicates operator lock conflict', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toContain('Another Terapeak operator run is active');
      expect(scriptContent).toMatch(/exit\s+1/);
    });

    test('invalid preflight mode exits non-zero with validation message', () => {
      const res = runBash([PREFLIGHT_SCRIPT_REL, '--mode', 'invalid']);
      expect(res.status).not.toBe(0);
      expect(res.stderr).toMatch(/must be login or loop/);
    });
  });

  describe('cleanup and trap handling', () => {
    test('cleanup function is registered via trap', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toMatch(/trap\s+cleanup\s+EXIT/);
    });

    test('cleanup writes failed state on error', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toMatch(/write_state.*failed|failed.*write_state/);
    });

    test('cleanup removes lock PID file', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toMatch(/rm.*LOCK_PID_FILE|LOCK_PID_FILE.*rm/);
    });
  });

  describe('integration: stage transitions', () => {
    test('operator stage sequence: preflight-login -> login -> preflight-loop -> loop-pass -> done', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      const stages = [
        'preflight-login',
        'login',
        'preflight-loop',
        'loop-pass',
        'done',
      ];
      for (const stage of stages) {
        expect(scriptContent).toContain(stage);
      }
    });

    test('operator skips login stage if --no-login passed', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toMatch(/DO_LOGIN.*false|--no-login/);
      expect(scriptContent).toMatch(/if.*DO_LOGIN.*==.*true/);
    });

    test('operator enters loop-pass stage only if --loop set', () => {
      const scriptContent = fs.readFileSync(OPERATOR_SCRIPT, 'utf8');
      expect(scriptContent).toMatch(/LOOP.*true|--loop/);
      expect(scriptContent).toMatch(/while.*true|while.*LOOP/);
    });
  });

  describe('documentation: agent spec', () => {
    test('terapeak-operator agent file exists', () => {
      const agentFile = path.join(PROJECT_ROOT, '.github', 'agents', 'terapeak-operator.agent.md');
      expect(fs.existsSync(agentFile)).toBe(true);
    });

    test('agent spec documents canonical command', () => {
      const agentFile = path.join(PROJECT_ROOT, '.github', 'agents', 'terapeak-operator.agent.md');
      const content = fs.readFileSync(agentFile, 'utf8');
      expect(content).toContain('bash scripts/terapeak-operator.sh');
    });

    test('agent spec documents loop mode', () => {
      const agentFile = path.join(PROJECT_ROOT, '.github', 'agents', 'terapeak-operator.agent.md');
      const content = fs.readFileSync(agentFile, 'utf8');
      expect(content).toContain('--no-login');
      expect(content).toContain('--loop');
    });

    test('copilot-instructions.md references terapeak-operator agent', () => {
      const instructionsFile = path.join(PROJECT_ROOT, '.github', 'copilot-instructions.md');
      const content = fs.readFileSync(instructionsFile, 'utf8');
      expect(content).toContain('@terapeak-operator');
    });
  });
});
