<script lang="ts">
	import { page } from '$app/stores';
	import { onMount } from 'svelte';
	import {
		getAutoHubAutomation,
		updateAutoHubAutomation,
		getAutomationResults,
		runAutoHubAutomation,
		enableAutoHubAutomation,
		disableAutoHubAutomation,
		getAutomationVariables,
		createAutomationVariable,
		updateAutomationVariable,
		deleteAutomationVariable,
		bulkImportVariables,
		revealVariable,
		getSkills,
		getProjects,
		generateWebhookToken,
		type AutomationVariable,
	} from '$lib/api/auto';
	import type { AutoHubAutomation, AISkill, Project } from '$types/auto';

	let autoId = $derived(Number($page.params.id));

	let auto = $state<AutoHubAutomation | null>(null);
	let loading = $state(true);
	let error = $state<string | null>(null);
	let actionMsg = $state<string | null>(null);
	let actionLoading = $state(false);
	let activeTab = $state<'overview' | 'variables' | 'history'>('overview');

	// Skills & Projects lists
	let skills = $state<AISkill[]>([]);
	let projects = $state<Project[]>([]);

	// Overview editable fields
	let editName = $state('');
	let editSchedule = $state('');
	let editProjectId = $state<number | null>(null);
	let savingGeneral = $state(false);
	let generalMsg = $state<string | null>(null);

	let editConfig = $state('');
	let savingConfig = $state(false);
	let configMsg = $state<string | null>(null);

	let editAiConfig = $state('');
	let selectedSkillId = $state<number | null>(null);
	let aiEnabled = $state(true);
	let savingAi = $state(false);
	let aiMsg = $state<string | null>(null);

	let editActionConfig = $state('');
	let savingActions = $state(false);
	let actionsMsg = $state<string | null>(null);

	// History
	let results = $state<any[]>([]);
	let expandedResultId = $state<number | null>(null);

	// Pipeline highlight
	let highlightSection = $state<string | null>(null);

	// Variables
	let variables = $state<AutomationVariable[]>([]);
	let varsLoading = $state(false);
	let editingId = $state<number | null>(null);
	let editKey = $state('');
	let editValue = $state('');
	let editDescription = $state('');
	let editIsSecret = $state(false);
	let newRow = $state(false);
	let newKey = $state('');
	let newValue = $state('');
	let newDescription = $state('');
	let newIsSecret = $state(false);
	let showBulkModal = $state(false);
	let bulkText = $state('');
	let bulkLoading = $state(false);
	let revealedIds = $state<Set<number>>(new Set());
	let confirmDeleteId = $state<number | null>(null);
	let saving = $state(false);

	// Webhook
	let webhookLoading = $state(false);
	let webhookCopied = $state(false);

	// Derived pipeline info
	let configObj = $derived(() => {
		try { return typeof auto?.config === 'string' ? JSON.parse(auto.config) : (auto?.config || {}); } catch { return {}; }
	});
	let aiConfigObj = $derived(() => {
		try { return auto?.ai_config ? (typeof auto.ai_config === 'string' ? JSON.parse(auto.ai_config) : auto.ai_config) : null; } catch { return null; }
	});
	let actionConfigObj = $derived(() => {
		try { return typeof auto?.action_config === 'string' ? JSON.parse(auto.action_config) : (auto?.action_config || {}); } catch { return {}; }
	});

	let collectType = $derived(configObj()?.type || configObj()?.collector_type || auto?.automation_type || '?');
	let collectSummary = $derived(() => {
		const c = configObj();
		if (c.command) return c.command.length > 50 ? c.command.slice(0, 50) + '...' : c.command;
		if (c.url) return c.url.length > 50 ? c.url.slice(0, 50) + '...' : c.url;
		if (c.repo) return c.repo;
		return '';
	});

	let aiSkillName = $derived(() => {
		const ai = aiConfigObj();
		if (!ai) return null;
		return ai.skill_name || ai.skill || ai.name || 'AI Processing';
	});

	let actionTypes = $derived(() => {
		const ac = actionConfigObj();
		const actions = ac.actions || [];
		return actions.map((a: any) => a.type || a.action_type || '?');
	});

	function cronToHuman(cron: string): string {
		if (!cron) return 'Manuel';
		const parts = cron.split(' ');
		if (parts.length !== 5) return cron;
		const [min, hour, , , dow] = parts;

		let time = '';
		if (hour !== '*' && min !== '*') {
			time = `${hour.padStart(2, '0')}:${min.padStart(2, '0')}`;
		}

		const days: Record<string, string> = {
			'*': 'tous les jours',
			'1-5': 'lun-ven',
			'0': 'dimanche',
			'1': 'lundi',
			'6,0': 'weekend',
		};

		if (min.startsWith('*/')) return `Chaque ${min.slice(2)} min`;
		if (hour.startsWith('*/')) return `Chaque ${hour.slice(2)}h`;
		if (time && dow !== '*') return `${days[dow] || dow} a ${time}`;
		if (time) return `${days[dow] || 'chaque jour'} a ${time}`;
		return cron;
	}

	function initEditFields() {
		if (!auto) return;
		editName = auto.name;
		editSchedule = auto.schedule || '';
		editProjectId = auto.project_id;
		editConfig = formatJson(auto.config);
		const ai = auto.ai_config;
		aiEnabled = ai !== null && ai !== undefined;
		editAiConfig = ai ? formatJson(ai) : '{\n  \n}';
		// Try to find selected skill
		if (ai) {
			const aiObj = typeof ai === 'string' ? JSON.parse(ai) : ai;
			const skillName = aiObj.skill_name || aiObj.skill || '';
			const found = skills.find(s => s.name === skillName);
			selectedSkillId = found ? found.id : null;
		} else {
			selectedSkillId = null;
		}
		editActionConfig = formatJson(auto.action_config);
	}

	onMount(async () => {
		try {
			const [autoRes, resultsRes, skillsRes, projectsRes] = await Promise.all([
				getAutoHubAutomation(autoId),
				getAutomationResults(autoId, 20),
				getSkills(),
				getProjects(),
			]);
			auto = autoRes.data;
			results = resultsRes.data || [];
			skills = skillsRes.data || [];
			projects = projectsRes.data || [];
			initEditFields();
		} catch (err: unknown) {
			error = (err as { detail?: string })?.detail || 'Impossible de charger l\'automation';
		} finally {
			loading = false;
		}
	});

	async function handleRun() {
		actionLoading = true;
		actionMsg = null;
		try {
			await runAutoHubAutomation(autoId);
			actionMsg = 'Automation declenchee';
			setTimeout(async () => {
				const r = await getAutomationResults(autoId, 20);
				results = r.data || [];
			}, 3000);
		} catch (err: unknown) {
			actionMsg = (err as { detail?: string })?.detail || 'Echec';
		} finally {
			actionLoading = false;
		}
	}

	async function handleToggle() {
		if (!auto) return;
		actionLoading = true;
		try {
			const res = auto.is_active
				? await disableAutoHubAutomation(autoId)
				: await enableAutoHubAutomation(autoId);
			auto = res.data;
			actionMsg = auto.is_active ? 'Activee' : 'Desactivee';
		} catch (err: unknown) {
			actionMsg = (err as { detail?: string })?.detail || 'Echec';
		} finally {
			actionLoading = false;
		}
	}

	async function saveGeneral() {
		if (!auto) return;
		savingGeneral = true;
		generalMsg = null;
		try {
			const res = await updateAutoHubAutomation(autoId, {
				name: editName.trim(),
				schedule: editSchedule.trim() || null,
				project_id: editProjectId,
			});
			auto = res.data;
			generalMsg = 'Sauvegarde';
			setTimeout(() => { generalMsg = null; }, 2000);
		} catch (err: unknown) {
			generalMsg = 'Erreur: ' + ((err as { detail?: string })?.detail || 'echec');
		} finally {
			savingGeneral = false;
		}
	}

	async function saveConfig() {
		if (!auto) return;
		savingConfig = true;
		configMsg = null;
		try {
			const parsed = JSON.parse(editConfig);
			const res = await updateAutoHubAutomation(autoId, { config: parsed });
			auto = res.data;
			editConfig = formatJson(auto.config);
			configMsg = 'Sauvegarde';
			setTimeout(() => { configMsg = null; }, 2000);
		} catch (err: unknown) {
			if (err instanceof SyntaxError) {
				configMsg = 'JSON invalide';
			} else {
				configMsg = 'Erreur: ' + ((err as { detail?: string })?.detail || 'echec');
			}
		} finally {
			savingConfig = false;
		}
	}

	async function saveAiConfig() {
		if (!auto) return;
		savingAi = true;
		aiMsg = null;
		try {
			let aiData: Record<string, any> | null = null;
			if (aiEnabled) {
				aiData = JSON.parse(editAiConfig);
			}
			const res = await updateAutoHubAutomation(autoId, { ai_config: aiData as any });
			auto = res.data;
			if (auto.ai_config) {
				editAiConfig = formatJson(auto.ai_config);
			}
			aiMsg = 'Sauvegarde';
			setTimeout(() => { aiMsg = null; }, 2000);
		} catch (err: unknown) {
			if (err instanceof SyntaxError) {
				aiMsg = 'JSON invalide';
			} else {
				aiMsg = 'Erreur: ' + ((err as { detail?: string })?.detail || 'echec');
			}
		} finally {
			savingAi = false;
		}
	}

	async function saveActionConfig() {
		if (!auto) return;
		savingActions = true;
		actionsMsg = null;
		try {
			const parsed = JSON.parse(editActionConfig);
			const res = await updateAutoHubAutomation(autoId, { action_config: parsed });
			auto = res.data;
			editActionConfig = formatJson(auto.action_config);
			actionsMsg = 'Sauvegarde';
			setTimeout(() => { actionsMsg = null; }, 2000);
		} catch (err: unknown) {
			if (err instanceof SyntaxError) {
				actionsMsg = 'JSON invalide';
			} else {
				actionsMsg = 'Erreur: ' + ((err as { detail?: string })?.detail || 'echec');
			}
		} finally {
			savingActions = false;
		}
	}

	function onSkillSelect(e: Event) {
		const val = (e.target as HTMLSelectElement).value;
		if (val === '') {
			selectedSkillId = null;
			return;
		}
		selectedSkillId = Number(val);
		const skill = skills.find(s => s.id === selectedSkillId);
		if (skill) {
			try {
				const current = JSON.parse(editAiConfig);
				current.skill_name = skill.name;
				editAiConfig = JSON.stringify(current, null, 2);
			} catch {
				editAiConfig = JSON.stringify({ skill_name: skill.name }, null, 2);
			}
		}
	}

	function scrollToSection(id: string) {
		highlightSection = id;
		const el = document.getElementById(id);
		if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
		setTimeout(() => { highlightSection = null; }, 1500);
	}

	// --- Variables ---
	async function loadVariables() {
		varsLoading = true;
		try {
			const res = await getAutomationVariables(autoId);
			variables = res.data;
		} catch {
			variables = [];
		} finally {
			varsLoading = false;
		}
	}

	function switchTab(tab: 'overview' | 'variables' | 'history') {
		activeTab = tab;
		if (tab === 'variables' && variables.length === 0 && !varsLoading) loadVariables();
	}

	function startEdit(v: AutomationVariable) {
		editingId = v.id;
		editKey = v.key;
		editValue = v.is_secret ? '' : v.value;
		editDescription = v.description || '';
		editIsSecret = v.is_secret;
	}

	function cancelEdit() {
		editingId = null;
	}

	async function saveEdit() {
		if (!editingId || !editKey.trim()) return;
		saving = true;
		try {
			const data: Record<string, unknown> = {
				key: editKey.trim().toUpperCase(),
				is_secret: editIsSecret,
				description: editDescription.trim() || null,
			};
			if (editValue) data.value = editValue;
			await updateAutomationVariable(autoId, editingId, data);
			editingId = null;
			await loadVariables();
		} finally {
			saving = false;
		}
	}

	async function saveNew() {
		if (!newKey.trim()) return;
		saving = true;
		try {
			await createAutomationVariable(autoId, {
				key: newKey.trim().toUpperCase(),
				value: newValue,
				is_secret: newIsSecret,
				description: newDescription.trim() || undefined,
			});
			newRow = false;
			newKey = '';
			newValue = '';
			newDescription = '';
			newIsSecret = false;
			await loadVariables();
		} finally {
			saving = false;
		}
	}

	function cancelNew() {
		newRow = false;
		newKey = '';
		newValue = '';
		newDescription = '';
		newIsSecret = false;
	}

	async function handleDelete(id: number) {
		if (confirmDeleteId === id) {
			await deleteAutomationVariable(autoId, id);
			confirmDeleteId = null;
			await loadVariables();
		} else {
			confirmDeleteId = id;
			setTimeout(() => { if (confirmDeleteId === id) confirmDeleteId = null; }, 3000);
		}
	}

	async function handleReveal(v: AutomationVariable) {
		try {
			const res = await revealVariable(autoId, v.id);
			const idx = variables.findIndex(x => x.id === v.id);
			if (idx >= 0) variables[idx] = { ...variables[idx], value: res.data.value };
			revealedIds = new Set([...revealedIds, v.id]);
		} catch { /* permission denied */ }
	}

	async function handleBulkImport() {
		if (!bulkText.trim()) return;
		bulkLoading = true;
		try {
			await bulkImportVariables(autoId, bulkText);
			showBulkModal = false;
			bulkText = '';
			await loadVariables();
		} finally {
			bulkLoading = false;
		}
	}

	async function handleGenerateToken() {
		webhookLoading = true;
		try {
			const res = await generateWebhookToken(autoId);
			if (auto) {
				auto = { ...auto, webhook_token: res.data.webhook_token };
			}
		} catch { /* error */ }
		finally { webhookLoading = false; }
	}

	function getWebhookUrl(): string {
		if (!auto?.webhook_token) return '';
		return `${window.location.origin}/api/v1/auto/automations/webhook/${auto.webhook_token}`;
	}

	async function copyWebhookUrl() {
		try {
			await navigator.clipboard.writeText(getWebhookUrl());
			webhookCopied = true;
			setTimeout(() => { webhookCopied = false; }, 2000);
		} catch { /* clipboard error */ }
	}

	function formatDate(dateStr: string | null): string {
		if (!dateStr) return '--';
		return new Date(dateStr).toLocaleString('fr-CA');
	}

	function formatJson(val: any): string {
		if (!val) return '{}';
		if (typeof val === 'string') {
			try { val = JSON.parse(val); } catch { return val; }
		}
		return JSON.stringify(val, null, 2);
	}

	function statusColor(status: string): string {
		if (status === 'success') return '#3fb950';
		if (status === 'failed') return '#f85149';
		if (status === 'running') return '#d29922';
		return '#484f58';
	}

	function durationStr(started: string | null, finished: string | null): string {
		if (!started || !finished) return '--';
		const ms = new Date(finished).getTime() - new Date(started).getTime();
		if (ms < 1000) return ms + 'ms';
		if (ms < 60000) return (ms / 1000).toFixed(1) + 's';
		return (ms / 60000).toFixed(1) + 'min';
	}

	let selectedSkill = $derived(skills.find(s => s.id === selectedSkillId) || null);
</script>

<svelte:head>
	<title>{auto?.name || 'Automation'} - Automation Hub</title>
</svelte:head>

<div class="detail-page">
	{#if loading}
		<div class="centered"><div class="spinner"></div></div>
	{:else if error}
		<div class="error-box">{error}</div>
	{:else if auto}
		<!-- Breadcrumb + Header -->
		<div class="page-header">
			<div class="breadcrumb">
				<a href="/auto/automations">Automations</a>
				<span class="sep">/</span>
				<span class="current">{auto.name}</span>
			</div>
			<div class="header-row">
				<div class="header-left">
					<span class="status-dot" style="background:{auto.is_active ? '#3fb950' : '#484f58'}"></span>
					<h2>{auto.name}</h2>
					<span class="type-badge">{auto.automation_type}</span>
					{#if auto.schedule}
						<span class="schedule-badge mono">{cronToHuman(auto.schedule)}</span>
					{/if}
				</div>
				<div class="header-actions">
					<button class="btn-secondary" onclick={handleToggle} disabled={actionLoading}>
						{auto.is_active ? 'Desactiver' : 'Activer'}
					</button>
					<button class="btn-primary" onclick={handleRun} disabled={actionLoading || !auto.is_active}>
						Run
					</button>
				</div>
			</div>
			{#if actionMsg}
				<div class="action-msg">{actionMsg}</div>
			{/if}
		</div>

		<!-- Pipeline Visualization -->
		<div class="pipeline">
			<!-- svelte-ignore a11y_click_events_have_key_events -->
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div class="pipeline-box collect" onclick={() => scrollToSection('section-config')}>
				<div class="pipeline-icon">COLLECT</div>
				<div class="pipeline-type">{collectType}</div>
				<div class="pipeline-detail mono">{collectSummary()}</div>
			</div>
			<div class="pipeline-arrow">
				<svg width="32" height="16" viewBox="0 0 32 16"><path d="M0 8 L24 8 M18 2 L26 8 L18 14" stroke="#30363d" stroke-width="2" fill="none"/></svg>
			</div>
			<!-- svelte-ignore a11y_click_events_have_key_events -->
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div class="pipeline-box ai" class:inactive={!aiConfigObj()} onclick={() => scrollToSection('section-ai')}>
				<div class="pipeline-icon">AI SKILL</div>
				{#if aiSkillName()}
					<div class="pipeline-type">{aiSkillName()}</div>
				{:else}
					<div class="pipeline-type muted">aucun</div>
				{/if}
				{#if aiConfigObj()?.model}
					<div class="pipeline-detail mono">{aiConfigObj().model}</div>
				{/if}
			</div>
			<div class="pipeline-arrow">
				<svg width="32" height="16" viewBox="0 0 32 16"><path d="M0 8 L24 8 M18 2 L26 8 L18 14" stroke="#30363d" stroke-width="2" fill="none"/></svg>
			</div>
			<!-- svelte-ignore a11y_click_events_have_key_events -->
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div class="pipeline-box actions" class:inactive={actionTypes().length === 0} onclick={() => scrollToSection('section-actions')}>
				<div class="pipeline-icon">ACTIONS</div>
				{#if actionTypes().length > 0}
					<div class="pipeline-type">{actionTypes().join(', ')}</div>
				{:else}
					<div class="pipeline-type muted">aucune</div>
				{/if}
			</div>
		</div>

		<!-- Tabs -->
		<div class="tabs">
			<button class="tab" class:active={activeTab === 'overview'} onclick={() => switchTab('overview')}>Overview</button>
			<button class="tab" class:active={activeTab === 'variables'} onclick={() => switchTab('variables')}>Variables</button>
			<button class="tab" class:active={activeTab === 'history'} onclick={() => switchTab('history')}>History</button>
		</div>

		<!-- ======================== Overview Tab ======================== -->
		{#if activeTab === 'overview'}
			<div class="tab-content">

				<!-- Section B: General Info -->
				<div class="section" id="section-general" class:highlight={highlightSection === 'section-general'}>
					<div class="section-header">
						<span>General</span>
						<div class="section-actions">
							{#if generalMsg}<span class="save-msg">{generalMsg}</span>{/if}
							<button class="btn-save" onclick={saveGeneral} disabled={savingGeneral}>{savingGeneral ? '...' : 'Save'}</button>
						</div>
					</div>
					<div class="form-grid">
						<div class="form-field">
							<label class="form-label" for="f-name">Name</label>
							<input id="f-name" class="form-input" bind:value={editName} />
						</div>
						<div class="form-field">
							<label class="form-label" for="f-schedule">Schedule</label>
							<div class="schedule-row">
								<input id="f-schedule" class="form-input mono" bind:value={editSchedule} placeholder="* * * * *" />
								<span class="cron-human">{cronToHuman(editSchedule)}</span>
							</div>
						</div>
						<div class="form-field">
							<label class="form-label" for="f-type">Type</label>
							<span class="form-readonly">{auto.automation_type}</span>
						</div>
						<div class="form-field">
							<label class="form-label" for="f-project">Project</label>
							<select id="f-project" class="form-select" bind:value={editProjectId}>
								<option value={null}>-- aucun --</option>
								{#each projects as p}
									<option value={p.id}>{p.name}</option>
								{/each}
							</select>
						</div>
						<div class="form-field">
							<label class="form-label">Status</label>
							<span class="form-readonly" style="color:{auto.is_active ? '#3fb950' : '#f85149'}">
								{auto.is_active ? 'Actif' : 'Inactif'}
							</span>
						</div>
						<div class="form-field">
							<label class="form-label">Dernier run</label>
							<span class="form-readonly">{formatDate(auto.last_run_at)}</span>
						</div>
					</div>
				</div>

				<!-- Section: Webhook -->
				<div class="section" id="section-webhook">
					<div class="section-header">
						<span>Webhook Trigger</span>
					</div>
					<div class="webhook-content">
						{#if auto.webhook_token}
							<div class="webhook-url-row">
								<label class="form-label">URL</label>
								<div class="webhook-url-box">
									<code class="webhook-url mono">{getWebhookUrl()}</code>
									<button class="btn-secondary btn-sm" onclick={copyWebhookUrl}>
										{webhookCopied ? 'Copied!' : 'Copy'}
									</button>
									<button class="btn-secondary btn-sm" onclick={handleGenerateToken} disabled={webhookLoading}>
										Regenerate
									</button>
								</div>
							</div>
							<div class="webhook-hint">
								<code>curl -X POST "{getWebhookUrl()}" -H "Content-Type: application/json" -d '{"{}"}'</code>
							</div>
						{:else}
							<div class="webhook-empty">
								<span class="muted">No webhook token configured.</span>
								<button class="btn-primary btn-sm" onclick={handleGenerateToken} disabled={webhookLoading}>
									{webhookLoading ? '...' : 'Generate Token'}
								</button>
							</div>
						{/if}
					</div>
				</div>

				<!-- Section C: Config (Collection) -->
				<div class="section" id="section-config" class:highlight={highlightSection === 'section-config'}>
					<div class="section-header">
						<span>Collection Config</span>
						<div class="section-actions">
							{#if configMsg}<span class="save-msg">{configMsg}</span>{/if}
							<button class="btn-save" onclick={saveConfig} disabled={savingConfig}>{savingConfig ? '...' : 'Save'}</button>
						</div>
					</div>
					<div class="config-summary">
						<span class="config-type-label">type:</span>
						<span class="config-type-value mono">{collectType}</span>
						{#if configObj()?.command}
							<span class="config-type-label">command:</span>
							<span class="config-type-value mono">{configObj().command}</span>
						{/if}
					</div>
					<textarea class="json-editor mono" bind:value={editConfig} rows="10" spellcheck="false"></textarea>
				</div>

				<!-- Section D: AI Config -->
				<div class="section" id="section-ai" class:highlight={highlightSection === 'section-ai'}>
					<div class="section-header">
						<span>AI Config</span>
						<div class="section-actions">
							<label class="toggle-label">
								<input type="checkbox" bind:checked={aiEnabled} />
								<span>AI active</span>
							</label>
							{#if aiMsg}<span class="save-msg">{aiMsg}</span>{/if}
							<button class="btn-save" onclick={saveAiConfig} disabled={savingAi}>{savingAi ? '...' : 'Save'}</button>
						</div>
					</div>
					{#if aiEnabled}
						<div class="ai-skill-picker">
							<label class="form-label" for="f-skill">AI Skill</label>
							<select id="f-skill" class="form-select" value={selectedSkillId ?? ''} onchange={onSkillSelect}>
								<option value="">-- aucun --</option>
								{#each skills as s}
									<option value={s.id}>{s.name}{s.description ? ` - ${s.description}` : ''}</option>
								{/each}
							</select>
						</div>
						{#if selectedSkill}
							<div class="skill-preview">
								<div class="skill-info-row">
									<span class="skill-label">model:</span>
									<span class="skill-val mono">{selectedSkill.model}</span>
								</div>
								<div class="skill-info-row">
									<span class="skill-label">output:</span>
									<span class="skill-val mono">{selectedSkill.output_format}</span>
								</div>
								{#if selectedSkill.system_prompt}
									<div class="skill-info-row">
										<span class="skill-label">system_prompt:</span>
										<span class="skill-val mono prompt-preview">{selectedSkill.system_prompt.slice(0, 200)}{selectedSkill.system_prompt.length > 200 ? '...' : ''}</span>
									</div>
								{/if}
							</div>
						{/if}
						<textarea class="json-editor mono" bind:value={editAiConfig} rows="8" spellcheck="false"></textarea>
					{:else}
						<div class="empty-text">AI processing desactive. Activez pour configurer.</div>
					{/if}
				</div>

				<!-- Section E: Actions -->
				<div class="section" id="section-actions" class:highlight={highlightSection === 'section-actions'}>
					<div class="section-header">
						<span>Actions</span>
						<div class="section-actions">
							{#if actionsMsg}<span class="save-msg">{actionsMsg}</span>{/if}
							<button class="btn-save" onclick={saveActionConfig} disabled={savingActions}>{savingActions ? '...' : 'Save'}</button>
						</div>
					</div>
					{#if actionTypes().length > 0}
						<table class="actions-table">
							<thead>
								<tr>
									<th>#</th>
									<th>Type</th>
									<th>Params</th>
								</tr>
							</thead>
							<tbody>
								{#each actionConfigObj().actions || [] as action, i}
									<tr>
										<td class="muted">{i + 1}</td>
										<td><span class="action-type-badge">{action.type || action.action_type || '?'}</span></td>
										<td class="mono action-params">{Object.entries(action).filter(([k]) => k !== 'type' && k !== 'action_type').map(([k, v]) => `${k}=${typeof v === 'string' ? v : JSON.stringify(v)}`).join(', ')}</td>
									</tr>
								{/each}
							</tbody>
						</table>
					{/if}
					<textarea class="json-editor mono" bind:value={editActionConfig} rows="8" spellcheck="false"></textarea>
				</div>
			</div>
		{/if}

		<!-- ======================== Variables Tab ======================== -->
		{#if activeTab === 'variables'}
			<div class="tab-content">
				<div class="vars-header">
					<span class="vars-count">{variables.length} variable{variables.length !== 1 ? 's' : ''}</span>
					<div class="vars-actions">
						<button class="btn-secondary" onclick={() => { showBulkModal = true; }}>Import .env</button>
						<button class="btn-primary" onclick={() => { newRow = true; }}>+ Add Variable</button>
					</div>
				</div>

				{#if varsLoading}
					<div class="centered"><div class="spinner"></div></div>
				{:else}
					<table class="vars-table">
						<thead>
							<tr>
								<th class="col-key">KEY</th>
								<th class="col-value">VALUE</th>
								<th class="col-desc">DESCRIPTION</th>
								<th class="col-act">ACTIONS</th>
							</tr>
						</thead>
						<tbody>
							{#each variables as v (v.id)}
								{#if editingId === v.id}
									<tr class="var-row editing">
										<td><input class="var-input mono" bind:value={editKey} placeholder="KEY_NAME" /></td>
										<td>
											<div class="value-cell">
												<input class="var-input mono" bind:value={editValue} placeholder={editIsSecret ? 'Nouveau secret...' : 'Valeur'} type={editIsSecret ? 'password' : 'text'} />
												<button class="icon-btn" class:active={editIsSecret} onclick={() => { editIsSecret = !editIsSecret; }} title={editIsSecret ? 'Secret' : 'Visible'}>{editIsSecret ? '🔒' : '🔓'}</button>
											</div>
										</td>
										<td><input class="var-input" bind:value={editDescription} placeholder="Description..." /></td>
										<td>
											<button class="act-btn save" onclick={saveEdit} disabled={saving}>✓</button>
											<button class="act-btn cancel" onclick={cancelEdit}>✕</button>
										</td>
									</tr>
								{:else}
									<tr class="var-row">
										<td><span class="key-text mono">{v.key}</span></td>
										<td>
											<div class="value-cell">
												{#if v.is_secret && !revealedIds.has(v.id)}
													<span class="secret-mask mono">--------</span>
													<button class="icon-btn" onclick={() => handleReveal(v)} title="Reveler">👁</button>
												{:else}
													<span class="value-text mono">{v.value}</span>
												{/if}
											</div>
										</td>
										<td><span class="desc-text">{v.description || ''}</span></td>
										<td>
											<button class="act-btn edit" onclick={() => startEdit(v)} title="Modifier">✎</button>
											<button class="act-btn delete" onclick={() => handleDelete(v.id)} title="Supprimer">{confirmDeleteId === v.id ? '?' : '🗑'}</button>
										</td>
									</tr>
								{/if}
							{/each}

							{#if newRow}
								<tr class="var-row new-row">
									<td><input class="var-input mono" bind:value={newKey} placeholder="KEY_NAME" /></td>
									<td>
										<div class="value-cell">
											<input class="var-input mono" bind:value={newValue} placeholder="Valeur" type={newIsSecret ? 'password' : 'text'} />
											<button class="icon-btn" class:active={newIsSecret} onclick={() => { newIsSecret = !newIsSecret; }}>{newIsSecret ? '🔒' : '🔓'}</button>
										</div>
									</td>
									<td><input class="var-input" bind:value={newDescription} placeholder="Description..." /></td>
									<td>
										<button class="act-btn save" onclick={saveNew} disabled={saving || !newKey.trim()}>✓</button>
										<button class="act-btn cancel" onclick={cancelNew}>✕</button>
									</td>
								</tr>
							{/if}
						</tbody>
					</table>

					{#if variables.length === 0 && !newRow}
						<div class="empty-text">Aucune variable. Cliquez "+ Add Variable" ou "Import .env".</div>
					{/if}
				{/if}
			</div>
		{/if}

		<!-- ======================== History Tab ======================== -->
		{#if activeTab === 'history'}
			<div class="tab-content">
				<div class="section">
					<div class="section-header">
						<span>Executions recentes ({results.length})</span>
					</div>
					{#if results.length === 0}
						<div class="empty-text">Aucun resultat</div>
					{:else}
						<table class="results-table">
							<thead>
								<tr>
									<th>Status</th>
									<th>Debut</th>
									<th>Fin</th>
									<th>Duree</th>
									<th>Erreur</th>
								</tr>
							</thead>
							<tbody>
								{#each results as r}
									<!-- svelte-ignore a11y_click_events_have_key_events -->
									<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
									<tr class="result-row" class:expanded={expandedResultId === r.id} onclick={() => { expandedResultId = expandedResultId === r.id ? null : r.id; }}>
										<td>
											<span class="status-cell">
												<span class="result-dot" style="background:{statusColor(r.status)}"></span>
												{r.status}
											</span>
										</td>
										<td class="muted">{formatDate(r.started_at)}</td>
										<td class="muted">{formatDate(r.finished_at)}</td>
										<td class="muted">{durationStr(r.started_at, r.finished_at)}</td>
										<td class="error-text">{r.error || '--'}</td>
									</tr>
									{#if expandedResultId === r.id}
										<tr class="result-detail-row">
											<td colspan="5">
												<div class="result-detail">
													{#if r.input_data}
														<div class="detail-block">
															<div class="detail-label">Input Data</div>
															<pre class="detail-pre mono">{formatJson(r.input_data)}</pre>
														</div>
													{/if}
													{#if r.ai_response}
														<div class="detail-block">
															<div class="detail-label">AI Response</div>
															<pre class="detail-pre mono">{typeof r.ai_response === 'string' ? r.ai_response : formatJson(r.ai_response)}</pre>
														</div>
													{/if}
													{#if r.actions_executed}
														<div class="detail-block">
															<div class="detail-label">Actions Executed</div>
															<pre class="detail-pre mono">{formatJson(r.actions_executed)}</pre>
														</div>
													{/if}
													{#if r.output}
														<div class="detail-block">
															<div class="detail-label">Output</div>
															<pre class="detail-pre mono">{typeof r.output === 'string' ? r.output : formatJson(r.output)}</pre>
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
				</div>
			</div>
		{/if}

		<!-- Bulk Import Modal -->
		{#if showBulkModal}
			<!-- svelte-ignore a11y_click_events_have_key_events -->
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div class="modal-overlay" onclick={() => { showBulkModal = false; }}>
				<!-- svelte-ignore a11y_click_events_have_key_events -->
				<!-- svelte-ignore a11y_no_static_element_interactions -->
				<div class="modal" onclick={(e) => e.stopPropagation()}>
					<div class="modal-header">
						<h3>Import .env</h3>
						<button class="modal-close" onclick={() => { showBulkModal = false; }}>✕</button>
					</div>
					<div class="modal-body">
						<p class="modal-hint">Collez le contenu d'un fichier .env (KEY=value, un par ligne)</p>
						<textarea class="bulk-textarea mono" bind:value={bulkText} placeholder={"API_KEY=your-api-key\nDB_HOST=localhost\n# Comments are ignored\nSECRET_TOKEN=abc123"} rows="12"></textarea>
					</div>
					<div class="modal-footer">
						<button class="btn-secondary" onclick={() => { showBulkModal = false; }}>Annuler</button>
						<button class="btn-primary" onclick={handleBulkImport} disabled={bulkLoading || !bulkText.trim()}>
							{bulkLoading ? 'Import...' : 'Importer'}
						</button>
					</div>
				</div>
			</div>
		{/if}
	{/if}
</div>

<style>
	.detail-page { color: #e0e0e0; }

	.centered { display: flex; justify-content: center; padding: 2rem; }
	.spinner {
		width: 24px; height: 24px;
		border: 3px solid #2d333b; border-top-color: #58a6ff;
		border-radius: 50%;
		animation: spin 0.8s linear infinite;
	}
	@keyframes spin { to { transform: rotate(360deg); } }

	.error-box { background: #5f1c1c; border: 1px solid #f85149; border-radius: 6px; padding: 10px; color: #f87171; font-size: 0.8rem; }

	/* Header */
	.page-header { margin-bottom: 0.75rem; }
	.breadcrumb { font-size: 0.75rem; margin-bottom: 0.5rem; }
	.breadcrumb a { color: #58a6ff; text-decoration: none; }
	.breadcrumb a:hover { text-decoration: underline; }
	.breadcrumb .sep { color: #484f58; margin: 0 0.3rem; }
	.breadcrumb .current { color: #8b949e; }

	.header-row { display: flex; justify-content: space-between; align-items: center; }
	.header-left { display: flex; align-items: center; gap: 0.6rem; }
	.header-left h2 { margin: 0; font-size: 1.1rem; }
	.header-actions { display: flex; gap: 0.5rem; }

	.status-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; }
	.type-badge { background: #21262d; color: #8b949e; padding: 2px 6px; border-radius: 3px; font-size: 0.7rem; }
	.schedule-badge { background: #1c2128; color: #58a6ff; padding: 2px 8px; border-radius: 3px; font-size: 0.7rem; border: 1px solid #30363d; }

	.action-msg { margin-top: 0.5rem; padding: 0.3rem 0.6rem; background: #1c2128; border-radius: 4px; font-size: 0.75rem; color: #8b949e; }

	/* Pipeline Visualization */
	.pipeline {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0;
		padding: 1rem 0.5rem;
		margin-bottom: 0.75rem;
		background: #0d1117;
		border: 1px solid #2d333b;
		border-radius: 6px;
	}
	.pipeline-box {
		border: 1px solid #30363d;
		border-radius: 6px;
		padding: 0.6rem 1rem;
		min-width: 160px;
		max-width: 240px;
		background: #161b22;
		cursor: pointer;
		transition: border-color 0.2s, background 0.2s;
		text-align: center;
	}
	.pipeline-box:hover {
		border-color: #58a6ff;
		background: #1c2128;
	}
	.pipeline-box.inactive {
		border-style: dashed;
		border-color: #21262d;
		opacity: 0.5;
	}
	.pipeline-box.inactive:hover {
		opacity: 0.8;
		border-color: #484f58;
	}
	.pipeline-icon {
		font-size: 0.6rem;
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.08em;
		color: #484f58;
		margin-bottom: 0.3rem;
	}
	.collect .pipeline-icon { color: #58a6ff; }
	.ai .pipeline-icon { color: #d2a8ff; }
	.actions .pipeline-icon { color: #3fb950; }
	.pipeline-type {
		font-size: 0.78rem;
		color: #e0e0e0;
		font-weight: 500;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.pipeline-detail {
		font-size: 0.65rem;
		color: #8b949e;
		margin-top: 0.2rem;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.pipeline-arrow {
		flex-shrink: 0;
		display: flex;
		align-items: center;
		padding: 0 0.25rem;
	}

	/* Buttons */
	.btn-primary { background: #58a6ff; color: #fff; border: none; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-primary:hover { opacity: 0.9; }
	.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }
	.btn-secondary { background: #21262d; color: #8b949e; border: 1px solid #30363d; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-secondary:hover { color: #e0e0e0; border-color: #484f58; }
	.btn-save { background: #21262d; color: #3fb950; border: 1px solid #30363d; padding: 0.25rem 0.6rem; border-radius: 4px; font-size: 0.72rem; cursor: pointer; }
	.btn-save:hover { border-color: #3fb950; background: #1c2128; }
	.btn-save:disabled { opacity: 0.4; cursor: not-allowed; }

	/* Tabs */
	.tabs { display: flex; border-bottom: 1px solid #2d333b; margin-bottom: 1rem; }
	.tab { background: none; border: none; color: #8b949e; padding: 0.5rem 1rem; font-size: 0.8rem; cursor: pointer; border-bottom: 2px solid transparent; }
	.tab:hover { color: #e0e0e0; }
	.tab.active { color: #e0e0e0; border-bottom-color: #58a6ff; }

	/* Sections */
	.section { margin-bottom: 1rem; background: #161b22; border: 1px solid #2d333b; border-radius: 6px; overflow: hidden; }
	.section.highlight { border-color: #58a6ff; box-shadow: 0 0 0 1px #58a6ff33; }
	.section-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 0.5rem 0.75rem;
		background: #1c2128;
		border-bottom: 1px solid #2d333b;
		font-size: 0.65rem;
		font-weight: 600;
		text-transform: uppercase;
		color: #484f58;
		letter-spacing: 0.05em;
	}
	.section-actions { display: flex; align-items: center; gap: 0.5rem; }
	.save-msg { font-size: 0.7rem; color: #3fb950; font-weight: 400; text-transform: none; }

	/* Form fields */
	.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; padding: 0.75rem; }
	.form-field { display: flex; flex-direction: column; gap: 3px; }
	.form-label { font-size: 0.6rem; color: #484f58; text-transform: uppercase; font-weight: 600; letter-spacing: 0.03em; }
	.form-input {
		background: #0d1117;
		border: 1px solid #30363d;
		color: #e0e0e0;
		padding: 0.35rem 0.5rem;
		border-radius: 4px;
		font-size: 0.8rem;
	}
	.form-input:focus { border-color: #58a6ff; outline: none; }
	.form-select {
		background: #0d1117;
		border: 1px solid #30363d;
		color: #e0e0e0;
		padding: 0.35rem 0.5rem;
		border-radius: 4px;
		font-size: 0.8rem;
	}
	.form-select:focus { border-color: #58a6ff; outline: none; }
	.form-readonly { font-size: 0.8rem; padding: 0.35rem 0; }
	.schedule-row { display: flex; align-items: center; gap: 0.5rem; }
	.schedule-row .form-input { flex: 1; }
	.cron-human { font-size: 0.72rem; color: #58a6ff; white-space: nowrap; }

	/* Config summary */
	.config-summary {
		display: flex;
		flex-wrap: wrap;
		gap: 0.3rem 0.75rem;
		padding: 0.5rem 0.75rem;
		border-bottom: 1px solid #1c2128;
	}
	.config-type-label { font-size: 0.65rem; color: #484f58; }
	.config-type-value { font-size: 0.75rem; color: #e0e0e0; }

	/* JSON editor */
	.json-editor {
		width: 100%;
		background: #0d1117;
		border: none;
		border-top: 1px solid #1c2128;
		color: #8b949e;
		padding: 0.75rem;
		font-size: 0.72rem;
		resize: vertical;
		box-sizing: border-box;
		line-height: 1.5;
	}
	.json-editor:focus { outline: none; color: #e0e0e0; }

	/* AI Skill picker */
	.ai-skill-picker { padding: 0.6rem 0.75rem; display: flex; align-items: center; gap: 0.75rem; border-bottom: 1px solid #1c2128; }
	.ai-skill-picker .form-label { margin: 0; white-space: nowrap; }
	.ai-skill-picker .form-select { flex: 1; }

	.skill-preview { padding: 0.5rem 0.75rem; border-bottom: 1px solid #1c2128; background: #0d1117; }
	.skill-info-row { display: flex; gap: 0.5rem; align-items: baseline; margin-bottom: 0.2rem; }
	.skill-label { font-size: 0.6rem; color: #484f58; min-width: 80px; }
	.skill-val { font-size: 0.72rem; color: #8b949e; }
	.prompt-preview { max-height: 3rem; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; word-break: break-word; }

	.toggle-label {
		display: flex;
		align-items: center;
		gap: 0.3rem;
		font-size: 0.7rem;
		color: #8b949e;
		text-transform: none;
		font-weight: 400;
		cursor: pointer;
	}
	.toggle-label input { accent-color: #58a6ff; }

	/* Actions table */
	.actions-table { width: 100%; border-collapse: collapse; font-size: 0.78rem; }
	.actions-table th { padding: 0.4rem 0.75rem; text-align: left; color: #484f58; font-weight: 500; font-size: 0.65rem; text-transform: uppercase; border-bottom: 1px solid #2d333b; }
	.actions-table td { padding: 0.4rem 0.75rem; border-bottom: 1px solid #1c2128; }
	.action-type-badge { background: #21262d; color: #3fb950; padding: 2px 6px; border-radius: 3px; font-size: 0.72rem; font-family: 'JetBrains Mono', monospace; }
	.action-params { font-size: 0.7rem; color: #8b949e; max-width: 400px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

	.empty-text { padding: 1.5rem; text-align: center; color: #484f58; font-size: 0.8rem; }
	.mono { font-family: 'JetBrains Mono', monospace; }
	.muted { color: #8b949e; }

	/* Results table */
	.results-table { width: 100%; border-collapse: collapse; font-size: 0.78rem; }
	.results-table th { padding: 0.5rem 0.75rem; text-align: left; color: #484f58; font-weight: 500; font-size: 0.7rem; border-bottom: 1px solid #2d333b; }
	.results-table td { padding: 0.5rem 0.75rem; border-bottom: 1px solid #1c2128; }
	.result-row { cursor: pointer; transition: background 0.15s; }
	.result-row:hover { background: #1c2128; }
	.result-row.expanded { background: #1c2128; }
	.status-cell { display: inline-flex; align-items: center; gap: 0.4rem; }
	.result-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
	.error-text { color: #f85149; max-width: 300px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

	.result-detail-row td { padding: 0; background: #0d1117; }
	.result-detail { padding: 0.75rem; display: flex; flex-direction: column; gap: 0.5rem; }
	.detail-block { border: 1px solid #1c2128; border-radius: 4px; overflow: hidden; }
	.detail-label { padding: 0.3rem 0.6rem; background: #161b22; font-size: 0.6rem; color: #484f58; text-transform: uppercase; font-weight: 600; letter-spacing: 0.03em; border-bottom: 1px solid #1c2128; }
	.detail-pre { padding: 0.5rem 0.6rem; margin: 0; font-size: 0.7rem; color: #8b949e; overflow-x: auto; white-space: pre-wrap; word-break: break-all; max-height: 300px; overflow-y: auto; }

	/* Variables */
	.vars-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.75rem; }
	.vars-count { color: #8b949e; font-size: 0.8rem; }
	.vars-actions { display: flex; gap: 0.5rem; }

	.vars-table { width: 100%; border-collapse: collapse; font-size: 0.8rem; background: #161b22; border: 1px solid #2d333b; border-radius: 6px; overflow: hidden; }
	.vars-table th { text-align: left; padding: 0.5rem 0.6rem; color: #484f58; font-weight: 600; font-size: 0.65rem; text-transform: uppercase; letter-spacing: 0.03em; border-bottom: 1px solid #2d333b; }
	.col-key { width: 200px; }
	.col-desc { width: 200px; }
	.col-act { width: 80px; }

	.var-row td { padding: 0.45rem 0.6rem; border-bottom: 1px solid #1c2128; vertical-align: middle; }
	.var-row:hover { background: #1c2128; }
	.var-row.editing td, .var-row.new-row td { background: #0d1117; padding: 0.35rem 0.5rem; }

	.key-text { color: #e0e0e0; font-size: 0.78rem; }
	.value-text { color: #8b949e; font-size: 0.78rem; }
	.secret-mask { color: #484f58; font-size: 0.78rem; letter-spacing: 2px; }
	.desc-text { color: #484f58; font-size: 0.75rem; }
	.value-cell { display: flex; align-items: center; gap: 0.4rem; }

	.var-input { background: #0d1117; border: 1px solid #30363d; color: #e0e0e0; padding: 0.3rem 0.5rem; border-radius: 3px; font-size: 0.78rem; width: 100%; }
	.var-input:focus { border-color: #58a6ff; outline: none; }
	.var-input.mono { font-family: 'JetBrains Mono', monospace; }

	.icon-btn { background: none; border: none; cursor: pointer; font-size: 0.75rem; padding: 2px; opacity: 0.5; flex-shrink: 0; }
	.icon-btn:hover { opacity: 1; }
	.icon-btn.active { opacity: 1; }

	.act-btn { background: none; border: 1px solid #30363d; color: #8b949e; padding: 3px 6px; border-radius: 3px; cursor: pointer; font-size: 0.7rem; margin-right: 2px; }
	.act-btn:hover { color: #e0e0e0; border-color: #484f58; }
	.act-btn:disabled { opacity: 0.3; cursor: not-allowed; }
	.act-btn.save { color: #3fb950; }
	.act-btn.cancel { color: #f85149; }
	.act-btn.edit { color: #58a6ff; }
	.act-btn.delete { color: #f85149; }

	/* Modal */
	.modal-overlay { position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.6); display: flex; align-items: center; justify-content: center; z-index: 100; }
	.modal { background: #161b22; border: 1px solid #30363d; border-radius: 8px; width: 540px; max-width: 90vw; }
	.modal-header { display: flex; justify-content: space-between; align-items: center; padding: 0.75rem 1rem; border-bottom: 1px solid #2d333b; }
	.modal-header h3 { margin: 0; font-size: 0.9rem; }
	.modal-close { background: none; border: none; color: #8b949e; cursor: pointer; font-size: 1rem; }
	.modal-body { padding: 1rem; }
	.modal-hint { color: #8b949e; font-size: 0.78rem; margin: 0 0 0.75rem; }
	.bulk-textarea { width: 100%; background: #0d1117; border: 1px solid #30363d; color: #e0e0e0; border-radius: 4px; padding: 0.6rem; font-size: 0.78rem; resize: vertical; box-sizing: border-box; }
	.bulk-textarea:focus { border-color: #58a6ff; outline: none; }
	.modal-footer { display: flex; justify-content: flex-end; gap: 0.5rem; padding: 0.75rem 1rem; border-top: 1px solid #2d333b; }

	/* Webhook */
	.webhook-content { padding: 0.75rem; }
	.webhook-url-row { display: flex; flex-direction: column; gap: 0.3rem; }
	.webhook-url-box { display: flex; align-items: center; gap: 0.5rem; }
	.webhook-url { background: #0d1117; padding: 0.35rem 0.5rem; border-radius: 4px; border: 1px solid #30363d; font-size: 0.72rem; color: #8b949e; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.webhook-hint { margin-top: 0.5rem; }
	.webhook-hint code { display: block; background: #0d1117; padding: 0.4rem 0.5rem; border-radius: 4px; font-size: 0.68rem; color: #484f58; font-family: 'JetBrains Mono', monospace; overflow-x: auto; white-space: nowrap; }
	.webhook-empty { display: flex; align-items: center; gap: 0.75rem; }
	.btn-sm { padding: 0.25rem 0.5rem; font-size: 0.72rem; }
</style>
