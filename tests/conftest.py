import asyncio
import json
import os
import re
import subprocess
from types import SimpleNamespace

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from docker import Docker
from palbot import PalBot

AUTH = aiohttp.encode_basic_auth("admin", "secret")
ENV = {
    "PALBOT_TOKEN": "x",
    "DISCORD_GUILD_ID": "1",
    "DISCORD_BACKUP_CHANNEL_ID": "2",
    "BACKUP_KEEP": "20",
    "AUTO_STOP_MINUTES": "2",
    "DOCKER_API_URL": "http://docker",
    "REST_API_URL": "http://rest",
    "ADMIN_PASSWORD": "x",
}


class FakeServer:
    """Stands in for server.Server: a running server, nobody online, saves succeed."""

    def __init__(self):
        self.running = True
        self.online: list | None = []
        self.saves = True

    async def is_running(self) -> bool:
        return self.running

    async def players(self) -> list | None:
        return self.online

    async def save(self) -> bool:
        return self.saves

    async def stop(self) -> None:
        self.running = False


class FakeApis:
    """Docker API (by container name) and Palworld REST API, recording every request."""

    def __init__(self):
        self.running = True
        self.env = ["PORT=8211", "PUBLIC_PORT=28211"]
        self.start_status = 204
        self.shutdown_code: int | None = 0
        self.calls: list[tuple[str, str]] = []
        self.app = web.Application()
        self.app.router.add_route("*", "/{tail:.*}", self.handle)

    async def handle(self, request: web.Request) -> web.Response:
        self.calls.append((request.method, request.path))
        match (request.method, request.path):
            case ("GET", "/v1.44/containers/palworld/json"):
                return web.json_response(
                    {
                        "State": {"Running": self.running},
                        "Config": {"Env": self.env},
                        "HostConfig": {"PortBindings": {"8211/udp": [{"HostPort": "8211"}]}},
                    }
                )
            case ("POST", "/v1.44/containers/palworld/start"):
                return web.Response(status=self.start_status)
            case ("POST", "/v1.44/containers/palworld/stop"):
                return web.Response(status=204)
            case ("POST", "/v1.44/containers/palbot-shutdown/start"):
                return web.Response(status=204)
            case ("POST", "/v1.44/containers/palbot-shutdown/wait"):
                # None: the container never exits.
                if self.shutdown_code is None:
                    await asyncio.sleep(60)
                return web.json_response({"StatusCode": self.shutdown_code})
            case ("GET", "/v1.44/containers/palbot-shutdown/json"):
                return web.json_response({"Config": {"Env": ["PATH=/bin", "SHUTDOWN_DELAY=45"]}})
            case ("POST", "/v1/api/save") if request.headers.get("Authorization") == AUTH:
                return web.Response(status=200)
            case ("GET", "/v1/api/players") if request.headers.get("Authorization") == AUTH:
                return web.json_response({"players": [{"name": "Tester", "level": 12}]})
        return web.Response(status=404)


@pytest.fixture(scope="session")
def compose_config() -> dict:
    """compose.yaml as Docker resolves it; dummy secrets satisfy ":?". No daemon needed."""
    out = subprocess.run(
        ["docker", "compose", "--env-file", "/dev/null", "config", "--format", "json"],
        # Only PATH and HOME from the real environment, so no real secret leaks in.
        env={"PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", "")}
        | {"ADMIN_PASSWORD": "x", "SERVER_PASSWORD": "y"},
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


@pytest.fixture
def fake_server() -> FakeServer:
    return FakeServer()


@pytest.fixture
def apis() -> FakeApis:
    return FakeApis()


@pytest.fixture
async def docker(apis):
    async with TestServer(apis.app) as test_server, aiohttp.ClientSession() as session:
        yield Docker(session, str(test_server.make_url("/v1.44")))


@pytest.fixture
def env(monkeypatch):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def bot(env, fake_server):
    # Building the client doesn't connect: only run() does.
    client = PalBot()
    client.server = fake_server
    client.stops = []

    async def stop_server(reason: str) -> str:
        client.stops.append(reason)
        return reason

    async def change_presence(**kwargs) -> None:
        client.presences.append(kwargs["activity"].name)

    async def edit(nick: str) -> None:
        client.nicks.append(nick)

    me = SimpleNamespace(name="PalBot", edit=edit)
    client.stop_server = stop_server
    client.presences = []
    client.nicks = []
    client.change_presence = change_presence
    client.get_guild = lambda guild_id: SimpleNamespace(me=me)
    return client
