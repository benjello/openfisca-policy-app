"""Common style sheet of the suite: every token used is defined, and every ``--tbs-`` colour has a dark value."""

import re

from openfisca_policy_app.shiny import SUITE_CSS


def _blocks():
    text = SUITE_CSS.read_text(encoding="utf-8")
    light = text[text.index('[data-bs-theme="light"]') :]
    light = light[: light.index("}")]
    dark = text[text.index('[data-bs-theme="dark"] {') :]
    dark = dark[: dark.index("}")]
    return text, light, dark


def test_tokens_used_are_defined():
    text, light, _ = _blocks()
    defined = set(re.findall(r"(--(?:tbs|suite)-[\w-]+)\s*:", light))
    used = set(re.findall(r"var\((--(?:tbs|suite)-[\w-]+)", text))
    assert used <= defined, sorted(used - defined)


def test_every_tbs_colour_has_a_dark_value():
    _, light, dark = _blocks()
    tokens = lambda block: set(re.findall(r"(--tbs-[\w-]+)\s*:", block))  # noqa: E731
    assert tokens(light) == tokens(dark), sorted(tokens(light) ^ tokens(dark))
    assert "--tbs-graphe-trace" in tokens(light)
