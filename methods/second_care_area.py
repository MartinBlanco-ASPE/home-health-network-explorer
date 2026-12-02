"""Reviewed sentence-order definition, additive pathways companion v1.0."""
import re
from classify_summary import ADAPTER as A, RULES as R
CARE = [(c, rx) for c, _, rx in R.CARE_RE]
CARE_RX = dict(CARE)
ORDER = {c: k for k, (c, _) in enumerate(CARE)}
SUBJECT = re.compile(r"\b(?:failed|fails|fail)\s+to\b|\bdid not\b|\bhad not\b", re.I)
GOVERNING = re.compile(r"\bgoverning (?:body|board)\b", re.I)
QAPI = re.compile(r"\bqapi\b|\bquality assessment\b", re.I)
def die(message): raise RuntimeError(message)
def positions(statement, named, amended):
    """First position of each named care area in the sentence the rules read, as (start, rule order)."""
    text, _ = R.classification_text(statement)
    pos = {}
    for c, rx in CARE:
        if c == A.IDG:
            continue
        m = rx.search(text)
        if m:
            pos[c] = (m.start(), ORDER[c])
    subject = SUBJECT.split(statement, maxsplit=1)[0]
    if GOVERNING.search(subject):
        pos['governance_admin'] = (-1, 0)
    elif QAPI.search(subject):
        pos['qapi_quality'] = (-1, 0)
    if amended:
        for area, rx, order in (('care_coordination', A.TEAM, ORDER['care_coordination']), ('patient_education', A.COUNSEL, -1)):
            m = rx.search(text)
            if m and area in named:
                pos[area] = min(pos.get(area, (m.start(), order)), (m.start(), order))
    missing = [c for c in named if c not in pos]
    if missing:
        if len(missing) != len(named):
            die('a citation mixes sentence and whole-statement care areas')
        whole = R.SAMPLE2.sub(' ', R.SAMPLE.sub(' ', R.FRAME.sub(' ', statement)))
        for c in missing:
            m = CARE_RX[c].search(whole)
            if m:
                pos[c] = (m.start(), ORDER[c])
    out = {c: pos[c] for c in named if c in pos}
    if len(out) != len(named):
        die('a named care area has no position')
    return (out, bool(missing))
def second_area(row):
    named = set(filter(None, row['care_areas_all'].split('|')))
    result = A.classify(row['statement'], R)
    assert result['care_primary'] == row['care_area'] and set(result['cares']) == named
    if not named: return 'none', False, False
    pos, whole = positions(row['statement'], named, result['idg_amendment']['affected'])
    first = min(named, key=lambda c: (*pos[c], c))
    before = first != row['care_area']
    assert not before or result['idg_amendment']['affected']
    others = named - {row['care_area']}
    return (min(others, key=lambda c: (*pos[c], c)) if others else 'none'), whole, before

def second_area_for_summary(statement):
    from classify_summary import classify
    result=classify(statement)
    row={'statement':statement,'care_area':result['care_primary'],
         'care_areas_all':'|'.join(result['cares']),'failure_type':result['failure_primary']}
    return second_area(row)[0]

if __name__=='__main__':
    import sys
    print(second_area_for_summary(' '.join(sys.argv[1:])))
