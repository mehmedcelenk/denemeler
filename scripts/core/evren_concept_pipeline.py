#!/usr/bin/env python3
"""Birleşik kavram pipeline CLI."""
import argparse
from concept_pipeline import apply, dedupe, discover
from concept_pipeline.domains import SUBJECT_DOMAIN


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', required=True, choices=('dedupe', 'apply', 'discover', 'all'))
    parser.add_argument('--subject', default='ALL', type=str.upper)
    parser.add_argument('--workers', type=int, default=10)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if args.workers < 1:
        parser.error('--workers en az 1 olmalı')
    if args.subject != 'ALL' and args.subject not in SUBJECT_DOMAIN:
        parser.error('Bilinmeyen veya kapsam dışı ders')
    modes = ('dedupe', 'discover', 'apply') if args.mode == 'all' else (args.mode,)
    for mode in modes:
        print(f'[{mode}]' + (' dry-run' if args.dry_run else ''))
        {'dedupe': dedupe, 'apply': apply, 'discover': discover}[mode].run(args.subject, args.workers, args.dry_run)


if __name__ == '__main__':
    main()
