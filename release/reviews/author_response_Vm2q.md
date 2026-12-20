<!--
INTERNAL HEADER -- not part of the 5,000-character response. The submission
form counts everything outside HTML comments; check it with
    python3 wwwreviews/code/response_chars.py

Before sending:
 1. Section numbers refer to the compiled writeup/revised.tex. Re-verify with
    python3 wwwreviews/code/section_numbers.py --check
 2. The weakness headings come from the review traceability in
    WebLLMAssist_WWW2027_Review_Address_Action_Plan.md, not from Vm2q's
    verbatim text. Check each against what the reviewer actually wrote.
Companion letters: author_response_{EEEn,bXTg,dTak}.md
-->

**Response to Reviewer Vm2q**

Thank you. The statistical points are conceded in full, and they are why the paper now reports effect sizes and bounds where it reported overlapping intervals.

**W1. Generic-only detections, and selectors that are not validated.** Agreed. 561 of 839 detections (66.9%) come from eight CSS selectors, and on hand-built fixtures four of ten clear negatives are false positives, every one from that branch (§6.2). The headline is rescoped to an observed detector-positive rate, and no precision, recall or F1 appears until human labels exist (§8.3). On transparency, the full rule set is released with identifiers and the per-page records say which rules fired (App. A). That audit also found three defects in the shipped detector, which we disclose rather than silently fix, because fixing them would move the numbers this paper reports (§4.2): the vendor loop iterates a set and breaks on first match, so 10 multi-vendor pages get an arbitrary vendor; stored host lists cap at 25 entries, and on 8 pages the attribution cannot be re-derived; and fingerprints are substring tests, though all three matches here are benign vendor infrastructure. A fourth is a logging gap with the same effect — which generic selector fired was never written down, so none of the 561 generic firings can be replayed.

**W2. The hierarchy is ambiguous; no site-level evidence.** The three-axis schema replaces it (§3.1), and it is enforced rather than asserted: no row may carry a vendor disclosure without a vendor attribution, and deployment evidence is "unknown" everywhere. The old namespace held two constructs at once — D meant both "a vendor host matched" and "the vendor is non-committal" — and row-level E was never a vendor level at all (App. B). The site axis is empty, and we now say so with a measurement: we stored hostnames, a 200-character title and the verdict, with no HTML, text, screenshot or resource paths, and 98.1% of fetched pages carry no site-level signal of any kind (§6.9).

**W3. The extrapolation, popularity bias and missingness.** The 16.2% is relabelled a projection (estimand E4), not a corrected measurement: its interval contains the observed 17.5%, it compounds two separately estimated rates, and it addresses only the robots-skipped stratum, leaving the errored and never-attempted domains untouched (§3.2). RQ3 itself is demoted to a post-hoc robustness analysis, and the paper states that nothing was preregistered (§1).

Popularity is now an effect size rather than an overlapping-interval argument: OR 0.902 per decade of rank [0.769, 1.057], no nonlinearity (p = 0.51), decile trend 0.983 [0.957, 1.009]. We read the interval as a bound on how large a hidden effect could be, not as evidence of none — and a same-year census of the same frame, with a validated detector, does find a gradient (§6.7).

On missingness: its composition shifts with rank even though its rate does not, weighting moves the estimate by 0.034 points because the fetch-success model's AUC is 0.52, and the frame-level rate is non-identified across [7.99, 62.22]% (§6.6). We report the weighting null not as reassurance but as evidence that our covariates cannot detect whether missingness is ignorable: WAF configuration, CDN vendor and hosting region are not in our data. All 300 previously unmeasured domains have now been attempted, so attempt coverage is 100% (§6.5).

**Two disclosures no reviewer asked for.** A robots.txt group naming our own crawler was silently ignored for the whole original crawl: urllib.robotparser reduces a User-Agent to the token before the first "/", and ours starts "Mozilla/5.0", so the token matched was "mozilla" (§4.3, §8.1). Our claim that robots.txt was respected holds for wildcard groups and fails for named ones. Separately, the robots finding is re-described, not retracted: the 401/403 skip is a library default stricter than RFC 9309, and the 5xx skips are RFC-mandated, so we withdraw our description of them as a second conflation. Under a conformant policy, frame coverage would rise from 45.8% to 74.6% (§7).

**W4. Contributions, abstract, audience, writing.** Six contributions become four, each tied to the section that evaluates it, and two novelty claims are withdrawn outright (§1). The abstract is rewritten without its revision-log language. The introduction is restructured as problem, stakes, difficulty, prior gap, method and contributions; it opens with a concrete misreading of the kind this paper is about, and names both intended audiences and the decision each faces (§1). The pipeline figure has moved from the appendix into the methodology (Figure 1, §4), §6.1 is renamed Crawl Coverage and Missingness, and the unimplemented roadmap paragraph in the conclusion is deleted.
