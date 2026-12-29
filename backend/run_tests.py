"""Run the backend suite in a fresh, local-only Compose project."""
import argparse
import os
import secrets
import subprocess
import urllib.request
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", action="store_true")
    browser = parser.parse_args().browser
    root = Path(__file__).resolve().parents[1]
    project = f"trekkaro-tests-{secrets.token_hex(8)}"
    env = dict(os.environ, TREK_TEST_RUN=secrets.token_hex(16), COMPOSE_DISABLE_ENV_FILE="1")
    context = "desktop-linux" if os.name == "nt" else "default"
    compose = ["docker", "--context", context, "compose", "-f", "compose.test.yml",
               "-p", project]

    if browser:
        compose.extend(["-f", "compose.browser.yml"])

    def execute(*args: str) -> None:
        subprocess.run([*compose, *args], cwd=root, env=env, check=True)

    try:
        execute("build", "tests")
        if browser:
            execute("up", "-d", "--wait", "--wait-timeout", "100")
            local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with local.open("http://127.0.0.1:18765/ready", timeout=5) as response:
                assert response.status == 200
            subprocess.run(
                ["node", "node_modules/@playwright/test/cli.js", "test"],
                cwd=root / "frontend", env=dict(os.environ, TREKKARO_INTEGRATION="1"), check=True,
            )
        else:
            execute("run", "--rm", "tests")
    finally:
        # Only this run's containers/network. Both data stores live on tmpfs.
        execute("down", "--timeout", "5")


if __name__ == "__main__":
    main()
