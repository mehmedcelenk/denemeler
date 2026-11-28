import { test, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { parseRecoveryTokenFromHash } from '../src/features/welcome/auth-recovery.ts';
import { requestPasswordReset, updatePasswordWithRecoveryToken } from '../src/data/supabase-auth.ts';
import { setSupabaseConfigOverride } from '../src/data/supabase-client.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; setSupabaseConfigOverride(null); });

test('recovery hash yalnızca recovery jetonunu ayrıştırır', () => {
  assert.equal(parseRecoveryTokenFromHash('#access_token=rec%2Btok&type=recovery'), 'rec+tok');
  assert.equal(parseRecoveryTokenFromHash('?type=recovery&access_token=abc'), 'abc');
  assert.equal(parseRecoveryTokenFromHash('#access_token=abc&type=signup'), null);
  assert.equal(parseRecoveryTokenFromHash('#type=recovery'), null);
});

test('şifre sıfırlama isteği adres ve yönlendirmeyi gönderir, hatayı ayrıştırır', async () => {
  setSupabaseConfigOverride({ url: 'https://example.test', anonKey: 'anon' });
  globalThis.fetch = async (input, init) => {
    assert.equal(input, 'https://example.test/auth/v1/recover');
    assert.equal(init?.method, 'POST');
    assert.equal((init?.headers as Record<string, string>).apikey, 'anon');
    assert.deepEqual(JSON.parse(String(init?.body)), { email: 'a@example.test', redirect_to: 'https://app.test/' });
    return new Response(null, { status: 204 });
  };
  assert.deepEqual(await requestPasswordReset('a@example.test', 'https://app.test/'), { data: true, error: null });
  globalThis.fetch = async () => Response.json({ error_description: 'hata' }, { status: 400 });
  assert.equal((await requestPasswordReset('a@example.test')).error, 'hata');
});

test('kurtarma jetonuyla şifre güncellenir ve sunucu hatası çevrilir', async () => {
  setSupabaseConfigOverride({ url: 'https://example.test', anonKey: 'anon' });
  globalThis.fetch = async (input, init) => {
    assert.equal(input, 'https://example.test/auth/v1/user');
    assert.equal(init?.method, 'PUT');
    assert.equal((init?.headers as Record<string, string>).Authorization, 'Bearer token');
    assert.deepEqual(JSON.parse(String(init?.body)), { password: 'secret1' });
    return Response.json({ id: 'user1', email: 'a@example.test', user_metadata: { username: 'ali' } });
  };
  assert.equal((await updatePasswordWithRecoveryToken('token', 'secret1')).data?.username, 'ali');
  globalThis.fetch = async () => Response.json({ msg: 'Password should be at least 6 characters' }, { status: 400 });
  assert.equal((await updatePasswordWithRecoveryToken('token', 'short')).error, 'Şifre en az 6 karakter olmalıdır.');
});
