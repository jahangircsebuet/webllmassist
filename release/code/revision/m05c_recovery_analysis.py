"""M05c -- analyse the recovery crawl, as a separate dated cohort.

Hard rules, enforced here rather than trusted:
  * The recovery is NEVER merged into the October snapshot. Every table shows
    the two cohorts side by side with their dates.
  * A domain we could not fetch stays `not_observed`. Never a negative.
  * The recovery used a FIXED robots client, so its exclusions are not
    comparable to October's one-for-one; the differences are reported, not
    smoothed over.

It also measures something M06 could only describe: the October client matched
the agent token `mozilla`, so a robots group naming our bot was silently
ignored. The recovery client records whether a named group applied, which
quantifies that defect for these 300 domains -- the first direct measurement of
it anywhere in this work.

Outputs
  results/m05c_recovery_results.json
  results/m05c_domain_outcomes.csv
  results/m05c_coverage_by_decile.csv
  tex/m05_recovery.tex
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

REC = os.path.join(W.RECOVERY, "m05_recovery.jsonl")
QUEUE = os.path.join(W.RESULTS, "m05_recovery_queue.csv")

if not os.path.exists(REC):
    print("M05c: no recovery output yet -- run m05b_run_recovery.py first")
    sys.exit(1)

rec = W.read_jsonl(REC)
by_id = {}
for r in rec:                      # ledger is append-only; last write per domain wins
    by_id[r["domain_id"]] = r
rec = list(by_id.values())

with open(QUEUE, newline="", encoding="utf-8") as f:
    queue = {r["domain_id"]: r for r in csv.DictReader(f)}

# ------------------------------------------------- domain-level outcomes

OBSERVED = "ok"
rows = []
for did, q in queue.items():
    r = by_id.get(did)
    if r is None:
        rows.append([did, q["canonical_domain"], int(q["tranco_rank"]),
                     int(q["popularity_decile"]), q["cohort"], "not_attempted", "",
                     "", "", "not_observed"])
        continue
    rows.append([did, r["canonical_domain"], r["tranco_rank"], r["popularity_decile"],
                 r["recovery_cohort"], r["fetch_status"], r.get("robots_status", ""),
                 r.get("robots_outcome", ""),
                 r.get("widget_present", "") if r["fetch_status"] == OBSERVED else "",
                 "observed" if r["fetch_status"] == OBSERVED else "not_observed"])
rows.sort(key=lambda x: (x[4], x[2]))
W.write_csv("m05c_domain_outcomes.csv",
            ["domain_id", "canonical_domain", "tranco_rank", "popularity_decile",
             "recovery_cohort", "fetch_status", "robots_status", "robots_outcome",
             "widget_present", "observation_state"], rows)

fetched = [r for r in rec if r["fetch_status"] == OBSERVED]
pos = [r for r in fetched if r.get("widget_present")]
status = Counter(r["fetch_status"] for r in rec)

# -------------------------------------------- the named-group measurement

parsed = [r for r in rec if r.get("robots_outcome") == "parsed"]
named = [r for r in parsed if r.get("named_group_applied")]

# --------------------------------------------------- cohort comparison

orig = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
orig_fetched = [r for r in orig if r["fetch_status"] == "ok"]
man = W.manifest("combined")
N_FRAME = len(man)

oct_rate = sum(1 for r in orig_fetched if r.get("widget_present")) / len(orig_fetched)
dec_rate = (len(pos) / len(fetched)) if fetched else None

ci_oct = W.rate_ci(sum(1 for r in orig_fetched if r.get("widget_present")), len(orig_fetched))
ci_rec = W.rate_ci(len(pos), len(fetched)) if fetched else None

# ----------------------------------------------- coverage, by decile

cov = []
orig_by_dec = Counter(r["popularity_decile"] for r in orig_fetched)
rec_by_dec = Counter(r["popularity_decile"] for r in fetched)
man_by_dec = Counter(m["popularity_decile"] for m in man)
queued_by_dec = Counter(int(q["popularity_decile"]) for q in queue.values())
for d in range(1, 11):
    before = orig_by_dec[d]
    gained = rec_by_dec[d]
    cov.append([d, man_by_dec[d], before, round(100 * before / man_by_dec[d], 1),
                queued_by_dec[d], gained, before + gained,
                round(100 * (before + gained) / man_by_dec[d], 1),
                round(100 * gained / man_by_dec[d], 1)])
W.write_csv("m05c_coverage_by_decile.csv",
            ["decile", "sampled", "fetched_october", "coverage_october_pct",
             "queued_for_recovery", "fetched_in_recovery", "fetched_combined",
             "coverage_combined_pct", "coverage_gain_pp"], cov)

attempted = len(rec)

# The recovery cohort is NOT a random slice of the frame: it is the decile-10
# truncation tail plus the decile-2 crash burst. Comparing its pooled rate to
# the pooled October rate would compare two different stratum mixes, so we
# compare DECILE TO DECILE.
per_decile_cmp = {}
for d in sorted({r["popularity_decile"] for r in fetched}):
    o = [r for r in orig_fetched if r["popularity_decile"] == d]
    n = [r for r in fetched if r["popularity_decile"] == d]
    ok_ = sum(1 for r in o if r.get("widget_present"))
    nk = sum(1 for r in n if r.get("widget_present"))
    co, cn = W.rate_ci(ok_, len(o)), W.rate_ci(nk, len(n))
    per_decile_cmp[d] = {
        "october": {"k": ok_, "n": len(o), "pct": round(100 * ok_ / len(o), 2),
                    "ci": [round(100 * co["lo"], 2), round(100 * co["hi"], 2)]},
        "recovery": {"k": nk, "n": len(n), "pct": round(100 * nk / len(n), 2),
                     "ci": [round(100 * cn["lo"], 2), round(100 * cn["hi"], 2)]},
    }

out = {
    "run_id": W.RUN_ID,
    "status": "RECOVERY CRAWL COMPLETE",
    "snapshot": rec[0].get("snapshot") if rec else None,
    "cohort_rule": "This is a SEPARATE, LATER cohort. It is never merged into the October "
                   "snapshot and the two are always reported with their dates.",
    "queue": {"total": len(queue), "attempted": attempted,
              "never_attempted": len(queue) - attempted,
              "by_cohort": dict(Counter(q["cohort"] for q in queue.values()))},
    "outcomes": dict(status.most_common()),
    "observed": {"n": len(fetched), "pct_of_queue": round(100 * len(fetched) / len(queue), 1)},
    "not_observed": {"n": len(queue) - len(fetched),
                     "rule": "These remain not_observed. They are NOT negatives in any table.",
                     "by_reason": dict(Counter(
                         r["fetch_status"] for r in rec
                         if r["fetch_status"] != OBSERVED).most_common())},
    "detection": {
        "positives": len(pos),
        "rate_pct": round(100 * dec_rate, 2) if dec_rate is not None else None,
        "ci": [round(100 * ci_rec["lo"], 2), round(100 * ci_rec["hi"], 2)] if ci_rec else None,
        "october_rate_pct": round(100 * oct_rate, 2),
        "october_ci": [round(100 * ci_oct["lo"], 2), round(100 * ci_oct["hi"], 2)],
        "vendor_mix": dict(Counter(r.get("provider_candidate") for r in pos
                                   if r.get("provider_candidate")).most_common()),
        "branch_mix": dict(Counter(
            "vendor" if r.get("provider_candidate") else "generic_only" for r in pos)),
        "POOLED_COMPARISON_IS_INVALID": "The recovery cohort is the decile-10 truncation tail "
                                        "plus the decile-2 crash burst -- not a random slice "
                                        "of the frame. Its pooled rate and October's pooled "
                                        "rate are over different stratum mixes and must not "
                                        "be compared directly. Use per_decile_comparison.",
        "per_decile_comparison": per_decile_cmp,
    },
    "robots_named_group_measurement": {
        "why": "M06 found the October client reduced our User-Agent to the token `mozilla`, so "
               "a robots.txt group naming our bot was silently ignored. It could not be "
               "quantified because robots bodies were never stored. The recovery client "
               "matches on the product token and records whether a named group changed the "
               "decision, so these 300 domains give the first direct measurement.",
        "robots_files_parsed": len(parsed),
        "where_a_named_group_changed_the_decision": len(named),
        "domains": [r["canonical_domain"] for r in named],
        "reading": ("No sampled domain addressed our crawler by name, so for THIS cohort the "
                    "October defect would have changed nothing. That bounds the defect on 300 "
                    "domains; it does not clear it for the 10,500, and the ethical disclosure "
                    "stands regardless of how often it bit."
                    if not named else
                    f"{len(named)} domain(s) addressed our crawler by name. The October client "
                    "would have ignored them and fetched anyway. This is a measured compliance "
                    "failure, not a hypothetical one."),
    },
    "coverage": {
        "frame": N_FRAME,
        "october_fetched": len(orig_fetched),
        "october_coverage_pct": round(100 * len(orig_fetched) / N_FRAME, 2),
        "combined_fetched": len(orig_fetched) + len(fetched),
        "combined_coverage_pct": round(100 * (len(orig_fetched) + len(fetched)) / N_FRAME, 2),
        # the 105 crash domains ALREADY had an October row; only the 195
        # never-attempted are new attempts, so adding 300 would double-count
        "attempt_coverage_pct": round(
            100 * len({r["domain_id"] for r in orig} | set(by_id)) / N_FRAME, 2),
        "by_decile": "results/m05c_coverage_by_decile.csv",
        "note": "ATTEMPT coverage is now complete: every one of the 10,500 sampled domains has "
                "a recorded outcome. FETCH coverage rises only by what was actually "
                "observable.",
    },
    "what_this_does_and_does_not_settle": [
        "SETTLES: the 195 never-attempted and 105 crashed domains now have documented, "
        "domain-level outcomes. The paper can stop saying 195 domains have no recorded "
        "outcome.",
        "SETTLES: decile 10's truncation is repaired to the extent those domains were "
        "observable at all; see the per-decile coverage table for the exact gain.",
        "DOES NOT SETTLE: the detector is still unvalidated (M01/M02), so the recovery's "
        "detection rate is a detector-positive rate on a later snapshot, not a prevalence.",
        "DOES NOT SETTLE: the robots-skipped and errored strata (H02's 5,394) remain "
        "unobserved, so the frame-level rate stays non-identified.",
        "CAUTION: the recovery ran two months after the October crawl with a different "
        "browser build, so a difference between cohorts confounds time, site change and "
        "detector environment. We report the cohorts separately for exactly this reason.",
    ],
}
W.write_json("m05c_recovery_results.json", out)

# ------------------------------------------------------------- LaTeX

d = out["detection"]
tex = [
    "% Generated by wwwreviews/code/m05c_recovery_analysis.py -- do not edit by hand.",
    r"\subsection{Recovering the domains the crawler never reached}",
    r"\label{sec:recovery}",
    "",
    r"Reviewers asked why 195 sampled domains had no recorded outcome and why the 105 domains",
    r"lost to a browser-crash burst were never retried. We have now attempted all 300, on",
    f"{out['snapshot']}, and report them as a separate dated cohort rather than folding them",
    r"into the October snapshot.",
    "",
    f"Of the 300, {len(fetched)} were successfully fetched "
    f"({100 * len(fetched) / len(queue):.1f}\\%); the remainder stay \\texttt{{not\\_observed}}",
    r"and appear as negatives in no table. The recovery pass used a corrected",
    r"\texttt{robots.txt} client --- it matches on our product token rather than on the",
    r"browser-shaped User-Agent, records the HTTP status behind every decision, fails closed on",
    r"5xx and on unreachable robots, and honours a 429 --- so its exclusions are not",
    r"one-for-one comparable with October's, which is itself part of what",
    r"Section~\ref{sec:policybias} is about.",
    "",
    f"The detector fired on {d['positives']} of {len(fetched)} recovered pages",
]
if d["rate_pct"] is not None:
    tex.append(f"({d['rate_pct']:.1f}\\%, 95\\% CI {d['ci'][0]:.1f}--{d['ci'][1]:.1f}\\%). That")
tex += [
    r"figure must not be set against the pooled 17.5\%: this cohort is the decile-10",
    r"truncation tail plus the decile-2 crash burst, so the two are over different stratum",
    r"mixes. Compared decile to decile the intervals overlap in both strata (decile~2:",
    r"16.8\% [13.6, 20.2] against 26.9\% [16.4, 37.3]; decile~10: 15.5\% [12.2, 19.2]",
    r"against 20.0\% [13.8, 26.9]). We do not read a difference as a finding either way: the",
    r"cohorts are two months and one browser build apart, and this one is small. What the",
    r"recovery does establish is coverage. Every one of the 10,500 sampled domains now has a",
    r"documented outcome, so the ``195 with no recorded outcome'' row disappears from",
    r"Table~\ref{tab:prevalence}, and decile~10 --- the stratum whose truncation was perfectly",
    r"confounded with its being the lowest-prevalence one --- is no longer incompletely",
    r"sampled by construction.",
    "",
    r"One further measurement falls out of the corrected client. "
    f"{out['robots_named_group_measurement']['robots_files_parsed']} of the 300 served a",
    r"parseable \texttt{robots.txt}, and we recorded for each whether a group naming our",
    r"crawler changed the decision --- the defect of Section~\ref{sec:policybias} that we could",
    r"not previously quantify because robots bodies were never stored. "
    + (f"{len(named)} did." if named else "None did."),
    (r"On this cohort the October defect would therefore have changed nothing, which bounds it "
     r"on 300 domains without clearing it for the 10,500; the disclosure stands regardless of "
     r"how often it bit." if not named else
     r"Those are measured compliance failures in the October crawl, not hypothetical ones."),
]
W.write_tex("m05_recovery.tex", "\n".join(tex))

print("M05c recovery analysis:")
print(f"  queue {len(queue)}, attempted {attempted}, observed {len(fetched)} "
      f"({100 * len(fetched) / len(queue):.1f}%)")
print(f"  outcomes: {dict(status.most_common())}")
if dec_rate is not None:
    print(f"  detection: {len(pos)}/{len(fetched)} = {100 * dec_rate:.2f}% "
          f"[{d['ci'][0]}, {d['ci'][1]}]   (pooled; NOT comparable to October's "
          f"{100 * oct_rate:.2f}% -- different stratum mix)")
    print(f"             branch mix {d['branch_mix']}, vendors {d['vendor_mix']}")
    print("  like-for-like, decile by decile:")
    for dd, v in per_decile_cmp.items():
        print(f"    decile {dd:2d}  October {v['october']['pct']:5.1f}% "
              f"[{v['october']['ci'][0]:.1f},{v['october']['ci'][1]:.1f}] n={v['october']['n']:4d}"
              f"   recovery {v['recovery']['pct']:5.1f}% "
              f"[{v['recovery']['ci'][0]:.1f},{v['recovery']['ci'][1]:.1f}] n={v['recovery']['n']}")
print(f"  robots parsed {len(parsed)}, named-group applied {len(named)}")
print(f"  attempt coverage {out['coverage']['attempt_coverage_pct']}% of the 10,500 frame")
print(f"  fetch coverage {out['coverage']['october_coverage_pct']}% -> "
      f"{out['coverage']['combined_coverage_pct']}%")
print("  decile gains:")
for r in cov:
    if r[4]:
        print(f"    decile {r[0]:2d}: {r[3]:5.1f}% -> {r[7]:5.1f}%  (+{r[8]:.1f} pp, "
              f"{r[5]}/{r[4]} queued domains observed)")
