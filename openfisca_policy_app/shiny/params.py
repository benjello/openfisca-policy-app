"""Editable parameter fields of a country, without Shiny (pure functions, tested on the fake country).

A field is one number an interface shows in an input: a scalar parameter, or the threshold / rate /
amount of one bracket of a scale, read at the simulated year. Rates whose unit is a rate unit
(:data:`openfisca_policy_app.engine.validation.RATE_UNITS`) are displayed in percent; every other value in
model units. :func:`changes` turns the displayed values back into the engine's ``path -> value`` changes
(only the values that differ from the model).
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass

from openfisca_policy_app.engine.reform import is_scale, parameter_node
from openfisca_policy_app.engine.validation import RATE_UNITS, validate

BRACKET_VALUE_KEYS = ("rate", "amount", "average_rate")


@dataclass(frozen=True)
class Field:
    id: str
    path: str
    section: str
    label: str
    value: float
    percent: bool = False
    unit: str | None = None

    @property
    def displayed(self) -> float:
        return self.value * 100 if self.percent else self.value

    def model_value(self, displayed: float) -> float:
        return displayed / 100 if self.percent else displayed


def field_id(path: str) -> str:
    """Input id of a path (Shiny ids accept letters, digits and ``_`` only)."""
    return "p_" + hashlib.sha1(path.encode()).hexdigest()[:12]


def _metadata(node, key):
    m = getattr(node, "metadata", None) or {}
    return m.get(key) if isinstance(m, dict) else None


def _number(value) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _label(node, path: str) -> str:
    description = getattr(node, "description", None)
    return description or path.rsplit(".", 1)[-1].replace("_", " ")


def _scale_fields(scale, path: str, section: str, instant: str, text) -> list[Field]:
    fields = []
    name = _label(scale, path)
    for rank, bracket in enumerate(scale.brackets):
        threshold = _number(bracket.threshold(instant)) if hasattr(bracket, "threshold") else None
        if threshold is None:
            continue
        fields.append(Field(field_id(f"{path}.brackets[{rank}].threshold"), f"{path}.brackets[{rank}].threshold",
                            section, text("param.bracket_threshold", name=name, rank=rank + 1), threshold,
                            unit=_metadata(scale, "threshold_unit")))
        for key in BRACKET_VALUE_KEYS:
            if key not in getattr(bracket, "children", {}):
                continue
            value = _number(getattr(bracket, key)(instant))
            if value is None:
                continue
            unit = _metadata(scale, f"{key}_unit")
            percent = key != "amount" and (unit in RATE_UNITS or unit is None)
            fields.append(Field(field_id(f"{path}.brackets[{rank}].{key}"), f"{path}.brackets[{rank}].{key}",
                                section, text(f"param.bracket_{key}", name=name, rank=rank + 1), value, percent,
                                unit))
    return fields


def _fields(node, path: str, section: str, instant: str, text) -> list[Field]:
    if is_scale(node):
        return _scale_fields(node, path, section, instant, text)
    children = getattr(node, "children", None)
    if children is not None:
        out = []
        for key, child in children.items():
            out.extend(_fields(child, f"{path}.{key}", section, instant, text))
        return out
    try:
        value = _number(node(instant))
    except Exception:  # noqa: BLE001 (no value at the date, list-valued parameter, etc.)
        value = None
    if value is None:
        return []
    unit = _metadata(node, "unit")
    percent = unit in RATE_UNITS
    label = _label(node, path)
    return [Field(field_id(path), path, section, text("param.percent", label=label) if percent else label,
                  value, percent, unit)]


def fields(country, system, year: int, language: str | None = None, texts=None) -> list[Field]:
    """Fields of ``country.parameter_sections`` at ``year`` (sections in order, paths in order); bracket
    labels from the catalog keys ``param.bracket_<threshold|rate|amount|average_rate>``."""
    texts = texts or country.texts()

    def text(key, /, **values):
        return texts.text(key, language, **values)

    instant = f"{year}-01-01"
    out: list[Field] = []
    for section in country.parameter_sections:
        for path in section.parameters:
            out.extend(_fields(parameter_node(system.parameters, path), path, section.label, instant, text))
    return out


def changes(fields_: list[Field], displayed: dict[str, float | None], tolerance: float = 1e-9) -> dict[str, float]:
    """``path -> model value`` of the fields whose displayed value differs from the model (``None`` and
    missing inputs are left unchanged)."""
    out = {}
    for f in fields_:
        shown = _number(displayed.get(f.id))
        if shown is None:
            continue
        value = f.model_value(shown)
        if not math.isclose(value, f.value, rel_tol=tolerance, abs_tol=tolerance):
            out[f.path] = value
    return out


def read_changes(fields_: list[Field], displayed: dict[str, float | None], system, year: int,
                 language: str | None = None, catalog=None) -> tuple[dict[str, float], list[str]]:
    """Changes of the displayed values (:func:`changes`) and the validation messages of the engine
    (:func:`~openfisca_policy_app.engine.validation.validate`; empty when acceptable). Shared by every editor
    of the parameters (reform tab, typical households)."""
    changes_ = changes(fields_, displayed)
    kwargs = {} if catalog is None else {"catalog": catalog}
    return changes_, validate(changes_, system, year, language, **kwargs)
