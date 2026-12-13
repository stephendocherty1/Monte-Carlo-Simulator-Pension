import math

import pytest

from planner.app import create_app
from planner.model import Event, Scenario, blended_assumptions, run


def calm(**kw):
    """A scenario with zero volatility, so results are exactly predictable."""
    base = dict(
        start_value=10_000, monthly_contribution=0, contribution_growth=0, years=1,
        allocation={"equities": 0, "bonds": 0, "cash": 1},
        expected_returns={"equities": 0.07, "bonds": 0.035, "cash": 0.05},
        volatilities={"equities": 0, "bonds": 0, "cash": 0},
        annual_fees=0, inflation=0, target=10_000, target_year=1, simulations=100, seed=1,
    )
    base.update(kw)
    return Scenario.from_dict(base)


def test_zero_volatility_matches_compound_growth():
    res = run(calm())
    assert math.isclose(res["summary"]["median_final"], 10_500, rel_tol=1e-6)


def test_contributions_and_growth_are_added():
    res = run(calm(start_value=0, monthly_contribution=100, expected_returns={"cash": 0}))
    assert math.isclose(res["summary"]["median_final"], 1_200, rel_tol=1e-6)
    assert res["summary"]["total_paid_in"] == 1_200


def test_contribution_rises_each_year():
    res = run(calm(start_value=0, monthly_contribution=100, contribution_growth=0.1,
                   years=2, target_year=2, expected_returns={"cash": 0}))
    assert math.isclose(res["summary"]["median_final"], 1_200 + 1_320, rel_tol=1e-6)


def test_events_are_applied():
    res = run(calm(expected_returns={"cash": 0}, events=[{"year": 0.5, "amount": -4_000, "label": "deposit"}]))
    assert math.isclose(res["summary"]["median_final"], 6_000, rel_tol=1e-6)


def test_running_out_is_detected():
    res = run(calm(expected_returns={"cash": 0}, events=[Event(year=0.5, amount=-20_000)]))
    assert res["summary"]["prob_depleted"] == 1.0
    assert res["summary"]["median_final"] == 0


def test_inflation_reduces_real_value():
    res = run(calm(inflation=0.05))
    assert res["summary"]["median_final_real"] < res["summary"]["median_final"]


def test_probability_and_percentiles_are_sane():
    res = run(Scenario(simulations=2_000, seed=7))
    s, n = res["summary"], res["nominal"]
    assert 0 <= s["prob_target"] <= 1
    assert all(a <= b for a, b in zip(n["p10"], n["p90"]))
    assert len(n["p50"]) == Scenario().years * 12 + 1


def test_same_seed_same_answer():
    a = run(Scenario(seed=42))["summary"]["median_final"]
    b = run(Scenario(seed=42))["summary"]["median_final"]
    assert a == b


def test_diversification_lowers_volatility():
    all_equity = Scenario.from_dict({"allocation": {"equities": 1, "bonds": 0, "cash": 0}})
    mixed = Scenario.from_dict({"allocation": {"equities": 0.6, "bonds": 0.4, "cash": 0}})
    assert blended_assumptions(mixed)[1] < blended_assumptions(all_equity)[1]


@pytest.mark.parametrize("bad", [
    {"allocation": {"equities": 0.5, "bonds": 0.2, "cash": 0.1}},
    {"years": 0},
    {"simulations": 10},
    {"target_year": 99},
    {"start_value": -5},
])
def test_validation(bad):
    with pytest.raises(ValueError):
        Scenario.from_dict(bad)


@pytest.fixture
def client(tmp_path):
    return create_app(tmp_path).test_client()


def test_page_loads(client):
    assert b"Monte Carlo Planner" in client.get("/").data


def test_simulate_endpoint(client):
    res = client.post("/api/simulate", json={"simulations": 500, "seed": 1})
    assert res.status_code == 200
    assert "prob_target" in res.get_json()["summary"]


def test_simulate_rejects_bad_input(client):
    res = client.post("/api/simulate", json={"years": 0})
    assert res.status_code == 400
    assert "Years" in res.get_json()["error"]


def test_save_and_compare(client):
    client.post("/api/scenarios", json={"name": "Invest", "simulations": 500})
    client.post("/api/scenarios", json={"name": "Overpay", "simulations": 500, "monthly_contribution": 700})
    assert set(client.get("/api/scenarios").get_json()) == {"Invest", "Overpay"}
    res = client.post("/api/compare", json={"names": ["Invest", "Overpay"]}).get_json()
    assert [r["name"] for r in res] == ["Invest", "Overpay"]
    assert res[0]["summary"]["median_final"] > res[1]["summary"]["median_final"]
    assert client.delete("/api/scenarios/Overpay").status_code == 200
