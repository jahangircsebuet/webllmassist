"""M05b -- run the 300-domain recovery crawl.

The 195 domains a termination defect never attempted, plus the 105 lost to a
browser-crash burst. Authorised by the research team 2026-12-19.

Design decisions, each with a reason:

  * DETECTION is byte-identical to the original crawl -- we import `detect()`
    from 02_detect_widgets.py rather than reimplementing it, so these results
    are comparable to the 4,806.
  * ROBOTS HANDLING IS NOT. The October client matched the agent token
    `mozilla` (M06), so a group naming our bot was silently ignored; it failed
    OPEN on unreachable robots while failing closed on 5xx; and it fetched
    through a 429. Re-running a client we know to be non-compliant would be the
    wrong call, so this pass uses the fixed one:
        - can_fetch() is given the PRODUCT TOKEN, so a group naming us applies
        - the robots.txt HTTP status is recorded alongside the decision
        - 5xx and unreachable both fail CLOSED (RFC 9309 Sec. 2.3.1.4)
        - 429 is honoured: we do not fetch
        - 401/403 keep the conservative skip, recorded as "access denied",
          never as publisher intent
  * OUTPUT GOES TO wwwreviews/recovery/, never to output/. This is a separate,
    later cohort and must never be merged into the October snapshot.
  * A domain we cannot fetch stays not_observed. Never a negative.

Resumable, single-instance locked, unique-domain termination (M05's ledger).

Usage: python3 wwwreviews/code/m05b_run_recovery.py [--limit N] [--dry-run]
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import os
import signal
import socket
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser as robotparser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import wla_common as W  # noqa: E402
from m05_corrected_crawler import RunLedger, SingleInstanceLock  # noqa: E402

import importlib  # noqa: E402
detect_mod = importlib.import_module("02_detect_widgets")

UA = detect_mod.USER_AGENT
PRODUCT_TOKEN = "ANON-SafetyResearchBot"     # what can_fetch() must be given
PER_DOMAIN_DELAY_S = 2.5
PAGE_TIMEOUT_MS = 15_000
WATCHDOG_S = 25
ROBOTS_TIMEOUT_S = 8
SNAPSHOT = datetime.date.today().isoformat()

RECOVERY_DIR = os.path.join(W.RECOVERY)
OUT = os.path.join(RECOVERY_DIR, "m05_recovery.jsonl")
QUEUE = os.path.join(W.RESULTS, "m05_recovery_queue.csv")

socket.setdefaulttimeout(10)


class DomainTimeout(Exception):
    pass


signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(DomainTimeout()))


# ====================================================================
# fixed robots client
# ====================================================================

def robots_decision(domain):
    """Returns (may_fetch, scheme, record). Records the HTTP status, which the
    October client never did -- the single logging change that would have made
    this paper's whole R1 analysis unnecessary."""
    for scheme in ("https", "http"):
        url = f"{scheme}://{domain}/robots.txt"
        status, body, err = None, "", None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=ROBOTS_TIMEOUT_S) as resp:
                status = resp.status
                body = resp.read(512_000).decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            status = e.code
        except Exception as e:                                   # noqa: BLE001
            err = type(e).__name__
            continue                                              # try next scheme

        rec = {"robots_scheme": scheme, "robots_status": status, "robots_error": err}

        if status == 200:
            rp = robotparser.RobotFileParser()
            rp.parse(body.splitlines())
            # THE FIX: match on the product token, not the browser-shaped UA
            allowed = rp.can_fetch(PRODUCT_TOKEN, f"{scheme}://{domain}/")
            also_wildcard = rp.can_fetch("*", f"{scheme}://{domain}/")
            rec.update({"robots_outcome": "parsed",
                        "named_group_applied": allowed != also_wildcard})
            if not allowed:
                rec["decision"] = "skipped_robots_explicit_disallow"
                return False, scheme, rec
            rec["decision"] = "fetch"
            return True, scheme, rec
        if status in (401, 403):
            rec.update({"robots_outcome": "access_denied",
                        "decision": "skipped_robots_access_denied",
                        "note": "a 403 is the server refusing us. RFC 9309 Sec. 2.3.1.3 would "
                                "permit fetching anyway; we choose not to. NOT publisher "
                                "intent."})
            return False, scheme, rec
        if status == 429:
            rec.update({"robots_outcome": "rate_limited",
                        "decision": "skipped_rate_limited",
                        "note": "the October client fetched through a 429; this one does not."})
            return False, scheme, rec
        if status and status >= 500:
            rec.update({"robots_outcome": "server_error",
                        "decision": "skipped_robots_5xx",
                        "note": "RFC 9309 Sec. 2.3.1.4 requires complete disallow."})
            return False, scheme, rec
        if status and 400 <= status < 500:
            rec.update({"robots_outcome": "unavailable_4xx", "decision": "fetch",
                        "note": "RFC 9309 Sec. 2.3.1.3: no robots file published."})
            return True, scheme, rec
        rec.update({"robots_outcome": f"other_{status}", "decision": "fetch"})
        return True, scheme, rec

    return False, None, {"robots_scheme": None, "robots_status": None,
                         "robots_outcome": "unreachable",
                         "decision": "skipped_robots_unreachable",
                         "note": "RFC 9309 treats unreachable as complete disallow. The "
                                 "October client failed OPEN here; this one fails closed."}


# ====================================================================

def load_queue(limit=None):
    with open(QUEUE, newline="", encoding="utf-8") as f:
        q = list(csv.DictReader(f))
    q.sort(key=lambda r: (r["cohort"], int(r["tranco_rank"])))
    return q[:limit] if limit else q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--dry-run", action="store_true",
                    help="robots decisions only; never fetch a landing page")
    args = ap.parse_args()

    os.makedirs(RECOVERY_DIR, exist_ok=True)
    queue = load_queue(args.limit)
    out_path = OUT.replace(".jsonl", "_dryrun.jsonl") if args.dry_run else OUT
    ledger = RunLedger(out_path, target=len(queue), max_retries=1)
    pending = [r for r in queue if ledger.should_attempt(r["domain_id"])]

    print(f"M05b recovery crawl  snapshot={SNAPSHOT}  "
          f"{'DRY RUN (robots only)' if args.dry_run else 'LIVE'}")
    print(f"  queue {len(queue)}, already done {ledger.n_unique_done()}, pending {len(pending)}")
    if (warn := ledger.duplicate_warning()):
        print(f"  WARNING {warn}")
    if not pending:
        print("  nothing to do")
        return 0

    from playwright.sync_api import sync_playwright

    stats = {"ok": 0, "widget": 0, "skipped": 0, "error": 0}
    t0 = time.time()
    with SingleInstanceLock(out_path):
        with sync_playwright() as pw:
            browser = page = None
            if not args.dry_run:
                browser, page = detect_mod.launch_browser(pw)
            since_recycle = 0

            for k, rec in enumerate(pending, 1):
                domain = rec["canonical_domain"]
                row = {"domain_id": rec["domain_id"], "canonical_domain": domain,
                       "tranco_rank": int(rec["tranco_rank"]),
                       "popularity_decile": int(rec["popularity_decile"]),
                       "recovery_cohort": rec["cohort"], "snapshot": SNAPSHOT,
                       "original_status": rec["current_status"]}

                may_fetch, scheme, rrec = robots_decision(domain)
                row.update(rrec)

                if not may_fetch or args.dry_run:
                    row["fetch_status"] = rrec["decision"] if not may_fetch else "dry_run"
                    row["observed"] = False
                    stats["skipped"] += not may_fetch
                    ledger.record(row)
                    print(f"  [{k:3d}/{len(pending)}] {domain[:38]:38s} "
                          f"{row['fetch_status']}")
                    time.sleep(PER_DOMAIN_DELAY_S)
                    continue

                if since_recycle >= detect_mod.RECYCLE_EVERY:
                    try:
                        browser.close()
                    except Exception:                             # noqa: BLE001
                        pass
                    browser, page = detect_mod.launch_browser(pw)
                    since_recycle = 0

                signal.alarm(WATCHDOG_S)
                try:
                    page.goto(f"{scheme}://{domain}/", wait_until="domcontentloaded",
                              timeout=PAGE_TIMEOUT_MS)
                    try:
                        page.wait_for_load_state("networkidle", timeout=5000)
                    except Exception:                             # noqa: BLE001
                        pass
                    row["fetch_status"] = "ok"
                    row["observed"] = True
                    row["page_title"] = (page.title() or "")[:200]
                    row.update(detect_mod.detect(page, domain))
                    stats["ok"] += 1
                    stats["widget"] += bool(row.get("widget_present"))
                    print(f"  [{k:3d}/{len(pending)}] {domain[:38]:38s} ok  "
                          f"widget={row['widget_present']} {row.get('provider_candidate') or ''}")
                except DomainTimeout:
                    row.update({"fetch_status": "error: hard_watchdog_timeout",
                                "observed": False})
                    stats["error"] += 1
                    print(f"  [{k:3d}/{len(pending)}] {domain[:38]:38s} watchdog")
                    try:
                        browser.close()
                    except Exception:                             # noqa: BLE001
                        pass
                    browser, page = detect_mod.launch_browser(pw)
                    since_recycle = -1
                except Exception as e:                            # noqa: BLE001
                    row.update({"fetch_status": f"error: {type(e).__name__}",
                                "observed": False})
                    stats["error"] += 1
                    print(f"  [{k:3d}/{len(pending)}] {domain[:38]:38s} "
                          f"error: {type(e).__name__}")
                finally:
                    signal.alarm(0)

                ledger.record(row)
                since_recycle += 1
                time.sleep(PER_DOMAIN_DELAY_S)

            if browser:
                browser.close()

    n = ledger.finalise_exhausted(
        [{"domain_id": r["domain_id"], "canonical_domain": r["canonical_domain"],
          "snapshot": SNAPSHOT, "recovery_cohort": r["cohort"]} for r in queue])
    print(f"\n  done in {(time.time() - t0) / 60:.1f} min   "
          f"ok={stats['ok']} widget={stats['widget']} skipped={stats['skipped']} "
          f"error={stats['error']}  exhausted-marked={n}")
    print(f"  unique outcomes {ledger.n_unique_done()}/{len(queue)}  -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
