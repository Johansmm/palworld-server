from pathlib import Path

import pytest

import backup
import sync
from palbot import PalBot

UP = True
DOWN = False
EMPTY: list = []
ONLINE = [{"name": "Tester"}]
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


@pytest.fixture(autouse=True)
def env(monkeypatch):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def bot(fake_server):
    # Building the client doesn't connect: only run() does.
    client = PalBot()
    client.server = fake_server
    client.stops = []

    async def stop_server(reason: str) -> str:
        client.stops.append(reason)
        return reason

    client.stop_server = stop_server
    return client


@pytest.mark.parametrize(
    ("ticks", "stops_after"),
    [
        pytest.param([(UP, EMPTY), (UP, EMPTY)], [0, 1], id="stops-after-limit"),
        pytest.param([(UP, EMPTY), (UP, ONLINE), (UP, EMPTY)], [0, 0, 0], id="player-resets"),
        pytest.param([(UP, EMPTY), (DOWN, None), (UP, EMPTY)], [0, 0, 0], id="stopped-resets"),
        pytest.param([(UP, None), (UP, None)], [0, 1], id="stops-when-rest-api-is-stuck"),
        pytest.param([(DOWN, None)] * 3, [0, 0, 0], id="never-while-stopped"),
    ],
)
async def test_auto_stop_after_consecutive_empty_minutes(ticks, stops_after, bot):
    counts = []
    for running, players in ticks:
        bot.server.running, bot.server.online = running, players
        await bot.auto_stop()
        counts.append(len(bot.stops))
    assert counts == stops_after


@pytest.mark.parametrize(
    ("channel", "uploads"),
    [
        pytest.param("2", 1, id="channel-set"),
        pytest.param("", 0, id="channel-empty"),
    ],
)
async def test_stop_uploads_only_with_a_backup_channel(channel, uploads, monkeypatch, fake_server):
    monkeypatch.setenv("DISCORD_BACKUP_CHANNEL_ID", channel)
    client = PalBot()
    client.server = fake_server
    sent = []

    async def fake_backup(*args) -> Path:
        return Path("palworld-save-test.tar.gz")

    async def fake_upload(*args) -> None:
        sent.append(args)

    async def fake_fetch_channel(channel_id: int) -> int:
        return channel_id

    monkeypatch.setattr(backup, "run", fake_backup)
    monkeypatch.setattr(sync, "upload", fake_upload)
    client.fetch_channel = fake_fetch_channel
    answer = await client.stop_server("Stopped.")
    assert len(sent) == uploads
    assert "not uploaded" not in answer


async def test_stop_still_stops_when_the_backup_fails(monkeypatch, fake_server):
    client = PalBot()
    client.server = fake_server

    async def full_disk(*args) -> Path:
        raise OSError("No space left on device")

    monkeypatch.setattr(backup, "run", full_disk)
    answer = await client.stop_server("Stopped.")
    assert fake_server.running is False
    assert "Backup failed: No space left on device" in answer
