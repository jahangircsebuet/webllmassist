"""H02 [P0] and H05 [P1] -- the two tasks that need something we do not have.

H02: a larger recovery crawl of the 3,412 robots-skipped and 2,087 errored
     domains. Needs an approved data-collection protocol. The queue, the
     per-domain decisions and the protocol specification are built here; the
     crawl is NOT run.
H05: independent held-out detector validation and temporal robustness. Needs
     M01's human labels, which do not exist. The held-out design is specified
     and the sample is drawn DISJOINT from M01's, so freezing happens before
     anyone sees a label.

Neither is claimed as done. Both are specified precisely enough that the work is
a matter of execution rather than design.

Outputs
  results/h02_recovery_queue.csv
  results/h02_protocol.json
  results/h05_heldout_design.json
  annotation/h05_heldout_worksheet.csv
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

SEED = 20261217
ANNOTATION = os.path.join(W.ANNOTATION)
os.makedirs(ANNOTATION, exist_ok=True)

rows = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
man = W.manifest("combined")
attempted = {r["domain_id"] for r in rows}
fetched = [r for r in rows if r["fetch_status"] == "ok"]

# ======================================================================
# H02 -- the recovery queue
# ======================================================================

skipped = [r for r in rows if r["fetch_status"] == "skipped_robots_disallow"]
errored = [r for r in rows if W.fetch_class(r) == "errored"]

# M05 already owns the 195 never-attempted and the 105 browser crashes.
m05_ids = {m["domain_id"] for m in man if m["domain_id"] not in attempted}
m05_ids |= {r["domain_id"] for r in rows if r["fetch_status"] == "error: TargetClosedError"}

# what the 300-domain audit learned about the robots-skipped stratum, applied
# as a PRIOR on each domain's likely eligibility -- not as a decision
replay = W.read_jsonl(W.ROBOTS_URLLIB)
audit_by_id = {r["domain_id"]: r for r in replay}
audit_shares = Counter(r["category"] for r in replay)
n_audit = len(replay)

ERROR_POLICY = {
    "error: Error": ("retry once", "generic navigation failure: DNS, TLS or connection "
                                   "refused. Many are permanently dead; a single retry "
                                   "separates transient from permanent."),
    "error: TimeoutError": ("retry with a longer budget", "15 s page timeout. A 30 s budget "
                                                          "resolves most slow-but-live sites."),
    "error: hard_watchdog_timeout": ("retry once, isolated", "the 25 s SIGALRM fired. Retry in "
                                                             "a fresh browser context."),
    "error: permanent_hang_skip_auto": ("do not retry", "already auto-skipped after repeated "
                                                        "hangs; retrying costs a browser."),
    "error: permanent_hang_skip_manual": ("do not retry", "manually skipped after a hang."),
    "error: Exception": ("retry once", "uncaught exception, cause unrecorded."),
    "error: TargetClosedError": ("owned by M05", "browser-crash burst; in M05's queue."),
}

queue_rows = []
for r in skipped:
    if r["domain_id"] in m05_ids:
        continue
    a = audit_by_id.get(r["domain_id"])
    queue_rows.append([
        r["domain_id"], r["canonical_domain"], r["tranco_rank"], r["popularity_decile"],
        "robots_skipped", r["fetch_status"],
        a["category"] if a else "not audited",
        "re-evaluate robots, then fetch only if permitted",
        ("audited: " + a["category"]) if a else
        "unaudited: prior from the 300-domain sample is "
        f"{100 * (audit_shares['waf_401_403'] + audit_shares['other_now_allowed']) / n_audit:.0f}% "
        "likely to be fetchable, but the per-domain decision must be made fresh",
    ])
for r in errored:
    if r["domain_id"] in m05_ids:
        continue
    pol, why = ERROR_POLICY.get(r["fetch_status"], ("retry once", "unclassified error"))
    queue_rows.append([
        r["domain_id"], r["canonical_domain"], r["tranco_rank"], r["popularity_decile"],
        "errored", r["fetch_status"], "n/a",
        pol, why,
    ])
queue_rows.sort(key=lambda x: (x[4], x[2]))

W.write_csv("h02_recovery_queue.csv",
            ["domain_id", "canonical_domain", "tranco_rank", "popularity_decile", "cohort",
             "original_status", "robots_audit_category", "planned_decision", "rationale"],
            queue_rows)

protocol = {
    "run_id": W.RUN_ID,
    "status": "QUEUE AND PROTOCOL BUILT. CRAWL NOT RUN.",
    "why_not_run": "This is 5,499 third-party sites. Running it is a data-collection decision "
                   "for the research team under their approved protocol, not an analyst's "
                   "call, and it must not be started from a review-response workspace. We "
                   "specify it completely instead.",
    "queue": {
        "robots_skipped": sum(1 for q in queue_rows if q[4] == "robots_skipped"),
        "errored": sum(1 for q in queue_rows if q[4] == "errored"),
        "total": len(queue_rows),
        "excluded_because_M05_owns_them": len(m05_ids),
        "error_breakdown": dict(Counter(q[5] for q in queue_rows if q[4] == "errored")),
    },
    "robots_re_evaluation": {
        "rule": "Every robots-skipped domain gets a FRESH robots evaluation. The October "
                "decision is not reused: it was made by a client we now know is stricter than "
                "RFC 9309 on 401/403 and unable to honour a group naming our bot.",
        "client_changes_required_first": [
            "record the robots.txt HTTP status alongside the allow/deny decision (the single "
            "logging change that would have made R1 unnecessary)",
            "pass the PRODUCT TOKEN, not the browser-shaped User-Agent, to can_fetch(), so a "
            "group naming our crawler is actually honoured (M06)",
            "keep the conservative 401/403 skip, but record it as 'access denied', never as "
            "'publisher disallowed'",
            "fail closed on 5xx and on unreachable robots, which RFC 9309 requires and the "
            "October client did inconsistently",
        ],
        "never": ["override an explicit Disallow", "retry past a 429 or any rate limit",
                  "vary the User-Agent to evade a block", "attempt authentication",
                  "bypass a WAF, CAPTCHA or anti-bot interstitial"],
        "a_403_is_not_permission": "A 403 means we were refused. Under RFC 9309 we MAY fetch "
                                   "the page anyway; we choose not to. Every such domain stays "
                                   "`unknown`, and that choice is now reported as a coverage "
                                   "cost rather than recorded as publisher intent.",
    },
    "crawl_parameters": {
        "rate": "one domain at a time, >=2.5 s between domains, as in the original crawl",
        "single_instance": "enforced by SingleInstanceLock (M05) -- the 928 duplicates came "
                           "from concurrent appends",
        "termination": "unique domain outcomes, never line count (M05)",
        "timeouts": "15 s page, 25 s hard watchdog, 10 s socket, as originally",
        "identity": "the same identifying User-Agent and contact address",
        "resume": "idempotent per domain_id; a truncated final line is re-run, not lost",
    },
    "analysis_rules_for_the_result": [
        "The recovery is a SEPARATE, LATER COHORT. It must never be merged into the October "
        "snapshot or presented as the original measurement.",
        "Report three cohorts side by side: original, recovery-only, and combined, each with "
        "its own date.",
        "Any domain still not fetched stays `not_observed`. Not a negative, in any table.",
        "Recompute coverage by ORIGINAL decile, so the recovery's effect on each stratum is "
        "visible.",
        "Expect the recovered population to detect LOWER, not higher: the 300-domain pilot "
        "found 14.3% against 17.5%. If the full recovery contradicts that, the pilot was "
        "unrepresentative and both should be reported.",
    ],
    "what_success_looks_like": "Not 100% coverage. A domain-level outcome for every queued "
                               "domain, with the remaining exclusions classified by mechanism. "
                               "Fabricating full coverage, or treating the inaccessible "
                               "remainder as negatives, would be worse than the current gap.",
    "expected_yield": {
        "basis": "the 300-domain audit and its re-fetch",
        "robots_skipped_judged_fetchable_pct": round(
            100 * (audit_shares["waf_401_403"] + audit_shares["other_now_allowed"]) / n_audit, 1),
        "of_those_fetch_success_pct": 88.7,
        "projected_additional_fetched": round(
            3412 * (audit_shares["waf_401_403"] + audit_shares["other_now_allowed"]) / n_audit
            * 0.887),
        "errored_yield": "UNKNOWN. No pilot has been run on the errored stratum, and a generic "
                         "navigation error is more likely to be permanent than a 403 is. We "
                         "deliberately do not project a number for it.",
    },
}
W.write_json("h02_protocol.json", protocol)

# ======================================================================
# H05 -- held-out validation design
# ======================================================================

m01_ids = set()
m01_path = os.path.join(ANNOTATION, "m01_sample_manifest.csv")
if os.path.exists(m01_path):
    with open(m01_path, newline="", encoding="utf-8") as f:
        m01_ids = {r["domain_id"] for r in csv.DictReader(f)}

available = [r for r in fetched if r["domain_id"] not in m01_ids]


def band(d):
    return "head (1-3)" if d <= 3 else "body (4-7)" if d <= 7 else "tail (8-10)"


strata = defaultdict(list)
for r in available:
    strata[(W.detection_branch(r), band(r["popularity_decile"]))].append(r)

rng = random.Random(SEED + 1)
TARGET = {"generic_only": 100, "vendor": 60, "negative": 90}
heldout, design = [], []
for branch, want in TARGET.items():
    bands = sorted(b for (br, b) in strata if br == branch)
    per = max(1, want // len(bands))
    for b in bands:
        pool = sorted(strata[(branch, b)], key=lambda r: r["domain_id"])
        k = min(per, len(pool))
        picked = rng.sample(pool, k)
        design.append({"stratum": f"{branch} | {b}", "pool": len(pool), "sampled": k,
                       "design_weight": round(len(pool) / k, 4)})
        heldout.extend(picked)
rng.shuffle(heldout)

with open(os.path.join(ANNOTATION, "h05_heldout_worksheet.csv"), "w", newline="",
          encoding="utf-8") as f:
    wtr = csv.writer(f)
    wtr.writerow(["sample_id", "domain", "page_title_at_crawl", "label", "confidence",
                  "evidence_note", "annotator_initials"])
    for r in heldout:
        sid = "V" + hashlib.sha256(f"{SEED + 1}:{r['domain_id']}".encode()).hexdigest()[:10].upper()
        wtr.writerow([sid, r["canonical_domain"], (r.get("page_title") or "")[:120],
                      "", "", "", ""])

dup_ids = [d for d, c in Counter(r["domain_id"] for r in W.crawl_rows("combined")).items()
           if c > 1]
paired_ok = [d for d in dup_ids
             if all(x["fetch_status"] == "ok"
                    for x in W.crawl_rows("combined") if x["domain_id"] == d)]

heldout_design = {
    "run_id": W.RUN_ID,
    "status": "DESIGN AND SAMPLE BUILT. VALIDATION BLOCKED on M01/M02 labels.",
    "principle": "The detectors are frozen BEFORE anyone sees a label, and this sample is "
                 "disjoint from M01's by construction, so no rule can be tuned on it.",
    "freeze": {
        "what_is_frozen": ["the loose detector exactly as it ran (E04's rule registry)",
                           "the strict detector of M03, with its tiering fixed"],
        "frozen_at": W.RUN_ID,
        "rule": "Any change to either rule set after labels exist invalidates this held-out "
                "evaluation and requires a fresh sample.",
    },
    "sample": {
        "n": len(heldout), "seed": SEED + 1,
        "disjoint_from_M01": len({r["domain_id"] for r in heldout} & m01_ids) == 0,
        "m01_size": len(m01_ids),
        "strata": design,
        "gap": "The sample is drawn from fetched pages only, so self-hosted and bespoke "
               "widgets are represented only to the extent the corpus contains them, and "
               "widgets on never-fetched domains not at all. H05 cannot measure recall over "
               "the frame, only over the fetched population.",
    },
    "temporal_drift": {
        "what_can_be_measured": "Between-snapshot drift for the domains with PAIRED "
                                "observations. There are two such sources: the "
                                f"{len(paired_ok)} duplicated domains fetched successfully "
                                "twice within the October run, and the 266 robots-recovery "
                                "re-fetches 9-10 days later.",
        "duplicated_domains_fetched_twice": len(paired_ok),
        "what_the_duplicates_already_show": "901 of 928 duplicated domains agreed on both "
                                            "status and widget_present; only 2 ok/ok pairs "
                                            "disagreed about a widget. Same-page "
                                            "non-determinism is therefore small WITHIN a run.",
        "what_cannot_be_separated": "Browser drift from site drift. The October crawl's "
                                    "Chromium version was never recorded (M10), so a "
                                    "disagreement between October and a future re-fetch "
                                    "cannot be attributed. Any drift figure must carry that "
                                    "caveat.",
    },
    "deliverables_when_unblocked": [
        "annotation/h05_labels_<initials>.csv x2 on the held-out sample",
        "accuracy by rule ID, vendor, decile and collection condition",
        "final estimates propagating sampling, label and missingness uncertainty together",
    ],
    "if_time_runs_out": "This is DEFERRED, not completed. The paper must say so rather than "
                        "implying the detector has been validated on held-out data.",
}
W.write_json("h05_heldout_design.json", heldout_design)

print("H02 recovery queue (CRAWL NOT RUN):")
print(f"  robots-skipped: {protocol['queue']['robots_skipped']:,}")
print(f"  errored:        {protocol['queue']['errored']:,}  "
      f"{protocol['queue']['error_breakdown']}")
print(f"  total queued:   {protocol['queue']['total']:,} "
      f"(M05 owns {len(m05_ids)} others)")
print(f"  projected additional fetched: ~{protocol['expected_yield']['projected_additional_fetched']:,} "
      f"from the robots stratum; errored stratum deliberately unprojected")
print()
print("H05 held-out design (VALIDATION BLOCKED on M01 labels):")
print(f"  held-out sample: {len(heldout)} domains, disjoint from M01: "
      f"{heldout_design['sample']['disjoint_from_M01']}")
print(f"  detectors frozen at {W.RUN_ID} (loose + strict)")
print(f"  paired observations available for drift: {len(paired_ok)} same-run duplicates "
      f"+ 266 recovery re-fetches")
print("  browser version was never recorded -> drift cannot be attributed")
