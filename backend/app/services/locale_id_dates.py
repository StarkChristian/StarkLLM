"""Indonesian words of the date checks of an answer (date_check.py), in a module of their own: date_check.py is at its
size limit. The month names with their other spellings come from locale_data/id.json (locale_rules.MONTH_NAMES)."""
from app.services import locale_rules

ID_MONTH_NUMBERS = dict(locale_rules.MONTH_NAMES.get("id") or {})  # "desember": 12, "pebruari": 2
ID_MONTHS = "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
# Indonesian weekdays (weekday_calendar.ID_WEEKDAYS). Read in an answer by a rule of their own (ID_DAY): "senin" is
# Turkish for "your", "minggu" is also "week" ("minggu depan", "2 minggu") and "Ahad" a name, so these three count only
# behind "hari" or written with a capital right before a date or a closing mark; the others as plain words. "hari" (day)
# in front is no part of the name: the gaps between a date and its weekday allow it. Never "the end of the text" as a
# closing mark: the search in front of a date ends at the date, and "Senin 15 Aralık" would be a Monday.
ID_WEEKDAY_OF = {"senin": 0, "selasa": 1, "rabu": 2, "kamis": 3, "jumat": 4, "jum'at": 4, "jum’at": 4, "sabtu": 5,
                 "minggu": 6, "ahad": 6}
_ID_MONTH_WORDS = "januari|februari|pebruari|maret|april|mei|juni|juli|agustus|september|oktober|november|nopember|desember|jan|feb|mar|apr|jun|jul|agu|agt|ags|sep|okt|nov|des"
ID_DAY = (r"(?<![\w])(?:(?<=\bhari\s)(?:senin|minggu|ahad)|(?:selasa|rabu|kamis|jum['’]?at|sabtu)|"
          r"(?-i:(?<!\d)(?<!\d\s)(?:Senin|Minggu|Ahad))(?=\s*[,)\]\uff09]|[.!?;:](?!\w)|"
          rf"\s+(?:tanggal\s+|tgl\.?\s+)?\d{{1,2}}(?:[/-]\d{{1,2}}\b|\s+(?i:{_ID_MONTH_WORDS})\b)))(?![\w])")
