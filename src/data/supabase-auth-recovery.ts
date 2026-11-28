import { getSupabaseConfig } from './supabase-client.ts';
import type { AuthResponse, AuthUser } from './supabase-auth-types.ts';

async function recoveryRequest<T>(
  path: string, method: 'POST' | 'PUT', body: object, token: string | null,
  parse: (json: Record<string, unknown>) => T, timeoutMs: number,
): Promise<AuthResponse<T>> {
  const config = getSupabaseConfig();
  if (!config) return { data: null, error: 'Supabase yapılandırılmamış.' };
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${config.url}/auth/v1/${path}`, {
      method,
      headers: {
        apikey: config.anonKey, 'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(body), signal: controller.signal,
    });
    const json = await res.json().catch(() => ({})) as Record<string, unknown>;
    if (!res.ok) {
      let error = typeof json.error_description === 'string' ? json.error_description
        : typeof json.msg === 'string' ? json.msg : 'İşlem başarısız.';
      if (error.includes('Password should be at least')) error = 'Şifre en az 6 karakter olmalıdır.';
      return { data: null, error };
    }
    return { data: parse(json), error: null };
  } catch (err) {
    return { data: null, error: err instanceof Error ? err.message : 'Ağ hatası.' };
  } finally {
    clearTimeout(timer);
  }
}

export function requestPasswordReset(email: string, redirectTo?: string, timeoutMs = 6000): Promise<AuthResponse<true>> {
  return recoveryRequest('recover', 'POST', { email, ...(redirectTo ? { redirect_to: redirectTo } : {}) }, null, () => true, timeoutMs);
}

export function updatePasswordWithRecoveryToken(accessToken: string, newPassword: string, timeoutMs = 6000): Promise<AuthResponse<AuthUser>> {
  return recoveryRequest('user', 'PUT', { password: newPassword }, accessToken, raw => {
    const meta = typeof raw.user_metadata === 'object' && raw.user_metadata !== null
      ? raw.user_metadata as Record<string, unknown> : {};
    return {
      id: String(raw.id || ''), email: typeof raw.email === 'string' ? raw.email : undefined,
      username: typeof meta.username === 'string' ? meta.username : undefined,
      displayName: typeof meta.display_name === 'string' ? meta.display_name : undefined,
    };
  }, timeoutMs);
}
