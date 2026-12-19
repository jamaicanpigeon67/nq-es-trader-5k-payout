#!/usr/bin/env python3
"""Estimate and optionally download Databento MNQ MBP-1 data."""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path


DATASET = 'GLBX.MDP3'
DEFAULT_SYMBOL = 'MNQ.v.0'


def _utc_datetime(value: str, name: str, parser: argparse.ArgumentParser) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        parser.error(f'{name} must be an ISO-8601 timestamp, e.g. 2026-01-05T00:00:00Z')
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        parser.error(f'{name} must include a timezone (use UTC with Z)')
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', required=True, help='Inclusive UTC timestamp, e.g. 2026-01-05T00:00:00Z')
    parser.add_argument('--end', required=True, help='Exclusive UTC timestamp, e.g. 2026-01-06T00:00:00Z')
    parser.add_argument('--symbol', default=DEFAULT_SYMBOL, help='Databento continuous symbol (default: MNQ.v.0)')
    parser.add_argument('--schema', choices=('mbp-1', 'trades'), default='mbp-1')
    parser.add_argument('--output', type=Path, required=True, help='Output path ending in .dbn.zst')
    parser.add_argument('--max-cost-usd', type=float,
                        help='Required with --download; refuses estimates above this amount')
    parser.add_argument('--download', action='store_true', help='Download only after the estimate passes the cost ceiling')
    args = parser.parse_args()

    start = _utc_datetime(args.start, '--start', parser)
    end = _utc_datetime(args.end, '--end', parser)
    if end <= start:
        parser.error('--end must be later than --start')
    if args.max_cost_usd is not None and args.max_cost_usd < 0:
        parser.error('--max-cost-usd cannot be negative')
    if args.download and args.max_cost_usd is None:
        parser.error('--download requires --max-cost-usd as a spending ceiling')
    if args.download and not str(args.output).endswith('.dbn.zst'):
        parser.error('--output must end in .dbn.zst')
    if args.download and args.output.exists():
        parser.error(f'output already exists: {args.output}')

    api_key = os.environ.get('DATABENTO_API_KEY')
    if not api_key:
        parser.error('set DATABENTO_API_KEY in your shell; the key is never stored by this script')
    try:
        import databento as db
    except ImportError:
        parser.error('install the optional client with: python -m pip install databento')

    client = db.Historical(api_key)
    request = {
        'dataset': DATASET,
        'symbols': [args.symbol],
        'schema': args.schema,
        'stype_in': 'continuous',
        'start': start,
        'end': end,
    }
    estimated_cost = client.metadata.get_cost(**request)
    billable_size = client.metadata.get_billable_size(**request)
    print(f'Dataset: {DATASET}; symbol: {args.symbol}; schema: {args.schema}')
    print(f'UTC range: {start.isoformat()} to {end.isoformat()}')
    print(f'Estimated billable size: {billable_size:,} bytes')
    print(f'Estimated cost before account credits: ${estimated_cost:.4f}')
    print('Databento bills actual bytes sent; this estimate is not a guaranteed billing cap.')

    if not args.download:
        print('Estimate only. Add --download and --max-cost-usd to authorize a capped download.')
        return 0
    if estimated_cost > args.max_cost_usd:
        print(f'Not downloaded: estimate exceeds the ${args.max_cost_usd:.2f} ceiling.', file=sys.stderr)
        return 2

    args.output.parent.mkdir(parents=True, exist_ok=True)
    client.timeseries.get_range(**request, path=str(args.output))
    print(f'Downloaded: {args.output}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
