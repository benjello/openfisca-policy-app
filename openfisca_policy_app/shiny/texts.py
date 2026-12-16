"""Texts of the generic interface (merged between the engine catalog and the country catalog)."""

from openfisca_policy_app.engine.i18n import ENGINE_CATALOG, Catalog

SHINY_CATALOG = Catalog({
    "fr": {
        "app.title": "Public Policy Lab — {country}",
        "tab.baseline": "Référence",
        "tab.reform": "Simuler une réforme",
        "tab.about": "À propos",
        "input.variant": "Variante",
        "input.concept": "Concept de revenu (figure des déciles)",
        "button.simulate": "Simuler",
        "button.reset": "Revenir au droit",
        "button.download": "Exporter le résultat (JSON)",
        "button.download_script": "Exporter le script de reproduction (Python)",
        "text.download_script": ("Le script recalcule ce résultat avec les mêmes options et modifications, "
                                 "puis vérifie la clé, l'empreinte des données et chaque agrégat ; "
                                 "il signale les versions qui diffèrent. Il suppose le pays et ses données installés."),
        "text.baseline_intro": ("Législation de {year} appliquée aux données de l'enquête {survey_year}, sans réforme. "
                                "Montants en millions de {currency} par an."),
        "text.no_change": "Aucun paramètre modifié : la réforme est égale à la référence.",
        "text.changes": "Paramètres modifiés",
        "text.errors": "Saisie refusée",
        "text.no_sections": "Ce pays ne propose aucun paramètre à modifier.",
        "text.warnings": "Avertissements",
        "text.no_warnings": "Aucun avertissement déclaré par le pays.",
        "text.computing": "Calcul en cours…",
        "text.duration": "{households} ménages, calculé en {seconds} s.",
        "text.computing_since": "Calcul en cours depuis {seconds} s…",
        "text.waiting": "En attente : {ahead} calcul(s) devant, depuis {seconds} s.",
        "text.cancelled": "Calcul annulé.",
        "text.failed": "Le calcul a échoué : {message}",
        "button.cancel": "Annuler le calcul",
        "heading.aggregates": "Agrégats",
        "heading.inequality": "Inégalités et pauvreté",
        "heading.deciles": "Revenu moyen par tête, par décile ({unit})",
        "heading.deciles_delta": "Variation du revenu moyen par tête, par décile ({unit})",
        "heading.incidence": "Incidence nette par décile de « {concept} » (% du revenu)",
        "heading.winners": "Gagnants et perdants par décile de « {concept} »",
        "heading.progressivity": "Progressivité des instruments (indice de Kakwani)",
        "text.incidence": ("Somme pondérée de l'instrument rapportée au revenu du décile ; positif pour une "
                           "prestation, négatif pour un impôt. Personnes classées par revenu par tête, déciles de "
                           "population."),
        "text.winners": ("Gagnant ou perdant : variation de « {concept} » par tête supérieure à {tolerance} "
                         "{currency} par an en valeur absolue."),
        "text.progressivity": ("Kakwani positif = progressif (impôt : concentration moins Gini de « {concept} » ; "
                               "prestation : Gini moins concentration)."),
        "about.country": "Pays",
        "about.currency": "Monnaie",
        "about.survey_year": "Année de l'enquête",
        "about.dataset": "Empreinte des données",
        "about.versions": "Versions",
        "about.cache_key": "Clé du dernier calcul",
        "about.none": "(non déclarée)",
        "param.bracket_threshold": "{name} — tranche {rank} : seuil",
        "param.bracket_rate": "{name} — tranche {rank} : taux (%)",
        "param.bracket_average_rate": "{name} — tranche {rank} : taux moyen (%)",
        "param.bracket_amount": "{name} — tranche {rank} : montant",
        "param.percent": "{label} (%)",
        "param.reference": "Valeur d'origine :",
        "block.dataset": "Jeu de données",
        "block.assumptions": "Hypothèses de modélisation",
        "block.legislation": "Législation",
        "text.dataset_note": ("Données auxquelles la législation est appliquée (enquête {survey_year}, année "
                              "simulée {year}) : communes à la référence et à la réforme."),
        "text.legislation_note": ("Paramètres de la loi en vigueur en {year} ; un paramètre modifié montre sa "
                                  "valeur d'origine."),
    },
    "en": {
        "app.title": "Public Policy Lab — {country}",
        "tab.baseline": "Baseline",
        "tab.reform": "Simulate a reform",
        "tab.about": "About",
        "input.variant": "Variant",
        "input.concept": "Income concept (decile chart)",
        "button.simulate": "Simulate",
        "button.reset": "Back to the law",
        "button.download": "Export the result (JSON)",
        "button.download_script": "Export the reproduction script (Python)",
        "text.download_script": ("The script recomputes this result with the same options and changes, then checks "
                                 "the key, the data fingerprint and every aggregate; it reports the versions that "
                                 "differ. It assumes the country and its data are installed."),
        "text.baseline_intro": ("Legislation of {year} applied to the {survey_year} survey data, without reform. "
                                "Amounts in millions of {currency} per year."),
        "text.no_change": "No parameter changed: the reform equals the baseline.",
        "text.changes": "Changed parameters",
        "text.errors": "Input refused",
        "text.no_sections": "This country offers no parameter to edit.",
        "text.warnings": "Warnings",
        "text.no_warnings": "No warning declared by the country.",
        "text.computing": "Computing…",
        "text.duration": "{households} households, computed in {seconds} s.",
        "text.computing_since": "Computing for {seconds} s…",
        "text.waiting": "Waiting: {ahead} computation(s) ahead, for {seconds} s.",
        "text.cancelled": "Computation cancelled.",
        "text.failed": "The computation failed: {message}",
        "button.cancel": "Cancel the computation",
        "heading.aggregates": "Aggregates",
        "heading.inequality": "Inequality and poverty",
        "heading.deciles": "Mean income per capita, by decile ({unit})",
        "heading.deciles_delta": "Change in mean income per capita, by decile ({unit})",
        "heading.incidence": "Net incidence by decile of “{concept}” (% of income)",
        "heading.winners": "Winners and losers by decile of “{concept}”",
        "heading.progressivity": "Progressivity of the instruments (Kakwani index)",
        "text.incidence": ("Weighted sum of the instrument over the income of the decile; positive for a benefit, "
                           "negative for a tax. People ranked by income per capita, population deciles."),
        "text.winners": ("Winner or loser: change in “{concept}” per capita above {tolerance} {currency} per year in "
                         "absolute value."),
        "text.progressivity": ("Positive Kakwani = progressive (tax: concentration minus Gini of “{concept}”; "
                               "benefit: Gini minus concentration)."),
        "about.country": "Country",
        "about.currency": "Currency",
        "about.survey_year": "Survey year",
        "about.dataset": "Data fingerprint",
        "about.versions": "Versions",
        "about.cache_key": "Key of the last computation",
        "about.none": "(not declared)",
        "param.bracket_threshold": "{name} — bracket {rank}: threshold",
        "param.bracket_rate": "{name} — bracket {rank}: rate (%)",
        "param.bracket_average_rate": "{name} — bracket {rank}: average rate (%)",
        "param.bracket_amount": "{name} — bracket {rank}: amount",
        "param.percent": "{label} (%)",
        "param.reference": "Original value:",
        "block.dataset": "Dataset",
        "block.assumptions": "Modelling assumptions",
        "block.legislation": "Legislation",
        "text.dataset_note": ("Data the legislation is applied to ({survey_year} survey, simulated year {year}): "
                              "shared by the baseline and the reform."),
        "text.legislation_note": ("Parameters of the law in force in {year}; a changed parameter shows its original "
                                  "value."),
    },
})


def interface_texts(country) -> Catalog:
    """Engine, then interface, then country texts (the country can override any interface text)."""
    return ENGINE_CATALOG.merged(SHINY_CATALOG).merged(country.catalog)
