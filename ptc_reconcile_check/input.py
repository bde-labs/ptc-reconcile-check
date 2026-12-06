"""Strict JSON and household validation."""
import json
import re

class InputError(ValueError):
    pass

def parse_bytes(raw):
    if len(raw) > 1048576:
        raise InputError('file exceeds 1 MiB')
    def reject(value):
        raise InputError('non-integer JSON number')
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise InputError('duplicate object key')
            result[key] = value
        return result
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_float=reject, parse_constant=reject)
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise InputError(str(exc)) from exc

def money(value):
    return type(value) is int and 0 <= value <= 1000000000

def validate(doc):
    if not isinstance(doc, dict):
        raise InputError('root must be an object')
    required = {'tax_year', 'region', 'family_size', 'filing_status', 'household_income', 'months'}
    if not required <= doc.keys() or doc.keys() - required - {'stated'}:
        raise InputError('invalid top-level keys')
    if type(doc['tax_year']) is not int or doc['tax_year'] not in (2025, 2026):
        raise InputError('tax_year must be 2025 or 2026')
    if not isinstance(doc['region'], str) or doc['region'] not in ('48', 'AK', 'HI'):
        raise InputError('invalid region')
    if type(doc['family_size']) is not int or not 1 <= doc['family_size'] <= 99:
        raise InputError('invalid family_size')
    if not isinstance(doc['filing_status'], str) or doc['filing_status'] not in ('single', 'other'):
        raise InputError('invalid filing_status')
    if not money(doc['household_income']):
        raise InputError('invalid household_income')
    months = doc['months']
    if not isinstance(months, list) or len(months) != 12:
        raise InputError('months must contain 12 objects')
    for month in months:
        if not isinstance(month, dict) or month.keys() != {'enrollment_premium', 'slcsp', 'aptc'} or not all(money(v) for v in month.values()):
            raise InputError('invalid month')
    stated = doc.get('stated', {})
    keys = {'line4', 'line5', 'line7', 'line8a', 'line8b', 'line24', 'line25', 'line26', 'line27', 'line28', 'line29', 'months'}
    if not isinstance(stated, dict) or stated.keys() - keys:
        raise InputError('invalid stated object')
    for key, value in stated.items():
        if key == 'months':
            if not isinstance(value, list) or len(value) != 12:
                raise InputError('stated months must contain 12 objects')
            for month in value:
                if not isinstance(month, dict) or month.keys() - {'d', 'e'} or any(v is not None and not money(v) for v in month.values()):
                    raise InputError('invalid stated month')
        elif key == 'line7':
            if value is not None and (not isinstance(value, str) or not re.fullmatch(r'0\.[0-9]{4}', value)):
                raise InputError('invalid stated line7')
        elif value is not None and not money(value):
            raise InputError('invalid stated ' + key)
