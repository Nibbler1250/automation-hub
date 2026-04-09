<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { getProject, getJobs, getSources, getAutoHubAutomations } from '$lib/api/auto';
	import { JobCard, SourceCard, AutomationCard } from '$components/auto';
	import type { Project, Job, Source, AutoHubAutomation } from '$types/auto';

	let project = $state<Project | null>(null);
	let projectJobs = $state<Job[]>([]);
	let projectSources = $state<Source[]>([]);
	let projectAutomations = $state<AutoHubAutomation[]>([]);
	let loading = $state(true);
	let error = $state<string | null>(null);
	let activeTab = $state<'jobs' | 'sources' | 'automations'>('jobs');

	let projectId = $derived(Number($page.params.id));

	onMount(async () => {
		try {
			const [projRes, jobsRes, srcRes, autoRes] = await Promise.all([
				getProject(projectId),
				getJobs({ project_id: projectId }),
				getSources(),
				getAutoHubAutomations()
			]);
			project = projRes.data;
			projectJobs = jobsRes.data;
			projectSources = (srcRes.data || []).filter((s) => s.project_id === projectId);
			projectAutomations = (autoRes.data || []).filter((a) => a.project_id === projectId);
		} catch (err: unknown) {
			error = (err as { detail?: string })?.detail || 'Failed to load project';
		} finally {
			loading = false;
		}
	});
</script>

<svelte:head>
	<title>{project?.name || 'Project'} - Automation Hub</title>
</svelte:head>

<div class="min-h-screen bg-[var(--color-bg)]">
	<header class="sticky top-0 z-10 border-b border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)]">
		<div class="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3">
			<a href="/auto/projects" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)]">
				<svg class="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
				</svg>
			</a>
			<h1 class="text-lg font-semibold text-[var(--color-text)]">{project?.name || 'Loading...'}</h1>
		</div>
	</header>

	<main class="mx-auto max-w-7xl px-4 py-6">
		{#if loading}
			<div class="flex items-center justify-center py-12">
				<div class="h-8 w-8 animate-spin rounded-full border-4 border-[var(--color-primary)] border-t-transparent"></div>
			</div>
		{:else if error}
			<div class="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>
		{:else if project}
			<!-- Project Header -->
			<div class="mb-6 rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-5">
				<div class="flex items-center gap-4">
					{#if project.icon}
						<span class="text-3xl">{project.icon}</span>
					{:else}
						<span
							class="flex h-12 w-12 items-center justify-center rounded-lg text-xl font-bold text-white"
							style="background-color: {project.color || '#6b7280'}"
						>
							{project.name.charAt(0).toUpperCase()}
						</span>
					{/if}
					<div>
						<h2 class="text-xl font-bold text-[var(--color-text)]">{project.name}</h2>
						{#if project.description}
							<p class="text-[var(--color-text-muted)]">{project.description}</p>
						{/if}
					</div>
				</div>
			</div>

			<!-- Tabs -->
			<div class="mb-4 flex gap-1 rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-1">
				<button
					onclick={() => (activeTab = 'jobs')}
					class="flex-1 rounded-md px-3 py-2 text-sm font-medium transition"
					class:bg-[var(--color-primary)]={activeTab === 'jobs'}
					class:text-white={activeTab === 'jobs'}
					class:text-[var(--color-text-muted)]={activeTab !== 'jobs'}
				>
					Jobs ({projectJobs.length})
				</button>
				<button
					onclick={() => (activeTab = 'sources')}
					class="flex-1 rounded-md px-3 py-2 text-sm font-medium transition"
					class:bg-[var(--color-primary)]={activeTab === 'sources'}
					class:text-white={activeTab === 'sources'}
					class:text-[var(--color-text-muted)]={activeTab !== 'sources'}
				>
					Sources ({projectSources.length})
				</button>
				<button
					onclick={() => (activeTab = 'automations')}
					class="flex-1 rounded-md px-3 py-2 text-sm font-medium transition"
					class:bg-[var(--color-primary)]={activeTab === 'automations'}
					class:text-white={activeTab === 'automations'}
					class:text-[var(--color-text-muted)]={activeTab !== 'automations'}
				>
					Automations ({projectAutomations.length})
				</button>
			</div>

			<!-- Tab Content -->
			{#if activeTab === 'jobs'}
				{#if projectJobs.length > 0}
					<div class="space-y-3">
						{#each projectJobs as job}
							<JobCard {job} />
						{/each}
					</div>
				{:else}
					<p class="py-8 text-center text-[var(--color-text-muted)]">No jobs in this project.</p>
				{/if}
			{:else if activeTab === 'sources'}
				{#if projectSources.length > 0}
					<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
						{#each projectSources as source}
							<SourceCard {source} />
						{/each}
					</div>
				{:else}
					<p class="py-8 text-center text-[var(--color-text-muted)]">No sources in this project.</p>
				{/if}
			{:else if activeTab === 'automations'}
				{#if projectAutomations.length > 0}
					<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
						{#each projectAutomations as automation}
							<AutomationCard {automation} />
						{/each}
					</div>
				{:else}
					<p class="py-8 text-center text-[var(--color-text-muted)]">No automations in this project.</p>
				{/if}
			{/if}
		{/if}
	</main>
</div>
