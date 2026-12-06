import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Used until /wdit automate on saves a timezone for the server.
DEFAULT_TIMEZONE = "America/New_York"

# Zones offered in the timezone box. A typed IANA name can still be accepted.

TIMEZONE_CHOICES = [
    "America/New_York",
    "America/Chicago",
    "America/Denver",
    "America/Phoenix",
    "America/Los_Angeles",
    "America/Anchorage",
    "Pacific/Honolulu",
    "America/Puerto_Rico",
    "America/Toronto",
    "America/Vancouver",
    "America/Sao_Paulo",
    "Europe/London",
    "Europe/Dublin",
    "Europe/Paris",
    "Europe/Berlin",
    "Europe/Madrid",
    "Europe/Rome",
    "Europe/Amsterdam",
    "Europe/Stockholm",
    "Europe/Athens",
    "Europe/Helsinki",
    "Africa/Cairo",
    "Africa/Johannesburg",
    "Asia/Dubai",
    "Asia/Kolkata",
    "Asia/Bangkok",
    "Asia/Singapore",
    "Asia/Hong_Kong",
    "Asia/Tokyo",
    "Asia/Seoul",
    "Australia/Perth",
    "Australia/Sydney",
    "Pacific/Auckland",
    "UTC",
]


# True when Python recognizes the timezone name.
def is_valid_zone(zone):
    if not zone or not str(zone).strip():
        return False
    try:
        ZoneInfo(str(zone).strip())
    except ZoneInfoNotFoundError:
        return False
    except ValueError:
        return False
    return True


# Current date and time in the given timezone.
def now_in(zone):
    return datetime.now(ZoneInfo(zone))


# Turn a blank, YYYY-MM-DD, or MM-DD into midnight on that date. Return None when it is not a real date.
def parse_when(value, zone):
    # Blank means today in the server timezone. A month-day uses the current year.
    if value is None or not str(value).strip():
        return now_in(zone).replace(hour=0, minute=0, second=0, microsecond=0)

    # text: the date the user typed.
    text = str(value).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        try:
            year, month, day = (int(part) for part in text.split("-"))
            return datetime(year, month, day, tzinfo=ZoneInfo(zone))
        except ValueError:
            return None

    month_day = re.fullmatch(r"(\d{1,2})-(\d{1,2})", text)
    if month_day:
        try:
            return datetime(
                now_in(zone).year,
                int(month_day.group(1)),
                int(month_day.group(2)),
                tzinfo=ZoneInfo(zone),
            )
        except ValueError:
            return None
    return None


# Read 09:05. A time without a leading zero, such as 9:05, is rejected.
def parse_clock(value):
    # match: the hour and minute groups, or None.
    match = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", str(value).strip())
    if not match:
        return None
    return {"hour": int(match.group(1)), "minute": int(match.group(2))}


# True when local time is at or after the scheduled clock, and still inside the next two hours.
def is_due(now, hour, minute, last_posted_date):
    # scheduled: today's clock. today: the ISO date already posted, if any.
    scheduled = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    today = now.date().isoformat()
    if last_posted_date == today:
        return False
    if now < scheduled:
        return False
    # Still due for two hours after the clock, so a late start can post once.
    return now < scheduled + timedelta(hours=2)
