"""M07 [P0] -- Independent re-annotation of all 32 vendors.

Reviewers: dTak, Vm2q, EEEn; bXTg (vendor vs site).

STATUS: BLOCKED on two real independent assessors. This script builds the
codebook, the blinded worksheets and the agreement scorer, and audits the
existing registry's provenance honestly. It does NOT assign levels.

The provenance audit is itself a finding: the submitted paper calls the registry
"independently-researched". It was researched once, by one author, in October
2026, with no second coder and no agreement statistic. The source URLs and dated
snippets ARE stored, which is more than most such registries ship -- so the
re-annotation has real material to work from.

Outputs
  annotation/m07_vendor_codebook.md
  annotation/m07_vendor_worksheet.csv      blinded; no existing level shown
  annotation/m07_vendor_evidence_pack.csv  the stored source URL + snippet per vendor
  results/m07_registry_provenance.json
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

ANNOTATION = os.path.join(W.ANNOTATION)
os.makedirs(ANNOTATION, exist_ok=True)

registry, methodology = W.vendor_registry()
rows = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
fetched = [r for r in rows if r["fetch_status"] == "ok"]
hits = Counter(r["provider_candidate"] for r in fetched if r.get("provider_candidate"))

# ------------------------------------------------------ provenance audit

issues = []
for v, rec in sorted(registry.items()):
    url = rec.get("source_url", "")
    snip = rec.get("snippet", "")
    prob = []
    if not url:
        prob.append("no source_url")
    if not snip:
        prob.append("no dated snippet")
    if snip and len(snip) < 40:
        prob.append("snippet too short to adjudicate from")
    if not re.search(r"20\d\d", json.dumps(rec)):
        prob.append("no date anywhere in the record")
    if rec.get("note"):
        prob.append(f"carries a hedging note: {rec['note'][:90]}")
    if prob:
        issues.append({"vendor": v, "level": rec["evidence_level"], "problems": prob})

# which vendors' levels actually matter for the reported numbers
weighted = {v: hits.get(v, 0) for v in registry}
consequential = sorted((v for v in registry if weighted[v] > 0),
                       key=lambda v: -weighted[v])

provenance = {
    "run_id": W.RUN_ID,
    "status": "BLOCKED -- requires two independent human assessors for all 32 vendors.",
    "registry_size": len(registry),
    "stored_methodology": methodology,
    "how_it_was_actually_produced": {
        "coders": 1,
        "who": "one author (the submitted paper's phrase 'independently-researched' means "
               "independent OF THE SAMPLE's detections, not independently coded)",
        "when": "October 2026; data/vendor_evidence.json last written 2026-10-21",
        "second_coder": False,
        "agreement_statistic": None,
        "codebook_at_the_time": "the four-line level definition in the _methodology field; no "
                                "separate codebook, no worked examples, no adjudication rules",
        "disclosure_required": "The paper must say a single author assigned all 32 levels. "
                               "That is the honest reading and it is what E06 now states.",
    },
    "what_IS_well_documented": "Every vendor record carries a source_url and a quoted snippet, "
                               "so a second coder can adjudicate against the same material "
                               "rather than re-researching from scratch. That is the part of "
                               "this registry worth keeping.",
    "record_level_issues": issues,
    "n_records_with_issues": len(issues),
    "level_distribution": dict(Counter(r["evidence_level"] for r in registry.values())),
    "consequential_vendors": [
        {"vendor": v, "level": registry[v]["evidence_level"], "sites": weighted[v],
         "share_of_vendor_detections": round(100 * weighted[v] / sum(hits.values()), 1)}
        for v in consequential],
    "where_a_re_coding_would_bite": "HubSpot alone carries 143 of 278 vendor detections and is "
                                    "coded Level A. If a second coder moved HubSpot to C, "
                                    "Level A attributions would fall from 224 to 81 -- more "
                                    "than the entire strict-fingerprint effect of M03. The "
                                    "registry's single-coder status is therefore not a "
                                    "formality.",
    "stale_evidence_flagged_in_the_registry": {
        v: registry[v]["note"] for v in registry if registry[v].get("note")},
    "deliverables_when_unblocked": [
        "annotation/m07_labels_<initials>.csv x2 (raw, independent, all 32 vendors)",
        "annotation/m07_adjudication.csv with a reason per resolved disagreement",
        "then: python3 wwwreviews/code/m07_vendor_annotation.py --score",
    ],
}
W.write_json("m07_registry_provenance.json", provenance)

# -------------------------------------------- evidence pack + worksheet

with open(os.path.join(ANNOTATION, "m07_vendor_evidence_pack.csv"), "w", newline="",
          encoding="utf-8") as f:
    wtr = csv.writer(f)
    wtr.writerow(["vendor", "source_url", "stored_snippet", "stored_note",
                  "sites_detected", "EXISTING_LEVEL_DO_NOT_SHOW_ANNOTATORS"])
    for v, rec in sorted(registry.items()):
        wtr.writerow([v, rec.get("source_url", ""), rec.get("snippet", ""),
                      rec.get("note", ""), hits.get(v, 0), rec["evidence_level"]])

with open(os.path.join(ANNOTATION, "m07_vendor_worksheet.csv"), "w", newline="",
          encoding="utf-8") as f:
    wtr = csv.writer(f)
    wtr.writerow(["vendor", "source_url_from_2026_10", "level", "product_name", "source_type",
                  "source_date", "evidence_quote", "confidence", "note", "annotator_initials"])
    for v, rec in sorted(registry.items()):
        wtr.writerow([v, rec.get("source_url", ""), "", "", "", "", "", "", "", ""])

CODEBOOK = """# M07 codebook — vendor-level generative-AI disclosure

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
"""
with open(os.path.join(ANNOTATION, "m07_vendor_codebook.md"), "w", encoding="utf-8") as f:
    f.write(CODEBOOK)


# -------------------------------------------------------------- scorer

def score():
    import glob
    files = sorted(glob.glob(os.path.join(ANNOTATION, "m07_labels_*.csv")))
    if len(files) < 2:
        print("M07 BLOCKED: need two independent assessor files "
              "(annotation/m07_labels_<initials>.csv).")
        print(f"  found: {[os.path.basename(f) for f in files] or 'none'}")
        print("  No level is assigned by this script, and no model stands in for an assessor.")
        return 1
    maps = []
    for p in files[:2]:
        with open(p, newline="", encoding="utf-8") as f:
            maps.append({r["vendor"]: r["level"].strip().upper()
                         for r in csv.DictReader(f) if r.get("level")})
    shared = sorted(set(maps[0]) & set(maps[1]))
    a = [maps[0][v] for v in shared]
    b = [maps[1][v] for v in shared]
    if a == b:
        print("M07 BLOCKED: the two files agree on every vendor. Verify they were coded "
              "independently.")
        return 1
    order = {k: i for i, k in enumerate(["A", "B", "C", "D", "F", "G"])}
    n = len(shared)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca, cb = Counter(a), Counter(b)
    cats = sorted(set(a) | set(b))
    pe = sum((ca[c] / n) * (cb[c] / n) for c in cats)
    kappa = (po - pe) / (1 - pe) if pe != 1 else None

    def wt(x, y):
        if x in order and y in order:
            return 1 - abs(order[x] - order[y]) / (len(order) - 1)
        return 1.0 if x == y else 0.0

    po_w = sum(wt(x, y) for x, y in zip(a, b)) / n
    pe_w = sum((ca[x] / n) * (cb[y] / n) * wt(x, y) for x in cats for y in cats)
    kappa_w = (po_w - pe_w) / (1 - pe_w) if pe_w != 1 else None

    per_class = {}
    for c in cats:
        both = sum(1 for x, y in zip(a, b) if x == c and y == c)
        either = sum(1 for x, y in zip(a, b) if c in (x, y))
        per_class[c] = {"jaccard": round(both / either, 3) if either else None,
                        "n_either": either}
    disagreements = [{"vendor": v, "a": x, "b": y,
                      "distance": abs(order.get(x, 99) - order.get(y, 99))
                      if x in order and y in order else None,
                      "sites": hits.get(v, 0), "v1_level": registry[v]["evidence_level"]}
                     for v, x, y in zip(shared, a, b) if x != y]
    W.write_json("m07_agreement.json", {
        "run_id": W.RUN_ID, "status": "COMPLETE",
        "files": [os.path.basename(f) for f in files[:2]], "n_vendors": n,
        "percent_agreement": round(100 * po, 2),
        "cohens_kappa_unweighted": round(kappa, 4) if kappa is not None else None,
        "cohens_kappa_linear_weighted": round(kappa_w, 4) if kappa_w is not None else None,
        "per_class_agreement": per_class,
        "disagreements": disagreements,
        "n_disagreements": len(disagreements),
        "migration_from_v1": {v: {"v1": registry[v]["evidence_level"], "a": x, "b": y}
                              for v, x, y in zip(shared, a, b)},
    })
    print(f"M07 agreement: {po * 100:.1f}% exact, kappa={kappa:.3f}, "
          f"weighted kappa={kappa_w:.3f}, {len(disagreements)} disagreements")
    return 0


if __name__ == "__main__":
    if "--score" in sys.argv:
        sys.exit(score())
    print("M07 vendor re-annotation package built (LEVELS BLOCKED -- needs 2 assessors)")
    print(f"  registry: {len(registry)} vendors, "
          f"{provenance['level_distribution']}")
    print(f"  records with provenance issues: {len(issues)}/{len(registry)}")
    for i in issues[:8]:
        print(f"    {i['vendor']:24s} {i['level']}  {'; '.join(i['problems'])[:80]}")
    print(f"  consequential vendors (any detection): {len(consequential)}")
    print(f"  -> annotation/m07_vendor_codebook.md (adds Level B and a U option)")
    print(f"  -> annotation/m07_vendor_worksheet.csv (blinded)")
    print(f"  -> annotation/m07_vendor_evidence_pack.csv (PRIVATE, has existing levels)")
