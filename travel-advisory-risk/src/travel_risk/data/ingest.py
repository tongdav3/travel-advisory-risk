"""Phase 1 ingestion: pull every source into data/raw (cache, log vintage).

Sources and access (see config.yaml):
  advisories: Canada JSON (numeric 0-3), US RSS/XML (+ risk tags), UK gov.uk pages (text)
  outcomes:   US deaths-abroad HTML table (scrape + stitch), UK consular files (ODS/CSV)
  indicators: World Bank API (homicide, road deaths, political stability)
  perception: Gallup reports (often manual PDF extraction), Numbeo API/scrape

If a domain is blocked, log it and expect the file dropped into data/raw manually
rather than failing silently.
"""
from __future__ import annotations

# TODO (Phase 1): implement each fetcher; write raw files and a coverage+vintage log.


def fetch_advisories() -> None:
    """Canada JSON, US RSS/XML, UK per-country pages -> data/raw/advisories_*."""
    raise NotImplementedError


def fetch_outcomes() -> None:
    """US deaths-abroad table and UK consular files -> data/raw/outcomes_*."""
    raise NotImplementedError


def fetch_indicators() -> None:
    """World Bank homicide, road-death, and political-stability series -> data/raw/."""
    raise NotImplementedError


def fetch_perception() -> None:
    """Gallup and Numbeo perceived-safety data -> data/raw/."""
    raise NotImplementedError


if __name__ == "__main__":
    for fn in (fetch_advisories, fetch_outcomes, fetch_indicators, fetch_perception):
        fn()
