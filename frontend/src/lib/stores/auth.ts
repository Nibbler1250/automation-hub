import { writable, derived } from 'svelte/store';
import { loginApi, logoutApi, getMeApi, type MeResponse } from '$lib/api/auth';

interface AuthUser {
	id: number;
	username: string;
	display_name: string | null;
	email: string | null;
}

interface AuthOrg {
	id: number;
	name: string;
	slug: string;
	role: string;
}

interface AuthState {
	user: AuthUser | null;
	organizations: AuthOrg[];
	currentOrgId: number | null;
	role: string | null;
	loading: boolean;
	error: string | null;
}

function createAuthStore() {
	const { subscribe, set, update } = writable<AuthState>({
		user: null,
		organizations: [],
		currentOrgId: null,
		role: null,
		loading: false,
		error: null,
	});

	return {
		subscribe,

		async login(username: string, password: string) {
			update((s) => ({ ...s, loading: true, error: null }));
			try {
				await loginApi(username, password);
				// Après login, charger le profil complet
				await this.fetchMe();
			} catch (err: any) {
				update((s) => ({
					...s,
					loading: false,
					error: err?.detail || 'Erreur de connexion',
				}));
				throw err;
			}
		},

		async logout() {
			try {
				await logoutApi();
			} catch {
				// Ignorer les erreurs de logout
			}
			set({
				user: null,
				organizations: [],
				currentOrgId: null,
				role: null,
				loading: false,
				error: null,
			});
		},

		async fetchMe() {
			update((s) => ({ ...s, loading: true }));
			try {
				const res = await getMeApi();
				const data = res.data as unknown as MeResponse;
				const currentOrg = data.organizations.find(
					(o) => o.id === data.current_org_id
				);
				set({
					user: data.user,
					organizations: data.organizations,
					currentOrgId: data.current_org_id,
					role: currentOrg?.role ?? null,
					loading: false,
					error: null,
				});
			} catch {
				set({
					user: null,
					organizations: [],
					currentOrgId: null,
					role: null,
					loading: false,
					error: null,
				});
			}
		},

		reset() {
			set({
				user: null,
				organizations: [],
				currentOrgId: null,
				role: null,
				loading: false,
				error: null,
			});
		},
	};
}

export const auth = createAuthStore();

// Stores dérivés pour accès rapide
export const isAuthenticated = derived(auth, ($auth) => $auth.user !== null);
export const userRole = derived(auth, ($auth) => $auth.role);
export const currentUser = derived(auth, ($auth) => $auth.user);
