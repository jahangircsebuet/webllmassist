#!/usr/bin/env python3
"""Swap the identifying strings in this release in or out.

This artifact accompanies a double-blind submission, so the crawler's real
product token and contact address are replaced here with neutral
placeholders. The substitution is structural-preserving: the User-Agent
still has the shape

    Mozilla/5.0 (compatible; <Name>/0.1; ...; contact: <address>)

so the defect the paper reports -- that urllib.robotparser reduces this to
the token before the first "/", i.e. the literal string "mozilla", and
therefore cannot honour a group naming the bot -- reproduces exactly as
written. Only the name and the address differ from what was sent.

    python3 code/anonymize.py --check      # report any identifying strings
    python3 code/anonymize.py --restore    # put the real values back

Run --restore at camera-ready, before releasing publicly, so the artifact
states the agent that actually visited those servers.
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: real value -> placeholder
MAP = {
    "UTEP-NLP-Safety-ResearchBot": "ANON-SafetyResearchBot",
    "jahangir.08.cse@gmail.com": "anon-contact@example.org",
}

SKIP_DIRS = {".git", "__pycache__"}
#: the Tranco frame is 22 MB of third-party domain names; nothing to rewrite
SKIP_FILES = {"tranco_full.csv"}


def walk():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if fn in SKIP_FILES or fn == os.path.basename(__file__):
                continue
            yield os.path.join(dirpath, fn)


def rewrite(pairs, label):
    changed = []
    for path in walk():
        try:
            text = open(path, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        new = text
        for a, b in pairs:
            new = new.replace(a, b)
        if new != text:
            open(path, "w", encoding="utf-8").write(new)
            changed.append(os.path.relpath(path, ROOT))
    print("%s: rewrote %d file(s)" % (label, len(changed)))
    for c in sorted(changed):
        print("   ", c)
    return 0


def check():
    hits = {}
    for path in walk():
        try:
            text = open(path, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        for real in MAP:
            if real in text:
                hits.setdefault(real, []).append(os.path.relpath(path, ROOT))
    if not hits:
        print("clean: no identifying strings found")
        return 0
    for real, files in hits.items():
        print("FOUND %r in %d file(s):" % (real, len(files)))
        for f in sorted(files):
            print("   ", f)
    return 1


def main():
    if "--check" in sys.argv:
        return check()
    if "--restore" in sys.argv:
        return rewrite([(v, k) for k, v in MAP.items()], "restore")
    if "--anonymize" in sys.argv:
        return rewrite(list(MAP.items()), "anonymize")
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
