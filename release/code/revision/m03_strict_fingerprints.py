"""M03 [P0] -- Audit the strict HubSpot and vendor fingerprints.

Reviewer bXTg asked specifically whether the 143 HubSpot attributions are real
chat detections or HubSpot marketing-tag detections. They are substantially the
latter, and this script quantifies it.

Every one of the 278 vendor attributions is decomposed into WHICH fingerprint
hostname fired, and each fingerprint is tiered:

  chat_specific    the hostname serves the vendor's chat/messaging product
  platform_general the hostname is the vendor's general platform, tracking tag
                   or CDN, and ships whether or not chat is enabled

The HubSpot tiering is grounded in HubSpot's own documentation, fetched
2026-12-17: the tracking code at js.hs-scripts.com is REQUIRED for chat but does
NOT install it ("the chat widget is not included automatically"; "Features that
depend on the tracking code, such as live chat widgets, will not load" without
it). So hs-scripts.com is a necessary-not-sufficient condition, and js.hubspot.com
/ app.hubspot.com serve forms, CTAs, web-interactives and the app UI.

A strict detector is then re-run over the stored records. Two honest limits on
what the result can mean:

  * The strict pass can only SUBTRACT. Where a vendor page would also have
    tripped the generic DOM branch, detect() never recorded it -- generic_hit
    is computed and then discarded whenever a provider matched -- so strict
    non-chat pages cannot be rescued by the weaker signal.
  * Hostnames, not paths, were stored. js.hubspot.com/web-interactives-embed.js
    and js.hubspot.com/<anything-else>.js are indistinguishable here.

Outputs
  results/m03_fingerprint_tiers.json
  results/m03_attribution_decomposition.csv   one row per vendor-attributed page
  tex/m03_hubspot.tex
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402
from rules_data import VENDOR_HOST_FINGERPRINTS as VH  # noqa: E402

# tier, basis, confidence
TIERS = {
    # ---------------- HubSpot: the vendor bXTg asked about
    "usemessages.com": ("chat_specific",
                        "HubSpot's Conversations/Messages embed host; the product this host is "
                        "named for IS the chat product. In this corpus it appears without any "
                        "HubSpot tracking host on only 5 of 45 pages, consistent with being "
                        "the chat layer loaded on top of the tracking code.", "medium-high"),
    "hs-scripts.com": ("platform_general",
                       "HubSpot tracking code. HubSpot's own docs (fetched 2026-12-17) state "
                       "the chat widget 'is not included automatically' and that chat merely "
                       "'depends on' this code. Necessary, not sufficient.", "high (vendor doc)"),
    "hubspot.com": ("platform_general",
                    "js.hubspot.com / app.hubspot.com / js-eu1.hubspot.com serve forms, CTAs, "
                    "web-interactives and the HubSpot app UI. No chat-specific meaning.",
                    "high"),
    # ---------------- other vendors, same treatment
    "widget.intercom.io": ("chat_specific", "Intercom's Messenger widget host.", "high"),
    "intercomcdn.com": ("platform_general",
                        "Intercom's general asset CDN; also serves Articles/Help Center.",
                        "medium"),
    "widget.drift.com": ("chat_specific", "Drift's widget host.", "high"),
    "js.driftt.com": ("chat_specific", "Drift's widget loader.", "medium-high"),
    "zdassets.com": ("chat_specific",
                     "Zendesk's static.zdassets.com serves the Web Widget snippet. It also "
                     "serves Help Center theme assets, so this tier is the least certain of "
                     "the chat_specific set.", "medium"),
    "zendesk.com": ("platform_general",
                    "Zendesk's general platform/Help Center hostnames.", "high"),
    "salesforceliveagent.com": ("chat_specific", "Salesforce Live Agent chat host.", "high"),
    "service.force.com": ("platform_general",
                          "Salesforce Service Cloud generally, not chat-specific.", "medium"),
    "freshchat.com": ("chat_specific", "Freshchat is the chat product.", "high"),
    "freshworks.com": ("platform_general",
                       "Freshworks' general platform host across all their products.", "high"),
    "tidio.co": ("chat_specific", "Tidio is a chat-only vendor.", "high"),
    "crisp.chat": ("chat_specific", "Crisp's chat host.", "high"),
    "livechatinc.com": ("chat_specific", "LiveChat's widget host.", "high"),
    "tawk.to": ("chat_specific", "tawk.to is a chat-only vendor.", "high"),
    "olark.com": ("chat_specific", "Olark is a chat-only vendor.", "high"),
    "ada.support": ("chat_specific", "Ada is a chat-only vendor.", "high"),
    "kustomerapp.com": ("chat_specific", "Kustomer's widget app host.", "medium-high"),
    "kustomer.com": ("platform_general", "Kustomer's general platform host.", "medium"),
    "gorgias.chat": ("chat_specific", "Gorgias' chat host, named for the product.", "high"),
    "gorgias.com": ("platform_general", "Gorgias' general platform host.", "high"),
    "lpsnmedia.net": ("chat_specific", "LivePerson's messaging media host.", "medium-high"),
    "liveperson.net": ("platform_general", "LivePerson's general platform host.", "medium"),
    "mypurecloud.com": ("chat_specific",
                        "Genesys Cloud; apps.mypurecloud.* serves the web messenger.",
                        "medium"),
    "sierra.ai": ("chat_specific", "Sierra is a conversational-AI-only vendor.", "high"),
    "decagon.ai": ("chat_specific", "Decagon is a conversational-AI-only vendor.", "high"),
    "forethought.ai": ("chat_specific", "Forethought is a support-AI-only vendor.", "high"),
    "chatbot.com": ("chat_specific", "Chatbot.com is a chat-only vendor.", "high"),
}
assert set(TIERS) == set(VH), set(TIERS) ^ set(VH)

rows = W.dedup(W.crawl_rows("combined"), "first_ok_wins")
fetched = [r for r in rows if r["fetch_status"] == "ok"]
registry, _ = W.vendor_registry()


def hosts(r):
    return set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or []))


# -------------------------------------------------- decompose every attribution

out_rows = []
per_vendor = defaultdict(lambda: Counter())
strict_pages, loose_only_pages, unreplayable = set(), set(), set()
for r in fetched:
    v = r.get("provider_candidate")
    if not v:
        continue
    fired = sorted({fp for h in hosts(r) for fp in VH if fp in h and VH[fp] == v})
    matched_hosts = sorted({h for h in hosts(r) for fp in VH if fp in h and VH[fp] == v})
    tiers = {TIERS[fp][0] for fp in fired}
    if not fired:
        verdict = "UNREPLAYABLE (firing host dropped by the 25-host storage cap)"
        unreplayable.add(r["domain_id"])
    elif "chat_specific" in tiers:
        verdict = "strict: chat-specific host present"
        strict_pages.add(r["domain_id"])
    else:
        verdict = "loose only: platform/tracking host, no chat-specific host"
        loose_only_pages.add(r["domain_id"])
    per_vendor[v][verdict.split(":")[0]] += 1
    out_rows.append([r["domain_id"], r["canonical_domain"], r["tranco_rank"],
                     r["popularity_decile"], v, registry[v]["evidence_level"],
                     ";".join(fired), ";".join(matched_hosts),
                     ";".join(sorted(tiers)), verdict])

W.write_csv("m03_attribution_decomposition.csv",
            ["domain_id", "canonical_domain", "tranco_rank", "popularity_decile", "vendor",
             "vendor_disclosure_level", "fingerprints_fired", "matching_hosts", "tiers",
             "strict_verdict"],
            sorted(out_rows, key=lambda x: (x[4], x[2])))

# --------------------------------------------------------- HubSpot detail

hub = [r for r in fetched if r.get("provider_candidate") == "HubSpot"]
hub_combo = Counter()
for r in hub:
    fired = tuple(sorted({fp for h in hosts(r) for fp in VH if fp in h and VH[fp] == "HubSpot"}))
    hub_combo[fired] += 1
hub_strict = sum(1 for r in hub if r["domain_id"] in strict_pages)
hub_loose = sum(1 for r in hub if r["domain_id"] in loose_only_pages)
hub_unrepl = sum(1 for r in hub if r["domain_id"] in unreplayable)

# does usemessages ever appear without the tracking code? (consistency check)
um = [r for r in fetched if any("usemessages.com" in h for h in hosts(r))]
um_without_tracking = [r["canonical_domain"] for r in um
                       if not any("hs-scripts.com" in h or "hubspot.com" in h for h in hosts(r))]

# ------------------------------------------------------ strict re-detection

N = len(fetched)
pos_loose = sum(1 for r in fetched if r.get("widget_present"))
vend_loose = sum(1 for r in fetched if W.detection_branch(r) == "vendor")
gen = sum(1 for r in fetched if W.detection_branch(r) == "generic_only")
vend_strict = len(strict_pages)
pos_strict_combined = vend_strict + gen  # generic branch untouched

ci_vend_loose = W.rate_ci(vend_loose, N)
ci_vend_strict = W.rate_ci(vend_strict, N)
ci_pos_loose = W.rate_ci(pos_loose, N)
ci_pos_strict = W.rate_ci(pos_strict_combined, N)

# evidence-level mix before/after
lvl_loose, lvl_strict = Counter(), Counter()
for r in fetched:
    v = r.get("provider_candidate")
    if not v:
        continue
    lvl_loose[registry[v]["evidence_level"]] += 1
    if r["domain_id"] in strict_pages:
        lvl_strict[registry[v]["evidence_level"]] += 1

vend_counts_loose = Counter(r["provider_candidate"] for r in fetched if r.get("provider_candidate"))
vend_counts_strict = Counter(r["provider_candidate"] for r in fetched
                             if r["domain_id"] in strict_pages)

out = {
    "run_id": W.RUN_ID,
    "fingerprint_tiers": {fp: {"vendor": VH[fp], "tier": TIERS[fp][0], "basis": TIERS[fp][1],
                               "confidence": TIERS[fp][2]} for fp in sorted(TIERS)},
    "hubspot": {
        "attributions": len(hub),
        "by_fingerprint_combination": {("+".join(k) or "(none stored)"): v
                                       for k, v in hub_combo.most_common()},
        "strict_chat_specific": hub_strict,
        "loose_platform_only": hub_loose,
        "unreplayable": hub_unrepl,
        "headline": f"{hub_loose} of {len(hub)} HubSpot attributions "
                    f"({100 * hub_loose / len(hub):.0f}%) rest on a HubSpot platform or "
                    f"tracking hostname with no chat-specific host present. Only {hub_strict} "
                    f"({100 * hub_strict / len(hub):.0f}%) carry js.usemessages.com.",
        "the_58": "58 pages matched on the bare `hubspot.com` fingerprint alone -- "
                  "js.hubspot.com / app.hubspot.com / js-eu1.hubspot.com, which serve forms, "
                  "CTAs, web-interactives and the app UI. On the stored evidence these are "
                  "HubSpot-customer detections, not chat detections.",
        "vendor_doc_basis": "HubSpot knowledge base, 'Install the HubSpot tracking code' "
                            "(fetched 2026-12-17): the chat widget 'is not included "
                            "automatically', and chat is listed as a feature that merely "
                            "'depends on' the tracking code.",
        "usemessages_consistency_check": {
            "pages_with_usemessages": len(um),
            "of_those_without_any_hubspot_tracking_host": len(um_without_tracking),
            "examples": um_without_tracking[:5],
            "reading": "js.usemessages.com appears without any HubSpot tracking host on only "
                       "5 of 45 pages (11%), and one of those 5 hit the 25-host storage cap. "
                       "That is what you would expect of a chat layer loaded on top of the "
                       "tracking code, and is why we treat it, rather than hs-scripts.com, as "
                       "the chat-specific signal.",
            "attribution_race_observed": "45 pages carry js.usemessages.com but only 44 are "
                       "attributed to HubSpot. limestonenetworks.com carries both HubSpot and "
                       "LiveChat hosts and detect()'s set-iteration order handed it to "
                       "LiveChat -- defect D1 of E04, observed in the wild.",
        },
    },
    "per_vendor": {v: dict(c) for v, c in sorted(per_vendor.items())},
    "vendor_counts": {"loose": dict(vend_counts_loose.most_common()),
                      "strict": dict(vend_counts_strict.most_common())},
    "rates": {
        "vendor_branch_loose": {"k": vend_loose, "n": N, "pct": round(100 * vend_loose / N, 2),
                                "ci": [round(100 * ci_vend_loose["lo"], 2),
                                       round(100 * ci_vend_loose["hi"], 2)]},
        "vendor_branch_strict": {"k": vend_strict, "n": N, "pct": round(100 * vend_strict / N, 2),
                                 "ci": [round(100 * ci_vend_strict["lo"], 2),
                                        round(100 * ci_vend_strict["hi"], 2)]},
        "combined_loose": {"k": pos_loose, "n": N, "pct": round(100 * pos_loose / N, 2),
                           "ci": [round(100 * ci_pos_loose["lo"], 2),
                                  round(100 * ci_pos_loose["hi"], 2)]},
        "combined_strict": {"k": pos_strict_combined, "n": N,
                            "pct": round(100 * pos_strict_combined / N, 2),
                            "ci": [round(100 * ci_pos_strict["lo"], 2),
                                   round(100 * ci_pos_strict["hi"], 2)]},
        "note": "The combined strict figure keeps the generic branch untouched. It is an "
                "ALTERNATIVE detector configuration, not a corrected estimate: the strict pass "
                "has not been validated against human labels any more than the loose one has.",
    },
    "evidence_level_mix": {"loose": dict(lvl_loose), "strict": dict(lvl_strict),
                           "effect": "Level A falls from "
                                     f"{lvl_loose['A']} to {lvl_strict['A']} attributions, "
                                     "because HubSpot -- a Level A vendor -- supplies most of "
                                     "the loss. The disclosure-level mix in Table 1 is "
                                     "therefore substantially an artifact of one vendor's "
                                     "marketing tag."},
    "limits": [
        "The strict pass can only subtract. detect() computes generic_hit and then discards it "
        "whenever a provider matched, so a page demoted here cannot be rescued by the DOM "
        "branch even if that branch would have fired. The true strict-combined figure is "
        "therefore a LOWER bound on what the same pipeline with full logging would produce.",
        "Only hostnames were stored, not paths, so js.hubspot.com/web-interactives-embed.js is "
        "indistinguishable from any other js.hubspot.com resource.",
        f"{len(unreplayable)} attributions across all vendors cannot be replayed at all because "
        "the firing host was dropped by the 25-host storage cap.",
        "The tiering is a documented judgement, not a measurement. Where a host's tier is "
        "uncertain (zdassets.com, intercomcdn.com, mypurecloud.com) the confidence field says "
        "so, and a reviewer can re-tier and re-run.",
    ],
}
W.write_json("m03_fingerprint_tiers.json", out)

tex = [
    "% Generated by wwwreviews/code/m03_strict_fingerprints.py -- do not edit by hand.",
    r"\subsection{Are the HubSpot detections chat detections?}",
    r"\label{sec:hubspot}",
    "",
    r"Largely not, and a reviewer was right to ask. HubSpot supplies "
    f"{len(hub)} of our {vend_loose} vendor-fingerprint detections "
    f"({100 * len(hub) / vend_loose:.0f}\\%), so whatever is true of HubSpot is",
    r"substantially true of our fingerprint branch. Decomposing each attribution by which",
    r"hostname actually fired:",
    "",
    r"\begin{itemize}\itemsep1pt",
    f"\\item {hub_combo[('hubspot.com',)]} pages matched the bare \\texttt{{hubspot.com}} "
    r"fingerprint alone (\texttt{js.hubspot.com}, \texttt{app.hubspot.com}, "
    r"\texttt{js-eu1.hubspot.com}), which serve forms, CTAs, web-interactives and the HubSpot "
    r"app UI and carry no chat-specific meaning;",
    f"\\item {hub_strict} pages carry \\texttt{{js.usemessages.com}}, HubSpot's Conversations "
    r"embed, the one host in the set named for the chat product;",
    f"\\item {hub_loose} pages in total ({100 * hub_loose / len(hub):.0f}\\%) carry only a "
    r"platform or tracking hostname.",
    r"\end{itemize}",
    "",
    r"The tracking-code host \texttt{js.hs-scripts.com} cannot close the gap. HubSpot's own",
    r"documentation states the chat widget ``is not included automatically'' and lists live",
    r"chat as a feature that merely \emph{depends on} the tracking code --- necessary, not",
    r"sufficient. We accordingly tier every fingerprint in the dictionary as chat-specific or",
    r"platform-general (Appendix) and re-run a strict pass over the stored records.",
    "",
    r"\begin{table}[t]", r"\centering",
    r"\caption{Strict versus loose fingerprinting. The strict pass requires a chat-specific "
    r"hostname. It is an alternative detector configuration, not a correction: neither pass "
    r"has been validated against human labels. Note also that it can only subtract --- "
    r"\texttt{detect()} discarded the generic-DOM result whenever a vendor matched, so a "
    r"demoted page cannot be rescued by the weaker signal, and the strict combined figure is a "
    r"lower bound.}",
    r"\label{tab:strictfp}", r"\footnotesize",
    r"\begin{tabular}{@{}lrrr@{}}", r"\toprule",
    r"Detector configuration & $k$ & \% of 4,806 & 95\% CI \\", r"\midrule",
    f"Vendor branch, loose (as submitted) & {vend_loose} & {100 * vend_loose / N:.2f} & "
    f"[{100 * ci_vend_loose['lo']:.1f}, {100 * ci_vend_loose['hi']:.1f}] \\\\",
    f"Vendor branch, strict (chat-specific host) & {vend_strict} & {100 * vend_strict / N:.2f} & "
    f"[{100 * ci_vend_strict['lo']:.1f}, {100 * ci_vend_strict['hi']:.1f}] \\\\",
    r"\addlinespace[2pt]",
    f"Combined, loose (the headline) & {pos_loose} & {100 * pos_loose / N:.2f} & "
    f"[{100 * ci_pos_loose['lo']:.1f}, {100 * ci_pos_loose['hi']:.1f}] \\\\",
    f"Combined, strict & {pos_strict_combined} & {100 * pos_strict_combined / N:.2f} & "
    f"[{100 * ci_pos_strict['lo']:.1f}, {100 * ci_pos_strict['hi']:.1f}] \\\\",
    r"\addlinespace[2pt]",
    f"HubSpot attributions, loose & {len(hub)} & {100 * len(hub) / N:.2f} & -- \\\\",
    f"HubSpot attributions, strict & {hub_strict} & {100 * hub_strict / N:.2f} & -- \\\\",
    r"\bottomrule", r"\end{tabular}", r"\end{table}",
    "",
    r"The consequence runs past the headline. Level~A attributions fall from "
    f"{lvl_loose['A']} to {lvl_strict['A']} under the strict pass, because HubSpot is a Level~A",
    r"vendor and supplies most of the loss --- so the disclosure-level mix we reported is",
    r"substantially an artifact of one vendor's marketing tag rather than a property of the",
    r"deployed landscape. This is the clearest single illustration of why the paper's claims",
    r"now stop at detector output.",
]
W.write_tex("m03_hubspot.tex", "\n".join(tex))

print("M03 strict fingerprint audit:")
print(f"  HubSpot: {len(hub)} attributions -> strict {hub_strict}, "
      f"platform-only {hub_loose}, unreplayable {hub_unrepl}")
for k, v in hub_combo.most_common():
    print(f"     {v:4d}  {'+'.join(k) or '(none stored)'}")
print(f"  usemessages.com on {len(um)} pages, "
      f"{len(um_without_tracking)} of them without any HubSpot tracking host")
print(f"  vendor branch: {vend_loose} loose -> {vend_strict} strict "
      f"({100 * vend_loose / N:.2f}% -> {100 * vend_strict / N:.2f}%)")
print(f"  combined:      {pos_loose} loose -> {pos_strict_combined} strict "
      f"({100 * pos_loose / N:.2f}% -> {100 * pos_strict_combined / N:.2f}%)")
print(f"  Level A attributions: {lvl_loose['A']} -> {lvl_strict['A']};  "
      f"Level C: {lvl_loose['C']} -> {lvl_strict['C']}")
print("  per-vendor strict retention:")
for v in sorted(vend_counts_loose, key=lambda x: -vend_counts_loose[x]):
    print(f"     {v:34s} {vend_counts_strict.get(v, 0):3d}/{vend_counts_loose[v]:3d}")
