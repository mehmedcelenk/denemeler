import test from 'node:test';
import assert from 'node:assert/strict';
import { parseRapidTf } from '../src/data/rapid-tf.ts';

const card = { id: 'rtf_1', subject: 'MAT', konu: 'Kümeler', ifade: 'Boş kümenin elemanı yoktur.', dogru: true, gerekce: 'Boş küme eleman içermez.', parent_question_id: '12', zorluk: 1, source: 'data/subjects/MAT.json' };

test('rapid TF kaynak izini ve alan türlerini doğrular', () => {
  assert.deepEqual(parseRapidTf([card]), [card]);
  assert.equal(parseRapidTf([{ ...card, parent_question_id: undefined, concept_id: 'k1' }]).length, 1);
  for (const invalid of [null, {}, { ...card, dogru: 'true' }, { ...card, zorluk: 4 }, { ...card, parent_question_id: '' }, { ...card, concept_id: 'k' }]) {
    assert.throws(() => parseRapidTf([invalid]));
  }
  assert.throws(() => parseRapidTf([card, card]));
  assert.throws(() => parseRapidTf({}));
});
