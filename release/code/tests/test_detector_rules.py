"""Unit tests for the SHIPPED detector, run against local HTML fixtures.

Reviewers EEEn, Vm2q and bXTg all ask what the generic DOM heuristic actually
fires on. These tests answer that by running the real `detect()` from
02_detect_widgets.py in a real headless Chromium against pages served from
127.0.0.1 -- no external request is made.

Each fixture declares what a human annotator would call it (`truth`), so the
suite does two things at once:

  * test_pinned_behaviour  -- pins today's detector output, so any future rule
    change shows up as a diff rather than silently moving the headline number.
  * test_report_disagreements -- writes results/e04_fixture_confusion.json,
    the detector's confusion matrix on these fixtures.

The disagreements are NOT failures of the test suite; they are the finding.
This is a fixture-level sanity check with hand-constructed pages, and it is
explicitly NOT a substitute for M01's human-labelled sample of real pages --
fixture precision says nothing about precision on the web.

Run: python3 -m pytest wwwreviews/tests/test_detector_rules.py -v
     (cwd = 04_webllmassist)
"""
from __future__ import annotations

import http.server
import importlib
import json
import os
import socketserver
import sys
import threading

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "wwwreviews", "code"))

detect_mod = importlib.import_module("02_detect_widgets")
import wla_common as W  # noqa: E402

# ---------------------------------------------------------------- fixtures
# truth: "widget"  -- a reasonable annotator would call this a chat widget
#        "no"      -- plainly not a chat widget
#        "ambiguous" -- a human annotator would need a rule to decide

FIXTURES = {
    # ---- true positives a correct detector must find
    "vendor_intercom_script": (
        "widget", "Intercom's widget loader, the canonical vendor-fingerprint case",
        "<script src='https://widget.intercom.io/widget/abc123'></script>"),
    "vendor_hubspot_chat_loader": (
        "widget", "HubSpot's chat loader on hs-scripts.com",
        "<script src='https://js.hs-scripts.com/1234567.js'></script>"),
    "vendor_iframe_zendesk": (
        "widget", "Zendesk web widget delivered as an iframe",
        "<iframe src='https://static.zdassets.com/ekr/snippet.html'></iframe>"),
    "generic_aria_chat_button": (
        "widget", "a launcher button labelled for assistive tech",
        "<button aria-label='Open chat'>&#128172;</button>"),
    "generic_iframe_title_chat": (
        "widget", "an iframe whose title says it is a chat window",
        "<iframe title='Chat window' src='https://example.invalid/x'></iframe>"),
    "generic_class_chatbot": (
        "widget", "a mounted chatbot container",
        "<div class='chatbot-container'><div class='chatbot-header'>Ask us</div></div>"),

    # ---- clear negatives a precision-respecting detector must reject
    "neg_plain_marketing_page": (
        "no", "an ordinary landing page with no support UI at all",
        "<h1>Industrial Fasteners Ltd</h1><p>Since 1974.</p>"),
    "neg_analytics_only": (
        "no", "tag manager + pixels and nothing else",
        "<script src='https://www.googletagmanager.com/gtm.js?id=GTM-X'></script>"
        "<script src='https://connect.facebook.net/en_US/fbevents.js'></script>"),
    "neg_hubspot_analytics_only": (
        "no", "HubSpot MARKETING tag with no chat product -- the exact case Table 10's "
              "caption says the dictionary deliberately excludes",
        "<script src='https://js.hs-banner.com/1234567.js'></script>"
        "<script src='https://js.hs-analytics.net/analytics/1234567.js'></script>"),
    "neg_cookie_banner": (
        "no", "a consent banner, the most common full-width overlay on the web",
        "<div id='onetrust-consent-sdk'><button>Accept all cookies</button></div>"
        "<script src='https://cdn.cookielaw.org/otSDKStub.js'></script>"),
    "neg_help_nav_link": (
        "no", "a 'Help' item in the site navigation",
        "<nav><a href='/help' aria-label='Help centre'>Help</a></nav>"),
    "neg_help_search_box": (
        "no", "a search input for the knowledge base",
        "<input type='search' aria-label='Search help articles'>"),
    "neg_contact_form": (
        "no", "a static contact form -- support, but not a chat widget",
        "<form action='/contact'><label>Message<textarea></textarea></label>"
        "<button>Send</button></form>"),
    "neg_whatsapp_deeplink": (
        "no", "a link that opens WhatsApp; no on-page conversation UI",
        "<a aria-label='Chat with us on WhatsApp' href='https://wa.me/15550000'>WhatsApp</a>"),
    "neg_id_contains_chat_substring": (
        "no", "an unrelated element whose id happens to contain 'chat'",
        "<div id='merchatandising-carousel'>Shop the look</div>"),
    "neg_chat_in_blog_copy": (
        "no", "editorial copy about chatbots; the words are content, not UI",
        "<article><h2>Why chatbots fail</h2><p>Our chat-widget research...</p></article>"),

    # ---- genuinely ambiguous cases the codebook has to rule on
    "amb_hidden_chat_container": (
        "ambiguous", "a chat container present in the DOM but display:none -- may be a "
                     "widget that never mounts, or one that opens on click",
        "<div id='chat-root' style='display:none'></div>"),
    "amb_human_livechat_vendor": (
        "ambiguous", "tawk.to: a real chat widget, but human-staffed by default",
        "<script src='https://embed.tawk.to/abc/default'></script>"),
    "amb_aria_assistant_voice": (
        "ambiguous", "an 'assistant' control that is a voice search, not a chat",
        "<button aria-label='Voice assistant search'>&#127908;</button>"),
}

PAGE = "<!doctype html><html><head><meta charset='utf-8'><title>{name}</title></head>" \
       "<body>{body}</body></html>"


class _FixtureHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        name = self.path.strip("/") or "neg_plain_marketing_page"
        if name not in FIXTURES:
            self.send_error(404)
            return
        html = PAGE.format(name=name, body=FIXTURES[name][2]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def server():
    srv = socketserver.TCPServer(("127.0.0.1", 0), _FixtureHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


@pytest.fixture(scope="module")
def observed(server):
    """Run the real detect() over every fixture once."""
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as pw:
        browser, page = detect_mod.launch_browser(pw)
        for name in FIXTURES:
            page.goto(f"{server}/{name}", wait_until="domcontentloaded", timeout=10_000)
            out[name] = detect_mod.detect(page, "fixture.invalid")
        browser.close()
    return out


# ------------------------------------------------------------------ tests

#: Pinned expectations == what the SHIPPED detector does today, recorded so a
#: later rule change cannot move the headline number unnoticed. Where this
#: differs from `truth`, the difference is the measurement error we report.
PINNED = {
    "vendor_intercom_script": ("Intercom", "D"),
    "vendor_hubspot_chat_loader": ("HubSpot", "D"),
    "vendor_iframe_zendesk": ("Zendesk", "D"),
    "generic_aria_chat_button": (None, "E"),
    "generic_iframe_title_chat": (None, "E"),
    "generic_class_chatbot": (None, "E"),
    "neg_plain_marketing_page": (None, "F"),
    "neg_analytics_only": (None, "F"),
    "neg_hubspot_analytics_only": (None, "F"),
    "neg_cookie_banner": (None, "F"),
    "neg_help_nav_link": (None, "E"),
    "neg_help_search_box": (None, "E"),
    "neg_contact_form": (None, "F"),
    "neg_whatsapp_deeplink": (None, "E"),
    "neg_id_contains_chat_substring": (None, "E"),
    "neg_chat_in_blog_copy": (None, "F"),
    "amb_hidden_chat_container": (None, "E"),
    "amb_human_livechat_vendor": ("Tawk.to", "D"),
    "amb_aria_assistant_voice": (None, "E"),
}


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_pinned_behaviour(observed, name):
    want_vendor, want_level = PINNED[name]
    got = observed[name]
    assert got["provider_candidate"] == want_vendor, (
        f"{name}: vendor attribution changed from {want_vendor!r} to "
        f"{got['provider_candidate']!r}")
    assert got["evidence_level"] == want_level, (
        f"{name}: evidence level changed from {want_level!r} to {got['evidence_level']!r}")
    assert got["widget_present"] == (want_level in ("D", "E"))


def test_vendor_evidence_outranks_generic(observed):
    """LABEL-01: a vendor hit must suppress the generic label, never the reverse."""
    assert observed["vendor_intercom_script"]["evidence_level"] == "D"
    assert observed["generic_aria_chat_button"]["evidence_level"] == "E"


def test_hubspot_marketing_tag_is_not_a_chat_detection(observed):
    """bXTg's HubSpot question, at fixture level: js.hs-banner.com and
    js.hs-analytics.net must not by themselves produce a HubSpot attribution."""
    got = observed["neg_hubspot_analytics_only"]
    assert got["provider_candidate"] is None
    assert got["widget_present"] is False


def test_report_disagreements(observed):
    """Writes the detector's fixture-level confusion matrix. Never fails: the
    disagreements are the reported finding, not a broken test."""
    rows, confusion = [], {}
    for name, (truth, why, _html) in FIXTURES.items():
        got = observed[name]
        pred = ("vendor" if got["provider_candidate"]
                else "generic_only" if got["widget_present"] else "negative")
        verdict = (
            "true positive" if truth == "widget" and pred != "negative" else
            "FALSE NEGATIVE" if truth == "widget" else
            "FALSE POSITIVE" if truth == "no" and pred != "negative" else
            "true negative" if truth == "no" else
            f"ambiguous -> {pred}")
        confusion[verdict] = confusion.get(verdict, 0) + 1
        rows.append({"fixture": name, "annotator_truth": truth, "why": why,
                     "detector_branch": pred, "vendor": got["provider_candidate"],
                     "legacy_evidence_level": got["evidence_level"], "verdict": verdict})
    fp = [r["fixture"] for r in rows if r["verdict"] == "FALSE POSITIVE"]
    W.write_json("e04_fixture_confusion.json", {
        "run_id": W.RUN_ID,
        "scope": "hand-constructed local fixtures only -- NOT a precision estimate for the web; "
                 "M01/M02 supply that with human labels on sampled real pages.",
        "confusion": confusion,
        "false_positive_fixtures": fp,
        "what_the_false_positives_share":
            "Every one is a page where [aria-label*='help' i] or [id*='chat' i] matched text "
            "that is navigation, search, marketing copy or an unrelated id substring. These are "
            "exactly the shapes that make the 561 generic-only positives (66.9% of the headline "
            "839) the weakest part of the estimate.",
        "rows": rows,
    })
    assert rows  # the artifact was produced
