<script>
	import '../app.css';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import { auth, isAuthenticated } from '$lib/stores/auth';
	import { get } from 'svelte/store';

	let { children } = $props();

	onMount(async () => {
		if (page.url.pathname === '/login') return;

		await auth.fetchMe();

		const state = get(auth);
		if (!state.user) {
			goto('/login');
		}
	});
</script>

{@render children()}
