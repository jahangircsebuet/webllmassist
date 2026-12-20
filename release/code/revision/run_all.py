"""Single documented entrypoint for the WWW 2027 review-address work.

Runs every completed task script in dependency order against the immutable
crawl records, then copies the headline reconciliation to the top level.

    python3 code/revision/run_all.py           (from the package root)

Nothing under code/revision/ writes to data/ or output/. Verified by
--check-immutable, which hashes those directories before and after the run.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
#: In the development tree this file sat in wwwreviews/ with the task scripts
#: in wwwreviews/code/ and the project root one level up. In this release it
#: sits beside its task scripts under code/revision/, with the project root
#: two levels up. Resolve both so the runner works either way.
CODE = os.path.join(HERE, "code") if os.path.isdir(os.path.join(HERE, "code")) else HERE
REPO = os.path.dirname(HERE) if CODE != HERE else os.path.dirname(os.path.dirname(HERE))
RESULTS = os.path.join(HERE, "results") if os.path.isdir(os.path.join(HERE, "results")) \
    else os.path.join(REPO, "results", "reconciliation")

TASKS = [
    ("E01", "e01_reproduce_baseline.py", "reproduce every submitted number"),
    ("E02", "e02_robots_reconciliation.py", "robots audit stages + parser semantics"),
    ("E03", "e03_schema_migration.py", "three-axis evidence schema"),
    ("E04", "e04_rule_registry.py", "rule registry, firings, filter audit"),
    ("E05", "e05_claims_and_estimands.py", "estimands + claim-scope corrections"),
    ("E07a", "e07_verify_citations.py", "verify citations against arXiv (needs network)"),
    ("E07b", "e07b_related_work.py", "comparison matrix + positioning"),
    ("E06", "e06_rqs_contributions.py", "reframed RQs and contributions"),
    ("E08", "e08_figures_and_flow.py", "figure/table plan, pipeline figure, intro"),
    ("E09", "e09_registry_denominators.py", "original vs extended registry denominators"),
    ("E10", "e10_sensitivity.py", "sensitivity table + popularity trend"),
    ("E11", "e11_metadata_sync.py", "provenance, metadata, limitations"),
    ("E11b", "e11b_recover_provenance.py", "recover crawl env; identify the Tranco list"),
    # ---- Medium
    ("M01", "m01_annotation_package.py", "gold-standard sample + codebook (labels BLOCKED)"),
    ("M02", "m02_detector_accuracy.py --self-test", "accuracy estimator self-test"),
    ("M03", "m03_strict_fingerprints.py", "strict HubSpot/vendor fingerprint audit"),
    ("M04", "m04_hostname_provenance.py", "bzrcdn.openai.com provenance"),
    ("M05", "m05_recovery_queue.py", "195+105 recovery queue + corrected crawler"),
    ("M05c", "m05c_recovery_analysis.py", "recovery-crawl results, as a separate cohort"),
    ("M07", "m07_vendor_annotation.py", "vendor codebook + provenance (levels BLOCKED)"),
    ("M08", "m08_filter_validation.py", "exclusion-filter frames + sample"),
    ("M09", "m09_missingness.py", "popularity/missingness effect sizes, IPW, bounds"),
    ("M10", "m10_reproducibility.py", "environment, schema checks, evidence tables"),
    # ---- Hard
    ("H01", "h01_site_evidence.py", "site-level evidence audit + disclosure gap"),
    ("H02/H05", "h02_h05_queues.py", "recovery protocol + held-out design"),
    ("H03", "h03_sector.py", "sector coverage + frame distortion"),
    ("H04", "h04_policy_bias.py", "robots policy benchmark + counterfactual coverage"),
]

IMMUTABLE_DIRS = [os.path.join(REPO, "data"), os.path.join(REPO, "output")]


def hash_tree(dirs):
    h = hashlib.sha256()
    for d in dirs:
        for root, _, files in os.walk(d):
            for fn in sorted(files):
                p = os.path.join(root, fn)
                h.update(os.path.relpath(p, REPO).encode())
                h.update(str(os.path.getsize(p)).encode())
                with open(p, "rb") as f:
                    for chunk in iter(lambda: f.read(1 << 20), b""):
                        h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="task ids to run, e.g. --only E01 E10")
    ap.add_argument("--skip-network", action="store_true",
                    help="skip E07a, the only task that makes an external request")
    ap.add_argument("--check-immutable", action="store_true", default=True)
    args = ap.parse_args()

    before = hash_tree(IMMUTABLE_DIRS) if args.check_immutable else None

    failed, ran = [], []
    for tid, script, desc in TASKS:
        if args.only and tid not in args.only:
            continue
        if args.skip_network and tid == "E07a":
            print(f"[{tid}] SKIPPED (--skip-network)")
            continue
        t0 = time.time()
        parts = script.split()
        cmd = [sys.executable, os.path.join(CODE, parts[0])] + parts[1:]
        r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
        dt = time.time() - t0
        if r.returncode:
            failed.append(tid)
            print(f"[{tid}] FAILED in {dt:.1f}s -- {desc}")
            print(r.stdout[-2000:])
            print(r.stderr[-3000:])
        else:
            ran.append(tid)
            print(f"[{tid}] ok  {dt:5.1f}s  {desc}")
            for line in r.stdout.rstrip().splitlines():
                print(f"        {line}")

    src = os.path.join(RESULTS, "e01_baseline_reconciliation.csv")
    if os.path.exists(src):
        shutil.copyfile(src, os.path.join(RESULTS, "baseline_reconciliation.csv"))

    if args.check_immutable:
        after = hash_tree(IMMUTABLE_DIRS)
        same = before == after
        print(f"\nimmutable inputs unchanged: {same}")
        if not same:
            print("  ERROR: data/ or output/ changed during this run. Investigate before "
                  "trusting any result.")
            failed.append("IMMUTABILITY")

    print("\nM01/M02/M07 report BLOCKED on human annotators by design; that is not a failure.")
    print("M06 is the robots regression suite: python3 -m pytest code/tests/")
    print(f"\n{len(ran)} task(s) ok, {len(failed)} failed: {failed or 'none'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
