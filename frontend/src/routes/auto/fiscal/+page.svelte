<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';

	// ========== Types ==========
	interface Company {
		id: string;
		nom: string;
		type: 'personnel' | 'entreprise';
		tps_inscrit: boolean;
		bureau_domicile_pct: number;
		neq?: string;
		tps_number?: string;
		tvq_number?: string;
	}

	interface Transaction {
		id: number;
		date: string;
		montant: number;
		description: string;
		categorie_id: string | null;
		type: string | null;
		deductible: string;
		source: string;
		tps_inclus: number | null;
		tvq_inclus: number | null;
		confidence: number | null;
		company_id: string | null;
	}

	interface Facture {
		id: number;
		date: string;
		description: string;
		montant: number;
		montant_ht: number | null;
		montant_tps: number | null;
		montant_tvq: number | null;
		categorie: string;
		deductible: string;
		fournisseur: string | null;
		confidence: number | null;
		status: string | null;
		company_id: string | null;
	}

	interface Account {
		id: number;
		code: string;
		nom: string;
		type: string;
		ligne_t2125: string | null;
		deductible: boolean;
	}

	interface CtiRti {
		total_tps_paye: number;
		total_tvq_paye: number;
		total_cti: number;
		total_rti: number;
		facture_count: number;
	}

	// ========== State ==========
	let companies = $state<Company[]>([]);
	let selectedCompanyId = $state<string>('');
	let transactions = $state<Transaction[]>([]);
	let factures = $state<Facture[]>([]);
	let accounts = $state<Account[]>([]);
	let ctiRti = $state<CtiRti | null>(null);
	let loading = $state(true);
	let activeTab = $state<string>('transactions');

	// Import CSV
	let showImportModal = $state(false);
	let importFile = $state<File | null>(null);
	let importBank = $state('');
	let importing = $state(false);
	let importMsg = $state<string | null>(null);

	// Import Document
	let showDocModal = $state(false);
	let docFile = $state<File | null>(null);
	let uploadingDoc = $state(false);
	let docMsg = $state<string | null>(null);

	// Add transaction
	let showAddTx = $state(false);
	let newTx = $state({ date: '', montant: 0, description: '', categorie_id: '', deductible: 'non' });
	let savingTx = $state(false);

	// Add facture
	let showAddFacture = $state(false);
	let newFacture = $state({ date: '', montant: 0, description: '', categorie: '', deductible: 'non', fournisseur: '' });
	let savingFacture = $state(false);

	// Add account
	let showAddAccount = $state(false);
	let newAccount = $state({ code: '', nom: '', type: 'depense', ligne_t2125: '', deductible: true });
	let savingAccount = $state(false);

	// Rapport
	let rapportAnnee = $state(new Date().getFullYear());
	let rapport = $state<Record<string, unknown> | null>(null);
	let rapportLoading = $state(false);

	// Config
	let configSaving = $state(false);
	let configMsg = $state<string | null>(null);

	// Classify
	let classifying = $state(false);
	let classifyingId = $state<number | null>(null);

	// Delete
	let confirmDeleteId = $state<number | null>(null);
	let deleteType = $state<'tx' | 'facture'>('tx');

	// Show profile dropdown
	let showProfileDropdown = $state(false);

	const DEDUCTIBLES = ['non', 'oui_100pct', 'location_bureau', 'bureau_only', 'medical', 'reer'];

	// ========== Derived ==========
	let selectedCompany = $derived(companies.find(c => c.id === selectedCompanyId) || null);
	let isEntreprise = $derived(selectedCompany?.type === 'entreprise');
	let isPersonnel = $derived(selectedCompany?.type === 'personnel');

	let totalTx = $derived(transactions.reduce((s, t) => s + t.montant, 0));
	let totalDeductible = $derived(transactions.filter(t => t.deductible !== 'non').reduce((s, t) => s + t.montant, 0));
	let revenus = $derived(transactions.filter(t => t.montant > 0).reduce((s, t) => s + t.montant, 0));
	let depenses = $derived(transactions.filter(t => t.montant < 0).reduce((s, t) => s + Math.abs(t.montant), 0));

	let availableTabs = $derived.by(() => {
		const tabs: { key: string; label: string }[] = [
			{ key: 'transactions', label: 'Transactions' },
			{ key: 'factures', label: 'Factures' },
		];
		if (isPersonnel) {
			tabs.push({ key: 'rapport-t776', label: 'Rapport T776' });
		}
		if (isEntreprise) {
			tabs.push({ key: 'rapport-t2125', label: 'Rapport T2125' });
			if (selectedCompany?.tps_inscrit) {
				tabs.push({ key: 'cti-rti', label: 'CTI/RTI' });
			}
			tabs.push({ key: 'comptes', label: 'Comptes' });
		}
		tabs.push({ key: 'config', label: 'Config' });
		return tabs;
	});

	// Category badge colors
	const catColors: Record<string, string> = {
		loyer: '#58a6ff',
		assurance: '#d29922',
		reparation: '#f0883e',
		electricite: '#d29922',
		chauffage: '#f0883e',
		publicite: '#d2a8ff',
		logiciel: '#d2a8ff',
		fournitures: '#8b949e',
		telephone: '#3fb950',
		internet: '#3fb950',
		transport: '#58a6ff',
		repas: '#f0883e',
		bureau: '#8b949e',
		formation: '#d2a8ff',
		taxes: '#f85149',
		interet: '#f85149',
		amortissement: '#484f58',
		frais_bancaires: '#f85149',
		vehicule: '#58a6ff',
		honoraires: '#d2a8ff',
	};

	function getCatColor(cat: string | null): string {
		if (!cat) return '#484f58';
		const key = cat.toLowerCase().replace(/[- ]/g, '_');
		return catColors[key] || '#484f58';
	}

	// ========== Init ==========
	onMount(async () => {
		await loadCompanies();
		const saved = localStorage.getItem('fiscal_company_id');
		if (saved && companies.find(c => c.id === saved)) {
			selectedCompanyId = saved;
		} else if (companies.length > 0) {
			selectedCompanyId = companies[0].id;
		}
		await loadData();
	});

	async function loadCompanies() {
		try {
			const res = await api.get<Company[]>('/api/v1/auto/fiscal/companies');
			companies = res.data;
		} catch {
			companies = [];
		}
	}

	async function selectCompany(id: string) {
		selectedCompanyId = id;
		localStorage.setItem('fiscal_company_id', id);
		showProfileDropdown = false;
		activeTab = 'transactions';
		rapport = null;
		ctiRti = null;
		await loadData();
	}

	async function loadData() {
		if (!selectedCompanyId) { loading = false; return; }
		loading = true;
		try {
			const [tRes, fRes] = await Promise.all([
				api.get<Transaction[]>(`/api/v1/auto/fiscal/transactions?company_id=${selectedCompanyId}&limit=200`),
				api.get<Facture[]>(`/api/v1/auto/fiscal/factures?company_id=${selectedCompanyId}&limit=200`),
			]);
			transactions = tRes.data;
			factures = fRes.data;
		} catch {
			transactions = [];
			factures = [];
		} finally {
			loading = false;
		}
	}

	// ========== Import CSV ==========
	async function handleImport() {
		if (!importFile) return;
		importing = true;
		importMsg = null;
		try {
			const formData = new FormData();
			formData.append('file', importFile);
			if (importBank) formData.append('bank_type', importBank);
			const res = await fetch('/api/v1/auto/fiscal/import-csv', { method: 'POST', body: formData, credentials: 'include' });
			const data = await res.json();
			if (res.ok) {
				importMsg = `${data.data?.imported || 0} transactions importees`;
				showImportModal = false;
				importFile = null;
				await loadData();
			} else {
				importMsg = 'Erreur: ' + (data.detail || 'echec');
			}
		} catch (e) {
			importMsg = 'Erreur: ' + String(e);
		} finally {
			importing = false;
		}
	}

	// ========== Import Document ==========
	async function handleDocUpload() {
		if (!docFile) return;
		uploadingDoc = true;
		docMsg = null;
		try {
			const formData = new FormData();
			formData.append('file', docFile);
			formData.append('company_id', selectedCompanyId);
			const res = await fetch('/api/v1/auto/fiscal/factures/upload', { method: 'POST', body: formData, credentials: 'include' });
			const data = await res.json();
			if (res.ok) {
				docMsg = data.data?.message || 'Document importe';
				showDocModal = false;
				docFile = null;
				await loadData();
			} else {
				docMsg = 'Erreur: ' + (data.detail || 'echec');
			}
		} catch (e) {
			docMsg = 'Erreur: ' + String(e);
		} finally {
			uploadingDoc = false;
		}
	}

	// ========== Add Transaction ==========
	async function saveTx() {
		savingTx = true;
		try {
			await api.post('/api/v1/auto/fiscal/transactions', { ...newTx, company_id: selectedCompanyId });
			showAddTx = false;
			newTx = { date: '', montant: 0, description: '', categorie_id: '', deductible: 'non' };
			await loadData();
		} finally {
			savingTx = false;
		}
	}

	// ========== Add Facture ==========
	async function saveFacture() {
		savingFacture = true;
		try {
			await api.post('/api/v1/auto/fiscal/factures', { ...newFacture, company_id: selectedCompanyId });
			showAddFacture = false;
			newFacture = { date: '', montant: 0, description: '', categorie: '', deductible: 'non', fournisseur: '' };
			await loadData();
		} finally {
			savingFacture = false;
		}
	}

	// ========== Add Account ==========
	async function saveAccount() {
		savingAccount = true;
		try {
			await api.post('/api/v1/auto/fiscal/accounts', { ...newAccount, company_id: selectedCompanyId });
			showAddAccount = false;
			newAccount = { code: '', nom: '', type: 'depense', ligne_t2125: '', deductible: true };
			await loadAccounts();
		} finally {
			savingAccount = false;
		}
	}

	async function loadAccounts() {
		try {
			const res = await api.get<Account[]>(`/api/v1/auto/fiscal/accounts?company_id=${selectedCompanyId}`);
			accounts = res.data;
		} catch {
			accounts = [];
		}
	}

	// ========== Delete ==========
	async function handleDelete(type: 'tx' | 'facture', id: number) {
		if (confirmDeleteId === id && deleteType === type) {
			const endpoint = type === 'tx' ? 'transactions' : 'factures';
			await api.delete(`/api/v1/auto/fiscal/${endpoint}/${id}`);
			confirmDeleteId = null;
			await loadData();
		} else {
			confirmDeleteId = id;
			deleteType = type;
			setTimeout(() => { if (confirmDeleteId === id) confirmDeleteId = null; }, 3000);
		}
	}

	// ========== Classify ==========
	async function classifyAll() {
		classifying = true;
		try {
			await api.post(`/api/v1/auto/fiscal/transactions/classify-all?company_id=${selectedCompanyId}`);
			await loadData();
		} finally {
			classifying = false;
		}
	}

	async function classifySingle(id: number) {
		classifyingId = id;
		try {
			await api.post(`/api/v1/auto/fiscal/transactions/${id}/classify`);
			await loadData();
		} finally {
			classifyingId = null;
		}
	}

	// ========== Rapport ==========
	async function loadRapport() {
		rapportLoading = true;
		try {
			const res = await api.get<Record<string, unknown>>(`/api/v1/auto/fiscal/rapport/${rapportAnnee}`);
			rapport = res.data;
		} catch {
			rapport = null;
		} finally {
			rapportLoading = false;
		}
	}

	// ========== CTI/RTI ==========
	async function loadCtiRti() {
		try {
			const res = await api.get<CtiRti>(`/api/v1/auto/fiscal/cti-rti?company_id=${selectedCompanyId}&annee=${rapportAnnee}`);
			ctiRti = res.data;
		} catch {
			ctiRti = null;
		}
	}

	// ========== Config ==========
	async function saveConfig() {
		if (!selectedCompany) return;
		configSaving = true;
		configMsg = null;
		try {
			const { id, organization_id, created_at, ...updateData } = selectedCompany as any;
			await api.patch(`/api/v1/auto/fiscal/companies/${selectedCompanyId}`, updateData);
			configMsg = 'Configuration sauvegardee';
			await loadCompanies();
			setTimeout(() => { configMsg = null; }, 3000);
		} catch {
			configMsg = 'Erreur lors de la sauvegarde';
		} finally {
			configSaving = false;
		}
	}

	// ========== Export CSV ==========
	function exportRapportCsv() {
		if (!rapport) return;
		const lines: string[] = ['Section,Ligne,Description,Montant'];
		const depensesData = (rapport.depenses || rapport.expenses || {}) as Record<string, unknown>;
		const revenusData = (rapport.revenus || rapport.income || {}) as Record<string, unknown>;

		for (const [key, val] of Object.entries(revenusData)) {
			lines.push(`Revenus,,${key},${val}`);
		}
		for (const [key, val] of Object.entries(depensesData)) {
			if (typeof val === 'object' && val !== null) {
				const obj = val as Record<string, unknown>;
				lines.push(`Depenses,${key},${obj.description || key},${obj.montant || 0}`);
			} else {
				lines.push(`Depenses,,${key},${val}`);
			}
		}

		const blob = new Blob([lines.join('\n')], { type: 'text/csv' });
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = `rapport-fiscal-${rapportAnnee}.csv`;
		a.click();
		URL.revokeObjectURL(url);
	}

	// ========== Helpers ==========
	function fmtMoney(n: number | null | undefined): string {
		if (n == null) return '$0.00';
		return n < 0 ? `-$${Math.abs(n).toFixed(2)}` : `$${n.toFixed(2)}`;
	}

	function deductColor(d: string): string {
		if (d === 'oui_100pct') return '#3fb950';
		if (d === 'location_bureau' || d === 'bureau_only') return '#58a6ff';
		if (d === 'medical' || d === 'reer') return '#d29922';
		return '#484f58';
	}

	function confianceDot(c: number | null): { color: string; label: string } {
		if (c == null) return { color: '#484f58', label: '--' };
		if (c > 80) return { color: '#3fb950', label: `${c}%` };
		if (c >= 50) return { color: '#d29922', label: `${c}%` };
		return { color: '#f85149', label: `${c}%` };
	}

	function statusBadge(s: string | null): { bg: string; color: string; label: string } {
		if (s === 'confirmed') return { bg: '#1a2a1f', color: '#3fb950', label: 'Confirme' };
		if (s === 'rejected') return { bg: '#3d1c1c', color: '#f85149', label: 'Rejete' };
		return { bg: '#21262d', color: '#8b949e', label: 'Brouillon' };
	}

	// T776 expense lines
	const T776_LINES: Record<string, string> = {
		'8810': 'Publicite',
		'8860': 'Assurances',
		'8871': 'Interet et frais bancaires',
		'8911': 'Entretien et reparations',
		'8960': 'Frais de gestion et administration',
		'8910': 'Frais juridiques et comptables',
		'9060': 'Impot foncier',
		'9180': 'Electricite',
		'9200': 'Chauffage',
		'9220': 'Eau',
		'9281': 'Vehicule',
		'9270': 'Salaires et avantages',
		'9369': 'Autres depenses',
		'9936': 'Amortissement',
		'9945': 'Bureau a domicile',
	};
</script>

<svelte:head><title>Fiscal - Automation Hub</title></svelte:head>

<div class="page">
	<!-- ========== Header ========== -->
	<div class="page-header">
		<div class="header-left">
			<h2>Fiscal</h2>
			{#if companies.length > 0}
				<div class="profile-selector">
					<button class="profile-btn" onclick={() => { showProfileDropdown = !showProfileDropdown; }}>
						<span class="profile-icon">{isEntreprise ? '🏢' : '👤'}</span>
						<span class="profile-name">{selectedCompany?.nom || 'Selectionner'}</span>
						<span class="profile-arrow">▾</span>
					</button>
					{#if showProfileDropdown}
						<!-- svelte-ignore a11y_click_events_have_key_events -->
						<!-- svelte-ignore a11y_no_static_element_interactions -->
						<div class="profile-dropdown">
							{#each companies as c}
								<button
									class="profile-option"
									class:active={c.id === selectedCompanyId}
									onclick={() => selectCompany(c.id)}
								>
									<span>{c.type === 'entreprise' ? '🏢' : '👤'}</span>
									<span>{c.nom}</span>
									<span class="profile-type-label">{c.type}</span>
								</button>
							{/each}
						</div>
					{/if}
				</div>
			{/if}
		</div>
		<div class="header-actions">
			<button class="btn-import" onclick={() => { showDocModal = true; }}>Import Document</button>
			<button class="btn-import" onclick={() => { showImportModal = true; }}>Import CSV</button>
			{#if activeTab === 'transactions'}
				<button class="btn-primary" onclick={() => { showAddTx = true; }}>+ Transaction</button>
			{:else if activeTab === 'factures'}
				<button class="btn-primary" onclick={() => { showAddFacture = true; }}>+ Facture</button>
			{/if}
		</div>
	</div>

	{#if importMsg}
		<div class="msg-bar">{importMsg}</div>
	{/if}
	{#if docMsg}
		<div class="msg-bar">{docMsg}</div>
	{/if}

	<!-- ========== KPI Cards ========== -->
	{#if !loading && selectedCompany}
		<div class="summary-row">
			{#if isPersonnel}
				<div class="summary-item">
					<span class="summary-label">Total transactions</span>
					<span class="summary-value mono" style="color:{totalTx < 0 ? '#f85149' : '#3fb950'}">{fmtMoney(totalTx)}</span>
				</div>
				<div class="summary-item">
					<span class="summary-label">Total deductible</span>
					<span class="summary-value mono" style="color:#58a6ff">{fmtMoney(totalDeductible)}</span>
				</div>
				<div class="summary-item">
					<span class="summary-label">Factures</span>
					<span class="summary-value mono">{factures.length}</span>
				</div>
			{:else}
				<div class="summary-item">
					<span class="summary-label">Revenus</span>
					<span class="summary-value mono" style="color:#3fb950">{fmtMoney(revenus)}</span>
				</div>
				<div class="summary-item">
					<span class="summary-label">Depenses</span>
					<span class="summary-value mono" style="color:#f85149">{fmtMoney(depenses)}</span>
				</div>
				<div class="summary-item">
					<span class="summary-label">CTI reclamable</span>
					<span class="summary-value mono" style="color:#d2a8ff">{ctiRti ? fmtMoney(ctiRti.total_cti) : '--'}</span>
				</div>
			{/if}
		</div>
	{/if}

	<!-- ========== Tabs ========== -->
	<div class="tabs">
		{#each availableTabs as tab}
			<button
				class="tab"
				class:active={activeTab === tab.key}
				onclick={() => {
					activeTab = tab.key;
					if (tab.key === 'rapport-t776' || tab.key === 'rapport-t2125') { if (!rapport) loadRapport(); }
					if (tab.key === 'cti-rti') { if (!ctiRti) loadCtiRti(); }
					if (tab.key === 'comptes') { if (accounts.length === 0) loadAccounts(); }
				}}
			>{tab.label}</button>
		{/each}
	</div>

	{#if loading}
		<div class="empty">Chargement...</div>

	<!-- ================ TAB: Transactions ================ -->
	{:else if activeTab === 'transactions'}

		<div class="tab-actions">
			<button class="btn-ai" onclick={classifyAll} disabled={classifying}>
				{classifying ? 'Classification...' : 'Classer par IA'}
			</button>
		</div>

		{#if showAddTx}
			<div class="add-form">
				<div class="form-row">
					<div class="field"><label>Date</label><input class="input mono" type="date" bind:value={newTx.date} /></div>
					<div class="field"><label>Montant</label><input class="input mono" type="number" step="0.01" bind:value={newTx.montant} /></div>
					<div class="field grow"><label>Description</label><input class="input" bind:value={newTx.description} /></div>
					<div class="field"><label>Categorie</label><input class="input" bind:value={newTx.categorie_id} placeholder="epicerie..." /></div>
					<div class="field">
						<label>Deductible</label>
						<select class="input" bind:value={newTx.deductible}>
							{#each DEDUCTIBLES as d}<option value={d}>{d}</option>{/each}
						</select>
					</div>
					<div class="field-btns">
						<button class="btn-save" onclick={saveTx} disabled={savingTx}>✓</button>
						<button class="btn-cancel" onclick={() => { showAddTx = false; }}>✕</button>
					</div>
				</div>
			</div>
		{/if}

		{#if transactions.length === 0}
			<div class="empty">Aucune transaction. Cliquez "Import CSV" pour importer un releve bancaire.</div>
		{:else}
			<table class="tbl">
				<thead>
					<tr>
						<th>Date</th>
						<th>Description</th>
						<th class="r">Montant</th>
						<th>Categorie</th>
						<th>Deductible</th>
						<th class="r">TPS</th>
						<th class="r">TVQ</th>
						<th>Confiance</th>
						<th class="w-act"></th>
					</tr>
				</thead>
				<tbody>
					{#each transactions as t}
						{@const conf = confianceDot(t.confidence)}
						<tr>
							<td class="mono">{t.date}</td>
							<td class="desc-cell">{t.description.slice(0, 55)}</td>
							<td class="r mono" style="color:{t.montant < 0 ? '#f85149' : '#3fb950'}">{fmtMoney(t.montant)}</td>
							<td>
								{#if t.categorie_id}
									<span class="cat-badge" style="border-color:{getCatColor(t.categorie_id)};color:{getCatColor(t.categorie_id)}">{t.categorie_id}</span>
								{:else}
									<span class="muted">-</span>
								{/if}
							</td>
							<td><span style="color:{deductColor(t.deductible)}">{t.deductible}</span></td>
							<td class="r mono muted">{t.tps_inclus != null ? fmtMoney(t.tps_inclus) : '-'}</td>
							<td class="r mono muted">{t.tvq_inclus != null ? fmtMoney(t.tvq_inclus) : '-'}</td>
							<td>
								<span class="conf-dot" style="background:{conf.color}" title="{conf.label}"></span>
								<span class="conf-label mono" style="color:{conf.color}">{conf.label}</span>
							</td>
							<td class="act-cell">
								<button
									class="act-btn ai"
									onclick={() => classifySingle(t.id)}
									disabled={classifyingId === t.id}
									title="Reclasser par IA"
								>{classifyingId === t.id ? '...' : 'IA'}</button>
								<button class="act-btn delete" onclick={() => handleDelete('tx', t.id)}>
									{confirmDeleteId === t.id && deleteType === 'tx' ? '?' : '✕'}
								</button>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		{/if}

	<!-- ================ TAB: Factures ================ -->
	{:else if activeTab === 'factures'}

		{#if showAddFacture}
			<div class="add-form">
				<div class="form-row">
					<div class="field"><label>Date</label><input class="input mono" type="date" bind:value={newFacture.date} /></div>
					<div class="field"><label>Montant</label><input class="input mono" type="number" step="0.01" bind:value={newFacture.montant} /></div>
					<div class="field"><label>Fournisseur</label><input class="input" bind:value={newFacture.fournisseur} /></div>
					<div class="field grow"><label>Description</label><input class="input" bind:value={newFacture.description} /></div>
					<div class="field"><label>Categorie</label><input class="input" bind:value={newFacture.categorie} placeholder="logiciel..." /></div>
					<div class="field">
						<label>Deductible</label>
						<select class="input" bind:value={newFacture.deductible}>
							{#each DEDUCTIBLES as d}<option value={d}>{d}</option>{/each}
						</select>
					</div>
					<div class="field-btns">
						<button class="btn-save" onclick={saveFacture} disabled={savingFacture}>✓</button>
						<button class="btn-cancel" onclick={() => { showAddFacture = false; }}>✕</button>
					</div>
				</div>
			</div>
		{/if}

		{#if factures.length === 0}
			<div class="empty">Aucune facture enregistree.</div>
		{:else}
			<table class="tbl">
				<thead>
					<tr>
						<th>Fournisseur</th>
						<th>Date</th>
						<th class="r">HT</th>
						<th class="r">TPS</th>
						<th class="r">TVQ</th>
						<th class="r">TTC</th>
						<th>Categorie</th>
						<th>Confiance</th>
						<th>Status</th>
						<th class="w-act"></th>
					</tr>
				</thead>
				<tbody>
					{#each factures as f}
						{@const conf = confianceDot(f.confidence)}
						{@const sts = statusBadge(f.status)}
						<tr>
							<td>{f.fournisseur || '-'}</td>
							<td class="mono">{f.date}</td>
							<td class="r mono">{fmtMoney(f.montant_ht)}</td>
							<td class="r mono muted">{fmtMoney(f.montant_tps)}</td>
							<td class="r mono muted">{fmtMoney(f.montant_tvq)}</td>
							<td class="r mono" style="color:#e0e0e0">{fmtMoney(f.montant)}</td>
							<td>
								{#if f.categorie}
									<span class="cat-badge" style="border-color:{getCatColor(f.categorie)};color:{getCatColor(f.categorie)}">{f.categorie}</span>
								{:else}
									<span class="muted">-</span>
								{/if}
							</td>
							<td>
								{#if f.confidence != null}
									<div class="conf-bar-wrap">
										<div class="conf-bar" style="width:{f.confidence}%;background:{conf.color}"></div>
									</div>
									<span class="conf-label mono" style="color:{conf.color}">{conf.label}</span>
								{:else}
									<span class="muted">--</span>
								{/if}
							</td>
							<td><span class="status-badge" style="background:{sts.bg};color:{sts.color}">{sts.label}</span></td>
							<td>
								<button class="act-btn delete" onclick={() => handleDelete('facture', f.id)}>
									{confirmDeleteId === f.id && deleteType === 'facture' ? '?' : '✕'}
								</button>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		{/if}

	<!-- ================ TAB: Rapport T776 (personnel) ================ -->
	{:else if activeTab === 'rapport-t776'}
		<div class="rapport-header">
			<div class="rapport-year">
				<label>Annee:</label>
				<input class="input mono" type="number" bind:value={rapportAnnee} min="2020" max="2030" />
				<button class="btn-secondary" onclick={loadRapport} disabled={rapportLoading}>
					{rapportLoading ? '...' : 'Generer'}
				</button>
				{#if rapport}
					<button class="btn-secondary" onclick={exportRapportCsv}>Exporter CSV</button>
				{/if}
			</div>
		</div>
		{#if rapportLoading}
			<div class="empty">Generation du rapport...</div>
		{:else if rapport}
			{@const rev = (rapport.revenus || rapport.income || {}) as Record<string, unknown>}
			{@const dep = (rapport.depenses || rapport.expenses || {}) as Record<string, unknown>}
			{@const totalRev = (rapport.total_revenus || rapport.total_income || 0) as number}
			{@const totalDep = (rapport.total_depenses || rapport.total_expenses || 0) as number}
			{@const revNet = (rapport.revenu_net || rapport.net_income || (totalRev - totalDep)) as number}

			<div class="rapport-section">
				<h3 class="section-title">Revenus</h3>
				<table class="tbl">
					<thead><tr><th>Description</th><th class="r">Montant</th></tr></thead>
					<tbody>
						{#each Object.entries(rev) as [key, val]}
							<tr>
								<td>{key}</td>
								<td class="r mono" style="color:#3fb950">{fmtMoney(val as number)}</td>
							</tr>
						{/each}
						{#if Object.keys(rev).length === 0}
							<tr><td colspan="2" class="muted">Aucun revenu</td></tr>
						{/if}
					</tbody>
					<tfoot>
						<tr class="total-row"><td>Total revenus</td><td class="r mono" style="color:#3fb950">{fmtMoney(totalRev)}</td></tr>
					</tfoot>
				</table>
			</div>

			<div class="rapport-section">
				<h3 class="section-title">Depenses</h3>
				<table class="tbl">
					<thead><tr><th>Ligne</th><th>Description</th><th class="r">Montant</th></tr></thead>
					<tbody>
						{#each Object.entries(dep) as [key, val]}
							{@const isObj = typeof val === 'object' && val !== null}
							{@const obj = isObj ? (val as Record<string, unknown>) : null}
							<tr>
								<td class="mono muted">{obj?.ligne || key}</td>
								<td>{obj?.description || T776_LINES[key] || key}</td>
								<td class="r mono" style="color:#f85149">{fmtMoney((obj?.montant || val) as number)}</td>
							</tr>
						{/each}
						{#if Object.keys(dep).length === 0}
							<tr><td colspan="3" class="muted">Aucune depense</td></tr>
						{/if}
					</tbody>
					<tfoot>
						<tr class="total-row"><td></td><td>Total depenses</td><td class="r mono" style="color:#f85149">{fmtMoney(totalDep)}</td></tr>
					</tfoot>
				</table>
			</div>

			<div class="rapport-section resume-section">
				<h3 class="section-title">Resume</h3>
				<div class="resume-grid">
					<div class="resume-item">
						<span class="resume-label">Total revenus</span>
						<span class="resume-value mono" style="color:#3fb950">{fmtMoney(totalRev)}</span>
					</div>
					<div class="resume-item">
						<span class="resume-label">Total depenses</span>
						<span class="resume-value mono" style="color:#f85149">{fmtMoney(totalDep)}</span>
					</div>
					<div class="resume-item highlight">
						<span class="resume-label">Revenu net location</span>
						<span class="resume-value mono" style="color:{revNet >= 0 ? '#3fb950' : '#f85149'}">{fmtMoney(revNet)}</span>
					</div>
				</div>
			</div>
		{:else}
			<div class="empty">Cliquez "Generer" pour voir le rapport fiscal T776.</div>
		{/if}

	<!-- ================ TAB: Rapport T2125 (entreprise) ================ -->
	{:else if activeTab === 'rapport-t2125'}
		<div class="rapport-header">
			<div class="rapport-year">
				<label>Annee:</label>
				<input class="input mono" type="number" bind:value={rapportAnnee} min="2020" max="2030" />
				<button class="btn-secondary" onclick={loadRapport} disabled={rapportLoading}>
					{rapportLoading ? '...' : 'Generer'}
				</button>
				{#if rapport}
					<button class="btn-secondary" onclick={exportRapportCsv}>Exporter CSV</button>
				{/if}
			</div>
		</div>
		{#if rapportLoading}
			<div class="empty">Generation du rapport...</div>
		{:else if rapport}
			{@const rev = (rapport.revenus || rapport.income || {}) as Record<string, unknown>}
			{@const dep = (rapport.depenses || rapport.expenses || {}) as Record<string, unknown>}
			{@const totalRev = (rapport.total_revenus || rapport.total_income || 0) as number}
			{@const totalDep = (rapport.total_depenses || rapport.total_expenses || 0) as number}
			{@const revNet = (rapport.revenu_net || rapport.net_income || (totalRev - totalDep)) as number}

			<div class="rapport-section">
				<h3 class="section-title">Revenus entreprise</h3>
				<table class="tbl">
					<thead><tr><th>Description</th><th class="r">Montant</th></tr></thead>
					<tbody>
						{#each Object.entries(rev) as [key, val]}
							<tr>
								<td>{key}</td>
								<td class="r mono" style="color:#3fb950">{fmtMoney(val as number)}</td>
							</tr>
						{/each}
						{#if Object.keys(rev).length === 0}
							<tr><td colspan="2" class="muted">Aucun revenu</td></tr>
						{/if}
					</tbody>
					<tfoot>
						<tr class="total-row"><td>Total revenus</td><td class="r mono" style="color:#3fb950">{fmtMoney(totalRev)}</td></tr>
					</tfoot>
				</table>
			</div>

			<div class="rapport-section">
				<h3 class="section-title">Depenses par ligne T2125</h3>
				<table class="tbl">
					<thead><tr><th>Ligne</th><th>Description</th><th class="r">Montant</th></tr></thead>
					<tbody>
						{#each Object.entries(dep) as [key, val]}
							{@const isObj = typeof val === 'object' && val !== null}
							{@const obj = isObj ? (val as Record<string, unknown>) : null}
							<tr>
								<td class="mono muted">{obj?.ligne || key}</td>
								<td>{obj?.description || key}</td>
								<td class="r mono" style="color:#f85149">{fmtMoney((obj?.montant || val) as number)}</td>
							</tr>
						{/each}
						{#if Object.keys(dep).length === 0}
							<tr><td colspan="3" class="muted">Aucune depense</td></tr>
						{/if}
					</tbody>
					<tfoot>
						<tr class="total-row"><td></td><td>Total depenses</td><td class="r mono" style="color:#f85149">{fmtMoney(totalDep)}</td></tr>
					</tfoot>
				</table>
			</div>

			<div class="rapport-section resume-section">
				<h3 class="section-title">Resume</h3>
				<div class="resume-grid">
					<div class="resume-item">
						<span class="resume-label">Total revenus</span>
						<span class="resume-value mono" style="color:#3fb950">{fmtMoney(totalRev)}</span>
					</div>
					<div class="resume-item">
						<span class="resume-label">Total depenses</span>
						<span class="resume-value mono" style="color:#f85149">{fmtMoney(totalDep)}</span>
					</div>
					<div class="resume-item highlight">
						<span class="resume-label">Revenu net entreprise</span>
						<span class="resume-value mono" style="color:{revNet >= 0 ? '#3fb950' : '#f85149'}">{fmtMoney(revNet)}</span>
					</div>
				</div>
			</div>
		{:else}
			<div class="empty">Cliquez "Generer" pour voir le rapport fiscal T2125.</div>
		{/if}

	<!-- ================ TAB: CTI/RTI (entreprise) ================ -->
	{:else if activeTab === 'cti-rti'}
		<div class="rapport-header">
			<div class="rapport-year">
				<label>Annee:</label>
				<input class="input mono" type="number" bind:value={rapportAnnee} min="2020" max="2030" />
				<button class="btn-secondary" onclick={loadCtiRti}>Calculer</button>
			</div>
		</div>
		{#if ctiRti}
			<div class="cti-grid">
				<div class="cti-card">
					<span class="cti-label">Total TPS payee</span>
					<span class="cti-value mono">{fmtMoney(ctiRti.total_tps_paye)}</span>
				</div>
				<div class="cti-card">
					<span class="cti-label">Total TVQ payee</span>
					<span class="cti-value mono">{fmtMoney(ctiRti.total_tvq_paye)}</span>
				</div>
				<div class="cti-card highlight">
					<span class="cti-label">CTI reclamable</span>
					<span class="cti-value mono" style="color:#3fb950">{fmtMoney(ctiRti.total_cti)}</span>
				</div>
				<div class="cti-card highlight">
					<span class="cti-label">RTI reclamable</span>
					<span class="cti-value mono" style="color:#3fb950">{fmtMoney(ctiRti.total_rti)}</span>
				</div>
			</div>
			<div class="cti-footer muted">Base sur {ctiRti.facture_count} facture{ctiRti.facture_count !== 1 ? 's' : ''}</div>
		{:else}
			<div class="empty">Cliquez "Calculer" pour obtenir le sommaire CTI/RTI.</div>
		{/if}

	<!-- ================ TAB: Comptes (entreprise) ================ -->
	{:else if activeTab === 'comptes'}

		<div class="tab-actions">
			<button class="btn-primary" onclick={() => { showAddAccount = true; }}>+ Ajouter</button>
		</div>

		{#if showAddAccount}
			<div class="add-form">
				<div class="form-row">
					<div class="field"><label>Code</label><input class="input mono" bind:value={newAccount.code} placeholder="5010" /></div>
					<div class="field grow"><label>Nom</label><input class="input" bind:value={newAccount.nom} placeholder="Publicite" /></div>
					<div class="field">
						<label>Type</label>
						<select class="input" bind:value={newAccount.type}>
							<option value="revenu">Revenu</option>
							<option value="depense">Depense</option>
							<option value="actif">Actif</option>
							<option value="passif">Passif</option>
						</select>
					</div>
					<div class="field"><label>Ligne T2125</label><input class="input mono" bind:value={newAccount.ligne_t2125} placeholder="8810" /></div>
					<div class="field">
						<label>Deductible</label>
						<select class="input" bind:value={newAccount.deductible}>
							<option value={true}>Oui</option>
							<option value={false}>Non</option>
						</select>
					</div>
					<div class="field-btns">
						<button class="btn-save" onclick={saveAccount} disabled={savingAccount}>✓</button>
						<button class="btn-cancel" onclick={() => { showAddAccount = false; }}>✕</button>
					</div>
				</div>
			</div>
		{/if}

		{#if accounts.length === 0}
			<div class="empty">Aucun compte configure. Cliquez "+ Ajouter" pour creer un plan comptable.</div>
		{:else}
			<table class="tbl">
				<thead>
					<tr>
						<th>Code</th>
						<th>Nom</th>
						<th>Type</th>
						<th>Ligne T2125</th>
						<th>Deductible</th>
					</tr>
				</thead>
				<tbody>
					{#each accounts as a}
						<tr>
							<td class="mono">{a.code}</td>
							<td>{a.nom}</td>
							<td><span class="badge">{a.type}</span></td>
							<td class="mono muted">{a.ligne_t2125 || '-'}</td>
							<td>
								{#if a.deductible}
									<span style="color:#3fb950">Oui</span>
								{:else}
									<span class="muted">Non</span>
								{/if}
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		{/if}

	<!-- ================ TAB: Config ================ -->
	{:else if activeTab === 'config'}
		{#if selectedCompany}
			<div class="config-section">
				{#if configMsg}
					<div class="msg-bar">{configMsg}</div>
				{/if}

				<div class="config-grid">
					<div class="config-field">
						<label>Nom</label>
						<input class="input" bind:value={selectedCompany.nom} />
					</div>

					{#if isEntreprise}
						<div class="config-field">
							<label>NEQ</label>
							<input class="input mono" bind:value={selectedCompany.neq} placeholder="1234567890" />
						</div>
						<div class="config-field">
							<label>Numero TPS</label>
							<input class="input mono" bind:value={selectedCompany.tps_number} placeholder="RT0001" />
						</div>
						<div class="config-field">
							<label>Numero TVQ</label>
							<input class="input mono" bind:value={selectedCompany.tvq_number} placeholder="TQ0001" />
						</div>
						<div class="config-field">
							<label>Inscrit TPS/TVQ</label>
							<div class="toggle-row">
								<button
									class="toggle-btn"
									class:on={selectedCompany.tps_inscrit}
									onclick={() => { selectedCompany!.tps_inscrit = !selectedCompany!.tps_inscrit; }}
								>
									{selectedCompany.tps_inscrit ? 'Oui' : 'Non'}
								</button>
							</div>
						</div>
					{/if}

					<div class="config-field">
						<label>Bureau a domicile (%)</label>
						<div class="slider-row">
							<input
								class="range-input"
								type="range"
								min="0"
								max="100"
								bind:value={selectedCompany.bureau_domicile_pct}
							/>
							<span class="mono slider-val">{selectedCompany.bureau_domicile_pct}%</span>
						</div>
					</div>
				</div>

				<div class="config-actions">
					<button class="btn-primary" onclick={saveConfig} disabled={configSaving}>
						{configSaving ? 'Sauvegarde...' : 'Sauvegarder'}
					</button>
				</div>
			</div>
		{/if}
	{/if}
</div>

<!-- ========== Import Document Modal ========== -->
{#if showDocModal}
	<!-- svelte-ignore a11y_click_events_have_key_events -->
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div class="modal-overlay" onclick={() => { showDocModal = false; }}>
		<!-- svelte-ignore a11y_click_events_have_key_events -->
		<!-- svelte-ignore a11y_no_static_element_interactions -->
		<div class="modal" onclick={(e) => e.stopPropagation()}>
			<div class="modal-header">
				<h3>Import Document (PDF / Photo)</h3>
				<button class="modal-close" onclick={() => { showDocModal = false; }}>✕</button>
			</div>
			<div class="modal-body">
				<div class="field" style="margin-bottom:0.75rem;">
					<label>Profil</label>
					<select class="input" bind:value={selectedCompanyId}>
						{#each companies as c}
							<option value={c.id}>{c.nom}</option>
						{/each}
					</select>
				</div>
				<div class="field">
					<label>Fichier (PDF, JPG, PNG)</label>
					<input type="file" accept=".pdf,.jpg,.jpeg,.png,.webp" class="file-input" onchange={(e) => { const t = e.target as HTMLInputElement; docFile = t.files?.[0] || null; }} />
				</div>
				<p class="doc-hint">Le document sera analyse par AI pour extraire les informations (montant, date, fournisseur, categorie).</p>
			</div>
			<div class="modal-footer">
				<button class="btn-secondary" onclick={() => { showDocModal = false; }}>Annuler</button>
				<button class="btn-primary" onclick={handleDocUpload} disabled={uploadingDoc || !docFile}>
					{uploadingDoc ? 'Analyse...' : 'Importer et analyser'}
				</button>
			</div>
		</div>
	</div>
{/if}

<!-- ========== Import CSV Modal ========== -->
{#if showImportModal}
	<!-- svelte-ignore a11y_click_events_have_key_events -->
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div class="modal-overlay" onclick={() => { showImportModal = false; }}>
		<!-- svelte-ignore a11y_click_events_have_key_events -->
		<!-- svelte-ignore a11y_no_static_element_interactions -->
		<div class="modal" onclick={(e) => e.stopPropagation()}>
			<div class="modal-header">
				<h3>Import CSV bancaire</h3>
				<button class="modal-close" onclick={() => { showImportModal = false; }}>✕</button>
			</div>
			<div class="modal-body">
				<div class="field" style="margin-bottom:0.75rem;">
					<label>Banque (auto-detect si vide)</label>
					<select class="input" bind:value={importBank}>
						<option value="">Auto-detect</option>
						<option value="bmo">BMO</option>
						<option value="desjardins">Desjardins</option>
						<option value="rbc">RBC</option>
						<option value="td">TD</option>
					</select>
				</div>
				<div class="field">
					<label>Fichier CSV</label>
					<input type="file" accept=".csv" class="file-input" onchange={(e) => { const t = e.target as HTMLInputElement; importFile = t.files?.[0] || null; }} />
				</div>
			</div>
			<div class="modal-footer">
				<button class="btn-secondary" onclick={() => { showImportModal = false; }}>Annuler</button>
				<button class="btn-primary" onclick={handleImport} disabled={importing || !importFile}>
					{importing ? 'Import...' : 'Importer'}
				</button>
			</div>
		</div>
	</div>
{/if}

<!-- Click-away listener for profile dropdown -->
{#if showProfileDropdown}
	<!-- svelte-ignore a11y_click_events_have_key_events -->
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div class="dropdown-backdrop" onclick={() => { showProfileDropdown = false; }}></div>
{/if}

<style>
	.page { color: #e0e0e0; }
	.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.75rem; flex-wrap: wrap; gap: 0.5rem; }
	.page-header h2 { margin: 0; font-size: 1.1rem; }
	.header-left { display: flex; align-items: center; gap: 0.75rem; }
	.header-actions { display: flex; align-items: center; gap: 0.5rem; }
	.empty { color: #8b949e; padding: 2rem; text-align: center; }

	/* Profile selector */
	.profile-selector { position: relative; }
	.profile-btn {
		display: flex; align-items: center; gap: 0.4rem;
		background: #161b22; border: 1px solid #30363d; color: #e0e0e0;
		padding: 0.3rem 0.6rem; border-radius: 4px; cursor: pointer; font-size: 0.8rem;
	}
	.profile-btn:hover { border-color: #484f58; }
	.profile-icon { font-size: 0.9rem; }
	.profile-name { font-weight: 500; }
	.profile-arrow { color: #8b949e; font-size: 0.7rem; }
	.profile-dropdown {
		position: absolute; top: 100%; left: 0; margin-top: 4px;
		background: #161b22; border: 1px solid #30363d; border-radius: 6px;
		min-width: 200px; z-index: 50; overflow: hidden;
		box-shadow: 0 8px 24px rgba(0,0,0,0.4);
	}
	.profile-option {
		display: flex; align-items: center; gap: 0.5rem; width: 100%;
		background: none; border: none; color: #e0e0e0; padding: 0.5rem 0.75rem;
		cursor: pointer; font-size: 0.78rem; text-align: left;
	}
	.profile-option:hover { background: #21262d; }
	.profile-option.active { background: #1a2332; }
	.profile-type-label { margin-left: auto; color: #484f58; font-size: 0.65rem; text-transform: uppercase; }
	.dropdown-backdrop { position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 40; }

	/* Buttons */
	.btn-primary { background: #58a6ff; color: #fff; border: none; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-primary:hover { opacity: 0.9; }
	.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }
	.btn-secondary { background: #21262d; color: #8b949e; border: 1px solid #30363d; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-secondary:hover { color: #e0e0e0; border-color: #484f58; }
	.btn-import { background: #238636; color: #fff; border: none; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-import:hover { background: #2ea043; }
	.btn-ai { background: #2a1f33; color: #d2a8ff; border: 1px solid #3d2d52; padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer; }
	.btn-ai:hover { background: #3d2d52; }
	.btn-ai:disabled { opacity: 0.4; cursor: not-allowed; }
	.btn-save { background: none; border: 1px solid #30363d; color: #3fb950; padding: 3px 8px; border-radius: 3px; cursor: pointer; font-size: 0.75rem; }
	.btn-cancel { background: none; border: 1px solid #30363d; color: #f85149; padding: 3px 8px; border-radius: 3px; cursor: pointer; font-size: 0.75rem; }

	.msg-bar { background: #1c2128; border: 1px solid #2d333b; border-radius: 4px; padding: 0.4rem 0.75rem; margin-bottom: 0.75rem; font-size: 0.78rem; color: #3fb950; }

	/* Summary */
	.summary-row { display: flex; gap: 1rem; margin-bottom: 0.75rem; }
	.summary-item { background: #161b22; border: 1px solid #2d333b; border-radius: 6px; padding: 0.5rem 0.75rem; flex: 1; }
	.summary-label { font-size: 0.6rem; color: #484f58; text-transform: uppercase; display: block; }
	.summary-value { font-size: 1rem; font-weight: 600; }

	/* Tabs */
	.tabs { display: flex; border-bottom: 1px solid #2d333b; margin-bottom: 1rem; overflow-x: auto; }
	.tab { background: none; border: none; color: #8b949e; padding: 0.5rem 1rem; font-size: 0.8rem; cursor: pointer; border-bottom: 2px solid transparent; white-space: nowrap; }
	.tab:hover { color: #e0e0e0; }
	.tab.active { color: #e0e0e0; border-bottom-color: #58a6ff; }

	.tab-actions { display: flex; gap: 0.5rem; margin-bottom: 0.75rem; }

	/* Add form */
	.add-form { background: #161b22; border: 1px solid #30363d; border-radius: 6px; padding: 0.6rem 0.75rem; margin-bottom: 0.75rem; }
	.form-row { display: flex; gap: 0.5rem; align-items: flex-end; flex-wrap: wrap; }
	.field { display: flex; flex-direction: column; gap: 2px; }
	.field label { font-size: 0.6rem; color: #484f58; text-transform: uppercase; }
	.field.grow { flex: 1; }
	.field-btns { display: flex; gap: 0.3rem; align-items: center; padding-bottom: 2px; }

	/* Table */
	.tbl { width: 100%; border-collapse: collapse; font-size: 0.78rem; }
	.tbl th { text-align: left; padding: 0.5rem 0.6rem; color: #484f58; font-weight: 600; font-size: 0.65rem; text-transform: uppercase; border-bottom: 1px solid #2d333b; }
	.tbl td { padding: 0.5rem 0.6rem; border-bottom: 1px solid #1c2128; }
	.tbl tr:hover { background: #1c2128; }
	.tbl tfoot td { border-top: 1px solid #2d333b; border-bottom: none; padding-top: 0.6rem; }
	.total-row td { font-weight: 600; }
	.w-act { width: 70px; }
	.r { text-align: right; }
	.mono { font-family: 'JetBrains Mono', monospace; font-size: 0.75rem; }
	.muted { color: #8b949e; }
	.badge { background: #21262d; color: #8b949e; padding: 2px 6px; border-radius: 3px; font-size: 0.7rem; }
	.desc-cell { max-width: 280px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

	/* Category badge */
	.cat-badge {
		display: inline-block;
		background: transparent;
		border: 1px solid;
		padding: 1px 6px;
		border-radius: 3px;
		font-size: 0.68rem;
		white-space: nowrap;
	}

	/* Confidence */
	.conf-dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; vertical-align: middle; margin-right: 3px; }
	.conf-label { font-size: 0.68rem; }
	.conf-bar-wrap { display: inline-block; width: 40px; height: 4px; background: #21262d; border-radius: 2px; vertical-align: middle; margin-right: 4px; overflow: hidden; }
	.conf-bar { height: 100%; border-radius: 2px; }

	/* Status badge */
	.status-badge { display: inline-block; padding: 1px 6px; border-radius: 3px; font-size: 0.68rem; }

	/* Action buttons */
	.act-cell { white-space: nowrap; }
	.act-btn { background: none; border: 1px solid #30363d; color: #8b949e; padding: 2px 5px; border-radius: 3px; cursor: pointer; font-size: 0.7rem; margin-left: 2px; }
	.act-btn.delete { color: #f85149; }
	.act-btn.ai { color: #d2a8ff; border-color: #3d2d52; }
	.act-btn:hover { border-color: #484f58; }
	.act-btn:disabled { opacity: 0.3; cursor: not-allowed; }

	.input {
		background: #0d1117; border: 1px solid #30363d; color: #e0e0e0;
		padding: 0.3rem 0.5rem; border-radius: 3px; font-size: 0.78rem;
	}
	.input:focus { border-color: #58a6ff; outline: none; }
	.input.mono { font-family: 'JetBrains Mono', monospace; }
	.file-input { font-size: 0.78rem; color: #8b949e; }

	/* Rapport */
	.rapport-header { display: flex; gap: 0.75rem; margin-bottom: 1rem; }
	.rapport-year { display: flex; align-items: center; gap: 0.5rem; }
	.rapport-year label { font-size: 0.78rem; color: #8b949e; }
	.rapport-year .input { width: 80px; }
	.rapport-section { margin-bottom: 1.25rem; }
	.section-title { font-size: 0.78rem; color: #58a6ff; margin: 0 0 0.5rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.03em; }

	/* Resume */
	.resume-section { margin-top: 1rem; }
	.resume-grid { display: flex; gap: 1rem; }
	.resume-item { background: #161b22; border: 1px solid #2d333b; border-radius: 6px; padding: 0.6rem 0.75rem; flex: 1; }
	.resume-item.highlight { border-color: #30363d; background: #1c2128; }
	.resume-label { font-size: 0.6rem; color: #484f58; text-transform: uppercase; display: block; margin-bottom: 4px; }
	.resume-value { font-size: 1.1rem; font-weight: 600; }

	/* CTI/RTI */
	.cti-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 1rem; margin-bottom: 0.75rem; }
	.cti-card { background: #161b22; border: 1px solid #2d333b; border-radius: 6px; padding: 0.75rem; }
	.cti-card.highlight { border-color: #1a2a1f; }
	.cti-label { font-size: 0.65rem; color: #484f58; text-transform: uppercase; display: block; margin-bottom: 6px; }
	.cti-value { font-size: 1.1rem; font-weight: 600; color: #e0e0e0; }
	.cti-footer { font-size: 0.72rem; text-align: center; padding: 0.5rem 0; }

	/* Config */
	.config-section { max-width: 500px; }
	.config-grid { display: flex; flex-direction: column; gap: 0.75rem; }
	.config-field { display: flex; flex-direction: column; gap: 4px; }
	.config-field label { font-size: 0.65rem; color: #484f58; text-transform: uppercase; }
	.config-actions { margin-top: 1rem; }
	.toggle-row { display: flex; align-items: center; }
	.toggle-btn {
		background: #21262d; border: 1px solid #30363d; color: #8b949e;
		padding: 0.3rem 0.75rem; border-radius: 4px; cursor: pointer; font-size: 0.78rem;
	}
	.toggle-btn.on { background: #1a2a1f; color: #3fb950; border-color: #238636; }
	.slider-row { display: flex; align-items: center; gap: 0.75rem; }
	.range-input { flex: 1; accent-color: #58a6ff; }
	.slider-val { min-width: 36px; text-align: right; color: #58a6ff; }

	/* Modal */
	.modal-overlay { position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.6); display: flex; align-items: center; justify-content: center; z-index: 100; }
	.modal { background: #161b22; border: 1px solid #30363d; border-radius: 8px; width: 440px; max-width: 90vw; }
	.modal-header { display: flex; justify-content: space-between; align-items: center; padding: 0.75rem 1rem; border-bottom: 1px solid #2d333b; }
	.modal-header h3 { margin: 0; font-size: 0.9rem; }
	.modal-close { background: none; border: none; color: #8b949e; cursor: pointer; font-size: 1rem; }
	.modal-body { padding: 1rem; }
	.modal-footer { display: flex; justify-content: flex-end; gap: 0.5rem; padding: 0.75rem 1rem; border-top: 1px solid #2d333b; }
	.doc-hint { font-size: 0.7rem; color: #484f58; margin: 0.5rem 0 0; line-height: 1.4; }
</style>
