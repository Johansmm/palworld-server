import tarfile
from pathlib import Path

import pytest

import backup


@pytest.fixture
def saved_dir(tmp_path) -> Path:
    saved = tmp_path / "Saved"
    for name in [
        "SaveGames/0/W/Level.sav",
        "SaveGames/0/W/backup/world/Level.sav",
        "Config/LinuxServer/PalWorldSettings.ini",
        "Config/LinuxServer/GameUserSettings.ini",
    ]:
        (saved / name).parent.mkdir(parents=True, exist_ok=True)
        (saved / name).write_text(name)
    return saved


@pytest.fixture
def backups_dir(tmp_path) -> Path:
    backups = tmp_path / "backups"
    backups.mkdir()
    for hour in range(10, 15):
        (backups / f"palworld-save-2026-12-09_{hour}-00-00.tar.gz").touch()
    return backups


async def test_run_archives_the_world_without_passwords(saved_dir, backups_dir, fake_server):
    new = await backup.run(fake_server, saved_dir, backups_dir, keep=10)
    with tarfile.open(new) as tar:
        files = sorted(m.name for m in tar if m.isfile())
    assert files == [
        "Saved/Config/LinuxServer/GameUserSettings.ini",
        "Saved/SaveGames/0/W/Level.sav",
    ]


@pytest.mark.parametrize(
    ("keep", "kept_old"),
    [
        pytest.param(3, ["13", "14"], id="prunes-oldest"),
        pytest.param(10, ["10", "11", "12", "13", "14"], id="keeps-all-under-limit"),
    ],
)
async def test_run_keeps_the_newest_backups(keep, kept_old, saved_dir, backups_dir, fake_server):
    new = await backup.run(fake_server, saved_dir, backups_dir, keep)
    remaining = sorted(p.name for p in backups_dir.iterdir())
    assert remaining == [f"palworld-save-2026-12-09_{h}-00-00.tar.gz" for h in kept_old] + [
        new.name
    ]


async def test_run_fails_and_keeps_everything_when_the_server_does_not_save(
    saved_dir, backups_dir, fake_server
):
    fake_server.saves = False
    with pytest.raises(backup.BackupError):
        await backup.run(fake_server, saved_dir, backups_dir, keep=1)
    assert len(list(backups_dir.iterdir())) == 5


async def test_run_leaves_no_partial_file_when_archiving_fails(
    saved_dir, backups_dir, fake_server, monkeypatch
):
    def full_disk(*args, **kwargs):
        raise OSError("No space left on device")

    # The archive file is already open when adding the saves fails.
    monkeypatch.setattr(tarfile.TarFile, "add", full_disk)
    with pytest.raises(OSError):
        await backup.run(fake_server, saved_dir, backups_dir, keep=10)
    assert not list(backups_dir.glob("*.partial"))
