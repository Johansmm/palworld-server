from pathlib import Path
from types import SimpleNamespace

import pytest

import backup
import sync
from palbot import PalBot

pytestmark = pytest.mark.usefixtures("env")

UP = True
DOWN = False
EMPTY: list = []
ONLINE = [{"name": "Tester"}]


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
async def test_auto_stop_after_consecutive_empty_minutes(ticks, stops_after, bot, caplog):
    counts = []
    for running, players in ticks:
        bot.server.running, bot.server.online = running, players
        await bot.auto_stop()
        counts.append(len(bot.stops))
    assert counts == stops_after
    # auto_stop logs and swallows errors: an error must not pass as "no stop".
    assert not [r for r in caplog.records if r.levelname == "ERROR"]


@pytest.mark.parametrize(
    ("channel", "uploads"),
    [
        pytest.param("2", 1, id="channel-set"),
        pytest.param("", 0, id="channel-empty"),
    ],
)
async def test_stop_uploads_only_with_a_backup_channel(
    channel, uploads, monkeypatch, fake_server, tmp_path
):
    monkeypatch.setenv("DISCORD_BACKUP_CHANNEL_ID", channel)
    client = PalBot()
    client.server = fake_server
    client.backups_dir = tmp_path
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


@pytest.mark.parametrize(
    ("channel", "reports"),
    [
        pytest.param("2", 1, id="reported-in-channel"),
        pytest.param("", 0, id="no-channel"),
    ],
)
async def test_stop_still_stops_when_the_backup_fails(
    channel, reports, monkeypatch, fake_server, tmp_path
):
    monkeypatch.setenv("DISCORD_BACKUP_CHANNEL_ID", channel)
    client = PalBot()
    client.server = fake_server
    client.backups_dir = tmp_path
    sent = []

    async def full_disk(*args) -> Path:
        raise OSError("No space left on device")

    async def fake_fetch_channel(channel_id: int) -> SimpleNamespace:
        async def send(text: str) -> None:
            sent.append(text)

        return SimpleNamespace(send=send)

    monkeypatch.setattr(backup, "run", full_disk)
    client.fetch_channel = fake_fetch_channel
    answer = await client.stop_server("Stopped.")
    assert fake_server.running is False
    assert (tmp_path / backup.CLEAN_STOP).exists()
    assert "Backup failed: No space left on device" in answer
    assert len(sent) == reports
    assert all("Backup failed" in text for text in sent)


@pytest.mark.parametrize(
    ("clean_stop", "backups"),
    [
        pytest.param(True, 0, id="clean-stop"),
        pytest.param(False, 1, id="unclean-stop"),
    ],
)
async def test_start_backs_up_after_an_unclean_stop(clean_stop, backups, tmp_path):
    client = PalBot()
    client.saved_dir = tmp_path / "Saved"
    client.backups_dir = tmp_path / "backups"
    (client.saved_dir / "SaveGames").mkdir(parents=True)
    (client.saved_dir / "SaveGames/Level.sav").write_text("world")
    client.backups_dir.mkdir()
    if clean_stop:
        (client.backups_dir / backup.CLEAN_STOP).touch()
    await client.backup_unclean_stop()
    assert len(list(client.backups_dir.glob("palworld-save-*.tar.gz"))) == backups
    # The marker is consumed: a crash during this run is unclean again.
    assert not (client.backups_dir / backup.CLEAN_STOP).exists()


@pytest.mark.parametrize(
    ("running", "players", "text"),
    [
        pytest.param(False, [], "🔴 Stopped", id="stopped"),
        pytest.param(True, None, "⏳ Starting...", id="starting"),
        pytest.param(True, [], "🟢 Nobody online", id="empty"),
        pytest.param(True, ONLINE, "🟢 1 online: Tester", id="players"),
    ],
)
async def test_auto_stop_shows_the_server_state_once(running, players, text, bot):
    bot.server.running, bot.server.online = running, players
    await bot.auto_stop()
    await bot.auto_stop()
    assert bot.presences == [text]
    assert bot.nicks == [f"PalBot {text.split()[0]}"]
