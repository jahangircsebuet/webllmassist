"""Post-hoc re-scan added in response to a methodology-enhancement document
(vendor/customer research seed for a provider->product->customer graph).
Re-scans already-collected script_hosts/iframe_hosts on fetched-ok domains
against an EXTENDED fingerprint set covering vendors outside the original
20-vendor dictionary, using only hostnames independently verified against
each vendor's own documentation (not the research seed's unverified leads).
No new crawling is performed -- this reuses output/widgets*.jsonl as-is.
"""
import json

EXTENDED_VENDOR_FINGERPRINTS = {
    # Verified this session via vendor documentation (02_detect_widgets.py's
    # original 20-vendor dictionary is left untouched; this is a separate,
    # disclosed post-hoc extension).
    "cdn.chatbase.co": "Chatbase", "www.chatbase.co": "Chatbase",
    "cdn.botpress.cloud": "Botpress", "files.bpcontent.cloud": "Botpress", "bpcontent.cloud": "Botpress",
    "cdn.voiceflow.com": "Voiceflow", "general-runtime.voiceflow.com": "Voiceflow", "runtime-api.voiceflow.com": "Voiceflow",
    "udify.app": "Dify.ai",
    "sitegpt.ai": "SiteGPT",
    "cdn.customgpt.ai": "CustomGPT.ai", "app.customgpt.ai": "CustomGPT.ai",
    "cdn.reamaze.com": "Re:amaze",
    # Found independently in the first fingerprint-undercount analysis
    # (already disclosed in the paper's Method section).
    "static.zohocdn.com": "Zoho SalesIQ", "salesiq.zoho.com": "Zoho SalesIQ",
    "salesiq.zohopublic.com": "Zoho SalesIQ", "salesiq.zohopublic.ca": "Zoho SalesIQ",
    "salesiq.zohopublic.in": "Zoho SalesIQ", "salesiq.zohopublic.eu": "Zoho SalesIQ",
    "salesiq.zohopublic.com.au": "Zoho SalesIQ", "salesiq.zoho.in": "Zoho SalesIQ",
    "forms.zoho.in": "Zoho SalesIQ", "desk.zoho.com": "Zoho SalesIQ",
    "cdn.brevo.com": "Brevo", "plugin.brevo.com": "Brevo",
    "app.chatwoot.com": "Chatwoot",
    "call.chatra.io": "Chatra",
    "maxnet.widget.helpcrunch.com": "HelpCrunch",
}


def load_fetched_ok():
    # first-ok-wins, matching the dedup rule disclosed in the paper's
    # Experimental Setup section and implemented in 03b_analyze_combined.py.
    # An earlier version of this function overwrote on every "ok" row
    # (last-ok-wins), inconsistent with that rule -- fixed here.
    rows = list(map(json.loads, open("output/widgets.jsonl"))) + list(map(json.loads, open("output/widgets_extended.jsonl")))
    by_domain = {}
    for r in rows:
        if r.get("fetch_status") == "ok" and r["domain_id"] not in by_domain:
            by_domain[r["domain_id"]] = r
    return list(by_domain.values())


def main():
    rows = load_fetched_ok()
    by_vendor = {}
    newly_detected_domains = set()
    for r in rows:
        hosts = set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or []))
        matched_vendors = {EXTENDED_VENDOR_FINGERPRINTS[h] for h in hosts if h in EXTENDED_VENDOR_FINGERPRINTS}
        for v in matched_vendors:
            by_vendor.setdefault(v, []).append(r["canonical_domain"])
        if matched_vendors and not r.get("widget_present"):
            newly_detected_domains.add(r["domain_id"])

    print(f"Fetched-ok domains scanned: {len(rows)}")
    print(f"Domains matching an extended-dictionary vendor: {sum(len(v) for v in by_vendor.values())} hits across {len(by_vendor)} vendors")
    for v, doms in sorted(by_vendor.items(), key=lambda kv: -len(kv[1])):
        print(f"  {v:16s} {len(doms)} domains")
    print(f"Domains previously coded as NO WIDGET that an extended vendor match reclassifies: {len(newly_detected_domains)}")
    print(f"Revised prevalence if these are added as detections: {(839 + len(newly_detected_domains))}/4806 = {100*(839 + len(newly_detected_domains))/4806:.1f}%")


if __name__ == "__main__":
    main()
