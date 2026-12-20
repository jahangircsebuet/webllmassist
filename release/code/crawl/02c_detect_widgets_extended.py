"""Phase D3+D4 (scaled-down, passive-only pilot): fetch each candidate
domain's landing page with a headless browser, respect robots.txt, and look
for chat-widget / vendor fingerprints. No message is ever sent into any
widget (confirmed scope with user) and no login/form interaction is
attempted. One page per domain, conservative rate limit between domains.
"""
import json
import signal
import socket
import time
import urllib.robotparser as robotparser
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

# robotparser's internal urlopen has no timeout by default; a hung robots.txt
# fetch on one domain can otherwise stall the entire sequential crawl.
socket.setdefaulttimeout(10)

# Hard per-domain watchdog. Playwright's own per-call timeouts (set via
# page.set_default_timeout) are not sufficient on their own: a run of this
# crawler hung for ~9 hours at domain ~1654/3000 with the Chromium/driver
# process itself deadlocked (state "S", blocked in epoll), which Playwright's
# internal timeout machinery never recovered from. SIGALRM gives a hard
# ceiling independent of what the browser/driver does internally.
WATCHDOG_SECONDS = 25


class DomainTimeout(Exception):
    pass


def _alarm_handler(signum, frame):
    raise DomainTimeout("hard per-domain watchdog fired")


signal.signal(signal.SIGALRM, _alarm_handler)

MANIFEST = "data/domain_manifest_extended.jsonl"
OUT = "output/widgets_extended.jsonl"
USER_AGENT = (
    "Mozilla/5.0 (compatible; ANON-SafetyResearchBot/0.1; "
    "passive widget-detection only, no interaction; "
    "contact: anon-contact@example.org)"
)
PER_DOMAIN_DELAY_S = 2.5
PAGE_TIMEOUT_MS = 15000

# vendor hostname/selector fingerprints -> provider name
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


def robots_allowed(domain, user_agent):
    for scheme in ("https", "http"):
        url = f"{scheme}://{domain}/robots.txt"
        rp = robotparser.RobotFileParser()
        try:
            rp.set_url(url)
            rp.read()
            return rp.can_fetch(user_agent, f"{scheme}://{domain}/"), scheme
        except Exception:
            continue
    return True, "https"  # no robots.txt reachable -> default allow landing page only


def detect(page, domain):
    script_hosts, iframe_hosts = set(), set()
    for el in page.query_selector_all("script[src]"):
        src = el.get_attribute("src") or ""
        if src.startswith("http"):
            script_hosts.add(urlparse(src).netloc)
    for el in page.query_selector_all("iframe[src]"):
        src = el.get_attribute("src") or ""
        if src.startswith("http"):
            iframe_hosts.add(urlparse(src).netloc)

    provider_candidate = None
    for host in script_hosts | iframe_hosts:
        for fp_host, vendor in VENDOR_HOST_FINGERPRINTS.items():
            if fp_host in host:
                provider_candidate = vendor
                break
        if provider_candidate:
            break

    generic_hit = False
    for sel in GENERIC_SELECTORS:
        try:
            if page.query_selector(sel) is not None:
                generic_hit = True
                break
        except Exception:
            pass

    widget_present = bool(provider_candidate) or generic_hit
    if provider_candidate:
        evidence_level = "D"  # technical fingerprint, no first-party doc verification done in this pilot
    elif generic_hit:
        evidence_level = "E"  # structural/behavioral signal only
    else:
        evidence_level = "F"  # no signal found -> treat as traditional/no-widget for this pilot
    return {
        "widget_present": widget_present,
        "provider_candidate": provider_candidate,
        "evidence_level": evidence_level,
        "script_hosts": sorted(script_hosts)[:25],
        "iframe_hosts": sorted(iframe_hosts)[:25],
    }


RECYCLE_EVERY = 150  # relaunch the browser periodically to bound degradation


def launch_browser(pw):
    browser = pw.chromium.launch(headless=True)
    context = browser.new_context(user_agent=USER_AGENT, ignore_https_errors=True)
    page = context.new_page()
    page.set_default_timeout(PAGE_TIMEOUT_MS)
    return browser, page


def main():
    with open(MANIFEST, encoding="utf-8") as f:
        domains = [json.loads(line) for line in f]

    # Resume support: skip domains already written to OUT (incremental writes
    # mean a killed/crashed run never loses prior progress).
    done = set()
    try:
        with open(OUT, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    done.add(json.loads(line)["canonical_domain"])
                except (json.JSONDecodeError, KeyError):
                    # A SIGKILL mid-write (watchdog restart) can leave a
                    # truncated final line; skip it, that domain gets re-run.
                    continue
        print(f"Resuming: {len(done)} domains already recorded in {OUT}, skipping them.")
    except FileNotFoundError:
        pass

    out_f = open(OUT, "a", encoding="utf-8")
    n_since_recycle = 0

    with sync_playwright() as pw:
        browser, page = launch_browser(pw)

        for rec in domains:
            domain = rec["canonical_domain"]
            if domain in done:
                continue

            if n_since_recycle >= RECYCLE_EVERY:
                try:
                    browser.close()
                except Exception:
                    pass
                browser, page = launch_browser(pw)
                n_since_recycle = 0
                print(f"[recycle] relaunched browser after {RECYCLE_EVERY} domains")

            allowed, scheme = robots_allowed(domain, USER_AGENT)
            row = {**rec, "robots_allowed": allowed, "fetch_status": None}
            if not allowed:
                row["fetch_status"] = "skipped_robots_disallow"
                print(f"[skip-robots] {domain}")
                out_f.write(json.dumps(row) + "\n")
                out_f.flush()
                n_since_recycle += 1
                time.sleep(PER_DOMAIN_DELAY_S)
                continue

            signal.alarm(WATCHDOG_SECONDS)
            try:
                # domcontentloaded (not "load"/"networkidle") -- sufficient for
                # script/iframe-tag detection, and avoids blocking on slow or
                # hanging subresources (ads/trackers) that "load" waits on.
                # A run of this crawler hung hard enough that even a SIGALRM
                # handler never fired while waiting on "load", so this also
                # reduces exposure to whatever underlying Chromium issue that was.
                page.goto(f"{scheme}://{domain}/", wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
                try:
                    # Bounded, already-safe: give JS-injected widgets a
                    # chance to appear before we scan for script/iframe tags.
                    page.wait_for_load_state("networkidle", timeout=5000)
                except Exception:
                    pass
                row["fetch_status"] = "ok"
                row["page_title"] = (page.title() or "")[:200]
                row.update(detect(page, domain))
                print(f"[ok] {domain}  widget={row['widget_present']}  provider={row['provider_candidate']}")
            except DomainTimeout:
                row["fetch_status"] = "error: hard_watchdog_timeout"
                print(f"[watchdog-timeout] {domain} -- recycling browser")
                try:
                    browser.close()
                except Exception:
                    pass
                browser, page = launch_browser(pw)
                n_since_recycle = 0
            except Exception as e:
                row["fetch_status"] = f"error: {type(e).__name__}"
                print(f"[error] {domain}: {e}")
            finally:
                signal.alarm(0)

            out_f.write(json.dumps(row) + "\n")
            out_f.flush()
            n_since_recycle += 1
            time.sleep(PER_DOMAIN_DELAY_S)

        browser.close()

    out_f.close()
    with open(OUT, encoding="utf-8") as f:
        n_total = sum(1 for _ in f)
    print(f"\nWrote {n_total} total records to {OUT}")


if __name__ == "__main__":
    main()
