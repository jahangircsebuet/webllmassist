"""E07 [P1], part 1 -- Verify every arXiv-backed citation against arXiv itself.

Reviewer dTak asks us to check the cited originals, naming references
[11, 23, 25]. Under ACM-Reference-Format's alphabetical-by-surname ordering
those are kaya2026prompt (11), pranav2026auditing (23) and rauh2026companionapps
(25); this script confirms that mapping and then checks every entry in
writeup/refs.bib that carries an `eprint` field against the arXiv API, comparing
the stored title and author list to the record.

Entries with no eprint (conference and journal papers) cannot be checked this
way and are listed as UNVERIFIED rather than assumed correct.

Network use: export.arxiv.org only, public bibliographic metadata, no paper
content and nothing from the reviews is transmitted.

Outputs
  results/e07_citation_verification.csv
  results/e07_citation_verification.json
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

BIB = os.path.join(W.REPO_ROOT, "writeup", "refs.bib")
ATOM = "{http://www.w3.org/2005/Atom}"


def parse_bib(path):
    src = open(path, encoding="utf-8").read()
    out = {}
    for m in re.finditer(r"@(\w+)\{([^,]+),(.*?)\n\}", src, re.S):
        kind, key, body = m.group(1), m.group(2).strip(), m.group(3)

        def field(name):
            """Brace-balanced field extraction -- titles and author lists in this
            bib contain nested braces ({N{\'i} Dheor{\'a}in}), so a non-greedy
            regex to the first '}' truncates them and a greedy one runs past the
            field entirely."""
            fm = re.search(r"(?:^|[,{\s])" + name + r"\s*=\s*\{", body)
            if not fm:
                return None
            i, depth = fm.end(), 1
            while i < len(body) and depth:
                if body[i] == "{":
                    depth += 1
                elif body[i] == "}":
                    depth -= 1
                i += 1
            return re.sub(r"\s+", " ", body[fm.end():i - 1]).strip()

        out[key] = {"entry_type": kind, "title": field("title"), "author": field("author"),
                    "year": field("year"), "eprint": field("eprint"), "note": field("note"),
                    "booktitle": field("booktitle"), "journal": field("journal")}
    return out


def surname(author_field):
    """First author's surname, for the ACM alphabetical reference numbering."""
    if not author_field:
        return ""
    first = author_field.split(" and ")[0].strip()
    first = first.replace("{", "").replace("}", "")
    if "," in first:
        return first.split(",")[0].strip()
    return first.split()[-1] if first.split() else first


def strip_tex(s):
    s = re.sub(r"\\[a-zA-Z]+\s*", "", s or "")
    return re.sub(r"[{}\\~]", "", s).strip()


def norm_title(s):
    return re.sub(r"[^a-z0-9]+", " ", strip_tex(s).lower()).strip()


def fetch_arxiv(ids, chunk=12):
    recs = {}
    for i in range(0, len(ids), chunk):
        batch = ids[i:i + chunk]
        url = ("http://export.arxiv.org/api/query?id_list=" + ",".join(batch)
               + f"&max_results={len(batch)}")
        with urllib.request.urlopen(url, timeout=30) as resp:
            root = ET.fromstring(resp.read())
        for e in root.findall(ATOM + "entry"):
            eid = e.findtext(ATOM + "id", "")
            m = re.search(r"abs/([^v]+)v?(\d*)$", eid)
            if not m:
                continue
            recs[m.group(1)] = {
                "title": re.sub(r"\s+", " ", e.findtext(ATOM + "title", "")).strip(),
                "authors": [a.findtext(ATOM + "name", "").strip()
                            for a in e.findall(ATOM + "author")],
                "published": e.findtext(ATOM + "published", "")[:10],
                "updated": e.findtext(ATOM + "updated", "")[:10],
                "comment": (e.findtext("{http://arxiv.org/schemas/atom}comment") or "").strip(),
            }
        time.sleep(3)  # arXiv asks for >=3 s between API calls
    return recs


bib = parse_bib(BIB)
order = sorted(bib, key=lambda k: (surname(bib[k]["author"]).lower(), bib[k]["year"] or ""))
numbering = {k: i for i, k in enumerate(order, 1)}

eprints = {k: v["eprint"] for k, v in bib.items() if v["eprint"]}
print(f"Querying arXiv for {len(eprints)} identifiers...")
arx = fetch_arxiv(sorted(set(eprints.values())))

rows, summary = [], {"verified": 0, "verified_but_incomplete": 0, "title_mismatch": 0,
                     "author_mismatch": 0, "not_found": 0, "unverifiable_no_eprint": 0}
corrected = []
for key in order:
    b = bib[key]
    num = numbering[key]
    if not b["eprint"]:
        rows.append([num, key, b["entry_type"], b["title"], "no eprint field",
                     "UNVERIFIABLE_BY_THIS_SCRIPT", "", "",
                     "venue/journal entry -- must be checked against the publisher record"])
        summary["unverifiable_no_eprint"] += 1
        continue
    rec = arx.get(b["eprint"])
    if rec is None:
        rows.append([num, key, b["entry_type"], b["title"], b["eprint"], "NOT_FOUND", "", "",
                     "arXiv returned no entry for this identifier"])
        summary["not_found"] += 1
        continue
    title_ok = norm_title(b["title"]) == norm_title(rec["title"])
    bib_names = [strip_tex(a) for a in (b["author"] or "").split(" and ")]
    arx_names = rec["authors"]
    # compare surnames first, then check given names for the surnames that match
    def sur(n):
        """Surname, handling BOTH bib conventions: 'Surname, Given' (comma form,
        surname first) and 'Given Surname' (arXiv form, surname last)."""
        if "," in n:
            return n.split(",")[0].strip().lower()
        parts = [p for p in n.split() if len(p.strip(".")) > 1]
        return parts[-1].lower() if parts else n.strip().lower()

    def given(n):
        """Given-name tokens of length > 1, lowercased (initials dropped)."""
        return {t for t in given_tokens(n) if len(t) > 1}

    def given_tokens(n):
        """All given-name tokens including bare initials, lowercased."""
        rest = n.split(",", 1)[1] if "," in n else " ".join(n.split()[:-1])
        return [t.lower().strip(".,") for t in rest.split() if t.strip(".,")]

    def fold(x):
        """Accent-fold and reduce a surname to its final token, so that
        multi-word surnames ('van Goethem', 'Zuiderveen Borgesius') and
        accented ones ('Ni Dheorain') compare equal across the two sources
        rather than registering as fabricated authors."""
        x = unicodedata.normalize("NFKD", x)
        x = "".join(c for c in x if not unicodedata.combining(c))
        x = re.sub(r"[^a-z ]", "", x.lower()).strip()
        return x.split()[-1] if x.split() else x

    bib_sur = [fold(sur(n)) for n in bib_names]
    arx_sur = [fold(sur(n)) for n in arx_names]
    sur_ok = bib_sur == arx_sur or ("others" in " ".join(bib_names).lower()
                                    and bib_sur[:-1] == arx_sur[:len(bib_sur) - 1])
    given_problems = []
    if sur_ok and "others" not in " ".join(bib_names).lower():
        for bn, an in zip(bib_names, arx_names):
            bg, ag = given(bn), given(an)
            if not (bg and ag) or (bg & ag):
                continue
            # An INITIAL is compatible with a spelled-out name starting with the
            # same letter ('J.' vs 'John'); two spelled-out names that merely
            # start with the same letter are NOT ('Matilde' vs 'Matias').
            compatible = any(
                (len(g) == 1 and h.startswith(g)) or (len(h) == 1 and g.startswith(h))
                for g in given_tokens(bn) for h in given_tokens(an))
            if not compatible:
                given_problems.append(f"bib {bn!r} vs arXiv {an!r}")
    author_ok = sur_ok and not given_problems
    incomplete = sur_ok and not given_problems and any(
        given(an) and not given(bn) for bn, an in zip(bib_names, arx_names))
    status = ("TITLE_MISMATCH" if not title_ok else
              "AUTHOR_MISMATCH" if not author_ok else
              "VERIFIED_BUT_INCOMPLETE" if incomplete else "VERIFIED")
    summary[{"VERIFIED": "verified", "VERIFIED_BUT_INCOMPLETE": "verified_but_incomplete",
              "TITLE_MISMATCH": "title_mismatch",
              "AUTHOR_MISMATCH": "author_mismatch"}[status]] += 1
    note = ""
    if not title_ok:
        note = f"arXiv title: {rec['title']}"
    elif not sur_ok:
        note = (f"author LIST differs: bib has {len(bib_names)} "
                f"({', '.join(bib_sur)}), arXiv has {len(arx_sur)} ({', '.join(arx_sur)})")
    elif given_problems:
        note = "wrong given name(s): " + "; ".join(given_problems)
    elif incomplete:
        note = ("bib abbreviates given names that arXiv spells out: "
                + "; ".join(f"{bn!r} -> {an!r}" for bn, an in zip(bib_names, arx_names)
                            if given(an) and not given(bn)))
    if len(bib_names) != len(arx_names):
        note += (f" | author COUNT differs: bib {len(bib_names)}, arXiv {len(arx_names)}")
    # emit an arXiv-accurate replacement entry for every eprint reference
    corrected.append(
        "@misc{" + key + ",\n"
        + "  title={" + rec["title"] + "},\n"
        + "  author={" + " and ".join(rec["authors"]) + "},\n"
        + f"  year={{{rec['published'][:4]}}}, eprint={{{b['eprint']}}}, "
          "archivePrefix={arXiv}"
        + (",\n  note={" + rec["comment"] + "}" if rec["comment"] else "")
        + "\n}")
    if b["year"] and rec["published"][:4] and b["year"] != rec["published"][:4]:
        note += f" | bib year {b['year']} vs arXiv v1 {rec['published']}"
    rows.append([num, key, b["entry_type"], b["title"], b["eprint"], status,
                 rec["published"], rec["comment"], note])

with open(os.path.join(W.RESULTS, "e07_refs_corrected.bib"), "w", encoding="utf-8") as f:
    f.write("% arXiv-accurate replacements for every refs.bib entry carrying an eprint field.\n"
            "% Generated by wwwreviews/code/e07_verify_citations.py from the arXiv API.\n"
            "% Titles, author lists and years are taken from the arXiv record verbatim;\n"
            "% `note` carries arXiv's own comment field (which is where venue claims belong).\n"
            "% Entries WITHOUT an eprint are not reproduced here and still need a manual\n"
            "% check against the publisher record -- see e07_citation_verification.csv.\n\n")
    f.write("\n\n".join(corrected) + "\n")

W.write_csv("e07_citation_verification.csv",
            ["ref_number_acm_order", "bib_key", "entry_type", "bib_title", "eprint", "status",
             "arxiv_published", "arxiv_comment", "problem"], rows)

dtak = {n: k for k, n in numbering.items() if n in (11, 23, 25)}
W.write_json("e07_citation_verification.json", {
    "run_id": W.RUN_ID,
    "acm_numbering_method": "ACM-Reference-Format sorts alphabetically by first-author surname; "
                            "this script reproduces that ordering to resolve the reviewer's "
                            "bracketed numbers to bib keys.",
    "reviewer_dTak_references": {str(n): {"bib_key": k, "title": bib[k]["title"]}
                                 for n, k in dtak.items()},
    "summary": summary,
    "rows": [dict(zip(["ref_number", "bib_key", "entry_type", "bib_title", "eprint", "status",
                       "arxiv_published", "arxiv_comment", "problem"], r)) for r in rows],
})

print(f"\nE07 citation verification: {summary}")
print(f"  dTak's [11]/[23]/[25] -> {dtak}")
for r in rows:
    if r[5] not in ("VERIFIED", "UNVERIFIABLE_BY_THIS_SCRIPT"):
        print(f"  [{r[0]:>2}] {r[1]:28s} {r[5]:16s} {r[8][:140]}")
