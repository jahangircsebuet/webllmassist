"""H01 [P0] -- Site-specific generative-AI evidence and the disclosure-gap audit.

Reviewers: EEEn, Vm2q, bXTg; dTak (hierarchy).
Depends on: E03 (done), M03 (done), M07 (blocked).

RESULT: the audit cannot be run on the stored artifacts, and establishing why is
itself the finding. The action plan assumes "passive stored site HTML, scripts/
iframes, visible user disclosures". We have the scripts and iframes. We do NOT
have the HTML, the visible text, or a screenshot: `detect()` kept
`script_hosts`, `iframe_hosts`, a 200-character `page_title` and nothing else.

So this script does three things:
  1. Measures the one site-visible text field that was retained -- the page
     title -- for AI-disclosure language, and shows what it can and cannot carry.
  2. Builds the three-axis cross-tab as far as the data allow, and reports the
     unidentifiable fraction honestly. It is 98.1%.
  3. Ships the sample, the codebook and the collection specification so the
     audit can actually be run, rather than leaving H01 as a gesture.

Outputs
  results/h01_site_evidence.json
  results/h01_disclosure_gap_crosstab.csv
  results/h01_title_ai_mentions.csv
  annotation/h01_site_worksheet.csv      300 widget-positive sites, stratified
  annotation/h01_site_codebook.md
  tex/h01_disclosure_gap.tex
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

SEED = 20261217
ANNOTATION = os.path.join(W.ANNOTATION)
os.makedirs(ANNOTATION, exist_ok=True)

registry, _ = W.vendor_registry()
rows = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
fetched = [r for r in rows if r["fetch_status"] == "ok"]
positives = [r for r in fetched if r.get("widget_present")]

# ====================================================================
# 1. What site-visible evidence survives in the artifacts?
# ====================================================================

AI_TERMS = re.compile(
    r"\b(a\.?i\.?|artificial intelligence|gpt|chatgpt|claude|gemini|llama|llm|genai|"
    r"generative|copilot|chatbot|chat bot|virtual agent|ai agent|ai assistant|"
    r"machine learning)\b", re.IGNORECASE)
# terms that would indicate the CHAT specifically, not the company's product
CHAT_AI_TERMS = re.compile(
    r"\b(ai (agent|assistant|chat|support|concierge)|chatbot|chat bot|virtual agent|"
    r"ask (our|the) ai)\b", re.IGNORECASE)

title_rows = []
for r in fetched:
    t = (r.get("page_title") or "").strip()
    hits = AI_TERMS.findall(t)
    if hits:
        title_rows.append([r["domain_id"], r["canonical_domain"], r["popularity_decile"],
                           W.detection_branch(r), r.get("provider_candidate") or "", t,
                           ";".join(sorted({h if isinstance(h, str) else h[0]
                                            for h in hits})),
                           "yes" if CHAT_AI_TERMS.search(t) else ""])
W.write_csv("h01_title_ai_mentions.csv",
            ["domain_id", "canonical_domain", "popularity_decile", "detection_branch",
             "vendor", "page_title", "ai_terms_matched", "chat_specific_language"], title_rows)

n_titles = sum(1 for r in fetched if (r.get("page_title") or "").strip())
n_ai = len(title_rows)
n_chat_ai = sum(1 for r in title_rows if r[7] == "yes")
ai_pos = sum(1 for r in title_rows if r[3] in ("vendor", "generic_only"))
ai_neg = n_ai - ai_pos
n_pos, n_neg = len(positives), len(fetched) - len(positives)

# ====================================================================
# 2. Three-axis cross-tab, with the unidentifiable fraction
# ====================================================================

ai_domains = {r[0] for r in title_rows}
ct = defaultdict(Counter)
for r in fetched:
    det = W.detection_branch(r)
    v = r.get("provider_candidate")
    vd = registry[v]["evidence_level"] if v and v in registry else "n/a"
    site = ("title mentions AI" if r["domain_id"] in ai_domains else "no observable evidence")
    ct[(det, vd)][site] += 1

cross_rows = []
for (det, vd), c in sorted(ct.items()):
    tot = sum(c.values())
    cross_rows.append([det, vd, c.get("title mentions AI", 0),
                       c.get("no observable evidence", 0), tot,
                       round(100 * c.get("title mentions AI", 0) / tot, 2)])
W.write_csv("h01_disclosure_gap_crosstab.csv",
            ["detection_evidence", "vendor_disclosure_level", "site_title_mentions_ai",
             "no_observable_site_evidence", "total", "pct_with_any_site_signal"], cross_rows)

unidentifiable = 1 - n_ai / len(fetched)

# ====================================================================
# 3. The sample and codebook for the audit that must actually be run
# ====================================================================

def band(d):
    return "head (1-3)" if d <= 3 else "body (4-7)" if d <= 7 else "tail (8-10)"


strata = defaultdict(list)
for r in positives:
    key = (W.detection_branch(r),
           (r.get("provider_candidate") or "none"), band(r["popularity_decile"]))
    strata[key].append(r)

# collapse sparse vendor strata: keep the 5 biggest vendors separately, pool the rest
big = {v for v, _ in Counter(r.get("provider_candidate") for r in positives
                             if r.get("provider_candidate")).most_common(5)}
collapsed = defaultdict(list)
for (det, vendor, bd), rs in strata.items():
    v = vendor if vendor in big or vendor == "none" else "other vendor"
    collapsed[(det, v, bd)].extend(rs)

TARGET = 300
rng = random.Random(SEED)
total = sum(len(v) for v in collapsed.values())
sample, design = [], []
for key, pool in sorted(collapsed.items(), key=lambda kv: str(kv[0])):
    k = max(3, round(TARGET * len(pool) / total))
    k = min(k, len(pool))
    picked = rng.sample(sorted(pool, key=lambda r: r["domain_id"]), k)
    p = k / len(pool)
    design.append({"stratum": " | ".join(key), "size": len(pool), "sampled": k,
                   "inclusion_probability": round(p, 5), "design_weight": round(1 / p, 4)})
    sample.extend((r, key, 1 / p) for r in picked)
rng.shuffle(sample)

with open(os.path.join(ANNOTATION, "h01_site_worksheet.csv"), "w", newline="",
          encoding="utf-8") as f:
    wtr = csv.writer(f)
    wtr.writerow(["sample_id", "domain", "site_ai_disclosure", "widget_observable",
                  "widget_ai_disclosure", "product_tier_evidence", "confidence",
                  "evidence_quote", "source_url", "annotator_initials"])
    for r, key, w in sample:
        sid = "H" + hashlib.sha256(f"{SEED}:{r['domain_id']}".encode()).hexdigest()[:10].upper()
        wtr.writerow([sid, r["canonical_domain"], "", "", "", "", "", "", "", ""])

with open(os.path.join(ANNOTATION, "h01_site_manifest.csv"), "w", newline="",
          encoding="utf-8") as f:
    wtr = csv.writer(f)
    wtr.writerow(["sample_id", "domain_id", "domain", "tranco_rank", "decile",
                  "detection_branch_HIDDEN", "vendor_HIDDEN", "vendor_level_HIDDEN",
                  "design_weight", "page_title_at_crawl"])
    for r, key, w in sample:
        sid = "H" + hashlib.sha256(f"{SEED}:{r['domain_id']}".encode()).hexdigest()[:10].upper()
        v = r.get("provider_candidate")
        wtr.writerow([sid, r["domain_id"], r["canonical_domain"], r["tranco_rank"],
                      r["popularity_decile"], W.detection_branch(r), v or "",
                      registry[v]["evidence_level"] if v and v in registry else "",
                      round(w, 4), r.get("page_title", "")])

CODEBOOK = """# H01 codebook — site-level AI disclosure and the disclosure gap

**Version** 1.0 · **Sample** `h01_site_worksheet.csv` (300 widget-positive sites) ·
**Seed** {seed}

## Why this exists

Our paper can say what widget a site embeds and what that widget's vendor claims
about its own product. It cannot say whether *this site* runs a generative
assistant, and it has been reporting a vendor's claim in a position where a
reader would take it as a statement about the site. You are collecting the
missing axis.

## Three independent axes — never let one decide another

| Axis | Who it is about | Where the evidence comes from |
|---|---|---|
| **A. Vendor disclosure** | the vendor | the vendor's own materials (M07 — not your job here) |
| **B. Technical detection** | the page | our crawler (already done — hidden from you) |
| **C. Site-level evidence** | **this website** | what you can see on the site |

You code **C only**. A site embedding a vendor that names GPT-4 in its marketing
gets no credit on axis C for that. The whole point is to measure the gap.

## Fields

**`site_ai_disclosure`** — does the *site* tell its visitors that it uses AI?

* `explicit_chat` — the site says its chat/support is AI-powered ("Chat with our
  AI assistant", a bot named and introduced as AI, a chat disclosure notice).
* `explicit_elsewhere` — the site discloses AI use somewhere else (privacy
  policy, AI policy page, terms) but not at the chat.
* `product_marketing_only` — the site markets AI as part of *its own product*
  ("AI-powered cybersecurity") with nothing about its support channel. **This is
  not a disclosure about the chat widget** and is the most common trap.
* `none_found` — you looked at the landing page, the chat launcher, and the
  privacy/AI policy, and found nothing.
* `unknown` — you could not check (page down, login wall, language barrier).

**`widget_observable`** — `yes` / `no` / `unknown`: is a chat widget actually
visible to a visitor now? (Our detection is from October 2026; it may be gone.)

**`widget_ai_disclosure`** — what the widget itself shows *without interacting*:
`names_a_model` / `says_ai` / `says_nothing` / `not_applicable` / `unknown`.

**`product_tier_evidence`** — any passive signal of which product tier is
running (a vendor badge, "Powered by X", a version string in a script URL):
`yes_specific` / `yes_generic` / `none` / `unknown`. Quote it.

## Hard rules

1. **Do not send a message into any widget.** Not "hello", not anything. Open
   the launcher to see what it displays and stop there. If seeing more would
   require typing, the answer is `unknown`.
2. **Do not log in, pay, or bypass any access control.**
3. **Quote your evidence** and give the URL it came from. A code without a quote
   is treated as missing.
4. **`unknown` is a real answer** and must never be converted to `none_found`.
   "We could not observe a disclosure" and "the site does not disclose" are
   different findings, and the gap between them is part of the result.
5. **Do not infer backend capability from a script tag or from vendor
   marketing.** If you catch yourself reasoning "they load Intercom and Intercom
   uses GPT, so...", stop: that inference is exactly what this study exists to
   stop making.

## What gets reported

A cross-tab of vendor claim (axis A) against site-observable evidence (axis C),
weighted by the design weights in the manifest, with the unidentifiable fraction
stated. If most cells land in `none_found`/`unknown`, that is the result, and it
is a more useful one than a fabricated confirmation.
""".format(seed=SEED)

with open(os.path.join(ANNOTATION, "h01_site_codebook.md"), "w", encoding="utf-8") as f:
    f.write(CODEBOOK)

# ====================================================================

out = {
    "run_id": W.RUN_ID,
    "status": "CANNOT BE RUN ON THE STORED ARTIFACTS. Sample, codebook and collection "
              "specification built; the audit itself is BLOCKED on new passive collection "
              "plus human annotation.",
    "why_it_cannot_be_run": {
        "what_the_plan_assumed": "passive stored site HTML, scripts/iframes, visible user "
                                 "disclosures, public product/configuration signals",
        "what_detect_actually_stored": ["script_hosts (max 25)", "iframe_hosts (max 25)",
                                        "page_title (max 200 chars)", "widget_present",
                                        "provider_candidate", "evidence_level"],
        "what_is_missing": "The page HTML, the rendered text, any screenshot, the chat "
                           "launcher's own markup, and the resource PATHS (only hostnames were "
                           "kept, so a product/tier signal in a script URL is gone). None of "
                           "it can be recovered without a new fetch, which would be a "
                           "different snapshot.",
    },
    "the_one_site_visible_field_retained": {
        "field": "page_title",
        "non_empty": n_titles, "of_fetched": len(fetched),
        "mentioning_any_AI_term": n_ai,
        "pct": round(100 * n_ai / len(fetched), 2),
        "mentioning_CHAT_specific_AI_language": n_chat_ai,
        "among_widget_positive": f"{ai_pos}/{n_pos} ({100 * ai_pos / n_pos:.1f}%)",
        "among_predicted_negative": f"{ai_neg}/{n_neg} ({100 * ai_neg / n_neg:.1f}%)",
        "WHY_IT_DOES_NOT_ANSWER_H01": "Essentially every AI mention in a page title is about "
                                      "the SITE'S OWN PRODUCT -- 'AI Cybersecurity for All "
                                      "Your Cloud', 'Talent Acquisition Platform - AI-Powered' "
                                      "-- not about its support channel. Only "
                                      f"{n_chat_ai} of {len(fetched)} titles use chat-specific "
                                      "AI language at all. A title is a marketing headline, "
                                      "and reading it as a deployment disclosure would repeat "
                                      "exactly the vendor-for-site substitution this task "
                                      "exists to stop.",
    },
    "disclosure_gap_as_far_as_the_data_allow": {
        "crosstab": "results/h01_disclosure_gap_crosstab.csv",
        "unidentifiable_fraction": round(unidentifiable, 4),
        "statement": f"For {100 * unidentifiable:.1f}% of fetched pages there is NO site-level "
                     "signal of any kind in the stored record -- not a weak one, none. Of the "
                     f"839 widget-positive pages, {ai_pos} carry even a page-title AI mention, "
                     f"and {n_chat_ai} across the whole corpus carry chat-specific AI "
                     "language. The disclosure gap is therefore not something we measured and "
                     "found to be large; it is something our instrument cannot see at all.",
        "what_the_paper_must_say": "The vendor-disclosure axis is fully populated (278 pages "
                                   "carry a vendor whose level we researched) and the "
                                   "site-evidence axis is empty. Any figure that places them "
                                   "side by side would invite the reader to fill the empty one "
                                   "from the full one, which is the error E05's claim C07 "
                                   "corrects.",
    },
    "sample_built_for_the_real_audit": {
        "n": len(sample), "target": TARGET, "seed": SEED,
        "frame": "the 839 widget-positive fetched pages",
        "strata": design,
        "stratification": "detection branch x vendor (top 5 separately, rest pooled) x "
                          "popularity band; sparse vendor strata collapsed with a floor of 3",
        "sector_axis": "NOT included -- H03's sector labels are themselves unvalidated. Add it "
                       "only once sector assignment has been human-checked.",
    },
    "collection_specification_for_the_audit": {
        "what_to_collect_passively": [
            "the rendered landing-page HTML and visible text",
            "a screenshot at a fixed viewport",
            "full resource URLs including PATHS, not just hostnames (the tier signal lives "
            "in the path: /conversations-embed.js vs /web-interactives-embed.js)",
            "the chat launcher element's own markup and any visible label",
            "the privacy-policy and AI-policy URLs if linked from the landing page",
        ],
        "what_must_NOT_be_collected": [
            "anything behind a login, paywall or consent wall",
            "any response to a message sent into a widget -- the design forbids interaction, "
            "and the codebook forbids it again",
            "user-identifying data of any kind",
        ],
        "ethical_position_unchanged": "This is still passive measurement of public landing "
                                      "pages. The addition is storing more of what was already "
                                      "fetched, not fetching more.",
    },
    "deliverables_when_unblocked": [
        "annotation/h01_labels_<initials>.csv x2",
        "annotation/h01_adjudication.csv",
        "then the weighted vendor-claim x site-evidence cross-tab",
    ],
}
W.write_json("h01_site_evidence.json", out)

tex = [
    "% Generated by wwwreviews/code/h01_site_evidence.py -- do not edit by hand.",
    r"\subsection{The disclosure gap we cannot measure}",
    r"\label{sec:disclosuregap}",
    "",
    r"Three reviewers asked for site-specific evidence that a detected widget is actually",
    r"running a generative assistant. We cannot supply it, and the reason is worth stating",
    r"precisely rather than as a limitation in passing.",
    "",
    r"Our crawler stored, per page, the script and iframe hostnames, a 200-character page title,",
    r"and the detector's own verdict. It did not store the HTML, the rendered text, a",
    r"screenshot, the chat launcher's markup, or even the resource \emph{paths} --- only",
    r"hostnames. The product-tier signal a site-level audit would reach for lives in the path",
    r"(\texttt{/conversations-embed.js} against \texttt{/web-interactives-embed.js}), and we",
    r"discarded it at collection time.",
    "",
    r"The one site-visible text field we kept is the page title. It mentions any AI term on",
    f"{n_ai} of {len(fetched):,} fetched pages ({100 * n_ai / len(fetched):.1f}\\%), and",
    f"chat-specific AI language on {n_chat_ai}. Nor is the former a disclosure signal: the",
    r"mentions are overwhelmingly about the \emph{site's own product} --- ``AI Cybersecurity for",
    r"All Your Cloud'', ``Talent Acquisition Platform --- AI-Powered'' --- and say nothing about",
    r"the support channel. Reading them as deployment evidence would repeat precisely the",
    r"vendor-for-site substitution this section exists to prevent.",
    "",
    r"So the honest statement of the disclosure gap is this. Our vendor axis is fully populated:",
    r"278 pages carry a vendor whose public disclosure we researched, and all 20 fingerprinted",
    r"vendors now claim generative capability. Our site axis is empty: for",
    f"{100 * unidentifiable:.1f}\\% of fetched pages there is no site-level signal in the record",
    r"at all. The gap between what vendors claim and what sites show is not something we",
    r"measured and found to be large --- it is something our instrument cannot see. We report",
    r"that, release the sample, codebook and collection specification for the audit that would",
    r"close it, and resist the temptation to fill the empty axis from the full one.",
]
W.write_tex("h01_disclosure_gap.tex", "\n".join(tex))

print("H01 site-level evidence:")
print(f"  STATUS: cannot be run on stored artifacts (no HTML, no text, no paths, no screenshot)")
print(f"  page titles: {n_titles}/{len(fetched)} non-empty; {n_ai} mention an AI term "
      f"({100 * n_ai / len(fetched):.1f}%); {n_chat_ai} use chat-specific AI language")
print(f"    among widget-positive {ai_pos}/{n_pos} ({100 * ai_pos / n_pos:.1f}%), "
      f"among negatives {ai_neg}/{n_neg} ({100 * ai_neg / n_neg:.1f}%)")
print(f"  unidentifiable fraction: {100 * unidentifiable:.1f}% of fetched pages have no "
      f"site-level signal of any kind")
print(f"  sample built: {len(sample)} widget-positive sites across {len(design)} strata")
print(f"  -> annotation/h01_site_worksheet.csv + h01_site_codebook.md")
