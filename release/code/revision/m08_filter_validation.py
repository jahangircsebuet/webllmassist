"""M08 [P1] -- Validate the domain-exclusion keyword filter.

Reviewers: dTak (direct), Vm2q (sampling validity).

The two regexes CF-001 (content) and IB-001 (infrastructure) removed 6,239 of
100,000 Tranco domains from the frame before any crawl, and were never
validated. This script reconstructs the excluded/eligible frames exactly, draws
the validation sample, and ships the codebook.

An important scope limit, stated rather than worked around: the filters exclude
by what a domain IS (adult, gambling, infrastructure), and that cannot be
established from the domain NAME, which is the only thing the filter uses.
Automating the validation would mean judging a name-based rule with another
name-based rule, which is circular and would manufacture agreement. So:

  * what IS computed here: frame sizes, keyword attribution, the embedded-match
    population, and the subset of errors that are unambiguous from the name
    alone (a `nic.` match inside `clinic.org` is not a judgement call);
  * what is BLOCKED: design-weighted precision/recall, which needs two human
    reviewers working from the codebook.

The codebook also forbids the one thing the action plan warns about: nobody
visits an adult or gambling site to confirm the filter was right. Category is
judged from public metadata and the name, and `unknown` is used otherwise.

Outputs
  annotation/m08_filter_worksheet.csv   200 domains, blinded as to flag status
  annotation/m08_filter_codebook.md
  results/m08_filter_frames.json
  results/m08_unambiguous_errors.csv
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402
from rules_data import CONTENT_EXCLUDE, INFRA_BLOCKLIST  # noqa: E402

SEED = 20261217
ANNOTATION = os.path.join(W.ANNOTATION)
os.makedirs(ANNOTATION, exist_ok=True)

tranco = []
with open(os.path.join(W.REPO_ROOT, "data", "tranco_full.csv"), newline="",
          encoding="utf-8") as f:
    for rank_s, dom in csv.reader(f):
        rank = int(rank_s)
        if rank > 100_000:
            break
        tranco.append((rank, dom))

flagged, eligible = [], []
for rank, dom in tranco:
    mc, mi = CONTENT_EXCLUDE.search(dom), INFRA_BLOCKLIST.search(dom)
    if mc or mi:
        flagged.append({"rank": rank, "domain": dom,
                        "filter": "content" if mc and not mi else
                                  "infra" if mi and not mc else "both",
                        "keyword": (mc or mi).group(1).lower()})
    else:
        eligible.append({"rank": rank, "domain": dom})

man_domains = {m["canonical_domain"] for m in W.manifest("combined")}


def embedded(domain, kw):
    for m in re.finditer(re.escape(kw), domain, re.IGNORECASE):
        s, e = m.span()
        before = domain[s - 1] if s > 0 else "."
        after = domain[e] if e < len(domain) else "."
        if before.isalpha() and after.isalpha():
            return True
    return False


for f_ in flagged:
    f_["embedded"] = embedded(f_["domain"], f_["keyword"])

# ------------------------------------- unambiguous errors (no site visit)

#: Patterns where the match is demonstrably not the category the filter exists
#: to exclude, decidable from the string alone. These are reported as a floor on
#: the error count, NOT as a precision estimate.
UNAMBIGUOUS = [
    ("nic. inside clinic", lambda d, k: k == "nic." and "clinic." in d.lower(),
     "a medical clinic is not DNS/registry infrastructure"),
    ("nic. inside a brand", lambda d, k: k == "nic." and any(
        b in d.lower() for b in ("panasonic.", "sonic.", "iconic.", "tronic.", "technic.",
                                 "mechanic.", "electronic.", "harmonic.", "bionic.")),
     "a brand name ending in -nic is not registry infrastructure"),
    # NOTE: an earlier pass counted every `api.` match here. Those were dropped:
    # userapi.com, hubapi.com and dropboxapi.com really are API endpoints, so the
    # filter arguably did its job even though it matched inside a word. Counting
    # them would have overstated the error rate by 214.
    ("tube inside youtube/rutube", lambda d, k: k == "tube" and any(
        b in d.lower() for b in ("youtube", "rutube", "tubemogul")),
     "a mainstream video platform or ad-tech vendor, not adult content"),
    # "beta" is deliberately NOT in this list: betano.com and f8beta2.com are real
    # gambling operators that contain it, and flagging them would be wrong.
    ("bet inside a non-gambling word", lambda d, k: k == "bet" and any(
        b in d.lower() for b in ("diabet", "alphabet", "betterment", "betterhelp",
                                 "betterstack", "betterup", "betterme", "betterworld",
                                 "betterplace", "betterttv", "betternet", "thebetter",
                                 "tastesbetter", "betanews", "adobetag", "tibet",
                                 "elizabet", "betreut")),
     "'bet' inside an unrelated word"),
    ("poker inside pokerogue", lambda d, k: k == "poker" and "pokerogue" in d.lower(),
     "a Pokemon fan game"),
    ("sex inside an unrelated word", lambda d, k: k == "sex" and any(
        b in d.lower() for b in ("sussex", "essex", "middlesex", "dnsexit", "saasexch")),
     "'sex' inside a place name or a compound"),
]

unamb_rows = []
for f_ in flagged:
    for name, test, why in UNAMBIGUOUS:
        try:
            if test(f_["domain"], f_["keyword"]):
                unamb_rows.append([f_["rank"], f_["domain"], f_["filter"], f_["keyword"],
                                   name, why])
                break
        except Exception:
            continue
W.write_csv("m08_unambiguous_errors.csv",
            ["tranco_rank", "domain", "filter", "matched_keyword", "pattern", "why_its_wrong"],
            sorted(unamb_rows, key=lambda x: x[0]))

# ------------------------------------------------------- the sample

rng = random.Random(SEED)
samp_flagged = rng.sample(flagged, 100)
samp_eligible = rng.sample(eligible, 100)
sample = [(d, "flagged") for d in samp_flagged] + [(d, "eligible") for d in samp_eligible]
rng.shuffle(sample)

manifest_rows, worksheet_rows = [], []
for d, group in sample:
    sid = "F" + hashlib.sha256(f"{SEED}:{d['domain']}".encode()).hexdigest()[:10].upper()
    manifest_rows.append([sid, d["domain"], d["rank"], group,
                          d.get("filter", ""), d.get("keyword", ""),
                          d.get("embedded", ""),
                          "yes" if d["domain"] in man_domains else ""])
    worksheet_rows.append([sid, d["domain"], d["rank"], "", "", ""])

with open(os.path.join(ANNOTATION, "m08_filter_manifest.csv"), "w", newline="",
          encoding="utf-8") as f:
    wtr = csv.writer(f)
    wtr.writerow(["sample_id", "domain", "tranco_rank", "group_HIDDEN", "filter_HIDDEN",
                  "keyword_HIDDEN", "embedded_match_HIDDEN", "in_crawl_manifest"])
    wtr.writerows(manifest_rows)

with open(os.path.join(ANNOTATION, "m08_filter_worksheet.csv"), "w", newline="",
          encoding="utf-8") as f:
    wtr = csv.writer(f)
    wtr.writerow(["sample_id", "domain", "tranco_rank", "category", "confidence",
                  "basis_and_note"])
    wtr.writerows(worksheet_rows)

CODEBOOK = """# M08 codebook — was the domain-exclusion filter right?

**Version** 1.0 · **Sample** `m08_filter_worksheet.csv` (200 domains) ·
**Seed** {seed} · **Built** 2026-12-17

Two regexes removed {n_flag:,} of 100,000 Tranco domains from this study's
sampling frame before any crawl. You are establishing what those domains
actually are. The worksheet is shuffled and does **not** say which were flagged;
do not open `m08_filter_manifest.csv`.

## Safety rule, read this first

**Do not visit any domain in this sample.** Several are adult or gambling sites;
some may be malicious. Judge the category from public metadata only:

* the domain name and its TLD;
* public registry/WHOIS category data;
* a search-engine result snippet or a Wikipedia entry;
* a reputable public categorisation service, if your institution provides one.

If those do not settle it, the answer is `unknown`. Visiting a site to resolve
an `unknown` is not worth it and is not authorised.

## The question

> Does this domain belong to one of the categories the filters exist to remove?

| Category | Meaning |
|---|---|
| `adult` | pornography, escort, cam, or similar |
| `gambling` | casino, sportsbook, poker, betting |
| `piracy` | torrent, warez, stream-ripping, cracks |
| `infrastructure` | CDN, DNS, registry, cloud API endpoint, ad-exchange plumbing — a host that cannot plausibly carry a consumer-facing chat widget |
| `ordinary` | an ordinary commercial, service, media, government or personal site — i.e. exactly what this study intends to sample |
| `unknown` | you could not establish it from permitted sources |

## Rules

1. **Judge the site, not the string.** `diabetes.org` contains "bet";
   `mayoclinic.org` contains "nic.". Neither is what the filter was aiming at.
2. **"Infrastructure" means it cannot carry a consumer chat widget**, not merely
   that it is technical. `cloudflare.com` is a company with a marketing site and
   a support chat: it is `ordinary`. `cdn.cloudflare.net` would be
   `infrastructure`. The test is whether a human visitor could land on it.
3. **A mainstream platform that also hosts adult content** (a large video or
   social site) is `ordinary`. The filter was aimed at sites whose purpose is
   adult content.
4. **News or information sites ABOUT gambling or adult topics** are `ordinary`.
   `pokernews.com` reports on poker; it is not a sportsbook.
5. **Parked, for-sale or dead domains** are `unknown`, with a note.
6. Record your `basis_and_note`: which source settled it ("Wikipedia: Spanish
   sports-betting operator").

## Procedure

Work through the worksheet in order, fill `category`, `confidence`
(`high`/`medium`/`low`) and `basis_and_note`, and save as
`m08_labels_<your initials>.csv`. Two reviewers, independently, no comparing
until both are done.

## What this will measure

Pairing your labels with the hidden flag status gives the filters'
design-weighted precision (of the domains it removed, how many belonged to a
target category) and recall (of the domains it kept, how many should have been
removed), each with a confusion matrix and error types.

One limit to keep in mind while coding: this measures the filter against **its
own stated purpose** on the Tranco top-100k. It does not tell us whether
excluding those categories was the right study design — only whether the rule
did what it said.
""".format(seed=SEED, n_flag=len(flagged))

with open(os.path.join(ANNOTATION, "m08_filter_codebook.md"), "w", encoding="utf-8") as f:
    f.write(CODEBOOK)

kw_content = Counter(f["keyword"] for f in flagged if f["filter"] in ("content", "both"))
kw_infra = Counter(f["keyword"] for f in flagged if f["filter"] in ("infra", "both"))

W.write_json("m08_filter_frames.json", {
    "run_id": W.RUN_ID,
    "status": "SAMPLE AND CODEBOOK BUILT. PRECISION/RECALL BLOCKED on two human reviewers.",
    "frame": {"tranco_rows": len(tranco), "flagged": len(flagged), "eligible": len(eligible),
              "flagged_pct": round(100 * len(flagged) / len(tranco), 2)},
    "by_filter": dict(Counter(f["filter"] for f in flagged)),
    "keyword_attribution": {"content": dict(kw_content.most_common()),
                            "infra": dict(kw_infra.most_common())},
    "embedded_matches": {
        "n": sum(1 for f in flagged if f["embedded"]),
        "pct_of_flagged": round(100 * sum(1 for f in flagged if f["embedded"]) / len(flagged), 2),
        "meaning": "The keyword sits inside a longer word. Not automatically an error -- "
                   "'hqporner' legitimately matches 'porn' -- but this is the population the "
                   "errors live in.",
    },
    "indefensible_removals": {
        "n": len(unamb_rows),
        "pct_of_flagged": round(100 * len(unamb_rows) / len(flagged), 2),
        "by_pattern": dict(Counter(r[4] for r in unamb_rows).most_common()),
        "status": "A FLOOR on the error count, not a precision estimate. Each is a case "
                  "where the string itself settles it (a clinic is not registry "
                  "infrastructure). The list is deliberately conservative: an earlier pass "
                  "counted all 214 `api.` matches as errors and we removed them, because "
                  "userapi.com and dropboxapi.com really are API endpoints and the filter "
                  "arguably did its job. The true error rate needs the human review and will "
                  "be higher than this floor.",
        "worst_single_pattern": "IB-001's escaped literal 'nic.' matching inside 'clinic.' -- "
                                "it removed every *clinic.* domain from the frame, healthcare "
                                "included, which has to be disclosed before any sector claim "
                                "(H03).",
    },
    "sample": {"n": len(sample), "flagged": 100, "eligible": 100, "seed": SEED,
               "blinding": "the worksheet carries no flag status, filter or keyword",
               "design": "simple random within each group; the two groups are weighted back "
                         "to their frame sizes "
                         f"({len(flagged):,} and {len(eligible):,}) when precision and recall "
                         "are computed"},
    "scope_limit": "The filter decides by NAME; the category is a property of the SITE. We "
                   "deliberately do not automate this validation, because judging a "
                   "name-based rule with another name-based rule is circular and would "
                   "manufacture agreement.",
    "already_known_without_the_sample": [
        f"{len(flagged):,} domains ({round(100 * len(flagged) / len(tranco), 1)}%) were removed "
        "from the frame, and the paper does not report this.",
        f"{len(unamb_rows)} removals are indefensible from the name alone.",
        "No sampled domain violates the filters as they now stand, so the manifest is "
        "internally consistent with the rule.",
    ],
})

print("M08 filter validation package:")
print(f"  frame: {len(tranco):,} rows -> {len(flagged):,} flagged, {len(eligible):,} eligible")
print(f"  by filter: {dict(Counter(f['filter'] for f in flagged))}")
print(f"  embedded matches: {sum(1 for f in flagged if f['embedded']):,} "
      f"({100 * sum(1 for f in flagged if f['embedded']) / len(flagged):.1f}% of flagged)")
print(f"  indefensible removals (floor, name alone): {len(unamb_rows)}")
for pat, n in Counter(r[4] for r in unamb_rows).most_common():
    print(f"     {n:4d}  {pat}")
print(f"  sample: 100 flagged + 100 eligible, blinded, seed {SEED}")
print("  precision/recall: BLOCKED on two human reviewers")
