<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import { getDashboardSummary, getServicesStatus, runAutoHubAutomation } from '$lib/api/auto';
	import type { ServiceStatus } from '$types/auto';

	interface CriticalJob {
		id: number;
		name: string;
		status: string;
		job_type: string;
		last_run_at: string | null;
		last_exit_code: number | null;
	}

	interface MachinePanel {
		id: number;
		name: string;
		hostname: string;
		status: string;
		last_seen_at: string | null;
		os_info: string | null;
		critical_jobs: CriticalJob[];
		total_jobs: number;
		other_jobs_count: number;
		failed_count: number;
	}

	interface DashProject {
		id: number;
		name: string;
		icon: string | null;
		color: string | null;
	}

	interface DashAlert {
		id: number;
		severity: string;
		message: string;
		acknowledged: boolean;
		created_at: string;
	}

	interface AutoResult {
		id: number;
		status: string;
		started_at: string | null;
		error: string | null;
	}

	interface AutoPanel {
		id: number;
		project_id: number | null;
		name: string;
		automation_type: string;
		schedule: string | null;
		is_active: boolean;
		last_run_at: string | null;
		last_status: string;
		last_detail: string;
		config_type: string;
		config_repo: string;
		recent_results: AutoResult[];
	}

	interface DashStats {
		machines_online: number;
		machines_total: number;
		jobs_running: number;
		jobs_failed: number;
		jobs_total: number;
		sources_active: number;
		automations_active: number;
		alerts_unacked: number;
		feed_unread: number;
	}

	interface DashData {
		stats: DashStats;
		machines: MachinePanel[];
		automations: AutoPanel[];
		failed_jobs: any[];
		recent_alerts: DashAlert[];
		projects: DashProject[];
		services_docker: { name: string; url: string }[];
	}

	let data = $state<DashData | null>(null);
	let services = $state<ServiceStatus[]>([]);
	let loading = $state(true);
	let now = $state(new Date());
	let lastUpdated = $state<Date | null>(null);
	let refreshInterval: ReturnType<typeof setInterval> | null = null;

	onMount(() => {
		loadAll();
		refreshInterval = setInterval(() => {
			now = new Date();
			loadAll();
		}, 30000);
	});

	onDestroy(() => {
		if (refreshInterval) clearInterval(refreshInterval);
	});

	async function loadAll() {
		try {
			const [dashRes, svcRes] = await Promise.all([
				getDashboardSummary(),
				getServicesStatus().catch(() => ({ data: [] })),
			]);
			data = dashRes.data as unknown as DashData;
			services = (svcRes.data || []) as ServiceStatus[];
			lastUpdated = new Date();
			now = new Date();
		} catch {
			// keep previous data
		} finally {
			loading = false;
		}
	}

	function formatTime(date: Date): string {
		return date.toLocaleTimeString('fr-CA', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
	}

	function timeAgo(dateStr: string | null): string {
		if (!dateStr) return 'jamais';
		const diff = (now.getTime() - new Date(dateStr).getTime()) / 1000;
		if (diff < 60) return `${Math.floor(diff)}s`;
		if (diff < 3600) return `${Math.floor(diff / 60)}m`;
		if (diff < 86400) return `${Math.floor(diff / 3600)}h`;
		return `${Math.floor(diff / 86400)}j`;
	}

	// Computed: success rate from all recent_results
	function getSuccessRate(): number {
		if (!data?.automations) return 0;
		const allResults = data.automations.flatMap(a => a.recent_results);
		if (allResults.length === 0) return 100;
		const successes = allResults.filter(r => r.status === 'success').length;
		return Math.round((successes / allResults.length) * 100);
	}

	// Computed: executions in last 24h
	function getLast24hCount(): number {
		if (!data?.automations) return 0;
		const cutoff = now.getTime() - 24 * 60 * 60 * 1000;
		return data.automations
			.flatMap(a => a.recent_results)
			.filter(r => r.started_at && new Date(r.started_at).getTime() >= cutoff)
			.length;
	}

	// Computed: execution timeline data (last 24 hours, per-hour buckets)
	interface TimelineBucket {
		hour: number;
		label: string;
		success: number;
		failed: number;
		running: number;
	}

	function getTimelineBuckets(): TimelineBucket[] {
		const buckets: TimelineBucket[] = [];
		const currentHour = new Date();
		currentHour.setMinutes(0, 0, 0);

		for (let i = 23; i >= 0; i--) {
			const bucketTime = new Date(currentHour.getTime() - i * 60 * 60 * 1000);
			buckets.push({
				hour: bucketTime.getHours(),
				label: `${String(bucketTime.getHours()).padStart(2, '0')}h`,
				success: 0,
				failed: 0,
				running: 0,
			});
		}

		if (!data?.automations) return buckets;

		const cutoff = currentHour.getTime() - 23 * 60 * 60 * 1000;
		for (const auto of data.automations) {
			for (const r of auto.recent_results) {
				if (!r.started_at) continue;
				const t = new Date(r.started_at).getTime();
				if (t < cutoff) continue;
				const rHour = new Date(r.started_at);
				rHour.setMinutes(0, 0, 0);
				const idx = Math.floor((rHour.getTime() - cutoff) / (60 * 60 * 1000));
				if (idx >= 0 && idx < 24) {
					if (r.status === 'success') buckets[idx].success++;
					else if (r.status === 'failed') buckets[idx].failed++;
					else buckets[idx].running++;
				}
			}
		}

		return buckets;
	}

	// Compute max for timeline scaling
	function getTimelineMax(buckets: TimelineBucket[]): number {
		const m = Math.max(...buckets.map(b => b.success + b.failed + b.running));
		return Math.max(m, 1);
	}

	// Machine uptime dots (simulate from last_seen_at — green if seen within last hour of each slot)
	function getMachineUptimeDots(machine: MachinePanel): string[] {
		// We don't have per-hour historical data, so we show:
		// - current hour: based on actual status
		// - past hours: gray (unknown) unless machine is currently online (assume stable)
		const dots: string[] = [];
		const isOnline = machine.status === 'online' || machine.status === 'active' || machine.status === 'up';
		const lastSeen = machine.last_seen_at ? new Date(machine.last_seen_at).getTime() : 0;
		const currentTime = now.getTime();

		for (let i = 23; i >= 0; i--) {
			const slotEnd = currentTime - i * 60 * 60 * 1000;
			if (i === 0) {
				// Current hour — use live status
				dots.push(isOnline ? '#10B981' : '#EF4444');
			} else if (isOnline && lastSeen > 0 && lastSeen <= slotEnd) {
				// Machine is online and was seen before this slot — assume online
				dots.push('#10B981');
			} else if (!isOnline && lastSeen > 0 && lastSeen >= slotEnd) {
				// Machine went offline after this slot
				dots.push('#10B981');
			} else if (!isOnline && lastSeen > 0 && lastSeen < slotEnd) {
				dots.push('#EF4444');
			} else {
				dots.push('#2d333b');
			}
		}
		return dots;
	}

	let runningId = $state<number | null>(null);
	// All groups expanded by default (null = "Sans projet")
	let expandedProjects = $state<Set<number | null>>(new Set([null, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]));

	function toggleProject(projectId: number | null) {
		const next = new Set(expandedProjects);
		if (next.has(projectId)) {
			next.delete(projectId);
		} else {
			next.add(projectId);
		}
		expandedProjects = next;
	}

	function addAutomation(projectId: number | null) {
		const params = projectId ? `?project_id=${projectId}` : '';
		window.location.href = `/auto/automations/new${params}`;
	}

	async function triggerRun(autoId: number) {
		runningId = autoId;
		try {
			await runAutoHubAutomation(autoId);
			// Reload after 2s to see result
			setTimeout(() => loadAll(), 2000);
		} catch {
			// ignore
		} finally {
			runningId = null;
		}
	}

	function cronHuman(cron: string | null): string {
		if (!cron) return '';
		if (cron.startsWith('*/')) {
			const n = cron.split(' ')[0].replace('*/', '');
			return `q.${n}min`;
		}
		const parts = cron.split(' ');
		if (parts.length >= 5) {
			if (parts[0] !== '*' && parts[1] !== '*') return `${parts[1]}h${parts[0].padStart(2, '0')}`;
			if (parts[0] !== '*') return `q.heure :${parts[0].padStart(2, '0')}`;
		}
		return cron;
	}

	function statusColor(status: string): string {
		switch (status) {
			case 'running': case 'active': case 'online': case 'up': return '#10B981';
			case 'failed': case 'dead': case 'error': case 'down': case 'offline': return '#EF4444';
			case 'inactive': case 'unknown': return '#6B7280';
			default: return '#F59E0B';
		}
	}
</script>

<svelte:head>
	<title>Automation Hub</title>
</svelte:head>

<!-- Le layout +layout.svelte fournit la sidebar et le topbar -->
<div class="dashboard-content">
		{#if loading && !data}
			<div class="loading-state">
				<div class="spinner"></div>
			</div>
		{:else if data}
			<!-- Header with refresh info -->
			<div class="dash-header">
				<div class="refresh-info">
					<span class="refresh-dot"></span>
					{#if lastUpdated}
						<span class="refresh-text">Last updated: {formatTime(lastUpdated)}</span>
					{/if}
				</div>
				<button class="refresh-btn" onclick={() => loadAll()} title="Rafraichir maintenant">
					<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						<polyline points="23 4 23 10 17 10"/>
						<path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/>
					</svg>
				</button>
			</div>

			<!-- Stat Bar -->
			<div class="stat-bar">
				<div class="stat-card">
					<div class="stat-value" style="color:#10B981">{data.stats.machines_online}</div>
					<div class="stat-sub">/ {data.stats.machines_total}</div>
					<div class="stat-label">Machines</div>
				</div>
				<div class="stat-card">
					<div class="stat-value">{data.stats.jobs_running}</div>
					<div class="stat-sub">/ {data.stats.jobs_total}</div>
					<div class="stat-label">Running</div>
				</div>
				<div class="stat-card" class:alert-pulse={data.stats.jobs_failed > 0}>
					<div class="stat-value" style="color:{data.stats.jobs_failed > 0 ? '#EF4444' : '#10B981'}">{data.stats.jobs_failed}</div>
					<div class="stat-label">Failed</div>
				</div>
				<div class="stat-card">
					<div class="stat-value">{data.stats.sources_active}</div>
					<div class="stat-label">Sources</div>
				</div>
				<div class="stat-card">
					<div class="stat-value">{data.stats.automations_active}</div>
					<div class="stat-label">Automations</div>
				</div>
				<div class="stat-card" class:alert-pulse={data.stats.alerts_unacked > 0}>
					<div class="stat-value" style="color:{data.stats.alerts_unacked > 0 ? '#EF4444' : 'inherit'}">{data.stats.alerts_unacked}</div>
					<div class="stat-label">Alertes</div>
				</div>
				<div class="stat-card">
					<div class="stat-value" style="color:{getSuccessRate() >= 90 ? '#10B981' : getSuccessRate() >= 70 ? '#F59E0B' : '#EF4444'}">{getSuccessRate()}%</div>
					<div class="stat-label">Success Rate</div>
				</div>
				<div class="stat-card">
					<div class="stat-value">{getLast24hCount()}</div>
					<div class="stat-label">Last 24h</div>
				</div>
			</div>

			<!-- Execution Timeline -->
			{@const buckets = getTimelineBuckets()}
			{@const timelineMax = getTimelineMax(buckets)}
			<div class="timeline-panel">
				<div class="timeline-header">
					<span class="timeline-title">Execution Timeline</span>
					<span class="timeline-legend">
						<span class="legend-item"><span class="legend-dot" style="background:#10B981"></span>Success</span>
						<span class="legend-item"><span class="legend-dot" style="background:#EF4444"></span>Failed</span>
						<span class="legend-item"><span class="legend-dot" style="background:#F59E0B"></span>Running</span>
					</span>
				</div>
				<div class="timeline-chart">
					{#each buckets as bucket, i}
						<div class="timeline-col" title="{bucket.label}: {bucket.success}ok {bucket.failed}err {bucket.running}run">
							<div class="timeline-bars">
								{#if bucket.running > 0}
									<div class="timeline-bar bar-running" style="height:{(bucket.running / timelineMax) * 100}%"></div>
								{/if}
								{#if bucket.failed > 0}
									<div class="timeline-bar bar-failed" style="height:{(bucket.failed / timelineMax) * 100}%"></div>
								{/if}
								{#if bucket.success > 0}
									<div class="timeline-bar bar-success" style="height:{(bucket.success / timelineMax) * 100}%"></div>
								{/if}
							</div>
							{#if i % 3 === 0}
								<span class="timeline-label">{bucket.label}</span>
							{:else}
								<span class="timeline-label"></span>
							{/if}
						</div>
					{/each}
				</div>
			</div>

			<!-- Machine Panels -->
			<div class="panels-grid">
				{#each data.machines as machine}
					<div class="machine-panel">
						<div class="panel-header">
							<div class="panel-title-row">
								<span class="machine-dot" style="background:{statusColor(machine.status)}"></span>
								<a href="/auto/machines/{machine.id}" class="panel-title">{machine.name}</a>
								<span class="panel-meta">{machine.hostname}</span>
							</div>
							<div class="panel-badges">
								<span class="badge badge-info">{machine.total_jobs} jobs</span>
								{#if machine.failed_count > 0}
									<span class="badge badge-danger">{machine.failed_count} failed</span>
								{/if}
								<span class="badge badge-muted">{timeAgo(machine.last_seen_at)}</span>
							</div>
							<!-- Uptime dots -->
							<div class="uptime-dots">
								{#each getMachineUptimeDots(machine) as dotColor, i}
									<span class="uptime-dot" style="background:{dotColor}" title="{24 - i}h ago"></span>
								{/each}
							</div>
						</div>
						<div class="panel-body">
							{#if machine.critical_jobs.length > 0}
								<table class="jobs-table">
									<tbody>
										{#each machine.critical_jobs as job}
											<tr>
												<td class="job-status-cell">
													<span class="status-dot" style="background:{statusColor(job.status)}"></span>
												</td>
												<td class="job-name-cell">
													<a href="/auto/jobs/{job.id}" class="job-link">{job.name.replace('.service', '')}</a>
												</td>
												<td class="job-type-cell">
													<span class="type-tag">{job.job_type === 'systemd_service' ? 'svc' : job.job_type === 'crontab' ? 'cron' : 'tmr'}</span>
												</td>
												<td class="job-status-text" style="color:{statusColor(job.status)}">{job.status}</td>
												<td class="job-time-cell">{timeAgo(job.last_run_at)}</td>
											</tr>
										{/each}
									</tbody>
								</table>
							{:else if machine.status === 'offline'}
								<div class="panel-empty">SSH connection failed</div>
							{:else}
								<div class="panel-empty">Aucun service critique</div>
							{/if}
							{#if machine.other_jobs_count > 0}
								<a href="/auto/jobs?machine_id={machine.id}" class="more-link">
									+{machine.other_jobs_count} autres jobs
								</a>
							{/if}
						</div>
					</div>
				{/each}
			</div>

			<!-- Automations Panel -->
			<div class="auto-panel">
				<div class="panel-header">
					<div class="panel-title-row">
						<svg class="panel-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
						<span class="panel-title" style="cursor:default">Automations</span>
						<span class="panel-meta">{data.automations?.length || 0} total</span>
					</div>
					<div class="panel-badges">
						<span class="badge badge-info">{data.automations?.filter(a => a.is_active).length || 0} actives</span>
						{#if data.automations?.some(a => a.last_status === 'failed')}
							<span class="badge badge-danger">{data.automations.filter(a => a.last_status === 'failed').length} failed</span>
						{/if}
					</div>
				</div>
				<div class="panel-body" style="padding:0">
					<!-- Grouped by project -->
					{#each [...data.projects, {id: null, name: 'Sans projet', icon: null, color: '#484f58'}] as project}
						{@const projectAutos = (data.automations || []).filter(a => project.id === null ? !a.project_id : a.project_id === project.id)}
						{#if projectAutos.length > 0 || project.id !== null}
							<div class="project-group">
								<!-- svelte-ignore a11y_click_events_have_key_events -->
								<!-- svelte-ignore a11y_no_static_element_interactions -->
								<div class="project-group-header" onclick={() => toggleProject(project.id)}>
									<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="chevron" class:chevron-open={expandedProjects.has(project.id)}>
										<path d="M9 18l6-6-6-6"/>
									</svg>
									<span class="project-group-dot" style="background:{project.color || '#484f58'}"></span>
									<span class="project-group-name">{project.name}</span>
									<span class="project-group-count">{projectAutos.length}</span>
									<button class="add-auto-btn" title="Ajouter une automation" onclick={(e) => { e.stopPropagation(); addAutomation(project.id); }}>
										<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
									</button>
								</div>
								{#if expandedProjects.has(project.id)}
									<div class="project-group-items">
										{#each projectAutos as auto}
											<div class="auto-row" class:auto-row-inactive={!auto.is_active}>
												<span class="status-dot" style="background:{statusColor(auto.last_status)}"></span>
												<span class="auto-row-icon">
													{#if auto.config_type === 'github_issues'}
														<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 00-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0020 4.77 5.07 5.07 0 0019.91 1S18.73.65 16 2.48a13.38 13.38 0 00-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 005 4.77a5.44 5.44 0 00-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 009 18.13V22"/></svg>
													{:else if auto.config_type === 'grocery_deals'}
														<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/><path d="M1 1h4l2.68 13.39a2 2 0 002 1.61h9.72a2 2 0 002-1.61L23 6H6"/></svg>
													{:else}
														<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
													{/if}
												</span>
												<a href="/auto/automations/{auto.id}" class="auto-row-name">{auto.name}</a>
												{#if auto.schedule}
													<span class="auto-row-schedule">{cronHuman(auto.schedule)}</span>
												{/if}
												<span class="auto-row-detail">{auto.last_detail || auto.last_status}</span>
												<!-- Results mini-bar -->
												{#if auto.recent_results.length > 0}
													<span class="results-bar-inline">
														{#each auto.recent_results as r}
															<span class="result-pip-sm" style="background:{r.status === 'success' ? '#10B981' : r.status === 'failed' ? '#EF4444' : '#F59E0B'}" title="{r.status}"></span>
														{/each}
													</span>
												{/if}
												<span class="auto-row-time">{timeAgo(auto.last_run_at)}</span>
												<button
													class="run-btn-sm"
													disabled={runningId === auto.id || !auto.is_active}
													onclick={() => triggerRun(auto.id)}
													title="Run maintenant"
												>
													{#if runningId === auto.id}
														<span class="mini-spinner"></span>
													{:else}
														<svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"/></svg>
													{/if}
												</button>
											</div>
										{/each}
									</div>
								{/if}
							</div>
						{/if}
					{/each}
					<!-- Empty state + add -->
					{#if !data.automations || data.automations.length === 0}
						<div class="panel-empty">
							Aucune automation configuree
						</div>
					{/if}
				</div>
			</div>

			<!-- Bottom Row: Alerts + Quick Actions -->
			<div class="bottom-grid">
				<!-- Recent Alerts -->
				<div class="bottom-panel">
					<div class="bottom-panel-header">
						<span>Alertes Recentes</span>
						<a href="/auto/alerts" class="view-all">Voir tout</a>
					</div>
					<div class="bottom-panel-body">
						{#if data.recent_alerts.length === 0}
							<div class="panel-empty">Aucune alerte</div>
						{:else}
							{#each data.recent_alerts.slice(0, 5) as alert}
								<div class="alert-row" class:alert-unacked={!alert.acknowledged}>
									<span class="alert-severity" style="color:{alert.severity === 'critical' ? '#EF4444' : alert.severity === 'error' ? '#F97316' : '#F59E0B'}">
										{alert.severity === 'critical' ? '!!!' : alert.severity === 'error' ? '!!' : '!'}
									</span>
									<span class="alert-message">{alert.message}</span>
									<span class="alert-time">{timeAgo(alert.created_at)}</span>
								</div>
							{/each}
						{/if}
					</div>
				</div>

				<!-- Quick Actions -->
				<div class="bottom-panel">
					<div class="bottom-panel-header">
						<span>Acces Rapide</span>
					</div>
					<div class="quick-actions">
						<a href="/auto/jobs?status=failed" class="action-btn action-danger">
							<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>
							Jobs failed
						</a>
						<a href="/auto/feed?is_read=false" class="action-btn">
							<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 11a9 9 0 019 9"/><path d="M4 4a16 16 0 0116 16"/><circle cx="5" cy="19" r="1"/></svg>
							Feed non lu ({data.stats.feed_unread})
						</a>
						<a href="/auto/automations" class="action-btn">
							<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
							Automations
						</a>
						<a href="/auto/skills" class="action-btn">
							<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2a8 8 0 018 8c0 3-2 5.5-4 7v3H8v-3c-2-1.5-4-4-4-7a8 8 0 018-8z"/></svg>
							AI Skills
						</a>
					</div>
				</div>
			</div>
		{/if}
</div>

<style>
	/* Dashboard content — la sidebar/topbar sont dans +layout.svelte */
	.dashboard-content {
		color: #e0e0e0;
	}

	.loading-state { display: flex; justify-content: center; align-items: center; height: 50vh; }
	.spinner {
		width: 32px; height: 32px;
		border: 3px solid #2d333b;
		border-top-color: #58a6ff;
		border-radius: 50%;
		animation: spin 0.8s linear infinite;
	}
	@keyframes spin { to { transform: rotate(360deg); } }

	/* Header with refresh */
	.dash-header {
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 10px;
		margin-bottom: 12px;
	}
	.refresh-info {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 11px;
		color: #484f58;
	}
	.refresh-dot {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: #10B981;
		animation: pulse-dot 2s ease-in-out infinite;
	}
	@keyframes pulse-dot {
		0%, 100% { opacity: 1; }
		50% { opacity: 0.3; }
	}
	.refresh-text {
		font-family: monospace;
		letter-spacing: 0.02em;
	}
	.refresh-btn {
		background: #21262d;
		border: 1px solid #2d333b;
		border-radius: 4px;
		color: #8b949e;
		padding: 4px 8px;
		cursor: pointer;
		display: flex;
		align-items: center;
		transition: all 0.15s;
	}
	.refresh-btn:hover {
		color: #58a6ff;
		border-color: #58a6ff;
	}

	/* Stat Bar */
	.stat-bar {
		display: flex;
		gap: 12px;
		margin-bottom: 16px;
		flex-wrap: wrap;
	}
	.stat-card {
		background: #161b22;
		border: 1px solid #2d333b;
		border-radius: 8px;
		padding: 12px 16px;
		min-width: 100px;
		flex: 1;
		text-align: center;
	}
	.stat-value { font-size: 28px; font-weight: 700; line-height: 1; }
	.stat-sub { font-size: 14px; color: #484f58; display: inline; margin-left: 2px; }
	.stat-label { font-size: 11px; color: #484f58; text-transform: uppercase; margin-top: 4px; letter-spacing: 0.05em; }
	.alert-pulse { animation: pulse 2s infinite; }
	@keyframes pulse {
		0%, 100% { border-color: #2d333b; }
		50% { border-color: #EF4444; }
	}

	/* Execution Timeline */
	.timeline-panel {
		background: #161b22;
		border: 1px solid #2d333b;
		border-radius: 8px;
		margin-bottom: 16px;
		overflow: hidden;
	}
	.timeline-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 8px 14px;
		border-bottom: 1px solid #2d333b;
		background: #1c2128;
	}
	.timeline-title {
		font-size: 11px;
		font-weight: 600;
		text-transform: uppercase;
		color: #484f58;
		letter-spacing: 0.05em;
	}
	.timeline-legend {
		display: flex;
		gap: 12px;
		font-size: 10px;
		color: #484f58;
	}
	.legend-item {
		display: flex;
		align-items: center;
		gap: 4px;
	}
	.legend-dot {
		width: 8px;
		height: 8px;
		border-radius: 2px;
		display: inline-block;
	}
	.timeline-chart {
		display: flex;
		align-items: flex-end;
		gap: 2px;
		padding: 12px 14px 4px;
		height: 80px;
	}
	.timeline-col {
		flex: 1;
		display: flex;
		flex-direction: column;
		align-items: center;
		height: 100%;
	}
	.timeline-bars {
		flex: 1;
		width: 100%;
		display: flex;
		flex-direction: column;
		justify-content: flex-end;
		gap: 1px;
		min-height: 0;
	}
	.timeline-bar {
		width: 100%;
		border-radius: 1px;
		min-height: 2px;
	}
	.bar-success { background: #10B981; }
	.bar-failed { background: #EF4444; }
	.bar-running { background: #F59E0B; }
	.timeline-label {
		font-size: 9px;
		color: #484f58;
		margin-top: 4px;
		font-family: monospace;
		min-height: 12px;
	}

	/* Machine Panels */
	.panels-grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(380px, 1fr));
		gap: 12px;
		margin-bottom: 16px;
	}
	.machine-panel {
		background: #161b22;
		border: 1px solid #2d333b;
		border-radius: 8px;
		overflow: hidden;
	}
	.panel-header {
		padding: 10px 14px;
		border-bottom: 1px solid #2d333b;
		background: #1c2128;
	}
	.panel-title-row {
		display: flex;
		align-items: center;
		gap: 8px;
		margin-bottom: 4px;
	}
	.machine-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
	.panel-title {
		font-size: 14px;
		font-weight: 600;
		color: #e0e0e0;
		text-decoration: none;
	}
	.panel-title:hover { color: #58a6ff; }
	.panel-meta { font-size: 11px; color: #484f58; margin-left: auto; }

	.panel-badges { display: flex; gap: 6px; }
	.badge {
		font-size: 10px;
		padding: 1px 6px;
		border-radius: 10px;
		font-weight: 500;
	}
	.badge-info { background: #1c3a5f; color: #58a6ff; }
	.badge-danger { background: #5f1c1c; color: #f87171; }
	.badge-muted { background: #21262d; color: #484f58; }

	/* Uptime dots */
	.uptime-dots {
		display: flex;
		gap: 2px;
		margin-top: 6px;
	}
	.uptime-dot {
		width: 100%;
		flex: 1;
		height: 4px;
		border-radius: 1px;
		min-width: 2px;
	}

	.panel-body { padding: 4px 0; }

	/* Jobs Table */
	.jobs-table { width: 100%; border-collapse: collapse; }
	.jobs-table tr { border-bottom: 1px solid #1c2128; }
	.jobs-table tr:last-child { border-bottom: none; }
	.jobs-table td { padding: 6px 8px; font-size: 12px; }
	.job-status-cell { width: 20px; text-align: center; }
	.status-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
	.job-name-cell { font-weight: 500; }
	.job-link { color: #c9d1d9; text-decoration: none; }
	.job-link:hover { color: #58a6ff; }
	.job-type-cell { width: 40px; }
	.type-tag {
		font-size: 9px;
		padding: 1px 4px;
		border-radius: 3px;
		background: #21262d;
		color: #484f58;
		font-family: monospace;
	}
	.job-status-text { font-size: 11px; width: 60px; font-weight: 500; }
	.job-time-cell { color: #484f58; font-size: 11px; text-align: right; width: 40px; }

	.panel-empty { padding: 16px; text-align: center; color: #484f58; font-size: 12px; }

	.more-link {
		display: block;
		padding: 6px 14px;
		font-size: 11px;
		color: #484f58;
		text-decoration: none;
		border-top: 1px solid #1c2128;
	}
	.more-link:hover { color: #58a6ff; }

	/* Automations Panel */
	.auto-panel {
		background: #161b22;
		border: 1px solid #2d333b;
		border-radius: 8px;
		overflow: hidden;
		margin-bottom: 16px;
	}
	.panel-icon { color: #8b949e; flex-shrink: 0; }

	/* Project groups */
	.project-group { border-top: 1px solid #1c2128; }
	.project-group:first-child { border-top: none; }
	.project-group-header {
		display: flex;
		align-items: center;
		gap: 8px;
		width: 100%;
		padding: 8px 14px;
		background: none;
		border: none;
		color: #8b949e;
		font-size: 12px;
		cursor: pointer;
		text-align: left;
		transition: background 0.1s;
	}
	.project-group-header:hover { background: #1c2128; }
	.chevron { transition: transform 0.15s; flex-shrink: 0; }
	.chevron-open { transform: rotate(90deg); }
	.project-group-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
	.project-group-name { font-weight: 600; color: #c9d1d9; }
	.project-group-count {
		font-size: 10px;
		padding: 0 5px;
		border-radius: 8px;
		background: #21262d;
		color: #484f58;
		min-width: 16px;
		text-align: center;
	}
	.add-auto-btn {
		margin-left: auto;
		background: none;
		border: 1px solid #2d333b;
		border-radius: 4px;
		color: #484f58;
		padding: 2px 4px;
		cursor: pointer;
		display: flex;
		transition: all 0.15s;
	}
	.add-auto-btn:hover { color: #58a6ff; border-color: #58a6ff; }

	/* Automation rows */
	.project-group-items { padding-bottom: 4px; }
	.auto-row {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 6px 14px 6px 38px;
		font-size: 12px;
		transition: background 0.1s;
	}
	.auto-row:hover { background: #1c2128; }
	.auto-row-inactive { opacity: 0.4; }
	.auto-row-icon { color: #484f58; display: flex; flex-shrink: 0; }
	.auto-row-name {
		color: #c9d1d9;
		text-decoration: none;
		font-weight: 500;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		min-width: 120px;
		max-width: 240px;
	}
	.auto-row-name:hover { color: #58a6ff; }
	.auto-row-schedule {
		font-size: 10px;
		padding: 1px 5px;
		border-radius: 8px;
		background: #1c3a5f;
		color: #58a6ff;
		font-family: monospace;
		flex-shrink: 0;
	}
	.auto-row-detail {
		color: #8b949e;
		font-size: 11px;
		flex: 1;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		min-width: 0;
	}
	.results-bar-inline {
		display: flex;
		gap: 2px;
		flex-shrink: 0;
	}
	.result-pip-sm {
		width: 10px;
		height: 5px;
		border-radius: 1px;
	}
	.auto-row-time {
		color: #484f58;
		font-size: 10px;
		flex-shrink: 0;
		min-width: 30px;
		text-align: right;
	}
	.run-btn-sm {
		background: none;
		border: 1px solid transparent;
		border-radius: 3px;
		color: #484f58;
		padding: 2px 4px;
		cursor: pointer;
		display: flex;
		flex-shrink: 0;
		transition: all 0.15s;
	}
	.run-btn-sm:hover:not(:disabled) { color: #10B981; border-color: #10B981; }
	.run-btn-sm:disabled { opacity: 0.3; cursor: not-allowed; }

	.mini-spinner {
		width: 10px;
		height: 10px;
		border: 2px solid #2d333b;
		border-top-color: #58a6ff;
		border-radius: 50%;
		animation: spin 0.6s linear infinite;
		display: inline-block;
	}

	/* Bottom Grid */
	.bottom-grid {
		display: grid;
		grid-template-columns: 2fr 1fr;
		gap: 12px;
	}
	.bottom-panel {
		background: #161b22;
		border: 1px solid #2d333b;
		border-radius: 8px;
		overflow: hidden;
	}
	.bottom-panel-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 10px 14px;
		border-bottom: 1px solid #2d333b;
		background: #1c2128;
		font-size: 12px;
		font-weight: 600;
		text-transform: uppercase;
		color: #484f58;
		letter-spacing: 0.05em;
	}
	.view-all { color: #58a6ff; text-decoration: none; font-size: 11px; text-transform: none; font-weight: 400; }
	.view-all:hover { text-decoration: underline; }
	.bottom-panel-body { padding: 4px 0; }

	.alert-row {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 14px;
		font-size: 12px;
		border-bottom: 1px solid #1c2128;
	}
	.alert-row:last-child { border-bottom: none; }
	.alert-unacked { background: #1a1a2e; }
	.alert-severity { font-weight: 700; font-size: 11px; width: 20px; text-align: center; }
	.alert-message { flex: 1; color: #c9d1d9; }
	.alert-time { color: #484f58; font-size: 11px; }

	.quick-actions {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 8px;
		padding: 12px;
	}
	.action-btn {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 10px 12px;
		background: #21262d;
		border: 1px solid #2d333b;
		border-radius: 6px;
		color: #8b949e;
		text-decoration: none;
		font-size: 12px;
		transition: all 0.15s;
	}
	.action-btn:hover { background: #2d333b; color: #e0e0e0; border-color: #484f58; }
	.action-danger { border-color: #5f1c1c; }
	.action-danger:hover { border-color: #EF4444; color: #f87171; }

	/* Responsive */
	@media (max-width: 768px) {
		/* sidebar geree par le layout */
		.stat-bar { flex-wrap: wrap; }
		.stat-card { min-width: 80px; }
		.panels-grid { grid-template-columns: 1fr; }
		.bottom-grid { grid-template-columns: 1fr; }
		.auto-row { padding-left: 20px; }
	}
</style>
