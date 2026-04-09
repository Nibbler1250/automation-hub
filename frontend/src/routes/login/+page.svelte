<script lang="ts">
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/auth';

	let username = $state('');
	let password = $state('');
	let error = $state('');
	let loading = $state(false);

	async function handleLogin(e: Event) {
		e.preventDefault();
		error = '';
		loading = true;
		try {
			await auth.login(username, password);
			goto('/auto');
		} catch (err: any) {
			error = err?.detail || 'Identifiants invalides';
		} finally {
			loading = false;
		}
	}
</script>

<div class="login-container">
	<div class="login-card">
		<div class="login-header">
			<h1>Automation Hub</h1>
			<p>Monitoring & Configuration</p>
		</div>

		<form onsubmit={handleLogin}>
			{#if error}
				<div class="error-banner">{error}</div>
			{/if}

			<div class="field">
				<label for="username">Utilisateur</label>
				<input
					id="username"
					type="text"
					bind:value={username}
					placeholder="admin"
					autocomplete="username"
					required
				/>
			</div>

			<div class="field">
				<label for="password">Mot de passe</label>
				<input
					id="password"
					type="password"
					bind:value={password}
					placeholder="••••••••"
					autocomplete="current-password"
					required
				/>
			</div>

			<button type="submit" disabled={loading}>
				{loading ? 'Connexion...' : 'Se connecter'}
			</button>
		</form>
	</div>
</div>

<style>
	.login-container {
		display: flex;
		align-items: center;
		justify-content: center;
		min-height: 100vh;
		background: var(--color-bg, #0f1117);
	}

	.login-card {
		width: 100%;
		max-width: 380px;
		padding: 2rem;
		background: var(--color-surface, #161b22);
		border: 1px solid var(--color-border, #30363d);
		border-radius: 8px;
	}

	.login-header {
		text-align: center;
		margin-bottom: 2rem;
	}

	.login-header h1 {
		color: var(--color-text, #e0e0e0);
		font-size: 1.5rem;
		font-family: 'JetBrains Mono', monospace;
		margin: 0;
	}

	.login-header p {
		color: var(--color-text-muted, #8b949e);
		font-size: 0.85rem;
		margin: 0.5rem 0 0;
	}

	.error-banner {
		background: rgba(248, 81, 73, 0.15);
		color: #f85149;
		padding: 0.75rem;
		border-radius: 4px;
		font-size: 0.85rem;
		margin-bottom: 1rem;
		border: 1px solid rgba(248, 81, 73, 0.3);
	}

	.field {
		margin-bottom: 1rem;
	}

	.field label {
		display: block;
		color: var(--color-text-muted, #8b949e);
		font-size: 0.8rem;
		margin-bottom: 0.4rem;
	}

	.field input {
		width: 100%;
		padding: 0.6rem 0.75rem;
		background: var(--color-bg, #0f1117);
		color: var(--color-text, #e0e0e0);
		border: 1px solid var(--color-border, #30363d);
		border-radius: 4px;
		font-family: 'JetBrains Mono', monospace;
		font-size: 0.9rem;
		outline: none;
		box-sizing: border-box;
	}

	.field input:focus {
		border-color: var(--color-primary, #58a6ff);
	}

	button {
		width: 100%;
		padding: 0.7rem;
		background: var(--color-primary, #58a6ff);
		color: #fff;
		border: none;
		border-radius: 4px;
		font-size: 0.9rem;
		cursor: pointer;
		font-family: 'JetBrains Mono', monospace;
		margin-top: 0.5rem;
	}

	button:hover:not(:disabled) {
		opacity: 0.9;
	}

	button:disabled {
		opacity: 0.5;
		cursor: not-allowed;
	}
</style>
