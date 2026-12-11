# Setup from scratch

## Requirements

- WSL 2 with systemd and `networkingMode=mirrored` in `%UserProfile%\.wslconfig`.
- WSL started at boot by a task that keeps a `wsl.exe` session open (for example
  `wsl.exe -d Ubuntu --exec sleep infinity`): `/shutdown` reaches Windows through it.
- Docker Engine inside WSL, enabled at boot.
- Windows never sleeps or hibernates on AC power: a sleeping PC freezes the server and PalBot.
  `powercfg /change standby-timeout-ac 0` and `powercfg /change hibernate-timeout-ac 0`.

## Windows firewall

The server runs inside WSL, behind the Hyper-V firewall, which blocks all inbound traffic
by default. Allow the game port once, in PowerShell **as administrator**:

```powershell
New-NetFirewallHyperVRule -Name 'Palworld-8211-UDP' -DisplayName 'Palworld (UDP 8211)' -Direction Inbound -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -Protocol UDP -LocalPorts 8211 -Action Allow
```

Check: `Get-NetFirewallHyperVRule -Name 'Palworld-8211-UDP'`.
Remove: `Remove-NetFirewallHyperVRule -Name 'Palworld-8211-UDP'`.

## Router

- Reserve a fixed LAN IP for this PC (DHCP reservation).
- Forward one external UDP port of your choice to that IP, port `8211`. Nothing else.
- If it isn't `8211`, set it as `PUBLIC_PORT` in `.env` (PalBot shows it).

## Discord

- PalBot's token goes in `PALBOT_TOKEN`: [Developer Portal](https://discord.com/developers/applications)
  → the application → Bot → Reset Token. New bot: see
  [Creating a Bot Account](https://discordpy.readthedocs.io/en/stable/discord.html); invite it
  with the scopes `bot` and `applications.commands`.
- Right-click → Copy ID for the server (`DISCORD_GUILD_ID`) and the backups channel
  (`DISCORD_BACKUP_CHANNEL_ID`). Needs
  [Developer Mode](https://support.discord.com/hc/en-us/articles/206346498).
- In the backups channel, give the `PalBot` role: View channel, Send messages, Attach files,
  Read message history.

## Repo

```sh
cp .env.example .env                        # fill in secrets and IDs
docker compose --profile shutdown create    # all containers (the server stays stopped); builds the bot
docker compose up -d bot                    # starts the bot and docker-proxy; both restart with Docker
```

## Change a game setting

Edit the value in `world.env`, then `docker compose up -d palworld`.
The server restarts with the new value.

## Switch between the real and the test world

`PAL_DATA_DIR` in `.env` selects the folder: `./data/main` (real) or `./data/test` (test).
Each folder has its own server install (~5 GB, downloaded on first start).

Edit `PAL_DATA_DIR`, then `docker compose up -d palworld bot` (the bot mounts that world's backups).

## Backups

- While the server runs, the image backs up `Pal/Saved` every hour to
  `data/<world>/backups/palworld-save-<date>.tar.gz`.
- PalBot backs up on every stop (`/stop` or auto-stop), keeps the newest `BACKUP_KEEP`, and
  posts each one to the Discord channel `DISCORD_BACKUP_CHANNEL_ID` (newest `BACKUP_KEEP` kept).
  Leave it empty while testing to skip the upload.
  Its backups have no `PalWorldSettings.ini` (it holds the passwords); the server regenerates
  it from `world.env` and `.env` on start.
- Manual backup: `docker compose exec palworld backup`.

### Restore

Don't use the image's `restore` script: in v2.8.1 it aborts when the server stops quickly.

```sh
docker compose stop palworld
cd data/main/Pal
mv Saved Saved.before-restore-$(date +%F_%H-%M-%S)
tar -xzf ../backups/palworld-save-<date>.tar.gz   # or the path of a file downloaded from Discord
cd - && docker compose up -d palworld
```

Delete `Saved.before-restore-*` once the restored world looks right.

## Import a world from another server

Follow the image's [migration guide](https://github.com/thijsvanloef/palworld-server-docker/blob/main/migration/README.md)
with `data/main` as the server folder. The first save converts the world to the
server's game version: keep the original copy.
