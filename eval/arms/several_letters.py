"""Arms of the eval "which letter": rewrites the rule lines about several letters in backend/app/services/prompt_skills.py
of an engine checkout, for one eval job only (eval branch; main stays as it is).

  A  main as it is
  B  SEVERAL_FILES and DISAGREE off (both are on only when the passages come from more than one file)
  C  SEVERAL_FILES replaced by a guard: dates and amounts only from the letter the question is about, and a newer
     letter on the same matter replaces the older one; DISAGREE as on main

Usage: python3 eval/arms/several_letters.py <arm> backend/app/services/prompt_skills.py
"""
import sys

SEVERAL = ('SEVERAL_FILES = (\n'
           '    "- If the question fits several letters (for example \\"my contribution\\" with health insurance, car insurance and a gym),\\n"\n'
           '    "  answer for each of them with its value and file instead of asking back.\\n")\n')
DISAGREE_START = "DISAGREE = (\n"
GUARD = ('SEVERAL_FILES = (\n'
         '    "- Use dates and amounts only from the letter the question is about; if none of the letters fits, say so.\\n"\n'
         '    "- A newer letter on the same matter replaces the older one: answer with the values of the newer letter.\\n")\n')


def main(arm, path):
    s = open(path, encoding="utf-8").read()
    assert s.count(SEVERAL) == 1, "SEVERAL_FILES is not the one this eval was written for"
    a = s.index(DISAGREE_START)
    b = s.index("\n\n", a)
    assert '"current, valid one first.' in s[a:b], "DISAGREE is not the one this eval was written for"
    if arm == "B":
        s = s.replace(SEVERAL, 'SEVERAL_FILES = ""\n', 1)
        a = s.index(DISAGREE_START)
        b = s.index("\n\n", a)
        s = s[:a] + 'DISAGREE = ""' + s[b:]
    elif arm == "C":
        s = s.replace(SEVERAL, GUARD, 1)
    elif arm != "A":
        raise SystemExit("arm must be A, B or C")
    open(path, "w", encoding="utf-8").write(s)
    print("arm %s applied to %s" % (arm, path))


if __name__ == "__main__":
    main(*sys.argv[1:3])
