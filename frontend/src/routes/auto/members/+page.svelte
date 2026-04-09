<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import PermissionGate from '$lib/components/PermissionGate.svelte';

	interface Member {
		id: number;
		user_id: number;
		username: string;
		email: string;
		display_name: string | null;
		role: string;
		is_active: boolean;
	}

	let members = $state<Member[]>([]);
	let loading = $state(true);
	let error = $state('');
	let newUsername = $state('');
	let newRole = $state('viewer');

	// Creer un nouveau user
	let showCreateUser = $state(false);
	let createUsername = $state('');
	let createEmail = $state('');
	let createPassword = $state('');
	let createDisplayName = $state('');
	let createRole = $state('viewer');
	let creating = $state(false);

	async function createUser() {
		if (!createUsername.trim() || !createEmail.trim() || !createPassword.trim()) return;
		creating = true;
		error = '';
		try {
			await api.post('/api/v1/auth/register', {
				username: createUsername,
				email: createEmail,
				password: createPassword,
				display_name: createDisplayName || null,
			});
			// Changer le role si pas viewer
			if (createRole !== 'viewer') {
				// Le register ajoute comme viewer, on update le role apres
				const res = await api.get<Member[]>('/api/v1/auth/org/members');
				const newMember = res.data.find((m: Member) => m.username === createUsername);
				if (newMember) {
					await api.patch(`/api/v1/auth/org/members/${newMember.user_id}`, { role: createRole });
				}
			}
			// Reset
			createUsername = '';
			createEmail = '';
			createPassword = '';
			createDisplayName = '';
			createRole = 'viewer';
			showCreateUser = false;
			await loadMembers();
		} catch (err: any) {
			error = err?.detail || 'Erreur lors de la creation';
		} finally {
			creating = false;
		}
	}

	async function loadMembers() {
		loading = true;
		try {
			const res = await api.get<Member[]>('/api/v1/auth/org/members');
			members = res.data;
		} catch (err: any) {
			error = err?.detail || 'Erreur de chargement';
		} finally {
			loading = false;
		}
	}

	async function addMember() {
		if (!newUsername.trim()) return;
		try {
			await api.post('/api/v1/auth/org/members', {
				username: newUsername,
				role: newRole,
			});
			newUsername = '';
			await loadMembers();
		} catch (err: any) {
			error = err?.detail || "Erreur lors de l'ajout";
		}
	}

	async function changeRole(userId: number, role: string) {
		try {
			await api.patch(`/api/v1/auth/org/members/${userId}`, { role });
			await loadMembers();
		} catch (err: any) {
			error = err?.detail || 'Erreur de mise à jour';
		}
	}

	async function removeMember(userId: number) {
		if (!confirm('Retirer ce membre ?')) return;
		try {
			await api.delete(`/api/v1/auth/org/members/${userId}`);
			await loadMembers();
		} catch (err: any) {
			error = err?.detail || 'Erreur de suppression';
		}
	}

	onMount(loadMembers);
</script>

<div class="members-page">
	<h2>Membres de l'organisation</h2>

	{#if error}
		<div class="error">{error}</div>
	{/if}

	{#if loading}
		<p class="muted">Chargement...</p>
	{:else}
		<table class="data-table">
			<thead>
				<tr>
					<th>Utilisateur</th>
					<th>Email</th>
					<th>Rôle</th>
					<th>Statut</th>
					<th>Actions</th>
				</tr>
			</thead>
			<tbody>
				{#each members as member}
					<tr>
						<td>{member.display_name || member.username}</td>
						<td class="muted">{member.email}</td>
						<td>
							<PermissionGate permission="admin:members">
								{#snippet children()}
									<select
										value={member.role}
										onchange={(e) => changeRole(member.user_id, (e.target as HTMLSelectElement).value)}
									>
										<option value="admin">Admin</option>
										<option value="operator">Operator</option>
										<option value="viewer">Viewer</option>
									</select>
								{/snippet}
								{#snippet fallback()}
									<span class="badge badge-{member.role}">{member.role}</span>
								{/snippet}
							</PermissionGate>
						</td>
						<td>
							<span class="dot {member.is_active ? 'dot-green' : 'dot-gray'}"></span>
							{member.is_active ? 'Actif' : 'Inactif'}
						</td>
						<td>
							<PermissionGate permission="admin:members">
								{#snippet children()}
									<button class="btn-danger" onclick={() => removeMember(member.user_id)}>
										Retirer
									</button>
								{/snippet}
							</PermissionGate>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>

		<PermissionGate permission="admin:members">
			{#snippet children()}
				<!-- Creer un nouveau utilisateur -->
				<div class="add-member">
					<div class="section-header">
						<h3>Nouveau compte utilisateur</h3>
						<button class="btn-toggle" onclick={() => showCreateUser = !showCreateUser}>
							{showCreateUser ? 'Annuler' : '+ Creer un compte'}
						</button>
					</div>
					{#if showCreateUser}
						<form onsubmit={(e) => { e.preventDefault(); createUser(); }} class="create-form">
							<div class="form-field">
								<label for="create-username">Nom d'utilisateur</label>
								<input id="create-username" type="text" bind:value={createUsername} placeholder="ex: caroline" required minlength="3" />
								<span class="hint">Min. 3 caracteres, lettres/chiffres/tirets uniquement</span>
							</div>
							<div class="form-field">
								<label for="create-email">Adresse email</label>
								<input id="create-email" type="email" bind:value={createEmail} placeholder="ex: caroline@gmail.com" required />
							</div>
							<div class="form-field">
								<label for="create-password">Mot de passe</label>
								<input id="create-password" type="password" bind:value={createPassword} placeholder="Minimum 8 caracteres" required minlength="8" />
							</div>
							<div class="form-field">
								<label for="create-display">Nom complet (optionnel)</label>
								<input id="create-display" type="text" bind:value={createDisplayName} placeholder="ex: Caroline Roy" />
							</div>
							<div class="form-field">
								<label for="create-role">Role</label>
								<select id="create-role" bind:value={createRole}>
									<option value="viewer">Viewer — lecture seule</option>
									<option value="operator">Operator — lecture + execution</option>
									<option value="admin">Admin — acces complet</option>
								</select>
							</div>
							<button type="submit" class="btn-create" disabled={creating || !createUsername || !createEmail || !createPassword}>
								{creating ? 'Creation en cours...' : 'Creer le compte'}
							</button>
						</form>
					{/if}
				</div>
			{/snippet}
		</PermissionGate>
	{/if}
</div>

<style>
	.members-page {
		padding: 1.5rem;
		color: var(--color-text, #e0e0e0);
	}

	h2 {
		font-family: 'JetBrains Mono', monospace;
		margin: 0 0 1.5rem;
	}

	.error {
		background: rgba(248, 81, 73, 0.15);
		color: #f85149;
		padding: 0.75rem;
		border-radius: 4px;
		margin-bottom: 1rem;
	}

	.muted { color: var(--color-text-muted, #8b949e); }

	.data-table {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.85rem;
	}

	.data-table th,
	.data-table td {
		padding: 0.6rem 0.75rem;
		text-align: left;
		border-bottom: 1px solid var(--color-border, #30363d);
	}

	.data-table th {
		color: var(--color-text-muted, #8b949e);
		font-weight: 500;
		font-size: 0.75rem;
		text-transform: uppercase;
	}

	.dot {
		display: inline-block;
		width: 8px;
		height: 8px;
		border-radius: 50%;
		margin-right: 4px;
	}
	.dot-green { background: #3fb950; }
	.dot-gray { background: #484f58; }

	.badge {
		padding: 2px 8px;
		border-radius: 3px;
		font-size: 0.75rem;
	}
	.badge-admin { background: rgba(88, 166, 255, 0.2); color: #58a6ff; }
	.badge-operator { background: rgba(210, 153, 34, 0.2); color: #d29922; }
	.badge-viewer { background: rgba(139, 148, 158, 0.2); color: #8b949e; }

	select, input {
		background: var(--color-bg, #0f1117);
		color: var(--color-text, #e0e0e0);
		border: 1px solid var(--color-border, #30363d);
		padding: 0.4rem 0.6rem;
		border-radius: 4px;
		font-size: 0.85rem;
	}

	.add-member {
		margin-top: 2rem;
		padding-top: 1.5rem;
		border-top: 1px solid var(--color-border, #30363d);
	}

	.add-member form {
		display: flex;
		gap: 0.5rem;
		align-items: center;
	}

	button {
		background: var(--color-primary, #58a6ff);
		color: #fff;
		border: none;
		padding: 0.4rem 0.75rem;
		border-radius: 4px;
		cursor: pointer;
		font-size: 0.85rem;
	}

	.btn-danger {
		background: rgba(248, 81, 73, 0.15);
		color: #f85149;
	}

	.section-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 0.75rem;
	}

	.section-header h3 { margin: 0; }

	.btn-toggle {
		background: var(--color-primary, #58a6ff);
		color: #fff;
		border: none;
		padding: 0.35rem 0.75rem;
		border-radius: 4px;
		cursor: pointer;
		font-size: 0.8rem;
	}

	.create-form {
		display: flex;
		flex-direction: column;
		gap: 1rem;
		max-width: 400px;
	}

	.form-field {
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
	}

	.form-field label {
		color: var(--color-text, #e0e0e0);
		font-size: 0.8rem;
		font-weight: 500;
	}

	.form-field input, .form-field select {
		width: 100%;
		box-sizing: border-box;
	}

	.hint {
		font-size: 0.7rem;
		color: var(--color-text-muted, #8b949e);
	}

	.btn-create {
		background: #3fb950;
		color: #fff;
		border: none;
		padding: 0.6rem 1rem;
		border-radius: 4px;
		cursor: pointer;
		font-size: 0.85rem;
		font-weight: 500;
		margin-top: 0.5rem;
	}

	.btn-create:hover:not(:disabled) { opacity: 0.9; }
	.btn-create:disabled { opacity: 0.4; cursor: not-allowed; }
</style>
