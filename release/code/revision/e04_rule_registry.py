"""E04 [P0] -- Export the exact detector and content-filter rules, with rule IDs.

Reviewers: dTak, Vm2q, bXTg, EEEn (all four ask what the detector actually is).

Produces a machine-readable registry of every rule that decided a label, replays
the vendor-hostname rules over every retained page so each positive carries the
rule ID that fired, and audits the two sampling-frame regexes. Where a rule's
firing is NOT recoverable from the stored records, this script says so instead
of reconstructing it.

Three defects this audit found in the shipped detector, all reported rather
than silently fixed (fixing them would change the headline number and belongs
in M02/M03, not here):

  D1  Vendor attribution is order-dependent. detect() iterates `script_hosts |
      iframe_hosts`, a SET, and `break`s on the first vendor match, so a page
      carrying two vendors gets whichever one set iteration happened to reach
      first. 10 pages are affected.
  D2  script_hosts/iframe_hosts are stored as sorted(...)[:25], so the host
      that fired the rule can be missing from the released record. 171 pages
      hit the cap; on 8 of them the attributed vendor cannot be re-derived
      from the stored hosts at all.
  D3  Fingerprints are unanchored substring tests (`if fp_host in host`), so
      `zendesk.com` matches `zendesk.com.attacker.example` and `hubspot.com`
      matches any host ending in a label that contains it.

Outputs
  results/e04_rule_registry.json     every rule with an ID and its exact text
  results/e04_rule_firings.csv       per fetched page: which rule IDs fired
  results/e04_filter_audit.json      content/infra regex coverage + over-match
  results/e04_filter_overmatch.csv   every embedded-substring match, for M08
  tex/e04_rules_appendix.tex         appendix rule listing
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

# ===================================================================
# 1. The rules, copied verbatim from the scripts that actually ran
# ===================================================================

from rules_data import (  # noqa: E402
    CONTENT_EXCLUDE, CONTENT_EXCLUDE_SRC, EXTENDED_VENDOR_FINGERPRINTS, GENERIC_SELECTORS,
    INFRA_BLOCKLIST, INFRA_BLOCKLIST_SRC, VENDOR_HOST_FINGERPRINTS)

PIPELINE_RULES = {
    "FETCH-01": {"kind": "navigation",
                 "rule": "page.goto(f'{scheme}://{domain}/', wait_until='domcontentloaded', "
                         "timeout=15000)",
                 "note": "One landing page per domain. 'domcontentloaded', not 'load' or "
                         "'networkidle', so subresources that hang do not stall the crawl."},
    "FETCH-02": {"kind": "settle",
                 "rule": "page.wait_for_load_state('networkidle', timeout=5000), exception "
                         "swallowed",
                 "note": "The ONLY time budget a JS-injected widget gets to appear. A widget "
                         "that mounts later than ~5 s after DOMContentLoaded is a false "
                         "negative this design cannot see."},
    "FETCH-03": {"kind": "scheme precedence",
                 "rule": "robots_allowed() returns the first scheme of ('https','http') whose "
                         "robots.txt fetch did not raise; the page is then fetched over that "
                         "same scheme",
                 "note": "A site reachable only over http is crawled over http."},
    "FETCH-04": {"kind": "watchdog",
                 "rule": "SIGALRM at 25 s per domain; Playwright default timeout 15 s; "
                         "socket.setdefaulttimeout(10); browser relaunched every 150 domains",
                 "note": "Watchdog firings are recorded as error: hard_watchdog_timeout (7 "
                         "rows), not as negatives."},
    "EXTRACT-01": {"kind": "host extraction",
                   "rule": "for el in page.query_selector_all('script[src]'): "
                           "urlparse(src).netloc if src.startswith('http')",
                   "note": "Only absolute http(s) src attributes. Protocol-relative (//host/x), "
                           "relative, and dynamically-injected-after-settle scripts are missed."},
    "EXTRACT-02": {"kind": "host extraction",
                   "rule": "same for iframe[src]",
                   "note": "srcdoc and about:blank iframes populated by JS are invisible."},
    "STORE-01": {"kind": "serialisation",
                 "rule": "sorted(script_hosts)[:25], sorted(iframe_hosts)[:25]",
                 "note": "DEFECT D2. Truncation is applied to the STORED record, after "
                         "detection. 171 pages hit the cap; 8 vendor-positive pages cannot "
                         "have their attribution re-derived from the released record."},
    "MATCH-01": {"kind": "vendor match",
                 "rule": "for host in script_hosts | iframe_hosts: for fp_host, vendor in "
                         "VENDOR_HOST_FINGERPRINTS.items(): if fp_host in host: "
                         "provider_candidate = vendor; break",
                 "note": "DEFECT D1 (set iteration order decides which of several vendors is "
                         "attributed) and DEFECT D3 (unanchored substring test)."},
    "MATCH-02": {"kind": "generic match",
                 "rule": "for sel in GENERIC_SELECTORS: if page.query_selector(sel) is not "
                         "None: generic_hit = True; break",
                 "note": "Existence only -- no visibility, size, or interactivity check, so a "
                         "display:none element counts. WHICH selector fired is NOT written to "
                         "the output record, so it is unrecoverable for the 561 generic-only "
                         "positives."},
    "LABEL-01": {"kind": "precedence",
                 "rule": "widget_present = bool(provider_candidate) or generic_hit; "
                         "evidence_level = 'D' if provider_candidate else 'E' if generic_hit "
                         "else 'F'",
                 "note": "Vendor evidence outranks generic evidence; a page with both is "
                         "recorded as vendor-only, so 'generic' in the paper means "
                         "'generic AND no vendor', not 'generic'."},
}

# ===================================================================
# 2. Rule IDs
# ===================================================================

registry = {"registry_version": "1.0", "run_id": W.RUN_ID, "rules": {}}
rid_for_fp, rid_for_sel, rid_for_ext = {}, {}, {}

for i, (host, vendor) in enumerate(sorted(VENDOR_HOST_FINGERPRINTS.items()), 1):
    rid = f"VH-{i:03d}"
    rid_for_fp[host] = rid
    registry["rules"][rid] = {
        "kind": "vendor_hostname_fingerprint", "pattern": host, "match": "substring (unanchored)",
        "vendor": vendor, "dictionary": "original-20", "fires_on": "script[src] or iframe[src] netloc",
    }
for i, sel in enumerate(GENERIC_SELECTORS, 1):
    rid = f"GS-{i:03d}"
    rid_for_sel[sel] = rid
    registry["rules"][rid] = {
        "kind": "generic_dom_selector", "pattern": sel, "match": "CSS, case-insensitive",
        "fires_on": "page.query_selector (existence only, visibility NOT checked)",
        "firing_recoverable_from_stored_records": False,
    }
for i, (host, vendor) in enumerate(sorted(EXTENDED_VENDOR_FINGERPRINTS.items()), 1):
    rid = f"XV-{i:03d}"
    rid_for_ext[host] = rid
    registry["rules"][rid] = {
        "kind": "extended_vendor_hostname_fingerprint", "pattern": host,
        "match": "exact hostname equality (set membership, not substring)",
        "vendor": vendor, "dictionary": "extended-12 (post-hoc, offline rescan only)",
        "fires_on": "stored script_hosts + iframe_hosts",
    }
for rid, body in PIPELINE_RULES.items():
    registry["rules"][rid] = body
registry["rules"]["CF-001"] = {
    "kind": "sampling_frame_exclusion", "pattern": CONTENT_EXCLUDE_SRC,
    "match": "re.search, IGNORECASE, unanchored substring over the registrable domain",
    "applied_in": "01_sample_domains.py / 01b_sample_domains_extended.py",
    "note": "Excludes candidate domains by name before any fetch."}
registry["rules"]["IB-001"] = {
    "kind": "sampling_frame_exclusion", "pattern": INFRA_BLOCKLIST_SRC,
    "match": "re.search, IGNORECASE, unanchored substring over the registrable domain",
    "applied_in": "01_sample_domains.py / 01b_sample_domains_extended.py",
    "note": "Excludes infrastructure/CDN/DNS domains that cannot carry a consumer chat widget."}
registry["vendor_aliases"] = {
    "Salesforce (Agentforce/LiveAgent)": ["Salesforce Agentforce", "Salesforce"],
    "Freshworks/Freshchat": ["Freshchat", "Freshworks"],
    "Tawk.to": ["tawk.to"],
    "note": "Table 9 of the submitted paper prints 'Salesforce Agentforce' while the data file "
            "and Table 11 print 'Salesforce (Agentforce/LiveAgent)'. Same vendor, same 2 sites.",
}
registry["normalisation"] = {
    "domain": "Tranco's registrable domain, lowercased, used verbatim as the crawl target; no "
              "www-stripping or IDN/punycode normalisation is performed anywhere.",
    "host": "urlparse(src).netloc -- this KEEPS any port and userinfo, and does not lowercase "
            "beyond what the page author wrote.",
    "page": "always https://<domain>/ (or http://) -- no redirect target is recorded, so a "
            "domain that redirects to a different site is measured as that other site.",
}
registry["known_defects"] = {
    "D1_order_dependent_vendor_attribution": {
        "rule": "MATCH-01", "pages_affected": None,  # filled in below
        "description": "set iteration order decides which vendor is attributed on a multi-vendor "
                       "page; the result is not reproducible across interpreter runs."},
    "D2_host_list_truncation": {
        "rule": "STORE-01", "pages_affected": None,
        "description": "sorted(...)[:25] can drop the host that fired the rule."},
    "D3_unanchored_substring_match": {
        "rule": "MATCH-01", "pages_affected": None,
        "description": "`fp_host in host` matches any host containing the fingerprint as a "
                       "substring, including suffix-attack shapes like zendesk.com.evil.example.",
        "observed_impact": "All 3 matches in this corpus are benign regional/product variants of "
                           "the vendor's own infrastructure (apps.mypurecloud.com.au = Genesys, "
                           "wchat.myfreshworks.com = Freshworks). D3 is therefore a LATENT "
                           "soundness risk we disclose, not an observed misattribution in these "
                           "results."},
}

# ===================================================================
# 3. Replay the vendor rules over every fetched page
# ===================================================================

rows = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
fetched = [r for r in rows if r["fetch_status"] == "ok"]

firing_rows = []
n_cap, n_unrecoverable, n_multi, n_substring_only = 0, 0, 0, 0
multi_pairs = Counter()
substring_examples = []
for r in sorted(fetched, key=lambda x: x["tranco_rank"]):
    sh = r.get("script_hosts") or []
    ih = r.get("iframe_hosts") or []
    hosts = set(sh) | set(ih)
    capped = len(sh) == 25 or len(ih) == 25
    n_cap += capped
    fired, vendors_hit = [], set()
    for h in sorted(hosts):
        for fp, vendor in VENDOR_HOST_FINGERPRINTS.items():
            if fp in h:
                fired.append(f"{rid_for_fp[fp]}@{h}")
                vendors_hit.add(vendor)
                if not (h == fp or h.endswith("." + fp)):
                    n_substring_only += 1
                    if len(substring_examples) < 20:
                        substring_examples.append({"domain": r["canonical_domain"], "host": h,
                                                   "fingerprint": fp, "rule": rid_for_fp[fp]})
    ext_fired = [f"{rid_for_ext[h]}@{h}" for h in sorted(hosts) if h in EXTENDED_VENDOR_FINGERPRINTS]
    attributed = r.get("provider_candidate")
    if attributed:
        if attributed not in vendors_hit:
            n_unrecoverable += 1
        if len(vendors_hit) > 1:
            n_multi += 1
            multi_pairs[tuple(sorted(vendors_hit))] += 1
    branch = W.detection_branch(r)
    firing_rows.append([
        r["domain_id"], r["canonical_domain"], r["popularity_decile"], branch,
        attributed or "", ";".join(fired), ";".join(sorted(vendors_hit)),
        ";".join(ext_fired),
        "unrecoverable_not_logged" if branch == "generic_only" else "",
        "yes" if capped else "", "yes" if attributed and attributed not in vendors_hit else "",
        "yes" if len(vendors_hit) > 1 else "",
    ])

W.write_csv("e04_rule_firings.csv",
            ["domain_id", "canonical_domain", "popularity_decile", "detection_branch",
             "attributed_vendor", "vendor_rules_fired", "vendors_matched",
             "extended_rules_fired", "generic_selector_fired", "host_list_truncated",
             "attribution_not_replayable", "multi_vendor_page"],
            firing_rows)

registry["known_defects"]["D1_order_dependent_vendor_attribution"]["pages_affected"] = n_multi
registry["known_defects"]["D2_host_list_truncation"]["pages_affected"] = n_cap
registry["known_defects"]["D3_unanchored_substring_match"]["pages_affected"] = n_substring_only
registry["known_defects"]["D1_order_dependent_vendor_attribution"]["vendor_pairs"] = \
    {" + ".join(k): v for k, v in multi_pairs.items()}
registry["known_defects"]["D3_unanchored_substring_match"]["examples"] = substring_examples
registry["replay_coverage"] = {
    "fetched_pages": len(fetched),
    "vendor_positives": sum(1 for r in fetched if W.detection_branch(r) == "vendor"),
    "vendor_positives_replayable": sum(1 for r in fetched if W.detection_branch(r) == "vendor")
                                   - n_unrecoverable,
    "vendor_positives_not_replayable": n_unrecoverable,
    "generic_only_positives": sum(1 for r in fetched if W.detection_branch(r) == "generic_only"),
    "generic_only_rule_recoverable": 0,
    "generic_recoverability_statement":
        "detect() records only the boolean generic_hit, never which of the 8 selectors matched, "
        "and no DOM/screenshot was retained. For all 561 generic-only positives the firing rule "
        "is therefore UNRECOVERABLE from the submitted artifacts. It can only be re-established "
        "by a fresh fetch, which observes a different (later) page state and must be reported as "
        "a separate snapshot. We state this rather than reconstructing it.",
}

# ===================================================================
# 4. Sampling-frame filter audit
# ===================================================================

tranco = []
with open(os.path.join(W.REPO_ROOT, "data", "tranco_full.csv"), newline="", encoding="utf-8") as f:
    for rank_s, dom in csv.reader(f):
        rank = int(rank_s)
        if rank > 100_000:
            break
        tranco.append((rank, dom))


def embedded(domain, kw):
    """True when the keyword sits strictly inside a longer alphabetic run, i.e. it
    matched a word that merely contains it rather than a label of its own."""
    for m in re.finditer(re.escape(kw), domain, re.IGNORECASE):
        s, e = m.span()
        before = domain[s - 1] if s > 0 else "."
        after = domain[e] if e < len(domain) else "."
        if before.isalpha() and after.isalpha():
            return True
    return False


content_hits = [(r, d, CONTENT_EXCLUDE.search(d).group(1).lower()) for r, d in tranco
                if CONTENT_EXCLUDE.search(d)]
infra_hits = [(r, d, INFRA_BLOCKLIST.search(d).group(1).lower()) for r, d in tranco
              if INFRA_BLOCKLIST.search(d)]
eligible = [(r, d) for r, d in tranco
            if not CONTENT_EXCLUDE.search(d) and not INFRA_BLOCKLIST.search(d)]

over_rows = []
for tag, hits in (("content", content_hits), ("infra", infra_hits)):
    for r, d, kw in hits:
        if embedded(d, kw):
            over_rows.append([tag, r, d, kw, "keyword embedded inside a longer word"])
W.write_csv("e04_filter_overmatch.csv",
            ["filter", "tranco_rank", "domain", "matched_keyword", "why_flagged"],
            sorted(over_rows, key=lambda x: x[1]))

# Hand-checked exemplars: domains the filters exclude that plainly are not in the
# category the filter exists to exclude. These are the ones we are confident about
# by inspection of the name alone; M08 is the properly sampled validation.
CLEAR_FP_CONTENT = ["diabetes.org", "dnsexit.com", "proximabeta.com", "youtube.com",
                    "youtube-nocookie.com", "rutube.ru", "tubemogul.com", "adultswim.com",
                    "pokerogue.net", "pokernews.com", "pokerstrategy.com", "ssbcrack.com",
                    "forebet.com", "betweendigital.com", "americanwagering.com"]
CLEAR_FP_INFRA = ["mayoclinic.org", "clevelandclinic.org", "panasonic.com", "softonic.com",
                  "theiconic.com.au", "userapi.com", "hubapi.com", "dropboxapi.com"]
present = {d for _, d in tranco}
clinic_excluded = sorted(d for _, d in tranco if "clinic." in d and INFRA_BLOCKLIST.search(d))

filter_audit = {
    "run_id": W.RUN_ID,
    "frame": "Tranco top 100,000 (data/tranco_full.csv)",
    "rows": len(tranco),
    "content_excluded": len(content_hits),
    "infra_excluded": len(infra_hits),
    "excluded_by_both": sum(1 for r, d in tranco
                            if CONTENT_EXCLUDE.search(d) and INFRA_BLOCKLIST.search(d)),
    "eligible_after_both": len(eligible),
    "content_keyword_hits": dict(Counter(k for _, _, k in content_hits).most_common()),
    "infra_keyword_hits": dict(Counter(k for _, _, k in infra_hits).most_common()),
    "embedded_substring_matches": {
        "content": sum(1 for r in over_rows if r[0] == "content"),
        "infra": sum(1 for r in over_rows if r[0] == "infra"),
        "note": "An embedded match is not automatically an error -- 'hqporner' legitimately "
                "matches 'porn'. It is the population in which the errors live, and it is what "
                "M08's sample should be drawn from.",
    },
    "clear_false_positives_by_inspection": {
        "content": [d for d in CLEAR_FP_CONTENT if d in present],
        "infra": [d for d in CLEAR_FP_INFRA if d in present],
        "caveat": "Identified by reading the domain name, not by visiting the site. These are "
                  "exemplars for the rebuttal, NOT a measured precision figure; M08 supplies "
                  "that with a drawn sample and human labels.",
    },
    "systematic_pattern_found": {
        "rule": "IB-001, keyword 'nic.'",
        "finding": "The escaped literal 'nic.' matches the substring 'nic.' in 'clinic.org', so "
                   "every major health-system domain of the form *clinic.<tld> was removed from "
                   "the sampling frame before any crawl.",
        "examples": clinic_excluded,
        "why_it_matters": "Reviewer EEEn asks for sector-specific adoption, and healthcare is "
                          "one of the sectors a reader would care most about. This exclusion is "
                          "silent, is not documented in the submitted paper, and has to be "
                          "disclosed as a frame restriction before any sector claim is made.",
    },
    "additional_frame_restrictions_not_disclosed_in_submission": [
        "Sampling is over Tranco's top 100,000 only; the paper's population statement should "
        "say top-100k, not 'the web'.",
        "01_sample_domains.py draws PER_DECILE=300 with seed 1337; 01b draws 750/decile with "
        "seed 4242 while excluding the first batch's domains. The combined frame is therefore "
        "two draws with different seeds and different per-decile sizes, not one sample.",
        "No redirect normalisation: a domain that 301s to another site contributes that other "
        "site's DOM to this domain's row.",
    ],
}
W.write_json("e04_filter_audit.json", filter_audit)

# content-filter manual correction: what the logs can and cannot show
registry["manual_content_filter_correction"] = {
    "what_the_paper_says": "Section 5.4 / the sampler docstring describe an exclusion rule for "
                           "'categories the team chooses not to probe'.",
    "what_is_recoverable": "The regex itself is in version control in both samplers and is "
                           "byte-identical between them, so the rule that ran is known exactly "
                           "and is reproduced above as CF-001.",
    "what_is_NOT_recoverable": "Neither sampler logs its per-domain exclusion decisions; only "
                               "the surviving manifest is written out. There is no stored record "
                               "of any manual correction to the keyword list, nor of the frame "
                               "before correction. Whether the list was edited mid-study, and "
                               "whether any already-sampled domain was removed by hand, cannot "
                               "be established from the artifacts. We state this as unrecoverable "
                               "rather than asserting the counts were unaffected.",
    "what_can_be_bounded": "Re-running CF-001/IB-001 over the pinned Tranco snapshot reproduces "
                           "an eligible frame of "
                           f"{len(eligible):,} domains, and both manifests' 10,500 domains are "
                           "all inside it, so no sampled domain contradicts the rule as it now "
                           "stands.",
}

# sanity: every manifest domain survives the filters as they stand today
man = W.manifest("combined")
violations = [m["canonical_domain"] for m in man
              if CONTENT_EXCLUDE.search(m["canonical_domain"])
              or INFRA_BLOCKLIST.search(m["canonical_domain"])]
registry["manual_content_filter_correction"]["manifest_domains_violating_current_rules"] = violations

W.write_json("e04_rule_registry.json", registry)

# ===================================================================
# 5. Appendix LaTeX
# ===================================================================

def esc(s):
    return (str(s).replace("\\", r"\textbackslash{}").replace("_", r"\_")
            .replace("&", r"\&").replace("%", r"\%").replace("#", r"\#")
            .replace("$", r"\$").replace("{", r"\{").replace("}", r"\}")
            .replace("^", r"\^{}").replace("~", r"\~{}"))


lines = [
    "% Generated by wwwreviews/code/e04_rule_registry.py -- do not edit by hand.",
    r"\begin{table}[t]",
    r"\centering",
    r"\caption{The complete detection rule set, with the rule IDs now carried in the released "
    r"per-page records. Vendor rules are unanchored substring tests against the \texttt{netloc} "
    r"of every absolute \texttt{script[src]} and \texttt{iframe[src]}; generic rules are CSS "
    r"existence tests with no visibility check. Vendor evidence outranks generic evidence, so "
    r"``generic'' in every table means \emph{generic and no vendor fingerprint}.}",
    r"\label{tab:rulereg}",
    r"\scriptsize",
    r"\begin{tabular}{@{}llp{0.42\linewidth}@{}}",
    r"\toprule",
    r"ID & Vendor / kind & Pattern \\",
    r"\midrule",
    r"\multicolumn{3}{@{}l}{\emph{Vendor hostname fingerprints (original 20-vendor dictionary)}} \\",
]
for host in sorted(VENDOR_HOST_FINGERPRINTS):
    lines.append(f"{rid_for_fp[host]} & {esc(VENDOR_HOST_FINGERPRINTS[host])} & "
                 f"\\texttt{{{esc(host)}}} \\\\")
lines.append(r"\midrule")
lines.append(r"\multicolumn{3}{@{}l}{\emph{Generic DOM selectors (which one fired is not logged)}} \\")
for sel in GENERIC_SELECTORS:
    lines.append(f"{rid_for_sel[sel]} & generic DOM & \\texttt{{{esc(sel)}}} \\\\")
lines.append(r"\midrule")
lines.append(r"\multicolumn{3}{@{}l}{\emph{Pipeline rules}} \\")
for rid, body in PIPELINE_RULES.items():
    lines.append(f"{rid} & {esc(body['kind'])} & \\texttt{{{esc(body['rule'])[:150]}}} \\\\")
lines += [
    r"\bottomrule",
    r"\end{tabular}",
    r"\end{table}",
    "",
    r"\begin{table}[t]",
    r"\centering",
    r"\caption{Rule-firing recoverability and the three detector defects this audit found. "
    r"Neither defect was corrected for the numbers in this paper; they are reported so that a "
    r"reader can bound what the fingerprint branch does and does not establish.}",
    r"\label{tab:ruledefects}",
    r"\footnotesize",
    r"\begin{tabular}{@{}lrp{0.46\linewidth}@{}}",
    r"\toprule",
    r"Item & Pages & Consequence \\",
    r"\midrule",
    f"Vendor positives, rule replayable & {registry['replay_coverage']['vendor_positives_replayable']} & "
    r"the exact \texttt{VH-} rule and matching host are in the released per-page record \\",
    f"Vendor positives, not replayable & {n_unrecoverable} & "
    r"the firing host was dropped by the 25-host storage cap (D2) \\",
    f"Generic-only positives & {registry['replay_coverage']['generic_only_positives']} & "
    r"which of the 8 selectors fired was never written; unrecoverable without a re-fetch \\",
    f"Multi-vendor pages (D1) & {n_multi} & "
    r"attribution decided by set iteration order, not reproducible across runs \\",
    f"Pages at the 25-host cap (D2) & {n_cap} & released host list is incomplete \\\\",
    f"Substring-only host matches (D3) & {n_substring_only} & "
    r"host contains the fingerprint but is not that host or a subdomain of it \\",
    r"\bottomrule",
    r"\end{tabular}",
    r"\end{table}",
]
W.write_tex("e04_rules_appendix.tex", "\n".join(lines))

# ===================================================================

print(f"E04 rule registry: {len([k for k in registry['rules'] if k.startswith('VH')])} vendor "
      f"rules, {len(GENERIC_SELECTORS)} generic selectors, "
      f"{len([k for k in registry['rules'] if k.startswith('XV')])} extended rules, "
      f"{len(PIPELINE_RULES)} pipeline rules, 2 frame filters")
print(f"  replay over {len(fetched):,} fetched pages:")
print(f"    vendor positives replayable      {registry['replay_coverage']['vendor_positives_replayable']}/278")
print(f"    vendor positives NOT replayable  {n_unrecoverable}  (25-host storage cap)")
print(f"    generic-only, rule recoverable   0/561  (never logged)")
print(f"    multi-vendor pages (D1)          {n_multi}  {dict(multi_pairs)}")
print(f"    pages at the 25-host cap (D2)    {n_cap}")
print(f"    substring-only host matches (D3) {n_substring_only}")
print(f"  frame filters over top-100k: content {len(content_hits):,}, infra {len(infra_hits):,}, "
      f"eligible {len(eligible):,}")
print(f"    embedded-substring matches: content {filter_audit['embedded_substring_matches']['content']}, "
      f"infra {filter_audit['embedded_substring_matches']['infra']}")
print(f"    'nic.' removes {len(clinic_excluded)} *clinic.* domains: {clinic_excluded[:6]}")
print(f"  manifest domains violating the current filters: {len(violations)}")
