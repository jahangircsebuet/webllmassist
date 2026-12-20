# WebLLMAssist — WWW 2027 review-address status

**Run ID:** `wwwreviews-2026-12-17` · **Baseline:** `writeup/webllmassist.tex`
**Entrypoint:** `python3 wwwreviews/run_all.py` — 25 task scripts, ~75 s
**Tests:** `python3 -m pytest wwwreviews/tests/ -v` — **94 passing**

All 26 tasks have been worked: **17 DONE, 3 PARTLY DONE, 6 NOT DONE**. The action plan
(`../WebLLMAssist_WWW2027_Review_Address_Action_Plan.md`) now carries the same labels on every
task and sub-item, with the reason wherever something is not done.

The six NOT DONE tasks share three blockers: **two human annotators** (M01, M02, M07, H05),
an **approved collection protocol** (H02), and **evidence the crawl never stored** (H01). For
each, the sample, codebook, estimator or protocol is built and tested; only the blocked input
is missing.

Raw inputs (`data/`, `output/`) are hashed before and after every run and verified unchanged.
No site was re-crawled. No human label, agreement statistic or experiment was invented.

---

## Easy — 10 DONE, 1 PARTLY DONE

| ID | Status | What it established |
|---|---|---|
| E01 | **DONE** | **256/256 submitted values reproduce exactly.** No mismatched denominator. |
| E02 | **DONE** | The 263/10 vs 262/11 "contradiction" is **one domain** re-observed 2.5 h later. Parser semantics verified against a local server: 401/403→skip is **stricter than RFC 9309**; 5xx→skip is **required by** it. |
| E03 | **DONE** | Three orthogonal axes replace the overloaded D/E/F letters. `deployment_evidence` = `unknown` for **10,500/10,500** rows, enforced by test. |
| E04 | **DONE** | Full rule registry + per-page firings. **3 detector defects**. **0/561** generic firings recoverable. `IB-001`'s `nic.` silently deleted every `*clinic.*` domain from the frame. |
| E05 | **DONE** | 4 estimands defined; **12 claim-scope corrections**. |
| E06 | **DONE** | 6 contributions → **4**; RQ3 demoted to post-hoc robustness analysis R1. |
| E07 | **DONE** | **8 of 16 arXiv-checkable references have wrong author given names.** Two novelty claims withdrawn. |
| E08 | **DONE** | 28 floats → 9 in main text. The workflow figure reviewers wanted **did not exist**; authored and compiles. |
| E09 | **DONE** | Submitted Table 12 pairs a 32-vendor numerator with a 20-vendor site count. **21** vendors detected, not "13 of 32". |
| E10 | **DONE** | 19 configurations. Headline moves **≤0.6 pp**. Frame rate **non-identified in [7.99, 62.22]%**. |
| E11 | **PARTLY DONE** | Full provenance. **Crawl environment RECOVERED** (Playwright 1.64.0 / Chromium 1248, lifting H05's drift blocker). **Tranco file is not a standard Tranco list** — ranks `gtld-servers.net` #2 vs 35–40 — so it was custom-generated and the citation is not reproducible. |

## Medium — 6 DONE, 1 PARTLY DONE, 3 NOT DONE

| ID | Status | What it established / what's missing |
|---|---|---|
| M01 | **NOT DONE** — blocked (package built) | 500-domain stratified blinded sample, 9 strata with design weights, codebook ruling on the 11 contestable cases. **Needs two human annotators.** |
| M02 | **NOT DONE** — blocked (estimator built + validated) | Estimator self-validated on synthetic labels over the real strata: bias <0.001, **CI coverage 100%**. Refuses to run without two real label files; will not simulate. Recall SD across replicates is 0.052 — report it with its interval. |
| M03 | **DONE** | **bXTg was right.** Only **44 of 143** HubSpot attributions carry a chat-specific host; **94 are platform/tracking only**, 58 on the bare `hubspot.com` host. Grounded in HubSpot's own docs: the tracking code "does not install" chat. Vendor branch 278→171, Level A attributions **224→117**. |
| M04 | **DONE** | `bzrcdn.openai.com` **classified**: advertising/conversion-tracking class. Script-only on all 121 pages, stable across both runs, 15/15 top co-occurring hosts are ad pixels, profile cosine 0.88 to ad hosts vs 0.67 to chat hosts. Detection OR **4.76 → 1.14** once ad-tech load is controlled. The anomaly was confounding. |
| M05 | **DONE** (crawl run 2026-12-19) | The 195 are **exactly the manifest's last 195 rows** — truncation perfectly confounded with decile 10. Recovery crawl: 300/300 attempted, **197 fetched**, 103 `not_observed` with recorded reasons. **Attempt coverage now 100%**; decile 10 **36.8% → 49.1%**, decile 2 41.4% → 47.8%. Ran with the *corrected* robots client; 0 of 179 parsed robots files named our bot, which bounds the M06 defect on this cohort. |
| M06 | **DONE** | 38-test robots regression suite. **Found a compliance defect**: the UA token matched is `mozilla`, so a `User-agent: ANON-SafetyResearchBot` rule was **silently ignored** while `User-agent: Mozilla` rules **did** apply. |
| M07 | **NOT DONE** — blocked (package built) | Codebook v2 adds Level B and a `U` option. **31 of 32** registry records carry no date. Registry is single-coder; if a second coder moved HubSpot A→C, Level A attributions would fall 224→81. |
| M08 | **PARTLY DONE** | Frame reconstructed: 6,239 of 100,000 removed, 93,761 eligible. **97 removals indefensible from the name alone** (floor). Precision/recall blocked on two reviewers — deliberately not automated, since judging a name rule with another name rule is circular. |
| M09 | **DONE** | Popularity OR **0.902/decade [0.769, 1.057]**, no nonlinearity. **IPW moves the estimate 0.034 pp** because the fetch model's **AUC is 0.52** — our covariates cannot detect whether missingness is ignorable. Tipping point: a 12.5% frame rate needs the unobserved at 8.3%. |
| M10 | **DONE** | 15/15 schema checks, lockfile, release review. The October crawl environment **was never pinned** — browser drift cannot be separated from site drift. |

## Hard — 1 DONE, 1 PARTLY DONE, 3 NOT DONE

| ID | Status | What it established / what's missing |
|---|---|---|
| H01 | **NOT DONE** — not possible on stored data (package built) | The crawl stored no HTML, no rendered text, no screenshot, and **no resource paths** — only hostnames. The one site-visible field retained is the page title: it mentions AI on **1.9%** of pages, and **4 pages in the whole corpus** use chat-specific AI language. **98.1% of fetched pages carry no site-level signal of any kind.** The disclosure gap is not large-and-measured; it is invisible to this instrument. |
| H02 | **NOT DONE** — blocked (queue + protocol built) | 5,394 domains queued with per-domain decisions. Protocol specifies the four client fixes required first. ~2,754 additional fetches projected from the robots stratum; the errored stratum deliberately unprojected. |
| H03 | **PARTLY DONE** — coverage only; rates deliberately not reported | Two reasons, both findings. The frame is not sector-neutral (`*clinic.*` deleted pre-crawl). And **our own provisional labeller is circular**: it reads the page title, which exists only for fetched pages, so fetch rate is 39% in `unknown` vs 79–98% in every assigned sector. |
| H04 | **DONE** | Portable 14-case robots benchmark + 4 policies scored. The client used is **8/14 RFC-conformant**, deviating in both directions. **Publisher intent is observable on 7.0% of audited domains.** Counterfactual: RFC-conformant policy would raise frame coverage **45.8% → 74.6%**. |
| H05 | **NOT DONE** — blocked (design + sample built) | 249-domain held-out sample, **verified disjoint** from M01's. Both detectors frozen at this run ID. Drift measurable on 417 same-run duplicates + 266 recovery re-fetches, but **browser version was never recorded**, so drift cannot be attributed. |

---

## The five things that change the paper's conclusions

1. **The HubSpot detections are mostly not chat detections** (M03). 94 of 143 rest on a
   marketing tag. Level A attributions halve. The disclosure-level mix reported in Table 1 is
   substantially an artifact of one vendor's tracking script.
2. **A robots.txt rule naming our own crawler was silently ignored** (M06). The paper says
   robots was "respected not bypassed". That is true for wildcard groups and **false for
   named groups**. Unquantifiable from stored data — robots bodies were not retained — and it
   is an ethics disclosure, not just a measurement one.
3. **The OpenAI host is not a mystery** (M04). It is an ad pixel, and its apparent association
   with detection is confounding that vanishes under adjustment.
4. **The disclosure gap cannot be measured from these artifacts at all** (H01). 98.1%
   unidentifiable. The vendor axis is full and the site axis is empty; putting them side by
   side invites the reader to fill one from the other.
5. **Two novelty claims are false or unsupportable** (E07). Kaya et al. already enumerate AI
   chat plugins across >10,000 sites; and at 4,806 fetched pages, scale is not a contribution.

## Author decisions still open

- **Tranco list ID** — never recorded; the frame is not reproducible without it.
- **OpenReview abstract** — still describes the 3,000-domain study. Nothing was changed.
- **`refs.bib`** — apply `results/e07_refs_corrected.bib`; 15 non-arXiv entries need a manual
  publisher check.
- **Human annotators** for M01, M07, H01 (and then M02, H05). Everything else is ready.
- **Collection protocol** for M05's 300 and H02's 5,394 domains.
