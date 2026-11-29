#!/usr/bin/env python3
"""Generate independently checked pairs from local source data."""
import argparse
import json
import re
import sys
from evren_client import EvrenClient
from pairs_pipeline.pipeline import run_domain
from pairs_pipeline.sources import load_sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--subject', help='Ders alanı, ör. FIZ')
    parser.add_argument('--limit', type=int, default=10, help='Ders başına yeni kayıt sınırı')
    parser.add_argument('--pilot', action='store_true', help='MAT, FIZ ve TAR alanlarını işle')
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()
    if args.workers != 1 or args.limit < 1:
        parser.error('workers 1 ve limit pozitif olmalı')
    if args.pilot and args.subject:
        parser.error('--pilot ve --subject birlikte kullanılamaz')
    if not args.pilot and not args.subject:
        parser.error('--subject veya --pilot gerekli')
    domains = ['MAT', 'FIZ', 'TAR'] if args.pilot else [args.subject.upper()]
    if any(not re.fullmatch(r'[A-Z][A-Z0-9_]*', domain) for domain in domains):
        parser.error('Geçersiz ders alanı')
    client = EvrenClient()
    if not client.is_configured:
        parser.error('EVREN_API_KEY tanımlı değil')
    for domain in domains:
        concepts, questions = load_sources(domain)
        pairs = run_domain(client, domain, concepts, questions, args.limit, args.dry_run)
        print(json.dumps({'domain': domain, 'accepted': len(pairs), 'pairs': pairs}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as error:
        print(f'Hat: {type(error).__name__}: {error}', file=sys.stderr)
        sys.exit(1)
