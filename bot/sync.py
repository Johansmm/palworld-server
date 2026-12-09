from pathlib import Path

import discord


async def upload(channel: discord.TextChannel, backup: Path, keep: int, note: str) -> None:
    """Post the backup to the channel and keep only the bot's newest `keep` backup posts."""
    size = backup.stat().st_size
    if size > channel.guild.filesize_limit:
        await channel.send(
            f"{note}\n⚠️ `{backup.name}` is {size / 1e6:.1f} MB, too big for Discord."
        )
        return
    await channel.send(note, file=discord.File(backup))
    me = channel.guild.me
    posts = [m async for m in channel.history(limit=None) if m.author == me and m.attachments]
    # History is newest first.
    for old in posts[keep:]:
        await old.delete()
