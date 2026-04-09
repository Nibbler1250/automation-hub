<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { api } from '$lib/api/client';

	interface Template {
		id: number;
		name: string;
		description: string | null;
		category: string;
		icon: string | null;
		automation_type: string;
		default_config: Record<string, unknown>;
		default_schedule: string | null;
		required_services: string[];
		difficulty: string;
	}

	let templates = $state<Template[]>([]);
	let loading = $state(true);
	let filterCategory = $state('');
	let creating = $state(false);
	let error = $state('');

	const categories = [
		{ value: '', label: 'Toutes' },
		{ value: 'monitoring', label: 'Monitoring' },
		{ value: 'communication', label: 'Communication' },
		{ value: 'data', label: 'Data / Feed' },
		{ value: 'ai', label: 'AI / Intelligence' },
		{ value: 'devops', label: 'DevOps' },
		{ value: 'security', label: 'Sécurité' },
	];

	const difficultyColors: Record<string, string> = {
		easy: '#3fb950',
		medium: '#d29922',
		advanced: '#f85149',
	};

	async function loadTemplates() {
		loading = true;
		try {
			const params = filterCategory ? `?category=${filterCategory}` : '';
			const res = await api.get<Template[]>(`/api/v1/auto/automations/templates${params}`);
			templates = res.data;
		} catch {
			templates = [];
		} finally {
			loading = false;
		}
	}

	async function createFromTemplate(templateId: number) {
		creating = true;
		error = '';
		try {
			await api.post(`/api/v1/auto/automations/from-template/${templateId}`, {});
			goto('/auto/automations');
		} catch (err: any) {
			error = err?.detail || 'Erreur lors de la création';
		} finally {
			creating = false;
		}
	}

	let filtered = $derived(templates);

	onMount(loadTemplates);
</script>

<div class="templates-page">
	<div class="page-header">
		<h2>Nouvelle Automation</h2>
		<a href="/auto/automations" class="back-link">← Retour aux automations</a>
	</div>

	<div class="filters">
		{#each categories as cat}
			<button
				class="filter-btn"
				class:active={filterCategory === cat.value}
				onclick={() => { filterCategory = cat.value; loadTemplates(); }}
			>
				{cat.label}
			</button>
		{/each}
	</div>

	{#if error}
		<div class="error">{error}</div>
	{/if}

	{#if loading}
		<p class="muted">Chargement des templates...</p>
	{:else}
		<div class="templates-grid">
			{#each filtered as template}
				<div class="template-card">
					<div class="template-icon">{template.icon || '⚡'}</div>
					<div class="template-info">
						<h4>{template.name}</h4>
						<p class="template-desc">{template.description}</p>
						<div class="template-meta">
							<span class="badge badge-cat">{template.category}</span>
							<span class="badge" style="color: {difficultyColors[template.difficulty] || '#8b949e'}">
								{template.difficulty}
							</span>
							{#if template.default_schedule}
								<span class="badge badge-sched">{template.default_schedule}</span>
							{/if}
						</div>
						{#if template.required_services.length > 0}
							<div class="template-services">
								{#each template.required_services as svc}
									<span class="service-tag">{svc}</span>
								{/each}
							</div>
						{/if}
					</div>
					<button
						class="create-btn"
						onclick={() => createFromTemplate(template.id)}
						disabled={creating}
					>
						+
					</button>
				</div>
			{/each}
		</div>
	{/if}
</div>

<style>
	.templates-page { padding: 1.5rem; color: var(--color-text, #e0e0e0); }
	.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	.page-header h2 { font-family: 'JetBrains Mono', monospace; margin: 0; }
	.back-link { color: var(--color-text-muted, #8b949e); text-decoration: none; font-size: 0.85rem; }
	.back-link:hover { color: var(--color-primary, #58a6ff); }

	.filters { display: flex; gap: 0.25rem; margin-bottom: 1.5rem; flex-wrap: wrap; }
	.filter-btn {
		background: var(--color-bg, #0f1117);
		color: var(--color-text-muted, #8b949e);
		border: 1px solid var(--color-border, #30363d);
		padding: 0.35rem 0.75rem;
		border-radius: 4px;
		cursor: pointer;
		font-size: 0.8rem;
	}
	.filter-btn.active { color: var(--color-primary, #58a6ff); border-color: var(--color-primary, #58a6ff); background: rgba(88, 166, 255, 0.1); }

	.error { background: rgba(248, 81, 73, 0.15); color: #f85149; padding: 0.75rem; border-radius: 4px; margin-bottom: 1rem; }
	.muted { color: var(--color-text-muted, #8b949e); }

	.templates-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 0.75rem; }

	.template-card {
		display: flex;
		gap: 0.75rem;
		padding: 1rem;
		background: var(--color-surface, #161b22);
		border: 1px solid var(--color-border, #30363d);
		border-radius: 6px;
		transition: border-color 0.15s;
	}
	.template-card:hover { border-color: var(--color-primary, #58a6ff); }

	.template-icon { font-size: 1.5rem; flex-shrink: 0; width: 36px; text-align: center; padding-top: 2px; }
	.template-info { flex: 1; min-width: 0; }
	.template-info h4 { margin: 0 0 0.25rem; font-size: 0.9rem; }
	.template-desc { margin: 0; font-size: 0.8rem; color: var(--color-text-muted, #8b949e); line-height: 1.4; }
	.template-meta { display: flex; gap: 0.4rem; margin-top: 0.5rem; flex-wrap: wrap; }

	.badge { display: inline-block; padding: 1px 6px; border-radius: 3px; font-size: 0.65rem; background: rgba(139, 148, 158, 0.15); }
	.badge-cat { background: rgba(88, 166, 255, 0.15); color: #58a6ff; }
	.badge-sched { font-family: 'JetBrains Mono', monospace; }

	.template-services { margin-top: 0.4rem; display: flex; gap: 0.3rem; }
	.service-tag { font-size: 0.6rem; padding: 1px 5px; border-radius: 2px; background: rgba(63, 185, 80, 0.12); color: #3fb950; }

	.create-btn {
		background: var(--color-primary, #58a6ff);
		color: #fff;
		border: none;
		width: 32px;
		height: 32px;
		border-radius: 4px;
		font-size: 1.2rem;
		cursor: pointer;
		flex-shrink: 0;
		align-self: center;
	}
	.create-btn:hover:not(:disabled) { opacity: 0.85; }
	.create-btn:disabled { opacity: 0.4; cursor: not-allowed; }
</style>
