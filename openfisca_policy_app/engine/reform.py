"""Reform built from parameter changes, without generated code.

Ported from ``ceq_tunisie.moteur.reforme`` (same behaviour). Changes are a mapping ``path -> value`` in
the model's units (a 21 % rate is 0.21); the path names the parameter without date
(``taxes.vat.rate``, ``taxes.income_tax.brackets[2].rate``). Values apply from the SIMULATED year on.
"""

from __future__ import annotations

import copy
import re

from openfisca_core.reforms import Reform

_BRACKET = re.compile(r"^brackets\[(\d+)\]$")


class ParameterNotFound(KeyError):
    """``path`` does not name a parameter; ``segment`` is the first segment that could not be followed."""

    def __init__(self, path: str, segment: str):
        super().__init__(f"parameter not found: {path} (at {segment!r})")
        self.path, self.segment = path, segment


class ScaleNotReducible(ValueError):
    """A scale cannot be brought back to prior law without changing its number of brackets: ``threshold``
    of the ``source`` scale (an instant) is not a threshold of the ``target`` scale. Structured (fields and
    catalog key ``error.scale_not_reducible``) so a country shows it in its language without parsing it."""

    key = "error.scale_not_reducible"

    def __init__(self, path: str, threshold: float, source: str, target: str):
        self.path, self.threshold, self.source, self.target = path, threshold, source, target
        super().__init__(self.text("en"))

    @property
    def values(self) -> dict:
        return {"path": self.path, "threshold": self.threshold, "source": self.source, "target": self.target}

    def text(self, language: str | None = None) -> str:
        from openfisca_policy_app.engine.i18n import ENGINE_CATALOG

        return ENGINE_CATALOG.text(self.key, language, **self.values)


def parameter_node(parameters, path: str):
    """Parameter (or node) named by ``path``; :class:`ParameterNotFound` if absent."""
    current = parameters
    for segment in path.split("."):
        m = _BRACKET.match(segment)
        try:
            current = current.brackets[int(m.group(1))] if m else getattr(current, segment)
        except (AttributeError, IndexError):
            raise ParameterNotFound(path, segment) from None
    return current


def is_scale(node) -> bool:
    """True if ``node`` is a scale (brackets), edited bracket by bracket."""
    from openfisca_core.parameters import ParameterScale

    return isinstance(node, ParameterScale)


#: Deep copy of reference parameters prepared in advance (:func:`prepare_copy`), single use:
#: ``id(parameters) -> (parameters, copy)``.
_RESERVE: dict[int, tuple] = {}


def prepare_copy(system) -> None:
    """Prepare while idle the deep copy of ``system.parameters`` that the next reform will use instead of
    copying again (``Reform.modify_parameters`` copies the whole tree). Single use; assumes the reference
    parameters are not modified in place in between."""
    _RESERVE[id(system.parameters)] = (system.parameters, copy.deepcopy(system.parameters))


def _copy_of_parameters(parameters):
    entry = _RESERVE.pop(id(parameters), None)
    if entry is not None and entry[0] is parameters:
        return entry[1]
    return copy.deepcopy(parameters)


def reform_class(changes: dict[str, float], year: int, name: str = "reform (openfisca-policy-app)"):
    """``Reform`` class applying ``changes`` from year ``year`` on; ``None`` if there is no change."""
    if not changes:
        return None
    items = list(changes.items())

    def modify(parameters):
        for path, value in items:
            parameter_node(parameters, path).update(period=str(year), value=value)
        return parameters

    class ParameterReform(Reform):
        def apply(self):
            # As ``Reform.modify_parameters``, the deep copy coming from the reserve when it is ready.
            self.parameters = modify(_copy_of_parameters(self.baseline.parameters))
            self._parameters_at_instant_cache = {}

    ParameterReform.name = name
    return ParameterReform


class NeutralReform(Reform):
    """Reform without any change (parameters shared with the baseline, no copy): builds an untouched
    ``reform`` simulation whose system is replaced later."""

    name = "neutral reform (openfisca-policy-app)"

    def apply(self):
        pass


def _value(parameter, instant):
    return parameter.get_at_instant(instant)


def _active_brackets(scale, instant) -> list[tuple[int, float, str, object]]:
    """(index in ``brackets``, threshold, value field name, value) of the brackets defined at ``instant``."""
    brackets = []
    for i, bracket in enumerate(scale.brackets):
        threshold = _value(bracket.threshold, instant) if hasattr(bracket, "threshold") else None
        if threshold is None:
            continue
        fields = [c for c in ("rate", "amount") if c in bracket.children]
        others = set(bracket.children) - {"threshold", "rate", "amount"}
        if len(fields) != 1 or others:
            raise NotImplementedError(f"bracket {i}: fields {sorted(bracket.children)} not supported")
        value = _value(bracket.children[fields[0]], instant)
        brackets.append((i, float(threshold), fields[0], 0.0 if value is None else value))
    return sorted(brackets, key=lambda t: t[1])


def _value_at_threshold(brackets, x: float):
    value = 0.0
    for _, threshold, _, v in brackets:
        if threshold <= x:
            value = v
    return value


def _scale_changes(path: str, scale, source, target) -> dict:
    a, b = _active_brackets(scale, source), _active_brackets(scale, target)
    if [(s, v) for _, s, _, v in a] == [(s, v) for _, s, _, v in b]:
        return {}
    out = {}
    if len(a) == len(b) and [i for i, *_ in a] == [i for i, *_ in b]:
        for (i, s, field, v), (_, s_b, _, v_b) in zip(a, b, strict=True):   # same brackets: copy one by one
            if s != s_b:
                out[f"{path}.brackets[{i}].threshold"] = s
            if v != v_b:
                out[f"{path}.brackets[{i}].{field}"] = v
        return out
    # Different number of brackets: keep the target thresholds and set the source value at each of them.
    # Exact if every threshold where the source value changes is a target threshold.
    thresholds_b = {s for _, s, _, _ in b}
    previous = 0.0
    for _, s, _, v in a:
        if v != previous and s not in thresholds_b:
            raise ScaleNotReducible(path, s, source, target)
        previous = v
    for i, s, field, v_b in b:
        v = _value_at_threshold(a, s)
        if v != v_b:
            out[f"{path}.brackets[{i}].{field}"] = v
    return out


def prior_law_changes(parameters, source: str, target: str) -> tuple[dict, list[str]]:
    """Changes (``path -> value``, format of :func:`reform_class`) that give, at instant ``target``, the
    parameters in force at instant ``source`` (``"2024-01-01"``).

    Serves the decomposition "law of year N-1 on the data of year N". Returns also the leaves without value
    at ``source`` but defined at ``target`` (created in between: nothing to restore, to be reported)."""
    from openfisca_core.parameters import Parameter, ParameterNode, ParameterScale

    out: dict = {}
    absent: list[str] = []

    def walk(node, path):
        if isinstance(node, ParameterScale):
            out.update(_scale_changes(path, node, source, target))
        elif isinstance(node, Parameter):
            a, b = _value(node, source), _value(node, target)
            if a != b:
                if a is None:
                    absent.append(path)
                else:
                    out[path] = a
        elif isinstance(node, ParameterNode):
            for name, child in node.children.items():
                walk(child, f"{path}.{name}" if path else name)

    walk(parameters, "")
    return out, absent
