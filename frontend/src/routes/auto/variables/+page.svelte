<script lang="ts">
	import { onMount } from 'svelte';
	import {
		getGlobalVariables,
		createGlobalVariable,
		updateGlobalVariable,
		deleteGlobalVariable,
		revealGlobalVariable,
		bulkImportGlobalVariables,
		type GlobalVariable,
	} from '$lib/api/auto';

	let variables = $state<GlobalVariable[]>([]);
	let loading = $state(true);
	let error = $state<string | null>(null);

	// Editing state
	let editingId = $state<number | null>(null);
	let editKey = $state('');
	let editValue = $state('');
	let editDescription = $state('');
	let editIsSecret = $state(false);

	// New row
	let newRow = $state(false);
	let newKey = $state('');
	let newValue = $state('');
	let newDescription = $state('');
	let newIsSecret = $state(false);

	// Bulk import
	let showBulkModal = $state(false);
	let bulkText = $state('');
	let bulkLoading = $state(false);

	// Misc
	let saving = $state(false);
	let revealedIds = $state<Set<number>>(new Set());
	let confirmDeleteId = $state<number | null>(null);

	onMount(async () => {
		await loadVariables();
	});

	async function loadVariables() {
		loading = true;
		error = null;
		try {
			const res = await getGlobalVariables();
			variables = res.data || [];
		} catch (err: unknown) {
			error = (err as { detail?: string })?.detail || 'Failed to load variables';
			variables = [];
		} finally {
			loading = false;
		}
	}

	function startEdit(v: GlobalVariable) {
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
			await updateGlobalVariable(editingId, data);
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
			await createGlobalVariable({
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
			await deleteGlobalVariable(id);
			confirmDeleteId = null;
			await loadVariables();
		} else {
			confirmDeleteId = id;
			setTimeout(() => { if (confirmDeleteId === id) confirmDeleteId = null; }, 3000);
		}
	}

	async function handleReveal(v: GlobalVariable) {
		try {
			const res = await revealGlobalVariable(v.id);
			const idx = variables.findIndex(x => x.id === v.id);
			if (idx >= 0) variables[idx] = { ...variables[idx], value: res.data.value };
			revealedIds = new Set([...revealedIds, v.id]);
		} catch { /* permission denied */ }
	}

	async function handleBulkImport() {
		if (!bulkText.trim()) return;
		bulkLoading = true;
		try {
			await bulkImportGlobalVariables(bulkText);
			showBulkModal = false;
			bulkText = '';
			await loadVariables();
		} finally {
			bulkLoading = false;
		}
	}
</script>

<svelte:head>
	<title>Global Variables - Automation Hub</title>
</svelte:head>

<div class="page">
	<div class="page-header">
		<div class="header-left">
			<h2>Global Variables</h2>
			<span class="subtitle">Organization-level key-value pairs available to all automations</span>
		</div>
		<div class="header-actions">
			<button class="btn-secondary" onclick={() => { showBulkModal = true; }}>Import .env</button>
			<button class="btn-primary" onclick={() => { newRow = true; }}>+ Add Variable</button>
		</div>
	</div>

	{#if error}
		<div class="error-box">{error}</div>
	{/if}

	{#if loading}
		<div class="centered"><div class="spinner"></div></div>
	{:else}
		<div class="vars-count">{variables.length} variable{variables.length !== 1 ? 's' : ''}</div>

		<table class="vars-table">
			<thead>
				<tr>
					<th class="col-key">KEY</th>
					<th class="col-value">VALUE</th>
					<th class="col-desc">DESCRIPTION</th>
					<th class="col-scope">SCOPE</th>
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
									<input class="var-input mono" bind:value={editValue} placeholder={editIsSecret ? 'New secret...' : 'Value'} type={editIsSecret ? 'password' : 'text'} />
									<button class="icon-btn" class:active={editIsSecret} onclick={() => { editIsSecret = !editIsSecret; }} title={editIsSecret ? 'Secret' : 'Visible'}>{editIsSecret ? '&#128274;' : '&#128275;'}</button>
								</div>
							</td>
							<td><input class="var-input" bind:value={editDescription} placeholder="Description..." /></td>
							<td><span class="scope-badge global">global</span></td>
							<td>
								<button class="act-btn save" onclick={saveEdit} disabled={saving}>&#10003;</button>
								<button class="act-btn cancel" onclick={cancelEdit}>&#10005;</button>
							</td>
						</tr>
					{:else}
						<tr class="var-row">
							<td><span class="key-text mono">{v.key}</span></td>
							<td>
								<div class="value-cell">
									{#if v.is_secret && !revealedIds.has(v.id)}
										<span class="secret-mask mono">--------</span>
										<button class="icon-btn" onclick={() => handleReveal(v)} title="Reveal">&#128065;</button>
									{:else}
										<span class="value-text mono">{v.value}</span>
									{/if}
								</div>
							</td>
							<td><span class="desc-text">{v.description || ''}</span></td>
							<td><span class="scope-badge global">global</span></td>
							<td>
								<button class="act-btn edit" onclick={() => startEdit(v)} title="Edit">&#9998;</button>
								<button class="act-btn delete" onclick={() => handleDelete(v.id)} title="Delete">{confirmDeleteId === v.id ? '?' : '&#128465;'}</button>
							</td>
						</tr>
					{/if}
				{/each}

				{#if newRow}
					<tr class="var-row new-row">
						<td><input class="var-input mono" bind:value={newKey} placeholder="KEY_NAME" /></td>
						<td>
							<div class="value-cell">
								<input class="var-input mono" bind:value={newValue} placeholder="Value" type={newIsSecret ? 'password' : 'text'} />
								<button class="icon-btn" class:active={newIsSecret} onclick={() => { newIsSecret = !newIsSecret; }}>{newIsSecret ? '&#128274;' : '&#128275;'}</button>
							</div>
						</td>
						<td><input class="var-input" bind:value={newDescription} placeholder="Description..." /></td>
						<td><span class="scope-badge global">global</span></td>
						<td>
							<button class="act-btn save" onclick={saveNew} disabled={saving || !newKey.trim()}>&#10003;</button>
							<button class="act-btn cancel" onclick={cancelNew}>&#10005;</button>
						</td>
					</tr>
				{/if}
			</tbody>
		</table>

		{#if variables.length === 0 && !newRow}
			<div class="empty-text">No global variables defined. Click "+ Add Variable" or "Import .env" to get started.</div>
		{/if}

		<div class="info-box">
			<span class="info-title">Usage</span>
			<span class="info-text">Reference global variables in automation configs with <code>{'{{KEY_NAME}}'}</code>. Automation-specific variables override globals when keys conflict.</span>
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
					<button class="modal-close" onclick={() => { showBulkModal = false; }}>&#10005;</button>
				</div>
				<div class="modal-body">
					<p class="modal-hint">Paste .env file content (KEY=value, one per line)</p>
					<textarea class="bulk-textarea mono" bind:value={bulkText} placeholder={"API_KEY=your-api-key\nDB_HOST=localhost\n# Comments are ignored\nSECRET_TOKEN=abc123"} rows="12"></textarea>
				</div>
				<div class="modal-footer">
					<button class="btn-secondary" onclick={() => { showBulkModal = false; }}>Cancel</button>
					<button class="btn-primary" onclick={handleBulkImport} disabled={bulkLoading || !bulkText.trim()}>
						{bulkLoading ? 'Importing...' : 'Import'}
					</button>
				</div>
			</div>
		</div>
	{/if}
</div>

<style>
	.page { color: #e0e0e0; }

	.page-header { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 1rem; }
	.header-left { display: flex; flex-direction: column; gap: 0.2rem; }
	.header-left h2 { margin: 0; font-size: 1.1rem; }
	.subtitle { font-size: 0.75rem; color: #484f58; }
	.header-actions { display: flex; gap: 0.5rem; }

	.centered { display: flex; justify-content: center; padding: 2rem; }
	.spinner {
		width: 24px; height: 24px;
		border: 3px solid #2d333b; border-top-color: #58a6ff;
		border-radius: 50%;
		animation: spin 0.8s linear infinite;
	}
	@keyframes spin { to { transform: rotate(360deg); } }

	.error-box { background: #5f1c1c; border: 1px solid #f85149; border-radius: 6px; padding: 10px; color: #f87171; font-size: 0.8rem; margin-bottom: 1rem; }

	.vars-count { color: #8b949e; font-size: 0.8rem; margin-bottom: 0.5rem; }

	/* Buttons */
	.btn-primary { background: #58a6ff; color: #fff; border: none; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-primary:hover { opacity: 0.9; }
	.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }
	.btn-secondary { background: #21262d; color: #8b949e; border: 1px solid #30363d; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-secondary:hover { color: #e0e0e0; border-color: #484f58; }

	/* Table */
	.vars-table { width: 100%; border-collapse: collapse; font-size: 0.8rem; background: #161b22; border: 1px solid #2d333b; border-radius: 6px; overflow: hidden; }
	.vars-table th { text-align: left; padding: 0.5rem 0.6rem; color: #484f58; font-weight: 600; font-size: 0.65rem; text-transform: uppercase; letter-spacing: 0.03em; border-bottom: 1px solid #2d333b; }
	.col-key { width: 200px; }
	.col-desc { width: 200px; }
	.col-scope { width: 80px; }
	.col-act { width: 80px; }

	.var-row td { padding: 0.45rem 0.6rem; border-bottom: 1px solid #1c2128; vertical-align: middle; }
	.var-row:hover { background: #1c2128; }
	.var-row.editing td, .var-row.new-row td { background: #0d1117; padding: 0.35rem 0.5rem; }

	.key-text { color: #e0e0e0; font-size: 0.78rem; }
	.value-text { color: #8b949e; font-size: 0.78rem; }
	.secret-mask { color: #484f58; font-size: 0.78rem; letter-spacing: 2px; }
	.desc-text { color: #484f58; font-size: 0.75rem; }
	.value-cell { display: flex; align-items: center; gap: 0.4rem; }

	.scope-badge {
		display: inline-block;
		padding: 1px 6px;
		border-radius: 3px;
		font-size: 0.65rem;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.03em;
	}
	.scope-badge.global { background: #1c2128; color: #a371f7; border: 1px solid #30363d; }

	.var-input { background: #0d1117; border: 1px solid #30363d; color: #e0e0e0; padding: 0.3rem 0.5rem; border-radius: 3px; font-size: 0.78rem; width: 100%; }
	.var-input:focus { border-color: #58a6ff; outline: none; }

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

	.empty-text { padding: 1.5rem; text-align: center; color: #484f58; font-size: 0.8rem; }
	.mono { font-family: 'JetBrains Mono', monospace; }

	/* Info box */
	.info-box {
		margin-top: 1rem;
		padding: 0.6rem 0.75rem;
		background: #161b22;
		border: 1px solid #2d333b;
		border-radius: 6px;
		display: flex;
		align-items: baseline;
		gap: 0.5rem;
		font-size: 0.75rem;
	}
	.info-title { color: #484f58; font-weight: 600; text-transform: uppercase; font-size: 0.65rem; letter-spacing: 0.03em; flex-shrink: 0; }
	.info-text { color: #8b949e; }
	.info-text code { background: #0d1117; padding: 1px 4px; border-radius: 3px; color: #d2a8ff; font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; }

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
</style>
