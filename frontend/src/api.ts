export interface User {
  id: number;
  username: string;
  role: string;
  first_name: string;
  last_name: string;
}

const KEY = 'se-token';

export function getToken(): string {
  return localStorage.getItem(KEY) || '';
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  const token = getToken();
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(path, { ...options, headers });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error((body as any)?.error || `HTTP ${res.status}`);
  }
  return body as T;
}

export async function login(username: string, password: string): Promise<User> {
  const data = await request<{ token: string; user: User }>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  });
  localStorage.setItem(KEY, data.token);
  return data.user;
}

export async function register(payload: {
  username: string; password: string; first_name: string; last_name: string;
  track_id?: number; target_band?: number;
}): Promise<User> {
  const data = await request<{ token: string; user: User }>('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
  localStorage.setItem(KEY, data.token);
  return data.user;
}

export function logout() {
  localStorage.removeItem(KEY);
}

export function me(): Promise<User> {
  return request<User>('/api/me');
}
