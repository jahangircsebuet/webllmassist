"""E01 [P0] -- Reproduce the submitted baseline and audit every reported count.

Reviewers: bXTg, Vm2q, dTak (consistency/reproducibility); EEEn (reliability).

Recomputes every number in submitted Tables 1-14 and the abstract directly
from the immutable crawl records, and compares each against the value printed
in the submitted manuscript. Nothing here rewrites a raw record.

Outputs
  results/e01_baseline_reconciliation.csv  one row per checked quantity
  results/e01_recomputed_tables.json       the recomputed tables in full
  results/e01_table_label_map.csv          plan/PDF table number -> source label

Run: python3 wwwreviews/code/e01_reproduce_baseline.py   (cwd = 04_webllmassist)
"""
from __future__ import annotations

import json
import os
import statistics
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

CHECKS = []  # (check_id, table, quantity, denominator, submitted, recomputed, status, note)


def check(cid, table, quantity, denom, submitted, recomputed, note="", tol=0.0):
    if submitted is None:
        status = "NEW"
    elif isinstance(submitted, float) or isinstance(recomputed, float):
        try:
            status = "MATCH" if abs(float(submitted) - float(recomputed)) <= tol else "MISMATCH"
        except (TypeError, ValueError):
            status = "MISMATCH"
    else:
        status = "MATCH" if submitted == recomputed else "MISMATCH"
    CHECKS.append((cid, table, quantity, denom, submitted, recomputed, status, note))
    return status


# ------------------------------------------------------------------ load

man = W.manifest("combined")
raw = W.crawl_rows("combined")
rows = W.dedup(raw, "first_ok_wins")
registry, _meth = W.vendor_registry()

by_id = {r["domain_id"]: r for r in rows}
fetched = [r for r in rows if r["fetch_status"] == "ok"]
skipped = [r for r in rows if r["fetch_status"] == "skipped_robots_disallow"]
errored = [r for r in rows if W.fetch_class(r) == "errored"]
attempted_ids = {r["domain_id"] for r in raw}
never = [m for m in man if m["domain_id"] not in attempted_ids]

TABLES = {}

# ------------------------------------------------- Table 1 / abstract flow

check("E01.1", "T1 prevalence", "candidate domains (manifest rows)", "--", 10500, len(man))
check("E01.2", "T1 prevalence", "attempted (unique domain_id with a crawl row)", "10,500", 10305, len(rows))
check("E01.3", "T1 prevalence", "fetched successfully", "10,500", 4806, len(fetched))
check("E01.4", "T1 prevalence", "skipped (robots.txt disallow)", "10,500", 3412, len(skipped))
check("E01.5", "T1 prevalence", "errored", "10,500", 2087, len(errored))
check("E01.6", "T1 prevalence", "no recorded outcome", "10,500", 195, len(never))
check("E01.7", "T1 prevalence", "IDENTITY 4806+3412+2087+195 == 10500", "--", 10500,
      len(fetched) + len(skipped) + len(errored) + len(never))
check("E01.8", "T1 prevalence", "no-outcome rows all in decile 10", "195", True,
      all(m["popularity_decile"] == 10 for m in never))

pos = [r for r in fetched if r.get("widget_present")]
vendor_pos = [r for r in fetched if W.detection_branch(r) == "vendor"]
generic_pos = [r for r in fetched if W.detection_branch(r) == "generic_only"]
neg = [r for r in fetched if W.detection_branch(r) == "negative"]
check("E01.9", "T1 prevalence", "widget present (of fetched)", "4,806", 839, len(pos))
check("E01.10", "T1 prevalence", "vendor-fingerprint positives", "839", 278, len(vendor_pos))
check("E01.11", "T1 prevalence", "generic-only positives", "839", 561, len(generic_pos))
check("E01.12", "T1 prevalence", "IDENTITY 278+561 == 839", "--", 839, len(vendor_pos) + len(generic_pos))
check("E01.13", "T1 prevalence", "predicted negatives", "4,806", 3967, len(neg))

ci = W.bootstrap_ci([1 if r.get("widget_present") else 0 for r in fetched])
check("E01.14", "T1 prevalence", "prevalence point estimate (%)", "4,806", 17.5,
      round(100 * ci["mean"], 1), tol=0.05)
check("E01.15", "T1 prevalence", "prevalence CI low (%)", "4,806", 16.5, round(100 * ci["lo"], 1), tol=0.05)
check("E01.16", "T1 prevalence", "prevalence CI high (%)", "4,806", 18.5, round(100 * ci["hi"], 1), tol=0.05)

lvl = Counter()
for r in fetched:
    p = r.get("provider_candidate")
    if p and p in registry:
        lvl[registry[p]["evidence_level"]] += 1
    elif r.get("widget_present"):
        lvl["E_generic_only"] += 1
    else:
        lvl["F_no_signal"] += 1
check("E01.17", "T1 prevalence", "Level A rows (of fetched)", "4,806", 224, lvl["A"])
check("E01.18", "T1 prevalence", "Level C rows (of fetched)", "4,806", 54, lvl["C"])
check("E01.19", "T1 prevalence", "Level D/F/G rows (of fetched)", "4,806", 0,
      lvl["D"] + lvl["F"] + lvl["G"])
TABLES["T1_flow"] = {
    "candidates": len(man), "attempted": len(rows), "fetched": len(fetched),
    "skipped_robots": len(skipped), "errored": len(errored), "no_outcome": len(never),
    "positives": len(pos), "vendor": len(vendor_pos), "generic_only": len(generic_pos),
    "negatives": len(neg), "prevalence_ci": ci, "evidence_levels": dict(lvl),
}

# --------------------------------------------------------- Table 2 decile

SUB_T2 = {1: (529, 18.1), 2: (435, 16.8), 3: (487, 20.5), 4: (494, 18.4), 5: (496, 15.7),
          6: (524, 17.4), 7: (511, 17.6), 8: (501, 17.6), 9: (443, 16.3), 10: (386, 15.5)}
t2 = {}
for d in range(1, 11):
    sub = [r for r in fetched if r["popularity_decile"] == d]
    c = W.bootstrap_ci([1 if r.get("widget_present") else 0 for r in sub])
    t2[d] = {"n": len(sub), "pct": round(100 * c["mean"], 1),
             "lo": round(100 * c["lo"], 1), "hi": round(100 * c["hi"], 1)}
    check(f"E01.20.{d}", "T2 decile", f"decile {d} N fetched", "4,806", SUB_T2[d][0], len(sub))
    check(f"E01.21.{d}", "T2 decile", f"decile {d} prevalence (%)", f"{len(sub)}",
          SUB_T2[d][1], t2[d]["pct"], tol=0.05)
TABLES["T2_decile"] = t2

# ------------------------------------------------- Table 3 fetch x decile

SUB_T3 = {1: (529, 299, 222, 0), 2: (435, 323, 292, 0), 3: (487, 334, 229, 0),
          4: (494, 335, 221, 0), 5: (496, 346, 208, 0), 6: (524, 328, 198, 0),
          7: (511, 340, 199, 0), 8: (501, 390, 159, 0), 9: (443, 423, 184, 0),
          10: (386, 294, 175, 195)}
t3 = {}
never_by_dec = Counter(m["popularity_decile"] for m in never)
for d in range(1, 11):
    sub = [r for r in rows if r["popularity_decile"] == d]
    cells = (sum(1 for r in sub if W.fetch_class(r) == "ok"),
             sum(1 for r in sub if W.fetch_class(r) == "skipped_robots_disallow"),
             sum(1 for r in sub if W.fetch_class(r) == "errored"),
             never_by_dec.get(d, 0))
    t3[d] = {"fetched": cells[0], "robots_skip": cells[1], "errored": cells[2],
             "no_outcome": cells[3], "total": sum(cells)}
    for j, name in enumerate(("fetched", "robots_skip", "errored", "no_outcome")):
        check(f"E01.22.{d}.{name}", "T3 fetchxdecile", f"decile {d} {name}", "1,050",
              SUB_T3[d][j], cells[j])
    check(f"E01.23.{d}", "T3 fetchxdecile", f"decile {d} row total", "--", 1050, sum(cells))
TABLES["T3_fetch_x_decile"] = t3

# ----------------------------------------------- Table 4 tranco stratum

SUB_T4 = {1: (1050, 3, 5065, 9992), 2: (1050, 10013, 15080, 19994),
          3: (1050, 20002, 25141, 29998), 4: (1050, 30013, 34890, 39999),
          5: (1050, 40038, 45223, 49994), 6: (1050, 50001, 54687, 59978),
          7: (1050, 60003, 65105, 69986), 8: (1050, 70006, 74877, 79994),
          9: (1050, 80049, 84881, 89997), 10: (1050, 90001, 95071, 99981)}
t4 = {}
for d in range(1, 11):
    ranks = sorted(m["tranco_rank"] for m in man if m["popularity_decile"] == d)
    med = int(statistics.median(ranks))
    t4[d] = {"n": len(ranks), "min": ranks[0], "median": med, "max": ranks[-1]}
    for j, name in enumerate(("n", "min", "median", "max")):
        check(f"E01.24.{d}.{name}", "T4 trancodecile", f"decile {d} {name} rank", "10,500",
              SUB_T4[d][j], t4[d][name])
TABLES["T4_tranco_strata"] = t4

# ------------------------------------------------- Table 5 error types

ERR_LABEL = {
    "error: Error": "Generic navigation error (DNS/TLS/refused)",
    "error: TimeoutError": "Page-load timeout (15s)",
    "error: TargetClosedError": "Browser target crashed",
    "error: permanent_hang_skip_auto": "Permanent hang, auto-skipped",
    "error: hard_watchdog_timeout": "Hard per-domain watchdog (25s)",
    "error: Exception": "Other uncaught exception",
    "error: permanent_hang_skip_manual": "Permanent hang, manually skipped",
}
SUB_T5 = {"Generic navigation error (DNS/TLS/refused)": 1570, "Page-load timeout (15s)": 396,
          "Browser target crashed": 105, "Permanent hang, auto-skipped": 8,
          "Hard per-domain watchdog (25s)": 6, "Other uncaught exception": 1,
          "Permanent hang, manually skipped": 1}
t5 = defaultdict(lambda: defaultdict(int))
for r in errored:
    t5[ERR_LABEL.get(r["fetch_status"], r["fetch_status"])][r["popularity_decile"]] += 1
for label, subtotal in SUB_T5.items():
    got = sum(t5[label].values())
    check(f"E01.25.{label[:18]}", "T5 errortypes", f"{label} total", "2,087", subtotal, got)
check("E01.26", "T5 errortypes", "browser crashes all in decile 2", "105", True,
      set(t5["Browser target crashed"]) == {2})
TABLES["T5_error_types"] = {k: dict(v) for k, v in t5.items()}

# ------------------------------------------------- Table 6 detect method

SUB_T6 = {1: (15, 81), 2: (32, 41), 3: (36, 64), 4: (31, 60), 5: (28, 50),
          6: (38, 53), 7: (37, 53), 8: (21, 67), 9: (20, 52), 10: (20, 40)}
t6 = {}
for d in range(1, 11):
    sub = [r for r in fetched if r["popularity_decile"] == d]
    v = sum(1 for r in sub if W.detection_branch(r) == "vendor")
    g = sum(1 for r in sub if W.detection_branch(r) == "generic_only")
    t6[d] = {"fetched": len(sub), "vendor": v, "generic": g, "any": v + g,
             "vendor_pct_of_any": round(100 * v / (v + g), 1) if v + g else None}
    check(f"E01.27.{d}.vendor", "T6 detmethod", f"decile {d} vendor positives", f"{len(sub)}",
          SUB_T6[d][0], v)
    check(f"E01.27.{d}.generic", "T6 detmethod", f"decile {d} generic-only positives",
          f"{len(sub)}", SUB_T6[d][1], g)
check("E01.28", "T6 detmethod", "vendor share of all positives (%)", "839", 33.1,
      round(100 * len(vendor_pos) / len(pos), 1), tol=0.05)
TABLES["T6_detection_method"] = t6

# --------------------------------------- Tables 7/8 robots replay + recrawl

replay = W.read_jsonl(W.ROBOTS_URLLIB)
prelim = W.read_jsonl(W.ROBOTS_REQUESTS)
recrawl = W.read_jsonl(W.RECRAWL)
rcat = Counter(r["category"] for r in replay)
check("E01.29", "T7 robotsaudit", "replay sample size", "3,412", 300, len(replay))
check("E01.30", "T7 robotsaudit", "waf_401_403", "300", 263, rcat["waf_401_403"])
check("E01.31", "T7 robotsaudit", "genuine_disallow", "300", 21, rcat["genuine_disallow"])
check("E01.32", "T7 robotsaudit", "other_now_allowed", "300", 10, rcat["other_now_allowed"])
check("E01.33", "T7 robotsaudit", "other_4xx_5xx", "300", 6, rcat["other_4xx_5xx"])
check("E01.34", "T7 robotsaudit", "401 responses observed", "300", 0,
      sum(1 for r in replay if r.get("status") == 401))
rc_cat = Counter(r["robots_recheck_category"] for r in recrawl)
rc_ok = [r for r in recrawl if r.get("fetch_status") == "ok"]
check("E01.35", "T8 recrawl", "recrawl rows", "300", 300, len(recrawl))
check("E01.36", "T8 recrawl", "waf_401_403 at re-fetch stage", "300", 262, rc_cat["waf_401_403"])
check("E01.37", "T8 recrawl", "other_now_allowed at re-fetch stage", "300", 11,
      rc_cat["other_now_allowed"])
check("E01.38", "T8 recrawl", "judged fetchable (waf + now_allowed)", "300", 273,
      rc_cat["waf_401_403"] + rc_cat["other_now_allowed"])
check("E01.39", "T8 recrawl", "successfully re-fetched", "273", 266, len(rc_ok))
check("E01.40", "T8 recrawl", "widget positives among re-fetched", "266", 38,
      sum(1 for r in rc_ok if r.get("widget_present")))
TABLES["T7_robots_replay"] = dict(rcat)
TABLES["T8_recrawl"] = {"categories": dict(rc_cat), "refetched": len(rc_ok),
                        "positives": sum(1 for r in rc_ok if r.get("widget_present"))}
TABLES["prelim_requests_audit"] = dict(Counter(r["category"] for r in prelim))

# ----------------------------------------- Tables 9/11 per-vendor counts

SUB_VENDOR = {"HubSpot": 143, "Intercom": 28, "Zendesk": 22, "Freshworks/Freshchat": 16,
              "LiveChat": 15, "Tawk.to": 14, "Gorgias": 14, "LivePerson": 12, "Crisp": 4,
              "Genesys": 3, "Drift": 3, "Ada": 2, "Salesforce (Agentforce/LiveAgent)": 2}
vend = Counter(r["provider_candidate"] for r in vendor_pos)
for v, n in SUB_VENDOR.items():
    check(f"E01.41.{v[:14]}", "T9/T11 vendors", f"{v} sites", "4,806", n, vend.get(v, 0))
check("E01.42", "T9/T11 vendors", "distinct vendors detected", "20 in dictionary", 13, len(vend))
check("E01.43", "T9/T11 vendors", "undetected dictionary vendors", "20", 7,
      len([v for v in W.ORIGINAL_VENDORS if v not in vend]))
check("E01.44", "T11 vendorfull", "all fingerprinted share of fetched (%)", "4,806", 5.78,
      round(100 * len(vendor_pos) / len(fetched), 2), tol=0.005)
TABLES["T9_T11_vendors"] = dict(vend.most_common())

# --------------------------------------------------- Table 10 top hosts

SUB_T10 = [("www.googletagmanager.com", 592), ("connect.facebook.net", 328),
           ("googleads.g.doubleclick.net", 280), ("scripts.clarity.ms", 162),
           ("www.clarity.ms", 154), ("snap.licdn.com", 151), ("www.google.com", 147),
           ("cdn.jsdelivr.net", 142), ("bat.bing.com", 135), ("js.hs-banner.com", 104),
           ("js.hs-analytics.net", 102), ("cdn.cookielaw.org", 99), ("www.gstatic.com", 99),
           ("cdnjs.cloudflare.com", 83), ("js.hubspot.com", 83)]
host_pos = Counter()
for r in pos:
    for h in set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or [])):
        host_pos[h] += 1
for h, n in SUB_T10:
    check(f"E01.45.{h[:20]}", "T10 tophosts", f"{h} pages", "839", n, host_pos.get(h, 0))
host_all = Counter()
for r in fetched:
    for h in set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or [])):
        host_all[h] += 1
check("E01.46", "T10 tophosts", "bzrcdn.openai.com on widget-positive pages", "839", 59,
      host_pos.get("bzrcdn.openai.com", 0))
check("E01.47", "T10 tophosts", "bzrcdn.openai.com on all fetched pages", "4,806", 121,
      host_all.get("bzrcdn.openai.com", 0))
TABLES["T10_top_hosts_positive"] = host_pos.most_common(30)

# ------------------------------------------- Table 12 evidence distribution

by_level_vendors = Counter(v["evidence_level"] for v in registry.values())
check("E01.48", "T12 evidencedist", "registry size", "--", 32, len(registry))
check("E01.49", "T12 evidencedist", "Level A vendors in registry", "32", 17, by_level_vendors["A"])
check("E01.50", "T12 evidencedist", "Level C vendors in registry", "32", 14, by_level_vendors["C"])
check("E01.51", "T12 evidencedist", "Level F vendors in registry", "32", 1, by_level_vendors["F"])
det_by_level = Counter(registry[v]["evidence_level"] for v in vend)
sites_by_level = Counter()
for v, n in vend.items():
    sites_by_level[registry[v]["evidence_level"]] += n
check("E01.52", "T12 evidencedist", "Level A vendors detected", "17", 9, det_by_level["A"])
check("E01.53", "T12 evidencedist", "Level C vendors detected", "14", 4, det_by_level["C"])
check("E01.54", "T12 evidencedist", "Level A sites", "278", 224, sites_by_level["A"])
check("E01.55", "T12 evidencedist", "Level C sites", "278", 54, sites_by_level["C"])
check("E01.56", "T12 evidencedist", "original-20 Level A count", "20", 11,
      sum(1 for v in W.ORIGINAL_VENDORS if registry[v]["evidence_level"] == "A"))
check("E01.57", "T12 evidencedist", "original-20 Level C count", "20", 9,
      sum(1 for v in W.ORIGINAL_VENDORS if registry[v]["evidence_level"] == "C"))
TABLES["T12_evidence_distribution"] = {
    "vendors": dict(by_level_vendors), "detected": dict(det_by_level),
    "sites": dict(sites_by_level)}

# ------------------------------------------------- Table 13 extended rescan

EXTENDED_FINGERPRINTS = {
    "cdn.chatbase.co": "Chatbase", "www.chatbase.co": "Chatbase",
    "cdn.botpress.cloud": "Botpress", "files.bpcontent.cloud": "Botpress",
    "bpcontent.cloud": "Botpress",
    "cdn.voiceflow.com": "Voiceflow", "general-runtime.voiceflow.com": "Voiceflow",
    "runtime-api.voiceflow.com": "Voiceflow",
    "udify.app": "Dify.ai", "sitegpt.ai": "SiteGPT",
    "cdn.customgpt.ai": "CustomGPT.ai", "app.customgpt.ai": "CustomGPT.ai",
    "cdn.reamaze.com": "Re:amaze",
    "static.zohocdn.com": "Zoho SalesIQ", "salesiq.zoho.com": "Zoho SalesIQ",
    "salesiq.zohopublic.com": "Zoho SalesIQ", "salesiq.zohopublic.ca": "Zoho SalesIQ",
    "salesiq.zohopublic.in": "Zoho SalesIQ", "salesiq.zohopublic.eu": "Zoho SalesIQ",
    "salesiq.zohopublic.com.au": "Zoho SalesIQ", "salesiq.zoho.in": "Zoho SalesIQ",
    "forms.zoho.in": "Zoho SalesIQ", "desk.zoho.com": "Zoho SalesIQ",
    "cdn.brevo.com": "Brevo", "plugin.brevo.com": "Brevo",
    "app.chatwoot.com": "Chatwoot", "call.chatra.io": "Chatra",
    "maxnet.widget.helpcrunch.com": "HelpCrunch",
}
SUB_T13 = {"Zoho SalesIQ": (21, 10, 10, 4), "Brevo": (6, 2, 6, 5), "Re:amaze": (3, 1, 3, 2),
           "Chatbase": (2, 1, 2, 0), "Chatwoot": (2, 1, 2, 0), "Botpress": (2, 2, 1, 1),
           "Chatra": (2, 1, 2, 2), "HelpCrunch": (1, 1, 1, 1)}
ext_hits, ext_hosts, ext_domains, ext_reclass = Counter(), defaultdict(set), defaultdict(set), defaultdict(set)
for r in fetched:
    hosts = set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or []))
    for h in hosts:
        v = EXTENDED_FINGERPRINTS.get(h)
        if v:
            ext_hits[v] += 1
            ext_hosts[v].add(h)
            ext_domains[v].add(r["domain_id"])
            if not r.get("widget_present"):
                ext_reclass[v].add(r["domain_id"])
for v, (hits, hosts_n, doms, rec) in SUB_T13.items():
    check(f"E01.58.{v[:12]}.hits", "T13 rescan", f"{v} hostname hits", "4,806", hits, ext_hits[v])
    check(f"E01.58.{v[:12]}.hosts", "T13 rescan", f"{v} distinct hosts", "--", hosts_n, len(ext_hosts[v]))
    check(f"E01.58.{v[:12]}.doms", "T13 rescan", f"{v} distinct domains", "4,806", doms, len(ext_domains[v]))
    check(f"E01.58.{v[:12]}.rec", "T13 rescan", f"{v} reclassified negatives", "3,967", rec, len(ext_reclass[v]))
all_ext_domains = set().union(*ext_domains.values()) if ext_domains else set()
all_ext_reclass = set().union(*ext_reclass.values()) if ext_reclass else set()
check("E01.59", "T13 rescan", "total hostname hits", "4,806", 39, sum(ext_hits.values()))
check("E01.60", "T13 rescan", "distinct matching hostnames", "--", 19,
      len(set().union(*ext_hosts.values())) if ext_hosts else 0)
check("E01.61", "T13 rescan", "distinct domains with an extended hit", "4,806", 27, len(all_ext_domains))
check("E01.62", "T13 rescan", "unique reclassified negatives", "3,967", 15, len(all_ext_reclass))
check("E01.63", "T13 rescan", "extended vendors with >=1 hit", "12", 8, len(ext_hits))
TABLES["T13_extended_rescan"] = {
    v: {"hits": ext_hits[v], "hosts": sorted(ext_hosts[v]), "domains": len(ext_domains[v]),
        "reclass": len(ext_reclass[v])} for v in sorted(ext_hits, key=lambda x: -ext_hits[x])}
TABLES["T13_reclassified_domain_ids"] = sorted(all_ext_reclass)

# ------------------------------------------- Table 14 duplicate agreement

dup_ids = [d for d, c in Counter(r["domain_id"] for r in raw).items() if c > 1]
check("E01.64", "T14 dupagree", "duplicated domains", "10,305", 928, len(dup_ids))
groups = defaultdict(list)
for r in raw:
    if r["domain_id"] in set(dup_ids):
        groups[r["domain_id"]].append(r)
agree_status = sum(1 for g in groups.values() if len({x["fetch_status"] for x in g}) == 1)
agree_both = sum(1 for g in groups.values()
                 if len({x["fetch_status"] for x in g}) == 1
                 and len({bool(x.get("widget_present")) for x in g}) == 1)
check("E01.65", "T14 dupagree", "identical fetch_status on all rows", "928", 903, agree_status)
check("E01.66", "T14 dupagree", "identical status AND widget_present", "928", 901, agree_both)
okok_differ = [d for d, g in groups.items()
               if all(x["fetch_status"] == "ok" for x in g)
               and len({bool(x.get("widget_present")) for x in g}) > 1]
check("E01.67", "T14 dupagree", "ok/ok rows disagreeing on widget_present", "928", 2, len(okok_differ))
TABLES["T14_duplicate_agreement"] = {
    "duplicated_domains": len(dup_ids), "agree_status": agree_status,
    "agree_status_and_widget": agree_both, "okok_widget_disagree": sorted(okok_differ)}

# --------------------------------------- dedup-policy sensitivity (E01 note)

policy_pos = {}
for p in ("first_ok_wins", "last_ok_wins", "first_row_wins", "last_row_wins"):
    rr = W.dedup(raw, p)
    ff = [r for r in rr if r["fetch_status"] == "ok"]
    policy_pos[p] = {"fetched": len(ff), "positives": sum(1 for r in ff if r.get("widget_present"))}
check("E01.68", "dedup policy", "first_ok_wins positives (paper's policy)", "4,806", 839,
      policy_pos["first_ok_wins"]["positives"])
check("E01.69", "dedup policy", "last_ok_wins positives", "4,806", 837,
      policy_pos["last_ok_wins"]["positives"])
TABLES["dedup_policy_sensitivity"] = policy_pos

# ------------------------------------------------------------ table map

LABEL_MAP = [
    ("1", "tab:prevalence", "table", "Chat-widget prevalence / cohort flow"),
    ("2", "tab:decile", "table", "Prevalence by popularity decile"),
    ("3", "tab:fetchxdecile", "table", "Fetch outcome x decile"),
    ("4", "tab:trancodecile", "table", "Stratification sanity check"),
    ("5", "tab:errortypes", "table*", "Error types x decile"),
    ("6", "tab:detmethod", "table", "Detection method x decile"),
    ("7", "tab:robotsaudit", "table*", "robots.txt replay audit (263/21/10/6)"),
    ("8", "tab:recrawl", "table*", "Corrected re-fetch (262/11, 266, 38)"),
    ("9", "tab:vendors", "table", "Detected vendors + evidence level"),
    ("10", "tab:tophosts", "table*", "Top hostnames on widget-positive pages"),
    ("11", "tab:vendorfull", "table*", "Full per-vendor hit ranking"),
    ("12", "tab:evidencedist", "table*", "Evidence level across 32-vendor registry"),
    ("13", "tab:rescan", "table*", "Extended-dictionary rescan per vendor"),
    ("14", "tab:dupagree", "table*", "Duplicate-row outcome agreement"),
]

# ------------------------------------------------------------- write out

W.write_csv("e01_baseline_reconciliation.csv",
            ["check_id", "table", "quantity", "denominator", "submitted", "recomputed",
             "status", "note", "run_id", "snapshot"],
            [list(c) + [W.RUN_ID, f"{W.SNAPSHOT_ORIG} + {W.SNAPSHOT_EXT}"] for c in CHECKS])
W.write_csv("e01_table_label_map.csv",
            ["source_order_number", "label", "float_env", "content"], LABEL_MAP)
W.write_json("e01_recomputed_tables.json",
             {"run_id": W.RUN_ID, "dedup_policy": "first_ok_wins", "tables": TABLES})

n_mis = sum(1 for c in CHECKS if c[6] == "MISMATCH")
print(f"E01: {len(CHECKS)} checks, {len(CHECKS) - n_mis} MATCH, {n_mis} MISMATCH")
for c in CHECKS:
    if c[6] == "MISMATCH":
        print(f"  MISMATCH {c[0]:28s} {c[1]:18s} {c[2]:52s} submitted={c[4]} recomputed={c[5]}")
print(f"-> {os.path.join(W.RESULTS, 'e01_baseline_reconciliation.csv')}")
