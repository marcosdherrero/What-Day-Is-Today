# Checks the date, merge, and message rules without Discord or the holiday sites.
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from wdit.holidays import holiday_page_url, parse_holiday_html
from wdit.merge import confirm_holidays
from wdit.sources import parse_days_of_the_year_html, parse_national_today_html, parse_observances_html
from wdit.textfmt import chunk_message, format_date_list, format_day_list, holiday_date_label, with_distinct_names
from wdit.when import is_due, parse_clock, parse_when

SAMPLE_HTML = """
<table class="wphc-table holiday-table-grid-4col">
  <tbody>
    <tr>
      <td class="wphc-tbl-name"><a class="holiday-name-link" href="https://www.holidayscalendar.com/event/miners-day/">Miners&#8217; Day</a></td>
      <td class="wphc-tbl-cat"><a href="/topics/work-occupation/">Work &amp; Occupation</a></td>
    </tr>
    <tr>
      <td class="wphc-tbl-name"><a class="holiday-name-link" href="https://www.holidayscalendar.com/event/st-nicholas-day/">St. Nicholas&#039; Day</a></td>
      <td class="wphc-tbl-cat"><a href="#">Multiple Countries</a></td>
    </tr>
    <tr>
      <td class="wphc-tbl-name"><a class="holiday-name-link" href="https://www.holidayscalendar.com/event/independence-day-in-finland/">Independence Day</a></td>
      <td class="wphc-tbl-cat"><a href="/countries/finland/">Finland</a></td>
    </tr>
    <tr>
      <td class="wphc-tbl-name"><a class="holiday-name-link" href="https://www.holidayscalendar.com/event/independence-day/">Independence Day</a></td>
      <td class="wphc-tbl-cat"><a href="/countries/spain/">Spain</a></td>
    </tr>
  </tbody>
</table>
"""

holidays = parse_holiday_html(SAMPLE_HTML)
assert len(holidays) == 4
assert holidays[0]["label"] == "Miners' Day"
assert holidays[1]["label"] == "St. Nicholas' Day"
assert holidays[2]["label"] == "Independence Day (Finland)"
assert holidays[3]["label"] == "Independence Day (Spain)"

assert format_day_list(holidays, 0) == "\n".join(
    [
        "Happy Miners' Day!",
        "",
        "It's also",
        "St. Nicholas' Day",
        "Independence Day (Finland)",
        "Independence Day (Spain)",
    ]
)
assert format_day_list([{"label": "Only Day"}], 0) == "Happy Only Day!"
assert format_date_list(holidays, "December 6, 2026") == "\n".join(
    [
        "The Holidays for December 6, 2026 are",
        "Miners' Day",
        "St. Nicholas' Day",
        "Independence Day (Finland)",
        "Independence Day (Spain)",
    ]
)

zone = "America/New_York"
when = datetime(2026, 12, 6, tzinfo=ZoneInfo(zone))
assert holiday_date_label(when) == "December 6, 2026"
assert chunk_message("ab\ncd\nef", 2) == ["ab", "cd", "ef"]

today = datetime.now(ZoneInfo(zone)).year
assert holiday_page_url(datetime(today, 12, 6, tzinfo=ZoneInfo(zone))) == "https://www.holidayscalendar.com/day/december-6/"
assert (
    holiday_page_url(datetime(today + 1, 12, 6, tzinfo=ZoneInfo(zone)))
    == f"https://www.holidayscalendar.com/day/december-6-{today + 1}/"
)

assert parse_clock("09:05") == {"hour": 9, "minute": 5}
assert parse_clock("9:05") is None
assert parse_when("2026-12-06", zone).date().isoformat() == "2026-12-06"  # type: ignore[union-attr]
assert parse_when("12-6", zone).date().isoformat() == f"{today}-12-06"  # type: ignore[union-attr]

morning = datetime(2026, 12, 6, 9, 0, tzinfo=ZoneInfo(zone))
assert is_due(morning, 9, 0, None) is True
assert is_due(morning - timedelta(minutes=1), 9, 0, None) is False
assert is_due(morning, 9, 0, "2026-12-06") is False
assert is_due(morning + timedelta(hours=2), 9, 0, None) is False

named = with_distinct_names(
    [
        {"name": "Candle Day", "category": "Lifestyle"},
        {"name": "Mitten Tree Day", "category": "Lifestyle"},
    ]
)
assert named[0]["label"] == "Candle Day"

confirmed = confirm_holidays(
    [
        {"name": "Miners' Day", "countries": [], "source": "holidayscalendar", "index": 0},
        {"name": "National Miners' Day", "countries": ["United States"], "source": "daysoftheyear", "index": 0},
        {"name": "National Miners Day", "countries": [], "source": "nationaltoday", "index": 1},
        {"name": "Independence Day", "countries": ["Finland"], "source": "holidayscalendar", "index": 1},
        {"name": "Finland Independence Day", "countries": [], "source": "nationaltoday", "index": 2},
        {"name": "Independence Day", "countries": ["Spain"], "source": "holidayscalendar", "index": 3},
        {"name": "St. Nicholas Day", "countries": [], "multi": True, "source": "holidayscalendar", "index": 4},
        {"name": "St Nicholas Day", "countries": ["Austria", "Canada"], "multi": True, "source": "daysoftheyear", "index": 1},
        {"name": "Crate Day", "countries": ["New Zealand"], "source": "nationaltoday", "index": 5},
        {"name": "Constitution Day", "countries": ["Spain"], "source": "holidayscalendar", "index": 6},
        {"name": "Día de la Constitución", "countries": [], "source": "nationaltoday", "index": 6},
    ]
)
assert [holiday["label"] for holiday in confirmed] == [
    "National Miners Day (United States)",
    "Independence Day (Finland)",
    "Día de la Constitución (Spain)",
    "St. Nicholas Day",
]
assert next(holiday for holiday in confirmed if holiday["name"] == "St. Nicholas Day")["category"] == "Several countries"
assert (
    confirm_holidays(
        [
            {"name": "Hanukkah II", "countries": ["Israel"], "source": "holidayscalendar", "index": 0},
            {"name": "Hanukkah", "countries": [], "multi": True, "source": "daysoftheyear", "index": 0},
        ]
    )[0]["label"]
    == "Hanukkah"
)

national_today = parse_national_today_html(
    """
  <h3 class="card-holiday-title">National Gazpacho Day</h3>
  <h3 class="card-holiday-title">National Gazpacho Day</h3>
"""
)
assert len(national_today) == 1

observances = parse_observances_html(
    """
  <p><b>2026 Daily Holidays that fall on December 6, include:</b></p>
  <ul><li>Miners' Day</li></ul>
  <p><b>2026 Weekly Holidays that include December 6, are:</b></p>
  <ul><li>Cookie Cutter Week</li></ul>
"""
)
assert [holiday["name"] for holiday in observances] == ["Miners' Day"]

doty = parse_days_of_the_year_html(
    """
  <section>
    <h2>National days and holidays on December 6</h2>
    <article class="card">
      <span class="date-pill__day">6</span>
      <span class="date-pill__month">DEC</span>
      <span class="card__country">Canada</span>
      <h3 class="card__title">National Day of Remembrance and Action on Violence Against Women</h3>
    </article>
  </section>
  <section>
    <h2>Trending</h2>
    <article class="card">
      <span class="date-pill__day">7</span>
      <span class="date-pill__month">DEC</span>
      <h3 class="card__title">National Pearl Harbor Remembrance Day</h3>
    </article>
  </section>
  <section>
    <h2>Other holidays on December 6</h2>
    <article class="card">
      <span class="date-pill__day">4–6</span>
      <span class="date-pill__month">DEC</span>
      <span class="card__country">Canada</span>
      <span class="card__country">United States</span>
      <h3 class="card__title">Candle Day</h3>
    </article>
  </section>
  """,
    12,
    6,
)
assert [holiday["name"] for holiday in doty] == [
    "National Day of Remembrance and Action on Violence Against Women",
    "Candle Day",
]
assert doty[1]["multi"] is True

print("selftest ok")
