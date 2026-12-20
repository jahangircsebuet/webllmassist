"""RQ3 experiment: corrects the prior robots.txt audit
(05_audit_robots_disallow.py), which re-checked robots.txt using the
`requests` library with the crawler's own USER_AGENT header -- but
02_detect_widgets.py's actual robots_allowed() function fetches robots.txt
via urllib.robotparser.RobotFileParser.read(), which internally calls
urllib.request.urlopen() with NO custom headers at all (the crawler's
USER_AGENT constant is only used for can_fetch()'s rule matching and for
the Playwright page fetch, never for the robots.txt HTTP request itself).
So the prior audit's "re-check" used a different User-Agent
("WebLLMAssistResearchCrawler/1.0", later the crawler's own UA string via
requests) than the request `robots_allowed()` actually issues
("Python-urllib/3.x" via urllib, with no custom header) -- peer review
caught this and found that replaying the TRUE original request reproduces
disallow_all (the 401/403 conflation) far more often than the previous
audit implied.

This replays `robots_allowed()` verbatim (same code path, same library),
but additionally captures the real HTTP status code of the robots.txt
request itself (RobotFileParser doesn't expose this, so we reimplement
read() with status capture) to classify into:
  - genuine_disallow: 200 OK, and a real Disallow rule blocks the fetch.
  - waf_401_403: the robots.txt request itself got a 401/403 (the
    conflated case robotparser turns into disallow_all).
  - other_5xx_or_4xx: a different non-200 status (also fail-closed, a
    SEPARATE conflation this audit newly discloses: robotparser treats
    5xx identically to 401/403, defaulting to disallow_all too, which the
    prior audit's "other" bucket did not distinguish).
  - other_now_allowed: the request now succeeds and does not block us.
  - unreachable: no scheme reachable at all.

Usage: python3 06_audit_robots_urllib_replay.py [sample_n] [out_path]
"""
import json
import random
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser as robotparser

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


def fetch_robots_status_and_body(url):
    """Replays urllib.robotparser's internal read() request exactly: a
    bare urllib.request.urlopen(url) with no custom headers, no injected
    User-Agent -- Python's default "Python-urllib/3.x" is what the
    original crawl actually sent for every robots.txt fetch."""
    req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return None, ""


def classify_domain(domain):
    for scheme in ("https", "http"):
        url = f"{scheme}://{domain}/robots.txt"
        status, body = fetch_robots_status_and_body(url)
        if status is None:
            continue
        if status in (401, 403):
            return {"status": status, "scheme": scheme, "category": "waf_401_403"}
        if status == 200:
            rp = robotparser.RobotFileParser()
            rp.parse(body.splitlines())
            blocked = not rp.can_fetch(USER_AGENT, f"{scheme}://{domain}/")
            return {"status": 200, "scheme": scheme,
                     "category": "genuine_disallow" if blocked else "other_now_allowed"}
        if 400 <= status < 600:
            return {"status": status, "scheme": scheme, "category": "other_4xx_5xx"}
        return {"status": status, "scheme": scheme, "category": "other_now_allowed"}
    return {"status": None, "scheme": None, "category": "unreachable"}


def main():
    sample_n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    out_path = sys.argv[2] if len(sys.argv) > 2 else "output/robots_audit_urllib_replay.jsonl"
    skipped = load_skipped()
    random.seed(42)
    sample = random.sample(skipped, min(sample_n, len(skipped)))
    print(f"Auditing {len(sample)} of {len(skipped)} skipped_robots_disallow domains "
          f"via the EXACT request robots_allowed() issues (bare urllib, no custom UA)")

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
        result = classify_domain(r["canonical_domain"])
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
