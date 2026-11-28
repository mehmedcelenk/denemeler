import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fetchAccountRole, saveAccountRole } from '../src/data/account-role.ts';
import { setSupabaseConfigOverride } from '../src/data/supabase-client.ts';
import { StorageKeys, progressStorageKey } from '../src/shared/storage-keys.ts';

const session = { accessToken: 'token', refreshToken: 'refresh', user: { id: 'user-1' } };

test('hesap rolü hesabın profiline okunur, yazılır ve hata halinde öğrenciye döner', async () => {
  setSupabaseConfigOverride({ url: 'https://mock.supabase.co', anonKey: 'key' });
  const original = globalThis.fetch;
  const requests: { url: string; method: string; body: string }[] = [];
  try {
    globalThis.fetch = async (input, init) => {
      requests.push({ url: String(input), method: init?.method ?? 'GET', body: String(init?.body ?? '') });
      return init?.method === 'PATCH' ? new Response(null, { status: 204 }) : Response.json([{ account_role: 'teacher' }]);
    };
    assert.equal(await fetchAccountRole(session), 'teacher');
    assert.equal(await saveAccountRole(session, 'teacher'), true);
    assert.match(requests[0].url, /user_profiles\?id=eq.user-1&select=account_role/);
    assert.equal(requests[1].method, 'PATCH');
    assert.deepEqual(JSON.parse(requests[1].body), { account_role: 'teacher' });
    globalThis.fetch = async () => new Response('', { status: 400 });
    assert.equal(await fetchAccountRole(session), 'student');
    assert.notEqual(progressStorageKey(StorageKeys.ACCOUNT_ROLE, 'account:A'), progressStorageKey(StorageKeys.ACCOUNT_ROLE, 'account:B'));
  } finally { globalThis.fetch = original; setSupabaseConfigOverride(null); }
});
