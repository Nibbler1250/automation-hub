<script lang="ts">
	import { onMount } from 'svelte';
	import { alertRules, alertHistory } from '$stores/auto';
	import { StatusBadge } from '$components/auto';
	import { updateAlertRule, acknowledgeAlertItem } from '$lib/api/auto';

	let rules = $derived($alertRules);
	let history = $derived($alertHistory);
	let actionLoading = $state(false);

	onMount(() => {
		alertRules.load();
		alertHistory.load();
	});

	async function handleToggleRule(id: number, currentlyActive: boolean) {
		actionLoading = true;
		try {
			await updateAlertRule(id, { is_active: !currentlyActive });
			await alertRules.load();
		} catch {
			// ignore
		} finally {
			actionLoading = false;
		}
	}

	async function handleAcknowledge(id: number) {
		try {
			await acknowledgeAlertItem(id);
			await alertHistory.load();
		} catch {
			// ignore
		}
	}

	function formatDate(dateStr: string): string {
		return new Date(dateStr).toLocaleString('fr-CA');
	}

	let severityColor = (severity: string) => {
		switch (severity) {
			case 'critical': return 'bg-red-100 text-red-800';
			case 'error': return 'bg-red-50 text-red-700';
			case 'warning': return 'bg-yellow-100 text-yellow-800';
			case 'info': return 'bg-blue-100 text-blue-700';
			default: return 'bg-gray-100 text-gray-600';
		}
	};
</script>

<svelte:head>
	<title>Alerts - Automation Hub</title>
</svelte:head>

<div class="min-h-screen bg-[var(--color-bg)]">
	<header class="sticky top-0 z-10 border-b border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)]">
		<div class="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3">
			<a href="/auto" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)]">
				<svg class="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
				</svg>
			</a>
			<h1 class="text-lg font-semibold text-[var(--color-text)]">Alerts</h1>
		</div>
	</header>

	<main class="mx-auto max-w-7xl px-4 py-6">
		<!-- Alert Rules -->
		<section class="mb-8">
			<h2 class="mb-3 text-sm font-semibold uppercase text-[var(--color-text-muted)]">Active Rules</h2>
			{#if rules.loading}
				<div class="flex items-center justify-center py-8">
					<div class="h-6 w-6 animate-spin rounded-full border-3 border-[var(--color-primary)] border-t-transparent"></div>
				</div>
			{:else if rules.data && rules.data.length > 0}
				<div class="space-y-3">
					{#each rules.data as rule}
						<div class="flex items-center justify-between rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 shadow-sm">
							<div>
								<h3 class="font-semibold text-[var(--color-text)]">{rule.name}</h3>
								<p class="text-sm text-[var(--color-text-muted)]">
									{rule.condition}
									{#if rule.threshold_value}
										(threshold: {rule.threshold_value})
									{/if}
								</p>
								<div class="mt-1 flex gap-2 text-xs text-[var(--color-text-muted)]">
									{#if rule.notify_ntfy}<span class="rounded bg-blue-50 px-1.5 py-0.5">ntfy</span>{/if}
									{#if rule.notify_telegram}<span class="rounded bg-blue-50 px-1.5 py-0.5">telegram</span>{/if}
									{#if rule.notify_github}<span class="rounded bg-blue-50 px-1.5 py-0.5">github</span>{/if}
									{#if rule.notify_mqtt}<span class="rounded bg-blue-50 px-1.5 py-0.5">mqtt</span>{/if}
									<span>cooldown: {rule.cooldown_minutes}m</span>
								</div>
							</div>
							<div class="flex items-center gap-3">
								<StatusBadge status={rule.is_active ? 'active' : 'inactive'} />
								<button
									onclick={() => handleToggleRule(rule.id, rule.is_active)}
									disabled={actionLoading}
									class="rounded-lg border border-[var(--color-border,#e5e7eb)] px-3 py-1.5 text-xs font-medium transition hover:bg-[var(--color-bg)] disabled:opacity-50"
									class:text-red-500={rule.is_active}
									class:text-green-600={!rule.is_active}
								>
									{rule.is_active ? 'Disable' : 'Enable'}
								</button>
							</div>
						</div>
					{/each}
				</div>
			{:else}
				<p class="rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] py-6 text-center text-[var(--color-text-muted)]">
					No alert rules configured.
				</p>
			{/if}
		</section>

		<!-- Alert History -->
		<section>
			<h2 class="mb-3 text-sm font-semibold uppercase text-[var(--color-text-muted)]">Alert History</h2>
			{#if history.loading}
				<div class="flex items-center justify-center py-8">
					<div class="h-6 w-6 animate-spin rounded-full border-3 border-[var(--color-primary)] border-t-transparent"></div>
				</div>
			{:else if history.data && history.data.length > 0}
				<div class="space-y-2">
					{#each history.data as alert}
						<div
							class="flex items-center justify-between rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] px-4 py-3"
							class:opacity-60={alert.acknowledged}
						>
							<div class="flex items-center gap-3">
								<span class="rounded px-2 py-0.5 text-xs font-medium {severityColor(alert.severity)}">
									{alert.severity}
								</span>
								<div>
									<p class="text-sm text-[var(--color-text)]">{alert.message}</p>
									<p class="text-xs text-[var(--color-text-muted)]">{formatDate(alert.created_at)}</p>
								</div>
							</div>
							{#if !alert.acknowledged}
								<button
									onclick={() => handleAcknowledge(alert.id)}
									class="rounded-lg bg-[var(--color-primary)] px-3 py-1.5 text-xs font-medium text-white transition hover:opacity-90"
								>
									Acknowledge
								</button>
							{:else}
								<span class="text-xs text-[var(--color-text-muted)]">Acknowledged</span>
							{/if}
						</div>
					{/each}
				</div>
			{:else}
				<p class="rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] py-6 text-center text-[var(--color-text-muted)]">
					No alert history.
				</p>
			{/if}
		</section>
	</main>
</div>
