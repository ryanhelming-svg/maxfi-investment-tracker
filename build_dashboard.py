#!/usr/bin/env python3
"""Build the enhanced standalone offline MaxFi dashboard from the latest CSV.

Usage: python build_dashboard.py [--source data/maxfi_transfers.csv] [--output dashboard/MaxFi_Intelligence_Dashboard.html]
No third-party Python packages or network access required.
"""
import argparse
import base64
import csv
import json
import zlib
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

WALLET = '0x3bd1cb17ebbb61926cb724124dcd41bb170b34e5'
MAXFI = '0x7d27cdfbfcc878f7e7349e216d44204bfd2afd55'
REQUIRED = {'utc', 'unique_id', 'hash', 'from', 'to', 'token', 'contract', 'quantity'}
TEMPLATE_COMPRESSED = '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'


def build(source: Path, output: Path) -> None:
    if not source.is_file():
        raise SystemExit(f'Missing {source}; run tracker.py first or specify --source')
    rows = []
    seen = set()
    excluded = Counter()
    with source.open(newline='', encoding='utf-8-sig') as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not REQUIRED.issubset(reader.fieldnames):
            raise SystemExit(f'CSV missing fields: {sorted(REQUIRED - set(reader.fieldnames or []))}')
        for row in reader:
            if (row['from'] or '').lower() != MAXFI or (row['to'] or '').lower() != WALLET:
                excluded['outside MaxFi scope'] += 1
                continue
            try:
                qty = Decimal(row['quantity'])
                datetime.strptime(row['utc'], '%Y-%m-%d %H:%M:%S')
                if not qty.is_finite():
                    raise ValueError('Non-finite quantity')
            except (InvalidOperation, ValueError, TypeError, KeyError):
                excluded['invalid quantity or UTC timestamp'] += 1
                continue
            if qty <= 0:
                excluded['nonpositive quantity'] += 1
                continue
            key = (row['hash'].lower(), row['contract'].lower(), row['from'].lower(),
                   row['to'].lower(), str(qty))
            if key in seen:
                excluded['exact duplicate'] += 1
                continue
            seen.add(key)
            rows.append({'date': row['utc'], 'token': row['token'].upper(),
                         'qty': str(qty), 'hash': row['hash'],
                         'contract': row['contract'], 'id': row['unique_id']})
    rows.sort(key=lambda r: (r['date'], r['id']))
    if not rows:
        raise SystemExit('No valid MaxFi receipts; preserving previous dashboard')
    # Escape closing script sequences so CSV content cannot terminate embedded JSON.
    encoded = json.dumps(rows, separators=(',', ':')).replace('<', r'\u003c')
    template = zlib.decompress(base64.b64decode(TEMPLATE_COMPRESSED)).decode('utf-8')
    updated = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    html = template.replace('__DATA__', encoded).replace('__UPDATED__', updated)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding='utf-8')
    print(f'Generated {output} with {len(rows)} validated MaxFi receipts')
    print(f'UTC coverage: {rows[0]["date"]} to {rows[-1]["date"]}; static snapshot, not live data')
    if excluded:
        print('Excluded:', dict(excluded))
    print('Forecasts use completed months only; receipts are unclassified, not verified profit.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('data/maxfi_transfers.csv'))
    parser.add_argument('--output', type=Path, default=Path('dashboard/MaxFi_Intelligence_Dashboard.html'))
    args = parser.parse_args()
    build(args.source, args.output)
