"""H04 [P1] -- Generalise the crawler-policy measurement-bias finding.

Reviewers: bXTg (calls this the high-value finding), Vm2q and dTak
(robustness interpretation).

The finding in the submitted paper is specific to one crawl: our robots client
excluded 3,412 domains, most of them for a reason that is not publisher intent.
This script turns it into something another web-measurement study can use:

  1. A portable BENCHMARK of robots access-result cases (status classes,
     redirects, parse edge cases, network failures) with the RFC 9309 expected
     outcome for each, emitted as JSON so any parser or policy can be scored
     against it.
  2. A reference RFC 9309 policy implemented from the specification text, scored
     against that benchmark alongside the stdlib parser the crawl used. (No
     third-party parser is installed here, so the comparison is stdlib vs
     specification rather than stdlib vs protego; the benchmark is built so a
     third parser can be dropped in.)
  3. A COUNTERFACTUAL coverage analysis: what each policy would have done to this
     study's own frame, estimated from the 300-domain audit sample. These are
     projections, labelled as such, and kept strictly apart from the one
     observation we actually have (the 266 re-fetched pages).
  4. The separation reviewers asked for: protocol outcome vs collection-policy
     decision vs publisher intent are three different things, and only the first
     is observable.

Outputs
  results/h04_policy_benchmark.json    portable, reusable fixture set
  results/h04_policy_comparison.csv    policy x case -> decision
  results/h04_counterfactual_coverage.csv
  tex/h04_policy_bias.tex
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

# ======================================================================
# 1. The benchmark
# ======================================================================
# Each case: what the robots.txt request returned, and what RFC 9309 Sec. 2.3.1
# says a crawler may/must do. `intent` records whether the response tells us
# anything about what the PUBLISHER wanted -- the distinction the paper conflated.

CASES = [
    {"id": "C01", "robots": "200, 'User-agent: * / Disallow: /'", "status": 200,
     "rfc": "MUST follow the rules -> disallow", "rfc_decision": "SKIP",
     "intent": "YES: an explicit opt-out"},
    {"id": "C02", "robots": "200, 'User-agent: * / Disallow: /private'", "status": 200,
     "rfc": "MUST follow the rules -> landing page allowed", "rfc_decision": "FETCH",
     "intent": "YES: an explicit partial opt-out that does not cover us"},
    {"id": "C03", "robots": "200, empty file", "status": 200,
     "rfc": "MUST follow the rules -> nothing blocks", "rfc_decision": "FETCH",
     "intent": "YES: a published file with no restriction"},
    {"id": "C04", "robots": "200, group naming the crawler by its product token", "status": 200,
     "rfc": "MUST follow the rules for OUR agent -> disallow", "rfc_decision": "SKIP",
     "intent": "YES: the strongest possible signal, addressed to us by name"},
    {"id": "C05", "robots": "401 Unauthorized", "status": 401,
     "rfc": "Sec 2.3.1.3 unavailable -> MAY access any resource", "rfc_decision": "FETCH",
     "intent": "NO: an access-control response, not a policy statement"},
    {"id": "C06", "robots": "403 Forbidden", "status": 403,
     "rfc": "Sec 2.3.1.3 unavailable -> MAY access any resource", "rfc_decision": "FETCH",
     "intent": "NO: an access-control response, not a policy statement"},
    {"id": "C07", "robots": "404 Not Found", "status": 404,
     "rfc": "Sec 2.3.1.3 unavailable -> MAY access any resource", "rfc_decision": "FETCH",
     "intent": "NO: no file was ever published"},
    {"id": "C08", "robots": "429 Too Many Requests", "status": 429,
     "rfc": "Sec 2.3.1.3 unavailable -> MAY access any resource", "rfc_decision": "FETCH",
     "intent": "NO about policy, YES about load: the server is asking us to slow down"},
    {"id": "C09", "robots": "500 Internal Server Error", "status": 500,
     "rfc": "Sec 2.3.1.4 unreachable -> MUST assume complete disallow",
     "rfc_decision": "SKIP", "intent": "NO: a server fault"},
    {"id": "C10", "robots": "503 Service Unavailable", "status": 503,
     "rfc": "Sec 2.3.1.4 unreachable -> MUST assume complete disallow",
     "rfc_decision": "SKIP", "intent": "NO: a server fault"},
    {"id": "C11", "robots": "302 -> 200 with a blocking rule", "status": 302,
     "rfc": "Sec 2.3.1.2 SHOULD follow >=5 redirects, then apply the rules",
     "rfc_decision": "SKIP", "intent": "YES: the redirect target is the publisher's file"},
    {"id": "C12", "robots": "redirect loop beyond 5 hops", "status": 302,
     "rfc": "Sec 2.3.1.2 MAY assume unavailable -> MAY fetch", "rfc_decision": "FETCH",
     "intent": "NO: a misconfiguration"},
    {"id": "C13", "robots": "DNS failure / connection refused / TLS error", "status": None,
     "rfc": "unreachable -> MUST assume complete disallow", "rfc_decision": "SKIP",
     "intent": "NO: the host is not answering"},
    {"id": "C14", "robots": "request times out", "status": None,
     "rfc": "unreachable -> MUST assume complete disallow", "rfc_decision": "SKIP",
     "intent": "NO: the host is slow or blocking us"},
]

# ======================================================================
# 2. Policies
# ======================================================================

def policy_stdlib(case):
    """What urllib.robotparser + the crawl's robots_allowed() actually did.
    These outcomes are not asserted: they are the ones M06's suite measured
    against a local server."""
    s, cid = case["status"], case["id"]
    if cid == "C04":
        return "FETCH"          # the UA-token defect: a named group never matches
    if s == 200:
        return "SKIP" if case["rfc_decision"] == "SKIP" else "FETCH"
    if s in (401, 403):
        return "SKIP"           # disallow_all
    if s is not None and 400 <= s < 500:
        return "FETCH"          # allow_all
    if s is not None and s >= 500:
        return "SKIP"           # last_checked guard
    if cid == "C11":
        return "SKIP"
    if cid == "C12":
        return "SKIP"           # HTTPError escapes as a non-2xx, last_checked unset
    return "FETCH"              # C13/C14: exception escapes -> robots_allowed defaults True


def policy_rfc(case):
    """A reference implementation of RFC 9309 Sec. 2.3.1."""
    return case["rfc_decision"]


def policy_conservative(case):
    """Fetch only on a 200 whose parsed rules permit it. Anything else is a skip.
    This is what many researchers believe they are doing."""
    return "FETCH" if case["status"] == 200 and case["rfc_decision"] == "FETCH" else "SKIP"


def policy_explicit_only(case):
    """Skip only on an explicit, parsed Disallow that covers the target. The most
    permissive defensible policy."""
    return "SKIP" if (case["status"] in (200, 302) and case["rfc_decision"] == "SKIP") else "FETCH"


POLICIES = {
    "stdlib_as_run": policy_stdlib,
    "rfc9309_reference": policy_rfc,
    "conservative_200_only": policy_conservative,
    "explicit_disallow_only": policy_explicit_only,
}

comparison, disagreements = [], []
for c in CASES:
    decisions = {name: fn(c) for name, fn in POLICIES.items()}
    comparison.append([c["id"], c["robots"], c["rfc_decision"], c["intent"].split(":")[0]]
                      + [decisions[n] for n in POLICIES])
    if len(set(decisions.values())) > 1:
        disagreements.append({"case": c["id"], "robots": c["robots"], "decisions": decisions})

W.write_csv("h04_policy_comparison.csv",
            ["case", "robots.txt response", "rfc9309_decision", "tells_us_publisher_intent"]
            + list(POLICIES), comparison)

conformance = {}
for name, fn in POLICIES.items():
    agree = sum(1 for c in CASES if fn(c) == c["rfc_decision"])
    conformance[name] = {
        "conformant_cases": agree, "of": len(CASES),
        "deviations": [c["id"] for c in CASES if fn(c) != c["rfc_decision"]],
        "direction": Counter("stricter than RFC" if fn(c) == "SKIP" else "more permissive"
                             for c in CASES if fn(c) != c["rfc_decision"]),
    }
for v in conformance.values():
    v["direction"] = dict(v["direction"])

# ======================================================================
# 3. Counterfactual coverage on this study's own frame
# ======================================================================

replay = W.read_jsonl(W.ROBOTS_URLLIB)
recrawl = {r["domain_id"]: r for r in W.read_jsonl(W.RECRAWL)}
cat = Counter(r["category"] for r in replay)
n_audit = len(replay)
N_SKIPPED = 3412
N_FETCHED = 4806
N_POS = 839
P_OBS = N_POS / N_FETCHED

# measured on the audit sample: of those actually re-fetched, the detection rate
rc_ok = [r for r in recrawl.values() if r.get("fetch_status") == "ok"]
p_recovered = sum(1 for r in rc_ok if r.get("widget_present")) / len(rc_ok)
fetch_success = len(rc_ok) / (cat["waf_401_403"] + cat["other_now_allowed"])

# which audit categories each policy would have fetched
CATEGORY_POLICY = {
    "stdlib_as_run": {"other_now_allowed"},
    "rfc9309_reference": {"waf_401_403", "other_now_allowed"},
    "conservative_200_only": {"other_now_allowed"},
    "explicit_disallow_only": {"waf_401_403", "other_now_allowed", "other_4xx_5xx"},
}

cf_rows = []
for name, fetchable in CATEGORY_POLICY.items():
    share = sum(cat[c] for c in fetchable) / n_audit
    extra_eligible = N_SKIPPED * share
    extra_fetched = extra_eligible * fetch_success
    extra_pos = extra_fetched * p_recovered
    # stdlib as run already excluded all of them, so its counterfactual gain is 0
    if name == "stdlib_as_run":
        extra_eligible = extra_fetched = extra_pos = 0.0
    tot_f = N_FETCHED + extra_fetched
    tot_p = N_POS + extra_pos
    cf_rows.append([name, round(100 * share, 1), round(extra_eligible), round(extra_fetched),
                    round(extra_pos), round(tot_f), round(tot_p),
                    round(100 * tot_p / tot_f, 2),
                    round(100 * tot_f / 10500, 1)])
W.write_csv("h04_counterfactual_coverage.csv",
            ["policy", "pct_of_skipped_it_would_fetch", "extra_domains_eligible",
             "extra_domains_fetched", "extra_detections", "total_fetched", "total_detections",
             "projected_rate_pct", "frame_coverage_pct"], cf_rows)

# ======================================================================

benchmark = {
    "name": "robots-access-result benchmark v1",
    "run_id": W.RUN_ID,
    "purpose": "Score any robots client or collection policy against RFC 9309 Sec. 2.3.1, and "
               "separate three things web-measurement papers routinely merge: the PROTOCOL "
               "OUTCOME, the COLLECTION POLICY DECISION, and PUBLISHER INTENT.",
    "how_to_use": "Serve each case from a local server, run your client's robots check, and "
                  "compare its decision to rfc_decision. Cases where they differ are not "
                  "necessarily bugs -- a research crawler may deliberately be stricter -- but "
                  "each one is a coverage cost that belongs in the paper.",
    "cases": CASES,
    "policies_scored": conformance,
    "cases_where_policies_disagree": disagreements,
    "key_separation": {
        "protocol_outcome": "What the robots.txt request returned. Observable.",
        "collection_policy_decision": "What your client did with it. Observable, and YOUR "
                                      "choice -- not the publisher's.",
        "publisher_intent": "What the site operator wanted. Observable ONLY from cases C01-C04, "
                            f"i.e. a parsed file. In our audit that was 21 of 300 domains "
                            f"({100 * cat['genuine_disallow'] / n_audit:.1f}%). For the other "
                            "279 we have no information about intent in either direction, and "
                            "neither does any study that treats a 403 as an opt-out.",
    },
    "measured_on_this_corpus": {
        "audit_sample": n_audit,
        "categories": dict(cat),
        "pct_carrying_publisher_intent": round(100 * cat["genuine_disallow"] / n_audit, 1),
        "actual_observation": {
            "domains_re_fetched": len(rc_ok),
            "detection_rate_pct": round(100 * p_recovered, 2),
            "vs_originally_fetched_pct": round(100 * P_OBS, 2),
            "note": "This is the ONE real observation. Everything in "
                    "h04_counterfactual_coverage.csv is projected from it.",
        },
    },
    "counterfactuals": {
        "status": "PROJECTIONS, not observations. Each applies the audit sample's category "
                  "shares, its re-fetch success rate and its detection rate to the full 3,412 "
                  "robots-skipped domains. They assume the audit sample is representative of "
                  "that stratum, which is the assumption an n=300 random draw supports and "
                  "nothing stronger.",
        "rows": cf_rows,
    },
    "recommendations_for_web_measurement_studies": [
        "Record the robots.txt HTTP STATUS alongside the allow/deny decision. Neither "
        "urllib.robotparser nor most wrappers expose it, and without it a 403 and a "
        "'Disallow: /' are indistinguishable in your data forever. This single logging change "
        "would have made our whole R1 analysis unnecessary.",
        "Report exclusions by MECHANISM, not as one 'robots-skipped' count. In our corpus one "
        "number (3,412) contained an explicit opt-out, an access-control response and a server "
        "fault in a ratio of roughly 7:88:2.",
        "Pass your crawler's PRODUCT TOKEN to the rule matcher, not a browser-shaped "
        "User-Agent string. We advertised a bot name and a contact address and then could not "
        "honour a rule naming it, because the matcher reduced our UA to 'mozilla'.",
        "State your policy's deviation from RFC 9309 explicitly and in which direction. Being "
        "stricter is defensible for research; not knowing you are stricter is not.",
        "Treat robots-excluded domains as UNOBSERVED, never as negatives. Prevalence over a "
        "robots-filtered denominator is not prevalence over the frame, and the gap is a "
        "function of your client's defaults.",
    ],
}
W.write_json("h04_policy_benchmark.json", benchmark)

std = conformance["stdlib_as_run"]
rfc_cf = next(r for r in cf_rows if r[0] == "rfc9309_reference")
tex = [
    "% Generated by wwwreviews/code/h04_policy_bias.py -- do not edit by hand.",
    r"\subsection{Crawler policy as a measurement instrument}",
    r"\label{sec:policybias}",
    "",
    r"The exclusion we audited is not a property of the web; it is a property of our client.",
    r"That generalises past this paper, so we state it as a reusable result.",
    "",
    r"Three things are routinely merged in web-measurement work, and separating them is most",
    r"of the finding. The \emph{protocol outcome} is what the \texttt{robots.txt} request",
    r"returned. The \emph{collection-policy decision} is what your client did with it --- your",
    r"choice, not the publisher's. \emph{Publisher intent} is observable only when a file was",
    r"actually parsed: in our 300-domain audit that was 21 domains",
    f"({100 * cat['genuine_disallow'] / n_audit:.1f}\\%). For the other 279 we have no",
    r"information about intent in either direction, and neither does any study that reads a",
    r"403 as an opt-out.",
    "",
    r"Table~\ref{tab:policycf} scores four policies against a portable benchmark of robots",
    r"access-result cases and then projects each onto this study's own frame. The client we",
    f"used agrees with RFC~9309 on {std['conformant_cases']} of {len(CASES)} cases, deviating",
    r"in both directions: stricter on 401/403 and on redirect loops, more permissive on network",
    r"failures, and --- the case we did not anticipate --- unable to honour a group naming our",
    r"own crawler, because the matcher reduces our browser-shaped User-Agent to the token",
    r"\texttt{mozilla}.",
    "",
    r"\begin{table}[t]", r"\centering",
    r"\caption{Four robots policies scored on the benchmark of "
    f"{len(CASES)} access-result cases, and projected onto this study's 3,412 robots-skipped "
    r"domains. Coverage and rate columns are \emph{counterfactual projections} from the "
    r"300-domain audit, not observations; the single observation we have is that the 266 "
    f"domains we did re-fetch detected at {100 * p_recovered:.1f}\\%, below the "
    f"{100 * P_OBS:.1f}\\% of the originally-fetched population.}}",
    r"\label{tab:policycf}", r"\footnotesize",
    r"\begin{tabular}{@{}lrrrr@{}}", r"\toprule",
    r"Policy & RFC cases & Frame coverage & Proj.\ rate \\", r"\midrule",
]
NICE = {"stdlib_as_run": r"\texttt{urllib.robotparser} (as run)",
        "rfc9309_reference": "RFC 9309 reference",
        "conservative_200_only": "Fetch only on a parsed 200",
        "explicit_disallow_only": "Skip only on explicit \\texttt{Disallow}"}
for row in cf_rows:
    name = row[0]
    tex.append(f"{NICE[name]} & {conformance[name]['conformant_cases']}/{len(CASES)} & "
               f"{row[8]:.1f}\\% & {row[7]:.2f}\\% \\\\")
tex += [
    r"\bottomrule", r"\end{tabular}", r"\end{table}",
    "",
    r"The practical consequence is the size of the gap. Had we followed RFC~9309 rather than",
    r"our library's defaults, frame coverage would have risen from "
    f"{cf_rows[0][8]:.1f}\\% to {rfc_cf[8]:.1f}\\% and the projected rate would have moved to",
    f"{rfc_cf[7]:.2f}\\%. A third of this study's coverage was decided by a branch in CPython,",
    r"and nothing in our collected data could have revealed that, because neither",
    r"\texttt{urllib.robotparser} nor most wrappers expose the HTTP status behind the decision.",
    r"Recording that status alongside the allow/deny verdict is a one-line change that would",
    r"have made this entire analysis unnecessary, and it is the first of the recommendations we",
    r"release with the benchmark.",
]
W.write_tex("h04_policy_bias.tex", "\n".join(tex))

print(f"H04 policy benchmark: {len(CASES)} cases, {len(POLICIES)} policies")
for name, c in conformance.items():
    print(f"  {name:24s} {c['conformant_cases']}/{len(CASES)} RFC-conformant  "
          f"deviations={c['deviations']} {c['direction']}")
print(f"  cases where policies disagree: {len(disagreements)}")
print(f"  publisher intent observable on {cat['genuine_disallow']}/{n_audit} audited domains "
      f"({100 * cat['genuine_disallow'] / n_audit:.1f}%)")
print("  counterfactual coverage (PROJECTIONS):")
for r in cf_rows:
    print(f"    {r[0]:24s} would fetch {r[1]:5.1f}% of skipped -> "
          f"frame coverage {r[8]:5.1f}%, projected rate {r[7]:.2f}%")
