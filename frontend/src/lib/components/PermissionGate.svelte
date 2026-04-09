<script lang="ts">
	import type { Snippet } from 'svelte';
	import { userRole } from '$lib/stores/auth';

	const ROLE_PERMISSIONS: Record<string, Set<string>> = {
		admin: new Set(['*']),
		operator: new Set([
			'projects:read', 'projects:write',
			'machines:read', 'machines:write', 'machines:ssh',
			'jobs:read', 'jobs:write', 'jobs:execute',
			'sources:read', 'sources:write',
			'feed:read', 'feed:write',
			'automations:read', 'automations:write', 'automations:execute',
			'skills:read', 'skills:write',
			'alerts:read', 'alerts:acknowledge',
			'workflows:read', 'workflows:write',
		]),
		viewer: new Set([
			'projects:read', 'machines:read', 'jobs:read',
			'sources:read', 'feed:read', 'automations:read',
			'skills:read', 'alerts:read', 'workflows:read',
		]),
	};

	interface Props {
		permission: string;
		children: Snippet;
		fallback?: Snippet;
	}

	let { permission, children, fallback }: Props = $props();

	let allowed = $derived.by(() => {
		const role = $userRole;
		if (!role) return false;
		const perms = ROLE_PERMISSIONS[role];
		if (!perms) return false;
		return perms.has('*') || perms.has(permission);
	});
</script>

{#if allowed}
	{@render children()}
{:else if fallback}
	{@render fallback()}
{/if}
