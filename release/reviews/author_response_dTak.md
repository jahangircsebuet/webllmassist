<!--
INTERNAL HEADER -- not part of the 5,000-character response. The submission
form counts everything outside HTML comments; check it with
    python3 wwwreviews/code/response_chars.py

Before sending:
 1. Section numbers refer to the compiled writeup/revised.tex. Re-verify with
    python3 wwwreviews/code/section_numbers.py --check
 2. The weakness headings come from the review traceability in
    WebLLMAssist_WWW2027_Review_Address_Action_Plan.md, not from dTak's
    verbatim text. Check each against what the reviewer actually wrote.
Companion letters: author_response_{EEEn,bXTg,Vm2q}.md
-->

**Response to Reviewer dTak**

Thank you. You were right on novelty and right on the citations, and checking the papers you named turned up a larger problem than the three references themselves.

**W1. Novelty and the cited originals.** We withdraw two claims (§1, §2.2). We called the pre-generative study of Waheed et al. the only prior crawl-based chatbot census; Kaya et al. [11] enumerate AI chat plugins across more than 10,000 sites, so plugin enumeration at scale is established work, not ours. We also claimed scale: at 4,806 fetched pages this is the smallest corpus in the new comparison table (Table 8). Checking the originals found eight of sixteen arXiv references carrying wrong author given names, including all three you named — [11] is Yigitcan Kaya, Anton Landerer, Michelle Zimmermann; [23] is A Pranav, Luke Hartmann, Anne Lauscher; [25] is Matias Duran, Caoilfhionn Ní Dheoráin, Syrine Enneifer, Siddharth D. Jaiswal. All are corrected. The comparison also sharpened a weakness we had not seen: Bhardwaj and Sastry census the same frame in the same year with 43 heuristics tuned on a 1,500-site development set, and find adoption rising with popularity. We used eight selectors with no development set and found no gradient, so we no longer present that flat gradient as a finding about the web — a detector too coarse to resolve one is at least as plausible (§2.2, §6.7).

**W2. RQ3 is post hoc.** Conceded. It was added after collection, prompted by a defect we found in this paper's own earlier audit. It is now R1, a post-hoc robustness analysis, and the paper states plainly that no part of the study was preregistered (§1).

**W3. How was the hierarchy derived, and was it independently verified?** Conceded, and the wording is corrected while the re-coding stays outstanding (§4.4). One author assigned all 32 levels in October 2026 with no second coder, no released codebook and no agreement statistic; "independently researched" meant independent of the sample's detections, not independently coded. Thirty-one of 32 records carry no date. Each record does hold a source URL and a quoted snippet, so a second coder can adjudicate the same material; a codebook, blinded worksheets and a weighted-κ scorer are released and need two assessors (§8.3). Where a re-coding would bite: HubSpot alone carries 143 of 278 vendor detections at Level A, so moving it to C would drop Level A from 224 to 81.

**W4. The keyword filter and its manual correction.** Both regexes are reproduced, and their effect is measured rather than described as best-effort: 6,239 of 100,000 domains removed, 93,761 eligible, at least 97 removals indefensible from the name alone (§4.1, App. A). One pattern is systematic — "nic." matches inside "clinic.", so every *clinic.* domain in the frame was deleted before the crawl. The edit history is not recoverable, since neither sampler logs its decisions, so we cannot establish whether the list changed mid-study, and we say so rather than assert the counts were unaffected. A second provenance defect surfaced in the same audit: our Tranco list is not a standard Tranco list. It ranks gtld-servers.net second where every published list ranks it in the thirties, so it was custom-configured and is not reproducible from the citation. We report it as an open defect.

**W5. Why were the 195 omitted domains never checked?** They have been now (§6.5). All 300 affected domains — 195 never attempted, 105 lost to a crash burst — were attempted; 197 fetched, and the rest are recorded as not observed with a reason, counted as negatives nowhere. Attempt coverage is 100%. The recovery also exposed something we had missed: the manifest is decile-sorted, so the 195 are exactly its last rows, making the truncation perfectly confounded with decile 10 — the lowest-prevalence stratum. Decile 10 coverage rises from 36.8% to 49.1%. We report the recovery as a separate dated cohort and deliberately do not compare its pooled rate with the original, which is a different stratum mix two months and one browser build apart.

**W6. "Level E" and appendix-first flow.** Row-level E was never a vendor level; it meant "generic selector only". The two namespaces are separated and the term is defined away (§3.1, App. B). The pipeline figure has moved from the appendix into the methodology (Figure 1, §4), results are reorganised around the questions, §6.1 is renamed Crawl Coverage and Missingness, and the abstract's revision-log language and the roadmap paragraph in the conclusion are deleted.
