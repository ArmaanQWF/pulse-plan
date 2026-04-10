"""
narrative_engine.py
Auto-generates plain-English management summary from budget/variance data.
No LLM dependency — rule-based, deterministic, always accurate.
"""

from __future__ import annotations
import pandas as pd
from typing import Optional


def generate_management_summary(
    budget: pd.DataFrame,
    actuals_df: Optional[pd.DataFrame] = None,
    runway_info: Optional[dict] = None,
    scenario_name: str = "Base Case",
) -> dict[str, str]:
    """
    Returns a dict with keys: headline, performance, forecast, risks, actions.
    Each value is a string of 2–4 sentences.
    """
    last_bud = budget.iloc[-1]
    first_bud = budget.iloc[0]

    rev_total = budget["revenue"].sum()
    rev_growth = (last_bud["revenue"] / first_bud["revenue"] - 1) * 100 if first_bud["revenue"] > 0 else 0
    avg_gm = budget["gross_margin_pct"].mean()
    total_oi = budget["operating_income"].sum()
    ending_cash = last_bud["ending_cash"]
    runway = runway_info.get("runway_months") if runway_info else None
    bep = runway_info.get("break_even_month") if runway_info else None

    # Determine overall health
    if total_oi > 0 and ending_cash > 50_000:
        health = "strong"
    elif total_oi > 0 or ending_cash > 20_000:
        health = "moderate"
    else:
        health = "at risk"

    # Headline
    headline = (
        f"Under the {scenario_name}, the business projects "
        f"{'profitable operations' if total_oi > 0 else 'an operating loss'} "
        f"over the forecast period with {_fmt(rev_total)} in total revenue "
        f"and an average gross margin of {avg_gm:.1f}%. "
        f"Financial health is assessed as {health}."
    )

    # Performance narrative
    perf_lines = [
        f"Revenue is projected to grow {rev_growth:.1f}% from {_fmt(first_bud['revenue'])} "
        f"in month one to {_fmt(last_bud['revenue'])} by month twelve.",
        f"Gross margin averages {avg_gm:.1f}%, reflecting the cost structure of the business model.",
        f"Total operating income over the period is {_fmt(total_oi)}, "
        f"{'indicating the business reaches profitability within the horizon.' if total_oi > 0 else 'indicating the business is not yet profitable.'}",
    ]
    performance = " ".join(perf_lines)

    # Actuals variance summary
    variance_text = ""
    if actuals_df is not None and "revenue_variance" in actuals_df.columns:
        actual_months = actuals_df.dropna(subset=["revenue_actual"])
        if not actual_months.empty:
            last_actual = actual_months.iloc[-1]
            rev_var = last_actual.get("revenue_variance", 0) or 0
            oi_var = last_actual.get("operating_income_variance", 0) or 0
            fav_rev = "favorable" if rev_var >= 0 else "unfavorable"
            fav_oi = "favorable" if oi_var >= 0 else "unfavorable"
            variance_text = (
                f"Most recent actuals show revenue variance of {_fmt(abs(rev_var))} {fav_rev} "
                f"and operating income variance of {_fmt(abs(oi_var))} {fav_oi} vs. budget."
            )

    # Forecast
    forecast_lines = [
        f"Ending cash at month twelve is projected at {_fmt(ending_cash)}.",
    ]
    if runway:
        forecast_lines.append(
            f"At current burn rate, the business has approximately {runway:.1f} months of runway."
        )
    if bep:
        forecast_lines.append(f"Break-even is projected in {bep}.")
    else:
        forecast_lines.append("Break-even is not reached within the current forecast horizon — assumptions should be reviewed.")
    if variance_text:
        forecast_lines.append(variance_text)
    forecast = " ".join(forecast_lines)

    # Risks
    risks = _identify_risks(budget, runway)

    # Actions
    actions = _suggest_actions(budget, runway, avg_gm, total_oi)

    return {
        "headline": headline,
        "performance": performance,
        "forecast": forecast,
        "risks": risks,
        "actions": actions,
    }


def _identify_risks(budget: pd.DataFrame, runway: Optional[float]) -> str:
    risk_items = []

    avg_gm = budget["gross_margin_pct"].mean()
    if avg_gm < 50:
        risk_items.append("gross margins are below 50%, indicating significant direct cost pressure")

    if runway is not None and runway < 6:
        risk_items.append("runway is under 6 months, creating near-term cash risk")

    if budget["churn_rate"].mean() > 5:
        risk_items.append("monthly churn above 5% is compressing the customer base faster than new acquisition can offset")

    negative_months = (budget["operating_income"] < 0).sum()
    if negative_months > 9:
        risk_items.append(f"the business operates at a loss in {negative_months} of 12 months")

    if not risk_items:
        return "No critical risks identified under this scenario. Monitor churn and marketing efficiency as the primary sensitivity drivers."

    risk_str = "; ".join(risk_items)
    return f"Key risks: {risk_str}. These should be monitored closely and tested via scenario planning."


def _suggest_actions(
    budget: pd.DataFrame,
    runway: Optional[float],
    avg_gm: float,
    total_oi: float,
) -> str:
    actions = []

    if avg_gm < 60:
        actions.append("review payment processing and CAC costs to improve gross margin above 60%")
    if total_oi < 0:
        actions.append("prioritize path to operating profitability — consider reducing discretionary opex or accelerating revenue growth assumptions")
    if runway is not None and runway < 9:
        actions.append("pursue revenue acceleration or cost reduction to extend runway beyond 9 months")
    if budget["ltv_cac_ratio"].dropna().mean() < 3:
        actions.append("LTV:CAC ratio is below 3x — optimize acquisition channels or increase ARPU to improve unit economics")

    if not actions:
        return "Business is on track. Focus on maintaining gross margins and monitoring churn against plan each month."

    actions_str = "; ".join(actions)
    return f"Recommended management actions: {actions_str}."


def _fmt(val: float) -> str:
    if abs(val) >= 1_000_000:
        return f"${val/1_000_000:.2f}M"
    if abs(val) >= 1_000:
        return f"${val:,.0f}"
    return f"${val:.2f}"
