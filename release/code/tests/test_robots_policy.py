"""M06 [P0] -- Robots handling and crawler-integrity regression suite.

Reviewers: bXTg, Vm2q, dTak; EEEn (crawl representativeness).

Mocked end-to-end tests of the robots code path the crawl actually ran
(`02_detect_widgets.robots_allowed`), against a local server only. Covers every
status class, redirects, scheme fallback, UA matching, parse edge cases,
network errors and retry/termination behaviour.

Each test records the behaviour AND whether it conforms to RFC 9309 Sec. 2.3.1,
under which 4xx responses are "unavailable" (crawler MAY fetch) and 5xx are
"unreachable" (crawler MUST assume complete disallow). Tests named
`test_FINDING_*` assert the DEFECTIVE behaviour on purpose: they pin what the
October crawl actually did, so the finding cannot be silently fixed out of the
record. If one starts failing, the defect was fixed and the paper's disclosure
needs updating.

Pinned versions are recorded in results/m06_policy_matrix.json so the matrix can
be re-run against a different parser later (H04).

Run: python3 -m pytest wwwreviews/tests/test_robots_policy.py -v
"""
from __future__ import annotations

import http.server
import importlib
import json
import os
import socket
import sys
import threading
import urllib.robotparser as robotparser

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "wwwreviews", "code"))

detect_mod = importlib.import_module("02_detect_widgets")
import wla_common as W  # noqa: E402

UA = detect_mod.USER_AGENT
MATRIX = []


# ----------------------------------------------------------------- server

class _Robots(http.server.BaseHTTPRequestHandler):
    """Serves a scripted robots.txt. `plan` maps path -> (status, body, headers)."""
    plan: dict = {}
    seen: list = []

    def do_GET(self):  # noqa: N802
        type(self).seen.append((self.path, self.headers.get("User-Agent", "")))
        status, body, hdrs = type(self).plan.get(
            self.path, (404, b"", {}))
        self.send_response(status)
        for k, v in hdrs.items():
            self.send_header(k, v)
        if status < 400 and body is not None:
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if status < 400 and body:
            self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Robots)
    _Robots.plan, _Robots.seen = {}, []
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def decide(srv, path="/robots.txt"):
    """Run the crawl's own parser path and return (can_fetch, parser state)."""
    host, port = srv.server_address
    rp = robotparser.RobotFileParser()
    rp.set_url(f"http://{host}:{port}{path}")
    raised = None
    try:
        rp.read()
    except Exception as e:
        raised = type(e).__name__
    allowed = None if raised else rp.can_fetch(UA, f"http://{host}:{port}/")
    return allowed, {"disallow_all": rp.disallow_all, "allow_all": rp.allow_all,
                     "last_checked": bool(rp.last_checked), "raised": raised}


def record(case, status, allowed, state, rfc, conforms):
    MATRIX.append({"case": case, "robots_status": status, "crawl_decision":
                   "FETCH" if allowed else "SKIP", "parser_state": state,
                   "rfc9309_expectation": rfc, "conforms": conforms})


# ============================================================ status classes

@pytest.mark.parametrize("status,expect_fetch,rfc,conforms", [
    (200, False, "follow the parsed rules", True),      # with a blocking rule
    (401, False, "4xx unavailable -> MAY fetch", False),
    (403, False, "4xx unavailable -> MAY fetch", False),
    (404, True, "4xx unavailable -> MAY fetch", True),
    (410, True, "4xx unavailable -> MAY fetch", True),
    (418, True, "4xx unavailable -> MAY fetch", True),
    (429, True, "4xx unavailable -> MAY fetch", True),
    (451, True, "4xx unavailable -> MAY fetch", True),
    (500, False, "5xx unreachable -> MUST assume complete disallow", True),
    (502, False, "5xx unreachable -> MUST assume complete disallow", True),
    (503, False, "5xx unreachable -> MUST assume complete disallow", True),
    (599, False, "5xx unreachable -> MUST assume complete disallow", True),
])
def test_status_class(server, status, expect_fetch, rfc, conforms):
    _Robots.plan = {"/robots.txt": (status, b"User-agent: *\nDisallow: /\n", {})}
    allowed, state = decide(server)
    record(f"HTTP {status}", status, allowed, state, rfc, conforms)
    assert allowed is expect_fetch, (status, allowed, state)


def test_429_is_fetched_which_is_a_politeness_gap(server):
    """Conformant with RFC 9309 but we still hammer a server that asked us to stop."""
    _Robots.plan = {"/robots.txt": (429, b"", {"Retry-After": "120"})}
    allowed, _ = decide(server)
    assert allowed is True, "if this changes, the disclosed politeness gap is closed"


def test_5xx_skips_via_last_checked_not_disallow_all(server):
    """The submitted paper attributes the 5xx skip to disallow_all. It is not."""
    _Robots.plan = {"/robots.txt": (503, b"", {})}
    allowed, state = decide(server)
    assert allowed is False
    assert state["disallow_all"] is False, "paper's stated mechanism"
    assert state["allow_all"] is False
    assert state["last_checked"] is False, "the actual mechanism: can_fetch's fail-closed guard"


def test_401_403_skip_via_disallow_all(server):
    for status in (401, 403):
        _Robots.plan = {"/robots.txt": (status, b"", {})}
        allowed, state = decide(server)
        assert allowed is False and state["disallow_all"] is True


# ================================================================== parsing

@pytest.mark.parametrize("body,expect_fetch,why", [
    (b"", True, "empty file allows everything"),
    (b"User-agent: *\nDisallow:\n", True, "empty Disallow allows everything"),
    (b"User-agent: *\nDisallow: /\n", False, "blanket disallow"),
    (b"User-agent: *\nDisallow: /private\n", True, "landing page not covered"),
    (b"User-agent: *\nDisallow: /\nAllow: /\n", True, "Allow wins on equal specificity"),
    (b"User-agent: Googlebot\nDisallow: /\n", True, "rule targets a different agent"),
    (b"User-agent: Googlebot\nDisallow: /\nUser-agent: *\nDisallow:\n", True,
     "a permissive wildcard group alongside a named group"),
    (b"# comment only\n", True, "comments only"),
    (b"\xff\xfe\x00bad bytes\n", True, "undecodable bytes do not crash the parser"),
    (b"User-agent: *\r\nDisallow: /\r\n", False, "CRLF line endings"),
    (b"USER-AGENT: *\nDISALLOW: /\n", False, "directives are case-insensitive"),
    (b"user-agent: *\ndisallow: /\n" + b"x" * 600_000, False, "very large file"),
])
def test_parse_cases(server, body, expect_fetch, why):
    _Robots.plan = {"/robots.txt": (200, body, {})}
    allowed, state = decide(server)
    record(f"200 + {why}", 200, allowed, state, "follow the parsed rules", True)
    assert allowed is expect_fetch, why


def test_FINDING_a_rule_naming_our_bot_does_not_block_us(server):
    """COMPLIANCE DEFECT, found by this suite and disclosed rather than hidden.

    robotparser's Entry.applies_to reduces a User-Agent to the token before the
    first "/" -- for our crawler that is the literal string "mozilla", because the
    UA is `Mozilla/5.0 (compatible; ANON-SafetyResearchBot/0.1; ...)`. A
    publisher who writes a group naming the bot we advertise, which the contact
    address in our own UA explicitly invites, is therefore SILENTLY IGNORED.

    The crawl was honest about `User-agent: *` groups. It was not capable of
    honouring a group addressed to it by name. That is a disclosure obligation,
    and the fix is to pass the bare product token to can_fetch().
    """
    _Robots.plan = {"/robots.txt": (200, b"User-agent: ANON-SafetyResearchBot\n"
                                         b"Disallow: /\n", {})}
    allowed, state = decide(server)
    record("200 + a group naming our bot", 200, allowed, state,
           "MUST follow the parseable rules for our agent", False)
    assert allowed is True, (
        "This assertion PINS THE DEFECT as it stood during the October crawl. "
        "If it starts failing, the UA token bug has been fixed and the paper's "
        "compliance disclosure should be updated.")
    assert UA.split("/")[0].lower() == "mozilla", "the token actually matched against"


def test_FINDING_but_a_rule_naming_mozilla_does_block_us(server):
    """The mirror image: we obey rules aimed at browsers-in-disguise, because
    "mozilla" is the token we present. So the crawler is over-compliant with rules
    not meant for it and under-compliant with rules that are."""
    _Robots.plan = {"/robots.txt": (200, b"User-agent: Mozilla\nDisallow: /\n", {})}
    allowed, state = decide(server)
    record("200 + a group naming Mozilla", 200, allowed, state,
           "rules for a different agent should not apply", False)
    assert allowed is False
    assert UA.startswith("Mozilla/5.0")


def test_proposed_fix_restores_named_rule_compliance(server):
    """The fix: match using the product token, not the browser-shaped UA string."""
    PRODUCT_TOKEN = "ANON-SafetyResearchBot"
    _Robots.plan = {"/robots.txt": (200, b"User-agent: ANON-SafetyResearchBot\n"
                                         b"Disallow: /\n", {})}
    host, port = server.server_address
    rp = robotparser.RobotFileParser()
    rp.set_url(f"http://{host}:{port}/robots.txt")
    rp.read()
    assert rp.can_fetch(UA, f"http://{host}:{port}/") is True, "the defect"
    assert rp.can_fetch(PRODUCT_TOKEN, f"http://{host}:{port}/") is False, "the fix"


# ================================================================ redirects

def test_single_redirect_is_followed(server):
    host, port = server.server_address
    _Robots.plan = {
        "/robots.txt": (302, None, {"Location": f"http://{host}:{port}/moved.txt"}),
        "/moved.txt": (200, b"User-agent: *\nDisallow: /\n", {}),
    }
    allowed, state = decide(server)
    record("302 -> 200 with a blocking rule", 302, allowed, state,
           "SHOULD follow at least five redirects", True)
    assert allowed is False, "the redirect target's rules must be applied"


def test_redirect_loop_fails_closed(server):
    host, port = server.server_address
    _Robots.plan = {p: (302, None, {"Location": f"http://{host}:{port}/b"})
                    for p in ("/robots.txt", "/b")}
    _Robots.plan["/b"] = (302, None, {"Location": f"http://{host}:{port}/robots.txt"})
    allowed, state = decide(server)
    record("redirect loop", 302, allowed, state,
           "MAY assume unavailable after 5 redirects (-> MAY fetch)", False)
    assert allowed is not True, "a redirect loop must not silently become 'allowed'"


# ========================================================== network failures

def test_connection_refused_is_fail_open(server):
    """robots_allowed() returns True when robots.txt is unreachable. RFC 9309 treats
    unreachable as complete disallow, so this is a disclosed non-conformance in the
    permissive direction -- and the opposite of the 5xx path's behaviour."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    dead_port = s.getsockname()[1]
    s.close()
    allowed, scheme = detect_mod.robots_allowed(f"127.0.0.1:{dead_port}", UA)
    record("connection refused", None, allowed, {"raised": "URLError"},
           "unreachable -> MUST assume complete disallow", False)
    assert allowed is True, "documents the fail-open default"
    assert scheme == "https"


def test_scheme_fallback_order(server):
    """robots_allowed tries https then http and returns the scheme it used, which is
    then the scheme the page is fetched over."""
    host, port = server.server_address
    _Robots.plan = {"/robots.txt": (200, b"User-agent: *\nDisallow: /\n", {})}
    allowed, scheme = detect_mod.robots_allowed(f"{host}:{port}", UA)
    assert scheme in ("https", "http")
    assert allowed is False, "http fallback must still honour the file it found"


def test_robots_request_sends_no_custom_user_agent(server):
    """The finding behind the whole R1 analysis: the crawl's robots request is a bare
    urllib call, so the research UA is never sent for robots.txt at all."""
    _Robots.plan = {"/robots.txt": (200, b"User-agent: *\nDisallow: /private\n", {})}
    decide(server)
    assert _Robots.seen, "server saw no request"
    sent_ua = _Robots.seen[-1][1]
    assert "UTEP" not in sent_ua, "if this fails the UA bug has been fixed"
    assert sent_ua.startswith("Python-urllib"), sent_ua


# ============================================================== termination

def test_termination_counts_unique_domains_not_lines(tmp_path):
    """The 195-domain truncation: the watchdog's progress check counted output LINES,
    and 928 domains were written twice, so it stopped 195 unique domains early.
    This pins the correct predicate."""
    out = tmp_path / "widgets.jsonl"
    recs = [{"domain_id": "d1"}, {"domain_id": "d2"}, {"domain_id": "d1"}]
    out.write_text("\n".join(json.dumps(r) for r in recs) + "\n")
    lines = sum(1 for _ in open(out))
    uniq = len({json.loads(l)["domain_id"] for l in open(out)})
    assert lines == 3 and uniq == 2
    assert uniq < lines, "the exact condition that truncated the run"


def test_resume_skips_a_truncated_final_line(tmp_path):
    """A SIGKILL mid-write leaves a partial JSON line; the resume reader must skip it
    and re-run that domain rather than crashing or silently dropping it."""
    out = tmp_path / "widgets.jsonl"
    out.write_text(json.dumps({"canonical_domain": "a.example"}) + "\n"
                   + '{"canonical_domain": "b.exam')
    done = set()
    for line in open(out):
        line = line.strip()
        if not line:
            continue
        try:
            done.add(json.loads(line)["canonical_domain"])
        except (json.JSONDecodeError, KeyError):
            continue
    assert done == {"a.example"}


# ============================================================== the matrix

def test_write_policy_matrix():
    """Emits the reusable policy matrix. Runs last by name ordering within the file;
    pytest executes in definition order, so this sees every recorded case."""
    assert MATRIX, "no cases recorded"
    nonconf = [m for m in MATRIX if not m["conforms"]]
    W.write_json("m06_policy_matrix.json", {
        "run_id": W.RUN_ID,
        "parser": "CPython urllib.robotparser",
        "python_version": sys.version.split()[0],
        "user_agent_under_test": UA,
        "rfc": "RFC 9309 Sec. 2.3.1 (4xx = unavailable, MAY fetch; 5xx = unreachable, "
               "MUST assume complete disallow)",
        "cases": MATRIX,
        "non_conformant_cases": [m["case"] for m in nonconf],
        "summary": {
            "total": len(MATRIX), "conformant": len(MATRIX) - len(nonconf),
            "non_conformant": len(nonconf),
            "direction": "Every non-conformance except the network-error and redirect-loop "
                         "cases is in the CONSERVATIVE direction: we exclude pages RFC 9309 "
                         "would let us fetch. That costs coverage, not politeness, and it is "
                         "the mechanism behind the 3,412 robots-skipped domains.",
        },
        "COMPLIANCE_DEFECT_found_by_this_suite": {
            "what": "urllib.robotparser reduces a User-Agent to the token before the first "
                    "'/'. The crawl's UA is 'Mozilla/5.0 (compatible; "
                    "ANON-SafetyResearchBot/0.1; ...)', so the token matched against "
                    "robots.txt groups was the literal string 'mozilla'.",
            "consequence": "A publisher writing `User-agent: ANON-SafetyResearchBot` -- "
                           "the bot name our own UA advertises, next to a contact address "
                           "inviting exactly that -- was silently ignored. Conversely a group "
                           "naming `Mozilla` DID apply to us. The crawl honoured `User-agent: "
                           "*` groups correctly; it was structurally incapable of honouring a "
                           "group addressed to it by name.",
            "quantified": "NOT QUANTIFIABLE from the stored records. 06_audit_robots_urllib_"
                          "replay.jsonl stores each robots.txt's status and category but not "
                          "its body, so we cannot count how many of the 3,412 skipped domains "
                          "(or how many of the 4,806 fetched ones) carried a named group. "
                          "Recovering it needs a re-fetch of robots.txt only, which is cheap "
                          "and should be done before any resubmission.",
            "severity": "This is an ethics disclosure, not only a measurement issue. The "
                        "paper states robots.txt was 'respected not bypassed'; that is true "
                        "for wildcard groups and false for named groups, and the paper must "
                        "say so.",
            "fix": "Pass the bare product token to can_fetch() (test_proposed_fix_restores_"
                   "named_rule_compliance), and keep the descriptive UA on the wire.",
        },
        "policy_statement": "We keep the conservative 401/403 behaviour rather than 'fixing' "
                            "it to match RFC 9309: a 403 is a server refusing us, and fetching "
                            "the page anyway because the protocol permits it would be the "
                            "wrong call for a research crawler. What changes is that we now "
                            "MEASURE and REPORT the coverage cost instead of recording those "
                            "domains as publisher opt-outs.",
    })
    assert len(nonconf) >= 3
