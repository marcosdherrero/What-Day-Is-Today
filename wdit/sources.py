import re

from bs4 import BeautifulSoup, Tag

from wdit.textfmt import clean_name

# Three-letter month names from Days of the Year date pills, mapped to month numbers.
MONTH_NUMBERS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


# Read the holiday table on a Holidays Calendar day page.
def parse_calendar_html(html):
    # soup: the parsed page. holidays: one row per holiday link.
    soup = BeautifulSoup(html, "html.parser")
    holidays = []
    for index, row in enumerate(soup.select("table.wphc-table tbody tr")):
        link = row.select_one("a.holiday-name-link")
        if link is None:
            continue
        name = clean_name(link.get_text())
        if not name:
            continue

        # countries: single-country links. multi: true when the row says several countries.
        countries = []
        multi = False
        # Country links contain /countries/. "Multiple Countries" is not a single country.
        for anchor in row.select("td.wphc-tbl-cat a"):
            label = clean_name(anchor.get_text())
            href = anchor.get("href") or ""
            if re.search(r"multiple countries", label, re.I):
                multi = True
                continue
            if "/countries/" in href and label:
                countries.append(label)

        holidays.append(
            {
                "name": name,
                "countries": countries,
                "multi": multi,
                "source": "holidayscalendar",
                "index": index,
                "url": link.get("href") or "",
            }
        )
    return _dedupe(holidays)


# Read holiday titles from a National Today day page. That page does not list a country.
def parse_national_today_html(html):
    soup = BeautifulSoup(html, "html.parser")
    # holidays: titles in the order the cards appear.
    holidays = []
    for index, element in enumerate(soup.select("h3.card-holiday-title")):
        name = clean_name(element.get_text())
        if not name:
            continue
        holidays.append(
            {"name": name, "countries": [], "multi": False, "source": "nationaltoday", "index": index}
        )
    return _dedupe(holidays)


# Read the daily list on Holidays and Observances, and stop before the weekly list.
def parse_observances_html(html):
    soup = BeautifulSoup(html, "html.parser")
    # start: the paragraph that introduces the daily holidays.
    start = None
    for paragraph in soup.find_all("p"):
        if re.search(r"Daily Holidays that fall", paragraph.get_text(), re.I):
            start = paragraph
            break
    if start is None:
        return []

    holidays = []
    index = 0
    node = start.next_sibling
    while node is not None:
        if isinstance(node, Tag):
            text = re.sub(r"\s+", " ", node.get_text()).strip()
            if re.search(r"Weekly Holidays|Monthly Holidays", text, re.I):
                break
            for item in node.find_all("li"):
                name = clean_name(item.get_text())
                if not name:
                    continue
                holidays.append(
                    {"name": name, "countries": [], "multi": False, "source": "observances", "index": index}
                )
                index += 1
        node = node.next_sibling
    return _dedupe(holidays)


# Read Days of the Year cards whose date pill covers the requested day.
def parse_days_of_the_year_html(html, month, day):
    soup = BeautifulSoup(html, "html.parser")
    holidays = []
    for index, article in enumerate(soup.select("article.card")):
        heading = _section_heading(article)
        # Trending and month-long cards are not the day's list.
        if re.search(r"trending|month-long|famous birthday|site map", heading, re.I):
            continue
        # A range such as December 4–6 counts when it covers the requested day.
        if not _covers_date(article, month, day):
            continue

        title = article.select_one(".card__title")
        name = clean_name(title.get_text()) if title else ""
        if not name:
            continue

        # countries: named countries on the card. multi: true when the card overflows or says International.
        countries = []
        multi = bool(article.select_one(".card__country-overflow"))
        for element in article.select(".card__country"):
            country = clean_name(element.get_text())
            if not country:
                continue
            if re.fullmatch(r"international", country, re.I):
                multi = True
                continue
            countries.append(country)
        if len(countries) > 1:
            multi = True

        holidays.append(
            {
                "name": name,
                "countries": countries,
                "multi": multi,
                "source": "daysoftheyear",
                "index": index,
            }
        )
    return _dedupe(holidays)


# True when the card's date pills include the requested month and day.
def _covers_date(card, month, day):
    # day_pills: day text such as "6" or "4–6". month_pills: month numbers beside them.
    day_pills = [
        re.sub(r"\s+", "", element.get_text()).strip() for element in card.select(".date-pill__day")
    ]
    month_pills = []
    for element in card.select(".date-pill__month"):
        number = MONTH_NUMBERS.get(element.get_text().strip().lower())
        if number:
            month_pills.append(number)

    if not day_pills or not month_pills:
        return False

    if len(day_pills) == 1:
        bounds = [int(part) if part.isdigit() else 0 for part in re.split(r"[–—-]", day_pills[0])]
        if month_pills[0] != month or any(value == 0 for value in bounds):
            return False
        if len(bounds) == 1:
            return bounds[0] == day
        return bounds[0] <= day <= bounds[1]

    start_parts = re.split(r"[–—-]", day_pills[0])
    end_parts = re.split(r"[–—-]", day_pills[1])
    start_day = int(start_parts[0]) if start_parts[0].isdigit() else 0
    end_day = int(end_parts[-1]) if end_parts[-1].isdigit() else 0
    start_month = month_pills[0]
    end_month = month_pills[1] if len(month_pills) > 1 else month_pills[0]
    if not start_day or not end_day:
        return False
    return _in_wrapped_range(month, day, start_month, start_day, end_month, end_day)


# True when a date falls inside a range, including a range that crosses New Year.
def _in_wrapped_range(month, day, start_month, start_day, end_month, end_day):
    start = start_month * 100 + start_day
    end = end_month * 100 + end_day
    current = month * 100 + day
    if start <= end:
        return start <= current <= end
    return current >= start or current <= end


# Return the heading of the section that contains this card.
def _section_heading(card):
    section = card.find_parent("section")
    if section is None:
        return ""
    heading = section.find("h2")
    if heading is None:
        return ""
    return re.sub(r"\s+", " ", heading.get_text()).strip()


# Drop a repeated name from one site, keeping the first copy.
def _dedupe(holidays):
    # seen: names already kept. unique: the list that is returned.
    seen = set()
    unique = []
    for holiday in holidays:
        key = f"{holiday['name'].lower()}|{','.join(holiday.get('countries') or [])}|{holiday['multi']}"
        if key in seen:
            continue
        seen.add(key)
        unique.append(holiday)
    return unique
