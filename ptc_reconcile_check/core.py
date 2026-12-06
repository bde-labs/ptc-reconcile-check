"""Rules and independent Table 2 copy comparison."""
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

DATA = Path(__file__).parent / 'data'
RULES = json.loads((DATA / 'rules.json').read_text(encoding='utf-8'))['years']

class TableCopyError(ValueError):
    pass

def figure(year, line5):
    rule = RULES[str(year)]
    if line5 <= rule['figure_low_max']:
        return rule['figure_low']
    if line5 >= rule['figure_top_min']:
        return rule['figure_top']
    for low, high, initial, final in rule['bands']:
        if low <= line5 < high:
            value = (Decimal(initial) + (Decimal(final) - Decimal(initial)) * Decimal(line5 - low) / Decimal(high - low)) / Decimal(100)
            return str(value.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP))
    raise ValueError('line 5 is outside the configured bands')

def build_table(year):
    start = 150 if year == 2025 else 133 if year == 2026 else None
    if start is None:
        raise ValueError('unsupported year')
    return {i: figure(year, i) for i in range(start, RULES[str(year)]['figure_top_min'])}

def parse_table_csv(text):
    lines = text.splitlines()
    if not lines or lines[0] != 'line5,line7':
        raise TableCopyError('invalid header')
    rows = {}
    for line in lines[1:]:
        if not re.fullmatch(r'[0-9]+,0\.[0-9]{4}', line):
            raise TableCopyError('invalid row')
        number, value = line.split(',')
        number = int(number)
        if number in rows:
            raise TableCopyError('duplicate row')
        rows[number] = value
    return rows

def compare_tables(year, copy_rows, built_rows):
    lines = []
    for number in sorted(set(copy_rows) | set(built_rows)):
        a, b = copy_rows.get(number, 'missing'), built_rows.get(number, 'missing')
        if a != b:
            lines.append(f'table2-{year}: line5 {number}: copy {a}, rebuilt {b}')
    return (lines, False) if lines else ([f'table2-{year}: {len(built_rows)} rows match'], True)
