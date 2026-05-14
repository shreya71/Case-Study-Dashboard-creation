from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd






@dataclass(frozen=True)
class KPIs:
   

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






def _weighted_pct(group: pd.DataFrame, num_col: str, den_col: str) -> float:
    
    den = group[den_col].sum()
    return (group[num_col].sum() / den * 100) if den else 0.0


def monthly_summary(df: pd.DataFrame, month_order_list: list[str]) -> pd.DataFrame:
   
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
          .reindex(month_order_list)  
          .dropna(how="all")
    )

    agg["GM %"]       = np.where(agg["NET REVENUE"] != 0, agg["GROSS MARGIN"]   / agg["NET REVENUE"] * 100, 0.0)
    agg["EBITDA %"]   = np.where(agg["NET REVENUE"] != 0, agg["KITCHEN EBITDA"] / agg["NET REVENUE"] * 100, 0.0)
    agg["VARIANCE %"] = np.where(agg["CART SALES"]  != 0, agg["VARIANCE"]       / agg["CART SALES"]  * 100, 0.0)
    return agg.reset_index()


def city_summary(df: pd.DataFrame) -> pd.DataFrame:
   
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






def variance_by_revenue_summary(
    df: pd.DataFrame,
    month_order_list: list[str],
) -> pd.DataFrame:
   
    if df.empty:
        return pd.DataFrame()

    
    grp = df.groupby(["REVENUE BUCKET", "MONTH_LABEL"], observed=True)
    cell = grp.apply(lambda g: _weighted_pct(g, "VARIANCE", "CART SALES"))
    pivot = cell.unstack("MONTH_LABEL")

    
    
    from .data_loader import REVENUE_BUCKETS  
    bucket_order = [b[0] for b in REVENUE_BUCKETS]
    pivot = pivot.reindex(index=bucket_order, columns=month_order_list)

    
    grand = df.groupby("REVENUE BUCKET", observed=True).apply(
        lambda g: _weighted_pct(g, "VARIANCE", "CART SALES")
    ).reindex(bucket_order)
    pivot["Grand total"] = grand

    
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






CORRELATION_COLUMNS: list[str] = [
    "ORDER COUNT", "CART SALES", "DISCOUNT", "NET REVENUE",
    "GROSS MARGIN", "KITCHEN EBITDA", "VARIANCE",
    "GM %", "EBITDA %", "VARIANCE %", "DISCOUNT %", "AOV",
]


def correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
   
    if df.empty:
        return pd.DataFrame()
    return df[CORRELATION_COLUMNS].corr().round(2)
