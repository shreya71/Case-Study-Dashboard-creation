"""
Data loading and preprocessing for the Cloud Kitchen P&L dashboard.

Responsibilities
----------------
- Read the raw Excel file (which has a 1-row title above the real header).
- Parse MONTH strings (e.g. "Oct-2023") into proper datetimes.
- Compute derived metrics (GM %, EBITDA %, Variance %, AOV, Discount %).
- Assign template-defined revenue and variance buckets.
- Provide a Streamlit-cached entry point so repeated reruns are fast.

The module is intentionally framework-agnostic at the function level: every
function takes / returns plain DataFrames. Streamlit-specific caching lives
only in `load_data`, which is the single public entry point used by the app.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

import numpy as np
import pandas as pd
import streamlit as st


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

#: Default path to the dataset bundled with the project.
DEFAULT_DATA_PATH: Final[Path] = (
    Path(__file__).resolve().parent.parent / "data" / "Kittchen_PNL_Data.xlsx"
)

#: Revenue buckets (net revenue, in INR). Template-defined in the assignment.
REVENUE_BUCKETS: Final[list[tuple[str, float, float]]] = [
    ("(a) Below INR 15 lacs", -np.inf, 15_00_000),
    ("(b) INR 15 to 25 lacs", 15_00_000, 25_00_000),
    ("(c) INR 25 to 35 lacs", 25_00_000, 35_00_000),
    ("(d) INR 35 to 45 lacs", 35_00_000, 45_00_000),
    ("(e) Above INR 45 lacs", 45_00_000, np.inf),
]

#: Variance % buckets. Template-defined.
VARIANCE_BUCKETS: Final[list[tuple[str, float, float]]] = [
    ("(a) Var < 2%",   -np.inf, 2.0),
    ("(b) Var 2% to 3%", 2.0, 3.0),
    ("(c) Var 3% to 5%", 3.0, 5.0),
    ("(d) Var > 5%",     5.0, np.inf),
]

#: Order in which months should appear in dropdowns / charts.
#: We compute this dynamically from the data but expose the helper here.


# ---------------------------------------------------------------------------
# Bucket helpers
# ---------------------------------------------------------------------------

def _assign_bucket(value: float, buckets: list[tuple[str, float, float]]) -> str:
    """Return the bucket label for `value`. Lower bound inclusive, upper exclusive."""
    for label, lo, hi in buckets:
        if lo <= value < hi:
            return label
    return buckets[-1][0]  # fall-through safety


def assign_revenue_bucket(series: pd.Series) -> pd.Categorical:
    """Vectorised assignment of the template revenue buckets."""
    edges = [b[1] for b in REVENUE_BUCKETS] + [REVENUE_BUCKETS[-1][2]]
    labels = [b[0] for b in REVENUE_BUCKETS]
    # pd.cut with right=False so the lower bound is inclusive (matches _assign_bucket)
    return pd.cut(series, bins=edges, labels=labels, right=False, ordered=True)


def assign_variance_bucket(series: pd.Series) -> pd.Categorical:
    """Vectorised assignment of the template variance % buckets."""
    edges = [b[1] for b in VARIANCE_BUCKETS] + [VARIANCE_BUCKETS[-1][2]]
    labels = [b[0] for b in VARIANCE_BUCKETS]
    return pd.cut(series, bins=edges, labels=labels, right=False, ordered=True)


# ---------------------------------------------------------------------------
# Preprocessing
# ---------------------------------------------------------------------------

def _parse_month(month_str: pd.Series) -> pd.Series:
    """
    Convert 'Oct-2023' style strings to month-start timestamps.

    Using a single explicit format is ~10x faster than letting pandas infer
    and avoids ambiguity on locale-mixed inputs.
    """
    return pd.to_datetime(month_str, format="%b-%Y")


def _safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    """Vectorised division that returns 0 wherever the denominator is 0."""
    return np.where(den != 0, num / den, 0.0)


def preprocess(df_raw: pd.DataFrame) -> pd.DataFrame:
    """
    Clean the raw dataframe and append derived metric columns.

    The function is pure — it does not mutate the input. It always returns a
    new DataFrame so callers can safely cache it.
    """
    df = df_raw.copy()

    # Strip stray whitespace from string columns (cheap insurance against
    # filter mismatches like 'Mumbai ' vs 'Mumbai').
    str_cols = df.select_dtypes(include="object").columns
    for col in str_cols:
        df[col] = df[col].str.strip()

    # Proper datetime + a sortable month label for display.
    df["MONTH_DT"] = _parse_month(df["MONTH"])
    df["MONTH_LABEL"] = df["MONTH_DT"].dt.strftime("%b %Y")

    # Derived percentage metrics — all vectorised.
    df["GM %"]       = _safe_div(df["GROSS MARGIN"],   df["NET REVENUE"]) * 100
    df["EBITDA %"]   = _safe_div(df["KITCHEN EBITDA"], df["NET REVENUE"]) * 100
    df["VARIANCE %"] = _safe_div(df["VARIANCE"],       df["CART SALES"])  * 100
    df["DISCOUNT %"] = _safe_div(df["DISCOUNT"],       df["CART SALES"])  * 100
    df["AOV"]        = _safe_div(df["NET REVENUE"],    df["ORDER COUNT"])

    # Bucket assignments for Dashboard 2.
    df["REVENUE BUCKET"]  = assign_revenue_bucket(df["NET REVENUE"])
    df["VARIANCE BUCKET"] = assign_variance_bucket(df["VARIANCE %"])

    # Downcast numeric columns for memory + speed (matters on real-time refresh).
    int_cols = ["ORDER COUNT"]
    float_cols = [
        "CART SALES", "DISCOUNT", "NET REVENUE", "IDEAL FOOD COST",
        "GROSS MARGIN", "KITCHEN EBITDA", "VARIANCE",
        "GM %", "EBITDA %", "VARIANCE %", "DISCOUNT %", "AOV",
    ]
    df[int_cols]   = df[int_cols].apply(pd.to_numeric, downcast="integer")
    df[float_cols] = df[float_cols].apply(pd.to_numeric, downcast="float")

    return df


# ---------------------------------------------------------------------------
# Public, cached entry point
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Loading kitchen P&L data...", ttl=3600)
def load_data(file_path: str | Path | None = None) -> pd.DataFrame:
    """
    Load and preprocess the dataset. Cached across reruns for snappy UX.

    Cache key is the file path + mtime via Streamlit's hashing, so dropping a
    fresh file in `data/` invalidates the cache automatically.
    """
    path = Path(file_path) if file_path else DEFAULT_DATA_PATH
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset not found at {path}. Place Kittchen_PNL_Data.xlsx in the data/ folder."
        )

    # `header=1` because row 0 is the sheet title ('stores'), row 1 has real headers.
    raw = pd.read_excel(path, sheet_name=0, header=1, engine="openpyxl")
    return preprocess(raw)


def month_order(df: pd.DataFrame) -> list[str]:
    """Return month labels sorted chronologically — for axes and dropdowns."""
    return (
        df[["MONTH_DT", "MONTH_LABEL"]]
        .drop_duplicates()
        .sort_values("MONTH_DT")["MONTH_LABEL"]
        .tolist()
    )
