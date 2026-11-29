import test from 'node:test';
import assert from 'node:assert/strict';
import { compilePairPattern, parsePairs } from '../src/data/pair.ts';

const pair = {
  id: 'fiz_1', relation_type: 'confused', domain: 'FIZ', term_a: 'skaler', term_b: 'vektörel',
  pattern_a: "(?<!\\w)skaler(?:['’]?\\w{0,5})(?!\\w)", pattern_b: "(?<!\\w)vektörel(?:['’]?\\w{0,5})(?!\\w)", fark: 'Skaler yön içermez; vektörel yön içerir.',
  concept_ids: ['fiz_skaler'], source: 'data/subjects/FIZ.json#1',
};

test('ikili sözleşmesi güvenli ve izlenebilir kayıtları kabul eder', () => {
  assert.deepEqual(parsePairs([pair]), [pair]);
});

test('hatalı tür, sınırsız regex, çakışma ve simetrik tekrarı reddeder', () => {
  assert.throws(() => parsePairs([{ ...pair, relation_type: 'other' }]));
  assert.throws(() => parsePairs([{ ...pair, pattern_a: '.*' }]));
  assert.throws(() => parsePairs([{ ...pair, term_a: 'Ankara', pattern_a: '\\bAnkara\\b' }]));
  assert.throws(() => parsePairs([{ ...pair, fark: 'x'.repeat(141) }]));
  assert.throws(() => parsePairs([pair, { ...pair, id: 'other', term_a: pair.term_b, term_b: pair.term_a,
    pattern_a: pair.pattern_b, pattern_b: pair.pattern_a }]));
});


test('Türkçe harfler ve ekler Unicode sınırlarıyla eşleşir', () => {
  for (const [term, text] of [['Çevre', 'çevresi'], ['Öteleme', 'ötelemeyi'], ['EBOB', "ebob'u"], ['küme', 'kümenin']]) {
    assert.ok(compilePairPattern(term).test(text.toLocaleLowerCase('tr')));
  }
  assert.equal(compilePairPattern('küme').test('kümes'.toLocaleLowerCase('tr')), true);
  assert.equal(compilePairPattern('kümes').test('kümenin'), false);
  assert.equal(compilePairPattern('hız').test('hızlandırıcı'), false);
});
