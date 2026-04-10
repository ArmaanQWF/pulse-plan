"""
financial_engine.py
Core P&L, cash flow, and KPI calculation engine for PulsePlan.
Driver-based, deterministic. Zero hardcoded totals.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Input dataclasses
# ---------------------------------------------------------------------------

@dataclass
class SaaSDrivers:
    """Monthly SaaS business driver assumptions."""
    leads: float
    conversion_rate: float        # 0–1
    arpu: float                   # average revenue per user / month
    churn_rate: float             # 0–1 monthly churn
    cac: float                    # cost to acquire one customer
    hosting_cost: float           # fixed monthly hosting/infra
    payroll: float                # total monthly payroll
    rent: float                   # monthly rent
    software_tools: float         # SaaS subscriptions / tooling
    marketing_spend: float        # ad / growth spend
    other_opex: float             # catch-all fixed opex
    payment_processing_rate: float = 0.029   # % of revenue (e.g. Stripe 2.9%)
    beginning_cash: float = 100_000.0

    def validate(self) -> None:
        if not (0 <= self.conversion_rate <= 1):
            raise ValueError("conversion_rate must be between 0 and 1")
        if not (0 <= self.churn_rate <= 1):
            raise ValueError("churn_rate must be between 0 and 1")
        if not (0 <= self.payment_processing_rate <= 1):
            raise ValueError("payment_processing_rate must be between 0 and 1")
        for attr in ["arpu", "leads", "cac", "payroll", "marketing_spend"]:
            if getattr(self, attr) < 0:
                raise ValueError(f"{attr} cannot be negative")


@dataclass
class ActualEntry:
    """One month of actuals. All fields optional — partial actuals are valid."""
    month: str                           # "2024-01", "2024-02", etc.
    revenue: Optional[float] = None
    direct_costs: Optional[float] = None
    payroll: Optional[float] = None
    rent: Optional[float] = None
    marketing_spend: Optional[float] = None
    other_opex: Optional[float] = None
    ending_cash: Optional[float] = None
    customers: Optional[float] = None


# ---------------------------------------------------------------------------
# Financial Engine
# ---------------------------------------------------------------------------

class FinancialEngine:
    """
    Builds a monthly P&L + cash flow model from SaaS drivers.
    Supports budget, actuals overlay, rolling forecast, and scenario outputs.
    """

    MONTHS = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ]

    def __init__(
        self,
        drivers: SaaSDrivers,
        n_months: int = 12,
        start_month: int = 1,          # 1 = January
        start_year: int = 2024,
        growth_rate: float = 0.0,      # monthly revenue growth applied to drivers
    ) -> None:
        drivers.validate()
        self.drivers = drivers
        self.n_months = n_months
        self.start_month = start_month
        self.start_year = start_year
        self.growth_rate = growth_rate

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build_budget(self) -> pd.DataFrame:
        """Return full monthly budget P&L + cash table."""
        rows = []
        cum_customers = 0.0
        cash = self.drivers.beginning_cash

        for i in range(self.n_months):
            growth_factor = (1 + self.growth_rate) ** i
            d = self.drivers

            # --- Revenue drivers ---
            leads_i = d.leads * growth_factor
            new_customers = leads_i * d.conversion_rate
            cum_customers = cum_customers * (1 - d.churn_rate) + new_customers
            arpu_i = d.arpu * growth_factor
            revenue = cum_customers * arpu_i

            # --- Direct costs ---
            payment_fees = revenue * d.payment_processing_rate
            cac_spend = new_customers * d.cac
            direct_costs = payment_fees + cac_spend

            gross_profit = round(revenue - direct_costs, 2)
            gross_margin = gross_profit / revenue if revenue > 0 else 0.0

            # --- Operating expenses ---
            payroll_i = d.payroll
            rent_i = d.rent
            software_i = d.software_tools
            marketing_i = d.marketing_spend * growth_factor
            hosting_i = d.hosting_cost
            other_i = d.other_opex

            total_opex = payroll_i + rent_i + software_i + marketing_i + hosting_i + other_i
            operating_income = gross_profit - total_opex

            # --- Cash ---
            cash_inflow = revenue
            cash_outflow = direct_costs + total_opex
            net_burn = cash_inflow - cash_outflow
            ending_cash = cash + net_burn
            cash = ending_cash

            # --- KPIs ---
            ltv = (arpu_i / d.churn_rate) if d.churn_rate > 0 else float("inf")
            ltv_cac = (ltv / d.cac) if d.cac > 0 else float("inf")

            label = self._month_label(i)
            rows.append({
                "month": label,
                "period_index": i,
                # Revenue block
                "leads": round(leads_i, 0),
                "new_customers": round(new_customers, 1),
                "total_customers": round(cum_customers, 1),
                "arpu": round(arpu_i, 2),
                "revenue": round(revenue, 2),
                # Costs
                "payment_fees": round(payment_fees, 2),
                "cac_spend": round(cac_spend, 2),
                "direct_costs": round(direct_costs, 2),
                "gross_profit": round(gross_profit, 2),
                "gross_margin_pct": round(gross_margin * 100, 2),
                # OpEx
                "payroll": round(payroll_i, 2),
                "rent": round(rent_i, 2),
                "software_tools": round(software_i, 2),
                "marketing_spend": round(marketing_i, 2),
                "hosting_cost": round(hosting_i, 2),
                "other_opex": round(other_i, 2),
                "total_opex": round(total_opex, 2),
                # Operating income
                "operating_income": round(operating_income, 2),
                "operating_margin_pct": round((operating_income / revenue * 100) if revenue > 0 else 0, 2),
                # Cash
                "cash_inflow": round(cash_inflow, 2),
                "cash_outflow": round(cash_outflow, 2),
                "net_burn": round(net_burn, 2),
                "ending_cash": round(ending_cash, 2),
                # KPIs
                "ltv": round(ltv, 2) if ltv != float("inf") else None,
                "ltv_cac_ratio": round(ltv_cac, 2) if ltv_cac != float("inf") else None,
                "churn_rate": round(d.churn_rate * 100, 2),
                "conversion_rate": round(d.conversion_rate * 100, 2),
            })

        return pd.DataFrame(rows)

    def overlay_actuals(
        self,
        budget: pd.DataFrame,
        actuals: list[ActualEntry],
    ) -> pd.DataFrame:
        """
        Merge actuals onto budget rows. Actual columns are suffixed _actual.
        Variance columns ($ and %) are computed where both exist.
        """
        df = budget.copy()
        actual_map = {a.month: a for a in actuals}

        actual_revenue, actual_direct, actual_payroll = [], [], []
        actual_rent, actual_marketing, actual_other = [], [], []
        actual_ending_cash, actual_customers = [], []

        for _, row in df.iterrows():
            a = actual_map.get(row["month"])
            actual_revenue.append(a.revenue if a else None)
            actual_direct.append(a.direct_costs if a else None)
            actual_payroll.append(a.payroll if a else None)
            actual_rent.append(a.rent if a else None)
            actual_marketing.append(a.marketing_spend if a else None)
            actual_other.append(a.other_opex if a else None)
            actual_ending_cash.append(a.ending_cash if a else None)
            actual_customers.append(a.customers if a else None)

        df["revenue_actual"] = actual_revenue
        df["direct_costs_actual"] = actual_direct
        df["payroll_actual"] = actual_payroll
        df["rent_actual"] = actual_rent
        df["marketing_spend_actual"] = actual_marketing
        df["other_opex_actual"] = actual_other
        df["ending_cash_actual"] = actual_ending_cash
        df["total_customers_actual"] = actual_customers

        # Compute derived actuals where possible
        df["gross_profit_actual"] = df.apply(
            lambda r: (r["revenue_actual"] - r["direct_costs_actual"])
            if pd.notna(r["revenue_actual"]) and pd.notna(r["direct_costs_actual"])
            else None,
            axis=1,
        )
        df["total_opex_actual"] = df.apply(
            lambda r: _safe_sum(r, ["payroll_actual", "rent_actual",
                                    "marketing_spend_actual", "other_opex_actual"]),
            axis=1,
        )
        df["operating_income_actual"] = df.apply(
            lambda r: (r["gross_profit_actual"] - r["total_opex_actual"])
            if pd.notna(r.get("gross_profit_actual")) and pd.notna(r.get("total_opex_actual"))
            else None,
            axis=1,
        )

        # Variances
        for col in ["revenue", "gross_profit", "total_opex", "operating_income", "ending_cash"]:
            bud_col = col
            act_col = f"{col}_actual"
            var_col = f"{col}_variance"
            var_pct_col = f"{col}_variance_pct"
            if act_col in df.columns:
                df[var_col] = df.apply(
                    lambda r, b=bud_col, a=act_col: (r[a] - r[b])
                    if pd.notna(r[a]) else None,
                    axis=1,
                )
                df[var_pct_col] = df.apply(
                    lambda r, b=bud_col, v=var_col: (r[v] / abs(r[b]) * 100)
                    if pd.notna(r.get(v)) and r[b] != 0 else None,
                    axis=1,
                )

        return df

    def compute_runway(self, budget: pd.DataFrame) -> dict:
        """Return runway in months and break-even month."""
        positive_months = budget[budget["operating_income"] > 0]
        break_even = positive_months["month"].iloc[0] if not positive_months.empty else None

        last_cash = budget["ending_cash"].iloc[-1]
        avg_burn = budget[budget["net_burn"] < 0]["net_burn"].mean()
        runway = round(abs(last_cash / avg_burn), 1) if avg_burn and avg_burn < 0 else None

        return {
            "break_even_month": break_even,
            "runway_months": runway,
            "ending_cash_12m": last_cash,
            "avg_monthly_burn": round(avg_burn, 2) if avg_burn else 0,
        }

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _month_label(self, offset: int) -> str:
        month_num = (self.start_month - 1 + offset) % 12
        year_offset = (self.start_month - 1 + offset) // 12
        year = self.start_year + year_offset
        return f"{self.MONTHS[month_num]} {year}"


def _safe_sum(row: pd.Series, cols: list[str]) -> Optional[float]:
    vals = [row.get(c) for c in cols]
    valid = [v for v in vals if pd.notna(v)]
    return sum(valid) if valid else None


# ---------------------------------------------------------------------------
# Variance bridge builder
# ---------------------------------------------------------------------------

def build_variance_bridge(
    budget_row: pd.Series,
    actual_row: pd.Series,
) -> list[dict]:
    """
    Returns ordered waterfall steps from budget operating income to actual.
    Each step: label, amount, cumulative, type (favorable/unfavorable/neutral).
    """
    steps = []
    cum = budget_row["operating_income"]
    steps.append({"label": "Budget Op. Income", "amount": cum, "cumulative": cum, "type": "neutral"})

    drivers = [
        ("Revenue", "revenue", 1),
        ("Direct Costs", "direct_costs", -1),
        ("Payroll", "payroll", -1),
        ("Rent", "rent", -1),
        ("Marketing Spend", "marketing_spend", -1),
        ("Other OpEx", "other_opex", -1),
    ]

    for label, col, direction in drivers:
        bud_val = budget_row.get(col, 0) or 0
        act_val = actual_row.get(col, bud_val) or bud_val
        raw_var = (act_val - bud_val) * direction  # positive = favorable
        if abs(raw_var) < 0.01:
            continue
        cum += raw_var
        steps.append({
            "label": label,
            "amount": round(raw_var, 2),
            "cumulative": round(cum, 2),
            "type": "favorable" if raw_var >= 0 else "unfavorable",
        })

    steps.append({"label": "Actual Op. Income", "amount": None, "cumulative": round(cum, 2), "type": "neutral"})
    return steps
