"""CEQ statistics of a simulation, on arrays (``openfisca_ceq.tools.statistics``).

Fixed schema, shared by every country:

- ``summary``: one row per income concept (index), columns ``mean_per_capita`` (person-weighted mean of
  the per-capita income), ``gini`` (person-weighted, on per-capita income) and ``headcount`` (share of
  people under the poverty line; ``nan`` without a line);
- ``deciles``: concept -> table indexed by decile (1 to 10, people ranked by per-capita income of that
  concept), columns ``mean_per_capita`` and ``population_share_pct``.
"""

from __future__ import annotations

from collections.abc import Mapping

import pandas as pd
from openfisca_ceq.tools import statistics as ceq

SUMMARY_COLUMNS = ("mean_per_capita", "gini", "headcount")
DECILE_COLUMNS = ("mean_per_capita", "population_share_pct")


def ceq_statistics(incomes: Mapping[str, object], household_weight, people,
                   poverty_lines: Mapping[str, float | None] | None = None) -> dict:
    """Statistics of household ``incomes`` (concept -> array) weighted by ``household_weight`` times
    ``people`` (persons per household)."""
    poverty_lines = poverty_lines or {}
    weights = ceq.person_weights(household_weight, people)
    rows, deciles = {}, {}
    for concept, values in incomes.items():
        per_capita = ceq.per_capita(values, people)
        line = poverty_lines.get(concept)
        rows[concept] = {
            "mean_per_capita": ceq.weighted_mean(per_capita, weights),
            "gini": ceq.gini(per_capita, weights),
            "headcount": float("nan") if line is None else ceq.headcount(per_capita, line, weights),
        }
        table = ceq.decile_table(per_capita, ceq.decile_labels(per_capita, weights), weights)
        deciles[concept] = table.rename(columns={"mean": "mean_per_capita"})[list(DECILE_COLUMNS)]
    summary = pd.DataFrame.from_dict(rows, orient="index", columns=list(SUMMARY_COLUMNS))
    summary.index.name = "concept"
    return {"summary": summary, "deciles": deciles}


def to_records(stats: dict) -> dict:
    """JSON-ready form of :func:`ceq_statistics` output (no rounding; ``nan`` kept as ``NaN``)."""
    return {
        "summary": stats["summary"].reset_index().to_dict(orient="records"),
        "deciles": {concept: table.reset_index().to_dict(orient="records")
                    for concept, table in stats["deciles"].items()},
    }
