"""Filter candidates, verify independently, and persist accepted pairs atomically."""
import hashlib
import json
import logging
import os
from pathlib import Path
from .model import approved, generate, validate
from .seeds import chunks, mine_seeds, relevant_questions
from .sources import BRANDS, ROOT, evidence, matches, tr_lower

OUTPUT = ROOT / 'data' / 'pairs'


def candidate(item, domain, concepts, questions):
    if not isinstance(item, dict):
        return None
    kind, a, b, difference = (item.get(k) for k in ('relation_type', 'term_a', 'term_b', 'fark'))
    tip = item.get('ipucu')
    if kind not in ('confused', 'opposite', 'companion') or not all(isinstance(x, str) and x.strip() for x in (a, b, difference)):
        return None
    a, b, difference = a.strip(), b.strip(), difference.strip()
    if tr_lower(a) == tr_lower(b) or len(difference) > 140 or (tip is not None and (not isinstance(tip, str) or len(tip) > 120)):
        return None
    if BRANDS.search(' '.join([a, b, difference, tip or ''])):
        return None
    ea, eb = evidence(a, concepts, questions), evidence(b, concepts, questions)
    if not ea or not eb:
        return None
    if matches(a, b) or matches(b, a):
        return None
    identity = '\0'.join(sorted((tr_lower(a), tr_lower(b))))
    pair = {'id': domain.lower() + '_' + hashlib.sha256(identity.encode()).hexdigest()[:16],
            'relation_type': kind, 'domain': domain, 'term_a': a, 'term_b': b,
            'pattern_a': ea[0], 'pattern_b': eb[0], 'fark': difference,
            'concept_ids': sorted(set(ea[1] + eb[1])),
            'source': f'data/subjects/{domain}.json#' + ','.join(ea[2] + eb[2])}
    if tip and tip.strip():
        pair['ipucu'] = tip.strip()
    return pair


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(temporary, path)


def run_domain(client, domain, concepts, questions, limit, dry_run=False):
    path = OUTPUT / f'{domain}_pairs.json'
    state_path = OUTPUT / f'{domain}_state.json'
    existing = json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
    state = json.loads(state_path.read_text(encoding='utf-8')) if state_path.exists() else {}
    seen = {p['id'] for p in existing}
    accepted = []
    batches = list(chunks(concepts))
    seeds = mine_seeds(concepts, questions)
    cursor = state.get('chunk', 0)
    pending = state.get('pending', [])

    def checkpoint():
        if not dry_run:
            atomic_json(state_path, {'chunk': cursor, 'pending': pending, 'accepted_ids': sorted(seen)})

    while len(accepted) < limit and (pending or cursor < len(batches)):
        if not pending:
            batch = batches[cursor]
            names = {tr_lower(c['term']) for c in batch if isinstance(c.get('term'), str)}
            batch_seeds = [s for s in seeds if tr_lower(s['term_a']) in names or tr_lower(s['term_b']) in names]
            cursor += 1
            try:
                pending = generate(client, domain, batch, relevant_questions(batch, questions), batch_seeds, 50)
            except Exception:
                logging.exception('%s: %s. parça üretilirken hata; parça atlandı', domain, cursor)
                checkpoint()
                continue
            checkpoint()
            if not pending:
                continue
        candidates = []
        while pending and len(candidates) < min(5, limit - len(accepted)):
            item = pending.pop(0)
            pair = candidate(item, domain, concepts, questions)
            if pair and pair['id'] not in seen and all(p['id'] != pair['id'] for p in candidates):
                candidates.append(pair)
        if candidates:
            try:
                verdicts = validate(client, domain, candidates)
            except Exception:
                logging.exception('%s: %s. parça doğrulanırken hata; parça atlandı', domain, cursor)
                pending = []
                checkpoint()
                continue
            for pair, verdict in zip(candidates, verdicts):
                if approved(verdict):
                    seen.add(pair['id'])
                    accepted.append(pair)
                    if not dry_run:
                        atomic_json(path, existing + accepted)
                elif not dry_run:
                    OUTPUT.mkdir(parents=True, exist_ok=True)
                    with (OUTPUT / '_rejected_log.jsonl').open('a', encoding='utf-8') as log:
                        log.write(json.dumps({'domain': domain, 'pair': pair, 'verdict': verdict}, ensure_ascii=False) + '\n')
        checkpoint()
    return accepted
