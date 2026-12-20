"""RQ3 follow-through: the single highest-value remaining check peer review
identified. 06_audit_robots_urllib_replay.py proved 87.7% of the 3,412
robots-skipped domains were wrongly excluded (a WAF/CDN 401/403 on the
robots.txt request itself, not a genuine Disallow rule). This script
re-crawls a sample of exactly those wrongly-excluded domains for real
chat-widget presence, to measure how much the headline 17.5% prevalence
figure (Table~\ref{tab:prevalence}) is actually suppressed by the bug,
rather than just how often the bug occurs.

For each sampled originally-skipped domain:
  1. Re-classify via the corrected robots check (06's classify_domain).
  2. If genuinely disallowed (a reproducible Disallow rule) or
     unreachable, skip it -- this one case legitimately stays excluded.
  3. Otherwise (waf_401_403 or other_now_allowed -- the two cases the
     bug wrongly treated as a hard exclusion), fetch the landing page
     with Playwright and run the EXACT SAME detect() function
     02_detect_widgets.py uses, so results are directly comparable to
     Table~\ref{tab:prevalence}'s existing 839/4,806 figure.

Usage: python3 07_recrawl_skipped_corrected.py [sample_n] [out_path]
"""
import json
import random
import signal
import socket
import sys
import time
from importlib import import_module

sys.path.insert(0, ".")
detect_mod = import_module("02_detect_widgets")
audit_mod = import_module("06_audit_robots_urllib_replay")

from playwright.sync_api import sync_playwright  # noqa: E402

socket.setdefaulttimeout(10)
WATCHDOG_SECONDS = 25


class DomainTimeout(Exception):
    pass


def _alarm_handler(signum, frame):
    raise DomainTimeout("hard per-domain watchdog fired")


signal.signal(signal.SIGALRM, _alarm_handler)


def load_skipped():
    rows = []
    for fn in ("output/widgets.jsonl", "output/widgets_extended.jsonl"):
        rows += [json.loads(l) for l in open(fn)]
    by_domain = {}
    for r in rows:
        d = r["domain_id"]
        if d not in by_domain:
            by_domain[d] = r
    return [r for r in by_domain.values() if r.get("fetch_status") == "skipped_robots_disallow"]


def main():
    sample_n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    out_path = sys.argv[2] if len(sys.argv) > 2 else "output/recrawl_skipped_corrected.jsonl"

    skipped = load_skipped()
    random.seed(42)
    sample = random.sample(skipped, min(sample_n, len(skipped)))
    print(f"Re-crawling {len(sample)} of {len(skipped)} originally-skipped domains "
          f"with the corrected robots check")

    done = {}
    try:
        for line in open(out_path):
            r = json.loads(line)
            done[r["domain_id"]] = r
    except FileNotFoundError:
        pass
    print(f"Resuming: {len(done)} already done")

    out_f = open(out_path, "a", encoding="utf-8")
    n_done = 0

    with sync_playwright() as pw:
        browser, page = detect_mod.launch_browser(pw)
        n_since_recycle = 0

        for rec in sample:
            domain_id = rec["domain_id"]
            domain = rec["canonical_domain"]
            if domain_id in done:
                continue

            if n_since_recycle >= detect_mod.RECYCLE_EVERY:
                try:
                    browser.close()
                except Exception:
                    pass
                browser, page = detect_mod.launch_browser(pw)
                n_since_recycle = 0

            robots_result = audit_mod.classify_domain(domain)
            category = robots_result["category"]
            row = {"domain_id": domain_id, "canonical_domain": domain,
                   "robots_recheck_category": category}

            if category in ("genuine_disallow", "unreachable", "other_4xx_5xx"):
                row["fetch_status"] = "still_skipped_" + category
                out_f.write(json.dumps(row) + "\n")
                out_f.flush()
                n_done += 1
                n_since_recycle += 1
                print(f"[still-skip:{category}] {domain}")
                time.sleep(detect_mod.PER_DOMAIN_DELAY_S)
                continue

            scheme = robots_result.get("scheme") or "https"
            signal.alarm(WATCHDOG_SECONDS)
            try:
                page.goto(f"{scheme}://{domain}/", wait_until="domcontentloaded",
                          timeout=detect_mod.PAGE_TIMEOUT_MS)
                try:
                    page.wait_for_load_state("networkidle", timeout=5000)
                except Exception:
                    pass
                row["fetch_status"] = "ok"
                row["page_title"] = (page.title() or "")[:200]
                row.update(detect_mod.detect(page, domain))
                print(f"[ok:{category}] {domain}  widget={row['widget_present']}  "
                      f"provider={row['provider_candidate']}")
            except DomainTimeout:
                row["fetch_status"] = "error: hard_watchdog_timeout"
                print(f"[watchdog-timeout] {domain} -- recycling browser")
                try:
                    browser.close()
                except Exception:
                    pass
                browser, page = detect_mod.launch_browser(pw)
                n_since_recycle = 0
            except Exception as e:
                row["fetch_status"] = f"error: {type(e).__name__}"
                print(f"[error] {domain}: {e}")
            finally:
                signal.alarm(0)

            out_f.write(json.dumps(row) + "\n")
            out_f.flush()
            n_done += 1
            n_since_recycle += 1
            time.sleep(detect_mod.PER_DOMAIN_DELAY_S)

        browser.close()

    print(f"Done: {n_done} new rows -> {out_path}")


if __name__ == "__main__":
    main()
