<script lang="ts">
	import type { Source } from '$types/auto';
	import StatusBadge from './StatusBadge.svelte';

	let { source }: { source: Source } = $props();

	let typeIcon = $derived(
		source.source_type === 'rss' ? 'RSS' :
		source.source_type === 'github' ? 'GH' :
		source.source_type === 'twitter' ? 'TW' :
		source.source_type === 'email' ? 'EM' :
		source.source_type.slice(0, 3).toUpperCase()
	);

	let typeBg = $derived(
		source.source_type === 'rss' ? 'bg-orange-100 text-orange-700' :
		source.source_type === 'github' ? 'bg-gray-800 text-white' :
		source.source_type === 'twitter' ? 'bg-sky-100 text-sky-700' :
		source.source_type === 'email' ? 'bg-amber-100 text-amber-700' :
		'bg-gray-100 text-gray-700'
	);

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

<div class="rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 shadow-sm">
	<div class="flex items-start justify-between">
		<div class="flex items-center gap-3">
			<span class="flex h-9 w-9 items-center justify-center rounded-lg text-xs font-bold {typeBg}">
				{typeIcon}
			</span>
			<div>
				<h3 class="font-semibold text-[var(--color-text)]">{source.name}</h3>
				<p class="text-sm text-[var(--color-text-muted)]">{source.source_type}</p>
			</div>
		</div>
		<StatusBadge status={source.is_active ? 'active' : 'inactive'} />
	</div>
	<div class="mt-3 flex items-center justify-between text-xs text-[var(--color-text-muted)]">
		{#if source.poll_schedule}
			<span>Schedule: {source.poll_schedule}</span>
		{:else}
			<span>Manual poll</span>
		{/if}
		<span>Polled {timeAgo(source.last_polled_at)}</span>
	</div>
</div>
