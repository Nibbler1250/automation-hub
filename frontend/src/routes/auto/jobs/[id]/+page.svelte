<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { getJob, getJobExecutions, runJob, restartJob, enableJob, disableJob } from '$lib/api/auto';
	import type { JobExecution } from '$lib/api/auto';
	import { StatusBadge } from '$components/auto';
	import type { Job } from '$types/auto';

	let job = $state<Job | null>(null);
	let executions = $state<JobExecution[]>([]);
	let loading = $state(true);
	let error = $state<string | null>(null);
	let actionMsg = $state<string | null>(null);
	let actionLoading = $state(false);

	let jobId = $derived(Number($page.params.id));

	onMount(async () => {
		try {
			const [jobRes, execRes] = await Promise.all([
				getJob(jobId),
				getJobExecutions(jobId)
			]);
			job = jobRes.data;
			executions = execRes.data;
		} catch (err: unknown) {
			error = (err as { detail?: string })?.detail || 'Failed to load job';
		} finally {
			loading = false;
		}
	});

	async function handleRun() {
		actionLoading = true;
		actionMsg = null;
		try {
			const res = await runJob(jobId);
			actionMsg = res.data.success ? 'Job started successfully' : res.data.output;
			// Reload executions
			const execRes = await getJobExecutions(jobId);
			executions = execRes.data;
		} catch (err: unknown) {
			actionMsg = (err as { detail?: string })?.detail || 'Run failed';
		} finally {
			actionLoading = false;
		}
	}

	async function handleRestart() {
		actionLoading = true;
		actionMsg = null;
		try {
			const res = await restartJob(jobId);
			actionMsg = res.data.message;
		} catch (err: unknown) {
			actionMsg = (err as { detail?: string })?.detail || 'Restart failed';
		} finally {
			actionLoading = false;
		}
	}

	async function handleToggle() {
		if (!job) return;
		actionLoading = true;
		actionMsg = null;
		try {
			const res = job.status === 'active' || job.status === 'running'
				? await disableJob(jobId)
				: await enableJob(jobId);
			job = res.data;
			actionMsg = `Job ${job.status === 'active' || job.status === 'running' ? 'enabled' : 'disabled'}`;
		} catch (err: unknown) {
			actionMsg = (err as { detail?: string })?.detail || 'Toggle failed';
		} finally {
			actionLoading = false;
		}
	}

	function formatDate(dateStr: string | null): string {
		if (!dateStr) return '—';
		return new Date(dateStr).toLocaleString('fr-CA');
	}
</script>

<svelte:head>
	<title>{job?.name || 'Job'} - Automation Hub</title>
</svelte:head>

<div class="min-h-screen bg-[var(--color-bg)]">
	<header class="sticky top-0 z-10 border-b border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)]">
		<div class="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3">
			<a href="/auto/jobs" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)]">
				<svg class="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
				</svg>
			</a>
			<h1 class="text-lg font-semibold text-[var(--color-text)]">{job?.name || 'Loading...'}</h1>
		</div>
	</header>

	<main class="mx-auto max-w-7xl px-4 py-6">
		{#if loading}
			<div class="flex items-center justify-center py-12">
				<div class="h-8 w-8 animate-spin rounded-full border-4 border-[var(--color-primary)] border-t-transparent"></div>
			</div>
		{:else if error}
			<div class="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>
		{:else if job}
			<!-- Job Info -->
			<div class="mb-6 rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-5">
				<div class="flex items-start justify-between">
					<div>
						<h2 class="text-xl font-bold text-[var(--color-text)]">{job.name}</h2>
						{#if job.description}
							<p class="mt-1 text-[var(--color-text-muted)]">{job.description}</p>
						{/if}
						<div class="mt-3 space-y-1 text-sm text-[var(--color-text-muted)]">
							<p>Type: <span class="font-medium">{job.job_type}</span></p>
							{#if job.schedule}
								<p>Schedule: <span class="font-medium">{job.schedule}</span></p>
							{/if}
							{#if job.command}
								<p>Command: <code class="rounded bg-gray-100 px-1.5 py-0.5 font-mono text-xs">{job.command}</code></p>
							{/if}
							<p>Last run: {formatDate(job.last_run_at)}</p>
							{#if job.next_run_at}
								<p>Next run: {formatDate(job.next_run_at)}</p>
							{/if}
							{#if job.last_exit_code !== null}
								<p>Last exit code: <span class:text-red-500={job.last_exit_code !== 0}>{job.last_exit_code}</span></p>
							{/if}
						</div>
					</div>
					<StatusBadge status={job.status} size="md" />
				</div>

				<!-- Actions -->
				<div class="mt-4 flex flex-wrap gap-3">
					<button
						onclick={handleRun}
						disabled={actionLoading}
						class="rounded-lg bg-[var(--color-primary)] px-4 py-2 text-sm font-medium text-white transition hover:opacity-90 disabled:opacity-50"
					>
						Run Now
					</button>
					{#if job.job_type === 'systemd_service'}
						<button
							onclick={handleRestart}
							disabled={actionLoading}
							class="rounded-lg border border-[var(--color-border,#e5e7eb)] px-4 py-2 text-sm font-medium text-[var(--color-text)] transition hover:bg-[var(--color-bg)] disabled:opacity-50"
						>
							Restart
						</button>
					{/if}
					<button
						onclick={handleToggle}
						disabled={actionLoading}
						class="rounded-lg border border-[var(--color-border,#e5e7eb)] px-4 py-2 text-sm font-medium text-[var(--color-text)] transition hover:bg-[var(--color-bg)] disabled:opacity-50"
					>
						{job.status === 'active' || job.status === 'running' ? 'Disable' : 'Enable'}
					</button>
				</div>

				{#if actionMsg}
					<p class="mt-3 rounded-lg bg-gray-50 px-3 py-2 text-sm text-[var(--color-text-muted)]">{actionMsg}</p>
				{/if}
			</div>

			<!-- Execution History -->
			<section>
				<h3 class="mb-3 text-sm font-semibold uppercase text-[var(--color-text-muted)]">Execution History</h3>
				{#if executions.length > 0}
					<div class="overflow-x-auto rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)]">
						<table class="w-full text-sm">
							<thead>
								<tr class="border-b border-[var(--color-border,#e5e7eb)] bg-gray-50">
									<th class="px-4 py-3 text-left font-medium text-[var(--color-text-muted)]">Started</th>
									<th class="px-4 py-3 text-left font-medium text-[var(--color-text-muted)]">Finished</th>
									<th class="px-4 py-3 text-left font-medium text-[var(--color-text-muted)]">Duration</th>
									<th class="px-4 py-3 text-left font-medium text-[var(--color-text-muted)]">Exit</th>
								</tr>
							</thead>
							<tbody>
								{#each executions as exec}
									<tr class="border-b border-[var(--color-border,#e5e7eb)]">
										<td class="px-4 py-3 text-[var(--color-text)]">{formatDate(exec.started_at)}</td>
										<td class="px-4 py-3 text-[var(--color-text-muted)]">{formatDate(exec.finished_at)}</td>
										<td class="px-4 py-3 text-[var(--color-text-muted)]">
											{exec.duration_ms !== null ? `${(exec.duration_ms / 1000).toFixed(1)}s` : '—'}
										</td>
										<td class="px-4 py-3">
											{#if exec.exit_code !== null}
												<span
													class="rounded px-2 py-0.5 text-xs font-medium"
													class:bg-green-100={exec.exit_code === 0}
													class:text-green-700={exec.exit_code === 0}
													class:bg-red-100={exec.exit_code !== 0}
													class:text-red-700={exec.exit_code !== 0}
												>
													{exec.exit_code}
												</span>
											{:else}
												<span class="text-[var(--color-text-muted)]">—</span>
											{/if}
										</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				{:else}
					<p class="rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] py-8 text-center text-[var(--color-text-muted)]">
						No execution history.
					</p>
				{/if}
			</section>
		{/if}
	</main>
</div>
