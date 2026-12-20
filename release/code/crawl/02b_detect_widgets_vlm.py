"""Extended crawl (domains 3,001-10,500): same passive DOM/script
fingerprinting as 02_detect_widgets.py, PLUS an independent visual
confirmation pass -- a viewport screenshot is shown to a local VLM
(Qwen2.5-VL-7B-Instruct, <=20B, served via the shared vLLM OpenAI-
compatible endpoint) which is asked a single yes/no question: is a chat
widget visible. This is still fully passive: the VLM only looks at a
screenshot already taken for detection purposes, nothing is sent to the
page, and no message is ever posted into any widget.

Screenshots are processed in-memory and NOT written to disk (consistent
with this project's stated privacy/release rule) -- only the VLM's
verdict is recorded.
"""
import base64
import json
import re
import signal
import socket
import time
import urllib.robotparser as robotparser
from urllib.parse import urlparse

from openai import OpenAI
from playwright.sync_api import sync_playwright

socket.setdefaulttimeout(10)

MANIFEST = "data/domain_manifest_extended.jsonl"
OUT = "output/widgets_extended.jsonl"
USER_AGENT = (
    "Mozilla/5.0 (compatible; ANON-SafetyResearchBot/0.1; "
    "passive widget-detection only, no interaction; "
    "contact: anon-contact@example.org)"
)
PER_DOMAIN_DELAY_S = 2.5
PAGE_TIMEOUT_MS = 15000
WATCHDOG_SECONDS = 30  # slightly higher than the text-only crawler: VLM call adds latency
RECYCLE_EVERY = 150

VLM_BASE_URL = "http://localhost:8912/v1"  # separate port from the text-model server (8911)
VLM_MODEL = "agent-vlm"
_vlm_client = OpenAI(base_url=VLM_BASE_URL, api_key="EMPTY")


class DomainTimeout(Exception):
    pass


def _alarm_handler(signum, frame):
    raise DomainTimeout("hard per-domain watchdog fired")


signal.signal(signal.SIGALRM, _alarm_handler)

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

VLM_PROMPT = (
    "Look at this screenshot of a webpage. Is there a visible chat widget, "
    "chat bubble icon, 'Chat with us' button, or customer-support chat "
    "window anywhere on it? Answer with exactly one word: YES or NO."
)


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
    return True, "https"


def vlm_confirm(screenshot_bytes):
    b64 = base64.b64encode(screenshot_bytes).decode("ascii")
    try:
        resp = _vlm_client.chat.completions.create(
            model=VLM_MODEL,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": VLM_PROMPT},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                ],
            }],
            max_tokens=5,
            temperature=0.0,
        )
        text = resp.choices[0].message.content.strip().upper()
        if text.startswith("YES"):
            return True
        if text.startswith("NO"):
            return False
        return None  # unparseable
    except Exception as e:
        return f"error:{type(e).__name__}"


def detect_dom(page):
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
    evidence_level = "D" if provider_candidate else ("E" if generic_hit else "F")
    return {
        "widget_present": widget_present,
        "provider_candidate": provider_candidate,
        "evidence_level": evidence_level,
        "script_hosts": sorted(script_hosts)[:25],
        "iframe_hosts": sorted(iframe_hosts)[:25],
    }


def launch_browser(pw):
    browser = pw.chromium.launch(headless=True)
    context = browser.new_context(user_agent=USER_AGENT, ignore_https_errors=True,
                                   viewport={"width": 1280, "height": 800})
    page = context.new_page()
    page.set_default_timeout(PAGE_TIMEOUT_MS)
    return browser, page


def main():
    with open(MANIFEST, encoding="utf-8") as f:
        domains = [json.loads(line) for line in f]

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
                    continue
        print(f"Resuming: {len(done)} domains already recorded in {OUT}.")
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
                page.goto(f"{scheme}://{domain}/", wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
                try:
                    page.wait_for_load_state("networkidle", timeout=5000)
                except Exception:
                    pass
                row["fetch_status"] = "ok"
                row["page_title"] = (page.title() or "")[:200]
                row.update(detect_dom(page))

                screenshot = page.screenshot()  # viewport only, in-memory, never saved to disk
                vlm_result = vlm_confirm(screenshot)
                row["vlm_widget_visible"] = vlm_result
                del screenshot

                print(f"[ok] {domain}  dom_widget={row['widget_present']}  vlm_widget={vlm_result}")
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
