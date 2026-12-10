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
