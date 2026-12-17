"""Extra panels: navigation items a country adds to the generic interface (hook ``extra_panels``).

A country with pages of its own (a validation against an external model, typical households…) gives them to
:func:`openfisca_policy_app.shiny.app.create_app` without forking the interface: each :class:`Panel` holds a
navigation item (``ui.nav_panel`` or ``ui.nav_menu``) and, optionally, the server function filling its outputs,
called as ``server(input, output, session)`` inside the server of the app. The panels are inserted, in order,
before the « About » tab. Their content is the country's: the generic interface neither reads nor translates it.

Three ways to give them:

- ``create_app(country, language, extra_panels=[Panel(...), ...])``;
- a method ``extra_panels(language) -> list[Panel]`` on the adapter, read when ``extra_panels`` is not passed
  (the case of ``python -m openfisca_policy_app.shiny``). It is duck-typed, not part of the engine contract
  (:class:`~openfisca_policy_app.engine.Country` does not depend on Shiny);
- (0.7) an entry point of the group ``openfisca_policy_app.panels`` named like the country entry point
  (``tunisia``), whose value is a callable ``(language) -> list[Panel]``, read when the country is loaded by
  name and ``extra_panels`` is not passed. A distribution other than the adapter's (an app of the country)
  gives its pages to the generic interface this way, without the adapter depending on it::

      [project.entry-points."openfisca_policy_app.panels"]
      tunisia = "app.panels:extra_panels"

The adapter's panels come first, then the installed ones.

(0.9.1) The « Typical households » tab of the contract (:mod:`openfisca_policy_app.shiny.typical_households`) comes
first, before the country's panels, unless the panels hold :data:`TYPICAL_HOUSEHOLDS`: the tab takes its place
(dropped if the adapter does not implement the contract). With the generic tabs hidden, the first tab is the
landing page: a country whose own dashboard must stay first places the tab after it.

Output and input ids share the namespace of the app: prefix them, or use a Shiny module
(``Panel(nav=ui.nav_panel(title, panel_ui("validation")), server=lambda i, o, s: panel_server("validation"))``).

>>> Panel(nav="item").server is None
True
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from importlib.metadata import entry_points
from typing import Any

#: Entry-point group of the panels given by installed distributions, named like the country entry point.
GROUP = "openfisca_policy_app.panels"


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


#: Placeholder of the « Typical households » tab among the country's panels (0.9.1).
TYPICAL_HOUSEHOLDS = Panel(nav="typical_households")


def placed(panels: Sequence[Panel], typical: Panel | None) -> list[Panel]:
    """``panels`` with the tab ``typical`` (``None``: none) at the place of :data:`TYPICAL_HOUSEHOLDS`, first
    without it.

    >>> a, b, t = Panel(nav="a"), Panel(nav="b"), Panel(nav="typical")
    >>> [p.nav for p in placed([a, b], t)], [p.nav for p in placed([a, TYPICAL_HOUSEHOLDS, b], t)]
    (['typical', 'a', 'b'], ['a', 'typical', 'b'])
    >>> [p.nav for p in placed([a, TYPICAL_HOUSEHOLDS], None)]
    ['a']
    """
    panels = list(panels)
    if not any(p is TYPICAL_HOUSEHOLDS for p in panels):
        return ([typical] if typical is not None else []) + panels
    return [q for p in panels for q in ((typical,) if p is TYPICAL_HOUSEHOLDS else (p,)) if q is not None]


def installed_panels(name: str, language: str) -> list[Panel]:
    """Panels of the entry points of :data:`GROUP` named ``name``, in the order of discovery (none if absent).

    >>> installed_panels("no-such-country", "fr")
    []
    """
    panels = []
    for entry_point in entry_points(group=GROUP):
        if entry_point.name == name:
            panels.extend(entry_point.load()(language))
    return panels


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
