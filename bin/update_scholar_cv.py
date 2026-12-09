#!/usr/bin/env python3

"""Add new Google Scholar records to the shared CV data.

Uses SerpApi's Google Scholar Author API instead of direct Google Scholar
scraping, which is frequently blocked in CI.
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from html import escape
from pathlib import Path
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

from ruamel.yaml import YAML


SOCIALS_FILE = Path("_data/socials.yml")
CV_FILE = Path("_data/cv.yml")
SERPAPI_ENDPOINT = "https://serpapi.com/search.json"
OWNER_NAMES = {"hungdinhxuan", "hdinhxuan", "dinhxuanh", "xuanhungdinh", "xhdinh", "dinhxh", "딩쑤안훙"}


def load_scholar_user_id() -> str:
    try:
        config = YAML(typ="safe").load(SOCIALS_FILE) or {}
    except FileNotFoundError:
        sys.exit(f"Missing {SOCIALS_FILE}; cannot read scholar_userid.")

    scholar_user_id = config.get("scholar_userid")
    if not scholar_user_id:
        sys.exit(f"Missing scholar_userid in {SOCIALS_FILE}.")

    return str(scholar_user_id)


def load_serpapi_key() -> str:
    api_key = os.environ.get("SERPAPI_API_KEY") or os.environ.get("SERPAPI_KEY")
    if not api_key:
        sys.exit("Missing SERPAPI_API_KEY. Add it as a GitHub Actions secret.")
    return api_key


def normalize_title(title: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", title).casefold()))


def format_author(name: str) -> str:
    normalized = "".join(char for char in name.casefold() if char.isalnum())
    name = escape(name, quote=False)
    return f"**{name}**" if normalized in OWNER_NAMES else name


def make_publication(article: dict, title: str, citation_id: str) -> dict:
    authors = [name.strip() for name in (article.get("authors") or "").split(",") if name.strip()]
    publication = {"title": title, "authors": [format_author(name) for name in authors]}
    venue = (article.get("publication") or "").strip()
    year = str(article.get("year") or "")
    link = urlsplit(article.get("link") or "")
    if venue:
        publication["journal"] = venue.removesuffix(f", {year}") if year else venue
    if re.fullmatch(r"[1-9][0-9]{3}", year):
        publication["date"] = int(year)
    if link.scheme in {"http", "https"} and link.netloc:
        publication["url"] = link.geturl()
    if citation_id:
        publication["scholar_id"] = citation_id
    return publication


def serpapi_get(params: dict[str, str]) -> dict:
    query = urlencode(params)
    try:
        with urlopen(f"{SERPAPI_ENDPOINT}?{query}", timeout=45) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        sys.exit(f"SerpApi request failed with HTTP {exc.code}: {exc.reason}")
    except URLError as exc:
        sys.exit(f"SerpApi request failed: {exc.reason}")

    if data.get("error"):
        sys.exit(f"SerpApi error: {data['error']}")
    if data.get("search_metadata", {}).get("status") == "Error":
        sys.exit("SerpApi search failed.")

    return data


def scholar_publications(scholar_user_id: str, api_key: str) -> Iterable[dict]:
    data = serpapi_get(
        {
            "engine": "google_scholar_author",
            "author_id": scholar_user_id,
            "hl": "en",
            "sort": "pubdate",
            "num": "100",
            "api_key": api_key,
        }
    )
    return data.get("articles", [])


def main() -> int:
    scholar_user_id = load_scholar_user_id()
    api_key = load_serpapi_key()
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.indent(mapping=2, sequence=4, offset=2)
    cv = yaml.load(CV_FILE)
    publications = cv["cv"]["sections"].setdefault("Publications", [])
    known_titles = {normalize_title(entry["title"]) for entry in publications}
    known_ids = {entry["scholar_id"] for entry in publications if entry.get("scholar_id")}
    new_entries = []

    print(f"Fetching Google Scholar publications for {scholar_user_id} via SerpApi")
    for article in scholar_publications(scholar_user_id, api_key):
        title = (article.get("title") or "").strip()
        if not title:
            continue

        normalized = normalize_title(title)
        citation_id = (article.get("citation_id") or "").rsplit(":", 1)[-1]
        # Patent publications in different jurisdictions can have identical titles.
        is_patent = bool(re.search(r"\bpatent\b", article.get("publication") or "", re.I))
        if citation_id in known_ids or (normalized in known_titles and not (is_patent and citation_id)):
            print(f"Already present: {title}")
            continue

        print(f"Adding new publication: {title}")
        new_entries.append(make_publication(article, title, citation_id))
        known_titles.add(normalized)
        if citation_id:
            known_ids.add(citation_id)

    if not new_entries:
        print("No new publications found.")
        return 0

    publications[0:0] = new_entries
    yaml.dump(cv, CV_FILE)
    print(f"Added {len(new_entries)} publication(s) to {CV_FILE}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
