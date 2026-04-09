<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';

	interface AISkill {
		id: number;
		name: string;
		description: string | null;
		model: string;
		skill_type: string | null;
		system_prompt: string | null;
		user_prompt_template: string;
		output_format: string;
		max_tokens: number;
		temperature: string;
		example_input: string | null;
		example_output: string | null;
		few_shot_examples: string | Record<string, unknown>[] | null;
		preprocessing: string | Record<string, unknown> | null;
		postprocessing: string | Record<string, unknown> | null;
		output_schema: string | Record<string, unknown> | null;
		tags: string | string[] | null;
		created_at: string;
	}

	let skills = $state<AISkill[]>([]);
	let loading = $state(true);
	let expandedId = $state<number | null>(null);

	// Edit state
	let editingId = $state<number | null>(null);
	let editForm = $state<Partial<AISkill>>({});

	// Create state
	let creating = $state(false);
	let newForm = $state<Partial<AISkill>>({});
	let saving = $state(false);

	// Delete
	let confirmDeleteId = $state<number | null>(null);

	// Fabricator
	let showFabricator = $state(false);
	let fabPrompt = $state('');
	let fabFile = $state<File | null>(null);
	let fabricating = $state(false);
	let fabError = $state<string | null>(null);

	const SKILL_TYPES = ['prompt', 'classifier', 'extractor', 'multi_step', 'chain'];
	const OUTPUT_FORMATS = ['text', 'json', 'markdown'];

	onMount(loadSkills);

	async function loadSkills() {
		loading = true;
		try {
			const res = await api.get<AISkill[]>('/api/v1/auto/skills');
			skills = res.data;
		} catch {
			skills = [];
		} finally {
			loading = false;
		}
	}

	function parseJson(val: unknown): unknown {
		if (!val) return null;
		if (typeof val === 'object') return val;
		try { return JSON.parse(val as string); } catch { return val; }
	}

	function parseTags(skill: AISkill): string[] {
		const t = parseJson(skill.tags);
		return Array.isArray(t) ? t : [];
	}

	function parseFewShot(skill: AISkill): {input: string; output: string}[] {
		const f = parseJson(skill.few_shot_examples);
		return Array.isArray(f) ? f : [];
	}

	// --- Create ---
	function startCreate() {
		creating = true;
		newForm = {
			name: '',
			description: '',
			model: 'claude-haiku-4-5-20251001',
			skill_type: 'prompt',
			system_prompt: '',
			user_prompt_template: '',
			output_format: 'text',
			max_tokens: 1024,
			temperature: '0.0',
			example_input: '',
			example_output: '',
		};
	}

	async function saveCreate() {
		if (!newForm.name?.trim() || !newForm.user_prompt_template?.trim()) return;
		saving = true;
		try {
			await api.post('/api/v1/auto/skills', {
				name: newForm.name,
				description: newForm.description || null,
				model: newForm.model,
				skill_type: newForm.skill_type || 'prompt',
				system_prompt: newForm.system_prompt || null,
				user_prompt_template: newForm.user_prompt_template,
				output_format: newForm.output_format || 'text',
				max_tokens: newForm.max_tokens || 1024,
				temperature: newForm.temperature || '0.0',
				example_input: newForm.example_input || null,
				example_output: newForm.example_output || null,
			});
			creating = false;
			await loadSkills();
		} finally {
			saving = false;
		}
	}

	// --- Edit ---
	function startEdit(s: AISkill) {
		editingId = s.id;
		editForm = { ...s };
		expandedId = s.id;
	}

	function cancelEdit() {
		editingId = null;
		editForm = {};
	}

	async function saveEdit() {
		if (!editingId || !editForm.name?.trim()) return;
		saving = true;
		try {
			await api.patch(`/api/v1/auto/skills/${editingId}`, {
				name: editForm.name,
				description: editForm.description || null,
				model: editForm.model,
				system_prompt: editForm.system_prompt || null,
				user_prompt_template: editForm.user_prompt_template,
				output_format: editForm.output_format || 'text',
				max_tokens: editForm.max_tokens || 1024,
				temperature: editForm.temperature || '0.0',
				example_input: editForm.example_input || null,
				example_output: editForm.example_output || null,
			});
			editingId = null;
			await loadSkills();
		} finally {
			saving = false;
		}
	}

	// --- Delete ---
	async function handleDelete(id: number) {
		if (confirmDeleteId === id) {
			await api.delete(`/api/v1/auto/skills/${id}`);
			confirmDeleteId = null;
			if (expandedId === id) expandedId = null;
			await loadSkills();
		} else {
			confirmDeleteId = id;
			setTimeout(() => { if (confirmDeleteId === id) confirmDeleteId = null; }, 3000);
		}
	}

	function toggleExpand(id: number) {
		if (editingId === id) return;
		expandedId = expandedId === id ? null : id;
	}

	// --- Fabricator ---
	async function fabricate() {
		if (!fabPrompt.trim()) return;
		fabricating = true;
		fabError = null;
		try {
			const formData = new FormData();
			formData.append('description', fabPrompt);
			if (fabFile) formData.append('file', fabFile);
			const response = await fetch('/api/v1/auto/skills/fabricate', {
				method: 'POST',
				body: formData,
			});
			if (!response.ok) {
				const err = await response.json().catch(() => ({ detail: 'Echec' }));
				throw err;
			}
			const res = await response.json();
			const generated = res.data;
			// Pre-fill the create form with AI-generated values
			creating = true;
			showFabricator = false;
			newForm = {
				name: generated.name || '',
				description: generated.description || '',
				model: generated.model || 'claude-haiku-4-5-20251001',
				skill_type: generated.skill_type || 'prompt',
				system_prompt: generated.system_prompt || '',
				user_prompt_template: generated.user_prompt_template || '',
				output_format: generated.output_format || 'text',
				max_tokens: generated.max_tokens || 1024,
				temperature: String(generated.temperature ?? '0.0'),
				example_input: '',
				example_output: '',
			};
			// Handle advanced fields - stringify if needed
			if (generated.preprocessing) {
				(newForm as any).preprocessing = typeof generated.preprocessing === 'string' ? generated.preprocessing : JSON.stringify(generated.preprocessing, null, 2);
			}
			if (generated.postprocessing) {
				(newForm as any).postprocessing = typeof generated.postprocessing === 'string' ? generated.postprocessing : JSON.stringify(generated.postprocessing, null, 2);
			}
			if (generated.few_shot_examples) {
				(newForm as any).few_shot_examples = typeof generated.few_shot_examples === 'string' ? generated.few_shot_examples : JSON.stringify(generated.few_shot_examples, null, 2);
			}
			if (generated.output_schema) {
				(newForm as any).output_schema = typeof generated.output_schema === 'string' ? generated.output_schema : JSON.stringify(generated.output_schema, null, 2);
			}
			if (generated.tags) {
				(newForm as any).tags = typeof generated.tags === 'string' ? generated.tags : JSON.stringify(generated.tags);
			}
			fabPrompt = '';
		} catch (err: any) {
			fabError = err?.detail || 'Echec de la fabrication';
		} finally {
			fabricating = false;
		}
	}
</script>

<svelte:head><title>AI Skills - Automation Hub</title></svelte:head>

<div class="page">
	<div class="page-header">
		<h2>AI Skills</h2>
		<div class="header-actions">
			<span class="count">{skills.length} skills</span>
			<button class="btn-fab" onclick={() => { showFabricator = !showFabricator; }}>✦ Fabricator</button>
			<button class="btn-primary" onclick={startCreate}>+ Manuel</button>
		</div>
	</div>

	{#if loading}
		<div class="empty">Chargement...</div>
	{:else}
		<!-- Fabricator panel -->
		{#if showFabricator}
			<div class="fabricator">
				<div class="fab-header">
					<div class="fab-title">
						<span class="fab-icon">✦</span>
						<span>Skill Fabricator</span>
					</div>
					<button class="btn-cancel" onclick={() => { showFabricator = false; }}>✕</button>
				</div>
				<p class="fab-desc">Decris ce que le skill doit faire. L'AI va generer le skill complet (system prompt, template, preprocessing, few-shot, output schema).</p>
				<textarea
					class="textarea fab-input"
					bind:value={fabPrompt}
					rows="4"
					placeholder="Ex: Un skill qui analyse des factures PDF et extrait le montant, la date, le fournisseur et la categorie fiscale en format JSON."
				></textarea>
				<div class="fab-file-row">
					<label class="fab-file-label">
						<span class="fab-file-icon">{fabFile ? '✓' : '📎'}</span>
						<span>{fabFile ? fabFile.name : 'Ajouter un document exemple (optionnel)'}</span>
						<input
							type="file"
							accept=".pdf,.jpg,.jpeg,.png,.webp,.gif"
							class="fab-file-hidden"
							onchange={(e) => { const t = e.target as HTMLInputElement; fabFile = t.files?.[0] || null; }}
						/>
					</label>
					{#if fabFile}
						<button class="fab-file-clear" onclick={() => { fabFile = null; }}>✕</button>
					{/if}
				</div>
				<p class="fab-file-hint">Photo, screenshot ou PDF — le Fabricator analyse le document pour generer des exemples realistes et comprendre le format attendu.</p>
				{#if fabError}
					<div class="fab-error">{fabError}</div>
				{/if}
				<div class="fab-actions">
					<button class="btn-secondary" onclick={() => { showFabricator = false; }}>Annuler</button>
					<button class="btn-fab-go" onclick={fabricate} disabled={fabricating || !fabPrompt.trim()}>
						{#if fabricating}
							<span class="spinner-sm"></span> Fabrication...
						{:else}
							✦ Fabriquer le skill
						{/if}
					</button>
				</div>
			</div>
		{/if}

		<!-- Create form -->
		{#if creating}
			<div class="skill-form">
				<div class="form-header">
					<h3>Nouveau AI Skill</h3>
					<button class="btn-cancel" onclick={() => creating = false}>✕</button>
				</div>
				<div class="form-grid">
					<div class="field">
						<label>Nom</label>
						<input class="input" bind:value={newForm.name} placeholder="Trading Report Analyzer" />
					</div>
					<div class="field">
						<label>Type</label>
						<select class="input" bind:value={newForm.skill_type}>
							{#each SKILL_TYPES as t}<option value={t}>{t}</option>{/each}
						</select>
					</div>
					<div class="field">
						<label>Model</label>
						<input class="input mono" bind:value={newForm.model} />
					</div>
					<div class="field">
						<label>Output Format</label>
						<select class="input" bind:value={newForm.output_format}>
							{#each OUTPUT_FORMATS as f}<option value={f}>{f}</option>{/each}
						</select>
					</div>
					<div class="field span-2">
						<label>Description</label>
						<input class="input" bind:value={newForm.description} placeholder="Ce que fait ce skill..." />
					</div>
					<div class="field span-2">
						<label>System Prompt</label>
						<textarea class="textarea mono" bind:value={newForm.system_prompt} rows="4" placeholder="Tu es un expert..."></textarea>
					</div>
					<div class="field span-2">
						<label>User Prompt Template <span class="hint">({'{content}'} = donnees injectees)</span></label>
						<textarea class="textarea mono" bind:value={newForm.user_prompt_template} rows="3" placeholder="Analyse ces donnees:\n\n{'{content}'}"></textarea>
					</div>
					<div class="field">
						<label>Max Tokens</label>
						<input class="input" type="number" bind:value={newForm.max_tokens} />
					</div>
					<div class="field">
						<label>Temperature</label>
						<input class="input" bind:value={newForm.temperature} />
					</div>
					<div class="field span-2">
						<label>Exemple Input <span class="hint">(few-shot)</span></label>
						<textarea class="textarea mono" bind:value={newForm.example_input} rows="2" placeholder="Donnees d'exemple..."></textarea>
					</div>
					<div class="field span-2">
						<label>Exemple Output <span class="hint">(reponse attendue)</span></label>
						<textarea class="textarea mono" bind:value={newForm.example_output} rows="2" placeholder="Reponse attendue..."></textarea>
					</div>
				</div>
				<div class="form-actions">
					<button class="btn-secondary" onclick={() => creating = false}>Annuler</button>
					<button class="btn-primary" onclick={saveCreate} disabled={saving || !newForm.name?.trim() || !newForm.user_prompt_template?.trim()}>
						{saving ? 'Saving...' : 'Creer'}
					</button>
				</div>
			</div>
		{/if}

		<!-- Skills table -->
		{#if skills.length === 0 && !creating}
			<div class="empty">Aucun AI skill. Cliquez "+ Nouveau Skill" pour commencer.</div>
		{:else}
			<table class="tbl">
				<thead>
					<tr>
						<th class="col-name">Nom</th>
						<th>Type</th>
						<th>Model</th>
						<th>Format</th>
						<th>Tags</th>
						<th class="col-act">Actions</th>
					</tr>
				</thead>
				<tbody>
					{#each skills as s (s.id)}
						<tr class="skill-row" onclick={() => toggleExpand(s.id)}>
							<td>
								<span class="name-cell">
									<span class="expand-icon">{expandedId === s.id ? '▾' : '▸'}</span>
									<span>
										<span class="skill-name">{s.name}</span>
										{#if s.description}
											<span class="skill-desc">{s.description.slice(0, 60)}</span>
										{/if}
									</span>
								</span>
							</td>
							<td><span class="badge type-{s.skill_type || 'prompt'}">{s.skill_type || 'prompt'}</span></td>
							<td><span class="badge mono">{s.model.replace('claude-', '').replace('-20251001', '')}</span></td>
							<td><span class="badge">{s.output_format}</span></td>
							<td>
								{#each parseTags(s) as tag}
									<span class="tag">{tag}</span>
								{/each}
							</td>
							<td>
								<button class="act-btn edit" onclick={(e) => { e.stopPropagation(); startEdit(s); }} title="Modifier">✎</button>
								<button class="act-btn delete" onclick={(e) => { e.stopPropagation(); handleDelete(s.id); }}>
									{confirmDeleteId === s.id ? '?' : '🗑'}
								</button>
							</td>
						</tr>

						{#if expandedId === s.id}
							<tr class="detail-row">
								<td colspan="6">
									{#if editingId === s.id}
										<!-- Edit form inline -->
										<div class="edit-form">
											<div class="form-grid">
												<div class="field">
													<label>Nom</label>
													<input class="input" bind:value={editForm.name} />
												</div>
												<div class="field">
													<label>Model</label>
													<input class="input mono" bind:value={editForm.model} />
												</div>
												<div class="field span-2">
													<label>Description</label>
													<input class="input" bind:value={editForm.description} />
												</div>
												<div class="field span-2">
													<label>System Prompt</label>
													<textarea class="textarea mono" bind:value={editForm.system_prompt} rows="5"></textarea>
												</div>
												<div class="field span-2">
													<label>User Prompt Template</label>
													<textarea class="textarea mono" bind:value={editForm.user_prompt_template} rows="3"></textarea>
												</div>
												<div class="field">
													<label>Output Format</label>
													<select class="input" bind:value={editForm.output_format}>
														{#each OUTPUT_FORMATS as f}<option value={f}>{f}</option>{/each}
													</select>
												</div>
												<div class="field">
													<label>Max Tokens / Temp</label>
													<div style="display:flex;gap:0.5rem;">
														<input class="input" type="number" bind:value={editForm.max_tokens} style="width:80px;" />
														<input class="input" bind:value={editForm.temperature} style="width:60px;" />
													</div>
												</div>
												<div class="field span-2">
													<label>Exemple Input</label>
													<textarea class="textarea mono" bind:value={editForm.example_input} rows="2"></textarea>
												</div>
												<div class="field span-2">
													<label>Exemple Output</label>
													<textarea class="textarea mono" bind:value={editForm.example_output} rows="2"></textarea>
												</div>
											</div>
											<div class="form-actions">
												<button class="btn-secondary" onclick={cancelEdit}>Annuler</button>
												<button class="btn-primary" onclick={saveEdit} disabled={saving}>
													{saving ? 'Saving...' : 'Sauvegarder'}
												</button>
											</div>
										</div>
									{:else}
										<!-- Read-only detail -->
										<div class="detail-content">
											{#if s.system_prompt}
												<div class="detail-section">
													<span class="detail-label">System Prompt</span>
													<pre class="prompt-block">{s.system_prompt}</pre>
												</div>
											{/if}
											<div class="detail-section">
												<span class="detail-label">User Prompt Template</span>
												<pre class="prompt-block">{s.user_prompt_template}</pre>
											</div>
											<div class="detail-meta">
												<span>max_tokens: {s.max_tokens}</span>
												<span>temperature: {s.temperature}</span>
											</div>

											{#if parseFewShot(s).length > 0}
												<div class="detail-section">
													<span class="detail-label">Few-Shot Examples ({parseFewShot(s).length})</span>
													{#each parseFewShot(s) as ex, i}
														<div class="fewshot-pair">
															<div class="fewshot-label">Input #{i+1}</div>
															<pre class="prompt-block small">{ex.input}</pre>
															<div class="fewshot-label">Output #{i+1}</div>
															<pre class="prompt-block small">{ex.output}</pre>
														</div>
													{/each}
												</div>
											{:else if s.example_input}
												<div class="detail-section">
													<span class="detail-label">Exemple</span>
													<div class="fewshot-pair">
														<div class="fewshot-label">Input</div>
														<pre class="prompt-block small">{s.example_input}</pre>
														{#if s.example_output}
															<div class="fewshot-label">Output</div>
															<pre class="prompt-block small">{s.example_output}</pre>
														{/if}
													</div>
												</div>
											{/if}
										</div>
									{/if}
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

	.btn-primary { background: #58a6ff; color: #fff; border: none; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-primary:hover { opacity: 0.9; }
	.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }
	.btn-secondary { background: #21262d; color: #8b949e; border: 1px solid #30363d; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-secondary:hover { color: #e0e0e0; border-color: #484f58; }
	.btn-cancel { background: none; border: none; color: #8b949e; font-size: 1rem; cursor: pointer; }

	/* Table */
	.tbl { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
	.tbl th { text-align: left; padding: 0.5rem 0.6rem; color: #484f58; font-weight: 600; font-size: 0.65rem; text-transform: uppercase; border-bottom: 1px solid #2d333b; }
	.tbl td { padding: 0.5rem 0.6rem; border-bottom: 1px solid #1c2128; vertical-align: middle; }
	.col-name { width: 280px; }
	.col-act { width: 70px; }

	.skill-row { cursor: pointer; }
	.skill-row:hover { background: #1c2128; }

	.name-cell { display: flex; align-items: flex-start; gap: 0.3rem; }
	.expand-icon { color: #484f58; font-size: 0.7rem; width: 12px; margin-top: 2px; flex-shrink: 0; }
	.skill-name { display: block; color: #e0e0e0; font-size: 0.82rem; }
	.skill-desc { display: block; color: #484f58; font-size: 0.7rem; margin-top: 1px; }

	.badge { background: #21262d; color: #8b949e; padding: 2px 6px; border-radius: 3px; font-size: 0.68rem; }
	.badge.type-classifier { border-left: 2px solid #d29922; }
	.badge.type-extractor { border-left: 2px solid #58a6ff; }
	.badge.type-multi_step { border-left: 2px solid #a371f7; }
	.badge.type-chain { border-left: 2px solid #f85149; }
	.mono { font-family: 'JetBrains Mono', monospace; }

	.tag { background: #1c2128; color: #58a6ff; padding: 1px 5px; border-radius: 3px; font-size: 0.65rem; margin-right: 3px; }

	.act-btn { background: none; border: 1px solid #30363d; color: #8b949e; padding: 3px 6px; border-radius: 3px; cursor: pointer; font-size: 0.7rem; margin-right: 2px; }
	.act-btn:hover { color: #e0e0e0; border-color: #484f58; }
	.act-btn.edit { color: #58a6ff; }
	.act-btn.delete { color: #f85149; }

	/* Detail row */
	.detail-row td { padding: 0; border-bottom: 1px solid #2d333b; }
	.detail-content { padding: 0.75rem 1rem 0.75rem 2rem; background: #161b22; }
	.detail-section { margin-bottom: 0.75rem; }
	.detail-section:last-child { margin-bottom: 0; }
	.detail-label { font-size: 0.65rem; color: #484f58; text-transform: uppercase; display: block; margin-bottom: 0.3rem; }
	.detail-meta { display: flex; gap: 1.5rem; font-size: 0.72rem; color: #484f58; font-family: 'JetBrains Mono', monospace; margin-top: 0.5rem; }

	.prompt-block {
		background: #0d1117; border: 1px solid #2d333b; border-radius: 4px;
		padding: 0.5rem 0.75rem; font-family: 'JetBrains Mono', monospace;
		font-size: 0.72rem; color: #8b949e; margin: 0;
		white-space: pre-wrap; word-break: break-word;
	}
	.prompt-block.small { font-size: 0.68rem; padding: 0.4rem 0.6rem; }

	.fewshot-pair { margin-bottom: 0.5rem; }
	.fewshot-label { font-size: 0.6rem; color: #58a6ff; margin: 0.3rem 0 0.15rem; text-transform: uppercase; }

	/* Forms */
	.skill-form, .edit-form {
		background: #161b22; border: 1px solid #30363d; border-radius: 6px;
		padding: 1rem; margin-bottom: 1rem;
	}
	.form-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.75rem; }
	.form-header h3 { margin: 0; font-size: 0.9rem; }

	.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.6rem; }
	.field { display: flex; flex-direction: column; gap: 0.2rem; }
	.field label { font-size: 0.65rem; color: #484f58; text-transform: uppercase; }
	.hint { text-transform: none; color: #58a6ff; font-size: 0.6rem; }
	.span-2 { grid-column: span 2; }

	.input {
		background: #0d1117; border: 1px solid #30363d; color: #e0e0e0;
		padding: 0.35rem 0.5rem; border-radius: 3px; font-size: 0.78rem;
	}
	.input:focus { border-color: #58a6ff; outline: none; }
	.input.mono { font-family: 'JetBrains Mono', monospace; }

	.textarea {
		background: #0d1117; border: 1px solid #30363d; color: #e0e0e0;
		padding: 0.4rem 0.5rem; border-radius: 3px; font-size: 0.75rem;
		resize: vertical; width: 100%; box-sizing: border-box;
	}
	.textarea:focus { border-color: #58a6ff; outline: none; }
	.textarea.mono { font-family: 'JetBrains Mono', monospace; }

	.form-actions { display: flex; justify-content: flex-end; gap: 0.5rem; margin-top: 0.75rem; }

	.edit-form { padding: 0.75rem 1rem; margin: 0; border: none; border-radius: 0; }

	/* Fabricator */
	.btn-fab {
		background: linear-gradient(135deg, #7c3aed, #a855f7);
		color: #fff;
		border: none;
		padding: 0.35rem 0.75rem;
		border-radius: 4px;
		font-size: 0.78rem;
		cursor: pointer;
		font-weight: 500;
	}
	.btn-fab:hover { opacity: 0.9; }

	.fabricator {
		background: linear-gradient(135deg, #1a1028, #161b22);
		border: 1px solid #7c3aed44;
		border-radius: 8px;
		padding: 1rem;
		margin-bottom: 1rem;
	}
	.fab-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem; }
	.fab-title { display: flex; align-items: center; gap: 0.4rem; font-size: 0.9rem; font-weight: 600; color: #d2a8ff; }
	.fab-icon { font-size: 1rem; }
	.fab-desc { font-size: 0.72rem; color: #8b949e; margin: 0 0 0.6rem; line-height: 1.4; }
	.fab-input {
		background: #0d1117;
		border: 1px solid #7c3aed44;
		color: #e0e0e0;
		font-size: 0.78rem;
		padding: 0.6rem 0.75rem;
		border-radius: 6px;
		resize: vertical;
		width: 100%;
		box-sizing: border-box;
		line-height: 1.5;
	}
	.fab-input:focus { border-color: #a855f7; outline: none; box-shadow: 0 0 0 2px #7c3aed33; }
	.fab-input::placeholder { color: #484f58; }
	.fab-error { color: #f85149; font-size: 0.72rem; margin-top: 0.4rem; }
	.fab-actions { display: flex; justify-content: flex-end; gap: 0.5rem; margin-top: 0.6rem; }
	.btn-fab-go {
		background: linear-gradient(135deg, #7c3aed, #a855f7);
		color: #fff;
		border: none;
		padding: 0.4rem 1rem;
		border-radius: 4px;
		font-size: 0.8rem;
		cursor: pointer;
		font-weight: 500;
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}
	.btn-fab-go:hover { opacity: 0.9; }
	.btn-fab-go:disabled { opacity: 0.4; cursor: not-allowed; }
	.spinner-sm {
		display: inline-block;
		width: 12px;
		height: 12px;
		border: 2px solid rgba(255,255,255,0.3);
		border-top-color: #fff;
		border-radius: 50%;
		animation: spin 0.6s linear infinite;
	}
	@keyframes spin { to { transform: rotate(360deg); } }

	.fab-file-row { display: flex; align-items: center; gap: 0.5rem; margin-top: 0.5rem; }
	.fab-file-label {
		display: flex; align-items: center; gap: 0.4rem;
		background: #161b22; border: 1px dashed #7c3aed44;
		border-radius: 4px; padding: 0.4rem 0.75rem;
		font-size: 0.75rem; color: #8b949e; cursor: pointer;
		transition: border-color 0.15s;
	}
	.fab-file-label:hover { border-color: #a855f7; color: #d2a8ff; }
	.fab-file-icon { font-size: 0.85rem; }
	.fab-file-hidden { display: none; }
	.fab-file-clear { background: none; border: none; color: #f85149; cursor: pointer; font-size: 0.8rem; padding: 2px; }
	.fab-file-hint { font-size: 0.65rem; color: #484f58; margin: 0.3rem 0 0; line-height: 1.3; }
</style>
