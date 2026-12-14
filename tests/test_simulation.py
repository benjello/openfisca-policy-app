import json

import numpy as np
import pytest
from openfisca_ceq.tools import statistics as ceq

from openfisca_policy_app.engine import Options, Scenario, simulate
from tests.fake_country import FakeCountry, build_simulation, reference_system


def household_frame(country, system, period):
    simulation = build_simulation(system, country.data, period)
    out = {v: np.asarray(simulation.calculate(v, period), dtype=float)
           for v in ("household_weight", "number_of_people", "market_income", "disposable_income",
                     "consumable_income", "value_added_tax", "basic_income")}
    out["income_tax"] = np.asarray(simulation.populations["household"].sum(simulation.calculate("income_tax", period)))
    return out


def test_without_change_only_baseline_is_built(country):
    result = simulate(country)
    assert country.built == [("baseline",)]
    assert result.unchanged
    assert result.aggregates_reform == result.aggregates_baseline
    assert result.stats_reform is result.stats_baseline


def test_aggregates_are_weighted_sums(country):
    result = simulate(country)
    frame = household_frame(country, reference_system(), "2024")
    for aggregate in country.aggregates:
        expected = float((frame[aggregate.variable] * frame["household_weight"]).sum())
        assert result.aggregates_baseline[aggregate.variable] == pytest.approx(expected, rel=1e-12)
    assert result.n_households == 40


def test_vat_reform_moves_only_vat_and_consumable_income(country):
    result = simulate(country, changes={"taxes.vat.rate": 0.2})
    assert country.built == [("baseline", "reform")]
    b, r = result.aggregates_baseline, result.aggregates_reform
    # model variables are float32: relative precision about 1e-7 per household
    assert r["value_added_tax"] == pytest.approx(b["disposable_income"] * 0.2 / 1.2, rel=1e-6)
    assert r["income_tax"] == b["income_tax"] and r["disposable_income"] == b["disposable_income"]
    sb, sr = result.stats_baseline["summary"], result.stats_reform["summary"]
    assert sr.loc["consumable_income", "mean_per_capita"] < sb.loc["consumable_income", "mean_per_capita"]
    # the baseline system is not modified by the reform
    assert reference_system().parameters("2024").taxes.vat.rate == 0.18


def test_scale_reform_applies_from_the_simulated_year(country):
    path = "taxes.income_tax.brackets[2].rate"
    result = simulate(country, Options(year=2024), {path: 0.5})
    assert result.aggregates_reform["income_tax"] > result.aggregates_baseline["income_tax"]
    rich = simulate(country, Options(year=2024), {path: 0.35})     # value already in force in 2024
    assert rich.aggregates_reform["income_tax"] == rich.aggregates_baseline["income_tax"]


def test_statistics_are_those_of_openfisca_ceq(country):
    result = simulate(country)
    frame = household_frame(country, reference_system(), "2024")
    weights = ceq.person_weights(frame["household_weight"], frame["number_of_people"])
    per_capita = ceq.per_capita(frame["disposable_income"], frame["number_of_people"])
    summary = result.stats_baseline["summary"].loc["disposable_income"]
    assert summary["gini"] == ceq.gini(per_capita, weights)
    assert 0 < summary["gini"] < 1
    assert summary["headcount"] == ceq.headcount(per_capita, 3000.0, weights)
    assert np.isnan(result.stats_baseline["summary"].loc["consumable_income", "headcount"])
    deciles = result.stats_baseline["deciles"]["disposable_income"]
    assert list(deciles.index) == list(range(1, 11))
    assert deciles["population_share_pct"].sum() == pytest.approx(100.0, rel=1e-12)


def test_tables_are_labelled_from_the_catalogs(country):
    result = simulate(country, changes={"taxes.vat.rate": 0.2})
    fr, en = result.aggregates_table(), result.aggregates_table("en")
    assert list(fr["Agrégat"]) == ["Impôt sur le revenu", "TVA", "Revenu de base", "Revenu disponible"]
    assert list(en.columns)[:2] == ["Aggregate", "Baseline (M XX$/year)"]
    # missing English label: falls back to French
    assert list(result.inequality_table("en")["Concept"])[-1] == "Revenu consommable"
    deciles = result.deciles_table("consumable_income", "en")
    assert (deciles["Delta"] < 0).all()


def test_export_is_deterministic_json(country):
    a = simulate(country, changes={"taxes.vat.rate": 0.2}).to_json()
    b = simulate(country, changes={"taxes.vat.rate": 0.2}).to_json()
    assert a == b
    data = json.loads(a)
    assert data["country"] == "xx" and data["cache_key"] == "3cf5224f7e5440dc"
    assert set(data["statistics"]["reform"]["deciles"]) == {c.variable for c in country.income_concepts}


def test_a_country_must_build_the_reform_simulation(country):
    def baseline_only(options, reform):
        return Scenario({"baseline": build_simulation(reference_system(), country.data, "2024")}, "2024")

    country.build_scenario = baseline_only
    with pytest.raises(RuntimeError, match="no 'reform' simulation"):
        simulate(country, changes={"taxes.vat.rate": 0.2})


def test_export_carries_the_provenance(country):
    data = simulate(country, changes={"taxes.vat.rate": 0.2}).to_dict()
    provenance = data["provenance"]
    assert provenance["registry_name"] == "" and provenance["dataset"] == ""
    assert {"openfisca-core", "openfisca-policy-app"} <= set(provenance["versions"])


def reproduce(script, monkeypatch, country, capsys):
    import openfisca_policy_app.engine as engine

    monkeypatch.setattr(engine, "load_country", lambda name: country)
    namespace = {"__name__": "__main__"}
    exec(compile(script, "reproduction.py", "exec"), namespace)
    return capsys.readouterr()


def test_reproduction_script_recomputes_and_checks(country, monkeypatch, capsys):
    country.registry_name = "fake"
    result = simulate(country, changes={"taxes.vat.rate": 0.2})
    script = result.reproduction_script()
    assert "COUNTRY = 'fake'" in script and result.cache_key in script
    out = reproduce(script, monkeypatch, FakeCountry(), capsys)
    assert out.out.startswith("reproduced: 8 aggregates") and out.err == ""


def test_reproduction_script_refuses_other_results(country, monkeypatch, capsys):
    result = simulate(country, changes={"taxes.vat.rate": 0.2})
    script = result.reproduction_script()
    assert "COUNTRY = 'xx'" in script          # not loaded by the registry: falls back to the code
    tampered = script.replace(repr(result.aggregates_reform["value_added_tax"]),
                              repr(result.aggregates_reform["value_added_tax"] * 1.001))
    with pytest.raises(SystemExit, match="1 aggregate"):
        reproduce(tampered, monkeypatch, FakeCountry(), capsys)
    other = script.replace("0.2}", "0.21}", 1)
    with pytest.raises(SystemExit, match="other request"):
        reproduce(other, monkeypatch, FakeCountry(), capsys)
