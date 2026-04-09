<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';

	interface FeedItem {
		id: number;
		source_id: number;
		project_id: number | null;
		title: string | null;
		content: string | null;
		url: string | null;
		author: string | null;
		published_at: string | null;
		item_type: string;
		ai_summary: string | null;
		is_read: boolean;
		is_starred: boolean;
		is_saved: boolean;
		tags: string[] | null;
		created_at: string;
	}

	interface Source {
		id: number;
		name: string;
		[key: string]: unknown;
	}

	let items = $state<FeedItem[]>([]);
	let allSources = $state<Source[]>([]);
	let loading = $state(true);
	let error = $state<string | null>(null);

	// Filters
	let filterSource = $state('');
	let filterType = $state('');
	let filterRead = $state('');
	let filterStarred = $state(false);
	let searchQuery = $state('');
	let searching = $state(false);

	// Expand
	let expandedId = $state<number | null>(null);

	let filteredItems = $derived(
		items.filter((item) => {
			if (filterSource && String(item.source_id) !== filterSource) return false;
			if (filterType && item.item_type !== filterType) return false;
			if (filterRead === 'unread' && item.is_read) return false;
			if (filterRead === 'read' && !item.is_read) return false;
			if (filterStarred && !item.is_starred) return false;
			return true;
		})
	);

	let uniqueTypes = $derived([...new Set(items.map((i) => i.item_type))]);
	let unreadCount = $derived(filteredItems.filter((i) => !i.is_read).length);

	function sourceNameById(id: number): string {
		const src = allSources.find((s) => s.id === id);
		return src ? src.name : `#${id}`;
	}

	onMount(async () => {
		try {
			const [feedRes, srcRes] = await Promise.all([
				api.get<FeedItem[]>('/api/v1/auto/feed?limit=200'),
				api.get<Source[]>('/api/v1/auto/sources'),
			]);
			items = feedRes.data;
			allSources = srcRes.data;
		} catch (err: unknown) {
			error = (err as { detail?: string })?.detail || 'Failed to load feed';
		} finally {
			loading = false;
		}
	});

	async function handleSearch() {
		if (!searchQuery.trim()) {
			loading = true;
			try {
				const res = await api.get<FeedItem[]>('/api/v1/auto/feed?limit=200');
				items = res.data;
			} catch { /* ignore */ }
			finally { loading = false; }
			return;
		}
		searching = true;
		try {
			const res = await api.get<FeedItem[]>(`/api/v1/auto/feed/search?q=${encodeURIComponent(searchQuery)}&limit=50`);
			items = res.data;
		} catch { /* ignore */ }
		finally { searching = false; }
	}

	async function handleMarkRead(id: number) {
		try {
			await api.post('/api/v1/auto/feed/mark-read', { ids: [id] });
			items = items.map((item) =>
				item.id === id ? { ...item, is_read: true } : item
			);
		} catch { /* ignore */ }
	}

	async function handleMarkAllRead() {
		const unreadIds = filteredItems.filter((i) => !i.is_read).map((i) => i.id);
		if (unreadIds.length === 0) return;
		try {
			await api.post('/api/v1/auto/feed/mark-read', { ids: unreadIds });
			items = items.map((item) =>
				unreadIds.includes(item.id) ? { ...item, is_read: true } : item
			);
		} catch { /* ignore */ }
	}

	async function handleToggleStar(id: number) {
		const item = items.find((i) => i.id === id);
		if (!item) return;
		try {
			await api.patch(`/api/v1/auto/feed/${id}`, { is_starred: !item.is_starred });
			items = items.map((i) =>
				i.id === id ? { ...i, is_starred: !i.is_starred } : i
			);
		} catch { /* ignore */ }
	}

	function toggleExpand(id: number) {
		expandedId = expandedId === id ? null : id;
		// Mark as read when expanding
		const item = items.find((i) => i.id === id);
		if (item && !item.is_read) {
			handleMarkRead(id);
		}
	}

	function timeAgo(iso: string | null): string {
		if (!iso) return '--';
		const diff = Date.now() - new Date(iso).getTime();
		const mins = Math.floor(diff / 60000);
		if (mins < 1) return 'now';
		if (mins < 60) return `${mins}m`;
		const hrs = Math.floor(mins / 60);
		if (hrs < 24) return `${hrs}h`;
		const days = Math.floor(hrs / 24);
		if (days < 30) return `${days}d`;
		return `${Math.floor(days / 30)}mo`;
	}

	function truncate(text: string | null, len: number): string {
		if (!text) return '';
		return text.length > len ? text.slice(0, len) + '...' : text;
	}
</script>

<svelte:head>
	<title>Feed - Automation Hub</title>
</svelte:head>

<div class="feed-page">
	<div class="page-header">
		<h2>Feed</h2>
		<span class="count">{filteredItems.length} items{unreadCount > 0 ? ` / ${unreadCount} unread` : ''}</span>
	</div>

	<!-- Top bar: filters + search -->
	<div class="toolbar">
		<div class="filters">
			<select bind:value={filterSource}>
				<option value="">All sources</option>
				{#each allSources as src}
					<option value={String(src.id)}>{src.name}</option>
				{/each}
			</select>
			<select bind:value={filterType}>
				<option value="">All types</option>
				{#each uniqueTypes as t}
					<option value={t}>{t}</option>
				{/each}
			</select>
			<select bind:value={filterRead}>
				<option value="">All</option>
				<option value="unread">Unread</option>
				<option value="read">Read</option>
			</select>
			<button
				class="toggle-btn"
				class:active={filterStarred}
				onclick={() => filterStarred = !filterStarred}
				title="Starred only"
			>&#9733;</button>
		</div>
		<div class="search-bar">
			<form onsubmit={(e) => { e.preventDefault(); handleSearch(); }}>
				<input
					type="text"
					bind:value={searchQuery}
					placeholder="Search..."
				/>
				<button type="submit" class="search-btn" disabled={searching}>
					{searching ? '...' : 'Search'}
				</button>
			</form>
		</div>
		<button
			class="btn-mark-all"
			onclick={handleMarkAllRead}
			disabled={unreadCount === 0}
		>Mark all read</button>
	</div>

	{#if loading}
		<div class="loading">Loading...</div>
	{:else if error}
		<div class="error-box">{error}</div>
	{:else if filteredItems.length === 0}
		<div class="empty-state">No feed items match the current filters.</div>
	{:else}
		<div class="feed-list">
			<!-- Header row -->
			<div class="feed-header-row">
				<span class="col-dot"></span>
				<span class="col-star"></span>
				<span class="col-title">Title</span>
				<span class="col-source">Source</span>
				<span class="col-type">Type</span>
				<span class="col-summary">AI Summary</span>
				<span class="col-time">Time</span>
			</div>

			{#each filteredItems as item (item.id)}
				<!-- Item row -->
				<div
					class="feed-row"
					class:unread={!item.is_read}
					class:expanded={expandedId === item.id}
				>
					<div
						class="feed-row-main"
						role="button"
						tabindex="0"
						onclick={() => toggleExpand(item.id)}
						onkeydown={(e) => e.key === 'Enter' && toggleExpand(item.id)}
					>
						<span class="col-dot">
							{#if !item.is_read}
								<span class="unread-dot"></span>
							{/if}
						</span>
						<span
							class="col-star"
							role="button"
							tabindex="0"
							onclick={(e) => { e.stopPropagation(); handleToggleStar(item.id); }}
							onkeydown={(e) => { if (e.key === 'Enter') { e.stopPropagation(); handleToggleStar(item.id); } }}
						>
							<span class="star" class:starred={item.is_starred}>{item.is_starred ? '\u2605' : '\u2606'}</span>
						</span>
						<span class="col-title">
							{#if item.url}
								<a href={item.url} target="_blank" rel="noopener" class="title-link" onclick={(e) => e.stopPropagation()}>
									{truncate(item.title, 80) || 'Untitled'}
								</a>
							{:else}
								<span class="title-text">{truncate(item.title, 80) || 'Untitled'}</span>
							{/if}
						</span>
						<span class="col-source">
							<span class="badge source-badge">{sourceNameById(item.source_id)}</span>
						</span>
						<span class="col-type">
							<span class="badge type-badge">{item.item_type}</span>
						</span>
						<span class="col-summary">
							{#if item.ai_summary}
								<span class="summary-text">{truncate(item.ai_summary, 60)}</span>
							{:else}
								<span class="muted">--</span>
							{/if}
						</span>
						<span class="col-time mono">{timeAgo(item.published_at || item.created_at)}</span>
					</div>

					<!-- Expanded content -->
					{#if expandedId === item.id}
						<div class="feed-expand">
							{#if item.ai_summary}
								<div class="expand-section">
									<div class="expand-label">AI Summary</div>
									<div class="expand-text">{item.ai_summary}</div>
								</div>
							{/if}
							{#if item.content}
								<div class="expand-section">
									<div class="expand-label">Content</div>
									<div class="expand-text content-block">{item.content}</div>
								</div>
							{/if}
							<div class="expand-meta">
								{#if item.author}
									<span class="meta-item">Author: <span class="meta-val">{item.author}</span></span>
								{/if}
								{#if item.published_at}
									<span class="meta-item mono">Published: {new Date(item.published_at).toLocaleString()}</span>
								{/if}
								{#if item.tags && item.tags.length > 0}
									<span class="meta-item">Tags:
										{#each item.tags as tag}
											<span class="tag-pill">{tag}</span>
										{/each}
									</span>
								{/if}
								{#if item.url}
									<a href={item.url} target="_blank" rel="noopener" class="meta-link">Open link &#8599;</a>
								{/if}
							</div>
						</div>
					{/if}
				</div>
			{/each}
		</div>
	{/if}
</div>

<style>
	.feed-page { color: #e0e0e0; }

	.page-header {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		margin-bottom: 0.75rem;
	}
	.page-header h2 { margin: 0; font-size: 1.1rem; }
	.count { color: #8b949e; font-size: 0.8rem; }

	/* Toolbar */
	.toolbar {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		margin-bottom: 0.75rem;
		flex-wrap: wrap;
	}

	.filters {
		display: flex;
		gap: 0.4rem;
		align-items: center;
	}

	.filters select {
		background: #0d1117;
		color: #e0e0e0;
		border: 1px solid #30363d;
		padding: 0.35rem 0.5rem;
		border-radius: 4px;
		font-size: 0.75rem;
		cursor: pointer;
	}
	.filters select:hover { border-color: #484f58; }
	.filters select:focus { outline: none; border-color: #58a6ff; }

	.toggle-btn {
		background: #0d1117;
		color: #484f58;
		border: 1px solid #30363d;
		padding: 0.35rem 0.5rem;
		border-radius: 4px;
		font-size: 0.85rem;
		cursor: pointer;
		line-height: 1;
	}
	.toggle-btn:hover { border-color: #484f58; color: #d29922; }
	.toggle-btn.active { color: #d29922; border-color: #d29922; background: #2a2013; }

	.search-bar { flex: 1; min-width: 180px; }
	.search-bar form { display: flex; gap: 0.3rem; }
	.search-bar input {
		flex: 1;
		background: #0d1117;
		color: #e0e0e0;
		border: 1px solid #30363d;
		padding: 0.35rem 0.6rem;
		border-radius: 4px;
		font-size: 0.75rem;
	}
	.search-bar input::placeholder { color: #484f58; }
	.search-bar input:focus { outline: none; border-color: #58a6ff; }

	.search-btn {
		background: #21262d;
		color: #8b949e;
		border: 1px solid #30363d;
		padding: 0.35rem 0.6rem;
		border-radius: 4px;
		font-size: 0.75rem;
		cursor: pointer;
	}
	.search-btn:hover { color: #e0e0e0; border-color: #484f58; }
	.search-btn:disabled { opacity: 0.4; cursor: not-allowed; }

	.btn-mark-all {
		background: #21262d;
		color: #8b949e;
		border: 1px solid #30363d;
		padding: 0.35rem 0.6rem;
		border-radius: 4px;
		font-size: 0.75rem;
		cursor: pointer;
		white-space: nowrap;
	}
	.btn-mark-all:hover { color: #e0e0e0; border-color: #484f58; }
	.btn-mark-all:disabled { opacity: 0.3; cursor: not-allowed; }

	/* Loading / error / empty */
	.loading { color: #8b949e; padding: 2rem; text-align: center; }
	.error-box {
		background: #3d1c1c;
		color: #f85149;
		border: 1px solid #f8514933;
		padding: 0.6rem 0.75rem;
		border-radius: 4px;
		font-size: 0.8rem;
	}
	.empty-state { color: #484f58; padding: 3rem; text-align: center; font-size: 0.85rem; }

	/* Feed list */
	.feed-list { display: flex; flex-direction: column; }

	.feed-header-row {
		display: flex;
		align-items: center;
		gap: 0;
		padding: 0.3rem 0.5rem;
		border-bottom: 1px solid #21262d;
		font-size: 0.65rem;
		color: #484f58;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		font-weight: 600;
	}

	.feed-row {
		border-bottom: 1px solid #1c2128;
		transition: background 0.1s;
	}
	.feed-row:hover { background: #161b22; }
	.feed-row.unread { background: #0d1117; }
	.feed-row.expanded { background: #0a0e14; }

	.feed-row-main {
		display: flex;
		align-items: center;
		gap: 0;
		padding: 0.45rem 0.5rem;
		cursor: pointer;
		min-height: 32px;
	}

	/* Columns */
	.col-dot { width: 20px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; }
	.col-star { width: 24px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; }
	.col-title { flex: 3; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding-right: 0.5rem; }
	.col-source { width: 100px; flex-shrink: 0; padding-right: 0.4rem; }
	.col-type { width: 80px; flex-shrink: 0; padding-right: 0.4rem; }
	.col-summary { flex: 2; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; padding-right: 0.5rem; }
	.col-time { width: 45px; flex-shrink: 0; text-align: right; font-size: 0.7rem; }

	.unread-dot {
		display: inline-block;
		width: 7px;
		height: 7px;
		border-radius: 50%;
		background: #58a6ff;
	}

	.star {
		cursor: pointer;
		color: #30363d;
		font-size: 0.85rem;
		line-height: 1;
		transition: color 0.1s;
	}
	.star:hover { color: #d29922; }
	.star.starred { color: #d29922; }

	.title-link {
		color: #e0e0e0;
		text-decoration: none;
		font-size: 0.8rem;
	}
	.title-link:hover { color: #58a6ff; }
	.feed-row.unread .title-link,
	.feed-row.unread .title-text { font-weight: 600; }

	.title-text { font-size: 0.8rem; color: #e0e0e0; }

	.badge {
		display: inline-block;
		padding: 1px 6px;
		border-radius: 3px;
		font-size: 0.65rem;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		max-width: 100%;
	}
	.source-badge { background: #1a2332; color: #58a6ff; }
	.type-badge { background: #21262d; color: #8b949e; }

	.summary-text { font-size: 0.72rem; color: #8b949e; }

	.muted { color: #484f58; }
	.mono { font-family: 'JetBrains Mono', monospace; }

	/* Expanded section */
	.feed-expand {
		border-top: 1px solid #1c2128;
		padding: 0.6rem 0.75rem 0.6rem 44px;
		background: #0a0e14;
	}

	.expand-section { margin-bottom: 0.6rem; }
	.expand-label {
		font-size: 0.65rem;
		color: #484f58;
		text-transform: uppercase;
		letter-spacing: 0.03em;
		font-weight: 600;
		margin-bottom: 0.25rem;
	}
	.expand-text {
		font-size: 0.78rem;
		color: #c9d1d9;
		line-height: 1.5;
	}
	.content-block {
		background: #161b22;
		border: 1px solid #21262d;
		border-radius: 4px;
		padding: 0.5rem 0.6rem;
		white-space: pre-wrap;
		max-height: 300px;
		overflow-y: auto;
		font-size: 0.75rem;
	}

	.expand-meta {
		display: flex;
		flex-wrap: wrap;
		gap: 0.75rem;
		align-items: center;
		font-size: 0.72rem;
		color: #8b949e;
		padding-top: 0.4rem;
		border-top: 1px solid #1c2128;
	}
	.meta-item { display: flex; align-items: center; gap: 0.3rem; }
	.meta-val { color: #c9d1d9; }
	.meta-link {
		color: #58a6ff;
		text-decoration: none;
		font-size: 0.72rem;
	}
	.meta-link:hover { text-decoration: underline; }

	.tag-pill {
		display: inline-block;
		background: #21262d;
		color: #8b949e;
		padding: 0 5px;
		border-radius: 3px;
		font-size: 0.65rem;
		margin-left: 2px;
	}
</style>
