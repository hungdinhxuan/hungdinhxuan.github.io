#!/usr/bin/env python3
"""Generate CurVe inputs from the same CV data Jekyll uses."""

from datetime import date
from html import unescape
from pathlib import Path
import re
import sys
from urllib.parse import quote

from ruamel.yaml import YAML


SPECIALS = str.maketrans({
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "&": r"\&",
    "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}", "[": r"{[}", "]": r"{]}",
})
PUBLICATION_GROUPS = {
    "conference": ("inproceedings", "Conference Proceedings"),
    "journal": ("article", "Journal Articles"),
    "patent": ("misc", "Patents"),
    "other": ("misc", "Other Publications"),
}


def tex(value):
    return unescape(str(value)).translate(SPECIALS)


def format_date(value):
    value = str(value)
    if value.casefold() == "present":
        return "Ongoing"
    if re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", value):
        full_date = f"{value}-01" if len(value) == 7 else value
        return date.fromisoformat(full_date).strftime("%b %Y")
    return value


def cv_header(cv):
    options = cv.get("pdf_header", {})
    name = options.get("name", cv["name"])
    lines = [r"\leftheader{%", rf"  {{\LARGE\bfseries\sffamily {tex(name)}}}\par"]
    if email := cv.get("email"):
        lines.append(rf"  \makefield{{\faEnvelope[regular]}}{{\href{{mailto:{tex(email)}}}{{\texttt{{{tex(email)}}}}}}}")
    linkedin = next((profile["username"] for profile in cv.get("social_networks", []) if profile["network"] == "LinkedIn"), None)
    if linkedin:
        lines.append(rf"  \makefield{{\faLinkedin}}{{\href{{https://www.linkedin.com/in/{tex(linkedin)}/}}{{\texttt{{{tex(linkedin)}}}}}}}")
    if phone := options.get("phone", cv.get("phone")):
        lines.extend([r"  \par", rf"  \makefield{{\faPhone}}{{\href{{tel:{tex(phone)}}}{{{tex(phone)}}}}}"])
    return "\n".join([*lines, "}"])


def rubric_entry(entry, compact=False):
    if isinstance(entry, str):
        return f"\\entry*[] {tex(entry)}"

    key = entry.get("label", entry.get("name", ""))
    if start := entry.get("start_date"):
        end = entry.get("end_date") or "present"
        key = f"{format_date(start)} -- {format_date(end)}"
    elif date_value := entry.get("date"):
        key = format_date(date_value)

    heading = ""
    if degree := entry.get("degree"):
        if abbreviation := re.search(r"\(([^()]+)\)$", degree):
            degree = abbreviation[1]
        heading = rf"\textbf{{{tex(degree)}}} in {tex(entry['institution'])}"
    elif position := entry.get("position"):
        heading = rf"\textbf{{{tex(position)}}} {tex(entry['company'])}"
    elif title := entry.get("title"):
        heading = rf"\textbf{{{tex(title)}}}"

    lines = [heading, *(tex(entry[field]) for field in ("details", "summary", "bullet") if entry.get(field))]
    for highlight in [] if compact else entry.get("highlights", []):
        if highlight.startswith("Thesis: "):
            lines.append(rf"Thesis title: \emph{{{tex(highlight.removeprefix('Thesis: '))}}}")
        else:
            lines.append(tex(highlight))
    return f"\\entry*[{tex(key)}]%\n" + r"\par ".join(filter(None, lines))


def publication_group(entry):
    if entry.get("category") in PUBLICATION_GROUPS:
        return entry["category"]
    return "patent" if re.search(r"\bpatent\b", entry.get("journal", ""), re.I) else "other"


def bib_entry(entry, number):
    authors, owner = [], []
    for index, author in enumerate(entry.get("authors", []), 1):
        if marked := re.fullmatch(r"\*\*(.+)\*\*", author):
            author = marked[1]
            owner.append(f"{index}=owner")
        authors.append(tex(author))

    group = publication_group(entry)
    entry_type, _ = PUBLICATION_GROUPS[group]
    lines = [f"@{entry_type}{{cv{number},", f"  title = {{{tex(entry['title'])}}},", f"  keywords = {{{group}}},"]
    if authors:
        lines.append("  author = {" + " and ".join(authors) + "},")
    if owner:
        lines.append("  author+an = {" + "; ".join(owner) + "},")
    venue = entry.get("booktitle") or entry.get("journal")
    if venue:
        if group in {"conference", "journal"}:
            field = "booktitle" if group == "conference" else "journal"
            lines.append(f"  {field} = {{{tex(venue)}}},")
        else:
            lines.append(rf"  howpublished = {{\mkbibemph{{{tex(venue)}}}}},")
    for field in ("publisher", "address", "location", "series", "pages", "volume", "isbn"):
        if value := entry.get(field):
            lines.append(f"  {field} = {{{tex(value)}}},")
    if year := entry.get("date"):
        lines.append(f"  date = {{{tex(year)}}},")
    if url := entry.get("url"):
        if url.startswith("https://doi.org/"):
            lines.append(f"  doi = {{{url.removeprefix('https://doi.org/')}}},")
        else:
            lines.append(f"  url = {{{quote(url, safe=':/?&=#%+@')}}},")
    return "\n".join([*lines, "}"])


def main(output):
    cv = YAML(typ="safe").load(Path("_data/cv.yml"))["cv"]
    sections = cv["sections"]
    publications = sections.get("Publications", [])
    bibliography = "\n\n".join(bib_entry(entry, index) for index, entry in enumerate(publications, 1))
    (output / "cv-publications.bib").write_text(bibliography + "\n", encoding="utf-8")
    (output / "cv-header.tex").write_text(cv_header(cv) + "\n", encoding="utf-8")

    body = []
    ordered_titles = ["Experience", *(title for title in sections if title != "Experience")]
    for index, title in enumerate(ordered_titles, 1):
        entries = sections.get(title) or []
        if not entries:
            continue
        if title == "Publications":
            body.extend([r"\makerubrichead{Research Publications}", r"\nocite{*}"])
            present_groups = {publication_group(entry) for entry in entries}
            for group, (_, label) in PUBLICATION_GROUPS.items():
                if group in present_groups:
                    body.append(rf"\printbibliography[heading=subbibliography,title={{{label}}},keyword={group}]")
            continue
        heading = "Employment History" if title == "Experience" else title
        name = f"cv-section-{index}"
        compact = title == "Experience"
        if compact:
            entries = sorted(entries, key=lambda entry: str(entry.get("start_date", "")))
        lines = [rf"\begin{{rubric}}{{{tex(heading)}}}", *(rubric_entry(entry, compact) for entry in entries), r"\end{rubric}"]
        (output / f"{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
        body.append(rf"\makerubric{{{name}}}")
    (output / "cv-body.tex").write_text("\n".join(body) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
