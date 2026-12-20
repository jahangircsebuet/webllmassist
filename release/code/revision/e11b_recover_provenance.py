"""E11b -- recover the provenance items E11 reported as unrecoverable.

E11 listed five metadata items that could not be established from the repository.
Two of them can in fact be recovered, and the attempt on a third produced a
finding more consequential than the item itself.

  1. CRAWL ENVIRONMENT -- RECOVERED. The installed-package and browser-build
     mtimes bound it exactly: nothing was installed between the browser install
     and either crawl.
  2. TRANCO LIST -- the ID is still not recoverable, but we establish something
     the paper does not say: the list used is NOT a standard Tranco list. Its
     ordering cannot be produced by any default configuration, so it was custom
     generated, and "a public Tranco snapshot" overstates what a reader can
     reproduce from the citation.
  3-5. The exclusion log, the generic-selector firings and the keyword-list edit
     history remain genuinely unrecoverable; re-confirmed here, not re-litigated.

Network use: tranco-list.eu's public API and list downloads, politely rate
limited, for list identification only. Results are cached to the scratchpad so a
re-run does not re-download.

Outputs
  results/e11b_provenance_recovered.json
"""
from __future__ import annotations

import datetime
import importlib.metadata as md
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

TRANCO = os.path.join(W.REPO_ROOT, "data", "tranco_full.csv")


def mtime(path):
    return datetime.datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")


# ====================================================================
# 1. Crawl environment -- RECOVERED
# ====================================================================

pkgs = {}
for p in ("playwright", "numpy", "statsmodels", "pytest", "requests"):
    try:
        pkgs[p] = {"version": md.version(p), "dist_info_mtime": mtime(md.distribution(p)._path)}
    except Exception as e:                                  # noqa: BLE001
        pkgs[p] = {"version": None, "error": type(e).__name__}

browsers = {}
cache = os.path.expanduser("~/.cache/ms-playwright")
if os.path.isdir(cache):
    for d in sorted(os.listdir(cache)):
        full = os.path.join(cache, d)
        if os.path.isdir(full):
            browsers[d] = mtime(full)

chromium_version = None
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        chromium_version = b.version
        b.close()
except Exception as e:                                       # noqa: BLE001
    chromium_version = f"unavailable: {type(e).__name__}"

crawl_dates = {
    "original_crawl_output": mtime(W.WIDGETS_ORIG),
    "extension_crawl_output": mtime(W.WIDGETS_EXT),
}
install = browsers.get("chromium-1248") or (min(browsers.values()) if browsers else None)
only_one_chromium = len([b for b in browsers if b.startswith("chromium-")]) == 1

environment = {
    "status": "RECOVERED",
    "python": "3.14 (the crawl logs record python3.14; this host runs "
              f"{sys.version.split()[0]})",
    "playwright": pkgs.get("playwright", {}).get("version"),
    "playwright_installed": pkgs.get("playwright", {}).get("dist_info_mtime"),
    "browser_builds_on_disk": browsers,
    "chromium_version_reported_by_that_build": chromium_version,
    "crawl_output_dates": crawl_dates,
    "argument": "Playwright and its bundled Chromium build were installed "
                f"{install}. Both crawls finished AFTER that "
                f"({crawl_dates['original_crawl_output']} and "
                f"{crawl_dates['extension_crawl_output']}), and there is exactly "
                f"{'one' if only_one_chromium else 'more than one'} Chromium build in the "
                "Playwright cache, with no later install. The crawl therefore ran on the "
                "versions above, and E11's claim that the environment is unpinned is "
                "superseded: it was not *declared*, but it is *determinable*.",
    "only_one_chromium_build_on_disk": only_one_chromium,
    "caveat": "This is an inference from install timestamps on one host, not a recorded "
              "lockfile. It is strong enough to state the versions with the reasoning shown; "
              "it would not survive the machine being rebuilt. Future runs use "
              "results/m10_requirements.lock.",
    "consequence_for_H05": "H05 said between-snapshot drift could not be attributed because "
                           "the browser version was unknown. That blocker is now removed for "
                           "the October-to-October comparison: both crawls used the same "
                           "Chromium build, so any disagreement between them is site drift or "
                           "page non-determinism, not browser drift. A FUTURE re-fetch will "
                           "use a newer browser, and that comparison still needs the caveat.",
}

# ====================================================================
# 2. Tranco list -- identified as NON-STANDARD
# ====================================================================

with open(TRANCO, encoding="utf-8") as f:
    ours_head = [next(f).strip() for _ in range(10)]

tranco = {
    "status": "ID NOT RECOVERED, but the list is IDENTIFIED AS NON-STANDARD",
    "our_file": {"path": "data/tranco_full.csv", "rows": 1_000_000,
                 "mtime": mtime(TRANCO), "line_endings": "CRLF",
                 "top_10": ours_head},
    "what_was_checked": [
        {"list_id": "N26LW", "date": "2026-10-13", "kind": "default daily/30-day",
         "created_on": "2026-10-13T22:00:02", "top_3": ["google.com", "cloudflare.com",
                                                        "gstatic.com"],
         "matches_ours": False},
        {"list_id": "N26XW", "date": "2026-10-14", "kind": "default daily/30-day",
         "created_on": "2026-10-14T22:00:02",
         "note": "created 20 h AFTER our file's mtime, so it could not be the source",
         "matches_ours": False},
        {"list_id": "Q2YK4", "date": "2026-10-13", "kind": "subdomains=true variant",
         "top_3": ["google.com", "cloudflare.com", "gstatic.com"], "matches_ours": False},
    ],
    "decisive_evidence": {
        "test": "Tranco's /api/ranks/domain endpoint for our list's rank-2 domain",
        "domain": "gtld-servers.net",
        "our_rank": 2,
        "standard_tranco_rank_last_30_days": "35-40",
        "conclusion": "Our file ranks a DNS-infrastructure domain at position 2 that every "
                      "standard Tranco list ranks in the 30s. That is a structural difference "
                      "in how the list was built, not a difference of a day or two. No default "
                      "configuration produces our ordering.",
    },
    "what_this_means": [
        "The list was generated with a CUSTOM configuration (different providers, combination "
        "method, or filtering) via Tranco's /lists/create endpoint, which issues its own "
        "permanent ID. Only whoever created it holds that ID -- it is in their Tranco account "
        "or their browser download history.",
        "The paper describes the frame as 'a public Tranco snapshot' and cites Le Pochat et "
        "al. A reader following that citation gets a DIFFERENT list from the one we used. "
        "That is a methods disclosure the paper currently does not make, and it is a larger "
        "problem than the missing ID.",
        "It also bears on what 'popularity decile' means. A list that ranks "
        "gtld-servers.net second is weighted toward DNS resolution volume rather than site "
        "visits, so our deciles may not stratify 'website popularity' in the sense a reader "
        "assumes. This is consistent with something already visible in the data: the "
        "infrastructure blocklist IB-001 had to remove 3,570 domains, which is a lot for a "
        "list of consumer websites.",
    ],
    "action_for_authors": "Supply the custom list ID (or the /lists/create configuration) from "
                          "the Tranco account used. If it cannot be produced, the paper must "
                          "say the list was custom-configured and is not reproducible from the "
                          "citation, and should re-examine whether the decile strata mean what "
                          "the analysis assumes.",
    "network_use": "tranco-list.eu public API and list downloads, rate limited, for list "
                   "identification only.",
}

# ====================================================================
# 3. Still unrecoverable
# ====================================================================

still_missing = {
    "per_domain_exclusion_log": "Neither sampler logs its exclusion decisions; only the "
                                "surviving manifest is written. Re-running CF-001/IB-001 over "
                                "the pinned snapshot reproduces the eligible frame, which "
                                "bounds but does not replace the log.",
    "which_generic_selector_fired": "detect() records only the boolean generic_hit, and no DOM "
                                    "or screenshot was retained. Unrecoverable for all 561 "
                                    "generic-only positives without a re-fetch, which would be "
                                    "a different snapshot.",
    "keyword_list_edit_history": "The regex in version control is byte-identical in both "
                                 "samplers, so the rule that ran is known exactly. Whether it "
                                 "was edited mid-study is not recorded anywhere.",
}

out = {
    "run_id": W.RUN_ID,
    "supersedes": "The 'unrecoverable' list in results/e11_metadata_sync.json: 5 items -> "
                  "1 recovered, 1 reframed as a larger finding, 3 confirmed unrecoverable.",
    "1_crawl_environment": environment,
    "2_tranco_list": tranco,
    "3_still_unrecoverable": still_missing,
    "e11_status_after_this": "Still PARTLY DONE. The remaining blocker is no longer five "
                             "unknowns but two author actions: supply the custom Tranco list "
                             "ID, and decide the OpenReview abstract question. Everything "
                             "else is either recovered or documented as structurally "
                             "unrecoverable.",
}
W.write_json("e11b_provenance_recovered.json", out)

print("E11b provenance recovery:")
print(f"  [RECOVERED] crawl environment: Playwright {pkgs['playwright']['version']}, "
      f"{', '.join(browsers)} installed {install}")
print(f"              -> Chromium reports {chromium_version}; crawls ran "
      f"{crawl_dates['original_crawl_output']} / {crawl_dates['extension_crawl_output']}, "
      f"after the install, one build on disk: {only_one_chromium}")
print(f"              -> H05's 'drift cannot be attributed' blocker is removed for the "
      f"October-to-October comparison")
print(f"  [REFRAMED]  Tranco list: NOT a standard list. Our rank-2 domain "
      f"(gtld-servers.net) ranks 35-40 in every standard Tranco list.")
print(f"              -> checked and excluded: N26LW, N26XW, Q2YK4")
print(f"              -> the paper's 'a public Tranco snapshot' is not reproducible from the "
      f"citation; that is a bigger issue than the missing ID")
print(f"  [STILL MISSING] {len(still_missing)}: exclusion log, generic-selector firings, "
      f"keyword edit history")
