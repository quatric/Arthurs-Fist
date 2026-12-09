# Arthur's Fist Crossbanner

A simple Discord cross-server ban synchronization utility built with `discord.py`.

## Features

- Fetches bans from specified servers.
- Compiles a unified ban list and writes unique banned IDs to `banned_users.txt`.
- Synchronizes missing bans across all configured servers.
- Runs continuously: syncs on start and at minute 0 of every hour (one ban-list fetch per server, concurrent).
- `/ban user [reason]` and `/unban user` slash commands crossban / un-crossban across all servers immediately, replying with an animated GIF (`assets/`). The ban reason is stored privately in `ban_reasons.json` (audit logs just say "Crossban"); `/banreason` shows it to `OWNER_IDS` only.
- Prevents concurrent script runs using a file lock (`fcntl`).
- Supports exclusions via whitelist IDs.

## Requirements

- Python 3.8+
- `discord.py`

```bash
pip install discord.py
```

## Configuration

Configure the script using environment variables or a `.env` loader:

| Variable | Description |
|---|---|
| `DISCORD_TOKEN` | Discord Bot Token (Bot must have `Ban Members` permission in target guilds) |
| `SERVER_IDS` | Comma-separated list of Discord Server (Guild) IDs |
| `OWNER_IDS` | *(Optional)* Comma-separated user IDs allowed to run `/banreason` and `/ban`/`/unban` regardless of role |
| `EXCLUDE_IDS` | *(Optional)* Comma-separated list of User IDs to exclude from being banned |

### Example

```bash
export DISCORD_TOKEN="your-bot-token"
export SERVER_IDS="123456789012345678,987654321098765432"
export EXCLUDE_IDS="111111111111111111"

python3 crossbanner.py
```

## License

MIT


---

## Contact

- Email: quatricsoftware@gmail.com
- Discord: https://discord.gg/GDsUqK498S

## Running

Install `arthurs-fist.service` as a systemd unit (`systemctl enable --now arthurs-fist`). Variables may also live in a `.env` file next to the script.
