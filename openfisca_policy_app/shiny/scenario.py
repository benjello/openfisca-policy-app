"""Blocks of a simulation scenario and the reference value of edited parameters (Shiny components).

A simulation request mixes three kinds of choices, which an interface keeps apart:

- **dataset** (:data:`DATASET`): which data the law is applied to: survey, simulated year, ageing or nowcast
  convention, calibration, adjustments;
- **modelling assumptions** (:data:`ASSUMPTIONS`, optional): conventions of the model that are not law (price
  pass-through, behavioural responses, non-compliance);
- **legislation** (:data:`LEGISLATION`): the parameters of the law, edited by the reform.

:func:`block` draws one of them (a titled card, same look in every app of the suite). :func:`with_reference`
wraps the input of a parameter so that its reference value (the law in force) shows under it as soon as the
displayed value differs, and the input is highlighted; the comparison runs in the browser
(:data:`SCENARIO_JS`, included by :func:`head`), so it needs no server round trip and works for numeric and
text inputs (text compared as a number when both sides read as one: ``"19 %"`` equals ``19``).
"""

from __future__ import annotations

import math

from shiny import ui

from openfisca_policy_app.engine.formatting import format_number
from openfisca_policy_app.shiny import WWW

DATASET = "dataset"
ASSUMPTIONS = "assumptions"
LEGISLATION = "legislation"
KINDS = (DATASET, ASSUMPTIONS, LEGISLATION)

#: Script comparing each wrapped input to its reference (``.parametre-reforme[data-reference]``).
SCENARIO_JS = WWW / "scenario.js"


def head() -> ui.Tag:
    """Script of :func:`with_reference`, to put once in the page head (the generic interface does it)."""
    return ui.tags.script(SCENARIO_JS.read_text(encoding="utf-8"))


def block(kind: str, title: str, *content, note: str | None = None) -> ui.Tag:
    """Titled card of one kind of choice (:data:`KINDS`), with an optional note under the title."""
    if kind not in KINDS:
        raise ValueError(f"block kind {kind!r}: expected one of {KINDS}")
    body = [ui.p(note, class_="bloc-note")] if note else []
    return ui.card(ui.card_header(title), ui.card_body(*body, *content), class_=f"bloc-scenario bloc-{kind}")


def reference_text(value: float, language: str | None = None, unit: str | None = None) -> str:
    """Reference value as shown under a modified input: up to 4 decimals, no trailing zeros."""
    if isinstance(value, float) and math.isfinite(value) and not value.is_integer():
        digits = next((d for d in range(1, 5) if math.isclose(round(value, d), value, abs_tol=1e-12)), 4)
    else:
        digits = 0
    text = format_number(value, language, digits)
    return f"{text} {unit}" if unit else text


def input_value(value: float) -> float | int:
    """Value put in a numeric input: rounded to 10 decimals, an integer shown without ``.0``."""
    value = round(value, 10)
    return int(value) if value == int(value) else value


def parameter_editor(fields, sections, t, language: str | None = None, prefix: str = "") -> ui.Tag:
    """Accordion of the editable parameters (:func:`openfisca_policy_app.shiny.params.fields`), one panel per
    section of ``sections`` (``Country.parameter_sections``), each input wrapped by :func:`with_reference`.
    ``prefix`` is put before each input id (:func:`openfisca_policy_app.shiny.params.field_id`) so that two
    editors of the same parameters can live in one page (reform tab, typical households)."""
    panels = []
    for section in sections:
        inputs = [with_reference(ui.input_numeric(prefix + f.id, f.label, value=input_value(f.displayed)),
                                 input_value(f.displayed),
                                 reference_text(f.displayed, language, "%" if f.percent else None),
                                 t("param.reference"))
                  for f in fields if f.section == section.label]
        if inputs:
            panels.append(ui.accordion_panel(t(section.label), *inputs))
    return ui.accordion(*panels, open=False) if panels else ui.p(t("text.no_sections"))


def reset_parameters(fields, prefix: str = "") -> None:
    """Put back the law in force in the inputs of :func:`parameter_editor` (inside a Shiny session)."""
    for f in fields:
        ui.update_numeric(prefix + f.id, value=input_value(f.displayed))


def with_reference(tag, reference, shown: str, label: str) -> ui.Tag:
    """``tag`` (an input container) followed by « ``label`` ``shown`` », visible only when the value of the
    input differs from ``reference`` (the value the input starts with, as the input displays it). The suite
    style shows ``shown`` struck through on the line of the input; ``label`` stays for screen readers and in
    the tooltip."""
    return ui.div(tag, ui.div(ui.span(label, class_="valeur-origine-libelle"), " ",
                              ui.span(shown, class_="valeur-origine-valeur"), class_="valeur-origine",
                              title=f"{label} {shown}"),
                  class_="parametre-reforme", data_reference=str(reference))
