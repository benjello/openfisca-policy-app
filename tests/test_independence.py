"""The engine must run without any country package (CI without ceq_tunisie) and without an interface."""

import pathlib
import subprocess
import sys

PACKAGE = pathlib.Path(__file__).parents[1] / "openfisca_policy_app"
COUNTRIES = ("ceq_tunisie", "openfisca_tunisia", "openfisca_ceq_afrique_ouest")
FORBIDDEN = (*COUNTRIES, "shiny")


def _imports(path):
    return [line for line in path.read_text().splitlines() if line.lstrip().startswith(("import ", "from "))]


def test_no_country_import_anywhere_and_no_interface_import_in_the_engine():
    for path in PACKAGE.rglob("*.py"):
        names = FORBIDDEN if "engine" in path.relative_to(PACKAGE).parts else COUNTRIES
        for name in names:
            assert not any(name in line for line in _imports(path)), f"{path}: imports {name}"


def test_importing_the_engine_loads_no_country():
    code = ("import sys, openfisca_policy_app.engine; "
            f"print([m for m in sys.modules if m.split('.')[0] in {FORBIDDEN!r}])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "[]"


def test_version_matches_the_distribution():
    import importlib.metadata

    import openfisca_policy_app

    assert openfisca_policy_app.__version__ == importlib.metadata.version("openfisca-policy-app")
