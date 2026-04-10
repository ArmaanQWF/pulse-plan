"""
charts.py
All Plotly chart builders for PulsePlan dashboards.
Returns go.Figure objects — no Streamlit imports here.
"""

from __future__ import annotations
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots


# ---------------------------------------------------------------------------
# Design tokens
# ---------------------------------------------------------------------------

PALETTE = {
    "bg": "#0F1117",
    "card": "#1A1D27",
    "border": "#2A2D3E",
    "text": "#E8EAF0",
    "muted": "#8B8FA8",
    "accent": "#4C8BF5",
    "green": "#22C55E",
    "red": "#EF4444",
    "amber": "#F59E0B",
    "purple": "#A855F7",
    "base": "#4C8BF5",
    "bull": "#22C55E",
    "bear": "#EF4444",
    "custom": "#A855F7",
}

LAYOUT_BASE = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="'IBM Plex Mono', monospace", color=PALETTE["text"], size=11),
    margin=dict(l=40, r=20, t=40, b=40),
    legend=dict(
        bgcolor="rgba(26,29,39,0.8)",
        bordercolor=PALETTE["border"],
        borderwidth=1,
    ),
    xaxis=dict(
        gridcolor=PALETTE["border"],
        linecolor=PALETTE["border"],
        tickcolor=PALETTE["border"],
    ),
    yaxis=dict(
        gridcolor=PALETTE["border"],
        linecolor=PALETTE["border"],
        tickcolor=PALETTE["border"],
    ),
)


def _apply_layout(fig: go.Figure, title: str = "", height: int = 360) -> go.Figure:
    fig.update_layout(
        **LAYOUT_BASE,
        title=dict(text=title, font=dict(size=13, color=PALETTE["muted"])),
        height=height,
    )
    return fig


# ---------------------------------------------------------------------------
# Executive Overview Charts
# ---------------------------------------------------------------------------

def revenue_trend(df: pd.DataFrame, actuals_df: pd.DataFrame | None = None) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["month"], y=df["revenue"],
        name="Budget", mode="lines+markers",
        line=dict(color=PALETTE["accent"], width=2),
        marker=dict(size=5),
    ))
    if actuals_df is not None and "revenue_actual" in actuals_df.columns:
        mask = actuals_df["revenue_actual"].notna()
        fig.add_trace(go.Scatter(
            x=actuals_df.loc[mask, "month"],
            y=actuals_df.loc[mask, "revenue_actual"],
            name="Actual", mode="lines+markers",
            line=dict(color=PALETTE["green"], width=2, dash="dot"),
            marker=dict(size=6, symbol="diamond"),
        ))
    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return _apply_layout(fig, "Revenue Trend")


def gross_margin_trend(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["month"], y=df["gross_margin_pct"],
        name="Gross Margin %", mode="lines+markers",
        line=dict(color=PALETTE["purple"], width=2),
        fill="tozeroy",
        fillcolor="rgba(168,85,247,0.08)",
        marker=dict(size=5),
    ))
    fig.add_hline(y=70, line_dash="dot", line_color=PALETTE["muted"],
                  annotation_text="70% target", annotation_font_color=PALETTE["muted"])
    fig.update_yaxes(ticksuffix="%")
    return _apply_layout(fig, "Gross Margin %")


def operating_income_bar(df: pd.DataFrame) -> go.Figure:
    colors = [PALETTE["green"] if v >= 0 else PALETTE["red"] for v in df["operating_income"]]
    fig = go.Figure(go.Bar(
        x=df["month"], y=df["operating_income"],
        marker_color=colors,
        name="Operating Income",
        text=df["operating_income"].apply(lambda v: f"${v:,.0f}"),
        textposition="outside",
        textfont=dict(size=9),
    ))
    fig.add_hline(y=0, line_color=PALETTE["border"])
    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return _apply_layout(fig, "Operating Income by Month")


def cash_runway_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["month"], y=df["ending_cash"],
        mode="lines+markers",
        line=dict(color=PALETTE["amber"], width=2.5),
        fill="tozeroy",
        fillcolor="rgba(245,158,11,0.07)",
        name="Ending Cash",
        marker=dict(size=5),
    ))
    fig.add_hline(y=0, line_color=PALETTE["red"], line_dash="dash",
                  annotation_text="Zero cash", annotation_font_color=PALETTE["red"])
    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return _apply_layout(fig, "Cash Balance & Runway")


# ---------------------------------------------------------------------------
# Budget vs Actual
# ---------------------------------------------------------------------------

def bva_bar_chart(df: pd.DataFrame, metric: str = "revenue") -> go.Figure:
    actual_col = f"{metric}_actual"
    mask = df[actual_col].notna() if actual_col in df.columns else pd.Series(False, index=df.index)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["month"], y=df[metric],
        name="Budget",
        marker_color=PALETTE["accent"],
        opacity=0.7,
    ))
    if mask.any():
        fig.add_trace(go.Bar(
            x=df.loc[mask, "month"],
            y=df.loc[mask, actual_col],
            name="Actual",
            marker_color=PALETTE["green"],
            opacity=0.9,
        ))
    fig.update_layout(barmode="group")
    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return _apply_layout(fig, f"{metric.replace('_',' ').title()} — Budget vs Actual")


def variance_waterfall(steps: list[dict]) -> go.Figure:
    """Waterfall chart from build_variance_bridge() output."""
    labels = [s["label"] for s in steps]
    amounts = []
    measures = []
    texts = []

    for s in steps:
        if s["amount"] is None:
            # Final bar — absolute
            amounts.append(s["cumulative"])
            measures.append("total")
            texts.append(f"${s['cumulative']:,.0f}")
        elif s["label"] in ("Budget Op. Income",):
            amounts.append(s["amount"])
            measures.append("absolute")
            texts.append(f"${s['amount']:,.0f}")
        else:
            amounts.append(s["amount"])
            measures.append("relative")
            texts.append(f"${s['amount']:+,.0f}")

    colors = []
    for s in steps:
        if s["type"] == "favorable":
            colors.append(PALETTE["green"])
        elif s["type"] == "unfavorable":
            colors.append(PALETTE["red"])
        else:
            colors.append(PALETTE["accent"])

    fig = go.Figure(go.Waterfall(
        name="Variance Bridge",
        orientation="v",
        measure=measures,
        x=labels,
        y=amounts,
        text=texts,
        textposition="outside",
        connector=dict(line=dict(color=PALETTE["border"], width=1)),
        increasing=dict(marker_color=PALETTE["green"]),
        decreasing=dict(marker_color=PALETTE["red"]),
        totals=dict(marker_color=PALETTE["accent"]),
    ))
    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return _apply_layout(fig, "Variance Bridge — Budget to Actual Operating Income", height=400)


# ---------------------------------------------------------------------------
# Scenario Comparison
# ---------------------------------------------------------------------------

def scenario_comparison_chart(comparison_df: pd.DataFrame) -> go.Figure:
    metrics = ["Total Revenue", "Total Operating Income", "Ending Cash"]
    scenario_colors = {
        "Base Case": PALETTE["base"],
        "Bull Case": PALETTE["bull"],
        "Bear Case": PALETTE["bear"],
        "Custom": PALETTE["custom"],
    }

    fig = make_subplots(
        rows=1, cols=len(metrics),
        subplot_titles=metrics,
    )
    for i, metric in enumerate(metrics, 1):
        for _, row in comparison_df.iterrows():
            color = scenario_colors.get(row["Scenario"], PALETTE["muted"])
            fig.add_trace(go.Bar(
                name=row["Scenario"],
                x=[row["Scenario"]],
                y=[row[metric]],
                marker_color=color,
                showlegend=(i == 1),
                text=[f"${row[metric]:,.0f}"],
                textposition="outside",
                textfont=dict(size=9),
            ), row=1, col=i)

    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return _apply_layout(fig, "Scenario Comparison", height=400)


def scenario_revenue_lines(scenario_dfs: dict[str, pd.DataFrame]) -> go.Figure:
    scenario_colors = {
        "Base Case": PALETTE["base"],
        "Bull Case": PALETTE["bull"],
        "Bear Case": PALETTE["bear"],
        "Custom": PALETTE["custom"],
    }
    fig = go.Figure()
    for name, df in scenario_dfs.items():
        color = scenario_colors.get(name, PALETTE["muted"])
        fig.add_trace(go.Scatter(
            x=df["month"], y=df["revenue"],
            name=name, mode="lines",
            line=dict(color=color, width=2),
        ))
    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return _apply_layout(fig, "Revenue by Scenario")


def scenario_cash_lines(scenario_dfs: dict[str, pd.DataFrame]) -> go.Figure:
    scenario_colors = {
        "Base Case": PALETTE["base"],
        "Bull Case": PALETTE["bull"],
        "Bear Case": PALETTE["bear"],
        "Custom": PALETTE["custom"],
    }
    fig = go.Figure()
    for name, df in scenario_dfs.items():
        color = scenario_colors.get(name, PALETTE["muted"])
        fig.add_trace(go.Scatter(
            x=df["month"], y=df["ending_cash"],
            name=name, mode="lines",
            line=dict(color=color, width=2),
        ))
    fig.add_hline(y=0, line_color=PALETTE["red"], line_dash="dash")
    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return _apply_layout(fig, "Cash Balance by Scenario")


# ---------------------------------------------------------------------------
# KPI & Drivers
# ---------------------------------------------------------------------------

def customer_growth_chart(df: pd.DataFrame) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(
        x=df["month"], y=df["new_customers"],
        name="New Customers",
        marker_color=PALETTE["accent"],
        opacity=0.6,
    ), secondary_y=False)
    fig.add_trace(go.Scatter(
        x=df["month"], y=df["total_customers"],
        name="Total Customers",
        mode="lines+markers",
        line=dict(color=PALETTE["green"], width=2),
        marker=dict(size=5),
    ), secondary_y=True)
    fig.update_yaxes(title_text="New Customers", secondary_y=False)
    fig.update_yaxes(title_text="Total Customers", secondary_y=True)
    return _apply_layout(fig, "Customer Growth", height=360)


def ltv_cac_chart(df: pd.DataFrame) -> go.Figure:
    valid = df.dropna(subset=["ltv_cac_ratio"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=valid["month"], y=valid["ltv_cac_ratio"],
        mode="lines+markers",
        line=dict(color=PALETTE["purple"], width=2),
        marker=dict(size=6),
        name="LTV:CAC",
    ))
    fig.add_hline(y=3, line_dash="dot", line_color=PALETTE["green"],
                  annotation_text="3x benchmark", annotation_font_color=PALETTE["green"])
    fig.add_hline(y=1, line_dash="dot", line_color=PALETTE["red"],
                  annotation_text="1x floor", annotation_font_color=PALETTE["red"])
    return _apply_layout(fig, "LTV:CAC Ratio")


def opex_breakdown_pie(df: pd.DataFrame) -> go.Figure:
    opex_cols = ["payroll", "rent", "software_tools", "marketing_spend", "hosting_cost", "other_opex"]
    labels = ["Payroll", "Rent", "Software", "Marketing", "Hosting", "Other"]
    totals = [df[c].sum() for c in opex_cols]
    colors = [PALETTE["accent"], PALETTE["amber"], PALETTE["purple"],
              PALETTE["green"], PALETTE["red"], PALETTE["muted"]]

    fig = go.Figure(go.Pie(
        labels=labels, values=totals,
        hole=0.5,
        marker=dict(colors=colors),
        textfont=dict(size=11),
    ))
    return _apply_layout(fig, "OpEx Breakdown (Full Period)", height=320)


def sensitivity_bar(sensitivity_df: pd.DataFrame) -> go.Figure:
    colors = [PALETTE["green"] if v >= 0 else PALETTE["red"]
              for v in sensitivity_df["Total Operating Income"]]
    fig = go.Figure(go.Bar(
        x=sensitivity_df["Change %"],
        y=sensitivity_df["Total Operating Income"],
        marker_color=colors,
        text=sensitivity_df["Total Operating Income"].apply(lambda v: f"${v:,.0f}"),
        textposition="outside",
        textfont=dict(size=9),
    ))
    fig.add_hline(y=0, line_color=PALETTE["border"])
    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return _apply_layout(fig, "Sensitivity: Operating Income vs Driver Change")
