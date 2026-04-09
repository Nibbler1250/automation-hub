<script lang="ts">
	let { status, size = 'sm' }: { status: string; size?: 'xs' | 'sm' | 'md' } = $props();

	let colorClass = $derived(
		status === 'active' || status === 'online' || status === 'running' || status === 'healthy' || status === 'success'
			? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
			: status === 'warning' || status === 'degraded' || status === 'pending'
				? 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400'
				: status === 'failed' || status === 'error' || status === 'offline' || status === 'down' || status === 'critical'
					? 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400'
					: 'bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400'
	);

	let sizeClass = $derived(
		size === 'xs' ? 'px-1.5 py-0.5 text-[10px]' :
		size === 'md' ? 'px-3 py-1 text-sm' :
		'px-2 py-0.5 text-xs'
	);
</script>

<span class="inline-flex items-center rounded-full font-medium capitalize {colorClass} {sizeClass}">
	{status}
</span>
