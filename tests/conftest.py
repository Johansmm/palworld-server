import json
import re
import subprocess

import pytest


@pytest.fixture(scope="session")
def compose_config() -> dict:
    """compose.yaml as Docker resolves it; dummy secrets satisfy ":?". No daemon needed."""
    out = subprocess.run(
        ["docker", "compose", "--env-file", "/dev/null", "config", "--format", "json"],
        env={"PATH": "/usr/bin:/bin", "ADMIN_PASSWORD": "x", "SERVER_PASSWORD": "y"},
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)


@pytest.fixture(scope="session")
def proxy_rules(compose_config) -> dict[str, re.Pattern]:
    """The Docker API proxy's allow rules: HTTP method -> path regex."""
    command = compose_config["services"]["docker-proxy"]["command"]
    rules = (re.fullmatch(r"-allow([A-Z]+)=(.*)", arg) for arg in command)
    return {m[1]: re.compile(m[2]) for m in rules if m}
