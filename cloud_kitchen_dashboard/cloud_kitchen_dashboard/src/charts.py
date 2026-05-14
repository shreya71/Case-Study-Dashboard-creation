"""
Reusable Plotly chart builders.

Each function returns a `plotly.graph_objects.Figure` so callers can either
render with `st.plotly_chart(fig)` or chain further styling. Every figure
applies the same template and palette defined at the top of the module.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------

PRIMARY     = "#FF6B35"   # warm orange
SECONDARY   = "#004E89"   # deep blue
ACCENT_POS  = "#2EC27E"   # green for positive deltas
ACCENT_NEG  = "#E04F5F"   # red for negative deltas
NEUTRAL     = "#6C757D"

CATEGORICAL_PALETTE = [
    "#FF6B35", "#004E89", "#2EC27E", "#F4B400",
    "#9B5DE5", "#00BBF9", "#E04F5F", "#1B998B",
]

_LAYOUT_BASE = dict(
    template="plotly_white",
    font=dict(family="Inter, system-ui, sans-serif", size=12),
    margin=dict(l=40, r=20, t=50, b=40),
    hoverlabel=dict(bgcolor="white", font_size=12),
    legend=dict(orientation="h", y=-0.18, x=0.5, xanchor="center"),
)


def _apply_base(fig: go.Figure, title: str | None = None, height: int = 380) -> go.Figure:
    """Shared post-build styling so charts feel cohesive."""
    layout = dict(_LAYOUT_BASE)
    if title:
        layout["title"] = dict(text=title, font=dict(size=15, color="#1f2937"), x=0.0)
    layout["height"] = height
    fig.update_layout(**layout)
    return fig


# ---------------------------------------------------------------------------
# Trend charts
# ---------------------------------------------------------------------------

def revenue_trend_chart(monthly: pd.DataFrame) -> go.Figure:
    """Revenue + EBITDA over time, with EBITDA % overlay on a secondary axis."""
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=monthly["MONTH_LABEL"], y=monthly["NET REVENUE"],
        name="Net Revenue", marker_color=PRIMARY, opacity=0.85,
        hovertemplate="<b>%{x}</b><br>Net Revenue: ₹%{y:,.0f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=monthly["MONTH_LABEL"], y=monthly["KITCHEN EBITDA"],
        name="EBITDA", mode="lines+markers",
        line=dict(color=SECONDARY, width=3), marker=dict(size=9),
        hovertemplate="<b>%{x}</b><br>EBITDA: ₹%{y:,.0f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=monthly["MONTH_LABEL"], y=monthly["EBITDA %"],
        name="EBITDA %", mode="lines+markers", yaxis="y2",
        line=dict(color=ACCENT_POS, width=2, dash="dot"),
        hovertemplate="<b>%{x}</b><br>EBITDA %: %{y:.1f}%<extra></extra>",
    ))
    fig.update_layout(
        yaxis=dict(title="₹"),
        yaxis2=dict(title="EBITDA %", overlaying="y", side="right",
                    ticksuffix="%", showgrid=False),
    )
    return _apply_base(fig, "Revenue & EBITDA — Monthly Trend", height=400)


def ebitda_analysis_chart(monthly: pd.DataFrame) -> go.Figure:
    """Stacked margins over time: Gross Margin vs EBITDA % gap."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=monthly["MONTH_LABEL"], y=monthly["GM %"],
        name="GM %", mode="lines+markers",
        line=dict(color=PRIMARY, width=3),
        fill="tozeroy", fillcolor="rgba(255,107,53,0.12)",
        hovertemplate="<b>%{x}</b><br>GM %: %{y:.1f}%<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=monthly["MONTH_LABEL"], y=monthly["EBITDA %"],
        name="EBITDA %", mode="lines+markers",
        line=dict(color=SECONDARY, width=3),
        fill="tozeroy", fillcolor="rgba(0,78,137,0.18)",
        hovertemplate="<b>%{x}</b><br>EBITDA %: %{y:.1f}%<extra></extra>",
    ))
    fig.update_layout(yaxis=dict(title="%", ticksuffix="%"))
    return _apply_base(fig, "Margin Funnel — GM % vs EBITDA %", height=380)


# ---------------------------------------------------------------------------
# Comparison charts
# ---------------------------------------------------------------------------

def city_revenue_bar(city_df: pd.DataFrame) -> go.Figure:
    """Net revenue by city with EBITDA % colour-coded."""
    plot_df = city_df.copy()
    plot_df["TEXT"] = plot_df["NET_REVENUE"].apply(lambda v: f"₹{v / 1e7:.2f} Cr")

    fig = px.bar(
        plot_df,
        x="CITY", y="NET_REVENUE", color="EBITDA_PCT",
        color_continuous_scale=[(0, ACCENT_NEG), (0.5, "#F4B400"), (1.0, ACCENT_POS)],
        labels={"NET_REVENUE": "Net Revenue (₹)", "EBITDA_PCT": "EBITDA %"},
        text="TEXT",
    )
    fig.update_traces(
        textposition="outside",
        hovertemplate="<b>%{x}</b><br>Revenue: ₹%{y:,.0f}<br>EBITDA %: %{marker.color:.1f}%<extra></extra>",
    )
    fig.update_layout(coloraxis_colorbar=dict(title="EBITDA %", ticksuffix="%"))
    return _apply_base(fig, "Revenue by City (colour = EBITDA %)", height=380)


def city_store_count_bar(city_df: pd.DataFrame) -> go.Figure:
    """Number of stores per city."""
    fig = px.bar(
        city_df.sort_values("STORE_COUNT", ascending=True),
        x="STORE_COUNT", y="CITY", orientation="h",
        text="STORE_COUNT",
        color="STORE_COUNT", color_continuous_scale="Oranges",
        labels={"STORE_COUNT": "Active Stores", "CITY": ""},
    )
    fig.update_traces(textposition="outside",
                      hovertemplate="<b>%{y}</b><br>Stores: %{x}<extra></extra>")
    fig.update_layout(coloraxis_showscale=False)
    return _apply_base(fig, "Store Count by City", height=380)


def top_bottom_stores(store_df: pd.DataFrame, metric: str, n: int = 10,
                      top: bool = True) -> go.Figure:
    """Horizontal bar of the top-N or bottom-N stores on a chosen metric."""
    label_map = {
        "KITCHEN_EBITDA": "EBITDA (₹)",
        "NET_REVENUE":    "Net Revenue (₹)",
        "EBITDA_PCT":     "EBITDA %",
        "GM_PCT":         "GM %",
        "VARIANCE_PCT":   "Variance %",
    }
    df_sorted = store_df.sort_values(metric, ascending=not top).head(n).copy()
    df_sorted = df_sorted.sort_values(metric, ascending=top)  # for nicer horizontal layout

    is_pct = metric.endswith("_PCT")
    df_sorted["TEXT"] = (
        df_sorted[metric].apply(lambda v: f"{v:.1f}%") if is_pct
        else df_sorted[metric].apply(lambda v: f"₹{v:,.0f}")
    )

    fig = px.bar(
        df_sorted, x=metric, y="STORE", orientation="h",
        color=metric,
        color_continuous_scale="RdYlGn" if top else "RdYlGn_r",
        labels={metric: label_map.get(metric, metric), "STORE": ""},
        text="TEXT",
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(coloraxis_showscale=False)
    direction = "Top" if top else "Bottom"
    return _apply_base(fig, f"{direction} {n} Stores by {label_map.get(metric, metric)}",
                       height=max(360, 28 * n + 80))


def scatter_revenue_vs_ebitda(store_df: pd.DataFrame) -> go.Figure:
    """Scatter of stores: revenue vs EBITDA, sized by orders, coloured by city."""
    fig = px.scatter(
        store_df, x="NET_REVENUE", y="KITCHEN_EBITDA",
        color="CITY", size="ORDER_COUNT", size_max=28,
        hover_name="STORE",
        hover_data={
            "NET_REVENUE": ":,.0f",
            "KITCHEN_EBITDA": ":,.0f",
            "EBITDA_PCT": ":.1f",
            "GM_PCT": ":.1f",
            "ORDER_COUNT": ":,",
            "CITY": True,
        },
        labels={"NET_REVENUE": "Net Revenue (₹)", "KITCHEN_EBITDA": "EBITDA (₹)"},
        color_discrete_sequence=CATEGORICAL_PALETTE,
    )
    # Reference line at EBITDA = 0
    fig.add_hline(y=0, line_dash="dash", line_color=NEUTRAL, opacity=0.6)
    return _apply_base(fig, "Store Scatter — Revenue vs EBITDA (size = orders)", height=450)


def scatter_gm_vs_ebitda_pct(store_df: pd.DataFrame) -> go.Figure:
    """Margin-quality scatter: GM % vs EBITDA %, sized by revenue."""
    fig = px.scatter(
        store_df, x="GM_PCT", y="EBITDA_PCT",
        color="CITY", size="NET_REVENUE", size_max=28,
        hover_name="STORE",
        hover_data={"GM_PCT": ":.1f", "EBITDA_PCT": ":.1f",
                    "NET_REVENUE": ":,.0f", "CITY": True},
        labels={"GM_PCT": "Gross Margin %", "EBITDA_PCT": "EBITDA %"},
        color_discrete_sequence=CATEGORICAL_PALETTE,
    )
    fig.add_hline(y=0, line_dash="dash", line_color=NEUTRAL, opacity=0.6)
    fig.update_xaxes(ticksuffix="%")
    fig.update_yaxes(ticksuffix="%")
    return _apply_base(fig, "Margin Quality — GM % vs EBITDA % (size = revenue)", height=450)


# ---------------------------------------------------------------------------
# Variance charts
# ---------------------------------------------------------------------------

def variance_distribution(df: pd.DataFrame) -> go.Figure:
    """Histogram of variance % across all rows in the filtered slice."""
    fig = px.histogram(
        df, x="VARIANCE %", nbins=40,
        color_discrete_sequence=[PRIMARY],
    )
    fig.update_traces(marker_line_width=0, opacity=0.85,
                      hovertemplate="Variance %: %{x:.2f}%<br>Stores: %{y}<extra></extra>")
    fig.update_xaxes(ticksuffix="%")
    return _apply_base(fig, "Variance % Distribution", height=340)


def variance_by_city_box(df: pd.DataFrame) -> go.Figure:
    """Box plot of variance % by city — quickly spots cities with wide spreads."""
    fig = px.box(
        df, x="CITY", y="VARIANCE %", color="CITY", points="outliers",
        color_discrete_sequence=CATEGORICAL_PALETTE,
    )
    fig.update_yaxes(ticksuffix="%")
    fig.update_layout(showlegend=False)
    return _apply_base(fig, "Variance % Spread by City", height=380)


def variance_revenue_pivot_heatmap(pivot: pd.DataFrame, value_label: str = "%") -> go.Figure:
    """
    Heatmap rendering of the variance × revenue pivot.

    Excludes the 'Grand total' row/col so the colour scale is meaningful.
    """
    if pivot.empty:
        return _apply_base(go.Figure(), "No data")

    body = pivot.drop(index=["Grand total"], errors="ignore") \
                .drop(columns=["Grand total"], errors="ignore")
    z = body.values.astype(float)

    text = np.vectorize(
        lambda v: "" if pd.isna(v)
                  else (f"{v:.2f}%" if value_label == "%" else f"{int(v):,}")
    )(z)

    fig = go.Figure(go.Heatmap(
        z=z, x=list(body.columns), y=list(body.index),
        colorscale="OrRd", text=text, texttemplate="%{text}",
        hovertemplate="<b>%{y}</b><br>%{x}: %{z:.2f}<extra></extra>",
        colorbar=dict(title=value_label),
    ))
    return _apply_base(fig, "Heatmap View", height=360)


# ---------------------------------------------------------------------------
# Correlation
# ---------------------------------------------------------------------------

def correlation_heatmap(corr: pd.DataFrame) -> go.Figure:
    """Pearson correlation heatmap of the key numeric drivers."""
    fig = go.Figure(go.Heatmap(
        z=corr.values, x=list(corr.columns), y=list(corr.index),
        colorscale="RdBu", zmid=0, zmin=-1, zmax=1,
        text=corr.round(2).values, texttemplate="%{text}",
        hovertemplate="<b>%{y} vs %{x}</b><br>r = %{z:.2f}<extra></extra>",
        colorbar=dict(title="r"),
    ))
    return _apply_base(fig, "Correlation Heatmap", height=500)


# ---------------------------------------------------------------------------
# Variance Dashboard 1 chart
# ---------------------------------------------------------------------------

def variance_by_revenue_bar(pivot: pd.DataFrame) -> go.Figure:
    """
    Bar chart equivalent of the 'avg variance % by revenue category' table —
    averaged across the months in the filtered slice.
    """
    if pivot.empty or "Grand total" not in pivot.columns:
        return _apply_base(go.Figure(), "No data")

    body = pivot.drop(index=["Grand total"], errors="ignore")
    x_vals = [str(i) for i in body.index]
    y_vals = body["Grand total"].values

    fig = px.bar(
        x=x_vals, y=y_vals,
        labels={"x": "Revenue Bucket", "y": "Avg Variance %"},
        color=y_vals, color_continuous_scale="OrRd",
        text=[f"{v:.2f}%" if pd.notna(v) else "" for v in y_vals],
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(coloraxis_showscale=False, yaxis=dict(ticksuffix="%"))
    return _apply_base(fig, "Avg Variance % by Revenue Bucket", height=380)
