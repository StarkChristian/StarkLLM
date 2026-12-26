"""German public holidays (gesetzliche Feiertage), nationwide and per Land, for § 193 BGB ("Sonntag, ein am Erklärungs-
oder Leistungsort staatlich anerkannter allgemeiner Feiertag oder ein Sonnabend" moves the last day of a period to the
next working day).

Only holidays that hold in the WHOLE Land are listed. Holidays of only some towns (Fronleichnam in parts of Saxony and
Thuringia, Mariä Himmelfahrt in Catholic towns of Bavaria, the Augsburg Friedensfest) are left out on purpose: a
missing holiday makes the shown day earlier, never later. Without a Land only the nationwide holidays count, for the
same reason.

Easter is computed with the Gregorian computus (Meeus/Jones/Butcher), the other movable days hang on it.
"""
from datetime import date, timedelta
from typing import Optional, Set

LANDS = ("BW", "BY", "BE", "BB", "HB", "HH", "HE", "MV", "NI", "NW", "RP", "SL", "SN", "ST", "SH", "TH")

# (month, day) -> Lands; None = nationwide
_FIXED = (
    (1, 1, None),                                                   # Neujahr
    (1, 6, ("BW", "BY", "ST")),                                     # Heilige Drei Könige
    (3, 8, ("BE", "MV")),                                           # Internationaler Frauentag
    (5, 1, None),                                                   # Tag der Arbeit
    (8, 15, ("SL",)),                                               # Mariä Himmelfahrt (whole Land only)
    (9, 20, ("TH",)),                                               # Weltkindertag
    (10, 3, None),                                                  # Tag der Deutschen Einheit
    (10, 31, ("BB", "HB", "HH", "MV", "NI", "SN", "ST", "SH", "TH")),  # Reformationstag
    (11, 1, ("BW", "BY", "NW", "RP", "SL")),                        # Allerheiligen
    (12, 25, None),                                                 # 1. Weihnachtstag
    (12, 26, None),                                                 # 2. Weihnachtstag
)
# days after Easter Sunday -> Lands; None = nationwide
_MOVABLE = (
    (-2, None),                                                     # Karfreitag
    (1, None),                                                      # Ostermontag
    (39, None),                                                     # Christi Himmelfahrt
    (50, None),                                                     # Pfingstmontag
    (60, ("BW", "BY", "HE", "NW", "RP", "SL")),                     # Fronleichnam (whole Land only)
)


def easter(year: int) -> date:
    """Easter Sunday of a Gregorian year: 2027 -> 28 March."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def _repentance_day(year: int) -> date:
    """Buß- und Bettag: the Wednesday before 23 November (Saxony)."""
    day = date(year, 11, 22)
    while day.weekday() != 2:
        day -= timedelta(days=1)
    return day


def holidays(year: int, land: Optional[str] = None) -> Set[date]:
    """The public holidays of a year: nationwide ones, and those of the whole Land when land is given ("BY")."""
    land = (land or "").upper() or None
    out = {date(year, m, d) for m, d, lands in _FIXED if lands is None or (land and land in lands)}
    sunday = easter(year)
    out |= {sunday + timedelta(days=n) for n, lands in _MOVABLE if lands is None or (land and land in lands)}
    if land == "SN":
        out.add(_repentance_day(year))
    return out


def is_working_day(day: date, land: Optional[str] = None) -> bool:
    """Monday to Friday and no public holiday (§ 193 BGB: Saturday counts as a day off)."""
    return day.weekday() < 5 and day not in holidays(day.year, land)


def next_working_day(day: date, land: Optional[str] = None) -> date:
    """The day itself when it is a working day, else the first working day after it."""
    while not is_working_day(day, land):
        day += timedelta(days=1)
    return day
