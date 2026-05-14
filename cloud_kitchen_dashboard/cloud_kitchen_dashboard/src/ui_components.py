"""
Reusable Streamlit UI components.

Keeps the main `app.py` focused on layout / orchestration by extracting
filter widgets, KPI cards and download utilities into composable functions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO
from typing import Iterable

import pandas as pd
import streamlit as st

from .metrics import KPIs


# ---------------------------------------------------------------------------
# Filter container
# ---------------------------------------------------------------------------

@dataclass
class FilterState:
    """Captured value of every sidebar filter — passed to the filter applier."""
    stores:       list[str]        = field(default_factory=list)
    months:       list[str]        = field(default_factory=list)
    cities:       list[str]        = field(default_factory=list)
    zones:        list[str]        = field(default_factory=list)
    statuses:     list[str]        = field(default_factory=list)
    rev_cohorts:  list[str]        = field(default_factory=list)
    cm_cohorts:   list[str]        = field(default_factory=list)
    ebitda_cats:  list[str]        = field(default_factory=list)
    ebitda_cohorts: list[str]      = field(default_factory=list)
    gm_pct_range:     tuple[float, float] = (0.0, 100.0)
    ebitda_range:     tuple[float, float] = (0.0, 0.0)
    revenue_range:    tuple[float, float] = (0.0, 0.0)
    cm_pct_range:     tuple[float, float] = (-100.0, 100.0)   # for CM% range filter (assignment)


# ---------------------------------------------------------------------------
# Sidebar filter builder
# ---------------------------------------------------------------------------

def _multiselect_all(label: str, options: list, key: str, help_text: str | None = None) -> list:
    """
    Multiselect that defaults to 'all options selected' to keep the dashboard
    populated on first load. Empty selection is treated as 'all' downstream.
    """
    return st.multiselect(
        label, options=options, default=[], key=key,
        placeholder=f"All ({len(options)})", help=help_text,
    )


def build_sidebar_filters(df: pd.DataFrame, month_order: list[str]) -> FilterState:
    """
    Render every sidebar filter and return the captured state.

    All ranges use float() casts because Streamlit's slider raises on numpy
    scalars in some versions.
    """
    st.sidebar.markdown("### 🔍 Filters")
    st.sidebar.caption("Leave a filter empty to mean *all values*.")

    # --- Categorical filters -----------------------------------------------
    stores = _multiselect_all(
        "Store", sorted(df["STORE"].unique().tolist()), key="f_store",
        help_text="Choose one or many kitchens",
    )
    cities = _multiselect_all(
        "City", sorted(df["CITY"].unique().tolist()), key="f_city",
    )
    months = st.sidebar.multiselect(
        "Month", options=month_order, default=[], key="f_month",
        placeholder=f"All ({len(month_order)})",
    )
    zones = _multiselect_all(
        "Zone", sorted(df["ZONE MAPPING"].unique().tolist()), key="f_zone",
    )
    statuses = _multiselect_all(
        "Status", sorted(df["STATUS"].unique().tolist()), key="f_status",
    )

    st.sidebar.markdown("---")
    st.sidebar.markdown("##### Cohorts")
    rev_cohorts = _multiselect_all(
        "Revenue Cohort", sorted(df["REVENUE COHORT"].unique().tolist()), key="f_revcoh",
    )
    cm_cohorts = _multiselect_all(
        "CM Cohort", sorted(df["CM COHORT"].unique().tolist()), key="f_cmcoh",
    )
    ebitda_cats = _multiselect_all(
        "EBITDA Category", sorted(df["EBITDA CATEGORY"].unique().tolist()), key="f_ebitdacat",
    )
    ebitda_cohorts = _multiselect_all(
        "EBITDA Cohort", sorted(df["EBITDA COHORT"].unique().tolist()), key="f_ebitdacoh",
    )

    st.sidebar.markdown("---")
    st.sidebar.markdown("##### Range Filters")

    # --- Range filters -----------------------------------------------------
    gm_min, gm_max = float(df["GM %"].min()), float(df["GM %"].max())
    gm_pct_range = st.sidebar.slider(
        "GM % Range", min_value=round(gm_min, 1), max_value=round(gm_max, 1),
        value=(round(gm_min, 1), round(gm_max, 1)), step=0.5, format="%.1f%%",
        key="f_gmpct",
    )

    eb_min, eb_max = float(df["KITCHEN EBITDA"].min()), float(df["KITCHEN EBITDA"].max())
    ebitda_range = st.sidebar.slider(
        "EBITDA Range (₹)", min_value=eb_min, max_value=eb_max,
        value=(eb_min, eb_max), step=10_000.0, format="₹%.0f", key="f_ebrange",
    )

    rv_min, rv_max = float(df["NET REVENUE"].min()), float(df["NET REVENUE"].max())
    revenue_range = st.sidebar.slider(
        "Net Revenue Range (₹)", min_value=rv_min, max_value=rv_max,
        value=(rv_min, rv_max), step=10_000.0, format="₹%.0f", key="f_rvrange",
    )

    return FilterState(
        stores=stores, months=months, cities=cities, zones=zones, statuses=statuses,
        rev_cohorts=rev_cohorts, cm_cohorts=cm_cohorts,
        ebitda_cats=ebitda_cats, ebitda_cohorts=ebitda_cohorts,
        gm_pct_range=gm_pct_range, ebitda_range=ebitda_range,
        revenue_range=revenue_range,
    )


# ---------------------------------------------------------------------------
# Filter application
# ---------------------------------------------------------------------------

def apply_filters(df: pd.DataFrame, f: FilterState) -> pd.DataFrame:
    """
    Vectorised filter application. Builds a single boolean mask then slices
    once — faster than chained `df = df[df.col.isin(...)]` calls on big data.
    """
    mask = pd.Series(True, index=df.index)

    def _in(col, values):
        nonlocal mask
        if values:  # empty list => 'all'
            mask &= df[col].isin(values)

    _in("STORE",            f.stores)
    _in("CITY",             f.cities)
    _in("MONTH_LABEL",      f.months)
    _in("ZONE MAPPING",     f.zones)
    _in("STATUS",           f.statuses)
    _in("REVENUE COHORT",   f.rev_cohorts)
    _in("CM COHORT",        f.cm_cohorts)
    _in("EBITDA CATEGORY",  f.ebitda_cats)
    _in("EBITDA COHORT",    f.ebitda_cohorts)

    # Range filters
    mask &= df["GM %"].between(*f.gm_pct_range)
    mask &= df["KITCHEN EBITDA"].between(*f.ebitda_range)
    mask &= df["NET REVENUE"].between(*f.revenue_range)

    return df.loc[mask]


# ---------------------------------------------------------------------------
# KPI strip
# ---------------------------------------------------------------------------

def _fmt_inr(v: float) -> str:
    """Indian-style abbreviated currency: ₹12.3 Cr / ₹4.5 L / ₹3,200."""
    a = abs(v)
    if a >= 1e7:
        return f"₹{v / 1e7:.2f} Cr"
    if a >= 1e5:
        return f"₹{v / 1e5:.2f} L"
    if a >= 1e3:
        return f"₹{v / 1e3:.1f}K"
    return f"₹{v:,.0f}"


def render_kpi_strip(kpis: KPIs) -> None:
    """Two-row KPI strip at the top of Dashboard 1."""
    row1 = st.columns(4)
    row1[0].metric("💰 Net Revenue",   _fmt_inr(kpis.total_revenue),
                   help="Sum of NET REVENUE across the filtered slice")
    row1[1].metric("📈 EBITDA",        _fmt_inr(kpis.total_ebitda),
                   delta=f"{kpis.ebitda_pct:.1f}% margin",
                   delta_color="normal" if kpis.ebitda_pct >= 0 else "inverse")
    row1[2].metric("🟢 Gross Margin",  _fmt_inr(kpis.total_gm),
                   delta=f"{kpis.gm_pct:.1f}% margin")
    row1[3].metric("🏪 Active Stores", f"{kpis.store_count:,}")

    row2 = st.columns(4)
    row2[0].metric("🧾 Orders",        f"{kpis.total_orders:,}")
    row2[1].metric("🧮 AOV",           f"₹{kpis.aov:.2f}",
                   help="Average Order Value = Net Revenue / Order Count")
    row2[2].metric("🥫 Variance",      _fmt_inr(kpis.total_variance),
                   delta=f"{kpis.variance_pct:.2f}% of cart",
                   delta_color="inverse")  # higher variance = worse
    row2[3].metric("🏷️ Discount %",    f"{kpis.discount_pct:.1f}%",
                   help="Weighted discount as % of cart sales")


# ---------------------------------------------------------------------------
# Download helpers
# ---------------------------------------------------------------------------

def download_button(
    df: pd.DataFrame, filename: str, label: str = "⬇️ Download data (CSV)",
    key: str | None = None,
) -> None:
    """Render a CSV download button. CSV chosen over Excel for speed + universality."""
    if df.empty:
        st.button(label, disabled=True, key=key)
        return
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=label, data=csv_bytes,
        file_name=filename, mime="text/csv", key=key,
    )


def excel_download_button(
    sheets: dict[str, pd.DataFrame], filename: str, label: str = "⬇️ Download (Excel)",
    key: str | None = None,
) -> None:
    """Multi-sheet Excel download. Sheets dict: name -> DataFrame."""
    if not sheets or all(df.empty for df in sheets.values()):
        st.button(label, disabled=True, key=key)
        return

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for sheet_name, sheet_df in sheets.items():
            sheet_df.to_excel(writer, sheet_name=sheet_name[:31], index=True)
    buffer.seek(0)
    st.download_button(
        label=label, data=buffer.getvalue(),
        file_name=filename,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=key,
    )


# ---------------------------------------------------------------------------
# Styling helpers
# ---------------------------------------------------------------------------

def style_store_table(df: pd.DataFrame) -> pd.io.formats.style.Styler:
    """
    Apply conditional formatting to the store snapshot table.

    - Currency-formatted columns
    - Percentage-formatted columns
    - Green/red gradient on margin columns
    """
    fmt = {
        "NET_REVENUE":    "₹{:,.0f}",
        "GROSS_MARGIN":   "₹{:,.0f}",
        "KITCHEN_EBITDA": "₹{:,.0f}",
        "VARIANCE":       "₹{:,.0f}",
        "CART_SALES":     "₹{:,.0f}",
        "ORDER_COUNT":    "{:,.0f}",
        "AOV":            "₹{:,.2f}",
        "GM_PCT":         "{:.1f}%",
        "EBITDA_PCT":     "{:.1f}%",
        "VARIANCE_PCT":   "{:.2f}%",
    }
    fmt = {k: v for k, v in fmt.items() if k in df.columns}

    styler = df.style.format(fmt, na_rep="—")
    # Gradient on EBITDA % (most important quality signal)
    if "EBITDA_PCT" in df.columns:
        styler = styler.background_gradient(subset=["EBITDA_PCT"], cmap="RdYlGn", vmin=-30, vmax=40)
    if "GM_PCT" in df.columns:
        styler = styler.background_gradient(subset=["GM_PCT"], cmap="RdYlGn", vmin=40, vmax=70)
    if "VARIANCE_PCT" in df.columns:
        styler = styler.background_gradient(subset=["VARIANCE_PCT"], cmap="OrRd")
    return styler


def style_variance_pivot(df: pd.DataFrame) -> pd.io.formats.style.Styler:
    """Format the variance % pivot with a heat gradient."""
    if df.empty:
        return df.style
    styler = df.style.format("{:.2f}%", na_rep="—")
    # Apply heat to body cells only — exclude grand totals
    body_rows = [r for r in df.index if r != "Grand total"]
    body_cols = [c for c in df.columns if c != "Grand total"]
    if body_rows and body_cols:
        styler = styler.background_gradient(cmap="OrRd", subset=(body_rows, body_cols))
    return styler


def style_store_count_pivot(df: pd.DataFrame) -> pd.io.formats.style.Styler:
    """Format the store-count pivot with a cool gradient."""
    if df.empty:
        return df.style
    styler = df.style.format("{:,.0f}", na_rep="—")
    body_rows = [r for r in df.index if r != "Grand total"]
    body_cols = [c for c in df.columns if c != "Grand total"]
    if body_rows and body_cols:
        styler = styler.background_gradient(cmap="Blues", subset=(body_rows, body_cols))
    return styler
