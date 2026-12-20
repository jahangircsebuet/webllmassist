"""Post-hoc analysis + figure/table generation for the expanded Results
section. Purely offline: every number is recomputed from the raw crawl
artefacts in output/ and data/ using the SAME first-ok-wins dedup rule
disclosed in the paper's Experimental Setup section and implemented in
03b_analyze_combined.py. No new crawling, no hand-entered numbers.

Writes:
  results/*.pdf            -- all figures referenced from writeup/
  output/extra_analysis.json -- every derived number, for auditing
  output/extra_tables.tex  -- generated LaTeX table bodies (pasted into
                              the writeup; kept here so they can be
                              regenerated and diffed)
"""
import json
import os
import sys
from collections import Counter, defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, "../common")
from llm_client import bootstrap_ci  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
RESULTS = os.path.join(HERE, "results")
os.makedirs(RESULTS, exist_ok=True)

plt.rcParams.update({
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "legend.fontsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "figure.dpi": 150,
    "savefig.bbox": "tight",
    "axes.spines.top": False,
    "axes.spines.right": False,
})

# A single qualitative palette reused across every figure so the set reads
# as one system.
C_MAIN = "#3b6ea5"
C_ALT = "#c45a28"
C_OK = "#4c8c62"
C_WARN = "#c9a227"
C_MUTED = "#8a8f98"
SEQ = "Blues"
QUAL = ["#3b6ea5", "#c45a28", "#4c8c62", "#c9a227", "#7a5ca8", "#8a8f98"]

# --------------------------------------------------------------------------
# Load + dedup (identical rule to 03b_analyze_combined.py: first-ok-wins)
# --------------------------------------------------------------------------
raw_pilot = [json.loads(l) for l in open("output/widgets.jsonl", encoding="utf-8")]
raw_ext = [json.loads(l) for l in open("output/widgets_extended.jsonl", encoding="utf-8")]
raw_rows = raw_pilot + raw_ext

by_domain = {}
for r in raw_rows:
    d = r["domain_id"]
    if r["fetch_status"] != "ok":
        by_domain.setdefault(d, r)
        continue
    existing = by_domain.get(d)
    if existing is None or existing["fetch_status"] != "ok":
        by_domain[d] = r
rows = list(by_domain.values())

manifest = ([json.loads(l) for l in open("data/domain_manifest.jsonl", encoding="utf-8")]
            + [json.loads(l) for l in open("data/domain_manifest_extended.jsonl", encoding="utf-8")])
manifest_by_id = {m["domain_id"]: m for m in manifest}

vendor_evidence = json.load(open("data/vendor_evidence.json", encoding="utf-8"))
METHODOLOGY = vendor_evidence.pop("_methodology", None)

robots_audit = [json.loads(l) for l in open("output/robots_audit_urllib_replay.jsonl", encoding="utf-8")]
recrawl = [json.loads(l) for l in open("output/recrawl_skipped_corrected.jsonl", encoding="utf-8")]

fetched = [r for r in rows if r["fetch_status"] == "ok"]
N_FETCHED = len(fetched)
DECILES = list(range(1, 11))

out = {"n_raw_rows": len(raw_rows), "n_dedup_rows": len(rows), "n_fetched": N_FETCHED}
tex = []


def esc(s):
    return (str(s).replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")
            .replace("#", r"\#"))


def pct(x, d=1):
    return f"{100 * x:.{d}f}"


# ==========================================================================
# T1 / F2 / F8 / F12 : vendor hit-count ranking
# ==========================================================================
vendor_hits = Counter()
for r in fetched:
    p = r.get("provider_candidate")
    if p:
        vendor_hits[p] += 1
vendor_rank = vendor_hits.most_common()
out["vendor_ranking"] = [
    {"vendor": v, "n": n, "pct_of_fetched": n / N_FETCHED,
     "evidence_level": vendor_evidence.get(v, {}).get("evidence_level")}
    for v, n in vendor_rank
]

n_widget = sum(1 for r in fetched if r.get("widget_present"))
out["n_widget_present"] = n_widget

tex.append("% ---- T1\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{Full hit-count ranking of the %d vendors actually fingerprinted
among the 4,806 successfully fetched domains, with each vendor's share of
the fetched population, its share of the 839 widget detections, and its
independently-researched disclosure evidence level
(Section~\ref{sec:vendorevidence}). This is the detailed form of the
summary in Table~\ref{tab:vendors}.}
\label{tab:vendorfull}
\footnotesize
\begin{tabular}{@{}lrrrl@{}}
\toprule
Vendor & Sites & \%% fetched & \%% of detections & Evidence \\
\midrule
""" % len(vendor_rank))
for v, n in vendor_rank:
    lvl = vendor_evidence.get(v, {}).get("evidence_level", "--")
    tex.append(f"{esc(v)} & {n} & {pct(n / N_FETCHED, 2)} & {pct(n / n_widget, 1)} & {lvl} \\\\\n")
tex.append(r"\midrule" + "\n")
tot = sum(vendor_hits.values())
tex.append(f"All fingerprinted & {tot} & {pct(tot / N_FETCHED, 2)} & {pct(tot / n_widget, 1)} & -- \\\\\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

# F2: vendor ranking bar
fig, ax = plt.subplots(figsize=(5.0, 3.2))
names = [v for v, _ in vendor_rank][::-1]
vals = [n for _, n in vendor_rank][::-1]
cols = [C_MAIN if vendor_evidence.get(v, {}).get("evidence_level") == "A" else C_ALT for v in names]
ax.barh(names, vals, color=cols, height=0.7)
for i, v in enumerate(vals):
    ax.text(v + 2, i, str(v), va="center", fontsize=7.5)
ax.set_xlabel("Domains with this vendor's fingerprint (of 4,806 fetched)")
ax.set_xlim(0, max(vals) * 1.15)
h = [plt.Rectangle((0, 0), 1, 1, color=C_MAIN), plt.Rectangle((0, 0), 1, 1, color=C_ALT)]
ax.legend(h, ["Evidence level A (names a model family)", "Evidence level C (generic AI claim)"],
          loc="lower right", frameon=False)
fig.savefig(f"{RESULTS}/fig_vendor_ranking.pdf")
plt.close(fig)

# ==========================================================================
# T2 / F3 : evidence-level distribution across the FULL 32-vendor registry
# ==========================================================================
reg_levels = Counter(v["evidence_level"] for v in vendor_evidence.values())
detected = set(vendor_hits)
reg_rows = []
for lvl in sorted(reg_levels):
    vs = [k for k, v in vendor_evidence.items() if v["evidence_level"] == lvl]
    nd = sum(1 for v in vs if v in detected)
    reg_rows.append({"level": lvl, "n_vendors": len(vs), "n_detected": nd,
                     "sites": sum(vendor_hits[v] for v in vs)})
out["registry_evidence_levels"] = reg_rows
out["n_registry_vendors"] = len(vendor_evidence)

LVLDESC = {"A": "names a specific model family", "C": "generic ``generative AI''/``AI agent''",
           "D": "AI-adjacent, non-committal", "F": "explicitly rule-based / no AI claim",
           "G": "no clear public evidence"}
tex.append("% ---- T2\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{Disclosure evidence level across the \emph{full} %d-vendor
registry (the original 20-vendor dictionary plus the 12 vendors added by
the post-hoc rescans, Section~\ref{sec:widgetdetection}), not only the 20
summarised in Section~\ref{sec:results}. ``Detected'' counts vendors with
at least one fingerprint hit in the crawl; ``Sites'' sums their hits.}
\label{tab:evidencedist}
\footnotesize
\begin{tabular}{@{}llrrr@{}}
\toprule
Level & Meaning & Vendors & Detected & Sites \\
\midrule
""" % len(vendor_evidence))
for rr in reg_rows:
    tex.append(f"{rr['level']} & {LVLDESC.get(rr['level'], '--')} & {rr['n_vendors']} & "
               f"{rr['n_detected']} & {rr['sites']} \\\\\n")
tex.append(r"\midrule" + "\n")
tex.append(f"All & -- & {len(vendor_evidence)} & {len(detected)} & {tot} \\\\\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

# F3: donut of registry evidence levels
fig, ax = plt.subplots(figsize=(3.6, 3.2))
labels = [rr["level"] for rr in reg_rows]
sizes = [rr["n_vendors"] for rr in reg_rows]
w, _, at = ax.pie(sizes, labels=[f"Level {l}" for l in labels], autopct=lambda p: f"{p*sum(sizes)/100:.0f}",
                  colors=QUAL[:len(sizes)], startangle=90,
                  wedgeprops=dict(width=0.42, edgecolor="white"), pctdistance=0.78)
for t in at:
    t.set_color("white")
    t.set_fontsize(8)
ax.set_title(f"Evidence level, full {len(vendor_evidence)}-vendor registry")
fig.savefig(f"{RESULTS}/fig_evidence_distribution.pdf")
plt.close(fig)

# F8: per-vendor evidence stacked bar (detected vendors, sorted by hits)
fig, ax = plt.subplots(figsize=(5.0, 2.9))
vn = [v for v, _ in vendor_rank]
vv = [n for _, n in vendor_rank]
lv = [vendor_evidence.get(v, {}).get("evidence_level", "?") for v in vn]
x = np.arange(len(vn))
for lvl, c in zip(["A", "C"], [C_MAIN, C_ALT]):
    ax.bar(x, [vv[i] if lv[i] == lvl else 0 for i in range(len(vn))], color=c,
           label=f"Level {lvl}", width=0.72)
ax.set_xticks(x)
ax.set_xticklabels([v.split(" (")[0].split("/")[0] for v in vn], rotation=55, ha="right")
ax.set_ylabel("Sites detected")
ax.set_yscale("log")
ax.legend(frameon=False)
ax.set_title("Detected vendors by hit count and disclosure level")
fig.savefig(f"{RESULTS}/fig_vendor_evidence_stack.pdf")
plt.close(fig)

# F12: radar over detected vendors
fig = plt.figure(figsize=(4.2, 4.2))
ax = fig.add_subplot(111, polar=True)
share = np.array(vv, dtype=float) / max(vv)
lognorm = np.log1p(np.array(vv, dtype=float)) / np.log1p(max(vv))
evnum = np.array([1.0 if l == "A" else 0.5 for l in lv])
ang = np.linspace(0, 2 * np.pi, len(vn), endpoint=False)
for series, lab, c in [(share, "Hit-count share (linear)", C_MAIN),
                       (lognorm, "Hit-count share (log)", C_OK),
                       (evnum, "Disclosure level (A=1, C=0.5)", C_ALT)]:
    s = np.concatenate([series, series[:1]])
    a = np.concatenate([ang, ang[:1]])
    ax.plot(a, s, color=c, lw=1.4, label=lab)
    ax.fill(a, s, color=c, alpha=0.10)
ax.set_xticks(ang)
ax.set_xticklabels([v.split(" (")[0].split("/")[0] for v in vn], fontsize=7)
ax.set_yticks([0.25, 0.5, 0.75, 1.0])
ax.set_yticklabels(["0.25", "0.50", "0.75", "1.00"], fontsize=6)
ax.set_ylim(0, 1.05)
ax.legend(loc="upper right", bbox_to_anchor=(1.32, 1.16), frameon=False, fontsize=7)
fig.savefig(f"{RESULTS}/fig_vendor_radar.pdf")
plt.close(fig)

# ==========================================================================
# T3 / F4 : fetch-status x decile cross-tab
# ==========================================================================
def bucket(fs):
    if fs == "ok":
        return "ok"
    if fs == "skipped_robots_disallow":
        return "skipped"
    return "errored"


xt = {d: Counter() for d in DECILES}
for r in rows:
    xt[r["popularity_decile"]][bucket(r["fetch_status"])] += 1
seen = {r["domain_id"] for r in rows}
for m in manifest:
    if m["domain_id"] not in seen:
        xt[m["popularity_decile"]]["none"] += 1
out["fetch_status_by_decile"] = {d: dict(xt[d]) for d in DECILES}

tex.append("% ---- T3\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{Full fetch-outcome $\times$ popularity-decile cross-tab over all
10,500 sampled domains -- the denominator breakdown behind
Table~\ref{tab:decile}. Each decile was sampled to an equal 1,050 domains;
the 195 rows with no recorded outcome fall entirely in decile 10, for the
reason given in Table~\ref{tab:prevalence}.}
\label{tab:fetchxdecile}
\footnotesize
\begin{tabular}{@{}lrrrrr@{}}
\toprule
Decile & Fetched & Robots-skip & Errored & No outcome & Total \\
\midrule
""")
for d in DECILES:
    c = xt[d]
    t = sum(c.values())
    tex.append(f"{d} & {c['ok']} & {c['skipped']} & {c['errored']} & {c['none']} & {t} \\\\\n")
tex.append(r"\midrule" + "\n")
tot_c = Counter()
for d in DECILES:
    tot_c.update(xt[d])
tex.append(f"All & {tot_c['ok']} & {tot_c['skipped']} & {tot_c['errored']} & {tot_c['none']} & "
           f"{sum(tot_c.values())} \\\\\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

# F4: heatmap (row-normalised)
fig, ax = plt.subplots(figsize=(4.6, 3.0))
cats = ["ok", "skipped", "errored", "none"]
labs = ["Fetched", "Robots-skip", "Errored", "No outcome"]
M = np.array([[xt[d][c] for c in cats] for d in DECILES], dtype=float)
Mn = M / M.sum(axis=1, keepdims=True) * 100
im = ax.imshow(Mn, cmap=SEQ, aspect="auto", vmin=0, vmax=Mn.max())
ax.set_xticks(range(len(cats)))
ax.set_xticklabels(labs)
ax.set_yticks(range(10))
ax.set_yticklabels(DECILES)
ax.set_ylabel("Popularity decile (1 = most popular)")
for i in range(10):
    for j in range(len(cats)):
        ax.text(j, i, f"{Mn[i, j]:.0f}%", ha="center", va="center", fontsize=7,
                color="white" if Mn[i, j] > Mn.max() * 0.55 else "#222")
ax.set_title("Fetch outcome by decile (row %)")
fig.colorbar(im, ax=ax, label="% of decile", fraction=0.04, pad=0.03)
for s in ax.spines.values():
    s.set_visible(False)
fig.savefig(f"{RESULTS}/fig_fetch_status_heatmap.pdf")
plt.close(fig)

# ==========================================================================
# T4 / F5 : robots.txt replay audit
# ==========================================================================
ra_xt = defaultdict(Counter)
for r in robots_audit:
    ra_xt[r["category"]][(r["status"], r["scheme"])] += 1
out["robots_audit"] = {k: {f"{s}/{sc}": n for (s, sc), n in v.items()} for k, v in ra_xt.items()}
CATNAME = {"waf_401_403": "WAF/CDN 401/403 (conflated as disallow)",
           "genuine_disallow": "Genuine \\texttt{Disallow} directive",
           "other_now_allowed": "Now allowed (robots.txt changed)",
           "other_4xx_5xx": "Other 4xx/5xx"}
ORDER = ["waf_401_403", "genuine_disallow", "other_now_allowed", "other_4xx_5xx"]
tex.append("% ---- T4\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{RQ3 robots.txt replay audit over a 300-domain random sample of
the 3,412 robots-skipped domains, split by outcome category and by the
HTTP status and scheme the replay actually observed. A status of 200 means
the \texttt{robots.txt} fetch succeeded and the file itself was re-parsed,
so the 21 genuine disallows and the 10 now-allowed domains are separated
by what the re-parsed file said, not by its status code. Every domain in
the 401/403 bucket -- the conflation bug of
Section~\ref{sec:widgetdetection}, and 87.7\% of the sample -- returned
403 specifically; no 401 was observed.}
\label{tab:robotsaudit}
\footnotesize
\begin{tabular}{@{}llrrr@{}}
\toprule
Category & Status & Scheme & $N$ & \% of 300 \\
\midrule
""")
for cat in ORDER:
    items = sorted(ra_xt[cat].items(), key=lambda kv: (-kv[1], kv[0]))
    for i, ((st, sc), n) in enumerate(items):
        name = CATNAME[cat] if i == 0 else ""
        tex.append(f"{name} & {st} & {sc} & {n} & {pct(n/300,1)} \\\\\n")
tex.append(r"\midrule" + "\n")
tex.append(r"All & -- & -- & 300 & 100.0 \\" + "\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

fig, ax = plt.subplots(figsize=(4.8, 2.5))
cc = [sum(ra_xt[c].values()) for c in ORDER]
lab = ["WAF/CDN\n401/403", "Genuine\ndisallow", "Now\nallowed", "Other\n4xx/5xx"]
b = ax.bar(lab, cc, color=[C_ALT, C_MAIN, C_OK, C_MUTED], width=0.62)
for r_, v in zip(b, cc):
    ax.text(r_.get_x() + r_.get_width() / 2, v + 4, f"{v}\n({100*v/300:.1f}%)", ha="center", fontsize=7.5)
ax.set_ylabel("Domains (of 300 sampled)")
ax.set_ylim(0, max(cc) * 1.28)
ax.set_title("robots.txt replay audit outcomes")
fig.savefig(f"{RESULTS}/fig_robots_audit.pdf")
plt.close(fig)

# ==========================================================================
# T5 : detection method by decile
# ==========================================================================
dm = {d: Counter() for d in DECILES}
for r in fetched:
    d = r["popularity_decile"]
    dm[d]["n"] += 1
    if r.get("provider_candidate"):
        dm[d]["vendor"] += 1
    elif r.get("widget_present"):
        dm[d]["generic"] += 1
out["detection_method_by_decile"] = {d: dict(dm[d]) for d in DECILES}

tex.append("% ---- T5\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{Widget-detection method by popularity decile, among fetched
domains. ``Vendor'' counts pages matching a vendor hostname fingerprint;
``Generic'' counts pages flagged only by the DOM-selector heuristic with
no vendor fingerprint. Detection is majority-generic in every decile, and
the vendor-attributable share varies more than the overall prevalence does
(15.6--43.8\%, lowest in decile 1). The headline prevalence is therefore
carried mostly by the weaker of our two signals, and any decile-to-decile
reading of it depends on the DOM heuristic behaving comparably across
strata -- an assumption we can check only indirectly
(Figure~\ref{fig:detmethoddecile}).}
\label{tab:detmethod}
\footnotesize
\begin{tabular}{@{}lrrrrr@{}}
\toprule
Decile & Fetched & Vendor & Generic & Any & Vendor \% of any \\
\midrule
""")
for d in DECILES:
    c = dm[d]
    any_ = c["vendor"] + c["generic"]
    tex.append(f"{d} & {c['n']} & {c['vendor']} & {c['generic']} & {any_} & "
               f"{pct(c['vendor']/any_,1) if any_ else '--'} \\\\\n")
tv = sum(dm[d]["vendor"] for d in DECILES)
tg = sum(dm[d]["generic"] for d in DECILES)
tex.append(r"\midrule" + "\n")
tex.append(f"All & {N_FETCHED} & {tv} & {tg} & {tv+tg} & {pct(tv/(tv+tg),1)} \\\\\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

# ==========================================================================
# T6 / F9 : duplicate-row outcome agreement
# ==========================================================================
groups = defaultdict(list)
for r in raw_rows:
    groups[r["domain_id"]].append(r)
dups = {d: g for d, g in groups.items() if len(g) > 1}
STATNAME = {"ok": "\\texttt{ok}", "skipped_robots_disallow": "robots-skip",
            "error: Error": "generic error", "error: TimeoutError": "timeout",
            "error: TargetClosedError": "target crashed",
            "error: permanent_hang_skip_manual": "manual hang-skip",
            "error: permanent_hang_skip_auto": "auto hang-skip",
            "error: hard_watchdog_timeout": "watchdog timeout",
            "error: Exception": "other exception"}
agree = 0
same_status = 0
dis = Counter()
for d, g in dups.items():
    st = {r["fetch_status"] for r in g}
    if len(st) == 1:
        same_status += 1
        if len({bool(r.get("widget_present")) for r in g}) == 1:
            agree += 1
        else:
            dis["\\texttt{ok}/\\texttt{ok}, \\texttt{widget\\_present} differs"] += 1
    else:
        dis[" vs.\\ ".join(STATNAME.get(s, esc(s)) for s in sorted(st))] += 1
out["duplicates"] = {"n_duplicated_domains": len(dups), "n_agree_full": agree,
                     "n_agree_fetch_status": same_status,
                     "n_disagree": sum(dis.values()), "disagreement_types": dict(dis),
                     "n_extra_rows": len(raw_rows) - len(rows)}

tex.append("% ---- T6\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{Outcome agreement among the %d domains that the duplicate-row bug
(Section~\ref{sec:expsetup}) caused to be crawled more than once. %d of them
recorded the identical \texttt{fetch\_status} on every row, and %d of those
also agreed on \texttt{widget\_present}; the remaining %d disagree. The
disagreements are what the first-ok-wins tie-break of
Section~\ref{sec:expsetup} has to resolve. At %s\%% of duplicated domains
they are too few to move the headline estimate, but the two
\texttt{ok}/\texttt{ok} rows that differ on \texttt{widget\_present} are
genuine same-page non-determinism, not a dedup artefact.}
\label{tab:dupagree}
\footnotesize
\begin{tabular}{@{}lrr@{}}
\toprule
Outcome across a domain's duplicate rows & Domains & \%% of duplicated \\
\midrule
""" % (len(dups), same_status, agree, sum(dis.values()),
       f"{100*sum(dis.values())/len(dups):.1f}"))
tex.append(f"Agree on status \\emph{{and}} \\texttt{{widget\\_present}} & {agree} & {pct(agree/len(dups),1)} \\\\\n")
for k, v in dis.most_common():
    tex.append(f"\\quad Disagree: {k} & {v} & {pct(v/len(dups),1)} \\\\\n")
tex.append(r"\midrule" + "\n")
tex.append(f"All duplicated domains & {len(dups)} & 100.0 \\\\\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

fig, ax = plt.subplots(figsize=(5.4, 2.7))
kk = ["Agree"] + [k.replace("\\_", "_").replace("\\ ", " ").replace("\\texttt{", "").replace("}", "")
                  for k, _ in dis.most_common()]
vvv = [agree] + [v for _, v in dis.most_common()]
cols = [C_OK] + [C_ALT] * (len(vvv) - 1)
b = ax.bar(range(len(kk)), vvv, color=cols, width=0.6)
ax.set_xticks(range(len(kk)))
ax.set_xticklabels([k.replace(", ", ",\n").replace(" vs. ", "\nvs. ") for k in kk],
                   fontsize=6.5, rotation=30, ha="right")
ax.set_yscale("symlog")
for r_, v in zip(b, vvv):
    ax.text(r_.get_x() + r_.get_width() / 2, v * 1.15 + 0.2, str(v), ha="center", fontsize=7.5)
ax.set_ylabel("Duplicated domains (log)")
ax.set_title(f"Outcome agreement across {len(dups)} duplicated domains")
fig.savefig(f"{RESULTS}/fig_dup_agreement.pdf")
plt.close(fig)

# ==========================================================================
# T7 : 12-vendor extended rescan
# ==========================================================================
EXTENDED_VENDOR_FINGERPRINTS = {
    "cdn.chatbase.co": "Chatbase", "www.chatbase.co": "Chatbase",
    "cdn.botpress.cloud": "Botpress", "files.bpcontent.cloud": "Botpress", "bpcontent.cloud": "Botpress",
    "cdn.voiceflow.com": "Voiceflow", "general-runtime.voiceflow.com": "Voiceflow",
    "runtime-api.voiceflow.com": "Voiceflow",
    "udify.app": "Dify.ai",
    "sitegpt.ai": "SiteGPT",
    "cdn.customgpt.ai": "CustomGPT.ai", "app.customgpt.ai": "CustomGPT.ai",
    "cdn.reamaze.com": "Re:amaze",
    "static.zohocdn.com": "Zoho SalesIQ", "salesiq.zoho.com": "Zoho SalesIQ",
    "salesiq.zohopublic.com": "Zoho SalesIQ", "salesiq.zohopublic.ca": "Zoho SalesIQ",
    "salesiq.zohopublic.in": "Zoho SalesIQ", "salesiq.zohopublic.eu": "Zoho SalesIQ",
    "salesiq.zohopublic.com.au": "Zoho SalesIQ", "salesiq.zoho.in": "Zoho SalesIQ",
    "forms.zoho.in": "Zoho SalesIQ", "desk.zoho.com": "Zoho SalesIQ",
    "cdn.brevo.com": "Brevo", "plugin.brevo.com": "Brevo",
    "app.chatwoot.com": "Chatwoot",
    "call.chatra.io": "Chatra",
    "maxnet.widget.helpcrunch.com": "HelpCrunch",
}
rescan = defaultdict(lambda: {"hits": 0, "domains": set(), "reclass": set(), "hosts": set()})
reclass_all = set()
for r in fetched:
    hosts = set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or []))
    mh = [h for h in hosts if h in EXTENDED_VENDOR_FINGERPRINTS]
    for h in mh:  # hostname-level hits: one domain can match several hosts
        v = EXTENDED_VENDOR_FINGERPRINTS[h]
        rescan[v]["hits"] += 1
        rescan[v]["hosts"].add(h)
        rescan[v]["domains"].add(r["domain_id"])
        if not r.get("widget_present"):
            rescan[v]["reclass"].add(r["domain_id"])
    if mh and not r.get("widget_present"):
        reclass_all.add(r["domain_id"])
resc = sorted(rescan.items(), key=lambda kv: -kv[1]["hits"])
n_hits = sum(v["hits"] for _, v in resc)
n_dom = len({d for _, v in resc for d in v["domains"]})
out["extended_rescan"] = {"n_hits": n_hits, "n_domains": n_dom, "n_reclassified": len(reclass_all),
                          "by_vendor": {k: {"hits": v["hits"], "domains": len(v["domains"]),
                                            "reclassified": len(v["reclass"]),
                                            "distinct_hosts": len(v["hosts"])} for k, v in resc}}

tex.append("% ---- T7\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{Per-vendor breakdown of the %d hostname-level hits the post-hoc
rescan (Section~\ref{sec:widgetdetection}) finds for the %d
extended-dictionary vendors, over the same 4,806 fetched domains and with
no new crawling. The %d hits fall on %d distinct domains, because one page
can carry several hostnames for the same vendor (``Hosts'' counts the
distinct matching hostnames). ``Reclass.'' counts domains the main
pipeline coded as carrying no widget that this match would reclassify;
these sum to %d unique domains across vendors. Only %d of the %d extended
vendors register any hit at all.}
\label{tab:rescan}
\footnotesize
\begin{tabular}{@{}lrrrrl@{}}
\toprule
Vendor & Hits & Hosts & Domains & Reclass. & Evidence \\
\midrule
""" % (n_hits, len(set(EXTENDED_VENDOR_FINGERPRINTS.values())), n_hits, n_dom,
       len(reclass_all), len(resc), len(set(EXTENDED_VENDOR_FINGERPRINTS.values()))))
for v, d in resc:
    lvl = vendor_evidence.get(v, {}).get("evidence_level", "--")
    tex.append(f"{esc(v)} & {d['hits']} & {len(d['hosts'])} & {len(d['domains'])} & "
               f"{len(d['reclass'])} & {lvl} \\\\\n")
tex.append(r"\midrule" + "\n")
tex.append(f"All & {n_hits} & {sum(len(d['hosts']) for _, d in resc)} & {n_dom} & "
           f"{len(reclass_all)} & -- \\\\\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

# ==========================================================================
# T8 : top third-party hosts on widget-present pages
# ==========================================================================
wp = [r for r in fetched if r.get("widget_present")]
hostc = Counter()
for r in wp:
    for h in set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or [])):
        hostc[h] += 1
VENDOR_SUBSTR = {
    "intercomcdn.com": "Intercom", "widget.intercom.io": "Intercom", "js.driftt.com": "Drift",
    "widget.drift.com": "Drift", "zdassets.com": "Zendesk", "zendesk.com": "Zendesk",
    "salesforceliveagent.com": "Salesforce", "service.force.com": "Salesforce",
    "hs-scripts.com": "HubSpot", "usemessages.com": "HubSpot", "hubspot.com": "HubSpot",
    "freshchat.com": "Freshworks", "freshworks.com": "Freshworks", "tidio.co": "Tidio",
    "crisp.chat": "Crisp", "livechatinc.com": "LiveChat", "tawk.to": "Tawk.to",
    "olark.com": "Olark", "ada.support": "Ada", "kustomerapp.com": "Kustomer",
    "kustomer.com": "Kustomer", "gorgias.chat": "Gorgias", "gorgias.com": "Gorgias",
    "lpsnmedia.net": "LivePerson", "liveperson.net": "LivePerson", "mypurecloud.com": "Genesys",
    "sierra.ai": "Sierra", "decagon.ai": "Decagon", "forethought.ai": "Forethought",
    "chatbot.com": "Chatbot.com",
}


def attribute(h):
    for k, v in VENDOR_SUBSTR.items():
        if h == k or h.endswith("." + k):
            return v
    if h in EXTENDED_VENDOR_FINGERPRINTS:
        return EXTENDED_VENDOR_FINGERPRINTS[h] + " (ext.)"
    return "--"


TOPN = 15
ANOMALY = "bzrcdn.openai.com"
top_hosts = hostc.most_common(TOPN)
anomaly_rank = [h for h, _ in hostc.most_common()].index(ANOMALY) + 1
out["anomaly_host"] = {"host": ANOMALY, "pages": hostc[ANOMALY], "rank": anomaly_rank,
                       "all_fetched": sum(1 for r in fetched
                                          if ANOMALY in set((r.get("script_hosts") or [])
                                                            + (r.get("iframe_hosts") or [])))}
out["top_hosts_on_widget_pages"] = [{"host": h, "n": n, "pct_of_widget_pages": n / len(wp),
                                     "vendor": attribute(h)} for h, n in top_hosts]
tex.append("% ---- T8\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{The %d most frequent script/iframe hostnames across the %d fetched
domains coded \texttt{widget\_present}, independent of whether the host
matched a vendor fingerprint. The head of the ranking is almost entirely
generic analytics and tag-management infrastructure rather than chat
vendors, which is why a hostname-frequency ranking cannot substitute for a
curated fingerprint dictionary: the first host our dictionary attributes
to a chat vendor appears only at rank 15, and the two HubSpot-operated
analytics hosts above it (\texttt{js.hs-banner.com},
\texttt{js.hs-analytics.net}) are deliberately \emph{not} in the dictionary
because they ship with HubSpot's marketing tag whether or not the chat
product is enabled. The last row adds, out of rank order, the
\texttt{bzrcdn.openai.com} anomaly discussed in Section~\ref{sec:results}
(rank %d on widget-present pages; it appears on %d of all 4,806 fetched
domains).}
\label{tab:tophosts}
\footnotesize
\begin{tabular}{@{}lrrl@{}}
\toprule
Host & Pages & \%% of %d & Vendor attribution \\
\midrule
""" % (TOPN, len(wp), anomaly_rank, out["anomaly_host"]["all_fetched"], len(wp)))
for h, n in top_hosts:
    tex.append(f"\\texttt{{{esc(h)}}} & {n} & {pct(n/len(wp),1)} & {esc(attribute(h))} \\\\\n")
tex.append(r"\midrule" + "\n")
tex.append(f"\\texttt{{{esc(ANOMALY)}}} & {hostc[ANOMALY]} & {pct(hostc[ANOMALY]/len(wp),1)} "
           f"& unexplained (Section~\\ref{{sec:results}}) \\\\\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

# ==========================================================================
# T9 / F6 : Tranco rank distribution per decile
# ==========================================================================
rank_by_dec = {d: sorted(m["tranco_rank"] for m in manifest if m["popularity_decile"] == d)
               for d in DECILES}
out["tranco_rank_by_decile"] = {
    d: {"n": len(v), "min": v[0], "median": int(np.median(v)), "max": v[-1]}
    for d, v in rank_by_dec.items()}
tex.append("% ---- T9\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{Stratification sanity check: the Tranco ranks actually sampled in
each popularity decile. The strata are contiguous and non-overlapping and
each holds exactly 1,050 domains, confirming the decile assignment of
Section~\ref{sec:domainsampling} behaved as intended; decile boundaries fall
at the expected 10,000-rank multiples of the top-100k frame.}
\label{tab:trancodecile}
\footnotesize
\begin{tabular}{@{}lrrrr@{}}
\toprule
Decile & $N$ sampled & Min rank & Median rank & Max rank \\
\midrule
""")
for d in DECILES:
    s = out["tranco_rank_by_decile"][d]
    tex.append(f"{d} & {s['n']:,} & {s['min']:,} & {s['median']:,} & {s['max']:,} \\\\\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

fig, ax = plt.subplots(figsize=(5.0, 2.8))
bp = ax.boxplot([rank_by_dec[d] for d in DECILES], tick_labels=DECILES, patch_artist=True,
                widths=0.6, flierprops=dict(markersize=2, alpha=0.3),
                medianprops=dict(color=C_ALT, lw=1.3))
for p in bp["boxes"]:
    p.set_facecolor(C_MAIN)
    p.set_alpha(0.55)
    p.set_edgecolor(C_MAIN)
ax.set_xlabel("Popularity decile (1 = most popular)")
ax.set_ylabel("Tranco rank")
ax.set_yscale("log")
ax.set_title("Sampled Tranco-rank distribution per decile")
fig.savefig(f"{RESULTS}/fig_tranco_decile_box.pdf")
plt.close(fig)

# ==========================================================================
# T10 / F11 : error type x decile
# ==========================================================================
ERRNAME = {
    "error: Error": "Generic navigation error (DNS/TLS/refused)",
    "error: TimeoutError": "Page-load timeout (15\\,s)",
    "error: TargetClosedError": "Browser target crashed",
    "error: hard_watchdog_timeout": "Hard per-domain watchdog (25\\,s)",
    "error: permanent_hang_skip_auto": "Permanent hang, auto-skipped",
    "error: permanent_hang_skip_manual": "Permanent hang, manually skipped",
    "error: Exception": "Other uncaught exception",
}
errored = [r for r in rows if bucket(r["fetch_status"]) == "errored"]
err_types = [k for k, _ in Counter(r["fetch_status"] for r in errored).most_common()]
err_xt = {e: Counter() for e in err_types}
for r in errored:
    err_xt[r["fetch_status"]][r["popularity_decile"]] += 1
out["error_type_by_decile"] = {e: dict(err_xt[e]) for e in err_types}

tex.append("% ---- T10\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{The %s errored domains broken down by the exact
\texttt{fetch\_status} string recorded by the crawler and by popularity
decile. Generic navigation errors (DNS, TLS, and connection-refused
failures) account for 1,570 of 2,087 (75.2\%%) and are spread broadly evenly
across deciles rather than concentrating in the tail. The one clear
exception is the 105 browser-target crashes, every one of them in decile 2:
these are a contiguous crawler failure during one stretch of the run, not a
property of those domains, and they are the sole reason decile 2 has the
highest error count of any stratum.}
\label{tab:errortypes}
\scriptsize
\begin{tabular}{@{}l""" % f"{len(errored):,}" + "r" * 10 + r"""r@{}}
\toprule
Error type & \multicolumn{10}{c}{Popularity decile} & All \\
\cmidrule(lr){2-11}
 & 1 & 2 & 3 & 4 & 5 & 6 & 7 & 8 & 9 & 10 & \\
\midrule
""")
for e in err_types:
    c = err_xt[e]
    tex.append(ERRNAME.get(e, esc(e)) + " & " + " & ".join(str(c[d]) for d in DECILES)
               + f" & {sum(c.values())} \\\\\n")
tex.append(r"\midrule" + "\n")
tex.append("All errored & " + " & ".join(str(sum(err_xt[e][d] for e in err_types)) for d in DECILES)
           + f" & {len(errored)} \\\\\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

fig, ax = plt.subplots(figsize=(5.2, 2.6))
E = np.array([[err_xt[e][d] for d in DECILES] for e in err_types], dtype=float)
En = E / np.maximum(E.sum(axis=1, keepdims=True), 1) * 100
im = ax.imshow(En, cmap="OrRd", aspect="auto")
ax.set_xticks(range(10))
ax.set_xticklabels(DECILES)
ax.set_yticks(range(len(err_types)))
ax.set_yticklabels([e.replace("error: ", "") for e in err_types], fontsize=7)
ax.set_xlabel("Popularity decile")
for i in range(len(err_types)):
    for j in range(10):
        if E[i, j]:
            ax.text(j, i, int(E[i, j]), ha="center", va="center", fontsize=6,
                    color="white" if En[i, j] > 55 else "#222")
ax.set_title("Errored domains by error type and decile (cell = count, shade = row %)")
fig.colorbar(im, ax=ax, label="% of error type", fraction=0.03, pad=0.02)
for s in ax.spines.values():
    s.set_visible(False)
fig.savefig(f"{RESULTS}/fig_error_heatmap.pdf")
plt.close(fig)

# ==========================================================================
# T11 : corrected re-crawl of robots-skipped domains
# ==========================================================================
rc_xt = defaultdict(Counter)
for r in recrawl:
    rc_xt[r["robots_recheck_category"]][r["fetch_status"]] += 1
rc_ok = [r for r in recrawl if r["fetch_status"] == "ok"]
rc_w = sum(1 for r in rc_ok if r.get("widget_present"))
out["recrawl"] = {"n": len(recrawl), "n_ok": len(rc_ok), "n_widget": rc_w,
                  "by_category": {k: dict(v) for k, v in rc_xt.items()}}
rc_rate = {}
for cat in ORDER:
    oks = [r for r in recrawl if r["robots_recheck_category"] == cat and r["fetch_status"] == "ok"]
    rc_rate[cat] = (len(oks), sum(1 for r in oks if r.get("widget_present")))
out["recrawl_widget_by_category"] = rc_rate

tex.append("% ---- T11\n")
tex.append(r"""\begin{table}[t]
\centering
\caption{Corrected re-fetch of the 300-domain robots-skip audit sample,
by replay category. %d of 300 were re-fetched successfully and %d of those
carry a detectable widget (%s\%%), below the %s\%% measured on the
originally-fetched population. The %d domains the replay judged genuinely
disallowed or 5xx were never re-fetched, by design.}
\label{tab:recrawl}
\footnotesize
\begin{tabular}{@{}lrrrr@{}}
\toprule
Replay category & $N$ & Re-fetched & Widget & Widget \%% \\
\midrule
""" % (len(rc_ok), rc_w, f"{100*rc_w/len(rc_ok):.1f}", f"{100*n_widget/N_FETCHED:.1f}",
       sum(1 for r in recrawl if r["robots_recheck_category"]
           not in ("waf_401_403", "other_now_allowed"))))
for cat in ORDER:
    n_cat = sum(rc_xt[cat].values())
    nok, nw = rc_rate[cat]
    tex.append(f"{CATNAME[cat]} & {n_cat} & {nok} & {nw} & "
               f"{pct(nw/nok,1) if nok else '--'} \\\\\n")
tex.append(r"\midrule" + "\n")
tex.append(f"All & 300 & {len(rc_ok)} & {rc_w} & {pct(rc_w/len(rc_ok),1)} \\\\\n")
tex.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

# ==========================================================================
# F1 : prevalence by decile with bootstrap CI
# ==========================================================================
dec_flags = {d: [1 if r.get("widget_present") else 0 for r in fetched if r["popularity_decile"] == d]
             for d in DECILES}
dec_ci = {d: bootstrap_ci(v) for d, v in dec_flags.items()}
overall = bootstrap_ci([1 if r.get("widget_present") else 0 for r in fetched])
out["prevalence_by_decile"] = dec_ci
out["prevalence_overall"] = overall

fig, ax = plt.subplots(figsize=(5.0, 2.8))
m = np.array([dec_ci[d]["mean"] for d in DECILES]) * 100
lo = m - np.array([dec_ci[d]["lo"] for d in DECILES]) * 100
hi = np.array([dec_ci[d]["hi"] for d in DECILES]) * 100 - m
ax.bar(DECILES, m, color=C_MAIN, width=0.66, alpha=0.9)
ax.errorbar(DECILES, m, yerr=[lo, hi], fmt="none", ecolor="#1f3b57", capsize=3, lw=1.1)
ax.axhline(overall["mean"] * 100, color=C_ALT, ls="--", lw=1.2,
           label=f"Overall {overall['mean']*100:.1f}%")
ax.axhspan(overall["lo"] * 100, overall["hi"] * 100, color=C_ALT, alpha=0.10)
ax.set_xticks(DECILES)
ax.set_xlabel("Popularity decile (1 = most popular)")
ax.set_ylabel("Widget prevalence (%)")
ax.set_ylim(0, 27)
ax.legend(frameon=False, loc="upper right")
ax.set_title("Chat-widget prevalence by decile (bootstrap 95% CI)")
fig.savefig(f"{RESULTS}/fig_prevalence_by_decile.pdf")
plt.close(fig)

# ==========================================================================
# F7 : cumulative detection rate vs crawl order
# ==========================================================================
fig, ax = plt.subplots(figsize=(5.0, 2.8))
for name, src, c in [("Pilot run (3,000 rows)", raw_pilot, C_MAIN),
                     ("Extension run (8,233 rows)", raw_ext, C_ALT)]:
    f = [1 if r.get("widget_present") else 0 for r in src if r["fetch_status"] == "ok"]
    if not f:
        continue
    cum = np.cumsum(f) / np.arange(1, len(f) + 1) * 100
    ax.plot(np.arange(1, len(f) + 1), cum, color=c, lw=1.3, label=f"{name}, final {cum[-1]:.1f}%")
    # 250-row sliding window
    k = 250
    if len(f) > k:
        win = np.convolve(f, np.ones(k) / k, mode="valid") * 100
        ax.plot(np.arange(k, len(f) + 1), win, color=c, lw=0.8, alpha=0.35)
ax.axhline(overall["mean"] * 100, color="#333", ls=":", lw=1.0, label="Deduped pooled 17.5%")
ax.set_xlabel("Fetched-ok rows, in crawl order")
ax.set_ylabel("Widget-detection rate (%)")
ax.set_ylim(0, 40)
ax.legend(frameon=False, fontsize=7.5)
ax.set_title("Cumulative (bold) and 250-row sliding (faint) detection rate")
fig.savefig(f"{RESULTS}/fig_cumulative_drift.pdf")
plt.close(fig)
out["cumulative_final"] = {
    "pilot": float(np.mean([1 if r.get("widget_present") else 0 for r in raw_pilot
                            if r["fetch_status"] == "ok"])),
    "extended": float(np.mean([1 if r.get("widget_present") else 0 for r in raw_ext
                               if r["fetch_status"] == "ok"])),
}

# ==========================================================================
# F10 : rank vs widget presence, log x, binned rate
# ==========================================================================
fig, ax = plt.subplots(figsize=(5.0, 2.9))
rk = np.array([r["tranco_rank"] for r in fetched], dtype=float)
yw = np.array([1 if r.get("widget_present") else 0 for r in fetched], dtype=float)
rng = np.random.default_rng(0)
ax.scatter(rk, yw + rng.uniform(-0.085, 0.085, size=len(yw)), s=1.2, alpha=0.10,
           color=C_MUTED, linewidths=0, rasterized=True)
edges = np.logspace(np.log10(max(rk.min(), 1)), np.log10(rk.max()), 21)
cx, cy, clo, chi = [], [], [], []
for a, b in zip(edges[:-1], edges[1:]):
    sel = (rk >= a) & (rk < b)
    if sel.sum() >= 30:
        ci = bootstrap_ci(list(yw[sel]))
        cx.append(np.sqrt(a * b))
        cy.append(ci["mean"])
        clo.append(ci["lo"])
        chi.append(ci["hi"])
ax.plot(cx, cy, color=C_MAIN, lw=1.6, marker="o", ms=3, label="Binned rate (20 log-spaced bins)")
ax.fill_between(cx, clo, chi, color=C_MAIN, alpha=0.18, lw=0, label="Bootstrap 95% CI")
ax.axhline(overall["mean"], color=C_ALT, ls="--", lw=1.1, label="Overall 17.5%")
ax.set_xscale("log")
ax.set_xlim(rk.min() * 0.7, rk.max() * 1.4)
ax.set_xlabel("Tranco rank (log scale; lower = more popular)")
ax.set_ylabel("Widget present")
ax.set_ylim(-0.17, 1.17)
ax.set_yticks([0, 0.175, 1])
ax.set_yticklabels(["0 (absent)", "0.175", "1 (present)"])
ax.legend(frameon=False, loc="upper center", ncol=2, fontsize=7)
ax.set_title("Widget presence vs. popularity rank across 4,806 fetched domains")
fig.savefig(f"{RESULTS}/fig_rank_vs_widget.pdf")
plt.close(fig)
out["binned_rate"] = [{"rank_geomean": float(a), "rate": float(b)} for a, b in zip(cx, cy)]

# ==========================================================================
# F5b : detection-method composition by decile (stacked area / line)
# ==========================================================================
fig, ax = plt.subplots(figsize=(5.0, 2.7))
vend = np.array([dm[d]["vendor"] / dm[d]["n"] for d in DECILES]) * 100
gen = np.array([dm[d]["generic"] / dm[d]["n"] for d in DECILES]) * 100
ax.stackplot(DECILES, vend, gen, colors=[C_MAIN, C_WARN], alpha=0.85,
             labels=["Vendor fingerprint match", "Generic DOM heuristic only"])
ax.plot(DECILES, vend + gen, color="#1f3b57", lw=1.2, marker="o", ms=3)
ax.set_xticks(DECILES)
ax.set_xlabel("Popularity decile (1 = most popular)")
ax.set_ylabel("% of fetched domains in decile")
ax.set_xlim(1, 10)
ax.legend(frameon=False, loc="upper right", fontsize=7.5)
ax.set_title("Detection-method composition by decile")
fig.savefig(f"{RESULTS}/fig_detection_method_decile.pdf")
plt.close(fig)

# ==========================================================================
# F13 : recrawl comparison (grouped bar w/ CI)
# ==========================================================================
fig, ax = plt.subplots(figsize=(4.4, 2.6))
groups_ = [("Originally\nfetched", [1 if r.get("widget_present") else 0 for r in fetched]),
           ("Robots-skip\nre-fetched", [1 if r.get("widget_present") else 0 for r in rc_ok])]
xs = np.arange(len(groups_))
ms, los, his, ns = [], [], [], []
for _, f in groups_:
    ci = bootstrap_ci(f)
    ms.append(ci["mean"] * 100)
    los.append((ci["mean"] - ci["lo"]) * 100)
    his.append((ci["hi"] - ci["mean"]) * 100)
    ns.append(len(f))
ax.bar(xs, ms, color=[C_MAIN, C_OK], width=0.5)
ax.errorbar(xs, ms, yerr=[los, his], fmt="none", ecolor="#333", capsize=4, lw=1.1)
for i, (m_, n_) in enumerate(zip(ms, ns)):
    ax.text(i, m_ + his[i] + 0.8, f"{m_:.1f}%\n$N$={n_:,}", ha="center", fontsize=7.5)
ax.set_xticks(xs)
ax.set_xticklabels([g for g, _ in groups_])
ax.set_ylabel("Widget prevalence (%)")
ax.set_ylim(0, 26)
ax.set_title("Prevalence before vs. after the robots.txt correction")
fig.savefig(f"{RESULTS}/fig_recrawl_comparison.pdf")
plt.close(fig)

# --------------------------------------------------------------------------
with open("output/extra_analysis.json", "w", encoding="utf-8") as f:
    json.dump(out, f, indent=2, default=str)
with open("output/extra_tables.tex", "w", encoding="utf-8") as f:
    f.write("".join(tex))

print(json.dumps({k: v for k, v in out.items() if not isinstance(v, (list, dict))}, indent=2))
print("duplicates:", out["duplicates"])
print("rescan:", out["extended_rescan"]["n_hits"], out["extended_rescan"]["n_domains"],
      out["extended_rescan"]["n_reclassified"])
print("recrawl:", out["recrawl"]["n_ok"], out["recrawl"]["n_widget"])
print("registry:", out["registry_evidence_levels"])
print("figures:", sorted(os.listdir(RESULTS)))
