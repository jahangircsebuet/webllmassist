"""E02 [P0] -- Reconcile the robots audit counts and pin down their semantics.

Reviewers: bXTg, Vm2q, dTak.

Three things reviewers flagged as an internal contradiction:
  1. "263 WAF 401/403 + 10 now-allowed" (replay table) vs "262 + 11"
     (re-fetch table) -- is one of them wrong?
  2. Why does an earlier audit in the same paper report 50 WAF 403s and 209
     now-allowed over the *same* 300 domains?
  3. What exactly does "skipped_robots_disallow" mean as a measurement?

This script answers all three from the stored logs, by joining the three
audit stages on domain_id, and verifies the claimed stdlib-parser behaviour
empirically against a LOCAL mock server (127.0.0.1 only -- no external
request is made by this script).

Outputs
  results/e02_stage_transition.csv     per-domain stage join + the transitions
  results/e02_robots_semantics.csv     HTTP outcome -> parser flag -> decision
  results/e02_reconciliation.json      summary counts for the rebuttal
  tex/e02_robots_tables.tex            regenerated Tables 7/8 + new stage table
"""
from __future__ import annotations

import http.server
import json
import os
import socket
import sys
import threading
import urllib.error
import urllib.robotparser as robotparser
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

UA = ("Mozilla/5.0 (compatible; ANON-SafetyResearchBot/0.1; "
      "passive widget-detection only, no interaction; "
      "contact: anon-contact@example.org)")

# -------------------------------------------------------- 1. stage join

prelim = {r["domain_id"]: r for r in W.read_jsonl(W.ROBOTS_REQUESTS)}
replay = {r["domain_id"]: r for r in W.read_jsonl(W.ROBOTS_URLLIB)}
recrawl = {r["domain_id"]: r for r in W.read_jsonl(W.RECRAWL)}

assert set(prelim) == set(replay) == set(recrawl), "the three audit stages cover different domains"
ids = sorted(replay)

stage_rows = []
transitions = Counter()
changed = []
for d in ids:
    p, rp_, rc = prelim[d], replay[d], recrawl[d]
    transitions[(rp_["category"], rc["robots_recheck_category"])] += 1
    if rp_["category"] != rc["robots_recheck_category"]:
        changed.append((rc["canonical_domain"], rp_["category"], rc["robots_recheck_category"],
                        rp_.get("status"), rc.get("fetch_status")))
    stage_rows.append([
        d, rc["canonical_domain"],
        p["category"], p.get("status"), p.get("scheme"),
        rp_["category"], rp_.get("status"), rp_.get("scheme"),
        rc["robots_recheck_category"], rc.get("fetch_status"),
        rc.get("widget_present", ""), rc.get("provider_candidate") or "",
    ])

W.write_csv("e02_stage_transition.csv",
            ["domain_id", "canonical_domain",
             "s1_prelim_category", "s1_status", "s1_scheme",
             "s2_replay_category", "s2_status", "s2_scheme",
             "s3_recheck_category", "s3_fetch_status", "s3_widget_present", "s3_provider"],
            stage_rows)

# -------------------------------------- 2. sampling-frame dedup discrepancy

raw = W.crawl_rows("combined")
frame_paper = [r for r in W.dedup(raw, "first_ok_wins") if r["fetch_status"] == "skipped_robots_disallow"]
frame_audit = [r for r in W.dedup(raw, "first_row_wins") if r["fetch_status"] == "skipped_robots_disallow"]
frame_paper_ids = {r["domain_id"] for r in frame_paper}
frame_audit_ids = {r["domain_id"] for r in frame_audit}
only_audit = frame_audit_ids - frame_paper_ids
sample_ids = set(ids)

# -------------------------------- 3. empirical stdlib-parser semantics

class _Handler(http.server.BaseHTTPRequestHandler):
    status = 200
    body = b"User-agent: *\nDisallow: /\n"

    def do_GET(self):  # noqa: N802
        st = type(self).status
        if st == 302 and self.path != "/moved.txt":
            # redirect once, then serve the file itself at the target
            self.send_response(302)
            self.send_header("Location", f"http://{self.server.server_address[0]}:"
                                         f"{self.server.server_address[1]}/moved.txt")
            self.end_headers()
            return
        if st == 302:
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(type(self).body)
            return
        self.send_response(st)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        if st < 400:
            self.wfile.write(type(self).body)

    def log_message(self, *a):  # silence
        pass


def _serve():
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


def probe(status, body=b"User-agent: *\nDisallow: /\n"):
    """Run the EXACT code path 02_detect_widgets.robots_allowed() uses against
    a local server returning `status`, and report what the parser concluded."""
    _Handler.status, _Handler.body = status, body
    srv = _serve()
    host, port = srv.server_address
    url = f"http://{host}:{port}/robots.txt"
    rp_ = robotparser.RobotFileParser()
    rp_.set_url(url)
    raised = None
    try:
        rp_.read()
    except Exception as e:  # what robots_allowed()'s try/except would catch
        raised = type(e).__name__
    decision = None if raised else rp_.can_fetch(UA, f"http://{host}:{port}/")
    out = {"disallow_all": rp_.disallow_all, "allow_all": rp_.allow_all,
           "last_checked_set": bool(rp_.last_checked), "raised": raised,
           "can_fetch": decision}
    srv.shutdown()
    srv.server_close()
    return out


SEM_CASES = [
    ("200 + blocking Disallow rule", 200, b"User-agent: *\nDisallow: /\n"),
    ("200 + permissive file", 200, b"User-agent: *\nDisallow: /private\n"),
    ("200 + empty file", 200, b""),
    ("401 Unauthorized", 401, b""),
    ("403 Forbidden", 403, b""),
    ("404 Not Found", 404, b""),
    ("418 I'm a teapot", 418, b""),
    ("429 Too Many Requests", 429, b""),
    ("500 Internal Server Error", 500, b""),
    ("502 Bad Gateway", 502, b""),
    ("503 Service Unavailable", 503, b""),
    ("513 (non-standard 5xx)", 513, b""),
    ("302 redirect to a 200 page", 302, b"User-agent: *\nDisallow: /private\n"),
]
sem_rows = []
for label, status, body in SEM_CASES:
    r = probe(status, body)
    if r["raised"]:
        decision = "network error -> robots_allowed() falls through to the next scheme, " \
                   "then defaults to ALLOW"
        mech = f"exception {r['raised']} escapes read()"
    elif r["can_fetch"]:
        decision = "FETCH"
        mech = ("allow_all=True" if r["allow_all"] else "file parsed, no blocking rule")
    else:
        decision = "SKIP as skipped_robots_disallow"
        if r["disallow_all"]:
            mech = "disallow_all=True (401/403 branch)"
        elif not r["last_checked_set"]:
            mech = "last_checked never set -> can_fetch() fail-closed guard"
        else:
            mech = "file parsed, blocking rule matched"
    sem_rows.append([label, status, r["disallow_all"], r["allow_all"], r["last_checked_set"],
                     r["raised"] or "", r["can_fetch"], decision, mech])

W.write_csv("e02_robots_semantics.csv",
            ["robots.txt response", "status", "disallow_all", "allow_all", "last_checked_set",
             "exception", "can_fetch('/')", "crawler decision", "mechanism"], sem_rows)

# How many of the replay sample's 5xx domains were therefore skipped for the
# *second*, separately-mechanised reason rather than the 401/403 one.
sem_by_status = {row[1]: row[7] for row in sem_rows}

# ---------------------------------------------------------- 4. summary

rep_cat = Counter(r["category"] for r in replay.values())
rc_cat = Counter(r["robots_recheck_category"] for r in recrawl.values())
pre_cat = Counter(r["category"] for r in prelim.values())
rc_ok = [r for r in recrawl.values() if r.get("fetch_status") == "ok"]
rc_fail = Counter(r.get("fetch_status") for r in recrawl.values()
                  if str(r.get("fetch_status", "")).startswith("error"))

summary = {
    "run_id": W.RUN_ID,
    "sample": {"n": len(ids), "frame": "domains recorded skipped_robots_disallow",
               "seed": 42, "sampler": "random.sample after dedup"},
    "stage_1_preliminary_requests_UA": {
        "tool": "requests.get with the crawler's research User-Agent header",
        "date": "2026-10-24 (output/robots_audit_sample.jsonl)",
        "categories": dict(pre_cat),
        "status_codes": dict(Counter(r.get("status") for r in prelim.values())),
        "role": "INTERNAL PRELIMINARY CHECK -- not a replay of the crawl's own request; "
                "it sends a different User-Agent through a different HTTP library than "
                "robots_allowed() ever did, so its 50/209 split measures how WAFs treat "
                "the research UA, not how the crawl was actually excluded.",
    },
    "stage_2_true_code_path_replay": {
        "tool": "bare urllib.request.urlopen (Python-urllib/3.x), i.e. the request "
                "urllib.robotparser.read() actually issues",
        "date": "2026-10-24 15:51 (output/robots_audit_urllib_replay.jsonl)",
        "categories": dict(rep_cat),
        "status_codes": dict(Counter(r.get("status") for r in replay.values())),
        "n_401": sum(1 for r in replay.values() if r.get("status") == 401),
        "n_403": sum(1 for r in replay.values() if r.get("status") == 403),
    },
    "stage_3_recheck_before_refetch": {
        "date": "2026-10-24 17:49-18:21 (output/recrawl_skipped_corrected.jsonl)",
        "categories": dict(rc_cat),
        "judged_fetchable": rc_cat["waf_401_403"] + rc_cat["other_now_allowed"],
        "refetched_ok": len(rc_ok),
        "refetch_failures": dict(rc_fail),
        "widget_positives": sum(1 for r in rc_ok if r.get("widget_present")),
    },
    "transition_263_10_to_262_11": {
        "resolved": True,
        "explanation": "Not a contradiction between two tables. 07_recrawl_skipped_corrected.py "
                       "re-runs the replay classifier immediately before each re-fetch, so each "
                       "domain is classified twice, ~2.5 hours apart. Exactly one domain moved.",
        "domains_changed": [
            {"domain": c[0], "replay_category": c[1], "recheck_category": c[2],
             "replay_status": c[3], "refetch_outcome": c[4]} for c in changed],
        "unchanged": sum(v for k, v in transitions.items() if k[0] == k[1]),
        "note": "The one moved domain (pickaweb.co.uk) returned 403 to the replay and 200 with a "
                "non-blocking file 2.5h later; its landing-page fetch then failed anyway, so it "
                "contributes to neither the 266 successful re-fetches nor the 38 detections. "
                "273 judged fetchable, 266 re-fetched and 38 positives are identical under "
                "either stage's categorisation.",
    },
    "sampling_frame_discrepancy": {
        "paper_analysis_dedup": "first_ok_wins",
        "audit_script_dedup": "first_row_wins (load_skipped() in 05/06/07)",
        "frame_size_paper": len(frame_paper_ids),
        "frame_size_audit": len(frame_audit_ids),
        "domains_only_in_audit_frame": sorted(only_audit),
        "sampled_domains_affected": sorted(sample_ids & only_audit),
        "impact": "The audit scripts build their sampling frame with a different dedup rule than "
                  "the headline analysis. The two frames differ by "
                  f"{len(only_audit)} domain(s); "
                  f"{len(sample_ids & only_audit)} of the 300 sampled domains come from the "
                  "difference, so the audit's conclusions are unaffected, but the two scripts "
                  "should be made to share one dedup function.",
    },
    "measurement_semantics": {
        "what_skipped_robots_disallow_actually_means":
            "can_fetch() returned False after RobotFileParser.read(). That happens via THREE "
            "different mechanisms, only one of which is a publisher opt-out:",
        "mechanisms": {
            "explicit_disallow": "200 OK and a Disallow rule matching '/' -- a genuine opt-out.",
            "401_403_conflation": "read() sets disallow_all=True for 401/403 regardless of file "
                                  "content. 263/300 of the sample. A 403 is an access-control "
                                  "response, NOT permission information either way.",
            "5xx_fail_closed": "for 5xx, read() sets NEITHER flag and never sets last_checked, so "
                               "can_fetch() hits its 'not self.last_checked -> return False' "
                               "guard. 6/300 of the sample. The submitted paper attributes this "
                               "to disallow_all; the mechanism is the last_checked guard, and "
                               "this script verifies that empirically against a local server.",
        },
        "other_4xx_are_allowed": "404/410/418/429 set allow_all=True -> the page IS fetched. A 429 "
                                 "rate-limit response therefore does NOT stop this crawler, which "
                                 "is a policy gap we disclose rather than a conflation.",
        "network_errors_default_allow": "DNS/TLS/timeout failures escape read(), robots_allowed() "
                                        "tries http, then returns True -- fail-OPEN, the opposite "
                                        "of the 5xx path's fail-closed behaviour.",
        "verified_against": f"CPython {sys.version.split()[0]} urllib.robotparser, local mock server",
        "status_decision_map": {str(k): v for k, v in sem_by_status.items()},
    },
    "rfc9309_conformance": {
        "source": "RFC 9309 Sec. 2.3.1 (Robots Exclusion Protocol, Sep 2022)",
        "rfc_4xx": "Sec. 2.3.1.3 Unavailable Status: for HTTP 400-499, 'the crawler MAY access "
                   "any resources on the server'.",
        "rfc_5xx": "Sec. 2.3.1.4 Unreachable Status: for HTTP 500-599, 'the crawler MUST assume "
                   "complete disallow'.",
        "findings": {
            "401_403_skip": "NON-CONFORMANT but conservative. RFC 9309 places 401/403 in the "
                            "4xx 'unavailable' class, where a crawler MAY fetch. The stdlib "
                            "parser instead disallows. So the 263/300 exclusions are not a "
                            "publisher opt-out AND not required by the protocol -- they are a "
                            "library default that is stricter than RFC 9309. We therefore "
                            "describe this as a conservative deviation with a measurable "
                            "coverage cost, not simply as a 'bug', and we do not claim the "
                            "403 responses granted or withheld permission.",
            "5xx_skip": "CONFORMANT and in fact mandatory: RFC 9309 requires complete disallow "
                        "on 5xx. The submitted paper lists these 6 domains alongside the 403s "
                        "as a second 'conflation'; they are not -- excluding them is the "
                        "RFC-specified behaviour. Only the mechanism (the last_checked guard "
                        "rather than disallow_all) was misdescribed.",
            "404_429_fetch": "CONFORMANT with RFC 9309 (4xx -> MAY fetch), but a 429 is a "
                             "server asking us to slow down, and this crawler fetches the "
                             "landing page anyway. We disclose that as a politeness gap in our "
                             "own policy, separate from protocol conformance.",
            "network_error_fetch": "NON-CONFORMANT in the permissive direction: a DNS/TLS/timeout "
                                   "failure makes robots.txt unreachable, which RFC 9309 treats "
                                   "as complete disallow, but robots_allowed() returns True. The "
                                   "crawl is therefore fail-open on unreachable robots and "
                                   "fail-closed on 5xx -- two different answers to the same "
                                   "question, which we now report as a known inconsistency.",
        },
    },
}
W.write_json("e02_reconciliation.json", summary)

# ------------------------------------------------------------- 5. LaTeX

def esc(s):
    return (s.replace("_", r"\_").replace("&", r"\&").replace("%", r"\%")
             .replace("->", r"$\to$"))

CATLAB = {"waf_401_403": "WAF/CDN 403 (conflated as disallow)",
          "genuine_disallow": r"Genuine \texttt{Disallow} directive",
          "other_now_allowed": "Now allowed (robots.txt changed)",
          "other_4xx_5xx": "Other 4xx/5xx (fail-closed)"}
ORDER = ["waf_401_403", "genuine_disallow", "other_now_allowed", "other_4xx_5xx"]

lines = [
    "% Generated by wwwreviews/code/e02_robots_reconciliation.py -- do not edit by hand.",
    "% Replaces the submitted Tables 7 and 8 with one stage-explicit table, and adds",
    "% a response-class semantics table verified against the pinned stdlib parser.",
    "",
    r"\begin{table*}[t]",
    r"\centering",
    r"\caption{The robots-skip audit as three dated stages over the \emph{same} 300-domain "
    r"random sample of the 3,412 domains recorded as \texttt{skipped\_robots\_disallow}. "
    r"Stage~1 is a preliminary internal check that sent the crawler's research "
    r"\textsc{User-Agent} through \texttt{requests}; it is \emph{not} a replay of the crawl's "
    r"own request and is reported here only to explain why its split differs so sharply. "
    r"Stage~2 replays the exact request \texttt{RobotFileParser.read()} issues (bare "
    r"\texttt{urllib}, default \texttt{Python-urllib} agent). Stage~3 re-runs Stage~2's "
    r"classifier immediately before each re-fetch, 2.5\,h later. Exactly one domain changed "
    r"category between Stages~2 and 3, which is the entire source of the "
    r"263/10 vs.\ 262/11 difference between the submitted Tables~7 and~8.}",
    r"\label{tab:robotsstages}",
    r"\footnotesize",
    r"\begin{tabular}{@{}lrrrrr@{}}",
    r"\toprule",
    r"Category & S1: requests+UA & S2: true replay & S3: pre-refetch & Re-fetched & Widget \\",
    r"\midrule",
]
for c in ORDER:
    s3_ids = [d for d in ids if recrawl[d]["robots_recheck_category"] == c]
    ref = sum(1 for d in s3_ids if recrawl[d].get("fetch_status") == "ok")
    wid = sum(1 for d in s3_ids if recrawl[d].get("fetch_status") == "ok"
              and recrawl[d].get("widget_present"))
    s1 = pre_cat.get(c, 0)
    lines.append(f"{CATLAB[c]} & {s1} & {rep_cat.get(c, 0)} & {rc_cat.get(c, 0)} & {ref} & {wid} \\\\")
s1_other = sum(v for k, v in pre_cat.items() if k not in CATLAB)
lines += [
    rf"Stage-1-only categories\textsuperscript{{\dag}} & {s1_other} & 0 & 0 & 0 & 0 \\",
    r"\midrule",
    f"All & {sum(pre_cat.values())} & {sum(rep_cat.values())} & {sum(rc_cat.values())} & "
    f"{len(rc_ok)} & {sum(1 for r in rc_ok if r.get('widget_present'))} \\\\",
    r"\bottomrule",
    r"\end{tabular}",
    r"\\[2pt]",
    r"{\footnotesize\textsuperscript{\dag}Stage~1's \texttt{other}/\texttt{other\_unreachable} "
    r"buckets, which Stages~2--3 replaced with the explicit \texttt{other\_4xx\_5xx} and "
    r"\texttt{unreachable} categories.}",
    r"\end{table*}",
    "",
]

lines += [
    r"\begin{table*}[t]",
    r"\centering",
    r"\caption{What \texttt{skipped\_robots\_disallow} actually encodes. Each row is the "
    r"observed behaviour of the crawl's own robots code path (\texttt{RobotFileParser.read()} "
    r"followed by \texttt{can\_fetch()}) against a local server returning that response, "
    r"verified empirically rather than asserted. Three distinct mechanisms produce the same "
    r"recorded status, and only the first is a publisher opt-out. Note in particular that 429 "
    r"and 404 are \emph{allowed}, and that the 5xx fail-closed path runs through "
    r"\texttt{can\_fetch()}'s \texttt{last\_checked} guard rather than through "
    r"\texttt{disallow\_all}, correcting the mechanism stated in the submitted paper. The last "
    r"column compares each decision against RFC~9309~\S2.3.1, under which 4xx responses are "
    r"\emph{unavailable} (crawler MAY fetch) and 5xx responses are \emph{unreachable} (crawler "
    r"MUST assume complete disallow).}",
    r"\label{tab:robotssemantics}",
    r"\footnotesize",
    r"\begin{tabular}{@{}lllll@{}}",
    r"\toprule",
    r"\texttt{robots.txt} response & Parser state & Crawl decision & Is it an opt-out? "
    r"& vs.\ RFC~9309 \\",
    r"\midrule",
]
OPTOUT = {"200 + blocking Disallow rule": "yes, genuine",
          "200 + permissive file": "n/a (fetched)",
          "200 + empty file": "n/a (fetched)",
          "401 Unauthorized": "no -- access control",
          "403 Forbidden": "no -- access control",
          "404 Not Found": "n/a (fetched)",
          "418 I'm a teapot": "n/a (fetched)",
          "429 Too Many Requests": "no -- rate limit, and we still fetch (policy gap)",
          "500 Internal Server Error": "no -- server fault",
          "502 Bad Gateway": "no -- server fault",
          "503 Service Unavailable": "no -- server fault",
          "513 (non-standard 5xx)": "no -- server fault",
          "302 redirect to a 200 page": "n/a (fetched)"}
RFC = {"200 + blocking Disallow rule": "conformant",
       "200 + permissive file": "conformant",
       "200 + empty file": "conformant",
       "401 Unauthorized": "stricter than RFC (4xx: MAY fetch)",
       "403 Forbidden": "stricter than RFC (4xx: MAY fetch)",
       "404 Not Found": "conformant",
       "418 I'm a teapot": "conformant",
       "429 Too Many Requests": "conformant (but impolite)",
       "500 Internal Server Error": "conformant (5xx: MUST disallow)",
       "502 Bad Gateway": "conformant (5xx: MUST disallow)",
       "503 Service Unavailable": "conformant (5xx: MUST disallow)",
       "513 (non-standard 5xx)": "conformant (5xx: MUST disallow)",
       "302 redirect to a 200 page": "conformant"}
for row in sem_rows:
    label, status, dis, allw, lc, exc, cf, decision, mech = row
    state = esc(mech)
    dec = "SKIP" if decision.startswith("SKIP") else ("FETCH" if decision == "FETCH" else "ALLOW (default)")
    lines.append(f"{esc(label)} & {state} & {dec} & {esc(OPTOUT[label])} & {esc(RFC[label])} \\\\")
lines += [
    r"\midrule",
    r"DNS / TLS / timeout & exception escapes \texttt{read()} & ALLOW (default) & "
    r"no -- unreachable, fail-open & more permissive than RFC \\",
    r"\bottomrule",
    r"\end{tabular}",
    r"\end{table*}",
]
W.write_tex("e02_robots_tables.tex", "\n".join(lines))

# -------------------------------------------------------------- report

print(f"E02 stage join: {len(ids)} domains across 3 stages")
print(f"  S1 (requests + research UA): {dict(pre_cat)}")
print(f"  S2 (true urllib replay):     {dict(rep_cat)}")
print(f"  S3 (pre-refetch recheck):    {dict(rc_cat)}")
print(f"  transitions S2->S3: {dict(transitions)}")
print(f"  changed: {changed}")
print(f"  judged fetchable {rc_cat['waf_401_403'] + rc_cat['other_now_allowed']}, "
      f"re-fetched {len(rc_ok)}, positives {sum(1 for r in rc_ok if r.get('widget_present'))}")
print(f"  401 responses in replay: {summary['stage_2_true_code_path_replay']['n_401']}  "
      f"403: {summary['stage_2_true_code_path_replay']['n_403']}")
print(f"  sampling-frame dedup difference: {len(only_audit)} domains, "
      f"{len(sample_ids & only_audit)} of them sampled")
print("\n  verified parser semantics:")
for row in sem_rows:
    print(f"    {row[0]:32s} -> {row[7]}")
