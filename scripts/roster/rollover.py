#!/usr/bin/env python3
"""
Switch the school to the next term on its start date (scripts/term_calendar.json).

  Same year (T1 -> T2, T2 -> T3): only scripts/current_term.json changes.
  New year (T3 -> next T1): the roster is promoted first, with the rules of
  supabase/migrations/0015 run_promotion():
    JSS1/2 -> same arm one level up, SS1/2 -> same arm one level up,
    JSS3 -> SS1 Unassigned (the office assigns the arm with apply_changes "move"),
    SS3 -> status graduated, graduated_on = the term's start date,
    students marked "repeating" stay in their class (the mark is then cleared),
    students already in an Unassigned class stay there.
  Runs once per year: refused if the roster's session is already the new year.

Nothing changes before the start date, or when the next term has no date.
Run publish.py afterwards to push the result into every app (the GitHub
workflow term-rollover.yml does both every morning).

    python3 scripts/roster/rollover.py [--today 2027-09-01] [--dry-run]
Exit 0 = switched or nothing due, 1 = refused (nothing written).
"""
import argparse
import json
import re
import sys
from collections import Counter
from datetime import date

from common import HOLDING_CLASS, ROOT, load_roster, promote_class, save_roster, seed_classes

CURRENT = ROOT / "scripts" / "current_term.json"
CALENDAR = ROOT / "scripts" / "term_calendar.json"
TERM_RE = re.compile(r"(\d{4})-(\d{4})-T([123])")


def next_term_id(term_id: str) -> str:
    m = TERM_RE.fullmatch(term_id)
    if not m:
        sys.exit(f"REFUSED: current term {term_id!r} is not of the form YYYY-YYYY-T1|T2|T3")
    y1, y2, t = int(m[1]), int(m[2]), int(m[3])
    return f"{y1}-{y2}-T{t + 1}" if t < 3 else f"{y1 + 1}-{y2 + 1}-T1"


def promote(doc: dict, new_year: str, on: str) -> dict:
    if doc.get("session") == new_year:
        sys.exit(f"REFUSED (nothing written): the roster is already in session {new_year} -- promotion has run")
    classes = seed_classes()
    known = {c["id"] for c in classes}
    plan, counts = [], Counter()
    for s in doc["students"]:
        if s["status"] != "active":
            continue
        if s.get("repeating"):
            plan.append((s, s["class_id"], "repeating"))
            continue
        if s["class_id"].endswith("Unassigned"):
            plan.append((s, s["class_id"], "unassigned"))
            continue
        if s["class_id"] not in known:
            sys.exit(f'REFUSED (nothing written): {s["id"]} {s["full_name"]} is in "{s["class_id"]}", '
                     "which is not a known class")
        dest = promote_class(s["class_id"], classes)
        if dest is None:
            plan.append((s, s["class_id"], "graduated"))
        elif dest == HOLDING_CLASS:
            plan.append((s, dest, "to SS1 Unassigned"))
        else:
            if dest not in known:
                sys.exit(f'REFUSED (nothing written): {s["class_id"]} would promote into "{dest}", '
                         "which is not a known class")
            plan.append((s, dest, "promoted"))
    for s, dest, how in plan:
        counts[how] += 1
        if how == "graduated":
            s["status"], s["graduated_on"] = "graduated", on
        else:
            s["class_id"] = dest
        s.pop("repeating", None)
    doc["session"] = new_year
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--today", default=date.today().isoformat())
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    current = json.loads(CURRENT.read_text(encoding="utf-8"))["term_id"]
    target = next_term_id(current)
    cal = {t["term_id"]: t.get("starts_on") for t in json.loads(CALENDAR.read_text(encoding="utf-8"))["terms"]}
    starts = cal.get(target)
    if not starts:
        print(f"current term {current}; next term {target} has no start date in term_calendar.json -- nothing to do")
        return
    if a.today < starts:
        print(f"current term {current}; {target} starts {starts} -- nothing to do yet")
        return

    doc = load_roster()
    if target.endswith("-T1"):
        m = TERM_RE.fullmatch(target)
        counts = promote(doc, f"{m[1]}/{m[2]}", starts)
        print("promotion:", ", ".join(f"{n} {k}" for k, n in sorted(counts.items())))
    print(f"term: {current} -> {target} (started {starts})")
    if a.dry_run:
        print("(dry run -- nothing written)")
        return
    if target.endswith("-T1"):
        doc["as_of"] = a.today
        save_roster(doc)
    CURRENT.write_text(json.dumps({"term_id": target}, indent=1) + "\n", encoding="utf-8")
    print("Now run: python3 scripts/roster/publish.py --portal ... --web ... --admin ...")


if __name__ == "__main__":
    main()
