import pytest

from openfisca_policy_app.engine import ENGINE_CATALOG, Country, load_country, registry
from tests.fake_country import COUNTRY, FakeCountry


def test_engine_catalog_is_complete_in_french_and_english():
    assert ENGINE_CATALOG.missing("fr") == [] and ENGINE_CATALOG.missing("en") == []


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
