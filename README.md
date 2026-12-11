# Palworld server

Palworld dedicated server (`thijsvanloef/palworld-server-docker:v2.8.1`) in Docker on WSL 2.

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
- `.env`: secrets and local settings (git-ignored).
- `data/main`, `data/test`: server files and saves (git-ignored).
- `bot/`: PalBot. It controls the server through `docker-proxy`, which only allows inspect,
  start and stop on the `palworld` container, and running the `pc-shutdown` container.

Setup from scratch: [docs/setup.md](docs/setup.md).
