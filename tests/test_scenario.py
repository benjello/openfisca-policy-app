"""Blocks of a scenario and reference value of edited parameters (shiny/scenario.py)."""

import pytest

pytest.importorskip("shiny")

from openfisca_policy_app.shiny import scenario  # noqa: E402


def test_reference_text_trims_decimals_and_appends_the_unit():
    assert scenario.reference_text(19.0, "fr", "%") == "19 %"
    assert scenario.reference_text(0.25, "en") == "0.25"
    assert scenario.reference_text(6000, "fr") == "6\u202f000"


def test_with_reference_carries_the_reference_and_its_label():
    from shiny import ui

    html = str(scenario.with_reference(ui.input_numeric("x", "Taux", 19), 19, "19 %", "Valeur d'origine :"))
    assert 'class="parametre-reforme"' in html and 'data-reference="19"' in html
    assert "valeur-origine" in html and "19 %" in html
    assert 'title="Valeur d&apos;origine : 19 %"' in html  # tooltip: the label is hidden on screen


def test_block_kinds():
    html = str(scenario.block(scenario.DATASET, "Jeu de données", "contenu", note="note"))
    assert "bloc-scenario bloc-dataset" in html and "Jeu de données" in html and "bloc-note" in html
    with pytest.raises(ValueError):
        scenario.block("autre", "titre")


def test_generic_reform_tab_shows_the_three_parts(country):
    from openfisca_policy_app.shiny.app import create_app

    app = create_app(country, "fr")
    html = str(app.ui["html"]) if isinstance(app.ui, dict) else str(app.ui)
    assert "bloc-dataset" in html and "bloc-legislation" in html
    assert html.count('class="parametre-reforme"') == 9  # one per field of the fake country
    assert "origine :" in html and '.closest(".parametre-reforme")' in html
