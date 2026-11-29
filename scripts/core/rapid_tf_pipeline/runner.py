"""Resumable single-worker generation; state is the authoritative journal."""
import hashlib
import json
import os
import tempfile
from pathlib import Path

from .model import generate, verify
from .quality import valid
from .sources import ROOT, sources

NUMERIC = {'MAT', 'FIZ', 'KIM', 'AOO_MAT', 'AOO_FEN'}
OUTPUT = ROOT / 'data' / 'games' / 'rapid_tf'


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.rapid-tf-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def run(client, subject, limit, dry_run=False, output=OUTPUT):
    available = sources(subject)
    if not available:
        raise ValueError(f'{subject} için kaynak bulunamadı')
    if dry_run:
        print(f'{subject}: {len(available)} kaynak; hedef {limit} kayıt')
        return []
    state_path = output / f'{subject}.state.json'
    data_path = output / f'{subject}.json'
    state = json.loads(state_path.read_text(encoding='utf-8')) if state_path.exists() else {'processed': [], 'records': []}
    processed = set(state['processed'])
    records = state['records']
    # Recover output if the process stopped between journal and materialization.
    if state_path.exists():
        atomic_json(data_path, records)
    for source in available:
        if len(records) >= limit:
            break
        if source['key'] in processed:
            continue
        try:
            candidates = generate(client, source, subject, subject in NUMERIC)
        except (ValueError, TypeError):
            candidates = []
        for candidate in candidates:
            if len(records) >= limit or not valid(candidate, records, subject in NUMERIC):
                continue
            counts = [sum(r['dogru'] is flag for r in records) for flag in (False, True)]
            if counts[int(candidate['dogru'])] > counts[1 - int(candidate['dogru'])]:
                continue
            try:
                verdict = verify(client, candidate, subject)
            except (ValueError, TypeError):
                continue
            if verdict.get('emin') is not True or type(verdict.get('dogru')) is not bool or verdict['dogru'] != candidate['dogru']:
                continue
            # Publish the independent explanation, never the unverified generated one.
            candidate = dict(candidate, gerekce=verdict.get('gerekce'))
            if not valid(candidate, records, subject in NUMERIC):
                continue
            digest = hashlib.sha256(f"{subject}:{source['key']}:{candidate['ifade']}".encode()).hexdigest()[:16]
            record = {k: candidate[k] for k in ('ifade', 'dogru', 'gerekce', 'zorluk')}
            record.update(id=f'rtf_{digest}', subject=subject, konu=source['konu'], source=source['source'])
            key = 'concept_id' if 'concept_id' in source else 'parent_question_id'
            record[key] = source[key]
            records.append(record)
        processed.add(source['key'])
        state['processed'] = sorted(processed)
        atomic_json(state_path, state)
        atomic_json(data_path, records)
        print(f'{subject}: {len(records)}/{limit}', flush=True)
    return records
