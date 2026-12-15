"""Generic Shiny interface (optional extra ``shiny``): :func:`openfisca_policy_app.shiny.app.create_app`.

Importing this package does not import Shiny; :mod:`openfisca_policy_app.shiny.params`,
:mod:`openfisca_policy_app.shiny.panels` and :mod:`openfisca_policy_app.shiny.texts` work without it.

:data:`SUITE_CSS` is the common style sheet of the Public Policy Lab suite (light and dark modes), used by the
generic interface and readable by any app of the suite: ``ui.include_css(SUITE_CSS)``.
"""

from pathlib import Path

#: Static files of the interface (style sheet of the suite).
WWW = Path(__file__).parent / "www"
#: Common style sheet of the Public Policy Lab suite.
SUITE_CSS = WWW / "suite.css"
