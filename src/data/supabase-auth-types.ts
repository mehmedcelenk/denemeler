export interface AuthUser {
  id: string;
  email?: string;
  username?: string;
  displayName?: string;
}

export interface AuthSession {
  accessToken: string;
  refreshToken: string;
  user: AuthUser;
  expiresAt?: number;
}

export interface AuthResponse<T> {
  data: T | null;
  error: string | null;
  invalidRefreshToken?: boolean;
}

