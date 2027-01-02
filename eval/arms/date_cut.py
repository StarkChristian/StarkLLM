"""Arm of the eval "a shorter date block", for one eval job only (eval branch; main stays as it is). Rewrites
backend/app/services/weekday_calendar.py of an engine checkout.

  main  main as it is: the CALENDAR holds the months of every date near today in the question AND the passages (each
        with the month after it), at most MAX_MONTHS (4)
  cut   the months of the dates of the question and of today only (each with the month after it); the dates of the
        passages no longer add months; no calendar where main shows none. DATE FACTS, the Solar Hijri dates and the weekday lines stay as they are.

Why: in a long Persian chat (stand-in model, 1 Jan 2027) the date block was about 10.5k characters of a 30k prompt and
is rebuilt on every turn; four Gregorian month tables came from the letters' dates alone. The cut must not lose the
weekday questions (everyday Q11/Q15, StarkEval weekday items): measured with the gate, --mode noloss.

Usage: python3 eval/arms/date_cut.py cut backend/app/services/weekday_calendar.py
"""
import sys

OLD = '    months = months_for([d for t in texts for d in dates_in(t or "")], today)\n'
NEW = (OLD + '    if months:  # eval arm "cut" (eval/arms/date_cut.py): only narrower, never a calendar main would not show\n'
       '        months = months_for(dates_in(texts[0] or "") + [today], today)\n')


def main():
    arm, path = sys.argv[1], sys.argv[2]
    if arm != "cut":
        sys.exit(f"unknown arm {arm}")
    src = open(path, encoding="utf-8").read()
    if src.count(OLD) != 1:
        sys.exit("weekday_calendar.py: the line of the months is not there once; the arm does not fit this engine")
    open(path, "w", encoding="utf-8").write(src.replace(OLD, NEW))
    print(f"eval arm {arm}: {path} rewritten")


if __name__ == "__main__":
    main()
