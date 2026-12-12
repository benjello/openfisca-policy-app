# openfisca-policy-app

Generic engine for country policy-simulation apps built on [OpenFisca](https://openfisca.org) and
[openfisca-ceq](https://github.com/openfisca/openfisca-ceq): a country adapter declares its tax-benefit
system, its scenario, its aggregates and income concepts; the engine builds the baseline / reform pair,
computes aggregates and CEQ statistics (Gini, poverty headcount, deciles) and returns a result ready to
display or export.

This repository holds no data and no country-specific code. It is public.

## Status

Version 0.1.1: `openfisca_policy_app.engine` (no user interface). 0.1.1 adds `ScaleNotReducible`, a
structured `ValueError` (fields and catalog key) raised by `prior_law_changes`; its English message is unchanged. The generic Shiny interface comes in a
later step. The first adapter is Tunisia (`ceq-tunisie`); West African adapters follow
(`openfisca-ceq-afrique-ouest`).

## Contract

A country subclasses `openfisca_policy_app.engine.Country`:

| Member | Role |
|---|---|
| `code`, `name`, `currency`, `survey_year` | identity (`name` is a catalog key) |
| `aggregates` | `Aggregate(variable, label, sign, group)`, in display order |
| `income_concepts` | `IncomeConcept(variable, label, poverty_line)` for the statistics |
| `weights`, `household_entity`, `people_variable` | weighting and per-capita statistics |
| `catalog` | labels by language (`Catalog`), merged over the engine catalog |
| `reference_system()` | reference tax-benefit system (abstract) |
| `build_scenario(options, reform)` | `Scenario` with `baseline`, plus `reform` when a reform class is given (abstract) |
| `cache_content`, `data_fingerprint`, `aggregate`, `household_values`, `statistics` | generic defaults, overridable |

Adapters are discovered through the entry-point group `openfisca_policy_app.countries`:

```toml
[project.entry-points."openfisca_policy_app.countries"]
tunisia = "ceq_tunisie.app:COUNTRY"
```

```python
from openfisca_policy_app.engine import load_country, simulate, validate

country = load_country("tunisia")
changes = {"taxes.vat.rate": 0.2}
assert not validate(changes, country.reference_system(), country.survey_year)
result = simulate(country, changes=changes)
result.aggregates_table(language="en")
```

Labels are never hard-coded: every displayed text is a catalog key (`fr` is the reference language;
`Catalog.missing("en")` lists what is left to translate).

## Development

```sh
uv sync --group dev
uv run pytest
```

The tests use a fake country defined in `tests/fake_country.py` (tiny tax-benefit system, 40 synthetic
households, nothing read from disk); it is also a template for a new adapter.

## License

AGPL-3.0-or-later.
