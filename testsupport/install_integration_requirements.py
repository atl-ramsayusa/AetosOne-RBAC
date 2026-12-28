"""Install the libraries the suite needs from AetosOne's own integrations.

AetosOne's test packages install AetosOne but leave each
integration's libraries to the project. The suite needs two:

- the Supervisor integration's, because the suite loads its websocket commands;
- the frontend integration's, which is AetosOne's built frontend, because
  `tests/test_core_surface.py` checks the panel against it.

Reading each manifest from the installed AetosOne keeps the versions in
step with it.

    python testsupport/install_integration_requirements.py
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

# The integrations the suite imports beyond what AetosOne installs.
INTEGRATIONS = ("frontend", "hassio")


def main() -> None:
    """Install the requirements of each integration in INTEGRATIONS."""
    spec = importlib.util.find_spec("homeassistant")
    if spec is None or spec.origin is None:
        sys.exit("AetosOne is not installed")
    components = Path(spec.origin).parent / "components"
    requirements = [
        requirement
        for integration in INTEGRATIONS
        for requirement in json.loads(
            (components / integration / "manifest.json").read_text()
        ).get("requirements", [])
    ]
    if requirements:
        subprocess.check_call([sys.executable, "-m", "pip", "install", *requirements])


if __name__ == "__main__":
    main()
