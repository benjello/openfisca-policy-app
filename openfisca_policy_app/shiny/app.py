"""Generic Shiny interface of a country adapter: baseline, parametric reform, about.

It reads only the :class:`~openfisca_policy_app.engine.Country` contract: identity, aggregates, income
concepts, variants, parameter sections, warnings and catalog. Nothing in it names a country.

Run: ``POLICY_APP_COUNTRY=<entry point> shiny run openfisca_policy_app.shiny.app:app`` or
``python -m openfisca_policy_app.shiny`` (environment: ``POLICY_APP_COUNTRY``, ``POLICY_APP_LANGUAGE``).

Computations (0.6): in a background process (:mod:`openfisca_policy_app.engine.background`: one at a time for
the whole server, warm process started in advance, cancellable) when the country is loaded by name, which is
the case of ``python -m openfisca_policy_app.shiny`` (``POLICY_APP_BACKGROUND=0`` computes in the server
process); in the server process when a country object is given, unless a ``Worker`` is passed. Either way the
outputs wait for their result without blocking the other outputs of the session.

Generic tabs (0.7): ``generic_tabs=False`` (``POLICY_APP_GENERIC_TABS=0``) keeps only the country's panels and
« About », for a country whose own pages replace baseline and reform: no computation, no worker, no sidebar.

Limit: the editable values are read on ``country.reference_system()`` at the survey year, whatever the variant.
"""

from __future__ import annotations

import dataclasses
import functools
import os

from shiny import App, reactive, render, ui

from openfisca_policy_app.engine import (
    Country,
    ResultCache,
    cache_key,
    load_country,
    simulate,
    typical_households,
    validate,
    versions,
)
from openfisca_policy_app.engine.background import Cancelled, ComputationFailed, Timeout, Worker
from openfisca_policy_app.engine.formatting import format_number
from openfisca_policy_app.engine.provenance import script_filename
from openfisca_policy_app.shiny import SUITE_CSS, display, figures, params, scenario
from openfisca_policy_app.shiny.panels import Panel, checked, country_panels, installed_panels, placed
from openfisca_policy_app.shiny.texts import interface_texts
from openfisca_policy_app.shiny.typical_households import panel as typical_panel

COUNTRY_VARIABLE, LANGUAGE_VARIABLE = "POLICY_APP_COUNTRY", "POLICY_APP_LANGUAGE"
#: ``0`` computes in the server process even when the country is loaded by name.
BACKGROUND_VARIABLE, TIMEOUT_VARIABLE = "POLICY_APP_BACKGROUND", "POLICY_APP_TIMEOUT"
#: ``0`` hides the generic baseline and reform tabs (the country's panels replace them).
GENERIC_TABS_VARIABLE = "POLICY_APP_GENERIC_TABS"


def _input_value(value: float) -> float | int:
    """Value put in a numeric input: rounded to 10 decimals, an integer shown without ``.0``."""
    value = round(value, 10)
    return int(value) if value == int(value) else value


def create_app(country: Country | None = None, language: str | None = None,
               extra_panels: list[Panel] | None = None, worker: Worker | None = None,
               generic_tabs: bool | None = None) -> App:
    """Shiny app of ``country`` (default: the entry point named by ``POLICY_APP_COUNTRY``).

    ``extra_panels``: navigation items of the country, inserted before « About
    (:mod:`openfisca_policy_app.shiny.panels`); default: the adapter's ``extra_panels(language)`` if any, then,
    when the country is loaded by name, the panels installed under that name (group
    ``openfisca_policy_app.panels``).
    ``worker``: background computation; default: one when the country is loaded by name (module docstring).
    ``generic_tabs``: show the baseline and reform tabs (default: ``POLICY_APP_GENERIC_TABS``, else yes);
    hiding them requires at least one panel.
    """
    language = language or os.environ.get(LANGUAGE_VARIABLE) or "fr"
    if generic_tabs is None:
        generic_tabs = os.environ.get(GENERIC_TABS_VARIABLE, "1") != "0"
    name = None
    if country is None:
        name = os.environ[COUNTRY_VARIABLE]
        country = load_country(name, language=language)
        if worker is None and generic_tabs and os.environ.get(BACKGROUND_VARIABLE, "1") != "0":
            worker = Worker(functools.partial(load_country, name, language=language),
                            timeout=float(os.environ.get(TIMEOUT_VARIABLE, "900")))
    if extra_panels is None:
        extra_panels = country_panels(country, language) + (installed_panels(name, language) if name else [])
    panels = checked(extra_panels)
    texts = interface_texts(country)

    def t(key, /, **values):
        return texts.text(key, language, **values)

    # Contract of the typical households: tab before the country's panels, or at the place of TYPICAL_HOUSEHOLDS.
    panels = placed(panels, typical_panel(country, language, t) if typical_households.supported(country) else None)
    if not generic_tabs and not panels:
        raise ValueError("generic_tabs=False needs at least one extra panel")
    if not generic_tabs:
        worker = None                       # nothing to compute
    if worker is not None:
        worker.prepare()                    # the first computing process warms up while the app starts
    country_name = t(country.name)
    system = country.reference_system()
    defaults = country.default_options()
    year = country.year(defaults)
    fields = params.fields(country, system, year, language, texts)
    cache = ResultCache(size=8)
    unit = t("unit.per_capita", currency=country.currency)

    variants = {v: t(f"variant.{v}") for v in country.variants}
    concepts = {c.variable: t(c.label) for c in country.income_concepts}
    ordered = list(concepts)
    rank_label = concepts.get(country.rank_concept or (ordered[0] if ordered else ""), country.rank_concept)
    welfare_label = concepts.get(country.welfare_concept or (ordered[-1] if ordered else ""), country.welfare_concept)

    sections = []
    for section in country.parameter_sections:
        inputs = [scenario.with_reference(ui.input_numeric(f.id, f.label, value=_input_value(f.displayed)),
                                          _input_value(f.displayed),
                                          scenario.reference_text(f.displayed, language, "%" if f.percent else None),
                                          t("param.reference"))
                  for f in fields if f.section == section.label]
        if inputs:
            sections.append(ui.accordion_panel(t(section.label), *inputs))
    editor = ui.accordion(*sections, open=False) if sections else ui.p(t("text.no_sections"))

    generic = [ui.nav_panel(
            t("tab.baseline"),
            ui.output_ui("warnings_baseline"),
            ui.output_ui("baseline_status"),
            ui.p(t("text.baseline_intro", year=year, survey_year=country.survey_year, currency=country.currency)),
            ui.layout_columns(
                ui.card(ui.card_header(t("heading.aggregates")), ui.output_data_frame("baseline_aggregates")),
                ui.card(ui.card_header(t("heading.inequality")), ui.output_data_frame("baseline_inequality")),
                col_widths=(6, 6)),
            ui.card(ui.card_header(t("heading.deciles", unit=unit)), figures.output_figure("baseline_deciles")),
            ui.card(ui.card_header(t("heading.incidence", concept=rank_label)),
                    ui.output_data_frame("baseline_incidence"),
                    ui.p(t("text.incidence"), class_="text-muted small")),
        ),
        ui.nav_panel(
            t("tab.reform"),
            ui.layout_sidebar(
                ui.sidebar(
                    ui.input_action_button("simulate", t("button.simulate"), class_="btn-primary"),
                    ui.input_action_button("reset", t("button.reset")),
                    ui.input_action_button("cancel", t("button.cancel"), class_="btn-outline-secondary btn-sm"),
                    scenario.block(scenario.LEGISLATION, t("block.legislation"), editor,
                                   note=t("text.legislation_note", year=year)),
                    width=420),
                ui.output_ui("warnings_reform"),
                ui.output_ui("reform_status"),
                ui.card(ui.card_header(t("heading.aggregates")), ui.output_data_frame("reform_aggregates")),
                ui.card(ui.card_header(t("heading.inequality")), ui.output_data_frame("reform_inequality")),
                ui.card(ui.card_header(t("heading.deciles_delta", unit=unit)), figures.output_figure("reform_deciles")),
                ui.card(ui.card_header(t("heading.winners", concept=rank_label)),
                        ui.output_data_frame("reform_winners"),
                        ui.p(t("text.winners", concept=welfare_label, currency=country.currency,
                               tolerance=format_number(country.change_tolerance, language, 1)),
                             class_="text-muted small")),
                ui.card(ui.card_header(t("heading.progressivity")), ui.output_data_frame("reform_progressivity"),
                        ui.p(t("text.progressivity", concept=rank_label), class_="text-muted small")),
                ui.div(ui.download_button("download", t("button.download")),
                       ui.download_button("download_script", t("button.download_script")),
                       class_="d-flex gap-2"),
                ui.p(t("text.download_script"), class_="text-muted small"),
            ),
        )] if generic_tabs else []
    sidebar = ui.sidebar(
        scenario.block(scenario.DATASET, t("block.dataset"),
                       ui.input_select("variant", t("input.variant"), variants, selected=defaults.variant),
                       note=t("text.dataset_note", year=year, survey_year=country.survey_year)),
        ui.input_select("concept", t("input.concept"), concepts),
        open="always" if len(variants) > 1 else "desktop", width=320) if generic_tabs else None
    app_ui = ui.page_navbar(
        *generic,
        *[panel.nav for panel in panels],
        ui.nav_panel(t("tab.about"), ui.output_ui("about")),
        ui.nav_spacer(),
        ui.nav_control(ui.div(ui.input_dark_mode(id="mode"), class_="suite-reglages")),
        sidebar=sidebar,
        # Header of the suite (brand + context), as in tbs-explorer; style sheet of the suite (SUITE_CSS).
        title=ui.div(ui.span("Public Policy Lab", class_="marque"), ui.span(country_name, class_="contexte"),
                     class_="entete"),
        window_title=t("app.title", country=country_name),
        header=ui.head_content(ui.include_css(SUITE_CSS), scenario.head()),
        id="tabs",
    )

    def server(input, output, session):
        for panel in panels:
            if panel.server is not None:
                panel.server(input, output, session)
        submitted = reactive.value({})
        errors = reactive.value([])

        def options():
            return dataclasses.replace(defaults, variant=input.variant()) if generic_tabs else defaults

        def token(kind):
            return f"{session.id}:{kind}"

        async def compute(kind, opts, changes):
            key = cache_key(country.cache_content(opts, changes))
            result = cache.get(key)
            if result is None:
                if worker is None:
                    result = simulate(country, opts, changes)
                else:
                    result, _ = await worker.simulate(token(kind), key, country, opts, changes)
                cache[key] = result
            return result

        @reactive.extended_task
        async def baseline_task(opts):
            return await compute("baseline", opts, {})

        @reactive.extended_task
        async def reform_task(opts, changes):
            return await compute("reform", opts, changes)

        if generic_tabs:
            @reactive.effect
            def _launch_baseline():
                opts = options()
                with reactive.isolate():
                    baseline_task.cancel()
                    baseline_task.invoke(opts)

            @reactive.effect
            def _launch_reform():
                opts, changes = options(), submitted()
                with reactive.isolate():
                    reform_task.cancel()
                    reform_task.invoke(opts, changes)

        @reactive.effect
        @reactive.event(input.cancel)
        def _cancel():
            reform_task.cancel()

        @reactive.calc
        def baseline():
            return baseline_task.result()

        @reactive.calc
        def reform():
            return reform_task.result()

        def status_ui(task, kind):
            """Progress (waiting in the queue or computing, elapsed time) or failure of a computation."""
            status = task.status()
            if status == "running":
                reactive.invalidate_later(1)
                state = worker.state(token(kind)) if worker is not None else None
                if state is None:
                    text = t("text.computing")
                else:
                    seconds = format_number(state["elapsed"], language, 0)
                    text = (t("text.waiting", ahead=state["ahead"], seconds=seconds) if state["phase"] == "waiting"
                            else t("text.computing_since", seconds=seconds))
                return ui.div(ui.span(class_="spinner-border spinner-border-sm me-2", role="status"), text,
                              class_="alert alert-info")
            if status == "cancelled":
                return ui.div(t("text.cancelled"), class_="alert alert-secondary")
            if status == "error":
                try:
                    task.result()
                except Cancelled:
                    return ui.div(t("text.cancelled"), class_="alert alert-secondary")
                except ComputationFailed as exc:
                    return ui.div(t("text.failed", message=exc.message), class_="alert alert-danger")
                except (Timeout, Exception) as exc:  # noqa: BLE001 -- shown to the user
                    return ui.div(t("text.failed", message=str(exc)), class_="alert alert-danger")
            return None

        @render.ui
        def baseline_status():
            return status_ui(baseline_task, "baseline")

        @reactive.effect
        @reactive.event(input.simulate)
        def _simulate():
            changes = params.changes(fields, {f.id: input[f.id]() for f in fields})
            messages = validate(changes, system, year, language, catalog=texts)
            errors.set(messages)
            if not messages:
                submitted.set(changes)

        @reactive.effect
        @reactive.event(input.reset)
        def _reset():
            for f in fields:
                ui.update_numeric(f.id, value=_input_value(f.displayed))
            errors.set([])
            submitted.set({})

        def warnings_ui():
            items = country.warnings(options(), language)
            if not items:
                return None
            return ui.div(ui.strong(t("text.warnings")), ui.tags.ul(*[ui.tags.li(w) for w in items]),
                          class_="alert alert-warning")

        @render.ui
        def warnings_baseline():
            return warnings_ui()

        @render.ui
        def warnings_reform():
            return warnings_ui()

        @render.data_frame
        def baseline_aggregates():
            return display.aggregates(baseline(), language, reform=False)

        @render.data_frame
        def baseline_inequality():
            return display.inequality(baseline(), language, reform=False)

        def deciles_plot(result, delta: bool):
            table = result.deciles_table(input.concept(), language)
            return figures.widget(figures.deciles(table, delta, language, x_title=t("column.decile")))

        @render.data_frame
        def baseline_incidence():
            return display.incidence(baseline(), "baseline", language)

        @render.data_frame
        def reform_winners():
            return display.winners(reform(), language)

        @render.data_frame
        def reform_progressivity():
            return display.progressivity(reform(), language)

        @figures.render_figure
        def baseline_deciles():
            return deciles_plot(baseline(), delta=False)

        @render.ui
        def reform_status():
            parts = []
            if errors():
                parts.append(ui.div(ui.strong(t("text.errors")), ui.tags.ul(*[ui.tags.li(e) for e in errors()]),
                                    class_="alert alert-danger"))
            progress = status_ui(reform_task, "reform")
            if progress is not None or reform_task.status() != "success":
                return ui.div(*parts, progress)
            result = reform()
            if result.unchanged:
                parts.append(ui.p(t("text.no_change")))
            else:
                parts.append(ui.div(ui.strong(t("text.changes")),
                                    ui.tags.ul(*[ui.tags.li(line) for line in
                                                  display.change_lines(result.changes, fields, language)])))
            parts.append(ui.p(t("text.duration", households=format_number(result.n_households, language),
                                seconds=format_number(result.duration, language, 1)), class_="text-muted small"))
            return ui.div(*parts)

        @render.data_frame
        def reform_aggregates():
            return display.aggregates(reform(), language)

        @render.data_frame
        def reform_inequality():
            return display.inequality(reform(), language)

        @figures.render_figure
        def reform_deciles():
            return deciles_plot(reform(), delta=True)

        @render.download_button(filename=lambda: f"policy-app-{country.code}-{reform().cache_key[:12]}.json")
        def download():
            yield reform().to_json()

        @render.download_button(filename=lambda: script_filename(reform()))
        def download_script():
            yield reform().reproduction_script()

        @render.ui
        def about():
            fingerprint = country.data_fingerprint(options()) or t("about.none")
            variant = options().variant
            rows = [(t("about.country"), country_name), (t("about.currency"), country.currency),
                    (t("about.survey_year"), str(country.survey_year)), (t("about.dataset"), fingerprint),
                    (t("input.variant"), variants.get(variant, variant))]
            stack = (baseline().provenance.get("versions") if generic_tabs else None) or versions(country, system)
            rows.append((t("about.versions"), ", ".join(f"{k} {v}" for k, v in stack.items())))
            if generic_tabs:
                rows.append((t("about.cache_key"), reform().cache_key))
            items = country.warnings(options(), language)
            return ui.div(
                ui.tags.table(*[ui.tags.tr(ui.tags.th(k), ui.tags.td(v)) for k, v in rows], class_="table"),
                ui.h5(t("text.warnings")),
                ui.tags.ul(*[ui.tags.li(w) for w in items]) if items else ui.p(t("text.no_warnings")))

    return App(app_ui, server, static_assets=figures.static_assets())


def __getattr__(name):
    # ``shiny run openfisca_policy_app.shiny.app:app`` builds the app on first access only.
    if name == "app":
        return create_app()
    raise AttributeError(name)
