<script lang="ts">
	import type { FeedItem } from '$types/auto';

	let { item, onMarkRead, onToggleStar }: {
		item: FeedItem;
		onMarkRead?: (id: number) => void;
		onToggleStar?: (id: number) => void;
	} = $props();

	let typeBadge = $derived(
		item.item_type === 'tweet' ? { label: 'Tweet', bg: 'bg-sky-100 text-sky-700' } :
		item.item_type === 'issue' ? { label: 'Issue', bg: 'bg-purple-100 text-purple-700' } :
		item.item_type === 'email' ? { label: 'Email', bg: 'bg-amber-100 text-amber-700' } :
		item.item_type === 'rss' ? { label: 'RSS', bg: 'bg-orange-100 text-orange-700' } :
		{ label: item.item_type, bg: 'bg-gray-100 text-gray-600' }
	);

	function formatTime(dateStr: string | null): string {
		if (!dateStr) return '';
		const d = new Date(dateStr);
		const now = new Date();
		const diff = now.getTime() - d.getTime();
		const hours = Math.floor(diff / 3600000);
		if (hours < 1) return `${Math.floor(diff / 60000)}m`;
		if (hours < 24) return `${hours}h`;
		return d.toLocaleDateString('fr-CA');
	}
</script>

<div
	class="rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-4 transition"
	class:opacity-60={item.is_read}
>
	<div class="flex items-start justify-between gap-3">
		<div class="min-w-0 flex-1">
			<div class="mb-1 flex items-center gap-2">
				<span class="rounded px-1.5 py-0.5 text-[10px] font-medium {typeBadge.bg}">
					{typeBadge.label}
				</span>
				{#if item.author}
					<span class="text-xs text-[var(--color-text-muted)]">{item.author}</span>
				{/if}
				<span class="text-xs text-[var(--color-text-muted)]">{formatTime(item.published_at || item.created_at)}</span>
			</div>
			{#if item.title}
				<h4 class="font-medium text-[var(--color-text)]">
					{#if item.url}
						<a href={item.url} target="_blank" rel="noopener" class="hover:underline">{item.title}</a>
					{:else}
						{item.title}
					{/if}
				</h4>
			{/if}
			{#if item.ai_summary}
				<p class="mt-1 text-sm text-[var(--color-text-muted)]">{item.ai_summary}</p>
			{:else if item.content}
				<p class="mt-1 line-clamp-2 text-sm text-[var(--color-text-muted)]">{item.content}</p>
			{/if}
			{#if item.tags && item.tags.length > 0}
				<div class="mt-2 flex flex-wrap gap-1">
					{#each item.tags as tag}
						<span class="rounded bg-gray-100 px-1.5 py-0.5 text-[10px] text-gray-600">{tag}</span>
					{/each}
				</div>
			{/if}
		</div>
		<div class="flex flex-col gap-1">
			{#if onToggleStar}
				<button
					onclick={() => onToggleStar?.(item.id)}
					class="rounded p-1 text-lg hover:bg-gray-100"
					title={item.is_starred ? 'Unstar' : 'Star'}
				>
					{item.is_starred ? '&#9733;' : '&#9734;'}
				</button>
			{/if}
			{#if onMarkRead && !item.is_read}
				<button
					onclick={() => onMarkRead?.(item.id)}
					class="rounded p-1 text-xs hover:bg-gray-100"
					title="Mark read"
				>
					&#10003;
				</button>
			{/if}
		</div>
	</div>
</div>
