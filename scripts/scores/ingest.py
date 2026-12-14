#!/usr/bin/env python3
"""
Merge teachers' "scores files" (sent from the teacher app's dashboard) into the
school's canonical score record.

    python3 scripts/scores/ingest.py FILE [FILE ...]            # apply
    python3 scripts/scores/ingest.py FILE ... --dry-run         # report only

Then publish the merged scores back to every device:

    python3 scripts/generate_teacher_data.py                     # bundles them
    (commit, deploy)                                             # no server watches for changes

What it does, in order, for each file:
  1. Checksum + format. A file that was cut short or altered in transit is
     REFUSED whole (nothing from it is applied) and reported.
  2. Entry by entry, against the canonical roster (scripts/roster/students.json)
     and the app's own subject list (src/lib/teacherData.ts):
       unknown student / unknown subject / unknown term   -> entry rejected
       student id exists but the NAME differs             -> entry rejected
                                      (an id drifting from its person must be
                                       checked by a human, never merged)
       score not a number in 0..100                       -> entry rejected
       student now sits in a different class than the file says, or the class
       does not study that subject                        -> accepted, WARNED
  3. Merge per field (CA and Exam separately): the most recently typed value
     wins (each field carries the time it was typed). Same field typed on two
     different phones with different values is listed as a CONFLICT for
     a human to look at -- the newer one is applied, the other is in the report.

Fields typed as ROSTER CODES rather than scores are skipped: any scores file
kept in scripts/roster/sources/ was used to signal roster changes (e.g. CA 0 =
old spelling, 1 = correct spelling), so a field matching one of those files
exactly (student, subject, term, field, time typed) is never merged as a score.
Retyping the real score gives it a new time, and that is merged normally.

Comments and bios. A file may also carry the class teacher's comments
("remarks") and student bios written on the phone (src/lib/textEdits.ts),
with their own checksum (text_checksum, SHA-256 of {"remarks","bios"}); a
mismatch refuses the whole file. Same roster and name checks as scores; the
newest written wins per student (and term, for comments). Comments go to
scripts/report-pipeline/remark_overrides.json, which fill_term.py lays over
its automatic comment (an empty comment removes the override). Bios go to the
"bio" field of scripts/roster/students.json.

Re-running the same file changes nothing (idempotent). Inputs are archived in
scripts/scores/applied/; a dated report is written to scripts/scores/reports/.
Canonical output: scripts/scores/term_scores/<term_id>.json
Exit status is 1 if any file was refused, so a script can notice.
"""
import argparse, hashlib, json, os, re, shutil, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# TENDERCARE_SCORES_DIR redirects all output (tests use this); reference data is always the repo's.
BASE = Path(os.environ.get('TENDERCARE_SCORES_DIR') or ROOT / 'scripts' / 'scores')
OUT_DIR = BASE / 'term_scores'
APPLIED = BASE / 'applied'
REPORTS = BASE / 'reports'
FORMAT, VERSION = 'tendercare-scores', 1
ROSTER_SIGNALS = ROOT / 'scripts' / 'roster' / 'sources'
_TEST = bool(os.environ.get('TENDERCARE_SCORES_DIR'))
REMARKS_FILE = BASE / 'remark_overrides.json' if _TEST else ROOT / 'scripts' / 'report-pipeline' / 'remark_overrides.json'
ROSTER_FILE = ROOT / 'scripts' / 'roster' / 'students.json'
ROSTER_OUT = BASE / 'students.json' if _TEST else ROSTER_FILE
MAX_REMARK, MAX_BIO = 400, 600


def ts_array(text: str, name: str):
    """A JSON array from the generated teacherData.ts: either `= [...];` or `= ([...] as ...).map(`."""
    m = re.search(r'export const %s\b[^=]*= \(?(\[.*?\])(?:;\n| as )' % name, text, re.S)
    if not m:
        sys.exit(f'could not find `{name}` in src/lib/teacherData.ts -- has the generator output changed?')
    return json.loads(m.group(1))


def load_reference():
    roster = json.loads((ROOT / 'scripts/roster/students.json').read_text())['students']
    students = {s['id']: s for s in roster if s['status'] == 'active'}
    td = (ROOT / 'src/lib/teacherData.ts').read_text()
    subjects = {s['id']: s['name'] for s in ts_array(td, 'subjects')}
    links = {(c, sj) for c, sj in ts_array(td, 'classSubjects')}
    terms = {t['id'] for t in ts_array(td, 'terms')}
    return students, subjects, links, terms


def js_checksum(edits) -> str:
    # Matches the app: SHA-256 of JSON.stringify(edits) -- compact, no ASCII escaping.
    return hashlib.sha256(json.dumps(edits, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()


def roster_signal_fields() -> set:
    """(student, subject, term, field, typed_at) of every field used as a roster code, not a score."""
    out = set()
    for f in sorted(ROSTER_SIGNALS.glob('*.json')) if ROSTER_SIGNALS.is_dir() else []:
        try:
            doc = json.loads(f.read_text())
        except Exception:
            continue
        if doc.get('format') != FORMAT:
            continue
        for e in doc.get('edits', []):
            for fld in ('ca', 'exam'):
                if fld in e:
                    out.add((e.get('student_id'), e.get('subject_id'), e.get('term_id'), fld, e.get(f'{fld}_at') or ''))
    return out


def text_checksum(remarks, bios) -> str:
    # Matches the app: SHA-256 of JSON.stringify({ remarks, bios }).
    return hashlib.sha256(json.dumps({'remarks': remarks, 'bios': bios}, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()


def clean_text(s: str, limit: int) -> str:
    lines = [re.sub(r'[ \t]+', ' ', l).strip() for l in s.replace('\r\n', '\n').replace('\r', '\n').split('\n')]
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip()[:limit]


def load_overrides() -> dict:
    if REMARKS_FILE.exists():
        return json.loads(REMARKS_FILE.read_text())
    return {'_about': 'Class teacher comments that replace the automatic one on a report sheet, by term then student id. '
                      'Written by scripts/scores/ingest.py from approved hand-ins; read by report-pipeline/fill_term.py. '
                      'An entry whose teacher_remark is empty means the automatic comment is used.',
            'terms': {}}


def norm(name: str) -> str:
    return re.sub(r'\s+', ' ', (name or '').strip().lower())


def load_term(term_id: str) -> dict:
    f = OUT_DIR / f'{term_id}.json'
    if f.exists():
        return json.loads(f.read_text())
    return {'term_id': term_id, 'rows': []}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='+', type=Path)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    students, subjects, links, terms = load_reference()
    signals = roster_signal_fields()
    store: dict[str, dict] = {}                     # term_id -> term document
    index: dict[tuple, dict] = {}                   # (term, student, subject) -> row
    log: list[str] = []
    refused: list[str] = []
    overrides = load_overrides()
    roster_doc = json.loads((ROSTER_OUT if ROSTER_OUT.exists() else ROSTER_FILE).read_text())
    roster_by_id = {s['id']: s for s in roster_doc['students']}
    touched_terms: set = set()
    tally = {'comments': 0, 'bios': 0, 'files': 0, 'roster_codes': 0, 'applied': 0, 'unchanged': 0, 'older': 0, 'rejected': 0, 'warned': 0, 'conflicts': 0}

    def row_for(term_id, stu, subj):
        k = (term_id, stu, subj)
        if k not in index:
            doc = store.setdefault(term_id, load_term(term_id))
            for r in doc['rows']:
                index[(term_id, r['student_id'], r['subject_id'])] = r
            if k not in index:
                r = {'student_id': stu, 'subject_id': subj, 'ca': None, 'exam': None}
                doc['rows'].append(r)
                index[k] = r
        return index[k]

    for path in a.files:
        label = path.name
        try:
            hand = json.loads(path.read_text())
        except Exception as e:
            refused.append(f'{label}: not readable JSON ({e})'); continue
        if hand.get('format') != FORMAT or hand.get('version') != VERSION or not isinstance(hand.get('edits'), list):
            refused.append(f'{label}: not a Tendercare scores file (format/version)'); continue
        if js_checksum(hand['edits']) != hand.get('checksum'):
            refused.append(f'{label}: CHECKSUM MISMATCH -- damaged or altered after it was made; ask for it to be sent again'); continue
        has_text = any(k in hand for k in ('remarks', 'bios', 'text_checksum'))
        h_remarks, h_bios = hand.get('remarks', []), hand.get('bios', [])
        if has_text and (not isinstance(h_remarks, list) or not isinstance(h_bios, list) or text_checksum(h_remarks, h_bios) != hand.get('text_checksum')):
            refused.append(f'{label}: COMMENTS CHECKSUM MISMATCH -- damaged or altered after it was made; ask for it to be sent again'); continue

        tally['files'] += 1
        who = (hand.get('teacher') or {}).get('name') or 'unnamed teacher'
        device = str(hand.get('device', ''))[:8]
        src = f'{who} / device {device} / {label}'
        log.append(f'== {label}  ({who}, {len(hand["edits"])} entries, exported {hand.get("exportedAt")})')

        for e in hand['edits']:
            sid, sub, term = e.get('student_id'), e.get('subject_id'), e.get('term_id')
            tag = f'{sid} {e.get("student_name", "")!r} / {e.get("subject_name", sub)} / {term}'
            st = students.get(sid)
            if st is None:
                log.append(f'  REJECT  {tag}: student not on the active roster'); tally['rejected'] += 1; continue
            if sub not in subjects:
                log.append(f'  REJECT  {tag}: unknown subject id'); tally['rejected'] += 1; continue
            if term not in terms:
                log.append(f'  REJECT  {tag}: unknown term'); tally['rejected'] += 1; continue
            if e.get('student_name') and norm(e['student_name']) != norm(st['full_name']):
                log.append(f'  REJECT  {tag}: roster says {st["full_name"]!r} -- id and name disagree, needs a human'); tally['rejected'] += 1; continue
            warned = False
            if e.get('class_id') and e['class_id'] != st['class_id']:
                log.append(f'  WARN    {tag}: file says class {e["class_id"]}, roster says {st["class_id"]} (moved?)'); warned = True
            if (st['class_id'], sub) not in links:
                log.append(f'  WARN    {tag}: {st["class_id"]} has no {subjects[sub]} in its subject list'); warned = True
            tally['warned'] += warned

            for f in ('ca', 'exam'):
                if f not in e:
                    continue
                v, at = e[f], e.get(f'{f}_at', '') or ''
                if (sid, sub, term, f, at) in signals:
                    log.append(f'  SKIP    {tag} {f.upper()} {v!r}: roster code from scripts/roster/sources/, not a score'); tally['roster_codes'] += 1; continue
                if v is not None and not (isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 100):
                    log.append(f'  REJECT  {tag}: {f.upper()} {v!r} is not a number from 0 to 100'); tally['rejected'] += 1; continue
                row = row_for(term, sid, sub)
                cur_at, cur_v = row.get(f'{f}_at'), row[f]
                if cur_at is not None and (cur_at, ) >= (at, ):
                    if cur_v == v:
                        tally['unchanged'] += 1
                    else:
                        tally['older'] += 1
                        if cur_at != at:
                            log.append(f'  CONFLICT {tag} {f.upper()}: kept {cur_v} (typed {cur_at}), ignored {v} (typed {at or "unknown"}) from {src}'); tally['conflicts'] += 1
                    continue
                if cur_at is not None and cur_v != v:
                    log.append(f'  CONFLICT {tag} {f.upper()}: {v} (typed {at or "unknown"}) replaces {cur_v} (typed {cur_at}); was from {row.get(f"{f}_src")}'); tally['conflicts'] += 1
                row[f], row[f'{f}_at'], row[f'{f}_src'] = v, at, src
                tally['applied'] += 1

        def person(e, what):
            sid = e.get('student_id') if isinstance(e, dict) else None
            tag = f'{sid} {e.get("student_name", "") if isinstance(e, dict) else ""!r} / {what}'
            st = students.get(sid)
            if st is None:
                log.append(f'  REJECT  {tag}: student not on the active roster'); tally['rejected'] += 1; return None, tag
            if e.get('student_name') and norm(e['student_name']) != norm(st['full_name']):
                log.append(f'  REJECT  {tag}: roster says {st["full_name"]!r} -- id and name disagree, needs a human'); tally['rejected'] += 1; return None, tag
            if not isinstance(e.get('at'), str):
                log.append(f'  REJECT  {tag}: no time written'); tally['rejected'] += 1; return None, tag
            return st, tag

        for e in h_remarks:
            st, tag = person(e, f'comment {e.get("term_id") if isinstance(e, dict) else ""}')
            if st is None:
                continue
            term, text = e.get('term_id'), e.get('teacher_remark')
            if term not in terms or not isinstance(text, str):
                log.append(f'  REJECT  {tag}: unknown term or no comment text'); tally['rejected'] += 1; continue
            text = clean_text(text, MAX_REMARK)
            cur = overrides['terms'].get(term, {}).get(st['id'])
            if cur and cur.get('at', '') >= e['at']:
                tally['unchanged' if cur.get('teacher_remark') == text else 'older'] += 1; continue
            overrides['terms'].setdefault(term, {})[st['id']] = {'teacher_remark': text, 'at': e['at'], 'by': who}
            touched_terms.add(term)
            log.append(f'  COMMENT {tag}: ' + (repr(text) if text else 'back to the automatic comment'))
            tally['comments'] += 1

        for e in h_bios:
            st, tag = person(e, 'bio')
            if st is None:
                continue
            if not isinstance(e.get('bio'), str):
                log.append(f'  REJECT  {tag}: no bio text'); tally['rejected'] += 1; continue
            text = clean_text(e['bio'], MAX_BIO)
            rs = roster_by_id[st['id']]
            if rs.get('bio_at', '') >= e['at']:
                tally['unchanged' if (rs.get('bio') or '') == text else 'older'] += 1; continue
            if text:
                rs['bio'] = text
            else:
                rs.pop('bio', None)
            rs['bio_at'] = e['at']
            log.append(f'  BIO     {tag}: ' + (repr(text) if text else 'cleared'))
            tally['bios'] += 1

    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    summary = [f'scores ingest {stamp}', f'files accepted {tally["files"]}, refused {len(refused)}',
               f'fields applied {tally["applied"]}, already present {tally["unchanged"]}, older/ignored {tally["older"]}',
               f'entries rejected {tally["rejected"]}, warnings {tally["warned"]}, conflicts {tally["conflicts"]}',
               f'roster codes skipped (not scores) {tally["roster_codes"]}',
               f'comments applied {tally["comments"]}, bios applied {tally["bios"]}']
    if refused:
        summary += ['', 'REFUSED FILES (nothing from these was applied):'] + [f'  {r}' for r in refused]
    report = '\n'.join(summary + [''] + log) + '\n'
    print(report)

    if a.dry_run:
        print('(dry run -- nothing written)')
    else:
        OUT_DIR.mkdir(parents=True, exist_ok=True); APPLIED.mkdir(parents=True, exist_ok=True); REPORTS.mkdir(parents=True, exist_ok=True)
        for term_id, doc in store.items():
            doc['rows'].sort(key=lambda r: (r['subject_id'], r['student_id']))
            doc['updated'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
            (OUT_DIR / f'{term_id}.json').write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n')
        if tally['comments']:
            for term in overrides['terms']:
                overrides['terms'][term] = dict(sorted(overrides['terms'][term].items()))
            REMARKS_FILE.parent.mkdir(parents=True, exist_ok=True)
            REMARKS_FILE.write_text(json.dumps(overrides, indent=1, ensure_ascii=False) + '\n')
        if tally['bios']:
            ROSTER_OUT.parent.mkdir(parents=True, exist_ok=True)
            ROSTER_OUT.write_text(json.dumps(roster_doc, indent=1, ensure_ascii=False) + '\n')
        for p in a.files:
            if p.exists():
                shutil.copy2(p, APPLIED / p.name)
        (REPORTS / f'ingest-{stamp}.txt').write_text(report)
    sys.exit(1 if refused else 0)


if __name__ == '__main__':
    main()
