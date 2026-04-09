<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { getMachine, getJobs, testMachineSsh, scanMachine } from '$lib/api/auto';
	import { StatusBadge, JobCard } from '$components/auto';
	import type { Machine, Job } from '$types/auto';

	let machine = $state<Machine | null>(null);
	let machineJobs = $state<Job[]>([]);
	let loading = $state(true);
	let error = $state<string | null>(null);
	let sshTesting = $state(false);
	let sshResult = $state<string | null>(null);
	let scanning = $state(false);

	let machineId = $derived(Number($page.params.id));

	onMount(async () => {
		try {
			const [machRes, jobsRes] = await Promise.all([
				getMachine(machineId),
				getJobs({ machine_id: machineId })
			]);
			machine = machRes.data;
			machineJobs = jobsRes.data;
		} catch (err: unknown) {
			error = (err as { detail?: string })?.detail || 'Failed to load machine';
		} finally {
			loading = false;
		}
	});

	async function handleTestSsh() {
		sshTesting = true;
		sshResult = null;
		try {
			const res = await testMachineSsh(machineId);
			sshResult = res.data.success ? 'SSH connection successful' : res.data.message;
		} catch (err: unknown) {
			sshResult = (err as { detail?: string })?.detail || 'SSH test failed';
		} finally {
			sshTesting = false;
		}
	}

	async function handleScan() {
		scanning = true;
		try {
			const res = await scanMachine(machineId);
			// Reload jobs after scan
			const jobsRes = await getJobs({ machine_id: machineId });
			machineJobs = jobsRes.data;
		} catch (err: unknown) {
			console.error('Scan failed:', err);
		} finally {
			scanning = false;
		}
	}

	// Group jobs by type
	let jobsByType = $derived(() => {
		const groups: Record<string, Job[]> = {};
		for (const job of machineJobs) {
			const type = job.job_type || 'other';
			if (!groups[type]) groups[type] = [];
			groups[type].push(job);
		}
		return groups;
	});

	function formatDate(dateStr: string | null): string {
		if (!dateStr) return 'Never';
		return new Date(dateStr).toLocaleString('fr-CA');
	}
</script>

<svelte:head>
	<title>{machine?.name || 'Machine'} - Automation Hub</title>
</svelte:head>

<div class="min-h-screen bg-[var(--color-bg)]">
	<header class="sticky top-0 z-10 border-b border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)]">
		<div class="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3">
			<a href="/auto/machines" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)]">
				<svg class="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
				</svg>
			</a>
			<h1 class="text-lg font-semibold text-[var(--color-text)]">{machine?.name || 'Loading...'}</h1>
		</div>
	</header>

	<main class="mx-auto max-w-7xl px-4 py-6">
		{#if loading}
			<div class="flex items-center justify-center py-12">
				<div class="h-8 w-8 animate-spin rounded-full border-4 border-[var(--color-primary)] border-t-transparent"></div>
			</div>
		{:else if error}
			<div class="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>
		{:else if machine}
			<!-- Machine Info -->
			<div class="mb-6 rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-5">
				<div class="flex items-start justify-between">
					<div>
						<h2 class="text-xl font-bold text-[var(--color-text)]">{machine.name}</h2>
						<p class="mt-1 text-[var(--color-text-muted)]">{machine.ssh_user}@{machine.hostname}:{machine.ssh_port}</p>
						{#if machine.os_info}
							<p class="mt-1 text-sm text-[var(--color-text-muted)]">{machine.os_info}</p>
						{/if}
						<p class="mt-2 text-xs text-[var(--color-text-muted)]">Last seen: {formatDate(machine.last_seen_at)}</p>
					</div>
					<StatusBadge status={machine.status} size="md" />
				</div>

				<div class="mt-4 flex gap-3">
					<button
						onclick={handleTestSsh}
						disabled={sshTesting}
						class="rounded-lg bg-[var(--color-primary)] px-4 py-2 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
					>
						{sshTesting ? 'Testing...' : 'Test SSH'}
					</button>
					<button
						onclick={handleScan}
						disabled={scanning}
						class="rounded-lg border border-[var(--color-border,#e5e7eb)] px-4 py-2 text-sm font-medium text-[var(--color-text)] transition hover:bg-[var(--color-bg)] disabled:opacity-50"
					>
						{scanning ? 'Scanning...' : 'Scan Jobs'}
					</button>
				</div>

				{#if sshResult}
					<p class="mt-3 rounded-lg bg-gray-50 px-3 py-2 text-sm text-[var(--color-text-muted)]">{sshResult}</p>
				{/if}
			</div>

			<!-- Jobs grouped by type -->
			{#each Object.entries(jobsByType()) as [type, typeJobs]}
				<section class="mb-6">
					<h3 class="mb-3 text-sm font-semibold uppercase text-[var(--color-text-muted)]">
						{type.replace('_', ' ')} ({typeJobs.length})
					</h3>
					<div class="space-y-3">
						{#each typeJobs as job}
							<JobCard {job} />
						{/each}
					</div>
				</section>
			{/each}

			{#if machineJobs.length === 0}
				<p class="py-8 text-center text-[var(--color-text-muted)]">No jobs found on this machine.</p>
			{/if}
		{/if}
	</main>
</div>
