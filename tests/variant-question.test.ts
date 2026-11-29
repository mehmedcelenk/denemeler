import { strict as assert } from 'node:assert';
import { test } from 'node:test';
import { parseVariantQuestions } from '../src/data/variant-question';

const question = { id: 'gen_7_1', parent_question_id: 7, subject: 'MAT', tema: 'duz', soru: '2 + 3 kaçtır?',
  secenekler: { A: '5', B: '4', C: '6', D: '7' }, dogru_cevap: 'A', varyant_tohumu: 123, source: 'evren:7' };

test('geçerli varyantı kabul eder', () => assert.equal(parseVariantQuestions([question])[0].id, question.id));
test('tekrarlı şık, kimlik ve eksik doğru cevabı reddeder', () => {
  assert.throws(() => parseVariantQuestions([{ ...question, secenekler: { A: '5', B: '5', C: '6', D: '7' } }]));
  assert.throws(() => parseVariantQuestions([question, question]));
  assert.throws(() => parseVariantQuestions([{ ...question, dogru_cevap: 'E' }]));
});
