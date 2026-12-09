import json
import subprocess
import urllib.request
from pathlib import Path

import pytest

WORLD_ENV_KEYS = [
    ln.split("=", 1)[0]
    for ln in Path("world.env").read_text().splitlines()
    if ln.strip() and not ln.startswith("#")
]


@pytest.fixture(scope="module")
def compose_service() -> dict:
    # Compose resolves world.env exactly as the container sees it; dummy secrets satisfy ":?".
    out = subprocess.run(
        ["docker", "compose", "--env-file", "/dev/null", "config", "--format", "json"],
        env={"PATH": "/usr/bin:/bin", "ADMIN_PASSWORD": "x", "SERVER_PASSWORD": "y"},
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)["services"]["palworld"]


@pytest.fixture(scope="module")
def render(compose_service):
    # Docker tags are "vX.Y.Z", git tags "X.Y.Z".
    tag = compose_service["image"].rsplit(":", 1)[1].removeprefix("v")
    base = f"https://raw.githubusercontent.com/thijsvanloef/palworld-server-docker/{tag}/scripts"
    script, template = (
        urllib.request.urlopen(f"{base}/{path}", timeout=30).read().decode()
        for path in ("compile-settings.sh", "files/PalWorldSettings.ini.template")
    )
    # The image's own defaults and envsubst step, without its final join into one line.
    exports = "\n".join(ln for ln in script.splitlines() if ln.startswith("export "))

    def _render(env: dict[str, str]) -> dict[str, str]:
        out = subprocess.run(
            ["bash", "-c", f"{exports}\nenvsubst"],
            input=template,
            env={"PATH": "/usr/bin:/bin", **env},
            capture_output=True,
            text=True,
            check=True,
        )
        lines = out.stdout.splitlines()[1:-1]
        return {k: v.strip('"') for k, v in (ln.rstrip(",").split("=", 1) for ln in lines)}

    return _render


@pytest.mark.parametrize("env_var", [pytest.param(k, id=k) for k in WORLD_ENV_KEYS])
def test_world_env_setting_reaches_ini(env_var, compose_service, render):
    env = compose_service["environment"]
    sentinel = f"SENTINEL_{env_var}"
    ini_keys = [k for k, v in render({**env, env_var: sentinel}).items() if v == sentinel]
    assert len(ini_keys) == 1, f"{env_var} is not used by the image's PalWorldSettings.ini"
    assert render(env)[ini_keys[0]] == env[env_var]


def test_world_env_has_no_secrets():
    assert not [k for k in WORLD_ENV_KEYS if "PASSWORD" in k or "TOKEN" in k]
