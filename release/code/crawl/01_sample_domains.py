"""Phase D1 (scaled-down pilot): build a small, stratified, reproducible
candidate-domain manifest from a public Tranco snapshot.

Scope decision (confirmed with user): Tranco-only population sample, no
vendor-customer-seeded enrichment in this pilot. Excludes obvious
infrastructure/CDN/DNS domains that cannot plausibly carry a consumer-facing
chat widget, then samples a handful of domains per popularity decile across
the top 100,000 (the full 1M Tranco list is dominated by parked/typo/infra
domains past that point).
"""
import csv
import json
import re
import random

TRANCO_CSV = "data/tranco_full.csv"
OUT_MANIFEST = "data/domain_manifest.jsonl"
TOP_N = 100_000
N_DECILES = 10
PER_DECILE = 300
SEED = 1337

# Exclusion rule (paper §5.4 Phase D2: "categories the team chooses not to
# probe") - keep this pilot's crawl targets to ordinary commercial/service
# sites; skip obvious adult/gambling/piracy domains by name.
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
    rows = load_rows(TRANCO_CSV, TOP_N)
    filtered = [(r, d) for r, d in rows if not INFRA_BLOCKLIST.search(d) and not CONTENT_EXCLUDE.search(d)]
    print(f"Loaded {len(rows)} rows from top {TOP_N}; {len(filtered)} remain after infra + content-exclusion blocklist.")

    decile_size = TOP_N // N_DECILES
    rng = random.Random(SEED)
    manifest = []
    for decile in range(N_DECILES):
        lo, hi = decile * decile_size + 1, (decile + 1) * decile_size
        bucket = [(r, d) for r, d in filtered if lo <= r <= hi]
        if not bucket:
            continue
        picks = rng.sample(bucket, k=min(PER_DECILE, len(bucket)))
        for rank, domain in sorted(picks):
            manifest.append({
                "domain_id": f"d{rank:07d}",
                "canonical_domain": domain,
                "tranco_rank": rank,
                "popularity_decile": decile + 1,
                "discovery_sources": ["tranco_top100k_stratified"],
            })

    with open(OUT_MANIFEST, "w", encoding="utf-8") as f:
        for rec in manifest:
            f.write(json.dumps(rec) + "\n")

    print(f"Wrote {len(manifest)} candidate domains to {OUT_MANIFEST}")
    for rec in manifest:
        print(f"  decile {rec['popularity_decile']:>2}  rank {rec['tranco_rank']:>7}  {rec['canonical_domain']}")


if __name__ == "__main__":
    main()
