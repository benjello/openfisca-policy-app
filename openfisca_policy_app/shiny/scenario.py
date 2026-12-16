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


def with_reference(tag, reference, shown: str, label: str) -> ui.Tag:
    """``tag`` (an input container) followed by « ``label`` ``shown`` », visible only when the value of the
    input differs from ``reference`` (the value the input starts with, as the input displays it). The suite
    style shows ``shown`` struck through on the line of the input; ``label`` stays for screen readers and in
    the tooltip."""
    return ui.div(tag, ui.div(ui.span(label, class_="valeur-origine-libelle"), " ",
                              ui.span(shown, class_="valeur-origine-valeur"), class_="valeur-origine",
                              title=f"{label} {shown}"),
                  class_="parametre-reforme", data_reference=str(reference))
