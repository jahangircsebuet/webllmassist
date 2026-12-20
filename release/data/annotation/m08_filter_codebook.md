# M08 codebook — was the domain-exclusion filter right?

**Version** 1.0 · **Sample** `m08_filter_worksheet.csv` (200 domains) ·
**Seed** 20261217 · **Built** 2026-12-17

Two regexes removed 6,239 of 100,000 Tranco domains from this study's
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
