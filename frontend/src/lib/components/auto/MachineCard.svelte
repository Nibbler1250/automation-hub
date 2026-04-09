<script lang="ts">
	import type { Machine } from '$types/auto';
	import StatusBadge from './StatusBadge.svelte';

	let { machine }: { machine: Machine } = $props();

	let dotColor = $derived(
		machine.status === 'online' ? 'bg-green-500' :
		machine.status === 'warning' ? 'bg-yellow-500' :
		machine.status === 'offline' ? 'bg-red-500' :
		'bg-gray-400'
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

<a
	href="/auto/machines/{machine.id}"
	class="block rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 shadow-sm transition hover:shadow-md"
>
	<div class="flex items-start justify-between">
		<div class="flex items-center gap-3">
			<span class="h-3 w-3 rounded-full {dotColor}"></span>
			<div>
				<h3 class="font-semibold text-[var(--color-text)]">{machine.name}</h3>
				<p class="text-sm text-[var(--color-text-muted)]">{machine.hostname}</p>
			</div>
		</div>
		<StatusBadge status={machine.status} />
	</div>
	<div class="mt-3 flex items-center justify-between text-xs text-[var(--color-text-muted)]">
		<span>{machine.ssh_user}@{machine.hostname}:{machine.ssh_port}</span>
		<span>Seen {timeAgo(machine.last_seen_at)}</span>
	</div>
	{#if machine.os_info}
		<p class="mt-1 text-xs text-[var(--color-text-muted)]">{machine.os_info}</p>
	{/if}
</a>
