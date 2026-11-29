import test from 'node:test';
import assert from 'node:assert/strict';
import { parseFormula, parseFormulas } from '../src/data/formula.ts';

const item = {
  id: 'mat-1', subject: 'MAT', seviye: 'lise', konu: 'Çokgenler', ad: 'İç açılar',
  tip: 'formul', ifade: '(n-2)\\cdot 180', degiskenler: ['n: kenar sayısı'],
  ne_zaman_kullanilir: 'İç açıların toplamını bulurken.', nasil_bulunur: 'Üçgenlere ayır.',
  ipucu: '', ornek: 'Dörtgen: 360°', kaynak: 'EVREN-çift-doğrulama',
};

test('formül sözleşmesi kayıtları doğrular', () => {
  assert.equal(parseFormula(item).id, 'mat-1');
  assert.throws(() => parseFormula({ ...item, tip: 'başka' }));
  assert.throws(() => parseFormula({ ...item, seviye: 'üniversite' }));
  assert.throws(() => parseFormula({ ...item, degiskenler: [1] }));
  assert.throws(() => parseFormula({ ...item, kaynak: '' }));
  assert.throws(() => parseFormulas([item, item]));
});
