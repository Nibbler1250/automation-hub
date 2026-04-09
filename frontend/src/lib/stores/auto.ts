/**
 * Stores for the Automation Hub module
 */

import { writable, derived } from 'svelte/store';
import type {
	Project,
	Machine,
	Job,
	Source,
	FeedItem,
	AutoHubAutomation,
	AISkill,
	AlertRule,
	AlertHistory,
	DashboardSummary
} from '$types/auto';
import {
	getDashboardSummary,
	getProjects,
	getMachines,
	getJobs,
	getSources,
	getFeedItems,
	getAutoHubAutomations,
	getSkills,
	getAlertRules,
	getAlertHistory
} from '$lib/api/auto';

// ============================================================================
// Generic store factory
// ============================================================================

interface AutoStoreState<T> {
	data: T | null;
	loading: boolean;
	error: string | null;
}

function createAutoStore<T>(fetchFn: () => Promise<{ data: T }>) {
	const { subscribe, set, update } = writable<AutoStoreState<T>>({
		data: null,
		loading: false,
		error: null
	});

	return {
		subscribe,

		async load() {
			update((s) => ({ ...s, loading: true, error: null }));
			try {
				const response = await fetchFn();
				set({ data: response.data, loading: false, error: null });
			} catch (err: unknown) {
				const error = err as { detail?: string };
				set({ data: null, loading: false, error: error?.detail || 'Failed to load data' });
			}
		},

		reset() {
			set({ data: null, loading: false, error: null });
		}
	};
}

// ============================================================================
// Stores
// ============================================================================

export const dashboardSummary = createAutoStore<DashboardSummary>(getDashboardSummary);
export const projects = createAutoStore<Project[]>(getProjects);
export const machines = createAutoStore<Machine[]>(getMachines);
export const jobs = createAutoStore<Job[]>(getJobs);
export const sources = createAutoStore<Source[]>(getSources);
export const feedItems = createAutoStore<FeedItem[]>(() => getFeedItems({ limit: 100 }));
export const autoHubAutomations = createAutoStore<AutoHubAutomation[]>(getAutoHubAutomations);
export const skills = createAutoStore<AISkill[]>(getSkills);
export const alertRules = createAutoStore<AlertRule[]>(getAlertRules);
export const alertHistory = createAutoStore<AlertHistory[]>(() => getAlertHistory({ limit: 100 }));

// ============================================================================
// Derived stores
// ============================================================================

export const machinesOnline = derived(machines, ($machines) => {
	if (!$machines.data) return 0;
	return $machines.data.filter((m) => m.status === 'online').length;
});

export const jobsFailed = derived(jobs, ($jobs) => {
	if (!$jobs.data) return 0;
	return $jobs.data.filter((j) => j.status === 'failed').length;
});

export const unreadFeedCount = derived(feedItems, ($feed) => {
	if (!$feed.data) return 0;
	return $feed.data.filter((item) => !item.is_read).length;
});

export const unackedAlerts = derived(alertHistory, ($history) => {
	if (!$history.data) return 0;
	return $history.data.filter((a) => !a.acknowledged).length;
});
