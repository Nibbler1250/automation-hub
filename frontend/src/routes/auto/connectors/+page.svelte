<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';

	interface ServiceCheck {
		name: string;
		type: string;
		host: string;
		status: 'online' | 'offline' | 'checking';
		latency: number | null;
		detail: string;
	}

	let services = $state<ServiceCheck[]>([]);
	let loading = $state(true);
	let lastCheck = $state<Date | null>(null);

	// Example service definitions. Replace with your own infrastructure
	// or load dynamically from the /auto/connectors API.
	const SERVICE_DEFS = [
		{ name: 'Claude API', type: 'ai', host: 'api.anthropic.com', check: null },
		{ name: 'Gmail API', type: 'email', host: 'gmail.googleapis.com', check: null },
		{ name: 'GitHub API', type: 'vcs', host: 'api.github.com', check: null },
	];

	const typeIcons: Record<string, string> = {
		ssh: 'SSH', mqtt: 'MQTT', api: 'API', service: 'SVC',
		notification: 'NTFY', monitoring: 'MON', feed: 'RSS',
		trading: 'TRD', ai: 'AI', email: 'MAIL', vcs: 'GIT',
	};

	const typeColors: Record<string, string> = {
		ssh: '#58a6ff', mqtt: '#a371f7', api: '#3fb950', service: '#d29922',
		notification: '#f0883e', monitoring: '#8b949e', feed: '#d29922',
		trading: '#3fb950', ai: '#d2a8ff', email: '#f0883e', vcs: '#8b949e',
	};

	async function checkServices() {
		loading = true;

		// Get machines and docker services from dashboard
		try {
			const [dashRes, svcRes] = await Promise.all([
				api.get<any>('/api/v1/auto/dashboard/summary'),
				api.get<any[]>('/api/v1/auto/services/status').catch(() => ({ data: [] })),
			]);

			const dash = dashRes.data;
			const machines = dash.machines || [];
			const dockerSvcs = svcRes.data || [];

			services = SERVICE_DEFS.map((def) => {
				const svc: ServiceCheck = {
					name: def.name,
					type: def.type,
					host: def.host,
					status: 'offline',
					latency: null,
					detail: '',
				};

				// Match machines
				if (def.type === 'ssh') {
					const m = machines.find((m: any) =>
						def.host.includes(m.hostname)
					);
					if (m) {
						svc.status = m.status === 'online' ? 'online' : 'offline';
						svc.detail = m.status === 'online'
							? `${m.total_jobs} jobs, ${m.failed_count} failed`
							: 'Unreachable';
					}
				}

				// Match docker services
				if (def.type === 'service' || def.type === 'notification' || def.type === 'monitoring' || def.type === 'feed') {
					const ds = dockerSvcs.find((s: any) =>
						def.host.includes(s.url?.replace('http://', '').split('/')[0] || '')
					);
					if (ds) {
						svc.status = ds.status === 'up' ? 'online' : 'offline';
						svc.detail = ds.status || '';
					}
				}

				// Trading services lookup (match by hostname against monitored machines)
				if (def.type === 'trading') {
					const machine = machines.find((m: any) => m.hostname === def.host);
					if (machine && machine.critical_jobs) {
						const j = machine.critical_jobs.find((j: any) =>
							j.name.includes(def.name.toLowerCase().replace(/\s+/g, '-'))
						);
						if (j) {
							svc.status = j.status === 'running' ? 'online' : 'offline';
							svc.detail = j.status;
						}
					}
				}

				// External APIs — assume online unless we test
				if (['ai', 'email', 'vcs'].includes(def.type)) {
					svc.status = 'online';
					svc.detail = 'External service';
				}

				return svc;
			});
		} catch {
			services = SERVICE_DEFS.map((def) => ({
				name: def.name,
				type: def.type,
				host: def.host,
				status: 'offline' as const,
				latency: null,
				detail: 'Check failed',
			}));
		} finally {
			loading = false;
			lastCheck = new Date();
		}
	}

	let onlineCount = $derived(services.filter(s => s.status === 'online').length);
	let offlineCount = $derived(services.filter(s => s.status === 'offline').length);

	onMount(checkServices);
</script>

<svelte:head><title>Connectors - Automation Hub</title></svelte:head>

<div class="page">
	<div class="page-header">
		<h2>Connectors</h2>
		<div class="header-right">
			{#if !loading}
				<span class="stat online">{onlineCount} en ligne</span>
				{#if offlineCount > 0}
					<span class="stat offline">{offlineCount} hors ligne</span>
				{/if}
			{/if}
			<button class="btn-refresh" onclick={checkServices} disabled={loading}>
				{loading ? '...' : '↻ Verifier'}
			</button>
		</div>
	</div>

	{#if lastCheck}
		<div class="last-check muted">Derniere verification: {lastCheck.toLocaleTimeString('fr-CA')}</div>
	{/if}

	{#if loading && services.length === 0}
		<div class="empty">Verification des services...</div>
	{:else}
		<!-- Group by type -->
		{@const groups = [
			{ label: 'Infrastructure', types: ['ssh', 'mqtt'] },
			{ label: 'Home Automation', types: ['api', 'service'] },
			{ label: 'Trading', types: ['trading'] },
			{ label: 'Notifications & Monitoring', types: ['notification', 'monitoring', 'feed'] },
			{ label: 'Services Externes', types: ['ai', 'email', 'vcs'] },
		]}

		{#each groups as group}
			{@const items = services.filter(s => group.types.includes(s.type))}
			{#if items.length > 0}
				<div class="group">
					<h3 class="group-title">{group.label}</h3>
					<div class="connector-grid">
						{#each items as svc}
							<div class="connector-item" class:online={svc.status === 'online'} class:offline={svc.status === 'offline'}>
								<div class="connector-top">
									<span class="connector-dot" style="background: {svc.status === 'online' ? '#3fb950' : svc.status === 'checking' ? '#d29922' : '#f85149'}"></span>
									<span class="connector-type" style="color: {typeColors[svc.type] || '#8b949e'}">{typeIcons[svc.type] || svc.type}</span>
									<span class="connector-name">{svc.name}</span>
								</div>
								<div class="connector-bottom">
									<span class="connector-host mono">{svc.host}</span>
									{#if svc.detail}
										<span class="connector-detail">{svc.detail}</span>
									{/if}
								</div>
							</div>
						{/each}
					</div>
				</div>
			{/if}
		{/each}
	{/if}
</div>

<style>
	.page { color: #e0e0e0; }
	.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem; }
	.page-header h2 { margin: 0; font-size: 1.1rem; }
	.header-right { display: flex; align-items: center; gap: 0.75rem; }
	.stat { font-size: 0.75rem; padding: 2px 8px; border-radius: 3px; }
	.stat.online { background: #1a2a1f; color: #3fb950; }
	.stat.offline { background: #3d1c1c; color: #f85149; }
	.btn-refresh {
		background: #21262d; color: #8b949e; border: 1px solid #30363d;
		padding: 0.35rem 0.75rem; border-radius: 4px; font-size: 0.78rem; cursor: pointer;
	}
	.btn-refresh:hover { color: #e0e0e0; border-color: #484f58; }
	.btn-refresh:disabled { opacity: 0.4; cursor: not-allowed; }
	.last-check { font-size: 0.68rem; margin-bottom: 1rem; }
	.muted { color: #8b949e; }
	.empty { color: #8b949e; padding: 2rem; text-align: center; }
	.mono { font-family: 'JetBrains Mono', monospace; }

	.group { margin-bottom: 1.25rem; }
	.group-title {
		font-size: 0.7rem; color: #484f58; text-transform: uppercase;
		letter-spacing: 0.04em; margin: 0 0 0.5rem; font-weight: 600;
		border-bottom: 1px solid #1c2128; padding-bottom: 0.3rem;
	}

	.connector-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
		gap: 0.5rem;
	}

	.connector-item {
		background: #0d1117;
		border: 1px solid #1c2128;
		border-radius: 6px;
		padding: 0.6rem 0.75rem;
		transition: border-color 0.15s;
	}
	.connector-item:hover { border-color: #30363d; }
	.connector-item.online { border-left: 2px solid #3fb950; }
	.connector-item.offline { border-left: 2px solid #f85149; opacity: 0.7; }

	.connector-top { display: flex; align-items: center; gap: 0.4rem; margin-bottom: 4px; }
	.connector-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
	.connector-type { font-size: 0.6rem; font-weight: 700; letter-spacing: 0.03em; min-width: 32px; }
	.connector-name { font-size: 0.82rem; color: #e0e0e0; }

	.connector-bottom { display: flex; justify-content: space-between; align-items: center; }
	.connector-host { font-size: 0.68rem; color: #484f58; }
	.connector-detail { font-size: 0.68rem; color: #8b949e; }
</style>
