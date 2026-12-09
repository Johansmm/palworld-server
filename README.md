# Palworld server

Palworld dedicated server (`thijsvanloef/palworld-server-docker:v2.8.1`) in Docker on WSL 2.

## Daily use

```sh
docker compose up -d palworld     # start (applies config changes, updates the game if needed)
docker compose stop palworld      # save and stop
docker compose logs -f palworld   # logs
```

## Files

- `world.env`: gameplay settings (source of truth for `PalWorldSettings.ini`).
- `.env`: secrets and local settings (git-ignored).
- `data/main`, `data/test`: server files and saves (git-ignored).

Setup from scratch: [docs/setup.md](docs/setup.md).
