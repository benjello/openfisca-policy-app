"""Optional data members of the contract (0.12): lineage and targets, read by data debugging tools."""

import numpy as np
import pytest

from openfisca_policy_app.engine import ColumnLineage, Country, Target, lineage_from_socle

from .fake_country import FakeCountry


@pytest.fixture(scope="module")
def country_and_scenario():
    country = FakeCountry()
    return country, country.build_scenario(country.default_options(), None)


def test_defaults_are_empty():
    country = FakeCountry()
    assert country.lineage(country.default_options()) == ()
    assert country.targets(country.default_options()) == ()
    assert "lineage" in vars(Country) and "targets" in vars(Country)


def test_lineage_from_socle():
    data = {"statuts": {}, "colonnes": [
        {"fichier": "individu", "nom": "salaire", "etape": "m:f", "statut": "verifiee",
         "entrees": ["ENQ.Ind:v1", "ENQ.Ind:v2"], "cibles": ["salary"], "note": "n", "tolerance": None},
        {"fichier": "menage", "nom": "id", "entrees": [], "cibles": []},
    ]}
    first, second = lineage_from_socle(data)
    assert first == ColumnLineage("individu", "salaire", ("salary",), ("ENQ.Ind:v1", "ENQ.Ind:v2"), "m:f",
                                  "verifiee", "n")
    assert second.variables == () and second.status == ""


def test_target_sum_and_count(country_and_scenario):
    country, scenario = country_and_scenario
    simulation = scenario.simulations["baseline"]
    weights = np.asarray(simulation.calculate("household_weight", scenario.period))
    people = np.asarray(simulation.calculate("number_of_people", scenario.period))
    income = np.asarray(simulation.calculate("market_income", scenario.period))
    assert country.target_value(scenario, Target("market_income", 0)) == pytest.approx((income * weights).sum())
    assert country.target_value(scenario, Target("number_of_people", 0, measure="count", where=(
        ("number_of_people", 2),))) == pytest.approx(weights[people == 2].sum())
    # count without filter: entities where the variable is non-zero
    assert country.target_value(scenario, Target("market_income", 0, measure="count")) \
        == pytest.approx(weights[income != 0].sum())


def test_person_target_uses_the_household_weight(country_and_scenario):
    country, scenario = country_and_scenario
    simulation = scenario.simulations["baseline"]
    salaries = np.asarray(simulation.calculate("salary", scenario.period))
    weights = np.asarray(simulation.populations["household"].project(
        simulation.calculate("household_weight", scenario.period)))
    assert country.target_value(scenario, Target("salary", 0)) == pytest.approx((salaries * weights).sum())


def test_target_errors(country_and_scenario):
    country, scenario = country_and_scenario
    with pytest.raises(ValueError, match="measure"):
        country.target_value(scenario, Target("salary", 0, measure="mean"))
    with pytest.raises(ValueError, match="entity"):
        country.target_value(scenario, Target("salary", 0, where=(("number_of_people", 2),)))
