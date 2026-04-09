<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import { goto } from '$app/navigation';
	import {
		enableAutoHubAutomation,
		disableAutoHubAutomation,
		runAutoHubAutomation,
		getAutomationResults,
		createAutoHubAutomation,
		deleteAutoHubAutomation,
		duplicateAutomation,
		exportAutomation,
		importAutomation,
		getSkills,
	} from '$lib/api/auto';
	import type { AISkill } from '$types/auto';

	interface Automation {
		id: number;
		name: string;
		automation_type: string;
		is_active: boolean;
		schedule: string | null;
		last_run_at: string | null;
		last_result: string | Record<string, unknown> | null;
		project_id: number | null;
		config: string | Record<string, unknown>;
		ai_config: string | Record<string, unknown> | null;
		action_config: string | Record<string, unknown> | null;
		created_at: string;
	}

	interface AutoResult {
		id: number;
		status: string;
		started_at: string | null;
		finished_at: string | null;
		error: string | null;
		input_data: string | null;
		ai_response: string | null;
		actions_executed: string | null;
	}

	let automations = $state<Automation[]>([]);
	let skills = $state<AISkill[]>([]);
	let loading = $state(true);
	let actionId = $state<number | null>(null);
	let expandedId = $state<number | null>(null);
	let results = $state<Record<number, AutoResult[]>>({});
	let confirmDeleteId = $state<number | null>(null);
	let runningMsg = $state<Record<number, string>>({});

	async function loadAutomations() {
		loading = true;
		try {
			const [res, skillsRes] = await Promise.all([
				api.get<Automation[]>('/api/v1/auto/automations'),
				getSkills(),
			]);
			automations = res.data;
			skills = skillsRes.data || [];
		} catch {
			automations = [];
		} finally {
			loading = false;
		}
	}

	async function handleRun(id: number) {
		actionId = id;
		runningMsg[id] = 'En cours...';
		try {
			await runAutoHubAutomation(id);
			runningMsg[id] = 'Declenche!';
			// Wait for result
			setTimeout(async () => {
				await loadAutomations();
				if (expandedId === id) {
					const res = await getAutomationResults(id, 5);
					results[id] = res.data;
				}
				runningMsg[id] = '';
			}, 3000);
		} catch {
			runningMsg[id] = 'Echec';
		} finally {
			actionId = null;
		}
	}

	async function handleToggle(id: number, active: boolean) {
		actionId = id;
		try {
			if (active) {
				await disableAutoHubAutomation(id);
			} else {
				await enableAutoHubAutomation(id);
			}
			await loadAutomations();
		} finally {
			actionId = null;
		}
	}

	async function handleDelete(id: number) {
		if (confirmDeleteId === id) {
			await deleteAutoHubAutomation(id);
			confirmDeleteId = null;
			await loadAutomations();
		} else {
			confirmDeleteId = id;
			setTimeout(() => { if (confirmDeleteId === id) confirmDeleteId = null; }, 3000);
		}
	}

	async function handleDuplicate(id: number) {
		actionId = id;
		try {
			const res = await duplicateAutomation(id);
			await loadAutomations();
			goto(`/auto/automations/${res.data.id}`);
		} catch { /* ignore */ }
		finally { actionId = null; }
	}

	async function handleExport(id: number) {
		try {
			const res = await exportAutomation(id);
			const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' });
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			const auto = automations.find(a => a.id === id);
			a.download = `automation-${auto?.name?.replace(/\s+/g, '-').toLowerCase() || id}.json`;
			a.click();
			URL.revokeObjectURL(url);
		} catch { /* ignore */ }
	}

	let importFileInput: HTMLInputElement;

	async function handleImportFile(event: Event) {
		const input = event.target as HTMLInputElement;
		const file = input.files?.[0];
		if (!file) return;
		try {
			const text = await file.text();
			const data = JSON.parse(text);
			const res = await importAutomation(data);
			await loadAutomations();
			goto(`/auto/automations/${res.data.id}`);
		} catch { /* ignore */ }
		finally { input.value = ''; }
	}

	async function toggleExpand(id: number) {
		if (expandedId === id) {
			expandedId = null;
			return;
		}
		expandedId = id;
		if (!results[id]) {
			try {
				const res = await getAutomationResults(id, 5);
				results[id] = res.data;
			} catch {
				results[id] = [];
			}
		}
	}

	// --- Parse helpers ---
	function parseJson(val: unknown): Record<string, unknown> {
		if (!val) return {};
		if (typeof val === 'object') return val as Record<string, unknown>;
		try { return JSON.parse(val as string); } catch { return {}; }
	}

	function getCollectInfo(auto: Automation): { type: string; summary: string } {
		const c = parseJson(auto.config);
		const type = (c.type as string) || (c.collector_type as string) || auto.automation_type || '?';
		let summary = '';
		if (c.command) summary = String(c.command).slice(0, 60);
		else if (c.url) summary = String(c.url).slice(0, 60);
		else if (c.repo) summary = String(c.repo);
		else if (c.query) summary = String(c.query).slice(0, 60);
		return { type, summary };
	}

	function getAiInfo(auto: Automation): { skill: string; model: string } | null {
		const ai = parseJson(auto.ai_config);
		if (!auto.ai_config) return null;
		const skill = (ai.skill_name as string) || (ai.skill as string) || '';
		const model = (ai.model as string) || '';
		return { skill, model };
	}

	function getActionInfo(auto: Automation): string[] {
		const ac = parseJson(auto.action_config);
		const actions = (ac.actions as any[]) || [];
		return actions.map((a: any) => a.type || a.action_type || '?');
	}

	function getLastError(auto: Automation): string | null {
		const result = parseJson(auto.last_result);
		if (result.error) return String(result.error).slice(0, 80);
		if (result.status === 'failed') return 'Execution echouee';
		return null;
	}

	function getStatusColor(auto: Automation): string {
		if (!auto.is_active) return '#484f58';
		const result = parseJson(auto.last_result);
		if (result.error || result.status === 'failed') return '#f85149';
		return '#3fb950';
	}

	function timeAgo(iso: string | null): string {
		if (!iso) return 'jamais';
		const diff = Date.now() - new Date(iso).getTime();
		const mins = Math.floor(diff / 60000);
		if (mins < 1) return 'a l\'instant';
		if (mins < 60) return `${mins}m`;
		const hrs = Math.floor(mins / 60);
		if (hrs < 24) return `${hrs}h`;
		const days = Math.floor(hrs / 24);
		return `${days}j`;
	}

	function cronToHuman(cron: string): string {
		if (!cron) return 'Manuel';
		const parts = cron.split(' ');
		if (parts.length !== 5) return cron;
		const [min, hour, , , dow] = parts;
		const days: Record<string, string> = { '*': 'chaque jour', '1-5': 'lun-ven', '6,0': 'weekend' };
		if (min.startsWith('*/')) return `/ ${min.slice(2)} min`;
		if (hour.startsWith('*/')) return `/ ${hour.slice(2)}h`;
		let time = '';
		if (hour !== '*' && min !== '*') time = `${hour.padStart(2, '0')}:${min.padStart(2, '0')}`;
		if (time && dow !== '*') return `${days[dow] || dow} ${time}`;
		if (time) return `${days[dow] || 'chaque jour'} ${time}`;
		return cron;
	}

	function durationStr(started: string | null, finished: string | null): string {
		if (!started || !finished) return '--';
		const ms = new Date(finished).getTime() - new Date(started).getTime();
		if (ms < 1000) return ms + 'ms';
		if (ms < 60000) return (ms / 1000).toFixed(1) + 's';
		return (ms / 60000).toFixed(1) + 'min';
	}

	const actionIcons: Record<string, string> = {
		notify_ntfy: 'ntfy',
		notify_telegram: 'tg',
		webhook: 'hook',
		feed_item: 'feed',
		mark_read: 'read',
	};

	const collectIcons: Record<string, string> = {
		shell_command: 'SSH',
		gmail_monitor: 'Gmail',
		github_issues: 'GitHub',
		feed_digest: 'RSS',
		custom: 'Custom',
	};

	async function createBlank() {
		try {
			const res = await createAutoHubAutomation({
				name: 'Nouvelle automation',
				automation_type: 'custom',
				config: {},
				action_config: {},
			});
			goto(`/auto/automations/${res.data.id}`);
		} catch { /* ignore */ }
	}

	onMount(loadAutomations);
</script>

<svelte:head>
	<title>Automations - Automation Hub</title>
</svelte:head>

<div class="automations-page">
	<div class="page-header">
		<h2>Automations</h2>
		<div class="header-actions">
			<span class="count">{automations.length} total</span>
			<button class="btn-create" onclick={createBlank}>+ Creer</button>
			<a href="/auto/automations/new" class="btn-new">Templates</a>
			<button class="btn-new" onclick={() => importFileInput.click()}>Importer</button>
			<input
				type="file"
				accept=".json"
				style="display:none"
				bind:this={importFileInput}
				onchange={handleImportFile}
			/>
		</div>
	</div>

	{#if loading}
		<div class="loading">Chargement...</div>
	{:else if automations.length === 0}
		<div class="empty">
			Aucune automation configuree.
			<a href="/auto/automations/new">Creer depuis un template</a>
		</div>
	{:else}
		<div class="auto-list">
			{#each automations as auto}
				<div class="auto-card" class:inactive={!auto.is_active} class:has-error={!!getLastError(auto)}>
					<!-- Main row -->
					<div class="auto-main" role="button" tabindex="0" onclick={() => toggleExpand(auto.id)} onkeydown={(e) => e.key === 'Enter' && toggleExpand(auto.id)}>
						<div class="auto-left">
							<span class="status-dot" style="background: {getStatusColor(auto)}"></span>
							<div class="auto-info">
								<div class="auto-name-row">
									<a href="/auto/automations/{auto.id}" class="name-link" onclick={(e) => e.stopPropagation()}>{auto.name}</a>
									{#if auto.schedule}
										<span class="schedule-pill mono">{cronToHuman(auto.schedule)}</span>
									{:else}
										<span class="schedule-pill manual">Manuel</span>
									{/if}
								</div>
								<!-- Pipeline summary -->
								<div class="pipeline-row">
									<span class="pipe-step collect">
										<span class="pipe-icon">{collectIcons[getCollectInfo(auto).type] || getCollectInfo(auto).type}</span>
									</span>
									{#if getAiInfo(auto)}
										<span class="pipe-arrow">→</span>
										<span class="pipe-step ai">
											<span class="pipe-icon">AI</span>
											<span class="pipe-label">{getAiInfo(auto)?.skill || 'prompt'}</span>
										</span>
									{/if}
									{#if getActionInfo(auto).length > 0}
										<span class="pipe-arrow">→</span>
										{#each getActionInfo(auto) as act}
											<span class="pipe-step action">
												<span class="pipe-icon">{actionIcons[act] || act}</span>
											</span>
										{/each}
									{/if}
								</div>
							</div>
						</div>
						<div class="auto-right">
							{#if runningMsg[auto.id]}
								<span class="run-msg">{runningMsg[auto.id]}</span>
							{/if}
							<span class="last-run muted">{timeAgo(auto.last_run_at)}</span>
							{#if getLastError(auto)}
								<span class="error-badge">erreur</span>
							{/if}
							<div class="btn-group" onclick={(e) => e.stopPropagation()}>
								<button
									class="action-btn run"
									onclick={() => handleRun(auto.id)}
									disabled={actionId === auto.id}
									title="Executer"
								>▶</button>
								<button
									class="action-btn"
									class:enable={!auto.is_active}
									class:disable={auto.is_active}
									onclick={() => handleToggle(auto.id, auto.is_active)}
									disabled={actionId === auto.id}
									title={auto.is_active ? 'Desactiver' : 'Activer'}
								>{auto.is_active ? '⏸' : '⏵'}</button>
								<button
									class="action-btn duplicate"
									onclick={() => handleDuplicate(auto.id)}
									disabled={actionId === auto.id}
									title="Dupliquer"
								>⧉</button>
								<button
									class="action-btn export"
									onclick={() => handleExport(auto.id)}
									title="Exporter JSON"
								>↓</button>
								<a href="/auto/automations/{auto.id}" class="action-btn edit" title="Editer">⚙</a>
								<button
									class="action-btn delete"
									onclick={() => handleDelete(auto.id)}
									title="Supprimer"
								>{confirmDeleteId === auto.id ? '?' : '×'}</button>
							</div>
						</div>
					</div>

					<!-- Expanded detail -->
					{#if expandedId === auto.id}
						{@const collect = getCollectInfo(auto)}
						{@const ai = getAiInfo(auto)}
						{@const actions = getActionInfo(auto)}
						{@const ac = parseJson(auto.action_config)}
						<div class="auto-expand">
							<!-- Pipeline detail -->
							<div class="expand-pipeline">
								<div class="pipe-detail-step">
									<div class="pipe-detail-header">
										<span class="pipe-num">1</span>
										<span class="pipe-detail-title">Collecte</span>
										<span class="pipe-detail-badge">{collectIcons[collect.type] || collect.type}</span>
									</div>
									{#if collect.summary}
										<div class="pipe-detail-body mono">{collect.summary}</div>
									{/if}
								</div>

								{#if ai}
									<div class="pipe-detail-arrow">↓</div>
									<div class="pipe-detail-step ai-step">
										<div class="pipe-detail-header">
											<span class="pipe-num">2</span>
											<span class="pipe-detail-title">AI Processing</span>
											<span class="pipe-detail-badge">{ai.skill || 'custom prompt'}</span>
										</div>
										{#if ai.model}
											<div class="pipe-detail-body mono">{ai.model}</div>
										{/if}
									</div>
								{/if}

								{#if actions.length > 0}
									<div class="pipe-detail-arrow">↓</div>
									<div class="pipe-detail-step action-step">
										<div class="pipe-detail-header">
											<span class="pipe-num">{ai ? '3' : '2'}</span>
											<span class="pipe-detail-title">Actions</span>
										</div>
										<div class="pipe-detail-body">
											{#each (Array.isArray(ac.actions) ? ac.actions : []) as actRaw, i}
												{@const act = actRaw as Record<string, any>}
												<div class="action-detail">
													<span class="action-type">{actionIcons[act.type] || act.type}</span>
													{#if act.url}
														<span class="mono muted">{String(act.url).length > 50 ? String(act.url).slice(0, 50) + '...' : act.url}</span>
													{/if}
													{#if act.topic}
														<span class="muted">topic: {act.topic}</span>
													{/if}
												</div>
											{/each}
										</div>
									</div>
								{/if}
							</div>

							<!-- Recent executions -->
							{#if results[auto.id] && results[auto.id].length > 0}
								<div class="results-section">
									<h4>Dernieres executions</h4>
									<div class="results-list">
										{#each results[auto.id] as result}
											<div class="result-item">
												<span class="result-dot" style="background: {result.status === 'success' ? '#3fb950' : result.status === 'running' ? '#d29922' : '#f85149'}"></span>
												<span class="result-status">{result.status}</span>
												<span class="result-duration mono">{durationStr(result.started_at, result.finished_at)}</span>
												<span class="result-time muted">{timeAgo(result.started_at)}</span>
												{#if result.error}
													<span class="result-error">{result.error.slice(0, 60)}</span>
												{/if}
											</div>
										{/each}
									</div>
								</div>
							{:else if results[auto.id]}
								<div class="no-results muted">Aucune execution enregistree</div>
							{/if}

							<div class="expand-footer">
								<a href="/auto/automations/{auto.id}" class="btn-detail">Ouvrir detail complet →</a>
							</div>
						</div>
					{/if}
				</div>
			{/each}
		</div>
	{/if}
</div>

<style>
	.automations-page { color: #e0e0e0; }

	.page-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-bottom: 1rem;
	}
	.page-header h2 { margin: 0; font-size: 1.1rem; }
	.header-actions { display: flex; align-items: center; gap: 1rem; }
	.count { color: #8b949e; font-size: 0.8rem; }
	.btn-create {
		background: #238636;
		color: #fff;
		border: none;
		padding: 0.4rem 0.75rem;
		border-radius: 4px;
		font-size: 0.8rem;
		cursor: pointer;
	}
	.btn-create:hover { background: #2ea043; }
	.btn-new {
		background: #21262d;
		color: #8b949e;
		border: 1px solid #30363d;
		padding: 0.4rem 0.75rem;
		border-radius: 4px;
		font-size: 0.8rem;
		text-decoration: none;
		cursor: pointer;
	}
	.btn-new:hover { color: #e0e0e0; border-color: #484f58; }

	.loading, .empty { color: #8b949e; padding: 2rem; text-align: center; }
	.empty a { color: #58a6ff; }

	/* Auto list */
	.auto-list { display: flex; flex-direction: column; gap: 2px; }

	.auto-card {
		background: #0d1117;
		border: 1px solid #1c2128;
		border-radius: 6px;
		overflow: hidden;
		transition: border-color 0.15s;
	}
	.auto-card:hover { border-color: #30363d; }
	.auto-card.inactive { opacity: 0.5; }
	.auto-card.has-error { border-left: 2px solid #f85149; }

	.auto-main {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 0.6rem 0.75rem;
		cursor: pointer;
		gap: 1rem;
	}
	.auto-main:hover { background: #161b22; }

	.auto-left { display: flex; align-items: flex-start; gap: 0.6rem; flex: 1; min-width: 0; }
	.auto-info { flex: 1; min-width: 0; }

	.status-dot {
		display: inline-block;
		width: 8px;
		height: 8px;
		border-radius: 50%;
		margin-top: 6px;
		flex-shrink: 0;
	}

	.auto-name-row { display: flex; align-items: center; gap: 0.5rem; margin-bottom: 4px; }
	.name-link {
		color: #e0e0e0;
		text-decoration: none;
		font-size: 0.85rem;
		font-weight: 500;
	}
	.name-link:hover { color: #58a6ff; }

	.schedule-pill {
		background: #21262d;
		color: #8b949e;
		padding: 1px 6px;
		border-radius: 3px;
		font-size: 0.65rem;
		white-space: nowrap;
	}
	.schedule-pill.manual { color: #484f58; }

	/* Pipeline summary row */
	.pipeline-row {
		display: flex;
		align-items: center;
		gap: 4px;
		flex-wrap: wrap;
	}
	.pipe-step {
		display: inline-flex;
		align-items: center;
		gap: 3px;
		font-size: 0.65rem;
		padding: 1px 5px;
		border-radius: 3px;
		white-space: nowrap;
	}
	.pipe-step.collect { background: #1a2332; color: #58a6ff; }
	.pipe-step.ai { background: #2a1f33; color: #d2a8ff; }
	.pipe-step.action { background: #1a2a1f; color: #3fb950; }
	.pipe-icon { font-weight: 600; }
	.pipe-label { font-weight: normal; max-width: 120px; overflow: hidden; text-overflow: ellipsis; }
	.pipe-arrow { color: #484f58; font-size: 0.6rem; }

	.auto-right { display: flex; align-items: center; gap: 0.5rem; flex-shrink: 0; }
	.last-run { font-size: 0.7rem; min-width: 30px; text-align: right; }
	.run-msg { font-size: 0.7rem; color: #d29922; }
	.error-badge { font-size: 0.6rem; background: #3d1c1c; color: #f85149; padding: 1px 5px; border-radius: 3px; }
	.muted { color: #8b949e; }

	.btn-group { display: flex; gap: 2px; }
	.action-btn {
		background: none;
		border: 1px solid #30363d;
		color: #8b949e;
		padding: 3px 6px;
		border-radius: 3px;
		cursor: pointer;
		font-size: 0.7rem;
		text-decoration: none;
		display: inline-flex;
		align-items: center;
	}
	.action-btn:hover { color: #e0e0e0; border-color: #484f58; }
	.action-btn:disabled { opacity: 0.3; cursor: not-allowed; }
	.action-btn.run { color: #58a6ff; }
	.action-btn.edit { color: #d29922; }
	.action-btn.disable { color: #f85149; }
	.action-btn.enable { color: #3fb950; }
	.action-btn.duplicate { color: #8b949e; }
	.action-btn.export { color: #8b949e; }
	.action-btn.delete { color: #f85149; }

	/* Expanded section */
	.auto-expand {
		border-top: 1px solid #1c2128;
		padding: 0.75rem;
		background: #0a0e14;
	}

	.expand-pipeline {
		display: flex;
		flex-direction: column;
		gap: 0;
		margin-bottom: 0.75rem;
	}

	.pipe-detail-step {
		background: #161b22;
		border: 1px solid #21262d;
		border-radius: 4px;
		padding: 0.5rem 0.6rem;
	}
	.pipe-detail-step.ai-step { border-color: #2a1f33; }
	.pipe-detail-step.action-step { border-color: #1a2a1f; }

	.pipe-detail-header { display: flex; align-items: center; gap: 0.5rem; }
	.pipe-num {
		width: 18px; height: 18px;
		display: flex; align-items: center; justify-content: center;
		border-radius: 50%;
		background: #21262d;
		color: #8b949e;
		font-size: 0.6rem;
		font-weight: 700;
		flex-shrink: 0;
	}
	.pipe-detail-title { font-size: 0.75rem; font-weight: 600; color: #e0e0e0; }
	.pipe-detail-badge {
		font-size: 0.65rem;
		background: #21262d;
		color: #8b949e;
		padding: 1px 5px;
		border-radius: 3px;
	}
	.pipe-detail-body {
		margin-top: 4px;
		margin-left: 26px;
		font-size: 0.7rem;
		color: #8b949e;
	}
	.pipe-detail-arrow {
		text-align: center;
		color: #30363d;
		font-size: 0.7rem;
		line-height: 1;
		padding: 2px 0;
	}

	.action-detail {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		margin-bottom: 2px;
	}
	.action-type {
		font-size: 0.65rem;
		font-weight: 600;
		color: #3fb950;
		min-width: 35px;
	}

	/* Results section */
	.results-section {
		border-top: 1px solid #1c2128;
		padding-top: 0.6rem;
		margin-bottom: 0.5rem;
	}
	.results-section h4 {
		font-size: 0.65rem;
		color: #484f58;
		text-transform: uppercase;
		margin: 0 0 0.4rem;
		letter-spacing: 0.03em;
	}
	.results-list { display: flex; flex-direction: column; gap: 3px; }
	.result-item {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-size: 0.72rem;
	}
	.result-dot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
	.result-status { min-width: 50px; }
	.result-duration { min-width: 45px; color: #8b949e; }
	.result-time { min-width: 40px; }
	.result-error { color: #f85149; font-size: 0.68rem; }
	.no-results { font-size: 0.72rem; padding: 0.5rem 0; }

	.expand-footer { margin-top: 0.5rem; }
	.btn-detail {
		color: #58a6ff;
		font-size: 0.72rem;
		text-decoration: none;
	}
	.btn-detail:hover { text-decoration: underline; }

	.mono { font-family: 'JetBrains Mono', monospace; font-size: 0.75rem; }
</style>
