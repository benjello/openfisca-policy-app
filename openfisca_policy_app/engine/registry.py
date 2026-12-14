"""Discovery of installed country adapters (entry-point group ``openfisca_policy_app.countries``)."""

from __future__ import annotations

from importlib.metadata import entry_points

from openfisca_policy_app.engine.country import Country
from openfisca_policy_app.engine.i18n import ENGINE_CATALOG

GROUP = "openfisca_policy_app.countries"


def available_countries() -> dict[str, object]:
    """Entry-point name -> entry point (not loaded: importing a country can be heavy)."""
    return {ep.name: ep for ep in entry_points(group=GROUP)}


def load_country(name: str, language: str | None = None) -> Country:
    """Country adapter registered under ``name`` (an instance, or a class instantiated without argument)."""
    found = available_countries()
    if name not in found:
        raise LookupError(ENGINE_CATALOG.text("error.unknown_country", language, code=name,
                                              installed=", ".join(sorted(found)) or "-"))
    country = found[name].load()
    if isinstance(country, type):
        country = country()
    if not isinstance(country, Country):
        raise TypeError(f"entry point {name!r} does not give a Country: {type(country).__name__}")
    country.registry_name = name
    return country
