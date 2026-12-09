import aiohttp
import pytest
from aiohttp.test_utils import unused_port

from docker import Docker
from server import Server


@pytest.fixture
def server(docker) -> Server:
    return Server(docker, docker.url.replace("/v1.44", "/v1/api"), "secret")


@pytest.mark.parametrize(
    "running", [pytest.param(True, id="running"), pytest.param(False, id="stopped")]
)
async def test_is_running_reads_container_state(running, apis, server):
    apis.running = running
    assert await server.is_running() is running


@pytest.mark.parametrize(
    "status", [pytest.param(204, id="started"), pytest.param(304, id="already-running")]
)
async def test_start_accepts_started_and_already_running(status, apis, server):
    apis.start_status = status
    await server.start()
    assert apis.calls == [("POST", "/v1.44/containers/palworld/start")]


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        pytest.param(["PUBLIC_PORT=28211"], ("8211", "28211"), id="router-translates"),
        pytest.param(["PUBLIC_PORT="], ("8211", "8211"), id="same-port"),
        pytest.param([], ("8211", "8211"), id="not-set"),
    ],
)
async def test_ports_reads_game_and_public_port(env, expected, apis, server):
    apis.env = env
    assert await server.ports() == expected


async def test_save_asks_the_rest_api(apis, server):
    assert await server.save() is True
    assert apis.calls == [("POST", "/v1/api/save")]


async def test_players_lists_online_players(server):
    assert await server.players() == [{"name": "Tester", "level": 12}]


async def test_players_is_none_when_rest_api_is_down():
    # A free port refuses connections, like a stopped server.
    url = f"http://127.0.0.1:{unused_port()}"
    async with aiohttp.ClientSession() as session:
        server = Server(Docker(session, f"{url}/v1.44"), f"{url}/v1/api", "x")
        assert await server.players() is None
        assert await server.save() is False


async def test_every_docker_call_passes_the_proxy(apis, server, proxy_rules):
    await server.is_running()
    await server.start()
    await server.ports()
    await server.stop()
    docker_calls = [c for c in apis.calls if not c[1].startswith("/v1/api")]
    assert docker_calls
    assert all(proxy_rules[method].fullmatch(path) for method, path in docker_calls)
