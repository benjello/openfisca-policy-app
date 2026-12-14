# Mutualiser les outils de l'app entre pays

Note de réflexion du 14/12/2026. Rien n'a été exécuté : ni l'app, ni calcul, ni test. Les constats viennent
de la lecture du code et de captures d'écran existantes (`/tmp/shiny-sn-probe/*.png`, sonde du 14/12).

Convention de statut : **vérifié** = lu dans le code ou sur une capture ce jour (fichier cité) ;
**supposé** = déduit, non vérifié.

Documents liés, non recopiés ici : `docs/a-rattraper-policyengine.md` (manques face à PolicyEngine, codes A1-D4
repris ci-dessous), `ceq-tunisie/docs/notes/plan-app-ceq-multipays.md`, `ceq-tunisie-shiny/docs/backlog-multipays.md`,
`socle-socio-fiscal/docs/conventions/socle-et-surcharges.md`.

Numérotation : les § 1 à 4, 6 et 7 suivent les questions posées ; la question 5 (décisions) est au § 8,
pour venir après tous les constats.

## 0. Point de départ

- Socle, interface générique : 3 onglets (référence, réforme, à propos), 260 lignes
  (`openfisca_policy_app/shiny/app.py`). Elle ne lit que le contrat `Country` (`engine/country.py`). Vérifié.
- App tunisienne : 5 entrées de navigation (Tableau de bord, Simuler une réforme, Cas types, menu Validation,
  À propos), le menu Validation portant 3 panneaux et 10 sous-onglets (`ceq-tunisie-shiny/src/app/ui.py`,
  l. 320-330, 440-452, 547-568). Vérifié. Environ 6 000 lignes dans `src/app/*.py` (`wc -l`). Vérifié.
- L'adaptateur tunisien (`ceq-tunisie/src/ceq_tunisie/app.py`, l. 79-131) ne déclare ni `variants`, ni
  `parameter_sections`, ni `warnings` (crochets 0.2). Vérifié par lecture. Conséquence : servie par l'interface
  générique, la Tunisie aurait un éditeur vide et une seule variante. Supposé (non lancé).
- Les adaptateurs Sénégal et Mali déclarent les trois crochets (`openfisca-ceq-afrique-ouest/.../app.py`, l. 471-475,
  522, 609-675). Vérifié.

## 1. Inventaire des onglets et fonctions de ceq-tunisie-shiny

Légende : **(a)** déjà générique au socle ; **(b)** généralisable (crochet à ajouter, données pays exigées) ;
**(c)** propre à la Tunisie.

| Fonction | Fichiers sources | Statut | Crochet du contrat / prix | Données pays exigées |
|---|---|---|---|---|
| Chargement du pays par point d'entrée | `src/app/pays.py` | (a) | `load_country` existe | aucune |
| Agrégats baseline / réforme / écart | `server.py`, `simulation_tableau.py` | (a) | `aggregates`, `Result.aggregates_table` | aucune |
| Gini, pauvreté, déciles | `simulation_tableau.py` ; socle `engine/statistics.py` | (a) | `income_concepts`, `statistics()` | ligne de pauvreté |
| Export JSON avec empreinte | `ui.py` l. 186 ; socle `shiny/app.py` l. 236-238 | (a) | `Result.to_json`, `data_fingerprint` | jeu versionné |
| Validation de la saisie | `reform_build.py` ; socle `engine/validation.py` | (a) | `validate` | unités des paramètres |
| Tableau de bord précalculé (6 chiffres clés, 4 figures plotly, CSV) | `tableau_de_bord.py`, `figures.py`, `build_data.py` | (b) | chiffres clés déclarés par groupe CEQ (`Aggregate.group` existe déjà) ; cache de référence sur disque ; prix moyen (figures plotly) | aucune de plus si calculé en direct ; un dossier de précalcul sinon |
| Incidence par décile et par instrument | `build_data.incidence_par_decile` (décrit dans `docs/plan-tableau-de-bord.md`, E2) | (b) | fonction de `statistics.py`, à partir de `aggregates` et `sign` | aucune |
| Figures superposées référence / réforme | `simulation_tableau.py`, `figures.py` | (b) | aucune ; remplacer matplotlib dans `shiny/app.py` | aucune |
| Éditeur de paramètres avec périodes en vigueur, barèmes | `reform_param_ui.py` (l. 44-77, 140-170), `reform_tracker.py` | (b) | `parameter_sections` existe ; le socle a déjà `is_scale`, `params.fields` | sections choisies par le pays |
| Calcul en processus séparé, file, annulation, préchauffage | `calcul_fond.py` | (b) | crochet `prewarm(options)` facultatif ; le reste est générique | aucune |
| Cas types : waterfall, vue de côté, décomposition au clic | `cas_types.py` (821 l.), `ceq_tunisie/moteur/cas_types.py` | (b), prix élevé | `typical_households` : composition, grille de revenu, marches à afficher ; le socle fournit waterfall et grille | salaire minimum, régimes de cotisation, variables des marches |
| Imputation des marches indirectes par voisins ENBCV | `imputation_cas_types.py` | (b) | méthode générique (cellule, k voisins, élargissement) ; table ménage déclarée par le pays | composition et revenu par ménage de l'enquête |
| Options du scénario : millésime, sous-option, calage | `ui.py` l. 103-140 ; `config.py` ; `moteur/options.py` | (b) en partie | `variants` existe ; il manque des options typées (champs de `Options` décrits pour l'interface) | variantes du pays |
| Vendeurs au forfait (TVA non perçue sur la marge) | `ui.py` l. 126-130, `moteur/options.py` (`MARGES_FORFAIT`) | (b) | option déclarée par le pays | parts d'achats informels ; sujet commun aux pays à faible revenu (`a-rattraper`, « informalité ») |
| Cascade des prix ①-③ (direct, rémanence entrées-sorties, demande) | `ceq_tunisie/moteur/cascade.py`, `ui.py` l. 131-138 | (b), prix élevé | `cascade` : étages déclarés, tableau entrées-sorties fourni par le pays | TES, correspondance produits-branches, élasticités |
| Projection (année projetée, taux FMI) | `server.py` l. 457-590, `config.py` l. 142-200 | (b) | `projection` : années, séries, hypothèses | prévisions macro (FMI), séries d'uprating |
| Hypothèses du vieillissement (tableau) | `ui.py` l. 197-201 | (b) | rendu générique d'une table d'hypothèses fournie par `projection` | idem |
| Validation ▸ WB vs OpenFisca (4 sous-onglets, registre des écarts) | `ui.py` l. 216-332, `config.load_rails_registre_ecarts` | (b) pour le cadre, (c) pour le contenu | `validation()` : tables comparées, registre (cause L/V/I, statut, test) | un oracle ; aujourd'hui seule la Tunisie en a un |
| Validation ▸ Présentation 2022 (slides 9-16) | `ui.py` l. 34-45, 339-351 | (c) | aucun | extraction d'une présentation WB propre à la Tunisie |
| Validation ▸ Réplique du classeur 2024 (6 sous-onglets) | `ui.py` l. 358-452 | (c) | aucun ; le gabarit « tableau oracle par feuille » est réutilisable | classeur du run WB tunisien |
| Pastille « écart à la Banque » | `tableau_de_bord.py` l. 7-10, 69 | (b) | dépend de `validation()` | oracle |
| À propos : essentiel, limites, provenance | `ui.py` l. 459-543 | (b) pour la structure, (c) pour le texte | `warnings` existe ; il manque `coverage()` et un texte « limites » par pays | textes du pays |
| Bandeau d'empreinte (jeu, commit, version du modèle) | `ui.py` l. 85-89, `config.empreinte_bandeau_text` | (b) | `data_fingerprint` existe ; ajouter `data_identity()` (fiche du jeu) | fiche d'identité du jeu |
| Interrupteur « Onglets de validation » | `ui.py` l. 563-564 | (b) | réglage d'interface | aucune |
| Libellés, monnaie « DT », titre « TUN_FiscalSim » | `config.py`, `server.py`, `ui.py` | (c) en l'état | catalogue `i18n.py` existe ; l'app tunisienne ne l'utilise pas (textes en dur) | traductions |

Lecture du tableau :

- Le cœur « réforme paramétrique → agrégats, Gini, déciles » est déjà au socle (a).
- Le plus gros volume de code tunisien est généralisable (b), mais chaque crochet exige des données que le
  Sénégal et le Mali n'ont pas encore (TES, prévisions, oracle). Vérifié pour l'oracle (`a-rattraper`, A1) ;
  supposé pour le TES (non cherché).
- Le propre à la Tunisie (c) tient à la Banque mondiale : présentation 2022 et classeur 2024. Ce sont des
  instruments de preuve, pas des fonctions de l'app.

## 2. Ce qu'il faut remonter en priorité, et dans quel ordre

Critère : bénéfice pour le Sénégal et le Mali dès maintenant, coût, dépendances. Les codes renvoient à
`a-rattraper-policyengine.md`.

| Rang | Élément | Dépend de | Coût (supposé) | Bénéfice SN/ML | Croise |
|---|---|---|---|---|---|
| 1 | Versions et empreinte dans l'export ; code « reproduire en Python » | rien | faible | immédiat : résultats citables | A5, C5 |
| 2 | Lisibilité des résultats (§ 3) : séparateurs, pourcentages, libellés de paramètres, figures exportables | rien | faible | immédiat | B9 |
| 3 | Statistiques CEQ étendues dans `statistics.py` : incidence par décile et instrument, gagnants/perdants, Kakwani, Reynolds-Smolensky | rien (briques dans `openfisca_ceq.tools.statistics`) | moyen | immédiat | B2, B3 |
| 4 | Calcul en processus séparé (`calcul_fond.py` remonté au socle) | rang 1 pour la clé | moyen ; code tunisien éprouvé | réforme ≈ 8-11 s au Sénégal (plan multi-pays, § essai), interface figée pendant ce temps | C3 |
| 5 | Lien paramètre → guide (§ 7) | métadonnées des guides | faible à moyen | les guides SN/ML existent | A4 |
| 6 | Crochet `coverage()` et page « Données » | fiche d'identité du jeu par pays | moyen | fort : dit ce que TaxeIneq 2011 ne couvre pas | A2, A3 |
| 7 | Crochet `validation()` et page Validation | un oracle | moyen | nul tant qu'il n'y a pas d'oracle ; « constats de mise au point » seulement | A1 |
| 8 | Crochet `typical_households` (cas types) | variables de marches par pays | élevé | moyen | B1 |
| 9 | Crochets `cascade` et `projection` | TES, prévisions | élevé | faible tant que les données manquent | B8 |

Pourquoi cet ordre :

- Les rangs 1 à 3 ne touchent pas au contrat. Ils ne cassent aucun adaptateur.
- Le rang 4 précède les autres crochets lourds : chaque crochet ajoute du calcul. L'interface générique calcule
  aujourd'hui dans le processus serveur, dans un `reactive.calc` (`shiny/app.py`, l. 132-146). Vérifié.
- Les rangs 7 à 9 sont chers et ne servent que la Tunisie tant que les autres pays n'ont pas les données.
  Les concevoir en « crochet facultatif, défaut vide » permet de les remonter sans attendre.
- Écart avec l'ordre de `a-rattraper` : il place A1-A2 en 2e. Je les place après la lisibilité et les statistiques,
  car sans oracle hors Tunisie la page Validation serait vide pour le Sénégal. À trancher (§ 8, Q3).

## 3. Ergonomie : constats et gains possibles

### Constats sur l'interface générique (vérifiés sur `shiny/app.py` et les captures `pa-*.png`)

- **Chiffres bruts.** « 345097.24 », « 3683490.91 » : ni séparateur de milliers ni arrondi adapté
  (`_round`, l. 56 ; capture `pa-reform.png`). Le tableau de bord tunisien affiche « 20 403 M DT » (capture `tab00.png`).
- **Unités mêlées.** « Paramètres modifiés : `prelevements_obligatoires.impots_indirects.tva.taux_normal = 0.2` » :
  chemin technique et valeur du modèle, alors que la saisie était « 20 » en % (l. 218 ; `pa-reform.png`).
  Dans l'éditeur, « 20 » et « 10.0 » n'ont pas le même format (capture).
- **Colonne vide.** « Taux de pauvreté (Baseline) » est vide pour le Sénégal (pas de ligne), sans mention dans la
  cellule (`pa-ref.png`) ; l'avertissement est en haut de page.
- **Mot anglais.** « Baseline » dans les en-têtes français (`pa-ref.png`).
- **Figure.** matplotlib, axe en « 1e6 », non exportable, sans valeurs ni survol (l. 190-201 ; `pa-ref.png`).
- **Sélecteur tronqué.** « Rail légal (droit applicab » dans une barre de 260 px (l. 117-119 ; capture).
- **Concept de revenu global.** Le sélecteur de la barre latérale ne change que la figure des déciles (l. 191) ;
  rien ne le dit. Vérifié dans le code.
- **Avertissements répétés** en tête de chaque onglet, en bloc jaune de 5 à 8 lignes, avant tout chiffre
  (l. 165-180 ; `pa-ref.png`). Les plus techniques (« Rail de réplication : …plafond_mensuel = 250000.0
  (droit : 60000.0) ») sont écrits en chemins de paramètres (`pa-about.png`).
- **Pas d'indicateur de calcul.** Bouton `input_action_button` (l. 104) ; l'app tunisienne utilise
  `input_task_button` avec « Calcul en cours… » et un bouton d'annulation (`ui.py` l. 152-156).
- **Information technique visible.** Clé de cache et durée sous les résultats (« clé 6c093c589ed0 »).
- **À propos** : empreinte en hexadécimal de 64 caractères, sans date ni nom du jeu (`pa-about.png`).
- **Langue** : tout passe par le catalogue (`shiny/texts.py`, `engine/i18n.py`) ; c'est un acquis.

### Constats sur l'app tunisienne (vérifiés sur `ui.py` et `tab00.png`)

- Navigation riche mais textes en dur, en français seulement (`ui.py` passim) : l'arabe et l'anglais demanderaient
  une reprise de toutes les chaînes.
- Bonne pratique à remonter : chiffres clés en tête, figures en grand, tableaux détaillés en accordéon fermé
  (`ui.py` l. 168-210). Le tableau de bord tunisien est lisible en un coup d'œil (`tab00.png`).
- Icônes des chiffres clés en émoji (`tab00.png`) : sans texte alternatif, lues de façon variable par un lecteur
  d'écran. Supposé (non testé avec un lecteur d'écran).
- La page « À propos » mêle mode d'emploi, limites et notes techniques (`ui.py` l. 459-543) ; la partie
  « Ce qui est validé — et ce qui ne l'est pas » est ouverte par défaut. C'est la bonne présentation des limites.

### Gains proposés (par ordre de coût croissant)

1. Formatage par langue (séparateur, virgule décimale), pourcentages affichés en %, « Référence » au lieu de
   « Baseline » : catalogue et une fonction de format au socle.
2. Paramètres modifiés affichés par libellé, valeur avant → après, unité, et lien vers le guide (§ 7).
3. Avertissements typés : `Warning(level, text, detail)` ; un bandeau court (1 ligne par niveau « données »,
   « modèle », « convention »), le détail dans À propos. Les chemins techniques en détail seulement.
4. Indicateur de calcul, annulation, file (§ 2, rang 4). Masquer la clé de cache derrière « détails ».
5. Figures plotly (choix déjà fait côté Tunisie, `docs/plan-tableau-de-bord.md`, décision 1) avec export PNG/CSV ;
   reprendre le correctif de poids de `figures.py` (bundle servi une fois, gabarit réduit).
6. Navigation cible commune : Référence │ Réforme │ Ménages types │ Données et validation │ À propos.
   Un onglet n'apparaît que si le crochet du pays est fourni.
7. Accessibilité : contraste des bandeaux, `aria-label` des figures, tableaux avec en-têtes `th` (déjà le cas
   dans À propos, `shiny/app.py` l. 250). Un audit automatique (axe-core sous Playwright) au socle. Supposé
   faisable, non essayé.
8. Langue : remplir `Catalog.missing("en")` ; prévoir l'écriture de droite à gauche pour l'arabe (attribut `dir`).

## 4. Architecture de la mutualisation

### Où vit chaque chose

| Niveau | Dépôt | Contient |
|---|---|---|
| Socle app | `openfisca-policy-app` (public) | contrat `Country` et crochets facultatifs ; statistiques CEQ ; calcul de fond ; composants Shiny (chiffres clés, figures, éditeur, waterfall, page validation, page données) ; formatage ; catalogue des textes génériques |
| Méthode CEQ | `openfisca-ceq` | concepts et agrégats en données simples ; statistiques élémentaires (`tools/statistics.py`). Pas de dépendance vers policy-app (décision du 13/12, plan multi-pays § répartition) |
| Source régionale | `openfisca-ceq-afrique-ouest` | adaptateurs TaxeIneq (Sénégal, Mali, CIV) |
| Pays | `ceq-tunisie` (adaptateur, moteur, cascade, cas types), `openfisca-<pays>` (droit) | données, conventions, sections, textes, oracle |
| Guides | `public-policy-guides/<pays>` | droit lisible, dispositifs YAML, références JO ; table paramètre ↔ dispositif (§ 7) |
| App déployée | `ceq-tunisie-shiny` (Tunisie) ; instance générique pour les autres | configuration, onglets propres au pays |

Application de la règle « générique au socle, particulier au pays, tout surchargeable » (convention citée,
§ Scripts, « Surcharge : le pays enveloppe ou redéfinit la fonction du socle ») :

- chaque crochet a un défaut vide ; un onglet sans crochet n'est pas affiché ;
- chaque composant de l'interface est une fonction (`panel_reference(country)`, `panel_reform(...)`) qu'une app
  pays peut composer, remplacer ou compléter par ses propres onglets ; `create_app` accepterait une liste
  d'onglets supplémentaires ;
- le moteur reste surchargeable méthode par méthode (déjà le cas : la Tunisie redéfinit `aggregate`,
  `statistics`, `cache_content`, `ceq_tunisie/app.py` l. 103-131).

### Risques

- **Casser l'instance tunisienne en production.** Elle dépend de `ceq_tunisie.moteur` et non de l'interface
  générique. Une évolution du socle ne la touche que par `pays.py` et `load_country`. Garde-fou : version du socle
  épinglée dans `ceq-tunisie-shiny`, et la suite Playwright existante (249 tests le 13/12, `backlog-multipays.md`)
  avant chaque montée de version.
- **Changement de chiffres.** Remonter une statistique au socle peut changer un chiffre tunisien (définition des
  déciles, ex aequo). Garde-fou : un test d'égalité stricte « ancien calcul = nouveau » sur les variantes
  précalculées, avant de basculer.
- **Double maintenance.** Deux éditeurs de paramètres (`reform_param_ui.py` et `shiny/params.py`), deux exports,
  deux formats de figures existent déjà. Chaque fonction remontée doit être retirée de l'app tunisienne dans la
  même série de PR, sinon la copie dérive.
- **Contrat trop large.** Ajouter neuf crochets d'un coup figerait des signatures conçues pour un seul pays.
  Règle proposée : un crochet entre au contrat quand deux pays l'implémentent, ou quand le second est en cours.
- **Données non publiques.** Ouvrir plus largement exige le contrôle de divulgation (C6) ; indépendant de la
  mutualisation, mais à prévoir dans les composants (taille minimale de cellule dans l'incidence par groupe).

### Chemin de migration de ceq-tunisie-shiny

Recommandation : **migration progressive par composants**, sans réécriture, l'app tunisienne restant
l'instance de production jusqu'au bout.

1. Le socle reprend une fonction (ex. calcul de fond) en l'écrivant sur le contrat, testée sur le pays factice
   (`tests/fake_country.py`) et sur le Sénégal.
2. L'app tunisienne remplace son module par l'appel au socle ; test d'égalité des sorties et suite Playwright.
3. On supprime le module tunisien.
4. Quand l'app tunisienne n'a plus que des onglets propres (validation WB) et des crochets, elle devient
   « interface générique + onglets tunisiens ».

Ordre des modules à remonter, du plus sûr au plus lourd : `figures.py` → `simulation_tableau.py` (chiffres clés,
figures superposées) → `calcul_fond.py` → `reform_param_ui.py` / `reform_tracker.py` (fusion avec `shiny/params.py`)
→ `tableau_de_bord.py` → `cas_types.py` + `imputation_cas_types.py` → cascade et projection.

Préalable côté Tunisie : déclarer `parameter_sections` (les sections de `CURATED_PARAM_SECTIONS`,
`reform_param_ui.py` l. 44-71), `variants` et `warnings` dans `ceq_tunisie/app.py`. Coût faible ; permet de servir
la Tunisie aussi par l'interface générique, en recette, sans toucher à la production.

## 6. Flexibilité d'analyse

### Ce que l'analyste peut faire aujourd'hui (vérifié dans le code)

- Choisir une variante (rail) et un concept de revenu pour la figure des déciles (`shiny/app.py` l. 117-118).
- Modifier les paramètres des sections déclarées, à l'année de l'enquête seulement (`params.fields`, l. 111).
- Lire agrégats, Gini et taux de pauvreté par concept, revenu moyen par tête par décile (`engine/statistics.py`).
- Exporter le résultat en JSON (`Result.to_json`, `engine/simulation.py` l. 89).
- Utiliser le moteur en Python : `load_country`, `simulate`, `validate` (README, § Contract). Vérifié dans le README,
  pas de notebook d'exemple trouvé (supposé absent ; non cherché au-delà du README).

### Ce qu'il ne peut pas faire

| Besoin | État | Relève de |
|---|---|---|
| Unité d'analyse : par tête seulement ; ni ménage, ni échelle d'équivalence | `statistics.py` l. 30 (`per_capita`) | socle : paramètre `unit` (`per_capita`, `household`, `equivalence(a, b)`) ; pays : échelle par défaut |
| Seuils de pauvreté : un seuil par concept, fixé par le pays | `IncomeConcept.poverty_line` | socle : plusieurs seuils (national, 2,15 $ et 3,65 $ PPA), seuil saisi ; pays : seuils et facteurs PPA |
| Seuils posés comme variables ménage (Tunisie) | `ui.py` l. 146-152 : non éditables | pays ; le socle accepte un seuil variable par ménage |
| Déciles classés par un concept fixe (CEQ : revenu de marché) | chaque concept est classé sur lui-même (`statistics.py` l. 38) | socle : `rank_by` |
| Quintiles, centiles, groupes (région, milieu, sexe du chef) | absent | socle : `groups` génériques ; pays : variables de groupe déclarées (`Country.groups`) |
| Incidence et concentration par instrument | absent au socle ; précalculé côté Tunisie (`build_data.py`) | socle, depuis `aggregates` et `sign` |
| Kakwani, Reynolds-Smolensky, reclassement, effets marginaux | absent | socle ; briques existantes : `gini`, `concentration_coefficient`, `incidence_by_group` dans `openfisca_ceq/tools/statistics.py` (vérifié dans le venv de ceq-tunisie) |
| Gagnants et perdants par décile | absent | socle (B2) ; exige les valeurs ménage baseline et réforme, déjà calculées |
| Réformes combinées | possible : un dictionnaire de plusieurs changements | socle (acquis) |
| Comparer plusieurs réformes côte à côte | absent | socle : liste de `Result` et table comparée |
| Plusieurs années | `Options.year` existe ; l'éditeur lit l'année d'enquête | socle pour l'éditeur ; pays pour la projection |
| Microdonnées agrégées (tableaux par groupe) téléchargeables | JSON global seulement | socle, avec contrôle de divulgation (C6) |
| Code de reproduction | absent | socle (C5) : produit depuis `changes`, `options`, versions |
| Notebooks d'exemple | non trouvés | socle (un notebook sur le pays factice) ; pays (un notebook par pays sur données réelles, non publié) |

### Répartition socle / pays

- **Socle (`statistics.py`, `simulation.py`)** : toute formule d'indicateur, le choix d'unité, de classement et de
  groupes, gagnants et perdants, comparaison de réformes, export, code de reproduction. Le schéma de sortie
  reste fixe et typé (B3), pour être comparé à un oracle de la même façon.
- **Contrat `Country`** : déclarer ce qui est possible — `groups` (variables et libellés), `poverty_lines`
  (plusieurs), `equivalence_scale` par défaut, `ranking_concept` (défaut : le premier concept).
- **Pays** : les valeurs (seuils, variables de région), et la surcharge d'une statistique quand une réplication
  l'exige (la Tunisie le fait déjà : `ceq_tunisie/app.py` l. 124-128, `compute_ceq_statistics`).
- Limite à afficher : la Tunisie garde ses statistiques ; un indicateur ajouté au socle ne vaudra pour elle
  qu'une fois sa surcharge adaptée ou retirée (test d'égalité, § 4).

## 7. Lien avec les policy-guides

### Ce qui existe (vérifié)

- Les guides ont des **dispositifs** YAML validés par `socle.dispositif` (`socle-socio-fiscal/src/socle/dispositif.py`).
  Un dispositif a des `etapes` (date d'effet, textes avec loi, article, JO, URL) et des `parametres`.
- `Parametre.chemin` désigne **le chemin du paramètre OpenFisca** (`dispositif.py` l. 186-230). Exemple :
  `senegal/dispositifs/tva.yml` l. 145 et 152 (`prelevements_obligatoires.impots_indirects.tva.taux_normal`, même
  chemin que la section TVA de l'adaptateur Sénégal).
- `socle.repere` compare déjà valeurs saisies d'après la loi et valeurs du modèle, et signale les conflits
  (`repere.py`, en-tête, modes `loi` / `reconcilie` / `modele`).
- Couverture inégale : chemins renseignés dans `tva`, `droits-douane`, `droits-accises`, `impot-societes`,
  `taxe-fonciere` (Sénégal) ; **aucun** dans `impot-revenu.yml` du Sénégal et du Mali, ni dans `irpp.yml` de la
  Tunisie (comptage `grep -c chemin:`). Or l'impôt sur le revenu est une section éditable des deux apps.
- Les références côté modèle n'ont pas un format unique : `metadata.reference` en liste de chaînes dans
  openfisca-senegal (`tva.yaml`), `reference` par date avec `title` dans openfisca-tunisia
  (`impot_revenu/regimes_speciaux/forfaitaire/taux_imposition_services.yaml`). Vérifié sur ces deux fichiers.
- Le guide tunisien cite la loi, jamais le modèle (README du guide, § Build du site).

### Proposition

- **Sens app → guide (d'abord)** : chaque paramètre éditable et chaque ligne d'agrégat porte un lien « voir le
  droit » vers la page du dispositif. Coût faible, bénéfice immédiat (A4).
- **Sens guide → app (ensuite)** : sur la page d'un dispositif, un bouton « simuler ce dispositif » qui ouvre
  l'app sur la section concernée, avec le paramètre prérempli (`?section=…&param=…`). Exige des URL d'état
  (C1) et un accès authentifié à l'app : le guide est public, l'app non. Le bouton doit le dire.
- **Métadonnée** : la correspondance vit **dans le guide** (`Parametre.chemin`), car elle y existe déjà et le guide
  est maintenu par ceux qui lisent le droit. Le socle socio-fiscal publie avec le site un index
  `parametres.json` (chemin OpenFisca → URL de page et ancre, dispositif, date de la dernière vérification).
  L'app lit cet index (fichier épinglé par version de guide), elle ne parse pas les YAML.
- **Ce qu'on ne fait pas** : recopier les références dans l'app, ou mettre des URL de guide dans les paramètres
  OpenFisca (le modèle garde ses `reference` vers les textes officiels ; le guide garde le lien vers le modèle).
- **Repli** : un paramètre sans entrée dans l'index affiche sa `reference` OpenFisca normalisée (fonction du socle
  qui lit les deux formats ci-dessus), et la mention « page du guide à venir ».

### Éviter que les deux divergent

- Test de cohérence au socle app, lancé par chaque pays : tout chemin de `parameter_sections` (et ses descendants)
  a une entrée dans l'index ou figure dans une liste d'exceptions explicite ; tout chemin de l'index existe dans
  `reference_system()` ; la date d'effet du guide égale une date de valeur du modèle (contrôle déjà fait par
  `socle.repere`, à réutiliser, pas à recopier).
- L'app affiche la version du guide lue (date, commit) dans À propos, comme les versions des paquets.
- Responsables : le guide maintient l'index et les chemins ; l'adaptateur pays maintient ses sections et la liste
  d'exceptions ; le socle app maintient le test.

## 8. Questions à trancher (question 5 de la commande, placée en fin de note)

**Décisions du 14/12/2026 (utilisateur)** : recommandations suivies pour Q1 à Q7, avec deux précisions.
- Q1 (b) migration progressive, **avec le Sénégal en parallèle** : chaque composant remonté au socle est
  essayé aussitôt sur l'adaptateur Sénégal, qui sert de contrôle de généralisation (un composant qui ne marche
  que pour la Tunisie ne remonte pas).
- Q4 (a) correspondance dans les guides : retenue, **pas urgente**.
- Q2 (b), Q3 (b), Q5 (a) plotly, Q6 (b), Q7 (a) : retenues telles quelles.
- Nom des apps : **Public Policy Lab** (famille public-policy-guides), adresses `lab-<pays>.tax-benefit.org`.

### Q1. Avenir de ceq-tunisie-shiny

- (a) Garder telle quelle, tunisienne. + aucun risque. − double maintenance durable ; les gains du socle ne lui
  profitent pas.
- (b) Migration progressive par composants (§ 4). + production intacte à chaque étape ; le socle s'enrichit de
  code éprouvé. − long ; deux copies pendant la transition.
- (c) Réécrire sur l'interface générique d'un coup. + architecture propre vite. − risque de régression fort sur
  une app servie ; 249 tests Playwright à adapter.
- **Recommandé : (b).** Changerait si l'app tunisienne cesse d'être servie (alors (c) sans risque), ou si aucun
  autre pays n'est servi dans l'année (alors (a)).

### Q2. Règle d'entrée d'un crochet au contrat

- (a) Dès qu'un pays en a besoin. + rapide. − signatures taillées pour la Tunisie.
- (b) Quand deux pays l'implémentent ou que le second est en cours. + contrat éprouvé. − la Tunisie attend.
- **Recommandé : (b)**, avec crochets « expérimentaux » hors contrat (préfixe `experimental_`) en attendant.
  Changerait si un partenaire finance une fonction pour un seul pays.

### Q3. Page Validation avant ou après la lisibilité et les statistiques

- (a) Validation d'abord (ordre de `a-rattraper`). + met en avant notre force. − vide hors Tunisie.
- (b) Lisibilité et statistiques d'abord. + profite à tous les pays tout de suite. − l'avantage « données » reste
  peu visible quelques semaines.
- **Recommandé : (b)**, avec la page « Données » (A2) tôt car elle vaut pour tous. Changerait si un oracle existe
  pour le Sénégal (EHCVM avec étude CEQ publiée).

### Q4. Où vit la correspondance paramètre ↔ guide

- (a) Dans le guide (`Parametre.chemin`, index publié). + existe déjà ; tenu par ceux qui lisent le droit. − l'app
  dépend d'un fichier publié par un autre dépôt.
- (b) Dans les paramètres OpenFisca (métadonnée `guide_url`). + une seule source pour le modèle. − URL de site
  dans le droit codé ; à refaire à chaque refonte du site.
- (c) Table dans le dépôt pays de l'app. + maîtrisée par l'app. − troisième copie, divergence assurée.
- **Recommandé : (a).** Changerait si les guides ne sont plus maintenus pour un pays (alors (c) en repli).

### Q5. Bibliothèque de figures du socle

- (a) plotly via shinywidgets (choix tunisien). + interactif, export PNG ; correctif de poids déjà écrit.
  − dépendance lourde.
- (b) matplotlib (actuel du socle). + léger. − statique, peu lisible (capture `pa-ref.png`).
- **Recommandé : (a)**, en reprenant `figures.py`. Changerait si le poids pose problème sur des connexions lentes
  des pays partenaires (alors images statiques avec données CSV).

### Q6. Unité d'analyse et seuils par défaut

- (a) Par tête, seuil national (actuel). + conforme aux études CEQ Banque mondiale. − comparaison entre pays
  difficile.
- (b) Ajouter seuils PPA et échelle d'équivalence, défaut inchangé. + comparaisons possibles. − facteurs PPA à
  sourcer par pays et par année.
- **Recommandé : (b)**, défaut inchangé pour ne changer aucun chiffre publié. Changerait si un partenaire impose
  une autre convention.

### Q7. Calcul en tâche de fond au socle

- (a) Remonter `calcul_fond.py` (processus séparé, verrou, préchauffage). + éprouvé en production. − code
  complexe ; deux processus du modèle en mémoire (≈ 1,5 Go en attente selon son en-tête).
- (b) File externe (worker, stockage des résultats). + passe à l'échelle (C3). − infrastructure à maintenir.
- **Recommandé : (a)** maintenant, (b) seulement si plusieurs instances partagent une machine. Changerait avec un
  usage simultané par plusieurs partenaires.

## Reports et lacunes de cette note

- Non lus : `server.py` (1 228 lignes, lu par extraits), `config.py` (1 110 lignes, idem), `cas_types.py` au-delà de
  l'en-tête, `tableau_de_bord.py` au-delà des signatures, `ceq_tunisie/moteur/*.py` au-delà des signatures.
- Non vérifié : comportement réel de la Tunisie dans l'interface générique (non lancé) ; accessibilité (aucun
  audit) ; temps de calcul (chiffres repris des notes) ; existence d'un TES pour le Sénégal et le Mali ; format des
  URL et ancres des pages publiées des guides (site non consulté).
- Captures non regardées : `ml-*.png`, `tab01.png` à `tab03.png`.
- Pistes non suivies : audit axe-core ; recensement des `reference` dans tout openfisca-senegal et openfisca-mali ;
  lien avec l'authentification Keycloak pour le sens guide → app.

## Feuille de route après décisions (14/12/2026)

1. Commit des notes (branche `benjello/docs-mutualisation`).
2. Export : versions, empreinte du jeu, dictionnaire de réforme et script Python de reproduction (A5 + C5).
3. Lisibilité des résultats : séparateurs de milliers, libellés du catalogue, taux en %, arrondis.
4. Figures plotly au socle, reprises de `ceq-tunisie-shiny/src/app/figures.py` (Q5).
5. Statistiques étendues (§ 6, Q6 : défaut inchangé).
6. Adaptateur tunisien : `parameter_sections`, `variants`, `warnings` (préalable à la migration Q1).
7. Instance Sénégal sur mahdi après la réponse d'Emmanuel (`lab-senegal.tax-benefit.org`, client `lab-senegal`, port 8810).

Chaque étape de code est essayée sur le pays factice (tests), sur le Sénégal (sonde `probe2.py`) et, dès l'étape 6,
sur la Tunisie.

## Organisation et noms (décisions du 14/12/2026)

- Les apps sont regroupées dans l'org GitHub **`public-policy-labs`** (`public-policy-lab` est pris par un tiers depuis
  2024). Elle est construite comme `public-policy-guides`. `openfisca-policy-app` y a été transféré le 14/12, sous le même
  nom (c'est une bibliothèque OpenFisca) ; GitHub redirige l'ancienne adresse `benjello/openfisca-policy-app`.
- **CEQ n'est plus qu'une vue** dans les apps : onglet « Incidence (méthode CEQ) », avec la réplication Banque mondiale
  comme variante (rail `wb`). On retire « CEQ » des titres, des domaines, des unités et des clients Keycloak. La
  bibliothèque `openfisca-ceq` garde son nom.
- **Un identifiant par pays, celui des guides** (`tunisia`, `senegal`, `mali`, `cote-divoire`), utilisé pour le domaine
  `lab-<pays>.tax-benefit.org`, le client Keycloak `lab-<pays>`, l'unité systemd `lab-<pays>`, le point d'entrée et
  `POLICY_APP_COUNTRY`.
- Demande envoyée à Emmanuel le 14/12 : `lab-senegal` (port 8810 proposé), puis `lab-tunisia` avec redirection depuis
  `ceq-tunisie`, `lab-mali` et `lab-cote-divoire` plus tard. Question posée : un portail commun guides + labs sur
  `tax-benefit.org`.
- Chapeau commun aux deux orgs : un portail (option A), nom à choisir plus tard (pistes : Public Policy Commons, Atlas,
  Toolkit). On ne fusionne pas les orgs, car les adresses GitHub Pages des guides casseraient.

### Renommages à faire (dans l'ordre)

1. Mettre les épinglages sur `public-policy-labs/openfisca-policy-app` (`pyproject.toml` l. 21 du moteur ; afrique-ouest
   `pyproject.toml` l. 29 et `documentation/app-multipays.md` ; ceq-tunisie et ceq-tunisie-shiny `pyproject.toml` + `uv.lock`).
2. Retirer « CEQ » des titres affichés (catalogues des adaptateurs : « CEQ Sénégal », etc.).
3. Créer les dépôts pays dans `public-policy-labs` (`tunisia`, `senegal`, `mali`, `cote-divoire`) : adaptateur, vues pays,
   configuration d'instance. Sénégal et Mali : `app.py` sorti d'afrique-ouest, qui reste dans l'org `openfisca` comme
   fournisseur de données et de scénarios. Tunisie : `ceq-tunisie`.
4. Dépôt `public-policy-labs/deploy`, repris de `ceq-tunisie-shiny/deploy/` et rendu générique (une instance par pays).
5. Plus tard, en une PR mécanique pendant la migration Q1 : renommer le paquet `ceq_tunisie` (293 fichiers). Ne pas
   renommer `ceq-tunisie-shiny`, qui sera archivé à la fin de la migration.
