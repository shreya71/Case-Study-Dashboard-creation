"""
Metric calculations and aggregations.

All functions operate on already-preprocessed DataFrames (i.e. with the derived
columns created by `data_loader.preprocess`). They are pure and vectorised so
they can sit behind Streamlit's `@st.cache_data` without surprises.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# KPI container
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class KPIs:
    """Bundle of headline metrics used by the top-of-dashboard KPI strip."""

    total_revenue:   float
    total_ebitda:    float
    ebitda_pct:      float
    total_gm:        float
    gm_pct:          float
    total_orders:    int
    aov:             float
    total_variance:  float
    variance_pct:    float
    total_cart:      float
    discount_pct:    float
    store_count:     int


def compute_kpis(df: pd.DataFrame) -> KPIs:
    """
    Aggregate the filtered slice into a single KPI bundle.

    Percentages are weighted (sum-of-numerator / sum-of-denominator), NOT the
    naive mean of per-row percentages — that's the only correct way to roll up
    margins across heterogeneous store-months.
    """
    if df.empty:
        return KPIs(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)

    rev   = float(df["NET REVENUE"].sum())
    cart  = float(df["CART SALES"].sum())
    gm    = float(df["GROSS MARGIN"].sum())
    ebit  = float(df["KITCHEN EBITDA"].sum())
    var   = float(df["VARIANCE"].sum())
    disc  = float(df["DISCOUNT"].sum())
    ords  = int(df["ORDER COUNT"].sum())

    return KPIs(
        total_revenue   = rev,
        total_ebitda    = ebit,
        ebitda_pct      = (ebit / rev * 100) if rev else 0.0,
        total_gm        = gm,
        gm_pct          = (gm / rev * 100) if rev else 0.0,
        total_orders    = ords,
        aov             = (rev / ords) if ords else 0.0,
        total_variance  = var,
        variance_pct    = (var / cart * 100) if cart else 0.0,
        total_cart      = cart,
        discount_pct    = (disc / cart * 100) if cart else 0.0,
        store_count     = int(df["STORE"].nunique()),
    )


# ---------------------------------------------------------------------------
# Aggregations used by charts
# ---------------------------------------------------------------------------

def _weighted_pct(group: pd.DataFrame, num_col: str, den_col: str) -> float:
    """Helper: weighted percentage across a group."""
    den = group[den_col].sum()
    return (group[num_col].sum() / den * 100) if den else 0.0


def monthly_summary(df: pd.DataFrame, month_order_list: list[str]) -> pd.DataFrame:
    """
    Aggregate by month for trend charts.

    Returns a frame with one row per month and the rolled-up totals + weighted
    percentages, sorted in chronological order.
    """
    if df.empty:
        return pd.DataFrame(
            columns=["MONTH_LABEL", "NET REVENUE", "KITCHEN EBITDA", "GROSS MARGIN",
                     "VARIANCE", "ORDER COUNT", "GM %", "EBITDA %", "VARIANCE %"]
        )

    agg = (
        df.groupby("MONTH_LABEL", observed=True)
          .agg(
              **{
                  "NET REVENUE":    ("NET REVENUE",   "sum"),
                  "KITCHEN EBITDA": ("KITCHEN EBITDA","sum"),
                  "GROSS MARGIN":   ("GROSS MARGIN",  "sum"),
                  "VARIANCE":       ("VARIANCE",      "sum"),
                  "CART SALES":     ("CART SALES",    "sum"),
                  "ORDER COUNT":    ("ORDER COUNT",   "sum"),
                  "STORE_COUNT":    ("STORE",         "nunique"),
              }
          )
          .reindex(month_order_list)  # enforce chronological order
          .dropna(how="all")
    )

    agg["GM %"]       = np.where(agg["NET REVENUE"] != 0, agg["GROSS MARGIN"]   / agg["NET REVENUE"] * 100, 0.0)
    agg["EBITDA %"]   = np.where(agg["NET REVENUE"] != 0, agg["KITCHEN EBITDA"] / agg["NET REVENUE"] * 100, 0.0)
    agg["VARIANCE %"] = np.where(agg["CART SALES"]  != 0, agg["VARIANCE"]       / agg["CART SALES"]  * 100, 0.0)
    return agg.reset_index()


def city_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate by city — for city-comparison charts."""
    if df.empty:
        return pd.DataFrame()

    agg = (
        df.groupby("CITY", observed=True)
          .agg(
              NET_REVENUE   =("NET REVENUE",   "sum"),
              KITCHEN_EBITDA=("KITCHEN EBITDA","sum"),
              GROSS_MARGIN  =("GROSS MARGIN",  "sum"),
              VARIANCE      =("VARIANCE",      "sum"),
              CART_SALES    =("CART SALES",    "sum"),
              ORDER_COUNT   =("ORDER COUNT",   "sum"),
              STORE_COUNT   =("STORE",         "nunique"),
          )
          .reset_index()
    )
    agg["GM_PCT"]     = np.where(agg["NET_REVENUE"] != 0, agg["GROSS_MARGIN"]   / agg["NET_REVENUE"] * 100, 0.0)
    agg["EBITDA_PCT"] = np.where(agg["NET_REVENUE"] != 0, agg["KITCHEN_EBITDA"] / agg["NET_REVENUE"] * 100, 0.0)
    agg["VARIANCE_PCT"] = np.where(agg["CART_SALES"] != 0, agg["VARIANCE"] / agg["CART_SALES"] * 100, 0.0)
    return agg.sort_values("NET_REVENUE", ascending=False)


def store_summary(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate by store — the workhorse table behind the 'kitchen snapshot'.

    Returns one row per store with summed metrics across the filtered months
    and weighted percentage metrics.
    """
    if df.empty:
        return pd.DataFrame()

    agg = (
        df.groupby(["STORE", "CITY"], observed=True)
          .agg(
              NET_REVENUE   =("NET REVENUE",   "sum"),
              KITCHEN_EBITDA=("KITCHEN EBITDA","sum"),
              GROSS_MARGIN  =("GROSS MARGIN",  "sum"),
              VARIANCE      =("VARIANCE",      "sum"),
              CART_SALES    =("CART SALES",    "sum"),
              ORDER_COUNT   =("ORDER COUNT",   "sum"),
              MONTHS        =("MONTH_LABEL",   "nunique"),
          )
          .reset_index()
    )
    agg["GM_PCT"]       = np.where(agg["NET_REVENUE"] != 0, agg["GROSS_MARGIN"]   / agg["NET_REVENUE"] * 100, 0.0)
    agg["EBITDA_PCT"]   = np.where(agg["NET_REVENUE"] != 0, agg["KITCHEN_EBITDA"] / agg["NET_REVENUE"] * 100, 0.0)
    agg["VARIANCE_PCT"] = np.where(agg["CART_SALES"]  != 0, agg["VARIANCE"]       / agg["CART_SALES"]  * 100, 0.0)
    agg["AOV"]          = np.where(agg["ORDER_COUNT"] != 0, agg["NET_REVENUE"] / agg["ORDER_COUNT"], 0.0)
    return agg


# ---------------------------------------------------------------------------
# Dashboard 2 specific pivots
# ---------------------------------------------------------------------------

def variance_by_revenue_summary(
    df: pd.DataFrame,
    month_order_list: list[str],
) -> pd.DataFrame:
    """
    Sub-dashboard 1: average variance % by revenue bucket and month.

    Returned shape: rows = revenue buckets, columns = months (chronological),
    plus a 'Grand total' column with the overall weighted variance %.
    """
    if df.empty:
        return pd.DataFrame()

    # Weighted variance % per (bucket, month).
    grp = df.groupby(["REVENUE BUCKET", "MONTH_LABEL"], observed=True)
    cell = grp.apply(lambda g: _weighted_pct(g, "VARIANCE", "CART SALES"))
    pivot = cell.unstack("MONTH_LABEL")

    # Enforce both axes in template order. `observed=True` may have dropped
    # empty buckets — bring them back as 0 rows so the table is always 5 rows.
    from .data_loader import REVENUE_BUCKETS  # local import avoids cycle
    bucket_order = [b[0] for b in REVENUE_BUCKETS]
    pivot = pivot.reindex(index=bucket_order, columns=month_order_list)

    # Grand-total column: overall weighted variance % per bucket.
    grand = df.groupby("REVENUE BUCKET", observed=True).apply(
        lambda g: _weighted_pct(g, "VARIANCE", "CART SALES")
    ).reindex(bucket_order)
    pivot["Grand total"] = grand

    # Grand-total row: weighted across the whole filtered slice.
    overall_row = {}
    for m in month_order_list:
        sub = df[df["MONTH_LABEL"] == m]
        overall_row[m] = _weighted_pct(sub, "VARIANCE", "CART SALES") if not sub.empty else np.nan
    overall_row["Grand total"] = _weighted_pct(df, "VARIANCE", "CART SALES")
    pivot.loc["Grand total"] = overall_row
    return pivot


def store_count_by_revenue_summary(
    df: pd.DataFrame,
    month_order_list: list[str],
) -> pd.DataFrame:
    """
    Sub-dashboard 2: count of distinct stores per revenue bucket × month.

    Already-applied variance filter is implicit (caller filters df first).
    """
    if df.empty:
        return pd.DataFrame()

    from .data_loader import REVENUE_BUCKETS
    bucket_order = [b[0] for b in REVENUE_BUCKETS]

    pivot = (
        df.groupby(["REVENUE BUCKET", "MONTH_LABEL"], observed=True)["STORE"]
          .nunique()
          .unstack("MONTH_LABEL")
          .reindex(index=bucket_order, columns=month_order_list)
          .fillna(0)
          .astype(int)
    )

    pivot["Grand total"] = pivot.sum(axis=1)
    pivot.loc["Grand total"] = pivot.sum(axis=0)
    return pivot


# ---------------------------------------------------------------------------
# Correlation
# ---------------------------------------------------------------------------

CORRELATION_COLUMNS: list[str] = [
    "ORDER COUNT", "CART SALES", "DISCOUNT", "NET REVENUE",
    "GROSS MARGIN", "KITCHEN EBITDA", "VARIANCE",
    "GM %", "EBITDA %", "VARIANCE %", "DISCOUNT %", "AOV",
]


def correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Pearson correlation across the key numeric drivers."""
    if df.empty:
        return pd.DataFrame()
    return df[CORRELATION_COLUMNS].corr().round(2)
