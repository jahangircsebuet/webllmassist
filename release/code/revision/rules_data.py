"""Rule data shared by E04 (registry export) and E09 (registry denominators).

Copied verbatim from the scripts that actually produced the submitted results:
  VENDOR_HOST_FINGERPRINTS, GENERIC_SELECTORS -- 02_detect_widgets.py
  EXTENDED_VENDOR_FINGERPRINTS                -- 03_rescan_extended_vendors.py
  CONTENT_EXCLUDE, INFRA_BLOCKLIST            -- 01_sample_domains.py / 01b
Kept in one module so no task can drift from another's copy.
"""
import re

VENDOR_HOST_FINGERPRINTS = {
    "intercomcdn.com": "Intercom", "widget.intercom.io": "Intercom",
    "js.driftt.com": "Drift", "widget.drift.com": "Drift",
    "zdassets.com": "Zendesk", "zendesk.com": "Zendesk",
    "salesforceliveagent.com": "Salesforce (Agentforce/LiveAgent)",
    "service.force.com": "Salesforce (Agentforce/LiveAgent)",
    "hs-scripts.com": "HubSpot", "usemessages.com": "HubSpot", "hubspot.com": "HubSpot",
    "freshchat.com": "Freshworks/Freshchat", "freshworks.com": "Freshworks/Freshchat",
    "tidio.co": "Tidio",
    "crisp.chat": "Crisp",
    "livechatinc.com": "LiveChat",
    "tawk.to": "Tawk.to",
    "olark.com": "Olark",
    "ada.support": "Ada",
    "kustomerapp.com": "Kustomer", "kustomer.com": "Kustomer",
    "gorgias.chat": "Gorgias", "gorgias.com": "Gorgias",
    "lpsnmedia.net": "LivePerson", "liveperson.net": "LivePerson",
    "mypurecloud.com": "Genesys",
    "sierra.ai": "Sierra",
    "decagon.ai": "Decagon",
    "forethought.ai": "Forethought",
    "chatbot.com": "Chatbot.com",
}

GENERIC_SELECTORS = [
    "[aria-label*='chat' i]", "[aria-label*='assistant' i]", "[aria-label*='help' i]",
    "[id*='chat' i]", "[class*='chat-widget' i]", "[class*='chatbot' i]",
    "iframe[title*='chat' i]", "iframe[title*='assistant' i]",
]

EXTENDED_VENDOR_FINGERPRINTS = {
    "cdn.chatbase.co": "Chatbase", "www.chatbase.co": "Chatbase",
    "cdn.botpress.cloud": "Botpress", "files.bpcontent.cloud": "Botpress",
    "bpcontent.cloud": "Botpress",
    "cdn.voiceflow.com": "Voiceflow", "general-runtime.voiceflow.com": "Voiceflow",
    "runtime-api.voiceflow.com": "Voiceflow",
    "udify.app": "Dify.ai", "sitegpt.ai": "SiteGPT",
    "cdn.customgpt.ai": "CustomGPT.ai", "app.customgpt.ai": "CustomGPT.ai",
    "cdn.reamaze.com": "Re:amaze",
    "static.zohocdn.com": "Zoho SalesIQ", "salesiq.zoho.com": "Zoho SalesIQ",
    "salesiq.zohopublic.com": "Zoho SalesIQ", "salesiq.zohopublic.ca": "Zoho SalesIQ",
    "salesiq.zohopublic.in": "Zoho SalesIQ", "salesiq.zohopublic.eu": "Zoho SalesIQ",
    "salesiq.zohopublic.com.au": "Zoho SalesIQ", "salesiq.zoho.in": "Zoho SalesIQ",
    "forms.zoho.in": "Zoho SalesIQ", "desk.zoho.com": "Zoho SalesIQ",
    "cdn.brevo.com": "Brevo", "plugin.brevo.com": "Brevo",
    "app.chatwoot.com": "Chatwoot", "call.chatra.io": "Chatra",
    "maxnet.widget.helpcrunch.com": "HelpCrunch",
}

CONTENT_EXCLUDE_SRC = (
    r"(porn|sex|xxx|adult|escort|camgirl|onlyfans|bet|casino|poker|gambl|"
    r"wager|torrent|warez|piracy|crack(ed)?\.|stream2|xvideos|xnxx|tube|"
    r"redtube|hentai|nsfw|cam4|chaturbate|livejasmin|fetish)"
)
INFRA_BLOCKLIST_SRC = (
    r"(cdn|api\.|aws|amazonaws|azure|akamai|akadns|akam\.net|cloudflare|"
    r"doubleclick|googleapis|gstatic|googleusercontent|googlevideo|"
    r"googlesyndication|googletagmanager|msedge|windowsupdate|microsoftonline|"
    r"trafficmanager|fastly|workers\.dev|1e100|edgekey|edgesuite|edgecast|"
    r"root-servers|in-addr|nic\.|verisign|markmonitor|domaincontrol|"
    r"gtld-servers|ripn|gandi|digicert|ntp\.org|dns\b|apple-dns|aaplimg|"
    r"icloud|fbcdn|ytimg|gvt1|gvt2|ggpht|cloudfront|sharepoint|office\.(com|net)|"
    r"live\.com|bing\.com|skype\.com)"
)
CONTENT_EXCLUDE = re.compile(CONTENT_EXCLUDE_SRC, re.IGNORECASE)
INFRA_BLOCKLIST = re.compile(INFRA_BLOCKLIST_SRC, re.IGNORECASE)

