"""Combined-run analysis added in response to peer review: reproduces this
paper's headline Table 1/2 numbers (10,500 domains, pilot+extension merged)
end-to-end from raw crawl output, closing the reproducibility gap flagged
by review -- 03_analyze.py only ever covered the original 3,000-domain
pilot. Applies the dedup rule disclosed in the paper's Experimental Setup
section: prefer an "ok" fetch_status over error/skip when a domain_id is
duplicated. We verified which tie-break direction reproduces the paper's
reported 839/4,806 figure for the 2 known ok/ok-disagreeing duplicates
(joueclub.fr, vibe.co): first-ok-wins gives 839, last-ok-wins gives 837 --
so the original ad hoc deduplication kept the FIRST "ok" row encountered,
not the last as an earlier draft of this paper's text stated; corrected
here and in the paper's Experimental Setup disclosure.
"""
import json
import sys
sys.path.insert(0, "../common")
from llm_client import bootstrap_ci  # noqa: E402

with open("output/widgets.jsonl", encoding="utf-8") as f:
    rows = [json.loads(l) for l in f]
with open("output/widgets_extended.jsonl", encoding="utf-8") as f:
    rows += [json.loads(l) for l in f]
with open("data/vendor_evidence.json", encoding="utf-8") as f:
    vendor_evidence = json.load(f)
vendor_evidence.pop("_methodology", None)

by_domain = {}
for r in rows:
    d = r["domain_id"]
    if r["fetch_status"] != "ok":
        by_domain.setdefault(d, r)
        continue
    existing = by_domain.get(d)
    if existing is None or existing["fetch_status"] != "ok":
        by_domain[d] = r  # first "ok" row wins over any non-ok duplicate
    # else: an "ok" row is already stored for this domain -- keep it (first-ok-wins)
rows = list(by_domain.values())

n = len(rows)
fetched = [r for r in rows if r["fetch_status"] == "ok"]
skipped_robots = [r for r in rows if r["fetch_status"] == "skipped_robots_disallow"]
errored = [r for r in rows if r["fetch_status"] not in ("ok", "skipped_robots_disallow")]

widget_flags = [1 if r.get("widget_present") else 0 for r in fetched]
ci = bootstrap_ci(widget_flags)

providers = {}
for r in fetched:
    p = r.get("provider_candidate")
    if p:
        providers[p] = providers.get(p, 0) + 1

evidence_level_counts = {"A": 0, "C": 0, "D": 0, "F": 0, "G": 0, "E_generic_only": 0, "F_no_signal": 0}
for r in fetched:
    p = r.get("provider_candidate")
    if p and p in vendor_evidence:
        lvl = vendor_evidence[p]["evidence_level"]
        evidence_level_counts[lvl] = evidence_level_counts.get(lvl, 0) + 1
    elif r.get("widget_present"):
        evidence_level_counts["E_generic_only"] += 1
    else:
        evidence_level_counts["F_no_signal"] += 1

n_fetched = len(fetched)
evidence_level_rate = {
    k: bootstrap_ci([1] * v + [0] * (n_fetched - v)) if n_fetched else {"mean": None}
    for k, v in evidence_level_counts.items()
}

by_decile = {}
for r in fetched:
    d = r["popularity_decile"]
    by_decile.setdefault(d, []).append(1 if r.get("widget_present") else 0)
decile_table = {d: bootstrap_ci(v) for d, v in sorted(by_decile.items())}

summary = {
    "candidate_domains": n,
    "fetched_ok": len(fetched),
    "skipped_robots_disallow": len(skipped_robots),
    "errored": len(errored),
    "chat_widget_prevalence_among_fetched": ci,
    "provider_fingerprint_hits": providers,
    "evidence_level_counts_among_fetched": evidence_level_counts,
    "evidence_level_rate_among_fetched": evidence_level_rate,
    "prevalence_by_popularity_decile": decile_table,
}

with open("output/summary_combined.json", "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)

print(f"candidate_domains={n} fetched_ok={len(fetched)} skipped_robots={len(skipped_robots)} errored={len(errored)}")
print(f"prevalence: {ci['mean']*100:.1f}% [{ci['lo']*100:.1f}, {ci['hi']*100:.1f}]")
print("by decile:", {d: round(v['mean']*100, 1) for d, v in decile_table.items()})
