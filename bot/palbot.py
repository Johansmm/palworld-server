import asyncio
import logging
import os
import sys
from pathlib import Path

import aiohttp
import discord
from discord.ext import tasks

import backup
import sync
from docker import Docker
from server import Server

log = logging.getLogger("palbot")


def env(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        sys.exit(f"palbot: {name} is empty, set it in .env")
    return value


def env_int(name: str) -> int:
    value = env(name)
    if not value.isdigit() or int(value) < 1:
        sys.exit(f"palbot: {name} must be a whole number >= 1, got {value!r}")
    return int(value)


class PalBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = discord.app_commands.CommandTree(self)
        self.token = env("PALBOT_TOKEN")
        self.guild = discord.Object(env_int("DISCORD_GUILD_ID"))
        # Empty: backups stay on disk only (e.g. while testing with data/test).
        channel = os.environ.get("DISCORD_BACKUP_CHANNEL_ID", "")
        self.backup_channel_id = env_int("DISCORD_BACKUP_CHANNEL_ID") if channel else None
        self.keep = env_int("BACKUP_KEEP")
        self.auto_stop_minutes = env_int("AUTO_STOP_MINUTES")
        # Enables /shutdown: it needs WSL on Windows.
        self.pc_shutdown = os.environ.get("PC_SHUTDOWN") == "true"
        self.idle_minutes = 0
        self.saved_dir = Path("/saved")
        self.backups_dir = Path("/backups")
        self.server_config = (env("DOCKER_API_URL"), env("REST_API_URL"), env("ADMIN_PASSWORD"))
        # Start, stop and auto-stop never run at the same time.
        self.lock = asyncio.Lock()

    async def setup_hook(self) -> None:
        self.session = aiohttp.ClientSession()
        docker_url, rest_url, password = self.server_config
        self.docker = Docker(self.session, docker_url)
        self.server = Server(self.docker, rest_url, password)
        await self.tree.sync(guild=self.guild)
        self.auto_stop.start()

    async def close(self) -> None:
        await self.session.close()
        await super().close()

    async def address(self) -> str:
        local_port, public_port = await self.server.ports()
        try:
            async with self.session.get(
                "https://api.ipify.org", timeout=aiohttp.ClientTimeout(total=5)
            ) as resp:
                ip = (await resp.text()).strip()
        except (TimeoutError, aiohttp.ClientError):
            ip = "<public IP unknown>"
        return f"`{ip}:{public_port}` (from home: this PC's LAN IP, port `{local_port}`)"

    async def stop_server(self, reason: str) -> str:
        """Back up, stop, then post the backup to Discord. Shared by /stop and auto-stop."""
        warnings = []
        try:
            path = await backup.run(self.server, self.saved_dir, self.backups_dir, self.keep)
        except Exception as err:
            # Stopping still saves the world, so stop anyway and say so.
            log.exception("backup failed")
            path = None
            warnings.append(f"⚠️ Backup failed: {err}.")
        await self.server.stop()
        (self.backups_dir / backup.CLEAN_STOP).touch()
        self.idle_minutes = 0
        if self.backup_channel_id:
            try:
                channel = self.get_channel(self.backup_channel_id) or await self.fetch_channel(
                    self.backup_channel_id
                )
                if path:
                    await sync.upload(channel, path, self.keep, f"{reason} Backup `{path.name}`.")
                else:
                    # An auto-stop answers nobody: report the failure where the backups go.
                    await channel.send("\n".join([reason, *warnings]))
            except Exception as err:
                # The server is already stopped and the backup is on disk: only warn.
                log.exception("backup upload failed")
                warnings.append(f"⚠️ Backup not uploaded to Discord: {err}.")
        return "\n".join([reason, *warnings])

    async def backup_unclean_stop(self) -> str:
        """Before a start: back up the last autosave if the server last stopped without PalBot
        (crash, power loss), so a broken start can't take that world with it."""
        marker = self.backups_dir / backup.CLEAN_STOP
        if marker.exists() or not self.saved_dir.exists():
            marker.unlink(missing_ok=True)
            return ""
        try:
            path = await backup.archive(self.saved_dir, self.backups_dir, self.keep)
        except Exception as err:
            log.exception("unclean-stop backup failed")
            return f"\n⚠️ The last stop wasn't clean and its backup failed: {err}."
        return f"\n🛟 The last stop wasn't clean: backed up `{path.name}` first."

    @tasks.loop(minutes=1)
    async def auto_stop(self) -> None:
        # Under the lock: waits for a /start or /stop in progress, then sees the real state.
        async with self.lock:
            try:
                # A running server whose REST API doesn't answer (stuck update) counts as empty.
                if not await self.server.is_running() or await self.server.players():
                    self.idle_minutes = 0
                    return
                self.idle_minutes += 1
                if self.idle_minutes >= self.auto_stop_minutes:
                    reason = f"⏹️ Auto-stop: no players for {self.auto_stop_minutes} min."
                    log.info(await self.stop_server(reason))
            except Exception:
                log.exception("auto-stop failed")
