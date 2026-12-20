"""Count the submittable characters in each per-reviewer author response.

The WWW response box caps each reviewer's response at 5,000 characters. Our
files also carry an internal header -- pre-send checklist, provenance warnings
-- which is wrapped in an HTML comment and is NOT pasted into the box. This
script strips those comments and counts what is left, so the number printed is
the number the submission form will count.

    python3 wwwreviews/code/response_chars.py

Exits non-zero if any response exceeds the limit.
"""
from __future__ import annotations

import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
#: dev tree keeps the letters in wwwreviews/; this release keeps them in reviews/
REVIEWS = os.path.join(REPO, "wwwreviews")
if not os.path.isdir(REVIEWS):
    REPO = os.path.dirname(HERE)
    REVIEWS = os.path.join(os.path.dirname(REPO), "reviews")
    REPO = os.path.dirname(REPO)

LIMIT = 5000
REVIEWERS = ["EEEn", "bXTg", "dTak", "Vm2q"]


def submittable(path):
    """File text minus HTML comments -- i.e. exactly what gets pasted."""
    text = io.open(path, encoding="utf-8").read()
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL).strip()


def main():
    over = False
    print(f"  {'response':28s} {'chars':>6s} {'limit':>6s}  {'left':>6s}")
    print(f"  {'-' * 28} {'-' * 6} {'-' * 6}  {'-' * 6}")
    for r in REVIEWERS:
        path = os.path.join(REVIEWS, f"author_response_{r}.md")
        name = f"author_response_{r}.md"
        if not os.path.exists(path):
            print(f"  {name:28s} {'NOT FOUND':>6s}")
            over = True
            continue
        n = len(submittable(path))
        left = LIMIT - n
        flag = "" if left >= 0 else "  OVER LIMIT"
        over = over or left < 0
        print(f"  {name:28s} {n:>6d} {LIMIT:>6d}  {left:>6d}{flag}")
    return 1 if over else 0


if __name__ == "__main__":
    sys.exit(main())
