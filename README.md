# ◈ PulsePlan — Personal FP&A / Business Performance Simulator

> A lightweight FP&A simulation platform that gives founders, operators, and finance analysts decision-ready financial visibility without enterprise software complexity.

---

## Overview

PulsePlan combines **budgeting**, **variance analysis**, **rolling forecasts**, and **scenario modeling** into a single Streamlit application. It behaves like a mini FP&A function for a SaaS business — answering the questions a CFO or finance analyst would ask: *What happens to cash if sales drop 12%? When do we break even? Which cost category is creating the largest unfavorable variance?*

Built as a portfolio project to demonstrate real-world FP&A thinking: driver-based modeling, cash-awareness, scenario planning, and management reporting — not just charting history.

---

## Features

- **Driver-based financial engine** — Revenue, COGS, OpEx, and cash flow derived from business assumptions, not hardcoded totals
- **5-dashboard Streamlit UI** — Executive Overview, Budget vs Actual, Scenarios & Forecast, KPIs & Drivers, Management Summary
- **Budget vs Actual variance engine** — Absolute and % variances with favorable/unfavorable tagging; variance waterfall bridge
- **Scenario engine** — Auto-generates Base / Bull / Bear cases; supports custom scenarios with full driver overrides
- **Sensitivity analysis** — One-way sensitivity table and chart for any driver (±30% range)
- **Cash & runway calculator** — Ending cash, net burn, runway in months, break-even month
- **Auto-generated management narrative** — Rule-based plain-English summary with risks and recommended actions
- **CSV upload for actuals** — Partial actuals supported; forecast updates to carry-forward actuals
- **Export** — Budget CSV and management summary TXT download

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.11 |
| Frontend | Streamlit 1.35 |
| Data | pandas 2.2, NumPy 1.26 |
| Visualization | Plotly 5.22 |
| Testing | pytest |
| Styling | CSS custom properties, IBM Plex Mono/Sans |

---

## Project Structure

```
pulse-plan/
├── app/
│   └── main.py               # Streamlit entry point — all 5 dashboards
├── src/
│   ├── __init__.py
│   ├── financial_engine.py   # Core P&L, cash, variance calculations
│   ├── scenario_engine.py    # Scenario CRUD + comparison + sensitivity
│   ├── narrative_engine.py   # Auto-generated management summary
│   └── charts.py             # Plotly chart builders (all dark-themed)
├── data/
│   └── sample_actuals.csv    # Sample actuals for Budget vs Actual demo
├── tests/
│   ├── __init__.py
│   └── test_financial_engine.py  # 25+ unit tests covering all engines
├── images/
│   └── screenshot_guide.md
├── .streamlit/
│   └── config.toml           # Dark theme config
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup & Installation

```bash
git clone https://github.com/YOUR_USERNAME/pulse-plan.git
cd pulse-plan
pip install -r requirements.txt
streamlit run app/main.py
```

Open `http://localhost:8501` in your browser.

### Load sample actuals

In the sidebar → "Upload Actuals" → select `data/sample_actuals.csv`

This loads 3 months of actuals to demonstrate the Budget vs Actual and variance bridge.

---

## Screenshots

*(See `images/screenshot_guide.md` for what to capture)*

---

## Key Calculations / Logic

**Revenue** is derived entirely from business drivers:
```
new_customers[t] = leads[t] × conversion_rate
total_customers[t] = total_customers[t-1] × (1 − churn_rate) + new_customers[t]
revenue[t] = total_customers[t] × ARPU[t]
```

**Cash flow** is maintained with period continuity:
```
ending_cash[t] = ending_cash[t-1] + cash_inflows[t] − cash_outflows[t]
runway = ending_cash / avg_monthly_burn  (when burn < 0)
```

**Variance analysis** decomposes the gap between budget and actual operating income into driver-level attribution, rendered as a waterfall bridge chart.

**Scenario engine** generates Base / Bull / Bear automatically by applying percentage adjustments to the base drivers. The user can also create and save custom scenarios with full driver overrides.

**Unit economics** (LTV, CAC payback, LTV:CAC) are computed monthly:
```
LTV = ARPU / churn_rate
LTV:CAC = LTV / CAC
CAC payback = CAC / ARPU
```

---

## Running Tests

```bash
pytest tests/ -v
```

25+ tests cover: input validation, revenue math, cash continuity, variance sign checks, scenario comparison integrity, narrative output, and sensitivity table shape.

---

## Sample Data

`data/sample_actuals.csv` contains 3 months of actuals for a SaaS business with ~100 customers. Months 4–12 are intentionally blank to demonstrate the rolling forecast pattern (actuals used where available, budget used for the rest).

Column spec:
```
month, revenue_actual, direct_costs_actual, payroll_actual,
rent_actual, marketing_spend_actual, other_opex_actual,
ending_cash_actual, customers_actual
```

---

## Why This Project

This project is designed to mirror how FP&A analysts actually think:

- **Top-line forecast** built from drivers, not guesses
- **Cost structure** modeled by category with clear attribution
- **Budget vs actual** with variance bridging, not just a table
- **Scenario planning** for decision support under uncertainty
- **Cash as a first-class output**, not an afterthought to accounting profit
- **Management narrative** that explains what changed and what to do

That makes it directly relevant for FP&A, corporate finance, business analysis, and fintech product roles.

---

## License

MIT
