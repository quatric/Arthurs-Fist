import asyncio
import datetime
import fcntl
import json
import os
import sys
from typing import Optional

import discord
from discord import app_commands

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

# Prevent multiple instances from running concurrently
lock_file = open("/tmp/arthurs_fist_crossbanner.lock", "w")
try:
    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
except IOError:
    print("Another instance of crossbanner is already running. Exiting.")
    sys.exit(0)


def load_dotenv(path=os.path.join(HERE, ".env")):
    """Minimal .env loader; real environment variables take precedence."""
    if not os.path.exists(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def id_list(name):
    return [x.strip() for x in os.environ.get(name, "").split(",") if x.strip().isdigit()]


load_dotenv()
TOKEN = os.environ.get("DISCORD_TOKEN", "")
SERVER_IDS = [int(x) for x in id_list("SERVER_IDS")]
EXCLUDE_IDS = set(id_list("EXCLUDE_IDS"))  # never banned by the bot
OWNER_IDS = {int(x) for x in id_list("OWNER_IDS")}  # may read ban reasons

if not TOKEN:
    sys.exit("Error: DISCORD_TOKEN is not set.")
if not SERVER_IDS:
    sys.exit("Error: SERVER_IDS is not set or empty.")

BANLIST_FILE = "banned_users.txt"
REASONS_FILE = "ban_reasons.json"  # private; never shown to moderators
AUDIT_REASON = "Crossban"  # generic reason visible in server audit logs

intents = discord.Intents.default()
intents.bans = True
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

# Serialises /ban, /unban and the hourly sync so they never fight each other.
state_lock = asyncio.Lock()
sem = asyncio.Semaphore(10)


# ---------------------------------------------------------------- helpers
def guilds():
    return [g for g in (client.get_guild(i) for i in SERVER_IDS) if g]


def load_reasons():
    try:
        with open(REASONS_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


def save_reasons(data):
    tmp = REASONS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    os.chmod(tmp, 0o600)
    os.replace(tmp, REASONS_FILE)


def load_banlist():
    try:
        with open(BANLIST_FILE) as f:
            return set(f.read().split())
    except FileNotFoundError:
        return set()


def save_banlist(ids):
    tmp = BANLIST_FILE + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(sorted(ids)))
    os.replace(tmp, BANLIST_FILE)


async def fetch_bans(guild):
    """One paginated fetch of a guild's ban list -> set of id strings, or None on error."""
    try:
        return {str(e.user.id) async for e in guild.bans(limit=None)}
    except discord.Forbidden:
        print(f"  Error: Bot needs 'Ban Members' permission in {guild.name}")
    except discord.HTTPException as e:
        print(f"  Error fetching bans from {guild.name}: {e}")
    return None


async def ban_in(guild, uid):
    async with sem:
        try:
            await guild.ban(discord.Object(id=int(uid)), reason=AUDIT_REASON)
            return True
        except Exception as e:
            print(f"Error banning {uid} in {guild.name}: {e}")
            return False


async def unban_in(guild, uid):
    async with sem:
        try:
            await guild.unban(discord.Object(id=int(uid)), reason=AUDIT_REASON)
            return True
        except discord.NotFound:
            return True  # already not banned
        except Exception as e:
            print(f"Error unbanning {uid} in {guild.name}: {e}")
            return False


# ---------------------------------------------------------------- hourly sync
async def sync_all():
    """Fetch every guild's ban list once (concurrently), then ban only what is missing."""
    async with state_lock:
        gs = guilds()
        results = await asyncio.gather(*(fetch_bans(g) for g in gs))
        current = {g: b for g, b in zip(gs, results) if b is not None}
        union = set().union(*current.values()) if current else set()
        save_banlist(union)

        jobs = []
        for g, banned in current.items():
            for uid in union - banned - EXCLUDE_IDS:
                print(f"Syncing ban to {g.name}: {uid}")
                jobs.append(ban_in(g, uid))
        done = await asyncio.gather(*jobs)
        print(f"Sync done: {len(union)} unique IDs, {sum(done)}/{len(jobs)} bans applied.")


async def hourly_loop():
    await client.wait_until_ready()
    while True:
        try:
            await sync_all()  # on start, then at the top of every hour
        except Exception as e:
            print(f"Sync failed: {e}")
        now = datetime.datetime.now()
        nxt = (now + datetime.timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        await asyncio.sleep((nxt - now).total_seconds())


# ---------------------------------------------------------------- slash commands
def gif_embed(kind, text):
    embed = discord.Embed(
        description=text,
        colour=discord.Colour.red() if kind == "ban" else discord.Colour.green(),
    )
    embed.set_image(url=f"attachment://{kind}.gif")
    return embed, discord.File(os.path.join(HERE, "assets", f"{kind}.gif"), filename=f"{kind}.gif")


def allowed(interaction: discord.Interaction) -> bool:
    return interaction.guild_id in SERVER_IDS and (
        interaction.user.id in OWNER_IDS or interaction.permissions.ban_members
    )


@tree.command(name="ban", description="Ban a user from every linked server immediately")
@app_commands.describe(user="User to crossban", reason="Private reason (hidden from moderators)")
@app_commands.default_permissions(ban_members=True)
@app_commands.guild_only()
async def ban_cmd(interaction: discord.Interaction, user: discord.User, reason: Optional[str] = None):
    uid = str(user.id)
    if not allowed(interaction):
        return await interaction.response.send_message("You can't use this command.", ephemeral=True)
    if user.bot or uid in EXCLUDE_IDS or user.id == interaction.user.id:
        return await interaction.response.send_message("That user can't be crossbanned.", ephemeral=True)
    await interaction.response.defer()
    async with state_lock:
        gs = guilds()
        ok = await asyncio.gather(*(ban_in(g, uid) for g in gs))
        reasons = load_reasons()
        reasons[uid] = {
            "reason": reason or "",
            "by": interaction.user.id,
            "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        }
        save_reasons(reasons)
        ids = load_banlist()
        ids.add(uid)
        save_banlist(ids)
    embed, file = gif_embed("ban", f"<@{uid}> has been banned from {sum(ok)}/{len(gs)} servers.")
    await interaction.followup.send(embed=embed, file=file)


@tree.command(name="unban", description="Unban a user from every linked server immediately")
@app_commands.describe(user="User to un-crossban")
@app_commands.default_permissions(ban_members=True)
@app_commands.guild_only()
async def unban_cmd(interaction: discord.Interaction, user: discord.User):
    uid = str(user.id)
    if not allowed(interaction):
        return await interaction.response.send_message("You can't use this command.", ephemeral=True)
    await interaction.response.defer()
    async with state_lock:
        gs = guilds()
        ok = await asyncio.gather(*(unban_in(g, uid) for g in gs))
        reasons = load_reasons()
        if reasons.pop(uid, None) is not None:
            save_reasons(reasons)
        ids = load_banlist()
        ids.discard(uid)
        save_banlist(ids)
    embed, file = gif_embed("unban", f"<@{uid}> has been unbanned from {sum(ok)}/{len(gs)} servers.")
    await interaction.followup.send(embed=embed, file=file)


@tree.command(name="banreason", description="Show the private reason for a ban (owners only)")
@app_commands.describe(user="Banned user")
@app_commands.default_permissions(ban_members=True)
@app_commands.guild_only()
async def banreason_cmd(interaction: discord.Interaction, user: discord.User):
    if interaction.user.id not in OWNER_IDS:
        return await interaction.response.send_message("You can't use this command.", ephemeral=True)
    entry = load_reasons().get(str(user.id))
    if not entry:
        text = "No reason recorded."
    else:
        text = f"**Reason:** {entry['reason'] or '(none)'}\n**By:** <@{entry['by']}> · {entry['at']}"
    await interaction.response.send_message(
        text, ephemeral=True, allowed_mentions=discord.AllowedMentions.none()
    )


# ---------------------------------------------------------------- lifecycle
@client.event
async def setup_hook():
    await tree.sync()
    client.loop.create_task(hourly_loop())


@client.event
async def on_ready():
    print(f"Logged in as {client.user}")


if __name__ == "__main__":
    client.run(TOKEN)
