<script lang="ts">
	import { onMount } from 'svelte';
	import { machines } from '$stores/auto';
	import { MachineCard } from '$components/auto';

	let data = $derived($machines);

	onMount(() => {
		machines.load();
	});
</script>

<svelte:head>
	<title>Machines - Automation Hub</title>
</svelte:head>

<div class="min-h-screen bg-[var(--color-bg)]">
	<header class="sticky top-0 z-10 border-b border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)]">
		<div class="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3">
			<a href="/auto" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)]">
				<svg class="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
				</svg>
			</a>
			<h1 class="text-lg font-semibold text-[var(--color-text)]">Machines</h1>
		</div>
	</header>

	<main class="mx-auto max-w-7xl px-4 py-6">
		{#if data.loading}
			<div class="flex items-center justify-center py-12">
				<div class="h-8 w-8 animate-spin rounded-full border-4 border-[var(--color-primary)] border-t-transparent"></div>
			</div>
		{:else if data.error}
			<div class="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{data.error}</div>
		{:else if data.data && data.data.length > 0}
			<div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
				{#each data.data as machine}
					<MachineCard {machine} />
				{/each}
			</div>
		{:else}
			<div class="rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-8 text-center text-[var(--color-text-muted)]">
				No machines configured.
			</div>
		{/if}
	</main>
</div>
