<script lang="ts">
	import { page } from '$app/state';

	let { children } = $props();
	let sidebarCollapsed = $state(false);

	const navItems = [
		{ href: '/auto', icon: 'dashboard', label: 'Dashboard' },
		{ href: '/auto/machines', icon: 'server', label: 'Machines' },
		{ href: '/auto/jobs', icon: 'clock', label: 'Jobs' },
		{ href: '/auto/feed', icon: 'rss', label: 'Feed' },
		{ href: '/auto/sources', icon: 'plug', label: 'Sources' },
		{ href: '/auto/automations', icon: 'zap', label: 'Automations' },
		{ href: '/auto/skills', icon: 'brain', label: 'AI Skills' },
		{ href: '/auto/alerts', icon: 'bell', label: 'Alertes' },
		{ href: '/auto/workflows', icon: 'clipboard', label: 'Workflows' },
		{ href: '/auto/connectors', icon: 'plug', label: 'Connectors' },
		{ href: '/auto/variables', icon: 'key', label: 'Variables' },
		{ href: '/auto/pipelines', icon: 'zap', label: 'Pipelines' },
		{ href: '/auto/subscriptions', icon: 'creditcard', label: 'Abonnements' },
		{ href: '/auto/fiscal', icon: 'dollar', label: 'Fiscal' },
		{ href: '/auto/audit', icon: 'list', label: 'Audit' },
		{ href: '/auto/members', icon: 'users', label: 'Membres' },
	];

	let currentPath = $derived(page.url.pathname);

	function getIcon(name: string): string {
		const icons: Record<string, string> = {
			dashboard: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>',
			server: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/></svg>',
			clock: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
			rss: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 11a9 9 0 019 9"/><path d="M4 4a16 16 0 0116 16"/><circle cx="5" cy="19" r="1"/></svg>',
			plug: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v6m0 12v-6m-6-6h12m-12 0a6 6 0 000 12h12a6 6 0 000-12"/></svg>',
			zap: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>',
			brain: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2a8 8 0 018 8c0 3-2 5.5-4 7v3H8v-3c-2-1.5-4-4-4-7a8 8 0 018-8z"/><line x1="10" y1="22" x2="14" y2="22"/></svg>',
			bell: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 006 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 01-3.46 0"/></svg>',
			clipboard: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 4h2a2 2 0 012 2v14a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h2"/><rect x="8" y="2" width="8" height="4" rx="1"/></svg>',
			dollar: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 000 7h5a3.5 3.5 0 010 7H6"/></svg>',
			list: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>',
			key: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 2l-2 2m-7.61 7.61a5.5 5.5 0 11-7.778 7.778 5.5 5.5 0 017.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4"/></svg>',
			creditcard: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="1" y="4" width="22" height="16" rx="2"/><line x1="1" y1="10" x2="23" y2="10"/></svg>',
			users: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 00-3-3.87"/><path d="M16 3.13a4 4 0 010 7.75"/></svg>',
		};
		return icons[name] || '';
	}
</script>

<div class="hub-layout">
	<!-- Top Bar -->
	<header class="hub-topbar">
		<a href="/" class="topbar-back" title="Home">
			<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 18l-6-6 6-6"/></svg>
		</a>
		<span class="topbar-title">Automation Hub</span>
		<nav class="topbar-nav">
			<a href="/auto/machines" class="topbar-link">Machines</a>
			<a href="/auto/jobs" class="topbar-link">Jobs</a>
			<a href="/auto/automations" class="topbar-link">Automations</a>
			<a href="/auto/feed" class="topbar-link">Feed</a>
			<a href="/auto/alerts" class="topbar-link">Alertes</a>
		</nav>
	</header>

	<div class="hub-content">
		<!-- Sidebar partagee par toutes les pages /auto/* -->
		<aside class="hub-sidebar" class:collapsed={sidebarCollapsed}>
			<div class="sidebar-header">
				<button class="sidebar-toggle" onclick={() => sidebarCollapsed = !sidebarCollapsed}>
					<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						{#if sidebarCollapsed}
							<path d="M9 18l6-6-6-6"/>
						{:else}
							<path d="M15 18l-6-6 6-6"/>
						{/if}
					</svg>
				</button>
				{#if !sidebarCollapsed}
					<span class="sidebar-title">Auto Hub</span>
				{/if}
			</div>

			<nav class="sidebar-nav">
				{#each navItems as item}
					<a
						href={item.href}
						class="nav-item"
						class:active={currentPath === item.href}
						title={item.label}
					>
						<span class="nav-icon">{@html getIcon(item.icon)}</span>
						{#if !sidebarCollapsed}
							<span class="nav-label">{item.label}</span>
						{/if}
					</a>
				{/each}
			</nav>

			{#if !sidebarCollapsed}
				<div class="sidebar-footer">
					<a href="/" class="back-link">
						<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 18l-6-6 6-6"/></svg>
						Home
					</a>
				</div>
			{/if}
		</aside>

		<!-- Contenu de la page -->
		<main class="hub-main">
			{@render children()}
		</main>
	</div>
</div>

<style>
	.hub-layout {
		display: flex;
		flex-direction: column;
		min-height: 100vh;
		background: #0f1117;
		color: #e0e0e0;
	}

	.hub-topbar {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 14px;
		background: #161b22;
		border-bottom: 1px solid #2d333b;
		flex-shrink: 0;
		overflow-x: auto;
	}
	.topbar-back {
		color: #8b949e;
		display: flex;
		padding: 4px;
		border-radius: 4px;
		flex-shrink: 0;
	}
	.topbar-back:hover { color: #e0e0e0; background: #21262d; }
	.topbar-title {
		font-size: 14px;
		font-weight: 600;
		color: #e0e0e0;
		white-space: nowrap;
		margin-right: 12px;
		flex-shrink: 0;
	}
	.topbar-nav {
		display: flex;
		gap: 4px;
		overflow-x: auto;
	}
	.topbar-link {
		font-size: 12px;
		color: #484f58;
		text-decoration: none;
		padding: 4px 8px;
		border-radius: 4px;
		white-space: nowrap;
		transition: all 0.15s;
	}
	.topbar-link:hover { color: #e0e0e0; background: #21262d; }

	.hub-content {
		display: flex;
		flex: 1;
		min-height: 0;
	}

	.hub-sidebar {
		width: 220px;
		background: #161b22;
		border-right: 1px solid #2d333b;
		display: flex;
		flex-direction: column;
		flex-shrink: 0;
		transition: width 0.2s ease;
		overflow-y: auto;
	}
	.hub-sidebar.collapsed { width: 52px; }

	.sidebar-header {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 12px;
		border-bottom: 1px solid #2d333b;
	}
	.sidebar-toggle {
		background: none;
		border: none;
		color: #8b949e;
		cursor: pointer;
		padding: 4px;
		border-radius: 4px;
		display: flex;
	}
	.sidebar-toggle:hover { color: #e0e0e0; background: #21262d; }
	.sidebar-title { font-size: 14px; font-weight: 600; color: #e0e0e0; }

	.sidebar-nav { padding: 8px 0; flex: 1; }
	.nav-item {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 8px 12px;
		color: #8b949e;
		text-decoration: none;
		font-size: 13px;
		transition: all 0.15s;
		border-left: 3px solid transparent;
	}
	.nav-item:hover { color: #e0e0e0; background: #21262d; }
	.nav-item.active {
		color: #58a6ff;
		background: #1c2128;
		border-left-color: #58a6ff;
	}
	.nav-icon { width: 18px; height: 18px; display: flex; align-items: center; justify-content: center; }
	.nav-label { white-space: nowrap; }

	.sidebar-footer { padding: 12px; border-top: 1px solid #2d333b; }
	.back-link {
		display: flex;
		align-items: center;
		gap: 6px;
		color: #484f58;
		text-decoration: none;
		font-size: 12px;
	}
	.back-link:hover { color: #8b949e; }

	.hub-main {
		flex: 1;
		padding: 16px 20px;
		overflow-y: auto;
		min-width: 0;
	}

	@media (max-width: 768px) {
		.hub-sidebar { display: none; }
	}
</style>
