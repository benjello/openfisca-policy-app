"""Extra panels: navigation items a country adds to the generic interface (hook ``extra_panels``).

A country with pages of its own (a validation against an external model, typical households…) gives them to
:func:`openfisca_policy_app.shiny.app.create_app` without forking the interface: each :class:`Panel` holds a
navigation item (``ui.nav_panel`` or ``ui.nav_menu``) and, optionally, the server function filling its outputs,
called as ``server(input, output, session)`` inside the server of the app. The panels are inserted, in order,
before the « About » tab. Their content is the country's: the generic interface neither reads nor translates it.

Two ways to give them:

- ``create_app(country, language, extra_panels=[Panel(...), ...])``;
- a method ``extra_panels(language) -> list[Panel]`` on the adapter, read when ``extra_panels`` is not passed
  (the case of ``python -m openfisca_policy_app.shiny``). It is duck-typed, not part of the engine contract
  (:class:`~openfisca_policy_app.engine.Country` does not depend on Shiny).

Output and input ids share the namespace of the app: prefix them, or use a Shiny module
(``Panel(nav=ui.nav_panel(title, panel_ui("validation")), server=lambda i, o, s: panel_server("validation"))``).

>>> Panel(nav="item").server is None
True
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Panel:
    """A navigation item of the country and the server function filling it (``None``: static content)."""

    nav: Any
    server: Callable[[Any, Any, Any], None] | None = None


def country_panels(country, language: str) -> list[Panel]:
    """Panels declared by ``country`` through an ``extra_panels(language)`` method (none if absent).

    >>> class Plain: ...
    >>> country_panels(Plain(), "fr")
    []
    >>> class WithPanels:
    ...     def extra_panels(self, language):
    ...         return [Panel(nav=f"validation-{language}")]
    >>> [p.nav for p in country_panels(WithPanels(), "en")]
    ['validation-en']
    """
    hook = getattr(country, "extra_panels", None)
    return list(hook(language)) if callable(hook) else []


def checked(panels: Sequence[Panel]) -> list[Panel]:
    """``panels`` as a list, refusing anything that is not a :class:`Panel` (a bare nav item is a common slip).

    >>> checked([Panel(nav="a")])
    [Panel(nav='a', server=None)]
    >>> checked(["a"])
    Traceback (most recent call last):
    ...
    TypeError: extra_panels expects Panel items, got str
    """
    for panel in panels:
        if not isinstance(panel, Panel):
            raise TypeError(f"extra_panels expects Panel items, got {type(panel).__name__}")
    return list(panels)
