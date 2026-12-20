# M07 codebook — vendor-level generative-AI disclosure

**Version** 2.0 · **Scope** all 32 vendors in the fingerprint registry ·
**Built** 2026-12-17

Version 1.0 was four lines in a JSON field and one coder. This version exists
because reviewers asked how the hierarchy was derived, and the honest answer was
"by one author, with no agreement statistic". Two assessors now code all 32
vendors independently.

## The question

> Does **this vendor**, in its own current public materials, disclose that its
> chat product uses generative AI, and at what evidentiary strength?

This is a question about **the vendor**, never about a website that embeds the
vendor's widget. Nothing you decide here says anything about whether any
particular site runs an AI-enabled tier. If you catch yourself reasoning about
customers, you have drifted.

## Levels

| Level | Criterion |
|---|---|
| **A** | Names a specific model or model family in its own materials — GPT/OpenAI, Claude/Anthropic, Gemini/Google, Llama/Meta, Mistral, etc. |
| **B** | Names no model family, but states a concrete, checkable generative capability (e.g. "generates replies from your help centre content") with a product name and version. |
| **C** | Says "generative AI" / "AI agent" / "AI-powered" about the chat product, with no model named and no concrete capability. |
| **D** | AI-adjacent but non-committal: "smart", "intelligent", "automation", "machine learning" without a generative claim. |
| **F** | Explicitly presents the product as rule-based, or explicitly makes no AI claim. |
| **G** | No clear public evidence found after a good-faith search. |
| **U** | Unresolvable: the source is paywalled, the site is down, or the materials contradict each other in a way you cannot settle. |

Level **B** is new. v1.0 had no slot between "names a model" and "says the words
generative AI", which forced vendors who describe real capability without naming
a vendor into C alongside pure marketing copy. Expect some v1.0 C ratings to
move to B. That is the point of re-coding.

## Rules

1. **First-party sources only** for the level itself: the vendor's own product
   pages, docs, changelog, or press releases. A trade-press article saying
   "X uses GPT-4" is not a disclosure by X. Record it in `note` if useful.
2. **The chat product specifically.** Many of these vendors sell a suite. A
   generative claim about the vendor's analytics or email product does not
   license a level for the chat product. If the materials do not separate them,
   record that in `note` and code what the chat page says.
3. **Record the date on the page**, not the date you looked. Several v1.0
   records have no date, which is one reason this re-coding is necessary.
4. **Quote the sentence** in `evidence_quote`. A level without a quote cannot be
   adjudicated and will be treated as missing.
5. **Stale and contradictory claims.** If a product is being sunset (the v1.0
   record flags this for Drift), code what the vendor currently says about the
   product our fingerprint actually detects, and flag the staleness in `note`.
   Do not average across a vendor's old and new products.
6. **Tier-gated capability.** If the generative feature exists only on a paid
   tier, that is still a vendor disclosure — code it, and note the gating. The
   gating matters for the site-level question (H01), not for this one.
7. **Customer-chosen backends.** Vendors like Chatbase, Botpress, Voiceflow and
   Dify let the customer pick the model. Code **A** if the vendor names the
   models it supports, and note that the backend is customer-selectable. The
   single A–G scale handles these badly; the note is how we capture it.
8. **`U` is a real answer.** Do not guess a level to avoid a blank.

## Procedure

1. Use `m07_vendor_worksheet.csv`. The `source_url_from_2026_10` column is the
   URL the original coder used — a starting point, not an answer. It may be dead
   or may now say something different; both are findings worth noting.
2. Do **not** open `m07_vendor_evidence_pack.csv`. Its last column contains the
   existing level and would anchor you.
3. Code all 32 vendors. Save as `m07_labels_<your initials>.csv`.
4. Do not compare with the other assessor until both files exist.

## After both files exist

Run `python3 wwwreviews/code/m07_vendor_annotation.py --score`. It reports
percent agreement, unweighted kappa, and **linearly weighted kappa** — weighted
is the appropriate statistic because A–D is ordered and an A/C disagreement is
worse than an A/B one. It also reports per-class agreement and categorises the
disagreements. Adjudicate afterwards into `m07_adjudication.csv`, recording the
reason, and keep both raw files.
