"""
main.py
PulsePlan — Personal FP&A / Business Performance Simulator
Streamlit multi-page dashboard. Single-file entry point.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd
import numpy as np
import io
import copy

from src.financial_engine import FinancialEngine, SaaSDrivers, ActualEntry, build_variance_bridge
from src.scenario_engine import ScenarioEngine, build_standard_scenarios
from src.narrative_engine import generate_management_summary
from src import charts


# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="PulsePlan — FP&A Simulator",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# CSS — finance-dark, IBM Plex Mono, clean card grid
# ---------------------------------------------------------------------------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@300;400;500;600&family=IBM+Plex+Sans:wght@300;400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: 'IBM Plex Sans', sans-serif;
    background-color: #0F1117;
    color: #E8EAF0;
}
.stApp { background-color: #0F1117; }

/* Sidebar */
section[data-testid="stSidebar"] {
    background-color: #1A1D27;
    border-right: 1px solid #2A2D3E;
}
section[data-testid="stSidebar"] .stMarkdown h1,
section[data-testid="stSidebar"] .stMarkdown h2,
section[data-testid="stSidebar"] .stMarkdown h3 {
    color: #E8EAF0;
}

/* Metric cards */
div[data-testid="metric-container"] {
    background-color: #1A1D27;
    border: 1px solid #2A2D3E;
    border-radius: 8px;
    padding: 16px 20px;
}
div[data-testid="metric-container"] label {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 11px;
    letter-spacing: 0.08em;
    color: #8B8FA8;
    text-transform: uppercase;
}
div[data-testid="metric-container"] [data-testid="stMetricValue"] {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 24px;
    font-weight: 600;
    color: #E8EAF0;
}
div[data-testid="metric-container"] [data-testid="stMetricDelta"] {
    font-size: 12px;
}

/* Headers */
h1 { font-family: 'IBM Plex Mono', monospace; color: #E8EAF0; font-weight: 600; }
h2 { font-family: 'IBM Plex Mono', monospace; color: #E8EAF0; font-weight: 500; font-size: 1.1rem; }
h3 { font-family: 'IBM Plex Sans', sans-serif; color: #8B8FA8; font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.1em; font-weight: 400; }

/* Tabs */
button[data-baseweb="tab"] {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 12px;
    color: #8B8FA8;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: #4C8BF5;
    border-bottom-color: #4C8BF5;
}

/* Inputs */
.stNumberInput input, .stSelectbox select, .stSlider {
    background-color: #1A1D27;
    border: 1px solid #2A2D3E;
    color: #E8EAF0;
    font-family: 'IBM Plex Mono', monospace;
}

/* DataFrames */
.stDataFrame { border: 1px solid #2A2D3E; border-radius: 6px; }

/* Dividers */
hr { border-color: #2A2D3E; }

/* Info/warning boxes */
.stAlert {
    background-color: #1A1D27;
    border: 1px solid #2A2D3E;
    border-radius: 6px;
}

/* Badge chips */
.badge-fav {
    display: inline-block;
    background: rgba(34,197,94,0.15);
    color: #22C55E;
    border: 1px solid rgba(34,197,94,0.3);
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-family: 'IBM Plex Mono', monospace;
}
.badge-unfav {
    display: inline-block;
    background: rgba(239,68,68,0.15);
    color: #EF4444;
    border: 1px solid rgba(239,68,68,0.3);
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-family: 'IBM Plex Mono', monospace;
}
.summary-card {
    background: #1A1D27;
    border: 1px solid #2A2D3E;
    border-radius: 8px;
    padding: 20px;
    margin-bottom: 16px;
}
.summary-label {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 10px;
    letter-spacing: 0.12em;
    color: #4C8BF5;
    text-transform: uppercase;
    margin-bottom: 8px;
}
.summary-text {
    font-family: 'IBM Plex Sans', sans-serif;
    font-size: 14px;
    color: #C8CAD8;
    line-height: 1.65;
}
.logo-text {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 22px;
    font-weight: 600;
    color: #4C8BF5;
    letter-spacing: -0.02em;
}
.version-text {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 10px;
    color: #8B8FA8;
}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Session state initialization
# ---------------------------------------------------------------------------

def init_state() -> None:
    if "drivers" not in st.session_state:
        st.session_state.drivers = SaaSDrivers(
            leads=200,
            conversion_rate=0.05,
            arpu=99.0,
            churn_rate=0.03,
            cac=150.0,
            hosting_cost=800.0,
            payroll=12_000.0,
            rent=2_500.0,
            software_tools=600.0,
            marketing_spend=3_000.0,
            other_opex=800.0,
            payment_processing_rate=0.029,
            beginning_cash=100_000.0,
        )
    if "actuals" not in st.session_state:
        st.session_state.actuals = []
    if "n_months" not in st.session_state:
        st.session_state.n_months = 12
    if "start_month" not in st.session_state:
        st.session_state.start_month = 1
    if "start_year" not in st.session_state:
        st.session_state.start_year = 2024
    if "growth_rate" not in st.session_state:
        st.session_state.growth_rate = 0.0
    if "scenario_engine" not in st.session_state:
        st.session_state.scenario_engine = build_standard_scenarios(
            st.session_state.drivers,
            n_months=st.session_state.n_months,
            start_month=st.session_state.start_month,
            start_year=st.session_state.start_year,
        )


init_state()


# ---------------------------------------------------------------------------
# Sidebar — assumptions panel
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown('<div class="logo-text">◈ PulsePlan</div>', unsafe_allow_html=True)
    st.markdown('<div class="version-text">FP&A Simulator v1.0 · SaaS</div>', unsafe_allow_html=True)
    st.markdown("---")

    st.markdown("### ⚙️ Forecast Settings")
    col_a, col_b = st.columns(2)
    with col_a:
        start_month = st.selectbox(
            "Start Month",
            options=list(range(1, 13)),
            format_func=lambda m: ["Jan","Feb","Mar","Apr","May","Jun",
                                   "Jul","Aug","Sep","Oct","Nov","Dec"][m-1],
            index=st.session_state.start_month - 1,
        )
    with col_b:
        start_year = st.number_input("Year", min_value=2020, max_value=2035,
                                     value=st.session_state.start_year)
    n_months = st.selectbox("Horizon", [3, 6, 12], index=2)
    growth_rate = st.slider("Monthly Growth Rate", -5.0, 10.0,
                            value=st.session_state.growth_rate * 100,
                            step=0.5, format="%.1f%%") / 100

    st.markdown("---")
    st.markdown("### 📈 Revenue Drivers")
    leads = st.number_input("Monthly Leads", min_value=0, value=int(st.session_state.drivers.leads), step=10)
    conv = st.slider("Conversion Rate", 0.1, 20.0,
                     value=round(st.session_state.drivers.conversion_rate * 100, 2),
                     step=0.1, format="%.1f%%") / 100
    arpu = st.number_input("ARPU ($/mo)", min_value=1.0, value=st.session_state.drivers.arpu, step=5.0)
    churn = st.slider("Monthly Churn", 0.1, 30.0,
                      value=round(st.session_state.drivers.churn_rate * 100, 2),
                      step=0.1, format="%.1f%%") / 100
    cac = st.number_input("CAC ($)", min_value=0.0, value=st.session_state.drivers.cac, step=10.0)
    payment_rate = st.slider("Payment Processing %", 0.0, 5.0,
                              value=round(st.session_state.drivers.payment_processing_rate * 100, 2),
                              step=0.1, format="%.1f%%") / 100

    st.markdown("### 💸 Operating Expenses")
    payroll = st.number_input("Payroll ($/mo)", min_value=0.0, value=st.session_state.drivers.payroll, step=500.0)
    rent = st.number_input("Rent ($/mo)", min_value=0.0, value=st.session_state.drivers.rent, step=100.0)
    hosting = st.number_input("Hosting ($/mo)", min_value=0.0, value=st.session_state.drivers.hosting_cost, step=50.0)
    software = st.number_input("Software Tools ($/mo)", min_value=0.0, value=st.session_state.drivers.software_tools, step=50.0)
    marketing = st.number_input("Marketing Spend ($/mo)", min_value=0.0, value=st.session_state.drivers.marketing_spend, step=100.0)
    other = st.number_input("Other OpEx ($/mo)", min_value=0.0, value=st.session_state.drivers.other_opex, step=100.0)
    beg_cash = st.number_input("Beginning Cash ($)", min_value=0.0, value=st.session_state.drivers.beginning_cash, step=1000.0)

    if st.button("▶ Apply & Recalculate", use_container_width=True, type="primary"):
        st.session_state.drivers = SaaSDrivers(
            leads=leads, conversion_rate=conv, arpu=arpu,
            churn_rate=churn, cac=cac, hosting_cost=hosting,
            payroll=payroll, rent=rent, software_tools=software,
            marketing_spend=marketing, other_opex=other,
            payment_processing_rate=payment_rate,
            beginning_cash=beg_cash,
        )
        st.session_state.start_month = start_month
        st.session_state.start_year = start_year
        st.session_state.n_months = n_months
        st.session_state.growth_rate = growth_rate
        st.session_state.scenario_engine = build_standard_scenarios(
            st.session_state.drivers,
            n_months=n_months,
            start_month=start_month,
            start_year=start_year,
        )
        st.rerun()

    st.markdown("---")
    st.markdown("### 📂 Upload Actuals (CSV)")
    uploaded = st.file_uploader("sample_actuals.csv", type=["csv"], label_visibility="collapsed")
    if uploaded:
        actuals_csv = pd.read_csv(uploaded)
        actuals_list = []
        for _, row in actuals_csv.iterrows():
            actuals_list.append(ActualEntry(
                month=str(row["month"]),
                revenue=row.get("revenue_actual") if pd.notna(row.get("revenue_actual")) else None,
                direct_costs=row.get("direct_costs_actual") if pd.notna(row.get("direct_costs_actual")) else None,
                payroll=row.get("payroll_actual") if pd.notna(row.get("payroll_actual")) else None,
                rent=row.get("rent_actual") if pd.notna(row.get("rent_actual")) else None,
                marketing_spend=row.get("marketing_spend_actual") if pd.notna(row.get("marketing_spend_actual")) else None,
                other_opex=row.get("other_opex_actual") if pd.notna(row.get("other_opex_actual")) else None,
                ending_cash=row.get("ending_cash_actual") if pd.notna(row.get("ending_cash_actual")) else None,
                customers=row.get("customers_actual") if pd.notna(row.get("customers_actual")) else None,
            ))
        st.session_state.actuals = actuals_list
        st.success(f"Loaded {len([a for a in actuals_list if a.revenue is not None])} months of actuals")


# ---------------------------------------------------------------------------
# Build core model
# ---------------------------------------------------------------------------

engine = FinancialEngine(
    drivers=st.session_state.drivers,
    n_months=st.session_state.n_months,
    growth_rate=st.session_state.growth_rate,
    start_month=st.session_state.start_month,
    start_year=st.session_state.start_year,
)
budget = engine.build_budget()
actuals_overlay = engine.overlay_actuals(budget, st.session_state.actuals) if st.session_state.actuals else None
runway_info = engine.compute_runway(budget)
scenario_engine = st.session_state.scenario_engine


# ---------------------------------------------------------------------------
# Tab navigation
# ---------------------------------------------------------------------------

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "01 · Executive Overview",
    "02 · Budget vs Actual",
    "03 · Scenarios & Forecast",
    "04 · KPIs & Drivers",
    "05 · Management Summary",
])


# ===========================================================================
# TAB 1 — Executive Overview
# ===========================================================================

with tab1:
    st.markdown("## Executive Overview")
    st.markdown(f"<small style='color:#8B8FA8'>Base Case · {st.session_state.n_months}-month horizon · "
                f"Growth rate {st.session_state.growth_rate*100:+.1f}%/mo</small>", unsafe_allow_html=True)
    st.markdown("---")

    # KPI row
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        st.metric("Total Revenue", f"${budget['revenue'].sum():,.0f}")
    with c2:
        st.metric("Avg Gross Margin", f"{budget['gross_margin_pct'].mean():.1f}%")
    with c3:
        st.metric("Total OpEx", f"${budget['total_opex'].sum():,.0f}")
    with c4:
        oi_total = budget["operating_income"].sum()
        st.metric("Total Op. Income", f"${oi_total:,.0f}",
                  delta="Profitable" if oi_total > 0 else "Loss",
                  delta_color="normal" if oi_total > 0 else "inverse")
    with c5:
        st.metric("Ending Cash", f"${budget['ending_cash'].iloc[-1]:,.0f}")
    with c6:
        runway = runway_info.get("runway_months")
        st.metric("Runway", f"{runway:.1f} mo" if runway else "N/A",
                  delta=f"BEP: {runway_info['break_even_month'] or 'N/A'}")

    st.markdown("---")

    # Charts row 1
    col_left, col_right = st.columns(2)
    with col_left:
        st.plotly_chart(
            charts.revenue_trend(budget, actuals_overlay),
            use_container_width=True, config={"displayModeBar": False}
        )
    with col_right:
        st.plotly_chart(
            charts.gross_margin_trend(budget),
            use_container_width=True, config={"displayModeBar": False}
        )

    # Charts row 2
    col_left2, col_right2 = st.columns(2)
    with col_left2:
        st.plotly_chart(
            charts.operating_income_bar(budget),
            use_container_width=True, config={"displayModeBar": False}
        )
    with col_right2:
        st.plotly_chart(
            charts.cash_runway_chart(budget),
            use_container_width=True, config={"displayModeBar": False}
        )

    # Summary table
    st.markdown("### Monthly P&L Summary")
    display_cols = ["month", "total_customers", "revenue", "gross_profit",
                    "gross_margin_pct", "total_opex", "operating_income",
                    "net_burn", "ending_cash"]
    disp = budget[display_cols].copy()
    disp.columns = ["Month", "Customers", "Revenue", "Gross Profit",
                    "GM %", "Total OpEx", "Op. Income", "Net Burn", "Ending Cash"]

    def style_oi(val):
        if isinstance(val, (int, float)):
            color = "#22C55E" if val >= 0 else "#EF4444"
            return f"color: {color}"
        return ""

    styled = (
        disp.style
        .format({
            "Revenue": "${:,.0f}", "Gross Profit": "${:,.0f}", "GM %": "{:.1f}%",
            "Total OpEx": "${:,.0f}", "Op. Income": "${:,.0f}",
            "Net Burn": "${:,.0f}", "Ending Cash": "${:,.0f}",
            "Customers": "{:.0f}",
        })
        .applymap(style_oi, subset=["Op. Income", "Net Burn"])
        .set_table_styles([
            {"selector": "th", "props": [("background-color", "#1A1D27"),
                                          ("color", "#8B8FA8"),
                                          ("font-family", "IBM Plex Mono"),
                                          ("font-size", "11px")]},
            {"selector": "td", "props": [("font-family", "IBM Plex Mono"),
                                          ("font-size", "12px")]},
        ])
    )
    st.dataframe(styled, use_container_width=True, height=380)

    # Export
    csv_buf = io.StringIO()
    budget.to_csv(csv_buf, index=False)
    st.download_button(
        "⬇ Export Budget CSV",
        data=csv_buf.getvalue(),
        file_name="pulseplan_budget.csv",
        mime="text/csv",
    )


# ===========================================================================
# TAB 2 — Budget vs Actual
# ===========================================================================

with tab2:
    st.markdown("## Budget vs Actual")

    if not st.session_state.actuals:
        st.info("No actuals loaded. Upload a CSV from the sidebar to see variance analysis. "
                "Use **data/sample_actuals.csv** as the template.")
        st.markdown("**Expected CSV columns:** month, revenue_actual, direct_costs_actual, "
                    "payroll_actual, rent_actual, marketing_spend_actual, other_opex_actual, "
                    "ending_cash_actual, customers_actual")

        # Show sample data structure
        sample = pd.read_csv(os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "sample_actuals.csv"))
        st.dataframe(sample, use_container_width=True)
    else:
        df = actuals_overlay
        actual_months_mask = df["revenue_actual"].notna()
        n_actual = actual_months_mask.sum()
        st.markdown(f"<small style='color:#8B8FA8'>{n_actual} months of actuals loaded</small>", unsafe_allow_html=True)
        st.markdown("---")

        metric_sel = st.selectbox(
            "Metric to Analyze",
            ["revenue", "gross_profit", "total_opex", "operating_income"],
            format_func=lambda x: x.replace("_", " ").title(),
        )

        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(
                charts.bva_bar_chart(df, metric_sel),
                use_container_width=True, config={"displayModeBar": False}
            )

        with col2:
            # Variance bridge for last actual month
            actual_rows = df[actual_months_mask]
            if not actual_rows.empty:
                last_idx = actual_rows.index[-1]
                bud_row = budget.iloc[last_idx]
                act_row = actual_rows.iloc[-1]
                steps = build_variance_bridge(bud_row, act_row)
                st.plotly_chart(
                    charts.variance_waterfall(steps),
                    use_container_width=True, config={"displayModeBar": False}
                )

        st.markdown("---")
        st.markdown("### Variance Table")

        var_display = df[["month", "revenue", "revenue_actual", "revenue_variance",
                           "revenue_variance_pct", "gross_profit", "gross_profit_actual",
                           "gross_profit_variance", "operating_income",
                           "operating_income_actual", "operating_income_variance"]].copy()
        var_display.columns = [
            "Month", "Rev Budget", "Rev Actual", "Rev Var $", "Rev Var %",
            "GP Budget", "GP Actual", "GP Var $",
            "OI Budget", "OI Actual", "OI Var $"
        ]

        def style_var(val):
            if isinstance(val, (int, float)) and not pd.isna(val):
                return f"color: {'#22C55E' if val >= 0 else '#EF4444'}"
            return "color: #8B8FA8"

        styled_var = (
            var_display.style
            .format({
                "Rev Budget": "${:,.0f}", "Rev Actual": lambda v: f"${v:,.0f}" if pd.notna(v) else "—",
                "Rev Var $": lambda v: f"${v:,.0f}" if pd.notna(v) else "—",
                "Rev Var %": lambda v: f"{v:+.1f}%" if pd.notna(v) else "—",
                "GP Budget": "${:,.0f}", "GP Actual": lambda v: f"${v:,.0f}" if pd.notna(v) else "—",
                "GP Var $": lambda v: f"${v:,.0f}" if pd.notna(v) else "—",
                "OI Budget": "${:,.0f}", "OI Actual": lambda v: f"${v:,.0f}" if pd.notna(v) else "—",
                "OI Var $": lambda v: f"${v:,.0f}" if pd.notna(v) else "—",
            })
            .applymap(style_var, subset=["Rev Var $", "Rev Var %", "GP Var $", "OI Var $"])
        )
        st.dataframe(styled_var, use_container_width=True, height=420)


# ===========================================================================
# TAB 3 — Scenarios & Forecast
# ===========================================================================

with tab3:
    st.markdown("## Scenarios & Forecast")
    st.markdown("---")

    # Custom scenario builder
    with st.expander("➕ Add / Modify Custom Scenario", expanded=False):
        st.markdown("Tweak assumptions from the Base Case to create a custom scenario.")
        col_s1, col_s2, col_s3 = st.columns(3)
        with col_s1:
            s_leads = st.number_input("Leads", value=int(st.session_state.drivers.leads), key="s_leads")
            s_conv = st.slider("Conversion %", 0.1, 20.0,
                               value=round(st.session_state.drivers.conversion_rate * 100, 1),
                               step=0.1, key="s_conv") / 100
            s_arpu = st.number_input("ARPU", value=st.session_state.drivers.arpu, key="s_arpu")
        with col_s2:
            s_churn = st.slider("Churn %", 0.1, 30.0,
                                value=round(st.session_state.drivers.churn_rate * 100, 1),
                                step=0.1, key="s_churn") / 100
            s_marketing = st.number_input("Marketing $", value=st.session_state.drivers.marketing_spend, key="s_mktg")
            s_cac = st.number_input("CAC $", value=st.session_state.drivers.cac, key="s_cac")
        with col_s3:
            s_payroll = st.number_input("Payroll $", value=st.session_state.drivers.payroll, key="s_pay")
            s_growth = st.slider("Growth Rate %/mo", -5.0, 10.0, 0.0, 0.5, key="s_gr") / 100
            s_name = st.text_input("Scenario Name", value="Custom", key="s_name")

        if st.button("💾 Save Scenario", key="save_scenario"):
            custom_drivers = copy.deepcopy(st.session_state.drivers)
            custom_drivers.leads = s_leads
            custom_drivers.conversion_rate = s_conv
            custom_drivers.arpu = s_arpu
            custom_drivers.churn_rate = s_churn
            custom_drivers.marketing_spend = s_marketing
            custom_drivers.cac = s_cac
            custom_drivers.payroll = s_payroll
            scenario_engine.add_scenario(
                s_name, custom_drivers,
                growth_rate=s_growth,
                n_months=st.session_state.n_months,
                start_month=st.session_state.start_month,
                start_year=st.session_state.start_year,
            )
            st.success(f"Scenario '{s_name}' saved.")
            st.rerun()

    st.markdown("---")

    # Scenario comparison
    available = scenario_engine.list_scenarios()
    selected = st.multiselect("Compare Scenarios", available, default=available[:3])

    if selected:
        comparison_df = scenario_engine.compare_scenarios(selected)
        st.plotly_chart(
            charts.scenario_comparison_chart(comparison_df),
            use_container_width=True, config={"displayModeBar": False}
        )

        col_r1, col_r2 = st.columns(2)
        scenario_dfs = {name: scenario_engine.run_scenario(name) for name in selected}
        with col_r1:
            st.plotly_chart(
                charts.scenario_revenue_lines(scenario_dfs),
                use_container_width=True, config={"displayModeBar": False}
            )
        with col_r2:
            st.plotly_chart(
                charts.scenario_cash_lines(scenario_dfs),
                use_container_width=True, config={"displayModeBar": False}
            )

        st.markdown("### Scenario Summary Table")
        st.dataframe(
            comparison_df.style.format({
                "Total Revenue": "${:,.0f}",
                "Avg Gross Margin %": "{:.1f}%",
                "Total Operating Income": "${:,.0f}",
                "Ending Cash": "${:,.0f}",
                "Avg Monthly Burn": "${:,.0f}",
            }),
            use_container_width=True,
        )

    st.markdown("---")
    st.markdown("### 🎛 Sensitivity Analysis")

    sens_scenario = st.selectbox("Base Scenario for Sensitivity", available, key="sens_sc")
    sens_driver = st.selectbox(
        "Driver to Vary",
        ["leads", "arpu", "churn_rate", "conversion_rate", "marketing_spend", "payroll", "cac"],
        format_func=lambda x: x.replace("_", " ").title(),
        key="sens_drv",
    )
    if st.button("Run Sensitivity", key="run_sens"):
        sens_df = scenario_engine.sensitivity_table(
            sens_scenario,
            sens_driver,
            pct_changes=[-30, -20, -10, -5, 0, 5, 10, 20, 30],
        )
        st.plotly_chart(
            charts.sensitivity_bar(sens_df),
            use_container_width=True, config={"displayModeBar": False}
        )
        st.dataframe(
            sens_df.style.format({
                "Total Operating Income": "${:,.0f}",
                "Ending Cash": "${:,.0f}",
                "Avg Gross Margin %": "{:.1f}%",
            }),
            use_container_width=True,
        )


# ===========================================================================
# TAB 4 — KPIs & Drivers
# ===========================================================================

with tab4:
    st.markdown("## KPIs & Drivers")
    st.markdown("---")

    d = st.session_state.drivers

    # Driver snapshot
    st.markdown("### Current Driver Assumptions")
    kpi_cols = st.columns(4)
    kpis = [
        ("Monthly Leads", f"{d.leads:,.0f}", None),
        ("Conversion Rate", f"{d.conversion_rate*100:.1f}%", None),
        ("ARPU", f"${d.arpu:,.0f}", None),
        ("Monthly Churn", f"{d.churn_rate*100:.1f}%", None),
        ("CAC", f"${d.cac:,.0f}", None),
        ("Payroll", f"${d.payroll:,.0f}", None),
        ("Marketing", f"${d.marketing_spend:,.0f}", None),
        ("Beginning Cash", f"${d.beginning_cash:,.0f}", None),
    ]
    for i, (label, value, delta) in enumerate(kpis):
        with kpi_cols[i % 4]:
            st.metric(label, value, delta)

    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(
            charts.customer_growth_chart(budget),
            use_container_width=True, config={"displayModeBar": False}
        )
    with col2:
        st.plotly_chart(
            charts.ltv_cac_chart(budget),
            use_container_width=True, config={"displayModeBar": False}
        )

    col3, col4 = st.columns(2)
    with col3:
        st.plotly_chart(
            charts.opex_breakdown_pie(budget),
            use_container_width=True, config={"displayModeBar": False}
        )
    with col4:
        st.markdown("### Unit Economics")
        ltv = (d.arpu / d.churn_rate) if d.churn_rate > 0 else float("inf")
        ltv_cac = (ltv / d.cac) if d.cac > 0 else float("inf")
        payback = (d.cac / d.arpu) if d.arpu > 0 else float("inf")

        ue_df = pd.DataFrame({
            "Metric": ["LTV", "CAC", "LTV:CAC", "CAC Payback (months)",
                        "Gross Margin %", "Churn Rate"],
            "Value": [
                f"${ltv:,.0f}" if ltv != float("inf") else "∞",
                f"${d.cac:,.0f}",
                f"{ltv_cac:.1f}x" if ltv_cac != float("inf") else "∞",
                f"{payback:.1f} mo" if payback != float("inf") else "∞",
                f"{budget['gross_margin_pct'].mean():.1f}%",
                f"{d.churn_rate*100:.1f}%",
            ],
            "Benchmark": ["—", "—", "> 3x (good)", "< 12 mo (good)",
                          "> 60% (SaaS)", "< 5% (good)"],
        })
        st.dataframe(ue_df, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.markdown("### Full Driver Table")
    st.dataframe(
        budget[["month", "leads", "new_customers", "total_customers",
                "arpu", "churn_rate", "conversion_rate",
                "ltv", "ltv_cac_ratio"]].style.format({
            "leads": "{:.0f}", "new_customers": "{:.1f}", "total_customers": "{:.1f}",
            "arpu": "${:.2f}", "churn_rate": "{:.1f}%", "conversion_rate": "{:.1f}%",
            "ltv": lambda v: f"${v:,.0f}" if v else "—",
            "ltv_cac_ratio": lambda v: f"{v:.2f}x" if v else "—",
        }),
        use_container_width=True,
    )


# ===========================================================================
# TAB 5 — Management Summary
# ===========================================================================

with tab5:
    st.markdown("## Management Summary")
    st.markdown("<small style='color:#8B8FA8'>Auto-generated from current model assumptions. "
                "Updates when assumptions change.</small>", unsafe_allow_html=True)
    st.markdown("---")

    summary = generate_management_summary(
        budget=budget,
        actuals_df=actuals_overlay,
        runway_info=runway_info,
        scenario_name="Base Case",
    )

    sections = [
        ("HEADLINE", summary["headline"], "📌"),
        ("PERFORMANCE", summary["performance"], "📊"),
        ("FORECAST & CASH", summary["forecast"], "💵"),
        ("RISKS", summary["risks"], "⚠️"),
        ("RECOMMENDED ACTIONS", summary["actions"], "✅"),
    ]

    for label, text, icon in sections:
        st.markdown(f"""
        <div class="summary-card">
            <div class="summary-label">{icon} {label}</div>
            <div class="summary-text">{text}</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### Period Snapshot")

    snap_cols = st.columns(4)
    snap_data = [
        ("Forecast Period", f"{budget['month'].iloc[0]} – {budget['month'].iloc[-1]}"),
        ("Total Revenue", f"${budget['revenue'].sum():,.0f}"),
        ("Total Gross Profit", f"${budget['gross_profit'].sum():,.0f}"),
        ("Total OpEx", f"${budget['total_opex'].sum():,.0f}"),
        ("Total Op. Income", f"${budget['operating_income'].sum():,.0f}"),
        ("Peak Monthly Revenue", f"${budget['revenue'].max():,.0f}"),
        ("Peak Customers", f"{budget['total_customers'].max():,.0f}"),
        ("Ending Cash", f"${budget['ending_cash'].iloc[-1]:,.0f}"),
    ]
    for i, (label, val) in enumerate(snap_data):
        with snap_cols[i % 4]:
            st.metric(label, val)

    # Export summary
    summary_text = "\n\n".join([f"### {s[0]}\n{s[1]}" for s in sections])
    st.download_button(
        "⬇ Export Management Summary (TXT)",
        data=summary_text,
        file_name="pulseplan_management_summary.txt",
        mime="text/plain",
    )
