<script lang="ts">
	import { api } from '$lib/api/client';
	import { onMount } from 'svelte';

	interface Subscription {
		id: number;
		name: string;
		provider: string | null;
		category: string;
		amount: number;
		currency: string;
		billing_cycle: string;
		status: string;
		start_date: string | null;
		next_renewal: string | null;
		cancel_url: string | null;
		notes: string | null;
		notify_before_days: number | null;
		auto_renew: boolean;
	}

	interface Stats {
		total_count: number;
		active_count: number;
		monthly_cost: number;
		yearly_cost: number;
		by_category: Record<string, number>;
	}

	let subs: Subscription[] = $state([]);
	let stats: Stats | null = $state(null);
	let loading = $state(true);
	let error = $state('');

	// Filters
	let statusFilter = $state('');
	let categoryFilter = $state('');

	// Modal
	let showModal = $state(false);
	let editingSub: Subscription | null = $state(null);
	let form = $state({
		name: '', provider: '', category: 'saas', amount: 0,
		currency: 'CAD', billing_cycle: 'monthly', status: 'active',
		start_date: '', next_renewal: '', cancel_url: '', notes: '',
		notify_before_days: 7, auto_renew: true,
	});

	const categories = [
		{ value: 'saas', label: 'SaaS / Logiciel' },
		{ value: 'cloud', label: 'Cloud / Hosting' },
		{ value: 'media', label: 'Media / Streaming' },
		{ value: 'telecom', label: 'Telecom / Internet' },
		{ value: 'insurance', label: 'Assurance' },
		{ value: 'finance', label: 'Finance / Banque' },
		{ value: 'education', label: 'Education' },
		{ value: 'health', label: 'Sante' },
		{ value: 'other', label: 'Autre' },
	];

	const categoryIcons: Record<string, string> = {
		saas: '💻', cloud: '☁️', media: '🎬', telecom: '📡',
		insurance: '🛡️', finance: '🏦', education: '📚',
		health: '🏥', other: '📦',
	};

	const statusColors: Record<string, string> = {
		active: '#3fb950', trial: '#d29922', paused: '#8b949e', cancelled: '#f85149',
	};

	async function loadData() {
		loading = true;
		error = '';
		try {
			const params = new URLSearchParams();
			if (statusFilter) params.set('status', statusFilter);
			if (categoryFilter) params.set('category', categoryFilter);
			const qs = params.toString() ? `?${params}` : '';

			const [subsRes, statsRes] = await Promise.all([
				api.get<Subscription[]>(`/api/v1/auto/subscriptions${qs}`),
				api.get<Stats>('/api/v1/auto/subscriptions/stats'),
			]);
			subs = subsRes.data;
			stats = statsRes.data;
		} catch (e: any) {
			error = e?.detail || 'Erreur de chargement';
		} finally {
			loading = false;
		}
	}

	function openCreate() {
		editingSub = null;
		form = {
			name: '', provider: '', category: 'saas', amount: 0,
			currency: 'CAD', billing_cycle: 'monthly', status: 'active',
			start_date: '', next_renewal: '', cancel_url: '', notes: '',
			notify_before_days: 7, auto_renew: true,
		};
		showModal = true;
	}

	function openEdit(sub: Subscription) {
		editingSub = sub;
		form = {
			name: sub.name,
			provider: sub.provider || '',
			category: sub.category,
			amount: sub.amount,
			currency: sub.currency,
			billing_cycle: sub.billing_cycle,
			status: sub.status,
			start_date: sub.start_date || '',
			next_renewal: sub.next_renewal || '',
			cancel_url: sub.cancel_url || '',
			notes: sub.notes || '',
			notify_before_days: sub.notify_before_days ?? 7,
			auto_renew: sub.auto_renew,
		};
		showModal = true;
	}

	async function save() {
		try {
			const payload = { ...form, amount: Number(form.amount) };
			if (!payload.start_date) delete (payload as any).start_date;
			if (!payload.next_renewal) delete (payload as any).next_renewal;
			if (!payload.cancel_url) delete (payload as any).cancel_url;
			if (!payload.notes) delete (payload as any).notes;

			if (editingSub) {
				await api.patch(`/api/v1/auto/subscriptions/${editingSub.id}`, payload);
			} else {
				await api.post('/api/v1/auto/subscriptions', payload);
			}
			showModal = false;
			await loadData();
		} catch (e: any) {
			error = e?.detail || 'Erreur de sauvegarde';
		}
	}

	async function deleteSub(id: number) {
		if (!confirm('Supprimer cet abonnement ?')) return;
		try {
			await api.delete(`/api/v1/auto/subscriptions/${id}`);
			await loadData();
		} catch (e: any) {
			error = e?.detail || 'Erreur de suppression';
		}
	}

	function monthlyEquiv(sub: Subscription): number {
		const a = sub.amount;
		if (sub.billing_cycle === 'yearly') return +(a / 12).toFixed(2);
		if (sub.billing_cycle === 'quarterly') return +(a / 3).toFixed(2);
		if (sub.billing_cycle === 'weekly') return +(a * 4.33).toFixed(2);
		return a;
	}

	onMount(loadData);
</script>

<div class="page">
	<div class="page-header">
		<h1>Abonnements</h1>
		<button class="btn-primary" onclick={openCreate}>+ Ajouter</button>
	</div>

	{#if error}
		<div class="error-msg">{error}</div>
	{/if}

	{#if loading}
		<p class="loading">Chargement...</p>
	{:else}
		<!-- Stats Cards -->
		{#if stats}
			<div class="stats-row">
				<div class="stat-card">
					<div class="stat-value">{stats.monthly_cost.toFixed(2)}$</div>
					<div class="stat-label">Cout mensuel</div>
				</div>
				<div class="stat-card">
					<div class="stat-value">{stats.yearly_cost.toFixed(2)}$</div>
					<div class="stat-label">Cout annuel</div>
				</div>
				<div class="stat-card">
					<div class="stat-value">{stats.active_count}</div>
					<div class="stat-label">Actifs</div>
				</div>
				<div class="stat-card">
					<div class="stat-value">{stats.total_count}</div>
					<div class="stat-label">Total</div>
				</div>
			</div>

			<!-- Category Breakdown -->
			{#if Object.keys(stats.by_category).length > 0}
				<div class="category-breakdown">
					{#each Object.entries(stats.by_category).sort((a, b) => b[1] - a[1]) as [cat, cost]}
						<div class="cat-item">
							<span class="cat-icon">{categoryIcons[cat] || '📦'}</span>
							<span class="cat-name">{categories.find(c => c.value === cat)?.label || cat}</span>
							<span class="cat-cost">{cost.toFixed(2)}$/mois</span>
						</div>
					{/each}
				</div>
			{/if}
		{/if}

		<!-- Filters -->
		<div class="filters">
			<select bind:value={statusFilter} onchange={loadData}>
				<option value="">Tous les statuts</option>
				<option value="active">Actif</option>
				<option value="trial">Essai</option>
				<option value="paused">Pause</option>
				<option value="cancelled">Annule</option>
			</select>
			<select bind:value={categoryFilter} onchange={loadData}>
				<option value="">Toutes les categories</option>
				{#each categories as cat}
					<option value={cat.value}>{cat.label}</option>
				{/each}
			</select>
		</div>

		<!-- Subscription List -->
		<div class="sub-list">
			{#each subs as sub}
				<div class="sub-row">
					<div class="sub-icon">{categoryIcons[sub.category] || '📦'}</div>
					<div class="sub-info">
						<div class="sub-name">{sub.name}</div>
						{#if sub.provider}
							<div class="sub-provider">{sub.provider}</div>
						{/if}
					</div>
					<div class="sub-amount">
						<div class="amount-main">{sub.amount.toFixed(2)}$ <span class="cycle">/{sub.billing_cycle === 'monthly' ? 'mois' : sub.billing_cycle === 'yearly' ? 'an' : sub.billing_cycle}</span></div>
						{#if sub.billing_cycle !== 'monthly'}
							<div class="amount-equiv">≈ {monthlyEquiv(sub).toFixed(2)}$/mois</div>
						{/if}
					</div>
					<div class="sub-status" style="color: {statusColors[sub.status] || '#8b949e'}">
						{sub.status}
					</div>
					<div class="sub-renewal">
						{#if sub.next_renewal}
							<span class="renewal-date">{sub.next_renewal}</span>
						{/if}
					</div>
					<div class="sub-actions">
						<button class="btn-sm" onclick={() => openEdit(sub)}>Modifier</button>
						<button class="btn-sm btn-danger" onclick={() => deleteSub(sub.id)}>×</button>
					</div>
				</div>
			{:else}
				<p class="empty">Aucun abonnement</p>
			{/each}
		</div>
	{/if}
</div>

<!-- Modal -->
{#if showModal}
	<div class="modal-overlay" onclick={() => showModal = false} role="presentation">
		<div class="modal" onclick={(e) => e.stopPropagation()} role="dialog">
			<h2>{editingSub ? 'Modifier' : 'Nouvel abonnement'}</h2>
			<form onsubmit={(e) => { e.preventDefault(); save(); }}>
				<div class="form-grid">
					<div class="form-group">
						<label for="name">Nom</label>
						<input id="name" bind:value={form.name} required placeholder="Netflix, AWS..." />
					</div>
					<div class="form-group">
						<label for="provider">Fournisseur</label>
						<input id="provider" bind:value={form.provider} placeholder="Optionnel" />
					</div>
					<div class="form-group">
						<label for="category">Categorie</label>
						<select id="category" bind:value={form.category}>
							{#each categories as cat}
								<option value={cat.value}>{cat.label}</option>
							{/each}
						</select>
					</div>
					<div class="form-group">
						<label for="amount">Montant</label>
						<input id="amount" type="number" step="0.01" bind:value={form.amount} required />
					</div>
					<div class="form-group">
						<label for="currency">Devise</label>
						<select id="currency" bind:value={form.currency}>
							<option value="CAD">CAD</option>
							<option value="USD">USD</option>
							<option value="EUR">EUR</option>
						</select>
					</div>
					<div class="form-group">
						<label for="cycle">Cycle</label>
						<select id="cycle" bind:value={form.billing_cycle}>
							<option value="monthly">Mensuel</option>
							<option value="yearly">Annuel</option>
							<option value="quarterly">Trimestriel</option>
							<option value="weekly">Hebdomadaire</option>
						</select>
					</div>
					<div class="form-group">
						<label for="status">Statut</label>
						<select id="status" bind:value={form.status}>
							<option value="active">Actif</option>
							<option value="trial">Essai</option>
							<option value="paused">Pause</option>
							<option value="cancelled">Annule</option>
						</select>
					</div>
					<div class="form-group">
						<label for="start_date">Date debut</label>
						<input id="start_date" type="date" bind:value={form.start_date} />
					</div>
					<div class="form-group">
						<label for="next_renewal">Prochain renouvellement</label>
						<input id="next_renewal" type="date" bind:value={form.next_renewal} />
					</div>
					<div class="form-group">
						<label for="cancel_url">URL d'annulation</label>
						<input id="cancel_url" bind:value={form.cancel_url} placeholder="https://..." />
					</div>
					<div class="form-group full-width">
						<label for="notes">Notes</label>
						<textarea id="notes" bind:value={form.notes} rows="2"></textarea>
					</div>
				</div>
				<div class="modal-actions">
					<button type="button" class="btn-secondary" onclick={() => showModal = false}>Annuler</button>
					<button type="submit" class="btn-primary">{editingSub ? 'Sauvegarder' : 'Creer'}</button>
				</div>
			</form>
		</div>
	</div>
{/if}

<style>
	.page { max-width: 1000px; }
	.page-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }
	.page-header h1 { font-size: 20px; font-weight: 600; color: #e0e0e0; margin: 0; }

	.error-msg { background: #3d1f1f; color: #f85149; padding: 8px 12px; border-radius: 6px; margin-bottom: 12px; font-size: 13px; }
	.loading { color: #8b949e; font-size: 13px; }

	.stats-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }
	.stat-card { background: #161b22; border: 1px solid #2d333b; border-radius: 8px; padding: 14px; text-align: center; }
	.stat-value { font-size: 22px; font-weight: 700; color: #58a6ff; }
	.stat-label { font-size: 11px; color: #8b949e; margin-top: 4px; }

	.category-breakdown { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
	.cat-item { display: flex; align-items: center; gap: 6px; background: #161b22; border: 1px solid #2d333b; border-radius: 6px; padding: 6px 10px; font-size: 12px; }
	.cat-icon { font-size: 14px; }
	.cat-name { color: #8b949e; }
	.cat-cost { color: #e0e0e0; font-weight: 600; }

	.filters { display: flex; gap: 8px; margin-bottom: 12px; }
	.filters select { background: #161b22; border: 1px solid #2d333b; color: #e0e0e0; padding: 6px 10px; border-radius: 6px; font-size: 12px; }

	.sub-list { display: flex; flex-direction: column; gap: 2px; }
	.sub-row { display: flex; align-items: center; gap: 12px; background: #161b22; border: 1px solid #2d333b; border-radius: 6px; padding: 10px 14px; }
	.sub-icon { font-size: 20px; flex-shrink: 0; }
	.sub-info { flex: 1; min-width: 0; }
	.sub-name { font-size: 13px; font-weight: 600; color: #e0e0e0; }
	.sub-provider { font-size: 11px; color: #8b949e; }
	.sub-amount { text-align: right; min-width: 120px; }
	.amount-main { font-size: 13px; font-weight: 600; color: #e0e0e0; }
	.cycle { font-weight: 400; color: #8b949e; font-size: 11px; }
	.amount-equiv { font-size: 10px; color: #8b949e; }
	.sub-status { font-size: 11px; font-weight: 600; text-transform: uppercase; min-width: 60px; text-align: center; }
	.sub-renewal { font-size: 11px; color: #8b949e; min-width: 80px; }
	.sub-actions { display: flex; gap: 4px; flex-shrink: 0; }
	.empty { color: #484f58; font-size: 13px; text-align: center; padding: 40px 0; }

	.btn-primary { background: #238636; color: #fff; border: none; padding: 6px 14px; border-radius: 6px; cursor: pointer; font-size: 13px; font-weight: 600; }
	.btn-primary:hover { background: #2ea043; }
	.btn-secondary { background: #21262d; color: #e0e0e0; border: 1px solid #2d333b; padding: 6px 14px; border-radius: 6px; cursor: pointer; font-size: 13px; }
	.btn-sm { background: #21262d; color: #8b949e; border: 1px solid #2d333b; padding: 4px 8px; border-radius: 4px; cursor: pointer; font-size: 11px; }
	.btn-sm:hover { color: #e0e0e0; }
	.btn-danger { color: #f85149; }
	.btn-danger:hover { background: #3d1f1f; }

	.modal-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.6); display: flex; align-items: center; justify-content: center; z-index: 100; }
	.modal { background: #161b22; border: 1px solid #2d333b; border-radius: 10px; padding: 20px; width: 560px; max-width: 95vw; max-height: 85vh; overflow-y: auto; }
	.modal h2 { font-size: 16px; color: #e0e0e0; margin: 0 0 16px; }

	.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
	.form-group { display: flex; flex-direction: column; gap: 4px; }
	.form-group.full-width { grid-column: 1 / -1; }
	.form-group label { font-size: 11px; color: #8b949e; font-weight: 600; }
	.form-group input, .form-group select, .form-group textarea {
		background: #0d1117; border: 1px solid #2d333b; color: #e0e0e0; padding: 6px 10px; border-radius: 6px; font-size: 13px;
	}
	.form-group textarea { resize: vertical; font-family: inherit; }

	.modal-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; }

	@media (max-width: 768px) {
		.stats-row { grid-template-columns: repeat(2, 1fr); }
		.sub-row { flex-wrap: wrap; }
		.form-grid { grid-template-columns: 1fr; }
	}
</style>
