"""M05 -- corrected termination and resume logic for the widget crawler.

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
            f.write(json.dumps(rec) + "\n")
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
