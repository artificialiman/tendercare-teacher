"""
Report-sheet comment guide.

Only subjects with both CA and exam count. Subjects still awaiting an exam
score are listed on the sheet but are not counted anywhere below.

PRINCIPAL'S COMMENT -- the student's academics over time, in plain words
    No grade points or formulas. A whole-number percentage at most.
    - Returning student with earlier published terms: a character remark on
      the change, then one line of advice. "From" is the average of every
      subject in all earlier published terms; "to" is this term's average.
      Change in points, and the remark it earns:
        +10 or more   "Improved from 55% to 68%: a determined, hard-working term."
        +5 to +10     "Improved from 60% to 66%: commendable effort."
        +1 to +5      "Improved slightly from 60% to 63%."
        under 1       "Steady at 65%."
        -1 to -3      "Slipped from 66% to 64%; guard against complacency."
        -3 to -7      "Dropped from 68% to 62%; effort slackened this term."
        -7 to -12     "Dropped sharply from 70% to 60%; this shows carelessness
                       and too little study."
        -12 or worse  "Fell steeply from 72% to 55%; this lack of seriousness
                       is unacceptable."
      Advice after a gain or a steady result: the band line below. After any
      drop, no praise word (no "Very good", "Good", "Fair"): straight
      instructions to the student instead, sharper once the drop passes 7
      points. Comments never invite or mention parents.
    - Returning student with no earlier published term: the advice line only.
    - New student (entry year is this session): an encouraging comment on the
      start made at Tendercare, worded by band.

CLASS TEACHER'S COMMENT -- the student against the class, and strong points
    Never states a position or rank. Compares the term average with the
    class average (the mean of the term averages of the students in the arm
    with a result) and names the strong points (best one or two subjects):
    - Top performer: in the top tenth of the class (at least the top 3).
    - Above the class average: more than 3 points above it.
    - Average: within 3 points of it.
    - Below the class average: 3 to 10 points below it; weakest subject named.
    - Needs to improve a lot: more than 10 points below; weakest subject named.

Bands for the Principal's advice (term average out of 100): excellent 75+,
very good 65-74, good 55-64, fair 45-54, below average 40-44, poor under 40.

No names or pronouns: the roster holds no gender, and name order varies.
"""
import hashlib

BANDS = [(75, 'excellent'), (65, 'very_good'), (55, 'good'), (45, 'fair'), (40, 'below'), (0, 'poor')]
POINTS = [(75, 5), (65, 4), (50, 3), (45, 2), (40, 1), (0, 0)]

FIRST_TERM = {
    'excellent': 'An excellent start at Tendercare. Keep it up.',
    'very_good': 'A very good start at Tendercare. Keep pushing for the top.',
    'good': 'A good start at Tendercare. More effort will bring better grades.',
    'fair': 'A fair start at Tendercare. Steady work will raise this next term.',
    'below': 'Welcome to Tendercare. A slow start; regular study will improve it.',
    'poor': 'Welcome to Tendercare. A difficult start; serious, regular study will make next term much better.',
}
ADVICE = {
    'excellent': 'Excellent; keep it up.',
    'very_good': 'Very good; aim higher.',
    'good': 'Good; more effort will bring better grades.',
    'fair': 'Fair; work harder next term.',
    'below': 'Below average; daily study is needed to lift this result.',
    'poor': 'Poor; this result is not acceptable and must change next term.',
}


DROP_ADVICE = {  # drop of 1 to 7 points
    'excellent': 'Get back on track; aim higher.',
    'very_good': 'Get back on track; aim higher.',
    'good': 'Work harder and win back the lost marks.',
    'fair': 'Work harder and win back the lost marks.',
    'below': 'Study daily and win back the lost marks.',
    'poor': 'This result is not acceptable and must change next term.',
}
SHARP_DROP_ADVICE = 'Settle down to serious study; this must be reversed next term.'  # drop of 7 to 12
STEEP_DROP_ADVICE = 'This is not acceptable; a complete change of attitude is required next term.'  # drop of 12 or more


def band_for(avg: float) -> str:
    for floor, name in BANDS:
        if avg >= floor:
            return name
    return 'poor'


def principal_comment(student_id: str, term_totals: list[float], earlier_totals: list[float], new_student: bool) -> str:
    """term_totals: this term's subject totals. earlier_totals: subject totals from all earlier published terms."""
    avg = sum(term_totals) / len(term_totals)
    band = band_for(avg)
    if not earlier_totals:
        return FIRST_TERM[band] if new_student else ADVICE[band]
    prev = sum(earlier_totals) / len(earlier_totals)
    a, b = round(prev), round(avg)
    d = avg - prev
    advice = ADVICE[band]
    if d >= 10:
        trend = f'Improved from {a}% to {b}%: a determined, hard-working term.'
    elif d >= 5:
        trend = f'Improved from {a}% to {b}%: commendable effort.'
    elif d >= 1:
        trend = f'Improved slightly from {a}% to {b}%.'
    elif d > -1:
        trend = f'Steady at {b}%.'
    elif d > -3:
        trend = f'Slipped from {a}% to {b}%; guard against complacency.'
        advice = DROP_ADVICE[band]
    elif d > -7:
        trend = f'Dropped from {a}% to {b}%; effort slackened this term.'
        advice = DROP_ADVICE[band]
    elif d > -12:
        trend = f'Dropped sharply from {a}% to {b}%; this shows carelessness and too little study.'
        advice = STEEP_DROP_ADVICE if band == 'poor' else SHARP_DROP_ADVICE
    else:
        trend = f'Fell steeply from {a}% to {b}%; this lack of seriousness is unacceptable.'
        advice = STEEP_DROP_ADVICE
    return f'{trend} {advice}'



def teacher_comment(student_id: str, subjects: list[dict], rank: int, class_count: int, class_avg: float) -> str:
    """rank decides "top performer" only; it is never written into the comment."""
    done = sorted(((s['ca'] + s['exam'], s['name']) for s in subjects), key=lambda x: (-x[0], x[1]))
    avg = sum(t for t, _ in done) / len(done)
    strong = ' and '.join(n for _, n in done[:2])
    weak = done[-1][1]
    weak_txt = f' {weak} needs more work.' if len(done) > 2 else ''
    if rank <= max(3, round(class_count / 10)):
        return f'A top performer in the class this term. Strong points: {strong}.'
    if avg > class_avg + 3:
        return f'Above the class average this term. Strong points: {strong}; keep building on them.'
    if avg >= class_avg - 3:
        return f'Currently an average performer in the class. Strong points: {strong}; more effort will lift the result.'
    if avg >= class_avg - 10:
        return f'Below the class average this term. Strong points: {strong}.{weak_txt}'
    return f'Needs to improve a lot. Strong points: {strong}.{weak_txt}'
