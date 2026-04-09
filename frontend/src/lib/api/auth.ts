import { api } from './client';

export interface LoginResponse {
	token: string;
	user: { id: number; username: string; display_name: string | null };
	org_id: number | null;
}

export interface MeResponse {
	user: { id: number; username: string; display_name: string | null; email: string | null };
	organizations: Array<{ id: number; name: string; slug: string; role: string }>;
	current_org_id: number | null;
}

export function loginApi(username: string, password: string) {
	return api.post<LoginResponse>('/api/v1/auth/login', { username, password });
}

export function logoutApi() {
	return api.post('/api/v1/auth/logout');
}

export function getMeApi() {
	return api.get<MeResponse>('/api/v1/auth/me');
}

export function registerApi(username: string, email: string, password: string) {
	return api.post('/api/v1/auth/register', { username, email, password });
}
