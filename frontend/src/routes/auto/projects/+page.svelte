<script lang="ts">
	import { onMount } from 'svelte';
	import { projects } from '$stores/auto';

	let data = $derived($projects);

	onMount(() => {
		projects.load();
	});
</script>

<svelte:head>
	<title>Projects - Automation Hub</title>
</svelte:head>

<div class="min-h-screen bg-[var(--color-bg)]">
	<header class="sticky top-0 z-10 border-b border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)]">
		<div class="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3">
			<a href="/auto" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)]">
				<svg class="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
					<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" />
				</svg>
			</a>
			<h1 class="text-lg font-semibold text-[var(--color-text)]">Projects</h1>
		</div>
	</header>

	<main class="mx-auto max-w-7xl px-4 py-6">
		{#if data.loading}
			<div class="flex items-center justify-center py-12">
				<div class="h-8 w-8 animate-spin rounded-full border-4 border-[var(--color-primary)] border-t-transparent"></div>
			</div>
		{:else if data.error}
			<div class="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">{data.error}</div>
		{:else if data.data && data.data.length > 0}
			<div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
				{#each data.data as project}
					<a
						href="/auto/projects/{project.id}"
						class="rounded-xl border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-5 shadow-sm transition hover:shadow-md"
					>
						<div class="flex items-center gap-3">
							{#if project.icon}
								<span class="text-2xl">{project.icon}</span>
							{:else}
								<span
									class="flex h-10 w-10 items-center justify-center rounded-lg text-lg font-bold text-white"
									style="background-color: {project.color || '#6b7280'}"
								>
									{project.name.charAt(0).toUpperCase()}
								</span>
							{/if}
							<div>
								<h3 class="font-semibold text-[var(--color-text)]">{project.name}</h3>
								{#if project.description}
									<p class="text-sm text-[var(--color-text-muted)]">{project.description}</p>
								{/if}
							</div>
						</div>
						<div class="mt-3 flex items-center justify-between text-xs text-[var(--color-text-muted)]">
							<span class:text-green-600={project.is_active} class:text-red-500={!project.is_active}>
								{project.is_active ? 'Active' : 'Inactive'}
							</span>
							<span>{new Date(project.created_at).toLocaleDateString('fr-CA')}</span>
						</div>
					</a>
				{/each}
			</div>
		{:else}
			<div class="rounded-lg border border-[var(--color-border,#e5e7eb)] bg-[var(--color-surface)] p-8 text-center text-[var(--color-text-muted)]">
				No projects found.
			</div>
		{/if}
	</main>
</div>
