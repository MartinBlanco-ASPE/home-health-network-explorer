"""Home-health care-area amendment HH-P2-AMEND-2026-11-24-IDG.

The November 17 frozen classifier remains unchanged. This single study-specific
adapter retires its hospice IDG category for home health. Primary labels,
all-label incidence, deciding-word explanations and literal-word evidence reuse
the same adapter. Source regulatory assignments and failure labels are untouched.
"""
from pathlib import Path
import hashlib
import importlib.util
import re

VERSION = 'hha-care-area-rules-v1.1'
AMENDMENT_ID = 'HH-P2-AMEND-2026-11-24-IDG'
IDG = 'hospice_idg_services'
TEAM = re.compile(r'\bidg\b|\bidt\b|\binterdisciplinary (?:group|team)\b', re.I)
COUNSEL = re.compile(r'\bcounsel\w*', re.I)
HOSPICE_ONLY = re.compile(r'\bbereavement\b|\bspiritual\b|\bchaplain\w*|\bvolunteers?\b', re.I)
FROZEN_PATH = Path(__file__).resolve().parents[1] / 'phase2/prototypes/claude_two_layer_2026_11_17/inputs/rules.py'
FROZEN_SHA256 = 'bfef7d74bfdce2f89540a81e459fe6567e7f68fa62021599940a4ca6c06ea914'
_FROZEN = None


def frozen_rules():
    global _FROZEN
    if _FROZEN is None:
        if hashlib.sha256(FROZEN_PATH.read_bytes()).hexdigest() != FROZEN_SHA256:
            raise RuntimeError('Frozen home-health classifier fingerprint changed')
        spec = importlib.util.spec_from_file_location('hha_idg_frozen_rules', FROZEN_PATH)
        _FROZEN = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_FROZEN)
    return _FROZEN


def _matches(text, rules):
    """Same first-search-hit and rule-order tie breaking as the frozen classifier."""
    found = []
    for order, (area, _, pattern) in enumerate(rules.CARE_RE):
        if area == IDG:
            continue
        match = pattern.search(text)
        if match:
            found.append((match.start(), order, area, match, 'care_regex'))
    match = COUNSEL.search(text)
    if match:
        found.append((match.start(), -1, 'patient_education', match, 'homehealth_counseling'))
    return found


def classify(statement, rules=None):
    """Apply the approved home-health-only IDG correction to frozen labels.

    Other primaries remain fixed, including when their named set contains an IDG
    term. Only the original IDG-primary assignments are selected again. Team
    wording adds coordination as a named area; it decides the primary only when
    no other area is named. Counselling occupies its actual sentence position.
    """
    rules = frozen_rules() if rules is None else rules
    result = dict(rules.classify(statement))
    result['cares'] = list(result['cares'])
    result['idg_amendment'] = {'version': VERSION, 'affected': IDG in result['cares'], 'review_flags': []}
    if IDG not in result['cares']:
        return result
    text = result['text']
    matches = _matches(text, rules)
    areas = {item[2] for item in matches}
    team = TEAM.search(text)
    if team:
        areas.add('care_coordination')
    review = bool(HOSPICE_ONLY.search(text))
    if review:
        result['idg_amendment']['review_flags'].append('hospice_only_service_word_review')
    if result['care_primary'] == IDG:
        deciding = min(matches, key=lambda item: item[:3]) if matches else None
        if deciding:
            start, _, area, match, mechanism = deciding
        elif team:
            area, match, mechanism = 'care_coordination', team, 'homehealth_team_fallback'
            start = match.start()
        else:
            area, match, mechanism, start = 'other', None, 'no_remaining_care_match', None
        result['care_primary'] = area
        result['care_deciding_match'] = {'area': area, 'start': start, 'end': match.end() if match else None,
                                         'text': match.group() if match else '', 'mechanism': mechanism}
    result['cares'] = sorted(areas)
    return result


def remap_evidence(found):
    """Move literal IDG evidence terms to the same home-health destinations.

    Input/output are mappings of area codes to iterable literal matched terms.
    Values are sets, preserving existing per-citation term deduplication. Unknown
    hospice-only service words are withheld and surfaced by classify's review
    flag, rather than receiving an assumed home-health assignment.
    """
    mapped = {area: set(terms) for area, terms in found.items() if area != IDG}
    for term in found.get(IDG, ()):
        target = ('care_coordination' if TEAM.search(term) else
                  'patient_education' if COUNSEL.search(term) else None)
        if target:
            mapped.setdefault(target, set()).add(term)
    return mapped


def read_companion_rows():
    """Read the active source-linked companion in registered citation order."""
    import csv
    from homehealth_analysis_contract import read_care_area_network
    registered = read_care_area_network()
    path = registered['package'] / 'classification_companion.csv'
    if path.name not in registered['metadata']['artifacts']:
        raise RuntimeError('Active home-health companion predates the IDG amendment')
    with path.open(encoding='utf-8-sig', newline='') as source:
        return list(csv.DictReader(source))


read_frozen_rules = frozen_rules
