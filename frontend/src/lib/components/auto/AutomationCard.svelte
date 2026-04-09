<script lang="ts">
	import type { AutoHubAutomation } from '$types/auto';
	import StatusBadge from './StatusBadge.svelte';

	let { automation }: { automation: AutoHubAutomation } = $props();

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

	let typeBg = $derived(
		automation.automation_type === 'cron' ? 'bg-blue-100 text-blue-700' :
		automation.automation_type === 'webhook' ? 'bg-green-100 text-green-700' :
		automation.automation_type === 'event' ? 'bg-purple-100 text-purple-700' :
		'bg-gray-100 text-gray-600'
	);
</script>

<div class="rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 shadow-sm">
	<div class="flex items-start justify-between">
		<div>
			<h3 class="font-semibold text-[var(--color-text)]">{automation.name}</h3>
			<div class="mt-1 flex items-center gap-2">
				<span class="rounded px-1.5 py-0.5 text-[10px] font-medium {typeBg}">
					{automation.automation_type}
				</span>
				{#if automation.schedule}
					<span class="text-xs text-[var(--color-text-muted)]">&#128339; {automation.schedule}</span>
				{/if}
			</div>
		</div>
		<StatusBadge status={automation.is_active ? 'active' : 'inactive'} />
	</div>
	<div class="mt-3 text-xs text-[var(--color-text-muted)]">
		Last run: {timeAgo(automation.last_run_at)}
	</div>
</div>
