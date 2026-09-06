import sys
import fcntl
import os
import discord

# Prevent multiple instances from running concurrently
lock_file = open("/tmp/arthurs_fist_crossbanner.lock", "w")
try:
    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
except IOError:
    print("Another instance of crossbanner is already running. Exiting.")
    sys.exit(0)

# Change directory to script directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Load configuration from environment variables
SERVER_IDS = [
    int(x.strip())
    for x in os.environ.get("SERVER_IDS", "").split(",")
    if x.strip().isdigit()
]
TOKEN = os.environ.get("DISCORD_TOKEN", "")

# Optional comma-separated user IDs to exclude from ban sync
EXCLUDE_IDS = set(
    x.strip()
    for x in os.environ.get("EXCLUDE_IDS", "").split(",")
    if x.strip()
)

if not TOKEN:
    print("Error: DISCORD_TOKEN environment variable not set.")
    sys.exit(1)

if not SERVER_IDS:
    print("Error: SERVER_IDS environment variable not set or empty.")
    sys.exit(1)

intents = discord.Intents.default()
intents.bans = True
client = discord.Client(intents=intents)

@client.event
async def on_ready():
    print(f'Logged in as {client.user}')
    unique_ids = set()

    for guild_id in SERVER_IDS:
        guild = client.get_guild(guild_id)
        if guild:
            print(f"Fetching bans from {guild.name} ({guild.id})...")
            try:
                # Fetches the ban list automatically
                async for entry in guild.bans():
                    unique_ids.add(str(entry.user.id))
            except discord.Forbidden:
                print(f"  Error: Bot needs 'Ban Members' permission in {guild.name}")

    # Save to file
    with open("banned_users.txt", "w") as f:
        f.write("\n".join(sorted(unique_ids)))

    for guild_id in SERVER_IDS:
        guild = client.get_guild(guild_id)
        if not guild:
            continue

        print(f"Checking bans for {guild.name} ({guild.id})...")
        existing_bans = set()
        try:
            async for entry in guild.bans():
                existing_bans.add(str(entry.user.id))
        except discord.Forbidden:
            print(f"  Error: Bot needs 'Ban Members' permission in {guild.name}")
            continue

        for uid in unique_ids:
            if uid not in existing_bans and uid not in EXCLUDE_IDS:
                print(f"Syncing ban to {guild.name}: {uid}")
                try:
                    user_to_ban = await client.fetch_user(int(uid))
                    await guild.ban(user_to_ban, reason="Crossbanner synchronization")
                except Exception as e:
                    print(f"Error banning {uid} in {guild.name}: {e}")

    print(f"\nDone! Saved {len(unique_ids)} unique IDs to banned_users.txt")
    await client.close()

if __name__ == "__main__":
    client.run(TOKEN)
