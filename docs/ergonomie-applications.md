# Ergonomie et charte des applications de la suite

Cette convention vaut pour les applications de la suite Public Policy Lab : l'interface générique de ce dépôt,
`ceq-tunisie-shiny`, `tbs-explorer` (explorateur du graphe de calcul OpenFisca). Ce dépôt est leur socle : **ce qui
est cosmétique ou ergonomique et validé par l'utilisateur dans une application remonte ici**, à chaque point
d'arrêt, sans attendre une seconde application. Le code métier, lui, suit
`socle-socio-fiscal/docs/conventions/socle-et-surcharges.md`.

## Charte « schéma documentaire »

- **Source unique** : `openfisca_policy_app/shiny/www/suite.css` (`openfisca_policy_app.shiny.SUITE_CSS`). Jetons
  `--tbs-…` en mode clair et en mode sombre (page, puis `--tbs-graphe-…` pour les graphes de nœuds), teintes
  d'encart `--suite-…` (palette Okabe-Ito), et règles communes (en-tête, panneau latéral, cartes, encarts, figures).
  `tests/test_suite_css.py` vérifie que tout jeton utilisé est défini et que chaque `--tbs-…` a sa valeur sombre.
- **Mode sombre** : attribut Bootstrap 5.3 `data-bs-theme="dark"` (`ui.input_dark_mode`).
- **Lecture** : une application qui dépend de ce paquet fait `ui.include_css(SUITE_CSS)`, puis charge sa propre
  feuille. Une application qui n'en dépend pas (tbs-explorer, pour ne pas tirer openfisca-ceq) localise le fichier
  sans importer le paquet, ou à défaut lit sa copie embarquée ; son test vérifie que la copie est identique à la
  source, ce qui signale une dérive dans un sens ou dans l'autre.
- **Couleurs d'un graphe** : le JavaScript les lit dans les variables CSS (`getComputedStyle`), et non dans des
  constantes ; ses valeurs codées en dur servent seulement de repli.
- Papier crème, traits fins, texte doux pour le secondaire, une seule couleur d'accent (`--tbs-lien`), vert pour
  les valeurs calculées (`--tbs-val`), violet pour ce qui est tracé à l'exécution (`--tbs-graphe-trace`), gravités
  en Okabe-Ito (`--suite-vermillon` erreur, `--suite-orange` avertissement, `--suite-bleu` information,
  `--suite-vert` rien à signaler).

## Ergonomie

1. **L'état de la vue est dans l'URL** : centre, onglet, contrôle, cases, profondeur. Les valeurs par défaut sont
   omises. Un lien suffit pour partager ou reprendre une vue, et un bouton « copier le lien » est en en-tête.
2. **Les seuils se règlent par variable d'environnement**, avec une valeur par défaut raisonnable
   (`TBS_MAX_NOEUDS`, `POLICY_APP_TIMEOUT`…). Quand un seuil s'applique, **la vue le dit** (« 400 nœuds sur
   1 200 dessinés ») et la donnée complète reste accessible ailleurs (onglet tabulaire).
3. **Rien de silencieux** : une troncature, un échec de calcul ou une lecture non suivie s'affichent dans un résumé
   ou dans un contrôle dédié, avec leur cause probable.
4. **Une fiche par objet** : un clic ouvre la fiche (code, paramètres, valeurs), un double-clic recentre, le survol
   met les voisins en évidence. Les noms cités dans le code sont cliquables.
5. **Un constat mène à une action** : une ligne de contrôle ouvre une fiche de correction (localisation, extrait,
   correction suggérée, test de reproduction), puis un atelier local (worktree), puis la publication.
6. **Aucune publication sans confirmation explicite** : toute action qui sort de la machine (push, issue, PR)
   ouvre une fenêtre qui récapitule ce qui partira ; le bouton « Confirmer » est la seule voie. Les actions locales
   (worktree, commit local) n'en demandent pas. Ce qui agit sur des dépôts n'est actif qu'en usage local explicite
   (`TBS_ATELIER=1`).
7. **Les longues tâches** (calcul, agent, tests) tournent en arrière-plan, avec un journal ou une progression
   visible, un budget de temps et un bouton « Arrêter » ou « Annuler ».
8. **Tests navigateur** (Playwright) : l'application est lancée sur un port libre, avec des seuils réduits et un
   clone jetable pour ce qui touche aux dépôts. Le marqueur `navigateur` est désélectionné par défaut.
9. **Hors ligne** : les bibliothèques JavaScript sont embarquées, sans CDN.
10. **Casse** : les titres de carte sont en petites capitales ; les onglets, même placés en en-tête de carte, gardent
    la casse normale (règle `.card-header:has(> .nav)` de `suite.css`).

## Remonter un changement

1. L'utilisateur valide le changement dans l'application.
2. Une couleur ou une règle commune se modifie dans `suite.css` de ce dépôt, puis on recopie le fichier dans les
   applications qui en gardent une copie (leur test d'égalité passe alors). Une règle d'ergonomie s'ajoute ou se
   précise dans cette page.
3. Une note de version dans le `README.md` de ce dépôt, et le backlog de l'application coche l'item.
