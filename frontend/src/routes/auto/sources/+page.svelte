<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';

	interface Source {
		id: number;
		name: string;
		source_type: string;
		config: Record<string, any>;
		ai_config: Record<string, any> | null;
		is_active: boolean;
		poll_schedule: string | null;
		last_polled_at: string | null;
		last_error: string | null;
		created_at: string;
	}

	let sources = $state<Source[]>([]);
	let loading = $state(true);
	let expandedId = $state<number | null>(null);
	let actionId = $state<number | null>(null);
	let confirmDeleteId = $state<number | null>(null);

	// Create state
	let creating = $state(false);
	let saving = $state(false);
	let newForm = $state<Partial<Source>>({});

	onMount(loadSources);

	async function loadSources() {
		loading = true;
		try {
			const res = await api.get<Source[]>('/api/v1/auto/sources');
			sources = res.data;
		} catch {
			sources = [];
		} finally {
			loading = false;
		}
	}

	async function handlePoll(id: number) {
		actionId = id;
		try {
			await api.post(`/api/v1/auto/sources/${id}/poll`);
			await loadSources();
		} catch {
			// ignore
		} finally {
			actionId = null;
		}
	}

	async function handleToggle(id: number, active: boolean) {
		actionId = id;
		try {
			if (active) {
				await api.post(`/api/v1/auto/sources/${id}/disable`);
			} else {
				await api.post(`/api/v1/auto/sources/${id}/enable`);
			}
			await loadSources();
		} finally {
			actionId = null;
		}
	}

	async function handleDelete(id: number) {
		if (confirmDeleteId === id) {
			await api.delete(`/api/v1/auto/sources/${id}`);
			confirmDeleteId = null;
			if (expandedId === id) expandedId = null;
			await loadSources();
		} else {
			confirmDeleteId = id;
			setTimeout(() => { if (confirmDeleteId === id) confirmDeleteId = null; }, 3000);
		}
	}

	function toggleExpand(id: number) {
		expandedId = expandedId === id ? null : id;
	}

	function startCreate() {
		creating = true;
		newForm = {
			name: '',
			source_type: 'rss',
			config: {},
			poll_schedule: '',
		};
	}

	async function saveCreate() {
		if (!newForm.name?.trim()) return;
		saving = true;
		try {
			await api.post('/api/v1/auto/sources', {
				name: newForm.name,
				source_type: newForm.source_type || 'rss',
				config: newForm.config || {},
				poll_schedule: newForm.poll_schedule || null,
			});
			creating = false;
			await loadSources();
		} finally {
			saving = false;
		}
	}

	function timeAgo(iso: string | null): string {
		if (!iso) return 'jamais';
		const diff = Date.now() - new Date(iso).getTime();
		const mins = Math.floor(diff / 60000);
		if (mins < 1) return "a l'instant";
		if (mins < 60) return `${mins}m`;
		const hrs = Math.floor(mins / 60);
		if (hrs < 24) return `${hrs}h`;
		const days = Math.floor(hrs / 24);
		return `${days}j`;
	}

	function formatConfig(config: Record<string, any>): string {
		try {
			return JSON.stringify(config, null, 2);
		} catch {
			return String(config);
		}
	}

	const typeColors: Record<string, string> = {
		rss: '#58a6ff',
		api: '#d29922',
		gmail: '#f85149',
		webhook: '#3fb950',
		shell: '#a371f7',
	};
</script>

<svelte:head>
	<title>Sources - Automation Hub</title>
</svelte:head>

<div class="page">
	<div class="page-header">
		<h2>Sources</h2>
		<div class="header-actions">
			<span class="count">{sources.length} sources</span>
			<button class="btn-primary" onclick={startCreate}>+ Creer</button>
		</div>
	</div>

	{#if loading}
		<div class="empty">Chargement...</div>
	{:else}
		<!-- Create form -->
		{#if creating}
			<div class="source-form">
				<div class="form-header">
					<h3>Nouvelle Source</h3>
					<button class="btn-cancel" onclick={() => creating = false}>x</button>
				</div>
				<div class="form-grid">
					<div class="field">
						<label>Nom</label>
						<input class="input" bind:value={newForm.name} placeholder="Ma source RSS" />
					</div>
					<div class="field">
						<label>Type</label>
						<input class="input" bind:value={newForm.source_type} placeholder="rss, api, gmail, webhook, shell" />
					</div>
					<div class="field span-2">
						<label>Schedule (cron)</label>
						<input class="input mono" bind:value={newForm.poll_schedule} placeholder="*/30 * * * *" />
					</div>
				</div>
				<div class="form-actions">
					<button class="btn-secondary" onclick={() => creating = false}>Annuler</button>
					<button class="btn-primary" onclick={saveCreate} disabled={saving || !newForm.name?.trim()}>
						{saving ? 'Saving...' : 'Creer'}
					</button>
				</div>
			</div>
		{/if}

		<!-- Sources table -->
		{#if sources.length === 0 && !creating}
			<div class="empty">Aucune source configuree. Cliquez "+ Creer" pour commencer.</div>
		{:else}
			<table class="tbl">
				<thead>
					<tr>
						<th class="col-status"></th>
						<th class="col-name">Nom</th>
						<th>Type</th>
						<th>Schedule</th>
						<th>Dernier poll</th>
						<th>Erreur</th>
						<th class="col-act">Actions</th>
					</tr>
				</thead>
				<tbody>
					{#each sources as s (s.id)}
						<tr class="source-row" class:inactive={!s.is_active} class:has-error={!!s.last_error} onclick={() => toggleExpand(s.id)}>
							<td>
								<span class="status-dot" style="background: {!s.is_active ? '#484f58' : s.last_error ? '#f85149' : '#3fb950'}"></span>
							</td>
							<td>
								<span class="name-cell">
									<span class="expand-icon">{expandedId === s.id ? '▾' : '▸'}</span>
									<span class="source-name">{s.name}</span>
								</span>
							</td>
							<td>
								<span class="badge" style="border-left: 2px solid {typeColors[s.source_type] || '#8b949e'}">{s.source_type}</span>
							</td>
							<td>
								{#if s.poll_schedule}
									<span class="mono schedule">{s.poll_schedule}</span>
								{:else}
									<span class="muted">manuel</span>
								{/if}
							</td>
							<td>
								<span class="muted">{timeAgo(s.last_polled_at)}</span>
							</td>
							<td>
								{#if s.last_error}
									<span class="error-text" title={s.last_error}>{s.last_error.slice(0, 40)}{s.last_error.length > 40 ? '...' : ''}</span>
								{:else}
									<span class="muted">--</span>
								{/if}
							</td>
							<td>
								<div class="btn-group" onclick={(e) => e.stopPropagation()}>
									<button
										class="act-btn poll"
										onclick={() => handlePoll(s.id)}
										disabled={actionId === s.id}
										title="Poll maintenant"
									>↻</button>
									<button
										class="act-btn"
										class:enable={!s.is_active}
										class:disable={s.is_active}
										onclick={() => handleToggle(s.id, s.is_active)}
										disabled={actionId === s.id}
										title={s.is_active ? 'Desactiver' : 'Activer'}
									>{s.is_active ? '⏸' : '⏵'}</button>
									<button
										class="act-btn delete"
										onclick={() => handleDelete(s.id)}
										title="Supprimer"
									>{confirmDeleteId === s.id ? '?' : '×'}</button>
								</div>
							</td>
						</tr>

						{#if expandedId === s.id}
							<tr class="detail-row">
								<td colspan="7">
									<div class="detail-content">
										<div class="detail-section">
											<span class="detail-label">Config</span>
											<pre class="config-block">{formatConfig(s.config)}</pre>
										</div>
										{#if s.ai_config}
											<div class="detail-section">
												<span class="detail-label">AI Config</span>
												<pre class="config-block">{formatConfig(s.ai_config)}</pre>
											</div>
										{/if}
										<div class="detail-meta">
											<span>id: {s.id}</span>
											<span>cree: {new Date(s.created_at).toLocaleDateString('fr-CA')}</span>
											{#if s.last_polled_at}
												<span>dernier poll: {new Date(s.last_polled_at).toLocaleString('fr-CA')}</span>
											{/if}
										</div>
										{#if s.last_error}
											<div class="detail-section">
												<span class="detail-label">Derniere erreur</span>
												<pre class="config-block error-block">{s.last_error}</pre>
											</div>
										{/if}
									</div>
								</td>
							</tr>
						{/if}
					{/each}
				</tbody>
			</table>
		{/if}
	{/if}
</div>

<style>
	.page { color: #e0e0e0; }
	.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	.page-header h2 { margin: 0; font-size: 1.1rem; }
	.header-actions { display: flex; align-items: center; gap: 1rem; }
	.count { color: #8b949e; font-size: 0.8rem; }
	.empty { color: #8b949e; padding: 2rem; text-align: center; }

	.btn-primary { background: #238636; color: #fff; border: none; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-primary:hover { background: #2ea043; }
	.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }
	.btn-secondary { background: #21262d; color: #8b949e; border: 1px solid #30363d; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-secondary:hover { color: #e0e0e0; border-color: #484f58; }
	.btn-cancel { background: none; border: none; color: #8b949e; font-size: 1rem; cursor: pointer; }

	/* Table */
	.tbl { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
	.tbl th { text-align: left; padding: 0.5rem 0.6rem; color: #484f58; font-weight: 600; font-size: 0.65rem; text-transform: uppercase; border-bottom: 1px solid #2d333b; }
	.tbl td { padding: 0.5rem 0.6rem; border-bottom: 1px solid #1c2128; vertical-align: middle; }
	.col-status { width: 24px; }
	.col-name { width: 240px; }
	.col-act { width: 90px; }

	.source-row { cursor: pointer; }
	.source-row:hover { background: #1c2128; }
	.source-row.inactive { opacity: 0.5; }
	.source-row.has-error { border-left: 2px solid #f85149; }

	.status-dot {
		display: inline-block;
		width: 8px;
		height: 8px;
		border-radius: 50%;
	}

	.name-cell { display: flex; align-items: center; gap: 0.3rem; }
	.expand-icon { color: #484f58; font-size: 0.7rem; width: 12px; flex-shrink: 0; }
	.source-name { color: #e0e0e0; font-size: 0.82rem; }

	.badge { background: #21262d; color: #8b949e; padding: 2px 6px; border-radius: 3px; font-size: 0.68rem; }
	.mono { font-family: 'JetBrains Mono', monospace; }
	.schedule { font-size: 0.72rem; color: #8b949e; }
	.muted { color: #8b949e; font-size: 0.75rem; }
	.error-text { color: #f85149; font-size: 0.7rem; }

	.btn-group { display: flex; gap: 2px; }
	.act-btn {
		background: none;
		border: 1px solid #30363d;
		color: #8b949e;
		padding: 3px 6px;
		border-radius: 3px;
		cursor: pointer;
		font-size: 0.7rem;
	}
	.act-btn:hover { color: #e0e0e0; border-color: #484f58; }
	.act-btn:disabled { opacity: 0.3; cursor: not-allowed; }
	.act-btn.poll { color: #58a6ff; }
	.act-btn.enable { color: #3fb950; }
	.act-btn.disable { color: #f85149; }
	.act-btn.delete { color: #f85149; }

	/* Detail row */
	.detail-row td { padding: 0; border-bottom: 1px solid #2d333b; }
	.detail-content { padding: 0.75rem 1rem 0.75rem 2rem; background: #161b22; }
	.detail-section { margin-bottom: 0.75rem; }
	.detail-section:last-child { margin-bottom: 0; }
	.detail-label { font-size: 0.65rem; color: #484f58; text-transform: uppercase; display: block; margin-bottom: 0.3rem; }
	.detail-meta { display: flex; gap: 1.5rem; font-size: 0.72rem; color: #484f58; font-family: 'JetBrains Mono', monospace; margin-bottom: 0.75rem; }

	.config-block {
		background: #0d1117; border: 1px solid #2d333b; border-radius: 4px;
		padding: 0.5rem 0.75rem; font-family: 'JetBrains Mono', monospace;
		font-size: 0.72rem; color: #8b949e; margin: 0;
		white-space: pre-wrap; word-break: break-word;
	}
	.config-block.error-block { border-color: #3d1c1c; color: #f85149; }

	/* Create form */
	.source-form {
		background: #161b22; border: 1px solid #30363d; border-radius: 6px;
		padding: 1rem; margin-bottom: 1rem;
	}
	.form-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.75rem; }
	.form-header h3 { margin: 0; font-size: 0.9rem; }
	.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.6rem; }
	.field { display: flex; flex-direction: column; gap: 0.2rem; }
	.field label { font-size: 0.65rem; color: #484f58; text-transform: uppercase; }
	.span-2 { grid-column: span 2; }

	.input {
		background: #0d1117; border: 1px solid #30363d; color: #e0e0e0;
		padding: 0.35rem 0.5rem; border-radius: 3px; font-size: 0.78rem;
	}
	.input:focus { border-color: #58a6ff; outline: none; }
	.input.mono { font-family: 'JetBrains Mono', monospace; }

	.form-actions { display: flex; justify-content: flex-end; gap: 0.5rem; margin-top: 0.75rem; }
</style>
