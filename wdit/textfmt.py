import random
import re

# Curly apostrophes that should become a plain '.
APOSTROPHES = re.compile("[\u2018\u2019\u2032]")


# Collapse extra spaces and turn curly apostrophes into '.
def clean_name(name):
    return APOSTROPHES.sub("'", re.sub(r"\s+", " ", name)).strip()


# When the same name appears twice, append the location so the list can tell them apart.
def with_distinct_names(holidays):
    # counts: how many times each name appears.
    counts = {}
    for holiday in holidays:
        counts[holiday["name"]] = counts.get(holiday["name"], 0) + 1

    labeled = []
    for holiday in holidays:
        duplicate = counts[holiday["name"]] > 1
        category = holiday.get("category") or ""
        label = f"{holiday['name']} ({category})" if duplicate and category else holiday["name"]
        labeled.append({**holiday, "label": label})
    return labeled


# Format a date as "December 6, 2026" without a platform-specific day code.
def holiday_date_label(when):
    return f"{when.strftime('%B')} {when.day}, {when.year}"


# A chosen date lists every observance under one heading.
def format_date_list(holidays, date_label):
    if not holidays:
        raise ValueError("Cannot format an empty holiday list.")
    lines = [f"The Holidays for {date_label} are", *[holiday["label"] for holiday in holidays]]
    return "\n".join(lines)


# Put one holiday on the "Happy …!" line and list the rest under "It's also".
def format_day_list(holidays, featured_index):
    if not holidays:
        raise ValueError("Cannot format an empty holiday list.")
    if featured_index < 0 or featured_index >= len(holidays):
        raise ValueError("Featured holiday is out of range.")

    # featured: the greeting. rest: every other holiday, still in site order.
    featured = holidays[featured_index]
    rest = [holiday for index, holiday in enumerate(holidays) if index != featured_index]
    # The chosen holiday is the greeting. Everything else is listed under "It's also".
    lines = [f"Happy {featured['label']}!"]
    if rest:
        lines.extend(["", "It's also", *[holiday["label"] for holiday in rest]])
    return "\n".join(lines)


# Pick which holiday the automatic post features.
def pick_random_index(length):
    if length < 1:
        raise ValueError("Cannot pick from an empty holiday list.")
    return random.randrange(length)


# Split a long post on line breaks so each Discord message stays within 2000 characters.
def chunk_message(text, limit=2000):
    if len(text) <= limit:
        return [text]

    # chunks: finished messages. current: the message being filled.
    chunks = []
    current = ""
    for line in text.split("\n"):
        piece = line[:limit] if len(line) > limit else line
        nxt = f"{current}\n{piece}" if current else piece
        if len(nxt) > limit:
            if current:
                chunks.append(current)
            current = piece
        else:
            current = nxt
    if current:
        chunks.append(current)
    return chunks
