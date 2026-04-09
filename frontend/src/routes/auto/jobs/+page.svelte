<script lang="ts">
	import { onMount } from 'svelte';
	import { getJobs, getMachines } from '$lib/api/auto';
	import { StatusBadge } from '$components/auto';
	import type { Job, Machine } from '$types/auto';

	let allJobs = $state<Job[]>([]);
	let machinesMap = $state<Record<number, Machine>>({});
	let loading = $state(true);
	let error = $state<string | null>(null);

	// Filters
	let filterMachine = $state<string>('');
	let filterType = $state<string>('');
	let filterStatus = $state<string>('');

	let filteredJobs = $derived(
		allJobs.filter((job) => {
			if (filterMachine && String(job.machine_id) !== filterMachine) return false;
			if (filterType && job.job_type !== filterType) return false;
			if (filterStatus && job.status !== filterStatus) return false;
			return true;
		})
	);

	let uniqueTypes = $derived([...new Set(allJobs.map((j) => j.job_type))]);
	let uniqueStatuses = $derived([...new Set(allJobs.map((j) => j.status))]);

	onMount(async () => {
		try {
			const [jobsRes, machinesRes] = await Promise.all([getJobs(), getMachines()]);
			allJobs = jobsRes.data;
			const map: Record<number, Machine> = {};
			for (const m of machinesRes.data) {
				map[m.id] = m;
			}
			machinesMap = map;
		} catch (err: unknown) {
			error = (err as { detail?: string })?.detail || 'Failed to load jobs';
		} finally {
			loading = false;
		}
	});

	function timeAgo(dateStr: string | null): string {
		if (!dateStr) return 'Never';
		const diff = Date.now() - new Date(dateStr).getTime();
		const mins = Math.floor(diff / 60000);
		if (mins < 1) return 'Just now';
		if (mins < 60) return `${mins}m ago`;
		const hours = Math.floor(mins / 60);
		if (hours < 24) return `${hours}h ago`;
		return `${Math.floor(hours / 24)}d ago`;
	}
</script>

<svelte:head>
	<title>Jobs - Automation Hub</title>
</svelte:head>

<div class="min-h-screen bg-[var(--color-bg)]">
	<header class="sticky top-0 z-10 border-b border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)]">
		<div class="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3">
			<a href="/auto" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)]">
				<svg class="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
				</svg>
			</a>
			<h1 class="text-lg font-semibold text-[var(--color-text)]">Jobs</h1>
			<span class="text-sm text-[var(--color-text-muted)]">({filteredJobs.length})</span>
		</div>
	</header>

	<main class="mx-auto max-w-7xl px-4 py-6">
		{#if loading}
			<div class="flex items-center justify-center py-12">
				<div class="h-8 w-8 animate-spin rounded-full border-4 border-[var(--color-primary)] border-t-transparent"></div>
			</div>
		{:else if error}
			<div class="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>
		{:else}
			<!-- Filters -->
			<div class="mb-4 flex flex-wrap gap-3">
				<select
					bind:value={filterMachine}
					class="rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] px-3 py-2 text-sm text-[var(--color-text)]"
				>
					<option value="">All Machines</option>
					{#each Object.values(machinesMap) as m}
						<option value={String(m.id)}>{m.name}</option>
					{/each}
				</select>
				<select
					bind:value={filterType}
					class="rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] px-3 py-2 text-sm text-[var(--color-text)]"
				>
					<option value="">All Types</option>
					{#each uniqueTypes as t}
						<option value={t}>{t}</option>
					{/each}
				</select>
				<select
					bind:value={filterStatus}
					class="rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] px-3 py-2 text-sm text-[var(--color-text)]"
				>
					<option value="">All Statuses</option>
					{#each uniqueStatuses as s}
						<option value={s}>{s}</option>
					{/each}
				</select>
			</div>

			<!-- Table -->
			<div class="overflow-x-auto rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)]">
				<table class="w-full text-sm">
					<thead>
						<tr class="border-b border-[var(--color-border,#e5e7eb)] bg-gray-50">
							<th class="px-4 py-3 text-left font-medium text-[var(--color-text-muted)]">Name</th>
							<th class="px-4 py-3 text-left font-medium text-[var(--color-text-muted)]">Machine</th>
							<th class="px-4 py-3 text-left font-medium text-[var(--color-text-muted)]">Type</th>
							<th class="px-4 py-3 text-left font-medium text-[var(--color-text-muted)]">Status</th>
							<th class="px-4 py-3 text-left font-medium text-[var(--color-text-muted)]">Schedule</th>
							<th class="px-4 py-3 text-left font-medium text-[var(--color-text-muted)]">Last Run</th>
						</tr>
					</thead>
					<tbody>
						{#each filteredJobs as job}
							<tr class="border-b border-[var(--color-border,#e5e7eb)] transition hover:bg-gray-50">
								<td class="px-4 py-3">
									<a href="/auto/jobs/{job.id}" class="font-medium text-[var(--color-primary)] hover:underline">
										{job.name}
									</a>
								</td>
								<td class="px-4 py-3 text-[var(--color-text-muted)]">
									{machinesMap[job.machine_id]?.name || '—'}
								</td>
								<td class="px-4 py-3">
									<span class="rounded bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-600">
										{job.job_type}
									</span>
								</td>
								<td class="px-4 py-3">
									<StatusBadge status={job.status} size="xs" />
								</td>
								<td class="px-4 py-3 text-[var(--color-text-muted)]">{job.schedule || '—'}</td>
								<td class="px-4 py-3 text-[var(--color-text-muted)]">{timeAgo(job.last_run_at)}</td>
							</tr>
						{/each}
					</tbody>
				</table>
				{#if filteredJobs.length === 0}
					<p class="py-8 text-center text-[var(--color-text-muted)]">No jobs match the filters.</p>
				{/if}
			</div>
		{/if}
	</main>
</div>
