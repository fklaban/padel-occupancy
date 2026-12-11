"""TJ Spoje's own booking site (Padel Club Spoje).

`/api/sports/<sport>/availability` is what the public booking page calls. It
returns one row per slot with an
`occupied` flag for every court. Slots that already started read as occupied
whether or not anyone booked them, so they are left out (`shows_past=False`).
"""

from __future__ import annotations

from datetime import date

from ..core import BOOKED, CELL, FREE, CourtDay, Day, Venue, describe, hhmm, minutes, session

URL = "https://tjspoje.cz/api/sports/{sport}/availability"


def fetch(venue: Venue, day: date) -> Day:
    r = session().get(
        URL.format(sport=venue.params["sport"]),
        params={"date": day.isoformat()},
        headers={"Accept": "application/json"},
        timeout=30,
    )
    try:
        data = r.json()
        courts: Day = {str(c["id"]): CourtDay(c["name"], {}) for c in data["courts"]}
    except (ValueError, KeyError):
        raise RuntimeError(f"unexpected tjspoje response: {describe(r)}") from None

    for row in data["rows"]:
        start = minutes(row["time"])
        for cell in row["cells"]:
            if cell["past"]:
                continue
            for m in range(start, start + data["slotMinutes"], CELL):
                courts[str(cell["courtId"])].cells[hhmm(m)] = BOOKED if cell["occupied"] else FREE
    return courts
