# Arthur's Fist Crossbanner

A simple Discord cross-server ban synchronization utility built with `discord.py`.

## Features

- Fetches bans from specified servers.
- Compiles a unified ban list and writes unique banned IDs to `banned_users.txt`.
- Synchronizes missing bans across all configured servers.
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
