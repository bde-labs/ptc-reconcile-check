"""Compare stated and calculated values in worksheet order."""
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from .input import validate
from .worksheet import calculate, cap

def display(value):
    return 'blank' if value is None else str(value)

def evaluate(doc):
    validate(doc)
    computed = calculate(doc)
    stated = doc.get('stated', {})
    findings = []
    def add(check, severity, message):
        findings.append(dict(check=check, severity=severity, message=message))
    def compare(key, values, expected, label, check):
        if key in values and values[key] != expected:
            add(check, 'error', f'{label}: stated {display(values[key])}, expected {display(expected)}')
    def line(key):
        compare(key, stated, computed[key], 'line ' + key[4:], key + '-mismatch')
    line('line4')
    line('line5')
    n = computed['line5']
    ratio = Decimal(doc['household_income']) * 100 / Decimal(computed['line4'])
    if 'line5' in stated and stated['line5'] is not None and stated['line5'] != n and n != 401 and stated['line5'] == int(ratio.quantize(Decimal('1'), rounding=ROUND_HALF_UP)):
        cut = ratio.quantize(Decimal('0.01'), rounding=ROUND_DOWN)
        add('line5-rounded-up', 'info', f"line 5: stated {stated['line5']} is the rounded percentage; the instructions drop everything after the decimal point ({cut} -> {n})")
    if n < 100:
        add('below-100-percent', 'warn', f'line 5 is {n}: eligibility rules under 100% are not checked')
    if doc['tax_year'] == 2026 and n == 401:
        add('over-400-percent', 'info', 'line 5 is 401: no credit for 2026; lines 7, 8a, 8b and columns (c) to (e) stay blank, line 24 is 0 and all advance payments are repaid')
    for key in ('line7', 'line8a', 'line8b'):
        line(key)
    for i, month in enumerate(stated.get('months', [])):
        for col in ('d', 'e'):
            compare(col, month, computed['months'][i][col], f'month {i + 1} column ({col})', f'month-{col}-mismatch')
    for key in ('line24', 'line25', 'line26', 'line27', 'line28', 'line29'):
        line(key)
    if doc['tax_year'] == 2026 and (any(stated.get(k) is not None for k in ('line28', 'line29')) or ('line27' in stated and (stated['line27'] or 0) < (computed['line27'] or 0))):
        limit = cap(n, doc['filing_status'])
        tail = f'the 2025 Table 5 limit would have been {limit}' if limit is not None else '2025 had no limit at line 5 of 400 or more either'
        add('repayment-cap-used-after-2025', 'error', f"tax year 2026 has no repayment limit; the full line 27 ({computed['line27'] or 0}) is owed; {tail}")
    add('out-of-scope', 'info', 'line 11 annual shortcut, Part IV and Part V are not checked')
    return {'computed': computed, 'findings': findings}
