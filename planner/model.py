"""Monte Carlo simulation engine for the financial planner.

Pure NumPy, no web code, so it can be tested and reused on its own.

The portfolio is a blend of equities, bonds and cash. Each month the blended
portfolio gets a random log-normal return, then that month's contribution and
any one-off events (bonus in, house deposit out, etc.) are added. Thousands of
these paths together show the realistic range of outcomes, not one guess.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np

ASSETS = ("equities", "bonds", "cash")

# Long-run planning assumptions (nominal, annual). Deliberately conservative.
DEFAULT_RETURNS = {"equities": 0.07, "bonds": 0.035, "cash": 0.03}
DEFAULT_VOLS = {"equities": 0.16, "bonds": 0.06, "cash": 0.005}

# Correlation between asset classes, in ASSETS order.
CORRELATION = np.array(
    [
        [1.0, 0.2, 0.0],
        [0.2, 1.0, 0.1],
        [0.0, 0.1, 1.0],
    ]
)

PERCENTILES = (10, 25, 50, 75, 90)
MAX_SIMULATIONS = 20_000
MAX_YEARS = 50


@dataclass
class Event:
    """A one-off cash flow. Positive = money in (bonus), negative = money out (deposit)."""

    year: float
    amount: float
    label: str = ""


@dataclass
class Scenario:
    name: str = "Base case"
    start_value: float = 100_000.0
    monthly_contribution: float = 1_000.0
    contribution_growth: float = 0.03  # yearly rise in the monthly amount
    years: int = 10
    allocation: dict = field(default_factory=lambda: {"equities": 0.8, "bonds": 0.15, "cash": 0.05})
    expected_returns: dict = field(default_factory=lambda: dict(DEFAULT_RETURNS))
    volatilities: dict = field(default_factory=lambda: dict(DEFAULT_VOLS))
    annual_fees: float = 0.002
    inflation: float = 0.025
    target: float = 250_000.0
    target_year: float = 5.0
    events: list = field(default_factory=list)
    simulations: int = 5_000
    seed: int | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "Scenario":
        known = {f for f in cls.__dataclass_fields__}
        clean = {k: v for k, v in (data or {}).items() if k in known}
        scn = cls(**clean)
        scn.events = [e if isinstance(e, Event) else Event(**e) for e in scn.events]
        # Fill in any asset class missing from partial dicts
        scn.allocation = {a: float(scn.allocation.get(a, 0.0)) for a in ASSETS}
        scn.expected_returns = {a: float(scn.expected_returns.get(a, DEFAULT_RETURNS[a])) for a in ASSETS}
        scn.volatilities = {a: float(scn.volatilities.get(a, DEFAULT_VOLS[a])) for a in ASSETS}
        scn.validate()
        return scn

    def to_dict(self) -> dict:
        return asdict(self)

    def validate(self) -> None:
        if not 1 <= int(self.years) <= MAX_YEARS:
            raise ValueError(f"Years must be between 1 and {MAX_YEARS}.")
        if not 100 <= int(self.simulations) <= MAX_SIMULATIONS:
            raise ValueError(f"Simulations must be between 100 and {MAX_SIMULATIONS:,}.")
        if self.start_value < 0:
            raise ValueError("Starting value can't be negative.")
        weights = [self.allocation[a] for a in ASSETS]
        if any(w < 0 for w in weights):
            raise ValueError("Allocations can't be negative.")
        if abs(sum(weights) - 1.0) > 0.01:
            raise ValueError(f"Allocations must add up to 100% (currently {sum(weights):.0%}).")
        if any(v < 0 for v in self.volatilities.values()):
            raise ValueError("Volatility can't be negative.")
        if not 0 < self.target_year <= self.years:
            raise ValueError("Target year must be within the simulation period.")


def blended_assumptions(scn: Scenario) -> tuple[float, float]:
    """Annual expected return (after fees) and volatility of the blended portfolio."""
    w = np.array([scn.allocation[a] for a in ASSETS])
    mu = np.array([scn.expected_returns[a] for a in ASSETS])
    sd = np.array([scn.volatilities[a] for a in ASSETS])
    cov = np.outer(sd, sd) * CORRELATION
    return float(w @ mu - scn.annual_fees), float(np.sqrt(w @ cov @ w))


def contribution_schedule(scn: Scenario) -> np.ndarray:
    """Regular contribution paid at the end of each month, rising once a year."""
    months = np.arange(scn.years * 12)
    return scn.monthly_contribution * (1 + scn.contribution_growth) ** (months // 12)


def event_schedule(scn: Scenario) -> np.ndarray:
    """One-off cash flows mapped onto the month they happen in."""
    flows = np.zeros(scn.years * 12)
    for ev in scn.events:
        month = int(round(ev.year * 12)) - 1
        month = min(max(month, 0), len(flows) - 1)
        flows[month] += ev.amount
    return flows


def run(scn: Scenario) -> dict:
    """Run the simulation and return JSON-ready results."""
    scn.validate()
    months = scn.years * 12
    n = int(scn.simulations)

    annual_return, annual_vol = blended_assumptions(scn)
    monthly_sd = annual_vol / np.sqrt(12)
    monthly_mean = np.log1p(annual_return) / 12 - monthly_sd**2 / 2

    rng = np.random.default_rng(scn.seed)
    growth = np.exp(rng.normal(monthly_mean, monthly_sd, size=(n, months)))

    contributions = contribution_schedule(scn)
    events = event_schedule(scn)

    values = np.empty((n, months + 1))
    values[:, 0] = scn.start_value
    depleted = np.zeros(n, dtype=bool)
    for t in range(months):
        v = values[:, t] * growth[:, t] + contributions[t] + events[t]
        depleted |= v < 0
        values[:, t + 1] = np.maximum(v, 0.0)

    deflator = (1 + scn.inflation) ** (np.arange(months + 1) / 12)
    real_values = values / deflator

    target_month = int(round(scn.target_year * 12))
    at_target = values[:, target_month]
    final = values[:, -1]
    final_real = real_values[:, -1]

    def bands(arr: np.ndarray) -> dict:
        pct = np.percentile(arr, PERCENTILES, axis=0)
        return {f"p{p}": np.round(row, 0).tolist() for p, row in zip(PERCENTILES, pct)}

    counts, edges = np.histogram(final, bins=30)
    total_in = scn.start_value + float(contributions.sum()) + float(events.sum())

    return {
        "name": scn.name,
        "months": list(range(months + 1)),
        "nominal": bands(values),
        "real": bands(real_values),
        "summary": {
            "median_final": float(np.median(final)),
            "median_final_real": float(np.median(final_real)),
            "p10_final": float(np.percentile(final, 10)),
            "p90_final": float(np.percentile(final, 90)),
            "prob_target": float(np.mean(at_target >= scn.target)),
            "median_at_target_year": float(np.median(at_target)),
            "prob_depleted": float(np.mean(depleted)),
            "total_paid_in": total_in,
            "blended_return": annual_return,
            "blended_volatility": annual_vol,
        },
        "histogram": {"counts": counts.tolist(), "edges": np.round(edges, 0).tolist()},
        "target": scn.target,
        "target_month": target_month,
    }
