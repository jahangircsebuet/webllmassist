"""E09 [P1] -- Fix the expanded-registry denominators.

Reviewers: bXTg / Vm2q (fingerprint and evidence validity); independent audit.

The submitted paper reports some vendor numbers over the original 20-vendor
dictionary, some over the full 32-vendor registry, and some over the 12-vendor
post-hoc extension, using the same words ("vendors", "detected", "sites") for
all three. This script separates them, verifies the overlap and multiple-vendor
arithmetic, and derives the 854/4,806 figure the extended rescan implies -- as
a clearly-labelled alternative detector, not a revised headline.

Outputs
  results/e09_registry_reconciliation.json
  results/e09_reclassified_domains.csv    the 15 domains, with what matched
  tex/e09_registry_tables.tex             original / extended / combined, split
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402
from rules_data import (EXTENDED_VENDOR_FINGERPRINTS,  # noqa: E402
                        VENDOR_HOST_FINGERPRINTS)

registry, meth = W.vendor_registry()
rows = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
fetched = [r for r in rows if r["fetch_status"] == "ok"]

ORIG = set(VENDOR_HOST_FINGERPRINTS.values())
EXT = set(EXTENDED_VENDOR_FINGERPRINTS.values())

# ---------------------------------------------------- dictionary overlap

assert ORIG.isdisjoint(EXT), ORIG & EXT
assert ORIG | EXT == set(registry), (ORIG | EXT) ^ set(registry)

# Would the ORIGINAL detector have caught any extended hostname by its
# unanchored substring test? If so that vendor is not genuinely "new".
shadowed = {}
for host in EXTENDED_VENDOR_FINGERPRINTS:
    for fp, vendor in VENDOR_HOST_FINGERPRINTS.items():
        if fp in host:
            shadowed[host] = vendor

# ------------------------------------------------- per-dictionary counts

orig_hits = Counter(r["provider_candidate"] for r in fetched if r.get("provider_candidate"))
orig_detected = set(orig_hits)
orig_sites = sum(orig_hits.values())

ext_hits, ext_hosts, ext_domains = Counter(), defaultdict(set), defaultdict(set)
dom_to_ext_vendors = defaultdict(set)
for r in fetched:
    hosts = set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or []))
    for h in hosts:
        v = EXTENDED_VENDOR_FINGERPRINTS.get(h)
        if v:
            ext_hits[v] += 1
            ext_hosts[v].add(h)
            ext_domains[v].add(r["domain_id"])
            dom_to_ext_vendors[r["domain_id"]].add(v)
ext_detected = set(ext_hits)
ext_unique_domains = set(dom_to_ext_vendors)

by_id = {r["domain_id"]: r for r in fetched}
reclassified = sorted(d for d in ext_unique_domains if not by_id[d].get("widget_present"))
already_pos = sorted(ext_unique_domains - set(reclassified))

# domains carrying BOTH an original-dictionary attribution and an extended match
both_dicts = sorted(d for d in already_pos if by_id[d].get("provider_candidate"))
generic_plus_ext = sorted(d for d in already_pos if not by_id[d].get("provider_candidate"))
multi_ext = {d: sorted(v) for d, v in dom_to_ext_vendors.items() if len(v) > 1}

N_FETCH = len(fetched)
N_POS = sum(1 for r in fetched if r.get("widget_present"))
N_POS_EXT = N_POS + len(reclassified)

# ----------------------------------------------- evidence-level splits

def level_split(vendors, hits):
    vend_by_level = Counter(registry[v]["evidence_level"] for v in vendors)
    det_by_level = Counter(registry[v]["evidence_level"] for v in vendors if hits.get(v))
    sites_by_level = Counter()
    for v in vendors:
        if hits.get(v):
            sites_by_level[registry[v]["evidence_level"]] += hits[v]
    return vend_by_level, det_by_level, sites_by_level


o_vend, o_det, o_sites = level_split(ORIG, orig_hits)
e_vend, e_det, e_sites = level_split(EXT, ext_hits)
c_vend, c_det, c_sites = level_split(ORIG | EXT, {**orig_hits, **ext_hits})

# Reclassified domains, by the evidence level of the extended vendor that
# reclassified them (a domain matching two extended vendors is counted once,
# under the stronger level, and the tie is recorded).
LEVEL_RANK = {"A": 0, "C": 1, "D": 2, "F": 3, "G": 4}
recl_level = Counter()
recl_rows = []
for d in reclassified:
    vs = sorted(dom_to_ext_vendors[d], key=lambda v: LEVEL_RANK[registry[v]["evidence_level"]])
    lvl = registry[vs[0]]["evidence_level"]
    recl_level[lvl] += 1
    r = by_id[d]
    matched = sorted(h for h in set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or []))
                     if h in EXTENDED_VENDOR_FINGERPRINTS)
    recl_rows.append([d, r["canonical_domain"], r["tranco_rank"], r["popularity_decile"],
                      ";".join(vs), lvl, ";".join(matched),
                      "yes" if len(vs) > 1 else ""])

W.write_csv("e09_reclassified_domains.csv",
            ["domain_id", "canonical_domain", "tranco_rank", "popularity_decile",
             "extended_vendors_matched", "strongest_disclosure_level", "matching_hosts",
             "multi_vendor"],
            sorted(recl_rows, key=lambda x: x[2]))

# ----------------------------------------------------- rate comparison

ci_orig = W.rate_ci(N_POS, N_FETCH)
ci_ext = W.rate_ci(N_POS_EXT, N_FETCH)

out = {
    "run_id": W.RUN_ID,
    "registry_methodology": meth,
    "dictionaries": {
        "original_20": {"vendors": len(ORIG), "detected": len(orig_detected),
                        "undetected": sorted(ORIG - orig_detected),
                        "sites": orig_sites,
                        "in_the_pipeline_that_produced_the_headline": True},
        "extended_12": {"vendors": len(EXT), "detected": len(ext_detected),
                        "undetected": sorted(EXT - ext_detected),
                        "hostname_hits": sum(ext_hits.values()),
                        "distinct_hostnames_matched": len(set().union(*ext_hosts.values())),
                        "distinct_domains": len(ext_unique_domains),
                        "in_the_pipeline_that_produced_the_headline": False,
                        "method": "offline rescan of stored script_hosts/iframe_hosts; no new "
                                  "crawling; EXACT hostname equality, not the substring test "
                                  "the live detector uses"},
        "combined_32": {"vendors": len(ORIG | EXT), "detected": len(orig_detected | ext_detected)},
        "disjoint": True,
        "extended_hostnames_already_matchable_by_the_original_substring_rule": shadowed or None,
    },
    "arithmetic_checks": {
        "20 + 12 == 32": len(ORIG) + len(EXT) == len(registry),
        "13 original detected": len(orig_detected) == 13,
        "8 extended detected": len(ext_detected) == 8,
        "13 + 8 == 21 vendors detected in total (NOT 13 of 32)": len(orig_detected | ext_detected),
        "39 hostname hits on 27 domains": (sum(ext_hits.values()), len(ext_unique_domains)),
        "15 reclassified negatives": len(reclassified),
        "839 + 15 == 854": N_POS + len(reclassified) == 854,
    },
    "multiple_vendor_handling": {
        "extended_domains_matching_more_than_one_extended_vendor": multi_ext,
        "why_hits_exceed_domains": "A domain can carry several regional hostnames for the same "
                                   "vendor (Zoho SalesIQ ships 10), so 39 hostname hits fall on "
                                   "27 distinct domains. The submitted Table 13's 'Hits' column "
                                   "is hostname-level and its 'Domains' column is domain-level; "
                                   "neither sums to the other and the caption now says so.",
        "domains_with_an_original_attribution_AND_an_extended_match": both_dicts,
        "domains_generic_only_plus_extended_match": generic_plus_ext,
        "note": "The 12 already-positive domains are NOT double-counted in the 854 figure: only "
                "the 15 previously-negative ones are added.",
    },
    "evidence_level_by_dictionary": {
        "original_20": {"vendors": dict(o_vend), "detected": dict(o_det), "sites": dict(o_sites)},
        "extended_12": {"vendors": dict(e_vend), "detected": dict(e_det),
                        "hostname_hits": dict(e_sites)},
        "combined_32": {"vendors": dict(c_vend), "detected": dict(c_det)},
        "warning": "The submitted Table 12 reports 32 registry vendors against 278 SITES. Those "
                   "278 sites come from the original 20 only -- the extended 12 contributed no "
                   "site to the headline estimate. Mixing a 32-vendor numerator with a "
                   "20-vendor site count in one table is the denominator error this task fixes.",
    },
    "rates": {
        "original_pipeline": {"k": N_POS, "n": N_FETCH, "pct": round(100 * N_POS / N_FETCH, 2),
                              "ci": ci_orig, "label": "headline (estimand E1)"},
        "with_extended_rescan": {"k": N_POS_EXT, "n": N_FETCH,
                                 "pct": round(100 * N_POS_EXT / N_FETCH, 2), "ci": ci_ext,
                                 "label": "ALTERNATIVE detector, post-hoc; reported as a "
                                          "sensitivity analysis, never as the headline"},
        "absolute_difference_pp": round(100 * (N_POS_EXT - N_POS) / N_FETCH, 2),
        "interpretation": "Adding 12 independently-documented vendor fingerprints to an "
                          "already-collected corpus moves the rate by "
                          f"{100 * (N_POS_EXT - N_POS) / N_FETCH:.2f} pp. That is a measurement "
                          "of dictionary incompleteness, not of the web: a curated hostname "
                          "dictionary of any size has unbounded false-negative exposure to "
                          "self-hosted and bespoke widgets, which is why we do not present "
                          "854/4,806 as a better estimate than 839/4,806.",
    },
}
W.write_json("e09_registry_reconciliation.json", out)

# ----------------------------------------------------------- LaTeX

def esc(s):
    return str(s).replace("_", r"\_").replace("&", r"\&").replace("%", r"\%")


LVL_DESC = {"A": "names a specific model family", "C": "generic generative-AI claim",
            "D": "AI-adjacent, non-committal", "F": "explicitly no AI claim",
            "G": "no public evidence found"}

lines = [
    "% Generated by wwwreviews/code/e09_registry_denominators.py -- do not edit by hand.",
    "% Replaces the submitted Tables 9, 12 and 13 with three tables whose denominators",
    "% cannot be conflated.",
    "",
    r"\begin{table*}[t]", r"\centering",
    r"\caption{Disclosure evidence level, reported separately for the three vendor sets the "
    r"submitted paper conflated. Only the original 20-vendor dictionary ran inside the crawl, "
    r"so only its column has a site count that belongs in the prevalence estimate; the extended "
    r"12 were matched offline against already-stored hostnames and contributed no site to the "
    r"headline. ``Hits'' for the extended set is hostname-level and exceeds its domain count "
    r"because one vendor can ship many regional hostnames.}",
    r"\label{tab:evidencesplit}", r"\footnotesize",
    r"\begin{tabular}{@{}llrrrrrrrr@{}}",
    r"\toprule",
    r" & & \multicolumn{3}{c}{Original 20 (in-crawl)} & \multicolumn{3}{c}{Extended 12 "
    r"(offline rescan)} & \multicolumn{2}{c}{Combined 32} \\",
    r"\cmidrule(lr){3-5}\cmidrule(lr){6-8}\cmidrule(lr){9-10}",
    r"Level & Meaning & Vend. & Det. & Sites & Vend. & Det. & Hits & Vend. & Det. \\",
    r"\midrule",
]
for lvl in ("A", "C", "D", "F", "G"):
    if not (o_vend.get(lvl) or e_vend.get(lvl)):
        continue
    lines.append(
        f"{lvl} & {LVL_DESC[lvl]} & {o_vend.get(lvl, 0)} & {o_det.get(lvl, 0)} & "
        f"{o_sites.get(lvl, 0)} & {e_vend.get(lvl, 0)} & {e_det.get(lvl, 0)} & "
        f"{e_sites.get(lvl, 0)} & {c_vend.get(lvl, 0)} & {c_det.get(lvl, 0)} \\\\")
lines += [
    r"\midrule",
    f"All & -- & {len(ORIG)} & {len(orig_detected)} & {orig_sites} & {len(EXT)} & "
    f"{len(ext_detected)} & {sum(ext_hits.values())} & {len(registry)} & "
    f"{len(orig_detected | ext_detected)} \\\\",
    r"\bottomrule", r"\end{tabular}",
    r"\\[2pt]{\footnotesize The submitted Table~12 paired the 32-vendor column with the "
    r"20-vendor site count (278), which is the denominator error corrected here. 21 distinct "
    r"vendors are detected across both dictionaries, not 13 of 32.}",
    r"\end{table*}", "",
    r"\begin{table}[t]", r"\centering",
    r"\caption{What the post-hoc 12-vendor rescan changes, as a sensitivity analysis rather than "
    r"a revised headline. The 27 domains carrying an extended-dictionary hostname split into 12 "
    r"the main pipeline already called positive and 15 it called negative; only the 15 move the "
    r"rate. We do not adopt 854/4,806: it measures our dictionary's incompleteness, and a "
    r"hostname dictionary of any size stays blind to self-hosted assistants.}",
    r"\label{tab:registrysensitivity}", r"\footnotesize",
    r"\begin{tabular}{@{}lrr@{}}", r"\toprule",
    r"Detector configuration & Positives & \% of 4,806 [95\% CI] \\", r"\midrule",
    f"Original 20-vendor dictionary (headline, E1) & {N_POS} & "
    f"{100 * ci_orig['mean']:.1f} [{100 * ci_orig['lo']:.1f}, {100 * ci_orig['hi']:.1f}] \\\\",
    f"\\quad + extended 12-vendor rescan & {N_POS_EXT} & "
    f"{100 * ci_ext['mean']:.1f} [{100 * ci_ext['lo']:.1f}, {100 * ci_ext['hi']:.1f}] \\\\",
    r"\midrule",
    f"Extended-dictionary hostname hits & {sum(ext_hits.values())} & on "
    f"{len(ext_unique_domains)} distinct domains \\\\",
    f"\\quad already positive (not re-counted) & {len(already_pos)} & "
    f"{len(both_dicts)} vendor-attributed, {len(generic_plus_ext)} generic-only \\\\",
    f"\\quad newly reclassified & {len(reclassified)} & "
    + ", ".join(f"{v} at level {k}" for k, v in sorted(recl_level.items())) + r" \\",
    r"\bottomrule", r"\end{tabular}", r"\end{table}",
]
W.write_tex("e09_registry_tables.tex", "\n".join(lines))

print(f"E09 registry reconciliation:")
print(f"  dictionaries disjoint: 20 + 12 = {len(registry)}; "
      f"extended hostnames shadowed by the original substring rule: {shadowed or 'none'}")
print(f"  detected: {len(orig_detected)} of 20 original, {len(ext_detected)} of 12 extended, "
      f"{len(orig_detected | ext_detected)} distinct vendors overall")
print(f"  extended rescan: {sum(ext_hits.values())} hostname hits / "
      f"{len(set().union(*ext_hosts.values()))} hostnames / {len(ext_unique_domains)} domains")
print(f"    already positive {len(already_pos)} ({len(both_dicts)} vendor + "
      f"{len(generic_plus_ext)} generic-only), reclassified {len(reclassified)}")
print(f"    multi-extended-vendor domains: {multi_ext or 'none'}")
print(f"  rate: {N_POS}/{N_FETCH} = {100 * N_POS / N_FETCH:.2f}%  ->  "
      f"{N_POS_EXT}/{N_FETCH} = {100 * N_POS_EXT / N_FETCH:.2f}%  "
      f"(+{100 * (N_POS_EXT - N_POS) / N_FETCH:.2f} pp)")
print(f"  reclassified by disclosure level: {dict(recl_level)}")
assert N_POS_EXT == 854, N_POS_EXT
print("  854/4,806 reproduced")
