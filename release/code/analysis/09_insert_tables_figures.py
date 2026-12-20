"""Splice the generated tables (output/extra_tables.tex) and the figure
floats into writeup/webllmassist.tex at three anchor points in the Results
section. Idempotent: re-running strips the previously inserted block
first, so the writeup can be regenerated after 08_generate_extra_figures.py
is re-run.
"""
import re

TEX = "writeup/webllmassist.tex"
GEN = "output/extra_tables.tex"

BEGIN = "%%%% BEGIN AUTOGEN BLOCK {name} -- 09_insert_tables_figures.py\n"
END = "%%%% END AUTOGEN BLOCK {name}\n"

# --- load generated tables, keyed by \label ------------------------------
gen = open(GEN, encoding="utf-8").read()
tables = {}
for chunk in re.split(r"(?m)^% ---- T\d+\n", gen):
    if not chunk.strip():
        continue
    lab = re.search(r"\\label\{(tab:[^}]+)\}", chunk).group(1)
    tables[lab] = chunk.strip() + "\n"

# tables too wide for one ACM sigconf column -> full-width table*
WIDE = {"tab:vendorfull", "tab:evidencedist", "tab:robotsaudit", "tab:tophosts",
        "tab:dupagree", "tab:errortypes", "tab:recrawl", "tab:rescan"}
for lab in WIDE:
    tables[lab] = (tables[lab].replace(r"\begin{table}[t]", r"\begin{table*}[t]")
                              .replace(r"\end{table}", r"\end{table*}"))


def fig(path, label, caption, star=False):
    env = "figure*" if star else "figure"
    return (f"\\begin{{{env}}}[t]\n\\centering\n"
            f"\\includegraphics[width=\\linewidth]{{../results/{path}}}\n"
            f"\\caption{{{caption}}}\n\\label{{{label}}}\n\\end{{{env}}}\n")


# =========================================================================
# BLOCK A -- sampling frame, denominators, and the detection signal itself
# =========================================================================
A = r"""
\subsection{What the denominator is made of}
\label{sec:denominators}

The 17.5\% headline rests on a denominator that only 45.8\% of the
sampled frame ever reached, so we report the full outcome breakdown
rather than the fetched subset alone.
Table~\ref{tab:fetchxdecile} cross-tabulates every one of the 10,500
sampled domains by fetch outcome and popularity decile, and
Figure~\ref{fig:fetchheat} shows the same matrix row-normalised. The
fetch-success rate is broadly stable across deciles (36.8--50.4\%), but
its \emph{composition} is not: robots-skips rise from 28.5\% of decile 1
to 40.3\% of decile 9 while errors fall from 21.1\% of decile 1 to
15.1--17.5\% in deciles 8--9, so the
reason a domain is missing from the denominator shifts systematically with
popularity even though the overall rate of being missing does not.

""" + tables["tab:fetchxdecile"] + r"""
""" + fig("fig_fetch_status_heatmap.pdf", "fig:fetchheat",
          r"""Fetch outcome by popularity decile, row-normalised
(the counts behind it are in Table~\ref{tab:fetchxdecile}). Decile 10's
``no outcome'' band is the 195-domain truncation of
Table~\ref{tab:prevalence} (18.6\% of that stratum); no other
decile has one.""") + r"""
Table~\ref{tab:trancodecile} and Figure~\ref{fig:trancobox} confirm the
stratification itself behaved as designed: the ten strata are contiguous,
non-overlapping, equally sized, and break at the expected 10,000-rank
multiples of the top-100k frame, so the flat prevalence gradient of
Table~\ref{tab:decile} is not an artefact of a mis-specified sampling
frame.

""" + tables["tab:trancodecile"] + r"""
""" + fig("fig_tranco_decile_box.pdf", "fig:trancobox",
          r"""Distribution of sampled Tranco ranks within each
popularity decile (log scale). The strata tile the top-100k frame without
gaps or overlap, as Table~\ref{tab:trancodecile} reports numerically.""") + r"""
Table~\ref{tab:errortypes} breaks the 2,087 errored domains down by the
exact \texttt{fetch\_status} string the crawler recorded, cross-tabbed
with decile, and Figure~\ref{fig:errorheat} shows the same matrix. Two
things are visible that a single ``errored'' row cannot show. Generic
navigation failures (DNS, TLS, connection refused) are 1,570 of 2,087
(75.2\%) and are spread evenly across strata, which is the expected
background attrition of any top-100k crawl. The 105 browser-target
crashes, however, are \emph{all} in decile 2 --- a contiguous crawler
failure during one stretch of the run, not a property of those domains,
and the sole reason decile 2 carries the highest error count of any
stratum. We report it as a crawler artefact rather than a finding.

""" + tables["tab:errortypes"] + r"""
""" + fig("fig_error_heatmap.pdf", "fig:errorheat",
          r"""Errored domains by exact error string and popularity
decile (cell labels are counts, shading is the row percentage). The
single dark cell is the 105-domain browser-crash burst confined to
decile 2, discussed in Section~\ref{sec:denominators}.""", star=True) + r"""
\textbf{Which signal is actually carrying the prevalence estimate.}
Table~\ref{tab:detmethod} and Figure~\ref{fig:detmethoddecile} split each
decile's detections into vendor-fingerprint matches and generic
DOM-selector matches. Detection is majority-generic in every decile: only
278 of 839 detections (33.1\%) carry a vendor fingerprint, and that share
swings between 15.6\% (decile 1) and 43.8\% (decile 2) --- a wider
relative spread than the prevalence estimate itself shows. The headline
number is therefore carried mostly by the weaker of our two signals, and
decile 1 in particular is an outlier: its most-popular sites are the
likeliest in the sample to ship a bespoke or self-hosted assistant that
no vendor dictionary can name. This is a limit on how finely
Table~\ref{tab:decile} should be read, not a correction to it.

""" + tables["tab:detmethod"] + r"""
""" + fig("fig_detection_method_decile.pdf", "fig:detmethoddecile",
          r"""Detection-method composition by decile: the generic
DOM heuristic (upper band) contributes the majority of detections in
every stratum. Counts are in Table~\ref{tab:detmethod}.""") + r"""
Figure~\ref{fig:prevdecile} plots the decile estimates of
Table~\ref{tab:decile} with their bootstrap intervals against the pooled
rate, and Figure~\ref{fig:rankwidget} replaces the decile binning with
the continuous rank axis. Neither shows a monotone popularity gradient.
The one bin that departs visibly from the pooled rate is the most popular
one, and it departs in both directions depending on where its boundary is
drawn --- 5.9\% in the lowest-rank log bin against 31.2\% in the next ---
which is a small-$n$ effect at the head of a log-spaced axis rather than
a trend.

""" + fig("fig_prevalence_by_decile.pdf", "fig:prevdecile",
          r"""Chat-widget prevalence by popularity decile with
bootstrap 95\% confidence intervals (the values tabulated in
Table~\ref{tab:decile}); the dashed line and shaded band are the pooled
17.5\% estimate and its interval.""") + r"""
""" + fig("fig_rank_vs_widget.pdf", "fig:rankwidget",
          r"""Widget presence against Tranco rank on a continuous
log axis across all 4,806 fetched domains. Grey points are individual
domains (jittered); the line is the rate in 20 log-spaced bins with a
bootstrap 95\% band. Bins with fewer than 30 domains are omitted.""") + r"""
"""

# =========================================================================
# BLOCK B -- the robots.txt correction, in table form
# =========================================================================
B = r"""
Table~\ref{tab:robotsaudit} and Figure~\ref{fig:robotsaudit} give the
replay audit's full breakdown, split by the HTTP status and scheme the
replay actually observed rather than by the four summary categories
alone. The split is informative in one respect the prose above cannot
convey: every domain in the 401/403 bucket returned 403 specifically and
none returned 401, so the conflation is entirely a
forbidden-not-unauthorized one, and 7 of the 21 genuine disallows were
served over plain HTTP.

""" + tables["tab:robotsaudit"] + r"""
""" + fig("fig_robots_audit.pdf", "fig:robotsaudit",
          r"""Outcome of the 300-domain robots.txt replay audit.
Nearly 88\% of skips were WAF/CDN 403 responses misread as a disallow
directive; only 7\% were genuine. Table~\ref{tab:robotsaudit} splits
these by status code and scheme.""") + r"""
Table~\ref{tab:recrawl} reports the corrected re-fetch by replay
category, and Figure~\ref{fig:recrawlcmp} places its widget rate beside
the originally-fetched population's. The deficit is not concentrated in
one category: the WAF-conflated domains, which supply 256 of the 266
successful re-fetches, come in at 14.5\%, close to the 14.3\% pooled
figure. Note that the recheck re-categorised one domain between the
replay pass and the re-fetch pass (262 rather than 263 WAF-conflated, 11
rather than 10 already-allowed); this does not change the 273 judged
fetchable or any rate reported here.

""" + tables["tab:recrawl"] + r"""
""" + fig("fig_recrawl_comparison.pdf", "fig:recrawlcmp",
          r"""Widget prevalence among originally-fetched domains
against the robots-skipped domains recovered by the corrected check, with
bootstrap 95\% intervals. The recovered population's point estimate is
lower, not higher; the intervals overlap.""") + r"""
"""

# =========================================================================
# BLOCK C -- vendor detail, the hostname picture, and run integrity
# =========================================================================
C = r"""
Table~\ref{tab:tophosts} sets the \texttt{bzrcdn.openai.com} figure in
context by ranking every script and iframe hostname seen on a
widget-present page. The ranking is dominated by analytics and
tag-management infrastructure; no host our fingerprint dictionary
attributes to a chat vendor appears before rank 15. This is the empirical
case for a curated dictionary over a frequency-threshold heuristic: a
rule that flagged frequent third-party hosts would recover tag managers
and consent banners long before it recovered a single chat widget.

""" + tables["tab:tophosts"] + r"""
\subsection{Vendor detail and registry coverage}
\label{sec:vendordetail}

Table~\ref{tab:vendorfull} gives the per-vendor detail behind
Table~\ref{tab:vendors} --- each detected vendor's absolute count, its
share of the 4,806 fetched domains, and its share of the 839 detections
--- and Figure~\ref{fig:vendorrank} plots the ranking. The distribution is
severely head-heavy: HubSpot alone is 143 of the 278 fingerprinted
detections (51.4\%), and the bottom five vendors together account for 14.
Any statement about ``the vendor mix'' in this sample is therefore
substantially a statement about HubSpot.

""" + tables["tab:vendorfull"] + r"""
""" + fig("fig_vendor_ranking.pdf", "fig:vendorrank",
          r"""Hit-count ranking of the 13 detected vendors,
coloured by disclosure evidence level. Counts are tabulated in
Table~\ref{tab:vendorfull}.""") + r"""
Table~\ref{tab:evidencedist} reports evidence level across the full
32-vendor registry rather than the original 20, and
Figure~\ref{fig:evidencedist} shows the same distribution. 17 of 32
vendors reach Level A and 14 sit at Level C; the single Level F rating
(Chatra) is the counterexample that breaks the unqualified ``every vendor
discloses at least Level C'' reading discussed above. Only 13 of the 32
registered any detection at all, so 19 registry entries contribute
evidence-level coverage without contributing a single site to the
prevalence estimate.

""" + tables["tab:evidencedist"] + r"""
""" + fig("fig_evidence_distribution.pdf", "fig:evidencedist",
          r"""Disclosure evidence level across the full 32-vendor
registry (counts shown on the ring). Table~\ref{tab:evidencedist} adds how
many vendors at each level were actually detected.""") + r"""
Figure~\ref{fig:vendorstack} and Figure~\ref{fig:vendorradar} show why the
two facts in Table~\ref{tab:vendorfull} should be read together rather
than separately. Deployment share and disclosure strength are close to
orthogonal in this sample: the Level A vendors include both the largest
(HubSpot, 143 sites) and the smallest (Ada and Salesforce, 2 sites each),
while the Level C vendors cluster in the middle of the ranking. A reader
who weighted evidence levels by deployment would get a materially
different picture of the landscape than one who counted vendors, which is
the reason we report both.

""" + fig("fig_vendor_evidence_stack.pdf", "fig:vendorstack",
          r"""Detected vendors by hit count (log scale), coloured by
disclosure evidence level. The two levels interleave across the whole
range rather than separating.""") + r"""
""" + fig("fig_vendor_radar.pdf", "fig:vendorradar",
          r"""The 13 detected vendors on three normalised axes:
linear hit-count share, log hit-count share, and disclosure level
(A${=}$1, C${=}$0.5). The disclosure trace is near-maximal almost
everywhere the deployment traces are near-zero.""") + r"""
Table~\ref{tab:rescan} gives the per-vendor detail of the extended rescan
summarised in Section~\ref{sec:widgetdetection}: the 39 hostname-level
hits concentrate in Zoho SalesIQ (21 hits, but only 10 domains, because
that vendor ships many regional hostnames), and only 8 of the 12 extended
vendors register any hit at all.

""" + tables["tab:rescan"] + r"""
\subsection{Run integrity}
\label{sec:runintegrity}

Table~\ref{tab:dupagree} resolves the duplicate-row disclosure of
Section~\ref{sec:expsetup} into a full agreement breakdown, plotted in
Figure~\ref{fig:dupagree}. 903 of the 928 duplicated domains recorded an
identical \texttt{fetch\_status} on both passes and 901 also agreed on
\texttt{widget\_present}; the 27 disagreements are dominated by
error-type churn (10 generic-error/timeout pairs) rather than by anything
that touches a detection. Only 2 duplicated domains were fetched
successfully twice and disagreed about whether a widget was there, which
is the entire exposure of the first-ok-wins tie-break.

""" + tables["tab:dupagree"] + r"""
""" + fig("fig_dup_agreement.pdf", "fig:dupagree",
          r"""Outcome agreement across the 928 duplicated domains
(log scale). Table~\ref{tab:dupagree} gives the counts; the two
\texttt{ok}/\texttt{ok} disagreements are the only ones that affect a
widget determination.""", star=True) + r"""
Figure~\ref{fig:cumdrift} checks the complementary worry --- that
detection behaviour drifted over a run long enough to span a crawler
restart and a concurrency incident. The cumulative rate in both runs
settles within roughly the first thousand fetched pages and stays flat
thereafter, and the two runs converge to 16.8\% and 18.1\% respectively,
bracketing the pooled 17.5\%. The sliding-window trace shows ordinary
sampling noise rather than a trend, which is the evidence that the
duplicated span did not systematically bias detection in either
direction.

""" + fig("fig_cumulative_drift.pdf", "fig:cumdrift",
          r"""Cumulative (bold) and 250-row sliding-window (faint)
widget-detection rate against position in crawl order, for the pilot and
extension runs separately. Both stabilise early; neither drifts.""",
          star=True) + r"""
"""

# =========================================================================
src = open(TEX, encoding="utf-8").read()

# strip any previous insertion so this script is idempotent
src = re.sub(r"(?s)%%%% BEGIN AUTOGEN BLOCK .*?%%%% END AUTOGEN BLOCK \w+\n", "", src)

ANCHORS = [
    ("A", "\\textbf{A corrected prevalence estimate, following through on RQ3.}", A),
    ("B", "We flag one anomaly we have not fully explained:", B),
    ("C", "\\section{Discussion and Limitations}", C),
]
for name, anchor, body in ANCHORS:
    assert src.count(anchor) == 1, (name, anchor, src.count(anchor))
    block = BEGIN.format(name=name) + body + END.format(name=name) + "\n"
    src = src.replace(anchor, block + anchor)

open(TEX, "w", encoding="utf-8").write(src)
print(f"inserted {len(ANCHORS)} blocks; {len(tables)} tables; "
      f"{src.count(chr(92) + 'includegraphics')} includegraphics")
