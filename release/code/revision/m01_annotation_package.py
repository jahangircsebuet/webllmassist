"""M01 [P0] -- Build the stratified, blinded gold-standard annotation package.

Reviewers: all four. Highest shared priority.

STATUS: the SAMPLE, CODEBOOK and SCORING are built here and are ready to hand to
annotators. The LABELS themselves are BLOCKED: they must come from two real human
annotators working independently. This script does not and must not produce them,
and no second detector or model call is substituted for them.

What is built:
  * a stratified sample of ~500 unique previously-fetched domains, with selection
    probabilities and a fixed seed, so M02 can design-weight back to the frame;
  * opaque sample IDs, and a shuffled worksheet that carries NO detector output,
    so annotators are blind to the prediction;
  * a codebook that rules in advance on the cases our fixture suite showed are
    genuinely contestable (Help links, hidden containers, human-staffed widgets,
    deep links, load failures);
  * a scoring script that computes Cohen's kappa and percent agreement BEFORE
    adjudication, and refuses to run if the two label files are not independent.

Outputs
  annotation/m01_sample_manifest.csv   private: links opaque ID -> domain + strata
  annotation/m01_worksheet.csv         give to each annotator (no predictions)
  annotation/m01_codebook.md           the labelling rules
  results/m01_sample_design.json       strata, weights, inclusion probabilities
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

SEED = 20261217
TARGET = {"generic_only": 200, "vendor": 100, "negative": 200}
ANNOTATION = os.path.join(W.ANNOTATION)
os.makedirs(ANNOTATION, exist_ok=True)

rows = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
fetched = [r for r in rows if r["fetch_status"] == "ok"]

# ------------------------------------------------- strata: branch x popularity


def pop_band(d):
    return "head (deciles 1-3)" if d <= 3 else "body (4-7)" if d <= 7 else "tail (8-10)"


strata = defaultdict(list)
for r in fetched:
    strata[(W.detection_branch(r), pop_band(r["popularity_decile"]))].append(r)

rng = random.Random(SEED)
sample, design = [], []
for branch, want in TARGET.items():
    bands = [b for (br, b) in strata if br == branch]
    bands.sort()
    # proportional allocation across popularity bands, with a floor so no band
    # is empty; adapt downward where a stratum is too small.
    sizes = {b: len(strata[(branch, b)]) for b in bands}
    total = sum(sizes.values())
    alloc = {}
    for b in bands:
        alloc[b] = max(10, round(want * sizes[b] / total)) if total else 0
    # trim/pad to hit `want` exactly without exceeding any stratum
    while sum(alloc.values()) > want:
        b = max(alloc, key=lambda x: alloc[x])
        alloc[b] -= 1
    while sum(alloc.values()) < want:
        b = min((x for x in alloc if alloc[x] < sizes[x]), key=lambda x: alloc[x] / sizes[x])
        alloc[b] += 1
    for b in bands:
        pool = sorted(strata[(branch, b)], key=lambda r: r["domain_id"])
        k = min(alloc[b], len(pool))
        picked = rng.sample(pool, k)
        p_incl = k / len(pool)
        design.append({"detection_branch": branch, "popularity_band": b,
                       "stratum_size": len(pool), "sampled": k,
                       "inclusion_probability": round(p_incl, 6),
                       "design_weight": round(1 / p_incl, 4)})
        for r in picked:
            sample.append((r, branch, b, p_incl))

rng.shuffle(sample)

# ----------------------------------------------- opaque ids + two artifacts


def opaque(domain_id):
    return "S" + hashlib.sha256(f"{SEED}:{domain_id}".encode()).hexdigest()[:10].upper()


manifest_rows, worksheet_rows = [], []
for r, branch, band, p in sample:
    sid = opaque(r["domain_id"])
    manifest_rows.append([sid, r["domain_id"], r["canonical_domain"], r["tranco_rank"],
                          r["popularity_decile"], band, branch,
                          r.get("provider_candidate") or "", round(p, 6), round(1 / p, 4),
                          r["cohort"], r.get("page_title", "")])
    # The worksheet deliberately carries NO branch, vendor or widget_present.
    worksheet_rows.append([sid, r["canonical_domain"], r.get("page_title", "")[:120],
                           "", "", "", ""])

W.write_csv.__doc__  # (silence linters)
with open(os.path.join(ANNOTATION, "m01_sample_manifest.csv"), "w", newline="",
          encoding="utf-8") as f:
    wtr = csv.writer(f)
    wtr.writerow(["sample_id", "domain_id", "canonical_domain", "tranco_rank",
                  "popularity_decile", "popularity_band", "detector_branch_HIDDEN",
                  "detector_vendor_HIDDEN", "inclusion_probability", "design_weight",
                  "cohort", "page_title"])
    wtr.writerows(manifest_rows)

with open(os.path.join(ANNOTATION, "m01_worksheet.csv"), "w", newline="",
          encoding="utf-8") as f:
    wtr = csv.writer(f)
    wtr.writerow(["sample_id", "domain", "page_title_at_crawl_time",
                  "label", "confidence", "evidence_note", "annotator_initials"])
    wtr.writerows(worksheet_rows)

# --------------------------------------------------------------- codebook

CODEBOOK = """# M01 codebook — chat-widget presence on a landing page

**Version** 1.0 · **Sample** `m01_worksheet.csv` · **Seed** {seed} · **Built** 2026-12-17

You are establishing ground truth for a detector you will not see the output of.
Do not look at `m01_sample_manifest.csv`; it contains the predictions and is for
the analyst only.

## The question

> On this domain's **landing page**, as a visitor would see it, is there a
> **chat widget** — an on-page interface for conversing with the site's support,
> whether staffed by humans, by a rule-based bot, or by a generative model?

Judge the landing page only. Do not navigate to `/support`, `/contact` or any
other page.

## Labels

| Label | Use when |
|---|---|
| `widget` | A chat interface is present on the page: a launcher bubble/button that opens a conversation panel, or an already-open conversation panel. |
| `no_widget` | You looked and there is none. |
| `unknown` | You could not establish it: the page would not load, is parked/for-sale, is an interstitial (consent wall, age gate, CAPTCHA, login wall) you must not bypass, is in a language you cannot read well enough, or has changed so much since the crawl that you are not judging the same page. |

`unknown` is a real answer. **Never** convert an `unknown` to `no_widget`.
A detector's recall cannot be estimated from pages nobody could see, and
pretending otherwise is the error this whole exercise exists to avoid.

## Rules for the contestable cases

These are the cases our fixture tests showed a detector gets wrong. The rule is
fixed in advance so the two of you are not deciding them differently ad hoc.

1. **A "Help" or "Support" link in the navigation** → `no_widget`. A link that
   navigates away is not a chat interface.
2. **A knowledge-base / FAQ search box** → `no_widget`, even if it is labelled
   "Ask us a question". Search is not conversation.
3. **A static contact form** (name, email, message, Send) → `no_widget`.
4. **A WhatsApp / Messenger / Telegram deep link or floating icon** →
   `no_widget`. The conversation happens off-site.
5. **A launcher bubble that does nothing when clicked, or opens an empty panel**
   → `widget`, with `confidence: low` and a note. It is a deployed widget that
   is failing, not an absent one.
6. **A chat container present in the page source but not visible** → judge what a
   visitor sees. If nothing is visible and nothing appears within ~10 s of
   loading, `no_widget`. Do not open developer tools to find hidden nodes: the
   detector's false positives on hidden nodes are exactly what we are measuring.
7. **A human-staffed live-chat widget with no AI claim** → `widget`. This study
   measures chat widgets, not generative assistants. Do not try to work out what
   is behind the widget, and do not send it a message.
8. **A cookie-consent banner, newsletter pop-up, or survey invitation** →
   `no_widget`, however chat-shaped it looks.
9. **A voice-search or "assistant" button that is not a text conversation** →
   `no_widget`, with a note.
10. **The widget only appears after a delay or on scroll** → `widget`. Wait
    ~10 s and scroll once before deciding.
11. **The domain redirects to a different site** → judge the page you land on,
    and note the redirect. The crawler did the same.

## Procedure

1. Work through `m01_worksheet.csv` **in the order given** (it is shuffled).
2. Open `https://<domain>/` in a normal browser. Allow it to settle ~10 s.
   Do **not** log in, do **not** dismiss paywalls, do **not** send any message
   into any widget, and do **not** disable anti-bot protections.
3. Fill `label`, `confidence` (`high`/`medium`/`low`) and a one-line
   `evidence_note` saying what you saw ("blue bubble bottom-right, opens panel
   titled 'Chat with us'").
4. Save as `m01_labels_<your initials>.csv`. **Do not** compare notes with the
   other annotator, and do not look at their file, until both are finished.

## After both files exist

Run `python3 wwwreviews/code/m02_detector_accuracy.py`. It computes Cohen's
kappa and percent agreement on the raw independent labels before any
adjudication, and refuses to proceed if the two files are identical (which would
mean they were not independent). Adjudicate disagreements together afterwards,
recording the reason in `m01_adjudication.csv`, and keep the raw files.

## What these labels will and will not support

They give precision for each detector branch and recall over the sampled strata,
design-weighted back to the 4,806 fetched pages. They say **nothing** about the
5,694 domains that were never fetched, and nothing about whether any widget is
generative — no label in this codebook is about AI.
""".format(seed=SEED)

with open(os.path.join(ANNOTATION, "m01_codebook.md"), "w", encoding="utf-8") as f:
    f.write(CODEBOOK)

# --------------------------------------------------------------- design doc

branch_counts = Counter(b for _, b, _, _ in sample)
band_counts = Counter(b for _, _, b, _ in sample)
W.write_json("m01_sample_design.json", {
    "run_id": W.RUN_ID,
    "status": "SAMPLE BUILT. LABELS BLOCKED -- requires two human annotators.",
    "seed": SEED,
    "frame": "the 4,806 successfully fetched landing pages, deduplicated first-ok-wins",
    "n_sampled": len(sample),
    "target_allocation": TARGET,
    "achieved_by_branch": dict(branch_counts),
    "achieved_by_popularity_band": dict(band_counts),
    "strata": design,
    "blinding": "m01_worksheet.csv carries only the opaque sample id, the domain and the "
                "page title recorded at crawl time. Branch, vendor and widget_present live "
                "only in m01_sample_manifest.csv, which annotators must not open.",
    "why_oversample_positives": "Precision on each branch is the quantity reviewers asked "
                                "for, and the generic branch carries 66.9% of detections, so "
                                "it gets the largest allocation. The 200 predicted negatives "
                                "estimate recall. Design weights restore the true frame "
                                "proportions in M02 -- the raw sample is NOT representative "
                                "and its unweighted rates must never be reported.",
    "what_this_cannot_do": [
        "It cannot tell us anything about the 3,412 robots-skipped, 2,087 errored or 195 "
        "never-attempted domains.",
        "It cannot establish whether any widget is generative; no label in the codebook is "
        "about AI.",
        "Annotation happens ~2 months after the crawl (2026-10 vs 2026-12), so a page may "
        "have changed. The codebook's `unknown` option and the evidence notes are how that "
        "shows up rather than contaminating the estimate silently. M02 reports the "
        "disagreement-with-snapshot rate separately.",
    ],
    "deliverables_when_unblocked": ["annotation/m01_labels_<initials>.csv x2 (raw, independent)",
                                    "annotation/m01_adjudication.csv",
                                    "then: python3 wwwreviews/code/m02_detector_accuracy.py"],
})

print(f"M01 annotation package built (LABELS STILL BLOCKED -- needs 2 human annotators)")
print(f"  sample: {len(sample)} domains, seed {SEED}")
print(f"  by branch: {dict(branch_counts)}")
print(f"  by popularity band: {dict(band_counts)}")
print(f"  strata: {len(design)}")
for d in design:
    print(f"    {d['detection_branch']:13s} {d['popularity_band']:18s} "
          f"{d['sampled']:4d}/{d['stratum_size']:5d}  w={d['design_weight']:.2f}")
print(f"  -> annotation/m01_worksheet.csv  (blinded, give to annotators)")
print(f"  -> annotation/m01_codebook.md")
print(f"  -> annotation/m01_sample_manifest.csv  (PRIVATE, has the predictions)")
