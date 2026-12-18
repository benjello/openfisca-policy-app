import pytest

from openfisca_policy_app.engine import ENGINE_CATALOG, Country, load_country, registry
from tests.fake_country import COUNTRY, FakeCountry


def test_engine_catalog_is_complete_in_french_and_english():
    assert ENGINE_CATALOG.missing("fr") == [] and ENGINE_CATALOG.missing("en") == []


def test_every_french_key_exists_in_spanish():
    """0.10: complete Spanish catalogs (engine and interface); placeholders identical to the French ones."""
    import string

    from openfisca_policy_app.shiny.texts import SHINY_CATALOG

    for catalog in (ENGINE_CATALOG, SHINY_CATALOG):
        fr, es = catalog.texts["fr"], catalog.texts["es"]
        assert sorted(set(fr) - set(es)) == []

        def fields(text):
            return sorted(f for _, f, _, _ in string.Formatter().parse(text) if f)

        assert {k: fields(es[k]) for k in fr if fields(es[k]) != fields(fr[k])} == {}


def test_spanish_falls_back_to_french_for_a_missing_key():
    from openfisca_policy_app.engine import Catalog

    merged = ENGINE_CATALOG.merged(Catalog({"fr": {"country.only_fr": "Seulement en français"}}))
    assert merged.text("country.only_fr", "es") == "Seulement en français"
    assert merged.text("column.decile", "es") == "Decil"


def test_missing_country_labels_are_listed():
    texts = COUNTRY.texts()
    assert texts.missing("fr") == []
    assert texts.missing("en") == ["concept.consumable_income"]
    assert texts.text("country.name", "en") == "Fake country"
    assert texts.text("column.decile", "de") == "Décile"         # unknown language: default language


class EntryPoint:
    def __init__(self, name, value):
        self.name, self.value = name, value

    def load(self):
        return self.value


@pytest.fixture
def installed(monkeypatch):
    points = [EntryPoint("fake", COUNTRY), EntryPoint("fake_class", FakeCountry), EntryPoint("broken", object())]
    monkeypatch.setattr(registry, "entry_points", lambda group: points if group == registry.GROUP else [])


def test_countries_are_discovered_by_entry_point(installed):
    assert sorted(registry.available_countries()) == ["broken", "fake", "fake_class"]
    assert load_country("fake") is COUNTRY
    assert isinstance(load_country("fake_class"), Country)
    with pytest.raises(TypeError):
        load_country("broken")
    with pytest.raises(LookupError, match="pays inconnu : tunisia"):
        load_country("tunisia")
