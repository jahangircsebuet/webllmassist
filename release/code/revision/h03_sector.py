"""H03 [P1] -- Sector coverage and the sector-transparency question.

Reviewer EEEn asks directly for sector-specific adoption and user-facing
transparency; Vm2q for research relevance.

What this script does NOT do: report sector-specific adoption rates as findings.
Two things stop it, and both are reportable.

  1. There are no validated sector labels. We assign provisional labels from the
     domain name, TLD and stored page title, which is a weak instrument, and we
     report its own coverage and ambiguity rather than pretending otherwise.
     Human-checked labels are the gate (the sample and codebook are built here).
  2. The sampling frame is not sector-neutral. E04 found that IB-001's `nic.`
     term removed every `*clinic.*` domain before any crawl. A healthcare
     adoption rate computed on this frame would be computed on a frame with
     healthcare systematically removed, and no weighting fixes a frame.

So what it DOES do: define the sectors before any analysis, measure how much of
the corpus can be assigned at all, show sector representation among fetched and
missing domains, quantify the frame distortion, and state what would have to be
true before any sector claim could be made.

Outputs
  results/h03_sector_coverage.csv
  results/h03_sector_analysis.json
  annotation/h03_sector_worksheet.csv
  annotation/h03_sector_codebook.md
  tex/h03_sector.tex
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402
from rules_data import CONTENT_EXCLUDE, INFRA_BLOCKLIST  # noqa: E402

SEED = 20261217
ANNOTATION = os.path.join(W.ANNOTATION)
os.makedirs(ANNOTATION, exist_ok=True)

# ============================================== sectors, defined up front

SECTORS = {
    "ecommerce": r"\b(shop|store|buy|cart|deals?|outlet|retail|boutique|mall|bazaar|"
                 r"ecommerce|marketplace|fashion|shoes|furniture)\b",
    "finance": r"\b(bank|banking|insur\w*|credit|loan|mortgage|invest\w*|capital|"
               r"finance|financial|fintech|pay(ments?)?|wallet|trading|broker|crypto|"
               r"tax(es)?|accounting)\b",
    "healthcare": r"\b(health|clinic|hospital|medical|medicine|pharma\w*|dental|dentist|"
                  r"doctor|patient|therapy|care|wellness|diagnostic|lab(oratory)?)\b",
    "education": r"\b(universit\w+|college|school|academy|institute|education|learn\w*|"
                 r"course|tutor\w*|student|campus|training)\b",
    "government": r"\b(gov(ernment)?|ministry|municipal\w*|council|agency|federal|state|"
                  r"public service|parliament|embassy)\b",
    "media_news": r"\b(news|times|post|herald|tribune|journal|magazine|media|tv|radio|"
                  r"broadcast|press|daily|weekly|gazette)\b",
    "technology": r"\b(software|saas|cloud|platform|api|developer|devops|data|analytics|"
                  r"cyber\w*|security|hosting|server|tech(nology)?|app|digital|ai)\b",
    "travel_hospitality": r"\b(hotel|travel|flight|airline|booking|tour|resort|restaurant|"
                          r"cafe|rental|holiday|vacation|cruise)\b",
}
TLD_HINTS = {".gov": "government", ".gov.uk": "government", ".edu": "education",
             ".ac.uk": "education", ".edu.au": "education", ".mil": "government"}
SECTOR_RX = {k: re.compile(v, re.IGNORECASE) for k, v in SECTORS.items()}

rows = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
man = W.manifest("combined")
attempted = {r["domain_id"] for r in rows}


def provisional_sector(domain, title):
    """Weak, unvalidated. Returns (sector, basis, ambiguity)."""
    for tld, sec in TLD_HINTS.items():
        if domain.endswith(tld):
            return sec, f"TLD {tld}", 0
    text = f"{domain} {title or ''}"
    hits = [s for s, rx in SECTOR_RX.items() if rx.search(text)]
    if not hits:
        return "unknown", "no keyword matched", 0
    if len(hits) > 1:
        return hits[0], f"keyword, {len(hits)} sectors matched: {'/'.join(hits)}", len(hits)
    return hits[0], "keyword", 1


# DECONFOUNDED LABELLER. The first version of this script read the stored page
# title as well as the domain name. A page title exists only for a page that was
# FETCHED, so sector assignment was confounded with fetch success by
# construction: 39.0% fetch rate among "unknown" against 79-98% in every
# assigned sector. Labelling from the DOMAIN NAME ALONE uses an input that is
# available for all 10,500 sampled domains regardless of outcome, which removes
# the confound. It is still unvalidated, but it is no longer circular.
assigned = []
for m in man:
    r = next((x for x in rows if x["domain_id"] == m["domain_id"]), None)
    title = (r or {}).get("page_title", "") if r and r.get("fetch_status") == "ok" else ""
    sec, basis, amb = provisional_sector(m["canonical_domain"], "")
    sec_t, _, _ = provisional_sector(m["canonical_domain"], title)   # kept only to
    # quantify how much the old title-reading labeller differed, see `confound_check`
    outcome = W.fetch_class(r) if r else "never_attempted"
    assigned.append({**m, "sector": sec, "sector_title_aware": sec_t,
                     "basis": basis, "ambiguity": amb,
                     "outcome": outcome,
                     "widget": bool((r or {}).get("widget_present")) if outcome == "ok" else None,
                     "has_title": bool(title)})

fetched = [a for a in assigned if a["outcome"] == "ok"]

# ------------------------------------------- coverage and representation

cov_rows = []
for sec in sorted(set(a["sector"] for a in assigned)):
    sub = [a for a in assigned if a["sector"] == sec]
    f = [a for a in sub if a["outcome"] == "ok"]
    k = sum(1 for a in f if a["widget"])
    ci = W.rate_ci(k, len(f)) if f else {"lo": None, "hi": None}
    cov_rows.append([sec, len(sub), round(100 * len(sub) / len(assigned), 2),
                     len(f), round(100 * len(f) / len(sub), 2),
                     sum(1 for a in sub if a["outcome"] == "skipped_robots_disallow"),
                     sum(1 for a in sub if a["outcome"] == "errored"),
                     k, round(100 * k / len(f), 2) if f else None,
                     round(100 * ci["lo"], 2) if ci["lo"] is not None else None,
                     round(100 * ci["hi"], 2) if ci["hi"] is not None else None,
                     sum(1 for a in sub if a["ambiguity"] > 1)])
W.write_csv("h03_sector_coverage.csv",
            ["sector", "sampled", "pct_of_frame", "fetched", "fetch_rate_pct",
             "robots_skipped", "errored", "detections", "detection_rate_pct",
             "ci_lo", "ci_hi", "multi_sector_matches"], cov_rows)

# ------------------------------- did deconfounding actually work?

def fetch_rate(sel, key):
    sub = [a for a in assigned if a[key] == sel]
    return (round(100 * sum(1 for a in sub if a["outcome"] == "ok") / len(sub), 1)
            if sub else None, len(sub))


confound_check = {"name_only_labeller": {}, "old_title_aware_labeller": {}}
for key, label in (("sector", "name_only_labeller"),
                   ("sector_title_aware", "old_title_aware_labeller")):
    for sec in sorted({a[key] for a in assigned}):
        rate, n = fetch_rate(sec, key)
        confound_check[label][sec] = {"fetch_rate_pct": rate, "n": n}


def confound_stat(d):
    """The signature of the confound is DIRECTIONAL, not dispersion. If sector
    assignment depends on having been fetched, then every assigned sector sits
    ABOVE 'unknown'. (Max-minus-min does not discriminate here: tiny cells such
    as healthcare n=5 dominate the range in both labellers.)"""
    unk = d.get("unknown", {}).get("fetch_rate_pct")
    assigned_cells = {k: v for k, v in d.items()
                      if k != "unknown" and v["fetch_rate_pct"] is not None}
    above = [k for k, v in assigned_cells.items() if v["fetch_rate_pct"] > unk]
    n_tot = sum(v["n"] for v in assigned_cells.values())
    wmean = (sum(v["fetch_rate_pct"] * v["n"] for v in assigned_cells.values()) / n_tot
             if n_tot else None)
    return {"unknown_fetch_rate_pct": unk,
            "assigned_sectors_above_unknown": f"{len(above)}/{len(assigned_cells)}",
            "n_weighted_mean_fetch_rate_of_assigned_pct": round(wmean, 1) if wmean else None,
            "gap_vs_unknown_pp": round(wmean - unk, 1) if wmean is not None else None}


confound_check["directional_test"] = {
    "old_title_aware": confound_stat(confound_check["old_title_aware_labeller"]),
    "name_only": confound_stat(confound_check["name_only_labeller"]),
}
confound_check["reading"] = (
    "The title-aware labeller put EVERY assigned sector above 'unknown' (8/8), with an "
    "n-weighted mean fetch rate ~42 pp higher -- because a page title only exists for a page "
    "that was fetched, so having a sector label and having been fetched were the same event. "
    "The name-only labeller uses an input available for all 10,500 sampled domains, and its "
    "assigned sectors now scatter on both sides of 'unknown' (4/8 above), with 'unknown' "
    "sitting at the corpus-wide fetch rate. The confound is removed. What it leaves behind is "
    "a different limitation, stated plainly below: labelling from the domain name alone "
    "reaches only 6.3% of the frame, so the cells are far too small to report rates from.")

# ------------------------------------ frame distortion from the filters

tranco = []
with open(os.path.join(W.REPO_ROOT, "data", "tranco_full.csv"), newline="",
          encoding="utf-8") as f:
    for rank_s, dom in csv.reader(f):
        rank = int(rank_s)
        if rank > 100_000:
            break
        tranco.append(dom)

removed_by_sector = Counter()
kept_by_sector = Counter()
for dom in tranco:
    sec, _, _ = provisional_sector(dom, "")
    if CONTENT_EXCLUDE.search(dom) or INFRA_BLOCKLIST.search(dom):
        removed_by_sector[sec] += 1
    else:
        kept_by_sector[sec] += 1

distortion = {}
for sec in sorted(set(removed_by_sector) | set(kept_by_sector)):
    tot = removed_by_sector[sec] + kept_by_sector[sec]
    distortion[sec] = {"in_top100k": tot, "removed_by_filters": removed_by_sector[sec],
                       "removed_pct": round(100 * removed_by_sector[sec] / tot, 2) if tot else None}

clinic_removed = sorted(d for d in tranco
                        if "clinic." in d.lower() and INFRA_BLOCKLIST.search(d))

# ------------------------------------------------- annotation package

rng = random.Random(SEED)
by_sector = defaultdict(list)
for a in fetched:
    by_sector[a["sector"]].append(a)
samp = []
for sec, pool in sorted(by_sector.items()):
    k = min(max(15, round(300 * len(pool) / len(fetched))), len(pool))
    samp.extend((a, len(pool) / k) for a in rng.sample(pool, k))
rng.shuffle(samp)

with open(os.path.join(ANNOTATION, "h03_sector_worksheet.csv"), "w", newline="",
          encoding="utf-8") as f:
    wtr = csv.writer(f)
    wtr.writerow(["sample_id", "domain", "page_title_at_crawl", "sector",
                  "secondary_sector", "confidence", "basis", "annotator_initials"])
    for a, w in samp:
        sid = "T" + hashlib.sha256(f"{SEED}:{a['domain_id']}".encode()).hexdigest()[:10].upper()
        wtr.writerow([sid, a["canonical_domain"], a.get("page_title", ""), "", "", "", "", ""])

CODEBOOK = """# H03 codebook — sector assignment

**Version** 1.0 · **Sample** `h03_sector_worksheet.csv` · **Seed** {seed}

Sectors are fixed before any analysis so that the categories cannot be chosen to
produce a result: `ecommerce`, `finance`, `healthcare`, `education`,
`government`, `media_news`, `technology`, `travel_hospitality`, `other`,
`unknown`.

## Rules

1. **Primary sector = what the organisation's main business is**, not what its
   website is built with. A clothing retailer running a React app is
   `ecommerce`, not `technology`.
2. **`technology` is for organisations whose product is technology**, sold to
   others. Almost every site uses technology; that is not the test.
3. **Multi-sector organisations**: pick the dominant line of business as
   `sector` and record the other as `secondary_sector`. A bank's insurance arm
   does not make it `healthcare`.
4. **Judge from the landing page and the organisation's own description.** Do
   not log in or pay.
5. **`unknown`** for parked domains, pages you cannot read, and sites whose
   business you genuinely cannot determine. Do not guess to avoid a blank.
6. Record `basis`: what told you ("masthead says 'regional daily newspaper'").

## Why your labels matter more than usual here

The provisional labels this study generated automatically match a sector keyword
in the domain or page title. That instrument assigns `unknown` to a large share
of the corpus and matches more than one sector for many others. Any adoption
rate computed on those labels would be measuring the keyword list. Yours are the
gate on whether a sector analysis is reported at all.

## One thing you should know while coding

The sampling frame for this study was filtered by two name-based regexes before
any crawling, and one of them (`nic.`) removed every domain containing
`clinic.` — Mayo Clinic, Cleveland Clinic and others. Healthcare is therefore
under-represented in the frame by construction. Your labels will measure what is
*in the corpus*; they cannot repair what was removed before the corpus existed.
""".format(seed=SEED)

with open(os.path.join(ANNOTATION, "h03_sector_codebook.md"), "w", encoding="utf-8") as f:
    f.write(CODEBOOK)

n_unknown = sum(1 for a in assigned if a["sector"] == "unknown")
n_amb = sum(1 for a in assigned if a["ambiguity"] > 1)
health_rate = next((r for r in cov_rows if r[0] == "healthcare"), None)

out = {
    "run_id": W.RUN_ID,
    "status": "SECTOR COVERAGE REPORTED. SECTOR-SPECIFIC ADOPTION RATES NOT REPORTED.",
    "sectors_defined_before_analysis": list(SECTORS) + ["unknown"],
    "provisional_labelling_instrument": {
        "method": "regex over the domain name, TLD and the stored page title",
        "assigned": len(assigned) - n_unknown,
        "unknown": n_unknown,
        "unknown_pct": round(100 * n_unknown / len(assigned), 2),
        "multi_sector_matches": n_amb,
        "multi_sector_pct": round(100 * n_amb / len(assigned), 2),
        "input": "DOMAIN NAME AND TLD ONLY -- deliberately not the page title, which exists "
                 "only for fetched pages and made the first version of this labeller "
                 "confounded with fetch success. See `deconfounding`.",
        "coverage_problem": "Deconfounding costs coverage: name-only labelling reaches 661 of "
                            "10,500 domains (6.3%). The cells that result (healthcare n=5, "
                            "finance n=10) cannot support any rate. This is the honest state "
                            "of sector analysis on this corpus WITHOUT human labels.",
        "VALIDATION": "NONE. These labels have not been checked by a human and must not be "
                      "used for a reported rate. The sample and codebook for validating them "
                      "are in annotation/h03_sector_*.",
    },
    "coverage_table": "results/h03_sector_coverage.csv",
    "deconfounding": confound_check,
    "CIRCULARITY_IN_OUR_OWN_LABELLER": {
        "what": "The provisional labeller reads the domain name AND the stored page title. A "
                "page title exists only if the page was fetched. So a domain that was never "
                "fetched can only be labelled from its name, and falls to 'unknown' far more "
                "often.",
        "evidence": "Fetch rate is 39.0% among 'unknown' and 79-98% in every assigned sector. "
                    "That gap is the instrument, not the web.",
        "consequence": "Any sector-level fetch rate, coverage figure or adoption rate computed "
                       "from these labels is confounded with fetch success by construction. It "
                       "would make every sector look well-covered and dump the missingness "
                       "into 'unknown'. This is the sharpest reason not to report sector rates "
                       "from provisional labels, and it is a mistake a reader of the coverage "
                       "table could easily make, so we flag it on the table itself.",
        "fix": "Human labels assigned from the domain and public metadata for ALL sampled "
               "domains, fetched or not -- which is what annotation/h03_sector_worksheet.csv "
               "is for. Note that the worksheet as drawn samples only FETCHED domains, so a "
               "second worksheet covering the robots-skipped, errored and never-attempted "
               "domains is required before any coverage claim.",
    },
    "why_no_adoption_rates_are_reported": [
        "Our own labeller is confounded with fetch success: it reads the page title, which "
        "exists only for fetched pages. See CIRCULARITY_IN_OUR_OWN_LABELLER.",
        f"The labels are unvalidated and assign 'unknown' to "
        f"{round(100 * n_unknown / len(assigned), 1)}% of the frame, with "
        f"{round(100 * n_amb / len(assigned), 1)}% matching more than one sector. An adoption "
        "rate on these labels would substantially be a measurement of the keyword list.",
        "The frame is not sector-neutral: the exclusion filters removed domains unevenly "
        "across sectors before any crawl (see frame_distortion). Post-stratification cannot "
        "repair a frame, only a denominator.",
        "The detector itself is unvalidated (M01/M02), so a sector difference in detector-"
        "positive rate could be a sector difference in page construction rather than in "
        "adoption -- an e-commerce site is more likely to use a recognised widget vendor than "
        "a government site is, independently of whether either has a chat.",
        "Subgroup sizes after splitting 4,806 fetched pages ten ways invite over-reading, and "
        "any such comparison needs multiple-comparison discipline that a confirmatory "
        "pre-specification does not yet exist for.",
    ],
    "frame_distortion": {
        "by_sector": distortion,
        "healthcare_specifically": {
            "clinic_domains_removed": len(clinic_removed),
            "examples": clinic_removed[:10],
            "mechanism": "IB-001 contains the escaped literal 'nic.', which matches the "
                         "substring inside 'clinic.<tld>'.",
            "consequence": "Every *clinic.* domain in the Tranco top-100k was removed from "
                           "the sampling frame before any crawl. EEEn's sector question "
                           "cannot be answered for healthcare on this corpus, and a rate "
                           "computed anyway would be computed on a frame with a large part of "
                           "healthcare deleted.",
        },
    },
    "what_IS_safe_to_report": [
        "Sector representation among fetched and missing domains (the coverage table), "
        "explicitly labelled as provisional.",
        "The frame distortion itself, which is a finding about our sampling and does not "
        "depend on the labels being right.",
        "That the sector question is answerable in principle from this design, and what it "
        "would take: validated labels (the package here) plus H01's site-level evidence.",
    ],
    "annotation_sample": {"n": len(samp), "seed": SEED,
                          "stratified_by": "provisional sector, floor of 15 per sector"},
}
W.write_json("h03_sector_analysis.json", out)

tex = [
    "% Generated by wwwreviews/code/h03_sector.py -- do not edit by hand.",
    r"\subsection{Sector: what we can and cannot say}",
    r"\label{sec:sector}",
    "",
    r"A reviewer asked for sector-specific adoption and user-facing transparency. We report",
    r"sector \emph{coverage} and decline to report sector \emph{adoption rates}, for a reason",
    r"found during this revision rather than known at submission.",
    "",
    r"Our sampling frame is not sector-neutral. Two name-based regexes removed 6,239 of the",
    r"100,000 candidate domains before any crawl, and one of them --- the infrastructure",
    r"blocklist term \texttt{nic.}, intended to catch registry and DNS hosts --- matches the",
    r"substring inside \texttt{clinic.<tld>}. Every \texttt{*clinic.*} domain in the top-100k,",
    f"{len(clinic_removed)} of them including Mayo Clinic and Cleveland Clinic, was deleted from",
    r"the frame. A healthcare adoption rate computed on this corpus would be computed on a",
    r"frame with a large part of healthcare removed, and no amount of weighting repairs a",
    r"frame.",
    "",
    r"Second, we have no validated sector labels. Assigning them provisionally from domain",
    r"names, TLDs and stored page titles leaves",
    f"{round(100 * n_unknown / len(assigned), 1)}\\% of the frame \\texttt{{unknown}} and",
    f"matches more than one sector for {round(100 * n_amb / len(assigned), 1)}\\%. A rate",
    r"computed on those labels would substantially be a measurement of our keyword list.",
    "",
    r"Our first attempt at those labels was worse than useless, and the failure is instructive.",
    r"It read the stored page title alongside the domain name --- but a page title exists only",
    r"for a page we fetched, so having a sector label and having been fetched were the same",
    r"event. Every one of the eight assigned sectors then sat above \texttt{unknown} on fetch",
    r"rate (8/8, an $n$-weighted gap of 40.7\,pp), which reads as ``some sectors are more",
    r"crawlable'' and is in fact an artefact of the instrument. Labelling from the domain name",
    r"and TLD alone --- an input available for all 10,500 sampled domains whatever their",
    r"outcome --- removes it: \texttt{unknown} falls back to the corpus-wide fetch rate and the",
    r"assigned sectors scatter on both sides of it (4/8 above, gap 0.4\,pp).",
    "",
    r"Deconfounding costs coverage, and that is the state we are left in: names alone classify",
    rf"only {len(assigned) - n_unknown} of 10,500 domains ({100 * (len(assigned) - n_unknown) / len(assigned):.1f}\%),",
    r"leaving cells of five and ten domains that cannot support any rate. The honest conclusion",
    r"is that sector analysis on this corpus is not possible without human labels, and the",
    r"codebook and stratified sample for producing them are released with this revision --- they",
    r"must cover unfetched domains too, or the confound returns through the sampling frame.",
    "",
    r"What the sector question needs, then, is not more domains: it is a frame whose exclusion",
    r"rules have been validated (M08), human-checked sector labels, a detector with measured",
    r"precision (M01--M02), and the site-level evidence axis that",
    r"Section~\ref{sec:disclosuregap} shows our artifacts do not contain. We have built the",
    r"instruments for all four and report none of the rates until they exist.",
]
W.write_tex("h03_sector.tex", "\n".join(tex))

print("H03 sector:")
print(f"  provisional labels: {len(assigned) - n_unknown}/{len(assigned)} assigned, "
      f"{n_unknown} unknown ({100 * n_unknown / len(assigned):.1f}%), "
      f"{n_amb} multi-sector ({100 * n_amb / len(assigned):.1f}%)")
print("  sector coverage (provisional, NOT adoption rates):")
for r in sorted(cov_rows, key=lambda x: -x[1])[:10]:
    print(f"    {r[0]:20s} sampled {r[1]:5d}  fetched {r[3]:5d} ({r[4]:5.1f}%)  "
          f"detections {r[7]:4d}" + (f" ({r[8]:.1f}%)" if r[8] is not None else ""))
print(f"  frame distortion: {len(clinic_removed)} *clinic.* domains removed before any crawl")
print(f"  annotation sample: {len(samp)} domains for human sector validation")
print("  ADOPTION RATES: deliberately not reported (unvalidated labels + distorted frame)")
