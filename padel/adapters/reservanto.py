"""Reservanto's anonymous calendar (Padelmanie Chodov).

The booking page renders a grid with one row per court and one 30-minute cell
per time.  A ``clickable`` cell has a public price and can be reserved; a
``booked`` cell says ``Obsazeno``.  Plain ``empty`` cells are outside the
bookable schedule or already in the past, so they are deliberately omitted
from capacity rather than counted as booked.
"""

from __future__ import annotations

from datetime import date

from bs4 import BeautifulSoup

from ..core import BOOKED, FREE, CourtDay, Day, Venue, now_local
from .chromium import render

MIN_BOOKABLE_MINUTES = 60


def _exclude_short_free_runs(cells: dict[str, str]) -> None:
    """An isolated half hour cannot be sold when the venue's minimum is 60 min."""
    keys = sorted(cells)
    i = 0
    while i < len(keys):
        if cells[keys[i]] != FREE:
            i += 1
            continue
        start = i
        while i < len(keys) and cells[keys[i]] == FREE:
            i += 1
        if (i - start) * 30 < MIN_BOOKABLE_MINUTES:
            for key in keys[start:i]:
                cells[key] = BOOKED


def fetch(venue: Venue, day: date) -> Day:
    # Reservanto's public calendar defaults to today.  The scraper only needs
    # a live snapshot, and must not infer another date from a session-bound UI.
    if day != now_local().date():
        return {}

    soup = BeautifulSoup(render(venue.params["url"]), "html.parser")
    headers = soup.select("table.calendar-header")
    grids = soup.select("table.calendar-table")
    if not headers or len(headers) != len(grids):
        raise RuntimeError("Reservanto calendar structure changed")

    courts: Day = {}
    for header, grid in zip(headers, grids):
        names = [x.get_text(" ", strip=True) for x in header.select("th span[data-bind*='name']")]
        body = grid.find("tbody") or grid
        rows = body.find_all("tr", recursive=False)
        if not rows:
            continue
        times = [x.get_text(" ", strip=True) for x in rows[0].select("td.time")]
        availability_rows = rows[1:]
        if not names or not times or len(availability_rows) != len(names):
            raise RuntimeError("unexpected Reservanto court rows")

        for number, (name, row) in enumerate(zip(names, availability_rows), 1):
            cells: dict[str, str] = {}
            slots = row.find_all("td", recursive=False)
            if len(slots) != len(times):
                raise RuntimeError(f"unexpected Reservanto slots for {name}")
            for slot, time in zip(slots, times):
                classes = slot.get("class", [])
                if "booked" in classes:
                    cells[time] = BOOKED
                elif "clickable" in classes:
                    cells[time] = FREE
            _exclude_short_free_runs(cells)
            if cells:
                courts[str(number)] = CourtDay(name, cells)
    return courts
