import asyncio
from datetime import datetime

import aiohttp

from wdit.merge import confirm_holidays
from wdit.sources import (
    parse_calendar_html,
    parse_days_of_the_year_html,
    parse_national_today_html,
    parse_observances_html,
)
from wdit.textfmt import with_distinct_names

# Keep a downloaded page, and the finished holiday list, for six hours.
CACHE_SECONDS = 6 * 60 * 60
# _page_cache: raw HTML by URL. _result_cache: the confirmed list by date.
_page_cache = {}
_result_cache = {}

# Browser-style header. These sites often refuse a request that has no user agent.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

# Full month names for Holidays Calendar, National Today, and Holidays and Observances.
MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]
# Short month names used in Days of the Year URLs.
DOTY_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


# An error whose message is safe to show in Discord.
class UserError(Exception):
    def __init__(self, user_message):
        super().__init__(user_message)
        self.user_message = user_message


# Build the Holidays Calendar URL. The current year omits the year; other years include it.
def holiday_page_url(when):
    # month: lowercase name. slug: december-6, or december-6-2025 for another year.
    month = MONTHS[when.month - 1]
    current_year = datetime.now(when.tzinfo).year
    slug = f"{month}-{when.day}" if when.year == current_year else f"{month}-{when.day}-{when.year}"
    return f"https://www.holidayscalendar.com/day/{slug}/"


# Turn one Holidays Calendar page into named holidays, with a location when names collide.
def parse_holiday_html(html):
    holidays = []
    for holiday in parse_calendar_html(html):
        holidays.append({**holiday, "category": ", ".join(holiday["countries"])})
    return with_distinct_names(holidays)


# Turn a datetime into an ISO date such as 2026-12-06.
def date_key(when):
    return when.date().isoformat()


# Download the four day pages and return holidays that enough sites agree on.
async def fetch_holidays(when):
    # key: the date. cached: a previous result for that date, if it is still fresh.
    key = when.date().isoformat()
    cached = _result_cache.get(key)
    if cached and _fresh(cached["at"]):
        return cached["value"]

    # sources: one URL and parser for each site.
    sources = _source_pages(when)
    async with aiohttp.ClientSession() as session:
        # One failed site does not cancel the other three.
        settled = await asyncio.gather(
            *[_load_source(session, source) for source in sources],
            return_exceptions=True,
        )

    # records: every holiday row that parsed. successes: how many sites answered.
    records = []
    urls = []
    successes = 0
    for source, result in zip(sources, settled):
        if isinstance(result, Exception):
            print(f"Holiday source failed ({source['id']}):", result)
            continue
        successes += 1
        urls.append(source["url"])
        records.extend(result)  # type: ignore[arg-type]

    if not successes:
        raise UserError("Every holiday source failed.")

    # Two sites must agree. If only one site answered, use it so the post is not empty.
    # min_sources: two agreeing sites, or one when the other three failed.
    min_sources = 2 if successes >= 2 else 1
    # value: the source URLs plus the confirmed holiday list.
    value = {"url": "\n".join(urls), "holidays": confirm_holidays(records, min_sources)}
    _result_cache[key] = {"at": datetime.now().timestamp(), "value": value}
    return value


# Build the four day-page URLs for this date.
def _source_pages(when):
    # month_name and day fill the National Today and Observances URLs.
    month_name = MONTHS[when.month - 1]
    day = when.day
    # doty_month and doty_day fill the Days of the Year URL, such as dec/06.
    doty_month = DOTY_MONTHS[when.month - 1]
    doty_day = f"{day:02d}"
    current_year = datetime.now(when.tzinfo).year
    doty_slug = f"{doty_month}/{doty_day}" if when.year == current_year else f"{doty_month}/{doty_day}/{when.year}"
    return [
        {"id": "holidayscalendar", "url": holiday_page_url(when), "parse": parse_calendar_html},
        {
            "id": "nationaltoday",
            "url": f"https://nationaltoday.com/{month_name}-{day}/",
            "parse": parse_national_today_html,
        },
        {
            "id": "observances",
            "url": f"https://www.holidays-and-observances.com/{month_name}-{day}.html",
            "parse": parse_observances_html,
        },
        {
            "id": "daysoftheyear",
            "url": f"https://www.daysoftheyear.com/days/{doty_slug}/",
            "parse": lambda html: parse_days_of_the_year_html(html, when.month, when.day),
        },
    ]


# Download one site and run its parser.
async def _load_source(session, source):
    html = await _fetch_page(session, source["url"])
    return source["parse"](html)


# Return cached HTML, or download the page and store it.
async def _fetch_page(session, url):
    cached = _page_cache.get(url)
    if cached and _fresh(cached["at"]):
        return cached["html"]

    timeout = aiohttp.ClientTimeout(total=20)
    async with session.get(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html",
            "Accept-Language": "en-US,en;q=0.9",
        },
        timeout=timeout,
    ) as response:
        if response.status >= 400:
            raise UserError(f"{response.status} for {url}")
        html = await response.text()

    _page_cache[url] = {"at": datetime.now().timestamp(), "html": html}
    return html


# True when a cache entry is younger than six hours.
def _fresh(stored_at):
    return datetime.now().timestamp() - stored_at < CACHE_SECONDS
