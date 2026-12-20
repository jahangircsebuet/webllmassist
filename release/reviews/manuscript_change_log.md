# Manuscript change log

**Baseline:** `writeup/webllmassist.tex` (10,500-domain version, treated as the submission of
record). **Run ID:** `wwwreviews-2026-12-17`.

Every entry below is either **PROPOSED** (drafted in `wwwreviews/tex/`, not yet applied to
`writeup/webllmassist.tex`) or **APPLIED**. Nothing has been applied: the manuscript source is
untouched, so the authors can review each change before it lands. No numbers in the manuscript
were edited by this work.

## Drafted replacement text

| File | Replaces | Status |
|---|---|---|
| `tex/e05_abstract_revised.tex` | the abstract | PROPOSED |
| `tex/e08_intro_revised.tex` | Section 1 and its four subsections | PROPOSED |
| `tex/e05_estimands.tex` | new subsection, to precede Section 6 | PROPOSED |
| `tex/e06_rqs_contributions.tex` | Section 1.5 | PROPOSED |
| `tex/e07_related_work.tex` | Section 2 positioning + new comparison table | PROPOSED |
| `tex/e08_workflow_figure.tex` | **new** Figure in Section 4 (none existed) | PROPOSED |
| `tex/e02_robots_tables.tex` | Tables 7 and 8 | PROPOSED |
| `tex/e03_codebook.tex` | new appendix codebook | PROPOSED |
| `tex/e04_rules_appendix.tex` | new appendix rule listing | PROPOSED |
| `tex/e09_registry_tables.tex` | Tables 9, 12, 13 | PROPOSED |
| `tex/e10_sensitivity.tex` | new Section 6 sensitivity table | PROPOSED |
| `tex/e11_limitations.tex` | the Limitations subsection | PROPOSED |
| `tex/e05_claim_changes.tex` | response-letter table (not for the paper body) | PROPOSED |

## Claim changes

Full table with verbatim original wording in `results/e05_claim_changes.csv`. Summary:

| ID | Location | Change | Direction |
|---|---|---|---|
| C01 | Abstract | "separating confirmed/probable generative deployments from behaviorally-inferred ones" → the pipeline produces no behavioural evidence and confirms no deployment | **narrowed** |
| C02 | Abstract | "chat-widget prevalence of 17.5%" → "our detector fires on 17.5% of successfully fetched landing pages" | **narrowed** |
| C03 | Abstract, Sec 6 | "no clear effect of site popularity" → "no monotone association; the interval bounds a hidden effect rather than excluding one" | **narrowed** |
| C04 | Abstract, Conclusion | "corrected prevalence estimate of ~16.2%" → labelled a **projection** from a later snapshot | **narrowed** |
| C05 | Table 11, Sec 6 | 5.78% as a de facto floor → "a second, narrower unvalidated detector; can err in either direction" | **narrowed** |
| C06 | Method | "F → treat as traditional/no-widget" → "predicted negative; recall unmeasured" | **narrowed** |
| C07 | Table 1 | "Level A (of fetched) 224" → reworded as a count of *vendors* attributed, not of sites | **narrowed** |
| C08 | Conclusion | "measuring generative-AI chat-widget prevalence" → "measuring chat-widget signals" | **narrowed** |
| C09 | Abstract, Contribution 5 | robots finding re-described: 403 skip is a **conservative deviation from RFC 9309**, the 6 5xx are **RFC-mandated**, and the mechanism is `can_fetch()`'s `last_checked` guard, not `disallow_all` | **corrected** |
| C10 | Title / Sec 3 | frame stated explicitly (Tranco top-100k minus two name filters) | **clarified** |
| C11 | Sec 6.1 | "What the denominator is made of" → "Crawl Coverage and Missingness" | **clarified** |
| C12 | Abstract, Conclusion | revision-log passage and the G0–G12/46-analysis paragraph deleted | **removed** |

## Withdrawn claims

1. **"The only prior crawl-based chatbot census"** (Sec 6). False: Kaya et al. enumerate
   third-party AI chat plugins across >10,000 websites. Withdrawn and replaced with an
   explicit positioning against that work.
2. **Contribution (3), scale.** 4,806 fetched pages is the smallest corpus among the
   comparable censuses. Withdrawn; the measurement survives as a reported quantity.
3. **"Independently-researched" vendor registry** (Contribution 4, Sec 4.4). One author
   assigned all 32 levels with no second coder and no agreement statistic. Rescoped to
   "single-coder registry, independent re-annotation outstanding (M07)".
4. **Contribution (6), the analysis suite.** A list of chart types is not a contribution; the
   findings inside it move into Run Integrity and the plots to the appendix.

Six contributions become four (`results/e06_contribution_audit.json`). RQ3 becomes post-hoc
robustness analysis **R1**; the revision states that no part of the study was preregistered.

## Numbers: unchanged, added, corrected

**Unchanged** — all 256 checked values from Tables 1–14 and the abstract reproduce exactly
from the raw records (`baseline_reconciliation.csv`, 0 mismatches). No headline number moves.

**Added** (new quantities, all computed from the stored records):

| Quantity | Value | Source |
|---|---|---|
| Non-identified bounds on the frame-level rate | [7.99, 62.22]% | `results/e10_sensitivity.csv` |
| Popularity association | OR 0.902 per decade of rank, 95% CI 0.769–1.057 | `results/e10_sensitivity.json` |
| Excl. 27 anomalous-host generic-only positives | 812/4,806 = 16.90% | `results/e10_sensitivity.csv` |
| Excl. all 121 anomalous-host domains | 780/4,685 = 16.65% | same |
| Extended-rescan alternative detector | 854/4,806 = 17.77% (+0.31 pp) | `results/e09_registry_reconciliation.json` |
| Distinct vendors detected across both dictionaries | **21** (13 original + 8 extended) | same |
| Eligible frame after both name filters | 93,761 of 100,000 | `results/e04_filter_audit.json` |
| Fixture false-positive rate, clear negatives | 4 of 10, all generic-branch | `results/e04_fixture_confusion.json` |
| Vendor attributions replayable from the released record | 270 of 278 | `results/e04_rule_registry.json` |
| Generic firings recoverable | **0 of 561** | same |
| arXiv references with wrong author given names | 8 of 16 | `results/e07_citation_verification.csv` |

**Corrected** (submitted statements that were wrong, found by this audit, not by review):

| Submitted | Correct | Where |
|---|---|---|
| Table 12 pairs 32 registry vendors with 278 sites | the 278 sites come from the 20-vendor dictionary only; 21 vendors detected overall | `tex/e09_registry_tables.tex` |
| 5xx robots responses are a second `disallow_all` conflation | 5xx exclusion is **required** by RFC 9309 §2.3.1.4; the mechanism is the `last_checked` guard | `tex/e02_robots_tables.tex` |
| The 263/10 vs 262/11 difference reads as a table conflict | one domain re-observed 2.5 h later; both tables are correct | `tex/e02_robots_tables.tex` |
| "Level E" cited as a vendor-hierarchy level in Sec 8 | row-level `E` = generic DOM evidence; no such vendor level exists | `tex/e03_codebook.tex` |
| 8 references' author given names | per `results/e07_refs_corrected.bib` | `writeup/refs.bib` |

## Newly disclosed limitations

Drafted in `tex/e11_limitations.tex`:

1. The detector is not validated; no precision/recall/F1 exists.
2. 54.2% of the frame was never observed; the frame-level rate is non-identified.
3. Site-level deployment is `unknown` for all 10,500 domains.
4. The vendor registry is single-coder.
5. **`IB-001`'s `nic.` term silently removed every `*clinic.*` domain from the frame**, so
   healthcare is under-represented by construction — must be stated before any sector claim.
6. Three detector defects found and reported, not fixed (order-dependent attribution,
   25-host truncation, unanchored substring matching).
7. Four provenance gaps: Tranco list ID unrecorded, no exclusion log, generic selector
   firings never logged, browser/interpreter versions unpinned.

## Requires author decision before anything is submitted

- **Tranco list ID** — not recoverable from the repository; the frame is not reproducible
  without it.
- **OpenReview abstract** — reportedly still describes the 3,000-domain study (16.8%,
  1,330 fetched). No OpenReview state was read or modified. Venue revision policy and author
  authorization required.
- **`refs.bib`** — apply `results/e07_refs_corrected.bib` for the 16 arXiv entries; the 15
  non-arXiv entries still need a manual publisher check.
- **Whether 854/4,806 is reported at all**, and whether the withdrawn novelty claims are
  withdrawn in the rebuttal text or only in the revised manuscript.
- **Camera-ready reminders** (no action on the review copy): `acmart` options
  `[sigconf,review,anonymous]` and the disabled `printacmref` must be restored.

---

# Addendum — changes from the Medium and Hard tasks

Added 2026-12-17. Status unchanged: **nothing has been applied to
`writeup/webllmassist.tex`.** All drafted text lives in `wwwreviews/tex/` for author review.

## Additional drafted text

| File | Replaces / adds | Status |
|---|---|---|
| `tex/m03_hubspot.tex` | new Section 6 subsection + strict-vs-loose table | PROPOSED |
| `tex/m04_hostname.tex` | the "we flag one anomaly we have not explained" paragraph | PROPOSED |
| `tex/m09_missingness.tex` | the popularity/missingness discussion in Section 6 | PROPOSED |
| `tex/h01_disclosure_gap.tex` | new subsection (the paper has no equivalent) | PROPOSED |
| `tex/h03_sector.tex` | new subsection answering EEEn's sector request | PROPOSED |
| `tex/h04_policy_bias.tex` | new Section 7 subsection generalising the robots finding | PROPOSED |
| `tex/m10_evidence_summary.tex` | baseline-vs-revised table for the response letter | PROPOSED |

All 20 fragments compile under `tectonic` (verified together in one document).

## Additional claim changes

| ID | Location | Change | Direction |
|---|---|---|---|
| C13 | Table 9/11, Section 6 | "HubSpot — 143 sites" → 143 attributions, of which **44** carry a chat-specific host and **94** only a platform/tracking host | **narrowed** |
| C14 | Table 1, Section 6 | Level A/C counts gain a strict-fingerprint companion: **224 → 117** Level A under the strict pass | **qualified** |
| C15 | Section 6 anomaly paragraph | "unexplained... we were unable to confirm its purpose" → classified as an advertising/conversion-tracking resource; the apparent association with detection is confounding (OR 4.76 → 1.14) | **corrected** |
| C16 | Section 4.2 / Ethics | **NEW disclosure**: robots.txt was respected for wildcard groups but a group naming our crawler was silently ignored, because the matched UA token is `mozilla` | **disclosed** |
| C17 | Section 6 decile discussion | "no clear effect of popularity" → OR 0.902/decade [0.769, 1.057], no nonlinearity, with the composition-shift result alongside | **quantified** |
| C18 | Section 6.1 | missingness narrative → IPW diagnostics (AUC 0.52, ESS 4,797/4,806) and a tipping-point analysis | **quantified** |
| C19 | Discussion | **NEW**: the disclosure gap is unidentifiable on these artifacts for 98.1% of fetched pages | **disclosed** |
| C20 | Method, Section 4.1 | **NEW**: the frame is not sector-neutral — `IB-001` removed all 16 `*clinic.*` domains pre-crawl | **disclosed** |

## Additional corrections (submitted statements that were wrong)

| Submitted | Correct | Where |
|---|---|---|
| 143 HubSpot sites presented as chat detections | 44 carry a chat-specific host; HubSpot's own docs say the tracking code does not install chat | `tex/m03_hubspot.tex` |
| `bzrcdn.openai.com` "unexplained" | ad/conversion-tracking class; association is confounding | `tex/m04_hostname.tex` |
| "robots.txt respected, not bypassed" | true for wildcard groups, **false for named groups** | `tex/h04_policy_bias.tex` |

## Numbers added by the Medium/Hard tasks

| Quantity | Value | Source |
|---|---|---|
| HubSpot attributions with a chat-specific host | 44 of 143 | `results/m03_fingerprint_tiers.json` |
| Vendor branch, strict | 171/4,806 = 3.56% | same |
| Combined detection, strict | 732/4,806 = 15.23% (a **lower bound**) | same |
| Level A attributions, strict | 117 (from 224) | same |
| `bzrcdn.openai.com` detection OR, unadjusted → adjusted | 4.76 [3.31, 6.86] → 1.14 [0.75, 1.72] | `results/m04_hostname_provenance.json` |
| Co-occurrence profile similarity (ad vs chat hosts) | 0.881 vs 0.674 | same |
| Popularity OR per decade of rank | 0.902 [0.769, 1.057] | `results/m09_missingness.json` |
| Robots-skip ~ rank / error ~ rank | OR 1.23 [1.12, 1.36] / 0.77 [0.69, 0.85] | same |
| IPW shift; fetch-model AUC; Kish ESS | 0.034 pp; 0.52; 4,797/4,806 | same |
| Tipping point for a 12.5% frame rate | unobserved at 8.3% | same |
| Frame coverage under an RFC 9309 policy | 45.8% → 74.6% | `results/h04_policy_benchmark.json` |
| Domains whose robots response carries publisher intent | 21/300 = 7.0% | same |
| Pages with any site-level AI signal | 92/4,806 = 1.9%; chat-specific: 4 | `results/h01_site_evidence.json` |
| Unidentifiable fraction (disclosure gap) | 98.1% | same |
| Frame removed by the two name filters | 6,239 of 100,000 | `results/m08_filter_frames.json` |
| Indefensible removals (floor) | 97 | same |
| Registry records with no date | 31 of 32 | `results/m07_registry_provenance.json` |

## Newly disclosed limitations (added to `tex/e11_limitations.tex`'s list)

8. **A robots.txt group naming our crawler was never honoured.** Ethics disclosure; impact
   unquantifiable from stored records because robots bodies were not retained.
9. **The strict-fingerprint result can only subtract.** `detect()` discarded the generic-DOM
   result whenever a vendor matched, so 732/4,806 is a lower bound, not an estimate.
10. **The disclosure gap is unidentifiable on these artifacts** — no HTML, no text, no
    screenshot, no resource paths.
11. **Sector analysis is blocked twice over**: a non-neutral frame, and a provisional labeller
    confounded with fetch success.
12. **Missingness cannot be adjusted for** with the covariates collected (AUC 0.52).

## Still requires author decision

Unchanged from above, plus:

- **Two human annotators** for M01 (500 domains), M07 (32 vendors) and H01 (311 sites).
  Everything else for those tasks is built, tested and waiting.
- **Collection protocol sign-off** for M05's 300-domain recovery and H02's 5,394-domain queue.
  Both specify the four client fixes that must land first (status logging, product-token
  matching, consistent fail-closed behaviour, unique-domain termination).
- **Whether to report the strict-fingerprint figures in the main text** or as a sensitivity
  analysis. We draft them as the latter.
