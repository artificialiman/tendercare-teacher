# Report-card generation pipeline

> **Moved here from `Teacher-care`.** This was flagged there as an open
> question (move into `tendercare-teacher` or `tendercare-portal`, or
> stay put) — resolved by explicit instruction: this is generation/
> authoring tooling, and that role has been given to `tendercare-teacher`
> specifically (the same repo that took over Teacher-care's staff-
> dashboard/roster-management role generally), not to `tendercare-portal`,
> which only *consumes* this pipeline's output. `Teacher-care` itself
> remains reference-only historical source data — nothing here should
> go back there.

Generates each student's static, hardcoded transcript page from a plain
JSON file -- no database, no network call, at generation time or at
view time. This is what backs `tendercare-portal`'s `/result/[id]`
route (which serves whatever this produces from its `static/reports/`
folder) and is meant to eventually replace the older hand-written files
in `UTMEDaily/Tendercare/Directory`.

- `schema/student_schema.json` -- the data shape one student's file
  must match. `schema/seniority_map.json` -- how many years of history
  each class-arm's seniority implies (JSS1 = 1 year through SS3 = 6),
  used only as a sanity check, never to fabricate history that isn't
  in the student's own JSON.
- `templates/report_template.html.j2` -- the shared Jinja2 template.
  Implements the multi-term/year navigation pattern that roughly half
  of the existing UTMEDaily report files already use (TCH-2025-032 is
  a good reference) -- year sections, term pills, and a placeholder
  panel for any term not yet digitized, rather than a flat single-term
  page. Watermark crest, corner logo, and both remark boxes (Class
  Teacher's / Principal's Comment) are baked into every generated page.
- `generate.py` -- reads a student JSON file, computes each subject's
  total/grade (WAEC-style A1-F9 bands) and the term summary band, and
  renders the template. `python3 generate.py students/TCH-2025-032.json`
  for one student, `--all` for every file in `students/`.
- `students/` -- 12 example files, one per class-arm. Two carry real
  digitized scores (TCH-2025-032, TCH-2025-214, matching the real
  UTMEDaily files of the same ID). The other ten (`TCH-0000-*`) are
  clearly-labeled demo data -- never real student IDs, never meant to
  ship as-is.
- `output/` -- what `generate.py --all` produced from the above. This
  is exactly what's now bundled into `tendercare-portal/static/reports/`.

## Class completeness gate

A term never renders with real scores until at least 40% of that
student's class_arm has that term fully complete (every subject has
both CA and exam filled). Below the threshold, `generate.py` writes
that term as "not yet digitized" regardless of what the JSON says --
this is a publish gate on the generator's output, not a restriction on
what can be entered in a student's file. Re-running the generator
after more of the class is filled in picks the term up automatically
the moment it crosses 40%; nothing needs to be manually unlocked.

This was verified against a synthetic 6-student class (not just read
by eye): 2/5 = 40% correctly published, 2/6 = 33% correctly blocked,
and the blocked case was confirmed in the actual rendered HTML output
(real CA/exam numbers suppressed, "Record not yet digitized" shown
instead), not just in the console warning.

### Publishing everything, complete or not

```
python3 fill_term.py --term 2026-2027-T1
python3 generate.py --all --no-gate --portal ../../../tendercare-portal
```

`--no-gate` sets the threshold to 0, so every class's term shows whatever the
office has entered. `--portal DIR` also writes every page into the portal's
`static/reports/` without the in-page access gate (the portal's own login
already stands in front of them). Subjects with only a CA or only an exam
appear in the table as "pending" and are left out of totals and averages.

## Awards page — per-class-arm, extensible by category

`compute_awards.py` produces `output/awards.json` for tendercare-web's
awards page. Reuses generate.py's `compute_class_term_stats()` and the
same 40% class-completeness gate via import -- one publish threshold
across the whole pipeline, not a looser one for "who gets named on the
awards page" than for "whose scores are visible."

Two things this deliberately does NOT do, both per instruction:
- **Never exposes a raw average.** Standing is shown as a qualitative
  remark band ("Excellent", "Very Good", ...) via the same `REMARKS`
  table `generate.py` uses for individual subjects (`remark_for()`),
  not the number itself. An awards page names who did well; it doesn't
  publish a leaderboard of actual averages.
- **Shows student_id, not just a name**, so tendercare-web can look up
  that student's portrait by ID (e.g.
  `{base}/img/portraits/{student_id}.jpg`) -- portraits themselves are
  a separate, manually-provisioned asset, not something this script
  generates.

Output is structured as `categories.<category_id>` rather than a flat
per-class dict, because "top 3 by overall average"
(`category_overall_average`) is meant to be the first of several award
categories, not the only one -- per-subject and per-skill awards are
coming once those categories are actually defined. That function is the
reference implementation for adding a new one: same gate, same
remark-not-number rule, same portrait-by-ID shape. See `CATEGORIES` at
the bottom of the file -- that dict is the only place that needs to
change to register a new category.

## What this doesn't do

It doesn't regenerate all 267 existing UTMEDaily report files, and it
shouldn't be pointed at all of them blindly -- 126 of those already use
the multi-term pattern this template also implements; only the other
141 (listed in the crosscheck report) are still on the old single-term
format and would actually need migrating. That migration is a data
problem before it's a code problem: it needs real per-student class
history and CSV term data, not something to synthesize here. This
pipeline is the mechanism; running it against the full real roster is
a separate, deliberate next step.


## One access code for every transcript

All generated transcripts carry the same code, taken from one place
(`shared_code.py`), and any `access_code_hint` inside `students/*.json` is
ignored:

1. `STUDENT_LOGIN_PASSWORD` -- the same setting the result portal reads;
2. else `STUDENT_PASSWORD_FILE` -- path to a text file whose first non-empty line
   is the password (spaces and the trailing newline are ignored; a named file
   that is missing or empty stops the run instead of quietly using a default);
3. else the old default `12345678`, with a notice printed.

```
STUDENT_PASSWORD_FILE=~/school/student-password.txt python3 generate.py --all
```

After changing the code, regenerate (`--all`) and republish the pages -- a page
already generated keeps the code it was made with.

## Filling a term from the office scores, with comments

```
python3 fill_term.py --term 2026-2027-T1   # writes the term into every students/*.json
python3 generate.py --all                  # renders output/*.html
```

`fill_term.py` takes the office's record-sheet scores
(`scripts/scores/term_scores/<term>.json`). On each sheet:

- subjects with both CA and exam are listed, totalled, graded and averaged;
- subjects with a CA but no exam yet are listed as "Awaiting exam score" and
  not counted;
- subjects with no score are left off (not taken by the department, or not
  done yet);
- a student with no completed subject keeps the term as not yet digitized.

Comments come from `comments.py`, which holds the comment guide:

- **Principal's comment:** academics over time, in plain words, no grade
  points. For a returning student it says "Improved from 62% to 70%",
  "Dropped from …" or "Steady at …", then one line of advice ("Very good; aim
  higher."). New students (entry year is this session) get an encouraging
  comment on their start at Tendercare.
- **Class Teacher's comment:** the student against the class, never a position
  or rank: top performer, above the class average, average, below the class
  average, or needs to improve a lot, with the strong points (best one or two
  subjects) and, for those below average, the subject that needs more work.

Edit the wording in `comments.py` and re-run both commands to apply it.

A class teacher can replace the automatic Class Teacher's comment from the
teacher app's Report Comments page. The comment goes to the office with the
next hand-in; once the office approves it in the admin Inbox, the release
writes it to `remark_overrides.json` (by term, then student id) and
`fill_term.py` prints it in place of the automatic one, keeping the automatic
text beside it as `teacher_remark_auto`. An empty comment there means the
automatic one is used. `export_remarks.py` then writes the term's comments to
`static/office/remarks.json`, which the Report Comments page reads. The
Principal's comment stays automatic.

## Term grade and class teacher's initials

The summary band shows the term grade, A to E, from the term average:
A 75 and up, B 65–74, C 50–64, D 45–49, E below 45 (the same floors as the
subject grades: A1, B2/B3, C4–C6, D7, E8 and below).

The Class Teacher's signature line prints the class teacher's initials from
`schema/class_teachers.json` (one entry per arm, e.g. `"JSS1A": "A.O"`), on the
current session's reports only. An arm left as `null` keeps the blank line. The
Principal's signature line stays blank until the signature is supplied.

## Junior report sheets held back

`python3 heldback.py` lists every JSS student missing a CA or an exam in any subject (CRS/IRS counted once; class-wide gaps still awaiting a sheet are listed in `CLASS_PENDING` and hold nobody back). It writes the list into section s12 of the discrepancy register and the IDs to `/tmp/held.txt`; those students are left out of the report-sheet zip handed to the office until the missing score comes in.

## PDF report sheets for the office

`python3 topdf.py ../../../tendercare-portal/static/reports <out_dir> <ids.txt>` prints each listed student's portal page (no access gate, current term only) to a full A4 page: 7 mm border, card full width, table rows padded so the content reaches the bottom, one page each. The office receives these PDFs, zipped in one folder per class and named "Name ID.pdf" (JSS1–JSS3 only; held-back students from `heldback.py` excluded and listed in the register) — not HTML, CSV or spreadsheets.
