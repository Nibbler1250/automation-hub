<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';

	interface WorkflowStep {
		title: string;
		instructions: string;
		inputs: string[];
		expected_outputs: string[];
		validation_rules: string[];
	}

	interface WorkflowResult {
		title: string;
		description: string;
		steps: WorkflowStep[];
		estimated_duration: string;
		required_tools: string[];
		safety_notes: string[];
	}

	// Upload state
	let dragging = $state(false);
	let uploading = $state(false);
	let uploadError = $state('');
	let workflow = $state<WorkflowResult | null>(null);
	let tokensUsed = $state(0);
	let filename = $state('');

	// Save state
	let saving = $state(false);
	let saved = $state(false);

	async function handleFile(file: File) {
		if (!file.name.toLowerCase().endsWith('.pdf')) {
			uploadError = 'Seuls les fichiers PDF sont acceptés';
			return;
		}
		if (file.size > 10 * 1024 * 1024) {
			uploadError = 'Le fichier dépasse 10 MB';
			return;
		}

		uploadError = '';
		uploading = true;
		workflow = null;

		try {
			const formData = new FormData();
			formData.append('file', file);
			const response = await fetch('/api/v1/auto/workflows/import-pdf', {
				method: 'POST',
				credentials: 'include',
				body: formData,
			});
			if (!response.ok) {
				const err = await response.json().catch(() => ({ detail: 'Erreur serveur' }));
				throw new Error(err.detail || 'Erreur lors de l\'analyse');
			}
			const res = await response.json();
			workflow = res.data.workflow;
			tokensUsed = res.data.tokens_used;
			filename = res.data.filename;
		} catch (err: any) {
			uploadError = err.message || 'Erreur lors de l\'upload';
		} finally {
			uploading = false;
		}
	}

	function handleDrop(e: DragEvent) {
		e.preventDefault();
		dragging = false;
		const file = e.dataTransfer?.files?.[0];
		if (file) handleFile(file);
	}

	function handleInput(e: Event) {
		const input = e.target as HTMLInputElement;
		const file = input.files?.[0];
		if (file) handleFile(file);
	}

	async function saveWorkflow() {
		if (!workflow) return;
		saving = true;
		try {
			await api.post('/api/v1/auto/workflows/save', {
				title: workflow.title,
				description: workflow.description,
				steps: workflow.steps,
			});
			saved = true;
		} catch (err: any) {
			uploadError = err?.detail || 'Erreur lors de la sauvegarde';
		} finally {
			saving = false;
		}
	}
</script>

<div class="workflows-page">
	<h2>Import PDF → Workflow</h2>

	{#if !workflow}
		<!-- Dropzone -->
		<div
			class="dropzone"
			class:dragging
			ondragover={(e) => { e.preventDefault(); dragging = true; }}
			ondragleave={() => { dragging = false; }}
			ondrop={handleDrop}
			role="button"
			tabindex="0"
		>
			{#if uploading}
				<div class="uploading">
					<div class="spinner"></div>
					<p>Analyse en cours avec Claude...</p>
					<p class="muted">Cela peut prendre 10-30 secondes</p>
				</div>
			{:else}
				<p>Glissez un PDF ici ou</p>
				<label class="file-btn">
					Parcourir
					<input type="file" accept=".pdf" onchange={handleInput} hidden />
				</label>
				<p class="muted">Max 10 MB — Analyse par Claude Sonnet</p>
			{/if}
		</div>
	{:else}
		<!-- Workflow Preview -->
		<div class="workflow-preview">
			<div class="wf-header">
				<div>
					<h3>{workflow.title}</h3>
					<p class="muted">{workflow.description}</p>
					{#if workflow.estimated_duration}
						<span class="badge">Durée: {workflow.estimated_duration}</span>
					{/if}
					<span class="badge badge-info">{tokensUsed} tokens</span>
					<span class="badge">{filename}</span>
				</div>
				<div class="wf-actions">
					{#if saved}
						<span class="saved-badge">Sauvegardé</span>
					{:else}
						<button onclick={saveWorkflow} disabled={saving}>
							{saving ? 'Sauvegarde...' : 'Sauvegarder comme Automation'}
						</button>
					{/if}
					<button class="btn-secondary" onclick={() => { workflow = null; saved = false; }}>
						Nouveau PDF
					</button>
				</div>
			</div>

			{#if workflow.required_tools.length > 0}
				<div class="wf-tools">
					<strong>Outils requis:</strong>
					{#each workflow.required_tools as tool}
						<span class="tag">{tool}</span>
					{/each}
				</div>
			{/if}

			<div class="steps-list">
				{#each workflow.steps as step, i}
					<div class="step-card">
						<div class="step-number">{i + 1}</div>
						<div class="step-content">
							<h4>{step.title}</h4>
							<p>{step.instructions}</p>
							{#if step.inputs.length > 0}
								<div class="step-meta">
									<strong>Inputs:</strong> {step.inputs.join(', ')}
								</div>
							{/if}
							{#if step.expected_outputs.length > 0}
								<div class="step-meta">
									<strong>Outputs:</strong> {step.expected_outputs.join(', ')}
								</div>
							{/if}
						</div>
					</div>
				{/each}
			</div>

			{#if workflow.safety_notes.length > 0}
				<div class="safety-notes">
					<strong>Notes de sécurité:</strong>
					<ul>
						{#each workflow.safety_notes as note}
							<li>{note}</li>
						{/each}
					</ul>
				</div>
			{/if}
		</div>
	{/if}

	{#if uploadError}
		<div class="error">{uploadError}</div>
	{/if}
</div>

<style>
	.workflows-page { padding: 1.5rem; color: var(--color-text, #e0e0e0); }
	h2 { font-family: 'JetBrains Mono', monospace; margin: 0 0 1.5rem; }
	.muted { color: var(--color-text-muted, #8b949e); }

	.dropzone {
		border: 2px dashed var(--color-border, #30363d);
		border-radius: 8px;
		padding: 3rem;
		text-align: center;
		transition: border-color 0.2s;
		cursor: pointer;
	}
	.dropzone.dragging { border-color: var(--color-primary, #58a6ff); background: rgba(88, 166, 255, 0.05); }
	.file-btn {
		display: inline-block;
		padding: 0.5rem 1rem;
		background: var(--color-primary, #58a6ff);
		color: #fff;
		border-radius: 4px;
		cursor: pointer;
		margin: 0.5rem 0;
	}

	.spinner { width: 32px; height: 32px; border: 3px solid var(--color-border, #30363d); border-top-color: var(--color-primary, #58a6ff); border-radius: 50%; animation: spin 0.8s linear infinite; margin: 0 auto 1rem; }
	@keyframes spin { to { transform: rotate(360deg); } }

	.uploading p { margin: 0.3rem 0; }

	.error { background: rgba(248, 81, 73, 0.15); color: #f85149; padding: 0.75rem; border-radius: 4px; margin-top: 1rem; }

	.workflow-preview { background: var(--color-surface, #161b22); border: 1px solid var(--color-border, #30363d); border-radius: 8px; padding: 1.5rem; }
	.wf-header { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 1.5rem; }
	.wf-header h3 { margin: 0 0 0.3rem; }
	.wf-actions { display: flex; gap: 0.5rem; flex-shrink: 0; }
	button { background: var(--color-primary, #58a6ff); color: #fff; border: none; padding: 0.5rem 1rem; border-radius: 4px; cursor: pointer; font-size: 0.85rem; }
	button:disabled { opacity: 0.5; }
	.btn-secondary { background: var(--color-border, #30363d); }
	.saved-badge { color: #3fb950; font-size: 0.85rem; padding: 0.5rem; }

	.badge { display: inline-block; padding: 2px 8px; border-radius: 3px; font-size: 0.75rem; background: rgba(139, 148, 158, 0.2); margin-right: 0.5rem; margin-top: 0.5rem; }
	.badge-info { background: rgba(88, 166, 255, 0.15); color: #58a6ff; }
	.tag { display: inline-block; padding: 2px 6px; border-radius: 3px; font-size: 0.7rem; background: rgba(63, 185, 80, 0.15); color: #3fb950; margin: 0 4px 4px 0; }

	.wf-tools { margin-bottom: 1rem; font-size: 0.85rem; }

	.steps-list { display: flex; flex-direction: column; gap: 0.75rem; }
	.step-card { display: flex; gap: 1rem; padding: 1rem; background: var(--color-bg, #0f1117); border-radius: 6px; border: 1px solid var(--color-border, #30363d); }
	.step-number { width: 28px; height: 28px; border-radius: 50%; background: var(--color-primary, #58a6ff); color: #fff; display: flex; align-items: center; justify-content: center; font-size: 0.8rem; font-weight: 700; flex-shrink: 0; }
	.step-content h4 { margin: 0 0 0.3rem; font-size: 0.9rem; }
	.step-content p { margin: 0; font-size: 0.85rem; color: var(--color-text-muted, #8b949e); }
	.step-meta { font-size: 0.75rem; margin-top: 0.4rem; color: var(--color-text-muted, #8b949e); }

	.safety-notes { margin-top: 1.5rem; padding: 1rem; background: rgba(210, 153, 34, 0.1); border: 1px solid rgba(210, 153, 34, 0.3); border-radius: 6px; font-size: 0.85rem; }
	.safety-notes ul { margin: 0.5rem 0 0; padding-left: 1.5rem; }
</style>
