# H01 codebook — site-level AI disclosure and the disclosure gap

**Version** 1.0 · **Sample** `h01_site_worksheet.csv` (300 widget-positive sites) ·
**Seed** 20261217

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
