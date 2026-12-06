import re

from wdit.countries import extract_countries_from_name, name_includes_country, unique_countries
from wdit.textfmt import clean_name

# Site order for the finished list: National Today, Days of the Year, Holidays Calendar, Observances.
SOURCE_RANK = {
    "nationaltoday": 0,
    "daysoftheyear": 1,
    "holidayscalendar": 2,
    "observances": 3,
}


# Keep a holiday only when enough sites listed the same name.
def confirm_holidays(records, min_sources=2):
    # annotated: each site row with a cleaned name and a core used for matching.
    annotated = []
    for index, record in enumerate(records):
        item = _annotate(record, index)
        if item["core"]:
            annotated.append(item)

    # buckets: groups of rows that name the same holiday.
    buckets = []
    for record in annotated:
        bucket = next((group for group in buckets if any(_names_match(record, other) for other in group)), None)
        if bucket is not None:
            bucket.append(record)
        else:
            buckets.append([record])

    # confirmed: groups that passed the source count, turned into display holidays.
    confirmed = []
    for bucket in buckets:
        for group in _split_by_country(bucket):
            sources = {record["source"] for record in group}
            if len(sources) < min_sources:
                continue
            confirmed.append(_to_holiday(group))

    confirmed.sort(key=lambda holiday: holiday["order"])
    return confirmed


# Clean one site row and pull any country out of the holiday name.
def _annotate(record, index):
    # name: the holiday title. extracted: countries found inside that title.
    name = clean_name(record["name"])
    extracted = extract_countries_from_name(name)
    countries = unique_countries([*(record.get("countries") or []), *extracted["countries"]])
    core_name = extracted["rest"] if extracted["countries"] else name
    # core: the name with country, "day", and "national" removed, used to match sites.
    core = _normalize_core(core_name) or _normalize_core(name)
    multi = bool(record.get("multi")) or len(countries) > 1
    return {
        **record,
        "name": name,
        "countries": countries if multi else countries[:1],
        "multi": multi,
        "core": core,
        "index": index,
    }


# Keep Independence Day (Finland) separate from Independence Day (Spain).
def _split_by_country(bucket):
    # by_country: rows that name exactly one country. loose: rows that name none or several.
    by_country = {}
    loose = []
    for record in bucket:
        if record["multi"] or len(record["countries"]) != 1:
            loose.append(record)
            continue
        country = record["countries"][0]
        by_country.setdefault(country, []).append(record)

    if len(by_country) <= 1:
        return [bucket]

    # Finland and Spain can both have an Independence Day. Those stay separate.
    groups = list(by_country.values())
    if loose:
        groups.append(loose)
    return groups


# Turn one matched group into the name, label, and sort order shown in Discord.
def _to_holiday(group):
    # countries: every country named by the sites in this group.
    countries = unique_countries([country for record in group for country in record["countries"]])
    multi = any(record["multi"] for record in group) or len(countries) > 1
    # country: the single country, or blank when the holiday is shared.
    country = countries[0] if not multi and len(countries) == 1 else ""
    # name: the title this group will display.
    name = _choose_name(group, country)
    # Add the country once. Skip it when the chosen name already contains that country.
    # label: the name plus "(Finland)" when exactly one country is not already in the name.
    label = f"{name} ({country})" if country and not name_includes_country(name, country) else name
    # order: earlier sites, then earlier rows on that site.
    order = min((SOURCE_RANK.get(record["source"], 9) * 1000) + record["index"] for record in group)
    return {
        "name": name,
        "label": label,
        "category": country or ("Several countries" if multi else ""),
        "countries": countries,
        "sources": list(dict.fromkeys(record["source"] for record in group)),
        "order": order,
    }


# Pick the highest-scoring title from the sites that listed this holiday.
def _choose_name(group, country):
    ranked = sorted(group, key=lambda record: _score_name(record["name"], country), reverse=True)
    return ranked[0]["name"]


# Score a title. Prefer "National …" and avoid possessives, roman numerals, and a repeated country.
def _score_name(name, country):
    # score: higher wins. Length is a small tie-break so a longer clear name can win.
    score = 0
    if re.match(r"^(national|international|world)\b", name, re.I):
        score += 5
    if country and name_includes_country(name, country):
        score -= 3
    if re.search(r"'s?\s+day\b", name, re.I):
        score -= 1
    if re.search(r"\s+(?:I{1,3}|IV|VI{0,3}|IX)$", name, re.I):
        score -= 2
    score += min(len(name), 80) / 100
    return score


# True when two cleaned names are the same holiday.
def _names_match(left, right):
    if not left["core"] or not right["core"]:
        return False
    if left["core"] == right["core"]:
        return True
    return _token_subset(left["core"], right["core"])


# True when the shorter name's words all appear in the longer name.
def _token_subset(left, right):
    left_tokens = left.split(" ")
    right_tokens = right.split(" ")
    small, big = (left_tokens, right_tokens) if len(left_tokens) <= len(right_tokens) else (right_tokens, left_tokens)
    if not any(len(token) >= 6 for token in small):
        return False
    return all(any(_tokens_close(token, other) for other in big) for token in small)


# True when two words match, or differ by one letter once both are at least 7 letters.
def _tokens_close(left, right):
    if left == right:
        return True
    if len(left) < 7 or len(right) < 7:
        return False
    return _edit_distance(left, right) <= 1


# Fold accents and drop words that should not decide a match, such as "national" and "day".
def _normalize_core(name):
    import unicodedata

    text = unicodedata.normalize("NFD", name)
    text = "".join(char for char in text if unicodedata.category(char) != "Mn").lower()
    text = text.replace("'", "").replace("\u2019", "")
    text = re.sub(r"\b(national|international|world|global)\b", " ", text)
    text = re.sub(r"\bsaint\b", "st", text)
    text = re.sub(r"\bday\b", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Count the single-character edits needed to turn one word into the other.
def _edit_distance(left, right):
    rows = [[0] * (len(right) + 1) for _ in range(len(left) + 1)]
    for i in range(len(left) + 1):
        rows[i][0] = i
    for j in range(len(right) + 1):
        rows[0][j] = j
    for i in range(1, len(left) + 1):
        for j in range(1, len(right) + 1):
            cost = 0 if left[i - 1] == right[j - 1] else 1
            rows[i][j] = min(rows[i - 1][j] + 1, rows[i][j - 1] + 1, rows[i - 1][j - 1] + cost)
    return rows[len(left)][len(right)]
