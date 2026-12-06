from discord.ext import tasks

from wdit.store import list_guilds, update_guild
from wdit.when import is_due, is_valid_zone, now_in

# Server ids whose daily post is running, so the 30-second loop does not start a second one.
_posting = set()


@tasks.loop(seconds=30)
# Check every 30 seconds whether a server's daily post is due.
async def scheduler_loop(client):
    try:
        await run_due_posts(client)
    except Exception as error:
        print("scheduler", error)


# Post for each server whose clock has passed and that has not posted today.
async def run_due_posts(client):
    from wdit.bot import post_automatic

    for settings in await list_guilds():
        guild_id = str(settings.get("guildId"))
        if not settings.get("enabled") or not settings.get("channelId") or not is_valid_zone(settings.get("timezone")):
            continue
        if guild_id in _posting:
            continue  # This server's post is already in progress.

        # now: the current time in that server's timezone.
        now = now_in(settings["timezone"])
        if not is_due(now, int(settings["hour"]), int(settings["minute"]), settings.get("lastPostedDate")):
            continue

        _posting.add(guild_id)
        try:
            posted_date = await post_automatic(client, settings)
            await update_guild(guild_id, {"lastPostedDate": posted_date})  # Blocks a second post today.
            print(f"Posted {posted_date} in guild {guild_id}")
        except Exception as error:
            print(f"Autopost failed for guild {guild_id}:", error)
        finally:
            _posting.discard(guild_id)
