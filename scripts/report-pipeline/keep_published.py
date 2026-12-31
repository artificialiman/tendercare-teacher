#!/usr/bin/env python3
"""
Keep every published report as it is, except for the students a release is about.

fill_term.py refills a whole term, and the class teacher's comment is written
from the class average. So one late score can move the average and rewrite the
comment on classmates' reports that were already published (14 Dec 2026: one
Livestock score would have changed another SS2 Science student's comment).

Run this right after fill_term.py, with the copy of students/ taken before it:
for every term whose scores did not change, the term is put back exactly as it
was, comments included. It prints the student files that still differ, one per
line, and only those get their report pages rebuilt.

Usage:
    python3 keep_published.py --before /tmp/students-before > /tmp/changed.txt
"""
import argparse
import json
from pathlib import Path

STUDENTS = Path(__file__).parent / "students"


def terms(doc):
    for y in doc.get("years", []):
        for t in y.get("terms", []):
            yield (y.get("academic_year"), t.get("term_name")), t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True, type=Path)
    a = ap.parse_args()
    for f in sorted(STUDENTS.glob("*.json")):
        old = a.before / f.name
        if not old.exists():
            print(f)          # a new student: always render
            continue
        before = json.loads(old.read_text())
        after = json.loads(f.read_text())
        old_terms = dict(terms(before))
        kept = False
        for y in after.get("years", []):
            for i, t in enumerate(y.get("terms", [])):
                prev = old_terms.get((y.get("academic_year"), t.get("term_name")))
                if prev is not None and prev != t and prev.get("subjects") == t.get("subjects"):
                    y["terms"][i] = prev
                    kept = True
        if kept:
            f.write_text(json.dumps(after, indent=2, ensure_ascii=False) + "\n")
        if after != before:
            print(f)


if __name__ == "__main__":
    main()
