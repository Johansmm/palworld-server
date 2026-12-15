import logging
from typing import Literal

import discord

import shutdown
from palbot import PalBot

log = logging.getLogger("palbot")

client = PalBot()


def who(players: list[dict]) -> str:
    return ", ".join(f"{p['name']} (lv {p['level']})" for p in players) or "nobody"


@client.tree.command(description="Start the Palworld server.", guild=client.guild)
async def start(interaction: discord.Interaction) -> None:
    await interaction.response.defer()
    async with client.lock:
        if await client.server.is_running():
            await interaction.followup.send(
                f"⚠️ Already running. Connect at {await client.address()}"
            )
            return
        note = await client.backup_unclean_stop()
        await client.server.start()
        if not await client.server.wait_ready(timeout=600):
            await interaction.followup.send(
                f"❌ Started, but not answering after 10 minutes. Check the logs.{note}"
            )
            return
        await client.show_state(running=True, players=[])
    await interaction.followup.send(
        f"🚀 Started by {interaction.user.display_name}. Connect at {await client.address()}\n"
        f"It stops by itself after {client.auto_stop_minutes} min with no players.{note}"
    )


@client.tree.command(description="Back up and stop the Palworld server.", guild=client.guild)
@discord.app_commands.describe(force="Pick yes to stop even with players online.")
async def stop(interaction: discord.Interaction, force: Literal["yes"] | None = None) -> None:
    await interaction.response.defer()
    async with client.lock:
        if not await client.server.is_running():
            await interaction.followup.send("⚠️ Not running.")
            return
        players = await client.server.players()
        if players and not force:
            await interaction.followup.send(
                f"⚠️ Online: {who(players)}. Use `/stop force:yes` to stop anyway."
            )
            return
        await interaction.followup.send(
            await client.stop_server(f"🔴 Stopped by {interaction.user.display_name}.")
        )


@client.tree.command(description="Server state, players online and address.", guild=client.guild)
async def status(interaction: discord.Interaction) -> None:
    await interaction.response.defer()
    if not await client.server.is_running():
        await interaction.followup.send("🔴 Stopped.")
        return
    players = await client.server.players()
    if players is None:
        await interaction.followup.send("⏳ Starting (or updating)...")
        return
    await interaction.followup.send(
        f"✅ Running. Online: {who(players)}\nConnect at {await client.address()}"
    )


@discord.app_commands.command(
    name="shutdown",
    description="Shut down the PC (server stopped, nobody logged in to Windows).",
)
@discord.app_commands.describe(confirm="Pick yes to shut the PC down.")
async def shutdown_pc(interaction: discord.Interaction, confirm: Literal["yes"]) -> None:
    await interaction.response.defer()
    # Under the lock, so a /start can't slip in between the check and the shutdown.
    async with client.lock:
        if await client.server.is_running():
            await interaction.followup.send("⚠️ Stop the server first with `/stop`.")
            return
        answer = await shutdown.request(client.docker)
    await interaction.followup.send(f"🖥️ {interaction.user.display_name}: {answer}")


# Off by default: the command then doesn't appear in Discord.
if client.pc_shutdown:
    client.tree.add_command(shutdown_pc, guild=client.guild)


@client.tree.error
async def on_command_error(interaction: discord.Interaction, error: Exception) -> None:
    log.exception("command failed", exc_info=error)
    send = (
        interaction.followup.send
        if interaction.response.is_done()
        else interaction.response.send_message
    )
    await send(f"❌ Error: {error}")


if __name__ == "__main__":
    # root_logger: also log the bot's own messages, not only discord.py's.
    client.run(client.token, root_logger=True)
