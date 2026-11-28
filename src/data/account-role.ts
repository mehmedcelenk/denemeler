import { getSupabaseConfig } from './supabase-client.ts';
import type { AuthSession } from './supabase-auth.ts';
import type { AccountRole } from '../shared/account-role.ts';

export async function fetchAccountRole(session: AuthSession): Promise<AccountRole> {
  const config = getSupabaseConfig();
  if (!config) return 'student';
  try {
    const response = await fetch(`${config.url}/rest/v1/user_profiles?id=eq.${encodeURIComponent(session.user.id)}&select=account_role&limit=1`, {
      headers: { apikey: config.anonKey, Authorization: `Bearer ${session.accessToken}` },
      signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) return 'student';
    const rows: unknown = await response.json();
    return Array.isArray(rows) && rows[0]?.account_role === 'teacher' ? 'teacher' : 'student';
  } catch { return 'student'; }
}

export async function saveAccountRole(session: AuthSession, role: AccountRole): Promise<boolean> {
  const config = getSupabaseConfig();
  if (!config) return false;
  try {
    const response = await fetch(`${config.url}/rest/v1/user_profiles?id=eq.${encodeURIComponent(session.user.id)}`, {
      method: 'PATCH',
      headers: { apikey: config.anonKey, Authorization: `Bearer ${session.accessToken}`, 'Content-Type': 'application/json', Prefer: 'return=minimal' },
      body: JSON.stringify({ account_role: role }),
      signal: AbortSignal.timeout(5000),
    });
    return response.ok;
  } catch { return false; }
}
