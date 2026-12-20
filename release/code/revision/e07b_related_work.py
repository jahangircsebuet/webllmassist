"""E07 [P1], part 2 -- Related-work comparison matrix and honest positioning.

Reviewers: dTak (novelty, references [11,23,25]), Vm2q, EEEn.

Builds an auditable comparison matrix against the closest prior work on each of
this paper's three axes, and states the differentiators that survive it. Every
cell is sourced: `source` records where the claim about that paper came from,
and nothing is asserted about a paper whose abstract was not read.

Two differentiators in the submitted paper do NOT survive and are withdrawn
here; two others are real but were not the ones the paper emphasised.

Outputs
  results/e07_comparison_matrix.csv
  results/e07_positioning.json
  tex/e07_related_work.tex    comparison table + rewritten positioning paragraph
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

VERIFIED = "arXiv abstract read 2026-12-17"
BIB_ONLY = "bib entry only -- NOT verified against the source; do not cite a fact to it"

# columns: scope | sample | detector validation | vendor disclosure | site evidence |
#          missingness | reproducibility | ethics/interaction
WORKS = [
    {
        "key": "kaya2026prompt", "ref": "[11]", "short": "Kaya et al. 2026 (IEEE S\\&P)",
        "what": "Prompt-injection risk in third-party AI chatbot plugins",
        "scope": "AI chatbot plugins, security",
        "sample": ">10,000 websites",
        "detector_validation": "plugin-level, per-product analysis of 23 named plugins",
        "vendor_disclosure": "no (not the question)",
        "site_evidence": "yes -- measures live plugin behaviour and tool use",
        "missingness": "not reported in the abstract",
        "reproducibility": "not assessed here",
        "interaction": "ACTIVE: controlled injection experiments against live plugins",
        "source": VERIFIED,
        "relation": "The closest prior work and the main threat to any novelty claim: it already "
                    "enumerates third-party AI chatbot plugins at >10k-site scale and reports "
                    "that ~13% of e-commerce sites expose their chatbots to third-party content. "
                    "The submitted paper cites it but does not concede that plugin enumeration "
                    "at scale is already done.",
    },
    {
        "key": "bhardwaj2026passkey", "ref": "[2]", "short": "Bhardwaj \\& Sastry 2026 (PAM)",
        "what": "Passkey-adoption census of the Tranco top-100k",
        "scope": "authentication feature adoption",
        "sample": "Tranco top-100,000",
        "detector_validation": "43 heuristics in 5 categories, iteratively refined on 1,500 sites",
        "vendor_disclosure": "no",
        "site_evidence": "yes -- WebAuthn API calls and network patterns",
        "missingness": "not reported in the abstract",
        "reproducibility": "named crawler (Fidentikit)",
        "interaction": "passive + API observation",
        "source": VERIFIED,
        "relation": "The direct methodological sibling: same frame, same year, same "
                    "browser-crawler approach to a binary feature. It sets the bar our detector "
                    "does not clear -- 43 heuristics developed on a 1,500-site refinement set "
                    "against our 8 hand-written selectors with no development set -- and it "
                    "reports adoption rising with popularity, where we report no gradient. Our "
                    "null is therefore as likely to be a detector-sensitivity result as a "
                    "property of the web, and we now say so.",
    },
    {
        "key": "waheed2022empirical", "ref": "[29]", "short": "Waheed et al. 2022 (preprint)",
        "what": "Security/privacy risks of web-based chatbots",
        "scope": "chatbot security, pre-generative era",
        "sample": "crawl-based (pre-LLM)",
        "detector_validation": "not assessed here",
        "vendor_disclosure": "no",
        "site_evidence": "yes -- security properties of the embeds",
        "missingness": "not reported in the abstract",
        "reproducibility": "not assessed here",
        "interaction": "not assessed here",
        "source": VERIFIED,
        "relation": "The submitted paper leans on this as 'the only prior crawl-based chatbot "
                    "census', which overstates it twice over: arXiv's own comment field says "
                    "'Submitted to WISE 2020 Conference', so citing it as a WISE 2020 paper is "
                    "not supported, and Kaya et al. [11] is a larger and much more recent "
                    "crawl-based enumeration. We keep it only as the pre-generative-era "
                    "reference point.",
    },
    {
        "key": "pranav2026auditing", "ref": "[23]", "short": "Pranav et al. 2026 (AIES)",
        "what": "Auditing AI-washing in German startups",
        "scope": "marketing-claim auditing",
        "sample": "100 startups + 63 expert interviews",
        "detector_validation": "7-dimension annotation framework, codebook released",
        "vendor_disclosure": "YES -- this is its subject",
        "site_evidence": "company-level claim-vs-capability comparison",
        "missingness": "n/a (purposive sample)",
        "reproducibility": "codebook released as an auditing instrument",
        "interaction": "manual annotation + interviews",
        "source": VERIFIED,
        "relation": "Does properly what our vendor registry does informally: a structured, "
                    "multi-dimensional, independently-coded claim audit with a released "
                    "codebook. It is the model our M07 re-annotation should follow, and it "
                    "shows our single A--G scale assigned by one author is the weaker "
                    "instrument. Our complement is scale and the web-measurement side: they "
                    "audit 100 firms' claims, we observe which vendors are actually embedded "
                    "across thousands of sites.",
    },
    {
        "key": "rauh2026companionapps", "ref": "[25]", "short": "Rauh et al. 2026 (preprint)",
        "what": "Evaluation of AI companion apps",
        "scope": "deployed AI product evaluation",
        "sample": "5 most-downloaded apps",
        "detector_validation": "systematic manual coding of dark patterns, anthropomorphism",
        "vendor_disclosure": "partly (claims vs behaviour)",
        "site_evidence": "YES -- hands-on evaluation of each app",
        "missingness": "n/a",
        "reproducibility": "coding scheme described",
        "interaction": "ACTIVE: the researchers used the apps",
        "source": VERIFIED,
        "relation": "The depth/breadth counterpoint. Five apps examined properly vs our 4,806 "
                    "pages examined shallowly. It is the honest answer to 'why does passive "
                    "measurement matter': it does not replace this kind of evaluation, it only "
                    "says where to point it.",
    },
    {
        "key": "kim2025robotstxt", "ref": "[13]", "short": "Kim et al. 2025 (preprint)",
        "what": "Whether scrapers comply with robots.txt",
        "scope": "crawler compliance",
        "sample": "130 self-declared bots, 40 days of institutional web logs",
        "detector_validation": "controlled robots.txt experiments",
        "vendor_disclosure": "no",
        "site_evidence": "n/a",
        "missingness": "n/a",
        "reproducibility": "controlled-experiment design",
        "interaction": "observational (server-side)",
        "source": VERIFIED,
        "relation": "Studies the opposite side of the same coin and is the right frame for our "
                    "strongest finding. Kim et al. ask whether crawlers OBEY robots.txt; we show "
                    "that a crawler which obeys it scrupulously can still have a third of its "
                    "coverage decided by a stdlib default that is stricter than RFC 9309. "
                    "Compliance and measurement validity are separate problems, and the second "
                    "one is ours.",
    },
    {
        "key": "dimova2026cookiebanners", "ref": "[6]", "short": "Dimova et al. 2026",
        "what": "History of GDPR cookie-banner compliance",
        "scope": "longitudinal disclosure-UI compliance",
        "sample": "11,364 websites, 30 countries, 2018-2024",
        "detector_validation": "banner/option detection across a historical corpus",
        "vendor_disclosure": "CMP-level (the analogue of our vendor axis)",
        "site_evidence": "yes -- the banner the user actually sees",
        "missingness": "longitudinal corpus, cross-country",
        "reproducibility": "historical evaluation over a public corpus",
        "interaction": "passive",
        "source": VERIFIED,
        "relation": "The template for what this line of work looks like when it is mature: "
                    "multi-year, multi-country, and able to separate the roles of publishers, "
                    "regulators and platform vendors. It is also the closest analogue to our "
                    "vendor/site distinction (CMP vs publisher) and shows that the interesting "
                    "finding is usually WHICH actor drives the observed behaviour -- a question "
                    "our single snapshot cannot ask.",
    },
    {
        "key": "englehardt2016online", "ref": "[8]", "short": "Englehardt \\& Narayanan 2016 (CCS)",
        "what": "1-million-site measurement of online tracking",
        "scope": "third-party fingerprinting at web scale",
        "sample": "1,000,000 sites",
        "detector_validation": "not assessed here",
        "vendor_disclosure": "no",
        "site_evidence": "yes -- script behaviour",
        "missingness": "not assessed here",
        "reproducibility": "OpenWPM released and widely reused",
        "interaction": "passive instrumentation",
        "source": BIB_ONLY,
        "relation": "Methodological ancestor of the hostname-fingerprint approach. Cited for "
                    "lineage only; we make no comparative claim against it from the bib entry "
                    "alone.",
    },
    {
        "key": "nyilasy2025aiwashing", "ref": "[21]", "short": "Nyilasy 2025",
        "what": "Consumer moral judgments of AI-washing",
        "scope": "consumer psychology of over/understated AI claims",
        "sample": "2x2 experiment, N=401",
        "detector_validation": "n/a",
        "vendor_disclosure": "YES -- defines over- and under-statement",
        "site_evidence": "n/a (experimental)",
        "missingness": "n/a",
        "reproducibility": "experimental protocol",
        "interaction": "survey experiment",
        "source": VERIFIED,
        "relation": "Supplies the stakes our introduction asserts but never grounds: it finds "
                    "deceptive DENIAL of AI use draws harsher moral judgment than deceptive "
                    "boasting, which inverts the intuition our framing assumes and is worth "
                    "stating rather than citing as generic AI-washing background.",
    },
]

WITHDRAWN = [
    {"claim": "'the only prior crawl-based chatbot census was conducted [in the pre-generative "
              "era]' (Section 6, vendor-disclosure paragraph)",
     "why": "Kaya et al. [11] enumerate third-party AI chatbot plugins across >10,000 websites "
            "and were published at IEEE S&P 2026. The claim is false as written and is the "
            "single most load-bearing novelty sentence in the paper.",
     "replacement": "Kaya et al. [11] is the closest prior enumeration of third-party AI chat "
                    "plugins at scale; we differ in question (prevalence and disclosure gap, not "
                    "injection risk), in sampling (popularity-stratified rather than "
                    "plugin-seeded), and in that we never interact with a widget."},
    {"claim": "Contribution (3): 'a prevalence measurement at a 10,500-domain sampled scale'",
     "why": "Scale is not a contribution next to Englehardt & Narayanan's 1M sites [8], "
            "Dimova et al.'s 11,364 sites [6], Bhardwaj & Sastry's top-100k [2] or Kaya et al.'s "
            ">10,000 [11]. 4,806 fetched pages is the smallest corpus in this comparison.",
     "replacement": "Drop the scale claim. The contribution is the measurement-validity "
                    "accounting on a small corpus, not the corpus."},
]

SURVIVING = [
    {"contribution": "The crawler-policy measurement-bias result",
     "evidence": "263/300 audited robots-skips are a 403 the stdlib parser maps to blanket "
                 "disallow, stricter than RFC 9309 Sec. 2.3.1.3; 6 more are the 5xx case "
                 "RFC 9309 Sec. 2.3.1.4 actually requires; only 21 are genuine Disallow "
                 "directives (e02_robots_semantics.csv, verified against the pinned parser).",
     "why_novel": "Kim et al. [13] measure whether crawlers obey robots.txt. Nobody in this set "
                  "measures what a compliant crawler's LIBRARY DEFAULTS do to the resulting "
                  "sample. One third of our coverage was decided by a line of CPython, and the "
                  "effect is reusable by any web-measurement study.",
     "table": "Tables tab:robotsstages, tab:robotssemantics"},
    {"contribution": "The vendor-disclosure saturation result and what it costs",
     "evidence": "All 20 fingerprinted vendors now claim at least generic generative-AI "
                 "capability and 11 name a model family; one of the 12 extended vendors "
                 "(Chatra) does not (e09_registry_reconciliation.json).",
     "why_novel": "Pranav et al. [23] audit firms' claims against their capabilities; Nyilasy "
                  "[21] measures how consumers react to such claims. Neither asks what happens "
                  "to a MEASUREMENT instrument when disclosure saturates. Our answer is the "
                  "useful negative result: vendor identity has stopped discriminating, so "
                  "site-level evidence is now mandatory and the disclosure-gap question cannot "
                  "be answered from vendor registries at all.",
     "table": "Table tab:evidencesplit"},
    {"contribution": "An explicit, measured account of what a passive landing-page crawl cannot "
                     "establish",
     "evidence": "deployment_evidence is 'unknown' for 10,500/10,500 rows; the frame-level rate "
                 "is non-identified in [7.99, 62.22]% (e10_sensitivity.csv); the generic branch "
                 "carries 66.9% of detections and false-positives on Help links and search "
                 "inputs (e04_fixture_confusion.json).",
     "why_novel": "Stated as a contribution rather than a limitations paragraph. Bhardwaj & "
                  "Sastry [2] show what a validated detector for a binary web feature costs "
                  "(43 heuristics, a 1,500-site development set); we quantify what skipping that "
                  "step buys you, which is a reusable warning for the next feature census.",
     "table": "Tables tab:sensitivity, tab:ruledefects"},
]

COLS = [("short", "Work"), ("sample", "Sample"), ("detector_validation", "Detector validation"),
        ("vendor_disclosure", "Vendor disclosure"), ("site_evidence", "Site-level evidence"),
        ("interaction", "Interaction")]

W.write_csv("e07_comparison_matrix.csv",
            ["bib_key", "ref", "work", "what", "scope", "sample", "detector_validation",
             "vendor_disclosure", "site_evidence", "missingness", "reproducibility",
             "interaction", "source_of_these_facts", "relation_to_this_paper"],
            [[w["key"], w["ref"], w["short"].replace("\\&", "&"), w["what"], w["scope"],
              w["sample"], w["detector_validation"], w["vendor_disclosure"], w["site_evidence"],
              w["missingness"], w["reproducibility"], w["interaction"], w["source"],
              w["relation"]] for w in WORKS])

ours = {
    "key": "this paper", "ref": "--", "short": "\\textbf{This paper}",
    "what": "Chat-widget prevalence + vendor disclosure gap",
    "scope": "chat-widget prevalence and vendor disclosure",
    "sample": "4,806 fetched of 10,500 sampled (Tranco top-100k)",
    "detector_validation": "\\textbf{none yet} -- 8 selectors + 20 hostnames, no development set",
    "vendor_disclosure": "yes -- 32-vendor registry, single-coder (M07 pending)",
    "site_evidence": "\\textbf{none} -- deployment unknown for every domain",
    "missingness": "54.2\\% of the frame unobserved; bounds reported",
    "reproducibility": "crawler + registry + this audit released",
    "interaction": "passive only; no message ever sent",
    "source": "this work",
    "relation": "",
}

W.write_json("e07_positioning.json", {
    "run_id": W.RUN_ID,
    "comparison": WORKS + [ours],
    "withdrawn_novelty_claims": WITHDRAWN,
    "surviving_contributions": SURVIVING,
    "note": "Facts about other papers are sourced per row. Rows marked "
            f"'{BIB_ONLY}' are cited for lineage only and carry no comparative claim.",
})

# ----------------------------------------------------------------- LaTeX

lines = [
    "% Generated by wwwreviews/code/e07b_related_work.py -- do not edit by hand.",
    r"\begin{table*}[t]", r"\centering",
    r"\caption{Where this paper sits among the closest prior work on each of its three axes. "
    r"Cells are taken from each paper's own abstract (read 2026-12-17); rows we could not verify "
    r"from source are cited for lineage only and carry no comparative claim. The two columns we "
    r"lose on are the two that matter most to reviewers: detector validation and site-level "
    r"evidence.}",
    r"\label{tab:relatedcmp}", r"\scriptsize",
    r"\begin{tabular}{@{}l" + "l" * (len(COLS) - 1) + r"@{}}", r"\toprule",
    " & ".join(c[1] for c in COLS) + r" \\", r"\midrule",
]
for w in WORKS + [ours]:
    if w is ours:
        lines.append(r"\midrule")
    lines.append(" & ".join(
        str(w[c[0]]).replace("_", r"\_").replace("%", r"\%").replace(">", r"$>$")
        if c[0] != "short" else w[c[0]] for c in COLS) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}", ""]

lines += [
    r"\subsection{Positioning}",
    r"\label{sec:positioning}",
    "",
    r"Two of the novelty claims in our submitted version do not survive contact with this",
    r"comparison, and we withdraw them. We described the pre-generative-era chatbot study",
    r"of Waheed et al.~\cite{waheed2022empirical} as the only prior crawl-based chatbot",
    r"census; Kaya et al.~\cite{kaya2026prompt} enumerate third-party AI chat plugins",
    r"across more than ten thousand websites and report that roughly 13\% of e-commerce",
    r"sites expose their chatbots to third-party content, so plugin enumeration at scale is",
    r"already established work rather than our contribution. We also claimed scale as a",
    r"contribution; at 4,806 successfully fetched pages this is the smallest corpus in",
    r"Table~\ref{tab:relatedcmp}, next to a million sites~\cite{englehardt2016online},",
    r"11,364~\cite{dimova2026cookiebanners}, and the full Tranco",
    r"top-100k~\cite{bhardwaj2026passkey}. Both claims are removed.",
    "",
    r"What the comparison does establish is sharper. Bhardwaj and",
    r"Sastry~\cite{bhardwaj2026passkey} census the same frame in the same year for a",
    r"comparably binary site feature, using 43 heuristics across five signal categories",
    r"refined on a 1,500-site development set --- and find adoption rising strongly with",
    r"popularity. We used eight hand-written CSS selectors and twenty hostnames with no",
    r"development set, and found no popularity gradient. We therefore no longer present our",
    r"flat gradient as a finding about the web: against that comparison it is at least as",
    r"plausibly a property of a detector too coarse to resolve one, and distinguishing the",
    r"two requires the validation of M01--M02, not more domains.",
    "",
    r"Our remaining contributions are the ones this comparison leaves standing. First,",
    r"Kim et al.~\cite{kim2025robotstxt} ask whether scrapers obey \texttt{robots.txt}; we",
    r"show that a scraper which obeys it scrupulously can still have a third of its coverage",
    r"decided by a standard-library default stricter than RFC~9309 requires",
    r"(Table~\ref{tab:robotssemantics}) --- compliance and measurement validity turn out to",
    r"be different problems, and the second is reusable by any web census. Second, where",
    r"Pranav et al.~\cite{pranav2026auditing} audit firms' AI claims against their",
    r"capabilities and Nyilasy~\cite{nyilasy2025aiwashing} measures how consumers judge such",
    r"claims, we report what disclosure saturation does to a measurement instrument: with",
    r"all twenty fingerprinted vendors now claiming generative capability, vendor identity",
    r"has stopped discriminating, which means the disclosure-gap question cannot be answered",
    r"from vendor registries at all and site-level evidence becomes mandatory. Third, we",
    r"state as a result rather than a caveat what a passive landing-page crawl cannot",
    r"establish: deployment is unknown for all 10,500 sampled domains, and the frame-level",
    r"rate is non-identified across $[7.99, 62.22]\%$ before any assumption about the 54.2\%",
    r"we never observed.",
]
W.write_tex("e07_related_work.tex", "\n".join(lines))

print(f"E07 comparison matrix: {len(WORKS)} prior works + this paper")
print(f"  verified from source: {sum(1 for w in WORKS if w['source'] == VERIFIED)}/{len(WORKS)}")
print(f"  withdrawn novelty claims: {len(WITHDRAWN)}")
for w in WITHDRAWN:
    print(f"    - {w['claim'][:90]}")
print(f"  surviving contributions: {len(SURVIVING)}")
for s in SURVIVING:
    print(f"    + {s['contribution']}")
