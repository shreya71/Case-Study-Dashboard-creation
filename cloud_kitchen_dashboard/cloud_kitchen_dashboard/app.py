"""
Cloud Kitchen P&L — Streamlit Dashboard
=======================================

Entry point. Run with:
    streamlit run app.py

Architecture
------------
- src/data_loader.py   ➜ load + preprocess (cached)
- src/metrics.py       ➜ KPIs and aggregations
- src/charts.py        ➜ reusable Plotly figures
- src/ui_components.py ➜ sidebar filters, KPI strip, downloads, table styling

This file is layout + orchestration only. All heavy lifting is delegated.
"""

from __future__ import annotations

import streamlit as st
import pandas as pd

from src.data_loader import load_data, month_order, VARIANCE_BUCKETS, REVENUE_BUCKETS
from src.metrics import (
    compute_kpis, monthly_summary, city_summary, store_summary,
    variance_by_revenue_summary, store_count_by_revenue_summary,
    correlation_matrix,
)
from src import charts
from src.ui_components import (
    build_sidebar_filters, apply_filters,
    render_kpi_strip, download_button, excel_download_button,
    style_store_table, style_variance_pivot, style_store_count_pivot,
)


# ---------------------------------------------------------------------------
# Page config — must be first Streamlit call
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Cloud Kitchen P&L Dashboard",
    page_icon="🍽️",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "About": "Cloud Kitchen P&L Dashboard built with Streamlit + Plotly.",
    },
)


# ---------------------------------------------------------------------------
# Light custom CSS
# ---------------------------------------------------------------------------

st.markdown(
    """
    <style>
    /* Tighter top padding so the title sits close to the top */
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }

    /* Metric cards */
    [data-testid="stMetric"] {
        background: linear-gradient(135deg, #ffffff 0%, #faf7f4 100%);
        padding: 12px 16px;
        border-radius: 12px;
        border: 1px solid #eee2d5;
        box-shadow: 0 1px 2px rgba(0,0,0,0.04);
    }
    [data-testid="stMetricLabel"] { font-weight: 600; color: #6b4f2a; }
    [data-testid="stMetricValue"] { font-weight: 700; }

    /* Section headers */
    h2, h3 { color: #1f2937; }

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] { gap: 4px; }
    .stTabs [data-baseweb="tab"] {
        background: #f7f3ee; border-radius: 8px 8px 0 0;
        padding: 8px 16px; font-weight: 600;
    }
    .stTabs [aria-selected="true"] {
        background: #FF6B35 !important; color: white !important;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #ffffff 0%, #fdf6ee 100%);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

col_title, col_refresh = st.columns([6, 1])
with col_title:
    st.markdown("# 🍽️ Cloud Kitchen — P&L Dashboard")
    st.caption(
        "Interactive view of kitchen-level Profit & Loss with cohort, range and "
        "variance filters. Built on Streamlit + Plotly."
    )
with col_refresh:
    st.write("")  # spacer
    if st.button("🔄 Refresh data", help="Clear cache and reload from Excel"):
        st.cache_data.clear()
        st.rerun()


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

try:
    df = load_data()
except FileNotFoundError as e:
    st.error(str(e))
    st.stop()

months_chrono = month_order(df)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown("## 🍳 Kitchen P&L")
    st.caption(f"📊 **{len(df):,}** store-months loaded")
    st.caption(f"🏪 **{df['STORE'].nunique()}** unique stores · "
               f"🌆 **{df['CITY'].nunique()}** cities · "
               f"🗓️ **{len(months_chrono)}** months")

filters = build_sidebar_filters(df, months_chrono)
df_filtered = apply_filters(df, filters)

with st.sidebar:
    st.markdown("---")
    if len(df_filtered) == 0:
        st.warning(f"⚠️ No rows match current filters")
    else:
        pct = len(df_filtered) / len(df) * 100
        st.success(f"✅ **{len(df_filtered):,}** rows ({pct:.0f}% of total)")


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------

tab1, tab2, tab3 = st.tabs([
    "📊 Dashboard 1 — Kitchen Level P&L",
    "🥫 Dashboard 2 — Variance Level P&L",
    "💡 Extra Insights",
])


# ============================================================================
# DASHBOARD 1 — Kitchen Level P&L
# ============================================================================
with tab1:
    if df_filtered.empty:
        st.warning("No data matches your filters. Try widening them in the sidebar.")
    else:
        # ---------- KPIs --------------------------------------------------
        kpis = compute_kpis(df_filtered)
        render_kpi_strip(kpis)

        st.markdown("---")

        # ---------- Trend row ---------------------------------------------
        monthly = monthly_summary(df_filtered, months_chrono)
        col_a, col_b = st.columns([3, 2])
        with col_a:
            st.plotly_chart(charts.revenue_trend_chart(monthly),
                            use_container_width=True)
        with col_b:
            st.plotly_chart(charts.ebitda_analysis_chart(monthly),
                            use_container_width=True)

        # ---------- City row ----------------------------------------------
        city_df = city_summary(df_filtered)
        col_c, col_d = st.columns(2)
        with col_c:
            st.plotly_chart(charts.city_revenue_bar(city_df),
                            use_container_width=True)
        with col_d:
            st.plotly_chart(charts.city_store_count_bar(city_df),
                            use_container_width=True)

        # ---------- Scatter row -------------------------------------------
        store_df = store_summary(df_filtered)
        col_e, col_f = st.columns(2)
        with col_e:
            st.plotly_chart(charts.scatter_revenue_vs_ebitda(store_df),
                            use_container_width=True)
        with col_f:
            st.plotly_chart(charts.scatter_gm_vs_ebitda_pct(store_df),
                            use_container_width=True)

        # ---------- Top / bottom performers -------------------------------
        st.markdown("### 🏆 Performers")
        perf_col1, perf_col2 = st.columns(2)
        with perf_col1:
            metric_choice = st.selectbox(
                "Rank top stores by",
                options=["EBITDA_PCT", "NET_REVENUE", "KITCHEN_EBITDA", "GM_PCT"],
                format_func=lambda x: {
                    "EBITDA_PCT": "EBITDA %",
                    "NET_REVENUE": "Net Revenue",
                    "KITCHEN_EBITDA": "EBITDA (₹)",
                    "GM_PCT": "GM %",
                }[x],
                key="top_metric",
            )
            top_n = st.slider("How many?", 5, 25, 10, key="top_n")
            st.plotly_chart(
                charts.top_bottom_stores(store_df, metric_choice, n=top_n, top=True),
                use_container_width=True,
            )
        with perf_col2:
            metric_choice_b = st.selectbox(
                "Rank bottom stores by",
                options=["EBITDA_PCT", "NET_REVENUE", "KITCHEN_EBITDA", "VARIANCE_PCT"],
                format_func=lambda x: {
                    "EBITDA_PCT": "EBITDA %",
                    "NET_REVENUE": "Net Revenue",
                    "KITCHEN_EBITDA": "EBITDA (₹)",
                    "VARIANCE_PCT": "Variance % (worst)",
                }[x],
                key="bot_metric",
            )
            bot_n = st.slider("How many?", 5, 25, 10, key="bot_n")
            # For variance, 'bottom' means highest variance (i.e. top=True ranks)
            top_flag = metric_choice_b == "VARIANCE_PCT"
            st.plotly_chart(
                charts.top_bottom_stores(store_df, metric_choice_b, n=bot_n, top=top_flag),
                use_container_width=True,
            )

        # ---------- Variance analysis -------------------------------------
        st.markdown("### 🥫 Variance Analysis")
        var_a, var_b = st.columns(2)
        with var_a:
            st.plotly_chart(charts.variance_distribution(df_filtered),
                            use_container_width=True)
        with var_b:
            st.plotly_chart(charts.variance_by_city_box(df_filtered),
                            use_container_width=True)

        # ---------- Kitchen Snapshot table --------------------------------
        st.markdown("### 🍳 Kitchen Snapshot")
        st.caption("Per-store roll-up across the selected months. "
                   "Conditional formatting highlights margin quality.")

        display_cols = [
            "STORE", "CITY", "NET_REVENUE", "GM_PCT", "GROSS_MARGIN",
            "EBITDA_PCT", "KITCHEN_EBITDA", "VARIANCE_PCT", "VARIANCE",
            "ORDER_COUNT", "AOV",
        ]
        snapshot = store_df[display_cols].sort_values("NET_REVENUE", ascending=False)
        st.dataframe(
            style_store_table(snapshot),
            use_container_width=True, height=420,
        )

        # ---------- Downloads ---------------------------------------------
        dl1, dl2 = st.columns(2)
        with dl1:
            download_button(snapshot, "kitchen_snapshot.csv",
                            label="⬇️ Snapshot (CSV)", key="dl_snap")
        with dl2:
            excel_download_button(
                {
                    "Kitchen Snapshot": snapshot,
                    "Monthly Summary": monthly,
                    "City Summary": city_df,
                    "Filtered Raw": df_filtered,
                },
                filename="kitchen_pnl_report.xlsx",
                label="⬇️ Full Report (Excel)", key="dl_xl",
            )


# ============================================================================
# DASHBOARD 2 — Variance Level P&L
# ============================================================================
with tab2:
    st.markdown("### 🥫 Variance by Revenue Category")
    st.caption("Two pivot views, controlled by a Variance % filter at the top.")

    # ---- Variance category filter (top of dashboard 2) ----
    bucket_labels = [b[0] for b in VARIANCE_BUCKETS]
    selected_variance_buckets = st.multiselect(
        "Variance category",
        options=bucket_labels,
        default=bucket_labels,
        help="Pick one or more variance % buckets to drill into.",
        key="var_buckets",
    )

    # Apply variance filter on top of the sidebar filters
    if selected_variance_buckets:
        df_var = df_filtered[df_filtered["VARIANCE BUCKET"].isin(selected_variance_buckets)]
    else:
        df_var = df_filtered.iloc[0:0]  # empty if user clears all

    if df_var.empty:
        st.warning("No rows match the current variance buckets + sidebar filters.")
    else:
        st.caption(f"📋 Showing **{len(df_var):,}** rows · "
                   f"**{df_var['STORE'].nunique()}** unique stores")

        # ===== Sub-dashboard 1: average variance % by revenue category =====
        st.markdown("#### 📊 Sub-dashboard 1 — Average Variance % by Revenue Category")
        st.caption("Rows: revenue buckets. Columns: months (chronological). "
                   "Values are weighted average variance % (variance ÷ cart sales).")

        var_pivot = variance_by_revenue_summary(df_var, months_chrono)
        st.dataframe(style_variance_pivot(var_pivot),
                     use_container_width=True, height=300)

        st.plotly_chart(charts.variance_by_revenue_bar(var_pivot),
                        use_container_width=True)

        with st.expander("🔥 Heatmap view"):
            st.plotly_chart(
                charts.variance_revenue_pivot_heatmap(var_pivot, value_label="%"),
                use_container_width=True,
            )

        st.markdown("---")

        # ===== Sub-dashboard 2: store count pivot =====
        st.markdown("#### 🏪 Sub-dashboard 2 — Store Count by Revenue Category")
        st.caption("Count of distinct stores per revenue bucket per month, "
                   "filtered by the selected variance categories above.")

        store_pivot = store_count_by_revenue_summary(df_var, months_chrono)
        st.dataframe(style_store_count_pivot(store_pivot),
                     use_container_width=True, height=300)

        with st.expander("🔥 Heatmap view"):
            st.plotly_chart(
                charts.variance_revenue_pivot_heatmap(store_pivot, value_label="stores"),
                use_container_width=True,
            )

        # ---- Downloads ----
        st.markdown("##### Downloads")
        dl_a, dl_b = st.columns(2)
        with dl_a:
            download_button(var_pivot.reset_index(), "variance_pct_by_revenue.csv",
                            label="⬇️ Variance Pivot (CSV)", key="dl_var")
        with dl_b:
            download_button(store_pivot.reset_index(), "store_count_by_revenue.csv",
                            label="⬇️ Store Count Pivot (CSV)", key="dl_sc")


# ============================================================================
# DASHBOARD 3 — Extra insights (bonus)
# ============================================================================
with tab3:
    st.markdown("### 💡 Extra Insights")
    st.caption("Bonus analytics derived from the same filtered slice.")

    if df_filtered.empty:
        st.warning("No data matches your filters.")
    else:
        # Correlation heatmap
        st.markdown("#### 🔗 Correlation between drivers")
        st.caption(
            "How tightly each pair of P&L drivers moves together. "
            "Strong negative correlation between VARIANCE % and EBITDA % is a "
            "leading indicator of margin compression."
        )
        corr = correlation_matrix(df_filtered)
        st.plotly_chart(charts.correlation_heatmap(corr),
                        use_container_width=True)

        st.markdown("---")

        # Zone-wise quick view
        st.markdown("#### 🧭 Zone-wise summary")
        zone_summary = (
            df_filtered.groupby("ZONE MAPPING", observed=True)
                       .agg(
                           Stores       =("STORE",          "nunique"),
                           Revenue      =("NET REVENUE",    "sum"),
                           EBITDA       =("KITCHEN EBITDA", "sum"),
                           Orders       =("ORDER COUNT",    "sum"),
                           Variance     =("VARIANCE",       "sum"),
                           CartSales    =("CART SALES",     "sum"),
                       )
                       .assign(
                           EBITDA_pct  =lambda x: x["EBITDA"]   / x["Revenue"]   * 100,
                           Variance_pct=lambda x: x["Variance"] / x["CartSales"] * 100,
                           AOV         =lambda x: x["Revenue"]  / x["Orders"],
                       )
                       .drop(columns="CartSales")
                       .round(2)
                       .reset_index()
        )
        st.dataframe(zone_summary, use_container_width=True)

        st.markdown("---")

        # Cohort drill-down
        st.markdown("#### 🧪 Cohort-wise EBITDA distribution")
        c1, c2 = st.columns(2)
        with c1:
            cohort_choice = st.selectbox(
                "Cohort dimension",
                ["REVENUE COHORT", "CM COHORT", "EBITDA COHORT", "EBITDA CATEGORY"],
                key="cohort_dim",
            )
        cohort_df = (
            df_filtered.groupby(cohort_choice, observed=True)
                       .agg(Stores=("STORE", "nunique"),
                            Revenue=("NET REVENUE", "sum"),
                            EBITDA=("KITCHEN EBITDA", "sum"))
                       .assign(EBITDA_pct=lambda x: x["EBITDA"] / x["Revenue"] * 100)
                       .reset_index()
        )
        st.dataframe(cohort_df.round(2), use_container_width=True)

        # Plain-text insights
        st.markdown("---")
        st.markdown("#### 📝 Auto-generated observations")
        store_df_full = store_summary(df_filtered)
        if not store_df_full.empty:
            best  = store_df_full.nlargest(1, "EBITDA_PCT").iloc[0]
            worst = store_df_full.nsmallest(1, "EBITDA_PCT").iloc[0]
            high_var = store_df_full.nlargest(1, "VARIANCE_PCT").iloc[0]
            neg_pct = (store_df_full["EBITDA_PCT"] < 0).mean() * 100

            st.markdown(f"""
- 🥇 **Best EBITDA % store**: `{best['STORE']}` ({best['CITY']}) — **{best['EBITDA_PCT']:.1f}%** on ₹{best['NET_REVENUE']/1e7:.2f} Cr revenue
- 🚨 **Worst EBITDA % store**: `{worst['STORE']}` ({worst['CITY']}) — **{worst['EBITDA_PCT']:.1f}%** on ₹{worst['NET_REVENUE']/1e7:.2f} Cr revenue
- 🥫 **Highest food variance**: `{high_var['STORE']}` ({high_var['CITY']}) — **{high_var['VARIANCE_PCT']:.2f}%** of cart
- 📉 **{neg_pct:.1f}%** of stores in the filtered slice are EBITDA-negative
- 🏙️ **Top city by revenue**: `{city_summary(df_filtered).iloc[0]['CITY']}`
""")


# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------

st.markdown("---")
st.caption(
    "Built with Streamlit · Plotly · Pandas. "
    "Cached data layer for sub-second refresh on filter changes."
)
