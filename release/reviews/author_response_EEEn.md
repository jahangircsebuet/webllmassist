<!--
INTERNAL HEADER -- not part of the 5,000-character response. The submission
form counts everything outside HTML comments; check it with
    python3 wwwreviews/code/response_chars.py

Before sending:
 1. Section numbers refer to the compiled writeup/revised.tex. Re-verify with
    python3 wwwreviews/code/section_numbers.py --check
 2. The weakness headings come from the review traceability in
    WebLLMAssist_WWW2027_Review_Address_Action_Plan.md, not from EEEn's
    verbatim text. Check each against what the reviewer actually wrote.
Companion letters: author_response_{bXTg,dTak,Vm2q}.md
-->

**Response to Reviewer EEEn**

Thank you. Three of your points changed the paper rather than its wording.

**W1. No ground truth for the generic heuristic.** Agreed, and we have not closed it. We can now say how much weight that branch carries: 561 of 839 detections (66.9%) come from eight CSS selectors with no vendor evidence (§3.2, estimand E3). Run against hand-built fixtures, the shipped detector turns four of ten clear negatives into false positives, all from that branch — a "Help" link, a knowledge-base search box, a WhatsApp link, and an element whose id merely contains "chat" (§6.2). Fixtures are not the web, so this shows the kind of error, not a precision figure. We therefore report the headline as an observed detector-positive rate, not prevalence (§3.2). A 500-domain blinded sample, a codebook and a design-weighted estimator are built and released; they need two human annotators (§8.3). Until those labels exist, no precision, recall or F1 appears anywhere in the paper.

**W2. Vendor claims are not evidence of deployment.** Fixed structurally. Detection, vendor disclosure and site deployment are now three separate fields (§3.1), and deployment evidence is "unknown" on all 10,500 rows — checked by a test, not promised in prose. The Level A/C rows have left the cohort-flow table, because they count vendors attributed to pages, not sites running generative AI. This is now a finding rather than a caveat: all 20 fingerprinted vendors claim generative capability, so vendor identity tells you almost nothing about a particular deployment, and the vendor registry we built to answer the disclosure-gap question cannot answer it (§6.8).

**W3. Coverage and representativeness.** Every sampled domain now has an outcome. We attempted all 300 that had none and fetched 197, so the "no recorded outcome" row is retired (§6.5). Fetch coverage is 47.7%, and we bound what that leaves open instead of glossing it: without assumptions the frame-level rate sits anywhere in [7.99, 62.22]% (§6.6). Weighting moves the estimate by 0.034 points because the fetch-success model's AUC is 0.52. We report that as evidence our covariates cannot tell whether missingness is ignorable — the things that plausibly drive it, such as WAF configuration and hosting region, are not in our data — not as reassurance (§6.7).

**W4. Sector adoption and user-facing transparency.** We report sector coverage and withhold sector rates, for two reasons that are themselves results (§6.10).

The frame is not sector-neutral. Our infrastructure filter term "nic." matches inside "clinic.", so every *clinic.* domain in the top-100k — Mayo Clinic, Cleveland Clinic and 14 others — was deleted before the crawl ran (§4.1). Weighting cannot repair a frame, so a healthcare rate computed here would be computed on a frame with much of healthcare removed.

And our first automatic sector labeller was confounded with fetch success: it read the page title, which exists only for pages we fetched, so having a label and having been fetched were the same event. All eight sectors then sat above "unknown" on fetch rate, a 40.7-point gap. Labelling from the domain name alone removes that (0.4-point gap) but reaches only 6.3% of the frame, leaving cells of five and ten domains.

User-facing transparency needs the site-evidence axis, and §6.9 reports that 98.1% of fetched pages carry no site-level signal of any kind. We would rather report that than a rate built on a skewed frame and unchecked labels.

**Outstanding.** Detector precision and recall need two human annotators; site-level evidence needs new collection that stores rendered text, a screenshot and resource paths; sector labels need human checking over a repaired frame. Each instrument is built and released, and we have substituted no model or simulation for human judgement (§8.3).
