# H03 codebook — sector assignment

**Version** 1.0 · **Sample** `h03_sector_worksheet.csv` · **Seed** 20261217

Sectors are fixed before any analysis so that the categories cannot be chosen to
produce a result: `ecommerce`, `finance`, `healthcare`, `education`,
`government`, `media_news`, `technology`, `travel_hospitality`, `other`,
`unknown`.

## Rules

1. **Primary sector = what the organisation's main business is**, not what its
   website is built with. A clothing retailer running a React app is
   `ecommerce`, not `technology`.
2. **`technology` is for organisations whose product is technology**, sold to
   others. Almost every site uses technology; that is not the test.
3. **Multi-sector organisations**: pick the dominant line of business as
   `sector` and record the other as `secondary_sector`. A bank's insurance arm
   does not make it `healthcare`.
4. **Judge from the landing page and the organisation's own description.** Do
   not log in or pay.
5. **`unknown`** for parked domains, pages you cannot read, and sites whose
   business you genuinely cannot determine. Do not guess to avoid a blank.
6. Record `basis`: what told you ("masthead says 'regional daily newspaper'").

## Why your labels matter more than usual here

The provisional labels this study generated automatically match a sector keyword
in the domain or page title. That instrument assigns `unknown` to a large share
of the corpus and matches more than one sector for many others. Any adoption
rate computed on those labels would be measuring the keyword list. Yours are the
gate on whether a sector analysis is reported at all.

## One thing you should know while coding

The sampling frame for this study was filtered by two name-based regexes before
any crawling, and one of them (`nic.`) removed every domain containing
`clinic.` — Mayo Clinic, Cleveland Clinic and others. Healthcare is therefore
under-represented in the frame by construction. Your labels will measure what is
*in the corpus*; they cannot repair what was removed before the corpus existed.
