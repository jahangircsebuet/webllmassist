"""M05 [P0] -- Recover the omitted and crawler-crash domains.

Reviewers: all four; dTak and Vm2q ask specifically why the 195 were not retried.

Two cohorts the submitted paper left unmeasured:
  195  never attempted at all -- the watchdog's termination check counted output
       LINES as progress while 928 domains were written twice, so the run stopped
       195 unique domains short. All 195 fall in decile 10 because the manifest
       is decile-sorted.
  105  "error: TargetClosedError" -- a contiguous browser-crash burst, every one
       in decile 2.

This script rebuilds both queues exactly, characterises them against the frame
so a reader can see what kind of domains are missing, and ships a corrected
crawler whose termination predicate counts unique domain outcomes.

The RECOVERY CRAWL ITSELF IS NOT RUN. It would contact 300 third-party sites,
which needs the collection protocol rather than an analyst's judgement. The
queue, the corrected crawler and its tests are ready; the fetch is logged as
not attempted, and the 300 domains stay `not_observed` -- never negatives.

Outputs
  results/m05_recovery_queue.csv       the 300 domains, with why and what next
  results/m05_recovery_plan.json       characterisation + the termination fix
  code/m05_corrected_crawler.py        drop-in replacement for the termination logic
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

raw = W.crawl_rows("combined")
rows = W.dedup(raw, "first_ok_wins")
man = W.manifest("combined")
attempted = {r["domain_id"] for r in rows}

never = [m for m in man if m["domain_id"] not in attempted]
crashed = [r for r in rows if r["fetch_status"] == "error: TargetClosedError"]

# ---------------------------------------------- characterise the two cohorts

man_by_dec = Counter(m["popularity_decile"] for m in man)
fetched = [r for r in rows if r["fetch_status"] == "ok"]
obs_rate_by_dec = {}
for d in range(1, 11):
    sub = [r for r in fetched if r["popularity_decile"] == d]
    obs_rate_by_dec[d] = (len(sub), sum(1 for r in sub if r.get("widget_present")))


def rank_profile(items):
    rs = sorted(i["tranco_rank"] for i in items)
    n = len(rs)
    return {"n": n, "min": rs[0], "median": rs[n // 2], "max": rs[-1]}


# Where in the manifest do the never-attempted sit? The manifest is written
# decile-by-decile in rank order, so "the last 195 rows" is a checkable claim.
man_order = {m["domain_id"]: i for i, m in enumerate(man)}
never_positions = sorted(man_order[m["domain_id"]] for m in never)
tail_195 = never_positions == list(range(len(man) - 195, len(man)))

queue_rows = []
for m in never:
    queue_rows.append([m["domain_id"], m["canonical_domain"], m["tranco_rank"],
                       m["popularity_decile"], "never_attempted",
                       "watchdog termination counted duplicated output lines as progress",
                       "not_observed", "eligible for recovery: no robots check was ever "
                                       "performed, so no exclusion decision exists"])
for r in crashed:
    queue_rows.append([r["domain_id"], r["canonical_domain"], r["tranco_rank"],
                       r["popularity_decile"], "browser_crash",
                       "error: TargetClosedError during a contiguous crash burst",
                       "not_observed",
                       "eligible for recovery: robots said allowed, the browser died"])
queue_rows.sort(key=lambda x: (x[4], x[2]))

W.write_csv("m05_recovery_queue.csv",
            ["domain_id", "canonical_domain", "tranco_rank", "popularity_decile", "cohort",
             "why_missing", "current_status", "recovery_eligibility"], queue_rows)

# robots status of the crashed cohort: they passed the robots check already
crashed_robots = Counter(bool(r.get("robots_allowed")) for r in crashed)

plan = {
    "run_id": W.RUN_ID,
    "status": "QUEUE AND TOOLING BUILT. RECOVERY CRAWL NOT RUN.",
    "cohorts": {
        "never_attempted": {
            "n": len(never),
            "deciles": dict(sorted(Counter(m["popularity_decile"] for m in never).items())),
            "rank_profile": rank_profile(never),
            "they_are_the_manifest_tail": tail_195,
            "cause": "The watchdog's progress check compared the OUTPUT LINE COUNT against the "
                     "target. 928 domains were written twice, so the line count reached the "
                     "target while 195 unique domains had never been dequeued. Because the "
                     "manifest is decile-sorted and decile 10 is written last, every one of "
                     "them is a decile-10 domain -- the truncation is perfectly confounded "
                     "with the stratum.",
            "consequence_for_the_paper": "Decile 10 is both the lowest-prevalence stratum "
                                         "(15.5%) and the only incompletely-sampled one. The "
                                         "submitted Table 2 footnote says so; what it cannot "
                                         "say is which way the missing 195 would move it.",
        },
        "browser_crash": {
            "n": len(crashed),
            "deciles": dict(sorted(Counter(r["popularity_decile"] for r in crashed).items())),
            "rank_profile": rank_profile(crashed),
            "robots_allowed_at_crawl_time": {str(k): v for k, v in crashed_robots.items()},
            "cause": "A contiguous Chromium target-crash burst during one stretch of the "
                     "extension run. These domains passed the robots check and then lost "
                     "their browser; nothing about the domains caused it.",
            "consequence_for_the_paper": "Decile 2 carries the highest error count of any "
                                         "stratum purely because of this burst.",
        },
    },
    "total_recoverable": len(never) + len(crashed),
    "what_is_NOT_in_this_queue": "The 3,412 robots-skipped and 2,087 other errored domains. "
                                 "Those are H02's queue and need a separate robots "
                                 "re-evaluation; mixing them in here would double-attempt "
                                 "domains and muddle two different exclusion reasons.",
    "recovery_crawl": {
        "status": "NOT ATTEMPTED",
        "reason": "Fetching 300 third-party sites is a collection action, not an analysis. It "
                  "needs the project's data-collection protocol and the same identifying UA, "
                  "rate limit and robots evaluation as the original crawl -- which is exactly "
                  "what m05_corrected_crawler.py implements and what M06's suite tests. We "
                  "ship the queue and the tool and log the fetch as not run.",
        "when_run_it_must": [
            "perform a fresh robots evaluation per domain (none exists for the 195)",
            "record the snapshot date and present results as a SEPARATE cohort, never merged "
            "into the October snapshot",
            "leave any domain it cannot fetch as not_observed, never as a negative",
        ],
    },
    "termination_fix": {
        "defect": "progress measured as `sum(1 for _ in open(OUT))`, i.e. output lines",
        "fix": "measure `len({json.loads(l)['domain_id'] for l in open(OUT)})`, i.e. unique "
               "domain outcomes, and make the writer idempotent per domain_id",
        "also_fixed": [
            "a single-instance lock, so two workers cannot append to the same file (the "
            "mechanism that produced 928 duplicates in the first place)",
            "an explicit retry budget per domain with a terminal status, so a domain is never "
            "silently abandoned",
            "append-safe resume that skips a truncated final line and re-runs that domain",
        ],
        "tests": "wwwreviews/tests/test_robots_policy.py::test_termination_counts_unique_"
                 "domains_not_lines and ::test_resume_skips_a_truncated_final_line",
    },
    "coverage_if_recovered": {
        "current": {"attempted": len(rows), "of": len(man),
                    "pct": round(100 * len(rows) / len(man), 2)},
        "after_queue_attempted": {"attempted": len(rows) + len(never), "of": len(man),
                                  "pct": round(100 * (len(rows) + len(never)) / len(man), 2)},
        "note": "Attempting all 300 raises ATTEMPT coverage to 100%. It does not raise FETCH "
                "coverage to anything in particular: the 195 have never had a robots check, "
                "and the base fetch-success rate is 46.6% among attempted domains.",
    },
}
W.write_json("m05_recovery_plan.json", plan)

# ------------------------------------------------ the corrected crawler

CRAWLER = '''"""M05 -- corrected termination and resume logic for the widget crawler.

Drop-in replacement for the progress/termination handling in
02_detect_widgets.py. The original counted OUTPUT LINES as progress; with 928
domains written twice, the line count reached the target while 195 unique
domains had never been dequeued.

This module contains no fetching. It is the bookkeeping the fetcher should use,
kept separate so it can be unit-tested without a browser or a network.
"""
from __future__ import annotations

import json
import os
import tempfile


class RunLedger:
    """Tracks per-domain outcomes in an append-only JSONL file.

    Progress is UNIQUE DOMAIN OUTCOMES, never line count. Writes are idempotent
    per domain_id, so a crash-and-resume cannot create a duplicate.
    """

    TERMINAL = ("ok", "skipped_robots_disallow", "exhausted_retries", "excluded")

    def __init__(self, path, target, max_retries=2):
        self.path = path
        self.target = target
        self.max_retries = max_retries
        self.outcomes = {}
        self.attempts = {}
        self._load()

    def _load(self):
        if not os.path.exists(self.path):
            return
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    did = rec["domain_id"]
                except (json.JSONDecodeError, KeyError):
                    # a SIGKILL mid-write leaves a truncated final line; skip it
                    # and let that domain be re-run rather than lose or crash on it
                    continue
                self.outcomes[did] = rec
                self.attempts[did] = self.attempts.get(did, 0) + 1

    # ---------------------------------------------------------- progress

    def n_unique_done(self):
        """The ONLY correct progress measure: unique domains with an outcome."""
        return len(self.outcomes)

    def n_lines(self):
        """Kept solely so a run can detect and warn about the old defect."""
        if not os.path.exists(self.path):
            return 0
        with open(self.path, encoding="utf-8") as f:
            return sum(1 for line in f if line.strip())

    def is_complete(self):
        return self.n_unique_done() >= self.target

    def duplicate_warning(self):
        extra = self.n_lines() - self.n_unique_done()
        if extra > 0:
            return (f"{extra} duplicate output rows detected. Progress is being measured as "
                    f"{self.n_unique_done()} unique domains, not {self.n_lines()} lines. "
                    "Check the single-instance lock.")
        return None

    # ------------------------------------------------------------ queue

    def should_attempt(self, domain_id):
        rec = self.outcomes.get(domain_id)
        if rec is None:
            return True
        status = str(rec.get("fetch_status", ""))
        if any(status.startswith(t) for t in self.TERMINAL):
            return False
        return self.attempts.get(domain_id, 0) <= self.max_retries

    def pending(self, manifest):
        return [m for m in manifest if self.should_attempt(m["domain_id"])]

    # ------------------------------------------------------------ write

    def record(self, rec):
        """Idempotent append. A domain already holding a terminal outcome is not
        rewritten, so a resumed run can never duplicate a completed domain."""
        did = rec["domain_id"]
        if not self.should_attempt(did):
            return False
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\\n")
            f.flush()
            os.fsync(f.fileno())
        self.outcomes[did] = rec
        self.attempts[did] = self.attempts.get(did, 0) + 1
        return True

    def finalise_exhausted(self, manifest):
        """Give every still-pending domain an explicit terminal status, so no
        domain is left with no recorded outcome the way the 195 were."""
        n = 0
        for m in manifest:
            did = m["domain_id"]
            if did not in self.outcomes and self.attempts.get(did, 0) >= self.max_retries:
                self.record({**m, "fetch_status": "exhausted_retries",
                             "note": "retry budget spent; NOT a negative"})
                n += 1
        return n


class SingleInstanceLock:
    """Refuses to start a second writer against the same output file. The 928
    duplicated domains came from concurrent appends."""

    def __init__(self, path):
        self.lock_path = path + ".lock"
        self.fd = None

    def __enter__(self):
        try:
            self.fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise RuntimeError(
                f"{self.lock_path} exists: another crawler is writing this output, or a "
                "previous run died. Inspect and remove it deliberately.") from None
        os.write(self.fd, str(os.getpid()).encode())
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            os.close(self.fd)
            os.unlink(self.lock_path)
        return False
'''
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "m05_corrected_crawler.py"), "w", encoding="utf-8") as f:
    f.write(CRAWLER)

print("M05 recovery queue:")
print(f"  never attempted: {len(never)} (deciles "
      f"{dict(sorted(Counter(m['popularity_decile'] for m in never).items()))})")
print(f"    they are exactly the manifest's last 195 rows: {tail_195}")
print(f"  browser crashes: {len(crashed)} (deciles "
      f"{dict(sorted(Counter(r['popularity_decile'] for r in crashed).items()))})")
print(f"  total recoverable queue: {len(queue_rows)}")
print(f"  attempt coverage now {100 * len(rows) / len(man):.2f}% -> "
      f"{100 * (len(rows) + len(never)) / len(man):.2f}% if attempted")
print("  recovery crawl: NOT RUN (needs the collection protocol; logged, not skipped silently)")
print("  -> code/m05_corrected_crawler.py (termination counts unique domains + instance lock)")
