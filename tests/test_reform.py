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


def _scale_losing_a_threshold():
    """Scale of 3 brackets in 2023 (thresholds 0, 1000, 2000) and 2 in 2024 (0, 2000): threshold 1000 of 2023 is
    not a 2024 threshold, so prior law cannot be restored with the 2024 brackets."""
    from openfisca_core.parameters import ParameterNode

    return ParameterNode("root", data={"tax": {
        "brackets": [
            {"threshold": {"2023-01-01": 0}, "rate": {"2023-01-01": 0.1}},
            {"threshold": {"2023-01-01": 1000, "2024-01-01": None}, "rate": {"2023-01-01": 0.2, "2024-01-01": None}},
            {"threshold": {"2023-01-01": 2000}, "rate": {"2023-01-01": 0.3}},
        ],
    }})


def test_scale_not_reducible_is_structured_and_translated():
    from openfisca_policy_app.engine import ScaleNotReducible

    with pytest.raises(ScaleNotReducible) as raised:
        prior_law_changes(_scale_losing_a_threshold(), "2023-01-01", "2024-01-01")
    error = raised.value
    assert isinstance(error, ValueError)  # 0.1.0 raised a ValueError: callers catching it keep working
    assert error.values == {"path": "tax", "threshold": 1000, "source": "2023-01-01", "target": "2024-01-01"}
    # English message: identical to 0.1.0.
    assert str(error) == ("tax: threshold 1000.0 of the 2023-01-01 scale is not a threshold of the 2024-01-01 scale; "
                          "going back to prior law needs a different number of brackets")
    assert error.text("fr") == ("tax : le seuil 1000.0 du barème de 2023-01-01 n'est pas un seuil du barème de "
                                "2024-01-01 ; remise au droit antérieur impossible sans changer le nombre de tranches")
