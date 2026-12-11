"""iSportSystem — public JSON endpoint `/api/get-times.php`.

The endpoint returns, for one sport and day, every lane (court)
with a map of 30-minute UNIX timestamps -> 0 (free) / 1 (taken). Only
opening hours are listed, and `event_info` labels taken half hours
("Obsazeno", or a closure such as "Zavřeno"/"Údržba kurtů"). Past half hours
read as free, so past cells are never overwritten (`shows_past=False`).

A venue names its sport by id (`sport`), or by the text of its booking-page
tab (`sport_tab`) when the id isn't known yet. No matching tab means no courts.
"""

from __future__ import annotations

from datetime import date, datetime

from bs4 import BeautifulSoup

from ..core import BOOKED, FREE, TZ, CourtDay, Day, Venue, describe, hhmm, session

# Labels on taken half hours that mean "closed", not "booked".
CLOSED = ("zavřeno", "uzavřeno", "údržba", "mimo provoz", "closed")


def _tab_ids(host: str, label: str) -> list[str]:
    r = session().get(f"https://{host}.isportsystem.cz/", timeout=30)
    tabs = BeautifulSoup(r.text, "html.parser").select("a[id_sport]")
    if not tabs:
        raise RuntimeError(f"no sport tabs on iSportSystem page: {describe(r)}")
    return [a["id_sport"] for a in tabs if label.lower() in a.get_text(" ", strip=True).lower()]


def _lanes(host: str, sport: int | str, day: date) -> list[dict]:
    r = session().get(
        f"https://{host}.isportsystem.cz/api/get-times.php",
        params={"date": day.strftime("%Y%m%d"), "id_sport": sport},
        headers={"Accept": "application/json"},
        timeout=30,
    )
    try:
        return r.json()
    except ValueError:
        raise RuntimeError(f"iSportSystem API did not return JSON: {describe(r)}") from None


def fetch(venue: Venue, day: date) -> Day:
    p = venue.params
    sports = _tab_ids(p["host"], p["sport_tab"]) if "sport_tab" in p else [p["sport"]]
    lanes = [lane for sport in sports for lane in _lanes(p["host"], sport, day)]
    exclude = [x.lower() for x in p.get("exclude", [])]
    courts: Day = {}
    for lane in lanes:
        name = lane["lane_name"]
        if any(x in name.lower() for x in exclude):
            continue
        labels = lane.get("event_info") or {}
        cells = {}
        for ts, taken in lane["times"].items():
            t = datetime.fromtimestamp(int(ts), TZ)
            if t.date() != day:
                continue
            if int(taken) and any(w in labels.get(ts, "").lower() for w in CLOSED):
                continue  # maintenance / closure: not sellable, so not part of capacity
            cells[hhmm(t.hour * 60 + t.minute)] = BOOKED if int(taken) else FREE
        if cells:
            courts[str(lane["lane_id"])] = CourtDay(name, cells)
    return courts
