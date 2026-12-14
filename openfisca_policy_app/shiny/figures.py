"""Plotly figures of the generic interface, rendered by ``shinywidgets`` (``output_widget`` / ``render_plotly``).

Two weight fixes taken from the Tunisian app (``ceq-tunisie-shiny/src/app/figures.py``, measured with Playwright
on 11/12/2026):

- ``plotly.graph_objects.FigureWidget`` is an anywidget whose ``_esm`` state holds the whole plotly JavaScript
  bundle (``package_data/widgetbundle.js``, about 5 MB), sent and re-evaluated for every figure. :class:`Figure`
  replaces it by a two-line loader importing the bundle from the app (:data:`BUNDLE_URL`, served as a static
  asset by :func:`static_assets`): the browser downloads and evaluates it once.
- ``render_plotly`` re-applies the layout to the widget, walking the whole template (0.16 s per figure with
  ``plotly_white``). :data:`TEMPLATE` keeps only the layout and the trace types used here (0.03 s).

:func:`deciles` builds a plain ``go.Figure`` (testable without Shiny); numbers use the separators of the
language (:data:`openfisca_policy_app.engine.formatting.SEPARATORS`).
"""

from __future__ import annotations

from pathlib import Path

import plotly
import plotly.graph_objects as go
import plotly.io as pio
from shinywidgets import output_widget, render_plotly

from openfisca_policy_app.engine.formatting import DEFAULT_LANGUAGE, SEPARATORS

CONFIG = {"displaylogo": False}
#: Height (px) of figures that do not set one (without it shinywidgets squeezes the figure into its card).
HEIGHT = 380
BASELINE_COLOR, DELTA_COLORS = "#4f81bd", ("#c0504d", "#2e7d32")

BUNDLE_FOLDER = Path(plotly.__file__).parent / "package_data"
BUNDLE_URL = "plotly-widget"
LOADER = (f'const m = await import(new URL("{BUNDLE_URL}/widgetbundle.js", document.baseURI).href);\n'
          "export default m.default;\n")

_WHITE = pio.templates["plotly_white"]
TEMPLATE = go.layout.Template(
    layout={k: v for k, v in _WHITE.layout.to_plotly_json().items()
            if k not in ("geo", "polar", "scene", "ternary", "coloraxis", "colorscale", "mapbox", "map", "smith")},
    data={k: v for k, v in _WHITE.data.to_plotly_json().items() if k in ("bar", "scatter")})


class Figure(go.FigureWidget):
    """``FigureWidget`` whose JavaScript is imported from the app instead of being copied into its state."""

    _esm = LOADER


#: Decorator of figure outputs (a function returning :func:`widget`).
render_figure = render_plotly


def static_assets() -> dict[str, Path]:
    """``App(static_assets=...)`` entry serving the plotly bundle loaded by :class:`Figure`."""
    return {f"/{BUNDLE_URL}": BUNDLE_FOLDER}


def output_figure(id: str):
    """Figure output at the figure's height (``fill=False``: a fillable card would squeeze it)."""
    return output_widget(id, fill=False)


def widget(fig: go.Figure) -> tuple[Figure, dict]:
    """Value returned by a :data:`render_figure` function; build it inside the render function (a widget
    belongs to the Shiny session that builds it)."""
    return Figure(prepare(fig)), CONFIG


def prepare(fig: go.Figure) -> go.Figure:
    fig.update_layout(template=TEMPLATE)
    if fig.layout.height is None:
        fig.update_layout(height=HEIGHT)
    return fig


def separators(language: str | None) -> str:
    """Plotly ``layout.separators``: decimal mark then thousands separator."""
    thousands, decimal = SEPARATORS.get(language or DEFAULT_LANGUAGE, SEPARATORS[DEFAULT_LANGUAGE])
    return decimal + thousands


def deciles(table, delta: bool, language: str | None = None, x_title: str = "", y_title: str = "") -> go.Figure:
    """Bars of a :meth:`Result.deciles_table` (column 0 = decile; baseline in column 1, delta in column 3).
    Deltas are red when negative, green when positive; hover shows the value with the language's separators."""
    column = table.columns[3] if delta else table.columns[1]
    values = table[column]
    colors = [DELTA_COLORS[v >= 0] for v in values] if delta else BASELINE_COLOR
    fig = go.Figure(go.Bar(x=table.iloc[:, 0].astype(str), y=values, marker_color=colors, name=str(column),
                           hovertemplate="%{x} : %{y:,.0f}<extra></extra>"))
    fig.update_layout(separators=separators(language), margin={"l": 60, "r": 20, "t": 20, "b": 50},
                      xaxis_title=x_title, yaxis_title=y_title, yaxis_tickformat=",.0f", showlegend=False)
    if delta:
        fig.add_hline(y=0, line_width=1, line_color="black")
    return fig
