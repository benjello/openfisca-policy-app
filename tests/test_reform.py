import numpy as np
import pytest

from openfisca_policy_app.engine import (
    ParameterNotFound,
    is_scale,
    parameter_node,
    prepare_copy,
    prior_law_changes,
    reform_class,
)
from openfisca_policy_app.engine import reform as reform_module
from tests.fake_country import FakeTaxBenefitSystem


def test_parameter_node_follows_brackets():
    parameters = FakeTaxBenefitSystem().parameters
    assert is_scale(parameter_node(parameters, "taxes.income_tax"))
    assert parameter_node(parameters, "taxes.income_tax.brackets[1].threshold")("2024-01-01") == 6000
    with pytest.raises(ParameterNotFound) as e:
        parameter_node(parameters, "taxes.wealth_tax.rate")
    assert (e.value.path, e.value.segment) == ("taxes.wealth_tax.rate", "wealth_tax")
    with pytest.raises(ParameterNotFound):
        parameter_node(parameters, "taxes.income_tax.brackets[9].rate")


def test_no_change_no_reform():
    assert reform_class({}, 2024) is None


def test_reform_copies_parameters_and_uses_the_prepared_copy_once():
    system = FakeTaxBenefitSystem()
    prepare_copy(system)
    assert id(system.parameters) in reform_module._RESERVE
    reformed = reform_class({"taxes.vat.rate": 0.25}, 2024)(system)
    assert id(system.parameters) not in reform_module._RESERVE
    assert reformed.parameters("2024").taxes.vat.rate == 0.25
    assert reformed.parameters("2023").taxes.vat.rate == 0.18
    assert system.parameters("2024").taxes.vat.rate == 0.18


def test_prior_law_changes_restore_the_previous_year():
    system = FakeTaxBenefitSystem()
    changes, absent = prior_law_changes(system.parameters, "2023-01-01", "2024-01-01")
    assert changes == {"taxes.income_tax.brackets[1].threshold": 5000.0,
                       "taxes.income_tax.brackets[2].rate": 0.3, "benefits.basic_income": 600}
    assert absent == []
    restored = reform_class(changes, 2024)(system).parameters
    incomes = np.linspace(0, 40000, 81)
    assert (restored("2024-01-01").taxes.income_tax.calc(incomes)
            == system.parameters("2023-01-01").taxes.income_tax.calc(incomes)).all()
    assert restored("2024-01-01").benefits.basic_income == 600
