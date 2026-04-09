<script lang="ts">
	import type { DashboardSummary } from '$types/auto';

	let { summary }: { summary: DashboardSummary } = $props();
</script>

<div class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
	<!-- Machines -->
	<a href="/auto/machines" class="rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 shadow-sm transition hover:shadow-md">
		<p class="text-xs font-medium uppercase text-[var(--color-text-muted)]">Machines</p>
		<p class="mt-1 text-2xl font-bold text-[var(--color-text)]">
			<span class="text-green-600">{summary.machines_online}</span>
			<span class="text-sm font-normal text-[var(--color-text-muted)]">/ {summary.machines_total}</span>
		</p>
	</a>

	<!-- Jobs -->
	<a href="/auto/jobs" class="rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 shadow-sm transition hover:shadow-md">
		<p class="text-xs font-medium uppercase text-[var(--color-text-muted)]">Jobs</p>
		<p class="mt-1 text-2xl font-bold text-[var(--color-text)]">
			{summary.jobs_active}
			{#if summary.jobs_failed > 0}
				<span class="text-sm font-normal text-red-500">({summary.jobs_failed} failed)</span>
			{/if}
		</p>
	</a>

	<!-- Sources -->
	<a href="/auto/sources" class="rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 shadow-sm transition hover:shadow-md">
		<p class="text-xs font-medium uppercase text-[var(--color-text-muted)]">Sources</p>
		<p class="mt-1 text-2xl font-bold text-[var(--color-text)]">{summary.sources_active}</p>
	</a>

	<!-- Feed -->
	<a href="/auto/feed" class="rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 shadow-sm transition hover:shadow-md">
		<p class="text-xs font-medium uppercase text-[var(--color-text-muted)]">Unread Feed</p>
		<p class="mt-1 text-2xl font-bold text-[var(--color-text)]">{summary.feed_unread}</p>
	</a>

	<!-- Alerts -->
	<a href="/auto/alerts" class="rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 shadow-sm transition hover:shadow-md">
		<p class="text-xs font-medium uppercase text-[var(--color-text-muted)]">Alerts</p>
		<p class="mt-1 text-2xl font-bold" class:text-red-500={summary.alerts_unacked > 0} class:text-[var(--color-text)]={summary.alerts_unacked === 0}>
			{summary.alerts_unacked}
		</p>
	</a>
</div>
