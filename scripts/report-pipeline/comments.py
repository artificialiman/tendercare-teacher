"""
Report-sheet comment guide.

Only subjects with both CA and exam count. Subjects still awaiting an exam
score are listed on the sheet but are not counted anywhere below.

PRINCIPAL'S COMMENT -- the student's academics over time
    States the term average and the cumulative GPA (out of 5), built from
    every published term on the student's record, this one included.
    - New student (entry year is this session, first term on record): an
      encouraging comment on the start made at Tendercare, worded by band.
    - Returning student with no earlier published term: the average and GPA
      with one line of advice by band (no trend to report yet).
    - Earlier terms on record: the GPA now, whether it rose, fell or held
      against the GPA before this term, and one line of advice by band.

    Grade points (WAEC bands): A1 = 5, B2 = 4, B3 = 4, C4 = 3, C5 = 3, C6 = 3,
    D7 = 2, E8 = 1, F9 = 0. A term's GPA is the mean of its subjects' points;
    the cumulative GPA is the mean over all subjects in all published terms.
    "Rose" or "fell" means a change of 0.1 or more.

CLASS TEACHER'S COMMENT -- the student against the class, and strong points
    States the class position (by term average, ties share a place) out of
    the students in the arm with a result, against the class average, and
    names the strong points (the best one or two subjects).
    - Top 3: among the best in the class.
    - Above the class average: above average, keep building on strengths.
    - Below the class average: strong points named, weakest subject named as
      the one to work on.

Bands (term average out of 100): excellent 75+, very good 65-74, good
55-64, fair 45-54, below average 40-44, poor under 40.

No names or pronouns: the roster holds no gender, and name order varies.
Where a band has two wordings, the student ID picks one, so classmates do
not all read the same sentence and re-runs give the same wording.
"""
import hashlib

BANDS = [(75, 'excellent'), (65, 'very_good'), (55, 'good'), (45, 'fair'), (40, 'below'), (0, 'poor')]
POINTS = [(75, 5), (65, 4), (50, 3), (45, 2), (40, 1), (0, 0)]

FIRST_TERM = {
    'excellent': ['An excellent start at Tendercare: term average {avg}, GPA {gpa} of 5. Keep it up.'],
    'very_good': ['A very good start at Tendercare: term average {avg}, GPA {gpa} of 5. Keep pushing for the top.'],
    'good': ['A good start at Tendercare: term average {avg}, GPA {gpa} of 5. More effort will bring better grades.'],
    'fair': ['A fair start at Tendercare: term average {avg}, GPA {gpa} of 5. Steady work will raise this next term.'],
    'below': ['Welcome to Tendercare. A term average of {avg} (GPA {gpa} of 5) is a slow start; regular study will improve it.'],
    'poor': ['Welcome to Tendercare. A term average of {avg} (GPA {gpa} of 5) is a difficult start; with support at home and in school, the next term can be much better.'],
}
ADVICE = {
    'excellent': 'Excellent work; keep it up.',
    'very_good': 'Very good; aim higher.',
    'good': 'Good; more effort will bring better grades.',
    'fair': 'Fair; work harder next term.',
    'below': 'Below average; parents should monitor study at home.',
    'poor': 'Poor; parents are invited to see the Principal.',
}
TREND = {
    'up': 'up from {prev}',
    'down': 'down from {prev}',
    'same': 'holding at {prev}',
}


def band_for(avg: float) -> str:
    for floor, name in BANDS:
        if avg >= floor:
            return name
    return 'poor'


def points(total: float) -> int:
    for floor, p in POINTS:
        if total >= floor:
            return p
    return 0


def ordinal(n: int) -> str:
    suf = 'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')
    return f'{n}{suf}'


def _pick(options: list[str], student_id: str, salt: str) -> str:
    h = int(hashlib.sha256(f'{student_id}:{salt}'.encode()).hexdigest(), 16)
    return options[h % len(options)]


def _fmt(x: float) -> str:
    return f'{x:.1f}'


def principal_comment(student_id: str, term_totals: list[float], earlier_totals: list[float], new_student: bool) -> str:
    """term_totals: this term's subject totals. earlier_totals: subject totals from all earlier published terms."""
    avg = sum(term_totals) / len(term_totals)
    band = band_for(avg)
    all_tot = earlier_totals + term_totals
    cgpa = sum(points(t) for t in all_tot) / len(all_tot)
    if not earlier_totals and not new_student:
        return f'Term average {_fmt(avg)}, GPA {cgpa:.2f} of 5. {ADVICE[band]}'
    if not earlier_totals:
        return _pick(FIRST_TERM[band], student_id, 'p').format(avg=_fmt(avg), gpa=f'{cgpa:.2f}')
    prev = sum(points(t) for t in earlier_totals) / len(earlier_totals)
    d = cgpa - prev
    trend = TREND['up' if d >= 0.1 else 'down' if d <= -0.1 else 'same'].format(prev=f'{prev:.2f}')
    return f'Term average {_fmt(avg)}. Cumulative GPA {cgpa:.2f} of 5, {trend}. {ADVICE[band]}'


def teacher_comment(student_id: str, subjects: list[dict], position: int, class_count: int, class_avg: float) -> str:
    done = sorted(((s['ca'] + s['exam'], s['name']) for s in subjects), key=lambda x: (-x[0], x[1]))
    avg = sum(t for t, _ in done) / len(done)
    strong = [n for _, n in done[:2]]
    strong_txt = ' and '.join(strong)
    weak = done[-1][1]
    place = f'Placed {ordinal(position)} of {class_count} in the class'
    if position <= 3:
        return f'{place}, among the best this term. Strong points: {strong_txt}.'
    if avg >= class_avg:
        return f'{place}, above the class average of {_fmt(class_avg)}. Strong points: {strong_txt}; keep building on them.'
    tail = f' {weak} needs more work.' if weak not in strong else ''
    return f'{place}, below the class average of {_fmt(class_avg)}. Strong points: {strong_txt}.{tail}'
