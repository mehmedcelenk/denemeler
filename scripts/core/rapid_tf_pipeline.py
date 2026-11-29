#!/usr/bin/env python3
"""Generate independently verified rapid true/false cards."""
import argparse
import re
import sys

import requests
from evren_client import EvrenClient
from rapid_tf_pipeline.runner import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--subject', help='Ders kodu; pilot için MAT,TAR,FIZ varsayılandır')
    parser.add_argument('--limit', type=int, help='Ders başına toplam kayıt hedefi')
    parser.add_argument('--pilot', action='store_true', help='MAT, TAR ve FIZ için ders başına 20 kayıt')
    parser.add_argument('--dry-run', action='store_true', help='Yalnız kaynak sayısını göster')
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()
    if args.workers != 1:
        parser.error('Yalnız --workers 1 desteklenir')
    if args.limit is not None and args.limit < 1:
        parser.error('--limit pozitif olmalı')
    if args.subject and not re.fullmatch(r'[A-Z0-9_]+', args.subject):
        parser.error('--subject büyük harfli bir ders kodu olmalı')
    if not args.subject and not args.pilot:
        parser.error('--subject veya --pilot gerekli')
    subjects = [args.subject] if args.subject else ['MAT', 'TAR', 'FIZ']
    limit = args.limit if args.limit is not None else 20
    client = EvrenClient()
    if not args.dry_run and not client.is_configured:
        parser.error('EVREN_API_KEY tanımlı değil')
    try:
        for subject in subjects:
            records = run(client, subject, limit, args.dry_run)
            if not args.dry_run and len(records) < limit:
                print(f'{subject}: kaynaklar tükendi, {len(records)}/{limit} kayıt', file=sys.stderr)
                return 1
    except (requests.exceptions.RequestException, OSError) as exc:
        print(f'Ağ veya dosya hatası: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
