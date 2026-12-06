import math
import os

import discord
from discord import app_commands
from dotenv import load_dotenv

from wdit.holidays import UserError, date_key, fetch_holidays
from wdit.scheduler import run_due_posts, scheduler_loop
from wdit.store import ROOT, get_guild, update_guild
from wdit.textfmt import chunk_message, format_date_list, format_day_list, holiday_date_label, pick_random_index
from wdit.when import DEFAULT_TIMEZONE, TIMEZONE_CHOICES, is_valid_zone, now_in, parse_clock, parse_when

# Discord select menus hold 25 options. Extra holidays move to the next page.
PAGE_SIZE = 25


# Build the timezone autocomplete list from what the user has typed.
def timezone_choices(current):
    # focused: the text currently in the timezone box.
    focused = current.strip()
    lowered = focused.lower()
    # matches: at most 25 zones that contain that text.
    matches = [zone for zone in TIMEZONE_CHOICES if lowered in zone.lower()][:25]
    if focused and is_valid_zone(focused) and focused not in matches:
        matches.insert(0, focused)
    return [app_commands.Choice(name=zone, value=zone) for zone in matches[:25]]


# ----- Commands -----
# /wdit automate on, off, and status.
class Automate(app_commands.Group, name="automate", description="Post the day's list automatically"):
    @app_commands.command(name="on", description="Post every day at a set time, featuring a random observance")
    @app_commands.describe(
        channel="Channel that receives the daily list",
        time="24-hour time, such as 09:00",
        timezone="IANA timezone, such as America/New_York",
    )
    # Turn the daily post on for one channel and clock.
    async def on(self, interaction: discord.Interaction, channel: discord.TextChannel, time: str, timezone: str):
        await handle_automate_on(interaction, channel, time, timezone)

    @on.autocomplete("timezone")
    # Offer timezone names that match what the user has typed.
    async def timezone_autocomplete(self, interaction: discord.Interaction, current: str):
        return timezone_choices(current)

    @app_commands.command(name="off", description="Stop the daily automatic post")
    # Turn the daily post off.
    async def off(self, interaction: discord.Interaction):
        await handle_automate_off(interaction)

    @app_commands.command(name="status", description="Show the automatic post settings")
    # Show the saved channel, time, and timezone.
    async def status(self, interaction: discord.Interaction):
        await handle_automate_status(interaction)


# /wdit today, plus the automate group. guild_only keeps the command out of direct messages.
class Wdit(app_commands.Group, name="wdit", description="What day is today", guild_only=True):
    @app_commands.command(
        name="today",
        description="List today's observances, or every observance on a date you choose",
    )
    @app_commands.describe(date="YYYY-MM-DD or MM-DD. Posts the holidays for that date.")
    # List today, or a date when one is typed.
    async def today(self, interaction: discord.Interaction, date: str | None = None):
        await handle_today(interaction, date)

    automate = Automate()


# ----- Login -----
# Discord connection. The Guilds intent is enough for slash commands and channel posts.
class WditClient(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents(guilds=True))
        # tree: the local copy of /wdit that Discord interactions are matched against.
        self.tree = app_commands.CommandTree(self)
        # _scheduler_started: the 30-second loop starts once, even if Discord reconnects.
        self._scheduler_started = False
        # _announced: the "bot is running" lines print once.
        self._announced = False

    # Register /wdit before the bot finishes connecting.
    async def setup_hook(self):
        self.tree.add_command(Wdit())
        await register_commands(self)

    # Start the daily checker the first time Discord says the bot is online.
    async def on_ready(self):
        print(f"Logged in as {self.user}")
        await self.change_presence(
            activity=discord.Activity(type=discord.ActivityType.watching, name="the calendar")
        )
        if not self._scheduler_started:
            self._scheduler_started = True
            await run_due_posts(self)
            scheduler_loop.start(self)
        if not self._announced:
            self._announced = True
            print("Bot is running. Use /wdit in Discord, not in this terminal.")
            print("Leave this window alone while you use the bot. Press Ctrl+C here to stop it.")

    # Print a stop line, then close the Discord connection.
    async def close(self):
        print("\nStopping the bot. This terminal is free again.")
        await super().close()


# Write /wdit to one server, then delete the global copy so the command is not listed twice.
async def register_commands(client):
    # guild_raw: the server id from .env. Empty means register one global command instead.
    # A server id shows /wdit immediately. A global copy of the same command is what listed each command twice.
    guild_raw = os.getenv("DISCORD_GUILD_ID", "").strip()
    if guild_raw:
        try:
            guild = discord.Object(id=int(guild_raw))
        except ValueError:
            print("Could not register commands in that server. Check DISCORD_GUILD_ID.")
            return
        try:
            client.tree.copy_global_to(guild=guild)
            await client.tree.sync(guild=guild)
            print("Registered /wdit in your server. It is ready now.")
        except discord.HTTPException as error:
            print("Could not register commands in that server. Check DISCORD_GUILD_ID.", error)
            return
        try:
            # The server copy is already saved. This deletes the global duplicates.
            client.tree.clear_commands(guild=None)
            await client.tree.sync()
            print("Removed global command copies so each command appears once.")
        except discord.HTTPException as error:
            print("Could not remove the global command copies:", error)
        return

    try:
        await client.tree.sync()
        print(
            "Registered global /wdit. It can take up to an hour to show up. "
            "Set DISCORD_GUILD_ID to make it instant in one server."
        )
    except discord.HTTPException as error:
        print("Could not register global commands:", error)


# Answer /wdit today: a private menu for today, or the full list when a date is given.
async def handle_today(interaction, requested):
    # Private reply while the four sites are downloaded.
    await interaction.response.defer(ephemeral=True)
    # zone: the server timezone saved by /wdit automate on, or America/New_York.
    zone = await guild_zone(interaction.guild_id)
    # when: midnight on the requested date in that timezone.
    when = parse_when(requested, zone)
    if when is None:
        await interaction.edit_original_response(content="Use a date like `2026-12-06` or `12-06`.")
        return

    try:
        # holidays: confirmed names for that date, in site order.
        holidays = (await fetch_holidays(when))["holidays"]
    except Exception as error:
        print(error)
        await interaction.edit_original_response(content="I couldn't load that day's holidays. Try again in a moment.")
        return

    if not holidays:
        await interaction.edit_original_response(
            content=f"None of the holiday sites list a confirmed observance for {when.date().isoformat()}."
        )
        return

    # A date skips the menu and posts every holiday under one heading.
    if requested and requested.strip():
        # label: the date as "December 6, 2026".
        label = holiday_date_label(when)
        try:
            await send_text(interaction.channel, format_date_list(holidays, label))
        except Exception as error:
            print(error)
            await interaction.edit_original_response(content=getattr(error, "user_message", None) or "I couldn't post that list.")
            return
        await interaction.edit_original_response(content=f"Posted the holidays for **{label}**.")
        return

    # No date: the menu chooses which holiday becomes the "Happy …!" line.
    # key: the ISO date stored on the menu so a later click can reload that day.
    key = date_key(when)
    await interaction.edit_original_response(
        content=(
            f"Pick the observance to feature for **{holiday_date_label(when)}**. "
            "I'll post the list in this channel."
        ),
        view=picker_view(key, holidays, 0),
    )


# Post the list after the user picks a holiday from the menu.
async def handle_select(interaction):
    # parsed: the date and page stored in the menu id, daysel:YYYY-MM-DD:page.
    parsed = parse_custom_id(interaction.data.get("custom_id", ""), "daysel")
    if not parsed:
        return
    try:
        # index: which holiday in the full list was chosen.
        index = int(interaction.data["values"][0])
    except (KeyError, ValueError, IndexError):
        return

    await interaction.response.defer()
    try:
        holidays = await holidays_for_key(parsed["dateKey"], await guild_zone(interaction.guild_id))
        if not holidays or index >= len(holidays):
            await interaction.edit_original_response(
                content="That list expired. Run `/wdit today` again.",
                view=None,
            )
            return
        await send_text(interaction.channel, format_day_list(holidays, index))
        await interaction.edit_original_response(
            content=f"Posted, featuring **{holidays[index]['label']}**.",
            view=None,
        )
    except Exception as error:
        print(error)
        await interaction.edit_original_response(
            content=getattr(error, "user_message", None) or "I couldn't post that list.",
            view=None,
        )


# Move the private menu to the previous or next page of 25 holidays.
async def handle_button(interaction):
    parsed = parse_custom_id(interaction.data.get("custom_id", ""), "daypage")
    if not parsed:
        return

    await interaction.response.defer()
    try:
        holidays = await holidays_for_key(parsed["dateKey"], await guild_zone(interaction.guild_id))
        if not holidays:
            await interaction.edit_original_response(
                content="That list expired. Run `/wdit today` again.",
                view=None,
            )
            return
        # pages: how many menus this day needs. page: the one the button asked for.
        pages = math.ceil(len(holidays) / PAGE_SIZE)
        page = min(max(parsed["page"], 0), pages - 1)
        await interaction.edit_original_response(view=picker_view(parsed["dateKey"], holidays, page))
    except Exception as error:
        print(error)
        await interaction.edit_original_response(
            content="I couldn't load the next page. Run `/wdit today` again.",
            view=None,
        )


# Save the channel, clock, and timezone, and turn the daily post on.
async def handle_automate_on(interaction, channel, time_text, timezone):
    if not await require_manage(interaction):
        return
    # clock: hour and minute from a 24-hour string such as 09:05.
    clock = parse_clock(time_text)
    timezone = timezone.strip()
    if clock is None:
        await interaction.response.send_message(
            "Use 24-hour time with a leading zero, such as `09:00` or `18:30`.",
            ephemeral=True,
        )
        return
    if not is_valid_zone(timezone):
        await interaction.response.send_message(
            "That timezone isn't recognized. Pick one from the list, such as `America/New_York`.",
            ephemeral=True,
        )
        return
    try:
        await assert_can_send(channel)
    except UserError as error:
        await interaction.response.send_message(error.user_message, ephemeral=True)
        return

    # saved: the settings just written for this server.
    saved = await update_guild(
        interaction.guild_id,
        {
            "channelId": str(channel.id),
            "hour": clock["hour"],
            "minute": clock["minute"],
            "timezone": timezone,
            "enabled": True,
        },
    )
    await interaction.response.send_message(
        (
            f"I'll post every day at **{pad(saved['hour'])}:{pad(saved['minute'])}** ({saved['timezone']}) "
            f"in {channel.mention}. One observance is chosen at random as the first line."
        ),
        ephemeral=True,
    )


# Stop the daily post. The saved channel and time stay.
async def handle_automate_off(interaction):
    if not await require_manage(interaction):
        return
    await update_guild(interaction.guild_id, {"enabled": False})
    await interaction.response.send_message("Automatic posts are off.", ephemeral=True)


# Reply privately with the saved schedule.
async def handle_automate_status(interaction):
    if not await require_manage(interaction):
        return
    await interaction.response.send_message(await status_text(interaction.guild), ephemeral=True)


# Allow the automate commands only for members who can manage the server.
async def require_manage(interaction):
    if interaction.permissions.manage_guild:
        return True
    await interaction.response.send_message(
        "You need the Manage Server permission to change automatic posts.",
        ephemeral=True,
    )
    return False


# Post today's list on the schedule and pick the first line at random.
async def post_automatic(client, settings):
    # channel: the text channel saved for this server.
    channel = client.get_channel(int(settings["channelId"]))
    if channel is None:
        channel = await client.fetch_channel(int(settings["channelId"]))
    await assert_can_send(channel)

    # when: midnight today in the server timezone.
    when = now_in(settings["timezone"]).replace(hour=0, minute=0, second=0, microsecond=0)
    holidays = (await fetch_holidays(when))["holidays"]
    if not holidays:
        raise UserError(f"None of the holiday sites list a confirmed observance for {when.date().isoformat()}.")

    await send_text(channel, format_day_list(holidays, pick_random_index(len(holidays))))
    return when.date().isoformat()


# Send the holiday text, splitting it when it would pass Discord's 2000-character limit.
async def send_text(channel, text):
    if channel is None or not hasattr(channel, "send"):
        raise UserError("I can only post this inside a server channel.")
    await assert_can_send(channel)
    for chunk in chunk_message(text):
        await channel.send(chunk)


# Stop if the bot cannot view the channel or send messages there.
async def assert_can_send(channel):
    # guild: the server that owns the channel. me: this bot's member in that server.
    guild = getattr(channel, "guild", None)
    mention = getattr(channel, "mention", str(channel))
    if guild is None or not hasattr(channel, "permissions_for"):
        raise UserError("I can only post this inside a server channel.")
    me = guild.me
    if me is None:
        state_user = getattr(getattr(channel, "_state", None), "user", None)
        if state_user is None:
            raise UserError(f"I need permission to view and send messages in {mention}.")
        me = await guild.fetch_member(state_user.id)
    # perms: what this bot is allowed to do in the channel.
    perms = channel.permissions_for(me)
    if not perms.view_channel or not perms.send_messages:
        raise UserError(f"I need permission to view and send messages in {mention}.")


# Load the confirmed holidays for an ISO date key such as 2026-12-06.
async def holidays_for_key(key, zone):
    when = parse_when(key, zone)
    if when is None:
        return None
    return (await fetch_holidays(when))["holidays"]


# Return the timezone saved for this server, or America/New_York when none is saved.
async def guild_zone(guild_id):
    # settings: the row in data/guilds.json for this server, or None.
    settings = await get_guild(guild_id)
    timezone = (settings or {}).get("timezone")
    if timezone and is_valid_zone(timezone):
        return timezone
    return DEFAULT_TIMEZONE


# Build one page of the private holiday menu.
def picker_view(key, holidays, page):
    # start: the first holiday index on this page. chunk: the holidays shown on it.
    start = page * PAGE_SIZE
    chunk = holidays[start : start + PAGE_SIZE]
    # pages: total menus needed for this day.
    pages = math.ceil(len(holidays) / PAGE_SIZE)
    placeholder = f"Pick a day to feature ({page + 1}/{pages})" if pages > 1 else "Pick a day to feature"

    options = []
    for offset, holiday in enumerate(chunk):
        option = discord.SelectOption(label=clip(holiday["label"], 100), value=str(start + offset))
        if holiday.get("category"):
            option.description = clip(holiday["category"], 100)
        options.append(option)

    view = discord.ui.View(timeout=900)
    select = discord.ui.Select(custom_id=f"daysel:{key}:{page}", placeholder=placeholder, options=options)
    select.callback = handle_select
    view.add_item(select)

    if pages > 1:
        previous = discord.ui.Button(
            custom_id=f"daypage:{key}:{page - 1}",
            label="Previous",
            style=discord.ButtonStyle.secondary,
            disabled=page <= 0,
        )
        nxt = discord.ui.Button(
            custom_id=f"daypage:{key}:{page + 1}",
            label="Next",
            style=discord.ButtonStyle.secondary,
            disabled=page >= pages - 1,
        )
        previous.callback = handle_button
        nxt.callback = handle_button
        view.add_item(previous)
        view.add_item(nxt)
    return view


# Read a menu id such as daysel:2026-12-06:0 into the date and page.
def parse_custom_id(custom_id, prefix):
    # parts: prefix, ISO date, and page number.
    parts = custom_id.split(":")
    if len(parts) < 2 or parts[0] != prefix or not parts[1]:
        return None
    page = 0
    if len(parts) > 2:
        try:
            page = int(parts[2])
        except ValueError:
            page = 0
    return {"dateKey": parts[1], "page": page}


# Describe whether automatic posts are on, and where and when they go.
async def status_text(guild):
    settings = await get_guild(guild.id)
    timezone = (settings or {}).get("timezone")
    zone = timezone if timezone and is_valid_zone(timezone) else DEFAULT_TIMEZONE
    if not settings or not settings.get("enabled"):
        return f"Automatic posts are off. `/wdit today` uses **{zone}**."

    # channel: the saved channel if it is still visible. where: how it is named in the reply.
    channel = guild.get_channel(int(settings["channelId"])) if settings.get("channelId") else None
    where = channel.mention if channel is not None else "a channel I can no longer see"
    last = f" Last post: {settings['lastPostedDate']}." if settings.get("lastPostedDate") else ""
    return (
        f"Automatic posts are on. Every day at **{pad(settings['hour'])}:{pad(settings['minute'])}** "
        f"({settings['timezone']}) in {where}.{last}"
    )


# Shorten a menu label to Discord's character limit.
def clip(text, limit):
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1]}…"


# Turn 9 into 09 so times read as 09:05.
def pad(value):
    return f"{int(value):02d}"


# Load .env and log in. This is what python -m wdit runs.
def main():
    load_dotenv(ROOT / ".env")
    # token: the bot password. client_id: the application id used in the invite link.
    token = os.getenv("DISCORD_TOKEN", "").strip()
    client_id = os.getenv("DISCORD_CLIENT_ID", "").strip()
    if not token or not client_id:
        print("Set DISCORD_TOKEN and DISCORD_CLIENT_ID in a .env file. See .env.example.")
        raise SystemExit(1)

    # client_id is the application id used in the invite link. Login uses the token.
    _ = client_id
    WditClient().run(token, log_handler=None)
