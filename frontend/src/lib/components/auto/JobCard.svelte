<script lang="ts">
	import type { Job } from '$types/auto';
	import StatusBadge from './StatusBadge.svelte';

	let { job }: { job: Job } = $props();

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

	let typeIcon = $derived(
		job.job_type === 'systemd_service' ? 'S' :
		job.job_type === 'systemd_timer' ? 'T' :
		job.job_type === 'crontab' ? 'C' :
		'?'
	);

	let typeBg = $derived(
		job.job_type === 'systemd_service' ? 'bg-blue-100 text-blue-700' :
		job.job_type === 'systemd_timer' ? 'bg-purple-100 text-purple-700' :
		job.job_type === 'crontab' ? 'bg-amber-100 text-amber-700' :
		'bg-gray-100 text-gray-600'
	);
</script>

<a
	href="/auto/jobs/{job.id}"
	class="block rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 shadow-sm transition hover:shadow-md"
>
	<div class="flex items-start justify-between">
		<div class="flex items-center gap-3">
			<span class="flex h-8 w-8 items-center justify-center rounded-lg text-sm font-bold {typeBg}">
				{typeIcon}
			</span>
			<div>
				<h3 class="font-semibold text-[var(--color-text)]">{job.name}</h3>
				{#if job.description}
					<p class="text-sm text-[var(--color-text-muted)]">{job.description}</p>
				{/if}
			</div>
		</div>
		<StatusBadge status={job.status} />
	</div>
	<div class="mt-3 flex flex-wrap items-center gap-3 text-xs text-[var(--color-text-muted)]">
		{#if job.schedule}
			<span title="Schedule">&#128339; {job.schedule}</span>
		{/if}
		<span>Last: {timeAgo(job.last_run_at)}</span>
		{#if job.last_exit_code !== null}
			<span class:text-red-500={job.last_exit_code !== 0}>
				Exit: {job.last_exit_code}
			</span>
		{/if}
	</div>
</a>
