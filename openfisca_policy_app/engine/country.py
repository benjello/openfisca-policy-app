"""The ``Country`` contract: what a country adapter supplies to the generic engine.

An adapter subclasses :class:`Country`, fills the class attributes and implements the two abstract
methods (:meth:`Country.reference_system`, :meth:`Country.build_scenario`). Every other method has a
generic default that an adapter may override to keep its own conventions (cache content, aggregates,
statistics), e.g. to stay bit-for-bit identical to a pre-existing app.

Adapters are discovered through the entry-point group ``openfisca_policy_app.countries``
(:mod:`openfisca_policy_app.engine.registry`)::

    [project.entry-points."openfisca_policy_app.countries"]
    tunisia = "ceq_tunisie.app:COUNTRY"
"""

from __future__ import annotations

import dataclasses
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from openfisca_policy_app.engine import statistics
from openfisca_policy_app.engine.i18n import ENGINE_CATALOG, Catalog

BASELINE, REFORM = "baseline", "reform"


@dataclass(frozen=True)
class Aggregate:
    """An aggregate shown by the app: ``label`` is a catalog key; ``sign`` is +1 for an income or a
    benefit, -1 for a tax or a contribution; ``group`` is the CEQ group (``direct_taxes``,
    ``indirect_taxes``, ``contributions``, ``direct_transfers``, ``indirect_subsidies``, ``in_kind``,
    ``income``)."""

    variable: str
    label: str
    sign: int = 1
    group: str = "income"


@dataclass(frozen=True)
class IncomeConcept:
    """A CEQ income concept (household variable) with an optional poverty line (per capita, same unit)."""

    variable: str
    label: str
    poverty_line: float | None = None


@dataclass(frozen=True)
class ParameterSection:
    """A group of editable parameters shown together by an interface: ``label`` is a catalog key;
    ``parameters`` are dotted paths of parameters, scales or nodes (a node stands for its scalar and scale
    descendants that have a value at the simulated year)."""

    label: str
    parameters: tuple[str, ...]


@dataclass(frozen=True)
class Options:
    """Base options of a simulation request. Countries subclass it (frozen dataclass) to add their own
    fields; :meth:`to_dict` feeds the cache key and the exported result."""

    variant: str = "reference"
    year: int | None = None

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


@dataclass
class Scenario:
    """Simulations built by a country: ``simulations["baseline"]`` always; ``simulations["reform"]`` only
    when there are changes. ``native`` keeps the country's own scenario object (survey scenario, etc.)
    for its overridden hooks."""

    simulations: dict[str, Any]
    period: str
    native: Any = None
    extra: dict = field(default_factory=dict)


class Country(ABC):
    """Base class of a country adapter (see module docstring)."""

    #: Short code (``tn``, ``sn``) used by the registry and the deployment.
    code: str = ""
    #: Entry-point name the adapter was loaded under (set by :func:`~openfisca_policy_app.engine.load_country`;
    #: differs from :attr:`code`, e.g. ``senegal`` / ``sn``). Used by the reproduction script.
    registry_name: str = ""
    #: Catalog key of the country name.
    name: str = "country.name"
    #: Currency symbol used in units (``DT``, ``FCFA``).
    currency: str = ""
    survey_year: int = 0
    #: Aggregates shown by the app, in display order.
    aggregates: tuple[Aggregate, ...] = ()
    #: CEQ income concepts for statistics (Gini, poverty, deciles), in display order.
    income_concepts: tuple[IncomeConcept, ...] = ()
    #: Entity key -> weight variable (e.g. ``{"household": "household_weight"}``).
    weights: dict[str, str] = {}
    #: Key of the household entity and variable of its number of people (per-capita statistics).
    household_entity: str = "household"
    people_variable: str = "number_of_people"
    #: Country texts (merged over the engine catalog).
    catalog: Catalog = Catalog({})
    options_class: type[Options] = Options
    #: Values accepted by ``Options.variant`` (catalog key of each label: ``variant.<value>``), first =
    #: default. Optional (0.2): a country with one variant keeps the default.
    variants: tuple[str, ...] = ("reference",)
    #: Parameters an interface offers for editing, by section. Optional (0.2): empty means none offered.
    parameter_sections: tuple[ParameterSection, ...] = ()
    #: Extended statistics (0.3): concept that ranks people into deciles (default: first income concept,
    #: CEQ market income), concept whose change defines winners and losers (default: last income concept),
    #: and the change per capita under which a person is unchanged (currency units per year).
    rank_concept: str = ""
    welfare_concept: str = ""
    change_tolerance: float = 1.0

    # --- required -------------------------------------------------------------------------------

    @abstractmethod
    def reference_system(self):
        """Reference tax-benefit system (parameters shown and edited by the app)."""

    @abstractmethod
    def build_scenario(self, options: Options, reform) -> Scenario:
        """Scenario of ``options``; ``reform`` is a ``Reform`` class to apply to the reference system for
        the ``reform`` simulation, or ``None`` (then only ``baseline`` is built)."""

    # --- defaults --------------------------------------------------------------------------------

    def default_options(self) -> Options:
        return self.options_class(year=self.survey_year)

    def year(self, options: Options) -> int:
        """Simulated year (reform changes apply from it)."""
        return int(options.year if options.year is not None else self.survey_year)

    def data_fingerprint(self, options: Options) -> str:
        """Identity of the dataset used under ``options`` (sealed dataset name, hash); part of the cache
        key. Empty for a country without data versioning."""
        return ""

    def cache_content(self, options: Options, changes: dict[str, float]) -> dict:
        """What the cache key hashes (see :func:`openfisca_policy_app.engine.cache.cache_key`)."""
        return {"options": options.to_dict(), "changes": sorted(changes.items()),
                "dataset": self.data_fingerprint(options)}

    def warnings(self, options: Options, language: str | None = None) -> list[str]:
        """Texts an interface must show next to the results of ``options`` (conventions that are not law,
        missing parts of the model, data limits). Optional (0.2): none by default."""
        return []

    def texts(self) -> Catalog:
        return ENGINE_CATALOG.merged(self.catalog)

    def label(self, key: str, language: str | None = None, **values) -> str:
        return self.texts().text(key, language, **values)

    def household_values(self, scenario: Scenario, variable: str, simulation_name: str) -> np.ndarray:
        """Values of ``variable`` by household (person variables summed over the household)."""
        simulation = scenario.simulations[simulation_name]
        values = np.asarray(simulation.calculate_add(variable, scenario.period), dtype=float)
        entity = simulation.tax_benefit_system.get_variable(variable, check_existence=True).entity
        if entity.is_person:
            household = simulation.populations[self.household_entity]
            values = np.asarray(household.sum(values), dtype=float)
        return values

    def aggregate(self, scenario: Scenario, variable: str, simulation_name: str) -> float:
        """Weighted sum of ``variable``: weight of its entity (from :attr:`weights`); a person variable
        without person weight is summed by household and weighted by the household weight."""
        simulation = scenario.simulations[simulation_name]
        entity = simulation.tax_benefit_system.get_variable(variable, check_existence=True).entity
        weight_variable = self.weights.get(entity.key)
        if weight_variable is None and entity.is_person:
            values = self.household_values(scenario, variable, simulation_name)
            weight_variable = self.weights.get(self.household_entity)
        else:
            values = np.asarray(simulation.calculate_add(variable, scenario.period), dtype=float)
        if weight_variable is None:
            raise KeyError(f"no weight variable declared for entity {entity.key!r} (Country.weights)")
        weights = np.asarray(simulation.calculate(weight_variable, scenario.period), dtype=float)
        return float((values * weights).sum())

    def statistics(self, scenario: Scenario, simulation_name: str) -> dict:
        """CEQ statistics of the income concepts (schema of :func:`statistics.ceq_statistics`)."""
        weight = self.household_values(scenario, self.weights[self.household_entity], simulation_name)
        people = self.household_values(scenario, self.people_variable, simulation_name)
        incomes = {c.variable: self.household_values(scenario, c.variable, simulation_name)
                   for c in self.income_concepts}
        lines = {c.variable: c.poverty_line for c in self.income_concepts}
        return statistics.ceq_statistics(incomes, weight, people, lines)

    def extended_statistics(self, scenario: Scenario) -> dict:
        """Incidence by decile and instrument, Kakwani, Reynolds-Smolensky, winners and losers
        (:func:`statistics.extended_statistics`). Instruments are the aggregates of a fiscal group
        (:data:`statistics.INCIDENCE_GROUPS`). ``scenario`` has a ``reform`` simulation or not (then the
        reform equals the baseline). Return ``{}`` to opt out."""
        if not self.income_concepts:
            return {}
        names = [BASELINE, REFORM if REFORM in scenario.simulations else BASELINE]
        rank = self.rank_concept or self.income_concepts[0].variable
        welfare = self.welfare_concept or self.income_concepts[-1].variable

        def values(variable, name):
            return self.household_values(scenario, variable, name)

        instruments = {a.variable: (a.sign, values(a.variable, names[0]), values(a.variable, names[1]))
                       for a in self.aggregates if a.group in statistics.INCIDENCE_GROUPS}
        return statistics.extended_statistics(
            values(rank, BASELINE), instruments, values(welfare, names[0]), values(welfare, names[1]),
            {c.variable: values(c.variable, BASELINE) for c in self.income_concepts},
            values(self.weights[self.household_entity], BASELINE), values(self.people_variable, BASELINE),
            self.change_tolerance)

    def number_of_households(self, scenario: Scenario) -> int:
        return int(scenario.simulations[BASELINE].populations[self.household_entity].count)
