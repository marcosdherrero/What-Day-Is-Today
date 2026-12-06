import asyncio
import json
import os
from pathlib import Path

# Project folder, and the file that stores each server's schedule.
ROOT = Path(__file__).resolve().parent.parent
FILE_PATH = ROOT / "data" / "guilds.json"

# One write at a time, so two commands cannot overwrite guilds.json.
_lock = asyncio.Lock()


# Load every server's settings. A missing file means no servers are saved yet.
def _read_all():
    try:
        raw = FILE_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        return {}
    return parsed


# Write the whole file through a temp file, then replace guilds.json.
def _write_all(data):
    FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    # temp_path: the new file. It replaces the real one only after the write finishes.
    temp_path = FILE_PATH.with_suffix(".json.tmp")
    temp_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(temp_path, FILE_PATH)  # Replace the real file only after the temp write finishes.


# Return one server's settings, or None when that server has none.
async def get_guild(guild_id):
    async with _lock:
        all_guilds = _read_all()
        return all_guilds.get(str(guild_id))


# Merge new fields into one server's settings and save the file.
async def update_guild(guild_id, patch):
    async with _lock:
        all_guilds = _read_all()
        # key: the server id. nxt: the old settings plus the fields being changed.
        key = str(guild_id)
        nxt = {**(all_guilds.get(key) or {}), **patch}
        all_guilds[key] = nxt
        _write_all(all_guilds)
        return nxt


# Return every saved server, with the server id included on each row.
async def list_guilds():
    async with _lock:
        all_guilds = _read_all()
        return [{"guildId": guild_id, **settings} for guild_id, settings in all_guilds.items()]
