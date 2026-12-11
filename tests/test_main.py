import importlib
from types import SimpleNamespace

import pytest

import shutdown

ONLINE = [{"name": "Tester", "level": 12}]


class FakeInteraction:
    """Records what a command would answer in Discord."""

    def __init__(self):
        self.sent: list[str] = []
        self.user = SimpleNamespace(display_name="Tester")
        self.response = SimpleNamespace(defer=self._noop, send_message=self._send)
        self.followup = SimpleNamespace(send=self._send)

    async def _noop(self) -> None:
        pass

    async def _send(self, text: str) -> None:
        self.sent.append(text)


@pytest.fixture
def main(bot, monkeypatch):
    # Importing main builds its own client from the env; the commands then use the test bot.
    module = importlib.import_module("main")
    monkeypatch.setattr(module, "client", bot)

    async def address() -> str:
        return "`1.2.3.4:8211`"

    bot.address = address
    return module


@pytest.mark.parametrize(
    ("value", "registered"),
    [
        pytest.param(None, False, id="default-off"),
        pytest.param("true", True, id="on"),
        pytest.param("false", False, id="off"),
        pytest.param("yes", False, id="anything-else-off"),
    ],
)
@pytest.mark.usefixtures("env")
def test_shutdown_command_follows_pc_shutdown(value, registered, monkeypatch):
    if value is None:
        monkeypatch.delenv("PC_SHUTDOWN", raising=False)
    else:
        monkeypatch.setenv("PC_SHUTDOWN", value)
    # Commands are registered when main is imported.
    module = importlib.reload(importlib.import_module("main"))
    command = module.client.tree.get_command("shutdown", guild=module.client.guild)
    assert (command is not None) == registered


@pytest.mark.parametrize(
    ("force", "stops"),
    [
        pytest.param(None, 0, id="refused-with-players"),
        pytest.param("yes", 1, id="forced"),
    ],
)
async def test_stop_with_players_online_needs_force(force, stops, main, bot):
    bot.server.online = ONLINE
    interaction = FakeInteraction()
    await main.stop.callback(interaction, force=force)
    assert len(bot.stops) == stops


async def test_start_does_not_restart_a_running_server(main):
    interaction = FakeInteraction()
    await main.start.callback(interaction)
    assert interaction.sent[0].startswith("⚠️ Already running")


async def test_shutdown_is_refused_while_the_server_runs(main, monkeypatch):
    calls = []

    async def request(docker) -> str:
        calls.append(docker)
        return "the PC shuts down in 30 seconds"

    monkeypatch.setattr(shutdown, "request", request)
    interaction = FakeInteraction()
    await main.shutdown_pc.callback(interaction, confirm="yes")
    assert not calls
    assert interaction.sent == ["⚠️ Stop the server first with `/stop`."]
