<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import { goto } from '$app/navigation';
	import {
		getAutomationResults,
		runAutoHubAutomation,
		createAutoHubAutomation,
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
		config: string | Record<string, unknown>;
		ai_config: string | Record<string, unknown> | null;
		action_config: string | Record<string, unknown> | null;
	}

	interface RunResult {
		id: number;
		status: string;
		started_at: string | null;
		finished_at: string | null;
		error: string | null;
	}

	let automations = $state<Automation[]>([]);
	let loading = $state(true);
	let results = $state<Record<number, RunResult[]>>({});
	let runningId = $state<number | null>(null);

	function parseJson(val: unknown): Record<string, unknown> {
		if (!val) return {};
		if (typeof val === 'object') return val as Record<string, unknown>;
		try { return JSON.parse(val as string); } catch { return {}; }
	}

	function getSteps(auto: Automation): { label: string; type: string; detail: string }[] {
		const steps: { label: string; type: string; detail: string }[] = [];
		const c = parseJson(auto.config);
		const ai = parseJson(auto.ai_config);
		const ac = parseJson(auto.action_config);

		// Step 1: Collect
		const ctype = (c.type as string) || (c.collector_type as string) || auto.automation_type;
		let cdetail = '';
		if (c.command) cdetail = String(c.command).slice(0, 50);
		else if (c.url) cdetail = String(c.url).slice(0, 50);
		else if (c.repo) cdetail = String(c.repo);
		else if (c.query) cdetail = String(c.query).slice(0, 50);
		steps.push({ label: 'Collecte', type: ctype || 'custom', detail: cdetail });

		// Step 2: AI (optional)
		if (auto.ai_config) {
			const skill = (ai.skill_name as string) || (ai.skill as string) || '';
			const model = (ai.model as string) || '';
			steps.push({
				label: 'AI Processing',
				type: skill || 'prompt',
				detail: model,
			});
		}

		// Step 3: Actions
		const actions = (ac.actions as any[]) || [];
		if (actions.length > 0) {
			const names = actions.map((a: any) => a.type || '?').join(', ');
			steps.push({
				label: 'Actions',
				type: names,
				detail: `${actions.length} action${actions.length > 1 ? 's' : ''}`,
			});
		}

		return steps;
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

	function timeAgo(iso: string | null): string {
		if (!iso) return 'jamais';
		const diff = Date.now() - new Date(iso).getTime();
		const mins = Math.floor(diff / 60000);
		if (mins < 1) return 'maintenant';
		if (mins < 60) return `${mins}m`;
		const hrs = Math.floor(mins / 60);
		if (hrs < 24) return `${hrs}h`;
		return `${Math.floor(hrs / 24)}j`;
	}

	function durationStr(s: string | null, f: string | null): string {
		if (!s || !f) return '--';
		const ms = new Date(f).getTime() - new Date(s).getTime();
		if (ms < 1000) return ms + 'ms';
		if (ms < 60000) return (ms / 1000).toFixed(1) + 's';
		return (ms / 60000).toFixed(1) + 'min';
	}

	function getStatusColor(auto: Automation): string {
		if (!auto.is_active) return '#484f58';
		const r = parseJson(auto.last_result);
		if (r.error || r.status === 'failed') return '#f85149';
		return '#3fb950';
	}

	const stepColors = ['#58a6ff', '#d2a8ff', '#3fb950', '#d29922'];

	async function handleRun(id: number) {
		runningId = id;
		try {
			await runAutoHubAutomation(id);
			setTimeout(async () => {
				const res = await getAutomationResults(id, 5);
				results[id] = res.data;
				runningId = null;
			}, 3000);
		} catch {
			runningId = null;
		}
	}

	// ---- Pipeline Builder ----
	let showBuilder = $state(false);
	let builderStep = $state(0); // 0=name, 1=collect, 2=ai, 3=actions, 4=schedule
	let skills = $state<AISkill[]>([]);
	let saving = $state(false);

	// Builder form
	let bName = $state('');
	let bCollectType = $state('shell_command');
	let bCommand = $state('');
	let bUrl = $state('');
	let bRepo = $state('');
	let bQuery = $state('');
	let bUseAi = $state(true);
	let bSkillId = $state<number | null>(null);
	let bApiKeyVar = $state('{{ANTHROPIC_API_KEY}}');
	let bModelVar = $state('{{AI_MODEL}}');
	let bActions = $state<{ type: string; url: string; topic: string }[]>([]);
	let bSchedule = $state('');
	let bSchedulePreset = $state('manual');

	const COLLECT_TYPES = [
		{ value: 'shell_command', label: 'Commande SSH', icon: 'SSH', placeholder: 'ssh user@host "command"' },
		{ value: 'gmail_monitor', label: 'Gmail Monitor', icon: 'MAIL', placeholder: 'query: is:unread from:...' },
		{ value: 'github_issues', label: 'GitHub Issues', icon: 'GIT', placeholder: 'owner/repo' },
		{ value: 'http_request', label: 'HTTP Request', icon: 'HTTP', placeholder: 'https://api.example.com/...' },
		{ value: 'feed_digest', label: 'RSS/Feed Digest', icon: 'RSS', placeholder: 'https://feed.example.com/rss' },
	];

	const ACTION_TYPES = [
		{ value: 'notify_ntfy', label: 'ntfy Notification', fields: ['url', 'topic'] },
		{ value: 'notify_telegram', label: 'Telegram', fields: ['topic'] },
		{ value: 'webhook', label: 'Webhook POST', fields: ['url'] },
		{ value: 'feed_item', label: 'Save to Feed', fields: [] },
	];

	const SCHEDULE_PRESETS = [
		{ value: 'manual', label: 'Manuel (pas de schedule)', cron: '' },
		{ value: '5min', label: 'Chaque 5 min', cron: '*/5 * * * *' },
		{ value: '15min', label: 'Chaque 15 min', cron: '*/15 * * * *' },
		{ value: '30min', label: 'Chaque 30 min', cron: '*/30 * * * *' },
		{ value: 'hourly', label: 'Chaque heure', cron: '0 * * * *' },
		{ value: 'daily9', label: 'Chaque jour 9h', cron: '0 9 * * *' },
		{ value: 'daily16', label: 'Chaque jour 16h', cron: '0 16 * * *' },
		{ value: 'weekday16', label: 'Lun-Ven 16h', cron: '0 16 * * 1-5' },
		{ value: 'custom', label: 'Cron personnalise', cron: '' },
	];

	function startBuilder() {
		showBuilder = true;
		builderStep = 0;
		bName = '';
		bCollectType = 'shell_command';
		bCommand = ''; bUrl = ''; bRepo = ''; bQuery = '';
		bUseAi = true;
		bSkillId = null;
		bActions = [];
		bSchedule = '';
		bSchedulePreset = 'manual';
	}

	function addAction() {
		bActions = [...bActions, { type: 'notify_ntfy', url: '{{NTFY_URL}}', topic: '{{NTFY_TOPIC}}' }];
	}

	function removeAction(i: number) {
		bActions = bActions.filter((_, idx) => idx !== i);
	}

	function onSchedulePreset(val: string) {
		bSchedulePreset = val;
		const preset = SCHEDULE_PRESETS.find(p => p.value === val);
		if (preset && val !== 'custom') bSchedule = preset.cron;
	}

	function buildConfig(): Record<string, any> {
		const cfg: Record<string, any> = { type: bCollectType };
		if (bCollectType === 'shell_command') cfg.command = bCommand;
		else if (bCollectType === 'http_request' || bCollectType === 'feed_digest') cfg.url = bUrl;
		else if (bCollectType === 'github_issues') cfg.repo = bRepo;
		else if (bCollectType === 'gmail_monitor') cfg.query = bQuery;
		return cfg;
	}

	function buildAiConfig(): Record<string, any> | null {
		if (!bUseAi || !bSkillId) return null;
		const skill = skills.find(s => s.id === bSkillId);
		return {
			skill_name: skill?.name || '',
			api_key: bApiKeyVar,
			model: bModelVar,
		};
	}

	function buildActionConfig(): Record<string, any> {
		return {
			actions: bActions.map(a => {
				const act: Record<string, any> = { type: a.type };
				if (a.url) act.url = a.url;
				if (a.topic) act.topic = a.topic;
				return act;
			}),
		};
	}

	let canProceed = $derived(() => {
		if (builderStep === 0) return bName.trim().length > 0;
		if (builderStep === 1) {
			if (bCollectType === 'shell_command') return bCommand.trim().length > 0;
			if (bCollectType === 'http_request' || bCollectType === 'feed_digest') return bUrl.trim().length > 0;
			if (bCollectType === 'github_issues') return bRepo.trim().length > 0;
			if (bCollectType === 'gmail_monitor') return bQuery.trim().length > 0;
			return true;
		}
		return true;
	});

	async function savePipeline() {
		saving = true;
		try {
			const res = await createAutoHubAutomation({
				name: bName.trim(),
				automation_type: 'custom',
				schedule: bSchedule || null,
				config: buildConfig() as any,
				ai_config: buildAiConfig() as any,
				action_config: buildActionConfig() as any,
			});
			showBuilder = false;
			goto(`/auto/automations/${res.data.id}`);
		} finally {
			saving = false;
		}
	}

	onMount(async () => {
		try {
			const [res, skillsRes] = await Promise.all([
				api.get<Automation[]>('/api/v1/auto/automations'),
				getSkills(),
			]);
			automations = res.data;
			skills = skillsRes.data || [];
			// Load results for all active automations
			await Promise.all(automations.map(async (a) => {
				try {
					const r = await getAutomationResults(a.id, 3);
					results[a.id] = r.data;
				} catch { /* ignore */ }
			}));
		} catch {
			automations = [];
		} finally {
			loading = false;
		}
	});
</script>

<svelte:head><title>Pipelines - Automation Hub</title></svelte:head>

<div class="page">
	<div class="page-header">
		<h2>Pipelines</h2>
		<div class="header-right">
			<span class="count">{automations.length} pipelines</span>
			<button class="btn-create" onclick={startBuilder}>+ Nouveau Pipeline</button>
		</div>
	</div>

	<!-- Pipeline Builder Wizard -->
	{#if showBuilder}
		<div class="builder">
			<div class="builder-header">
				<h3>Nouveau Pipeline</h3>
				<button class="btn-cancel" onclick={() => { showBuilder = false; }}>✕</button>
			</div>

			<!-- Progress bar -->
			<div class="builder-progress">
				{#each ['Nom', 'Collecte', 'AI', 'Actions', 'Schedule'] as label, i}
					<div class="progress-step" class:active={builderStep === i} class:done={builderStep > i}>
						<span class="progress-num">{i + 1}</span>
						<span class="progress-label">{label}</span>
					</div>
					{#if i < 4}
						<div class="progress-line" class:done={builderStep > i}></div>
					{/if}
				{/each}
			</div>

			<!-- Step 0: Name -->
			{#if builderStep === 0}
				<div class="builder-body">
					<label class="builder-label">Nom du pipeline</label>
					<input class="builder-input" bind:value={bName} placeholder="Ex: Daily Trading Report" autofocus />
				</div>

			<!-- Step 1: Collect -->
			{:else if builderStep === 1}
				<div class="builder-body">
					<label class="builder-label">Source de donnees</label>
					<div class="collect-grid">
						{#each COLLECT_TYPES as ct}
							<button
								class="collect-option"
								class:selected={bCollectType === ct.value}
								onclick={() => { bCollectType = ct.value; }}
							>
								<span class="collect-icon">{ct.icon}</span>
								<span class="collect-name">{ct.label}</span>
							</button>
						{/each}
					</div>
					<div class="builder-field">
						{#if bCollectType === 'shell_command'}
							<label class="builder-label">Commande</label>
							<input class="builder-input mono" bind:value={bCommand} placeholder='ssh user@host "python3 script.py"' />
						{:else if bCollectType === 'http_request' || bCollectType === 'feed_digest'}
							<label class="builder-label">URL</label>
							<input class="builder-input mono" bind:value={bUrl} placeholder="https://..." />
						{:else if bCollectType === 'github_issues'}
							<label class="builder-label">Repo (owner/name)</label>
							<input class="builder-input mono" bind:value={bRepo} placeholder="owner/repo" />
						{:else if bCollectType === 'gmail_monitor'}
							<label class="builder-label">Requete Gmail</label>
							<input class="builder-input mono" bind:value={bQuery} placeholder="is:unread from:noreply@..." />
						{/if}
					</div>
				</div>

			<!-- Step 2: AI -->
			{:else if builderStep === 2}
				<div class="builder-body">
					<label class="builder-label">
						<input type="checkbox" bind:checked={bUseAi} />
						Utiliser un AI Skill pour traiter les donnees
					</label>
					{#if bUseAi}
						<div class="builder-field">
							<label class="builder-label">Skill</label>
							<select class="builder-input" bind:value={bSkillId}>
								<option value={null}>-- Choisir un skill --</option>
								{#each skills as s}
									<option value={s.id}>{s.name} ({s.skill_type})</option>
								{/each}
							</select>
						</div>
						{#if bSkillId}
							{@const selectedSkill = skills.find(s => s.id === bSkillId)}
							{#if selectedSkill}
								<div class="skill-preview">
									<span class="skill-preview-type">{selectedSkill.skill_type}</span>
									<span class="skill-preview-desc">{selectedSkill.description || 'Pas de description'}</span>
								</div>
							{/if}
						{/if}
						<div class="builder-field">
							<label class="builder-label">API Key variable</label>
							<input class="builder-input mono" bind:value={bApiKeyVar} />
						</div>
						<div class="builder-field">
							<label class="builder-label">Model variable</label>
							<input class="builder-input mono" bind:value={bModelVar} />
						</div>
					{/if}
				</div>

			<!-- Step 3: Actions -->
			{:else if builderStep === 3}
				<div class="builder-body">
					<label class="builder-label">Que faire avec le resultat?</label>
					{#each bActions as action, i}
						<div class="action-row">
							<select class="builder-input small" bind:value={action.type}>
								{#each ACTION_TYPES as at}
									<option value={at.value}>{at.label}</option>
								{/each}
							</select>
							{#if action.type === 'notify_ntfy' || action.type === 'webhook'}
								<input class="builder-input mono small" bind:value={action.url} placeholder="URL" />
							{/if}
							{#if action.type === 'notify_ntfy' || action.type === 'notify_telegram'}
								<input class="builder-input mono small" bind:value={action.topic} placeholder="Topic" />
							{/if}
							<button class="btn-remove" onclick={() => removeAction(i)}>✕</button>
						</div>
					{/each}
					<button class="btn-add-action" onclick={addAction}>+ Ajouter une action</button>
				</div>

			<!-- Step 4: Schedule -->
			{:else if builderStep === 4}
				<div class="builder-body">
					<label class="builder-label">Frequence d'execution</label>
					<div class="schedule-grid">
						{#each SCHEDULE_PRESETS as preset}
							<button
								class="schedule-option"
								class:selected={bSchedulePreset === preset.value}
								onclick={() => onSchedulePreset(preset.value)}
							>
								{preset.label}
							</button>
						{/each}
					</div>
					{#if bSchedulePreset === 'custom'}
						<div class="builder-field">
							<label class="builder-label">Expression cron</label>
							<input class="builder-input mono" bind:value={bSchedule} placeholder="0 16 * * 1-5" />
						</div>
					{/if}

					<!-- Preview -->
					<div class="builder-preview">
						<h4>Apercu du pipeline</h4>
						<div class="preview-flow">
							<div class="preview-step">{COLLECT_TYPES.find(c => c.value === bCollectType)?.icon || '?'}</div>
							<span class="preview-arrow">→</span>
							{#if bUseAi && bSkillId}
								<div class="preview-step ai">{skills.find(s => s.id === bSkillId)?.name.slice(0, 20) || 'AI'}</div>
								<span class="preview-arrow">→</span>
							{/if}
							{#each bActions as a}
								<div class="preview-step action">{a.type.replace('notify_', '')}</div>
							{/each}
							{#if bActions.length === 0}
								<div class="preview-step muted">pas d'action</div>
							{/if}
						</div>
					</div>
				</div>
			{/if}

			<!-- Navigation -->
			<div class="builder-nav">
				{#if builderStep > 0}
					<button class="btn-secondary" onclick={() => { builderStep--; }}>← Precedent</button>
				{:else}
					<div></div>
				{/if}
				{#if builderStep < 4}
					<button class="btn-primary" onclick={() => { builderStep++; }} disabled={!canProceed()}>
						Suivant →
					</button>
				{:else}
					<button class="btn-create" onclick={savePipeline} disabled={saving || !bName.trim()}>
						{saving ? 'Creation...' : '✓ Creer le pipeline'}
					</button>
				{/if}
			</div>
		</div>
	{/if}

	{#if loading}
		<div class="empty">Chargement...</div>
	{:else if automations.length === 0}
		<div class="empty">Aucun pipeline. <a href="/auto/automations">Creer une automation</a></div>
	{:else}
		<div class="pipeline-list">
			{#each automations as auto}
				{@const steps = getSteps(auto)}
				<div class="pipeline-card" class:inactive={!auto.is_active}>
					<!-- Header -->
					<div class="pipe-header">
						<div class="pipe-header-left">
							<span class="status-dot" style="background: {getStatusColor(auto)}"></span>
							<a href="/auto/automations/{auto.id}" class="pipe-name">{auto.name}</a>
							{#if auto.schedule}
								<span class="pipe-schedule mono">{cronToHuman(auto.schedule)}</span>
							{:else}
								<span class="pipe-schedule manual">Manuel</span>
							{/if}
						</div>
						<div class="pipe-header-right">
							<span class="pipe-ago muted">{timeAgo(auto.last_run_at)}</span>
							<button
								class="btn-run"
								onclick={() => handleRun(auto.id)}
								disabled={runningId === auto.id}
							>{runningId === auto.id ? '...' : '▶'}</button>
						</div>
					</div>

					<!-- Flow diagram -->
					<div class="pipe-flow">
						{#each steps as step, i}
							{#if i > 0}
								<div class="flow-arrow">→</div>
							{/if}
							<div class="flow-step" style="border-color: {stepColors[i] || '#484f58'}">
								<div class="flow-step-num" style="background: {stepColors[i] || '#484f58'}">{i + 1}</div>
								<div class="flow-step-content">
									<div class="flow-step-label">{step.label}</div>
									<div class="flow-step-type">{step.type}</div>
									{#if step.detail}
										<div class="flow-step-detail mono">{step.detail}</div>
									{/if}
								</div>
							</div>
						{/each}
					</div>

					<!-- Recent runs -->
					{#if results[auto.id] && results[auto.id].length > 0}
						<div class="pipe-runs">
							{#each results[auto.id] as run}
								<div class="run-pip" title="{run.status} — {timeAgo(run.started_at)} — {durationStr(run.started_at, run.finished_at)}">
									<span
										class="run-dot"
										style="background: {run.status === 'success' ? '#3fb950' : run.status === 'running' ? '#d29922' : '#f85149'}"
									></span>
								</div>
							{/each}
						</div>
					{/if}
				</div>
			{/each}
		</div>
	{/if}
</div>

<style>
	.page { color: #e0e0e0; }
	.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	.page-header h2 { margin: 0; font-size: 1.1rem; }
	.header-right { display: flex; align-items: center; gap: 0.75rem; }
	.count { color: #8b949e; font-size: 0.8rem; }
	.empty { color: #8b949e; padding: 2rem; text-align: center; }
	.empty a { color: #58a6ff; }
	.muted { color: #8b949e; }
	.mono { font-family: 'JetBrains Mono', monospace; }
	.btn-create { background: #238636; color: #fff; border: none; padding: 0.4rem 0.75rem; border-radius: 4px; font-size: 0.8rem; cursor: pointer; }
	.btn-create:hover { background: #2ea043; }
	.btn-create:disabled { opacity: 0.4; cursor: not-allowed; }
	.btn-primary { background: #58a6ff; color: #fff; border: none; padding: 0.4rem 0.75rem; border-radius: 4px; font-size: 0.8rem; cursor: pointer; }
	.btn-primary:hover { opacity: 0.9; }
	.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }
	.btn-secondary { background: #21262d; color: #8b949e; border: 1px solid #30363d; padding: 0.4rem 0.75rem; border-radius: 4px; font-size: 0.8rem; cursor: pointer; }
	.btn-secondary:hover { color: #e0e0e0; }
	.btn-cancel { background: none; border: none; color: #8b949e; font-size: 1rem; cursor: pointer; }

	/* Builder */
	.builder {
		background: #0d1117; border: 1px solid #30363d; border-radius: 8px;
		padding: 1rem; margin-bottom: 1.5rem;
	}
	.builder-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.75rem; }
	.builder-header h3 { margin: 0; font-size: 0.95rem; }

	/* Progress steps */
	.builder-progress { display: flex; align-items: center; gap: 0; margin-bottom: 1rem; }
	.progress-step { display: flex; align-items: center; gap: 0.3rem; }
	.progress-num {
		width: 22px; height: 22px; display: flex; align-items: center; justify-content: center;
		border-radius: 50%; background: #21262d; color: #484f58; font-size: 0.65rem; font-weight: 700;
	}
	.progress-step.active .progress-num { background: #58a6ff; color: #fff; }
	.progress-step.done .progress-num { background: #238636; color: #fff; }
	.progress-label { font-size: 0.68rem; color: #484f58; }
	.progress-step.active .progress-label { color: #e0e0e0; }
	.progress-step.done .progress-label { color: #3fb950; }
	.progress-line { flex: 1; height: 1px; background: #21262d; margin: 0 0.3rem; min-width: 10px; }
	.progress-line.done { background: #238636; }

	/* Builder body */
	.builder-body { min-height: 120px; }
	.builder-label { font-size: 0.72rem; color: #8b949e; display: block; margin-bottom: 0.3rem; }
	.builder-label input[type="checkbox"] { margin-right: 0.4rem; }
	.builder-field { margin-top: 0.6rem; }
	.builder-input {
		background: #161b22; border: 1px solid #30363d; color: #e0e0e0;
		padding: 0.45rem 0.6rem; border-radius: 4px; font-size: 0.8rem; width: 100%; box-sizing: border-box;
	}
	.builder-input:focus { border-color: #58a6ff; outline: none; }
	.builder-input.small { width: auto; flex: 1; }

	/* Collect grid */
	.collect-grid { display: flex; gap: 0.4rem; flex-wrap: wrap; margin-bottom: 0.6rem; }
	.collect-option {
		display: flex; align-items: center; gap: 0.3rem;
		background: #161b22; border: 1px solid #21262d; color: #8b949e;
		padding: 0.4rem 0.6rem; border-radius: 4px; font-size: 0.75rem; cursor: pointer;
	}
	.collect-option:hover { border-color: #484f58; }
	.collect-option.selected { border-color: #58a6ff; color: #e0e0e0; background: #1a2332; }
	.collect-icon { font-weight: 700; font-size: 0.65rem; color: #58a6ff; min-width: 28px; }

	/* Skill preview */
	.skill-preview {
		background: #161b22; border: 1px solid #2a1f33; border-radius: 4px;
		padding: 0.4rem 0.6rem; margin-top: 0.4rem; display: flex; gap: 0.5rem; align-items: center;
	}
	.skill-preview-type { font-size: 0.65rem; font-weight: 700; color: #d2a8ff; }
	.skill-preview-desc { font-size: 0.72rem; color: #8b949e; }

	/* Actions */
	.action-row { display: flex; gap: 0.4rem; align-items: center; margin-bottom: 0.4rem; }
	.btn-remove { background: none; border: none; color: #f85149; cursor: pointer; font-size: 0.8rem; padding: 2px 4px; }
	.btn-add-action {
		background: none; border: 1px dashed #30363d; color: #8b949e;
		padding: 0.35rem 0.6rem; border-radius: 4px; font-size: 0.75rem; cursor: pointer; margin-top: 0.3rem;
	}
	.btn-add-action:hover { border-color: #58a6ff; color: #58a6ff; }

	/* Schedule */
	.schedule-grid { display: flex; gap: 0.3rem; flex-wrap: wrap; margin-bottom: 0.6rem; }
	.schedule-option {
		background: #161b22; border: 1px solid #21262d; color: #8b949e;
		padding: 0.35rem 0.6rem; border-radius: 4px; font-size: 0.72rem; cursor: pointer;
	}
	.schedule-option:hover { border-color: #484f58; }
	.schedule-option.selected { border-color: #58a6ff; color: #e0e0e0; background: #1a2332; }

	/* Preview */
	.builder-preview {
		background: #161b22; border: 1px solid #21262d; border-radius: 6px;
		padding: 0.6rem; margin-top: 0.75rem;
	}
	.builder-preview h4 { margin: 0 0 0.4rem; font-size: 0.7rem; color: #484f58; text-transform: uppercase; }
	.preview-flow { display: flex; align-items: center; gap: 0.3rem; flex-wrap: wrap; }
	.preview-step {
		background: #1a2332; border: 1px solid #21262d; color: #58a6ff;
		padding: 0.3rem 0.5rem; border-radius: 4px; font-size: 0.72rem; font-weight: 500;
	}
	.preview-step.ai { color: #d2a8ff; border-color: #2a1f33; background: #1a1028; }
	.preview-step.action { color: #3fb950; border-color: #1a2a1f; background: #0d1a12; }
	.preview-step.muted { color: #484f58; border-style: dashed; }
	.preview-arrow { color: #30363d; font-size: 0.8rem; }

	/* Nav */
	.builder-nav { display: flex; justify-content: space-between; margin-top: 1rem; padding-top: 0.75rem; border-top: 1px solid #21262d; }

	.pipeline-list { display: flex; flex-direction: column; gap: 0.75rem; }

	.pipeline-card {
		background: #0d1117;
		border: 1px solid #1c2128;
		border-radius: 8px;
		padding: 0.75rem;
		transition: border-color 0.15s;
	}
	.pipeline-card:hover { border-color: #30363d; }
	.pipeline-card.inactive { opacity: 0.5; }

	.pipe-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.6rem; }
	.pipe-header-left { display: flex; align-items: center; gap: 0.5rem; }
	.pipe-header-right { display: flex; align-items: center; gap: 0.5rem; }

	.status-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
	.pipe-name { color: #e0e0e0; text-decoration: none; font-size: 0.85rem; font-weight: 500; }
	.pipe-name:hover { color: #58a6ff; }
	.pipe-schedule { font-size: 0.65rem; background: #21262d; color: #8b949e; padding: 1px 6px; border-radius: 3px; }
	.pipe-schedule.manual { color: #484f58; }
	.pipe-ago { font-size: 0.7rem; }
	.btn-run {
		background: none; border: 1px solid #30363d; color: #58a6ff;
		padding: 3px 8px; border-radius: 3px; cursor: pointer; font-size: 0.7rem;
	}
	.btn-run:hover { border-color: #58a6ff; }
	.btn-run:disabled { opacity: 0.3; cursor: not-allowed; }

	/* Flow diagram */
	.pipe-flow {
		display: flex;
		align-items: stretch;
		gap: 0;
		overflow-x: auto;
	}

	.flow-arrow {
		display: flex;
		align-items: center;
		color: #30363d;
		font-size: 1rem;
		padding: 0 0.4rem;
		flex-shrink: 0;
	}

	.flow-step {
		display: flex;
		align-items: flex-start;
		gap: 0.4rem;
		background: #161b22;
		border: 1px solid #21262d;
		border-left: 3px solid;
		border-radius: 4px;
		padding: 0.45rem 0.6rem;
		min-width: 140px;
		flex: 1;
	}

	.flow-step-num {
		width: 18px; height: 18px;
		display: flex; align-items: center; justify-content: center;
		border-radius: 50%; color: #fff; font-size: 0.6rem; font-weight: 700;
		flex-shrink: 0; margin-top: 1px;
	}

	.flow-step-content { min-width: 0; }
	.flow-step-label { font-size: 0.65rem; color: #484f58; text-transform: uppercase; font-weight: 600; }
	.flow-step-type { font-size: 0.78rem; color: #e0e0e0; word-break: break-word; }
	.flow-step-detail { font-size: 0.65rem; color: #484f58; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 180px; }

	/* Run history pips */
	.pipe-runs {
		display: flex;
		gap: 3px;
		margin-top: 0.5rem;
		padding-top: 0.4rem;
		border-top: 1px solid #1c2128;
	}
	.run-pip { cursor: default; }
	.run-dot {
		display: block;
		width: 10px; height: 10px;
		border-radius: 2px;
	}
</style>
