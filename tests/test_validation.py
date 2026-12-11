from openfisca_policy_app.engine import validate
from tests.fake_country import FakeTaxBenefitSystem

SYSTEM = FakeTaxBenefitSystem()


def test_valid_changes():
    assert validate({"taxes.vat.rate": 0.2, "benefits.basic_income": 800,
                     "taxes.income_tax.brackets[1].threshold": 7000}, SYSTEM, 2024) == []


def test_messages_in_french_are_those_of_ceq_tunisie():
    # Texts of ceq_tunisie.moteur.validation (12/12/2026), copied word for word.
    errors = validate({"taxes.wealth.rate": 1, "taxes.vat.rate": 1.5, "benefits.basic_income": -1,
                       "benefits.income_ceiling": "abc", "taxes.income_tax.brackets[1].threshold": float("nan")},
                      SYSTEM, 2024)
    assert errors == [
        "paramètre introuvable : taxes.wealth.rate (à « wealth »)",
        "« taxes.vat.rate » : taux de 150 %, hors de 0 à 100 %",
        "« benefits.basic_income » : valeur négative (-1)",
        "« benefits.income_ceiling » : « abc » n'est pas un nombre",
        "« taxes.income_tax.brackets[1].threshold » : valeur non finie (nan)",
    ]   # a NaN threshold is reported once (comparisons with NaN are false), as in ceq_tunisie


def test_thresholds_must_increase_and_messages_translate():
    changes = {"taxes.income_tax.brackets[1].threshold": 25000}
    assert validate(changes, SYSTEM, 2024, "en") == [
        "scale “taxes.income_tax” (2024): thresholds not strictly increasing (0, 25000, 20000)"]
    assert validate({"taxes.vat.rate": 2}, SYSTEM, 2024, "en") == [
        "“taxes.vat.rate”: rate of 200 %, outside 0 to 100 %"]
