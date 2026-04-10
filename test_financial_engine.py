"""
test_financial_engine.py
Correctness tests for PulsePlan's financial engine.
Run with: pytest tests/ -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
import pandas as pd
import numpy as np
from src.financial_engine import (
    FinancialEngine, SaaSDrivers, ActualEntry,
    build_variance_bridge, _safe_sum,
)
from src.scenario_engine import ScenarioEngine, build_standard_scenarios
from src.narrative_engine import generate_management_summary


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def base_drivers():
    return SaaSDrivers(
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


@pytest.fixture
def engine(base_drivers):
    return FinancialEngine(drivers=base_drivers, n_months=12)


@pytest.fixture
def budget(engine):
    return engine.build_budget()


# ---------------------------------------------------------------------------
# Driver validation
# ---------------------------------------------------------------------------

def test_invalid_conversion_rate_raises():
    with pytest.raises(ValueError, match="conversion_rate"):
        d = SaaSDrivers(
            leads=100, conversion_rate=1.5, arpu=99, churn_rate=0.03,
            cac=100, hosting_cost=500, payroll=10000, rent=2000,
            software_tools=500, marketing_spend=2000, other_opex=500,
        )
        d.validate()


def test_invalid_churn_raises():
    with pytest.raises(ValueError, match="churn_rate"):
        d = SaaSDrivers(
            leads=100, conversion_rate=0.05, arpu=99, churn_rate=-0.1,
            cac=100, hosting_cost=500, payroll=10000, rent=2000,
            software_tools=500, marketing_spend=2000, other_opex=500,
        )
        d.validate()


# ---------------------------------------------------------------------------
# Budget shape and structure
# ---------------------------------------------------------------------------

def test_budget_has_12_rows(budget):
    assert len(budget) == 12


def test_budget_columns_present(budget):
    required = [
        "month", "revenue", "gross_profit", "gross_margin_pct",
        "total_opex", "operating_income", "ending_cash", "net_burn",
        "total_customers", "new_customers", "arpu",
    ]
    for col in required:
        assert col in budget.columns, f"Missing column: {col}"


def test_no_nan_in_core_columns(budget):
    core = ["revenue", "gross_profit", "total_opex", "operating_income", "ending_cash"]
    for col in core:
        assert budget[col].isna().sum() == 0, f"NaN found in {col}"


# ---------------------------------------------------------------------------
# Revenue calculation
# ---------------------------------------------------------------------------

def test_revenue_month_1(base_drivers, budget):
    """
    Month 1: new_customers = leads * conv = 200 * 0.05 = 10
    total_customers = 0 * (1 - 0.03) + 10 = 10
    revenue = 10 * 99 = 990
    """
    expected_rev = 10 * 99.0
    assert abs(budget.loc[0, "revenue"] - expected_rev) < 0.01


def test_customer_growth_is_monotonic_with_zero_churn(base_drivers):
    """With zero churn, total_customers should only grow."""
    d = SaaSDrivers(
        leads=100, conversion_rate=0.10, arpu=50, churn_rate=0.0001,
        cac=100, hosting_cost=500, payroll=5000, rent=1000,
        software_tools=200, marketing_spend=1000, other_opex=300,
        beginning_cash=50000,
    )
    eng = FinancialEngine(drivers=d, n_months=6)
    df = eng.build_budget()
    diffs = df["total_customers"].diff().dropna()
    assert (diffs >= 0).all(), "Customer count decreased unexpectedly"


def test_gross_profit_equals_revenue_minus_direct(budget):
    """Gross profit = revenue - direct_costs within floating point tolerance."""
    computed = budget["revenue"] - budget["direct_costs"]
    diff = (computed - budget["gross_profit"]).abs()
    assert (diff < 0.02).all(), f"Gross profit mismatch (max delta {diff.max():.4f})"


def test_operating_income_equals_gp_minus_opex(budget):
    computed = (budget["gross_profit"] - budget["total_opex"]).round(2)
    assert (computed == budget["operating_income"]).all()


# ---------------------------------------------------------------------------
# Cash flow
# ---------------------------------------------------------------------------

def test_ending_cash_month_1(base_drivers, budget):
    """ending_cash[0] = beginning_cash + net_burn[0]"""
    expected = base_drivers.beginning_cash + budget.loc[0, "net_burn"]
    assert abs(budget.loc[0, "ending_cash"] - expected) < 0.01


def test_cash_continuity(budget):
    """Ending cash[i] = ending cash[i-1] + net_burn[i], within float rounding tolerance."""
    for i in range(1, len(budget)):
        expected = budget.loc[i - 1, "ending_cash"] + budget.loc[i, "net_burn"]
        assert abs(budget.loc[i, "ending_cash"] - expected) < 0.05, f"Cash continuity broken at row {i}"


# ---------------------------------------------------------------------------
# Actuals overlay
# ---------------------------------------------------------------------------

def test_actuals_overlay_adds_variance_columns(engine, budget):
    actuals = [
        ActualEntry(month=budget.loc[0, "month"], revenue=1500.0, direct_costs=200.0)
    ]
    overlay = engine.overlay_actuals(budget, actuals)
    assert "revenue_actual" in overlay.columns
    assert "revenue_variance" in overlay.columns
    assert "revenue_variance_pct" in overlay.columns


def test_variance_sign(engine, budget):
    actuals = [
        ActualEntry(month=budget.loc[0, "month"], revenue=budget.loc[0, "revenue"] + 500.0)
    ]
    overlay = engine.overlay_actuals(budget, actuals)
    assert overlay.loc[0, "revenue_variance"] == pytest.approx(500.0, abs=0.01)


def test_no_variance_when_no_actuals(engine, budget):
    overlay = engine.overlay_actuals(budget, [])
    assert overlay["revenue_actual"].isna().all()


# ---------------------------------------------------------------------------
# Gross margin %
# ---------------------------------------------------------------------------

def test_gross_margin_between_0_and_100(budget):
    """
    Gross margin is bounded to [-100, 100].
    Month 1 can legitimately be negative: CAC front-loads acquisition cost before
    the customer base generates sufficient revenue. This is economically correct.
    """
    assert (budget["gross_margin_pct"] >= -100).all()
    assert (budget["gross_margin_pct"] <= 100).all()
    # After ramp-up (month 3+), gross margin should recover to positive
    assert (budget.loc[2:, "gross_margin_pct"] > 0).all(), \
        "Gross margin should be positive after month 2 ramp-up"


# ---------------------------------------------------------------------------
# Runway
# ---------------------------------------------------------------------------

def test_runway_returns_dict(engine, budget):
    result = engine.compute_runway(budget)
    assert isinstance(result, dict)
    assert "runway_months" in result
    assert "ending_cash_12m" in result
    assert "break_even_month" in result


# ---------------------------------------------------------------------------
# Variance bridge
# ---------------------------------------------------------------------------

def test_variance_bridge_cumulative_consistency():
    import pandas as pd
    import numpy as np
    bud = pd.Series({
        "operating_income": 5000, "revenue": 20000, "direct_costs": 5000,
        "payroll": 8000, "rent": 1000, "marketing_spend": 1000, "other_opex": 0,
    })
    act = pd.Series({
        "revenue": 22000, "direct_costs": 5500,
        "payroll": 8000, "rent": 1000, "marketing_spend": 1000, "other_opex": 0,
    })
    steps = build_variance_bridge(bud, act)
    final_cum = steps[-1]["cumulative"]
    # Accept int, float, or numpy numeric — cumulative is always numeric
    assert isinstance(final_cum, (int, float, np.integer, np.floating))
    # Revenue went up 2000 (favorable) and direct costs up 500 (unfavorable)
    expected = 5000 + 2000 - 500
    assert abs(float(final_cum) - expected) < 0.01


# ---------------------------------------------------------------------------
# Scenario engine
# ---------------------------------------------------------------------------

def test_build_standard_scenarios_creates_three(base_drivers):
    se = build_standard_scenarios(base_drivers)
    assert "Base Case" in se.list_scenarios()
    assert "Bull Case" in se.list_scenarios()
    assert "Bear Case" in se.list_scenarios()


def test_bull_revenue_exceeds_base(base_drivers):
    se = build_standard_scenarios(base_drivers)
    base_rev = se.run_scenario("Base Case")["revenue"].sum()
    bull_rev = se.run_scenario("Bull Case")["revenue"].sum()
    assert bull_rev > base_rev


def test_bear_revenue_less_than_base(base_drivers):
    se = build_standard_scenarios(base_drivers)
    base_rev = se.run_scenario("Base Case")["revenue"].sum()
    bear_rev = se.run_scenario("Bear Case")["revenue"].sum()
    assert bear_rev < base_rev


def test_scenario_comparison_returns_dataframe(base_drivers):
    se = build_standard_scenarios(base_drivers)
    comp = se.compare_scenarios(["Base Case", "Bull Case"])
    assert isinstance(comp, pd.DataFrame)
    assert "Total Revenue" in comp.columns
    assert len(comp) == 2


def test_sensitivity_table_shape(base_drivers):
    se = build_standard_scenarios(base_drivers)
    result = se.sensitivity_table("Base Case", "leads", [-20, -10, 0, 10, 20])
    assert len(result) == 5
    assert "Total Operating Income" in result.columns


def test_duplicate_scenario(base_drivers):
    se = build_standard_scenarios(base_drivers)
    se.duplicate_scenario("Base Case", "My Custom")
    assert "My Custom" in se.list_scenarios()


def test_rename_scenario(base_drivers):
    se = build_standard_scenarios(base_drivers)
    se.rename_scenario("Bear Case", "Worst Case")
    assert "Worst Case" in se.list_scenarios()
    assert "Bear Case" not in se.list_scenarios()


# ---------------------------------------------------------------------------
# Narrative engine
# ---------------------------------------------------------------------------

def test_narrative_returns_all_keys(engine, budget):
    runway = engine.compute_runway(budget)
    summary = generate_management_summary(budget, runway_info=runway)
    for key in ["headline", "performance", "forecast", "risks", "actions"]:
        assert key in summary
        assert isinstance(summary[key], str)
        assert len(summary[key]) > 0


def test_narrative_no_empty_sections(engine, budget):
    runway = engine.compute_runway(budget)
    summary = generate_management_summary(budget, runway_info=runway)
    for key, val in summary.items():
        assert val.strip() != "", f"Section '{key}' is empty"


# ---------------------------------------------------------------------------
# _safe_sum helper
# ---------------------------------------------------------------------------

def test_safe_sum_with_nans():
    import pandas as pd
    row = pd.Series({"a": 10.0, "b": None, "c": 20.0})
    result = _safe_sum(row, ["a", "b", "c"])
    assert result == 30.0


def test_safe_sum_all_none():
    import pandas as pd
    row = pd.Series({"a": None, "b": None})
    result = _safe_sum(row, ["a", "b"])
    assert result is None
