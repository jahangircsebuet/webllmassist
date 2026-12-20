"""Scale-up sampler: generates a NEW, non-overlapping batch of domains on
top of the 3,000 already crawled (data/domain_manifest.jsonl), targeting a
combined total >= TARGET_TOTAL. Same stratification/exclusion rules as
01_sample_domains.py, just explicitly excluding already-used domains so
this is additive, not a re-crawl.
"""
import csv
import json
import re
import random

TRANCO_CSV = "data/tranco_full.csv"
EXISTING_MANIFEST = "data/domain_manifest.jsonl"
OUT_MANIFEST = "data/domain_manifest_extended.jsonl"
TOP_N = 100_000
N_DECILES = 10
TARGET_TOTAL = 10_500  # combined with the existing 3,000
SEED = 4242  # different seed from the original run, on purpose

CONTENT_EXCLUDE = re.compile(
    r"(porn|sex|xxx|adult|escort|camgirl|onlyfans|bet|casino|poker|gambl|"
    r"wager|torrent|warez|piracy|crack(ed)?\.|stream2|xvideos|xnxx|tube|"
    r"redtube|hentai|nsfw|cam4|chaturbate|livejasmin|fetish)",
    re.IGNORECASE,
)

INFRA_BLOCKLIST = re.compile(
    r"(cdn|api\.|aws|amazonaws|azure|akamai|akadns|akam\.net|cloudflare|"
    r"doubleclick|googleapis|gstatic|googleusercontent|googlevideo|"
    r"googlesyndication|googletagmanager|msedge|windowsupdate|microsoftonline|"
    r"trafficmanager|fastly|workers\.dev|1e100|edgekey|edgesuite|edgecast|"
    r"root-servers|in-addr|nic\.|verisign|markmonitor|domaincontrol|"
    r"gtld-servers|ripn|gandi|digicert|ntp\.org|dns\b|apple-dns|aaplimg|"
    r"icloud|fbcdn|ytimg|gvt1|gvt2|ggpht|cloudfront|sharepoint|office\.(com|net)|"
    r"live\.com|bing\.com|skype\.com)",
    re.IGNORECASE,
)


def load_rows(path, top_n):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        for rank_str, domain in reader:
            rank = int(rank_str)
            if rank > top_n:
                break
            rows.append((rank, domain))
    return rows


def main():
    already_used = set()
    with open(EXISTING_MANIFEST, encoding="utf-8") as f:
        for line in f:
            already_used.add(json.loads(line)["canonical_domain"])
    print(f"Excluding {len(already_used)} already-crawled domains.")

    n_new_needed = TARGET_TOTAL - len(already_used)
    per_decile = max(1, n_new_needed // N_DECILES)
    print(f"Need {n_new_needed} new domains (~{per_decile}/decile) to reach {TARGET_TOTAL} combined total.")

    rows = load_rows(TRANCO_CSV, TOP_N)
    filtered = [
        (r, d) for r, d in rows
        if not INFRA_BLOCKLIST.search(d) and not CONTENT_EXCLUDE.search(d) and d not in already_used
    ]
    print(f"Loaded {len(rows)} rows from top {TOP_N}; {len(filtered)} remain after exclusions.")

    decile_size = TOP_N // N_DECILES
    rng = random.Random(SEED)
    manifest = []
    for decile in range(N_DECILES):
        lo, hi = decile * decile_size + 1, (decile + 1) * decile_size
        bucket = [(r, d) for r, d in filtered if lo <= r <= hi]
        if not bucket:
            continue
        picks = rng.sample(bucket, k=min(per_decile, len(bucket)))
        for rank, domain in sorted(picks):
            manifest.append({
                "domain_id": f"d{rank:07d}",
                "canonical_domain": domain,
                "tranco_rank": rank,
                "popularity_decile": decile + 1,
                "discovery_sources": ["tranco_top100k_stratified_extended"],
            })

    with open(OUT_MANIFEST, "w", encoding="utf-8") as f:
        for rec in manifest:
            f.write(json.dumps(rec) + "\n")

    print(f"Wrote {len(manifest)} NEW candidate domains to {OUT_MANIFEST}")
    print(f"Combined total once crawled: {len(already_used)} + {len(manifest)} = {len(already_used) + len(manifest)}")


if __name__ == "__main__":
    main()
