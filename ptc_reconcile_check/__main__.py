import argparse
import json
import sys
from . import evaluate, parse_bytes
from .core import DATA, TableCopyError, build_table, compare_tables, parse_table_csv
from .evaluate import display

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--self-check', action='store_true')
    parser.add_argument('files', nargs='*')
    args = parser.parse_args()
    if args.self_check and (args.json or args.files):
        print('--self-check cannot be combined with other arguments', file=sys.stderr)
        return 2
    if args.self_check:
        ok = True
        for year in (2025, 2026):
            try:
                rows = parse_table_csv((DATA / f'table2-{year}.csv').read_text(encoding='utf-8'))
                lines, matched = compare_tables(year, rows, build_table(year))
                ok = ok and matched
            except (OSError, UnicodeError, ValueError) as exc:
                lines = [f'table2-{year}: copy unreadable: {exc}']
                ok = False
            print('\n'.join(lines))
        return 0 if ok else 1
    if not args.files:
        parser.error('at least one file is required')
    files = []
    for name in args.files:
        try:
            with open(name, 'rb') as source:
                doc = parse_bytes(source.read(1048577))
            result = evaluate(doc)
            files.append({'file': name, **result})
        except (OSError, ValueError, UnicodeError, RecursionError) as exc:
            print(f'{name}: input error: {str(exc).splitlines()[0] if str(exc) else "invalid input"}', file=sys.stderr)
            return 2
    code = int(any(f['severity'] == 'error' for item in files for f in item['findings']))
    if args.json:
        print(json.dumps({'exit': code, 'files': files}, sort_keys=True, indent=2))
    else:
        for item in files:
            name = item['file']
            for finding in item['findings']:
                print(f"{name}: {finding['check']} {finding['severity']}: {finding['message']}")
            values = item['computed']
            keys = ('line4', 'line5', 'line7', 'line8a', 'line8b', 'line24', 'line25', 'line26', 'line27', 'line28', 'line29')
            print(f"{name}: computed " + ' '.join(f'{key}={display(values[key])}' for key in keys))
    return code

if __name__ == '__main__':
    sys.exit(main())
