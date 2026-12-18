"""A toy implementation of the typical-households contract (no OpenFisca): wage − contributions − tax = disposable
income, then an imputed VAT (a share of disposable income, as « similar households » would give). Under a reform,
the income-tax rate is read on the reformed parameters (``taxes.income_tax.brackets[1].rate``)."""

from __future__ import annotations

from openfisca_policy_app.engine.typical_households import Field, Step, TypicalHousehold, WageAxis
from tests.fake_country import FakeCountry

MINIMUM_WAGE = 500.0
THRESHOLD = 6000.0      # annual allowance of the income tax


class FakeTypicalCountry(FakeCountry):
    def typical_household_fields(self, language):
        return (Field("children", "Children", "integer", 0, min=0, max=6),
                Field("vat", "Show imputed VAT", "checkbox", True),
                Field("status", "Status", "select", "employee",
                      choices={"employee": "Employee", "civil": "Civil servant"}))

    def typical_households(self, options, language):
        single = {"children": 0, "vat": True, "status": "employee"}
        family = {"children": 2, "vat": True, "status": "civil"}
        return {"single": TypicalHousehold("Single at the minimum wage", single, MINIMUM_WAGE),
                "family": TypicalHousehold("Couple, 2 children, 3 minimum wages", family, 3 * MINIMUM_WAGE)}

    def typical_household(self, values, options):
        if values.get("children") is None or values["children"] < 0:
            raise ValueError("children")
        return TypicalHousehold("Custom", {"children": int(values["children"]), "vat": bool(values.get("vat")),
                                           "status": values.get("status", "employee")}, 0.0)

    def typical_wage(self, options):
        return WageAxis("Monthly gross wage", "XX$/month", MINIMUM_WAGE, "MW")

    def typical_readings(self, language):
        return {"ceq": "CEQ concepts"}

    def typical_cascades(self, household, wages, options, reading, reform=None):
        rate = 0.2
        if reform is not None:
            parameters = reform(self.reference_system()).parameters
            rate = parameters.taxes.income_tax.brackets[1].rate(f"{self.year(options or self.default_options())}-01-01")
        return [self.cascade(household, w, rate) for w in wages]

    @staticmethod
    def cascade(household, wage, rate=0.2):
        gross = 12 * wage
        pension, health = 0.06 * gross, 0.04 * gross
        allowance = THRESHOLD * (1 + 0.5 * household.values["children"])
        tax = rate * max(gross - pension - health - allowance, 0.0)
        disposable = gross - pension - health - tax
        steps = [Step("gross", "Gross wage", gross, "absolute"),
                 Step("contributions", "− Contributions", -(pension + health),
                      components=(Step("pension", "− Pension", -pension), Step("health", "− Health", -health))),
                 Step("net", "Net wage", 0.0, "total"),
                 Step("tax", "− Income tax", -tax),
                 Step("disposable", "Disposable income", 0.0, "total")]
        if household.values.get("vat"):
            steps += [Step("vat", "− VAT", -0.15 * disposable, imputed="similar households"),
                      Step("consumable", "Consumable income", 0.0, "total")]
        return steps


COUNTRY = FakeTypicalCountry()
