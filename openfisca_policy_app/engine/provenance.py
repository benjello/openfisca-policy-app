"""Provenance of a result (versions, dataset, country) and the Python script that reproduces it.

The provenance is deterministic (no date): the same request gives the same export. The script is
self-contained: it loads the country by its registry name, rebuilds the options, validates and simulates
the changes, then checks the cache key, the dataset fingerprint and every aggregate (relative tolerance
``1e-9``) against the values of the exported result. Versions that differ are printed, not refused:
a result may legitimately be replayed on a newer model to measure the effect of the upgrade.
"""

from __future__ import annotations

import importlib.metadata
import pprint

ENGINE_PACKAGES = ("openfisca-core", "openfisca-ceq", "openfisca-policy-app")


def versions(country, system=None) -> dict[str, str]:
    """Versions of the engine stack, of the adapter's package and of the packages of ``system``'s classes
    (the country legislation package; a reform keeps its reference system in ``baseline``)."""
    names = list(ENGINE_PACKAGES)
    distributions = importlib.metadata.packages_distributions()
    modules = [type(country).__module__]
    while system is not None:
        modules += [c.__module__ for c in type(system).__mro__]
        system = getattr(system, "baseline", None)
    for module in modules:
        names += distributions.get(module.split(".")[0], [])
    out = {}
    for name in names:
        key = name.lower().replace("_", "-")
        if key in out:
            continue
        try:
            out[key] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            continue
    return out


def provenance(country, options, scenario) -> dict:
    """What identifies a result besides its request: registry name, versions, dataset fingerprint."""
    baseline = scenario.simulations.get("baseline") if scenario is not None else None
    system = getattr(baseline, "tax_benefit_system", None) or country.reference_system()
    return {"registry_name": getattr(country, "registry_name", "") or "",
            "dataset": country.data_fingerprint(options),
            "versions": versions(country, system)}


def _literal(value) -> str:
    return pprint.pformat(value, width=100, sort_dicts=True)


SCRIPT = '''"""Reproduces a result of {app} ({country}, cache key {cache_key}).

Run: python {filename}
Requires the country adapter installed under the registry name {registry_name!r} and its data.
Versions of the original computation:
{versions_comment}
"""

import dataclasses
import math
import sys

from openfisca_policy_app.engine import cache_key, load_country, simulate, validate
from openfisca_policy_app.engine.provenance import versions

COUNTRY = {registry_name!r}
OPTIONS = {options}
CHANGES = {changes}
EXPECTED = {expected}

country = load_country(COUNTRY)
options = dataclasses.replace(country.default_options(), **OPTIONS)
installed = versions(country, country.reference_system())
for name, then in sorted(EXPECTED["versions"].items()):
    if installed.get(name) != then:
        print(f"version differs: {{name}} {{then}} -> {{installed.get(name)}}", file=sys.stderr)
dataset = country.data_fingerprint(options)
if dataset != EXPECTED["dataset"]:
    sys.exit(f"other dataset: {{dataset!r}} instead of {{EXPECTED['dataset']!r}}")
errors = validate(CHANGES, country.reference_system(), country.year(options))
if errors:
    sys.exit("changes refused: " + "; ".join(errors))
key = cache_key(country.cache_content(options, CHANGES))
if key != EXPECTED["cache_key"]:
    sys.exit(f"other request: cache key {{key}} instead of {{EXPECTED['cache_key']}}")
result = simulate(country, options, CHANGES)
differences = [
    (side, variable, expected, getattr(result, f"aggregates_{{side}}").get(variable))
    for side in ("baseline", "reform") for variable, expected in EXPECTED[side].items()
    if not math.isclose(getattr(result, f"aggregates_{{side}}").get(variable, math.nan), expected,
                        rel_tol=1e-9, abs_tol=1e-9)]
for side, variable, expected, found in differences:
    print(f"{{side}} {{variable}}: expected {{expected!r}}, found {{found!r}}", file=sys.stderr)
if differences:
    sys.exit(f"{{len(differences)}} aggregate(s) differ")
print(f"reproduced: {{len(EXPECTED['baseline']) + len(EXPECTED['reform'])}} aggregates, cache key {{key}}")
'''


def reproduction_script(result) -> str:
    """Python source that recomputes ``result`` and checks it (see the module docstring)."""
    prov = result.provenance
    registry_name = prov.get("registry_name") or result.country.code
    versions_comment = "\n".join(f"    {k} {v}" for k, v in sorted(prov.get("versions", {}).items())) or "    -"
    expected = {"cache_key": result.cache_key, "dataset": prov.get("dataset", ""),
                "versions": prov.get("versions", {}),
                "baseline": result.aggregates_baseline, "reform": result.aggregates_reform}
    return SCRIPT.format(app="openfisca-policy-app", country=result.country.code, cache_key=result.cache_key,
                         filename=script_filename(result), registry_name=registry_name,
                         versions_comment=versions_comment, options=_literal(result.options.to_dict()),
                         changes=_literal(result.changes), expected=_literal(expected))


def script_filename(result) -> str:
    return f"policy-app-{result.country.code}-{result.cache_key[:12]}.py"
