<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';

	interface AuditLog {
		id: number;
		user_id: number | null;
		action: string;
		resource_type: string;
		resource_id: number | null;
		payload: Record<string, unknown> | null;
		ip_address: string | null;
		created_at: string;
	}

	let logs = $state<AuditLog[]>([]);
	let loading = $state(true);
	let filterAction = $state('');
	let filterResource = $state('');

	async function loadLogs() {
		loading = true;
		try {
			const params = new URLSearchParams();
			if (filterAction) params.set('action', filterAction);
			if (filterResource) params.set('resource_type', filterResource);
			const qs = params.toString();
			const res = await api.get<AuditLog[]>(`/api/v1/auto/audit${qs ? '?' + qs : ''}`);
			logs = res.data;
		} catch {
			logs = [];
		} finally {
			loading = false;
		}
	}

	function formatTime(iso: string) {
		try {
			const d = new Date(iso);
			return d.toLocaleString('fr-CA', { hour12: false });
		} catch {
			return iso;
		}
	}

	const actionColors: Record<string, string> = {
		create: '#3fb950',
		update: '#d29922',
		delete: '#f85149',
	};

	onMount(loadLogs);
</script>

<div class="audit-page">
	<h2>Journal d'audit</h2>

	<div class="filters">
		<select bind:value={filterAction} onchange={loadLogs}>
			<option value="">Toutes les actions</option>
			<option value="create">Create</option>
			<option value="update">Update</option>
			<option value="delete">Delete</option>
		</select>
		<select bind:value={filterResource} onchange={loadLogs}>
			<option value="">Toutes les ressources</option>
			<option value="projects">Projects</option>
			<option value="machines">Machines</option>
			<option value="jobs">Jobs</option>
			<option value="automations">Automations</option>
			<option value="sources">Sources</option>
			<option value="skills">Skills</option>
			<option value="alerts">Alerts</option>
		</select>
	</div>

	{#if loading}
		<p class="muted">Chargement...</p>
	{:else if logs.length === 0}
		<p class="muted">Aucun log d'audit</p>
	{:else}
		<table class="data-table">
			<thead>
				<tr>
					<th>Date</th>
					<th>Action</th>
					<th>Ressource</th>
					<th>ID</th>
					<th>IP</th>
					<th>Payload</th>
				</tr>
			</thead>
			<tbody>
				{#each logs as log}
					<tr>
						<td class="mono">{formatTime(log.created_at)}</td>
						<td>
							<span
								class="action-badge"
								style="color: {actionColors[log.action] || '#8b949e'}"
							>
								{log.action}
							</span>
						</td>
						<td>{log.resource_type}</td>
						<td class="mono">{log.resource_id ?? '-'}</td>
						<td class="muted mono">{log.ip_address ?? '-'}</td>
						<td class="payload">
							{#if log.payload}
								<code>{JSON.stringify(log.payload, null, 0).slice(0, 80)}</code>
							{:else}
								<span class="muted">-</span>
							{/if}
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}
</div>

<style>
	.audit-page {
		padding: 1.5rem;
		color: var(--color-text, #e0e0e0);
	}

	h2 {
		font-family: 'JetBrains Mono', monospace;
		margin: 0 0 1rem;
	}

	.filters {
		display: flex;
		gap: 0.5rem;
		margin-bottom: 1rem;
	}

	select {
		background: var(--color-bg, #0f1117);
		color: var(--color-text, #e0e0e0);
		border: 1px solid var(--color-border, #30363d);
		padding: 0.4rem 0.6rem;
		border-radius: 4px;
		font-size: 0.8rem;
	}

	.muted { color: var(--color-text-muted, #8b949e); }
	.mono { font-family: 'JetBrains Mono', monospace; font-size: 0.8rem; }

	.data-table {
		width: 100%;
		border-collapse: collapse;
		font-size: 0.8rem;
	}

	.data-table th,
	.data-table td {
		padding: 0.5rem 0.6rem;
		text-align: left;
		border-bottom: 1px solid var(--color-border, #30363d);
	}

	.data-table th {
		color: var(--color-text-muted, #8b949e);
		font-weight: 500;
		font-size: 0.7rem;
		text-transform: uppercase;
	}

	.action-badge {
		font-weight: 600;
		text-transform: uppercase;
		font-size: 0.7rem;
	}

	.payload code {
		background: rgba(88, 166, 255, 0.1);
		padding: 2px 4px;
		border-radius: 2px;
		font-size: 0.7rem;
		color: var(--color-text-muted, #8b949e);
	}
</style>
