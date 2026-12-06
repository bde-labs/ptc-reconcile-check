"""Calculate worksheet values using decimal rounding."""
from decimal import Decimal, ROUND_HALF_UP
from .core import RULES, figure

def cap(line5, status):
    for below, single, other in RULES['2025']['table5']:
        if line5 < below:
            return single if status == 'single' else other
    return None

def calculate(doc):
    year, income = doc['tax_year'], doc['household_income']
    poverty = RULES[str(year)]['poverty'][doc['region']]
    line4 = poverty['base'] + poverty['step'] * (doc['family_size'] - 1)
    line5 = 401 if income > 4 * line4 else income * 100 // line4
    cliff = year == 2026 and line5 == 401
    line7 = None if cliff else figure(year, line5)
    line8a = None if cliff else int((Decimal(income) * Decimal(line7)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    line8b = None if cliff else int((Decimal(line8a) / Decimal(12)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    months = []
    for month in doc['months']:
        d = None if cliff else max(month['slcsp'] - line8b, 0)
        months.append({'c': line8b, 'd': d, 'e': None if cliff else min(month['enrollment_premium'], d)})
    line24 = 0 if cliff else sum(m['e'] for m in months)
    line25 = sum(m['aptc'] for m in doc['months'])
    line26 = None if cliff or line25 > line24 else line24 - line25
    line27 = line25 if cliff else line25 - line24 if line25 > line24 else None
    line28 = cap(line5, doc['filing_status']) if year == 2025 and line27 is not None else None
    line29 = (min(line27, line28) if line28 is not None else line27) if year == 2025 and line27 is not None else None
    return dict(line4=line4, line5=line5, line7=line7, line8a=line8a, line8b=line8b, line24=line24, line25=line25, line26=line26, line27=line27, line28=line28, line29=line29, months=months)
