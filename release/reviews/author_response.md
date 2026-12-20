# Author response index — Paper 9470, WWW 2027 (Responsible Web)

**WebLLMAssist: A Passive, Evidence-Grounded Measurement of Chat-Widget Prevalence and
Generative-AI Disclosure on the Web**

This file is **not** a response letter. Each reviewer has their own, written to fit the
**5,000-character response box** and sendable as-is:

| Reviewer | File | Chars | Weaknesses answered |
|---|---|---:|---|
| EEEn | [`author_response_EEEn.md`](author_response_EEEn.md) | 3,841 | W1 ground truth · W2 vendor claims vs deployment · W3 coverage · W4 sector and transparency |
| bXTg | [`author_response_bXTg.md`](author_response_bXTg.md) | 4,344 | W1 unvalidated headline · W2 HubSpot · W3 site evidence · W4 263/10 vs 262/11 · W5 `bzrcdn.openai.com` · W6 labels and counts |
| dTak | [`author_response_dTak.md`](author_response_dTak.md) | 4,540 | W1 novelty and citations · W2 RQ3 post hoc · W3 hierarchy derivation · W4 keyword filter · W5 the 195 omitted domains · W6 "Level E" and flow |
| Vm2q | [`author_response_Vm2q.md`](author_response_Vm2q.md) | 4,776 | W1 generic selectors · W2 hierarchy and site evidence · W3 extrapolation, popularity, missingness · W4 contributions and writing |

Each file opens with an **internal header wrapped in an HTML comment**. That header is not
part of the response: the counts above are of everything outside it, which is what gets
pasted into the box.

Shared answers are **inlined in each file**, not cross-referenced, so no reviewer receives a
letter that points at another reviewer's text.

> **Two checks before sending.**
> 1. `python3 wwwreviews/code/response_chars.py` — confirms each response is still under
>    5,000 characters. Exits non-zero if any is over.
> 2. `python3 wwwreviews/code/section_numbers.py --check` — recompiles
>    `writeup/revised.tex` and confirms every `§` and `Table N` cited across the four files
>    still exists. It cannot tell whether a number points at the *intended* content, so
>    re-read anything you reordered.
>
> Also check the weakness headings themselves: they come from the review traceability in
> `WebLLMAssist_WWW2027_Review_Address_Action_Plan.md`, not from the reviewers' verbatim
> text.

---

## If the venue also offers a general-comment box

The summary below covers all four reviews at once. It duplicates material already inside the
per-reviewer files; use it only where a single shared box exists, and trim it to that box's
own limit.

| Change | Where | Raised by |
|---|---|---|
| Headline rescoped from "chat-widget prevalence" to an **observed detector-positive rate** (estimand E1); four estimands defined before any number | §3.2 | EEEn, bXTg, Vm2q |
| **94 of 143 HubSpot attributions are not chat detections.** Strict pass: vendor branch 278→171, Level A 224→117 | §6.3, Table 3 | bXTg |
| `bzrcdn.openai.com` **classified** as an ad/conversion pixel; its apparent association with detection is confounding (OR 4.76 → 1.14) | §6.4 | bXTg, Vm2q |
| **All 300 previously unmeasured domains attempted**, 197 fetched; attempt coverage now 100% | §6.5 | dTak, Vm2q |
| Three-axis evidence schema; deployment evidence `unknown` for all 10,500 rows, test-enforced | §3.1, App. B | dTak, Vm2q |
| Popularity and missingness as **effect sizes with intervals**, weighting diagnostics, non-identified bounds | §6.6, §6.7 | Vm2q |
| **Two novelty claims withdrawn**; comparison matrix added; 8 of 16 arXiv citations corrected | §1, §2.2, Table 8 | dTak |
| Robots result re-described: a **conservative deviation from RFC 9309**, not a bug; 5xx exclusions are RFC-*mandated* | §4.3, §7 | self-found |
| **New ethics disclosure**: a robots rule naming our crawler was silently ignored | §8.1 | self-found |
| **New frame disclosure**: a name filter deleted every `*clinic.*` domain pre-crawl | §4.1 | self-found |
| **The Tranco list is not a standard Tranco list** and is not reproducible from the citation | §4.1 | self-found |
| Pipeline overview moved from appendix into the methodology | Figure 1, §4 | dTak, Vm2q |
| Six contributions → four; abstract and introduction rewritten | §1 | Vm2q |

Three findings in this revision exist because a reviewer asked a question we had not asked
ourselves, and in two cases the answer changed a result rather than defending it.
