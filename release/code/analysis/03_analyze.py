import json
import sys
sys.path.insert(0, "../common")
from llm_client import bootstrap_ci  # noqa: E402

with open("output/widgets.jsonl", encoding="utf-8") as f:
    rows = [json.loads(l) for l in f]
with open("data/vendor_evidence.json", encoding="utf-8") as f:
    vendor_evidence = json.load(f)
vendor_evidence.pop("_methodology", None)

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

# Join each detected vendor to its researched evidence level (§ Method:
# Evidence Hierarchy). This is vendor-level, not site-level, evidence -- see
# the caveat in data/vendor_evidence.json and the paper's Limitations.
evidence_level_counts = {"A": 0, "C": 0, "D": 0, "F": 0, "G": 0, "E_generic_only": 0, "F_no_signal": 0}
for r in fetched:
    p = r.get("provider_candidate")
    if p and p in vendor_evidence:
        lvl = vendor_evidence[p]["evidence_level"]
        evidence_level_counts[lvl] = evidence_level_counts.get(lvl, 0) + 1
    elif r.get("widget_present"):
        evidence_level_counts["E_generic_only"] += 1  # generic selector hit, no vendor match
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
    "note": "chat_widget_prevalence_among_fetched is ANY detected widget (vendor-matched "
            "or generic-selector). evidence_level_counts breaks that down using the "
            "vendor-level generative-AI disclosure registry (data/vendor_evidence.json) -- "
            "but a vendor's Level A/C disclosure describes that VENDOR's current flagship "
            "product, not confirmed proof that THIS SITE's specific embed is running the "
            "generative-AI-enabled tier/version. See paper Limitations.",
    "provider_fingerprint_hits": providers,
    "evidence_level_counts_among_fetched": evidence_level_counts,
    "evidence_level_rate_among_fetched": evidence_level_rate,
    "prevalence_by_popularity_decile": decile_table,
}

with open("output/summary.json", "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)

print(json.dumps(summary, indent=2))
