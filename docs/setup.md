# Setup from scratch

## Requirements

- WSL 2 with systemd and `networkingMode=mirrored` in `%UserProfile%\.wslconfig`.
- Docker Engine inside WSL, enabled at boot.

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

## Repo

```sh
cp .env.example .env   # fill in secrets
docker compose create palworld
```

## Change a game setting

Edit the value in `world.env`, then `docker compose up -d palworld`.
The server restarts with the new value.

## Switch between the real and the test world

`PAL_DATA_DIR` in `.env` selects the folder: `./data/main` (real) or `./data/test` (test).
Each folder has its own server install (~5 GB, downloaded on first start).

Edit `PAL_DATA_DIR`, then `docker compose up -d palworld`.

## Backups

While the server runs, the image backs up `Pal/Saved` every hour to
`data/<world>/backups/palworld-save-<date>.tar.gz`. Manual backup: `docker compose exec palworld backup`.

### Restore

Don't use the image's `restore` script: in v2.8.1 it aborts when the server stops quickly.

```sh
docker compose stop palworld
cd data/main/Pal
mv Saved Saved.before-restore-$(date +%F_%H-%M-%S)
tar -xzf ../backups/palworld-save-<date>.tar.gz
cd - && docker compose up -d palworld
```

Delete `Saved.before-restore-*` once the restored world looks right.

## Import a world from another server

Follow the image's [migration guide](https://github.com/thijsvanloef/palworld-server-docker/blob/main/migration/README.md)
with `data/main` as the server folder. The first save converts the world to the
server's game version: keep the original copy.
