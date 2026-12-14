"""Generic Shiny interface of a country adapter: baseline, parametric reform, about.

It reads only the :class:`~openfisca_policy_app.engine.Country` contract: identity, aggregates, income
concepts, variants, parameter sections, warnings and catalog. Nothing in it names a country.

Run: ``POLICY_APP_COUNTRY=<entry point> shiny run openfisca_policy_app.shiny.app:app`` or
``python -m openfisca_policy_app.shiny`` (environment: ``POLICY_APP_COUNTRY``, ``POLICY_APP_LANGUAGE``).

Limits (0.2): computations run in the server process, one at a time (no background worker, no
pre-warming); the editable values are read on ``country.reference_system()`` at the survey year, whatever
the variant chosen.
"""

from __future__ import annotations

import dataclasses
import importlib.metadata
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from shiny import App, reactive, render, ui  # noqa: E402

from openfisca_policy_app.engine import Country, ResultCache, cache_key, load_country, simulate, validate  # noqa: E402
from openfisca_policy_app.shiny import params  # noqa: E402
from openfisca_policy_app.shiny.texts import interface_texts  # noqa: E402

COUNTRY_VARIABLE, LANGUAGE_VARIABLE = "POLICY_APP_COUNTRY", "POLICY_APP_LANGUAGE"


def _versions(country: Country, system=None) -> dict[str, str]:
    """Versions of the engine stack, of the adapter's package and of the packages of the reference system's
    classes (the country legislation package)."""
    names = ["openfisca-core", "openfisca-ceq", "openfisca-policy-app"]
    distributions = importlib.metadata.packages_distributions()
    modules = [type(country).__module__]
    while system is not None:  # a reform keeps its reference system in ``baseline``
        modules += [c.__module__ for c in type(system).__mro__]
        system = getattr(system, "baseline", None)
    for module in modules:
        names += distributions.get(module.split(".")[0], [])
    out = {}
    for name in names:
        key = name.lower().replace("_", "-")
        if key in out:
            continue
        try:
            out[key] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            continue
    return out


def _round(df, digits=2):
    return df.round(digits)


def create_app(country: Country | None = None, language: str | None = None) -> App:
    """Shiny app of ``country`` (default: the entry point named by ``POLICY_APP_COUNTRY``)."""
    language = language or os.environ.get(LANGUAGE_VARIABLE) or "fr"
    if country is None:
        country = load_country(os.environ[COUNTRY_VARIABLE], language=language)
    texts = interface_texts(country)

    def t(key, /, **values):
        return texts.text(key, language, **values)

    country_name = t(country.name)
    system = country.reference_system()
    defaults = country.default_options()
    year = country.year(defaults)
    fields = params.fields(country, system, year, language, texts)
    cache = ResultCache(size=8)
    unit = t("unit.per_capita", currency=country.currency)

    variants = {v: t(f"variant.{v}") for v in country.variants}
    concepts = {c.variable: t(c.label) for c in country.income_concepts}

    sections = []
    for section in country.parameter_sections:
        inputs = [ui.input_numeric(f.id, f.label, value=round(f.displayed, 10))
                  for f in fields if f.section == section.label]
        if inputs:
            sections.append(ui.accordion_panel(t(section.label), *inputs))
    editor = ui.accordion(*sections, open=False) if sections else ui.p(t("text.no_sections"))

    app_ui = ui.page_navbar(
        ui.nav_panel(
            t("tab.baseline"),
            ui.output_ui("warnings_baseline"),
            ui.p(t("text.baseline_intro", year=year, survey_year=country.survey_year, currency=country.currency)),
            ui.layout_columns(
                ui.card(ui.card_header(t("heading.aggregates")), ui.output_data_frame("baseline_aggregates")),
                ui.card(ui.card_header(t("heading.inequality")), ui.output_data_frame("baseline_inequality")),
                col_widths=(6, 6)),
            ui.card(ui.card_header(t("heading.deciles", unit=unit)), ui.output_plot("baseline_deciles")),
        ),
        ui.nav_panel(
            t("tab.reform"),
            ui.layout_sidebar(
                ui.sidebar(
                    ui.input_action_button("simulate", t("button.simulate"), class_="btn-primary"),
                    ui.input_action_button("reset", t("button.reset")),
                    editor, width=420),
                ui.output_ui("warnings_reform"),
                ui.output_ui("reform_status"),
                ui.card(ui.card_header(t("heading.aggregates")), ui.output_data_frame("reform_aggregates")),
                ui.card(ui.card_header(t("heading.inequality")), ui.output_data_frame("reform_inequality")),
                ui.card(ui.card_header(t("heading.deciles_delta", unit=unit)), ui.output_plot("reform_deciles")),
                ui.download_button("download", t("button.download")),
            ),
        ),
        ui.nav_panel(t("tab.about"), ui.output_ui("about")),
        sidebar=ui.sidebar(
            ui.input_select("variant", t("input.variant"), variants, selected=defaults.variant),
            ui.input_select("concept", t("input.concept"), concepts),
            open="always" if len(variants) > 1 else "desktop", width=260),
        title=t("app.title", country=country_name),
        id="tabs",
    )

    def server(input, output, session):
        submitted = reactive.value({})
        errors = reactive.value([])

        def options():
            return dataclasses.replace(defaults, variant=input.variant())

        def run(changes):
            opts = options()
            key = cache_key(country.cache_content(opts, changes))
            result = cache.get(key)
            if result is None:
                result = simulate(country, opts, changes)
                cache[key] = result
            return result

        @reactive.calc
        def baseline():
            return run({})

        @reactive.calc
        def reform():
            return run(submitted())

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
                ui.update_numeric(f.id, value=round(f.displayed, 10))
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
            table = baseline().aggregates_table(language)
            return _round(table.iloc[:, :2], 1)

        @render.data_frame
        def baseline_inequality():
            table = baseline().inequality_table(language)
            return _round(table.iloc[:, [0, 1, 4]], 4)

        def deciles_plot(result, delta: bool):
            table = result.deciles_table(input.concept(), language)
            figure, axis = plt.subplots(figsize=(9, 3.5))
            labels = table.iloc[:, 0].astype(str)
            if delta:
                axis.bar(labels, table.iloc[:, 3], color="#c0504d")
                axis.axhline(0, color="black", linewidth=0.8)
            else:
                axis.bar(labels, table.iloc[:, 1], color="#4f81bd")
            axis.set_xlabel(t("column.decile"))
            figure.tight_layout()
            return figure

        @render.plot
        def baseline_deciles():
            return deciles_plot(baseline(), delta=False)

        @render.ui
        def reform_status():
            parts = []
            if errors():
                parts.append(ui.div(ui.strong(t("text.errors")), ui.tags.ul(*[ui.tags.li(e) for e in errors()]),
                                    class_="alert alert-danger"))
            result = reform()
            if result.unchanged:
                parts.append(ui.p(t("text.no_change")))
            else:
                parts.append(ui.div(ui.strong(t("text.changes")),
                                    ui.tags.ul(*[ui.tags.li(f"{p} = {v:g}") for p, v in result.changes.items()])))
            parts.append(ui.p(t("text.duration", households=result.n_households, seconds=result.duration,
                                cache=result.cache_key[:12]), class_="text-muted small"))
            return ui.div(*parts)

        @render.data_frame
        def reform_aggregates():
            return _round(reform().aggregates_table(language), 2)

        @render.data_frame
        def reform_inequality():
            return _round(reform().inequality_table(language), 4)

        @render.plot
        def reform_deciles():
            return deciles_plot(reform(), delta=True)

        @render.download_button(filename=lambda: f"policy-app-{country.code}-{reform().cache_key[:12]}.json")
        def download():
            yield reform().to_json()

        @render.ui
        def about():
            fingerprint = country.data_fingerprint(options()) or t("about.none")
            rows = [(t("about.country"), country_name), (t("about.currency"), country.currency),
                    (t("about.survey_year"), str(country.survey_year)), (t("about.dataset"), fingerprint),
                    (t("input.variant"), variants.get(input.variant(), input.variant()))]
            versions = ", ".join(f"{k} {v}" for k, v in _versions(country, system).items())
            rows.append((t("about.versions"), versions))
            items = country.warnings(options(), language)
            return ui.div(
                ui.tags.table(*[ui.tags.tr(ui.tags.th(k), ui.tags.td(v)) for k, v in rows], class_="table"),
                ui.h5(t("text.warnings")),
                ui.tags.ul(*[ui.tags.li(w) for w in items]) if items else ui.p(t("text.no_warnings")))

    return App(app_ui, server)


def __getattr__(name):
    # ``shiny run openfisca_policy_app.shiny.app:app`` builds the app on first access only.
    if name == "app":
        return create_app()
    raise AttributeError(name)
