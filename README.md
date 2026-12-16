# Palworld server

[![CI](https://github.com/Johansmm/palworld-server/actions/workflows/ci.yml/badge.svg)](https://github.com/Johansmm/palworld-server/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A Palworld dedicated server for a few friends, run with Docker on a Windows PC (WSL 2) and controlled from Discord. The server only runs while someone plays: friends start it with a Discord command, and it stops and backs itself up when the last player leaves. Everything needed to rebuild it from scratch is in this repo: the gameplay settings, the Discord bot and the setup guide.

## How it works

`compose.yaml` runs the [docker Palworld server](https://github.com/thijsvanloef/palworld-server-docker/releases/tag/2.8.1), and PalBot: a small Discord bot that starts, stops and backs up the server.

- **Server**: stopped by default; PalBot starts it on `/start` and stops it when nobody plays.
- **Backups**: every stop archives the world to `data/main/backups` and posts it to a private Discord channel. After a crash or power loss, the next `/start` backs up the last autosave first.
- **Status**: PalBot's nickname shows the server state next to its messages (`PalBot 🟢`, `PalBot 🔴`).
- **Security**: PalBot never gets the Docker socket. A proxy only lets it inspect, start and stop the server, and start the one-shot `pc-shutdown` container.

## Daily use

From Discord, with PalBot:

| Command | What it does |
|---|---|
| `/start` | Starts the server (updates the game if needed) and shows the address to connect to. |
| `/stop` | Backs up, saves and stops; posts the backup to the backups channel. Refused while players are online, unless `force:yes`. |
| `/status` | Stopped or running, players online with their level, address. |
| `/shutdown confirm:yes` | Shuts the PC down after `SHUTDOWN_DELAY` seconds. Refused while the server runs or someone is logged in to Windows. Only with `PC_SHUTDOWN=true`. |

The server also stops by itself after `AUTO_STOP_MINUTES` with no players (same as `/stop`).

From the terminal:

```sh
docker compose up -d palworld     # start (applies config changes, updates the game if needed)
docker compose stop palworld      # save and stop (no backup)
docker compose logs -f palworld   # server logs
docker compose logs -f bot        # PalBot logs
```

## Files

- `world.env`: gameplay settings (source of truth for `PalWorldSettings.ini`).
- `.env`: secrets and local settings (git-ignored); see `.env.example`.
- `data/main`, `data/test`: server files and saves (git-ignored).
- `bot/`: PalBot.

Setup from scratch, backups and restore: [docs/setup.md](docs/setup.md).

## Troubleshooting

- **Friends can't connect**: check the router rule (UDP, this PC's IP), `PUBLIC_PORT` in `.env` and the Windows firewall rule ([docs/setup.md](docs/setup.md)).
- **`/shutdown` is refused with nobody logged in**: someone logged off Windows, which breaks WSL's access to Windows. Run `wsl --shutdown` in PowerShell to recover; lock the session (Win+L) instead of logging off.
- **The server freezes after a while with nobody at the PC**: Windows went to sleep. Disable sleep on AC power ([docs/setup.md](docs/setup.md#requirements)).

## Development

```sh
uv sync --group dev
uv run ruff check && uv run ruff format --check
uv run pytest
```
