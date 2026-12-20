"""Print the label -> section/table/figure number map for a LaTeX source.

The author responses (wwwreviews/author_response_<reviewer>.md, one per
reviewer) cite section numbers rather than labels, because a reviewer reads a
PDF and not our .tex. Section numbers move whenever a section is added,
removed or reordered, so run this before sending any of them and re-check
every number they cite.

    python3 wwwreviews/code/section_numbers.py                 # revised.tex
    python3 wwwreviews/code/section_numbers.py writeup/main.tex
    python3 wwwreviews/code/section_numbers.py --check         # diff vs the .md files

--check parses every "§X.Y" and "Table N" in every per-reviewer response file
(and the index), resolves the same quantities from the freshly compiled .aux,
and reports any that no longer line up, per file. It cannot know which label a
given "§6.3" in the prose was meant to point at, so it reports the full current
map and flags numbers cited in a response that no longer exist in the paper.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
#: dev tree: writeup/revised.tex + wwwreviews/*.md; release: paper/ + reviews/
if os.path.isdir(os.path.join(REPO, "writeup")):
    TEX_DIR, REVIEWS = "writeup", os.path.join(REPO, "wwwreviews")
else:
    REPO = os.path.dirname(os.path.dirname(HERE))
    TEX_DIR, REVIEWS = "paper", os.path.join(REPO, "reviews")

#: the four reviewers, one response file each
RESPONSE_FILES = ["EEEn", "bXTg", "dTak", "Vm2q"]

#: labels the response letters lean on, in reading order
INTERESTING = [
    ("sec:intro", "Introduction"),
    ("sec:rqs", "Research questions and contributions"),
    ("sec:positioning", "Positioning"),
    ("sec:schema", "Three axes, kept apart"),
    ("sec:estimands", "What we estimate, and what we do not"),
    ("sec:method", "Method"),
    ("sec:domainsampling", "Domain sampling (frame, clinic filter, Tranco list)"),
    ("sec:widgetdetection", "Passive widget detection (three detector defects)"),
    ("sec:robotsmethod", "Robots handling, and what a skip means"),
    ("sec:vendorevidence", "Vendor-level evidence (single-coder disclosure)"),
    ("sec:expsetup", "Experimental setup"),
    ("sec:results", "Results"),
    ("sec:denominators", "Crawl coverage and missingness"),
    ("sec:whichsignal", "Which signal carries the estimate"),
    ("sec:hubspot", "HubSpot strict fingerprinting"),
    ("sec:hostname", "bzrcdn.openai.com, resolved"),
    ("sec:recovery", "Recovery of the 300 domains"),
    ("sec:sensitivity", "Sensitivity"),
    ("sec:missingness", "Popularity and missingness as effect sizes"),
    ("sec:vendordetail", "Vendor detail and registry coverage"),
    ("sec:disclosuregap", "The disclosure gap we cannot measure"),
    ("sec:sector", "Sector"),
    ("sec:policybias", "Crawler policy as a measurement instrument"),
    ("sec:ethics", "Ethical considerations"),
    ("sec:limitations", "Limitations"),
    ("sec:outstanding", "What remains outstanding"),
    ("sec:conclusion", "Conclusion"),
    ("app:rules", "Appendix: rule registry"),
    ("app:codebook", "Appendix: evidence schema codebook"),
    ("app:relatedcmp", "Appendix: prior-study comparison"),
    ("app:attrition", "Appendix: where a domain leaves the pipeline"),
    ("app:coverage", "Appendix: coverage, missingness, detection signal"),
    ("app:sampling", "Appendix: popularity, hosts, sampling frame"),
    ("app:vendordetail", "Appendix: vendor detail and robots audit"),
    ("app:runintegrity", "Appendix: run integrity"),
    ("fig:pipeline", "Figure: pipeline overview"),
    ("tab:relatedcmp", "Table: related-work comparison"),
    ("tab:robotssemantics", "Table: what a robots skip encodes"),
    ("tab:prevalence", "Table: cohort flow"),
    ("tab:strictfp", "Table: strict vs loose fingerprinting"),
    ("tab:sensitivity", "Table: sensitivity"),
    ("tab:evidencesplit", "Table: disclosure level by vendor set"),
    ("tab:policycf", "Table: robots policy counterfactual"),
    ("tab:schemav2", "Table: evidence schema"),
]


def build(tex_path):
    """Compile in a scratch copy so the repo is never polluted with aux files."""
    tex_path = os.path.abspath(tex_path)
    src_dir = os.path.dirname(tex_path)
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "writeup")
        shutil.copytree(src_dir, work)
        results = os.path.join(REPO, "results")
        if os.path.isdir(results) and TEX_DIR == "writeup":
            shutil.copytree(results, os.path.join(tmp, "results"))
        name = os.path.basename(tex_path)
        r = subprocess.run(
            ["tectonic", "-X", "compile", "--keep-intermediates", name],
            cwd=work, capture_output=True, text=True, timeout=600)
        aux = os.path.join(work, name.replace(".tex", ".aux"))
        if not os.path.exists(aux):
            print(r.stderr[-3000:])
            raise SystemExit(f"compile produced no .aux for {name}")
        return open(aux, encoding="utf-8").read()


def labels(aux):
    out = {}
    for m in re.finditer(r"\\newlabel\{([^}]+)\}\{\{([^}]*)\}\{(\d+)\}", aux):
        out[m.group(1)] = (m.group(2), m.group(3))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    tex = args[0] if args else os.path.join(REPO, TEX_DIR, "revised.tex")
    if not os.path.isabs(tex):
        tex = os.path.join(REPO, tex)
    lab = labels(build(tex))

    print(f"{os.path.relpath(tex, REPO)}\n")
    print(f"  {'label':24s} {'number':>8s}  page  what it is")
    print(f"  {'-' * 24} {'-' * 8}  ----  {'-' * 40}")
    missing = []
    for key, what in INTERESTING:
        if key in lab:
            n, pg = lab[key]
            kind = "Section" if key.startswith("sec:") else \
                   "Appendix" if key.startswith("app:") else \
                   "Table" if key.startswith("tab:") else "Figure"
            print(f"  {key:24s} {n:>8s}  p.{pg:<3s} {kind} {n} -- {what}")
        else:
            missing.append(key)
            print(f"  {key:24s} {'MISSING':>8s}  ----  {what}")

    if missing:
        print(f"\n  {len(missing)} label(s) absent from this source: {missing}")

    if "--check" in sys.argv:
        wr = REVIEWS
        # one file per reviewer, plus the index that links them
        responses = ([os.path.join(wr, f"author_response_{r}.md")
                      for r in RESPONSE_FILES]
                     + [os.path.join(wr, "author_response.md")])
        have_sec = {n for k, (n, _) in lab.items() if k.startswith(("sec:", "app:"))}
        have_tab = {n for k, (n, _) in lab.items() if k.startswith("tab:")}
        print("\n  --check against the per-reviewer response files")
        any_bad = False
        for md in responses:
            name = os.path.basename(md)
            if not os.path.exists(md):
                print(f"    {name:28s} NOT FOUND")
                any_bad = True
                continue
            text = open(md, encoding="utf-8").read()
            # "(?!\.\d)" keeps RFC references out: RFC 9309 §2.3.1.3 must not
            # be read as this paper's Section 2.3.
            cited_sec = sorted(set(re.findall(r"§(\d+(?:\.\d+)?)(?!\.\d)", text)))
            cited_tab = sorted(set(re.findall(r"\bTable (\d+)\b", text)), key=int)
            bad_s = [s for s in cited_sec if s not in have_sec]
            bad_t = [t for t in cited_tab if t not in have_tab]
            any_bad = any_bad or bool(bad_s) or bool(bad_t)
            status = "ALL RESOLVE"
            if bad_s or bad_t:
                status = (f"UNRESOLVED sections {bad_s} " if bad_s else "") + \
                         (f"UNRESOLVED tables {bad_t}" if bad_t else "")
            print(f"    {name:28s} {len(cited_sec):>3d} sec, {len(cited_tab):>2d} tab  "
                  f"{status}")
        print("    NOTE: this checks that each cited number EXISTS, not that it points at "
              "the intended content. Re-read any section you reordered.")
        return 1 if any_bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
