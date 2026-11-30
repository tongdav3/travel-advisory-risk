"""ISO3 country crosswalk: the canonical join key for every source.

Each source names countries differently (Canada uses its own codes, the World Bank uses
ISO3, Gallup and Numbeo use English names). Everything is mapped to ISO3 here, and
unmatched names are logged rather than silently dropped.
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
import country_converter as coco

logging.getLogger("country_converter").setLevel(logging.ERROR)
_cc = coco.CountryConverter()

# Source spellings that country_converter misses or gets wrong. Keep this list short and
# explicit; every entry here is a manual decision. Strings are compared after .strip().
OVERRIDES: dict[str, str | None] = {
    "Kosovo": "XKX",
    "Naoero": "NRU",          # US RSS uses the Nauruan name
    "Northern Ireland": "GBR",  # US deaths 2023 sheet
    # Deliberate non-matches (None): coco would fold these into another country.
    "Northern Cyprus": None,  # Gallup reports it separately; coco maps it to CYP
}

_VALID_ISO3 = set(_cc.data["ISO3"].dropna()) | {"XKX"}

# Rows that are not countries at all (totals, footers). Excluded and not logged as unmatched.
NON_COUNTRY = {"Total", "Grand Total", "Totals"}


def to_iso3(names: pd.Series) -> pd.Series:
    """Map a series of country names or codes to ISO3; unmatched become NaN."""
    s = pd.Series(names).astype("string").str.strip()
    out = pd.Series(
        _cc.pandas_convert(series=s.fillna(""), to="ISO3", not_found=None),
        index=s.index,
        dtype="object",
    )
    # coco returns a list for ambiguous names and can echo unknown 3-letter inputs
    # (e.g. the city "Ibb"); keep only genuine ISO3 codes.
    out = out.where(out.map(lambda v: isinstance(v, str) and v in _VALID_ISO3))
    has_override = s.isin(list(OVERRIDES))
    out = out.where(~has_override, s.map(OVERRIDES))
    return out.where(s.notna() & (s != ""))


def log_unmatched(source: str, names: pd.Series, iso3: pd.Series, path: Path) -> pd.DataFrame:
    """Append names that failed to map to an unmatched-names log (CSV) and return them."""
    miss = pd.DataFrame({"source": source, "name": pd.Series(names).values,
                         "iso3": pd.Series(iso3).values})
    miss = miss[miss["iso3"].isna() & miss["name"].notna()].drop(columns="iso3")
    miss = miss.drop_duplicates()
    if path.exists():
        prev = pd.read_csv(path)
        prev = prev[prev["source"] != source]   # replace this source's rows on re-run
        miss = pd.concat([prev, miss], ignore_index=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    miss.sort_values(["source", "name"]).to_csv(path, index=False)
    return miss[miss["source"] == source]
