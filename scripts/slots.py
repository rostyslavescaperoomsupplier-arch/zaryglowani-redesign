"""Pobiera wolne i zajęte godziny z kalendarza na zaryglowani.erstech.eu.

Zapisuje JSON: {"updated": ISO, "days": {"YYYY-MM-DD": {"1": [["17:00", 1], ...]}}}
1 = wolne (link do rezerwacji), 0 = niedostępne.
"""
import datetime as dt
import json
import sys
import urllib.request
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

SITE = "https://zaryglowani.erstech.eu"
ROOMS = {"1": "ucieczka-z-konwoju", "2": "zasypany-tunel"}
UA = {"User-Agent": "zaryglowani-static-site/1.0"}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def month_slots(room_id, slug, ym):
    html = fetch(f"{SITE}/pokoje/{slug}/?ers_month={ym}")
    soup = BeautifulSoup(html, "html.parser")
    out = {}
    for widget in soup.select(".ers-booking-widget"):
        if not widget.select_one("table.ers-cal-table--month"):
            continue
        for td in widget.select("table.ers-cal-table--month td"):
            num = td.select_one(".ers-cal-daynum")
            if not num:
                continue
            date = f"{ym}-{int(num.get_text(strip=True)):02d}"
            times = []
            for s in td.select(".ers-slot"):
                t = s.get_text(strip=True)
                free = s.name == "a" and "ers-slot--off" not in (s.get("class") or [])
                times.append([t, 1 if free else 0])
            if times:
                out[date] = times
        break
    return out


def main(path):
    now = dt.datetime.now(ZoneInfo("Europe/Warsaw"))
    first = now.date().replace(day=1)
    nxt = (first + dt.timedelta(days=32)).replace(day=1)
    days = {}
    for ym in (first.strftime("%Y-%m"), nxt.strftime("%Y-%m")):
        for rid, slug in ROOMS.items():
            for date, times in month_slots(rid, slug, ym).items():
                days.setdefault(date, {})[rid] = times
    if not days:
        raise SystemExit("Brak danych z kalendarza, nie nadpisuję pliku")
    data = {"updated": now.isoformat(timespec="minutes"), "days": dict(sorted(days.items()))}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{path}: {len(days)} dni, aktualizacja {data['updated']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "slots.json")
