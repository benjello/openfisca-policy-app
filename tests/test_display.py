from openfisca_policy_app.engine import simulate
from openfisca_policy_app.engine.formatting import format_number, format_percent
from openfisca_policy_app.shiny import display, params
from openfisca_policy_app.shiny.texts import interface_texts
from tests.fake_country import reference_system


def test_numbers_follow_the_language():
    assert format_number(1234567.891, "fr", 1) == "1\u202f234\u202f567,9"
    assert format_number(1234567.891, "en", 1) == "1,234,567.9"
    assert format_number(12.5, "en", 1, sign=True) == "+12.5"
    assert format_number(None) == format_number(float("nan")) == "—"
    assert format_percent(-0.0065, "fr", 2, sign=True) == "-0,65\u00a0%"


def test_tables_are_text_with_the_french_labels(country):
    result = simulate(country, changes={"taxes.vat.rate": 0.2})
    table = display.aggregates(result, "fr")
    assert list(table.columns) == ["Agrégat", "Référence (M XX$/an)", "Réforme (M XX$/an)", "Écart (M XX$/an)",
                                   "Écart (%)"]
    assert table.iloc[1, 4].startswith("+") and table.iloc[1, 4].endswith("\u00a0%")
    assert table.iloc[0, 3] == "0,0"               # income tax unchanged
    inequality = display.inequality(result, "fr")
    assert inequality.shape == (3, 7)
    assert inequality.iloc[2, 4] == "—"            # no poverty line for consumable income
    assert list(display.inequality(result, "en", reform=False).columns) == [
        "Concept", "Gini (Baseline)", "Poverty headcount (Baseline)"]


def test_changes_are_listed_by_label_in_displayed_units(country):
    fields = params.fields(country, reference_system(), 2024, "fr", interface_texts(country))
    lines = display.change_lines({"taxes.vat.rate": 0.2, "unknown.path": 1.5}, fields, "fr")
    assert lines[0].endswith("\u00a0: 18 → 20") and "(%)" in lines[0]
    assert lines[1] == "unknown.path = 1,5"
    lines = display.change_lines({"taxes.vat.rate": 0.185, "unknown.path": 12000.5}, fields, "es")
    assert lines[0].endswith(": 18 → 18,5") and lines[1] == "unknown.path = 12.000,5"


def test_decile_figures_use_the_language_separators(country):
    import pytest

    pytest.importorskip("shinywidgets")
    from openfisca_policy_app.shiny import figures

    result = simulate(country, changes={"taxes.vat.rate": 0.2})
    fig = figures.deciles(result.deciles_table("consumable_income", "fr"), delta=True, language="fr")
    assert fig.layout.separators == ",\u202f" and len(fig.data[0].y) == 10
    assert set(fig.data[0].marker.color) == {figures.DELTA_COLORS[False]}       # VAT up: every decile loses
    assert figures.separators("en") == ".,"
    assert (figures.BUNDLE_FOLDER / "widgetbundle.js").exists()
