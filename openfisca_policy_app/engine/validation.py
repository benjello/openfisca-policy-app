"""Validation of parameter changes, read on the model (units, scales).

Ported from ``ceq_tunisie.moteur.validation``; messages come from a catalog (French texts unchanged).
Rules: existing path; finite number; a rate between 0 and 100 %; a non-negative value; the thresholds of a
modified scale strictly increasing at the simulated year (modified and unmodified values together).
"""

from __future__ import annotations

import math
import re

from openfisca_policy_app.engine.i18n import ENGINE_CATALOG, Catalog
from openfisca_policy_app.engine.reform import ParameterNotFound, parameter_node

RATE_UNITS = ("/1", "rate", "percentage", "quotite")
_BRACKET = re.compile(r"^(?P<scale>.+)\.brackets\[(?P<rank>\d+)\]\.(?P<key>\w+)$")


def _metadata(node, key: str):
    m = getattr(node, "metadata", None) or {}
    return m.get(key) if isinstance(m, dict) else getattr(m, key, None)


def unit(parameters, path: str):
    """Unit of the parameter (``rate_unit``/``threshold_unit``/``amount_unit`` of the scale for a bracket)."""
    m = _BRACKET.match(path)
    if m:
        return _metadata(parameter_node(parameters, m["scale"]), f"{m['key']}_unit")
    return _metadata(parameter_node(parameters, path), "unit")


def validate(changes: dict[str, float], tax_benefit_system, year: int, language: str | None = None,
             catalog: Catalog = ENGINE_CATALOG) -> list[str]:
    """Error messages (empty list if everything is acceptable)."""
    t = catalog.text
    errors: list[str] = []
    parameters = tax_benefit_system.parameters
    instant = f"{year}-01-01"
    scales: set[str] = set()
    for path, value in changes.items():
        try:
            parameter_node(parameters, path)
        except ParameterNotFound as e:
            errors.append(t("error.parameter_not_found", language, path=e.path, segment=e.segment))
            continue
        try:
            v = float(value)
        except (TypeError, ValueError):
            errors.append(t("error.not_a_number", language, path=path, value=value))
            continue
        if not math.isfinite(v):
            errors.append(t("error.not_finite", language, path=path, value=value))
        elif unit(parameters, path) in RATE_UNITS and not 0.0 <= v <= 1.0:
            errors.append(t("error.rate_out_of_range", language, path=path, percent=v * 100))
        elif v < 0:
            errors.append(t("error.negative", language, path=path, value=v))
        m = _BRACKET.match(path)
        if m and m["key"] == "threshold":
            scales.add(m["scale"])
    for scale in sorted(scales):
        thresholds = []
        for rank, bracket in enumerate(parameter_node(parameters, scale).brackets):
            path = f"{scale}.brackets[{rank}].threshold"
            value = changes[path] if path in changes else bracket.threshold(instant)
            if value is not None:    # bracket not defined at that date: not checked
                thresholds.append(float(value))
        if any(b <= a for a, b in zip(thresholds, thresholds[1:], strict=False)):
            errors.append(t("error.thresholds_not_increasing", language, scale=scale, year=year,
                            thresholds=", ".join(f"{s:g}" for s in thresholds)))
    return errors
