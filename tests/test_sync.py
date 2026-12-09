from pathlib import Path
from types import SimpleNamespace

import pytest

import sync

BOT = object()
OTHER_USER = object()


class FakeMessage:
    def __init__(self, author, attachments: bool):
        self.author = author
        self.attachments = ["file"] if attachments else []
        self.deleted = False

    async def delete(self) -> None:
        self.deleted = True


class FakeChannel:
    """Text channel whose history is newest first, like Discord's."""

    def __init__(self, history: list[FakeMessage], filesize_limit: int = 10_000_000):
        self.guild = SimpleNamespace(me=BOT, filesize_limit=filesize_limit)
        self.history_messages = history
        self.sent: list[tuple[str, object]] = []

    async def send(self, content: str, file=None) -> None:
        self.sent.append((content, file))
        if file:
            self.history_messages.insert(0, FakeMessage(BOT, attachments=True))

    async def history(self, limit=None):
        for message in self.history_messages:
            yield message


@pytest.fixture
def backup_file(tmp_path) -> Path:
    path = tmp_path / "palworld-save-2026-12-09_20-00-00.tar.gz"
    path.write_bytes(b"x" * 100)
    return path


async def test_upload_keeps_only_newest_bot_backups(backup_file):
    old_backups = [FakeMessage(BOT, attachments=True) for _ in range(3)]
    chat = [FakeMessage(OTHER_USER, attachments=True), FakeMessage(BOT, attachments=False)]
    channel = FakeChannel(old_backups[:1] + chat + old_backups[1:])
    await sync.upload(channel, backup_file, keep=2, note="Stopped.")
    assert [m.deleted for m in old_backups] == [False, True, True]
    assert not any(m.deleted for m in chat)
    assert channel.sent[0][1].filename == backup_file.name


async def test_upload_warns_instead_of_sending_a_too_big_file(backup_file):
    old = FakeMessage(BOT, attachments=True)
    channel = FakeChannel([old], filesize_limit=50)
    await sync.upload(channel, backup_file, keep=1, note="Stopped.")
    assert channel.sent[0][1] is None
    assert "too big" in channel.sent[0][0]
    assert not old.deleted
