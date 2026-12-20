"""Diagnostic added in response to peer review: Python's stdlib
urllib.robotparser.RobotFileParser.read() maps a 401/403 response when
fetching robots.txt to disallow_all=True internally -- identical to a
genuine "Disallow: /" rule. A WAF/CDN that blocks our crawler's User-Agent
with a 401/403 (for reasons unrelated to robots.txt policy) is therefore
indistinguishable, in our collected data, from a site that genuinely
opts out via robots.txt. This script re-fetches robots.txt directly for a
random sample of the 3,412 domains we logged as skipped_robots_disallow,
records the real HTTP status code, and classifies each into:
  - genuine_disallow: 200 OK, and the body actually contains a
    Disallow rule that would block our landing-page fetch (re-parsed
    the same way robotparser would).
  - waf_401_403: request to /robots.txt itself returned 401/403 (the
    conflated case -- robotparser's read() turns this into
    disallow_all=True regardless of file content).
  - other: everything else (connection error, non-401/403 4xx/5xx,
    200 OK with no actually-blocking rule, i.e. our original
    classification would have been wrong for a different reason).
No landing pages are fetched here -- only the public robots.txt file
itself, which every well-behaved crawler is expected to request.
"""
import json
import random
import sys
import time
import urllib.robotparser as robotparser

import requests

# Must match 02_detect_widgets.py's USER_AGENT exactly -- an earlier
# version of this script used a different, generic string, which meant
# any UA-specific WAF/robots rule would make this audit's results an
# apples-to-oranges comparison against the original crawl rather than a
# true re-check of the same request.
USER_AGENT = (
    "Mozilla/5.0 (compatible; ANON-SafetyResearchBot/0.1; "
    "passive widget-detection only, no interaction; "
    "contact: anon-contact@example.org)"
)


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


def check_domain(domain):
    for scheme in ("https", "http"):
        url = f"{scheme}://{domain}/robots.txt"
        try:
            resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=6)
        except requests.RequestException as e:
            continue
        if resp.status_code in (401, 403):
            return {"status": resp.status_code, "scheme": scheme, "category": "waf_401_403"}
        if resp.status_code == 200:
            rp = robotparser.RobotFileParser()
            rp.parse(resp.text.splitlines())
            blocked = not rp.can_fetch(USER_AGENT, f"{scheme}://{domain}/")
            return {"status": 200, "scheme": scheme,
                    "category": "genuine_disallow" if blocked else "other_now_allowed"}
        return {"status": resp.status_code, "scheme": scheme, "category": "other"}
    return {"status": None, "scheme": None, "category": "other_unreachable"}


def main():
    sample_n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    out_path = sys.argv[2] if len(sys.argv) > 2 else "output/robots_audit_sample.jsonl"
    skipped = load_skipped()
    random.seed(42)
    sample = random.sample(skipped, min(sample_n, len(skipped)))
    print(f"Auditing {len(sample)} of {len(skipped)} skipped_robots_disallow domains")

    done = {}
    try:
        for line in open(out_path):
            r = json.loads(line)
            done[r["domain_id"]] = r
    except FileNotFoundError:
        pass

    out_f = open(out_path, "a", encoding="utf-8")
    n = 0
    for r in sample:
        if r["domain_id"] in done:
            continue
        result = check_domain(r["canonical_domain"])
        row = {"domain_id": r["domain_id"], "canonical_domain": r["canonical_domain"], **result}
        out_f.write(json.dumps(row) + "\n")
        out_f.flush()
        n += 1
        if n % 25 == 0:
            print(f"{n}/{len(sample)}")
        time.sleep(0.3)
    print(f"Done: {n} new rows -> {out_path}")


if __name__ == "__main__":
    main()
