<!--
INTERNAL HEADER -- not part of the 5,000-character response. The submission
form counts everything outside HTML comments; check it with
    python3 wwwreviews/code/response_chars.py

Before sending:
 1. Section numbers refer to the compiled writeup/revised.tex. Re-verify with
    python3 wwwreviews/code/section_numbers.py --check
 2. The weakness headings come from the review traceability in
    WebLLMAssist_WWW2027_Review_Address_Action_Plan.md, not from bXTg's
    verbatim text. Check each against what the reviewer actually wrote.
Companion letters: author_response_{EEEn,dTak,Vm2q}.md
-->

**Response to Reviewer bXTg**

Thank you. Two of your questions changed results rather than prompting a defence of them.

**W1. The headline is unvalidated.** Agreed. 561 of 839 detections (66.9%) come from eight CSS selectors with no vendor evidence, and on hand-built fixtures four of ten clear negatives are false positives, every one from that branch (§6.2). The value is unchanged; what it means is now scoped — an observed detector-positive rate over the pages we fetched, explicitly not prevalence and not a population estimate (§3.2). Validation needs two human annotators; the sample, codebook and estimator are released (§8.3). No precision, recall or F1 appears anywhere in the paper.

**W2. Is the HubSpot fingerprint counting marketing tags as chat?** Yes, mostly — thank you, this changed a result. Splitting all 143 HubSpot attributions by which hostname actually fired: 58 matched only js./app.hubspot.com, which serve forms, CTAs and the app UI; 19 only hs-scripts.com, the tracking code; 17 both of those; and 5 lost the firing host to a storage cap. Only 44 carry js.usemessages.com, HubSpot's Conversations embed. HubSpot's own documentation says the chat widget "is not included automatically" and that live chat depends on the tracking code — necessary, not sufficient. A strict pass requiring a chat-specific host moves the vendor branch 278→171 and the headline 839→732 (Table 3). The consequence runs past the headline: Level A attributions fall 224→117 while Level C is unchanged, because HubSpot supplies nearly all the loss, so the disclosure mix we reported was substantially one vendor's marketing tag (§6.3). Two limits: the strict pass can only subtract, so 732 is a lower bound; and we stored hostnames, not paths.

**W3. No site-specific generative evidence.** We cannot supply it, and §6.9 now says exactly why. We stored hostnames, a 200-character page title and the verdict — no HTML, no rendered text, no screenshot, no resource paths. The product-tier signal lives in the path (/conversations-embed.js versus /web-interactives-embed.js) and we discarded it at collection time. The one page-visible field we kept mentions AI on 92 of 4,806 pages, and those mentions are about the site's own product, not its support channel. 98.1% of fetched pages carry no site-level signal at all. We report that rather than fill the empty axis from the full one.

**W4. Tables 6 and 7 of the submitted version disagree: 263/10 versus 262/11.** Not a disagreement between tables. The re-fetch script reruns the classifier immediately before each fetch, so every domain is classified twice, 2.5 hours apart. Exactly one domain moved — pickaweb.co.uk, 403 to 200 with a non-blocking file — and its page fetch then failed, so it is in neither the 266 re-fetches nor the 38 detections. Both stages agree on 273 judged fetchable, 266 re-fetched and 38 positive. Both tables are retained (now Tables 18 and 19) and §7 states the two-stage sequence, so the two splits are both correct rather than contradictory.

**W5. What is bzrcdn.openai.com?** An advertising/conversion pixel, resolved from the stored records (§6.4). It appears as a script on all 121 pages and as an iframe on none, where chat widgets here are overwhelmingly iframes; its rate is stable across the two crawls; and all fifteen of its highest-lift co-occurring hosts are ad or tracking pixels, none a chat vendor. The figure that looked alarming — 48.8% detection against a 17.5% base rate — is confounding. These pages run 5.9 ad pixels on average against 1.5 overall, and the odds ratio falls from 4.76 [3.31, 6.86] to 1.14 [0.75, 1.72] once pixel count and third-party host count are controlled. We withdraw the suggestion that it might be an undetected assistant. We do not claim to know what OpenAI uses it for.

**W6. Label and count inconsistencies.** The counts reproduce: we re-derived 256 reported values from the raw records and found no arithmetic discrepancy. The labels were genuinely ambiguous, and that is fixed structurally (§3.1): one letter namespace carried two constructs, so D meant both "a vendor host matched" and "the vendor is non-committal". One further error surfaced that review had not flagged, and we report it rather than let it stand — the evidence-distribution table paired a 32-vendor numerator with the 278-site count from the 20-vendor dictionary alone. Twenty-one vendors are detected across both dictionaries, not "13 of 32" (§6.8).
