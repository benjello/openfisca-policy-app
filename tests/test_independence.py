"""The engine must run without any country package (CI without ceq_tunisie) and without an interface."""

import pathlib
import subprocess
import sys

PACKAGE = pathlib.Path(__file__).parents[1] / "openfisca_policy_app"
FORBIDDEN = ("ceq_tunisie", "openfisca_tunisia", "openfisca_ceq_afrique_ouest", "shiny")


def test_no_country_or_interface_import_in_the_engine():
    for path in PACKAGE.rglob("*.py"):
        lines = [line for line in path.read_text().splitlines() if line.lstrip().startswith(("import ", "from "))]
        for name in FORBIDDEN:
            assert not any(name in line for line in lines), f"{path}: imports {name}"


def test_importing_the_engine_loads_no_country():
    code = ("import sys, openfisca_policy_app.engine; "
            f"print([m for m in sys.modules if m.split('.')[0] in {FORBIDDEN!r}])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "[]"
