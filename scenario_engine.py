"""
scenario_engine.py
Manages named scenarios and cross-scenario comparison outputs.
"""

from __future__ import annotations
import copy
import pandas as pd
from dataclasses import asdict
from src.financial_engine import FinancialEngine, SaaSDrivers


class ScenarioEngine:
    """
    Stores named scenarios (Base / Bull / Bear / Custom).
    Each scenario is a SaaSDrivers config + optional growth_rate override.
    """

    def __init__(self) -> None:
        self._scenarios: dict[str, dict] = {}

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def add_scenario(
        self,
        name: str,
        drivers: SaaSDrivers,
        growth_rate: float = 0.0,
        n_months: int = 12,
        start_month: int = 1,
        start_year: int = 2024,
    ) -> None:
        self._scenarios[name] = {
            "drivers": copy.deepcopy(drivers),
            "growth_rate": growth_rate,
            "n_months": n_months,
            "start_month": start_month,
            "start_year": start_year,
        }

    def duplicate_scenario(self, source: str, new_name: str) -> None:
        if source not in self._scenarios:
            raise KeyError(f"Scenario '{source}' not found.")
        self._scenarios[new_name] = copy.deepcopy(self._scenarios[source])

    def rename_scenario(self, old_name: str, new_name: str) -> None:
        if old_name not in self._scenarios:
            raise KeyError(f"Scenario '{old_name}' not found.")
        self._scenarios[new_name] = self._scenarios.pop(old_name)

    def remove_scenario(self, name: str) -> None:
        self._scenarios.pop(name, None)

    def list_scenarios(self) -> list[str]:
        return list(self._scenarios.keys())

    def get_drivers(self, name: str) -> SaaSDrivers:
        return copy.deepcopy(self._scenarios[name]["drivers"])

    def update_drivers(self, name: str, **kwargs) -> None:
        """Patch specific driver fields on a scenario."""
        if name not in self._scenarios:
            raise KeyError(f"Scenario '{name}' not found.")
        d = self._scenarios[name]["drivers"]
        for k, v in kwargs.items():
            if hasattr(d, k):
                setattr(d, k, v)
            else:
                raise AttributeError(f"SaaSDrivers has no attribute '{k}'")
        d.validate()

    # ------------------------------------------------------------------
    # Outputs
    # ------------------------------------------------------------------

    def run_scenario(self, name: str) -> pd.DataFrame:
        cfg = self._scenarios[name]
        engine = FinancialEngine(
            drivers=cfg["drivers"],
            n_months=cfg["n_months"],
            growth_rate=cfg["growth_rate"],
            start_month=cfg["start_month"],
            start_year=cfg["start_year"],
        )
        return engine.build_budget()

    def compare_scenarios(self, names: list[str]) -> pd.DataFrame:
        """
        Returns a wide comparison table.
        Columns: scenario, total_revenue, avg_gross_margin_pct,
                 total_operating_income, ending_cash, runway_months, break_even_month
        """
        rows = []
        for name in names:
            if name not in self._scenarios:
                continue
            cfg = self._scenarios[name]
            engine = FinancialEngine(
                drivers=cfg["drivers"],
                n_months=cfg["n_months"],
                growth_rate=cfg["growth_rate"],
                start_month=cfg["start_month"],
                start_year=cfg["start_year"],
            )
            df = engine.build_budget()
            runway_info = engine.compute_runway(df)

            rows.append({
                "Scenario": name,
                "Total Revenue": round(df["revenue"].sum(), 0),
                "Avg Gross Margin %": round(df["gross_margin_pct"].mean(), 1),
                "Total Operating Income": round(df["operating_income"].sum(), 0),
                "Ending Cash": round(df["ending_cash"].iloc[-1], 0),
                "Avg Monthly Burn": runway_info["avg_monthly_burn"],
                "Runway (months)": runway_info["runway_months"],
                "Break-Even Month": runway_info["break_even_month"] or "Not reached",
            })

        return pd.DataFrame(rows)

    def sensitivity_table(
        self,
        base_name: str,
        driver: str,
        pct_changes: list[float],
    ) -> pd.DataFrame:
        """
        One-way sensitivity: vary a single driver by % deltas,
        return impact on operating income and ending cash.
        """
        if base_name not in self._scenarios:
            raise KeyError(f"Scenario '{base_name}' not found.")

        base_cfg = self._scenarios[base_name]
        base_val = getattr(base_cfg["drivers"], driver)
        rows = []

        for pct in pct_changes:
            trial_drivers = copy.deepcopy(base_cfg["drivers"])
            new_val = base_val * (1 + pct / 100)
            setattr(trial_drivers, driver, new_val)
            trial_drivers.validate()

            engine = FinancialEngine(
                drivers=trial_drivers,
                n_months=base_cfg["n_months"],
                growth_rate=base_cfg["growth_rate"],
                start_month=base_cfg["start_month"],
                start_year=base_cfg["start_year"],
            )
            df = engine.build_budget()
            rows.append({
                "Driver": driver,
                "Change %": f"{pct:+.0f}%",
                "Driver Value": round(new_val, 4),
                "Total Operating Income": round(df["operating_income"].sum(), 0),
                "Ending Cash": round(df["ending_cash"].iloc[-1], 0),
                "Avg Gross Margin %": round(df["gross_margin_pct"].mean(), 1),
            })

        return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Factory: create standard Base / Bull / Bear from a base drivers object
# ---------------------------------------------------------------------------

def build_standard_scenarios(
    base_drivers: SaaSDrivers,
    n_months: int = 12,
    start_month: int = 1,
    start_year: int = 2024,
) -> ScenarioEngine:
    engine = ScenarioEngine()

    # Base
    engine.add_scenario("Base Case", base_drivers, growth_rate=0.0,
                        n_months=n_months, start_month=start_month, start_year=start_year)

    # Bull: +15% leads, +10% ARPU, -20% churn, +20% marketing
    bull = copy.deepcopy(base_drivers)
    bull.leads *= 1.15
    bull.arpu *= 1.10
    bull.churn_rate = max(0.001, bull.churn_rate * 0.80)
    bull.marketing_spend *= 1.20
    engine.add_scenario("Bull Case", bull, growth_rate=0.02,
                        n_months=n_months, start_month=start_month, start_year=start_year)

    # Bear: -20% leads, -10% ARPU, +30% churn, +10% costs
    bear = copy.deepcopy(base_drivers)
    bear.leads *= 0.80
    bear.arpu *= 0.90
    bear.churn_rate = min(0.50, bear.churn_rate * 1.30)
    bear.payroll *= 1.10
    engine.add_scenario("Bear Case", bear, growth_rate=-0.01,
                        n_months=n_months, start_month=start_month, start_year=start_year)

    return engine
