# WebLLMAssist — Replication Package

**A Passive, Evidence-Grounded Measurement of Chat-Widget Prevalence and Generative-AI
Disclosure on the Web**
WWW 2027, Responsible Web track · submission 9470 · revised version

This package contains everything behind the revised manuscript: the crawler, the analysis
and revision code, the raw crawl records, every table and figure, and the four per-reviewer
responses. Every number in the paper is regenerated from the records in `data/` by the
scripts in `code/`; none is retyped.

> **Anonymised for double-blind review.** The crawler's real product token and contact
> address are replaced throughout with `ANON-SafetyResearchBot` and
> `anon-contact@example.org`. The substitution preserves the User-Agent's *shape*, so the
> defect the paper reports — that `urllib.robotparser` reduces
> `Mozilla/5.0 (compatible; <Name>/0.1; …)` to the token before the first `/`, namely
> `mozilla`, and so cannot honour a group naming the bot — reproduces exactly as written.
> Run `python3 code/anonymize.py --restore` at camera-ready; `--check` reports any
> identifying string that slipped back in.

---

## 1. What the study measures, and what it does not

A popularity-stratified sample of 10,500 Tranco top-100k domains, one landing page each,
fetched with a headless browser. No message is ever sent into a widget.

| | |
|---|---:|
| Domains sampled | 10,500 |
| Attempted | 10,305 |
| **Fetched successfully** | **4,806** (45.8%) |
| Skipped at `robots.txt` | 3,412 (32.5%) |
| Errored (DNS/timeout/crash) | 2,087 (19.9%) |
| **Detector-positive, of fetched** | **839 — 17.5%** [16.5, 18.5] |
| … carrying a vendor fingerprint | 278 (33.1% of detections) |
| … generic DOM selector only | 561 (66.9% of detections) |

**17.5% is an observed detector-positive rate, not prevalence.** The detector has no
human-validated precision or recall, two thirds of its hits come from eight CSS selectors,
and 54.2% of the frame never reached the denominator. Site-level generative-AI deployment is
`unknown` for all 10,500 domains — enforced by a test, not just asserted.

**Three findings survive that scoping.**

1. **Crawler policy, not publisher intent, decides a third of the coverage.** 263 of 300
   audited `robots.txt` skips (87.7%) are an HTTP 403 that Python's standard parser maps to
   a blanket disallow — a library default stricter than RFC 9309 §2.3.1.3. Under a
   conformant policy, frame coverage would rise from 45.8% to 74.6%.
2. **Vendor disclosure has saturated.** All 20 fingerprinted vendors claim at least generic
   generative capability and 11 name a model family, so vendor identity no longer
   discriminates between deployments — and the vendor registry we built to answer the
   disclosure-gap question structurally cannot answer it.
3. **Most HubSpot attributions are not chat detections.** Only 44 of 143 carry a
   chat-specific hostname; the rest are marketing or tracking tags. A strict pass moves the
   vendor branch 278 → 171 and Level-A attributions 224 → 117.

---

## 2. Layout

```
README.md     this file
anonymize.py  swap the identifying strings in or out (see the note above)

paper/        revised.tex (the revised manuscript, 12 pp), main.tex
              (faithful reconstruction of the submitted version), refs.bib,
              figures/ (14 generated PDFs)
code/
  crawl/      sampling and the passive crawler, plus the watchdog wrappers
  analysis/   the original analysis, robots audits, re-crawl, figure/table generators
  revision/   one script per review task (E01–E11, M01–M10, H01–H05) + run_all.py
  tests/      94 tests: detector rules, reconciliation, robots policy, recovery ledger
data/         THE IMMUTABLE INPUTS. The Tranco snapshot actually used (22 MB), the
              domain manifests, and the 32-vendor disclosure registry with a source
              URL and quoted snippet per record.
  recovery/   the 300-domain recovery cohort
  annotation/ blinded worksheets and codebooks for the five outstanding human studies
output/       THE IMMUTABLE CRAWL RECORDS. Per-page detector output for both runs,
              run summaries, both robots audits, and the corrected re-crawl.
results/
  figures/    the 14 generated figure PDFs (same files as paper/figures/)
  tables/     generated LaTeX tables and the analysis JSON
  reconciliation/  per-task outputs, incl. baseline_reconciliation.csv and traceability.csv
reviews/      the four author responses, the index, and the working evidence behind them
```

### Reproducing

```bash
python3 code/revision/run_all.py                 # all 26 review tasks, ~2 min
python3 code/revision/run_all.py --skip-network  # skips the one external request
python3 code/revision/run_all.py --only E01 E10
python3 -m pytest code/tests/ -q                 # 94 tests
```

Verified in this layout: **26 tasks ok, 0 failed; 94 tests passed.**

`run_all.py` hashes `data/` and `output/` before and after each run and fails if either
changed — **nothing in `code/revision/` writes to the raw records**, and the run reports
`immutable inputs unchanged: True`. The only external requests are to `export.arxiv.org`
(bibliographic metadata, task E07) and to `127.0.0.1` (the mock robots and fixture servers).
No site is re-crawled.

The task scripts resolve their own paths, so they run from this package unmodified. Two
files were adapted for the regrouping and say so in a comment: `code/revision/wla_common.py`
detects whether generated output belongs under `results/` (here) or under a `wwwreviews/`
workspace (the development tree), and `code/revision/run_all.py` does the same for its task
directory. `code/tests/conftest.py` puts `code/crawl` and `code/revision` on the import path
so the four test modules stay byte-identical to the ones run for the paper.

Nothing needs re-running to check a number in the paper: the outputs it cites are already in
`results/reconciliation/`, and `results/reconciliation/baseline_reconciliation.csv` is the
256-value reconciliation against the submitted version.

`paper/revised.tex` compiles standalone (`tectonic -X compile revised.tex`) except for
`webllmassist_overview.png`, which has no redistributable asset here; the figure is wrapped
in `\IfFileExists`, so the paper builds either way and shows a placeholder.

---

## 3. Response to reviewers

Four self-contained letters, each written to the 5,000-character response box and sendable
as-is. Shared answers are inlined in each rather than cross-referenced, so no reviewer gets
a letter pointing at another reviewer's text.

| Reviewer | Letter | Chars |
|---|---|---:|
| EEEn | [`reviews/author_response_EEEn.md`](reviews/author_response_EEEn.md) | 3,841 |
| bXTg | [`reviews/author_response_bXTg.md`](reviews/author_response_bXTg.md) | 4,344 |
| dTak | [`reviews/author_response_dTak.md`](reviews/author_response_dTak.md) | 4,540 |
| Vm2q | [`reviews/author_response_Vm2q.md`](reviews/author_response_Vm2q.md) | 4,776 |

Each file opens with an internal header in an HTML comment; that header is **not** part of
the response, and the counts above exclude it. Verify before sending:

```bash
python3 code/revision/response_chars.py    # each letter under 5,000 characters
python3 code/revision/section_numbers.py --check   # every § and Table N still resolves
```

> The weakness headings in the letters are taken from the review traceability in
> `reviews/review_action_plan.md`, **not** from the reviewers' verbatim text. Check each
> against what the reviewer actually wrote before sending.

### Reviewer EEEn

| Weakness | Answer | Where |
|---|---|---|
| W1 Generic heuristic has no ground truth | Agreed, not closed. 561/839 detections (66.9%) are selector-only; on fixtures 4 of 10 clear negatives are false positives, all from that branch. Headline rescoped; no precision/recall/F1 appears anywhere until two annotators label the released 500-domain sample. | §3.2, §6.2, §8.3 |
| W2 Vendor claims ≠ deployed capability | Fixed structurally: three separate fields, `deployment_evidence` = `unknown` on all 10,500 rows, checked by a test. Now a finding, not a caveat — vendor identity carries almost no information about a deployment. | §3.1, §6.8 |
| W3 Coverage and representativeness | All 300 previously unmeasured domains attempted, 197 fetched; attempt coverage 100%. Frame-level rate bounded at [7.99, 62.22]%; weighting moves it 0.034 pp because the fetch model's AUC is 0.52. | §6.5, §6.6, §6.7 |
| W4 Sector adoption and transparency | Coverage reported, rates withheld. The filter term `nic.` matched inside `clinic.` and deleted every `*clinic.*` domain pre-crawl; our first sector labeller was confounded with fetch success (8/8 sectors above `unknown`, 40.7 pp gap). | §4.1, §6.10 |

### Reviewer bXTg

| Weakness | Answer | Where |
|---|---|---|
| W1 Headline unvalidated | Value unchanged, meaning rescoped to an observed detector-positive rate over a complete-case denominator. | §3.2 |
| W2 HubSpot = marketing tags? | **Yes, mostly — this changed a result.** Only 44 of 143 carry `js.usemessages.com`; 94 (66%) carry only a platform or tracking host. Strict pass: vendor branch 278→171, headline 839→732, Level A 224→117. | §6.3, Table 3 |
| W3 No site-specific generative evidence | Cannot supply it, and §6.9 says why with a measurement: hostnames only, no paths, no HTML. 98.1% of fetched pages carry no site-level signal. | §6.9 |
| W4 Tables disagree, 263/10 vs 262/11 | Not a disagreement. One domain moved between two classifier passes 2.5 h apart; both stages agree on 273 fetchable, 266 re-fetched, 38 positive. | §7 |
| W5 What is `bzrcdn.openai.com`? | An ad/conversion pixel. Script on all 121 pages, iframe on none; all 15 highest-lift co-occurring hosts are ad pixels. The odds ratio falls 4.76 → 1.14 once pixel count is controlled. | §6.4 |
| W6 Label and count inconsistencies | Counts reproduce (256 values re-derived, no discrepancy). Labels were genuinely ambiguous — fixed. One further error we found ourselves: 21 vendors detected across both dictionaries, not "13 of 32". | §3.1, §6.8 |

### Reviewer dTak

| Weakness | Answer | Where |
|---|---|---|
| W1 Novelty and cited originals | Two claims withdrawn. Also found 8 of 16 arXiv references with wrong author given names, including all three named; all corrected. | §1.1, §2.2, Table 8 |
| W2 RQ3 is post hoc | Conceded. Now R1, a post-hoc robustness analysis; the paper states nothing was preregistered. | §1.1 |
| W3 Hierarchy derivation, verification | Conceded. One author, October 2026, no second coder, no agreement statistic, 31 of 32 records undated. Codebook and weighted-κ scorer released; needs two assessors. | §4.4, §8.3 |
| W4 Keyword filter | 6,239 of 100,000 removed, ≥97 indefensible from the name alone, and `nic.` deleted every `*clinic.*` domain. Edit history not recoverable. The Tranco list is also not a standard Tranco list. | §4.1 |
| W5 The 195 omitted domains | Checked now. All 300 attempted, 197 fetched, attempt coverage 100%. The truncation was perfectly confounded with decile 10. | §6.5 |
| W6 "Level E", appendix-first flow | Row-level `E` was never a vendor level; namespaces separated. Pipeline figure moved into the methodology, results reorganised, float count cut. | §3.1, §4 |

### Reviewer Vm2q

| Weakness | Answer | Where |
|---|---|---|
| W1 Generic selectors unvalidated | Agreed. Full rule registry released with identifiers and per-page firing records, plus three disclosed detector defects we did not fix, because fixing them would move the reported numbers. | §4.2, App. A |
| W2 Ambiguous hierarchy, no site evidence | Three-axis schema, enforced not asserted. Site axis empty and reported as a measurement: 98.1% unidentifiable. | §3.1, §6.9, App. B |
| W3 Extrapolation, popularity, missingness | 16.2% relabelled a projection (E4). Popularity as an effect size: OR 0.902 per decade [0.769, 1.057]. Weighting null reported as evidence our covariates *cannot* detect whether missingness is ignorable. | §3.2, §6.6, §6.7 |
| W4 Contributions, abstract, writing | Six contributions become four; abstract and introduction rewritten; both audiences named. | §1, §1.1 |

### Disclosures no reviewer asked for

1. **A `robots.txt` group naming our own crawler was silently ignored** for the entire
   original crawl. `urllib.robotparser` matches the token before the first `/`, which for
   our agent string was `mozilla`. "`robots.txt` was respected" is true for wildcard groups
   and false for named ones (§4.3, §8.1).
2. **The robots finding is re-described, not retracted.** The 401/403 skip is a conservative
   deviation from RFC 9309; the 5xx skips are RFC-*mandated*, so we withdraw our description
   of them as a second conflation (§4.3, §7).
3. **The Tranco list is not a standard Tranco list** and is not reproducible from the
   citation. The actual snapshot used is in `data/frame/tranco_full.csv` (§4.1).

### What this revision does not answer

Each instrument is built, tested and released; the missing input is named.

| Outstanding | Needs |
|---|---|
| Detector precision, recall, F1 | Two human annotators (`data/annotation/m01_*`) |
| Independently coded vendor registry | Two assessors (`data/annotation/m07_*`) |
| Site-level deployment evidence | New collection storing rendered text, screenshot and paths (`data/annotation/h01_*`) |
| Recovery of robots-skipped and errored strata | An approved collection protocol; 5,394-domain queue prepared |
| Validation of the exclusion filter | Two reviewers (`data/annotation/m08_*`) — deliberately not automated, since judging a name-based rule with another name-based rule is circular |

No model, second detector or simulation substitutes for human judgement anywhere, and no
precision, recall or error-adjusted prevalence appears in the paper.

---

## 4. Ethics and redistribution

The crawler is passive, rate-limited and identifying: public landing pages only, no
interaction with any widget, no private data. Five deviations are disclosed in §8.1,
including the named-group `robots.txt` defect above. `data/frame/tranco_full.csv` is a
third-party ranking redistributed under its own terms; the crawl records contain only
hostnames, fetch status, a 200-character page title and the detector verdict.
